# Distinguishing Navigation Links from API-Calling Actions

On a Grafana dashboard monitoring the `checkout` service, an on-call engineer sees the HTTP 5xx rate climbing and clicks a point on the chart. From here, two actions can occur that look similar because both start with a mouse click:

- **Opening a detail dashboard, Loki Explore, or Tempo trace** to read more data for the exact service and time range: this is a **navigation link**.
- **Sending an HTTP request to an operational system's API** to record an event, request an operation, or change state: this is an **API-calling action**. An action can have side effects, access requirements, and risks completely different from opening a page.

Never turn a click on a monitoring dashboard into a production-mutating operation merely because it feels “convenient”. Designers must separate **where do I go to look?** from **what command am I sending to execute?**, then put matching technical and UX controls in place.

This lesson belongs to the **Interactive Links** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Within the module scope, Grafana is used to design dashboards querying and visualizing metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. This lesson focuses on **navigation links and API-calling actions**, passing context from visualizations, safety requirements, and testing without causing unintended changes.

After this lesson, you can:

- Distinguish **data links, panel links, and dashboard/navigation links** from **API-request actions** by intent and behavior.
- Understand why **HTTP method is not the sole criterion** to determine whether an operation is read-only or state-changing.
- Pass accurate **service, environment, time range, and trace ID** into URLs, distinguishing dashboard variables from field/series variables.
- Design links across metrics → logs → traces with the right data sources, time, and scope.
- Identify requirements for **authorization, browser CORS, CSRF, operation confirmation, idempotency, audit, and least privilege** when configuring API actions.
- Verify Actions support by **Grafana version, visualization, and configuration permissions**; never assume every panel shares identical capabilities.
- Write checklists, test scenarios, and troubleshooting steps for “clicks work, yet link/action carries wrong context”.

## 1. Two Actions That Look Alike Yet Serve Different Purposes

| Criterion | Navigation link | API-calling action |
| --- | --- | --- |
| **Question** | “Where do I need to open to **see more**?” | “What do I want to **ask the system to do**?” |
| **Expected outcome** | Opens dashboard, Explore, trace, doc page, or resource for reading | Sends request to API endpoint; receives success/error/response |
| **Grafana example** | Data link from p95 point to Explore, panel link to runbook | Action calling an endpoint in a lab environment to log an observation |
| **Passed context** | URL parameters, variable values, timestamp, trace ID | Configured URL, method, headers, payload/query parameters |
| **Permissions** | Permission to view destination page and data source/tenant | Permission to call endpoint and, if applicable, execute the action permitted by endpoint |
| **Side effects** | Should be read-only or navigational; destination web page may still have its own behavior | May read, create, update, or trigger commands depending on API contract |
| **Success check** | Opens right target, right filters and time, data remains unaltered | Request uses right method/body/auth; backend confirms and records state properly |
| **Primary risks** | Wrong filters, lost time, broken link, leaking info in URL | Executing unintended task, duplicate calls, privilege escalation, data leaks, CORS/CSRF/auth |
| **Repeatability** | Viewers can usually reopen freely to investigate | Re-invoking may cause extra side effects; requires idempotency/retry design |

**Note:** a navigation action also causes an HTTP GET to load a page; an action can also use HTTP GET to read data. Therefore **“whether an HTTP request happens” is not the boundary**. Classification rests on **intent, usage mechanism, endpoint contract, and actual side effects**.

### 1.1. Decision Flowchart

```mermaid
flowchart TD
    U["On-call selects target in Grafana"] --> Q{"View more info or trigger an operation?"}
    Q -->|View more| N["Navigation link"]
    N --> D["Dashboard / Explore / Runbook / Tempo"]
    D --> V["Verify service, time, permissions"]
    Q -->|Call system function| A{"Does endpoint have side effects?"}
    A -->|No| R["Read-only API: evaluate presentation and auth"]
    A -->|Yes / Unclear| S["Change workflow: permissions, confirmation, audit, idempotency"]
    R --> G["Action (if supported by Grafana) or destination page"]
    S --> G
    G --> P["Verify request/response and outcome"]
```

When Actions are unsupported by the version/visualization or an endpoint requires complex approval flows, the safer option is **navigating to a dedicated tool with full authentication, confirmation, and audit**, rather than forcing execution straight from Grafana.

## 2. Common Navigation Link Types in Grafana

Grafana offers multiple ways to take viewers to related information. Menu/option names may vary across versions and visualizations; verify on the running instance.

### 2.1. Data Link: Navigating from a Point or Data Value

**Data links** typically attach to visualization fields/points/rows and can use **point values, fields, series, labels, and dashboard variables** where supported by Grafana. For instance, in an “Erroring services” Table, the on-call engineer clicks the checkout row to open a detail dashboard already filtered to that service.

Data links suit contexts **tied to the selected row/point**, such as:

- A service with rising 5xx in a Table.
- A timestamp with high p95 on a Time series.
- A pod or instance showing errors in a State timeline.
- A log line containing `trace_id` to open trace details.

Do not assume every visualization's data links share the exact same variable set: point data, series, field, and time range variables can vary by panel type. Inspect the live link menu and interpolated values.

### 2.2. Panel Link: Going from a Panel to General References

**Panel links** usually live at the panel level, not necessarily tied to a clicked data point. Examples:

- Opening the system's HTTP 5xx response runbook.
- Opening a secondary dashboard related to the current panel.
- Opening docs on SLO thresholds, metric mappings, or on-call procedures.

Because a panel link may lack **single-datapoint context**, do not assume it automatically knows the `trace_id` or timestamp of a clicked point. To link per trace, use a data link taking values from the selected row/field or a source-supported correlation feature.

### 2.3. Dashboard Link: Navigating Between Dashboards

**Dashboard links** create links to other dashboards, external URLs, or dashboard lists via Grafana-supported controls. Depending on configuration, they can preserve **time range and template variable values**.

Example overview dashboard:

```text
Service overview
  ├── Dashboard: HTTP errors & latency
  ├── Dashboard: Kubernetes workloads
  └── Dashboard: Database dependencies
```

If the source uses variable Name `app` and the destination uses `service`, simply enabling “include variables” will not auto-map them. The destination URL must use the **destination variable's Name** and a **Value understood by the destination backend**.

### 2.4. Explore and Trace Links: Querying to Read Evidence

From metrics, the on-call engineer can follow links to:

- **Explore Prometheus:** open a query or inspect series across a time window.
- **Explore Loki:** find logs matching service/environment and the error spike window.
- **Tempo trace detail:** open a specific real trace ID under the right data source/tenant.
- **Runbook:** review diagnostic steps and escalation rules.

These are **investigative navigation steps** that do not execute infrastructure changes. Still, Explore URLs can carry queries, variables, or sensitive metadata; keep minimal sharing rules intact.

## 3. Passing Context in Navigation Links

A useful link does more than open the right screen: it preserves the **target object, time, and source** of the investigated point.

### 3.1. Four Required Components

| Component | Example | Common mistake |
| --- | --- | --- |
| Target identifier | `service=checkout`, `environment=prod` | Passing display text “Checkout API” when backend expects `checkout` |
| Time window | `from`, `to`, timezone | Destination opens “Last 15 minutes” even though incident happened yesterday |
| Data source / tenant | UID of target Loki/Tempo/Prometheus | Switching to staging source or another tenant |
| Position in data | Timestamp, route, trace ID, span ID when valid | Opening an entire month of logs instead of the specific request |

For service observability, a link from checkout's error panel must let you explain: **“I am reading logs/traces for checkout in production, inside the exact error window”**.

### 3.2. Name, Label, Text, and Value of a Dashboard Variable

Suppose a variable has:

```text
Name: app
Label: Service
Selected Text: Checkout API
Selected Value: checkout
```

Destination dashboard has Names `service` and `environment`. Illustrative URL with static values:

```text
https://grafana.example.test/d/service-detail/example
  ?var-service=checkout
  &var-environment=prod
  &from=1794009600000
  &to=1794013200000
```

This is a **structural pattern for learning**, line-wrapped for readability; not a live real path. `from`/`to` numbers illustrate Unix epoch **milliseconds**—do not treat them as real incident timestamps. When implementing, use Grafana-supported URLs and verify the right dashboard UID, encoding, destination variables, and time. Remember **URL encoding** for characters like spaces, `&`, `?`, `#`, or separators inside Values.

**Do not use the variable's Label to build `var-...`.** `var-service` targets the **Name on the destination dashboard**, not the UI label text “Service”. If the destination uses Name `app`, the key must be `var-app`. If Value must translate from `checkout` to `checkout-api`, define an explicit mapping rule rather than blindly using `:text`.

### 3.3. Variables in Links: Not All Variables Are Alike

| Scope | Common Grafana syntax example | Role |
| --- | --- | --- |
| Dashboard variable | `${service}`, `${service:text}` | Currently selected dashboard value |
| Selected point value | `${__value.raw}` | Raw value of point/field when supported |
| Point timestamp | `${__value.time}` | Timestamp attached to point in some visualizations |
| Field info | `${__field.name}` | Selected field name when context exists |
| Field label | `${__field.labels.service}` | `service` label value if field has that label |
| Same-row field | `${__data.fields["trace_id"]}` | `trace_id` field value in row context when supported |
| Dashboard time range | `${__from}`, `${__to}` | From/To bounds in supported URL/time contexts |

These are **reference forms to verify inside your Grafana Data links editor**. Not every series/field/row exposes all of these variables, and interpolation/formatters can vary by visualization/version. For Tempo links, use only a `trace_id` **that actually exists in data**; never grab a rate field value or fabricate an ID.

### 3.4. Multi-Value and All

If a user selects `checkout` and `payment`, a link to a dashboard with a multi-value variable must preserve the **Value set**, not just the display text “All” or an arbitrary concatenated string.

Grafana dashboard URLs support **repeating `var-<name>` parameters** to specify multiple Values:

```text
?var-service=checkout&var-service=payment
```

Verify your version and destination variable options. If a link is built from **one row** of a Table, it may intentionally pass only **that row's** Value instead of all dashboard variables. The two behaviors answer different questions: “go with the same selected set” vs “go to the object I just clicked”.

### 3.5. Point Time vs Dashboard Time

If the on-call engineer clicks an error point at 10:05 on a 24-hour dashboard, there are two valid choices:

- **Keep the entire dashboard range** so recipients see trends before and after the error.
- **Narrow around the point**, e.g., opening a ±5 minute window around the selected timestamp if a valid link/calculation mechanism exists and users know it is a new range.

Do not send `from = to = timestamp` if Explore needs a window containing data around the point. Do not assume timestamp variables from arbitrary fields are always in milliseconds; inspect source/format and the real URL.

## 4. API-Calling Action Mechanism

In supported Grafana versions and visualizations, **Actions** can be configured on certain data interactions to send HTTP requests to external endpoints. Support for choosing methods, headers, query parameters, bodies, confirmation prompts, or displaying results **depends on the actual version, plugin, and UI**.

An action does not merely “open a URL”: it expresses a **command or request to a service**. For example, in a lab environment, an action may send a request logging “test event acknowledged”, whereas a navigation link takes the engineer to a runbook page to decide the next step themselves.

### 4.1. Components of an HTTP Request

```text
HTTP method : POST
URL         : https://api.lab.example.test/observations
Headers     : Content-Type: application/json
Body        : {"service":"checkout","environment":"lab",
               "event":"acknowledge-test","source":"grafana-lab"}
Expected    : HTTP success + record ID from lab backend
```

This is only a **hypothetical API contract example**, not a real endpoint. Do not execute this request without a lab API you control. Real endpoints may require authentication, CSRF protection, schema validation, and different permission checks. Just because a plugin allows entering headers does not mean you can or should put an **API secret** inside a dashboard.

### 4.2. HTTP Method Alone Does Not Describe Risk Level

| Method/behavior | Usual HTTP semantics | Rule when designing actions |
| --- | --- | --- |
| **GET** | Expected read-only per HTTP semantics | Never call GET on endpoints that delete/mutate state; avoid unsafe backend designs |
| **POST** | Submit data or request processing | May create, execute commands, or read depending on API; understand actual side effects |
| **PUT** | Update/replace per endpoint contract | Requires clear permission and retry/idempotency policies |
| **PATCH** | Partial update | Do not assume every Actions UI/plugin supports it |
| **DELETE** | Request deletion | Sensitive operation; use controlled tools instead of an accidental click |

A **GET action** to a read-only API is still an *action* if the UI sends a request to fetch data; a **navigation link** to a webpage also issues a GET to load the page. Do not use method as the sole criterion. For any endpoint with side effects, enforce safeguards against accidental triggers and ensure callers are authorized.

### 4.3. Difference Between Request Sent and Task Completed

A request returning HTTP `200` or `202 Accepted` does not necessarily mean the business operation finished:

- `200 OK` may signify completion of the API-defined operation.
- `201 Created` may report a newly created resource.
- `202 Accepted` may only confirm **an asynchronous request was queued**, not completed.
- `4xx` may indicate invalid payload, missing permissions, or duplicate request per API contract.
- `5xx` may indicate a backend error; **do not auto-retry side-effecting operations** without knowing whether the first request succeeded.

If the on-call engineer needs to know “did it finish?”, the backend must provide a **verification status** or link users to a progress view. Dashboards should not display “completed” merely because a click occurred.

## 5. Comparison Table for a Real On-Call Shift

Suppose a Time series shows a rising 5xx ratio for `checkout` in production:

| On-call intent | Reasonable approach | Why |
| --- | --- | --- |
| View requests/s and latency for same service | Dashboard link/data link | Navigates to read additional data |
| Read error logs during 10:00–10:10 | Data link to Explore Loki | Preserves service, environment, From–To |
| Open a failing request's trace | Data link from log with `trace_id` to Tempo | Follows exact event identifier |
| Read 5xx handling procedure | Panel link to runbook | Needs no side effects |
| Check status of an existing ticket | Navigation to ticketing system or protected read-only API | Goal is viewing info, not mutating |
| Create a test request in lab environment | Action (if supported) or go to dedicated tool | Requires backend, authz, confirmation, and audit |
| Request production rollback/restart | Prefer dedicated change tool with approvals/guardrails | Do not turn a chart point into a system mutation command |
| “Acknowledge” incident in external system | Controlled action or navigate to incident system | Has side effects even without touching servers directly |

**Do not treat Grafana visualizations as default command-and-control consoles.** Permission to view a dashboard does not equal permission to restart services, update tickets, or trigger changes in production.

## 6. Security: Actions Do Not Inherit Dashboard Permissions

A dashboard shared with an on-call team may display data from many systems. However, permission to **view data** and permission to **perform actions** are two separate permissions.

### 6.1. Enforce Permissions Where Work Actually Executes

Example:

```text
User: only has Grafana dashboard View permission
Dashboard: has "acknowledge" action button
Target API: must authenticate and authorize the caller itself
Result: denied if the user lacks acknowledgement permission
```

Hiding a button in Grafana, obfuscating URLs in panel JSON, or restricting a dropdown **does not replace** API authorization. The backend must independently answer: “Is this caller allowed to perform this action on this service and environment right now?”

Apply **least privilege**:

- Grant read-only permissions for investigation goals whenever possible.
- Separate incident acknowledgement permissions from service mutation permissions.
- Separate lab/staging permissions from production.
- Never trust `service`, `tenant`, or `environment` in a request just because it came from Grafana; they are **client-side inputs** and must be verified.
- Never rely on hidden dashboard variables to keep viewers away from out-of-scope resources.
- For system-affecting endpoints, enforce user/role/resource policies and approval workflows where required by the org.

### 6.2. CORS Is Not an Authorization Mechanism

If an action issues browser requests to an API on a different origin, **Cross-Origin Resource Sharing (CORS)** governs whether the request can be sent or its response read. When methods, headers, or content types trigger a **preflight**, the browser sends an `OPTIONS` request and proceeds only per the API's CORS policy.

Common misconceptions:

1. **CORS blocked** does not mean the user lacks backend permissions; it may simply mean browser/origin policy rejects that cross-origin request shape.
2. **CORS allowed** does not prove the request is safe or the user is authorized.
3. Adding `Access-Control-Allow-Origin` on the client side **does not solve** CORS: the destination server must send appropriate response headers.
4. Credentialed cross-origin requests follow specific cookie/header rules; do not assume Grafana cookies are sent to external-domain APIs.
5. If an integration/plugin routes requests through a server/proxy instead of the browser, CORS behavior and SSRF protections differ; verify the **actual execution path**.

Never disable browser protections or open wildcard CORS rules solely to make an action work.

### 6.3. CSRF and State-Changing Operations

**Cross-Site Request Forgery (CSRF)** is the risk of browsers sending unintended authenticated requests. State-changing backends need appropriate defenses such as:

- Never using **GET** for state-mutating operations.
- Enforcing per-object authorization.
- `SameSite` cookie policies and CSRF token / Origin validation when cookie-based auth is used.
- Re-authentication or extra confirmation for sensitive actions per org policy.
- Preventing unauthorized embedding or cross-site invocation.

Exact defenses depend on the auth architecture; Grafana does not substitute for endpoint protections just because a request originated from a visualization.

### 6.4. Never Place Secrets in Dashboards

Never put **API keys, bearer tokens, passwords, session cookies, or secrets** into:

- Data link URL query parameters.
- Action bodies/headers if viewers can inspect those configurations or export dashboard JSON.
- Custom variables, hidden variables, or field mappings.
- “Friendly” service names or panel descriptions to bypass access checks.

Dashboards can be exported/provisioned, config read permissions can be broad, and URLs end up in browser history, reverse-proxy logs, or tickets. Interpolated data values can also contain sensitive information.

If an API needs credentials, use a **supported integration mechanism controlled at the appropriate layer**, ensuring credentials are never leaked to viewers and support rotation and audit. Never build an unauthenticated open proxy just to let an action run.

### 6.5. Which Side Calls the Endpoint?

Not every Grafana version, plugin, or Action type shares the same execution path. Before diagnosing CORS/auth, document:

| Question | Impact |
| --- | --- |
| Does the request go straight from the **browser** or via **Grafana/plugin backend**? | CORS, target network address, credentials, logs, and proxy rules differ |
| Can users inspect the action's URL/headers/body? | Dictates what must never be placed in configuration |
| Does the endpoint restrict hostnames/paths? | Reduces misrouting/SSRF risk on the server side |
| **Whom** does the API authenticate? | Avoid sharing high-privilege write access across all dashboard viewers |
| How are request timeouts/retries handled? | Side-effecting tasks need duplicate protection |
| Does the API audit by user and request ID? | Required for investigation and accountability |

If calling an API requires heavy security policies or approvals, a navigation link to a **dedicated business tool** is usually the better design.

## 7. Operational Safety: Confirmation, Idempotency, and Audit

An action capable of changing state must be engineered as an **operational workflow**, not just a link.

### 7.1. Clearly Confirm Action, Target, and Environment

Confirmation messages (when supported by UI/action or the target tool) should help users verify:

```text
Action: Record test observation
Environment: lab
Service: checkout
Target: selected event ID
Effect: creates one lab record; does not alter workloads
```

“Are you sure?” is far too vague when a wrong variable could aim the payload at production. For sensitive tasks, **in-UI confirmation does not replace backend approvals**.

### 7.2. Idempotency: Does Clicking Twice Create Two Tasks?

A request can be sent twice because:

- The user double-clicked.
- The browser stalled and the user clicked again.
- Infrastructure retried on timeout.
- Dashboard refresh or a misconfigured client trigger re-fired.

For write APIs, backends should enforce an **idempotency key** or deduplication rule. For example, passing a unique `incident_id` and `operation_id` lets the endpoint ensure repeated submissions do not create duplicate tasks. Build this **in the backend**, rather than merely disabling a UI button after click.

**Note:** POST is not inherently idempotent; PUT is usually designed idempotently per HTTP semantics, yet always check the real API contract. Operations like “increment counter” or “open new ticket” can cause duplicates if called twice without deduplication.

### 7.3. Request ID, Audit, and Progress Tracking

For important actions, backend logs should record:

- Caller identity and auth mechanism (respecting data protection policy).
- Timestamp, action origin/path, request or correlation ID.
- Requested operation and target, with service/environment/tenant.
- Authorization and validation outcome.
- Acceptance, progress, and final status.
- Denial reasons and rollback details when applicable.

Never log secrets; redact as required by policy. On `202 Accepted`, provide a **status lookup path** instead of showing immediate final completion.

### 7.4. What Happens When Responses Time Out?

```mermaid
flowchart TD
    C["User confirms action"] --> R["Send request with operation ID"]
    R --> B{"Did backend receive it?"}
    B -->|Unclear due to timeout| X["Query status via operation ID"]
    B -->|Yes| A{"Authorized and valid?"}
    A -->|No| E["Show error; do not claim completion"]
    A -->|Yes| S["Write audit and process"]
    S --> T{"Completed?"}
    T -->|Not yet| P["In progress; open status page"]
    T -->|Yes| F["Verify final state"]
    X --> T
```

**Never auto-retry a side-effecting action after timeout** without checking the first request's status or ensuring idempotency. This is a fundamental difference from viewers refreshing an investigative dashboard.

## 8. Binding Actions to a Row/Point: Standardize the Payload

When a visualization supports Actions with interpolated data, designers must ensure payloads pull **exact data fields**, not incidental display text.

Suppose a lab Table has:

| service_id | service_name | environment | event_id | error_ratio |
| --- | --- | --- | --- | ---: |
| `checkout` | Checkout API | `lab` | `evt-1001` | 0.08 |
| `inventory` | Inventory API | `lab` | `evt-1002` | 0.03 |

The lab API defines (hypothetically) an event recording command:

```http
POST /v1/lab-observations HTTP/1.1
Host: api.lab.example.test
Content-Type: application/json

{
  "event_id": "evt-1001",
  "service_id": "checkout",
  "environment": "lab",
  "kind": "acknowledge-test"
}
```

**Not every Action UI allows custom bodies or identical Table interpolation syntax.** Where dynamic field values are supported, authors can map `event_id` and `service_id` from the **clicked row**. Inspect the actual body/request before using; if a panel supports only links and not actions, use the destination tool rather than trying to turn data links into API mutations.

### 8.1. Common Payload Mistakes

| Mistake | Consequence | How to check |
| --- | --- | --- |
| Using `service_name` instead of `service_id` | API matches wrong target | Compare backend contract with real fields |
| Using `error_ratio` as `event_id` | Wrong operation identifier | Inspect field mapping on clicked row |
| Taking dashboard variable `app` instead of row value | Clicking `inventory` sends `checkout` | Test at least two different rows |
| Sending `0.08` under key `error_percent` | API reads 0.08% instead of 8% | Standardize 0–1 vs 0–100 per schema |
| Sending `from`/`to` in wrong epoch unit | API parses invalid time range | Confirm seconds vs milliseconds |
| Inserting unencoded/unescaped raw special chars | Invalid URL, header, or JSON | Use supported encoders and formatters |
| Missing unique event ID | Duplicate calls or wrong event | Add canonical key and verify 1:1 mapping |
| Letting user-supplied Text pick endpoint | Could send requests to wrong target | Allow only endpoint allowlists/trusted routing |

### 8.2. Never Treat Raw Telemetry Fields as Commands

Metric labels, log fields, or URLs may contain content generated by external systems or users. Never use untrusted values to:

- Arbitrarily assemble hostnames, paths, and methods calling sensitive endpoints.
- Inject raw JSON/headers without schema validation and escaping.
- Select production tenants/clusters from a field the caller lacks rights to.
- Skip confirmation just because “the field came from a data source”.

**Data links** need encoding and view permissions; **API actions** additionally need input validation and independent authorization. If an endpoint acts as a server-side proxy, restrict target addresses to prevent **Server-Side Request Forgery (SSRF)** when inputs influence URLs.

## 9. Interactive Scenario: Metrics → Logs → Traces

The recommended observability investigation model **moves from aggregate metrics to detailed evidence** without altering system state between read steps.

### 9.1. Step 1: From Prometheus Time Series

Panel “HTTP 5xx ratio — checkout” uses hypothetical PromQL:

```promql
sum(
  rate(
    http_requests_total{
      environment="prod",
      service="checkout",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum(
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[$__rate_interval]
  )
)
```

Raw ratio is **0–1**; Grafana Unit Percent (0.0–1.0) displays `8%` when raw = `0.08`. The error point at 10:05 is a **ratio over a rate window**, not a trace ID.

**Appropriate link:** open “Checkout detail” dashboard preserving service/environment and From–To, or open Explore Loki covering a window around the error point.

### 9.2. Step 2: Find Related Logs

In Loki, illustrative LogQL:

```logql
{service_name="checkout", environment="prod"} |= "timeout"
```

The log query uses `service_name` instead of `service` if Loki is instrumented that way. Matching log lines in the window may contain `trace_id`, `request_id`, or error messages narrowing hypotheses.

**Appropriate link:** from a log **with a valid `trace_id`**, open the corresponding Tempo trace. Never pass the string `timeout` or p95 as a trace ID.

### 9.3. Step 3: Open Tempo Trace Detail

In Tempo, the on-call engineer needs the exact **Trace ID, data source UID, tenant, and relevant time**. TraceQL searching by service in supported versions looks like:

```traceql
{ resource.service.name = "checkout" }
```

However, to open **one specific trace**, use a real Trace ID from logs or search results and the route provided by the plugin/data source. A service query returns a set of traces rather than identifying the failing request.

**Appropriate link:** open trace detail to inspect span durations, retries, and inter-service calls. This is a read operation, not an API action to restart a workload.

### 9.4. Step 4: When Operational Action Is Needed

If after reviewing evidence the on-call engineer wants to open a ticket, acknowledge, or request intervention:

1. Read the runbook and change policy.
2. Verify whether the incident is actually production/tenant and check user permissions.
3. Prefer **navigating to the incident/change management system** if full approvals and audit live there.
4. Use a **Grafana Action** only if the endpoint and version support matching auth/confirmation/audit/idempotency controls.
5. Inspect outcomes in the business tool; never assume an HTTP response proves the desired consequence completed.

The boundary between **inspecting evidence** and **making changes** must be obvious in button labels, placement, and interaction design.

## 10. Configuring Navigation Links Through a Testable Workflow

Menu/control names vary across classic Grafana, newer versions, and visualizations. This workflow lists **operational steps to verify**, not a claim that every instance places buttons identically.

### 10.1. Choosing the Right Link Type

1. **Define destination:** dashboard, Explore, runbook page, or trace detail?
2. **Define context source:** a Time series point, a Table row, or the whole panel?
3. If row/point fields are required, prefer **Data links** on supported visualizations.
4. If the link applies generally to the whole panel, consider a **Panel link**.
5. If providing a doorway from an overview dashboard to another dashboard, consider a **Dashboard link**.
6. Give the link a title stating its exact behavior, e.g., **“Open logs for this service”**, **“Open trace”**, **“View runbook”**.
7. Set URL, variable interpolation, from/to, and data source per version capabilities.
8. Save and **click from at least two different targets**, then verify the actual received destination URL.

### 10.2. Links Must Transfer the Right Target

A Table has two rows:

| service | 5xx ratio |
| --- | ---: |
| checkout | 8% |
| inventory | 3% |

Clicking `checkout` must open `checkout`; clicking `inventory` must open `inventory`. If both open `checkout`, the link may be reading the **current dashboard variable** instead of the **clicked row's field**, or `service` was hardcoded.

On visualizations exposing `${__data.fields["service"]}` in data link context, that field can pass `service`. Still verify that **the real field named `service` survives transformations** and check URL encoding support. Never assume that because a Table displays column “Service”, the internal field is named `service`.

### 10.3. Links Must Transfer the Right Time Range

Suppose the engineer investigates 10:00–10:15 UTC. If the link opens Explore with default “Last 15 minutes”, someone opening it at 11:30 misses the past incident. For past incidents, preserve:

```text
From: 2026-12-01T10:00:00Z
To:   2026-12-01T10:15:00Z
Time zone: UTC
Service: checkout
Environment: prod
```

When passing into Grafana dashboard URL parameters, time values can use epoch milliseconds; external APIs may expect ISO 8601 or epoch seconds. **Translate to the exact format required by the destination API**, rather than passing raw tooltip text.

### 10.4. Opening a New Tab Must Not Lose State

Some links support opening in a new tab, helping engineers keep the overview dashboard open. That is a UX option, not a security feature. Whether opening in the same tab or a new tab, verify:

- The user has permission to view the destination resource.
- Destination queries and variables load accurate Values.
- Redirects do not strip `from`/`to` or `var-...`.
- Destination data source/tenant is actually the intended one.
- The link contains no sensitive data unsuitable for browser history.

### 10.5. Designing Links After Transformations

For example, Query A returns field `service_id`, then transformation **Organize fields** removes it, leaving only `service_name`. A data link expecting `${__data.fields["service_id"]}` may no longer have the data needed to interpolate.

Before dropping identifier columns:

1. Verify which fields the data link context sees.
2. Distinguish **hiding visually** from **removing from data** per visualization features.
3. If the destination API/dashboard requires an ID, preserve access to that ID via verified fields, labels, or variables.
4. Never use display names as IDs just to avoid fixing the pipeline.

This is a direct intersection between the **Data Transformations** and **Interactive Links** chapters.

## 11. Configuring an API Action in a Lab Environment

An Action must be designed from the **endpoint contract**, not from where buttons sit in Grafana.

### 11.1. API Preparation Steps

Before creating an action in Grafana, have a team-controlled lab API with an explicit contract:

| Property | Safe lab example |
| --- | --- |
| Goal | Write one test record without altering workloads |
| Endpoint | `POST https://api.lab.example.test/v1/observations` |
| Schema | `event_id`, `service_id`, `environment`, `kind` |
| Scope | Allow only `environment="lab"` |
| Authentication | Per-user auth or org-approved mechanism |
| Authorization | Only roles authorized to log lab events |
| Deduplication | Idempotency key or unique operation ID |
| Audit | Log caller, operation ID, and status per policy |
| Result | Return record ID or operation status |
| Mutated resource | Only permitted test data |

If no lab API or valid permissions exist, **stop at the design/preview stage** and never send requests to guessed external endpoints. Never use production as a testbed.

### 11.2. Grafana Configuration Steps

1. Confirm your **Grafana version and visualization** support Actions where you plan to attach it.
2. Pick a lab Table with unambiguous **event ID** and **service ID**.
3. Open the panel editor and locate Actions/Data links for your version.
4. Use a clear label: **“Record test event (lab)”**, never simply “Run” or “Action”.
5. Choose method and URL matching the API contract. If the UI lacks a needed method/body/header capability, **do not switch methods** to work around it.
6. Map fields from the **selected row** or appropriate variables; prefer technical IDs rather than display text strings if the API expects IDs.
7. Configure authentication/CSRF/authorization via system-supported safe mechanisms; **never embed secrets in dashboards**.
8. If the product supports operation confirmation, state service/environment and outcome clearly; if confirmation is insufficient for side-effecting tasks, **navigate to a dedicated tool**.
9. Save the lab configuration and test once from a row with a valid test event.
10. Inspect the actual client/backend request (where permitted), response, audit record, and task state.

Do not treat a “success” toast alone as sufficient if the backend has no record or returned `202` while the task remains pending.

### 11.3. Mapping Inputs to Exact Fields

Suppose the API accepts JSON body:

```json
{
  "event_id": "evt-1001",
  "service_id": "checkout",
  "environment": "lab",
  "kind": "acknowledge-test"
}
```

If your Action version supports interpolating field values, authors can use fields from the clicked row to build an equivalent request. Note that the JSON above is the **expected post-interpolation payload**, not Actions configuration syntax applicable to every Grafana version.

Test separately from the `inventory` row. If the backend still receives `service_id="checkout"`, the action is referencing the wrong context despite clicking `inventory`.

### 11.4. Intentional Error Testing

An API integration is only trustworthy once failure paths are tested too:

| Test | Expected result |
| --- | --- |
| Send a valid lab event | Backend records exactly one entry, returns ID |
| Send a non-existent event ID | API rejects per contract, records nothing |
| Send `environment="prod"` with only lab rights | Backend denies, causes zero changes |
| Dashboard viewer lacking write rights | API returns proper authz error, state unchanged |
| Re-submit with same operation ID | Does not create duplicate records/tasks if API supports idempotency |
| Request timeout | Path exists to query status before retrying |
| CORS preflight rejected | Action cannot complete via browser; do not loosen CORS recklessly |
| API returns `202 Accepted` | UI does not claim task is finished |
| Payload has wrong type/unit | API validation rejects and displays clear message |

Side-effecting tests must run only against **authorized mock/lab endpoints**. On real systems, follow the API-owning team's policies.

## 12. Case Study: A Misleading “Handle Error” Button

**Hypothetical scenario:** an ops team has dashboard “Checkout SLO”. The error panel displays a button **“Handle”**, originally a navigation link opening a runbook. After an edit, someone converted the button into an API action recording incident acknowledgement in the incident system.

### 12.1. Behavior Before the Change

```text
Click "Handle"
→ Opens runbook page
→ On-call reads escalation criteria
→ No backend incident state mutated
```

### 12.2. Behavior After the Change

```text
Click "Handle"
→ Sends POST to incident API
→ Backend may transition incident to Acknowledged
→ Other on-call teams see the updated status
```

**Core distinction:** the exact same label “Handle” shifted from **reading instructions** to **mutating business state**. Without updating the label/confirmation text and permissions, on-call engineers may click out of habit and trigger unintended side effects.

### 12.3. Second Issue: Lost Service/Environment

Suppose the action hard-coded `service_id="checkout"`, while the Table has multiple rows. An engineer clicks the `inventory` row and the API still acknowledges `checkout`. The bug here is not permissions—it is **clicked-row context mapping**.

### 12.4. How to Redesign

1. Keep the two operations **distinctly labeled**: “View runbook” (navigation) and “Acknowledge incident” (action).
2. For actions, explicitly display **incident ID, service, environment, and effect**.
3. Map exact fields/Values of the **clicked row**, never hard-coded defaults.
4. Backend verifies the caller holds permissions for that current incident and environment.
5. Enforce idempotency or duplicate prevention per API contract.
6. Maintain audit records and post-request state verification.
7. For production, if approvals or reauthentication are required, **route the action to the incident management system** instead of bypassing policy for Grafana convenience.

### 12.5. Evidence for Conclusions

Valid statement: “Previously a navigation link, now a POST action with acknowledgement side effects; redesign and verify per-row payloads.”

Unproven statement: “POST returned 200 so the incident is resolved.” Acknowledgement is **accepting responsibility**, not proof the technical root cause was fixed.

## 13. Diagnosing Links and Actions When Interactions Misbehave

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Link opens right dashboard but wrong service | Used Text instead of Value, or destination variable Name differs | Inspect URL `var-...` and Current selection at destination |
| Click `inventory` yet opens `checkout` | Hardcoded link or used dashboard variable instead of row field | Test at least two rows, inspect interpolated URL |
| Destination dashboard uses current time range | Missing From/To or used relative range | Inspect URL and destination time picker |
| Tempo link opens wrong trace | Passed request ID/non-Trace-ID field | Check log field, ID format, and Tempo UID |
| Explore link returns No data | Wrong Loki labels, environment, data source, or time | Run literal query in Explore |
| Field macro not substituted | Visualization/plugin lacks that context | Check editor suggestions and actual data frame |
| Table link breaks after transformation | ID field renamed/dropped from output | Inspect Data and transformations |
| Link with `&` or spaces truncated | URL not properly encoded | Inspect final URL and destination API |
| Action does not appear in editor | Version/visualization unsupported or missing config rights | Verify actual feature, do not infer from other version docs |
| Action reports CORS error | Cross-origin/preflight blocked by browser policy | Inspect request and server CORS policy |
| Action returns 401 | Unauthenticated or invalid token | Check auth path; never embed secrets in dashboards |
| Action returns 403 | User lacks resource permission | Check API authorization |
| Action returns 404 | Wrong URL/path/resource ID | Compare backend contract with interpolated payload |
| Action returns 400/422 | Payload schema, type, value, or encoding error | Check safe validation errors and schema |
| Action returns 409 | State conflict or duplicate per API | Query operation ID; avoid blind retry |
| Action returns 202 | Backend accepted async job | Open status/polling via authorized tool |
| Double click creates two tickets | API lacks idempotency/confirmation | Implement server-side deduplication |
| Dashboard viewer mutates production | API relied on UI permissions instead of real auth | Lock down API permissions and inspect audit |
| Link/action leaks token or customer ID | Config put secrets into URL/header/JSON | Stop sharing, handle exposure per incident process |
| Links/actions differ after provisioning | UID/hostname/schema/variables changed | Inspect export/import configs and lab instance |

### Layer-by-Layer Debugging Sequence

1. **Intent:** should the action view a page or send an API request?
2. **Context:** which row/point was clicked? Which ID, service, environment, time, and datasource?
3. **Interpolation:** what are the interpolated URL, headers, body, or query parameters? Redact secrets when recording evidence.
4. **Transport:** did the browser or backend send the request; were there preflight/CORS/redirect/timeout issues?
5. **Authentication and authorization:** whom did the endpoint authenticate, and are they permitted on that target?
6. **Backend semantics:** what does the API do, and are method and schema right?
7. **Outcome:** succeeded, accepted for async processing, failed, or unknown due to timeout?
8. **Audit and idempotency:** was operation ID logged; were there duplicates or unintended impacts?
9. **UI/destination:** does the user see accurate status, and did data links keep From–To and filters?

If layer 1 answers simply “read error logs”, stop before designing mutation endpoints. Choosing the right interaction type early avoids complex security flaws later.

## 14. UX Design and Operational Responsibility

A dashboard can hold both navigation links and actions. To prevent on-call confusion, distinguish them clearly in the UI:

| Design aspect | Navigation | Action with side effects |
| --- | --- | --- |
| Label | “Open logs”, “View trace”, “Read runbook” | “Acknowledge incident”, “Create lab request” |
| Description | States clearly which page/source opens | States clearly the operation and state that will change |
| Target | Dashboard UID, Explore, documentation | Endpoint with clear contract and owner |
| Context | service, environment, time, trace ID | Business identifier, environment, operation ID |
| Confirmation | Usually unnecessary for standard reads | Required proportional to risk, via UI or target tool |
| Feedback | Destination page renders right data | Verifiable request status and business outcome |
| Permissions | Page/data source view permissions | Separate permissions for operation/resource at API |
| Audit | Usually per access policy | Should have detailed operational audit |

### 14.1. Never Use Color or Icons as the Sole Signal

Viewers may use small screens, different contrast modes, or misread icons. Text labels **“View runbook”** vs **“Acknowledge incident”** communicate far more clearly than unlabeled green/red buttons. For sensitive actions, explicitly display **environment, target, and consequence** in text.

### 14.2. Reading Data and Changing Systems Are Two Separate Workflows

In an incident investigation workflow:

```text
Detect anomaly
  ↓  navigation
View detail dashboard
  ↓  navigation
Query logs / traces / runbook
  ↓  evidence-based decision
Open change / incident management tool
  ↓  verify permissions, approvals
Submit operation request if authorized
  ↓  verify state, audit, notify
```

If an org-approved Grafana Action exists, it may cover part of the “submit request” step, yet **never eliminates pre- and post-task controls**.

### 14.3. Benefits and Limits of Good Navigation

Navigating with accurate service, region, and time range helps:

- Cut time spent rebuilding context in Explore.
- Avoid comparing production metrics against staging logs.
- Maintain correlation between error spikes and specific traces.
- Help the next shift reproduce queries/incident windows.

However, navigation links do not guarantee:

- Complete logs/traces exist for all requests.
- Recipients have permissions on the destination dashboard.
- One trace reflects service-wide p95.
- A current query reproduces old conditions if retention/instrumentation changed.

**Links are vehicles carrying users to evidence, not the evidence itself.**

## 15. Provisioning and Version Changes

Grafana dashboards can be managed via JSON/provisioning. A link or Action configuration must be treated as an **integration interface** between the dashboard and external systems.

### 15.1. What to Verify After Deploy

1. **Destination dashboard UID:** does the path still match after import?
2. **Data source UID:** do Loki/Tempo/Prometheus UIDs differ between lab and prod?
3. **Variable Names:** does source `app` correspond to destination `service`?
4. **Option Values:** does production backend call `checkout` by the same code as lab?
5. **Field/data link syntax:** does the new version still support the context macros used?
6. **Transformations:** do fields like `trace_id`, `service_id` remain in the data frame for interpolation?
7. **API origin/hostname:** does the action still point to the lab endpoint or was it unintentionally swapped?
8. **HTTP methods and body:** does the current version/plugin preserve the old configuration shape?
9. **CORS/auth/permissions:** does the new environment have matching endpoint policies?
10. **Dangerous operations:** were unapproved mutation configs disabled before rollout?

**Do not assume** an older Grafana dashboard JSON snippet carries Action configurations cleanly across every version or dashboard schema. Export config from a live instance, test-deploy into an authorized lab, read it back, and exercise interactive paths.

### 15.2. Separate Configuration URLs by Environment

For dashboards existing in both lab and production:

| Component | Lab | Production |
| --- | --- | --- |
| Data source | Lab Loki/Tempo UID | Production Loki/Tempo UID |
| Navigation link | Lab Dashboard/Explore | Authorized prod Dashboard/Explore |
| API Action | Mock/lab endpoints only | Disabled unless explicitly approved |
| Credentials | Safe lab mechanism | Prod mechanism and dedicated policy if deployed |
| Filters | `environment=lab` | `environment=prod` |

Avoid hard-coding both endpoints and environments in copied dashboards. **Never let a single Action use an arbitrary variable to switch from lab to production without backend authorization controls.**

### 15.3. Documentation to Hand Over to Operators

A dashboard containing API actions should include:

- List of actions and **endpoint owner**.
- Purpose and impact of each action.
- Permitted user scope.
- AuthN/AuthZ mechanism without exposing secrets.
- How to confirm status and handle timeouts.
- Idempotency, retry policy, and audit location.
- Rollback/escalation procedure (if task can affect systems).
- Checklist when Grafana/plugin versions or API schemas change.

For navigation links, documentation is simpler: dashboard/data source UIDs, Name/Value mappings, time handling, and access prerequisites.

## 16. Lab Exercise: Navigation and Actions Are Not the Same

### Preparation

Use **Grafana lab** with dashboards/panels and, if available, lab Prometheus, Loki, and Tempo. A mock events table with two rows (`checkout` and `inventory`) suffices for links. The API action section **must only be executed when an authorized mock/lab endpoint exists**; otherwise complete the design on paper and mark `NOT_VERIFIED`—never call external APIs on your own.

### Part A — Create a Navigation Link from a Table

1. Create a Table with fields `service_id`, `environment`, `error_ratio`, and `trace_id` if available.
2. Confirm in **Inspect → Data** that link-required fields survive transformations.
3. Create a **Data link** from `service_id` to a detail dashboard having variable Name `service`.
4. Use the clicked row's **actual ID value** to pass `var-service`, not display Text.
5. Pass exact `environment` and From–To.
6. Click `checkout` row, confirm destination dashboard filters to `checkout`.
7. Click `inventory` row, confirm destination switches to `inventory`; compare final URLs.
8. Test a Value containing slashes or spaces in the lab; verify URL encoding.
9. Rename the destination variable Name in a test copy and observe how the old link loses filtering.

### Part B — Metrics → Logs → Traces Navigation

10. In Prometheus Explore, confirm actual metric and service labels rather than using example names if missing.
11. Create a link from the metrics panel to a logs dashboard or Explore Loki with the same service/environment/From–To.
12. Verify that when opened after an incident, **absolute time range** retains the old timestamps.
13. If Loki has logs with a valid `trace_id`, create a data link opening Tempo by that ID.
14. Test a log **missing `trace_id`**; the link must not fabricate or send a wrong ID.
15. On a real trace, check Tempo UID/tenant and span timestamps.
16. Document cases where links yield no data due to retention, sampling, or permissions, distinguishing them from syntax errors.

### Part C — Design the Action on Paper First

17. Pick a task **with zero infrastructure mutation**, e.g., creating a test observation record “acknowledge-test” in a mock API.
18. Document method, endpoint, input schema, authentication, authorization, idempotency key, expected response, and audit fields.
19. Document boundaries: `environment="lab"` only; production requests denied.
20. Design an action label with clear consequences and a pre-send confirmation plan.
21. Verify whether your Grafana version/visualization actually supports the Action type you need.

### Part D — Test the API Action When **Authorized**

22. Configure the Action to the exact mock/lab API; never embed tokens or secrets in dashboard JSON.
23. Map `event_id` and `service_id` from the clicked row, never hard-coding `checkout`.
24. Send one valid lab event after confirming the operation; inspect request and API response.
25. Confirm the backend logged **exactly one record** with the chosen event/service/environment.
26. Click a different row and verify the transmitted ID changes.
27. If the lab backend supports it, resend the same `operation_id` and confirm deduplication works.
28. Test an invalid payload schema or an unauthorized lab user; the API must reject per policy.
29. If CORS errors occur, analyze origin, preflight, and endpoint policy; **do not disable protections** just to “make it run”.
30. Test a `202 Accepted` response or simulated timeout on the mock backend and state how to query status instead of blind-retrying.

### Part E — Configuration Handover

31. Compare **labels, interaction flow, and outcomes** of the navigation link vs the Action.
32. Confirm users with dashboard View permissions **do not automatically hold API action permissions**.
33. Record dashboard UID, data source UID, Grafana version, destination URLs, variables, and permissions (no secrets).
34. If using provisioning, reload the lab dashboard and retest two rows/links plus one authorized action.
35. Summarize PASS, FAIL, and NOT_VERIFIED cases; never claim an Action is production-ready solely because the UI was configured without backend verification.

### Result Sheet

| Item to record | Result |
| --- | --- |
| Grafana version and visualization | … |
| Source and destination dashboard UIDs | … |
| Data source UIDs, tenant/environment | … |
| Source variables, destination variables, and option Values | … |
| Absolute From–To and timezone | … |
| Do `checkout` and `inventory` data links carry right Values? | PASS / FAIL |
| Do Loki/Tempo links preserve right context? | PASS / FAIL / NOT_VERIFIED |
| Did data point/field macros interpolate properly? | PASS / FAIL |
| Action support on live instance | Yes / No / NOT_VERIFIED |
| Mock endpoint, method, schema, side effects | … |
| Backend authentication and authorization | PASS / FAIL / NOT_VERIFIED |
| Confirmation and idempotency | PASS / FAIL / NOT_VERIFIED |
| Request ID/audit and final outcome | … |
| CORS/network errors explained? | PASS / FAIL / NOT_VERIFIED |
| Zero secrets/production side effects | PASS / FAIL |
| Final status | PASS / FAIL / NOT_VERIFIED |

**Pass criteria:** learners demonstrate a **navigation link** opening the right dashboard/Explore for two different services while preserving time range and context; and explain why an **API action** requires a contract for method/body/auth/side effects/confirmation/audit rather than just a URL. If a mock lab API exists, they verify backend delivery and controlled error/duplicate handling. Never perform risky actions in production to prove understanding.

## 17. Self-Check Questions

**1. How do Data links and API Actions differ?**  
Data links **navigate** to a resource for viewing; API Actions **send requests to endpoints**, potentially causing side effects. Judge by intent and API contract, not merely the click.

**2. Is opening a runbook from a panel an API-calling action?**  
It is a navigation/panel link if it merely opens a guide page. The browser using HTTP GET to load a webpage does not make it an Action in the API-invocation sense.

**3. Is HTTP GET always safe and POST always state-changing?**  
You cannot conclude from method alone. By HTTP semantics, GET is expected to be safe/read-only, yet backends must enforce that; POST can serve many request types. Read the endpoint contract and actual side effects.

**4. If a user can View a dashboard, can they call an API updating incidents?**  
No. The API must authenticate and authorize every action and target; UI permissions do not replace backend authorization.

**5. Does a blocked CORS request mean the API verified the user lacks permission?**  
No. It may be browser cross-origin/preflight policy. CORS and authorization are two separate mechanisms.

**6. Why not embed an API token inside an Action header in dashboard JSON?**  
Because viewers, exports, provisioning, or logs may expose the configuration. Secrets belong in properly protected integration layers.

**7. Source dashboard has variable Name `app`, destination has Name `service`. Does the URL use `var-app` or `var-service`?**  
Use `var-service` with a valid Value, because the parameter addresses the **destination variable's Name**.

**8. A Table has two rows; clicking `inventory` always opens `checkout`. What should you check?**  
Check if the link hard-coded `checkout` or read a dashboard variable instead of the **clicked row's field**; inspect post-interpolation URLs and transformations.

**9. Does a Data link to Tempo from an 8% HTTP error ratio automatically know the trace ID?**  
No. A ratio is an aggregate metric, not a request identifier. You need a real Trace ID from logs, exemplars, or compatible trace data.

**10. Does an Action returning `202 Accepted` prove a rollback/acknowledgement completed?**  
Not yet. It only confirms the request was accepted for processing per API contract; check final status.

**11. Why is idempotency necessary when an action has side effects?**  
Because users or networks may resend requests; without deduplication, multiple unintended tasks/tickets could be created.

**12. Is one “Handle” button good for both opening a runbook and creating a new incident?**  
No. Both intents carry different impacts; use clear labels/controls and appropriate confirmations.

**13. If a link to logs has the right service yet drops From–To, what happens?**  
Recipients may view the current time window instead of the incident window, falsely concluding no error logs exist.

**14. If Grafana lacks Actions support in the panel being used, what should you do?**  
Use navigation to a dedicated tool or pick a workflow supported by your version; never turn a plain link into a state-changing command.

**15. Can you trust an Action's “Success” toast without checking the backend?**  
Not for critical operations. Verify response semantics, actual system state, and audit records.

## Key Takeaways

**Navigation links answer “where do I open to inspect?”; API-calling actions answer “what request am I sending to execute?”**. Navigation preserves service, environment, time range, data source, and trace ID across dashboards, Explore, Loki, and Tempo without altering business state. An API action can read or create side effects depending on the endpoint, and therefore requires **a request contract, authentication, authorization, input validation, proper confirmation, idempotency, audit, and error handling**. Never infer execution rights from dashboard view permissions, never embed secrets in links/configs, and never turn Grafana into a shortcut bypassing production controls. From a single click, good design makes it immediately clear to on-call engineers **whether they are inspecting more evidence or requesting a system change**, with verifiable results.

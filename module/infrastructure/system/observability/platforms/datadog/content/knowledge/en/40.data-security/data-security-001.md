# Inventorying Telemetry and Sensitive Data That May Be Collected

A team may have already removed passwords from application logs, yet still leave email addresses in URLs, customer codes in metric tags, or profile content in Synthetic test screenshots. Observability data is not just log messages. Every SDK, integration, Agent, and CI tool has its own data generation path, and metadata is also data that must be reviewed.

Building an inventory helps answer: what types of telemetry the system is sending, what fields exist, which operational questions they serve, where sensitive information might appear, and who is responsible for verifying it. This serves as input for selecting data reduction, filtering, masking, access control, and retention measures in subsequent steps.

Datadog receives data through many paths such as the Agent, APIs, integrations, and SDKs. Documentation on reducing data-related risks also mentions tags, resource names/descriptions, and user-generated content, in addition to logs or traces. Therefore, the inventory must follow both automated paths and manually configured paths. [Reducing Data Related Risks](https://docs.datadoghq.com/data_security/).

This lesson uses the `shop-web` application, the `checkout-api` service, the orders database, and a CI pipeline as examples. All illustrative values are mock data; learning does not require copying real data or secrets into an inventory spreadsheet.

## 1. Define the Goal and Boundaries of the Inventory

A telemetry inventory is different from a list of paid products. "Having APM and Logs" only tells you the feature group; to evaluate data, you need to know the specific source, fields, paths, and usage.

| Question | Required Output |
| --- | --- |
| Which source generates the data? | Service, web/mobile app, infrastructure, integration, or CI job |
| Which path does the data take? | SDK/Agent/forwarder/Collector/API and destination |
| Which fields may be sensitive? | Specific field names or locations, not just the product name |
| Why is that field needed? | The investigation, filtering, grouping, or alerting question it supports |
| Is it already collected or only potentially collected? | Status accompanied by evidence and inspected configuration |
| Who owns and decides? | Source owner, processing pipeline owner, and data requirement approver |
| Where are other copies located? | Storage at source, buffers, backends, archives, exports, or sharing channels |

Choose a boundary specific enough to be completable, such as "production checkout flow, including browser → API → database and service release CI." Applications outside the scope are recorded as not yet inventoried, rather than extrapolating from a single inspected service.

An inventory can consist of two layers:

- **Data flow layer:** what each source sends, through where, to where, and who owns it.
- **Notable field layer:** each field or content type with its own purpose, sensitivity, collection status, and evidence.

A log sample containing multiple fields can help verify multiple inventory rows, but you should not collapse email, trace ID, and duration into a single "payload" row and assess them at the same level.

## 2. Classify by Intended Use and Sensitivity Level

The classification here is a technical convention for discussion within the organization, not a legal conclusion for every jurisdiction. A field may belong to multiple groups, and the final handling level must follow the system's data policy.

| Group | Examples Possibly Found in Telemetry | Questions to Ask |
| --- | --- | --- |
| Authentication secrets | Passwords, access tokens, session cookies, private keys, API/application keys with corresponding permissions | Is this content needed for observability, or is only the authentication error type needed? |
| Identifying/contact information | Email, phone number, address, user/account ID, IP depending on context | Is it necessary to identify an individual, or only to correlate an execution? |
| Restricted business content | Shopping cart, contract pricing, profile data, internal notes, user documents | Can this be replaced with an operation type, result code, or count? |
| Internal technical information | Hostname, path, database/table name, service structure, unreleased project name | Who needs to see this, and is the sharing location appropriate? |
| Correlation identifiers | Trace ID, span ID, request ID, session ID | What other sensitive data can it link to? |
| Operational measurements and metadata | Duration, status, env, service, version, region | Do attached values or tags carry out-of-scope data? |

Do not evaluate solely by field name. `message` may contain a generic sentence or the entire request body. `customer_id` may be an internal code yet still resolve back to a customer. `resource.name` may be a normalized route or a path containing user data.

### 2.1. Indirectly Linkable Data Must Still Be Recorded

A random ID that does not display a username can still be looked up in another system. Clearly record its linkability, who has permission to perform that lookup, and the purpose for retaining the ID.

A hash or a transformed value does not by itself prove the data has lost all identifiability. For example, emails have a predictable value space, and a stable hash can still correlate multiple activities. The inventory should record the transformation, where it is performed, and the remaining linkability, rather than simply marking "hashed → no longer sensitive."

### 2.2. Distinguish Collection Credentials from Observed Data

Keys used by the Agent or CI jobs to send data are configuration assets that need management; key values should not become a field in application telemetry. Record a reference to the secret store or owner—do not copy the key value into the inventory.

A RUM browser client token has a different role and characteristics than a backend API key: Datadog documentation describes it as present on the client side to send data to the corresponding application. Do not use the generic name "token" to treat all types as having the same permissions or handling requirements. [RUM Data Security](https://docs.datadoghq.com/data_security/real_user_monitoring/).

## 3. Review by Telemetry Group

The following tables are checklists of places to inspect, not assertions that every product or configuration automatically collects all of that content.

### 3.1. Logs

| Location | Examples to Review |
| --- | --- |
| Free-form message | Exceptions concatenating input, validation messages, debug strings |
| Structured attributes | Request/response fields, headers, user/account context logged by the application |
| URL/path/query | Email, record ID, access token in the path or query string |
| Stack trace | Message, path, filename, or information concatenated into an exception |
| Infrastructure context | Host, container, filename, service, and tags |

Datadog can receive many log formats chosen and sent by sources. Measures at the Agent, Scanner, or pipeline sit at different points along the data path; the inventory must identify where the original content appears before being processed. [Log Management Data Security](https://docs.datadoghq.com/data_security/logs/).

Do not only open error logs. An info line for "incoming request" may contain the payload, while the error line only has an error code. Temporarily enabled debug modes and logs from reverse proxies, gateways, or libraries must also be included in the source scope if they feed into the same stream.

### 3.2. Traces and Span Attributes

Check URLs, resource/span names, error messages/stacks, user tags, custom attributes, and fields added by instrumentation libraries or application code. Headers, queries, or payloads need to be reviewed according to actual capabilities and configurations—do not assume defaults are identical across languages.

Datadog notes that SDK data can include personal information in URIs, IPs, login IDs, or database statements; collection and obfuscation behavior varies by SDK/configuration. Read the documentation for the exact version and inspect the received data. [APM Data Security](https://docs.datadoghq.com/tracing/configure_data_security/).

For example, `GET /customers/{id}` differs from `GET /customers/customer-demo-42`. A normalized route helps analyze endpoints, whereas a concrete path can expose identifiers and increase cardinality. The inventory should record which fields retain normalized form and which fields still retain the full URL.

### 3.3. Metrics and Tags

Metric values are typically numeric, but metric names and tags can carry information. Check custom metrics, integration metrics, and measurements generated from logs/traces.

An example to evaluate:

```text
checkout.request.duration{env:prod,service:checkout-api,region:region-a}
```

compared with a design that attaches email to a dimension:

```text
checkout.request.duration{customer_email:demo-user@example.test}
```

This is illustrative notation for a metric and tag, not a command to send data. The email field is unnecessary for latency-by-service questions; it also creates many tag combinations when applied across many users.

Tags are dimensions used for filtering, aggregating, and correlating telemetry. Because they accompany multiple products, tag values and assignment sources must be inventoried—do not assume metadata is harmless by default. [Getting Started with Tags](https://docs.datadoghq.com/getting_started/tagging/).

### 3.4. RUM and Session Replay

RUM includes session, view, resource, error, and action data. Places to inspect include URL/referrer, query strings, custom context, user/account attributes, and application-defined action names. Do not assume frontend telemetry contains only performance metrics. [RUM Browser Data Collected](https://docs.datadoghq.com/real_user_monitoring/application_monitoring/browser/data_collected/).

For Session Replay, review pages or screens with profile data, user content, and elements with privacy overrides. Record the actual SDK/platform and privacy settings. Do not use a screenshot of a login page to conclude that all business pages are protected the same way.

Datadog notes that Session Replay masking processes content directly on the device and masked values are not sent in their original form; this is a replay-specific mechanism. Do not infer that the same content has been removed from RUM events, browser logs, or URLs just because the replay portion is masked. [Session Replay Privacy Options](https://docs.datadoghq.com/session_replay/privacy_options/).

For example, the `/profile` page might mask visible content in replay while a custom action is still named with an email by application code. The two data paths require two separate inventory rows or pieces of evidence.

### 3.5. Database Monitoring and Queries

Check query samples, normalized queries, explain plans, and schema metadata according to the database/integration in use. Datadog obfuscates bind parameters in DBM data, but table, column, index, or database names containing sensitive information are not obfuscated in the same way. [Database Monitoring Data Collected](https://docs.datadoghq.com/database_monitoring/data_collected/).

For example, a query whose literals have been replaced with `?` can still contain a per-customer generated table name. Seeing that parameters are replaced is not enough to mark the entire query content as non-sensitive. You must also distinguish DBM queries from SQL strings that the application logs itself: the two paths may use different processing mechanisms.

### 3.6. Infrastructure, Containers, Processes, and Profiling

Check hostnames, labels/tags, paths, process commands/arguments, and metadata allowed by integrations. Live Processes provides process data; command names and arguments must be reviewed in the corresponding scrubbing configuration. Do not assume every custom argument name is automatically recognized as a secret. [Live Processes](https://docs.datadoghq.com/infrastructure/process/).

For profiles, data includes function names/call stacks along with dimensions such as service, version, host, or runtime for performance investigation. Record the actual profile source and tags; do not treat the profiler as a mechanism that automatically captures every variable or all application memory. [Profile Visualizations](https://docs.datadoghq.com/profiler/profile_visualizations/).

Internal technical information may need to be restricted based on context, even if it contains no personal identity. For example, a project name or hostname describing an unreleased product still requires an owner to assess sharing intent.

### 3.7. Synthetics and CI/CD

Synthetic tests have configurations/variables, request data, and results depending on test type; artifacts can include screenshots, snapshots, errors, and resources. Inventory both test inputs and retained results, especially when using logged-in accounts. [Synthetic Monitoring Data Security](https://docs.datadoghq.com/data_security/synthetics/).

Using test data does not mean artifacts are guaranteed free of real data. A test account might access an environment with mixed data, or a screen might display content other than the fields the test interacts with.

For CI/CD, inspect branch names, pipelines, jobs/tests/suites, Git metadata, error output, and job logs according to enabled features. JUnit XML can contain test names, results, duration, and error output; the uploader can also send metadata or log content depending on configuration. [JUnit XML upload](https://docs.datadoghq.com/tests/setup/junit_xml/).

For example, a parameterized test using a real email as the case name puts that information into the report even if test code never calls a logger. A test exception might concatenate the entire actual response. Test names and output therefore must be reviewed as data.

### 3.8. Datadog User-Generated Content and Copies

The inventory must also ask about dashboard/monitor names, notebooks, incident notes, event messages, attached images, and exported data under current workflows. An engineer might accidentally copy a payload into an incident description after automated collection paths have already reduced the data.

There is no need to inventory every pixel of every dashboard. Identify the content types, who can create/share them, and which scenarios are likely to carry sensitive data. If logs are forwarded to another storage system or notification channel, record that as a separate destination rather than only marking "already in Datadog."

## 4. Map the Path to Know Where Original Data Appeared

A simple diagram for the illustrative flow:

```mermaid
flowchart LR
    B["Browser SDK"] --> R["RUM / Replay intake"]
    A["checkout-api"] --> L["Local log / stdout"]
    A --> T["Tracing SDK"]
    L --> F["Agent / forwarder / pipeline"]
    T --> F
    F --> D["Datadog organization/site"]
    R --> D
    C["CI uploader / integration"] --> D
    D --> X["Archive / export / notification if configured"]
```

This is a sample diagram, not a mandatory architecture. Each system must substitute its actual paths; some sources go through a Collector, while some SDKs or APIs send directly and do not go through the same Agent.

For each step, ask:

1. Was original data already created or written to disk/stdout?
2. Are there buffers, spools, log files, or artifacts at intermediate steps?
3. Does transformation, removal, or masking happen before or after leaving the source environment?
4. How many destinations receive it, and which version does each destination retain?
5. Who can view the data at each step, and for what retention period?

The key point is the processing location. Masking at the backend after sending is not the same as preventing original content from leaving the browser/host. Masking at a collector also does not remove data from the source log file. The inventory must describe pre-processing locations, not only the final UI.

If Scanner is used, record the exact deployment type and scope. Sensitive Data Scanner documentation distinguishes cloud processing from processing within the customer's environment; with cloud scanning, data has already left the environment before redaction occurs. Capabilities and actions also depend on the data source. [Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/).

## 5. Design an Inventory Row Sufficient for Decision-Making

It is not necessary to create a row for every stable numeric field. You can group fields that share the same purpose, owner, and handling level; fields with different sensitivities or paths should be separated.

| Column | Content to Record |
| --- | --- |
| Row ID | Identifier to link evidence and follow-up work |
| Source and environment | Service/app/job, env, relevant collector component version |
| Telemetry type | Log, span, metric/tag, RUM event, replay, DBM, artifact... |
| Field/location | Specific attribute name, message, URL segment, DOM area, or artifact |
| Operational purpose | The question the data helps answer |
| Data form and sensitivity group | Description of form/type, sanitized mock example |
| Occurrence condition | Default, custom code, opt-in, temporary debug, error, or specific scenario |
| Path and destination | Sending component, intermediate processing, organization/site, known copies |
| Verification status | Potential / configured enabled / observed / verified not collected |
| Current controls | Handling method, location, scope, and evidence; not just a tool name |
| Access/retention | Policy owner and verified values |
| Action/owner | Keep, drop, normalize, verify further, or risk-reduction task |
| Date/evidence | Inspection timestamp and secret-free reference |

### Example of a Detailed Row

```text
ID: INV-LOG-02
Source: checkout-api / prod
Telemetry: structured application log
Location: http.url in request_received event
Purpose: identify failing endpoint
Sensitivity potential: query string may contain email or session token
Condition: only appears when application request logging is enabled
Path: stdout → service collector → confirmed destination backend
Status: potential; post-processing output not yet inspected
Current control: URL sanitization scope unconfirmed
Proposal: use route for endpoint questions; review need to keep query values
Owner: checkout team; coordinate with collector owner
Evidence: configuration/version reference and mock sample used for verification
```

This row does not claim emails have been sent. It only records a location that potentially contains data along with the gap needing verification. If subsequent inspection shows the value is stripped before egress, update the status and evidence; do not keep a risk label based on initial guesswork.

### What a Row Should Not Look Like

```text
Data: logs
Sensitive: yes
Protection: scanner enabled
Owner: DevOps
```

That description lacks field, purpose, processing location, and evidence. It also does not tell you whether rules cover URLs, messages, and attributes alike, or only a subset.

## 6. Distinguish Potentially Collected from Verified Status

A reliable inventory does not mark every field as "currently collected" merely because product documentation supports it. Conversely, not seeing it in a few samples is insufficient to state the field is never sent.

| Proposed Status | Meaning | Appropriate Evidence |
| --- | --- | --- |
| Potential | Source or feature can generate that content | Design, code path, or documentation for the exact component |
| Configured | Relevant setting is enabled within a specific scope | Verified version and effective configuration |
| Observed | Field/content has been seen at an identified point | Sanitized sample, field path, timestamp, and location |
| Processed in inspected scope | Original value replaced/removed at a verified point | Input/output comparison with mock sample and specific configuration |
| Not collected in inspected scope | Path has been tested for the described scenario | Configuration plus appropriate test; not merely an empty query |
| Unconfirmed | Insufficient data to conclude | Open questions, owner, and next verification step |

These statuses are internal management suggestions, not special values automatically assigned by Datadog to your table.

### 6.1. Record Observation Point and Version Scope

"Masked email" needs to be more specific:

```text
Verified in practice environment, collector config version X,
log event Y: mock value in field Z replaced before sending.
Direct sending path from CI jobs and browser error context not yet verified.
```

Service A's configuration does not automatically apply to service B. A rule on a log file may not process stdout or another API uploader. An SDK upgrade can change fields or instrumentation behavior, so evidence must be tied to the date and relevant versions.

### 6.2. Use Two Complementary Types of Evidence

- **Configuration/design evidence:** shows expected data types and paths.
- **Observation evidence:** shows data actually present after processing steps in the tested scenario.

Looking only at output can miss rarely executed paths, such as error paths or debug mode. Reading only configuration can miss overrides, other sending sources, or fields that do not match rules. Combine both to record status and limitations.

If inventorying a real system, only inspect sources and configurations you are authorized to access. The inventory records spots requiring coordination with owners; it is not a reason to expand permissions or bulk-export data outside the task.

## 7. Verify Using Mock Data and Representative Scenarios

Use clearly identifiable mock data—do not use real secrets to "test the scanner." A sample email under a test domain, a non-privileged marker string, or a practice order ID can help test the flow without creating additional real data in tools.

Example markers:

```text
mock email: inventory-demo@example.test
request marker: OBS-INVENTORY-DEMO-42
mock page content: Telemetry inventory test profile
```

A marker only tests data transmission and transformation under chosen conditions. It does not by itself prove a rule recognizes every email or secret format. If you need to evaluate a specific detector, use a test sample set suited to the rule and follow the team's process.

### 7.1. Choose Scenarios Likely to Produce Unexpected Data

| Scenario | Locations to Inspect |
| --- | --- |
| Successful request | Normal logs, span tags, and custom context |
| Validation error | Whether the error message concatenates input |
| Dependency returns error | Whether client log/exception includes response or headers |
| Login/logout or session expiry | URL, cookie/header handling, and event context |
| Profile or form page | RUM fields, action names, and Replay privacy on that screen |
| Failing test in CI | Report, assertion message, job log, and artifacts |
| Temporary debug enabled in test scope | New fields compared with normal logging level |

You do not need to test every combination on the first pass. Choose scenarios based on inventoried sources and likelihood of generating sensitive data. Clearly note uncovered parts so others do not read a few samples as a system-wide guarantee.

### 7.2. Observe at Multiple Points When Needed

A sample verification run may include:

1. Identify the field, path, and purpose to check.
2. Send a practice action with the marker in an appropriate environment.
3. Inspect the generating source and post-processing output within authorized scope.
4. Check received telemetry along with relevant configured copies.
5. Record the field path, points still containing the marker, points where it was replaced/removed, and test limitations.
6. Update inventory status, owner, and next steps.

If the marker does not appear in Datadog, verify whether the data was generated and received. Sampling, filters, permissions, wrong time range, or wrong source can also yield an empty query. Only conclude a control removed data when appropriate evidence exists for that path.

Similarly, seeing the marker masked in one panel does not prove it is absent from another attribute, an independent log, or an artifact. You must check the locations identified in the inventory rather than relying on visual similarity.

## 8. Choose Replacement Data That Preserves Investigation Value

The goal is not to strip all context. You must retain enough information to correlate requests, identify service/version, and understand outcomes, while avoiding sending unnecessary content.

An illustrative log with an overly broad design:

```json
{
  "event": "checkout_failed",
  "customer_email": "inventory-demo@example.test",
  "request_url": "/checkout?email=inventory-demo@example.test",
  "request_body": {
    "customer_note": "Telemetry inventory test profile content"
  },
  "message": "Checkout failed for inventory-demo@example.test"
}
```

The same question—"which endpoint failed and which processing branch was involved?"—can be served by a narrower design:

```json
{
  "event": "checkout_failed",
  "operation": "create_order",
  "http_route": "/checkout",
  "request_id": "request-demo-42",
  "error_code": "INVENTORY_DEADLINE",
  "item_count": 3,
  "attempt_count": 2,
  "message": "Checkout operation failed"
}
```

Both JSONs are data design examples, not Datadog configurations or mandatory schemas. The second version still needs assessment of IDs and contextually linkable information. It illustrates replacing personal content with operation, route, error code, and necessary numeric data.

| Data Proposed to Keep | Question to Prove Need | Options to Consider |
| --- | --- | --- |
| Email in metric tag | Is latency needed per individual email? | Service, region, operational groups with bounded values |
| Full URL with query | Are query values needed or only the endpoint? | Route and needed parameter names, without keeping out-of-scope values |
| Entire body in error log | Which field explains the error? | Error code, schema/version, count, or validation result |
| Customer name in test name | Is a real name needed to identify the case? | Behavior name and test dataset ID |
| Profile screen screenshot | Which part is needed for verification? | Test data, scoped screenshot, or appropriate privacy settings |
| Command argument containing secret | Is the secret needed or only the mode/target? | Configuration reference and connection status |

The inventory should preserve the rationale for decisions. "Dropped email because it is not needed for latency by endpoint" is more useful than "dropped because sensitive" when a developer later wants to add context back.

## 9. Summarize a Sample Inventory for the Checkout Flow

The condensed table below shows how to separate locations even when they relate to the same data. All statuses are design examples, not confirmations of any account's current configuration.

| ID | Source/Location | Potentially Sensitive Data | Purpose | Sample Status | Next Work |
| --- | --- | --- | --- | --- | --- |
| INV-01 | Browser, view URL query | Email or session token in URL | Identify failing page | Potential | Check URL sanitization in RUM events |
| INV-02 | Browser, custom action name | User content concatenated into name | Identify user action | Unconfirmed | Verify action naming logic |
| INV-03 | Replay, profile area | Content rendered on screen | Understand UI progression | Privacy config recorded, screen untested | Test with mock data and actual overrides |
| INV-04 | API, request log | Body/headers logged by application | Investigate specific errors | Potential per logging design | Select minimal fields and inspect output |
| INV-05 | API, span custom attributes | User/account or request content | Correlate and group requests | Unconfirmed | Review attributes and SDK processing |
| INV-06 | Custom metric tags | Email or individual ID | Group performance | Proposed design not applied | Replace with goal-aligned dimensions |
| INV-07 | DBM, schema/query metadata | Per-customer table name | Understand slow queries | Schema naming unconfirmed | Coordinate with database owner |
| INV-08 | CI, test output | Assertion concatenating fixture data | Investigate failing tests | Observed with mock data | Confirm fixtures do not use real data |

In an actual inventory, each row needs an owner, destination, retention/access information, and evidence references per the full template. Do not treat the condensed table as sufficient for production-wide decisions.

For instance, INV-01, INV-03, and INV-04 may originate from the same user action yet travel along three different paths. Measures for replay do not automatically resolve URL events and request logs. This is why inventorying is done by field/path rather than merely tagging at the application level.

## 10. Prioritize What Needs Handling or Further Verification

After building the inventory, separate observed issues from potential risks. Prioritize based on data type, scope, accessibility, number of copies, and level of certainty.

| Condition | Prioritization Direction |
| --- | --- |
| Active usable secret observed in telemetry | Stop replicating the value; handle per organization secret/incident process and fix the source |
| Unnecessary content observed on a broad-scope path | Identify owner, early data-reduction point, and related copies |
| New feature potentially collecting payload but not yet deployed | Verify and decide scope before broad rollout |
| Correlation field with clear need but unclear policy | Record need, linkability, permissions, and required retention |
| New risk noted in product docs, unknown if feature is enabled | Check configuration before concluding data is present |

If out-of-scope real data is discovered during inventorying, record the data type, source, field, and appropriate control reference; do not copy that value into every ticket, screenshot, or chat to prove it. Remediation decisions must consider copies and related credentials, not merely mask the field for new records and assume old data disappeared.

The inventory also helps balance value and cost. A per-user tag can increase metric combinations, while long payloads/logs increase storage volume and protection surface. Recording specific operational purposes helps drop valueless parts, rather than merely lowering random sampling while still sending full sensitive content in retained samples.

## 11. Maintain the Inventory as the System Changes

The inventory must be updated alongside changes that generate new data:

- Adding SDKs, integrations, exporters, or API sending paths.
- Enabling request/response capture, debug logging, browser headers, or custom context.
- Adding pages, business fields, tests, or artifacts with new content.
- Upgrading SDK/Agent versions or modifying processing pipelines in ways that alter schemas.
- Adding tags, metric-generation sources, or archive/export/notification destinations.
- Changing permissions, retention periods, or the scope of users who can access data.

You do not need to re-inventory every system for every minor change. Identify which rows and paths are affected, and update the corresponding status, date, and evidence. If there is no new evidence after a change, mark it as needing verification rather than keeping an old confirmation as if it were still valid.

Clearly assign three roles: the source owner knows where data is generated; the platform owner knows how it is processed and sent; the data requirement owner confirms purpose and required retention scope. A generic label like "observability team is responsible" is usually insufficient to change logging code or swap test fixtures.

## 12. Practice Exercise and Completion Criteria

Choose a small flow in a learning environment or illustrative design. Start from browser interactions, follow the request to the service and database, then review CI/Synthetic paths if they belong to the selected scope.

1. List telemetry sources and actual or expected sending paths.
2. Select at least one potential sensitive data location in each relevant source.
3. Fill in purpose, data group, occurrence condition, owner, and destination.
4. Distinguish "potential," "configured enabled," and "observed."
5. Use mock samples for representative scenarios to verify in an appropriate environment.
6. Record pre/post-egress transformation points and untested paths.
7. Propose dropping or replacing an unnecessary field while preserving investigation capability.
8. Select follow-up work based on evidence and priority.

The exercise meets requirements when someone else can read an inventory row and know where that data comes from, what it serves, where it might be sensitive, to what extent it has been verified, and who needs to take the next step. There is no need to declare the entire system free of sensitive data based on a small sample set.

A good inventory turns a generic statement like "we enabled data protection" into concrete decisions by source, field, and path. It preserves enough context to operate using metrics, logs, and traces while clarifying which data is truly necessary and which data should be excluded from observability streams.

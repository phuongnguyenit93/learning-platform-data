# Audit Trail and Inspecting Configuration Changes

A monitor for `checkout-api` stops alerting even though error rates remain high. Before changing thresholds, the operations team needs to know whether the monitor was modified, which values changed, which identity performed the change, and whether the change aligns with when alerts stopped. Audit Trail provides evidence of Datadog activity to begin answering those questions.

This lesson guides inspecting configuration changes with Audit Trail, from scoping searches and reading events and diffs to cross-checking against metrics, logs, traces, and deployment history. IDs, timestamps, and JSON below are simulated examples; they do not describe real incidents or accounts.

## 1. Which Part of the Investigation Does Audit Trail Answer?

Datadog Audit Trail records Datadog usage activity within an organization, including API request events and product-specific events. It helps check who did what, when, and to which resource within the scope of events provided by the product. [Datadog Audit Trail](https://docs.datadoghq.com/account_management/audit_trail/).

An audit event is one source of evidence. To conclude which change caused a symptom, combine it with resource configuration state, execution outcomes, and operational signals.

| Evidence Source | Typical Question |
| --- | --- |
| Audit Trail | Was there any activity on Datadog configs during the investigation window? |
| Diff and resource state | Which attributes changed and what is the current value? |
| Metrics, logs, APM traces | How did the system and observability path change? |
| CI/CD, IaC, or change records | Why did automation/users intend to make that change? |
| Post-remediation checks | Has actual behavior returned to expectations? |

A logged write API call does not by itself prove the target configuration updated successfully. A product event for editing a monitor also does not prove the application started failing because of that change. Keep these two relationships separate to avoid conclusions based solely on temporal proximity.

### Do Not Equate with All Types of Audit Logs

Datadog Audit Trail does not replace OS, Kubernetes, cloud provider, or business application audit logs. When investigating AWS configurations or cluster permissions, you need those respective evidence sources; seeing Datadog activity alone does not capture actions outside the platform.

Similarly, someone opening a dashboard does not mean the same thing as editing a dashboard. Queries must select the right action, not merely the right resource name.

## 2. Prepare Scope and Permissions Before Investigating

An investigation kickoff record should state organization/site, target resource, time range, and the question to answer. Searching in the wrong organization or too short a window easily leads to concluding "no changes occurred."

### 2.1. View Permissions Differ from Audit Configuration Permissions

Datadog has `audit_logs_read` and `audit_logs_write` permissions for viewing data and configuring Audit Trail. Investigators need appropriate read access; enabling/disabling or altering audit settings is a separate governance responsibility. [Recommended Secure Configuration](https://docs.datadoghq.com/account_management/guide/secure-configuration/).

Audit Trail setup lives in Organization Settings under Audit Trail Settings. Implementers must confirm enabled status along with actual retention/archiving config. Current documentation lists retention options of 3, 7, 15, 30, or 90 days when enabled; do not infer from another account that the investigated organization shares the same data window. [Audit Trail setup and configuration](https://docs.datadoghq.com/account_management/audit_trail/#configuration).

This is setup knowledge for responsible owners, not a request to change retention during a read-only check. When needing a window past retention, record the evidence limit and inspect previously configured storage locations.

### 2.2. Standardize Timestamps and Identifiers

Clearly state timezones for symptoms, audit queries, and deployment logs. For example, `2026-11-29T02:00:00Z` equals 09:00 in UTC+07:00. A timeline missing timezones can make simultaneous events appear hours apart.

Resources need IDs beyond display names. Monitor names can be edited, or two monitors can share near-identical names. IDs ensure you inspect the right object across events, URLs, and live configs.

Simulated scope template:

```text
Question: why did the checkout error-rate monitor stop alerting?
Organization/site: confirmed in investigation environment
Resource: monitor ID 123456789, display name recorded
Initial time range: 01:30–02:30 UTC on 2026-11-29
Symptom: high error rate from 02:00 UTC, expected notification missing
Accountable owners: checkout ops team and Datadog admin team
```

This template is an investigation record, not an audit event schema and not a query to paste verbatim into an API.

## 3. Read an Audit Event by Evidence Layer

Not every event contains every field. Open an actual event, inspect attributes, and match against the event type before writing detailed filters.

Audit dataset documentation describes attributes such as `@usr.email`, `@http.method`, `@http.status_code`, `@metadata.api_key.id`, along with event/asset fields. HTTP response status belongs to the request; event `status` is separate audit status metadata. [Audit Trail dataset](https://docs.datadoghq.com/ddsql_reference/data_directory/dd/dd.audit.dataset/).

| Reading Layer | Content to Extract | Use in Record |
| --- | --- | --- |
| Time | Event timestamp and timezone | Place on shared timeline |
| Resource | Event name, asset type, ID/name if present | Confirm right target object |
| Action | Created, modified, deleted, or other action | Separate changes from accesses |
| Identity | User/actor, credential ID, delegation info if present | Find accountable person/automation |
| Request | Method, path, response status if present | Distinguish a request from its outcome |
| Configuration | Before/after values or supported diff | Identify operationally meaningful changes |

### 3.1. Authenticated Identity Is Not the Whole Explanation

If an automation uses a service account, the event points to that identity. Connect further to the CI/CD run, IaC config, code version, and change records to learn why automation made the request.

An API key ID is an identifier for cross-referencing, not a secret value to collect. Do not place real keys into queries, screenshots, or investigation reports. Do not conclude an individual manually acted merely because a credential sits under their management scope.

### 3.2. Activity Performed by Agents on Behalf of Users

For Datadog AI agents and action types supporting attribution, `@usr.*` describes the acting agent while the delegating user sits in `@delegator.*`. Querying solely by direct user can miss delegated activity. Coverage varies by agent/action; do not treat missing delegation fields as proof a human acted manually. [Track Agentic Usage in Your Organization](https://docs.datadoghq.com/account_management/audit_trail/guides/track_agentic_usage_in_your_organization/).

Example query by user ID, replacing placeholders with confirmed real IDs:

```text
(@usr.id:<USER_ID> OR @delegator.id:<USER_ID>)
```

Do not assume every custom agent built outside Datadog is classified under the same model. For flows lacking such attribution, inspect credentials, clients, and executing systems at the source.

## 4. Narrow from Action Category to a Specific Resource

Start with a query selecting the right event family in the relevant time window, open one event, then use facets/attributes to narrow down. Do not immediately stack speculative conditions that return zero results.

### 4.1. Check Monitor Changes

```text
@evt.name:Monitor @asset.type:monitor @action:modified
```

This query selects monitor modification events. In Audit Explorer, use Asset ID or Asset Name to select the investigated monitor, then inspect event details. Documentation also includes `created`, `deleted`, and `resolved` actions; `resolved` does not mean a monitor configuration was edited. [Track Monitor Access and Configuration Changes](https://docs.datadoghq.com/account_management/audit_trail/guides/track_monitor_access_and_configuration_changes/).

If no results appear, loosen resource filters, widen the time range, and confirm event schemas before concluding no change occurred. Save the final query and time range so others can reproduce the exact search.

### 4.2. Distinguish from Reading a Monitor

Example finding successful GET requests for a mock monitor ID:

```text
@http.status_code:200 @http.method:GET @http.url_details.path:/api/v1/monitor/123456789
```

This is a read access to a monitor endpoint, not a configuration change query. Datadog's monitor guide filters by path and HTTP status to examine usage. [View monitor usage in Audit Trail](https://docs.datadoghq.com/account_management/audit_trail/guides/track_monitor_access_and_configuration_changes/#view-monitor-usage-in-audit-trail).

A dashboard or check tool might read a monitor many times. Increasing read requests does not prove someone edited thresholds. Conversely, when hunting failed write attempts, do not filter by `@http.status_code:200` and treat excluded failures as nonexistent.

### 4.3. Check Dashboard Changes

```text
@evt.name:Dashboard @asset.type:dashboard @action:modified
```

Select the Asset ID/name of the investigated dashboard. Open the event and use Inspect Changes (Diff) when available to see what changed. For example, a chart losing data might tie to a recently edited query or template variable while collection itself keeps working. [Track Dashboard Access and Configuration Changes](https://docs.datadoghq.com/account_management/audit_trail/guides/track_dashboard_access_and_configuration_changes/).

Cross-check by keeping the same service/env and time range when viewing data. Changing both query and observation window at once makes it hard to tell which factor altered results.

## 5. Read Diffs for Operational Meaning

On events supporting Inspect Changes (Diff), compare before/after configs to identify exact changes. For dashboards and monitors, do not stop at "modified"; inspect attributes tied to the symptom. [Inspect dashboard changes](https://docs.datadoghq.com/account_management/audit_trail/guides/track_dashboard_access_and_configuration_changes/).

Attribute groups to check depend on resource type:

| Change Group | Inspection Question |
| --- | --- |
| Query and filters | Did metric, service/env, aggregation, or time window change? |
| Thresholds | Are values in the same unit as the observed signal? |
| Grouping | Is the alert evaluated system-wide or per group? |
| Missing data handling | Did behavior on no-data change? |
| Notifications | Did recipients, routing, or renotify change? |
| Permissions and sharing | Which identities can still view/edit the resource? |

This table guides reading configurations; it does not assert an audit event always carries diffs for all these fields. When an event lacks needed before/after data, record missing evidence and check managed config sources.

### 5.1. Example Monitor Threshold Change

The two JSONs below are simulated config snippets explaining how to read diffs, not complete payloads to create monitors. In this example, `checkout.error_rate` is defined from 0 to 1; `0.05` equals 5%.

Before:

```json
{
  "query": "avg(last_5m):avg:checkout.error_rate{service:checkout-api,env:prod} > 0.05",
  "options": {
    "thresholds": { "critical": 0.05 },
    "notify_no_data": true
  }
}
```

After:

```json
{
  "query": "avg(last_5m):avg:checkout.error_rate{service:checkout-api,env:prod} > 0.20",
  "options": {
    "thresholds": { "critical": 0.20 },
    "notify_no_data": false
  }
}
```

Two changes need separate analysis:

- Threshold raised from 5% to 20%: the same 8% signal breaches the old threshold yet stays below the new threshold.
- `notify_no_data` switched to `false`: relates to missing-data scenarios; it does not directly explain a window having sufficient data whose value sits below the new threshold.

To conclude on thresholds, verify the signal using the monitor's exact query, aggregation, window, and grouping. An instantaneous 8% point on a dashboard does not prove the monitor's five-minute average is also 8%.

### 5.2. Diffs Are Not a Safe Rollback Button for Every Situation

Do not blindly re-apply all old configs just because you found a diff near incident time. Valid subsequent edits may exist, or automation-managed resources will overwrite manual fixes.

Before fixing, confirm remediation target, current state, and authoritative config source. Afterward, run behavior verification, re-read config, and ensure automation does not re-introduce wrong values. A new audit event proves an action happened, not that the incident ended.

## 6. Build a Timeline and Test Hypotheses

A good timeline places audit events beside operational signals while noting each evidence type. Simulated example:

| Time UTC | Evidence | Initial Interpretation |
| --- | --- | --- |
| 01:50 | Managed config version records threshold 0.05 | A reference baseline to compare |
| 01:55 | Audit event edits right monitor, diff threshold raised to 0.20 | Configuration change before symptom |
| 02:00–02:15 | Value per exact monitor query/window ~0.08 | Signal exceeds old threshold yet not new threshold |
| 02:15 | Expected notification absent in checked channel | Check both monitor state and routing |
| 02:20 | Config deployment job linked to audit identity | Candidate explanation for change source |

A plausible hypothesis is that raising the threshold prevented the alert condition from triggering in the observation window. To raise confidence, verify no other monitor changes occurred, data units match, and grouping, evaluation schedules, or no-data states did not interfere.

If the alert condition was met yet no notification arrived, investigation shifts to monitor state, evaluation delay, downtime/muting, and routing. Audit Trail locates related changes; status and notification evidence must still be checked separately.

### 6.1. Connect to Automation and IaC

Suppose the actor is an IaC pipeline's service account. Inspect the run at that timestamp, commit, and rendered config. If you manually fix the monitor in the UI and the next job re-applies `0.20`, the change was not fixed at the source.

Records should connect the chain:

```mermaid
flowchart LR
    A["Change in config source"] --> B["Automation run"]
    B --> C["Request / product audit event"]
    C --> D["Effective configuration"]
    D --> E["Monitor / telemetry behavior"]
```

This is a chain to verify, not an assumption every system has all links. If commits are missing or runs unreachable, note unconfirmed parts instead of guessing root cause from a service account name.

### 6.2. Separate Creating App Errors from Losing Detection

In the example, changing the monitor is not treated as the cause of payment errors. It can explain why errors stopped firing alerts as before. To find why error rates rose, keep using APM traces, error logs, metrics, and app deploy history.

Similarly, altering a log exclusion filter can stop investigators from finding logs; that does not prove the app stopped emitting logs. Separate system state from observability-path state to choose the right fix.

## 7. Prioritize High-Impact Configurations

An operations team can start with resources directly tied to alerting, investigation capability, access permissions, and data volume. Priority lists should reflect how the organization uses Datadog.

The queries below follow Datadog's event catalog; select time ranges and check against real events in your organization. [Audit Trail Events](https://docs.datadoghq.com/account_management/audit_trail/events/).

| Inspection Scope | Starting Query |
| --- | --- |
| Log Management exclusion filters | `@evt.name:"Log Management" @asset.type:exclusion_filter` |
| Log indexes configuration | `@evt.name:"Log Management" @asset.type:index` |
| Sensitive Data Scanner scanning groups | `@evt.name:"Sensitive Data Scanner" @asset.type:sensitive_data_scanner_scanning_group` |
| Audit Trail settings | `@evt.name:"Organization Management" @asset.type:audit_logs_settings` |

These queries select event categories without automatically classifying any change as unauthorized. Open events to examine action, resource, actor, and changed values when available.

### 7.1. Log Indexes and Exclusion Filters

When indexed log counts or costs shift, check whether filters, retention, or related settings changed. Place audit events alongside ingest/index volume across the same window and sources.

A filter edit is an investigation candidate, not a billing calculator. Source traffic, new services, or logging patterns can also shift volume. Compare actual usage and configs before blaming one event for all fluctuations.

### 7.2. Data Protection Rules

If a scanning group was disabled or its scope changed, determine what data occurred afterward and which other processing layers still cover the path. Do not simply toggle the UI back while ignoring the window where config failed requirements.

The catalog also tracks scanning rule edits. When investigating a specific rule, pick the exact asset type from current events/catalog; do not run a group query assuming all rule edits appear in results.

### 7.3. Monitor Audit Trail Settings Themselves

Audit settings are managed assets: who can edit them, how edits affect evidence windows, and which destinations still receive data. Assign clear owners to monitor this.

Zero events in a narrow query does not prove the audit system is always working. Check current status, data range, access permissions, and storage outside Explorer per deployed design.

## 8. Create Actionable Change Alerts

Audit Trail monitors count events matching a query over a time window and compare against configured thresholds. They use search syntax similar to Log Explorer and are created at Monitors > New Monitor > Audit Trail. [Audit Trail Monitor](https://docs.datadoghq.com/monitors/types/audit_trail/).

Design example: watch deletions of a critical monitor group. Start with the query:

```text
@evt.name:Monitor @asset.type:monitor @action:deleted
```

Then scope down to the exact monitored resources using real attributes/facets. Do not copy an environment tag from telemetry into an audit query when audit events lack that field.

An illustrative condition is count greater than 0 over five minutes, meaning at least one matching event within the evaluated window. Check previews and grouping before saving. This is an example threshold, not a guarantee of instant per-request notifications.

Alert design record:

```text
Goal: detect deletion of protected-list monitors.
Query: action deleted, asset type monitor, verified resource scope.
Condition: at least one matching event in chosen window.
Grouping: chosen per response need, based on fields actually present.
Receiving owner: Datadog admin team and resource owners.
Content: resource, timestamp, actor, and investigation link.
Runbook: verify planned vs. anomalous change,
check impact, and coordinate recovery from authoritative config source.
```

Counting events is not counting independent business changes. One automation might emit multiple requests, retries, or related product events. If wanting one alert per resource/incident, test grouping and notification behavior on test data.

Do not treat an audit monitor as a mechanism preventing changes. Permissions, config governance, and deployment workflows still decide who can modify resources. Alerts are detection steps initiating review and response.

## 9. Search via API and Verify Result Completeness

When needing to reproduce an investigation or gather results programmatically, you can use the Audit API. Endpoint `POST /api/v2/audit/events/search` searches audit events by query and supports pagination; required permission is `audit_logs_read`. Choose the API host for your site and use authentication supported by your client. [Search Audit Logs events](https://docs.datadoghq.com/api/latest/audit/search-audit-logs-events/).

Example body for a fixed simulated window:

```json
{
  "filter": {
    "from": "2026-11-29T01:30:00Z",
    "to": "2026-11-29T02:30:00Z",
    "query": "@evt.name:Monitor @asset.type:monitor @action:modified"
  },
  "options": {
    "timezone": "UTC"
  },
  "page": {
    "limit": 100
  },
  "sort": "timestamp"
}
```

This JSON is an example request body, not a self-executing request. It selects monitors edited in the window without yet narrowing to the scenario's monitor ID. In real usage, add resource filters matching verified event attributes and keep that query in the record.

### 9.1. One Page Is Not the Entire Investigation

Responses may include a cursor for subsequent results. API documentation describes `meta.page.after` along with statuses/warnings; warnings or timeouts can leave results incomplete. Do not report "fetched all events" merely because HTTP succeeded. [Get a list of Audit Logs events — response and pagination](https://docs.datadoghq.com/api/latest/audit/get-a-list-of-audit-logs-events/).

Conceptual flow:

```text
Fix query, from, to, and sort order.
Send first-page request.
Check response, status, and warnings.
Record events and corresponding IDs.
If next cursor exists, pass cursor with identical fixed scope.
Loop until pages exhaust; on error, record retrieved vs. unverified parts.
Cross-check page counts, timestamps, and resources present in results.
```

Do not update `to` to `now` on every loop iteration when targeting a stable evidence set for a fixed window. If needing an extra run for late-arriving events, treat it as a supplemental collection pass, record its timestamp, and deduplicate by event ID.

A very broad query can return huge volumes where relevant items are few. Narrow by known event types and resources, yet retain the initial broad search record to avoid accidentally filtering out critical events.

### 9.2. Do Not Let Collection Tools Expose Extra Data

Tools need only audit read permissions matching the job. Do not grant monitor edit or org admin permissions to an audit export script just to silence permission errors.

Do not log credentials, raw request headers, or URLs holding auth info. Events, queries, and diffs can carry internal details like emails, IPs, resource names, or configs; store outputs in appropriately access-controlled places. Even read-only actions create data copies on the machine running the tool.

## 10. Retain Evidence and Forward to Other Destinations

Audit windows can be shorter than the time it takes a team to notice an issue. Define needed retention windows, storage locations, and retrieval methods upfront; do not wait for an incident to discover whether the organization has archives.

For forwarding, Datadog supports sending JSON audit events to custom destinations using queries to pick events. HTTP destinations require HTTPS; verify support on your active site. [Forwarding Audit Events to Custom Destinations](https://docs.datadoghq.com/account_management/audit_trail/forwarding_audit_events/).

### 10.1. Configured Destination Does Not Prove Complete Delivery

After deploying storage or forwarding, verify a test event with known ID/timestamp appears at the destination. Check forwarding filters, recipient permissions, and error handling across the whole pipeline. A filter selecting only logins will not yield evidence of monitor edits.

Specify which path serves Datadog search, which serves external storage, and who owns each destination. Retention or permissions at one destination do not automatically carry over to other copies.

When exporting CSV or JSON for investigation, save query scope, timezone, and export time alongside it. Do not treat a screenshot of a few rows as a full copy of all window data.

### 10.2. Keep Facts and Conclusions Separate in Reports

Internal record template, not a Datadog audit schema:

```text
Case: checkout-monitor-threshold-demo
Scope: confirmed organization/site, monitor ID, UTC time range
Query: final query used to locate events
Evidence: event IDs, timestamps, appropriate actor/credential IDs
Changes: before/after attributes seen in diffs or config sources
Cross-check: what operational value the exact monitor query/window showed
Change source: verified automation run/commit, or unverified
Conclusion: how far evidence supports the hypothesis
Remediation: where changes were made and accountable owner
Post-remediation verification: effective config, behavior, and real notifications
Limitations: data, windows, or sources that could not be verified
```

A report can conclude "events show threshold changed" while leaving open "who triggered the pipeline remains unverified." Documenting unknowns helps recipients pick up in the right spot instead of mistaking a hypothesis for final truth.

## 11. Diagnose When Changes Cannot Be Found

| Symptom | Check Next | Premature Conclusion |
| --- | --- | --- |
| No events in monitor query | Organization/site, time range, Asset ID, action, and read permissions | Monitor was never modified |
| Many GETs yet no diff | Viewing read requests or product change events? | Visitors modified configuration |
| Failed write request present | HTTP response, related events, target config | Request succeeded |
| `modified` event lacks needed before/after | Does event type carry that data, does config source keep history? | Can fabricate missing diff |
| Actor is a service account | Runs, commits, secret/credential inventory, automation owner | Cannot trace change source |
| User seen in records yet user query insufficient | Delegation and agent/action attribution coverage | Delegated activity did not exist |
| API returns partial results | Pagination, cursor, warnings, timeouts, and query scope | No more events exist |
| Config reverts after manual edit | Automation, IaC, subsequent runs, authoritative source | Manual edit fixed it permanently |
| Config right yet notifications missing | Monitor state, window, data, downtime/muting, routing | Audit Trail is broken |

Finding no events can reflect data, time, permission, or query limits. Once ruling those out while evidence remains missing, state unverified scope explicitly and seek appropriate support—do not turn empty results into guarantees of zero activity.

### Do Not Treat IP or Email as Standalone Proof of Human Actor

IPs may belong to NATs, proxies, or shared runners. Emails/user IDs link to Datadog identities, yet automation or delegation flows still need context. Cross-check these against auth methods and action-originating systems.

The purpose of inspection is tracing change chains to restore operations and improve controls. Avoid blaming individuals based solely on a single actor attribute or proximity in time to an incident.

## 12. Practice Exercise in an Isolated Environment

The exercise uses a test monitor that sends no alerts to real ops channels and a dedicated test dashboard. Practitioners need permissions suited to each action; audit checks use read permissions. Do not test by deleting or weakening production monitors.

### Step 1 — Record Scope and Baseline

Record organization/site, test monitor ID, monitored config, and UTC timestamp. Pick an easily observable change, such as a test monitor threshold or a test dashboard title.

Write expectations before editing: which event type, resource, and attribute differences should appear in diffs. This avoids confirmation bias after seeing results.

### Step 2 — Perform a Controlled Change

Change one attribute on the test resource, recording timestamp and identity used. Re-read the resource config to confirm the edit persisted.

Do not change multiple variables at once when learning correlation. For threshold tests, keep query, units, and window stable to explain results clearly.

### Step 3 — Find and Read the Audit Event

Use a query for the right event family, set time range, then filter resource by ID/facet. Open the event, record ID/time/actor, and inspect diff if available.

Also locate a resource read if needed to distinguish usage requests from edits. Explain why GET queries cannot replace `modified` queries for the initial question.

### Step 4 — Cross-Check State and Config Source

Compare the event with post-change resource state. If automation manages the resource, identify the config source and how it could overwrite the resource.

Restore the test value per practice environment procedures, then re-check events and effective config. Note this as a new change; do not assume reverting erases earlier change history.

### Step 5 — Design Alert and Handover Record

Draft a query/condition for a critical change in test scope, confirm the query matches the right event, and pick an appropriate test recipient. There is no need to send external notifications to finish the design.

Final records must let others reproduce the search, read changed attributes, and understand which impacts were verified. Clearly separate configuration evidence, runtime evidence, and items still needing investigation.

For `checkout-api`, an inspection achieves its goal when the team knows which monitor changed, which attributes changed, which identity/automation was involved, and how alerting behaves after remediation. Audit Trail provides the traceability checkpoints; correlating exact resources, timestamps, and operational signals turns those checkpoints into actionable evidence.

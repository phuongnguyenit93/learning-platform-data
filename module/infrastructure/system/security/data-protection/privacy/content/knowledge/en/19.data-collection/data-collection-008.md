# Collection via Telemetry and Devices

> **Chapter:** Data Collection  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy throughout the personal data lifecycle, from purpose specification, minimization, transparent notice, and data subject rights to Privacy by Design, sharing, retention, deletion, and impact assessments.  
> **Focus:** How software collects data via **telemetry**, browsers, operating systems, devices, sensors, and SDKs; how to specify purposes, minimize capture, enforce choices, and verify what actually leaves the device. Never assume machine data or technical logs are automatically "anonymous" or permitted for every purpose.

## Learning Objectives

After this lesson, learners can:

1. Explain the differences between **operational telemetry**, **security telemetry**, **product analytics**, **device data**, **sensor data**, and **inferred data**.
2. Identify when technical data can be **personal data** because it identifies or links to a person, even without names or emails.
3. Map **collection origin → SDK/client → collector → broker → consumer → warehouse/vendor → retention**, including buffers and flows occurring before user choices.
4. Distinguish **device permissions granted by the OS/browser**, **choice/consent for processing purposes**, **legal basis**, and **data subject rights**.
5. Design event contracts with clear **purpose IDs, field allowlists, data categories, granularity, retention, and recipients**.
6. Apply **privacy by default**, reducing granularity/sampling/aggregation contextually, and avoiding unnecessary fingerprinting or persistent IDs.
7. Control SDKs and events **prior to valid choice**, and when users decline, withdraw, switch accounts, or operate offline.
8. Design checks at **client, API, queue worker, batch, cache, and vendor**, without relying solely on a UI toggle.
9. Build tests and evidence verifying actual collected data, assess risks, conduct DPIAs/PIAs when needed, and handle out-of-scope collection incidents.

## 1. Opening Scenario: "We Only Log Telemetry"

An online learning app launches a screen **"Opt out of usage analytics."** Learner A turns this option off. Product assumes privacy is protected because the UI displays **OFF**.

Yet the analytics SDK initialized immediately on app launch and already transmitted:

- app launch time, viewed screens, and click events;
- an app installation ID persistent across sessions;
- IP address observed by servers or providers;
- OS version, device model, language, and screen size;
- error events carrying partial URLs or typed input;
- user ID after login;
- queued events re-sent upon regaining connectivity.

Engineering responds: "That's just **telemetry**, not a personal profile." This conclusion is **unsafe**. Combining signals links sessions or recognizes the same person. Some SDKs also auto-collect fields the product team never explicitly configured.

> **Key Lesson:** Labels like "telemetry," "diagnostics," "device metadata," or "anonymous events" do not determine the nature of data or processing conditions. Look at **actual values, linkability, purpose, recipients, retention, and individual impact**.

The goal is not deleting all logging. Systems may legitimately need error and security metrics with proper basis, minimization, and safeguards. The problem is **invisibly mixing distinct purposes into the same pipeline**.

## 2. What Are Telemetry and Device Data?

**Telemetry** is information software or devices record to understand system state, performance, errors, usage, or behavior. The term describes **the recording mechanism/source**, not a legal basis.

**Device data** is information relating to the device or runtime environment: platform, configuration, hardware specs, identifiers, network info, sensor capabilities, and hardware signals.

### 2.1. Groups to Separate

| Category | Examples | Privacy Questions |
| --- | --- | --- |
| **Operational telemetry** | API latency, errors, CPU, request counts, app version | Are user IDs or raw payloads needed to measure health? |
| **Security telemetry** | Failed logins, anomaly signals, access audits | Bounded strictly to security purpose, minimal fields, retention? |
| **Product analytics** | Screens viewed, buttons tapped, study funnels | Purpose, collection conditions, and choice rights defined? |
| **Crash diagnostics** | Crash stacks, thread errors, OS builds, breadcrumbs | Do stacks/logs hold tokens, URLs, lesson text, or private data? |
| **Device metadata** | Hardware model, OS, language, timezone, config | Could combinations enable fingerprinting or infer personal info? |
| **Sensor data** | Location, camera, microphone, motion, health sensors | Are continuous, detailed signals and storage genuinely needed? |
| **Network metadata** | IP, hostname, user-agent, request IDs | Who sees it? Linkable to accounts/sessions? |
| **Derived telemetry** | Engagement scores, behavioral cohorts, dropout predictions | Do inferred profiles impact individuals and need dedicated rights/controls? |

These groups **can overlap**. A lesson-open event serving operational reports can simultaneously reach ad systems if uncontrolled. Separate by **purpose** and **recipient permissions**, never using "operations" to cover unrelated behaviors.

### 2.2. Where Can Telemetry Be Generated?

- Browsers: page views, network timings, JS errors, cookies/local storage, permitted browser APIs.
- Mobile apps: UI events, crash reporters, SDKs, install IDs, permission APIs, OS signals.
- Desktop/specialized devices: processes, errors, configurations, hardware signals.
- Gateways and servers: IPs/headers, traces, request metadata, auth events, exceptions.
- Message brokers and workers: retries, queue lags, consumer outcomes, message bodies if mislogged.
- Vendors: analytics, error monitoring, push notifications, CDNs, anti-abuse, cloud observability.

Server-side collection can still capture device or personal data; avoiding a client SDK does not stop servers from observing IPs or user-agents.

## 3. Why Technical Metadata Can Be Personal Data

A value need not contain a name directly to identify or link to an individual. Evaluate **identifiability via reasonable means in context** and applicable law.

### 3.1. Fields with Linkage Risks

| Field or Group | Risk When Combined | Design Note |
| --- | --- | --- |
| `account_id`, `learner_id` | Direct link to learner profile | Send only when purpose genuinely needs it |
| Cookie ID, installation ID, advertising ID | Links events/sessions into long-term history | Review scope, reset ability, and applicable conditions |
| IP or network metadata | Helps identify networks, regions, or trace sessions | Not anonymous by default; may serve security within dedicated scope |
| User-agent, device model, screen, fonts, language | Combinations enable fingerprinting | Never collect and combine fields just to build stable IDs needlessly |
| GPS and timestamp history | Infers home, workplace, habits, sensitive visits | Prefer minimal precision and avoid storing history unless needed |
| Crash stacks, URLs, query params | May leak emails, tokens, course titles, or private text | Sanitize and allowlist before writing |
| Continuous usage signals | Builds behavioral profiles, infers interests or sensitive traits | Define purpose, rights, and consequences for individuals |

**Pseudonymous IDs** reduce direct visibility in some settings yet remain personal data if linkable back. **Hashing an email** likewise does not turn data anonymous automatically.

### 3.2. Inferences Can Be More Sensitive Than Source Fields

A sequence "opened Course X at 23:00, viewed Lesson Y, repeated Module Z" can allow inferring learning challenges or sensitive interests. A "dropout risk" score generated from telemetry can harm learner opportunities if used for consequential decisions.

Thus privacy reviews must inspect **derived data and downstream decisions**, not only **raw events**.

## 4. Start with Purpose Before Picking Measurement Tools

The first design question is not "Which SDK is easiest to integrate?" but **"What do we need to know, and for which purpose?"**

### 4.1. Learning Platform Examples

| Need | Potentially Sufficient Data | Potentially Excess Data | Less Intrusive Solution |
| --- | --- | --- | --- |
| Measure API error rate | Route template, status, latency, coarse timestamp | Request body, email, token, lesson history | Aggregated metrics by route/status |
| Identify buggy feature | Error code, build version, module state | Unfiltered crash dump, full screen and user text | Sanitized stack and error category |
| Count overall course completions | Counts per sufficiently large course/period | Per-person stable IDs in final reports | Source aggregation or bounded processing |
| Optional path recommendations | Completed topics, user-selected interests | GPS location, email history, all clicks | Purpose-specific event/feature store |
| Schedule reminders by timezone | System timezone or manual selection | Continuous precise GPS | Do not request location permission |
| Protect accounts | Auth events, proportionate risk signals | All sensor data and study content | Minimize per threat model and valid basis |

A purpose may have an independent processing basis, or require consent/other conditions under applicable law. **Never assume all telemetry needs consent, nor assume all telemetry is consent-exempt just for being technical.**

### 4.2. Describe Purposes Specifically

**Vague:** "Collect data to improve experience and ensure quality."

**Clearer:** "Collect reduced error codes and response latencies to detect failing APIs, retained per service monitoring policy"; or "collect optional feature-usage events when processing conditions are met, for app usage analysis."

Different purposes yield **different sources, fields, recipients, retention, and controls**.

### 4.3. Do Not Expand Purpose by Renaming Events

A `security.login_failed` event collected for anomaly detection cannot be piped into ad targeting simply by renaming `event_type`. Data reuse must be evaluated against original purpose, applicable law, and real conditions.

## 5. OS Permissions, Consent, and Data Rights: Three Separate Layers

An app requests camera, microphone, or location via OS dialogs. Clicking **Allow** there **does not prove** valid consent for all subsequent processing purposes.

| Layer | What Is Controlled | Example |
| --- | --- | --- |
| **OS/browser permission** | Technical permission for app to access API, hardware, or data group | Allow microphone in pronunciation practice feature. |
| **Purpose-based choice or consent** | Individual's decision on a processing activity under applicable law/design | Allow sending voice clips to cloud pronunciation scoring instead of local processing, under matching conditions. |
| **Legal basis and obligations** | Conditions permitting processing, notice, storage, sharing, and rights fulfillment | Who decides purpose, retention duration, how erasure requests execute. |

### 5.1. Camera Example

A learner opens a certificate QR scanner and grants camera access. The app only needs to read the QR code in-session; it **does not gain rights to**:

- record continuous video;
- send background frames to analytics;
- store all captured frames;
- keep camera active on other screens;
- use images to build facial recognition models.

Design to extract **only the scanned value** when sufficient, release the camera resource immediately, and avoid storing unneeded frames.

### 5.2. Location Example

If the goal is merely setting timezone, prefer system timezone or manual selection. If a feature truly needs location, distinguish **precise vs. approximate**, frequency, tracking duration, and behavior when users decline.

### 5.3. Refusing Permission Does Not Authorize Fingerprinting Workarounds

If a user denies location permission, never silently reconstruct equivalent location via other signals for the same purpose without assessing processing conditions. User-respecting design provides **graceful fallbacks, honest notices, and collection limits** instead of circumventing user choices.

## 6. Device Telemetry Sources and Risk Surfaces

### 6.1. Browsers

Tools can capture page URLs, referrers, viewports, UI interactions, JS errors, or timings. Some data arises naturally in network requests. Cookies/storage and techniques accessing/writing device info may carry **jurisdiction-specific rules**.

Real risks: URLs/queries carrying access codes/emails; form autocapture grabbing typed values; session replay capturing unneeded info; third-party scripts collecting prior to user decisions.

### 6.2. Mobile

SDKs emit lifecycle events, crash breadcrumbs, installation identifiers, push tokens, or device metadata. Permission APIs gate some sources, yet **not all telemetry triggers an OS prompt**.

Risks: SDK initializing prior to privacy screens; apps flushing buffered events after OFF; analytics states desyncing across account switches; push tokens misused.

### 6.3. Desktop and Specialized Devices

Apps can read host environments, OS builds, hardware components, and crash info. When granular diagnostics are unnecessary, keep only **configuration buckets** rather than stable hardware serials.

### 6.4. Backend and Infrastructure

Gateways, CDNs, reverse proxies, and APMs observe IPs, user-agents, trace IDs, routes, request bodies, or error stacks. Even when users disable client analytics, certain technical logs may still be processed for an independently assessed purpose; never repurpose them into optional behavioral profiles.

## 7. Sensors and Sensitive Signals: Collect at Lowest Useful Granularity

| Signal | Potentially Needed For | Over-Collection Risk | Design Alternative |
| --- | --- | --- | --- |
| **Location** | Location-based feature or timezone | Tracking home, work, sensitive venues | Use timezone, coarse area/venue only when needed, no default history |
| **Microphone** | Recording pronunciation practice | Capturing bystanders or private speech | Action-triggered recording, clear indicator, time limit, local processing where fit |
| **Camera** | Scanning codes, capturing work | Capturing faces, surrounding room | Take only needed image/result, no continuous frame uploads |
| **Accelerometer/motion** | Specialized learning interactions | Creating device or activity fingerprints | Reduce frequency, process locally, avoid raw streams if result suffices |
| **Health/biometric signals** | Specialized medical/accessibility features | Sensitive data category and severe harm | Deep assessment, strict scope, matching rights/conditions |
| **Bluetooth/nearby devices** | Pairing study hardware | Inferring location, relationships, movements | Scan only when needed, avoid saving unrelated device lists |
| **Memory/storage/specs** | Performance tuning | Combinations aiding fingerprinting | Use coarse buckets instead of exact specs |

**Never collect sensors simply because APIs exist.** Sensitive data, children, or continuous monitoring can elevate legal scrutiny and impact assessments.

### 7.1. Event-Level Instead of Raw Streams

To record that a learner finished a pronunciation drill, `practice_completed`, rounded duration, and an appropriate result may suffice. Storing raw audio, spectrograms, decibel timelines, or study-room video is not needed by default.

### 7.2. On-Device Processing

Where feasible, processing signals **locally** and sending only minimal results reduces server/vendor data exposure. Still check whether the result remains personal data, how long it is kept, and what can be inferred from it.

## 8. Device Identifiers, Session Identifiers, and Fingerprinting

Organizations often want device counts, anti-fraud, or session continuity. Yet identifiers enable **tracking across time and contexts**.

### 8.1. Distinguishing ID Types

| Type | Meaning | What to Control |
| --- | --- | --- |
| `request_id` | Correlates a single API call | Never use as long-term user ID |
| `session_id` | Correlates one defined session | TTL, scoped boundaries, rotate on logout |
| `installation_id` | Correlates one app install/instance | Reset ability, scope, and retention |
| `account_id` | Directly tied to user account | Use only for purposes needing account identity |
| `advertising_id` | ID for certain ad functions per platform | Platform/legal rules and choices; never assume constant access |
| `device_fingerprint` | Signal combination creating identification | Persistent tracking risk; must justify necessity and applicable conditions |
| `trace_id` | Correlates transaction across services | Prevent traces from becoming long-term user profile keys |

### 8.2. Random IDs Are Not Anonymous

A random string like `install-8f7...` remains a **pseudonymous identifier** if it follows a user across sessions and links to activity histories.

Stripping names/emails from events while keeping a stable ID does not eliminate personal profiling capability. Hashing carries similar limits.

### 8.3. Avoid Persistent IDs When Unneeded

A team wanting "crashes per app version" can use aggregate counts per version and error code, without tracking device IDs across months.

Where anti-abuse genuinely needs IDs/signals, define **security scope, retention, access limits, and objection/rights channels**—never reuse them for marketing by default.

### 8.4. Never Use Fingerprinting to Bypass Choices

Combining fonts, resolution, language, clock, hardware specs, or network traits to track someone who restricted cookies/analytics poses severe risk. Never replace cookies with fingerprints and claim "we don't track with cookies."

## 9. Purpose, Basis, and Choice States Must Be Modeled

A single `telemetry_enabled=true` flag cannot represent distinct processing purposes.

### 9.1. Example Purpose Registry

| `purpose_id` | Purpose | Output | Separate Definitions Needed |
| --- | --- | --- | --- |
| `service_reliability` | Detect essential errors and latency | Error counts, latency distribution | Separate basis/conditions, minimal fields, retention |
| `security_monitoring` | Protect accounts and infra | Auth anomalies, access audits | Access controls, purpose limits, related duties |
| `optional_product_analytics` | Analyze feature usage | Feature engagement metrics | Consent/choice and applicable conditions |
| `personalized_learning` | Recommend lessons from progress | Recommendation outputs | Minimal signals, choices, derived data |
| `marketing_measurement` | Measure campaign conversions | Attribution metrics | Comms/tracking rules, recipients, separate purpose |
| `diagnostic_upload` | Debug specific error cases | Sanitized diagnostics bundle | Scope, permissions/conditions, situational capture |

There is no universal rule that **service reliability** is always consent-free or **optional analytics** uses the same mechanism everywhere. Determine by applicable law, actual collection, and technology type—including device/cookie rules where applicable.

### 9.2. Three Sources of Truth

**Purpose policy:** which activity, data, recipients, basis, and retention.  
**User choice:** what the user chose, scope/version, and timestamp.  
**Enforcement:** whether collection/processing points meet policy conditions.

Never allow clients to pass `legal_basis=consent` and have the server blindly trust validity.

## 10. Privacy by Default: Before the User Chooses

If a purpose requires valid choice prior to execution, **auto-initializing an SDK before choice** may already cause out-of-expectation or non-compliant collection.

### 10.1. Recommended Startup Sequence

~~~mermaid
sequenceDiagram
    participant U as User
    participant APP as Web/Mobile App
    participant POLICY as Purpose Policy
    participant CHOICE as Choice State
    participant SDK as Optional Analytics SDK
    participant API as Collector
    U->>APP: Open app
    APP->>POLICY: Load purpose config
    APP->>CHOICE: Resolve effective choice
    alt Optional conditions unmet
        APP->>APP: Do not initialize or fire optional SDK
        APP-->>U: Deliver functions independent of analytics
    else Valid conditions met
        APP->>SDK: Initialize with field allowlist
        SDK->>API: Send minimal allowed events
    end
    U->>APP: Change choice
    APP->>CHOICE: Record new decision
    CHOICE-->>APP: Ack + revision
    APP->>SDK: Halt collection/sending within scope
    APP->>APP: Handle unsent buffer per policy
~~~

This diagram is an illustrative architecture. Match real activity types: essential, independently based technical logs may operate under different rules, yet **never mix secondary purposes into that pipeline**.

### 10.2. "Not Sending" Differs from "Not Collecting"

An SDK may **write to memory or local storage** first and upload later. Blocking network calls leaves data locally accessed or stored. Evaluate on-device storage and related technologies under applicable conditions.

Testing cannot look only at initial requests; inspect **buffers, caches, disk, reconnect retries, and autocapture hooks**.

### 10.3. Do Not Depend on SDK Dashboard Defaults

Never leave "vendor autocapture enabled" by default unless the team audited every field and surface captured. Turn off unneeded modules in config, re-verify on every SDK upgrade, and inspect production environments.

## 11. Designing Event Contracts: Purpose, Schema, and Field Allowlists

Telemetry events traverse many systems. An event contract should specify **permitted fields**, why, at what precision, who receives them, and for how long.

### 11.1. Data-Minimized Event Example

~~~json
{
  "event_id": "evt-example-003",
  "event_name": "lesson_completed",
  "event_version": "2.1",
  "purpose_id": "optional_product_analytics",
  "occurred_at": "2026-11-30T03:00:00Z",
  "course_category": "software-security",
  "duration_bucket": "10-20m",
  "app_platform": "mobile",
  "app_major_version": "6",
  "account_identifier": null,
  "precise_location": null
}
~~~

This sample **illustrates field reduction only**. Depending on purpose and linkability with network logs/metadata, events can still fall within personal data scope. Having `account_identifier=null` does not prove anonymity if the collector attaches cookies, IPs, or tokens.

### 11.2. Schema Policy Example

~~~yaml
event_name: lesson_completed
event_version: "2.1"
processing_activity_id: optional_analytics
purpose_id: optional_product_analytics

legal_context:
  applicable_conditions_ref: APPROVED_ASSESSMENT_REQUIRED
  source_notice_ref: APPROVED_NOTICE_VERSION_REQUIRED

collection:
  default_when_choice_required: disabled
  require_valid_choice_at_collection: true
  require_valid_choice_at_processing: true

allowed_fields:
  - event_id
  - event_name
  - event_version
  - purpose_id
  - occurred_at
  - course_category
  - duration_bucket
  - app_platform
  - app_major_version

prohibited_fields_for_this_event:
  - raw_email
  - raw_auth_token
  - precise_gps
  - microphone_sample
  - full_url_query
  - typed_form_content
  - persistent_device_fingerprint

destinations:
  - approved_analytics_collector

retention:
  source_events: APPROVED_POLICY_REQUIRED
  derived_metrics: SEPARATE_POLICY_REQUIRED

governance:
  accountable_owner: analytics_data_owner
  privacy_review_on_schema_change: true
~~~

The sample does not imply all `allowed_fields` are always necessary. Perform **field-by-field necessity reviews** pre-production. `APPROVED_*` placeholders require real decisions and records.

### 11.3. Event Names Can Also Be Sensitive

An event like `view_sensitive_course_type_X` reveals interests or traits even without an account ID in the payload. Review **event taxonomy** alongside re-identifiability from rare courses or timestamps.

## 12. Reducing Granularity and Frequency Before Collection

Data minimization goes beyond dropping DB columns. For telemetry, assess **temporal resolution, sensor precision, frequency, linkability, and recipient count**.

| Design Change | Example | Benefit | Residual Risk |
| --- | --- | --- | --- |
| **Time bucketing** | 14 min → 10–20 min bucket | Reduces behavioral precision | Small cohorts still identifiable via other fields |
| **Timestamp rounding** | Day/hour when milliseconds unneeded | Reduces fine sequence linking | Still linkable if stable ID present |
| **Location reduction** | Timezone/region → drop GPS | Avoids coordinate history | Timezone and IP still suggest region |
| **Group aggregation** | Completion counts per course/day | Reduces per-person output data | Small groups or differencing queries can expose individuals |
| **Controlled sampling** | Subset of events for performance | Reduces data volume | Does not make data anonymous or lawful by itself |
| **Minimal events** | Error code only instead of full request | Prevents excess payloads | Must verify codes/stacks lack PII |
| **On-device processing** | Compute local metric, send safe stats | Cuts raw stream to server | Must still inspect outputs and transport metadata |
| **Retention limits** | Short raw retention, purpose-bound aggregates | Cuts accumulation risk | Backups, warehouse, vendors need matching rules |

### 12.1. Sampling Is Not a Legal Basis

Collecting 10% of events does not legitimize an out-of-purpose activity. It is merely a volume-reduction technique; rights, bases, and sample representativeness still need evaluation.

### 12.2. Aggregation Needs Re-Identification Checks

A report showing "learners in special topic X per class" with 1–2 people allows managers to infer individual data. Apply **group thresholds, filter limits, query-differencing checks, access controls, and retention**.

### 12.3. Differential Privacy or Advanced Techniques

Some systems explore statistical noise, secure aggregation, or advanced protections. These require **formal parameters, threat models, and specialist implementation**—never label arbitrary rounding or noise "differential privacy."

## 13. Telemetry Pipelines: Collection Points Are Distributed

~~~mermaid
flowchart LR
    S["Device / Browser<br/>UI, errors, sensors"] --> SDK["SDK / Client Collector"]
    SDK --> BUF[("Local Buffer<br/>offline/retry")]
    SDK --> EDGE["Network / API Gateway"]
    BUF --> EDGE
    EDGE --> ING["Ingestion Service<br/>schema + purpose check"]
    ING --> BUS["Event Broker"]
    BUS --> OPS["Reliability/Security<br/>consumer"]
    BUS --> ANA["Optional Analytics<br/>consumer"]
    BUS --> REC["Personalization<br/>consumer"]
    ANA --> WH[("Warehouse")]
    REC --> FS[("Feature Store / Cache")]
    ANA --> V["Approved Vendor"]
    ING --> LOG[("Sanitized Logs")]
    WH --> RET["Retention / Rights Workflow"]
    V --> RET
    FS --> RET
~~~

The diagram highlights where **copies, derived data, and lifecycle duties** arise. Every arrow needs justification and processing conditions.

### 13.1. Before and After the Gateway

A gateway sees IPs, headers, and paths even when payloads are minimal. Data inventories must cover **infrastructure-observed or generated metadata**, not only developer-sent JSON.

### 13.2. Brokers Can Amplify Purposes

A `lesson_completed` event built for learning progress can get subscribed to later by analytics/marketing consumers, expanding beyond original purpose. Maintain **consumer registries, recipient allowlists, topic ACLs, and change reviews**.

### 13.3. Warehouses Are Not "Neutral Zones"

Warehouse tables join across sources to build richer profiles than isolated events. Review join capabilities, query/export permissions, retention, and derived outputs. Never consider data safe merely because it moved out of the app.

## 14. Enforcement at Client, Collector, and Consumer

Blocking only at the client fails when legacy apps or SDKs emit out-of-scope events. Blocking only at the server still leaves data written on-device prematurely. Defense requires proportionate layers.

### 14.1. Client Pseudocode

~~~text
function trackOptionalEvent(event):
    policy = getApprovedPolicy(event.purposeId)
    choice = getCurrentChoiceForCurrentScope()

    if policy is missing:
        return SKIPPED_UNKNOWN_PURPOSE

    if policy.requiresValidChoice and not choice.isValidFor(policy):
        return SKIPPED_NO_VALID_CHOICE

    sanitized = applyFieldAllowlist(event, policy)
    if sanitized contains unexpected_sensitive_field:
        return BLOCKED_INVALID_PAYLOAD

    return sendOrBufferAccordingToApprovedPolicy(sanitized)
~~~

This is **pseudocode**, not a complete consent verification routine. Real logic must resolve account/device scope, policy versions, legal conditions, and state updates.

### 14.2. Collector Pseudocode

~~~text
function ingestTelemetry(authContext, incoming):
    policy = loadApprovedEventPolicy(incoming.eventName, incoming.purposeId)

    if policy not found:
        reject(UNKNOWN_EVENT_OR_PURPOSE)

    if not schemaMatchesStrictAllowlist(incoming, policy):
        reject(UNAPPROVED_FIELDS)

    if policy.requiresValidChoice:
        subject = resolveAuthorizedSubjectOrDeviceScope(authContext)
        if not authoritativeChoiceAllows(subject, policy):
            reject(NO_VALID_CHOICE)

    accepted = stripOrMinimizeTransportMetadata(incoming, policy)
    routeOnlyToApprovedDestinations(accepted, policy)
    return ACK_ACCEPTED_FOR_INGESTION
~~~

Note: ingestion ACK **does not prove** all consumers and vendors processed properly. If the collector handles identifiers to verify state, govern that metadata under its own basis and retention.

### 14.3. Consumer Pseudocode

~~~text
function consumeOptionalAnalytics(message):
    policy = getCurrentPolicy("optional_product_analytics")
    state = getCurrentEffectiveChoice(message.subjectReference, policy)

    if policy requires choice and state is not valid:
        return SKIPPED_POLICY

    if message.revision is stale or message.scope is invalid:
        return SKIPPED_STALE_OR_INVALID

    if message.fields exceed allowlist:
        return QUARANTINED_UNAPPROVED_SCHEMA

    persistMinimalApprovedData(message, policy.retentionRule)
    return APPLIED
~~~

**Already in the queue** does not guarantee continued permission after choices change. When halting a purpose, workers must re-check against current policy and applicable law.

### 14.4. Do Not Fail-Open

For optional consent-dependent activities, if processing conditions cannot be verified, never default to "allow so we don't lose metrics." Defer or block per approved design and handle errors transparently.

## 15. Offline, Buffering, Retries, and Late Events

Learning apps often run offline. Telemetry gets buffered locally and sent on reconnect.

### 15.1. Typical Timeline

~~~text
09:00  User allowed optional analytics
09:05  App offline; SDK buffers event E1
09:06  User opens Privacy Center and withdraws choice
09:07  App halts local analytics capture/sending per policy
09:20  App online; server records effective WITHDRAW decision
09:21  SDK prepares to flush buffer E1
09:21  Before sending, SDK checks current policy and choice
09:21  Event E1 handled per approved withdrawal/buffer rules
~~~

**Do not assume events generated prior to withdrawal are always allowed to transmit later.** Evaluate against purpose, law, effective timestamps, notices, offline states, and local-buffer policy.

### 15.2. Cases to Define Explicitly

- User withdraws offline: app halts local purpose immediately, yet **never claims server committed** before receiving ack.
- App killed before sending events: does buffered data persist? For how long?
- Retried events: can duplicates occur and double-process?
- Event arrives after account deletion: could it attach to a new account?
- User switches accounts on same device: could Account A's buffer send under B?
- Policy/notice changed while offline: which version and conditions govern old events?
- SDK/collector returns HTTP Accepted: must consumers/vendors still be checked?

### 15.3. Revisions and Idempotency

Choice-change events need `revision` or authoritative ordering. A retried stale GRANT must never overwrite a newer WITHDRAW. Telemetry events need `event_id` for deduplication, preventing duplicate writes and skewed metrics.

## 16. Collecting Crash and Diagnostic Data Without Leaking Secrets

Crash reporters look like operational telemetry, yet stack traces can contain:

- URLs with queries holding tokens/emails;
- request bodies;
- filenames or host paths containing personal names;
- error messages echoing user-typed inputs;
- screen contents/breadcrumbs prior to crash;
- API keys, auth headers, or session cookies.

### 16.1. Clean-at-Source Design

1. **Never log secrets:** tokens, passwords, API keys, OTPs, session keys.
2. **Never log full request/response bodies by default**.
3. Use route templates like `/courses/{id}/progress` instead of raw URLs with personal queries.
4. Define error classes and codes sufficient for debugging without sensitive contents.
5. Minimize breadcrumbs: keep action type, drop form input values.
6. Bound crash artifact retention and restrict access.
7. Audit SDK auto-capture configs on every upgrade.
8. Offer **situational** diagnostics upload when needed and appropriately noticed.

### 16.2. Log Before and After Example

**Unsuitable:**

~~~text
ERROR login failed url=/login?email=user@example.test&token=SECRET_EXAMPLE
body={"password":"EXAMPLE_SECRET","device":"full-device-fingerprint"}
~~~

**Better Direction:**

~~~json
{
  "error_code": "AUTH_VALIDATION_FAILED",
  "route_template": "/login",
  "app_major_version": "6",
  "platform_category": "mobile",
  "server_time": "2026-11-30T03:15:00Z",
  "correlation_ref": "trace-example-07"
}
~~~

Values are synthetic examples. `correlation_ref` also needs retention and linkage limits; using a random ID does not make it anonymous by default.

### 16.3. Sanitization Must Happen Before Writing and Forwarding

Masking raw logs on a vendor dashboard after transmission is **too late** for preventing unneeded collection/transfer. Prioritize reduction at source, collector filtering, and downstream controls.

## 17. Operational Telemetry vs. Analytics: Do Not Mix Purposes

A company needs critical error metrics for security/reliability while analyzing feature usage for product development.

Both may share some infrastructure yet must never share **unlimited data usage rights**.

### 17.1. Stream Separation Table

| Factor | Reliability/Security | Optional Product Analytics |
| --- | --- | --- |
| Purpose | Detect errors, protect/maintain service | Analyze feature usage |
| Minimal data | Route template, status, latency, errors, needed security signals | Selected events, feature groups, purpose-valid data |
| Identifiers | Only when assessed investigation/response need exists | Avoid persistent IDs if unneeded |
| Choice | Define separate basis/conditions; do not mislabel as consent | Check consent or suitable mechanism when law requires |
| Recipients | Operations, Security, approved monitoring processors | Analytics owner, approved scoped vendors |
| Retention | Depends on assessed security/ops purpose | Raw/aggregate limits per purpose and obligations |
| Access | Operational and investigative roles | Least-privilege analyst roles |
| Reuse risk | Using security logs for marketing | Joining analytics with sensitive profiles |

### 17.2. A Shared Broker Still Needs Separate Controls

Shared streaming infrastructure works only if schemas, topics, recipients, policy gates, and permissions enforce separation. A user opting out of analytics must not be treated as opting out of account security; conversely, never disguise optional tracking under a "security" label.

## 18. Third-Party SDK and Telemetry Vendors

When installing an SDK, developers rarely hand-write every event it fires. That **does not remove evaluation responsibility**.

### 18.1. Pre-Adoption SDK Checklist

- Which events does the SDK auto-emit on initialization?
- Does it auto-collect IP, device ID, URLs, screens, forms, or crash breadcrumbs?
- Can **autocapture**, ad attribution, or session replay be disabled?
- Is there a default no-send mode until conditions are met?
- Does the SDK keep its own local buffer, retries, background uploads, and persistence?
- On decline/withdrawal, what **stop/disable/reset/delete** APIs exist and what are their semantics?
- For what purposes does the vendor receive data; any subprocessors or other recipients?
- Can outbound payloads be verified?
- Are retention policies, rights support, and deletion confirmations appropriate?
- Do defaults and behavior change on SDK upgrades?
- Do platform/legal rules on identifiers, tracking, or devices apply?

### 18.2. An API Response Does Not Prove Complete Processing

If a vendor returns `202 Accepted` on a stop/delete request, that proves only API intake, not completed execution. Track `vendor_request_id`, status, reconciliation mechanisms, and escalation if the vendor fails to respond.

### 18.3. A Data Processing Agreement Does Not Replace SDK Testing

Contracts govern roles and duties, yet **actual SDK behavior** must be verified via config checks, data maps, network tests, and rights request execution.

## 19. Telemetry Data Map and Data Lineage

A diagram stating "client → analytics" misses crucial copies and transformations.

### 19.1. Points to Inventory

| Point | Investigation Questions |
| --- | --- |
| **SDK/client** | When does it auto-collect, where does it store, who can toggle? |
| **Device local buffer** | What data, how long held, encryption/clearing behavior? |
| **Proxy/CDN/API Gateway** | Which metadata is generated or stored outside payloads? |
| **Ingestion** | Where are schema/purpose/choice verified? |
| **Broker/DLQ** | What message copies, retries, reprocessing, and retention exist? |
| **Consumer** | Which purpose, permissions, and does it enrich events? |
| **Warehouse** | Are there raw tables, derived tables, feature stores, snapshots, exports? |
| **Vendor** | Which fields received, retained, inferred, and shared? |
| **Logs/APM** | Storing request bodies, query params, or tokens? |
| **Backup/restore** | Could erased/withdrawn choices or records resurrect? |

### 19.2. Illustrative Lineage Model

~~~text
user_action: completed_lesson
    -> client event (purpose: optional_product_analytics)
    -> device buffer (if allowed by policy)
    -> ingestion schema v2.1 (field allowlist)
    -> topic optional_analytics (authorized consumers only)
    -> analytics worker (choice recheck)
    -> warehouse daily summary
    -> dashboard with small-group suppression
    -> retention/deletion workflow
~~~

Each arrow must carry **owner, purpose, data categories, conditions, recipients, and evidence**. A new branch toward advertising needs independent review before activation.

### 19.3. Inferred Data and Off-Pipeline Exports

Dashboard CSV exports, analyst notebooks, or partner exports move data outside core pipelines. Data maps must govern **export paths and destinations**, not only automated services.

## 20. How Do Data Subject Rights Apply to Telemetry?

When telemetry constitutes personal data, corresponding rights and duties must be evaluated under applicable law and processing type.

### 20.1. Common Requests

| User Request | What Must Be Determined | Evidence Needed |
| --- | --- | --- |
| "Tell me what you collected from my device" | Data categories, sources, purposes, recipients, linkable data | Accurate data map and truthful explanation |
| "Turn off optional analytics" | Consent withdrawal, preference change, or another right? | Choice event and enforcement tests |
| "Export my data" | Which telemetry falls in access/portability scope, any others' data? | Scope decision, filtered export, secure delivery |
| "Fix wrong device data" | Affects rights, which source/derived records update? | Decision and target tasks |
| "Delete data per request" | Retention bases/exceptions, which logs/warehouse/vendors/backups? | Per-target tasks and reconciliation |
| "Stop profiling me via telemetry" | Purpose/basis, objection/withdrawal/restriction under conditions | Policy decision and processing halt outcomes |

### 20.2. Identifying Data for Rights Can Be Hard

An installation ID is not always tied to an account, and server data may no longer identify individuals. Never **collect extra device fingerprints** solely "to find all telemetry" unless needed and appropriate.

Design reasonable lookup mechanisms beforehand, prevent leaking data to impersonators, and **never claim all data was deleted** if the system cannot locate all in-scope copies.

### 20.3. Do Not Conflate Withdrawal with Erasure

Withdrawing analytics consent requires halting consent-based processing; prior collected data and erasure requests depend on **purpose, basis, retention, and exceptions**. Security telemetry with its own basis must stay classified separately rather than wiped blindly via an "Erase all traces" button.

## 21. Retention, Deletion, Backups, and Derived Data

Telemetry generates huge volumes, many copies, and temporary stores. Without lifecycle design, "keep a few days" at the collector becomes **keep forever** in warehouses or vendors.

### 21.1. Distinct Retention Layers

| Layer | Mandatory Questions |
| --- | --- |
| **Device cache/buffer** | TTL and purge on choice change/account switch? |
| **Collector raw events** | Must raw data persist after computing metrics? How long and why? |
| **Event broker/DLQ** | How long replayable/accessible? |
| **Operational logs** | Any unneeded payloads, who has view rights, when purged? |
| **Analytics warehouse** | User data, summary tables, and derived data retained for which purpose? |
| **Feature store** | Are inferred/personalization profiles erased/restricted when needed? |
| **Vendors** | Policies and proof of retention/deletion per contract and duties? |
| **Backups** | Can restores revive old choices or records against active requests? |

### 21.2. Stopping New Collection Does Not Handle Historical Data

After disabling an optional purpose, check pre-existing raw data, derivatives, caches, and vendor copies; never assume they stay forever or always delete instantly. Analyze exact basis/conditions and applicable rights.

### 21.3. Restores Must Not Revive Withdrawn Rights

If an old backup holds `analytics_choice=GRANTED`, reconcile/replay newer decisions or equivalents **before starting choice-dependent jobs**. Tests must cover backup restore and event replay.

## 22. Telemetry Involving Children and Vulnerable Groups

In learning platforms, device telemetry from children can reveal schedules, daily locations, learning struggles, or social ties. An "engagement" SDK can build long-term behavioral trails.

### 22.1. Heightened Protection Principles

- Collect only data needed for assessed functions/purposes; never enable deep tracking by default.
- Select strong privacy-protective defaults per context and applicable regulations.
- Provide clear notices suited to age and audience.
- Check representative consent conditions and children's rights where regulated.
- Avoid device fingerprinting, continuous location, or out-of-purpose behavioral profiles.
- Limit vendor sharing and data export/linking.
- Maintain rights execution, erasure/restriction, and misuse handling mechanisms.
- Consider PIA/DPIA or specialist review when activities and law require.

### 22.2. Do Not Use Telemetry for Unneeded Sensitive Judgments

A system might infer "learner is distracted" from screen gaze time, interaction timestamps, or sensors. Such inferences can be wrong or harmful if used to grade performance. Assess **accuracy, choice rights, transparency, individual impact, and harm prevention**—never treat it as merely a technical metric.

## 23. PIA/DPIA and Risk Assessment for Telemetry Collection

Telemetry collection carries heightened risk when expanding **scale, granularity, tracking duration, identity linkage, or recipients**.

### 23.1. Changes Warranting Review

- Collecting continuous precise location or camera/microphone data.
- Creating persistent IDs tracking across apps, services, or devices.
- Adding new ad/analytics SDKs with autocapture.
- Recording session replay, full screens, forms, or user-typed text.
- Linking telemetry with health info, identity, children, or sensitive categories.
- Using telemetry to decide benefits, rankings, or learner classifications.
- Sending data to new vendors/storage regions.
- Extending retention or opening raw data to broader access groups.
- Shifting from aggregated metrics to per-person monitoring.
- Losing ability to execute withdrawal, objection, erasure, or restriction where rights apply.

### 23.2. Illustrative Risk Matrix

| Risk | Consequence to Individual | Controls |
| --- | --- | --- |
| SDK sends events before valid choice | Out-of-condition or unexpected collection/processing | Block init, policy gates, network tests |
| Crash reporter captures tokens/forms | Exposes secrets, accounts, or private content | Source sanitization, allowlists, stack tests |
| Precise GPS used just for timezone | Unneeded location tracking | System timezone or manual selection |
| Installation ID persists too long | Continuous cross-session profile | Assess ID need, limit scope/TTL/reset |
| New consumer uses events for marketing | Unassessed purpose expansion | Consumer allowlists, change reviews, purpose boundaries |
| Offline buffer flushes post-withdrawal | User decisions bypassed | Halt/evaluate buffer, re-check at send and consumer |
| Reports contain tiny groups | Infers individual learner data | Group thresholds, differencing query checks |
| Vendor retains raw events long-term | Heightens linkage and breach risks | Contracts, retention, deletion reconciliation |
| Backup restores old IDs/states | Exercised rights undone | Restore tests, replay/reconciliation |
| Telemetry logs used for employee discipline | Repurposing beyond expectations, workplace imbalance | Purpose review, access controls, purpose limits, transparency |

**Matrices aid prioritization; they do not make activities lawful.** Missing mandatory legal conditions cannot be resolved by signing "risk accepted."

### 23.3. Document Design Decisions, Not Just Signatures

Quality assessments show **less intrusive options were considered**, implemented controls, and operational evidence. A signed DPIA while the SDK still auto-sends data does not prove real compliance.

## 24. Privacy Testing for Telemetry and Device Data

Tests must verify **what is actually collected, stored, and transmitted**, not just an OFF label on the UI.

### 24.1. Scenario Matrix

| Scenario | What to Verify |
| --- | --- |
| New user hasn't chosen optional analytics | No SDK/autocapture/buffering under choice-dependent purpose before conditions met |
| User declines before entering course | No optional events emitted from Web/Mobile or related paths |
| User enables only recommendations | Independent analytics/marketing stay off |
| User withdraws analytics while app open | SDK and buffer handle within scope; backend/consumers halt consent-dependent processing |
| User toggles OFF while offline | UI shows server-unconfirmed state; stops local capture per policy |
| Old GRANT event retries post-withdrawal | Authoritative revision not overwritten |
| Queue holds stale events | Consumer re-checks rights/conditions before processing |
| App switches accounts | Buffers and identifiers never cross-link two accounts' histories |
| App restarts | SDK does not initialize with wrong default state |
| SDK upgrade | No unreviewed fields, autocapture, IDs, or endpoints |
| Crash involves URL with token | Tokens and private text excluded from logs/reports |
| User denies camera/mic/location | App does not bypass via other signals for same purpose; graceful fallback |
| API event contains out-of-allowlist fields | Collector blocks or handles per policy without logging raw data values |
| Third-party endpoint receives metadata | Outbound map matches true destinations and payloads |
| Small-group reports | No individual learner data exposed via grouping/filter combinations |
| Telemetry deletion workflow | Covers collector, warehouse, feature store, vendors, and backups within scope |
| Restoring old snapshot | Does not reactivate analytics against active choices |
| Children's devices | Capture configs, notices, and authority meet assessed conditions |

### 24.2. Per-Layer Checks

- **Client:** network inspection, SDK lifecycle, local buffers/storage, permission APIs.
- **Gateway/collector:** strict schemas, field allowlists, purpose states, metadata logs.
- **Broker/worker:** retries, reordering, late events, DLQs, policy re-checks.
- **Warehouse/vendor:** exact recipients, field types, retention, and data rights.
- **UI:** decline, change, withdraw discoverable and functional; notices match reality.
- **Restore:** newer events/decisions not reverted by backups.
- **Observability:** test logs do not create unneeded data copies.

### 24.3. Credible Evidence Requires Scope

A "PASS" result must log: app/build/SDK version, environment, device type, choice state, tested events/endpoints, timestamps, observation method, outcomes, and untested paths. Passing on Android does not prove iOS passes; staging tests do not guarantee production configs.

## 25. Technical Invariants to Test

~~~text
INVARIANT 1:
  If an activity requires valid choice before processing,
  never collect/send/execute that purpose when conditions are unmet.

INVARIANT 2:
  Events contain only fields and granularity approved
  for purpose_id, schema_version, and recipient.

INVARIANT 3:
  Choosing purpose A never auto-enables purpose B.

INVARIANT 4:
  SDKs, queues, and workers never process under stale GRANT
  when a newer effective WITHDRAW exists for the same scope.

INVARIANT 5:
  Account switching never mixes buffers, session IDs,
  or consent states of two subjects.

INVARIANT 6:
  Logs and crash artifacts contain no secrets or raw payloads
  beyond approved configuration.

INVARIANT 7:
  "No events observed" is valid evidence only when observation scope
  is sufficient and telemetry monitors were control-tested.

INVARIANT 8:
  Never declare data deleted everywhere solely from
  success at a single collector or database.
~~~

These are **guiding test rules**, not universal legal standards. Adapt to applicable law, processing contracts, collection methods, and product context.

## 26. End-to-End Scenario: Designing Telemetry for LearningHub

### 26.1. Context

Hypothetical platform **LearningHub** spans Web, Android, iOS, Learning API, Recommendation Service, Analytics Collector, Event Broker, Warehouse, email provider, and crash monitoring.

Product wants to measure:

1. How often the app crashes per version.
2. Weekly course completion counts.
3. Whether users use path recommendations.
4. Whether promotional emails drive course opens.
5. Whether timezone can auto-detect for study reminders.

The initial proposal used one all-in-one SDK with autocapture on, collecting full URLs, installation IDs, device models, GPS, and detailed study events for all purposes.

### 26.2. Flaws in the Initial Design

- Fails to distinguish operational telemetry from optional analytics.
- Collects GPS just to determine timezone.
- Lacks field allowlists; URLs can hold personal info.
- SDK sends data before users choose.
- Persistent ID links crash events, marketing, and learning.
- Broker lets new consumers subscribe without purpose reviews.
- Offline buffer sends old events post-withdrawal.
- Warehouse keeps raw events with no defined retention.
- Integration owner never inspected actual vendor outbound payloads.

### 26.3. Purpose-by-Purpose Redesign

| Purpose | Minimal Data and Processing | Controls |
| --- | --- | --- |
| Count crashes by version | Sanitized error code, major build, platform category | Separate crash policy, no raw payloads, restricted access/retention |
| Weekly completion reports | Aggregated counts across sufficiently large cohorts | Reduce individual-level output data, small-group suppression |
| Optional recommendations | Completed topics and needed interests | Separate policy/choice, decoupled from general analytics |
| Marketing measurement | Separately assessed conversion events/sources | Clear comms/tracking conditions, channels, and vendors |
| Timezone reminders | Device timezone or manual input | Never collect precise GPS |

### 26.4. Step-by-Step Implementation

**Step 1 — Purpose register:** each activity has purpose ID, assessed legal basis/conditions, needed data, and owner.

**Step 2 — Data map:** record every generation/receipt point across client, SDK, gateway, broker, data warehouse, vendors, logs, and backups.

**Step 3 — SDK inventory:** turn off unneeded autocapture, audit auto-generated metadata and callbacks/background uploads.

**Step 4 — Privacy by Default:** for purposes needing prior choice, keep collectors inactive until conditions pass. Provide core study experience under its own valid basis.

**Step 5 — Field allowlists:** constrain event names, timestamps, categories, identifiers, derived data, and recipients.

**Step 6 — Server/consumer gates:** never trust client alone; enforce at collector and processing points, including offline/replay events.

**Step 7 — Retention:** concrete TTLs per data group, purge raw events, govern warehouse/vendors/backups.

**Step 8 — Data rights:** handle applicable requests without collecting extra fingerprints to search data.

**Step 9 — Testing:** verify network/SDK/buffers, post-withdrawal analytics, crash scrubbing, vendor outbound payloads, and restores.

**Step 10 — Re-evaluation:** when changing SDKs, adding events, extending retention, adding inference models, or onboarding vendors.

### 26.5. Illustrative Reconciliation Evidence

| Control | Evidence | Hypothetical Status |
| --- | --- | --- |
| SDK silent before choice | Web/Android/iOS network tests & buffer check | PASS on tested build |
| Crash logs free of tokens/forms | Sanitization tests & appropriately anonymized sample check | PASS in defined cases |
| Collector blocks out-of-contract fields | Strict schema tests | PASS |
| Queue checks fresh state | Stale event test post-WITHDRAW | FAIL — fix before sign-off |
| Vendor receives no GPS | Outbound payload test + vendor config | IN_PROGRESS |
| Warehouse retention | TTL jobs and expired-data audit | INCONCLUSIVE |
| Backup doesn't revive choices | Restore test | NOT_RUN |

**Right conclusion:** cannot declare full analytics compliance while queue enforcement fails, vendor config remains unreconciled, and retention/restore are unverified. Fix engineering gaps and gather evidence before signing off scope.

## 27. Practical Exercises

### Prompt A — SDK Inventory

A team adds a "Product Insights" SDK with defaults:

- auto-captures page views and taps;
- retains installation ID;
- records user-agent and IP at ingestion endpoint;
- queues events offline and flushes later;
- auto-sends error stacks;
- includes an optional session replay mode.

Determine:

1. Which fields can be personal data, even without email?
2. Which distinct purposes must be separated?
3. Should autocapture and session replay start immediately on app launch?
4. Where is crash debugging data needed vs. only aggregated metrics?
5. How to guarantee UI OFF stops collection/processing within scope?
6. What must be tested across device, collector, queue, vendor, and warehouse?
7. What evidence proves a new SDK version does not capture extra fields?

### Prompt B — Converting Raw Event to Minimal Contract

Initial event:

~~~json
{
  "event": "video_progress",
  "email": "learner@example.test",
  "user_id": "learner-example-9",
  "full_url": "/learn/lesson?session_token=EXAMPLE_SECRET",
  "gps_lat": 10.0001,
  "gps_lng": 106.0002,
  "device_fingerprint": "demo-fingerprint",
  "watched_seconds": 783,
  "course": "course-rare-topic",
  "occurred_at": "2026-11-30T03:05:08.123Z"
}
~~~

**Hypothetical purpose:** compute **weekly average video watch duration per course group**, not per individual.

Design one or more processing steps to:

- Exclude email, token, GPS, and fingerprint from final metrics.
- Keep duration only at needed granularity.
- Evaluate on-device or batch source aggregation before sending.
- Suppress small groups to reduce re-identification risk.
- Define purpose, processing conditions, recipients, retention, and test evidence.
- State limitations: dropping columns does not make data anonymous if IDs, IPs, or source linkage remain.

### Hint

Separate purpose and source—never start with "keep all fields and filter in the dashboard." Design **source aggregation**, reduce granularity, enforce event allowlists, avoid absolute anonymity claims, and inspect collector/vendor-added metadata.

## 28. Checklist for Telemetry and Device Collection

### Purposes, Data, and Conditions

- [ ] Inventory by purpose ID covers security/reliability, diagnostics, analytics, marketing, and personalization.
- [ ] Processing basis/conditions and applicable laws determined, including device/cookie rules where relevant.
- [ ] Each event/SDK has approved data types, recipients, owner, and retention.
- [ ] Never automatically treat IP, device ID, pseudonymous ID, and crash metadata as anonymous.
- [ ] Evaluated derived data, linkability, and individual impact.

### On-Device Collection

- [ ] No sensor permissions or raw streams requested when less intrusive options exist.
- [ ] OS permissions and purpose-based consent/choices clearly separated.
- [ ] Optional SDKs do not auto-init/collect/send before valid conditions are met.
- [ ] Audited autocapture, session replay, background uploads, local storage, and retries.
- [ ] No fingerprints or persistent IDs created solely to replace declined tracking.
- [ ] Appropriate handling on account switches, offline transitions, and choice withdrawals.

### Pipelines and Vendors

- [ ] Event contracts enforce versioned field allowlists, not ad-hoc blocklists.
- [ ] Collectors and consumers verify purposes/choices where law and policy require.
- [ ] Consumer registries, topic permissions, and outbound destinations governed.
- [ ] Logs, traces, error stacks, and DLQs protected against storing tokens or private content.
- [ ] Vendors assessed for auto-captured data, retention, subprocessors, and stop/delete capabilities.
- [ ] Never treat HTTP Accepted or a contract alone as proof of completed enforcement.

### Lifecycle, Rights, and Evidence

- [ ] Raw telemetry, aggregated metrics, and derived data have fitting separate retention.
- [ ] Workflows execute applicable data rights, including at vendors and backups.
- [ ] Restores never revive withdrawn rights states or previously remediated records.
- [ ] Network/SDK/API/broker/warehouse tests reflect exact builds and environments.
- [ ] Tested DENY, WITHDRAW, retries, offline, account switches, and SDK upgrades.
- [ ] Test artifacts minimized, access-controlled, and retained per limits.
- [ ] Privacy/risk reviews triggered by new devices, sensors, vendors, IDs, or purposes.
- [ ] PIA/DPIA considered for high-risk processing or statutory review mandates.

## Guiding References

- **GDPR — Regulation (EU) 2016/679:** [Official text](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) for studying personal data definitions, processing principles, consent conditions, Privacy by Design, security, and impact assessments within GDPR scope.
- **EDPB:** [Official documents and guidelines](https://www.edpb.europa.eu/). Reference for consent, transparency, controller/processor roles, and impact assessments.
- **Device/cookie/tracking regulations:** In jurisdictions governed by corresponding frameworks, inspect specific rules on storing or accessing device information alongside data protection law. Never assume GDPR is the sole rule governing SDKs or cookies.
- **OWASP:** Technical resources on mobile security, logging, data protection, and access control testing can aid implementation. Technical criteria do not replace privacy reviews.
- **Vietnam:** Cross-check **Personal Data Protection Law No. 91/2025/QH15**, implementing regulations, and related laws **as effective at deployment**, including rules on personal data, devices, network info, and sectoral laws where applicable.

Sources are educational references. Conditions for using location, microphone, device IDs, cookies, analytics SDKs, security logs, or children's data **depend on legal scope, actual purposes, and decision-makers**; no single consent button or SDK config makes every activity valid.

## Key Takeaways

**Collection via telemetry and devices remains a data processing activity requiring clear purpose and boundaries.** Begin by asking "what do we need to know?", select **the least data at the lowest granularity**, separate operational/security telemetry from optional analytics, and govern **auto-collecting SDKs, sensor permissions, identifiers, network metadata, offline buffers, queues, and vendors**. Enforce processing conditions at both **the collection source and the point of use**, ensure refusals/withdrawals take effect within scope, and handle historical data under rights and retention. Privacy by Design does not end at an on-screen toggle: maintain **data maps, field allowlists, network/runtime testing, reconciliation evidence, and deletion/minimization mechanisms** so what systems truly collect aligns with what users are told and control.

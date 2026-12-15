# Collection via Web, Mobile, and APIs

## 1. Learning Objectives

After this lesson, you can:

1. Identify **personal data collection points** across websites, mobile applications, and APIs, including flows where users do not actively type into forms.
2. Distinguish **directly provided data, automatically observed data, data received from other systems, and inferred data**; determine which systems and recipients data reaches.
3. Design collection activities around **specific purposes, necessity, transparency, and appropriate processing conditions**, rather than collecting first and figuring out uses later.
4. Apply **Privacy by Design/Privacy by Default** to web forms, cookies, analytics, SDKs, device permissions, telemetry, webhooks, and API ingestion.
5. Understand why **OS-granted permissions, API authentication, and transport encryption** do not automatically replace privacy protection conditions.
6. Use **schema allowlists, server-side checks, SDK configurations, purpose-based choice mechanisms, access limits, and retention** to reduce collected and stored data.
7. Verify actual data flows by testing browsers, apps, API requests/responses, asynchronous events, and logs without creating unnecessary copies of sensitive data.
8. Connect initial collection points to **sharing, retention, erasure, subject rights requests, and privacy impact assessments**.

> **Core Message:** "The user didn't fill anything out" does not mean the system collects no data. Browsers, mobile apps, SDKs, API gateways, and monitoring systems can all generate or transmit data relating to individuals. Every collection point must answer: **what is collected, for what purpose, is it genuinely needed, who receives it, how long is it kept, and how are users informed and able to exercise rights?**

**Legal Scope:** This lesson presents general design and governance practices; requirements on notice, processing basis, consent, cookies, devices, children, sensitive data, and transfers depend on **applicable law, scope, and actual activities**. Never treat a GDPR rule, OS mechanism, or technical standard as a universal legal conclusion for every country. When deploying in Vietnam or other markets, cross-check **currently effective laws and sectoral regulations**.

## 2. What Is Data Collection?

**Data collection** is the act of receiving, recording, or generating data so systems can use it. In privacy contexts, attention cannot stop at database writes; the moment a system **receives, accesses, observes, logs, or transmits data to a recipient**, a relevant processing activity may already have occurred.

### 2.1. Four Common Data Sources

| Source | Web Example | Mobile Example | API Example |
| --- | --- | --- | --- |
| **Directly provided by individual** | Signup email, form feedback | Profile details, chosen uploaded photo | User submits data via client calling API |
| **Observed from interaction** | Pages viewed, clicks, IP, cookie ID | App open time, screen events, session ID | Request timestamp, client metadata, rate-limit signals |
| **Received from another party** | Social login, registration partner | Payment service, linked device or app | Partner webhook, server-to-server ingestion |
| **Derived/inferred** | Interest groups from views | Need predictions from behavior | Risk scores, attributes merged across APIs |

**Data source** shapes how processing is described, purposes reconciled, accuracy checked, and rights fulfilled. A field not directly typed by the user can still be personal data if linkable to a person under applicable conditions.

### 2.2. "Collected" Differs from "Permitted to Use"

A platform may need an email for login. Having that email in the database **does not grant permission** to add it to ad audiences, sell lists, or use it as a join key for all SDK data.

A collection flow may be valid for Purpose A yet fail conditions for Purpose B. Track **the purpose at collection time** and evaluate reuse independently.

### 2.3. Distinguish Personal Data from Truly Anonymous Data

Removing full names from an event does not necessarily make it anonymous if a stable device ID, account reference, IP address, unique behavioral sequence, or data joinable with another system remains. **Pseudonymization** reduces risk yet does not mean data ceases to relate to an individual.

## 3. Three Collection Channels and Commonly Missed Points

| Channel | Active Collection Points | Automatic/Indirect Collection Points | Common Risks |
| --- | --- | --- | --- |
| **Web** | Forms, file uploads, search, accounts | Cookies, local storage, external scripts, pixels, server access logs | Tracking before processing conditions, PII in URLs, scripts over-sending |
| **Mobile** | Profile entry, photo picker, feedback | Device IDs, push tokens, crash reports, sensors, location, SDKs, offline queues | Over-broad permissions, background capture, hard-to-observe SDKs |
| **API** | Account/order creation request bodies | Headers, logs, tracing, webhooks, queues, event ingestion | Mass assignment, logging raw payloads, resending out-of-purpose data |

A product typically spans **all three**: web/mobile sends requests to APIs, APIs write to databases and emit events to queues, then ETL moves data to warehouses and partners. Evaluate each channel independently yet **connect them into an end-to-end diagram**.

### 3.1. Data Flow Illustration

```mermaid
flowchart TD
    A["Individual"] --> W["Web Browser: forms, cookies, scripts"]
    A --> M["Mobile App: forms, SDKs, sensors"]
    W --> API["API / Backend"]
    M --> API
    W --> T["Third-Party Web Script / Pixel"]
    M --> S["Third-Party Mobile SDK"]
    API --> DB["Business Database"]
    API --> LOG["Logs / Tracing / Crash Monitoring"]
    API --> Q["Queues / Webhooks"]
    Q --> WH["Warehouse / Analytics / AI"]
    Q --> V["External Partners"]
    P["Purpose + Processing Conditions + Individual Rights"] -.-> W
    P -.-> M
    P -.-> API
    P -.-> Q
```

Arrows depict **data paths to inventory**, not an implication that all are permitted. Client, backend, and vendor collection points may need **different controls**.

## 4. Assessment Framework Before Enabling a Collection Point

Before adding a web form field, mobile SDK, or API endpoint, answer at minimum:

1. **Purpose:** What concrete outcome needs the data? Is it a new purpose?
2. **Necessity:** Can we omit collection, collect fewer fields, use aggregates, or collect only when genuinely needed?
3. **Subjects:** Whose data is it; are children or vulnerable groups involved?
4. **Data categories:** Identifiers, events, location, free text, device info, sensitive data, inferences?
5. **Source:** User-typed, OS-provided, passively observed, SDK, or partner?
6. **Conditions:** Legal basis/conditions, notices, consent/choice, or extra conditions where applicable?
7. **Recipients:** Who receives, stores, accesses, further processes, or shares with subprocessors?
8. **Lifecycle:** When collected, how long kept, how deleted/de-identified, where are copies?
9. **Rights:** Can data be located, rectified, erased, restricted, objected to, or choices withdrawn within applicable scope?
10. **Evidence:** How to verify live flows and document decisions without over-collecting?

If purpose and accountable owner are undefined, **do not collect "just in case"** to figure out later.

## 5. Active Collection via Web Forms

### 5.1. Forms Are Privacy Design Surfaces

A signup form may need only:
- Truly needed contact info or account identifier.
- Securely designed authentication credentials.
- A few fields serving user-selected features.

Do not ask by default for **date of birth, home address, precise location, occupation, ID numbers, and marketing preferences** unless need and conditions are demonstrated.

### 5.2. Distinguish Required vs. Optional Fields

| Field | Illustrative Purpose | Design Decision |
| --- | --- | --- |
| Account email | Login/account recovery | Request only when login model genuinely needs it |
| Display name | Show to users | Allow pseudonyms or keep optional |
| Full date of birth | Unspecified personalization | Do not collect "to use later" |
| Phone number | SMS reminders | Collect when user enables that feature |
| Shipping address | Physical item delivery | Collect at checkout needing shipping, not signup |
| Health info | Specialized advising | Assess separate conditions, restrict access and granularity |

Minimization is not just fewer fields: it reduces **granularity, frequency, timing, and recipient count**.

### 5.3. Progressive Profiling and Just-in-Time Collection

**Just-in-time collection** means asking only when the feature genuinely needs data. For instance, learners need not provide phone numbers at account creation; show the field only when they enable SMS reminders.

This avoids **hoarding unused data** and reduces records generated by people who never touch the feature.

### 5.4. Free-Text Content and Attachments

"Describe your issue," "Notes," and "Upload document" easily collect unexpected info: medical records, ID docs, relatives' info, company files, or third-party data.

Require:
- Guidance **not to send unnecessary sensitive content**.
- Limits on file types, sizes, purposes, and retention.
- File scanners/protections and access controls.
- Never forward full files to analytics/AI merely because another form shares the pipeline.
- Handling and deletion steps once the request is resolved.

### 5.5. Validation Does Not Substitute for Purpose

A format-valid input can still be **unnecessary data**. Conversely, necessary data still requires accuracy checks and protection against unexpected inputs.

## 6. Data Browsers Send or Generate Without User Typing

When a page loads, servers and embedded tools can see:
- IP address or connection metadata.
- User agent and certain browser/device details.
- URL and path/query parameters.
- Referrer per browser policy and config.
- Timestamp, accessed resources, and response codes.
- Cookies or tokens sent by browser within scope.
- JavaScript-generated data: clicks, scrolls, time on page, visible fields.
- JavaScript errors, network logs, and performance telemetry.

**Not all data sends identically across browsers.** Values depend on settings, versions, and policies. Inspect **real traffic under test conditions** instead of assuming servers "only receive form fields."

### 6.1. Data in URLs Is a Special Risk

Design to avoid:

```http
GET /lookup?email=learner@example.test&health_note=private-note
```

Info in URLs can land in **browser history, server/proxy logs, analytics, screens, or referrers depending on config**. HTTPS does not remove exposure at endpoints, logs, or copies.

For data that must be sent, use **appropriate request bodies**, constrain fields, protect processing, and **never log raw payloads**. Request bodies aren't automatically safe either: they still require validation, authorization, retention, and recipient limits.

### 6.2. Browser Autofill and Unrequested Data

Forms can be pre-filled by browsers or extensions. Never assume that because a field contains a value, the organization may store it. Distinguish **values appearing in UI** from **approved collection fields**; backends should accept only exact schemas.

## 7. Cookies, Local Storage, and Client-Side Storage Techniques

### 7.1. Mechanisms to Distinguish

| Mechanism | Brief Description | Privacy Questions |
| --- | --- | --- |
| **Cookie** | Small value browsers may send to domains per rules | Login session or tracking? Who reads it? When does it expire? |
| **Local storage** | Data stored browser-side, not auto-sent per HTTP request | Holds IDs/tokens or sensitive data? Which scripts read it? |
| **Session storage** | Scoped to session/tab per browser behavior | Persists beyond need; copied to external recipients? |
| **IndexedDB** | Client-side structured store | Caches sensitive profiles; cleared on logout? |
| **Service worker/cache** | Serves content and offline capability | Keeps responses with personal data or serves across account switches? |

Values stored **only on the client** still need review when relating to individuals and affecting data use/disclosure; "not on the server yet" does not equal "no collection."

### 7.2. Purpose Does Not Lie in the Technology Name

One cannot conclude all cookies are ad tracking or all local storage is harmless. Examine **actual operations, readers, linked data, and processing conditions under applicable law**.

For example, a session-maintenance cookie serves a different purpose than a cross-site profiling cookie.

### 7.3. Third-Party Scripts

Analytics/advertising scripts running on your page can send data directly to an external recipient. Here, your organization's backend **is not always the first receiver**. Inventorying must inspect **browser outbound network requests**, target domains, and data types per event.

## 8. Web Analytics, Pixels, and Tag Managers

### 8.1. From One Click Event to a Behavioral Profile

Recording "user viewed lesson" may additionally include:
- Account ID or cookie ID.
- Timestamp, full URL, lesson title.
- Traffic source campaign.
- IP or device metadata.
- Sequential events enabling behavioral recognition.
- Developer-added custom properties.

Together, these attributes can **link a person's activity sequence**, even without sending real names.

### 8.2. Tag Managers Do Not Exempt External Integrations

Tag managers let teams toggle scripts easily, yet can let marketing add vendors quickly without privacy review. Require:
1. Inventory of scripts, owners, purposes, and recipients.
2. Approval workflow for new tags and config changes.
3. Initialization conditions matching processing activities.
4. Payload allowlists and monitoring for new events.
5. Testing when users haven't chosen, decline, or change choices.
6. Testing mobile webviews, error pages, and special login pages.

### 8.3. Never Put Sensitive Data in Event Names

For instance, `completed_course_X` may be less intrusive than an event naming **an illness, counseling outcome, or family info** in `event_name` or URL.

Even `course_ref` can become sensitive if the code reveals health programs or personal hardships. Evaluate **inference potential**, not just field syntax.

## 9. Example of a Data-Minimized Analytics Event

A learning app wants to measure lesson completions to tune difficulty. Instead of sending full profiles, design a clear-purpose event:

```json
{
  "event_name": "lesson_completed",
  "event_version": 2,
  "purpose_id": "OPTIONAL_LEARNING_ANALYTICS",
  "lesson_ref": "LESSON-042",
  "course_ref": "COURSE-07",
  "occurred_at": "2026-11-30T03:15:00Z"
}
```

This is an **illustrative payload**, not an assertion that no personal data exists. An event may link to accounts at the collector; IP, tokens, or request metadata can still occur. `purpose_id` in the payload is only **metadata**, not proof processing conditions are met.

### 9.1. What to Avoid

- Sending the entire `user_profile` on every event.
- Sending text of learner answers when only completion counts are needed.
- Auto-attaching email, phone number, location, or persistent device IDs.
- Using analytics events as a "save for later" pipe for an undefined AI model.
- Turning on all event types via default SDK configs without inspection.

### 9.2. Aggregate at the Source When Suitable

If the goal is solely knowing **how many completions each course had**, consider computing at source and sending totals above appropriate thresholds. Still, aggregation itself may process personal data, and **tiny groups** can expose specific individuals.

## 10. Writing Web Code That Does Not Fire Events Before Conditions Apply

The JavaScript example below shows an **auxiliary event gate**. It is a model only; whether an activity requires consent or relies on another basis must be decided beforehand via legal and product review.

```javascript
const analyticsEvents = new Set([
  "lesson_completed",
  "learning_dashboard_opened"
]);

function canSendOptionalAnalytics(context) {
  // context must come from governed state;
  // never treat a client-side flag as sole legal proof.
  return context.purpose === "OPTIONAL_LEARNING_ANALYTICS" &&
    context.processingConditionsSatisfied === true &&
    context.choiceState === "granted" &&
    context.restrictionApplies !== true;
}

function trackOptionalEvent(name, fields, context, send) {
  if (!analyticsEvents.has(name)) return false;
  if (!canSendOptionalAnalytics(context)) return false;

  // Build fresh payload from allowlist; never spread fields/user objects.
  const payload = {
    event_name: name,
    event_version: 2,
    purpose_id: "OPTIONAL_LEARNING_ANALYTICS"
  };
  if (typeof fields.course_ref === "string") {
    payload.course_ref = fields.course_ref;
  }
  if (typeof fields.lesson_ref === "string") {
    payload.lesson_ref = fields.lesson_ref;
  }
  send(payload);
  return true;
}
```

**Important limits:**
- For integrations whose SDK emits data **immediately on import or initialization**, calling `trackOptionalEvent` after init is too late. Control **load/init timing**.
- Frontend can be tampered with or untrusted; backend and downstream must check relevant conditions at execution.
- Never use `choiceState=granted` as a substitute for determining **legal basis/conditions**.
- If a purpose does not rely on consent, **never force this logic as a universal rule**; replace with the corresponding approved policy.
- Never log raw `fields` arguments when emission is denied.

## 11. Mobile App Collection: Crucial Differences

Mobile can collect data from:
- User-entered forms.
- Camera, microphone, photo gallery, contacts, location, Bluetooth, or sensors.
- Device info, app instance IDs, push tokens, usage events.
- Ad, analytics, crash reporting, or attribution SDKs.
- OS platforms, push notification providers, or app stores.
- Caches, local databases, and offline queues prior to sync.
- Deep links, webviews, inter-app links.

One business purpose on mobile can create **more data paths and recipients** than on web.

### 11.1. OS Permissions Differ from Privacy Conditions

An OS prompt "Allow location access" is a **technical permission mechanism**. It does not prove individuals were fully informed of all purposes, recipients, retention, processing conditions, or statutory rights under applicable law.

Likewise, tapping "Allow camera" to snap a profile photo **does not permit** scanning the entire gallery, training models on photos, or sending them to every vendor.

### 11.2. Collect per Specific User Action

For location-lookup features, prefer:
- Asking for location only when the user **explicitly chooses the location-dependent feature**.
- Selecting minimal precision needed; many features need only **coarse area**.
- Offering manual location entry where feasible.
- Never keeping background tracking active just because a one-time feature needed coordinates.
- Never storing full location history if only a point-in-time answer is needed.

Permission APIs and behaviors vary across platforms and OS versions; engineering must verify actual OS behavior.

## 12. Mobile Permissions and the "Just-in-Time, Minimal" Principle

| Device Capability | Potentially Valid Need | Over-Collection Risk |
| --- | --- | --- |
| Camera | Photograph user-chosen document | Storing unneeded images, broad gallery access, unexpected metadata |
| Microphone | Record audio when user taps record | Background listening, retaining files longer than purpose |
| Location | Suggest nearest centers | Continuous tracking, inferring home/sensitive venues |
| Contacts | Pick one specific recipient if truly needed | Uploading the entire third-party address book to server |
| Photo library | Pick one file to upload | Reading all media or unneeded metadata |
| Bluetooth/nearby | Pair device for chosen feature | Tracking nearby people's devices |
| Push notification | Deliver functional alerts | Token linking identities or out-of-scope ad targeting |
| Motion/sensors | Specialized learning interaction | Inferring habits or health conditions |

### 12.1. Third-Party Data on Devices

Contacts, group photos, and messages hold data of people **not using the app**. Granting device access does not imply the user holds authority for all processing of others' data.

If picking a single contact is needed, consider **OS contact pickers or targeted selectors** to avoid copying the entire address book.

### 12.2. Denying Permission Should Not Unreasonably Block Features

If a feature does not genuinely need GPS, allow manual address input or general content. **Privacy by Default** should not make an auxiliary permission a forced gate for unrelated activities.

## 13. Mobile Identifiers and Identity Inference

### 13.1. Different Types of IDs

Devices may carry:
- Internal account ID.
- Usage session ID.
- App installation ID.
- Push token.
- Advertising identifier where available and permitted by platform rules.
- Device ID or hardware/config info.
- Attribution or anti-fraud SDK IDs.

Never assume these IDs are **permanent, unique across all OSes, or available to every app**. Research and test actual platform rules.

### 13.2. Pseudonymous IDs Can Still Be Personal Data

A stable random string like `install-8f7...` can link interactions across days. If the organization or vendor can tie it back to a person, identification and profiling risks remain.

### 13.3. Rotation and Retention

If only per-session technical diagnostics are needed, consider session-scoped or short-lived IDs instead of indefinite persistent IDs. Match actual goals: rapidly rotating IDs may fail anti-fraud, yet device-lifetime IDs are unnecessary for ordinary analytics.

### 13.4. Push Tokens Are Not "Harmless" Addresses

Push tokens link to an app install or device. Protect them, revoke when appropriate, and avoid repurposing tokens as universal marketing tracking IDs or sharing broadly.

## 14. Mobile SDKs and Unintended Collection Risks

### 14.1. SDKs Auto-Generate Data

An SDK may automatically collect:
- App launch, screen views, install/referral data.
- Crash reports and stack traces.
- Device info, OS version, language.
- Network metadata and IP address.
- App-emitted events or custom properties.
- Data needed for session recovery or state sync.

Some SDKs also maintain **onward recipients**, logging configs, remote support, and independent data uses.

### 14.2. SDK Inventory Process

1. Identify **name, version, owner, purpose**.
2. List **data and metadata** collected/received; evaluate defaults.
3. Check **init timing**, offline state, and pre-choice behavior.
4. Observe actual endpoints and payloads in test environments.
5. Determine **recipients, processing locations, subprocessors, retention, and reuse rights**.
6. Review matching choices, notices, and processing conditions.
7. Disable unneeded events/fields; restrict logging.
8. Test when users **decline, withdraw choices, switch accounts, or log out**.
9. Govern SDK version upgrades, schema changes, and transitive dependencies.

### 14.3. An Embedded SDK Is Not Automatically "First-Party"

Users see only your app name, yet data may go straight to another company. Target domains, SDK IDs, and receiving entities must be classified by real roles, not branding.

## 15. Mobile Background Collection and Offline Sync

### 15.1. Offline Does Not Mean No Collection

An app can write data to a local database or queue while offline, then **batch-upload upon reconnecting**. Clarify:
- Which data types are stored locally?
- Is offline capture genuinely necessary?
- How is it protected and access-controlled?
- When does it expire and how is it cleared on logout/uninstall within technical feasibility?
- Upon resend, are processing conditions still valid?
- Could data duplicate or send to stale endpoints?

### 15.2. Impact of Consent Changes While Offline

Suppose a user disables analytics while offline, leaving 50 queued analytics events. Never blindly flush the queue upon reconnecting just because **events predated the new choice**.

Determine legal conditions and proper handling: it may be necessary to **halt transmission, filter, or purge queued items under withdrawn purposes**. Avoid syncing based on stale state.

### 15.3. Background Location Requires Strict Scrutiny

Continuous location capture builds movement histories revealing home, hospitals, or habits. Evaluate **necessity, precision, frequency, duration, transparency, rights/choices, and less intrusive alternatives**. A one-time permission grant does not authorize infinite tracking.

### 15.4. Logout or User Switching

Shared devices can retain cached lessons, photos, or history from prior accounts. Local collection/caching requires **account partitioning, proper cache clearing, and cross-account isolation tests** when another person logs in.

## 16. Example Just-in-Time Mobile Collection Flow

Kotlin-style pseudocode highlighting separation of **user action**, **device permission**, and **processing conditions**. Not complete Android code.

```kotlin
suspend fun getNearbyStudyLocations(
    userRequestedFeature: Boolean,
    devicePermissionGranted: Boolean,
    purposeConditionsSatisfied: Boolean,
    locationProvider: suspend () -> ApproximateLocation?,
    sendLookup: suspend (ApproximateLocation) -> Unit
): Boolean {
    if (!userRequestedFeature) return false
    if (!devicePermissionGranted) return false
    if (!purposeConditionsSatisfied) return false

    val approximate = locationProvider() ?: return false
    sendLookup(approximate)
    return true
}
```

Key points:
- Runs only when user **actively invokes the feature**.
- OS permission is a **technical gate**, not legal validation.
- Prefer **approximate location** if sufficient for purpose.
- Do not log location history or pipe into analytics automatically.
- In production, `sendLookup` requires governed endpoints, auth, minimal payload, retention, and recipient limits.
- If user denies location, offer **manual area entry**.

## 17. APIs Are Independent Collection Points

APIs are not mere pipes between web/mobile forms and databases. An endpoint may:
- Receive client-sent payloads.
- Write automatic request metadata and logs.
- Call authentication or anti-fraud services.
- Publish events to message brokers.
- Replicate data into data lakes/warehouses.
- Forward info to partner systems.
- Receive data about **individuals not directly using the client** from third parties.
- Compute derived data for scoring or decision-making.

An authenticated API call **does not prove** collected data fits the purpose, the sender has authority to provide others' data, or recipients may use it for any activity.

### 17.1. Three API Flow Patterns

| Type | Example | Governance Focus |
| --- | --- | --- |
| **Client → backend** | Web/mobile submits registration form | Input allowlist, purpose, access rights, no excess logs |
| **Server → server** | Sales system pushes transaction data | Both parties' roles, schema, contract/conditions, destinations |
| **Webhook/event ingest** | Partner pushes status updates | Source and signature, data categories, idempotency, rights/choices |

### 17.2. APIs Can Receive Unrequested Data

Clients sometimes send oversized objects like `userProfile`, entire address books, or error dumps. Backend must **never store or forward excess data**; better still, API contracts prevent clients from sending it upfront.

## 18. Designing Minimal API Contracts

### 18.1. Structure by Purpose, Not Source Table Layout

A study-reminder endpoint might need only:

```json
{
  "course_ref": "COURSE-12",
  "reminder_time": "2026-12-03T02:00:00Z",
  "delivery_channel": "in_app"
}
```

Avoid receiving:
- Email/phone number when `in_app` channel needs neither.
- Home address, DOB, scores, or health notes.
- Entire `user_profile` "just in case."
- Client-declared `purpose=ANY` to bypass policy.
- `user_id` without checking its tie to the authenticated actor.

### 18.2. Fields Need More Than Type Checks

API contracts should define:
- **Allowed**, required, and optional fields.
- Formats, lengths, quantity limits.
- Relationship to caller, third-party data types.
- Endpoint purpose and allowed downstream uses.
- Retention period or storage criteria.
- Logging and error rules.
- Schema version and impact of changes.

### 18.3. Handle Unknown Fields Safely

Often, **rejecting out-of-schema fields** catches over-sending clients and mitigates mass assignment. Never spread `...req.body` directly into entities/databases.

Still, **backend rejection does not unsend bytes over the wire**: data already traversed reverse proxies, logs, or WAFs before rejection. Minimize from **client design** and control ingress logging.

## 19. API Validation and Schema Allowlist Example

Condensed Node.js/JavaScript example for an endpoint where the actor was authenticated by trusted middleware. Illustrates **rejecting extra fields and avoiding out-of-purpose storage**.

```javascript
const allowedReminderKeys = new Set([
  "course_ref",
  "reminder_time",
  "delivery_channel"
]);

function validateReminderRequest(input) {
  if (!input || typeof input !== "object" || Array.isArray(input)) {
    return { ok: false, reason: "INVALID_BODY" };
  }

  const keys = Object.keys(input);
  if (keys.some((key) => !allowedReminderKeys.has(key))) {
    return { ok: false, reason: "UNEXPECTED_FIELD" };
  }

  if (typeof input.course_ref !== "string" ||
      input.course_ref.length > 80 ||
      typeof input.reminder_time !== "string" ||
      input.reminder_time.length > 40 ||
      !["in_app", "email"].includes(input.delivery_channel)) {
    return { ok: false, reason: "INVALID_FIELD" };
  }

  return {
    ok: true,
    value: {
      course_ref: input.course_ref,
      reminder_time: input.reminder_time,
      delivery_channel: input.delivery_channel
    }
  };
}

function handleCreateReminder({ actor, body, allowedCourses }) {
  if (!actor?.authenticated) {
    return { status: 401, error: "UNAUTHORIZED" };
  }
  const parsed = validateReminderRequest(body);
  if (!parsed.ok) return { status: 400, error: parsed.reason };

  if (!allowedCourses.has(parsed.value.course_ref)) {
    return { status: 403, error: "COURSE_OUT_OF_SCOPE" };
  }
  // Additional purpose, choice, retention, and execution checks
  // are needed before persisting or sending a real reminder.
  return { status: 202, reminder: parsed.value };
}
```

### 19.1. Controls Omitted in This Sample

- Strong authentication and account/course authorization.
- Timestamp and business-value verification.
- Anti-spam/rate-limiting, replay protection, request quotas.
- Checking processing conditions per **actual purpose**.
- Retention, logging, and recipient limits.
- Separating core service signals from optional analytics or marketing.
- Checking fresh consent/choice state if spawning async tasks.
- Protection against malicious inputs and non-leaking errors.

**Sample code is not a legal solution or production-ready.** Data contracts must be established prior to operation.

## 20. API Gateways, Reverse Proxies, and Logs Can Self-Collect

A request can pass through:
1. CDN or edge gateway.
2. WAF/reverse proxy.
3. API gateway.
4. Auth middleware.
5. Application server.
6. Service mesh, tracing, error monitoring.
7. Database, queue, event/warehouse.

Each layer can record:
- URL, headers, IP, timestamp.
- Client/device metadata.
- Request ID, actor ID, or session ID.
- Body/response if debug is enabled.
- Stack traces, exceptions, custom context.
- Identifiers/free-text strings passed to loggers.

### 20.1. Do Not Log Everything to "Debug Easily"

Never write raw **Authorization headers, session cookies, passwords, OTPs, access tokens, ID numbers, files, chat contents, or health info** into logs just because an error occurred.

Log instead:
- Non-self-identifying correlation IDs.
- Endpoint category and error category.
- Request size, response status code.
- Purpose ID or schema version.
- Minimal info for permissioned investigation.

### 20.2. Redaction Must Happen Before Logs Leave

If sensitive data already shipped to an external logging service, deleting it from the dashboard afterward **does not ensure** prior copies, retention, or access were cleared.

**Strip/extract minimally at the source** and test with synthetic data containing sensitive-shaped patterns to catch log leaks.

### 20.3. Error Messages Must Not Leak Data

Never return full records containing someone else's email or profile in API errors. On validation failures, report the invalid field name or error code rather than echoing full sensitive user inputs.

## 21. Webhooks, Message Queues, and Third-Party Sync

### 21.1. Webhooks Are Collection Channels

Partners may push automated events:
- Payment succeeded.
- Enrollment updated.
- Delivery status changed.
- Customer support reply.
- Verification or risk assessment outcome.

Assess:
- Which **data categories** is the partner allowed to send?
- Does the data involve people not using the product?
- What are the intake purpose and retention?
- Are idempotency, replay protection, and source checks enforced?
- Do payloads flow into logs, queues, and warehouses?
- Which events update an individual's rights or choice state?

### 21.2. Signature Verification Is Insufficient for Privacy

Webhook signatures/secrets verify source and integrity, yet **do not prove the sender has authority to share** or the recipient may use data for every purpose. Assess roles and data types, bound payloads, set retention, and provide notices where appropriate.

### 21.3. Queues Can Delay Enforcement of Rights Changes

An event may sit in a queue long after a user withdraws choice or requests restriction. Consumers should not rely solely on "permission existed when queued"; for state-dependent actions, re-check conditions at **the appropriate point of execution**.

### 21.4. DLQs and Retries Must Not Become Permanent Stores

Dead-letter queues, retry logs, and debug dumps can keep raw payloads indefinitely. Define retention, access controls, masking, and disposition for events no longer eligible for retry.

## 22. Multi-Source Collection and Identity Stitching

### 22.1. From Scattered Events to Personal Profiles

A product might join:
- Web cookies.
- App instance IDs.
- Account emails.
- Push tokens.
- Partner API payment history.
- Cross-device behavioral data.

Stitching **creates new capability to infer things about a person**, even when each isolated source holds low-identifiability data.

### 22.2. Identity Stitching Requires Its Own Purpose

Never merge all IDs by default just for analytics convenience. Determine:
- Specific business outcome.
- Whether aggregate data or session-scoped IDs suffice.
- Person/device scope and merging conditions.
- Risk of mis-attributing two people sharing a device.
- Whether recipients link across multiple customers.
- How links are handled when accounts delete or choices change.

### 22.3. Avoid Mixing Shared-Device Data

A library PC or family phone can have multiple users. A cookie or app ID **does not automatically equal one specific individual**. Inferences, profiling, and rights actions must guard against cross-user contamination.

## 23. Collection Purpose and Legal Basis/Conditions

### 23.1. Purpose Must Precede Collection

Examples:
- `ACCOUNT_LOGIN`: credentials needed for authentication.
- `LESSON_PROGRESS`: saving lesson completion status.
- `USER_REQUEST_SUPPORT`: receiving support request content.
- `OPTIONAL_LEARNING_ANALYTICS`: measuring content effectiveness within assessed scope.
- `REMINDER_DELIVERY`: sending reminders chosen by the user.
- `FRAUD_PREVENTION`: controlling risky behavior within necessary, lawful scope.

**A purpose label in config does not make a purpose lawful.** Assess legal basis/conditions, necessity, transparency, and individual rights under the legal regime.

### 23.2. Do Not Use "Improve Experience" as an Unbounded Purpose

Overly broad purposes let every event be kept and reused. Ask **what specifically is being improved, measured by which signal, whether identification is needed, and when data will be deleted**.

### 23.3. Similar-Sounding Purposes Can Have Different Consequences

Collecting study progress to **show unfinished lessons** differs from collecting progress to **rank learners, target ads, or award scholarships**. Same data source does not imply same purpose or processing conditions.

## 24. Consent, Choice, and Per-Purpose State

### 24.1. Consent Does Not Replace All Bases and Conditions

Where activities rely on consent, verify **exact purpose, wording, status, and scope**. Still, do not treat every collection activity as requiring a single consent checkbox.

**OS camera/location permissions**, **terms-of-service checkboxes**, and **statutory processing consent** can be distinct mechanisms. Map which serves which obligation.

### 24.2. State Must Be Granular Enough

Instead of `privacy_allowed=true` globally, manage choices per purpose:

| Purpose | Hypothetical State | Technical Meaning |
| --- | --- | --- |
| `OPTIONAL_LEARNING_ANALYTICS` | refused | Do not initialize/emit consent-dependent activities |
| `SMS_REMINDER` | enabled | User enabled feature; still requires matching processing conditions |
| `MARKETING_MESSAGES` | withdrawn | Halt marketing within withdrawn scope per applicable conditions |
| `ACCOUNT_LOGIN` | not modeled via marketing consent | Governed by separate assessed processing policy |

### 24.3. Do Not Auto-Send Data Before Checking

For activities requiring conditions met prior to collection, gate SDKs or scripts **before initialization**, rather than merely suppressing events after data has already transmitted.

### 24.4. Record Evidence Proportionately

You may need to store:
- Purpose.
- Choice text version.
- Grant/decline/withdraw action.
- Timestamp and channel.
- Reference ID or appropriate proof.
- Synchronization to destinations.

No need to store full IP, fingerprints, and full device specs **just as evidence** unless needed for a concrete purpose and obligation.

## 25. Privacy by Design Architecture for Collection Points

### 25.1. Multi-Layer Controls

```mermaid
flowchart TD
    A["Feature idea and purpose"] --> B["Assess necessity / legal conditions / privacy"]
    B --> C["Data schema and purpose registry"]
    C --> D["Web form / Mobile feature / API contract"]
    D --> E{"Collection conditions met?"}
    E -- "No" --> F["Do not collect / do not init SDK / lower-data option"]
    E -- "Yes" --> G["Collect exact fields and validate data"]
    G --> H["Backend authorization + allowlist"]
    H --> I["Store/route strictly by purpose"]
    I --> J["Retention / rights / deletion / audit"]
    J --> K["Monitor and test for drift"]
```

### 25.2. Source-Point Minimization Matters Most

If unneeded data **never leaves the device**, the organization avoids complex copies, logs, vendors, and erasure requests. Deleting only after broadcasting to dozens of systems means risk already materialized.

### 25.3. Default Privacy on New Channels

When adding a new web/mobile/API channel, never inherit all events and tracking from old channels by default. Each channel has **its own automatic collection points and conditions** to verify.

### 25.4. Permissions Change Over Time

A single permit check at write time is rarely enough. If data will later be transferred, analyzed, or transmitted, build **execution-time checks for rights state and purpose**.

## 26. Versioned Collection Inventory and Data Contracts

A **collection inventory** per collection point should contain:

| Metadata | Example | Purpose |
| --- | --- | --- |
| `collection_point_id` | `WEB_SIGNUP_FORM` | Identifies where data originates |
| `channel` | web/mobile/api | Routes testing properly |
| `purpose_id` | `ACCOUNT_LOGIN` | Links purpose assessment |
| `data_fields` | email, account_ref | Schema boundary |
| `source_type` | direct/observed/third_party | Knows origin of data |
| `condition_ref` | `ASSESSMENT-042` | Links processing-condition conclusion |
| `recipient_refs` | app-db, auth-provider | Knows who receives data |
| `retention_ref` | `RETENTION-AUTH-v3` | Lifecycle limit |
| `rights_support` | access, rectify, delete review | Maps rights execution paths |
| `owner` | identity-team | Ensures accountability |
| `schema_version` | 2 | Tracks field changes |
| `sdk_or_api_version` | release ref | Reconciles runtime with docs |

### 26.1. YAML Example for a Collection Point

```yaml
collection_point_id: MOBILE_LESSON_REMINDER
channel: mobile
purpose_id: REMINDER_DELIVERY
owner: learner_experience_team
schema_version: 3
source_type: user_initiated
trigger: user_enables_in_app_reminders
data_fields:
  - course_ref
  - reminder_time
  - delivery_channel
excluded_fields:
  - date_of_birth
  - precise_location
  - health_notes
recipient_refs:
  - reminder_api
retention_ref: retention-reminders-approved
legal_assessment_ref: purpose-reminder-assessment
third_party_review: required_if_external_delivery_enabled
reassessment_triggers:
  - new_field
  - background_collection
  - new_sdk
  - new_recipient
  - new_processing_purpose
```

This is a **learning structure**, not proof the system is compliant. `legal_assessment_ref` works only when pointing to a real review; `excluded_fields` matters only if client/server **genuinely prevent receiving and forwarding those fields**.

## 27. Tracking Data Lineage

A single value can traverse many steps:

```mermaid
flowchart LR
    A["Web form or mobile"] --> B["API ingest"]
    B --> C["Business database"]
    B --> D["Logs / queues"]
    C --> E["ETL / warehouse"]
    E --> F["Feature store / AI"]
    E --> G["Reports / exports"]
    D --> H["Providers / webhooks"]
    I["Data lineage and purpose"] -.-> B
    I -.-> E
    I -.-> F
    I -.-> H
```

**Lineage** shows where data comes from, where it goes, and what outputs it produces. It must support:
- Investigating when an SDK captures unintended fields.
- Locating copies after a user requests deletion.
- Knowing which AI scores or reports are impacted by bad source data.
- Enforcing purpose limitation in warehouses.
- Assessing vendors and alternate storage sites.
- Proving incident remediation extended beyond primary records.

Do not create a static diagram and forget to update it as pipelines or schemas evolve.

## 28. Limiting Data in Logs, Analytics, and Free Text

### 28.1. Secondary Collection Points

Form data can be **collected a second time** inside:
- Frontend error tracking.
- Server logs and APM.
- Session replay.
- Support tickets.
- Crash reports.
- ETL error dumps.
- Dead-letter queues.
- BI exports and notebooks.
- AI prompts, vector stores, or outputs.

Evaluate these **as processing activities with their own purposes and retention**, never dismissing them as "just logs."

### 28.2. Session Replay Easily Over-Captures

Session replay sees inputs, screens, behavior, and sensitive data unless masking is configured. Define **purpose, screen scope, masking, processing conditions, and provider**, then test real flows with synthetic data.

### 28.3. Do Not Keep Raw Files Just to Debug

When an upload fails, copying the raw file into logs or support stores creates hard-to-purge copies. Prefer error codes, file types, sizes, and protected references over full contents.

## 29. Secure Collection Does Not Mean Appropriate Collection

Baseline technical protections include:
- TLS for data in transit.
- Authentication and authorization.
- CSRF protection for applicable flows.
- Input validation and request size limits.
- Rate limiting, anti-abuse, anti-replay.
- Encryption at rest matching risk level.
- Token/secret management, log access control.
- Upload controls and malware checks.
- Access and config-change auditing.

However:
- **Encryption** does not prove data is necessary.
- **Successful login** does not prove reuse purposes are valid.
- **OS permission** is not blanket consent for all activities.
- **API returning 200** does not prove all copies obey retention.
- **A security-certified recipient** cannot receive out-of-purpose data.

**Privacy and security complement each other**: an activity can be well-secured yet still over-collect or lack transparency.

## 30. Partner Collection and Third-Party Data

### 30.1. Do Not Accept Every Field Just Because a Partner Sends It

A server-to-server case: an affiliate provider sends full user profiles and detailed attributes, whereas your app only needs **confirmation that the user is eligible to participate**.

Design the API to receive only **eligibility status** and a reference code rather than the underlying profile used to decide eligibility, if sufficient for purpose and conditions.

### 30.2. Verify Source and Roles

- Who decides the original purpose and collection method?
- Within what scope does the sender have authority to provide data?
- For what purpose may the recipient use it?
- How were individuals informed / given choice under applicable conditions?
- Does it contain others' data, children, or sensitive data?
- What is the correction/erasure mechanism when the source finds errors?
- Does data flow to subprocessors or other regions?

### 30.3. API Integration Is a New Activity, Not a "Harmless Sync"

That data exists at a partner does not entitle a business to **pull the entire profile into its own system**. Assess necessity, purpose, roles, and lifecycle independently.

## 31. Retention and Deletion After Collection

### 31.1. Retention Begins at Collection-Point Design

A web/mobile/API event needs:
- Purpose.
- Data type and identifiability level.
- Storage location.
- Retention period or end-of-need criteria.
- Deletion/de-identification method.
- Rules for logs, backups, and providers (checked separately).
- Owner and reconciliation capability.

**Do not collect first and leave tables with no expiry** simply because no one designed retention yet.

### 31.2. Retention Varies by Purpose

Data needed for accounts, transactions, support, telemetry, analytics, and incidents can have distinct retention criteria under law and purpose. Never pick one arbitrary day count as a universal rule across all data types and countries.

### 31.3. Deleting in One Place Does Not Prove Full-Chain Deletion

When executing valid deletion requests or expirations, inspect:
- Primary databases and replicas.
- Web/client caches or mobile local databases where appropriate.
- Warehouses, exports, and notebooks.
- Logs, queues, DLQs, backups.
- Derived data, feature stores, or relevant AI outputs.
- SDK providers and partners.

Depending on architecture and valid retention duties, stores may have distinct workflows and timelines. **Distinguish deletion requested, executed, and verified.**

### 31.4. Restores Must Not Revive Obsolete Processing

Old backups may retain data or consent/restriction states predating updates. Recovery workflows must **re-apply active rights states and retention rules** before resuming dependent activities.

## 32. Data Subject Rights Relating to Collection Points

Users may ask **what data was collected** or exercise statutory rights under the applicable legal regime.

Execution workflows must link:
1. **Collection point**: web form, SDK, partner API, sensor, or log.
2. **Purpose and conditions**: why data was received/processed.
3. **Source and accuracy**: user-entered vs. system-observed/inferred.
4. **Storage/recipients**: databases, vendors, warehouses, backups.
5. **Specific rights**: access, rectification, erasure, restriction, objection, consent withdrawal, or others where available.
6. **Execution mechanism**: who corrects/halts/deletes and proves results.
7. **Response**: in-scope info without exposing others' data.

### 32.1. Withdrawn Consent Differs from Instant Vanishing

Withdrawing consent for a consent-based activity may require **stopping scoped processing**, yet prior collected data, other purposes, retention obligations, or erasure rights must be assessed separately. Never assume withdrawal means every record everywhere vanishes instantly—or stays kept unconditionally.

### 32.2. Inferred Data Needs Inventorying Too

A system might generate "dropout risk" from web and mobile events. When handling rectification or restriction of source data, evaluate **whether inferred scores remain relevant and how they are used**, rather than updating only form displays.

## 33. Children, Sensitive Data, and Automated Decisions

### 33.1. Child-Appropriate Design

For learning services with children:
- Do not auto-collect detailed behavior simply because an SDK supports it.
- Keep collection notices understandable to the audience.
- Check representative/consent conditions and the child's own rights under applicable law.
- Limit public display of scores, rankings, and personal content.
- Avoid nudging children to share extra private info for bonus points when unneeded.
- Evaluate third parties receiving children's data.

There is no single age threshold or representation rule **universal across all countries**; verify specifically.

### 33.2. Collection Can Enable Sensitive Inferences

Late-night study frequency, course topics, absence durations, or locations can reveal **health, family situation, or habits**. Never inspect only "non-sensitive column names" while ignoring **processing outcomes and linkability**.

### 33.3. Decisions with Significant Impact

If events are used to **rank opportunities, deny perks, or make similar decisions**, purpose and impact differ from measuring lesson counts. Deep screening of transparency, accuracy, impact assessment, and individual rights conditions under applicable law may be needed.

## 34. Privacy Impact Assessment for Collection Activities

A **PIA/DPIA or equivalent assessment** may be advisable or mandatory in certain situations under applicable law, especially when:
- Large-scale behavioral/location tracking.
- Collecting children's or sensitive data.
- Combining web/mobile/API data to profile individuals.
- Collecting from multiple sources in ways users struggle to anticipate.
- Using AI/predictive scores causing significant consequences.
- Sending data to many vendors or processing regions.
- Unclear paths to execute rights or delete derived data.
- Risk of auto-collection before notices/conditions are met.

### 34.1. Core PIA Questions

1. Is the purpose specific and appropriate?
2. Can the outcome be achieved **without collecting personal data**?
3. Which channels actually collect, including SDKs, logs, and queues?
4. Whose data is involved; are third parties/children present?
5. Which data is unneeded and droppable right at source?
6. Which basis/conditions, transparency, and choices apply?
7. Which recipients and environments receive the data?
8. What are tracking/inference/exposure/bad-decision risks?
9. Which controls are **verified by tests**, not just planned?
10. Who owns residual risk and the deployment decision?

Never use a low self-scored risk number to bypass mandatory statutory duties.

## 35. Real-World Pre-Release Testing

### 35.1. Web

- Use **synthetic accounts/data** in test environments.
- Check network requests **on initial page load**, before and after choice actions.
- Inspect scripts/tags, cookies, storage, and third-party endpoints.
- Test forms with out-of-schema fields and synthetic sensitive strings.
- Check URLs, referrers, analytics, and error reporting carry no unneeded info.
- Test logout, account switches, and local cache cleanup where appropriate.

### 35.2. Mobile

- Monitor SDK init, auto-events, network calls, and background behavior.
- Test location/camera/microphone permissions denied or granted at limited precision.
- Test offline queues and choice changes before sync.
- Test logout, shared devices, push tokens, and identifier rotation where relevant.
- Test legacy app versions and SDK upgrades.
- Keep real personal data out of test logs/screenshots unless truly needed.

### 35.3. APIs and Backends

- Test schema allowlists, field/item limits, and nested objects.
- Test unauthorized actors or accessing others' data.
- Test failed request URLs/headers/bodies **do not appear verbatim in logs**.
- Test spoofed, duplicate, expired, and replayed webhooks.
- Test queues, DLQs, retries, and downstream systems.
- Test rights states changing while jobs are queued.
- Ensure exports/warehouse/AI do not re-collect out-of-purpose fields.
- Inspect real vendors, endpoints, and copies.

### 35.4. Test Matrix

| Case | Expected Result |
| --- | --- |
| Webpage opens before optional analytics conditions met | No flows for that purpose initialized or sent |
| Signup form given unpermitted `health_notes` field | Not saved/forwarded; check ingress logs for leakage |
| User denies mobile location | App offers fallback if feature doesn't strictly require location |
| App offline then user disables analytics | Queue stops sending disallowed events |
| API receives out-of-schema `user_profile` | Rejects or handles strictly per approved schema; avoids logging all |
| Webhook resends same event | No unwanted duplicate data |
| Partner adds `device_id` field | Change control/schema test catches before storing/sharing |
| API debug error on request with token | Token never appears in logs/responses |
| User exercises restriction right | Relevant pipelines pause processing within scope while active |
| User disables reminders | Stop collecting/sending feature data; handle existing data per policy |
| Backup restored post-erasure | Does not reopen processing against rights state |
| SDK upgrade hits new endpoint | Detected and sent for review pre-rollout |

## 36. Post-Release Monitoring and Drift Detection

**Collection drift** occurs when an app starts collecting data differing from approved schemas, purposes, or recipients.

Common causes:
- Developer adds an event property to debug.
- Tag manager enables a new script.
- SDK updates version and adds endpoints.
- API switches from explicit fields to spreading `user` objects.
- Crash monitoring starts capturing request bodies.
- Vendor enables reuse/training.
- ETL exports new columns after schema edits.
- Mobile background job flushes stale offline events.

### 36.1. Metrics to Observe

| Metric | What It Signals |
| --- | --- |
| Collection points lacking owner/purpose | Governance gap |
| Count of out-of-schema fields | Over-collection beyond design |
| Unapproved third-party endpoints | New sharing flows |
| Unreviewed SDK/tag changes | Scope creep risk |
| Events sent prior to required conditions | Flawed collection-timing control |
| Logs matching sensitive data patterns | Uncontrolled secondary capture |
| Rights requests untraceable to source | Missing data lineage |
| Lag to stop processing after rights changes | Downstream using stale state |
| Copies/queues exceeding retention | Storage beyond need |

Favor **aggregate stats and test metadata** rather than building individual behavioral profiles just to monitor privacy quality.

### 36.2. Do Not Treat Monitoring as a Substitute for Controls

Monitoring detects drift, whereas **pre-collection gates** stop unneeded data from leaving clients or reaching third parties. Both layers must work together.

## 37. Practice Scenario 1: Web Course Signup Form

### 37.1. Context

A website demands full name, email, birth date, address, phone number, and occupation right when a user wants to try one free lesson. Product says "collect everything now so we don't have to ask again when launching new features."

### 37.2. Purpose Analysis

| Field | Needed at Trial? | Handling |
| --- | --- | --- |
| Session ID or temp account | May suffice | Assess minimal lesson access and anti-abuse |
| Email | Depends on account model | Ask only when needed to save progress/recover |
| Full name | Not by default | Display name or omit |
| Exact birth date | Unsubstantiated | Never collect to hoard; if age group needed, use lower-data method |
| Home address | Not for trial lesson | Do not collect |
| Phone number | Not for trial lesson | Collect when enabling SMS reminders, if conditions met |
| Occupation | Unclear purpose | Do not collect without specific task |

### 37.3. Redesign

- Choose the **lowest-data** trial journey.
- Use progressive profiling for future features.
- Separate essential account data from optional marketing collection.
- Backend rejects out-of-contract fields and avoids excess logging.
- Check analytics scripts for pre-condition event/ID capture.
- State retention, rights, and how trial history is deleted.

**Lesson:** Ability to collect data does not equal **need to collect right now**.

## 38. Practice Scenario 2: Mobile App Requesting Location

### 38.1. Context

A language app wants to suggest nearby offline meetups. Immediately on launch, it requests **always-on precise location**, logs coordinates every few minutes, and sends them to an analytics SDK.

### 38.2. Risks

- Geographic tracking beyond finding meetups.
- Over-broad permission and background capture.
- Ability to infer home and sensitive places.
- Unclear whether analytics vendor receives it.
- Storing history without purpose or expiry.
- Users blocked from exploring the app if they decline.

### 38.3. Better Approach

1. Request location **only when the user taps "Events near me."**
2. Prefer coarse region or city if sufficient for results.
3. Allow manual location entry.
4. Keep background tracking off unless proven necessary.
5. Never inject location into analytics events arbitrarily.
6. Limit retention, caching, and access.
7. Test permission denial, one-time grants, and approximate location where OS supports.

**Lesson:** OS permissions are one control layer, yet **collection granularity/frequency and purpose** depend on product design.

## 39. Practice Scenario 3: API Sending Excess Data to CRM

### 39.1. Context

When a learner contacts support, the backend pushes the entire `user` object to CRM: email, phone, progress, grades, optional health notes, and payment history. Agents only need case ID, necessary contact details, and complaint text.

### 39.2. Risks to Record

- Exceeds support purpose scope.
- CRM vendor and staff see unneeded data.
- Logs, backups, and AI ticket summarizers replicate excess details.
- Harder deletion/restriction as copies spread.
- `user` schema changes silently push new fields to CRM when spreading objects.

### 39.3. Controls

- Design **purpose-specific DTOs** with field allowlists.
- Separate support records from sensitive/other-purpose content.
- Enforce proper actor and case scope.
- Check vendor contract, role, retention, and AI usage.
- Test schema changes and actual payloads.
- Map rights paths and reconcile deletions/restrictions.
- Scrub logs before sending to external monitoring.

**Lesson:** Sharing entire objects for technical convenience creates **uncontrolled secondary data stores**.

## 40. Practice Scenario 4: Offline Event Capture Followed by Choice Change

### 40.1. Context

A mobile app records study events for analytics while offline. The user disables optional analytics offline, then reconnects two days later. The queue still holds hundreds of old events.

### 40.2. Analysis Questions

- Which **purpose** do the events serve?
- What do applicable processing conditions require at capture and transmission?
- Does the queue store personal data or linkable IDs?
- Is choice withdrawal **prioritized for sync**?
- Does the consumer verify fresh state at send/process time?
- How is previously transmitted vendor data handled?

### 40.3. Controlled Design

Separate queues by purpose, minimize payloads, verify authoritative state, and stop resending events under disallowed activities. Test **choice changes, skewed device clocks, retries, duplicate sends, and account switches**.

**Lesson:** **Collection time, local storage time, and transmission time** can differ; never let stale state grant infinite processing rights.

## 41. Practice Scenario 5: Partner Webhook Carrying Children's Profiles

### 41.1. Context

A scholarship partner sends a webhook confirming learner eligibility. Instead of sending just `eligible=true/false`, the partner sends **full transcripts, addresses, family details, and health notes**.

### 41.2. Analysis

- Does the organization need all fields to administer **scholarship benefits**?
- Does the partner have valid basis/conditions to share?
- Does the receiving system allow arbitrary unknown/nested fields?
- Did data enter logs, DLQs, data lakes, or dashboards?
- Do children/representatives have proper rights and notices under law?
- How to handle already-received excess data and copies?
- Are impactful automated decisions triggered?

### 41.3. Remediation

- Renegotiate the **data contract** to accept only needed fields.
- Enforce schema allowlists, secure webhooks, avoid logging raw payloads.
- Limit viewer count and retention.
- Handle already-received out-of-scope data per assessment—never quietly keep it.
- Test sender schema compliance on every release.
- Screen for PIA/DPIA when significant impact exists.

**Lesson:** An API receiving **unsolicited data** can still turn the organization into a processor of unintended personal data.

## 42. Roles and Responsibilities

| Role | Illustrative Responsibility |
| --- | --- |
| **Product owner** | Define purposes, user flows, necessity, and lower-data options |
| **Frontend/web developer** | Minimal forms, script/tag gating, storage, and request verification |
| **Mobile developer** | Just-in-time permissions, SDK init, background/offline, caches, tokens |
| **Backend/API developer** | Schemas, authz, purpose binding, logging, event handling |
| **Data engineer** | Queues, warehouse, lineage, retention, copies, rights synchronization |
| **Privacy/legal** | Assess purposes, basis/conditions, transparency, rights, recipients |
| **DPO where applicable** | Risk advice/monitoring, PIA/DPIA, compliance governance per role |
| **Security** | API, SDK, storage, access security, and incident response |
| **Vendor management** | Provider roles, contracts, subprocessors, exit planning |
| **SRE/observability** | Logs, tracing, caches, secrets, backups, error controls |
| **Support/rights team** | Intake individual requests and reconcile across sources |

Privacy cannot simply be handed to Legal while engineers decide collected events independently: **privacy must live in schemas, clients, APIs, and data lifecycles**.

## 43. Checklist Before Opening a Web/Mobile/API Collection Point

- [ ] Specific purpose assessed and owned.
- [ ] Considered **not collecting** or replacing with aggregated data.
- [ ] Defined appropriate **granularity and collection timing**.
- [ ] Field inventory with quantity/format limits exists.
- [ ] Third-party, children's, or sensitive data screened.
- [ ] Assessed processing basis/conditions and transparency under applicable law.
- [ ] Web forms avoid demanding auxiliary fields at registration.
- [ ] Cookies, tags, analytics, and pixels have clear purposes/recipients.
- [ ] JS/SDKs do not self-collect before conditions of respective purposes are met.
- [ ] Mobile device permissions requested **just in time and minimally**.
- [ ] Evaluated background collection and permissionless alternatives where fit.
- [ ] Device IDs, push tokens, and session IDs have clear need and expiry.
- [ ] Offline queues define behavior when permissions/choices change.
- [ ] API contracts use schema allowlists; avoid ingesting sprawling `user_profile` objects.
- [ ] Endpoints enforce authentication, authorization, and actor–resource checks.
- [ ] PII/secrets kept out of URLs, logs, query strings, and error responses unnecessarily.
- [ ] Webhooks verify source, payload, idempotency, and processing conditions.
- [ ] Never trust client-declared `purpose` or `consent` as sole authority.
- [ ] Vendors/subprocessors, processing regions, and data reuse reviewed.
- [ ] Data map covers APIs, logs, queues, warehouse, AI, and copies.
- [ ] Derived data and profiling activities assessed separately.
- [ ] Retention/deletion/backup/restore designed right from collection.
- [ ] Subject rights traceable back to collection sources and every store/recipient.
- [ ] SDK, tag, schema, and API upgrades under change control.
- [ ] Tested denied permissions, withdrawn choices, offline flows, and network failures.
- [ ] Tests avoid creating or storing real sensitive data unnecessarily.
- [ ] Collection drift monitoring and remediation owners in place.
- [ ] Screened for PIA/DPIA or equivalent where appropriate.
- [ ] Unqualified flows stay safely disabled; never "collect temporarily."
- [ ] Able to prove **collection points run per design**, not just paper diagrams.

## 44. Common Misconceptions

**"No form means no data collected."** False. Browsers, mobile SDKs, network logs, and APIs record data automatically.

**"IP or device ID isn't a name, so definitely not personal data."** Not necessarily. Linkability or identifiability must be evaluated.

**"User tapped Allow location means track anytime."** False. OS permissions do not legitimize every purpose, precision, or duration.

**"One cookie rule works identically in every country."** No such universal rule exists; examine technology, purpose, and applicable law.

**"Generic consent lets every SDK run."** False. Specific purposes, scopes, and conditions apply; do not force every activity onto one basis.

**"HTTPS keeps URL data from leaking."** False. URLs can still enter history, logs, monitoring, and elsewhere depending on flow.

**"Backend rejected excess fields so data was never sent."** False. Bytes reached ingress; minimize at client and control ingress logs.

**"Authenticated API can accept any field."** False. Authentication differs from authorization, purpose, and minimization.

**"Analytics SDK only collects numbers shown on the dashboard."** Never guess from dashboards; inspect actual requests.

**"Mobile is offline so no collection occurred."** False. Data may already reside in local stores or queues.

**"Random IDs cannot track people."** False if the ID is stable and links multiple events.

**"One data map created once is enough."** False. Schema, SDK, and vendor updates make old maps stale.

**"Logs are just for debugging so need no retention or access control."** False. Logs can hold personal data with distinct purposes and risks.

**"Data collected to show lessons is automatically fine for AI training."** Not by default. Assess subsequent purposes and conditions.

**"Withdrawing consent requires deleting all data regardless of purpose."** Cannot generalize. Separate halting scoped processing, erasure rights, and retention duties.

**"Valid webhook signature means sender shared lawfully."** False. Signatures provide technical integrity, not a sharing legal basis.

**"Sending a delete call to vendor means vendor deleted it."** False. Reconcile and verify within scope.

**"Hiding UI elements stops backend collection."** False. Requests, logs, and warehouses can still carry values.

**"User rights only need support in the primary database."** False when data has spread to caches, exports, vendors, or AI.

**"Privacy by Design degrades product features."** Not necessarily. Just-in-time collection, purpose separation, and low-data options typically preserve utility while cutting risk.

## 45. Self-Check Questions

1. Name three primary collection channels and two **non-form** collection points per channel.
2. Distinguish user-typed data, observed data, and partner-supplied data.
3. Why can a stable pseudonymous ID still be personal data?
4. Why would a free-trial form ask for home address? How should it be designed if unneeded?
5. What information can a web server record upon a simple page load?
6. Why keep emails/health notes out of URL query strings?
7. How do cookies, local storage, and IndexedDB differ in storage/transmission?
8. Why can a tag manager introduce unexpected vendor risks?
9. Does OS camera or location permission automatically authorize AI training on that data?
10. An app needs location to find nearby events. List three ways to minimize collection.
11. Why shouldn't push tokens act as universal tracking IDs?
12. An SDK fires events on app startup. Is an analytics toggle in Settings enough?
13. When an offline queue holds events predating consent withdrawal, what conditions must be checked at sync time?
14. How should API contracts handle out-of-schema fields?
15. Why does backend rejection of excess requests not fully protect data at ingress?
16. Compare API authentication against purpose and processing authorization assessment.
17. Does a valid webhook signature mean shared data is lawful?
18. Why can DLQs/retry logs become out-of-purpose personal data stores?
19. What errors can shared-device accounts cause when stitching browser/mobile IDs?
20. Does permission to collect study progress to assist learning automatically allow scholarship ranking?
21. Name places besides the primary database to inspect when executing data deletion.
22. Why does session replay require separate assessment?
23. An engineer enables debug logging of raw request bodies. What are the risks?
24. List triggers requiring re-evaluation of SDKs and APIs.
25. When should a new collection feature be screened for PIA/DPIA?
26. How do you test web/mobile/API with synthetic data while catching unintended capture?
27. A partner sends children's health data via webhook when only eligibility status is needed. What should you do?
28. An analytics event omits email yet contains IP and `lesson_ref`. Can we conclude it is anonymous?
29. Why must choice-withdrawal testing cover queues and vendors?
30. What evidence proves a collection point operates within scope?

**Answer Hints:**

1. Web: cookies, scripts, access logs; mobile: SDKs, sensors, local queues; API: headers/logs, webhooks, tracing.
2. One directly submitted, one observed from interactions, another supplied by external organizations/parties.
3. Can link event chains or tie back to an individual.
4. Omit if unneeded; ask at the exact time and purpose when a real feature arises.
5. IP, timestamp, URL, user agent, cookies, network metadata depending on config.
6. URLs can land in browser history, logs, referrers, or monitoring tools.
7. Cookies auto-send on matching requests; local storage/IndexedDB stay client-side unless code transmits them.
8. Can inject unreviewed scripts receiving data directly from the browser.
9. No; OS permission is a technical gate, while purpose and law require separate review.
10. Ask when feature chosen, use coarse location, allow manual entry, avoid background tracking.
11. Tokens link devices; out-of-purpose reuse expands tracking.
12. Not if the SDK already sent data before the user opened settings.
13. Purpose, basis/conditions, and active rights/choice states at the relevant processing step.
14. Use allowlists, reject or handle only approved schema explicitly; never spread objects.
15. Proxies, gateways, and logs may already see data before app logic rejects.
16. Authentication identifies caller; authorization/purpose/conditions govern what may be processed and why.
17. No; roles, purpose, sharing authority, conditions, and retention still apply.
18. Retains full error payloads, often persisting long-term with broad staff access.
19. Misattributed data/users, false inferences, and leaked prior-account caches.
20. Not by default; that is a distinct purpose and impact.
21. Replicas, caches, queues, warehouses, exports, logs, backups, AI/vectors, vendors.
22. Can capture sensitive screens and typed inputs beyond debugging needs.
23. Exposes passwords, tokens, PII; creates copies in monitoring/partners and extends retention.
24. New fields, endpoints, SDK versions, recipients, purposes, retention, or logging changes.
25. Large-scale tracking, children, sensitive data, AI, multi-source linking, or significant risk; mandatory criteria depend on law.
26. Monitor network, SDK init, requests/logs/schemas, and decline/offline states in test environments.
27. Renegotiate schema contract, block/minimize logging, remediate received data, check sharing conditions.
28. No; account linkability or personal inference still requires assessment.
29. Data may transmit asynchronously or vendors may keep using copies.
30. Approved schema and purposes, live traffic, runtime configs, minimized logs, test results, vendor reconciliation.

## 46. Key Takeaways

- **Web, mobile, and API collection includes both active and automatic capture.** Forms are not the only source; SDKs, cookies, permissions, logs, queues, and webhooks all require inventorying.
- **Purpose and necessity must drive collection-point design.** Never collect "just in case" or pass entire objects when a few fields suffice.
- **OS permissions, API login, and encryption do not prove privacy compliance.** Validity depends on activity, data, subjects, and applicable law.
- **Both client and server must be controlled.** Gate before SDK init, enforce schema allowlists at ingress, bind purposes, and check permissions downstream.
- **Data leaves the client once yet can spawn many copies.** Logs, monitoring, warehouse, AI, backups, and vendors need defined purposes, retention, and rights mechanisms.
- **Privacy preferences change over time.** Offline sync, queues, SDKs, and jobs must not keep operating on stale states.
- **Privacy by Design** demands testing actual live flows and monitoring drift—not relying solely on policy prose or intended configs.

Closing question: **"If someone asks today what the app collected about them via browser, phone, and API, can we point to the complete purposes, sources, recipients, retention periods, blocked unneeded data, and how rights are executed on every copy?"**

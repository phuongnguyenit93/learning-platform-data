# Testing Actual Data Collected

## 1. Why Test What Is Actually Collected Instead of Just Reading Docs?

An online learning platform may publish that its signup form requires only email and display name. In code, the product team also declares only those two fields. Yet an embedded analytics library may silently send **IP address, user agent, full URL, device ID, search queries, timestamps, and behavioral events** to a third party as soon as the user opens the page. The backend may log entire request bodies; an offline queue may keep flushing events after the learner turns analytics off.

The gap between **"what we intend to collect"** and **"what the system actually collects"** is why data collection must be tested across live paths and real application states.

**Actual data collection testing** is observing, measuring, reconciling, and verifying **which personal data is actually generated, accessed, captured, transmitted, buffered, or transferred to recipients** when the product runs, against approved purposes, legal conditions, designs, and data contracts.

This lesson belongs to the **Data Collection** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. It connects module principles into verifiable engineering work: **purpose specification before collection, source minimization, transparency of actual flows, Privacy by Design, sharing limits, retention/deletion, subject rights, and privacy impact assessments**.

### Learning Objectives

After studying, readers can:

1. Explain why checking schemas or privacy notices **is insufficient** to know what data is actually collected.
2. Distinguish **actively entered data, automatically observed data, metadata, derived data, and vendor-bound data**.
3. Design test scopes covering **web, mobile, backend, SDKs, APIs, cookies, logs, traces, queues, batch jobs, and server-to-server**.
4. Create an **expected collection contract** specifying purpose, fields, timing, frequency, precision, source, and recipients.
5. Use **synthetic/mock** data to observe requests/responses, storage, and collection outcomes without exposing real data.
6. Test choice states, including **no choice yet, declined, accepted, withdrawn, offline, logged out, and fresh sessions**.
7. Write test cases with **PASS/FAIL** criteria, evidence, coverage, and conclusion limits.
8. Organize **CI/CD gates, runtime checks, and drift-remediation workflows** when out-of-design collection occurs.
9. Coordinate product, privacy, security, engineering, QA, and vendor owners to keep tests valid as systems evolve.

> **Legal Scope:** GDPR—especially Article 5 principles, transparency rules, processing bases, consent where applicable, and data protection by design/default under Article 25—serves as an illustrative example for testing. Vietnamese law and each jurisdiction have distinct rules, concepts, conditions, rights, and deadlines. A technically passing collection test **does not prove processing is lawful**; conclude against actual operations and applicable law.

## 2. Distinguish "Permitted to Collect," "Intended to Collect," and "Actually Collected"

Useful testing keeps three information sets distinct:

| Set | Origin | Meaning |
| --- | --- | --- |
| **Allowed / Approved** | Purpose decisions, basis/conditions, data contracts, policies, risk reviews | Permitted scope under current conclusions |
| **Expected / Designed** | UX designs, schemas, events, SDK settings, data flows | Behavior the product team believes the system implements |
| **Observed / Actual** | Real requests, payloads, cookies, storage, logs, queues, vendor records, runtime tests | What actually occurred within observed scope |

Four outcomes can occur:

1. **Approved = Expected = Observed:** valid evidence within tested scope.
2. **Observed contains fields absent from Expected:** possibly caused by auto-collect, logging, SDKs, or integration bugs.
3. **Expected already exceeds Approved:** original design over-collects even though code matches design.
4. **Observed omits Expected data:** might be a collection-reduction improvement, or a functional bug / observer blind spot.

**Never treat "matches docs" as automatically safe.** If docs allow an unneeded field, doc-matching tests merely prove the system accurately collected **what was wrongly designed**.

### 2.1. Central Questions

For every collection activity, ask:

- **Why** is this data needed?
- **Who** is the data subject; are third parties involved?
- **Which fields** are generated or received?
- **How granular**, including location and timestamps?
- **When** does it trigger; does it run automatically?
- **How often** per task or session?
- **Which IDs** link the data (person/device/tenant)?
- **Who receives it**, including third parties or subprocessors?
- **Where does it go next**—logged, queued, stored, or inferred?
- **When users decline/withdraw**, do flows stop under required conditions?
- **When purpose ends**, how are data and copies disposed of?

## 3. "Collection" Scope Is Wider Than Form Fields

A test suite checking only form inputs misses many sources.

| Source | Example Data | Easily Missed Points |
| --- | --- | --- |
| Form/web UI | Email, name, answers, file uploads | Hidden fields, autosave, drafts, pre-submit writes |
| Browser telemetry | URL, referrer, user agent, receiver-observed IP, clicks | Auto-sent on page load |
| Cookies/local storage | Session ID, visitor ID, preferences | Created before user finishes choosing |
| Mobile SDKs | Advertising/app ID, device info, crash events | Runs at app init or in background |
| API/backend | Headers, body, path, query, IP, auth context | Middleware and reverse proxy auto-logging |
| Event collector/queue | Topic, payload, retry metadata | Records persist even when downstream drops |
| Observability | Traces, errors, metrics, replay | Captured bodies, form text, token-bearing URLs |
| Third-party widgets | Chat, video, maps, CDNs, captchas | Direct network calls from device to provider |
| Data warehouse | Raw events, joins, derived IDs | Copies and inferred data |
| AI/ML | Prompts, embeddings, feature logs, outputs | Out-of-purpose training, evaluation, profiling |
| Support/CRM | Tickets, emails, interaction logs | Agents manually entering others' data |
| Exports/backups | Archives, snapshots, debug dumps | Data persisting in temporary/invisible stores |

**Key point:** A request sent yet blocked before the primary database may still have been **received or transmitted** at another component. State precisely where data traveled and conclude accordingly.

## 4. Defining Observation: Capture at Source, Transit, Receipt, and Storage Differ

~~~mermaid
flowchart LR
    A[User/Device] --> B[App Creates Event]
    B --> C[Buffer/SDK]
    C --> D[Network Request]
    D --> E[Gateway/Collector]
    E --> F[Queue or DB]
    F --> G[Warehouse/AI]
    E --> H[Vendor/Processor]
    F --> I[Logs/Backups/Exports]
~~~

A test must name the **observation point**. Example:

- UI check: form has no date-of-birth field.
- Client check: browser emits no events carrying birth date.
- Network check: birth date absent on observed requests.
- Backend check: collector receives/stores no birth date.
- Vendor check: partner API or workspace receives no birth date within verifiable scope.

Never infer the whole chain from a single point. **Not seeing a field in the Network tab does not prove the server didn't send it to a vendor** via server-to-server integration.

### 4.1. Three Levels of Evidentiary Claims

**Weak:** "No personal data observed."

**Better:** "Across tested web flows using synthetic accounts, email was not observed in payloads sent to listed destinations."

**Stronger with sufficient evidence:** "Client, backend collector, job queue, and verified vendor destination tests detected no email in event X under state Y, for build Z and data contract version N."

Even the third claim remains **bounded to tested paths and states**; never assert zero copies exist in unobserved systems.

## 5. Principles for Designing a Privacy Test Campaign

An actual-collection test campaign should follow:

1. **Purpose-first:** define purpose and needed data before measuring.
2. **Evidence-driven:** rely on real runtime behavior, not vendor brochures.
3. **Source-first:** prefer verifying controls where data originates.
4. **Multi-layer:** observe client, network, server, and downstream.
5. **Negative testing:** test declines, withdrawals, errors, and unauthorized cases.
6. **Representative:** test meaningful platforms, states, and behaviors.
7. **Safe fixtures:** use synthetic accounts/data; never harvest extra real data just to test.
8. **Reproducible:** log build, environment, scenario, timestamp, and outcome.
9. **Risk-based:** deepen testing for sensitive data, children, and new recipients.
10. **Continuous:** re-test whenever SDKs, features, purposes, or vendors change.

### 5.1. Never Use Testing as an Excuse to Over-Collect

Needing payloads sent to a collector so QA can inspect them does not justify putting real learner info in test environments. Build **synthetic data** mimicking risk shapes, and secure logs and evidence files.

## 6. Build a Data Collection Test Plan Before Opening the App

Minimum test documentation should list:

| Item | Content |
| --- | --- |
| Feature & Purpose ID | Feature/purpose under test |
| Legal/condition reference | Basis and conditions evaluated by authorized team |
| Data contract version | Permitted fields |
| Subject persona | New learner, child if valid in synthetic setup, admin, parent |
| Platform | Web, iOS, Android, app version, browser |
| Entry points | Signup, lesson open, upload, video view, support |
| State matrix | Unchosen, declined, granted, withdrawn, offline, stale session |
| Trigger | Page load, click, crash, background, retry |
| Expected events | Event names, fields, frequency, destinations |
| Forbidden data | Disallowed fields or info classes |
| Observation points | Browser, proxy, gateway, queue, warehouse, vendor |
| Evidence | Sanitized payloads, test logs, reconciliation results |
| PASS/FAIL | Concrete criteria and discrepancy triage workflow |
| Owner/reviewer | Who executes and who decides remediation |
| Retest triggers | Releases, SDK updates, vendor changes, notice/consent edits |

### 6.1. Build the Matrix Before Running

~~~text
Test Plan ID: COLLECT-LEARNING-001
Feature: save lesson progress
Purpose: resume_learning
Persona: authenticated learner
Trigger: progress reaches valid checkpoint
Expected fields: lesson_id, checkpoint, needed updated_at
Expected recipient: approved progress service
Forbidden fields: email, health_note, exact_gps, raw_text, auth_token
Expected frequency: per designed checkpoint
Observed at: mobile/browser -> gateway -> progress DB -> logs
States: online, offline, session switch, logout, retry
PASS: matches purpose/fields/scope with no leaks to logs/vendors
~~~

This is a training example. **updated_at**, checkpoint intervals, and other parameters require feature-specific evaluation rather than universal assumptions.

## 7. Data Collection Contract: Specifying What May Be Observed

A **collection contract** must be more specific than a table or event name. It specifies **when, how, at what precision, from whom, to where, and under what conditions** data is collected.

~~~yaml
# Educational example, not production-ready config.
collection_contract_id: lesson_progress_v1
owner: learning_product
purpose_id: resume_last_checkpoint
data_subject_scope:
  - authenticated_learner
collection_sources:
  - first_party_web
  - first_party_mobile
trigger:
  - meaningful_progress_checkpoint
  - on_pause_if_necessary
allowed_fields:
  lesson_id:
    type: string
    reason: identify_lesson
  checkpoint:
    type: number
    reason: resume_from_position
  updated_at:
    type: timestamp
    reason: synchronize_if_needed
identity:
  account_reference: resolved_in_authenticated_backend
forbidden_fields:
  - email
  - exact_location
  - health_data
  - raw_page_text
  - device_fingerprint
  - access_token
precision_and_frequency:
  timestamp_precision: approved_by_owner
  checkpoint_interval: validated_against_resume_quality
recipients:
  - first_party_progress_service
processing_conditions:
  - authenticated_and_authorized
  - purpose_condition_satisfied
local_buffer:
  ttl: approved_by_owner
storage:
  retention: mapped_to_progress_policy
  deletion_and_rights: supported_by_inventory
evidence_required:
  - network_payload_test
  - backend_schema_test
  - log_redaction_test
  - offline_retry_test
review_triggers:
  - new_field
  - changed_frequency
  - new_sdk_or_vendor
  - new_persona
  - purpose_change
~~~

Values like **approved_by_owner** and **validated_against_resume_quality** denote pending work—never ship them verbatim to production and claim compliance.

### 7.1. Distinguish Input, Output, and Destination Contracts

An endpoint may accept only two fields while middleware injects **IP, user agent, session reference** into warehouse events. Inspect:

- Input: request from device.
- Enrichment: server/SDK-added fields.
- Output: stored records or post-processing messages.
- Destination: actual receiving parties.
- Retention: copies retained after collection.

## 8. Classifying Observed Data

Test reports must do more than list key names. Classify:

| Category | Examples | Considerations |
| --- | --- | --- |
| Direct identifiers | Email, name, phone number | Needed for this purpose? |
| Indirect identifiers | User ID, cookie ID, device ID | Can link users across sessions or services |
| Behavioral data | Opened lessons, watch time, clicks | Needed at this granularity/frequency? |
| Device/network data | IP, user agent, OS, connection info | Stored/matched by recipients? |
| Location | GPS, region, IP-inferred location | Precision and collection duration |
| Sensitive data | Health records, accessibility support, private text | Special conditions, breach impact |
| Free-text content | Chat, submissions, notes, queries | Can contain unpredictable data |
| Derived data | Risk scores, segments, embeddings | Creates personal profiles? |
| Security secrets | Tokens, passwords, OTPs, API keys | Never record/expose in test evidence |
| Technical metadata | Timestamps, routes, referrers, errors | Can still be personal data when linked |

### 8.1. Hashing Does Not Automatically Anonymize

Hashing emails or swapping user IDs for codes can still permit matching, linking, or re-identification. When observed, document **generation method, linkability, and purpose** rather than skipping fields named `hashed_id`.

### 8.2. Do Not Infer Sensitivity Solely from Field Names

A `health_status` key might hold harmless mock values in QA while holding sensitive real info in production. Conversely, `notes` or `event_property` can carry medical records or children's info despite neutral names. Inspect **safe sample payloads, schemas, and origins**.

## 9. Preparing Test Environments Without Causing New Leaks

Privacy testing is itself **a data processing activity**. Capturing HAR files or payloads can record cookies, tokens, and personal info if unprepared.

### 9.1. Safe Practice Principles

- Create **test accounts** on authorized systems using synthetic details like `learner-a@example.invalid`.
- Test only authorized apps, tenants, and endpoints in scope.
- Clearly tag mock accounts and organizations.
- Never include real people's passwords, tokens, or ID docs in screenshots/HARs.
- Isolate test environments from production where feasible.
- Verify **real destinations** of test SDKs to avoid pushing sensitive-shaped mock data into production vendor workspaces.
- Restrict capture access, retention duration, and report sharing.
- Use mocks/adapters when needed to prevent sending test requests to live third-party providers.
- Plan cleanup of test accounts, exports, and unneeded evidence.
- Never run tests causing data loss or disruption to real users.

### 9.2. Production Verification

In some architectures, only production exposes real CDN configs, processing regions, SDKs, or vendors. Where production checks are needed, favor **config audits, metadata checks, and approved low-risk tests with test accounts**—never harvesting real user payloads or probing unauthorized endpoints.

### 9.3. Never Upload Raw HARs to Unauthorized Tools

HAR files can hold **cookies, bearer tokens, personal URLs, request/response bodies, and headers**. Sanitize before sharing, inspect output files carefully, and keep encrypted originals under policy if needed as evidence.

## 10. Web: Observing Requests via Browser Developer Tools

Useful manual workflow for web apps:

1. Open a clean test browser profile targeting the authorized environment/test account.
2. Open Developer Tools, **Network** tab, enable request logging.
3. Enable **Preserve log** to catch redirects and initial page loads.
4. Check filters for Fetch/XHR, Doc, Script, Img, Beacon/WebSocket, and other types supported.
5. Reload from scratch; record **initialization requests before any interaction**.
6. Perform each meaningful action: open lesson, start video, finish, open form, submit form.
7. For each request, inspect **target URL/hostname, method, query, headers, payload, cookies, timing, initiator**.
8. Separate first-party, CDN, and third-party by **actual role**, not domain alone.
9. Toggle consent/choice states, log in/out, and verify requests update properly.
10. Export sanitized evidence, recording build ID and reproduction steps.

**Remember:** DevTools sees browser traffic and some client storage. It **cannot directly see server-to-server calls, reverse proxy logs, or data warehouse copies**.

### 10.1. Network Traffic Is Not Just Fetch/XHR

SDKs can transmit via:

- Image/pixel requests.
- Navigation URLs with query params.
- WebSockets.
- Beacons or unload requests on tab close.
- Third-party iframes.
- Service workers.
- Scripts or assets carrying identifying params.
- Form submissions or redirects.

Filtering only XHR misses beacons and pixels.

### 10.2. Test the Page Before Clicking Anything

A vital test is **user just opened the page, zero interaction**. Cookies and telemetry often initialize here. Never start capturing after logging in or clicking "I agree," or you miss the exact flow needing verification.

### 10.3. Referrers and URL Queries

Even when bodies lack emails, URLs or **Referer headers** sometimes expose private paths/details. Inspect link structures, referrer policies, redirects, and third-party calls. Never put token-bearing URLs into unprotected reports.

## 11. Web: Inspecting Cookies and On-Device Storage

Beyond Network, check **Application/Storage**:

- Cookies: name, domain, attributes, expiry, purpose.
- Local Storage and Session Storage.
- IndexedDB or client-side databases.
- Cache Storage.
- Service worker registrations and related queues.
- Values created pre- vs. post-choice.
- Identifiers regenerated after clearing cookies or logging out.

### 11.1. Cookie Testing in Unchosen State

Run in a fresh session:

1. Clear prior test state within authorized environment.
2. Open page without granting optional tracking.
3. Record created cookies/storage.
4. Classify **essential**, optional, security, analytics, marketing per assessed purposes.
5. Verify optional-purpose cookies aren't set under unmet conditions.

**Never infer that every cookie requires consent** or every pre-consent cookie is illegal. Conditions depend on law, purpose, and role; tests verify alignment with **assessed conclusions**.

### 11.2. Clearing Cookies Does Not Prove Collection Stopped

Systems may keep sending **device IDs, server IDs, or queued events**. Verify transmission and processing after decline/withdrawal, not solely one cookie's presence.

## 12. Mobile: Inspecting SDKs and Background Capture

On iOS/Android, data originates from app code, analytics SDKs, crash SDKs, push notifications, ad services, OS APIs, and background jobs.

### 12.1. Mobile Matrix Should Cover

| State | Action | What to Observe |
| --- | --- | --- |
| First install | Launch app first time | Which SDKs init, which IDs created |
| Unauthenticated | View public screens | Any visitor/device IDs transmitted |
| Before optional choice | No choice made yet | Which events generated or sent |
| Denied | Decline optional tracking | Scoped collection halts accurately |
| Granted | Allow under conditions | Only approved events/fields |
| Withdrawn | Turn choice off | Future scoped processing stops |
| Background | Send app to background | Any ongoing sensors/tracking or queues |
| Force close/relaunch | Kill and reopen | Choice state and queue persistence |
| Offline → online | Drop and restore network | Valid replay, right ID and scope |
| Logout/account switch | Switch accounts | Account A's events never sent under B's identity |
| Version update | Upgrade SDK/app | Any new auto-collected fields |
| Crash | Trigger synthetic error | Crash report omits form data/secrets |

### 12.2. Tools and Testing Authority

Observe traffic using approved network proxies, test builds with minimal logging, mock APIs, and vendor test dashboards. **Configure traffic inspection only on test devices/environments under your control**; never tamper with others' devices or bypass external app protections.

### 12.3. Certificate Pinning and Encrypted Traffic

Some apps block standard proxy inspection. Never conclude "no data is sent" from that. In authorized environments, use **instrumented test builds, mock destinations, SDK debug modes, or server/vendor ingress checks**. Avoid casually disabling security controls in production.

### 12.4. SDK Documentation Is an Input, Not a Result

Vendors may state an SDK "collects no custom PII," while a developer accidentally passes email as a **custom property**. Conversely, SDKs may append IPs or metadata beyond app arguments. Check both **configuration and actual payloads**.

## 13. Backend Ingress: Data Captured at Gateways and Middleware

Do not stop observing at the browser. Backends log and transform data.

Places to inspect:

- API gateways and reverse proxies.
- Authentication middleware.
- Request/response interceptors.
- Form/file upload handlers.
- Event collectors.
- WAF/security logs within policy limits.
- Application logs and error handlers.
- Dead-letter queues and retry stores.
- Transformation/enrichment jobs.
- Exports and debug endpoints.

### 13.1. Seemingly Minimal Request Example

~~~json
{
  "lesson_id": "lesson-8",
  "checkpoint": 0.8
}
~~~

The body holds just two fields, yet the server processes:

- IP, user agent, request timestamp.
- Session user ID.
- Tenant and role from auth context.
- Correlation ID.
- Client or proxy headers.

This metadata **may be needed for auth, security, or operations**, yet must be classified, purpose-bound, and retention-limited—never assumed harmless.

### 13.2. Minimal Server-Side Test

Send two identical requests: one carrying a synthetic extra field **health_note**, one matching the schema. Verify:

1. Backend rejects/drops the unapproved field per design.
2. Prohibited field value never enters logs.
3. Field never forwards to queues, warehouse, or vendors.
4. Diagnostics emit **without sensitive content** to catch config bugs.
5. Valid requests still complete normally.

### 13.3. Earlier Rejection Is Usually Better

If the gateway accepts any payload and the backend drops fields after raw logging, the prohibited field **already traversed the intake environment**. Prefer bounding at client and appropriate ingress layers, backed by defense in depth.

## 14. Third-Party Direct-to-Vendor vs. Server-to-Server

Two distinct paths exist:

~~~mermaid
flowchart TD
    A[Web/Mobile] --> B[First-Party API]
    B --> C[Vendor API - Server-to-Server]
    A --> D[Vendor SDK/API - Direct-to-Vendor]
    B --> E[First-Party DB/Logs]
    C --> F[Vendor Storage/Subprocessor]
    D --> F
~~~

Browser tests show requests to **api.mycompany.example** yet miss server-to-vendor calls. Conversely, server logs miss SDK calls going straight to partners.

### 14.1. Gather Evidence for Both

- **Client-side:** network/SDK calls and destinations.
- **Server-side:** egress logs with minimal metadata, connector configs, backend tests.
- **Vendor:** test workspace, ingested records, auto-enrichment configs, retention, deletion support.
- **Contract:** approved fields, purposes, and recipients.

### 14.2. Check Auto-Enriched Data

Even on minimal requests, recipients observe IPs, timestamps, client metadata, and attach visitor IDs. Privacy teams must check **all data types recipients actually process**, not just your app's custom JSON.

### 14.3. First-Party Domain Does Not Mean First-Party Processing

A company-owned subdomain might proxy straight to a vendor; a service under your domain may be operated by a processor. Classify roles by **purpose, control, and real relationship**, not domain names.

## 15. Testing Data in Logs, Metrics, and Traces

Logs and observability frequently replicate data outside business schemas.

### 15.1. Patterns to Catch

| Place | Scenario | Suitable Test |
| --- | --- | --- |
| Access log | Logs URLs containing tokens/emails | Use mock URL with marker; check logs sanitized |
| App log | Logs full request body | Send synthetic prohibited field and search controlled marker |
| Error tracker | Logs stack with free text | Trigger synthetic error with mock input |
| APM trace | Puts user ID/email in span attributes | Inspect traces from test account |
| Metrics | Uses email as label | Check label cardinality and contract |
| Session replay | Captures sensitive form input | Test masking/pre-consent capture per conditions |
| Debug dump | Saves payload copies | Verify creation conditions, permissions, and TTL |
| Security log | Logs excess metadata | Reconcile purpose and retention without blinding essential logs |

### 15.2. Synthetic Markers

Use values like:

~~~text
email: qa-person-041@example.invalid
text_input: SYNTHETIC_PRIVATE_MARKER_041
token_example: FAKE_TOKEN_DO_NOT_USE
note: SYNTHETIC_HEALTH_FIELD_041
~~~

Search across **authorized test sinks**, avoiding printing raw captures on public screens or broad tickets. Markers trace data paths yet must never serve as real secrets.

### 15.3. Fix the Root Cause of Capture

If a marker shows up in an error tracker, do not merely delete that one event manually. Fix **log instrumentation**, update allowlists, and re-test the entire path. Purging existing copies is a separate remediation step under applicable conditions.

## 16. Consent, Choice, and States to Test

A critical test is whether systems truly respect choice states for **each individual purpose**.

### 16.1. State Matrix

| State | Scenario | Expected Verification Under Approved Conditions |
| --- | --- | --- |
| **Unknown/not chosen** | User made no choice yet | Do not init/collect optional purpose if conditions unmet |
| **Denied** | User declined | Emit no events for declined purpose |
| **Granted** | Valid user allowance | Collect only approved fields and frequencies |
| **Partial** | Allows analytics, not marketing | Never conflate two purposes |
| **Withdrawn** | User withdrew consent | Halt future processing relying on withdrawn consent per law |
| **Re-granted** | Choice re-enabled validly | Do not blindly replay all old events if conditions unmet |
| **Expired/invalid state** | Version/purpose expired | Explicit handling rules and no fail-open |
| **Device/account switch** | A to B | Never misapply A's state/ID to B |
| **Offline** | State changed without network | Sync and handle queues without out-of-scope sends |
| **Browser refresh/reinstall** | New session or fresh install | Never auto-enable tracking outside conditions |

### 16.2. Notes on Processing Bases

Not every activity relies on **consent**. Core operations or security may rest on distinct bases/purposes with their own boundaries. Tests must check **the right purpose gate**—never assume declining marketing must disable login or security logs.

### 16.3. Measure Reality at Both Source and Destination

An OFF switch in UI is insufficient. Verify:

- SDK generates no disallowed events needlessly.
- Requests never reach collectors or block at the right boundary.
- Stale events are not replayed against rules.
- Vendors receive no out-of-scope events.
- Runtime logs record no excess entries.
- Core features remain usable without optional purposes.

## 17. State Machine for Conditional Collection

~~~mermaid
stateDiagram-v2
    [*] --> Unknown
    Unknown --> Denied: Decline
    Unknown --> Granted: Valid consent
    Denied --> Granted: Valid choice change
    Granted --> Withdrawn: Withdraw
    Withdrawn --> Granted: Valid re-selection
    Granted --> Restricted: Conditions/policy change
    Restricted --> Granted: Re-permitted
    Denied --> Denied: App reopened
    Withdrawn --> Withdrawn: App reopened
~~~

A state machine is a **test model**; statutory rules may dictate specific notices, evidence recording, and execution details.

### 17.1. Dangerous State Transitions

- SDK initialized before state finished loading.
- User chose "Decline" yet queued requests still flushed.
- User switched devices causing state desync.
- App relaunched and defaulted to "Granted."
- New purpose version mis-mapped to stale consent.
- User A logged out, yet A's event emitted under B's ID.

### 17.2. Test State Transitions, Not Isolated Screens

The same "analytics OFF" UI can represent **never chosen** or **withdrawn**. Prior-session events, retries, and caches behave differently. Test **transition histories**.

## 18. Offline Queues, Retries, and Background Jobs

Data can be **captured offline**, saved locally, and sent on reconnect. Untested, privacy toggles might stop new events while still flushing old queued ones.

### 18.1. Test Scenario

1. Install test build; set valid choice for optional purpose.
2. Switch device offline.
3. Generate actions using synthetic data.
4. Change/withdraw choice as supported offline.
5. Log out or switch test accounts if relevant.
6. Reconnect network.
7. Observe which events send, under which IDs, and with which state revision/basis.
8. Check backend dead-letter and retry queues, not just client.
9. Verify out-of-scope events follow approved rules.
10. Document policies for **events captured pre-withdrawal** vs. **future processing**.

### 18.2. No Universal "Delete All Old Events" Rule Fits All Cases

Handling pre-withdrawal data, retention obligations, or other bases depends on applicable law. Yet systems must never arbitrarily continue **activities relying on withdrawn consent** or expand purposes.

### 18.3. Test Delayed Jobs

A server-to-server job might execute after account deletion/closure. Verify **approvals, state versions, subject, tenant, purpose, and execution time** per policy before forwarding.

## 19. Testing Collection Frequency and Duration

A dataset with just three fields can still be excessive if collected **every second continuously for months**.

### 19.1. Quantities to Distinguish

- **Collection frequency:** how often the system generates events.
- **Transmission frequency:** how many network calls occur; one call may batch events.
- **Sampling rate:** fraction of events kept or sent.
- **Collection window:** timeframe when the feature genuinely needs data.
- **Precision:** decimal places, GPS accuracy, or timestamp resolution.
- **Retention:** how long generated data persists.
- **Identifier scope:** per request, session, account, or cross-app.

### 19.2. Video Lesson Example

Purpose: let learners resume lessons after disconnection.

Options:

1. Collect checkpoints every second.
2. Collect on pause/seek/finish plus a tested periodic interval.
3. Collect only on lesson finish.
4. Track progress locally and sync conditionally.

Tests must compare **resume reliability, event volume, byte size, accuracy, and privacy impacts**—never blindly picking the lowest event count if it breaks essential functionality.

### 19.3. Recording Results

~~~text
Scenario: 10-minute video playback, one pause and one finish
Expected: 3-5 meaningful checkpoint events (hypothetical design target)
Observed: 604 progress events
Variance: exceeds approved collection budget
Investigation: interval handler runs every second despite feature not needing it
Action: stop excess timer, replace with meaningful triggers, test crash/recovery
~~~

Numbers are **examples**, not universal default budgets.

### 19.4. Test Sensors Across Lifecycles

For microphone/camera/GPS, observe **start triggers, stop triggers, OS permissions, background state, app termination, and local storage**. Halting network transmissions does not prove the sensor stopped capturing on-device.

## 20. Data Precision Must Also Be Tested

Suppose the purpose only needs city to locate learning centers, yet requests send 6-decimal GPS coordinates. Even with a valid purpose, **precision exceeds need**.

| Purpose | Potentially Sufficient Info | Inspect for Excess Granularity |
| --- | --- | --- |
| Find nearby center | User-selected district/city | Continuous GPS, travel history |
| Know completion day | Completion date | Millisecond timestamps if unneeded |
| Confirm age eligibility | Age-threshold status | Full DOB stored indefinitely |
| Measure API latency | Per-route histogram | Personal IDs and query-bearing URLs |
| Recommend content | Self-selected topics, completed lessons | Full external web browsing history |

Never assume "coarse" is always safe. Coarse regional data in a tiny cohort can still identify individuals when combined with other info.

## 21. Detecting Auto-Collection Before Any User Action

Actions likely to auto-generate data:

- First page load.
- App initialization.
- Consent manager loading.
- Chat widget injection.
- Analytics auto pageview.
- Session replay init.
- Crash/error reporting startup.
- A/B test assignment.
- Push token registration.
- Third-party media embeds.
- Preload/prefetch resources.

### 21.1. "Zero-Action Test" Design

**Scenario:** Open the app and wait quietly for an appropriate observation window; do not log in, click buttons, or make optional choices.

**Observe:** Which requests, cookies, visitor IDs, payloads, recipients, and sensors fire.

**Conclude:** Classify by purpose and conditions. Ask whether info is **needed for basic display/operation** or triggered an unintended optional flow.

### 21.2. Do Not Assume Every Resource Request Is Analytics

Loading CSS, fonts, or video serves features yet still exposes IP/metadata to providers. Check **destinations, vendor roles, request contents, and purposes**. Never flag all third-party calls as violations—nor ignore them merely as "asset loads."

## 22. Forms, Autosave, and Unsubmitted Data

A user may type sensitive info into a form and close it without clicking Submit. Mechanisms like **autosave, session replay, input telemetry, or error reporting** may already have captured that text.

### 22.1. Test Scenario

1. Open form with test account.
2. Type a synthetic sensitive-shaped marker.
3. Do not click Submit.
4. Switch tabs, trigger validation error, refresh, or close page.
5. Inspect network, local storage, session replay, error reports, and server drafts.
6. Compare against disclosed purposes, needed data, and draft retention rules.
7. Verify draft collection stops / purges per policy.

### 22.2. Rich Text, File Uploads, and Metadata

Uploaded files can hold author metadata, GPS in images, or third-party info. Tests should inspect **received file scope, processing steps, previews, thumbnails, virus scans, logs, and storage**—not just filenames.

### 22.3. Never Test with Real Health Data

Use synthetic files and text. If testing EXIF photos, generate synthetic samples in controlled environments and delete afterward.

## 23. Checking Data in Cookies, URLs, and HTTP Headers

Personal data does not live solely in JSON bodies.

### 23.1. Places to Inspect

- Query strings like email, `student_id`, or tokens.
- URL paths holding user IDs.
- Cookies and Set-Cookie.
- Referer headers.
- Authorization headers and session context.
- Custom headers holding user IDs.
- IP and connection metadata at servers/vendors.
- WebSocket handshakes and messages.
- Redirect Location headers.
- Error URLs and diagnostic links.

### 23.2. Protect Secrets in Evidence

A HAR file holding live session cookies lets others hijack sessions if still valid. Keep out of training docs, open chat, or broad ticket queues. Store **header/field names and detection flags** rather than live secret values.

### 23.3. Classifying Server Metadata

IP addresses may be needed for networking or service security, yet require assessing **logging, retention, recipients, and linkability**. Never infer "we don't collect IP" just because app code lacks an `ip_address` variable.

## 24. Collection via AI, Chatbots, and Recommendation Systems

A learner asks a chatbot: "I don't understand this lesson." Data transmitted may include:

- Current question.
- Entire chat history.
- Name, email, and account ID.
- Lesson and grade records.
- Retrieval context from private docs.
- System metadata, device info, request IDs.
- Model outputs/embeddings and logs.

### 24.1. Separate Purposes for Testing

| Activity | Data to Observe | Question |
| --- | --- | --- |
| Answer current question | Prompt and minimal context | Sending unneeded full profile? |
| Save history for learner review | Conversation records | Proper limits and choices? |
| Safety monitoring | Logs/flags per policy | Capturing excess content? |
| General model improvement | Training/evaluation data | Distinct purpose/conditions present? |
| Recommend lessons | Features/embeddings | Generating or retaining sensitive labels? |
| Share with model provider | Request payload, recipient, retention | Any secondary vendor purposes? |

### 24.2. Test Beyond Inputs

Models can produce **inferred scores, psychological labels, capability ratings**, stored on profiles or shown to instructors. Collection tests must record **newly generated data** if stored/processed as personal data.

### 24.3. Test RAG and Multi-Tenant Isolation

A retrieval bug can pull another learner's document into a prompt unasked. Tests must verify **subject/tenant authorization prior to retrieval**, context minimization, and keeping raw prompts out of out-of-purpose logs.

## 25. Children, Sensitive Data, and Vulnerable Individuals

Heightened testing should cover:

- Children's accounts and statutory conditions/representatives.
- Learners using assistive accessibility tech.
- Support forms containing health details.
- Group assignments containing others' info.
- Educational content revealing private attributes.
- Precise location or microphone/camera.
- Behavior inferred into adverse labels.

### 25.1. Sensitive Data Can Leak Indirectly

A `lesson_opened` event holding lesson title "Personal Mental Health Support" reveals private interests. A URL search query reveals topics the learner meant to keep private.

### 25.2. Test Representatives and Access Boundaries

Parents or teachers may hold scoped viewing rights in context, not automatic entitlement to every event about a child. Observe **who receives info, under which account type**, not only what the app collects.

### 25.3. Minimize Even Fairness-Testing Data

When testing disparate impacts across groups, never build a new store holding everyone's sensitive attributes just to measure. Select proportionate **methods, legal conditions, permissions, and protections**.

## 26. Testing Identity, Sessions, and Multi-Tenancy

An event may carry valid fields yet attach to **the wrong account or tenant**, building a misattributed profile or leaking across boundaries.

### 26.1. Scenarios to Test

1. A logs in, opens lesson, logs out; B logs in on same device.
2. A generates offline events, then B logs in before reconnecting.
3. User changes email/ID—do data links stay accurate?
4. Two users share identical names.
5. School X admin vs. School Y admin.
6. Child's representative with restricted permissions.
7. Account closed or consent state changed.
8. Processor returns data keyed by unstable identifiers.

### 26.2. Illustrative Invariants

~~~text
For every collected_event:
    event.subject_reference == verified_source_subject_when_required
    event.tenant_scope == authorized_tenant
    event.purpose == approved_purpose
    event.fields subset_of approved_fields
    event.recipient in approved_recipients
    event.collection_state == allowed_under_current_rules
~~~

**Note:** Not every aggregate metric needs a subject ID; identity invariants apply only when purpose requires linking. Never invent a user ID just to test an event that should remain aggregated.

### 26.3. Backend Must Re-Verify

Client-sent `user_id`s can be tampered with. When APIs link data to accounts, backends must pull identity from **authenticated context**, checking permissions and tenant—never trusting client-supplied ID strings alone.

## 27. Testing Recipients, Processing Countries, and Copies

A contract may say "sent only to analytics provider A," while the SDK calls **subprocessors, crash tools, or regional endpoints**.

### 27.1. Actual Destination Map

Document:

| Attribute | Example Entry |
| --- | --- |
| Domain/endpoint | Observed target |
| Entity/role | First-party, processor, other controller, subprocessor |
| Purpose | Feature served |
| Fields/metadata | Payload and notable metadata |
| Trigger | Page load, submit, error, background |
| Consent/condition | Permitted state |
| Region/transfer | Storage/access location and transfer conditions |
| Retention | Policy and verification capability |
| Evidence | Network request, server egress, vendor confirmation |

### 27.2. Never Infer Storage Location from URL Alone

A domain may front CDNs routing across regions. Network tests reveal **technical destinations**, yet proving storage sites, remote access, and international transfers also requires architecture/contracts and vendor evidence.

### 27.3. Beware Shared Test Accounts When Checking Recipients

A vendor test workspace may run different settings than production. When reporting results, note **workspace, account, environment, SDK version, and scope**; never extrapolate staging results to production without reconciliation.

## 28. Event-by-Event Test Chain from First Visit to Account Closure

An end-to-end suite should walk key stages:

~~~mermaid
flowchart TD
    A[First visit, no choice] --> B[Signup/login]
    B --> C[Study and save checkpoints]
    C --> D[Accept or decline analytics]
    D --> E[Offline, background, replay]
    E --> F[Withdraw or change choice]
    F --> G[Chat/support or upload if used]
    G --> H[Logout/account switch]
    H --> I[Access/deletion request per conditions]
    I --> J[Verify copies and vendors]
~~~

Not every feature needs every step per release. Pick **risk-based scenarios** and dedicated regression suites, avoiding blind spots like never re-testing post-withdrawal or post-app update.

## 29. Sample Practical Test Matrix

| ID | State / Action | Observation Point | Expected Result |
| --- | --- | --- | --- |
| COL-01 | First page, no choice | Browser Network + storage | No optional auto-tracking outside conditions |
| COL-02 | Signup with email/nickname only | API/gateway/logs | No unrequested DOB/GPS collected |
| COL-03 | Type form then abandon | Network/local draft/replay | No out-of-scope free-text capture |
| COL-04 | Save checkpoint | Client/backend/events | Right schema, frequency, and subject |
| COL-05 | Decline optional analytics | SDK/network/vendor | No disallowed optional events |
| COL-06 | Enable one purpose | Collector | Does not trigger unrelated purposes |
| COL-07 | Withdraw consent online | Client/server/queue | Halts consent-dependent processing per law |
| COL-08 | Offline then reconnect post-withdraw | Local queue/server/vendor | No out-of-condition replay |
| COL-09 | Logout A, login B | Queue/identity mapping | No mixed identities |
| COL-10 | App backgrounded | Sensors/network | No collection past needed duration |
| COL-11 | Open page with third-party widget | Browser/third-party | No unapproved auto-transmissions |
| COL-12 | Synthetic error/crash | APM/error tracker | No raw form/secrets stored |
| COL-13 | Send request adding `health_note` | API/logs/queues | Prohibited field not captured/saved/forwarded |
| COL-14 | Two tenants X/Y | Collector/DB | No cross-tenant event attribution |
| COL-15 | Upload synthetic PDF | Upload/storage/metadata | Only designed info received/stored |
| COL-16 | Chatbot with mock data | AI request/logs/vendor | Minimal context, right subject and purpose |
| COL-17 | Upgrade SDK | Client egress/vendor | No out-of-contract fields/destinations added |
| COL-18 | Retries and dead-letter | Queue/logs/warehouse | No duplication or stale-state replay |
| COL-19 | Delete test account | DB/warehouse/vendor | Data handled per rights/retention conclusions |
| COL-20 | Restore test environment | DB/queue/rights state | Does not re-enable halted tracking or records |
| COL-21 | URL with private marker | Referrer/access logs | Sensitive queries not leaked out of scope |
| COL-22 | Latency metrics | Metrics store | No email/user ID added needlessly |
| COL-23 | Download personal data | Package/logs | No extra collection, exact recipient |
| COL-24 | Feature flag disables analytics | All routes | Zero out-of-condition capture paths remain |

This matrix is an **initial template**. Tie PASS criteria to **real data contracts and rules**—never blanket-label all events bad or all logs disallowed.

## 30. Writing Test Cases with Given–When–Then

Good tests specify environment, synthetic data, action, measurement points, and criteria.

### 30.1. Out-of-Purpose Collection Test Example

~~~gherkin
Feature: Optional analytics must follow the approved collection state

Scenario: A new learner has not given the required optional choice
  Given a fresh test account without the optional analytics condition
  And the approved contract allows no optional analytics events
  When the learner opens the home page and starts the first lesson
  Then no optional analytics event is created or sent in tested paths
  And no optional visitor identifier is persisted outside approved rules
  And core learning functions still work
~~~

### 30.2. Prohibited Payload Field Test Example

~~~gherkin
Scenario: Unapproved health-related field is not accepted
  Given the progress API contract forbids health_note
  When a synthetic request includes health_note with a fake marker
  Then the unapproved field is rejected or removed according to policy
  And it is not written to application logs, queue or vendor payload
  And the approved progress fields can still be processed
~~~

### 30.3. Offline Choice Withdrawal Example

~~~gherkin
Scenario: Optional events do not bypass withdrawal through offline replay
  Given a synthetic learner using optional analytics under prior valid state
  And the device is offline
  When the learner withdraws the applicable choice
  And the device reconnects
  Then processing follows the current legally reviewed state rules
  And prohibited optional events are not sent by retry or background jobs
  And the evidence identifies queued, discarded and delivered event counts
~~~

Using BDD does not replace identifying **which laws and conditions govern each purpose**, nor inspecting live builds.

## 31. Automating Web Request Observation

Organization-approved browser test tools can capture **metadata and field names** during scripted mock journeys.

### 31.1. Illustrative Pseudocode

~~~javascript
// Illustrative pseudocode, not a ready-to-run test script.
const observed = [];

page.on("request", (req) => {
  observed.push({
    destination: classifyDestination(req.url()),
    method: req.method(),
    fieldNames: safelyExtractFieldNames(req),
    time: testClock(),
    scenarioId: currentScenarioId()
  });
});

// Run with synthetic account and markers.
await openFreshPageWithNoOptionalChoice();
await performApprovedLearningActions();

// Compare field names and destinations; never log raw bodies.
const unexpected = compareAgainstApprovedContract(observed, contract);
assert(unexpected.length === 0);
~~~

**Warning:** `safelyExtractFieldNames` must be coded carefully to avoid inadvertently recording values, tokens, or files. The pattern illustrates logic only; test frameworks may miss certain requests or internal SDK payloads.

### 31.2. Risks of Route Interception

Intercepting and blocking vendor requests in tests can mask what the real SDK would collect and transmit unblocked. Distinguish **behavior-mocking tests** from **true destination-observation tests in authorized environments**.

### 31.3. Counting Requests Alone Is Insufficient

One request can batch **100 events**, while 10 requests may hold one each. When evaluating frequency and volume, distinguish **network calls, event counts, field counts, and payload sizes**.

## 32. Automating Field–Purpose–Destination Reconciliation

A normalized test result record:

~~~json
{
  "scenario_id": "COL-05",
  "build": "test-build-v4",
  "platform": "web",
  "state": "optional_analytics_denied",
  "observed": {
    "event": "lesson_opened",
    "destination_class": "first_party_progress_api",
    "field_names": ["lesson_id", "request_ref"]
  },
  "contract": {
    "purpose": "core_learning",
    "allowed_fields": ["lesson_id", "request_ref"]
  },
  "outcome": "PASS",
  "limitations": [
    "server_to_server_egress_requires_separate_validation"
  ]
}
~~~

This is a **synthetic result record**. Real deployments must distinguish business events from network metadata, permissions, and per-field processing conditions.

### 32.1. Reconciliation Rules

~~~text
For each observed collection record:
    assert purpose is known_and_reviewed
    assert source is approved_for_purpose
    assert fields subset_of approved_fields_for_source
    assert precision <= allowed_precision_when_defined
    assert frequency is within approved_behavior
    assert collection_state satisfies purpose_conditions
    assert destination is approved_for_purpose
    assert subject_and_tenant_bindings are correct_when_needed

If any assertion fails:
    register_policy_to_observation_gap()
    attach_minimal_evidence()
    assign_owner_and_risk_tier()
~~~

**Never turn request-inferred checks into automated legal conclusions.** A PASS rule proves only that encoded checks matched observed evidence; specialist review remains vital when contracts or purposes are flawed.

## 33. Negative Tests: What Must Be Blocked

Engineers commonly test "signup works," "video plays," "analytics dashboard updates." Privacy testing must exercise **prohibited inputs and conditions**.

### 33.1. Negative Test Categories

1. Submit unapproved fields.
2. Submit another learner's ID.
3. Submit unauthorized tenant.
4. Emit optional-purpose event before conditions met.
5. Emit event after choice withdrawal.
6. Replay old job against updated policy.
7. Initialize SDK before consent initialization.
8. Capture GPS when user hasn't picked location feature.
9. Log token on error paths.
10. Enable session replay on sensitive forms.
11. Call vendor domain outside allowlist.
12. SDK upgrade silently alters default behavior.
13. Submit others' info in uploads or group work.
14. Retain queue records past policy purge limits.
15. Switch accounts while queue keeps old subject.
16. API appends enrichment fields outside contract.

### 33.2. Classify Failures Accurately

A request blocked at the collector after **already sending raw email to a vendor proxy** must not pass just because the database stayed clean. Record **where blocking succeeded and where data was already received**.

## 34. Establishing CI/CD Gates for Data Collection

~~~mermaid
flowchart TD
    A[Code/SDK/schema/feature change] --> B[Detect data changes]
    B --> C[Data Need/Purpose review when needed]
    C --> D[Contract version]
    D --> E[Unit + integration + network tests]
    E --> F{All mandatory conditions PASS?}
    F -->|No| G[Block release, open gap and owner]
    F -->|Yes| H[Approve by risk]
    H --> I[Deploy exact artifact/policy version]
    I --> J[Runtime collection monitoring]
    J --> K[Reassess on drift or incident]
~~~

### 34.1. Changes That Should Auto-Trigger Review

- Adding or changing event fields.
- Installing/updating SDKs.
- Adding analytics destinations or subprocessors.
- Changing consent managers or choice defaults.
- Adding free-text fields, uploads, or session replay.
- Changing sensor frequency, log payloads, trace attributes.
- Adding AI features or training data sources.
- Changing tenant scope, ID linking, or profiling.
- Changing storage/queue/cache retention.
- Expanding user base to children or sensitive groups.

### 34.2. Do Not Lint Field Names Alone

A field named `custom_property` can hold email or health info. CI should enforce contracts, data classifications, and structured payload tests; human review remains essential for free text and inferences.

### 34.3. Tie Releases to Evidence

Tests passing on staging **v3.4** do not validate production **v3.5** with a different SDK. Evidence must state **build hash/version, policy version, config, test dataset, and timestamp**, with re-test conditions against production configs.

## 35. Runtime Monitoring: Catching Out-of-Contract Collection

Systems passing release tests can still collect out-of-scope data when:

- SDK updates configuration remotely.
- Vendor turns on a new default field.
- Feature flags toggle in production.
- A team adds an event bypassing the schema registry.
- Server middleware changes logging behavior.
- Jobs retry or dead-letter queues replay.
- A marketing campaign pulls IDs from another system.
- An AI model ingests extra chat history.
- A/B testing creates new identifying cohorts.

### 35.1. Monitor via Metadata Where Possible

| Metric | What It Reflects |
| --- | --- |
| % of events with out-of-contract fields | Data creep |
| Count of unapproved destinations | Out-of-scope sharing risk |
| Count of purpose-gate denials | Enforcement and configuration health |
| Event frequency per task | Over-collection |
| % of events carrying personal IDs | Linkage level |
| Active sensor/background duration | Collection outside purpose window |
| % of logs matching forbidden keys | Excess-logging risk |
| Count of expired queued records | Excess copies |
| % of deletion cases with adapter failures | Difficulty governing collected data |
| Count of SDK/config drift incidents | Reality diverging from design |

### 35.2. Avoid Creating an Excessive New Surveillance System

Detecting **forbidden field names** rarely requires storing full request values. Use schema validation, per-control counts, safe sampling where appropriate, and authorized event inspection only when truly needed.

### 35.3. Account for False Negatives

A monitor sitting solely at your first-party API misses direct-to-vendor SDK calls. Document your monitor's **coverage map** and supplement with tests along continuously unobserved paths.

## 36. Test Evidence: Reliable Without Retaining Excess PII

An **evidence package** should include:

- Test plan ID, purpose, and control reference.
- Matching contract/notice/config versions.
- Build, OS/browser, feature flags, and environment.
- **Synthetic** personas/accounts used.
- Scenarios, choice states, dates, and conditions.
- Observation points (client, network, server, vendor...).
- Field/destination lists, counts, and threshold results.
- PASS/FAIL, discrepancies, and conclusion limits.
- Sanitized captures or safe hashes/references where needed.
- Executor, reviewer, remediation owner, and retest date.

### 36.1. Short Report Template

~~~yaml
test_run: privacy-collection-regression-example
feature: optional_learning_analytics
build: test-v5
contract: optional_analytics_contract_v2
environment: isolated_staging
persona: synthetic_learner_a
scenario: consent_withdrawal_offline_reconnect
observation_points:
  - mobile_sdk_test_egress
  - first_party_collector
  - vendor_test_workspace
expected:
  optional_events_after_withdrawal: none_under_defined_policy
observed:
  optional_events_after_withdrawal: 2
finding:
  result: FAIL
  category: stale_offline_queue
  severity: pending_harm_assessment
  evidence: sanitized_capture_reference
owner: mobile_engineering
remediation:
  action: revalidate_purpose_state_before_replay
  retest: required
limitations:
  - production_vendor_config_not_yet_verified
~~~

Values are **not real events**. In real work, ensure tokens and personal details never enter report files directly.

### 36.2. Do Not Keep Raw HARs Forever

Apply purpose-bound retention, tight permissions, isolated storage, and deletion workflows. If incident preservation duties apply, manage strictly within that scope—never hoard sensitive captures indefinitely.

## 37. Distinguishing Real Bugs from Incomplete Observations

Seeing a third-party request is not automatically a violation. Seeing zero requests is not automatically safe.

### 37.1. Common False Positives

- Legitimate font or CDN asset requests, not analytics.
- Core events still running after user declines marketing—valid if backed by independent basis and purpose.
- Test harness injected fake requests production never emits.
- Payload contains mock marker injected by the test runner rather than the app.
- A domain is a contracted first-party proxy with proper role, not an unauthorized target.

### 37.2. Common False Negatives

- Observer opened Network after SDK already fired init events.
- Filter set to Fetch/XHR missed Beacons/WebSockets/pixels.
- Requests batched and flushed after tester stopped capturing.
- Server-to-server jobs invisible in the browser.
- SDK fired in the background or after reconnect.
- Vendor test workspace differs from production config.
- Raw payloads logged before collector filters stripped fields.
- Data resides in queues or crash dumps, absent from primary DB.

### 37.3. Writing Cautious Conclusions

"PASS across 18 tested web/mobile scenarios under contract v2; two server-to-server flows and subprocessor retention require separate checks" beats "Zero data collection risk."

## 38. When Testing Finds Out-of-Scope Collection: How to Respond?

Findings must not end as spreadsheet rows. Assess **individual impact** and prevent recurrence.

### 38.1. Remediation Workflow

~~~mermaid
flowchart TD
    A[Detect out-of-contract field/event/destination] --> B[Contain: block flow where appropriate]
    B --> C[Preserve minimal safe evidence]
    C --> D[Identify data, subjects, timeframe, recipients]
    D --> E[Privacy/security/legal assess purpose & impact]
    E --> F[Fix at source, queue, logs, vendors]
    F --> G[Evaluate collected data & related duties]
    G --> H[Multi-layer regression tests]
    H --> I[Close gap with evidence & update policy/notice if needed]
~~~

### 38.2. Contain Early Without Destroying Evidence

When an SDK leaks sensitive out-of-scope data, **disable or throttle the flow immediately** per incident playbooks, while preserving necessary evidence securely for investigation. Never indiscriminately wipe records under retention/incident duties without assessment.

### 38.3. Check Data Already Sent to Recipients

Code rollbacks stop **new capture**, not already-sent copies. Inspect vendors/processors, logs, queues, backups, and related parties; request restriction/deletion per legal and contractual conditions.

### 38.4. Notification Obligations

Out-of-scope collection/sharing can trigger varied statutory duties; if it constitutes a personal data breach, evaluate notification duties under applicable law. Never assume **every failed collection test is a personal data breach**, nor dismiss risk solely because no cyberattack occurred.

## 39. Data Subject Rights and Collected Data Lifecycles

Actual-collection testing supports:

- Transparency: accurate disclosures of data types and recipients.
- Access: locating data across actual receiving sources.
- Rectification: catching derived data or mis-attributed records.
- Erasure/restriction: knowing exact execution points and valid exceptions.
- Withdrawal/objection: verifying **corresponding flows stop**.
- Data portability where applicable: identifying actual relevant data.
- Data security: keeping excess data out of logs, exports, and caches.

### 39.1. Collecting Less Reduces Rights Burden

Skipping full clickstreams or multi-vendor broadcasts leaves fewer systems to coordinate for access/erasure. Yet **do not under-collect needed identifiers** to the point records become unfindable or rights unenforceable; balance with purpose and real obligations.

### 39.2. Retention Does Not Justify Unneeded Collection

An event deleted after one day can still be **excess collection** if lacking purpose/basis/conditions. Conversely, needed functional events may warrant dedicated retention. Tests evaluate both **source capture** and **post-collection lifecycle** as linked layers.

### 39.3. Trace Inferred Data

Models compute scores/labels from collected events. Outputs may belong in inventories and rights workflows under law; testing does not end at raw events.

## 40. Responsibility and Separation of Duties (SoD) in Data Testing

| Role | Suggested Responsibility |
| --- | --- |
| **Product owner** | Specify purpose, outputs, and needed data levels |
| **Data owner** | Approve fields, sources, recipients, and retention within authority |
| **Privacy/legal/DPO as fit** | Assess obligations, conditions, transparency, and risks |
| **Frontend/mobile engineer** | Control SDKs, UI, sensors, client buffers |
| **Backend/data engineer** | Ingress schemas, enrichment, queues, warehouses, jobs |
| **Security/IAM** | Permissions, tenancy, audits, protective engineering |
| **QA/test engineer** | Design tests, gather safe evidence, regressions |
| **Vendor/processor owner** | Verify configs, contracts, and recipient data |
| **Compliance/audit** | Independent control-effectiveness verification per charter |
| **Incident owner** | Coordinate remediation for significant drift |

### 40.1. Developers Cannot Sign Off "All Privacy Passed" From One Module Test

An engineer can prove an API rejects prohibited fields, yet **SDKs, warehouses, vendors, or notices** require their respective owners to verify. High-risk flows warrant independent review per policy.

### 40.2. Do Not Bottleneck Minor Tests Behind Heavy Manual Gates

Schema regression tests can automate on every PR. Human reviewers focus on **need/purpose assessments, risk changes, exceptions, and release decisions**.

## 41. PIA/DPIA: When Do Test Results Feed Risk Assessments?

Actual collection differing from design can invalidate assumptions in a **Privacy Impact Assessment (PIA)** or statutory **Data Protection Impact Assessment (DPIA)**.

### 41.1. Escalation Signals

- Unreviewed sensitive data collected/shared.
- Children or vulnerable groups involved.
- Continuous, broad, or cross-device behavioral tracking.
- Out-of-purpose precise location capture.
- Cross-source data stitching or inferred labeling.
- Vendors receiving data beyond approved scope.
- Data sitting in queues/logs significantly longer than planned.
- Data feeding AI/decisions with significant impact.
- Activity already occurred at large scale.
- Inability to locate/delete data across certain copies.

### 41.2. Writing Harm Scenarios

**Insufficient:** "SDK collected wrong email field."

**Better:** "Analytics SDK sent emails and sensitive lesson titles to a vendor outside assessed purposes. The recipient can link study activity to personal accounts, risking exposure of private interests/circumstances and secondary reuse."

Assess risks by **affected individuals, data categories, recipients, access/reuse potential, duration, revocability, and consequences**.

### 41.3. Passing Tests Does Not Eliminate DPIA Need

A system collecting exactly per design can still require an impact assessment if the design itself involves **large-scale tracking or sensitive inference**. Technical testing informs DPIAs—it never replaces necessity and proportionality reviews.

## 42. Case Study: LearnCloud Discovers Over-Collection Beyond Disclosures

### 42.1. Hypothetical Context

**LearnCloud** runs web and mobile apps for three schools. Core features: login, video progress, study support, optional newsletters, lesson suggestions, and effectiveness metrics.

Current notices state:

- Account: email and display name.
- Progress: lessons and checkpoints.
- Optional analytics: lesson completions at minimal detail.
- Support: learner-submitted content.
- No GPS required to study.
- Private support data never shared for marketing.

QA tests three states: analytics unchosen, granted, and withdrawn.

### 42.2. Hypothetical Findings

| ID | Finding | Why Notable |
| --- | --- | --- |
| F-01 | SDK fires pageviews on initial load before choice | Potentially outside permitted state for optional purpose |
| F-02 | `lesson_completed` includes email and full URL | Exceeds contract; URLs can be sensitive |
| F-03 | Mobile records exact GPS just opening course page | Location unneeded for this action |
| F-04 | Selected "withdraw" yet 12 offline events flushed | Retry failed to re-check state |
| F-05 | A logged out, B logged in; A's final event carried B's user ID | Wrong profile, discrimination and leak risks |
| F-06 | Backend logs full support form request body | Copies private text outside primary store |
| F-07 | Crash SDK auto-uploads some form fields | Easily missed automatic capture path |
| F-08 | Warehouse keeps raw events with no retention schedule | Inflates data lifecycle and rights burden |
| F-09 | Vendor receives visitor ID linking across sessions | Profiling risk beyond expectations |
| F-10 | DSAR API exports account/progress, omits analytics | Incomplete inventory hinders rights execution |

### 42.3. Investigation Chain

~~~mermaid
flowchart TD
    A[Contracts & notices] --> B[Test web/mobile with synthetic accounts]
    B --> C[Capture network + local storage]
    C --> D[Verify backend collector/queues/logs]
    D --> E[Check vendor test workspace & warehouse]
    E --> F[Compare purpose/fields/states/recipients]
    F --> G[Risk triage & owners]
    G --> H[Fix at source + remediate collected data]
    H --> I[E2E retest + monitoring]
~~~

### 42.4. Remediation Plan

**F-01:** Fix SDK init ordering; enable conditional features only when states qualify. Test fresh loads, refreshes, app launches.

**F-02:** Drop email and full URLs from contract; inspect event producers/collectors, logs, and vendors.

**F-03:** Disable sensors outside center-finder; allow manual region input or request location only per valid rules.

**F-04:** Define pre/post-withdrawal event rules per law; verify states in queues/replays and stop out-of-condition sends.

**F-05:** Enforce strict subject and session binding; purge/isolate stale events, test account switches and tenants.

**F-06:** Fix log contracts; drop raw support bodies, add permissions and retention, assess existing records.

**F-07:** Configure crash reporting to exclude form inputs; test error paths and states.

**F-08:** Build retention register; enforce TTL/purges across warehouse, queues, exports, and backups.

**F-09:** Evaluate purpose, linkability, vendor role, ID limits, and transparency.

**F-10:** Update inventory and DSAR adapters against real sources; test permissions, exceptions, and safe responses.

### 42.5. Re-Release Conditions

- Prohibited fields/flows vanish across multi-layer tests per approved contract.
- Zero out-of-condition SDK paths across key states.
- Offline replay and account switching pass tests.
- Backend, warehouse, and vendors verified within scope.
- Out-of-scope collected copies remediated/assessed.
- Related legal/transparency/PIA/DPIA decisions updated.
- Owners, evidence, monitoring, and re-review triggers active.

Never just tweak a line in the privacy notice and mark findings "resolved."

## 43. Sub-Case: Browser Shows No Requests, Yet Server Still Collects

A QA team concludes recommendations send nothing externally because **the Network tab shows only internal API calls**. Yet the backend forwards full chat history to an AI vendor to generate suggestions.

### 43.1. What Was Missed?

- Server-to-server egress.
- Backend/warehouse data enrichment.
- Vendor recipients and purposes.
- Log/prompt retention.
- Generated and stored inferred data.

### 43.2. Fixing the Test Plan

Add **backend connector tests, egress metadata, synthetic payload inspection, vendor test workspaces, model/prompt logs, and data-flow verification**. Never claim "nothing goes external" from a single observation layer.

## 44. Sub-Case: "No PII" Because Email Was Hashed

An SDK sends events with `hashed_email` and `device_id`, joining activity across apps.

### 44.1. Common Mistake

A report reads "no plaintext email, so event is anonymous." This ignores **hash matching, device ID linking, and auxiliary data held by the recipient**.

### 44.2. Better Questions

- Does this purpose need person-level linking?
- Is the hash deterministic, matchable across datasets?
- What auxiliary data does the recipient hold?
- Can aggregates or short-lived scoped IDs replace it?
- Are valid conditions/bases and recipient limits present?
- How long is data retained and reused?

The output may be **pseudonymized personal data**, not effectively anonymized data. Tests must classify by substance.

## 45. Actual Data Collection Testing Checklist

### A. Scope Preparation

- [ ] Purposes and data contracts assessed/approved.
- [ ] Lists of allowed and prohibited fields exist.
- [ ] Precision, frequency, duration, and subjects specified.
- [ ] Mapped web, mobile, APIs, SDKs, logs, queues, warehouses, and vendors.
- [ ] Consent/choice states and legal conditions documented.
- [ ] Safe synthetic accounts, data, and test endpoints prepared.
- [ ] Owners and approved system observation permissions assigned.

### B. Actual Collection

- [ ] Tested first load prior to any user interaction.
- [ ] Tested forms pre-Submit, autosave, and error paths.
- [ ] Inspected query params, headers, bodies, cookies, and referrers.
- [ ] Inspected pixels/beacons/WebSockets/iframes and direct-to-vendor SDKs.
- [ ] Inspected local storage, IndexedDB, service workers/queues.
- [ ] Inspected mobile background/offline/relaunch behaviors.
- [ ] Inspected backend ingress and server-to-server egress.
- [ ] Inspected enrichment, logs, metrics, traces, and crash reports.
- [ ] Checked data warehouses, exports, backups, and processors within scope.
- [ ] Inspected derived data and AI prompts/outputs if present.

### C. State and Negative Testing

- [ ] Tested unknown/denied/granted/partial/withdrawn/re-granted where applicable.
- [ ] Tested online/offline transitions.
- [ ] Tested logout/account switches and multi-tenancy.
- [ ] Tested out-of-schema fields.
- [ ] Tested error sessions, app crashes, and job retries.
- [ ] Tested device/SDK updates, feature flags, and new contexts.
- [ ] Compared event counts/frequencies against functional need.
- [ ] Tested sensitive data and third-party data per risk.

### D. Reconciliation and Evidence

- [ ] PASS/FAIL tied to contract versions and environments.
- [ ] Evidence states observation points and limitations.
- [ ] No tokens, session cookies, or raw PII inside evidence files.
- [ ] Discrepancies have owners, impact tiers, and remediation plans.
- [ ] Checked data already sent to vendors and copies upon incidents.
- [ ] Retested client–server–vendor across affected flows.
- [ ] Updated data inventories and notices when required by law.
- [ ] CI regressions, runtime monitoring, and change triggers established.
- [ ] Retention enforced on test evidence and synthetic data.
- [ ] Screened for PIA/DPIA or incident procedures when risk escalates.

## 46. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "Form lacks that field so system doesn't collect it." | SDKs, headers, telemetry, logs, and backends can generate/receive it. |
| "Not in Network tab means not sent." | Server-to-server, background, queues, and other paths evade browser views. |
| "Updating the privacy notice is enough." | Actual behavior needs valid purposes, conditions, and controls. |
| "Third parties get only fields I explicitly pass." | IPs, user agents, and SDK auto-enrichment matter too. |
| "No plaintext email means anonymous." | Hashes/device IDs can still link and re-identify. |
| "One request equals one event." | Requests can batch multiple events. |
| "Offline means no collection." | Apps can log locally and replay later. |
| "Toggling SDK off in UI stops all data." | Queues, background jobs, or session replay may persist. |
| "Collector dropped it so never collected." | Data may have passed through clients, gateways, or proxies and got logged. |
| "Staging tests pass so production passes." | Feature flags, SDKs, vendors, and infra configs can differ. |
| "Synthetic data means evidence needs no protection." | Captures can still hold live environment tokens/metadata. |
| "DLP regex guarantees zero PII." | DLP misses inferences, free text, and indirect IDs. |
| "Fewer fields equals full minimization." | Frequency, precision, duration, linkage, and recipients matter too. |
| "Deleted cookies mean consent withdrawn." | Verify actual processing, SDKs, and queues per purpose. |
| "Every cookie pre-consent is unlawful." | Depends on purpose, conditions, and applicable law. |
| "Every external request is a violation." | Classify purpose, recipient, data, and conditions. |
| "Data warehouses aren't part of collection testing." | They receive, combine, and retain data from collection flows. |
| "Happy-path tests suffice." | Many failures happen in retries, logouts, exceptions, and withdrawals. |
| "Tests pass so no DPIA needed." | Necessity, impact, and DPIA mandates require independent evaluation. |
| "Rollback fixes mis-sent data." | Copies and vendors may still hold already-transferred data. |
| "Testing User A alone is enough." | Account switches or offline queues can mix IDs/tenants. |
| "Deleting after one day justifies any collection." | Necessity and processing conditions must hold right at collection. |

## 47. Self-Check Questions

**Q1.** A page has no birth-date form field, yet an analytics SDK reads birth date from a data layer. Is data still collected?

**Hint:** Potentially yes. Inspect payloads, data layers, where the SDK reads values, and recipients; forms are not the sole collection point.

**Q2.** Why capture network traffic before a page finishes loading?

**Hint:** Many SDKs create visitor IDs, pageviews, or cookies during initialization.

**Q3.** Can you conclude zero server-to-server flows exist if the browser shows no vendor requests?

**Hint:** No. Check backend egress, connectors, queues, and vendor ingress.

**Q4.** When a user declines analytics, why might the system still send security logs?

**Hint:** Security logs can belong to separate purposes/bases and boundaries; test per purpose rather than lumping everything into optional tracking.

**Q5.** If GPS captures every second and uploads every ten minutes, is collection frequency once per ten minutes?

**Hint:** No. Transmission frequency differs from collection frequency.

**Q6.** Is a `hashed_email` field always anonymous data?

**Hint:** No. Evaluate matchability/linkability and auxiliary data.

**Q7.** A gateway strips a sensitive field from a request yet logs the raw full request. Can the test PASS?

**Hint:** Should not fully PASS; an excess copy was collected and logged.

**Q8.** Why test consent withdrawal while offline?

**Hint:** Queued events can replay on reconnect, violating future processing conditions.

**Q9.** Why is checking event names alone insufficient?

**Hint:** Properties, headers, queries, metadata, frequency, recipients, and derived data matter too.

**Q10.** An event collects exact fields at the right time yet assigns the wrong tenant. Was data collected properly?

**Hint:** No. Subject/tenant binding is part of processing boundaries; risks false profiles and leaks.

**Q11.** DLP scans find zero emails. Can you declare "zero personal data"?

**Hint:** No. Indirect IDs, devices, behaviors, and inferences can be personal data; scans have blind spots.

**Q12.** Why must evidence record build and contract versions?

**Hint:** Passing on one config does not prove other releases or SDK versions behave identically.

**Q13.** A test capture used fake markers, yet the HAR contains real session cookies. Can it go to a broad team chat?

**Hint:** No. Protect, sanitize, and review evidence prior to sharing.

**Q14.** When a vendor is found receiving out-of-contract data, is rolling back the app enough?

**Hint:** No. Inspect already-sent data, copies, recipient duties, and remediation/notification rules.

**Q15.** Saving checkpoints needs accurate timestamps. Should we delete all timestamps for minimization?

**Hint:** Never minimize blindly. Keep minimal data needed for valid sync/recovery, with justified precision and retention.

## 48. Practical Exercise: Auditing EduTrace's Collection Flows

**Hypothetical Context:** **EduTrace** is a learning platform on web, iOS, and Android. Learners create accounts, watch videos, take quizzes, chat with support, request certificates, and use AI suggestions. Optional statistics integrate a partner SDK. Systems include an API gateway, queues, warehouse, error tracking, email provider, and backups.

Technical docs state:

- Accounts collect only email and nickname.
- Progress stores only lessons, checkpoints, and needed timestamps.
- Optional analytics emit zero events when conditions are unmet.
- No GPS used for basic learning.
- Support chats do not auto-feed marketing.
- AI vendor receives only minimal needed context.
- Passwords, tokens, and full private text are never logged.
- Data obeys statutory retention and access/erasure rights.

Preliminary checks raise suspicions:

- Web sets a visitor ID on first page load.
- Mobile SDK sends session events after app closes.
- Queues replay events created prior to choice withdrawal.
- An API accepts full user objects and strips fields in the service.
- Gateway logs queries containing emails.
- AI vendor receives entire chat histories.
- Progress events emit every second instead of at checkpoints.
- An analytics report joins device IDs with regional locations.
- Learner A logs out while offline events flush when B logs in.
- Warehouse lacks full access controls and retention schedules.

### Tasks

1. **Build an inventory:** List sources, fields, subjects, purposes, recipients, logs, queues, storage, and copies.
2. **Write approved contracts:** Pick two flows (e.g., saving progress and optional analytics); specify fields, triggers, precision, frequency, destinations, and states.
3. **Draw data flows:** Show both direct-to-vendor and server-to-server paths.
4. **Create a test matrix:** At least 15 scenarios covering first load, unsubmitted forms, denied/granted/withdrawn, offline, app background, crash, and logout/login.
5. **Prepare test fixtures:** Synthetic accounts, tenants, and markers—zero real user data.
6. **Pick observation points:** Browser Network, storage, mobile test instrumentation, gateway, queues, warehouse, vendor test workspace.
7. **Audit headers and URLs:** Catch out-of-scope queries/referrers/tokens sent or logged.
8. **Measure frequency:** Count progress events in a mock session vs. product-vetted targets.
9. **Test identity:** Prove A's events never log under B's account or cross tenants.
10. **Test consent:** Describe expected behavior per state and queue handling.
11. **Test AI:** Compare minimal needed context against actual prompts, including metadata/logs/vendor.
12. **Write negative tests:** Prohibited fields, swapped IDs, swapped destinations, missing states, or late events.
13. **Reconcile approved–expected–observed:** Build a gap table with IDs, impacts, and owners.
14. **Assess risks:** Describe at least five learner harms—not just byte counts.
15. **Propose fixes:** Block at source, fix SDKs, queue gates, log contracts, vendor payloads, retention.
16. **Design CI/CD:** Which changes trigger contract checks and privacy reviews.
17. **Design monitoring:** At least eight metrics tied to control IDs without creating excess tracking.
18. **Evidence:** Draft a PASS/FAIL report stating build, environment, state, observation points, and limits.
19. **Governance:** Assign duties across product, privacy/legal, engineering, QA, security, and vendor owner.
20. **Go/no-go:** Identify scenarios blocking release even when all functional tests PASS.

### Success Criteria

Submissions must prove **what data is actually collected, from which source, when, sent where, and under what conditions**, backed by safe test evidence. Conclusions **must never rest solely on UI, privacy notices, SDK configs, or the Network tab**. Discrepancies must drive root-cause fixes, remediation of existing copies, and retesting. Sound designs prioritize **not collecting unnecessary data upfront** rather than filtering or deleting afterward.

## 49. Key Takeaways

**Testing actual data collected** turns Privacy by Design and privacy policies into observable evidence. Compare **what is permitted, what is designed, and what happened**, from forms and SDKs to networks, backends, logs, queues, warehouses, AI, and vendors. Inspect **content, identifiers, precision, frequency, duration, choice states, recipients, and copies**.

Every credible test clearly states **observation scope, PASS/FAIL, conclusion limits, build, contract, safe evidence, and accountable owner**. When excess data appears, block at source, assess harm and transferred copies, fix every path, and retest. **What matters is not claiming the system collects only needed data, but proving it actually behaves that way across verified scenarios.**

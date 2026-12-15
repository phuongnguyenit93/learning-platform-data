# Data minimization in event tracking

## 1. Learning objectives and context

After this lesson, learners can:

- Explain **data minimization** in designing tracking events and why analytics can create privacy risks even without directly collecting names or emails.
- Clearly define **purpose, measurement questions, and minimal data fields** before adding an event or property.
- Design event taxonomies, schemas, and validation mechanisms to curb personal data leakage from SDKs, URLs, forms, browser storage, and intermediaries.
- Distinguish aggregate data, pseudonymous data, anonymous data, and additional safeguards such as sampling, truncation, and retention limits.
- Connect tracking to transparent notice, user choices/rights, third-party sharing controls, data lifecycle, and Privacy by Design.
- Test, monitor, and handle incidents of accidentally transmitting personal data in analytics flows.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, privacy is protected throughout the personal data lifecycle: purpose specification, collection minimization, transparent notice, managing sharing, retention, deletion, and exercising data subject rights. The **Cookies, tracking, and analytics** chapter applies those principles directly to the events websites, mobile apps, and backends emit to measure activity.

For example, a product team wants to know whether users complete the signup process. They usually only need counts of start and completion events by UI variant. Recording email, full name, phone number, form contents, or URLs containing verification tokens increases risk without helping answer that question.

> **Principle:** Never send a field into a tracking system merely because the SDK can read it. Every event, property, identifier, recipient, and retention period must have a reason tied to a permitted purpose.

## 2. What is event tracking and where does data appear?

**Event tracking** records meaningful actions or states for measurement, typically consisting of:

- **Event name:** name of the event, e.g., `page_viewed`, `signup_completed`, `filter_applied`.
- **Properties:** contextual attributes, e.g., `page_type`, `ui_variant`, `result_count_bucket`.
- **Identifiers:** user, device, session, or correlation identifiers.
- **Automatic metadata:** timestamp, device, network address, referrer, campaign, user agent, or parameters added automatically by an SDK.
- **Destinations:** analytics platforms, ad measurement, data warehouses, A/B testing tools, and monitoring systems.

An event can pass through multiple points:

~~~mermaid
flowchart LR
    A["Web / Mobile / Backend"] --> B["SDK / Tracking endpoint"]
    B --> C["Schema and policy validator"]
    C --> D["Queue / Event store"]
    D --> E["Aggregate reports"]
    D --> F["Approved analytics partner"]
    G["Purpose, rights, retention rules"] --> C
    H["Sensitive data and quality monitoring"] --> C
~~~

Risks can arise at **each point**: the browser appends URLs containing emails; the server adds tokens to payloads; queues hold data too long; internal users have query access to raw events; or partners receive more attributes than agreed.

### 2.1. Tracking data can still be personal data

A set of events consisting solely of timestamps, paths, devices, and random IDs can still allow identifying or singling out a person when combined with other sources. Therefore:

| Data in tracking | Potential risk |
| --- | --- |
| Email, phone, full name, direct customer ID | Typically directly identifies or links to an individual. |
| Stable user ID, advertising ID, device ID, cookie ID | Can track an individual across many actions and sessions. |
| IP, precise location, full user agent, device fingerprint | Can support linkage, geolocation, or identity inference. |
| URL, referrer, page title, search query | May contain medical conditions, private behavior, names, access codes, or identifiers. |
| Form contents, chat, app errors, or product data | May inadvertently contain personal info and business secrets. |
| Aggregate statistics with overly small groups | May reveal personal info when joined with external data. |

**Pseudonymization** reduces direct identifiability but does not automatically turn data into anonymous data. Simply hashing an email without a secret can still be reversed against common email lists.

## 3. Start from measurement questions, not attribute lists

Every new event needs a brief justification of its value:

1. **Question:** what do we need to learn? E.g., "Did the address-entry completion rate change after the UI update?"
2. **Decision:** what concrete decision will the data inform? E.g., keep or roll back the change.
3. **Metric:** do we need event counts, session counts, unique users, or conversion rates?
4. **Granularity:** do we need breakdowns by device or UI variant, or just totals? Is identifying users genuinely necessary?
5. **Purpose and processing conditions:** is the analytics purpose described in the notice, with appropriate choice/rights mechanisms?
6. **Lifecycle:** who receives the event, how long is it kept, does it go to third parties, or join with other systems?
7. **Lower-data alternative:** can aggregate metrics, server-side calculation, or time-bucketed counting suffice?

Example specification:

| Product question | Data usually sufficient | Data usually unnecessary |
| --- | --- | --- |
| How many opens of the signup page? | `event=signup_viewed`, date, `page_variant` | Email, raw IP, persistent `user_id`. |
| Which step causes drop-off? | `event=signup_step_completed`, `step_code`, `variant` | Values the user filled in at that step. |
| Does search filter speed affect behavior? | `filter_used`, `latency_bucket`, `result_count_bucket` | Raw search text, detailed result list. |
| Checkout flow effectiveness? | `checkout_step`, `outcome_code`, aggregated by channel | Card number, billing address, full transaction ID. |
| Stability by release? | `app_version`, `error_category`, `platform` | Stack trace containing sensitive payloads or tokens. |

**Rule of thumb:** if nobody can explain which decision depends on a property, remove that property from the schema until a valid reason exists.

## 4. Designing minimal event taxonomies and schemas

### 4.1. Naming events meaningfully and consistently

Event names should describe specific business actions without embedding user values in the name.

| Do use | Do not use | Why |
| --- | --- | --- |
| `signup_started` | `signup_started_email_alice@example.com` | Keeps email/PII out of event names. |
| `signup_step_completed` + `step_code` | `form_submit` + full `form_data` | Keeps only the step and outcome needed. |
| `search_performed` + `result_count_bucket` | `search_performed` + `query_text` | Avoids logging sensitive search text. |
| `checkout_failed` + `failure_category` | `checkout_failed` + `full_error_message` | Raw errors may contain tokens, IDs, URLs, and user data. |
| `page_viewed` + `route_template` | `page_viewed` + `page_url` | URLs can carry identifiers, invite codes, or tokens. |

A good schema typically has **restricted event names**, **strongly typed properties**, **allowed enum values**, and a policy rejecting arbitrary extra fields.

### 4.2. Example schema for analytics needing no identifiers

~~~json
{
  "event_name": "signup_step_completed",
  "event_version": 2,
  "occurred_at": "2026-11-30T03:30:00Z",
  "properties": {
    "step_code": "verify_contact",
    "ui_variant": "B",
    "platform": "web",
    "duration_bucket": "10_30s",
    "outcome": "success"
  }
}
~~~

The sample schema has no email, phone number, IP address, full URL, cookie ID, or form contents. That does not guarantee the entire system is anonymous: the receiving service can still see network addresses; the SDK may auto-send IDs; exact timestamps combined with rare attributes can enable linkage. Always inspect **actual payloads on the wire and stored metadata**, not only JSON examples defined by product teams.

### 4.3. Classifying properties by need

| Property type | Appropriate examples when purposeful | Notes |
| --- | --- | --- |
| **Allowlisted enum** | `step_code`, `flow_name`, `platform`, `variant` | Prefer fixed value sets over free-form strings. |
| **Bucketed counts** | `0`, `1-5`, `6-20`, `over 20` | Reduces unnecessary precision. |
| **Bucketed durations** | `under 1s`, `1-3s`, `over 3s` | Avoids overly granular behavioral data when only measuring trends. |
| **Timestamps** | Date or hour if sufficient | Do not default to millisecond timestamps for every report. |
| **Normalized path** | `/products/:category`, `/account/settings` | Strips user IDs and query parameters. |
| **Session/object ID** | Only when measurement requires and after review | Should have clear scope, lifecycle, rights, and purpose. |
| **Free-form strings** | Only in specially evaluated cases | High PII risk; requires extra validation and restriction. |

### 4.4. Reducing granularity is a measurement decision

For search result counts, instead of sending **137**, reporting **101-200** may suffice to gauge usefulness. For completion duration, buckets like **0-10s, 10-30s, over 30s** are often better than millisecond precision.

Do not round arbitrarily if doing so skews analytical goals: define measurement thresholds and required accuracy beforehand, and check the impact on statistical conclusions.

## 5. Reducing identifiers and event linkability

Tracking data can identify individuals indirectly via **behavioral sequences** even when individual events contain no name.

### 5.1. Spectrum from less data to more data

1. **Aggregate counting at source:** increment grouped counters only, storing no individual events if purpose permits.
2. **Events without user or session IDs:** suitable for total event counts and time trends.
3. **Ephemeral session ID:** used when multi-step flow measurement is needed; limit lifetime and avoid tracking across visits by default.
4. **Purpose-scoped pseudonymous ID:** evaluate repeat-usage analysis needs, privacy impacts, and related obligations.
5. **Profile-linkable identifier:** only when genuinely necessary, with legal basis, authorization, and defined retention.

Using session IDs or cookies also requires checking device storage/access rules and user choices under applicable law. **Never set cookies, `localStorage` IDs, or fingerprinting simply to "work around" consent management.**

### 5.2. Restricting cross-purpose linkage

Do not reuse one shared ID across product analytics, advertising, customer support, and CRM by default. A single ID spanning multiple systems increases behavioral profiling capability.

When linked analysis is required, define the use case, scope, retention, query rights, and risk mitigations. Consider isolating identifiers per app/tenant/purpose, protecting mapping secrets, or moving aggregate computations into tighter-controlled environments.

Do not hash emails without a secret and call them "anonymous"; anyone with a candidate email list can match the hashes.

### 5.3. IP, location, user agent, fingerprinting

- **IP:** avoid storing raw addresses in analytics stores when unnecessary. If operational systems must log IPs in security layers, govern purpose and retention separately.
- **Location:** use broad geographic regions if reports only need regions; never collect precise GPS solely to know the country.
- **User agent:** prefer `platform`/`device_category` over full strings when details are unnecessary.
- **Fingerprinting:** building identifiers from combined device traits carries high tracking risk; evaluate necessity, transparency, and legal basis separately. Minimization is not swapping cookies for fingerprints.

## 6. Common places where sensitive data leaks into tracking

### 6.1. URLs, query strings, and referrers

Examples of URLs carrying identifiers or tokens:

~~~text
/account/reset-password?token=SECRET
/search?q=ket-qua-kham-benh
/invoice/INV-2026-00912?customer_email=user@example.com
~~~

Sending full `page_url` or `referrer` to analytics can leak tokens, health inquiries, emails, invoice IDs, or campaigns containing user data.

**Solution:** convert URLs to **route templates** in app code, such as `/account/reset-password`, `/search`, `/invoice/:id`; drop query strings except an evaluated parameter allowlist. Do not assume stripping query strings alone suffices: paths or fragments can also hold IDs/secrets; browser-sent `Referer` headers can carry similar data and require proper policy.

### 6.2. Autocapture, replay, and form tracking

Some SDKs automatically capture clicks, inputs, DOM mutations, or session replays. Enabled without careful configuration, payloads can include:

- Values of inputs, textareas, passwords, card numbers, addresses, chat messages.
- Text rendered on the DOM, personalized error messages, or profile info.
- HTML attributes, CSS selectors, or element IDs containing identifiers.
- Session replay screenshots/frames containing sensitive data.
- Content updated after page load, including API-rendered data.

To count button clicks, the safer approach is usually **explicitly firing events for chosen actions**, e.g., `button_clicked` with a fixed `button_code`. If autocapture/replay is needed, review all data surfaces, enable default masking, maintain sensitive-area denylists, test on live UI, and monitor UI changes. **Hiding UI elements via CSS does not remove data from SDK payloads.**

### 6.3. Error tracking and request bodies

Exception messages, stack traces, requests/responses, or debug logs often carry tokens, account paths, and user values. For analytics events, **`error_category`**, **`service_name`**, **`release_version`**, and **`outcome`** are usually sufficient. Isolate technical error-tracking systems with separate controls if deeper detail is required.

### 6.4. Data layers and tag managers

Having many fields in a data layer for page rendering or marketing does not mean every field may go to every destination. Tag managers easily map email, order details, or user profiles to ad platforms by mistake. Review mappings per destination and audit configuration changes. Tag manager updates require payload testing and commensurate approval, as they can alter tracking behavior without an application code release.

## 7. Consent, cookies, and choice mechanisms before sending events

Data minimization **does not replace** determining a legal basis or consent requirements where applicable law demands them. Essential technical tracking and analytics/advertising may face different rules depending on purpose, technology, and jurisdiction.

Designs should satisfy these principles:

- **Classify purposes**: essential operations, usage measurement, personalization, advertising, or partner sharing.
- **Initialize SDKs with appropriate permission**: if a purpose is not yet allowed, do not trigger tracking for that purpose or read/write disallowed identifiers.
- **Withdraw or change choices**: stop future events, adjust identifiers/cookies per policy, and perform required handling for previously collected data if requested.
- **Handle undecided users**: do not assume consent when a valid choice is absent if the tracking flow requires consent.
- **Record notice/choice versions where needed**: demonstrate processing state without collecting excessive new info.
- **Prevent pre-check leaks**: block event emission on client and server/collector, check third-party tags loading pre-consent, and avoid queuing blocked events to backfill upon permission unless an appropriate basis exists.

Example decision flow:

~~~mermaid
flowchart TD
    A["Action in app"] --> B{"Which purpose does event serve?"}
    B -->|"Essential task"| C["Identify truly needed metadata"]
    B -->|"Analytics / advertising"| D{"Is purpose validly permitted?"}
    D -->|"Not yet / rejected"| E["Do not send event for this purpose"]
    D -->|"Yes"| F["Normalize and minimize"]
    C --> F
    F --> G{"Passes schema + data policy?"}
    G -->|"Yes"| H["Send to right destination with retention"]
    G -->|"No"| I["Discard, record safe technical metric"]
~~~

This is an architectural framework for enforcing policy. Legal/privacy and engineering teams must define "validly permitted" per product and actual regulations; do not treat the diagram as a universal legal conclusion.

## 8. Privacy by Design architecture for event pipelines

A tracking system with defense-in-depth controls is far more resilient than relying solely on developers remembering to scrub PII.

~~~mermaid
flowchart LR
    A["Purpose design + tracking plan"] --> B["Schema registry + allowlist"]
    C["Web / Mobile / Server"] --> D["Consent / purpose gate"]
    D --> E["Safe track wrapper"]
    B --> E
    E --> F["Collector checking schema and fields"]
    F --> G["Leak and quality monitoring"]
    G --> H["Restricted-access event store + TTL"]
    H --> I["Aggregate dashboards / large-enough cohorts"]
    H --> J["Approved destinations"]
    K["Access rights / deletion requests"] --> H
    K --> J
~~~

**Defense layers:**

1. **Tracking plan**: documents event owner, purpose, properties, and approved destinations.
2. **SDK wrapper**: supports only schema-defined event calls, rejecting arbitrary payloads.
3. **Purpose gate**: verifies usage state by purpose before creating/sending events.
4. **Collector**: authenticates source, drops unknown properties, validates types, and enforces size limits.
5. **DLP/PII detection**: detects potential leaks of emails, phone numbers, tokens, form inputs, unusual URLs; pattern detection is only a supporting layer.
6. **Data store**: least-privilege access, encryption, retention, deletion support, and query auditing.
7. **Destination routing**: forwards only events/fields necessary per each destination's contract and purpose.
8. **Change monitoring**: tracks schema violations, rejected events, new properties, and anomalous data spikes.

When the collector drops an event for policy violations, do not place the **raw rejected payload** into an unprotected dead-letter queue or diagnostic log. Log only the event name, normalized violating field name, source, error code, and counter; if samples must be retained for investigation, enforce dedicated scope, approval, protection, and TTL.

## 9. TypeScript example: permitting only defined fields

The TypeScript pseudocode below illustrates an allowlist-based tracking wrapper. The example intentionally uses non-identifying data and emits events only when analytics is permitted under applicable policy.

~~~typescript
type AnalyticsEvent =
  | {
      name: "signup_step_completed";
      properties: {
        step_code: "basic_info" | "verify_contact" | "finish";
        ui_variant: "A" | "B";
        outcome: "success" | "failure";
      };
    }
  | {
      name: "search_performed";
      properties: {
        result_count_bucket: "0" | "1_10" | "11_50" | "51_plus";
        filter_used: boolean;
      };
    };

interface PurposePolicy {
  canSendAnalytics(): boolean;
}

interface Transport {
  send(body: unknown): void;
}

function sendAnalytics(
  event: AnalyticsEvent,
  policy: PurposePolicy,
  transport: Transport
): void {
  if (!policy.canSendAnalytics()) return;

  // Runtime allowlist matters even when TypeScript types pass.
  if (event.name === "signup_step_completed") {
    const { step_code, ui_variant, outcome } = event.properties;
    if (!["basic_info", "verify_contact", "finish"].includes(step_code)) return;
    if (!["A", "B"].includes(ui_variant)) return;
    if (!["success", "failure"].includes(outcome)) return;

    transport.send({
      event_name: "signup_step_completed",
      properties: { step_code, ui_variant, outcome }
    });
    return;
  }

  if (event.name === "search_performed") {
    const { result_count_bucket, filter_used } = event.properties;
    if (!["0", "1_10", "11_50", "51_plus"].includes(result_count_bucket)) return;
    if (typeof filter_used !== "boolean") return;

    transport.send({
      event_name: "search_performed",
      properties: { result_count_bucket, filter_used }
    });
  }
}

// Never pass queryText, email, full route, or formValues.
~~~

**Key points to understand:**

- TypeScript helps specify allowed events, yet **does not** fully guard runtime data coming from JavaScript, SDKs, tag manager configs, or the network. The collector must validate schemas again.
- The send branch constructs a **fresh object with allowed fields**. Avoid spreading raw input objects (e.g., `Object.assign` or object spread), as unexpected properties can tag along.
- If the analytics library automatically attaches IP, cookie ID, device ID, or page URL, the wrapper above has not finished its job. Configure and verify actual network payloads, endpoints, and vendor-side storage.
- Source consent/purpose from a reliable state store and ensure state changes apply before the next dispatch; handle SDK initialization race conditions.
- Transport may be async, retry, or use a local queue: check policy **both when enqueuing and when sending**, and support canceling pending events when permissions change.

### 9.1. Preventing PII in routes and search data

Replace dynamic URLs with constants or code-defined route templates:

~~~typescript
type RouteCode = "home" | "product_detail" | "checkout" | "account_settings";

function routeCodeFor(pathname: string): RouteCode | null {
  if (pathname === "/") return "home";
  if (/^\/products\/[^/]+$/.test(pathname)) return "product_detail";
  if (pathname === "/checkout") return "checkout";
  if (pathname === "/account/settings") return "account_settings";
  return null;
}

// Never send raw pathname or query string.
// For search, send only result_count_bucket and filter_used.
~~~

This snippet illustrates route normalization for four page groups. Routes with sensitive info, fragments, and query parameters not mapped to safe tracking fields must never be forwarded straight to SDKs. If campaign parameters are needed, establish a **dedicated allowlist**, validate values, lengths, and purpose; never copy the full URL.

## 10. Minimizing data on the server and in analytics stores

### 10.1. Separating security logging from analytics

Servers may need IPs or account info for anti-fraud, auditing, or operations. However, that need **does not automatically permit** copying those fields into product analytics data.

One way to organize this:
- Security services store required metadata for security purposes under separate retention.
- Analytics services receive minimal payloads matching analytics schemas and purposes.
- Access permissions across both stores are separated by role; joining them requires governance and clear justification.

### 10.2. Retaining raw datasets only as long as needed

For many dashboards, after aggregating event counts by day, platform, and UI variant, raw events do not need to be retained as long as aggregates.

| Data layer | Purpose | Policy considerations |
| --- | --- | --- |
| Event at source | Send measured action | Emit no unneeded fields; respect per-purpose choices. |
| Queue / collector | Validate schema, reliable delivery | Short TTL, least privilege, avoid logging error payloads. |
| Raw event store | Quality/funnel analysis within needed window | Specific retention, tight access, prevent arbitrary joins. |
| Aggregate store | Conversion and trend reporting | Limit group granularity, small-cell suppression if needed. |
| Partner exports | Specific approved purpose | Needed fields only, limit downstream reuse, clear TTL and deletion path. |

Overly granular aggregates can still reveal an individual. For example, "a single user at one branch" or "a unique session at an exact minute" can become identifiable when cross-referenced with external data.

### 10.3. Aggregation, suppression, sampling, and differential privacy

Techniques to reduce risk depending on objectives:

- **Aggregation:** counting or computing rates by group; may avoid storing individual events if computed at source.
- **Small-group suppression:** hiding or merging groups with very few members to curb inference risks.
- **Sampling:** reduces total events collected, though remaining events can still be personal data; sampling alone does not anonymize.
- **Precision reduction:** bucketing numeric values, coarsening timestamps, using broad geographic categories.
- **Differential privacy:** can provide mathematical guarantees for statistical releases when mechanism, privacy budget, and assumptions are properly designed; not merely adding arbitrary noise and calling it anonymous.

Evaluate impacts on error margins, rare-group analysis, and re-identification risk in real operating contexts.

## 11. Third-party sharing and purpose limitation

A property valid in an internal dashboard is not necessarily appropriate to send to an external vendor. Each destination should have its own mapping table:

| Control | Question to answer |
| --- | --- |
| Purpose | What does this destination use the event for? Does it match disclosed/defined purposes? |
| Basis and choice | Are processing conditions and consent/choice requirements satisfied if applicable? |
| Field scope | Does the destination receive only the minimal approved events/properties? |
| Identifiers | Are cookie IDs, advertising IDs, IP, hashed emails, or other connection signals shared? |
| Onward use | Can the vendor share further, link, train models, or use for other purposes? |
| Location and transfer | Does data cross into another jurisdiction or sub-system requiring assessment? |
| Retention and deletion | Can deletion, transmission stop, unlinking, or retention policies be enforced? |
| Configuration changes | Who can enable tags, update mappings, add destinations, and verify outcomes? |

Clarify responsibilities across parties, access rights, privacy request handling, and incident response per contracts, laws, and actual architecture. Never enable an SDK's default "send all properties" option for every vendor.

## 12. Data lifecycle and data subject rights

### 12.1. Tracking consent/choice state and transparency

Notices should clearly explain: **measurement purpose**, processed data types, relevant identification/tracking technologies, recipients, retention periods, and how to exercise rights under applicable rules.

Systems must enforce states such as unchosen, allowed, rejected, modified, or withdrawn where those states carry policy significance. Merely showing a banner while SDKs continue sending data fails users' actual intent.

### 12.2. Deleting collected data

When a valid deletion request arrives or retention expires, you must know:

1. Where raw events reside, and whether they can be linked to the subject.
2. Whether copies exist in data warehouses, caches, queues, backups, and monitoring systems.
3. Which third-party destinations received the same dataset.
4. Whether aggregates remain personal or re-identifiable.
5. Whether legal obligations or other purposes permit/require retaining part of the data.

Deleting a browser cookie **does not** delete raw events already on servers or at vendors. Conversely, if only unlinked aggregate counters were ever collected and cannot genuinely be tied to an individual, locating/deleting per individual may be impossible; this is why purpose and rights must be designed upfront and limitations clearly explained when appropriate.

### 12.3. Designing retention right in the tracking plan

Example record in a tracking plan:

| Field | Sample decision |
| --- | --- |
| Event | `signup_step_completed` |
| Owner | Signup product team |
| Purpose | Measure step completion rates by UI variant |
| Allowed properties | `step_code`, `ui_variant`, `outcome` |
| Prohibited collection | Email, phone, full URL, form contents |
| Identifier | No user ID needed for total event measurement; if measuring session funnel, assess short-lived ID separately |
| Destination | Approved internal analytics warehouse |
| Raw retention | Per approved policy, justified by analysis cycle length |
| Aggregate retention | Per reporting needs and re-identification risk |
| Access control | Analytics team views aggregates; raw queries require approval |
| Review trigger | Changes to SDK, schema, purpose, recipients, or applicable laws/rules |

No single fixed retention duration suits every product. Base retention on purpose, applicable obligations, analytical cycles, and risk levels; once expired, process related copies as well.

## 13. Measuring analytics quality after minimization

Data minimization must be paired with checks confirming measurements still answer the intended questions. Useful test metrics:

| Metric | Verification objective |
| --- | --- |
| **Event coverage** | Essential behavioral checkpoints are still recorded when permitted. |
| **Schema violation rate** | Detects mistyped or unapproved events/properties. |
| **Unexpected property count** | Prevents new fields from silently appearing via SDKs or tag managers. |
| **Sensitive-data detection rate** | Measures leak indicators, followed by controlled investigation without storing raw payloads in reports. |
| **Consent-gating correctness** | No events emitted or disallowed IDs created when rejected/ineligible. |
| **Destination parity** | Each recipient gets only approved fields and zero surplus fields. |
| **Retention compliance** | Raw events and copies are processed after expiration per policy. |
| **Metric stability** | Funnels, conversions, and latency remain usable with well-understood error bounds. |
| **Deletion propagation** | Deletion or revocation requests propagate properly across related systems. |

Practical testing methods:

1. **Unit tests:** schema allowlists reject unapproved event names and properties, invalid enums, and oversized strings.
2. **Integration tests:** simulate undecided/rejected/accepted users and inspect network requests, cookies, `localStorage`, and batch queues.
3. **End-to-end tests:** trace payloads from browser to collector, analytics store, and destinations; especially `page_url`, referrer, and device metadata.
4. **Synthetic PII tests:** inject dummy emails, phone numbers, fake tokens, and URLs with identifiers into screens; confirm zero transmission.
5. **UI/SDK change reviews:** retest on new forms, autocapture, replay, tags, SDK updates, A/B tests, or routing changes.
6. **Safe production monitoring:** watch field statistics/violation rates and sanitized samples under restricted access; never surface detected PII on wide monitoring dashboards.

Regex-based PII scanning **is incomplete**: indirect identifiers, internal codes, free-text health info, or attribute combinations can still slip through. Therefore, schema allowlists and source-level minimization remain the primary controls.

## 14. End-to-end example: measuring product search effectiveness

A product team wants to know whether filter features increase the rate of finding relevant results.

### 14.1. Over-collecting initial design

~~~json
{
  "event_name": "search_performed",
  "user_email": "customer@example.com",
  "session_id": "sess_very_long_lived",
  "page_url": "/search?q=thuoc-dieu-tri-benh-X&campaign=abc",
  "query_text": "thuoc dieu tri benh X",
  "device_fingerprint": "fp_01a...",
  "results": [
    { "product_id": "123", "price": 100000 }
  ],
  "duration_ms": 1234
}
~~~

Risks: email directly identifies; URL and query reveal health interests; fingerprint increases tracking capability; result list and exact timestamp enable behavioral profiling; sending the payload to multiple parties widens exposure.

### 14.2. Minimal design for the product question

~~~json
{
  "event_name": "search_performed",
  "event_version": 2,
  "properties": {
    "filter_used": true,
    "result_count_bucket": "11_50",
    "duration_bucket": "1_3s",
    "platform": "web"
  }
}
~~~

If measuring post-search conversion rates, verify whether a **server-computed funnel metric** or a purpose-scoped short-lived session ID suffices; do not require email or long-lived device identifiers by default.

### 14.3. Cross-team collaboration needed

- **Product:** defines measurement questions and sufficiently accurate metrics.
- **Engineering:** builds wrappers, schema registries, gating, route normalization, and collector validation.
- **Data/Analytics:** checks metrics, aggregations, query permissions, and analytical granularity.
- **Security:** audits leak paths, monitors destinations, incident response, and event store access.
- **Privacy/Legal:** determines purpose, notice, processing conditions, subject rights, sharing, and retention under applicable rules.

Conduct a privacy impact assessment when processing carries significant risk or triggers assessment requirements under applicable regulations; using an analytics SDK does not exempt you from this obligation.

## 15. Handling an accidental personal data transmission incident

Suppose after a release, the `page_url` property was routed to an analytics destination, exposing paths containing verification tokens.

Incident response should include:

1. **Stop ongoing transmission:** disable the offending mapping/tag, deploy a route normalization fix, or block the property at the collector; check whether the SDK auto-attaches URLs.
2. **Preserve investigation details safely:** record timeframe, app version, affected events/destinations; never paste tokens or sensitive payloads into tickets/chat.
3. **Scope the impact:** determine data types, event volume, potentially affected accounts/groups, recipients, and re-linkability.
4. **Apply protective actions:** if access tokens/verification codes were exposed, evaluate invalidation/revocation, credential resets, or appropriate technical mitigations.
5. **Address distributed data:** request deletion/access restriction in internal stores and destinations, track completion, and handle copies and retention exceptions.
6. **Privacy assessment:** coordinate with responsible teams to evaluate impact, notification obligations, or remediation steps under law, contracts, and procedures.
7. **Prevent recurrence:** add tests with URLs containing dummy tokens, audit tag managers, enforce deny-by-default schemas, alert on new fields, and enforce change approvals.

**Note:** stopping tracking today does not erase events transmitted yesterday. Close the incident only after verifying both new transmission flows and existing data in affected systems.

## 16. Common mistakes

| Mistake | Impact | Prevention |
| --- | --- | --- |
| "Collect first, analyze later" | Vague purpose, excess unneeded data retained, higher risk. | Write measurement questions and schemas before coding. |
| Using default SDK autocapture | Forms, DOM, URLs, and attributes captured unexpectedly. | Disable unneeded features, allowlist, and inspect live payloads. |
| Using full URL/referrer | Leaks email, tokens, sensitive data in path/query/fragment. | Route templates, field validation, and proper `Referrer-Policy`. |
| Hashing email and calling it "anonymous" | Can still be brute-forced or joined across sources. | Assess identifiability; avoid identifiers when unneeded. |
| Scrubbing PII only in dashboards | Raw events and destinations still contain the data. | Minimize at source; check collectors, stores, and all destinations. |
| Enabling analytics before purpose checks | Data collected/sent before eligibility is confirmed. | Purpose gate before init/send; test changing states. |
| Sharing one ID across CRM and ads | Easily creates cross-purpose behavioral profiles. | Isolate purposes, restrict linkage, and vet sharing. |
| Retaining raw events forever | Increases cost, access risk, and difficulty honoring erasure. | Justified retention enforced across copies and destinations. |
| Relying on regex "PII scrubbing" alone | Misses internal IDs, sensitive traits, and combined attributes. | Schema allowlists, granularity reduction, supplemental scans, and tests. |
| Logging full rejected payloads on error | Logs and dead-letter queues become secondary leaks. | Log only error codes, field names, event types, and safe counts. |
| Assuming aggregates are always anonymous | Tiny groups easily enable inference. | Enforce group sizes, granularity limits, and external-join checks. |

## 17. Pre-release checklist for new events

- [ ] Purpose, measurement question, owner, and metric-driven decision are documented.
- [ ] Evaluated whether aggregate counts suffice and whether identifiers are needed.
- [ ] Event name, properties, data types, enums, and length limits are in the tracking plan.
- [ ] No emails, phone numbers, tokens, raw form values, search queries, URLs/referrers, or secrets in payloads.
- [ ] Checked automatic metadata from SDKs, tag managers, autocapture, replay, and plugins.
- [ ] Verified processing conditions, user choice state, and change/withdrawal mechanisms where applicable.
- [ ] Wrapper and collector both enforce allowlisting; unknown properties are safely rejected.
- [ ] Destinations receive only needed events/properties with access, purpose, and retention controls.
- [ ] Raw events, aggregates, caches, queues, backups, and exports have retention and deletion policies.
- [ ] Data subject rights mechanisms and transparent notice have been reviewed.
- [ ] Unit, integration, and end-to-end tests verify live payloads, sensitive fields, and consent states.
- [ ] Alerts exist for schema drift, data leaks, unknown destinations, plus an incident response playbook.
- [ ] Special risks or material changes have undergone privacy impact assessment where needed.

## 18. Self-check questions and exercise

**Question 1:** A team wants to measure the click rate on a "Complete payment" button. They propose sending an event with email, detailed cart items, phone number, and device type. Identify which fields are actually needed for the measurement question and propose a replacement schema.

**Question 2:** Why can hashing an email before sending it to analytics still constitute personal data processing? When are identifiers completely unnecessary?

**Question 3:** Even if app-generated JSON events contain no IP or cookie ID, what else in the SDK → collector → vendor pipeline could cause analytics to receive those fields?

**Question 4:** A user rejects analytics tracking, yet the browser already placed three events in a local queue. When connectivity returns, what must the app evaluate before flushing that queue?

**Practical exercise:** design tracking for a three-step signup flow: enter info, verify contact, complete. Product needs to know which step causes drop-off and compare two UI variants. Do the following:

1. Propose at most four clearly purposed event types.
2. Create a schema table for each event and explain why form contents do not need collection.
3. Describe how to count the funnel without user IDs; if session-scoped is needed, state identifier scope and lifecycle.
4. Outline checks for SDK, consent, collector, destinations, and retention.
5. Define at least three test cases with dummy data (email, OTP code, reset URL) proving payloads do not leak.
6. State how to respond if phone numbers are found in events already transmitted to a third party.

**Conclusion:** data minimization in event tracking is a design decision spanning from **measurement purpose** to **schema, SDK, collector, storage, sharing, and deletion**. Collecting only the numbers needed, with the lowest identifiability and granularity that satisfy the goal, keeps analytics useful while reducing harm to user privacy.

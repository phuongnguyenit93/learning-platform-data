# Passing identifiers to analytics vendors

> **Chapter:** Cookies, tracking, and analytics  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy across the entire personal data lifecycle, from purpose specification and collection minimization to transparency, data subject rights, Privacy by Design, sharing controls, retention, deletion, and privacy impact assessments.

## Learning objectives

After this lesson, learners can:

1. Identify which identifiers and signals can be passed to analytics vendors via SDKs, pixels, cookies, browser requests, or server-side integrations.
2. Distinguish aggregate event data, pseudonymous data, and user-identifiable data; understand why hashes or tokens do not automatically turn personal data into anonymous data.
3. Evaluate processing purpose, appropriate legal basis, transparent notice, and user choice **before** transmitting identifiers.
4. Design field allowlists, restrict cross-context tracking, manage access rights, retention periods, and data deletion on both sides.
5. Perform practical tests to detect identifier leakage via URLs, headers, metadata, SDK auto-collection, tags, and server-side tracking.

## 1. What is passing identifiers to analytics and why must it be controlled?

Analytics helps measure visits, user journeys, conversion rates, or feature effectiveness. An analytics vendor might receive an event shaped like:

~~~json
{
  "event": "purchase_completed",
  "event_time": "2026-11-30T03:00:00Z",
  "product_category": "books",
  "value": 250000,
  "currency": "VND",
  "client_id": "c_4b9f...",
  "user_id": "customer-938127"
}
~~~

The first part describes the **event**; `client_id` and `user_id` enable linking events to the same browser or account. Sending these to an external service creates a data-sharing flow that must be evaluated for purpose, access rights, retention duration, identifiability, and party responsibilities.

Even without a name or email, device IDs, cookies, IP addresses, exact timestamps, and action sequences can still recognize or distinguish an individual. Therefore, "not sending real names" **does not mean** "not sending personal data."

**Privacy by Design principle:** before choosing an SDK or pasting a tracking script, ask **which business decision needs to be made, which metric is needed, and which fields must be sent to compute it?** If you only need total daily completed purchases, do not send long-lived customer IDs by default.

## 2. Identifiers that can leave the system

### 2.1. Classification by identifiability and linkability

| Data | Illustrative example | Linkability/risk | Decision to consider |
| --- | --- | --- | --- |
| Direct identifiers | Email, phone number, full name, national ID | Can directly identify an individual | **Exclude from analytics by default**; review exceptions only for approved purposes |
| Internal user ID | `user_id`, `customer_id`, employee ID | Tightly linked to records in organizational systems | Transfer only when genuinely needed; decouple from business IDs; limit scope and duration |
| Cookie or client ID | Persistent cookie, SDK-generated ID | Tracks visits across multiple sessions | Evaluate choice/consent requirements, lifetime, and user rights |
| Mobile advertising ID | AAID/IDFA or equivalent ad ID | Identifies device, sometimes linking across apps | Comply with platform rules, user choices, and applicable privacy rules |
| IP, user-agent, device | IP address, browser version, device parameters | Can distinguish or infer approximate location; combines into fingerprint | Reduce granularity, disable auto-collection when unneeded; never treat as anonymous |
| URL, referrer, query string | `/checkout?email=...`, reset token in link | Accidentally exposes identifiers, tokens, or personal content | Use route templates; strip sensitive parameters at source |
| Transaction/order ID | `order_id`, `payment_reference` | Can trace back to customer, creating cross-system linkage | Send only fields serving measurement; if reconciliation is needed, use dedicated IDs and control mapping |
| Hashed/HMAC/tokenized ID | `SHA256(email)`, `sub_hmac_v2_...` | Can link events, potentially reversed indirectly or matched | Still evaluate as identifiable data; manage keys, scope, and purpose |
| Short-lived session ID | Random session reference used within one session | Reduces tracking over time while still distinguishing one session/user | Use only if purpose requires; limit lifetime and sharing points |
| Aggregate events | `daily_purchases=142` | May still carry risk if groups are too small or high-dimensional | Prefer when measurement needs no individual level; enforce group thresholds |

**Direct identifiers**, **persistent identifiers**, and **indirect identifiers** all require assessment. Depending on context and parties' data-joining capabilities, a seemingly random ID can constitute personal data.

### 2.2. "Hashing email before sending" does not solve the problem

For example: an app sends `SHA-256("mai.nguyen@example.test")` instead of plaintext email. If the vendor or anyone with reference data computes hashes over a candidate email list, they can find exact matches. Email/phone spaces are guessable; unsalted hashing also yields identical outputs across apps, facilitating cross-service identity linkage.

`HMAC` using a secret key isolated per purpose can hinder guessing by parties lacking the key, yet a stable HMAC value still joins events together. Sending the same pseudonym to a vendor over a long period still allows the recipient to build a behavioral history under that pseudonym. Clarify session-linking goals, retention, scope, and re-identification conditions before adopting this technique.

**Encryption in transit** protects the wire from eavesdropping; **hashing, HMAC, tokenization, or encryption** do not create a legal basis for sharing and do not replace notice, purpose limitation, or data subject rights.

## 3. Through which paths is data actually sent?

A website can transmit identifiers without any explicit `send("email")` call in application code. SDKs, browsers, server-side collectors, and monitoring tools can automatically append metadata.

~~~mermaid
flowchart LR
    U["User"] --> B["Website / App"]
    B -->|"SDK, pixel, HTTP request"| V["Analytics vendor"]
    B -->|"Business events"| S["Backend"]
    S -->|"Batch / API / server-side tagging"| V
    V --> D[("Storage, reporting,<br/>exports, and onward sharing")]
    C["Choice management<br/>and policy"] -.->|"Controls emission points"| B
    C -.->|"Controls emission points"| S
~~~

| Transmission path | Potentially exposed data | Easily overlooked issues |
| --- | --- | --- |
| Third-party scripts, pixels | Cookie ID, IP address, user-agent, URL, referrer, event parameters | Third party may receive requests as soon as script/pixel loads, before app calls event API |
| Mobile/web SDKs | Advertising ID, installation ID, device model, screen name, auto-collected events | SDKs may enable collection features or generate IDs by default |
| Tag managers | Data layer variables, URLs, form info, events | Multiple tags read the same variable; tag-edit rights alter shared data |
| Server-side analytics | Account IDs, proxy-forwarded IP, event logs, order details | "Server-side" does not mean zero collection or no need for choice/legal basis |
| API/batch partner feeds | CSV files with email, order ID, purchase status | Data can be retained long-term, copied, and reused for other purposes |
| Deep links and URLs | Email in query string, recovery tokens, ad codes | Browser history, referrers, logs, and SDK requests can copy URLs |
| Session replay/heatmaps/advanced analytics | Actions, form contents, input fields, interaction events | Must configure sensitive field exclusions; UI "masking" may not stop the collector |

### 3.1. A subtle leak path: error pages

Suppose an error page URL is:

~~~text
https://app.example.test/checkout?email=mai.nguyen%40example.test&order=938127
~~~

If the SDK sends `page_location` verbatim, the email and order ID can appear in the vendor's data even though the app only meant to count errors. Replace with a normalized path such as `/checkout` and strip identifying parameters before sending. Better yet, avoid placing sensitive information in URLs by design.

### 3.2. First-party and third-party cookies

**First-party cookies** belong to the domain the user is visiting; **third-party cookies** belong to another domain in embedded content contexts. This distinction describes **browser context**, not who controls the data or whether tracking is lawful.

A first-party cookie holding an ID sent via API to an analytics party still lets that party link events. Browser restrictions on third-party cookies also do not automatically stop tracking based on user IDs, server-side events, or other signals.

## 4. Reviewing purpose, processing basis, and user choice

Exact requirements depend on applicable law, cookie/SDK type, purpose, region, and party roles. Do not apply a blanket conclusion such as "every analytics tool requires consent" or "analytics only needs legitimate interest" to every situation. Selection of legal basis and consent mechanisms must be evaluated under relevant regulations.

### 4.1. Define before integrating

1. **Purpose:** feature performance measurement, usage statistics, behavioral analysis, personalized ads, conversion reconciliation, or cross-device recognition?
2. **Data:** each field, collection source, SDK auto-collected data, vendor-inferred or combined data.
3. **Legal and transparency:** appropriate processing basis, notice text, cases requiring consent, rejection/withdrawal methods, and choice evidence.
4. **Roles and sharing flows:** does the vendor process on instructions or determine certain purposes independently? Are there sub-processors or cross-border transfers?
5. **Limits:** retention periods, secondary uses, cross-service ID joining, data exports, deletion, and incident responsibilities.

**Consent is valid only if it meets applicable regulatory criteria.** Where prior consent is required before setting identifiers/collecting events, do not initialize data-sending tags/SDKs until a valid choice exists; rejection must have real effect, and withdrawal must block subsequent transmissions. Do not assume closing a banner or scrolling constitutes valid consent in all jurisdictions.

Some minimal technical measurements may fall under essential categories in specific contexts and laws; that does not mean all analytics, advertising, or behavioral tracking features may be enabled by default. When uncertain, apply a conservative default limiting collection and let privacy/legal teams determine appropriate handling.

### 4.2. Do not mix purposes into one choice

Technical error measurement, traffic statistics, user profiling, ad personalization, and third-party data sharing **are not a single purpose**. If users have granular choices per purpose category, the system must ensure disabling marketing analytics does not inadvertently break essential features, and rejecting advertising is not ignored because the user consented to basic performance measurement.

User notices should explain in plain language the data types, purposes, receiving partners, retention periods or criteria, rights, and how to exercise them. A vague statement like "we use cookies to improve your experience" can be too unclear if the system actually sends hashed emails to partners for external identity matching.

## 5. Designing identifier transmission under Privacy by Design

### 5.1. Decision flow for an outbound field

~~~mermaid
flowchart TD
    A["Want to send a field to analytics"] --> B{"Does it serve a specific purpose?"}
    B -->|"No"| X["Do not send field"]
    B -->|"Yes"| C{"Can it be measured via aggregates<br/>or less granular data?"}
    C -->|"Yes"| D["Choose lower-data option"]
    C -->|"No"| E{"Legal basis, notice,<br/>and choice satisfied?"}
    D --> E
    E -->|"Not yet"| X
    E -->|"Satisfied"| F["Control ID scope,<br/>retention, rights, and emission points"]
    F --> G["Test live requests,<br/>monitor, and review periodically"]
~~~

For example, to know checkout error rates by app version, sending only `eventName`, `appVersion`, and `status` may suffice. Only when in-session journey analysis is required and processing conditions are met should a short-lived session ID be considered. Never include email, phone number, account ID, or advertising ID by default.

### 5.2. Comparing identifier options

| Measurement method | Analytical capability | Privacy risk | Safeguards required |
| --- | --- | --- | --- |
| Aggregate counts by day/page/large-enough group | Trends and overall rates | Lower if individuals cannot be singled out from small groups | Group thresholds, avoid slicing that exposes individuals, purpose limits |
| Events without persistent IDs | Event counts, breakdown by low-sensitivity attributes | May still identify via IP and metadata | Minimize metadata, configure SDK, retention limits, test transmission |
| Random, fast-expiring session ID | Analyze action sequence within one session | Within-session linkage; can still be correlated via other signals | Never share across purposes, rotate/expire promptly |
| Stable pseudonymous customer ID | Link behavior across sessions/devices | Builds long-term behavioral history and re-identification potential | Clear purpose, legal basis, rights, retention/sharing limits |
| Hashed email/phone for matching | Join user sets, measure attributed conversions | High identity-matching capability, especially with partner datasets | Separate purpose review, notice/consent if applicable; minimization and clear contracts |

**Pseudonymization** reduces exposure of real names but does not remove personal data protection obligations. A stable ID sent to multiple partners can enable unwanted linkage; where needed, isolate identifier spaces per partner and purpose with strict lookup controls.

### 5.3. Limit at the source, before exporting data

- Use an **allowlist for events and attributes**; reject unknown attributes rather than serializing entire user or order objects.
- Keep email, phone number, name, shipping address, ID numbers, tokens, and recovery codes out of shared tag-manager data layers.
- Use route templates like `/products/{productId}` or `/checkout` instead of URLs with personal parameters.
- Disable unneeded SDK features such as ad collection, fingerprinting, auto-capture of screens/forms, or cross-device linking if they exceed approved purposes.
- Use server-side APIs/proxies where helpful to control outbound fields, while still enforcing full processing bases, choices, IP/header controls, and retention.
- Consider separating operational analytics, product analytics, and marketing into distinct streams with separate permissions, purposes, and lifetimes.
- Encrypt in transit, authenticate sending systems, protect API keys, and restrict data exports; encryption only mitigates part of the risk after data is shared.

## 6. Implementation example: sending only permitted events

The TypeScript example illustrates an **application-side filter** before constructing a vendor request. This is sample logic; real integrations must connect to a choice management system, handle state changes, and align with specific SDK configurations.

~~~typescript
type AnalyticsEventName = "page_view" | "checkout_completed";
type AnalyticsPurpose = "product_analytics";

type AnalyticsChoices = {
  product_analytics: boolean;
};

type AllowedEvent = {
  event: AnalyticsEventName;
  route: "/home" | "/products" | "/checkout";
  result?: "success" | "failure";
};

type AnalyticsPayload = AllowedEvent & {
  purpose: AnalyticsPurpose;
};

// API returns policy and choice state matching applicable rules.
// When prior consent is required, unknown state must be treated as ungranted.
function buildAnalyticsPayload(
  choices: AnalyticsChoices | null,
  event: AllowedEvent
): AnalyticsPayload | null {
  if (choices?.product_analytics !== true) return null;

  const allowedNames: ReadonlySet<AnalyticsEventName> =
    new Set(["page_view", "checkout_completed"]);
  const allowedRoutes = new Set(["/home", "/products", "/checkout"]);
  if (!allowedNames.has(event.event) || !allowedRoutes.has(event.route)) {
    return null;
  }

  // Allocate a new object, copying only allowlisted fields.
  const payload: AnalyticsPayload = {
    purpose: "product_analytics",
    event: event.event,
    route: event.route,
  };
  if (event.result === "success" || event.result === "failure") {
    payload.result = event.result;
  }
  return payload;
}

// Example:
const payload = buildAnalyticsPayload(
  { product_analytics: true },
  { event: "checkout_completed", route: "/checkout", result: "success" }
);
// Invoke sender only after checking policy, state, and payload.
// Never pass full user objects, order objects, URLs, or browser headers.
~~~

The key point is that **no `userId`, `email`, or `orderId` parameter exists to be accidentally serialized**. If business needs require joining events by ID, submit a separate request, determine the legal basis, permissions, retention, ID generation/algorithm, and conduct additional review before adding it.

**Limitations to address for production:**

1. Calling an app-level filter alone **does not stop an SDK from sending requests** at startup. Control when tags/pixels/SDKs load or configure SDKs so zero data leaves before conditions are met.
2. **Choice states can change**: if a user withdraws, cancel subsequent flows, stop related collectors, and handle IDs/cookies per policy. Whether previously shared data is deleted or retained depends on regulations, purpose, and vendor workflows.
3. On the server, still verify legal basis/choices per design; never blindly trust a boolean flag sent by the client, as flags can be tampered with.
4. When multiple purposes like analytics and advertising exist, manage state **separately** rather than using one shared consent flag.
5. Inspect live requests across proxies, browsers, SDKs, and recipients: an ID-free payload may still carry IPs, cookies, referrers, or transport-added metadata.
6. Consent/choice records must be stored, updated, and evidenced within valid bounds; avoid logging secrets or unnecessary personal data in proof logs.

### 6.1. Cases requiring cross-session linkage

A product manager wants to measure return time of logged-in users. Engineering proposes sending `customerId` to the vendor. Before doing so, compare:

1. **Internal aggregation** using behavioral data with restricted access, exporting only statistical metrics.
2. **Short-lived session analysis** if the problem only needs action sequences within a single session.
3. **Dedicated pseudonymous ID per purpose/recipient** if cross-session linkage is truly required and permitted by the legal basis. Avoid original identifiers or sharing the same ID across vendors.

If using HMAC for pseudonyms, protect dedicated keys, normalize inputs, limit scope, and consider key rotation and retention limits. Do not treat HMAC as absolute anonymization; the recipient still sees activities under the same pseudonym, and key holders can recompute hashes from candidate values.

## 7. Managing vendors and receiving parties

Choosing an analytics product must be based on **actual data and usage rights**, not merely dashboard features or "privacy-friendly" marketing claims.

| Due diligence area | Minimum questions |
| --- | --- |
| **Legal role** | Does the vendor process on instructions or independently determine some purposes? What role does the organization hold for each flow? |
| **Permitted purposes** | Can the vendor combine data with other products, use it for ads, train models, or profile? Can these be turned off? |
| **Actual data collected** | Does the SDK auto-collect IP, user-agent, device ID, URL, GPS, referrer, session replay, or metadata? |
| **Sub-processors and locations** | Which other parties receive data? Is data transferred to other jurisdictions requiring specific safeguards under applicable law? |
| **Security** | Encryption in transit/at rest, access limits, access logging, identity authentication, and incident response? |
| **Retention and deletion** | Configurable retention, ID deletion, event deletion, batch deletion, stopping processing after withdrawal, and deletion upon contract termination? |
| **Data subject rights** | Support for lookup, access, correction, deletion, objection, or applicable rights via API/workflow? |
| **Verification** | Configuration docs, change logs, deletion tests, data processing terms, and relevant audit reports available? |

Establish data processing/sharing agreements and international transfer mechanisms where required by applicable law; specify responsibilities, usage limits, subject rights, and incident handling. **Contracts do not replace technical verification**: if an SDK is sending emails via URLs, fix it at the source even if the contract says no personal data is sent.

If the recipient uses data for its own purposes, separately evaluate that transfer or sharing for appropriate legal basis, transparent notice, and each party's obligations. Do not assume every "vendor" holds the same legal role.

## 8. Data subject rights and lifecycle management

An identifier sent to analytics may reside in raw events, indexes, aggregates, exports, dashboards, alerts, backups, and sub-processor systems. Fulfilling rights therefore requires a **data map**, accountability, and vendor coordination mechanisms.

### 8.1. Flow from collection to deletion

| Stage | Required actions |
| --- | --- |
| **Before collection** | Define purpose, legal basis, necessity, notice, and choice; configure SDK/tags appropriately |
| **During collection** | Send only allowlisted events, IDs, and metadata; protect transport, block sensitive payloads, separate purposes |
| **During analysis** | Restrict dashboard access, limit ID filtering, exports, joins, and external sharing; avoid overly small groups |
| **When user changes choice** | Update state at emission points, stop disallowed activities; review requirements for already received data |
| **On data rights request** | Verify and route request per workflow; use controlled ID lookup, coordinate with vendor |
| **At retention expiry** | Delete or aggregate per policy at source and recipient; assess data in backups, exports, and other tools |
| **At service termination** | Revoke keys/APIs, stop sending events, confirm handling of remaining data and sub-processor data |

### 8.2. What happens when a user withdraws a choice?

Suppose a user had analytics enabled for a month and then opts out. The system must **stop further collection/sharing within the withdrawn scope**, update state on both client and server, and handle device-stored identifiers per policy. One cannot assume withdrawal unconditionally erases all historical data across every system; whether to delete or retain certain data must be decided by applicable legal basis, rights, and obligations.

If historical data must be deleted, the organization needs to know which identifier was sent and be able to locate related data at the recipient without over-collecting. For truly non-identifiable aggregated results, individual deletion requests may be handled differently from raw events carrying identifiers.

### 8.3. Cross-border data transfer considerations

SaaS analytics may process data across data centers, support teams, or sub-processors in multiple countries. The server location shown in a dashboard may not reflect all access paths, backups, and technical support flows. Review storage locations, access locations, onward sub-processor transfers, safeguards, and impact/transfer assessment documentation under applicable regulations.

## 9. Testing and monitoring identifier flows

Do not test only `trackEvent()`: inspect **live requests** on browsers, devices, and servers across different choice states. Test initial page load, login, logout, navigation, session restore, checkout errors, rejection, and consent withdrawal.

### 9.1. Test matrix

| Scenario | What to confirm |
| --- | --- |
| Before user chooses, where prior consent is required | No requests or identifiers of the consent-requiring type; no pixel/SDK loads causing unexpected transmissions |
| User rejects analytics | Events are not sent to vendors of the rejected purpose; refusal holds across relevant steps |
| User consents to one purpose only | Only events/vendors for that purpose operate; other categories stay off |
| User withdraws | Stops subsequent in-scope requests; updates cookies/IDs and server state per design |
| Page with sensitive URL, query, or fragment | Identifiers and tokens do not appear in events, page location, referrer, or outbound headers |
| Login and logout | Does not auto-send email, original ID, profile object, name, or sensitive attributes; linked identity updates in right scope |
| Multi-device/multi-browser use | Does not inadvertently create linkage outside approved purposes |
| SDK/tag manager updated | Does not auto-enable ad collection, session replay, auto-events, or new metadata |
| Server-side events, webhooks, and batches | Do not bypass choice mechanism; data filtered by same policy without unneeded IPs/headers |
| User requests deletion or retention expires | Mechanisms exist to verify deletion or appropriate handling, including vendor-held copies |

### 9.2. Practical testing steps

1. Create easily recognizable dummy canary data, e.g., `privacy-canary@example.test`, `CANARY_ORDER_001`, and a fake device ID; never use real personal data or live tokens.
2. Open the browser's Network panel and inspect every request to analytics domains: URL, query string, request body, cookies, referrer, headers, and timing.
3. Test mobile SDKs using an environment-appropriate network inspector; check auto-generated telemetry and background tasks.
4. Compare states before choice, rejection, per-purpose acceptance, and withdrawal. Do not look only at the banner UI; confirm actual transmission behavior.
5. Inspect output of server-side gateways, integration logs, batch exports, and vendor dashboards. If requests look clean yet exports contain secret fields, controls are incomplete.
6. Save test evidence and sent-field lists; retest after changing SDKs, vendors, consent configs, tags, routes, or event models.

If personal data is found transmitting contrary to design, first block the emission point and stop the improper flow; then determine the scope stored by recipients, coordinate handling/deletion, assess impact, and execute incident response procedures. **Fixing the SDK only protects future requests; it does not erase copies already sent.**

## 10. Real-world scenario: measuring conversion without sending customer IDs

An e-commerce platform wants to know "purchase conversion rate by product category and app version." The analytics vendor proposes sending `user_id`, hashed email, IP, and product list on every purchase.

**Analysis:** to compute conversion rate by product category and version, a system can count valid sessions/events and successful transactions across non-identifying dimensions. Sending hashed email or account ID enables linking buyers across sessions, potentially exceeding the original objective. IP and SDK auto-collected metadata must also be reviewed.

**Proposed solution:**

1. Specify the metric formula and genuinely required fields: `eventName`, `productCategory`, `appVersion`, `result`, rounded time if appropriate; use aggregate stats or a short-lived session ID only if needed for the denominator.
2. Remove email, phone number, name, original account ID, potentially sensitive product lists, and query strings from general analytics flows.
3. Gate SDKs/tags and dispatch timing by purpose, legal basis, and user choice. Advertising/personalization events have separate purposes and choices.
4. Review vendor contracts on data retention, data joining, sub-processors, processing locations, and deletion rights.
5. Test live requests and report metrics: the measurement must still support business decisions without expanding identifiability.

If marketing later wants **email-based conversion matching**, that is a **new purpose and data flow**, requiring separate evaluation before repurposing previously collected data. Hashing email is not enough to skip review.

## 11. Common misconceptions

| Claim | Why it is inaccurate | Appropriate practice |
| --- | --- | --- |
| "The vendor only receives hashes, so there's no personal data" | Hashes can be guessed or used to link events | Assess identifiability/linkability and purpose, not technical naming |
| "Setting first-party cookies keeps data internal" | Cookie IDs can still be forwarded to vendors via API | Inspect actual requests and recipients |
| "Not calling `track` before consent is enough" | Scripts/SDKs can auto-send requests upon loading | Control SDK loading, auto-collect, cookies, and all emission points |
| "Server-side tracking needs no privacy controls" | Still transfers data to another recipient and can carry IDs | Apply the same purpose, legal basis, choice, and data minimization checks |
| "Using HTTPS ensures shared data stays within purpose" | HTTPS protects transit, not downstream processing | Combine technical security, contracts, authorization, and usage limits |
| "When users turn off tracking, old data disappears" | Events, indexes, backups, and exports already exist at recipients | Design historical data handling and data rights workflows |
| "One line in the privacy policy mentioning analytics is enough" | May fail to clearly reflect IDs, purposes, vendors, or choices | Be transparent about actual flows and update upon changes |

## 12. Pre-release checklist for analytics integrations

- [ ] Measurement purpose, KPI formulas, and necessary data fields are clearly defined.
- [ ] Data flow diagram exists from website/app/backend to vendor, sub-processors, storage, and exports.
- [ ] Complete list of IDs, cookies, IPs, URLs, referrers, device IDs, auto-events, and SDK auto-collected fields exists.
- [ ] Selected the least identifiable approach meeting the goal; no fields sent outside allowlist.
- [ ] Legal basis, notice, consent requirements, or other choice mechanisms are defined under applicable rules.
- [ ] When prior consent is required, tags/SDKs/pixels emit no in-scope data before a valid choice exists.
- [ ] Rejection and withdrawal take effect across client, server, and batch flows.
- [ ] Analytics, advertising, and personalization purposes have separate controls and scopes where needed.
- [ ] Vendor agreements cover accountability, purposes, retention, sub-processors, deletion, security, and cross-border transfers where applicable.
- [ ] Controls exist for retention, dashboards, export permissions, subject access/deletion, and stopping sharing upon termination.
- [ ] Tested live network requests across all choice states; used canary data and retested on SDK/tag changes.
- [ ] Residual risks and privacy impact assessments are documented per risk level and applicable obligations.

## 13. Takeaways

**Passing identifiers to an analytics vendor is a data processing and sharing decision, not merely a technical configuration.** Cookie IDs, device IDs, account IDs, hashed emails, or stable pseudonyms can link behavior and still require protection as identifiable data.

Start from measurement purpose, select minimal data, determine legal basis and user choice, gate SDK/server-side flows before sending, and govern contracts, access permissions, retention, and deletion at the destination. That is how Privacy by Design is applied to cookies, tracking, and analytics while protecting privacy across the personal data lifecycle.

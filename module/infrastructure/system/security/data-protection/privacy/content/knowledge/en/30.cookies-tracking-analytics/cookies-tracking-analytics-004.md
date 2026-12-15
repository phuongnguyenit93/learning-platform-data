# First-party and third-party analytics

## 1. Why does analytics implementation affect privacy?

An e-commerce website wants to know how many product page views occur, which step users most often abandon, and which changes make forms easier to use. These metrics are useful for improving the service. However, measurement can generate a sequence of events linked to an individual: pages viewed, timestamps, buttons clicked, device, network address, customer ID, and sometimes even data in URLs or forms.

**First-party analytics** typically describes analytical activity within a direct relationship between the user and the website/app operator, where that operator determines the purpose and controls data collection and use. **Third-party analytics** typically refers to using an external service or party that may receive, process, and analyze data; the degree of control and independent purposes of that party depend on its actual role and contract. In web engineering, the terms *first-party/third-party* are also used for **sites, cookies, scripts, and network requests**. These two usages are related but **not identical**.

An analytics tool may create a first-party cookie on the website's domain while still sending data to an external vendor. Conversely, a business can process aggregate metrics on its own infrastructure without cookies or tracking identifiers. Therefore, a solution cannot be concluded to be "privacy-friendly" merely from the cookie type name.

In the **SECURITY_DATA_PROTECTION_PRIVACY** module, selecting analytics must align with clear purpose, minimal collection, transparent notice, Privacy by Design, data subject rights, sharing control, retention/deletion, and impact assessment when high risk exists.

### Learning objectives

After this lesson, learners can:

- Explain first-party and third-party from both an **organizational perspective** and a **browser technical perspective**.
- Identify data flows moving from websites/apps to analytics tools and partners.
- Analyze risks of identification, data combination, cross-context tracking, and loss of control upon sharing.
- Select a measurement approach suited to the purpose: aggregation at source, restricted events, external vendor, or controlled hybrid.
- Design privacy choices, consent management where needed, data minimization, retention periods, and user request handling mechanisms.

## 2. First-party and third-party: two axes of distinction

### 2.1. Data processing relationship axis

Suppose a user opens the website **shop.example**, operated by Company A:

| Scenario | Who operates/receives data? | How should this be understood? |
| --- | --- | --- |
| A counts total page opens on A's server | A collects, A processes | First-party internal analytics; personal data obligations still apply if records can identify a person |
| A uses B's SaaS service to analyze views | B receives data from website A | A third party participates in processing; B may be a data processor for A or have a different role/purpose in practice |
| A sends events from A's server to B | A collects first, B receives afterward | Data flow involves a third party even though the browser only sees requests to A's server |
| A embeds B's script in page A | B's code runs in page A, able to observe behavior and send data | Carefully inspect DOM access, data scope, purpose, configuration, and transmission to B |
| A uses B's hosting service but receives only fully de-identified statistics | B provides infrastructure; data nature depends on design | Inspect what data B can actually access, contracts, and controls; do not infer solely from service name |

In data protection law, one must distinguish **the party determining purposes/means**, **a processor acting on instructions**, and parties that may use data for their own purposes. Calling a vendor "third-party analytics" in technical jargon does not automatically specify their exact legal role. Roles must be determined by actual activities, contracts, configurations, and applicable regulations.

### 2.2. Browser axis: cookies, sites, and requests

A **first-party cookie** is generally a cookie associated with the site the user is visiting under browser rules. A **third-party cookie** is a cookie in the context of an embedded external site, subject to site recognition rules and browser policies. Cookies are only **one** state-storage medium, not analytics itself.

For example, while on `shop.example`:

1. The website sets a measurement cookie on `shop.example` and JavaScript sends the cookie ID to vendor B's server: the cookie may be first-party, **yet data is still shared with B**.
2. The page loads a pixel image from `metrics.example-vendor` and sends request details: even without third-party cookies, IP address, user-agent, and referrer info may still be transmitted per browser policy.
3. A creates an endpoint `metrics.shop.example` pointing to B's system via proxy or DNS CNAME: a first-party-looking address does not prove B does not receive the data.
4. A counts page visits by group itself, using no cookies and no persistent identifiers: this can reduce individual-level trackability, though server logs and auxiliary data still need review.

Browsers have mechanisms to restrict or partition third-party cookies, limit tracking, and control access. **Blocking third-party cookies must not be equated with blocking all tracking**: direct requests, SDKs, pixels, login identifiers, browser storage, device recognition, and server-side event forwarding still exist.

## 3. Comparing capabilities and risks by architecture

| Criterion | Internal first-party analytics | Analytics using an external vendor |
| --- | --- | --- |
| Implementation goal | Measurement serving the operator's own product | Using an external platform for statistics, analysis, and operations |
| Schema control | Directly controllable if built in-house | Depends on configuration, SDK, and contract; must inspect auto-collected events |
| Data path | Browser → operator's infrastructure | Browser → vendor, or browser → operator's server → vendor |
| Minimization capability | Can self-limit to aggregate counts | Configurable for minimization, but must verify what the SDK/pixel actually sends |
| Cross-context combination risk | Reduced when processed solely internally without persistent IDs | Must assess vendor's ability to combine data from other sources and contractual prohibitions/limits |
| Lifecycle management | Operator proactively designs deletion and retention | Must coordinate retention, deletion, copies, and rights requests with vendor |
| Cost and capability | Requires operating, maintaining, and analyzing in-house | Ready-made reports, support, SDKs, and integrations; requires vendor governance in return |
| Privacy obligations | Still apply if processing personal data | Still apply, plus managing external sharing and processing roles |

**Observation:** first-party is not inherently low-risk if an in-house system still logs full URLs, IPs, account IDs, and behavioral events long-term. An external service configured restrictively with proper agreements and clear deletion mechanisms can also meet legitimate needs. Decisions must be based on **actual data flows**, not marketing labels like "privacy-friendly," "cookie-free," or "first-party."

## 4. Seeing where data goes

### 4.1. Internal analytics, minimized at collection

~~~mermaid
flowchart LR
    U[User] --> W[Website/app]
    W --> E[Organization's measurement endpoint]
    E --> V[Filter, allowlist check]
    V --> A[Counter/aggregation]
    A --> R[Internal reports]
    E -.-> L[Bounded operational logs]
~~~

For example, suppose you only need to count daily opens of the pricing page. The server can receive a `"pricing_view"` event, increment a daily counter, and discard unnecessary request data. There is no need to issue a long-lived user identifier to solve a total-view-count problem; nor is it necessary to store an individual-linked event record.

However, if the server logs full IPs, URLs, and user-agents into access logs by default, there is still data to protect. Endpoint design is only part of the picture; check proxy layers, CDNs, error trackers, APMs, and data copies.

### 4.2. External vendor analytics

~~~mermaid
flowchart LR
    U[User] --> W[A's website/app]
    W --> T[Analytics script/SDK]
    T --> P[B's analytics infrastructure]
    P --> D[Reports for A]
    W -.-> S[A's server]
    S -. may send events .-> P
~~~

Paths to inspect include:

- Which scripts are loaded, from which domains, and whether they send events immediately upon loading.
- Automatically collected data: page views, full URLs, referrers, page titles, clicks, scrolls, forms, device info, advertising parameters.
- Cookies/IDs created, their purpose, lifetime, and linkability across sessions or multiple services.
- Whether the browser connects directly to B; whether A's server additionally sends events linked to account IDs.
- Whether B has sub-processors, ad services, data-sharing features, or mechanisms using data for product improvement or other purposes.
- How long raw events and aggregated data are retained, and how they can be exported, deleted, and access-restricted.

An SDK running inside a page served by the website can usually read the DOM and content not adequately protected by browser mechanisms. The **`HttpOnly`** attribute prevents JavaScript from directly reading the corresponding cookie, but does not replace controlling DOM data, APIs, events, and outbound requests. Load only trusted SDKs, restrict features, pin/audit versions, and verify actual network traffic.

## 5. Principle: choose metrics before choosing tools

A **Privacy by Design** approach starts from the product question, then determines the minimal data to answer it:

| Product question | Minimal data that may suffice | Data usually unnecessary for that question |
| --- | --- | --- |
| How many views did the guide page get? | Views by day/page | Name, email, long-term stored IP, cross-session user ID |
| Which signup step do users abandon? | Completions per step by cohort or short-lived session when needed | Values users typed into forms, passwords, full browsing history |
| Does version A or B have a higher completion rate? | Experiment group and conversion count; sufficient statistical sample | Real identity of each person if unnecessary |
| Which features are used most? | Allowlisted events by feature and time interval | Sensitive document names, message contents, other users' data |
| Are there errors after a new release? | Error code, app version, operation type, error count | Request body, tokens, full personal data, screenshots with sensitive info |

Distinguish **aggregate measurement** from **individual journey analysis**. Calculating conversion rates across multiple steps may require linking events within a scope, but that must be a deliberate decision. Prefer narrow linkage scopes or step-level statistics if sufficient, rather than defaulting to detailed histories tied to persistent IDs.

Common risk-reduction practices:

1. Use an allowlist of permitted events rather than sending every interaction.
2. Normalize URLs into route templates like `"/products/:id"` to avoid leaking profile IDs, emails in query strings, or search terms.
3. Avoid sending names, emails, phone numbers, ID document numbers, form values, tokens, private messages, health data, and payment info.
4. Reduce time/geographic granularity, limit report dimensions, and aggregate groups when re-identification risks exist.
5. Delete raw events on schedule; keep only aggregate figures suited to the purpose after evaluating re-identification risks from overly small groups.
6. Strictly separate analytics from advertising, personalization, or cross-website tracking unless an appropriate basis and user choice exist.

Even after removing email and using a random ID, a unique sequence of actions can still link back to a person. **Pseudonymization reduces risk but does not inherently make data anonymous.**

## 6. Cookies, tracking, and user choice

### 6.1. Classification by purpose

Certain activities like maintaining a login session or saving cart choices may be necessary for a service requested by the user. Measuring visits, behavioral analysis, personalization, or advertising serve different purposes and require separate evaluation.

| Group | Examples | Questions to answer |
| --- | --- | --- |
| Essential functionality | Session cookies, security state storage | Is it truly necessary to provide the service requested by the user? Is there a lower-data alternative? |
| Product analytics | View counts, completion events | Does the data identify people? Must consent be obtained under applicable rules or is another appropriate basis available? |
| Personalization | Cross-session preference tracking | Has the user been clearly informed, with an appropriate basis and choice? |
| Marketing/ad measurement | Conversion pixels, ad click attribution | Is there sharing to ad networks, cross-context linkage, and specific consent requirements? |

There is no global rule that anything called "first-party" or "cookieless" is exempt from consent requirements. Depending on jurisdiction, purpose, device read/write access, identifiability, and party roles, consent requirements and legal bases vary. Legal and data protection teams must determine exact rules before deployment.

### 6.2. Operational rules when an activity requires consent

If a form of analytics requires prior consent before activation, the design must:

- **Not load scripts, call pixels, or emit events** related to it before a valid consent choice exists. Many SDKs send requests immediately upon loading, even before a track function is called.
- Concisely present **purpose, data types, recipients, retention, and how to change choices**; do not bundle product measurement and advertising if they require separate decisions.
- Allow refusal and withdrawal in a clear, accessible way; avoid misleading button designs or colors.
- Respect the consent signal across all event-emission points: browser, server, mobile app, CRM connectors, and ad conversion tools.
- When a user withdraws, block subsequent collection, handle associated cookies/IDs, and assess deletion requests for already collected data under the applicable basis.
- Store minimal proof of choice with its own retention period; do not turn consent records into a behavioral tracking system.

If the user has not chosen yet, the state must be handled explicitly; do not interpret silence as an affirmative choice when laws or policies require explicit consent.

## 7. Technical design: minimal first-party analytics

### 7.1. Restricted event schema

Example where the product team only needs to measure visits to public pages:

~~~json
{
  "eventType": "page_view",
  "route": "/pricing",
  "experiment": "layout-b"
}
~~~

In this case, avoid putting IP, email, `userId`, or raw URL into the payload. That **does not mean** the network request lacks an IP address or connection metadata; servers, reverse proxies, and CDNs must be configured to retain only what is genuinely needed.

Server-side TypeScript example:

~~~ts
type EventType = "page_view" | "signup_step_complete";
type AllowedRoute = "/pricing" | "/help" | "/signup";

const allowedEvents = new Set<EventType>([
  "page_view",
  "signup_step_complete"
]);
const allowedRoutes = new Set<AllowedRoute>([
  "/pricing",
  "/help",
  "/signup"
]);

type AnalyticsInput = {
  eventType?: unknown;
  route?: unknown;
  experiment?: unknown;
};

async function recordAnonymousAggregate(input: AnalyticsInput) {
  if (
    typeof input.eventType !== "string" ||
    !allowedEvents.has(input.eventType as EventType) ||
    typeof input.route !== "string" ||
    !allowedRoutes.has(input.route as AllowedRoute)
  ) {
    throw new Error("Unsupported analytics event");
  }

  const experiment =
    input.experiment === "layout-a" || input.experiment === "layout-b"
      ? input.experiment
      : "none";

  // Aggregate counter; do not store request body, session, or personal IDs.
  // Enforce size/rate limits at the ingestion layer to prevent abuse.
  const day = new Date().toISOString().slice(0, 10);
  await aggregateCounter.increment({
    day,
    eventType: input.eventType as EventType,
    route: input.route as AllowedRoute,
    experiment
  });
}
~~~

This is a conceptual example; `aggregateCounter` must be implemented securely with rate limiting and data integrity controls. The HTTP endpoint still needs authentication if the data is only for logged-in users, CSRF controls where appropriate, and a determination of whether this measurement is subject to privacy choices. Do not use the function name `recordAnonymousAggregate` to claim the entire system is anonymous if access logs or monitoring systems still retain identifying data.

### 7.2. Collect only within permitted scope

Client-side code example for an event permitted under evaluated policy:

~~~ts
type EventName = "page_view" | "signup_step_complete";

async function sendProductMetric(
  eventType: EventName,
  route: "/pricing" | "/help" | "/signup",
  analyticsAllowed: boolean
) {
  // analyticsAllowed must reflect the user's effective decision
  // when policy requires consent; the server must also respect that state.
  if (!analyticsAllowed) return;

  await fetch("/api/metrics/product", {
    method: "POST",
    credentials: "omit",
    cache: "no-store",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ eventType, route })
  });
}
~~~

Do not rely solely on client-side checks of `analyticsAllowed` to guarantee compliance: requests can be invoked directly or emitted by another service. If the system needs a consent record to block server-side, use an appropriate linkage mechanism with minimized data. If doing purely aggregate measurement without identification, do not create persistent IDs solely to "verify" the analytics feature.

## 8. Controlled third-party analytics integration

An external integration should be evaluated on both **how the SDK is loaded** and **the data sharing relationship**.

### 8.1. Loading scripts based on choice

Illustrative example where policy requires consent before using the SDK:

~~~ts
const analyticsScriptUrl = "https://metrics-vendor.example/sdk.js";

function enableVendorAnalytics(analyticsConsentGranted: boolean) {
  if (!analyticsConsentGranted) return;

  const existing = document.querySelector(
    'script[data-purpose="product-analytics"]'
  );
  if (existing) return;

  const script = document.createElement("script");
  script.src = analyticsScriptUrl;
  script.async = true;
  script.dataset.purpose = "product-analytics";
  script.referrerPolicy = "strict-origin-when-cross-origin";
  document.head.appendChild(script);
}
~~~

This snippet only illustrates **blocking SDK loading when not permitted**. In a real application, consent management must run before other analytics tags and tag managers; verify whether the SDK auto-sends events on load, configure masking for sensitive fields, establish security policies like CSP appropriately, and verify all live requests. Setting `referrerPolicy` only limits one source of information; it does not restrict data the SDK itself actively reads or transmits.

Upon consent withdrawal, **removing the `<script>` tag from the DOM is not enough** to stop an already-executed SDK. You must call the vendor's opt-out/disable API if available, stop emitting events across client/server paths, handle created identifiers and cookies, synchronize the choice, and assess deletion of received data. If the SDK cannot be reliably stopped once loaded, design a page transition/reload in a blocked state or choose another technical approach.

### 8.2. Server-side tagging does not automatically make data first-party

Some architectures send events from the browser to A's endpoint, and A's server forwards the data to B:

~~~mermaid
flowchart LR
    C[Client] -->|Minimal event| A[A's endpoint]
    A --> F[Filter PII + check purpose/consent]
    F -->|Only if valid| B[Vendor B]
    F -->|Invalid| X[Drop event]
~~~

This architecture allows A to limit attributes and control certain data paths before sharing, yet it remains **external sharing** if B receives the event. Do not use first-party domains, CNAMEs, or proxies to evade transparency requirements or user choices. Also avoid silently injecting CRM identifiers, emails, or hashed phone numbers into events when users have not been notified and no appropriate legal basis exists.

## 9. Common issues and how to handle them

### 9.1. Reporting tool receives full URLs

The path `/customers/12345/medical-result?email=a@example.com` may contain personal or sensitive data in both path and query. An SDK automatically sending `page_location` will expose that information to the recipient.

Solution: normalize the route to `/customers/:id/medical-result` or a more generic event label, do not forward query strings containing personal data, prevent recording page titles with sensitive content, and inspect referrers as well. Consider **not collecting analytics** on particularly sensitive screens unless truly necessary.

### 9.2. "Session replay" tools recording forms

Recording interactive sessions as video/DOM snapshots can help find UX bugs, but can also record typed text, payment info, private messages, or sensitive actions.

If an appropriate purpose exists, evaluate separately, disable overly broad collection modes, exclude sensitive areas at the source, verify SDK masking features, and restrict viewer permissions. For high-risk surfaces, prefer aggregate metrics or controlled user research over mass session replay.

### 9.3. Third-party cookies blocked yet data still appears

The absence of third-party cookies in Developer Tools does not prove there is no tracking. Pixels can still send requests, SDKs can use other storage, or events can be forwarded server-side. Inspect all requests, responses, storage, batch jobs, and server-side integrations, not just the Cookies tab.

### 9.4. Analytics attached from multiple paths

A website may install an SDK directly, load an SDK inside a tag manager, and emit conversion events from the server. Without a flow diagram and centralized control, one click may be recorded multiple times, or withdrawing consent may block only one path.

Solution: map all event sources, clearly assign an owner to each integration, use event IDs for deduplication when needed, and test every emission path sharing the same purpose.

## 10. Vendor governance and full data lifecycle

When external parties participate in analytics, do not evaluate only the dashboard. Examine:

1. **Purpose and roles:** which party determines purposes and means of processing; which processes only on instructions; does the vendor use data for its own purposes or combine data across customers?
2. **Transparency and choice:** notice content, user rights, and mechanisms to withdraw/change choices; responsibility for handling data subject requests.
3. **Contracts and sharing:** appropriate data processing agreements, sub-processors, storage/transfer locations, usage limits, and applicable legal obligations.
4. **Security:** access controls, authentication, encryption, admin access logging, export restrictions, incident response.
5. **Data minimization:** allowed event list, blocked fields, auto-collection config, sensitive data masking, and live verification.
6. **Retention and deletion:** timelines for raw events, aggregate metrics, IDs/cookies, exports, caches, and copies; ability to delete upon request and contract termination.
7. **Risk assessment:** re-identification risk, cross-site/service tracking, sensitive data inference, scale, and number of affected individuals; conduct a privacy impact assessment when needed.

### Illustrative policy table example

| Data | Purpose | Suggested *hypothetical* retention | After retention |
| --- | --- | --- | --- |
| Permitted raw `page_view` events | Aggregate view reports | 30 days | Delete raw events, retain only sufficiently large statistical groups |
| Conversion events linked to short-lived session | Measure completion rate | 60 days | Unlink session and delete granular data |
| Daily/page counters | Track product trends | 12 months if truly needed | Re-evaluate statistical value and identifiability; delete when purpose ends |
| Privacy choice records | Demonstrate and enforce choices | Per approved obligations | Delete/reduce granularity when no longer needed |
| Operational logs for SDK, proxy, API | Diagnostics and security | Per separate log policy | Delete from managed stores, indexes, and copies |

Do not treat the illustrative durations above as legal standards. Actual policy requires justification, approver, storage location, and corresponding enforcement mechanisms. Deleting a table in a dashboard does not prove data has been removed from exports, APIs, backups, or vendor systems.

### Lifecycle of an analytics event

~~~mermaid
flowchart TD
    A[Define question and purpose] --> B[Select minimal metrics]
    B --> C[Check privacy rules and choice]
    C -->|Permitted| D[Collect with restricted schema]
    C -->|Not permitted| X[Do not collect]
    D --> E[Validate data before processing/sharing]
    E --> F[Analyze and aggregate]
    F --> G[Access reports with authorization]
    G --> H{Expired or valid request?}
    H -->|Not yet| G
    H -->|Yes| I[Delete or handle per obligation]
    I --> J[Reconcile primary store, recipients, and copies]
~~~

## 11. Practical case study: service signup website

**Context:** a signup page has 4 steps. The product team wants to know which step users usually drop off at. The page uses an external tag manager, two analytics tools, and an ad-measurement pixel.

**Current state:**

- On every page visit, all SDKs load before the user chooses analytics preferences.
- The URL contains a verification email code; the analytics tool logs the entire URL.
- The tag manager sends click events to two platforms, one of which uses them for advertising.
- When users disable analytics, the UI stops showing personal reports, yet the SDK keeps sending events.
- The organization does not know where raw events are stored or for how long.

**Proposed solution by decision:**

1. Define the minimal objective: count of users reaching each step, completions, errors by step type; no need to store form contents.
2. Design schemas `signup_step_view` and `signup_step_complete` with `step` accepting only values 1–4; do not send email, verification code, raw URL, or profile ID.
3. Prefer first-party aggregate counting if sufficient to answer the question. If session-level conversion tracking is needed, use a narrow linkage scope and short evaluated lifetime.
4. Classify analytics tools and ad pixels separately by purpose. Do not load or trigger consent-requiring tasks before appropriate consent exists.
5. Verify on Network and server every event-sending path, including tag manager, proxy, and server-side jobs; test reject, accept, and withdraw.
6. Review contracts, recipients, retention periods, deletion capabilities, and responsibilities for resolving user rights.
7. Check metrics before/after to ensure the lower-data approach still answers business questions; avoid collecting extra fields "just in case."

**Questions for self-reflection:**

- A cookie is set on the website's own domain, yet data is sent to an advertising vendor: is that truly internal analytics?
- A "cookieless" solution still collects IP, user-agent, and a persistent fingerprint: can it automatically be called anonymous?
- If the goal is simply comparing two form versions, how much information about each individual do you need?
- When a user withdraws a choice, what paths might continue sending data even after the popup closes?

## 12. Implementation and testing checklist

| Check | Passing condition |
| --- | --- |
| Purpose | Each tool and event has a clear purpose directly tied to the metric needed |
| Inventory | Map of scripts, pixels, SDKs, tag managers, proxies, server-to-server flows, and recipients exists |
| Classification | Distinguishes first-party/third-party relationships, cookies, and legal roles by actual operations |
| Minimization | No PII sent in URLs, page titles, properties, forms, error payloads, or auto-collected data |
| Consent/choice | When consent is needed: no requests before permission; reject, accept, and withdraw enforced consistently |
| Server-side | Intermediate endpoints validate, filter, and block before sending to vendors; proxies are not treated as exemptions |
| Security | SDKs, dashboard access, and export permissions are controlled; no secret tokens placed in client |
| Retention | Retention limits and deletion mechanisms exist for raw data, identifiable aggregates, exports, cookies/IDs, and copies |
| Data subject rights | Process exists to identify scope, respond, and coordinate with vendors on valid requests |
| Impact assessment | Cross-context linkage, re-identification, and sensitive data risks reviewed prior to deployment |
| Testing | Uses Developer Tools/network capture and server logs to verify actual data across all consent states |
| Monitoring | Alerts on unfamiliar events/fields/domains; periodic review of SDK and vendor changes |

### Suggested test steps in a staging/mock environment

1. Clear site data in the test browser and open the page with analytics unchosen. Inspect Network, Storage, and server logs to verify whether any unauthorized connections reach measurement tools.
2. Select **Reject** analytics, navigate across pages, walk through forms, and ensure consent-requiring measurement features emit no events.
3. Select **Consent**, perform an allowlisted action; verify outbound data contains only expected fields and no email, tokens, or sensitive URLs.
4. **Withdraw** consent, repeat the action, and verify no events are emitted; inspect cookies/IDs and handling of previously collected data per policy.
5. Directly call the server-to-server or event-ingestion API with invalid data to verify authorization, choice state, allowlist, and rate-limit checks.
6. Verify retention using test data: expired events are purged from primary stores and related systems/exports on schedule.

## 13. Takeaways

- **First-party/third-party is a multi-layered concept.** A first-party cookie does not prove data stays internal; server-side tagging can also continue sharing data externally.
- **Cookie-free does not mean anonymous.** IP addresses, user-agents, login identifiers, unique behaviors, or combined data can still lead to identification.
- **Measure the exact goal with the least data.** Prefer aggregate counts, event allowlists, route normalization, and bounded data-linkage windows.
- **User choices must be enforced across all collection paths.** SDK loading, pixels, client events, and server-side forwarding must all adhere to the corresponding purpose and legal basis.
- **Privacy by Design across the lifecycle:** transparency, minimized sharing, vendor control, restricted access, retention, deletion, and support for data subject rights.

# Disabling tracking when a user objects

## 1. The problem: a privacy choice must alter system behavior

An e-commerce website uses analytics cookies, ad-measurement pixels, a personalized product-recommendation system, and a mobile app measurement SDK. A user chooses **"Object to tracking for marketing,"** yet afterward the browser still sends product-view events to an ad network. The UI displayed "Preferences saved," while actual privacy was not enforced.

**Disabling tracking when a user objects** means translating their valid choice into technical policy enforced across all relevant tracking collection, processing, and data sharing points. This is a topic in the **Cookies, tracking, and analytics** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. It ties directly to **Privacy by Design**: defining purpose before collection, minimizing data ingested, explaining transparently, controlling recipients, limiting retention, and supporting data subject rights.

This lesson helps learners:

1. Distinguish **objection to processing**, **withdrawal of consent**, and **toggling tracking off** in a UI.
2. Determine which activities must stop based on **purpose, legal basis, and applicable rules**.
3. Design mechanisms to block tracking **before SDKs, pixels, cookies, or server-side events run**, while handling already-started trackers.
4. Synchronize choices across websites, apps, APIs, servers, tag managers, and integrated partners.
5. Prove choice effectiveness by testing network traffic, cookies, backend events, and data-minimized audit logs.

## 2. What is tracking and why does "disabling" have multiple layers?

Within this lesson, **tracking** is collecting, storing, or linking signals about a user/device/session to recognize behavior over time, measure, analyze, or personalize. Technologies may include cookies, local storage, mobile advertising IDs, image pixels, JavaScript SDKs, server-side measurement APIs, browser fingerprinting, session replay, or profile-linking identifiers.

| Mechanism | Potentially involved data | What to check when the user objects |
|---|---|---|
| Analytics cookies | Session ID, visitor ID, interaction events | Are cookies still written/read? Are analytics events still sent? |
| Ad pixels | Page views, conversions, identifiers | Are browser network requests and server-sent events blocked? |
| Tag manager | Trigger conditions across multiple vendors | Do any tags load before the system knows the choice? |
| App SDK | Screen open events, advertising ID, device info | Does an initialized SDK stop collecting? Is there an offline queue? |
| Server-side tracking API | Conversions, order history sent to partners | Does the backend check the choice before sending events? |
| Session replay/heatmap | Interactions, scrolling, inputs, UI regions | Does session recording stop and clear temporary data per policy? |
| Fingerprinting | Set of browser/device traits used for linkage | Does gathering and combining identifying signals stop within objection scope? |

**Not sending cookies** does not mean **not tracking**: systems can still log IPs, user IDs, or forward server-side events to partners. Conversely, a cookie purely storing privacy choices may be necessary to remember "objected," provided it is strictly scoped to that purpose and not repurposed to track behavior.

## 3. Distinguishing objection, consent withdrawal, and essential purposes

To enforce accurately, the system must store at least the **purpose** and **choice type**. Rights and legal consequences vary by framework, context, and processing basis; never assume all data or all tracking relies on the same basis.

| Situation | Meaning to recognize | System behavior to design |
|---|---|---|
| User **rejects consent** upfront | Permission not granted for consent-based activity | Do not activate tags/SDKs/flows serving consent-requiring purposes |
| User **withdraws consent** previously given | Changes choice for consent-based activity | Stop related future processing; handle already collected data per applicable rules/policy |
| User **objects** to processing based on legitimate interests or other bases carrying an objection right | Requests organization to assess or stop specific processing under applicable law | Log request, apply immediate restriction where appropriate, and process via subject rights workflow |
| Objection to **direct marketing** under frameworks with specific rules, e.g., GDPR | Carries strict specific rules for direct marketing, including related profiling | Stop data processing for direct marketing within applicable legal scope |
| Turning off **optional analytics** in product settings | Product policy or legal basis determines effect | Block described optional analytics collection; never secretly replace with server-side channels |
| **Essential** processing for login, security, or cart | May have different purpose/basis from marketing tracking | Evaluate separately; never lump technical cookies indiscriminately into marketing |

For example, under **GDPR Article 21**, objecting to processing for **direct marketing** has different consequences from objecting to processing under legitimate interests for other purposes. In other cases, an organization may need to evaluate grounds to continue processing under legal requirements. When building products in Vietnam or internationally, check **applicable current laws and published policies**, rather than treating a simple "opt-out" action as a universal legal answer.

At the same time, **objection or consent withdrawal does not automatically erase all historical data**. Obligations to erase, restrict processing, retain proof, or fulfill subject rights requests are assessed separately with clear timelines and responsibilities.

### 3.1. A verifiable definition of "tracking disabled"

For a validly rejected/objected purpose, the system should achieve results fitting its scope:

- Do not start optional trackers, tags, or SDKs for blocked purposes on the current or subsequent page loads.
- Generate no **new events** from website/app or backend for the blocked tracking activity.
- Stop reading/writing identifiers serving that purpose; handle already created cookies and storage where technically feasible and legally obligated.
- Do not replay offline/queued events after the user objects without rechecking policy.
- Update relevant states/vendors and log transmission outcomes where integrations support it.
- Persist choices in the right user/device scope, never resetting automatically to "consented" upon session expiry or network errors.

Merely changing a button color to "Off," updating banner text, or hiding personalized ads **is not enough** to conclude data collection for that purpose has stopped.

## 4. Mapping purposes, technologies, and recipients

Before coding, product and privacy teams must build an **inventory** of active trackers grouped by purpose. One tracker can serve multiple purposes: e.g., a single SDK may measure app performance while also emitting marketing events. Configure stream separation or pick an alternative tool if the vendor cannot separate them.

| Purpose | Processing examples | Analysis needed upon objection |
|---|---|---|
| Essential operations | Maintain login session, fraud protection, store privacy choices | Confirm genuinely essential function; prevent sharing identifier for marketing |
| Product analytics | Page views, clickstream, funnels, feature metrics | Verify legal basis; halt flows covered by applicable choice/obligations |
| Personalization | Interest profiles, behavior-based recommendations | Stop building/updating profiles within objection scope |
| Marketing / conversion measurement | Retargeting, ad pixels, server-side conversions | Stop sending/receiving ad-purpose data per choice and applicable law |
| A/B testing and experimentation | Link identifier to variant, analyze behavior | Determine whether optional tracking applies and which policy governs |
| Session replay | Record user interactions | Assess high sensitivity, avoid capturing inputs; stop when in scope |

A minimum inventory should capture: **tool name, owner, purpose, legal basis, data categories, initialization method, cookies/local storage, network endpoints, server-side events, recipients, retention, and how to disable**, alongside test evidence. Do not maintain a static "cookie list" while ignoring newly deployed tags.

### 4.1. Per-purpose decision model

Separate state per purpose is far clearer than a single `trackingEnabled` variable.

| State | Interpretation | Technical consequence |
|---|---|---|
| `unknown` | Choice/basis for optional processing not yet determined | **Do not start** tracking requiring prior permission |
| `allowed` | Valid processing conditions exist for this purpose | Permit within disclosed scope and current policy |
| `blocked` | Validly rejected/withdrawn/objected | Block in-scope collection, processing, and forwarding |
| `pending_review` | Objection requires assessment under legal grounds and law | Apply appropriate interim restriction/pause while reviewing; never mark as accepted |

Decisions must bind to **purpose**, not merely vendor name; if an SDK cannot disable individual functions, treat initializing that SDK as risky and replace it or launch only when all relevant conditions are satisfied.

## 5. Designing a Privacy by Design enforcement flow

```mermaid
flowchart TD
    A[User opens page or app] --> B[Default init: optional trackers blocked]
    B --> C[Read valid choice from device / server]
    C --> D{Evaluate policy per purpose}
    D -->|Allowed| E[Initialize purpose-specific tag/SDK]
    D -->|Rejected, objected, or unknown| F[Do not load tag/SDK or send events]
    G[User changes choice] --> H[Record choice and update block state immediately]
    H --> I[Cancel pending tasks and prevent new events]
    I --> J[Disable SDK / clean eligible cookies & storage]
    J --> K[Sync backend, tag manager, and recipients]
    K --> L[Verify, minimal audit, display status]
    E --> G
    F --> G
```

**Critical decision point:** policy must be enforced **where data originates**, not just in the banner. Backends, mobile apps, tag managers, partner event dispatchers, and processing queues can keep running even after frontend JavaScript stops.

### 5.1. On page or app startup

1. Set **default block** for optional trackers lacking valid activation conditions.
2. Read stored state (preference cookie, local storage, CMP, or user profile) following a clear precedence rule.
3. Verify policy version and purpose scope; if choice data is invalid or unreadable, never default to acceptance.
4. Load tags/SDKs and allow events only after **per-purpose conditions** are confirmed.
5. Recheck state right before sending an event; do not assume startup checks suffice for the whole session lifecycle.

Anti-pattern: placing a pixel script inside `<head>` that auto-runs, then reading choices only after the page finishes loading. Even if the user rejects, the first request has already occurred.

### 5.2. When a user objects during an active session

1. Write **blocked** state to runtime memory immediately upon action; all new dispatch paths must check this state.
2. Cancel pending dispatches, stop batch schedules or client queues; handle already-sent requests within data and system capabilities.
3. Invoke the SDK/vendor's tracking disable method if available; never assume stopping API calls suffices if the SDK auto-emits events.
4. Delete or invalidate controllable tracking identifiers; check first-party cookies, local/session storage, and tracker caches.
5. Sync the decision to the backend and relevant partners; server-side queues must **recheck current state before dispatching**.
6. If a loaded tracker cannot be fully disabled, a **safe page reload** after saving the choice may be needed to unload active code; the reload must block the tracker from the very start.
7. Show the user the recorded status, disabled scope, and how to modify; if recipient sync fails, retry per policy and surface accurate status rather than falsely reporting completion.

JavaScript cannot delete all third-party cookies or "unload" every running SDK. `HttpOnly` cookies require the server to expire them via appropriate responses; cross-domain cookies are controlled by their respective domains. Deleting cookies also does not stop trackers from recreating IDs if their scripts keep running.

## 6. Code example controlling optional trackers

The snippet illustrates a **purpose-based gating layer**. `readPrivacyChoice`, `savePrivacyChoice`, `activateApprovedTracker`, and `stopAndPurgeTracker` are interfaces to implement for actual tools. Every tracker module must be guaranteed **not to auto-emit data upon import or load**, otherwise pre-load checks will fail.

```javascript
const purposes = ["analytics", "personalization", "marketing"];
const choices = Object.fromEntries(purposes.map(p => [p, "blocked"]));

// Default block: this must run before any optional tags.
function allowed(purpose) {
  return choices[purpose] === "allowed";
}

async function startOptionalTracking() {
  const saved = await readPrivacyChoice(); // Includes validity check
  for (const purpose of purposes) {
    choices[purpose] = saved[purpose] === "allowed" ? "allowed" : "blocked";
  }
  for (const purpose of purposes) {
    if (allowed(purpose)) {
      // Tracker loads only after check, with zero side effects on load.
      await activateApprovedTracker(purpose, () => allowed(purpose));
    }
  }
}

async function onUserObjection(purpose) {
  if (!purposes.includes(purpose)) throw new Error("Unknown purpose");

  choices[purpose] = "blocked"; // Block immediately even before remote save finishes.
  await stopAndPurgeTracker(purpose); // Disable SDK, queues, erasable identifiers.
  await savePrivacyChoice({ purpose, state: "blocked", reason: "objection" });
  // Server side must also verify choice before further processing/forwarding.
}

function sendOptionalEvent(purpose, eventName, safePayload) {
  if (!allowed(purpose)) return;
  sendViaApprovedAdapter(purpose, eventName, safePayload);
}
```

**Limitations to handle in real implementation:**

- `startOptionalTracking()` can be asynchronous. If the user objects right while an SDK is initializing, use a **cancellation/lifecycle-close** mechanism, recheck state before and inside every send command, and prevent late-loading code from enabling the tracker.
- `sendViaApprovedAdapter` must recheck permission inside the adapter, including before flushing queues; never rely solely on caller checks.
- If `savePrivacyChoice` fails, **keep blocking in the current session**, surface an accurate save error, retry per policy, and never re-enable tracking.
- If data needs cross-tab synchronization, use product-supported sync mechanisms; `storage` events or `BroadcastChannel` can sync locally but do not replace backend verification.
- The snippet controls only the client. Enforce controls across **APIs, event pipelines, queues, and third-party systems**.

Pseudocode example of a backend enforcement layer:

```text
on event_received(event):
    identity = resolve_identity_and_purpose(event)
    state = latest_applicable_privacy_choice(identity, event.purpose)
    if state is not ALLOWED:
        stop_processing_and_forwarding(event)
        record_minimal_suppression_audit(event.purpose, reason=state)
        return
    forward_only_to_approved_destinations(event)

before queue_worker_sends(batch):
    recheck_current_privacy_choice_for_each_subject_and_purpose(batch)
    discard_or_hold_events_no_longer_permitted()
    send_only_still_authorized_events()
```

`ALLOWED` here is the outcome of **purpose-based policy evaluation**, not automatically "clicked accept." Processing under objection rights may involve distinct states and workflows; state mappings must be approved per jurisdiction.

## 7. Managing choices and multi-channel synchronization

Systems often have multiple decision sources: web banner/CMP, in-app settings, logged-in account, privacy center, and support tickets. Define a policy specifying the **authoritative source**, precedence, and effective timing.

| Case | Design principle |
|---|---|
| Anonymous visitor on one browser | Store minimal choice on device to apply on subsequent visits |
| Logged-in user across multiple devices | Sync by account within disclosed scope; do not arbitrarily link anonymous devices |
| Two tabs open simultaneously | Sync change signals and check state before emitting events |
| Offline app | Enforce local block state; upon reconnect, verify before flushing queued events |
| User objects via support channel | Authenticate request, record scope, and propagate to relevant processing systems |
| Migrated data from legacy systems | Never convert missing/conflicting state into consent; migrate per policy |
| Multiple purposes | Store separate choices per purpose; never "enable all" when user allowed only one |

A minimal record might include:

```json
{
  "subject_ref": "account_482",
  "purpose": "marketing",
  "choice_type": "objection",
  "effective_state": "blocked",
  "recorded_at": "2026-11-30T04:00:00Z",
  "source": "privacy_settings",
  "notice_version": "privacy_v3",
  "request_ref": "privacy_request_19"
}
```

This is **illustrative data**; do not store detailed clickstreams, browsing contents, or ad IDs solely to prove opt-out. If proof of choice must be logged, limit fields and retention by purpose, applicable obligations, and internal policy.

### 7.1. Precedence when choices conflict

No single technical rule automatically resolves every preference conflict. A sound mechanism must:

1. Identify **which person/device, which purpose, and which policy version** the choice applies to.
2. Record **effective timestamp** and data source, rather than naively taking last-write-wins across sources of unequal authority.
3. For optional tasks lacking clear grounds, prefer **pausing transmission** while verifying.
4. Never revert to `allowed` simply due to logout, cookie expiry, API errors, or missing server status.
5. Provide a human review workflow for rights requests when conflicts cannot be safely auto-resolved.

## 8. Tag managers, partners, and specialized technologies

### 8.1. Tag managers and cookie banners

Choosing "Reject" in a banner must govern tag execution **at initialization time**. Configure every tag by purpose, ensure tags never run before the CMP, and leave no bypasses via hardcoded scripts outside the tag manager. When offering "Accept" or "Reject," keep UI clear, avoiding misleading options or making rejection unnecessarily harder.

**Do Not Track (DNT)** and **Global Privacy Control (GPC)** are browser/client signals conveying user intent or preference. Support levels and legal consequences depend on region, technology, and applicable law; do not assume all browsers, vendors, or jurisdictions treat them identically. Define responsibilities for reading, enforcing, and testing each signal in product scope.

### 8.2. Already-initialized SDKs

SDKs may create IDs or send requests immediately upon loading. A UI "Off" toggle may not stop an SDK. Check technical documentation and actual SDK behavior to distinguish:

- **Not initializing** the SDK until conditions are met.
- **Disabling/opting out** of event dispatch at runtime.
- **Resetting identifiers** and clearing manageable caches/queues.
- **Safe reload/restart** to stop loaded code if full disablement is impossible.
- **Switching tools** when a vendor cannot support per-purpose blocking.

Note especially that mobile SDKs can hold queues and send later when online. Never wipe app storage needed for essential functions; purge only tracker-owned storage and ensure adapters do not keep sending blocked data.

### 8.3. Server-side tracking and third parties

Purchase events can flow from an order system to a marketing service via webhooks, ETL, or server-side APIs even if the browser has no ad cookies. Before every transfer, the backend must verify **purpose, current choice, data subject, and partner**. On a new choice, update connected systems, halt in-scope forwarding, and execute restriction/deletion requests for shared data where required by contract, law, and technical capability.

For data already sent to recipients, do not claim "data has been recalled" merely because the source disabled an API. Distinguish:

- **Stopped new transmissions**.
- **Sent choice-change notification** to vendor.
- **Vendor confirmed enforcement** or provided fulfillment evidence.
- **Previously processed data** handled further per applicable rules and commitments.

Each status needs an owner, SLA, and escalation path if synchronization fails.

## 9. Cookies, local storage, and remembering choices

When a user objects, some trackers may have already stored identifiers. Review all storage locations and deletion feasibility:

| Storage location | What can be done? | Notes |
|---|---|---|
| Non-`HttpOnly` first-party cookie | Delete with matching `name`, `path`, `domain` | Mismatched deletion attributes leave old cookies intact |
| `HttpOnly` cookie on controlled domain | Server sends expiring `Set-Cookie` for relevant path/domain | Browser JavaScript cannot directly read or delete it |
| Third-party cookie | Disable tracker and use vendor mechanism if supported | Website cannot arbitrarily delete cookies on external domains |
| Local/session storage | Remove tracking-specific keys | Avoid deleting keys serving sessions or privacy choices |
| IndexedDB or SDK caches | Invoke vendor-supported reset/erase API | Check if SDK keeps offline queues or separate persistent IDs |
| Mobile advertising ID | Stop using/transmitting within choice scope | Apps cannot arbitrarily change OS-level IDs |
| Servers and analytics warehouses | Block new events, inspect stored data, and trigger downstream handling | Stopping collection differs from erasing existing data |

A **cookie remembering the objection** may be retained to prevent tracking from re-enabling on future visits. It requires a narrow purpose, reasonable lifetime, zero sharing for ads, and must never become a substitute tracking ID. If choices cannot be persisted in private/incognito browsers (e.g., user clears browser data), explain the limitation and maintain an appropriate re-prompt mechanism.

## 10. Designing the UI for the right to object

Users need a clear place to view and modify choices, such as **"Privacy Settings"** or **"Manage Tracking."** Notices should not hide actual purposes behind vague technical jargon.

A solid UI flow:

1. **Brief purpose explanations:** e.g., "Analyze usage to improve features," "Measure advertising," "Personalize content," plus key recipients where appropriate.
2. **Clear choice controls:** allow, reject, change later; avoid ambiguous toggle labels or pre-enabled switches violating applicable policy.
3. **Easy-to-find withdrawal or objection:** accessible from footer, account settings, or privacy section; keyboard- and assistive-tech accessible.
4. **Accurate status messaging:** display "Stopped sending data for marketing as of now" only once those collection flows are actually blocked. If human review or vendor sync is pending, show pending status.
5. **Separate purposes:** objecting to marketing does not mean halting essential operations, nor can needing essential cookies justify re-enabling ads.
6. **Minimal audit trail:** store choice status and source just enough to support audits and request fulfillment.

If the organization has another legal basis to continue an objected activity where law permits, resolve it through **data subject rights procedures, clear explanation, and proper assessment**; never hide choices or exploit UI bugs to preserve tracking.

## 11. Testing: proving disabled on both frontend and backend

Testing must observe **actual behavior**, not merely toggle states or flags in `localStorage`. Prepare a test environment with tools to inspect network requests, cookies/storage, event pipelines, tag managers, API logs, and vendor configs.

| Scenario | Action | Expected result |
|---|---|---|
| First visit, no choice yet | Open page in fresh profile | Trackers requiring prior permission emit no requests or IDs before decision |
| Reject from banner | Reject analytics/marketing by purpose | No new optional events; choice saved and applied on subsequent loads |
| Withdraw while SDK running | Enable allowed tracking, then object in-session | Stops new events, safely handles queues, clears controllable IDs |
| Reload or new tab | Object then reload/open another tab | `blocked` state takes effect before any tracker initializes |
| Network lost while saving choice | Block network to preferences API | Current session stays blocked; accurate sync error shown and retried per policy |
| Offline mobile session | Object before connectivity, then reconnect | Queues do not flush events for blocked purposes |
| Server-side conversion | Place order after objecting to marketing | No server-side ad/conversion events bypass policy |
| Multi-device user | Change choice on device A, visit logged-in on B | Syncs per disclosed account scope; B initializes no disallowed tags |
| New vendor added | Add tag or update SDK in release | New tag/SDK respects purpose and enforcement controls |
| Existing historical data | User objects after period of tracking | New collection stops; old data handled per rights and retention rules |

### 11.1. Browser verification

In a test environment, you can:

- Open **Network** and filter requests to analytics, pixel, replay endpoints, and vendor domains; compare before and after objection.
- Inspect **Cookies / Local Storage / IndexedDB** to verify tracking IDs are not recreated once blocked.
- Use **tag manager debug mode** to see which tags fired, trigger conditions, and whether choice updates take effect.
- Trigger synthetic events (page view, add to cart, purchase) and inspect **event queues, marketing APIs, and server ingestion tables**, rather than checking browser requests alone.
- Test race conditions: click object right during startup, toggle rapidly, refresh, enter via deep link, and keep multiple tabs open.

If a request still appears during tests, distinguish **genuinely necessary technical requests** from **tracking data transmissions**. Loading a library alone does not prove tracking, yet if it causes side effects or sends identifiers, fix the initialization flow.

### 11.2. Integration and regression testing

Include core scenarios in automated tests: undecided mode emits no non-essential events, `blocked` choice survives reload, server-side endpoints drop blocked data, and new tag changes cannot bypass policy. Base assertions on **purposes and observable outputs**, avoiding asserting only a `trackingEnabled` variable.

When changing SDKs, tag managers, marketing forms, or partners, update the inventory and run regressions. Vendors can change endpoints or ID storage across versions, so tests should not rely solely on one fixed hostname.

## 12. Auditing choices without creating additional tracking

Systems may need proof that objections were received and processed. However, privacy audit logs also contain personal data and can be misused.

| Event | Suggested minimal fields | Avoid logging |
|---|---|---|
| `PRIVACY_CHOICE_RECORDED` | Appropriate subject/device ref, purpose, state, source, timestamp, notice version | Full browsing history, unnecessary ad IDs |
| `TRACKER_DISABLED` | Purpose, app/version, outcome, error code if any | Event payloads, raw phone numbers, raw emails |
| `DOWNSTREAM_SYNC_REQUESTED` | Partner name, purpose, `request_ref`, timestamp | API keys, access tokens, or signed URLs |
| `DOWNSTREAM_SYNC_CONFIRMED` | Confirmation ref, status, timestamp | Responses containing unnecessary personal data |
| `PRIVACY_REQUEST_REVIEWED` | Request ID, right type, status, authorized handler | Sensitive attachments inside broad logs |

Restrict log view access, encrypt in transit/at rest, enforce retention and deletion policies, monitor unauthorized tampering, and protect accountability. Never use privacy choice logs as a cross-site identifier or raw material for profiling. Using reference IDs or pseudonyms only reduces risk; if still linkable to a user, govern them as personal data.

## 13. Practical case study: e-commerce platform

An e-commerce system uses:

- **Essential** cookies for cart and login.
- Optional analytics for checkout funnels.
- Website ad pixels and server-side conversion APIs.
- Personalization recommending products from browsing behavior.

A user selects **object to using behavior for personalized advertising and direct marketing** on the privacy settings page.

### 13.1. Required handling

**Immediately on clicking object:** set marketing state to `blocked`; block all new marketing events from the browser, and have the backend stop enqueuing this user's conversion events for ads. The tag manager must not trigger pixels after the change. Ensure previously queued events do not flush contrary to policy on refresh or reconnect.

**For running SDKs:** call the vendor's disable mechanism, cancel dispatch timers, purge controllable ad IDs, and safely reload if the SDK cannot be fully stopped. Cart cookies used strictly for operations may continue per their separate basis and policy.

**For analytics:** if the user objected only to **marketing**, do not automatically assume all analytics must stop; review purpose, legal basis, notices, and choice design. If analytics shares a tracking ID and forwards data to ad networks, separate the data, remove the integration, or halt the risky flow.

**For historical data:** record the objection, cease using profiles for marketing; evaluate deletion/restriction requests per policy and applicable law. Sync to relevant recipients and track confirmations; never claim third-party data is completely erased without proof.

**For the UI:** clearly show "Stopped tracking for advertising and direct marketing" once internal collection points are actually blocked, alongside status of ongoing recipient requests if applicable. Provide a place to view/edit choices.

### 13.2. Mistakes to avoid

| Faulty design | Why it is dangerous | Fix |
|---|---|---|
| Only hiding banner after "Reject" | Pixels still load before or after action | Gate tags at init and real dispatch paths |
| Only deleting cookies | Server-side API still sends conversions | Check policy on backend and forwarding points |
| Disabling only newly initialized SDKs | Existing SDKs and offline queues keep running | Stop, purge queues, and reload if needed |
| Treating missing cookies as "consent" | Tracking can silently re-enable | Unknown state must follow safe default |
| Bundling analytics and marketing purposes | Hard to enforce scoped choices | Separate purposes, permissions, SDKs, and vendors |
| Logging full IP/clickstream to prove opt-out | Creates a new form of tracking | Store minimal choice proof with restricted access |
| Re-enabling tracking when save API fails | Violates expected blocked state | Block locally immediately, surface sync error, and retry |
| Relying solely on vendor assurances | Does not prove actual product behavior | Test live requests, events, and sync results |

## 14. Implementation checklist

- [ ] Clearly documented tracking purposes, legal bases, user choices, and applicable objection/withdrawal scope.
- [ ] Inventoried cookies, SDKs, pixels, tags, server-side events, queues, and recipients, with owners.
- [ ] Optional trackers blocked by default until appropriate processing conditions exist; never run before reading choices.
- [ ] States managed per purpose: `unknown`, `allowed`, `blocked`, and `pending_review` when needed.
- [ ] Users can object or withdraw consent via an easy-to-find, usable UI; accurately communicates enforcement status.
- [ ] Objection blocks new emissions **immediately at collection points**, stops active SDKs, and handles pending queues.
- [ ] Backend and partners stop forwarding data for blocked purposes; sync status has evidence, retries, and error handling.
- [ ] Tracker cookies and storage are cleaned within controllable scope; choice-remembering cookies stay strictly scoped.
- [ ] Choices persist accurately across reloads, tabs, logins, devices, and offline states per transparent rules.
- [ ] Separate processes exist for previously collected data, deletion requests, processing restrictions, and subject rights.
- [ ] Audits contain minimal metadata, are secured, and have bounded retention; no new tracking created to monitor opt-outs.
- [ ] Tested network, cookies/storage, SDKs, backend APIs, server-side conversions, and partner integrations after major changes.
- [ ] Residual risks and recipient controllability included in privacy impact assessments where needed.

## 15. Self-check questions

**1. If a user objects to advertising, why is deleting advertising cookies rarely enough?**

Because events may still be sent via JavaScript SDKs, fingerprinting, server-side APIs, or existing queues. Collection/processing/forwarding must be blocked by purpose, including cookieless channels.

**2. Should login cookies be invalidated when a user objects to marketing?**

Not automatically. Distinguish the purpose and basis of essential operational cookies from marketing tracking. Never repurpose login cookies as marketing identifiers after a user objects.

**3. If a user clicks reject while the preference server has a network error, what should the system do?**

Block relevant tracking immediately in the current session, honestly surface the save/sync status, and retry appropriately. Never re-enable optional trackers due to a save failure.

**4. If an analytics SDK has only one switch for both analytics and marketing, can we initialize it anyway and just drop some events?**

Only if proven the SDK auto-emits no policy-violating data and the switch reliably separates purposes. Otherwise, change the configuration/architecture or switch tools.

**5. Why test network requests and backend events instead of checking only the "Off" button?**

The button can change while loaded tags, queued events, partners, or server-side APIs keep running. Only observed actual behavior proves the choice is enforced.

## 16. Takeaways

**Disabling tracking when a user objects is a behavioral obligation, not merely a UI state.** Design requires understanding purposes and legal bases; blocking optional trackers before startup, stopping active flows, syncing choices to backends and recipients, managing cookie/data lifecycles, and proving enforcement via testing and minimal auditing. When designed under **Privacy by Design**, user choices become consistent enforcement rules across the entire personal data lifecycle.

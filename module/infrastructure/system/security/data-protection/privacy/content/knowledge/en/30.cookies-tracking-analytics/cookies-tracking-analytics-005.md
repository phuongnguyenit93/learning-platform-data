# Distinguishing essential and non-essential cookies

A website may need to store login state, shopping cart contents, or privacy preferences to function properly. At the same time, the website may want to measure user behavior, run UI experiments, personalize advertisements, and track conversions. These purposes **do not carry the same level of necessity**, even though they may all use cookies or equivalent technologies.

In the **Cookies, tracking, and analytics** topic of the **SECURITY_DATA_PROTECTION_PRIVACY** module, proper classification is an essential step of **Privacy by Design**: clearly defining purposes, minimizing collection, being transparent with users, controlling third-party sharing, setting retention limits, and respecting data subject choices. The central question is not "is this cookie useful for the business?", but **"is this technology or activity genuinely necessary to provide the functionality the user requested?"**

After this lesson, learners can:

- Explain the difference between cookies/storage technologies **essential for the service** and **non-essential** cookies/technologies.
- Classify according to **purpose and actual processing behavior**, rather than by vendor name, lifetime, or first-party/third-party status.
- Recognize borderline cases such as fraud prevention, remembering preferences, error tracking, analytics, and embedded services.
- Design asking, storing, applying, and withdrawing privacy choices for activities requiring consent under applicable rules.
- Test to confirm tracking tools do not run before being permitted and stop when the user changes their choice.

## 1. First, what are cookies and tracking?

A **cookie** is a small piece of data that a browser stores and can send with requests to a matching domain. Cookies can help maintain sessions, remember preferences, or tie multiple visits to the same identifier. However, tracking does not exist solely as cookies.

| Technology or mechanism | Usage example | What to note |
| --- | --- | --- |
| HTTP cookie | Login session, cart state, advertising identifier | Can be set server-side or via JavaScript; attributes like `Secure`, `HttpOnly`, `SameSite` affect technical protection, not necessity itself |
| Local storage / IndexedDB | Remembering choices, storing identifiers or app state | Not a cookie, yet can still store identifiers and support tracking |
| Mobile app SDK | Analytics, engagement measurement, crash reporting, ads | May access device identifiers or send events to vendors |
| Pixel / beacon | Signaling that a page was opened or a conversion occurred | Can trigger requests to third parties even without setting cookies |
| Fingerprinting | Combining device, browser, font, IP, or environment traits | Can identify/re-identify without traditional cookies |
| Server-side tracking | Server forwards events and identifiers to analytics/ad services | Cannot be assumed essential merely because the browser does not directly load a script |

**Key point:** not setting a cookie does not mean no personal data is processed, no tracking occurs, or no legal basis review is needed. Conversely, not every cookie serves tracking. Classification must examine **purpose, data processed, recipients, and how the system actually operates**.

## 2. "Essential" must be understood from the service requested by the user

In many privacy frameworks governing storing or accessing information on a device, there is an exemption for activities **strictly necessary** to transmit a communication or provide a service explicitly requested by the user. Exact scope and conditions vary by jurisdiction. Therefore, the classification table in this lesson is a **technical and product assessment model**, not an automatic legal conclusion for every country.

An activity generally has grounds to be considered essential when:

1. It is directly tied to a functionality the user is requesting, such as logging in, checking out, or keeping items in a cart.
2. Without that activity, the requested functionality **could not operate properly or reasonably securely**.
3. It collects and stores only the **minimum data sufficient for the functionality**; no secondary purpose is bundled in.
4. It does not retain identifiers or storage lifetimes longer than necessary for that purpose.
5. It can be specifically explained **why the activity is necessary**, rather than merely writing "improve experience."

An activity typically falls into the **non-essential** group if its primary purpose is behavioral analysis for business optimization, advertising, conversion measurement, user profiling, tracking-based content recommendations, or cross-website tracking. These activities can deliver significant business value, yet **business value alone does not make them essential for the requested service**.

### Distinguishing three easily confused questions

| Question | Meaning | Example |
| --- | --- | --- |
| Is it useful? | Does the activity benefit the product or organization? | Analytics shows which pages have few users |
| Is it necessary for the functionality the user requested? | Does the functionality genuinely depend on that activity? | A session cookie keeps the user logged in |
| Is it permitted under applicable rules? | Is there an appropriate basis, notice, choice, and control? | Analytics may require prior consent before deployment in certain contexts |

**Do not equate "non-essential" with "prohibited."** Non-essential activities can still be used when legal requirements and appropriate user choices are satisfied. Similarly, calling an activity "essential" does not exempt it from security, minimization, transparency, and data retention obligations.

## 3. Classification table for common purposes

The examples below provide **analytical guidance**; actual design and usage scope must be checked before concluding.

| Purpose | Common classification | Rationale and conditions to examine |
| --- | --- | --- |
| Maintaining a login session | **Essential** for login functionality | Maintain authenticated session only; do not reuse the same identifier for ads or cross-analysis |
| Keeping items in a shopping cart | **Essential** for cart functionality | Store cart at reasonable level and lifetime; do not attach off-cart behavioral tracking |
| Load balancing or server session stickiness | **Potentially essential** | Used to deliver stable service without attaching profiling purposes |
| Storing tracking opt-out/consent choices | **Usually essential** to record privacy choices | Store state and minimal info only; do not turn into an advertising identifier |
| Preventing attacks and transaction fraud | **Potentially essential** | Must substantiate genuinely needed security scope; avoid using security as a pretext for general tracking |
| Remembering user-selected language | **Potentially essential** for requested preference | Remember language only with reasonable duration; if used for inferred personalization, re-evaluate |
| Analytics on visits, paths, and time on page | **Usually non-essential** | Used to measure/tune product; certain narrowly scoped measurement modes may have specific regulatory exemptions |
| Detailed individual-level performance tracking | **Usually non-essential** if serving experience analytics | Separate minimal operational diagnostic logs from behavioral profiling |
| A/B testing and conversion optimization | **Usually non-essential** | Serves experimentation and business optimization, unless specifically evaluated as functional |
| Content personalization based on behavioral history | **Usually non-essential** | Tracking and profiling beyond the immediate direct action |
| Behavioral advertising, retargeting | **Non-essential** for core service | Identifying, segmenting, or sharing for advertising |
| Conversion pixels, linking data with ad networks | **Non-essential** for core service | May send identifiers, IPs, URLs, and events to partners |
| Social share buttons loading tracking SDKs on page open | **Non-essential** by default | User has not requested using the sharing feature yet |
| Embedded external video players or maps | **Depends on integration and requested action** | Can load only after user chooses to view; distinguish content loading from extra tracking |
| Support chat actively opened by the user | **Potentially essential** for the chat session | Only data sufficient to operate chat; marketing tracking bundled in the SDK still requires separate classification |

The qualifiers "potentially" and "usually" are intentional: **a feature name does not prove actual purpose**. For example, a cookie named `security_id` could still be used for ad segmentation, while a cookie named `preferences` might store only the chosen language. Inspect configurations, processing documentation, and actual runtime behavior.

## 4. Attributes that do NOT by themselves determine necessity

### First-party or third-party

**First-party** indicates the domain/scope tied to the visited website; **third-party** indicates another entity or domain participates in the technical context. This is not a purpose label:

- A first-party cookie used to measure ad conversions **can still be non-essential**.
- A cookie from an external service supporting a payment feature actively requested by the user **may serve an essential function**, though outbound data and independent vendor purposes must still be evaluated.

### Session or persistent

A **session cookie** typically expires when the browser session ends; a **persistent cookie** has a defined lifetime. A session cookie used for advertising is still advertising activity. A cookie remembering privacy choices across sessions can be reasonable if its lifetime is appropriately bounded.

### Absence of direct identifying information

A stable random ID can still link multiple visits by the same person. IP addresses, device parameters, events, and timestamps can also contribute to identification. **Omitting name/email from a payload does not automatically make tracking essential or anonymous.**

### Self-hosted on internal servers instead of sent to a partner

First-party analytics, server-side tagging, or self-hosted solutions must still be evaluated by actual purpose and data. The same analytical activity does not become essential simply by changing vendors or processing locations.

### Labeled "performance," "functional," or "legitimate"

Categories named by consent management platforms or vendors are merely ways of organizing information. **Decisions must rest on the nature of processing and applicable legal conditions**, not on the label shown in a dashboard.

## 5. Decision workflow for a cookie or SDK

When a product team proposes adding a tracking tool, create a record for **each purpose** of that tool and evaluate in order:

1. **Describe the specific purpose:** "maintain shopping session" is clearer than "improve experience."
2. **Identify behavior:** does the tool set cookies, read local storage, capture IPs, generate IDs, send events, access device info, or transfer data to third parties?
3. **Identify user-requested functionality:** which feature cannot operate properly if this behavior is omitted?
4. **Check less intrusive alternatives:** can in-session state, aggregate statistics, ID-free counting, or load-on-interaction meet the need?
5. **Analyze any secondary purposes:** if security and advertising share one ID, separate them; never "inherit" essential status from another purpose.
6. **Determine legal basis and choice mechanism per applicable region:** do not assume every region applies the exact same consent type or exemptions.
7. **Document the decision and test:** confirm actual behavior matches the description, retention limits, recipients, and choice withdrawal capability.

~~~mermaid
flowchart TD
    A[Proposed cookie or technology] --> B[List purposes and processed data]
    B --> C{Any other independent purpose?}
    C -- Yes --> D[Separate each purpose for evaluation]
    C -- No --> E{Necessary for user-requested function?}
    D --> E
    E -- Yes --> F[Substantiate necessity and minimize]
    E -- No --> G[Evaluate choice mechanism or appropriate basis]
    F --> H[Verify applicable exemptions and legal requirements]
    G --> H
    H --> I[Document config, retention, recipients, and test live behavior]
~~~

**Conservative principle:** if there is insufficient evidence that an activity qualifies for an essential exemption, do not enable it by default by labeling it "essential." Require the owner to state the exact purpose and work with the privacy team to determine the proper implementation.

## 6. End-to-end example: e-commerce website

An online store has login, cart, checkout, support chat, internal dashboards, and advertising. After review, the engineering team documents:

| Component | Expected behavior | Initial classification | Implementation approach |
| --- | --- | --- | --- |
| Session ID | Identify customer's logged-in session | Essential | Use only for session, secure cookie flags, never reuse for ads |
| Cart token | Preserve cart during shopping | Essential | Bind only cart data with reasonable lifetime |
| Privacy choice cookie | Remember customer rejected analytics/ads | Usually essential | Store minimal choice, attach no tracking ID |
| Analytics SDK | Collect page views and journeys to optimize storefront | Non-essential for purchasing | Do not initialize before permission requirements are met |
| Advertising pixel | Send product views and conversions to ad platform | Non-essential for purchasing | Activate only when separate ad-purpose requirements are satisfied |
| Payment fraud-check tool | Detect anomalous transactions at checkout | Potentially essential | Limit data/purpose and evaluate each SDK/vendor |
| Support chat | Customer clicks to open chat session | Potentially essential for chat session | Load only upon customer request; separate marketing features if any |

**Scenario A – no choice made yet:** a customer opens a product page. The website can still display products, allow adding to cart, and run essential security. The analytics SDK and advertising pixel are not loaded if they require prior consent in the applicable context.

**Scenario B – customer rejects analytics but accepts advertising:** if consent is designed per purpose and law permits this choice, only the corresponding advertising tool may initialize; analytics must not be silently enabled just because one vendor shares a library.

**Scenario C – customer withdraws choice:** the app must stop optional processing within controllable scope, handle remaining IDs/cookies and queued transmissions per design, and update stored preferences. Impacts on data already transferred to partners and subsequent processing obligations must be managed under applicable agreements and rules.

### When a single tool has multiple purposes

Suppose a fraud-check SDK both verifies payment risk and sends events to an ad network. **The entire SDK must not be treated as essential** just because the fraud-prevention function is deemed essential. Separate configurations, data, and processing purposes. If the advertising portion cannot be disabled while retaining security functionality, engineering and legal/privacy teams must evaluate alternative vendors or architectures.

## 7. Consent and choice: must control actual behavior

In contexts requiring prior consent for non-essential technologies, **a banner or settings UI is only one piece**. Implementation must ensure optional tools are not activated before a valid choice exists, and that choices apply across all relevant processing paths.

A well-designed experience typically includes:

- **Clear purpose explanation:** what the cookie/technology is for, categories of data processed, main recipients, duration, and where to see details.
- **Meaningful choices:** ability to reject, accept, or customize independent purposes where needed; no deceptive buttons or wording.
- **Compliant default state:** activities requiring prior consent do not run when the user has not consented, remains silent, or dismisses the dialog.
- **No bundling of unrelated purposes:** analytics is not automatically permitted because the user consented to marketing, or vice versa.
- **Accessible withdrawal:** an easy path to reopen settings, enforce stopping processing within control, and handle collected data per applicable requirements.
- **Controlled recording:** store choice granularity and version, plus timestamp if proof is needed, without turning the choice record into a new tracking tool.

**Legal note:** some regulations permit very limited forms of audience measurement under strict conditions, while others have different requirements. Therefore, do not declare "all analytics always requires consent" or "first-party analytics is always exempt from consent." Evaluate the exact jurisdiction, configuration, purpose, and personal data obligations.

### Illustrative technical scenario

The example below is **JavaScript-style pseudocode** illustrating purpose-gated initialization; functions connecting to SDKs must be implemented in the real system.

~~~javascript
// Purposes not yet consented to by the user remain inactive by default.
const saved = readPrivacyPreference(); // null if no valid choice yet
startNecessarySessionAndCart();

if (saved?.analytics === true) {
  startAnalyticsAfterPermission();
}
if (saved?.marketing === true) {
  startMarketingAfterPermission();
}

async function onPrivacyChoiceChanged(next) {
  // Stop optional processing before saving the new state.
  if (next.analytics !== true) {
    await stopAnalyticsAndClearControlledIdentifiers();
  }
  if (next.marketing !== true) {
    await stopMarketingAndClearControlledIdentifiers();
  }

  savePrivacyPreference({
    analytics: next.analytics === true,
    marketing: next.marketing === true
  });

  if (next.analytics === true) {
    await startAnalyticsAfterPermission();
  }
  if (next.marketing === true) {
    await startMarketingAfterPermission();
  }
}
~~~

In a real system, also handle:

1. **No auto-running scripts in HTML, Tag Manager, or preloaded SDKs** before conditions are checked.
2. **Prevent duplicate initialization** when users save settings multiple times or navigate routes in a single-page application (SPA).
3. **Block in-flight requests or event queues** upon withdrawal; a mocked stop call does not guarantee a vendor stopped sending.
4. **Clean up identifiers under controllable authority** and invoke opt-out/revocation mechanisms supported by each vendor. Deleting a local cookie cannot automatically erase all data already sent to partners.
5. **Manage choice lifetime and versioning:** when purposes or partners change materially, re-evaluate the validity of prior choices.
6. **Protect data stored in the browser:** data in local storage is not used for authentication or access control; user choices must be validated and synced as designed.

The pseudocode shows **activation and stop points**, not a complete consent solution or compliance certification.

## 8. Testing to verify classification and choices

Do not trust cookie-management UI configurations alone. Use a browser or testing tools within authorized scope to inspect **cookies, storage, network requests, and actual events** before and after each state.

| Test ID | User state | Expected behavior |
| --- | --- | --- |
| C-01 | First page open, no choice yet | Essential functionality works; optional consent-requiring activities do not run |
| C-02 | Banner dismissed without choosing | Not treated as consent; restricted tracking still does not run |
| C-03 | Reject all optional purposes | No SDKs loaded or events sent for rejected purposes; cart/login still work |
| C-04 | Consent to analytics only | Only permitted analytics runs; advertising does not auto-enable |
| C-05 | Consent to marketing only | Advertising operates per choice; analytics does not auto-enable |
| C-06 | Accept then withdraw analytics | Stops recording/sending analytics within controllable scope; handles identifiers and queues per design |
| C-07 | Page reload, new tab, SPA navigation | Appropriate decision applied consistently; no premature optional activation |
| C-08 | Tools loaded via Tag Manager, iframe, or plugin | Creates no bypass around choice policy |
| C-09 | User changes language or uses support chat | Stores/loads only data needed for requested function; SDK carries no extra tracking |
| C-10 | Change in purpose, partners, or consent version | System applies notice and re-collection mechanism when needed |

### Browser inspection guide

1. Open a clean test session (no leftover cookies or storage) using a mock account.
2. Observe network requests **before clicking any choice**. Identify analytics endpoints, pixels, iframes, SDKs, tag managers, and server-side requests if authorized log access is available.
3. Inspect cookies, local storage, IndexedDB, and generated identifiers. Do not conclude "no tracking" just because the cookie list is empty.
4. Test **reject all**, reload, navigate multiple pages, perform login/cart actions, and verify core functionality still works.
5. Accept each purpose individually, then compare network requests and storage to spot tools running for the wrong purpose.
6. Withdraw the choice, observe event emission stopping, cookie/ID handling, in-flight tasks, and verify after a page reload.
7. Record minimal results: environment, app version, tool name, purpose, choice state, test endpoints/identifiers, and observations; do not place real personal data into test logs.

**Inspect third parties especially carefully:** an SDK can load a script from one domain and send events to several other domains. Evaluate the full data-receiving chain, not only the domain setting cookies or the initial script source.

## 9. Borderline scenarios for discussion

### 9.1. Security and fraud prevention

A cookie protecting a login session against forgery may be genuinely essential. However, using the same identifier to analyze interests or advertise does not automatically become essential. For anti-fraud fingerprinting, evaluate collection level, target population, duration, accuracy, recipient scope, and legal exemptions; do not equate all fingerprinting with security.

### 9.2. Non-advertising analytics

Even without advertising and when self-hosted, analytics can still use identifiers to link pages, devices, and visits. Examine purpose, granularity, duration, and any exemptions if permitted by law. If only overall traffic counts are needed, consider data-minimization approaches: no persistent identifiers, aggregate reporting, and short lifetimes, after checking the legal consequences of the actual setup.

### 9.3. User preferences

A user clicks "Vietnamese" and wants the website to remember the language: a preference-storage mechanism may be essential to fulfill that request. Conversely, a tool inferring personality or interests from browsing history to customize the page is a different activity requiring separate assessment.

### 9.4. Embedded services

A video or map may load resources from an external platform. Design a **placeholder** and load only when the user actively requests to view it, accompanied by an explanation of additional data processing. However, clicking to view is not automatically valid consent for all advertising cookies, cross-tracking, or independent vendor purposes.

### 9.5. Error diagnostic tools

Minimal technical logs for detecting errors or safe operations differ from tools recording entire sessions, cursors, keystrokes, and behaviors. Session replay can inadvertently capture form inputs. Classify essential operational monitoring separately from detailed interaction analytics, and filter sensitive data at the source.

### 9.6. Inability to erase all traces upon withdrawal

Withdrawing a choice can stop future processing; deleting previously collected data depends on data type, processing basis, legal requirements, and each recipient's capabilities. Systems need clear accountability and processes, rather than promising "one button erases data at all partners" when impossible.

## 10. Governing the cookie, tracking, and analytics inventory

A useful inventory should be maintained by **purpose**, not solely by cookie name. Minimum template:

| Inventory field | Content to record |
| --- | --- |
| Tool and vendor | SDK name, domain, provider, internal owning team |
| Specific purpose | Session maintenance, remember language, traffic measurement, marketing... |
| Data and technology | ID, IP, events, cookie, local storage, pixel, SDK, server-side |
| Classification and rationale | Essential, non-essential, or pending assessment; supporting reasoning |
| Activation conditions | Pages, actions, consented purpose, role, or region |
| Recipients and sharing | Internal systems, partners, onward data transfer flows |
| Retention and storage location | Cookie lifetime, logs, reports, copies, and deletion mechanism |
| Verification and approval | Responsible owner, choice-state test results, review date |

Perform reviews when adding tags, updating SDKs, when partners add purposes, when processing agreements change, or when moving tracking from client to server. Inspect the live deployed system as third-party libraries can change behavior across versions.

Classification must also tie into **transparency and data subject rights**: providing understandable information, receiving valid requests, purpose limitation, handling choices, and personal data obligations within applicable scope. Even a cookie deemed essential must not be retained indefinitely or reused for undisclosed purposes.

## 11. Applied exercise: classifying 6 activities

Suppose an engineering team proposes six changes for a medical appointment booking app. Classify each as "essential / non-essential / needs more information," state the **purpose**, **lower-collection alternative**, and **how to test**:

1. Store a session ID so patients can complete booking across multiple steps.
2. Set a cookie remembering language after the patient selects Vietnamese.
3. Send patient name, appointment time, and clinic category to an ad network to measure conversions.
4. Collect API response times as aggregate statistics, without identifying users, to detect operational incidents.
5. Attach a persistent tracking ID to link every page a patient views to optimize the registration funnel.
6. Load an anti-fraud SDK when the patient pays; the SDK also includes marketing recommendation features.

**Suggested answers:**

- **(1) Usually essential:** maintains the booking flow requested by the patient; bound the session, protect the ID, and do not reuse for analytics.
- **(2) Potentially essential:** remembers an explicit choice; store only the selected language with an appropriate duration.
- **(3) Non-essential and very high risk:** data related to healthcare services should not be sent to an ad network for appointment booking; consider stopping this data flow and strict processing obligations.
- **(4) Needs more information:** aggregate performance measurement may be technical operations; must verify whether device access/storage occurs, whether personal IDs/logs exist, or whether data is transferred elsewhere.
- **(5) Usually non-essential:** funnel optimization is not a function the patient directly requested; if used, must satisfy appropriate conditions and not collect beyond purpose.
- **(6) Requires purpose separation:** the anti-fraud portion may be essential; the marketing recommendation portion must be evaluated and controlled separately. Do not enable the entire SDK under a "security" label.

## 12. Pre-release checklist

- [ ] Every cookie, SDK, pixel, local storage entry, and server-side activity is documented by **actual purpose**.
- [ ] Every "essential" label has an explanation tied to a user-requested feature and minimal collection.
- [ ] Multi-purpose tools are separated in processing; essential exemptions are not used to cover analytics/marketing.
- [ ] Consent, notice, legal basis, and exemption requirements have been evaluated per applicable region.
- [ ] Technologies requiring prior consent do not run without a valid choice or when rejected.
- [ ] Users can change choices; reject/accept states are enforced consistently and are time-bounded.
- [ ] Tested cookies, storage, network, SDKs, iframes, Tag Manager, and server-side paths on the live implementation.
- [ ] Mechanisms exist for stopping tracking, cleaning controllable identifiers, and managing recipient requests.
- [ ] Retention limits, recipients, access rights, privacy request handling, and governance ownership are documented.
- [ ] Changes to purpose, technology, or vendors trigger inventory review and re-testing.

**Takeaway:** "essential" is a conclusion **by purpose, functionality, and context**, not a fixed property of a cookie or SDK. Proper classification enables a website to preserve essential features users request, while ensuring additional analytics and tracking activities remain transparent, controlled, and deployed in line with privacy.

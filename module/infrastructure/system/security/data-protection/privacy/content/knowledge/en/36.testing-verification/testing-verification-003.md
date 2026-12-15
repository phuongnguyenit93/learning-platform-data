# Testing notice and choice in privacy protection

> **Chapter:** Testing and Verification  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy throughout the entire personal data lifecycle, from purpose specification, collection reduction, transparency notices, and exercising data subject rights to Privacy by Design, sharing governance, retention, deletion, and privacy impact assessments.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **privacy notice**, **consent**, **optional preference**, and **data subject rights requests**.
2. Build test criteria to verify **notice content, timing of display, comprehensibility, accessibility, and consistency with actual processing**.
3. Test the choice lifecycle: **undecided, granted, denied, per-purpose consent, modified, withdrawn, and expired**.
4. Prove that choices take effect across **applications, APIs, backend systems, background jobs, and third-party services**, rather than merely flipping a UI toggle.
5. Design tests for tricky cases: unauthenticated users, multiple devices, version mismatches, network loss, sync failures, children, and changes in processing purpose.
6. Collect auditable QA evidence **without leaking personal information** via logs, screenshots, or HAR files.

## 2. Notice and choice are related but distinct aspects

A **privacy notice** helps users understand what data the organization processes, why, on what basis, with whom it is shared, how long it is kept, how to exercise rights, and how to contact the organization, per applicable obligations. **Choice** is the user's ability to decide or express a preference regarding a processing activity designed around it—for example, allowing an optional purpose or opting out of a data use.

Not every processing activity relies on **consent**. Across different systems and jurisdictions, some activities rely on other legal bases. Therefore:

- Do not assume every processing operation needs an "Agree" button.
- Do not treat a user reading a notice as proof that they consented.
- Do not treat OS-granted camera/location permissions as consent for all subsequent processing and sharing purposes.
- Do not treat a UI preference as a veto over every mandatory processing obligation; distinguish offered choices from applicable legal requirements.
- Do not design a notice to **conceal** processing that already started earlier.

**Testing goal:** both what *the user is told* and what *the system actually executes* must align, under that individual's exact version, purpose, and conditions.

### 2.1. Illustrative distinctions

| Interface | What is the user led to understand? | What must be tested |
|---|---|---|
| Notice during account sign-up | Why the app needs email, who receives data, and how long it is retained | Is the right notice version shown or linked prior to the appropriate moment? Does content reflect actual flows? |
| Choice to receive marketing emails | Whether optional promotional content can be allowed or declined | Is refusal persisted and enforced in the email-sending system? |
| Phone location permission | The OS lets the app use location APIs within a defined scope | Is location processed solely for the explained purpose or also fed into analytics? |
| Privacy settings page | Relevant choices can be viewed and changed | Are currently effective choices accurately reflected and enforced upon change? |
| Data deletion request | User asks the organization to handle data under applicable rights | Is there an authenticated workflow respecting deadlines and valid exceptions, not just flipping a toggle? |

## 3. Creating a "purpose — data — notice — choice — systems" inventory

Before testing the UI, you must know the **actual behavior the UI represents**. A mapping table is the foundation of the test plan.

| Purpose | Data | Where is the notice? | Choice/condition | Where it must be enforced |
|---|---|---|---|---|
| Account operations | Email, account ID, necessary access history | At sign-up and privacy policy | Under the defined processing basis; do not assume dependence on marketing consent | Identity, profile, security logs |
| Optional analytics | Interaction events, analytics ID | Banner/settings or contextual notice | Per appropriate choice when the mechanism requires consent | SDK, web/mobile, collector, backend |
| Optional marketing | Email/phone, marketing segment | Sign-up form/settings | Allow, deny, withdraw per applicable rules | CRM, email/SMS provider, campaign jobs |
| Geolocation for store finder | Approximate location or user-selected point | Just before using the feature | OS permission and purpose-bound processing conditions | Mobile app, maps API, cache |
| Profile sharing with partners | Specified data fields and recipients | Contextual notice and policy | Decision/approval per legal basis and feature | Export API, background jobs, recipient access |
| Service notifications | Necessary contact channel | Account workflow and notice | Distinguish service-essential notices from ads | Notification service, provider |

The inventory must assign an **owner** to each purpose. If QA cannot identify which SDKs or jobs belong to which purpose, it cannot conclude that choices are fully enforced.

### 3.1. Questioning proportionality

A notice can be word-complete yet describe overly broad collection. Privacy testing does not merely verify **"this sentence exists in text"**; it also flags issues when purposes, data, or sharing conflict with collection reduction and Privacy by Design.

## 4. Testing notice content quality

A notice must be evaluated for **accuracy, completeness, and comprehensibility**. The table below is a reference testing framework; mandatory legal items depend on jurisdiction, organizational role, and processing activities.

| Content area | Tester's question | Example bug |
|---|---|---|
| **Identity/contact point** | Do users know the responsible organization and how to reach it? | Notice template still carries an old company name |
| **Purposes** | Is each purpose specific enough to distinguish? | Says only "improve experience" while actually building ad profiles |
| **Data categories** | Does the notice reflect collected fields and inferred data? | Mentions email but omits location history |
| **Basis/processing conditions** | Are they accurately explained where legally required? | Labels all processing "consented" even when no choice existed |
| **Recipients and sharing** | Are recipient categories and corresponding transfers stated? | New partner SDK receives data while notice stays unupdated |
| **Retention periods** | Are durations or criteria explained per obligations? | Says "kept only as needed" while jobs retain indefinitely |
| **Individual rights** | Are instructions, conditions, and exceptions for exercising rights clear? | Deletion guide page was removed yet notice still links to it |
| **Contextual disclosures** | Are transfers, automated decisions, indirect sources, or complaint rights addressed where required? | Partner-sourced data is left unexplained when law requires disclosure |

**Do not mark PASS** merely because keywords like "privacy," "we value your data," or a working link appear. Compare content against **actual data flows and configuration**.

### 4.1. Avoiding misleading phrasing

Comparing two styles:

~~~text
Vague:
"We may use information to enhance our services."

More specific:
"If you enable Usage Analytics, we collect page-view and product-interaction
events to understand which features are used.
You can turn this off in Privacy Settings."
~~~

The second text is **accurate only if the product actually behaves as described**. If the SDK keeps emitting events after the user disables the option, the test must FAIL despite clear wording.

### 4.2. Testing against appropriate audiences and data

Notices must be understandable to the intended audience, including children when services target them and applicable law requires age-appropriate presentation. For sensitive health or financial information, verify whether a non-expert can understand the recipients, purposes, and consequences.

## 5. Testing notice timing and placement

A notice with accurate content that appears **after data has already been processed** may fail transparency or choice requirements.

Identify specific trigger moments:

1. **First collection:** Users receive required details before or at the appropriate moment per applicable obligations.
2. **Contextual sensitive features:** Before enabling location, uploading contacts, recording audio, or using data for a new purpose.
3. **Purpose or recipient changes:** Content is updated and re-choice/re-assessment mechanisms run when needed.
4. **Returning users:** Can access the current notice and change history or summary if required by design.
5. **Alternate entry points:** Sign-up via web, mobile, SSO, deep links, landing pages, kiosks, embeds, guest checkout.
6. **Indirectly received data:** The system handles notice appropriately under applicable rules and conditions when receiving data from other sources.

### 5.1. Race condition bug example

~~~text
00:00.000 User opens sign-up page
00:00.100 Analytics SDK sends event with identifier
00:00.400 Notice/consent banner renders
00:04.000 User clicks "Decline"
~~~

If analytics is of a type that must wait for choice, the banner appearing at 00:00.400 **does not undo** the event already sent at 00:00.100. Record Network traffic before navigation and test early-running, asynchronous, and background scripts.

### 5.2. Using layered notices

A generally useful pattern is a **concise summary layer at the point of action** plus a **link to the detailed notice**. Test both: does the summary state actual purposes, does the link work, does the full version match, and can users return to their choices?

## 6. Testing choice: define states before writing tests

Choice states should be explicitly modeled rather than using an arbitrary boolean variable.

| State | Illustrative meaning | Behavior to test |
|---|---|---|
| **Undecided** (`undecided`) | No valid/current choice yet for the required purpose | Do not treat as granted; enforce default state per rules and law |
| **Granted** (`granted`) | Valid affirmative act within defined scope | Only corresponding activities activate; no purpose creep |
| **Denied** (`denied`) | Declined or disallowed optional purpose | No activities for that purpose occur contrary to applicable conditions |
| **Withdrawn** (`withdrawn`) | Previously allowed and later revoked | Stop future in-scope processing; handle prior data under separate obligations |
| **Expired/needs re-choice** (`expired`) | Choice record is no longer valid under applicable rules | Do not auto-restore `granted` from an unknown state |
| **Not applicable** (`not_applicable`) | Purpose or choice does not apply to current user context | Avoid misleading toggles or wrong enforcement |

This is an **illustrative technical model**, not a universal legal state machine. Processing grounded on bases other than consent should be modeled separately to avoid forcing a fake "agree" choice the user does not actually have.

### 6.1. Do not bundle all purposes into one choice

If the product offers separate choices for analytics and marketing, the system must store and enforce **each purpose individually**. Accepting analytics must not implicitly turn on remarketing or messaging consent.

### 6.2. Genuine action, not assumed consent

In contexts requiring valid consent, assess the act of choice: is it clear, freely given, specific, informed, and an unambiguous affirmative indication under applicable law? A pre-ticked box, an ambiguous "Continue" button, or page scrolling is not automatically proof of valid consent.

## 7. Testing fairness in choice design

Interface patterns can make a choice exist on paper while remaining hard to use in practice.

| Situation | Defect to detect | Suggested check |
|---|---|---|
| **Easy accept, hard decline** | One-click "Accept all" while declining is buried across multiple layers | Compare discoverability, step count, and clarity of both flows under applicable rules |
| **Optional purposes enabled by default** | Checkboxes/toggles pre-selected without a valid basis | Test clean session; inspect default state and actually transmitted data |
| **Missing decline button** | Shows only "Agree" or "Continue" | Verify all options required by design and applicable law are present |
| **Pressuring messaging** | "You harm your experience if you decline" | Review misleading, fear-inducing, or unduly pressuring wording |
| **Changing mind harder than agreeing** | Cannot reopen settings or withdrawal flow is overly complex | Measure discoverability, time, and steps to withdraw; verify technical effect |
| **Fake toggle** | UI changes while backend/SDK state stays unchanged | Inspect requests, background jobs, and vendor side |
| **Bundled purposes** | Subscribing to a newsletter triggers sharing with ad partners | Test separate choices and corresponding data flows |
| **Unclear labels** | "Advanced optimization" hides profiling or marketing | Test comprehensibility and compare text against actual purposes |

**Note:** Legal criteria on button placement, presentation, consent conditions, and parity between actions vary. QA must use criteria defined by privacy/legal for each market rather than declaring a UI pattern globally compliant.

## 8. Technical flow from choice to processing behavior

A multi-component system must ensure **user intent is transmitted, persisted, and enforced consistently**.

~~~mermaid
flowchart TD
    A["User views notice and chooses per purpose"] --> B["UI validates choice and gives clear feedback"]
    B --> C["API persists record with scope, version, and timestamp"]
    C --> D["Authoritative choice state store"]
    D --> E["Web/mobile app and optional SDKs"]
    D --> F["Backend/APIs and background jobs"]
    D --> G["Notification, CRM, and approved partners"]
    E --> H["Collect/send data matching choice"]
    F --> H
    G --> H
    H --> I["Minimal event audit, no excess PII logged"]
    D --> J["User edits, withdraws, or state expires"]
    J --> K["Propagate change, disable corresponding tasks"]
    K --> E
    K --> F
    K --> G
~~~

The **authoritative source of truth** must be clearly defined in design. Storing a variable solely in `localStorage` is insufficient to govern scheduled server-side jobs or email providers that already received lists. Conversely, checking only a backend table is insufficient to prove on-device SDKs stopped firing events.

### 8.1. Points to test

1. **UI:** Displayed state reflects the effective state, not merely the most recent click.
2. **API:** Modification rights belong strictly to the right account/subject, purpose, and version.
3. **Storage:** Records enable decision traceability without storing excess information.
4. **SDK/client:** Do not initialize or invoke optional capabilities before valid conditions hold.
5. **Backend/queues:** Check choice at execution time, not solely at enqueue time.
6. **Third parties:** Propagate preference updates and stop/block workflows to relevant vendors.
7. **Session and device switches:** Sync rules are clear, with no leakage of another account's choices or data.

### 8.2. Minimizing consent evidence

Evidence may need to be retained to prove a choice was made. However, records **do not need** precise IP addresses, full user-agent strings, or private form contents if those fields are unnecessary for the purpose and obligations.

Illustrative structure:

~~~json
{
  "preference_record_id": "pref-demo-001",
  "purpose": "analytics",
  "state": "denied",
  "notice_version": "privacy-2026-11",
  "choice_ui_version": "settings-v3",
  "occurred_at_utc": "2026-11-30T09:30:00Z",
  "source": "web-settings",
  "actor_reference": "internal-restricted-ref"
}
~~~

This is not a mandatory legal data model. `actor_reference` may still link to a real person; enforce access control, retention limits, and rights workflows where applicable.

## 9. Core test matrix for notice and choice

| Test ID | State and action | Key expectation |
|---|---|---|
| **N-01** | New user opens collection flow for first time | Timely notice in right version, working links, content matches data sources |
| **N-02** | User enters via deep link/SSO/mobile | Required notice is not bypassed by alternate entry points |
| **N-03** | Language switch, zoom, screen reader | Content and choices are understandable, discoverable, and operable via assistive tech |
| **N-04** | New purpose or vendor added | Notice and choices are assessed/updated before using data in the new way |
| **C-01** | Clean session, undecided | Optional activities requiring prior choice are not auto-permitted |
| **C-02** | Decline all optional purposes | UI, API, SDKs, and backend all enforce denial |
| **C-03** | Grant analytics only, decline marketing | Analytics may run within permitted scope; marketing is not implicitly enabled |
| **C-04** | Grant then change choice | Effective state updates consistently; no further sends for disabled purpose |
| **C-05** | Withdraw while jobs are pending | No new events sent contrary to effective state post-revocation; prior data handled separately |
| **C-06** | Reload, new tab, or switch accounts | Old choices do not resurrect improperly or leak across users |
| **C-07** | Corrupted/expired choice payload | Parser errors or missing data never default to granted |
| **C-08** | Save API fails, network drops | No fake "saved successfully"; optional processing stays off without valid effective state |
| **C-09** | Access another account's preference endpoint | Server denies unauthorized preference reads/writes |
| **C-10** | Vendor processing and server-side forwarding | Choice conditions enforced across every transmission point |
| **R-01** | User looks for "Privacy Settings" | Can find and use an appropriate change/withdrawal flow |
| **R-02** | User requests data deletion | Routed to dedicated data rights workflow; turning off consent is not treated as deletion |

This matrix is a **starting framework**. Real tests must incorporate product types, regions, versions, purposes, and relevant user groups.

## 10. Scenario 1 — Timely, complete, non-misleading notice

**Scenario:** A recruiting app collects CVs, email, phone number, and allows enabling personalized job recommendations.

**Test steps:**

1. Open the sign-up flow in a clean browser context with no prior data or choices.
2. Monitor when the app writes profiles, invokes SDKs, and sends requests.
3. Inspect the notice and contextual explanation at CV upload: primary purposes, relevant recipients, retention, and how to exercise rights under applicable law.
4. Check whether personalized recommendations are described **separately** if that is a distinct optional purpose.
5. Choose not to enable personalization and finish profile creation per feature conditions.
6. Verify CV data is not fed into the optional personalization pipeline contrary to the set choice.
7. Cross-check notice text against data-flow diagrams, endpoints, background jobs, and CV-processing vendors.

**PASS** only if content, timing, and actual behavior match. **FAIL** if an SDK already sent the CV or analytics profile before the corresponding processing condition was met, even if the notice banner displays properly afterward.

### 10.1. Updating wording does not automatically mean forcing everyone to re-consent

Fixing a typo may differ from adding a new purpose or changing recipients. Rules requiring fresh choice should depend on the **materiality of the change and applicable obligations**, not merely incrementing a notice version number.

## 11. Scenario 2 — Denial, granular choice, and withdrawal

**Scenario:** A content platform offers optional analytics and email marketing groups.

### 11.1. Before choice

- Use a clean session; record Network before navigation and inspect local/session storage per feature.
- Do not click the banner; perform basic interactions.
- Verify activities requiring prior choice do not execute automatically.
- Do not confuse essential asset requests with optional behavioral tracking: inspect host, payload, and purpose.

### 11.2. Denial and verification

- Select **"Decline"** on the UI.
- Verify persisted backend state and evidence records per policy.
- Reload, navigate, and check whether blocked SDKs or optional jobs still run.
- Verify essential features continue working; do not assume service lockout is valid just because a user opts out of marketing.

### 11.3. Partial selection

- Grant analytics only; keep marketing declined.
- Verify legitimate analytics events are permitted while ad-CRM list sync and marketing emails remain off.
- Reverse the selections if the UI allows, verifying proper enforcement per purpose.

### 11.4. Withdrawal

- Start with granted choice, generate synthetic events, and verify in-scope processing.
- Open settings and **withdraw** that purpose.
- Trigger more interactions; confirm no new processing violates the withdrawn state.
- Test previously queued events, retries, sleeping tabs, and offline/online transitions.
- Verify handling of **data collected before withdrawal** under separate workflows and applicable obligations.

**Important distinction:** Under consent-based legal frameworks, withdrawing consent typically affects future processing based on consent, without retroactively rendering prior lawful processing unlawful or automatically requiring immediate erasure of all records. Deletion rights, mandatory retention, and other obligations must be evaluated separately.

## 12. Scenario 3 — Network failures, sync lag, and stale choices

One of the hardest bugs to spot is **UI showing declined while backend or vendors still run on the prior value**.

### 12.1. Mandatory edge cases

| Situation | Common defect | Acceptance criterion |
|---|---|---|
| Network drops on clicking "Save" | Toggle flips and shows "Success" though server never received it | UI distinguishes saving, saved, and error; grants no extra permission beyond effective state |
| Two tabs change choices nearly simultaneously | Stale tab overwrites newer choice | Versioning/ordering consistency policy exists; no unexpected consent restoration |
| Two devices on same account | Device A withdraws, B keeps running SDK | Sync rules defined; effective timing and latency bounds tested |
| Backend queues sends | Send command queued while granted, executes after withdrawal | Worker re-checks processing conditions at execution time per policy, not stale snapshot |
| Malformed preference payload | Parse error returns `true` or accepts all | Safe fail-closed default applied and handled per product rules |
| Notice updated | Old purpose acceptance reused for new purpose | Requires re-evaluation of new decision; no silent scope expansion |
| User logs out | Cached preference carries over to next account | No cross-user leakage of data or state |
| Vendor fails to acknowledge update | UI assumes everything stopped completely | Monitoring, retry, reconciliation, and pre-confirmation throttling per design |

### 12.2. Define "effective state" clearly

One design stores choices in an authoritative system and propagates them downstream; however, **"saved," "synced," and "effective at vendor"** states may differ. The UI must not promise processing stopped everywhere instantly if architecture cannot support it.

Organizations must define and test effective timing aligned with legal obligations, never using unbounded technical lag to justify post-withdrawal processing.

## 13. Modeling choice rights in APIs

The pattern below illustrates **not treating missing values as permitted**. It applies only to optional purposes requiring a `granted` state, not as a replacement for legal-basis logic.

~~~ts
type PreferenceState = "undecided" | "granted" | "denied" | "withdrawn";

type Purpose = "analytics" | "marketing";

type StoredChoice = {
  actorId: string;               // Exists only within authorized components
  purpose: Purpose;
  state: PreferenceState;
  noticeVersion: string;
  revision: number;              // Prevents stale requests from overwriting newer state
  updatedAt: string;
};

function canRunOptionalPurpose(
  purpose: Purpose,
  choices: Partial<Record<Purpose, StoredChoice>>,
  expectedNoticeVersion: string
): boolean {
  const choice = choices[purpose];
  if (!choice) return false;

  // Verify purpose, state, and applicable notice version scope.
  return (
    choice.purpose === purpose &&
    choice.state === "granted" &&
    choice.noticeVersion === expectedNoticeVersion
  );
}

// Example: without a current decision, marketing does not initialize.
const allowed = canRunOptionalPurpose("marketing", {}, "privacy-2026-11");
// allowed === false
~~~

**Limitations of the example:**

- Exact version equality is just an illustrative policy; not every wording tweak invalidates prior consent, and string versions alone cannot determine legal scope.
- User authentication, preference-edit authorization, tenant isolation, runtime validation, and atomic transactions are required.
- `revision` must be enforced on the backend—e.g., via version checks or atomic conditional updates—to block stale requests from overwriting newer choices.
- Workers and vendors must be verified against actual processing rules, not merely browser state.
- Do not log `actorId`, tokens, or full choice objects into unnecessary access logs.

### 13.1. Worker-side gate

A marketing job queued before withdrawal must not send merely because the stale message carries `marketingAllowed: true`. Workers should fetch or verify the **latest appropriate effective state** right before executing sensitive actions. On check failure, apply a safe failure policy and sensible retries rather than "retrying with stale consent."

## 14. Automated testing with Playwright

Automated tests catch regressions when banners change, sign-up flows evolve, SDKs are added, or preference centers are edited. Below is a **TypeScript example for a fictional test environment**; real apps need matching selectors/endpoints and completion signals.

~~~ts
import { test, expect } from "@playwright/test";

test("marketing denial is persisted and enforced", async ({ browser }) => {
  const context = await browser.newContext({
    storageState: { cookies: [], origins: [] },
  });
  const page = await context.newPage();

  // Capture traffic before page load.
  const optionalRequests: string[] = [];
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (url.hostname === "ads.vendor.example") {
      optionalRequests.push(url.pathname);
    }
  });

  await page.goto("http://localhost:3000/privacy-settings");
  await expect(page.getByRole("heading", { name: /privacy/i }))
    .toBeVisible();

  // Assumes test environment provides test account and contract API.
  const save = page.waitForResponse(
    (response) =>
      response.url().includes("/api/preferences/marketing") &&
      response.request().method() === "PUT"
  );

  await page.getByTestId("marketing-deny").click();
  const result = await save;

  expect(result.ok()).toBeTruthy();
  expect(result.request().postDataJSON()).toMatchObject({
    state: "denied"
  });

  // App marker reflects acknowledged effective state,
  // not just a visual toggle color change.
  await expect(page.getByTestId("marketing-effective-state"))
    .toHaveText("denied");

  // Trigger simulated test jobs per design
  // and wait for completion signal before asserting zero requests.
  await page.getByTestId("test-activity-trigger").click();
  await expect(page.getByTestId("test-activity-complete")).toBeVisible();

  expect(optionalRequests).toEqual([]);
  await context.close();
});
~~~

### 14.1. Why this test alone is not enough

This illustrative snippet does not cover:

- Requests from service workers, iframes, or backend jobs invisible to the main page's `page.on("request")`.
- Marketing data sent to a first-party endpoint and forwarded to a vendor.
- User data/device IDs sent to an uninventoried host.
- Processing inside a separate mobile app or another device.
- Queued email/SMS schedules or lists already exported to partners.
- Invalid consent obtained via default options or defective notice text.

Therefore combine UI, API, backend, recipient-list, decision-storage, and actual-transmission tests using synthetic test accounts and data.

## 15. Testing accessibility, language, and special user groups

Transparency notices only work if the target reader **can read, understand, and act upon them**.

### 15.1. Accessibility

Verify:

- Full keyboard navigation; logical focus order, no keyboard traps inside banners.
- "Accept," "Decline," and "Customize" buttons have clear accessible names and do not rely solely on color.
- Screen readers announce labels, checkbox/toggle states, and save success/failure messages accurately.
- Under zoom, text is not clipped and buttons do not fall outside reachable areas.
- Contrast ratios, touch/click target sizes, and error messages meet the accessibility standard adopted by the product.
- No countdown timers or pressuring animations that prevent users from weighing their choices.

**WCAG** provides accessibility criteria for web content, but WCAG compliance does not automatically ensure choices meet all legal consent conditions. Verify both dimensions.

### 15.2. Multilingual and regional rules

- Decline buttons do not vanish due to longer translated strings.
- Avoid machine translations that merge two distinct purposes into one.
- Notices linked from email, mobile, and web match the user's language/version.
- When regional configurations exist, test distinct flows per **actual regulation and product**, never assuming one global UI fits all.
- Record test timestamps and region profiles; do not infer governing law solely from staging IP geolocation.

### 15.3. Children and representatives

When a product processes children's data, establish who may make choices under applicable regulations, how authority is verified, age-appropriate explanations, and transition flows when guardianship changes. **Never apply a universal age threshold** or assume every adult in a family group holds decision authority for a child.

## 16. Testing notices when purposes, recipients, or lifecycles change

A choice made at time T is meaningful only within the **scope of purposes and disclosures at time T**. Material changes must be caught in the release process.

### 16.1. Changes triggering re-verification

- Adding an advertising purpose using data originally collected solely for customer support.
- Moving data from on-device processing to cloud recognition or AI services.
- Extending retention from days to months.
- Sharing with a new vendor or expanding data fields sent to partners.
- Adding processing of children's, health, financial, or fine-grained behavioral/location data.
- Adding automated decision-making or new inferred attributes.
- Changing workflows for deletion, access, objection, or withdrawal rights.

When changes are detected, QA checks: **notice text**, **data map**, **relevant legal basis/choices**, **backend processing gates**, **deletion/retention workflows**, **DPIA/PIA** where needed, and **release evidence**.

### 16.2. Withdrawal does not replace deletion workflows

If an app turns off marketing, transaction records retained under another obligation may still require protection and bounded retention. Conversely, marketing-specific data may require appropriate lifecycle handling: stopping use, erasing, restricting, or retaining a minimal suppression record to honor opt-outs and other duties. Never promise "all data deleted" just because a toggle is off.

## 17. Test evidence and auditability

Tests should generate reports sufficient for another team to **reproduce conclusions without viewing raw PII**.

Sample log:

~~~yaml
test_id: PRIV-CHOICE-REVOCATION-07
build: "staging-2026.11-example"
platform: "web / browser-version-recorded"
region_profile: "test-market-X"
subject: "synthetic-test-account"
notice_version: "privacy-2026-11"
purpose: "marketing"
initial_state: "granted"
action: "withdraw"
expected:
  - "UI displays withdrawn"
  - "Backend stores effective state and revision"
  - "No later marketing jobs sent under withdrawn state"
  - "Vendor update path verified or exception documented"
observed:
  ui: "PASS"
  backend: "PASS"
  vendor: "NOT_VERIFIED"
result: "NEEDS_INVESTIGATION"
evidence_refs:
  - "restricted://qa/choice-07-ui-redacted"
  - "restricted://qa/choice-07-backend-synthetic"
owner_role: "Privacy QA"
~~~

In this example, **overall PASS cannot be recorded** while the vendor sync path remains unverified. `NOT_VERIFIED` must remain intact rather than being turned into `PASS` by assumption.

### 17.1. Avoiding leaks inside QA itself

- Use synthetic test accounts, emails, and phone numbers belonging to no real person.
- When saving HARs, traces, videos, or screenshots, strip unnecessary tokens, cookies, emails, and personal data.
- Never use real passwords/OTPs as test strings pushed into public tickets.
- Restrict evidence repository permissions, retention duration, and export handling.
- If a system must test on real data under approved conditions, apply a dedicated governed process rather than treating it as ordinary test data.

### 17.2. Distinguishing observations from conclusions

Properly scoped statement:

> "No advertising requests observed during 30 seconds post-withdrawal across three tested pages; backend forwarding not yet verified."

Do not write:

> "The user is completely untracked across every system."

Conclusions must state the **observation window, states, tools, recipients, and untested areas**.

## 18. Acceptance criteria and escalation on failure

Some defects directly undermine data control and require priority remediation before release.

| Illustrative internal severity | Example finding | Appropriate response |
|---|---|---|
| **Critical** | Sensitive data shared for an optional purpose despite user refusal; API allows modifying another account's choices | Halt affected processing flow, investigate and fix before rollout; escalate to privacy/security |
| **High** | Withdrawal has no effect on backend or provider; parser error defaults to granted | Block affected release scope, fix sync, and run regression tests |
| **Medium** | Notice omits new recipient description, translation misstates purpose, data rights link broken | Assess impact with privacy/legal, fix before defined milestone |
| **Lower** | Formatting flaw that neither drops information nor impairs choice ability | Remediate per workflow with re-test evidence |

This is an **illustrative technical triage scale**, not a legal standard; real severity depends on affected subjects, data categories, scale, jurisdiction, and potential harm. Real defects may also require incident response or breach notification assessments under applicable law.

### 18.1. Finding resolution workflow

1. Document initial choice state and reproduction steps.
2. Identify the offending notice/version, data flow, SDK, API, or worker.
3. Determine which data was sent, since when, to whom, and potential scope of impact.
4. Fix root cause at the source and execution path, not just button styling.
5. Coordinate with privacy, security, and legal teams as needed.
6. Add regression tests and check analogous channels (web/mobile/jobs/vendors).
7. Save minimized evidence and update processing maps/DPIA on material changes.

## 19. Capstone scenario: privacy settings in a learning app

**Fictional context:** A learning app sends study reminders, feature-improvement analytics, and course promotions. Users may be adults or children depending on service configuration. The "Privacy" page has three toggles, yet the analytics SDK fires before settings load; the email marketing system keeps stale choice state in its queue.

### 19.1. Defects to identify

- **"Usage Analytics"** toggle displays off by default while the SDK already fires events.
- Turning off marketing on web fails to sync to the email-sending worker.
- Notice may bundle essential study reminders and course promotions under one purpose.
- If children are present, the system lacks clear rules for age/representative rights and choices.
- Analytics vendor may receive stable account identifiers outside declared purposes.
- Privacy notice text may fail to match actual data and partners.

### 19.2. Designing remediation tests

**Step 1 — Inventory:** List purposes, SDKs, events, email providers, transmitted fields, and processing bases, with an owner per branch.

**Step 2 — Notice:** Review copy by audience, at sign-up, and in-feature; verify study reminders stay distinct from promotions and check children's rights under applicable law.

**Step 3 — Initial state:** Use a fresh synthetic account; verify SDK collects no optional data before permitted conditions hold.

**Step 4 — Per-purpose choice:** Enable analytics without marketing; verify email jobs neither receive nor send promotions contrary to state.

**Step 5 — Withdrawal:** Starting from enabled marketing, disable on web while a job is queued; verify worker checks effective state and confirm backend/provider state.

**Step 6 — Accessibility and multi-device:** Test browser/mobile, languages, keyboard navigation, screen readers, and account switches.

**Step 7 — Prior data:** Verify workflows for stopping usage and appropriate retention/deletion; never equate toggling off with erasing history.

**Step 8 — Sign-off:** Save low-PII evidence, update DPIA/PIA if needed, and block release of components with critical defects.

### 19.3. Expected outcome

Users know **what they are choosing**, can change choices easily, and choices take effect **across every relevant processing point**. QA reports PASS separately for notice, UI, API, client SDK, background jobs, vendors, and data lifecycle—never letting one button click represent the entire system.

## 20. Hands-on exercises

### Exercise A — Notice appears after processing

A webpage sends an analytics request with a device ID on load, while the consent banner appears two seconds later.

**Question:** How should this be evaluated, and what evidence must be collected?

**Hint:** Identify the specific purpose/processing basis, capture Network from initial load, and compare payload/SDK against prior-choice requirements. Do not conclude compliance merely because the banner rendered or fail solely because a vendor host appeared without checking payload/purpose.

### Exercise B — Toggle disabled yet job still sends

A user disables marketing at 10:00; a previously scheduled campaign sends an email at 10:05.

**Question:** What must be tested across backend, queue, and recipients?

**Hint:** Check state at execution time, event ordering, sync mechanism, job permissions, vendor state, and valid exceptions; test using synthetic emails.

### Exercise C — Policy change

A product previously disclosed internal statistics, while the new release sends a stable identifier to an ad provider.

**Question:** Is incrementing the notice version number sufficient?

**Hint:** Re-evaluate purpose, legal basis and related choices, recipients, transmitted fields, DPIA/PIA, technical flow testing, and handling of previously stored data.

### Exercise D — Guardian account

Someone added to a "family group" can turn on location tracking for a child; the system does not verify guardianship authority.

**Question:** Does the defect lie in notice content, choice mechanics, or access control?

**Hint:** Potentially all three: how children/representatives are informed; who holds authority to choose; whether backend verifies relationships and child-protection safeguards. Never assume any family-group account holds full authority.

## 21. Pre-PASS verification checklist

- [ ] Inventory exists covering **purposes, data, recipients, systems**, and how choices apply.
- [ ] Notice content reflects actual processing, avoiding generic promises in place of required details.
- [ ] Display timing verified before or at appropriate moments, including alternate entry paths and background processing.
- [ ] Tested undecided, denied, per-purpose granted, modified, and withdrawn states.
- [ ] OS permissions or reading a notice are not treated as blanket consent for all purposes.
- [ ] Actual behavior tested across client, API, SDKs, backend, queues, and relevant partners.
- [ ] Tested network drops, choice overwrites, reloads, multiple tabs, multiple devices, and account switches where relevant.
- [ ] Parse errors or expiration never silently default to granted.
- [ ] Process and evidence exist for handling previously collected data separately from halting future processing.
- [ ] Tested accessibility, languages, and special-protection user groups where applicable.
- [ ] Reviewed for absence of coercion, deceptive buttons, bundled purposes, or unduly difficult withdrawal flows.
- [ ] Update mechanism exists when purposes, vendors, data, notices, or choice conditions change.
- [ ] Access control governs viewing/editing choices; unauthorized modifications are rejected.
- [ ] QA evidence contains no unnecessary PII/tokens; access permissions and retention are defined.
- [ ] Results clearly state test scope, unverified areas, and escalations needed.
- [ ] Defects have regression tests and are not "fixed" merely via UI tweaks.
- [ ] Privacy/legal confirmed criteria against applicable laws and regions where required.
- [ ] Release decisions rest on verified controls, not promises to fix later.

## 22. Key takeaways

**Testing notice and choice verifies the link between what is explained, what the user decides, and what data processing actually does.** Notices must be accurate, understandable, and timely; choices must be clear, purpose-specific, changeable/withdrawable where applicable, and enforced across every connected system.

Reliable verification never stops at a UI button. It inspects **APIs, SDKs, background jobs, recipients, stored data, user permissions, and evidence limitations**. This approach directly connects testing to Privacy by Design, minimization, transparency, subject rights, sharing controls, retention, deletion, and privacy impact assessments in the SECURITY_DATA_PROTECTION_PRIVACY module.

### Reference materials for further reading

- **GDPR — Regulation (EU) 2016/679:** Article 5 (principles), Article 7 (conditions for consent, including withdrawal), Articles 12–14 (transparency and information), Article 21 (right to object), Article 25 (by design and by default). https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **EDPB — Guidelines 05/2020 on consent under Regulation 2016/679:** guidance on consent conditions and practical evaluation. https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-052020-consent-under-regulation-2016679_en
- **W3C — Web Content Accessibility Guidelines (WCAG) 2.2:** accessibility criteria for web interfaces. https://www.w3.org/TR/WCAG22/
- **Chrome DevTools — Network panel:** inspecting browser requests and actually transmitted payloads. https://developer.chrome.com/docs/devtools/network/
- **Playwright — Testing and network:** automated UI testing and network behavior observation. https://playwright.dev/docs/intro
- **NIST Privacy Framework:** privacy risk governance across the data lifecycle. https://www.nist.gov/privacy-framework

This document guides testing methodology and does not replace legal counsel. Notice obligations, consent conditions, and choice rights must be determined according to purpose, processing type, jurisdiction, and current applicable laws.

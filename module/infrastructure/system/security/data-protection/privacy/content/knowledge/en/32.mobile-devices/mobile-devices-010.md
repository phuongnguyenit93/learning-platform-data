# Cross-Platform Privacy Testing

> **Chapter:** Mobile Applications and Devices  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification, data minimization, transparent notice, and data subject rights to Privacy by Design, sharing management, retention, deletion, and privacy impact assessment.

## Learning Objectives

After this lesson, learners will be able to:

1. Build a **cross-platform privacy verification workflow** for Android, iOS/iPadOS, and variants such as hybrid apps, WebViews, or sensor-equipped devices.
2. Reconcile data actually accessed and transmitted by apps/SDKs against stated purposes, notices, user choices, OS permissions, and app store disclosures.
3. Design a **permission-state test matrix** covering first launch, grant, denial, limited permission, revocation, background execution, logout, and uninstall.
4. Detect personal data leaks across networks, crash logs, analytics, backups, clipboards, notifications, deep links, and third-party libraries.
5. Document evidence, classify findings, coordinate fixes, and sign off on Privacy by Design across the entire data lifecycle.

## 1. What Does "Cross-Platform Privacy Testing" Mean?

Mobile apps commonly ship on both **iOS/iPadOS** and **Android**, yet the same feature may collect data differently across OSes, OS versions, SDKs, manufacturers, login states, and permission models. Passing a test that "the permission prompt appeared" does not prove the app protects privacy.

For example, a store-locator app wants location access. On one device, the user grants only approximate location; on another, "while using the app"; on a third, they deny. If a map SDK still sends precise coordinates or device identifiers to a partner when the user chose limited access, the feature fails privacy requirements despite having a permission explainer screen.

Privacy testing is **verifying actual data processing behavior** on each platform and comparing it against:

- **Business purpose:** what info is collected to deliver which feature?
- **Minimum data:** can the task work with coarser data or on-device processing?
- **Transparency and choice:** how are explanations, OS permissions, processing bases, consent, or other choices applied?
- **Data flow:** where does data sit in memory, local storage, backends, or vendors?
- **Data subject rights:** how are access, rectification, export, deletion, withdrawal, or restriction executed?
- **Lifecycle:** how long does data persist in caches, backups, old devices, queues, logs, and recipients?

**OS permissions are only one technical control layer.** A user granting camera or location access does not automatically permit using that data for behavioral analytics, advertising, or secondary sharing. Identifying an appropriate processing basis depends on context and applicable law.

## 2. Map Data Flows Before Opening Test Devices

An inventory of permissions and data is more useful than a list of "which screens show popups":

| Data or Source | Example Valid Purpose | Sources and Recipients to Inspect | Common Risks |
| --- | --- | --- | --- |
| Location | Suggest nearest pickup points | GPS/network location, maps, backend, analytics | Sending precise coords when rough region suffices; background tracking |
| Photos and video | Select profile photo or attach receipt | Camera, photo library, image SDKs, cloud storage | Scanning full library when one file suffices; leaking EXIF metadata |
| Microphone | Send voice message | Recording APIs, storage, speech-recognition vendors | Recording outside user expectations; transferring audio to partners |
| Contacts | Invite acquaintances via user pick | System contacts, invite backend, messaging service | Syncing full address book when selecting one contact suffices |
| Camera | Scan QR codes or documents | Camera, OCR, analytics/crash SDKs | Capturing faces, IDs, photos, or frames beyond purpose |
| Device and advertising IDs | Fraud prevention, quality metrics, ads | App SDKs, ad platforms, analytics services | Persistent tracking across sessions/apps or collecting IDs despite opt-out |
| Push tokens and notifications | Deliver order status | Push provider, backend, lock screen | Token bound to wrong account; sensitive content shown on lock screen |
| Health / sensor data | Track physical activity | Sensors, health platforms, linked SDKs | Over-collecting sensitive info; cross-purpose sharing |
| Local files, caches, logs | Performance / crash recovery | Keychain/Keystore, databases, filesystem, backups | Plaintext in logs, thumbnails, caches, and unintended backups |

**Indirect identifiers must also be checked:** user IDs, installation IDs, push tokens, cookies, IPs, advertising IDs, device models, usage timestamps, and signal combinations that create device fingerprints. A hashed or tokenized ID can still be personal data if used to link to an individual.

### 2.1. Draw Data Flow Diagrams

~~~mermaid
flowchart LR
    U["User"] --> OS["OS Permissions<br/>and App Choices"]
    OS --> APP["Android / iOS App"]
    APP --> LOCAL[("On-Device Storage<br/>cache / DB / secure storage")]
    APP -->|"HTTPS / API"| BACK["Backend"]
    APP -->|"SDK / event / request"| VENDOR["Analytics / crash / maps / push"]
    BACK --> STORE[("DB / logs / backups")]
    BACK --> PARTNER["Processing Partners"]
    VENDOR --> VSTORE[("Vendor Stores and<br/>Sub-processors")]
~~~

Create this diagram separately for each critical flow (location, photos, auth, analytics, customer support...). For every arrow, document **data fields, purpose, receiving system, transmission trigger, processing basis, storage location, retention, access rights, and deletion method**. Where platforms use different SDKs, reflect those differences.

## 3. Platform-Specific Checkpoints on iOS/iPadOS and Android

Operating systems evolve APIs and permission models across versions. The table below outlines **control areas to verify**, not a replacement for official platform docs matching supported product versions.

| Topic | iOS / iPadOS | Android | Common Acceptance Questions |
| --- | --- | --- | --- |
| Permission purpose declarations | Usage description strings in `Info.plist` (e.g., camera, location) | Manifest declarations in `AndroidManifest.xml`; runtime requests for applicable groups | Are explanations accurate, clear, and consistent with real behavior? |
| Location | While-in-use, one-time, reduced accuracy, and background behavior per config | Approximate/precise, while-in-use, background location per OS version/policy | Does denying or granting approximate truly stop precise coord collection/sending? |
| Photos / Library | System photo picker UIs and limited library access | Photo Picker or content selection mechanisms; media permissions by Android version | Can a single photo be chosen without granting full library read access? |
| Camera and microphone | Permission prompts and system active-sensor indicators | Permission prompts and platform sensor indicators/restrictions | Does capture stop immediately on task completion or permission revocation? |
| Ad tracking | App Tracking Transparency (ATT) for tracking under Apple's definition/rules | Advertising ID, ad preferences, and platform policies by OS/service version | Does declining tracking stop corresponding cross-context identity linking? |
| Store disclosures | App Privacy Details and Privacy Manifest / required-reason API compliance as applicable | Google Play Data safety, permission declarations, and SDK policies | Do disclosures match **all data actually collected/shared**, including SDKs? |
| On-device secret storage | Keychain, Data Protection, and appropriate safeguards | Android Keystore, protected storage, and backup policies | Are tokens/keys kept out of plaintext files, logs, or backups? |
| Background permissions & limits | App states, background limits, lifecycle, and background location configs | Foreground services, background permissions, notification permissions, version rules | Is there unintended collection when the app is not visible? |
| WebView and external links | WKWebView, Universal Links, and bridges if present | WebView, App Links, and JavaScript interfaces if present | Can web/cookies/bridges send PII to external domains or open unvalidated links? |

### 3.1. Differences That Must Not Collapse Into One "Granted" Label

**Location:** "granted" may apply only while in use or at reduced accuracy. Tests must measure both values read locally and data transmitted. If only nearby regional stores are needed, prioritize approximate areas or manual entry.

**Photos:** users may want to pick one invoice photo rather than exposing their whole library. System pickers help restrict access scope, yet the app must still manage the chosen photo responsibly and never silently upload before user confirmation.

**Tracking:** ATT is Apple's mechanism for tracking within its policy scope; it is **not** blanket consent for all personal data processing. Likewise, Android's advertising ID state does not replace legal assessment of purpose, processing basis, and user choice.

**Store disclosures:** App Privacy Details, Privacy Manifests, and Google Play Data safety relate to distinct obligations and scopes. Submitting store forms never proves an SDK stopped collecting data; verify empirically.

## 4. Permission and Choice Test Matrix

Every sensitive data type must be tested **before, during, and after permission grants**, and when users change choices in OS settings.

| State / Scenario | Expected Behavior |
| --- | --- |
| Fresh install, no choice made | Does not access resources or start tracking beyond permitted purposes/bases |
| User hasn't used feature | Does not prompt unrelated permissions at launch if needed only later |
| User taps "Use my location" | Contextual purpose explanation shown, appropriate permission requested, API called only once granted |
| User denies | No workarounds via SDKs or stale caches; manual fallback provided if feature permits |
| User grants limited/approximate | App honors reduced scope; does not escalate to precise/full library unless required |
| User grants one-time/session | Permission not assumed permanent; re-checks current state next time |
| User revokes in Settings | Stops accessing revoked resource and handles pending tasks/queues per policy |
| App backgrounded or terminated | No collection beyond disclosed/permitted scope; limits queues and retries |
| Logout, account switch | Prior account tokens/IDs, caches, and local data never leak to next account |
| Uninstall/reinstall & backup restore | Old data, IDs, and sessions restore per policy; does not unexpectedly extend tracking |
| Network lost then restored | Queue does not transmit expired or disallowed events after preferences changed |
| Device lacks service/hardware | Feature degrades gracefully; does not collect extra data to compensate |

An easily missed scenario: a user enables location once, then turns off permission and logs out while offline. Upon reconnect, a telemetry queue might transmit buffered coordinates. Rules must govern **validity at collection time, send time, retention window, and revocation state**, not merely a UI flag.

### 4.1. Never Coerce Users Into Extra Permissions

If an app only needs a profile photo, never demand full photo library or contacts access. If a user denies location yet can enter an address manually, preserve that manual option. When a permission is genuinely mandatory for a specific feature, clearly explain its scope and how the feature is limited; avoid vague, misleading prompts.

## 5. Cross-Platform Privacy Testing Workflow

### Step 1 — Lock Scope and Processing Purposes

List data flows to test—such as `location.search_nearby`, `profile.photo_upload`, `analytics.screen_view`, and `push.order_status`. For each flow, specify pass criteria and **data forbidden from appearing** in outputs.

### Step 2 — Audit Declarations and App Code

Inspect actual packaged permissions in the build, usage strings, tracking/consent configs, SDK inventory, and SDK versions. Cross-check against privacy policies and App Store/Google Play disclosures for that release.

Do not inspect main source files alone: manifests can be **merged** from libraries; release builds can differ from debug; third-party SDKs can inject services, receivers, permissions, or network endpoints.

### Step 3 — Provision Test Devices and Accounts

Use synthetic data and authorized test devices/environments, including at least one supported iOS/iPadOS and one Android configuration plus major OS/SDK variants. Test fresh installs, upgrades, limited grants, denials, and revocations. Where sensors apply, test hardware-unavailable or sensor-disabled states too.

### Step 4 — Observe **Actual Behavior**

Monitor sensitive read points, network requests, telemetry events, local storage, logs, and SDK-created copies. For TLS traffic, use authorized debug/staging configs to inspect payloads; never strip or weaken production app protections merely to test.

### Step 5 — Verify Rights, Sharing, Retention, and Deletion

Confirm accessed data is bounded, endpoints match approved lists, and no unintended sends occur post-denial/withdrawal. Test logout, account switching, content deletion, account deletion, and backend/vendor handling.

### Step 6 — Record Evidence, Remediate, and Retest

Record OS version, build number, SDK versions, permission state, steps, observed output, impact, and recommendations. Fix at the **emission source or gating condition**, then retest both platforms and related data paths.

~~~mermaid
flowchart TD
    A["Define purpose and data"] --> B["Audit OS permissions,<br/>store disclosures, and SDKs"]
    B --> C["Run device, account,<br/>and permission matrix"]
    C --> D["Observe network, storage,<br/>logs, background, recipients"]
    D --> E{"Matches purpose<br/>and choices?"}
    E -->|"No"| F["Log finding and fix at<br/>collection/send/storage point"]
    F --> C
    E -->|"Yes"| G["Archive sign-off evidence<br/>and monitor changes"]
~~~

## 6. Practical Testing Techniques

### 6.1. Network: Discovering Where Data Goes

Inspect requests to **first-party APIs** and **SDKs/vendors**. Check destination hostnames, send timing, bodies, query strings, headers, cookies, event parameters, retry counts, and background traffic.

Example risky test payload:

~~~json
{
  "event": "screen_view",
  "screen": "checkout",
  "user_id": "cus_928173",
  "email": "privacy.canary@example.test",
  "latitude": 10.762622,
  "longitude": 106.660172,
  "device_ad_id": "test-ad-id"
}
~~~

If the purpose is solely counting checkout screen views, `email`, coordinates, advertising ID, and persistent customer ID typically must be **removed from the event**; justify separately if a specific purpose exists. A more minimal payload:

~~~json
{
  "event": "screen_view",
  "screen": "checkout",
  "platform": "android",
  "app_version": "1.4.0"
}
~~~

Even the second sample may be accompanied by **IP, cookies, installation IDs, or SDK metadata** outside the JSON object. Always verify actual wire requests and auto-collection settings rather than inspecting payload-builder functions alone.

### 6.2. Local Storage, Backups, and Off-Screen Data

Inspect where the app stores data:

- Are access tokens, refresh tokens, credentials, and keys in proper secure storage (e.g., Keychain, Android Keystore-backed stores) rather than config files, preferences, or plaintext logs?
- Do database caches, thumbnails, temp photos, exports, crash dumps, and downloads contain identifying data; are they protected and purged when purpose ends?
- What data gets backed up/restored via OS mechanisms? Are session secrets and sensitive data excluded from backups or protected per threat model?
- On logout/account switch, can Account A's cache still be read after Account B logs into the same device?
- Is sensitive content on **app screens, app switcher, screenshots, notification previews, or clipboard** exposed outside expected usage?

App sandboxing isolates apps yet does not replace encryption, backup exclusions, and deletion policies. Necessary controls depend on data type and threat model.

### 6.3. SDKs and Telemetry

Analytics, crash reporting, map, push, ad, customer support, or A/B testing SDKs may auto-read metadata, generate installation IDs, and transmit data before user interaction. Verify:

| SDK Checkpoint | How to Verify |
| --- | --- |
| SDK initialization | Watch network requests immediately on cold start, prior to login/consent |
| Auto-collection | Inspect default screens, events, install IDs, IP addresses, device info, and crash metadata |
| Denial / withdrawal | Observe after toggling choice, force-stopping, and relaunching; check queued events too |
| Third-party sharing | Audit request domains, export settings, data-combining modes, and sub-recipients |
| Error logging | Trigger errors with canary data; inspect stack traces, breadcrumbs, user properties, raw HTTP requests |
| SDK upgrades | Re-audit permissions, auto-collected fields, merged manifests, Privacy Manifest/Data safety, and network changes |

For SDKs with **screen recording / session replay**, ensure sensitive fields are masked prior to capture, checking keyboard inputs, ID photos, payment screens, and WebView contents. Masking UI fields via CSS or view layers alone may fail if the recorder captures at a different layer.

### 6.4. Deep Links, Clipboard, and Push Notifications

Links like `myapp://profile?email=...` or `https://app.example.test/reset?token=...` can surface in logs, clipboards, browsing history, and unexpected handler apps. Use validated deep links, verify domains/handlers, keep secrets out of URLs; auth callback codes must expire and bind to appropriate protocol checks.

Push tokens are not usernames yet can link to an account and device; on logout/account switch, **unbind or update mappings**. Never show sensitive lock screen alerts violating policy or user preferences. When users decline notifications, the app must not infer permission to send other data merely because an old push token exists.

## 7. Technical Example: Demand-Driven Location Access Control

The following pseudocode illustrates a shared design across iOS and Android. The goal is **finding nearby stores**, not route tracking.

~~~text
onUserTap("Find stores near me"):
    explainPurpose("Use current location to find nearby stores")

    if permissionNeededAndNotGranted():
        requestMinimumNecessaryLocationPermission()
        return  // Wait for result callback; do not read location beforehand

    if permissionDeniedOrUnavailable():
        showManualCityOrAddressInput()
        return

    location = getLocationOnce(respectApproximateAccuracy = true)
    nearby = findStoresWithLeastPreciseDataNeeded(location)
    showStores(nearby)

    // Do not auto-emit analytics events with latitude/longitude.
    // Do not continue background tracking after task ends.
    clearTemporaryLocationWhenNoLongerNeeded()

onPermissionRevokedOrAccountChanged():
    stopLocationUpdates()
    cancelPendingTransfersNotAuthorizedAnymore()
    clearTemporaryLocationAccordingToRetentionPolicy()
~~~

During implementation, each platform must handle lifecycle events and permission API callbacks. Test scenarios include **not determined**, **denied**, **while in use**, **approximate only**, **one-time**, **revoked in Settings**, and **stopping tasks when backgrounded**. Both OSes adjust/limit permissions across versions, so never cache a "granted" result permanently.

If the backend needs coordinates to compute nearest stores, round or limit precision to what fits the purpose, transmit over secure channels, enforce retention limits, and exclude raw coordinates from logs/analytics APIs. If computation can run on-device using a downloaded store list, consider doing so to reduce transmitted data.

### 7.1. Conditions for Features Using Sensitive Data

For instance, QR scanning needs the **camera only while the scan screen is open**. Once decoded, shut off the camera, discard frames, and never upload images unless genuinely required. For document scanning needing upload verification, specify purpose, access rights, and retention for images, metadata, and OCR outputs across device, backend, and vendors.

## 8. Checking Transparency and Consistency Across Surfaces

Users see multiple descriptions of the same data flow: in-app explainer screens, OS permission prompts, app store privacy labels, privacy policies, in-app settings, and deletion request flows.

**All surfaces must match actual behavior.** If an app claims "we only use location when you search stores" while an SDK reads location on app launch, testing must flag this discrepancy even if OS location permission was granted.

| Surface | What to Verify |
| --- | --- |
| Pre-permission explainer | Concise, accurate purpose, understandable; no coercion or misdirection |
| OS permission dialog | Appropriate permission; accurate purpose string; not overly broad |
| Privacy policy | Do data types, purposes, recipients, retention, rights, and contacts match behavior? |
| App Store / Google Play | Do App Privacy Details / Data safety and other disclosures reflect actual SDKs and release builds? |
| In-app privacy settings | Do opt-outs/withdrawals halt new sends and govern queues per policy? |
| Customer support / rights requests | Can users access, rectify, export, delete, or restrict processing per applicable scope/law? |

Never update promises in policy docs while leaving old code unchanged. Conversely, when stopping a collection flow, update disclosures accurately while addressing historical retained or shared data.

## 9. Data Subject Rights and Device Lifecycles

User data can reside on **devices**, **servers**, **mobile platforms**, and **third parties**. Deleting a backend account does not automatically purge local caches, queued offline events, or SDK-held copies.

| Stage | Controls and Testing |
| --- | --- |
| **Collection** | Purpose, minimal fields, notice, processing basis, and valid choices before access/send |
| **In-session use** | Read only when feature needs it, turn off sensors afterward, prevent purpose creep |
| **Local storage** | Partition by account, protect secrets, caches, and temp files; purge when purpose ends |
| **Sharing** | Send only needed fields to approved services/recipients; govern SDKs and bundled metadata |
| **Offline sync** | Enforce TTLs, encrypt queues, and re-verify permission/choice state before sending |
| **Access / rectification / deletion requests** | Map related data across servers, devices, sub-processors; support verification and lawful execution |
| **Logout / account switch** | Invalidate sessions, purge or isolate old data, update push/installation ID mappings |
| **Uninstall / restore** | Do not rely solely on uninstall for server deletion; test backup restores and reinstalls |
| **Retention expiry** | Delete or anonymize across copies per policy; prevent "resurrection" of deleted data via restore |

**Revoking OS permissions** blocks reading new data, yet does not delete previously collected or vendor-transferred data. Workflows must handle residual data per user rights and retention duties. If law requires keeping certain records, define exception scopes rather than promising instant erasure of all copies.

### 9.1. Special Case: Shared or Replaced Devices

On family/shared devices, recents, app switchers, search histories, and notifications can expose data to the next user. For lost or resold devices, systems must bound token lifetimes, support session revocation, and enforce appropriate local storage protection. These are mobile-specific risks that backend API tests alone miss.

## 10. Privacy Impact Assessment (DPIA) in Mobile Products

Impact assessments must align with risk and legal obligations. Continuous precise location, health data, biometrics, large-scale contacts, or cross-service behavioral tracking typically require deeper pre-release review.

Practical question framework:

1. **Purpose and necessity:** what cannot be achieved using less data?
2. **Data subjects:** what risks affect ordinary users, children, or vulnerable groups?
3. **Sources and data types:** which sensors, photos, audio, identifiers, cookies, or telemetry are used?
4. **Tracking and linkability:** can an ID/SDK build behavioral histories or combine external data?
5. **Recipients and transfers:** where are SDKs, cloud platforms, support staff, and sub-processors located? How is access controlled?
6. **Mitigations:** on-device processing, precision reduction, allowlists, background caps, RBAC, retention, and audits.
7. **Residual risk and sign-off:** who owns treatment, verification, and production approval?

Never write a DPIA solely from SDK marketing brochures. Base it on evidence from network traces, build configs, permission matrices, and tests of actual data copies.

## 11. Applied Scenario: Healthcare App on Two Platforms

An app lets users log exercise, attach photos, and receive reminders. The product team adds an analytics SDK and crash reporting SDK. On Android, the app auto-collects an installation ID; on iOS, it requests photo access before the user enters the attachment feature. When users decline analytics, the SDK still sends events with the install ID on the next launch.

### 11.1. Problem Analysis

- **Non-contextual permission request:** library permission serves photo attachment and should not appear before the feature is used.
- **Analytics ignores choice:** SDK keeps firing after user declined for that purpose.
- **Persistent identifier:** installation ID builds interaction history; heightened sensitivity because events belong to a healthcare app.
- **Platform divergence:** iOS and Android builds may collect different fields while disclosures and tests assumed parity.
- **Crash report risk:** screen names, error messages, or breadcrumbs may leak exercise log contents.

### 11.2. Test and Remediation Plan

1. Map photos, exercise logs, pushes, and analytics separately. Separate functional data from product analytics.
2. Defer photo selection until user taps "Attach"; prefer system picker, receive only selected photo, and consider stripping unneeded EXIF metadata.
3. Audit analytics SDKs on both platforms: init timing, auto-capture, install IDs, network traffic, and gating by permitted purpose.
4. For crash reporting, log only error codes, app version, and diagnostic essentials; strip health log contents, tokens, and user inputs.
5. Test grant/deny/withdraw, account switch, offline/online, background, and uninstall; verify SDK emits no out-of-policy requests.
6. Reconcile app store disclosures, privacy docs, and SDK contracts; verify deletion rights and retention for historical data too.
7. Archive evidence per OS, build, and SDK version; set release blockers if sensitive data still transmits against design.

**Success criteria:** users grant photo access only when needed, analytics opt-out is honored on both platforms, health records stay out of telemetry, and deletion requests have clear execution ownership.

## 12. Sample Sign-Off Matrix

| Test ID | Platform / State | Action | Result to Prove |
| --- | --- | --- | --- |
| PRIV-01 | iOS, fresh install | Open app without using photo feature | No premature library permission prompt or photo reading |
| PRIV-02 | Android, fresh install | Deny location and search pickup points | Manual address available; no coordinates sent via SDK/API |
| PRIV-03 | Both, limited grant | Select 1 photo | Processes only selected photo; does not scan whole library |
| PRIV-04 | Both, approximate only | Find nearby stores | Does not demand precise coords if unneeded; output fits grant level |
| PRIV-05 | Both, decline analytics | Cold start, switch screens | No events/identifiers sent within declined scope |
| PRIV-06 | Both, withdraw choice | Run offline then go online | Does not flush queued events violating current choice; handles queue per policy |
| PRIV-07 | Both, switch accounts | Logout A, login B | A's cache inaccessible; push/token mappings updated |
| PRIV-08 | Both, error path | Trigger fault with canary data | No canary in crash reports, APM, alerts, or unapproved third-party SDKs |
| PRIV-09 | Both, locked device | Receive sensitive notification | Displayed content respects privacy settings and app policy |
| PRIV-10 | Both, deletion request | Delete account and relaunch | In-scope data handled on device, backend, and recipients; retention exceptions justified |
| PRIV-11 | Android/iOS release builds | Audit configs | Permissions, SDKs, traffic, and store disclosures match real behavior |
| PRIV-12 | Both, SDK upgrade | Re-run critical test flows | No new unapproved endpoints, auto-events, permissions, or identifiers appear |

Each row should include **build number, OS version, device conditions, test account ID, repro steps, PII-redacted evidence, actual outcome, remediation owner, and retest status**. For test data, use synthetic canaries such as `privacy.mobile.canary@example.test`, `CANARY_DEVICE_ID_001`, or `CANARY_LOCATION_001` instead of real data.

## 13. Common Mistakes and How to Detect Them

| Claim or Mistake | Why It Is Wrong | How to Verify |
| --- | --- | --- |
| "User tapped Allow so all SDKs can use that data" | OS permission does not grant arbitrary processing purposes | Check isolation between core feature, analytics, ads, and sharing |
| "No email in event means no PII" | Install ID, IP, device fingerprint, or location can still identify | Analyze actual requests and linkability |
| "iOS passed so Android is identical" | SDKs, OS permissions, and build configs differ | Run separate test matrices per supported platform and version |
| "Updating App Store / Google Play labels is enough" | Labels do not block SDKs from collecting or sending requests | Cross-check builds, network, storage, and recipients |
| "Revoking permission automatically deletes old data" | OS usually only blocks new access; sent data remains | Inspect caches, queues, backends, vendors, and retention |
| "Keychain/Keystore encryption means device data is safe" | Logs, temp photos, notifications, clipboard, and backups still leak | Inventory all storage/display points and test logout/restore |
| "Running SDK server-side bypasses privacy obligations" | Data can still be received, linked, and forwarded | Check processing basis, choices, schemas, and downstream flows |
| "Hiding UI fields stops session replay from capturing them" | SDKs hooking other layers may still capture content | Test end-to-end payloads and SDK configs |

## 14. Pre-Release Checklist

- [ ] Processing purposes and data fields documented per feature, platform, and SDK.
- [ ] Flow diagrams cover collection, storage, sharing, and deletion from device to backend and third parties.
- [ ] Build permissions and usage explanations serve genuine purposes, requested just in time with proper scope.
- [ ] Tested denial, limited, one-time, revocation, background, offline/online, and account switching across supported OS versions.
- [ ] Location, photos, microphone, camera, contacts, and sensitive info are never accessed when unneeded.
- [ ] Analytics, crash, map, push, ad, and session replay SDKs audited for auto-collection, IDs, and network calls.
- [ ] App Store/Google Play and in-app privacy info match **release builds**, including SDKs.
- [ ] No tokens, emails, coordinates, photos, persistent IDs, or sensitive data leaked via URLs, logs, traces, notifications, clipboard, backups, or telemetry out of policy.
- [ ] Controls cover secure storage, logout, shared accounts, session revocation, and post-reinstall/restore behavior.
- [ ] Data subject request workflows span device, server, and vendors, accounting for legal exceptions and retention.
- [ ] Risk findings, test evidence, and remediation owners documented; DPIAs completed when needed.
- [ ] Process exists to re-run core matrices after OS, SDK, manifest, privacy setting, or feature updates.

## 15. Key Takeaways

**Cross-platform privacy testing compares promises against real data behavior.** iOS/iPadOS and Android differ in permissions, SDKs, disclosure tooling, and background rules; tests must cover every user choice state and full pipelines from sensors to recipients.

Apply **Privacy by Design** by starting with clear purpose, collecting minimally, explaining transparently, honoring limits/denials, tracing data across networks and storage, and ensuring sharing, retention, deletion, and subject rights operate consistently. A mobile feature is compliant only when backed by **test evidence across supported platforms**, not merely a permission dialog or disclosure form.

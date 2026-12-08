# Browser fingerprinting: identifying browsers via technical signals

## Learning Objectives

After this lesson, learners can:

1. Explain browser fingerprinting and distinguish it from cookies, sessions, and authentication.
2. Distinguish passive fingerprinting from active fingerprinting.
3. Identify signal groups such as HTTP headers, user agent, screen, language, fonts, canvas, WebGL, audio, and device characteristics.
4. Explain entropy, uniqueness, stability, and linkability of a fingerprint.
5. Understand why fingerprints are typically probabilistic and can change over time.
6. Evaluate risks of cross-site tracking, data linkage, and misclassifying users.
7. Understand the limitations of private browsing, clearing cookies, VPNs, and changing IPs.
8. Apply fingerprinting-reduction measures in browsers and application design.
9. Balance fraud-prevention goals with privacy, transparency, and data minimization.
10. Inspect fingerprinting surfaces using DevTools and controlled audit procedures.

> **Context:** The Browser Security module analyzes security boundaries between the browser, origin, cookie, and web application to understand the Same-Origin Policy, CORS, and isolation mechanisms, while practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, and security headers. Fingerprinting relates to privacy because a website can combine multiple signals from the browser, device, and network to identify or link a browser's activity, even when cookies are cleared.

## 1. What is browser fingerprinting?

Browser fingerprinting is a technique that collects and combines characteristics exposed by a browser or device to construct a set of identifying signals. That signal set can help a website or analytics system infer whether a browser matches a previous visit.

Signals may include:

- `User-Agent` or User-Agent Client Hints.
- Language, locale, and timezone.
- Screen dimensions, viewport, color depth, and pixel ratio.
- Operating system, CPU architecture, and exposed logical processor count.
- Supported browser APIs, codecs, and features.
- Fonts, canvas rendering, and WebGL behavior.
- Audio processing and rendering differences.
- Network or IP characteristics observed by the server.

No single field necessarily identifies an individual uniquely. A fingerprint's value comes from combining multiple signals, comparing them with previously observed data, and estimating the likelihood that two visits belong to the same browser.

### A fingerprint is not a cookie

Cookies are data stored and sent by the browser according to domain, path, expiry, `SameSite`, and cookie rules. A fingerprint is derived from browser/device/network signals; it can be recomputed without storing an identifying cookie.

| Mechanism | How identification works | Lost when clearing cookies? |
| --- | --- | --- |
| Session cookie | Server-issued session value | Usually lost if that cookie is cleared or expires |
| Persistent cookie | Identifier stored in the browser | Can be lost when clearing cookies/site data |
| Local storage identifier | Application-stored value per origin | Can be lost when clearing site data |
| Browser fingerprint | Combination of browser, device, and network signals | Not necessarily; signals may remain observable |

Clearing cookies can remove direct identifiers, yet does not guarantee the browser becomes unlinkable.

### A fingerprint is not authentication

A fingerprint is not a password, session token, or cryptographic proof of identity. Many users can share similar fingerprints; the same user can also produce different fingerprints when switching browsers, devices, monitors, networks, or privacy settings.

Never use a fingerprint as the sole authentication factor, never use it to replace MFA, and do not treat a fingerprint match as conclusive proof that the user is the account owner.

## 2. Passive and active fingerprinting

### Passive fingerprinting

Passive fingerprinting uses information the server receives during normal connection establishment without needing the page to invoke extra APIs to probe the device.

Examples:

- IP address and network details observed by the server.
- HTTP request headers such as `Accept-Language`.
- `User-Agent` or Client Hints if sent by the browser.
- TLS handshake characteristics at the infrastructure layer.
- Certain request or protocol metadata.

Passive fingerprinting can occur at a reverse proxy, CDN, load balancer, or server before page JavaScript runs.

### Active fingerprinting

Active fingerprinting proactively invokes APIs or performs rendering operations to observe differences:

- Reading `navigator.language`, `navigator.languages`, or screen dimensions.
- Probing the existence and behavior of browser APIs.
- Drawing on a canvas and inspecting pixel output.
- Initializing WebGL and querying rendering capabilities.
- Using the Web Audio API to observe audio processing differences.
- Checking fonts or how the browser renders text.
- Reading device characteristics exposed by the browser.

A page can combine many small measurements into a feature vector. Which APIs are callable and what values they return depend on browser, version, permissions, policies, and privacy mode.

### Combining passive and active signals

Servers can combine IP/headers with data sent up by JavaScript. When multiple parties collect or share data, the ability to correlate activity across websites increases.

Do not assume fingerprinting happens only in JavaScript. Some signals appear at the HTTP/TLS layer or are collected by third-party SDKs and scripts.

## 3. Browser signals commonly combined

### User-Agent and Client Hints

Traditional `User-Agent` strings exposed extensive browser, engine, OS, and device details. Modern browsers may reduce granularity or standardize certain components to limit passive fingerprinting.

User-Agent Client Hints provide select information through a more controlled mechanism, potentially including browser brand, platform, or extra device info when requested and permitted by the browser.

Applications should:

- Request only Client Hints genuinely needed for functionality.
- Avoid collecting detailed model/version strings for identification without a valid purpose.
- Never rely on `User-Agent` for access-control or authentication decisions.
- Use feature detection instead of inferring browser identity when checking API support.

### Language, locale, and timezone

Values such as `navigator.language`, `navigator.languages`, `Intl` locale, and timezone can help distinguish environments.

A single value is rarely unique. Yet combining multiple languages, timezone, and formatting settings can narrow down the signal set.

Applications should use locale/timezone strictly for functional purposes such as date formatting or UI language. Do not collect long locale lists to build identifiers.

### Screen and viewport

Properties such as `screen.width`, `screen.height`, `devicePixelRatio`, `innerWidth`, `innerHeight`, and `colorDepth` can reflect display configuration.

These values change when:

- The user switches monitors.
- Browser zoom or window size changes.
- The device rotates between portrait and landscape.
- The OS changes display scaling.

Some browsers round or reduce precision to limit fingerprinting. Therefore, these values are not strictly stable.

### Hardware hints

Properties like `navigator.hardwareConcurrency` or `navigator.deviceMemory` can hint at device resources. Browsers may reduce precision, cap values, or omit support for these properties.

Do not use them to deduce exact hardware models, true performance, or user identity. If performance tuning is needed, measure actual task throughput and let users adjust settings.

### Fonts and rendering

OS-installed fonts and how the browser rasterizes text can create differences. However, browsers may restrict font enumeration or standardize rendering.

A typical website has no need to scan a user's installed fonts. Use web fonts or standard CSS font stacks suited to the UI.

## 4. Canvas, WebGL, and Audio fingerprinting

### Canvas fingerprinting

Canvas fingerprinting typically draws text, shapes, gradients, or images and reads back the pixel output. Results can vary by:

- Browser and rendering engine.
- Operating system.
- GPU and driver.
- Fonts and rasterization pipeline.
- Color management and scaling.

A canvas measurement is not an immutable identifier. Driver, browser, or font updates can alter the output.

Websites do not need pixel readback merely to display graphics or charts. Only read pixels back when functionality genuinely requires it, such as image editing.

### WebGL fingerprinting

WebGL provides hardware-accelerated graphics rendering. Differences across GPUs, drivers, shader compilers, and browser implementations can yield distinct rendering outputs.

Certain renderer details may be masked, standardized, or restricted by browsers. Querying renderer details is not uniformly supported across browsers.

If an application needs WebGL for rendering, query only the capabilities needed for graphics. Do not collect renderer strings or benchmark outputs to build identifiers without clear justification.

### Audio fingerprinting

The Web Audio API can synthesize or process audio signals. Differences in floating-point arithmetic, audio pipelines, and hardware can alter measurement outputs.

Do not spin up an audio graph solely to identify browsers. If an application processes audio, minimize measurements and use data strictly for the user-requested feature.

### Fingerprinting does not grant camera/microphone permission

Fingerprinting can use exposed API capabilities or metadata; it does not automatically gain permission to record audio or enable the camera. `getUserMedia` remains subject to secure context, Permissions Policy, and user consent.

Nevertheless, enumerating devices, reading device labels, or accessing media once permitted can expose additional information. Request permissions only when features require them.

## 5. Entropy, uniqueness, and stability

### What is entropy?

Entropy describes the uncertainty of a variable. For a signal set, entropy can estimate how much information that set reveals about the browser environment.

Shannon formula:

    H(X) = -Σ p(x) log2 p(x)

If a signal has many roughly equally common values, its entropy can be higher than a signal where nearly every browser shares the same value.

Illustrative examples:

- A common value such as English language distinguishes very few browsers in a large population.
- A rare combination of browser version, timezone, viewport, and graphics capabilities narrows the candidate set much further.

Do not mechanically add the entropy of individual attributes. Signals are frequently correlated: browser version correlates with engine, OS correlates with fonts, viewport correlates with resolution and scaling.

### Uniqueness does not imply stability

A fingerprint may be rare at one point in time yet change immediately when the user:

- Updates the browser.
- Updates the OS or drivers.
- Connects a different monitor.
- Changes fonts or language settings.
- Switches to another browser profile.
- Enables anti-fingerprinting protections.

A long-term stable signal may aid correlation, yet if it is overly common it fails to distinguish many users.

### Linkability

Linkability is the ability to connect two sessions or two activities observed at different times or contexts.

For example, if a sufficiently stable signal combination appears on two websites, an actor may infer that both visits came from the same browser environment even with different cookies.

Linkability does not prove with certainty that it is the same person. Shared devices, NAT, virtual machines, or common configurations can produce false matches.

### Fingerprints are probabilistic, not absolute identifiers

Systems may compute a similarity score between a new fingerprint and a prior one. Stricter thresholds reduce false matches but increase false rejections; looser thresholds increase correlation at the cost of misattribution.

Do not convert a similarity score into a deterministic identity conclusion. If used for fraud prevention, incorporate independent signals and an appropriate review process.

## 6. Cross-site tracking and data linkage

Fingerprinting becomes sensitive when used to link activity across websites or services.

A common flow:

1. Website A loads a third-party analytics SDK.
2. The SDK reads browser signals allowed by policy.
3. The SDK transmits the data to a central service.
4. The same SDK appears on website B.
5. The service compares signals and infers the two sessions likely belong to the same browser.
6. The data is merged with accounts, ads, or existing profiles.

### Third-party scripts expand the trust boundary

Third-party scripts running in a page usually hold the JavaScript privileges of the embedding origin unless isolated via a different architecture. They can read most information the page itself can read, exfiltrate data, and interact with the DOM.

Controls:

- Inventory third-party scripts and their collection purposes.
- Load only essential SDKs.
- Constrain script privileges via CSP and dependency management.
- Use sandboxed iframes or isolated architectures where feasible.
- Avoid putting identifying data in URLs or referrers.
- Audit SDK network requests and retention policies.

### Partitioning reduces linkability but does not erase fingerprints

Browsers can partition certain storage or network state by top-level site to prevent third parties from sharing identifiers across websites.

Partitioning mitigates storage-based tracking, yet does not automatically remove browser/device signals observable by the page. Fingerprinting can still operate on those signals.

Do not treat partitioned storage as proof that a browser cannot be linked cross-site.

## 7. Fingerprinting and Browser Security boundaries

### Same-Origin Policy

The Same-Origin Policy governs cross-origin resource access by documents/scripts per browser rules. It does not prevent websites from observing characteristics of the browser or device.

Many APIs expose environment details directly within the current origin. Websites can combine them without reading another origin's DOM.

### CORS

CORS governs whether JavaScript reads cross-origin responses through network APIs such as Fetch/XHR. CORS is not a general anti-fingerprinting mechanism and does not stop a server from observing the IP or request headers sent by the browser.

### Permissions Policy

`Permissions-Policy` can restrict sensitive features such as camera, microphone, and geolocation inside a document/iframe. It does not hide all `navigator`, `screen`, or rendering differences.

### CSP

CSP can restrict which scripts run and which endpoints a page can connect to. This helps prevent unwanted SDKs from executing or exfiltrating data, yet CSP does not homogenize browsers or stop fingerprinting by authorized scripts.

### Cookies and Web Storage

Cookies, `localStorage`, and `sessionStorage` are storage stores with their own rules. Clearing them does not remove browser/device signals a website can recompute.

## 8. Anti-fingerprinting measures in browsers

### Reducing signal granularity

Browsers may standardize or reduce precision of certain properties:

- Reducing `User-Agent` detail.
- Limiting Client Hints.
- Rounding screen or viewport dimensions.
- Restricting font enumeration.
- Masking or standardizing GPU info.
- Capping hardware metrics.
- Gating sensitive APIs behind permissions.

Exact behavior varies by browser, version, and privacy settings.

### Increasing uniformity across users

One strategy is making many browsers look more alike across common surfaces. If most users share the same default values, distinguishing individuals becomes harder.

Some anti-fingerprinting-focused browsers standardize multiple signals simultaneously. This can reduce compatibility on some websites or alter graphics behavior.

### Randomization involves trade-offs

Some mechanisms add controlled noise or perturb results. However, randomization is not automatically beneficial in every situation:

- If every visit produces a unique random value, that value itself becomes a new fingerprint.
- If noise is inconsistent across APIs, the resulting combination may look anomalous.
- Excessive perturbation can break legitimate applications or device verification.

Consequently, anti-fingerprinting defenses usually require coordinated changes across APIs at the browser level rather than applications randomly altering a few attributes.

### Partitioning and ephemeral state

Browsers can partition storage/network state or clear certain state at session end. This reduces third parties' ability to reuse stored identifiers.

Partitioning and state clearing are complementary layers. They do not replace signal reduction and script governance.

## 9. What can users do to reduce tracking?

The following options reduce certain forms of tracking, though they do not guarantee absolute anonymity:

- Use browsers with anti-fingerprinting features and keep them updated.
- Keep common browser configurations and avoid installing excessive extensions that make the environment stand out.
- Restrict third-party cookies and cross-site tracking in browser settings.
- Block or limit third-party scripts where appropriate.
- Use separate profiles to isolate distinct activities.
- Manage camera, microphone, location, and notification permissions.
- Never install extensions from untrusted sources.
- Use a VPN if the goal is changing public IP, while understanding VPNs do not hide other browser signals.

### Private browsing does not erase fingerprints

Private/Incognito mode typically creates a temporary storage session and deletes certain data when the last private window closes. It does not necessarily make browser/device signals disappear.

Websites can still observe browser properties, request headers, rendering behavior, and connection IP. Browsers may enable extra anti-tracking measures in private mode, yet it should not be viewed as an anonymity guarantee.

### Clearing cookies/site data has limits

Clearing cookies removes direct stored identifiers. However, websites can recompute signals from the current environment. If a user signs back into the same account, the account itself links sessions another way.

### VPNs alter only part of the signal set

A VPN typically changes the IP observed by the server and may alter routing/latency. It does not necessarily alter browser version, fonts, screen, WebGL, audio, or locale.

A VPN is not a comprehensive anti-fingerprinting tool.

## 10. Privacy-respecting application design

Developers should avoid generating and storing fingerprints without a clear purpose.

### Data minimization

Before collecting signals, answer:

1. Which feature truly requires this data?
2. Can feature detection or less sensitive aggregate data be used instead?
3. Does it need to persist across sessions?
4. Does it need to be shared with third parties?
5. What is the retention period?
6. Are users informed and given appropriate choices?

Do not collect every `navigator`, `screen`, hardware, and rendering signal merely because they are readable.

### Use feature detection instead of fingerprinting

If the goal is checking whether a browser supports a feature, test the feature directly:

    const supportsWebRTC =
      typeof window.RTCPeerConnection === "function";

    const supportsMediaCapture =
      Boolean(navigator.mediaDevices?.getUserMedia);

You do not need to build an identifier from dozens of attributes just to decide whether to display a video call button.

### Avoid long-term storage of fingerprints

If a fraud-prevention use case requires certain signals:

- Collect only relevant signals.
- Favor short-term risk evaluation over long-term identifiers.
- Avoid storing raw high-entropy values unless needed.
- Limit retention and access controls.
- Do not share for advertising or profiling outside stated purposes.
- Provide an appeal workflow when systems misclassify users.

### Do not use fingerprints to lock accounts

Do not automatically lock accounts just because a fingerprint changed. Browser updates, new devices, different monitors, privacy modes, or extensions can change fingerprints.

Do not automatically reject users simply because a fingerprint resembles someone else's. Shared devices, library computers, corporate fleets, and NAT can produce colliding signals.

If using risk scoring, combine multiple independent signals and trigger step-up verification proportionate to risk. Avoid adverse decisions based solely on a fingerprint score.

## 11. Defending against fingerprinting in applications and infrastructure

### Controlling JavaScript and SDKs

- Inventory third-party scripts.
- Use CSP `script-src` with nonces/hashes or narrow allowlists.
- Use Subresource Integrity for third-party resources supporting SRI.
- Remove SDKs that no longer serve a purpose.
- Inspect actual code before upgrading versions.
- Isolate untrusted scripts via sandboxed iframes or separate architectures where appropriate.

### Limiting collection endpoints

Servers should inventory endpoints receiving telemetry, analytics, and device signals. Verify:

- Which fields are accepted.
- Whether the data directly or indirectly identifies users.
- Whether it is joined with account IDs/IPs.
- Who has access.
- How long it is retained.
- Whether it is forwarded to other vendors.

### IPs and logs

IP addresses can constitute personal or linkable data depending on context and applicable laws. Avoid storing raw IPs indefinitely just for debugging when short retention or aggregated data suffices.

To protect services from abuse, use rate limiting, account security, appropriate device attestation, and controlled behavioral signals rather than relying solely on fingerprints.

### Referrer and URLs

Never place identifiers or sensitive details in query strings. Use an appropriate `Referrer-Policy` to limit URLs sent to other origins:

    Referrer-Policy: strict-origin-when-cross-origin

This policy controls the referrer sent on navigations/requests; it does not eliminate fingerprinting in general.

## 12. Fingerprinting and fraud prevention

Fingerprinting can be used to detect:

- Automation or bots.
- Bulk account creation.
- Promotion abuse.
- Credential stuffing.
- Anomalous login behavior.

Some use cases may be legitimate and beneficial for security, yet implementation must balance privacy.

### Do not confuse bot detection with identity

Browser automation, accessibility tools, privacy extensions, and enterprise environments can emit signals differing from consumer browsers. Unusual signals do not automatically prove fraud.

### Combining risk signals

A risk-scoring system may examine:

- Request rate and frequency.
- Login and challenge history.
- Session consistency.
- Automation indicators.
- Device signals at the minimum necessary granularity.
- Step-up verification outcomes.

A fingerprint should only be a supporting signal. Define thresholds, retention, false-positive monitoring, and review workflows.

### Fairness and explainability

Fingerprints can single out users relying on older devices, rare configurations, niche operating systems, or assistive technologies. Rejecting them without recourse can create unfair impact.

You should:

- Provide helpful error messages without exposing anti-abuse rules.
- Offer alternative verification paths.
- Let users contact support or appeal.
- Monitor false-positive rates across device/browser cohorts.
- Periodically re-evaluate signals and thresholds.

## 13. Inspecting fingerprinting with Chrome DevTools

The goal of this lab is to inventory the collection surface of your own application. Never construct or send a fingerprint identifying another person.

### Step 1 — Inspect request headers

1. Open DevTools → Network.
2. Reload the page in a test environment.
3. Select the document request.
4. Inspect Request Headers.
5. Note `User-Agent`, `Accept-Language`, and any Client Hints actually sent.
6. Verify whether requests transmit identifying data via queries or headers.

Do not copy tokens, cookies, or account data into lab reports.

### Step 2 — Inspect third-party scripts

1. Open Network and filter by JS.
2. Record script domains.
3. Check Initiator to see which script loaded each SDK.
4. Locate telemetry requests sent by SDKs.
5. Compare transmitted fields against the feature's stated purpose.

### Step 3 — Audit API surface in source code

Search your application code for APIs that can expose signals:

- `navigator.userAgent` and `userAgentData`.
- `navigator.language` and `navigator.languages`.
- `screen` and `devicePixelRatio`.
- `navigator.hardwareConcurrency` and `deviceMemory`.
- Canvas `getImageData` or `toDataURL`.
- WebGL renderer/debug extensions.
- `AudioContext` or `OfflineAudioContext`.
- `enumerateDevices` and `deviceId`.

The mere presence of an API does not prove fingerprinting. Verify whether data is combined, transmitted, stored, or used to classify users.

### Step 4 — Compare test profiles

In a local environment, compare:

1. Standard browser profile.
2. Private browsing profile.
3. Browser after an update.
4. Different viewport or monitor.
5. Different privacy/anti-tracking configurations.

Observe which signals change. Never conclude two profiles belong to the same or different people solely from a few values.

### Step 5 — Check storage partitioning

1. Open Application → Storage.
2. Inspect cookies and storage for the test origin.
3. Open the same third-party content from two top-level sites in the lab environment.
4. Observe whether the browser partitions storage per browser/version.
5. Note the test's limitations; storage partitioning does not prove fingerprinting has been eliminated.

### Example of feature detection without fingerprinting

The following snippet checks only two features to toggle UI. It creates no identifier, reads no renderer string, and transmits no data:

    const capabilities = {
      webRTC: typeof window.RTCPeerConnection === "function",
      mediaCapture: Boolean(
        navigator.mediaDevices?.getUserMedia
      )
    };

    enableCallButton(
      capabilities.webRTC && capabilities.mediaCapture
    );

### Test matrix

| Test case | Action | Expected outcome |
| --- | --- | --- |
| Passive signals | Observe request headers | Record only headers the browser actually sends |
| Third-party SDK | Inspect JS and telemetry | Identify SDKs, endpoints, and transmitted fields |
| Canvas API | Audit readback calls | Clear functional purpose; no collection solely for identification |
| WebGL API | Audit renderer/debug queries | No unnecessary renderer details collected |
| Audio API | Audit `AudioContext` usage | Used strictly for audio features |
| Device enumeration | Inspect `enumerateDevices` | Called only when needed; no gratuitous device list transmission |
| Private profile | Compare with standard profile | Certain storage changes; do not assume fingerprints disappear |
| VPN | Switch test IP | IP changes while other browser signals may persist |
| Cookie deletion | Clear site data | Stored identifiers may vanish; browser signals remain observable |
| Storage partitioning | Load same third party on two sites | State may be separated; does not mean fingerprinting is gone |
| Feature detection | Run capability example | UI functions without creating long-lived identifiers |

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking fingerprints are cookies | Misses non-storage-based tracking | Audit APIs, headers, SDKs, and server signals |
| Thinking fingerprints uniquely identify one person | Misidentifies users | Treat as probabilistic signals; measure false positives |
| Thinking clearing cookies erases fingerprints | Browser/device signals can be recomputed | Combine privacy controls and minimize signal collection |
| Thinking Incognito hides all browser traits | Websites still observe many signals | Understand private mode primarily isolates/limits state |
| Thinking VPNs completely prevent fingerprinting | IP changes while rendering and browser signals remain | Combine anti-tracking and minimize API exposure |
| Collecting all `navigator` attributes | Unnecessarily increases entropy and sensitive data | Practice data minimization and feature detection |
| Hashing a fingerprint and calling it anonymous | Hashes still link identical inputs | Do not treat pseudonymous identifiers as anonymous data |
| Randomizing each attribute independently | Creates anomalous, easily distinguishable combinations | Prefer coordinated browser-level anti-fingerprinting |
| Using fingerprints as MFA | Attackers can spoof or match similar signals | Use cryptographic authentication and MFA |
| Locking accounts solely on fingerprint | False positives and unfair user impact | Use risk scoring, challenges, and review workflows |
| Thinking storage partitioning erases fingerprints | Passive/active signals can still be collected | View partitioning as one linkability-reduction layer |
| Thinking CORS blocks fingerprinting | CORS does not control all browser/network signals | Restrict scripts and data collection |
| Ignoring third-party SDKs | Data may be exfiltrated off-origin | Inventory, CSP, SRI, and inspect telemetry |
| Logging IPs and device signals indefinitely | Increases privacy risk and breach impact | Limit retention, access, and purpose |

## 15. Consolidation questions

**Question 1.** What is browser fingerprinting?

**Answer:** A technique that combines browser, device, and network signals to infer or link a browser environment across visits.

**Question 2.** How does a fingerprint differ from a cookie?

**Answer:** A cookie is a stored identifier sent per cookie rules; a fingerprint is derived from environmental signals and can be recomputed after cookies are cleared.

**Question 3.** How does passive fingerprinting differ from active fingerprinting?

**Answer:** Passive uses data already present in requests/handshakes; active proactively calls APIs or renders content to measure differences.

**Question 4.** Does high entropy mean a fingerprint is stable?

**Answer:** No. Entropy relates to distinguishability within a population; stability relates to whether signals remain unchanged over time.

**Question 5.** Why are fingerprints probabilistic?

**Answer:** Multiple browsers can share identical signals, while a single browser can change signals after updates or configuration changes. False matches and false rejections are always possible.

**Question 6.** Does private browsing eliminate fingerprints?

**Answer:** No. It typically isolates temporary storage, yet many browser/device signals remain observable.

**Question 7.** Do VPNs provide full anti-fingerprinting protection?

**Answer:** No. VPNs alter IP or network routing, not necessarily browser version, fonts, screen, WebGL, or locale.

**Question 8.** Does storage partitioning eliminate cross-site tracking?

**Answer:** It reduces correlation based on shared storage/network state, but does not automatically eliminate passive/active fingerprinting.

**Question 9.** Should fingerprints be used as an authentication factor?

**Answer:** No. Fingerprints are not cryptographic proof of identity. They can serve only as a supplementary risk signal.

**Question 10.** What should developers do before collecting fingerprints?

**Answer:** Define the purpose, minimize data, favor feature detection, bound retention/sharing, disclose transparently, and evaluate false positives.

## 16. Summary

Browser fingerprinting combines browser, device, and network signals to probabilistically identify or link an environment. It differs from cookies and storage identifiers because it can be recomputed from environmental traits after stored data is deleted. Fingerprinting can be passive or active, varying in entropy and uniqueness, and is not necessarily stable or unique.

Common surfaces include `User-Agent`/Client Hints, locale, timezone, screen, hardware hints, fonts, canvas, WebGL, audio, and network metadata. Same-Origin Policy, CORS, Permissions Policy, CSP, and storage partitioning address different boundaries; no single mechanism eliminates all fingerprinting.

Users can reduce certain tracking via anti-fingerprinting, limiting third-party scripts, and managing permissions, though private browsing, clearing cookies, or VPNs do not guarantee anonymity. Developers should favor data minimization and feature detection, and avoid using fingerprints as sole authentication or automatic account-locking triggers. When used for fraud prevention, enforce bounded retention, false-positive measurement, transparency, and review processes.

## References

1. [W3C — Fingerprinting Guidance](https://www.w3.org/TR/fingerprinting-guidance/): guidance on reducing fingerprinting surfaces for browsers and the web platform.
2. [W3C — Privacy Principles](https://www.w3.org/TR/privacy-principles/): privacy principles for the web platform.
3. [MDN — Browser fingerprinting](https://developer.mozilla.org/en-US/docs/Glossary/Fingerprinting): concepts and fingerprinting signals.
4. [EFF — Cover Your Tracks](https://coveryourtracks.eff.org/): tool demonstrating how identifiable a browser is across signals.
5. [Tor Browser — Anti-fingerprinting](https://support.torproject.org/anti-fingerprinting/): reducing distinguishability of browser fingerprints.
6. [MDN — User-Agent Client Hints API](https://developer.mozilla.org/en-US/docs/Web/API/User-Agent_Client_Hints_API): Client Hints mechanism and privacy.
7. [MDN — Permissions Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy): restricting access to browser features.

# Privacy budget — limiting data that helps identify browsers

> **Chapter:** Privacy  
> **Objective:** Understand privacy budget in the context of browser fingerprinting; understand what entropy is and why many small attributes can combine into an identifying fingerprint; distinguish the proposed Privacy Budget model from standardized web APIs; grasp techniques for entropy reduction, precision reduction, partitioning, and access gating; evaluate trade-offs between privacy, fraud prevention, and functionality; build a data-auditing workflow and test with DevTools.

## 1. What is a privacy budget?

**Privacy budget** is a proposed model for limiting the amount of information that can be inferred from browser APIs and attributes. The goal is to reduce the ability of a website to collect many small signals and combine them into a highly distinctive browser fingerprint.

A web page can observe many characteristics of a user's environment, such as:

- Screen dimensions, viewport, and device pixel ratio.
- Language, locale, timezone, and date/time formatting.
- `User-Agent` or User-Agent Client Hints.
- Logical processor count, device memory, and hardware capabilities.
- Canvas, WebGL, audio, or font rendering behavior.
- Supported APIs, codecs, media capabilities, and features.

Individual attributes may not identify a person on their own. Yet when combined, a website can construct a fingerprint distinctive enough to link visits.

The privacy budget idea sets a limit on how much distinguishing information a party can obtain from browser signals within a defined scope. Once the limit is consumed, the browser can reduce precision, return generalized values, or restrict subsequent queries.

This is a **privacy design model**, not a universal API a website can call to read a user's budget balance. Do not assume a standard property like `navigator.privacyBudget` exists across all browsers.

## 2. Why do browsers need to limit fingerprinting?

Cookies can be deleted, blocked, or partitioned. However, websites can still identify browsers by combining attributes of the device and runtime environment.

For example, a website collects:

1. Screen size and viewport.
2. Language and timezone.
3. `User-Agent` and platform.
4. WebGL renderer or canvas output.
5. Installed font list or supported codecs.
6. Performance/hardware characteristics.

This combination can be rare within a user cohort and help link browsing sessions, even when cookies differ.

Fingerprinting can serve legitimate purposes such as bot detection or account protection, yet can also enable tracking that is harder to notice and harder to control than standard cookies.

Browser privacy controls aim to reduce websites' ability to observe overly granular signals or correlate signals across multiple contexts.

## 3. How does fingerprinting differ from cookie tracking?

| Characteristic | Cookie tracking | Browser fingerprinting |
| --- | --- | --- |
| Mechanism | Identifier stored in cookies/storage | Derives identifier from browser/device traits |
| User can clear | Usually can clear cookies/site data | No single data item to delete |
| Affected by partitioning | Yes | Can persist if observable signals are not constrained |
| Mutability | Cookie IDs can be rotated | Fingerprints may change when browser/OS updates or environment shifts |
| Risk | Links sessions and activity | Links sessions even without stored identifiers |

A fingerprint is not necessarily a fixed ID. Some systems use probabilities or combine multiple signals to recognize the same browser over time.

Privacy budgets target the amount of observable information rather than controlling only a single ID storage location.

## 4. What is entropy?

In the context of fingerprinting, **entropy** describes the uncertainty or distinguishing power an attribute provides.

If an attribute has few common values, it generally carries little distinguishing information. If it has many rare values with a wide distribution, it can provide much more information.

Illustrative examples:

| Attribute | Observed value | General distinguishing power |
| --- | --- | --- |
| Language | vi-VN | Low to moderate, depending on cohort |
| Timezone | UTC+7 | Low within a geographic cohort |
| Screen width | 1920 | Moderate, depending on measurement and distribution |
| Specific WebGL renderer | Detailed GPU/driver name | Potentially higher |
| Combined attributes | Locale + screen + renderer + fonts | Can rise sharply |

Entropy is often expressed in bits. In an idealized model, a signal carrying 1 bit of information splits two equally probable groups. However, do not mechanically add bit counts across attributes: signals can be correlated, unevenly distributed, or conditional on already-known signals.

## 5. Individual entropy and combined entropy

Suppose most users in a group share the `vi-VN` language and `UTC+7` timezone. Those two attributes do little to distinguish one specific person in the group.

When combined further with:

- A rare screen resolution.
- An uncommon WebGL renderer.
- A distinctive set of codecs or fonts.

The combination can become far rarer.

```mermaid
flowchart TD
  A["Locale signals"] --> F["Fingerprint combination"]
  B["Screen signals"] --> F
  C["Hardware signals"] --> F
  D["Graphics/media signals"] --> F
  E["Browser signals"] --> F
  F --> R["Ability to link visits"]
```

This is why privacy reviews must inspect the overall data an origin and third parties can combine, rather than evaluating each API in isolation.

## 6. The previously proposed Privacy Budget model

Some Privacy Budget proposals for browsers envisioned each website or similar scope having a cap on the information retrievable from fingerprinting APIs.

Conceptual model:

1. The browser identifies a set of APIs/attributes that can expose distinguishing information.
2. Each query or signal group is assigned an estimated privacy cost.
3. The browser tracks total information disclosed within the selected scope.
4. Upon reaching the cap, the browser reduces granularity or restricts further data.

This describes the concept, not an algorithm deployed across all browsers. Defining budget units, calculation scope, signal costs, and exhaustion behavior involves hard design challenges.

Do not build applications depending on a privacy budget balance or an unstandardized API call.

## 7. Privacy Budget is not a universal API standard

The name Privacy Budget appeared in web-platform anti-fingerprinting proposals. However, websites do not have a standard cross-browser API to:

- Read a user's total budget.
- Check how many bits remain.
- Ask the browser to deduct budget.
- Receive consistent budget-exhaustion errors across browsers.

Do not write code assuming:

```js
// Not a universal standard web API.
const remaining = navigator.privacyBudget.remaining();
```

Existing browsers apply differing measures such as `User-Agent` reduction, storage partitioning, API restrictions, permission gating, reducing entropy of select values, or list/policy-based anti-tracking.

When designing applications, feature-detect APIs that actually exist and consult target browser documentation. Treat Privacy Budget as a mental model for data minimization and fingerprinting resistance.

## 8. Distinguishing browser privacy budget from differential privacy budget

The term "privacy budget" is also used in **differential privacy**. The two contexts share related goals yet are not identical:

| Concept | Privacy budget in browser fingerprinting | Privacy budget in differential privacy |
| --- | --- | --- |
| Goal | Limit identifying info inferred from browser APIs | Bound statistical leakage across analyses |
| Unit | Proposed in terms of entropy/signal cost | Typically uses epsilon (and delta) parameters |
| Mechanism | Reducing granularity, restricting, or partitioning APIs | Adding noise and composition accounting per DP mechanism |
| Subject | Browser, origin/site, and API surface by design | Dataset, queries, or analytics pipelines |

Do not use differential privacy's epsilon to compute browser fingerprint bits. Nor should you assume browser Privacy Budget proposals deliver differential privacy guarantees.

## 9. Common sources of entropy

A privacy audit should inspect multiple signal categories:

| Group | Examples | Risk |
| --- | --- | --- |
| Browser identity | `User-Agent`, platform, vendor, Client Hints | Classifies browser/OS and links sessions |
| Display | Screen size, viewport, pixel ratio, color depth | Creates rare combinations |
| Locale | Language, timezone, calendar, number format | Infers region and user traits |
| Hardware | Logical cores, memory, device capabilities | Distinguishes devices |
| Graphics | Canvas, WebGL renderer/extensions | Produces GPU/driver-specific signals |
| Audio | Audio processing/output characteristics | Additional fingerprinting signal |
| Fonts | Font availability/metrics | Distinguishes system configurations |
| Media | Codecs, camera capabilities, supported constraints | Distinguishes browser/device |
| Network | IP, connection hints, timing | Infers region and correlates activity |
| Behavior | Timing, interaction patterns | Can aid profiling |

Not every attribute is exposed directly by browsers or shares equal stability. Some APIs require a secure context, permissions, user activation, or are restricted by browser.

## 10. User-Agent reduction and Client Hints

Traditional `User-Agent` strings can reveal browser, version, OS, and platform in a long string. Browsers may reduce granularity of certain parts to limit fingerprinting.

User-Agent Client Hints supply select browser/platform info via controlled headers or APIs. Higher-entropy hints require explicit request mechanisms and may be governed by browser policy.

Example of a server requesting hints:

```http
Accept-CH: Sec-CH-UA-Platform-Version, Sec-CH-UA-Model
```

This header illustrates only the Client Hints mechanism; which hints a browser sends depends on support, policy, and context. Do not request high-entropy hints without a concrete functional purpose.

Never use `User-Agent` or Client Hints as sole proof of authentication, authorization, or anti-fraud. These values can be absent, reduced, altered, or spoofed by non-browser clients.

## 11. Reducing granularity instead of collecting exact values

One way to reduce entropy is to use only the precision required:

- Use size buckets instead of exact pixels.
- Use locale only at the level needed for formatting rather than collecting every trait.
- Omit GPU renderer if you only need to know whether WebGL works.
- Skip reading core count or memory if it does not affect functionality.
- Request media capabilities only when the user starts a call.

Example bucketing viewport size to select layout:

```js
function getLayoutClass(width) {
  if (width < 600) return "small";
  if (width < 1024) return "medium";
  return "large";
}

const layoutClass = getLayoutClass(window.innerWidth);
```

The application needs only three layout buckets rather than storing exact widths in analytics. Avoid sending raw values when bucketed outputs suffice.

## 12. API restrictions and permission gating

Some sensitive APIs require user permission or user activation. This provides an access-control layer, though not every fingerprinting signal requires permission.

Examples:

- Camera/microphone require browser/OS permission.
- Geolocation requires permission.
- Some device APIs require a secure context and user activation.
- Certain hardware details may be exposed without a prompt.

Do not assume permission prompts solve all fingerprinting. Users may grant permission for a feature without intending for the app to collect extra unnecessary metadata.

Design principles:

1. Invoke APIs only when the feature needs them.
2. Explain the purpose before prompting.
3. Read only minimal attributes.
4. Do not store or transmit data outside the stated purpose.
5. Stop collecting when the feature ends.

## 13. Partitioning reduces cross-site linkability

Storage partitioning isolates third-party state by top-level site. This reduces the ability of a widget to use a shared storage identifier to recognize browsers across multiple websites.

Example:

- Widget `widget.partner.test` is embedded on `shop.example`.
- The same widget is embedded on `news.example`.
- The browser assigns separate per-top-level-site partitions for supported storage types.

Partitioning reduces storage-based linkage, yet does not eliminate all fingerprint signals. If the widget still collects the same combination of canvas, WebGL, locale, and IP, it may still attempt to correlate sessions using those signals.

Therefore, combine partitioning with data minimization, API restrictions, and reduced signal precision.

## 14. Noise and randomization

Some techniques can reduce fingerprint stability by adding noise or randomization to outputs.

General examples:

- Rounding or bucketing values.
- Returning standardized results rather than hardware specifics.
- Adding noise to aggregate statistics.
- Using a value consistent within one partition/session instead of a fresh random value on every read.

Randomization must be designed carefully. If every API call returns an entirely random value, legitimate apps may break and attackers can still average across multiple reads to cancel out noise.

Noise on a single API does not create a differential privacy guarantee. True DP guarantees require an explicit data model, noise mechanism, accounting, and composition analysis.

## 15. Privacy budget and data minimization

Data minimization is the principle of collecting, processing, and retaining only the data necessary for a defined purpose.

An application should ask:

- What does the feature actually need to know?
- Can capability detection replace detailed device identification?
- Can processing stay on the client instead of sending data to the server?
- Can aggregated outcomes be stored instead of raw attributes?
- How long must data be retained?
- Do any third parties receive the data?
- Can users decline while still using core functionality?

Privacy budget is a model for bounding information disclosure. Data minimization is the concrete design practice of reducing data upfront. Both concepts reinforce each other without replacing one another.

## 16. Privacy budget is not a conventional API quota

API rate limits or quotas typically cap call counts, request rates, or resource consumption. A privacy budget focuses on the amount of inferable information.

| Mechanism | Typical unit tracked | Goal |
| --- | --- | --- |
| Rate limit | Requests/second, requests/day | Prevent abuse and protect infrastructure |
| Storage quota | Bytes or capacity | Manage storage resources |
| Permission | Allow/deny decision | Control capability access |
| Privacy budget concept | Modeled entropy/information cost | Reduce fingerprinting |

A website can call an API very few times yet harvest a high-entropy signal. Conversely, reading the same common value repeatedly may add little new information. Thus, counting requests alone does not measure fingerprinting risk.

## 17. Privacy budget and fraud prevention

Some systems need device signals to detect bots, account takeovers, or anomalous transactions. Yet collecting excessive device traits creates privacy risk.

Distinguish between:

- Signals necessary to protect a specific transaction.
- Data needed for telemetry and system reliability.
- Data usable for cross-site user correlation.
- Attributes collected merely because "they might be useful later."

Balancing measures:

- Prefer server-side risk signals with clear purposes.
- Limit retention and access controls.
- Never use fingerprints as the sole factor to block users.
- Provide review/appeal workflows when systems trigger false positives.
- Use coarser or lower-precision signals when sufficient for the use case.
- Separate security data from advertising/analytics data.

A privacy budget does not decide whether a transaction is fraudulent. It is a framework for thinking about information bounds, paired with threat modeling and product requirements.

## 18. Risks of client-side fingerprint measurement

A fingerprinting script can read numerous attributes and send the result to a server. Risk escalates when:

- Collection lacks a clear purpose.
- Raw signals are transmitted instead of needed outputs.
- The same ID is used across multiple domains.
- Data is shared with analytics/ad networks.
- Data is retained long-term or linked to accounts.
- Users are neither informed nor given appropriate choices.

Never build comprehensive fingerprints merely for "user analytics." When required for fraud prevention, define minimal signals and assess disparate impact on users with rare devices or assistive technologies.

## 19. How to audit an application's privacy surface

Inventory the browser APIs and attributes your application actually uses:

| Category | Audit questions |
| --- | --- |
| Navigator | Does it read UA, platform, `hardwareConcurrency`, `deviceMemory`? |
| Screen/window | Does it transmit exact screen dimensions, pixel ratio, or viewport? |
| Graphics | Does it read canvas/WebGL renderer or extensions? |
| Audio | Does it generate an audio fingerprint or measure output? |
| Fonts | Does it probe font availability? |
| Media | Does it call `enumerateDevices` before the user initiates the feature? |
| Network | Does it collect IP, connection type, or timing beyond operational needs? |
| Third-party scripts | Do external scripts collect signals on their own? |
| Storage | Does it use identifiers linking across multiple sites/partitions? |

After auditing, classify each signal:

1. Mandatory for the feature.
2. Helpful, but precision can be reduced.
3. Used only for secondary analytics.
4. Lacks clear purpose and should be removed.

Do not audit only first-party application code. Third-party scripts, analytics SDKs, tag managers, and embedded widgets can also observe the browser surface.

Distinguishing embedding methods is essential: a JavaScript file loaded via `<script src="https://vendor.test/sdk.js">` normally executes in the execution context and origin of the embedding document. That script can access the DOM and APIs permitted to the host page. Conversely, content inside an iframe has its own document and origin, subject to SOP and relevant delegation mechanisms. Adding a third-party script directly to the page therefore grants that code immense trust; use isolated iframes where the product allows, and configure appropriate `sandbox` and Permissions Policy.

## 20. Code audit example: reading only necessary capabilities

Instead of harvesting detailed device parameters, check only the capability needed for the feature:

```js
function getMediaFeatureSupport() {
  return {
    getUserMedia:
      Boolean(navigator.mediaDevices?.getUserMedia),
    getDisplayMedia:
      Boolean(navigator.mediaDevices?.getDisplayMedia),
  };
}

const capabilities = getMediaFeatureSupport();
renderCallOptions(capabilities);
```

This example returns two booleans to decide which options to display. It does not harvest device model, GPU, or core count when the UI does not need them.

If telemetry is required, send capability groups instead of full hardware details—and only with a clear purpose and data policy.

## 21. Code audit example: coarsening precision for analytics

Suppose analytics only needs screen bucketing:

```js
function screenClass(width) {
  if (width < 600) return "mobile";
  if (width < 1200) return "tablet-or-small-desktop";
  return "large-desktop";
}

const event = {
  type: "layout_view",
  screenClass: screenClass(window.innerWidth),
};

sendAnalytics(event);
```

Do not send `screen.width`, `screen.height`, `devicePixelRatio`, and all `navigator` fields if the goal is simply knowing which layout rendered.

Ensure the analytics SDK does not automatically append additional attributes beyond the approved schema.

## 22. Observing browser privacy behavior

Browsers can apply multiple measures:

- `User-Agent` reduction or limiting high-entropy hints.
- Partitioning cookies/storage by top-level site.
- Blocking trackers via lists or heuristics.
- Restricting access to sensitive APIs.
- Standardizing or coarsening select values.
- Changing behavior in private/incognito mode.

There is no immutable universal behavior table across all browsers and versions. Document the exact browser, version, OS, profile mode, and privacy settings during testing.

Applications should not depend on a high-stability fingerprint signal. Browsers can reduce or alter values without notice in ways the application does not anticipate.

## 23. Testing the privacy surface with DevTools

Perform in a lab/staging environment. Never collect fingerprints of real users or send real device data to unauthorized services.

### Step 1 — Locate where browser properties are read

Open DevTools → Sources and search for APIs/properties such as:

- `navigator.userAgent`.
- `navigator.userAgentData`.
- `navigator.hardwareConcurrency`.
- `navigator.deviceMemory`.
- `screen.width` and `screen.height`.
- `devicePixelRatio`.
- Canvas/WebGL APIs.
- Media capabilities and `enumerateDevices`.

Note where data is read, stored, and transmitted.

### Step 2 — Inspect Network

Open DevTools → Network and filter requests to analytics, advertising, or telemetry endpoints. Check whether payloads contain:

- Raw device attributes.
- Fingerprint hashes or identifiers.
- URLs/referrers and campaign IDs.
- Data from third-party scripts.

Do not look solely for literal field names; fingerprints may be sent as hashes or blobs.

### Step 3 — Compare top-level and iframe

Open the same widget at top level and inside an iframe on another site. Observe storage partitions, cookies, and readable browser attributes. Note differences caused by origin, site, permissions, or browser policies.

### Step 4 — Test privacy settings

Compare a standard profile and private mode, or enable tracking protection/third-party cookie blocking in the lab browser. Observe how API values, requests, and storage change.

### Step 5 — Reduce data

Replace exact values with buckets/coarse capabilities in the lab build. Compare whether analytics still answers the product questions.

### Step 6 — Audit third-party scripts

Disable each SDK/third-party script in the lab and compare requests and properties accessed. Document which parties receive data and whether they are necessary.

## 24. Troubleshooting common issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Device property returns `undefined` | Browser unsupported or intentionally reduces/hides property | Feature-detect and avoid depending on that property |
| `User-Agent` differs across browser versions | UA reduction or format changes | Use capability detection and Client Hints when justified |
| WebGL renderer unreadable | Browser privacy controls, GPU context, or policy | Do not treat renderer as mandatory; fall back by capability |
| Fingerprint changes after update | Browser/OS/driver changed | Never use fingerprints as sole stable identifiers |
| Widget receives different state in iframe | Storage partitioning or third-party policy | Design state per partition/top-level site |
| Analytics sends more attributes than expected | SDK auto-collection or tag manager | Review SDK config, schema, and network payloads |
| Certain users flagged as bots | Rare device or privacy tool produces unusual signals | Combine signals, apply review, and offer appeal mechanisms |
| Private mode behaves differently | Browser limits storage/APIs or increases privacy | Provide fallbacks and test explicitly |

## 25. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Privacy Budget is an API built into every browser." | It is a model/proposal; there is no universal balance API for websites. |
| "If individual browser attributes are non-sensitive, combining them is also non-sensitive." | Many small signals can combine into a highly distinguishing fingerprint. |
| "Field entropies can simply be summed." | Signals can be correlated and unevenly distributed; evaluate conditional entropy. |
| "Privacy budget is the same as rate limiting." | Rate limits count requests; the privacy budget concept focuses on information volume. |
| "Browser privacy budget is identical to differential privacy epsilon." | The two models differ in goals, units, and mechanisms. |
| "Blocking cookies stops all fingerprinting." | Browser/API attributes, IPs, and behavior can still produce signals. |
| "Permission prompts protect all fingerprinting APIs." | Many properties require no prompt; data minimization and entropy reduction are needed. |
| "Randomizing every value is sufficient." | Noise can be averaged out and break features; principled analysis is required. |
| "A fingerprint is a fixed ID." | It can change across browsers, OSes, drivers, and environments. |
| "Using fingerprinting for fraud prevention is always justified." | Clear purpose, data limits, bias evaluation, and bounded retention remain necessary. |

## 26. Checklist for designing privacy-aware browser features

- List browser APIs and attributes actually used.
- Define a concrete purpose for every signal.
- Assess signal combinability and conditional entropy.
- Prefer capability detection over device fingerprinting.
- Reduce precision via grouping/bucketing when sufficient.
- Avoid high-entropy APIs unless required for functionality.
- Do not build cross-site identifiers from browser attributes.
- Account for top-level site and storage partitioning in embedded content.
- Govern third-party scripts, SDKs, analytics, and tag managers.
- Do not treat the privacy budget proposal as a universal or guaranteed API.
- Distinguish browser privacy budget from differential privacy epsilon.
- Never use fingerprints as the sole factor to authenticate or block users.
- Bound retention, access privileges, and data sharing.
- Provide fallbacks when browsers reduce/hide properties.
- Test across differing browsers/versions/OSes/privacy modes.
- Document trade-offs between anti-fraud, functionality, and privacy.

## 27. Self-check questions

1. What problem does privacy budget in browser fingerprinting aim to solve?
2. How does fingerprinting differ from cookie tracking?
3. How does entropy describe a signal's distinguishing power?
4. Why can many small attributes combine into a strong fingerprint?
5. How does the proposed Privacy Budget model work at a high level?
6. Why should websites not assume `navigator.privacyBudget` exists?
7. How does a browser privacy budget differ from a differential privacy budget?
8. Which groups of browser APIs can generate entropy?
9. How do `User-Agent` reduction and Client Hints reduce information exposure?
10. How do data minimization and coarse-graining reduce risk?
11. How does storage partitioning limit cross-site correlation?
12. Why does randomization alone not provide a differential privacy guarantee?
13. How do rate limits differ from privacy budgets in units and goals?
14. How should anti-fraud be balanced against privacy and false positives?
15. What steps should be taken when auditing the privacy surface with DevTools?

**Remember:** Privacy budget is a model for limiting the distinguishing information browser APIs can expose, reducing the ability to combine signals into fingerprints. It is not a universal API and is not synonymous with request quotas or differential privacy epsilon. Privacy-aware engineering collects minimal data, favors capability detection, reduces precision, partitions state, governs third-party scripts, and tests on real browsers. Balance security/anti-fraud needs with privacy, bounded retention, and explainability to users.

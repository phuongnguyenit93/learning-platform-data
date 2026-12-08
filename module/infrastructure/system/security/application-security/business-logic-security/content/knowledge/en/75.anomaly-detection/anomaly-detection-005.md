# Anomalous device pattern: Detecting anomalous device patterns

## 1. Objectives and scope

An anomalous device pattern is a usage pattern of one or more device references that differs from the expected behavior of a business flow, user cohort, or observed history. For example: a single device reference associated with many accounts claiming promotions in a short time, an account continuously switching references when requesting refunds, or a familiar session suddenly presenting device evidence that no longer matches.

This lesson belongs to the **Anomaly Detection** chapter of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`. The focus is using device signals to help protect business rules against promotion abuse, approval bypass, price tampering, unauthorized actions, and duplicate requests.

After this lesson, learners can:

- Distinguish a physical device, an app installation, a browser profile, and a device reference in data.
- Identify the source, assurance level, and limits of each signal type.
- Design features by window, baseline, and business context.
- Distinguish anomalous behavior from shared devices, app reinstalls, or collection bugs.
- Apply step-up verification or review with appropriate scope while preserving business invariants.
- Test spoofing, history poisoning, and abuse of device-blocking mechanisms.

Thresholds, windows, and identifiers in this lesson illustrate design concepts only. They must be evaluated against product data before being used to affect users.

## 2. A device in data does not equal one human

### 2.1. Objects commonly grouped under the term "device"

| Object | Example | Relationship to physical device |
| --- | --- | --- |
| App installation | An app install with a local identifier | Can change after reinstall or clearing app data |
| Browser profile | Cookies or local storage of a browser profile | One machine can have many profiles; a profile can be copied or lost |
| Fingerprint | Group of software, configuration, or connection attributes | Can collide across machines or change on the same machine |
| Registered key | Public key linked by the system to a client | Proves key possession per protocol; key protection scope depends on implementation |
| Platform attestation | Check result on app or device environment | Expresses platform conditions within a check context |
| Analytical reference | Normalized or pseudonymized ID used in features | A data linkage key, not self-sufficient proof of identity |

In this lesson, `deviceRef` is a reference whose source and scope have been classified by the system. If the source is only a cookie, a new `deviceRef` appearing only indicates a new reference was observed. It does not prove the customer is using a new physical device.

One machine can be used by many people; one person can use many machines. A fraud ring can also operate many real devices. Therefore, a rule like "one promotion per person" cannot be proven solely by allowing one claim per `deviceRef`.

### 2.2. An anomaly is a hypothesis requiring context

A reference appearing across eight accounts might relate to abuse, or it could be a service counter kiosk. An account showing three references in one day might come from switching browsers, using a phone and laptop, or a newly rolled-out ID mechanism.

What must be evaluated is the relationship between device patterns, evidence type, timing, and high-value actions. Sharing a device to read content carries a different meaning from sharing a reference to submit a burst of reward claims.

## 3. Device patterns worth observing

| Pattern | How it is expressed | Hypothesis to test | Possible legitimate explanation |
| --- | --- | --- | --- |
| One reference, many accounts | Distinct accounts per `deviceRef` in window | Controlling multiple accounts to extract benefits | Household, shared workstation, support desk |
| One account, many new references | Rate of previously unseen references appearing | Account takeover or linkage evasion | Device change, reinstall, cookie loss |
| Switching reference after restriction | Rejection sequence followed by continuing same obligation with another ref | Evading restrictions or probing multiple clients | Buggy app retry or user trying another browser |
| Many high-value actions in short time | Reward claim, order, or refund commands per ref | Automation or flow exploitation | Campaign or authorized batch operations |
| Evidence context mismatch | Proof or verification result not bound to the request | Evidence replay or client identity cloning | Integration bug or system clock skew |
| Sharp divergence from history | Client group shift combined with sensitive action | Hijacked session or altered environment | OS or application upgrade |
| Coordinated pattern across accounts | Multiple similar action sequences with evidenced linkage | Coordination or automation bug | Internal job, testing, or UI rollout |

IP, user agent, and network fingerprints can add context, but should not be treated as multiple independent pieces of evidence if they reflect the same underlying source. Changing IP on a cellular network does not prove a device change; sharing an IP behind NAT does not prove the same physical machine.

For each pattern, define an investigable hypothesis and a proportional response. Do not place devices on long-term blocklists based solely on a single out-of-baseline appearance.

## 4. Signal sources and assurance levels

### 4.1. Client data and fingerprints

User agent, timezone, screen attributes, install IDs, or IDs sent in requests are client inputs. They can be missing, altered, or forged. A long, random-looking ID string does not prove the sender is the legitimate holder of that ID.

OWASP notes that client-side fingerprints and defenses can be spoofed or bypassed, and recommends layered defenses in the [Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html). In a business flow, this means device signals must accompany authorization, state, and benefit-limit checks.

Fingerprints may be suitable for forming similarity-based observation groups. If the method does not guarantee exact linkage, the schema should name it `fingerprintGroupRef` or explicitly record the linkage kind. Do not mix it with a registered key whose possession was proven and count them as the same identifier type.

### 4.2. Registered keys and per-request proofs

A client may register a public key through a controlled workflow. When performing a sensitive action, it proves possession of the private key using an appropriate protocol. If using challenges, specify expiration, replay protection, and binding to the action context.

Context to protect may include tenant, authenticated actor, session, action, target object, and a digest of critical payload fields. A valid proof for login must not automatically be reusable to change the payout recipient of another command.

Proof of key possession indicates the client can use the key at verification time. It does not by itself prove the key is exclusively bound to one physical machine, that the current user is the rightful account owner, or that the business behavior is valid. Additional guarantees depend on how the key is generated, stored, and protected.

Do not treat a request merely citing a registered public key as a proof. If one installation is allowed across multiple accounts, that relationship must be explicitly designed and authorized; do not assume a single human owner from a key alone.

### 4.3. Platform check results

Some platforms provide evidence about the app or device environment. For instance, the [Play Integrity API](https://developer.android.com/google/play/integrity/overview) provides verdicts for evaluating app and device integrity; its documentation recommends combining them with other signals and observing impact before enforcing blocks.

Those results must be verified by the backend according to the provider's protocol, checking context, freshness, and replay protection. They do not guarantee a unique human user or the absence of fraud. A genuine device can still be used to abuse promotions.

Do not assume an environment verdict is a stable device identifier. Also distinguish `NOT_REQUESTED`, `UNAVAILABLE`, `INVALID`, and a valid result failing a specific condition. These states lead to different handling paths.

### 4.4. Backend-observed context

Actors must come from the authenticated context. Tenants must be established and checked by the backend. Command status, amounts, prices, and business outcomes come from authoritative services.

When collecting IPs through proxies, trust only the configured forwarding chain and controlled observation point. When connection traits are measured at a gateway or proxy, record the measurement point; those traits may reflect an intermediary rather than the end client.

## 5. Device observation contract

### 5.1. Linking actions to device provenance

An observation event must contain enough to identify:

- Tenant and actor authorized to be associated with the event.
- Reference kind, generation method, version, and assurance level.
- Business action, command, or related obligation.
- Actual outcome and corresponding timestamps.
- Data quality, proof status, and supplementary sources.
- Event identifier for redelivery deduplication.

Do not attach a victim account to a device history merely because a failed login request typed that account's username. "Targeted account name" and "authenticated actor" are two distinct relationships.

Illustrative example of an observation on a promotion claim submission request:

```json
{
  "schemaVersion": 1,
  "eventId": "DO-921",
  "eventType": "device.business_observation.recorded",
  "producer": "promotion-service",
  "tenantId": "TENANT-A",
  "actorAccountRef": "ACCOUNT-61",
  "requestId": "REQ-212",
  "attemptId": "ATT-212",
  "commandId": "PCMD-19",
  "businessAction": "promotion.claim.submit",
  "campaignRef": "CAMPAIGN-7",
  "outcome": "SUBMITTED",
  "deviceEvidence": {
    "deviceRef": "DREF-42",
    "referenceKind": "REGISTERED_KEY",
    "proofStatus": "VERIFIED_FOR_REQUEST",
    "evidenceVersion": "device-proof-3",
    "referenceKeyVersion": "device-link-key-4",
    "verifiedAt": "2026-11-22T10:00:00.100Z",
    "attestationStatus": "NOT_REQUESTED"
  },
  "observedAt": "2026-11-22T10:00:00.100Z",
  "occurredAt": "2026-11-22T10:00:00.120Z",
  "ingestedAt": "2026-11-22T10:00:00.400Z"
}
```

This reference represents a key whose possession was proven for the request, not a hardware identity assertion. `SUBMITTED` means the claim was saved, not that the promotion has already been granted.

The collector adds `ingestedAt` upon receipt. An authoritative producer records the business operation, yet client-asserted attributes in other event types must still carry their own provenance.

### 5.2. Linkage keys and scope

A device-based feature should have a key containing at minimum:

```text
tenant + purpose + referenceKind + referenceVersion + deviceRef
```

Depending on how references are generated, include pseudonymization key versions or rotation metadata. If cross-tenant analysis is required, build a dedicated authorized scope rather than arbitrarily dropping tenant from the key.

Missing references must not be placed into a catch-all bucket like `deviceId=unknown` where every account in the bucket appears to share a device. The system must represent missing data quality explicitly and avoid fabricating device links.

## 6. Designing features around behavioral patterns

### 6.1. One reference linked to multiple accounts

Illustrative feature:

```text
accounts_per_device_10m(d, tenant, t)
  = number of distinct actorAccountRefs from eligible observations
    matching reference d and tenant,
    with occurredAt in (t - 10 minutes, t]
```

"Eligible" must be defined clearly: authenticated actor, valid source, matching evidence kind, and appropriate outcome. Requests that merely assert a username must not be mixed into the authenticated-account counter.

A separate feature can count accounts targeted in failed login attempts, with distinct naming, provenance, and confidence. It does not prove the device successfully accessed all those accounts.

### 6.2. Rate of high-value actions

```text
promotion_commands_per_device_10m(d, campaign, t)
  = number of distinct new commandIds validly submitted
    for the specific campaign and defined window
```

Counting HTTP requests makes network retries inflate the count. Counting broker messages makes redeliveries inflate the count. If the goal is observing benefit grants, use a separate feature counting confirmed grants by command or obligation rather than treating claim submissions as benefits received.

Account count and command count may come from the same set of events. Do not treat them as two completely independent pieces of evidence when assessing pattern strength.

### 6.3. Reference novelty for an account

An appropriate definition is "no eligible observation of the account–reference pair in history available prior to evaluation time." Define how long history is retained and the criteria for an observation to become trusted familiar history.

Processing order matters greatly: if history is updated first and then queried for novelty, every first request may look already familiar. Read a snapshot prior to the current observation or explicitly exclude `currentObservationId` from the calculation.

Having no historical data must be distinct from having history where this ref has never appeared. New accounts, recently expired history, or incomplete pipeline coverage require separate quality flags.

### 6.4. Rate of reference turnover

You can track new references for an account over 30 minutes or the ratio of new references to sensitive operations. If sample counts are too small or the denominator is 0, mark the rate as insufficient data per contract rather than dividing arbitrarily or filling in 0.

A sudden spike across many accounts on the same app version may be an SDK bug generating a new ID on every launch. Check recent rollouts before concluding an account takeover campaign.

### 6.5. Assurance and context shifts

A request that previously carried valid proof but now arrives without proof is worth examining. Distinguish unsupported clients, service outages, expired evidence, and invalid proofs.

Sharp changes in user agent or IP-inferred location only provide supplementary context. Do not treat them as conclusive proof of switching physical devices or traveling. Evaluating sensitive actions requires combining authoritative sources and relevant history.

## 7. Baselines, comparison groups, and illustrative thresholds

### 7.1. Comparing against the right cohort

Baselines should separate groups with different behaviors, such as web vs. app, new installs vs. returning users, and personal devices vs. registered service counter machines. Activity that is normal for one group can be an outlier for another.

For each group, track sample size, time-of-day distributions, campaign shifts, and source quality. Do not blend disparate groups into one baseline and conclude a less common group is anomalous.

For small groups or new devices, explicitly represent missing history. Policy may opt for additional verification on sensitive actions, without presenting that outcome as proven deviation from an individual baseline.

If a shared-device label is verified by operations, that label needs an owner, scope, and review expiration. Clients must never be allowed to send `sharedDevice=true` to receive exemptions.

### 7.2. A rule to route for review

Suppose the product trials a rule:

```text
If data is sufficiently fresh and properly scoped,
   the current reference has a valid per-request proof,
   at least 5 distinct authenticated accounts are linked within 10 minutes,
   and at least 8 new promotion claim commands occur in the same campaign,
then route the current command to review per policy.
```

The numbers 5, 8, and 10 minutes are illustrative only. This rule identifies a pattern to review; it does not conclude the five accounts belong to one human. For a legitimate shared machine, review may lead to approval; for lower-assurance sources, apply an appropriate handling method instead of the same restriction level.

If a feature is computed approximately, metadata must declare it an estimate and note its error bounds. Never use an approximate distinct counter to enforce hard invariants like spend limits or benefit grant quotas.

### 7.3. Do not let the baseline automatically learn abuse

If every observation enters "normal" history immediately, attackers can generate activity gradually to dilute anomalies. Define baseline update rules, quarantine data under investigation, and monitor distribution shifts.

Conversely, using only cases previously allowed through by the system as valid data can lock old rule biases into the baseline. Evaluation needs proper label sources, sampling methodology, and clear limits on conclusions.

## 8. Computation architecture and device-based decisions

### 8.1. Illustrative processing flow

```mermaid
flowchart TD
    A[Request and client evidence] --> B[Authenticate actor and verify evidence]
    B --> C[Normalize reference by tenant, kind, and version]
    C --> D[Read features prior to current observation]
    D --> E[Evaluate pattern and data quality]
    E --> F[Decide per policy]
    B --> G[Eligible business events and observations]
    G --> H[Deduplicate redeliveries and update windows]
    H --> I[(Versioned history and features)]
    I --> D
    F --> J[Apply to specific command and context]
    J --> K[Audit, review outcomes, and quality feedback]
```

The illustrative flow uses history prior to the current observation. If a product opts to include the current request, define that addition explicitly and ensure it is not double-counted when the corresponding event arrives later.

Events proving committed changes can use a transactional outbox. Rejected attempts need an appropriate logging channel so they do not vanish when a transaction rolls back. Collectors must authenticate producers and preserve evidence classification, avoiding treating a client claim as an authoritative device event.

### 8.2. Java pseudocode evaluating a pattern

The snippet below illustrates producing a device evaluation result; it does not authorize granting a promotion. Types and functions are pseudocode and do not run standalone.

```java
DeviceRiskResult evaluateDevicePattern(
        TrustedRequestContext context,
        PromotionCommand command) {

    DeviceEvidence evidence = context.verifiedDeviceEvidence();
    if (evidence == null || !evidence.hasUsableReference()) {
        return DeviceRiskResult.unknown("DEVICE_REFERENCE_MISSING");
    }

    ScopedDeviceKey key = ScopedDeviceKey.fromTrustedContext(
            context.tenant(), evidence);
    DeviceFeatures features = featureStore.readPriorSnapshot(
            key, command.campaignId(), context.currentObservationId());

    if (!features.isFreshAndComplete()) {
        return DeviceRiskResult.unknown("DEVICE_FEATURES_UNAVAILABLE");
    }

    if (!evidence.isProofVerifiedFor(context, command)) {
        return DeviceRiskResult.signalOnly(
                "DEVICE_ASSOCIATION_REQUIRES_MORE_EVIDENCE",
                features.snapshotId());
    }

    if (features.distinctAccounts10m() >= 5
            && features.distinctPromotionCommands10m() >= 8) {
        return DeviceRiskResult.reviewSuggested(
                "MULTI_ACCOUNT_PROMOTION_PATTERN",
                command.id(), command.version(), features.snapshotId());
    }

    return DeviceRiskResult.noAnomalyObserved(features.snapshotId());
}
```

`readPriorSnapshot` has a contract specifying data readiness time, window bounds, and exclusion of the current observation. `isProofVerifiedFor` must verify evidence bound to the right context, not merely a client-supplied boolean.

`UNKNOWN` does not mean low risk. `signalOnly` also does not mean confirmed fraud. A separate policy decides how to handle missing or weak evidence, which may vary with action sensitivity.

`noAnomalyObserved` only means this rule saw no defined pattern in available data. It does not grant permission, bypass promotion eligibility checks, or guarantee the account has not been taken over.

### 8.3. Limits of asynchronous decisions

Features can lag behind requests. Two concurrent requests can both read a stale snapshot and miss each other. Therefore, pattern detectors must never replace hard limits requiring transactions or atomic updates.

For example, if each account may receive only one benefit in a campaign, enforce a constraint by account–campaign or the corresponding business obligation. Switching device IDs, omitting fingerprints, or coming from multiple machines must still fail to break that invariant.

## 9. Applying decisions to state machines and business rules

An illustrative promotion claim flow:

```mermaid
stateDiagram-v2
    [*] --> PENDING_CHECKS
    PENDING_CHECKS --> PENDING_REVIEW: Policy requires review
    PENDING_CHECKS --> READY_FOR_GRANT: All conditions met
    PENDING_CHECKS --> REJECTED: Business condition failed
    PENDING_REVIEW --> READY_FOR_GRANT: Valid review and all conditions met
    PENDING_REVIEW --> REJECTED: Authorized rejection decision
    READY_FOR_GRANT --> GRANTED: Re-verify and grant atomically
    GRANTED --> [*]
    REJECTED --> [*]
```

`READY_FOR_GRANT` requires both business eligibility and an appropriate risk handling outcome. Before granting, the backend re-verifies object-level authorization, state, version, and obligation availability.

Invariants to preserve may include:

- The actor operates only on accounts or records within their authorized scope.
- Prices, amounts, and promotion values are calculated by the server per policy.
- Obligations are consumed only the permitted number of times, even under concurrent requests.
- Actions requiring approval execute only after valid approval bound to the exact content.
- Retrying the same command never grants duplicate benefits or creates extra monetary executions.

A device previously recorded as good does not bypass these invariants. A reviewer clearing a device hold also does not gain authority to alter prices or limits.

When applying a decision, re-check command version and critical fields. A decision for claiming a promotion does not automatically carry over to changing a payout recipient or refunding a different amount.

For refunds, device data does not resolve unknown external provider outcomes. The backend still maintains reservations, execution references, and reconciliation rather than issuing a new refund simply because the customer switched devices to resubmit.

## 10. Reference spoofing, history poisoning, and false blocking

### 10.1. Attaching bad activity to someone else's reference

If a system lets any request self-declare a `deviceId` and uses it to lock all linked accounts, an attacker can send abusive traffic under a copied ID and disrupt other users.

Controls must include assurance classification, relationship verification when needed, impact scoping to the command or actor, and review before broad actions. Never let unverified claims create trusted associations in device history.

Stronger proofs reduce link spoofing, yet shared devices still exist. Therefore, locking all linked accounts requires independent authority and evidence—never infer it from a single fan-out rule alone.

### 10.2. Rotating IDs and continuously creating new devices

Abusers can clear local storage, switch browser profiles, or spin up multiple app installs. Do not treat every new reference as a new human eligible for benefits.

Enforce limits by account, campaign, obligation, and authoritative attributes the product is legitimately permitted to use. Device signals help spot supplementary patterns, but cannot establish an absolute human identity.

If a device claim is invalid, do not auto-register it as a "trusted new device" just to let the request continue. Registration, authentication, and authorization flows need distinct boundaries.

### 10.3. Proof replay

Previously valid evidence can be reused for another request if it lacks context binding or freshness checks. Protocols must prevent replay per platform design, validate challenges or bound payload fields, and restrict cross-purpose reuse.

Audits only need to retain verification status and references required by policy; never copy tokens, private keys, or session secrets into every event.

### 10.4. Flooding the feature store and fake warm-up

Millions of random IDs can spike cardinality, history storage, and distinct-counting overhead. Enforce schemas, length caps, quotas, rate limits, and retention policies tiered by trust level.

If a "familiar device" is updated by a single low-assurance request, attackers can warm up history before taking sensitive actions. Define qualification criteria and effective timing for familiar status separately from a single raw observation.

## 11. False positives, false negatives, and distribution shifts

### 11.1. Legitimate cases easily flagged

| Case | Misleading pattern | How to evaluate |
| --- | --- | --- |
| Household sharing one machine | Many accounts per ref | Check action types and other evidence; do not equate to one person |
| Service counter or shared kiosk | Many assisted users on same client | Verified operational context and appropriate permissions |
| Reinstall or cleared data | New reference on existing account | Verify account relationship; do not assume new device equals fraud |
| App or browser update | Fingerprints shift across the board | Check collector version and rollout timing |
| Tracking-restricted browser | Missing or lower-entropy attributes | Represent missing data and use appropriate verification |
| Multi-device user | Reference fan-out per account | Compare history and action sensitivity |
| Network errors causing retries | Many attempts close together | Count commands and replay outcomes separately |

### 11.2. Behaviors that can slip past

Real devices running valid apps with valid proofs can still be used across multiple accounts for abuse. An attack spread evenly across many machines may not produce high fan-out per ref. Hijacked accounts can also operate from environments very similar to historical ones.

Therefore, monitor product rules, obligation links, transaction behavior, and investigation outcomes. Never describe a verified device as a completely safe device.

### 11.3. Distinguishing behavioral shifts from measurement bugs

If right after a release the rate of "new devices" jumps across all users on that version, check the SDK, cookies, normalization logic, and pseudonymization keys. Changes in ID generation can break linkage without any real change in physical devices.

Keeping collector version, reference kind, key version, and cohort in the data helps catch measurement bugs. Alert spikes can originate in telemetry rather than user behavior.

## 12. Time, deduplication, and feature quality

### 12.1. Windows and late events

Specify clearly whether windows use `occurredAt` or receipt time, accepted lateness, and how outcomes are updated. Never rely on unverified client timestamps as the sole source of business ordering.

A snapshot should record computation time, data readiness time, and statuses such as `AVAILABLE`, `STALE`, `PARTIAL`, `MISSING`, or `INSUFFICIENT_HISTORY`. Missing data must not default to a clean history.

When re-evaluating past decisions, use only data available at that time. Late-arriving events or subsequent investigation labels do not become signals the system knew earlier.

### 12.2. Handling redeliveries and retries

Broker redelivery of the same event must not increment account or command counts. Require producer and event IDs, and ensure processed markers remain consistent with feature updates.

Request retries are distinct attempts that may share the same command. One device sending three requests for an existing claim must not count as three new benefits. Conversely, three distinct commands contending for the same obligation must link by obligation to detect or block accurately.

When replaying history to rebuild baselines, do not add that data a second time into online windows. Use a versioned rebuild pipeline or a separate namespace.

### 12.3. Availability of signal services

When the feature store or device verification service fails, preserve an explicit error status and execute a fallback policy proportional to action sensitivity. Options include proceeding with limits, step-up verification, routing to review, or waiting for data.

Whichever path is chosen, the business service still enforces authorization, state machine, limits, and idempotency checks. Fallback paths must never drop approvals or treat unverified device claims as verified evidence.

## 13. Protecting device data

### 13.1. Purpose-limited minimal collection

Adding more attributes may boost linkability while also increasing tracking risk and drift. Specify which pattern each attribute serves, how long it is retained, and who can read it.

The W3C Privacy Working Group discusses privacy impacts and principles for minimizing fingerprinting surface in [Mitigating Browser Fingerprinting in Web Specifications](https://www.w3.org/TR/fingerprinting-guidance/). Although written for Web API designers, the principle of collecting only necessary detail applies directly when designing anti-abuse signals.

Do not collect full installed-software lists, hardware properties, or granular signals by default merely because they are accessible. If coarser device groups or verification outcomes meet the need, prefer less granular data.

### 13.2. Pseudonymization and linkage boundaries

An analytical reference can be generated via HMAC with a protected key:

```text
deviceRef = HMAC(
  K_version,
  Encode([purpose, tenantId, referenceKind, normalizedReference])
)
```

`Encode` must use unambiguous type and length framing. Never use ambiguous string concatenation. Low-entropy inputs should not merely be plain-hashed and assumed hard to reverse.

HMAC provides linkability within the designed scope; it does not render data fully anonymous. Rotating keys produces new outputs for the same underlying reference. Plan transitions and metadata so key rotations are not miscounted as new physical devices.

Never place raw private keys, authentication tokens, or session cookies in the feature store. For public keys and raw inputs, determine whether the feature store actually needs raw values or only references.

### 13.3. Authorization and data lifecycle

Viewing devices of an account must enforce object-level authorization. A customer-facing device management UI must never leak other accounts linked observationally via the same reference.

If a user revokes a device registration, enforce corresponding permission or session revocation per design. Risk history and retention data follow their own lifecycles; display, deletion, and retention must be managed clearly without creating false impressions about active access status.

Monitor reads, exports, retention, replicas, and derived data. Labels like "suspicious device" also require provenance, timestamps, and review mechanisms; avoid turning stale suspicion into permanent, unexplainable restrictions.

## 14. Walkthrough of three handling scenarios

### 14.1. Multi-account promotion claim pattern

In the 10 minutes prior to the current request, a key reference with valid per-request proof is linked to eight authenticated accounts and 12 new commands in the same campaign. The snapshot is fresh and properly scoped.

The illustrative rule in Section 7 recommends reviewing the current command. Audit logs record the snapshot, evidence kind, rule version, reason code, and command version. The system has not concluded the eight accounts belong to one person.

If investigation confirms abuse, handle benefits per policy. If it is a legitimate shared support workstation, record the finding and revisit policies or cohorts with proper authority. Do not alter history to pretend the pattern never occurred.

### 14.2. App reinstall and retried request

A customer reinstalls the app, gets a new reference, and submits the same claim three times due to dropped responses. The backend recognizes the same command, creates one claim, and logs two replay attempts per contract.

The signal is a new reference and retry behavior, not three benefits or three devices. If a sensitive action requires additional verification, that verification binds to the specific account and command. Afterward, the backend still checks prices, promotion eligibility, and remaining obligations.

### 14.3. Collector bug rotating every reference

After an SDK update, most users on one app version generate a new ID on every request. New-reference rate and cardinality jump together, while command counts and grant outcomes do not rise proportionally.

Operations correlates by collector version, confirms the measurement bug, contains the affected rule's impact via an audited process, and fixes the telemetry source. Business invariants remain intact on the backend throughout.

This scenario illustrates why both data and telemetry health must be monitored. Automatically locking every account with a new reference would cause a widespread outage driven by the detector itself.

## 15. Testing and operations

Tests should use simulated data in a controlled environment, inspecting features, decisions, state machines, and actual effects.

| Test scenario | Outcome to prove |
| --- | --- |
| Client sends `trustedDevice=true` | Does not raise assurance or bypass business checks |
| Request uses someone else's `deviceRef` without proof | Does not create trusted linkage or broad locks from that claim |
| Replaying proof for another command or tenant | Rejected by context binding |
| Expired proof or already-used challenge | Not accepted as a fresh valid verification |
| One device shared by multiple valid accounts | Semantically accurate signal, proportional response, and review path |
| One account using multiple browsers or reinstalling app | Does not automatically equate multiple references to multiple humans or fraud |
| All device signals missing | Does not lump all users into one shared-device bucket |
| History updated before evaluating reference novelty | Test catches wrong order; calculation uses history prior to current observation |
| Broker redelivers same event | Does not increment account or command counts |
| Three retries of same command | Command feature increments once; attempts and replays distinguished |
| Two concurrent commands competing for same benefit | Business constraints prevent over-consumption even if features lag |
| Switching `deviceRef` to reclaim same promotion | Cannot bypass account–campaign or obligation limits |
| Late events or future timestamps | Windows and quality handled per contract |
| HMAC key rotation or fingerprint version change | Linkage break scope is explicit; not silently counted as multiple physical devices |
| Flood of random IDs or oversized values | Resource limits enforced and operational signals emitted |
| Feature store or verification service failure | Quality reported accurately; fallback path preserves invariants |
| Device has valid verdict yet action lacks authorization | Backend still rejects per object-level authorization |
| Risk hold cleared yet approval missing | Does not transition to grant or payout violating workflow |
| Device UI for account A | Does not expose linked account B from analytical data |
| New collector rollout shifts global patterns | Versioned rollout detected and rule impact contained safely |

An appropriate operational sequence:

1. Select a high-value flow and a specific abuse hypothesis.
2. Define references, sources, assurance levels, and tenant scope.
3. Build features with clear units, windows, readiness timestamps, and quality states.
4. Observe by cohort before enforcing restrictions; inspect shared devices and missing data.
5. Apply actions to the specific command and context, keeping business checks independent.
6. Monitor audits, review outcomes, false positives, and signal-source errors.
7. Revisit baselines, thresholds, collector versions, and data lifecycles as the product evolves.

Useful metrics include coverage by evidence kind, invalid or missing proof rates, new-reference rate per app version, cardinality, feature lag, commands routed to review, and confirmed outcome rates after sufficient observation time.

Every conclusion should state clearly what is known: which reference kind was linked, what actions occurred, whether data was complete, and which objects the decision affected. That discipline enables device signals to protect business logic while keeping measurement limits in clear view.

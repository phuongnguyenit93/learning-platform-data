# Carrier change detection in account recovery

## 1. What question do carrier signals help answer?

**Carrier change detection** identifies whether a phone number used for account recovery shows signs of changing service providers by comparing comparable observations or consuming porting event data from appropriate sources.

A phone number can remain unchanged while the destination receiving SMS and voice calls shifts. For password, MFA, passkey, or authentication device recovery flows, this matters because whoever is currently receiving OTPs might no longer be the person who registered the number on the account.

Number porting is a legitimate activity. However, attackers can impersonate customers to port a number to a provider and device they control. The FCC distinguishes this from SIM swap hijacking while noting both can route victim messages and calls into attackers' hands. [Source: FCC, description of SIM swap and port-out fraud](https://docs.fcc.gov/public/attachments/FCC-23-95A1.pdf).

Accordingly, this lesson applies the principle: **carrier changes are a risk assessment signal; they neither prove fraud on their own nor verify identity**.

For example, someone who recently switched carriers for a better plan and then forgot their password may need legitimate recovery assistance. That same signal, paired with an unfamiliar device and a request to strip all MFA, may demand independent evidence before proceeding.

## 2. Distinguish changes that are commonly conflated

| Phenomenon | What can change | What must not be inferred |
| --- | --- | --- |
| Number porting | Service provider linked to the same phone number. | User changed numbers or account takeover occurred for sure. |
| SIM/eSIM replacement | Binding between subscriber number and SIM, possibly within the same carrier. | The carrier necessarily changed. |
| Roaming | Network the device is attached to while roaming. | Subscriber changed service providers. |
| Device swap | Device holding the SIM or account. | Porting or unauthorized SIM swap occurred. |
| Rebranding or mapping changes | Display name, corporate entity, or how a data source describes the network. | An individual subscriber porting event took place. |
| Number reclamation and recycling | Who holds authorization to use the number may change. | Detectable reliably via carrier name comparison alone. |
| Call forwarding | Call receiving destination may differ. | SMS and carrier necessarily underwent the same change. |

An intra-carrier SIM swap may leave carrier lookup unchanged. Conversely, a brand rename can change display strings even when the subscriber went nowhere.

CAMARA describes the SIM Swap API as a source for SIM changes bound to a phone number, potentially returning change timestamps or windowed booleans. That is a different signal type from carrier history and must be kept separate in risk models. [Source: CAMARA Sim Swap](https://camaraproject.org/sim-swap/).

### Why switching SMS to voice calls does not create independent evidence?

If the same phone number has been ported without authorization, the party controlling the number can receive both SMS and voice calls. Calling to read an OTP to that exact number does not resolve doubts about number control.

An independent channel must rely on another established root of trust, such as a working passkey or an appropriate backup recovery mechanism. If the user lost all those factors, a dedicated supplementary verification process is needed; never treat voice as a stronger factor merely because delivery differs.

## 3. Before comparing, clarify which carrier the data describes

A field named `carrier` does not necessarily carry the same meaning across sources.

| Data type | Possible meaning | Usage |
| --- | --- | --- |
| Original block allocator | Issuer of the original number block. | Aids classification; insufficient to determine current carrier after porting. |
| Current service provider | Entity currently serving the number as defined by the source. | Usable for comparison if coverage and freshness fit. |
| Serving access network | Network the device is currently connected to at observation time. | Must be separated from subscriber provider during roaming. |
| MVNO host network | Underlying network utilized by a mobile virtual network operator. | Do not assume identical to the subscriber's brand or contract. |
| Routing metadata | Entities or network nodes involved in traffic transit. | Do not auto-interpret as evidence of a carrier port. |
| Porting event | Source reports the number was ported, potentially with a timestamp. | Stronger than name inference, yet still requires source and semantics checks. |

Number prefixes and countries do not prove the current carrier. IP addresses, browser languages, or Wi-Fi names also cannot substitute for phone number data.

When integrating a source, determine:

- Which field is a display name and which is a comparable identifier.
- Whether the source accounts for porting or only infers from prefix allocations.
- Whether the data refers to the subscriber's provider, host network, or access network.
- Which countries, line types, and carriers are supported.
- What time the data reflects and what update latency the source documents.
- What `null`, missing fields, missing permissions, and transient errors mean.

For instance, Twilio's Line Type Intelligence documentation treats carrier name, MCC/MNC, and line type as separate fields; some line types have `null` carrier fields. Therefore, adapters must never treat `null` as "carrier unchanged". Those fields also do not independently supply porting history. [Source: Twilio Line Type Intelligence](https://www.twilio.com/docs/lookup/v2-api/line-type-intelligence).

This lesson does not assume every source offers identical porting history APIs, event timestamps, or coverage. Data structures below are illustrative internal models, not mandatory provider schemas.

## 4. Build observations with explicit provenance and timestamps

Retain data-quality metadata alongside results instead of storing only a carrier name string.

A normalized observation might contain:

| Group | Illustrative fields | Purpose |
| --- | --- | --- |
| Number binding | `phone_binding_id`, `binding_version` | Ensure checking the exact number bound to the account. |
| Provenance | `source_id`, `source_schema_version` | Track where data and contract originated. |
| Network | `network_id`, `network_id_type`, `network_role` | Compare matching identifier types and network roles. |
| Normalization | `mapping_version`, `display_name` | Separate display labels from identifier canonicalization rules. |
| Query outcome | `result_status`, `coverage_status` | Distinguish available data, missing data, missing permissions, and errors. |
| Timestamps | `queried_at`, `data_as_of`, `received_at` | Separate query time from actual data freshness. |
| Event, if available | `port_event_at`, `event_reference` | Preserve source-reported change time and reconciliation trace. |

`queried_at` is when the system sent the lookup. It does not prove carrier data was updated at that moment. `received_at` likewise only marks when the response arrived.

If a source omits `data_as_of`, keep it unknown or use the source's committed freshness contract. Never populate that field with the current time to make observations look fresher.

Event timestamps, if present, require format, timezone, precision, and sanity checks. An anomalous timestamp in the future is a data error signal to handle, not a reason to compute negative waiting times.

MCC and MNC should be stored as strings with proper formatting rules to avoid dropping leading zeros or making variable-length codes ambiguous. Having standard codes alone does not resolve MVNO, data source, or network role differences.

## 5. Establish baselines without auto-validating whoever holds the number

A **Baseline** is a chosen observation benchmark for comparison. It is not a permanent assertion that whoever receives messages is the account owner.

When binding a recovery number, the system must run an appropriate enrollment flow: verify modifier authority, verify the number, assess risk, and store the binding version. Accepting a new number from an unauthenticated requester and immediately saving it as the baseline could let subsequent checks return "stable" on the attacker's own number.

Separate at least two data records:

- **Latest observation:** the most recent actual record from a source, even when showing a suspicious change.
- **Approved baseline:** a reference benchmark with explicit update rules and approval evidence.

A lookup returning carrier B instead of baseline A must be preserved for investigation. It should not overwrite baseline A before risk decisions finish.

Updating the baseline on every request would flag a change on the first request after a port-out, while the second request would compare B against B and appear safe. An attacker would only need to retry to erase the risk indicator.

Baseline promotion rules may require independent evidence or an appropriate review flow. Record reason, time, policy version, and verification source; never rely solely on one OTP to a suspected number to approve a new state.

When a user replaces their phone number entirely, create a new binding version. Never compare the old number's carrier with the new number's carrier and report "carrier changed" as though a port-out occurred.

## 6. Comparisons have more outcomes than true or false

A binary `carrier_changed = false` cannot distinguish missing data from observing no change.

States like these can be used:

| Outcome | What can be stated |
| --- | --- |
| `DIFFERENT_NETWORK` | Two comparable observations show differing provider identifiers. |
| `SAME_NETWORK_OBSERVED` | No difference observed between eligible observations. |
| `NO_BASELINE` | No suitable baseline exists for this binding version yet. |
| `UNKNOWN` | Insufficient data or quality to conclude. |
| `NOT_COMPARABLE` | Data exists, but network roles, identifier spaces, or semantics cannot be equated. |
| `INCONSISTENT` | Authoritative observations or event records conflict and need reconciliation. |

`SAME_NETWORK_OBSERVED` does not mean "number owner verified". Nor does it rule out intra-carrier SIM swaps, number recycling, or A → B → A hops between observations.

An illustrative comparison algorithm:

```text
compareCarrier(binding, baseline, current, timePolicy):
    if baseline does not match binding.id and binding.version:
        return NO_BASELINE

    if current does not match binding:
        return UNKNOWN with reason BINDING_MISMATCH

    if data missing, unauthorized, or lookup failed:
        return UNKNOWN

    if baseline/current fail quality requirements:
        return UNKNOWN

    if network roles or identifier spaces are incompatible:
        return NOT_COMPARABLE

    if unresolved conflict exists across sources:
        return INCONSISTENT

    if the two canonical identifiers differ:
        return DIFFERENT_NETWORK

    return SAME_NETWORK_OBSERVED
```

In this algorithm, "meets quality requirements" depends on observation type. A baseline can be an older historical anchor; the current observation must be fresh enough for the pending action. Never force historical baselines to match real-time freshness requirements, which would erase every useful comparison.

Normalizing casing, spaces, or brand names alone does not produce a canonical identifier. A managed mapping scoped by source, network role, and version is needed. Without reliable mapping rules, the right result is not comparable.

When migrating data providers, reconcile or shadow-run within permitted scope before deciding on new data. Do not interpret every discrepancy caused by switching sources as a wave of users porting simultaneously.

### Keep direct event signals separate

If an eligible source reports porting events, store that signal alongside snapshot comparisons. It can surface information two snapshots miss.

For example, baseline A and current A do not rule out an A → B → A port in between. Conversely, a very old event does not prove a fresh change immediately prior to recovery.

Combining both signal types must consider timestamps, scope, and provenance; never arbitrarily prioritize a field simply because it contains "fraud" in its name.

## 7. Do not equate "just detected" with "just ported"

Suppose the system holds two reliable observations of the same carrier type:

```text
Nov 01 at 08:00: observation A
Nov 21 at 08:00: observation B
Nov 23 at 08:00: user requests recovery
```

With snapshots alone, the system sees a difference between A and B. It does not know precisely when the event took place.

Provided the data accurately reflects the recorded timestamps, at least one change happened between the two observations. If data carries latency, the inference window must include that uncertainty. The system must never label it "ported two days ago" by taking the arrival time of snapshot B.

Three timestamps often misused:

| Timestamp | Meaning |
| --- | --- |
| `event_occurred_at` | Event timestamp per the source, if genuinely available. |
| `change_first_observed_at` | When the application first saw data differing from baseline. |
| `decision_at` | When the system evaluated risk for the action. |

If policy requires "no port within window W", sparse snapshots may be insufficient to prove that condition. The result must preserve uncertainty and route to appropriate handling.

Likewise, never assume lacking a webhook means no event occurred. Subscriptions may be inactive, coverage missing, pipelines dropping events, or events still in transit.

### Design waiting periods with clear start anchors

A hold window may start from a sufficiently trusted event timestamp or from first observation depending on policy. Both carry different meanings and must be stated explicitly.

Do not restart the entire hold window every time the user retries if that lets an external actor prolong lockouts indefinitely. At the same time, completing a waiting period does not prove whoever holds the number is the account owner.

For sensitive actions like stripping MFA or replacing all passkeys, independent evidence may still be needed after a hold window. Aging signals only change risk levels per policy; they never turn a compromised channel into a trusted one.

## 8. Translate signals into scoped recovery decisions

Separate **observation**, **classification**, and **action decision** layers.

An illustrative policy table:

| Scenario | Possible handling path | Conditions to keep |
| --- | --- | --- |
| No change seen; data fresh enough; other risks low | Proceed to OTP step if channel permitted by policy. | OTP only proves channel control at that time. |
| Recent change reported by suitable source | Require independent evidence or hold sensitive step. | Never re-use the suspected number as sole evidence. |
| Difference exists with unknown timing | Treat as a signal carrying uncertainty. | Never fabricate the event age. |
| Brand name changed only; identifier and semantics unchanged | Handle via verified mapping. | Do not ignore real differences when mappings are unclear. |
| Missing baseline or unsupported data | Follow missing-signal policy. | Never convert `UNKNOWN` into low risk. |
| Conflicting sources or malformed data | Reconcile, bounded re-check, or alternative verification path. | Never pick the most convenient result to pass. |
| Carrier change paired with SIM swap, unfamiliar device, and MFA removal | Tighten recovery conditions per aggregate risk. | Never leak signal details to unauthenticated users. |

These are illustrative design choices, not mandatory thresholds for every product. Time windows, risk tiers, and evidence requirements must align with action impact.

An `ALLOW_PHONE_PROOF` outcome only permits performing the phone proof step within defined scope. It is not equivalent to `ALLOW_ACCOUNT_RECOVERY`, nor authority to remove MFA, issue sessions, or change destinations.

When supplementary verification is required, remaining factors, pre-issued backup codes, or an appropriately controlled support process can be used. Never demand one document type universally, and never let support bypass policy merely because a caller says they just ported legitimately.

## 9. Place detection at the right step in the flow

An illustrative flow:

```mermaid
flowchart TD
    A[Recovery request] --> B[Throttle load and locate registered channel]
    B --> C[Read phone binding version]
    C --> D[Fetch fresh observation and compare with baseline]
    D --> E[Evaluate with other risk signals]
    E --> F{Policy permits next step?}
    F -->|Allow phone proof| G[Issue scoped OTP]
    F -->|Need extra evidence| H[Independent verification or hold]
    F -->|Insufficient info| I[Bounded re-check or alternative path]
    G --> J[Enter OTP and consume once]
    J --> K[Check conditions before sensitive action]
    H --> K
    I --> E
    K --> L[Complete recovery per policy]
```

Locating the account and channel must preserve responses avoiding account enumeration. Never publicly return the old carrier name, port timing, or internal reasons based solely on an unauthenticated user submitting a number or email.

### 9.1. Bind decisions to actions

A risk decision might store:

```json
{
  "decision_id": "risk-decision-example",
  "attempt_id": "recovery-attempt-example",
  "phone_binding_id": "phone-binding-example",
  "binding_version": 9,
  "action": "ISSUE_PHONE_RECOVERY_CHALLENGE",
  "outcome": "REQUIRE_INDEPENDENT_PROOF",
  "reason_codes": ["CARRIER_DIFFERENCE_OBSERVED"],
  "evaluated_at": "2026-11-23T02:00:00Z",
  "valid_until": "2026-11-23T02:03:00Z",
  "policy_version": "policy-example-v1"
}
```

All IDs, timestamps, and TTLs above are illustrative. Decision validity windows are not general recommended defaults.

The server must act on the decision it recorded. Never trust client-sent JSON carrying `outcome = ALLOW`. If decisions cross service boundaries, protect integrity, authenticate callers, and enforce exact scope.

When the number changes or the attempt transitions state, stale decisions no longer apply to the new subject. Cache keys using only `account_id` can accidentally reuse an old number's result to wave through a newly swapped number.

### 9.2. Re-check before modifying authenticators

One lookup at the start does not guarantee the number stays unchanged throughout recovery. Sensitive actions need rules on validity durations, newly arriving signals, and pre-commit re-checks.

Verifying an OTP correctly must never override a decision requiring supplementary evidence. Challenges should bind to the attempt, phone binding version, purpose, and appropriate risk evaluation context.

At completion, the server must atomically check authoritative internal state: attempt remains valid, challenge/proof unrevoked, phone version unchanged, and policy conditions satisfied. Versions or epochs can invalidate stale decisions and proofs when significant events occur.

Avoid holding database transactions open waiting on slow network APIs. Fetch external data first, persist a time-bound decision, and verify versions inside the completion transaction.

However, no internal database transaction can lock a carrier port-out event. External changes can still happen after the latest check. This residual limit must be mitigated through independent evidence, scoped short-lived grants, and downstream controls.

## 10. Integrate data sources without turning failures into "safe"

### 10.1. Timeouts and coverage gaps

Distinguish at least:

- Invalid number or format.
- Country, carrier, or line type outside coverage.
- Application lacks permission to query that data type.
- Provider failing or timing out.
- Data present but missing required fields.
- Data present but too stale for the action.
- Valid result per contract with no change recorded within queried scope.

An HTTP 200 with a `null` required field does not become a reliable negative result. Conversely, an application API auth error does not prove subscriber fraud.

During source outages, policy must define specific paths per impact level. Sensitive steps can be deferred, approved independent evidence used, or bounded retries permitted. Never lower recovery requirements merely because signals went dark.

At the same time, avoid permanently locking accounts over a lookup timeout. Protect the requested action while keeping valid recovery paths open for users.

### 10.2. Cache with provenance and appropriate TTLs

Caches must key on protected number ID, query type, source, and data semantics. A cached entry used to optimize message routing may not be fresh enough to authorize stripping MFA.

Cache TTLs must account for source freshness and action requirements. "Queried from cache 30 seconds ago" does not mean telecom data is 30 seconds fresh if the underlying source updates slower.

When relevant events arrive, caches and open decisions can be marked for re-evaluation. Never blindly wipe all baselines or wave through all attempts to work around async races.

### 10.3. Duplicate or out-of-order events

If sources offer webhooks or subscriptions, authenticate per source contract, defend against replays, and deduplicate. Checking payload shape alone does not prove sender authority.

Events must bind to the exact number, binding version, account, and tenant. A callback for a number once belonging to an account but since replaced must never arbitrarily apply to the new number.

Store occurrence time and receipt time separately. An old event arriving late may update history or trigger re-evaluation, yet must never overwrite a fresher observation via a "last write wins" rule.

Ordering resolution must follow source contracts, event versions, and certainty levels. If two sources cannot be reconciled, preserve the inconsistent state rather than picking one randomly as truth.

### 10.4. Multiple data sources do not create an identity vote

Source A reporting carrier X and source B reporting carrier Y could stem from differing update latencies, network roles, MVNO descriptions, or data errors. Never treat "two out of three sources match" as proof the requester is legitimate.

Understand what each source measures and whether their data feeds depend on one another. Three vendors querying one underlying registry are not three independent confirmations.

## 11. Prevent abuse of detection mechanisms

Recovery endpoints can be abused to enumerate numbers, rack up lookup fees, flood OTPs, or trap users in recovery holds.

Controls must coordinate:

| Threat | Applicable control |
| --- | --- |
| Bulk lookups to harvest carrier and number history | Throttle by source, account scope, and purpose; never expose public lookup APIs via recovery. |
| Creating multiple attempts for extra sends | Shared quotas by registered channel and account, with appropriate risk checks. |
| Retrying to overwrite baseline automatically | Separate observations from approved baselines; enforce authority and update rules. |
| Triggering victim lockouts via fake requests | Limit impact of unauthenticated actors; never use a weak signal to lock whole accounts indefinitely. |
| Switching to a requester-supplied new number | Block binding new numbers in recovery without passing a separate verification process. |
| Spamming SMS/voice after rejection | Send quotas, cooldowns, and cost controls independent of OTP entry limits. |
| Exploiting support staff to dismiss warnings | Role-based permissions, mandatory evidence, audits, and impact-scaled approvals. |

Quotas need clear scopes. Limiting solely by IP harms users on shared networks and misses distributed attackers. Limiting solely by number can also be weaponized for denial-of-service against the number holder.

Revoking active logged-in sessions must rely on policy and authoritative evidence. An uncertain carrier difference from a lookup is insufficient to log out all of a victim's devices by default.

## 12. Keep data minimal and decisions observable

Phone numbers, carrier histories, and change timestamps can all link back to an individual. Collect only what is needed to protect recovery, within proper access scopes and data usage terms.

Operational stores may need numbers in sendable form, whereas logs and metrics rarely need plaintext. A `phone_ref` computed via HMAC with a managed key aids internal correlation; it remains linkable data, not anonymous data.

Separate:

- Channel binding store: holds numbers and versions with restricted read access.
- Observation store: holds normalized data and required provenance.
- Decision store: holds outcomes, reason codes, policy versions, and related proofs.
- Aggregate metrics: holds counts, latencies, and distributions across bounded buckets.

Never log full provider requests/responses by default. Payloads can include phone numbers, subscriber details, or unnecessary sensitive fields. API keys, access tokens, OTPs, and bearer proofs must never appear in logs, traces, or alerts.

A useful audit record can answer:

1. Which attempt and binding version did the decision apply to?
2. Which baseline and observation were used, with what provenance?
3. Was the outcome different network, no difference observed, missing data, or not comparable?
4. Which policy required extra evidence or permitted the OTP step?
5. Who or what operation approved promoting the baseline?
6. Did new signals arrive after the decision, and how did they affect completion?

Metrics can track missing baseline rates, stale data, unsupported sources, inconsistent results, lookup latency, and attempts requiring step-up verification. Rates of legitimate users blocked also matter for spotting broken mappings or overly broad policies.

Never optimize purely for "recovery success rate". Boosting that metric by ignoring checks when lookups fail or auto-promoting baselines after one OTP alters the flow's security semantics.

A spike in carrier differences right after an adapter release may stem from normalization bugs. Check by source, network role, and mapping version before concluding a widespread hijacking campaign is underway.

## 13. Examples: same signal, different decisions

### 13.1. Difference exists but exact port timing is unknown

Illustrative data for the same number and binding version:

```text
20/11 02:00 UTC:
    Approved baseline has network_id = provider-network-A.
    Source describes data as current service provider.

23/11 02:00 UTC:
    Eligible lookup returns network_id = provider-network-B.
    No port_event_at present.
    No change in network role or identifier space.

23/11 02:01 UTC:
    An unknown device requests recovery and MFA re-enrollment.
```

The system can conclude the provider observations differ. It cannot yet conclude the port happened at 02:00 on 23/11, nor can it conclude fraud.

Given the high-impact MFA re-enrollment request and new device, illustrative policy requires independent evidence. Placing an extra voice call to that number and allowing MFA removal would leave doubts about number control unresolved.

Once the user completes the appropriate verification workflow, the system can approve the new state per policy. Observation B is kept as data; baseline promotion is a separate audited decision.

### 13.2. Carrier unchanged but SIM swap occurred

Both snapshots show `network_id` A, yet an eligible SIM swap source reports a SIM change within the policy's window of interest.

Carrier comparison stays `SAME_NETWORK_OBSERVED`. The overall decision may still demand extra evidence due to the SIM swap signal. Never mutate the carrier outcome into "carrier changed" merely to force a single risk field.

### 13.3. Name changed due to mapping

The old adapter displayed "Brand A Mobile"; the new adapter displays "A Telecom". Identifiers, network roles, and reconciliation rules are verified equivalent.

Within this comparison, differing names do not constitute a porting event. Maintain a mapping change trail so operations understand why historical names differ.

If equivalence is unproven, the outcome should be `NOT_COMPARABLE` or routed to reconciliation. Never add a rule to "ignore any name containing Telecom" to suppress alerts.

### 13.4. Provider fails right when the user needs recovery

The lookup times out; no sufficiently fresh cached data exists. The system records `UNKNOWN` with reason service unavailable.

For MFA removal, policy requires independent evidence or deferral. Users still retain a valid path forward by design. External messaging need not reveal the system suspects porting when the reality is merely a timeout.

Waiting out the timeout, a successful retry, or clicking "try again" does not alter granted permissions. Each step must satisfy the policy of that exact action.

## 14. Scenarios to verify during implementation

The table below describes verification requirements for the executing system. These are not test results run inside this lesson.

| Scenario | Property to preserve |
| --- | --- |
| Legitimate port from A to B | Difference detected if source is eligible; not auto-labeled fraud. |
| Intra-carrier SIM swap | Carrier may remain unchanged; SIM swap signal still evaluated separately. |
| Roaming device | Do not compare access network against subscriber provider as equivalent data. |
| Source returning original block allocator carrier | Never rely on it to assert current carrier stability. |
| Missing baseline for current phone binding version | Return missing-baseline status; never treat as unchanged. |
| Different display name with verified equivalent mapping | Does not generate false porting events. |
| Source or mapping change breaking identifier compatibility | Keep `NOT_COMPARABLE` or require reconciliation. |
| HTTP success with missing carrier field | Never turn missing data into a trusted negative result. |
| Source returns access error or unsupported country | Retain data-quality reason; never attribute to user behavior. |
| Stale snapshot or unknown data timestamp | Never use recent query time to assume freshness. |
| Snapshots A and B days apart | Never fabricate exact event timestamps or age. |
| Number ported A → B → A between observations | Never claim matching snapshots exclude intermediate ports. |
| Duplicate, forged, late, or wrong-tenant webhooks | Apply only eligible events; never misupdate bindings. |
| User retries recovery repeatedly after difference observed | Never auto-overwrite baseline to wave through subsequent tries. |
| Number changed while stale risk decision exists | Old decision does not apply to new binding version. |
| Adverse event arrives after OTP issuance but before completion | Re-evaluate or revoke continuation authority per policy. |
| Two instances concurrently verify and cancel an attempt | Only authoritative state/version permits commit. |
| Switching SMS to voice on same suspected number | Never treat two delivery channels as two independent pieces of evidence. |
| Widespread source outage | Flow handles missing signals; never drops policy or locks indefinitely. |
| Inspect logs, traces, and metrics | No OTPs, access tokens, plaintext numbers, or excess subscriber data exposed. |

The design should allow reconstructing why an action was approved without recovering OTP secrets. When phone number conditions lack sufficient assurance, authority to change passwords, remove MFA, register new passkeys, and issue sessions must remain governed by the recovery flow rather than relying solely on a message arriving.

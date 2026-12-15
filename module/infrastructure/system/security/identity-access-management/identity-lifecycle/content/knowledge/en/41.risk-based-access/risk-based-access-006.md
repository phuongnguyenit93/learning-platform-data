# Impossible Travel in Risk-based Access and the IAM Identity Lifecycle

## 1. What is Impossible travel?

**Impossible travel** is an identity risk signal inferred when **authentication or access activities associated with the same subject** are recorded from **different geographic locations too rapidly** relative to plausible human travel speeds. Systems typically rely on public IP addresses, IP geolocation services, event timestamps, and activity histories to detect such anomalies.

Illustrative example: an employee account shows an interactive sign-in from a network geolocated in Ho Chi Minh City at 09:00, followed by a new sign-in from a network geolocated in a city roughly 1,000 km away at 09:10. If **both locations are accurate, the same person is physically present, and timestamps reflect true authentication times**, the required average speed would be around 6,000 km/h—incompatible with ordinary travel. However, **the user may have stayed put and switched onto a VPN with an exit point in another country**. Thus, the detector produces only a **risk signal requiring analysis**, never an automatic conclusion of account compromise.

This lesson belongs to the **Risk-based access** chapter within the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module focuses on **Joiner–Mover–Leaver (JML)** identity lifecycle management: from verification and account/permission provisioning to review, role transitions, and revocation. Impossible travel connects with **IdP/SSO**, authentication, **SCIM**, **RBAC/ABAC**, session/token management, **PAM**, service accounts, and auditing to reduce **residual access**.

After this lesson, you will be able to:
- Understand the limits of geographic signals and compute an **apparent speed** from two events.
- Distinguish **genuine logins, token refreshes, session reuse, proxies/VPNs, and machine traffic**.
- Design a risk pipeline using **trusted sources, stable identities, time, network context, and geolocation confidence**.
- Combine signals with devices, authentication methods, sessions, and access permissions to choose **Allow, Step-up, Hold, Deny, or Incident response** per policy.
- Test false positives, counter spoofing, and link alerts with **Mover/Leaver, session revocation, auditing, and reconciliation**.

> **Principle:** Impossible travel is a **model- and observation-based anomaly**, not a physical fact that one person was in two places. Access decisions must rest on **signal quality, operation risk, policy, and remediation options**, never a km/h figure alone.

## 2. Distinguishing observed location, real location, and suspicious behavior

An IP address may indicate an **Internet exit point**, not necessarily where the device or human user is sitting.

| Concept | Common sources | Actual meaning |
|---|---|---|
| **Observed source IP** | Reverse proxy, IdP sign-in logs, API gateway | The IP seen by a trusted service for the connection |
| **Geolocated IP** | IP intelligence provider | Estimated location tied to an IP/prefix, with error and lag |
| **Device physical location** | GPS/OS signals collected by authorized apps | Can be more accurate, yet still needs consent, integrity checks, and anti-spoofing |
| **Corporate egress location** | VPN, ZTNA/SASE, NAT gateway, secure web gateway | Where traffic exits, not necessarily where the employee is |
| **Authentication location** | Location inferred from the login event's IP | Can differ from where resource actions later occur |
| **Access location** | IP/token context at the resource server | Could be an API gateway, service backend, or proxy |
| **Known travel/remote-work context** | Travel schedules, managed devices, trusted networks | Supporting evidence, not absolute authority by default |
| **Impossible travel alert** | Risk engine combining two or more events | Risk probability estimate, not a verdict of fraud |

### Do not confuse human events with machine requests

A user's browser may sign into the IdP over a VPN while app API calls originate from another cloud region. Pairing a **human login IP** with a **server-to-server request IP** to calculate velocity creates meaningless alerts. Track **actor, event type, client, and network path**.

### Do not abuse IP addresses as identifiers

IPs shift when devices move from Wi-Fi to 4G/5G, use IPv6 privacy addresses, CGNAT, or corporate proxies. **One IP does not equal one person**, and **one person does not equal one IP**.

## 3. How Risk-based access differs from checking only passwords/MFA

**Risk-based access** (also called **adaptive access** in many products) evaluates sign-in and action context to decide authentication or access conditions matching the risk level.

| Layer | Question | Signal examples |
|---|---|---|
| **Authentication** | Did the subject prove identity? | Passkey, MFA, IdP assertion, device-bound credential |
| **Session security** | Is the session still valid and whose is it? | Session ID, `auth_time`, token audience/TTL, revoke state |
| **Behavioral/geo risk** | Does activity deviate from expectations? | Impossible travel, new device, new ASN, unusual time |
| **Device/network posture** | Is the device/connection trustworthy per policy? | Device compliance, managed browser, proxy classification |
| **Authorization** | Does the subject hold action–resource–tenant rights? | RBAC roles, ABAC attributes, resource owner, SoD |
| **Lifecycle/JML** | Is the subject still eligible for access? | Joiner `effectiveAt`, Mover role version, Leaver disable |
| **Enforcement** | Did the enforcement point apply the decision? | Allow, step-up, deny at IdP/RP/API/PEP |
| **Audit/reconciliation** | Was the decision logged and is residual access gone? | Event lineage, readback, token/session status |

**Impossible travel neither grants nor revokes RBAC permissions.** An account that passed MFA must still be denied `payroll:export` if lacking the role or already a Leaver. Conversely, holding a role does not mean a **high-risk login** proceeds unchecked if policy demands step-up or blocking.

### A risk score is an input, not a permission

A risk engine may return `RISK_HIGH`. That is not a role/entitlement; the system must translate signals into **policy decisions** factoring actor, resource, event freshness, current auth method, and lifecycle status.

## 4. From two events to an Impossible travel signal

A basic detector receives two trustworthy observations for the same user in clear chronological order:

```text
Observation A
  principal: (issuer=idp-prod, sub=user-1042)
  eventType: INTERACTIVE_AUTHENTICATION_SUCCESS
  time: 2026-11-23T02:00:00Z
  sourceIp: example-ip-A
  geo: location-A, confidence=MEDIUM

Observation B
  principal: (issuer=idp-prod, sub=user-1042)
  eventType: INTERACTIVE_AUTHENTICATION_SUCCESS
  time: 2026-11-23T02:10:00Z
  sourceIp: example-ip-B
  geo: location-B, confidence=MEDIUM

Estimated geodesic distance: about 1000 km
Elapsed time: 10 min = 1/6 h
Apparent speed: 1000 / (1/6) = 6000 km/h
```

This is **synthetic data**, not records from a real person or verified geolocation.

### Frequently overlooked conditions

1. `A` and `B` must belong to the **same canonical identity**, not merely the same display email.
2. Both records must reflect **comparable behavior types**, avoiding mixing backend API activity.
3. Timestamps must be **reliable event times**; never calculate using queue ingestion time.
4. IPs must be **client source IPs resolved by trusted proxies**; never read unverified client-sent headers directly.
5. Geo should carry **accuracy/confidence**; IPs tagged to different countries do not automatically mean two physical locations.
6. The two events may share the **same session** or two sessions; suspicion levels can differ.
7. Machines may use VPN/ZTNA, cloud proxies, or distant mobile egress.
8. Users may **genuinely travel for work**; historical access in one place must not ban access elsewhere.

## 5. Minimum input data and reliability

| Field | Role | Quality notes |
|---|---|---|
| `eventId` | Dedupe, correlation | Do not use event text as key |
| `eventTime` (UTC) | Calculate elapsed time | Watch clock skew and late arrivals |
| `ingestedAt` | Measure pipeline delay | Never replace `eventTime` |
| `issuer` + `subject` | Correlate proven identity | Do not compare bare emails |
| `identityId` + `lifecycleGeneration` | Bind account to JML cycle | Prevents merging across Rehire generations |
| `eventType` | Login, token refresh, session action, API call… | Compare only semantically compatible pairs |
| `clientId`, `applicationId` | Identify app and SSO flow | SSO can emit multiple events per login |
| `sourceIp` + `ipProvenance` | IP source and placement | Proxy chain and header trust must be clear |
| `geoLat/geoLon` | Point estimate on Earth | Has margin of error; not assumed GPS |
| `geoConfidence` / `accuracyRadiusKm` | Uncertainty bounds | Definitions vary by provider |
| `asn` / `networkType` | ISP, corporate VPN, proxy, cloud | Provider tags can be missing/wrong |
| `deviceId` / `deviceTrust` | Correlate devices | Device ID must be issued/trust-verified |
| `sessionIdRef` / `authEventId` | Separate single session vs multiple logins | Never log raw cookies/tokens |
| `authMethods` / `assurance` | MFA, passkey, step-up | Sourced from verified IdP |
| `resource/action` | Assess impact | Routine login vs admin action carry different risk |
| `policyVersion` | Evaluation rules | Supports controlled audits/replays |

**An incomplete record must never be "filled in" with guessed data.** For instance, lacking a real client IP, mark `ipConfidence=UNKNOWN` and route to insufficient-evidence/investigation branches.

## 6. IP geolocation accuracy and sources of bias

**IP geolocation is an estimate** inferred from routing databases, ISP details, IP range registrations, and statistical sources. It is **not a physical sensor tracking human position**.

Common sources of false positives:

- **Corporate VPN**: 09:00 login via Singapore egress, 09:05 via Vietnam egress without the user moving.
- **ZTNA/SASE/SWG**: traffic routed across different PoPs per app or network event.
- **Mobile carrier/CGNAT**: IP represents a carrier gateway, potentially geolocated in another province/city or country.
- **Cloud-hosted browser/VDI**: browser runs in a datacenter, not the laptop at home.
- **DNS/anycast/CDN and proxies**: connections exit via intermediary services; IP identifies egress rather than actor.
- **Stale geolocation databases**: IP/prefix recently changed ISP hands before maps updated.
- **IPv6 and roaming**: devices or carriers switch addresses/prefixes and exit points rapidly.
- **Shared networks**: many staff share one NAT IP.
- **Clock/timezone bugs**: source logs record local time while collectors assume UTC, creating phantom time gaps.
- **App/backend calls**: server token requests carry different semantics than interactive human logins.

Not every **VPN/proxy** is safe: organization-managed VPNs explain shifts, whereas unfamiliar residential proxies may indicate attackers. Network labeling must rest on **authoritative sources and confidence**, never allowlisting every cloud ASN.

### When only country-level location exists

If a provider is trustworthy only at country level or hundreds-of-km precision, never use **country centroid coordinates** to deduce exact km/h speeds. Instead **evaluate uncertainty zones**, lower confidence, or defer verdicts.

## 7. Distance and apparent speed formulas

A simple geometric model can use **Haversine** to estimate great-circle distance between two coordinates. It yields **approximate shortest spherical distance**, not the route the user actually traveled.

With latitude `φ`, longitude `λ` in radians, and approximate Earth radius `R = 6371 km`:

```text
dLat = phiB - phiA
dLon = lambdaB - lambdaA

h = sin(dLat / 2)^2 +
    cos(phiA) * cos(phiB) * sin(dLon / 2)^2

distanceKm = 2 * R * asin(sqrt(h))
elapsedHours = (eventTimeB - eventTimeA) / 3600000
apparentKmh = distanceKm / elapsedHours
```

**Validate inputs**: if `elapsedHours <= 0`, duplicate event, bad coordinates, or untrusted clocks, **never divide by zero and treat infinite speed as proof**.

Illustrative example with 1,000 km and 10 minutes:
- `elapsedHours = 10 / 60 ≈ 0.1667`.
- `apparentKmh ≈ 1000 / 0.1667 ≈ 6000 km/h`.
- This is **apparent speed between two geolocation points**, not true user speed.

### Do not turn thresholds into absolute laws of physics

A threshold like `900 km/h` or `1200 km/h` **is merely an illustrative policy setting for discussion**, not a universal global standard. Flights, layovers, geolocation error, and varied egress paths exist. In real detectors, **evaluate historical data, error bounds, and outage risks**, never treating arbitrary cutoffs as objective truth.

## 8. Incorporating uncertainty instead of a single number

Two IPs may carry centroid coordinates while actual locations lie within **error zones**. To reduce false positives, detectors can compute a **rough lower bound** on separation after accounting for error:

```text
centerDistanceKm = haversine(geoA.center, geoB.center)
uncertaintyKm = geoA.errorRadiusKm + geoB.errorRadiusKm
minimumPlausibleSeparationKm = max(0, centerDistanceKm - uncertaintyKm)

deltaHours = (eventTimeB - eventTimeA) / 3600000
minimumApparentKmh = minimumPlausibleSeparationKm / deltaHours
```

This is purely an **illustrative heuristic**. Provider error radii **are not necessarily** guaranteed bounds or standard statistical distributions; subtracting radii does not prove true probability. Choose **confidence thresholds, network types, and error models** matched to provider quality.

### Example

- Two centroids are 800 km apart.
- Provider A estimates 250 km error; provider B estimates 350 km error.
- Preliminary lower bound drops to `max(0, 800 − 250 − 350) = 200 km`.

Speed across **800 km** in 10 minutes looks stark, yet if positioning truly constrains separation to only **200 km**, the detector must not report 800 km as certain.

**When geolocation error is too wide, the right label is `GEO_LOW_CONFIDENCE`**, never automatically `ACCOUNT_COMPROMISED`.

## 9. Identity and session correlation: pairing the right events

**Never match solely on `username`.** Users change emails, hold separate admin accounts, or get rehired. Different tenants share usernames. One misattributed event can fire impossible travel alerts across two distinct people.

Steps:
1. Verify authoritative issuer/IdP and stable subject ID.
2. Resolve to **canonical `identityId`** with `lifecycleGeneration`.
3. Keep regular and privileged accounts distinct, while linking them to the same human for risk analysis.
4. Identify **auth transactions**, session ID references, and client apps.
5. Deduplicate multiple events emitted across RPs/IdP from a single login.
6. Pair only events with **comparable semantics** or valid comparison rules.
7. Check timestamps/event ordering and prevent cross-tenant false correlation.
8. Record why pair A–B was chosen so auditors can verify.

### Special event pairs

| Event A | Event B | How to interpret |
|---|---|---|
| Interactive login A | Interactive login B | Baseline pair for human impossible travel |
| Interactive login | Silent SSO login at another RP | May be the same IdP session through a proxy, with no physical travel |
| Interactive login | Refresh token request | Refresh may come from backend/refresh worker; separate egress IPs |
| Interactive login | API call via BFF | BFF IP usually differs from user location |
| Admin login | Privileged session activation | Inspect actor, session, and risk due to high privilege |
| User login | Service account API call | **Do not** treat as the same person moving |
| Human access | Workload token issuance | **Do not** infer human velocity from machine endpoints |
| Pre-Leaver user event | Rehire with same email | Do not pair across lifecycle generations as one continuous session |

## 10. Why do fixed thresholds frequently cause false positives?

A rule `distance > 500 km AND time < 30 minutes` is simple to write yet error-prone because:
- Different geolocation providers map the same IP differently.
- Corporate VPN egress makes one person "appear" in multiple countries within minutes.
- Events originate from browsers, mobile apps, service backends, or VDI.
- Legitimate multi-device logins happen simultaneously across user devices.
- IdP events may be timestamped by varied systems or ingested late.
- Legitimate flights, roaming, flight paths, and border regions occur.
- Attackers can use **proxies near the user** to evade impossible travel entirely.

### How to calibrate

Separate **detection confidence** from **business impact**:
- **Geo confidence:** how reliable are the coordinates?
- **Identity confidence:** are both events definitely the same actor/user session?
- **Network explanation confidence:** is the IP a managed VPN egress or an unknown proxy?
- **Temporal confidence:** are timestamps accurate with sufficient delta?
- **Behavioral deviation:** are device/ASN/method/session new or unusual?
- **Resource impact:** viewing an info page vs granting admin/exporting data?
- **Mitigation confidence:** are MFA/passkeys, device-bound credentials, and session revocation available?

Policies can use **tiered thresholds** and multiple signals. Never turn a **statistical risk score** into "99% certain attacker" unless calibrated to true probabilities.

## 11. Risk-based access architecture for Impossible travel

```mermaid
flowchart LR
    IDP["IdP / SSO login events"] --> IN["Trusted event ingestion"]
    RP["RP / Application auth events"] --> IN
    DEV["Managed device/network intelligence"] --> ENR["Context enrichment"]
    GEO["IP geolocation + ASN/proxy metadata"] --> ENR
    IN --> COR["Stable identity + session correlation"]
    COR --> ENR
    ENR --> RISK["Travel anomaly + confidence + other signals"]
    HR["HRIS/IGA/Service registry + JML status"] --> POLICY["Adaptive access policy / PDP"]
    RISK --> POLICY
    POLICY --> ACTION{"Policy action"}
    ACTION -->|"Allow + log"| PEP["IdP / RP / API enforcement"]
    ACTION -->|"Step-up"| MFA["Phishing-resistant MFA / fresh proof"]
    ACTION -->|"Block/hold"| DENY["Contain + incident review"]
    MFA --> PEP
    PEP --> AUD["Audit + observed session/access state"]
    DENY --> AUD
    AUD --> TUNE["Feedback, false-positive review, tuning"]
    TUNE --> RISK
```

**Signals have zero value if the PEP fails to enforce.** If the risk engine logs `HIGH` while the app still issues sessions or the API Permits via cache, adaptive access has not taken place.

Modern systems can evaluate at **login**, **token issuance**, **session usage**, or **prior to sensitive actions**. Capabilities and latencies vary; clearly document when policies evaluate and which enforcement point acts.

## 12. Illustrative event JSON: containing no secrets

The example below depicts a normalized observation. Coordinates are **hypothetical points** illustrating structure only; not real location data.

```json
{
  "eventId": "auth-incident-example-101",
  "eventType": "INTERACTIVE_AUTHENTICATION_SUCCESS",
  "eventTime": "2026-11-23T02:00:00Z",
  "ingestedAt": "2026-11-23T02:00:03Z",
  "source": {
    "systemId": "idp-prod",
    "issuer": "https://idp.example.test",
    "producerTrust": "VERIFIED"
  },
  "subject": {
    "identityId": "person-1042",
    "issuerSubject": "user-1042",
    "lifecycleGeneration": 7,
    "tenantId": "tenant-vn"
  },
  "client": {
    "clientId": "hr-portal",
    "interactionType": "INTERACTIVE",
    "deviceRef": "managed-device-51",
    "sessionRef": "session-record-5001"
  },
  "network": {
    "ipReference": "protected-ip-ref-101",
    "asnReference": "asn-example-a",
    "networkType": "UNCLASSIFIED",
    "geo": {
      "lat": 10.0,
      "lon": 106.0,
      "accuracyRadiusKm": 120,
      "confidence": "MEDIUM",
      "providerVersion": "geo-model-v12"
    }
  },
  "authentication": {
    "assurance": "MFA_VERIFIED",
    "method": "PASSKEY",
    "authTime": "2026-11-23T02:00:00Z"
  },
  "rawCredentialRecorded": false
}
```

**`ipReference` is not a routable IP address**; it references a controlled security vault. While detectors may need full IPs to query geolocation, evidence exported to auditors should **redact/pseudonymize** per purpose. Never place raw access tokens, cookies, session bearer secrets, or OTPs inside audit events.

## 13. Example alert journey and root-cause analysis

Suppose an employee signs into HR Portal via IdP at 09:00 from an IP located in **Region A**, then interactively signs into Finance Portal at 09:08 from an IP located in **Region B** roughly 1,200 km away.

```text
09:00  Interactive sign-in A — region A, managed device D1
09:08  Interactive sign-in B — region B, unknown device D2
09:08  Detector calculates apparent speed:
       1200 km / (8 / 60 h) = 9000 km/h
09:08  Risk signal: IMPOSSIBLE_TRAVEL_CANDIDATE
09:09  Context: different device, unfamiliar ASN, no known corporate VPN
09:09  Policy: require strong step-up or hold privileged access
09:11  Incident correlation with user and session inventory
```

This pair **warrants priority** due not only to location, but also **new device and unfamiliar network**. Investigation must still verify **IP geolocation, source timestamps, session correlation, and whether the two apps route through separate egress paths**.

### False-positive scenario with the same user

Conversely:
- 09:00 user in office accesses IdP via **corporate VPN egress A**.
- 09:08 VPN fails over PoP to **egress B** while laptop/device ID, credential binding, and IdP session stay unchanged.
- Geo map reports A–B separated by 1,200 km.

Here, **high apparent speed does not reflect user movement**. A quality risk engine should **lower confidence or classify a known network transition**, avoiding locking accounts on every VPN failover.

## 14. Device signals, session continuity, and authentication assurance

To cut false alerts, combine verifiable signals:

| Signal | Useful clue | Avoid over-interpreting |
|---|---|---|
| **Managed device ID** | Same attested device across both events | Client-asserted device IDs are spoofable |
| **Device compliance** | Device remains managed, posture passes policy | Does not prove the holder is the rightful owner |
| **Passkey/WebAuthn** | Strong auth; some credentials are device-bound | Does not stop all post-login session hijacking |
| **MFA result** | Met authentication requirement at that point | OTP/passkey does not grant authorization |
| **Session continuity** | Both events share the same RP/IdP session | Hijacked sessions still generate unusual actions |
| **New device/OS/client** | Unusual relative to baseline | Users legitimately replace devices |
| **New ASN/network class** | Switch from residential to cloud/proxy | ASN is a clue, not an attacker's identity |
| **Impossible travel + MFA fatigue** | Combined signal is far more severe | Do not blend scores without explanation |
| **Admin action post-login** | Raises business impact | Requires RBAC/ABAC/PAM enforcement at resources |
| **Credential or token reuse** | Hints at session/token theft | Distinguish legitimate refreshes/roaming |

**Never rely on a JavaScript-generated browser device identifier** as conclusive proof that two activities came from the same machine. Trustworthy device signals require **enrollment/attestation and anti-spoofing** within platform capabilities.

## 15. Risks involving session cookies, access tokens, and refresh tokens

Impossible travel typically runs over **IdP sign-in logs**, yet unauthorized access happens **after sessions are created**.

| Activity | Where observable? | Risks and limitations |
|---|---|---|
| **Interactive login** | IdP/RP auth logs | Suitable for assessing user location when IP is trusted |
| **Silent SSO** | IdP or RP auth transactions | May reflect an existing browser/session rather than user travel |
| **Refresh token exchange** | OAuth authorization server | IP may be backend/BFF/device; avoid direct comparison if semantics differ |
| **Access token use** | Resource server/API gateway | Address may be API proxy, not user |
| **Session cookie reuse** | RP session logs | Can reveal session theft if IP/device shifts oddly |
| **API key/PAT use** | SaaS/cloud API | Technical principal activity, not necessarily human travel |
| **mTLS service request** | Service mesh/API gateway | Network placement/workload identity, not human movement |

**An IdP logout does not necessarily end all issued RP sessions or tokens.** When alerting on **session hijacking**, merely prompting MFA on a new session fails to stop a stolen cookie if the RP still accepts it. Deploy **session revocation/token strategies** matched to each credential type.

### JWTs and residual access

Resource servers keep accepting signed JWTs until `exp` if they validate only signatures and static claims. Know whether introspection, denylists, session/entitlement versioning, short TTLs, and runtime policies are supported. Never report "blocked" after emitting a notification while the API still Permits.

## 16. Baseline boundaries and trusted network groups

A **baseline** should be a controlled model, not an allowlist saying "this person is always in Vietnam."

Legitimate sources to account for:
- **Known corporate VPN/SASE/ZTNA egress** managed by Networking; maintain a versioned, owned, expiring, verified list.
- **Managed VDI/browser virtualization**: traffic exits from managed regions; user events should link to device/VDI sessions.
- **Mobile carriers/roaming**: egress IPs often differ from user whereabouts.
- **Partner IdP/B2B access**: login origin and home tenant differ from the resource organization.
- **Travel policy exceptions**: approved and time-bounded, yet never waiving credential compromise.
- **High-risk hosting or anonymizing networks**: cloud proxies, Tor, or anonymizers; rely on quality reputation data.

### Known networks must never skip all risk checks

If an attacker steals a corporate VPN account or exits via an allowlisted egress, **impossible travel may stay silent**. Policies should only **adjust geolocation weighting**, while **MFA, device trust, JML status, risk signals, and resource authorization** remain enforced.

### Baseline drift

When the company swaps VPN/SASE providers or moves IdP regions, false positives can spike. Log infrastructure changes, version network metadata, and monitor post-rollout precision; never "fix" it by disabling geo risk detectors permanently.

## 17. Multi-signal risk scoring and decision policies

A risk engine can calculate **anomaly degree** and **severity** separately, then apply policies by resource type.

| Scenario | Geo anomaly | Other context | Reference action |
|---|---|---|---|
| Managed VPN egress shift | High on coordinates | Same attested device, same session, verified egress | Log/suppress geo signal per scope; still enforce authz |
| New IP yet nearby location | Low | Managed device + passkey | Allow under normal policy |
| Two distant locations | High | New unmanaged device, unfamiliar ASN | Strong step-up, restrict risky actions, triage |
| Two distant locations + admin grant | High | Privileged role activation requested | Hold/deny privileged action, SOC/PAM escalation |
| Ambiguous location data | Uncertain | No corroborating signal | Do not conclude compromise; seek extra data |
| Leaver account sign-in | Irrelevant | Lifecycle status=LEAVER | Deny per lifecycle; geo score unneeded |
| Retired service mints token | Human travel inapplicable | Trust still issues credentials | Deny/retire service principal per JML |
| Session token from new network | Potentially high | Same `sid` used concurrently | Revoke/challenge per session-theft policy |
| Guest accesses tenant past sponsor | Irrelevant | Local resource access expired | Deny entitlement even if home IdP login succeeds |

**No single fixed point table fits every enterprise.** Thresholds and responses must be versioned and tested against **false positives, false negatives, availability impact, and data risk**.

### Actions must be clearly defined

- `ALLOW`: grant session/access when authentication, lifecycle, and authorization all pass.
- `ALLOW_WITH_MONITORING`: grant scoped access while logging risk/monitoring signals.
- `STEP_UP_REQUIRED`: require stronger or fresher authentication, **never auto-granting roles**.
- `RESTRICT_PRIVILEGED_ACTION`: preserve basic session while blocking high-blast-radius operations.
- `HOLD_FOR_REVIEW`: await workflow/incident SLA resolution where policy allows.
- `DENY`: reject requests or session creation when risk/lifecycle rules mandate.
- `REVOKE_AND_INVESTIGATE`: invalidate associated sessions/tokens and open an incident when sufficiently evidenced.

Never auto-lock entire accounts over **one unreliable GeoIP lookup** if less disruptive risk controls can protect the resource.

## 18. Risk engine pseudocode: controlled two-event evaluation

This pseudocode shows how to **separate event quality, geo anomaly, supporting signals, and policy actions**. It is **not** a specific IdP's algorithm.

```text
evaluateImpossibleTravel(candidateA, candidateB, requestedAction):
    require trustedEventSource(candidateA)
    require trustedEventSource(candidateB)
    require comparableHumanAuthenticationSemantics(candidateA, candidateB)

    a = normalizeVerifiedEvent(candidateA)
    b = normalizeVerifiedEvent(candidateB)

    if a.eventId == b.eventId:
        return NO_SIGNAL_DUPLICATE
    if a.identityId != b.identityId:
        return NO_SIGNAL_DIFFERENT_IDENTITY
    if a.lifecycleGeneration != b.lifecycleGeneration:
        return NO_SIGNAL_DIFFERENT_LIFECYCLE
    if a.issuerSubjectMappingIsAmbiguous() or b.issuerSubjectMappingIsAmbiguous():
        return INSUFFICIENT_IDENTITY_CONFIDENCE

    if b.eventTime <= a.eventTime:
        return INSUFFICIENT_TEMPORAL_CONFIDENCE
    if not eventClockSourcesAreReliable(a, b):
        return INSUFFICIENT_TEMPORAL_CONFIDENCE

    ipA = trustedNetworkResolver.resolveEffectiveClientIp(a)
    ipB = trustedNetworkResolver.resolveEffectiveClientIp(b)
    if ipA == UNKNOWN or ipB == UNKNOWN:
        return INSUFFICIENT_NETWORK_PROVENANCE

    geoA = geoProvider.lookup(ipA, versionedDataset=true)
    geoB = geoProvider.lookup(ipB, versionedDataset=true)
    if not geolocationMeetsQualityPolicy(geoA, geoB):
        return GEO_LOW_CONFIDENCE

    distance = haversineKm(geoA.center, geoB.center)
    elapsedHours = hoursBetween(a.eventTime, b.eventTime)
    if elapsedHours <= 0:
        return INSUFFICIENT_TEMPORAL_CONFIDENCE

    adjustedDistance = max(
        0, distance - geoA.uncertaintyKm - geoB.uncertaintyKm
    )
    apparentSpeed = adjustedDistance / elapsedHours

    context = riskSignals.collectTrusted(
        principal=b.identityId,
        sessions=[a.sessionRef, b.sessionRef],
        devices=[a.deviceRef, b.deviceRef],
        networks=[ipA, ipB],
        authentication=[a.authContext, b.authContext],
        resourceAction=requestedAction
    )

    networkExplanation = networkPolicy.evaluateKnownEgress(context)
    risk = riskModel.scoreWithConfidence(
        impossibleTravelSpeed=apparentSpeed,
        geoQuality=[geoA.quality, geoB.quality],
        knownNetworkTransition=networkExplanation,
        deviceChange=context.deviceChange,
        sessionReuse=context.sessionReuse,
        privilegedAction=context.isPrivileged
    )

    lifecycle = identityRegistry.readCurrentState(b.identityId)
    decision = adaptivePolicy.evaluate(
        risk=risk,
        lifecycle=lifecycle,
        targetAction=requestedAction,
        assurance=b.authContext.assurance
    )
    audit.recordSanitizedInputsAndDecision(
        [a.eventId, b.eventId], risk, decision
    )
    return decision
```

### Pseudocode limitations

- `uncertaintyKm` does not carry uniform semantics across all GeoIP providers.
- Identity/session correlation must prevent **mixing people or mixing backend egress**.
- `riskModel` needs calibration; scoring never equals definite attacker probability.
- The policy engine must check **current lifecycle state**; a disabled Leaver cannot be Allowed due to low geo score.
- If data is lacking, yield `INSUFFICIENT_DATA` rather than `TRAVEL_CONFIRMED`.
- Once a user already holds a session, this check alone does not revoke it; **enforcement** and runtime verification are separate steps.

## 19. Illustrative SQL: pairing consecutive sign-ins of the same identity

In a system with normalized sign-in events, consecutive logins can be paired for geo/risk evaluation. The SQL below is **hypothetical for an authorized internal schema**, not runnable across all IdPs:

```sql
WITH trusted_interactive_signins AS (
    SELECT
        e.identity_id,
        e.lifecycle_generation,
        e.event_id,
        e.event_time_utc,
        e.geo_lat,
        e.geo_lon,
        e.geo_quality,
        e.network_class,
        e.device_ref,
        e.session_ref
    FROM identity_signin_events AS e
    WHERE e.event_time_utc >= :start_time_utc
      AND e.event_time_utc < :end_time_utc
      AND e.event_type = 'INTERACTIVE_AUTHENTICATION_SUCCESS'
      AND e.trusted_source = TRUE
      AND e.geo_lat IS NOT NULL
      AND e.geo_lon IS NOT NULL
),
paired AS (
    SELECT
        s.*,
        LAG(s.event_id) OVER (
            PARTITION BY s.identity_id, s.lifecycle_generation
            ORDER BY s.event_time_utc, s.event_id
        ) AS previous_event_id,
        LAG(s.event_time_utc) OVER (
            PARTITION BY s.identity_id, s.lifecycle_generation
            ORDER BY s.event_time_utc, s.event_id
        ) AS previous_event_time,
        LAG(s.geo_lat) OVER (
            PARTITION BY s.identity_id, s.lifecycle_generation
            ORDER BY s.event_time_utc, s.event_id
        ) AS previous_lat,
        LAG(s.geo_lon) OVER (
            PARTITION BY s.identity_id, s.lifecycle_generation
            ORDER BY s.event_time_utc, s.event_id
        ) AS previous_lon
    FROM trusted_interactive_signins AS s
)
SELECT *
FROM paired
WHERE previous_event_id IS NOT NULL;
```

**Important limitations:**

- This query **does not compute Haversine, geo uncertainty, or risk scores**. It merely constructs event pairs for a dedicated processor.
- `PARTITION BY identity_id, lifecycle_generation` prevents pairing Rehires across generations; in multi-issuer/tenant setups, verify stable mappings beforehand.
- If `start_time_utc` cuts between two logins, the event just prior to the window is missing and pairs may be **missed**. Provide sufficient lookback per policy and track sampling windows.
- `LAG` over **filtered** events can skip crucial intervening events like successful silent SSO, device migration, or session revocation. Keep links to the full event stream for explainability.
- Never use this query to **lock accounts directly** simply because a pair emerged. Verify sources, device/network context, permissions, and policy enforcement.
- Never expose tables holding IPs or personal data to unauthorized consumers. Use protected references and audit pipeline access.

### Late-arriving events

If a login at 09:02 ingests after the detector already evaluated the 09:00–09:10 pair, the system may need to **recompute the window**. Retain `eventId`, source sequence, and evaluation version, avoiding duplicate incidents on queue retries.

## 20. Impossible travel across IdP, RP, and OIDC/SSO flows

The **IdP** typically observes login events across many apps; **Relying Parties (RPs)** maintain local sessions and can impose stricter policies for sensitive workflows.

### At the IdP

The IdP can:
1. Receive authentication requests and identify accounts/tenants.
2. Evaluate IP, device, history, and authentication methods.
3. Emit risk signals across comparable sign-ins.
4. Require MFA/step-up, device challenges, or deny logins per policy.
5. Create sessions or issue OIDC/SAML assertions/tokens when eligible.
6. Log decision/risk events and session references without secrets.

**IdP `SUCCESS` does not require RPs to grant all permissions.** RPs must still validate assertions, map accounts, and enforce JML policies and app entitlements.

### At an OIDC RP

An RP running Authorization Code Flow should validate `state`/PKCE and ID token claims (`iss`, `aud`, `exp`, `nonce` when used), then **create its own session**. If the RP needs fresh authentication, it may pass protocol parameters like **`max_age`** when supported by the OP and verify `auth_time` accordingly. **Assurance requirements** can bind to `acr`/`amr` per **OP contract and policy**, never guessing MFA happened just from seeing a login page.

**`prompt=login` does not turn weak auth into phishing-resistant MFA.** Explicitly specify and verify methods meeting requirements.

### At a SAML SP

The SP must validate signatures, issuer, audience, recipient, time conditions, and InResponseTo/replay per profile before issuing a session. IdP risk signals lack a universal assertion format across all products; if an SP needs its own decisions, ensure a **trusted signal channel and clear contract**.

### SSO logout is a separate problem

OIDC RP-Initiated/Front-/Back-Channel Logout or SAML SLO **can** coordinate session termination when supported and properly integrated, yet **cannot assume IdP logout kills every SP/RP session instantaneously**. A `REVOKE_AND_INVESTIGATE` decision must verify **which sessions/tokens were actually blocked**.

## 21. Choosing appropriate step-up MFA instead of unconditional account locks

When Impossible travel carries sufficient confidence and risk, **step-up authentication** is one usable response, especially before sensitive actions.

| Situation | Sensible policy action | Notes |
|---|---|---|
| Medium geo risk, valid session | Increase monitoring or demand freshness for sensitive steps | Avoid friction on every request |
| High geo risk, new device | Require strong MFA/reauthentication; optionally hold privileged actions | Do not rely on SMS OTP if policy requires phishing-resistant |
| Suspected session hijack | Revoke suspect session and force fresh login on trusted channel | Step-up on a new session won't stop stolen cookies |
| Leaver account | Deny and deprovision | MFA must never override Leaver status |
| Unusual Admin/PAM activation | Step-up plus approval/JIT, or deny per risk | Approval never replaces SoD or role eligibility |
| Verified corporate VPN | Adjust geo signal; still check roles/tenants | Never waive all authentication/authorization |
| High-value data export | Resource action policy can require fresh proof | Check action/resource beyond geo anomaly alone |

### Safe step-up requirements

- Prompts/challenges must originate from a **trusted IdP or RP**, never via suspicious email/SMS links prone to phishing.
- Verify the **right identity, session, authentication transaction, and timestamp**.
- Guard against MFA fatigue and push bombing; never blindly accept "user clicked approve" amid bursts of odd pushes.
- Prefer **phishing-resistant methods like WebAuthn/FIDO2 passkeys/security keys** where risk and policy fit.
- Once MFA finishes, still verify **entitlements and lifecycle**, never auto-granting admin roles.
- Store **outcome/method/assurance references**, never OTPs, passwords, or private keys in audits.
- If account takeover is suspected, **step-up alone may be insufficient**; consider revoking sessions, resetting authenticators, checking recovery methods, and opening an incident.

### Do not block legitimate users without a recovery path

Policy risks include **account lockouts, helpdesk overload, and halted production workflows**. For many use cases, allow **read-only operations**, require step-up for writes/admin, or route to short-term review instead of total locks. Base choices on **data risk and impact**, not user convenience alone.

## 22. Joiner: new identity baselines and geographic signals

During **Joiner**, new staff lack sign-in history; "unusual country" or "new device" can be a **normal onboarding state**, not an attacker by default.

Controls:
1. Verify **identity proofing/enrollment** and authoritative HRIS/contract sources.
2. Accounts activate strictly per **effective start date** and approved rights.
3. IdP issues credentials/MFA to the right person and verifies device/authenticator enrollment.
4. Set **low baseline confidence** while history is thin; lean on other signals.
5. Separate initial enrollment, first login, password resets, and silent SSO.
6. If invitations or bootstrap credentials leak, handle as **credential exposure**, not merely a geo anomaly.
7. Birthright roles are granted per policy/role catalog; never grant elevated roles from low risk scores.
8. If onboarding cancels, prevent issuing new sessions/tokens and clean up created accounts/entitlements.

### Example

A remote Joiner may log in for the first time over a corporate VPN exiting in a different country than their HR contract country. This requires **checking device/identity bindings**, rather than treating a lone country mismatch as confirmed impersonation.

### JIT provisioning

Some RPs create accounts on first SSO login via **Just-in-Time provisioning**. That flow still requires validating issuer/subject correlation, tenant, entitlement policies, and eligibility. **An email marked verified does not prove the user is an employee or holds Finance rights**.

## 23. Mover: when users change work locations, teams, tenants, or roles

A **Mover** can involve changing cities, countries, offices, teams, legal entities, or shifting to remote work. Treating old baselines as "the one true location" spikes false positives after legitimate transitions.

Separate:
- **Job/role changes:** RBAC/ABAC entitlements require `toGrant/toRevoke/toKeep`.
- **Work-location changes:** context to recalibrate geo baselines from authoritative sources, never auto-granting roles.
- **Tenant/legal entity moves:** restrict resource access to the new tenant and remove the old tenant at `effectiveAt`.
- **Manager/owner changes:** update approval rights and review routing, recording authority at decision time.
- **Device/network changes:** new device onboarding, new VPN, new office policies.
- **Session continuity:** RP sessions/JWT claims may retain old roles post-Mover.

### Privilege creep example

```text
Before Mover:
  role = SALES_EXPORTER
  allowedTenant = VN
  knownNetwork = office-A / VPN-A

After Mover:
  role = FINANCE_REPORT_READER
  allowedTenant = SG
  knownNetwork = office-B / VPN-B

Expected:
  REVOKE SALES_EXPORTER / tenant VN entitlement
  GRANT FINANCE_REPORT_READER / tenant SG
  UPDATE work-location context through trusted process
  REEVALUATE sessions, tokens, PAM and direct grants
```

**Do not simply suppress Impossible travel because the user relocated.** An odd event still needs authentication, device assurance, and policy checks. And **location shifts do not automatically strip old roles**; entitlement reconciliation is a separate workflow.

## 24. Leaver, suspension, and rehire: lifecycle overrides geo scores

When someone becomes a **Leaver** or an account is suspended for risk, access policy must never hinge on whether Impossible travel fired.

| JML state | Decision principle | Related evidence |
|---|---|---|
| **Pending Joiner** | No full access before `effectiveAt` per policy | HRIS/contract start date and provisioning state |
| **Active** | Risk-based access + active authorizations | IdP auth, roles, sessions, risk |
| **Mover** | Current rights updated; sessions and geo baseline reviewed | HRIS event, role diff, readback |
| **Suspended/Blocked** | Restrict/deny per policy source | Risk/incident decision, account state |
| **Leaver** | No out-of-policy login/authorization post-effective time | Deprovisioning, token/session revocation, runtime denial |
| **Rehire** | Starts new generation; re-evaluate entitlements | New lifecycle event, mapping, and approval |

A Leaver account may be accessed by an attacker from **the exact same city as the former owner**, leaving Impossible travel silent. Hence **lifecycle deny** must be an independent control gate.

### Late-arriving events

Suppose HRIS sends Leaver version 52 at 10:00, then a worker queue processes Mover version 49 at 10:02. Never let the older event re-grant roles or mark the account Active. Risk engines and IAM orchestrators need **source version, generation, and idempotency**.

### Rehire

The same email or username may be reused upon rehire. Old geo events from a prior lifecycle generation **must not act as continuous session context** for the returning user; likewise old sessions/tokens/roles must never resurrect when the account reactivates.

## 25. Service identities and machine traffic: when not to use Impossible travel

Not every principal is a traveling human. **Service accounts, CI/CD jobs, Kubernetes workloads, cloud principals, and API clients** legitimately call endpoints across multiple regions **simultaneously**.

| Scenario | Why human travel detectors fail | What to check instead |
|---|---|---|
| CI pipeline in Regions A and B | Parallel workloads across zones | Issuer/subject/branch/environment trust |
| Multi-region Kubernetes autoscaling | Pods shift IPs or nodes/clusters | Workload identity, service registry, namespace |
| Cloud service-to-service call | Source IP is cloud NAT gateway | IAM role, account/project, token audience |
| Database replication | Multi-datacenter operations | Machine principal, certificate/trust policy |
| API key used across multiple jobs | No single human operator position | Key sharing, service owner, observed resource actions |
| Federated workload credential | Source issuer differs from target cloud | Token subject/audience, STS session, and role |
| TLS/mTLS machine credential | Certificates usable from many endpoints | Certificate inventory, SAN/trust, key custody |

**Never use "user travel speed" to lock production workloads**. For machine identities, analogous signals are **unusual deployment region, unexpected cloud account, new service principal, issuer/subject anomaly, or key use outside expected environments**. That is a **workload access anomaly** requiring dedicated policy, not human Impossible travel.

### Owner Leaver differs from Service Retired

If an engineer owning a service leaves, transfer ownership/credential custody and review personal access; **never automatically delete a workload with a valid duty**. When a service truly retires, remove **trust, roles, credentials/tokens, and scheduled jobs**, verifying effective access is Denied.

## 26. Guests, contractors, and B2B federation

A **guest** may authenticate at a **home IdP** while accessing a different **resource tenant**. The two sides may observe different IPs, countries, or devices due to federation, proxies, and service placement.

### Maintain three identity contexts

1. **Home identity:** `(homeIssuer, homeSubject)` and home-issued authentication assurance.
2. **Resource identity:** guest/local account ID at the target tenant, sponsor/contract, and entitlements.
3. **Observed request context:** where target RP/API observes connections, sessions, and token audiences.

Do not link guest accounts by email alone; mappings must be stable and attested. **Home IdP login PASS does not prove the guest still holds permissions in the resource tenant**. When sponsor/contract expires, deny access per the resource's authoritative source.

### Characteristic false positives

Partners using cloud VDI in other regions, traffic via security proxies, or users accessing multiple tenants over **divergent routes** can produce two country markers in minutes. Analyze **flow and provenance**, rather than assuming "partner account hijacked."

### Coordinated investigation

When risk is high, the resource organization can block local sessions/grants and notify the partner through approved channels. **Do not share raw session tokens, unnecessary location data, or security logs exceeding authority** across organizations.

## 27. Privileged access, PAM/PIM, and SoD in Impossible travel

For admin, break-glass, payment approvals, or production deployments, anomalies carry far larger impact than routine logins.

| Signal or event | Additional control |
|---|---|
| Impossible travel on admin login | Fresh phishing-resistant MFA, managed device, incident triage |
| Privileged role activation from odd place | PAM/PIM approval, JIT duration, justification, SoD |
| Suspected compromised admin session/login | Revoke privileged sessions/temporary cloud credentials as needed |
| Direct admin grant outside PAM | Discovery/reconciliation with cloud/SaaS resource policies |
| Break-glass used from unfamiliar network | Emergency playbook, independent audit, post-event review |
| Service principal allowed to impersonate admin | Trust/role constraints; do not invent fake human travel risk |
| Mover keeps both create-payment and approve-payment | SoD analysis independent of geo score |
| Leaver retains admin session | Urgent deprovisioning/session termination per SLA |

**PAM session recording** provides action evidence, yet recordings must not be accessible to everyone viewing alerts. Metadata, risk correlation, and recording access must be governed separately.

### Step-up does not replace entitlement

If a user lacks an admin role, completing passkey/MFA does not create admin rights. Conversely, an entitled admin can still be **denied** because their device fails trust policy or the session looks hijacked. **Authorization and authentication/risk** are two independent checks.

### Investigation must not self-grant permissions

A SOC analyst authorized to view risk alerts **is not automatically authorized to reset all admins or read production data**. Containment tasks must run under proper roles and approvals with full actor/audit trails, preventing self-approval and privilege escalation.

## 28. Evaluating risk during an active session

Many systems check Impossible travel **at login**, yet attacks occur **afterward** via stolen cookies, access tokens, or remote sessions.

A defense-in-depth design:
1. **Login-time policy:** evaluate sign-in risk before issuing sessions/SSO assertions.
2. **Token issuance/refresh policy:** evaluate context when minting or refreshing tokens per capabilities.
3. **Session-time policy:** when session IP/device shifts oddly, score risk and prompt step-up.
4. **Action-time authorization:** API/PEP checks subject, action, resource, tenant, and JML/role state.
5. **Privileged action freshness:** demand recent authentication or valid PAM activation.
6. **Event-driven revocation:** high-severity alerts trigger controlled revocation/denial.
7. **Continuous reconciliation:** verify targets/sessions/tokens/roles hold no unauthorized access.

### Risk freshness

A risk signal from last night **need not** block a new session indefinitely after the owner verified, yet must not be ignored if an incident remains open. Record **evaluatedAt, signal window, policyVersion, incident status, and expiry** on risk decisions.

### Authority of the PEP

Apps may send `riskLevel=HIGH` from clients; **never trust that field as authoritative risk input**. PEPs/PDPs must use authenticated service-to-service channels or trustworthy, fresh claims/tokens. Attackers must never self-declare `risk=LOW` to skip controls.

## 29. Triage playbook: from alert to grounded decision

```mermaid
flowchart TD
    D["Travel anomaly detected"] --> Q["Check event quality: actor/time/IP/proxy/geo"]
    Q --> K{"Reliable comparable human events?"}
    K -->|"No"| E["INSUFFICIENT_DATA / false-positive analysis"]
    K -->|"Yes"| C["Correlate device, session, ASN, MFA and JML"]
    C --> R{"Risk and business impact"}
    R -->|"Low or explained"| L["Allow/monitor with evidence"]
    R -->|"Medium"| S["Fresh MFA / device challenge / restrict action"]
    R -->|"High"| H["Contain session/privileged action + SOC review"]
    S --> V["Verify authenticated actor and effective access"]
    H --> V
    V --> A["Audit, owner, incident and policy feedback"]
    E --> A
    L --> A
```

### Step 1: verify data

- Which sources emitted both events; are they authenticated and schema-valid?
- Truly the same identity: `issuer/sub`, account IDs, lifecycle generation?
- Reliable `eventTime` in UTC, free of queue replay/late arrival distortions?
- Were IPs in proxy chains taken from **trusted ingress**?
- GeoIP dataset version/confidence/radius? Any conflicting data from other sources?
- Are both **interactive human logins**, or is one a refresh/API/backend call?

### Step 2: gather classification context

- Same or different managed device? Same trusted IdP session or two sessions?
- Does corporate VPN failover or network maintenance explain the IPs?
- How reliable are ASN/residential/cloud/hosting and reputation signals?
- Authentication method/assurance, latest step-up, any odd MFA challenges?
- Any role grants, secret reads, transfers, data exports, or trust edits around that time?
- Employee/guest/admin/service account? Recent JML events?
- Did the user report a lost device, leaked credential, or odd MFA pushes?

### Step 3: decide and verify

- Classify `FALSE_POSITIVE/EXPLAINED`, `INDETERMINATE`, `SUSPICIOUS`, or `CONFIRMED_COMPROMISE` **with evidence**.
- If severe, contain per policy/authority; do not wait for the user to log out manually.
- Verify **session/token revocation and effective access**; a `CLOSED` ticket alone proves no block.
- Post-triage, update **known egress metadata** or risk policies if needed, preserving change approval and rollback.

### Contacting the user

Use **trusted organizational channels** like official apps/IdP, verified helpdesk, or security notifications per policy. Never email strange login links in high-risk alerts; direct users into known apps to confirm if needed.

## 30. Containment and residual access: closing an alert is not closing a session

When account/session compromise is substantiated, actions may include:

| Component | Containment per risk level | What to verify |
|---|---|---|
| **IdP account** | Temporarily block risky sign-ins, force reauth, disable per incident | Are new logins actually blocked? |
| **IdP session** | Revoke SSO session | Are RP sessions still active? |
| **RP application** | Invalidate server-side session IDs | Can stolen cookies still be used? |
| **OAuth refresh token** | Revoke grant/token family at issuer | Are issued access tokens still unexpired? |
| **OAuth access token** | Introspection/revocation/denylist/short TTL per capability | Do resource servers still accept JWTs? |
| **PAM/PIM** | Terminate privileged sessions/activations | Direct admin roles and temporary cloud credentials? |
| **SCIM/IGA** | Suspend/disable User or revoke entitlements with authority | Local accounts/direct grants/sessions? |
| **Device** | Revoke device trust/certificates per incident | Do sessions/credentials from that device remain? |
| **Service/workload** | Strip trust/roles if compromised/retired | Temporary sessions and scheduled grants? |
| **API/PEP** | Deny target actions/resources/identities as fitting | Runtime denial within relevant scope? |

**Never auto-reset passwords or disable all accounts just because GeoIP erred.** Yet when **token theft, odd admin roles, or user denial of login** is evidenced, contain promptly without downgrading severity simply because a user passed MFA.

### Revocation timeline

```text
T0  Risk signal detected
T1  SOC/policy decides containment
T2  IdP/session/token/grant operation submitted
T3  Target readback confirms configured state
T4  Resource API/PEP denies previously allowed action
T5  Audit confirms scope or marks remaining gaps
```

**`T2` differs from `T4`.** With self-contained JWTs, role caches, multi-region replication, or surviving sessions, access can outlive revocation calls. Record `PARTIAL/UNKNOWN`, SLAs, owners, and compensating controls when full verification is incomplete.

### Scoped verification

Never execute destructive APIs or replay **suspected stolen production tokens** outside authorized test harnesses. Use read-only policy simulations, target session-status APIs, sandbox resources, or approved negative tests. Always document **test scope and observation limits**.

## 31. Threat model: how attackers evade and exploit the detector

Impossible travel is **one detection layer**, not complete anti-account-takeover armor.

| Technique/situation | How the detector can fail | Complementary defenses |
|---|---|---|
| Attacker uses residential proxy near user | **False negative**: two IPs sit close | Device assurance, phishing-resistant MFA, session analysis |
| Stolen cookie used in same region | No new login pair generated | Session binding/revocation, high-value action policy |
| Attacker drives cloud-hosted browser | Geo shows datacenter | Client posture, issuer/session evidence |
| Legitimate VPN routing switches PoP | **False positive**: geo hops countries | Verified corporate egress and context |
| Faulty IP geolocation database | Pair produces phantom speed | Confidence/accuracy policy and provider versions |
| Unprotected `X-Forwarded-For` header | User injects fake IP | Trusted proxy chain configuration |
| Out-of-order events | Infinite/invalid apparent speed | UTC `eventTime`, source sequence/version |
| Multi-tenant email collision | Two people merged into one user | `(issuer,sub)` + canonical ID |
| Service traffic paired with human login | False alert from cloud region | Event semantics and workload classification |
| Alert flooding/detection spam | SOC misses real incidents | Dedup, thresholds, queue health, escalation |
| Attack post-cached risk score | Policy Allows on stale snapshot | Risk freshness and action-time PEPs |
| Stale token post-account revocation | API keeps Permitting | Revocation strategy, TTL, and resource checks |
| User coerced into approving MFA push | Step-up exploited | Phishing-resistant methods, fatigue prevention |
| Device compromise on managed laptop | Device trust stays green | Behavior, EDR/incident context, step-up |

**Never use a "familiar" network list to waive all scrutiny.** Someone holding corporate VPN access can also operate from trusted egress. **Do not expose full thresholds and suppression rules to clients** if that helps evade policies; balance auditor explainability with anti-abuse protection.

### Risk policies do not replace RBAC/ABAC rules

An attacker needs no impossible travel if an account holds **excessive scope** from the start. Least privilege, SoD, object-level authorization, and deprovisioning remain core defenses.

## 32. Audit evidence: proving signals, decisions, and outcomes

An auditable Impossible travel alert must connect **observation → enrichment → risk decision → enforcement → verification**.

| Evidence group | Fields to store |
|---|---|
| **Detection** | Alert ID, detector/model version, event pair IDs |
| **Identity** | Canonical `identityId`, issuer/subject reference, lifecycle generation |
| **Source** | IdP/RP source IDs, `eventTime`, ingestion/source versions |
| **Network** | Protected IP references, network class, ASN, proxy confidence |
| **Geolocation** | Provider/version, location estimate, accuracy/confidence |
| **Math/risk** | Distance, elapsed time, computed speed, adjusted uncertainty, rule version |
| **Context** | Device refs, session refs, MFA/assurance, new ASN, known egress |
| **Decision** | Policy ID/version, `ALLOW/STEP_UP/DENY`, decision time, actor |
| **Enforcement** | IdP/RP/PEP action, operation ID, affected sessions/tokens |
| **Verification** | Target readback, runtime Deny/Permit checks within authorized scope |
| **Investigation** | Analyst decision, evidence limits, user confirmation reference if any |
| **JML** | Current status/version, role/tenant policy, Mover/Leaver `effectiveAt` |
| **Privacy** | Data classification, retention, access logs, redaction status |
| **Closure** | Outcome, false-positive category, residual risk, owner/deadline |

### Illustrative decision JSON

```json
{
  "riskDecisionId": "risk-2026-1123-041",
  "signalType": "IMPOSSIBLE_TRAVEL",
  "evaluationTime": "2026-11-23T02:09:00Z",
  "subject": {
    "identityId": "person-1042",
    "lifecycleGeneration": 7
  },
  "observationEventIds": ["auth-101", "auth-102"],
  "geoAssessment": {
    "apparentDistanceKm": 1200,
    "elapsedMinutes": 8,
    "estimatedApparentSpeedKmh": 9000,
    "dataConfidence": "MEDIUM",
    "knownCorporateEgressExplainsPair": false
  },
  "riskAssessment": {
    "riskLevel": "HIGH",
    "supportingSignals": ["NEW_DEVICE", "UNFAMILIAR_ASN"],
    "modelVersion": "travel-risk-v5"
  },
  "policyDecision": {
    "policyId": "adaptive-access-prod",
    "policyVersion": "v12",
    "action": "STEP_UP_AND_RESTRICT_PRIVILEGED",
    "status": "ENFORCEMENT_PENDING"
  },
  "privacy": {
    "rawIpIncluded": false,
    "rawTokenIncluded": false,
    "classification": "RESTRICTED"
  },
  "finalOutcome": "NOT_YET_VERIFIED"
}
```

Numbers are **hypothetical scenarios**; `HIGH` is a **risk policy tier**, not mathematical attacker probability. `ENFORCEMENT_PENDING` must never flip to `BLOCKED_CONFIRMED` until enforcement points return verifiable results.

### Never copy secrets

Never record raw access tokens, refresh tokens, session cookies, passwords, OTPs, private keys, or full IPs needlessly. Even protected references and device IDs can constitute personal/behavioral data requiring access controls and purpose-bound retention.

## 33. Privacy, fairness, retention, and data-use boundaries

Impossible travel consumes behavioral and inferred location data, risking **excessive surveillance** without governance.

Principles:

1. **Purpose limitation:** data serves disclosed, approved access security/investigations, never silently repurposed for timekeeping or productivity scoring.
2. **Data minimization:** collect only IP/device/location granularity needed for risk policy; redact exported evidence by audience.
3. **Access control:** security analysts/auditors view only scoped incidents and tenants; never expose user travel timelines broadly.
4. **Retention:** define timelines for raw events, normalized features, incidents, audits, and legal holds per policy/obligations.
5. **Transparency and recourse:** let users report **VPNs, travel, or false positives** over trusted channels without forcing unnecessary exact coordinates.
6. **Bias assessment:** never treat country/presence as grounds for automated discrimination; watch false-alert rates on remote/roaming/mobile users.
7. **Provider quality review:** track GeoIP dataset versions, updates, and reliability; inspect coverage by region/network, not average accuracy alone.
8. **Secure analytics:** encrypt and audit access to raw IP/device stores, transmitting strictly via managed channels.
9. **Cross-border considerations:** guest/B2B and data residency may demand legal/privacy reviews.
10. **No secret propagation:** logs/risk pipelines must never become secondary credential leak points.

**Never turn on precision location/GPS by default to "fix" IP geolocation**. If a design genuinely requires device coordinates, obtain proper legal/policy basis, permissions, and transparency; GPS too can be spoofed or unavailable.

### Reviewing user impact

If a new rule repeatedly locks employees in a country or network class without real incidents, **re-tune signal quality and policies**. High deny counts are not proof of a good detector.

## 34. KPIs, threshold tuning, and operational quality

| Metric | What to measure/explain |
|---|---|
| **Impossible travel alerts per 1,000 logins** | Segmented by app/tenant/device class, not aggregate alone |
| **Confirmed malicious share** | Share of alerts verified as compromise among investigated samples |
| **False-positive rate** | Segmented by corporate VPN, mobile, VDI, roaming, guest |
| **Signal precision/recall** | Compute only with trustworthy ground truth; never fabricate recall |
| **Geo low-confidence rate** | Share of events lacking sufficient geographic quality |
| **Detection latency** | From `eventTime` to risk signal; affected by late arrivals |
| **Step-up success/failure** | How many logins/challenges complete legitimately |
| **User friction/outage** | Misblocked time, support tickets, and work disruption |
| **Privileged action protection** | Were high-risk admin actions held/stepped-up per policy? |
| **Effective containment latency** | From decision to actual API/session Deny |
| **Residual token/session backlog** | How many incidents remain `PARTIAL/UNKNOWN` |
| **Known-network data freshness** | Are corporate egress inventories and provider datasets current? |
| **Identity mapping quality** | How many events fail mapping to exact identity/tenant/session? |
| **JML exception rate** | Leaver/Mover grants/sessions retaining rights despite low geo risk? |
| **Audit completeness** | Event pairs, decisions, enforcement, and verification all linked? |
| **Rule/model change impact** | Drift after GeoIP database, threshold, policy, or VPN topology updates |

### Tuning methodology

- Run rules in **monitor mode** over authorized data, verify sources, and categorize false positives.
- Sample **stratified by network/tenant/risk tier**, not just dramatic incidents.
- Compare **thresholds and supporting signals**, measuring user friction rather than minimizing alert counts blindly.
- Stricter actions can apply to privileged accounts, backed by **recovery and audit workflows**.
- Version policies, provider databases, and scoring; maintain rollback readiness.
- Periodically review known egress lists with network owners and expiries.
- Feed investigated incident conclusions into detection tuning, avoiding marking "benign" solely because a user clicked a prompt.
- Measure **enforcement effectiveness**, not just detector accuracy.

**`riskLevel=HIGH` does not represent 90% or 99% probability** unless explicitly calibrated and defined. Dashboards should surface **confidence and rationale**, avoiding false precision.

## 35. Test matrix for Impossible travel and Risk-based access

Exercise using **sandboxes, synthetic identities, and authorized simulated events**; never trigger suspicious logins on real accounts or replay suspected stolen tokens just for reports.

| ID | Scenario | Expected outcome |
|---|---|---|
| IT-01 | Two interactive logins, same identity, far apart in short time | Generates candidate per threshold and geo quality |
| IT-02 | Two events with identical `eventId` from queue retry | Deduplicated; does not emit two alerts |
| IT-03 | Identical email yet different `issuer/sub` | Does not merge two users |
| IT-04 | Same email, different lifecycle generation | Not treated as continuous session |
| IT-05 | Event B timestamp precedes A due to late ingest | Ordered by `eventTime`/source version; no negative speed |
| IT-06 | `deltaTime=0` from clock bug | `INSUFFICIENT_TEMPORAL_CONFIDENCE`; no divide by zero |
| IT-07 | IP geolocation is country-level only | Does not fabricate pinpoint coordinates |
| IT-08 | Geo accuracy radius exceeds distance | Lowers confidence; avoids certain false positive |
| IT-09 | Two IPs in verified corporate VPN egress family | Adjusts geo risk without dropping other controls |
| IT-10 | VPN failover between two countries within minutes | Categorized as false positive with evidence |
| IT-11 | Mobile carrier CGNAT switches gateways fast | Recognizes network pattern and dampens false alerts |
| IT-12 | VDI/cloud browser egress differs from laptop | Separates network placement from user location |
| IT-13 | IP from untrusted `X-Forwarded-For` | Ignores spoofed header and avoids bad geo |
| IT-14 | Interactive login vs backend refresh request | Skips human travel calculation when semantics differ |
| IT-15 | Human event vs Kubernetes service account call | Never merged as one person |
| IT-16 | No trustworthy source IP found | `INSUFFICIENT_DATA`; no auto-compromise |
| IT-17 | Two nearby IPs, yet new device + suspicious session reuse | Other risk signals still fire |
| IT-18 | Attacker uses residential proxy in same region | Geo detector may stay quiet; device/behavior tests protect |
| IT-19 | Passkey user on managed device, odd geo via proxy | Policy avoids over-blocking while checking context |
| IT-20 | MFA push fatigue alongside geo anomaly | Escalates/contains per policy |
| IT-21 | User passes step-up yet lacks RBAC role | API still Denies |
| IT-22 | Holds admin role, yet HIGH geo risk and untrusted device | PAM/high-risk action held/denied |
| IT-23 | Session cookie stolen while IdP login unchanged | RP session anomaly/revocation tested separately |
| IT-24 | Old JWT remains within `exp` post-revoke | Identifies residual access and mitigation |
| IT-25 | RP logout while OAuth refresh token stays active | Does not claim all tokens revoked |
| IT-26 | OIDC RP gets IdP login success for Leaver account | RP denies per lifecycle |
| IT-27 | Leaver event arrives mid-login | Lifecycle fence/reconciliation blocks access |
| IT-28 | Mover changes location, old role unrevoked | Flags entitlement creep independently of geo context |
| IT-29 | Stale Mover event arrives after newer Leaver event | Version/generation blocks re-provisioning |
| IT-30 | Rehire with same email, prior-generation sessions remain | Old sessions/roles never restored |
| IT-31 | Joiner first login from baselineless network | Risk unknown; do not assume attacker |
| IT-32 | Guest home IdP uses VDI in different region than resource RP | Correlates federation and network path |
| IT-33 | Guest sponsor expired while home IdP remains ACTIVE | Resource tenant Denies per contract |
| IT-34 | Multi-region CI job mints tokens concurrently | Skips human travel detector |
| IT-35 | Retired workload still mints short-lived credentials | Trust/role revocation policy blocks |
| IT-36 | PAM session active after role revoked | Privileged residual access flagged |
| IT-37 | Risk event delivered twice to IdP/RP | Correlation and idempotency prevent double containment |
| IT-38 | Rule receives client-supplied `riskLevel=LOW` | Untrusted value ignored |
| IT-39 | Model version changes during open incident | Audit preserves each decision's policy/model version |
| IT-40 | Geolocation provider updates dataset | Drift/version explainable |
| IT-41 | HIGH risk yet enforcement API times out | `PARTIAL/UNKNOWN`, never `VERIFIED` |
| IT-42 | Global RP logout triggered when only one session needed revoke | Policy scope prevents accidental cutoff |
| IT-43 | Analyst views other tenant's alert by guessing ID | Backend denies object-level access |
| IT-44 | Raw access token/cookie logged in risk event | Redaction security test FAILs |
| IT-45 | Timestamps from varied timezones lacking offset | Flags time-quality error; no phantom speed |
| IT-46 | Alert marked benign lacking source evidence | Quality workflow blocks auto-closure |
| IT-47 | Corporate egress allowlist expired | Stale config cannot suppress signals |
| IT-48 | Risk engine down when user calls admin API | Enforces approved fail-safe policy |
| IT-49 | User genuinely travels, verified device | Not unreasonably locked over old baseline |
| IT-50 | API policy checks only `session=ACTIVE`, ignoring resource tenant | Caught by BOLA/ABAC test |
| IT-51 | High-risk incident handled yet old token still Permits | Closure status PARTIAL with follow-up |
| IT-52 | Missing RP audit due to expired retention | `EVIDENCE_GAP`, not "no misuse" |

### Three test groups to separate

1. **Detection quality:** correlation, timing, distance, geolocation, and false positives.
2. **Policy/enforcement:** step-up/deny/Allow, session/role/resource checks, multi-region consistency.
3. **Lifecycle/audit:** JML, revocation, evidence completeness, privacy, and incident closure.

**An emitted alert does not prove the attacker was blocked.** Likewise **one runtime negative test** verifies only the tested API/role/session scope, not every access path automatically.

## 36. End-to-end scenario: Impossible travel signal before privileged access

An enterprise operates HRIS, OIDC SSO IdP, HR Portal, Finance API, PAM, and IGA/SCIM. Employee **Ha** holds canonical `identityId=person-1042`, role `FINANCE_REPORT_READER`, and can request a privileged admin role via PAM when approved.

### Phase A — Joiner and valid session

HRIS confirms Ha reached employment start date. IGA grants baseline roles per policy. Ha signs into HR Portal at 09:00 via passkey on managed laptop D1. IdP creates a session with metadata; the RP verifies the OIDC flow and sets its own session cookie.

A `LOW` status here grants no extra roles. Finance API still checks **subject, action, resource, tenant, role, and session validity**.

### Phase B — Impossible travel candidate

At 09:08, a sign-in hits Finance Portal with the same `issuer/sub` from an IP geolocated ~1,200 km away, on unmanaged device D2 and an unfamiliar ASN. The geo risk engine calculates ~9,000 km/h apparent speed and marks `HIGH` under illustrative policy.

**No compromise verdict yet**: Security checks timestamps, GeoIP provider version, proxy chain, device trust, and whether a VPN shifted egress.

### Phase C — Action-risk-based decision

Risk policy lets the portal **block the new D2 login pending step-up and verification**, while **disallowing PAM role activation** from D2. Ha is directed to confirm via the official IdP channel, never a strange email link.

If D2 turns out to be a **legitimately deployed corporate VDI** matching all details, the incident can close as `EXPLAINED_NETWORK_TRANSITION` with evidence and controlled metadata updates. Never let an employee self-asserting "I'm on VPN" unlock full access.

### Phase D — If confirmed as an unfamiliar device

Suppose Ha denies using D2 and logs show an admin role activation attempt. Security executes its playbook: terminate D2's session, assess account recovery/credential compromise, inspect IdP/RP sessions, OAuth refresh/access tokens, and PAM activations, and reconcile direct grants. **Never treat a failed step-up as proof that already-issued tokens are dead.**

### Phase E — Mover then Leaver

A month later, Ha transfers departments. HRIS Mover updates location context and team, while IGA revokes unneeded Finance rights. **The detector must never suppress role revocation** just because the IP looks valid in the new region.

Later, when Ha becomes a Leaver, the account must be blocked per lifecycle even if logins appear from a "normal region" with zero Impossible travel. Old RP/PAM sessions/credentials are handled per deprovisioning and SLAs, with readback/runtime evidence.

### Phase F — Auditing and learning from the incident

The audit bundle links **both auth events → GeoIP version/confidence → device/ASN/session context → risk policy decision → IdP/PAM actions → token/session readbacks → verification results**. If a SaaS lacks a session revocation API, mark `PARTIAL` with a deadline and compensating control.

From the incident, IAM improves corporate VPN egress inventories, evaluates detector precision, and tightens protections on **new unmanaged device + privileged action**, rather than blindly bumping km/h thresholds to cut alerts.

**Lesson:** Impossible travel adds value as **one signal among corroborating evidence**, paired with real enforcement and linked to the identity lifecycle; high apparent geographic speed alone never proves intrusion.

## 37. Common misconceptions

**1. "Two IPs in two countries in 5 minutes definitely means hacked account."** Could be VPN, NAT, proxy, VDI, or geo inaccuracy.

**2. "IP geolocation is accurate GPS."** It estimates IP/egress location with varying reliability.

**3. "Speed over threshold is forensic proof."** Thresholds are engineering heuristics needing source provenance, confidence, and bounds.

**4. "No Impossible travel means the account is safe."** Attackers use proxies near the user, stolen cookies, or the compromised machine itself.

**5. "Every event works for travel calculations."** Backend refreshes, service-to-service calls, and human interactive logins have distinct semantics.

**6. "Matching emails mean the same identity."** Use issuer/sub, canonical ID, tenant, and lifecycle generation.

**7. "Corporate VPNs are always safe; skip all signals."** VPN accounts can be stolen too; only adjust geo weighting in context.

**8. "Passkey/MFA passed means risk policy is unnecessary."** Sessions/devices can be hijacked; auth assurance never replaces authorization.

**9. "Step-up done means admin rights granted."** Admin rights need roles, scope, approval/SoD, and PAM controls.

**10. "Risk scores can replace RBAC/ABAC."** Risk is conditional; roles and resource authorization remain independent.

**11. "IdP logout closes every session."** RP sessions, refresh/access tokens, and PAM have independent lifecycles.

**12. "Issuer revocation makes APIs reject JWTs immediately."** Resource servers accepting self-contained tokens trust them until `exp` lacking extra checks.

**13. "Relocating staff requires disabling the geo detector."** Update baselines from trusted sources; never turn off controls.

**14. "For Leavers, just wait for logins from odd places."** Lifecycle denials must trigger even from familiar locations.

**15. "Machine identities in two regions are impossible travel."** Multi-region workloads are normal; use workload-specific anomalies.

**16. "Alert fired and ticket Closed means controls work."** Verify step-ups, denies, revocations, and audit scopes.

**17. "The finer the location data, the better."** Over-collection raises privacy risk; enforce purpose limits and bounds.

**18. "Low alert rates prove high detector accuracy."** The detector might simply be blind; measure precision/coverage/ground truth appropriately.

## 38. Implementation checklist for Impossible travel in Risk-based access

1. **Scope:** Is the detector scoped to interactive human logins, excluding machine/API/refresh traffic?
2. **Source:** Are IdP/RP event producers, proxy chains, and timestamps authenticated?
3. **Identity:** Uses `(issuer,sub)`, canonical ID, tenant, and lifecycle generation instead of email alone?
4. **Event semantics:** Are A/B pairs comparable, deduplicating login/SSO events and handling late arrivals?
5. **Time:** Are UTC `eventTime`, clock skew, source sequences, and lookback windows managed?
6. **Network provenance:** Is client IP pulled from trusted ingress, ignoring forged forwarding headers?
7. **GeoIP:** Are provider/data versions, accuracy/confidence, and IP prefix updates tracked?
8. **Uncertainty:** Do distance/speed account for positional uncertainty without false precision?
9. **Threshold:** Are thresholds/logic calibrated to risk and real data rather than fixed physical laws?
10. **False positives:** Are corporate VPNs, SASE, VDI, mobile CGNAT, roaming, and shared NAT classified?
11. **False negatives:** Are residential proxies, same-region attacks, cookie hijacks, and compromised devices covered by other signals?
12. **Device:** Do managed devices/attestation, new devices, and posture have trusted sources?
13. **Session:** Are `sid`/session refs tracked, separating IdP from RP sessions?
14. **Token:** Are access/ID/refresh tokens, audiences, and revocation effectiveness distinguished?
15. **SSO:** Are supported session and logout integrations clear across IdP/OP, OIDC RPs, and SAML SPs?
16. **MFA:** Does step-up pick fitting methods—phishing-resistant when required—avoiding push fatigue?
17. **Risk score:** Separates confidence, anomaly, and business impact with clear model/policy versions?
18. **Decision:** Are Allow/Monitor/Step-up/Restrict/Hold/Deny rules documented and pre-tested?
19. **Enforcement:** Do IdP/RP/API/PAM PEPs enforce decisions instead of just logging alerts?
20. **Authorization:** Are action–resource–tenant/SoD checked independently of geo scores?
21. **Joiner:** Do initial logins/new devices have sensible baselines without opening roles pre-`effectiveAt`?
22. **Mover:** Does work-location context update via trusted sources while old roles revoke without accumulation?
23. **Leaver/Rehire:** Do lifecycle denies and generations block old rights/sessions even under normal geo?
24. **Guest/B2B:** Are home IdP, resource tenant, sponsor, and proxy paths correlated accurately?
25. **Service/NHI:** Are multi-region machines spared human travel locks while covered by workload trust checks?
26. **Privileged:** Do admin/PAM/JIT require step-up, approvals, SoD, and active-session checks on high risk?
27. **Containment:** Are playbooks ready for IdP/RP sessions, refresh/access tokens, PAM, and direct grants during real incidents?
28. **Residual access:** Are readbacks and API Deny checks performed, marking `PARTIAL/UNKNOWN` when evidence lacks?
29. **Incident triage:** Does SOC verify source quality, device/network, and user confirmation via trusted channels?
30. **Audit:** Are event pairs, geo datasets, decisions, policy versions, actor/enforcement, and verification linked?
31. **Privacy:** Are raw credentials omitted, with IPs/devices/geo minimized, access-controlled, and retained per policy?
32. **Monitoring:** Track detection latency, false positives, gaps, support friction, and effective revoke latency?
33. **Drift:** Do GeoIP provider, VPN architecture, or threshold updates undergo impact analysis and rollback planning?
34. **Testing:** Tested negative cases for IP spoofing, same-region attacks, VDI, stale JWTs, Mover/Leaver, and role bypasses?
35. **Closure:** Mark `VERIFIED` strictly for proven scope, with owners, deadlines, and compensating controls for exceptions?

**Impossible travel is an alerting signal regarding apparent locations of authentication events—neither a physical measurement of human whereabouts nor definitive proof of account compromise.** A high-quality **Risk-based access** system combines **stable identities, event times, GeoIP reliability, VPN/proxy context, device assurance, session/token state, and resource risk** to drive appropriate **Allow, Step-up, Restrict, Deny, or Incident responses**. Connected with **IdP/SSO, SCIM, RBAC/ABAC, PAM, service identities, Joiner–Mover–Leaver, auditing, and reconciliation**, organizations catch suspicious activity while curbing false positives, protecting privacy, and shrinking **residual access** after role transitions or terminations.

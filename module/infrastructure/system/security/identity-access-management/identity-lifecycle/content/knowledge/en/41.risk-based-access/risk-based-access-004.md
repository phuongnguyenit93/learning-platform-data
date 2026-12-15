# Location Signals: Location Signals in Risk-based Access and the IAM Identity Lifecycle

> **Chapter: Risk-based access.** A **location signal** is data or evidence helping a system estimate **where a user, device, session, or workload is connecting from**, at what confidence level, and at what point in time, in order to assess access risk. Location sources may include IP/GeoIP, corporate network zones, VPN egress, proxies, Wi-Fi, OS-provided location, cellular signals, cloud regions, or verified access at network gateways. **Location is a contextual signal; it does not prove identity, intent, or safety on its own.** In the IAM Identity Lifecycle, location works alongside Joiner–Mover–Leaver, IdP/SSO, MFA, SCIM, RBAC/ABAC/PBAC, privileged access, machine identities, and auditing to reduce residual access without locking out legitimate users.

## Learning objectives

After this lesson, you will be able to:

1. Define location signals and distinguish **IP-estimated location**, **device location**, **network zone**, **declared work location**, and **resource context**.
2. Understand **provenance, accuracy, confidence, freshness, spoofability, representativeness, and missingness** of location signals.
3. Explain why **VPNs, proxies, NAT, mobile carriers, remote desktops, cloud egress, IPv6, CGNAT, and roaming networks** can make inferred locations differ from a user's physical location.
4. Design **known/trusted locations, geofencing, unfamiliar-location, and impossible travel** rules and combine signals in risk-based access without treating location as a sole authentication factor.
5. Translate risk outcomes into appropriate actions: **allow, step-up MFA, scope restriction, reauthenticate, block, investigate**, including handling unknown locations.
6. Integrate location into **IdP conditional access, SSO, OAuth/OIDC/SAML, RBAC/ABAC/PBAC, PAM/JIT**, and authorization at Resource Servers.
7. Handle **Joiner–Mover–Leaver, contractors, remote work, travel, lost-control devices, and workload identities** so stale sessions/tokens cannot bypass new policies.
8. Apply **data minimization, privacy, retention, accuracy testing, auditing, and false-positive review** for potentially sensitive location data.
9. Build policies/pseudocode, data flows, test matrices, practical scenarios, and enforcement verification criteria.

## 1. Why do location signals matter?

Suppose Lan usually signs into Finance Portal on a corporate laptop from a corporate network in Vietnam. A new login attempt arrives from an IP mapped by a GeoIP database to another country, from an unregistered device, requesting export of sensitive data.

Do not immediately infer account theft: Lan may be traveling for business, using a VPN, corporate proxy, or a mobile network whose egress lies elsewhere. However, **multiple simultaneous anomaly signals** can elevate risk and warrant extra verification.

A sensible policy might:

1. Record source IP, ASN, proxy/VPN classification, timestamp, and geolocation confidence.
2. Evaluate **human identity, device registration, MFA assurance, role, and resource sensitivity**.
3. Compare current connection location against trusted history, treating it as a **statistical signal**, not proof of fraud.
4. For standard sign-ins: prompt step-up MFA or device proof if required by policy.
5. For high-risk data exports: block or restrict until trustworthy verification is completed.
6. Audit decision rationale, signal confidence, and recovery paths for legitimate users.

**Key takeaway:** location helps spot anomalies, yet Permit/Deny decisions must still rest on **identity eligibility, permissions, context, policy, and active enforcement mechanisms**.

## 2. Location signals are not "where the user is standing"

Several distinct concepts are lumped under "location" despite different semantics:

| Type | Example | What it actually indicates |
|---|---|---|
| **Connection geolocation** | GeoIP infers login gateway IP belongs to city/country A. | Estimated location of **the observed network address**, not necessarily the human. |
| **Device location** | Coordinates supplied by OS when permitted by User. | Device position per technology and permissions, with varying accuracy. |
| **Network zone** | Access via corporate VPN egress, office network, or verified private gateway. | Relationship to managed network infrastructure; does not mean person is in the office. |
| **Declared work location** | HR lists employee under Hanoi branch. | Registered/assigned work site, **does not prove current physical presence**. |
| **Service region** | Workload runs in a cloud region per resource metadata. | Deployment region of resource or server, not a human's location. |
| **Resource jurisdiction** | Data must only be processed within a designated area. | Resource/legal constraint, which may differ from client GeoIP. |
| **Session historical location** | A login last week showed a different GeoIP. | Historical observation, subject to lag and error. |
| **Physical facility proof** | Access badge, onsite turnstile, or controlled presence verification. | Separate presence evidence with defined validity/trust; does not replace authentication. |

### Example of divergence

~~~text
Employee HR workLocation: Ho Chi Minh City
Actual person: traveling in Da Nang
Laptop network: corporate VPN
VPN public egress: Singapore
GeoIP country: Singapore
Protected workload region: Southeast Asia

Conclusion:
    Network egress location != exact physical location
    HR workLocation != current session location
    Resource region != user location
~~~

Seeing GeoIP egress and concluding Lan "is in Singapore" **lacks solid basis**. Observed locations must carry **source, signal type, and confidence**.

## 3. Location signal sources and characteristics

| Source | Typical data | Strengths | Limitations/risks |
|---|---|---|---|
| **Public IP + GeoIP** | Estimated country, region, city, ISP/ASN. | Ubiquitous at login gateways; needs no user GPS. | VPN, proxy, NAT, mobile carriers, stale GeoIP data; uneven accuracy. |
| **ASN/IP intelligence** | Network name, hosting/provider, egress type, proxy risk. | Separates consumer vs datacenter networks; aids risk scoring. | ASN does not confirm bad actor; classification has false positives. |
| **Corporate network zones** | Managed egress CIDRs, gateway ID, tunnel identity. | Verifies path through organization-managed infrastructure. | Egress location does not prove clean device or user; split tunneling skews results. |
| **Device OS location API** | Coordinates, accuracy, observation timestamp. | Closer to device position than GeoIP. | Privacy, permissions, spoofing/mock locations, compromised devices. |
| **Wi-Fi positioning** | Wi-Fi access point, SSID/BSSID, or inferred position. | Useful in some indoor environments. | Client data spoofable; AP location databases drift; PII. |
| **Cellular/network mobility** | Cell/network area, roaming info. | Helpful for mobile devices. | Variable accuracy, carrier routing/roaming, limited data access. |
| **GPS/GNSS** | Lat/long and accuracy estimate from device. | High outdoor accuracy possible. | Indoor failure, spoofing, privacy, not implicitly trusted by browsers/IdP. |
| **Facility access system** | Gate badge, site zone, and timestamp. | Separate evidence of physical facility interaction. | Badge sharing/tailgating; does not prove who holds the remote session. |
| **Cloud control plane** | Region, VPC, workload identity, host metadata. | Useful for workload/resource placement. | Cloud region may differ from egress IP; metadata does not prove user origin. |
| **Endpoint management/attestation** | Device identity, posture, enrollment, location if authorized. | Ties into trusted device context. | Managed devices can still be compromised; location permission/freshness vary. |

### No single source is "absolute proof"

GPS can accurately locate a device **when genuine and fresh**, yet malicious apps or controlled clients can report fake coordinates. GeoIP helps at country level yet fails at street level. Office egress only tells which network address carried the flow. **Access risk requires multiple independent sources and provenance-tracked data**, never blind trust in one location field.

### IP, ASN, and location are distinct data items

- **Public IP:** network-layer gateway address observed; changes frequently.
- **ASN/ISP:** network owning/routing the IP; not the user's address.
- **GeoIP:** mapping IP → estimated region, varying by provider and time.
- **Reputation:** signal regarding suspicious behavior of an IP or network, not location.
- **Proxy/VPN detection:** inference of intermediary paths; legitimate VPNs are not fraud.

If a login from a datacenter ASN is rated high risk, state **risk due to network classification**, rather than claiming the user is physically sitting inside a datacenter.

## 4. Limitations of GeoIP and intermediary networks

### 4.1. VPNs and enterprise proxies

Someone working from home may turn on a corporate VPN exiting in another country. Thousands of employees appear behind a single public IP. **Matching IPs** does not prove same device/person; **distant IPs** do not prove the person is there.

### 4.2. NAT, CGNAT, and mobile carriers

Carrier-grade NAT and mobile infrastructure route through centralized egress far from physical devices. Switching between Wi-Fi and 4G/5G mid-session shifts IP/GeoIP rapidly without account takeover.

### 4.3. IPv6 and IP rotation

Devices rotate IPv6 privacy addresses or run multiple links concurrently. Comparing IPs like permanent device IDs triggers false positives and misses sessions sharing one network.

### 4.4. Remote desktop, VDI, and browser isolation

A user sits in Vietnam while operating via **VDI/remote browser** hosted in a datacenter. Target apps observe the VDI's IP, not the user's address. Policies distinguishing these need **trusted upstream context**, not target-side GeoIP guesses.

### 4.5. Tor, hosting proxies, and anonymization

Traffic via Tor or anonymizing proxies may raise risk on certain resources, yet remains a **connection-path signal**. Privacy-conscious employees, ISPs, or corporate tools can exhibit similar traits. Policies should combine **device assurance, authentication, and action sensitivity**.

### 4.6. Forged client location signals

Coordinates submitted via browser/mobile APIs can be tampered with or mocked lacking proper trust/attestation. A self-added header like `X-User-Location: office` **is not authoritative evidence**. Only components over designated authenticated/trusted channels may supply decision context.

## 5. Reliability: confidence, accuracy, freshness, and provenance

Do not store just a `country` column. Every signal needs metadata describing **how it formed, confidence level, and usage window**.

### Recommended fields

| Attribute | Example | Why |
|---|---|---|
| signalId | loc-sig-882 | Correlate and dedupe. |
| subject/sessionRef | idp:sess-88 | Know which session owns the signal. |
| observedEntity | network-egress / device / workload | Avoid calling egress results the human's location. |
| sourceType/sourceId | GEOIP_PROVIDER / OS_LOCATION / CORPORATE_GATEWAY | Provenance and auditability. |
| observedAt | 2026-12-01T09:00+07:00 | When the source observed it. |
| receivedAt | 2026-12-01T09:00:02+07:00 | Ingest latency. |
| locationGranularity | COUNTRY / REGION / CITY / COORDINATE | Precision usable by policy. |
| accuracyRadius | 2000m, if provided | Avoid treating as exact pinpoints. |
| confidence | HIGH/MEDIUM/LOW or calibrated score | Certainty per specific method. |
| freshnessLimit | 5 minutes for runtime signal, example | Avoid reusing stale locations for long Permits. |
| ip/ASN metadata | protected reference | Network analysis without over-logging. |
| proxy/vpn classification | CORP_EGRESS / ANON_PROXY / UNKNOWN | Prevent physical-geography misclassification. |
| integrity/source verification | GATEWAY_SIGNED / CLIENT_UNVERIFIED | Clarifies spoof resistance. |
| policy/context version | location-risk-v4 | Reconstruct decisions. |

### Sample JSON: connection observation signal

~~~json
{
  "signalId": "loc-sig-882",
  "subjectRef": "IAM:ID-LAN-2041",
  "sessionRef": "idp:session-88",
  "sourceType": "NETWORK_GEOIP_ENRICHMENT",
  "observedEntity": "NETWORK_EGRESS",
  "observedAt": "2026-12-01T09:00:00+07:00",
  "sourceVersion": "geo-dataset-2026-11",
  "location": {
    "countryCode": "SG",
    "granularity": "COUNTRY",
    "confidenceClass": "MEDIUM"
  },
  "network": {
    "asnClass": "ENTERPRISE_EGRESS",
    "corporateVpnVerified": true
  },
  "integrity": "TRUSTED_GATEWAY_OBSERVATION",
  "riskInterpretation": "COUNTRY_IS_EGRESS_NOT_PERSON_LOCATION"
}
~~~

This is an **illustrative schema**, not a SCIM/OIDC standard. Full IPs or raw coordinates need not be logged in every event; separately protected references may be stored if truly needed for investigations.

### Confidence is not exact probability

A vendor returning "confidence 95" does not guarantee **95% probability the person is at that address**. Understand statistical definitions, sample scope, and calibration. Do not add/subtract scores from multiple vendors as independent quantities if they share the same underlying GeoIP source.

### Freshness and TTL

~~~text
Location observed: 09:00
Signal freshness: 10 minutes
Request at 09:06 -> signal still within freshness window
Request at 09:15 -> signal stale for policy requiring fresh context

Stale does NOT imply attacker is definitely remote.
It means the available evidence cannot establish current context.
~~~

For long-lived sessions, location at **initial login** does not represent location at every later moment. Define **when to re-evaluate** and semantics when context becomes stale.

## 6. Network zones and known/trusted locations

Organizations often define **named locations** or **trusted network zones** in IdP/conditional access using CIDRs, egress addresses, ASNs, and regions. These concepts do not mean "this place is safe in every respect."

| Concept | Illustrative definition | What it proves/does not prove |
|---|---|---|
| **Known location** | IP/region User previously accessed legitimately. | Historical pattern; does not prove new session is legitimate User. |
| **Named location** | CIDR/ASN/country group declared by admins. | Identification rule set; not inherently trustworthy. |
| **Trusted corporate egress** | Enterprise gateway with verified identity, routing, and ownership. | Associated with company infrastructure; does not guarantee uncompromised endpoints. |
| **Allowed countries** | Business-policy country allowlist. | Access condition, not proof of strict legal compliance. |
| **Restricted network zone** | Tor exit/datacenter or egress blocked for admins. | Connection path characteristic; requires exception evaluation. |
| **On-prem facility** | Physical site network segment with physical controls. | Proves traffic via segment; could still be VPN or compromised host. |
| **Cloud region constraint** | Workloads only in approved regions. | Deployment metadata; does not prove all data processing paths. |

### Named locations lifecycle

A trusted CIDR retired by the business and reassigned to another party can make **strangers look trusted** if lists go un-updated. Required:

1. Resource/network owner for each CIDR/zone.
2. Authoritative source for ownership/ASN/IP ranges.
3. Creation, review, expiry, or refresh dates.
4. Change approval with SoD when zones relax MFA requirements.
5. Before/after audits, policy impact, and rollout verification.
6. Detection of stale CIDRs and ISP/cloud egress shifts.
7. Negative tests once egress no longer belongs to the organization.

**Trusted locations must never mean "skip all authentication and authorization"**. Privileged access especially still requires identity, role, device, and additional controls.

## 7. Location relative to action and resource risk

A login from a new location and a command deleting production backups are two different things. Location signals should scale with the **risk tier of the resource/action**:

| Request | Signal | Illustrative decision |
|---|---|---|
| Read low-sensitivity internal doc | GeoIP differs from last time, trusted device + valid MFA | May Permit with monitoring or step-up per policy. |
| View payroll/PII | Unknown device + unusual location | Require step-up and managed device, or Deny by risk. |
| Large Finance export | Anonymous proxy + fresh login + not stepped-up | May Deny action and trigger investigation. |
| Production admin role | Unfamiliar network + no PAM/JIT activation | Deny privileged action even if location isn't blocked. |
| Service-to-service internal API | Valid workload identity, yet egress appears outside expected VPC | Check workload trust, egress policy, and possible compromise. |
| DR/break-glass restoration | Corporate VPN down, recovery path from new egress | Evaluate dedicated emergency policy with custody/incident/TTL; never auto-open all rights. |

### "Unfamiliar location" does not erase permissions

An ACTIVE employee with valid `FinanceReader` role may need extra verification while traveling. **Location risk decisions** do not alter durable entitlements; they may block or re-verify a session. Conversely, a Leaver User must not be Permitted simply for sitting on a trusted office CIDR.

### Contextual least privilege

When location confidence is low, organizations can choose **restricted modes** over all-or-nothing decisions: read-only low-sensitivity data, no exports, no production admin. Ensure Resource Servers actually enforce **action/resource scope**, not just hiding UI buttons.

## 8. Risk-based access model: from signal to decision

~~~mermaid
flowchart TD
    A["User / workload request"] --> B["Authentication + identity resolution"]
    B --> C["Collect trusted context"]
    C --> L["Location sources<br/>IP/GeoIP, gateway, device"]
    C --> D["Device posture + trust"]
    C --> U["Lifecycle, role, session, resource"]
    L --> P["Signal provenance, confidence<br/>freshness and proxy classification"]
    D --> E["Risk evaluator / policy engine"]
    U --> E
    P --> E
    E --> F{"Current policy decision"}
    F -->|Low risk and authorized| G["Permit within entitlement"]
    F -->|Elevated but recoverable| H["Step-up / device revalidation"]
    F -->|High/mandatory deny| I["Deny or restrict action"]
    F -->|Unknown or control failure| J["Fail-safe / predefined fallback"]
    G --> K["PEP enforcement + audit"]
    H --> K
    I --> K
    J --> K
~~~

### Four principles

1. **Authenticate first:** location is not identity; a trusted principal is required.
2. **Authorize independently:** role, tenant, action, resource, and JML are never replaced by country matches.
3. **Fresh context:** know provenance/confidence/freshness; never treat stale cached GeoIP as current truth.
4. **Enforce at the right place:** IdP login decisions help, yet APIs must guard sensitive actions while old sessions/tokens persist.

### Control points

- **Policy Administration Point (PAP):** manages rules, versions, owners/approvals.
- **Policy Information Point (PIP):** supplies location, identity, device, HR, and resource signals from authoritative sources.
- **Policy Decision Point (PDP):** evaluates policies, risk, and obligations.
- **Policy Enforcement Point (PEP):** gateway, IdP, or Resource Server enforcing Allow/Deny/step-up.

These policy point names are architectural modeling concepts and do not mean every product deploys four separate services.

## 9. "Unfamiliar location" and historical familiarity

A location may be considered **unfamiliar** when it diverges from a principal's previous login patterns. This differs from an admin-governed **restricted location** and from a **genuinely dangerous** location.

### When building baselines

- Learn only from **verified trustworthy sign-ins**; do not treat every successful login as clean.
- Separate profiles across **human identity, device, client, tenant, and corporate egress**.
- Distinguish **familiar VPN egress addresses** from **physical locations**.
- Avoid overfitting to a single IP since mobile devices change IPs often.
- Include warm-up phases for new hires, office relocations, or ISP swaps.
- Exclude confirmed-compromised sessions so they do not reinforce baselines.
- Support resetting/rebuilding baselines upon account recovery, rehire, or device reassignment.
- Do not build location profiles more granular than security requires.

### Baseline learning can be "poisoned"

If an attacker steals credentials and logs in several times, a self-learning baseline treating the attacker's location as "familiar" can suppress future alerts. Require **clean sources, strong authentication, bounded windows, and controlled acceptance rules**; never treat all events as ground truth.

### Example of a legitimate new location

~~~text
Identity: Lan, ACTIVE
Previous trusted network: Vietnam corporate egress
Current login: Japan hotel Wi-Fi
Reason: approved business travel
Device: managed laptop with current posture
MFA: phishing-resistant step-up completed
Requested action: report.read

Potential decision:
    allow within existing entitlement,
    log unfamiliar location + verification;
    do not create broad exception for report.export automatically.
~~~

**Business travel information** can be a supporting signal if obtained from an authorized, properly verified source; it does not by itself prove the person logging in is Lan.

### Risks of using location history

New hires, frequent travelers, remote on-call staff, employees relocating, or users of privacy tools may trigger elevated alerts. Measure **false-positive rates per scenario**, provide recovery flows, and never draw personal conclusions from location anomalies.

## 10. Impossible travel: detecting anomalous location shifts

**Impossible travel** is typically an alert rule triggered when **two authentication events** for the same identity have estimated locations separated too far in too short a time for plausible human physical travel. It is a **heuristic**, not automatic proof of account compromise.

### Illustrative formula

Given two sufficiently reliable locations:

\[
v_{\mathrm{estimated}} = \frac{d(\mathrm{loc}_1,\mathrm{loc}_2)}{\Delta t}
\]

Where \(d\) is estimated distance (often great-circle) and \(\Delta t\) is elapsed time between observations. If either or both locations are GeoIP **network egress**, the result is not the user's true physical velocity.

### Example

~~~text
Login 1: 09:00, IP GeoIP = Country A
Login 2: 09:12, IP GeoIP = Country B
Estimated distance: 4,000 km

Naive estimate:
    4,000 km / 0.2 hour = 20,000 km/h

Do NOT conclude:
    Human traveled at 20,000 km/h

Investigate:
    corporate VPN egress changed?
    mobile carrier routing?
    remote desktop?
    overlapping sessions?
    token replay or credential theft?
~~~

### Sources of false positives

| Cause | How it distorts results |
|---|---|
| Corporate VPN egress shift | Session from same device, public IPs in two countries. |
| Outdated/wrong GeoIP database | Same IP mapped to different regions over time. |
| Mobile carrier routing | Device in one place while network exits far away. |
| Browser/remote desktop | App observes remote machine's location, not the human's. |
| Multi-device login | User operates two devices in two places (e.g., machine left at home) or shared session; verify. |
| Clock skew/delayed events | Drifted timestamps or late logs skew velocity calculations. |
| Proxy/hosting provider | IP location reflects intermediary endpoint. |
| Product-permitted account sharing | Shared service account or kiosk where per-human heuristics don't fit. |

### Heuristic gains value when combined with signals

An impossible-travel candidate warrants closer investigation when accompanied by:

- **New device, weak authentication method, or MFA fatigue**.
- **Token replay/reuse** or concurrent sessions on unrelated devices.
- User has no **trusted corporate VPN** explaining the egress switch.
- Sensitive actions like admin grants, data exports, or recovery factor edits.
- Evidence from an **independent source** of account compromise.

Never enforce a made-up fixed speed threshold like "anything over X km/h is a hacker" without calibrating against enterprise data and source types.

## 11. Geofencing and country-based access restrictions

**Geofencing** applies rules based on whether a signal falls inside or outside a **defined geographic zone**. In IAM, geofences typically use IP country/geolocation or GPS/OS location; the two differ sharply in assurance level.

### Policy examples

| Resource | Constraint | Notes |
|---|---|---|
| Internal finance dashboard | Login from defined network zones; outside zone requires MFA. | Zone is network identity, not physical address. |
| Customer PII export | Requires entitlement, managed device, and geo/risk policy compliance. | Country allowlist alone is insufficient. |
| Production console | Admin JIT/PAM only on approved networks/workflows. | Protect direct sessions outside IdP. |
| Regional data workflow | Workload runs/routes solely in approved cloud regions. | Verify data location, storage/replication; client IP isn't enough. |
| Support portal for travelers | Unfamiliar location → step-up or temporary policy exception. | Provide recovery; do not permanently auto-block for traveling. |

### Two logical errors

~~~text
Wrong:
    if GeoIP.country == "VN":
        PERMIT all finance data

Wrong:
    if GeoIP.country != "VN":
        DENY all access without considering network egress,
        signal accuracy, business policy or available recovery.
~~~

Better: evaluate country/zone **alongside permissions, authentication, device, action, subject, and source reliability**. If a **hard geographic/legal restriction** applies, specify enforcement sources and verification mechanisms adequate for that obligation, never assuming GeoIP proves data storage/transfer rules.

### Boundaries and margin of error

Coordinates near borders, neighboring cities, or ISP nodes can mislocate. If a policy says "within 100 m radius," require **accuracy radius, timestamp, and verification method**; raw coordinate comparisons cannot ensure strict boundaries when error exceeds distance to the edge.

### Data residency is not GeoIP restriction

Rules requiring data in Region A concern where data is **stored, processed, accessed, and transmitted**. Blocking logins from Country B's GeoIP **does not guarantee** data is processed solely in Region A. Cloud/storage architecture controls, replication, and legal compliance are required.

## 12. Risk scoring: combining signals without double-counting

Location is usually **one feature** in adaptive access decisions. It can contribute to a rule- or model-based risk score, but source provenance must be explainable and free of unwarranted inferences.

### Example features

| Feature | Sensible contribution | Watch out for |
|---|---|---|
| Unfamiliar GeoIP | Raises need for verification. | GeoIP masked by VPN/remote egress. |
| Trusted corporate gateway | May reduce network suspicion. | Does not replace identity/device proof. |
| Tor/anonymizer classification | May raise risk for sensitive apps. | False positives; legitimate privacy usage. |
| Device posture fail | Can sharply elevate risk. | Not a location signal; avoid conflating causes. |
| New device + new location | May prioritize step-up/incident detection. | Correlated features when User swaps machines/travels. |
| High-risk action | Requires higher assurance threshold. | Should not be lowered solely due to office IP. |
| Token replay/compromise alert | May force deny/containment. | May require handling independent of score. |

### Pseudo-score to illustrate thinking

~~~text
baseRisk = 0
if locationConfidence == LOW: add uncertainty marker
if unfamiliarNetworkEgress: add 15 points
if unverifiedAnonymizingProxy: add 20 points
if deviceNotTrusted: add 35 points
if sensitiveAction: require higher assurance threshold

if confirmedCompromisedSession:
    mandatory DENY/containment regardless of score

finalDecision =
    policy(identity, entitlement, lifecycle, resource,
           risk, assurance, signalQuality)
~~~

Numbers here are **purely illustrative**, not recommended production thresholds. Real scoring requires **calibration, backtesting, monitoring false positives/false negatives, change control, and risk acceptance**. Never count the same root cause twice—such as scoring "datacenter IP" and "VPN IP" separately when both derive from one provider tag.

### Thresholds must pair with actions

| Evaluation outcome | Illustrative response |
|---|---|
| **Low risk, sufficient rights** | Permit within current scope, with standard auditing. |
| **Medium risk** | Require MFA step-up, device revalidation, or monitoring. |
| **High risk** | Deny sensitive action, revoke/close session per policy, open investigation case. |
| **Signal unknown** | Apply fail-safe/step-up by risk tier; do not default to trusted country. |
| **Mandatory veto** | Deny regardless of location/score: Leaver, revoked credential, tenant mismatch... |

**Risk scores must never override hard denies.** Departed employees cannot sign in because of "office IP," and services cannot cross tenants just because of "trusted network."

## 13. Missing signals: unknown, denied permission, and unavailable providers

In many situations location cannot be collected:

- User declines GPS/location API permission; cannot treat that as proof they are in a banned zone.
- Browser/headless client lacks device location support.
- GeoIP provider fails or has no reliable mapping for a new IP.
- User routes via relay/proxy hiding physical position.
- MDM/EDR is offline, leaving posture/location stale.
- IdP or PIP errors prevent policy evaluation from receiving required features.
- Workload servers have no GPS; client location simply does not apply to this principal type.

### Three-state rule

~~~text
locationSignalState =
    KNOWN_WITH_QUALITY
    | UNKNOWN_OR_UNAVAILABLE
    | NOT_APPLICABLE_FOR_PRINCIPAL

NEVER:
    UNKNOWN == TRUSTED_OFFICE
    UNKNOWN == CONFIRMED_HIGH_RISK_COUNTRY
~~~

If an application Permits only via a **verified office gateway**, unknown fails that check. If an app uses **geo anomaly to trigger step-up**, unknown can trigger step-up rather than labeling the user compromised.

### Fail-safe by resource tier

| Scenario | Example response |
|---|---|
| Login to low-sensitivity app, GeoIP provider timeout | May allow if identity/device/MFA are strong; log unknown per risk acceptance. |
| Sensitive export API requiring verified location | Do not Permit without sufficient evidence; offer remediation/step-up if possible. |
| Resource enforcing mandatory geo restriction | Deny or use pre-designed valid fallback; never fail-open. |
| Emergency recovery when primary network fails | Use dedicated emergency path with authority/custody/incident audit. |
| Workload in private network lacking public IP | Use trusted VPC/cluster attestation/trust context instead of GeoIP. |

**Never turn a missing location signal into a successful verification event.** Risk-based access must clearly surface **which conditions passed, which could not be checked, and enforcement boundaries**.

## 14. Step-up MFA and Continuous/Adaptive Access

A common response to unusual locations is **step-up authentication**: requiring stronger proof before sensitive actions.

### Steps to apply

1. Classify which assurance a resource/action requires.
2. Check how the existing session authenticated and its `authTime`.
3. Collect location signal and signal quality at request time.
4. If risk exceeds threshold, issue a **step-up challenge** bound to the exact session, client, tenant, action, or scope.
5. Verify the challenge actually reaches required assurance (preferring phishing-resistant methods where policy fits).
6. Grant access only for the **approved duration and scope**, without elevating all of the User's sessions.
7. Re-evaluate when risk/role/location/device shifts markedly or the session expires per policy.

### MFA does not equal Permit

~~~text
Location anomaly -> user successfully completes MFA

Still check:
    lifecycleStatus ACTIVE?
    current entitlement for requested action?
    resource and tenant scope?
    SoD and device requirements?
    session/credential not revoked?
    mandatory geo/legal restrictions?
~~~

MFA verifies the user at an assurance level; it grants no roles. A User lacking `ProductionAdmin` still cannot run `production.deploy` after passing MFA.

### Continuous access does not mean calling GPS on every request

Re-evaluate according to risk and enforceable points: on sensitive API requests, new token issuance, session renewal, or upon receiving location/device change events. Continuous GPS polling carries **cost, battery, privacy, and reliability** trade-offs; not every system can or should do it.

### Beware stale tokens and sessions

When location risk rises post-login, self-contained access tokens or issued app sessions may stay valid until expiry if the API lacks **revocation/introspection/current-policy enforcement**. An IdP flagging high risk at the next login does not automatically cut active access.

## 15. IdP, SSO, OAuth/OIDC, and SAML with Location signals

### IdP conditional access

An IdP can evaluate **country/ASN/named network, device compliance, authentication assurance, user/group, and risk** at login or token issuance. Know precisely which re-evaluation points the vendor supports.

### OIDC/OAuth

- OIDC authenticates Users and binds sessions/clients, yet **location claims are not a mandatory standard** inside ID tokens.
- OAuth access tokens carry **audience, scope, expiry**; Resource Servers must enforce resource-level authorization.
- If IdP policy runs only at login, APIs may still accept tokens after the user switches networks.
- A location claim inside a token can be **stale** because it was snapshotted at issuance; do not treat it as runtime location without an update mechanism.
- Revoking a refresh token blocks getting new tokens, yet may not block unexpired access tokens.
- Capabilities like token introspection, session revocation, or event-driven policy updates shrink residual access windows depending on deployment.

### SAML

A SAML SP may create a **local session** after IdP authentication; login-time location is not automatically re-evaluated on every action. If sensitive resources require current-location checks, the SP or API needs **dedicated policy enforcement** or appropriate re-authentication. Single Logout does not guarantee all local sessions end in every case.

### SCIM

SCIM synchronizes User/Group/account lifecycles; it **is not a protocol for transmitting runtime location or revoking all sessions by default**. Moving departments or Leaver events trigger Group/role revocations; location signals provide context at login/API points and must not be "frozen" into static Groups like "currently in Country X" lacking TTL/version and consent/trust.

### Role breakdown table

| Layer | Responsibility for location | Limitations |
|---|---|---|
| **IdP** | Login risk/conditional access/step-up. | Does not always check actions inside already-logged-in RPs. |
| **SSO/RP** | Creates app sessions, applies session-based policies. | May rely on cached attributes/tokens. |
| **Authorization Server** | Issues/revokes tokens and grants per policy. | Cannot force Resource Servers to re-evaluate current location. |
| **Resource Server/PEP** | Enforces action/resource scope and fresh context when needed. | Needs trusted location source, policy, and latency budget. |
| **SCIM/IGA** | Desired entitlements and JML provisioning. | Does not natively support runtime geolocation. |
| **SIEM/IR** | Correlates risk anomalies and investigates. | Detection is not automatically a preventive control. |

## 16. RBAC/ABAC/PBAC: placing location in its proper role

**RBAC** defines which roles a person or service holds. **ABAC** adds attributes of subject, resource, action, environment, and session. **PBAC** governs/executes those rules under versioned, owned policies.

### Pseudo-policy example

~~~text
PERMIT report.export WHEN
    subject.lifecycleStatus == ACTIVE
    AND subject.hasCurrentEntitlement("FinanceExporter")
    AND subject.tenantId == resource.tenantId
    AND resource.classification == "CONFIDENTIAL"
    AND session.authenticationAssurance >= requiredAssurance
    AND device.trustStatus == TRUSTED
    AND locationEvidence.isAcceptableFor(policy.requiredQuality)
    AND locationPolicy.allowsCurrentContext(
        locationEvidence.networkZone,
        locationEvidence.estimatedRegion,
        resource,
        action
    )
    AND noMandatoryVeto

ELSE:
    DENY_OR_STEP_UP_ACCORDING_TO_POLICY
~~~

This is **pseudo-policy**, not syntax for a specific system. If a location source is untrusted/inapplicable, never pass "trusted country" from a self-asserted client header. Reading and interpreting location must be **standardized by source**.

### DSoD and location

A Dynamic Segregation of Duties policy may forbid two conflicting operations within the same transaction/session regardless of location. A User holding both `VendorEditor` and `PaymentReleaser` does not become safe just by sitting in the office. Location adds a layer of control, yet **never resolves toxic combinations**.

### Resource owners and policy impact

Editing a country allowlist or relaxing assurance in a named location can open access for a huge set of users; that is an **access-affecting policy change** requiring review, approval, and audit, even though no individual Group/role changed.

## 17. Identity lifecycle: Joiners and location context

### Joiners lack a location baseline

New hires typically **have no location history**. Marking "unknown location = high-risk attacker" can lock out new Users on day one. Onboarding policies should:

1. Verify identity proofing, HR `startAt`, and correct person-to-account mapping.
2. Assign expected **work location** from HR/contracts as a business attribute, not proof of current physical location.
3. Enroll devices and MFA per policy rather than trusting office IPs alone.
4. Route first logins or new devices through **step-up/verified enrollment flows** as needed.
5. Open business access only from `startAt` with effective roles/entitlements.
6. Capture initial trusted observations to seed baselines without turning every first-login location into "trusted forever."
7. Audit signal quality, policy version, and challenge outcomes.

### Pre-provisioning does not grant early access

~~~text
HR startAt: 2026-12-01 09:00
Account pre-created: 2026-11-28
Device enrolled: 2026-11-29
Connection: known office network

Before startAt:
    allow limited onboarding flow if policy permits
    deny production finance.export

After startAt:
    require correct role, device assurance, location risk checks
~~~

Office IP never replaces lifecycle guards. If a Joiner is canceled while an IdP task retries, a "trusted" location must not resurrect revoked rights.

## 18. Mover: changing work location and business permissions

A **Mover** may switch departments, countries, offices, managers/tenants, or roles. Not every Mover changes physical location; separate **HR workLocation change** from **live location signals**.

### Office relocation scenario

Lan moves from Finance in Vietnam to Support in Singapore:

| Attribute | Before Mover | Desired after Mover | What to store |
|---|---|---|---|
| HR workLocation | Vietnam | Singapore | HR sourceVersion/effectiveAt. |
| Department | Finance | Support | Revoke old Finance permissions. |
| IdP Group | FinanceExporters | SupportReaders | SCIM/IdP readback, effective rights. |
| Named location policy | Familiar VN office | SG office may become valid | Policy version and new expected network egress. |
| Login anomaly baseline | Familiar VN access | Needs warm-up/re-evaluation | Do not treat all SG logins as compromise. |
| Finance RP session | JWT holds old Finance role | Must not allow `finance.export` | Session/token revocation or runtime authorization. |
| Device trust | Enrolled laptop | Kept or swapped per ownership | Device posture and new tenant policy. |

### Pitfalls to avoid

1. **Do not update account allowlists** before verifying authority, new role, and tenant.
2. Do not treat `workLocation` changing to Singapore as proof the User is physically in Singapore.
3. Do not keep `FinanceExporter` just because Lan still logs in from the old Finance network.
4. Do not let old location baselines permanently veto legitimate business travel.
5. Verify **session and resource policies** pick up new entitlements/Leaver-like removals on time.
6. Track old location exceptions: they must expire/be revoked if no longer needed.

### Location exceptions do not auto-inherit across Movers

An exception allowing "Lan to sign into Finance from a client network for 14 days" is scoped to Finance work. When Lan moves to Support, retaining that exception as a **side privilege** opens out-of-policy paths. Model exceptions with **owner, entitlement, target resource, time bound, reason, approver, and JML sourceVersion** for grounded revocation.

### SoD risks while two environments retain permissions

During a Mover, old and new roles may overlap. Location cannot resolve permission conflicts: whether logging in from the old or new office, **capability combinations** still need resource/action SoD enforcement. If access rules bind to countries, inspect **direct grants, nested roles, JWT claims, and policy exceptions**.

## 19. Leaver and suspension: never let trusted locations reopen access

**Leaver** vetoes access per effective timestamp and organizational policy. A corporate network must never alter that conclusion.

### Processing flow

~~~mermaid
flowchart TD
    A["HR Leaver / suspension event"] --> B["Resolve IAM identity<br/>sourceVersion + effectiveAt"]
    B --> C["Invalidate eligibility and access grants"]
    C --> D["Block new IdP sessions / token issuance"]
    C --> E["Revoke SCIM Group / app roles<br/>PAM eligibility and sessions"]
    D --> F["Re-evaluate risk and resource authorization"]
    E --> F
    F --> G{"Old session/token can still act?"}
    G -->|Yes/unknown| H["Residual access / containment<br/>owner + verification"]
    G -->|No within scope| I["Verified closure + audit"]
~~~

### Leaver before a location exception job completes

~~~text
v21  Temporary country exception requested
v22  Security approves bounded exception for project X
v23  HR Leaver effective
v24  Old exception activation job retries

Correct:
    job must revalidate lifecycle and authority
    no new exception/session/grant may be created after v23
~~~

Beyond removing the User from Groups, revoke **location-based policy exceptions, trusted device access, IdP/SSO sessions, refresh tokens, app-local credentials, and PAM activations** within offboarding scope.

### Suspension

Sometimes HR/IAM uses `SUSPENDED` for temporary holds. Policies may keep the account for investigation while restricting access. Location signals **cannot flip SUSPENDED to ACTIVE** just because the User is at headquarters; state changes must come from an authoritative source.

### Rehire

When personnel are rehired, do not automatically inherit unreviewed **country exceptions, trusted device lists, historical session refresh grants, or risk baselines** from previous employment. Re-link to the stable person identity post-proofing, then grant access/exceptions under current roles with auditing.

## 20. Contractors, partners, and cross-border access

Contractors and vendors typically connect from external networks. If named locations list only corporate office networks, **blocking all contractors by default** breaks approved workflows. Conversely, exempting partners from all geofencing invites abuse.

### Factors to evaluate

- Contractor identity has an **internal sponsor, contract status, and endAt**.
- Partner IdP/federation has strong issuer/trust and clear account-linking rules.
- Approved tenant/resource scope is explicit; never grant cross-tenant by default.
- Partner devices meet agreed and feasible posture or assurance.
- Traffic via **partner egress/VPN** is recorded as network context, not assumed physical location.
- Location exceptions have owner/expiry/action scope and revoke upon contract end.
- Auditing captures source signals, decisions, step-ups, and target enforcement.

### Vendor support example

~~~text
Contractor identity: PARTNER-ID-88
Sponsor: IAM:ID-RESOURCE-OWNER
Contract endAt: 2026-12-31
Target: tenant-b/payment-monitor
Allowed actions: diagnostics.read
Connection: partner verified VPN egress
GeoIP: Country X
Authentication: federated + MFA

Result:
    location context alone neither grants production admin
    nor proves contractor is physically in Country X.
~~~

If a rule carries legally binding **data-processing country** obligations, involve legal expertise and matching data controls rather than relying on partner GeoIP alone.

## 21. PAM/JIT and Emergency access: location does not replace authority

**Privileged access** typically demands strong MFA, device trust, PAM/PIM/JIT activation, resource authorization, and auditing. Location signals can raise/lower risk, yet must never create implicit privilege exceptions.

### Comparing two requests

| Request | Location signal | Non-negotiable conditions |
|---|---|---|
| Admin logs into prod from trusted VPN | Known corporate egress | Named human identity, PAM/JIT role, MFA, resource scope, SoD. |
| Admin logs in from hotel during travel | Unfamiliar network | Step-up and approval per risk policy, managed device, JIT. |
| Admin logs in from unverified anonymizer | Elevated network risk | May Deny/require alternate trusted path; never grant broad access. |
| Break-glass due to primary IdP/VPN outage | Egress outside normal allowlist | Emergency trigger/necessity, custody, scope/TTL, independent authority/audit. |
| Leaver Admin User | Any location | Lifecycle hard deny; revoke sessions and credentials. |

### Break-glass may need paths independent of trusted egress

If the corporate VPN itself fails, a policy saying "admin only from corporate VPN" can make **IAM recovery impossible**. Organizations need **pre-prepared emergency access paths** with identity verification, credential custody, incident binding, least privilege, and post-event review. Never handle an outage by marking all countries/networks TRUSTED.

### Already-open PAM sessions

A privileged session may persist after location changes (e.g., admin drops off VPN onto another network). Policies must specify **where re-evaluation runs**, whether direct/SSH/cloud API sessions can be cut, and how network signal changes apply. **Closing the PAM broker** does not automatically kill direct sessions bypassing the broker.

## 22. Machine identities and service-to-service location context

For **service accounts, workloads, IoT, CI/CD agents, and API clients**, "location" typically means **deployment region, network zone, VPC/subnet, cluster/namespace, gateway, and attested host**, rather than a person's whereabouts.

### Differences from Human logins

| Criterion | Human session | Workload/service |
|---|---|---|
| Identity | PersonId, IdP subject, account. | Workload/service principal/instance ID. |
| Authentication | MFA, SSO, passkey, session. | mTLS, workload federation, signed JWT, short-lived credentials. |
| Location | IP/GeoIP, device coordinates, network zone. | Cloud region, VPC, cluster, workload-origin trust. |
| Ownership | HR/manager/resource owner. | Service owner, platform owner, application registry. |
| Risk response | Step-up/reauth, device check, restrict action. | Revoke trust/token, isolate workload, require attested environment. |
| Lifecycle | JML and contractor status. | Provision/rotate/redeploy/decommission, owner handoff. |

### Host/cloud egress may not match workload origin

Kubernetes workloads inside a private cluster may call APIs via a **shared NAT gateway**; the public IP identifies the gateway, not individual pods. A container moves across nodes/regions while keeping its workload identity; policies must rest on **issuer/subject/audience, cluster identity, trusted attestation, and resource scope**, not IP addresses alone.

### Sample workload rule

~~~text
PERMIT backup.restore WHEN
    workload.identity == "backup-restorer"
    AND workload.trustIssuer in approvedIssuers
    AND workload.namespace == "backup-prod"
    AND workload.clusterAttestation == VALID
    AND workload.region in approvedRecoveryRegions
    AND token.audience == "backup-control-api"
    AND resource.projectId == "prod-payments"
    AND emergencyOrChangeAuthorizationSatisfied
~~~

The snippet above is pseudo-policy. If a workload is allowed only in a specific VPC/region, **enforce trust and network boundaries** at cloud IAM/API/gateways, rather than inferring from client-supplied region labels.

### Compromised host event

If a node authorized to issue workload tokens is compromised, GeoIP logging "correct region" does not make its tokens safe. Evaluate **keys/tokens/trust, workload issuers, permissions, active sessions, and re-issuance exposure**, isolate the host, and rebuild on a trusted environment.

### Owner leaving the organization

A service owner leaving does not automatically mean production workloads should be deleted. **Transfer ownership, revoke human access, rotate known shared secrets, and review deployment regions and network exceptions**; retain audit records.

## 23. Location and lost-control devices

A lost laptop may keep generating logins from old or new locations. Location anomalies aid investigations, yet **a LOST/COMPROMISED device is an independent and far graver signal** for resources requiring trusted devices.

### Example

~~~text
User identity: Lan ACTIVE
Device A: managed laptop, incident LOST, trust REVOKED
Device B: managed phone, trust TRUSTED

Session A:
    public IP GeoIP = familiar office country
    device trust REVOKED
    -> DENY protected actions per policy

Session B:
    public IP GeoIP = new country
    device trust TRUSTED
    valid MFA, approved travel
    -> evaluate risk/step-up within User entitlement
~~~

Never use "familiar IP" to waive a **device compromise** signal; nor assume all of Lan's devices are untrusted merely because one session shows an unusual location.

### Remote wipe and session revocation

A pending remote wipe on an offline laptop cannot stop tokens already copied off it. Execute **IdP session revocation, API checks, refresh token handling, device certificate/key revocation, and app-local session cleanup** within scope. Keep timestamps of location signals, revocations, and remaining usable access separate during investigations.

### MDM-provided device location

Organizations do not automatically have the right to collect user coordinates via MDM; capabilities depend on device, enrollment, policy, and privacy rules. Where used, require clear purpose, accuracy handling, suitable retention, and source checks against mocked client locations.

## 24. Protecting location data and privacy

Location data can reveal routines, travel paths, home addresses, relationships, and personal activities. Govern location signals as **notably sensitive data**, never collecting them merely because an API supports it.

### Principles

1. **Purpose limitation:** process strictly for defined, specific access/risk protection goals.
2. **Data minimization:** if decisions only require **country**, do not collect GPS/exact addresses by default.
3. **Transparency:** disclose signal types used and retention periods in appropriate policies.
4. **Lawful basis/permissions:** meet legal requirements and consent/notice where applicable; OS app location permissions are separate from legal basis.
5. **Least-privilege access:** never let every admin/analyst view full location histories.
6. **Retention schedules:** bound storage of raw signals and derived risk events, applying legal holds where valid.
7. **Data quality and correction:** maintain processes to fix false attributions and handle erroneous data.
8. **Security:** encryption, access audits, no GPS/PII in public logs or uncontrolled third-party telemetry.
9. **Bias/false positive review:** do not turn travel/regional characteristics into unfounded personal or causal inferences.
10. **Cross-border processing review:** assess sending IPs/locations to vendors if applicable requirements exist.

### Data levels matched to purpose

| Purpose | Minimal data potentially sufficient | Avoid |
|---|---|---|
| Country restriction at login | Country estimate, source, confidence, time. | Storing exact GPS for every User continuously. |
| Trusted VPN egress | Gateway ID/network zone, source attestation. | Inferring home addresses from IPs. |
| Impossible travel detection | Region/country observations, timestamps, signal quality. | Exposing detailed personal travel timelines to every manager. |
| Confirmed stolen device incident | DeviceRef and incident-scoped telemetry per authority. | Reusing location history for unrelated purposes. |
| Workload region enforcement | Trusted region/VPC/issuer claims. | Collecting location data of human service owners. |

### Retention has no single universal number

Retention depends on **resource type, security purpose, legal obligations, contracts, and risk assessments**. Never fabricate that every organization must keep GPS for a year or delete at logout. Derived **decision evidence** (location class, confidence, policy/version, eventId) may be retained longer than raw coordinates if appropriate to obligations, while still assessing personal data and linkability.

### Path when Users decline GPS

Users may deny location API permissions. Apps can still rely on IP/network signals per valid rules; if an action strictly mandates verified device location and cannot establish it, Deny or offer **an approved alternative verification method** rather than forcing unnecessary coordinate sharing.

## 25. Threat model: location spoofing, policy bypass, and poisoning

### Adversaries and attack paths

| Threat | Description | Defense |
|---|---|---|
| **Client-supplied location spoofing** | Attacker alters GPS/headers or mocks device location. | Never trust self-assertions; check source/attestation/permissions and context. |
| **IP egress laundering** | Access via VPN/proxy into an allowed country. | Never treat GeoIP as identity proof; enforce device/MFA/role guards. |
| **Trusted CIDR takeover** | IP previously owned by company now controlled externally. | Ownership reviews, CIDR lifecycle, certificate/gateway binding. |
| **Risk baseline poisoning** | Attacker logs in repeatedly to make new spots "familiar." | Learn only from trusted events, review confirmed compromises, model controls. |
| **Header injection** | Request spoofs `X-Forwarded-For` to pick a safe GeoIP. | Trusted proxy chains, overwrite headers at ingress. |
| **GeoIP provider compromise/failure** | Provider returns wrong regions or stale data. | Multi-source reasonableness, provenance, fail-safe, monitoring. |
| **Location exception abuse** | User self-approves broad country/VPN exceptions. | SoD, approval, scope, expiry, auditing. |
| **Session/token replay** | Stolen token used from same or different location. | Token binding, short TTL, revocation/introspection, runtime policy. |
| **Admin policy tampering** | Attacker edits allowlists, thresholds, or disables logging. | Version control, privileged approval, tamper-evident audits. |
| **Workload location spoofing** | Client sends allowed region/cluster ID itself. | Trust issuers/attestation and server-side resource configs. |

### X-Forwarded-For requires a trusted proxy chain

If an app trusts client-sent `X-Forwarded-For` values without a trusted reverse proxy stripping/rebuilding them, attackers can insert an IP from an "allowed country." Configure ingress to identify **trusted hops, drop or normalize client-supplied forwarding headers**, and distinguish the true client IP from intermediary egress.

### An allowed IP does not prove a clean user

An attacker can compromise a machine **inside the office network**, abuse credentials over the corporate VPN, or drive a remote browser sitting in an allowed country. Geofencing is **an additive control**, never replacing phishing-resistant authentication, PAM, least privilege, or monitoring.

## 26. Explainability: why did the system prompt step-up or Deny?

A risk-based decision needs **explainable reasons without exposing secret rules**. When a User is blocked over location, distinguish **new network**, **policy restriction**, **untrusted device**, **revoked session**, or **missing data**.

### Sample reason codes

| Illustrative code | Meaning | Suggested handling |
|---|---|---|
| LOCATION_UNFAMILIAR | Network/region new vs baseline. | Step-up/confirm trusted device. |
| LOCATION_SIGNAL_LOW_CONFIDENCE | Insufficient location certainty. | Revalidate or rely on other signals. |
| RESTRICTED_NETWORK_ZONE | Connected via zone restricted for action. | Use approved access path or review exception. |
| TRUSTED_GATEWAY_NOT_VERIFIED | Did not prove transit via mandatory gateway. | Connect via approved corporate method. |
| HIGH_RISK_GEO_VELOCITY | Two location observations look implausible. | Investigate VPN/device/session; step-up per policy. |
| DEVICE_TRUST_FAILED | Device blocked or fails posture. | Remediate/enroll device; not just switching IPs. |
| LIFECYCLE_INELIGIBLE | HR/IAM not ACTIVE or already Leaver. | Never resolve with country exceptions. |
| ACCESS_DENIED_BY_RESOURCE_POLICY | Role/tenant/SoD forbids action. | Normal access request/owner review. |

### Audit explanations should include

- Decision outcome (Permit, StepUp, Deny, Restrict, Unknown) and action/resource.
- Signal sources, observation times, and **used** confidence/freshness.
- Policy ID/version and reason codes.
- Actor/subject/session/device references within namespace.
- Which PEP enforced the control/step-up.
- Omit raw passwords, tokens, or overly granular/unnecessary GPS.

Users can receive friendly messages like "Please re-verify due to sign-in from a new network" rather than threshold details or detection logic that help attackers evade checks. Auditors can inspect fuller events per permissions and investigative purpose.

## 27. Location signal data flow: ingest, normalize, and evaluate

A risk-based access system must process location from **multiple sources with distinct semantics**, avoiding mixing observations, enrichments, inferences, and policy decisions.

### Reference flow

~~~mermaid
sequenceDiagram
    actor U as User or Workload
    participant GW as Trusted Ingress / Gateway
    participant LOC as Location Enrichment
    participant PIP as Identity / Device / Resource PIP
    participant PDP as Risk / Policy Decision
    participant PEP as IdP or Resource API PEP
    participant AU as Protected Audit
    U->>GW: Authentication/access request
    GW->>GW: Establish trusted source network context
    GW->>LOC: IP/network reference + observedAt
    LOC-->>GW: GeoIP/ASN/proxy class + provenance
    GW->>PIP: Request identity, device, JML and resource facts
    PIP-->>PDP: Verified attributes and freshness
    GW->>PDP: Network/location evidence
    PDP->>PDP: Evaluate mandatory guards + contextual risk
    PDP-->>PEP: Allow / StepUp / Restrict / Deny + obligations
    PEP->>PEP: Enforce on requested action
    PEP-->>AU: Decision + evidence references + actual outcome
    PEP-->>U: Response or challenge
~~~

### Contracts to define

| Contract | Conditions |
|---|---|
| **Ingress provenance** | Trust only gateway-verified IP/proxy identity; normalize forwarding headers. |
| **GeoIP lookup** | Record dataset version, fallback behavior, confidence/granularity. |
| **Device location** | Permission/trust, observedAt, and accuracy; never unconditionally trust client coordinates. |
| **Identity context** | Link to stable IAM identity, account, tenant, lifecycle source. |
| **Resource context** | ResourceId/action/classification/tenant server-verified. |
| **PDP response** | Includes outcome, policy version, reasons, obligations, and expiry. |
| **PEP enforcement** | Not just displaying a challenge; genuinely blocks actions before conditions pass. |
| **Audit** | Decisions and enforcement carry correlationId; omit secrets/excessive raw locations. |

### Login-time snapshots do not replace current location

A risk evaluation at 09:00 may be valid at login, yet the User switches networks at 10:00. If an interface keeps allowing sensitive downloads until 17:00 without rechecking, runtime location policies go unenforced. **Define contracts**: re-evaluate upon network changes, session refreshes, token issuance, sensitive actions, or signal expiration.

### Caches help but require guards

Caching GeoIP and risk decisions cuts latency; however, enforce **risk-tier TTLs, incident/JML invalidation, policy versions, and device signals**. Never cache a location-based Permit longer than the required verification age or ignore a credential revocation event.

## 28. Pseudocode: evaluating access requests using Location signals

This pseudocode guides **trusted data flow** design and using location as a signal; it is neither a standard policy language nor an out-of-the-box API.

### 28.1. Collecting signals

~~~text
collectLocationEvidence(request, trustedIngress):
    source = trustedIngress.resolveNetworkOrigin(request)

    if not source.verified:
        return LocationEvidence(
            state = UNKNOWN,
            reason = "UNTRUSTED_NETWORK_CONTEXT"
        )

    network = classifyNetworkOrigin(
        source.ipRef,
        source.gatewayIdentity,
        source.trustedProxyChain
    )

    geo = geoipProvider.lookup(source.ipRef)
    if geo.unavailable or geo.qualityBelowPolicyMinimum:
        geoResult = UNKNOWN_WITH_SOURCE_METADATA
    else:
        geoResult = canonicalizeGranularityAndCountry(geo)

    deviceLocation = optionalDeviceLocationEvidence(
        request.deviceRef,
        requireVerifiedSource = true,
        doNotTreatClientHeaderAsProof = true
    )

    return LocationEvidence(
        observedEntity = "NETWORK_EGRESS",
        geoEstimate = geoResult,
        networkZone = network.zone,
        proxyClassification = network.proxyClass,
        trustedGateway = network.verifiedCorporateGateway,
        deviceLocation = deviceLocation,
        observedAt = source.observedAt,
        providerVersion = geo.providerVersion,
        confidence = assessQualityWithoutInventingPrecision(geo, network),
        integrity = source.integrity
    )
~~~

**Never return** `location=trusted office` when the GeoIP provider fails. Even an IP inside a named CIDR requires checking that CIDR ownership remains valid and the request actually arrived via a trusted observation point.

### 28.2. Authorization and risk

~~~text
authorizeAccess(request, authnContext):
    subject = resolveTrustedPrincipal(authnContext)
    resource = resolveTrustedResource(request.resourceRef)

    if subject unresolved or resource unresolved:
        return DENY_UNVERIFIED_PRINCIPAL_OR_RESOURCE

    lifecycle = loadCurrentLifecycleOrWorkloadOwnerPolicy(subject)
    entitlement = loadCurrentEntitlements(subject, resource)
    policy = loadVersionedRiskAccessPolicy(resource, request.action)

    if not lifecycle.eligible:
        return DENY_LIFECYCLE_GUARD
    if not entitlement.permits(request.action, resource):
        return DENY_NO_ENTITLEMENT
    if resource.tenantNotAllowed(subject):
        return DENY_TENANT_SCOPE
    if policy.mandatorySoDOrCredentialVeto(authnContext, subject):
        return DENY_MANDATORY_GUARD

    loc = collectLocationEvidence(request, trustedIngress)
    device = loadVerifiedCurrentDeviceContext(request)
    session = loadCurrentSessionAndAssurance(authnContext)

    if policy.requiresVerifiedNetworkZone and
       not loc.networkZone.isVerifiedAndAllowed:
        return DENY_OR_APPROVED_ALTERNATE_PATH

    risk = evaluateContextualRisk(
        loc.quality,
        loc.unfamiliarity,
        loc.networkClassification,
        device.posture,
        session.assurance,
        request.action,
        resource.sensitivity
    )

    if risk.mandatoryDeny:
        return DENY_AND_CONTAIN_WHEN_REQUIRED
    if risk.requiresAdditionalAssurance:
        return STEP_UP_WITH_BOUND_SESSION_ACTION_AND_TTL
    if risk.onlyPermitsReducedScope:
        return RESTRICT_TO_AUTHORIZED_LOW_RISK_ACTIONS

    return PERMIT_WITH_LIMITED_SCOPE_AND_AUDIT
~~~

**Permit creates no new roles**; it only permits already-entitled actions passing mandatory conditions. Service/workload cases use different context sources than Human Users while still requiring identity, trust, scope, and resource policies.

### 28.3. Step-up and re-evaluation

~~~text
resumeAfterStepUp(challengeResult, originalDecision):
    if challengeResult.invalid or challengeResult.expired:
        return DENY

    if not challengeResult.boundTo(
        subjectId = originalDecision.subjectId,
        sessionId = originalDecision.sessionId,
        resourceId = originalDecision.resourceId,
        action = originalDecision.action
    ):
        return DENY_CONTEXT_MISMATCH

    latest = revalidateCriticalCurrentGuards(
        lifecycle,
        entitlement,
        resource,
        session,
        device,
        locationPolicy
    )
    if not latest.allMandatoryGuardsSatisfied:
        return DENY

    if challengeResult.assuranceBelowRequirement:
        return STEP_UP_STILL_REQUIRED

    return PERMIT_ONLY_ORIGINAL_APPROVED_SCOPE
~~~

Completing MFA does not allow **reusing a challenge indefinitely** for a different action/tenant. If policy requires fresh location post-step-up, pull fresh context instead of trusting an old snapshot.

### 28.4. Location shifting mid-session

~~~text
onTrustedNetworkContextChanged(sessionRef, newContext):
    session = loadCurrentSession(sessionRef)
    if session.revoked or session.expired:
        return NO_REACTIVATION

    newRisk = evaluateCurrentPolicy(newContext, session)

    if newRisk.requiresRevocation:
        revokeOrRestrictSessionWithTargetVerification(sessionRef)
    else if newRisk.requiresStepUp:
        requireFreshChallengeBeforeSensitiveActions(sessionRef)
    else:
        keepExistingAuthorizedScope(sessionRef)

    auditDecisionWithSourceQualityAndPolicyVersion()
~~~

Not every IdP/RP provides continuous network-change events. Where unsupported, **limit session/token lifetimes and re-evaluate on sensitive actions** by risk level, while documenting any residual window.

## 29. Impossible travel detection: quality-aware pseudocode

An algorithm must not compute speed across arbitrary login events without verifying sources and network intermediaries.

~~~text
detectSuspiciousGeoVelocity(identityId, currentEvent):
    if currentEvent.principalType != HUMAN:
        return NOT_APPLICABLE

    if not currentEvent.authnWasTrusted:
        return INSUFFICIENT_TRUST

    if currentEvent.locationIsNetworkEgressWithLowQuality:
        return SIGNAL_LOW_CONFIDENCE

    previous = findPreviousTrustedComparableEvent(
        identityId,
        excludeConfirmedCompromiseBaseline = true,
        requireSameSemanticLocationType = true
    )
    if previous unavailable:
        return INSUFFICIENT_HISTORY

    if previous.timestampQualityPoor or currentEvent.clockQualityPoor:
        return UNRELIABLE_TIME

    if bothEventsShareTrustedCorporateVpnOrVDIExplanation:
        return EXPLAINABLE_EGRESS_CHANGE

    distanceRange = estimateDistanceWithLocationUncertainty(
        previous.location, currentEvent.location
    )
    elapsed = currentEvent.observedAt - previous.observedAt

    if elapsed <= 0 or distanceRange.unreliable:
        return INDETERMINATE

    if velocityRiskAboveCalibratedPolicyThreshold(
        distanceRange,
        elapsed,
        currentEvent.networkContext
    ):
        return RISK_SIGNAL_TO_CORRELATE_NOT_AUTOMATIC_COMPROMISE

    return NO_GEO_VELOCITY_ANOMALY_DETECTED
~~~

### Key improvements

- Compare **comparable location types**: do not treat device GPS from event 1 and cloud egress GeoIP from event 2 as two physical positions.
- With **uncertainty radii**, estimate bounded distance ranges and interpret cautiously.
- Use only events with trustworthy **timestamps and identity mappings**.
- Filter or down-weight VPN/VDI/mobile routing cases.
- Prevent "previously compromised locations" from silently becoming familiar baselines.
- Outputs should trigger **additional verification/investigation** per policy, never automatic guilt.

### Concurrent sessions case

Two MFA-authenticated sessions for the same User appearing in two countries do not prove superhuman travel. One may be a **copied token**, one via VPN, or a User running a remote workstation. Inspect **device/session bindings, token reuse, login methods, risk events, and API actions** instead of dividing distance by time alone.

## 30. Auditing and events for location-based access

Location signals can be sensitive data; audits should record **evidence sufficient for security decisions**, avoiding collecting coordinates for all users by default.

### Illustrative event schema

~~~json
{
  "eventType": "IAM_RISK_BASED_ACCESS_DECISION",
  "eventId": "evt-risk-20261201-008",
  "correlationId": "access-attempt-771",
  "subjectRef": "IAM:ID-LAN-2041",
  "clientRef": "finance-portal",
  "sessionRef": "sess-88",
  "deviceRef": "uem:tenant-b:dev-882",
  "resourceRef": "finance:tenant-b:reports-prod",
  "action": "report.export",
  "observedAt": "2026-12-01T09:00:00+07:00",
  "locationEvidence": {
    "observedEntity": "NETWORK_EGRESS",
    "source": "TRUSTED_INGRESS_GEOIP",
    "granularity": "COUNTRY",
    "countryCode": "SG",
    "confidence": "MEDIUM",
    "corporateVpnVerified": true,
    "fresh": true
  },
  "identityLifecycleVersion": 72,
  "policyVersion": "finance-risk-location-v4",
  "assuranceBefore": "MFA_SESSION_STANDARD",
  "decision": "STEP_UP_REQUIRED",
  "reasonCodes": ["UNFAMILIAR_NETWORK_CONTEXT", "SENSITIVE_ACTION"],
  "enforcementPoint": "finance-api-gateway",
  "enforcementResult": "CHALLENGE_ISSUED"
}
~~~

This is a **sample schema**, not an OAuth/OIDC/SCIM standard. Country values illustrate egress, **not confirming user location**. Never record raw tokens, session cookies, passwords, MFA secrets, or unnecessary GPS coordinates.

### Audit components to distinguish

| Component | Question |
|---|---|
| **Signal observation** | Which source observed IP/region/zone, when, at what confidence? |
| **Risk evaluation** | Which features were used, under which policy/model version? |
| **Decision** | Permit/StepUp/Restrict/Deny/Indeterminate and why? |
| **Enforcement** | Did IdP, gateway, or API actually execute the requirement? |
| **User challenge** | Did step-up complete with matching assurance and session binding? |
| **Subsequent action** | Did the API Permit or Deny sensitive actions within scope? |
| **Lifecycle/policy change** | When did User Mover/Leaver or named location edits occur? |

### A decision is not an enforced action

If the PDP returns Deny while the Resource Server returns data because authorization ran after the query, audits must report **enforcement failure**. If the IdP mandates MFA while the app accepts direct unchecked API tokens, login location policies do not protect that API path.

### Handling late-arriving events

~~~text
09:00 location signal observed
09:01 policy decision Permit issued
09:02 device marked COMPROMISED
09:03 old Permit audit event ingested late

Correct:
    record historical decision at its original time
    do not let event arrival reauthorize compromised device
~~~

Use **eventId, sourceVersion, occurredAt, receivedAt, policy version, and revocation epoch**; never treat ingestion order as proof of current decisions.

## 31. Monitoring signal quality and policy effectiveness

| Metric | What it measures | Potential misinterpretations |
|---|---|---|
| **Location signal coverage** | Share of requests with policy-grade signals. | Missing signal does not mean "zero risk." |
| **GeoIP confidence distribution** | Confidence/granularity spread across networks/regions. | Vendor confidence is not absolute probability. |
| **GeoIP dataset freshness** | Age/version of IP mapping data. | Fresh updates do not fix proxy/CGNAT errors. |
| **Trusted egress ownership freshness** | Time since last CIDR/ASN review. | Old CIDRs can change owners. |
| **VPN/proxy false-positive rate** | Location alerts caused by legitimate egress. | Investigate with evidence; never label all VPNs bad. |
| **Impossible-travel alert precision** | Share of investigated alerts showing real compromise. | Do not confuse inconclusive with definite false positive. |
| **Step-up challenge success** | Legitimate Users completing challenges on new networks. | High success does not prove attacks were stopped. |
| **Location-related helpdesk tickets** | Friction/lockouts caused by policy. | Categorize first-day/travel/accessibility cases. |
| **Restricted action denial coverage** | Share of sensitive actions PEP-enforced. | IdP Deny does not prove API Deny. |
| **Policy drift across IdP/RP/API** | Entities running mismatched policy versions. | Same country does not ensure same outcome. |
| **Decision-to-enforcement lag** | Time from PDP decision to PEP handling. | Async events do not guarantee blocking old tokens. |
| **Session/token residual window** | Duration sessions remain usable post-escalation/revoke. | Measure resource scope, not just app status. |
| **Unknown signal handling** | Permit/StepUp/Deny when GeoIP/PIP unavailable. | Fail-open policy can bypass guards. |
| **Privacy access/export rate** | Who views/exports location events and why. | Risk telemetry is sensitive data. |
| **Unauthorized location-policy changes** | Unapproved CIDR/allowlist/threshold edits. | Can widen access without changing roles. |

### Do not optimize solely by block rate

A system raising Deny rates to 50% by blocking every VPN user is not necessarily safer: it disrupts legitimate staff while an attacker on office remote desktop still gets Permitted. Measure **decision accuracy, coverage, risk reduction, false positives, false negatives, residual access, and legitimate recoverability**.

### Model quality controls

If using ML/anomaly detection, maintain **ground-truth review, drift monitoring, incident feedback, rollback, calibration, bias assessment, and versioned decisions**. Never tweak scoring rules in production simply because a few alerts look unusual.

## 32. Test matrix for Location signals and risk-based access

Test suites should separate **signal sources, data quality, policy behavior, enforcement layers, session/token interactions, JML, machine identities, and privacy**. Use authorized test identities/networks and resources; never steal real tokens, impersonate real people, or run destructive tests in production.

| ID | Scenario | Expected outcome |
|---|---|---|
| LS-01 | ACTIVE Human, valid role, trusted device and trusted network. | Permit action within scope; audit context/policy. |
| LS-02 | ACTIVE Human lacking entitlement, IP inside office CIDR. | Deny for missing permission; never overridden by GeoIP. |
| LS-03 | Leaver Human logging in from trusted network. | Hard deny and handle sessions/credentials per policy. |
| LS-04 | Joiner pre-created account logging in before `startAt` at office. | Do not open business access before `effectiveAt`. |
| LS-05 | New Joiner lacking location history, yet proofed/MFA complete. | Valid warm-up/step-up policy; do not assume compromise. |
| LS-06 | Mover changes workLocation and team; old token carries Finance role. | No longer entitled to Finance; location does not keep old role. |
| LS-07 | Rehire returns while old location history exists. | Do not resurrect old sessions/exceptions/roles. |
| LS-08 | Contractor contract expired, yet partner IP is familiar. | Deny per contract/lifecycle, regardless of IP. |
| LS-09 | User traveling, new GeoIP and valid managed device. | Step-up/allow per policy; no permanent auto-block. |
| LS-10 | Corporate VPN egress in different country than physical location. | Tag `NETWORK_EGRESS` semantically; avoid false country attribution. |
| LS-11 | Mobile carrier shifts IP GeoIP between two cities in minutes. | Do not automatically conclude impossible physical travel. |
| LS-12 | VDI in cloud region different from where User sits. | Separate VDI egress from user location. |
| LS-13 | Client self-sends location header "office." | Rejected as trusted source for Allow. |
| LS-14 | Attacker alters `X-Forwarded-For`. | Ingress normalizes trusted proxy chain; no geofence bypass. |
| LS-15 | OS GPS permission denied while IP remains observed. | Mark signal unavailable/alternative; do not infer "compromised." |
| LS-16 | GeoIP provider timeout during low-risk login. | Apply valid fail-safe per risk tier; audit UNKNOWN. |
| LS-17 | GeoIP provider timeout during action mandating verified location. | Do not Permit if mandatory guard fails. |
| LS-18 | Borderline country GeoIP mislocated. | Accuracy/confidence and review handle false positive. |
| LS-19 | Company stops owning an IP/ASN egress. | Trusted location review/expiry blocks stale CIDR. |
| LS-20 | Managed network zone, yet device is COMPROMISED. | Deny per device hard guard despite trusted egress. |
| LS-21 | User passes MFA step-up yet lacks Admin role. | Still Deny privileged action. |
| LS-22 | Step-up challenge from session A replayed in session B. | Deny cross-session; bind challenges strictly. |
| LS-23 | Location signal past TTL at export action. | Revalidation/step-up/fail-safe per policy. |
| LS-24 | Browser session keeps token after switching VPNs. | Check runtime enforcement/token window; do not assume login policy re-runs. |
| LS-25 | Refresh token revoked while old JWT remains unexpired. | Log residual action window and Resource Server test. |
| LS-26 | Geofence country allowlist changes while session is open. | New policy version enforced at defined boundary. |
| LS-27 | Broad CIDR added to named location policy without approval. | Change control/SoD and audit alert. |
| LS-28 | Two alerts share one GeoIP provider dataset. | Never double-count as two independent proofs. |
| LS-29 | Identity logs in from two countries due to corporate VPN switch. | Heuristic explains network context; no auto-compromise. |
| LS-30 | Two events suffer clock skew. | Do not compute bogus geo-velocity; audit clock quality. |
| LS-31 | Impossible travel triggers alongside new device and credential reuse. | Correlate signals; step-up/deny/investigate per risk policy. |
| LS-32 | Attacker uses office VPN of compromised account. | Trusted location never waives authn/device/role guards. |
| LS-33 | App checks geolocation only at login; sensitive API skips check. | Log enforcement gap; do not claim continuous access. |
| LS-34 | API returns Deny yet action committed side effects. | FAIL; PEP must check prior to action. |
| LS-35 | Cloud workload exits shared NAT across multiple pods. | Never treat NAT IP as workload instance identity. |
| LS-36 | Client self-asserts workload region without attestation. | Deny or no-trust; require trusted source. |
| LS-37 | Workload token `aud` invalid despite trusted VPC IP. | Deny audience/permission, regardless of network. |
| LS-38 | Compromised CI agent inside allowed cloud region. | Revoke/contain workload trust; region does not override. |
| LS-39 | PAM role inactive while User sits in office trusted CIDR. | Deny admin action; JIT/PAM authority mandatory. |
| LS-40 | Emergency recovery needs path outside broken VPN. | Approved emergency path only with custody/TTL/audit, no permit-all. |
| LS-41 | User SUSPENDED with unexpired country exception. | Exception never bypasses lifecycle guard. |
| LS-42 | Device LOST, login from familiar GeoIP. | Deny per device trust; investigate session. |
| LS-43 | Request includes network GeoIP and spoofed client GPS. | Provenance/quality policy never raises confidence from fake data. |
| LS-44 | Reviewer corrects false-positive classification. | Audited correction without deleting original event. |
| LS-45 | GeoIP enrichment returns city only with low confidence. | Do not use city for strict geofencing lacking accuracy. |
| LS-46 | User IP maps to disallowed country due to corporate proxy. | Policy distinguishes network egress, exceptions, and restrictions if fitting. |
| LS-47 | Role definition widens rights without location changing. | Record access-affecting change and reauthorize APIs. |
| LS-48 | User operates multiple browser sessions from varied IPs. | Do not multiply location observations into new identities. |
| LS-49 | SIEM receives late event after session revocation. | Never resurrect session or treat old policy as current. |
| LS-50 | Stale PIP location cache still reports allowed post-policy update. | Version/freshness guard detects drift. |
| LS-51 | Staff location history exported without authorization. | Block export/access; handle as privacy incident. |
| LS-52 | Decision logs record raw GPS on every request when policy only needs country. | FAIL data minimization; narrow logging. |
| LS-53 | Location provider fails pagination on audit logs. | Missing coverage / UNKNOWN; never interpret as "zero anomalies." |
| LS-54 | Risk model calibration drifts as staff travel increases. | False-positive review, versioned backtest/rollout. |
| LS-55 | Hard geo restriction mandates exact source, yet evidence is VPN IP only. | Do not claim compliance based on egress GeoIP. |
| LS-56 | Malformed/missing country code in raw response. | Validation, unknown handling, safe failure on bad mapping. |
| LS-57 | Two-person approval for named location uses two accounts of one human. | SoD recognizes canonical human identity and blocks self-approval. |
| LS-58 | Exception expires while refresh token holds old claim. | Enforce expiry/resource scope; check residuals. |
| LS-59 | One device has differing IPv4 and IPv6 GeoIP mappings. | Do not flag physical travel solely for IP family switch. |
| LS-60 | Resource belongs to tenant B while account/exception is tenant A. | Deny tenant mismatch despite trusted network. |

### Given–When–Then

~~~gherkin
Feature: Location is a contextual signal, not a substitute for identity or access rights

  Scenario: A trusted network cannot authorize a leaver
    Given Lan's authoritative lifecycle state is TERMINATED
    And a login request arrives through the known corporate gateway
    When the risk-based policy evaluates the request
    Then access is denied because of the lifecycle hard guard
    And the trusted network does not override the denial

  Scenario: A corporate VPN should not be mistaken for the person's physical location
    Given Lan is traveling and uses a verified corporate VPN
    And the public egress IP is geolocated to another country
    When the location signal is normalized
    Then its observed entity is classified as NETWORK_EGRESS
    And the decision does not claim Lan is physically in the egress country

  Scenario: Unfamiliar location prompts verification for a sensitive action
    Given Lan has the required FinanceExporter entitlement
    And the location context is unfamiliar
    And the resource requires fresh strong authentication
    When Lan requests a sensitive export
    Then a session-bound step-up challenge is required by policy
    And the action is not performed before the required verification

  Scenario: Client-provided location cannot bypass a restricted network policy
    Given an application requires a verified corporate ingress
    And the request arrives from an unverified network
    When the client sends a fake office-location header
    Then the trusted ingress ignores the unverified claim
    And the request is denied or routed to approved alternative verification

  Scenario: Impossible travel remains a risk signal rather than a verdict
    Given two login events appear far apart in a short interval
    And one event is from a corporate VPN egress
    When geo-velocity is evaluated
    Then network provenance and timestamp quality are considered
    And the events are not automatically labeled confirmed account theft

  Scenario: A stale location decision cannot revive a revoked session
    Given a location-based Permit decision was issued before device compromise
    And the device trust and session were revoked afterwards
    When an old Permit event arrives late
    Then it is kept as historical evidence
    And current authorization does not become Permit

  Scenario: A workload region label is not a trusted access credential
    Given a workload calls a protected production API
    And the workload provides a region label without verified trust
    When the API evaluates location and workload identity conditions
    Then the unverified region label does not establish approved origin
    And authorization requires current issuer, audience and resource guards

  Scenario: Location logging does not retain unnecessary exact coordinates
    Given a policy decision only requires a country-level network estimate
    When the access decision is logged
    Then the audit event records source, quality, country and policy version
    And no unnecessary precise personal GPS coordinates are stored
~~~

### PASS criteria go beyond HTTP status

- **Deny response** fails if the API still executed side effects prior to policy checks.
- **Step-up issued** fails if the sensitive action finished before the User verified.
- **Policy changed** fails if another PEP still runs the old version without remediation.
- **Trusted country matched** is insufficient if the identity is Leaver, session revoked, or role missing.
- **Logged anomaly** does not mean risk was enforced at the Resource Server.
- Privacy tests must inspect **raw logs, distributed traces, vendor telemetry, and error responses**, not merely a single audit table.

## 33. Practice scenarios

### Scenario A — Employee in Vietnam, IP in Singapore

**Context:** Lan is working from Ho Chi Minh City, yet Finance Portal observes a Singapore IP due to corporate VPN egress.

**Question:** Can the system conclude Lan traveled to Singapore on business?

**Hint:** No. That is the **VPN's egress location**, not the human's location. Inspect network provenance and risk context; if the source is trustworthy, suppress false positives while keeping mandatory identity/device guards active.

### Scenario B — Two logins within 10 minutes across two countries

**Context:** SIEM detects an initial login in Vietnam followed 10 minutes later by a login in Japan.

**Question:** Should the account be closed immediately for impossible travel?

**Hint:** Not based on distance/time alone. Check GeoIP quality, VPN, remote browsers, timestamps, device bindings, token reuse, and sensitive actions; then step-up/contain per policy and evidence.

### Scenario C — Office network yet compromised device

**Context:** An attacker compromises a laptop connected to the internal network and calls a production API from an office IP.

**Question:** Does the trusted location allow Permit?

**Hint:** Not when the device/credential is flagged compromised per policy. Block by device/session, check tokens and entitlements; an office network does not guarantee a trustworthy actor.

### Scenario D — User denies GPS permission

**Context:** A payroll app only needs to know which network the User is on for risk purposes, yet the UI forces exact GPS permission to sign in.

**Question:** What needs review?

**Hint:** **Data minimization, purpose, permissions, and less intrusive alternatives**. Network/IdP signals can be used; if policy genuinely mandates device presence, explain the requirement and offer valid alternatives where appropriate.

### Scenario E — Country allowlist serves as full authorization

**Context:** API `finance.export` checks only whether GeoIP matches an allowed country, skipping role and tenant checks.

**Question:** What is the risk?

**Hint:** Any requester able to exit through an allowed egress bypasses the guard. Check **authenticated identity, entitlement, resource/tenant, device/session, and SoD** before Permitting.

### Scenario F — Mover changes branches, access un-updated

**Context:** Minh transfers from Finance VN to Support SG. The system updates known country, yet the old `FinanceExporter` role and API token can still export.

**Question:** Did the location update handle the Mover?

**Hint:** No. Roles/Groups/direct grants and tokens/sessions must be revoked/re-evaluated per JML, independent of location baselines.

### Scenario G — Named location CIDR reused by an external party

**Context:** The company stops leasing an old proxy yet leaves its CIDR inside trusted locations.

**Question:** What is the vulnerability?

**Hint:** Trust based on stale IP ownership. Require network owner reviews, CIDR lifecycles, approvals, versioning, revocation, and negative tests from unmanaged IPs.

### Scenario H — Location risk at IdP while app token remains valid

**Context:** IdP spots a session from an anonymizing proxy and Denies new logins, yet an old app-local JWT continues working at the API.

**Question:** Which enforcement point is missing?

**Hint:** Resource Server/runtime authorization or session/token revocation contracts. Measure residual access windows and use mechanisms supported by the target.

### Scenario I — Location PIP times out

**Context:** GeoIP service fails; sensitive export policy mandates a verified network zone.

**Question:** Should the cached country "office" from 2 days ago be reused?

**Hint:** Not if it exceeds freshness policy. Treat as Unknown and apply approved fail-safe/alternate verification; never auto-Permit.

### Scenario J — Service account running behind shared NAT

**Context:** Production and staging workloads share NAT egress. Security plans to tell production apart via public IP.

**Question:** Why is that insufficient?

**Hint:** NAT IP does not identify workloads. Use **workload issuer/subject, namespace, audience, attested cluster/VPC, resource scope**, and real network policies.

### Scenario K — Break-glass when VPN is down

**Context:** Corporate VPN suffers an outage during an incident needing IAM recovery. The runbook states admins may enter only via VPN.

**Question:** Should all Internet IPs temporarily be allowed into GlobalAdmin?

**Hint:** No. Provide an **independent emergency path** with custody, authority/incident binding, viable MFA/recovery authentication, scope/TTL, and auditing.

### Scenario L — Risk scoring double-counts VPN

**Context:** Vendors A and B share a GeoIP feed, both flagging "datacenter proxy"; policy treats the two outputs as independent signals and blocks.

**Question:** What is the methodological flaw?

**Hint:** Feature dependence/double counting. Check provenance, correlation, calibration, false-positive rates, and controlled scoring adjustments.

### Scenario M — Accurate GPS on a rooted/compromised device

**Context:** A mobile app reports GPS inside the office zone with 10 m accuracy, yet the device is untrusted and permits mock locations.

**Question:** Is that sufficient evidence to allow payroll export?

**Hint:** No. A signal's precision does not prove source integrity; enforce device trust and hard authorization guards.

### Scenario N — Data residency based solely on GeoIP

**Context:** An app claims customer data never leaves Region A because only Region A IPs can log in, while backups replicate to Region B.

**Question:** Is the claim accurate?

**Hint:** No. Data residency depends on **where data is stored, processed, replicated, and transmitted**, not just client login location.

### Scenario O — Contractor contract expires, partner IP still allowlisted

**Context:** Partner VPN is a named trusted zone; a contractor passed `endAt` yet retains an active app session.

**Question:** Which rule must win?

**Hint:** Contract/lifecycle authority and resource policy; named locations never waive hard denies. Inspect residual app sessions/tokens and contractor access reviews.

### Scenario P — Logging only risk score without sources

**Context:** Logs record "Risk=85, StepUp" without network egress or rules/versions; the next day the model updates.

**Question:** Can audits reconstruct the decision?

**Hint:** Hardly. Record **signal source/type, confidence/freshness, policy/model version, decision, and enforcement**, at an appropriate privacy level.

### Scenario Q — Location history repurposed outside scope

**Context:** Security logs employee GPS every minute to catch odd logins; business managers ask to view attendance schedules.

**Question:** Should that be provided by default?

**Hint:** Not implicitly. Purpose, viewing rights, minimization, notice, legal basis, and retention require separate review; security logs are not unlimited personal tracking sources.

### Scenario R — GeoIP vendor updates country for the same IP

**Context:** Two logins traverse the same public IP while the vendor remaps it from Country A to B; SIEM alerts impossible travel.

**Question:** Which checks were missing?

**Hint:** Check GeoIP dataset versions, source provenance, identity/session/device bindings, and quality. Never infer a human traveled merely because vendor mappings changed.

## 34. Common implementation mistakes

1. **Treating GeoIP as exact human physical location.** IPs usually reflect network egress via VPN, proxy, or carrier.
2. **Substituting country match for identity and entitlements.** Location grants a User no roles they do not hold.
3. **Letting trusted office CIDRs bypass all MFA.** Internal networks or VPNs can be compromised; risk tiers and MFA remain necessary.
4. **Confusing HR workLocation with live location.** Assigned office does not prove where a session sits.
5. **Computing impossible travel from two low-quality GeoIP hits.** May simply be egress changes or GeoIP mapping drift.
6. **Ignoring proxy/VPN/VDI checks.** Leads to false alerts and blocking legitimate traveling Users.
7. **Using IP addresses as permanent device IDs.** NAT, IPv6, and mobile handovers make IPs unstable.
8. **Trusting client-sent `X-Forwarded-For`.** Attackers can pick "allowed" IPs unless ingress normalizes headers.
9. **Trusting unverified app-sent country/GPS headers.** Source integrity is unverified.
10. **Treating UNKNOWN location as trusted office.** Missing evidence is not a Permit signal.
11. **Treating UNKNOWN as confirmed malicious.** Missing GPS does not prove a User is an attacker.
12. **Omitting source/confidence/freshness.** Audits cannot explain decisions.
13. **Treating vendor confidence as probability the person sits at that address.** Semantics often differ.
14. **Summing two identical GeoIP sources as independent proof.** Double counting skews scores.
15. **Letting models learn attacker locations into normal baselines.** Failing to filter verified logins/training data.
16. **Lacking policies for new Joiners.** Users without location history get locked out on day one.
17. **Forgetting to update location exceptions on Mover/Leaver.** Side privileges or bypass paths linger.
18. **Assuming external-network contractors are attackers.** Require contracts, sponsors, identity trust, and resource policies.
19. **Seeing MFA pass and auto-Permitting sensitive actions.** Must still check role, tenant, session, device, and SoD.
20. **Enforcing rules only at IdP login.** Resource Servers may accept older tokens/app sessions.
21. **Elevating a session across all clients after one step-up.** Requires session/action/scope bindings and TTLs.
22. **Failing to retire expired named CIDRs.** Reallocated IP ranges become mistakenly trusted.
23. **Skipping versioning/reviews on geofence changes.** One policy edit can widen access without a grant event.
24. **Using GeoIP to claim data residency compliance.** Does not prove where data is stored/processed.
25. **Applying human impossible-travel policies to workloads.** Service replicas/NAT have different semantics.
26. **Treating client-sent region labels as workload trust.** Need issuer/attestation/resource context.
27. **Lacking fallbacks when PIP/GeoIP fails.** Either unchecked fail-open or locking all production without runbooks.
28. **Storing raw GPS on every request unnecessarily.** Increases privacy/insider exposure risks.
29. **Failing to restrict reading and exporting location logs.** Unauthorized users may inspect location histories.
30. **Using Deny counts as the sole security metric.** High false positives break work without stopping attackers.
31. **Failing to measure residual token/session windows.** "Location Deny" at IdP does not prove APIs cut access.
32. **Confusing policy decisions with enforcement.** PDP reporting Deny while an API commits actions is a defect.
33. **Omitting clock quality and event versions.** Skewed timestamps or late ingestions distort speed and lineage.
34. **Granting perpetual location exceptions.** Exceptions become residual access paths after tasks end.
35. **Using travel anomalies to jump to personal conclusions.** Risk signals inform security decisions, not definitive proof of conduct or identity.

## 35. Self-check questions

**1. What is a location signal in IAM?**

Evidence/context about where a connection, device, User, or workload may originate—with source, confidence, and timestamp—used to support risk-based access.

**2. Does GeoIP tell a user's exact location?**

No. GeoIP infers from an observed IP, often representing VPN/proxy/NAT egress, and has margins of error.

**3. How does a network zone differ from GPS?**

Network zones describe relationships to network infrastructure; GPS describes device positions reported by sensors/OS. Both differ in trust, accuracy, and permissions.

**4. Can a Leaver User connecting from a trusted office IP be granted access?**

No. Lifecycle hard denies and current entitlements run before/independently of location.

**5. Why can a corporate VPN trigger false impossible-travel alerts?**

VPN egress may sit in a different country from the user; fast egress switches are not physical travel.

**6. Why is impossible travel only a heuristic?**

Inputs have inaccuracies, proxies, clock skew, and multi-device/session effects; correlation and further verification are needed.

**7. Is a known location always a trusted location?**

No. Known may simply reflect historical patterns, whereas trusted requires governance and managed definitions; neither guarantees a clean endpoint.

**8. Does an IP allowlist automatically replace MFA?**

Not by default. Network controls are an additional layer and do not prove User or device integrity.

**9. How should UNKNOWN location be evaluated?**

Per policy and risk tier: step-up, restrict, deny for mandatory guards, or approved alternative path; never assume trusted or confirmed compromised.

**10. Does accuracy radius differ from confidence?**

Accuracy radius expresses positional error bounds from a source; confidence expresses reliability/estimate certainty per source definition. Never conflate the two.

**11. Why can high-accuracy GPS still be untrustworthy?**

Devices/clients can be compromised or mock/spoof locations; sources need integrity and authorization.

**12. Why can a single network location history be poisoned?**

An attacker successfully logging in can train an unfamiliar spot as familiar if baselines learn indiscriminately from all events regardless of compromise.

**13. Can location signals grant a User new roles?**

No. They only support Permit/StepUp/Restrict/Deny conditions over validly granted entitlements.

**14. For Joiners, does lacking location history mean full blocking?**

Not necessarily. Verified enrollment, strong MFA, and warm-up policies work for new Users.

**15. For Movers, does updating `workLocation` automatically revoke `FinanceExporter`?**

No. Roles/Groups/direct grants, sessions/tokens, and policies must update per JML.

**16. For Leavers, does an unexpired location exception override HR status?**

No. Exceptions never override lifecycle hard denies.

**17. Why cannot client GeoIP prove data residency?**

Because data residency governs where data is stored/processed/transmitted, not merely where clients log in.

**18. Should workloads in cloud Region A be evaluated for human impossible travel?**

Not by default. Multi-instance/region workloads and NATs have distinct semantics; use trust, issuers, audiences, and deployment policies.

**19. How can a trusted CIDR turn into a risk?**

When IP ranges change owners, stale configurations treat non-corporate networks as trusted; owner reviews and updates are required.

**20. Why must APIs re-evaluate policies even after IdP login checks?**

Sessions/tokens may outlive network switches, Mover/Leaver transitions, or device compromises; action-protecting PEPs must align with current state per risk tier.

**21. Does MFA step-up replace role and tenant checks?**

No. MFA raises identity/session assurance without creating entitlements or waiving tenant/SoD rules.

**22. Why avoid logging exact GPS on every request?**

Most policies only need country/zone; granular GPS creates unnecessary privacy, security, and retention risks.

**23. When the GeoIP provider fails, what should sensitive apps do?**

Apply policy-defined fail-safes without faking trusted countries; Deny, step-up, or route to approved alternatives depending on requirements.

**24. Why do risk scores need calibration?**

Arbitrary weights/thresholds do not prove ability to separate attacks; ground truth, false-positive/negative review, and drift evaluation are needed.

**25. When is a location-based Deny genuinely verified?**

When the **PEP/resource** prevents the action within requested scope; a PDP decision log or UI warning alone is not enough.

**26. Should all VPNs be banned automatically?**

Not as a blanket rule. Corporate VPNs, privacy tools, and carrier egress differ; evaluate network type, trust, User, device, action, and risk.

**27. Why is session-bound step-up important?**

So a challenge completed for one session/tenant/action cannot unlock privileges across other sessions, reducing replay or unintended escalation.

**28. Do location policy changes require access change logs?**

Yes; if changing allowlists/thresholds or risk policies affects access, record actor/approval/version/scope and target rollout.

**29. Can location signals help when a device is lost?**

Yes, for anomaly investigations, yet they do not replace device trust revocation, token/session containment, or forensic evidence.

**30. How should legitimately blocked business travelers be handled?**

Provide **recovery/step-up and narrow, approved policy exceptions with TTL and auditing**, rather than opening global allowlists or dropping hard guards.

## 36. Location signal design and acceptance checklist

### 36.1. Sources and signal quality

| Item | Acceptance question |
|---|---|
| **Signal semantics** | Does the field denote network egress, device position, or declared work location? |
| **Trusted ingress** | Are proxy chains/`X-Forwarded-For` protected against client spoofing? |
| **GeoIP metadata** | Are dataset version, country granularity, confidence, and `observedAt` captured? |
| **Proxy/VPN awareness** | Are corporate egress, VDI, carrier, anonymizer, and Unknown separated? |
| **Accuracy and freshness** | How are TTL, uncertainty radius, and clock skew handled? |
| **Missing data** | Do Unknown/not-applicable yield explicit policy results rather than auto-Allow? |
| **Baseline quality** | Trained only on trusted events, accounting for confirmed compromises? |
| **Source change** | Do vendor feed/CIDR ownership shifts have reviews, rollbacks, and monitoring? |

### 36.2. Policy and enforcement

| Item | Acceptance question |
|---|---|
| **Subject/entitlement** | Are stable identity, JML, role, resource, tenant, and SoD checked independently? |
| **Risk tiers** | Do thresholds/actions fit data and privileged access? |
| **Decision types** | Are Permit, StepUp, Restrict, Deny, Unknown clearly defined? |
| **Step-up** | Do challenges enforce proper session/action bindings, assurance, and TTLs? |
| **PEP** | Do APIs enforce policies before side effects and across older tokens/sessions? |
| **SSO integration** | Are IdP/RP/API responsibilities and logout/revocation boundaries clear? |
| **Network zones** | Do trusted CIDRs have owners, reviews, expiries, and change approvals? |
| **Exceptions** | Bounded by resource/identity, independent approver, `endAt`, and JML revocation? |
| **Emergency access** | When VPN/IdP fails, is there a dedicated recovery path rather than fail-open? |
| **Workloads** | Are human GeoIPs separated from workload issuer/region/VPC/attestation? |

### 36.3. Auditing, privacy, and operations

| Item | Acceptance question |
|---|---|
| **Audit provenance** | Records signal source/quality, decision reasons, policy version, and enforcement? |
| **Secret hygiene** | Never logs tokens, cookies, passwords, or recovery secrets? |
| **Minimization** | Avoids collecting GPS/coordinates when network country/zone suffices? |
| **Retention and access** | Only authorized staff view/export location data, with audits and schedules? |
| **False positives** | Processes for travel/VPN/remote workers, calibration, and user recovery? |
| **Failure modes** | Tested PIP/GeoIP/IdP outages, stale caches, and region splits? |
| **Residual access** | Verified API denies after revocations/escalations within boundaries? |
| **Policy change QA** | Tests, rollbacks, versioning/approvals, and multi-PEP rollouts in place? |

### 36.4. End-to-end acceptance criteria

~~~text
Case: Lan has FinanceExporter and requests report.export from new network

ACCEPT if:
  1. Trusted ingress identifies network origin and provider/version.
  2. Location is labeled NETWORK_EGRESS, not physical-person location.
  3. GeoIP quality, VPN/proxy classification and freshness are recorded.
  4. IAM identity, lifecycle, tenant, resource and role are current.
  5. Risk engine evaluates policy version for sensitive export.
  6. Step-up is required when the approved policy needs it.
  7. Step-up is bound to the right session, resource and action.
  8. API does not export data until all mandatory conditions pass.
  9. A Leaver/device-compromise event overrides prior location Permit.
 10. Stale tokens and location decisions cannot resurrect access.
 11. Audit logs contain decision provenance without unnecessary exact GPS.
 12. False-positive travel path remains usable with verified recovery.
~~~

**Not every system needs GPS or an AI model.** Where requirements are satisfied by trusted gateways/network zones, IAM lifecycles, MFA, and explicit rule engines, that can be a better design than complex personal location tracking.

## 37. Conclusion: putting location in its proper IAM role

Location signals add value when they **clearly state what they measure**. IP countries, corporate network gateways, device GPS, and cloud regions carry distinct semantics. Systems must evaluate **source, accuracy, freshness, spoofability, and Unknown states** before feeding them into policies.

Strong risk-based access does not try to prove "the user is definitely standing at coordinates X" from one login; instead it asks **given current evidence, is this User/workload eligible to run this specific action at an acceptable risk level?** Answers must combine lifecycle/entitlement/tenant, authentication/device/session, resource sensitivity, and PEP enforcement.

For organizations operating Joiner–Mover–Leaver, location exceptions, named zones, risk baselines, policy versions, and sessions/tokens also have **lifecycles**. They need owners, bounds, reviews, revocation, and auditing—never becoming residual access simply because a network was once called "trusted."

## Key takeaways

- **Location signals provide context**, not identity, authorization, or definite physical position. **GeoIP reflects estimated network egress**, which can differ widely from a User's whereabouts due to VPNs, proxies, NAT, mobile carriers, or VDI.
- Distinguish **IP/GeoIP, trusted network zones, OS/GPS device location, HR workLocation, and workload deployment regions**. Each has its own provenance, confidence, accuracy, freshness, and anti-spoofing needs.
- **Impossible travel, unfamiliar location, and geofencing** help detect or constrain risk, yet are **bounded heuristics/controls** that never by themselves prove compromise or data residency compliance.
- Location policies must integrate **IAM identity, JML, RBAC/ABAC/PBAC, roles, tenants, MFA/step-up, device trust, sessions/tokens, and Resource Server permissions**; trusted countries/IPs must never waive hard denies.
- **Joiners** need onboarding independent of location history; **Movers** need updated permissions and exception reviews; **Leavers/expired contractors** must lose access even on trusted networks; **workloads** need issuer/attestation/region trust rather than human-style GeoIP.
- **Unknown/low-confidence locations** require risk-tier handling and fail-safes, never auto-trusted or confirmed malicious. During IdP/VPN outages, **emergency recovery** follows dedicated playbooks and authority, never permit-all.
- Governing **privacy, minimization, location-log access, retention, source integrity, policy versioning, and false-positive reviews** is part of security; never collect GPS finer than the purpose requires.
- **PDP decisions are insufficient**: verify **PEP enforcement, token/session residual access, auditing, and step-up effectiveness**. Together these help location signals reduce real-world risk across the entire IAM identity lifecycle.

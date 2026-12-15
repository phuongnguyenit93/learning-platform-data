# Access Location — Using Location as Context for Login Evaluation

An employee normally logs in from a company laptop in Hanoi, yet today the account appears from an IP address in another country. The system must decide whether this is a legitimate business trip, a VPN connection, unusually routed mobile traffic, or a sign that an attacker just obtained the password and token. Location can help detect risk, but location data is usually only an estimate and can be obscured or spoofed. Treating an IP address as conclusive proof of identity can cause the system to lock out legitimate users or miss attackers using proxies.

**Access location** is a group of contextual signals observed or inferred when a user or device accesses a service. Signals can come from an IP address, network/ASN, VPN/proxy, a device authorized to share location, or other geographic information. Systems use them to assess risk levels, select additional authentication requirements, and detect anomalies.

This lesson belongs to the **Authentication context** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. It connects location with credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners will learn to model trust boundaries, prevent location spoofing/obfuscation, replay, and login abuse, while balancing security, privacy, and accessibility.

## 1. Learning Outcomes

After this lesson, learners will be able to:

- Explain why access location is a contextual signal, not proof of identity or an independent authentication factor.
- Distinguish IP geolocation, GPS/device location, network/ASN, VPN/proxy, and self-declared location.
- Evaluate the accuracy, freshness, provenance, and trustworthiness of each location signal.
- Model risks such as impossible travel, logins from unfamiliar networks, residential proxies, VPNs, Tor, and distributed credential stuffing.
- Design risk-based authentication policies to allow, require step-up, restrict, or block based on combined evidence.
- Avoid false positives caused by corporate VPNs, mobile networks, NAT, roaming, geolocation database errors, and traveling users.
- Protect privacy through data minimization, limited retention, access controls, and transparent explanations.
- Link location decisions with sessions, tokens, MFA/passkeys, and response workflows without turning geographic data into access permissions.
- Write acceptance criteria for spoofing, proxies, geovelocity, missing data, inaccuracies, and session revocation.

## 2. What Does Access Location Mean in Authentication Context?

Authentication context is the set of information describing the conditions under which an authentication event occurred: time, device, network, location, authentication method, assurance level, session state, and risk signals. Location is one piece of that picture.

For example, a login event might contain:

| Context Group | Example Data | Meaning |
| --- | --- | --- |
| Time | UTC timestamp, clock skew | Detect off-hours activity or implausible event sequences |
| Network location | Public IP, estimated country/region | Estimate the network egress point |
| Carrier | ASN, ISP, network type | Distinguish enterprise networks, cloud hosting, mobile carriers |
| Private routing | Known VPN, proxy, Tor, or egress gateway | Explain why the IP does not reflect physical device location |
| Device | Device ID, browser/app, management state | Cross-check familiar versus new devices |
| Device location | GPS/OS location if permitted by user | Add a signal with different accuracy and privacy properties |
| Authentication | Password, passkey, MFA, certificate; authentication timestamp | Evaluate authentication evidence and freshness |
| Session/token | Session age, token binding, refresh history | Assess whether the request belongs to a valid active session |

Location can help answer: "Is this access unusual compared to history and policy?" It does not definitively answer: "Who is this person?" or "What data is this person allowed to access?"

### Location Is Not an Authentication Factor

An IP address in the office does not prove the sender is an employee; an attacker could use a compromised host on the internal network or the corporate VPN. A GPS coordinate near the office also does not prove the user is the account owner; GPS can be inaccurate, mocked, or supplied by another device. Location should be a **risk signal** combined with credentials, device context, and behavior.

## 3. Sources of Location Data

### 3.1. IP Geolocation

IP geolocation looks up a public IP address in a database to estimate country, region, city, or approximate coordinates. Data is usually derived from address allocations, ISP info, routing, surveys, and observational signals.

Advantages:

- Can be obtained from the request without requiring the user to grant GPS permissions.
- Well-suited for network analysis and detecting cloud/hosting IPs, ASNs, or unusual egress points.
- Applicable to web, APIs, and workloads when the client IP is accurately identified.

Limitations:

- Usually reflects the network egress point, not the user's physical location.
- Error margins can be large; city/coordinate data should not be treated as exact.
- VPNs, proxies, Tor, corporate egress, carrier-grade NAT, and mobile networks can place the IP far from the device.
- Databases can lag behind updates or misassign IP ranges.
- A single IP can be shared by many users.

Therefore, IP geolocation is appropriate for generating risk signals at the country/region level or categorizing networks; it should not be used to determine home addresses or precisely track individuals.

### 3.2. GPS and Device-Provided Location

Browsers or mobile apps can request location permission from the OS/browser. If the user consents, the device can supply coordinates, estimated accuracy, timestamp, and sensor source.

Limitations:

- Permission may be denied, revoked, or granted only temporarily.
- Coordinates may be estimated from GPS, Wi-Fi, cellular networks, or sensor fusion.
- Devices can spoof locations, be rooted/jailbroken, be remotely controlled, or send tampered data.
- Browsers do not guarantee all coordinates originate directly from GPS hardware.
- Collecting GPS can significantly impact user privacy and user experience.

Do not request precise location if IP/network context is sufficient for the decision. If GPS is genuinely required for a business workflow, explain the purpose, request permission properly, collect it only when needed, and retain it no longer than necessary.

### 3.3. Network Context: ASN, ISP, and Network Type

An ASN (Autonomous System Number) identifies the network/organization routing an IP range. Combining ASN, ISP, reverse DNS, network type, and threat intelligence helps identify:

- Enterprise networks or registered egress gateways.
- Mobile carriers or residential networks.
- Cloud hosting/data centers frequently used for automation.
- Known VPN/proxy/Tor exit nodes.
- IP ranges with a history of abuse or bot traffic.

These classifications do not imply malicious users. Many legitimate organizations run services in the cloud; individuals use VPNs for privacy; residential IPs can be abused by proxy botnets. Use network signals as one input in a risk model rather than using a single label to conclude fraud.

### 3.4. User-Declared Location

Profile addresses, user-selected countries, or form-entered locations are self-declared data. They are useful for account configuration or business workflows, but they do not verify current location. Do not conflate residential address, billing address, and access location into a single attribute.

## 4. Signal Reliability and Quality

Every location signal should be evaluated for source, accuracy, freshness, and spoofability. Do not store just a single `country=VN` field and treat it as absolute truth.

| Source | Typical Accuracy | Spoofing/Obfuscation Potential | Appropriate Usage |
| --- | --- | --- | --- |
| IP geolocation | Country/region can be useful; city/coordinates can have significant error | High via VPN/proxy/Tor, egress, and routing | Network signals, coarse-grained anomaly detection |
| ASN/ISP | Describes the network/provider, not the person | Can be masked by proxy/VPN or misclassified data | Network categorization and threat intelligence |
| GPS/device location | Can be more accurate under good conditions; depends on device and environment | Can be mocked/spoofed or injected | Use only when business logic requires it and proper consent exists |
| Wi-Fi/cell location | Estimated from nearby infrastructure | Can be inaccurate, changed, or missing | Supplementary signal, not independent proof |
| Profile address | Reflects previously declared/verified data | Can be outdated or unrelated to current location | Cross-check profile info, not as current location |
| Corporate network assertion | Can indicate traffic traversed a managed egress | Egress can be shared or misconfigured | Verify trusted network when combined with device/user auth |

### Attaching Metadata to Location Signals

A context record should retain at minimum:

- Source (`IP_GEO`, `DEVICE_GEO`, `NETWORK_INTEL`, `USER_DECLARED`).
- Necessary raw value or de-identified reference per policy.
- Normalized result (country/region, ASN, network type).
- Observation timestamp and data age.
- Accuracy/uncertainty if provided by the source.
- Confidence or quality label along with provider/database version.
- VPN/proxy/Tor/hosting flags and the source of those flags.

Do not assign high confidence automatically when the provider supplies no basis. "Unknown" is a valid state; do not turn missing data into "suspicious location" by default.

## 5. Evaluating Location Changes and Impossible Travel

One anomaly detection technique compares estimated locations across consecutive logins. If two appearances occur far apart within a very short interval, the system may raise an **impossible travel** or **geovelocity anomaly** signal.

Example:

- Event 1: IP estimated in Ho Chi Minh City at 08:00 UTC.
- Event 2: IP estimated in a region thousands of kilometers away at 08:15 UTC.
- If it is the same account, overlapping time, and no VPN/egress explains it, the sequence warrants further evaluation.

### 5.1. Geographic Velocity Calculations Are Estimates Only

You can compute the geographic distance between two estimated points and divide by elapsed time:

```text
estimated_velocity = estimated_distance / elapsed_time
```

Do not interpret the result as actual physical travel speed. Two IP points could be different VPN exit nodes, a database city might merely be the center of an IP block, timestamps could be skewed, or requests could traverse intermediary systems.

### 5.2. Avoid Automated Conclusions

Impossible travel is a signal, not definitive proof of account takeover. Before elevating risk, check:

- Is there a corporate VPN, secure web gateway, or multi-region proxy?
- Did the device switch networks from Wi-Fi to a mobile carrier?
- Does the IP belong to cloud/hosting or a vendor egress used by the organization?
- Are timestamps normalized to UTC from trusted clocks?
- Are there concurrent requests from apps/background sync?
- Are device, credential, MFA, and behavioral signals consistent?

If location changes unusually yet a phishing-resistant passkey, familiar device, and sender-constrained session are present, the risk profile differs greatly from a password login on a new device from a botnet IP.

## 6. VPNs, Proxies, Tor, and Intermediary Networks

### VPN

VPNs route traffic through a different egress point. IP geolocation usually reflects the VPN exit location rather than the device's location. Corporate VPNs can make thousands of employees appear from a handful of concentrated IPs; personal VPNs can make a user appear to be in another country.

### Proxies and Secure Gateways

Forward proxies, reverse proxies, and secure web gateways can change the IP seen by the application. The backend should trust headers like `X-Forwarded-For` or `Forwarded` only when the request arrives from a configured trusted proxy; never read headers sent directly by the client to determine the real IP.

### Tor and Anonymization Networks

Tor can be used for privacy, research, or abuse. An IP belonging to a Tor exit node is a signal about connection routing, not automatic proof of malicious intent. Policy may require step-up or restrict certain sensitive transactions, while evaluating the impact on legitimate users.

### Residential Proxies and Botnets

Attackers can use distributed residential IPs to bypass data-center blocking rules. Hence, a "residential IP" does not mean a real user, and a "hosting IP" does not automatically mean an attacker. Combine velocity, reputation, device integrity, credential risk, and API behavior.

## 7. Location-Based Risk-Based Authentication

A system can use location context to choose appropriate controls:

| Decision Level | Example Conditions | Suggested Action |
| --- | --- | --- |
| Low risk | Familiar device, history-consistent network, strong credential, no anomalies | Allow under current policy |
| Moderate risk | New country/region, unknown VPN, unfamiliar ASN, or new device without clear fraud signals | Step-up with passkey/MFA, verify session, or send alert |
| High risk | Impossible travel accompanied by credential stuffing, device anomaly, or token reuse | Pause sensitive transactions, require stronger authentication, or review |
| Very high risk | Clear compromise evidence, replayed token, device/credential reported lost | Block request, revoke sessions/tokens, and trigger incident response |

This is an illustrative framework, not a universal scoring table. Policies must consider resource value, authentication methods used, device, session state, history, and false-positive potential.

### 7.1. Step-Up Authentication

When location signals elevate risk, the system may require:

- Phishing-resistant passkey/WebAuthn or security key.
- Additional MFA per policy and assurance level.
- Re-authentication before sensitive operations.
- Managed device verification or certificate/workload identity checks.
- Delay or manual review when takeover indicators are present.

Do not simply ask for an OTP sent to the same email address that may be compromised. The step-up method must be independent and provide assurance commensurate with the threat model. If the user cannot complete it, provide controlled recovery rather than auto-downgrading.

### 7.2. Location Does Not Elevate AAL/ACR

Logging in from an office or a "familiar" country does not raise authentication assurance. Claims such as `acr`, `amr`, or `auth_time` (when present in the OIDC profile/contract) must reflect the authentication method and timestamp per the issuer. Never set `acr=high` simply because the IP resides on the corporate network.

Location can influence risk engine decisions, but it does not alter verified cryptographic evidence. A session authorized after step-up must explicitly record the authentication method, timestamp, and necessary context.

## 8. Modeling the Location Decision Flow

```mermaid
flowchart TD
    A[Login/API request] --> B[Collect network context]
    B --> C[IP, ASN, VPN/proxy, threat intel]
    A --> D[Device context]
    D --> E[Device ID, managed state, optional location]
    C --> F[Normalize + assess quality]
    E --> F
    F --> G[Risk engine]
    G --> H[Credential/MFA/session signals]
    H --> I{Decision}
    I -->|Low| J[Allow per policy]
    I -->|Medium| K[Step-up / challenge]
    I -->|High| L[Limit / hold / review]
    I -->|Confirmed compromise| M[Block + revoke + incident]
```

### Recommended Processing Flow

1. Determine client IP from the connection or a trusted proxy chain.
2. Gather ASN/network reputation and IP geolocation from approved providers.
3. Request device location only if justified by business logic and properly disclosed/consented per policy.
4. Attach timestamp, source, accuracy, confidence, and provider version.
5. Compare against session history and an appropriate baseline; do not extrapolate from a single login.
6. Combine with credentials, MFA/passkey, device posture, token/session state, and behavior.
7. Choose allow, step-up, hold/review, or block; log decision reasons in an auditable format.
8. Limit stored data, enforce retention, and support appeals/false-positive resolution.

## 9. Trust Boundaries and Implementation Mistakes

Different location sources carry different trust levels:

- Browser/device-supplied location data: client input, can be missing or spoofed.
- Socket IP: reflects the peer connecting to the edge/proxy, not necessarily the end device.
- Forwarded headers: trustworthy only when requests arrive from configured trusted proxies.
- Geolocation providers: database inferences carrying error margins and lag.
- Corporate network assertions: require verifying gateways and network configuration; never trust a self-asserted client header.

### Mistakes to Avoid

- Trusting the first `X-Forwarded-For` value without establishing a trusted proxy chain.
- Treating IP geolocation coordinates as exact GPS locations.
- Treating all VPN/Tor/proxy usage as fraud.
- Locking accounts solely because of a new country or user travel.
- Allowing logins solely because an IP is on an allowlist, bypassing credentials/MFA.
- Embedding current location into long-lived access tokens as an immutable claim when location can change in minutes.
- Storing precise coordinates and long-term location histories unnecessarily.
- Using an unversioned/unsourced geolocation database without tracking accuracy.
- Using location as the sole factor for step-up or account recovery.
- Ignoring shared IPs, NAT, carrier-grade NAT, and multi-region egress.

### Proxy Trust Boundaries

If the application sits behind a load balancer/CDN, configure a list of trusted proxies and extract the client IP strictly according to infrastructure rules. Edge proxies must strip or overwrite client-sent forwarded headers; the backend should accept metadata only from authenticated hops. If the backend permits direct access bypassing the proxy, attackers can spoof IP addresses via headers.

## 10. Privacy and Location Data Governance

Location can reveal workplaces, homes, daily routines, habits, and relationships. Even when used for login security, this data must be treated as sensitive according to context and applicable regulations.

### 10.1. Data Minimization

- Prefer country/region or network category when sufficient; avoid retaining precise coordinates.
- Do not request GPS if IP/network signals meet the objective.
- Do not collect continuous background location just to evaluate logins.
- Process location only at access events or risky operations where needed.
- Separate location data from marketing/analytics profiles and do not repurpose it beyond disclosed purposes.

### 10.2. Retention and Access

- Define retention periods based on fraud detection, investigation needs, and legal obligations.
- Delete or coarsen precision once no longer needed; consider keeping only decision metadata instead of raw coordinates.
- Encrypt data in transit and at rest, and restrict which personnel/roles can access it.
- Audit queries, exports, and sharing of location histories.
- Never place full IPs, coordinates, or sensitive location details into public logs.
- Clearly disclose purpose, sources, user rights, and data handling under applicable law.

### 10.3. Do Not Use Location to Discriminate

Users may connect over public networks, from rural areas, older devices, VPNs for personal safety, or countries with poor IP database accuracy. Risk models must be tested for false positives and unfair impacts. Provide review/appeal paths and alternative authentication methods for legitimate users.

## 11. Connecting Location to Sessions, Tokens, and Account Recovery

### Sessions

Location can be recorded as metadata on login/session events, but it should not serve as a session identifier. When location changes, the system evaluates risk and may request step-up; it must not create a separate account or alter subject mapping.

### Tokens

Access tokens typically carry audience, scope, and expiration. Avoid embedding current location into long-lived JWTs as a static attribute. If context binding is needed, store it server-side/in the session or use an appropriate token-binding mechanism; resource servers must still validate tokens and permissions.

### Account Recovery

A familiar location can serve as an auxiliary signal, but it is not sufficient proof to reset a password, disable MFA, or add a passkey. An attacker can use a VPN in the same region or compromise a device on a familiar network. Recovery requires independent proof, verification workflows, and auditing.

### Identity Linking

Never use location/IP to automatically merge two external identities or link accounts. Identity mapping requires verified issuer/subject pairs and formal account-linking flows; location only helps detect anomalous activity.

## 12. Real-World Scenario: Employee Logging In via Corporate VPN

An employee works remotely from Ho Chi Minh City. The company laptop always connects to a VPN, and all SaaS traffic exits through an egress gateway in Singapore. The login system observes a Singapore IP, whereas the user's profile and prior sessions recorded Vietnam.

### Proper Analysis

1. IP geolocation indicates a VPN exit point in Singapore; it does not prove the employee is physically in Singapore.
2. The ASN/IP range may match the registered corporate gateway.
3. A device certificate or managed device state can help confirm the workload/device.
4. A passkey/WebAuthn assertion proves the user controls the credential bound to the RP; location does not replace this proof.
5. If remaining signals align, the system can allow access per policy without forcing re-verification every time.

### When Is Step-Up Needed?

If the same account simultaneously appears from the legitimate VPN egress and an unknown residential proxy, exhibits refresh token reuse, or shows abnormal device posture, the risk engine can require a passkey/MFA or pause sensitive operations. The decision rests on the combination of signals, not the country alone.

## 13. Pseudocode: Evaluating Location Context

Conceptual example. Scoring functions and thresholds must be calibrated against real data, business risk, and false-positive reviews; do not copy illustrative weights directly into production policy.

```ts
type LocationSignal = {
  source: "IP_GEO" | "DEVICE_GEO" | "NETWORK_INTEL";
  country?: string;
  region?: string;
  asn?: string;
  networkType?: "CORPORATE" | "MOBILE" | "RESIDENTIAL" | "HOSTING" | "UNKNOWN";
  isKnownVpn?: boolean;
  isTorExit?: boolean;
  observedAt: number;
  confidence: "LOW" | "MEDIUM" | "HIGH";
};

async function assessLoginContext(event) {
  const location = await collectTrustedLocationSignals(event);
  const device = await assessDeviceContext(event.device);
  const credential = await assessAuthenticationEvidence(event.auth);
  const session = await assessSessionHistory(event.accountId);

  const anomaly = compareWithRecentTrustedEvents({
    location,
    device,
    session,
    maxAge: configuredBaselineWindow()
  });

  const risk = riskPolicy.evaluate({
    locationQuality: location.quality,
    locationAnomaly: anomaly,
    device,
    credential,
    session
  });

  if (risk.confirmedCompromise) {
    await revokeAffectedSessionsAndTokens(event.accountId);
    return { decision: "BLOCK_AND_RESPOND", risk };
  }
  if (risk.requiresStepUp) {
    return { decision: "STEP_UP", method: "PHISHING_RESISTANT", risk };
  }
  if (risk.requiresReview) {
    return { decision: "HOLD_FOR_REVIEW", risk };
  }
  return { decision: "ALLOW", risk };
}
```

This pseudocode illustrates separation of responsibilities. `collectTrustedLocationSignals` must obtain the IP from a trusted network/proxy chain and attach source and confidence; never trust self-asserted coordinates or client headers. `riskPolicy.evaluate` must explain contributing factors and support overrides/reviews. Do not block solely because location quality signals are low or missing.

## 14. Acceptance Criteria and Testing

| Scenario | Expected Result |
| --- | --- |
| Login from IP with new geolocation but familiar device and passkey | Evaluated holistically; not automatically treated as takeover |
| User connects via multi-region corporate VPN | Configured egress recognized; exit IP not interpreted as device physical location |
| IP geolocation missing data or low confidence | Marked unknown/low confidence; risk not automatically maximized |
| Client sends forged `X-Forwarded-For` directly to backend | Backend ignores headers not arriving from trusted proxies |
| VPN/proxy/Tor detected | Risk-based policy applied; not all users blocked by default |
| Impossible travel between two IPs | Anomaly signal raised; VPN, ASN, device, timestamps, and other signals weighed before deciding |
| GPS permission denied | Login flow still provides alternatives if GPS is not a mandatory business requirement |
| GPS coordinates have stale timestamp or poor accuracy | Not used as reliable current location |
| Device location spoofed/injected | Signal marked untrusted or cross-checked; not used as sole evidence |
| Login from corporate network but credentials are stuffed | Still detected via credential/behavior/device; trusted network does not bypass authentication |
| Location signal triggers step-up | Step-up method satisfies policy; never auto-downgraded to weak recovery channels |
| Location changes after access token issuance | Old location claim not treated as current location; evaluated per request/session policy |
| Legitimate user blocked while traveling | Review/appeal process and alternative authentication methods available |
| Logout/revocation after confirmed compromise | Sessions/tokens revoked within SLA; location metadata does not delay response |
| Location data passes retention period | Detailed coordinates/IPs deleted or coarsened per policy; access audits remain compliant |

### Operational Metrics

Monitor login anomaly rates by location source, step-up trigger and completion rates, false-positive/appeal rates, token/session compromise incidents, geolocation provider latency, unknown/low-confidence rates, classified VPN/hosting rates, and review turnaround times. Do not optimize metrics by collecting more precise coordinates than needed.

## 15. Self-Check Exercise

A SaaS platform has employees across multiple countries. Some use corporate VPNs, while others use mobile networks; administrative accounts have access to customer data. The system aims to detect anomalous logins using IP geolocation and impossible travel.

Tasks:

1. Distinguish IP geolocation, GPS/device location, ASN, and profile location; specify what each proves.
2. Design a login context event containing source, timestamp, accuracy/confidence, and network type.
3. Explain why two distant IPs within 15 minutes are not sufficient to prove account takeover.
4. Propose a risk-based policy for logins from a new VPN, Tor exit, residential proxy, and mobile network.
5. Select a step-up method for administrative accounts and explain why location does not increase AAL/ACR.
6. Describe how to handle forwarded IP headers when the application sits behind a CDN/load balancer.
7. Identify which location data to retain, retention durations, and access controls.
8. Write test cases for spoofing, proxies, false positives, missing location, and session revocation.

**Evaluation Guidance:** A strong solution treats location as a signal with bounded trust, models proxy boundaries properly, combines location with credential/device/session context, and establishes step-up/review processes. Never use IP or GPS as proof of identity, never lock accounts solely due to a new country, and never collect continuous location unnecessarily.

---

**Key Takeaways:** Access location is **context for evaluating risk**, not a credential or proof of identity. IP geolocation usually reveals only the network egress point; GPS can be missing, inaccurate, or spoofed; VPNs/proxies and mobile networks introduce legitimate discrepancies. Evaluate each signal's source, accuracy, and timestamp, combine it with device/credential/session evidence, apply risk-based step-up, and protect privacy via minimal collection and clear retention.

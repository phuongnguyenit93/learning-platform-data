# Changing Context

**Changing context** refers to how the conditions surrounding an authentication event or login session evolve over time: the device switches networks, estimated location shifts, device security posture changes, the session ages, access behavior turns unusual, or the user initiates a more sensitive operation. Authentication systems must detect these shifts and evaluate whether the current assurance level still suffices for the next request or whether step-up authentication, restrictions, denial, or session revocation is required.

This lesson belongs to the **Authentication context** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module helps learners understand credentials, MFA, passkeys, tokens, sessions, identity linking, and trust boundaries. Within this scope, learners must distinguish authentication factors from contextual signals; evaluate risk when context changes; trigger step-up authentication at the right moment; manage credential/context freshness; and prevent a logged-in session from remaining trusted indefinitely after initial conditions have changed.

Core takeaway: **context supports security decisions and is not automatically proof of identity**. A familiar IP address, a previously seen device, or a plausible location does not prove the person holding the session is the rightful subject. Systems must combine context with authentication evidence, account state, resource permissions, and action risk.

## 1. What Is Authentication Context?

Authentication context describes the conditions and evidence surrounding how a subject was authenticated. It can encompass the method used, most recent authentication timestamp, authenticator verification level, device trustworthiness, session state, request origin, and risk signals.

For example, two requests arrive from employee Mai's account yet carry different contexts:

- The first request comes from a managed corporate laptop over the internal network immediately after Mai signed in using a passkey with user verification.
- The second request arrives hours later from a new device over an anonymizing network attempting to change her recovery email and add a new authenticator.

The account and session identifiers may match, yet the risk profiles of the two requests do not. The system should re-evaluate context before permitting the sensitive action.

### 1.1. Common Components

| Context Component | Example | Security Question |
| --- | --- | --- |
| **Authentication method** | Password, TOTP, passkey, client certificate. | What evidence was used and does it meet policy? |
| **Authentication time** | Logged in 2 minutes ago versus 12 hours ago. | Is the authentication result still fresh enough for the current action? |
| **User verification / assurance** | Passkey with UV, MFA, IdP-issued ACR level. | To what level did the system verify the user? |
| **Device posture** | Managed device, disk encryption, supported OS. | Does the device satisfy access conditions? |
| **Network context** | IP, ASN, VPN, proxy, internal network. | Which network source carried the request and how trustworthy is that signal? |
| **Location estimate** | Country or region estimated from IP. | Is there an unusual change, or is the data insufficiently accurate? |
| **Behavior** | Request rate, operation patterns, usage hours. | Does behavior deviate significantly from baseline? |
| **Session state** | Idle duration, absolute age, token expiry, session revocation. | Is the session still valid and permitted for use? |
| **Resource/action sensitivity** | Reading a profile versus changing recovery methods or granting admin roles. | Does the current assurance level suffice for this action? |
| **Threat intelligence** | Known malicious IP, credential compromise signals. | Are external indicators elevating risk? |

Not every application needs to collect every signal. Collect only the data needed to make access decisions, with explicit provenance and reliability.

### 1.2. Context Differs from Authentication Factors

Authentication factors are evidence falling under knowledge, possession, or inherence. Context consists of attributes or supplementary signals surrounding the request.

Examples:

- A password is a knowledge factor.
- A passkey using a private key is possession evidence; user verification adds local verification at the authenticator.
- An office IP is a network context signal, not a possession factor.
- A device fingerprint is a recognition/risk signal; it does not prove the user physically holds the device.
- Business hours are a behavioral signal, not authentication evidence.

Never promote IP, tracking cookies, or fingerprints into a "second factor." Context helps flag anomalies yet can frequently change, be spoofed, or be shared.

## 2. Why Must Context Be Re-Evaluated?

Authentication occurs at a specific point in time, whereas access extends across many requests. Context at login may no longer hold true later.

A session might be created after a user signs in with a passkey on a trusted device. Hours later:

- The device is lost or its management status is revoked.
- The user moves from the corporate network to public Wi-Fi.
- The session cookie is copied to another browser.
- The account is reported compromised or suspended.
- The user requests a bulk data download or credential change.
- Refresh token reuse or anomalous behavior is detected.

If the system authenticates once and blindly trusts every request until cookie/token expiration, access may persist under a context that is no longer acceptable.

### 2.1. Context Can Change Without an Attack

Not every change is suspicious. Legitimate users may:

- Switch between mobile networks, Wi-Fi, and VPNs.
- Use a laptop at the office and continue on a phone.
- Update their operating system or switch browsers.
- Work off-hours due to different timezones or schedules.
- Travel on business, altering IP and estimated location.

Policies should not lock accounts based on a single isolated signal. Evaluate signal reliability, freshness, relevance, and combined indicators; when uncertain, trigger step-up instead of concluding the account is compromised.

### 2.2. Changing Context Can Effectively Lower Assurance

The assurance level of a prior login does not increase merely because requests keep arriving. If an operation requires recent authentication or a phishing-resistant authenticator, an old password-only session fails to qualify.

Conversely, strong device posture does not upgrade a weak password login into MFA. The system must keep these attributes distinct:
- Authentication evidence actually used.
- Assurance level determined by a trusted issuer or policy.
- Context of the current request.
- Permissions granted for the action/resource.

## 3. Context Categories and Signal Reliability

### 3.1. Device Context

Device context can include registered device status, management status, OS version, disk encryption, screen lock, endpoint protection, and integrity/attestation signals where supported by the platform.

Distinguish among:

- **Known device:** a device previously seen or linked to the account.
- **Managed device:** a device enrolled in organizational MDM/endpoint management.
- **Compliant device:** a device meeting a policy set at evaluation time.
- **Attested device state:** technical evidence from a trusted source/device confirming specific properties.

A "remember this device" cookie only shows the browser holds a previously issued token; it can be copied and proves nothing about current posture. Compliance signals can also go stale, so require evaluation timestamps, provenance, signatures or trusted transport, and appropriate TTLs.

### 3.2. Network Context

IP, ASN, VPN, proxy, Tor exit nodes, or internal networks help detect risk. Yet:

- Many users may share a single NAT IP.
- Corporate VPNs make IP location differ from physical location.
- Mobile IPs rotate frequently.
- Proxy headers can be forged by clients if the reverse proxy fails to strip and overwrite trusted headers.
- A familiar IP does not prove a valid device or legitimate user.

When using `X-Forwarded-For` or `Forwarded`, trust only values set by a trusted proxy after stripping client-sent headers. Never blindly take the first IP in the chain.

### 3.3. Location Context

Location derived from IP is usually only a regional/country estimate, not exact coordinates. An "impossible travel" alert across two IPs can be wrong due to VPNs, NAT, mobile networks, proxies, or lagging GeoIP databases.

Treat location as an uncertain risk signal. Avoid requesting precise GPS unless genuinely necessary; location data is sensitive and requires clear purpose, retention limits, and access controls.

### 3.4. Behavioral Context

Behavioral signals can include action velocity, typical endpoints called, data volume, active hours, or action sequences. Baselines should reflect roles, job functions, and legitimate history; new users or users changing roles may lack reliable baselines.

Behavioral analytics produce both false positives and false negatives. Never automatically deny or accuse users solely on a statistical deviation. Weigh action sensitivity, authentication evidence, and the user's ability to pass step-up verification.

### 3.5. Session and Token Context

Session context covers authentication time, idle time, absolute age, authentication method, device binding, token expiry, refresh history, and revocation state.

An access token may still have `exp` in the future while context has shifted. If an API validates only signature and expiry, it may continue honoring stale privileges. For critical operations, resource servers must inspect current account/session state or latest policy per architecture.

## 4. Risk-Based Context Evaluation

Risk-based authentication evaluates multiple signals to pick the right action. Systems can produce a risk level or decision rather than a binary pass/fail.

Inputs may include:
- Validity of credentials and session.
- Assurance level and authentication time.
- Device posture and posture source trustworthiness.
- Network/location anomalies.
- Request behavior.
- Account state, credential events, and threat intelligence.
- Sensitivity of the action/resource.

### 4.1. Decision Outcomes

| Decision | Meaning | Example |
| --- | --- | --- |
| **Allow** | Current context and assurance satisfy policy. | Reading course schedule on a valid session. |
| **Allow with limits** | Permitted with restricted scope/rate. | Read-only access, reduced quota, or blocking bulk exports. |
| **Step-up** | Require additional or fresher authentication evidence. | Re-authenticate with a UV-enabled passkey before changing recovery methods. |
| **Deny** | Reject request due to policy failure or unacceptable risk. | Wrong token audience, suspended account, or revoked credential. |
| **Revoke / contain** | Invalidate session/credential or restrict account per incident policy. | High-confidence refresh token reuse or confirmed session theft. |
| **Review** | Route to manual review when signals are ambiguous and impact is high. | Changing tenant IdP or issuing production certificates. |

Do not turn every anomaly into revocation. Each decision must match signal confidence, impact, and recoverability.

### 4.2. Risk Scores Are Not Absolute Truth

A model may assign scores to signals, yet scores are merely policy inputs. Establish:
- Provenance and reliability of each signal.
- Explainable weights and thresholds.
- False-positive/negative handling and user appeal processes.
- Behavior when data is missing or evaluation services are unavailable.
- Who may modify policies and how changes are audited.

Never allow a client to submit `risk_score=0` or `device_trusted=true` to bypass step-up. Decisions must be computed server-side from verified sources.

## 5. Step-Up Authentication When Context Changes

**Step-up authentication** requires the user to provide stronger or fresher evidence before executing an action. It fits situations where current context lacks sufficient assurance for the action yet lacks definitive grounds to lock the account.

Examples:
- A user logged in with a password wants to add a new passkey.
- An older session attempts to change a recovery email.
- A new device requests access to sensitive data.
- A user attempts to grant admin roles or export large datasets.
- Risk context rises, yet the account can still verify via a strong authenticator.

### 5.1. Step-Up Must Meet Specific Requirements

Not just any extra prompt suffices. Policy must specify:
- Accepted authenticator types.
- Whether phishing resistance is required.
- Whether user verification is required.
- Maximum authentication age (freshness).
- Whether re-authentication must use a previously registered factor.
- Whether step-up binds to a specific transaction/action.

For instance, before altering a recovery email, the system might require an already-registered UV-enabled passkey and notify the old channel. Letting someone log in with a password and immediately enroll a new passkey without extra verification creates an account-takeover path.

### 5.2. Step-Up Is Not an Arbitrary Prompt

A contextless push notification or an OTP sent to the very mailbox suspected of compromise may add no real assurance. Step-up must be independent in a manner matching the threat model and bind the user to the exact transaction.

For sensitive transactions, clearly display action, resource, tenant, and details requiring confirmation. If the user authenticates successfully yet the transaction changed, expired, or was canceled, never apply that result to another action.

### 5.3. Re-Authentication and Authentication Freshness

Re-authentication requires the user to authenticate again; freshness measures how recent the last authentication is. An active session does not mean authentication is fresh enough for every action.

OIDC can provide the `auth_time` claim indicating when the user authenticated; clients can request fresh authentication via parameters like `max_age` or suitable flow requests. Clients must verify the ID token and inspect actual timestamps rather than merely trusting that a login prompt was displayed.

## 6. Authentication Context in OIDC and Federation

In OIDC, several claims convey authentication methods or context:

| Claim/Parameter | Role | Notes |
| --- | --- | --- |
| `acr` | Authentication Context Class Reference in ID token. | Values typically depend on OP/profile; client must know agreed meanings and mappings. |
| `amr` | Authentication Methods References. | Describes methods used; not all OPs share the same vocabulary. |
| `auth_time` | Time of user authentication. | Used to evaluate freshness when policy requires it. |
| `max_age` | Request parameter capping time since prior authentication. | OP must re-authenticate if existing session fails the age limit. |
| `acr_values` | Client request for one or more context classes per OP/profile. | Never assume the OP fulfilled it merely because the client sent the parameter. |

Clients must not infer a numeric ordering across `acr` values unless the OP defines an assurance hierarchy. A string named "high" does not prove high assurance. Require documented trust agreements, issuer allowlists, mappings, and explicit policies.

Likewise, `amr` is issuer-asserted information. Clients must trust the issuer, verify signature/audience/issuer, and understand the profile. Never accept claims from unverified tokens or unconfigured issuers.

### 6.1. Example Requesting Fresh Authentication

An OIDC client can request recent authentication via `max_age` or request a context class via `acr_values` if supported by the OP. On callback, the client checks:
- ID token signature, issuer, audience, and expiry.
- `auth_time` satisfies freshness policy.
- `acr` matches an agreed class.
- `amr` contains required methods per profile.
- `state`, `nonce`, and PKCE verified properly per flow.

If the OP does not support the request or returns a lower context, the client must deny the action or choose a policy-permitted alternative. Never assume the requirement passed merely because the authorization response succeeded.

## 7. Context Changing Throughout a Session

A session may be created at an adequate assurance level, yet later requests must be assessed under current context. You do not necessarily need to run a heavy risk model on every request; evaluation can be triggered by events or sensitivity.

### 7.1. Events That Should Trigger Re-Evaluation

- Login from a new device or browser.
- IP/ASN change or anomalous proxy/VPN detection.
- Device compliance expiration or revocation.
- Elapsed time since last authentication exceeds threshold.
- Request to access sensitive data, export, or administer.
- Changes to password, MFA, passkey, recovery method, or federation link.
- Changes to account state, tenant membership, or roles.
- Refresh token reuse, session anomaly, or compromise alert.
- Concurrent session activity from implausible contexts.

### 7.2. Request-Time vs. Event-Driven Re-Evaluation

Two common patterns exist:

- **Request-time evaluation:** inspects context on every API call or before sensitive actions. Enforces new policies rapidly but adds latency and dependency on evaluation services.
- **Event-driven evaluation:** consumes events from IdP, MDM, threat detection, or account lifecycle to update session/risk state. Reduces repeated lookups but requires handling event delays, duplicates, and delivery failures.

Many systems combine both: events update state continuously, while request-time checks re-verify critical conditions right before granting access.

### 7.3. Do Not Over-Rigidly Bind Sessions to IP

Pinning sessions strictly to an exact IP can disrupt legitimate users switching networks, using mobile data, or using VPNs. Nor does it stop attackers sharing an IP or legitimate proxy.

Treat network changes as risk-elevating signals combined with device/session binding and step-up. For high-security environments, consider sender-constrained tokens or appropriate proof-of-possession rather than treating IP as a device identifier.

## 8. Context Freshness and Stale Data

All context signals age. Device posture at 08:00 may no longer hold at 18:00; cached membership might be revoked; GeoIP data may lag.

A context record should include:
- Value and issuing source.
- Observation/evaluation timestamp.
- Expiration time or TTL.
- Confidence/attestation level where available.
- Associated subject, device, session, and tenant.
- Policy version applied.

Example:

```json
{
  "context_id": "ctx-72a",
  "subject_id": "usr-57",
  "session_id": "sess-91",
  "device": {
    "managed": true,
    "compliant": true,
    "assessed_at": "2026-11-22T08:00:00Z",
    "expires_at": "2026-11-22T08:15:00Z",
    "source": "enterprise-device-management"
  },
  "network": {
    "risk": "low",
    "observed_at": "2026-11-22T08:10:00Z",
    "source": "trusted-edge"
  },
  "authentication": {
    "method": ["webauthn"],
    "user_verified": true,
    "auth_time": "2026-11-22T08:05:00Z"
  }
}
```

This is an illustrative structure, not a standard schema. When TTL expires, mark signals as `stale` and re-evaluate per policy. Never convert `stale` into "trusted" or keep honoring expired context indefinitely.

### 8.1. Fail Open or Fail Closed?

If device posture or risk engine services become unavailable, define behavior by risk level:

- For public resources or low-sensitivity actions, a defined fallback policy may be used.
- For admin operations, credential changes, or sensitive data access, temporarily deny or require alternative verification.
- Never skip signature, issuer, audience, expiry, or account status checks simply because a risk service errored.
- Log the decision source and fallback used for subsequent investigation.

No single fail-open/fail-closed rule suits all contexts. Mandatory requirements and auxiliary signals must be clearly separated.

## 9. Preventing Context Downgrade and Signal Spoofing

Attackers may attempt to make requests appear less risky than they truly are. Examples:
- Self-sending `X-Device-Trusted: true`.
- Spoofing `X-Forwarded-For` to mimic corporate network traffic.
- Using stolen "known device" cookies.
- Injecting forged `acr` or `amr` claims in unverified tokens.
- Exploiting fallback paths during risk engine outages.
- Renewing a session with weak context and using that session for sensitive actions.

Mitigations:
1. Context influencing decisions must originate from authenticated sources, never self-asserted client fields.
2. Proxies/gateways must strip forged headers and write trusted ones.
3. Device posture requires signatures/attestation or trusted management channels with timestamps and TTLs.
4. IdP claims are consumed only after token validation and trust mapping.
5. Policies must enforce minimum assurance per action; "low risk" context cannot override mandatory requirements.
6. Fallbacks for missing data must be explicit, bounded, and audited.
7. Never downgrade from phishing-resistant MFA to weak passwords/OTPs merely because a user encounters friction, unless recovery policy provides commensurate proofing.

### 9.1. Context Must Not Replace Authorization

A compliant device does not mean the principal can read every tenant. An office IP does not grant admin privileges. A successful step-up does not alter roles or resource ownership.

Authorization must still verify subject, actor, tenant, action, resource, and policy. Context only adds conditions or adjusts decisions under defined policies.

## 10. Session Assurance and Tiered Access

Sessions can be modeled with assurance and authentication time attributes. When context changes, policy decides which actions the session still qualifies for.

Example matrix:

| Action | Reference Minimum Assurance/Context | Action When Unmet |
| --- | --- | --- |
| Read public content | Valid session or anonymous access per policy. | No step-up needed. |
| View personal profile | Active session, active account, valid scope/resource ownership. | Re-login if session expired. |
| Change email or recovery method | Recent authentication, previously registered authenticator, sufficiently trusted context. | Step-up or recovery proofing. |
| Add new passkey | Re-authentication/step-up, verified WebAuthn ceremony, notification. | Deny or require existing method. |
| Grant tenant admin role | Phishing-resistant MFA, independent approval, tenant policy, and audit. | Review/deny if conditions missing. |
| Bulk export sensitive data | Appropriate session assurance, trusted context/device, scope, and quota. | Step-up, restrict export, or review. |

These tiers are examples only; organizations must define policies aligned with their assets and threat models. Never turn this table into a universal assurance hierarchy if methods are not evaluated against the same standard.

## 11. Threat Model for Changing Context

| Threat | How It Occurs | Impact | Control |
|---|---|---|---|
| **Stale context** | Relying on outdated posture, membership, or risk results. | Requests remain allowed after conditions changed. | TTLs, event updates, re-evaluation before sensitive actions. |
| **Context spoofing** | Client self-asserts trusted device/IP/assurance. | Policy falsely assesses low risk. | Server-side sources, signed attestation, proxy trust boundaries. |
| **Session hijacking** | Cookie/token copied into a different context. | Attacker operates an authenticated session. | Session protection, rotation, anomaly detection, revocation, and step-up. |
| **Context downgrade** | Weak fallback or policy lowers assurance requirements. | Sensitive action executed with insufficient evidence. | Minimum assurance per action, deny/review, and audited fallbacks. |
| **False-positive lockout** | Legitimate IP/location/behavior shifts flagged as attacks. | Legitimate users locked out or disrupted. | Combined signals, risk-calibrated thresholds, step-up, and appeal paths. |
| **Risk engine outage** | Evaluation service unavailable. | Inconsistent decisions or dangerous fail-open. | Resource-sensitivity fallbacks, monitoring, and runbooks. |
| **Header trust abuse** | Trusting client-supplied `X-Forwarded-For` or device headers. | Attackers spoof origin or posture. | Trusted proxy chains, header stripping/rewriting, authenticated telemetry. |
| **Concurrent context race** | Context changes between evaluation and execution. | Action relies on stale decision or mutated transaction. | Bind decisions to requests, short TTLs, re-check/atomic authorization. |
| **Privacy over-collection** | Excessive collection of location, behavior, or fingerprints. | Personal data exposure and unnecessary surveillance. | Data minimization, retention, access controls, and transparency. |

## 12. Practical Scenario: Valid Session Yet Changed Context

**Context:** Employee Linh logs into the platform using a UV-enabled passkey on a managed laptop. The server creates an 8-hour session. After 3 hours, MDM flags the device non-compliant because security software was disabled. Linh still holds a valid session cookie and attempts to export the tenant's learner roster.

**Analysis:**

1. The passkey proved credential control at login; the session cookie shows the browser presents a valid session ID.
2. Device state changed after login; the initial context is no longer current.
3. Data export is a sensitive action, so policy must check current device posture and assurance.
4. If the API checks only cookie/session expiry, the request might pass even though device policy is violated.
5. Conversely, immediately locking the account when posture shifts could disrupt low-risk tasks and raise false positives.

**Redesigned Approach:**

- MDM emits a posture-change event linked to the relevant device ID/session.
- The session/risk service marks the old context stale and updates device state.
- The export API checks the latest context prior to execution.
- Policy can block export, restrict data, or require step-up on another compliant device.
- Low-sensitivity tasks may remain allowed per policy without bypassing account/session validity.
- Audit posture source, timestamp, policy version, and decision; avoid storing unnecessary device data.

**Exercise:** If Linh switches to a mobile network while the laptop stays compliant, should the session be revoked? Not necessarily. A network shift is a signal to evaluate; policy may allow continuation or require step-up depending on the action, combining other signals rather than treating a new IP as compromise proof.

## 13. Context-Aware Authentication Design Checklist

- [ ] Distinguish authentication factors, authentication assurance, request context, and authorization.
- [ ] Enumerate required context: method, auth time, device, network, behavior, session, resource/action.
- [ ] Define provenance, reliability, timestamp, and TTL for each signal.
- [ ] Never treat IP, GPS, device fingerprints, or known-device cookies as authentication factors.
- [ ] Trust proxy headers only when set by trusted proxies; strip client-sent headers.
- [ ] Bind context to the exact subject, device, session, tenant, and request.
- [ ] Re-evaluate when context changes or before sensitive actions.
- [ ] Define `allow`, `limit`, `step-up`, `deny`, `revoke`, and `manual review`.
- [ ] Specify explicit step-up requirements for method, phishing resistance, UV, and freshness.
- [ ] For OIDC, verify issuer/audience/signature and correctly handle `acr`, `amr`, `auth_time`, and `max_age`.
- [ ] Never infer an assurance hierarchy from `acr` names or unagreed `amr` strings.
- [ ] Enforce TTL/freshness and handle stale context or risk service outages according to risk level.
- [ ] Avoid hard-binding sessions to IP without justification and impact evaluation.
- [ ] Prevent context downgrade and spoofing of headers/claims/client fields.
- [ ] Re-verify authorization across subject, tenant, resource, action, and business policy.
- [ ] Protect privacy: minimal collection, limited retention, and strict access control.
- [ ] Audit decisions with signal provenance and policy version without logging credentials/tokens.
- [ ] Test false positives, session hijacking, context spoofing, race conditions, and fallbacks.

## 14. Self-Check Questions

**1. What is changing context in authentication?**  
It is a change in conditions surrounding a request/session—such as device, network, estimated location, behavior, authentication age, or action sensitivity—that can alter the access decision.

**2. Is an office IP a second authentication factor?**  
No. IP is a network context signal that can be shared, altered, or spoofed; it does not prove the user controls an authenticator.

**3. Must every context change lock the account?**  
No. Legitimate changes occur routinely. Evaluate signals, confidence, and action; outcomes can be allow, limit, step-up, deny, or review.

**4. When is step-up authentication used?**  
When the current session lacks sufficiently fresh or strong assurance for the action, yet legitimate verification via a suitable authenticator remains possible.

**5. Why is context freshness necessary?**  
Because posture, membership, and risk signals can change. Stale data fails to reflect current state and can lead policies to grant improper access.

**6. What do the `acr`, `amr`, and `auth_time` claims mean in OIDC?**  
They respectively describe the authentication context class, authentication methods, and authentication timestamp per issuer/profile. Clients must verify the token and apply agreed mappings.

**7. Should a session be locked to a single IP?**  
Not by default. IPs can change legitimately and do not identify devices. Use IP as a combined signal unless the threat model explicitly requires a network constraint.

**8. What if the risk engine is unavailable?**  
Apply a defined fallback aligned with resource sensitivity; never bypass mandatory checks such as signature, issuer, audience, expiration, and account status.

**9. Can low-risk context replace authorization?**  
No. Context does not grant roles or object permissions. APIs must still validate subject, tenant, resource, action, and policy.

**10. Why bind step-up to a specific transaction?**  
So elevated authentication cannot be reused for a different action or a request modified after user confirmation.

**Key Takeaways:** Changing context means the trust level of a request can differ from that at login time. Use signals with clear provenance and freshness, never confuse context with factors or authorization, re-evaluate prior to sensitive actions, and select `allow`/`limit`/`step-up`/`deny`/`revoke` per policy. Well-designed context-aware authentication safeguards both security and user experience by responding to real risk rather than relying on a single isolated signal.

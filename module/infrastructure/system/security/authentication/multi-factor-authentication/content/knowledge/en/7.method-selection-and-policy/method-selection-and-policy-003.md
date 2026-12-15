# Adaptive Authentication: Risk Signals Do Not Equal Authentication Factors

## 1. The Problem: Does Logging In from a Familiar Device Count as an Extra Authentication Factor?

An application observes a user logging in from a **familiar IP address**, on a **previously used browser**, during **usual hours**. The system scores the risk as low and does not display an additional verification screen. The next day, the same account logs in from a new device, a different network, and an unusual location; the application prompts for a security key or OTP code.

That is an example of **adaptive authentication**, also known as **risk-based authentication**: the system uses contextual information to decide whether to require additional verification, restrict permissions, reauthenticate, or deny the request.

**However, a familiar IP, familiar location, familiar device, and typical behavior are not themselves authentication factors.** They do not prove the person logging in **knows a secret**, **controls a registered authenticator**, or has completed an **accepted biometric check**.

Distinguish two questions:

1. **Authentication:** Which *authentication evidence* has the requester presented, and what assurance level does it meet?
2. **Risk assessment:** Does this request show signs of anomaly sufficient to require additional controls?

These two questions complement each other but do not replace each other. A request with **low estimated risk** may still **fail to meet the required authentication level**. A request with **high risk** does not necessarily come from an attacker; a legitimate user may be traveling for work, switching phones, or using assistive technology.

This lesson belongs to the **Method Selection and Policy** chapter of module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, aimed at **understanding the nature of multi-factor authentication and related factors**. The scope is **general authentication security**, independent of any specific programming language, operating system, framework, or identity service.

After this lesson, you will be able to:

- Distinguish **authentication factor**, **authenticator**, **risk signal**, and **session state**.
- Identify IP, location, device, time, behavioral, and access-history signals along with their reliability.
- Design a **risk-based step-up** policy without weakening the minimum authentication floor.
- Explain the relationship between **AAL**, MFA, phishing-resistant authentication, and risk scores.
- Evaluate **false positives**, **false negatives**, signal spoofing, privacy, and accessibility.
- Build a decision matrix, tests, and operational procedures when signals change.

> **Foundational principle:** Low risk can reduce the need to **re-prompt** when an adequately strong, still-valid authenticated session already exists; low risk **does not turn** an IP, device cookie, or behavior into an authentication factor and **must not bypass** the resource's minimum assurance level.

## 2. Properly Naming Four Categories of Information

### 2.1. An Authentication Factor Is a Category of Evidence, Not a Familiarity Clue

Authentication factor categories are typically classified into:

| Factor Category | Verification Question | Example |
| --- | --- | --- |
| **Knowledge — something you know** | Do they know a registered secret? | Password, properly verified PIN |
| **Possession/control — something you have** | Do they have authority to use a bound authenticator? | FIDO2 key, registered OTP device, smart card |
| **Biometric — something you are** | Is a biometric characteristic verified in a proper process? | Fingerprint/face activating an authenticator |

In NIST's model, **biometrics are not a standalone authenticator**: they must be combined with a physical authenticator and appropriate protection mechanisms. Some devices perform local PIN/biometric verification and then produce cryptographic evidence; the verifier must validate that evidence rather than trusting UI claims alone.

For example, a password plus a **challenge signature from a registered FIDO key** can provide two factors: **knowledge + possession**. Conversely, a password plus a static PIN compared by the server is only **knowledge + knowledge**.

### 2.2. Four Concepts in a Login Request

| Concept | Question | Example | Can It Substitute for a Factor? |
| --- | --- | --- | --- |
| **Authentication factor** | What category of evidence was verified? | Password, control of cryptographic key | It is itself a factor when properly verified |
| **Authenticator** | Which medium generated the evidence? | Security key, bound OTP app | Only when the protocol verifies control of it |
| **Risk signal** | Is the context anomalous? | IP, location, time, device indicators | **No** |
| **Session state** | Is the request using a valid authenticated session? | Session cookie, auth timestamp, achieved AAL | Not a new factor; it is state from a prior authentication |

**Common confusion:** A website sees a `known_device=true` cookie or a device fingerprint matching the previous visit. That is an **identification/contextual clue**; it does not prove the user holds the private key of a registered authenticator. If the device **signs a challenge with a bound key**, verifying that signature can constitute **possession evidence**.

A valid session cookie may allow continuing an **already authenticated session**, but the cookie itself does not add a factor to the original authentication event. Distinguish **maintaining a session per policy** from **issuing a new session below the required assurance level**.

## 3. Risk Signals: Sources, Value, and Limitations

| Signal | Can Help Detect | Limitations / Causes of False Positives |
| --- | --- | --- |
| **IP and network reputation** | Abused networks, addresses from anonymizing infrastructure, or large shifts | Shared IPs, NAT, VPN, mobile networks; an IP does not identify a person |
| **IP-derived geolocation** | Logins far from recent locations or from new regions | Geolocation inaccuracies; VPN/travel can skew results |
| **"Impossible travel"** | Two distant geographic events within a short interval | Must verify timestamp quality, IP, proxies, and sessions |
| **Device/browser fingerprint** | Configuration changes or suspected unknown device | Can collide, change, or be spoofed; carries privacy impact |
| **Familiar device cookie** | Recognizing a browser previously remembered by the service | Can be cleared, copied, or leaked; not inherently proof of possession |
| **Time and access patterns** | Unusual access hours, high login attempt velocity | Night-shift workers, time-zone changes, or schedule shifts |
| **Keystroke cadence / mouse movement** | Changes in behavioral patterns, suspicious automation | Varies with context and assistive devices; not inherently compliant biometric verification |
| **Leaked account/credential alerts** | Password may have been compromised | Must verify alert source; do not assume a user is an attacker |
| **Compromised device / posture signals** | Outdated, unmanaged, or alerted devices | Client-reported device signals can be spoofed without trusted attestation |
| **Requested action** | Changing MFA, wire transfer, granting privileges with high impact | This is **resource/action sensitivity**, not an authentication factor |

### 3.1. Do Not Turn an Inference into an Authentication Fact

For example: a familiar IP can represent **hundreds of people behind an office NAT**. A browser matching the previous session could be on a shared computer. A legitimate user abroad does not automatically become an adversary.

Signals can be useful **probabilistically/contextually**, but are not cryptographic proof that the person controls an authenticator. Never express "familiar device = possession" or "expected location = verified."

### 3.2. Easily Confused Case: Behavioral Biometrics

**Behavioral patterns** such as typing speed, mouse cadence, or how a phone is held may be called *behavioral biometrics* in some systems. However:

- If used only to compute an **anomaly score**, it is a **risk signal**, not an automatic MFA factor.
- Calling something "biometric" does not prove the system has the required **template enrollment, matching, data protection, error bounds, and authenticator binding**.
- You must review the authentication design and applicable assurance standards before claiming a biometric factor has been verified.

**Conclusion:** the signal source may relate to the human body or behavior, but its **role in the protocol** determines whether it is a signal or authentication evidence.

## 4. Adaptive Authentication Architecture: Separating "Assessment" and "Proof"

A clear design has at least three decision components:

1. **Risk engine:** aggregates contextual signals into a risk classification and rationale.
2. **Authentication verifier/IdP:** verifies authenticators, evidence, and the assurance level actually achieved.
3. **Policy/authorization enforcement:** decides whether to grant a session, require step-up, restrict permissions, or deny access based on **both results**.

```mermaid
flowchart TD
    A["Login or resource access request"] --> B["Identify account, session, and action"]
    B --> C["Risk engine: IP, device, behavior, context"]
    B --> D["Policy: resource minimum assurance level"]
    C --> E["Select risk-based controls"]
    D --> E
    E --> F{"Valid session meeting assurance level?"}
    F -- "Insufficient" --> G["Require appropriate auth / step-up"]
    G --> H["Verifier checks factors and evidence"]
    H --> I{"Meets requirements?"}
    I -- No --> X["Deny or route to safe workflow"]
    I -- Yes --> J["Record actual authentication level"]
    F -- "Sufficient, acceptable risk" --> J
    J --> K{"Compliant with policy and permissions?"}
    K -- No --> X
    K -- Yes --> L["Grant/maintain session and permitted scope"]
```

The diagram is a **logical model**; it does not state that a session can be maintained regardless of new risks. If risk signals spike, policy may force reauthentication even if the current session previously met the required assurance level.

### 4.1. State the Policy Engine Should Know

| Information Category | Must Represent |
| --- | --- |
| **Identity/account** | Requested account, lock status, and privilege level |
| **Authentication evidence** | Method/factors accepted by the verifier, authentication timestamp |
| **Session** | Validity, session age, revocation status, maintained assurance level |
| **Resource/action** | Minimum assurance level, sensitivity, and action permissions |
| **Risk assessment** | Risk tier, primary signals, confidence, and measurement timestamp |
| **Policy decision** | Allow, require step-up, restrict, block, or route to support |

Do not store just `mfa_enabled=true` and infer every session satisfies MFA. **Having an MFA factor enrolled** does not mean **MFA was verified in the current session**.

### 4.2. Safety Rule on Minimum Floor

Define:

- `assurance_floor`: the authentication level **mandated by the resource/operation policy**.
- `risk_response`: **additional** control driven by current risk, e.g., step-up or block.
- `achieved_assurance`: the assurance level **actually proven** by the authentication process.

Rules:

```text
Do not grant access if achieved_assurance has not reached assurance_floor.

If risk_response requires additional verification:
    proceed only after the verifier validates the appropriate evidence.

If risk_response = deny:
    deny or route to an approved recovery/investigation workflow.

Do not use "low risk" to assign achieved_assurance = AAL2.
Do not use IP/device/location as a substitute factor.
```

Here `assurance_floor` and `achieved_assurance` are **design concepts**, not necessarily exact field names in a real product.

## 5. Policy Matrix: Adaptive Without Lowering the Assurance Floor

The following table is a **sample policy for a hypothetical system**, not thresholds mandated by NIST. Assume regular functions require AAL1 and sensitive resources require AAL2 based on the organization's risk assessment.

| Context | Existing Evidence / Session | Risk | Appropriate Decision |
| --- | --- | --- | --- |
| Viewing regular data | Valid, unexpired AAL1 session | Low | May proceed if resource policy only needs AAL1 |
| Viewing sensitive data | Password/AAL1 only | Low, familiar IP | **Step-up to AAL2**; familiar IP does not replace MFA |
| Viewing sensitive data | Valid, sufficiently fresh AAL2 session | Low | May proceed without re-prompting MFA on every request |
| Changing MFA factors or granting admin rights | AAL2 session, but auth is stale relative to action policy | Moderate | **Reauthentication/step-up** before operation |
| Logging in from an unknown device | Password provided only | Moderate/high | Require independent authenticator, prefer phishing-resistant |
| Signs of leaked credential | Anomalous session or request | High | Step-up, restrict, or temporarily lock per safe procedure; investigate |
| Clear policy violation or revoked account | Even with a previously valid session | Very high / blocked | Deny, revoke session, and trigger response |
| Legitimate user changes country on business travel | Valid authenticator, strong evidence | Anomalous location signal | Reasonable step-up if needed; do not auto-conclude fraud |

**The same signal does not imply the same decision.** Sensitive administrative actions need stronger protection than viewing a public page, even when the IP and device look normal.

### 5.1. What Is Risk-Based Step-Up?

**Step-up authentication** means requiring additional appropriate authentication evidence when an action or risk demands higher assurance. Examples:

- An AAL1 session viewing basic info; before downloading sensitive data, the service requires compliant MFA to reach AAL2.
- An AAL2 session has grown stale; before changing account recovery methods, the service requires reauthentication with an approved method.
- A login from an anomalous device requires a phishing-resistant cryptographic key instead of just typing a relayable code.

Step-up **must be a real authentication check** by the verifier. Showing a CAPTCHA, asking "Are you sure?", or checking the IP again are supplemental controls, **not additional authentication factors**.

### 5.2. Blocking Is Also a Valid Outcome

Not every high-risk signal should lead to "add one more OTP and let it through." If the system detects a revoked account, clear attack behavior, a lost authenticator, or a policy-mandated block condition, **deny/hold/investigate** may be more appropriate.

Policy needs a **safe recovery path** for falsely blocked legitimate users, without turning that path into disabling MFA via an insufficiently verified phone call or email.

## 6. Risk Score Is Not Authentication Assurance Level (AAL)

Per **NIST SP 800-63B-4**, fraud suspicion signals may be used to reduce authentication risk; however, they **do not change the AAL of a transaction and do not replace an authentication factor**.

| Concept | Determined By | Example Conclusion |
| --- | --- | --- |
| **Risk score / risk tier** | Contextual signals, behavior, sensitivity, and scoring model | "Request shows signs of anomaly" |
| **AAL / achieved assurance** | Authenticator, verified factor categories, protocol, and applicable requirements | "Session meets AAL2 requirements" |
| **Authorization** | Account permissions, resource policy, session state, and current risk | "Allowed to view, not allowed to change factors" |

NIST distinguishes the levels:

- **AAL1:** baseline level, may use a single factor per applicable requirements.
- **AAL2:** requires evidence of controlling **two distinct factor categories**, via eligible authenticators or a multi-factor authenticator.
- **AAL3:** higher level with strict cryptography, non-exportable keys, phishing resistance, and other conditions.

An account using only a password on a familiar IP **does not reach AAL2** via a low risk score. A passkey with **genuinely verified UV** can participate in MFA under proper implementation, but the label "passkey" or a UI flag alone is insufficient to establish all AAL requirements.

### 6.1. Phishing Resistance Differs from "Low Risk"

TOTP can be a possession factor when coming from a bound authenticator, yet codes can still be **phished/relayed in real time**. Proper WebAuthn/FIDO binds cryptographic proof to the **RP ID/origin and challenge**, helping prevent that attack class.

For privileged functions, organizations may mandate **phishing-resistant MFA** regardless of a low risk score. Do not use a "trusted device" signal to legitimize a method that fails mandatory protection levels.

### 6.2. Is a "Managed Device" a Possession Factor?

Not automatically. A device management system may confirm a device complies with policy, but that is typically a **device posture/conditional access signal**.

If the device holds a **bound private key** and signs a challenge verified by the verifier, control of that credential **can be a possession factor**. Distinguish a "device marked compliant" conclusion from cryptographic proof of "controlling an authenticator."

## 7. Practical Scenarios and Correct Decisions

### Scenario A — Corporate IP, Password-Only Account

An employee logs in from the office on an IP seen thousands of times. The system requires **AAL2 for account administration**.

**Wrong:** "Internal IP is a possession factor, so password + IP equals two factors."

**Right:** IP is only a contextual signal. If the session has not achieved AAL2, verify with an appropriate additional authenticator before granting admin privileges.

### Scenario B — New Device, but User Has a Security Key

The user switches laptops; IP and fingerprint change completely. The verifier validates a **valid WebAuthn assertion**, properly bound to the RP/account, and checks UV per policy.

**Right:** Can be accepted after appropriate checks despite an initial high risk score, or paired with extra monitoring. A "new device" signal does not invalidate a valid signature, nor is it a reason to disable future protection.

### Scenario C — Familiar Device Compromised

Someone else controls a machine holding saved session cookies and a familiar fingerprint.

**Wrong:** "Device and IP match before, so the account owner must be using it."

**Right:** The risk engine may **fail to detect** an attacker operating right on the familiar device. You need session protection, endpoint security, reauthentication for sensitive tasks, permission limits, and response to other anomalies. A low risk score can be a **false negative**.

### Scenario D — Login After a Flight

A legitimate user just arrived in another country; the IP differs and the system flags "impossible travel."

**Right:** Inspect signal quality (VPN, proxy, timestamps, geolocation accuracy), prompt for step-up if needed; do not lock the account indefinitely on location inference alone. Safe recovery and accessible options must exist.

### Scenario E — Low Risk Score, Very Sensitive Operation

The account has a valid session on a familiar device. The user requests to **delete all MFA keys or change the recovery channel**.

**Right:** Treat this as a **sensitive action**; require commensurate reauthentication/step-up, notification, and logging. A "familiar device" is not a blank check to alter account security mechanisms.

### Scenario F — Federated Login (SSO)

An application receives a token from an IdP showing a successful login session, without knowing the **authentication method or most recent authentication time**.

**Right:** The RP must validate the token and apply its own policy. In OIDC, claims like `auth_time`, `amr`, and `acr` can inform decisions when **properly defined, issued, and verified by the parties**. A generic "SSO succeeded" token does not prove AAL2 MFA for sensitive operations.

## 8. Designing Auditable Risk Scoring and Policies

### 8.1. Separate Observation, Inference, and Action

Do not record a `risk=high` label without knowing why. A decision should separate:

```text
OBSERVED EVENT:
    New IP; new network type; device cookie absent

RISK INFERENCE:
    Signal confidence and historical pattern => needs additional check

POLICY:
    Action requires AAL2, current session is only AAL1

CONTROL:
    Prompt for phishing-resistant MFA or accepted method

EVIDENCE:
    Verifier validates real factor and stores timestamp/achieved level

OUTCOME:
    Grant authorized access if both authentication and policy pass
```

This is a **decision model**, not a mandatory scoring algorithm. Absolute scores and thresholds must be measured and calibrated against the real system; no single IP, distance, or typing-speed threshold works for every organization.

### 8.2. Signals Can Be Spoofed or Poisoned

Adversaries can alter User-Agents, use proxies/VPNs, preserve cookies from old devices, mimic user behavior, or abuse compromised environments. Therefore:

- Verify **source and integrity** of signals where possible.
- Never rely on a self-asserted client signal as the sole condition to skip authentication.
- Combine appropriate sources while avoiding **double-counting correlated signals** like IP, IP-derived country, and ASN.
- Define handling for **missing or untrusted data**; never default `unknown = trusted`.
- Monitor **model drift** as users change devices, travel, or new product updates roll out.

**A risk score is an inference with uncertainty**, not strong cryptographic authentication evidence.

### 8.3. Fail-Safe When the Risk Engine Fails

If the scoring system stops working:

- **Never** automatically downgrade all requests to "low risk" to grant access.
- Always preserve the **minimum authentication floor** of the resource and mandatory security policies.
- Use **pre-approved fallback rules**: require stronger authentication, restrict operations, or deny with an explanation when safety cannot be verified.
- Monitor failures and restore service, avoiding fail-open states or locking out masses of users without a response process.

There is no single answer for every risk tier: a banking system and a news reader handle missing risk signals differently, yet neither may turn an absent signal into a **fake authentication factor**.

## 9. Sessions, Step-Up, and Continuous Monitoring

### 9.1. Do Not Prompt MFA on Every Request If the Session Qualifies

A **properly authenticated** session that is unexpired and unrevoked can continue to be used per policy. This does not mean MFA was "bypassed": MFA evidence was verified during the prior authentication event and session state is managed.

However, consider:

- Time since last authentication relative to action sensitivity.
- **Idle/overall timeout**, session rotation, revocation, and factor-change events.
- New anomalies raising risk during the session.
- Step-up when transitioning to higher-privilege operations or scopes.

### 9.2. Session Monitoring Is Not "Continuous Authentication by IP"

NIST calls the ongoing evaluation of session characteristics to detect fraud **session monitoring**, sometimes referred to as *continuous authentication*. Signals may include usage behavior, keystroke cadence, device traits, geolocation, and IP.

**However, session monitoring does not automatically replace reauthentication or an authenticator.** When suspicion arises, the RP can require reauthentication, reduce privileges, terminate the session, or alert support per policy.

### 9.3. Identifying Actions Requiring Step-Up

Actions typically needing higher verification than ordinary login:

- Changing passwords, security keys, passkeys, or recovery info.
- Creating API keys, long-lived tokens, or granting administrative rights.
- Transferring funds, changing recipients, altering payment methods.
- Viewing/exporting sensitive data or modifying critical security configs.
- Removing other devices/sessions or disabling MFA.

Do not rely solely on a UI prompt: **the backend must check authentication state, assurance level, timestamp, and permissions before executing the action**.

## 10. Commonly Overlooked Bypass Paths

### 10.1. Remembered Devices and "Trusted" Cookies

A cookie recognizing a previously used browser can help reduce repetitive challenges. However, if that cookie is used to **issue a new session with password only** while the resource still requires AAL2 without an appropriate mechanism, the organization may accidentally lower its MFA requirement.

Check expiration, revocation capability, how the cookie is issued, permission scope, re-login policy, and step-up requirements. **A familiar device cookie does not prove possession of an authenticator.**

### 10.2. Recovery and Enrolling New Authenticators

Risk arises when a request judged "familiar" is allowed to **reset MFA, add a new device, or change recovery** based solely on IP/cookie. Factor-change flows must carry protection commensurate with the privileges they unlock.

Never adopt a policy of "if risk score is low, skip subject verification" for changing authenticators, because an attacker on a compromised device can exhibit every familiar signal.

### 10.3. APIs, Mobile, Legacy, and SSO

Policy applies by **access privileges and account type**, not just the web UI. An admin API issuing tokens via a legacy protocol without enforcing equivalent authentication requirements can become a bypass.

For machine-to-machine accounts, **workload identity, cryptographic credentials, and separate permission limits** are typically needed rather than forcing human interactive MFA. Never let a machine-to-machine path grant **equivalent human user privileges** via weaker controls.

## 11. Privacy, Fairness, and Accessibility

Risk-based authentication can process more contextual data than traditional authentication. Data such as location, fingerprints, keystroke dynamics, or access patterns can reveal personal habits; over-collection also creates extra security risk.

### 11.1. Data Handling Principles

1. **Clear purpose:** collect only data necessary to reduce authentication risk.
2. **Data minimization:** prefer aggregated attributes or meaningful indicators rather than storing raw long-term behavioral traces.
3. **Transparency and retention:** define retention limits, access controls, compliant processing per law/policy, and user guidance.
4. **Data protection:** encrypt/segment access, audit queries, and avoid putting sensitive risk data in public logs.
5. **Impact assessment:** evaluate privacy impact, error rates, inference risks, and potential discrimination.

NIST SP 800-63B-4 requires organizations applying fraud-suspicion signals to **evaluate their effectiveness and potential negative impacts**, and incorporate signals into privacy risk assessments.

### 11.2. Avoiding Disproportionate Burden on Legitimate Users

| Situation | Easily Misflagged Signal | Mitigation Approach |
| --- | --- | --- |
| Frequent business travelers | Changing location, IP, time zones | Challenge with a strong authenticator rather than hard-blocking by location |
| VPN / privacy-tool users | Intermediary network IP, changing fingerprint | Do not treat VPN usage as sole proof of fraud |
| Assistive technology users | Keystrokes and movements differ from common baseline | Do not enforce a single behavioral model; provide alternative authentication methods |
| Shared device users | Colliding cookie/fingerprint | Never treat a familiar device as verifying the exact human |
| Users in unstable network regions | Changing IP and repeated requests | Appropriate retry UX; avoid unwarranted account lockouts |

**Accessibility is a security requirement:** users unfairly blocked may be forced onto weak recovery paths, degrading protection across the entire system.

## 12. Testing Adaptive Policies in Authorized Environments

The following cases are for **authorized test or staging accounts**, using dummy data and avoiding unnecessary private data collection. The goal is verifying the **policy and verifier**, not probing someone else's account.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| **P1** | AAL2 resource, valid password only, familiar IP | **Do not grant AAL2 access**; prompt for eligible factor |
| **P2** | AAL2 resource, valid AAL2 session, low risk | May proceed per session age and policy without prompting MFA every request |
| **P3** | AAL2 resource, AAL1 session, low risk score | **Step-up**; low risk does not raise AAL |
| **P4** | Login from new device/location, valid strong authenticator | Apply reasonable heightened policy; do not auto-treat new device as attack |
| **P5** | Familiar IP signal, but session is revoked | Reject session; IP does not replace session validity |
| **P6** | Remembered-device cookie deleted or copied in lab | Never treat cookie as proof of authenticator possession |
| **P7** | Risk engine unresponsive | Preserve assurance floor; apply safe fallback, do not default allow |
| **P8** | User-Agent/fingerprint changes, but factor is valid | Decide per policy, do not auto-conclude fraud |
| **P9** | Account requests MFA/recovery change in old session | Enforce appropriate reauthentication/step-up |
| **P10** | SSO token cannot prove required authentication level | RP denies or requires IdP to perform step-up |
| **P11** | High risk, and phishable OTP offered instead of mandatory phishing-resistant key | Do not accept fallback weaker than policy |
| **P12** | Login via API/mobile/legacy | Do not grant same privileges via a policy-bypassing flow |
| **P13** | Legitimate user over VPN or traveling | Check false positives; safe alternative authentication exists |
| **P14** | Compromised device, yet familiar fingerprint | Check step-up, session controls, and other signals; do not assume safe |
| **P15** | Sensitive access past reauthentication window | Deny access when authentication age exceeds limit |
| **P16** | Adding new authenticator via recovery | Require sufficiently strong controls, log, and notify event |

### 12.1. Test Evidence to Retain

Record **policy version**, resource/action, minimum assurance, verified method/factors, signal types and confidence, step-up/deny decision, final outcome, and auditable reason.

**Never log** passwords, active OTPs, seeds, private keys, session cookies, or overly identifying raw fingerprints in public reports. When logging, use minimally necessary session/account references.

### 12.2. Metrics to Evaluate Effectiveness

| Metric | Helps Answer |
| --- | --- |
| **False positive rate** | How many legitimate requests are flagged suspicious or overly burdened? |
| **False negative / missed attack signals** | How much malicious activity goes undetected? |
| **Step-up completion / abandonment** | Do legitimate users complete heightened verification? |
| **Account takeover / fraud incidents** | Are real-world impact metrics dropping? |
| **Help-desk and recovery requests** | Is the policy driving up account recoveries or weak bypasses? |
| **Policy-bypass findings** | Are APIs, remembered-device, SSO, or secondary flows lowering protection? |
| **Impact by usage context** | Are VPN users, travelers, or assistive-tech users disproportionately affected? |

Never optimize solely for "fewer MFA prompts" or "lower false positives" if it increases missed compromises. Real effectiveness must be tracked **alongside enforced assurance levels** and user impact.

## 13. Monitoring and Responding When Signals Change

### 13.1. Before, During, and After Authentication

| Stage | Required Actions |
| --- | --- |
| **Pre-authentication** | Gather needed signals, apply minimum floor and blocking policies, rate-limit failures |
| **During authentication** | Select appropriate method, verify real evidence, defend against phishing/replay |
| **At session issuance** | Record assurance state, auth timestamp, permissions, and session age; do not trust client-asserted claims |
| **During session** | Monitor new risks, enforce per-request authorization, require step-up or revoke when needed |
| **During recovery/factor change** | Require commensurate verification; alert and audit; invalidate suspicious sessions/credentials |

### 13.2. When the Risk Engine Fails or Causes Mass False Positives

1. Determine scope: which systems, user types, and signals are misbehaving.
2. Maintain **required authentication levels and access permissions**; never disable MFA as a default temporary workaround.
3. Activate pre-approved fallback policy or controlled support channels.
4. Troubleshoot data sources, models, time sync, and recent changes.
5. Check whether erroneous access, misgranted permissions, or unfair lockouts occurred.
6. Document the incident, assess privacy impact, and monitor post-remediation.

A good risk assessment system must have **explainable decisions**, policy/model rollback capability, and a clear change-approval process.

## 14. Scenario Exercises

### Exercise 1 — Factor or Signal?

Classify: (a) password, (b) corporate IP, (c) FIDO2 signature from a registered credential, (d) known-device cookie, (e) TOTP code from a bound authenticator, (f) country inferred from IP, (g) keystroke cadence scored anomalous by a model. For each item, label it as **authentication factor/evidence**, **risk signal**, or **session state**, and explain why.

### Exercise 2 — Low Risk Yet Insufficient AAL

A financial system rules that changing payout recipients requires AAL2. A user enters a password from a familiar IP/device with a very low risk score. Design the correct decision and identify the flaw if the website treats the IP as a possession factor.

### Exercise 3 — New Device, Legitimate User

An employee uses a new laptop while traveling for work; fingerprint, IP, and time zone change. The user has a registered security key. Design an appropriate step-up flow without requiring the user to return to the office.

### Exercise 4 — Strong Credential, Weak Session

A user has an AAL2 session logged in via a phishing-resistant method; later, a session token is leaked on the familiar device. Explain why low device risk does not address session theft and propose additional controls.

### Exercise 5 — Recovery as a Bypass

The main flow uses MFA, yet changing the recovery phone number is allowed from a familiar IP with password only. Identify the lowered trust boundary and propose a replacement policy.

### Exercise 6 — Fairness and Privacy

A model repeatedly blocks VPN users and assistive-technology users because fingerprints/typing cadence differ from history. Describe how to evaluate false positives, minimize collected data, and add alternative authentication paths while maintaining assurance.

### Exercise 7 — SSO and Step-Up

An application receives an IdP token without evidence that the user recently authenticated with MFA at the required level. Design how the RP decides between regular access and admin access; identify what information or workflow must be added.

### Exercise 8 — Testing When the Risk Engine Stops Working

Design three test cases for risk engine timeouts: (1) non-sensitive AAL1 resource, (2) action requiring AAL2, (3) adding an authenticator. Each case must preserve the minimum assurance level and respond appropriately without auto-marking "trusted."

### Self-Assessment Questions

1. Distinguish risk signal and authentication factor in one sentence.
2. Why does a familiar IP not prove device ownership?
3. How does a device recognition cookie differ from challenge-signature proof from a private key?
4. Does a low risk score elevate a password-only session to AAL2?
5. What is step-up authentication and when is it needed?
6. Why is a new device insufficient to conclude fraud?
7. Does behavioral biometrics used for risk scoring automatically qualify as a compliant biometric factor?
8. In SSO, why is "logged in at the IdP" insufficient for every RP action?
9. When the risk engine fails, what must never be lowered?
10. Why must false positives and privacy impact be evaluated alongside detection effectiveness?

## 15. Answer Hints and Evaluation Criteria

**Exercise 1:** Password is knowledge evidence; verified FIDO2 signature is authenticator-control evidence; TOTP from a registered authenticator relates to possession evidence. IP, geolocation, known-device cookie, and keystroke cadence used for anomaly scoring are **risk signals**, not new factors by themselves.

**Exercise 2:** Low risk **does not** permit granting AAL2 access with only a password. Require verifying an additional eligible factor or using a multi-factor authenticator; check evidence on the verifier side.

**Exercise 3:** Do not hard-block solely for an unfamiliar country/device. Require the account-bound FIDO2/WebAuthn credential, enforce phishing-resistant policy, and monitor residual risk; provide appropriate support if the legitimate user encounters issues.

**Exercise 4:** Stolen session tokens are a **post-authentication** issue. A familiar device fingerprint does not prove the current session user is the account owner. You need session lifetime/revocation, cookie protection, step-up before sensitive actions, and monitoring.

**Exercise 5:** Changing recovery channels opens a path to replace factors and take over the account. A familiar IP is only context; require reauthentication/step-up, notification, audit, and proper revocation workflows.

**Exercise 7:** The RP must distinguish a **valid token** from the **required assurance level**. When policy requires higher or fresher authentication, the RP must receive and verify trusted claims from the IdP or require step-up.

**Exercise 8:** When the risk engine loses connectivity, the system must not default to low risk to skip mandatory factors. It may apply approved fallbacks, demand stronger authentication, or temporarily deny sensitive operations depending on the resource.

A satisfactory answer must:

- Properly classify **factors, signals, sessions, and action sensitivity**.
- Keep the **minimum authentication floor** independent of risk score.
- Select step-up/deny based on policy and verified evidence.
- Address **false positives, spoofing, privacy, recovery, and accessibility**.
- Test both **the backend and secondary login paths**, not only the challenge-prompt UI.

## 16. Summary

**Adaptive authentication** uses data such as IP, location, device clues, time, and behavior to adjust how a login request or session is controlled. This data is highly valuable for **anomaly detection**, yet it is **not an authentication factor** and **does not alter AAL**.

Good design must always separate: **(1) the resource's minimum assurance level; (2) the authentication evidence the user actually provided; (3) the risk of the current context; (4) permissions and session age**. High risk can trigger step-up, restrictions, revocation, or denial. Low risk can only reduce **unnecessary** prompts when existing sessions and evidence **already satisfy policy**.

Remember the mental formula: **risk signals adjust decisions; authenticators and authentication protocols produce proof**. Never swap those two roles—no matter how convenient the login screen appears.

### References

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): AAL, fraud signals, reauthentication, verifier requirements.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): fraud signals do not alter AAL or replace factors, AAL1–3 conditions.
- [NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): session monitoring, contextual signals, timeouts, and privacy controls.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): adaptive/risk-based authentication, reauthentication, and login protection.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): factor selection, risk-based MFA, phishing, and recovery.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle, cookies, and revocation.
- [W3C — Web Authentication Level 2](https://www.w3.org/TR/webauthn-2/): cryptographic proof, RP ID, origin, challenge, and user verification.

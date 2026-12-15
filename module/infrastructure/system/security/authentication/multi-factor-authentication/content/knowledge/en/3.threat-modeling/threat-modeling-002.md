# Password Guessing, Credential Stuffing, and the Role of MFA

Passwords are still used to sign in to many services. When an attacker guesses a password or obtains credentials from a data breach, an account can be compromised even if the application has no programming bugs. **Multi-Factor Authentication (MFA)** significantly reduces this risk by requiring additional independent authentication evidence, yet it is **not a silver bullet** and does not eliminate every account-takeover path.

This lesson belongs to the **Threat Modeling** chapter of the multi-factor authentication security module. It analyzes three commonly confused attacks—**password guessing**, **credential stuffing**, and **password spraying**—then shows which links MFA breaks, which bypass paths remain, and how to design defense in depth. This is **general security** knowledge applicable to websites, applications, identity services, and organizational accounts, independent of programming language.

After this lesson, you will be able to classify anomalous login events, map an account takeover path, propose appropriate MFA policies, select monitoring signals, and evaluate the limitations of account lockouts, CAPTCHAs, and IP blocking.

## 1. Distinguishing Three Password Attack Patterns

Seeing many failed logins does not by itself tell you what an attacker is doing. You must examine **password source**, **account scope**, and **attempt distribution**.

| Concept | Nature | Commonly Observed Pattern | Prominent Defense Points |
| --- | --- | --- | --- |
| **Password guessing / brute force** | Trying many password candidates to find the right password for one or a few accounts. | One account sees many failed attempts; attempts may be distributed across different sources. | Per-account and contextual rate limits, bot controls, strong passwords. |
| **Credential stuffing** | Using **identifier-and-password pairs leaked elsewhere** to sign in, relying on password reuse. | Many accounts are tried with pre-existing pairs; some succeed on password right away despite few prior failures. | Unique passwords per service, leaked-credential detection, MFA, and session protection. |
| **Password spraying** | Trying a few common passwords against **many accounts** rather than hammering a single account. | Many distinct identifiers show the same failure pattern; each individual account may have few errors. | Multi-dimensional rate limiting, wide-sweep detection, password policies, and MFA. |

**Key distinction:** credential stuffing **does not necessarily "guess" passwords**. If a user reuses the same password across two services and one is breached, the leaked credentials can pass the password check on the very first attempt at the second service.

### Two Other Scenarios to Distinguish

- **Offline password cracking:** after obtaining a copy of hashed passwords or equivalent secrets, an attacker can test guesses **outside the login system**. Rate limiting on the login page **cannot stop offline cracking**; secure storage and proper password hashing algorithms are the primary defense. MFA can reduce the chance of logging in with a recovered password, but it does not protect data exfiltrated from storage.
- **Second-factor guessing (OTP guessing):** if a verifier allows unlimited OTP attempts, the second factor can also be attacked. Therefore MFA must protect **the secondary verification step**, not just the password step.

These attack patterns can combine in a single incident. They are **threat patterns for analysis**, not labels you can assign with certainty from a single IP address or login error.

## 2. Why Is Credential Stuffing Especially Dangerous?

Users often have many accounts and sometimes reuse the same password. When another service suffers a breach, leaked credential lists can be tested against a service that was never breached itself.

```mermaid
flowchart LR
    A["Account on service A<br/>has credentials leaked"] --> B["Attacker obtains<br/>identifier + password pair"]
    B --> C["Attempts login to service B"]
    C --> D{"Does password match?"}
    D -->|No| E["Login denied"]
    D -->|Yes| F{"Independent and valid<br/>authentication factor?"}
    F -->|No| G["Blocked at MFA step"]
    F -->|Yes / bypassed| H["Risk of session takeover"]
    H --> I["Access data / change config / abuse account"]
```

Service B may never have leaked its password database. **The source of risk lies in password reuse** and the system treating a password alone as sufficient proof to issue a session.

### Assets to Protect

In a threat model, protect not only "passwords" but also:

- **Accounts and identities:** preventing someone else from impersonating the user.
- **Login sessions:** session cookies, access tokens, refresh tokens, and renewal mechanisms.
- **MFA factors:** TOTP seeds, security keys, authenticators, enrollment data, and recovery codes.
- **High-value data/actions:** personal info, finances, admin rights, changing phone numbers, payout destinations, or data exports.
- **Detection and recovery systems:** audit logs, session revocation capability, alerts, and user support workflows.

A model focused only on wrong-password rates will **miss** a dangerous case: a leaked password is entered **correctly on the first try**, and the attacker then seeks to bypass MFA or hijack an active session.

## 3. Threat Modeling Across Trust Boundaries

A typical login flow involves the user, client, authentication service, credential store, MFA verifier, session system, and application resources.

```mermaid
flowchart TD
    U["User and device"] --> C["Browser / application"]
    C --> L["Login service"]
    L <--> P["Hashed password store<br/>and account state"]
    L --> R["Policy / risk evaluation"]
    R --> V["MFA verifier"]
    V <--> A["User's authenticator"]
    V --> S["Session creation / upgrade service"]
    S --> B["Application resources and APIs"]
    L --> T["Security events"]
    V --> T
    S --> T
    X["Leaked credential source"] -. "Attempts credential reuse" .-> C
```

### Critical Boundaries

| Boundary | What the System Must Verify | Typical Mistake |
| --- | --- | --- |
| **Client → Login Service** | Is input valid, is attempt rate anomalous, is transport secure? | Trusting client claims that CAPTCHA or MFA passed. |
| **Login Service → Credential Store** | Is password compared safely; is stored data protected? | Storing plaintext passwords or using fast, unsuitable hashes. |
| **Login Service → MFA Verifier** | Right account, right transaction, and active method? | Allowing MFA to be skipped by modifying the request. |
| **Verifier → Session Service** | Is proof verified, still valid, and not replayed? | Issuing a full session right after password verification alone. |
| **Session → Business APIs** | Does the session have sufficient privileges and auth level? | Allowing MFA/email changes or funds transfers on an aged session. |
| **Recovery/Helpdesk → Account** | Does recovery prove true identity and remain controlled? | Using recovery far weaker than MFA and granting account takeover. |

**Attackers can control the client and outbound data.** Therefore, an "MFA succeeded" outcome must be confirmed by a **trusted verifier/IdP**, bound to the exact account and session, never based on a client-supplied parameter.

### Assumptions to State Explicitly

A useful model states clearly: whether the service uses direct login or a centralized IdP; whether MFA is mandatory for all accounts or only admins; which factor types are in use; how long sessions last; whether "remember device" exists; whether email/SMS recovery is enabled; and whether legacy APIs or protocols bypass the login policy.

If an assumption is unknown, mark it as **unverified** rather than assuming protection exists by default.

## 4. Path of an Account Takeover

It can be described in the following phases:

1. **Obtaining credentials:** password is guessed, leaked from another service, or stolen via phishing/malware.
2. **Reaching the login gate:** attacker tests authentication via website, API, or supported protocols.
3. **Passing the password step:** the system confirms the credential pair matches.
4. **Meeting the next defense layer:** MFA, risk evaluation, device checks, or reauthentication demands.
5. **Seeking remaining exploitation paths:** tricking the user into giving an OTP, causing push fatigue, abusing weak recovery, or using stolen sessions/tokens.
6. **Takeover and persistence:** creating a session, changing MFA devices, changing recovery addresses, minting tokens, or performing unauthorized actions.
7. **Detection/response:** system detects anomalies, blocks actions, revokes sessions/credentials, and notifies the user.

**MFA mainly creates friction at phase 4**, yet the system must still defend **phases 5–7**. For instance, an attacker cannot compute codes from a TOTP seed, but can trick the user into entering a live code on a fake site and relay it immediately if phishing defenses are absent.

### Analytical Attack Tree

```mermaid
flowchart TD
    G["Goal: account takeover"] --> P["Log in with credentials"]
    G --> S["Hijack authenticated session"]
    G --> R["Abuse recovery"]
    P --> P1["Guess password"]
    P --> P2["Reuse leaked password"]
    P --> P3["Try common passwords across many accounts"]
    P1 --> M{"Valid MFA required?"}
    P2 --> M
    P3 --> M
    M -->|Yes| STOP["Blocked without second proof"]
    M -->|Yes but phished / weak fallback| BYPASS["Risk of bypassing defense layer"]
    M -->|No| ACCESS["Risk of session issuance"]
    S --> ACCESS
    R --> ACCESS
```

This is a **qualitative attack tree** to identify paths needing controls. Do not use it to infer exact attack probabilities or absolute security levels.

## 5. What MFA Helps With and What It Does Not

**Core value:** even if a password has been guessed or reused from a breach, the verifier still demands **proof of possession or an independent factor** before issuing a protected session. This substantially reduces the impact of a compromised password.

| Scenario | How MFA Changes Risk | Limits to Remember |
| --- | --- | --- |
| Password guessed | Attacker still has to pass another factor. | If MFA is optional or disabled on a login path, that path remains exposed. |
| Credential stuffing with matching pair | Most leaked credentials are no longer enough to mint a full session. | Phishing, session theft, push fatigue, recovery, or poorly isolated factors remain risks. |
| Password spraying succeeds on one account | MFA reduces the likelihood of turning a valid password into access. | Still must detect broad spraying and protect users without MFA. |
| OTP guessing | Verifier must limit attempts, block replay, and maintain transaction binding. | Short codes can be guessed if unlimited tries are allowed. |
| Attacker hijacks session **after** MFA | Login-time MFA **does not protect** an already stolen session. | Need session security, revocation, and reauthentication for sensitive actions. |
| Unverified helpdesk MFA reset | MFA can be bypassed via the recovery path. | Need identity verification, auditing, and risk-based approvals. |

### Not All MFA Methods Offer Equal Protection

- **Properly configured FIDO2/WebAuthn or passkeys:** use public-key cryptography and bind to RP ID/origin, providing **phishing resistance**. Under a policy requiring user verification, one authenticator can satisfy multiple factors in a single gesture.
- **TOTP in an authenticator app:** improves security over passwords alone, but **can be phished in real time**; requires keeping seeds secret, rate-limiting attempts, and blocking replay.
- **Push approval:** convenient, but carries risks of **push fatigue** or accidental approval. Number matching and context display reduce risk, though they do not provide strong phishing resistance like WebAuthn.
- **SMS/voice OTP:** relies on phone numbers/telecom carriers and carries risks of SIM swap, forwarding, and phishing; should not be the primary choice for high-assurance systems when stronger alternatives exist.
- **Recovery codes:** serve recovery when an authenticator is lost, must be single-use and protected; cannot be treated as an "unverified exception."

**Having two screens does not automatically make MFA.** Two passwords, or a password plus a security question, still belong to the same *knowledge* category. Factor independence and verifier enforcement are what matter.

## 6. Defense in Depth: Do Not Shift All Responsibility onto MFA

A system aiming to stop password guessing and credential stuffing needs defenses **before, during, and after** login.

### 6.1. Before Login: Reducing the Value of Leaked Passwords

- Encourage **unique passwords per service**, allowing password managers and long memorable passphrases.
- Enforce policies that **block common, easily guessed, or breached passwords** at creation/change using trustworthy breach checks.
- Store passwords using a dedicated password-hashing function with a **unique salt** and strong parameters (such as Argon2id where appropriate), managing any pepper separately.
- Never store plaintext passwords, and never use fast general-purpose hashes like bare SHA-256 for login passwords.
- Consider **passwordless passkey login** to reduce reliance on reusable passwords while still protecting passkey enrollment and recovery.

**Distinguish online vs. offline:** login rate limiting defends against online guessing; strong password hashing raises the cost of offline cracking if the hash store is stolen. Both protect different boundaries.

### 6.2. During Login: Limiting Abuse Without Mass Lockouts

| Control | Value | Pitfalls to Avoid |
| --- | --- | --- |
| **Per-account rate limiting** | Stops continuous guessing against one account. | Long hard lockouts alone make it easy to cause denial of service for legitimate users. |
| **Source/device/network limits** | Detects bots and anomalous guessing clusters. | Blocking strictly by IP can harm users behind NAT, corporate networks, or mobile carriers. |
| **Breadth-based limits** | Spots a source or cluster generating failures across many accounts. | Watching only per-account failure counts misses password spraying. |
| **Adaptive challenges** | Increases scrutiny on risky signals while minimizing friction for normal users. | CAPTCHA is not a standalone anti-bot layer; bots or solving services can bypass it. |
| **Policy-mandated MFA** | A valid password alone cannot mint a session. | Do not leave APIs, legacy logins, or recovery as bypass paths. |
| **Consistent error messages** | Reduces ability to infer whether an account exists. | Returning different messages/timings or separate endpoints leaks enumeration. |
| **Channel and session protection** | TLS, session-fixation defense, cookie/token policies, CSRF controls. | Assuming MFA compensates for insecure sessions or tokens. |

There is no **universal retry threshold for every organization**. Thresholds must reflect risk, legitimate login volume, MFA method, lockout abuse potential, and monitoring results. For OTP codes with a small value space, **rate limiting at the verifier is essential** and must not be skipped just because the password step is rate-limited.

### 6.3. After Login: Preventing Takeover from Causing Prolonged Harm

- Issue a full session **only after authentication policy is satisfied**; a "password verified, awaiting MFA" state must have tightly restricted privileges.
- Enforce separate **authorization**: passing MFA does not grant administrative access.
- Require **reauthentication/step-up** when adding MFA devices, changing recovery channels, modifying credentials, or executing sensitive transactions.
- Detect anomalous logins and actions: device changes, new token requests, email/phone edits, or bulk data exports.
- Support **revoking sessions, tokens, and authenticators**, security notifications, and a "this wasn't me" reporting mechanism.

## 7. Measuring MFA Effectiveness Through Security Invariants

Instead of measuring only the percentage of users with MFA enabled, verify **what must never be allowed to happen**.

### Design Invariants

1. **Correct password without completed MFA** → no access to resources requiring MFA.
2. **Wrong, expired, or already-used OTP** → cannot complete authentication.
3. **MFA challenge for session A** → cannot complete session B.
4. **Revoked authenticator** → cannot be accepted by the verifier in a new transaction.
5. **Skipping the MFA screen by altering requests** → server still refuses to issue a full session.
6. **Alternate/legacy login path** → never silently grants weaker-assurance access.
7. **Recovery or changing MFA** → requires appropriate identity verification/step-up and writes an audit record.
8. **Invalidated token/session** → cannot continue accessing resources under revocation policy.
9. **WebAuthn assertion with wrong RP ID/origin/challenge** → rejected.
10. **User lacks resource authorization** → still denied even after MFA succeeds.

### Expressing the Login Policy

```text
Start login request
  |
  +-- Verify identity and password or primary authenticator
  |     |
  |     +-- Fail --> Deny + rate limit + minimal audit
  |     |
  |     +-- Pass --> Determine required authentication policy
  |                      |
  |                      +-- MFA required -->
  |                      |       Generate challenge bound to account/session
  |                      |       Verify at MFA verifier
  |                      |       Prevent expiry, replay, guessing
  |                      |       Proceed only if genuinely satisfied
  |                      |
  |                      +-- Required assurance satisfied -->
  |                              Issue secure session
  |                              Enforce resource authorization
  |
  +-- Any failure branch --> Never issue full session
```

This is a **policy flow**, not implementation code. It must be verified server-side and across every supported login protocol and portal.

## 8. Signals for Detecting Password Guessing and Credential Stuffing

A system that counts only **total failed logins** may not distinguish user typos from an attack. Collect signals sufficient for **correlation** while protecting privacy and minimizing false positives.

| Signal | What It May Indicate | Interpretation Warning |
| --- | --- | --- |
| Many failures on **one account** | Password guessing or forgotten password. | Do not conclude attack automatically without context. |
| Many accounts tried from one source/cluster | Password spraying or credential stuffing. | Proxies, NAT, schools, or companies can share IPs. |
| Many **valid passwords followed by MFA failures** | Possible leaked passwords, phishing, or user MFA issues. | Do not assume every MFA failure is an attack; inspect push requests, device, and history. |
| Sessions arriving from new devices/modes | Behavior shift or account takeover. | Travel, new phones, and mobile networks create legitimate variation. |
| Spike in rejected push prompts | Push fatigue or unwanted prompts reaching users. | Correlate with account, timing, and context. |
| Spike in MFA resets/email changes right after login | Risk of attacker establishing persistence. | Could be a legitimate device-migration wave; require risk-based approval. |
| Systematic failed OTP attempts | Second-factor guessing or clock drift. | Never log actual OTP values for analysis. |
| Failures rising when an alternate login path is active | Potential policy bypass on a separate path. | Audit configurations and logs per endpoint/protocol. |

### Recommended Event Structure

Authentication logs should contain:

- Timestamp, **request/transaction ID**, minimized account identifier, and stage-by-stage outcome.
- Method requested/used (e.g., password, WebAuthn, TOTP) **without storing raw proof values**.
- Access source and risk signals at a level compliant with privacy policy.
- Standardized reason codes: `PRIMARY_FAILED`, `MFA_REQUIRED`, `MFA_FAILED`, `MFA_VERIFIED`, `RATE_LIMITED`, `SESSION_REVOKED`.
- Login path/IdP and policy info to trace misconfigurations.

Never log **passwords, OTP codes, TOTP seeds, recovery codes, private keys, session tokens, cookies, or raw biometrics**. Only authorized personnel should view events, with proper retention periods and data-handling workflows.

### Never Conclude from a Single Signal

"Many errors from one IP" is **not enough** to call it credential stuffing. "One valid password followed by a failed MFA" is **not enough** to conclude credentials leaked. Detection models must combine dimensions: account count, frequency, outcome distribution, device context, historical changes, and corroborated breach alerts.

## 9. Practice Triage Scenarios

### Scenario A — One User Enters Wrong Password Repeatedly

**Observation:** one account enters consecutive wrong passwords within a short span from a familiar device.

**Possibilities:** forgotten password or password guessing. **Insufficient evidence** to determine intent.

**Appropriate controls:** rate limits balancing lockout risk, anomaly alerts, safe recovery options, and checking if other sources are testing the same account.

**Role of MFA:** if the password is later guessed, mandatory MFA remains a barrier against session issuance. However, account lockout must not be designed in a way that lets outsiders easily cause DoS.

### Scenario B — Many Accounts Tried, Some Passwords Succeed

**Observation:** multiple accounts see auth attempts from unfamiliar sources; some pass the password check but fail MFA.

**Possibilities:** consistent with **credential stuffing** if corroborating evidence shows reused credential pairs, though logs alone cannot prove the breach source.

**Appropriate controls:** multi-dimensional bot defense, mandatory MFA, safe checks against breached password datasets, alerts to at-risk users, and monitoring shifts toward recovery or other login portals.

**Role of MFA:** prevents many valid passwords from becoming full sessions while generating signals of potentially compromised credentials.

### Scenario C — Few Failures per Account Across a Very Large Number of Accounts

**Observation:** failure count per account is low, yet many identifiers are tested in a similar pattern during the same window.

**Possibilities:** indicators of **password spraying**.

**Appropriate controls:** breadth-based monitoring across accounts and sources, policies blocking weak/common passwords, MFA, and centralized IdP evaluation.

**Mistake to avoid:** setting lockout thresholds solely on **per-account** failures and concluding no attack occurred because no single account crossed the threshold.

### Scenario D — User Repeatedly Receives Unexpected Push Prompts

**Observation:** the user is not logging in yet receives multiple approval prompts from their MFA app.

**Possibilities:** primary credentials may be compromised or a buggy flow is triggering pushes. Do not infer specifics without investigation.

**Response:** user **does not approve** the prompts and reports via official channels; the system throttles requests, closes related transactions, analyzes the source, and requires credential rotation as needed.

**Role of MFA:** push has value only when the user understands the prompt and the verifier binds the response to a specific transaction. Number matching/context display helps reduce accidental taps, though it does not replace phishing protection.

### Scenario E — MFA Is Enabled Yet the Attacker Still Got In

**Observation:** unauthorized session exists even though the account has MFA configured.

**Hypotheses to test:**

- Was the session or token stolen **after** a legitimate login?
- Does a legacy login path or API exist without MFA?
- Did recovery/helpdesk allow replacing an authenticator via weaker checks?
- Was the user phished for a TOTP code or tricked into approving a push?
- Did the system trust a client-supplied "MFA passed" flag?
- Did sessions issued before MFA was enabled retain full access?

**Lesson:** the right question is not "is MFA enabled?" but **"On which path, when, and with what evidence does the system grant access?"**

## 10. Incident Response for Suspected Credential Stuffing or Password Guessing

When an anomalous login campaign is detected, respond proportionally to risk rather than locking accounts en masse from a single IP:

1. **Validate signals:** correlate account count, attempt count, primary/MFA outcomes, sources, and normal baselines; rule out major integration errors or user outages.
2. **Determine scope:** accounts whose passwords were confirmed valid, suspicious sessions, privileged accounts, and targeted services.
3. **Contain damage:** apply throttling/rate limits/challenges per policy; consider pausing high-risk sessions or requests.
4. **Protect genuinely affected accounts:** require password resets where exposure is evidenced, inspect/revoke anomalous sessions and tokens, and re-secure MFA/recovery.
5. **Communicate usefully:** instruct users to verify activity, reject unsolicited pushes, and use official support channels; avoid alarming messages or exposing account existence.
6. **Inspect bypass paths:** APIs/legacy auth, remembered devices, MFA resets, helpdesk, and pre-MFA sessions.
7. **Preserve evidence properly:** events with timestamps, request IDs, and minimal metadata—never storing plaintext passwords/OTPs.
8. **Recover and improve:** tune policies, run regression tests, monitor legitimate user impact, and conduct post-incident review.

### When Must a Password Change Be Required?

Not every failed password attempt proves compromise. **Forcing mass password resets** can spike support tickets, create fresh phishing opportunities, and push users toward weaker passwords. Prioritize evidence-based action: corroborated leaked credential pairs, unauthorized logins, anomalous sessions, or confirmed investigation findings.

When forcing a password change, **revoke or evaluate active sessions/tokens**, since changing a password **does not always invalidate existing sessions automatically**. If second-factor compromise is suspected, remediate authenticators and recovery channels as well.

## 11. Measuring Defensive Effectiveness

Blocked attempt counts do not mean the system is safe, as attackers may simply pivot to another path. Measure across multiple dimensions:

| Metric | Question Answered | Interpretation Warning |
| --- | --- | --- |
| % of accounts enforcing MFA | How many accounts fall under protection? | "Enrolled" does not guarantee MFA is enforced on every login path. |
| % using phishing-resistant methods | How many users have policy-compliant WebAuthn/FIDO2? | Do not lump all OTP/push methods into one assurance tier. |
| Primary success with MFA failure | How many sessions had valid passwords blocked? | Distinguish attacks from broken devices/codes. |
| Accounts with anomalous logins | Breadth of the event | Do not count requests or IPs alone. |
| Confirmed account takeovers | How many actual takeovers occurred? | Requires consistent definition and confirmation workflow. |
| MFA reset/recovery rate | Is abuse shifting after passwords are blocked? | Legitimate recovery also generates traffic. |
| False lockouts and login latency | Are new controls harming valid users? | Overly aggressive defense can cause indirect DoS. |
| Time to detect/revoke | Is post-incident damage minimized? | Measure until risky sessions/tokens are genuinely invalidated. |

Set thresholds before evaluating, test on staging or controlled rollouts, and watch users with accessibility or special support needs. **Never sacrifice legitimate access availability just to inflate bot-blocking metrics.**

## 12. Threat Model Assessment Checklist

- [ ] Distinguished **password guessing**, **credential stuffing**, **password spraying**, and **offline password cracking**.
- [ ] Identified assets to protect: accounts, sessions, authenticators, recovery, and sensitive actions.
- [ ] Documented login paths via website, APIs, IdP, legacy protocols, and remember-device features.
- [ ] Never issues a full session when password passes but MFA policy is incomplete.
- [ ] MFA verification checks exact account/session/challenge, expiry, anti-replay, and retry limits.
- [ ] No MFA bypass exists via client flags, weak resets, or unmanaged exception accounts.
- [ ] Prioritizes **phishing-resistant** methods for high-risk accounts where feasible.
- [ ] Considered TOTP phishing, push fatigue, SMS/SIM swap, session theft, and recovery abuse.
- [ ] Rate limits across **multiple dimensions**, not just single-account lockouts or IP blocks.
- [ ] Checks for common/breached passwords on password set and uses appropriate password hashing.
- [ ] Logs login/MFA/recovery events sufficiently for investigation without storing passwords, OTPs, seeds, or tokens.
- [ ] Tested wrong inputs, expired codes, replay, cross-session challenges, and alternate login paths.
- [ ] Has mechanisms to revoke sessions/tokens/authenticators and respond to unauthorized logins.
- [ ] Audited MFA reset policies, recovery, and support permissions as high-risk authentication paths.
- [ ] Measured false lockout rates, blocking effectiveness, and user experience impact.
- [ ] Security conclusions are grounded in **actual access-granting paths**, not merely MFA enrollment status.

**Conclusion:** password guessing searches for a single right password, credential stuffing exploits **leaked and reused credentials**, and password spraying tests common passwords across many accounts. MFA greatly reduces the chance that a compromised password turns into a valid access session, especially when **enforced in the right places** with phishing-resistant methods. Still, systems must protect password storage, login rate limits, verifiers, sessions, recovery, and alternate login paths. A good threat model does not merely ask "Is MFA turned on?" but asks **"Along which paths can an attacker move from a leaked password to access, and how is every path controlled?"**

### References

- [OWASP – Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html)
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP – Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [NIST SP 800-63B – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [MITRE ATT&CK – Brute Force (T1110) and sub-techniques](https://attack.mitre.org/techniques/T1110/)
- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/)

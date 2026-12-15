# TOTP in MFA: Mechanism, Enrollment, Verification, and Identity Lifecycle Management

**TOTP** (*Time-based One-Time Password*) is a mechanism for generating **time-based one-time authentication codes** from a secret key shared between an authenticator app and a verification server. Users typically see a six-digit code in the authenticator app and enter that code when logging in. The code automatically changes over short time intervals, commonly 30 seconds. TOTP is specified in **RFC 6238** and builds on the **HOTP** mechanism of RFC 4226.

In the **MFA** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`, TOTP is viewed as an **authentication method with its own lifecycle**: enrolling for the right principal, securely storing the secret key, using and verifying codes, replacing or recovering upon device loss, and disabling when employees change roles or leave the organization under the **Joiner–Mover–Leaver (JML)** model. TOTP must integrate with the Identity Provider (**IdP**), SSO, RBAC/ABAC policies, SCIM, and auditing systems so that a valid authentication does not become out-of-scope access.

After this lesson, you will be able to explain how TOTP is computed, distinguish TOTP from SMS OTP and passkeys, design secure enrollment and verifiers, handle clock drift and brute-force attempts, analyze phishing/replay, build recovery options, and revoke MFA across the entire identity lifecycle.

## 1. What is TOTP and what role does it play in MFA?

**Multi-Factor Authentication (MFA)** requires two or more factors from **different categories**, typically:

- **Something you know:** A password or a memorized secret.
- **Something you have:** An authenticator app holding a TOTP secret, a hardware security key, or an appropriate authentication device.
- **Something you are:** Biometric traits, e.g., device-level biometric verification, depending on the authentication method's mechanism.

In the common **password + TOTP** model, the password is the knowledge factor, while **control of the authenticator holding the TOTP key** serves as the possession factor. A TOTP code is **not a second password to memorize**, even though interfaces sometimes call it a "verification code." Entering two different passwords **does not automatically create MFA** because they belong to the same knowledge category.

For example: an employee logs into the corporate portal using a username and password. The IdP verifies those two items, then prompts for a TOTP code from the enrolled authenticator app. If the code is valid within the time window and policy, the IdP can complete the authentication step. Afterward, the application must still check **which features and data the person is permitted to access**; TOTP does not replace RBAC/ABAC.

| Method | Characteristics | Limitations to understand |
|---|---|---|
| **TOTP in authenticator** | Generates codes on device from a secret key and time; typically works offline | Users can be tricked into entering codes on fake pages; secret keys can be copied |
| **HOTP** | Counter-based codes instead of time-based | Requires managing counter sync and acceptance windows |
| **SMS OTP** | Codes sent over cellular networks | Depends on phone numbers and telecom carriers; carries SIM-swap and message-interception risks |
| **Push approval** | User responds to a prompt inside an app | Carries push-fatigue or accidental-approval risks without proper binding |
| **FIDO2/WebAuthn/passkey** | Uses public-key cryptography and origin binding to the website | Can provide stronger phishing-resistant authentication than TOTP; still requires enrollment and recovery management |

**TOTP is not a phishing-resistant MFA method**: codes can be relayed instantaneously by an attacker from a fake site to the real site within their validity window. For privileged accounts, sensitive data, or high-risk systems, phishing-resistant methods such as FIDO2/WebAuthn should be evaluated instead of assuming "any MFA protects equally."

## 2. How does TOTP differ from passwords and access tokens?

A **TOTP secret** is a symmetric key shared between the authenticator and the verification component. The six-digit code is the computed output from that key at a point in time, not the key itself. An observer who learns **one code** does not directly learn the secret key; however, they can still **use the code within its validity window** to log in or relay it via phishing.

| Component | Typical location | Purpose |
|---|---|---|
| **TOTP secret** | Authenticator device and protected verification store | Basis for both sides to compute matching time-based codes |
| **TOTP code** | Briefly displayed on device; entered by user at IdP | Proves key control during the corresponding time window |
| **Password** | Memorized by user; server holds secure verifier | Independent password-based authentication factor |
| **Session / cookie / access token** | Browser, app, or session system post-authentication | Represents an established session or granted authorization |
| **Role / entitlement** | IAM, IdP, and/or target application | Defines specific business permissions |

When a TOTP code expires, it **does not automatically expire an already-issued SSO session**. If a user's role is revoked, TOTP codes can still be generated on the device, yet the application must deny operations that are no longer allowed. When an employee leaves, disabling their account and related permissions matters more than merely deleting the authenticator app on a phone.

## 3. Code computation principles per RFC 6238

TOTP applies the HOTP function using a time-derived counter. Let:

- **K:** Shared secret key; must be sufficiently random and protected.
- **T0:** Epoch reference timestamp (typically Unix epoch).
- **X:** Duration of one time step, e.g., 30 seconds.
- **UnixTime:** Seconds elapsed since the Unix epoch at computation time.
- **C:** Time-step counter.

We have:

\[
C = \left\lfloor \frac{\mathrm{UnixTime} - T_0}{X} \right\rfloor,
\qquad \mathrm{TOTP}(K,t) = \mathrm{HOTP}(K,C).
\]

HOTP computes a code from the **HMAC** of key K with counter representation C, then performs *dynamic truncation* and takes the result modulo the desired number of digits. RFC 6238 allows HMAC-SHA-1, HMAC-SHA-256, and HMAC-SHA-512 variants when both sides agree; in many compatible apps, the common default is HMAC-SHA-1 with 6 digits and a 30-second step. **TOTP using HMAC-SHA-1 does not mean the server may store user passwords with SHA-1**: these are two completely different cryptographic purposes.

Example with `T0=0` and `X=30`:

| UnixTime (seconds) | Counter C | Meaning |
|---|---:|---|
| 0–29 | 0 | Same code is computed for this step |
| 30–59 | 1 | Upon reaching second 30, the code changes |
| 60–89 | 2 | Next time step |
| 90–119 | 3 | Every 30 seconds brings a new step |

**The code is not a simple countdown.** It is the output of a cryptographic function depending on **the secret key and the counter**. Two accounts with different secrets produce different codes even while using the exact same clock. Because codes are typically only 6 digits (one million possibilities), **server-side attempt rate limiting is mandatory by design**, as one cannot rely solely on algorithm secrecy.

### Pseudocode for generating a TOTP code

```text
generateTotp(secret, unixSeconds, timeStepSeconds, digits, algorithm):
    counter = floor((unixSeconds - T0) / timeStepSeconds)
    mac = HMAC(algorithm, secret, encodeUint64BigEndian(counter))
    offset = lastByte(mac) AND 0x0F
    value = dynamicTruncate31Bits(mac, offset)
    number = value MOD (10 ^ digits)
    return leftPadWithZeros(number, digits)
```

This is **conceptual pseudocode**, not a production library implementation. Both sides must agree on the secret, algorithm, digit count, time step, and T0. Use a TOTP library tested against standard test vectors rather than rolling custom HMAC/truncation operations for production.

## 4. Enrollment: enrolling TOTP for the right identity

Enrollment binds **a specific authenticator to the right user at the IdP**. If an attacker can enroll their own secret onto a victim's account, MFA not only fails to protect the account but can also help the attacker maintain persistent access.

```mermaid
sequenceDiagram
    participant U as User
    participant IdP as IdP / IAM
    participant A as Authenticator
    U->>IdP: Log in and request TOTP enrollment
    IdP->>IdP: Verify identity and require re-authentication
    IdP->>IdP: Generate random secret, create PENDING record
    IdP-->>U: Display QR or secret via protected channel
    U->>A: Scan QR / enter secret
    A-->>U: Display current TOTP code
    U->>IdP: Enter confirmation code
    IdP->>IdP: Verify code, bind to right user/device
    IdP-->>U: Activate method and notify
```

Required steps:

1. **Confirm the principal:** The user is authenticated to the right account. For adding/replacing MFA, require *reauthentication* or an already-enrolled method of appropriate assurance; avoid trusting only an old session that could be hijacked.
2. **Generate a cryptographically strong secret:** Use a secure random source, with a unique secret per enrollment. Never derive from username, birthdate, employee ID, or fixed strings.
3. **Deliver the secret over a protected interface:** Display the QR or manual-entry key to the verified user over TLS, avoiding unintended caching/logging/referrers.
4. **Verify possession before activation:** Require a valid TOTP code from the new authenticator. Never activate immediately when the QR is displayed, as that does not yet prove the device holds the secret.
5. **Track explicit states:** Transition from `PENDING` to `ACTIVE` upon successful verification; set an expiration on incomplete enrollment records.
6. **Notify and audit:** Log the addition or replacement of the method, send a security notification, and provide a reporting channel if the user did not perform it.

### QR codes and `otpauth://` URIs

Many authenticators support representing TOTP configuration as a URI to generate a QR code. **Hypothetical example—never use as a real secret**:

```text
otpauth://totp/ExampleCompany:an.nguyen%40example.com
  ?secret=JBSWY3DPEHPK3PXP
  &issuer=ExampleCompany
  &algorithm=SHA1
  &digits=6
  &period=30
```

In actual transmission, the URI is **a single continuous string** without line breaks or spaces as formatted above. The short sample secret only illustrates structure and **must never be used for real accounts**. The `secret` field holds the Base32 secret key; `issuer` and the label only help distinguish accounts and **do not replace identity verification**.

**A QR code is a container for the secret.** Anyone photographing the QR code can copy the key into their own authenticator and generate valid future codes. Therefore:

- Never put TOTP QR codes into support tickets, public emails, screenshots, or onboarding documents.
- Never store URIs containing secrets in query logs, analytics tools, app histories, or unprotected messages.
- Restrict re-displaying the secret after enrollment completes; if exposure is suspected, **replace the factor with a new secret**, do not merely rename it.
- If manual entry is needed for accessibility, use a protected flow with controls equivalent to the QR flow.

## 5. Storing TOTP keys at the IdP and on devices

Unlike password verifiers, **the TOTP verification server needs to use the symmetric key K to compute HMAC**. Thus, TOTP secrets cannot be stored **solely as one-way password hashes** while still verifying codes in the standard way. The platform must store or retrieve secrets in a protected manner—such as encryption at rest with separate key management, a key/secret manager service, or appropriate HSM capabilities.

| Component | Management requirement |
|---|---|
| **Secret generation** | Use cryptographic randomness; unique per factor/account; length meets algorithm and policy requirements |
| **Server-side storage** | Encrypt or protect via an appropriate key management system; restrict read access and sensitive operations |
| **Authenticator storage** | Use device/app protection mechanisms; user must retain control of the device |
| **Authenticator sync or backup** | Understand whether the app can export/sync secrets to other devices and evaluate against risk policy |
| **Logs and monitoring** | Never put real secrets, QR codes, provisioning URIs, or TOTP codes into routine logs |
| **Backup/restore** | Protect secret backups and restore permissions; test restoration under controls |
| **Deletion/rotation** | Revoke old factors per lifecycle status; block old secrets after replacement |

An authenticator device can be lost, infected with malware, or have secrets copied via backup/export features. **TOTP is a factor based on a copyable secret**, lacking hardware non-exportability guarantees provided by certain dedicated security-key methods. Assurance must be evaluated per account group, and TOTP must not be misrecorded as proof that a specific physical device cannot be cloned.

## 6. Verifier: verifying valid codes, resisting guessing, and preventing reuse

A TOTP code is not valid merely because it has six digits. The verifier must:

1. Identify the **account and ACTIVE factor** previously enrolled; never accept the secret from the client at login.
2. Determine **time step**, algorithm, digit count, and epoch T0 from trusted factor configuration.
3. Compute codes within the policy-defined **acceptance window**, accounting for clock drift.
4. Compare results safely via an appropriate verification library.
5. Enforce **rate limiting, retry caps, monitoring, and anti-enumeration** per user, IP/context, and method.
6. **Never accept the same successfully used step/code again** within the replay-protection scope of the session/operation.
7. Establish or elevate the session only after all password, MFA, and risk policy requirements are satisfied.

### 6.1. Clock drift

Both the authenticator and IdP rely on time; if clocks drift, a valid code on the phone may be rejected by the server. Some verifiers check the current step plus a few adjacent steps (such as one step before/after) to reduce errors around step boundaries. However, **widening the window increases the number of simultaneously valid codes and expands the guessing surface**, so both window size and attempt count must be bounded.

For example, with `X=30` seconds, the server has current counter `100`. A configuration might test `99, 100, 101`; this is only an example, **not a mandatory default configuration**. If a phone is off by many minutes, fixing the device clock and IdP time source is better than continuously widening the acceptance window.

Timestamps must rely on a trusted clock and accurate time conventions. Display timezones **do not alter UnixTime**; issues usually stem from wrong physical clocks or improper time sync, not from the user being in another country.

### 6.2. Replay: a still-valid time step does not allow multiple uses

Within a single 30-second step, the authenticator normally displays **the same code**. If the verifier accepts unlimited uses of that code within its valid window, an observer or attacker can reuse a captured code. The verifier must track **accepted counters or verification timestamps** per factor and handle concurrent requests safely.

Pseudocode example:

```text
verifyTotp(userId, factorId, submittedCode, serverTime):
    factor = loadActiveFactor(userId, factorId)
    if factor is missing or account is not allowed to authenticate:
        return GENERIC_DENY

    enforceRateLimit(userId, factorId, requestContext)
    candidates = countersInApprovedTimeWindow(serverTime, factor.period)

    for counter in candidates:
        expected = trustedTotpLibrary.generate(factor.secret, counter)
        if secureCompare(expected, submittedCode):
            atomically:
                if counter already accepted for this factor:
                    return GENERIC_DENY
                recordAcceptedCounter(factorId, counter)
            auditSafeSuccess(userId, factorId)
            return ACCEPT

    auditSafeFailureWithoutCode(userId, factorId)
    return GENERIC_DENY
```

This is **conceptual pseudocode**, not a complete code sample. Real implementations must address counter ordering across adjacent steps, multiple verification servers, concurrent requests, legitimate retries, and anti-replay state persistence. Checking and updating the counter should be atomic/consistent in distributed systems. Never log secrets or `submittedCode`.

### 6.3. Why is rate limiting important?

A six-digit code has $10^6$ possibilities. If a verifier accepts three time steps simultaneously, there are roughly three valid codes in that window, though guessing success also depends on policy and checks. **Never allow attackers to test an unlimited number of codes.** Controls must restrict repeated attempts and detect anomalous activity, while avoiding global lockouts that can easily be abused to cause denial of service to legitimate users.

### 6.4. A valid code does not mean a valid business request

If an employee enters a valid TOTP code, the IdP only gains authentication evidence at that moment. Whether the user may approve a payment or access customer data still depends on RBAC/ABAC, business policies, and other factors. For especially sensitive transactions, **step-up authentication** may require fresh authentication or a stronger method, whereas re-entering the same TOTP **does not turn it into phishing-resistant authentication**.

## 7. Major threats to TOTP

| Threat | How it happens | Defense measures |
|---|---|---|
| **Code-relay phishing** | Fake site captures password and TOTP and logs into the real site immediately | Prioritize phishing-resistant FIDO2/WebAuthn for high-risk accounts; training and monitoring |
| **Secret theft** | QR photographed, secret leaked in logs/backups, or stolen by malware | Protect enrollment, encrypt secrets, limit access, rotate factor when compromise is suspected |
| **Online code guessing** | Testing large volumes of 6-digit OTPs | Rate limiting, retry caps, alerts, narrow time windows |
| **In-window replay** | Used code re-submitted before expiration | Track accepted counters and reject reuse |
| **Time drift** | Device or server clock incorrect | Time sync, reasonable verification window, troubleshooting guidance |
| **Recovery hijacking** | Attacker requests MFA reset using easily spoofed details | Commensurate identity verification, controlled approvals, audit, and notifications |
| **Lost device** | User loses phone holding authenticator | Secure backup/recovery, revoke old factor, re-enroll with verification |
| **Residual sessions** | Factor removed, yet an existing SSO or app session stays active | Separate session/token management; revoke per policy and target capability |
| **Support-workflow MFA fatigue** | Attacks via repeated support requests or uncontrolled factor additions | Helpdesk anti-abuse controls, reauthentication, and monitoring factor changes |

**TOTP is helpful, yet not a sufficient defense for every risk.** When an attacker controls the browser or operates inside an authenticated session, knowing an OTP is not necessarily required to continue performing actions. Endpoint, session, application, and permission protections remain critical.

## 8. Recovering when a phone is lost or a device changes

This is frequently the weakest link in the TOTP lifecycle. Users may lose phones, swap devices, uninstall the authenticator, or lose access to codes. Systems need a recovery process that is **secure without pushing employees to share codes or secrets with support staff**.

### Options to design in advance

- **Multiple permitted authenticators** if policy and IdP support it, each factor managed individually.
- **Backup recovery codes** issued through a secure flow, scoped and single-use; instruct users to store them separately.
- **Alternative authentication method of appropriate assurance**, such as an enrolled security key, for when the primary device is lost.
- **Helpdesk-assisted recovery** with identity verification, risk-based approval, restricted operator privileges, and full audit trails.

### Process to replace TOTP when the old device is no longer trusted

1. Identify the exact account and verify the requester via a remaining trusted channel/method or an approved recovery workflow.
2. Assess the cause: **routine phone upgrade** differs from **suspected device/secret compromise**.
3. Revoke or disable the old factor per policy; if exposure is suspected, immediately review potentially affected sessions and accounts.
4. Generate an **independent new secret**, deliver it via a protected enrollment channel, and require verification with a new TOTP code.
5. Activate the new factor only after verification succeeds; send notifications and preserve auditable evidence.
6. Verify re-login at the required assurance level, while avoiding automatically granting extra app permissions.

**Never delete all MFA factors simply because someone knows an email address and calls the helpdesk.** For administrative accounts or users with sensitive data access, recovery must be designed so it does not become a far weaker bypass than routine MFA. If backup codes are used, users must protect them like credentials and never send them to others.

### New phone while old factor remains on another device

Some authenticators allow backing up, exporting, or syncing keys. Consequently, enrolling or restoring on a new phone **does not always prove** the old device can no longer generate codes. If you need to completely revoke OTP generation from the old device, **replacing the TOTP secret at the IdP** forces every copy of the old secret to become invalid. Uninstalling the app on the new phone does not erase secrets on other copies.

## 9. TOTP in Joiner–Mover–Leaver

### 9.1. Joiner — enroll the factor before granting sensitive access

Once a new hire is verified in HRIS, IAM can prepare the user in the IdP and require MFA enrollment at a valid time. The Joiner flow must confirm the exact **identityId**, the person enrolling the factor, and account status—not merely check that a QR code was displayed.

**Example:** an employee starts on 01/12. On 28/11, organizational policy may allow them to complete initial security setup on a restricted enrollment channel. Business apps are permitted only from the relationship effective date and after account, role, and MFA all meet requirements. If MFA enrollment is incomplete, do not automatically bypass MFA to hit day one; use support workflows and risk-approved exceptions.

### 9.2. Mover — permission changes do not necessarily require changing TOTP

When an employee transfers departments, IAM must recalculate RBAC/ABAC permissions, groups, and application entitlements. **It is not inherently necessary to revoke a TOTP factor just because a role changed**, provided the account and authentication method remain trustworthy. However, if the new role demands higher assurance, policy may require enrolling a **phishing-resistant method**, security key, or stricter step-up conditions.

For example, a user moves to production administration: TOTP might remain for routine access, while production admin resources require FIDO2/WebAuthn and JIT/PAM access grants. **Having valid TOTP is insufficient** to self-activate new administrative rights. If the user no longer needs an application, IAM must remove permissions at the target rather than merely changing or deleting the factor.

### 9.3. Leaver — block account, factor, sessions, and access paths

When an employee departs, the Leaver process must rely on an authoritative event and effective timestamp:

1. Disable the account or authentication capability at the IdP/directory per policy.
2. Disable or revoke linked TOTP factors and MFA methods when appropriate.
3. Revoke sessions/refresh tokens or terminate active sessions where supported, because **deleting a TOTP secret does not automatically terminate all logged-in sessions**.
4. Deprovision application permissions and accounts via SCIM/APIs or app-owner workflows, including local login paths.
5. Reconcile actual status, tokens, privileged access, and exceptions; record any targets not yet revoked.

A TOTP authenticator on a personal phone may still display codes computed from the old secret; that **does not mean the code is still accepted by the IdP** if the factor has been disabled. Conversely, if an account was disabled at the IdP yet an app holds an independent session, the user might still access through that session. **Leaver reconciliation must verify actual access paths**, not just look at the MFA screen.

### 9.4. Rehire — rehiring requires re-verifying the factor

A person returning to the organization may reuse a username per policy, yet must never have **all old MFA methods, sessions, and permissions** automatically restored solely because the username matches. Verify the identity ID, new employment relationship state, current authentication policy, and whether the user genuinely still controls the old authenticator. Depending on policy, the system may require re-enrollment or rotating the TOTP secret.

## 10. TOTP, IdP/SSO, SCIM, and application permissions

TOTP is typically verified **at the IdP** during SSO login flows. Applications rely on protocol-published authentication results from the IdP while enforcing their own permissions. **SCIM** typically manages accounts and groups/attributes at target apps; **it is not a universal protocol for syncing TOTP seeds across applications**.

```mermaid
sequenceDiagram
    participant U as Employee
    participant IdP as Identity Provider
    participant Auth as TOTP Authenticator
    participant App as Application
    U->>App: Open application
    App->>IdP: Redirect to SSO flow
    IdP->>U: Request credentials per policy
    U->>IdP: Enter password or initial method
    IdP->>U: Request TOTP code
    U->>Auth: View displayed code
    Auth-->>U: Code from secret and device clock
    U->>IdP: Enter code
    IdP->>IdP: Check code, time, replay, rate limit
    IdP-->>App: Login result via SSO protocol
    App->>App: Check account, role, ABAC, and resource
    App-->>U: Allow or deny per actual permissions
```

If an application has a local TOTP mechanism **outside the IdP**, it requires its own factor lifecycle and Leaver process; one cannot assume disabling TOTP at the IdP deletes factors across every app.

### AAL and authentication assurance levels

Using TOTP in an MFA system can meet **certain authentication assurance requirements** depending on the full flow, verification method, paired factors, and policies. One should never claim that "having TOTP achieves every assurance level" or "TOTP is phishing-resistant" without checking specific standard requirements and configuration. One must examine the full picture: **factor enrollment, binding, paired password/MFA, attempt rate limits, recovery, sessions, and auditing**.

## 11. Is TOTP suitable for service accounts?

TOTP is commonly designed for **interactive human users** who must read and enter codes from an authenticator. **Service accounts and workload identities** generally should not force an on-call human to read an OTP and feed it into an automated pipeline: that encourages secret sharing, creates personal dependencies, and breaks operational reliability.

For machine-to-machine authentication, prefer suitable mechanisms such as **workload identity federation, managed identities, certificates/mTLS, OAuth client credentials**, or short-lived credentials per platform capability and policy. Each machine identity needs an owner, least privilege, API scopes, and a credential rotation/revocation plan.

In certain situations where legacy administrative accounts or infrastructure devices mandate TOTP, clear governance is required: never share one QR code across multiple employees, restrict who can access the secret, audit usage, and replace the factor when an employee knowing the secret leaves. TOTP **should never be used to legitimize shared accounts lacking individual accountability**.

## 12. Auditing, monitoring, and quality metrics

An MFA system must log **event details without logging secrets**. Useful fields may include `eventId`, `identityId`, `factorId`, event type, timestamp, request source, result, policy version, aggregated failure count, correlation ID, and risk status.

Minimal audit example:

```yaml
eventId: mfa-event-00741
identityId: iam-user-1042
factorId: totp-factor-2
eventType: TOTP_VERIFICATION_SUCCESS
occurredAt: "2026-11-23T03:00:00Z"
policyVersion: mfa-policy-v5
result: SUCCESS
correlationId: sign-in-abc94
```

Never store **entered OTP codes, TOTP secrets, provisioning QR codes, real recovery codes, or session tokens** in logs. Audit data must have access controls, integrity protection, policy-based retention limits, and must not be broadly readable by unauthorized personnel.

| Metric | What to observe | Risk/error detected |
|---|---|---|
| **Enrollment completion rate** | Users with active valid factor ÷ users required to have MFA | Joiners unable to log in securely |
| **Verification failure rate** | Failures by account/context and time, without logging OTPs | Code guessing, skewed device clocks, or anomalous UX |
| **Rate-limit events** | Throttled cases, context, alerts | Brute force and lockouts causing disruption |
| **Reset/recovery rate** | Number of factor replacements, channels used, reasons | Weak or hard-to-use support channels |
| **Old factors remaining active post-replacement** | Status in IdP and factor management DB | Risk of copied secrets, residual factors |
| **Leavers retaining factors or sessions** | Cases past `effectiveAt` not yet blocked/reconciled | Residual access after departure |
| **High-risk accounts using phishing-resistant methods** | Cross-check app policies / privileged groups | TOTP remains insufficient control for sensitive resources |

**Never set KPIs based solely on "100% of users have TOTP."** A high percentage does not prove enrollment was not hijacked, recovery is not abused, or Leaver permissions have expired. One must track factor quality, phishing resistance, session risk, and actual revocation timeliness.

## 13. Practical scenario: TOTP across JML

Suppose an organization has employee **An** logging into the IdP via password + TOTP and using CRM via SSO. CRM uses SCIM to receive user status and baseline roles. Additionally, an automated reporting service has its own workload identity.

| Event | Action | State to verify |
|---|---|---|
| **Joiner** — day one | Verify An, create account, enroll TOTP secret, and require confirmation code | ACTIVE factor bound to right identity ID; CRM role at right effective time |
| **Lost phone** | An requests TOTP replacement via approved recovery workflow | Old factor revoked per risk, independent new secret, related sessions assessed |
| **Mover** — transfer to audit | Remove CRM edit role, grant approved reporting role | TOTP can remain; **old CRM privileges must disappear** even though OTP remains valid |
| **Temporary admin role** | An needs approved privileged operations | Consider FIDO2/WebAuthn/JIT/PAM rather than treating standard TOTP as sufficient |
| **Leaver** — departure | Lock IdP, handle factors, sessions, and app permissions | New SSO blocked, CRM/VPN/local apps reconciled; no residual access |
| **Post-Leaver** | Reporting service continues operating | Workload identity has new owner and proper credentials/roles, independent of An's personal TOTP |

### Two errors to avoid in the scenario above

**Error A — QR exposed during Joiner:** IT sends the QR image containing the secret in a multi-person chat group. Later, even if An changes their password, anyone who saved the QR can still generate TOTP codes. Treat the factor as compromised, **replace the secret** via a new enrollment, handle sessions/accounts per risk, and stop unprotected QR sharing.

**Error B — deleting the factor after Leaver while sessions stay open:** IAM deletes An's TOTP at the IdP, yet a previously authenticated CRM session stays active. The Leaver objective is not proven complete. Check and terminate sessions/access paths in CRM, reconcile permissions, and store evidence rather than merely checking `factorStatus=DISABLED`.

## 14. Secure TOTP design checklist

1. Have MFA methods matching the risk level been defined, especially where phishing resistance is needed?
2. Does enrollment verify the right account, require appropriate reauthentication, and confirm an OTP before activation?
3. Are secrets generated randomly, isolated per factor, and protected in transit and at rest?
4. Are QR codes/URIs containing secrets kept out of logs, tickets, screenshots, or out-of-scope distribution?
5. Does the verifier agree on time step, algorithm, digits, and T0, and use a standard tested library?
6. Is the time window prevented from being overly wide, lacking rate limiting, or re-accepting used counters?
7. Are brute force, phishing, and anomalous factor additions/replacements detected?
8. Does recovery verify identity commensurately and restrict support staff from bypassing MFA?
9. When a device is lost or secret copying is suspected, is the old factor disabled and are sessions evaluated?
10. Does Joiner/Mover/Leaver handle TOTP **in parallel with yet distinct from** RBAC/ABAC permissions, app accounts, SCIM, and sessions?
11. Do service accounts use appropriate workload authentication rather than sharing personal TOTP?
12. Is there sufficient audit evidence confirming which factors remain active, who enrolled them, and when they were revoked?

## 15. Self-check questions

**Question 1.** A TOTP code changes every 30 seconds—does that mean it resists phishing as well as a passkey?

**Answer:** No. TOTP codes can be relayed while still valid. Methods based on WebAuthn/FIDO2 provide better phishing resistance because the authentication mechanism is bound to the legitimate website origin.

**Question 2.** Do two users with the same username in two different systems generate the same TOTP codes?

**Answer:** No. Codes depend primarily on the **unique secret**, time counter, and algorithm settings. Username is a display/login label, not the key generating codes.

**Question 3.** If a user uninstalls the authenticator app on their phone, does the server automatically know the secret has been revoked?

**Answer:** No. Deleting the app on the client side does not change factor state at the IdP; secrets in other copies can still generate codes. The factor must be revoked or replaced **at the verification system**.

**Question 4.** An employee transfers departments while staying on the same IdP. Is resetting TOTP mandatory to remove the old department's permissions?

**Answer:** No. Permissions must be adjusted via RBAC/ABAC and deprovisioning; TOTP is only an authentication factor. Replace the factor only if there is a new assurance requirement, sign of secret exposure, or relevant policy.

**Question 5.** After Leaver, TOTP still displays codes on the old phone—does that definitely mean the account can still log in?

**Answer:** No. The authenticator can continue computing codes offline. Whether codes **are accepted by the IdP** depends on whether the account and factor have been disabled. Sessions/tokens created prior to disabling must also be evaluated.

**Question 6.** Why shouldn't the server allow unlimited TOTP code guesses, even if the secret is never made public?

**Answer:** Because codes are typically only six digits and have a finite set of possibilities. The wider the time window, the more candidate codes may be valid; rate limiting, brute-force monitoring, and anti-replay are essential controls.

## Conclusion

**TOTP is a mechanism generating OTPs from time and a shared secret key**, commonly used as a possession factor in MFA alongside a password. It reduces reliance on a single password, yet **is not phishing-resistant via origin binding** and can be abused if secrets, enrollment workflows, or recovery are unprotected. In IAM, the TOTP lifecycle must ensure enrollment to the right principal, secure key storage, verifiers resisting guessing/replay, verified factor replacement, and revocation when needed. Integrating those steps with IdP/SSO, RBAC/ABAC, SCIM, session management, and Joiner–Mover–Leaver events helps organizations maintain valid access, reduce orphaned accounts/methods, and prove access state after every identity change.

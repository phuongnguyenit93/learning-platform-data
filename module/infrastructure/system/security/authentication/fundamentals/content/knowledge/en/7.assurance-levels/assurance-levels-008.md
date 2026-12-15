# Balancing Experience and Assurance in Authentication

## Learning Objectives

An application could require a password, OTP code, and ID document check on every login to increase control. However, unnecessary steps cause users to abandon flows, seek workarounds, lose accessibility, or repeatedly undergo account recovery. Conversely, a simple "Log in now" button relying solely on reused passwords can open the door to credential stuffing and phishing. **Good design must achieve the necessary assurance level with appropriate friction**, evaluated across the entire account lifecycle.

After this lesson, you will be able to:

- Explain how **assurance** differs from a feeling of trust, convenience, and the number of authentication screens.
- Distinguish **IAL, AAL, and FAL**; avoid inferring assurance levels merely from login method names.
- Build authentication policies proportional to **action risk**, rather than forcing every user through a single flow.
- Evaluate trade-offs among passwords, OTP, MFA, passkeys, security keys, certificates, and reauthentication by context.
- Design **step-up, session persistence, recovery, and fallbacks** without creating bypass paths for attackers.
- Propose metrics verifying both user experience/accessibility and safety against phishing, replay, session hijacking, and login abuse.

This lesson belongs to the **Assurance Levels** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module spans credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery. The topic of "trade-offs" makes sense only when considering all these links together.

## 1. What Is Assurance Really?

**Assurance** is the degree of certainty—grounded in **verified processes, evidence, and controls**—that an identity or authentication claim is trustworthy in the stated context. It is not a subjective score, nor is it synonymous with users "feeling the system is safe."

In the NIST SP 800-63 guidance family, three dimensions are typically separated:

| Dimension | Question Answered | Example |
| --- | --- | --- |
| **IAL** — Identity Assurance Level | To what degree was the registrant's identity verified? | A financial service may need real-world identity verification; a pseudonymous forum may not |
| **AAL** — Authentication Assurance Level | How strongly did the person logging in prove control of the authenticator? | Passwords, MFA, and phishing-resistant cryptographic authentication have different assurance traits |
| **FAL** — Federation Assurance Level | How are assertions/auth details from an identity provider protected and bound to the recipient? | An application verifies tokens from an IdP per an appropriate contract and protocol |

The three dimensions **do not add into a single score**. A person with a strictly verified identity can still log in with weak credentials. A passkey can provide strong cryptographic authentication for a pseudonymous account without proving the user's real name, age, or address.

**AAL1, AAL2, and AAL3** are authentication assurance levels in the standard suite, carrying specific requirements for authenticators, protocols, lifecycle, and deployment policies. Saying "has two screens" or "uses biometrics" is **not enough** to conclude AAL2/AAL3 compliance. When claiming conformance, evaluate against the exact applicable **standard version**, all requirements, and implementation evidence; internal tiers like `BASIC` and `STRONG` below are merely **illustrative policy labels**, not one-to-one equivalents to formal AALs.

### Assurance Differs from Related Properties

| Property | What It Tells Us | What It Does Not Automatically Prove |
| --- | --- | --- |
| **Logged in** | An authentication flow completed at some point | The current principal still controls the authenticator |
| **MFA enabled** | The account registered more than one method or the system has an MFA policy | Which factors were actually used in the current login |
| **Session/token unexpired** | Session evidence has not passed its expiry per checks performed | The account was not suspended, or the token was not stolen or revoked |
| **Familiar device** | Client signals resemble history | This is indeed the account owner; IP/device is an independent auth factor |
| **Assurance achieved at auth time** | Verifier has evidence of method, timestamp, and context | The principal has permissions on every resource |
| **Account status** | Whether the account is permitted to operate per lifecycle policy | Whether the requester has valid credentials or action permissions |

For a specific action, the system also needs **authorization**, account status, anti-abuse, and session checks. A "high enough AAL" result does not replace those steps.

## 2. Why Is This a Trade-Off Problem?

Users care about completing a goal: viewing a transcript, submitting a report, transferring money, changing devices, or recovering an account. Each added authentication requirement can introduce costs:

- **Time and effort:** typing codes, switching apps, finding a security key, waiting for messages, or contacting support.
- **Success rate:** dead device batteries, no cell signal, OTP clock drift, misplaced keys, or users lacking compatible devices.
- **Accessibility:** visual, motor, or cognitive constraints; shared devices; environments where biometrics cannot be used.
- **Privacy:** demanding extra identity data or device signals not truly necessary.
- **Operational cost:** recovery support, handling false positives, maintaining multiple authenticators, and auditing.
- **New security risks:** MFA fatigue, password reuse prompted by annoying rules, or choosing weak fallbacks to skip strong steps.

Yet removing all steps also creates costs when accounts are taken over: data loss, business disruption, fraud, reputational harm, and recovery overhead.

**The goal is neither "maximize assurance for every action" nor "reduce authentication prompts to zero."** The goal is to **meet the assurance threshold commensurate with potential harm**, while avoiding demanding evidence that does not meaningfully improve risk control.

### An Example of a Poor Trade-Off

A learning app demands password + SMS OTP **on every page load**, even one minute after authenticating. This raises effort and can push users to save codes or let others receive their SMS; meanwhile, the app still allows **resetting passwords and removing MFA via email alone**. All the friction in routine flows may fail to improve assurance if the recovery path is the weakest link.

### An Example Improving Both Experience and Security

An app properly supports passkeys/WebAuthn, uses protected sessions, and requires reauthentication only when the user intends to change recovery methods or grant admin privileges. With compatible devices and browsers, users can log in faster than with password + OTP while reducing real-time phishing risk. **Good experience and good assurance are not always opposites**.

## 3. Determining Needed Thresholds from Action Risk

Instead of starting with "Should we enable MFA for everything?", start with **"What is the user about to do, and what is the worst case if the principal is wrong?"**.

A practical approach:

1. **Enumerate actions and assets:** reading public content, viewing personal data, exporting data, changing password, adding passkey, changing recovery email, granting privileges, signing transactions.
2. **Assess harm:** loss of privacy, long-term privilege changes, financial loss, secret exposure, hard recovery.
3. **Identify adversaries and attack paths:** leaked passwords, phishing, malware, cookie theft, email compromise, SIM swap, support abuse.
4. **Select required evidence:** valid session, MFA, phishing resistance, sufficiently fresh reauthentication, transaction content confirmation, or independent review.
5. **Define behavior when evidence is lacking:** step-up, allow limited features only, temporarily block, require verified support, or deny.
6. **Audit recovery flows and backup methods:** do they meet commensurate thresholds or accidentally allow bypassing policy?

### Illustrative Policy Matrix

| Action | Harm if Taken Over | Suggested Evidence/Controls | Experience to Prioritize |
| --- | --- | --- | --- |
| Read public content | Low | No user identity required | Immediate access |
| View private profile | Limited privacy loss | Valid session, account status, and permissions checked | Reasonable session persistence on trusted devices |
| View sensitive info or download personal data | Significant data exposure | Valid session; depending on risk, MFA or recent reauthentication | Timely step-up; explain reason |
| Change display name | Usually reversible | Valid session and authorization; escalate checks on anomalies | Do not prompt for password needlessly |
| Add passkey, remove MFA, change recovery channel | Leads to persistent takeover | Strong reauthentication, prefer phishing-resistant; notify old channel and control changes | Clear, recoverable workflow |
| Transfer money or grant admin privileges | Major or hard-to-reverse damage | Strong, fresh authentication, risk controls; where appropriate transaction binding and extra approval | Deliberate extra steps, display exact approval contents |
| Recover after losing all authenticators | Can bypass all MFA | Separate recovery flow, layered evidence/controls per risk, post-recovery limits | Practical support path without auto-granting full control |

**This is a design example, not a normative AAL mapping table.** Two services both offering "view profile" may carry vastly different consequences if one stores medical records and the other only nicknames. Final thresholds must derive from business, legal, and threat-model needs of the system.

### Distinguish Action Risk from Session Risk

A low-sensitivity operation can occur inside a high-risk session, such as a cookie stolen from an unfamiliar device. A high-risk action can originate from a normal session, yet still require step-up. Thus decisions should depend on **both dimensions**, not solely action classification or device scoring.

## 4. Placing Friction at the Right Point in the User Journey

Users feel less frustrated when an added authentication step has a concrete reason and appears **right before a sensitive action**.

### 4.1. Account Registration

Set conditions matching the product:

- Public services can let users start with pseudonymous accounts; do not ask for ID documents if no IAL need exists.
- Services needing legal identity should cleanly separate identity proofing from authenticator protection. **Verified email does not equal verified real identity**.
- Prompt to enroll a passkey or backup factor at a convenient time, explaining usage and recovery.
- Protect **adding authenticators**: do not let an insufficiently trusted signup session bind credentials to another account.

Trimming unnecessary signup steps boosts completion, yet mandatory constraints must remain to stop others from hijacking newly created accounts or misbinding identities.

### 4.2. Routine Login

On supported devices, passkeys/WebAuthn can replace typing passwords and OTPs with one protected local interaction while increasing phishing resistance. Password + TOTP can remain practical, though OTP is vulnerable to real-time phishing; SMS adds SIM swap and forwarding risks.

When a valid session exists, re-entry need not be forced on every page load. The system should limit session duration, protect cookies, detect abuse, and decide when to reauthenticate. "Remember this device" helps only when bound to **server sessions and controls**; long-lived cookies without revocation mechanisms are not a security improvement.

### 4.3. Sensitive Operations: Purposeful Step-Up

**Step-up authentication** requires adding or refreshing evidence right before an action whose risk exceeds the session's current achieved level. For instance, a user views their profile after password login, yet when wanting to add a passkey must reauthenticate via an appropriate method.

Good step-up needs:

- Clearly state the **action** being protected, avoiding contextless "re-verify" dialogs.
- Pick a method strong enough for the risk, not just "some code."
- Record the elevated level only once the server has verified the fresh evidence, bound to the same account and session.
- Bound authentication **freshness**; e.g., a 10-minute window is merely an illustrative product parameter.
- For critical transactions, display and where appropriate **bind contents** such as recipient, amount, and granted privileges to prevent mis-approvals.
- Return cleanly to the original task after successful step-up without creating duplicate sessions or actions.

**Requiring an extra step does not mean blocking every user outright.** When a device lacks a suitable method, the product needs a controlled alternative path, potentially slower and with reduced privileges.

### 4.4. Recovery Is Part of Experience, Yet Also an Attack Path

If users lose devices, a design supporting only a single hardware key can lock them out permanently. Yet supporting "lost key? get an email/SMS code for full access" invites attackers straight down that path.

Combined options include: multiple pre-enrolled authenticators, securely issued and stored recovery codes, support backed by appropriate evidence, abuse controls, alerts via old channels, post-recovery restriction periods, and assurance re-evaluation. **Never keep a "strongly authenticated" session label after a user only passed a weaker recovery flow.**

## 5. Comparing Mechanisms from Assurance and Experience Perspectives

| Mechanism | Typical Experience | Security Strengths | Limitations to Evaluate |
| --- | --- | --- | --- |
| Password | Familiar, works across devices; memory/typing cost | Broadly deployable, works with password managers | Reuse, leaks, credential stuffing, phishing |
| Password + TOTP | Requires opening an app or token generator | Reduces single-password leak risk; distinct factor types if implemented right | Real-time phishing; clock drift, lost device, exposed seed |
| Password + SMS OTP | Accessible with a phone number | Adds barrier against password-only attackers | SIM swap, forwarding, delivery delays, carrier reliance |
| Push MFA | Quick approval on device | Can reduce manual code entry | MFA fatigue, accidental approval, not inherently phishing-resistant without proper binding |
| Passkey/WebAuthn with UV | Usually a single local interaction | Private key and signature bound to RP/origin; resists code-entry phishing; can act as multi-factor authenticator | Varying device support, synced keys, device migration, UV, and recovery policies |
| Hardware security key | Requires carrying the key at auth time | Key protection and cryptographic auth; fits high-risk tasks when configured right | Can be forgotten/lost, provisioning cost, platform support |
| Client certificate/mTLS | Low friction per connection; requires cert management | Cryptographic machine/client auth via private key | Issuance, renewal, revocation, identity mapping; does not prove human presence |
| Federated login (SSO/OIDC) | One login across many apps | Centralized policy and credential management | IdP risk, missing/wrong claims, wrong-recipient assertions/tokens, and stale app sessions |

No single row is "best" for every case. **Passkeys with user verification** can be simultaneously strong and convenient, yet do not automatically guarantee every AAL or legal identity requirement. Check signature, challenge, RP ID, origin, user verification flag, and required authenticator traits; never treat UI display of fingerprint/face prompts as sufficient.

For OTPs or recovery codes, enforce lifetimes, attempt limits, replay protection, secret protection, and account/context binding. For passkeys, use fresh challenges, check origins, and bind to the exact RP. These are properties **invisible to the user**, yet must never be cut away merely to lower friction.

## 6. Risk-Based Assurance: Flexible, Yet Not Arbitrary

**Risk-based authentication** uses current request signals to adjust controls: login from a new device, unusual access patterns, failure counts, recovery channel changes, account risk, or high-value operations.

However, IP address, location, previously seen devices, and behavioral traits **are not independent authentication factors**. These signals are often noisy: users travel, switch networks, use assistive devices, or share networks.

A policy might state:

| Action Risk | Session Risk | Illustrative Decision |
| --- | --- | --- |
| Low | Normal | Allow with valid session and proper permissions |
| Low | Moderate anomaly | Require controlled step-up or extra verification |
| High | Normal | Require strong and sufficiently fresh authentication for the action itself |
| High | Anomalous | Require heightened controls or deny until safely verified |
| Any | Severe session-hijack signals | Revoke/block session, investigate, and recover safely; do not auto-allow just from one OTP |

Levels "low," "high," and "anomalous" are **outputs of application policy and risk models**, not standardized AAL scores. Never let users or browsers send `risk=low` to skip authentication.

### Decision Flow Diagram

```mermaid
flowchart TD
    A["Action request"] --> B{"Valid session/token and account status?"}
    B -- "No" --> X["Deny / prompt login"]
    B -- "Yes" --> C{"User has permission on resource?"}
    C -- "No" --> Y["Access denied"]
    C -- "Yes" --> D["Evaluate action impact and risk signals"]
    D --> E{"Severe takeover signals?"}
    E -- "Yes" --> F["Block, revoke, or verify via safe channel"]
    E -- "No" --> G{"Evidence meets threshold and still fresh?"}
    G -- "Yes" --> H["Allow, log appropriately"]
    G -- "No" --> I["Select step-up / restrict / deny per policy"]
    I --> J["Server verifies new evidence"]
    J --> G
```

At step `G`, the system uses only **evidence verified by a trusted verifier**. The attribute "user has MFA enrolled" does not equal "current authentication used MFA."

### Do Not Turn Risk Decisions into an Unexplainable Black Box

To users, show clear messages such as "To change your recovery method, please re-verify" without exposing detailed anti-fraud rules. For operations teams, log **internal reason codes**, policy version, general signals, and outcomes while minimizing unnecessary personal data storage.

Support workflows must exist to handle false positives. If legitimate users are repeatedly blocked due to network location, the policy fails UX goals and may induce risks as they turn to less secure alternatives.

## 7. Designing Secure UX Without Weakening Assurance

Much friction can be reduced through **good interaction design**, not by dropping needed controls.

### 7.1. Explain "Why" at the Right Time

A prompt saying "Please re-verify to change your recovery email" beats a generic "Security error." For hard-to-reverse actions, state consequences clearly: adding a new passkey creates a new login path; removing MFA lowers account protection; approving a transaction must show recipient/amount.

Do not reveal to strangers whether an email address has an account or its status. On login/recovery pages, responses should limit user enumeration; once safely authenticated, more specific guidance can be provided.

### 7.2. Supporting Diverse Users

- Avoid forcing everyone to have a **single phone brand**, mobile subscription, or single biometric.
- Allow policy-compliant backup security methods, such as a passkey on another device or a security key.
- Design clear prompts supporting screen readers, keyboards, and reasonable interaction timeouts.
- OTPs should allow paste or safe autofill where platforms support it; do not force users to memorize codes under overly short windows needlessly.
- Do not mechanically treat shared devices, location changes, or accessibility needs as proof of fraud.
- Guide users to prepare backup methods **before losing a device**, while protecting authenticator enrollment with appropriate authentication.

### 7.3. Balancing Session Lifetimes and Reauthentication

If session lifetimes are too short, users get logged out constantly and may resort to sharing credentials. If too long without revocation controls, stolen cookies/tokens stay valuable longer.

Choose lifetimes by examining takeover impact, revocation capability, device environment, and operation sensitivity. Use absolute/idle timeouts, properly protected cookies, session rotation after elevated authentication, and step-up for critical actions.

**Authentication freshness** is a separate property from session lifetime. A session created yesterday may remain valid for viewing data per policy, yet require immediate reauthentication before modifying authenticators today.

### 7.4. No Silent Downgrades

Suppose an application requires phishing-resistant WebAuthn to change recovery info. When WebAuthn errors out, the system lets the user continue via SMS OTP and records the same `phishing_resistant=true` flag. That is a **silent downgrade**.

Fallbacks may be needed to assist real users, yet must carry **distinct policies and consequences**: e.g., temporarily restricting actions, extra review, or restoring login capability only at a lower tier. Never claim higher assurance than the actual evidence proved.

## 8. Choosing Assurance Across the Full Account Lifecycle

A primary login flow may be secure, yet side paths determine practical protection.

| Stage | Assurance Question | Risk if UX Is Optimized Wrongly |
| --- | --- | --- |
| Registration | What level of control over account/email or real-world identity must be proved? | Activating account for wrong person; hijacked identity link |
| Credential enrollment | Who may add a new passkey/MFA/certificate? Is reauthentication required? | Stolen-cookie holder attaches their own authenticator |
| Login | Which protocol verifies evidence? Is it phishing-resistant? | Passwords, OTPs relayed or replayed |
| Session/refresh token | Is session valid, right principal, revocable when risk rises? | Old tokens keep working after suspension/password change |
| SSO federation | How does the app verify issuer/audience/nonce and interpret `acr`, `amr`, `auth_time`? | Trusting wrong identity or self-elevating assurance from uncontracted claims |
| Step-up | Which action is reauthentication for; is it strong and fresh enough? | One old authentication still used to grant sensitive privileges |
| Fallback/recovery | Can strong methods be bypassed via email/SMS or support? | Account takeover through the weakest link |
| Lock/suspend/delete | Are issued sessions/tokens and late callbacks blocked? | Blocked account continues operating |

**Identity linking example:** An SSO login at an IdP that performed MFA does not permit the application to ignore internal account status. The app must verify tokens/assertions for the right recipient, use stable identifiers such as `iss` and `sub` rather than auto-linking solely by email, and then evaluate access policies.

## 9. Explicit Policy Design in Code

The example below uses three decisions: **ALLOW**, **STEP_UP**, and **DENY**. This is an **illustrative model** of a Java application, not a full implementation of NIST AAL, WebAuthn, IdP, or session protection.

Assume middleware already checked the session/token (signature, `iss`, `aud`, `exp`, revocation status), account status, and resource permissions. The authentication service produced `VerifiedAuthContext` **server-side** after verifying evidence, without reading `mfaVerified` or `phishingResistantVerified` flags from the browser.

```java
import java.time.Duration;
import java.time.Instant;

enum Action {
    VIEW_PROFILE,
    DOWNLOAD_SENSITIVE_DATA,
    CHANGE_RECOVERY_METHOD,
    GRANT_ADMIN_ROLE
}

enum Decision {
    ALLOW,
    STEP_UP,
    DENY
}

record VerifiedAuthContext(
        boolean validSession,
        boolean activeAccount,
        boolean authorizedForResource,
        boolean takeoverSuspected,
        boolean postRecoveryRestricted,
        boolean mfaVerified,
        boolean phishingResistantVerified,
        Instant strongAuthAt) {}

class AssurancePolicy {
    // Internal policy example, not a standardized AAL limit.
    private static final Duration RECENT = Duration.ofMinutes(10);

    static Decision decide(
            Action action,
            VerifiedAuthContext ctx,
            Instant now) {

        if (ctx == null || now == null
                || !ctx.validSession()
                || !ctx.activeAccount()
                || !ctx.authorizedForResource()
                || ctx.takeoverSuspected()) {
            return Decision.DENY;
        }

        if (action == Action.VIEW_PROFILE) {
            return Decision.ALLOW;
        }

        if (ctx.postRecoveryRestricted()
                && (action == Action.CHANGE_RECOVERY_METHOD
                    || action == Action.GRANT_ADMIN_ROLE)) {
            return Decision.DENY;
        }

        if (!ctx.mfaVerified()
                || !isRecent(ctx.strongAuthAt(), now)) {
            return Decision.STEP_UP;
        }

        if ((action == Action.CHANGE_RECOVERY_METHOD
                || action == Action.GRANT_ADMIN_ROLE)
                && !ctx.phishingResistantVerified()) {
            return Decision.STEP_UP;
        }

        return Decision.ALLOW;
    }

    private static boolean isRecent(Instant at, Instant now) {
        return at != null
                && !at.isAfter(now)
                && Duration.between(at, now).compareTo(RECENT) <= 0;
    }
}
```

In the example, viewing a profile needs only a valid session and permission; downloading sensitive data requires sufficiently fresh MFA; changing recovery channels or granting admin roles additionally requires phishing-resistant evidence and not being under post-recovery restrictions.

**Mandatory limits and conditions of the pattern:**

1. `mfaVerified`, `phishingResistantVerified`, and `strongAuthAt` must reflect **the same verifier-checked authentication event or context**, never arbitrarily combining flags across multiple sessions, accounts, or timestamps.
2. Recognize phishing resistance only when protocol and implementation qualify: e.g., WebAuthn must verify signature, challenge, origin, RP ID, and policy-required authenticator/UV traits.
3. If an API receives `STEP_UP`, the server creates a **reauthentication transaction** bound to account, session, purpose, and expiry; upon success, it must re-evaluate the request. A "verified" click from the client is insufficient.
4. `authorizedForResource` must be determined server-side for the **specific resource**, not client-sent permissions. Account status and session/token must be fresh enough to catch revocation.
5. The 10-minute threshold is a policy example; actual lifetimes depend on risk, action type, and organizational requirements.
6. `takeoverSuspected` represents severe signals, so the example returns `DENY`. Real systems need workflows, alerts, or controlled recovery to avoid permanent lockouts from errors.
7. An actual money transfer may demand **exact transaction-detail confirmation** and anti-fraud controls alongside MFA; this code does not cover those requirements.

The code's purpose is separating **per-action assurance policy** from login screens, making both safety and the necessity of each UX step testable.

### Example Policy Test Table

| Context | Action | Expected Result |
| --- | --- | --- |
| Valid session, active account, permitted | View profile | `ALLOW` |
| Expired session, even just used passkey | View profile | `DENY` |
| Valid session yet suspended account | View profile | `DENY` |
| Valid session, just logged in by password only | Download sensitive data | `STEP_UP` |
| MFA within 3 minutes, valid session | Download sensitive data | `ALLOW` |
| MFA over 10 minutes ago | Download sensitive data | `STEP_UP` |
| Fresh password + TOTP, not phishing-resistant | Change recovery channel | `STEP_UP` |
| Fresh phishing-resistant MFA, no recovery restriction | Change recovery channel | `ALLOW` |
| Just recovered with weak proof, still restricted | Change recovery channel | `DENY` |
| Severe takeover signal present | Any login-required action | `DENY` |
| Strong authentication yet lacks admin-grant permission | Grant admin role | `DENY` |
| Client alters `phishingResistantVerified=true` | Change recovery channel | Does not alter server-side outcome |
| Access token revoked yet `exp` not reached | View profile | `DENY` at session check before policy |

## 10. Measuring Trade-Offs: Do Not Watch Only Login Success Rate

A change that **increases login success rate** is not necessarily good if it also raises account takeovers. A change that **reduces MFA prompt counts** is not necessarily safe if the reason is dropping reauthentication for every critical action.

Measure these metric groups:

| Group | Usable Metrics | Proper Interpretation |
| --- | --- | --- |
| Journey completion | Login completion rate, time to first task, step-up drop-off rate | Segment by device, browser, and accessibility needs; do not look solely at averages |
| Authentication quality | Share using suitable passkey/MFA, challenge failures, reauth duration | Distinguish user input errors from security errors and system faults |
| Recovery | Valid recovery success rate, support time, lost-authenticator counts | Track fraud/mis-approvals too; do not reward "easier recovery at any cost" |
| Anti-abuse | Credential stuffing, OTP attempts, MFA fatigue, rejected replays, reported phishing | Blocked-attack metrics are not actual account takeover counts |
| Impact | Confirmed account takeovers, unauthorized credential changes, fraud, revoked sessions | Requires event analysis/detection lag; may be rare and hard to measure |
| Accessibility | Share unable to complete due to device/method, support feedback, false positives | Never let policy lock out legitimate user groups |
| Operations | Support ticket volume, SMS costs, IdP incidents, token revocation latency | Assess sustainability; does not replace security requirements |

**Key guardrail metric:** After optimizing flows, sensitive operations must still be blocked without sufficiently strong evidence; fraudulent recovery and account takeover rates must not exceed organizational tolerances.

### Controlled Experimentation

Suppose the product team wants to replace **password + SMS OTP** with **passkeys** for users on compatible devices.

1. Define hypothesis: passkeys can shorten interactions and shrink phishing surface.
2. Identify eligible cohorts, unsupported cases, and safe recovery paths.
3. Keep **security invariants** intact: replay protection, origin/challenge verification, session checks, and sensitive step-up.
4. Measure login duration, completion rates, cross-platform errors, and recovery tickets.
5. Watch fraud signals, abnormal credential additions, and recovery events using protective controls.
6. Set criteria to halt rollout or revert to a **controlled secure alternative** if errors/fraud exceed thresholds.

Never test by **randomly dropping mandatory authentication requirements** for a cohort if doing so leaves them below the business's minimum protective floor. You may compare multiple options that all satisfy mandatory floors.

### Do Not Let Measurement Violate Privacy

Collect enough data to pinpoint failure steps and verify safety, yet never log passwords, active OTPs, TOTP secrets, private keys, or session tokens. For device fingerprinting and risk scoring, be transparent about purpose and limit retention/access per applicable rules.

## 11. Common Design Pitfalls

| Seemingly Convenient Decision | Why It Lowers Assurance or Causes Harm | How to Handle |
| --- | --- | --- |
| Prompt MFA on every page load | High friction, can condition users to approve mindlessly | Manage valid sessions, step-up for exact actions and timing |
| Demand ultra-complex passwords and force frequent arbitrary rotation | Raises burden and coping behaviors | Prefer sufficient length, breached password checks, rate limits, and suitable MFA |
| Treat SMS/email OTP as equal to phishing-resistant passkeys | Vulnerable to phishing/SIM swap or mailbox compromise | Classify evidence properly and require per risk |
| Record `mfa=true` just because user enabled MFA in settings | Assurance claim does not reflect current login | Record verifier-checked methods and timestamps |
| Trust cookies/tokens until expiry ignoring account status | Sessions outlive account suspension | Check revocation/status promptly enough |
| Rely on familiar IP to skip all strong authentication | IPs can be shared, hijacked, or changed; not an auth factor | Use IP as a risk signal, not authenticator replacement |
| Reset password/recover via weak channel yet keep high privileges | Recovery becomes an MFA bypass | Separate recovery policy, lower assurance, post-recovery limits |
| Force all users to verify ID docs when only pseudonyms are needed | Unnecessary data collection, higher user exclusion | Choose IAL per business need, do not confuse with AAL |
| Let client self-report assurance level | Attacker edits request and bypasses policy | Trust only verified checks from server/IdP |
| Show contextless MFA "Approve" prompts | Invites MFA fatigue or mis-approved transactions | Bind challenges, display details, rate-limit, and prevent abuse |

## 12. Checklist Before Shipping a New Authentication Flow

Before releasing or modifying a flow, confirm:

1. **Assets and consequences:** Which actions need protection? If impersonated, what are the impact and reversibility?
2. **Three assurance dimensions:** Are IAL, AAL, and FAL accidentally confused?
3. **Evidence:** Did the server/IdP actually verify credential, signature, challenge, origin, timestamp, session, and recipient?
4. **Thresholds:** Does evidence meet the action's requirement and is it **fresh enough**?
5. **Independence and phishing:** Do factors share a single point of failure? Can OTP/push be relayed?
6. **Friction placement:** Do extra steps appear right when users take sensitive actions rather than repeating needlessly?
7. **Accessibility:** Do users lacking phones, biometrics, or typical devices have a valid way forward?
8. **Fallback/recovery:** Does the easiest path weaken primary policy? Are there appropriate downgrades, limits, and alerts?
9. **Session/tokens:** Are session age, reauthentication, credential changes, revocation, and account status managed?
10. **Authorization:** Does successful authentication still check permissions for the specific resource?
11. **Explainability:** Do users understand why step-up is requested? Do logs aid operations without leaking secrets?
12. **Measurement:** Are UX success criteria paired with anti-fraud and false-positive guardrails?

## 13. Applied Exercise

A collaboration platform has three action groups:

- View meeting schedules and read public organizational docs.
- View restricted HR docs and download personal data reports.
- Add new passkeys, remove MFA, change recovery email, or grant admin privileges.

Currently users log in with password + SMS OTP on **every app open**, and sessions expire after 15 minutes. To avoid interruptions, the product team plans to "remember device for 90 days," skipping MFA completely on seen devices. When losing a phone, users can ask support to remove MFA by confirming email. The app also forces every employee to upload ID card photos before viewing meeting schedules.

**Tasks:**

1. Identify at least **three points of friction disproportionate** to risk and **three attack paths** that remain despite multiple authentication steps.
2. Build an action → assurance threshold → insufficient-threshold behavior matrix; distinguish IAL from AAL.
3. Propose using passkeys/WebAuthn or appropriate MFA, sensible session lifetimes, and step-up for sensitive actions.
4. Design fallback and recovery so users are not locked out yet attackers cannot take over via email alone.
5. Propose **two UX metrics** and **two guardrail metrics**, plus how to test a newly revoked session or suspended account.
6. Explain why a "familiar device" cannot substitute for authentication evidence in all circumstances.

**Self-check hints:** Unnecessary prompts can be cut via valid sessions and passkeys; reserve strong step-up for credential changes, sensitive data, and admin privileges; minimize ID collection when real-world identification is unneeded. Simultaneously preserve revocation, phishing/replay defenses, session protection, and recovery controls.

---

**Takeaway:** Assurance is **evidence verified against protective goals**, not screen count or perceived difficulty. Good UX usually comes from **picking commensurate levels, placing step-up at the right moment, supporting strong and usable methods, and designing trustworthy sessions/recovery**. Count UX optimization as a success only when boundaries against account takeover, phishing, replay, revocation failures, and authorization bypass remain intact.

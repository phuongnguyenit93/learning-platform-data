# Low and High Assurance in Identity Authentication

## 1. From "Login Succeeded" to "How Much Trust?"

In security, **assurance** is a substantiated degree of confidence that an identity assertion or authentication result satisfies defined requirements. Even with the same "login succeeded" message, two login sessions can provide **different assurance levels** depending on how the account was established, how credentials are protected, the authentication method, phishing resistance, when the most recent authentication occurred, and how the system protects authentication results across tokens/sessions.

**Low assurance** and **high assurance** are relative terms for the degree of confidence needed within a **specific context and risk model**. They are not two technical labels with absolute definitions applied identically to every system.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, understanding assurance levels helps select the right mechanisms—from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Learners can also model trust boundaries and defend against phishing, replay, or login abuse when designing secure authentication flows.

**Example:** Reading lesson history in a general application and changing a bank payout account may both require login, yet the consequences if an attacker takes over are markedly different. For transferring funds, the system may require a phishing-resistant method, recent reauthentication, and additional transaction/authorization checks. High assurance cannot be inferred merely from a login session still being valid.

### After This Lesson, You Will Be Able To

- Interpret low/high assurance by risk, without confusing them with roles or access permissions.
- Distinguish **identity assurance**, **authentication assurance**, and **federation assurance** where they apply.
- Compare passwords, OTPs, MFA, passkeys, and certificates by how evidence is produced, phishing resistance, and replay resistance.
- Explain why authentication timestamps, tokens/sessions, and recovery processes can reduce practical assurance.
- Design **step-up authentication** flows suitable for sensitive operations alongside independent permission checks.
- Outline test scenarios verifying that the system actually enforces assurance policies.

## 2. Low Assurance and High Assurance Are Not Merely Two Login Types

Take **actions** and **consequences of takeover** as the starting point:

| Aspect | Low Assurance in a Low-Risk Scenario | High Assurance in a Sensitive Scenario |
|---|---|---|
| Goal | Sufficient basis to satisfy an operation with limited impact | Strongly reduce probability of impersonation, hijacking, or session misuse when consequences are severe |
| Credential | May accept passwords with necessary controls, depending on policy | Usually prefers phishing-resistant MFA, such as policy-compliant WebAuthn/passkeys |
| Evidence | May accept evidence affected by phishing within permitted risk levels | Requires phishing resistance, replay resistance, and stricter protocol binding checks |
| Device/key | May not require keys residing in managed hardware | In some environments, requires hardware-bound keys, device management, and provisioning controls |
| Freshness | An unexpired session may suffice for ordinary operations | May require reauthentication or step-up before sensitive operations |
| Session/token | Lifetimes and token checks per policy | May need short TTLs, minimal scopes, rapid revocation, sender binding when feasible |
| Account lifecycle | Recovery secure enough for target risk level | Enrollment, adding/removing credentials, IdP linking, and recovery require commensurate protection |
| Example | Logging in to read a non-sensitive personal to-do list | Approving large payments, changing payout accounts, granting top administrative privileges |

The examples in the left column **do not mean** the system may store plaintext passwords, skip token verification, or omit abuse defenses. Even with low assurance requirements, foundational security controls must still be properly implemented.

"High" also **does not mean absolute security**. Compromised devices, weak recovery workflows, insider actions, or flawed authorization logic can still leak data even when login mechanisms are well designed.

### Illustrative Scenario

An employee just logged in with a password to view a work schedule. Afterward, they open the screen to change their salary payout bank account. If organizational policy requires higher confidence, the application must request authentication evidence that satisfies policy and is sufficiently fresh. It **cannot** merely mark the current session as "high" because the user clicked a confirm button.

Conversely, a user logging in with a phishing-resistant passkey **does not automatically have permission** to edit another person's payroll record. Assurance supports access decisions; authorization must still check roles, tenant, ownership, and resource.

## 3. Three Assurance Dimensions to Distinguish

Digital identity assurance guidelines, notably the **NIST SP 800-63** document suite, distinguish different aspects of trusting identity. When reading specifications or designing systems, identify which aspect is actually required.

### 3.1. Identity Assurance Level — IAL

**IAL** focuses on confidence that a real-world or claimed identity has been **verified/matched** through an appropriate process. Depending on the system, this process may require only a pseudonymous account or require verifying personal information, documents, and additional evidence sources.

For example, a forum website allowing users to register pseudonyms does not establish legal identity, even if users log in with passkeys. A financial system may require a separate customer identification workflow before enabling certain operations.

**Conclusion:** authenticating with strong factors does not by itself raise the certainty of initial identity verification.

### 3.2. Authentication Assurance Level — AAL

**AAL** focuses on confidence in the process of **proving the requester controls one or more authenticators bound to the account**. Key factors include authenticator type, attack resistance, how the verifier checks evidence, and session lifecycle requirements.

At a high level, the three tiers in AAL guidance frameworks can be understood as:

| Reference Tier | Conceptual Characteristics | Accurate Understanding |
|---|---|---|
| **AAL1** | Allows authentication with a single factor meeting this tier's requirements | Does not mean TLS is optional or verifier protections can be skipped |
| **AAL2** | Requires MFA together with applicable technical controls | "Has OTP" does not automatically mean meeting all phishing or replay resistance requirements |
| **AAL3** | Demands higher assurance, with hardware-bound cryptographic authenticators and strict protective properties per applicable standard | AAL3 cannot be inferred just from having a passkey, biometrics, or any two factors |

This is an **orienting description**; asserting that a solution complies with a specific AAL tier requires full evaluation against the **applicable standard version** and all accompanying requirements, including authenticator management, verifier protection, reauthentication, and sessions. Hardware, phishing-resistance, and verifier-impersonation-resistance requirements must be reviewed strictly according to that standard version's definitions.

### 3.3. Federation Assurance Level — FAL

**FAL** relates to assurance in **transmitting and consuming authentication results/identity assertions across parties**, such as an application (Relying Party) relying on an IdP. An SSO flow with strong MFA can still be risky if the application fails to verify issuer, audience, signature, expiration, `nonce`/`state`, or necessary assertion/token bindings.

Example:

- The IdP authenticated the user via a strong method.
- The application receives an ID token yet skips checking `aud`, or accepts tokens from an unconfigured issuer.
- An attacker can inject a token not intended for that application into the login flow.

Here, a **weakness at the federation boundary** can undo the result of strong authentication at the IdP.

### Quick Distinction

```text
IAL: What basis do we have to trust the account belongs to
     the claimed identity?

AAL: How reliably did the requester just prove control over
     authenticators bound to the account?

FAL: To what extent can the application trust identity results/assertions
     conveyed from the IdP per protocol?

Authorization: Is that principal allowed to perform the specific action
               on the specific resource?
```

These dimensions **do not replace one another**. An identity verified against documents does not mean the user's password session is immune to phishing; a high-AAL session does not prove the user belongs to the right company if account provisioning was wrong.

## 4. What Changes Authentication Assurance?

### 4.1. Credentials and How Verifiers Check Them

| Method | Authentication Evidence | Phishing | Replay and Limits |
|---|---|---|---|
| Password | Proves knowledge of a secret; verifier checks password | Easily captured on fake pages | Leaked passwords can be reused until changed/locked; requires credential stuffing defense |
| Password + TOTP | Combines something known and control of OTP generator | TOTP can be phished/relayed in real time | Codes have time windows; needs rate limiting and anti-reuse |
| SMS OTP | Proves ability to receive codes via telecom channel at check time | Can be phished | Risks of SIM swap, forwarding, and recovery channel abuse |
| Passkey/WebAuthn | Authenticator signs challenge with private key; server verifies public key and context | Phishing-resistant via RP ID/origin binding when properly implemented | Fresh challenge, validity window, signature check; key sync and device handling must be secure |
| Client certificate/mTLS | Client proves possession of private key matching an accepted certificate | Assurance depends on issuance, identity check, and channel | Must check trust chain, identity, EKU/purpose, expiry/revocation, and key management |
| Bearer token | Sender possesses a valid token within accepted scope | Can be stolen via phishing, XSS, or compromised device | Whoever holds the token can reuse it until expiry/revocation unless bound appropriately |

MFA improves security when factors genuinely complement one another and the system verifies properly. **Two passwords** do not become MFA; adding a phishable OTP code does not automatically meet phishing-resistance criteria. Passkeys can provide strong assurance, yet passkey type, user verification requirements, key storage/protection, and recovery policies still matter greatly.

### 4.2. Replay Resistance and Phishing Resistance

These two properties are related yet distinct:

- **Replay resistance**: evidence created for one authentication cannot be recorded and replayed verbatim to log in another time. Random, fresh, flow-bound challenges and uniqueness checks are typical measures.
- **Phishing resistance**: an adversary setting up a fake site/receiver cannot easily capture evidence and use it to authenticate to the real verifier. WebAuthn uses binding to site origin and RP ID to reduce this attack class.

A short-lived OTP code can still suffer **real-time phishing**. A validly signed JWT can still suffer **replay** if it is an exposed bearer token. Thus "has signature" and "has TTL" do not by themselves guarantee both properties.

### 4.3. Key Storage Medium and Device

Cryptographic keys residing in secure hardware and protected against export can offer different assurance from keys copyable from software. Still, one cannot conclude a device is always secure solely from a "hardware-backed" label: enrollment policy, device ownership/management, OS configuration, malware resistance, PIN/biometric protection, and how these properties are verified also matter.

When policy demands very high levels, systems may require **non-exportable cryptographic authenticators**, issuance through an authoritative party, and device management mechanisms. Compliance with a specific standard tier must still be verified against actual product characteristics and the standard version in use.

### 4.4. Authentication Timestamp and Context

A login session strongly authenticated yesterday is not necessarily trustworthy enough to change credentials or approve payments today. Policy may require:

- Current method meets minimum assurance level.
- **Authentication timestamp** is sufficiently recent (`auth_time` in certain OIDC contexts), not merely token issuance/refresh time.
- No significant risk changes: account just recovered, new credential added, anomalous environment signals.
- Session and token are unexpired, unrevoked, match issuer/audience, and have sufficient contextual permissions.

For example, a refresh token producing a new access token does not prove the user just re-ran MFA. If the system requires "MFA within the last 10 minutes," it must check a **real, trusted authentication event** bound to the appropriate session.

## 5. Modeling Trust Boundaries of a High-Assurance Flow

```mermaid
flowchart TD
    U["User and authenticator"] -->|Produces evidence| V["Verifier / IdP"]
    V --> A{"Valid challenge, credential, policy?"}
    A -->|Invalid| X["Deny + log anti-abuse signals"]
    A -->|Valid| S["Create session / assertion with auth context"]
    S --> F["App / API verifies token, issuer, session"]
    F --> P{"Meets assurance level and fresh enough?"}
    P -->|Not yet| T["Step-up / reauthenticate / deny"]
    P -->|Met| R{"Authorized for action and resource?"}
    R -->|Yes| Y["Execute operation"]
    R -->|No| Z["Access denied"]
    T --> U
```

Three boundaries require independent verification:

1. **Client → verifier:** do not trust clients self-asserting MFA or passkey usage. The verifier must validate evidence per protocol, resist replay, and establish the authenticated principal.
2. **Verifier/IdP → application/API:** tokens or sessions must be checked for issuer, signature/introspection per token type, audience, expiration, bindings, and required claims. Do not trust JWT info just because the payload decodes.
3. **API → resource:** after knowing who authenticated, the API must still determine whether they have **permission** for the current action; tenant, roles, ownership, and contextual conditions are separate inputs.

Even when targeting high assurance, never skip authorization checks because an account is "trusted" or "MFA-verified."

## 6. Step-Up Authentication: Elevating Assurance When Needed

**Step-up authentication** requires extra authentication evidence so a session satisfies the assurance conditions of a specific operation. It is commonly used when a user already has a valid session yet a new operation demands stronger or fresher evidence.

### Business Example

A payroll administration application has these actions:

| Action | Illustrative Authentication Condition | Separate Authorization Condition |
|---|---|---|
| View personal work schedule | Valid session authenticated per baseline policy | Principal may read their own schedule |
| View department payroll | Valid session; may require stronger level per data classification | Manager role granted permissions over department |
| Change salary payout account | System-accepted phishing-resistant method and authenticated within past 10 minutes | Employee may edit own account info or HR holds special privilege |
| Grant payroll admin privilege | Strong, fresh authentication, possibly managed device and extra approval | Permission to grant admin privileges; separation-of-duties controls |

These conditions only illustrate policy design; they **are not mandatory timeouts or methods across all standards**. Systems must set their own thresholds per risk and applicable requirements.

### Secure Step-Up Flow

```mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant I as Verifier/IdP
    participant P as Business API
    U->>A: Requests sensitive info change
    A->>P: Sends request with session/token
    P->>P: Checks permissions and assurance level
    P-->>A: Additional authentication required
    A->>I: Initiates step-up per policy
    I->>U: Prompts for appropriate authenticator
    U-->>I: Provides evidence
    I->>I: Verifies evidence + freshness
    I-->>A: Protocol-protected result
    A->>P: Re-sends valid request
    P->>P: Re-checks session, assurance, and permissions
    P-->>A: Allow or deny
```

**Important notes:**

- The authenticating party must produce a result for the right **account and session/context**; do not accept a client-editable `mfa=true` flag.
- If using OIDC, assurance levels can be requested via IdP-supported parameters and verified via claims like `acr`, `amr`, `auth_time` after **verifying the token**, though specific claim meanings must be agreed by both parties. Claims do not automatically guarantee an AAL without knowing IdP policy.
- After step-up, the API must **re-evaluate** account state, permissions, and transaction conditions; do not assume old decisions stay valid forever.
- For high transaction-risk operations, reauthenticating the user alone may be insufficient: confirming **transaction details** (recipient, amount) via tamper-resistant mechanisms may be needed.
- Protect redirects, `state`/`nonce` when protocol requires, CSRF, session binding, and guard against repeating/relaying evidence.

## 7. Example Assurance Policy Design in Java

The following example describes **assurance conditions** for two operations. Assume middleware has verified the session/token and constructed `AuthContext` from server-side or trusted IdP data. `phishingResistant` and `strongMethod` are **attributes derived by the system from verified authentication results**, not browser-declared parameters:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

enum Action {
    VIEW_PROFILE, CHANGE_PAYOUT_ACCOUNT
}

record AuthContext(
    String accountId,
    Instant authenticatedAt,
    boolean strongMethod,
    boolean phishingResistant,
    boolean sessionActive
) {}

final class AssurancePolicy {
    private final Clock clock;

    AssurancePolicy(Clock clock) {
        this.clock = clock;
    }

    boolean satisfies(AuthContext context, Action action) {
        if (context == null || action == null
                || context.accountId() == null || !context.sessionActive()) {
            return false;
        }
        if (action == Action.VIEW_PROFILE) {
            // Illustrative condition for a low-risk endpoint.
            return true;
        }

        // Sensitive task: requires strong, phishing-resistant auth
        // performed within the last 10 minutes.
        Instant authTime = context.authenticatedAt();
        if (!context.strongMethod() || !context.phishingResistant()
                || authTime == null) {
            return false;
        }
        Instant now = clock.instant();
        return !authTime.isAfter(now)
                && !authTime.isBefore(now.minus(Duration.ofMinutes(10)));
    }
}
```

**Example limitations:** The method above evaluates only **part of an assurance policy** and does not replace token verification, permission checks, CSRF defense, transaction re-confirmation, or concurrent update protection. In practice, bind context to an authenticated session; handle revocation; support step-up when conditions are missing; and verify authorization at the API right before mutating resources.

A proper usage pattern:

```text
authenticatedContext = sessionOrTokenVerifier.verify(request)

if (!assurancePolicy.satisfies(authenticatedContext, action)) {
    requireStepUpOrDeny()
}

resource = repository.load(resourceId)
if (!authorizationPolicy.allows(authenticatedContext.accountId, action, resource)) {
    deny()
}

performChangeAtomically(resource)
```

The pseudocode shows that assurance and authorization are **two distinct checks**. Avoid checking once in the UI while letting the API modify data on direct requests without re-checking.

## 8. How Can Tokens and Sessions Undermine Assurance?

Strong initial authentication is insufficient if the session preserving its result goes unprotected:

### Stolen Bearer Tokens

APIs accept valid bearer access tokens without requiring the user to re-prove credentials. If a token is copied from logs, a compromised browser, or client environment, an attacker can reuse it until expiration or revocation. Verifying a JWT signature detects forged/altered payloads, **not reuse of a real stolen token**.

Risk-appropriate measures include protecting token storage and transport, suitable TTLs, scoped audience/scopes, revocation/introspection when needed, anomaly monitoring, and **sender-constrained token** mechanisms if supported.

### Valid Yet Stale Sessions

A session may remain active longer than policy accepts for sensitive operations. Refreshing an access token does not mean the user just completed MFA. Policy must distinguish:

- **Token issuance time** — token was just minted.
- **Identity proof time** — user just authenticated.
- **Overall session lifetime and idle timeout** — session is still allowed to exist.
- **Most recent step-up time** — strong/fresh evidence for actions requiring it.

If reliable freshness info is lacking, the system should **require reauthentication** instead of guessing.

### Accepting the Wrong Token in Identity Federation

In OAuth/OIDC, ID tokens are issued to clients to confirm login events; access tokens serve API access. Accepting an ID token at an API as a bearer access token or accepting tokens with wrong `aud`/`iss` can break trust boundaries. Verify exact token type per contract, signature or introspection, issuer, audience, expiration, and relevant protocol constraints.

### Permission Changes Mid-Session

If a user's admin role is removed while an old token still embeds the role, an API relying solely on stale embedded roles might keep allowing actions. This is an **authorization data freshness** issue, separate from assurance. Checking current permissions or policy-based revocation/sync remains necessary even when accounts authenticate with strong methods.

## 9. Often Overlooked Weaknesses: Enrollment, Linking, and Account Recovery

To sustain high assurance across the lifecycle, evaluate all paths **permitted to create or change credentials**:

1. **Adding a new authenticator:** if an old session merely needs to open Settings to add a passkey, a cookie thief can turn temporary access into persistent control. Check session and require reauthentication/step-up per policy.
2. **Removing MFA or passkeys:** prevent removing the last protective factor without a valid access/recovery path, and protect removal from attackers.
3. **Changing email/phone number:** emails and phone numbers can lose control, change owners, or suffer SIM swap. Change flows need new-channel verification, proof of current account control, alerts, and auditing.
4. **Linking social login/IdP:** do not auto-merge two accounts just for matching email. In OIDC, use `iss + sub` to identify subjects by issuer and require proof of control over the existing account during linking.
5. **Recovery:** an SMS- or email-only reset path may carry lower assurance than primary authentication. Recovery is a **mechanism that re-grants control**; require risk-appropriate evidence, abuse controls, and handling of old sessions/credentials.
6. **Support/admin staff:** manual intervention workflows are vulnerable to social engineering. Restrict privileges, separate duties where appropriate, audit-log, and add checks for sensitive changes.

### Example: High Assurance Nullified via Recovery

An enterprise requires employees to use FIDO2 security keys to access the payment system. Yet the "Lost security key" feature allows the call center to delete the factor by asking birthdate and phone number with no further checks. An attacker knowing personal info can ask to remove the factor and enroll a new credential.

**The flaw lies in the recovery workflow**, not in FIDO2 cryptography. High-assurance evaluation must encompass credential provisioning and recovery, support staff privileges, and post-event session handling.

## 10. Risk-Based Authentication and Its Limitations

Some systems adapt authentication requirements based on risk: new devices, unusual country/IP address, suspicious login behavior, failed attempt counts, recent credential changes, or business action impact.

Examples:

- User views profile from a routine session: policy accepts baseline assurance.
- User switches in the same session to changing a recovery factor: requires stronger method and fresh authentication.
- System detects recent multiple wrong password attempts and login from an unfamiliar device: may require extra verification or restrict sensitive actions.

However, **risk evaluation does not replace proper authentication protocols**. Signals such as IP address or location can be noisy, spoofed, or change normally via mobile networks/VPNs. Never automatically treat "familiar location" as proof of phishing resistance or account ownership. Design must also account for privacy, decision explainability, handling errors, and supporting locked-out legitimate users.

**Adaptive authentication** can choose *when* to demand extra evidence; it does not make weak evidence strong just because of a low risk score.

## 11. Low/High Assurance Test Matrix

An endpoint `POST /payments/{id}/approve` requires: active account, permission to approve payments, phishing-resistant authentication within 10 minutes, and a valid session. Cases to test:

| Scenario | Expected Outcome |
|---|---|
| No valid session/token | Deny, ignore client-supplied claims |
| Valid session authenticated by password only | Require step-up or deny |
| Password + TOTP within last 2 minutes, when policy mandates phishing resistance | Do not auto-allow merely for having MFA |
| Valid and recent WebAuthn, yet missing payment-approval permission | Deny by authorization |
| Has permission and strong auth, yet auth event was 24 hours ago | Require reauthentication |
| New access token from refresh, yet old `auth_time` | Do not treat refresh as step-up |
| JWT with wrong audience, issuer, expired, or bad signature | Reject before evaluating assurance |
| Cookie/token revoked after suspected compromise | Deny |
| Just reset MFA via recovery mechanism | Apply restriction/extra-check policy if system mandates |
| User alters recipient or amount after confirmation step | Ensure transaction-protection condition still binds to final content |
| Client self-sends `assurance=high` or `mfa=true` | Ignore unverified signals |
| Concurrent request just revoked approval role | Check current permissions at execution point; do not rely on stale prior decision |

Audit logs should record **account ID, authentication method at needed metadata level, timestamp, operation, outcome, and policy reason**, without storing passwords, OTPs, private keys, session cookies, or access tokens. Logs help detect abnormal access and investigate without creating another credential leak source.

## 12. Applied Exercise

An internal system has three employees:

- **An** logged in with password and TOTP, has permission to view HR records.
- **Binh** logged in with a server-verified phishing-resistant passkey, yet lacks permission to approve payments.
- **Chi** has permission to approve payments, logged in with a compliant security key yesterday; session is still valid.

System policy requires: viewing HR data requires a valid session and proper permissions; approving payments requires permission, sufficiently fresh phishing-resistant authentication, and session validation; changing recovery factors requires step-up.

Analyze:

1. Can An view HR data? Permissions on the **specific resource** must be checked; whether TOTP suffices for this action depends on policy.
2. Can Binh approve payments merely because of the passkey? **No**, because Binh lacks approval permission.
3. Can Chi approve immediately because they used a security key yesterday? **Not necessarily**: **freshness** must be checked per policy.
4. If Chi's session cookie is stolen, which checks can an attacker bypass? A stolen session can pass routine session checks; step-up requirements, session binding, and transaction protections help limit damage.
5. If support staff can remove a security key via a phone call alone, is high assurance still trustworthy? One must evaluate the **recovery process** and support permissions, as that path can transfer account control.

## 13. Authentication Assurance Design Checklist

- [ ] Clearly state **operations**, **risks**, and **required assurance levels** before picking mechanisms.
- [ ] Distinguish identity proofing (IAL), authentication (AAL), identity federation (FAL), and authorization.
- [ ] Evaluate real credential properties: phishing resistance, replay resistance, key protection, and user verification.
- [ ] Never infer high AAL solely from "has MFA," "has biometrics," or "has passkey."
- [ ] Verifier checks full challenge, signature, origin/RP ID, or protocol-specific conditions used.
- [ ] Applications/APIs trust only verified sessions/tokens and claims from appropriate issuers.
- [ ] Check authentication freshness using trusted data; never substitute token refresh time for `auth_time`.
- [ ] Have step-up or reauthentication for sensitive operations, and re-evaluate permissions afterward.
- [ ] Protect sessions/tokens against leaks and replay, with risk-based limits/revocation.
- [ ] Enrollment, IdP linking, adding/removing credentials, and recovery flows meet commensurate protection requirements.
- [ ] Check authorization per action/resource on the server right before execution.
- [ ] Have attack-path tests, event auditing, and handling for falsely denied users.

## 14. Summary

**Low assurance** and **high assurance** describe the confidence level needed within a **risk context**, not a permanent user badge or a master key unlocking all permissions. Evaluating assurance requires looking across layers: how identity was established, how the authenticator proved control, whether tokens/sessions reliably convey results to the application, and whether recovery flows allow bypassing protective layers.

To apply this properly, set policies based on operation consequences; select evidence resisting relevant attacks; check freshness and trust boundaries; use step-up when needed; and **always separate authentication assurance decisions from authorization**. That is the foundation for designing secure authentication flows from passwords, MFA, passkeys, and certificates through tokens, sessions, and the entire account lifecycle.

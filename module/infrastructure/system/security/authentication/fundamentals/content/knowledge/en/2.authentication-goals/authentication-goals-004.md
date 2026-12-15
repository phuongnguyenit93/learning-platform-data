# Establishing Trust Levels in Authentication

## Learning Objectives

In an authentication system, the question is not merely **“is the user logged in?”** but also **“does the system have enough evidence to trust that the subject performing this action is the legitimate controller of the account?”**. Trust levels must match the risk of each action and can change throughout the account lifecycle.

After this lesson, you can:

- Distinguish identity assurance, authentication assurance, and federation assurance.
- Determine the assurance level required for actions based on assets, impact, and threats.
- Design processes for collecting, verifying, and maintaining authentication evidence from enrollment through active sessions.
- Explain when to re-authenticate, step up authentication, or restrict an account after recovery.
- Verify trust decisions against phishing, replay, session theft, and login abuse.

This lesson belongs to the **Authentication Goals** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, which examines credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery.

## 1. What Does “Trust” Trust In?

Suppose an application receives a request to change the recovery email from a logged-in browser. There are at least four independent questions:

1. **Identity/account:** Which account does the session represent? To what extent has the account owner's real-world identity been verified, if required by the business?
2. **Authentication:** What evidence proves the requester controls a registered credential? How strong and how fresh is that evidence?
3. **Session/federation:** Was the authentication evidence delivered reliably to the application? Is the session or token still valid, addressed to the right recipient, and unrevoked?
4. **Authorization:** Does that account have permission to change the email under these circumstances?

**Strong authentication does not equate to verified legal identity, and successful authentication does not automatically grant operation permissions.** For example, a user signing in with a passkey still cannot view another person's data without authorization.

“Trust level” here is a **scoped, time-bounded conclusion based on server-verifiable evidence**. It should not be represented by an indefinitely valid `isTrusted = true` flag.

### Three Common Assurance Axes

Concepts in the NIST SP 800-63 standard family help separate the axes that need evaluation:

| Axis | Core question | Examples of evidence |
| --- | --- | --- |
| **IAL** — Identity Assurance Level | How thoroughly has the registrant's identity been verified? | Information or document verification workflows per business requirements |
| **AAL** — Authentication Assurance Level | How strongly does the current authentication prove control of the authenticator? | Password, MFA, phishing-resistant cryptographic keys, device properties |
| **FAL** — Federation Assurance Level | Is the authentication result from the identity provider to the application properly protected and bound? | Verified assertion/token, channel protection, and binding to the right recipient |

These are **different evaluation dimensions**, not values to add into a single trust score. An account with thoroughly verified identity can still be compromised through a weak login session; conversely, a pseudonymous account can authenticate using strong cryptographic methods without legal identity proofing.

To read and communicate AAL requirements, the following high-level summary can be used:

| AAL Level | General meaning | Limitations to remember |
| --- | --- | --- |
| **AAL1** | Evidence of control over at least one appropriate authentication factor | Does not inherently resist phishing or credential compromise |
| **AAL2** | Multi-factor authentication using mechanisms meeting this level's requirements | Many MFA methods, such as OTP codes, remain vulnerable to real-time phishing |
| **AAL3** | High assurance with cryptographic authentication, hardware-protected keys, and phishing resistance per standard requirements | Must not self-assign AAL3 solely because a product says “passkey” or “biometric” |

This table is for conceptual understanding only. When claiming compliance, check **the full standard version, implementation requirements, authenticator lifecycle, and testing evidence**. Never infer formal assurance levels solely from a login method's name.

## 2. Selecting Trust Thresholds from Action Risk

The required authentication level depends on **what the user is about to do**, not solely on the account type. Start by cataloging actions and answering:

- What assets need protection: personal data, funds, administrative privileges, or access keys?
- If an attacker successfully impersonates someone, what is the damage and recoverability?
- What are the realistic attack paths: credential stuffing, phishing, cookie theft, replay, SIM swap, MFA coercion?
- What evidence suffices to mitigate those risks; how quickly does that evidence become stale?
- When the threshold is not met, does the system require additional authentication, restrict functionality, or deny outright?

**Illustrative** policy examples, to be tuned to context and threat model:

| Action | Typical risk | Recommended trust threshold |
| --- | --- | --- |
| View public content | Low | Login not required |
| View personal profile | Private data exposure | Valid session, basic authentication, and permission check |
| View sensitive data or download a copy | Large-scale data exposure | Valid session, sufficiently strong authentication, consider recent re-authentication |
| Change recovery email, add passkey or MFA device | Attacker could gain long-term control | Recent re-authentication via strong method; notify old channel and apply risk controls |
| Transfer funds, export secret keys, grant admin privileges | Severe or hard-to-reverse loss | Phishing-resistant evidence, authentication close to operation time; where appropriate, explicit confirmation of transaction details |
| Recover account when all factors are lost | Bypass around login protections | Independent recovery workflow, multi-signal verification, post-recovery restrictions, and monitoring |

Timeframes like “re-authenticate within 10 minutes,” if used, must be treated as **illustrative policy parameters**. They are not universal defaults for every system nor do they certify any AAL.

### Do Not Equate Risk Signals with Authentication Factors

IP addresses, approximate location, browser fingerprints, previously used devices, and behavioral history **can assist anomaly detection**; they do not prove the user holds a secret or private key. A familiar IP address does not replace MFA. An unfamiliar device does not automatically prove fraud.

A sound decision requires both sides:

- **Achieved assurance level:** authentication evidence verified and recorded on the server.
- **Risk of the current request:** login anomalies, account status, action type, and impact if wrong.

Allowed thresholds can be raised when risk is elevated. If signals indicate session hijacking, an ordinary MFA prompt may be insufficient; the system may need to terminate the session, lock the operation, or escalate to manual verification.

## 3. Building a Trusted Chain of Evidence

The trustworthiness of the final operation depends on every link, from credential enrollment to API authorization checks.

### 3.1. Account registration and authenticator binding

When creating an account, the system must define **what entity receives the credential**: an internal account, an identity-verified person, or an identity from an external provider. A verified email address only indicates mailbox access at that moment; it does not by itself prove legal identity.

When adding a password, passkey, TOTP app, or certificate:

1. Require a trusted registration or credential-management session; when adding authenticators, re-authenticate according to risk.
2. Generate the registration challenge or secret on the server over a protected channel.
3. Verify the protocol properly and bind the authenticator to **the target account**, never relying on a client-asserted account ID.
4. Record the method, timestamp, status, and evidence needed for subsequent evaluations.
5. Provide mechanisms for revocation, replacement, and alerts when authenticators change.

Passwords must be stored using a salted password-hashing function with appropriate cost (such as Argon2id per system policy), never in plaintext or easily decryptable encryption. For passkeys/WebAuthn, the server stores the **public key** and necessary credential metadata, then verifies signatures over challenges; never store the user's private key.

### 3.2. Verification at login

| Method | What can be proved | Attack paths to consider |
| --- | --- | --- |
| Password | Sender knows a registered secret | Reuse, leaks, credential stuffing, phishing |
| App-based OTP | Sender has a code from a registered authenticator within the time window | Real-time phishing, replay if used codes are not invalidated |
| SMS OTP | Ability to receive codes at that phone number at that time | SIM swap, message forwarding, phishing; telecom channel dependency |
| Passkey/WebAuthn | Authenticator holds the registered private key and signs the challenge for the right relying party | Misconfigured origin/RP ID, faulty account binding; understand user verification and key sync behavior |
| Client certificates, e.g., mTLS | Connecting party controls the private key matching a valid certificate | Flawed certificate chain checks, identity mapping, expiration, or revocation checks |

The common thread is that **the server verifies evidence itself**. In challenge–response protocols, challenges must be fresh, unpredictable, time-limited, and bound to the exact session/context; old responses must never be re-accepted. For passkeys, validate signature, challenge, origin, RP ID, and user verification flags when required by policy. Hardware-protected private keys and syncable passkeys have different properties; do not infer the same assurance level from the login UI alone.

MFA reduces the risk of a single compromised factor, yet **not all MFA is phishing-resistant**. A fake site can relay a password and OTP in real time. Cryptographic mechanisms bound to the exact origin or verifier, such as properly implemented WebAuthn, handle this class of attack much better.

### 3.3. Converting authentication results into tokens or sessions

After authentication, the application typically issues a session or receives information from an Identity Provider (IdP). At that point, initial evidence must be converted into a **trusted-side-managed authentication context**, such as:

- Subject: internal account identifier; for federated identities, store the `issuer + subject` pair to avoid ambiguity.
- Method and timestamp of the most recent authentication, and whether MFA or phishing-resistant authentication **was actually completed**.
- Assurance level claimed by the provider, **only when the application has a contract and a way to verify what that claim means**.
- Active session, lifetime, revocation status, credential-change or recovery events.
- Current risk signals and active restrictions.

In OIDC, claims such as `auth_time`, `amr`, and `acr` can be useful; `amr` describes methods, while `acr` represents the authentication class/context agreed between parties. Never self-assign `acr = high` from a UI label or infer strength solely from an `amr` string. Validate the token/assertion per protocol: signature, issuer (`iss`), audience (`aud`), expiration (`exp`), nonce/state where applicable, and related bindings.

For session cookies, apply `Secure`, `HttpOnly`, and appropriate `SameSite` attributes; rotate the session ID after login and step-up, limit lifetime, allow server-side revocation, and enforce CSRF controls for state-changing operations. If using refresh tokens, apply secure storage, rotation, and reuse detection by design. **A validly signed token is not enough** if the session was revoked, the account is locked, or the token was sent to the wrong resource.

### 3.4. Re-authenticating when stepping up

Suppose a user logs in with a password in the morning and requests changing a recovery factor in the afternoon. The fact that the session is still active **does not** make the morning's evidence fresh. The system must require a step-up (`step-up authentication`), verify an appropriate authenticator, and record the new timestamp and level achieved.

Do not grant elevated assurance just because the user **has registered** a passkey; they must **use** a method meeting the requirement during the relevant authentication event. Likewise, a strong authentication from many hours ago does not automatically satisfy a “recent” threshold.

When step-up succeeds, update or rotate the session, bind the result to the exact active session, and apply time thresholds for sensitive actions. For high-impact transactions, explicitly confirming the amount, recipient, or permission change reduces misconfirmation risk; showing a bare “Approve” dialog is insufficient to conclude transaction binding.

### 3.5. Account recovery can downgrade trust levels

If the system allows “forgot password” via email, the recovery path can become a way to bypass strong login methods. Recovery must therefore be treated as an **authentication and credential-management flow with its own risks**:

- Choose recovery evidence commensurate with the damage of account takeover; do not treat email access as equivalent to every other authenticator.
- Recovery challenges/links must be time-limited, single-use, and resistant to enumeration; responses should not disclose whether an account exists.
- Rate-limit attempts, log anomalies, and notify old contact channels when appropriate.
- Revoke compromised sessions/tokens and credentials; consider a restriction window before allowing admin privilege changes or high-value transactions.
- After recovery, re-evaluate actual assurance. **Do not preserve a “high trust” label if the evidence that previously elevated it is no longer present.**

## 4. Modeling Trust Boundaries and Access Decisions

A typical flow:

```mermaid
flowchart TD
    A["Action request"] --> B{"Session/token verified by server?"}
    B -- "No" --> X["Deny; require login"]
    B -- "Yes" --> C{"Account authorized for action?"}
    C -- "No" --> Y["Deny access"]
    C -- "Yes" --> D["Evaluate action and session risk"]
    D --> E{"Evidence meets threshold?"}
    E -- "Met" --> F["Allow; write appropriate audit log"]
    E -- "Insufficient" --> G["Require step-up or block"]
    G --> H["Verify fresh evidence on server"]
    H --> E
```

Key boundaries include: browser ↔ application; application ↔ IdP; API service ↔ session/token system; user ↔ device/authenticator. Everything outside a boundary is inherently untrusted: an `X-User-Id` header, an `mfa=true` parameter, or JSON from the browser **is not authentication evidence**.

For example, a Java application might model **policy decisions** as follows. Fields of `AuthContext` must originate from server components that verified login/session, never read directly from a request body.

```java
import java.time.Duration;
import java.time.Instant;

enum Action {
    VIEW_PROFILE, CHANGE_RECOVERY_EMAIL, ADD_AUTHENTICATOR
}

enum Decision {
    ALLOW, STEP_UP, DENY
}

record AuthContext(
    boolean serverValidated,
    boolean sessionActive,
    boolean mfaVerifiedThisLogin,
    boolean phishingResistantThisLogin,
    Instant strongAuthTime,
    boolean recoveryRestricted,
    boolean highRisk
) {}

class AssurancePolicy {
    static Decision decide(Action action, AuthContext ctx, Instant now) {
        if (!ctx.serverValidated() || !ctx.sessionActive()) {
            return Decision.DENY;
        }

        // Severe risk requires handling outside the normal step-up flow.
        if (ctx.highRisk()) {
            return Decision.DENY;
        }

        if (action == Action.VIEW_PROFILE) {
            return Decision.ALLOW;
        }

        // After recovery, sensitive credential changes remain restricted.
        if (ctx.recoveryRestricted()) {
            return Decision.DENY;
        }

        if (!ctx.mfaVerifiedThisLogin()
                || !ctx.phishingResistantThisLogin()
                || !recent(ctx.strongAuthTime(), now)) {
            return Decision.STEP_UP;
        }

        return Decision.ALLOW;
    }

    private static boolean recent(Instant at, Instant now) {
        return at != null
                && !at.isAfter(now)
                && Duration.between(at, now)
                           .compareTo(Duration.ofMinutes(10)) <= 0;
    }
}
```

This is an **illustrative assurance decision pattern**, not a complete security library. The 10-minute threshold is an example choice; other systems may use different values. Before calling `decide`, the system must still validate tokens, session state, and evidence sources; after returning `ALLOW`, the system **still checks resource ownership and operation permissions**. When returning `STEP_UP`, elevate assurance only after the server verifies fresh evidence and binds the result to the exact session.

Notably, `mfaVerifiedThisLogin` and `phishingResistantThisLogin` are two distinct conditions: using OTP with a password may satisfy MFA yet fail phishing resistance; a passkey must also be checked for proper configuration and user verification evidence if policy requires it.

## 5. Attack Scenarios That Distort Trust Levels

| Scenario | Common wrong conclusion | Appropriate handling |
| --- | --- | --- |
| Attacker knows a leaked password | “Logged in with valid credential so trustworthy” | Defend against credential stuffing, rate-limit attempts, use MFA and anomalous login detection |
| Victim enters OTP on a fake site | “Has two factors so cannot be phished” | Prefer phishing-resistant mechanisms for sensitive actions |
| Authentication request or OTP is replayed | “Was valid before so still valid” | Fresh nonce/challenge, expiration, single use, context binding |
| Session cookie is stolen | “Session is live so sender is account owner” | Secure cookies, anomaly detection, re-authentication, limits and session revocation |
| IdP returns an account with matching email | “Matching email means same identity” | Link via verified `iss` and `sub`; strictly control linking operations |
| User just recovered via weaker factor | “Previously had strong MFA so still strong” | Downgrade assurance, revoke at-risk sessions, restrict operations and require re-enrolling factors |
| Client sends `assuranceLevel=3` | “Client reported high level” | Trust only information verified by trusted verifier/IdP and mapped to policy |

One design mistake is **silent downgrade**: a flow for a critical operation requires a passkey, yet when the user encounters an error it lets them continue with an SMS code without re-evaluating the threshold. Fallbacks must be designed as an explicit assurance policy with corresponding restrictions.

## 6. Verifying Policy Through Scenarios

Suppose the application enforces the sample rules from Section 4. Test both allow and deny paths:

| Scenario | Expected result | Why |
| --- | --- | --- |
| Session expired, request to view profile | `DENY` | No valid session |
| Valid session, normal risk, view profile | `ALLOW` | Meets threshold for normal action |
| Just logged in with password, request to change recovery email | `STEP_UP` | Insufficient strong evidence |
| Used password + OTP without phishing-resistant proof | `STEP_UP` | MFA does not automatically meet every threshold |
| Used appropriate phishing-resistant MFA 3 minutes ago, valid session, normal risk | `ALLOW` for sensitive action in example | Meets both strength and freshness thresholds |
| Strong evidence is older than 10 minutes | `STEP_UP` | Fails chosen freshness threshold |
| Account is currently restricted after recovery | `DENY` for changing email or adding authenticator | Recovery policy must complete first |
| Severe session hijacking signals | `DENY` | Normal step-up may be insufficient |

In integration tests, include cases for tokens with invalid signature/`aud`/`iss`, replayed requests, wrong account linking, revoked credentials, clock skew, concurrent logins, errors when the IdP omits expected `acr`, and changing recovery factors while old sessions remain alive. Any client-modified information must **not** alter the server's conclusion.

## 7. Trust Level Design Checklist

When building a new authentication flow, check:

1. **Target:** Which account is being authenticated? Does the business require real-world identity proofing?
2. **Required level:** What is the action's impact, what type of evidence is needed, and for how long?
3. **Evidence source:** Have credentials/challenges/claims been checked by a trusted component and bound to the account, origin, session, and recipient?
4. **Attack resistance:** Are phishing, replay, password guessing, MFA abuse, and session hijacking controlled commensurate with risk?
5. **Maintenance:** Do tokens, cookies, session lifecycle, credential changes, and revocations update or downgrade assurance when needed?
6. **Step-up:** For sensitive operations, does the application re-authenticate with an appropriate method and use the actual timestamp of that authentication?
7. **Recovery:** Is there any weak recovery path bypassing all strong authentication requirements?
8. **Authorization:** After authentication, does the server still check permissions and target resources?

### Applied Exercise

An application lets users log in with a password and TOTP; then, from a 24-hour valid session, they can add a passkey or change the recovery phone number. When users forget both password and TOTP, the application sends a recovery link via email.

Describe the policy before and after fixing the design: identify where attackers can hijack the account, what evidence is required before adding an authenticator or changing the recovery channel, how old sessions should be handled, and post-recovery restrictions. Explain why **merely adding a “Confirm” button** or only checking “MFA enabled” is insufficient to establish trust levels.

**Hint:** Separate the assurance achieved in the *current authentication event* from which methods the account has ever enrolled. Then check freshness, phishing resistance, session validity, action risk, and subject permissions.

---

**Key takeaway:** Trust level is a **conditional decision** grounded in verified authentication evidence, how that evidence is transmitted and maintained, its freshness, and the action's risk. Secure designs always include clear paths to **step up, downgrade, revoke, and deny**; never treat one successful login as unbounded trust.

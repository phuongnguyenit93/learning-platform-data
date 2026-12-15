# Authentication Assurance Level

## 1. What Question Does AAL Answer in IAM?

**Authentication Assurance Level (AAL)** is the assurance level of the authentication process: how strong a basis does the system have to trust that the accessing user controls the authenticator bound to the account? An authenticator can be a password, a code-generating app, or a device holding cryptographic keys.

In an IAM system, successful login is only the starting point for access decisions. The same account might be used to read routine information, change sign-in settings, or grant administrative roles. The consequences of erroneous authentication differ across those three scenarios; applications must be able to express the corresponding authentication requirements.

For example, Lan is an administrator who has registered a security key. This morning, Lan signed in using only a password. Having a security key registered on the account does not prove Lan used it during this sign-in. If a privilege-granting API requires stronger evidence, the API must verify the actual authentication context or require additional authentication.

This lesson uses the level classification from **NIST SP 800-63B-4**, published in July 2025. AAL1, AAL2, and AAL3 are sets of requirements, not arbitrary marketing labels for a product's login features. [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html).

## 2. Distinguishing AAL from IAL, FAL, and Authorization

An identity system relies on multiple types of evidence. Do not collapse them into a single generic field such as `securityLevel=high`.

| Concept | Core Question |
| --- | --- |
| IAL — Identity Assurance Level | How trustworthy is the real-world identity proofing process? |
| AAL — Authentication Assurance Level | How strongly does the authentication process prove control of the authenticator? |
| FAL — Federation Assurance Level | How does the federation flow protect assertions and their consumption? |
| Authorization | Which actions may the subject perform on which resources? |

NIST separates identity proofing, authentication, and federation into distinct parts within its digital identity model. [NIST — Digital Identity Model](https://pages.nist.gov/800-63-4/sp800-63/model/).

In Lan's example, the HR record, the security-key sign-in event, and the admin role are three separate sources of truth. The role-assignment API must evaluate each source for its proper purpose. Someone who authenticated very strongly may still lack permission to grant a role; someone holding the role may still need to re-authenticate before exercising that privilege.

## 3. NIST's Three AAL Levels

| Level | Core Characteristics |
| --- | --- |
| AAL1 | Permits single-factor authentication; multi-factor may also be used. |
| AAL2 | Requires two factor types; the verifier must offer at least one phishing-resistant option. |
| AAL3 | Requires phishing resistance, a non-exportable private key, and public-key cryptographic authentication. |

Syncable authenticators do not satisfy AAL3's non-exportable key requirement. Beyond the login method, meeting an AAL depends on verifier, cryptographic, and authentication-management requirements. The table above highlights key distinctions and does not replace the full standard. [NIST — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/).

Therefore, statements like "MFA is enabled so we meet AAL2" or "we use USB keys so we meet AAL3" require supporting evidence. The implementation team must show which methods are permitted, what the server verifies, how keys are protected, and how recovery paths affect account usage.

When an organization claims conformance to a level, it must specify the standard revision and assessment scope. This lesson covers design fundamentals; a sample config or code snippet is not a standard-compliance certification for a system.

## 4. Count Factor Types, Not Screen Steps

Common factor types include something the user knows, something the user possesses (a physical object or secret held), and a biometric characteristic. Entering two secrets does not automatically constitute two independent factor types.

A password and another PIN can both be knowledge factors. Conversely, a PIN used to unlock a key-holding device plays a different role from a password sent to a server: authentication can combine possession of the key with a local activation factor. Biometrics are not treated by NIST as standalone authenticators. [NIST — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/).

Consider three illustrative UIs:

- UI A asks for a password and then asks for a "pet's name." There are two screens, yet both rely on secrets the user knows.
- UI B asks for a password and a code from an app holding an OTP secret. The design team must evaluate registration, protection, and verification of the OTP.
- UI C has only a single confirmation action on the device. Under the hood, that action may unlock the authenticator with a PIN and then sign a challenge with a private key.

Visible user interactions are insufficient to compare assurance levels. Design docs should describe the evidence the verifier receives and the conditions required to generate that evidence.

## 5. Phishing Resistance and Passkeys

### 5.1. One-Time Codes Do Not Solve Every Impersonation Attack

Suppose a phishing site prompts Lan for a password and current OTP code. The attacker relays both immediately to the legitimate site. The code may never have been used before, yet it is still consumed by the attacker's session.

This example illustrates two distinct questions: can old evidence be replayed, and can newly generated evidence be relayed to an impostor? When evaluating a method, verify it addresses the specific attack class the policy intends to prevent.

For admin role assignment, the product team might require phishing resistance even if the baseline policy for other operations accepts other methods. This is an example system choice, not a mandatory mapping table for every application.

### 5.2. The Name "Passkey" Does Not Fully Describe Attributes

WebAuthn uses public-key credentials scoped to an RP. When policy requires user verification, the server must check the `UV` flag in the verified assertion rather than merely trusting that the UI displayed a confirmation prompt. Backup eligibility and backup state flags provide separate information about the credential. [W3C — WebAuthn, Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion).

In an implementation review, ask concrete questions:

- Can the credential be backed up or synced to other devices?
- In what environment is the key generated and used?
- Which attributes does the verifier validate, and from which evidence source?
- Does the actual flow enforce an appropriate activation factor?
- Are the remaining requirements of the claimed level satisfied?

Do not infer all properties from hardware form factor alone. Similarly, a single credential flag is insufficient to prove all key-protection or cryptographic validation requirements.

## 6. Separate Required Level, Account Capability, and Achieved Level

These three values can differ:

| Value | Meaning in Lan's Example |
| --- | --- |
| `requiredAssurance` | The role-assignment API requires an authentication context per the API's policy. |
| `supportedAssurance` | Authentication processes Lan's account is capable of completing. |
| `achievedAssurance` | Level confirmed from the authentication event that actually occurred. |

`supportedAssurance` helps choose a method when step-up authentication is needed. It must never be substituted for `achievedAssurance` when deciding whether to allow an operation.

A common mistake is storing `mfaEnabled=true` on an account and treating every session as having used MFA. That flag only describes configuration. The system also needs evidence of the specific authentication event: which account, which method, at what time, and from which confirming source.

Another mistake is trusting browser-sent headers such as `X-AAL: 3`. Callers can set that header themselves. If an architecture uses a gateway to propagate context, the backend must distinguish gateway-authenticated metadata from caller-supplied input and prevent paths that bypass the gateway.

## 7. Translating Business Needs into Policy

Before choosing methods, determine the consequences if someone else gains unauthorized access to an account. NIST situates assurance selection within digital identity risk management, covering impacts to users and the organization. [NIST — Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/).

A development team might construct an illustrative policy like this:

| Operation | Illustrative Application Requirement | Additional Conditions to Evaluate |
| --- | --- | --- |
| View UI preferences | Sign-in per baseline policy | Account remains active. |
| Change sign-in method | Appropriate additional authentication | Does the session show signs of compromise? |
| Assign administrative role | Fresh phishing-resistant authentication required | Does the grantor have permission on the target tenant? |
| Use emergency privileged account | Dedicated policy for emergency scenarios | Approval, time bounds, and audit evidence. |

These rows are a design exercise, not AAL rules tied to feature names. For instance, "viewing a report" might be low risk in one system yet expose critical data in another.

Good policy also covers users who lack a method meeting the requirement. The application should return clear remediation guidance—such as registering an eligible authenticator via a controlled process—rather than silently relaxing the requirement to let the action proceed.

## 8. Step-Up: Requiring Fresh Evidence Before an Operation

**Step-up authentication** is the practice of requiring a user to complete additional authentication when the current context does not satisfy policy.

An illustrative flow for role assignment:

1. The backend receives the request and checks whether the caller has permission to assign roles in the target tenant.
2. The backend determines the assurance and recency requirements for the operation.
3. If the current context is insufficient, the backend does not perform the change and initiates a step-up flow.
4. The user completes an eligible method via the authentication service.
5. The backend verifies the result and binds it to the right account and active session.
6. The backend re-checks permissions and business conditions before applying the change.

Re-checking at the final step prevents acting on stale decisions after state has changed. For example, while Lan is completing step-up authentication, another administrator might have revoked Lan's role-granting permission.

For sensitive operations, the design team must also specify which actions the step-up evidence covers and for how long it remains valid. A single step-up event should not become a blanket bypass for all subsequent operations.

### Example Verification Logic in Java

The following snippet illustrates only part of an application decision. The `VerifiedContext` input is assumed to be produced by a trusted component after verifying authentication; the code does not evaluate whether a method conforms to NIST on its own.

```java
import java.time.Duration;
import java.time.Instant;

enum Assurance {
    UNKNOWN(0), AAL1(1), AAL2(2), AAL3(3);

    private final int rank;

    Assurance(int rank) {
        this.rank = rank;
    }

    boolean meets(Assurance required) {
        return this != UNKNOWN && rank >= required.rank;
    }
}

record VerifiedContext(
        String subject,
        Assurance achieved,
        boolean phishingResistant,
        Instant authenticatedAt) {}

record Requirement(
        Assurance minimum,
        boolean phishingResistanceRequired,
        Duration maximumAge) {}

final class AssuranceGate {
    static boolean needsStepUp(
            VerifiedContext context,
            Requirement requirement,
            Instant now) {
        if (context == null || context.achieved() == null
                || context.authenticatedAt() == null) {
            return true;
        }

        Duration age = Duration.between(context.authenticatedAt(), now);
        if (age.isNegative() || age.compareTo(requirement.maximumAge()) > 0) {
            return true;
        }

        if (!context.achieved().meets(requirement.minimum())) {
            return true;
        }

        return requirement.phishingResistanceRequired()
                && !context.phishingResistant();
    }
}
```

For example, an application might require at least AAL2, phishing resistance, and authentication age no older than five minutes for role assignment. **Five minutes is an example business assumption**, not a universal NIST time limit for AAL2.

Here the phishing-resistance flag lets the application express the extra condition explicitly. In a real implementation, the component building the context must ensure consistent attributes—never producing a context claiming AAL3 while reporting non-phishing-resistant. `Requirement` configurations must be validated. Access rights, tenant isolation, session status, locked accounts, and revoked authenticators remain handled by other checks.

## 9. Propagating Assurance via SSO and OpenID Connect

In OIDC, `acr` describes the Authentication Context Class Reference, `amr` describes authentication methods, and `auth_time` is when the user authenticated. The semantics of `acr` values must be agreed upon between parties. The `acr_values` parameter expresses a request, not proof of an achieved outcome. [OpenID Connect Core — ID Token and Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#IDToken).

For example, an implementation team defines a custom class:

```text
issuer: https://idp.example.invalid
acr: urn:example:authentication:privileged-v1
```

This is an illustrative value, not an AAL identifier issued by NIST. Integration docs for this class must specify the real conditions under which it is issued and how the RP consumes it.

The RP should map based on both issuer and agreed class. Two providers using identical strings do not necessarily provide identical evidence. The RP also needs to handle missing, unrecognized, or insufficient classes—never defaulting upward to the highest level.

Use this information only after the token and related flow have been properly verified. Simply parsing a payload creates no trust in its claims.

When refreshing tokens, `auth_time` still indicates the original authentication time, not when the new token was issued. [OpenID Connect Core — Refresh Token Response Validation](https://openid.net/specs/openid-connect-core-1_0.html#RefreshTokenResponseValidation).

Therefore, if Lan authenticated long ago, a freshly issued token does not automatically satisfy the example's "authenticated within five minutes" rule.

## 10. Sessions Must Respect the Bounds of Evidence

A session can inherit an assurance level from the authentication event that created it, but must never be treated as having a higher AAL than that event. Session management must enforce time limits and re-authentication rules. [NIST — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/).

Applications should distinguish at least three time concepts:

- Session lifetime: how long the session remains accepted.
- Token lifetime: how long a specific token remains valid.
- Required recency for an operation: how recent the authentication evidence must be.

These three time bounds serve different purposes. In our example, the session might still be active for Lan to view a settings page, while the authentication event is too stale for role assignment. The application requires step-up for that operation without treating every other interaction identically.

When implementing against a standard, read the exact re-authentication rules for the chosen revision. Never copy a timeout number from an old document and assume it applies uniformly across all levels, all expiration types, and all actions.

## 11. Registration, Replacement, and Recovery of Authenticators

Account usage includes registering authenticators, replacing devices, and recovering after losing control. NIST requires recording attributes of bound authenticators so verifiers can evaluate levels, and specifies dedicated rules for binding and recovery. [NIST — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

Consider a scenario where Lan loses a security key. If support staff can add a new key after a single easily spoofed phone call, an attacker can take over the account without defeating the standard login flow.

In an illustrative design, the team must answer:

- Who is permitted to register a replacement device, and what evidence must they present?
- How is the old key marked lost or revoked?
- Must existing sessions be invalidated per policy?
- After recovery, what authentication step does the application require before privileged operations?
- Through which channel is the account owner notified?

Successful recovery does not mean an AAL3 authentication event occurred. Recovery steps, binding a new authenticator, and authenticating with that authenticator must be kept distinct in system state and event history.

## 12. Evidence and Test Cases

To explain an access decision, an application can log: operation, subject, session or correlation ID, applicable policy, required level, verified context, and outcome. Select data sufficient for investigation; do not write passwords, OTPs, private keys, or full tokens into audit logs.

The table below shows test cases suggested by the lesson's example:

| Scenario | Expected Outcome |
| --- | --- |
| Account has a security key registered, but session only used a password | Decision relies on session evidence, not the key-registered flag. |
| Caller sends a self-asserted header claiming AAL3 | Self-asserted header is not treated as trusted evidence. |
| Step-up returns the right subject, but target tenant is unauthorized | Deny operation via authorization checks. |
| `acr` class is not in the agreement with the issuer | Do not arbitrarily map to a high level. |
| Fresh token, but original authentication time is too old | Require fresh evidence if the operation demands it. |
| Role-grant permission revoked during step-up | Re-check and do not apply the change. |
| Step-up outcome belongs to a different account | Do not bind outcome to the pending request. |
| IdP fails to satisfy required level | Do not silently downgrade requirements to proceed. |

When explaining an IAM mechanism, describe both authentication conditions and authorization conditions. AAL expresses the quality of authentication evidence; applying that evidence properly across sessions, SSO, and account lifecycles is the responsibility of the entire system.

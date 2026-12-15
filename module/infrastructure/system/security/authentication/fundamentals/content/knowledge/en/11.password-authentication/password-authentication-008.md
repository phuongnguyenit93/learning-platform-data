# Passwordless transition — Migrating to passwordless authentication

## 1. What is passwordless transition?

**Passwordless transition** is the process of moving a system from a login model dependent on passwords to one where users prove identity control using another method, such as **passkeys/WebAuthn**, security keys, on-device authenticators, or protected federated login mechanisms. The objective is to reduce password creation, memorization, entry, and storage while improving phishing resistance and reducing password-based attacks.

This transition is a shift in **authentication model and account lifecycle**, not simply swapping a password input box for a "Sign in with passkey" button. The system must handle credential enrollment, binding to the right account, verification, device management, recovery when login methods are lost, migrating existing users, integrating legacy applications, and handling exception cases.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, passwordless connects directly to credentials, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. A secure passwordless flow must clearly identify which trusted verifier validates proof, which network and device boundaries are trusted, and how to defend against phishing, replay, and login abuse.

For example: previously an employee entered an email and password, followed by an OTP code. After transitioning to passkeys, the browser asks the authenticator to sign a fresh challenge; the server verifies the signature using the registered public key while checking the challenge, RP ID, and origin. The user may verify locally via PIN or biometrics to unlock the authenticator. Private keys never need to be sent to the server.

### Learning objectives

After this lesson, learners can:

- Explain passwordless authentication and distinguish it from MFA, SSO, and passwordless recovery.
- Describe the roles of WebAuthn/FIDO2, passkeys, authenticators, and verifiers.
- Design migration flows for existing users without automatically binding credentials to the wrong account.
- Build a phased rollout strategy with fallbacks and risk controls.
- Protect enrollment, adding/removing passkeys, device syncing, recovery, and revocation.
- Evaluate constraints around devices, accessibility, legacy apps, help desks, and enterprise environments.

## 2. Passwordless does not mean "no authentication"

Passwordless only means the user does not have to enter a password in the primary login flow. The system still requires authentication proof verified against clear protocols and policies.

| Concept | Meaning | Example |
|---|---|---|
| Passwordless | Logging in without requiring the user to enter a password | Passkey/WebAuthn |
| MFA | Authenticating with multiple factor categories per policy | Password + authenticator; or an authenticator satisfying multi-factor requirements |
| SSO | A single authentication used to access multiple applications via an IdP | OIDC/SAML |
| Passwordless MFA | A passwordless flow whose properties satisfy multi-factor requirements | Passkey with user verification meeting policy |
| Passwordless recovery | Regaining access without relying on passwords | Recovery codes, backup credentials, or support procedures |

A passkey can provide a passwordless experience and, depending on how the authenticator is implemented and its user verification properties, may satisfy multi-factor requirements under applicable policies. **Not every passkey flow automatically achieves the same assurance level**, and seeing a fingerprint icon alone does not prove the system meets a specific standard tier.

Passwordless also does not mean eliminating all secrets. Devices may require an unlock PIN; authenticators may protect private keys with hardware mechanisms; applications may require recovery codes. The difference is that a secret is not transmitted as an account password to the verifier on every login.

## 3. Why do organizations want to move away from passwords?

Passwords suffer from several structural problems:

- Users must memorize and frequently reuse passwords across services.
- Credential stuffing exploits username/password pairs leaked on other systems.
- Phishing can harvest passwords, which attackers then replay on the real site.
- Password resets and help desks create additional attack paths into account control.
- Servers must store password verifiers safely, protect login endpoints, and mitigate abuse.
- OTP-based MFA can still be relayed during real-time phishing attacks.

Passwordless based on public-key cryptography can significantly reduce these risks. With WebAuthn, authentication proof is bound to a challenge and website origin; a phishing site on another domain cannot simply capture and replay signatures like passwords or OTPs.

However, passwordless **does not automatically solve**:

- User devices compromised by malware or taken over by another person.
- Hijacked initial passkey enrollment flows.
- Attackers tricking a help desk into resetting or adding credentials.
- Compromised linked email/IdP accounts.
- Session cookies or bearer tokens stolen after login.
- Broken authorization allowing authenticated users to access resources they do not own.

Thus, security gains are realized only when the entire account lifecycle is transitioned properly.

## 4. Passkeys and WebAuthn: the core mechanism of modern passwordless

### 4.1. Public-key model

During passkey registration, the authenticator generates a key pair:

- **Private key:** held and used by the authenticator; never sent to the server.
- **Public key:** sent to the relying party (RP) and stored to verify future logins.
- **Credential ID:** credential identifier used by the RP to look up the corresponding record.
- **RP ID:** relying party/domain identifier to which the credential is bound.

The server also stores necessary metadata such as account ID, credential ID, public key, creation timestamp, status, and management info. Never store a private key as a field in the application database.

### 4.2. Passkey registration

Conceptual registration flow:

1. The user is already logged in or has completed a policy-compliant proofing/onboarding process.
2. The server generates a fresh random, single-use challenge bound to the authenticated session/account.
3. The browser calls the WebAuthn API so the authenticator creates a credential.
4. The authenticator generates keys and returns an attestation/registration response per protocol.
5. The server verifies the challenge, origin, RP ID hash, required flags, format, and policy conditions.
6. The server stores the public key and credential ID and associates them with the right account ID.

Never allow a client to submit an arbitrary public key and attach it to an account solely based on an `accountId` in JSON. Registration requests must be bound to an authenticated session and authorization to add credentials.

### 4.3. Logging in with a passkey

1. The server generates a fresh challenge.
2. The browser calls WebAuthn so the authenticator generates an assertion.
3. The user may unlock the authenticator via user verification such as PIN or biometrics, depending on device and policy.
4. The server locates the corresponding registered public key.
5. The verifier validates the signature, challenge, origin, RP ID, credential, and required flags.
6. If valid, the server establishes a login session per policy.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as Authenticator
    participant R as Relying Party / Server
    U->>B: Choose login with passkey
    B->>R: Request challenge
    R-->>B: Fresh challenge + RP info
    B->>A: WebAuthn get()
    A->>U: User verification if required
    U-->>A: Local verification
    A-->>B: Signed assertion
    B->>R: Send assertion
    R->>R: Verify signature, challenge, origin, RP ID
    R-->>B: Establish session if valid
```

### 4.4. Why do passkeys resist phishing better than passwords?

WebAuthn binds credentials to the RP ID and verifies the page origin. A spoofed page on a different domain cannot ask the authenticator to produce valid proof for the real RP the way password/OTP harvesting works. Fresh challenges also defend against replaying old assertions.

Still, you must:

- Verify the exact allowed origin, RP ID, and challenge.
- Check the signature against the registered public key.
- Use TLS and protect sessions.
- Protect enrollment and recovery flows.
- Properly handle lost, removed, synced, or revoked credentials.

**Never skip server-side verification simply because the browser returned a WebAuthn response.**

## 5. Passkey types and deployment choices

Passkeys can exhibit different properties depending on the authenticator and platform:

| Deployment type | Characteristics | Considerations |
|---|---|---|
| Synced passkeys | Credentials can sync across a provider's account/device ecosystem | Convenient when changing devices; requires understanding the sync model, protecting the sync account, and corporate policy |
| Device-bound passkeys | Keys remain bound to a specific authenticator/device and generally do not sync in the usual way | Can fit device-control requirements; losing the device requires backup methods |
| Roaming security keys | External hardware devices connecting via USB/NFC/Bluetooth | Useful for admins or environments requiring dedicated keys; requires provisioning, storage, and revocation |
| Platform authenticators | Authenticators built into devices like laptops/phones | Convenient UX; depends on OS, key-protection mechanisms, and device management workflows |

Do not force one type onto every user. Consumer applications may prefer synced passkeys to minimize lockouts; organizations requiring managed devices or non-exportable keys may choose device-bound authenticators for sensitive groups. Decisions must follow the specific threat model and compliance requirements.

### Usernameless and discoverable credentials

Passkeys can support login experiences without entering a username first. The authenticator returns a credential ID and the server locates the matching account. This usually relies on discoverable credentials (previously commonly called resident credentials).

Usernameless flows must handle:

- Not disclosing account information via responses or processing times.
- Looking up credential IDs only in the registered store, never trusting a client-sent account ID.
- Handling multiple accounts/credentials on the same device.
- Providing an alternative login path for unsupported devices or users unable to use an authenticator.

## 6. Strategy for migrating existing users

This is the hardest part of a passwordless transition. Existing users already have account IDs, password verifiers, MFA, emails/phone numbers, and possibly active sessions. The system must attach the new passkey to **the exact authenticated account**, without creating duplicate accounts or transferring privileges to someone else.

### 6.1. First, map existing accounts and methods

Classify:

- Password-only users.
- Users with password + MFA.
- Users signing in via corporate IdP SSO.
- Inactive or locked accounts.
- Non-interactive service/workload accounts.
- Users lacking compatible devices or unable to use biometrics.
- High-risk or administrative accounts.

Do not force every account type through the same workflow. Workloads should migrate to appropriate workload identities/certificates/tokens, not employee passkeys.

### 6.2. Verify the existing account before enrollment

Typical flow:

1. The user logs in using a current method still accepted by policy.
2. The system requires reauthentication/step-up if the session is too old or adding credentials is sensitive.
3. The user initiates passkey enrollment inside a session bound to the verified account ID.
4. The server generates a challenge, validates WebAuthn, and binds the credential to that account ID.
5. Send a notification about the new method, record an audit event, and provide device/credential management.

If an old account only has an unverified email or an untrusted session, do not automatically allow passkey creation to "legitimize" control. Complete the proper verification/recovery workflow first.

### 6.3. Do not auto-merge accounts based on email

Suppose an internal account `acc-101` has email `mai@example.com`. A user logs in through an external IdP that returns the same email. The system must not automatically attach the external identity to `acc-101` solely because the emails match.

In OIDC, the `iss` + `sub` pair identifies the subject per issuer. Linking must be explicitly approved by someone currently controlling the existing account through a trusted authentication flow, or handled through a verified admin/recovery process.

### 6.4. Do not disable passwords before adequate coverage

An organization can let users add passkeys first, then make passkeys the default login option, and finally disable passwords once criteria are met. Phased transition avoids locking users out and lets teams observe device, support, and recovery edge cases.

## 7. Rollout models

| Model | Implementation | Suitable when | Risks to manage |
|---|---|---|---|
| Opt-in | Users add passkeys themselves | Initial trials, diverse device landscape | Low adoption; users may keep choosing passwords |
| Guided enrollment | Prompt users to add a passkey after a successful login | Driving controlled adoption | Must protect the session properly and avoid confusing onboarding |
| Passkey-first | Prioritize passkeys while keeping fallbacks during transition | Good device support already exists | Fallbacks can become the weak attack path |
| Passwordless by default | Logins normally use passkeys; passwords disabled or removed per policy | Support and recovery readiness achieved | Lost credentials, incompatible devices, exception accounts |
| Enterprise SSO | Corporate IdP manages passwordless and passes assertions to apps | Organization has an IdP and centralized IAM | Must protect federation, issuer/audience, claims, and IdP workflows |

A typical roadmap includes:

1. **Inventory and readiness:** audit clients/browsers, OS versions, devices, accounts, and recovery methods.
2. **Pilot:** deploy to a small cohort, collect enrollment/login failures and support feedback.
3. **Guided opt-in:** open to a broader user base, measure adoption and success rates.
4. **Passkey-first:** prioritize passkeys in UI while maintaining protected fallbacks during transition.
5. **Group-based enforcement:** mandate for eligible groups, with safe exceptions and support paths.
6. **Retire passwords:** disable passwords only after meeting coverage, recovery, support, and legacy app control criteria.

Never pick hard cutoff dates based solely on project schedules. Use real data on users, devices, error rates, and recovery to govern each step.

## 8. Fallbacks and recovery: where passwordless can fail

If a user loses their phone, security key, or access to their syncing account, they need a way back into their account. If fallback relies solely on SMS vulnerable to SIM swapping or weakly secured email, attackers can bypass all the phishing resistance of passkeys.

### Fallback options

| Method | Strengths | Limitations/risks |
|---|---|---|
| Second passkey on another device | Eliminates single-device dependency | Credentials across multiple devices must be managed and revoked if lost |
| Backup security key | Can remain independent from the phone | Users must store it safely; organizations need provisioning processes |
| Single-use recovery codes | Works when authenticators are lost | Codes are high-value secrets; require entropy, TTL/policy, storage, and replay protection |
| Corporate IdP account | Leverages existing identity management workflows | Security depends on the organization's IdP, federation, and help desk |
| Help desk recovery | Useful when all methods are lost | Social engineering, insider abuse, inconsistent verification |
| Email/SMS | Easy to implement and widespread | May be weaker than passkeys and lower overall assurance |

### Recovery protection rules

- Recovery processes must match the account's risk level, not act as a convenient bypass.
- Recovery challenges must be time-limited, single-use, attempt-limited, and resistant to account enumeration.
- When credential replacement is requested, verify account control with sufficiently strong proof; never rely solely on public profile info.
- Send notifications via existing channels where appropriate, especially when adding/removing passkeys or changing recovery factors.
- Audit events, evaluate old sessions, and revoke suspected compromised tokens/credentials.
- For privileged accounts, policy may require independent verification, dual control, or a waiting period.

**A system cannot be called securely passwordless if its recovery flow allows account takeover via a step far weaker than primary login.**

## 9. Integrating legacy applications and account types

### Legacy password-only applications

If a legacy application does not support WebAuthn, an IdP can serve as the central login layer: users authenticate passwordlessly at the IdP, and the app receives SSO assertions/tokens. Verify the protocol properly and never pass ID tokens to APIs as access tokens.

If passwords must still remain on a legacy app, consider:

- Allowing access only through a protected gateway/SSO.
- Restricting direct access to the legacy login endpoint.
- Synchronizing account status and revoking sessions when credentials change.
- Planning application replacement or isolation, avoiding two sources of identity truth.

### Privileged accounts

Administrators, cloud operators, and support staff may need phishing-resistant hardware security keys, managed devices, step-up for sensitive actions, and independently controlled recovery. Do not apply the same opt-in rules as low-risk accounts.

### Service/workload accounts

Service accounts do not have a human holding a phone to create a passkey. Use workload identity, mTLS, certificates, short-lived tokens, or appropriate key management. Define owners, least privilege, rotation, and revocation upon service compromise.

### Users without compatible devices

Provide suitable support options such as external security keys, corporate IdPs, or policy-approved alternative methods. Do not lock out users with disabilities or older devices without a safe exception process. Accessibility must be tested with real assistive technologies, browsers, and devices.

## 10. Session management after moving passwordless

A passkey only proves control of the authenticator at authentication time. Afterward, the application usually issues a session cookie or access token. If that token is stolen, an attacker can reuse it without signing a new assertion.

Therefore, passwordless still requires:

- Properly configured cookies with `Secure`, `HttpOnly`, and `SameSite`; CSRF protection when cookies authorize state-changing requests.
- Session lifetimes, idle timeouts, and risk-based revocation.
- Protecting tokens from XSS, logs, URLs, referrers, and insecure client storage.
- Validating issuer, audience, signatures/introspection, and token type/expiration.
- Step-up or reauthentication for adding/removing credentials, changing recovery factors, granting permissions, and sensitive transactions.
- Evaluating sessions and tokens after recovery, passkey revocation, or reported device loss.

### Distinguishing assertions from session tokens

A WebAuthn assertion is proof of a single authentication event; a session cookie/access token is the mechanism maintaining access afterward. Never store and reuse an assertion as a session token. An old assertion cannot be replayed to log in if challenges are properly consumed.

## 11. Common transition mistakes

| Mistake | Impact | Remediation |
|---|---|---|
| Allowing passkey enrollment with an old cookie alone | Session hijacker attaches their own credential to the account | Reauthentication/step-up, session checks, and auditing |
| Attaching passkeys based on matching email | Wrong-account linking, takeover | Bind to verified account ID; for OIDC use issuer + subject and explicit linking flows |
| Disabling passwords before recovery is ready | Users get locked out of accounts | Pilot, check coverage, and design recovery before enforcement |
| SMS fallback as the sole path | SIM swapping bypasses passkey protections | Multiple backup methods, risk-based recovery policies |
| Trusting the client to validate WebAuthn | Forged assertions may be accepted | Full server-side verifier validating protocol rules |
| Overly broad origin/RP ID acceptance | Increases risk of broken relying party boundaries | Exact allowlists, test domain configurations |
| Treating every passkey as high AAL | Misjudging assurance level | Check authenticator type, user verification, key protection, and applicable standards |
| Not managing lost devices | Lost credentials/sessions may remain usable | Revocation, alerts, auditing linked devices and sessions |
| Legacy apps bypassing the IdP | Dual authentication sources and inconsistent policies | SSO/gateway, lifecycle sync, retirement roadmap |
| Ignoring accessibility | Users cannot log in | Test real devices/browsers/assistive tech, safe alternative methods |
| Not monitoring rollout | Fails to spot error cohorts or abuse | Telemetry, audits, support metrics, and rollback plans |

## 12. Measuring transition outcomes

Do not measure only the count of enrolled passkeys. Track usage, UX, security, and operability together:

| Metric category | Examples |
|---|---|
| Adoption | Share of eligible accounts with at least one registered passkey |
| Usage | Share of successful passwordless logins out of total logins |
| Reliability | WebAuthn ceremony failure rate, timeouts, browser/device errors |
| Recovery | Recovery request rate, resolution time, rejection/success ratio |
| Security | Phishing reports, credential takeovers, anomalous resets, suspicious enrollments |
| Support | Tickets about devices, syncing, lost passkeys, incompatibilities |
| Legacy | Remaining password login share, apps still lacking SSO support |
| Accessibility | Completion rate across device/browser cohorts and assistive needs |

Logs/telemetry must never record private keys, full replayable assertions, OTPs, tokens, or cookies. Store only necessary metadata such as outcome, method type, timestamp, error category, and investigable event IDs without exposing secrets.

### Criteria for moving to passwordless-by-default

A user cohort should only switch to default passwordless when:

- Device and browser support is sufficiently solid.
- Users can enroll and authenticate with an acceptable success rate.
- At least one safe backup method or vetted recovery flow is in place.
- Help desk and admins are trained with proper permissions and auditing.
- Integrated apps and session management handle authentication events properly.
- Exception accounts, privileged accounts, and workloads are accounted for.
- Phishing, replay, account linking, session theft, and recovery abuse have been tested.

## 13. Java example of a passkey enrollment policy

The Java snippet below illustrates conditions **permitting the start** of passkey enrollment. It does not implement WebAuthn itself; challenge generation, attestation verification, and origin/RP ID checks must be handled by a trustworthy WebAuthn library:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

record AuthContext(
    String accountId,
    Instant authenticatedAt,
    boolean strongAuthentication,
    boolean sessionActive
) {}

enum AccountStatus { ACTIVE, SUSPENDED, CLOSED }

interface AccountRepository {
    AccountStatus statusOf(String accountId);
}

final class PasskeyEnrollmentPolicy {
    private final AccountRepository accounts;
    private final Clock clock;

    PasskeyEnrollmentPolicy(AccountRepository accounts, Clock clock) {
        this.accounts = accounts;
        this.clock = clock;
    }

    boolean mayEnroll(AuthContext actor, String targetAccountId) {
        if (actor == null || targetAccountId == null) return false;
        if (!actor.sessionActive()) return false;
        if (!actor.accountId().equals(targetAccountId)) return false;
        if (accounts.statusOf(targetAccountId) != AccountStatus.ACTIVE) {
            return false;
        }
        if (!actor.strongAuthentication() || actor.authenticatedAt() == null) {
            return false;
        }

        Instant now = clock.instant();
        Instant cutoff = now.minus(Duration.ofMinutes(5));
        return !actor.authenticatedAt().isAfter(now)
            && !actor.authenticatedAt().isBefore(cutoff);
    }
}
```

This example uses strong authentication within 5 minutes as an **illustrative policy**, not a default WebAuthn requirement. In a real system:

- `AuthContext` must be built from a verified session/token, never from client-sent JSON or headers.
- After policy permits it, the server generates a random challenge and stores single-use state bound to the session/account.
- The WebAuthn library validates client data, challenge, origin, RP ID, and attestation/credential response per policy.
- Credential IDs must be guaranteed unique within the RP scope and bound to the right account ID.
- Credential persistence must be consistent, handle concurrent requests, and write audit logs.
- Send a notification after adding a credential and provide a way to revoke it if the user does not recognize the device.

## 14. Scenario exercise

An e-commerce platform has 200,000 accounts using passwords. Around 40% of users have TOTP MFA, 15% use enterprise SSO, and a small group are administrators. The product team wants to transition to passkeys within six months.

Build a plan answering:

1. Which user cohort should pilot first, and why?
2. How do you verify existing users before attaching passkeys?
3. Should accounts be auto-merged by email when logging in via an IdP?
4. When a user loses their device, which recovery methods are acceptable?
5. When is it permissible to disable password login?
6. Which metrics should decide whether to expand rollout or roll back?
7. What distinct roadmaps do admin accounts and service accounts need?

A sound plan might pilot internal staff with compatible devices and existing support channels; require login/reauthentication before enrollment; keep account IDs stable; avoid email-based merging; design recovery before enforcement; track adoption, failures, tickets, and abuse; enforce phishing-resistant security keys for admins; and migrate workloads to workload identities rather than passkeys.

## 15. Passwordless transition checklist

- [ ] Define goals, account cohorts, and threat model before rollout.
- [ ] Distinguish passwordless, MFA, SSO, and recovery.
- [ ] Use WebAuthn/FIDO2 through a maintained library; verify challenge, origin, RP ID, and signature server-side.
- [ ] Link passkeys only after verifying control of the exact account ID.
- [ ] Never auto-merge accounts by email; for OIDC verify issuer and subject.
- [ ] Have a synced/device-bound/platform/roaming strategy tailored to each cohort.
- [ ] Protect adding/removing credentials with reauthentication/step-up and auditing.
- [ ] Design fallbacks and recovery before mandating passwordless login.
- [ ] Never allow weak SMS/email to become the sole bypass path.
- [ ] Manage sessions/tokens, revocation, and lost devices.
- [ ] Maintain roadmaps for legacy apps, admins, service accounts, and exception users.
- [ ] Test accessibility, browser/device compatibility, and help desk workflows.
- [ ] Measure adoption, reliability, recovery, support, and security abuse.
- [ ] Retire passwords only after operational and security conditions are met.

## 16. Summary

Passwordless transition changes how users prove account control, with passkeys/WebAuthn offering a major option through public-key cryptography and origin binding. Successful migration requires **verifying the right account before enrollment, managing credentials and devices, protecting sessions, designing recovery, and rolling out in phases**.

Reducing password dependency can curb phishing and credential stuffing, yet does not eliminate the need for authentication, authorization, session management, or user support. Evaluate the entire path from enrollment through recovery; only when all of these paths are proportionally protected does passwordless deliver lasting security improvement.

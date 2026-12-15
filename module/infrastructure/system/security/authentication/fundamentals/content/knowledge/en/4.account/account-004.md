# Account Ownership — Account Control Rights

## 1. What is account ownership?

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, learners study authentication principles ranging from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. **Account ownership** (control rights over an account) connects these mechanisms: the system must determine *who is recognized as the subject authorized to control the account*, what evidence is sufficient to confirm that control, and how to preserve it when sign-in details change.

Example: Lan registers an account, verifies an email, and adds a passkey. One day, Lan loses the phone containing the passkey; someone else gains control of Lan's old phone number and requests account recovery. If receiving an SMS code alone allows replacing all credentials, the system may hand control of the account to someone who is not Lan. All downstream authorization checks might still operate “correctly” for that account, yet the account has been taken over.

In practice, three layers must be distinguished:

1. **System-recorded identity/account**: a record with a stable ID, status, linked authentication methods, and lifecycle rules.
2. **Account control (ownership)**: the ability to perform policy-permitted actions to sign in, manage credentials, update recovery channels, and manage sessions.
3. **Resource permissions**: permissions to view invoices, edit documents, administer organizations, etc., determined via authorization. An account owner does not automatically own every resource the account can access.

“Ownership” in system design is a **policy-recognized relationship and set of privileges**, not an assertion that a single factor proves with absolute certainty who a human is. A verified email proves control over a mailbox at check time; a passkey sign-in proves ability to use the corresponding private key in a valid authentication context. Who the lawful owner of an account is also depends on registration rules, contracts, organizational policies, business logic, and sometimes external identity verification.

### Learning objectives

After this lesson, you can:

- Distinguish account, identifier, credential, session, contact channel, and resource ownership.
- Model how accounts are created, authenticated, linked to sign-in methods, recovered, and transferred in control.
- Explain why controlling an email, phone number, or open session may not be sufficient to change who controls the account.
- Recognize account takeover (ATO), phishing, replay, session hijacking, improper social login linking, and recovery bypasses.
- Design risk-tiered policies for changing credentials, MFA, email, and recovery.

## 2. Account model: what can be owned or controlled?

A system typically stores an **internal account identifier** separately from mutable data:

| Component | Example | Role in Account Ownership |
|---|---|---|
| Account ID | `acc_8fa3` | Stable internal identifier for attaching credentials and permissions; avoid using email as primary key |
| Federated login subject | `issuer + subject` of an IdP | Points to an identity issued by an authentication provider within a specific trust scope |
| Credential | Hashed password, passkey public key, certificate, MFA factor | Evidence enabling sign-in per policy |
| Contact/recovery channel | Email, phone number, recovery codes | Used for notifications or recovery; not automatically sufficient proof to take full control |
| Sessions and tokens | Session cookie, access token | Maintains ability to call the system after authentication; can be stolen or revoked |
| Roles, tenant, permissions | Member of `tenant-A`, project admin | Determines actions on resources; must be checked separately |
| Account status | `PENDING`, `ACTIVE`, `SUSPENDED`, `CLOSED` | Indicates whether sign-in or data changes are permitted |

A design may allow an account to have multiple credentials, multiple devices, and multiple external identities. Credentials can be replaced while the account ID stays the same. This separation preserves history, data, valid permissions, and logs when a user changes email or registers a new passkey.

### Three easily confused types of evidence

- **Proof of knowledge**: knowing a secret, such as a password or recovery code. If the secret leaks, someone else can use it too.
- **Proof of possession/control**: having ability to use a device, private key, or code-receiving channel. Having a device does not conclusively prove the lawful subject is operating it.
- **Identity proofing**: matching an individual or organization to a claimed identity, potentially involving documents and out-of-band verification. Standard password or passkey authentication does not perform this step automatically.

If a product only needs pseudonymous accounts for saving notes, policy may rely on registered credentials. If a product manages financial accounts tied to legal identity, proof of credential control and subject identity verification are two distinct requirements.

## 3. Control is more than just signing in

Account management flows must handle far more than “login succeeded”:

| Action | What the System Truly Needs to Verify |
|---|---|
| Sign in | Did the requester provide valid evidence for a linked credential? |
| View sign-in methods list | Is the current session permitted to view this security information? |
| Add passkey/MFA | Has the current subject authenticated recently and strongly enough to attach a new control method? |
| Remove sign-in method | Will a valid method remain per policy after removal? Are there signs of takeover? |
| Change recovery email or phone number | Who requested it, have they re-authenticated, is the new channel verified, and should the old channel be alerted? |
| Reset password when access is lost | Does recovery evidence meet policy for granting authority to set a new credential? |
| Add social login/IdP | Did the internal subject genuinely consent to linking this external identifier? |
| Transfer ownership in an organization | Does the current subject have transfer authority, does the recipient consent, and do org rules allow it? |
| Close/delete account | Were identity, authorization, data constraints, and organizational obligations re-verified? |

Actions that alter credentials, recovery channels, or the subject tied to an account are **root-of-trust modification operations**. Policies protecting them usually need to be stricter than those for reading an ordinary user profile.

### Lifecycle diagram

```mermaid
flowchart TD
    A["Register / create account"] --> B["Establish Account ID and initial credential"]
    B --> C["Verify contact channel (if required)"]
    C --> D["ACTIVE: sign in and use service"]
    D --> E["Add/change/remove credential or link IdP"]
    E --> F{"Auth recent enough and compliant?"}
    F -->|Yes| G["Apply change + audit log + notify"]
    F -->|No| H["Deny / step-up / recovery flow"]
    G --> D
    H --> D
    D --> I["Lost credential: account recovery"]
    I --> J{"Valid recovery proof?"}
    J -->|Yes| K["Re-establish method + handle old sessions"]
    K --> D
    J -->|No| L["Deny or escalate for additional review"]
    D --> M["Suspend / close account per policy"]
```

These states are illustrative. Production systems may also need `RECOVERY_PENDING`, `LOCKED`, or `DELETION_PENDING`. Crucially, state transitions must have preconditions enforced on the server and must not be alterable merely via browser-submitted data.

## 4. Establishing control at registration

A basic registration flow may proceed as follows:

1. Generate an internal account ID **independent of email or username**.
2. Collect the initial credential over a TLS-protected flow with anti-abuse controls and safe error handling.
3. If using passwords, store them using a **password-appropriate hash with a unique salt and suitable cost parameters**; do not store plaintext passwords or reversible encryption as primary storage.
4. If using passkeys, validate the WebAuthn registration message, challenge, origin, RP ID, and server-required conditions before saving the public key and necessary metadata.
5. If email/phone is required by the business flow, send a challenge proving control over that channel; make it short-lived, single-use, attempt-limited, and never expose the verification code.
6. Activate the account and assign minimal initial permissions per policy once registration requirements pass.

**Email verification does not prove who a specific individual is.** An email address can also change hands over time. Do not automatically merge an account whose email matches a user from another IdP unless a linking flow with appropriate evidence has been completed.

For enterprise-provisioned accounts, the ownership relationship may begin from an admin invitation, HR workflow, or organizational identity management system. Users have permission to use the account per org policy, while account lifecycle management authority may remain with administrators.

## 5. What does sign-in authentication prove?

When a user signs in successfully, the system can issue a session or token bound to the account ID. That result allows the server to treat requests *as originating from the authenticated subject* within the permitted lifetime and scope. However, it does not prove that **the rightful owner is always the person operating the session**.

### Passwords, MFA, and passkeys

- **Passwords:** verify the caller knows the registered secret; vulnerable to password reuse, credential stuffing, or spoofed login pages.
- **MFA:** adds an independent factor per policy; SMS or app OTPs can still be phished or relayed in real time. MFA must be bound to the exact authentication attempt, session, and operation when designing re-authentication requirements.
- **Passkeys/WebAuthn:** require the authenticator to sign a challenge using the corresponding private key, bound to the verified RP ID and origin. This mechanism is strongly phishing-resistant when implemented properly. A passkey synced across devices can still represent the same credential; do not infer “one passkey = one unique device” or “has passkey = legal identity has been verified.”
- **Certificates/mTLS:** can prove a client or workload holds the key associated with a valid certificate. For service accounts, you must also define which system or team is permitted to create, rotate, and revoke keys; a certificate does not inherently grant access to all data.

### A valid session can be in an attacker's hands

Session cookies and bearer tokens can be stolen through application vulnerabilities, compromised devices, or unprotected transport channels. Attackers replaying a session typically do not need to know the password. Therefore:

- Use HTTPS; set `Secure`, `HttpOnly`, and appropriate `SameSite` attributes on cookies; protect state-changing requests against CSRF when using cookies.
- Enforce session lifetimes and idle timeouts; support sign-out, session revocation, device management, and anomaly detection.
- Never store credentials/tokens in logs, URLs, or public views; protect against XSS and data leaks.
- For sensitive operations, require authentication evidence that is **sufficiently fresh**, rather than merely seeing a valid cookie.

Adding sender-constrained token binding, if supported by the architecture, can reduce bearer token replay risks. Evaluate deployment feasibility and client types rather than assuming all tokens inherently resist replay.

## 6. Authority to change credentials and recovery channels

Someone who hijacks a session for a few minutes might try adding a passkey they control, changing the email, and removing older sign-in methods. They then gain persistent access even after the original session expires. Therefore, **credential management is a high-priority attack surface**.

A policy for sensitive operations typically combines:

1. Verifying the current session and account status from a trusted source.
2. Requiring risk-based **re-authentication/step-up**: e.g., re-authenticating with a method of appropriate assurance within a sufficiently recent window.
3. Checking CSRF protections, single-use challenges, and relevant protocol constraints.
4. Verifying the **new** channel or credential before activating it.
5. Recording audit events; notifying via pre-existing channels prior to the change when appropriate.
6. Considering revoking other sessions, prompting the user to review devices, and delaying particularly dangerous changes.

Do not design “opened the Settings page = allowed to delete MFA.” Conditions must be checked **at the time the server executes the change**. If a session is valid but too much time has elapsed since strong authentication, the system can require step-up before proceeding.

### Changing email

Changing an email often impacts display identity, notification channels, recovery, and sometimes sign-in names simultaneously. A secure flow should:

- Require proof of control over the current account per policy.
- Verify the new email address before using it for recovery.
- Notify the old address of the change when possible, without including tokens or credentials in the notice.
- Define handling when a user reports an unauthorized change: halt/block pending changes, revoke suspicious sessions, or escalate for additional review.
- Never automatically reassign account IDs or resource permissions based on the new email.

### Removing the last factor

If the last passkey or mandatory MFA method is removed, the account may lose the ability to sign in securely. The system must verify **a valid authentication or recovery path remains** per policy. “Preventing account lockout” must not become a reason to disable all security checks; use backup recovery codes, a second authentication method, or a controlled support process.

## 7. Identity linking: one account, many sign-in methods

Lan might use a password, a passkey, and an external provider account to access the same internal account. When linking, the system establishes a trust relationship between an existing account ID and a new authentication identifier.

With OpenID Connect (OIDC), the **`iss` (issuer) + `sub` (subject)** pair serves as the basis for identifying the subject within the issuer's scope. Email or display name in an ID token is not a reliable alternative linking key. The application must validate tokens per protocol, signature, issuer, audience, expiration, nonce/state where applicable, and authentication flow constraints.

### Recommended linking flow

```mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant I as Identity Provider
    participant D as Account Store
    U->>A: Request to link new IdP
    A->>A: Verify session + re-authenticate
    A->>I: Start OIDC flow with proper state/nonce
    I-->>A: Verified authentication result
    A->>D: Check if iss+sub is already linked to any account
    alt Unlinked and policy allows
        A->>D: Attach iss+sub to existing account ID
        A-->>U: Confirm, audit log, and notify
    else Linked to another account / insufficient proof
        A-->>U: Deny, route to valid handling
    end
```

Points to protect:

- The user must prove control of the account **being linked to**; merely signing in to a new IdP is insufficient to claim an existing account.
- Check and write the link consistently/atomically to prevent two concurrent requests from attaching the same identifier to two accounts.
- Permit unlinking only if an accessible sign-in method remains per policy; record audits and send notifications.
- Never automatically assume another account's identity based on matching email or a client-supplied target account ID.
- Treat IdP attribute changes, IdP-verified emails, and user states as **signals to interpret**, not automatic grounds for transferring ownership.

### Why can auto-merging by email cause account takeover?

Suppose legacy account `acc-17` registered email `a@example.com`. An external provider returns a different account with the same email. If the application immediately trusts the email to bind `acc-17` to the new session, the person who just signed in externally can gain the old subject's data and permissions without ever proving control over `acc-17`. The situation is even worse if the email was unverified by the provider or was recycled.

Linking requires a **two-sided proof process**, or a clearly governed provisioning/migration procedure in an organizational model.

## 8. Account recovery: the road back is also a path for takeover

Account recovery occurs when users lose credentials or cannot complete MFA. This is a difficult design point: legitimate users need to regain access, while attackers can also pretend to have “lost sign-in access.”

Core principle: **recovery is a mechanism for re-granting control**, so it must be evaluated as part of the authentication architecture rather than an exception that bypasses security requirements.

### Recovery methods and limitations

| Method | Pros | Risks and Conditions |
|---|---|---|
| Pre-generated recovery codes | Works when phone is lost; no SMS dependency | Must be issued, stored, and consumed once securely; high impact if leaked |
| Email recovery link | Easy to use for low/medium-risk apps | Email accounts can be compromised or reassigned; email may be insufficient for high-risk actions |
| SMS OTP | Suitable for some user groups | Vulnerable to SIM swap, forwarding, malware, phishing; should not be assumed a strong recovery factor |
| Registered backup credential | Reduces reliance on support | Requires protecting add/remove credential flows from the start |
| Controlled support process | Useful when user loses all factors | Vulnerable to social engineering, insider abuse; needs evidence, controls, audits, and separation of duties by risk |
| Org admin resets access | Useful for work accounts | Valid only within org policy; admin privileges must be scoped, logged, and audited |

Recovery tokens should be unpredictable, have an appropriately short TTL, be single-use, bound to the specific request, handled securely, and rate-limited. Recovery codes and URLs must never appear in logs. Responses to recovery requests should limit disclosing whether an account exists; apply bot and abuse controls while still accommodating legitimate users.

### Illustrative recovery flow

1. User requests recovery; system creates a new request, logs risk context, and returns a generic response to avoid enumeration.
2. System offers registered recovery methods appropriate to the risk level, limiting attempts and duration.
3. User proves control of recovery evidence; server verifies validity, bindings, single-use, and account status.
4. Once qualified, the system allows enrolling replacement credentials under a narrowly scoped recovery session. This session **is not automatically a full sign-in session** for other business operations.
5. System handles old sessions/tokens per policy, sends change alerts, and records audit logs. For high-risk accounts, a restriction window on sensitive actions or extra verification can be imposed.

If email recovery allows completely bypassing configured MFA or passkeys, the effective security of the account may be reduced to that of the mailbox. Policy must explicitly weigh these trade-offs based on the account's data and impact.

## 9. Shared accounts, organizational accounts, and service accounts

Not every account belongs to a single individual.

### Personal accounts

Usually one internal subject owns the sign-in methods they registered. Transferring personal accounts may be prohibited by terms of service, compliance requirements, or data constraints. If responsibility for resources needs to change, **transfer resource permissions via authorization workflows** instead of handing over passwords and full personal history.

### Organizational accounts

An enterprise may be the entity managing employee account lifecycles: creating accounts, assigning groups, locking on offboarding, and recovering per policy. Employees control credentials used day-to-day, yet are not necessarily authorized to transfer org admin rights or delete company data unilaterally. Distinguish:

- **Business account controller/owner:** who is responsible for or authorized to manage the account lifecycle.
- **Authenticated user:** the subject currently signed in and performing actions.
- **Tenant/workspace owner:** the person or organization authorized to govern a workspace.
- **Resource owner:** the subject with policy-defined rights over a specific object.

These roles can overlap without being inherently equivalent. For instance, a workspace owner might invite members without being allowed to read HR data protected by a separate policy.

### Service accounts and workloads

Accounts used to run jobs or call APIs need an accountable owner, rotatable and revocable credentials, least privilege, and auditing. Never share personal credentials for automation. When a maintainer leaves, workload credentials must remain under the control of the designated team/unit; secrets must never live solely on a personal machine.

### Shared accounts

Multiple people knowing a single password destroys accountability and makes revoking one individual difficult. When business needs require shared access, prefer **granting permissions to multiple individual identities** via roles, groups, or delegation. If a shared account is unavoidable, enforce credential management policies, access restrictions, and extra auditing—though achieving individual-level traceability remains difficult.

## 10. Implementing ownership policy on the server

API design can be divided into two layers:

- **Identity/session layer:** verifies credentials, tokens, sessions, authentication recency, and account status.
- **Account-management policy:** decides whether the current session may add a passkey, remove MFA, change email, link an IdP, or recover control.

A trusted context record might look like:

```text
AuthenticatedContext {
  accountId              // from verified session/token
  identityIssuer         // trusted authentication source
  identitySubject        // sub within issuer scope
  sessionId
  authenticatedAt        // time identity was proved, not token refresh time
  authenticationMethods  // verified by trusted system/IdP
  assuranceLevel         // interpreted per system policy
}
```

The Java example below illustrates **rules allowing initiation of a credential change**. This is policy logic code assuming middleware has already verified the session and the account status service is a trusted source:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

record AuthenticatedContext(
    String accountId,
    Instant authenticatedAt,
    boolean strongAuthentication
) {}

enum AccountStatus { PENDING, ACTIVE, SUSPENDED, CLOSED }
enum ChangeType { ADD_PASSKEY, REMOVE_MFA, CHANGE_RECOVERY_EMAIL }

interface AccountStore {
    AccountStatus getStatus(String accountId);
}

final class AccountOwnershipPolicy {
    private final AccountStore accounts;
    private final Clock clock;

    AccountOwnershipPolicy(AccountStore accounts, Clock clock) {
        this.accounts = accounts;
        this.clock = clock;
    }

    boolean canStartSensitiveChange(
            AuthenticatedContext actor,
            String targetAccountId,
            ChangeType type) {
        if (actor == null || targetAccountId == null || type == null) {
            return false;
        }
        // Do not trust client-claimed accountId as the signed-in subject.
        if (!actor.accountId().equals(targetAccountId)) return false;
        if (accounts.getStatus(targetAccountId) != AccountStatus.ACTIVE) {
            return false;
        }

        // Illustrative rule: strong authentication within the last 5 minutes.
        Instant authTime = actor.authenticatedAt();
        if (!actor.strongAuthentication() || authTime == null) return false;
        Instant now = clock.instant();
        if (authTime.isAfter(now) ||
            authTime.isBefore(now.minus(Duration.ofMinutes(5)))) {
            return false;
        }
        return true;
    }
}
```

This snippet **only checks preconditions to start** the operation. In production, the handler must still verify the new credential/email, single-use challenge, and CSRF; enforce policies per `ChangeType`; perform consistent updates; retain audits; notify; rate-limit; and handle old sessions. The `strongAuthentication` value must originate from verified systems, never from client headers or JSON. It must also clearly define when a recovery flow grants permission to perform each action.

Do not rely solely on `actor.accountId == targetAccountId` to allow all changes: policy may also require scoped admin roles, dual control for organizations, recovery state checks, or risk evaluations. When administrative delegation is involved, audit logs must record **both the acting administrator and the target account**.

## 11. Threat modeling: how attackers hijack control

A helpful trust-boundary diagram:

```mermaid
flowchart LR
    U["User / device"] -->|Credentials, requests| A["Authentication service"]
    E["Email / SMS / external IdP"] -->|Messages, assertions| A
    A -->|Verified session| B["Account-management API"]
    B -->|Policy + updates| C[("Account, credential, recovery store")]
    B -->|Security events| D["Audit / notification"]
    X["Attacker"] -.->|Phishing, replay, session hijack| U
    X -.->|Recovery or linking abuse| E
```

Each path requires its own verification control. Trusting a browser because it displays “login succeeded,” or blindly trusting an external recovery channel without risk assessment, breaks the trust boundary.

| Threat | Concrete Scenario | Core Control |
|---|---|---|
| Credential stuffing | Attacker tries leaked email/password pairs | Anti-automation, multi-signal rate limiting, anomaly detection, MFA/passkey |
| Phishing | User enters password/OTP on a spoofed page | Phishing-resistant passkey/WebAuthn, origin verification, appropriate education and monitoring |
| Session/token replay | Token or cookie copied and reused | Token protection, expiration, revocation, risk controls, token binding where appropriate |
| Session-to-account takeover | Attacker holds a session and adds their own credential | Step-up before changes, notifications, session limits, auditing |
| SIM swap / lost email | Attacker hijacks the channel receiving recovery codes | Do not treat a weak channel as sufficient for all accounts; recovery codes and extra checks |
| Improper account linking | Merging two accounts due to matching email | Two-sided proof of control; verify `iss + sub`; atomic transactions |
| Social-engineered support | Impersonator convinces staff to reset MFA | Verification playbook, scoped permissions, extra controls, and auditing |
| Identifier reuse | Email/username changes hands but stays tied to old data | Stable account ID; do not reassign access based on email string |
| Org rights vs personal rights | Workspace owner grants themselves access to private data | Separate policies for account, tenant, and resource; separation of duties |

Indicators to monitor include: repeated failed resets, credential additions right after sign-in from unusual environments, simultaneous changes to email and MFA, sign-ins from unfamiliar devices, bulk sign-outs, or repeated failed IdP linking attempts. Signals should inform policy-driven decisions and include mechanisms for legitimate users who get blocked.

## 12. Real-world scenarios

### Scenario A — Lost phone

Minh has two passkeys on two devices and a safely stored recovery code. When the phone is lost, Minh signs in using the remaining passkey, opens the device management page, re-authenticates per policy, and removes the lost credential. The system writes an audit log, sends a notification, and revokes the session from the lost device if corresponding session management is available.

**Key point:** losing one device does not necessarily lose full account ownership; pre-registered backup methods reduce reliance on emergency recovery.

### Scenario B — Email changes hands

Ha registered using a work email but later left the company. The successor receiving that email address can read new messages sent to the inbox. If the system allows simply using an email link to set a new password and enter the old account, ownership can be transferred improperly. Proper handling depends on account policy: corporate accounts may fall under organizational admin control, whereas personal data may require separate procedures.

**Key point:** email is a channel whose owner can change; never treat an email address as an immutable identity.

### Scenario C — Social login with matching email

Account `acc-21` already has a password. A new OIDC sign-in returns the same email as `acc-21` but has an unlinked `iss/sub` pair. The system does not automatically grant access to `acc-21`. The user must sign in to the existing account and complete a protected linking flow, or go through a separate recovery/verification flow if old credentials are unavailable.

**Key point:** matching profile attributes do not prove two external identities own the same internal account.

### Scenario D — Workspace owner leaves organization

Employee A is the sole owner of a project workspace. When A leaves, the enterprise must transfer administrative authority to B via a controlled admin flow, keeping audits and reviewing API/integration permissions. Do not solve this by handing A's password, recovery code, or passkey to B.

**Key point:** workspace ownership is a business permission transferable via authorization; personal credentials bound to an authenticated subject should never be “handed over.”

## 13. Design exercise

An application has account `acc-501` with a verified email, password, authenticator-app MFA, and two active sessions. Someone requests changing the email and removing MFA from a session authenticated 25 days ago; shortly before that, the system recorded multiple failed password attempts.

Propose:

1. Server preconditions to verify before allowing email change and MFA removal.
2. How to prove control over the new email and protect the old email.
3. If the legitimate user actually lost their phone, which recovery path is appropriate without turning into an MFA bypass?
4. Policy for handling the two existing sessions and audit/notification logging.
5. How to distinguish “someone holding an open session” from “the subject authorized to alter the account's root of trust.”

A sound answer must require sufficiently strong and recent re-authentication or a controlled recovery workflow; it must not rely solely on a valid session cookie. It should verify the new email, send appropriate alerts, enforce rate limits and abuse checks, evaluate session revocation, and ensure all valid access methods are not inadvertently eliminated.

## 14. Account ownership design checklist

- [ ] Accounts have a stable internal ID, separated from email and display name.
- [ ] Clear policies define who can create, use, modify, recover, disable, and transfer accounts.
- [ ] Every linked credential/IdP has provenance and a verification workflow.
- [ ] Accounts are never auto-merged based on matching email or profile fields.
- [ ] Credential, recovery factor, email, and IdP link changes are protected by server-side checks and sufficiently fresh authentication.
- [ ] Recovery has evidence requirements, attempt limits, replay protection, notifications, and old session handling.
- [ ] Sessions/tokens have expiration, revocation capability, and abuse protections.
- [ ] Account owner, organization admin, workspace owner, and resource owner are distinct.
- [ ] Audits record actor, target account, action, timestamp, and outcome; never log secrets.
- [ ] Tests cover ATO scenarios, email changes, lost factors, IdP linking, org permissions, and concurrent requests.

**Conclusion:** Account ownership is the set of rules and evidence specifying who is permitted to control an account's lifecycle. To keep that control with the rightful subject, systems must treat sign-in, credential management, identity linking, sessions, and recovery as **one continuous chain of trust**. Even a single weak link when changing an email, adding a factor, or recovering an account can undermine strong authentication mechanisms elsewhere in the flow.

# Step-up authentication — Context-aware elevated authentication

## Learning Objectives

A user may have logged in successfully earlier in the morning and been using the application normally. When it comes time to change recovery information, add a payment method, or approve a high-value transaction, the application needs authentication evidence that is stronger or fresher than the evidence currently held in the session.

**Step-up authentication** is the process of requiring a user to provide additional authentication evidence or use evidence that meets a higher assurance level, or has more appropriate freshness, before performing a specific action. The system evaluates the current session context, the action's policy, and risk signals to decide whether step-up is required.

Step-up typically does not create a new account. It supplements authentication evidence for the current principal and session, after which the system re-evaluates the pending request. Successful step-up also does not automatically grant business permissions: authorization must still check the principal, action, resource, tenant, and account status.

This lesson belongs to the **Step-up** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module explores credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery. Step-up connects those mechanisms with policies that require appropriate assurance at the time a sensitive action is performed.

After this lesson, you can:

- Distinguish step-up authentication from a new login, reauthentication, MFA, and authorization.
- Identify which actions require stronger or fresher evidence.
- Evaluate an assurance context including method, assurance level, authentication timestamp, and session status.
- Select an authenticator appropriate for the risk, especially when phishing resistance is required.
- Design time-bound, one-time challenges bound to the subject, session, and action.
- Combine step-up with OIDC, SAML, WebAuthn/passkeys, and session management.
- Protect transactions against replay, post-authentication content modification, race conditions, and method downgrade.
- Design fallback, recovery, auditing, and risk-based testing for step-up.

## 1. What is step-up authentication?

After a user logs in, an application typically maintains an authenticated session. That session may suffice for everyday operations such as viewing a profile or reading content. However, some actions carry greater consequences, such as:

- Transferring funds or approving payments.
- Adding, deleting, or changing authenticators.
- Changing a password, recovery email, or recovery phone number.
- Creating an API key, granting administrative permissions, or changing access policies.
- Exporting sensitive data or accessing restricted records.
- Linking an external identity or a new device.
- Recovering an account after losing a credential.

Step-up requires additional or stronger evidence before the application permits the action. The goal is to bring the assurance level of the most recent authentication up to a level commensurate with the operation's risk, while limiting the time window during which that evidence is considered sufficiently fresh.

### Step-up does not necessarily mean "adding a factor"

Depending on the context, step-up may involve:

- Requiring a second factor when the current session was only authenticated with a password.
- Requiring a phishing-resistant passkey or security key instead of an OTP vulnerable to relay phishing.
- Requiring re-authentication using the same authenticator within a tighter freshness window.
- Requiring verification that the user is present and has performed user verification on the authenticator.
- Requiring signing or confirming the specific transaction contents rather than merely authenticating for the session in general.

A step-up event may use multiple factors, but adding an OTP code does not automatically guarantee the desired assurance level. The method must fit the threat model and policy.

### Example

An employee logs into the admin portal with a password and MFA at 08:30. At 11:00, the employee wants to create an API key with access to production data.

The policy may require:

- A phishing-resistant authenticator, such as a passkey with user verification.
- Authentication evidence within the last 5 minutes.
- The session to remain ACTIVE and belong to the right account.
- The key creation action to be bound to the pending transaction.
- After step-up, the system still checks whether the employee has permission to create keys in that project.

If the user completes step-up but lacks project admin permissions, the request is still denied. Step-up verifies assurance; authorization decides permissions.

## 2. Distinguishing step-up, reauthentication, MFA, and authorization

These terms are related but not synonymous.

| Concept | Question | Example |
| --- | --- | --- |
| **Authentication** | Does the accessing party control a registered authenticator? | Logging in with a passkey |
| **MFA** | Does the authentication event use multiple independent factors per policy? | Password and security key |
| **Reauthentication** | Can the user prove control of an authenticator again? | Re-entering a password or using a passkey before changing email |
| **Step-up authentication** | Is the current evidence strong enough and fresh enough for this action; if not, what needs to be supplemented? | Requiring a fresh passkey before exporting data |
| **Authorization** | Which actions on which resources is the principal allowed to perform? | Only project admins may create keys |
| **Transaction confirmation** | Has the user confirmed the exact contents of the pending transaction? | Confirming recipient and amount before transferring |

Step-up may include reauthentication or MFA, but policies should clearly describe the desired outcome instead of merely stating "require MFA". One system might require a phishing-resistant method and a maximum age of 5 minutes; another might only require recent re-authentication using a registered authenticator.

### Step-up is not a full re-login

The user typically stays within the same application and session. The application pauses the action, routes the user through an authentication challenge, and then resumes or rejects the action after checking the result.

If the session has been revoked, the account is suspended, or the subject is no longer valid, the system should not proceed with step-up as if only a factor were missing. That state must be denied or routed to a separate recovery flow.

### Step-up does not replace authorization

Do not grant admin privileges just because a user used a passkey. A passkey verifies credential control per the protocol; application policy must still determine what the principal is permitted to do.

## 3. When is step-up needed?

Policies should be based on action sensitivity, current assurance, and risk signals. Do not require step-up on every request, as that causes user fatigue and gives attackers opportunities to trick users into habitually approving prompts.

### Action categories that commonly require step-up

| Action category | Examples | Possible requirements |
| --- | --- | --- |
| Credentials and recovery | Adding a passkey, changing password, changing recovery email | Recent reauthentication; strong authenticator; notification on old channel |
| Financial | Adding a recipient, transferring funds, approving payments | Strong MFA; transaction confirmation; content binding |
| Administrative | Granting roles, creating API keys, changing policies | Phishing-resistant authentication; short validity window |
| Sensitive data | Exporting personal data, opening medical records | Step-up commensurate with sensitivity and purpose |
| New device | Registering a new device or credential | Additional verification; session check and notification channel |
| Risky behavior | Session showing signs of hijacking, anomalous changes | Stronger challenge or deny/investigate |

### Risk signals

Considerations may include:

- Actions with irreversible consequences.
- Amount, resource type, privilege scope, or sensitivity level.
- Most recent authentication timestamp and method used.
- New device or browser, change in device posture.
- Signals of credential compromise, malware, or session hijacking.
- Unusual frequency and sequence of actions.
- Network, geographic, or ASN change compared to history.
- Multiple failed challenges or rejected prompts.
- Account recently changed recovery info or authenticators.

A new IP, location, or device is only a supporting signal, not definitive proof of fraud. Users may switch networks while traveling, share carrier NAT, or legitimately replace a phone. Do not automatically deny based solely on a single weak signal; evaluate holistically and provide supported verification options when needed.

### Decision hierarchy

A policy may return one of the following outcomes:

- **ALLOW:** current assurance is strong enough, fresh enough, and satisfies all constraints.
- **STEP_UP:** session is still valid, but an additional challenge is required.
- **DENY:** session is revoked, account is inactive, risk policy blocks, or mandatory conditions cannot be satisfied.
- **REVIEW:** manual inspection or exception handling is required.

Do not turn an authentication service failure into ALLOW. If the authenticator service or risk engine is unavailable, behavior must follow the action's fail-safe policy; for privileged or financial operations, the action generally should not proceed without mandatory evidence.

## 4. Assurance context: strength and freshness of authentication

Step-up requires a model representing the current authentication result. Storing only a boolean flag indicating MFA completion is usually insufficient because it does not tell which method was used, when, whether it is phishing-resistant, or which session the result is bound to.

### Components of an assurance context

A context may include:

- Subject: authenticated account or principal.
- Session ID or session family: authenticated session.
- Authenticated-at: timestamp of user authentication.
- Step-up-at: timestamp of the most recent completed step-up.
- Methods: methods actually used, following controlled conventions.
- Assurance class: assurance level determined by the system from verified evidence.
- Phishing-resistant: whether the evidence satisfies phishing-resistance policy.
- User-verified: whether the authenticator performed user verification when required by policy.
- Authenticator ID: which credential participated, if needed for audit.
- Transaction binding: digest or reference of the confirmed action, if any.
- Issuer and audience: issuing authority and where the context/token is allowed to be used.
- Expiry or freshness window: time limit of the evidence.

These values must be generated from actual verification results. Do not let the client self-submit assurance class HIGH or phishing-resistant true in a request body.

### Freshness

A strong authentication may no longer be fresh enough after several hours. Policies commonly set per-action limits:

- Viewing sensitive records: recent authentication within a moderate window.
- Adding an authenticator: reauthentication within a few minutes.
- Approving a transaction: confirmation for the exact pending transaction.
- Granting special privileges: phishing-resistant authentication within a very short window.

Example:

```text
proofTime = stepUpAt if present, otherwise authenticatedAt
isFresh = now < proofTime + maxAuthenticationAge
```

Freshness is calculated from the actual authentication timestamp, not from when an access token was refreshed or a session cookie was extended. A token's `iat` is the issuance timestamp; `auth_time` is the user authentication timestamp per protocol semantics.

### Assurance does not automatically increase on token refresh

If a user logs in with a password and TOTP and then refreshes the access token, the new token must not claim the user just authenticated with a passkey. Renewal may inherit the prior context per policy; only a newly verified challenge may update the step-up timestamp and corresponding assurance.

## 5. Choosing a step-up method

The method must be selected based on the action's consequences and the required level of attack resistance.

| Method | Strengths | Limitations |
| --- | --- | --- |
| Password re-entry | Easy to implement, familiar | Vulnerable to phishing, keylogging, or reuse |
| TOTP | Adds authentication layer, works offline | Vulnerable to real-time phishing and relay |
| SMS OTP | Accessible to many users | SIM swap, SS7/telecom risks, phishing, and relay |
| Email OTP | Easy to implement for low-risk operations | Email compromise and dependency on recovery channel |
| Push approval | Convenient UX | MFA fatigue, prompt bombing, and social engineering |
| Passkey/WebAuthn | Origin/RP ID bound, can provide strong phishing resistance | Requires proper checks of origin, challenge, credential, and user verification |
| Hardware security key | Can provide phishing resistance and strong key protection | Device loss, enrollment, and recovery need careful design |
| Client certificate/mTLS | Suitable for devices/workloads or smart cards | Complex PKI, key, and identity mapping management |

If policy requires phishing resistance, SMS OTP, email OTP, or TOTP should not be treated as equivalent to passkey/WebAuthn. A method acceptable for one use case may be unsuitable for another.

### WebAuthn/passkey for step-up

A WebAuthn assertion flow typically consists of:

1. Server generates a random, short-lived, single-use challenge.
2. Challenge is stored alongside subject, session, RP ID, expected origin, policy, and pending action.
3. Browser invokes the WebAuthn API with appropriate `allowCredentials` and requests user verification if required by policy.
4. Authenticator generates an assertion signing the challenge along with authenticator/client data.
5. Server verifies the challenge, signature using the registered public key, credential ID, RP ID hash, origin, flags, and credential status.
6. Server checks the user verification flag if required, then records assurance per policy.
7. Server atomically consumes the challenge and continues evaluating the pending action.

Do not merely check that the browser submitted a valid credential ID. The server must verify the signature and client/authenticator data per WebAuthn. The challenge must be bound to the exact session and action so the assertion cannot be used for another transaction.

### User presence and user verification

In WebAuthn, user presence indicates a presence gesture according to the authenticator's mechanism; user verification indicates the authenticator performed local user verification according to its capabilities. If policy requires user verification, the server must check the corresponding flag in the authenticator data.

User verification does not mean the server receives the PIN or biometric data. Verification info is normally processed inside the authenticator; the relying party receives protocol evidence indicating that the UV condition was satisfied.

### Push approval and MFA fatigue

If push is used, clear context must be displayed, the number of prompts must be limited, number matching or transaction details should be applied when supported by the platform, and abnormal repeated prompts must be detected. Do not continuously send approval notifications just so the user eventually clicks Accept. When a user denies or reports a prompt as not theirs, the system must halt the challenge and assess account takeover risk.

## 6. End-to-end step-up flow

A secure flow must ensure the challenge belongs to the right user, session, and action; the action has not been executed before the challenge succeeds; and the step-up result cannot be reused.

### Steps

1. User requests a sensitive action.
2. Backend authenticates the current session and identifies the principal from the verified context.
3. Policy engine retrieves the assurance requirements for the action/resource/tenant.
4. Engine compares current assurance, freshness, account status, and risk signals.
5. If requirements are met, proceed to authorization and execute the action.
6. If step-up is needed, backend creates a pending action and a random challenge.
7. Challenge is bound to subject, session, action, resource, transaction digest, policy version, and expiry.
8. User completes the authenticator challenge.
9. Backend verifies evidence, consumes the challenge once, and updates the assurance context.
10. Backend re-checks session/account status and re-evaluates policy.
11. Backend checks authorization independently.
12. Backend executes the exact bound pending action; it does not use new transaction data from the client.
13. Audit the result and notify per policy.

### Diagram

```mermaid
sequenceDiagram
    participant U as User
    participant APP as Application
    participant PE as Policy Engine
    participant AUTH as Authenticator / IdP
    participant DB as Session and Pending Action Store
    U->>APP: Request sensitive action
    APP->>DB: Read session and account state
    APP->>PE: Evaluate action + current assurance
    PE-->>APP: STEP_UP_REQUIRED
    APP->>DB: Store pending action and one-time challenge
    APP-->>U: Request step-up authentication
    U->>AUTH: Complete passkey/MFA challenge
    AUTH-->>APP: Assertion / authentication result
    APP->>DB: Verify and atomically consume challenge
    APP->>PE: Re-evaluate assurance and freshness
    PE-->>APP: ALLOW or DENY
    APP->>APP: Check authorization independently
    APP->>DB: Execute pending action exactly once
    APP-->>U: Result
```

If policy returns DENY after the challenge, do not execute the action. If the session expired or was revoked while the user was performing step-up, the challenge result does not automatically revive the old session.

### Pending action

A pending action should hold references to server-validated data, for example:

- Subject ID and session ID/family.
- Action type and resource ID.
- Tenant or account scope.
- Transaction digest, amount/recipient, or canonicalized critical content.
- Challenge ID and challenge hash/reference.
- Policy version and assurance requirement.
- Created time, expiry, and status.
- Idempotency key.
- Status: PENDING, VERIFIED, EXECUTED, EXPIRED, CANCELLED, or REJECTED.

Do not store unnecessary secret data in the challenge store. If the transaction changes after the user confirms, the digest no longer matches and the system must require re-confirmation.

## 7. Binding step-up to the exact action

Authenticating once per session may not be sufficient to protect transactions. An attacker could wait for the user to complete step-up and then swap the recipient or amount before backend execution.

For actions with specific payloads, transaction binding is needed:

1. Backend canonicalizes the action payload.
2. Compute a digest over security-relevant fields, such as action type, source account, recipient, amount, currency, tenant, and transaction nonce.
3. Attach the digest to the pending action/challenge.
4. Display the canonicalized details to the user before confirmation.
5. After verification, backend only executes a payload whose digest matches the confirmed payload.
6. If any critical field changes, invalidate the old challenge and issue a new challenge.

Example: the user confirms transferring 5,000,000 VND to recipient account A. If the client alters the recipient to B after step-up, the digest differs and the transaction must be rejected or require re-confirmation.

### Do not confuse step-up with transaction signing

Step-up verifies that the user can perform a sufficiently strong authentication. Transaction signing or dynamic linking binds evidence to specific transaction contents. An ordinary passkey assertion does not automatically display and sign transaction fields in a manner the user can independently inspect on every platform.

If regulatory requirements or the threat model demand independent transaction confirmation, an appropriate mechanism is required: trusted display, a transaction authorization protocol, or a dedicated confirmation device. Do not claim that any MFA prompt proves the user approved the exact amount and recipient.

## 8. Step-up with OIDC and SAML

In federated systems, an RP can request the IdP to perform fresh authentication or satisfy a specific assurance context. The RP must verify the returned result; merely sending request parameters does not prove the IdP complied.

### OIDC

Parameters and claims that can be used:

- **max_age:** requires that the time since the user's most recent authentication not exceed the limit; RP must check `auth_time` in the ID token as required.
- **prompt=login:** asks the OP to interact/reauthenticate per OP behavior and profile.
- **acr_values:** requests one or more authentication context classes; RP must know the issuer's semantics and verify the returned `acr`.
- **acr:** claim describing the authentication context class asserted by the OP.
- **amr:** claim describing authentication methods used; values and interpretation must follow the issuer contract.
- **auth_time:** timestamp when the user was authenticated; do not substitute token issuance time.

Illustrative request example:

```text
GET /authorize?
  response_type=code&
  client_id=admin-portal&
  scope=openid&
  max_age=300&
  acr_values=urn:example:assurance:phishing-resistant&
  prompt=login&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE
```

This is an example of parameter semantics, not a universal URI or ACR class. `acr_values` must use values agreed upon with the OP; do not invent class names and assume the IdP understands them. If the IdP does not satisfy the required level, the RP must reject the action or choose a policy-permitted fallback.

### SAML

A SAML `AuthnRequest` can specify `RequestedAuthnContext` and `AuthnContextClassRef`, along with comparison rules per profile. The SP must verify whether `AuthnContext` in the assertion meets the requirement, while also checking issuer, audience, recipient, timestamps, `InResponseTo`, and signature.

Do not merely see an `AuthnContext` URI and conclude high assurance. The SP needs a trustworthy mapping between the class URI, the IdP's policy, and the actually accepted methods.

### Federation does not absolve the RP of responsibility

The RP must:

- Trust only configured issuers.
- Verify signature, audience, expiry, and correlation.
- Verify `auth_time`, `acr`, `amr`, or `AuthnContext` per contract.
- Bind the step-up result to the exact session and pending action.
- Reject stale responses or responses belonging to another transaction.
- Check local authorization after authentication succeeds.

## 9. Session continuity, rotation, and post-step-up limits

A good user experience typically keeps the user within the same application and logical session. However, changing a session's assurance or privileges requires careful management.

### Session continuity

After step-up succeeds:

- Bind the result to the exact subject and session family.
- Record the step-up timestamp, method, and verified assurance class.
- Preserve the original authentication timestamp if no fresh authentication occurred under corresponding semantics.
- Update freshness separately for step-up.
- Allow only actions satisfying policy to use that context.
- Keep idle timeout and absolute lifetime per policy; do not reset absolute lifetime by default.

### Session ID rotation

Session ID may be rotated after step-up when:

- The user's privileges are elevated or security context changes.
- The session ID risks exposure or fixation.
- Policy requires a fresh session credential after reauthentication.

Rotation must be atomic: generate the new ID, transfer verified state, invalidate the old ID, and issue the new cookie. Do not allow the old ID to keep functioning as an unbounded alias. If two requests complete step-up concurrently, only one result is consumed for the pending action.

### Scope and duration of step-up

Do not elevate the entire session to high privilege indefinitely just because the user completed strong authentication once. The context can be scoped:

- By time, e.g., 5 minutes.
- By action type, allowing only the pending operation.
- By resource or tenant.
- By session family and device.
- By transaction digest.
- By policy version.

For extremely sensitive actions, use a one-time step-up bound to a single pending action rather than a shared "stepped-up" flag usable across all requests.

## 10. Fallback, recovery, and challenge refusal

Fallback is where the entire policy is most easily weakened. If a phishing-resistant passkey is required but the user selects SMS OTP when lacking a passkey, the system has downgraded assurance. That is only acceptable if policy allows it and the action remains safe at that level.

### Fallback principles

- Predefine alternative methods and their assurance levels.
- Never silently downgrade from phishing-resistant to phishable OTP.
- Clearly display when an alternative method provides lower protection.
- For actions that cannot be downgraded, route to a controlled support/recovery workflow.
- Require additional verification and notify via registered channels when changing authenticators.
- Apply rate limits, cooldowns, and social engineering controls.
- Audit fallback usage and rationale.

### When the user declines or fails to complete

If the user clicks Cancel, denies a push, or the challenge expires:

- Do not execute the pending action.
- Cancel or retain the pending action for its defined short expiry.
- Do not mark assurance as elevated.
- Limit retry attempts and challenge sending rates.
- Allow the user to return to a safe screen without losing non-sensitive form data.
- If prompt bombing is suspected, halt push notifications and alert per policy.

### Recovery when an authenticator is lost

Recovery must carry assurance commensurate with the account and action. Do not allow resetting a passkey or MFA via email OTP alone if email is a weaker channel and replacing the authenticator unlocks sensitive access.

A workflow may require multiple steps: checking existing sessions/devices, verifying via a backup authenticator, notifying old channels, waiting periods for high-risk changes, and review on anomalous signals. Successful recovery must revoke compromised old credentials/sessions and create an audit trail.

## 11. Preventing replay, race conditions, and challenge abuse

A step-up challenge is a temporary credential. If a challenge is predictable, reusable, or transferable across accounts, an attacker can reuse evidence from another session.

### Challenge requirements

- Generate challenges using a CSPRNG with sufficient entropy.
- Enforce a short expiry tailored to the use case.
- Bind to subject, session/family, client, action, and transaction digest.
- Single-use; atomically consumed on the server.
- Do not let the client alter required assurance or transaction details.
- Do not log raw challenges, assertions, or sensitive tokens.
- Rate limit appropriately by account, session, credential, and source.
- Provide idempotency for action execution, separate from challenge consumption.

### Race conditions

Two requests might concurrently try to use the same challenge or pending action. Transactions/CAS or appropriate locking mechanisms are needed to guarantee:

- Only one request successfully consumes the challenge.
- Pending action transitions from PENDING to VERIFIED only once.
- Financial/privileged action executes only once.
- Network retries do not create duplicate transactions.
- Expired challenges or sessions revoked mid-flow are not accepted.

### Prompt bombing and fatigue

Limit the number of challenges sent within a time window, attach clear context to push requests, support deny/report actions, and halt delivery after repeated rejections. Never use prompt volume as pressure to coerce user approval.

## 12. Java: modeling step-up policy

The example below illustrates a decision based on assurance class, freshness, and session state. Passkey signature, OTP, or token verification must be performed by a specialized library/protocol verifier before constructing `AuthContext`.

```java
import java.time.Duration;
import java.time.Instant;

enum AssuranceClass {
    PASSWORD,
    MFA,
    PHISHING_RESISTANT
}

enum StepUpDecision {
    ALLOW,
    CHALLENGE,
    DENY
}

record AuthContext(
        String subjectId,
        String sessionId,
        AssuranceClass assurance,
        Instant authenticatedAt,
        Instant stepUpAt,
        boolean sessionActive
) {}

record StepUpPolicy(
        AssuranceClass requiredAssurance,
        Duration maxAuthenticationAge,
        boolean transactionBindingRequired
) {}

record ActionContext(
        String action,
        String resourceId,
        String transactionDigest,
        boolean transactionBindingVerified
) {}

class StepUpPolicyEngine {

    StepUpDecision evaluate(
            AuthContext auth,
            StepUpPolicy policy,
            ActionContext action,
            Instant now,
            boolean accountActive,
            boolean authorizationAllowed) {

        if (auth == null || policy == null || action == null || now == null
                || policy.requiredAssurance() == null
                || policy.maxAuthenticationAge() == null
                || !auth.sessionActive()
                || !accountActive) {
            return StepUpDecision.DENY;
        }

        if (!authorizationAllowed) {
            return StepUpDecision.DENY;
        }

        Instant proofTime = auth.stepUpAt() != null
                ? auth.stepUpAt()
                : auth.authenticatedAt();

        boolean assuranceStrongEnough =
                auth.assurance() != null
                && auth.assurance().ordinal()
                        >= policy.requiredAssurance().ordinal();

        boolean proofIsFresh = proofTime != null
                && now.isBefore(proofTime.plus(
                        policy.maxAuthenticationAge()));

        boolean transactionIsBound =
                !policy.transactionBindingRequired()
                || action.transactionBindingVerified();

        return assuranceStrongEnough && proofIsFresh && transactionIsBound
                ? StepUpDecision.ALLOW
                : StepUpDecision.CHALLENGE;
    }
}
```

This is a policy sketch, not a complete authentication library. Enum ordering is illustrative only; production should use an explicit mapping from verified methods to policy classes, avoiding inferring assurance solely from method names. `transactionBindingVerified` must only be set after the backend verifies the digest and challenge; do not accept a boolean from the client. Real authorization must verify resource, tenant, action, and policy within the same decision or a controlled independent step.

### Pseudocode for creating a transaction-bound challenge

```java
// PSEUDOCODE: crypto and persistence functions require secure implementation.
PendingAction pending = actionService.createPending(
        verifiedSubject,
        verifiedSession,
        normalizedAction,
        normalizedResource,
        transactionDigest,
        policyVersion,
        expiresAt
);

byte[] challenge = secureRandomBytes(32);

challengeStore.save(
        hash(challenge),
        pending.id(),
        verifiedSubject.id(),
        verifiedSession.id(),
        transactionDigest,
        requiredAssurance,
        expiresAt,
        "PENDING"
);

return challengeToClient(challenge);
```

Upon receiving the assertion, the server must look up the challenge by hash/reference, verify subject/session/action/digest/expiry, verify authenticator evidence, and transition status from PENDING to CONSUMED in a single transaction. Only then should it update the assurance context and execute the pending action by idempotency key.

## 13. Common implementation mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Checking only an MFA-completed flag | Unknown method and freshness | Store assurance context with source and timestamp |
| Token refresh resets `auth_time` | Old session treated as freshly authenticated | Preserve semantics of `auth_time`, `iat`, and `stepUpAt` |
| Accepting OTP for a phishing-resistant policy | Attacker relays OTP in real time | Choose authenticator matching required assurance |
| Successful step-up auto-grants admin | Authentication confused with authorization | Check permissions per action/resource/tenant |
| Challenge not bound to session | Assertion transferable across sessions | Bind subject, session, and client |
| Challenge not bound to transaction | Payload modifiable after authentication | Immutable transaction digest and pending action |
| Reusable challenge | Assertion replay or duplicate confirmation | Expiry, one-time consume, and anti-replay |
| Client submits assurance level | Attacker self-asserts high level | Create context only after protocol verification |
| Requesting `acr_values` without checking `acr` | IdP does not comply yet RP lets it pass | Verify returned claims and issuer contract |
| Trusting `amr` without mapping | Misinterpreting method or assurance | Controlled issuer-specific mapping |
| Repeated push prompts | MFA fatigue and prompt bombing | Rate limit, number matching, reject/report |
| Silent fallback downgrade | Bypasses initial protection requirements | Explicit fallback policy and audit |
| Two requests consume same challenge | Action executes twice | Transaction/CAS and idempotency |
| Session revoked mid-challenge | Old challenge revives access | Re-check session/account before execution |
| Not rotating session after privilege elevation | Session fixation or stale context remains usable | Atomic rotation when required by policy |
| Missing recovery path | Legitimate users locked out or support social engineered | Commensurate assurance recovery, review, and audit |
| Relying solely on IP/device signal | False positives for legitimate users | Evaluate multiple signals; do not treat one weak signal as conclusive |
| Logging challenges/tokens/assertions | Leakage of temporary credentials | Redaction, access control, and short retention |

## 14. Step-up authentication test matrix

| Case | Action/data | Expected result |
| --- | --- | --- |
| Sufficient and fresh assurance | Perform action per policy | No new challenge required; still check authorization |
| Weak assurance | Password-only session, action requires phishing-resistant | Require appropriate step-up |
| Stale assurance | Passkey used beyond freshness window | Require reauthentication |
| Suspended account | Cookie still valid but account SUSPENDED | DENY |
| Session revoked mid-challenge | Revoke session before callback | Challenge not accepted to continue |
| Expired challenge | Submit assertion after expiry | Reject |
| Challenge replay | Resubmit consumed assertion/challenge | Reject |
| Wrong subject | Challenge belongs to user A, assertion/session of user B | Reject |
| Wrong session | Challenge belongs to session A, callback to session B | Reject |
| Wrong WebAuthn origin/RP ID | Assertion from another origin or RP ID | Reject |
| Invalid passkey signature | Tampered authenticator/client data | Reject |
| Missing user verification | Policy requires UV but assertion lacks UV flag | Reject |
| Relayed OTP | OTP used from another session or after expiry | Reject by binding/expiry |
| Push denied | User selects Deny | Do not execute pending action; record risk event |
| Prompt rate limit exceeded | Sending too many challenges | Throttle or block per policy |
| Transaction amount changed | Amount differs from confirmed digest | Reject and require new challenge |
| Transaction recipient changed | Recipient differs from confirmed digest | Reject and require new challenge |
| Concurrent consumption | Same challenge submitted simultaneously | Only one request succeeds |
| Retry after response timeout | Client resends execution request | Idempotency prevents duplicate action |
| Authorization fails after step-up | User strongly authenticated but lacks permission | DENY |
| OIDC `auth_time` too old | IdP returns ID token older than `max_age` | RP rejects step-up |
| OIDC `acr` unmet | OP returns lower class than required | RP rejects or uses policy-allowed fallback |
| SAML `AuthnContext` mismatch | Assertion does not satisfy `RequestedAuthnContext` | SP rejects action |
| Fallback weaker than policy | User chooses SMS when action mandates phishing-resistant | Disallow downgrade |
| Logout while pending | User logs out before challenge completes | Cancel pending action and reject callback |
| Credential revoked | Passkey deleted/revoked before verification | Reject assertion by credential status |

Beyond unit tests, run integration tests covering multiple tabs, devices, delayed callbacks, clock skew, IdP outages, credential rotation, account suspension, transaction retries, and session revocation. Verify audit logs do not contain raw challenges, OTPs, tokens, cookies, or biometric data.

## 15. Step-up design checklist

Before deploying, answer:

1. **Action:** Which actions require additional assurance? What is the consequence of abuse?
2. **Current context:** By what method, when, and from what source was the current session authenticated?
3. **Required assurance:** Is MFA, phishing resistance, user verification, or transaction confirmation required?
4. **Freshness:** How fresh must evidence be? Are `auth_time` or `stepUpAt` used with clear semantics?
5. **Authenticator:** Which methods satisfy requirements? Are fallbacks and assurance mappings clear?
6. **Challenge:** Does the challenge have sufficient entropy, expiry, one-time use, and rate limiting?
7. **Binding:** How is the challenge bound to subject, session, client, action, resource, and transaction digest?
8. **Federation:** How are OIDC `acr`/`amr`/`auth_time` or SAML `AuthnContext` verified?
9. **Session:** Does the session remain valid? Is ID rotation or per-action context scoping needed?
10. **Authorization:** After step-up, does the principal have permission on the specific resource/tenant?
11. **Concurrency:** Are challenge consumption and action execution atomic/idempotent?
12. **Fallback/recovery:** Does it downgrade assurance? Is the lost-authenticator flow strong enough and audited?
13. **Privacy:** Is minimal evidence stored and are logs free of secrets?
14. **Operations:** Are metrics tracked for challenge success/failure, timeouts, denials, prompt fatigue, and revoke latency?

## 16. Practice exercise

An admin application allows employees to log in using a password and TOTP. After login, sessions last 8 hours. Employees can create production API keys, add passkeys, and change recovery email addresses. Currently, the system only checks an MFA-completed flag in the session; this flag persists until logout. The key creation API accepts `projectId` and permissions from the browser after the user completes a push prompt. There is no transaction binding or prompt limit.

**Requirements:**

1. Identify risks of using a single MFA flag for all actions across 8 hours.
2. Determine required assurance and freshness for creating API keys, adding passkeys, and changing recovery email.
3. Design phishing-resistant step-up for creating production keys; explain why TOTP/push does not necessarily meet policy.
4. Describe a challenge bound to subject, session, project, key permissions, and transaction digest.
5. Design a WebAuthn flow with a one-time challenge, origin/RP ID validation, signature verification, and user verification.
6. Propose session continuity/rotation and handling if the account or session is revoked mid-challenge.
7. Design fallback/recovery when a user loses their passkey without silent downgrade.
8. Write tests for replay, concurrent requests, changing project/permissions after step-up, prompt bombing, stale `auth_time`, and authorization failure.

**Self-assessment hints:** Step-up must elevate the exact missing evidence for the exact action. Assurance needs a verified source and timestamp; challenges must be single-use, bound to session and payload; authorization is still checked afterward. A past MFA event is not an indefinite license for all sensitive actions.

---

**Key takeaway:** Step-up authentication evaluates **the strength, freshness, and scope of authentication evidence** against the risk of the action. Challenges must be bound to the right subject, session, and transaction; results must be verified and consumed once. Step-up does not replace authorization, does not elevate assurance on token refresh, and must never have a fallback weaker than policy without an explicit decision.

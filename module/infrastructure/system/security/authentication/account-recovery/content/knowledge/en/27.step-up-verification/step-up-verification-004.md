# Step-Up Challenge Creation

## Objectives and Scope

**Step-up challenge creation** is the step where the server creates an additional verification request when the current session's evidence is insufficient for the upcoming action. The challenge specifies what the user must prove, by which method, for which account and action, and within what time window.

In the **Step Up Verification** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this step is especially critical when a user has lost their password, MFA, passkey, or authentication device. A recovery session may be allowed to view recovery progress without yet being allowed to change email, remove MFA, or create a new passkey. Incorrect challenge creation can turn limited access into an account takeover path.

After this lesson, learners should be able to:

- Distinguish a challenge, an authentication response, verified evidence, and an action grant.
- Determine which data the server must decide when creating a challenge.
- Bind a challenge to the exact account, tenant, session, action, and recovery state.
- Design nonces, lifetimes, states, idempotency, and anti-abuse rate limits.
- Create challenges for appropriate methods without automatically downgrading requirements when a user loses a factor.
- Handle challenge storage and notification delivery in multi-node systems.

The APIs, state names, data structures, and timelines below are illustrative designs. Profiles like `PREEXISTING_PASSKEY_UV` are internal policy names and do not by themselves prove compliance with a specific AAL or regulatory standard.

## 1. Creating a Challenge Is Not Successful Authentication

### 1.1. Four Objects to Keep Separate

| Object | Example | Meaning |
| --- | --- | --- |
| Challenge | Requiring a registered passkey to verify removing an MFA factor | Server is requesting additional evidence |
| Authenticator response | WebAuthn assertion, TOTP code, push response | Untrusted data prior to verifier checks |
| Verified evidence | Result after checking credential, subject, timestamp, and required attributes | Records an accepted authentication event |
| Action grant | Short-lived permission to perform the exact pending MFA removal | Result of applying policy to evidence and current state |

An HTTP response saying "challenge created" must not update the session to `mfaVerified=true`. Likewise, successfully sending an SMS only reflects delivery status; it does not prove the recipient controls the channel and answered correctly.

OWASP recommends re-authentication after risk events, including account recovery, and before sensitive operations. That does not mean every additional verification request is permitted to use the same mechanism. [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#reauthentication-after-risk-events)

### 1.2. Challenges Have Two Layers

At the business layer, a challenge is a record containing purpose, bindings, policy, expiration, and state. At the protocol layer, it may contain a random value for the authenticator to sign, or a reference to a method awaiting verification.

Not every method uses a nonce in the same way:

- WebAuthn takes an RP-generated random challenge to produce an assertion.
- With TOTP, the server creates a code-checking context; the TOTP app still computes the code from its secret and time, rather than signing an application business nonce.
- With passwords, the server requests re-verification of the existing credential; it does not generate a new password as the answer.
- With out-of-band codes, the server generates a secret transmitted over a policy-accepted channel.

A record named `challenge` does not automatically give every method phishing resistance or transaction-content signing.

## 2. Start from the Protected Action

Suppose a user still has a valid passkey but lost the device containing TOTP. They want to remove the old TOTP credential from the account.

A sound flow may look like:

1. The server receives the intent to remove that exact credential and creates an `actionContext`.
2. The server determines the current session does not yet satisfy conditions for the operation.
3. Policy permits using a passkey bound to the account through a trusted process.
4. The server creates a challenge solely for this `actionContext`.
5. Only after the assertion is checked does the server evaluate granting permission to perform the operation.

A dangerous flow sends a code to a new email address entered by the requester, then uses that code to allow removing the old TOTP. The requester only proved they can read the new mailbox; the relationship to the account owner has not been established.

Therefore, the design must follow this order:

```text
Action to protect
    -> evidence requirement
    -> eligible method and credential
    -> bound challenge
    -> response checked by verifier
    -> grant decision
```

Do not start with the question "what kind of code can the system send?" and apply that same code type to all operations.

## 3. Which Inputs May Influence the Challenge?

### 3.1. Separating Client Data from Server Decisions

| Data | Trusted Source for Decision | Client Role |
| --- | --- | --- |
| Account, tenant | Server-established principal or recovery context | Must not change subject via an arbitrary `accountId` |
| Action and target resource | Action context authorized and ownership-checked by server | Sends intent; server validates and stores canonical version |
| Required evidence level | Policy based on action, risk, and account state | Must not self-select `requiredAssurance=LOW` |
| Usable methods | Set of policy-permitted methods and current credentials | May indicate preference within the permitted set |
| Code delivery address | Channel with appropriate binding and provenance | Must not swap delivery channel for a new email or phone string |
| TTL, attempt count | Server-managed configuration | Displays only the expiration returned by the server |
| IP, User-Agent, device | Signals whose origin and reliability are evaluated | May supply reference data; cannot self-assert trusted device |

For recovery without a full login session, the server can use a restricted `recoveryContext`. This context must bind the account and recovery workflow beforehand; knowing an email or guessing an account ID is insufficient to access step-up APIs intended for established sessions.

### 3.2. Check Authorization Before Creating a Challenge

Creating a challenge can trigger side effects: sending notifications, incurring costs, disclosing credentials, or superseding a pending request. Therefore, the server must check creation authorization right at the creation endpoint.

For instance, a member of tenant A must not create a challenge targeting a credential belonging to tenant B. Removing someone else's MFA also does not become valid merely because the requester is willing to authenticate themselves.

The challenge creation step checks eligibility to initiate the action. The execution step must still re-check current permissions; permissions may be revoked while the user is verifying.

## 4. Lock In Policy Before Generating Protocol Data

### 4.1. Allowed Method Set Is a Policy Output

A conceptual expression:

```text
eligibleMethods =
    methods meeting action requirements
  INTERSECT methods currently usable for the account
  INTERSECT methods accepted in the current recovery state
  INTERSECT methods satisfying tenant and risk constraints
```

If a profile requires combining multiple pieces of evidence, policy must describe that combination and independence conditions. Do not treat entering the same password twice as two factors; nor treat two channels sharing a recovery path as independent.

Illustrative policy example:

```yaml
action: REMOVE_MFA_CREDENTIAL
requiredEvidenceProfile: PREEXISTING_PASSKEY_UV
allowedMethods:
  - WEBAUTHN_ASSERTION
requireUserVerification: true
allowCredentialBoundInCurrentRecovery: false
allowRecoveryRestrictedSession: true
onNoEligibleCredential: ROUTE_TO_RECOVERY_REVIEW
```

In this example, a restricted recovery session is only allowed to initiate an appropriate challenge. It does not yet have permission to remove MFA, and the flag allowing initiation does not bypass security hold checks or session scope checks.

### 4.2. Having No Eligible Method Is a Valid Outcome

When the user loses all methods meeting policy, the server should not automatically switch from passkey to email OTP for completion convenience. The outcome may be transitioning to a dedicated recovery workflow, awaiting appropriate identity verification, or placing the operation into a pending review state.

Recovery paths need clear completion criteria to avoid the loop "to recover a factor, you must use the lost factor." However, breaking that loop by silently accepting a weaker channel changes the trust model and must be designed as an intentional policy.

A credential newly created during an incomplete recovery is not by itself sufficient to approve that same recovery. After a valid recovery process concludes, policy may permit the new credential for certain actions; this decision must rest on explicit state and provenance.

## 5. Binding: A Challenge Must Belong to the Exact Context

### 5.1. Bindings to Store

| Binding | What to Specify | Attack or Confusion Prevented |
| --- | --- | --- |
| Subject | Internal account ID and tenant | Using B's evidence for account A |
| Session context | Server-managed authentication context | Transferring a challenge to an unauthorized session |
| Purpose | E.g., `REMOVE_MFA_CREDENTIAL` | Using data-viewing verification to swap a factor |
| Action context | Target resource and critical operation data | Verifying to remove factor X while executing removal of factor Y |
| Policy snapshot | Policy version and locked-in requirements | Switching methods or dropping UV after issuing the challenge |
| Security state | Account security version, recovery context, and relevant holds | Using a challenge created before a revocation event |
| Protocol context | Nonce, RP ID, origin config, or provider transaction | Accepting a response from a different ceremony |

An unpredictable `challengeId` only resists enumeration. It does not replace the bindings above. Endpoints checking status or submitting responses must still verify the caller is authorized to access that challenge.

### 5.2. Keep Action Context Immutable

Example of a server-side operation record:

```json
{
  "actionContextId": "act_opaque_reference",
  "accountRef": "acct_internal_reference",
  "tenantRef": "tenant_internal_reference",
  "action": "REMOVE_MFA_CREDENTIAL",
  "targetCredentialRef": "totp_credential_17",
  "version": 3,
  "status": "AWAITING_STEP_UP"
}
```

The challenge references that exact `actionContextId` and `version`. If the user switches to removing a different credential, the server creates a new context or increments the version and invalidates obsolete challenges.

A digest of canonicalized data can also be stored to detect discrepancies between steps. The digest must be computed by the server from a stable representation; a hash string sent by the client does not prove the action is unmodified. Hashing also does not make low-entropy personal data secret.

OWASP requires transaction authorization and method selection to be enforced server-side, while protecting transaction data from alteration between steps. The bindings in this lesson are one way to implement those goals for recovery operations. [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)

### 5.3. Session Binding When Sessions Rotate

Do not use IP as the sole session-binding key: mobile networks, VPNs, and NAT can change IPs or put many users behind one IP. Raw session cookies should also not be copied into challenge records.

A design can use a server-managed `sessionContextRef`. If a session cookie undergoes controlled rotation within the same workflow, the server decides which context inherits the challenge. Upon logout, session revocation, or compromise events, related contexts must be invalidated per policy.

Do not automatically share all challenges across an entire session family. Inheritance scope must be explicitly defined to prevent another session from receiving permissions from a sensitive request it did not initiate.

## 6. Generating Nonces and Separating Public Data from Secrets

### 6.1. Nonces Must Be Server-Generated Using a CSPRNG

For cryptographic challenges, use a secure random number generator. Never derive nonces from timestamps, account IDs, sequence numbers, IPs, or hashes of predictable values.

The Java example illustrates only random value generation, not a complete step-up service:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class ChallengeRandom {
    private static final SecureRandom RANDOM = new SecureRandom();

    private ChallengeRandom() {}

    public static String randomBase64Url32Bytes() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }
}
```

The illustrative design uses two independent generations: one value for the lookup ID and one value for the WebAuthn nonce. Do not use a public random value as an OTP secret or recovery token in another step.

WebAuthn requires challenges to have sufficient entropy to prevent guessing, recommends at least 16 bytes, and requires the RP to verify the challenge when validating the assertion. The 32-byte example here is an implementation choice. Server-side expiration tracking is still needed alongside the nonce. [W3C — WebAuthn, Cryptographic Challenges](https://www.w3.org/TR/webauthn-3/#sctn-cryptographic-challenges)

### 6.2. Not Every Value Needs the Same Hiding Rules

| Value | Returned to Browser? | Primary Protection |
| --- | --- | --- |
| WebAuthn nonce | Yes, it is a public ceremony input | Unpredictability, binding, and exact matching |
| Challenge ID | Yes, to reference the request | Do not grant authority merely for knowing the ID; check context |
| Out-of-band code | Do not return in the creation response to the party being asked to prove the channel | Deliver over selected channel, protect secret, limit attempts |
| TOTP seed | No | Manage as a credential secret; never place in new challenges |
| Current password | No | Collect only via protected flow and proper verifier |
| Session secret | Do not copy into challenge payload | Separately managed cookie or session mechanism |

Plainly hashing a short code does not stop exhaustive guessing of the code space if the database leaks. For server-generated codes requiring comparison, one approach is storing an HMAC bound to the challenge and purpose using a key outside the challenge data store. This approach still requires key management, constant-time comparison, and online attempt limits.

Do not apply this transient OTP storage approach to long-lived TOTP secrets. TOTP verifiers have separate seed storage and usage requirements.

## 7. Generating Method-Specific Parameters

### 7.1. WebAuthn Assertion

At creation, the server selects credentials belonging to the right account and meeting policy, generates a nonce, saves the context, and returns request options. Examples of data to lock down:

- `rpId` taken from trusted RP configuration matching the environment and tenant.
- `challenge` as the ceremony's fresh nonce.
- `allowCredentials` filtered by subject and policy if the flow uses an explicit credential list.
- `userVerification` reflecting the action's requirement, e.g., `required`.
- Allowed origins list kept at the verifier; never read directly from the request body to dynamically permit new origins.

Do not treat `Host` or unauthenticated forwarded headers as arbitrary RP configuration sources. A wrong trust boundary at a reverse proxy can cause configuration to be derived from caller-controlled data.

Requiring UV in request options does not replace checking the UV flag at the verifier. The verifier must also check challenge, origin, RP ID, credential, signature, and protocol conditions. UP does not substitute for UV. [W3C — Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion)

Binding the challenge to an action on the server prevents out-of-scope assertion reuse. That alone does not prove the user saw and understood every detail of the operation on a trusted screen. If transaction content confirmation is needed, appropriate display and confirmation steps must be designed.

### 7.2. TOTP or Password Re-Verification

The server creates a pending verification record for the current credential; never send the TOTP seed or password hash to the client. Changing `method` in the verify request must not turn a password challenge into a TOTP challenge or vice versa.

For TOTP, replay protection state must be bound to the credential and valid code time-step, not just a challenge ID. Marking only individual challenges as used allows the same code to pass two challenges created close together.

According to NIST, an OTP must be accepted only once within its validity window; manually entered codes are not considered phishing-resistant. Therefore, binding TOTP to `actionContextId` on the server does not create cryptographic binding between the code and the action payload. [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/)

### 7.3. Out-of-Band Codes, Push, and Recovery Codes

When policy permits out-of-band mechanisms, the server selects an endpoint with appropriate binding, generates a secret or creates a provider transaction per the provider's protocol, and stores a delivery reference. The creation response returns only necessary metadata, such as the masked channel and sending status.

Do not include email in strong step-up methods by default. NIST does not allow email as out-of-band authentication within that requirement scope, while distinguishing email confirmation codes and recovery codes from that authentication process. If an application uses email in recovery, it must preserve the proper role and limits of that evidence. [NIST SP 800-63B-4 — Out-of-Band Devices](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#out-of-band-devices)

For push notifications, bind the prompt to the exact transaction and account, rate-limit frequency, and clearly display the purpose to reduce habitual approval. Do not treat the provider accepting the request as user authentication.

Previously issued recovery codes can also be input to a dedicated recovery branch. Never generate a new recovery code and then ask the caller to re-enter that exact code returned in the response to prove account ownership.

## 8. What Should a Challenge Record Contain?

A server-side record may look like the following. Names and IDs are illustrative values:

```json
{
  "challengeId": "opaque_random_challenge_id",
  "accountRef": "acct_internal_reference",
  "tenantRef": "tenant_internal_reference",
  "sessionContextRef": "ctx_internal_reference",
  "recoveryContextRef": "recovery_internal_reference",
  "actionContextId": "act_opaque_reference",
  "actionContextVersion": 3,
  "purpose": "REMOVE_MFA_CREDENTIAL",
  "method": "WEBAUTHN_ASSERTION",
  "requiredEvidenceProfile": "PREEXISTING_PASSKEY_UV",
  "requireUserVerification": true,
  "policyVersion": "recovery-policy-v12",
  "accountSecurityVersion": 41,
  "credentialSetVersion": 8,
  "eligibleCredentialRefs": ["passkey_credential_9"],
  "protocolContext": {
    "rpId": "accounts.example.com",
    "webauthnChallengeB64": "base64url_encoded_random_nonce"
  },
  "createdAt": "2026-11-23T09:00:00Z",
  "expiresAt": "2026-11-23T09:05:00Z",
  "attemptBudgetRef": "budget_internal_reference",
  "status": "ACTIVE",
  "version": 1
}
```

Do not return this entire record to the browser. Internal account references, detailed policy, counters, and internal states are not default UI data.

Versions help detect changes between creation and verification. In a conservative design, any relevant change in the credential set invalidates older challenges. Other designs may version per specific credential, provided invalidation rules are enforced consistently.

The policy snapshot retains locked-in requirements, but it is not a license to ignore current policy. If a newer policy is stricter, the account is placed on hold, or the credential is revoked, the verifier must re-evaluate or require creating a new challenge per defined rules.

A signed token can carry part of the context, but the signature only protects token integrity. It does not guarantee the token is unused, the session is unrevoked, or the action remains valid. Single-use enforcement and immediate revocation still require server-side state or an equivalent mechanism.

## 9. Lifecycle, TTL, and Single-Use Enforcement

### 9.1. Illustrative State Model

```mermaid
stateDiagram-v2
    [*] --> PENDING_DELIVERY: Created for delivery-based method
    [*] --> ACTIVE: Created for WebAuthn or credential entry
    PENDING_DELIVERY --> ACTIVE: Ready to accept response per protocol
    PENDING_DELIVERY --> DELIVERY_FAILED: Cannot deliver
    PENDING_DELIVERY --> EXPIRED: Expired
    PENDING_DELIVERY --> CANCELLED: Superseded or revoked
    ACTIVE --> SATISFIED: Evidence accepted and recorded atomically
    ACTIVE --> EXPIRED: Expired
    ACTIVE --> LOCKED: Attempt budget exhausted
    ACTIVE --> CANCELLED: Context or security state changed
    SATISFIED --> [*]
    EXPIRED --> [*]
    LOCKED --> [*]
    CANCELLED --> [*]
    DELIVERY_FAILED --> [*]
```

`SATISFIED` means only that the challenge's verification condition was processed successfully. If the system issues an action grant at this step, recording the grant and transitioning state must be consistent. Executing the business action is a separate step that must still check and consume the grant within its scope.

For delivery mechanisms, define precisely when responses are accepted. For instance, a "provider accepted request" callback does not necessarily mean the message reached the user. Delivery status must never be used as authentication evidence.

### 9.2. The Server Decides Expiration

The five-minute TTL example in this lesson is not a default for every method. TTL must fit the protocol, security requirements, delivery latency, and usability.

One design can compute:

```text
expiresAt = min(
    createdAt + methodTtl,
    actionContext.expiresAt,
    sessionContext.absoluteExpiresAt,
    recoveryContext.expiresAt if present
)
```

Nodes use a consistently managed time source; acceptance decisions must check expiration right at the verification operation. Database TTLs or cleanup jobs are for storage hygiene only, not mechanisms to reject expired challenges.

WebAuthn UI `timeout` or on-screen timers do not replace `expiresAt` on the server. Resending codes, HTTP retries, or delayed callbacks also must not silently extend lifetime indefinitely.

### 9.3. Single-Use Must Withstand Concurrent Requests

Checking "status is ACTIVE" followed by updating in two separate operations can allow two requests to win. Accepting evidence needs transactions, compare-and-set, or equivalent atomic mechanisms checking version and expiration.

Challenge creation must prepare the fields needed for that step. Even a strong random nonce is insufficient if the verifier ignores used states or the execution endpoint ignores action binding.

## 10. Creation API: Return Enough to Proceed, Not Early Authorization

### 10.1. Illustrative Request

```http
POST /v1/step-up/challenges HTTP/1.1
Content-Type: application/json
Idempotency-Key: random-client-request-reference
X-CSRF-Token: session-bound-csrf-token

{
  "actionContextId": "act_opaque_reference",
  "preferredMethod": "WEBAUTHN_ASSERTION"
}
```

The example assumes the API uses session cookies, so appropriate CSRF protection is required. APIs using other mechanisms require protections matching how credentials are sent. The challenge nonce does not replace the CSRF token.

The server resolves account and tenant from the authenticated context, verifies permissions against the action context, and only then processes `preferredMethod`. The client must not send extra fields to disable UV, switch accounts, or alter limits; the schema should strictly control accepted fields.

Do not use GET to create challenges with side effects. Also limit request size and in-flight requests so the endpoint does not become a resource-exhaustion vector.

### 10.2. Response for WebAuthn

```http
HTTP/1.1 201 Created
Cache-Control: no-store
Content-Type: application/json

{
  "challengeId": "opaque_random_challenge_id",
  "status": "ACTIVE",
  "expiresAt": "2026-11-23T09:05:00Z",
  "actionSummary": {
    "type": "REMOVE_MFA_CREDENTIAL",
    "label": "Remove old authenticator app"
  },
  "method": "WEBAUTHN_ASSERTION",
  "publicKey": {
    "challenge": "base64url_encoded_random_nonce",
    "rpId": "accounts.example.com",
    "allowCredentials": [
      {
        "type": "public-key",
        "id": "base64url_encoded_eligible_credential_id"
      }
    ],
    "userVerification": "required",
    "timeout": 120000
  }
}
```

The nonce and credential ID strings in the example are placeholders, not directly runnable data. JSON is the application API's transport format; on the browser side, byte fields must be converted to the types WebAuthn expects using appropriate conversion helpers or libraries. The meaning of request option fields is described in the browser API documentation. [MDN — PublicKeyCredentialRequestOptions](https://developer.mozilla.org/en-US/docs/Web/API/PublicKeyCredentialRequestOptions)

`timeout` in the example is a 120-second UI wait hint; browsers may adjust it, while the server enforces its own absolute limit. If the UI times out, the client must not alter timeout or TTL to refresh an old challenge; it must follow the server's retry or recreation rules. [MDN — timeout](https://developer.mozilla.org/en-US/docs/Web/API/PublicKeyCredentialRequestOptions#timeout)

Never include `stepUpPassed`, higher-privilege access tokens, or action grants in the creation response. For methods requiring message delivery, the API can return `202 Accepted` and `PENDING_DELIVERY`, paired with an authorization-checked status endpoint.

## 11. Processing Sequence and Transaction Boundaries

### 11.1. Creation Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Step-up API
    participant P as Policy & Risk
    participant D as State Store
    participant W as Delivery Worker
    C->>A: Request challenge creation for actionContext
    A->>D: Check principal, action, credential, and versions
    A->>P: Compute evidence requirements and valid methods
    P-->>A: Requirements and policy version
    A->>D: Transaction: re-check versions, idempotency, rate limits
    A->>D: Save challenge and outbox if delivery needed
    D-->>A: Commit succeeded
    A-->>C: ID, method, status, expiration
    opt Method requires out-of-band message
        W->>D: Pick up committed job
        W->>W: Send via selected channel
        W->>D: Conditionally update delivery status
    end
```

If risk evaluation occurs outside the transaction, re-check relevant versions before committing. Do not hold a database transaction open while waiting on an SMS or push provider.

A code could be sent successfully even if the creation request fails afterward. Therefore, persist the challenge durably before emitting side effects, such as via a transactional outbox. Delivery events should hold minimal data and references; if a worker needs a secret, use encryption or a short-lived secret store rather than logging plaintext codes or sending them to analytics systems.

### 11.2. Pseudocode for Decision Logic

```text
createChallenge(request, callerContext):
    enforceRequestProtectionAndSizeLimit(request, callerContext)
    principal = requirePermittedSessionOrRecoveryContext(callerContext)
    action = loadAndAuthorizeActionContext(principal, request.actionContextId)

    snapshot = loadAccountSecurityAndCredentialSnapshot(principal, action)
    decision = evaluateStepUpPolicy(action, principal, snapshot)

    if decision.requiresHold:
        return actionPendingReview()

    method = chooseWithinAllowedMethods(decision, request.preferredMethod)
    if method is absent:
        return recoveryRouteWithoutDowngradingPolicy()

    candidate = prepareMethodContextWithSecureRandom(method, decision, snapshot)

    transaction:
        recheckActionAndSecurityVersions(action, snapshot, decision)
        existing = findScopedIdempotencyRecord(principal, request.idempotencyKey)
        if existing exists:
            requireSameCanonicalRequest(existing, request)
            requireCurrentCallerCanStillAccess(existing.challenge)
            return existingPublicCreationResultWithoutNewSideEffects()

        reserveCreationBudgetAtomically(principal, action, method)
        enforceActiveChallengeRule(principal, action)
        insertChallenge(candidate)
        saveScopedIdempotencyRecord(request, candidate)
        insertDeliveryOutboxIfNeeded(candidate)
    commit

    return minimalPublicCreationResult(candidate)
```

Functions in the pseudocode represent design responsibilities, not a ready-made library. If the transaction rolls back, no new message may be sent based on the uncommitted candidate. Generating a nonce and discarding the candidate upon hitting an idempotent retry does not make that nonce a valid challenge.

## 12. Idempotency, Multiple Tabs, and Anti-Abuse

### 12.1. Retries Must Not Create Extra Verification Requests

A user clicking again due to a slow network should not receive five different pushes or five SMS messages. An idempotency key must be scoped at least by caller context and endpoint, while storing a fingerprint of the server-canonicalized request.

| Scenario | Illustrative Handling |
| --- | --- |
| Same key, same context, and same request | Return stored creation result; do not send again |
| Same key but different action or method | Reject conflict; do not reinterpret key |
| Same key but caller context no longer valid | Do not return data merely because the key matched |
| Key's challenge expired or terminated | Return appropriate status; require a new key to restart |
| Two concurrent requests using the same key | Unique constraint or atomic mechanism yielding a single result |

Creation idempotency is not verification idempotency or business-action idempotency. Do not return a still-usable grant simply because the client replayed an old challenge-creation request.

### 12.2. Multiple-Challenge Rules Must Be Intentional

One option is permitting only one active challenge per `(account, sessionContext, actionContext, purpose)`. Upon replacement, the old challenge transitions to `CANCELLED`; attempt budgets and delivery limits remain preserved within appropriate scopes.

This rule requires locking or consistent constraints so two nodes do not both create two active records. If an application permits multiple concurrent challenges, each challenge must still have its own nonce and state, and aggregate limits must not multiply with challenge count.

An attacker holding a stolen session might repeatedly replace challenges to harass the legitimate user. Therefore, replacement and cancellation also need permission checks, cooldowns, and limits; do not allow untrusted operations to bulk-invalidate legitimate workflows.

### 12.3. Limits Must Outlive a Single Challenge Lifecycle

Separate budgets should be considered:

- Challenge creation rate by account, session context, tenant, and access source.
- Active challenge count and storage cost.
- Send rate, resend rate, and cost by channel or provider.
- Verification attempts by credential, account, and time window.
- System-wide abuse signals, such as multiple accounts targeted from the same source.

IP is an auxiliary signal; limiting solely by IP can affect users behind shared NAT while missing distributed attacks. Conversely, hard-locking an account solely from challenge creation requests can create denial-of-service conditions.

NIST also requires preserving failed-attempt counters when generating a new out-of-band secret. [NIST — Out-of-Band Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#out-of-band-verifiers)

Resending codes must follow clear rules: resend the same still-valid secret, or replace it with a new secret and invalidate the old one. Neither approach may reset the attempt budget or extend the process indefinitely. With providers lacking idempotency support, workers may send duplicates after ambiguous errors; the design must tolerate that possibility rather than promising strict exactly-once delivery.

## 13. Integration with Recovery and Session Controls

### 13.1. Track Credential Provenance

Consider the following sequence:

```text
09:00  Account begins recovery due to lost TOTP.
09:02  A new email is entered during recovery.
09:03  Requester proves ability to read the new email.
09:04  Requester asks to remove the old TOTP.
```

The evidence at 09:03 is not by itself sufficient for the operation at 09:04. When creating a challenge, policy must know which channels existed before recovery, which were newly added, what trust basis bound them, and whether they remain in a restricted window.

If a previously registered backup passkey exists and still satisfies policy, the system can create an assertion challenge for that passkey. If no suitable method remains, transition to dedicated recovery and maintain the current session's restrictions.

Do not force every account to supply government IDs when the service has never established an appropriate identity binding. Identity verification for recovery needs a matching baseline and data protection policy, not a catch-all patch for every failed challenge.

### 13.2. Creation Must Prepare for Revocation

While a challenge is alive, a password reset, passkey revocation, permission change, or compromise report may occur. Verification and execution steps must detect these changes using current state and stored versions.

If policy requires rotating the session after successful step-up, transferring authority to the new session must be server-controlled. Never let the client carry a challenge across to an arbitrary cookie or recovery context.

For removing MFA after recovery, the system may still apply waiting periods, notifications via existing channels, or risk review requirements. A valid challenge does not automatically clear these conditions and does not grant higher privileges to other sessions on the account.

## 14. Errors and Operational Data

### 14.1. Error Contracts Must Distinguish Operational Causes

| Scenario | Server Decision | Appropriate Message for User |
| --- | --- | --- |
| Invalid caller context | Do not create challenge | Prompt to restart an appropriate session |
| Action context lacks permission or does not belong to caller | Deny access | Do not disclose another user's resources |
| No method satisfies policy | Do not automatically downgrade requirements | Guide to permitted recovery or support |
| Account has an active hold | Maintain hold | Inform that the operation awaits additional conditions |
| Creation or delivery rate limit exceeded | Create no new side effects | State when retry is possible when appropriate |
| Delivery provider failure | Maintain consistent state, bounded retries | Indicate delivery failed; not yet verified |
| Method config or state store unavailable | Do not create an unbound challenge | Report verification temporarily unavailable |

Specific HTTP status codes belong to the system's API contract. Never return exceptions, seeds, OTPs, full credential lists, or internal reasons that aid account enumeration. For public recovery endpoints, specifically examine differences in content, response timing, and side effects between existing and non-existing accounts.

### 14.2. Audit Enough to Investigate, Without Storing Answers

A creation event can log event ID, timestamp, access-controlled challenge reference, action type, method, policy version, decision, and reason code. Accounts and recovery contexts should use internal references per investigation needs, with appropriate retention and read access controls.

Never log passwords, OTPs, TOTP seeds, recovery tokens, raw session cookies, or private keys. Although WebAuthn nonces are public protocol data, there is still no need to dump entire authentication payloads into default logs. Avoid using account IDs or challenge IDs as unbounded-cardinality metric labels.

Useful metrics include creation block rate by reason group, messages sent per challenge, delivery failure rate, challenge expiration rate, and idempotency conflict count. These figures help identify push fatigue, recovery channel spam, or bugs causing users to recreate challenges repeatedly.

## 15. Designs Prone to Vulnerabilities

| Flawed Design | Why It Is Dangerous | Fix at the Creation Step |
| --- | --- | --- |
| Client sends account ID and server directly creates challenge | Wrong subject or cross-tenant access | Resolve subject from trusted context and authorize action |
| Having a session allows picking a new email to receive codes | Session hijacker picks where evidence is sent | Choose only endpoints with binding and provenance meeting policy |
| Losing passkey automatically falls back to any OTP | Lowers protection level of the operation | Recompute eligible methods; if none, use dedicated recovery |
| Storing challenge without storing purpose | Cross-use between data viewing and factor removal | Bind purpose, action context, and version |
| Every resend grants fresh TTL and attempt budget | Extends guessing time and attempts indefinitely | Enforce limits across workflow, account, and credential |
| Only signing a JWT and treating it as single-use | Fails to detect replay or timely revocation | Persist usage state and verify current versions |
| Sending code before saving challenge | Produces messages unbound to a valid record | Commit challenge and outbox before delivery |
| Creation response includes step-up passed flag | Grants authority before evidence exists | Return only data needed to continue the ceremony |
| One successful challenge elevates all sessions | Expands scope beyond initial request | Prepare scoped grant and explicit session rules |

A properly created challenge must have clear answers to seven questions: who is being asked to prove, for which action, using which method and credential, bound to which context, when does it expire, which attempt budget applies, and which events invalidate it. These answers must exist in the server's decision and state before the verification request reaches the user.

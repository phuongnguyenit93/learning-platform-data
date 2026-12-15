# Step-Up Challenge Completion

## 1. Purpose of the Challenge Completion Step

In the **Step Up Verification** chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this lesson focuses on **step up challenge completion**: how the backend receives a response, verifies evidence, and converts the result into permission to perform a specific operation.

Step-up verification is the requirement for additional evidence when the current session does not meet the requirements of an upcoming action. In an account recovery flow, that action may be replacing an authenticator, revoking a device, changing a recovery channel, or re-issuing sensitive access privileges.

Users see "verification succeeded" in just a few seconds, but the backend must process many questions:

- Is the evidence genuinely valid for the method the server required?
- Is the respondent the exact person and session that initiated the operation?
- Did the operation data, credential, or policy change while the user was verifying?
- Has the challenge expired, been cancelled, or already been completed by another request?
- Which operation is the result allowed for, for how long, and how many times?

Running example: **Minh just recovered his account after losing a device**. In the new session, Minh wants to revoke an old login session. Policy permits this action but requires a fresh assertion using a still-trusted passkey. The system must ensure the assertion for revoking an old session does not become permission to change the email, add a passkey, or remove all authentication factors.

State names, APIs, lifetimes, and pseudocode in this lesson are illustrative models. During implementation, adjust them to risk, target assurance level, and actual storage architecture.

## 2. Distinguishing Challenge, Evidence, Grant, and Operation

| Concept | Role | What Must Not Be Inferred |
| --- | --- | --- |
| Challenge | Verification request created by the server, bound to context and purpose | Knowing `challengeId` does not mean account ownership |
| Response evidence | OTP, assertion, verifier output, or authenticated response | Client sending `success: true` is not evidence |
| Authentication event | Record of what the server verified, by which method, and when | A newly issued token does not always mean fresh active authentication |
| Step-up grant | Short-lived, scoped permission issued after completion checks pass | A grant does not automatically elevate all session privileges |
| Protected operation | Business operation being protected, with its own data and state | Challenge completion does not guarantee the operation has executed |

In this lesson, the backend uses a two-step model: **complete the challenge to issue a grant**, then **consume the grant when executing the operation**. Another design may verify and execute the operation immediately in the same transaction, provided equivalent constraints are maintained.

With the two-step model, the completion condition can be expressed as:

```text
COMPLETE = valid evidence
       AND matching subject and session
       AND context still valid
       AND current policy accepts
       AND state transition persisted atomically
```

A successful verifier return satisfies only part of the condition. If the recovery case was just cancelled or the credential was just revoked, the server must not issue a grant merely because the earlier signature check succeeded.

OWASP requires transaction authorization checks to be enforced server-side with a control gate bound to operation execution time. This underpins separating challenge verification from execution authorization. See [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

## 3. Data the Server Must Retain Before Receiving a Response

A challenge should not contain only `id`, `otpHash`, and `expiresAt`. The fields below help the backend know what a response means:

| Group | Illustrative Fields | Purpose |
| --- | --- | --- |
| Subject | `subjectId`, `tenantId` | Blocks using another account's or tenant's challenge |
| Session | `sessionBindingId`, `sessionSecurityVersion` | Binds to the initiating session and its security generation |
| Recovery flow | `recoveryCaseId`, `recoveryCaseVersion` if applicable | Blocks results from a superseded or cancelled case |
| Operation | `operationId`, `purpose`, `targetId`, `operationVersion` | Identifies the exact permission being requested |
| Content | `payloadDigest`, `canonicalizationVersion` | Detects changes to critical data |
| Method | `allowedMethods`, `credentialConstraints`, `requiredEvidence` | Prevents the client from picking a weaker method |
| Security version | `accountSecurityEpoch`, credential binding version | Invalidates results when authentication state changes |
| Timing | `issuedAt`, `expiresAt`, `maximumEvidenceAge` | Bounds response time and evidence freshness |
| Lifecycle | `status`, `stateVersion`, `completedAt` | Controls state transitions and concurrency handling |
| Policy | `policyVersion`, `riskDecisionId` | Explains decisions and enables re-evaluation when needed |
| Anti-abuse | Attempt budget reference, attempts, and send limits | Limits guessing or notification spamming |

`payloadDigest` must be computed by the server from canonicalized data, never trusting an arbitrary client-sent digest. Canonicalization must have deterministic rules for data types, field names, defaults, and schema versions. Hashing two arbitrary JSON strings does not by itself resolve semantic differences.

In Minh's example, part of the context might be:

```json
{
  "operationId": "op-82",
  "purpose": "REVOKE_DEVICE_SESSION",
  "targetId": "device-session-17",
  "operationVersion": 3,
  "accountSecurityEpoch": 42,
  "requiredEvidence": "POLICY_APPROVED_PASSKEY_ASSERTION"
}
```

This is server-side descriptive data. It is not a set of fields the client has authority to alter in the completion request.

If the session ID must rotate during a valid flow, use a server-controlled binding transfer mechanism or cancel and recreate the challenge. Never use a device fingerprint or IP address as a substitute for an authenticated session binding.

## 4. State Machines: Completion Differs from Permission Consumption

### 4.1. Challenge Lifecycle

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PENDING: Wrong evidence, attempt budget remains
    PENDING --> COMPLETED: Valid evidence and context, grant issued
    PENDING --> EXPIRED: Past server deadline
    PENDING --> LOCKED: Threshold reached per policy
    PENDING --> CANCELLED: User cancelled or context invalidated
    COMPLETED --> [*]
    EXPIRED --> [*]
    LOCKED --> [*]
    CANCELLED --> [*]
```

In this model, `COMPLETED` means the completion result was saved and the grant was created in the same transaction. Do not set `COMPLETED` first and then attempt to create the grant via a job that is not guaranteed to succeed.

A single wrong response need not terminate the challenge. The server may allow retries within the permitted budget. However, terminal states must never return to `PENDING` merely because the client clicks submit again.

### 4.2. Grant Lifecycle

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> CONSUMED: Exact operation executed in transaction
    ACTIVE --> EXPIRED: Permission usage window expired
    ACTIVE --> REVOKED: Session, credential, or policy no longer suitable
    CONSUMED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
```

The challenge may remain recorded as `COMPLETED` for audit purposes while the grant is `REVOKED`. There is no need to rewrite history as if verification never happened; what must be blocked is using permission that is no longer valid.

If using an asynchronous verifier, manage per-attempt states such as `SUBMITTED`, `WAITING_PROVIDER`, `VERIFIED`, `REJECTED`. Never let an unbounded "processing" state lock a challenge forever after a worker fails.

## 5. Backend Completion Procedure

### Step 1: Establish a Trusted Request Context

Middleware verifies a valid session or bootstrap session, resolving subject and tenant. Check CSRF protection when the endpoint uses cookies, validate input size and format, and only then proceed to challenge handling.

A bootstrap session may complete only challenges within its granted recovery scope. Having an `accountId` does not make that session a regular application session.

### Step 2: Load the Challenge Scoped to Subject and Session

Verify the challenge exists, belongs to the exact person and exact session, and is in a state allowing processing. Never look up a global ID and return detailed data before checking ownership.

For requests coming from a different session, use a response that does not disclose another person's challenge. Having an unpredictable challenge ID is only an additional layer, not a substitute for access control.

### Step 3: Reserve Budget for One Verification Attempt

Register the attempt atomically so concurrent requests cannot collectively exceed the remaining attempt budget. Attempt-limit data must persist independently of a grant-issuing transaction that might roll back.

One model issues a short-lived `attemptId`, recording the challenge, subject, method, and status. This attempt does not itself grant authority; it only authorizes running one check counted against policy limits.

### Step 4: Verify Using a Server-Permitted Method

The verifier checks the OTP, assertion, or provider result according to the specific method. Do not select the verifier purely based on a client-supplied `method`. If the client is allowed to pick among valid methods, the server must still match the choice against saved policy and current policy.

Do not hold database locks long while calling remote providers or waiting for push approval. Verifier results must be tied to the snapshot and attempt for re-checking before granting permission.

### Step 5: Re-Check Current Context

After the verifier succeeds, start a short transaction. Load and lock necessary state in a consistent order, then re-check:

- Challenge is still `PENDING` and unexpired at decision time.
- Session is active and its binding has not been invalidated.
- Account epoch and credential version still match.
- Operation has not changed target, payload, or version.
- Recovery case, active restrictions, and current policy still permit this step.
- Evidence is sufficiently fresh and satisfies the exact required combination.

This lesson's model checks expiration at the final check inside the transaction. A request arriving at the gateway before the deadline that sits in a queue past the deadline must not be accepted automatically.

### Step 6: Prevent Replay and Atomically Issue the Grant

Mark single-use material as consumed, transition the challenge to `COMPLETED`, create the grant, and write the completion event within the same consistency boundary. Place a unique constraint so one challenge cannot spawn multiple independent grants due to a race condition.

If the replay-protection store, grant store, and business database reside in different systems, explicit coordination design is required. A Java transaction annotation does not make arbitrary remote calls atomic.

### Step 7: Return Result After Commit

The response can inform the client that the challenge is completed and indicate the next step. Never return success before the grant state has committed. Never turn a `grantId` into a credential usable from any arbitrary session.

If the response is lost on the network, the client needs a way to query the result within the same context or retry with idempotency. Completing once does not mean the server may send only one response; what must be bounded is the authorization side effect.

## 6. Method-Specific Evidence Verification

### 6.1. OTP and TOTP

For server-issued codes, verify the exact challenge or designed scope, right channel/credential, validity window, and unused status. Never store short codes in plaintext or rely on a fast unkeyed hash as the sole protection if the datastore leaks.

TOTP is computed from a secret and time-step; it does not inherently carry `operationId`. The server must bind the code submission to a specific challenge and prevent reusing a valid code on another challenge. Simply setting `used = true` on one challenge row is insufficient if the same code is accepted on another row.

A replay-protection key can be based on credential, credential binding version, and matched time-step. Updating this key must be atomic across requests. Clock-skew acceptance windows and duplicate-value handling must be explicitly defined in the verifier.

NIST requires accepting an OTP only once within its validity window and enforcing appropriate attempt limits. For out-of-band authentication secrets, generating a new code must not clear failed-attempt counters. See [NIST SP 800-63B-4, Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/).

OTPs can be phished and relayed in real time. Single-use consumption blocks subsequent replay, but does not by itself guarantee the user understood the exact operation requesting authorization.

### 6.2. Passkeys and Security Keys

For WebAuthn assertions, the verifier must check event type `webauthn.get`, challenge, origin, RP ID, signature, that the credential belongs to the account, and required user presence/user verification flags. The verifier library must implement the full corresponding procedure. See [W3C WebAuthn, Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion).

The server can map a WebAuthn nonce to an immutable operation. The assertion is then bound to the nonce and the backend binds the nonce to the operation. However, this **does not by itself prove the authenticator displayed and the user confirmed every business detail**. If proving exact transaction content confirmation is needed, appropriate display and confirmation capability must be designed.

Registering a new passkey is a different ceremony from an assertion completing step-up. Never accept a registration result as an implicit substitute for a challenge requiring an assertion.

### 6.3. Passwords and Evidence Combinations

If policy accepts a password for a step, use the regular password verifier and create an authentication event with proper context. Do not compare passwords with ad-hoc code in a challenge controller.

A request entering the correct password does not complete an MFA requirement if remaining factors are still missing. The backend must check whether existing evidence in the session remains fresh and suitable to combine with the newly received evidence.

In recovery, a newly created password or factor has provenance that must be examined separately. Completing a challenge with a new authenticator does not automatically clear restrictions arising from weaker recovery evidence.

### 6.4. Push and Asynchronous Callbacks

Notification sent, device received, or user opened the app is not an approval outcome. The backend must receive an authenticated response from the right device or provider, bound to the exact challenge and attempt.

Never trust a browser request carrying `approved: true`. For webhooks, verify provider authentication mechanisms, event replay protection, and exact transaction mapping. If the result arrives after the challenge expired or was cancelled, log only the late arrival event and do not issue a grant.

If the provider times out, the status is unknown or pending, never automatic success. Status can be queried via a trusted server channel and only one final outcome may be locked in.

### 6.5. Authentication via Identity Provider

OIDC provides `max_age` and `auth_time` to handle authentication freshness. Token issuance time `iat` does not replace authentication time `auth_time`. See [OpenID Connect Core, Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

The application must link the request/callback to the pending challenge, verify protocol results, exact subject, freshness, and accepted authentication context. Requesting a strong context does not guarantee the IdP met it; actual outcomes must be checked. Silent SSO may not satisfy requirements for fresh active authentication.

## 7. Granted Permissions Must Be Narrow and Time-Bounded

A grant in the example may carry the following bindings:

```text
grantId:              grant-91
subject:              Minh
sessionBindingId:     binding-24
purpose:              REVOKE_DEVICE_SESSION
operationId:          op-82
operationVersion:     3
targetId:             device-session-17
accountSecurityEpoch: 42
sourceChallengeId:    challenge-56
authenticationEvent:  auth-event-18
expiresAt:            server-computed deadline
state:                ACTIVE
```

This grant does not allow revoking a different target, adding a passkey, or changing a phone number. The backend should not convert it into `mfaCompleted = true` and accept that flag system-wide.

Sometimes a product wants to reuse fresh authentication across a group of operations for a short window. In that case, design an explicit policy covering the operation set, freshness, risk level, and revocation. Never implicitly expand a single-operation grant into general step-up authority.

`grantId` in this model is a lookup identifier; knowing it is insufficient to exercise the permission. Endpoints consuming the grant must still verify the session and all bindings. If choosing a bearer token, design separately for entropy, storage, audience, scope, lifetime, and revocation.

## 8. Illustrative API and Response Semantics

### 8.1. Completion Request

```http
POST /security/step-up/challenges/challenge-56/complete
Content-Type: application/json
Idempotency-Key: 7f4d2d61-a323-4a29-8743-12c9de0e0317
X-CSRF-Token: <token if application uses cookies>
Cookie: session=<current session>

{
  "method": "TOTP",
  "response": {
    "code": "123456"
  }
}
```

This is an example for a challenge permitting TOTP; a challenge using a passkey would have the corresponding WebAuthn response structure. Codes and identifiers in the example are not real secrets.

The body does not need `accountId`, desired permissions, or `success`. The server resolves the subject from the session and the purpose from the stored challenge. The `method` field only describes the response and must be validated against allowed methods.

### 8.2. Response After Issuing a Grant

```json
{
  "challengeId": "challenge-56",
  "status": "COMPLETED",
  "grant": {
    "id": "grant-91",
    "operationId": "op-82",
    "purpose": "REVOKE_DEVICE_SESSION",
    "validForSeconds": 60
  },
  "nextAction": "EXECUTE_PROTECTED_OPERATION"
}
```

`validForSeconds` assists the UI; authoritative validity is still checked by the server. This response confirms challenge completion, not that the old session has been revoked. The client must call the operation endpoint or track the status of an accepted command if the system uses asynchronous processing.

### 8.3. Other Outcomes

| Business Outcome | Client-Side Handling | What the Backend Must Still Guarantee |
| --- | --- | --- |
| Invalid evidence, attempts remain | Allow retry as guided | Failure counter persists even if other transactions roll back |
| Challenge expired or cancelled | Prompt to re-initiate per policy | Never resurrect the old challenge |
| Operation context or data changed | Display the current request again | Never apply old evidence to new content |
| Already completed in a prior request | Display current permitted result | Never issue a second grant |
| Waiting for provider | Poll status or receive updates | Never treat pending as success |
| Rate limit exceeded | Wait as guided or use suitable support branch | Never downgrade verification requirements to resolve errors |

Specific HTTP status codes depend on the API contract. Do not use HTTP 200 with vague messages as an authorization signal. The client reflects state, while the backend retains decision authority.

## 9. Retries, Idempotency, and Concurrent Requests

### 9.1. Retries Due to Lost Responses

Common scenario:

1. The server verifies successfully, creates the grant, and commits.
2. The connection drops before the client receives the response.
3. The client resends the request with the same idempotency key.

The repeated request should not count as a fresh OTP failure if the server can identify it as a retry of the already finalized request. It also must not create another grant or extend `expiresAt` on each retry.

The idempotency record must bind to subject, appropriate session/binding, endpoint, challenge, and request content. Same key with different content must be rejected. If fingerprinting content containing short codes is necessary, use appropriate protection such as a server-side HMAC; do not store plaintext or easily guessable digests and send them to logs.

Returning the prior result must still verify viewing permission and current status. A revoked grant must not be displayed as usable merely because the idempotency record once recorded "success."

### 9.2. Two Valid Requests Arrive Simultaneously

Two tabs may submit valid responses at the same time. Even if both verifiers validate the evidence, the final transaction must allow only one transition from `PENDING` to `COMPLETED`.

Row locks or compare-and-set with `stateVersion` can be used, combined with a unique constraint on `sourceChallengeId` in the grant store. Checking `status` and updating in two statements without concurrency protection is insufficient.

### 9.3. Race Between Verification and Security Changes

One request may be verifying a signature while the user revokes the credential from another device. Therefore, verifier output must include the credential reference and version used. The completion transaction must compare against current state.

Similarly, changing the target or operation payload must render the old challenge unsuitable. The cryptographic signature remaining valid does not confer permission for altered data.

## 10. Java Pseudocode: Atomically Finalizing Completion

The snippet below illustrates a synchronously checked TOTP/WebAuthn flow. This is **Java-syntax pseudocode**, not a class to copy and run as-is. For async push or IdP, waiting for results lives in another process, yet the final checkpoint must remain equivalent.

```java
public CompletionResult complete(
        TrustedContext context,
        UUID challengeId,
        SubmittedEvidence submitted) {

    // Idempotency layer already handled duplicate retries before entering here.
    ChallengeSnapshot snapshot = challenges.loadFor(
        context.subject(), context.sessionBindingId(), challengeId);
    preconditions.checkBeforeVerification(context, snapshot);

    // Persisted independently: rolling back grant transaction does not erase the attempt.
    Attempt attempt = attempts.reserveDurably(context, snapshot);
    VerificationResult checked = verifier.verify(
        snapshot, submitted, attempt.id());

    if (!checked.isValid()) {
        attempts.recordFailureDurably(attempt.id(), checked.reason());
        return CompletionResult.rejected();
    }

    // Do not hold database locks while calling remote verifiers.
    return transactions.execute(() -> {
        AccountSecurity account = accounts.lock(context.subject());
        SessionBinding session = sessions.lock(context.sessionBindingId());
        Challenge challenge = challenges.lock(challengeId);
        ProtectedOperation operation = operations.lock(challenge.operationId());
        CredentialState credentials = credentialStore.lockReferencedBy(checked);
        Instant now = clock.instant();

        require(session.isActiveAt(now));
        require(challenge.status() == PENDING);
        require(now.isBefore(challenge.expiresAt()));
        require(challenge.belongsTo(context));
        require(challenge.accountSecurityEpoch() == account.securityEpoch());
        require(challenge.matchesCurrentSession(session));
        require(challenge.matchesOperation(operation));
        require(checked.matches(snapshot, attempt, challenge));

        // Check policy, recovery restrictions, combinations, freshness,
        // credential binding version, and current validity.
        policy.requireCompletionAllowed(
            account, session, challenge, operation, credentials, checked, now);

        // For OTP: mark moving-factor/secret used within the same transaction.
        // For WebAuthn: update verification state as required by verifier.
        replayProtection.consumeIfRequired(checked, challenge, now);

        StepUpGrant grant = grants.insertUniqueForChallenge(
            challenge, checked.authenticationEvent(),
            expiryPolicy.computeGrantExpiry(challenge, checked, now));
        challenges.markCompleted(challenge.id(), grant.id(), now);
        attempts.markCompletedInTransaction(attempt.id(), grant.id());
        outbox.appendChallengeCompleted(challenge.id(), grant.id(), now);
        return CompletionResult.completed(grant.publicView());
    });
}
```

Assumptions to clarify during implementation:

- `TrustedContext` is built by middleware from verified information, never bound directly from request JSON.
- The `checked` result is produced solely by a trusted verifier. It carries the exact challenge/attempt, credential, and versions verified by the verifier.
- Locked states must sit within an appropriate transaction boundary. Every security-update path must follow the same locking rules or equivalent versioning mechanism.
- `matchesOperation` must check purpose, target, version, and critical data, not only compare `operationId`.
- If `require` fails, no grant is issued; the previously reserved attempt remains recorded. Orchestration must close or expire the attempt if the flow errors after reserving a turn.
- Grant lifetime must remain valid, satisfy evidence freshness limits, and never be extended merely due to retries.
- Outbox guarantees events take effect only after commit and can be replayed safely; consumers still need idempotency.

If a remote verifier can throw errors or time out, handle the attempt state accordingly and never default to granting permission. Do not turn every technical error into "wrong OTP," as that distorts audits and can wrongly lock out users.

## 11. Consuming the Grant at the Protected Operation

The business endpoint needs a separate final checkpoint. In the old-session revocation example, a sound sequence is:

1. Establish the current session and load the grant scoped to the subject.
2. Check that the grant is still `ACTIVE`, unexpired, and bound to the right session/binding.
3. Match `purpose`, `operationId`, target, payload, and version against the operation about to execute.
4. Check business authorization, account epoch, recovery state, and current restrictions.
5. In the same transaction, revoke the exact target session and transition the grant to `CONSUMED`.
6. Record the operation outcome and events to emit post-commit.

Completing a challenge does not bypass other business conditions. If the account is in an email-change waiting period, a grant proving the user just authenticated does not automatically allow skipping that waiting period.

For device revocation, define the true scope: just one session, the related refresh-token family, or every access path of that device. The grant must match the scope the user confirmed. Updating a display label to "logged out" is insufficient if old tokens are still accepted by another service.

### Operations with Side Effects Outside the Database

If an operation must call another system, wrapping `@Transactional` around an HTTP call does not guarantee exactly-once side effects. One can record a command with a unique identifier alongside grant consumption, then use an outbox to dispatch the command.

Consumers must handle duplicates safely via operation ID, store state, and have result reconciliation. If the command runs later, policy must specify whether authorization was delegated at acceptance time or must be re-checked at run time. For high-risk operations, check revocation status and current restrictions at the execution point.

If the external effect occurred but the response was lost, query or reconcile state. Do not solve it by issuing a new grant and calling unconditionally again.

## 12. Sessions, Recovery, and Result Invalidation

Completing step-up does not equate to regenerating a full-privilege session. It may simply create a short-lived grant alongside the current session. If the design genuinely elevates session privilege levels, rotate the session ID or equivalent mechanism, update server-side state, and avoid preserving stale bindings that are no longer suitable.

Events that must be covered in invalidation policies include:

- User logs out or session is revoked.
- Account increments security epoch after a security change.
- Credential used for the challenge is revoked or changes binding version.
- Recovery case is cancelled, disputed, or moved to another review branch.
- Operation changes target or critical data.
- Current policy requires stronger evidence or blocks the operation.

Not every change necessarily invalidates every challenge on the account. However, the system must define the scope explicitly and ensure permission-consuming points actually check that state.

A JWT grant with a valid signature may still be disallowed after a revocation event. Checking only signature and `exp` allows the system to keep accepting the permission until token expiration. Choose a suitable state lookup, security version, or revocation mechanism and define acceptable latency.

A specific rule for recovery: **do not use step-up to legitimize insufficient recovery evidence**. If a requester enrolled a new factor via a compromised channel, re-authenticating with that new factor does not create independent proof of the prior legitimate owner.

## 13. Timeouts and Anti-Abuse

### 13.1. Do Not Collapse All Clocks into One TTL

| Clock | Illustrative Example | Meaning |
| --- | --- | --- |
| Challenge lifetime | 5 minutes | Until when responses are accepted |
| Async attempt lifetime | Per provider and challenge deadline | How long to wait for a result |
| Evidence freshness | Per-operation policy | Whether older evidence is still usable |
| Grant lifetime | 60 seconds | Until when the operation may execute |
| Resend limit | Cooldown interval and total cap | Prevents flooding OTPs/pushes |

Numbers are illustrative only, not default standards. Application challenge lifetimes must not arbitrarily extend OTP or credential validity windows. The backend uses an authoritative clock and clear boundary rules; in this model, reaching `expiresAt` exactly is expired.

When creating a replacement challenge, define whether the old challenge remains valid or is cancelled. Either way, never let "send a new code" clear failure counters, create unlimited attempts, or extend already granted permissions.

### 13.2. Limit Across Appropriate Dimensions

Budgets may be needed per challenge, account, credential, session, and request source. An IP-only counter is easily bypassed with multiple IPs and can burden users behind shared networks.

Budgets must tolerate concurrency and persist when another transaction rolls back. If an invalid submission throws an exception that rolls back the counter too, attempt limiting can become ineffective.

Multiple failed attempts may lock the challenge or credential per policy. Avoid locking an entire account by default solely from unauthenticated public requests, as that easily enables denial of service.

### 13.3. Never Downgrade When a Method Fails

A push provider failing to respond is no reason to accept a newly entered email instead of the required factor. Any alternative method must be permitted by policy and satisfy the operation's requirements.

If the user lost the required factor, transition to an appropriate recovery branch instead of adding a skip button. CAPTCHA, familiar IP, or a device with an old cookie can support risk evaluation, but cannot substitute for mandatory authentication evidence.

## 14. Completion UX Must Reflect True Permissions

The UI should display the action being protected, for example:

> Verify to sign out the session on your old device. This verification applies only to the operation shown.

Device and timestamp details should be presented usefully, while preventing a spoofed user-defined device name from becoming a trusted security prompt. For data-modifying operations, display key fields from the server-side operation.

After challenge completion, an appropriate message might be:

> Verified. You can proceed to sign out the device within the remaining time window.

Only after the business endpoint confirms the effect should the UI show "device signed out." If the operation runs asynchronously, display a processing status and allow checking the outcome.

When a challenge expires, guide recreation per policy. When a code is already used, do not trap users in an infinite loop without explanation. When status cannot be disclosed to a request not belonging to the subject, use a generic public message and retain detailed reason codes in internal logs.

Closing a modal, navigating back, or clicking "cancel" should stay synchronized with the backend. Hiding a modal alone does not invalidate a pending challenge.

## 15. Example Timeline and Edge Cases

### 15.1. A Valid Completion

| Timestamp | Action | Server-Side Result |
| --- | --- | --- |
| 10:00:00 | Minh selects revoking old device session | Creates operation `op-82`, fixes target and version |
| 10:00:01 | Backend requires step-up | Creates `challenge-56`, bound to current binding and epoch 42 |
| 10:00:12 | Minh uses a still-permitted passkey | Verifier validates assertion and produces result for this attempt |
| 10:00:13 | Backend re-checks context | Finalizes `COMPLETED`, creates unique `grant-91` |
| 10:00:20 | Minh proceeds with operation | Backend validates grant and revokes exact target session |
| 10:00:20 | Operation transaction commits | Grant becomes `CONSUMED`, outcome recorded |
| 10:00:22 | Client resends request due to slow network | Returns recorded result; creates no new permission or effect |

### 15.2. Context Changes Before Completion

If at 10:00:11 a security event increments the epoch to 43, an assertion result based on the challenge carrying epoch 42 must not issue a grant. The user must be guided to re-establish context or follow the corresponding handling branch.

If the client changes the target to a different session, the old grant must not be used. If a push approval callback arrives after the user cancelled the challenge, the callback must not revive it.

### 15.3. Behavioral Criteria to Verify During Implementation

1. A challenge from another account or tenant cannot be completed by the current session.
2. A valid response for one challenge grants no permission for another purpose or target.
3. A used OTP cannot issue a grant for another concurrent challenge within the defined replay-protection scope.
4. Two valid concurrent requests create only one grant for one challenge.
5. Retrying the same request does not extend the grant or trigger unnecessary verifier attempts.
6. Same idempotency key with different content is rejected in a controlled manner.
7. Requests arriving before deadline but finalized after deadline do not pass the chosen deadline rule.
8. Revoking session, credential, or changing epoch between verification and commit prevents inappropriate permission issuance.
9. Changing payload or operation version renders prior evidence inapplicable.
10. Losing a response after commit does not force the client to recreate an already executed effect.
11. Provider timeout does not turn into success and does not silently fall back to a weaker method.
12. When the policy store or revocation state is unavailable, privilege-elevating operations halt in a controlled manner.

These are design and acceptance criteria, not a claim that a specific system has been tested.

## 16. Audit and Observability Data

Distinguish events such as `STEP_UP_ATTEMPT_RESERVED`, `STEP_UP_EVIDENCE_REJECTED`, `STEP_UP_CHALLENGE_COMPLETED`, `STEP_UP_GRANT_ISSUED`, `STEP_UP_GRANT_CONSUMED`, `STEP_UP_CONTEXT_INVALIDATED`, and `STEP_UP_PROVIDER_RESULT_LATE`.

Useful details include server timestamp, internal correlation ID, subject/tenant within permitted scope, challenge, operation, method, policy version, and reason code. Never log OTPs, passwords, recovery codes, cookies, grant bearer tokens, or full assertion payloads in routine logs.

Track failure counts, late callbacks, context-change rates, duplicate requests, unused expired grants, and the gap between completed challenges and actually succeeded operations. Measuring only OTP correctness causes operations teams to miss authorization and grant-consumption bugs.

For every completion, it must be traceable: **who was verified, by which method, for which operation, under which context, and how that permission was used or revoked**. This chain of bindings is the foundation for protecting account recovery against replay, purpose substitution, and unintended privilege escalation.

# Step-up Authentication Before Sensitive Actions

A user may have signed in earlier in the day and be using the application normally. When they want to change their password, add a new beneficiary, transfer a large amount of money, export personal data, or modify administrative permissions, the system may need to require re-authentication using a stronger method.

This is **step-up authentication**: requiring the user to prove their identity again or achieve a higher authentication assurance level before a risky action. The goal is to reduce damage when a session or access token is stolen, left unattended on a shared device, or used in a context that is no longer trustworthy.

Step-up does not replace authorization. It only confirms that the principal has met additional authentication requirements. The API must still verify whether the principal has permission to perform the action on the specific object, whether input data is valid, and whether business conditions permit the operation.

For example, Alice has a valid session and permission to create transfer instructions. When she creates a 5,000,000 VND transfer to a saved beneficiary, the app may allow it under current policy. If she changes the beneficiary or increases the amount to 500,000,000 VND, the system may require a passkey or a stronger authentication step. Step-up evidence must bind to the exact transaction Alice sees and confirms; if she merely re-authenticates generically and then all subsequent operations are permitted, an attacker could alter the transaction details after the authentication step.

## 1. When is step-up authentication needed?

A successful login proves credentials were accepted at a point in time. It does not guarantee the user still controls the device, the session has not been hijacked, or the current action is low risk. Step-up adds proof close to the time of action execution or requires a higher level of assurance.

Scenarios commonly considered:

- Transferring money, issuing refunds, creating new beneficiaries, or changing payment details.
- Changing password, email, phone number, MFA methods, or account recovery details.
- Creating, viewing, downloading, or rotating API keys, signing keys, certificates, and secrets.
- Assigning admin roles, granting permissions, modifying policies, or inviting high-privilege members.
- Bulk exporting personal, financial, or internal data.
- Deleting a tenant, locking an account, deleting data, or performing hard-to-reverse operations.
- Signing in from a new device, location, or anomalous behavior according to the system's risk model.
- Performing an action after a long period since the last authentication.

Not every request needs step-up. Prompting for additional authentication too often disrupts the user experience and can train users to click confirm out of habit without reading the contents. Select actions with significant impact, high abuse potential, or a need for higher assurance.

### 1.1. Classifying actions by risk

A simple matrix can help determine the required authentication level:

| Risk level | Examples | Applicable authentication controls |
|---|---|---|
| Low | Viewing public content, changing UI preferences | Current session per policy |
| Medium | Updating low-sensitivity profile info | Fresh session or re-authentication if session is old |
| High | Changing password, adding a beneficiary, exporting sensitive data | Step-up with MFA or a higher-assurance method |
| Very high | Large money transfers, changing security keys, granting super-admin rights | Phishing-resistant step-up, specific transaction confirmation, potentially additional approval |

This is only a sample classification. Organizations must define risk levels based on data type, reversibility, financial impact, affected user scope, and business requirements.

### 1.2. Step-up can be triggered by time or risk

Two common signal groups are used:

- **Freshness:** time elapsed since the last authentication. For example, requiring authentication within 5 minutes before changing an email or executing a payment.
- **Risk/context:** new device, signs of an anomalous session, sudden IP change, behavior differing from baseline, high-value operation, or a new recipient.

An IP address should not be used as the sole proof that a session is compromised. IPs can change due to mobile networks, VPNs, or NAT. Risk-based models should combine multiple signals and handle cases where risk data is unavailable.

## 2. Distinguishing step-up, re-authentication, MFA, and authorization

These concepts are related but not synonymous:

| Concept | Purpose | Example |
|---|---|---|
| Re-authentication | Requires the user to authenticate again, usually to refresh freshness | Re-entering a password or using a passkey before changing email |
| MFA | Combines two or more independent authentication factor types | Password combined with a security key |
| Step-up authentication | Elevates assurance level or freshness for a specific action | Standard session requires a passkey before a large transfer |
| Authorization | Decides whether a principal has permission to perform an action on a resource | User has `payment:create` permission and may act on their own account |
| Transaction confirmation | Confirms the specific content of a transaction | User confirms amount and recipient before submitting an instruction |

Re-entering a password can be re-authentication, but is not necessarily MFA or high assurance. A single MFA prompt is also not guaranteed to bind to a specific transaction. Step-up may require one or multiple factors depending on policy, but must clearly state whether the system requires freshness, assurance, or both.

## 3. Authentication assurance level model

To enforce step-up consistently, the system must describe the required assurance level and how to verify that the user has met it.

Attributes commonly considered:

- **Authentication method:** password, OTP, push approval, passkey/WebAuthn, security key, or certificate.
- **Factor composition:** single factor or multiple independent factors.
- **Phishing resistance:** whether the method resists fake pages or OTP relaying.
- **User verification:** whether the device verifies the user locally via PIN or biometrics.
- **Freshness:** how long ago authentication occurred.
- **Session binding:** whether the proof is bound to the current session/client.
- **Transaction binding:** whether the proof is bound to the specific action and transaction data.

Do not rely solely on a label like `MFA=true` if MFA methods offer vastly different protection levels. For instance, SMS OTP and passkeys have different phishing-resistance properties. Policies should require the specific attributes needed by the action.

### 3.1. Passwords and password re-entry

Requiring password re-entry can be useful to verify the user still knows the account secret, especially when a session has existed for a long time. However, passwords can be phished, reused, or leaked. For high-impact actions, re-entering a password alone may not be enough.

If using password re-authentication:

- Verify server-side using the same password protection mechanisms used for login.
- Do not send passwords via query strings, logs, or analytics.
- Limit attempt counts and enforce brute-force protection.
- Do not return overly detailed errors that allow account enumeration.
- Upon success, record the new authentication timestamp and level in the security context or session per policy.

### 3.2. OTP and push approvals

OTPs can be delivered via authenticator apps, email, or SMS. These methods do not carry the same assurance level. SMS carries risks related to phone number hijacking and message redirection; manually entered OTPs can be phished or relayed in real time.

Push approvals can be convenient, yet require defense against fatigue attacks: an attacker repeatedly sends login prompts hoping the user taps approve out of habit. You can display device info, approximate location, action, and transaction context; limit request counts; and use number matching or active confirmation mechanisms supported by the provider.

Do not treat a user tapping "Approve" as sufficient proof if they are not clearly shown what they are approving.

### 3.3. Passkeys and WebAuthn

Passkeys based on WebAuthn/FIDO2 use a public-private key pair bound to a relying party. The server generates a random challenge; the authenticator signs the challenge; the server verifies the signature using the registered public key and checks origin, RP ID, challenge, and user presence/user verification flags per policy.

Passkeys provide strong phishing resistance because credentials are bound to the relying party/origin. For sensitive actions, the server can require `userVerification` and accept only credentials/assurance meeting policy. Biometrics are typically processed locally on the device; the server receives verification results rather than raw biometric data.

WebAuthn challenges must:

- Be generated with a secure random number generator and have a short lifetime.
- Be bound to the user, session, or transaction intent to be confirmed.
- Be single-use; store state to reject replays.
- Be checked against the exact origin, RP ID, credential ID, and registered public key.
- Never be accepted merely because the client sends `verified=true` or a self-declared JavaScript flag.

### 3.4. Choosing a method by risk level

| Method | Strengths | Limitations to consider |
|---|---|---|
| Password re-entry | Easy to implement in password-based systems | Phishing, password reuse, not MFA |
| TOTP authenticator | Independent of SMS; widely supported | Vulnerable to phishing/relay; must protect seed and recovery process |
| SMS OTP | Accessible to many users | Risks of SIM swap, message redirection, and phishing |
| Push approval | Convenient user experience | Push fatigue; requires displaying transaction context and preventing accidental approval |
| Passkey/WebAuthn | Strong phishing resistance when configured properly | Depends on device support, origin/RP configuration, and recovery |
| Hardware security key | Strong protection, can be phishing-resistant | Requires managing backup devices and lost-key procedures |

Choose a method based on your threat model and user capabilities. For financial operations or security key changes, prefer phishing-resistant methods whenever possible.

## 4. Step-up in OAuth 2.0 and OpenID Connect

In architectures using OpenID Connect, applications can ask the Identity Provider (IdP) to re-authenticate or reach a specific assurance level. Upon completion, the IdP issues a token or authentication result containing details for the client/resource server to inspect.

Commonly relevant claims:

- `auth_time`: timestamp when the user was last authenticated.
- `acr`: Authentication Context Class Reference, indicating the assurance class or level per the issuer's profile.
- `amr`: Authentication Methods References, describing the methods used per the issuer's contract.
- `max_age`: parameter requesting authentication no older than a specified duration in an OIDC Authentication Request.
- `prompt=login`: can ask the IdP to interactively re-authenticate; this parameter itself does not prove a stronger method was used.
- `acr_values`: can request a specific authentication context level if the IdP supports and clearly defines the values.

Conceptual example of a re-authentication request:

```http
GET /authorize?
  response_type=code&
  client_id=web-app&
  redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
  scope=openid%20profile&
  state=<random-state>&
  nonce=<random-nonce>&
  max_age=300&
  acr_values=urn:example:assurance:phishing-resistant
```

The `acr_values` value in the example is illustrative, not a universal standard assurance level name. The application and IdP must agree on the profile and meaning of each value. If the IdP does not support the assurance request, the application must handle it explicitly rather than assuming the requirement was met.

### 4.1. Validating tokens after step-up

After receiving results from the IdP, the client and resource server must verify tokens according to their roles:

- The client validates the ID token per OIDC, including signature, issuer, audience, expiration, nonce, and related conditions.
- APIs validate access tokens intended for that API; do not use an ID token in place of an access token.
- If policy requires freshness, verify `auth_time` and compare it against the allowed threshold.
- If policy requires specific assurance or methods, check `acr`/`amr` against the issuer's trusted profile.
- Verify the token/session binds to the right user and client; do not accept step-up claims self-sent by the frontend.

Do not merely check whether `amr` contains the string `mfa` if the issuer has not clearly defined that value and its corresponding assurance level. Claims are trusted data only after the token is verified and the issuer is trusted.

### 4.2. Step-up can use an authorization server or internal mechanisms

If the system has an IdP supporting step-up, leverage standard flows and the IdP's assurance policies. Otherwise, the application can implement internal challenges with WebAuthn or registered authentication mechanisms. In either case, the resource API needs verifiable proof and must never trust client-asserted state.

With microservices, define which service is responsible for evaluating freshness/assurance. You can pass access tokens or assertions issued by a trusted issuer with the appropriate audience. Do not forward a frontend-intended ID token to every service, and do not treat a `stepUpCompleted` flag in a request as proof.

## 5. Binding step-up to a specific action

A common design flaw is completing re-authentication and then granting a long window during which any sensitive operation is allowed. If an attacker already controls the session, they can wait for the user to complete step-up for a legitimate action and then alter the request or perform a different action.

For high-impact transactions, step-up should bind to a **transaction intent**: a server-side record describing the exact action the user is about to perform.

Example transfer intent:

```json
{
  "intentId": "tr-intent-91ac",
  "principalId": "user-42",
  "action": "payment:create",
  "sourceAccount": "account-100",
  "beneficiaryId": "beneficiary-9",
  "amount": 5000000,
  "currency": "VND",
  "status": "PENDING_STEP_UP",
  "expiresAt": "2026-11-18T12:20:00Z"
}
```

The intent must be created and stored on the server. The client can display its contents, but cannot modify its status or self-report authentication completion. Challenges or signatures must bind to the intent ID and contents.

### 5.1. Step-up flow for a transaction

A conceptual flow:

```mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant API as Business API
    participant IDP as Identity Provider / Authenticator
    U->>C: Enter transaction
    C->>API: POST /transfer-intents
    API->>API: Validate, authorize, and save intent
    API-->>C: intentId + step-up requirement
    C->>IDP: Start additional auth with challenge
    IDP-->>U: Display/prompt auth per method
    U->>IDP: Complete step-up
    IDP-->>C: Auth result
    C->>API: POST /transfer-intents/{id}/confirm
    API->>API: Verify proof, freshness, intent, and current permissions
    API->>API: Execute transaction atomically/idempotently
    API-->>C: Result
```

### 5.2. State machine for an intent

An intent should have explicit states so it cannot be confirmed arbitrarily:

```mermaid
stateDiagram-v2
    [*] --> PENDING_STEP_UP
    PENDING_STEP_UP --> AUTHENTICATED: valid proof
    PENDING_STEP_UP --> EXPIRED: expired
    PENDING_STEP_UP --> CANCELLED: user cancels
    AUTHENTICATED --> EXECUTED: permissions and conditions still valid
    AUTHENTICATED --> EXPIRED: proof expired
    AUTHENTICATED --> CANCELLED: user cancels
    AUTHENTICATED --> REJECTED: policy or business rule rejects
    EXECUTED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    REJECTED --> [*]
```

Only allow state transitions along defined edges. Do not let clients directly send `status=AUTHENTICATED` or `status=EXECUTED`. The server manages state transitions inside transactions and writes audit logs.

### 5.3. Fields to bind to a transaction

Depending on the action type, an intent may bind:

- Logged-in principal/user.
- Specific action, e.g., `payment:create` or `security-key:rotate`.
- Source object or account.
- Recipient/destination.
- Amount, currency, fee, or limits.
- Other critical business fields.
- Nonce/challenge, expiration timestamp, and unique ID.

If any critical field changes after user confirmation, the old proof must be invalidated and a new intent/challenge must be created. For example, a user confirms transferring 5 million to Bob, but the execution request is altered to 50 million to Charlie; the server must reject it because the content does not match the confirmed intent.

## 6. Preventing replay, substitution, and race conditions

Step-up proof is sensitive evidence. If it can be replayed or used for another action, this mechanism can become a security bypass.

### 6.1. Single-use, time-bounded challenges

Challenges must:

- Be generated using a CSPRNG with adequate entropy.
- Be bound to the user, session/client, and transaction intent.
- Have a short lifetime and explicit usage state.
- Be consumed exactly once in an atomic transaction.
- Never be accepted when expired, already used, or belonging to another intent.

Do not use a timestamp alone as a nonce. Two requests can share a timestamp or be replayed within the acceptance window. Use a random nonce or unique ID, store consumed state, and enforce time limits.

### 6.2. Preventing transaction substitution

Transaction substitution occurs when the content confirmed by the user differs from the content executed by the server. The defense is binding the proof to the transaction intent or a canonical representation of critical fields.

For example, the server builds a canonical representation with unambiguous encoding rules (such as canonical JSON per a fixed schema or length-prefixed encoding), then computes a digest:

```pseudo
canonical = encodeWithFixedSchema(
              action,
              sourceAccount,
              beneficiaryId,
              amount,
              currency,
              intentId,
              nonce
          )

intentDigest = SHA256(canonical)
```

The digest is only a fingerprint of the canonical content; computing SHA-256 alone does not prove user confirmation. The authenticator or IdP must produce evidence linkable to the challenge/intent per the chosen mechanism. For instance, the server can store a one-time challenge mapping to `intentDigest`, then verify an assertion signing that exact challenge. On confirmation, the server recomputes the digest from the database-stored intent and verifies both the mapping and the verified proof. Do not take a new amount or beneficiary from the confirm request and substitute them for the original intent.

A standard WebAuthn passkey signs the relying party's challenge; it does not automatically display or sign human-readable transaction details. If you need to prove the user confirmed the exact recipient/amount, the application must display trustworthy transaction details and design appropriate transaction confirmation/dynamic linking; never claim that every WebAuthn assertion automatically signs all business content.

### 6.3. Preventing races and double execution

Two concurrent confirm requests can both pass checks if the system does not update state atomically. Use database transactions, optimistic locking, or conditional updates so only one request consumes the intent.

Example:

```sql
UPDATE transfer_intents
SET status = 'AUTHENTICATED', proof_used_at = CURRENT_TIMESTAMP
WHERE intent_id = :intentId
  AND principal_id = :principalId
  AND status = 'PENDING_STEP_UP'
  AND expires_at > CURRENT_TIMESTAMP
  AND proof_used_at IS NULL;
```

Only proceed if the number of updated rows equals 1. When executing the transaction, use an idempotency key and mechanisms ensuring side effects are not duplicated if the client retries on timeout. If executing the transaction and marking the intent cannot share the same transaction, design an outbox/saga or reconciliation workflow to avoid half-completed states.

## 7. Step-up does not replace authorization and business validation

A user who completes MFA may still lack permission to issue refunds or rotate system keys. A transaction confirmed with a passkey may still be invalid due to exceeded limits, a locked account, or a disallowed recipient.

Before execution, the server must re-verify:

1. The principal is still the authenticated user and the proof belongs to the right user/session/intent.
2. The step-up proof is unexpired, unused, and meets required assurance/freshness.
3. The user still holds permission for the action.
4. The user is still allowed to operate on the specific object/account/tenant.
5. The transaction intent has not been modified, canceled, or executed.
6. Business data and state remain valid at execution time.
7. Limits, quotas, risk policies, and other controls are still satisfied.

Permissions can be revoked between starting step-up and confirmation. Therefore, creating an intent or prior successful authentication must not be treated as permanent permission. Re-check current permissions at commit time.

## 8. Step-up across different action groups

### 8.1. Changing email, phone number, or password

Changing contact details can alter account recovery channels. Before proceeding, step-up with a registered method can be required. Then send verification to the new address/number and only update once the process completes per policy.

Do not send new passwords or OTPs in URLs. Do not let an old session automatically alter MFA or recovery factors without strong authentication. Upon successful change, consider revoking old sessions/tokens or notifying registered contact channels.

### 8.2. Changing MFA or recovery methods

Adding or removing passkeys, changing authenticators, generating recovery codes, or disabling MFA can help an attacker maintain account control. Require step-up with an existing factor, log audits, notify the user, and apply waiting periods or additional controls where appropriate.

Do not let a session just created via a recovery flow immediately delete all old authentication factors without additional controls. Account recovery workflows must be treated as part of authentication security, not a shortcut to bypass MFA.

### 8.3. Data exports or administrative actions

Bulk data exports can cause widespread leaks. Step-up can be combined with `data:export` permissions, tenant limits, quotas, approvals, and audits. If files are generated asynchronously, ensure proof applies to the export creation request and check permissions when the job executes/generates download links.

For role-assignment or policy-modification operations, require high assurance, change confirmation, and potentially dual control (separate creator and approver). Do not allow users to escalate their own privileges merely because they completed MFA.

## 9. Handling timeouts, cancellations, and recovery

Step-up can be interrupted by the user closing the browser, device disconnection, IdP failures, or challenge expiration. The system needs clear behavior:

- Expired intents must transition to `EXPIRED`; do not execute the transaction.
- User cancellations must transition to `CANCELLED`; do not retain proofs for reuse.
- If the IdP/authenticator is unavailable, sensitive actions must wait or be rejected per policy, never silently skipping step-up.
- If the client receives no response after confirm, the client can query intent status using its authenticated ID rather than submitting a new action without idempotency.
- On retry, the server must return a consistent state and must not execute side effects a second time.
- If a user loses their device/passkey, recovery must use a flow with appropriate assurance, rate limits, audits, and notifications.

There should be no weaker fallback automatically triggered without a risk assessment. For example, automatically falling back to SMS OTP for large transactions when passkeys are unavailable can unintentionally lower assurance. Fallbacks must be pre-defined, conditional, and may require manual support.

## 10. API design for step-up

An API design can separate creating the intent, completing step-up, and committing the action:

```http
POST /api/transfer-intents
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "sourceAccount": "account-100",
  "beneficiaryId": "beneficiary-9",
  "amount": 5000000,
  "currency": "VND"
}
```

The response can include the intent ID and details of the additional authentication requirement:

```json
{
  "intentId": "tr-intent-91ac",
  "status": "PENDING_STEP_UP",
  "stepUp": {
    "method": "webauthn",
    "challengeId": "challenge-77",
    "expiresAt": "2026-11-18T12:20:00Z"
  }
}
```

After the client completes the WebAuthn/IdP flow, it sends the proof or authorization code per the designed contract. The server verifies the proof, binds it to the challenge and intent, and only then permits confirmation:

```http
POST /api/transfer-intents/tr-intent-91ac/confirm
Authorization: Bearer <access-token>
Idempotency-Key: 3c5d...
Content-Type: application/json

{
  "challengeId": "challenge-77",
  "assertion": "<proof-from-authenticator>"
}
```

This is an illustrative API example, not a standard WebAuthn or OIDC schema. In actual implementations, WebAuthn assertions are structured and must be verified per WebAuthn; authorization codes must be exchanged at the token endpoint per OAuth/OIDC. Do not accept a self-created `mfa=true` or `verified=true` string from the client.

### 10.1. Protecting challenge and confirm endpoints

- `create-intent` requires initial authentication and authorization; validates data, limits, and object/account.
- `start-step-up` may only issue challenges for valid principals/intents; limits challenge count and lifetime.
- `complete-step-up` verifies proof, challenge, user, session, origin/RP ID, or issuer depending on the mechanism.
- `confirm` verifies the proof is bound to the exact intent, current permissions, transaction digest, and status; consumes proof once.
- `status` exposes intent status only to authorized principals; avoids leaking transaction info via guessable IDs.

Do not let clients specify `assuranceLevel` or `auth_time` in requests. These values must originate from verified tokens/assertions or trusted server-side state.

## 11. Logging, auditing, and monitoring

For sensitive actions, the audit trail must show who requested the action, what step-up level was required, which method was used, which intent was confirmed, and the final outcome.

Log fields may include:

- Verified principal ID and principal type.
- Action, object/account, and transaction intent ID.
- Reason step-up was triggered: freshness, risk signal, or action classification.
- Required assurance policy and verified assurance/method per profile.
- Timestamp of last authentication, challenge ID, or correlation ID; do not log full secrets/assertions.
- Step-up outcome: success, failure, timeout, expired, cancelled, or replay detected.
- Authorization/business validation outcome and commit status.
- Request ID, trace ID, client, timestamp, and reason code.

Do not log passwords, OTPs, recovery codes, private keys, session cookies, access/refresh tokens, or full WebAuthn assertions. Restrict read access to audit logs, protect logs against tampering, and set retention per data requirements.

Signals to monitor:

- Repeated failed step-up attempts or continuous challenge generation for the same user.
- Unusual push approvals or spikes in rejections.
- Replayed proofs, proofs used for the wrong intent, or proofs sent from a different session/client.
- One user performing many sensitive actions within a short timeframe.
- Step-up succeeding while the action is rejected due to permissions, tenant, or business state.
- Rising IdP/authenticator timeouts disrupting sensitive actions.
- Recovery flow used immediately prior to modifying payment or MFA details.

Alerts should tie to context and risk levels. A single failed step-up might be user mistyping or device incompatibility; repeated failures combined with device changes and anomalous transactions require deeper investigation.

## 12. Testing step-up authentication

Testing must cover success paths, rejections, replays, transaction alterations, and dependency failures. A baseline matrix:

| Scenario | Expected result |
|---|---|
| User has a session but action requires step-up | Not executed before valid proof |
| Step-up succeeds but user lacks permission | Authorization still rejects |
| Valid proof but `auth_time` too old | Require fresh step-up or reject |
| `acr`/`amr` does not meet required level | Reject action or require appropriate method |
| Challenge expired | Proof rejected |
| Challenge already used | Replay rejected |
| Proof belongs to another user/session | Rejected |
| Recipient or amount changed after confirmation | Intent digest mismatch; not executed |
| Two concurrent confirm requests | Only one request consumes intent and executes |
| User cancels or intent expires | No side effects |
| IdP unavailable | Sensitive action fails closed per policy |
| MFA recovery just occurred | Enforce delay/additional step-up if policy requires |
| Step-up succeeds but object belongs to another tenant | Object authorization rejects |
| Client sends self-declared `mfa=true` | Not treated as proof |

### 12.1. Testing transaction substitution

1. Create an intent to transfer 5,000,000 VND to Bob.
2. Start step-up and confirm the intent details.
3. Change beneficiary to Charlie or amount to 50,000,000 in the confirm request.
4. Verify the server uses only the stored intent and rejects when digest/proof mismatches.
5. Check that no transaction or side effect was created.

### 12.2. Testing freshness and session binding

1. Create a session with an `auth_time` older than the policy threshold.
2. Call a sensitive action and verify step-up is required.
3. Complete step-up, obtain a new token/assertion per implementation mechanism.
4. Use a proof from a different session or user to confirm; expect rejection.
5. Use a valid proof after expiration; expect rejection.
6. Revoke the session or permission between step-up and commit; verify the server re-checks before executing.

For WebAuthn, test challenge, origin, RP ID, credential ownership, user verification, and anti-replay. For OIDC, test issuer, audience, nonce, `auth_time`, `acr`, `amr`, `max_age`, and handling when the IdP does not meet the required assurance level.

## 13. Checklist for designing step-up in a business flow

- [ ] Identify which actions are sensitive and why step-up is needed.
- [ ] Define freshness, assurance level, and accepted methods.
- [ ] Distinguish re-authentication, MFA, transaction confirmation, and authorization.
- [ ] Step-up proof is verified server-side; do not trust client-sent flags.
- [ ] Challenges are random, short-lived, single-use, and bound to principal/session.
- [ ] Transaction intents are stored server-side and bind action, object, recipient, amount, or critical data.
- [ ] Content displayed to the user matches what the server will execute.
- [ ] Changing critical data after confirmation invalidates old proofs.
- [ ] Commit re-checks permissions, object authorization, business state, and limits.
- [ ] Intent state transitions are atomic; prevent replays, double submits, and race conditions.
- [ ] Idempotency and status querying exist when clients time out.
- [ ] Fallbacks/recovery do not automatically downgrade assurance outside policy.
- [ ] Auditing covers requests, authentication, decisions, and final outcomes; do not log secrets.
- [ ] Negative tests cover invalid, stale, replayed, wrong-session, wrong-transaction proofs, and missing permissions.

## 14. Key takeaways

Step-up authentication requires users to re-prove their identity or achieve higher assurance before a risky action. It can be triggered by freshness, action type, or risk signals. The authentication method must match the impact level; passkeys/WebAuthn or security keys generally provide better phishing resistance than manually entered OTPs when configured properly.

Step-up does not grant permissions on its own. APIs must still verify permissions, objects, tenants, states, and business rules at commit time. For critical transactions, bind proofs to transaction intents and user-confirmed details, use single-use short-lived challenges, and enforce atomic state transitions. If details change, old proofs must not be used for the new transaction.

A practical litmus test is completing step-up for a valid transaction and then altering the amount or recipient before confirmation. If the API still executes the altered transaction, step-up is not yet protecting the business flow. Authentication evidence must bind to the right principal, the right time, and the exact action the server executes.

## References

- OpenID Connect Core 1.0 — `auth_time`, `acr`, `amr`, `max_age`, `prompt`, and authentication requests.
- W3C Web Authentication (WebAuthn) — challenge, relying party, origin, and user verification.
- FIDO Alliance — Passkeys and phishing-resistant authentication.
- NIST SP 800-63B — Digital Identity Guidelines: Authentication and Authenticator Management.
- OWASP Authentication Cheat Sheet — reauthentication and session management.
- OWASP Transaction Authorization Cheat Sheet — transaction confirmation and binding action content.
- RFC 6749 / RFC 7636 — OAuth 2.0 Authorization Framework and PKCE.

# Do Not Issue Tokens Before Authentication Completes

In a multi-step login system, **entering the correct password does not necessarily mean authentication is complete**. If policy also requires an OTP code, WebAuthn/passkey verification, account status checks, risk evaluation, or step-up authentication, the authorization server **must not issue credentials granting access to protected resources** before those mandatory conditions succeed.

Example: a user passes the password check and is awaiting MFA. If the server returns a JWT access token with `scope=payments:transfer` immediately after the password step, enforcing MFA afterward becomes largely ineffective: a client or attacker can simply skip the MFA screen and call the API directly. Even a single early token-issuance branch can undermine an entire multi-factor authentication architecture.

**Core principle:** *if authentication has not reached the required assurance level, do not issue access tokens, ID tokens, or refresh tokens for the pending grant*. A **challenge or pre-authentication session** may exist to coordinate login steps, but those artifacts must have an **entirely different purpose, audience, lifetime, state, and privileges** from API-calling tokens.

This lesson belongs to the **Token issuance** chapter in the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Learners connect it to the trust model, token lifecycle, JWT and opaque tokens, access/refresh tokens, OAuth 2.0/OIDC, claims, scope, audience, storage, revocation, and token theft or replay threats.

## 1. Learning Objectives

After studying, you will be able to:

1. Distinguish **completed authentication**, **a single succeeded authentication factor**, **granted permissions**, and **issued tokens**.
2. Design an **authentication transaction state machine** with pending, failed, expired, and completed states, with no shortcuts to early token issuance.
3. Understand the distinct roles of passwords, MFA, WebAuthn, account conditions, risk policies, and step-up mechanisms.
4. Distinguish **pre-authentication challenges** from OAuth access tokens, refresh tokens, and OIDC ID tokens.
5. Apply proper issuance timing rules across Authorization Code + PKCE, Device Authorization Grant, Client Credentials, and Refresh Token Grant.
6. Explain how to bind `client_id`, redirect URI, PKCE, transaction ID, state/nonce, scope, and audience to authentication/authorization results.
7. Handle race conditions, duplicate requests, late callbacks, and token-signing or session-persistence failures to avoid issuing invalid tokens.
8. Write tests proving **no usable token can be obtained before every mandatory condition succeeds**.

## 2. What Does "Authentication Complete" Mean?

**Authentication** is the process by which the system collects and verifies evidence to establish a principal per policy. A process may involve one or more factors, multiple redirects, or an existing valid SSO session.

**Authorization** is the process of evaluating what a principal or client is allowed to do on which resources. **Token issuance** is the step of packaging the verified result and granted permissions per protocol into a credential for trusted verifiers to validate.

In a user-facing flow, issuing an access token typically requires at least:

- Authentication meeting the **assurance level** required by policy for this session/flow.
- Mandatory checks on **account status, access locks, risk, or device** evaluated.
- Authorization requirements resolved: client, resource, consent if applicable, and scope/audience **approved by the authorization server**.
- Grant created and verified per protocol rules; for instance, an authorization code must be valid, bound to the right client/redirect URI/PKCE, and single-use.
- Lifetime, signing keys, session info, and issuance constraints remaining valid at issuance time.

A user entering the right password without verifying an OTP **has not completed an MFA-required flow**. However, if the user already holds a **fully authenticated, unexpired SSO session meeting policy**, the system may complete the new request **without re-prompting for the password**. What matters is a **trusted and sufficient authentication state**, not how many times a password box appears.

### 2.1. Do Not Confuse "One Step Succeeded" With "Entire Flow Succeeded"

| Event | What It Actually Proves | Sufficient to Issue an Access Token in an MFA-Required Flow? |
| --- | --- | --- |
| Account exists | An identifier was found | **No** |
| Password correct | One authentication factor was verified | **No**, while MFA remains mandatory |
| OTP sent | Challenge was initiated | **No** |
| OTP entered but not yet verified | Client supplied input | **No** |
| WebAuthn challenge generated | An authentication step is pending | **No** |
| WebAuthn assertion fully verified by server | Corresponding factor passed verification | Only **possibly**, if other requirements remain |
| Valid MFA yet account is locked | Passed authentication factors, blocked by policy | **No** |
| All mandatory factors, account status, policy, and grant pass | Verified basis for authentication/authorization to issue tokens | **May issue**, after passing the final issuance gate |

Every `PENDING` state is **not** `AUTHENTICATED` for accessing protected resources, unless the system intentionally defines **an extremely narrow pre-authentication scope** completely isolated from a completed login session's permissions.

### 2.2. Properly Scoping "Do Not Issue Tokens"

In practice, a multi-step flow may issue a token-like value so the user can continue the login session, such as a `challenge_id`, `device_code`, or pre-auth session cookie. The rule here **does not prohibit all temporary secret strings**; it prohibits **turning an incomplete state into a credential granting API access or refresh privileges**.

Pre-authentication artifacts should only:

- Be accepted at **challenge-completion endpoints** or transaction status endpoints, never accepted at resource servers.
- Be bound to a specific **transaction, client, and authentication flow**; have short TTL, attempt limits, and termination mechanisms.
- Carry no business scopes and never be interpreted as bearer access tokens.
- Never prove MFA completion simply because a client can present that artifact.
- Never be used as ID tokens, refresh tokens, or API tokens simply by swapping header names.

## 3. Trust Boundaries Between Client, AS, and API

In OAuth 2.0/OIDC:

- **Client** initiates login/authorization requests and consumes results. The client may render UI progress, yet **never self-decides** whether MFA passed or scopes were granted.
- **Authorization server (AS) / Identity Provider (IdP)** validates evidence and policy, manages authentication transaction state, evaluates permissions, and issues tokens.
- **Resource server (RS)** receives issued access tokens, validates them, and enforces resource policies.
- **Resource owner** is usually the user, who may need to authenticate and grant consent per protocol.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client / UI
    participant AS as Authorization Server
    participant DB as Identity & Policy Store
    participant API as Resource Server
    U->>C: Initiate login
    C->>AS: Authentication request per flow
    AS->>DB: Read factor policy, account status
    AS-->>C: Auth session challenge (not an access token)
    U->>C: Supply password
    C->>AS: Step 1 evidence over TLS
    AS->>AS: Verify password succeeds
    AS-->>C: MFA_REQUIRED; no access/ID/refresh token issued
    U->>C: Complete MFA factor
    C->>AS: Submit MFA evidence for matching transaction
    AS->>AS: Verify MFA, account status, policy, and grant
    AS-->>C: Only after completion: valid token/authorization code per flow
    C->>API: Access token meant for API
    API->>API: Verify iss, aud, exp, type, scope, and policy
    API-->>C: Data or deny
```

The diagram depicts **assurance boundaries**, without requiring the AS to return tokens directly after MFA. In **Authorization Code Flow**, the AS returns an **authorization code** after meeting the conditions; the client exchanges the code at the token endpoint to obtain tokens alongside code and PKCE checks.

What must never happen: the client sends `"mfaCompleted": true` or `"authenticated": true` and the AS/RS accepts a client-declared field as proof of completed authentication.

## 4. Designing Authentication Transaction State

A state machine helps prove there is no path from "awaiting MFA" to "token issued" that skips verification.

```mermaid
stateDiagram-v2
    [*] --> INITIATED
    INITIATED --> PRIMARY_PENDING: Begin factor verification
    PRIMARY_PENDING --> PRIMARY_VERIFIED: Primary factor valid
    PRIMARY_VERIFIED --> MFA_PENDING: Policy requires additional factor
    PRIMARY_VERIFIED --> FINAL_CHECKS: No MFA required per policy
    MFA_PENDING --> MFA_VERIFIED: Server verifies MFA succeeds
    MFA_VERIFIED --> FINAL_CHECKS
    FINAL_CHECKS --> COMPLETED: All mandatory auth/authz conditions met
    COMPLETED --> TOKEN_ISSUED: Issuance gate checks and issues token
    INITIATED --> FAILED: Unrecoverable error
    PRIMARY_PENDING --> FAILED: Wrong or exceeded limit
    MFA_PENDING --> FAILED: Wrong or exceeded limit
    FINAL_CHECKS --> FAILED: Policy denied
    INITIATED --> EXPIRED: Transaction expired
    PRIMARY_PENDING --> EXPIRED
    MFA_PENDING --> EXPIRED
    FINAL_CHECKS --> EXPIRED
    TOKEN_ISSUED --> [*]
    FAILED --> [*]
    EXPIRED --> [*]
```

These state names are **just an illustrative model**, not an OAuth-mandated naming set. What matters is that **state transitions are server-controlled** and the issuance gate accepts only fully satisfied states.

### 4.1. State Attributes to Track

| Server-Side Attribute | Purpose |
| --- | --- |
| Random `transaction_id` | Precisely identifies one login/authorization attempt; never let clients pick guessable IDs |
| `client_id`, redirect URI, request/grant binding | Prevents transferring authentication results to another client or flow |
| Verified `subject_id` | Prevents issuing tokens for the wrong user |
| `required_factors` and `verified_factors` | Distinguishes **required** factors from factors **verified by the server** |
| `required_acr` or auth assurance policy | Required authentication/step-up level for the transaction |
| `status`, `version`, `expires_at` | Controls transitions, mitigates replay/late callbacks |
| `attempt_count` and rate limits | Mitigates brute-force OTP/password attempts |
| `approved_scopes`, resource/audience, consent | Issues only AS-approved privileges |
| `account_policy_version`/session lock info when needed | Evaluates account/policy changes prior to issuance |
| `issuance_state` or one-time marker | Prevents a single transaction from inadvertently issuing tokens multiple times |

Do not store plaintext passwords, OTPs, private keys, refresh tokens, or unnecessary credential details in transaction state. Sensitive challenge data must be protected and purged/expired per policy.

### 4.2. Invariant — Condition That Must Always Hold

The issuance condition can be expressed as:

```text
canIssueUserGrantToken(tx, now) =
    tx.belongsToTrustedClientAndFlow
    AND tx.subjectIdentityVerifiedByServer
    AND tx.verifiedFactors satisfy tx.requiredFactors
    AND tx.assuranceLevel >= tx.requiredAssuranceLevel
    AND tx.accountIsAllowedByCurrentPolicy
    AND tx.consentAndAuthorizationResolvedIfRequired
    AND tx.requestedGrantIsValidAndBound
    AND tx.approvedAudienceAndScopesAreValid
    AND now < tx.expiresAt
    AND tx.isNotCancelledOrConsumed
    AND tx.state == COMPLETED
```

If **any mandatory condition is undetermined** due to timeouts, policy store errors, MFA provider outages, or missing data, the system must not assume `true` and issue tokens. This is the **fail-closed** principle.

**Note:** `acr` assurance levels must not be compared using arbitrary string ordering. Assurance levels must be evaluated against **configured policy**, because `acr` identifiers carry system-specific semantics rather than a natural lexicographical `>=` order.

## 5. Authentication Factors: When Are They Truly "Complete"?

### 5.1. Passwords

For username/password, mark the password factor verified **only after** the server matches the password using an appropriate password hasher (such as Argon2id or policy-compliant equivalent), checks attempt limits, account status, and login policies. Never store plaintext passwords or place them in token claims.

**Common bug:** creating a full session immediately upon locating the username, and only then checking the password. When the password fails, a session/token has already been emitted, and an error response cannot undo that exposure.

### 5.2. OTP/TOTP or Push MFA

When MFA is required:

1. Server determines the MFA requirement from evaluated policy.
2. Creates a challenge bound to the transaction, subject, client, and expiration.
3. Validates OTP/TOTP/push approval **on the server**, including expiration, attempt limits, and replay/reuse prevention per policy.
4. Only after verification succeeds marks the MFA factor satisfied.
5. Continues verifying remaining mandatory conditions before issuing tokens.

**Sending an OTP ≠ verifying an OTP.** **Client displaying "MFA succeeded" ≠ server holding proof.** For push notifications, defend against *MFA fatigue* attacks, wrong-device approvals, and callbacks unbound to the exact transaction.

### 5.3. WebAuthn/Passkey

With WebAuthn, **generating a challenge does not complete authentication**. The server treats an assertion as successful only after full WebAuthn and policy verification, including issued challenge, origin, RP ID/rpIdHash, signature, registered credential, and user presence/user verification flags when mandatory. The system must handle challenge replay and risk signals per policy.

A client must never submit `{"passkey_verified": true}` and cause the AS to issue an access token.

### 5.4. Step-Up Authentication

A session logged in with one factor may suffice to view a basic profile, yet **not suffice to transfer funds**. Policy may require step-up authentication or a specific `acr` level for high-risk actions.

Issuance rules depend on **what the grant/resource requires**. Never issue a token with sensitive scopes if the session has not achieved the needed assurance. If a low-privilege access token is designed for a partially authenticated session at an appropriate level, it must be an **explicitly defined grant and policy**, never a bug converting an `MFA_PENDING` state into an all-API token.

## 6. Distinguishing Real Tokens From Pre-Authentication State Carriers

Some token-like values appear **before** authentication completes:

| Value | When Issued? | Where Used? | Can It Call Business APIs? |
| --- | --- | --- | --- |
| `challenge_id`/login transaction ID | Starting an authentication or MFA step | Challenge verification endpoints | **No** |
| Pre-auth cookie/session | During multi-step authentication | Restricted authentication UI/endpoints | **No** |
| `device_code`/`user_code` in OAuth Device Flow | Initiating device authorization | Token endpoint for polling or confirmation screen per spec | **No** |
| Authorization code | After flow's authz/authn conditions are satisfied | Token endpoint, single-use, bound to client and PKCE | **No**, not directly |
| **Access token** | After an eligible grant is issued | Resource server with matching audience | **Yes**, per scope and policy |
| **Refresh token** | Per grant/issuance policy | AS token endpoint | **No**, never sent to business APIs |
| **OIDC ID token** | Upon authentication outcome in OIDC flow | OIDC client | **No**, not an access token |

**Design principle:** isolate **data type, keys, issuer/audience, scopes, endpoints, and validators** of pre-auth artifacts from access/ID/refresh tokens. A leaked pre-auth challenge must never be "upgradable" into an access token without the remaining required evidence.

### 6.1. Example API Response While MFA Is Pending

**Reasonable response at a self-managed login endpoint** (e.g., custom contract, not a response defined by the OAuth token endpoint):

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "status": "MFA_REQUIRED",
  "transaction_id": "random-one-time-preauth-reference",
  "expires_in": 180
}
```

**Should not** return:

```json
{
  "status": "MFA_REQUIRED",
  "access_token": "PRIVILEGED_JWT_TOKEN",
  "refresh_token": "VALID_REFRESH_TOKEN"
}
```

The second flawed example already created a usable grant before finishing authentication policy. Even if the UI hides those two fields, they remain readable over the network/browser, in logs, or by a malicious client.

In standard OAuth 2.0/OIDC, **do not arbitrarily apply this `MFA_REQUIRED` response to the token endpoint**; use the protocol's corresponding flows, redirects, and error codes.

### 6.2. Session Cookies Can Also Cause "Early Privilege Issuance"

If after the password step the server sets a session cookie that middleware treats as `isAuthenticated=true`, the resource server may skip MFA even without a JWT. Therefore:

- Separate pre-auth sessions from fully authenticated sessions.
- High-privilege endpoints must verify actual assurance from **server-established state**.
- Upon completing login, rotate the session identifier/cookie appropriately to mitigate session fixation.
- Never use the same cookie or session flag as proof for two distinct states without explicit checks.

The rule **never issue privileged credentials prematurely** applies to both **session cookies** and access tokens.

## 7. OAuth 2.0 Authorization Code + PKCE: Every Gate Must Complete

In the Authorization Code + PKCE flow:

1. Client sends authorization request with `client_id`, `redirect_uri`, scope/resource, `state`, and PKCE `code_challenge` per policy.
2. AS checks whether the user has a sufficient SSO session or needs login/MFA/step-up.
3. AS resolves consent and mandatory grant conditions; **never issue an authorization code for a transaction that has not satisfied those conditions**.
4. Upon completion, AS returns the authorization code to an accepted redirect URI.
5. Client exchanges the code at the token endpoint presenting the matching `code_verifier`; AS verifies the code is unexpired, unused, bound to the right client and redirect URI, PKCE, and mandatory conditions.
6. Only when code exchange succeeds does the AS issue the access token and supplementary tokens per grant.

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant U as User
    C->>AS: /authorize + state + code_challenge + scope
    AS->>U: Require login / MFA if needed
    U->>AS: Correct password
    AS->>AS: State MFA_PENDING
    Note over AS,C: No successful authorization code or access token yet
    U->>AS: MFA succeeds
    AS->>AS: Check policy, consent, and complete grant
    AS-->>C: Redirect with authorization code
    C->>AS: /token + code + code_verifier
    AS->>AS: Verify code, client, redirect URI, PKCE, unused
    AS-->>C: Access token, ID/refresh token if issued
```

**PKCE does not replace user authentication.** It protects authorization code exchange against certain forms of code interception/theft. `state` helps the client bind the authorization response to the initial request and prevent CSRF in appropriate setups. In OIDC, `nonce` when used must be verified by the client per spec. These measures **complement** the AS authenticating the user and checking the grant.

### 7.1. Authorization Code Is Not an Access Token

Although an authorization code is normally issued only **after** the user satisfies authn/authz requirements, the client cannot use that code directly to call APIs. The code must be properly exchanged **only once** at the token endpoint. Never accept codes in a business API's `Authorization: Bearer` header.

If an MFA callback arrives **after** the transaction expired or was canceled, the AS must reject the transition rather than resurrecting a dead authorization code/grant.

### 7.2. Do Not Equate "Authentication Done" With "OAuth Grant Done"

A user may finish MFA yet **decline granting scopes** to the client, or the client may lack permission to request the target resource. In that case, the AS still **must not issue an access token with unapproved scopes**.

For flows involving consent, UI ordering may vary by product, yet **every required condition must succeed before the grant is issued**.

## 8. Device Authorization Grant: Waiting for User Approval

OAuth 2.0 Device Authorization Grant (RFC 8628) serves input-constrained devices. The device initiates the flow and receives `device_code`, `user_code`, and verification instructions. **These codes are not access tokens.**

```mermaid
sequenceDiagram
    participant D as Device
    participant AS as Authorization Server
    actor U as User on another device
    D->>AS: Device authorization request
    AS-->>D: device_code, user_code, verification_uri
    D->>AS: Poll /token with device_code
    AS-->>D: authorization_pending (no token yet)
    U->>AS: Enter user_code and log in
    AS->>U: MFA / consent if required by policy
    D->>AS: Poll /token
    AS-->>D: authorization_pending or slow_down
    U->>AS: Complete all required steps
    D->>AS: Poll /token at proper interval
    AS-->>D: Access token once grant is issued
```

Before the user completes authentication/approval, the token endpoint returns standard errors like `authorization_pending`, or `slow_down` when polling intervals must increase; it can return `access_denied` or `expired_token` depending on state. It **does not** return a "temporary" access token asking the device to self-block until the user confirms.

Key controls:

- Bind `device_code` to the specific request, client, and expiration.
- Verify the user actually confirms the right device/transaction to prevent code-entry phishing.
- Rate-limit polling frequency and attempt counts.
- Never issue tokens after the code expired, was denied, or was consumed.

## 9. Grants That Do Not Require Interactive Login on Every Issuance

The rule "do not issue tokens before authentication completes" **does not mean** every OAuth token must wait for a user to type a password/MFA in the current request. Authentication requirements depend on the **grant type**.

### 9.1. Client Credentials

With **Client Credentials**, the client itself is the subject requesting privileges for the application. No interactive user is required in this grant. The AS must:

- Authenticate the client via registered mechanisms if required by grant/client type.
- Verify the client is allowed to use `client_credentials`.
- Issue only audiences/scopes approved for the client.
- Refuse to issue tokens if client credentials fail, the client is disabled, or policy denies.

This still obeys **no token before required authentication succeeds**: here the authenticated party is the **client**, not a user entering an OTP.

**Do not** borrow a Client Credentials token to claim to be acting on behalf of `user-42` without a valid delegation model.

### 9.2. Refresh Token Grant

In the **Refresh Token Grant**, the user does not necessarily re-enter a password every time an access token refreshes. The AS evaluates:

- Is the refresh token valid, unexpired, and issued to this client/grant?
- Is the client authenticated/bound as required?
- Was the refresh token revoked, reused in violation of rotation rules, or mismatched on sender binding?
- Does the requested scope (if any) stay within granted limits and current policy?
- Does a risk policy require re-authentication, MFA, or step-up before re-issuing?

If all applicable conditions pass, the AS can issue a new access token based on the valid grant/refresh token **without re-running initial login**. If current policy demands re-authentication/step-up, the AS must **deny or prompt for interaction via a valid mechanism**, never issuing high-privilege tokens merely because a refresh token exists.

Refresh token rotation reduces reuse of stolen refresh tokens, yet **does not automatically invalidate already-issued access tokens**. Permission revocation and session state require dedicated strategies.

### 9.3. SSO Session Already Satisfies Required Assurance

A user accessing a new app while holding a valid, unexpired IdP session meeting the client's `max_age`/`acr` requirements can authenticate via the existing session without re-entering a password. This is not issuing tokens "before authentication finishes"; it is **reusing a completed authentication outcome within policy bounds**.

Conversely, if the SSO session is stale or has lower assurance than required, re-authentication/step-up is mandatory before issuing corresponding credentials.

## 10. OIDC ID Tokens and Claims Reflecting Authentication Level

An OpenID Connect ID token is issued to the **OIDC client** to communicate authentication results. Relevant claims may include:

| Claim | Purpose | What Must Not Be Done |
| --- | --- | --- |
| `iss` | Issuer of the ID token | Trust an ID token from an arbitrary issuer |
| `sub` | Subject identifier | Infer the user finished MFA from `sub` alone |
| `aud` | OIDC client receiving the ID token | Use the ID token instead of an access token at APIs |
| `iat`/`exp` | Issuance/expiration timestamps | Accept an expired token |
| `auth_time` | Time of user authentication per OIDC | Fabricate current time when unauthenticated |
| `amr` | Set of methods used to authenticate | Claim `mfa` when only password was checked |
| `acr` | Authentication Context Class Reference | Assign high assurance level when conditions weren't met |
| `nonce` (when applicable) | Binds OIDC response to request | Skip nonce validation when required by flow |

**`amr` is not a universal `mfa_completed` boolean**, and `acr` must be interpreted per issuer profile/policy. When an ID token declares authentication methods/assurance levels, that information must reflect **genuine evidence verified by the IdP**.

An **illustrative payload after full authentication**:

```json
{
  "iss": "https://id.example.test",
  "sub": "user-42",
  "aud": "web-client-123",
  "iat": 1800000000,
  "exp": 1800000600,
  "auth_time": 1799999980,
  "amr": ["pwd", "otp"],
  "acr": "urn:example:assurance:mfa"
}
```

The `acr` value here is a **system-defined mock string**, not a universal assurance level across providers. The AS/IdP **must never** issue an ID token with `amr=["pwd","otp"]` after checking only the password while awaiting OTP.

An access token may carry authentication context per profile for the RS to use in step-up; the RS must **verify issuer, token type, audience, scope, and policy** before trusting any claim, never merely checking whether `acr` exists.

## 11. Token Issuance Gate: Final Checks Before Signing

Good design separates steps:

1. **Collect and verify evidence**: password, OTP, passkey, client authentication; store outcomes server-side.
2. **Determine completion status**: all mandatory factors and assurance levels achieved.
3. **Final policy checks**: account not locked, valid grant/consent, right client, unexpired session, policy source reachable.
4. **Decide scope and audience**: issue only AS-approved privileges; never blindly trust client-supplied data.
5. **Single-use issuance binding**: prevent two concurrent requests from traversing an unsafe state transition.
6. **Generate access/refresh/ID tokens per profile** with appropriate issuer, subject, audience, lifetime, and claims.
7. **Persist required session/refresh token state** and ensure safe commit before delivering tokens to the client.
8. **Return success response over TLS**; never log tokens, never push tokens over channels outside completed transactions.

```mermaid
flowchart TD
    A[Token issuance request] --> B{Valid transaction/grant and right client?}
    B -->|No| DENY[Deny, no token]
    B -->|Yes| C{All mandatory factors server-verified?}
    C -->|No| DENY
    C -->|Yes| D{Assurance level and current policy satisfied?}
    D -->|No| DENY
    D -->|Yes| E{Consent/grant, audience, scope valid?}
    E -->|No| DENY
    E -->|Yes| F{Unexpired, unused, uncanceled?}
    F -->|No| DENY
    F -->|Yes| G[Transition state safely and mint token]
    G --> H{Changes committed successfully?}
    H -->|No| DENY
    H -->|Yes| I[Return token to right client over TLS]
```

**A token is not proof that those checks succeeded**: conditions must be verified prior to invoking signing. Once a usable token leaves the authorization server, APIs cannot be expected to see pending authentication state.

## 12. Illustrative Java Code: Issuing Tokens Only After Completed State

The example below depicts a service with authentication transactions **stored server-side**. Classes such as `AuthTransaction`, `AuthTransactionRepository`, `AccountPolicy`, and `TokenIssuer` are illustrative abstractions; implement and test appropriately for your architecture.

### 12.1. Wrong Approach: Issuing Access Token After Password While MFA Remains Pending

```java
// WRONG: passing one factor does not mean entire authentication is complete.
TokenResponse login(LoginRequest request) {
    Account account = verifyPassword(request.username(), request.password());

    String accessToken = tokenIssuer.issueAccessToken(
        account.publicId(), "payments-api", Set.of("payments:transfer"));

    otpService.sendChallenge(account);
    return new TokenResponse(accessToken); // Issued token too early!
}
```

Even if the frontend immediately navigates to an OTP screen, a custom client can extract `accessToken` and call `payments-api`. This cannot be fixed by "hiding the access token field in the UI."

### 12.2. Right Approach: Separate Pre-Auth State and Issuance Gate

```java
// After password verification, create only a transaction awaiting MFA completion.
public PreAuthResponse startLogin(LoginRequest request) {
    Account account = accountService.verifyPassword(request);
    AuthTransaction tx = authTransactions.start(
        account.publicId(),
        request.clientId(),
        Set.of(AuthFactor.PASSWORD, AuthFactor.OTP),
        Duration.ofMinutes(3)
    );

    tx.markVerified(AuthFactor.PASSWORD); // Only the server may mark this.
    authTransactions.save(tx);
    otpService.startChallenge(tx.id(), account.publicId());

    return new PreAuthResponse("MFA_REQUIRED", tx.publicReference());
    // No access_token, refresh_token, or id_token.
}

// MFA completion endpoint: verifies evidence for the matching transaction.
public TokenResponse verifyMfaAndFinish(
    String preAuthReference, String submittedOtp, String clientId
) {
    return authCompletionService.complete(
        preAuthReference, submittedOtp, clientId
    );
}
```

`startLogin` is illustrative only; production code needs password attempt limits, nonexistent account handling, anti-enumeration, transaction binding, and proper persistence. Never send OTPs back to the client or log `submittedOtp`.

### 12.3. Issuance Gate With Lock/Transaction

```java
@Service
public class AuthCompletionService {
    private final AuthTransactionRepository txRepository;
    private final OtpVerifier otpVerifier;
    private final AccountPolicy accountPolicy;
    private final GrantPolicy grantPolicy;
    private final TokenIssuer tokenIssuer;
    private final RefreshTokenStore refreshTokens;

    // Constructor injection omitted in example.

    @Transactional
    public TokenResponse complete(
        String reference, String submittedOtp, String boundClientId
    ) {
        // Fetch state under row lock or equivalent synchronization mechanism.
        AuthTransaction tx = txRepository.findByReferenceForUpdate(reference)
            .orElseThrow(InvalidAuthenticationTransactionException::new);

        if (!tx.isPendingMfa()
                || tx.isExpired()
                || !tx.clientId().equals(boundClientId)
                || tx.isConsumed()) {
            throw new InvalidAuthenticationTransactionException();
        }

        // The server itself must validate the OTP and mark factor completion.
        if (!otpVerifier.verifyAndConsume(tx.id(), submittedOtp)) {
            tx.registerFailedAttempt();
            throw new InvalidMfaException();
        }
        tx.markVerified(AuthFactor.OTP);

        if (!tx.allRequiredFactorsVerified()
                || !tx.requiredAssuranceAchieved()
                || !accountPolicy.canSignInNow(tx.subjectId())
                || !grantPolicy.isApproved(tx.clientId(),
                                          tx.requestedResource(),
                                          tx.approvedScopes())) {
            throw new AuthenticationNotCompleteException();
        }

        // All conditions met; hold lock and mark transaction consumed.
        tx.markCompletedAndConsumed();
        txRepository.save(tx);

        String access = tokenIssuer.issueAccessToken(
            tx.subjectId(),
            tx.requestedResource(),
            tx.approvedScopes()
        );
        String refresh = tokenIssuer.maybeIssueRefreshToken(tx);
        refreshTokens.storeProtectedGrantIfIssued(tx, refresh);
        return new TokenResponse(access, refresh);
    }
}
```

**This is a directional pattern, not complete production code.** Critical implementation details:

- `findByReferenceForUpdate` uses database row locking or optimistic compare-and-set to prevent **two concurrent requests** from consuming the same transaction.
- `verifyAndConsume` must guarantee OTP/challenges cannot be reused per policy; design failure logging and attempt increments so they persist even if the transaction rolls back (e.g., separate transaction or durable verifier update), preventing uncounted brute-force attempts.
- If the method throws mid-way, the transaction must roll back related changes; **the controller must never emit a token before commit succeeds**. Never push responses/tokens via websockets, queues, or logs prior to transaction commit.
- Real refresh tokens must be high-entropy secrets issued only when policy permits; storage should retain **a derived value unusable for direct login** (e.g., appropriate hash) and never log raw tokens.
- Account/grant policy must thoroughly verify live state, client binding, assurance, consent, audience, and grant. Never populate `tx.approvedScopes` from client data unvetted by the AS.
- Signing tokens inside a locked transaction can prolong lock hold times; high-load systems may use **a committed one-time issuance reservation** and then sign/complete per explicit protocol. Never trade this off by issuing tokens before completion is committed.

In real designs, choose **idempotency, secure token response storage, transactional outbox, or token issuance reservations** explicitly to handle cases where the server commits yet the client misses the response. What must never happen is **retrying from `MFA_PENDING` bypassing checks**.

## 13. Race Conditions and Late Callbacks

### 13.1. Two Parallel MFA Verification Requests

Suppose a client submits the same OTP/challenge response twice:

```text
Request A: reads tx.status = MFA_PENDING
Request B: reads tx.status = MFA_PENDING
Request A: OTP verify succeeds
Request B: OTP verify succeeds (if no anti-replay)
Request A: issues token
Request B: issues token again
```

If a request must be **consumed only once**, A and B cannot both issue grants. Use row locks, versioned compare-and-set, and atomic challenge consumption. For network retries, choose explicit failure policies or idempotency via **protected responses**, never endlessly minting new grants.

### 13.2. Callback Arriving After Transaction Expiration

For example, a push MFA approval arrives after the transaction was canceled or the user started a new login. Callbacks must carry server-verified transaction/challenge bindings; **never** use a generic "MFA succeeded for user-42" event to complete every pending transaction for user-42.

An MFA event is valid solely for the **matching transaction, client, challenge, and time window**. Late callbacks must be ignored or marked failed without issuing tokens.

### 13.3. Account Locked Between Steps

Suppose password passed at 09:00, MFA passed at 09:02, yet the account was disabled at 09:01. If the server checks account status only in step 1, a token can be issued after the account was locked. For high assurance, **re-verify status/policy at the issuance gate**; if data changed or the policy source fails, do not issue tokens.

Still, define consistency boundaries and how concurrent updates apply. Use versioning, locks, or sufficiently strong final checks to avoid *time-of-check/time-of-use* gaps per your data model.

### 13.4. Do Not Reuse Completed Pre-Auth Sessions

After successful issuance, transition the transaction to `TOKEN_ISSUED`/`CONSUMED`; prevent clients from re-calling the MFA endpoint to obtain new grants from the same challenge. Fully authenticated sessions and pre-auth sessions should have separately managed identifiers/lifecycles, mitigating **session fixation** and cross-tab session confusion.

## 14. Checking Claims and Permissions After Token Issuance

An authorization server finishing authentication yet issuing tokens with wrong claims is still a security flaw. A post-completion JWT access token might carry:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "payments-api",
  "iat": 1800000000,
  "exp": 1800000600,
  "jti": "example-issued-token-42",
  "scope": "payments:read"
}
```

This is a **hypothetical payload**, not a signed token. Claims the AS must issue per profile:

| Claim | Control at Issuance | Control at Resource Server |
| --- | --- | --- |
| `iss` | Right authoritative issuer | Trust only configured issuers |
| `sub` | Verified/authorized principal | Do not infer another user from request |
| `aud` | Permitted target resource server | Token must target the **current API** |
| `exp` / `nbf` / `iat` | Appropriate lifetime, clock, and grant | Check valid time window |
| `scope` | Only AS-approved privileges | Must have sufficient scope for action |
| `amr` / `acr` if defined by profile | Reflects true authentication level | Evaluate per policy; never blindly trust string `mfa` |
| `jti` | Token identifier if needed | Supports anti-replay/revocation only with backing mechanism |

**For JWS JWT access tokens**, payloads are typically Base64URL-decodable; signatures ensure integrity, not payload confidentiality. Never insert passwords, OTPs, recovery codes, client secrets, or refresh tokens into JWTs.

**For opaque access tokens**, the resource server can introspect over a trusted channel, checking `active` and matching scope/audience metadata. Opaque tokens must likewise never become `active` while mandatory authentication remains pending.

Resource servers **must not assume MFA completion by trusting `mfa=true` in a request**. They verify issued tokens per profile and, if operations require high assurance, enforce explicitly designed step-up policies.

## 15. Revocation, Replay, and Consequences of Early Issuance

Why is premature token issuance worse than a UI bug?

1. **The access token may already be copied** before MFA fails.
2. If the token is a **self-contained JWT**, APIs checking only signature and `exp` may keep accepting it until expiration without early revocation.
3. Premature **refresh tokens** can mint more access tokens later, prolonging the incident.
4. Premature **ID tokens** can mislead OIDC clients into thinking login finished at an unverified assurance level.
5. Malicious clients can **bypass the UI**, sending the token directly to APIs matching its audience and scope.

Additional protective measures:

- Appropriate access token lifetimes, narrow audiences, least-privilege scopes.
- Revoke sessions/refresh tokens when authentication fails, accounts lock, or incidents occur.
- For JWTs needing early termination: `jti` denylists, session/permission state checks, or equivalent risk-based controls.
- TLS, keeping tokens out of URLs or logs, protecting client/server stores.
- Sender-constrained access tokens via mTLS/DPoP when appropriate to mitigate replay from raw token copying.
- Anti-replay controls on **challenges**: single-use, TTL, transaction binding, attempt limits.

**Never "fix" an early-issuance bug merely by shrinking `exp` from 15 minutes to 5 minutes.** The token remains usable for 5 minutes when it should never have existed at all. Fix the **issuance gate** and evaluate invalidating wrongly issued tokens.

## 16. Error Responses and Safe Observability

At **custom login endpoints**, pending state can be conveyed by a tokenless response like `MFA_REQUIRED` or `AUTHENTICATION_PENDING`. At **standard OAuth endpoints**, comply with protocol error codes and responses rather than arbitrarily returning temporary access tokens.

| Scenario | Desired Response/Behavior |
| --- | --- |
| Wrong password | No token; login error does not disclose account existence |
| Password right, MFA pending | Return protected pre-auth status/challenge only |
| Wrong or expired MFA | No token; rate-limit attempts, cancel challenge when needed |
| MFA provider timeout | No token; fail closed, optionally allow safe retry |
| Device flow awaiting user approval | OAuth error `authorization_pending`, no access token |
| Device flow polled too quickly | OAuth error `slow_down` per rules |
| Wrong/used/expired authorization code | Token endpoint returns `invalid_grant`; no token |
| Client authentication fails | No token; matching OAuth error |
| User authenticated yet consent/grant denied | Do not issue access token for unapproved scopes |
| Wrong/revoked/reused refresh token | No new access token; handle incident per design |
| JWT signing fails or session fails to persist | Do not return "success" token; roll back/fail safely |

### 16.1. Audits Must Distinguish Steps From Final Outcomes

A useful security log might record:

```text
requestId=... authTransaction=... clientId=storefront
event=MFA_CHALLENGE_CREATED         result=PENDING
event=PRIMARY_FACTOR_VERIFIED       result=SUCCESS
event=MFA_VERIFICATION              result=FAILURE
event=TOKEN_ISSUANCE_GATE           result=DENIED
reason=AUTHENTICATION_INCOMPLETE
```

This is **metadata**, not credential values. Never log passwords, OTPs, raw tokens, code verifiers, recovery codes, or private keys. Masked/safe transaction references may be logged, with strict log read access controls.

Monitor signals such as:

- Any `TOKEN_ISSUED` event occurring while the transaction remains `MFA_PENDING`.
- Unusual MFA failure rates or multiple devices attempting to resolve one challenge.
- Single transactions producing multiple grants against policy.
- Clients relentlessly polling the token endpoint prior to user approval.
- Tokens carrying `amr`/`acr` inconsistent with verified evidence.
- Tokens used at APIs immediately following an incomplete login event.

## 17. Test Matrix: Proving No Early Token Issuance

### 17.1. Functional and State Tests

| Scenario | Actual State | Mandatory Outcome |
| --- | --- | --- |
| Password not yet entered | `PRIMARY_PENDING` | No access/refresh/ID token |
| Wrong password | `FAILED` | No token |
| Right password, MFA required by policy | `MFA_PENDING` | Pre-auth challenge/reference only |
| OTP sent, not entered | `MFA_PENDING` | No token |
| Wrong OTP | `MFA_PENDING` or `FAILED` | No token; attempt counter incremented |
| Right OTP, locked account | Final checks fail | No token |
| Right OTP, grant/consent denied | Authn passed, authz failed | No token issued for denied grant |
| Right OTP and all checks pass | `COMPLETED` | May issue profile-compliant tokens |
| MFA callback arrives past expiry | `EXPIRED` | No session revival, no token |
| Callback belongs to another transaction | Binding mismatch | No token for current transaction |
| Two concurrent MFA requests | Same challenge | Never double-consume or double-issue grants against policy |
| AS loses connection to policy store | `INDETERMINATE` | No token |
| Signing/DB commit error | Issuance failed | No successful token response |
| Freshly created WebAuthn challenge | Challenge pending | No token |
| WebAuthn assertion wrong origin/challenge/signature | Failed | No token |
| Valid, unexpired SSO with sufficient assurance | Authn satisfied by trusted session | May issue tokens if grant is valid |
| Client Credentials missing mandatory client auth | Client unmet | No token |
| Valid refresh token, no reauth required | Refresh grant met | May issue new access token |
| Revoked or reused refresh token | Grant invalid | No new token |
| Device flow `authorization_pending` | User hasn't approved | No access token |

### 17.2. Java Service Tests (Illustrative Code)

```java
@Test
void passwordVerifiedButMfaPendingMustNotIssueTokens() {
    AuthTransaction tx = testTransaction(
        AuthStatus.MFA_PENDING,
        Set.of(AuthFactor.PASSWORD, AuthFactor.OTP),
        Set.of(AuthFactor.PASSWORD)
    );
    transactionRepository.save(tx);

    assertThrows(
        AuthenticationNotCompleteException.class,
        () -> tokenIssuanceService.issueForCompletedTransaction(tx.id())
    );

    verifyNoInteractions(tokenIssuer);
    verifyNoInteractions(refreshTokenIssuer);
}

@Test
void clientCannotDeclareMfaCompleted() {
    AuthTransaction tx = pendingMfaTransaction();
    transactionRepository.save(tx);

    ClientCompletionRequest forged = new ClientCompletionRequest(
        tx.publicReference(),
        true // Client self-declares "mfaCompleted"
    );

    assertThrows(
        AuthenticationNotCompleteException.class,
        () -> authenticationFacade.completeFromClient(forged)
    );
    verifyNoInteractions(tokenIssuer);
}
```

These classes and methods are **mocked design illustrations**; they will not compile/run without real fixtures/mocks. Tests must assert **token issuers were never invoked**, not just HTTP status codes. In integration tests, verify responses actually lack `access_token`, `refresh_token`, `id_token`, or privileged session cookies prior to completion.

### 17.3. Concurrency and Transaction Rollback Tests

Include scenarios for:

1. **Two simultaneous MFA verify calls**: one request may complete per policy; the other must not reuse the consumed challenge to mint an extra grant.
2. **MFA success callback racing with transaction expiration**: at most one final outcome commits; never issue tokens from expired state.
3. **Account locked mid-flow**: final policy blocks token issuance.
4. **Database commit fails after in-memory JWT creation**: response must not emit tokens; roll back safely.
5. **Connection lost immediately after commit**: retries must respect one-time/idempotency policy, never endlessly issuing tokens from one challenge.
6. **Multiple user tabs with two transactions**: an MFA proof must not cross-complete another transaction.
7. **`acr` step-up flow**: sensitive-scope tokens must not issue unless actual evidence meets assurance.
8. **Refresh during session revocation**: no new access tokens issued against policy.

### 17.4. Testing Real Tokens After Issuance

Once authentication and grants complete, verify real tokens:

- JWT access token has a **valid signature**, accurate `iss`, `aud`, `exp`, and `scope` per requirements.
- JWT access token does not acquire fake `amr`/`acr` claims unverified by the AS.
- OIDC ID token is issued only to the right client with valid OIDC audience and claims.
- Opaque access token has accurate introspection state; never `active=true` before issuance conditions pass.
- Resource server rejects wrong-audience tokens, missing scopes, or unauthorized resources.
- Revoked access tokens are blocked within the designed latency SLA.

## 18. Incident Scenario: Access Token Issued After Password, Before MFA

A financial application enforces mandatory MFA. After the user enters the right password, the login API returns a JWT access token with `scope=payments:transfer` alongside status `MFA_REQUIRED`. The frontend hides the token and renders only the OTP screen. A pentester intercepts the response with a testing proxy, grabs the token, and calls the money-transfer endpoint without ever entering an OTP.

**Root cause:** token issuance was tied to the **password verified** event rather than **authentication + authorization grant completed**. This is not a UI bug; the API accepted a completely valid credential.

Remediation plan:

1. **Block further issuance**: move access/refresh/ID token generation behind the completion verification gate; fix all web/mobile/SSO/refresh branches.
2. **Scope impact**: identify timeframe, clients, subjects, token scopes, and potentially wrongly issued tokens/sessions; never paste raw tokens into tickets.
3. **Invalidate**: revoke affected refresh tokens/sessions; for unexpired self-contained access tokens, apply denylists/session versions or equivalent measures rather than waiting for `exp`.
4. **Audit access**: inspect whether sensitive APIs were called during `MFA_PENDING` windows; coordinate anomalous transaction handling via incident response.
5. **Risk controls**: consider credential resets, stronger auth, or locking sessions/accounts based on evidence rather than blanket actions.
6. **Regression tests**: add pre/post-step tests, concurrency, late callbacks, pre-auth cookies, and token endpoint tests.
7. **Monitoring**: alert if any grant issuance occurs without valid final policy evidence.

**Short TTLs do not fix the root cause.** A 30-second access token is still long enough to execute a critical request if issued while MFA remains pending.

## 19. Practical Exercises

### Exercise A — Identify When Tokens May Be Issued

Given states:

```text
T0: Login initiated
T1: Username found
T2: Password verified
T3: MFA challenge created
T4: User submits OTP
T5: Server verifies OTP succeeds
T6: Account policy, grant, audience, and scope approved
T7: Token response issued
```

Identify at which point the system may issue an access token for an **MFA-required grant**, and explain why earlier points are insufficient. If T6 reports the account was disabled, what must happen?

**Guidance:** before T5 factors are incomplete; before T6 final policy and grant checks haven't passed; if T6 fails, T7 must not occur.

### Exercise B — Spot API Flaws

A login endpoint returns:

```json
{
  "login_status": "OTP_PENDING",
  "access_token": "EXAMPLE_BEARER_TOKEN",
  "scope": "orders:read orders:cancel"
}
```

Propose a replacement response, server-side state storage, challenge TTL/attempts/binding controls, and API rules ensuring pre-auth references cannot act as access tokens.

**Success criteria:** no access/refresh/ID tokens returned before completion; pre-auth reference bound strictly to purpose/endpoint; never trust client flags.

### Exercise C — Authorization Code and PKCE

In an OIDC Authorization Code Flow, a user enters the right password yet hasn't completed passkey step-up. A developer proposes issuing the authorization code immediately and letting the app prompt for passkey before calling APIs.

Explain why the AS must not issue grants bypassing unmet authentication/authorization requirements. Describe the proper flow so the code issues only after policy passes and the token endpoint still verifies code, PKCE, client binding, redirect URI, and single-use.

**Success criteria:** do not offload proof of completed authentication to the frontend; never equate authorization codes with access tokens.

### Exercise D — Two Parallel Requests

Two MFA requests sharing the same challenge and transaction hit the AS near-simultaneously. Design locking or compare-and-set and tests guaranteeing:

- One transaction never transitions to `TOKEN_ISSUED` from two separate requests without an explicit idempotency policy.
- Challenges cannot be reused against policy.
- Commit failures, timeouts, or late callbacks produce no tokens.

**Success criteria:** issuance conditions evaluated along a reliable synchronized path, never relying on frontend state variables.

### Exercise E — Distinguish Grants

Determine whether interactive login is required for each case:

1. New user login, mandatory MFA incomplete.
2. Service Client Credentials with valid client authentication.
3. Valid Refresh Token Grant, policy does not require re-authentication.
4. SSO session expired per `max_age` and resource needs high assurance.
5. Device Authorization Grant still at `authorization_pending`.

**Guidance:** cases 1 and 5 must not issue user access tokens; cases 2 and 3 can issue tokens per grant and policy without user password entry; case 4 must satisfy re-authentication/step-up requirements.

## 20. Pre-Deployment Checklist

- [ ] Clearly define **when authentication completes per grant policy**, including mandatory factors and assurance.
- [ ] Never issue access tokens, ID tokens, or refresh tokens for grants in `MFA_PENDING`, `FAILED`, `EXPIRED`, or unapproved state.
- [ ] Never treat username existence, correct password, sent OTP, or client callbacks as "authentication complete."
- [ ] Every factor verification outcome is generated and persisted by a **trusted server component**, bound to the exact transaction/client.
- [ ] Maintain isolated pre-auth challenges/sessions with short TTL, attempt limits, and purpose/audience binding; resource servers **must reject** pre-auth references.
- [ ] For OAuth Authorization Code, issue codes only at the right point; token endpoint verifies code, client, redirect URI, PKCE, and single-use.
- [ ] For Device Flow, `authorization_pending`/`slow_down` never carry usable access tokens.
- [ ] For Client Credentials and Refresh Token Grants, identify the exact entity/credential requiring verification per grant; do not force user MFA onto every request.
- [ ] Before issuing tokens, check account status, risk policy, grant/consent, approved scope, and audience.
- [ ] Protect the issuance gate against race conditions, challenge reuse, late callbacks, expirations, and commit failures.
- [ ] Claims `acr`/`amr`/`auth_time`, if issued, accurately reflect verified authentication evidence per profile.
- [ ] Never place passwords, OTPs, recovery codes, private keys, or refresh tokens inside access/ID tokens.
- [ ] Resource servers still verify issuer, signature or introspection, audience, lifetime, token type, scope, and resource permissions.
- [ ] Maintain revocation mechanisms for wrongly issued tokens/sessions, and protect bearer tokens from exposure via URLs, logs, storage, and over TLS.
- [ ] Negative tests prove **token issuers are never called** in any incomplete state.
- [ ] Monitoring and auditing distinguish `AUTHENTICATION_PENDING`, `AUTHENTICATION_COMPLETE`, `GRANT_APPROVED`, and `TOKEN_ISSUED`.

## 21. Self-Check Questions

**1. Is logging in with the right password enough to issue a JWT access token when the account mandates MFA?** No. Only when all mandatory evidence/policy, including MFA, has been server-verified.

**2. Can a challenge code be issued before MFA completes?** Yes, if it is a **purpose-limited pre-authentication artifact**, not an access/ID/refresh token or API-access credential.

**3. If a client sends `mfaCompleted=true`, should the server trust it?** No. Only trusted authentication components may establish verified state.

**4. If MFA passed yet the client lacks approval for the desired scope, may the AS issue a token for that scope?** No. Completed authentication does not imply granted authorization.

**5. In Authorization Code + PKCE, does PKCE replace MFA?** No. PKCE binds the code exchange; MFA/assurance is an independent authentication decision.

**6. While Device Flow is `authorization_pending`, what does the device receive?** OAuth pending error/status; **no access token** until the grant is approved.

**7. Does Client Credentials require the user to enter an OTP?** Not by default. This grant relies on client authentication/authorization, not a user login flow.

**8. Can a valid refresh token obtain access tokens without requiring password re-entry?** Yes per policy, as that is the refresh grant; the AS must still check the refresh token, client, and revocation/risk status.

**9. Can two concurrent MFA requests both issue tokens?** They must not produce grants violating one-time/idempotency policies. Use locks/CAS and challenge/transaction bindings.

**10. Is an ID token with `amr=["pwd","otp"]` valid when OTP hasn't been verified?** No. Claims must reflect genuinely verified authentication methods.

**11. Why do APIs still check audience and scope if the AS issued the token after full MFA?** Because authentication establishes subject/assurance; audience and scope specify which API and privileges the token carries; resource policies still govern record-level access.

**12. If a token was issued early with a TTL of only a few seconds, does the bug still need fixing?** Yes. The token can still be abused during its lifetime; fix the issuance gate and evaluate revocation/investigation.

## 22. Related Standard Documents

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** authorization codes, client credentials, refresh tokens, token endpoint, and grant states.
- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE):** binding authorization code exchanges.
- **RFC 8628 — OAuth 2.0 Device Authorization Grant:** `device_code`, `authorization_pending`, `slow_down`, and polling wait mechanics.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** using bearer access tokens at resource servers.
- **RFC 7009 — OAuth 2.0 Token Revocation:** requesting token revocation.
- **RFC 7662 — OAuth 2.0 Token Introspection:** token state and metadata.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** claims and JWT access token typing per profile.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** grant and token security guidance.
- **OpenID Connect Core 1.0:** user authentication, ID tokens, `auth_time`, `amr`, `acr`, `nonce`.
- **Web Authentication (WebAuthn) specification:** challenges, assertions, and public-key authentication verification.

**Conclusion:** a single succeeded authentication step **must never be equated** with an eligible grant. Only when **every mandatory factor and policy has been verified by the server**, **privileges/audience have been approved by the AS**, and **the issuance transaction has transitioned safely** may the system issue real access credentials. Pending, failed, expired, or unverifiable states must **terminate without emitting any usable access/ID/refresh token**.

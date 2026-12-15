# Recovery API authentication

An account recovery API must serve users who can no longer use some or all of their normal sign-in methods. If every endpoint required signing in first, users might have no path to recover. If every endpoint were treated as public, attackers could exploit them to change passwords or replace authentication factors.

The solution is to divide the journey into explicit trust levels. A request to start recovery does not prove account ownership. Valid recovery evidence can produce limited authority for a single transaction; nor does that authority equal a full login session.

This lesson presents how to authenticate and authorize APIs for password, MFA, passkey, or authenticator device recovery, with a focus on never letting permissions exceed the verified evidence.

## 1. Distinguishing identification, authentication, and authorization

Three concepts must be kept separate in server code:

| Concept | Question to answer | Example |
| --- | --- | --- |
| Account identification | Which account does the request refer to? | Caller enters an email address |
| Recovery evidence verification | What valid evidence has the caller presented? | Single-use token, backup code, still-usable factor |
| Operation authorization | What does that evidence permit in this transaction? | Setting a new password, but not removing MFA |

Email addresses, usernames, and account IDs are identifying data; merely knowing them does not prove recovery authority. Likewise, an unpredictable `requestId` can help locate a transaction without being implicitly treated as sufficient proof to change authentication factors.

In some designs, a transaction identifier simultaneously serves as a secret capability. When choosing that approach, the design must explicitly declare that it is an authentication credential and protect it accordingly. Do not call a value “lookup-only” while allowing anyone holding it to perform sensitive operations.

Recovery must also be distinguished from replacing a factor while the user can still authenticate with another method. NIST describes recovery methods and requirements in the context of identity assurance, rather than treating every lost-factor scenario as an identical workflow. See [NIST SP 800-63B: Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html).

## 2. Partitioning the API by trust level

The table below is an illustrative API contract. Path names and permission scopes are design choices of this lesson, not mandatory endpoint names from a standard.

| Illustrative endpoint | Information caller must hold | Permitted authority |
| --- | --- | --- |
| POST /recovery/requests | May be unauthenticated; provides identifier and supported purpose | Propose starting recovery |
| POST /recovery/proofs | Transaction ID together with server-required evidence | Submit evidence for server verification |
| GET /recovery/session | Valid recovery credential | Read minimal state of that recovery session |
| POST /recovery/password | Credential with password-setting permission for the exact transaction | Set a new password |
| POST /recovery/authenticators/options | Credential with permission to re-enroll the corresponding factor | Obtain registration challenge or initiation data |
| POST /recovery/authenticators/finish | Credential, registration result, and additional conditions | Complete binding of the authorized factor |
| POST /recovery/cancel | Permission to cancel the corresponding transaction | Terminate the recovery session or transaction |

The evidence-submission endpoint may not yet receive a recovery credential because that is where the credential is created. Even so, the server must still verify the evidence, state, attempt count, and related conditions before granting authority.

Conversely, account-changing endpoints must not rely solely on the caller knowing an email or `requestId`. Every non-public request must enforce access control at the endpoint; the gateway does not replace all of these decisions. This principle is also stated in [OWASP: REST Security](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html#access-control).

“No normal login required” and “no evidence required” are two different states. A controller may be configured to allow unauthenticated callers to reach the token submission route, but the handler layer must still authenticate the token before doing anything sensitive.

## 3. Do not grant authority upon request initiation

For example, a user starts a password reset flow:

~~~http
POST /recovery/requests HTTP/1.1
Host: accounts.example.com
Content-Type: application/json

{
  "identifier": "user@example.com",
  "purpose": "PASSWORD_RESET"
}
~~~

The external response may be:

~~~http
HTTP/1.1 202 Accepted
Cache-Control: no-store
Content-Type: application/json

{
  "message": "If the request matches, instructions will be sent through the registered channel."
}
~~~

The 202 status code in the example only indicates that the request has been accepted under the public contract. It does not confirm that the account exists, does not confirm that the email belongs to the caller, and does not mean the account has been modified.

Content, response shape, and timing behavior must all be consistent to reduce account enumeration. Do not additionally return “MFA enabled”, a full recovery address, or a special status only when an account exists. If the design returns a tracking ID to the client, its behavior must also be evaluated for both existing and non-existing accounts.

OWASP recommends consistent responses and recovery tokens that are securely generated, sufficiently unpredictable, time-limited, and single-use. See [OWASP: Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

At this stage, the server must not yet:

- Create a full login session for the caller.
- Issue a credential permitting a password change merely because the email is well-formed.
- Remove MFA or change the recovery address.
- Lock the account merely because a recovery request was received.
- Send evidence to a new address arbitrarily entered by the caller without a verified basis.

Rate limits, CAPTCHA, and risk scoring can constrain abuse at the initiation step. They do not authenticate account ownership.

## 4. Exchanging evidence for scoped recovery authority

A controllable model uses initial evidence to create a dedicated recovery session.

~~~mermaid
stateDiagram-v2
    [*] --> Requested: Request accepted
    Requested --> ProofPending: Verification method prepared
    ProofPending --> Authorized: Sufficient evidence per policy
    ProofPending --> Denied: Expired or conditions exceeded
    Authorized --> Completed: Authorized operation succeeded
    Authorized --> Cancelled: Cancelled or revoked
    Authorized --> Expired: Time limit expired
    Completed --> [*]
    Cancelled --> [*]
    Expired --> [*]
    Denied --> [*]
~~~

This is an illustrative state model. A system may require multiple verification steps or waiting periods; it must not transition to Authorized merely because the UI displayed a success screen.

Example of submitting evidence:

~~~http
POST /recovery/proofs HTTP/1.1
Host: accounts.example.com
Content-Type: application/json

{
  "requestId": "EXAMPLE_REQUEST_ID",
  "proofType": "ISSUED_RECOVERY_TOKEN",
  "proof": "EXAMPLE_RECOVERY_TOKEN"
}
~~~

The strings above are illustrative placeholders only. The server must look up the transaction, check the permitted method, and verify the evidence bound to that transaction.

If the evidence is sufficient for the requested purpose, the server creates a new credential. This recovery credential should be bound to:

~~~yaml
credentialType: RECOVERY_SESSION
accountId: server-resolved-account
transactionId: server-resolved-transaction
purpose: PASSWORD_RESET
permissions:
  - recovery:password:commit
expiresAt: server-defined-deadline
proofContext: server-verified-evidence
state: ACTIVE
~~~

This is an internal server-side data model, not content the client is allowed to self-assert to be trusted.

### Critical bindings

`AccountId` must come from the transaction record or a verified source. Permissions and purpose must be decided by server policy. A client must not turn a password-setting permission into an MFA-removal permission by changing a JSON field.

Initial evidence and the session credential are two secrets with separate lifecycles. When exchanging a single-use token, marking it consumed and creating the session must be concurrency-controlled so that two holders of the same token cannot create two independent sessions.

After a session is successfully created, do not continue accepting the old token as an alternative authentication mechanism across all endpoints.

## 5. Choosing a credential transport mechanism

### Cookies for browser applications

A web application may use a dedicated, server-issued recovery session cookie with `Secure`, `HttpOnly`, and an appropriate `SameSite` attribute. Do not reuse that cookie as a full login cookie.

When the browser automatically sends cookies, state-changing endpoints need appropriate CSRF protection. `SameSite` is a supporting layer; it should not be treated as the entire CSRF defense. The [OWASP: CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) guide covers mechanisms such as anti-CSRF tokens and origin verification.

A new recovery session needs a server-generated value, avoiding reuse of a client-chosen session ID. If a user is currently signed into account A while recovering account B, the server must enforce explicit transaction binding or require separating the journeys; it must not silently take the login cookie's account as the recovery target.

### Bearer tokens in Authorization

An API intended for a client that actively manages credentials may choose to send the token as follows:

~~~http
POST /recovery/password HTTP/1.1
Host: accounts.example.com
Authorization: Bearer EXAMPLE_RECOVERY_SESSION
Content-Type: application/json

{
  "newPassword": "EXAMPLE_NEW_PASSWORD"
}
~~~

The body does not need an `accountId` to decide which account gets its password changed. The server derives the operation target from the authenticated credential and its associated transaction.

Bearer tokens have the property that whoever possesses the token can exercise its associated authority, so the token must be protected in transit and at rest. RFC 6750 describes this mechanism and using the `Authorization` header in an OAuth context. The example here illustrates credential transport and does not claim the entire recovery flow is an OAuth protocol. See [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html).

Do not place the session credential in the query string for API convenience. Do not log the `Authorization` header in access logs or error-tracking tools. HTTPS must be used across all points handling valid credentials.

### Do not accept ambiguous credentials

For each endpoint, define the exact credential type accepted. If multiple mechanisms are used for different clients, establish a clear resolution rule when a request carries both a cookie and `Authorization`; unsupported combinations may be rejected.

Do not sequentially fall back from “recovery token invalid, try login cookie,” or vice versa, if doing so switches the caller to a different authority outside the endpoint's contract.

CORS does not prove the caller's identity. An API key embedded in a web or mobile app also does not prove that the user is the owner of the account being recovered.

## 6. Authenticate the credential before authorizing the action

An endpoint handler can be described in pseudocode:

~~~text
handlePasswordReset(request):
    credential = extractOnlySupportedRecoveryCredential(request)
    principal = recoveryAuthenticator.authenticate(credential)

    require principal.type == RECOVERY_SESSION
    require principal.permission includes recovery:password:commit

    transaction = loadTransaction(principal.transactionId)

    require transaction.accountId == principal.accountId
    require transaction.purpose == PASSWORD_RESET
    require transaction.state == AUTHORIZED
    require principal and transaction are not expired or revoked
    require current recovery policy still permits the operation

    validateNewPassword(request.body.newPassword)

    commitAtomically:
        require transaction and credential are still usable
        updatePassword(transaction.accountId)
        consumeRecoveryCredential()
        completeTransaction()
        applyRequiredSessionRevocation()
        recordNotificationOutboxEvent()

    dispatchRecordedNotificationAsynchronously()
    return minimalSuccessResponse()
~~~

This is pseudocode illustrating control order, not a complete implementation.

A check performed at the start of a request may become stale before data is written. Therefore, upon completion, single-use conditions must be re-verified within the same transaction or appropriate atomic coordination mechanism.

### Do not trust verification flags sent by the client

The following fields do not grant authority, even if the client sends the expected types:

~~~json
{
  "verified": true,
  "mfaPassed": true,
  "accountId": "TARGET_ACCOUNT",
  "allowedAction": "REMOVE_ALL_AUTHENTICATORS"
}
~~~

The server may reject out-of-contract fields. It must not use them as the source of truth for verification state, target account, or granted permissions.

### Do not extrapolate evidence to other operations

A token sufficient to set a new password is not necessarily sufficient to:

- Remove an existing MFA factor.
- Register a replacement passkey.
- Change the recovery email or phone number.
- Disable security alerts.
- Issue a login session authorized to perform arbitrary actions.

If these operations are to be allowed, policy must specify the additional evidence and conditions required. “Passed the recovery API” is not a clear enough assurance level to serve as an authorization basis.

## 7. Opaque tokens and JWTs require different controls

### Opaque credentials

An opaque token is a random string carrying no business meaning for the client to decode. The server looks up the record to obtain the account, transaction, permissions, and state.

This approach supports revocation and single-use relatively directly, but requires an available state store and proper concurrency handling. For high-entropy random tokens, an appropriate hash can be stored to limit exposure of the raw token from the database. Short OTP codes have different guessing properties; one must not infer that hashing suffices in place of attempt limits.

If the state store is unavailable, sensitive endpoints must not fall back to accepting tokens without verification. The system must return a controlled error and leave the account unchanged.

### JWT credentials

If JWTs are chosen, a valid signature only proves the token conforms to the checked cryptographic rules. The server must also enforce the allowed algorithm, issuer, audience, expiration, token type, and relevant transaction bindings.

Separate validation rules are needed between login tokens and recovery tokens to prevent one token type from being accepted where the other is expected. RFC 8725 discusses audience, explicit typing, and mutually exclusive validation rules for different JWT types. See [RFC 8725: JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.12).

An unexpired `exp` does not mean the token has not been used. A `jti` does not automatically provide replay protection if the server does not track consumption or have an equivalent stateful mechanism.

Do not use claim fields submitted by the client in the body to override verified claims, and do not select keys or algorithms solely from untrusted data in the token.

## 8. Error responses and retryability

The API must provide enough information for the client to proceed while avoiding becoming a channel for enumerating accounts or probing evidence.

| Scenario | Illustrative response behavior |
| --- | --- |
| Request initiated with an identifier that does or does not have an account | Consistent public response |
| Missing or invalid recovery credential | Generic authentication error; do not return tokens or internal details |
| Valid credential lacking permission for the operation | Deny authorization; do not auto-escalate scope |
| New password fails policy | Appropriate message after the caller has passed required controls |
| Evidence attempt limit exceeded | Stop further attempts per policy and return anti-abuse response |
| Transaction already completed or revoked | Do not allow executing the change a second time |
| State-checking service failure | Do not modify the account; return a controlled temporary error |

For endpoints protected by HTTP authentication, status codes such as 401 for missing or invalid credentials and 403 for unauthorized requests should be used consistently per the contract. Do not mechanically apply one error code to every step of the journey, especially public endpoints requiring anti-enumeration.

Do not put detailed reasons such as “account exists but MFA is not enabled” into responses for callers not authorized to know that state. Internal operational logs may include error classifications and non-secret correlation IDs; they must not contain tokens, passwords, or backup codes.

### Lost response after a successful change

A client may send a password-change request that the server completes, only for the connection to drop before the response arrives. If the client resends the same credential, single-use enforcement must remain in effect.

An idempotency mechanism or a separate minimal result-reading permission may be designed. These mechanisms must still be bound to the transaction and must not permit a second modification. Do not reactivate a consumed credential just to make retries “succeed easily.”

If no safe confirmation channel is available, the UI can guide the user to try signing in normally or restart through the permitted flow.

## 9. Service authentication does not replace user evidence

In a multi-service architecture, an API gateway or application backend may call the recovery service using mTLS or workload credentials. That answers which service is calling, not which user has proven recovery authority.

The service executing the change must receive a transaction context whose integrity is protected and whose origin can be verified. Do not trust a header such as `X-Account-Id` or `X-Recovery-Verified` if any external client can send it to the ingress.

Workload credentials should have an appropriate functional scope. Avoid designing an API key where merely knowing it and an `accountId` allows resetting the password for any account, relying entirely on the UI for safety.

If a support agent is involved, the agent's identity, operational permission, and the requester's evidence remain distinct elements. An authenticated agent does not make every recovery request they receive valid.

After recovery completes, the system must terminate the used recovery authority, enforce policy on at-risk sessions or factors, and notify through an appropriate channel. Do not automatically issue a full login session merely to shortcut the user experience.

A sound recovery API design allows users to begin while unauthenticated, but permits account changes only after the server has verified sufficient evidence and issued the exact authorization for the exact transaction.

# Authentication failure

**Authentication failure** is a situation where the system does not accept a request as having satisfied the required authentication conditions. Causes can include a wrong password, an invalid OTP code, a revoked credential, a token not meant for the application, or evidence that no longer matches the current authentication attempt.

Handling failures is not just returning the line “Login failed”. The application must preserve proper security state, avoid disclosing account details, limit credential guessing, and provide enough internal data to distinguish user mistakes, attacks, and infrastructure incidents.

In IAM, a sound design must answer: at which step did the request fail, what does the server actually know, and what is the caller permitted to do after the failure.

## 1. Distinguishing authentication failure from other outcomes

A rejected request is not always caused by an invalid credential.

| Situation | Nature | Appropriate behavior |
| --- | --- | --- |
| Password mismatch | Authentication evidence rejected | Do not create a full login context |
| Expired token or invalid signature | Credential presented for request rejected | Do not trust unverified claims |
| Valid password but MFA still missing | Authentication incomplete | Only allow continuing the missing step |
| Authenticated but lacks permission to view resource | Authorization failure | Do not ask the user to guess their password again |
| Attempt budget exceeded | Rate-limited before or during authentication | Enforce limiting policy and respond appropriately |
| Credential store or IdP unresponsive | Unable to complete check due to incident | Do not default to wrong password or successful authentication |
| Request missing fields or malformed | Input error | Handle per input contract |
| User closes authentication dialog | Flow canceled or abandoned | Do not log by default as submitting a wrong secret |

For example, Linh is logged in but lacks permission to view someone else's payroll. That is an authorization decision. Forcing Linh to re-enter the right password will not grant payroll viewing rights.

Conversely, if only the password step succeeded in an MFA-required flow, the application must not create a full-privilege session and expect the UI to block the user at the OTP step.

Also separate per-step outcomes from the final outcome. “Correct password” can be a successful verification event, yet still not mean “login succeeded”.

## 2. Common causes

### 2.1. Invalid evidence

Examples include password mismatch, an OTP outside the acceptance window, an unverifiable signature, or a certificate not accepted under policy.

Information presented by the user counts as evidence only after verification via the right mechanism. Reading a JWT payload does not mean the signature is valid; parsing a certificate file does not prove the presenter controls the private key.

### 2.2. Expired or already-used evidence

A mathematically valid code may still be rejected because it was already used, the challenge expired, or the credential was revoked.

For OTPs, checking expiration and checking replay protection are two separate tasks. A code still within the time window must not be reused automatically after being accepted for the same scope.

### 2.3. Wrong context

A token may be validly issued yet intended for another service. A challenge response may carry a valid signature yet belong to a different authentication attempt.

The server must verify the right issuer, audience, relying party, challenge, token type, and protocol-mandated conditions. Never skip a condition merely because cryptographic verification passed.

### 2.4. Disallowed account or credential state

A disabled account, an unactivated credential, or a revoked authenticator can cause a request to be rejected even if the supplied secret was previously correct.

A secret known to be correct does not grant authority to bypass current state.

### 2.5. Operational errors

Lost datastore connectivity, inability to retrieve necessary info from the IdP, or clock-sync failures can prevent an authentication from completing.

These cases must be identified distinctly inside internal systems. If every exception turns into “wrong password”, operations teams may not realize all users are being hit by an outage.

## 3. Separating internal reasons from public responses

The server may need detailed context for testing and investigation, yet unauthenticated callers must not receive all of that detail.

Examples of internal reasons:

```text
INVALID_PASSWORD
UNKNOWN_IDENTIFIER
CREDENTIAL_REVOKED
ACCOUNT_DISABLED
OTP_REPLAYED
CHALLENGE_EXPIRED
TOKEN_AUDIENCE_MISMATCH
RATE_LIMITED
DEPENDENCY_UNAVAILABLE
```

These names are illustrative application choices, not universal standard error codes.

On a public login endpoint, multiple account-related reasons can map to the same message:

```json
{
  "code": "AUTHENTICATION_FAILED",
  "message": "Unable to sign in with the provided credentials.",
  "requestId": "req-demo-108"
}
```

Do not return “email does not exist”, “wrong password”, and “this account is locked” respectively if doing so lets outsiders distinguish whether an account exists or its state.

[OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) discusses using generic responses to limit account enumeration, while noting that differences in response codes and processing times can also leak information.

A single generic string is not enough if:

- Non-existent accounts return immediately while real accounts always run an expensive check.
- The two cases use different HTTP statuses or redirects.
- Response headers, cookies, or payload sizes create a consistent signal.
- Recovery endpoints disclose everything the login endpoint hides.

Applications must curb unnecessary differences and test actual behavior. Never claim an entire request is “constant time” merely because one internal comparison was designed safely.

For passwords, one way to reduce fast-exit paths is running a dummy verification with appropriate test data when no account is found. This must sit behind resource-limiting measures, because password verification is inherently expensive.

## 4. Mapping HTTP responses accurately to context

HTTP status serves the protocol contract. It does not replace the application's authentication state model.

Per [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2), a 401 response indicates the request lacks valid authentication credentials for the target resource and must include an appropriate challenge in `WWW-Authenticate`. A 403 response indicates the server refuses to authorize the request; do not assume every 403 can be fixed by logging in again.

Common scenarios:

| Context | Response to consider |
| --- | --- |
| Request to protected resource lacks valid credential | 401 with appropriate challenge |
| Bearer token presented but expired or invalid | Per Bearer `invalid_token` error |
| Valid Bearer token lacking required scope | Per `insufficient_scope` error, typically 403 |
| Request limit exceeded | 429 per policy |
| Service temporarily unable to complete check | Appropriate availability error, such as 503 when semantically accurate |
| Custom login form or API | Follow the designed contract for that endpoint |

[RFC 6750, Section 3](https://www.rfc-editor.org/rfc/rfc6750.html#section-3) defines responses for Bearer-protected resources. Do not take resource server errors and apply them arbitrarily to token endpoints, password forms, or every API.

Example when a request presented an unacceptable Bearer token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="reports", error="invalid_token"
Cache-Control: no-store
Content-Type: application/json

{
  "code": "AUTHENTICATION_REQUIRED",
  "requestId": "req-demo-109"
}
```

If a request presents no authentication info, a Bearer response should not infer a detailed error like “token expired”.

Code 429 and optional `Retry-After` are described in [RFC 6585, Section 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4). Per-account limiting must also be designed so it does not inadvertently become an account enumeration channel.

An HTML page showing a login error may return successfully at the transport layer, yet the application must keep the authentication result as failed. Conversely, APIs should not use 200 for all errors just to simplify UI handling, misleading clients and monitoring about the contract.

## 5. Limiting credential guessing without creating a user lockout vector

Three behavior types must be distinguished:

- **Brute force:** trying many secret values against one or a few targets.
- **Password spraying:** trying a few common passwords across many accounts.
- **Credential stuffing:** trying identifier-password pairs leaked elsewhere.

Limiting by a single IP does not stop multi-source attacks. Limiting solely by account can also be abused to disrupt real users.

A design can combine multiple dimensions:

```text
budget by account or attempted identifier
+ budget by credential or MFA step
+ budget by source and source group
+ service-wide resource limits
+ flow risk signals
```

Do not trust a client-supplied IP header. If behind reverse proxies, the application must define which proxies are trusted and how to extract the source address per deployment configuration.

### Backoff windows and temporary locks

Applications can use progressive delays, attempt limits within a window, or temporary locks per policy. Thresholds, observation windows, and recovery methods must be clear.

Permanently locking an account after a few external failed requests creates a denial-of-service vector. Overly lax unlock flows create a bypass around anti-guessing controls.

There is no universal “5 attempts is safe” number for every method. Short OTPs, passwords, public keys, and recovery endpoints have different properties.

### Limit state must be consistent

If two instances both read failure count 4 and both write 5, the system may permit more attempts than intended. Counters, budget reservations, or state updates need appropriate atomicity.

If a request rolls back because of a wrong password, the attempt count must not inadvertently roll back with it. Request accounting and verification results can be separated by design, provided real failures are reliably counted.

One valid password must not automatically erase failed OTP history if MFA remains incomplete. Similarly, creating a new attempt or clicking resend code must not always refresh the entire attempt budget.

CAPTCHA can assist in curbing automation in certain flows, but never replaces authentication, credential protection, or state controls.

## 6. Preserving correct state across multi-step failures

A flow can be modeled as follows:

```mermaid
flowchart TD
    A["Start authentication"] --> B["Validate input and attempt budget"]
    B --> C["Verify primary evidence"]
    C --> D{"Evidence and state valid?"}
    D -->|"No"| E["Deny outcome, do not create full session"]
    D -->|"Yes"| F{"MFA still required?"}
    F -->|"Yes"| G["Restricted attempt awaiting MFA step"]
    G --> H["Verify remaining step"]
    H --> I{"Entire policy satisfied?"}
    I -->|"No"| E
    I -->|"Yes"| J["Complete and create authentication context"]
    F -->|"No"| J
```

The MFA-pending state should only permit continuing that exact flow. It must not access APIs requiring a fully authenticated session.

Illustrative data managed by the example application:

```json
{
  "attemptId": "attempt-demo-205",
  "subjectId": "user-demo-42",
  "state": "MFA_PENDING",
  "primaryProofVerified": true,
  "requiredNextStep": "TOTP",
  "expiresAt": "2026-01-15T09:05:00Z"
}
```

These fields are server-generated and server-protected. Clients must not alter `state` to `AUTHENTICATED` or send `mfaVerified=true` to skip verification.

When an OTP is wrong, only update state and budget per policy. Do not issue a full session with an added “unverified MFA” flag that other APIs might forget to check.

When a challenge expires, cancel or terminate the attempt per contract. Never allow evidence from an old attempt to complete a new attempt merely because the user ID matches.

For an already logged-in user whose reauthentication for a sensitive action fails, deny that operation. Whether to terminate the current session is a decision based on policy and risk signals; do not assume every typo must revoke all sessions of the account.

## 7. Infrastructure errors must halt new access grants without sufficient evidence

Suppose the password verifier finished checking, yet the MFA system is unreachable. The application must not treat the MFA requirement as optional merely because an outage is happening.

The rule is never to grant a new authentication context exceeding verified evidence. However, that does not mean killing all active sessions whenever an auxiliary service fails. Existing sessions must continue to be evaluated according to their validity policy and actual dependencies.

Cases to keep distinct:

| Incident | What not to do | Required design handling |
| --- | --- | --- |
| Credential store timeout | Log that the user entered a wrong password | Classify dependency error and do not complete authentication |
| MFA provider unresponsive | Automatically skip MFA | Return appropriate error or use an approved alternative |
| Unable to record replay-protection state | Accept OTP without marking consumed | Do not complete single-use evidence |
| Unable to create session | Return a fake login-success cookie | Reflect session-creation failure, not wrong credential |
| Unable to fetch mandatory revocation data | Default to credential not revoked | Follow defined status-checking policy |

Cached fallbacks must have clear trust conditions and expirations. “Network is failing” is not a blanket excuse to trust stale data indefinitely.

Circuit breakers or retries can protect services, but retries must be bounded and suited to idempotency. Do not endlessly retry an operation that consumes an OTP or creates sessions without checking prior outcomes.

Dependency errors can still consume request budgets to protect the system. They should not be logged as “password definitely wrong” when the verifier never reached that conclusion.

## 8. Illustrative processing flow for password authentication

The snippet below is orchestration pseudocode, not a password-hashing implementation or a complete login protocol:

```text
authenticatePassword(request):

    validateBoundedInput(request)
    identifier = normalizeIdentifierByAccountRules(request.identifier)
    password = preservePasswordAccordingToPasswordPolicy(request.password)

    admission = atomicallyReserveRequestBudget(
        identifier,
        trustedRequestSource(request)
    )

    if admission is denied:
        recordOutcome(THROTTLED)
        return protocolAppropriateThrottleResponse()

    try:
        record = findAccountAndPasswordVerifier(identifier)

        verifier = record exists
            ? record.passwordVerifier
            : configuredDummyPasswordVerifier

        proofValid = safePasswordVerify(password, verifier)

    catch dependencyOrVerifierFailure:
        recordOutcome(UNAVAILABLE)
        return protocolAppropriateUnavailableResponse()

    if record is absent:
        recordDefinitiveCredentialFailureForAttemptedIdentifier()
        return genericAuthenticationFailure()

    if not proofValid or not record.accountAllowsAuthentication:
        recordDefinitiveRejectionWithInternalReason()
        return genericAuthenticationFailure()

    if requiredAuthenticationPolicyNeedsMoreEvidence(record):
        attempt = createRestrictedPendingAttemptAfterStateRecheck(record)
        return nextStepResponse(attempt)

    result = finalizeAuthenticationAfterStateRecheck(record)

    if result is unavailable:
        recordOutcome(UNAVAILABLE)
        return protocolAppropriateUnavailableResponse()

    recordOutcome(AUTHENTICATED)
    return protocolAppropriateSuccessResponse(result)
```

Key details:

- Normalizing identifiers by account rules does not mean trimming or mutating passwords.
- Input validation must bound resources while remaining aligned with the published password policy.
- Dummy verifiers reduce processing differences when accounts do not exist; never create a dummy account that can log in.
- Internal reasons can be more detailed than public responses.
- Recheck necessary state before issuing results, since an account or credential could be disabled after the initial read.
- Sessions are issued only after satisfying the entire flow policy.

If the application supports multiple login methods, do not collapse every exception into a `passwordCorrect` boolean. Preserve outcomes such as proof rejection, next step required, throttled, and availability error long enough to handle properly.

## 9. Log enough to investigate without turning logs into a credential store

Illustrative lesson-defined internal event:

```json
{
  "eventType": "authentication.attempt",
  "requestId": "req-demo-108",
  "attemptId": "attempt-demo-205",
  "targetSubjectId": "user-demo-42",
  "authenticatedActorId": null,
  "verifiedTenantId": null,
  "stage": "PASSWORD_PROOF",
  "outcome": "REJECTED",
  "reasonCode": "INVALID_PASSWORD",
  "method": "PASSWORD",
  "sourceCorrelationRef": "source-demo-83",
  "policyVersion": "auth-policy-demo-4"
}
```

`targetSubjectId` is the account located for verification; it does not prove the sender owns that account. Thus, `authenticatedActorId` can remain null when login fails.

If the subject's tenant is unverified, do not write a client-claimed tenant into a field meaning “verified”. Requested context can be recorded in a separate field with a clear trust level.

You do not need passwords, OTPs, seeds, private keys, refresh tokens, or raw `Authorization` headers and cookies to analyze failure rates. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude) lists authentication data and secrets to exclude from direct logging.

Check access logs, traces, error reports, and request analytics tools too. Stripping passwords from application logs is not enough if a proxy layer still logs raw request bodies.

If correlating attempts on an unauthenticated identifier, use a reference ID designed for that purpose. Plain hashing of emails does not guarantee anonymity, because emails can be guessed and matched.

Logs require proper access controls, retention limits, and tamper resistance. Caller-supplied data must be sanitized so it cannot inject newlines or misleading content into logs.

## 10. Track failure patterns rather than just total counts

A “login errors spiking” chart is not enough to identify the cause. Segment by stage and outcome category.

Example metric groups:

```text
authentication attempts:
    authenticated
    rejected
    challenged
    throttled
    unavailable
    cancelled

stages:
    password
    otp
    public_key
    token_validation
    session_creation
```

Do not use user ID, email, or token as unbounded metric labels. Investigation details belong in an event store or log archive with proper access control.

Patterns can suggest different issues:

| Observed pattern | Potential issue to investigate |
| --- | --- |
| One account with many failures from many sources | Distributed credential guessing or misconfigured client |
| One source trying many identifiers | Account enumeration, spraying, or stuffing |
| OTP errors spiking after deployment | Misconfiguration, clock skew, or state bug |
| Dependency errors spiking across all users | Availability incident |
| Many rejections followed by success from an unusual environment | Potential account takeover needing evaluation |
| Many requests using old tokens after credential change | Un-updated clients or continued use of exposed credentials |

These patterns are signals, not automatic verdicts. A user mistyping a few times before succeeding is normal in many situations.

Alerts should carry context and avoid sending an email per failed request. Otherwise, alerting can become a noise generator or train users to ignore critical notices.

## 11. Supporting users without creating bypass paths

Generic responses can still offer helpful guidance: check credentials, try another registered method, or start recovery via the provided flow.

During an OTP step already bound to a valid attempt, the UI can advise checking device time or entering a fresh code. That differs from a public endpoint disclosing that a specific email has TOTP enabled.

Never fix login failures by:

- Disabling certificate or signature verification “to retry faster”.
- Skipping audience checks because a token's signature is valid.
- Letting users reset MFA solely by knowing an email address.
- Recording raw credentials inside support tickets.
- Opening a shared admin account so users can bypass an outage.
- Treating permission-loading failures as access allowed.

Support staff can use a request ID to look up the reason in an authorized system. Users should never have to supply their passwords or live codes so staff can reproduce steps for them.

When an infrastructure error is the cause, messages should reflect retryability without blaming the user. When missing authorization is the cause, route to the proper access-request workflow; never tell users to change their password as if that solves permissions.

## 12. Scenarios to verify

| Scenario | Required outcome |
| --- | --- |
| Non-existent identifier | Public response does not reveal account existence |
| Wrong password on real account | No session created, classified under proper rejection group |
| Correct password but disabled account | Authentication does not complete |
| Correct password, wrong OTP | Cannot access APIs requiring full authentication |
| Already-used OTP | Replay not accepted |
| Response to an old challenge | Does not complete a new attempt |
| Validly signed token with wrong audience | Not trusted for the current resource |
| Invalid token on Bearer resource | Responds per Bearer contract and challenge |
| Authenticated but missing permission | Not equated with wrong password |
| Multiple IPs trying one account | Limits do not rely solely on per-IP counts |
| Creating a new attempt after each wrong OTP | Does not refresh the entire attempt budget |
| Two requests concurrently update failure counter | No lost updates allowing threshold bypass |
| Credential store timeout | Classified as availability error, no new access granted |
| MFA provider error | Does not automatically skip MFA |
| Session creation fails after valid proof | Does not return a fake login-success response |
| Request carrying secret data | Logs and traces do not record secret values |
| Changing tenant in unauthenticated request | Does not create verified tenant from self-claimed input |
| Logged-in user fails reauthentication | Denies sensitive operation per policy |
| Client sends auth-success flag | Flag does not replace server checks |
| Attack causing mass login failures | Alerting and limits avoid uncontrolled mass lockouts |

Testing must inspect response bodies, headers, cookies, attempt state, counters, and logged data. For timing-based account enumeration risks, evaluate real latency distributions; a single measurement does not prove zero difference.

Authentication failure is a security outcome requiring deliberate design. Applications must reject at the right moment, preserve unverified boundaries, and help operators understand causes without handing extra data or permissions to untrusted callers.

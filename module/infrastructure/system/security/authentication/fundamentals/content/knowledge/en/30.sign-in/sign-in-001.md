# Login request — Designing secure login requests

When a user clicks **Sign in**, the browser sends a request to the authentication system. The request may contain an account identifier, an authentication method selection, a challenge, or data to continue a pending login transaction. However, receiving a request does not prove the sender is the account owner. The request only initiates or continues a workflow; the system must verify the proof, bind the request to the right browser/transaction, and issue a session only after all checks pass.

For example, a web application has an email and password form. An attacker can send thousands of requests to guess passwords, probe which emails exist, test leaked credentials, or force a victim to log into an account controlled by the attacker. A passkey flow can also be abused if a challenge is reused or the origin is not checked. Therefore, login request design must cover protocol protection, anti-automation, input validation, state management, and error handling.

Within the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this lesson connects credentials, passwords, MFA, passkeys, tokens, sessions, and trust boundaries. Learners will learn how to model a login transaction, choose appropriate methods, bind state/challenge/redirect, limit enumeration and brute force, handle retries safely, record minimal audit events, and avoid creating a session before authentication completes.

## 1. What is a login request?

A **login request** is a message sent by a client to the system to start or continue a sign-in workflow. It can be:

- A request to display the login page or fetch method configuration.
- A request submitting an identifier and password.
- A request asking for a WebAuthn challenge for a passkey.
- A request submitting an assertion from an authenticator.
- A request to start MFA or submit a code/challenge response.
- A request initiating a federation redirect to an Identity Provider.
- A request continuing a transaction after the user completes an authentication step.

A login request is not synonymous with a successful authentication. Distinguish between:

| Component | Role |
| --- | --- |
| **Login request** | Initiates or continues a login transaction |
| **Credential/assertion** | Proof submitted or generated to demonstrate control of an authenticator |
| **Authentication decision** | The server's result after verifying proof and policy |
| **Session/token issuance** | Issuing session credentials after successful authentication |
| **Authorization** | Deciding whether the principal is permitted to access a resource or perform an action |

The client may request password, passkey, or MFA methods, but the server must decide which methods are permitted for the account, tenant, client, and required assurance level. Do not trust a client-supplied field such as **isAdmin**, **mfaPassed**, or **authenticated=true**.

## 2. Components and trust boundaries

A typical sign-in flow includes these components:

- **User agent:** the browser or application interacting with the user.
- **Login UI/client:** renders the form, starts the transaction, and sends requests.
- **Authentication service:** manages transactions, looks up accounts, verifies credentials, and enforces policy.
- **Credential store:** stores password verifiers, passkey public keys, authenticator metadata, or references to the credential system.
- **Risk/abuse controls:** rate limiting, automation detection, device signals, and risk evaluation.
- **Session/token service:** creates a session cookie or token after authentication.
- **Audit/monitoring:** records events for operations and investigations.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser / Client
    participant L as Login endpoint
    participant A as Authentication service
    participant C as Credential store
    participant S as Session service
    U->>B: Open login page
    B->>L: Request login transaction
    L->>A: Validate request and create transaction
    A-->>B: Transaction ID / allowed methods
    U->>B: Submit credential or assertion
    B->>L: Authentication response + transaction
    L->>A: Verify proof and risk policy
    A->>C: Check credential
    C-->>A: Verification result
    A->>A: Authentication / step-up decision
    A->>S: Create session if successful
    S-->>B: Session cookie or token
~~~

Important trust boundaries:

1. Requests from the browser are untrusted data, even when coming from the official login page.
2. Headers such as Host, Origin, Referer, and forwarded headers must be processed according to trusted proxy configuration; never let the client determine internal host/scheme.
3. The credential store and signing/session keys are sensitive assets; the login endpoint must not return or log them.
4. The client only receives the necessary outcome; principal, assurance, and session decisions must be generated server-side.
5. Every callback, challenge response, and MFA response must be bound to the right transaction and subject.

## 3. Lifecycle of a login transaction

Do not handle logins as unrelated, standalone requests. Create a server-side **login transaction** with an unpredictable ID, short TTL, and controlled state.

~~~mermaid
stateDiagram-v2
    [*] --> CREATED: User starts login
    CREATED --> METHOD_SELECTED: Valid method selected
    METHOD_SELECTED --> CHALLENGE_ISSUED: Server issues challenge
    CHALLENGE_ISSUED --> PRIMARY_VERIFIED: Primary credential valid
    PRIMARY_VERIFIED --> STEP_UP_REQUIRED: Policy requires additional factor
    PRIMARY_VERIFIED --> AUTHENTICATED: No step-up required
    STEP_UP_REQUIRED --> AUTHENTICATED: Step-up valid
    AUTHENTICATED --> SESSION_ISSUED: Create new session
    CREATED --> EXPIRED: TTL exceeded
    CHALLENGE_ISSUED --> FAILED: Invalid credential / too many attempts
    STEP_UP_REQUIRED --> FAILED: Step-up failed
    AUTHENTICATED --> FAILED: Session issuance failed
    CREATED --> CANCELLED: User cancelled
    SESSION_ISSUED --> [*]
    FAILED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
~~~

A transaction should store the necessary attributes:

| Attribute | Purpose |
| --- | --- |
| Transaction ID | Random reference containing no personal information |
| Created/expiry time | Limits time to complete |
| Client/application | Binds the transaction to the correct application |
| Tenant/realm | Binds identity scope |
| Expected origin/redirect | Validates callbacks and request origin |
| Selected authentication method | Method permitted by the server |
| Subject reference | Identified account, if that step has occurred |
| State/nonce/challenge | Protocol binding and replay protection |
| Attempt counter | Limits number of tries |
| Risk context | Required signals and policy version |
| Status/version | Prevents concurrent processing or multiple consumptions of a transaction |

The transaction must be consumed or transitioned atomically. If two requests submit the same challenge simultaneously, only one request may complete the transaction. Retries due to flaky networks need clear rules; never allow an already-used challenge to be accepted again.

### 3.1. Transaction ID is not a login credential

A Transaction ID only references a workflow. By itself, it must not grant sign-in privileges. It needs sufficiently high entropy, a short TTL, binding to the browser/session context, and server-side state checks. Do not embed sensitive data or privileges inside the transaction ID.

### 3.2. One account, multiple tabs, and multiple devices

Users may open multiple tabs or start logging in on multiple devices. Do not use a global session variable like “current challenge” where a new request can overwrite an old one. Each transaction needs its own identifier, binding to the right browser context, and a limit on concurrent active transactions. When one transaction completes, another transaction must not automatically inherit that result.

## 4. Request design and input validation

The login endpoint should have a clear contract: method, content type, required fields, maximum sizes, encoding, error states, and rate limits.

Example API to start login:

~~~http
POST /auth/login-transactions HTTP/1.1
Host: auth.example.com
Content-Type: application/json
Accept: application/json
Origin: https://app.example.com
X-CSRF-Token: <csrf-token>

{
  "client_id": "web-portal",
  "tenant_hint": "org-a",
  "return_path": "/dashboard"
}
~~~

The response can return the transaction ID and list of allowed methods:

~~~json
{
  "transaction_id": "opaque-random-reference",
  "expires_in": 300,
  "methods": ["passkey", "password"]
}
~~~

This is an illustrative contract example; endpoint names and fields must be consistent in a real system. Do not include passwords, OTPs, or access tokens in the transaction-initialization request.

### Syntax and limit validation

- Only accept defined HTTP methods and content types.
- Limit body size, field count, identifier length, and assertion size.
- Reject malformed JSON, ambiguous duplicate keys, and invalid encoding.
- Validate data types, enums, charsets, and formats before processing credentials.
- Do not allow the client to submit arbitrary hashing algorithms, roles, assurance levels, or authentication states.
- Apply timeouts to database queries, external IdPs, and fraud/risk services.
- Do not reflect input directly into HTML or logs; escape displayed data to prevent injection.

### Identifier normalization

Email, username, phone number, and employee ID have different normalization rules. The server should enforce a canonicalization rule consistent with registration and recovery workflows:

- Email domains may be normalized according to domain rules; do not arbitrarily alter the local-part if the system lacks a corresponding policy.
- Usernames may be case-sensitive or case-insensitive; preserve the published contract.
- Phone numbers should be parsed by region/country and normalized into a consistent format.
- Unicode must be handled under a consistent policy to prevent two representations from being treated as the same or different accounts unintentionally.
- Do not trim or normalize passwords arbitrarily; passwords must be processed identically to registration and password change.
- Do not use raw identifier values as cache keys or metric labels if there is a risk of PII exposure; consider a keyed hash/pseudonymous reference.

## 5. CSRF, login CSRF, and request origin binding

CSRF is commonly discussed when an attacker causes a browser to send state-changing requests using a victim's cookies. Login can also suffer from CSRF: the attacker forces the victim to sign into an account controlled by the attacker. Afterward, the victim may unwittingly save personal data, addresses, or payment methods into the attacker's account.

For browser flows using cookies:

- Protect login initiation and submission requests with a CSRF token or appropriate transaction-binding mechanism.
- Verify Origin against an allowlist for sensitive endpoints; Referer can be an additional signal per policy.
- Use Secure, HttpOnly, and appropriate SameSite cookies.
- Bind the CSRF token to the browser session/transaction; do not accept client-generated tokens.
- Never use GET to submit passwords, OTPs, or perform state-changing operations.
- After successful authentication, rotate the session ID to prevent session fixation.

Origin/Referer checks do not replace CSRF tokens in every architecture. Some native clients do not send Origin like browsers do; they require a separate contract, client authentication, or appropriate proof-of-possession. Do not enable overly broad CORS with credentials just to fix login request errors.

### OIDC state, nonce, and PKCE

If a login request initiates an OIDC Authorization Code Flow:

- **state** binds the callback to the RP-created transaction and helps prevent login CSRF.
- **nonce** binds the ID token to the authentication request and prevents token replay per OIDC.
- **PKCE** binds the authorization code to the client that created the verifier.
- Redirect URIs must be registered and matched exactly against client registration.

These values serve different roles; they do not replace one another. Store state/nonce/verifier server-side or in an appropriate protected mechanism, use unpredictable values, short TTLs, and single-use consumption.

## 6. Safe post-login redirects

Login requests often carry information about where the user wants to return after signing in. If the server accepts arbitrary URLs, an attacker can turn a trusted login page into an open redirect to send victims to a phishing site.

Do not accept arbitrary return URLs such as:

~~~text
https://evil.example/collect
//evil.example/path
https://trusted.example@evil.example/
~~~

Rules:

1. Prefer storing an internal route/path validated by the server instead of a full client-supplied URL.
2. If a full redirect URI is needed, use an exact allowlist tied to the client/tenant.
3. Reject schemes, hosts, ports, or paths outside the policy; do not merely check whether the string starts with a trusted domain.
4. Handle percent-encoding, backslashes, userinfo, and scheme-relative URLs consistently.
5. Never build redirects from Host or X-Forwarded-Host headers that have not been validated by a trusted proxy.
6. Do not allow redirects to HTTP or domains outside the trust configuration.

With OIDC, the redirect URI must match client registration. For internal login, the target route should be mapped via a server-side identifier or allowlist. After login, redirect only once the transaction is verified and the session has been successfully created.

## 7. Password login requests

Password login submits an identifier and password over HTTPS via POST. The server looks up the account, retrieves the password verifier, and verifies it using an appropriate password hashing scheme. Do not send passwords in URLs, store plaintext, or write passwords to logs.

### 7.1. Server-side processing

1. Validate request size, encoding, and required fields.
2. Normalize the identifier per policy.
3. Apply rate limits/abuse controls before running resource-intensive hashing.
4. Look up the account in the right tenant/realm.
5. If the account exists, verify the password with the configured password hashing algorithm; if it does not exist, run a dummy check of comparable cost to reduce timing enumeration.
6. Check account state, credential state, and policy.
7. If the password is correct but MFA/step-up is required, transition the transaction to the awaiting-next-factor state.
8. Create the session only after all mandatory factors are completed.

### 7.2. Preventing account enumeration

Messages for a non-existent identifier and an incorrect password should be similar, for example: “Unable to sign in with the provided credentials.” Avoid returning “email does not exist” or “account locked” to public requests if doing so discloses account state.

Beyond response content, check for:

- Timing differences caused by an account-lookup branch finishing faster than a password-verification branch.
- Different response sizes or HTTP statuses.
- CAPTCHA/challenges appearing only for existing accounts.
- Forgot-password, resend-code, and account recovery endpoints becoming enumeration channels.
- Logs and analytics inadvertently exposing identifiers or account existence.

Identical response times cannot be guaranteed in distributed systems; the goal is to reduce obvious signals, enforce rate limits, and avoid leaking unnecessary account information.

### 7.3. Avoid locking accounts in ways that enable DoS

Hard-locking an account after a fixed number of failures lets an attacker lock out a victim's account. Use layered controls:

- Rate limit by account identifier, IP/network, device/session, and system-wide scope.
- Progressive delays or temporary throttling instead of automatic permanent lockout.
- Credential stuffing and password spraying detection across multiple accounts.
- Concurrency limits and distributed controls so multiple nodes cannot bypass thresholds.
- Alerts and step-up when risk signals appear; do not use IP as the sole signal.
- Provide a secure unlock/recovery process and prevent help desk workflows from becoming a bypass.

## 8. Passkey login requests

With passkey/WebAuthn, the client does not send a password. The RP generates a random challenge and sends options to the browser; the authenticator signs data tied to the challenge and RP. The server verifies the assertion before authenticating.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant RP as Relying Party
    participant A as Authenticator
    B->>RP: POST start passkey login
    RP->>RP: Generate challenge, store transaction and policy
    RP-->>B: PublicKeyCredentialRequestOptions
    B->>A: navigator.credentials.get()
    A-->>B: Signed assertion
    B->>RP: POST assertion + transaction reference
    RP->>RP: Verify challenge, origin, RP ID, and signature
    RP->>RP: Check credential/account state and policy
    RP-->>B: Create session if valid
~~~

### Mandatory checks

- Challenge generated with a CSPRNG, sufficient entropy, short TTL, and single-use.
- Transaction binds the challenge to the right RP, browser context, and login attempt.
- Verify client data type is a WebAuthn authentication assertion.
- Compare the challenge in client data against the server-stored challenge.
- Verify the exact origin against the RP's allowlist.
- Verify the RP ID hash matches the configured RP ID.
- Verify the signature using the public key registered for the credential ID.
- Verify userHandle/credential mapping per the account discovery policy.
- Check user presence and user verification flags per the assurance policy.
- Handle the sign counter according to authenticator characteristics; do not assume all synced passkeys have a monotonically increasing counter.
- Consume the challenge atomically to prevent replay.

Do not trust client-asserted credential ID, userHandle, origin, or user verification status unless verified from the assertion. With discoverable credentials, the server must still map the credential to the right account and verify account state.

### Usernameless and username-first

A passkey flow can start with a username or allow the authenticator to locate a discoverable credential. The two models differ in privacy and UX:

- Username-first may disclose account existence if the server returns different methods or errors.
- Usernameless reduces identifier entry but requires handling account discovery, userHandle, and correct credential selection.
- Do not display personal information or account metadata before the assertion is verified.
- For accounts with multiple passkeys, policy must handle revoked credentials, stale credentials, and notifications when a new credential is registered.

## 9. MFA and step-up requests

If the primary password or passkey is valid but policy requires an additional factor, the server transitions the transaction to step-up. The MFA request must be bound to the same subject and login transaction; codes from another transaction must not be accepted.

Controls:

- Challenge/MFA transactions have a short TTL, attempt limit, and single-use consumption.
- TOTP checks a narrow time window and prevents code reuse within the same timestep per policy.
- Push approvals clearly display sign-in context; defend against push fatigue with number matching or appropriate context.
- SMS/voice OTP must account for SIM swap, interception, and phishing risks; do not treat them as phishing-resistant.
- WebAuthn/security keys can provide stronger phishing resistance when configured properly.
- When step-up fails or expires, never issue a session with lower assurance than required.
- Modifying MFA or recovery factors requires reauthentication and separate auditing.

Never send OTP codes via logs, URLs, analytics, or unprotected notifications. Never allow a step-up request containing only an account ID without transaction binding; an attacker could attempt to attach their own factor to a victim's login.

## 10. Rate limiting and anti-automation

Login endpoints are common targets for brute force, password spraying, credential stuffing, account enumeration, and denial of service. Rate limiting must coordinate across multiple dimensions:

| Limit dimension | Purpose | Limitation if used alone |
| --- | --- | --- |
| Account/identifier | Limits password guesses against one account | Attackers can lock out or slow down the victim |
| IP/network/ASN | Reduces automation from a single source | NAT, carriers, VPNs, and proxies cause many users to share an IP |
| Device/session | Detects repeated behavior from one client | Fingerprints can be spoofed or changed |
| Tenant/client | Protects an organization or app from bursts | Must prevent one tenant from impacting others |
| Global/service | Protects infrastructure and the credential store | Too low a global threshold causes widespread impact |
| Credential pair / risk cluster | Detects password spraying or credential stuffing | Must protect data and avoid storing raw passwords |

Rate limits must be distributed and consistent enough that multiple instances cannot exceed thresholds. Combine token buckets, sliding windows, concurrency limits, and progressive delays. Thresholds should be based on real traffic and tunable per tenant/endpoint.

### CAPTCHA and bot challenges

CAPTCHA or bot challenges can raise automation cost, but they are not identity authentication. They can be solved automatically, hurt accessibility, or block legitimate users. Apply them only when risk policy requires, provide accessible alternatives, and never substitute CAPTCHA success for credential verification.

## 11. Error handling and response contracts

Responses should help the client proceed to the right step without leaking internal data or sensitive account states.

| Scenario | Suggested public response | Server behavior |
| --- | --- | --- |
| Malformed request | 400 Bad Request | Do not call credential verifier |
| Missing CSRF/state or invalid transaction | Generic request error | Do not process credentials; record internal reason code |
| Invalid credential | Generic login message | Increment attempt/risk counter |
| MFA/step-up required | Return transaction state needing next step | Do not issue a full session yet |
| Expired/used transaction | Prompt to restart | Reject replay |
| Rate limited | 429 Too Many Requests and Retry-After if appropriate | Throttle per policy |
| Account disabled/policy denied | Generic message or appropriate support guidance | Do not create session; avoid leaking unnecessary account state |
| Temporary backend/IdP error | Retry-later message | Do not fail-open; preserve consistent state |
| Success | Safe redirect or return session/token | Rotate session ID, record audit |

Do not return stack traces, SQL errors, password hashes, MFA state, internal public key metadata, or risk score details to the client. Use stable internal error codes for operations; public responses may be grouped to prevent enumeration.

## 12. Post-login session issuance

After a successful authentication decision, the server creates a new session. Never issue an authenticated session upon merely receiving an identifier, when a password is correct but MFA is pending, or when a passkey assertion is not fully verified.

For browser sessions:

- Rotate the session ID after login and after privilege/assurance elevation.
- Session cookies use Secure, HttpOnly, appropriate Path, and SameSite per the flow.
- Set idle and absolute timeouts.
- Bind the session to the required subject, tenant, authentication time, and assurance context.
- Destroy or restrict pre-authentication sessions once login completes.
- Enforce CSRF protection for requests that automatically carry cookies.
- Never place session IDs or bearer tokens in URLs.

For API/native clients:

- Issue tokens through the proper flow; do not arbitrarily mint tokens from a login endpoint response if the architecture uses OAuth/OIDC.
- Restrict audience, scope, and lifetime.
- Store tokens according to platform security capabilities.
- Maintain refresh/revocation policies and logout handling.

After sign-in, authentication context must be retained sufficiently to decide step-up for sensitive actions. A session authenticated with a single password does not necessarily satisfy requirements for administrative actions or funds transfers.

## 13. Java/Spring: modeling a login transaction

The following example illustrates separating the request DTO, transaction service, and authentication service. This is Java/Spring pseudocode to explain responsibilities; adapt it to your application's framework, session architecture, and credential provider.

~~~java
record StartLoginRequest(
    String clientId,
    String tenantHint,
    String returnPath
) {}

record StartLoginResponse(
    String transactionId,
    long expiresIn,
    List<String> methods
) {}

@RestController
class LoginController {
    private final LoginTransactionService transactions;
    private final LoginPolicy policy;

    @PostMapping("/auth/login-transactions")
    StartLoginResponse start(
            @Valid @RequestBody StartLoginRequest request,
            HttpServletRequest httpRequest) {

        policy.requireAllowedClient(request.clientId());
        policy.validateTenantHint(request.tenantHint());
        policy.validateReturnPath(request.returnPath());
        policy.validateBrowserRequest(httpRequest);

        LoginTransaction tx = transactions.create(
            request.clientId(),
            request.tenantHint(),
            request.returnPath(),
            policy.allowedMethods(request.clientId())
        );

        return new StartLoginResponse(
            tx.publicReference(),
            tx.remainingSeconds(),
            tx.allowedMethods()
        );
    }
}
~~~

When receiving credentials:

~~~java
AuthenticationResult submitPassword(
        String transactionId,
        String identifier,
        char[] password) {

    LoginTransaction tx = transactions.loadActive(transactionId);
    if (tx == null || tx.isExpired()) return AuthenticationResult.restart();

    if (!tx.allowsMethod("password")) {
        return AuthenticationResult.reject();
    }

    rateLimiter.check(tx, identifier, requestContext());
    Account account = accountLookup.findForAuthentication(
        tx.tenantId(), normalizeIdentifier(identifier)
    );

    PasswordVerification verification =
        passwordVerifier.verify(account, password);

    if (!verification.matches() || !accountPolicy.canSignIn(account)) {
        transactions.recordFailedAttemptAtomically(tx.id());
        return AuthenticationResult.genericFailure();
    }

    if (accountPolicy.requiresStepUp(account, tx.riskContext())) {
        transactions.advanceToStepUpAtomically(tx.id(), account.id());
        return AuthenticationResult.stepUpRequired();
    }

    transactions.consumeAndAuthenticateAtomically(tx.id(), account.id());
    return sessionIssuer.issueFreshSession(account, tx);
}
~~~

This illustration does not cover every production detail. You also need to:

- Handle non-existent accounts with a dummy password verifier of appropriate cost to reduce timing enumeration.
- Clear passwords from memory as soon as possible; do not write them to logs, exceptions, or telemetry.
- Ensure transaction consumption and session issuance are consistent; prevent two requests from simultaneously creating two unwanted sessions.
- Verify CSRF/Origin, content length, request rate, and client/tenant policy at an appropriate filter or gateway.
- Use a dedicated password hashing algorithm with benchmarked parameters; do not use plain SHA-256 for passwords.
- Handle dependency failures, retries, and timeouts without failing open.
- Use a secret manager and protected session store; do not hardcode secrets.
- Post-authentication authorization remains a separate step.

## 14. Logging, auditing, and monitoring

Login requests require observability to detect attacks and diagnose errors, yet logs are also a common place for credential leaks.

### Appropriate audit fields

| Field | Purpose |
| --- | --- |
| Request/correlation ID | Links steps of the same transaction |
| Transaction reference | References the login flow without containing credentials |
| Client/tenant reference | Identifies the application and scope |
| Authentication method | Password, passkey, MFA, or federation |
| Outcome/reason code | Success, invalid credential, expired, throttled, step-up |
| Timestamp/latency | Analyzes timing and clock issues |
| Risk/policy version | Explains which policy was applied |
| Network/device signal reference | Investigation at the required level with limited retention |
| Session reference | Links login to the issued session without logging session secrets |

Never log passwords, OTPs, recovery codes, raw passkey assertions, access/refresh tokens, session cookies, or full Authorization headers. Identifiers can be PII; mask or pseudonymize them per policy. Access to logs must be controlled, integrity-protected, and subject to retention limits.

### Metrics to monitor

- Login success/failure by client, tenant, method, and time.
- Invalid credential, unknown identifier patterns, and account enumeration signals.
- Password spraying/credential stuffing, rate-limit hits, and bot challenge rates.
- Passkey challenge expiry, origin mismatch, RP ID mismatch, and signature failures.
- MFA failures, push denials, OTP reuse, and step-up completion.
- Abandoned, expired, duplicate-consume, and concurrent transaction requests.
- Session issuance, session rotation failures, and token/session revocations.
- Latency/error rates of the credential store, IdP, risk engine, and session store.

Do not create metric labels containing raw identifier values or unbounded transaction IDs; that can expose PII and cause cardinality explosion.

## 15. Login request testing matrix

| Scenario | Expected result |
| --- | --- |
| Valid request starts transaction | Random transaction created with clear TTL and server-policy methods |
| Client sends unregistered client ID | Rejected, no transaction created |
| Tenant hint does not belong to client | Rejected or prompts tenant selection per policy |
| Return path is a URL outside allowlist | Rejected or replaced with safe default route |
| Missing CSRF token or invalid Origin in browser flow | Rejected before credential processing |
| Login transaction expired | Prompts to restart |
| Consumed challenge resubmitted | Replay rejected |
| Two concurrent requests for the same transaction | Only one request may transition state |
| Wrong password or non-existent identifier | Similar public response, no account existence leaked |
| Correct password but account requires MFA | Step-up; authenticated session not yet created |
| Password request body too large or invalid encoding | Rejected before credential verification |
| Password appears in logs/traces | Redaction test detects and blocks logging |
| Passkey assertion has wrong/expired challenge | Rejected |
| Passkey assertion has wrong origin or RP ID | Rejected |
| Passkey signature invalid or credential revoked | Rejected |
| MFA code already used or from another transaction | Replay/cross-transaction rejected |
| Password spraying from multiple IPs | Detected by account/cluster and throttled appropriately |
| One IP shared by many legitimate users | Does not lock out all users based solely on IP |
| Backend credential store timeout | Does not fail-open; controlled error response |
| Login succeeded | Session ID rotated and session issued per policy |
| Login failed | No authenticated session created |
| Session cookie missing Secure/HttpOnly per policy | Security test fails |
| Client sends forged role or mfaPassed | Does not affect server decision |

### Practical scenario

An employee portal uses a POST login endpoint with email and password. The API returns “email does not exist” if the account is not found and “wrong password” if the account exists. There is no per-account rate limit; only IP-based limiting. Once the password is correct, the server creates a session immediately, and then the frontend asks for an OTP. The return URL parameter is taken directly from the query string and redirected to after login.

**Task:** identify the risks and redesign the flow.

**Solution approach:**

1. Consolidate non-existent identifier and wrong-password errors into a generic public response; balance timing with a dummy verifier when the account does not exist.
2. Add multi-dimensional rate limiting: account/identifier, IP/network, device/session, tenant, and global; use progressive delays instead of permanent account lockout solely from failed attempts.
3. Create a login transaction with an unpredictable ID, short TTL, CSRF binding, and one-time state.
4. After a correct password, transition the transaction to step-up; create an authenticated session only once a valid OTP/MFA bound to the same subject/transaction is verified.
5. Replace arbitrary return URLs with internal routes or an exact redirect URI allowlist; verify before redirecting.
6. Protect passwords with HTTPS, avoid logging credentials, cap body size, and use proper password hashing.
7. Rotate the session ID after login, set Secure/HttpOnly/SameSite cookies, and maintain CSRF protection for cookie-based requests.
8. Audit reason codes and monitor password spraying, enumeration, MFA abuse, and session issuance.

## 16. Self-check questions

1. **Does a login request prove the sender is the account owner?** No. It only initiates/continues a transaction; the server must verify a credential or assertion.
2. **Why is a login transaction needed?** To bind challenge, state, subject, client, and expiry; preventing replay, cross-tab mixing, or using another request's outcome.
3. **What is login CSRF?** An attacker forces a victim to log into the attacker's account, causing the victim to unwittingly act or save data in that account.
4. **Do state, nonce, and PKCE replace one another?** No. They protect different bindings in the OIDC authorization flow.
5. **Why should responses for wrong password and non-existent account be similar?** To reduce account enumeration via content, status, size, or timing.
6. **Should an account be permanently locked after several failed attempts?** It should not be used as the sole control because attackers can cause DoS; combine rate limits, delays, risk, and recovery.
7. **When should an authenticated session be created?** Only after all required credentials, MFA/step-up, and policies have completed.
8. **What must passkey login verify?** Challenge, origin, RP ID hash, signature, credential mapping, user presence/verification, and one-time transaction.

**Key takeaway:** A login request is the starting point of an authentication transaction. Create a transaction with a TTL and one-time state, verify request origin and redirects, validate credentials according to the method, defend against enumeration/brute force/replay, bind MFA to the same subject, and issue a session only after policies complete. All trust decisions must be made on the server; client-asserted data cannot replace authentication proof.

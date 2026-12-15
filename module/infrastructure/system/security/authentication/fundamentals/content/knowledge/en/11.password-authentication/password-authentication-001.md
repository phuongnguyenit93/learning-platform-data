# Password authentication flow

## 1. What is password authentication?

**Password authentication** is the process of verifying whether the user logging in knows the correct secret associated with an account. The user provides an identifier (such as a username or email) along with a password; the system looks up the corresponding credential record and checks the password against a securely stored verifier. Only when the check succeeds and all other policies are satisfied does the system establish an authenticated state or require the next step, such as MFA.

A password is a **something you know** factor. It does not prove a legal name, ownership of a mailbox, or authorization to access every resource. It only supports concluding that the interacting party provided the correct secret bound to the account, within the scope of the system's controls.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, the password authentication flow is the foundation for understanding credentials, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. A good flow must protect the secret in transit and at rest, limit password guessing and credential stuffing, avoid disclosing account existence, prevent MFA bypass, and issue a session only after all mandatory conditions are completed.

This lesson focuses on the full lifecycle: registration/setting a password, login, credential verification, MFA challenge handling, session issuance, password change, recovery, and revocation.

## 2. Components of a flow

A password authentication architecture typically has the following components:

| Component | Responsibility | What to protect |
| --- | --- | --- |
| **Client** (browser/mobile/CLI) | Collect identifier and password, send requests over a secure channel, display results | Do not store or log passwords; do not decide login success on the client |
| **Authentication endpoint** | Receive requests, validate structure, coordinate login state | Rate limiting, abuse prevention, no account enumeration disclosure |
| **Account/identity store** | Map the login identifier to an account | Avoid confusing principals, tenants, and duplicate accounts |
| **Credential verifier store** | Store password hashes and algorithm metadata | Slow hashing, unique salt, least-privilege access, secure backups |
| **Password verification service** | Check candidate password against the verifier | No plaintext storage, no plain fast hashes, safe error handling |
| **Risk/abuse controls** | Evaluate attempt rate, source, and credential stuffing signals | Avoid indefinite account lockouts that easily cause DoS |
| **MFA verifier** | Verify an additional factor if required by policy | Flow-bound challenges, TTL, replay protection, and attempt limits |
| **Session/token service** | Issue and manage post-authentication sessions | Session rotation, TTL, revocation, secure cookies/tokens |
| **Audit/monitoring** | Record security events and operational metrics | Do not log passwords, OTPs, session IDs, or raw tokens |

The client is not the source of truth for authentication state. A value such as **loginSuccess=true** in local storage, a redirect to the home page, or a message from JavaScript does not prove that the server has authenticated successfully.

## 3. Overall flow: from entering a password to a session

A flow can be modeled through the following steps:

1. The user submits an identifier and password over HTTPS.
2. The server validates the request, applies rate limiting, and determines the tenant/realm scope.
3. The server looks up the account and retrieves the corresponding password verifier; if not found, it takes the safe response branch.
4. The password verification service checks the candidate password using the stored algorithm and parameters.
5. If incorrect, the server records the event, applies rate limiting, and returns a response that does not reveal excessive detail.
6. If correct, the server checks the remaining conditions: whether the account is disabled, whether MFA is required, and whether any step-up or risk policy must be executed.
7. If a challenge remains, the server issues a scoped flow state and does not yet issue a full session.
8. Once all authentication conditions are completed, the server creates an authentication context and issues the appropriate session/token.
9. Each subsequent request continues to check the session/token, freshness, revocation status, and authorization on the resource.

~~~mermaid
flowchart TD
    A[User submits username and password] --> B[HTTPS and request validation]
    B --> C[Rate limit / abuse checks]
    C --> D[Account and verifier lookup]
    D --> E[Password hash verification]
    E --> F{Password valid?}
    F -- No --> G[Safe audit and neutral response]
    F -- Yes --> H[Check account status and policy]
    H --> I{MFA or step-up required?}
    I -- Yes --> J[Flow-bound challenge, TTL, and attempt limit]
    J --> K{Additional factor valid?}
    K -- No --> G
    K -- Yes --> L[Create authentication context]
    I -- No --> L
    L --> M[Rotate and issue session/token]
    M --> N[Subsequent requests: verify session and authorization]
~~~

A critical checkpoint is that **a correct password does not necessarily mean login is complete**. If the account requires MFA, password verification is only one part of the flow. The server must maintain a "pending challenge" state and grant the corresponding privileges only after the challenge is verified.

## 4. Password registration and storage

### 4.1. Never store passwords in plaintext

The server should not store passwords in plaintext or in a decryptable encrypted form for use during login. Instead, the system stores a **password hash** generated by a purpose-built password algorithm with a unique salt and appropriate computational cost.

When the user logs in, the server receives the candidate password and runs the same algorithm and parameters to verify it against the stored verifier. A password hash is not the password itself; it is the result of an intentional transformation designed to make mass guessing expensive if the database is leaked.

Do not use general-purpose fast hash functions such as MD5, SHA-1, or SHA-256 alone to store passwords. They are designed to compute quickly and suit many other purposes, but they allow an attacker to test massive numbers of passwords once the hashes are obtained.

### 4.2. Algorithms and parameters

Common choices include:

- **Argon2id:** generally the preferred choice for new systems when supported by libraries and environments; has configurable memory and CPU costs.
- **scrypt:** a memory-hard key derivation function suitable in certain environments.
- **bcrypt:** a long-standing algorithm that can still be used when properly configured and its input length limit is clearly understood.
- **PBKDF2:** can be appropriate in environments requiring compatibility or specific standards; must choose an appropriate hash and iteration count.

Parameters must be **benchmarked on real infrastructure**: expensive enough to slow offline guessing without exhausting resources under concurrent logins. Do not copy a configuration number from an example without measuring load, limiting concurrency, and testing DoS resilience.

A verifier typically contains the algorithm, version, and parameters alongside the salt and hash. This allows the system to recognize legacy hashes and upgrade them when the user logs in successfully.

### 4.3. Salt and pepper

- **Salt:** a random value unique to each password/record, stored alongside the verifier. Salt ensures two users with the same password do not produce the same hash and prevents reusing precomputed rainbow tables.
- **Pepper:** an additional secret kept privately by the system, which may reside in a KMS/HSM or secret store. If used, pepper must not be stored alongside the password database; it requires a rotation, versioning, and recovery plan.

Salt is **not a secret** and does not replace a dedicated hashing algorithm. Pepper is an additional layer of defense, not a reason to choose a fast hash or skip other controls. Rotating pepper may require a rehash/reset strategy depending on the design.

### 4.4. Example verifier structure

The example below is conceptual data, not a usable hash string:

~~~json
{
  "algorithm": "argon2id",
  "version": 19,
  "memoryCost": "calibrated-for-deployment",
  "timeCost": "calibrated-for-deployment",
  "parallelism": "calibrated-for-deployment",
  "salt": "unique-random-salt",
  "hash": "derived-password-verifier"
}
~~~

In practice, use a trusted password hashing library to generate and verify the verifier format. Do not write your own algorithm, do not manually concatenate salt/hash strings, and do not use comparisons that may leak timing information when the library already provides a safe verify function.

### 4.5. Upgrading the verifier on login

When a user enters the correct password against an old verifier, the server can check whether the algorithm/parameters are below the current policy. If needed, it generates a new verifier from the newly verified password and updates the record safely.

This process must handle concurrency: two simultaneous login requests, the user changing their password mid-rehash, database update failures, and rollbacks. Never overwrite a newer password hash with an older verifier simply because a rehash request arrived late.

## 5. Password policy when creating or changing a password

A good policy encourages passwords that are long, hard to guess, and easy to manage with a password manager. Standards and product context should be considered rather than imposing ineffective formalistic rules.

Generally useful principles:

1. Allow long passwords and set a maximum length large enough to support passphrases/password managers; input limits must be consistent across all clients and servers.
2. Check new passwords against lists of common, easily guessed, or breached passwords in a way that does not expose the password to external services.
3. Do not force periodic password changes without cause if there are no signs of compromise or specific requirements; frequent changes often lead to predictable patterns.
4. Do not mechanically mandate uppercase/lowercase/digit/symbol rules if doing so drives users to choose weak or hard-to-remember passwords.
5. Allow pasting and using password managers; avoid blocking autofill or creating friction for assistive tools.
6. Do not silently truncate passwords. If an algorithm or protocol imposes a limit, check it and communicate clearly.
7. Apply the same string normalization rules during registration, change, and verification; do not arbitrarily trim or transform passwords in ways that prevent users from logging in.

Passwords must not be included in analytics, crash reports, URLs, logs, or error messages. Do not record keystrokes typed by users to analyze login behavior.

## 6. Identifier handling and account lookup

Users may log in with a username, email, or another identifier. The server must resolve identifiers according to consistent rules, avoid conflating accounts, and avoid creating enumeration vulnerabilities.

Some design decisions:

- Clearly define which identifiers are unique globally, per tenant, or per realm.
- Normalize emails/usernames according to documented rules and apply them uniformly; avoid arbitrarily stripping dots or plus signs in emails according to one specific provider's rules.
- Do not treat matching emails across two IdPs as proof that two identities are the same.
- Use a stable internal account key after lookup; never take a client-submitted userId as the principal.
- In multi-tenant systems, verify that the account belongs to the right tenant before applying credentials and permissions.

It is not always acceptable to return detailed errors like "email does not exist" or "wrong password". For public login flows, neutral responses help reduce an attacker's ability to probe account lists.

## 7. Server-side password verification

A password verifier must execute controlled steps:

1. Validate that the request has the proper structure, size limits, and supported encoding.
2. Apply rate limiting before and during lookup/verification to protect resources.
3. Look up the account and verifier using the normalized identifier.
4. Run the verify function of the password hashing library; do not compute hashes with ad-hoc code.
5. Check account status, tenant, lock/throttle state, and additional policies.
6. Record the outcome safely without logging secrets.
7. If the password is valid, continue checking MFA, risk policy, and freshness; issue a session only when the flow is complete.

### 7.1. Server-side pseudocode

~~~text
function passwordLogin(request):
    validateRequestShapeAndSize(request)

    normalizedIdentifier = normalizeIdentifierByPolicy(request.identifier)
    applyAbuseControls(normalizedIdentifier, request.networkContext)

    account = accountStore.find(normalizedIdentifier)

    if account does not exist:
        performComparableVerificationWork()
        recordSafeFailureEvent()
        return genericLoginFailure()

    verifier = credentialStore.getPasswordVerifier(account.id)
    passwordMatches = passwordHashLibrary.verify(
        verifier,
        request.password
    )

    if not passwordMatches:
        recordSafeFailureEvent(account.id)
        updateRateLimitState(account.id, request.networkContext)
        return genericLoginFailure()

    if account.disabled or account.suspended:
        recordSafeFailureEvent(account.id)
        return genericLoginFailure()

    authState = createServerControlledLoginState(account.id)

    if policy.requiresMFA(account, authState):
        return issueBoundMFAChallenge(authState)

    return issueSessionAfterPolicyChecks(authState)
~~~

This is pseudocode illustrating the order of controls, not production code. Real implementations must handle database errors, timeouts, race conditions, multi-tenancy, password hash migration, credential revocation, MFA, and account policies.

### 7.2. Timing and account enumeration

If the server returns immediately when an account does not exist, yet performs an expensive hash when the account exists, an adversary can measure response times to infer account existence. Some systems perform comparable verification work against a dummy verifier when the account does not exist, combined with uniform error responses and traffic controls.

No single technique completely eliminates side channels; the actual endpoint, caches, database, rate limits, and response contents must be evaluated. The goal is to reduce the ability to distinguish accounts through messages, status codes, response sizes, or systematic timing differences.

## 8. Rate limiting and login abuse prevention

Password authentication is commonly targeted by:

- **Brute force:** trying many passwords against a single account.
- **Password spraying:** trying a few common passwords across many accounts.
- **Credential stuffing:** using username/password pairs leaked from other services.
- **Enumeration:** probing whether accounts exist via messages, response codes, or timing.
- **Denial of service:** intentionally triggering account lockouts or exhausting hashing resources.

Rate limiting should combine multiple signals such as account, IP/network, device, tenant, endpoint, and traffic patterns. Limiting solely by IP can be ineffective against botnets; locking solely by account can allow an adversary to lock out a victim's account.

Controls need balance:

- Limit the rate and concurrency of hash verification operations.
- Increase delay or require additional checks when signs of abuse appear.
- Use time-bounded throttling with automatic recovery rather than permanent lockouts prone to DoS.
- Monitor many accounts targeted from one source and many sources targeting one account.
- Consider CAPTCHA or anti-bot measures based on risk; CAPTCHA does not replace password verification or MFA.
- Provide a support process when legitimate users are rate-limited, without creating a weaker shortcut for attackers.
- Do not expose exact thresholds and internal signals in public responses.

Rate limiting must be enforced where authority resides and where it is hard to bypass. Checks in JavaScript only have UX value; bots can call the endpoint directly.

## 9. Correct password does not complete the flow: MFA and step-up

If policy requires MFA, the server must create a dedicated **login state/challenge** after the password verifier succeeds. This state should be bound to the principal, flow, expiration, next step, and attempt count. It is not a full session.

| State | Meaning | Privileges to grant |
| --- | --- | --- |
| **anonymous** | No authentication proof yet | Public endpoints only |
| **password_verified** | Password correct, awaiting next factor | Operations within the MFA flow only; no full account access |
| **mfa_pending** | Challenge issued | Only submit/complete a valid active challenge |
| **authenticated** | All applicable authentication requirements completed | Issue session/token per policy; authorization still required |
| **throttled** | Attempt limit or abuse signal reached | Wait or go through a safe support process |
| **rejected/expired** | Invalid proof or expired flow | Cannot continue using the old state |

~~~mermaid
stateDiagram-v2
    [*] --> anonymous
    anonymous --> password_verified: Password correct
    anonymous --> rejected: Password wrong
    password_verified --> mfa_pending: Policy requires MFA
    password_verified --> authenticated: No additional step needed
    mfa_pending --> authenticated: MFA valid
    mfa_pending --> rejected: Wrong / expired / replay
    rejected --> [*]
    authenticated --> [*]
~~~

A challenge must not be reused across different principals, flows, or operations. The server must prevent replay and limit attempts for TOTP/push/recovery. If MFA fails, another endpoint must not accept the same `password_verified` state and issue a full token.

### 9.1. MFA does not eliminate all password risks

MFA increases difficulty for an adversary, but it does not make passwords harmless. Credential stuffing can still generate heavy traffic; phishing can relay OTPs; malware can steal post-login sessions. Prefer phishing-resistant methods such as WebAuthn/passkeys where appropriate, protect sessions, and control recovery paths.

## 10. Issuing a session after successful authentication

Once all conditions are complete, the server creates an **authentication context** and issues the state-keeping mechanism.

For web applications, a session cookie can be returned as follows:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<opaque-random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json

{
  "status": "authenticated",
  "next": "/account"
}
~~~

The cookie contains only an unpredictable session reference; the server stores the principal, authentication timestamp, completed methods, and session status in a controlled location. Never place password hashes, OTPs, MFA seeds, or secrets in cookies.

Important attributes:

- **Secure:** transmit the cookie only over HTTPS.
- **HttpOnly:** restrict direct JavaScript access to the cookie; does not prevent XSS from sending requests on behalf of the user.
- **SameSite:** reduces certain CSRF risks; proper CSRF design is still required.
- **__Host-:** when supported by the browser, binds the cookie to the host and `Path=/`, without setting `Domain`.
- **Rotation:** change the session ID after login, authentication level elevation, or sensitive events per policy.
- **Expiry/revocation:** enforce idle timeout, absolute lifetime, and revocation on logout, password change, or detected compromise.

If an access token is used instead of a session cookie, the API must verify the token's issuer, audience, expiration, scope, and permissions. An OIDC ID token is meant for the client to confirm the login event; do not use it in place of an access token for a resource server.

### 10.1. Authentication is not authorization

A valid password and completed MFA only establish the principal and authentication context. Every API must still check whether the principal is authorized for the specific resource and action.

For example, a validly logged-in user can view their own invoices, but must not be able to change `accountId` in the request to view someone else's invoices. Do not use a client-asserted `userId`, `role`, or `tenantId` as the authorization decision source.

## 11. Password change and reauthentication

Changing a password is a sensitive operation because it alters the primary credential. The flow typically needs to:

1. Identify the principal from a verified session.
2. Require reauthentication or step-up when risk or policy demands it.
3. If the current password is entered, verify it against the stored verifier.
4. Check the new password against policy, blocklist, and length limits.
5. Generate a new salt and a new password verifier using the current algorithm.
6. Update the credential inside a transaction or appropriate atomic operation.
7. Handle other sessions/tokens per policy: revoke all, revoke other sessions, or require re-login.
8. Send a security notification through an appropriate channel and record a safe audit event.

Do not allow the client to send a `userId` of the account to change without binding it to the authenticated principal. For privileged accounts or signs of compromise, MFA/passkeys and an additional support process may be required.

## 12. Password recovery and credential reset

**Password reset** is a recovery flow, not regular login. A successful reset link proves the user can access the delivery channel within a bounded time; it does not by itself prove they just completed all enrolled MFA factors.

A secure flow typically includes:

1. The user requests a reset with a username/email.
2. The server returns a neutral response, applies rate limiting, and does not disclose account existence.
3. If the account is eligible, the server issues a sufficiently strong random reset token with a short TTL, single use, and bound to the right account/purpose.
4. The token is stored in a way that does not expose the directly usable value if the database is read, such as storing a hash of the token.
5. The user opens the link and submits the token over HTTPS; the server verifies the token, expiry, consumed state, and binding.
6. The server allows setting a new password per policy; it does not automatically treat the reset token as a full session.
7. Upon success, the server consumes the token, replaces the verifier, revokes remaining reset tokens, and handles active sessions/tokens per policy.
8. Notify via an appropriate channel; if anomalies are detected, trigger an enhanced recovery process.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant S as Password/Recovery Server
    participant D as Account Store
    U->>C: Request password reset
    C->>S: Identifier
    S->>D: Look up and apply policy
    S-->>C: Neutral response
    S-->>U: Send reset link if eligible
    U->>C: Open reset link
    C->>S: Reset token + new password
    S->>D: Check token, TTL, single-use, and update verifier
    D-->>S: Update result
    S-->>C: Reset complete or safe error
~~~

Reset tokens must not appear in logs, analytics, or the `Referer` header sent to third-party websites. The reset page should restrict external resources, set appropriate caching policies, and consider scrubbing the token from the URL after securely receiving it.

### 12.1. Do not turn recovery into an MFA bypass

If normal login requires a passkey or MFA, but reset only requires a weak secret question, attackers can bypass the strong mechanism via recovery. Evaluate the risk of email/SMS, recovery codes, manual support, and factor changes; the process must be commensurate with the account's value and the impact of compromise.

Recovery codes must be sufficiently random, protected at rest, attempt-limited, and single-use. Support staff must never reset credentials based solely on easily discoverable information or guessable answers.

## 13. Threat model: how are passwords attacked?

| Threat | How it happens | Core controls |
| --- | --- | --- |
| **Brute force** | Trying many passwords against one account | Multi-dimensional rate limiting, strong verifier hashing, MFA, anomaly detection |
| **Password spraying** | Trying a few common passwords across many accounts | Tracking by IP/network, tenant, and account distribution; weak password blocklist |
| **Credential stuffing** | Reusing credentials leaked from other services | MFA/passkey, breached-password checks, login pattern detection, rate limiting |
| **Phishing** | Fake pages capturing passwords and possibly relaying OTPs | Passkey/WebAuthn, domain warnings, phishing-resistant MFA, and user training |
| **Database breach** | Adversary obtains password verifiers | Properly configured Argon2id/scrypt/PBKDF2, unique salt, pepper if needed, access control, and incident response |
| **Account enumeration** | Probing accounts via responses, timing, or reset behavior | Neutral messages, timing controls, rate limiting, and monitoring |
| **Password reuse** | One password used across multiple services | Password manager, unique passwords, MFA/passkey |
| **Session hijacking** | Stealing cookies/tokens after login | TLS, cookie protection, XSS/CSRF controls, TTL, rotation, revocation |
| **MFA bypass** | Calling APIs directly after passing only the password step | Server-side state machine, challenge binding, checks on every endpoint |
| **Recovery abuse** | Exploiting reset links or support staff | Single-use tokens, TTL, rate limiting, verification, and audit |
| **DoS via account lockout** | Sending many wrong attempts to lock a victim's account | Time-bounded throttling, multi-dimensional controls, avoid permanent lockouts |
| **Log/telemetry leakage** | Passwords or reset tokens recorded in observability systems | Redaction, log field allowlists, secret scanning, and operational checks |

A system must assume that the database, client, email channel, or session can be compromised at different times. Layered design reduces the likelihood that a single failure leads to account takeover.

## 14. Logging, monitoring, and response

Auditing reveals which steps a flow passed through without storing authentication secrets.

Useful events can include:

- **password.login.succeeded** or **password.login.failed**.
- **password.verifier.upgraded**.
- **password.changed** and **password.reset.completed**.
- **mfa.challenge.issued**, **mfa.challenge.failed**, **mfa.challenge.completed**.
- **session.created**, **session.rotated**, **session.revoked**.
- **login.rate_limited** or **credential_stuffing.suspected**.

Events should include a correlation ID, internal principal ID when known, timestamp, tenant, method type, policy version, and controlled reason codes. Do not log passwords, full password hashes, OTPs, TOTP seeds, reset tokens, cookies, authorization headers, or raw access tokens.

When credential exposure is suspected:

1. Determine the scope of potentially affected accounts and sessions.
2. Revoke sessions/tokens and reset credentials according to policy.
3. Require MFA/passkey or re-verification steps when necessary.
4. Review enrollment, linking, and recovery events around the time of compromise.
5. Notify users via a secure channel and advise protecting other accounts that share the password.
6. Document the root cause, review logs, and adjust controls.

Do not send old passwords or reset tokens via support email; staff do not need to know plaintext passwords to assist users.

## 15. API design example

An API can separate the password verification result from the final session. Conceptual contract:

~~~ts
type PasswordLoginResult =
  | {
      kind: "mfa_required";
      flowId: string;
      nextStep: "totp" | "passkey";
      expiresAt: string;
    }
  | {
      kind: "authenticated";
      next: string;
    }
  | {
      kind: "rejected";
      code: "INVALID_CREDENTIALS" | "RATE_LIMITED";
    };
~~~

Fields in the response are only for the client to drive UI navigation. The server holds the flow state and authentication context; the client must never send back **kind: authenticated** to mint a session on its own.

A well-designed API must:

- Use HTTPS only; limit request sizes and reject malformed inputs.
- Never accept roles, assurance levels, principals, or MFA status as authoritative data from the client.
- Never return verifiers, salts, hashes, or unnecessary internal metadata.
- Use neutral responses for login/reset where enumeration prevention is required.
- Enforce rate limiting and anti-abuse controls at the server/gateway.
- Verify sessions, CSRF, and authorization on subsequent endpoints.
- Provide idempotency or double-submit controls for critical business operations.

## 16. Checklist for reviewing a password authentication flow

| Question | Sign of good design |
| --- | --- |
| How is the password transmitted? | HTTPS, never in URLs, never logged, never sent to analytics |
| How is the password stored? | Dedicated hash, unique salt, benchmarked parameters, no plaintext |
| Is version/rehash managed? | Safely upgrades verifier on successful login |
| Is the password creation policy helpful? | Allows passphrases/password managers, checks common/leaked passwords, avoids useless formalistic rules |
| Does it defend against brute force and credential stuffing? | Multi-signal rate limiting, concurrency control, monitoring, and response |
| Does it avoid enumeration? | Neutral messages and reduced side channels |
| Where is MFA checked? | Verifier/server, flow-bound challenge, TTL, replay protection, and attempt limits |
| What happens when the password is right but MFA isn't done? | Restricted state only; no full session issued yet |
| How is the session issued? | Unpredictable ID, rotation, secure cookie, TTL, and revocation |
| Where is authorization enforced? | At the server/API on principal, resource, and action |
| Is password change safe? | Policy-based reauthentication, atomic verifier update, handling other sessions |
| Is recovery weaker than login? | No shortcuts; random single-use reset token, TTL, and audit |
| Are secrets protected in logs? | Redaction, never logging passwords/OTPs/tokens/hashes |
| Are bypass paths tested? | Direct API calls, challenge replay, principal tampering, rate limits, and stale sessions |

### Self-check scenarios

**Scenario 1:** The server stores `SHA-256(password + salt)` for each account. Is that secure enough?

**Answer:** No. A unique salt is necessary, but SHA-256 is too fast for password storage. Use a dedicated password hashing function such as Argon2id, scrypt, bcrypt, or PBKDF2 with appropriate parameters.

**Scenario 2:** The password is correct, but MFA is not yet complete. The client calls a data endpoint by adding **mfaPassed=true**. What should the server do?

**Answer:** Ignore client-asserted flags; check the server-controlled flow state and authentication context. If MFA is still missing, reject the request or require completing the challenge.

**Scenario 3:** A user resets their password via email. Should all old sessions be kept?

**Answer:** It depends on policy and risk, but revoking/rotating existing sessions and tokens, sending a security notification, and checking for signs of compromise should be evaluated. A successful reset does not prove old sessions are still safe.

**Scenario 4:** The system returns "email does not exist" when account lookup fails and "wrong password" when the account exists but the password is incorrect. What is the risk?

**Answer:** Account enumeration. For public endpoints, use neutral responses and timing/rate controls to reduce the ability to probe accounts.

**Scenario 5:** A user logs in with password + TOTP. Is this inherently phishing-resistant?

**Answer:** No. OTPs can be relayed by a phishing proxy. Phishing resistance can be strengthened using WebAuthn/passkeys with proper origin/RP ID verification.

## 17. Key takeaways

**Password authentication** is the process by which a server verifies a candidate password against a securely stored verifier, enforces anti-abuse controls, and issues a session only after all authentication requirements are satisfied. Passwords must be protected in transit, hashed with a dedicated algorithm and unique salt, checked against useful policies, and never written to logs.

To keep the flow secure, control it end-to-end: **credential registration → verifier storage → password receipt and verification → rate limiting and error handling → MFA/step-up → session/token issuance → authorization → credential change and recovery**. Every step must have server-side state, time limits, and clear permissions; never let UI, headers, or client-asserted data decide whether a user is authenticated or what they are permitted to do.

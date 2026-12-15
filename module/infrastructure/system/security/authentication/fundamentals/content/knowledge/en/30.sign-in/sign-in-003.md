# Credential check — Verifying credentials in the sign-in workflow

> **Chapter:** Sign-in  
> **Topic:** Credential check  
> **Scope:** Lesson in the SECURITY_AUTHENTICATION_FUNDAMENTALS module exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. This lesson focuses on the credential verification step in the sign-in flow: locating the right account, verifying proof by credential type, checking state and policy, preventing credential probing, and advancing only after the result is verified.

## 1. What is a credential check?

A **credential check** is the step where a verifier determines whether the login proof submitted by a client is valid for a specific account and authentication protocol. The proof can be a password, passkey assertion, OTP, certificate-based proof, or another supported credential.

For example, Mai enters her email and password into a learning portal. The server uses the email normalized per identity rules to look up the account, fetches the stored password hash, and invokes a password-hashing library to check the entered password. If the password is valid, the server must still verify whether the account is active, whether the credential is revoked, and whether policy requires MFA/step-up. Only when all mandatory sign-in conditions are met does the system create an authenticated session.

A credential check is not merely a string comparison. It is a step in a trust chain: receiving the request, identifying the account, verifying proof, enforcing policy, recording the outcome, and transitioning to the appropriate authentication state.

### Learning objectives

After this lesson, learners can:

1. Distinguish identifier, credential, proof, and authenticated principal.
2. Describe verification pipelines for passwords, passkeys, OTPs, and client certificates.
3. Explain why passwords must be hashed with a password-hashing function and never stored in plaintext.
4. Design account/credential state checks, MFA gating, and pre-authentication states.
5. Prevent user enumeration, brute force, password spraying, and credential stuffing.
6. Understand timing behavior, rate limiting, retries, auditing, and error messages.
7. Distinguish successful authentication from authorization and session creation.
8. Write tests for valid, invalid, revoked, expired credentials and abuse scenarios.

## 2. Identifier, credential, and proof

These three concepts must be kept distinct:

- **Identifier:** information that helps the system locate an account or credential record, e.g., username, email, account handle, or credential ID.
- **Credential:** the registered artifact/secret or key used to prove control, e.g., password verifier, passkey public key, OTP seed, certificate, or hardware key.
- **Proof:** evidence generated during the current login attempt, e.g., submitted password, WebAuthn assertion, OTP code, or signature in a TLS handshake.

An identifier is not an authentication secret. Knowing Mai's email or username does not prove the sender of the request is Mai. Conversely, a passkey credential ID can be used to look up a public key, yet the verifier still must check the challenge signature and protocol attributes.

| Component | Role | Example |
| --- | --- | --- |
| Identifier | Locates account/credential | `mai@example.edu` |
| Credential record | Verifier data used for verification | Argon2id hash, WebAuthn public key, OTP secret reference |
| Proof | Evidence in the current request | Password input, authenticator assertion, OTP |
| Authentication result | Verifier outcome under policy | Valid password, valid passkey assertion |
| Principal | Internal subject identified after authentication | Mai's account ID in the appropriate tenant |

Never accept an identifier where proof is required. Never treat account existence, a verified email, or a known device as a passed credential check.

## 3. Position of credential check in the sign-in pipeline

A sign-in flow typically has multiple steps. Credential checking is one step; it does not by itself grant a session or access rights.

~~~mermaid
flowchart TD
    A["Receive sign-in request"] --> B["Parse input and apply rate limits"]
    B --> C["Normalize identifier per policy"]
    C --> D["Look up account and credential record"]
    D --> E["Verify proof by credential type"]
    E --> F{"Proof valid?"}
    F -- "No" --> X["Generic rejection + record abuse signal"]
    F -- "Yes" --> G["Check account and credential state"]
    G --> H{"Account/credential allowed?"}
    H -- "No" --> X
    H -- "Yes" --> I{"Other mandatory factors/policies?"}
    I -- "Yes" --> J["Transition to pre-auth / MFA challenge"]
    J --> K{"MFA/step-up passed?"}
    K -- "No" --> X
    K -- "Yes" --> L["Create authenticated principal"]
    I -- "No" --> L
    L --> M["Create fresh session and apply authorization"]
~~~

The exact order may vary by credential type and architecture, but core principles remain:
- rate-limit requests before performing resource-heavy operations;
- verify proof using the appropriate verifier;
- do not elevate account state based on an identifier alone;
- do not bypass account/credential status;
- do not issue a full session before required factors complete;
- authorization is still enforced separately per resource/action.

## 4. Looking up the account and credential record

After parsing the request, the server uses the identifier to locate the account under defined rules. Identifier normalization rules must be consistent across enrollment, login, recovery, and account linking.

### Identifier normalization

- For usernames, clearly define case-sensitivity, Unicode characters, and whitespace.
- For emails, process domains and local-parts under an intentional policy; do not arbitrarily apply provider-specific email rules to all addresses.
- Do not use client-asserted values as internal account IDs.
- If an identifier can map to multiple accounts/tenants, require a verified tenant context or a clear account-selection flow.
- Do not automatically merge accounts solely due to matching emails.

Passwords must be handled separately: do not trim, alter casing, or silently truncate them. If the system applies Unicode normalization such as NFC, define and apply it consistently during both credential creation and verification. Size/byte limits should be large enough to support password managers and passphrases while avoiding oversized inputs that cause DoS.

### Lookup must not disclose account existence

Responses for “account does not exist”, “wrong password”, or “account locked” should generally share a similar public message, e.g., “Invalid credentials or unable to complete sign-in.” Internal logs can record specific reason codes with appropriate access controls.

Avoid returning “this email is not registered” on the login screen if it helps attackers harvest account lists. Recovery flows may need neutral messages such as “If an account exists, instructions will be sent via the registered channel.”

## 5. Secure password verification

Passwords must never be stored in plaintext and should not use plain fast hashes like SHA-256. The server should store a password verifier generated by a **password-hashing function** with a per-password salt and tunable cost, such as Argon2id; bcrypt or PBKDF2 may fit some environments per policy and compatibility requirements.

### Verification workflow

1. Receive the password over TLS; never log, trace, or send it to analytics.
2. Look up the password verifier for the account.
3. Call a vetted password-hashing library to verify the submitted password against the stored hash.
4. The library reads the salt and parameters from the encoded verifier, recomputes, and compares safely.
5. On success, verify account/credential state and downstream policies.
6. If the hash uses outdated parameters, rehash upon successful login per policy.
7. Never decrypt passwords from the database; a proper design has no password ciphertext to decrypt.

### Salt and work factor

- **Salt:** a unique random value per password verifier, preventing identical hashes and rainbow-table reuse.
- **Work factor / parameters:** increases the attacker's cost per guess; benchmark on production-representative hardware.
- **Pepper (if used):** an additional secret stored separately from the database, e.g., in a secret manager/HSM; requires rotation and compromise-handling procedures.

Conceptual format example:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<derived-hash>
~~~

Parameters shown here are illustrative, not mandatory defaults. Choose parameters per current guidance and benchmark to keep verification latency acceptable under legitimate load. Too low a work factor lowers attack cost; too high creates DoS exposure when an attacker floods requests.

### Verify with a library, do not roll your own

Pseudocode:

~~~java
boolean verifyPassword(String submittedPassword, PasswordVerifier stored) {
    // Library parses algorithm, salt and parameters from stored verifier.
    return passwordHashingLibrary.verify(
        submittedPassword,
        stored.encodedHash());
}
~~~

Never use `MessageDigest.getInstance("SHA-256")` to hash passwords manually and compare. Never use standard string equality against custom-built hashes. A dedicated password-hashing library must manage encoding, parameters, and comparison properly.

## 6. Password policy and input handling

Password policy directly affects credential checks. Core principles:

- Allow long passwords and support passphrases.
- Do not silently truncate passwords; if a limit exists, publish it and handle it consistently.
- Do not force periodic password rotation without signs of compromise or specific requirements.
- Block common, predictable, or breached passwords in a privacy-preserving manner.
- Avoid complex composition rules that push users toward predictable patterns.
- Support password managers, paste, and autofill.
- Do not trim or case-fold passwords.
- Limit request size to prevent excessive memory/CPU consumption.
- Use clear encoding and normalization policies for Unicode.

Invalid passwords must fail without exposing the verifier, salt, or internal details. Password resets must generate a new verifier, increment credential/session versions, or revoke old sessions/tokens per policy.

## 7. Passkey/WebAuthn credential check

With passkeys, the client does not send a private key or password to the server. The RP stores the public key and credential metadata during registration. At login, the RP issues a random challenge; the authenticator signs the assertion data using the private key.

The verifier typically checks:
- whether the credential ID belongs to the account or is discoverable per the configured flow;
- whether the challenge matches and is unexpired/unused;
- whether the origin matches an allowed origin;
- whether the RP ID hash matches the RP ID;
- whether the signature is valid under the registered public key;
- user presence/user verification flags per policy;
- credential type, status, and binding to the right account;
- sign counter if present, though never relying solely on counters because some synced authenticators do not provide monotonically increasing counters.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant RP as Relying Party
    participant A as Authenticator
    B->>RP: Start sign-in
    RP->>RP: Generate challenge + allowCredentials/policy
    RP-->>B: PublicKeyCredentialRequestOptions
    B->>A: navigator.credentials.get()
    A-->>B: Assertion + authenticator data + signature
    B->>RP: Submit assertion
    RP->>RP: Verify challenge, origin, RP ID, signature, flags
    RP->>RP: Resolve credential -> account
    RP-->>B: Authentication result
~~~

A valid WebAuthn assertion proves the authenticator signed the challenge within the RP's context per protocol. It does not expose biometric templates to the server and does not by itself prove all properties of the device are secure. If policy requires User Verification, the RP must verify the UV flag rather than inferring it from a user seeing a biometric prompt.

## 8. OTP and authenticator code check

OTPs may be TOTP, HOTP, or codes sent over a channel such as SMS/email depending on architecture. The verifier must identify the exact credential type and apply the corresponding rules.

For TOTP:
- the server stores the secret seed protected at rest;
- computes codes based on time and configured timestep;
- permits bounded clock drift;
- rejects reuse of a code within the same window when replay protection is required by policy;
- rate-limits attempts;
- never logs codes or seeds.

For HOTP, the verifier manages the counter and updates it atomically so concurrent requests cannot accept the same code multiple times.

For SMS/email OTPs:
- codes have short lifetimes, single-use consumption, and binding to the exact transaction;
- verify the correct account, purpose, and challenge;
- limit both send and submission attempts;
- do not treat SMS as phishing-resistant;
- enforce mitigations against SIM swap, mailbox compromise, and bulk code sending.

A valid OTP does not automatically satisfy the entire MFA policy. You must check additional factors, transaction binding, account status, and required assurance.

## 9. Client certificate credential check

In client-certificate authentication, the client presents a certificate chain and proves possession of the private key during the TLS handshake or corresponding protocol.

The verifier must:
1. Build the chain to a configured trust anchor.
2. Check signatures, validity periods, and certificate path constraints.
3. Verify Key Usage/Extended Key Usage suitable for client authentication.
4. Verify SAN/subject and map to a device/workload/account per policy.
5. Check revocation status per policy (CRL/OCSP or configured mechanism).
6. Verify proof of possession of the private key via the handshake/protocol.
7. Check principal, account, tenant, and authorization separately.

Never trust a certificate merely because a client sent a certificate file; a certificate holds a public key and does not prove possession of the private key without proof-of-possession. A valid certificate also does not grant blanket API permissions.

## 10. Checking account and credential state

After the proof is verified, the verifier must check whether the account and credential are permitted to be used.

States can include:
- account active, suspended, disabled, or pending;
- credential active, expired, revoked, or pending replacement;
- mandatory password reset or credential rotation required;
- account requiring MFA enrollment;
- active tenant membership;
- temporary account lock due to abuse;
- credential flagged as compromised;
- user departed the organization or deprovisioned.

Do not check only the password hash and ignore a disabled account. Conversely, do not expose that an account is locked in public error responses. Internal policy should distinguish reasons for auditing, support, and incident response.

### Credential version and revocation

When a password changes or a passkey is removed, the system can increment credential/session version, revoke the credential record, or revoke related sessions/tokens. Each verifier must check current state within SLA. If credentials are cached for too long, a revoked credential might still be accepted on another instance.

## 11. User enumeration and error messages

User enumeration happens when an attacker can distinguish whether an account exists via responses, timing, or other observable behavior.

Leak sources:
- “Email does not exist” vs. “wrong password”.
- Locked accounts returning a different response from normal accounts.
- Recovery endpoints sending emails only when an account exists while returning different messages.
- Response times differing sharply between an account with a hash and a non-existent account.
- Differing HTTP statuses, redirects, response sizes, or rate limits.

Controls:
- use generic public messages for credential errors;
- normalize HTTP status/response shape where appropriate;
- for non-existent accounts, perform dummy password hash verification to reduce timing differences, after rate limiting and load shedding;
- do not expose account status in client-side logs;
- avoid showing CAPTCHAs or challenges only on one branch in a way that reveals state;
- test responses and timing at appropriate scale.

Exact timing parity cannot be guaranteed across distributed systems. The goal is to reduce easily exploitable signals, avoid obvious discrepancies, and combine with rate limiting and monitoring.

## 12. Defending against brute force, password spraying, and credential stuffing

Three common abuse patterns:

- **Brute force:** trying many passwords against one account.
- **Password spraying:** trying a few common passwords across many accounts.
- **Credential stuffing:** using username/password pairs leaked from other services.

No single IP-based limit is sufficient. Attackers can distribute requests across many IPs or proxies; many legitimate users also share NATs.

Measures:
- multi-dimensional rate limits: account, IP/network, device/session signals, and global system;
- progressive delays or bounded cooldowns;
- password spraying detection across multiple accounts;
- breached-password checks during enrollment/reset;
- MFA and passkeys to reduce the impact of password compromise;
- CAPTCHA or proof-of-work only as a risk-based supplement, not the sole layer;
- bot and anomaly detection with privacy safeguards;
- suspicious login notifications and session revocation support;
- avoid permanently locking accounts after a few failed tries since attackers can cause victim DoS.

### Rate limits must also protect the verifier

Password hashing is intentionally CPU/RAM intensive. Without rate limiting before verification, attackers can send high volumes of requests and exhaust resources. Yet rate limiting must prevent attackers from locking accounts by intentionally sending repeated failures. Combine account, network, global capacity, and risk-signal throttling; design appropriate cooldowns, queues, or adaptive challenges.

## 13. Timing, constant-time comparison, and side channels

When comparing MACs, OTPs, or secret-derived values, use appropriate constant-time comparison primitives so response time does not depend on the position of differing bytes. For passwords, use a password-hashing library with a proper verify mechanism rather than comparing hashes yourself.

Timing side channels can arise when:
- non-existent accounts return immediately while accounts with password hashes compute Argon2id;
- locked accounts follow an observably different code path;
- passkey credential lookups take distinct branches;
- certificate errors leak detailed diagnostics.

Mitigations:
- run dummy hashing where appropriate to narrow account-existence timing gaps;
- shed load before expensive operations;
- keep public responses consistent;
- omit stack traces or detailed verifier reasons from client responses;
- log internal reason codes;
- verify constant-time behavior for secret/MAC comparisons required by protocol.

Constant-time does not mean the entire endpoint must execute in the exact same number of milliseconds. Use appropriate primitives, reduce meaningful discrepancies, and protect sensitive code paths.

## 14. MFA gating and pre-authentication state

If policy requires password + MFA, a correct password proves only the first factor. The server can create a restricted pre-authentication transaction to maintain state between steps, without granting a full-privilege session.

Pre-auth state should:
- have a random ID, short lifetime, and binding to the browser/client transaction;
- store the account and verified first-factor outcome on the server;
- allow access only to MFA continuation endpoints, never business APIs;
- limit retries and prevent replay;
- be destroyed upon expiry, failure, or user cancellation;
- be replaced by a fresh session ID once the full policy passes.

Never trust `mfaCompleted=true` sent by the client. The MFA result must be verified by the verifier and bound to the right transaction/account. If a passkey already satisfies policy, do not force an extra factor merely due to credential naming; however, the RP must check flags and assurance per policy.

## 15. Credential check is not authorization

A credential check verifies proof and identifies the principal. Authorization determines whether that principal is permitted to perform a specific action.

Examples:
- Valid employee password, yet the account is deprovisioned: do not create a session.
- Valid student passkey assertion: allows signing in, but not viewing another student's records.
- Valid workload client certificate: permitted to call only granted APIs and scopes.
- Correct OTP: does not automatically grant admin privileges or confirm an unshown transaction.

After authentication, each request must verify session/token, account status, tenant membership, and resource permissions. Never embed client-asserted roles into the authentication result.

## 16. Safe logging and auditing

Auditing must support investigations without turning logs into a credential store.

Safe to log:
- correlation/request ID;
- internal account ID once resolved;
- credential type and opaque credential reference;
- timestamp and authentication outcome;
- internal reason code (invalid proof, revoked credential, account disabled, throttled);
- IP/network/device risk signals per policy;
- MFA challenge/result and assurance context;
- session ID reference rather than raw secret;
- credential changes and revocation events.

Do not log:
- passwords or password hashes;
- OTPs, TOTP seeds, or recovery codes;
- private keys, client secrets, or raw authenticator responses if they contain sensitive data;
- raw session cookies, access tokens, or refresh tokens;
- full request bodies containing credentials.

Audit data requires access control, retention, and integrity protection. Never use detailed log reasons as public error messages.

## 17. General credential check pseudocode

The following example illustrates orchestration structure, not a single generic verifier for every credential type:

~~~java
SignInResult checkCredential(SignInRequest request) {
    rateLimiter.requireAllowed(
        request.identifier(),
        request.networkContext(),
        request.deviceRiskSignals());

    Identifier identifier = identifierPolicy.normalize(request.identifier());

    Account account = accountRepository.findForSignIn(identifier)
        .orElse(null);

    CredentialRecord credential =
        account == null ? null
                        : credentialRepository.findActiveForMethod(
                              account.id(), request.credentialType());

    boolean proofValid;
    if (credential == null) {
        // Unknown account/credential: keep the public result generic.
        // For password, perform a bounded dummy verification to reduce timing gaps.
        proofValid = request.credentialType() == CredentialType.PASSWORD
            && passwordLibrary.verify(
                request.password(), dummyPasswordVerifier().encodedValue());
    } else if (request.credentialType() == CredentialType.PASSWORD) {
        proofValid = passwordLibrary.verify(
            request.password(), credential.passwordVerifier().encodedValue());
    } else if (request.credentialType() == CredentialType.PASSKEY) {
        proofValid = webAuthnVerifier.verifyAssertion(
            request.passkeyAssertion(), credential);
    } else if (request.credentialType() == CredentialType.OTP) {
        proofValid = otpVerifier.verifyAndConsume(
            request.otp(), credential, request.transaction());
    } else {
        proofValid = certificateVerifier.verify(
            request.clientCertificate(), request.tlsContext(), credential);
    }

    if (account == null || credential == null || !proofValid) {
        audit.recordGenericFailure(request.correlationId());
        throw genericSignInFailure();
    }

    accountPolicy.requireActive(account);
    credentialPolicy.requireUsable(credential);

    AuthenticationResult result =
        authenticationPolicy.evaluate(account, credential, request);

    if (result.requiresAdditionalFactor()) {
        return preAuthService.createRestrictedTransaction(result);
    }

    return sessionService.createFreshAuthenticatedSession(result);
}
~~~

This is conceptual pseudocode. In production:
- use separate endpoints and parsers per credential type;
- avoid calling the password verifier with an incompatible dummy value;
- validate passkey assertions per full WebAuthn rules;
- verify OTP counters/replay atomically;
- verify certificate chains and proof-of-possession at the appropriate TLS layer;
- do not use a simple `credential != null` check in place of state/expiry/revocation checks;
- prevent timing and error behavior from leaking accounts;
- ensure account/credential status cannot change undetected between verification and session commit.

## 18. Testing credential checks

| Test case | Expected outcome |
| --- | --- |
| Valid identifier and password | Proof verified; proceeds to account/policy checks. |
| Valid identifier, wrong password | Rejected with generic public message. |
| Non-existent account | Does not leak account existence; no session created. |
| Account disabled but password correct | Rejected; internal reason audited. |
| Credential revoked but old proof valid | Rejected per credential status. |
| Outdated password verifier parameters | Verified via metadata; rehashed per policy on success. |
| Oversized password exceeding request limit | Safely rejected before heavy resource usage. |
| Password containing Unicode | Handled per defined normalization policy. |
| Password hash database leaked | Fast hashes/plaintext absent; strong parameters increase offline guessing cost. |
| Password spraying across accounts | Detected/rate-limited across multiple dimensions. |
| Many failed requests from multiple IPs | Global/account risk controls still apply. |
| Unknown account timing | Dummy verification or equivalent narrows noticeable discrepancy. |
| Wrong WebAuthn challenge | Assertion rejected. |
| Wrong WebAuthn origin or RP ID | Assertion rejected. |
| Invalid WebAuthn signature | Assertion rejected. |
| UV required but UV flag missing | Rejected per policy. |
| WebAuthn credential revoked | Rejected. |
| Valid TOTP on first use | Accepted if transaction/policy satisfied. |
| TOTP replayed within used window | Rejected per replay policy. |
| Concurrent HOTP counter usage | Only one request consumes the counter successfully. |
| Expired OTP or wrong purpose | Rejected. |
| Untrusted certificate chain | Rejected. |
| Expired certificate or wrong EKU | Rejected. |
| Revoked certificate | Rejected per revocation policy. |
| Valid certificate without private key proof | Proof-of-possession rejected. |
| Correct password with incomplete MFA | Only restricted pre-auth state; no full session created. |
| Client sends `mfaCompleted=true` | Client assertion ignored; verifier result required. |
| Session store unavailable | No session cookie issued if record is not persisted. |
| Two requests with same OTP/challenge | Atomic consumption prevents duplicate acceptance. |
| Credential revoked between verify and commit | Status/version checked prior to session creation per policy. |

## 19. Operations and incident response

Monitor:
- sign-in success/failure rates by credential type;
- throttling, cooldown, and risk challenge counts;
- password hash verification latency and CPU/RAM load;
- passkey assertion failures by reason code;
- OTP replay, TOTP clock drift, and delivery abuse;
- certificate expiry/revocation and chain validation errors;
- accounts/credentials disabled or revoked;
- MFA completion rates and pre-auth transaction expirations;
- session creation failures and credential version mismatches.

Upon detecting credential compromise:
1. Identify affected accounts, credential records, and timeframe.
2. Revoke or reset credentials per procedure.
3. Revoke related sessions, refresh tokens, and API credentials per policy.
4. Require reauthentication or recovery with appropriate assurance.
5. Audit sign-ins and actions within the exposure window.
6. Notify via verified channels.
7. Record audit logs, preserve evidence, and remediate root cause.

Do not merely change a password while leaving old sessions/tokens active if the threat model requires revocation. Do not delete necessary audit trails when credentials are revoked.

## 20. Case study exercise

An enterprise portal supports sign-in via email/password and passkey. When signing in with a password, the API returns “email does not exist” if no account exists, “wrong password” if the hash fails to match, and “account locked” if suspended. Passwords are stored using SHA-256(email + password). The system applies no rate limiting before verification. Once the password is correct, the server issues a full session and then asks for an OTP on the next page.

**Analysis prompts:**

1. Why is raw SHA-256 unsuitable for storing passwords?
2. Which responses enable user enumeration?
3. Why must rate limits protect both lookup and password hash verification?
4. How should the password verifier and dummy verification be redesigned?
5. Which fields must be verified on a passkey assertion?
6. Why must a full session not be created before MFA?
7. When an account is suspended or a credential is revoked, how should existing sessions/tokens be handled?

**Analysis guide:** Use Argon2id or an appropriate password-hashing scheme with a unique salt and benchmarked parameters; do not concatenate email and password into SHA-256. Use generic public messages, control timing, and apply multi-dimensional rate limits. Passkeys verify challenge, origin, RP ID hash, signature, credential/account binding, and UV per policy. A correct password only creates a restricted pre-auth transaction if MFA is pending. Account/credential state must be checked before session commit; revocation may require revoking sessions/tokens.

## 21. Review checklist

- [ ] Identifier is separated from credential and proof.
- [ ] Identifier normalization is consistent; passwords are not silently trimmed, case-folded, or truncated.
- [ ] Passwords are stored using an appropriate password-hashing function with unique salts and tunable parameters.
- [ ] Password verification uses a standard library; no plaintext or custom fast hashes.
- [ ] Password inputs and secrets never appear in logs/traces.
- [ ] Unknown accounts and wrong passwords produce no obvious public differences.
- [ ] Rate limiting applies by account, network, and global capacity before expensive operations.
- [ ] Protections cover password spraying, credential stuffing, and brute force without enabling account-lockout DoS.
- [ ] Passkey assertions verify challenge, origin, RP ID, signature, credential binding, and flags per policy.
- [ ] OTPs enforce expiry, purpose binding, rate limits, and replay protection.
- [ ] Certificates verify chain, EKU, identity mapping, revocation, and proof-of-possession.
- [ ] Account/credential state is checked after proof verification and before session commit.
- [ ] Mandatory MFA completes prior to issuing an authenticated session; pre-auth state is restricted.
- [ ] Authentication is separated from authorization and transaction confirmation.
- [ ] Credential revocation/reset handles associated sessions/tokens.
- [ ] Audits store internal reason codes while public errors do not disclose account states.
- [ ] Timing, concurrency, replay, account enumeration, and credential compromise are tested.

## 22. Key takeaways

**A credential check is the step of verifying login proof according to credential type and binding it to the identified account.** Identifiers merely locate the record; passwords require verification with a password-hashing function, passkeys require WebAuthn assertion verification, OTPs require expiry/replay checks, and certificates require path validation and proof-of-possession. Thereafter, the system must still verify account/credential state, complete mandatory MFA, and create a session only when policy is satisfied.

When reviewing, ask: **Which proof is the server verifying and with which verifier? Is the credential still active? Does the response disclose account existence? Do rate limits stop spraying and DoS? Has MFA completed before session creation? When a credential is compromised or revoked, how are all related sessions/tokens handled?**

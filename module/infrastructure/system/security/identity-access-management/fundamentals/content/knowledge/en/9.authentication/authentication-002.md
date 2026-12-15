# Credential verification — Verifying Authentication Evidence

## 1. What does credential verification solve?

**Credential verification** is the process by which a system inspects presented evidence to decide whether a request proves control of an authenticator bound to a subject. In this article, the term is used in its practical authentication-layer sense: verifying passwords, one-time codes, cryptographic responses, or tokens according to the corresponding mechanism.

NIST describes authentication through proving control of one or more authenticators bound to an account. This result does not by itself prove the legal name of the person using the account, nor does it grant all access permissions. [NIST SP 800-63B-4 — Introduction](https://pages.nist.gov/800-63-4/sp800-63b/introduction/).

For example, An enters a username and password into the HR portal. The username helps locate the right account; the system must also verify the password against stored verification data. If the account requires MFA, a matching password only completes one step. After full authentication, determining whose profiles An may view still belongs to authorization.

A validator returning `true` only has meaning within its verification scope. You need to know what it confirms, for which account, in which transaction, and what conditions remain before creating a session.

## 2. Distinguishing identifier, secret, and presented evidence

| Component | Role | Illustrative example |
|---|---|---|
| Claimed identifier | Indicates the account or namespace to evaluate | Username, login email, subject at IdP |
| Authenticator | Means controlled by the subject | TOTP app, security key, passkey storage medium |
| Secret or key | Basis for generating or verifying evidence | Password, TOTP seed, private key |
| Presented evidence | Data checked by the verifier on each use | Entered password, OTP code, signed response |
| Server-side verification data | Trusted data used for verification | Password hash, registered public key, transaction state |

This table is a practical analytical framing, not a substitute for each standard's definition of a credential. A syntactically valid email is not evidence that the sender controls the account. A credential ID also only helps locate a record; it does not replace the signature or proof that must be verified.

Not every mechanism sends a long-term secret to the server. With public-key authentication, the server verifies the response using a public key; the user does not need to send the private key. With centrally verified passwords, the verifier receives the value over a protected channel and checks it using a password-specific mechanism.

## 3. Verification flow must preserve constraints

An illustrative flow can be described as follows:

```text
Receive request over a protected channel
  → Validate data types, size, and request context
  → Apply attempt-limit controls
  → Identify account, namespace, and credential to evaluate
  → Verify proof with the right type of validator
  → Check account, credential, and transaction state
  → Proceed to next step or reject
  → Create appropriate session only when all authentication requirements are met
```

This is a logical relationship, not a mandatory sequence for every framework. Some controls must execute before resource-intensive operations; some states must be rechecked at commit time to prevent concurrent state changes.

For example, verifying a valid OTP while binding the result to an account arbitrarily sent by the client crosses a trust boundary. Similarly, verifying a valid signature using the wrong account's public key does not produce a valid authentication result.

Input steps must not self-assert security state. Fields such as `verified=true`, `mfaComplete=true`, or `accountEnabled=true` in a request are not valid sources proving those conditions.

## 4. Verifying passwords with a password verifier

### 4.1. Do not decrypt hashes and do not compare two new encodings

Passwords used for authentication should be protected with appropriate salted and cost-configured password hashing. A single fast hash does not replace password hashing designed to resist offline guessing. Hashes are not designed to be decrypted to recover passwords. [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

In libraries with random salts, the same password can produce different hash strings across separate encode calls. Therefore, do not do this:

```java
// Wrong: a new encode call can use a new salt.
boolean valid = passwordEncoder.encode(rawPassword).equals(storedHash);
```

Instead, use the library's verification API. With Spring Security, `PasswordEncoder.matches(rawPassword, storedHash)` checks the input value against the stored encoded representation. There is no need to parse the salt manually or write custom hash comparison logic. [Spring Security — Password Storage](https://docs.spring.io/spring-security/reference/features/authentication/password-storage.html).

### 4.2. Consistency between setting and verifying

Do not arbitrarily truncate passwords, convert them to lowercase, or strip whitespace just to make “login easier”. Such transformations can collapse multiple distinct passwords into the same value. If Unicode processing is performed per policy, it must be designed and applied consistently; NIST mentions NFC normalization prior to hashing when Unicode is accepted. [NIST SP 800-63B-4 — Password Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#passwordver).

Distinguish identifier normalization from secret handling. A system may specify case-insensitive usernames, but that does not permit calling `toLowerCase()` on passwords.

In testing, use test values differing only in trailing characters, letter case, or whitespace. Results must match the published contract. Also check input length limits before calling expensive password hashing functions, rather than letting an oversized request consume resources beyond design bounds.

### 4.3. Upgrading hashes without weakening verification

If a system supports multiple historical hash formats, records must be interpreted via a trusted configured mechanism. Do not allow the client to select a weaker algorithm or fall back to plaintext on format errors.

After successful verification, the system may run a workflow to upgrade storage configuration per policy. That is verifier maintenance; it must not be confused with treating un-upgraded records as already validly verified.

## 5. Java example: a matching password is only a single-step result

The following snippet illustrates separating step outcomes in a Spring Security application. Types `AccountRecord`, `StepResult`, and the repository are hypothetical; this is not a complete login module ready for production.

```java
AccountRecord account = accounts.findByLogin(loginNamespace, loginName);

// dummyEncodedPassword is pre-generated with an appropriate configuration,
// rather than re-encoding a new value on every request.
String encoded = account == null
        ? dummyEncodedPassword
        : account.encodedPassword();

boolean passwordMatches = passwordEncoder.matches(rawPassword, encoded);

if (account == null || !passwordMatches || !account.canAuthenticate()) {
    return StepResult.genericFailure();
}

// Internal result, not a fully privileged session.
return StepResult.passwordStepVerified(account.subjectId());
```

Spring Security describes using a dummy password hash when a user is not found to reduce timing differences caused by skipping an expensive check. That does not guarantee the entire request has strictly identical timing; database queries, hash formats, and other branches still require attention. [Spring Security — Preventing Timing Attacks](https://docs.spring.io/spring-security/reference/features/authentication/password-storage.html#_preventing_timing_attacks).

In the example, the caller may only use `passwordStepVerified` as an internal event. If MFA is still required, it must create a subsequent transaction with restricted privileges bound to the exact subject. Never accept that same state back as a client-asserted boolean and treat it as proof.

The example omits rate limiting, exception handling, auditing, transaction management, anti-abuse controls, and session issuance. When using a real framework, control extension points carefully without accidentally bypassing framework-protected authentication paths.

## 6. OTP: matching code must also match timing and usage state

One-time codes must be verified within the scope of the corresponding account, purpose, and state. Expiration, attempt limits, and replay protection complement code matching. TOTP also depends on a time source and a protected seed. The seed must remain usable for computing codes, so it cannot be handled like a one-way password hash. [OWASP Multifactor Authentication Cheat Sheet — OTP Handling](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#one-time-password-otp-handling-and-storage).

For example, the server issues a code for An's login transaction. A request using that code to change an email address, or to complete another unauthorized transaction, must be rejected according to the mechanism's bindings. An identical numeric value does not prove two transactions are equivalent.

With TOTP, a single time step can produce the same code across multiple requests. Checking that a code falls within the acceptance window does not by itself prevent replay. Accepted state must be coordinated per design, even when multiple instances handle requests concurrently.

Short codes have a small guessing space. Hashing a short code does not automatically protect it against all offline attacks if verification data is leaked. Do not log codes, seeds, or recovery codes for “easier debugging”.

## 7. Cryptographic responses: verify signed content and context

In a challenge–response mechanism, the server issues a challenge and verifies the proof bound to that challenge. With WebAuthn, assertion verification includes conditions such as challenge, origin, RP ID, user presence/verification flags when applicable, and signature against the registered public key. Finding a credential ID in the database alone is not enough. [W3C WebAuthn Level 2 — Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-2/#sctn-verifying-assertion).

For example, an application has two independent test environments. A response generated for a transaction in environment A should not be arbitrarily accepted in B merely because a user has the same name. Relying party and transaction bindings are part of the proof's meaning.

Cryptographic verification should be performed by an appropriate protocol library. Manually picking a few fields, concatenating strings, and checking a signature can omit data required by the protocol. The library must also be configured with the right key source and policy.

## 8. Tokens: readable does not mean accepted

A JWT can be decoded to read its payload without verifying integrity. Acceptance requires rules for the token type and protocol: allowed algorithms, trusted key source, issuer, audience, and relevant conditions. JWTs with different purposes need corresponding verification rules to avoid token confusion. [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html).

In an illustrative design, a token intended solely for email confirmation must not be used in place of a profile access token. A valid signature is only one part: the application must also know whom the token was issued for, for what purpose, and whether it is accepted at the current endpoint.

For reference (opaque) tokens, the application needs to perform a lookup or use a trusted verification service per architecture. You cannot verify a non-self-descriptive token merely by checking string length or the presence of an `Authorization` header.

A stolen bearer token can be presented by someone else. Therefore, a valid token check is not by itself a fresh proof that the presenter still controls the original authenticator. Distinguish checking a session token from performing fresh authentication.

## 9. Account state and credential state

A proof may be technically valid yet the request still cannot complete. For example, the account was disabled, the credential was revoked, or the transaction expired.

| Illustrative scenario | Outcome to distinguish |
|---|---|
| Password matches, account active, MFA still required | One step valid; not yet a full login |
| Password matches, account disabled | Do not grant access contrary to account state |
| Signature verifies, but key was revoked | Do not rely solely on signature verification |
| OTP matches, but transaction already completed | Do not allow reusing proof outside design |
| Token unexpired, but wrong purpose | Do not accept at the current endpoint |
| All factors valid, but missing resource permission | Authentication may succeed; authorization still denies |

State can change mid-processing. Suppose an administrator disables an account while a login request is verifying the password. If the session issuance path relies only on the initial snapshot, evaluate the risk of still issuing a session after the disable event.

Not every check must reside in a single database transaction. However, the design must specify when the final decision occurs and how concurrent revocation, disablement, or credential replacement events are handled.

## 10. Verification failures must not become an enumeration oracle

Error responses can disclose whether an account exists, is locked, or whether part of a credential was correct. OWASP recommends reviewing messages, response codes, and timing differences together to limit enumeration. [OWASP Authentication Cheat Sheet — Authentication and Error Messages](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#authentication-and-error-messages).

User-facing messages can be standardized, while internal audits record appropriate reason codes for operations. Do not return raw details like “user exists but password hash mismatches” from exceptions to unauthenticated clients.

If the data store, KMS, or verification service fails, that is not valid evidence. The design may return a temporary error or follow a controlled fallback path; never skip MFA or accept a credential merely because a dependency is unavailable.

Rate limiting also needs context. A single per-IP limit may fail to address distributed attempts against one account. Conversely, indefinite lockouts keyed by a client-claimed username can be abused to block real users. Policy must balance anti-guessing goals with recoverability.

## 11. Observing and testing outcomes within proper scope

Useful audits can record the transaction ID, internal subject if determined, authenticator type, per-step result, and controlled internal reason. Avoid putting passwords, OTPs, private keys, seeds, session tokens, or raw access tokens into logs and traces.

For successful outcomes, retain sufficient context so downstream steps know which method was verified and when. Avoid collapsing every case into a single `authenticated=true` flag and leaving APIs to guess the completion level.

A foundational test suite may include:

| Category | Illustrative case | What must be proven |
|---|---|---|
| Success | Valid proof, policy satisfied | Creates exact state for the right subject |
| Non-existent | Identifier missing in namespace | Does not create an account or leak details outside policy |
| Wrong proof | Wrong password or response | Does not create a fully privileged session |
| Wrong binding | A's proof used for B | Does not transfer result to another subject |
| Expired/revoked | Expired code, revoked credential | Not accepted merely because it was once valid |
| Replay | Reusing a one-time proof | No new acceptance violating contract |
| Concurrency | Two requests consuming the proof together | State is properly coordinated |
| Missing MFA | Only passes first step | Cannot call features requiring full completion |
| Dependency failure | Validator fails to return a trusted result | Does not downgrade requirements to pass |
| Sensitive data | Inspecting logs and error reports | No raw proofs or secrets stored outside design |

These cases are learning suggestions, not a mandatory schema. Add cases for the application's real mechanisms and fallback paths.

A mock returning `true` helps test post-result reactions, but does not prove the password encoder, OTP state store, or token validator works properly. When integration verification is needed, use appropriate real components in a test environment with controlled data.

## 12. Self-check questions

**Are a valid username and non-empty password enough to authenticate?**

No. You must verify the proof using the appropriate mechanism and satisfy all remaining conditions.

**Why not re-encode the password and compare strings with the stored hash?**

Because a new encode call may use a new salt. Use the verification API against the stored hash.

**Can a TOTP code still within the time window always be reused?**

No. You must enforce replay protection and accepted-state rules for the mechanism.

**If a JWT decodes and contains a `sub` field, does that mean the token is valid?**

No. Reading the payload does not replace cryptographic verification, issuer checks, purpose checks, and token-type conditions.

**Does a valid credential allow skipping tenant and permission checks?**

No. Credential verification provides the authentication basis; authorization decides actions on resources.

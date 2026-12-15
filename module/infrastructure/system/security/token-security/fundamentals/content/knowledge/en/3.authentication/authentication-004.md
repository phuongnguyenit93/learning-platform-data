# Passwords Must Not Be Placed Directly in Tokens

In an authentication system, **passwords** and **tokens** serve different purposes. A password is a secret a user uses to prove control over an account at login time; a token is evidence issued by a trusted system so another component can verify a login session or access rights within a defined scope and timeframe. Therefore, **never place user passwords inside tokens**, whether the token is a JWT, opaque token, access token, refresh token, or ID token.

This rule is foundational to **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**: understanding trust models and token lifecycles; distinguishing token types across authentication, authorization, and OAuth 2.0/OIDC; validating claims, scopes, and audiences; protecting storage, revocation, and preventing token theft or replay. This lesson focuses on one concrete design decision: **passwords must stop at the authentication boundary and never become data packaged and distributed with tokens**.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why a signed JWT does not hide a password and why a leaked token causes far greater harm when it contains a password.
2. Distinguish passwords, password hashes, access tokens, refresh tokens, and ID tokens; explain why these values must never be used interchangeably.
3. Describe properly where passwords are collected and verified, and where tokens are issued in a secure login flow.
4. Design JWT payloads using an **allowlist of claims** rather than serializing the entire user object.
5. Write tests that prevent passwords and authentication secrets from entering tokens, logs, URLs, or API responses.
6. Propose incident response steps if issued tokens are discovered to contain passwords or equivalent values.

## 2. Two Different Secrets in the Authentication Model

### 2.1. Passwords are used to verify identity

Users enter their password into a **trusted** login interface and send it over HTTPS/TLS to the component responsible for authentication. The system compares the supplied password against a **stored password hash** using a password-specific algorithm, such as Argon2id or suitable mechanisms like bcrypt/PBKDF2 when compatibility constraints apply. Hashes must be generated with per-record salts according to the algorithm's mechanism and configured with appropriate computational cost; never store plaintext passwords.

After authentication succeeds, the system may create a login session or issue tokens. **Token issuance does not require copying the password into the token**: what is needed is establishing the subject, token type, permissions, recipient, and expiration.

Example in an internal application:

- The user knows the password for account `an@example.test`.
- The authentication server verifies the password against the stored hash.
- The system issues an access token with subject `user-42`, audience `orders-api`, and scope `orders:read`.
- The orders API validates the token and enforces authorization policy on the requested order; **this API neither needs nor should receive the password**.

### 2.2. Tokens are conditionally issued credentials

| Value | Purpose | Parties normally authorized to receive | Should it be put into another token's claims? |
| --- | --- | --- | --- |
| **Plaintext password** | Prove account control at login | Only trusted authentication component over protected channel | **No** |
| **Password hash** | Server verifies entered password | Identity store and authorized authentication service | **No** |
| **OTP codes, recovery codes** | Additional authentication or recovery proof | Appropriate authentication component for the required duration | **No** |
| **Access token** | Client uses to call resource server/API within granted scope | Issued client and matching-audience API | Do not embed another raw access token into claims |
| **Refresh token** | Client requests new access tokens at token endpoint | Issued client and authorization server | Do not embed into access/ID tokens |
| **ID token (OIDC)** | OIDC client verifies login result | OIDC client matching audience | Do not substitute for an API access token |

With a bearer token, whoever holds the token can present it to access the API while it remains valid. This makes tokens **secrets requiring protection** as well, but **does not turn tokens into password storage**. The two kinds of secrets have different lifecycles, recipients, and revocation paths.

## 3. Why Must Passwords Never Appear in JWTs?

### 3.1. A signed JWT has a readable payload

JWTs are commonly implemented as JWS with the structure:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

For this common signed JWT form:

- **Header** describes signature verification metadata such as algorithm and key identifier.
- **Payload** contains claims such as `iss`, `sub`, `aud`, `exp`, and `scope`.
- **Signature** protects integrity and verifies whether the token was signed by a trusted party.

**Base64URL is a character encoding format, not cryptographic encryption.** Anyone holding the JWS string can decode the header and payload to read the claims, even without the signing key. Signature verification is a separate step, mandatory before trusting the data.

Example of a **flawed payload design**, solely to illustrate the mistake—never issue this:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "password": "DUMMY_PASSWORD_MUST_NOT_BE_IN_TOKEN",
  "passwordHash": "DUMMY_HASH_MUST_NOT_BE_IN_TOKEN",
  "scope": "orders:read",
  "exp": 1800000900
}
```

If this JWT appears in proxy logs or is read by malicious JavaScript, the attacker does not merely obtain an access token—they also gain the user's login credentials. Token expiration **does not** invalidate a leaked password.

### 3.2. A valid signature does not make a secret confidential

A common misconception is "the JWT is signed, so outsiders cannot read it." Digital signatures answer **has the token been tampered with and was it issued by a trusted signer?**; they do not answer **who can view the contents?**.

Another misconception is "only HTTPS sees the token, so putting a password inside is fine." TLS protects data in transit, yet tokens may be stored or pass through components beyond the issuing device: browsers, application servers, API gateways, reverse proxies, observability systems, support tools, backups, and memory dumps.

### 3.3. What about encrypted JWTs (JWE)?

JWE can protect payload confidentiality from parties lacking the decryption key. Nevertheless, **that is still no reason to put passwords into tokens**:

1. The recipient authorized to decrypt the token will see the password, even though it normally only needs to know access permissions.
2. The password is replicated across more systems, expanding the blast radius if a server, key, or log is compromised.
3. Passwords do not follow the short lifecycle of access tokens; revoking a token does not change the password.
4. Placing a password inside a JWE adds no authentication or authorization value that minimal claims cannot provide.

**Opaque tokens are no exception.** Even though clients cannot interpret opaque strings, never use a password as a token value, never embed passwords into attached metadata, and never return passwords via introspection.

## 4. The Right Boundary: Passwords Stop at Authentication

### 4.1. General login flow

```mermaid
sequenceDiagram
    actor U as User
    participant L as Trusted login interface
    participant A as Authentication Service / Authorization Server
    participant D as Account store
    participant C as Token-receiving client
    participant R as Resource Server / API
    U->>L: Enter password
    L->>A: Send credentials over TLS
    A->>D: Fetch hash and account status info
    D-->>A: Password hash and required metadata
    A->>A: Verify password, policy, and MFA if applicable
    A-->>C: Issue token containing only necessary claims
    C->>R: Send access token
    R->>R: Check issuer, signature/introspection, audience, expiry, scope
    R-->>C: Allow or deny per resource permissions
```

The diagram illustrates the **data boundary**: the password exists only within the authentication interaction; tokens are generated **after** the system verifies credentials. There is no arrow transmitting the password from the authorization server to the resource server.

In **OAuth 2.0/OIDC Authorization Code + PKCE**, the client application typically redirects the user to the identity provider's interface. The user enters their password directly with that provider; the client application receives an **authorization code**, exchanges the code for tokens per protocol, and never needs to read the password. If an application manages its own login UI, it must clearly isolate which component is trusted to receive passwords and avoid forwarding them to business APIs.

Do not use the **Resource Owner Password Credentials grant** as the default option for new applications. Modern design should prefer redirect-based authorization flows with PKCE appropriate to the client type.

### 4.2. Password hashes must not go into tokens either

A password hash **is not a plaintext password**, yet it remains sensitive authentication data. If exposed, hashes can be subjected to offline password guessing; difficulty depends on the algorithm, cost factor, password strength, and implementation. Putting hashes into JWTs exposes data that belongs strictly in the authentication store.

Mistake to avoid:

```java
// WRONG: serializing the whole entity to claims leaks passwordHash into the token.
Map<String, Object> claims = objectMapper.convertValue(
    userEntity,
    new TypeReference<Map<String, Object>>() {}
);
String jwt = jwtSigner.sign(claims);
```

In particular, renaming the `password` field to `credential`, `secret`, `pwd`, or `hash` **does not** make the data safe. Controls must enforce the **nature of the values**, not just search for one specific field name.

## 5. Designing Token Payloads for Their Purpose

### 5.1. Include only claims needed by the recipient

A self-contained access token for an orders API might have an **illustrative** payload:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "aud": "orders-api",
  "iat": 1800000000,
  "exp": 1800000900,
  "jti": "example-token-id-01",
  "scope": "orders:read"
}
```

The timestamps and identifiers above are merely examples, not a usable token. Meaning of each claim:

| Claim | Meaning | Why it may be needed |
| --- | --- | --- |
| `iss` | Issuer | API accepts tokens only from a trusted issuer |
| `sub` | Subject | Identifies the subject via a stable identifier matching the model |
| `aud` | Audience | Prevents using tokens issued for a different API |
| `iat` | Issued at | Supports policies on issuance time |
| `exp` | Expiration | Bounds how long the token is accepted |
| `jti` | Token ID | Can support replay defense or revocation under specific mechanisms |
| `scope` | Permission scope | Checks permitted operations at the API |

Depending on the token profile, other claims such as `nbf`, `client_id`, or `typ` may be needed. Adding more claims does not make a token safer; prioritize **data minimization** per the contract between the authorization server and resource server.

Even with `scope = orders:read`, the API must still verify whether the caller is permitted to view a **specific order**. Tokens record granted scopes; they do not replace resource-level authorization policy.

### 5.2. Do not confuse token types

| Token type | What is it for? | What to avoid |
| --- | --- | --- |
| **JWT access token** | Presented to API; API verifies signature and claims per profile | Putting passwords, password hashes, OTPs, or refresh tokens in payload |
| **Opaque access token** | Presented to API; info/validity looked up via introspection | Using the password itself as the token string or returning secrets in metadata |
| **Refresh token** | Exchanged for new access tokens at authorization server | Putting passwords in tokens, logging tokens, or sending to business APIs |
| **ID token** | OIDC client checks user authentication | Containing passwords or using ID tokens as API access rights |

An ID token may carry claims about the **authentication event**, such as `auth_time` or `amr` in OIDC, but these describe *when/by which method* authentication occurred—not the actual password or OTP code entered.

## 6. Java Code Illustration: Issuing Tokens via an Allowlist

The following example illustrates **separating password verification from claims issuance**, not complete production-ready code. Types like `AccountRepository`, `TokenIssuer`, and `InvalidCredentialsException` are assumed to exist.

```java
public TokenResponse signIn(LoginRequest request) {
    // Step 1: load hash at the authentication boundary.
    Account account = accountRepository.findByUsername(request.username())
        .orElseThrow(InvalidCredentialsException::new);

    // Step 2: verify using a password encoder designed for passwords.
    // Never compare plaintext password string directly with passwordHash column.
    boolean valid = passwordEncoder.matches(
        request.password(),
        account.passwordHash()
    );
    if (!valid || !account.isEnabled()) {
        throw new InvalidCredentialsException();
    }

    // Step 3: issue token from approved ID, audience, and scopes.
    // TokenIssuer handles iss, exp, signing, and token policy.
    String accessToken = tokenIssuer.issueAccessToken(
        account.publicId(),
        "orders-api",
        Set.of("orders:read")
    );
    return new TokenResponse(accessToken, "Bearer");
}
```

Key points:

- `passwordEncoder.matches(...)` uses the password solely during verification against the hash inside the authentication service.
- The token issuer receives the **public identifier**, audience, and approved scopes; it **never receives** the password, `Account` entity, or `passwordHash`.
- Assigned permissions must come from actual authorization policy, not simply values sent by the client.
- In OAuth/OIDC applications, password verification and token issuance typically belong to the authorization server; business applications should not rebuild login protocols themselves when an appropriate identity provider exists.

Even better at the internal API level is **not allowing the token issuer to accept the full user object**:

```java
// GOOD: parameters focused on allowed claims.
String issueAccessToken(
    String subjectId,
    String audience,
    Set<String> approvedScopes
);

// AVOID: risk of copying unnecessary data into the token.
String issueAccessToken(AccountEntity everythingAboutUser);
```

In real implementations, use proven JWT/OAuth/OIDC libraries; configure algorithms, key management, and claim checks per standard. Never invent custom signing algorithms just to solve a claim-filtering issue.

## 7. Real-World Risks When a Token Contains a Password

Suppose a system issues a JWT access token containing `password`, valid for 15 minutes. A web application accidentally writes the `Authorization` header to its logging system.

```mermaid
flowchart TD
    A[JWT containing password] --> B[Token traverses client, proxy, API, logs]
    B --> C{Is a copy exposed?}
    C -->|Yes| D[Decode JWT payload to extract password]
    D --> E[Log in directly or try reusing on other services]
    E --> F[Risk persists after JWT expires]
    C -->|No| G[Continue protecting token and reducing exposure surface]
```

| Leak path | When token has minimal claims | When token contains password |
| --- | --- | --- |
| Token stolen via XSS | Can be abused within its audience/scope and validity window | Beyond token abuse, attacker can also use the password for fresh logins |
| Proxy/API logs read without authorization | Token needs lifecycle revocation/limiting | Password is exposed to anyone reading logs; reset may be required |
| Token sent mistakenly to third-party service | Exposes a token issued for a specific audience | Carries the account secret across an untrusted boundary |
| Copy persists in backups | Token copy still needs protection | Password can remain exposed long after token expiration |
| User reuses passwords | Token incident stays scoped to permissions/token if properly controlled | Risk impacts unrelated systems that do not share the token |

**Password reuse** risk is a crucial distinction: an access token is designed to be bounded by `aud`, `scope`, and `exp`; an exposed password enables creating new sessions or tokens and compromises multiple services where the user shares the same password.

## 8. Preventive Rules From Password Entry to Token Usage

### 8.1. At the login interface and endpoint

- Accept passwords only at the designated authentication endpoint over **HTTPS/TLS**. Never place passwords in query strings, redirect URLs, or fragments.
- Never store plaintext passwords in databases, `localStorage`, `sessionStorage`, analytics, logs, or error messages.
- Never echo passwords in server responses. Login error messages should follow a policy avoiding confirmation of account existence.
- Enforce login rate limiting, anomaly monitoring, and risk-based MFA. These complement keeping passwords out of tokens.
- After authentication, issue sessions/tokens only once security conditions and granted permissions are satisfied.

### 8.2. At the token issuer

- **Claim allowlist**: explicitly define allowed claims and their data types. Construct payloads from dedicated DTOs or explicit parameters.
- **Never serialize whole entities** (user, credential, account, profile, authentication request) into payloads.
- **Never allow arbitrary claims** dictated by client requests; scope requests must be evaluated and constrained by the authorization server.
- Keep tokens **short-lived, audience-scoped, and least-privilege**; never place unnecessary personal data or secrets in tokens.
- If a custom claim must be added, review who can receive and read it. Never assume a digital signature hides claims.
- Password changes must have an explicit policy governing active sessions, refresh tokens, and unexpired access tokens.

A controlled configuration might specify claim names such as:

```text
ALLOW:
  iss, sub, aud, exp, iat, nbf, jti, scope, client_id
  + custom claims approved by token profile

DENY AS TOKEN CONTENT:
  password, passwordHash, credentialHash, otp, recoveryCode
  rawAuthenticationRequest, clientSecret, refreshToken, privateKey
```

A **DENY** list helps automated checks, yet **must not be treated as sufficient** because the same secret can appear under a different field name. The fundamental rule is that the token-issuing API has no access to secret data unnecessary for claims.

### 8.3. At the client and resource server

- Send access tokens only to APIs matching the intended audience, preferring the `Authorization: Bearer ...` header; never put tokens in URLs or logs.
- Verify JWT signatures with trusted configured algorithms and keys; or verify opaque tokens via an appropriate introspection mechanism.
- Check `iss`, `aud`, `exp`, `nbf` where applicable, token type, scope, and object-level permissions. **No password is needed** for any of these steps.
- Protect tokens in memory/cookies/secret stores according to architecture. On the web, a Backend-for-Frontend model can hold access/refresh tokens server-side and use session cookies with appropriate `HttpOnly`, `Secure`, and `SameSite` flags plus CSRF/XSS protections.
- When an API returns errors, return only reasonable codes/statuses; never return full tokens, sensitive payloads, or credential values in responses.

### 8.4. Token lifecycle lessons

**Changing a password**, **revoking a refresh token**, **logging out**, and **invalidating an access token** are related operations but **not automatically synonymous**. For example, a self-contained JWT access token may still be accepted by an API until `exp` if the API only verifies signatures and timestamps without a denylist, session version, or revocation status lookup.

Therefore, systems must explicitly specify which sessions and refresh tokens are revoked upon password change or suspected account compromise, and how APIs block unexpired access tokens. **Putting a password in a JWT cannot be fixed merely by shortening `exp`**: an exposed password still requires separate remediation.

## 9. Designing Tests to Prevent Password Leakage into Tokens

Rather than testing only that a token signs successfully, also test **what content is allowed to be issued**.

| Test | Input/scenario | Expected outcome |
| --- | --- | --- |
| Valid login | Valid username and password | Token is issued without password or hash |
| Wrong password | Invalid credential | No token issued; password not logged |
| Password change | User changes password | New token contains neither old nor new password; session/revocation policy applied |
| Entity field added | Entity adds `passwordHash`, `recoveryCode` | Payload does not change beyond approved claims |
| Client injects claims | Client sends unauthorized `scope` or `password` in input | Server does not reflect arbitrary claims/secrets |
| Wrong audience access | Token for `orders-api` calls `billing-api` | API rejects even with valid JWT signature |
| Expired token | `exp` has passed | API rejects; does not ask user to resend password to API |
| Token leak in logs | Error/trace request logs | `Authorization`, token, and password values stripped or masked per policy |
| Refresh token reuse | Rotation already issued a new token | Reuse detected and handled per design |

### 9.1. Automated checks at the issuance layer

Pseudocode example for a contract test:

```java
@Test
void accessTokenMustNotExposeAuthenticationSecrets() {
    LoginRequest request = new LoginRequest(
        "an@example.test",
        "TEST_PASSWORD_NOT_FOR_REAL_USE"
    );

    TokenResponse response = loginService.signIn(request);
    Map<String, Object> claims = verifiedJwtDecoder.decodeAndVerify(
        response.accessToken()
    );

    assertThat(claims).containsKeys("iss", "sub", "aud", "exp");
    assertThat(claims).doesNotContainKeys(
        "password",
        "passwordHash",
        "otp",
        "recoveryCode",
        "clientSecret",
        "refreshToken"
    );
    assertThat(claims.values().toString())
        .doesNotContain("TEST_PASSWORD_NOT_FOR_REAL_USE");
}
```

This code only illustrates the idea and is not a standalone test: `loginService`, `verifiedJwtDecoder`, and assertion frameworks must come from the project. Field-name tests still need to be paired with **allowlist assertions**, because differently named fields can hold the same secret. For opaque tokens, inspect introspection data and token metadata stores instead of trying to "decode" an opaque string.

### 9.2. Manual inspection to understand JWTs

You may decode the payload of a **mock JWT** to inspect claims; decoding does not prove signature validity and does not permit using claims for authorization decisions. **Never paste real tokens into public decoder websites**; use local tools with test data, and always avoid exposing tokens or secrets.

A useful question when reviewing a payload: "If this entire JSON were handed to someone without system access, would credentials, sensitive data, or unnecessary privileges be exposed?" If the answer is yes, revise the claim design.

## 10. Responding When a Token Is Found to Contain a Password

If checks reveal the system issued tokens containing passwords or password hashes, this is a **potential authentication credential exposure incident**. Investigate the blast radius, not just the token-generation code:

1. **Stop further issuance**: fix issuance code to use an allowlist of claims; audit issuance, refresh, web, and mobile login flows.
2. **Scope the exposure**: determine the issuance timeframe, token types, recipients, storage locations, and systems that may have recorded tokens (gateways, APIs, APMs, logs, analytics, backups).
3. **Protect accounts**: evaluate forcing password resets for affected accounts, revoking sessions/refresh tokens, and applying additional verification per incident policy.
4. **Handle issued tokens**: check validity windows and revocation capabilities for access tokens, including self-contained JWTs; consider denylists/session revocation or corresponding emergency measures.
5. **Restrict copies**: tighten access to logs/backups containing tokens, manage deletion or forensic retention per policy; never paste leaked tokens into reports/tickets.
6. **Monitor and verify**: monitor anomalous logins, refresh activity, cross-audience API calls, or privilege changes; add regression tests so the bug cannot recur.

If real passwords were embedded in tokens, **revoking tokens cannot make old passwords safe again**. Handle the passwords themselves along with affected sessions/accounts. If only hashes leaked, assess hash algorithm, cost parameters, and offline cracking feasibility to decide the appropriate response.

## 11. Practice Exercises

### Exercise A — Spot the flaws in the payload

Suppose an authorization server plans to issue a JWT for a reporting API with this payload:

```json
{
  "sub": "user-99",
  "aud": "report-api",
  "role": "analyst",
  "password": "EXAMPLE_NOT_A_REAL_PASSWORD",
  "passwordResetCode": "EXAMPLE_NOT_A_REAL_CODE",
  "exp": 1800000900
}
```

Tasks:

1. Identify the fields that must be removed from the token immediately.
2. Propose a minimal claim structure, adding verification info such as issuer and scope if required by the API contract.
3. Specify what the API must validate beyond the signature before allowing report viewing.
4. Explain why switching this JWT to JWE is still unreasonable.

**Suggested answer:** remove `password` and `passwordResetCode`; specify `iss`, `sub`, `aud`, `exp`, and scope/role per profile; API checks issuer, audience, token type, timestamps, permissions, and resource. JWE does not eliminate secret exposure at the decrypting party.

### Exercise B — Fix the Java design

A token-issuing function accepts `AccountEntity` and uses reflection to put all fields into a JWT. The entity contains `id`, `email`, `passwordHash`, `mfaRecoveryCodes`, and `roles`. Replace it with a token issuer taking `subjectId`, `audience`, and `approvedScopes`. Specify tests needed when `AccountEntity` is extended in the future.

**Passing criteria:** token issuer cannot access hashes or recovery codes via input parameters; payload tests assert only approved claims exist; does not rely on remembering to add `@JsonIgnore` for every new secret.

### Exercise C — Incident scenario

A JWT containing plaintext passwords was written to gateway logs for three days. The token has a 10-minute TTL. Answer:

- Why is a 10-minute TTL **insufficient** to conclude accounts are safe?
- Which locations might still hold copies?
- What changes are needed in code, logs, tokens/sessions, and affected accounts?

**Passing criteria:** recognizes the risk of passwords remaining usable after `exp`, audits logs/backups, stops issuance, remediates passwords and revokes sessions/tokens per policy, and adds regression tests.

## 12. Self-Check Questions

**1. If a JWT is digitally signed, is its payload encrypted and kept secret?** No. Standard signed JWS JWTs only Base64URL-encode the payload; anyone holding the token string can read it.

**2. If we omit the plaintext password, can we put `passwordHash` in the token?** No. Password hashes remain sensitive authentication data, can be attacked, and are unnecessary for APIs.

**3. Does an API need to know the password to verify an access token?** No. APIs use signatures/keys and validated claims or introspection, then enforce scopes and authorization policies.

**4. Should an OIDC ID token contain the password to prove the user logged in?** No. ID tokens record authentication outcomes via claims per OIDC rules, without transferring passwords to clients.

**5. If a JWT is encrypted with JWE, can we put the password inside?** Technically it can carry the data, yet **security design forbids doing so**: decrypting parties still see the password, data copies proliferate, and it provides no authorization benefit.

**6. Does changing a password immediately invalidate previously issued JWTs?** Not by default. Explicit session/refresh-token policies and additional revocation/check mechanisms are required for unexpired JWTs.

**7. What is the most sustainable way to keep `passwordHash` out of JWTs when entities evolve?** Design the token issuer around explicit allowed-claim parameters/DTOs, test the token contract, and never serialize whole entities.

## 13. Pre-Deployment Checklist

- [ ] Passwords are accepted **only** at trusted authentication endpoints over TLS, never in URLs, logs, or telemetry.
- [ ] Account stores hash passwords using suitable algorithms and prevent business services from reading hashes unnecessarily.
- [ ] Token issuers accept only IDs, audiences, and approved permissions; **never full credential objects**.
- [ ] JWT/opaque metadata, access tokens, refresh tokens, and ID tokens **contain no passwords, hashes, OTPs, recovery codes, or client secrets**.
- [ ] JWT payloads contain claims required for verification, without data irrelevant to the recipient.
- [ ] APIs validate issuer, audience, expiration, token type, scope, and resource permissions.
- [ ] Raw tokens never appear in logs, URLs, or analytics tools; tests verify absence of sensitive data.
- [ ] Logout, password changes, refresh token revocation, and access token invalidation have clear policies.
- [ ] Procedures exist to scope impact, stop issuance, revoke tokens, remediate credentials, and monitor if a token is found to contain secrets.

**Rule to remember:** passwords are used to **log in and verify at the authentication boundary**; tokens carry only **the evidence and permissions needed by the recipient**. A well-designed token must remain completely meaningful **without any password or password hash fields**.

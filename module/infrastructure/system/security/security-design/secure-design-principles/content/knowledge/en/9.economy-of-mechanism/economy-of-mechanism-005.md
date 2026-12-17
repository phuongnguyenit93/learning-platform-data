# Avoiding Custom Crypto and Custom Auth

## Learning Objectives

After this lesson, you will be able to:

1. Explain the **economy of mechanism** principle: keep security mechanisms small, understandable, low-state, and verifiable; distinguish **simplicity** from **simplification by dropping controls**.
2. Recognize risk signs when building custom cryptographic algorithms, encryption protocols, login mechanisms, token formats, or session management workflows.
3. Choose solutions based on trusted standards, libraries, and services for cryptography, authentication, authorization, and key management.
4. Design trust boundaries between the application, identity provider, resource server, and data store; ensure **valid authentication does not equal authorization**.
5. Handle errors securely, design negative tests, control configuration/versions, and evaluate alternatives to custom-built mechanisms before implementation.

## 1. Economy of Mechanism: Fewer Mechanisms, Not Less Protection

**Economy of mechanism** is a design principle encouraging protection mechanisms that are **simple, minimal, consistent, and small enough to understand, evaluate, and test**. It does not say every system must have the fewest lines of code or skip security checks for speed.

A mechanism packed with special cases, permission paths, and error-handling branches produces hard-to-predict states. The harder it is to understand behavior, the easier it becomes to introduce authentication bypasses, misuse keys, forget permission checks, or handle exceptions in ways that grant access.

**Example:** a development team wants to protect an API, so they write:

- A function that "encrypts" passwords before storing them in the database.
- A login token built by concatenating email and timestamp.
- A request signature using a hash with a secret key concatenated in an ad-hoc way chosen by the team.
- A custom mechanism for session refresh, token revocation, and inter-service identity exchange.

The system looks small and easy to control at first. Yet the team has just become the designer of **algorithms, protocols, key storage, session lifecycles, identity verification, and error handling**. Each component carries distinct security assumptions and can be exploited when interacting.

Designs following economy of mechanism typically choose a **standardized, well-implemented authentication protocol**, a trusted cryptographic library or service, plus a small, clear business policy layer in the application. This lets engineering focus effort on what is truly domain-specific: *who can do what on which resource*.

> **Key Message:** Do not invent foundational security mechanisms when protocols and libraries evaluated by the security community already exist. Reduce custom-written security code, **while retaining required controls at trust boundaries**.

## 2. Three Distinct Problems: Cryptography, Authentication, and Authorization

Many flaws start by using one technology to solve the wrong problem.

| Problem | Question | Typically Suitable Mechanism | What That Mechanism Does Not Guarantee on Its Own |
| --- | --- | --- | --- |
| **Cryptography** | Is data kept confidential/integral/authentic with appropriate keys? | TLS, AEAD, MAC, digital signatures, KMS, vetted libraries | Does not decide which user may view a document |
| **Authentication (AuthN)** | Who is calling; is the identity proof valid? | Identity provider, OIDC, verified sessions, workload authentication | Does not mean the subject may operate on every resource |
| **Authorization (AuthZ)** | What may an authenticated subject do on a specific resource in a given context? | Policy at the resource server; RBAC/ABAC or suitable permission model | Does not replace identity verification or data encryption |

For example, a JWT with a valid signature only proves the token was verified under **certain trust conditions**. If the token is meant for another service, is expired, or lacks permission to read the requested document, the API must still deny it.

An HTTPS connection protects transport, yet does not mean the request inside is authorized. Data encrypted in a database can still be exposed if the application decrypts and returns it to the wrong user.

### 2.1. Why Is "Custom Crypto" Especially Dangerous?

Cryptography depends on many conditions hard to observe with ordinary tests: randomness sources, nonces/IVs, integrity, key purpose separation, key management, error messages, and resistance to interactive attacks.

An "invented" algorithm can pass every unit test written by the team while hiding fundamental weaknesses. Even when using a strong algorithm like AES, **misusing its mode of operation or key lifecycle** renders the system insecure.

### 2.2. Why Does "Custom Auth" Usually Bloat Beyond Expectations?

Login seems like comparing a password, yet a real system also involves:

- Identity verification and management; email changes, account recovery, multi-device sign-in.
- Step-up authentication for sensitive operations, abuse prevention, and account takeover protection.
- Session lifecycles, cookies, tokens, logout, revocation, and credential rotation.
- Delegation between client, identity provider, and API; handling multiple audiences.
- Tenant isolation, resource authorization, logging, and behavior when the IdP is unavailable.
- Migrating protocol versions, signing keys, libraries, and new policies.

If everything is written in-house, the team must maintain a specialized security system long-term. This is not a one-time initial implementation cost.

## 3. Pragmatic Rule: Reuse Mechanisms, Write Business Policy

This does not mean you can never write **any code** involving cryptography or authentication. Applications still must configure, invoke libraries, verify results, and enforce permissions on specific resources.

Draw the boundary as follows:

| Prefer Reusing | Application Must Still Decide |
| --- | --- |
| Supported TLS stacks; AEAD/signature/MAC libraries | Which data needs protection; which key serves which purpose |
| OS or library cryptographic random number generators | Token length, lifetime, storage location, and usage scope |
| Dedicated password hashing libraries | Registration/password-change policies, brute-force resistance, and account recovery |
| Trusted OIDC/OAuth2 clients and verifiers | Which APIs require login, tenant/document permissions, step-up authentication needs |
| Evaluated IdP or session management platforms | Session lifetime, session-bound data, revocation conditions, and logs |
| KMS/secret managers and workload identity mechanisms | Who may invoke keys, environment/resource bounds, rotation schedules |

Occasionally an organization genuinely needs a new protocol or bespoke integration. Treat that as a **dedicated security research and evaluation effort** with qualified specialists, threat modeling, independent verification, and a maintenance plan—not a utility function knocked out by intuition.

## 4. Trust Diagram: Reducing Custom Logic in the Application

Suppose a web application manages documents for multiple organizations. One architecture is typically easier to verify than having every microservice implement the entire login flow itself:

```mermaid
flowchart LR
    U["User / browser"]
    BFF["Web backend / BFF<br/>session management"]
    IDP["Identity Provider<br/>OIDC, user authentication"]
    API["Document API<br/>per-resource authorization"]
    DB[("Document store<br/>tenant and permission scoped")]
    KMS["KMS / Secret Manager<br/>key and secret management"]
    AUDIT[("Audit store<br/>controlled write access")]

    U -->|"HTTPS + secure session"| BFF
    BFF <-->|"OIDC via supported library"| IDP
    BFF -->|"Verified identity/request"| API
    API -->|"Permission and tenant scope check"| DB
    API -->|"Purpose-scoped key usage"| KMS
    API -.->|"Events without secrets"| AUDIT
```

**Boundaries that must be checked:**

1. **Browser → backend:** client data is untrusted; verify sessions, protect against CSRF when using cookies, validate inputs and sensitive actions.
2. **Backend → IdP:** use protocol libraries in the proper client role; verify flow outcomes and audiences. Never trust an identity value passed in a query string.
3. **Backend → API:** there must be a trusted mechanism for the API to know which user/workload is calling and the context scope; never simply trust an HTTP header that a client could set.
4. **API → data:** check permissions on the **specific object**, binding tenant at the access point; DB credentials should not be a global admin account over all data.
5. **API → KMS:** the API is permitted to use needed keys without automatically having permission to export or delete all keys.
6. **API → audit:** the application account cannot delete the entire audit trail of sensitive operations.

The diagram does not mean IdP and KMS automatically guarantee application security. They are critical security dependencies that must be configured, scoped, monitored, and tested in their **actual post-deployment state**.

## 5. Avoid Building Custom Cryptographic Algorithms or Protocols

### 5.1. High-Risk Custom Patterns

| Custom Idea | Fundamental Problem |
| --- | --- |
| XORing data with a key or shifting characters and calling it "encryption" | Not designed to withstand modern cryptanalysis |
| Concatenating a password hash and timestamp as an encryption key | Key strength depends on predictable data, lacking a proper KDF |
| Encrypting without verifying integrity | Data can be tampered with undetected by the application |
| Reusing a nonce/IV against encryption mode requirements | Can break critical security guarantees |
| Writing a custom signing algorithm instead of using a standard library | Error-prone formatting, encoding, key handling, comparison, or edge cases |
| Using one key for every purpose and every tenant | A single key exposure can compromise broad data and functionality |
| Inventing "lightweight TLS" over plain HTTP | Skips certificate validation, endpoint identity, integrity, or replay protection |

Choosing an algorithm is only **one part** of the design. You must also handle key management, access policy, data transport, decryption errors, metadata, and alternate paths that might expose plaintext.

### 5.2. Choose Primitives Matched to the Goal

| Need | Preferred Approach | Notes |
| --- | --- | --- |
| Client–server or service–service connections | Platform/library-supported TLS with proper endpoint verification | Never disable certificate checks "temporarily to run" |
| Data encryption and integrity checking | AEAD via a trusted library, e.g. AES-GCM or ChaCha20-Poly1305 where appropriate | Follow library requirements for nonces and key management |
| Storing user passwords | Dedicated password hashing algorithms, e.g. Argon2id when supported and properly configured | Password hashing differs from reversible encryption |
| Signing or verifying messages | Standard digital signature/MAC libraries and approved formats | Distinguish signatures, MACs, and plain hashes |
| Issuing secret tokens | Cryptographic RNG, unpredictable tokens protected at rest | Never use Math.random or timestamps as the whole secret |
| Key management and rotation | Appropriate KMS/HSM/secret manager with minimal IAM | Key management services do not replace app-level authorization |

**Important:** AES-GCM or ChaCha20-Poly1305 must be used strictly per provided APIs; nonces must never repeat in ways that violate algorithm guarantees. When multiple processes encrypt concurrently, nonce allocation, ciphertext count limits, key management, and rotation strategies must follow library/provider documentation rather than inventing an unsynchronized local counter.

AEAD provides integrity authentication **for the ciphertext and protected associated data**, not end-user authentication or caller authorization. Those belong to AuthN/AuthZ.

### 5.3. Password Hashing Is Not File Hashing

General-purpose hashes like SHA-256 are useful for content checks in appropriate contexts, yet **must not be used directly to store passwords**. Human passwords typically have low entropy; fast hashes help attackers brute-force vast guesses if the database leaks.

A properly designed password storage mechanism typically:

- Uses a dedicated password hashing library with cost parameters tuned for the environment.
- Uses a unique random salt per password as supported by the library; stores the encoded hash format with verification parameters.
- Never stores plaintext or passwords "encrypted" with a shared key for later decryption.
- Rate-limits failed login attempts, monitors abuse, and protects password change/reset flows.
- Plans rehashing when old algorithms/parameters need upgrades; avoids arbitrarily forcing password resets when a safe migration path exists.

Do not roll your own with `SHA256(password + salt)` or looping SHA-256 an arbitrary number of times and treating it as equivalent to a dedicated password hashing algorithm. If using a pepper as an extra layer, maintain explicit secret management and lifecycle processes; a pepper does not replace a salt and a proper password hashing algorithm.

## 6. Code Pattern: Call Libraries Instead of Building Primitives

The following TypeScript illustrates **responsibility boundaries**, not production-ready copy-paste code. `passwordHasher` wraps a chosen trusted password hashing library configured per organizational policy.

```ts
type PasswordHasher = {
  hash(password: string): Promise<string>;
  verify(storedHash: string, password: string): Promise<boolean>;
  needsRehash(storedHash: string): boolean;
};

async function registerUser(
  email: string,
  password: string,
  passwordHasher: PasswordHasher
): Promise<void> {
  // Prior to this step: validate input and registration/account policy.
  const storedHash = await passwordHasher.hash(password);

  // Store library-returned hash format; never log the password.
  await userRepository.create({
    normalizedEmail: normalizeEmailForLookup(email),
    passwordHash: storedHash
  });
}

async function verifyLoginPassword(
  userId: string,
  candidatePassword: string,
  passwordHasher: PasswordHasher
): Promise<boolean> {
  const user = await userRepository.findById(userId);
  if (!user) return false;

  const valid = await passwordHasher.verify(
    user.passwordHash,
    candidatePassword
  );
  if (!valid) return false;

  if (passwordHasher.needsRehash(user.passwordHash)) {
    const strongerHash = await passwordHasher.hash(candidatePassword);
    await userRepository.updatePasswordHashSafely(
      user.id, user.passwordHash, strongerHash
    );
  }
  return true;
}
```

In a real system, you also need account enumeration protection, rate limiting, concurrency handling on hash updates, proper input normalization, session policies, and account recovery paths. Some libraries handle rehashing natively or offer constant-time comparisons; read the contract and apply it properly.

**Key lesson:** the application decides *when to store/verify passwords* and *business policy*, while correctness of the password hashing primitive should belong to a security-maintained library.

### 6.1. Insecure Code Pattern

```ts
// Fundamentally wrong: fast hash is unsuitable for storing passwords.
function insecurePasswordHash(password: string): string {
  return sha256(password);
}

// Wrong: predictable token when based solely on timestamp and user ID.
function insecureResetToken(userId: string): string {
  return base64Encode(userId + ":" + Date.now());
}
```

`sha256` and `base64Encode` are illustrative function names. **Base64 is representational encoding, not a security control.** A reset token must be generated from a cryptographic RNG, carry an expiration, usage scope, invalidation capability, and controlled storage/verification; never concatenate guessable fields.

## 7. Data Encryption: Let Specialized Services or Libraries Do the Hard Work

An application may need to encrypt stored documents. Reducing custom-built mechanisms means using properly configured storage encryption services or AEAD libraries paired with KMS/secret managers under key management policies.

### 7.1. Architecture-Level Envelope Encryption Example

```mermaid
sequenceDiagram
    participant APP as Document Service
    participant KMS as Key Management Service
    participant ENC as AEAD Library
    participant STORE as Object Store

    APP->>KMS: Request data key material per policy
    KMS-->>APP: Data key and protected copy per KMS API
    APP->>ENC: Encrypt with valid nonce and associated data
    ENC-->>APP: Ciphertext + authentication tag + required metadata
    APP->>STORE: Store ciphertext and required non-secret metadata
    Note over APP,KMS: Key usage permissions scoped by workload and purpose
```

This is a **conceptual flow**: KMS offerings support generating data keys or performing direct encryption across different APIs. Teams must use supported APIs, ciphertext formats, and policies rather than inventing unreviewed envelope formats or key exchange protocols.

Explicitly determine:

- **Plaintext boundary:** where is data decrypted, who may read plaintext, and is temporary data wiped/protected?
- **KMS permissions:** can the service decrypt keys for all tenants or only needed resources?
- **Metadata:** how are algorithm, version, and decryption metadata stored without introducing ambiguity?
- **Integrity:** ciphertext authentication failures must reject using the data, never returning corrupted data or falling back to a weaker decryption path.
- **Rotation:** rotate keys per procedure; test reading legacy data and handling compromised keys.
- **Backup/recovery:** backups, deletion rights, key replicas, and recovery mechanisms must not all sit under one application credential.

Never log plaintext automatically on decryption failure for debugging. And never use encryption to mask authorization flaws: if an API can read plaintext from an encrypted store, it must still verify the recipient's permissions before returning data.

## 8. Avoiding Custom Auth: Choose the Right Protocols and Components

A common choice for **user login** is an identity provider supporting **OpenID Connect (OIDC)** built on OAuth 2.0. For web apps and diverse clients, pick flows and protections matching the client type rather than building custom token-issuing endpoints and inventing how clients trust tokens.

Distinguish:

- **OIDC:** identity layer for user authentication; ID tokens represent an authentication event for the appropriate client.
- **OAuth 2.0:** resource access delegation framework, e.g., a client receiving permission to call an API within granted scopes.
- **Access token:** credential for the resource server to evaluate API call permissions; may be self-contained or opaque, **not necessarily JWT by default**.
- **Session cookie:** one way to maintain browser sessions; requires configuring lifetime, cookie flags, CSRF defense where appropriate, and revocation.

**Never use an ID token as an access token** to authorize API calls. ID tokens are intended for the client (relying party) under OIDC; APIs must verify token types/credentials matching their own **audience**.

### 8.1. Authorization Code Flow and PKCE

Where supported, using Authorization Code Flow with **PKCE** cryptographically binds authorization code exchange per protocol. For public clients (unable to hold a client secret), PKCE is critical; confidential clients can also use PKCE per provider and library guidance.

These steps must be handled by a trusted protocol library:

1. The application initiates login with anti-forgery parameters bound to an appropriate session.
2. The user authenticates with the IdP.
3. The IdP returns an authorization code to a registered redirect URI.
4. The client uses appropriate mechanisms, including PKCE, to exchange the code at the token endpoint.
5. The client verifies results per the OIDC contract, then establishes an appropriate application session.

Never skip verifying `state`, `nonce` (when required by flow), redirect URI, or audience just because "it runs over HTTPS." Never place tokens, authorization codes, or secrets in URLs/logs beyond what the protocol and protections permit.

### 8.2. Login and API Call Flow Pattern

```mermaid
sequenceDiagram
    participant U as Browser
    participant WEB as Web Backend / BFF
    participant IDP as OIDC Provider
    participant API as Resource API

    U->>WEB: Access feature requiring login
    WEB-->>U: Redirect to IdP with standard state/PKCE
    U->>IDP: Authenticate user
    IDP-->>WEB: Authorization code via registered redirect
    WEB->>IDP: Exchange code via library-supported mechanism
    IDP-->>WEB: Appropriate token response
    WEB->>WEB: Verify protocol, create secure session
    WEB-->>U: Protected session cookie
    U->>WEB: Request to read document
    WEB->>API: Request carrying verified identity/delegation
    API->>API: Validate token/session and authorize by document/tenant
    API-->>WEB: Permitted data or denial error
```

This diagram is a **reference architecture**, not a requirement to use a BFF for every application. Mobile, SPA, server-rendered web, service-to-service, and CLI apps have different secret-storage, session, and token characteristics. Choose flows, libraries, and token storage models based on your threat model and IdP documentation.

### 8.3. Do Not Build an "Almost OIDC"

Common mistakes when handling protocols manually include:

- Trusting arbitrary redirects or callback parameters sent by the client.
- Accepting an ID token with another client's `aud` or a token from another issuer.
- Skipping signature/expiration checks because "it came over HTTPS anyway."
- Using an access token on the wrong API, or trusting `scope` without checking actual resources.
- Storing refresh tokens where untrusted scripts can read them without risk evaluation.
- Failing to invalidate sessions on password change, account disablement, or policy-mandated revocation.

Even with an SDK, misconfiguring issuer, audience, redirect URI, token storage, or API permissions still creates vulnerabilities. **Reuse does not eliminate configuration and verification responsibility.**

## 9. Token Verification: Libraries Do the Crypto, APIs Do the Policy

An API receiving an access token must not split JWT strings, base64-decode payloads, and trust contents without verification. **Base64url decoding is not signature verification.**

The following TypeScript is **library-interface pseudocode**; `trustedTokenVerifier.verify` represents a token-verification library/gateway configured for a specific system.

```ts
type VerifiedAccessToken = {
  subject: string;
  issuer: string;
  audience: string[];
  scopes: string[];
  tenantId: string; // Required, derived from verified token context
};

type TokenVerifier = {
  verify(
    token: string,
    expected: { issuer: string; audience: string }
  ): Promise<VerifiedAccessToken>;
};

async function exportDocument(
  rawAccessToken: string,
  documentId: string,
  verifier: TokenVerifier
): Promise<DocumentExport> {
  // Library/verifier checks signature or introspection, expiry,
  // issuer, audience, allowed algorithms, and token conditions.
  const identity = await verifier.verify(rawAccessToken, {
    issuer: "https://idp.example.invalid/",
    audience: "document-api"
  });

  if (!identity.scopes.includes("document:export")) {
    throw new ForbiddenError();
  }

  // tenantId must come from verified context matching policy;
  // never accept from client and treat as trusted.
  const document = await documentRepository.findVisibleToTenant(
    documentId, identity.tenantId
  );
  if (!document) {
    throw new NotFoundError();
  }

  if (!(await documentPolicy.mayExport(identity.subject, document))) {
    throw new ForbiddenError();
  }

  return exportService.exportAuthorized(document);
}
```

**How to read the example:**

1. The verifier handles **proving the token trustworthy** per configured rules: issuer, audience, timestamps, signature/key source, algorithm, or introspection suited to the token type.
2. The application still checks **appropriate scope**, specific document and tenant, export permissions, and object state at operation time.
3. If the IdP, verifier, or key source fails, sensitive operations must not default to `ALLOW`.
4. Define behavior when permissions are revoked while a self-contained token remains unexpired; short TTLs and status/revocation checks suited to risk may be used.
5. Distinguish **trusted issuers** from client-supplied endpoints; never fetch verification keys from arbitrary URLs based on untrusted input.

A JWT library can still be misconfigured if the app permits unexpected algorithms, skips audience verification, or trusts fields lacking protected provenance. Never "rewrite verification" just to bypass a confusing configuration error; fix the policy and use the library's standard API.

## 10. Login Sessions: Fewer "Clever Exceptions" Means Better Security

When using cookie-based web sessions, a design can use strong random session identifiers with server-managed session state. Session cookies must be configured per threat model, for example:

```text
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

This is an **illustrative configuration**, not a real session value. The `__Host-` prefix enforces `Secure`, `Path=/`, and no `Domain` attribute; browsers must support it and the app must set the cookie correctly. `SameSite=Lax` is a supporting layer and **does not fully replace CSRF protection** for all workflows.

Session design also requires:

- Absolute and/or idle timeouts matched to risk level.
- Rotating session identifiers at relevant transitions to mitigate session fixation.
- Effective server-side logout and session revocation where policy requires.
- CSRF defenses on state-changing operations when cookie-based sessions apply; validate Origin and/or CSRF tokens per design.
- Never placing session IDs/access tokens in query strings, analytics, logs, or error messages.
- Configuring cookies and cross-site access accurately for the architecture; never open `SameSite=None` or broad CORS credentials just to patch an integration issue.

A system with sessions "encrypted by a homegrown algorithm" that cannot be revoked, lacks CSRF checks, and carries broad permissions is **not more secure** than a properly configured standard session manager.

## 11. Crypto and Auth Must Be Bounded by Time, Resource, and Privilege

Economy of mechanism does not mean dumping all privileges into one key or API "for simplicity." Mechanisms can be reused, while **policies and scopes remain separate**:

| Asset | Design Prone to Broad Compromise | Scope-Reducing Design |
| --- | --- | --- |
| Access token | One token for all APIs, all tenants, long lifetime | Audience, scope, expiry, and per-resource authorization |
| Encryption key | One master key present in every container | KMS with scoped identities, purposes, and key usage permissions |
| User password | Custom fast hash, no brute-force policy | Proper password hashing library, rate limiting, controlled recovery |
| Admin session | Non-expiring session, permanent admin rights | Strong auth, time-bounded access, auditing, and revocation |
| Service-to-service | One shared secret across all services | Workload identity or managed mechanism with clear audience/scope |
| Signed URL | Link concatenated from user ID + timestamp | Supported signed URL mechanism, narrow scope, TTL, and revocation where needed |
| JWT | Manually parsed and trusted payload | Standard verifier, trusted key source, and resource policy |

Avoid a **single point of total compromise**: one leaked secret must never grant rights to decrypt all data, impersonate any user, edit IAM, and wipe audits. Use multiple targeted, relatively independent, testable layers of defense.

## 12. Commonly Misunderstood Decisions

### 12.1. "With a Standard Library, No Further Review Is Needed"

False. A good library still needs updates, proper configuration, allowed algorithms/versions specified, key protection, and failure-response checks. Know clearly who owns patching, monitoring advisories, and testing version upgrades.

### 12.2. "We Only Wrote a Thin Wrapper, So There Is No Risk"

A thin wrapper helps when it **reduces configuration variance**. Yet if the wrapper handles nonces itself, invents token formats, chooses algorithms, swallows exceptions, or silently grants access, it has become custom-written security protocol code.

A proper wrapper has a small interface, validates inputs, preserves cryptographic verification errors, calls libraries per contract, restricts allowed algorithms/configs, and has negative tests.

### 12.3. "Once Encrypted, Authorization Is Unnecessary"

False. Data may be decrypted in the application or storage service under a valid service account. If the app can access all data and return it to the wrong user, encryption at rest does not stop data disclosure.

### 12.4. "A Valid JWT Signature Means Authorized"

False. A signature is just one condition proving token origin and integrity. You must verify issuer, audience, expiry, and required claims; then evaluate permissions for the **action and resource**. `role` or `tenant_id` fields are not a complete policy for every endpoint.

### 12.5. "Build Auth In-House to Avoid Vendor Lock-In"

Building a custom IdP or protocol does not eliminate dependencies; it shifts all operational and security risk onto the engineering team. If vendor lock-in is a concern, prefer **standard interoperable protocols**, isolate integration adapters, and prepare controlled identity/session migration paths rather than inventing new authentication mechanisms.

### 12.6. "More Custom-Written Layers Make It Safer"

Two layers sharing a flawed secret, logic, or granting mechanism can fail together. Good defense in depth is not parsing the same token three times with three custom functions, but **independent enforcement boundaries**: trusted token verification, resource-server authorization, restricted database privileges, key protection, and auditing.

## 13. Select Security Components with Verifiable Criteria

When choosing a library, IdP, KMS, or session platform, use a matrix instead of picking by star counts or marketing claims:

| Criterion | Verification Questions |
| --- | --- |
| **Security need** | Which exact encryption, authentication, authorization, or session need does it solve? |
| **Protocol compliance** | Does it implement relevant standards and flows suited to the client type? Are there interoperability tests? |
| **Maintenance** | Is the project actively maintained, with timely patches and vulnerability advisories? |
| **Misuse-resistant API** | Does it deny dangerous configs by default, require explicit nonce/issuer/audience, and offer safe high-level primitives? |
| **Key/secret management** | Does it support KMS, rotation, separation of duties, and revocation? |
| **Privilege boundaries** | Does it separate dev, staging, production, workloads, and tenants? |
| **Auditability** | Does it record key actions without leaking tokens or plaintext? |
| **Failure behavior** | How are expired tokens, bad signatures, IdP/KMS outages, or corrupted data safely rejected? |
| **Testability** | Can invalid tokens, cross-tenant access, expiration, and failovers be tested in test environments? |
| **Operations/migration** | Who owns configuration, patching, backups, recovery, and provider-exit plans? |

Avoid depending on an obscure package purely for API convenience. Equally, avoid copying cryptographic algorithm code from a blog post into production when evaluated libraries or services exist.

## 14. Designing Failure Behavior: Protect Instead of Auto-Granting

Security dependencies can lose connectivity, error out, expire, or rotate keys. Decide upfront how the system reacts.

| Scenario | Recommended Response for Sensitive Operations | Mistake to Avoid |
| --- | --- | --- |
| Invalid signature or MAC | Deny; do not use data/token | Skipping verification when token "looks valid" |
| Wrong issuer, audience, or expired token | Deny | Reading payload anyway and trusting `sub` or `role` |
| IdP unreachable during fresh login | Never synthesize an authenticated session from client data | Enabling "skip login mode" |
| API cannot verify permission | Do not authorize sensitive action | `catch { return true; }` |
| KMS cannot decrypt | Return controlled error; emit no plaintext or fake ciphertext | Falling back to unencrypted storage |
| AEAD ciphertext authentication fails | Do not use plaintext from invalid message | Ignoring authentication tag to read anyway |
| Token revoked while cache holds `ALLOW` | Enforce designed freshness/revocation policy | Extending cache unconditionally |
| TLS certificate fails validation | Refuse connection to sensitive endpoint | Disabling cert verification in production |
| Signing key rotated | Fetch and verify keys from trusted source per procedure | Accepting keys pointed to by arbitrary token URLs |
| Disallowed algorithm config encountered | Reject config or token | Letting untrusted input choose verification algorithm |

**Fail securely** does not require halting the entire system. For example, if the IdP fails, the system can still serve public resources or requests holding valid existing session state per policy. What must never happen is turning **absent authentication/authorization evidence** into **new permissions**.

## 15. Testing Cryptographic and AuthN/AuthZ Boundaries

A "login succeeds with the right password" test does not prove security. Test **denial conditions** and cross-layer interactions.

### 15.1. Test Matrix

| Group | Scenario | Expected Outcome |
| --- | --- | --- |
| Password hashing | Registration, valid/invalid verify, hash param upgrade | No plaintext stored; valid password accepted, invalid denied |
| Password reset | Guessable, expired, reused token, password change | Token unpredictable, expires, cannot be reused against policy |
| OIDC callback | Bad `state`, bad `nonce` when required, invalid redirect | Login/callback rejected |
| Token | Bad signature, wrong issuer/audience, expired, wrong token type | Rejected at the right resource server |
| Authorization | User A uses valid token to read tenant B's document | Denied, no data leaked |
| Session | Logout, session fixation, CSRF, expiration, and role change | Old sessions invalidated per policy; unauthorized actions blocked |
| Encryption | Tamper with ciphertext/tag/associated data | Authenticated decryption fails, no plaintext returned |
| Key rotation | Rotate keys per procedure, read data needing legacy version support | Proper recovery within policy scope; no arbitrary key unlocking |
| Dependency failure | IdP/KMS/verifier unavailable | Grants no extra permissions and exports no unverified data |
| Config drift | Debug auth, verify flag, or token audience altered in deployment | Policy and runtime checks detect/block |
| Logging | Failed login, invalid token, decryption failure | Appropriate audit events emitted; no tokens, passwords, or keys leaked |

### 15.2. Verify Directly at Trust Boundaries

Do not unit-test `verifyPassword` or `verifyToken` alone. Integration-test through to the enforcement point:

1. Send a valid token for **the right API** requesting a document in another tenant.
2. Send a token with a valid signature whose **audience belongs to a different API**.
3. Send a valid token right after the user's permissions are revoked.
4. Send a request missing a token while the IdP/verifier is failing.
5. Modify ciphertext or associated metadata in the data store and request decryption.
6. Verify the API returns no sensitive data, logs hold no secrets, and errors are classified properly.

Testing only that a library "does not throw" risks missing business logic flaws: a valid token **used for the wrong purpose**.

## 16. End-to-End Scenario: Replacing a Legacy Custom Auth System

A document management platform has these traits:

```text
Custom login:
- Passwords stored as SHA256(password).
- Session token = Base64(userId + ":" + timestamp).
- API reads userId from token without verifying full proof.
- "admin" role taken from request body on a legacy endpoint.

Custom crypto:
- Documents "encrypted" by XORing with one shared key.
- Key lives in environment variables of every API and worker.
- When decryption fails, API tries returning an unencrypted file from temp dir.

Deployment:
- Debug authentication can be turned on via environment variable.
- Same service account can read all tenants and edit access policies.
```

### 16.1. Risk Analysis

| Issue | Why Dangerous? | Replacement Design Direction |
| --- | --- | --- |
| Direct SHA-256 password hashing | Fast hashing makes offline cracking of leaked passwords easy | Dedicated password hashing library; migration plan |
| Session token concatenates userId and timestamp | Predictable data; lacks full authentication guarantees | Standard IdP/session manager or managed strong random tokens |
| Trusting `role` from request body | Client asserts own privileges | Derive verified identity; authorize at resource server |
| XORing data with shared key | Not an evaluated secure encryption mechanism | Use supported encryption and proper key management |
| One key across all workers | Compromising one workload exposes all data | Scope key usage permissions and separate identities |
| Plaintext fallback | Turns cryptographic failures into data exposure | Deny access/decryption when verification fails |
| Debug auth via env var | One override can disable all login controls | Remove bypass paths in real-data environments; verify configs |

### 16.2. Phased Replacement Plan

Never rip out legacy mechanisms abruptly without planning for existing data, sessions, and users. A controlled migration plan can include:

**Step 1 — Inventory and reduce immediate exposure.** Identify endpoints and clients still using custom auth/crypto, data encrypted in legacy formats, where keys reside, and bypass paths. Disable plaintext fallbacks and restrict overly broad credentials using a tested safe approach.

**Step 2 — Establish the new baseline.** Select the IdP, flows, and verification libraries; define resource permissions, session model, encryption/password hashing algorithms, KMS, and key policies. Document boundaries and owners.

**Step 3 — Controlled parallel rollout.** New flows must use standard mechanisms. For legacy password hashes, if a safe verification path exists during transition, **rehash upon successful login**; cases that cannot safely migrate require password resets. Never downgrade new flows to maintain compatibility indefinitely.

**Step 4 — Migrate encrypted data.** Assess readability of old data, existing keys, unassured integrity, and re-encryption using supported mechanisms. Maintain protected backups, read/write verification, scoped migration privileges, and handling for corrupted or missing records.

**Step 5 — Cut over traffic and revoke.** Gradually shorten support windows for legacy tokens/sessions, revoke old keys and bypass paths once migrated, disable legacy endpoints, and remove transition logic upon completion.

**Step 6 — Verify post-migration.** Test cross-tenant permissions, wrong-issuer tokens, CSRF, password resets, decryption failures, rotation, backup access, and runtime configuration checks. Document residual risk if legacy data or clients remain.

**Note:** if the old encryption format lacked integrity protection, legacy data cannot automatically be proven untampered. Migration must treat input data as untrusted, run business checks, and quarantine suspicious records.

## 17. Writing an Architecture Decision Record (ADR)

```text
ADR-036: Do Not Maintain Custom Crypto/Custom Login for Document Platform

Context:
- Platform processes private documents across multiple tenants.
- Custom login and encryption are hard to evaluate and lack clear
  patching, key/session management processes.
- Compromise of one token or key could expose broad data.

Decision:
- Use IdP and supported OIDC/OAuth2 flows matched to client types.
- Use token/session verification libraries configured with issuer,
  audience, expiration, and revocation mechanisms per requirements.
- API continues resource/tenant authorization; never trust client roles.
- Use vetted library/managed encryption and KMS per approved policy;
  do not invent custom algorithms, modes, or encryption protocols.
- Store passwords using dedicated password hashing; migrate legacy
  hashes under controlled transition.
- All sensitive operations fail-secure when unverifiable.
- Protect secrets, logs, backups, service privileges, and deploy paths.

Rejected Alternative:
- Continue maintaining custom login and custom XOR encryption to save cost.

Rationale:
- Security cost and risk of custom mechanisms are high, while proving
  safety across long-term changes is difficult.

Trade-offs:
- Dependency on IdP, KMS, libraries, and key/session management.
- Requires migration plan for existing users, data, and legacy clients.

Verification:
- Tokens with wrong issuer/audience/expiry or missing permissions rejected.
- No paths remain using self-assembled tokens or auth bypasses.
- Encryption/decryption detects tampered ciphertext or metadata.
- Workers cannot use keys or read tenants outside their task scope.
- Login, password reset, logout, revocation, key rotation, and data
  recovery tested.

Residual Risk:
- IdP/KMS configuration, admin privileges, and library supply chain can
  still be compromised; requires defense in depth, monitoring, and patching.
```

An ADR explains **why not to build custom mechanisms**, yet must accompany threat modeling, actual configuration evidence, and testing. Simply naming a popular technology never suffices as solving all risks.

## 18. Exercise: Reviewing a "DIY for Speed" Proposal

### Prompt

A development team builds a multi-organization invoice download API. During design review, they propose:

1. Use `SHA256(password + companyId)` to store passwords because "it has a salt."
2. After login, issue `Base64(userId + expiry)` as the token; the API simply decodes it and checks `expiry`.
3. Let clients send `tenantId` and `role` in requests to simplify authorization.
4. Use a single key for token signing, invoice encryption, and webhook verification.
5. If the decryption library returns an error, the API tries reading an unencrypted copy of the invoice in storage.
6. Allow disabling token verification via `SKIP_AUTH_CHECK` environment variable in production for incident support.
7. When the IdP disconnects, allow invoice export requests because "the service must stay available."

**Tasks:**

1. Classify each proposal as a flaw in **cryptography**, **authentication**, **authorization**, **secure defaults**, or **error handling**; a proposal may violate multiple categories.
2. Identify at least three trust boundaries being crossed or left unenforced.
3. Propose an alternative architecture using standardized/supported mechanisms while keeping dedicated authorization per invoice and tenant.
4. Design responses when the IdP/KMS fails so non-sensitive features can continue without opening extra data export permissions.
5. Write at least five negative tests: forged token, wrong-audience token, wrong tenant, expired permission, tampered decryption, or dependency failure.
6. Outline a phased migration plan that preserves valid invoice downloads while removing legacy mechanisms and overly broad permissions.

### Reference Comparison

- Passwords require a dedicated password hashing library; `companyId` does not substitute for a random salt and proper KDF.
- Base64 provides no authenticity; tokens must be issued and verified through a trusted mechanism with lifecycle, scope, and revocation.
- Client-supplied `tenantId`/`role` are untrusted inputs; the API must use verified identity and check permissions on the invoice.
- One key for multiple purposes widens compromise blast radius; key management must separate permissions and purposes.
- Failure to decrypt signals rejection or incident handling, **never a reason to serve plaintext**.
- Never leave a `SKIP_AUTH_CHECK` path toggleable for production data; deployment and configuration controls must block it.
- When the IdP fails, invoice export requests lacking valid evidence must be denied; only capabilities still meeting safety conditions may proceed.

## 19. Pre-Deployment Review Checklist

- [ ] Clearly separated needs for cryptography, authentication, authorization, and session management.
- [ ] No custom-invented encryption algorithms, signatures, MACs, password hashing, or key exchange.
- [ ] Selected supported libraries/protocols with active maintenance owners and patching plans.
- [ ] Cryptographic APIs used for intended purposes with nonces/IVs and keys per library contract.
- [ ] No fast hashes used directly to store passwords; brute-force and account recovery policies exist.
- [ ] No Base64, timestamps, or Math.random used as secret authentication proof.
- [ ] OIDC/OAuth2 flows matched to client type; state/PKCE/nonce/redirects verified per protocol.
- [ ] ID tokens never used as API access tokens; proper token types and audiences verified.
- [ ] Resource server verifies issuer, audience, expiry, signature/source, and required conditions.
- [ ] Separate authorization checks action, resource, and tenant rather than stopping at a valid token.
- [ ] Sessions and cookies configured securely; CSRF, logout, rotation, and revocation strategies exist.
- [ ] KMS/secret manager permissions scoped by workload, purpose, and environment.
- [ ] No passwords, tokens, keys, or sensitive plaintext written to logs/debug output.
- [ ] When IdP, verifier, KMS, or crypto libraries fail, sensitive operations **never auto-grant access**.
- [ ] No "debug bypass" paths can be enabled uncontrollably against production data.
- [ ] Negative tests cover data boundaries and post-deployment configuration drift.
- [ ] If legacy mechanisms remain, a migration, revocation, and removal plan with evidence exists.
- [ ] Architectural decisions, trade-offs, shared dependencies, and residual risks are documented.

## 20. Self-Assessment Questions

1. How does economy of mechanism differ from cutting security controls to reduce lines of code?
2. Why do data encryption and user authentication not replace resource-level authorization?
3. Why is building a custom token from Base64 and a timestamp insecure even when the API uses HTTPS?
4. How does hashing a password differ from hashing a downloaded file to detect tampering?
5. Why can a trusted JWT library still be misused if audience or issuer is misconfigured?
6. How do OAuth 2.0, OIDC, ID tokens, and access tokens differ by purpose?
7. Why should one key not be used for data encryption, token signing, and webhook verification?
8. When KMS or IdP loses connectivity, how do you preserve secure defaults while limiting impact on non-sensitive functions?
9. When migrating from custom auth to an IdP, which parts of the application must still be designed and tested in-house?
10. How do you prove an encryption layer or authentication middleware is enforced at the **right trust boundary**?

**Takeaway:** **Avoiding custom crypto and custom auth applies economy of mechanism: reduce hard-to-evaluate custom security mechanisms, adopt supported primitives and protocols, and focus on designing business policies at trust boundaries.** Security does not come from naming a strong algorithm or using a popular IdP; it comes from proper configuration, least privilege, default deny, defense in depth, key/session management, and test evidence covering failure scenarios before deployment.

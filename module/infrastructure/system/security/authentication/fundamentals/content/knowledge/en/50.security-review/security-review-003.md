# Protocol review

## 1. What is a protocol review?

**Protocol review** is the systematic analysis of how parties exchange messages to authenticate identities, establish sessions, issue credentials, or authorize access. A review examines design, message ordering, signed/encrypted data, claim validation, error handling, and system behavior during failures.

A protocol can use strong cryptographic algorithms and still be insecure if parties validate the wrong context. For example, a valid JWT signature is insufficient if the resource server fails to check the audience; an authorization code protected by TLS can still be stolen if the redirect URI or PKCE is not properly bound; an SSO assertion with a valid signature can still be replayed if expiry and usage state are not checked.

A protocol review seeks answers to the following questions:

- Are participating parties properly authenticated?
- Who does each party trust, and based on what evidence?
- Are messages bound to the right session, user, client, resource, and purpose?
- Can an attacker tamper with, replay, swap, delay, or redirect messages into another flow?
- Is there a downgrade path to a weaker method?
- Do errors or indeterminate states leak information or grant unintended privileges?

In the SECURITY_AUTHENTICATION_FUNDAMENTALS module, protocol review helps learners connect credentials, MFA, passkeys, federation, tokens, sessions, and account recovery into a unified security assessment workflow. The review must examine the entire flow and trust boundaries, rather than merely reading algorithm names or confirming an endpoint returns a token.

## 2. When is a protocol review needed?

A review should be performed when:

- Designing a login flow or changing how sessions are issued.
- Integrating a new IdP, identity broker, social login, or enterprise federation.
- Adding an OAuth client, API resource server, token exchange, or delegated access.
- Changing signing keys, algorithms, issuers, audiences, certificates, or trust metadata.
- Adding passkey/WebAuthn, MFA factors, recovery methods, or step-up authentication.
- Modifying redirect URIs, callbacks, deep links, device authorization, or logout flows.
- Switching from opaque tokens to JWTs or vice versa.
- Adding service-to-service authentication or propagating user context through message queues.
- Changing how timeouts, retries, revocation, session expiry, or key rotation are handled.
- Investigating an incident involving token replay, account takeover, or federation.

Review as early as possible, before the protocol becomes a contract depended upon by many clients and services. Changing a protocol after release can affect compatibility, key lifecycles, active sessions, and audit data.

## 3. Defining Scope and Security Objectives

Before reading the message flow, determine what the protocol is expected to protect. A protocol might satisfy authentication without satisfying authorization or account linking.

| Security Objective | Review Question |
| --- | --- |
| Authentication | Does the receiver verify the principal and authentication proof? |
| Integrity | Can an attacker modify messages, claims, or parameters undetected? |
| Confidentiality | Are credentials, tokens, assertions, or sensitive data exposed in transit or logs? |
| Freshness | Do messages have expiration, nonces, counters, or anti-replay state? |
| Audience restriction | Are credentials/assertions usable only by the intended client/resource? |
| Session binding | Is the authentication result bound to the right browser/device/session transaction? |
| Authorization | Do granted permissions match the subject, actor, tenant, resource, and action? |
| Availability | Can an attacker exhaust resources or lock out accounts by abusing the protocol? |
| Privacy | Do messages expose identifiers, factors, tenants, or behavior beyond necessity? |
| Auditability | Can we reconstruct who authenticated, who received privileges, and what actions occurred? |

The review scope should state the protocol version, client types, servers/resources, environments, primary flows, error flows, and fallback methods. Do not review only the happy path.

## 4. Enumerating Actors, Assets, and Trust Boundaries

### 4.1. Actors

Depending on the protocol, actors may include:

- End user.
- Browser, mobile app, or desktop client.
- Relying Party (RP) or OAuth client.
- Identity Provider (IdP) or Authorization Server (AS).
- Resource Server/API.
- Identity broker or federation gateway.
- MFA provider, authenticator, or device.
- Session/token store.
- Help desk or recovery operator.
- Intermediary service/workload.

For each actor, document who controls it, how it could be compromised, and what evidence other actors rely on to trust it.

### 4.2. Assets

Assets that typically need protection:

- Passwords, passkey private keys, TOTP seeds, and recovery codes.
- Authorization codes, access tokens, refresh tokens, ID Tokens, and session cookies.
- Signing keys, encryption keys, client secrets, and certificate private keys.
- User identifiers, tenant memberships, roles, and account recovery channels.
- Federation metadata, issuer configurations, redirect URIs, and JWKS.
- Authentication events, session records, audit logs, and policy decisions.

### 4.3. Trust Boundaries

A trust boundary is where data or privilege crosses from one control domain to another. Examples:

- Browser to application server.
- Application to IdP.
- IdP to relying party via federation assertion.
- Backend service to resource server.
- Public network to private service network.
- Production workload to secret manager.
- Human support process to account recovery system.

Each boundary needs defined mechanisms for authentication, integrity, confidentiality, audience, authorization, and logging. Never assume two services in the same VPC, cluster, or tenant can trust each other by default.

## 5. Modeling the Message Flow

Write out the protocol as ordered steps. For each message, record:

- Sender and receiver.
- Transport/channel.
- Fields and claims.
- Origin/generator of each value.
- Which fields are signed, MACed, encrypted, or bound to TLS.
- What the receiver checks before performing side effects.
- State created, consumed, or deleted.
- Timeouts, retries, and outcomes when responses are lost.

For example, a login flow should not simply say “user logs in, receives token.” It must show the browser creating the authorization request, the client generating state/nonce/PKCE verifier, the IdP authenticating the user, the callback carrying the code, the client exchanging the code, and then validating tokens and creating a session.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant C as OAuth Client
    participant AS as Authorization Server
    participant API as Resource Server
    U->>B: Initiate login
    B->>C: Open login
    C->>C: Generate state, nonce, PKCE verifier
    C->>B: Redirect authorization request + challenge
    B->>AS: Authorization request
    AS->>U: Authenticate user and consent if required
    U->>AS: Complete authentication
    AS-->>B: Redirect callback + authorization code + state
    B->>C: Send callback
    C->>C: Validate state
    C->>AS: Token request + code + PKCE verifier
    AS->>AS: Validate code, client, redirect URI, and PKCE
    AS-->>C: Token response
    C->>C: Verify ID Token per OIDC if requested
    C->>B: Create secure session
    C->>API: Access token intended for API
    API->>API: Verify token and authorization
~~~

This diagram is a conceptual example of the Authorization Code Flow. Request/response details must conform to the actual standard profile and version; do not substitute a conceptual diagram for the protocol specification.

## 6. Inspecting Cryptographic Design

A review must identify exact primitives and their usage, rather than merely noting “uses encryption.”

### 6.1. Signatures and MACs

Verify:

- Are algorithms on an allowlist and still recommended?
- Are keys scoped to the right purpose, issuer, and trust domain?
- Is key ID checked against a trusted metadata source?
- Is there protection against algorithm confusion or acceptance of insecure algorithms?
- Are canonicalization/serialization consistent between signer and verifier?
- Does the receiver verify all parts of the data requiring protection?
- Are key rotation, overlap, compromise, and revocation handled?

For JWTs, do not trust claims before verifying the signature or corresponding protection mechanism. Do not fetch arbitrary key URLs from the token header. Do not accept the `none` algorithm or blindly trust the algorithm requested by the token.

### 6.2. Encryption and Key Agreement

If the protocol requires confidentiality:

- Use properly configured TLS for transport.
- Verify hostname/server identity and certificate chain.
- Choose standardized AEAD or encryption profiles when message-level protection is needed.
- Do not invent custom cipher suites or key derivations.
- Check nonce/IV uniqueness per algorithm requirements.
- Protect private keys and secrets in an appropriate KMS/HSM/secret manager.

TLS protects a single hop. If a message traverses a proxy, queue, or broker and is then stored, assess whether transport encryption suffices or message-level protection is needed.

### 6.3. Randomness and Entropy

State, nonce, PKCE verifier, authorization code, session ID, and recovery tokens must be generated with a cryptographically secure random generator with adequate entropy. Do not use timestamps, sequential IDs, usernames, or insecure PRNGs for secrets.

The review must check length, uniqueness, scope, expiry, and verifier storage. A random nonce that is not verified at the receiver provides no replay protection.

## 7. Freshness, Replay, and Message Binding

Replay occurs when an attacker captures a valid message and re-sends it to reuse verified privileges or state.

Common mechanisms:

- Single-use nonces or state tracking.
- Timestamps/expiry with bounded clock skew.
- Sequence numbers/counters.
- Challenge-response.
- One-time authorization codes or recovery codes.
- Request signatures binding method, URI, body hash, and timestamp.
- Token sender-constraining or channel binding per profile.

The review must ask:

1. Is the message bound to the specific protocol transaction?
2. Is the nonce/state checked and consumed atomically?
3. Is the time window short enough?
4. Can a message be reused at another endpoint, client, tenant, or resource?
5. If two identical requests arrive concurrently, can both be accepted?
6. Can a retry after timeout repeat side effects?

Checking only a timestamp does not prevent replay if the message can be re-sent multiple times within its validity window. For one-time tokens, the server must track consumption state or an equivalent mechanism.

## 8. Audience, Issuer, Subject, and Actor

Credentials or tokens must be bound to the right origin and destination:

- **Issuer (`iss`):** who issued the assertion/token?
- **Audience (`aud`):** which party is authorized to receive and use it?
- **Subject (`sub`):** which principal does the token/assertion represent?
- **Actor/client:** which application or service is acting?
- **Tenant:** within which organizational scope is the principal operating?
- **Scope/authorization details:** which permissions are granted?

A valid signature does not guarantee the token is meant for the current service. The resource server must validate exact audience, configured issuer, token type, expiry, and required claims per profile.

Do not use an ID Token in place of an access token when calling APIs. An ID Token is for the client to verify an authentication event; an access token is for the resource server per OAuth.

In federation, the subject must be interpreted within the issuer's namespace. Do not link two accounts solely because their email or display name matches without secure verification and account-linking procedures.

## 9. Reviewing OAuth and OpenID Connect

When reviewing OAuth/OIDC, clearly identify the client type, grant/response type, resource, redirect URI, and threat model. Key checkpoints:

### 9.1. Authorization Code Flow and PKCE

- Use the Authorization Code Flow for interactive applications per current profiles.
- Use PKCE, especially for public clients; ensure the verifier has sufficient entropy and stays secret within the transaction.
- Authorization codes must be short-lived, single-use, and bound to the client/redirect URI.
- Validate redirect URIs against exact registered values; avoid broad wildcards or open redirects.
- Use TLS for authorization and token endpoints.
- Client secrets must not be treated as confidential in native apps or SPA public clients.

### 9.2. State, Nonce, and CSRF

- State binds the callback to the client-initiated transaction and prevents login CSRF.
- Nonce binds the ID Token to the authentication request in OIDC.
- Compare returned values against stored values, matching browser/session and within expiry.
- Do not accept callbacks missing state when required by the profile.
- Do not reuse transaction state across multiple tabs or user sessions without explicit design.

PKCE, state, and nonce address related risks but do not replace one another. The review must verify each mechanism is generated, transmitted, and validated in the proper place.

### 9.3. Redirect URIs and Mix-Up

Check:

- Redirect URI matches the registered URI exactly.
- Open redirects leading codes/tokens to external domains are prevented.
- The client accurately distinguishes issuers when supporting multiple IdPs.
- Callbacks are bound to the issuer/authorization server selected in the transaction.
- Issuer identifiers in responses are verified per supported profiles.
- Ambiguous callbacks do not allow a response from IdP A to be processed as a response from IdP B.

Authorization server mix-up can trick a client into sending codes or credentials to the wrong endpoint. Multi-issuer clients must store the issuer in the transaction and verify it upon callback.

### 9.4. Token Validation

For ID Tokens, validate at minimum per the OIDC profile:

- Signature and algorithm.
- Issuer matching the selected issuer.
- Audience containing the expected client ID, and handle authorized party (`azp`) when required.
- Expiry, issued-at, and time claims.
- Nonce if a nonce was sent in the request.
- Authentication time, assurance class, and authentication methods if policy requires an assurance level or freshness.

For access tokens, the resource server validates issuer, audience, expiry, token type/profile, scope, and sender constraint if applicable. Do not assume every access token is a JWT or every JWT is an access token.

## 10. Reviewing SAML and Federation Assertions

For SAML, a review must check:

- Signatures are verified with keys from validated metadata/trust configurations.
- The signature covers the exact assertion/response consumed by the application.
- Issuer, destination, recipient, and audience restrictions match the SP/IdP.
- Not-before and not-on-or-after are checked with bounded clock skew.
- `InResponseTo` matches the pending `AuthnRequest` in SP-initiated flows.
- Subject confirmation data is checked for correct binding and recipient.
- Assertion ID or response ID has replay protection within its validity window.
- XML parser is hardened, external entities are disabled, and XML signature wrapping is prevented.
- `RelayState` cannot become an open redirect or carry sensitive data.

Do not verify a signature on one XML node and then read claims from another node. Ensure the exact assertion used by the application is the object whose signature and bindings were verified.

For all federation protocols, metadata, signing keys, certificate expiry, rotation, and trust establishment are part of the security review.

## 11. Passkey and WebAuthn Protocol Review

When reviewing WebAuthn/passkeys, inspect both registration and authentication ceremonies.

### 11.1. Registration

- Server generates challenge via CSPRNG and binds it to the transaction.
- Client data type matches the ceremony type.
- Challenge matches and has not been used.
- Origin matches the allowlist.
- RP ID hash and RP ID match appropriately.
- Attestation is verified per policy; do not require strong attestation if you have no need or capability to manage trust chains.
- User presence/user verification are checked per policy.
- Credential public key, credential ID, and required metadata are stored securely.
- Credential is bound to the right account after user verification.

### 11.2. Authentication

- Fresh, random challenge with expiry and one-time use.
- Verify origin, RP ID hash, and ceremony type.
- Verify the assertion signature using the registered public key.
- Verify user handle/credential association and account mapping.
- Enforce user verification requirements per assurance policy.
- Check signature counters or clone signals in a way compatible with synced authenticators/passkeys; do not treat counters as sole proof across all authenticator types.
- Do not allow credentials from another RP to be used merely because the signature is valid.

The review must also examine account recovery and factor replacement. Secure passkeys cannot protect an account if an attacker can add a new passkey via a weak help desk or easily compromised recovery channel.

## 12. MFA Protocols and Factor Binding

MFA must ensure factors are bound to the right user, transaction, and purpose:

- TOTP seeds are provisioned over secure channels and displayed only under controlled flows.
- OTPs have expiry, attempt limits, and replay protection.
- Push approvals show transaction context, number matching, or explicit confirmation.
- WebAuthn challenges are bound to origin/RP ID and transaction.
- Recovery codes have high entropy, secure verifier storage, and single-use semantics.
- Factor enrollment/removal requires re-authentication and audit logging.
- Fallbacks must not downgrade assurance beyond policy.

Do not treat “two steps” as automatically strong MFA. Two factors may rely on the same secret or both be phishable within a single transaction. The review must analyze the independence and relay resistance of each factor.

## 13. Sessions, Cookies, and Logout Protocols

After authentication completes, applications typically create a session. The review must check:

- Is the session identifier sufficiently random and rotated after login/step-up?
- Is the session stored server-side or self-contained; how does revocation work?
- Do cookies have appropriate `Secure`, `HttpOnly`, `SameSite`, and `Path`/`Domain` attributes?
- Is CSRF protection appropriate for cookie-based sessions?
- Are idle timeouts and absolute lifetimes clear?
- Is the session bound to account state, assurance, and device/risk policy when needed?
- Does logout revoke the server-side session or token family?
- Do concurrent sessions, password changes, factor resets, and account disables have revocation policies?

Clearing cookies in the browser does not mean the server-side session is revoked. For self-contained JWTs, tokens may remain valid until expiry if resource servers do not check revocation/version.

## 14. Error Handling, Privacy, and Downgrades

A protocol review must inspect responses across all branches:

- Invalid credential.
- Unknown account.
- Expired/replayed code or assertion.
- Invalid issuer/audience/signature.
- MFA timeout, denial, or provider unavailable.
- Invalid recovery request.
- Rate limits, overload, and dependency failures.
- Consent denied or client misconfiguration.

Public responses should not reveal account existence, registered factors, lock status, or sensitive internal reasons. However, maintain standard protocol semantics and distinguish transient errors from credential errors when safe to do so.

Check for downgrades:

- Can MFA be bypassed by selecting a weak fallback?
- Is there a legacy endpoint still accepting password-only login?
- Can a client request weaker algorithms or broader token audiences?
- Can an old session be reused after a step-up fails?
- Can a weaker IdP be chosen instead of a stronger issuer?
- Can recovery bypass assurance required by normal login?

Do not automatically fall back to weaker methods just to boost success rates or availability. Fallbacks require explicit policy, scope, approval, and audit logging.

## 15. Authorization and Confused Deputy

An authentication protocol may issue a valid token, yet downstream services can still misuse privileges.

The review must verify:

- Are requested scopes and resources minimal?
- Is the audience narrowed per API/resource?
- Are subject and actor distinguished during delegation?
- Are tenant/resource IDs bound to the verified principal?
- Can token exchange escalate privileges beyond policy?
- Does an intermediary service use a broad-privilege credential to act beyond the caller's authorization?
- Does the resource server independently check ownership, relationships, and resource state?

Do not trust `X-User-Id`, `X-Role`, `X-Tenant-Id`, or trace headers sent by clients. If internal identity context is used, the gateway must strip external headers, authenticate the caller, and construct a fresh context over a trusted channel.

## 16. Key Lifecycle and Protocol Versioning

A protocol can be secure at deployment yet become insecure when keys or metadata change:

- Do signing/encryption keys have clear owners, purposes, and algorithms?
- Are keys stored in an appropriate KMS/HSM or secret manager?
- Does rotation allow sufficient overlap for still-valid tokens/assertions?
- Is there an emergency revocation process upon key compromise?
- Do JWKS/metadata refreshes have timeouts, cache TTLs, and issuer allowlists?
- Is certificate expiry monitored ahead of expiration?
- Does protocol versioning provide a mechanism to deprecate weak versions?
- Do clients/servers handle unknown critical parameters safely?
- Does backward compatibility inadvertently re-enable legacy flows?

Version negotiation is prone to downgrades. If clients and servers support multiple versions, define minimum versions, permitted algorithms, and how weak versions are rejected. Do not let an attacker alter negotiation messages to force parties onto an older profile.

## 17. Failure Modes, Retries, and Idempotency

An authentication flow can time out after the server has already consumed a code, issued a token, or created a session. The review must distinguish:

- Request never reached the server.
- Server has not processed it yet.
- Server processed it, but the response was lost.
- Server returned the response, but the client did not receive it.
- Revocation event was emitted, but some consumers have not processed it yet.

Check:

- Timeouts and deadlines for each dependency.
- Bounded retries with backoff and jitter.
- Are authorization codes, OTPs, and recovery codes atomically single-use?
- Does session/token creation have idempotency or transaction state?
- Are revocation timeouts confirmed via state checks or reconciliation?
- Are JWKS/cache stale windows bounded without accepting unverified keys?
- Can dependency failures cause an unintended fail-open state?

Do not treat a timeout as an invalid credential or as success. Do not infinitely retry an operation with side effects. Never use a dependency outage as an excuse to skip authentication, MFA, or authorization.

## 18. Logging, Privacy, and Evidence

The protocol must generate enough data for investigation without turning logs into a credential store:

- Log request/correlation ID, issuer, client, resource, tenant, and outcome per policy.
- Log authentication method, assurance, factor events, and session/token references.
- Log decisions, actor, subject, and target resources for privileged actions.
- Log key ID or token ID references when needed; never log token values.
- Never log passwords, OTPs, recovery codes, authorization codes, refresh tokens, cookies, or private keys.
- Minimize personal data and pseudonymize identifiers where feasible.
- Protect log integrity, access control, retention, and time synchronization.
- Keep detailed error information in internal audits; use appropriate messages in public responses.

The review should also establish who can read logs, who can modify retention, and whether an admin can erase traces of their own actions.

## 19. Protocol Review Execution Process

A practical review can follow these steps:

1. **Lock scope:** define protocol, version, clients, issuers, resources, deployment, and flows to review.
2. **Collect artifacts:** specifications, sequence diagrams, sanitized sample requests/responses, configurations, threat models, and error behaviors.
3. **Enumerate actors/assets/trust boundaries:** identify principals, control domains, and trust handoffs.
4. **Diagram message flows:** include happy paths, failure paths, retries, logout, recovery, and key rotation.
5. **Verify cryptographic bindings:** signatures, MACs, encryption, randomness, nonces, audiences, and channel bindings.
6. **Check protocol-specific rules:** OAuth/OIDC, SAML, WebAuthn, certificates, or custom protocol profiles.
7. **Analyze abuse cases:** replay, mix-up, CSRF, redirects, downgrades, token leakage, enumeration, and confused deputy.
8. **Evaluate lifecycle:** tokens, sessions, factors, keys, certificates, account linking, and revocation.
9. **Evaluate failure/availability:** timeouts, partial failures, rate limits, retry storms, and degraded modes.
10. **Inspect audit/privacy:** log coverage, secret redaction, retention, and incident evidence.
11. **Validate via tests:** negative tests, integration tests, protocol conformance, and security tests in authorized environments.
12. **Record findings:** document conditions, impact, evidence, severity, remediation, owner, and retest status.

A review does not end upon finding the first bug. Examine related flows and confirm that remediations do not open new downgrade paths or regressions.

## 20. Finding Recording Template

Each finding should contain:

| Field | Content |
| --- | --- |
| ID/title | Identifier and concise name. |
| Affected flow | Login, token exchange, federation, MFA, recovery, or logout. |
| Preconditions | Conditions the attacker needs. |
| Observation | Actual message, claim, response, or behavior. |
| Expected behavior | Correct protocol/security control requirement. |
| Impact | Affected confidentiality, integrity, authentication, authorization, privacy, or availability. |
| Severity | Rating per the organization's risk methodology. |
| Evidence | Redacted requests/responses, traces, test cases, and timestamps. |
| Recommendation | Specific change and rationale. |
| Owner/status | Accountable owner, deadline, and retest result. |

Example finding:

**Title:** Authorization code callback is not bound to the browser transaction.

**Observation:** The client receives the code without verifying `state` against the stored transaction before exchanging the code.

**Impact:** An attacker may attach a callback from another session to the victim's browser, causing login CSRF or account confusion depending on the flow.

**Recommendation:** Generate a random `state`, bind it to the browser session, validate it once at the callback, and reject mismatched responses. Use PKCE and validate issuer/redirect URI per profile.

Findings must describe observed facts; do not claim successful exploitation if only a hypothesis exists.

## 21. Example: Reviewing OIDC Authorization Code Flow

A web application uses OIDC for employee login via an enterprise IdP.

**Scope:**

- Client is a confidential web application.
- IdP is a configured issuer.
- Callback is a fixed redirect URI.
- The application requires an ID Token to create a session and an access token for an internal API.

**Review checkpoints:**

1. Client generates `state`, `nonce`, and PKCE verifier using a CSPRNG; stores transaction state server-side bound to the browser session.
2. Authorization request uses response type `code`, exact-matched redirect URI, and PKCE `S256`.
3. Client verifies the selected issuer/authorization server; prevents callbacks from other IdPs from sharing the transaction.
4. Callback validates `state`, expiry, and that the transaction has not been consumed.
5. Token request sends `code`, redirect URI, appropriate client authentication, and PKCE verifier.
6. Authorization server verifies the code is unused and matches client, redirect URI, and PKCE challenge.
7. Client validates ID Token: signature, issuer, audience, authorized party when needed, expiry, issued-at, and nonce.
8. Client checks assurance/authentication time if policy requires MFA or re-auth.
9. Client creates a new session ID after login, sets secure cookies, and avoids storing tokens in URLs or inappropriate browser storage.
10. Access token is used only for the intended API audience; the API independently verifies the token and authorization.
11. Logout and account disable have session/token revocation mechanisms aligned with the architecture.
12. Error responses do not disclose account state; logs do not contain codes, tokens, or cookies.

**Required negative tests:**

- Missing, wrong, expired, or reused `state`.
- Mismatched `nonce`.
- Wrong PKCE verifier.
- Redirect URI different from the registered URI.
- Wrong issuer or audience.
- Expired ID Token or invalid signature.
- Callback from a different issuer than the transaction's issuer.
- Replayed authorization code.
- Token with an audience intended for a different API.
- Old session ID retained after authentication.

Review results must state the applicable profile/standard version, client/IdP configuration, and any unverified assumptions.

## 22. Common Protocol Review Mistakes

| Review Mistake | Consequence | Remedy |
| --- | --- | --- |
| Reading only the happy path | Misses callback errors, timeouts, retries, and recovery. | Diagram success, failure, and lifecycle flows. |
| Checking only algorithms | Strong signatures can still be misused for wrong audiences or transactions. | Review message binding, claims, and receiver validation. |
| Trusting a token because signature is valid | Token may have wrong issuer, audience, type, or be expired. | Validate all required claims/profile rules. |
| Conflating state, nonce, and PKCE as one control | Each mechanism has a distinct purpose and check point. | Verify each independently per protocol. |
| Ignoring multi-issuer mix-up | Codes/assertions may be sent to the wrong issuer. | Bind issuer to the transaction and verify on callback. |
| Not checking one-time use | Codes, OTPs, or assertions can be replayed. | Atomic consumption, expiry, and replay cache. |
| Ignoring account recovery | A weak path can bypass strong login. | Review recovery/factor enrollment as privileged protocols. |
| Trusting only private networks/headers | Callers can spoof identity context. | Authenticate workloads and protect context at every boundary. |
| Not reviewing key lifecycle | Rotation/compromise causes outages or trusting wrong keys. | Review publishing, overlap, revocation, and emergency procedures. |
| Ignoring error timing/privacy | Responses can enable account/factor enumeration. | Review body, status, headers, redirects, and timing. |
| Not testing distributed failures | Timeouts can create duplicate sessions/tokens or uncertain revocation. | Test unknown outcomes, retries, idempotency, and reconciliation. |
| Findings without evidence | Hard to prioritize, fix, and retest. | Record preconditions, observations, impact, and test evidence. |

## 23. Protocol Review Checklist

Before approving a protocol or authentication change, check:

1. Are scope, protocol version, actors, assets, and trust boundaries clearly documented?
2. Are message sequences defined for happy paths, failure paths, retries, logout, and recovery?
3. Does each party verify the right peer, issuer, audience, and protocol role?
4. Do signatures/MACs/encryption use appropriate primitives, keys, and algorithm allowlists?
5. Are randomness, nonces, state, challenges, timestamps, and one-time use implemented correctly?
6. Are messages protected against replay, mix-up, CSRF, redirect abuse, and downgrades?
7. Are subject, actor, client, tenant, resource, and scope distinguished/bound?
8. Does OAuth/OIDC enforce PKCE, state, nonce, redirect URI, and token validation per profile?
9. Do SAML assertions enforce signature coverage, audience, recipient, time conditions, and replay protection?
10. Does WebAuthn validate challenge, origin, RP ID, signature, and user verification?
11. Do MFA/factor enrollment/recovery enforce binding, rate limits, and appropriate fallback policies?
12. Do sessions/cookies/logout/revocation have proper lifecycles and anti-CSRF controls?
13. Do keys, certificates, metadata, and protocol versions have rotation, expiry, and emergency revocation?
14. Have error responses, timing, privacy, and log redaction been evaluated?
15. Are timeouts, retries, idempotency, partial failures, and degraded modes safe?
16. Does authorization protect against confused deputy, cross-tenant access, and privilege escalation beyond scope?
17. Are negative tests, conformance tests, and race/replay tests in place?
18. Do findings include evidence, impact, owner, remediation, and retest status?

**Conclusion:** A protocol review must evaluate how parties exchange and verify messages across the entire authentication lifecycle—from request initiation through tokens, sessions, logout, recovery, and key rotation. Model actors and trust boundaries, and verify cryptographic bindings, freshness, issuer/audience, replay, downgrades, error handling, and authorization at the target resource. A strong algorithm or valid signature alone is not enough to prove an entire protocol secure; conclusions must rest on message flows, actual configurations, negative tests, and verifiable evidence.

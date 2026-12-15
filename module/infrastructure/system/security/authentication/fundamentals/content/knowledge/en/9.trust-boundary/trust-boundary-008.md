# Broken Trust Boundaries in Authentication Systems

## Learning Objectives

A system can deploy TLS, strong passwords, MFA, and validly signed JWTs yet still allow an attacker to log in under another person's identity. The root cause frequently lies at a **trust boundary**: the application trusts client-sent headers, accepts unverified claims, reuses a token meant for a different API, stitches proofs from two separate sessions, or lets internal services implicitly impersonate users.

A **broken trust boundary** occurs when data, identity, privileges, or state cross a boundary without verifying provenance, integrity, context, and usage rights. Syntactically valid data can still be completely untrustworthy in the current context.

This lesson belongs to the **Trust boundary** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module examines credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity federation, and account recovery; every single one crosses one or more trust boundaries.

After this lesson, you will be able to:

- Identify trust zones and data flows within an authentication architecture.
- Distinguish client-asserted data from server-verified identity and permissions.
- Recognize bugs from blindly trusting proxy headers, JWTs/claims, IdP callbacks, cookies, caches, and tenant info.
- Analyze replay, session fixation, token substitution, confused deputy, and flawed account linking.
- Design checks for issuer, audience, signature, expiration, nonce/challenge, session status, and access permissions at the right boundaries.
- Build tests proving untrusted input cannot turn into valid identity or privileges.

## 1. What Is a Trust Boundary?

A **trust boundary** is the point where data or requests move from a zone with one set of security assumptions into a zone with different assumptions. At each boundary, the system must decide:

1. Who produced the data or request?
2. Is the data protected against tampering and replay?
3. Was it intended for the right service, account, session, and purpose?
4. Is the receiving component authorized to trust and act on that data?
5. If the data is invalid, missing, stale, or unverifiable, how does the system respond?

Boundaries may be defined by network, process, organization, account, device, protocol, or privilege. An API gateway and a service inside the same VPC remain separate trust zones if they hold independent privileges, data, and lifecycles.

### Common Boundaries in Authentication

| Boundary | Data Crossing Boundary | Assumptions Requiring Verification |
| --- | --- | --- |
| Browser/mobile app → backend | Passwords, OTPs, WebAuthn assertions, cookies, request bodies, headers | Client can be modified, emulated, or compromised; all inputs require validation |
| Internet → reverse proxy/load balancer | TLS, `Host`, `Forwarded`/`X-Forwarded-*` | Only trusted proxies may set origin and scheme metadata for backends |
| API gateway → internal services | Principal, token, tenant, scope, request context | Gateway verifies tokens and forwards integrity-protected context; services verify contract and permissions |
| Application → Identity Provider (IdP) | Authorization request, redirect, code, `state`, `nonce` | OAuth/OIDC must bind browser session, client, issuer, and callback |
| IdP → relying party | ID token, access token, SAML assertion, claims | Signature, issuer, audience, expiration, `nonce`, and claim semantics must be checked |
| Authenticator → verifier | OTP, WebAuthn signature, certificate | Fresh challenge/nonce, right account and protocol, anti-replay |
| Session service → API | Session ID, access token, refresh token, revocation status | Correct token purpose, unexpired/unrevoked, bound to principal and permissions |
| Account service → recovery service | Reset request, recovery codes, authenticator swap | Requester holds sufficient proof and cannot bypass suspension |
| Service → database/cache/message queue | Account ID, role, tenant, status, events | Service identity, access rights, consistency, and event ordering |

**No zone is automatically trustworthy simply because it sits on an internal network.** Internal services can be misconfigured, compromised, or handed client-controlled data through an intermediary.

### Illustrative Trust Zone Map

```mermaid
flowchart LR
    subgraph Untrusted["Untrusted endpoint zone by default"]
        U["Browser / app"]
        A["Authenticator"]
    end
    subgraph Edge["Edge zone"]
        P["WAF / reverse proxy"]
        G["API gateway"]
    end
    subgraph Identity["Identity zone"]
        V["Authentication service"]
        I["Identity Provider"]
        S["Session / token service"]
    end
    subgraph Core["Business zone"]
        B["Business API"]
        D[("Account / authorization DB")]
    end
    U -->|"HTTPS, cookie, request"| P
    A -->|"OTP / assertion"| U
    P -->|"Authenticated proxy link"| G
    G -->|"Attributed principal/context"| V
    V <-->|"OIDC / federation"| I
    V -->|"Verified authentication result"| S
    S -->|"Session context"| G
    G -->|"Identity context"| B
    B <-->|"Status, permissions, tenant"| D
```

Diagrams help prompt questions about provenance and authority. An arrow does not mean data flowing along it is automatically trusted; every link requires an appropriate protocol, mutual authentication, or proof verification.

## 2. Why Do Trust Boundaries Break?

A boundary breaks when a system **accepts an assertion without checking the prerequisites for trusting it**. Common failure modes:

- **Unverified provenance:** trusting `X-User-Id` or `X-Role` sent in browser requests.
- **Unverified integrity:** decoding a JWT payload while skipping signature checks.
- **Wrong recipient:** using a frontend-bound ID token as an API access token; accepting tokens whose `aud` targets a different service.
- **Wrong purpose:** using a password-reset token to call business APIs or treating an arbitrary access token as proof of interactive user login.
- **Wrong timing:** accepting stale challenges/OTPs, expired tokens, or revoked sessions.
- **Wrong subject:** combining account A's password proof with account B's OTP.
- **Wrong privileges:** treating `role=admin` in a body as admin rights or assuming successful login grants access to all resources.
- **Wrong scope:** authenticating under one tenant and reading another tenant's data with that principal.
- **Wrong state:** honoring old tokens after an account is suspended, a credential is revoked, or a session ends.
- **Inter-service contract mismatch:** gateway checks one condition while downstream services interpret claims differently or skip business authorization.

### Example: Forged Headers

An endpoint receives a request containing:

```http
GET /api/admin/users
X-User-Id: 1007
X-Role: ADMIN
```

If the backend trusts these headers merely because requests arrive via a browser or internal network, users can modify requests to claim admin status. Headers are untrusted inputs; **a header name never turns it into proof of identity**.

If an architecture relies on a gateway to inject principal headers, the gateway must strip matching client-sent headers, authenticate its link to the backend, allow network traffic exclusively from the gateway, and forward integrity-protected context. The target service must know exactly which component is authorized to set those headers.

## 3. Blindly Trusting Clients and Proxy Headers

### 3.1. The Client Is Not Authoritative on Identity

The following values must never be used directly as proof of authentication or authorization:

- `userId`, `accountId`, `tenantId` in query strings or request bodies.
- `isAuthenticated`, `mfa=true`, `assuranceLevel=high` sent by the client.
- `role`, `isAdmin`, `permissions` stored in local storage or JSON.
- Display email addresses, usernames, or avatars.
- `User-Agent`, IP addresses, or device fingerprints treated as authentication factors.

The client can indicate **which object it wishes to operate on**; the backend must obtain the actor from a verified session/token and verify whether that actor holds permissions on the target object.

For example, `GET /accounts/2002/profile` may be sent using account `1001`'s session. The backend must check access rights to account `2002`. Never overwrite `principal.accountId` with the URL ID and treat them as the same user.

### 3.2. Reverse Proxies and Forwarded Headers

After TLS terminates at a reverse proxy, the backend may receive plain internal HTTP connections. Some systems use `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host`, or `X-Forwarded-Proto` to determine original client IP/scheme/host.

Risk arises when the backend trusts values supplied arbitrarily in incoming requests. Attackers can inject `X-Forwarded-Proto: https`, spoof hosts, or spoof IPs to corrupt redirects, cookies, allowlists, audit logs, and fraud logic.

Secure design:

1. Accept forwarded headers only from **proxies with explicitly trusted identities/addresses**.
2. Edge proxies must strip or overwrite client-supplied forwarding headers rather than blindly appending.
3. Configure exact trusted hop counts; never pick first/last elements arbitrarily from injectable chains.
4. Restrict backend network reachability strictly to the proxy or use service-to-service auth (e.g., mTLS).
5. Never treat forwarded IPs/hosts as sole proof to grant access or skip MFA.
6. Enforce host allowlists on redirects/callbacks; never build redirect URLs from an unverified `Host` header.

**TLS at a proxy does not automatically make the backend know an original request is trustworthy.** Proxy–backend binding and forwarding policies are mandatory.

## 4. Verifying Tokens and Assertions at the Right Boundary

JWT is a claim-packaging format; **successful decoding does not equal successful verification**. If a backend merely base64-decodes a payload and reads `sub` or `role`, attackers can craft arbitrary tokens.

### Core Token Checks

For JWT access tokens, the resource server must verify per issuer contract:

- **Signature:** use trusted keys fetched from configured issuer/metadata; never trust arbitrary keys or `jku`/`x5u` embedded inside the token.
- **Algorithm:** enforce an explicit algorithm allowlist; never let the token header select weak algorithms or `none`.
- **Issuer (`iss`):** must match the configured authority.
- **Audience (`aud`):** must include the exact API/resource server handling the request.
- **Lifetime (`exp`, `nbf`, optionally `iat`):** validate timestamps with bounded clock skew.
- **Token type and purpose:** distinguish access tokens, ID tokens, refresh tokens, reset tokens, and delegation tokens.
- **Scope/authorization:** map scope claims properly; still enforce object-level permissions.
- **Revocation/session/account status:** unexpired JWTs may belong to revoked sessions or suspended accounts.
- **Version/nonce binding:** apply when protocol and architecture require; OIDC ID tokens must verify `nonce` if requested.

Not every claim appears in every token. Policies must follow the standard and issuer contract rather than blindly requiring a claim or guessing its semantics.

### ID Token Is Not Access Token

In OpenID Connect:

- **ID token** informs the client of the user authentication outcome per the OIDC contract.
- **Access token** authorizes access to a resource server within defined scopes/audiences.
- **Refresh token** exchanges with the authorization server for fresh tokens, bound by client and lifecycle policies.

Using an ID token to call APIs confuses purpose and audience. Resource servers must accept only tokens issued specifically for that API per contract—not just any validly signed JWT.

### Boundary Verification Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant R as Resource API
    participant I as Issuer / JWKS
    C->>G: Bearer access token
    G->>I: Fetch configured metadata/trusted keys
    I-->>G: Public keys / metadata
    G->>G: Verify signature, iss, aud, exp, typ, scope
    alt Valid token for gateway
        G->>R: Forward principal and context over trusted channel
        R->>R: Check account status and resource permissions
        R-->>C: Business response
    else Invalid or insufficient token
        G-->>C: 401 / 403 per policy
    end
```

If the gateway verifies tokens for services, engineer the gateway–service boundary: backends accept traffic only from authenticated gateways, spoofed headers are stripped, principals travel with integrity protection, and services still verify business permissions. Never let other services call backends directly with forged principal headers.

## 5. OAuth/OIDC and Cross-Party Boundaries

Identity federation involves multiple parties: browser/client, authorization server/IdP, and relying party (app). A syntactically valid callback does not automatically belong to a login session initiated by the user.

### Common Boundary Mistakes

- **Missing or unchecked `state`:** allows login CSRF or attaching callbacks to unrelated sessions.
- **Missing or unverified `nonce` in ID tokens:** allows accepting stale ID tokens or tokens from another authentication request.
- **Overly broad redirect URIs:** lets attackers steer where authorization codes/tokens are delivered.
- **Skipping issuer checks:** confuses authorization servers or enables issuer mix-up in multi-IdP setups.
- **Skipping audience/client ID checks:** accepts tokens minted for another client.
- **Intercepted or replayed authorization codes:** improper PKCE usage or missing client/redirect bindings.
- **Auto-linking accounts by email:** two issuers or accounts sharing an email address get merged erroneously.

### Essential Controls

1. Use Authorization Code Flow with PKCE for public clients and per current protocol recommendations.
2. Generate unpredictable, random `state` bound to the browser session and verify it once on callback.
3. Generate and verify `nonce` in ID tokens for OIDC flows.
4. Register exact redirect URIs; avoid broad wildcards and avoid constructing redirects from client-supplied hosts.
5. Verify issuer, audience, signature, expiration, and required claims per contract.
6. Link accounts only after authenticating the user on both the existing identity and new identity per policy.
7. Use stable `(iss, sub)` pairs to identify federated principals; email is mutable and may not be unique.
8. With multiple IdPs, bind authorization responses to the chosen issuer and corresponding client config.

### Flawed Account Linking Example

An application holds internal account `user-17` with email `alex@example.test`. An external IdP returns the same email for a different account. If the app auto-links solely by email, whoever controls that external account gains access to the unrelated internal account.

Remediation: verify tokens from a trusted issuer, check `email_verified` per the IdP's contract without treating it as proof of intentional linking, authenticate the user owning the local account, and then record the `(issuer, subject)` link and audit event. When emails change, links must never drift to another subject.

## 6. Authenticator–Verifier Boundary: Stopping Replay and Proof Stitching

MFA can be broken when a system verifies “a valid password” and “a valid OTP” without binding them to **the same account, flow, purpose, and valid time window**.

### Challenge–Response Must Bind to Context

With WebAuthn/passkeys, the server generates a fresh, unpredictable, time-bounded challenge tied to the login flow. Upon receiving the assertion, the verifier checks signature, challenge, origin, RP ID, and user presence/verification flags per policy. Reject stale assertions or assertions signed for another RP.

With OTPs:

- TOTP is verified against the secret bound to the exact account, with bounded time windows and brute-force limits.
- HOTP requires counter management and rejecting previously used counters.
- SMS/email OTPs must bind to purpose, account, flow, and expiration; enforce attempt caps and single-use consumption.
- Password-reset codes must never double as login OTPs or step-up proof for unrelated actions.

### Stitching Proofs Across Sessions Is a Trust Boundary Bug

Example: an attacker holds account A's password and a valid OTP for account B. If the server stores `passwordVerified=true` in a shared session and accepts any OTP without binding account/flow, the two proofs stitch together into a forged MFA pass.

Every proof should bind at minimum to:

- Server-resolved `accountId` or principal.
- Server-generated `flowId`/transaction ID.
- Purpose: login, step-up, reset, enrollment, or transaction.
- Verification timestamp and validity period.
- Verifier and method checked.
- Consumed/used state if single-use proof.

### Replay Happens Beyond OTPs

Replay occurs with authorization codes, assertions, reset links, signed requests, session cookies, and webhooks. Each requires suitable defenses: nonces/challenges, one-time codes, idempotency keys, counters, bounded timestamps, token rotation, or replay detection. A valid signature on an old message does not prove it remains valid to execute today.

## 7. Sessions and Tokens: The Boundary Between Login and Ongoing Access

After login, systems typically convert authentication results into session cookies or tokens. This is a critical boundary: **initial authentication proof becomes ongoing session authority**.

### Session Cookies

Protect session cookies with sound attributes:

- `Secure` to transmit strictly over HTTPS.
- `HttpOnly` to prevent direct JavaScript cookie reads.
- `SameSite` aligned with navigation/SSO flows and backed by additional CSRF defenses when needed.
- High-entropy session IDs rotated on login and step-up authentication.
- Risk-calibrated idle timeouts and absolute lifetimes.
- Server-side revocation on logout, credential changes, suspected compromise, or account suspension.

Never put session IDs in URLs or logs. Never retain a pre-login client-supplied session ID (session fixation). `SameSite` is one layer of defense, not a substitute for CSRF controls and permission checks.

### Access Tokens and Refresh Tokens

Access tokens must carry appropriate audience/scope, lifetimes, and architectural revocation options. Refresh tokens hold authority to mint new tokens and require stricter protection: secure storage, client binding where applicable, rotation, and reuse detection per design. When a rotated refresh token is reused, the system may need to revoke the entire token family and force reauthentication.

### Valid Tokens Can Still Lose Authorization

A JWT with a valid signature and unexpired `exp` must still be rejected if:

- The account is `SUSPENDED` or `DELETED`.
- The session was logged out/revoked.
- The authenticator was reported lost or revoked.
- Tenant membership was removed.
- Resource permissions changed.
- A security hold or severe takeover signal exists.

Systems can check server-side state, use session versions/auth epochs, short-TTL denylists, or equivalent revocation strategies. If caching state, bound maximum propagation lag and fail closed on high-risk actions. Shortening token TTLs only shrinks the exposure window; it does not replace immediate revocation when business policy requires it.

## 8. Trust Boundaries in Multi-Service and Multi-Tenant Systems

### 8.1. Confused Deputy: Privileged Services Misused

A service authorized to read sensitive data becomes a “confused deputy” if it executes requests from another service without checking **who the end user is, which service is calling, and which privileges were delegated**.

Example: `report-service` can read reports for all departments. `profile-service` passes a client-supplied `userId`, and `report-service` trusts it. An attacker asks `profile-service` to query data on someone else's behalf, causing a legitimate service to lend broad rights to an unauthorized request.

Distinguish clearly:

- **Service identity:** which service is calling (mTLS/workload identity).
- **End-user identity:** who the end user is from a verified session/token.
- **Delegated authority:** what the service is permitted to do on the user's behalf, and within what bounds.
- **Resource authorization:** whether the principal holds rights on the specific object.

Never equate “an internal service called” with “the user is authorized.” Use narrow token audiences/scopes, explicit delegation, and authorization checks in the resource-owning service.

### 8.2. Tenant Boundaries

In multi-tenant SaaS, `tenantId` is part of the security boundary. Common bugs occur when backends take tenant from body/query parameters or verify login without checking tenant membership.

Sound decisions resolve tenant from a verified context, verify active principal membership, and check permissions on resources inside that tenant. Database queries must also filter by tenant rather than querying globally by `resourceId` alone when IDs might be guessed or leaked.

For example, user A in tenant 10 sends `GET /tenants/20/invoices/900`. A valid token is not enough; the backend must verify membership in tenant 20 and permissions on invoice 900. Otherwise, it is an IDOR/BOLA flaw breaking the tenant boundary.

### 8.3. Caches and Message Queues Are Boundaries Too

Caches can serve authenticated data to the wrong caller if keys omit `tenantId`, `subject`, scope, or permission versions. Message queues can ingest forged events if publishers go unauthenticated or consumers skip schema, source, and ordering checks.

Controls:

- Cache keys must include all required security partitioning dimensions; never cache sensitive responses by URL alone.
- Grant least-privilege queue/topic permissions to producers and consumers.
- Sensitive events require schema/version, event ID, source identity, and idempotency handling.
- Consumers must verify events come from authorized publishers; never accept `accountStatus=ACTIVE` from an unauthoritative source.
- Late or duplicate events must never overwrite newer state; use versions/sequences or synchronization rules.
- When privileges are revoked, invalidate caches and downstream state within policy SLAs.

## 9. Trust Boundaries in Enrollment and Account Recovery

Flows that add authenticators or recover accounts hold power to swap out the proof trusted in future logins. If weaker than primary login, attackers will target them.

### Enrolling a New Authenticator

An active session alone is insufficient to enroll a passkey or change a recovery phone number. Systems should:

1. Verify session and account status.
2. Require recent reauthentication commensurate with risk; prefer phishing-resistant methods when required.
3. Generate a fresh registration challenge bound to the exact account and flow.
4. Validate attestation/authenticator properties per policy where required; avoid collecting or trusting unnecessary metadata.
5. Store only required public keys/credential metadata; never store passkey private keys.
6. Notify via trusted channels and record audit events.
7. When removing the last factor or altering recovery channels, apply stronger checks and optionally delay/restrict high-risk actions.

### Account Recovery

Email or SMS can be useful contact channels, yet do not inherently match the assurance of passkeys or security keys. Recovery workflows require:

- Random, expiring, single-use codes/tokens bound to purpose and account.
- Attempt limits, anti-enumeration, and anomaly logging.
- Verifying the requester using appropriate independent signals; never rely solely on a channel already suspected compromised.
- Notifying prior channels when credentials/recovery settings change.
- Revoking old sessions/tokens and evaluating compromised authenticators.
- Imposing post-recovery restrictions on high-impact operations when recovery proof is weaker.
- Never transitioning `SUSPENDED` back to `ACTIVE` automatically just because a password reset succeeded.

### Secure Enrollment Flow Diagram

```mermaid
flowchart TD
    A["User requests to add authenticator"] --> B{"Session and account status valid?"}
    B -- "No" --> X["Reject"]
    B -- "Yes" --> C["Require risk-appropriate step-up"]
    C --> D{"Fresh proof verified by server?"}
    D -- "No" --> X
    D -- "Yes" --> E["Issue registration challenge bound to account/flow"]
    E --> F["Authenticator generates credential/assertion"]
    F --> G{"Challenge, origin, RP ID, and signature valid?"}
    G -- "No" --> X
    G -- "Yes" --> H["Store credential; audit; notify trusted channel"]
    H --> I["Update session/assurance per policy"]
```

## 10. Java Example: Never Trust Principal Fields from Requests

The example below illustrates the **boundary between HTTP requests and business logic**. Authentication components must produce `VerifiedPrincipal` after validating tokens/sessions. Controllers must never pull `userId`, `role`, or `tenantId` from request bodies to override the principal.

```java
import java.util.Set;
import java.util.UUID;

record VerifiedPrincipal(
        UUID subjectId,
        UUID tenantId,
        Set<String> authorities,
        boolean authenticated,
        boolean activeAccount
) {}

record ProfileRequest(UUID targetUserId) {}

record Profile(UUID userId, String displayName) {}

interface ProfileRepository {
    Profile findByTenantAndUser(UUID tenantId, UUID userId);
}

class ProfileService {
    private final ProfileRepository repository;

    ProfileService(ProfileRepository repository) {
        this.repository = repository;
    }

    Profile readProfile(
            VerifiedPrincipal principal,
            ProfileRequest request) {

        if (principal == null
                || !principal.authenticated()
                || !principal.activeAccount()) {
            throw new SecurityException("Authentication required");
        }

        boolean self = principal.subjectId().equals(request.targetUserId());
        boolean admin = principal.authorities().contains("PROFILE_READ_ANY");

        if (!self && !admin) {
            throw new SecurityException("Access denied");
        }

        // Tenant comes from the verified principal, never from the request.
        Profile profile = repository.findByTenantAndUser(
                principal.tenantId(),
                request.targetUserId()
        );

        if (profile == null) {
            throw new SecurityException("Resource unavailable");
        }

        return profile;
    }
}
```

This is a simplified policy example; real systems also check tenant membership, tenant-scoped admin rights, resource status, error handling, and auditing. `VerifiedPrincipal` must be constructed by token/session verification middleware/services, never bound directly from JSON. Repositories must constrain queries by tenant rather than relying on hard-to-guess user IDs.

### JWT Verification Example: Use Libraries and Trusted Configuration

Never hand-roll JWT signature verification algorithms. Use standard libraries, configure trusted issuers and keys from managed sources, and apply validators aligned with the API contract.

Java pseudocode:

```java
// PSEUDOCODE: Exact API depends on the JWT/OIDC library in use.
VerifiedPrincipal authenticate(String bearerToken) {
    Jwt jwt = jwtVerifier
        .trustedIssuer("https://id.example.test")
        .trustedAudience("https://api.example.test")
        .allowedAlgorithms(Set.of("ES256"))
        .verifySignatureAndClaims(bearerToken);

    require(jwt.notExpired());
    require(jwt.notBeforeSatisfied());
    require(jwt.typeIs("at+jwt")); // Only if the token profile specifies this typ.
    require(jwt.hasRequiredScope("profile:read"));

    Account account = accountRepository.find(jwt.subject());
    require(account != null && account.status() == ACTIVE);

    return principalFactory.fromVerifiedJwt(jwt, account);
}
```

This pseudocode illustrates ordering and contracts, **not compilable Java APIs**. Method names, token types, and algorithms must match your actual profile/issuer. Some JWT access tokens do not set `typ=at+jwt`; never mandate that claim unless the contract specifies it. What matters is verifying signature, issuer, audience, lifetime, purpose, scope, account status, and session per protocol.

## 11. Testing Trust Boundaries

Good tests prove **forged inputs or mismatched contexts cannot become valid principals or privileges**. Never test only valid-token happy paths.

| Test Case | Input / Action | Expected Result |
| --- | --- | --- |
| Forged principal headers | Client sends `X-User-Id` and `X-Role: ADMIN` | Ignored/stripped; principal comes from verified session/token |
| Tampered JWT payload | Alter `sub`/`role` while retaining old signature | Signature rejected |
| Wrong-issuer token | JWT signed by a different issuer | Rejected |
| Wrong-audience token | Access token minted for another API | Rejected |
| ID token sent to API | Submit ID token instead of access token | Rejected for wrong purpose/audience |
| Expired or pre-`nbf` token | Present token outside validity window | Rejected |
| Revoked token | JWT has unexpired `exp`, yet session/auth epoch was revoked | Rejected per revocation policy |
| Forged forwarded headers | Client sets `X-Forwarded-Proto/For/Host` | Proxy strips/overwrites; backend trusts only configured proxies |
| OAuth callback wrong `state` | Callback does not match browser session | Rejected |
| Wrong OIDC `nonce` | ID token `nonce` mismatches request | Rejected |
| Unregistered redirect URI | Authorization response aimed at another host | Rejected |
| Email-based account linking | Matching email yet different `(iss, sub)` | Not auto-linked |
| Wrong account/flow OTP | Password of A, OTP of B or different flow | Not stitched into MFA |
| Stale WebAuthn challenge | Assertion reuses consumed/expired challenge | Replay rejected |
| Client-altered tenant ID | Tenant 10 user requests tenant 20 | Membership and rights checked; rejected if unauthorized |
| IDOR/BOLA | Principal A reads resource B solely by swapping resource ID | Rejected |
| Service confused deputy | Internal service calls on behalf of user without delegation | Rejected |
| Cache key missing tenant | Same URL across different tenants | No cross-tenant cached data returned |
| Recovery while suspended | Password reset succeeds for `SUSPENDED` account | Does not auto-activate; applies recovery policy |
| Late-arriving event | Old `ACTIVE` event arrives after newer `SUSPENDED` event | Does not overwrite newer version |

### Integration and Operational Testing

- Use staging environments with dedicated issuers/keys; never commit real tokens or secrets into test fixtures.
- Test both direct service connections and gateway-routed paths; services must reject connections bypassing boundaries.
- Test JWKS rotation, unknown key IDs, key-cache errors, and unreachable issuers.
- Test clock skew, token/challenge boundary timestamps, duplicate callbacks, and async events.
- Test race conditions: concurrent credential enrollment and account suspension; state updates require proper versioning/transactions.
- Verify logs/audits contain no passwords, OTPs, TOTP seeds, private keys, session IDs, or bearer tokens.
- Track token rejections by reason code, invalid callback `state`/`nonce`, replay spikes, unusual credential edits, cross-tenant denials, and revocation latency.

## 12. Trust Boundary Design Checklist

Before shipping an authentication flow or new service integration, answer:

1. **Diagram:** Where are the trust zones, components, data flows, and TLS termination points?
2. **Provenance:** Who has authority to generate each claim/header/event? Can clients submit the same field name?
3. **Integrity:** Is data protected by TLS, signatures, MACs, mTLS, or another mechanism? How are keys managed?
4. **Recipient/purpose:** Are tokens, assertions, codes, cookies, and challenges issued for the exact client, API, account, flow, and purpose?
5. **Timing/replay:** Are lifetimes, nonces/challenges, single-use enforcement, rotation, or replay detection in place?
6. **Principal:** Which verifier/session establishes user identity? Can it be overwritten by IDs in URLs/bodies/headers?
7. **Permissions:** Are service identity and end-user identity separated? Are delegation, tenant membership, and resource permissions checked?
8. **State:** Can accounts, sessions, credentials, and tenant memberships be revoked? Do caches/downstream services receive updates in time?
9. **Recovery/enrollment:** Could factor addition or recovery paths bypass strong primary authentication?
10. **Failures:** When issuers, JWKS, caches, or verification services are unavailable, does the system fail closed commensurate with risk?
11. **Testing:** Do tests cover wrong issuer/audience, forged headers, replay, cross-tenant, wrong callback `state`/`nonce`, and late events?
12. **Observability:** Do audit logs capture actor, source, reason, and correlation ID without leaking secrets?

## 13. Applied Exercise

An enterprise application has the following architecture:

- Browsers send JWTs to an API gateway.
- The gateway decodes the JWT, reads `sub`, `role`, and `tenantId`, and forwards them as three headers: `X-User-Id`, `X-Role`, `X-Tenant`.
- Microservices trust all requests originating from the internal network.
- The app supports SSO via two IdPs and auto-links accounts by email.
- Access tokens last 60 minutes; when an admin suspends an account, the database updates status yet services do not recheck it.
- When MFA is lost, users simply click an email link to remove the factor.

**Tasks:**

1. Draw the trust boundaries in this architecture and identify at least six flawed trust assumptions.
2. Classify risks from unverified JWT decoding, principal headers, issuer/audience omission, email-based account linking, and stale tokens.
3. Propose a gateway–service protocol covering service authentication, protected principal context, resource permissions, and tenant checks.
4. Redesign OIDC for multiple IdPs, including `state`, `nonce`, PKCE, redirect URI, issuer pinning, and `(iss, sub)` identity keys.
5. Fix suspension and recovery flows: revoke sessions/tokens, downgrade assurance after recovery, and never auto-clear suspension.
6. Write at least five negative tests proving forged headers/tokens/callbacks/tenants cannot cross boundaries.

**Self-Assessment Hints:** No client-asserted data may ever become an authorized principal; a validly signed token must still satisfy issuer, audience, purpose, lifetime, and state; an internal service must still verify delegated permissions; an unexpired session may still be revoked; and recovery must never create a weaker bypass around primary policies.

---

**Key Takeaway:** Trust boundaries are not protected merely by placing services inside a private network or using signed JWTs. At every boundary, the system must verify **provenance, integrity, recipient, purpose, timing, subject, and permissions**. Whenever any condition cannot be verified, untrusted data must never become identity or access privileges.

# When to Use and When Not to Use JWT

## 1. JWT Is Not the Default Choice for Every System

JSON Web Token (JWT) is a standard format for representing claims and protecting them with an appropriate cryptographic mechanism. JWT can help multiple parties verify information without querying a shared session store on every request. Yet those benefits come with costs: key management, lifetime limits, handling stale claims, designing revocation, and protecting tokens at rest.

Therefore, the design question should not merely be **"Is JWT popular?"** but rather:

- Does the system genuinely need to carry claims across multiple parties?
- Can recipients verify tokens independently using trusted keys and policies?
- Can the system tolerate issued claims becoming stale until the token expires?
- Is immediate revocation of sessions or permissions required?
- Does the operational cost of managing keys and policies fit the organization's capabilities?
- Would a session ID or opaque token solve the requirement more simply and securely?

**JWT fits when the benefits of self-contained tokens and distributed verification outweigh the costs of lifecycle and state management.** If a system needs centralized control, immediate permission changes, or simple session management, server-side sessions or opaque tokens may be a more suitable choice.

This article falls under the general **Security - JSON Web Token (JWT)** scope, independent of programming languages or frameworks.

## 2. Start from Requirements, Not from the Format

Before selecting JWT, identify what the system needs to solve.

| Requirement | Questions to answer |
| --- | --- |
| Transferring claims between parties | Do multiple services/organizations need to receive the same assertions in a unified format? |
| Distributed verification | Can recipients verify signatures on their own using trusted keys? |
| Reducing central lookups | Is there a clear benefit to avoiding querying a session/token store on every request? |
| Fast revocation | When a token is leaked or permissions are removed, how quickly must the system block it? |
| Frequently changing permissions | Can claims reflect current state throughout the token's lifetime? |
| Data protection | Does the payload contain sensitive data that must remain confidential? |
| Key operations | Can the organization securely distribute, rotate, and revoke keys? |
| Session management | Does the application need centralized logout, idle timeout, absolute timeout, or per-device management? |

If the primary need is maintaining a login session for a single web application, introducing JWT may yield no meaningful benefit. If multiple resource servers need to verify tokens from the same issuer without calling back to a central service on every request, JWT may be worth considering.

## 3. When Should JWT Be Used?

### 3.1. Multiple Services Need Independent Claims Verification

JWT is useful when multiple APIs or services need to receive the same kinds of claims and can verify them using public keys with established trust.

For example, an organization has:

- An identity service issuing tokens.
- Orders, profile, and reports APIs as independent resource servers.
- Each API with its own audience, scope, and resource permission policies.

The issuer signs the JWT; each API can verify the signature and claims locally if it already has the trusted key. This reduces dependency on an introspection service or session store in the frequent verification path.

```mermaid
flowchart TD
    I["Issuer<br/>Signs JWT with private key"] --> C["Client"]
    I -.-> K["Trusted key source"]
    C --> A["orders-api"]
    C --> B["profile-api"]
    C --> R["reports-api"]
    K -.-> A
    K -.-> B
    K -.-> R
    A --> PA["Check own audience and permissions"]
    B --> PB["Check own audience and permissions"]
    R --> PR["Check own audience and permissions"]
```

Crucial condition: each API must verify its own audience and policy. Trusting the same issuer does not mean a token can be used across all APIs.

### 3.2. Need Offline Verification or Fewer Calls to a Central Service

If a verifier has up-to-date verification keys and trust configuration, it can verify JWS locally without calling the issuer for each request. This is helpful when:

- There are many instances or multiple deployment regions.
- Connectivity to the issuing service is not always available.
- Central state-lookup latency noticeably impacts requests.
- The system tolerates a window where a token may remain valid after permissions change, or already has supplementary mechanisms to handle it.

Offline verification does not mean ignoring key management or state. The verifier still needs to know which keys remain trusted and may need to check permissions, account status, or revocation for sensitive operations.

### 3.3. Need a Standard Claims Format for Inter-Organizational Interoperability

In cross-organization environments, parties must agree on how to represent issuer, subject, audience, time, and extended claims. JWT, together with JWS/JWE and corresponding usage profiles, provides a standard structure for exchange.

For example, an identity provider issues a JWT for a partner's service. The recipient can verify the token against the agreed issuer, keys, audience, and claims contract.

However, JWT **does not create a trust relationship on its own**. Organizations still must agree on:

- Which issuers are permitted to issue?
- Through which channel are keys distributed?
- Which algorithms are accepted?
- Which claims are mandatory and what are their exact meanings?
- For which audiences and purposes is the token used?
- When a key is leaked or permissions are revoked, how is response coordinated?

### 3.4. Need a Short-Lived Self-Contained Access Token

JWT can fit as an access token when the resource server needs to verify issuer, subject, audience, scope, and expiration locally. Short lifetimes reduce the window during which a leaked token or stale claims can be used.

Example:

```json
{
  "iss": "https://identity.example.org",
  "sub": "account-42",
  "aud": "orders-api",
  "iat": 1893456000,
  "exp": 1893456900,
  "scope": "orders:read"
}
```

This is an illustrative payload, not a signed token. `iat` and `exp` use NumericDate in seconds since the Unix epoch; the gap between the two timestamps in the example is 15 minutes. `scope` is a claim per usage contract, not a mandatory core JWT registered claim.

The token should carry only necessary permissions. The resource server must still check permissions on the actual resource and operation.

### 3.5. Need to Exchange Verifiable Assertions or Messages

JWT can be used to carry a set of claims signed by an issuer in exchange flows between services, workloads, or organizations. If the recipient needs to verify that the content has not been altered and was issued by a trusted party, JWS can be an appropriate mechanism.

Before using JWT as an assertion, clearly define token type, audience, lifetime, replay prevention, and verification rules. Merely having a signature does not make a message automatically suitable for every purpose.

## 4. When Should JWT Not Be Chosen as the Primary Solution?

### 4.1. The Application Only Needs a Simple Login Session

If a web application primarily needs to maintain a user's logged-in state, a random session ID and a server-side session store can be a more direct choice.

The server can:

- Create a session after successful authentication.
- Send the session ID via a protected cookie.
- Look up session status on every request.
- Terminate the session immediately when the user logs out or an administrator revokes it.
- Enforce idle timeouts and absolute timeouts.

In this case, JWT may add key, expiration, and revocation management overhead without delivering needed distributed benefits.

### 4.2. Near-Instant Revocation of Permissions or Tokens Is Required

An already-issued self-contained JWT does not update itself when:

- An account is locked.
- A user is removed from an organization.
- Access permissions are revoked.
- A token is reported leaked.
- A login session is terminated.

If the verifier checks only signature and `exp`, the JWT may still be accepted until expiration. For early revocation, the system must add a denylist, introspection, session/account status checks, or a revocation event distribution mechanism.

If every request must query central state anyway to know whether a token is still active, the stateless verification advantage of JWT can shrink considerably. In that case, an opaque reference token or server-side session may be simpler and easier to control.

### 4.3. Permissions Change Frequently or Depend on Current Data

A JWT contains claims as of issuance time. If permissions change continuously, the token may carry stale information for the remainder of its life.

Example:

- 10:00: issuer issues JWT with `scope: "inventory:write"`.
- 10:03: administrator removes inventory write permission.
- 10:04: client presents the old JWT.

If the verifier checks only signature and time, the token can still pass verification. If the system requires permission changes to take effect immediately, it needs to look up current policy or use credentials with centralized state.

Similarly, permission to view a specific resource often depends on current business data. The claim `orders:read` does not prove a user is authorized to view every order. Even when using JWT, the API must still check permissions on each resource when required.

### 4.4. Claims Are Large, Frequently Changing, or Highly Sensitive

Because JWT carries claims inside the token, its size grows as attributes, permission lists, or metadata are added. Tokens are typically sent repeatedly across many requests, increasing header size, bandwidth, memory, and processing overhead.

With JWS, the payload is generally readable after Base64url decoding. Do not place passwords, secret keys, unnecessary personal data, or sensitive business information into the payload simply because the token is signed.

JWE can encrypt the contents, yet comes with key management and decryption overhead. If data is large or changes frequently, referencing server-side data may be more suitable.

### 4.5. The Organization Lacks the Capability to Manage Keys Securely

Signed JWTs require strict key management and verification policies. Processes are needed to:

- Generate and store keys securely.
- Distribute verification keys via trusted sources.
- Rotate keys with a transition window.
- Stop trusting old or compromised keys.
- Restrict accepted algorithms.
- Handle missing `kid` or unavailable key metadata.

If an organization cannot yet manage these requirements, deploying JWT casually can introduce greater risk than a centrally managed session/opaque token model.

### 4.6. Wanting "Completely Stateless" While Still Needing State for Everything

If the system still must query session status, revocation lists, current permissions, account status, and resource data on every request, choosing JWT does not eliminate most state dependencies.

This does not mean JWT is always wrong; it may still carry useful claims. However, do not choose JWT merely expecting it to make the architecture stateless on its own.

## 5. Decision Table: JWT, Opaque Token, or Session?

| Primary criterion | Self-contained JWT | Opaque/reference token | Server-side session |
| --- | --- | --- | --- |
| Multiple APIs need local verification | Suitable if issuer/keys/audience are properly configured | Requires lookup or state cache | Usually requires sharing session store or verification service |
| Fast, centralized revocation | Requires additional mechanisms | Well-suited with records that can be invalidated | Well-suited with terminating the session record |
| Continuously changing claims/permissions | Requires extra lookup or short TTL | Easy to reflect via state lookup | Can read session status, yet resource permissions still need checks |
| Single web application needing clear logout | May be more complex than needed | Usable, though not necessarily needed | Usually suitable |
| Cross-party interoperability | Useful with claims contract and trusted keys | Requires a shared lookup service | Less suitable without a session federation mechanism |
| Avoid exposing claims to client | JWS does not hide; JWE adds key management | Token does not reveal metadata on its own | Session ID is just a random identifier |
| Reduce central service dependency per request | Achievable | Usually no, unless cached | Usually no |
| Need idle timeout / per-device session management | Requires additional state | Can be linked to session state | Supported naturally |

No column is best in every situation. Choose based on revocation requirements, permission freshness, number of services, key management capability, latency, availability, and data sensitivity.

## 6. Questions for Quick Decision-Making

The following decision flow can be used during design sessions:

```mermaid
flowchart TD
    A["Do multiple parties need independent claims verification?"] -->|"Yes"| B["Can issuer, keys, and audience be managed securely?"]
    A -->|"No"| C["Primarily need application session management?"]
    B -->|"Yes"| D["Are stale claims within chosen TTL acceptable?"]
    B -->|"No"| E["Consider opaque token / session"]
    D -->|"Yes"| F["JWT is a worthwhile option to consider"]
    D -->|"No"| G["Need centralized state/revocation?"]
    G -->|"Yes"| H["Opaque token or JWT + introspection architecture"]
    G -->|"No"| E
    C -->|"Yes"| I["Server-side session is usually simpler"]
    C -->|"No"| J["Compare requirements and operational costs"]
```

These questions are directional guidance and do not replace threat modeling or specific protocol requirements.

## 7. Hybrid Architecture: When Both Distributed Verification and Centralized Revocation Are Needed

In practice, the choice does not have to be purely JWT or purely server state. A hybrid architecture can leverage the strengths of both:

1. Short-lived JWT access tokens for local verification by resource servers.
2. Centrally managed refresh tokens or login sessions.
3. Sensitive operations checking revocation status or current permissions.
4. Revocation events distributed to verifiers to update caches/denylists.
5. APIs still checking permissions against resources and business data.

```mermaid
flowchart TD
    U["User / Client"] --> AS["Authorization Server"]
    AS -->|"Short-lived access JWT"| C["Client"]
    AS -->|"Refresh credential / session"| S["State store"]
    C -->|"JWT + request"| API["Resource server"]
    K["Trusted keys"] --> API
    API --> V["Local JWT verification"]
    V --> Q{"Request needs fresh state?"}
    Q -->|"No"| P["Apply policy"]
    Q -->|"Yes"| S
    S --> P
    P --> R["Allow or reject"]
```

A hybrid model must clearly define:

- When must the verifier perform a state lookup?
- How long is state cached?
- If the state service is unavailable, reject or what exceptions exist?
- How are revocation events authenticated, replayed, and recovered?
- During what transition window are old keys retained?

If these questions remain unanswered, a hybrid model can introduce complexity without achieving the desired security level.

## 8. Selection Examples Across Three Contexts

### Context A — Multi-API, Multi-Region Platform

A platform has dozens of APIs across multiple regions. The APIs need to verify claims from the same issuer; each API has its own audience and scopes. Baseline permissions rarely change during the token lifetime, while sensitive operations perform additional checks.

**Short-lived JWT access tokens** may fit because:

- Each API can verify signatures with trusted keys.
- No central session lookup is needed for every request.
- Claims can be exchanged under a consistent contract.
- Short TTL limits the window of stale claims.

Processes for key distribution/rotation, incident revocation, and resource-level permission checks are still required.

### Context B — Internal Admin Application Requiring Immediate Permission Lockout

An admin application has few APIs, yet when an employee leaves or an account is locked, all subsequent requests must be blocked immediately. Sessions have a short idle timeout, and administrators need to sign out a specific device.

**Server-side sessions or opaque reference tokens** may be more suitable because:

- Session/credential state is centrally managed.
- Records can be invalidated when an account or session is locked.
- Sessions can be tracked per device.
- No need to issue and distribute keys solely to maintain an application session.

If using JWT, the system would still need to add state mechanisms to meet immediate revocation requirements; the stateless benefit might be small.

### Context C — Web App Using Sessions and Backend Calling Multiple APIs

The browser needs a centrally managed login session, while the backend needs to call multiple APIs with different permissions.

A **session cookie** can be used between the browser and the web application, and then the backend uses separate access tokens for each API. Access tokens can be JWT or opaque depending on distribution and revocation requirements.

This approach separates credentials along boundaries:

- Session ID for the web application's session.
- Access token for a specific resource server.
- Refresh credential for the process of obtaining new tokens.

There is no need to use a single JWT for every purpose.

## 9. Costs to Account for When Choosing JWT

JWT incurs more than just signing and signature verification costs. A system operating JWT must budget for:

| Cost area | Work involved |
| --- | --- |
| Claims design | Naming conventions, types, meanings, audience, and contract versioning |
| Key management | Generating, storing, distributing, rotating, and revoking keys |
| Verification | Configuring allowed algorithms, issuers, audiences, time, token types, and required claims |
| Lifecycle | TTL, refresh, early revocation, and handling stale claims |
| Client protection | Token storage, TLS, avoiding log/URL leakage, mitigating replay |
| Operations | Monitoring verification failures, updating keys, responding to key compromise |
| Interoperability | Aligning token profiles, handling differences between parties |
| Performance | Token size, cryptographic overhead, caching, and additional lookups |

If an organization lacks key management and revocation processes, JWT can become a long-lived credential that is hard to invalidate and easily misused across wrong audiences.

## 10. Security Principles Regardless of the Chosen Model

Whether JWT, opaque token, or session ID, all are sensitive credentials. The following principles still apply:

1. **Protect transport:** use HTTPS/TLS and validate the exact credential-receiving endpoint.
2. **Least privilege:** grant only the needed scopes, audience, and lifetime.
3. **Protect storage:** limit readability/theft of tokens or session IDs.
4. **Do not log credentials:** mask or strip tokens, cookies, and secrets from observability data.
5. **Verify in context:** check issuer, audience, token type, time, and policy.
6. **Have a revocation plan:** know how to respond when tokens, sessions, or keys are compromised.
7. **Prevent replay:** consider sender constraints, nonces, or appropriate business controls.
8. **Do not confuse verification with authorization:** a valid credential does not mean access to all resources.

With JWS-formatted JWTs, the payload is generally readable; do not place secrets inside. If content confidentiality is needed, consider JWE, while still managing keys and token lifecycles.

## 11. Final Decision Checklist

Before committing to JWT, have answers for these questions:

- [ ] Is there a real need for self-contained claims or verification across multiple parties?
- [ ] Are there clear issuers and trust relationships?
- [ ] Can verifiers securely manage keys, algorithms, and audiences?
- [ ] Is the window of stale claims over the TTL acceptable?
- [ ] If early revocation is needed, what is the specific mechanism?
- [ ] Is session management, immediate logout, idle timeout, or per-device tracking required?
- [ ] Does the payload avoid sensitive data and keep a reasonable size?
- [ ] Does the API verify permissions on current resources?
- [ ] Is the operational cost of JWT lower than the benefits it brings?
- [ ] Would an opaque token or server-side session satisfy the requirements more simply?

If questions about issuer, keys, audience, TTL, and revocation cannot yet be answered, do not introduce JWT into critical security flows.

## 12. Conclusion

JWT should be used when a system needs to exchange claims in a standard format, has multiple independent verifying parties, wants to reduce state lookups in the processing path, and has the capability to manage keys and token lifecycles securely.

JWT should not be chosen merely because it is popular or out of an expectation of being "completely stateless." For applications primarily needing session management, immediate revocation, continuously changing permissions, or large/sensitive token data, server-side sessions or opaque tokens may be more suitable. A hybrid architecture is also a practical choice when both distributed verification and centralized state are needed.

**The right choice is the model that meets security and operational requirements with manageable complexity — not the most widely used format.**

## Standards for Further Reading

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT format and claims.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signatures and integrity protection.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): JWT content encryption.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): security recommendations when using JWT.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization framework and access/refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): how bearer tokens are used.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): looking up token status.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.

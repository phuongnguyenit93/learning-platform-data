# Discovery (OpenID Provider Configuration Discovery)

> **Chapter:** OpenID Connect  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. Learners know how to model trust boundaries, defend against phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Understanding how an OIDC client discovers an OpenID Provider's (OP) metadata, locates endpoints and public keys for protocol-compliant integration; establishing trust anchors, validating issuers, caching metadata/JWKS, and handling key rotation, network failures, multi-tenancy, and SSRF risks.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what problem OpenID Provider Discovery solves in OpenID Connect integration.
2. Distinguish discovery metadata from authorization requests, token responses, UserInfo, dynamic client registration, and OAuth authorization-server metadata.
3. Identify key fields such as `issuer`, `authorization_endpoint`, `token_endpoint`, `jwks_uri`, `response_types_supported`, `subject_types_supported`, and ID token signing algorithms.
4. Describe how an OIDC client retrieves the discovery document and public keys from the JWKS endpoint.
5. Establish a trust anchor for the issuer, verify the issuer exactly, and avoid trusting metadata from unauthorized sources.
6. Design metadata/JWKS caching and refresh, handle unknown `kid` values, and support signing key rotation without creating windows that accept untrusted keys.
7. Defend against SSRF, open redirects, issuer confusion, key confusion, and configuration flaws in multi-tenant environments.
8. Write test scenarios for discovery, endpoints, signatures, issuers, audiences, key rotation, and availability failures.

## 1. What Is Discovery in OpenID Connect?

**OpenID Provider Discovery** is a mechanism allowing an OIDC client to retrieve configuration metadata of an OpenID Provider (OP), including the endpoints, protocol capabilities, and public key set address the client needs to communicate and verify authentication results.

Rather than guessing URLs for the authorization endpoint, token endpoint, or JWKS endpoint, the client fetches a metadata document from a well-known location constructed from the **issuer identifier**. This document describes how the OP operates and which features it supports.

For example, an organization operates an OP at issuer:

~~~text
https://login.example.edu
~~~

An OIDC client can query the discovery document at:

~~~text
https://login.example.edu/.well-known/openid-configuration
~~~

If the issuer includes a path, the well-known path is appended according to OIDC Discovery rules onto that issuer. For instance, the issuer `https://login.example.edu/tenant-a` has a discovery URI of `https://login.example.edu/tenant-a/.well-known/openid-configuration`.

Discovery enables clients to integrate against published metadata, reduces manual endpoint configuration, and supports controlled key or endpoint changes. However, metadata is valuable only when the client has identified the right issuer and trusts the source providing it.

**Discovery is not user authentication.** Fetching metadata does not mean a user has signed in, an account exists, or a client is authorized to use the OP. Nor does discovery register a client or issue access tokens.

## 2. Where Does Discovery Sit in OIDC Architecture?

Related components:

| Component | Role in Discovery |
| --- | --- |
| **OIDC Client / Relying Party (RP)** | Knows the target issuer, fetches metadata, and uses endpoints/keys per policy. |
| **OpenID Provider (OP)** | Publishes metadata and JWKS, and operates authorization/token/UserInfo endpoints. |
| **Discovery document** | JSON document describing the issuer, endpoints, and protocol capabilities. |
| **JWKS endpoint** | Provides the public key set clients can use to verify token signatures. |
| **Browser** | Participates in redirects during the authorization flow; not a trust source for metadata or verification results. |
| **Configuration/trust store** | Authoritative source specifying which issuers are allowed, which tenant maps to which issuer, and which policies apply. |

~~~mermaid
flowchart TD
    C["OIDC Client / RP"] --> T["Trust configuration\nAllowed issuers"]
    T --> D["GET issuer/.well-known/\nopenid-configuration"]
    D --> M["Discovery metadata"]
    M --> A["Authorization endpoint"]
    M --> E["Token endpoint"]
    M --> U["UserInfo endpoint"]
    M --> J["JWKS URI"]
    J --> K["Public signing keys"]
    C --> A
    C --> E
    C --> U
    K --> V["Verify ID token signature"]
    V --> I["Check issuer, audience,\nnonce, expiration, and policy"]
~~~

Discovery is typically performed when initializing a provider configuration or when metadata needs refreshing. Clients should not fetch the discovery document and JWKS uncontrollably on every API request; cache and refresh according to policy.

### Discovery and the Authentication Flow Are Separate Stages

1. **Discovery/configuration:** the client learns which endpoints and capabilities the OP supports.
2. **Authorization/authentication:** the client builds an authorization request, the browser navigates to the OP, the user authenticates, and the client receives the result.
3. **Token validation:** the client validates the ID token for issuer, keys, audience, `nonce`, and OIDC conditions.

Never skip ID token verification simply because endpoints and keys were obtained through discovery.

## 3. Discovery URI and Issuer Identifier

The issuer is the identifier of the OP and a core part of the trust relationship.

Example:

~~~text
Issuer:
https://id.example.org

Discovery URI:
https://id.example.org/.well-known/openid-configuration
~~~

For an issuer with a path:

~~~text
Issuer:
https://id.example.org/realms/learning

Discovery URI:
https://id.example.org/realms/learning/.well-known/openid-configuration
~~~

### Key Principles

- Use HTTPS in production deployments.
- The issuer must come from trusted configuration, a tenant registry, or an organization-approved discovery process.
- Never take an arbitrary URL from a query parameter or request body and have the server fetch it.
- Never arbitrarily strip paths, alter schemes, drop ports, or normalize issuers in ways that collapse two distinct issuers into one.
- Compare the `issuer` value in metadata and the `iss` claim of the ID token per OIDC exact-matching rules; never compare hostnames alone.
- Never infer an issuer solely from an email domain unless the organization has defined a trustworthy provider-resolution mechanism.

For example, the following two issuers are distinct identifiers:

~~~text
https://id.example.org/tenant-a
https://id.example.org/tenant-b
~~~

Despite sharing the same hostname, they may represent two independent tenants and identity domains.

### An Issuer Is Not an Endpoint

The issuer identifier identifies the OP. The authorization endpoint, token endpoint, and JWKS URI are service URLs published by metadata. The client must keep both concepts separate: the issuer identifies the issuing authority; endpoints execute the protocol.

## 4. What Does a Discovery Document Contain?

A discovery document is JSON metadata. Abbreviated example:

~~~json
{
  "issuer": "https://id.example.org",
  "authorization_endpoint": "https://id.example.org/authorize",
  "token_endpoint": "https://id.example.org/token",
  "userinfo_endpoint": "https://id.example.org/userinfo",
  "jwks_uri": "https://id.example.org/.well-known/jwks.json",
  "response_types_supported": [
    "code"
  ],
  "subject_types_supported": [
    "public"
  ],
  "id_token_signing_alg_values_supported": [
    "RS256"
  ],
  "scopes_supported": [
    "openid",
    "profile",
    "email"
  ],
  "token_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "private_key_jwt"
  ],
  "code_challenge_methods_supported": [
    "S256"
  ]
}
~~~

This is an illustrative example, not metadata guaranteed to look identical across every OP. Some fields are required by OIDC Discovery; others are optional or depend on provider capabilities. Clients must read the specification and profile they implement instead of assuming every field is always present.

### Common Fields

| Field | Meaning | How the Client Uses It |
| --- | --- | --- |
| **issuer** | OP identifier. | Match against configured issuer and `iss` claim in ID token. |
| **authorization_endpoint** | Endpoint starting the authorization flow. | Used to build the URL redirecting the browser to the OP. |
| **token_endpoint** | Endpoint exchanging authorization codes or grants for tokens. | Called from the backend/appropriate client with PKCE and client authentication per client type. |
| **userinfo_endpoint** | Endpoint returning user claims via access token. | Called only when needed and verified per OIDC. |
| **jwks_uri** | URL publishing the JSON Web Key Set. | Fetch public keys to verify ID token signatures. |
| **response_types_supported** | Response types supported by the OP. | Select appropriate flow; prefer Authorization Code Flow per modern practice. |
| **subject_types_supported** | Subject identifier types. | Understand whether the RP receives `public` or `pairwise` identifiers. |
| **id_token_signing_alg_values_supported** | Published ID token signing algorithms. | Choose algorithms permitted by policy. |
| **scopes_supported** | Scopes supported by the OP if published. | Select needed scopes; `openid` is the core OIDC scope. |
| **token_endpoint_auth_methods_supported** | Client authentication methods at the token endpoint. | Configure the right client type and registered authentication method. |
| **end_session_endpoint** | OP logout endpoint if supported. | Use per RP-initiated logout profile and policy. |

### Metadata Describes Capabilities, Not Commands to Enable Everything

If metadata publishes multiple response types or algorithms, the client should still use only the intersection of provider capabilities and the application's security policy. Never automatically adopt a weaker algorithm merely because the OP advertises it.

## 5. Distinguishing OIDC Discovery from Other Metadata Mechanisms

Related mechanisms have similar names yet serve different consumers.

| Mechanism | Description | Used For |
| --- | --- | --- |
| **OpenID Provider Configuration** | OIDC metadata at a well-known URI. | OIDC RPs discovering an OP and authentication capabilities. |
| **OAuth 2.0 Authorization Server Metadata** | RFC 8414 metadata for an authorization server. | OAuth client/resource ecosystems discovering AS endpoints and capabilities. |
| **OAuth Protected Resource Metadata** | RFC 9728 metadata describing a protected resource. | Client/resource ecosystems discovering how to interact with a resource server. |
| **JWKS** | JSON key set, typically at a URI referenced by metadata. | Verifying signatures or using keys per protocol. |
| **Dynamic Client Registration** | Protocol for registering clients at an OP if supported. | Creating/updating client registrations; not discovery. |
| **UserInfo** | Endpoint returning claims about an authenticated subject given a valid access token. | Retrieving user info; not metadata. |

OIDC Discovery and OAuth Authorization Server Metadata share many similar fields, though their well-known URIs and standard semantics are not completely identical. A client must know which protocol it is implementing and follow the corresponding discovery convention.

### Discovery Is Not Dynamic Registration

Discovery tells you which endpoints and features a provider supports. Dynamic Client Registration, if enabled, is a workflow for creating client registrations. Knowing the registration endpoint does not mean anyone is permitted to register a client; the OP may require an access token, software statement, approval, or other policies.

## 6. JWKS: Discovering Public Keys for Token Verification

Discovery documents typically publish `jwks_uri`. The client uses that URI to retrieve the **JSON Web Key Set (JWKS)** — a collection of public keys represented in JSON Web Key format.

Abbreviated example:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-key-2026-02",
      "alg": "RS256",
      "n": "base64url-modulus",
      "e": "AQAB"
    }
  ]
}
~~~

Common fields:

- **kty:** key type, such as `RSA` or `EC`.
- **use:** intended usage, commonly `sig` for signing.
- **kid:** key identifier for selecting the matching key.
- **alg:** algorithm associated with the key, if published.
- **n, e:** RSA public key parameters.
- **crv, x, y:** public key parameters for certain elliptic curves.

JWKS is for signature verification, not for fetching private signing keys. Clients must never request or store an OP's private keys.

### Selecting the Right Key

When verifying an ID token:

1. Read the parsed—but not yet trusted—JWT header to obtain `kid` and the declared algorithm.
2. Accept only algorithms on the client and profile allowlist.
3. Locate the key in the JWKS retrieved from the trusted `jwks_uri`.
4. Verify key type, intended use, and algorithm compatibility.
5. Verify the signature.
6. Verify issuer, audience, expiration, `nonce`, and other OIDC claims.

`kid` is merely a key-selection hint, not proof that a key is trustworthy. Never fetch arbitrary `jku` or `x5u` URLs from a JWT header to load keys. Key sources must bind to a trusted issuer and verified metadata.

## 7. Discovery and ID Token Verification Flow

~~~mermaid
sequenceDiagram
    autonumber
    participant RP as OIDC RP
    participant OP as OpenID Provider
    participant JWKS as JWKS endpoint
    participant Browser
    RP->>RP: Select issuer from trust configuration
    RP->>OP: GET /.well-known/openid-configuration
    OP-->>RP: Discovery metadata JSON
    RP->>RP: Validate issuer and endpoint policy
    RP->>JWKS: GET jwks_uri from metadata
    JWKS-->>RP: JWKS public keys
    RP->>RP: Cache metadata and keys by issuer
    RP->>Browser: Redirect to authorization_endpoint
    Browser->>OP: Authorization request + state + nonce + PKCE
    OP-->>Browser: Redirect callback with code and state
    Browser->>RP: Callback
    RP->>OP: Token request with code and PKCE verifier
    OP-->>RP: ID token
    RP->>RP: Select key by kid and verify signature
    RP->>RP: Check iss, aud, exp, nonce, and policy
    RP->>RP: Create fresh local session
~~~

In practice, the client may fetch the JWKS for the first time when verifying a token rather than immediately upon loading discovery. What matters is that the JWKS comes from the URI obtained through a trusted issuer's metadata, with explicit cache/refresh policies.

### Discovery Does Not Replace OIDC Checks

Even when an ID token's signature is valid under a key from the JWKS, the RP must still verify:

- `iss` matches the configured issuer exactly.
- `aud` contains the RP's client ID; handle `azp` when required by profile.
- `exp` is still valid and `iat` is reasonable.
- `nonce` matches the value stored by the RP for the transaction.
- `auth_time`, `acr`, `amr` if authentication policy requires them.
- Rules for `sub`, `c_hash`, `at_hash`, or other claims if applicable to the flow/profile.

Discovery only supplies the configuration needed to communicate and verify; the decision to accept a login still rests on full validation.

## 8. Establishing a Trust Anchor and Validating the Issuer

A dangerous mistake is treating a discovery document as trustworthy simply because a server returns valid JSON. An attacker can stand up a rogue discovery endpoint, publish keys they control, and issue forged ID tokens.

### What Is a Trust Anchor?

A trust anchor is the initial basis of trust by which a client decides which issuers are permitted. It can be:

- An issuer statically configured by the organization.
- A catalog of tenants/providers approved by administrators.
- Domain federation verified through a trust process.
- An identity discovery mechanism with explicit verification and a policy allowlist.

Never let an unauthenticated user supply an arbitrary issuer URL that the backend automatically fetches and trusts.

### Required Checks

- Discovery URL uses HTTPS and the TLS certificate is verified.
- `issuer` in metadata matches the requested issuer exactly.
- ID token `iss` claim matches the trusted issuer.
- Endpoint URLs comply with policy and use TLS in production.
- Redirects when fetching metadata/JWKS are restricted and validated.
- Metadata is parsed with size, timeout, and structural limits.
- Never trust endpoint or key fields simply because they appeared in an unauthenticated response.

Two issuers differing even only in path can represent different tenants. Never strip paths or use hostname-only comparisons to validate an issuer.

## 9. SSRF and Dynamic Discovery

If the backend allows users or tenants to supply an issuer URL, the server makes HTTP requests to that URL to fetch discovery metadata and JWKS. This surface can be abused for **Server-Side Request Forgery (SSRF)**.

An attacker may try to make the server reach:

- Loopback or private internal network addresses.
- Cloud metadata endpoints.
- Admin services exposed only internally.
- Internal hosts via DNS or redirects.
- IPv6 addresses or unusual IP representations.
- Different endpoints after a DNS record changes.

### SSRF Controls

1. Prefer issuers on an allowlist or in a governed tenant registry.
2. Permit only the HTTPS scheme in production environments.
3. Enforce egress policies so the backend reaches only permitted networks/providers.
4. Block loopback, private, link-local, multicast, and reserved addresses per policy; check IPv4, IPv6, and resolved hostnames after DNS resolution.
5. Limit or disable redirects; if enabled, re-validate the destination after each hop.
6. Set connection/read timeouts, response size limits, and retry limits.
7. Never send cookies, bearer tokens, client secrets, or internal headers when fetching metadata/JWKS.
8. Mitigate DNS rebinding via egress controls at the connection/proxy layer rather than checking the hostname only once.
9. Audit added issuers, who approved them, and when metadata changed.

If a product must support many external OPs, design an explicit provider onboarding workflow and separate issuer verification from normal login requests. Never use a browser-supplied URL to establish a new trust relationship directly.

## 10. Caching Metadata and JWKS

Fetching discovery documents and JWKS on every login or request increases latency, introduces network dependencies, and can overload the OP. Caching is necessary, but requires policy.

### Caching Per Issuer

- Cache metadata per verified issuer; never share a single cache key across tenants.
- Cache JWKS per `jwks_uri` bound to the issuer.
- Respect HTTP caching headers such as `Cache-Control`, `ETag`, and `Last-Modified` if supported by the library.
- Enforce an internal maximum TTL to bound how long stale metadata is retained.
- Refresh in a controlled manner upon expiration or when encountering an unknown key.
- Coalesce concurrent refreshes so a wave of tokens with a new `kid` does not trigger a storm of identical requests.
- Never let metadata provided by one tenant overwrite another tenant's cache.

### When the OP Is Temporarily Unavailable

Clients may continue using cached metadata/JWKS within a policy-allowed stale-if-error window if the data is still considered trustworthy and there is no compromise signal. However:

- Never automatically accept an unverified new key.
- Never extend cache lifetimes indefinitely.
- Never fail open if metadata or signatures cannot be checked.
- Apply different time thresholds and risk tolerances for routine logins versus sensitive actions.
- Monitor fetch failures, cache age, and refresh status.

Caching improves fault tolerance, yet stale metadata may not reflect recently revoked endpoints or keys. Balance availability against the ability to revoke trust.

## 11. Signing Key Rotation and Handling Unknown `kid`

An OP may rotate signing keys on a schedule or during an incident. The discovery document generally keeps the same `jwks_uri`, while JWKS contents evolve over time.

### Safe Key Rotation Flow

1. The OP generates a new signing key and publishes its public key in the JWKS.
2. The OP keeps the old key in the JWKS for an appropriate overlap window.
3. The OP begins signing new tokens with the new key and its corresponding `kid`.
4. Upon seeing a token with the new `kid`, the RP refreshes the JWKS in a controlled manner.
5. The RP verifies the token with the new public key after validating key type, `use`, `alg`, and signature.
6. Once old tokens have expired and clock-skew/rollover buffers have passed, the OP may remove the old key from the JWKS.
7. The RP continues caching/refreshing per policy.

### When Encountering an Unknown `kid`

- Never guess a key from another issuer.
- Refresh the JWKS once with coalescing/cooldown controls.
- Search for the `kid` again in the updated JWKS.
- If no suitable key exists, reject the token.
- Never disable signature verification and never accept the token simply because the OP is failing.
- Rate-limit refreshes so an attacker cannot send thousands of JWTs with random `kid` values to force continuous JWKS calls.

Never treat `kid` as a file path, table name, or unsanitized query expression. Handle `kid` as untrusted data.

## 12. Multi-Tenancy and Multiple Issuers

A SaaS application may support multiple organizations, each with its own OP/issuer. Discovery and verification must then be scoped to the tenant.

~~~mermaid
flowchart TD
    R["Login request"] --> L["Identify tenant from trusted config"]
    L --> I{"Is issuer allowed for tenant?"}
    I -->|"No"| D["Reject or require onboarding"]
    I -->|"Yes"| C["Fetch discovery by issuer"]
    C --> M["Cache metadata/JWKS by issuer"]
    M --> V["Verify ID token"]
    V --> Q{"Does iss match tenant issuer?"}
    Q -->|"No"| X["Reject"]
    Q -->|"Yes"| S["Map identity via issuer + sub"]
    S --> A["Create session inside correct tenant"]
~~~

### Multi-Tenant Rules

- Determine the tenant from verified domain/route or configuration; never trust a tenant ID from a form alone.
- Each tenant has an allowed issuer list and corresponding client registrations.
- Cache metadata and JWKS per issuer/tenant.
- Identity keys should use the `issuer + subject` pair; never just `sub` or email.
- Never accept tenant A's ID token within tenant B's transaction.
- Verify audience matches the RP's client ID for that tenant.
- Isolate scopes, role mappings, callbacks, and logout policies per tenant.
- Have a process to revoke trust and local sessions when a tenant is removed or an issuer changes.

The same `sub` value can appear under multiple issuers without representing the same identity. Similarly, the same email can appear in two tenants; that alone is insufficient to auto-merge accounts.

## 13. Common Security Mistakes

| Mistake | Impact | Mitigation |
| --- | --- | --- |
| Trusting an issuer from an unverified request | Attacker chooses a rogue OP and issues forged tokens. | Trust anchor, allowlist, and provider onboarding. |
| Comparing only issuer hostnames | Distinct tenants/paths get treated as the same issuer. | Exact issuer match per OIDC. |
| Fetching JWKS from URL in JWT header | SSRF or attacker-controlled verification keys. | Use `jwks_uri` from trusted metadata; ignore arbitrary URLs in tokens. |
| Accepting any algorithm advertised in metadata | Weak or policy-incompatible algorithms enabled. | Allowlist of algorithms and key types. |
| Unbounded JWKS caching | Old or revoked keys continue being accepted. | TTL, refresh, stale policy, and incident procedure. |
| No key rotation support | Tokens signed with new keys are rejected. | Bounded unknown-`kid` refresh and key overlap. |
| Refreshing JWKS for every unknown `kid` | DoS / traffic amplification against the OP. | Cooldown, request coalescing, and rate limiting. |
| Trusting endpoints from arbitrary metadata | SSRF or sending requests to malicious hosts. | Trusted issuers, egress controls, HTTPS, and endpoint validation. |
| Unchecked redirects when fetching metadata | Requests redirected to internal addresses or untrusted hosts. | Disable/limit redirects and re-validate destinations. |
| Sharing caches across issuers | One tenant's keys/metadata applied to another tenant. | Namespace caches by exact issuer. |
| Treating discovery as authentication | Client creates sessions without verifying ID tokens. | Perform full OIDC authentication and token validation. |
| Using metadata to auto-register clients | Unapproved client registrations created. | Separate discovery from dynamic client registration. |

## 14. Implementation Example for a Learning Platform

Suppose Learning Platform allows universities to sign in using their own IdPs. Each university has an administrator-verified issuer bound to a tenant.

### 14.1 Onboarding an Issuer

1. The tenant administrator supplies an issuer identifier via an onboarding workflow.
2. The system verifies the issuer belongs to allowed domains/providers and verifies administrative authority.
3. The backend fetches the discovery document over HTTPS with timeouts, response-size limits, and egress policies.
4. The backend checks that `issuer` in the document matches the requested issuer exactly.
5. The backend verifies endpoints, algorithms, response types, and minimum capabilities required by the application.
6. The system stores the verified metadata with timestamp, version, cache policy, and approver.
7. The system fetches JWKS as needed, verifies suitable keys, and caches them per issuer.
8. The RP registers client/callbacks through the OP's administrative workflow; discovery does not automatically create client registrations.

### 14.2 Learner Login

1. The learner chooses a university or accesses an identified tenant.
2. The application retrieves the issuer from the tenant registry.
3. The RP uses cached metadata or refreshes per policy to find the authorization endpoint.
4. The RP creates `state`, `nonce`, and a PKCE verifier, then redirects the browser to the OP.
5. The OP authenticates the learner and returns an authorization code.
6. The RP exchanges the code at the token endpoint published by discovery.
7. The RP extracts `kid` from the ID token and selects the public key from the JWKS cache; on unknown `kid`, performs a bounded refresh.
8. The RP verifies signature, issuer, audience, `nonce`, expiration, and claims per OIDC.
9. The RP maps the identity via `issuer + subject` and confirms the account belongs to the right tenant.
10. The RP rotates the session ID and creates a local session with permissions governed by Learning Platform.

### 14.3 When the OP Rotates Keys

If the OP publishes a new key, the RP refreshes the JWKS per policy and verifies tokens with the new key after validation. If a signing key is suspected compromised, administrators may need to suspend the issuer, revoke trust, terminate affected local sessions, and investigate issued tokens. Caching must never preserve a compromised key indefinitely simply to keep logins working.

## 15. Testing Discovery and JWKS

| Scenario | Test Action | Expected Result |
| --- | --- | --- |
| Valid discovery document | Fetch metadata from configured issuer. | Parses successfully and issuer matches exactly. |
| Metadata with different issuer | Alter `issuer` field in response. | Client rejects metadata. |
| Discovery over HTTP | Configure production issuer with HTTP. | Rejected under HTTPS policy. |
| Missing required fields | Omit mandatory metadata per active profile. | Client rejects or marks provider incompatible. |
| Invalid endpoints | Metadata points token/JWKS to policy-forbidden scheme or host. | Endpoints not used; configuration error logged. |
| Redirect to internal network | Metadata URL redirects to loopback/private address. | Fetcher blocks destination and never reaches internal network. |
| Oversized or hanging response | Return oversized metadata or stall connection. | Timeout/size limit triggers; resources not exhausted. |
| Valid JWKS | Provide key compatible with allowlisted algorithm. | Token verifies if other claims are valid. |
| Unknown `kid` | Token uses new `kid` absent from cache. | Bounded JWKS refresh; verifies if new key is valid. |
| Nonexistent unknown `kid` | Still absent after refresh. | Token rejected. |
| Incompatible key in JWKS | Key type/`use`/`alg` incompatible. | Key not selected. |
| Key rotation | OP publishes new key and signs new tokens. | RP updates cache and verifies per workflow. |
| Two-tenant caching | Two issuers share identical `kid` with different public keys. | Never mix keys between tenants. |
| DNS rebinding/SSRF | Host resolves to private IP after initial check. | Egress control blocks internal destination access. |
| OP outage | Discovery/JWKS endpoint temporarily unreachable. | Bounded stale policy applied; unverified keys never accepted. |
| Wrong issuer token | ID token validly signed but `iss` mismatches tenant. | RP rejects. |
| Wrong audience token | ID token not intended for current client. | RP rejects. |
| Modified discovery endpoints | New metadata changes authorization/token/JWKS endpoints. | Apply refresh policy, audit, and require approval if change exceeds trust policy. |

## 16. Implementation Checklist

- [ ] Issuer originates from trust configuration or a controlled onboarding workflow.
- [ ] Discovery URI is constructed properly from the issuer identifier per OIDC Discovery.
- [ ] Production enforces HTTPS and TLS verification.
- [ ] Metadata `issuer` matches the requested issuer exactly.
- [ ] Endpoints are validated against policy; arbitrary URLs from requests or token headers are never fetched.
- [ ] Metadata and JWKS are cached per issuer/tenant.
- [ ] TTL, refresh, cooldown, request coalescing, and stale-if-error policies are configured.
- [ ] Unknown `kid` triggers only a bounded refresh; signature verification is never bypassed.
- [ ] Algorithms and key types are allowlisted; `use`/`alg`/`kid` compatibility is checked.
- [ ] Key rollover, key compromise, and trust revocation procedures exist.
- [ ] SSRF protection, egress controls, redirect policies, timeouts, and response-size limits are in place.
- [ ] Multi-tenancy isolates `issuer + subject`, audiences, and caches.
- [ ] Discovery is kept distinct from dynamic client registration, UserInfo, and OAuth metadata.
- [ ] After discovery, full ID token verification is still performed: signature, `iss`, `aud`, `exp`, `nonce`, and policy.
- [ ] Monitoring tracks metadata age, JWKS refreshes, unknown `kid`, TLS errors, and provider outages.
- [ ] Tests cover malformed metadata, malicious endpoints, key rotation, issuer mismatch, and outages.

## 17. Self-Check

**Q1.** What problem does OIDC Discovery solve?

**Answer:** It provides an RP with OP metadata—such as issuer, authorization endpoint, token endpoint, JWKS URI, and protocol capabilities—so the client can integrate according to published configuration.

**Q2.** Does successfully fetching a discovery document mean the user is logged in?

**Answer:** No. Discovery only discovers provider configuration. The user must still go through the authorization/authentication flow and the RP must verify the ID token.

**Q3.** Why must `issuer` in metadata and the `iss` claim match exactly?

**Answer:** The issuer identifies the issuing authority. Hostname-only matching or stripping paths can cause tokens from another tenant/provider to be mistakenly accepted.

**Q4.** What is JWKS used for?

**Answer:** JWKS publishes JSON Web Keys, typically public keys, so an RP can select keys and verify ID token signatures for a trusted issuer.

**Q5.** If a JWT header contains `jku` pointing to an attacker's URL, should the RP fetch keys from it?

**Answer:** No. The RP must use the JWKS URI obtained from the discovery metadata of a trusted configured issuer, never an arbitrary key source from an unverified token.

**Q6.** Why shouldn't JWKS be refreshed continuously on every unknown `kid`?

**Answer:** An attacker can send many tokens with random `kid` values to cause traffic amplification and DoS. Perform only bounded refreshes, coalesce requests, and reject if the key still does not exist.

**Q7.** How do discovery and dynamic client registration differ?

**Answer:** Discovery reads metadata to learn which endpoints/features a provider supports. Dynamic client registration creates or updates a client registration and requires separate authorization.

**Q8.** Where does SSRF risk appear in discovery?

**Answer:** The backend might fetch a user-supplied issuer URL. An attacker could cause the server to access loopback, private networks, or cloud metadata endpoints; allowlists, egress controls, DNS/redirect validation, and request limits are required.

**Q9.** When an OP rotates signing keys, how should the RP handle it?

**Answer:** The OP publishes the new public key with an appropriate overlap window. The RP performs a bounded JWKS refresh when needed, selects keys by `kid`, and checks key/algorithm compatibility; never disable signature checks when a key is not found.

**Q10.** In a multi-tenant system, can JWKS be cached by `kid` alone?

**Answer:** No. `kid` values can collide across issuers. Caches and identities must be scoped to the issuer/tenant; account identity is normally based on the `issuer + subject` pair.

## Key Takeaways

**Discovery** helps an OIDC client locate an OpenID Provider's metadata and JWKS address so it knows how to initiate flows, call endpoints, and verify signatures. Trust begins with a configured or onboarded issuer; the client must match the issuer exactly, validate endpoints, and use only public keys retrieved from the JWKS URI bound to that issuer.

Metadata/JWKS must be cached per issuer, refreshed in a bounded way, support key rotation, and handle outages per policy. Never trust arbitrary URLs from requests or JWT headers, never let discovery become an SSRF vector, never share caches across tenants, and never confuse discovery with authentication or dynamic registration. **Discovery supplies configuration to establish trust; the RP must still verify every ID token completely and enforce access decisions according to application policy.**

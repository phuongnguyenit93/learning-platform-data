# Trusted JWKS Sources and Issuer Binding

In **Security - JSON Web Token (JWT)** systems, the public key used to verify a signature must come from the exact issuer the application has decided to trust. A JWK can be completely valid mathematically and still belong to an attacker. Security therefore does not end at fetching a JWKS or finding a `kid`: the verifier must establish and maintain an explicit trust binding across the **issuer**, **issuer metadata**, **JWKS URI**, **key set**, and **token acceptance policy**.

This lesson belongs to the **Keys and JWKS** chapter of the **SECURITY_TOKEN_SECURITY_JWT** module. Its content applies to JWT security in general, independent of programming language, platform, and framework.

## 1. Objectives and Trust Model

After this lesson, the reader will be able to:

1. Distinguish identifying an issuer from verifying a signature and granting access.
2. Establish a JWKS source from trusted configuration or authenticated metadata discovery.
3. Bind `iss` to the right metadata, `jwks_uri`, and key set.
4. Identify threats such as issuer injection, JWKS substitution, SSRF, redirect abuse, cache poisoning, and cross-tenant confusion.
5. Design metadata updates, key rotation, and key revocation without unintentionally expanding the trust domain.

A typical trust model:

~~~mermaid
flowchart TD
    A["Trusted configuration / Trust anchor"] --> B["Permitted issuer"]
    B --> C["Authenticated metadata endpoint"]
    C --> D["Metadata issuer matches exactly"]
    D --> E["jwks_uri inside metadata"]
    E --> F["JWKS fetched over secure channel"]
    F --> G["Valid JWK, right purpose and algorithm"]
    G --> H["Verify JWT signature"]
    H --> I["Check iss, aud, exp, nbf, and token profile"]
    I --> J["Application policy / access control"]
~~~

Each arrow represents a constraint that must be controlled. If the initial source is untrusted, every downstream step can execute technically without error yet still verify an attacker's token.

## 2. Distinguishing Frequently Conflated Concepts

| Concept | Question Answered | What It Does Not Self-Prove |
| --- | --- | --- |
| **Issuer (`iss`)** | Who does the token claim issued it? | An unverified `iss` value inside a token does not prove issuer identity. |
| **Trust anchor / trusted config** | Which issuers does the app trust and where does authentication start? | Does not prove an individual token is valid. |
| **Metadata endpoint** | Which endpoints and capabilities does the issuer advertise? | Metadata fetched from an untrusted source does not create trust. |
| **`jwks_uri`** | Where are the JWK keys retrieved? | A URL does not prove the returned content belongs to a valid issuer. |
| **JWKS** | Which JWKs are currently published? | Not a list of active JWTs or user permissions. |
| **`kid`** | Which JWK is the candidate for the token? | Not an issuer identity or authentication proof. |
| **Valid signature** | Was the JWS signed by the matching key without tampering? | Does not prove audience, validity period, token type, or authorization. |

**Issuer** is the protocol identifier of the token-issuing party. **Trust anchor** is the basis the application relies upon to decide which issuers may participate. A trust anchor may be administrator-configured settings, an organization-approved issuer list, or an identity federation mechanism with its own validation rules. Never treat an arbitrary `iss` string from a token as a trust anchor.

## 3. Binding `iss` to Trusted Configuration

The `iss` claim in a JWT is an issuer identifier string. For any system, you must define precisely which issuers are accepted, including scheme, host, path, and matching rules required by the applicable profile.

Example trust registry:

~~~yaml
trustedIssuers:
  - issuer: "https://id.example.test/tenant-a"
    metadataType: "oidc"
    discoveryUri: "https://id.example.test/tenant-a/.well-known/openid-configuration"
    expectedAudience:
      - "billing-api"
    allowedJwsAlgorithms:
      - "RS256"
    tokenProfile: "access-token"
~~~

This is an illustrative configuration. Actual discovery addresses depend on the protocol and issuer deployment. What matters is that the application already knows the allowed issuers and where discovery starts.

### 3.1. Exact Issuer Matching

In profiles such as OpenID Connect, the `issuer` value in metadata must match both the expected issuer and the ID Token's `iss` exactly. When checking issuer values:

- Do not alter host or path casing arbitrarily.
- Do not add or strip a trailing `/` arbitrarily.
- Do not drop tenant or realm path segments.
- Do not switch schemes between `http` and `https`.
- Do not substitute the domain of `jwks_uri` for the issuer.
- Do not treat two similar-looking issuer strings as equivalent by guesswork.

Examples:

| Value | Treat Automatically as Same Issuer? | Reason |
| --- | --- | --- |
| `https://id.example.test/tenant-a` | Original value | Registered issuer. |
| `https://id.example.test/tenant-a/` | Do not normalize into the original value | Different issuer string; a trailing `/` can carry profile-defined significance. |
| `http://id.example.test/tenant-a` | No | Different scheme and channel protection level. |
| `https://id.example.test/tenant-b` | No | Different tenant/path. |
| `https://other.example.test/tenant-a` | No | Different host. |

Do not write custom URL normalization functions to collapse distinct values into a single issuer. Apply the exact matching rules of the standard/profile in use and configure exact issuer strings.

### 3.2. Can `iss` Be Read Before Verification?

Multi-issuer systems sometimes need to read the unverified payload to select which configuration applies. This is acceptable **only as a lookup step**:

1. Parse `iss` without trusting its content.
2. Perform an exact lookup in the configured issuer registry.
3. If no match exists, reject the token.
4. If found, use only the metadata/JWKS endpoint bound to that registry entry.
5. Verify the signature, then re-verify that the authenticated `iss` matches the configured issuer.

Never use an unverified `iss` to provision a new tenant, auto-register an issuer, fetch an arbitrary URL, or expand the trust anchor list.

## 4. Discovery Starting Points: Static Configuration and Metadata

There are two common ways to establish key sources.

### 4.1. Static Configuration

The application is directly configured with the issuer and JWKS URI:

~~~yaml
issuer: "https://identity.example.test/"
jwksUri: "https://identity.example.test/keys/current"
allowedAlgorithms:
  - "RS256"
audience:
  - "orders-api"
~~~

Suitable when:

- The number of issuers is small and centrally governed.
- Key endpoints rarely change or are controlled via deployment pipelines.
- The environment requires pinning key sources explicitly without dynamic discovery.

The risk is configuration drift if an issuer changes endpoints, switches domains, or deploys a new tenant. A change-management, testing, and approval process is required.

### 4.2. Discovery via Metadata

Instead of configuring `jwks_uri` directly, the application starts from a trusted issuer, retrieves metadata per the relevant standard, validates the metadata, and extracts the advertised `jwks_uri`.

Advantages:

- Issuer endpoints and capabilities are published in a standard format.
- The JWKS URI can change without reconfiguring every verifier, provided discovery and metadata stay within the approved trust boundary.
- Supports multi-provider and multi-issuer ecosystems.

Risks:

- Discovery initiated from an untrusted issuer can become SSRF or lead to a rogue key source.
- Tampered metadata can redirect verifiers to an attacker's JWKS.
- Syntactically valid metadata may still violate application policy.

**Discovery is a mechanism for retrieving metadata, not for establishing trust automatically.** The trust anchor must be established before discovery.

## 5. OAuth Authorization Server Metadata and OpenID Connect Discovery

These two common mechanisms serve similar purposes, yet their metadata URL construction rules differ. Do not mix the two URL-building rules.

### 5.1. OAuth 2.0 Authorization Server Metadata — RFC 8414

RFC 8414 defines metadata for an OAuth 2.0 Authorization Server. Metadata includes an `issuer` member and may advertise `jwks_uri` along with other endpoints and capabilities.

For an issuer with a path component, RFC 8414 inserts `/.well-known/oauth-authorization-server` **between the authority and the issuer's path**.

Example:

~~~text
Issuer:
https://as.example.test/tenant-a

Metadata endpoint per RFC 8414:
https://as.example.test/.well-known/oauth-authorization-server/tenant-a
~~~

If the issuer has no path:

~~~text
Issuer:
https://as.example.test

Metadata endpoint:
https://as.example.test/.well-known/oauth-authorization-server
~~~

After fetching metadata, the client/verifier must check that the `issuer` member exactly matches the issuer used to construct the metadata request. Never accept metadata merely because the server returned HTTP 200 or valid JSON.

### 5.2. OpenID Connect Discovery 1.0

OpenID Connect Discovery publishes an OpenID Provider Configuration. The standard endpoint appends `/.well-known/openid-configuration` to the issuer.

Example:

~~~text
Issuer:
https://id.example.test/tenant-a

OpenID Provider Configuration:
https://id.example.test/tenant-a/.well-known/openid-configuration
~~~

OpenID Provider metadata includes `issuer` and `jwks_uri`. The client must confirm that `issuer` in the provider metadata exactly matches the expected issuer. When processing an ID Token, the `iss` claim must likewise match the verified issuer.

### 5.3. Comparing URL Construction Rules

| Mechanism | Well-Known Path Placement | Example for Issuer with Path |
| --- | --- | --- |
| OAuth AS Metadata — RFC 8414 | Inserted after authority, before issuer path | `https://as.example.test/.well-known/oauth-authorization-server/tenant-a` |
| OpenID Connect Discovery | Appended `/.well-known/openid-configuration` after issuer | `https://id.example.test/tenant-a/.well-known/openid-configuration` |

Do not construct endpoints by habitual string concatenation. Follow the exact rules of the protocol, verify metadata `issuer`, and accept results strictly within the configured trust boundary.

### 5.4. `jwks_uri` in Metadata

`jwks_uri` is the URI where the Authorization Server / OpenID Provider publishes its JWK Set. The verifier must:

- Authenticate that metadata came from a trusted issuer.
- Validate that `jwks_uri` is a valid URI per profile and uses HTTPS in secure deployments.
- Record the mapping issuer -> metadata -> `jwks_uri`.
- Enforce network, redirect, timeout, and response-size policies.
- Never extract `jwks_uri` from a metadata document whose `issuer` mismatches.

Do not require `jwks_uri` to share the exact same host as the issuer if the specification/provider permits a separate endpoint. Some systems host keys on a CDN or dedicated domain. Instead, validate the URI advertised inside authenticated metadata and enforce environment-appropriate allowlist/egress policies.

## 6. Validating Metadata Before Trusting `jwks_uri`

Metadata is a link in the trust chain. A baseline validation sequence:

1. Select the issuer from the trust registry.
2. Construct the metadata URL per the exact discovery standard.
3. Send the request over HTTPS, verifying certificate and hostname.
4. Control redirects and destination network addresses.
5. Parse JSON with a strict parser; reject malformed data or duplicate member names if the parser does not guarantee consistent handling.
6. Confirm `issuer` in metadata exactly matches the selected issuer.
7. Confirm `jwks_uri` exists, is valid, and complies with policy.
8. Store metadata along with retrieval timestamp, cache validators, and source configuration.
9. Only then fetch the JWKS from the accepted URI.

HTTPS protects the connection to the endpoint and authenticates the server's hostname. However, HTTPS **does not prove** the issuer is authorized by the application. Trust anchor and issuer matching remain mandatory.

### 6.1. Must Metadata Be Digitally Signed?

In standard OAuth/OIDC flows, metadata and JWKS are typically distributed over HTTPS without a separate JOSE signature wrapping each metadata or JWKS document. TLS and the trust anchor provide channel protection and configured origin authentication.

Some federation profiles use signed entity statements or signed metadata. When implementing such profiles, verify signatures, trust chains, and federation policies per the specification. Neither assume all JWKS carry signatures nor skip signature checks where the active profile mandates them.

## 7. Fetching JWKS Safely

Once `jwks_uri` is validated, the verifier fetches the JSON Web Key Set. This remains a risky network request and must be constrained.

### 7.1. HTTP and Network Controls

- Use HTTPS; validate hostname and certificate chain.
- Permit only policy-approved URL schemes and ports (typically allowed HTTPS ports).
- Inspect every redirect hop; disallow redirects to internal, loopback, link-local, or non-allowlisted hosts.
- Enforce connect/read timeouts, retry caps, and response-body limits.
- Control DNS resolution and egress to mitigate SSRF, DNS rebinding, and internal service access.
- Limit the number of JWKs in a response and the size of individual members.
- Never transmit unnecessary credentials or secrets to the JWKS endpoint.
- Log source errors and timestamps without logging private keys or sensitive data.

Not every system can use a static host allowlist when providers rely on CDNs. Domain/egress allowlists scoped per provider can be used, while still validating redirects, resolved IPs, and network policies; never apply a rule like "if the metadata URL was valid, all redirects are valid."

### 7.2. Validating JWKS Content

After retrieval:

1. JSON must parse as an object containing a `keys` array per RFC 7517.
2. Bound JWK count and payload size.
3. Validate each JWK's `kty`, required parameters, data types, and Base64url encoding.
4. Neither publish nor accept private material on a public JWKS endpoint.
5. Handle duplicate `kid` values per policy; never pick arbitrarily.
6. Validate `use`, `key_ops`, and `alg` metadata if present.
7. Ignore or reject unsupported key types per policy; never enable new algorithms merely because a new key appeared in the JWKS.

### 7.3. A Valid JSON JWKS Can Still Be Untrusted

JSON syntax may be completely valid and keys mathematically sound, yet if the JWKS comes from an endpoint not bound to a trusted issuer, it must not be used to verify tokens. Format validation and origin authentication are two independent layers.

## 8. Mapping Issuer -> Metadata -> JWKS -> JWK

Verifiers should store explicit bindings rather than a global flat list of keys.

| Issuer | Metadata Source | Validated `jwks_uri` | `kid` Scope |
| --- | --- | --- | --- |
| `https://id.example.test/tenant-a` | OIDC Discovery tenant-a | Endpoint from tenant-a metadata | Only tenant-a JWKS |
| `https://id.example.test/tenant-b` | OIDC Discovery tenant-b | Endpoint from tenant-b metadata | Only tenant-b JWKS |
| `https://as.example.test/tenant-c` | RFC 8414 metadata tenant-c | Endpoint from tenant-c metadata | Only tenant-c JWKS |

In caches, entry keys should not consist solely of `kid`. A suitable composite key can include:

~~~text
issuer identifier
    + metadata configuration/version
    + jwks_uri
    + kid
    + token profile / key purpose
~~~

This prevents identical `kid` strings across two issuers or environments from being used interchangeably.

## 9. Binding JWKS to the Right Issuer in Multi-Tenant Systems

Consider two tenants using the same provider:

| Property | Tenant A | Tenant B |
| --- | --- | --- |
| Issuer | `https://id.example.test/tenant-a` | `https://id.example.test/tenant-b` |
| Discovery | OpenID Provider endpoint tenant A | OpenID Provider endpoint tenant B |
| JWKS | Key set A | Key set B |
| Audience | `tenant-a-api` | `tenant-b-api` |

Even on the same host, each tenant is a distinct issuer when identifiers differ. Never:

- Strip the tenant path when comparing `iss`.
- Use tenant A's JWKS to verify tenant B's tokens.
- Share cache keys indexed solely by `kid`.
- Accept a tenant A token at a tenant B API simply because the signature is valid.
- Let a tenant submit an arbitrary `jwks_uri` and force the verifier to fetch it.

After signature verification, the verifier must check `iss` and `aud` against the selected tenant/context. If the application derives tenant context from a session or authenticated route, the token must match that tenant.

## 10. Caching Metadata and JWKS

Metadata and JWKS change when issuers rotate keys or migrate endpoints. Caching lowers latency and network dependency, but improper caching extends trust in stale data.

### 10.1. Metadata Caching

Metadata caches should be keyed by issuer and metadata URL. Techniques include:

- HTTP `Cache-Control` and `max-age` governed by policy.
- `ETag`/`If-None-Match` or `Last-Modified`/`If-Modified-Since`.
- An internal maximum TTL cap, even if the server returns an excessively long TTL.
- Tracking last successful fetch time and maximum staleness limit.
- Controlled metadata update handling when endpoints change.

If updated metadata changes `jwks_uri`, do not switch automatically to the new endpoint without re-validating `issuer`, scheme, redirects, and network policy. An endpoint change alters the trust chain and must be audited.

### 10.2. JWKS Caching

- Cache by issuer and `jwks_uri`, never solely by `kid`.
- Honor HTTP cache directives while enforcing internal maximum TTL/staleness caps.
- Use conditional requests to save bandwidth when supported by the endpoint.
- Cap cache entry counts, JWK counts, issuer counts, and lifetimes.
- Provide a mechanism to evict revoked keys even before JWKS cache TTL expires.
- Do not let an error response or empty payload overwrite a valid cache unless confirmed by policy.

### 10.3. When Endpoints Are Temporarily Unreachable

Policy must differentiate states:

| State | Handling |
| --- | --- |
| Metadata/JWKS cache within trust window, no revocation signal | May continue using within the defined stale-cache limit. |
| Metadata cache expired and new metadata cannot be authenticated | Do not update trust mappings from unauthenticated sources; apply approved staleness limits and risk policy. |
| New `kid` missing from cache and JWKS endpoint failing | No trusted key available to verify the new token; reject the token. |
| Key compromise notice received | Block the key even while cache is unexpired; trigger emergency revocation. |

Never rely on stale caches indefinitely just to maintain availability. Maximum staleness must be decided based on risk, token class, and emergency-update capabilities.

## 11. Updating Metadata and Changing `jwks_uri`

Changing a JWKS URI can be legitimate—for example, when an issuer moves to new infrastructure or a CDN. Nevertheless, it modifies the key delivery source and requires a clear workflow.

A controlled process:

1. Fetch new metadata from the endpoint bound to the trusted issuer.
2. Verify TLS, redirects, and exact `issuer` match.
3. Verify the new `jwks_uri` is valid and complies with network policy.
4. Record the old and new endpoints, timestamp, and reason for change.
5. Test-fetch the new JWKS and verify structure and public keys.
6. Assess overlap duration, caches, and consumers still using the old endpoint.
7. Update the mapping per policy, monitor verification errors, and maintain a controlled rollback option.

If the new metadata has a different `issuer` than configured, reject it. Never treat it as a valid domain change merely because it belongs to the same organization or brand.

## 12. Key Rotation Within the Trust Chain

Key rotation and changing the JWKS URI are two different operations:

- **Key rotation:** the issuer keeps the JWKS source and rotates public keys within the key set.
- **JWKS URI change:** the issuer changes the URL distributing the key set; the network source changes.
- **Issuer change:** changing the issuer identifier; this modifies the trust anchor and requires separate approval and migration.

Typical key rotation workflow:

1. Generate a new key, assign a new `kid`, and protect private material.
2. Publish the new public JWK at the existing JWKS (or validated URI).
3. Wait for verifiers to fetch the new key; monitor caches and readiness.
4. Switch the issuer to sign with the new key.
5. Retain the old public key long enough to verify valid existing tokens.
6. Remove the old public key and refresh caches after the transition window.
7. Revoke signing permissions and destroy old private material per policy.

Never reuse an old key's `kid` for a new key. Never use a JWKS URI change to bypass rotation procedures or obscure key changes.

## 13. Emergency Revocation and Trust Mapping Changes

When a private key leaks, a JWKS endpoint is hijacked, or metadata is tampered with:

1. Identify the affected issuer, metadata URL, JWKS URI, `kid`, and consumers.
2. Revoke administrative access to the compromised endpoint/metadata or usage permissions for the private key.
3. Block the affected `kid` at verifiers; refresh caches and propagate emergency signals to consumers.
4. If metadata/JWKS URI was tampered with, revert to a verified trust mapping or approved emergency configuration.
5. Generate a new key in a trusted environment, publish its public key, and resume signing.
6. Reject tokens signed by the compromised key per policy, including unexpired tokens.
7. Inspect backups, logs, access permissions, and the root cause of unauthorized modification.

Do not simply remove a public key from the JWKS and assume all verifiers have stopped trusting it. Stale caches, local configurations, and key copies may persist. Maintain a consumer inventory and verifiable revocation mechanisms.

## 14. Threat Model: Ways a JWKS Source Can Be Substituted

| Threat | Exploitation Condition | Impact | Control |
| --- | --- | --- | --- |
| Issuer injection | Trusting unverified `iss` as an arbitrary URL | Verifier fetches attacker's metadata/JWKS | Approved issuer registry; exact `iss` lookup only. |
| JWKS substitution | Endpoint or metadata is tampered with | Attacker's public key verifies forged tokens | HTTPS, trust anchor, issuer match, endpoint controls, and auditing. |
| SSRF via `jku`/`x5u` | Token controls fetch URL | Access to internal services or cloud metadata | Never fetch arbitrary URLs; egress policy and redirect validation. |
| Redirect abuse | JWKS endpoint redirects to another host | Bypasses network boundary or fetches rogue keys | Validate every redirect hop and restrict destinations. |
| DNS rebinding | Host resolves to an internal IP | Request hits unintended internal resource | Control DNS resolution / target IPs and egress. |
| Metadata issuer mismatch | Metadata returns a different issuer | Mixes two trust domains | Exact `issuer` match; reject on mismatch. |
| Cross-tenant key confusion | Lookup relies solely on `kid` | Tenant A token verified using tenant B key | Cache and look up per issuer/tenant/profile. |
| Cache poisoning | Forged JWKS response enters cache | Subsequent requests keep trusting rogue keys | Authenticate source before caching; never cache error payloads; audit cache updates. |
| Stale-key trust | Cache retains revoked key | Tokens signed with compromised key continue to be accepted | Bounded TTL/staleness and emergency revocation channel. |
| Key disclosure | Private JWK is published | Attacker signs tokens or decrypts data | Public-only schema checks; protect private material. |

## 15. Pseudocode for Building the Trust Chain

The pseudocode below illustrates starting from a trusted issuer and binding metadata/JWKS:

~~~text
function resolveTrustedJwks(untrustedIssuerValue, trustRegistry):
    issuerConfig = trustRegistry.findExactIssuer(untrustedIssuerValue)
    if issuerConfig is null:
        reject("issuer is not configured")

    metadataUrl = buildDiscoveryUrl(
        issuerConfig.issuer,
        issuerConfig.discoveryProtocol
    )

    metadataResponse = secureHttpGet(
        metadataUrl,
        requireHttps = true,
        validateTls = true,
        validateRedirectTargets = true,
        enforceEgressPolicy = true,
        responseSizeLimit = configuredLimit
    )

    metadata = parseStrictJson(metadataResponse)
    if metadata.issuer != issuerConfig.issuer:
        reject("metadata issuer mismatch")

    jwksUri = validateTrustedJwksUri(
        metadata.jwks_uri,
        issuerConfig.networkPolicy
    )

    jwksResponse = secureHttpGet(
        jwksUri,
        requireHttps = true,
        validateTls = true,
        validateRedirectTargets = true,
        enforceEgressPolicy = true,
        responseSizeLimit = configuredLimit
    )

    jwks = parseAndValidateJwks(jwksResponse)
    cache.store(
        issuer = issuerConfig.issuer,
        metadataUrl = metadataUrl,
        jwksUri = jwksUri,
        jwks = jwks,
        expiration = boundedHttpCacheLifetime(jwksResponse)
    )
    return jwks
~~~

This is conceptual pseudocode. `buildDiscoveryUrl` must follow the exact rules of OAuth AS Metadata or OpenID Connect Discovery rather than one generic URL-joining routine across protocols. `secureHttpGet` and `validateTrustedJwksUri` must enforce real network policies.

## 16. End-to-End Example: Verifying an OIDC Issuer's Token

Suppose an application has registered the issuer:

~~~text
Expected issuer:
https://login.example.test/realms/finance

Expected audience:
finance-api

Allowed algorithm:
RS256
~~~

**Step 1 — Discovery**

The application constructs the OpenID Provider Configuration URL per OIDC rules:

~~~text
https://login.example.test/realms/finance/.well-known/openid-configuration
~~~

Returned metadata (abbreviated):

~~~json
{
  "issuer": "https://login.example.test/realms/finance",
  "jwks_uri": "https://keys.example.test/finance/jwks.json",
  "id_token_signing_alg_values_supported": ["RS256"]
}
~~~

The verifier checks that `issuer` matches the expected value exactly. A `jwks_uri` on a different host than the issuer can be legitimate once metadata is authenticated and permitted by network policy; never automatically trust arbitrary hosts or redirects.

**Step 2 — Fetch JWKS**

The JWKS returns the public JWK:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "finance-sign-2026-01",
      "use": "sig",
      "alg": "RS256",
      "n": "<BASE64URL_RSA_MODULUS>",
      "e": "AQAB"
    }
  ]
}
~~~

The verifier checks structure, RSA public parameters, and metadata. No private material is present.

**Step 3 — Receive JWT**

Header:

~~~json
{
  "typ": "JWT",
  "alg": "RS256",
  "kid": "finance-sign-2026-01"
}
~~~

The verifier selects the key from the JWKS bound to the registered issuer, then verifies the signature using the RSA public key and the `RS256` allowlist.

**Step 4 — Validate Claims**

~~~json
{
  "iss": "https://login.example.test/realms/finance",
  "aud": "finance-api",
  "exp": 1893456000,
  "nbf": 1893452400,
  "sub": "user-123"
}
~~~

Timestamps here are illustrative data only. The verifier must validate `exp` and `nbf` against system time with bounded clock skew, and verify `iss`/`aud` per profile. Only after every condition passes is the token accepted.

## 17. JWKS Source Review Checklist

**Trust anchor and issuer**

- [ ] Issuer is approved or registered in the trust registry.
- [ ] Unverified `iss` is used strictly for lookup, never triggering dynamic trust.
- [ ] Exact issuer matching follows standard/profile rules; no ad-hoc normalization.
- [ ] Separate policies exist per tenant, environment, and token profile.

**Discovery and metadata**

- [ ] Uses the exact URL construction rules of RFC 8414 or OpenID Connect Discovery.
- [ ] Metadata is fetched over HTTPS with TLS verified.
- [ ] `issuer` member matches the expected issuer exactly.
- [ ] `jwks_uri` is valid, bound to trusted metadata, and complies with network policy.
- [ ] Metadata/endpoint changes are logged and governed.

**Fetching and processing JWKS**

- [ ] Redirects, DNS, destination IPs, timeouts, response size, and egress are controlled.
- [ ] Arbitrary `jku`/`x5u` URLs from tokens are never fetched.
- [ ] JSON/JWKS is parsed and validated for members, key count, parameters, and absence of private material.
- [ ] Cache keys are bound to issuer/JWKS URI, not solely `kid`.
- [ ] Bounded TTL/staleness limits and emergency revocation mechanisms are in place.

**JWT verification**

- [ ] Key selection enforces issuer and profile scope before matching `kid`.
- [ ] Algorithm is in the allowlist and compatible with the JWK.
- [ ] Signature is valid over the original signing input.
- [ ] `iss`, `aud`, `exp`, `nbf`, and application permissions are validated.

## 18. Reference Standards

- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS structure and key set publication.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JWS header, signatures, and `jku`, `jwk`, `x5u` parameters.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `iss` claim and JWT structure.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): metadata discovery, well-known URL rules, and `jwks_uri`.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): OpenID Provider Configuration and issuer validation.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): issuer, audience, and algorithm validation, and preventing token substitution.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth 2.0 security best practices.

**Remember:** trust the issuer first, discover metadata from that exact issuer, verify `issuer` inside metadata, and only then trust `jwks_uri` and the JWKS. TLS protects the transport connection; trust registries and issuer binding determine who is permitted to be trusted. Every key selection, cache, and rotation step must preserve that trust boundary.

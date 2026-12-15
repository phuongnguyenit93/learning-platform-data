# Discovery, Issuer Metadata, and Trusted JWKS Endpoints

## 1. Why Does a Resource Server Need Discovery?

In an OAuth 2.0 and OpenID Connect (OIDC) system, an API that needs to verify tokens typically must know in advance:

- Which issuer is trusted?
- Where does the issuer publish its metadata?
- From which address does the API obtain public keys to verify JWT signatures?
- Which endpoints and protocol capabilities belong to the Authorization Server or OpenID Provider?
- When signing keys change, how does the API update to the new keys?

If every service manually configures issuers, key addresses, and endpoints, configurations can drift out of sync or become stale. **Discovery** provides a structured way to publish metadata so clients and resource servers can locate required information from an already-trusted issuer.

Example of a JWT access token:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-514",
  "aud": "https://api.example.test/billing",
  "exp": 1900003600
}
~~~

Upon receiving the token, the Billing API must verify its signature. The API can obtain public keys from a JSON Web Key Set (JWKS) published by the issuer. However, the API must not look up an arbitrary key URL merely because the token or request claims that URL is trusted. The API needs an initial **trust anchor** determining which issuers are permitted and how to retrieve that issuer's metadata.

Core rule:

> **Discovery is only safe when starting from an already-trusted issuer. Received metadata and JWKS must be validated against trust policy before being used to verify tokens.**

This article falls within the general Security scope of OAuth 2.0, OpenID Connect, and JWT. The content applies to clients, API Gateways, resource servers, and distributed services, independent of any specific programming language or framework.

## 2. Concepts to Distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| **Issuer** | Party issuing tokens and responsible for the claims inside them. | https://identity.example.test |
| **Issuer identifier** | URI identifier of the issuer; must be matched per the corresponding contract and standard. | Configured iss value. |
| **Discovery endpoint** | Address returning metadata of the OpenID Provider or Authorization Server. | /.well-known/openid-configuration |
| **Issuer metadata** | Document describing the issuer and endpoints/capabilities published by the issuer. | issuer, authorization_endpoint, token_endpoint, jwks_uri. |
| **JWKS URI** | Endpoint providing the JSON Web Key Set. | https://identity.example.test/keys |
| **JWKS** | JSON Web Key Set containing JWKs, typically public keys used to verify signatures. | Set of RSA or EC public keys. |
| **JWK** | A JSON Web Key representing a cryptographic key and its attributes. | kty, kid, use, alg, n, e. |

These concepts relate in sequence:

~~~text
Trusted issuer
       |
       v
Discovery endpoint
       |
       v
Issuer metadata
       |
       +---- issuer
       |
       +---- jwks_uri
                  |
                  v
              JWKS document
                  |
                  v
             Public signing keys
                  |
                  v
             JWT signature validation
~~~

Discovery does not itself authenticate users, grant permissions to clients, or prove a request is authorized to access a resource. It provides metadata so parties can configure and verify the protocol properly.

## 3. Trust Bootstrap: You Must Know Which Issuer to Trust Before Discovery

An important question is: if Discovery is used to locate metadata, how do we know which Discovery URL is trustworthy?

The system needs a **trust bootstrap**: an initial authoritative trust source identifying valid issuers. This source can be:

- Configuration managed and deployed by the organization.
- A catalog of approved issuers.
- Tenant configuration managed by an authoritative system.
- A partner onboarding process that verifies identity and domain control.
- A pre-established trust framework or federation.

Example configuration:

~~~yaml
trusted_issuers:
  - issuer: https://identity.example.test
    discovery_mode: oidc
    expected_audience:
      - https://api.example.test/billing
    allowed_jwks_hosts:
      - identity.example.test
~~~

This is an illustrative application configuration, not an OIDC standard format. It demonstrates that the issuer and trusted host scope must come from authoritative administrative configuration.

### 3.1. Do Not Extract an Issuer from an Unverified JWT and Immediately Fetch Metadata

A JWT has a header and payload that can be read before signature verification. An attacker can craft a forged JWT with:

~~~json
{
  "iss": "http://127.0.0.1:8080/internal",
  "sub": "admin"
}
~~~

If the resource server takes the unverified `iss` as a URL and automatically calls that internal address, token verification becomes a **Server-Side Request Forgery (SSRF)** vector. An attacker can try to make the server reach loopback addresses, private IPs, cloud metadata services, or internal endpoints.

Safe procedure:

1. Determine expected issuers from trusted configuration or a trust registry.
2. Fetch metadata only for approved issuers.
3. Fetch metadata over HTTPS per network policy.
4. Verify that the `issuer` field in the metadata exactly matches the expected issuer.
5. Store the metadata and `jwks_uri` bound to that issuer.
6. Upon receiving a JWT, verify its signature using the keys of the selected issuer, then verify the `iss` claim matches the expected issuer.

If a multi-tenant system must select an issuer based on the token, the unverified value may only be used as a **lookup hint within an allowlisted registry**. Never turn it into an unrestricted URL for the server to fetch.

### 3.2. Distinguishing Trust-on-First-Use from Approved Issuers

Automatically trusting the first issuer seen in a request or token is a form of unverified trust-on-first-use. An attacker could become the first trust anchor.

In enterprise systems, new issuers require an onboarding, ownership-verification, and approval workflow before being used to verify tokens. If dynamic registration or federation is used, enforce its specific trust framework.

## 4. Two Common Metadata Mechanisms: OIDC Discovery and OAuth AS Metadata

OIDC Discovery and OAuth 2.0 Authorization Server Metadata have similar goals, yet their endpoint names and URL construction rules differ. Do not construct paths by guesswork.

### 4.1. OpenID Connect Discovery

OpenID Connect Discovery 1.0 uses the well-known endpoint:

~~~text
/.well-known/openid-configuration
~~~

This path is appended to the issuer identifier after stripping any trailing slash.

Example:

~~~text
Issuer:
https://identity.example.test

Discovery URL:
https://identity.example.test/.well-known/openid-configuration
~~~

With an issuer containing a path:

~~~text
Issuer:
https://identity.example.test/tenant-a

Discovery URL:
https://identity.example.test/tenant-a/.well-known/openid-configuration
~~~

OIDC Discovery metadata describes the OpenID Provider, potentially including `issuer`, `authorization_endpoint`, `token_endpoint`, `userinfo_endpoint`, `jwks_uri`, supported response types, subject types, signing algorithms, and claims.

### 4.2. OAuth 2.0 Authorization Server Metadata

RFC 8414 defines the endpoint:

~~~text
/.well-known/oauth-authorization-server
~~~

With an issuer containing a path, the well-known component is inserted **between the authority and the issuer's path**.

Example:

~~~text
Issuer:
https://auth.example.test/issuer1

Metadata URL:
https://auth.example.test/.well-known/oauth-authorization-server/issuer1
~~~

With an issuer without a path:

~~~text
Issuer:
https://auth.example.test

Metadata URL:
https://auth.example.test/.well-known/oauth-authorization-server
~~~

OAuth AS Metadata describes the Authorization Server and can publish `issuer`, `authorization_endpoint`, `token_endpoint`, `jwks_uri`, grant types, response types, token endpoint authentication methods, and other OAuth capabilities.

### 4.3. Do Not Confuse the Two URL Construction Rules

For issuer `https://auth.example.test/issuer1`:

| Mechanism | URL |
| --- | --- |
| OIDC Discovery | https://auth.example.test/issuer1/.well-known/openid-configuration |
| OAuth AS Metadata (RFC 8414) | https://auth.example.test/.well-known/oauth-authorization-server/issuer1 |

The two URLs differ according to their respective specifications. The client/resource server must know which discovery protocol it is using and build the endpoint according to its exact rules.

### 4.4. Choosing the Right Metadata for the Use Case

- OIDC applications needing OpenID Provider details can use OIDC Discovery.
- OAuth clients needing Authorization Server metadata can use RFC 8414.
- Resource servers that only verify access tokens may only need the issuer, audience, JWKS URI, and token profile per contract.
- Do not take a field that exists only in OIDC metadata and assume every OAuth Authorization Server publishes it.

## 5. Reading and Validating Issuer Metadata

Illustrative OIDC Discovery document:

~~~json
{
  "issuer": "https://identity.example.test",
  "authorization_endpoint": "https://identity.example.test/authorize",
  "token_endpoint": "https://identity.example.test/token",
  "userinfo_endpoint": "https://identity.example.test/userinfo",
  "jwks_uri": "https://identity.example.test/.well-known/jwks.json",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public"],
  "id_token_signing_alg_values_supported": ["RS256"]
}
~~~

The fields in this example are illustrative metadata. Real metadata must follow the issuer's specification and profile.

### 5.1. Validating the Issuer Field in Metadata

The `issuer` field in the metadata must match the issuer identifier used to fetch the metadata per specification rules. When verifying a token, the `iss` claim must also match the issuer the resource server is validating against.

Do not arbitrarily:

- Strip paths from the issuer.
- Remove or append trailing slashes during matching.
- Swap hostnames to an alias.
- Accept an issuer merely because it shares a base domain.
- Match by substring or prefix.

Example:

~~~text
https://identity.example.test
https://identity.example.test/tenant-a
https://identity.example.test.evil.example
~~~

These are three distinct identifiers. Avoid loose matching that allows unintended issuers to be accepted.

### 5.2. Metadata Does Not Become Proof of Identity Just by Being JSON

Metadata is typically fetched over HTTPS from a well-known endpoint. TLS secures the connection channel to the verified host; plain JSON metadata does not carry an independent JWT signature of its own.

Therefore, trust relies on:

- A pre-approved issuer.
- Proper verification of the TLS certificate and hostname.
- DNS and network paths not being redirected to an unintended endpoint.
- Metadata `issuer` matching the expected issuer.
- Schema and content-bounds validation of the metadata.
- `jwks_uri` validated against the resource server's policy.

If a federation or profile has a dedicated signed-metadata mechanism, use it only when trust bootstrap and signature verification rules are explicitly defined. Do not assume all Discovery documents are signed.

### 5.3. Validating Metadata Structure and Values

The resource server or client should:

- Require a successful HTTP status.
- Accept only supported content types and JSON format.
- Enforce response size and fetch timeout limits.
- Reject malformed JSON or invalid structure.
- Validate mandatory fields per profile.
- Verify `issuer` exactly.
- Validate endpoint URIs against scheme and host policy.
- Never treat published capability lists as permissions granted to the client.

Metadata containing `scopes_supported` only indicates which scopes the Authorization Server supports; it does not prove the current client or user was granted all those scopes.

## 6. JWKS URI: Public Key Endpoint Must Be Trusted via Verified Metadata

In metadata, the `jwks_uri` field points to the endpoint returning the JSON Web Key Set.

Example:

~~~json
{
  "issuer": "https://identity.example.test",
  "jwks_uri": "https://identity.example.test/.well-known/jwks.json"
}
~~~

The resource server fetches the JWKS from this URI to obtain public keys corresponding to tokens issued by the issuer.

### 6.1. What Is a JWKS?

A JWKS is a JSON object with a `keys` property containing an array of JWKs:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-key-2026-01",
      "alg": "RS256",
      "n": "base64url-modulus",
      "e": "AQAB"
    }
  ]
}
~~~

This is illustrative data, not a usable key. For RSA, `n` and `e` represent the modulus and public exponent. Elliptic curve algorithms have corresponding public parameters such as `crv`, `x`, and `y`.

### 6.2. Common JWK Attributes

| Attribute | Meaning |
| --- | --- |
| kty | Key type, such as RSA or EC. |
| kid | Key ID to select the appropriate key. |
| use | Intended use, such as sig for signatures or enc for encryption. |
| key_ops | Permitted key operations, such as verify. |
| alg | Algorithm associated with the key, if published. |
| n, e | RSA public key parameters. |
| crv, x, y | Elliptic curve and public coordinates for EC keys. |

For signed JWTs, the resource server selects only keys suited for signature verification. Do not use encryption keys or keys incompatible with configured algorithms.

### 6.3. Public JWKS Must Not Contain Private Key Material

A JWKS serving resource servers typically publishes public keys. Private parameters such as RSA `d`, `p`, `q`, `dp`, `dq`, `qi`, or equivalent private key material for other key types, must never appear in a public JWKS.

If a public endpoint exposes private key material, treat it as a critical incident: secure the endpoint, revoke/rotate the exposed key, and assess tokens signed with that key.

## 7. Why Not Fetch Keys from a URL Self-Declared by the JWT?

A JWT's JOSE header can contain fields such as:

- `kid`: key identifier.
- `jku`: URI of a JWK Set.
- `jwk`: an embedded JWK inside the header.
- `x5u`: URI of a certificate or certificate chain.
- `x5c`: embedded certificates.

These fields do not share the same trust level. The JWT header is not signature-verified until verification completes.

### 7.1. Do Not Fetch Arbitrary `jku` or `x5u` from a Token

Example of a forged token header:

~~~json
{
  "alg": "RS256",
  "kid": "attacker-key",
  "jku": "http://169.254.169.254/latest/meta-data/"
}
~~~

If the resource server fetches keys from `jku` without an independent trust policy, it can suffer SSRF against internal addresses, be tricked into using attacker-controlled keys to verify forged tokens, bypass configured issuer/key bindings, or reach URLs outside the allowlist.

Normally, `kid` is only used to locate a key inside the JWKS fetched from the trusted `jwks_uri` bound to the selected issuer. Do not use `jku` or `x5u` supplied by a token as an automatic key source unless a specialized profile explicitly defines a full trust and validation mechanism.

### 7.2. An Embedded JWK in the Header Is Not Self-Trusting

A token can embed an attacker's own public key and be signed with the corresponding private key. If a verifier trusts an embedded key merely because it is in the header, an attacker can forge any token and supply their own verification key.

Accept only keys associated with an issuer per trust configuration. Never let a token choose its own trust anchor.

## 8. Protecting Metadata and JWKS Fetching Against SSRF

Discovery and JWKS retrieval are outbound requests made by the server. Thus, they must be treated as an exploitable network attack surface.

### 8.1. Addresses to Block or Control

A malicious URL can point to:

- `localhost` or IPv4/IPv6 loopback addresses.
- Private internal network addresses.
- Link-local addresses.
- Cloud instance metadata services.
- Internal admin, database, or service discovery endpoints.
- External domains outside the organization used to harvest requests.

Do not rely solely on string-based hostname checks. DNS can return different addresses over time; a seemingly valid domain can resolve to a private IP or change after validation (DNS rebinding).

### 8.2. Network Egress Rules

A secure policy should:

1. Allow only registered issuers.
2. Fetch metadata only over HTTPS in production.
3. Verify TLS certificates and hostnames.
4. Restrict `jwks_uri` hosts via allowlist or approved policy.
5. Control DNS resolution and block loopback, private, link-local, or disallowed internal IP ranges.
6. Restrict allowed ports and schemes.
7. Enforce timeouts, response size limits, and retry limits.
8. Control redirects; by default disallow arbitrary redirects or re-validate every redirect target under the same policy.
9. Enforce egress firewalls preventing the application from accessing unintended internal services.

### 8.3. A `jwks_uri` on a Different Host from the Issuer May Be Valid, but Requires Policy

Not every issuer hosts its JWKS on the same hostname as the issuer. Metadata may point to a CDN host or a dedicated key service. That is not automatically invalid, but the resource server must decide which hosts are allowed based on the trust agreement.

Avoid overly broad rules like "all subdomains of the issuer's domain are trusted" if that domain hosts multiple operators or services with different security postures.

### 8.4. Redirects Must Not Cross Trust Boundaries

Suppose metadata points to:

~~~text
https://identity.example.test/keys
~~~

but the server returns a redirect to:

~~~text
http://internal-admin.local/secret
~~~

The client must not automatically follow redirects to that target. If policy allows redirects, validate scheme, hostname, resolved DNS/IP, and port for every hop, and cap the number of redirects.

## 9. Binding JWKS to the Right Issuer

A resource server may trust multiple issuers. In that case, each issuer must have its own metadata and JWKS in the trust store.

Example:

~~~text
Issuer A -> Metadata A -> JWKS A
Issuer B -> Metadata B -> JWKS B
~~~

Do not merge keys from multiple issuers into an un-namespaced pool and look up keys solely by `kid`.

### 9.1. `kid` Is Not Guaranteed to Be Globally Unique

Two issuers can both use:

~~~text
kid = key-2026
~~~

while the keys belong to different issuers. Key selection must factor in at least:

~~~text
trusted issuer
    + associated JWKS
    + kid
    + algorithm/key type constraints
~~~

Do not perform a global `kid` lookup and use the first matching key.

### 9.2. Validate the `iss` Claim After Verification

The resource server must verify the token using the key set bound to the expected issuer, then verify the `iss` claim matches that issuer. Do not accept a token merely because its signature validates against some public key stored on the server.

With multiple issuers, issuer selection must begin from a trusted registry/configuration. If an unverified `iss` is used as a lookup hint into the registry, accept it only when it matches a registered issuer exactly.

## 10. Selecting the Right JWK to Verify a Signature

After fetching the JWKS from the trusted URI, the resource server must pick the right key for the token.

### 10.1. `kid` Is a Key-Selection Hint, Not Proof of Trust

The JOSE header may contain:

~~~json
{
  "alg": "RS256",
  "kid": "signing-key-2026-01",
  "typ": "at+jwt"
}
~~~

The verifier can use `kid` to find the corresponding JWK in the issuer's JWKS. However, `kid` sent by the token remains unverified input; it only selects a candidate within the trusted key set.

If `kid` is absent:

- If the JWKS has exactly one compatible key per contract, the verifier may have an explicit selection rule.
- If multiple compatible keys exist and none can be uniquely selected, reject the token.
- Do not guess keys by array order or pick the first key.

If multiple JWKs share the same `kid` and cause ambiguity, reject or handle according to a strictly defined rule; never pick arbitrarily.

### 10.2. Algorithms Must Be Configured Independently

Do not let the token dictate accepted algorithms. The resource server needs an algorithm allowlist per profile and issuer, e.g., accepting only `RS256` or a specific approved EC algorithm.

Required checks:

- `alg` in the header is in the allowlist.
- The JWK has a `kty` compatible with the algorithm.
- If the JWK specifies `alg`, the value aligns with policy.
- `use` fits signature verification, typically `sig` if present.
- `key_ops`, if present, permits `verify`.
- Key size and curve meet security requirements.
- Reject algorithm `none` for tokens requiring signatures.
- Avoid algorithm confusion between RSA, HMAC, or other key types.

### 10.3. Do Not Use Encryption Keys for Signature Verification

A JWK may have `use = enc` or key operations intended for encryption. Do not use it to verify signatures. If an issuer shares a single key set for multiple purposes, the verifier must still filter by `use`, `key_ops`, `alg`, and policy.

### 10.4. Validate JOSE Header and Token Profile

Besides `alg` and `kid`, check `typ`, `crit`, or mandatory fields per profile. For example, an RFC 9068 JWT access token uses type `at+jwt`. Not every JWT is an access token.

Do not process extensions in `crit` if the verifier does not understand or support them. Do not use a single loose rule set that accepts ID tokens, access tokens, and internal JWTs interchangeably.

## 11. Caching Metadata and JWKS

Fetching metadata and JWKS on every request adds latency, increases load, and creates unnecessary network dependencies. Typically, clients/resource servers cache metadata and JWKS according to HTTP cache headers and internal policy.

### 11.1. Caching Metadata

Metadata can change when token or authorization endpoints change, `jwks_uri` moves, capabilities or signing algorithms change, or the issuer rolls out a new metadata version.

Metadata caching must:

- Respect `Cache-Control`, `Expires`, `ETag`, or `Last-Modified` if provided.
- Enforce a maximum TTL per policy, even if the server requests an excessively long cache duration.
- Never cache indefinitely.
- Key the cache by exact issuer.
- Update only after the new metadata passes trust and schema checks.

### 11.2. Caching JWKS

JWKS changes regularly when signing keys rotate. Caching must:

- Be keyed to the verified issuer and `jwks_uri`.
- Respect HTTP caching within policy bounds.
- Have explicit TTL and stale limits.
- Support controlled refresh when encountering an unknown `kid`.
- Prevent multiple concurrent requests from stampeding JWKS fetches (single-flight).
- Avoid immediately discarding a valid cached key set on transient network errors if policy allows bounded stale usage.

### 11.3. Unknown `kid`: Controlled Refresh

When a JWT carries a `kid` not yet seen in the JWKS cache:

1. Verify the token already selected a valid issuer and JWKS context.
2. Perform at most one appropriate refresh, with rate limiting and single-flight coalescing.
3. Fetch the new JWKS from the trusted `jwks_uri`.
4. Validate the metadata/response and re-select the key.
5. If no matching key is found, reject the token.

Do not fetch JWKS unboundedly for every unknown `kid`. Attackers can send thousands of tokens with random `kid` values to trigger outbound requests and exhaust resources.

### 11.4. Stale Cache During Temporary Issuer Unavailability

Some systems may continue using cached keys when the JWKS endpoint temporarily fails. This must be bounded:

- Use only previously verified and cached keys.
- Never accept unknown `kid` values.
- Cap the stale duration.
- Emit metrics and alerts when refreshes fail.
- Provide an emergency deny mechanism when a key is compromised.

Never use stale cache indefinitely. If an old key was compromised, continuing to trust an old cache sustains token forgery.

## 12. Key Rotation: Rotating Keys Without Service Disruption

Issuers rotate signing keys periodically or for operational reasons. A JWKS typically publishes multiple public keys during the transition period.

### 12.1. Normal Rotation Procedure

~~~mermaid
flowchart TD
    A["Issuer generates new key"] --> B["Publish new public key in JWKS"]
    B --> C["Resource server refreshes and caches new key"]
    C --> D["Issuer starts signing tokens with new key"]
    D --> E["Old tokens still verified with old key during transition"]
    E --> F["Old tokens expire and caches update"]
    F --> G["Issuer removes old key from JWKS"]
~~~

This sequence gives resource servers time to receive the new key before new tokens signed with it arrive.

### 12.2. Overlap Between Old and New Keys

The issuer typically keeps the old public key in the JWKS long enough to verify still-valid tokens signed by the old private key.

The overlap window must account for:

- Maximum access token lifetime.
- JWKS cache duration.
- Metadata/JWKS propagation delay.
- Accepted clock skew.
- Other token types that may have longer lifetimes.

Do not remove the old key immediately after switching to signing with the new key if valid tokens signed by the old key remain active.

### 12.3. `kid` Must Change When the Key Changes

Each key should have a stable `kid` over its own lifecycle. When generating a new key pair, assign a new `kid` so verifiers can distinguish them. Do not reuse the same `kid` for a different public key while old caches may still exist.

## 13. Compromised Signing Key: Normal Rotation Is Not Enough

If a private signing key is leaked, an attacker can forge JWTs with cryptographically valid signatures under the corresponding public key. This is a severe trust incident.

Response steps may include:

1. Identify the `kid`, algorithm, issuer, and suspected compromise window.
2. Stop using the compromised private key to sign new tokens.
3. Remove the corresponding public key from the JWKS or mark it revoked via emergency mechanisms.
4. Force resource servers to refresh key sets or enforce a deny policy for that `kid`.
5. Review tokens issued with the compromised key; revoke sessions/grants or bump authorization versions if appropriate.
6. Issue a new key and update trust configurations.
7. Investigate logs, access scope, and potential data exposure.

### 13.1. Caching Can Impede Key Revocation

If resource servers keep using the old public key from cache, forged tokens signed with the leaked private key can still be accepted. For a compromise incident, an emergency invalidation mechanism bypassing normal TTLs is needed:

- Push invalidation or a `kid` denylist.
- Shorten refresh intervals during emergency events.
- Purge caches by issuer and key ID.
- Ability to reject a specific key even if still present in the JWKS cache.

Do not rely solely on waiting for caches to expire when a key has been compromised.

### 13.2. Removing the Key from JWKS May Not Be Enough

Resource servers might cache JWKS too long, fail to refresh when the key set changes, keep stale copies across regions, or fall back to stale keys when endpoints error.

Incident response must confirm that all resource servers have actually stopped trusting the compromised key, not merely confirm that the issuer removed the key from the endpoint.

## 14. Multi-Issuer and Multi-Tenant Discovery

An API may accept tokens from multiple organizations or multiple Identity Providers. In that case, each issuer needs its own trust record.

Example:

~~~yaml
issuer_registry:
  - issuer: https://idp.company-a.example
    discovery_url: https://idp.company-a.example/.well-known/openid-configuration
    audience: https://api.example.test/billing
    jwks_uri: https://idp.company-a.example/keys

  - issuer: https://login.company-b.example
    discovery_url: https://login.company-b.example/.well-known/openid-configuration
    audience: https://api.example.test/billing
    jwks_uri: https://login.company-b.example/.well-known/jwks.json
~~~

This is an illustrative registry, not a standard schema.

### 14.1. Do Not Mix JWKS Across Issuers

Even if two issuers share the same `kid`, public keys and metadata must remain bound to their respective issuers. Cache keys must include the issuer or trust record ID:

~~~text
cache key = (issuer, jwks_uri, kid)
~~~

Never use `kid` alone as a global cache key.

### 14.2. Tenants Do Not Arbitrarily Choose Issuers

A request containing `tenant_id = company-a` is not enough to pick an issuer simply because a tenant ID appears in a URL. The system needs a managed tenant-to-issuer mapping from an authoritative registry. After verifying the token, the API must also verify that the principal holds membership in that tenant.

### 14.3. Dynamic Issuer Discovery Requires Strict Controls

If the system allows customers to register new issuers:

- Verify domain/issuer ownership through an onboarding process.
- Validate the issuer identifier and metadata endpoint.
- Enforce HTTPS, SSRF protection, and host allowlists.
- Cap the number of issuers, discovery frequency, and metadata size.
- Maintain approval, disablement, and revocation workflows for issuers.
- Bind the issuer to an approved tenant/partner.
- Never auto-register an issuer solely from the `iss` claim of a received token.

## 15. Discovery Does Not Replace JWT Verification Steps

After fetching the JWKS, the resource server must still validate the token against the full profile and policy.

A typical access token verification flow:

1. Identify the expected issuer from the trust registry.
2. Obtain verified metadata and JWKS bound to that issuer.
3. Read the JOSE header to extract `kid` and `alg` as untrusted data.
4. Select the matching public key from the right issuer's JWKS.
5. Validate algorithm and key type against the allowlist.
6. Verify the signature.
7. Validate `iss`, `aud`, `exp`, `nbf`, `iat`, and mandatory claims.
8. Validate token type/profile, such as an access token per contract.
9. Perform authorization by scope, tenant, principal, action, and resource.

Discovery/JWKS only supports locating keys and metadata. It does not prove the token is unrevoked, permissions are still valid, or the user is authorized to access the resource.

## 16. Pseudocode: Secure Discovery and JWKS Verification

The example below is language-agnostic pseudocode. Network, JSON, and cryptographic functions are conceptual; implementations must use vetted protocol libraries.

~~~text
function loadTrustedIssuer(issuerId):
    trustRecord = trustedIssuerRegistry.findExact(issuerId)
    if trustRecord is null or not trustRecord.enabled:
        return TRUST_FAILURE

    metadataUrl = buildDiscoveryUrl(
        trustRecord.issuer,
        trustRecord.discoveryMode
    )

    metadataResponse = secureFetch(
        url = metadataUrl,
        requireHttps = true,
        allowedHosts = trustRecord.discoveryHosts,
        blockPrivateAndLinkLocalAddresses = true,
        validateEveryRedirect = true,
        maxResponseBytes = METADATA_LIMIT,
        timeout = METADATA_TIMEOUT
    )
    if metadataResponse.failed:
        return TRUST_FAILURE

    metadata = parseAndValidateMetadata(metadataResponse.body)
    if metadata.issuer != trustRecord.issuer:
        return TRUST_FAILURE

    validateJwksUri(
        metadata.jwks_uri,
        allowedHosts = trustRecord.allowedJwksHosts,
        requireHttps = true
    )

    return cacheTrustedMetadata(trustRecord.issuer, metadata)


function verifyAccessToken(token, expectedIssuer, expectedAudience):
    trust = loadTrustedIssuer(expectedIssuer)
    if trust.failed:
        return REJECT

    header = parseUntrustedJoseHeader(token)
    if header.alg not in configuredAlgorithmAllowlist:
        return REJECT

    if header.jku exists or header.x5u exists:
        rejectUnlessExplicitlySupportedByTrustedProfile()

    jwks = loadCachedOrRefreshJwks(
        issuer = expectedIssuer,
        uri = trust.metadata.jwks_uri
    )
    key = selectUniqueCompatibleKey(
        jwks,
        kid = header.kid,
        alg = header.alg,
        requiredUse = "sig",
        requiredOperation = "verify"
    )
    if key is null:
        return REJECT

    if not verifySignature(token, key, header.alg):
        return REJECT

    claims = parseVerifiedClaims(token)
    if claims.iss != expectedIssuer:
        return REJECT
    if not audienceMatchesExactly(claims.aud, expectedAudience):
        return REJECT
    if tokenExpiredOrNotYetValid(claims):
        return REJECT
    if not accessTokenProfileIsValid(header, claims):
        return REJECT

    return VERIFIED_PRINCIPAL(claims)
~~~

Points to note:

- `expectedIssuer` must come from a trust registry or approved configuration.
- `buildDiscoveryUrl` must follow OIDC Discovery or RFC 8414 rules accurately.
- `secureFetch` must control TLS, DNS/IP, redirects, timeouts, and response size.
- `jwks_uri` is used only after metadata passes validation.
- An unverified JOSE header must not dictate the key-fetching URL.
- If no compatible key is found or the signature is invalid, the token must be rejected.
- After signature validation, the API still checks claims and authorization policy.

## 17. Common Mistakes

| Mistake | Risk | Prevention |
| --- | --- | --- |
| Fetching Discovery from unverified `iss` | SSRF to internal endpoints or attacker-controlled issuer. | Use only issuers in the trust registry; token claim is only a lookup hint. |
| Automatically trusting the first issuer | Attacker can become the trust anchor. | Enforce issuer registration and approval workflows. |
| Wrong URL construction | Fails to locate metadata or hits wrong endpoint. | Distinguish OIDC Discovery from RFC 8414. |
| Not matching metadata `issuer` | Another issuer's metadata gets bound by mistake. | Match exactly against expected issuer. |
| Matching `iss` by prefix/domain suffix | Accepts lookalike forged issuers. | Exact identifier matching per contract. |
| Trusting arbitrary `jwks_uri` | SSRF or using keys from outside trust boundary. | HTTPS, host policy, DNS/IP egress controls, and redirect validation. |
| Fetching `jku`/`x5u` from token | Attacker chooses the key source. | Select keys from JWKS bound to the trusted issuer. |
| Using global `kid` | Keys from another issuer can be chosen by mistake. | Namespace caches and key lookups by issuer. |
| Not restricting `alg` | Algorithm confusion or weak algorithms. | Token-independent algorithm allowlist. |
| Using `enc` JWK to verify | Wrong key usage. | Check `use`, `key_ops`, `kty`, and `alg`. |
| Unbounded JWKS refresh on unknown `kid` | DoS via outbound requests. | Rate limiting, single-flight, and retry limits. |
| Caching JWKS indefinitely | Old or compromised keys remain trusted. | TTL, stale limits, and emergency invalidation. |
| Removing old keys too early | Valid unexpired tokens get rejected. | Rotation overlap accounting for token lifetime and cache propagation. |
| Keeping compromised keys in cache | Forged tokens can still verify. | Incident response with emergency key revocation. |
| Treating Discovery as authorization | Valid tokens assumed authorized for all resources. | Continue checking scope, tenant, and object policies. |

## 18. Test Scenarios

### 18.1. Testing Trust Bootstrap and Discovery

~~~text
Registered issuer, metadata issuer matches exactly
    -> accept metadata if other checks pass

Issuer not in registry
    -> reject; do not fetch arbitrary URLs

JWT with iss pointing to localhost/private IP
    -> make no outbound request to that address

Metadata returns a different issuer than expected
    -> reject metadata

OIDC issuer with path
    -> build URL per OIDC Discovery

OAuth AS issuer with path
    -> build URL per RFC 8414
~~~

### 18.2. Testing JWKS URI and SSRF

- `jwks_uri` uses HTTP in an environment requiring HTTPS.
- `jwks_uri` points to loopback, private, or link-local addresses.
- DNS returns a private IP or changes after validation.
- Endpoint redirects to a host outside the allowlist.
- Response is oversized or times out.
- TLS certificate does not match hostname.
- Metadata changes `jwks_uri` to an unapproved host.

Any case outside trust policy must be rejected without accessing internal networks.

### 18.3. Testing Key Selection

- `kid` matches exactly one public key.
- `kid` does not exist.
- Duplicate `kid` across two different issuers.
- Multiple JWKs share the same `kid` inside one JWKS.
- JWK has `use = enc`.
- JWK has `key_ops` disallowing `verify`.
- `alg` in token is not in the allowlist.
- Key type/curve incompatible with algorithm.
- Token has `jku` pointing to attacker server.
- Token has invalid signature despite valid `kid`.

### 18.4. Testing Cache and Rotation

- New key is published before the issuer starts signing new tokens.
- Resource server refreshes JWKS and verifies new tokens.
- Old tokens still verify during the valid overlap period.
- Old key is removed after tokens expire and caches update.
- Unknown `kid` triggers at most the configured number of refreshes.
- JWKS endpoint fails while cache remains within stale grace period.
- Emergency revoke causes all APIs to stop trusting the compromised key.

### 18.5. Testing Multi-Issuer

- Two issuers use the same `kid` but different keys.
- Token from issuer A is not verified using issuer B's JWKS.
- Tenant cannot arbitrarily select an issuer outside the registry.
- Disabled issuer stops accepting new tokens.
- Metadata/JWKS caches are not shared across issuers.

## 19. Discovery and JWKS Implementation Checklist

Before adding an issuer to the trust store, answer:

1. **Issuer bootstrap:** from which configuration/registry is the issuer obtained and who approves it?
2. **Discovery mode:** using OIDC Discovery or OAuth AS Metadata (RFC 8414)?
3. **URL construction:** does the issuer have a path; is the well-known URL built strictly per spec?
4. **Issuer matching:** are metadata `issuer` and JWT `iss` matched exactly?
5. **TLS:** are HTTPS, certificate chains, and hostnames verified?
6. **SSRF:** how are DNS/IP, private/link-local ranges, redirects, ports, timeouts, and response sizes controlled?
7. **JWKS URI:** which hosts are allowed; what approval or policy governs URI changes?
8. **Key selection:** how are `kid`, `kty`, `use`, `key_ops`, `alg`, and curve validated?
9. **Algorithm policy:** is the allowlist configured independently of the JOSE header?
10. **Cache:** what are the metadata/JWKS TTL, `ETag`, stale grace, and refresh rate limits?
11. **Rotation:** does old/new key overlap account for token lifetime and propagation delay?
12. **Compromise:** can a `kid` be emergency-revoked across all APIs/regions?
13. **Multi-issuer:** are caches and key lookups namespaced by issuer?
14. **Token profile:** does the API distinguish access tokens from ID tokens or other JWT types?
15. **Authorization:** after verifying the token, does the API still check scope, tenant, and resource policies?
16. **Observability:** are there metrics for discovery failures, JWKS refreshes, unknown `kid`, key rotation, and signature failures?

## 20. Key Takeaways

- Discovery helps locate metadata, but it must start from an already-trusted issuer.
- Never fetch metadata from an unverified `iss` URL; use it only for exact lookup in an allowlisted registry.
- OIDC Discovery and OAuth AS Metadata (RFC 8414) have different well-known URL construction rules, especially when the issuer has a path.
- Metadata `issuer` must match the expected issuer; `jwks_uri` must pass HTTPS, host, DNS/IP, redirect, and egress policies.
- JWKS must be bound to its issuer; `kid` is not globally unique and does not establish trust on its own.
- Do not fetch keys from token-supplied `jku`, `x5u`, or embedded JWKs without an approved trust profile.
- Validate `alg`, `kty`, `use`, `key_ops`, key size, and token profile against an independent allowlist.
- Caching, unknown-`kid` refresh, key rotation, and emergency revocation must be bounded, measured, and tested.
- Verifying a JWT signature does not replace checking scope, tenant, membership, or resource permissions.

**Technical references:** OpenID Connect Discovery 1.0; RFC 8414 (OAuth 2.0 Authorization Server Metadata); RFC 7517 (JSON Web Key); RFC 7519 (JSON Web Token); RFC 7515 (JSON Web Signature); RFC 8725 (JSON Web Token Best Current Practices); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 9700 (Best Current Practice for OAuth 2.0 Security). These standards define Discovery, metadata, JWK/JWKS, and JWT processing requirements; trust bootstrap, host allowlists, caching, and operational procedures still must be implemented as concrete system policies.

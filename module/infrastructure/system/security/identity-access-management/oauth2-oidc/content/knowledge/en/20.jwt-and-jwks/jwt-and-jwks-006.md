# Do Not Fetch jku, x5u, or Arbitrary Key URLs from Tokens

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, JSON Web Tokens (JWTs) are typically signed with the issuer's private key and verified with a public key. For asymmetrically signed JWTs, a resource server can retrieve the public key from a JSON Web Key Set (JWKS) published by the authorization server or OpenID Provider. Selecting the right key is part of the chain of trust.

Fields in the JOSE header such as **jku**, **x5u**, **jwk**, **x5c**, and **kid** reside within the token supplied by the sender. Before the signature is verified, no field in the header may be treated as a trusted source to decide where to fetch keys from. In particular, a resource server must never fetch keys from an arbitrary URL specified by jku or x5u in the token. Doing so can turn the signature verification step into an SSRF vector, allow reading internal resources, or accept keys controlled by an attacker.

The security principle is to establish trust from trusted issuer configuration or metadata fetched from an already-trusted issuer; then fetch JWKS only from the endpoint identified by that configuration. A token may provide kid to select a key within a trusted JWKS, but it must never dictate the JWKS URL itself.

OAuth 2.0 is an authorization framework; OpenID Connect adds identity authentication. JWT is a common token/claims format in these systems, while JWKS is the format for publishing key sets. This lesson applies to resource servers, API gateways, web backends, mobile backends, and services in general; it does not depend on Java, Spring, or Spring Security.

## 1. Why Do JWTs Need Verification Keys?

A JWT can be signed using JSON Web Signature (JWS). When using asymmetric signatures, the issuer signs with a private key and the resource server verifies with the corresponding public key. The resource server needs to know which public key belongs to which issuer and which algorithms that key is permitted to use.

A compact JWS JWT typically has three Base64URL parts:

~~~text
BASE64URL(protected-header).
BASE64URL(payload).
BASE64URL(signature)
~~~

The protected header can contain fields such as:

~~~json
{
  "alg": "RS256",
  "kid": "signing-key-2026-01",
  "typ": "at+jwt"
}
~~~

The payload carries claims; the signature protects the integrity of the header and payload under the chosen algorithm. However, before verifying the signature, both header and payload are untrusted data. An attacker can craft a forged token with any jku, x5u, kid, iss, or aud values.

Therefore, one must not read the header and immediately call a URL inside it to fetch a public key. The resource server must have an independent source of trust to determine the issuer and valid key set.

## 2. Key Fields in the JOSE Header

Several JOSE fields can relate to keys:

| Field | Meaning | Safe Handling |
|---|---|---|
| kid | Key ID to identify a key within a key set | Only use as a lookup key within the trusted JWKS of the corresponding issuer |
| jku | URL pointing to a JWK Set | Do not fetch URLs supplied by the token |
| x5u | URL pointing to an X.509 certificate or certificate chain | Do not fetch URLs supplied by the token |
| jwk | JWK embedded directly in the header | Do not use as a trust anchor to verify arbitrary tokens |
| x5c | X.509 certificate chain embedded in the header | Do not trust merely because the certificate appears in the token; requires separate chain and trust verification |
| alg | Declared JWS algorithm | Accept only algorithms in a preconfigured allow-list |
| crit | Header extensions that must be understood | Reject if an unsupported critical parameter is present |

The header is part of a sender-controlled message. Having a standardized field name or plausible format does not make it a trusted source.

## 3. Risks of Fetching Keys from jku or x5u

Suppose a resource server receives a JWT with the header:

~~~json
{
  "alg": "RS256",
  "kid": "attacker-key",
  "jku": "https://attacker.example/keys.json"
}
~~~

If the resource server downloads the JWKS from this URL and uses the attacker-supplied key to verify the signature, the attacker can create a token and sign it with their own private key. The resource server has inadvertently let the token pick its own verification source.

The risk is not limited to accepting forged signatures. If the URL is requested by an internal server, an attacker can attempt to reach:

- Loopback or private network addresses.
- Cloud platform metadata endpoints.
- Administrative services accessible only from the internal network.
- Internal endpoints that may return sensitive data.
- Hostnames configured to switch DNS to an internal address after validation.

This is the Server-Side Request Forgery (SSRF) risk class. Even if the server does not return the response body to the attacker, making an outbound request to an internal service can still cause side effects or leak information via side channels.

x5u carries similar risks: if a server fetches certificates from an arbitrary URL, a token can steer the server to make outbound requests to attacker-chosen destinations.

## 4. Core Rule: Trust the Issuer First, Fetch JWKS Second

The resource server needs to know beforehand which issuers are trusted. The trust source can be deployment configuration, a tenant registry, or a controlled issuer onboarding workflow. Once a trusted issuer is established, the resource server fetches metadata from the endpoint configured for that issuer and reads jwks_uri from the origin-verified metadata.

General workflow:

1. An administrator or onboarding system defines permitted issuers.
2. The resource server stores the exact issuer identifier and trust policy.
3. The resource server fetches the issuer's metadata over HTTPS from the configured source.
4. The resource server verifies that issuer in the metadata matches the expected issuer exactly.
5. The resource server extracts jwks_uri from the trusted metadata.
6. The resource server fetches JWKS from jwks_uri in compliance with network policies.
7. The resource server selects the matching key from JWKS and verifies the JWT signature.
8. After signature verification, the resource server checks issuer, audience, expiration, and claims per token profile.

~~~mermaid
flowchart TD
    A[Configured and trusted issuer] --> B[Fetch metadata over HTTPS]
    B --> C{Metadata issuer matches config?}
    C -- No --> X[Reject configuration / token]
    C -- Yes --> D[Read jwks_uri from trusted metadata]
    D --> E[Fetch JWKS per network policy]
    E --> F[Select matching key in JWKS]
    F --> G[Verify JWT signature]
    G --> H{Signature valid?}
    H -- No --> X
    H -- Yes --> I[Check iss, aud, exp, nbf, scope, and profile]
    I --> J[Allow or deny request]
~~~

Crucial point: the JWKS URL is obtained from the metadata of an already-trusted issuer, not from jku/x5u inside the JWT. If the system configures a static jwks_uri, that endpoint must also come from trusted deployment configuration.

## 5. Do Not Use Unverified iss to Auto-Discover an Issuer

A common mistake is decoding a JWT, reading the iss claim, and automatically accessing that URL's metadata to find the JWKS. However, iss lies inside an unverified payload. An attacker can set iss to their own domain or an internal URL.

Do not perform this workflow:

~~~text
decode untrusted JWT
read iss
fetch discovery document from iss
fetch jwks_uri
trust returned key
verify JWT
~~~

This is a broken trust loop: the server uses unverified data to decide the key source meant to verify that very data.

Instead, the application must know the expected issuer from configuration or a pre-authenticated context. In multi-issuer systems, map tenant/client/route to an issuer allow-list using trusted data. Only after selecting an issuer from the allow-list should its metadata and JWKS be fetched. Finally, the iss claim in the token must match the selected issuer exactly.

Do not let API callers submit an arbitrary issuer URL and ask the resource server to auto-discover and trust it, unless an independent, tightly controlled federation/onboarding workflow exists.

## 6. What Is JWKS and How Should It Be Trusted?

JWKS is a JSON Web Key Set, a collection of JWKs publishing public keys. A JWKS can contain multiple keys to support multiple algorithms, clients, or rotation processes.

Illustrative JWKS example:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-key-2026-01",
      "alg": "RS256",
      "n": "BASE64URL_MODULUS",
      "e": "AQAB"
    }
  ]
}
~~~

For RSA public keys, n and e represent the modulus and public exponent. For EC, the JWK may contain crv, x, and y. JWKS is public data, yet the endpoint serving the JWKS must still be identified from a trusted issuer source.

Not every key in a JWKS is automatically suitable for every token. The resource server must filter by key type, intended use, algorithm, and policy. For example, a key intended for encryption should not be used to verify signatures; an EC key with an unsupported curve must be rejected.

## 7. Using kid Properly

kid is a key selection hint within a key set. It is not a URL, not proof of a trusted key, and must not be used as an arbitrary file path or query parameter.

Safe workflow:

1. Determine the expected issuer from trusted configuration.
2. Retrieve the JWKS bound to that issuer.
3. Find JWKs with matching kid.
4. Check that kty, use, key_ops, alg, and required key attributes match.
5. If no matching key exists or multiple ambiguous keys exist, reject or refresh JWKS per policy.
6. Verify the signature with the selected key.
7. Check claims after the signature is valid.

Do not concatenate kid into URLs, filenames, database queries, or system paths without controls. Do not assume kid is globally unique across ecosystems; kid is only meaningful within the issuer's key set and appropriate context.

If two keys in the same JWKS share the same kid and identical matching conditions, do not pick randomly. Handle ambiguity by rejecting the token and logging an anomalous configuration event.

## 8. Checking JWK Attributes Before Use

The resource server must verify that the key matches the configured purpose and algorithm. Common attributes:

- kty: key type such as RSA or EC.
- use: purpose such as sig or enc, if present.
- key_ops: permitted operations such as verify, if present.
- alg: algorithm bound to the key, if published by the issuer.
- kid: key identifier within the JWKS.
- crv: elliptic curve for EC keys.
- n and e: RSA public key parameters.
- x and y: EC public key coordinates.

One should not merely check kid and pass any key into the verification library. A JWK may be incompatible with the algorithm, purpose, or token type being processed.

The resource server must also configure an independent algorithm allow-list. Do not let the token decide accepted algorithms solely via the alg field. For instance, if the system only permits RS256, tokens declaring HS256 or none must be rejected; do not automatically try multiple algorithms until one succeeds.

## 9. Do Not Use x5c as an Arbitrary Trust Anchor

x5c can carry an X.509 certificate chain in the JOSE header. However, certificates embedded in the token are supplied by the sender. Merely having a certificate does not mean that certificate belongs to a trusted issuer.

If a profile requires processing x5c, full verification is needed:

- The certificate chain leads to a configured trust anchor.
- Certificates are within their validity period.
- Key usage and extended key usage are appropriate.
- Subject, SAN, or identity attributes match issuer policy.
- Key algorithm and size are permitted.
- Revocation status is checked per operational requirements.
- The public key in the certificate matches the JWS algorithm.

Do not accept a certificate simply because it sits in x5c or because the JWT signature verifies against the public key in that certificate. If the system relies on the issuer's JWKS, use JWKS as the primary key source per trust configuration.

## 10. Preventing SSRF When Fetching Metadata and JWKS

Even without taking jku/x5u from tokens, metadata or jwks_uri endpoints require protection. Issuer misconfiguration or compromised metadata can cause the server to fetch unintended resources.

Network-level measures:

- Allow egress only to required hosts/ports of configured issuers.
- Mandate HTTPS and verify TLS certificates.
- Restrict or disable redirects; if allowed, check each redirect target against an allow-list.
- Block loopback, link-local, private IPs, and internal metadata addresses unless intentionally permitted by the architecture.
- Handle DNS resolution and prevent DNS rebinding; verify resolved destination IP addresses against policy.
- Set short, bounded connection and read timeouts.
- Bound response size, JWK count, and JSON depth.
- Do not fetch file schemes or protocols other than HTTP/HTTPS.
- Isolate the network identity of the key-fetcher from sensitive internal services when possible.

Do not validate hostnames solely as strings and assume requests are safe. DNS can return multiple addresses or change over time. Network egress control is a critical defense layer because parsers and URL validation can have flaws.

## 11. Redirects, DNS, and Untrusted JWKS Responses

When fetching JWKS, the resource server must treat the response as external input. A trusted endpoint does not guarantee every response is always valid or safe.

Response controls:

- Accept only status codes and content types per contract.
- Bound body size and processing time.
- Reject malformed JSON or excessively large key sets.
- Do not follow redirects to other hosts unless permitted by policy.
- Prevent JWKS responses containing private keys or unexpected data from entering logs.
- Handle duplicate kids or invalid JWKs fail-closed.
- Cache by issuer and JWKS endpoint; do not share a global cache key lacking issuer context.

If the DNS of a trusted hostname is hijacked or subject to rebinding, an attacker can direct the fetcher to internal IPs. Therefore, combine DNS policies, egress firewalls, TLS verification, and redirect controls.

## 12. Key Rotation and Unknown Kid

Issuers frequently rotate signing keys periodically or when an old key is suspected of compromise. JWKS may simultaneously publish old and new keys during a transition window. The resource server needs to update keys without disrupting verification.

Typical workflow:

1. The resource server caches JWKS per issuer with an appropriate TTL.
2. Token with known kid: verify using the matching cached key.
3. Token with unknown kid: perform at most one controlled JWKS refresh for that issuer.
4. If the new JWKS has a matching key: re-verify the token.
5. If still no key exists or the signature fails: reject the token.
6. Apply rate limiting/single-flight so multiple requests with the same unknown kid do not trigger massive outbound fetches.

Do not fetch a new JWKS for every token with an unknown kid. Attackers can send numerous JWTs with random kids to generate continuous outbound requests, causing DoS or SSRF amplification. Cooldowns on failed refreshes and per-issuer refresh caps can be used.

## 13. Safe JWKS Caching

JWKS can be cached to reduce latency and avoid network dependencies on every request. The cache must be bound to the trusted issuer and endpoint, honoring appropriate cache headers without bypassing the system's maximum policy limits.

Points to consider:

- TTL short enough to pick up rotations without causing overly frequent fetches.
- Separate cache per issuer and client/tenant context when needed.
- Limit stale keys during compromise events.
- Use single-flight when multiple requests need to refresh simultaneously.
- Cap the number of cached issuers and JWKS entries.
- Do not cache error results indefinitely.
- Maintain metrics for cache hit/miss, refresh failures, unknown kids, and key rotations.
- Do not log private material or full sensitive responses.

If an issuer announces a compromised key, a cache purge mechanism or emergency trust-state update is needed. Normal TTLs may be too long for incidents. Resource servers need operational procedures to invalidate compromised keys.

## 14. Avoiding Key Confusion and Algorithm Confusion

Certain vulnerabilities emerge when a resource server selects keys or algorithms based on the token without binding them to configuration.

Example risks:

- Using an RSA public key as an HMAC secret due to accepting an improper algorithm.
- Using an encryption key to verify a signature.
- Accepting alg=none.
- Letting the token choose an algorithm outside the allow-list.
- Using the same kid from issuer A to look up issuer B's key.
- Picking the first key in JWKS without checking attributes.
- Accepting a JWK embedded in the token instead of a trusted issuer key.

Defenses:

- Allow-list algorithms per issuer and token profile.
- Bind key type to the algorithm.
- Check use/key_ops/alg when present.
- Bind caches and key selection to the specific issuer.
- Do not use token-provided URLs or key material as a source of trust.
- Reject when multiple keys match ambiguously.
- Use a well-vetted, properly configured JWT/JWS library.

## 15. Signature Verification Alone Is Not Enough: Check Claims and Token Profile

After a signature is valid, the resource server must still verify security claims. At minimum, verify:

- iss: matches the selected issuer exactly.
- aud: contains the resource server or an accepted audience.
- exp: not expired.
- nbf: token is not used before its valid-from time.
- iat: reasonable per policy and clock skew.
- scope or permission claims: sufficient for the endpoint.
- typ/token profile: matches access token if specified by issuer/profile.
- azp/client_id or actor claims: checked when required by policy.

Do not use an ID token in place of an access token. ID tokens are for OIDC clients; access tokens are for resource servers. If a token carries typ or a profile per RFC 9068, the resource server must adhere to the corresponding rules.

Do not accept a token simply because its signature verifies against a key in JWKS. The token must also belong to the right issuer, audience, token type, and permission scope.

## 16. Multi-Issuer and Tenant Isolation

An API may trust multiple issuers, such as multiple organizations or identity providers. In this case, issuer selection must be performed from a trusted context, such as a tenant routed via configuration or an authenticated client registration.

Do not select an issuer solely by an unverified iss claim and then auto-fetch metadata. Likewise, do not share a single JWKS cache while ignoring issuer context.

Each issuer requires:

- Exact issuer identifier.
- Configured metadata/discovery endpoint.
- JWKS URI retrieved from trusted metadata or static configuration.
- Algorithm allow-list.
- Separate cache and key rotation state.
- Accepted audience and token profile.
- Corresponding tenant/resource policies.

After signature verification, the iss claim must match the selected issuer exactly. The resource server proceeds to check tenant and resource permissions; a valid issuer does not automatically grant access to every tenant.

## 17. Logging, Monitoring, and Responding to Key Anomalies

Events to monitor:

- Repeated unrecognized kids.
- Failed JWKS refreshes or sudden spikes.
- Issuer or audience mismatches.
- Tokens declaring anomalous jku/x5u.
- JWKs with mismatched kty/use/alg.
- Duplicate kids within a JWKS.
- Redirects or DNS resolutions to policy-blocked addresses.
- Spikes in signature errors after key rotation.
- Multiple invalid token requests from the same client or network source.

Logs must have enough detail for investigation without storing full tokens, private keys, client secrets, or credentials. Issuer alias, kid, reason code, request ID, fetch endpoint, and policy status can be recorded; consider protecting tenant data and IP addresses per privacy requirements.

When a signing key compromise is detected, coordinate between issuer and resource server: stop trusting the key, purge JWKS caches, verify key rotation, revoke related grants/tokens where possible, audit accepted requests, and deploy new keys under the emergency procedure.

## 18. Comprehensive Example: Forged Token Carrying jku Pointing to an Attacker Server

An API receives a signed JWT whose JOSE header contains jku pointing to an external server controlled by an attacker. If the API downloads JWKS from jku, the attacker can return their own public key and sign tokens with the matching private key. The API could accept the forged token.

Proper handling:

1. The API determines the expected issuer from trusted configuration.
2. The API fetches JWKS from the jwks_uri retrieved via that issuer's metadata.
3. The API ignores jku and x5u in the token when choosing the key source.
4. The API uses kid only to locate a key inside the trusted JWKS.
5. The API checks key type, use, key_ops, alg, and the algorithm allow-list.
6. The API verifies the signature.
7. The API checks iss, aud, exp, nbf, scope, and token profile.
8. The API rejects the token if any condition fails.

If the token contains an unknown kid, the API can refresh JWKS once per rate limits. If the key still does not exist, the API rejects; it does not fall back to fetching a URL from the header.

## 19. Secure JWT/JWKS Implementation Checklist

Before enabling JWT verification in production, confirm:

- [ ] Issuers are configured or onboarded via an independent trust workflow.
- [ ] Unverified iss inside tokens is not used to auto-discover metadata.
- [ ] Token-supplied jku or x5u is never fetched.
- [ ] Embedded jwk inside tokens is not used as a trusted key source.
- [ ] x5c is not trusted merely because a certificate sits in the header; chain and trust policy are verified if required by profile.
- [ ] jwks_uri comes from trusted issuer metadata or static configuration.
- [ ] Metadata issuer matches the expected issuer exactly.
- [ ] JWKS fetches use HTTPS, TLS verification, redirect policies, timeouts, and response-size limits.
- [ ] Egress/DNS policies prevent SSRF to loopback, private, link-local, and unintended metadata endpoints.
- [ ] kid is only used to select a key in the right issuer's trusted JWKS.
- [ ] JWKs are checked for kty, use, key_ops, alg, and key parameters.
- [ ] Signing algorithms are allow-listed; none and algorithm confusion are rejected.
- [ ] Unknown kid triggers only bounded refreshes with cooldown and single-flight.
- [ ] JWKS caches are partitioned by issuer and have purge procedures on compromise.
- [ ] Multi-issuer setups have separate trust mappings, audiences, and key caches.
- [ ] Post-signature checks verify iss, aud, exp, nbf, iat, scope, and token profile.
- [ ] Logs contain no tokens, secrets, or private keys; metrics exist for key fetches and rotations.
- [ ] Tests cover external jku/x5u URLs, private IPs, redirects, DNS rebinding, unknown kids, duplicate kids, and key rotation.

## 20. Points to Remember

- A JWT's JOSE header and payload are untrusted data until the signature is verified.
- jku and x5u must not be used to decide to fetch keys from token-supplied URLs.
- Unverified iss must likewise not be used to auto-discover issuers or JWKS.
- Trust must begin from a configured/onboarded trusted issuer; jwks_uri comes from trusted metadata or static configuration.
- kid is only a hint to pick a key within the right issuer's JWKS, not a URL or trust anchor.
- JWKs must be checked for key type, intended use, permitted operations, and algorithm.
- x5c does not create trust on its own; certificate chains must be verified per trust policy if used.
- JWKS fetching still requires HTTPS, egress allow-lists, redirect/DNS controls, timeouts, and response-size limits to prevent SSRF.
- Unknown kid requires rate-limited refresh; do not fetch for every unknown token.
- A valid signature is not enough; issuer, audience, expiration, token profile, scope, and resource permissions must still be checked.

When verifying JWTs, keep the key source outside the control of the token being verified. A token can only suggest a kid to pick a key inside an already-trusted JWKS; it must never be granted authority to command the resource server which URL to contact. This boundary stops a forged JWT from turning the verifier into an SSRF tool or making the system trust attacker-supplied keys.

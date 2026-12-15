# `jku`, `x5u`, and SSRF or Key-Source Substitution Attacks

## 1. Why Are URLs in JOSE Headers a Security Boundary?

In the **SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)** module, the verifying party needs a trusted key to verify JWS signatures or perform related cryptographic operations. JOSE defines several header parameters that can reference resources containing key material, notably:

- `jku` (*JWK Set URL*): a URI referencing a JSON Web Key Set.
- `x5u` (*X.509 URL*): a URI referencing an X.509 public key certificate or certificate chain.

These parameters are useful in certain key-distribution protocols, yet they introduce risks if the verifier automatically fetches URLs supplied by the token. Prior to signature verification, the entire token header remains untrusted data. If the verifier uses that URL to issue an HTTP request, the token sender can influence the network destination accessed by the verifier.

Two primary risk categories:

1. **SSRF (Server-Side Request Forgery):** the verifier is abused to send server-side requests to loopback addresses, internal networks, metadata services, or sensitive endpoints.
2. **Key-source substitution:** the verifier fetches keys or certificates from an attacker-controlled source and verifies the signature with that key. An attacker can generate their own key pair, sign a token with their private key, and get the verifier to accept the token if the key source is not bound to a trusted issuer.

**TLS to the token-supplied URL does not by itself solve either problem.** TLS authenticates a host against a certificate infrastructure, but it does not prove that the host was authorized by the configured issuer as the key source for the JWT in question.

## 2. What Do `jku` and `x5u` Mean?

### 2.1. `jku`: JWK Set URL

`jku` is a URI referencing a resource containing a JWK Set. The verifier can retrieve the key set and select the appropriate JWK to verify the signature.

Example JOSE Header:

```json
{
  "alg": "RS256",
  "kid": "signing-key-2026",
  "jku": "https://keys.issuer.example/jwks.json"
}
```

The referenced resource typically looks like:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "signing-key-2026",
      "use": "sig",
      "alg": "RS256",
      "n": "base64url-modulus",
      "e": "AQAB"
    }
  ]
}
```

`jku` indicates only where to find a JWK Set. It does not prove that the key set belongs to the issuer in the `iss` claim, nor does it prove that the located key is authorized to sign tokens for the current audience.

RFC 7515 requires that retrieving a JWK Set resource provide integrity protection; HTTPS/TLS is the common mechanism. Channel protection prevents tampering in transit; it does not replace binding the URL to a trusted issuer at the verifier.

### 2.2. `x5u`: X.509 URL

`x5u` is a URI referencing an X.509 public key certificate or certificate chain. Under RFC 7515, the referenced resource must use PEM representation conforming to RFC 5280 and must be integrity-protected via TLS or an equivalent mechanism.

Example JOSE Header:

```json
{
  "alg": "RS256",
  "kid": "signing-certificate-2026",
  "x5u": "https://certs.issuer.example/signing-chain.pem"
}
```

The verifier downloads the certificate, validates the certificate chain, and extracts the appropriate public key to verify the signature. Successful download or a PKI-valid chain is still insufficient: the profile must define accepted CAs/trust anchors, issuer identity, and permitted certificate usage.

### 2.3. Distinguishing `x5u` from `x5c`

`x5u` is a URL to be fetched to download the certificate resource. `x5c` embeds the certificate chain directly inside the JOSE Header as an array of base64-encoded DER certificates; it does not require the verifier to fetch certificates from a URL.

However, `x5c` does not create trust on its own either. The verifier must still validate the certificate chain, trust anchor, validity period, revocation status if required by the profile, key usage/extended key usage, and the relationship between certificate identity and issuer. Never accept an arbitrary certificate merely because it is embedded in the token.

## 3. How Does SSRF Occur?

SSRF arises when a server-side application sends requests to an address controlled or influenced by an attacker. With JWTs, the typical exploitation path is:

1. The verifier receives an unverified token.
2. The verifier parses the JOSE Header.
3. The verifier reads `jku` or `x5u` from the header.
4. The verifier automatically sends an HTTP request to that URI to retrieve keys/certificates.
5. The attacker supplies a URL pointing to an internal resource or sensitive endpoint.

```mermaid
flowchart TD
    A["Attacker crafts forged JWT"] --> B["Header contains attacker-controlled jku/x5u"]
    B --> C["Send token to verifier"]
    C --> D["Verifier parses header before verification"]
    D --> E["HTTP client fetches URL from header"]
    E --> F{"Target URL"}
    F -->|Attacker-controlled Internet host| G["Fetch forged JWK/certificate"]
    F -->|Loopback/private/link-local| H["SSRF to internal network"]
    F -->|Metadata/admin endpoint| I["Risk of accessing sensitive data"]
    G --> J["Risk of key-source substitution"]
    H --> K["Data leakage or service impact"]
    I --> K
```

The danger lies in the verifier performing network access before knowing whether the token is valid. An unverified signature cannot serve as justification to trust a URL inside that very header.

### 3.1. Common SSRF Targets

A malicious URL may attempt to reach:

- IPv4/IPv6 loopback addresses, such as localhost.
- Private IP addresses inside internal networks.
- Link-local addresses and cloud environment metadata services.
- Admin endpoints exposed only within service-to-service networks.
- Internal services not designed to receive external requests.
- DNS services, proxies, or endpoints that can leak configuration data.

Impact depends on the verifier's network privileges: reading internal data, port/service scanning, triggering unintended actions, or imposing load on other systems. Not every SSRF returns a readable response; blind SSRF can still trigger side effects or leak information via timing and logs.

### 3.2. Checking Only the Initial URL String Is Insufficient

Blocking strings such as `localhost` or `127.0.0.1` is inadequate. URLs can leverage:

- Alternative IPv4/IPv6 representations or IPv4-mapped IPv6 addresses.
- DNS names with multiple records, CNAMEs, or answers that change over time.
- Redirects from a public host to an internal address.
- Non-standard ports, userinfo, or character encodings causing parser discrepancies.
- DNS rebinding: the validation DNS lookup returns a public IP while the connection lookup returns an internal IP.
- Proxies or resolvers behaving differently from application-level checks.

Security checks must bind to the **actual address connected to**, not merely the initially parsed URL string.

## 4. How Does Key-Source Substitution Work?

Key-source substitution occurs when a verifier retrieves keys from a source chosen by the token or attacker and treats those keys as valid to verify the issuer.

Example:

1. The attacker generates an RSA key pair: private key and public key.
2. The attacker publishes the public key in a JWK Set on a server they control.
3. The attacker crafts a JWT with the `iss` claim matching the target issuer, arbitrary privilege claims, and a `jku` header pointing to their JWK Set.
4. The attacker signs the JWT with their private key.
5. The verifier fetches the JWK Set from `jku`, finds the attacker's public key, and verifies the signature successfully.
6. If the verifier fails to check that the key source belongs to a trusted issuer, the forged token may be accepted.

The signature in this example is mathematically valid. The flaw lies in the **trust decision**: the verifier allowed the token to select the key used to prove the token itself.

### 4.1. A Valid Signature Does Not Prove Issuer Identity

A digital signature proves data was signed by the private key corresponding to the public key used for verification. It proves a token was issued by a specific issuer only when the verifier has independent trusted grounds that the public key belongs to that issuer and is authorized for this purpose.

The processing chain must enforce:

```text
trusted issuer configuration
    -> trusted key source
    -> eligible public key
    -> signature verification
    -> exact issuer/audience/profile validation
```

Skipping key-source binding lets an attacker generate their own keys and prove their own signatures valid.

### 4.2. `x5u` Can Also Cause Key-Source Substitution

An attacker can host a certificate containing their public key at an HTTPS URL they control and put that URL in `x5u`. If the verifier checks only the TLS connection of the server hosting the certificate without binding the certificate to a trusted issuer, it may fetch the attacker's public key to verify the forged token.

TLS proves the connection reached a host holding a valid TLS server certificate. It does not prove that host is the key-publishing source configured for the issuer in the JWT.

## 5. Trust Boundary: The Issuer Must Dictate the Key Source

The key source must come from the verifier's trusted configuration or from metadata bootstrapped through a known trust anchor. Never allow an unverified JWT to decide where to fetch keys.

A secure model:

1. The application configures a list of permitted issuers.
2. Each issuer is bound to a registered key source, such as a fixed JWKS URI or trusted discovery metadata.
3. The verifier selects the issuer configuration from the allowlist; the unverified `iss` claim is used solely for exact lookup in that list.
4. The verifier retrieves keys from the source bound to that issuer.
5. The verifier verifies the signature.
6. The verifier checks that the `iss` claim exactly matches the configured issuer, along with audience, token type, and required claims.

Logical configuration example:

```text
trustedIssuers:
  - issuer: https://issuer.example
    jwksUri: https://issuer.example/.well-known/jwks.json
    allowedAlgorithms: [RS256]
    allowedKeyTypes: [RSA]
```

This is an illustrative example. Issuer and JWKS URI values must come from trusted configuration or registration processes, never arbitrarily from the token under verification.

### 5.1. The Issuer Claim Is Not a Trust Anchor

The `iss` claim is a statement inside the JWT. Prior to signature verification, it is unproven. Never follow this flow:

```text
unverified iss
    -> concatenate into URL
    -> fetch discovery/JWKS
    -> trust returned key
```

That flow allows the token to control both the looked-up issuer and the key source. In multi-issuer systems, select only from registered issuers; never build discovery URLs by concatenating arbitrary `iss` strings.

### 5.2. Dynamic Discovery Still Requires Trusted Bootstrapping

Dynamic discovery can be appropriate when a system supports multiple issuers, yet the starting point must be trusted:

- The issuer must be pre-registered or pre-authorized.
- The discovery URI must be derived from the registered issuer per protocol rules.
- Returned metadata must contain an `issuer` field matching the expected issuer exactly.
- `jwks_uri` inside the metadata must pass key-source and SSRF policies.
- Loaded JWKS must be cached per verified issuer and source.

Never use discovery to turn an arbitrary `iss` in a token into unrestricted network access.

## 6. Policy for Handling `jku`

For standard JWT profiles, the safest choice is obtaining the JWKS URI from trusted issuer configuration. If the header contains `jku`:

- Reject the token if the profile does not permit this header.
- Or require `jku` to match the exact URI configured for the issuer.
- Never fetch a new URL merely because the header asks for it.
- Never treat valid TLS as proof that the issuer authorized the URL.

If a protocol requires `jku` for key distribution, define a URL registration/authorization process before accepting tokens. Authorization must be bound to the issuer, not merely to a token or `kid`.

### 6.1. Do Not Allow Arbitrary Per-Token URLs

A verifier must not provide behavior where "every token can specify its own JWKS URL." If each token may choose a URL, an attacker can:

- Use their own URL to substitute the key source.
- Supply internal URLs to exploit SSRF.
- Vary URLs to bypass caches and rate limits.
- Use shifting hostnames to evade weak allowlist rules.

### 6.2. URI Matching Must Be Strict

If the profile requires the `jku` header to match configuration:

- Compare URIs using defined canonicalization rules, never substring matching.
- Avoid checks like "host ends with trusted.example" without exact domain-boundary handling.
- Explicitly define permitted schemes, hostnames, ports, paths, and queries.
- Reject userinfo, fragments, and unusual components unless required by the profile.
- Never automatically follow redirects to other hosts.

For example, `https://trusted.example.attacker.invalid/jwks` does not belong to `trusted.example` even though the hostname string contains that substring.

### 6.3. Tokens Containing Both `jku` and `x5u`

If a token includes both `jku` and `x5u`, the verifier should not arbitrarily pick one by preference order. The profile must specify one of:

- Permit only one parameter and reject tokens carrying both.
- Permit both while requiring both to map to the registered key identity with consistent results.
- Choose one mechanism solely per issuer configuration and ignore the other per published profile rules.

For standard JWT profiles, rejecting unnecessary multiple key-source hints is simpler and easier to audit. Never try multiple URLs sequentially until a key makes the signature validate.

## 7. Policy for Handling `x5u`

For `x5u`, analogous principles apply to certificate sources:

1. Accept only URIs configured or authorized for the issuer.
2. If the profile does not support certificate URLs in headers, reject or ignore per profile; never auto-fetch.
3. If fetching is required, use HTTPS only with full hostname and TLS chain verification.
4. Restrict allowed hosts, ports, redirects, and actual connected IP addresses.
5. Cap response size, download timeout, and certificate count.
6. Parse PEM strictly; reject malformed data or excessive certificates.
7. Validate the X.509 chain up to a configured trust anchor.
8. Verify validity dates, key usage, extended key usage, and identity per profile.
9. Bind the public key to the registered issuer.

Do not confuse two distinct verifications:

- **TLS server certificate:** authenticates the server hosting the `x5u` resource.
- **JWT signing certificate:** the certificate holding the public key used to verify the JWT signature.

The two certificates may differ and serve distinct purposes. Valid TLS does not automatically make the JWT signing certificate trustworthy.

## 8. SSRF Controls When URL Fetching Is Mandatory

Some protocols require fetching dynamic key resources. When they do, apply defense-in-depth across multiple layers.

### 8.1. Scheme and Hostname

- Permit only `https` in production unless the profile defines a strictly controlled exception.
- Disallow schemes such as `file`, `ftp`, `gopher`, or custom schemes.
- Reject userinfo in URIs.
- Restrict ports per configuration, typically standard HTTPS port only.
- Use a standard URI parser; avoid splitting URLs with simple regexes.
- Normalize hostnames via IDNA rules and match domains on exact boundaries.
- Reject empty hostnames, IP literals, or hosts outside the allowlist if the profile requires registered hosts.

### 8.2. DNS and IP Addresses

If policy permits dynamic hosts, inspect all addresses returned by DNS resolution:

- Block loopback, private, link-local, multicast, unspecified, and reserved ranges.
- Check IPv4, IPv6, and IPv4-mapped IPv6 addresses.
- Check all A/AAAA records, not only the first address.
- Connect to the validated address directly; avoid re-resolving in the HTTP client layer where a DNS rebinding window could open.
- Verify the actual peer address of the socket if the infrastructure supports it.
- Re-apply checks after every redirect or subsequent DNS resolution.

Deny lists of addresses should be maintained from official IP registries and network policy rather than hardcoding just a few localhost addresses.

### 8.3. Redirects

The safest option is disabling automatic redirects on key-fetch requests. If the protocol mandates allowing redirects:

- Cap the maximum hop count to a very small number.
- Re-parse and re-validate the target URI at every hop.
- Check scheme, hostname, port, and IP after each redirect.
- Never forward sensitive credentials/headers to another host.
- Never allow redirects from a public host to a private/link-local address.

Never treat an initially valid URL as proof that subsequent redirect targets are valid.

### 8.4. Egress Network Policy

The network layer provides vital defense-in-depth:

- Allow the verifier to connect only to registered JWKS/certificate endpoints.
- Block JWT-verifying workloads from reaching management networks, control planes, and metadata endpoints when unnecessary.
- Route through an egress proxy/gateway enforcing destination policy and logging.
- Segment networks so a URL-validation bug does not expose the entire internal network.
- Never rely solely on application-level checks; network policy must contain blast radius if code has bugs.

## 9. TLS and Certificate Verification

When retrieving a JWK Set or certificate over HTTPS:

- Verify the TLS certificate chain against an appropriate trust store.
- Verify hostname matching against the certificate.
- Enforce validity periods and permitted TLS versions/ciphers.
- Never disable certificate verification to "fix" connection errors.
- Never accept arbitrary self-signed certificates unless a specific trust anchor is pinned and permitted by the profile.
- Restrict redirects and prevent arbitrary proxies from altering destinations.

TLS protects channel integrity and authenticates the server. Yet to trust a JWT key, you must still verify that the key source hosted by that server is authorized by the issuer or trust configuration.

## 10. Verifying Keys Retrieved from JWKS or X.509

Even after fetching key material from a trusted URI, validate its contents.

### 10.1. JWK Validation

When selecting a JWK, check:

- `kid` if the token/profile requires key identification.
- `kty` compatible with the configured algorithm.
- `alg`, if present, matching the allowlist and verification purpose.
- `use`, if present, allowing signatures (e.g., `sig`).
- `key_ops`, if present, permitting `verify`.
- Use only eligible public keys; reject private key material in public JWKS.
- If multiple keys match ambiguously under the profile, reject the ambiguity.

Never let the token pick an algorithm and then accept whatever key returns from the URL. The algorithm allowlist must be independently configured and bound to key type.

### 10.2. X.509 Validation

When using certificates from `x5u` or an `x5c` chain:

- Build and validate the chain to an accepted trust anchor.
- Verify certificate validity periods.
- Verify key usage / extended key usage are suitable for signature verification.
- Enforce CA constraints, path length, and name constraints if required by profile.
- Check revocation status per PKI policy.
- Bind Subject/SAN or certificate identity to the registered issuer.
- Extract the public key only after the certificate chain is accepted.

Never treat a certificate provided by the token as its own trust anchor.

## 11. Caching, Key Rotation, and Anti-Cache-Poisoning

Dynamic key fetching needs caching to reduce load, but caches must key off verified trust identity.

### 11.1. Proper Cache Keys

Caches should be namespaced by issuer/trust domain and configured key source. Never cache solely by:

- `kid` alone, since multiple issuers can share the same `kid`.
- Arbitrary token-supplied URLs.
- Token hashes, since each token creates a new entry and bypasses caching.

Example cache identity:

```text
cacheKey = (trustedIssuerId, configuredKeySourceId, representationVersion)
```

### 11.2. Validate Before Updating Cache

Upon receiving a new JWKS:

1. Check HTTP status, content type, size, and timeout.
2. Parse JSON strictly.
3. Validate the `keys` structure and JWK count.
4. Validate each key against policy.
5. Reject snapshots containing policy-violating keys or private key material.
6. Swap the snapshot only after all checks pass.
7. Update snapshots atomically so no half-old/half-new state is exposed.

Never overwrite a healthy cache with an error response, an abnormally empty JSON payload, or data fetched from an untrusted URL.

### 11.3. Key Rotation

When an issuer rotates keys:

1. Publish the new public key in the registered JWKS.
2. Allow propagation/cache policy windows to take effect.
3. Start signing tokens with the new `kid`.
4. Retain the old public key long enough to verify valid older tokens.
5. Remove the old key after the overlap period ends.

Never use key rotation as an excuse to let tokens specify new key sources. New keys must appear in the source already published by the trusted issuer.

## 12. Why `kid` Is Not a Trust Source

`kid` is a key identifier in the JOSE Header. It helps choose a key inside an already trusted key set; by itself it is not a URL, not a public key, and does not prove a key belongs to the issuer.

Common mistakes:

- Using `kid` directly as a filename or path.
- Concatenating `kid` into a URL without restricting the source.
- Trusting `kid` from an unverified token as an issuer-confirmed identifier.
- Selecting keys solely by `kid` without checking key type and algorithm.
- Using a global `kid` cache without issuer namespacing.

If `kid` is not found, you may refresh the JWKS from the configured source under cooldown/rate-limit policy. Never fetch a new token-requested URL simply because `kid` is unknown.

## 13. Error Handling and Resource Limits

Key fetching is a network operation on the verification path. Enforce limits on:

| Limit | Purpose |
| --- | --- |
| Connect/read timeout | Prevent requests from hanging indefinitely |
| Maximum response size | Prevent huge responses from exhausting memory |
| Maximum certificate count/size | Bound X.509 chain parsing |
| Maximum JWK count | Bound parsing and key-selection cost |
| Redirect limit | Avoid redirect chains or redirection to dangerous targets |
| Per-issuer refresh rate | Prevent tokens from triggering refresh storms |
| Global egress concurrency | Cap total outbound load |
| DNS resolution timeout | Avoid hanging indefinitely on resolvers |
| Retry budget/backoff | Prevent retry storms when key sources fail |

When a URL or key source is invalid, reject the token. Never fall back to skipping signature checks, accepting untrusted embedded keys, or using weak algorithms to preserve availability.

Client error responses should be generic, such as invalid token. Internal logs can record normalized codes like `UNTRUSTED_KEY_SOURCE`, `SSRF_POLICY_BLOCK`, `JWKS_FETCH_TIMEOUT`, or `CERTIFICATE_CHAIN_INVALID`, without logging raw tokens or sensitive data.

## 14. Secure Verification Workflow

A verifier can apply the following workflow:

1. Parse compact serialization and enforce token size limits.
2. Parse the JOSE Header as untrusted data; reject unsupported parameters or structures.
3. Determine the expected issuer from endpoint, client registration, or configured allowlist.
4. Select the key source bound to that issuer.
5. If the header contains `jku`/`x5u`, check policy: reject or require exact match with an authorized URI; never fetch arbitrarily.
6. Fetch the key source through an HTTP client with SSRF controls if refresh is needed.
7. Validate TLS, redirects, peer IP, response size, JSON/certificate structure, and key policy.
8. Select the single eligible public key matching `kid`, `kty`, `alg`, `use`, `key_ops`, and profile.
9. Verify the JWS signature.
10. Validate exact `iss`, `aud`, `exp`, `nbf`, token type, and required claims.
11. Only then use claims for authorization.

```mermaid
flowchart TD
    A["Receive untrusted token"] --> B["Parse header with limits"]
    B --> C["Select issuer from trust configuration"]
    C --> D["Get key source bound to issuer"]
    D --> E{"Are jku/x5u permitted by profile?"}
    E -->|No| X["Reject"]
    E -->|Yes, but mismatch config| X
    E -->|Yes and authorized| F["Fetch with SSRF/egress controls"]
    D --> G["Use trusted JWKS/certificate cache"]
    F --> H["Validate TLS, IP, redirects, and content"]
    H --> I["Select eligible public key"]
    G --> I
    I --> J["Verify signature"]
    J --> K{"Signature valid?"}
    K -->|No| X
    K -->|Yes| L["Validate issuer, audience, expiration, type"]
    L --> M["Authorize using verified claims"]
```

## 15. Pseudocode for Key-Source Selection Policy

```text
function resolveTrustedKey(token, expectedIssuer):
    require expectedIssuer in configuredIssuerAllowlist

    header = parseJoseHeader(token)
    require header.alg in policy[expectedIssuer].allowedAlgorithms

    configuredSource = policy[expectedIssuer].keySource

    if header.jku exists and header.x5u exists:
        require policy[expectedIssuer].allowsBothKeyHints

    if header.jku exists:
        require policy[expectedIssuer].allowsJku
        require canonicalUri(header.jku) == configuredSource.jwksUri

    if header.x5u exists:
        require policy[expectedIssuer].allowsX5u
        require canonicalUri(header.x5u) in configuredSource.allowedCertificateUris

    if header.jku or header.x5u:
        selectedUri = selectUriByIssuerPolicy(header, configuredSource)
        require uriPassesSsrfPolicy(selectedUri)
        response = fetchWithTimeoutAndSizeLimit(selectedUri)
        require redirectChainPassesPolicy(response)
        require responseSourceIsAuthorized(response.finalUri, configuredSource)
        keySetOrCertificate = validateFetchedKeyMaterial(response)
    else:
        keySetOrCertificate = loadFromConfiguredTrustedCache(configuredSource)

    key = selectEligiblePublicKey(keySetOrCertificate, header)
    require keyMatchesConfiguredAlgorithmAndIssuer(key, expectedIssuer)
    return key

function validateToken(token, expectedIssuer, expectedAudience):
    key = resolveTrustedKey(token, expectedIssuer)
    require verifySignature(token, key)
    claims = parseVerifiedClaims(token)
    require claims.iss == expectedIssuer
    require audienceMatches(claims.aud, expectedAudience)
    require temporalClaimsAreValid(claims)
    return claims
```

This pseudocode describes policy, not a complete implementation. `canonicalUri`, `uriPassesSsrfPolicy`, `fetchWithTimeoutAndSizeLimit`, and `validateFetchedKeyMaterial` must be implemented using proper URI/HTTP/X.509 libraries that check actual peer addresses and network policies. Do not use this pseudocode as grounds to hand-roll a URL parser or certificate validator.

## 16. Common Implementation Mistakes

### 16.1. Fetching `jku` Before Identifying a Trusted Issuer

The verifier reads the URL in the token and fetches it immediately. This simultaneously opens SSRF and allows key-source substitution.

**Mitigation:** select the key source from trust configuration by registered issuer; header URLs may be accepted only if permitted by the profile and pre-authorized.

### 16.2. Checking Hostnames via Substrings

Checking whether a string contains a trusted hostname can accept spoofed domains or hostnames with malicious suffixes.

**Mitigation:** use a standard URI parser, normalize hostnames, and match hosts/domains on exact boundaries.

### 16.3. Blocking `localhost` While Forgetting IPv6, Private, and Link-Local Ranges

Alternative address representations can reach the same internal resources.

**Mitigation:** check all non-public IPv4/IPv6 ranges, peer socket addresses, and DNS answers.

### 16.4. Allowing Automatic Redirects

A public URL can redirect to an internal address without passing initial destination checks.

**Mitigation:** disable redirects or re-validate every hop and resolved peer IP.

### 16.5. Assuming HTTPS Suffices to Trust a Key Source

HTTPS authenticates the URL's server. It does not prove the issuer authorized that host as its key-publishing source.

**Mitigation:** bind key sources to issuers via trusted configuration or bootstrapped metadata.

### 16.6. Accepting Embedded JWKs or Certificates Without Trust Verification

Attackers can generate key pairs and embed public keys inside tokens.

**Mitigation:** use keys solely from trusted sources; if a profile allows `jwk` or `x5c`, verify an independent trust binding.

### 16.7. Caching by Arbitrary URL or `kid`

Attackers can supply endless URLs/`kid` values to evade caches, driving up requests and memory usage.

**Mitigation:** cache by issuer and configured key-source identity; cap entry count, TTL, and refresh rate.

### 16.8. Ignoring Key-Fetch Errors and Accepting Tokens Anyway

When an endpoint errors, the verifier falls back to skipping signatures or trusting an arbitrary key.

**Mitigation:** if no trusted key is available and verification cannot occur, reject the token; use stale cache only under a separately defined stale-key policy.

## 17. Security Testing Scenarios

| Scenario | Expected outcome |
| --- | --- |
| `jku` pointing to the issuer's configured JWKS URI | Accepted only after response and JWK pass policy |
| `jku` pointing to an attacker-controlled host | Rejected or not fetched |
| `x5u` pointing to an attacker-controlled host | Rejected or not fetched |
| URL pointing to loopback/private/link-local | Blocked before connecting |
| DNS returning multiple IPs including a private IP | Blocked or connects only to policy-permitted IPs |
| DNS rebinding between resolve and connect | Disallowed connection must be blocked |
| Public URL redirecting to a private IP | Redirect blocked |
| URL using a non-HTTPS scheme | Rejected under production policy |
| URL with userinfo, unusual port, or malformed hostname | Rejected under URI policy |
| Invalid TLS certificate or hostname mismatch | Not downloaded / not trusted |
| Valid TLS, yet host not authorized by issuer | Key source rejected |
| JWKS containing private key material | Snapshot rejected |
| JWKS with key of wrong `kty`/`alg`/`use`/`key_ops` | Key not selected |
| Multiple indistinguishable matching keys | Ambiguity rejected |
| Token with self-generated key pair and own `jku` public key | Not accepted for the target issuer |
| `x5u` returning a valid cert outside trust anchor/profile | Rejected |
| Upstream timeout or oversized response | Fetch aborted; unverified token rejected |
| Upstream error while trusted cache remains within stale policy | Stale cache used only if policy allows |
| Continuous random `kid` values | No refresh storm or unbounded cache growth |

SSRF tests should run in an isolated test environment using mock endpoints to confirm requests are blocked; never probe production metadata or internal services.

## 18. Defense Checklist

- [ ] Never treat `jku` or `x5u` from an unverified JWT as a trusted key source.
- [ ] Bind each issuer to a registered JWKS/certificate source.
- [ ] Use `iss` solely to look up in the allowlist; match exactly after verification.
- [ ] Reject `jku`/`x5u` in profiles that do not need them; if supported, require authorized URIs.
- [ ] Never construct discovery/JWKS URLs by string concatenation from arbitrary issuers.
- [ ] Permit HTTPS only and enforce host/port/path policies.
- [ ] Check DNS, all A/AAAA records, and actual peer IP addresses.
- [ ] Block loopback, private, link-local, multicast, unspecified, and reserved ranges.
- [ ] Disable redirects or re-validate every hop.
- [ ] Set timeouts, response-size limits, concurrency limits, and rate limits.
- [ ] Apply egress network policies blocking access to sensitive networks.
- [ ] Verify TLS hostnames and certificate chains; never disable validation.
- [ ] Distinguish TLS server certificates from JWT signing certificates.
- [ ] Validate JWK/X.509 against `kty`, `alg`, `use`, `key_ops`, trust anchor, and purpose.
- [ ] Cache by issuer and configured key-source identity; update snapshots atomically.
- [ ] Never refresh merely because a signature failed; unknown `kid` refreshes only the configured source under rate limits.
- [ ] Never fall back to untrusted keys or skip verification on fetch failure.
- [ ] Log safe error codes without raw tokens or credentials.
- [ ] Test for key substitution, SSRF, DNS rebinding, redirects, and cache poisoning.

## 19. Self-Check Questions

**Question 1.** What resource does `jku` reference?

**Answer:** A JWK Set containing JSON Web Keys that may be used to select an eligible key.

**Question 2.** How does `x5u` differ from `x5c`?

**Answer:** `x5u` is a URI for downloading a certificate/certificate chain; `x5c` embeds the certificate chain directly in the JOSE Header.

**Question 3.** Why can fetching `jku` prior to signature verification create SSRF?

**Answer:** An unverified header is sender-controlled; the verifier can be tricked into sending requests to loopback, private networks, link-local addresses, or internal endpoints.

**Question 4.** Why is HTTPS to the `jku` URL insufficient to trust the public key?

**Answer:** HTTPS authenticates the URL's host server, yet does not prove the issuer authorized that server as a key source for the token.

**Question 5.** How does key-source substitution occur?

**Answer:** An attacker serves their own public key via a token-specified URL, signs the token with the matching private key, and gets the verifier to use that very public key for verification.

**Question 6.** Is `kid` a trust source?

**Answer:** No. `kid` is only a hint to pick a key inside an already trusted key set.

**Question 7.** If a system supports multiple issuers, can it derive `jwks_uri` by concatenating `iss` from the token into a discovery URL?

**Answer:** No. The issuer must belong to a trusted allowlist/registration; discovery metadata must be bootstrapped and verified against that configuration.

**Question 8.** When a trusted key cannot be retrieved, what should the verifier do?

**Answer:** Reject the token if verification cannot proceed; use stale cached keys only under a clearly defined stale-key policy. Never skip signature checks or accept token-supplied keys.

## 20. Reference Standards

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): defines `jku`, `x5u`, `x5c`, and JOSE Header Parameters.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWK Set and key properties.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `aud`, `exp`, `jti` claims and JWT structure.
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): X.509 certificate chain validation.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): binding keys to issuers, algorithm controls, and secure JWT verification.
- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI syntax and parsing.
- [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): URL, DNS, redirect, and network egress controls to prevent SSRF.

**Remember:** `jku` and `x5u` are merely pointers to key/certificate resources, not trust anchors. Verifiers must never let an unverified token choose its own key source. Bind key sources to registered issuers, enforce SSRF controls at both application and network layers, validate TLS and key material, and only then verify signatures and claims.

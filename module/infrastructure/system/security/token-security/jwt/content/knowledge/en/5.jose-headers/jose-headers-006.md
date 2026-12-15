# `jku` and the Risks of Fetching Key Sets from Untrusted URLs

## 1. What Is `jku` Used For?

JSON Web Signature (JWS) and JSON Web Encryption (JWE) can carry the JOSE Header parameter **`jku` (JWK Set URL)**. This parameter contains a URI pointing to a resource that provides a JSON Web Key Set (JWKS), i.e., a set of JSON Web Keys (JWKs). A JWK in that set may correspond to the key used to sign the JWS or handle JWE encryption.

Example of a JWS protected header:

```json
{
  "alg": "PS256",
  "kid": "issuer-signing-2026-02",
  "jku": "https://keys.example.org/issuer-a/jwks.json"
}
```

When deploying a model that uses `jku`, the recipient can use the URI to retrieve the JWKS, and then use `kid` and key policy to locate the appropriate key. However, the JOSE Header comes from the sender. Before the signature is verified, the `jku` value is **untrusted data**.

If a verifier takes an arbitrary URL from a token and sends an HTTP request to it, the token can become a vehicle that forces the verifying server to access other systems. This is a form of **Server-Side Request Forgery (SSRF)**. If a JWKS fetched from an attacker-controlled address is accepted as a key source, the attacker can also supply their own keys to mint forged tokens.

Principle:

> `jku` is only a reference to a key set. The verifier must have an independent trust policy for the JWKS source before fetching or using any key.

This lesson applies to JOSE/JWT in general, independent of Java, Spring Security, or any specific platform.

## 2. Structure and Meaning of `jku`

`jku` is a URI string. The referenced resource must represent a JWK Set in JSON Web Key Set format.

Example JWKS response:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "issuer-signing-2026-02",
      "use": "sig",
      "alg": "PS256",
      "n": "<RSA-modulus-base64url>",
      "e": "AQAB"
    }
  ]
}
```

Components:

- `keys` is an array of JWKs.
- `kty` describes the key type.
- `kid` matches the key against the identifier in the JOSE Header.
- `use` and `alg`, if declared, provide metadata on intended purpose and algorithm.
- `n`, `e` are the public components of an RSA key.

The modulus values above are placeholders, not a key usable for actual verification.

### `jku` Is Not a Key

`jku` carries no cryptographic key material. It merely points to where a JWKS may be retrieved. The recipient must still:

1. Determine whether the JWKS source is trusted in the context of the issuer and token type being processed.
2. Fetch the JWKS under a secure network policy.
3. Parse and validate JWK structure, size, and metadata.
4. Select a key matching `kid`, `alg`, key type, and purpose.
5. Verify the signature or perform the JWE operation per policy.
6. Validate issuer, audience, lifetime, and token profile.

Merely downloading valid JSON or finding a matching `kid` does not make a key trusted.

## 3. Why Fetching `jku` Directly from a Token Can Cause SSRF

SSRF occurs when a server-side application is induced to send requests to an address controlled by untrusted input. If JWT verification logic automatically fetches `jku`, a token sender can control the destination of requests originating from the verifying server.

Example of a forged token with protected header:

```json
{
  "alg": "PS256",
  "kid": "attacker-key",
  "jku": "http://127.0.0.1:8080/admin/jwks.json"
}
```

If the verifying service automatically fetches this URL, the request may hit a service listening only on the server's loopback interface. Other targets may include:

- Private addresses in internal networks or administrative services.
- Cloud infrastructure metadata services.
- Admin, metrics, debug ports, or internal APIs.
- Other hosts reachable from the verifying service's network zone.
- External resources used for port scanning, load amplification, or observing network behavior.

An attacker does not necessarily need to read the response. Forcing the server to issue a request to a sensitive address can already have impact—such as triggering internal actions, forging requests, or using response timing to infer reachability.

### Common Bypass Vectors

Checking only the initial host string is insufficient. The following cases can defeat URL control policies if unaddressed:

- URLs using alternative IPv4/IPv6 representations, numeric forms, or non-canonical encodings.
- Hostnames that resolve to private IPs after string checks.
- DNS changing results between check time and connect time (DNS rebinding).
- HTTP redirects from an allowed host to a disallowed host.
- URLs containing userinfo, unusual ports, fragments, encoded characters, or inconsistently normalized internationalized hostnames.
- Network proxies resolving DNS or following redirects under rules different from the application.
- URLs targeting metadata services or special addresses where filters check IPv4 only and miss IPv6.

Therefore, URI validation must be paired with network controls at the connection layer and deployment environment.

## 4. Key Source Substitution Risk

SSRF is one issue; **trusting the wrong JWKS** is another. Suppose a verifier receives a token with:

```json
{
  "alg": "PS256",
  "kid": "attacker-key",
  "jku": "https://attacker.example/jwks.json"
}
```

If the verifier fetches a JWKS from this address and uses a key from it to verify the signature, an attacker can:

1. Generate their own key pair.
2. Publish the public key in a JWKS they control.
3. Sign a forged JWT with their private key.
4. Send the JWT with `jku` pointing to their JWKS.
5. When the verifier trusts the token-supplied key source, the forged signature passes verification.

This is a **trust-on-first-use from token data** flaw: the recipient lets the very object being verified specify the key used to verify itself. The mathematical signature may be completely valid, yet the key does not belong to a trusted issuer.

TLS alone does not solve this problem. HTTPS authenticates a server by domain name and protects the transport channel to that server; it does not prove that the domain declared in the token is a valid issuer. An attacker-owned HTTPS endpoint can still hold a valid TLS certificate for its own domain.

## 5. Secure Trust Model for JWKS

The JWKS source should be bound to a trusted issuer or administrative configuration. The verifier must determine in advance **which issuers are allowed**, **which JWKS URI belongs to each issuer**, **which algorithms are accepted**, and **which keys are used for which purposes**.

Recommended model:

```text
Endpoint / application policy
  -> select trusted issuer and token profile
  -> obtain JWKS URI from configuration or verified metadata
  -> fetch JWKS over HTTPS with network controls
  -> validate JWKS and select key by kid + alg + key purpose
  -> verify signature / process JWE
  -> validate iss, aud, exp, and claims
```

Conceptual configuration example:

```yaml
trustedIssuers:
  - issuer: "https://identity.example"
    jwksUri: "https://identity.example/.well-known/jwks.json"
    allowedAlgorithms:
      - "PS256"
    acceptedTokenTypes:
      - "at+jwt"
    allowedKeyTypes:
      - "RSA"
```

This is an application-managed configuration example, not a mandatory standard format. The JWKS URI is bound to the issuer in configuration. If a token contains `jku`, the verifier can:

- Ignore `jku` and use the configured JWKS URI; or
- Accept it only when the value matches the exact URI configured for that issuer/profile after applying well-defined canonicalization rules.

Never use `jku` to dynamically add new issuers, hosts, or key sources. If a protocol permits multiple JWKS sources, the source list must be established outside the token and bound to a verified issuer identity.

## 6. Requirements When Fetching JWKS Over the Network

JOSE RFCs specify that fetching JWKS resources over HTTP must use TLS and the recipient must verify server identity. In implementation, ensure both TLS authentication and destination allowlisting policies.

### Use HTTPS Only and Verify TLS

- Allow only the `https` scheme; reject `http`, `file`, `ftp`, `gopher`, and schemes unsupported by the profile.
- Validate the certificate chain, hostname, and certificate validity window under standard TLS rules.
- Never disable certificate verification to "fix" JWKS fetch errors.
- Never automatically downgrade from HTTPS to HTTP when an endpoint fails.
- Never send cookies, internal credentials, or sensitive headers to a JWKS server unless specified by the protocol and the source is trusted.

HTTPS protects the transport path; it is not a substitute for JWKS source allowlisting.

### Control Host, Port, and IP Addresses

If dynamic URIs are required within a governed protocol, enforce a strict allowlist:

1. Parse the URI using a standard parser; reject malformed URIs or disallowed components.
2. Accept only hostnames registered in the allowlist per issuer/profile; restrict ports per policy, typically standard HTTPS port only.
3. Reject userinfo, fragments, and components unnecessary for the profile.
4. Resolve all A/AAAA records; reject loopback, private, link-local, multicast, unspecified, reserved, and other special-use ranges.
5. Ensure the IP actually connected to is the validated IP; prevent DNS rebinding and mismatches between resolution and connection.
6. Combine with an egress firewall or network policy to block the verifying server from reaching internal networks and metadata services.

Do not rely solely on a regex or hostname string comparison. Hostname canonicalization, IDN/punycode, trailing dots, IPv6 literals, and ports must align consistently across the allowlist, DNS resolver, HTTP client, and proxy.

### Handling Redirects

Redirects can turn an initially allowed URL into a disallowed destination. The safest choice for JWKS endpoints is to **disable automatic redirects**. If operational protocols require redirects, re-validate scheme, hostname, port, DNS, and IP addresses at **every redirect hop**, and cap the redirect count. Never forward authorization headers or cookies to another host.

### Request and Response Limits

Set explicit limits:

- Timeouts for connection, TLS handshake, and response reading.
- Maximum redirect count if supported.
- Response size limits both before and after decompression.
- Limits on the number of JWKs in `keys`, individual key sizes, and JSON depth/complexity.
- Accept only JWKS JSON format per profile; reject HTML, login pages, or malformed responses.
- Check HTTP status codes and handle errors per policy; do not parse error responses as valid JWKS.
- Rate-limit fetches and cap concurrent connections.

Never allow a single token to force the service to download unbounded data or re-fetch the same resource per request.

## 7. Safe `jku` Processing Flow

The diagram below illustrates an API that trusts only a configured JWKS URI:

```mermaid
flowchart TD
    A["Receive untrusted JWT"] --> B["Select issuer/profile from endpoint configuration"]
    B --> C["Parse protected header with limits"]
    C --> D{"Does profile use jku?"}
    D -- No --> E["Use configured JWKS URI"]
    D -- Yes --> F{"Does jku match trusted source policy?"}
    F -- No --> X["Reject"]
    F -- Yes --> E
    E --> G["Fetch JWKS from configured source over HTTPS"]
    G --> H["Validate TLS, DNS, IP, redirects, timeouts, and response"]
    H --> I{"JWKS valid and belongs to issuer?"}
    I -- No --> X
    I -- Yes --> J["Select key by kid, alg, kty, and purpose"]
    J --> K["Verify signature / process JWE"]
    K --> L{"Cryptographic protection valid?"}
    L -- No --> X
    L -- Yes --> M["Validate iss, aud, exp, and profile"]
    M --> N{"Claims valid?"}
    N -- No --> X
    N -- Yes --> O["Accept token"]
```

Pseudocode:

```text
function verifyToken(token, endpoint):
    policy = trustedPolicyFor(endpoint)
    header = parseProtectedHeaderWithLimits(token)

    require header.alg in policy.allowedAlgorithms

    jwksUri = policy.configuredJwksUri
    if header.jku exists:
        require policy.acceptsJku
        require header.jku matches policy.configuredJwksUri
        jwksUri = policy.configuredJwksUri

    jwks = fetchJwksSafely(
        jwksUri,
        requireHttps = true,
        validateTls = true,
        validateDestination = true,
        redirects = false,
        timeouts = policy.timeouts,
        responseLimit = policy.maxJwksBytes
    )

    require jwks is a valid bounded JWK Set
    key = selectExactlyOneKey(jwks, header.kid, header.alg, policy)
    claims = verifyJwsSignature(token, key, [policy.allowedAlgorithm])
    require signatureVerificationSucceeded
    require claims.iss == policy.expectedIssuer
    require policy.expectedAudience in claims.aud
    require timeClaimsAreValid(claims)
    return claims
```

This pseudocode expresses policy, not a specific library API. If the profile does not use `jku`, ignore any URI in the header and always use the configured JWKS source. If the profile permits `jku`, matching must be strictly defined; never treat a similar-looking hostname as sufficient to establish trust.

## 8. Validating JWKS After Fetching

Once the request completes, the response still needs validation before caching or use.

Core steps:

1. Validate HTTP status, Content-Type per profile, and response size limits.
2. Parse JSON strictly, rejecting duplicate member names and invalid structures.
3. Require the JWK Set object to contain a `keys` array property.
4. Limit the number of keys, key component sizes, and total parse time.
5. Reject keys with invalid structure or cryptographic parameters.
6. Select a key from the correct issuer's set; verify `kid`, `kty`, `alg`, `use`, `key_ops`, and profile constraints.
7. Never use private key material from a public JWKS; if private key fields appear in a public source, treat it as a critical incident and do not use that key.
8. Cache the response only after all required structural and policy checks pass.

A JWK Set can hold keys for multiple purposes or multiple algorithms. Not every key in `keys` is suitable for verifying the current token. Key selection must bind specifically to the algorithm and context.

## 9. Caching, Refreshing, and Handling Missing `kid`

Fetching JWKS on every request both wastes resources and widens the attack surface. Caching reduces network requests, yet must be tied to a trusted source with clear refresh rules.

Recommendations:

- Cache by issuer and configured JWKS URI, never by arbitrary `jku` URLs from tokens.
- Respect appropriate cache metadata and set a policy-defined maximum age.
- When `kid` is not found, refresh only the configured JWKS source; never initiate requests to a new URI supplied by the token.
- Rate-limit refreshes, coalesce concurrent requests (single-flight/request coalescing), and consider a brief negative cache for unknown `kid` values.
- Do not let tokens with varying `jku` values grow cache entries without bound.
- When the JWKS endpoint fails, serve stale cache only within policy-permitted duration and conditions; if safe verification is impossible, reject.
- Maintain a rapid update process when a key is revoked or a JWKS source is compromised.

Example:

```text
cache key = (trusted issuer, configured JWKS URI)
lookup key = (kid, allowed algorithm, key purpose)

if kid is not found:
    refresh configured JWKS once within rate limit
    retry lookup

if no unique acceptable key:
    reject token
```

Never cache a key globally by `kid` alone. Multiple issuers can share the same `kid` value; caches must preserve issuer and JWKS source boundaries.

## 10. Comparing `jku`, `jwk`, `kid`, and `x5u`

The following parameters relate to keys but are not interchangeable:

| Header Parameter | Meaning | Risks / Controls Required |
| --- | --- | --- |
| `jku` | URI pointing to a remote JWK Set | SSRF, spoofed JWKS sources, redirects, and DNS |
| `jwk` | A JWK embedded directly in the JOSE Header | Sender can supply their own key; trust only when profile establishes key provenance |
| `kid` | Key identifier for lookup in a key set | Duplicates, missing values, ambiguity, or cross-issuer lookup |
| `x5u` | URI pointing to an X.509 certificate resource | Similar SSRF risks plus certificate chain validation requirements |
| `x5c` | Embedded X.509 certificate chain | Must validate chain to trust anchor and identity binding; never trust merely because a certificate is present |

Common thread: **a parameter referencing a key or certificate does not establish trust on its own**. The recipient needs a trust source, algorithm policy, and cryptographic verification.

## 11. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Fetching `jku` directly from tokens | SSRF against internal networks or metadata services | Use a configured JWKS URI, or match strictly against an allowlist |
| Requiring only that the URL starts with `https://` | Attacker HTTPS hosts can still be fetched | Bind the URI to a trusted issuer/profile |
| Disabling TLS certificate verification | An intermediary can tamper with JWKS responses | Enable full TLS and hostname verification |
| Allowing automatic redirects | Valid URL redirects to an internal address or different host | Disable redirects or re-validate every hop |
| Checking DNS only once | DNS rebinding or IP change between check and connect | Pin the checked IP to the connection, control resolvers and egress |
| Blocking only private IPv4 ranges | Misses IPv6 loopback/link-local or special ranges | Inspect all A/AAAA records and enforce egress policies |
| Accepting any key from the fetched JWKS | Attacker supplies keys and forged tokens | Bind JWKS to a trusted issuer |
| Failing to limit response size | Memory/CPU exhaustion or parser DoS | Bound bytes, key count, time, and JSON depth |
| Refreshing on every random `kid` | Overloads the JWKS endpoint | Rate limiting, single-flight, and negative caching |
| Caching by token-declared URL or `kid` | Mixing trust sources and cache poisoning | Cache by issuer and configured URI |
| Using JWKS when issuer/audience is wrong | Validly signed token for wrong context gets accepted | Validate `iss`, `aud`, lifetime, and profile completely |

## 12. Test Suite for `jku`

Suppose an API trusts only issuer `https://identity.example` and the configured JWKS URI is `https://identity.example/.well-known/jwks.json`.

| Case | Expected Result |
| --- | --- |
| Token without `jku`, key fetched from configured JWKS URI, valid signature and claims | **Accept** |
| Token with `jku` matching configured URI, profile permits `jku`, all checks pass | **Accept** per policy |
| Token with `jku` pointing to an external sender-controlled domain | **Reject**, do not fetch URL |
| Token with `jku` pointing to `127.0.0.1`, `::1`, or private addresses | **Reject**, issue no request |
| Token with `jku` using `http` or unsupported scheme | **Reject** |
| Initially allowed URL redirects to another host | **Reject** or do not follow redirect |
| Hostname resolves to private/link-local IP | **Reject** |
| DNS changes between check and connection | Connection must not reach disallowed address; if unguaranteed, **reject** |
| Invalid TLS certificate or hostname mismatch | **Reject** |
| JWKS response exceeds size or key count limits | **Reject** |
| Malformed JWKS JSON or duplicate member names | **Reject** |
| Valid JWKS without matching `kid` | **Reject** after rate-limited refresh |
| `kid` matches a key, but `alg`/key type mismatches | **Reject** |
| JWKS endpoint errors, but cached data remains valid per policy | Proceed only if cache meets trust and freshness policy |
| JWKS endpoint errors and no usable cached key exists | **Reject** |
| Token has valid signature but wrong `iss` or `aud` | **Reject** |

SSRF testing must verify **that no outbound request is sent** to prohibited addresses, not merely inspect the final API response. Test IPv4, IPv6, redirects, DNS rebinding, proxies, and metadata addresses in an isolated test environment.

## 13. Key Takeaways

- `jku` is a URI referencing a JWKS; it is neither a key nor proof of issuer identity.
- The JOSE Header is untrusted input prior to verification. Never let a token arbitrarily choose where the server fetches keys.
- Use a configured JWKS URI bound to a trusted issuer; if a profile permits `jku`, match against allowed sources.
- When fetching JWKS over the network, enforce HTTPS, TLS verification, and controls over host, DNS, IP, redirects, timeouts, response size, and egress.
- Validate JWKS, JWK, `kid`, `alg`, key type, and purpose before use.
- Caching and refreshes must be bounded, partitioned by issuer/trusted source, and paired with key revocation procedures.
- After verifying signatures, still validate `iss`, `aud`, lifetime, and token purpose.

### Standards References

- [RFC 7515 — JSON Web Signature (JWS), Section 4.1.2](https://www.rfc-editor.org/rfc/rfc7515): `jku` definition and protection requirements when retrieving a JWK Set.
- [RFC 7516 — JSON Web Encryption (JWE), Section 4.1.4](https://www.rfc-editor.org/rfc/rfc7516): `jku` in JWE and referencing key sets.
- [RFC 7517 — JSON Web Key (JWK), Section 5](https://www.rfc-editor.org/rfc/rfc7517): JSON Web Key Sets and key collections.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): binding issuer, algorithm, key, and verification context.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP semantics and redirects.

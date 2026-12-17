# Selecting a Trusted Issuer Configuration Before Token Validation

An ID Token in OpenID Connect (OIDC) is a JWT issued by an OpenID Provider (OP) so that the client can verify the user authentication result. Before verifying the signature or using any claims, the client must determine **which issuer is trusted**, fetch the configuration and verification keys from that trusted source, and then validate the token against the selected configuration.

The issuer is the party responsible for issuing the ID Token. The `iss` claim inside the token is merely self-asserted data from the token; it does not prove on its own that the issuer is trustworthy. If a client reads `iss` from an unverified token and then fetches the corresponding discovery URL or `jwks_uri`, an attacker can cause the application to retrieve keys from a server they control. Therefore, issuer configuration must start from a trusted setup defined by the application or organization.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, selecting the issuer is the foundational step for securely validating ID Tokens, distinguishing environments and tenants, managing signing keys, and preventing issuer spoofing. These principles apply to web, mobile, and service applications, regardless of Java, Spring, or any specific framework.

## 1. Who is the Issuer and Why Must It Be Trusted First?

In OIDC, the issuer is the OP that issues the ID Token. The issuer identifier value is represented as a URL, for example:

```text
https://identity.example.com
```

The OP publishes OIDC Discovery metadata at an endpoint that typically has the form:

```text
https://identity.example.com/.well-known/openid-configuration
```

The metadata describes the issuer and its associated endpoints/capabilities, such as `authorization_endpoint`, `token_endpoint`, `userinfo_endpoint`, and `jwks_uri`. The client uses the metadata to know where to obtain public keys and how to communicate with the OP.

In an ID Token, the `iss` claim must identify the exact issuer that issued the token. However, a token can be crafted by anyone before its signature is verified. Consequently, the client must not treat an unverified `iss` value as a trustworthy instruction for locating an authentication server on its own.

The secure flow is:

1. The application has a preconfigured issuer or selects an issuer from an administratively approved list.
2. The client fetches the discovery metadata for that issuer over HTTPS.
3. The client verifies that the `issuer` field in the metadata matches the configured issuer exactly.
4. The client retrieves `jwks_uri` from the verified metadata and downloads the public keys from that endpoint over a trusted channel.
5. Upon receiving an ID Token, the client verifies the signature using a key from the selected issuer and verifies that the `iss` claim matches that issuer.

Do not start by reading `iss` from an unverified JWT and fetching metadata or JWKS from that URL. Doing so can introduce an SSRF vulnerability, allow an untrusted token to dictate which host the backend contacts, or cause the client to trust an attacker's keys.

## 2. Trusted Issuer Configuration Sources

A client can obtain issuer configurations from several trusted sources:

| Source | Usage | Required Controls |
| --- | --- | --- |
| Application deployment configuration | The issuer is set in environment-specific configuration such as development, staging, and production. | Only authorized personnel or pipelines may modify it; protect configuration from unauthorized tampering. |
| Organization-managed issuer list | Enterprise applications allow a set of approved OPs. | Explicit allowlist; each issuer is bound to the appropriate tenant, policy, and client. |
| Identity provider onboarding workflow | Administrators add a new OP after verifying the domain, metadata, and trust policy. | Approval workflow, domain verification, and change logging. |
| Static configuration in native apps | The application connects only to the OP chosen by the application publisher. | Do not allow untrusted input to override the issuer or discovery URL. |

If a product supports multiple issuers, each issuer needs its own trust configuration. Do not use a domain substring or broad wildcard to treat every similar host as trusted. For example, `identity.example.com.attacker.test` is not `identity.example.com`; arbitrary string comparisons can lead to faulty domain checks.

For applications with organization/tenant selection, the tenant must be determined through an onboarding workflow, a verified domain, or controlled login information. Do not let users enter an arbitrary issuer URL and have the backend fetch that URL without validation and approval.

## 3. Reading OIDC Discovery from the Configured Issuer

After selecting the issuer, the client retrieves the discovery document according to OIDC rules. Abbreviated metadata example:

```json
{
  "issuer": "https://identity.example.com",
  "authorization_endpoint": "https://identity.example.com/authorize",
  "token_endpoint": "https://identity.example.com/token",
  "userinfo_endpoint": "https://identity.example.com/userinfo",
  "jwks_uri": "https://identity.example.com/.well-known/jwks.json",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public"],
  "id_token_signing_alg_values_supported": ["RS256", "ES256"]
}
```

The example above only illustrates the key fields. Real-world metadata may contain many other fields, and the list of algorithms depends on the OP.

The client needs to verify:

- **Issuer match:** the `issuer` value in the metadata must equal the configured issuer exactly, including scheme, host, path, and trailing `/` rules according to the identifier published by the OP.
- **Secure connection:** access metadata and JWKS over HTTPS, verify the server certificate, and do not disable TLS verification on errors.
- **Endpoint origin:** `jwks_uri` must come from the verified issuer's metadata, not from an arbitrary header or claim inside the JWT.
- **Redirect policy:** restrict or validate HTTP redirects; do not allow metadata to lead the client to endpoints outside the trusted scope if policy does not permit it.
- **Network scope:** backend services should restrict allowed outbound destinations so that metadata cannot direct queries to sensitive internal addresses or infrastructure metadata services.

### Issuer Identifiers Must Be Compared Exactly

In OIDC, `iss` in the ID Token must match the OP's issuer identifier. You should not normalize strings on your own and treat different strings as identical, for example:

```text
https://identity.example.com
https://identity.example.com/
http://identity.example.com
https://login.identity.example.com
```

These are distinct identifiers. The client must use the exact configured and published value. If an OP changes its issuer, that is a trust configuration change requiring deliberate deployment and approval.

## 4. Fetching and Managing Verification Keys from JWKS

`jwks_uri` in the metadata points to the JSON Web Key Set (JWKS) document, which contains the public keys the OP uses for token signature verification. An abbreviated JWKS may look like this:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "key-2026-01",
      "use": "sig",
      "alg": "RS256",
      "n": "<public-modulus>",
      "e": "AQAB"
    }
  ]
}
```

The client selects the matching key based on `kid` in the JOSE header of the ID Token, while also checking key type and intended use. `kid` is only a hint to locate a key in the JWKS; it is not proof of authentication. If no matching key is found, the client must reject verification until an updated JWKS is fetched from the trusted source.

JWKS management principles:

- Only fetch JWKS from the `jwks_uri` obtained from the issuer's verified metadata.
- Only accept keys that match the configured signing algorithm and key usage.
- Do not accept symmetric keys or keys self-embedded in the token header unless explicitly specified by a protocol and configured as trusted for that issuer.
- Cache JWKS to reduce latency and load on the OP, but enforce a refresh policy aligned with cache headers or provider configuration.
- When encountering an unknown `kid`, perform a controlled single JWKS refresh; rate-limit refreshes to prevent request storms or DoS.
- Support key rotation: an OP may publish both old and new keys simultaneously during a transition window. Clients should not hardcode a single `kid` if the provider follows a rotation process.

Do not fetch JWKS from `jku`, `x5u`, or URLs provided by an untrusted token header unless a specific profile explicitly specifies it and the source is securely bound. For standard OIDC, the client uses `jwks_uri` from the trusted issuer's metadata.

## 5. Multiple Issuers and Multi-Tenant Models

An application may support multiple OPs, such as a SaaS application allowing users to sign in with their organization. In this case, the application must determine the expected issuer before validating the token.

A tenant configuration may store:

| Attribute | Example | Purpose |
| --- | --- | --- |
| Internal tenant | `tenant-north` | Identifies the organization within the application system. |
| Trusted issuer | `https://login.example-idp.com/tenant-north/v2.0` | Binds tokens to a specific OP/tenant. |
| Discovery URL | Discovery URL constructed or provided per the selected OP's rules | Fetches metadata for the approved issuer. |
| Client ID | `app-portal-123` | Identifies the application receiving the ID Token. |
| Sign-in policy | Required MFA, verified domain, or allowed groups | Enforces the organization's access requirements. |

Do not configure an overly broad multi-tenant issuer and accept any tenant simply because the signature is valid. If an OP supports templated issuers or shared endpoints, the client must apply the provider-documented rules to determine the specific tenant and issuer, then verify `iss` and tenant-identifying claims strictly according to the contract.

Common mistakes in multi-tenant systems:

- Reading `tenant_id` from an unverified token to select the JWKS or issuer.
- Checking only a domain suffix using unsafe string comparisons.
- Sharing a key cache across issuers without partitioning by issuer.
- Accepting an ID Token issued for another tenant or another client.
- Failing to bind the application session to the tenant the user selected at sign-in.

Metadata and JWKS caches should be partitioned by the exact configured issuer identifier. Do not use `kid` alone as a global cache key because multiple issuers may use the same `kid` value for different keys.

## 6. ID Token Validation Order After Selecting the Issuer

Selecting a trusted issuer and retrieving verification keys establishes trust. Only then does the client validate the ID Token. A general flow:

1. Retrieve the issuer configuration selected by the application from the trusted list.
2. Load or use cached metadata, confirming `metadata.issuer` matches the configuration exactly.
3. Fetch JWKS from the verified `jwks_uri` and select the key matching `kid`.
4. Verify that the signing algorithm is in the application's allowlist and compatible with the key.
5. Verify the JWT signature using the issuer's public key.
6. Verify that `iss` in the payload matches the selected issuer exactly.
7. Verify that `aud` contains the application's `client_id`; verify `azp` when required by OIDC, especially when multiple audiences are present.
8. Verify `exp`, `iat`, and related time conditions; apply a small, bounded clock skew.
9. Verify that `nonce` matches the pending request if the authorization request sent a nonce.
10. Only after all checks succeed should `sub` and identity claims be used to create or update the application session.

Internal implementation ordering may be optimized, but unverified claims must never be used to decide whether to trust an issuer or fetch keys. Do not simply decode a JWT and treat the payload contents as trustworthy; both the signature and all OIDC conditions must be verified.

### Signing Algorithms Must Be Restricted

The client should configure an allowlist of permitted ID Token algorithms based on metadata, security policy, and library capabilities. Do not accept an algorithm merely because the token header requests it. Reject `alg=none` and algorithm confusion attacks, such as using a public key as an HMAC secret. The key and algorithm must be compatible; `kid` must never allow the client to select a key outside the issuer currently being verified.

## 7. Do Not Confuse ID Tokens with Access Tokens

An ID Token proves authentication results to the client; an access token grants access to a resource server. Both token types may be issued by the same issuer, but they have different audiences and purposes.

| Check | ID Token | Access Token |
| --- | --- | --- |
| Primary consumer | OIDC client / relying party | Resource server / API |
| Audience | Must include the client's `client_id` | Must target the API/resource server per the token contract |
| Issuer | Must match the selected OP | Must match an issuer trusted by the API |
| Specific claims | May contain `nonce`, `auth_time`, `acr`, and identity claims | May contain scopes, roles, or API permissions |
| Purpose | Verify the user's authentication session for the client | Determine resource access permissions |

Do not send an ID Token to an API in place of an access token. Likewise, do not use an access token as proof of sign-in unless a separate protocol explicitly defines how to interpret it. A resource server needs its own issuer and audience configuration tailored to the API it protects.

## 8. Handling Errors and Issuer Configuration Changes

| Scenario | Safe Handling |
| --- | --- |
| Issuer in metadata does not match configuration | Reject the metadata; do not use JWKS or endpoints from that document. |
| Failed to fetch metadata/JWKS | Use valid cached data according to policy or temporarily reject validation; do not fall back to an unknown issuer. |
| `kid` does not exist in JWKS cache | Perform a bounded single JWKS refresh; if still no matching key exists, reject the token. |
| Invalid signature | Reject the ID Token; do not attempt to fetch keys from a URL supplied by the token. |
| `iss` mismatch | Reject the token, even if the signature verifies with some key. |
| Issuer changes domain or path | Update configuration through an approval workflow and verify the new metadata; do not follow arbitrary redirects automatically. |
| OP rotates keys | Fetch updated JWKS per cache policy; support a transition window with old/new keys if published by the OP. |
| User selects an unapproved tenant | Do not create a session; require onboarding or selection of an allowlisted issuer. |

If an OP goes offline, the client must clearly define how long cached metadata/JWKS may continue to be used. Caching provides short-term fault tolerance, but using stale keys for too long can prevent the client from noticing revoked or replaced keys. Cache policy must balance availability with trust-update speed.

## 9. Example: Enterprise Application Supporting Two Issuers

An enterprise portal supports two organizations: North and South. Each organization has its own OP.

1. The administrator onboards both issuers and stores the exact approved issuer identifiers and discovery URLs.
2. A user selects the North organization. The application retrieves the North issuer configuration from the allowlist, not from an arbitrary URL parameter.
3. The client fetches North's OIDC metadata over HTTPS and verifies that `issuer` matches the configuration.
4. The client fetches JWKS from North's `jwks_uri` and caches it under the North issuer.
5. After the authorization flow, the client receives an ID Token. The client uses a key from North's JWKS, verifies the signature, and checks `iss`, `aud`, `exp`, `iat`, and the transaction's nonce.
6. If the token has South's `iss` or another application's audience, the client rejects it and does not create a North session.
7. When the North OP rotates keys, the client refreshes JWKS according to policy and continues validating tokens with valid published keys.

If the application read an unverified `iss` from the ID Token and then fetched the corresponding JWKS, users could be directed to a fake issuer controlled by an attacker. Selecting the issuer from an allowlist before processing the token prevents the token from dictating the key source.

## 10. Trusted Issuer Setup Checklist

- [ ] The issuer is selected from configuration or an administratively approved list.
- [ ] Unverified `iss` is never used to automatically fetch discovery metadata or JWKS.
- [ ] Discovery metadata is fetched over HTTPS and the `issuer` field matches the configuration exactly.
- [ ] `jwks_uri` is obtained exclusively from the verified metadata of that issuer.
- [ ] The JWKS cache is partitioned by issuer; a refresh policy and request rate limit are enforced for unknown `kid` values.
- [ ] Keys are selected by `kid`, key type, intended use, and an allowlisted algorithm.
- [ ] The ID Token signature is verified, along with `iss`, `aud`, `azp` when required, `exp`, `iat`, and `nonce`.
- [ ] Multi-tenant systems enforce specific issuers/tenants and do not accept broad wildcards.
- [ ] Changes to issuers, domains, discovery URLs, or keys are managed through a trusted workflow.
- [ ] ID Tokens are never sent to APIs in place of access tokens.

ID Token validation begins with selecting the right issuer. When the issuer is preconfigured, metadata is verified, JWKS is fetched from a trusted source, and the token is checked against the expected issuer/audience/nonce, the client avoids letting untrusted tokens control the key source or establish sessions from a forged identity.

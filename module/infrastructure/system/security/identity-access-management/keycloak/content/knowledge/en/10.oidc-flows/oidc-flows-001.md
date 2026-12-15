# Discovery and Establishing a Trusted Issuer

OIDC Discovery allows an application to retrieve the metadata of an identity provider: where to start login, where to exchange a code for tokens, where to fetch public keys, and which protocol capabilities are advertised. It helps the application avoid hardcoding individual endpoints.

However, discovery does not decide on its own whether a provider is trustworthy. **The application must have a trust basis for an issuer before using that issuer's metadata.** A server operated by an attacker can also have valid HTTPS, return well-formed metadata, and sign tokens that are completely valid under its own keys.

This lesson builds the trust chain from issuer configuration to discovery, JWKS, and tokens in Keycloak, and explains the impact of reverse proxies, multiple realms, and multiple tenants.

## 1. An Issuer Is the Identity of the Issuing Party

An issuer is the identifier of the token-issuing party in a protocol context. For a Keycloak realm, the issuer typically has the form:

```text
https://identity.example.test/realms/workforce
```

It is different from:

```text
https://identity.example.test
https://identity.example.test/realms/workforce/protocol/openid-connect/token
https://identity.example.test/realms/master
```

The first line is the hostname root, the second is the token endpoint, and the third is a different realm. Do not treat them as alternative representations of the same issuer.

A deployment may have a different context path or hostname configuration. Do not assume every Keycloak deployment does or does not have an `/auth` prefix; obtain the deployment's true public issuer and compare it against actual metadata and tokens.

### Issuer matching must be exact

The issuer in the trust configuration, the `issuer` field of the metadata, and the `iss` claim of the token must satisfy an exact protocol match.

Do not strip paths, drop trailing slashes, switch to a similar-looking realm, or compare only the hostname to get a token accepted. Convenient normalizations like these can erase the boundary between issuers.

An OIDC issuer is a URL with protocol constraints; in typical deployments it uses HTTPS and carries no query or fragment. Configure the agreed canonical form rather than rewriting strings at runtime based on received tokens.

## 2. The Discovery Endpoint of a Realm

For the example issuer:

```text
https://identity.example.test/realms/workforce
```

the corresponding OIDC discovery endpoint is typically:

```text
https://identity.example.test/realms/workforce/.well-known/openid-configuration
```

Example query to inspect the metadata:

```bash
curl --fail --silent --show-error \
  'https://identity.example.test/realms/workforce/.well-known/openid-configuration'
```

This is an example with an illustrative domain. Tooling must verify TLS normally; disabling certificate verification is not a fix for trust configuration.

For an issuer with a path, follow OIDC Discovery rules and use an appropriate library. Do not take the URL construction rules of a different OAuth metadata standard and apply them arbitrarily to OpenID configuration.

Discovery is typically public metadata. Do not send user passwords, client secrets, or admin tokens just to read published metadata.

### An illustrative response

```json
{
  "issuer": "https://identity.example.test/realms/workforce",
  "authorization_endpoint": "https://identity.example.test/realms/workforce/protocol/openid-connect/auth",
  "token_endpoint": "https://identity.example.test/realms/workforce/protocol/openid-connect/token",
  "userinfo_endpoint": "https://identity.example.test/realms/workforce/protocol/openid-connect/userinfo",
  "jwks_uri": "https://identity.example.test/realms/workforce/protocol/openid-connect/certs",
  "response_types_supported": ["code"],
  "grant_types_supported": ["authorization_code", "refresh_token", "client_credentials"],
  "code_challenge_methods_supported": ["S256"],
  "id_token_signing_alg_values_supported": ["RS256"]
}
```

This response is shortened for illustration; it is not an exhaustive list or a guarantee that every realm only supports these values.

## 3. Reading Metadata with the Right Meaning

| Field | Purpose |
|---|---|
| `issuer` | Confirms the issuing party identity against expected configuration |
| `authorization_endpoint` | Starts the appropriate authorization/login flow |
| `token_endpoint` | Exchanges a code or uses an allowed grant |
| `userinfo_endpoint` | Retrieves user information according to token, scope, and mappers |
| `jwks_uri` | Published public key source for verifying appropriately signed data |
| `response_types_supported` | Server response type capabilities |
| `grant_types_supported` | Advertised grant capabilities |
| `code_challenge_methods_supported` | Advertised PKCE capabilities |
| `token_endpoint_auth_methods_supported` when present | Client authentication methods advertised by the server |
| Logout/revocation/introspection endpoints when present | Additional functions per metadata and corresponding protocol |

Server capability fields do not on their own grant permission to a specific client. The server advertising client credentials does not mean every public client is allowed to use that grant. An advertised algorithm also does not mean a consumer should accept every algorithm the server is capable of handling.

The ID token algorithm field describes the scope of that token type. Do not assume it is the complete verification contract for every access token or custom token in the system.

Metadata must be used alongside client configuration, Client Policies, and the organization's security profile.

## 4. The Trust Chain Must Start Outside Unverified Tokens

A proper trust chain:

```mermaid
flowchart LR
    R[Governed issuer configuration or registry] --> I[Select expected issuer]
    I --> D[Fetch discovery over trusted channel]
    D --> M[Verify metadata issuer and endpoints]
    M --> J[Fetch JWKS from confirmed source]
    J --> S[Verify signature and algorithm]
    S --> C[Check iss, aud, expiration, and protocol conditions]
    C --> A[Enforce permissions and data scope]
```

The starting point is not "read `iss` from an arbitrary JWT and download that URL." An unverified payload is sender-supplied data, not a trusted instruction for the server to make network requests.

### A dangerous design

```text
receive JWT from request
read iss without verification
fetch iss + discovery path
take keys from that metadata
if signature is valid then accept
```

An attacker can self-issue a token with their own issuer. The signature will verify successfully using the key they publish, yet the application never had any reason to trust that identity.

This approach can also create SSRF when the server is directed toward internal addresses or disallowed network destinations.

### Controlled issuer selection

With multiple issuers, an unverified value may be read to look up a governed registry, but only accepted if it matches an allowed entry exactly. Do not fetch arbitrary URLs from a token.

```text
issuer_hint = read for classification, not trusted yet
entry = trusted_registry.lookup_exact(issuer_hint)
if entry does not exist:
    reject

verify token using the entry's policy and key source
check that verified iss still matches expected issuer
```

Reading to classify is different from trusting a claim. The final decision is only made after full verification.

## 5. HTTPS Is Necessary but Not Sufficient to Establish Trust

TLS verifies the server by certificate and protects transport according to trust configuration. It does not prove that the domain is authorized by the organization to act as the application's identity provider.

For example, `https://login.attacker.example` can have a valid certificate. That does not make its tokens valid for `billing-api`.

You need all of the following at the same time:

- An approved issuer in configuration/registry.
- Normally verified TLS.
- Metadata whose `issuer` matches expectations.
- Policy-compliant endpoints and key sources.
- A token whose signature and claims satisfy the contract.

If there is a step to onboard a new issuer, that is a trust governance operation: confirming the owner, tenant, client, audience, key source, and operational requirements. Do not treat a form that takes a discovery URL as sufficient to open up data access.

## 6. Checking Endpoints in Metadata

Even after trusting an issuer, metadata must still be handled properly and the use of URLs within it must be protected.

Check:

```text
does the returned issuer match exactly?
are endpoint URLs valid and using allowed schemes?
are network destinations within the deployment design?
how are redirects handled when fetching metadata/JWKS?
is the response well-formed with required fields present?
```

Not all endpoints have to share the same hostname in every architecture. A deployment may use backchannel paths or differently designed endpoints. However, those differences must be explicitly configured and governed, not accepted arbitrarily from untrusted input.

If internal endpoints are allowed, they must be permitted destinations under network policy. If not allowed, requests that fetch metadata/JWKS must be controlled to avoid reaching out-of-scope network zones.

Do not trust a `jku`, `x5u`, or arbitrary key URL in a JWT header just because the token suggests using it. The key source must be bound to the confirmed issuer and securely configured library mechanisms.

## 7. JWKS: Trust the Key Source, Not Just `kid`

A JWKS is a set of public keys in JSON format per the corresponding contract. In Keycloak, discovery typically points `jwks_uri` to the realm's certs endpoint.

A JWT may carry a `kid` to help select a key. `kid` is only a key identifier within a context—not proof that a key is trustworthy and not a system-wide unique identifier.

You must:

- Fetch keys from the JWKS of a trusted issuer.
- Select the right key type and usage per the profile.
- Enforce allowed algorithms in both configuration and data.
- Scope key caches to the appropriate issuer/JWKS source, not solely to `kid`.
- Never accept out-of-policy algorithms or skip signatures when a key is not found.

Two issuers can have the same `kid`. If the cache uses only `kid` as a global key, a consumer may retrieve the wrong public key or mishandle trust boundaries.

Do not use an RSA public key as an HMAC shared secret simply because a JWT chooses a different algorithm. The library must be configured for the allowed key types and algorithms.

### JWKS must not contain private keys for consumers

Verifiers need public keys, not Keycloak's signing private keys. If a system requires downloading a realm private key to every API to check JWTs, that is a model that needs to be revisited.

A client's private key used for `private_key_jwt` is also a different object from the realm private key used to sign issued tokens.

## 8. Token Verification After Discovery

Discovery provides information to configure verification; it does not perform verification of every token itself.

### For ID tokens

The client must check the relevant OIDC requirements, including signature per method/flow, issuer, client audience, expiration, nonce when used, and authorized party conditions where applicable.

Do not merely check that `sub` exists or that the token can be decoded. An ID token from a trusted issuer that was issued for a different client is not on its own a valid login result for the current application.

### For access tokens at an API

The API checks according to the access token contract:

```text
allowed issuer
valid signature and algorithm if the token is a locally verified JWT
audience intended for the API
expiration and relevant profile conditions
correctly namespaced roles/scopes
tenant and resource scope
```

Do not use `azp` alone in place of audience. The client that requested the token and the API permitted to receive the token are two different concepts.

Do not use an ID token in place of an access token just because both have the same `iss`. If the system uses opaque tokens or an introspection mechanism, follow that contract rather than trying to decode them as JWTs.

### Identity must be bound to the issuer

A subject should be understood within the context of its issuer:

```text
(issuer, subject)
```

Two realms having the same `sub` string does not mean it is the same person. Automatically merging accounts by email or display name can mislink identities across sources.

## 9. Keycloak Behind a Reverse Proxy

Hostname/proxy misconfiguration often causes metadata to return endpoints or an issuer that does not match the URL the application uses.

For example, the application expects:

```text
https://identity.example.test/realms/workforce
```

but metadata or tokens instead refer to:

```text
http://keycloak-node:8080/realms/workforce
```

Do not fix this by disabling issuer checks or accepting any string ending with `/realms/workforce`.

Check:

- The public URL users/clients are designed to use.
- Keycloak hostname and context path configuration.
- Scheme/host/port forwarded by the reverse proxy.
- Which proxy headers are trusted and from where they are trusted.
- TLS termination and backchannel paths, if any.

Do not let arbitrary external requests influence the hostname via headers that the backend blindly trusts. URLs emitted in metadata and tokens must have a trusted configuration foundation.

### Public issuer and internal connectivity

A backend may need to connect to an internal endpoint due to network requirements. This does not automatically change the token's issuer to the internal hostname.

If the architecture supports separate backchannel endpoints, configure them via supported mechanisms while keeping issuer verification intact. Do not rewrite the `iss` claim or create an overly broad allowlist just to work around routing issues.

## 10. Multiple Realms, Multiple Tenants, and IdP Brokering

### Multiple realms

Each realm has its own issuer in the standard model. Trusting the `workforce` realm does not mean automatically trusting `master`, `tenant-a`, or a newly created realm on the same Keycloak instance.

A registry might take an internal specification form such as:

```yaml
trusted_identity_sources:
  tenant_a:
    issuer: https://identity.example.test/realms/tenant-a
    client_id: portal
    api_audiences:
      - billing-api
  tenant_b:
    issuer: https://identity.example.test/realms/tenant-b
    client_id: portal
    api_audiences:
      - billing-api
```

This is an illustrative application configuration, not a required Keycloak schema. Each entry must be explicitly onboarded and governed.

### One realm serving multiple tenants

Trusting the realm's issuer does not automatically grant every user in the realm access to every tenant. The API still needs to check membership and data/resource scope.

Discovery does not return a decision about which tenant a user is allowed to enter. Tenant information must come from a separately designed and verified source.

### Keycloak brokering external identity providers

If Keycloak acts as a broker to another IdP, the tokens the application receives from Keycloak are typically issued under the Keycloak realm's issuer in that flow. The upstream IdP's issuer is a separate trust context managed by Keycloak.

Do not replace the application's expected issuer with the IdP alias or a login hint value. A provider selection parameter does not on its own become proof of the verified token-issuing source.

## 11. Binding the Issuer to the Login Transaction

Applications supporting multiple issuers need to maintain the link between the login transaction and the issuer chosen at the start.

A transaction may store:

```text
expected issuer
client ID
redirect URI
state
nonce if the flow uses it
PKCE verifier if the flow uses it
transaction expiration
```

When the callback returns, the application checks the transaction and continues using the issuer/endpoints belonging to the stored context. Do not let an unverified parameter in the callback switch the token endpoint to another provider.

This helps avoid confusion across multiple providers and context-mixing attacks. If the library/profile supports issuer information in the authorization response, verify it against the protocol and expected issuer; do not use it to dynamically expand the registry.

State, nonce, and PKCE have distinct roles. Discovery does not replace them; nor do they replace final signature, issuer, and audience verification.

## 12. Metadata Caching and Key Rotation

You do not need to re-fetch discovery and JWKS on every request. Caching reduces latency and dependency on the identity system, but there must be a clear refresh and error-handling policy.

### Caching principles

- Bind metadata and key sets to the right issuer.
- Have appropriate lifetimes, refresh mechanisms, and monitoring.
- Handle metadata changes per policy rather than silently accepting a different issuer.
- When encountering an unknown `kid`, a controlled JWKS refresh may be needed.
- Rate-limit refreshes so arbitrary headers cannot trigger a request storm against Keycloak.

Do not skip verification if key loading fails. Do not treat an unfound `kid` as a reason to try a key outside the trusted source.

### Normal rotation

A rotation process must account for already-issued tokens still within their validity period, key transition windows, and consumer caches. Removing an old public key too early can prevent valid tokens in circulation from being verified.

On the consumer side, do not pin a single key and ignore the JWKS lifecycle if the profile requires rotation support. Conversely, do not retain old keys indefinitely when policy requires retiring them.

### When discovery/JWKS is temporarily unavailable

The system can continue using already-trusted metadata/keys within its cache limits and policy. That must be designed, observable, and time-bounded—not an indefinite trust mechanism.

If no trusted key is available to verify a new token or conditions are not met, fail appropriately. Do not fall back to only reading the payload or accepting unsigned tokens to keep the service running.

## 13. Diagnosing Common Errors

| Symptom | Investigation direction |
|---|---|
| Discovery returns 404 | Wrong realm, context path, hostname, or well-known path |
| `issuer` field does not match configuration | Expected issuer, hostname/proxy, and deployment configuration |
| Browser can reach it but backend cannot fetch it | DNS, TLS trust, network proxy, and endpoint path |
| Valid signature but rejected by issuer check | Wrong realm/URL or token from another source; do not disable check |
| Token from same realm but API rejects audience | Audience/mapper contract and whether token is used for the right purpose |
| Unknown `kid` after rotation | JWKS/cache and issuer scoping of the cache |
| Sometimes verifies, sometimes fails | Differing tokens/keys/caches/nodes; correlate with data |
| Metadata has unexpected HTTP/internal endpoints | Hostname, proxy headers, and backchannel configuration |
| Token from unknown issuer verifies with its own key | Trust bootstrap is wrong; not proof the issuer is allowed |

Do not add a new issuer just to make an error message disappear. First determine whether that token belongs to a source the application is actually permitted to trust.

When logging, include issuer, realm, `kid`, error code, and request reference at the necessary level. Do not write full tokens, authorization codes, client assertions, or secrets into diagnostic logs.

## 14. Process for Onboarding an Issuer

1. Confirm the owner and purpose of the realm/issuer.
2. Configure the expected issuer from a trusted governance source.
3. Fetch discovery using verified TLS.
4. Check the `issuer` field, required endpoints, and network destination policy.
5. Configure client method, algorithms, and key source matching the profile.
6. Run a real login/token request flow.
7. Verify the token for issuer, audience, expiration, and protocol conditions.
8. Verify that a token from a different realm, different audience, and an issuer outside the registry are all rejected within proper bounds.
9. Test JWKS refresh/rotation and behavior when the metadata source fails.
10. Document the owner, configuration, operational requirements, and change plan.

Successful discovery is only the connectivity and metadata-reading step. Evidence of completion must include token verification and rejection behavior for sources outside allowed boundaries.

## 15. Trust Boundary Verification Matrix

| Scenario | Outcome to confirm |
|---|---|
| Approved issuer, matching metadata, token with right audience | Valid flow works |
| Metadata returns a different issuer despite same hostname | Expected issuer is not silently changed |
| Token from another realm on the same Keycloak | Not trusted unless separately permitted |
| Token with issuer outside registry | Rejected before fetching arbitrary URLs |
| JWT brings its own unregistered key URL | Not used as a trusted key source |
| Two issuers share the same `kid` | Cache and key selection are not mixed |
| Valid signature but wrong audience | Rejected by the recipient |
| Expired token or wrong purpose | Not accepted solely because issuer is right |
| Proxy produces wrong public URL | Detected and fixed in configuration, verification not disabled |
| JWKS rotation | New keys accepted per policy; old keys have clear lifecycle |
| Repeated unknown `kid` | Rate-limited refresh, no load storm or skipped verification |
| Temporary metadata/JWKS outage | Cache and failure behavior comply with policy |
| Multi-issuer callback | Transaction remains bound to original expected issuer |
| Multiple tenants in same issuer | API continues checking resource tenant scope |

A trustworthy system does not merely know how to find Keycloak endpoints. It knows which issuer is allowed to represent which identities, where to obtain keys, and rejects any ungoverned boundary changes. Discovery serves that trust chain; it does not create it.
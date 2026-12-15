# Federation metadata

**Federation metadata** is the set of configuration information used by parties in an identity federation relationship to know how to communicate with and verify each other. Metadata can describe the issuer or entity ID, endpoints, supported protocols and bindings, response types, signing algorithms, public keys, certificates, validity periods, and related policies. In OpenID Connect (OIDC), metadata is typically published via a discovery document and JWKS; in SAML, metadata is represented by an XML entity descriptor.

This lesson belongs to the **Federation** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. When an application trusts an Identity Provider (IdP) for sign-in, metadata tells the application where to redirect users, where to receive tokens or assertions, and which keys to use for signature verification. Learners need to distinguish metadata from tokens/assertions, establish trusted sources, verify endpoints and keys, manage caching/rotation, detect metadata changes, and design a secure federation lifecycle.

Core point: **metadata is configuration data that directly impacts the trust boundary**. If an application fetches metadata from a forged source, accepts an unintended issuer, or uses the wrong key, an attacker can cause the system to validate tokens/assertions improperly or send sensitive information to attacker-controlled endpoints. Do not trust metadata merely because it is valid JSON or XML.

## 1. What does metadata do in federation?

Suppose a learning platform allows employees to sign in using their company's IdP. The application (relying party, RP, or OIDC client) needs to know:

- Which issuer/entity ID does the IdP have?
- Which endpoints are used to start login, exchange authorization codes, or fetch user info?
- Which public keys are used to verify token/assertion signatures?
- Which response types, signing algorithms, and protocol bindings does the IdP support?
- What versioning or refresh expiration does the metadata have?
- Which organization is responsible for publishing and modifying the configuration?

Metadata answers these configuration questions. It enables parties to set up the protocol without hardcoding every endpoint and key inside the application.

### 1.1. Metadata differs from tokens and assertions

| Component | Role | Example |
| --- | --- | --- |
| **Federation metadata** | Describes the configuration and capabilities of a federation participant. | OIDC discovery document, JWKS, SAML metadata XML. |
| **ID token** | Carries authentication results and claims for the OIDC client. | JWT containing `iss`, `sub`, `aud`, `exp`. |
| **Access token** | Grants access to resources/APIs per audience and scope. | Token intended for `learning-api`. |
| **SAML assertion** | Carries subject, authentication statement, and attributes in a SAML transaction. | XML assertion signed per profile. |
| **Protocol message** | Actual request/response in a single login event. | OIDC authorization response or SAML Response. |

Metadata typically outlives any single login transaction, yet can change when endpoints, keys, certificates, or policies change. Tokens/assertions are transactional data; they must be verified against the appropriate metadata and trust configuration.

### 1.2. Two primary metadata ecosystems

- **OIDC/OAuth metadata:** JSON document describing the issuer, endpoints, and supported capabilities; JWKS provides the public key set for signature verification.
- **SAML metadata:** XML describing the entity, IdP/SP roles, endpoints, bindings, signing/encryption keys, and organization details.

The two ecosystems share similar goals but differ in structure and trust rules. Do not take a field from OIDC discovery and treat it as directly equivalent to a SAML XML element.

## 2. Where does metadata sit in the login flow?

```mermaid
flowchart TD
    A["Administrator configures trusted IdP"] --> B["RP fetches metadata from verified source"]
    B --> C["Verify issuer/entity ID, endpoints, keys, and policy"]
    C --> D["Store trusted configuration and cache with TTL"]
    U["User initiates login"] --> E["RP uses approved endpoints"]
    D --> E
    E --> F["Browser redirects to IdP"]
    F --> G["IdP authenticates and issues response"]
    G --> H["RP verifies token/assertion using active trust/keys"]
    H --> I{"Valid issuer, audience, signature, expiration?"}
    I -->|"No"| X["Reject and log event"]
    I -->|"Yes"| J["Map subject to identity/account"]
    J --> K["Create session per policy"]
```

A secure workflow distinguishes two distinct moments:

1. **Establishing/updating trust:** the application obtains metadata, verifies its source, and accepts the configuration.
2. **Validating a transaction:** the application uses the trusted configuration to validate an actual response.

Never dynamically fetch metadata from a URL supplied in a login request and immediately use it to verify that very request's response. Doing so allows an attacker to choose both the issuer and keys the RP will trust.

## 3. OIDC Discovery metadata

OpenID Connect Discovery allows an OpenID Provider (OP) to publish its configuration as JSON. A common discovery document resides at the `/.well-known/openid-configuration` endpoint associated with the issuer per OIDC discovery rules.

Abbreviated example:

```json
{
  "issuer": "https://id.example.org",
  "authorization_endpoint": "https://id.example.org/oauth2/authorize",
  "token_endpoint": "https://id.example.org/oauth2/token",
  "userinfo_endpoint": "https://id.example.org/oauth2/userinfo",
  "jwks_uri": "https://id.example.org/oauth2/keys",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public", "pairwise"],
  "id_token_signing_alg_values_supported": ["RS256"],
  "scopes_supported": ["openid", "profile", "email"],
  "token_endpoint_auth_methods_supported": ["private_key_jwt", "client_secret_basic"],
  "code_challenge_methods_supported": ["S256"]
}
```

This is an illustrative example; actual values and endpoints are published by the OP. Applications must understand which fields are required by the specification and active profile, which are optional, and which features must be allowlisted by policy.

### 3.1. Important fields

| Field | Meaning | Required controls |
| --- | --- | --- |
| `issuer` | Exact identifier of the OpenID Provider. | Compare exactly against configured issuer and `iss` claim in ID tokens. |
| `authorization_endpoint` | Endpoint to start an authorization request. | Accept only HTTPS and endpoints belonging to the trusted OP. |
| `token_endpoint` | Endpoint to exchange codes or execute token requests. | Send appropriate client authentication; protect codes and secrets. |
| `jwks_uri` | Endpoint providing public keys. | Obtain from trusted metadata; verify TLS and inspect the key set. |
| `userinfo_endpoint` | Endpoint providing claims about the user via access token. | Call with an appropriate access token; validate response and subject. |
| `response_types_supported` | Response types supported by the OP. | Choose a secure flow; prefer Authorization Code Flow with PKCE for modern apps. |
| `subject_types_supported` | How the OP generates subject identifiers, e.g., public or pairwise. | Do not assume `sub` is always identical across clients. |
| `id_token_signing_alg_values_supported` | ID token signing algorithms advertised as supported by the OP. | Enforce a safe algorithm allowlist; never accept an algorithm just because metadata lists it. |
| `token_endpoint_auth_methods_supported` | Client authentication methods at the token endpoint. | Choose a method suited to client type and key/secret management. |
| `code_challenge_methods_supported` | Supported PKCE methods. | Prefer `S256`; do not downgrade to weaker methods merely for compatibility. |

A discovery document describes capabilities, not an invitation to accept every feature. The RP can permit only a vetted subset of flows, algorithms, and endpoints.

### 3.2. Issuer must match exactly

The issuer identifies the OP. In OIDC, the ID token's `iss` claim must match the issuer configured and trusted by the client. Do not automatically strip trailing slashes, alter casing, substitute hostnames, or normalize URLs in ways that collapse two distinct issuers into one.

For example, the following strings are not automatically the same issuer:

```text
https://id.example.org
https://id.example.org/
https://login.example.org
https://id.example.org/tenant-a
```

Applications must apply exact rules per OIDC and OP configuration. Never use an email domain or display name as a substitute for the issuer.

### 3.3. Discovery URLs and issuers with paths

An issuer may contain a path, such as `https://id.example.org/tenant-a`. Constructing the discovery URL follows OIDC Discovery rules; do not naively concatenate `/.well-known/openid-configuration` by intuition if your library/protocol profile specifies particular handling.

Use a tested OIDC library to construct discovery URLs, verify the issuer inside the document, and handle paths per specification. Avoid redirects or URL rewriting that causes metadata to return a different issuer than the requested one.

## 4. JWKS: public key metadata

A **JSON Web Key Set (JWKS)** is a JSON object containing a set of JWK public keys. OIDC discovery typically publishes `jwks_uri`; clients use this endpoint to obtain keys for verifying ID token signatures. JWKS is not a private key store and should not contain secret signing keys.

Abbreviated JWKS example:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-2026-11",
      "alg": "RS256",
      "n": "base64url-modulus",
      "e": "AQAB"
    }
  ]
}
```

The `n`, `e`, and `kid` values here are placeholders. Real JWKs follow key-type-specific structures; never use this example as a production key.

### 4.1. Common JWK fields

- `kty`: key type, such as `RSA` or `EC`.
- `kid`: key ID used to select the matching key for a JWT header.
- `use`: intended usage, such as `sig` for signing/verification.
- `alg`: associated algorithm if published.
- `n`, `e`: RSA public key parameters.
- `crv`, `x`, `y`: EC public key parameters.

The RP must verify that the key has an appropriate type and size, valid intended usage, an algorithm on the allowlist, and belongs to the JWKS of a trusted issuer. Never fetch `jku` or `x5u` self-declared by a token as a new key source unless an explicit trust policy permits it.

### 4.2. Selecting keys via kid

A JWT header may contain `kid` to indicate the signing key. The RP looks up the matching key in the JWKS fetched from the trusted issuer. If `kid` is not found, the client may refresh the JWKS once under a rate-limited mechanism to handle key rotation, but must not repeatedly fetch on every unknown token.

Important controls:

- Use only the JWKS URI obtained from metadata of the configured issuer.
- Limit response size, fetch timeout, and refresh frequency.
- Do not select a key solely by `kid`; check `kty`, `use`, `alg`, and key parameters.
- Do not allow tokens to select unconfigured algorithms.
- Reject/investigate duplicate `kid` values or ambiguous keys in a JWKS rather than picking arbitrarily.
- Cache JWKS reasonably and support rotation with overlap.

## 5. SAML metadata

In SAML 2.0, metadata is typically XML describing an **entity** and the SAML roles it performs. An organization can publish metadata for an Identity Provider (IdP), a Service Provider (SP), or multiple roles.

A document may contain:

- `EntityDescriptor`: identifies the entity via `entityID`.
- `IDPSSODescriptor`: IdP role details, login endpoints, and keys.
- `SPSSODescriptor`: SP role details, assertion consumer endpoints, and requirements.
- `SingleSignOnService`, `SingleLogoutService`: endpoints and bindings.
- `KeyDescriptor`: certificates/keys used for signing or encryption.
- `NameIDFormat`: supported NameID formats.
- `AssertionConsumerService`: SP endpoint receiving SAML responses.
- `validUntil`, `cacheDuration`: validity window and caching hints.
- `Organization`, `ContactPerson`: organization/contact details.

Abbreviated XML example:

```xml
<EntityDescriptor
    entityID="https://id.example.org/saml"
    xmlns="urn:oasis:names:tc:SAML:2.0:metadata">
  <IDPSSODescriptor
      protocolSupportEnumeration="urn:oasis:names:tc:SAML:2.0:protocol">
    <KeyDescriptor use="signing">
      <KeyInfo xmlns="http://www.w3.org/2000/09/xmldsig#">
        <X509Data>
          <X509Certificate>BASE64_CERTIFICATE_PLACEHOLDER</X509Certificate>
        </X509Data>
      </KeyInfo>
    </KeyDescriptor>
    <SingleSignOnService
        Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect"
        Location="https://id.example.org/saml/sso"/>
  </IDPSSODescriptor>
</EntityDescriptor>
```

This example shows only the conceptual shape; real deployment metadata requires namespaces, endpoints, roles, keys, and attributes conforming to the appropriate SAML schema/profile.

### 5.1. entityID and endpoints

`entityID` is the entity identifier in SAML. It does not have to be a browser-accessible URL, though it is commonly expressed as a URI. The SP must know which `entityID` is trusted and verify that responses/assertions carry the corresponding issuer.

Endpoints such as `SingleSignOnService` and `AssertionConsumerService` must be validated against accepted metadata. Bindings define how SAML messages are transmitted, such as HTTP-Redirect or HTTP-POST. Never accept endpoints from an unverified response to decide where to send sensitive data.

### 5.2. KeyDescriptor and certificates

`KeyDescriptor use="signing"` describes keys/certificates used to verify signatures from that entity or role per profile. `use="encryption"` can describe keys used to encrypt data sent to the recipient. If the `use` attribute is omitted, interpretation depends on SAML metadata rules and the application; do not assign semantics unsupported by the profile.

Certificates in SAML metadata are usually a mechanism to distribute public keys. Their presence in metadata does not automatically establish trust: the SP must verify that the metadata comes from an established source, such as a secure administrative channel, verified metadata signature, or agreed trust framework.

### 5.3. XML metadata must be parsed safely

Metadata XML is external data. Parsers must be securely configured:

- Disable external entity resolution (XXE) and unnecessary DTDs.
- Limit size, nesting depth, and parse time.
- Validate against schemas/profiles if required by implementation.
- Process XML signatures via a tested library; defend against signature wrapping.
- Verify signatures on the exact node/element being consumed, rather than checking for any signature somewhere in the document.
- Never use data from unverified metadata to alter production trust or endpoints.

SAML responses/assertions must also be verified for signature, issuer, audience, recipient, destination, validity window, `InResponseTo`, and replay per profile. Valid metadata does not replace per-assertion verification.

## 6. Establishing trust: where does metadata come from?

Metadata can be obtained in several ways:

1. **Manual configuration via admin channel:** an administrator enters a verified issuer, metadata URL, certificate, or key through an internal workflow.
2. **Discovery from a trusted issuer:** the organization already has a trusted issuer, then fetches metadata over HTTPS and verifies issuer/endpoints.
3. **Signed metadata:** the publisher signs metadata; the consumer verifies the signature using a pre-distributed trust anchor.
4. **Trust framework/federation operator:** a coordinating organization publishes metadata or trust bundles for members under shared policy.

HTTPS protects transport to the connected host, yet **does not itself answer whether that host is the IdP the organization intends to trust**. Trust bootstrapping must rely on verified configuration or trust relationships, not merely on a user-entered URL.

### 6.1. Do not trust client-controlled metadata URLs

If an application lets users supply a `metadata_url` in a request and the server fetches that URL, SSRF can arise. An attacker could cause the server to access internal addresses, forged metadata, or attacker-controlled endpoints.

Mitigations:

- Only authorized admins or onboarding workflows may add an IdP.
- Validate scheme/host and apply policy allowlists; prefer URLs stored in tenant configuration.
- Block loopback, link-local, private/internal addresses, and redirects to disallowed network zones.
- Limit redirects, DNS resolution, response sizes, and timeouts.
- Avoid fetching metadata in the login request path if it can be handled by a separate administrative job.
- Audit who added or changed a metadata URL and who approved it.

No simple IP allowlist replaces DNS rebinding and redirect protections; use the platform's hardened outbound fetch mechanisms.

### 6.2. Verifying issuer and tenant

A multi-tenant system may use many IdPs. Enforce bindings for:

- Which tenant approved which issuer/`entityID`.
- How user identity is mapped from `(issuer, subject)` or SAML `NameID`/attributes.
- Which endpoints/keys belong to that exact issuer's metadata.
- Which audience/client ID/ACS URL applies to the current application.
- Which claims are trusted to grant memberships or roles.

Never let one tenant declare another issuer and then use tokens from that issuer to access an existing tenant. Metadata must be bound to approved trust configurations and tenants.

## 7. Metadata and key rotation

Signing keys can change due to scheduled rotation, algorithm upgrades, suspected compromise, or provider changes. Metadata is one channel for distributing new public keys.

### 7.1. Normal rotation

A standard rotation plan typically follows these steps:

1. The IdP generates a new key pair and publishes the new public key in JWKS or SAML metadata.
2. During an overlap window, metadata may contain both old and new keys.
3. The IdP begins signing with the new key after RPs have had a chance to fetch and accept the new key set.
4. RPs verify tokens/assertions using the key matching `kid` or the metadata-accepted certificate.
5. Once valid tokens/assertions needing the old key have expired, the IdP removes the old public key on schedule.
6. RPs update their caches and stop trusting the old key per policy.

The overlap duration must account for cache TTL, propagation delay, token/assertion lifetimes, and rollout time across regions. Do not delete the old key too early while valid responses signed by it remain; conversely, do not keep old keys indefinitely.

### 7.2. Emergency rotation on suspected private key compromise

If a private signing key is compromised, normal rotation schedules may be inadequate. You must:

- Stop or restrict issuance using the compromised key.
- Issue a new key and update metadata over a verified trust channel.
- Determine the time window and scope of tokens/assertions signed by the old key.
- Revoke sessions/tokens or require re-authentication when risk demands.
- Update JWKS/metadata caches; early removal of the old key may be necessary.
- Notify affected RPs/tenants per the incident response process.
- Check whether an attacker could tamper with metadata URLs, DNS, CAs, or trust anchors.

**Removing a key from JWKS does not guarantee all RPs immediately stop trusting that key** if they cache aggressively or keep separate static copies. Incident plans must account for each RP's cache and trust mechanisms.

## 8. Caching, refresh, and metadata freshness

Metadata should not be re-fetched on every login request. Systems typically cache discovery documents, JWKS, or SAML metadata to reduce latency and improve availability. However, caching too long retains stale endpoints or keys; caching too briefly increases load and introduces external dependencies.

### 8.1. Cache policy

- Respect HTTP caching headers and metadata-specific `cacheDuration`/`validUntil` per protocol, while enforcing internal bounds.
- Store fetch timestamp, source, version/hash, issuer/`entityID`, and verification outcome.
- Use background refresh to prevent a thundering herd of login requests fetching metadata simultaneously.
- When fetches fail, a previously verified cached copy may be used within a bounded grace period per risk policy; never accept unverified new metadata just to preserve availability.
- Alert on metadata expiration, issuer changes, empty key sets, or unexpected endpoint changes.
- Prevent cache poisoning by keying caches on issuer/tenant and verified fetch source.

### 8.2. Unknown kid

When a JWT carries a `kid` absent from the JWKS cache, the issuer may have just rotated keys. The resource server/RP should perform a throttled JWKS refresh from the trusted URI and retry once. If no matching key is found, reject the token.

Never fetch a key URL from the JWT header, and never let an attacker send thousands of distinct `kid` values to force continuous JWKS fetches. Negative-cache unknown keys briefly and limit concurrent refreshes to prevent DoS.

### 8.3. Stale metadata and outages

If the IdP is temporarily unreachable:

- Use verified cached metadata/JWKS within policy bounds.
- Do not fail over to another issuer or bypass signature checks.
- Do not accept expired tokens merely because the discovery endpoint is down.
- Distinguish a metadata endpoint outage from suspected key/issuer compromise.
- Maintain a runbook for manual metadata updates through a verified emergency channel.

Availability must not be traded for accepting unclear trust sources.

## 9. Security-impacting metadata fields

Metadata does not just provide addresses. A minor change can alter authentication flows or redirect sensitive data.

| Component | Risk if altered | Controls |
| --- | --- | --- |
| `issuer` / `entityID` | RP trusts the wrong IdP or mis-maps subjects. | Exact match with trust config; approval for issuer changes. |
| Authorization/token endpoint | Authorization codes or client credentials sent to a rogue host. | HTTPS, host allowlist, redirect policy, endpoint review. |
| `jwks_uri` / signing key | RP verifies using attacker-controlled keys or misses rotation. | Obtain from trusted metadata, verify TLS/signatures, key policy. |
| Redirect URI / ACS endpoint | Responses sent to unwanted endpoints. | Client registration/metadata pinning and exact endpoint validation. |
| Signing algorithm | Downgrade to disallowed algorithms. | Independent algorithm allowlist; never blindly accept all advertised values. |
| NameID/subject/claim mapping | Identities linked to wrong users or given wrong roles. | Explicit mapping, tenant binding, never auto-merge by email. |
| Logout endpoint | Logout messages sent to wrong place or unverified. | Verify issuer, binding, signature, and request correlation per protocol. |
| Validity/cache fields | RP uses stale metadata or stops trusting metadata prematurely. | Bounded caching and freshness monitoring. |

### 9.1. Metadata endpoints and SSRF

Endpoints in metadata may be called directly by the server, such as token endpoints, JWKS URIs, UserInfo, or metadata refresh endpoints. If an attacker controls metadata, the server can be directed to internal hosts or unintended services.

Apply outbound request policies: HTTPS, redirect limits, DNS/IP validation, timeouts, response size caps, egress filtering, and source logging. Never allow metadata endpoints to change freely based on an unverified response.

### 9.2. Metadata changes requiring review

Some changes may be routine, such as adding a new key. Others require elevated approval:

- Issuer/`entityID` changes.
- Endpoint hostname changes.
- JWKS URI moves to another domain.
- Signing algorithms change or new algorithms appear.
- SAML ACS/SSO/SLO endpoints or bindings change.
- Subject/attribute mapping or assurance policies change.
- Unplanned trust anchor/certificate changes.

Compare hashes or diff metadata between fetches and raise alerts. A diff does not automatically prove malicious intent, yet gives operators visibility into trust-impacting changes.

## 10. Operating OIDC discovery and SAML metadata securely

### 10.1. OIDC discovery

A reference operational flow:

```text
registerTrustedIssuer(tenant, configuredIssuer):
    require administratorHasAuthority(tenant)
    require configuredIssuer is approved by organization policy

    document = fetchDiscoveryDocumentSafely(configuredIssuer)
    require document.issuer exactly matches configuredIssuer
    require all required endpoints use approved HTTPS origins
    require document signing algorithms intersect local allowlist
    require document supports an approved flow

    jwks = fetchJwksSafely(document.jwks_uri)
    validateJwksStructureAndKeyPolicy(jwks)

    storeVersionedTrustConfiguration(tenant, configuredIssuer, document, jwks)
    auditMetadataEnrollment(tenant, configuredIssuer)
```

This is conceptual pseudocode. Initial trust establishment still requires verifying the issuer through an authoritative channel. An HTTPS fetch only protects the connection to the selected host; it does not replace IdP approval.

### 10.2. SAML metadata

A SAML workflow may:

1. Obtain XML metadata from an approved admin URL/channel.
2. Parse safely, limit resources, and validate required schema/profile.
3. Verify metadata signatures if required by the trust model; trust keys used for verification must be distributed independently.
4. Inspect `entityID`, role descriptors, endpoints, bindings, certificates, and validity.
5. Diff changes against the accepted version; approve sensitive changes.
6. Store the verified version and hash, caching until an appropriate limit.
7. Use this configuration to validate each SAML response/assertion; never skip per-transaction validation.

### 10.3. Do not confuse metadata signing with assertion signing

- **Metadata signing** confirms the source and integrity of the metadata document under a known trust anchor.
- **Assertion/response signing** confirms the contents of a SAML message within a single transaction.
- **TLS** protects the transport connection to the endpoint.

These three mechanisms address different layers. Signed metadata does not mean every subsequent assertion is automatically valid; assertions must still verify signature, issuer, audience, recipient, destination, timestamps, and correlation.

## 11. Threat model for federation metadata

| Threat | How it happens | Impact | Controls |
| --- | --- | --- | --- |
| **Metadata spoofing** | Attacker supplies a forged discovery document/XML. | RP trusts a fake issuer, endpoint, or key. | Trust bootstrap, admin approval, metadata signatures, or verified distribution channels. |
| **JWKS key substitution** | JWKS URI is altered or token points to an untrusted key URL. | Forged tokens verified with attacker keys. | Use only JWKS URI from trusted metadata; ignore unauthorized self-declared key URLs. |
| **SSRF via metadata URL** | User enters a URL pointing to internal addresses or sensitive endpoints. | Server accesses internal network on attacker's behalf. | Admin-only onboarding, URL validation, egress filtering, redirect/DNS controls. |
| **Issuer mix-up** | Client fails to bind response to selected issuer. | Response from another IdP is accepted. | Exact issuer validation, `state`/`nonce`, issuer binding, and isolated client configs. |
| **Key rotation race** | IdP rotates keys while RP cache is stale or removes old key early. | Legitimate logins fail or wrong tokens are accepted. | Overlap, refresh throttling, cache policy, and rotation runbooks. |
| **Metadata cache poisoning** | Cache uses keys not bound to tenant/issuer or accepts responses from wrong source. | One tenant accidentally uses another tenant's trust config. | Key caches by `issuer+tenant`, provenance, and integrity checks. |
| **SAML XML signature wrapping / XXE** | Parser handles XML unsafely or verifies the wrong node. | Forged assertions consumed or unintended files/network read. | Hardened XML parser, exact-node signature verification, schema/profile, standard libraries. |
| **Algorithm downgrade** | Metadata/response advertises weak algorithms or RP accepts them. | Weakens signature verification strength. | Local algorithm allowlist, policy review, deprecate weak algorithms. |
| **Stale metadata** | RP uses old keys/endpoints too long. | Misses rotation or keeps trusting changed config. | Freshness monitoring, bounded cache, versioning/diffing, and incident updates. |
| **Tenant trust confusion** | One tenant's issuer/subject is used in another tenant. | Wrong identity mapping or cross-organization access. | Trust binding per tenant, issuer, and subject; separate authorization. |

## 12. Practical scenario: altered JWKS URI

**Context:** A learning platform trusts IdP `https://id.example.org`. The initial discovery document has `jwks_uri=https://id.example.org/keys`. After an unapproved configuration change, metadata points to `https://keys.attacker.example/jwks`. The attacker issues a JWT with an `iss` matching the IdP and signs it with their private key. The RP automatically fetches the new JWKS and uses that public key for verification.

**Analysis:**

1. The JWT signature may be mathematically valid, yet the public key comes from a source the organization no longer trusts.
2. The RP turned metadata into a dynamic trust anchor without change controls.
3. Checking only `kid`, `alg`, or `exp` without verifying the issuer and JWKS source allows forged tokens to be accepted.
4. If metadata URLs/issuers are configured per tenant, faulty caching could affect other organizations too.

**Redesign:**

- Bind the discovery document to an admin-approved issuer; verify `issuer` exactly.
- Accept JWKS URIs only within approved origins/hosts or established trust policies.
- Detect and review JWKS URI changes; distinguish normal key rollover from key-source changes.
- Cache metadata/JWKS per tenant and issuer; record provenance, version/hash, and fetch timestamp.
- Verify JWTs for issuer, audience, signature, algorithm, timestamps, and required claims.
- Upon signs of compromise, revoke the trust configuration/key, assess issued tokens, and require re-authentication if needed.

**Open question:** If the IdP merely adds a new key to its JWKS while keeping the same issuer and URI, should it be blocked? Not necessarily. That may be a normal rotation; check key policy, overlap, metadata source, and notification procedures. A change in URI or issuer usually carries larger trust impact than adding a key within an already-trusted JWKS.

## 13. Federation metadata management checklist

- [ ] Clear trust bootstrap source exists for every issuer/`entityID` and tenant.
- [ ] Distinguish metadata, tokens, assertions, and protocol messages.
- [ ] OIDC discovery documents must have `issuer` matching the trusted configuration exactly.
- [ ] Use only authorization/token/UserInfo/JWKS endpoints from verified metadata.
- [ ] Never fetch JWKS from arbitrary URLs in JWT headers or client requests.
- [ ] Verify algorithm, key type, key use, key ID, and enforce an independent allowlist.
- [ ] SAML XML is parsed safely; disable unnecessary XXE/DTD and defend against signature wrapping.
- [ ] Verify metadata signatures using an independently distributed trust anchor if required by the trust model.
- [ ] Inspect `entityID`, role descriptors, endpoints, bindings, certificates, and validity.
- [ ] Cache metadata/JWKS per `issuer+tenant`; enforce freshness, refresh, throttling, and outage policies.
- [ ] Have key rotation overlap procedures and emergency handling for private key compromise.
- [ ] Monitor diffs/hashes and require approval when issuer, endpoints, JWKS URI, algorithms, or mappings change.
- [ ] Protect metadata fetches against SSRF, DNS rebinding, redirects, and oversized responses.
- [ ] Never allow one tenant's metadata to automatically become trust for another tenant.
- [ ] Still fully verify every ID token/SAML assertion: signature, issuer, audience, expiration, `nonce`/`state`/correlation, and replay.
- [ ] Audit metadata changes without logging client secrets, private keys, or tokens.

## 14. Self-check questions

**1. Is federation metadata a login token?**  
No. Metadata describes configuration, endpoints, keys, and participant capabilities; tokens/assertions are transactional messages carrying authentication results or permissions.

**2. What information does an OIDC discovery document typically provide?**  
Issuer, authorization/token/UserInfo endpoints, JWKS URI, response types, subject types, signing algorithms, and other supported methods.

**3. Does JWKS contain private keys for the RP to verify tokens?**  
No. JWKS publishes JWKs; the RP uses the matching public key to verify signatures. Private signing keys must be protected by the IdP.

**4. If a JWT has a `kid` missing from the JWKS cache, what should be done?**  
Refresh JWKS once from the trusted URI under a rate-limited mechanism to handle rotation; if no matching key is still found, reject the token. Never fetch a key URL declared by the token itself.

**5. Is HTTPS sufficient to trust any arbitrary metadata URL?**  
No. HTTPS protects the connection to the host, yet the organization must still verify whether the host/issuer is actually the IdP they intend to trust.

**6. How does SAML metadata signing differ from assertion signing?**  
Metadata signing protects the configuration document; assertion signing protects the authentication content of a specific transaction. Assertions must still be verified independently.

**7. Why shouldn't end users be allowed to enter metadata URLs freely?**  
The server could be abused to fetch internal addresses (SSRF) or establish trust with a rogue IdP. IdP onboarding requires authorization, source verification, and auditing.

**8. When an IdP rotates signing keys, how long should old keys be kept?**  
According to an overlap plan accounting for cache TTL, token/assertion lifetimes, and RP propagation lag. If an old key is compromised, emergency handling may require early removal and re-evaluating issued tokens.

**9. Does valid metadata make a SAML assertion automatically valid?**  
No. The RP must still verify signature, issuer, audience, recipient, destination, timestamps, `InResponseTo`, and replay protection per profile.

**10. Why must metadata caches be bound to tenant and issuer?**  
To prevent one tenant from accidentally using another tenant's endpoints or public keys, which causes trust confusion and wrong identity mapping.

**Takeaway:** Federation metadata is configuration with the power to shape who is trusted, which endpoints are called, and which keys are used for verification. Establish trust from verified sources, check issuers/endpoints/keys, harden metadata fetches and XML parsing, manage caching/rotation under control, and still validate every token or assertion per protocol before creating principals and sessions.

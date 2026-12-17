# Compromising JWKS, Discovery, or Issuer Configuration

## Lesson Objectives

After this lesson, learners will be able to describe the chain of trust connecting the issuer, OpenID Provider (OP), Discovery metadata, JWKS, and token verifier; identify ways attackers can compromise or alter these components; assess the impact on ID token and access token validation; design controls for issuer configuration, metadata/JWKS fetching, key selection, and caching; and build an incident response procedure when an issuer or signing key is suspected of compromise.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps distinguish OAuth 2.0 used for authorization from OpenID Connect (OIDC) used for authentication, covering authorization codes, PKCE, scopes, access tokens and ID tokens, token validation, session management, consent, refresh and revocation, and attack defenses for web, mobile, and service applications. The content applies at the protocol and general security architecture level; framework-specific material exclusive to Java, Spring, or Spring Security is omitted.

## Chain of Trust in Token Verification

When receiving a JWT, a resource server or OIDC client cannot simply read the payload and trust the claims. It must verify the signature using an appropriate key, then check issuer, audience, expiration, token type, and the requirements of the active profile.

In OIDC, the chain of trust generally flows as follows:

1. The application is configured with a specific issuer trusted by the organization.
2. The application fetches the issuer's Discovery metadata over HTTPS.
3. Metadata publishes endpoints, including `jwks_uri` for retrieving the public key set.
4. The application downloads the JWKS from the accepted `jwks_uri` and uses the matching key to verify the JWT.
5. The application verifies that the token's `iss` claim matches the configured issuer exactly, while also verifying `aud`, `exp`, `nbf`, `iat` when appropriate, and other mandatory claims.

```mermaid
flowchart TD
    A[Configured and trusted issuer] --> B[Discovery metadata over HTTPS]
    B --> C[Verify issuer and endpoint metadata]
    C --> D[Accepted jwks_uri]
    D --> E[Fetch JWKS and manage cache]
    E --> F[Select appropriate public key]
    F --> G[Verify JWT signature]
    G --> H[Check iss, aud, exp, and profile]
    H --> I[Accept token]
```

Every link in the chain can become an attack point. If the issuer configuration is altered, Discovery is spoofed, `jwks_uri` is redirected to an attacker-controlled key source, or the public key set is replaced, the verifier can accept signatures created by the attacker. The attacker can then forge identities or privileges within any resource server trusting that compromised issuer/key.

JWKS typically contains public keys, not private signing keys. Reading a public JWKS is not a confidentiality breach. The grave risk lies in altering JWKS, controlling where JWKS is loaded from, stealing private signing keys, or tricking the verifier into trusting a key that does not belong to the expected issuer.

## Assets and Trust Boundaries to Protect

| Asset | Why It Matters | Consequence if Compromised or Altered |
|---|---|---|
| Issuer configuration | Determines which OP is permitted to issue tokens for the application. | The verifier may mistakenly trust an attacker-controlled issuer. |
| Discovery metadata | Publishes issuer, endpoints, and `jwks_uri`. | Clients may load keys from or send requests to spoofed endpoints. |
| JWKS endpoint and JWKS content | Supplies public keys for signature verification. | Forged keys can be used to validate forged tokens. |
| OP private signing key | Used to sign ID tokens or JWT access tokens. | Attackers can sign forged tokens that appear valid. |
| DNS, TLS, and domain certificates | Protects clients connecting to the right host. | Traffic can be redirected or spoofed if the trust chain breaks. |
| DNS/CDN/object storage/reverse proxies | May serve metadata and JWKS. | Published contents can be tampered with or served inconsistently. |
| Deployment pipelines and secret/config stores | Deliver issuer, endpoint, and key configurations to runtime. | Malicious configurations can be legitimately shipped via a compromised pipeline. |
| JWKS cache and key rotation state | Governs which keys verifiers currently trust. | Old/forged keys may stay trusted or valid keys may be evicted prematurely. |

The trust boundary extends beyond the OP. Domains, DNS accounts, cloud providers, CDNs, storage buckets, CI/CD, secret managers, and configuration admin rights can all influence whom a verifier trusts.

## Discovery and JWKS Compromise Scenarios

### Compromising Accounts or Metadata Hosting Infrastructure

An attacker compromises administrative access to DNS, cloud storage, CDN, web servers, or deployment pipelines serving `/.well-known/openid-configuration` or JWKS. They modify metadata to point `jwks_uri` to a different host or replace JWKS contents with public keys they control.

If verifiers automatically accept the updated metadata without binding the issuer and endpoint origin, tokens signed with the attacker's private key can pass signature verification.

### Hijacking the Issuer Domain or DNS

If the issuer domain is hijacked, DNS records altered, or TLS termination compromised, clients may fetch metadata/JWKS from spoofed infrastructure. Having valid HTTPS certificates for a hijacked host does not make a spoofed issuer legitimate; the root of trust must be a pre-configured, out-of-band verified issuer.

### Altering Issuer Configuration in the Application

Attackers can modify environment variables, config files, tenant databases, remote configs, or startup flags to swap the issuer. If an app accepts arbitrary user-supplied issuer URLs and auto-discovers them, it can be tricked into trusting an attacker-operated OP.

### SSRF via Discovery or `jwks_uri`

If a backend pulls an issuer or `jwks_uri` directly from untrusted input, an attacker can coerce the server into requesting internal addresses, cloud metadata services, or unexpected hosts. This is a Server-Side Request Forgery (SSRF) risk, even when the intended purpose is merely fetching public keys.

### Abusing JWT Headers to Control Key Sources

JWT headers can carry fields such as `kid`; some ecosystems also recognize `jku` or `x5u`. `kid` is only a hint to pick a key inside an already-trusted JWKS—never a URL to fetch keys from. If a verifier reads `jku`/`x5u` from a token and fetches it without strict allowlisting, attackers can dictate the public key source or trigger SSRF.

### JWKS Cache Poisoning or Key Confusion

A verifier may pick the wrong key due to colliding `kid` values, ambiguous multi-key sets, poisoned caches, or unrestricted algorithms. If the verifier searches by `kid` and tries arbitrary keys/algorithms, key confusion or algorithm confusion flaws can emerge.

### Stealing Private Signing Keys

Private keys can be extracted from HSM/KMS, filesystems, backups, container images, pipelines, or operator accounts. Attackers can then sign forged JWTs without touching JWKS. While verifiers continue trusting the corresponding public key, forged tokens pass signature verification.

## Impact on OAuth 2.0 and OIDC

When the issuer/Discovery/JWKS chain is compromised, impact depends on token types and the APIs trusting them:

- **Authentication forgery:** forged ID tokens can cause OIDC clients to establish sessions for non-existent principals or assign wrong identities.
- **API privilege forgery:** forged JWT access tokens can assert arbitrary scopes, roles, tenants, or audiences chosen by the attacker.
- **Account takeover:** attackers can impersonate users or services to access data and functionality.
- **Cross-tenant boundary bypass:** forged tokens can assert another tenant/subject if APIs rely purely on claims without policy checks.
- **Service disruption:** blocked JWKS endpoints or broken metadata can trigger widespread token validation failures.
- **Data leakage:** accepted forged tokens open paths to APIs and sensitive data.
- **Loss of immediate revocation:** already-issued or cached forged tokens may keep being accepted until verifiers learn of the incident or tokens expire.

Merely updating JWKS does not ensure every verifier immediately stops trusting a compromised key. Some verifiers cache keys, some use static configs, and some rarely refresh JWKS. You need a coordinated plan for key rotation, cache invalidation, and response across each resource server and client.

## Controlling Issuer Configuration

The issuer is the trust anchor of verification configuration. Applications should:

- Configure issuers from an administrator-controlled trusted list/value.
- Never allow requests, headers, query parameters, token claims, or end users to change trusted issuers.
- In multi-tenant setups, map tenants to issuers via a governed registry; never auto-discover arbitrary tenant-submitted URLs.
- Compare the `iss` claim against the configured issuer using exact comparison, not hostname-only or prefix matching.
- Separate issuers and configs across development, staging, and production environments.
- Protect config stores, pipelines, deployment rights, and audit configuration changes.
- Require controlled approval and deployment when changing issuers; never automatically trust a new issuer merely because a redirect or metadata response specifies it.

Example trusted configuration:

```yaml
trusted_issuers:
  - issuer: https://identity.example.com/tenant-a
    client_id: employee-portal
    allowed_jwks_hosts:
      - identity.example.com
```

This is an illustrative structure. Some legitimate OPs host `jwks_uri` on a dedicated domain different from the issuer host. When a different host is required, explicitly add that host to the trust policy after verifying against OP documentation and administrators; never blindly enforce a strict same-host rule.

## Controlling Discovery Metadata and `jwks_uri`

When fetching metadata:

1. Start only from an already-trusted issuer.
2. Construct the Discovery URL per OIDC Discovery rules; never pull arbitrary URLs from JWTs or requests.
3. Connect over HTTPS, validating hostname, certificate chain, and certificate expiration.
4. Verify that the `issuer` field in metadata matches the configured issuer exactly.
5. Validate endpoints against policy: allowed schemes, hosts, ports, and paths.
6. Restrict redirects; never follow redirects to unapproved hosts.
7. Restrict outbound DNS/IP resolution and block internal networks/cloud metadata services to mitigate SSRF.
8. Cap timeouts, response sizes, redirect counts, and metadata/JWKS refresh frequency.
9. Validate required JSON/schemas and fail closed on errors.

Do not force every endpoint to share the issuer's exact hostname if a valid profile/provider specifies otherwise. Instead, use an explicitly verified and governed endpoint/host allowlist. The essential rule is that endpoints must never be dictated by untrusted data and must remain within the issuer's trust policy.

Discovery metadata is commonly protected by HTTPS and issuer verification; do not assume JSON metadata always carries an independent digital signature. If your organization uses signed metadata or an additional trust framework, verify per that profile while keeping issuer and fetch-source controls intact.

## Never Let a JWT Dictate Where to Fetch Keys

Verifiers should obtain the JWKS URI from the trusted issuer's Discovery metadata or governed static configuration. JWT headers and payloads are untrusted data until signatures and claims are validated.

Principles:

- Use `kid` strictly as a selector inside an already-trusted JWKS; never treat it as a URL or arbitrary filename.
- Never load `jku` or `x5u` from tokens unless explicitly designed by profile, allowlisted by source, and strictly protected against SSRF.
- Never use `iss` from an unverified token to auto-discover a new issuer.
- Never let the token dictate the signing algorithm via `alg` outside an application-configured allowlist.
- Never blindly try every key/algorithm when a matching key is missing.
- Never accept `alg=none` for tokens requiring signature verification.

Token headers can only help pick one key from a key set already established by trust configuration. After selecting a key, the verifier must still verify the signature and security claims.

## Selecting Keys Safely from JWKS

A JWKS may contain multiple public keys to support multiple algorithms, clients, or rotation windows. Verifiers must select keys matching the token and profile:

- Look up the key by `kid` if the token carries `kid`; treat `kid` as untrusted input.
- Verify `kty`, `crv`, or key parameters compatible with allowed algorithms.
- Check `use` if present—typically requiring signature usage (`sig`).
- Check `key_ops` if present—must permit verification (`verify`).
- Confirm the signing algorithm is in the application's allowlist and compatible with the key.
- If multiple keys match or `kid` is ambiguous, reject rather than picking arbitrarily.
- Never use an encryption public key (`enc`) to verify signatures (`sig`).

Do not assume `kid` is globally unique across systems; it only has meaning within a specific issuer/JWKS. Cache keys must be namespaced by issuer plus `kid`, never `kid` alone.

## JWKS Caching and Handling Key Rotation

JWKS is commonly cached to reduce load and improve availability. However, overly long caching keeps revoked keys trusted; overly aggressive refreshing increases load or causes outages during brief OP unavailability.

Cache design should:

- Respect JWKS endpoint HTTP cache headers within reasonable policy bounds.
- Scope caches to trusted issuer and JWKS URI.
- Enforce bounded cache lifetimes; never cache keys indefinitely.
- Upon seeing an unknown `kid`, perform a rate-limited JWKS refresh and retry verification; throttle refresh frequency so attackers cannot cause load floods via bogus `kid` values.
- If no matching key exists after refreshing, reject the token.
- When JWKS refresh fails, never pull keys from untrusted fallbacks and never skip signature verification.
- Provide an emergency invalidation mechanism when an issuer reports key compromise.

Normal rotation typically publishes the new public key before signing with the corresponding private key, giving verifiers time to pick up the key. During the transition window, JWKS may hold both old and new keys. Once tokens signed with the old key expire and no longer need verification, the OP can retire the old key per policy.

When a private key is compromised, do not treat it like routine rotation. Revoke the affected key, issue a new key, remove the old key from JWKS under emergency procedures, purge verifier caches, and assess tokens signed by the leaked key.

## Distinguishing Routine Rotation from Key Compromise

| Aspect | Routine Rotation | Key Compromise |
|---|---|---|
| Cause | Scheduled key rollover or routine operations. | Private key stolen, accessed without authorization, or lost control over. |
| Publishing new key | Usually published before being used for signing. | Requires emergency replacement and verifier coordination. |
| Old key | May remain temporarily to verify unexpired older tokens. | Must stop trusting per risk assessment; keeping it allows forged tokens to remain valid. |
| Tokens signed with old key | May remain valid until expiration per policy. | Must assess forged tokens issued and potentially require reauthentication/revocation. |
| Cache | Follows normal cache policy. | Requires emergency invalidation/refresh across all verifiers. |
| Communications | Operational change notice. | Incident response, security advisories, and coordination with relying parties. |

Do not remove old keys too early during normal rotation while valid tokens still need verification; conversely, do not keep a compromised key trusted merely because old tokens have not expired. Base decisions on key exposure scope, token type, TTL, revocation capability, and relying-party blast radius.

## Controlling SSRF and Egress

If a system accepts issuer/metadata URLs from tenants or dynamic configurations, prevent backends from fetching dangerous URLs:

- Permit only issuers from an approved registry.
- Block loopback, link-local, private IPs, cloud metadata addresses, and internal ranges unless explicitly approved by exception.
- Validate DNS resolution and destination IP addresses on every resolve; guard against DNS rebinding.
- Do not follow redirects outside the allowlist.
- Permit only HTTPS schemes in production environments.
- Limit ports, timeouts, response sizes, and redirect hops.
- Use egress proxies/firewalls to restrict which hosts services can reach.
- Never allow `jwks_uri` to be controlled by token headers or user requests.

Simple regex checks on URL strings are insufficient. Canonicalize URIs, validate host/port/scheme, and inspect resolved destination IPs at the network layer. If dynamic multi-issuer support is required, adding an issuer must pass verification and approval workflows, not merely accept a raw URL input.

## Separating ID Tokens and Access Tokens

A single issuer may sign both ID tokens and JWT access tokens, yet the two token types serve different purposes and profiles. Verifiers must know which token type is being processed and apply the exact rules:

- OIDC clients verify ID tokens per OIDC Core, including issuer, audience, expiration, `nonce` when present, and other conditions.
- Resource servers verify access tokens per the agreed access-token profile, including audience/resource and scopes/permissions.
- Never use ID tokens to call APIs in place of access tokens.
- Never accept a token merely because its signature passes; enforce token type, `typ`/profile, and required claims to prevent token substitution.
- Use separate configurations/validators where needed so one JWT type cannot mistakenly pass at an endpoint meant for another.

If Discovery/JWKS is compromised, both ID tokens and access tokens trusting that key can be affected. Still, enforcing audience and token profiles reduces the chance of a token issued for one purpose being abused for another.

## Detecting Anomalous Signals

Signals to monitor:

- `issuer` or `jwks_uri` changes outside deployment schedules.
- Unusual changes to DNS records, TLS certificates, CDN origins, or object storage policies.
- New `kid` values appearing in JWKS without change records, or unexpected key types/algorithms.
- Sudden surge of tokens using a new key ID or signatures succeeding only after a JWKS update.
- Spikes in `invalid_signature`, unknown `kid`, or issuer/audience mismatch errors.
- Verifiers fetching JWKS from hosts/IPs outside the allowlist.
- Unexpected accounts modifying issuer or key sources in pipelines/config stores.
- A client/tenant receiving tokens bearing an unexpected issuer.

Logs should capture issuer reference, `kid`, endpoint identity, verification outcome, and correlation ID. Never log raw access tokens, ID tokens, private keys, or DPoP proofs. Restrict log read permissions and audit configuration changes per policy.

## Responding When Issuer, Discovery, or JWKS Compromise Is Suspected

When trust-source compromise is detected or suspected, prioritize stopping verifiers from accepting forged tokens:

1. Activate incident response and identify affected issuers, tenants, clients, JWKS URIs, and verifiers.
2. Freeze non-essential configuration changes; lock down associated DNS, cloud, CDN, CI/CD, and config store accounts.
3. Verify the origin, start time, and affected key IDs of metadata/JWKS changes.
4. Coordinate with the OP/provider to revoke compromised private keys and issue new keys.
5. Restore JWKS/metadata from verified clean sources; flush or refresh verifier caches under emergency procedures.
6. Reject tokens signed by compromised keys per policy, even if mathematically valid.
7. Assess potentially accepted forged tokens; revoke related grants/sessions and require user reauthentication where needed.
8. Inspect API, OP, DNS, cloud, and pipeline audit logs for unauthorized actions.
9. Rotate other potentially exposed credentials; audit secret managers, backups, container images, and key management access.
10. Notify teams depending on the issuer and monitor until all verifiers run on restored configs/key sets.

If the issuer domain or OP control plane was fully compromised, rotating public keys alone may not suffice. Attackers can continue altering metadata/JWKS or issuing new keys. Re-establish control over the issuer and infrastructure before trusting metadata sources again.

## Example: JWKS Replaced via CDN

An organization serves Discovery metadata and JWKS through a CDN. An attacker compromises CDN admin credentials and modifies JWKS content, injecting an attacker-controlled public key under a new `kid`. They sign forged ID tokens with the matching private key, setting `iss` and `aud` to match the application's config.

Verifiers fetch the updated JWKS, find the `kid`, and validate the signature successfully. If verifiers check issuer/audience without detecting unexpected key-source changes, forged tokens can be accepted and fake user sessions created.

Defenses and response:

- Restrict CDN privileges and require approval for origin/cache policy changes.
- Monitor JWKS hashes/versions and audit key-set modifications.
- Enforce pinned issuers, HTTPS, endpoint allowlists, and reject key URLs supplied inside JWTs.
- Upon detection, revoke compromised CDN access, restore JWKS from authoritative sources, rotate signing keys, purge caches, and audit sessions/tokens verified during the incident window.
- Never treat forged tokens as safe merely because signatures passed before detection.

## Common Design Mistakes

| Mistake | Risk | Remedy |
|---|---|---|
| Letting users submit arbitrary issuer URLs | SSRF and trusting malicious OPs. | Use an approved issuer registry. |
| Trusting unverified `iss` inside JWTs to auto-discover | Tokens can dictate the trust anchor. | Select the issuer from trusted config before validating the token. |
| Fetching arbitrary `jwks_uri` from JWT headers | SSRF or trusting attacker-controlled keys. | Obtain JWKS URI from trusted metadata/config. |
| Checking signatures while skipping `iss`/`aud` | Tokens from other issuers/resources can be accepted. | Enforce exact issuer, audience, and profile checks. |
| Using `kid` as a global cache key | Colliding `kid` values across issuers cause wrong key selection. | Namespace cache entries by issuer and `kid`. |
| Permitting any `alg` in tokens | Algorithm confusion or weak algorithms. | Configure an algorithm allowlist bound to key type. |
| Caching JWKS indefinitely | Revoked keys remain trusted. | Enforce cache TTLs, throttled refreshes, and emergency invalidation. |
| Refreshing JWKS infinitely on unknown `kid` | DoS via unknown-`kid` floods. | Rate-limit refreshes and cap retries. |
| Assuming HTTPS suffices even if domain/config is hijacked | Valid TLS does not prove an issuer is approved. | Combine HTTPS with issuer trust config and infrastructure controls. |
| Treating key compromise like routine rotation | Forged tokens keep getting accepted. | Trigger incident response, revoke keys, and emergency-purge caches. |
| Sharing one validator for ID tokens and access tokens without profile separation | Token substitution across endpoints. | Separate validation policies by token type and purpose. |

## Checklist for Protecting Issuer, Discovery, and JWKS

- Are issuers configured from administrator-controlled trusted sources?
- Are requests/token claims prohibited from dictating issuers or metadata URLs?
- Is Discovery metadata fetched over HTTPS with exact `issuer` field matching?
- Is `jwks_uri` validated against endpoint/host policies?
- Are redirects, DNS resolution, private IPs, and egress restricted to mitigate SSRF?
- Do verifiers avoid loading `jku`/`x5u` from tokens?
- Is `kid` used strictly to pick keys inside an already-trusted JWKS?
- Are algorithms, key types, `use`, and `key_ops` validated against allowlists?
- Are `iss`, `aud`, expiration, and token profile checked after signature verification?
- Does the JWKS cache enforce TTLs, unknown-`kid` refresh throttling, and invalidation?
- Does routine rotation provide reasonable overlap while key compromise has a dedicated emergency playbook?
- Are DNS, TLS, CDN, cloud storage, CI/CD, and config stores audited under least privilege?
- Are anomalous changes to issuer, `jwks_uri`, `kid`, and validation errors monitored?
- Does a plan exist to revoke tokens/sessions and coordinate all verifiers if an issuer/key is compromised?

## Self-Check

1. How does the chain of trust flow across issuer, Discovery metadata, `jwks_uri`, and JWKS?
2. Why is a public JWKS not a secret, yet tampering with JWKS constitutes a severe incident?
3. How can an attacker exploit user-controlled issuer URLs or `jwks_uri` to trigger SSRF?
4. Why must unverified `iss` or `jku` values in a JWT never decide where to fetch keys?
5. Within what scope is `kid` meaningful, and why must cache keys include the issuer?
6. Which checks should apply when selecting a public key from JWKS?
7. What risks arise from caching JWKS too long versus refreshing too frequently?
8. How does routine key rotation differ from handling a compromised private signing key?
9. Why is HTTPS verification insufficient if DNS/CDN accounts or issuer configs are compromised?
10. When JWKS tampering is suspected, which actions must be coordinated between the OP and verifiers?

Issuer, Discovery metadata, and JWKS form the chain of trust for token verification. Start from approved issuers, validate metadata and key sources, select keys under strict policies, verify all required claims/token profiles, and manage caches under tight bounds. If any link is compromised, treat it as an incident affecting every dependent verifier, revoke exposed trust anchors, and coordinate recovery before resuming token acceptance.

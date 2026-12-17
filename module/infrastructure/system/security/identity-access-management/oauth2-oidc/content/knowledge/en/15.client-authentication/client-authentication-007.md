# Key management, JWKS, and credential rotation

Confidential clients in OAuth 2.0 need to prove their identity when calling endpoints such as the token endpoint. Depending on the registered method, a client may use a client secret, asymmetric keys, or a TLS certificate. These credentials have their own lifecycle: they must be created, stored, distributed, rotated, and revoked in a controlled manner. If a private key or secret is exposed, an attacker can impersonate the client to obtain tokens or perform actions granted to that client.

In OpenID Connect (OIDC) and OAuth 2.0, JWKS (JSON Web Key Set) is the format for publishing public keys. JWKS helps the verifying party locate the key matching a signature, while containing no private keys that need protection. You must distinguish the JWKS published by a client for the authorization server to verify the client from the JWKS published by an OpenID Provider (OP) for clients to verify the OP's tokens. Managing both sides properly enables web, mobile, and service applications to operate securely, independent of Java, Spring, or any specific framework.

## 1. What are client credentials used for?

Credentials prove that the client calling an OAuth/OIDC endpoint is the registered client. Credentials may be used when exchanging authorization codes, refreshing tokens, performing introspection, or performing revocation, depending on the endpoint and authentication methods supported by the authorization server (AS).

Common credential types:

| Type | Mechanism | Suitable for | Primary risk |
| --- | --- | --- | --- |
| Client secret | Shared secret value between the client and AS. | Confidential clients with a server environment capable of protecting secrets. | Can be copied from configs, logs, container images, or source repositories. |
| Asymmetric key | Client signs assertions with a private key; AS verifies with a public key. | Confidential clients requiring strong authentication and capable of key management. | Private key exposure allows forging client signatures until the key is disabled. |
| TLS / mTLS certificate | Client proves possession of the private key matching a certificate during the TLS handshake. | Services and environments with suitable certificate infrastructure. | Private key exposure or misissued certificates can enable client impersonation. |

Public clients such as native apps or SPAs cannot keep a static secret inside their distribution package. Never treat a `client_secret` embedded in a mobile app, desktop app, or JavaScript as a trustworthy credential. Public clients are typically identified by `client_id` and protect authorization codes with PKCE; PKCE does not turn a public client into a confidential client.

## 2. Distinguishing client JWKS from OP JWKS

Both key sets can use the JWK/JWKS format, yet they serve two opposite verification directions:

| Key set | Who publishes it? | Who consumes it? | What is it used to verify? |
| --- | --- | --- | --- |
| Client JWKS | Client or organization managing the client | AS fetches from a registered JWKS URL or trusted configuration | Client assertion signatures, such as `private_key_jwt`. |
| OP/AS JWKS | OpenID Provider or authorization server | OIDC clients/resource servers fetch from trusted issuer metadata | Signatures of ID Tokens or JWTs issued by the OP per the corresponding contract. |

Examples:

- Client `billing-service` signs a client assertion with its own private key. The AS uses the public key in the registered **client JWKS** to verify the assertion.
- The OP signs an ID Token with the OP's private key. The client uses the public key in the **OP JWKS** published via OIDC Discovery to verify the ID Token.

Never confuse OP JWKS for verifying client assertions or client JWKS for verifying ID Tokens. The two key sets have different owners, purposes, rotation workflows, and trust boundaries.

## 3. Structure of JWK and JWKS

A JWK describes a single key; a JWKS is a JSON object containing a `keys` array. Example of a client's RSA public key:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "kid": "billing-client-2026-02",
      "n": "<public-modulus>",
      "e": "AQAB"
    }
  ]
}
```

Common fields:

| Field | Meaning |
| --- | --- |
| `kty` | Key type, such as `RSA` or `EC`. |
| `use` | Intended usage, usually `sig` for signatures. |
| `key_ops` | Permitted operations for the key, if published. |
| `alg` | Intended algorithm to use with the key, if declared. |
| `kid` | Key ID allowing the verifier to select the appropriate key. |
| `n`, `e` | Public modulus and exponent components of an RSA key. |
| `crv`, `x`, `y` | Curve and public coordinates of certain EC keys. |

A public JWKS must contain only public components. Never include `d`, `p`, `q`, `dp`, `dq`, `qi`, `k`, or equivalent secret parameters on a public endpoint. For RSA private keys, `d` and CRT parameters are secret data; for EC keys, `d` is the private scalar; for symmetric keys, `k` is the secret itself.

`kid` is a key-selection label, not proof that the key is trustworthy. The verifier only selects keys from a JWKS bound to a trusted issuer/client, and then validates the algorithm, key type, and key usage.

## 4. Publishing a client's JWKS securely

When using `private_key_jwt`, the client needs to register a public key or a `jwks_uri` with the AS through an onboarding workflow. The AS should not fetch arbitrary key URLs from an unverified client assertion. Key sources must come from client registration metadata or administered configuration.

If a client publishes a JWKS over HTTPS, ensure:

- The URL is stable, belongs to an organization-controlled domain, and is registered with the AS.
- The endpoint returns only the necessary public keys, never private keys or internal metadata.
- TLS is configured properly and certificates are renewed before expiration.
- The JWKS can be fetched during rotation, containing both old and new keys simultaneously when needed.
- Cache headers or update procedures are designed so the AS receives the new key before the client begins signing with it.
- The endpoint has adequate availability and request rate limiting to prevent abuse.

Never allow a token or assertion to dictate `jku`, `x5u`, or a new JWKS URL for the AS to fetch uncontrolled. Doing so can cause the AS to verify using an attacker's key or access unintended internal addresses.

## 5. Using `private_key_jwt` for client authentication

With `private_key_jwt`, the client builds a JWT assertion and signs it using a registered private key. The client sends this assertion to the token endpoint or another endpoint supporting client authentication. The AS retrieves the corresponding public key from the client JWKS or registered configuration to verify the signature.

A client assertion typically includes claims such as:

| Claim | Role |
| --- | --- |
| `iss` | Identifier of the assertion issuer; in common configurations, `client_id`. |
| `sub` | Subject being authenticated; typically `client_id`. |
| `aud` | Intended recipient of the assertion; must match the audience required by the AS for that endpoint/profile. |
| `exp` | Expiration timestamp of the assertion; should be very short. |
| `iat` | Timestamp when the assertion was issued. |
| `jti` | Unique ID helping detect replayed assertions if the AS stores and checks for replay. |

Illustrative payload example:

```json
{
  "iss": "billing-service",
  "sub": "billing-service",
  "aud": "https://identity.example.com/token",
  "iat": 1796382000,
  "exp": 1796382060,
  "jti": "assertion-unique-random-id"
}
```

The actual `aud` value must follow the AS's requirements and integration config; never assume every provider uses the exact same audience format. Assertions need a short lifetime, an unpredictable/unique `jti`, and a signature using an algorithm allowed by both parties. The AS must reject assertions that are expired, have mismatched issuer/subject/audience, fail signature verification, or are replayed.

General workflow:

```mermaid
sequenceDiagram
    participant C as Confidential client
    participant K as KMS/HSM
    participant AS as Authorization server
    C->>K: Request signing of client assertion
    K-->>C: Signed JWT assertion
    C->>AS: Token request + client_assertion
    AS->>AS: Look up client registration and trusted JWKS
    AS->>AS: Verify signature, iss/sub, aud, exp, jti
    AS-->>C: Client authentication succeeds or fails
```

Private keys should be kept in a KMS, HSM, or access-controlled secret vault. Applications should request signing operations only when needed, rather than exporting private keys into config files or broadly accessible memory.

## 6. Storing and controlling credentials

Credentials need an owner, purpose, usage scope, creation date, expiration date, and status. Never share a single secret or private key across multiple clients, environments, or organizations when separation is possible.

Practical principles:

- **Dedicated storage:** use a secret manager, KMS, or HSM; restrict read/sign permissions by workload identity and least privilege.
- **Keep out of source code:** never commit secrets, private keys, certificate private material, or config files containing secrets into Git.
- **Separate environments:** development, staging, and production use separate credentials; test credentials must never be accepted in production.
- **Separation of duties:** deployers should not by default have permission to export private keys; permissions to create, sign, rotate, and revoke should be controlled.
- **Monitoring:** record who creates, modifies, or uses credentials; logs must not contain secrets, private keys, or full assertions.
- **Controlled backups:** ensure necessary key recovery capability without creating unprotected copies.
- **Inventory:** know which credential is used by which client and which endpoints accept it.

A client secret is also a secret. If used, store it in a secret manager, restrict access, never pass it in URLs, and keep it out of logs. Prefer authentication methods with clean rotation and lifecycle management capabilities.

## 7. Private key and JWKS rotation workflow

Key rotation replaces the currently active key with a new key to reduce exposure time and meet operational requirements. With asymmetric keys, a safe workflow normally includes an overlap period: the new public key is published before the client begins signing with the new private key; the old public key is retained long enough to verify assertions still valid or cached.

### Planned rotation steps

1. **Inventory current keys:** identify client, `kid`, algorithm, private key storage location, JWKS URL, cache TTL, and endpoints using the credential.
2. **Generate a new key:** generate the key via KMS/HSM or trusted cryptographic tooling; assign a new `kid` unique within the client's JWKS.
3. **Publish the new public key:** update the client JWKS or registration to include the new key while retaining the old key.
4. **Wait for propagation:** ensure the AS has time to fetch the new JWKS or complete registration updates. If the AS caches JWKS, account for TTL and refresh mechanisms.
5. **Switch to signing with the new key:** the client uses the new private key and matching `kid` in the JOSE header.
6. **Monitor:** track authentication success rates, `invalid_client` errors, signature errors, and signs that the AS has not yet picked up the new key.
7. **Remove the old key:** remove the old public key only after assertions signed with the old key have expired and cache/propagation windows have elapsed per policy.
8. **Audit trail:** record the switchover timestamp, approver, old/new `kid`, and outcome.

### Key sequence before and after rotation

```mermaid
flowchart TD
    A[Only public key K1 in JWKS] --> B[Generate key pair K2]
    B --> C[Publish K1 and K2]
    C --> D[AS fetches updated JWKS]
    D --> E[Client begins signing with K2]
    E --> F[Monitor auth and wait for old assertions/caches to expire]
    F --> G[Remove K1 from JWKS]
    G --> H[Only K2 remains]
```

Do not remove the old public key immediately when the client switches to signing with the new key. The AS may still cache the old JWKS, or assertions signed with the old key may still be within their validity window. Coordinate the overlap window with assertion lifetimes, cache TTLs, and the AS update process.

## 8. Rotating client secrets and mTLS certificates

### Client secrets

Client secrets typically do not have a corresponding public JWKS. Rotation depends on whether the AS supports multiple simultaneous secrets or old/new secrets during a transition window.

Suggested workflow:

1. Generate a new secret via a trusted administrative channel.
2. Save the new secret into the client's secret vault.
3. If the AS supports two active secrets, configure the new secret first and verify the client can authenticate with it.
4. Transition all instances/jobs to the new secret and monitor authentication errors.
5. Revoke the old secret after confirming no workloads still use it.
6. If the AS supports only one secret, coordinate the cutover timing to avoid downtime and prepare a secure rollback plan.

Never send new secrets via tickets, chat, unprotected email, or logs. Never leave old secrets accepted indefinitely merely to avoid fixing un-updated instances.

### mTLS certificates

With mutual TLS, the client proves possession of the private key during the TLS handshake using a registered or AS-trusted certificate. Rotation requires issuing a new certificate, installing the corresponding private key in a protected store, registering or trusting the new certificate, shifting traffic, and revoking the old certificate after the transition window.

Track `notBefore`, `notAfter`, CA chain, key usage, and revocation status. Renew certificates early enough before expiration to test across all instances. If access tokens are bound to certificates (certificate-bound tokens), changing certificates can affect how resource servers verify tokens; inspect the binding contract and roll out the transition synchronously.

## 9. Handling exposed or suspected compromised credentials

If a private key, secret, or certificate private key is exposed, scheduled rotation is not enough. Treat it as a security incident:

1. Identify the affected client, credential, `kid`, and endpoints.
2. Block or revoke the compromised credential at the AS, KMS/HSM, secret manager, or CA system according to the method.
3. Generate a new credential in a trusted environment and update registration/JWKS.
4. Inspect client authentication, token issuance, introspection, and anomalous behavior logs over the potential exposure window.
5. Evaluate tokens issued with the compromised credential. Rotating a client key/secret **does not automatically guarantee** that previously issued access tokens or refresh tokens are revoked; apply separate revocation, session invalidation, or token policies where appropriate.
6. Revoke affected tokens or grants according to policy and AS/resource server capabilities.
7. Notify relevant operations teams, preserve evidence, and record the root cause.

Merely removing a public key from the JWKS while the AS still caches the old key can allow assertions signed by the leaked private key to remain accepted for some time. In emergencies, use the AS's credential revocation/disable mechanism and flush caches per provider procedure rather than waiting for the JWKS TTL to expire.

## 10. JWKS caching, `kid`, and resilience

The AS may cache client JWKS to reduce fetch overhead. Caching improves performance but introduces lag when publishing or revoking keys.

Client and AS must agree on:

- Cache TTL and how refreshes work when encountering a new `kid`.
- Behavior when the JWKS endpoint is temporarily unreachable.
- Rate-limiting refreshes so multiple concurrent requests do not overload the endpoint.
- The overlap window between old and new keys.
- How to handle a `kid` disappearing or being marked compromised.

`kid` should be unique within a client's JWKS and never immediately reused for a different key. If a client signs assertions with a new `kid` before the AS fetches the new JWKS, the AS may fail to find the key and reject the client. Conversely, keeping an old key too long after an incident can prolong the window of credential abuse.

When a JWKS cannot be fetched, the AS should follow its cache policy and fail closed for unknown keys. Never fall back to trusting an unverified key or skipping signature verification to preserve availability.

## 11. Example: backend service rotating client authentication keys

A payment service `billing-service` uses `private_key_jwt` to authenticate with the OP's token endpoint.

1. Key `K1` resides in an HSM; public key `billing-2026-01` is published in the registered client JWKS.
2. Operations generates `K2` in the HSM with `kid=billing-2026-02`.
3. The client JWKS is updated to publish public keys K1 and K2 simultaneously.
4. Once the AS has ingested the updated JWKS, the service switches assertion signing to K2 and sets the matching `kid` in the JOSE header.
5. Monitoring tracks client authentications across instances. If an instance still uses K1, it is updated before the overlap window closes.
6. Once old assertions expire and AS caches have refreshed, public key K1 is removed from the JWKS; private key K1 is destroyed or archived under cryptographic retention policy.
7. The rotation log records the approver, timestamp, and outcome without recording private keys or secret assertions.

If K1 is compromised before rotation finishes, operations must disable credential K1 at the AS and evaluate issued tokens. Never wait out a normal rotation cycle when signs of compromise exist.

## 12. Key and credential management checklist

- [ ] Clearly identify which credentials authenticate the client and which verify the OP's tokens.
- [ ] Never confuse client JWKS with OP/AS JWKS.
- [ ] Public JWKS contains only public keys; no private parameters or secrets.
- [ ] The client's `jwks_uri` is registered and controlled; never fetch URLs from unverified assertions.
- [ ] Private keys reside in KMS/HSM or an equivalent protected vault; secrets are stored in a secret manager.
- [ ] Each client and environment has dedicated credentials, with an owner and expiration date.
- [ ] Client assertions include contract-compliant `iss`, `sub`, `aud`, `exp`, `iat`, `jti` and undergo signature verification.
- [ ] Signing algorithms are allowlisted; `kid` is unique and bound to the right key.
- [ ] Rotation publishes the new public key before signing with the new private key and retains sufficient overlap.
- [ ] JWKS caching, TTL, refresh on unknown `kid`, and overlap windows are accounted for.
- [ ] Client secrets and mTLS certificates have dedicated renewal/rotation workflows.
- [ ] Emergency procedures exist to disable compromised credentials, evaluate issued tokens, and maintain an audit trail.
- [ ] Secrets, private keys, client assertions, and tokens are never logged or placed in tickets.

Key management, JWKS, and credential rotation form a continuous lifecycle rather than an emergency-only task. When the client and OP cleanly separate key sets, protect private material, publish public keys before use, and execute rotations with controlled overlap windows, client authentication maintains reliability without unnecessary outages.

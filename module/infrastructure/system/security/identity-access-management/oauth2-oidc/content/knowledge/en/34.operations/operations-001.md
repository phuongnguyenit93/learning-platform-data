# Managing Clients, Secrets, and Signing Keys

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, we distinguish OAuth 2.0 used for authorization from OpenID Connect (OIDC) used for authentication, and then examine authorization codes, PKCE, scopes, access tokens, ID tokens, token verification, session management, consent, refresh, and revocation across web, mobile, and service applications. This lesson focuses on operating the long-lived trust components of the system: client registrations, credentials used to authenticate clients, and the authorization server's token signing keys.

These principles apply across all languages, frameworks, and providers. Both client secrets and private signing keys are secrets, but they have different purposes, blast radii, and rotation procedures. They must be managed as two separate asset classes.

## Distinguishing Client Registrations, Client Credentials, and Signing Keys

OAuth/OIDC involves multiple types of identifiers and keys. Confusing them easily leads to misconfigurations or widespread outages.

| Component | Role | Is it a secret? |
|---|---|---|
| `client_id` | Identifier for a client registration at the authorization server. | Typically no; it may appear in requests and controlled logs. |
| Redirect URI | Registered callback to receive the authorization response. | No, but it must be managed as a security configuration. |
| Client secret | Credential for a confidential client to authenticate at the token endpoint. | Yes. Must be protected like a service password. |
| Client private key | Used to sign assertions such as `private_key_jwt` or participate in mTLS authentication depending on the design. | Yes. Do not distribute to unauthorized parties. |
| Client public key/certificate | Helps the authorization server verify the client or establish mTLS. | Usually no, but its integrity and binding to the correct client must be ensured. |
| Issuer private signing key | Signs JWTs issued by the authorization server. | Yes. If exposed, an attacker can forge tokens accepted by parties trusting that key. |
| Public signing key in JWKS | Allows resource servers and OIDC clients to verify signatures. | No; published via JWKS according to the issuer's policy. |

A client credential proves which client is calling the token endpoint or management endpoint. An issuer signing key proves a token was issued by the issuer. A compromised client secret does not automatically allow forging signed tokens; a compromised signing key can affect every resource server trusting that key.

## Determining the Client Type Before Issuing Credentials

Clients are classified by their ability to keep credentials confidential:

- **Public client:** runs in an environment where users can inspect or extract code, such as SPAs and native apps. Do not embed a client secret in a JavaScript bundle, mobile package, or configuration file distributed to devices. For interactive flows, use Authorization Code with PKCE `S256`.
- **Confidential client:** runs in a backend or workload that can protect credentials. It can authenticate using a client secret, private key, or certificate depending on the authorization server's capabilities.

Do not call an application confidential simply because it holds a string named `client_secret`. If a user can extract that string from the application, it is no longer a secret. For SPAs that need to keep tokens out of the browser, consider a Backend for Frontend (BFF), where the backend performs the OAuth flow and holds the tokens.

## Managing Client Registrations

A client registration is a policy record at the authorization server. It typically defines the client ID, client type, redirect URIs, grant types, response types, token endpoint authentication method, allowed scopes or resources, and administrative metadata.

### Maintaining a Client Inventory

Every registration needs a technical owner and a business purpose. An operational inventory should record at minimum:

| Attribute | Information to Manage |
|---|---|
| Client ID and display name | Exact identifier and description of the application using the client. |
| Owner | Responsible team, contact channel, and change approver. |
| Environment | Development, staging, or production; do not mix credentials across environments. |
| Client type | Public or confidential, along with the rationale for the classification. |
| Grant/response type | Only the flows actually required, such as authorization code or client credentials. |
| Redirect URI | Specific list of verified callbacks with no open redirects. |
| Client authentication method | `none`, client secret, `private_key_jwt`, mTLS, or another supported method. |
| Scope/resource | Minimum permissions and target APIs the client needs. |
| Credential reference/version | Reference to the secret manager or key store; do not record raw secrets. |
| Status and review date | Active, suspended, disabled; expiration date or last review date. |

Do not reuse a single production registration across multiple unrelated applications just to reduce the number of clients. When one application is compromised or decommissioned, you must be able to revoke it independently without disrupting other components.

### Controlled Registration and Change Management

The process for creating or modifying a client should include:

1. Identify the owner, purpose, client type, and resources that need access.
2. Select the minimal grant types, scopes, audiences/resources, and authentication method.
3. Register exact redirect URIs; do not use broad wildcards or allow open redirects.
4. Configure PKCE for public clients and appropriate client authentication mechanisms for confidential clients.
5. Generate credentials through a secure workflow if the client requires credentials.
6. Test authorization, token exchange, audience, scope, and logout in a non-production environment.
7. Audit-log the requester, approver, timestamp, and metadata changes.
8. Activate only after the owner confirms the integration works and has a rotation/offboarding plan.

Sensitive changes such as redirect URIs, issuer, grant types, scopes, token endpoint authentication method, and client public keys must require approval. Do not allow an application to escalate its own permissions by sending additional scopes or unregistered redirect URIs.

## Generating and Protecting Client Credentials

### Choosing a Client Authentication Method

The appropriate method depends on the client type, authorization server, and operational capability:

| Method | How It Works | Operational Notes |
|---|---|---|
| `none` | Public client uses no client secret at the token endpoint. | Combine with PKCE for Authorization Code; do not embed dummy secrets. |
| `client_secret_basic` | Client sends the secret via HTTP Basic over a TLS request. | Do not log the header; secrets must have strong entropy and rotation. |
| `client_secret_post` | Client sends the secret in the token request body. | Use only when supported and necessary; avoid logging the request body. |
| `private_key_jwt` | Client signs a client assertion with a private key; server verifies using the registered public key. | Protect the private key; validate assertion lifetime, audience, `jti`, and replay protection per configuration. |
| Mutual TLS | Client proves possession of a private key via a TLS certificate. | Track certificate chain, expiry, revocation, and certificate-to-client binding. |

For confidential clients, prefer a method with strong key management capabilities that the authorization server supports. Do not switch to a method merely because it is newer if the system cannot yet operate keys, certificates, and revocation properly.

### Generating and Storing Secrets

Client secrets must be generated using a cryptographically secure random number generator with sufficient entropy for the authentication algorithm and provider policy. Do not construct secrets from application names, tenant IDs, timestamps, or predictable strings.

Store secrets in a secret manager or equivalent secret store. Store only references and metadata in application configuration. Restrict read access by workload identity, client registration, and environment. Administrators do not need to view the raw secret after issuance; the management interface may allow one-time viewing only during creation or rotation.

Do not place credentials in:

- Source code, repositories, frontend bundles, mobile packages, or container images.
- Committed configuration files, build artifacts, or environment variables printed to logs.
- URLs, query strings, redirect URIs, analytics, crash reports, or support tickets.
- Plaintext tenant configuration records.

If a credential is accidentally committed to a repository or written to logs, treat it as compromised. Deleting it from that location does not erase historical copies; you must revoke/rotate it and review access scope.

### Credential Access and Usage

Applications should retrieve credentials only when needed to call the authorization server. Grant read permissions according to least privilege; separate secret read permissions from registration management permissions when possible. In multi-tenant setups, namespace secrets by tenant and client, and verify the tenant context server-side before fetching the secret.

Do not cache secrets indefinitely in process memory. If caching is needed to reduce latency, set an expiration, handle invalidation after rotation, and avoid sharing mutable variables across requests or tenants. Do not log secret values during debugging; logs should record only the client ID, version reference, authentication outcome, and correlation ID.

## Rotating Client Secrets and Client Keys

Rotation must be scheduled before credential expiration and backed by an emergency procedure for compromise. The standard procedure is:

1. Owner confirms the client is still active and identifies workloads using the credential.
2. Generate a new secret/key and store it in the secret manager under a separate version.
3. Update the authorization server to accept the new credential; if overlap is supported, set a short window and document the exact end time.
4. Roll workloads over to the new version in batches and verify the token endpoint returns expected responses.
5. Monitor client authentication failures and confirm no requests are still using the old credential.
6. Revoke the old credential, remove access permissions, and update the inventory/audit records.

Not every authorization server supports two active client secrets simultaneously. If overlap is unavailable, plan the cutover according to the system's capabilities rather than assuming both credentials are valid.

With `private_key_jwt`, you can register the new public key first, switch the client to sign with the new private key, and then remove the old public key once you confirm no assertions are still signed with the old key. With mTLS, update trust/certificates following the server's rollover mechanism and monitor certificate expiration.

Rotating client credentials only changes how the client authenticates on future requests. It does not automatically invalidate already issued access tokens, refresh tokens, grants, or user sessions. If a credential was compromised, separately assess tokens and activities created during the exposure window.

## Managing Issuer Token Signing Keys

An authorization server can sign JWT access tokens and ID tokens using asymmetric keys. The private signing key is kept at the issuer; the corresponding public key is published via JWKS so clients and resource servers can verify signatures.

### Protecting Private Signing Keys

- Keep private keys in a KMS, HSM, or key management system with access control and auditing.
- Restrict which workloads are permitted to request signing operations; normal business applications do not need to read the private key.
- Prefer signing via KMS/HSM APIs so the private key never leaves the protected boundary into process memory if the platform supports it.
- Separate keys by issuer, environment, and usage purpose; do not reuse a production key for staging or across unrelated issuers.
- Back up or recover keys according to security policy and KMS/HSM capabilities; strictly control export/restore operations.
- Monitor unusual signing activity, permission changes, and key administration access.

With symmetric algorithms like HMAC, every party holding the secret can generate valid signatures. That model increases the trust boundary when multiple resource servers share the secret. With asymmetric signatures, resource servers need only the public key to verify, while signing capability remains confined to the issuer. Algorithm selection must follow standards, libraries, and system policy; do not invent custom algorithms or signature formats.

### Managing JWK/JWKS Metadata

A JWKS is a set of public JWKs that an issuer provides to verifiers. A JWK may contain fields such as:

| Field | Operational Meaning |
|---|---|
| `kid` | Key identifier used to select the key matching the token header. Should be unique within the JWKS/issuer scope per policy. |
| `kty` | Key type, such as RSA or EC. |
| `use` | Intended use, typically `sig` for signature verification keys. |
| `alg` | Associated algorithm if published; verifiers must still enforce their own allowlist. |
| `key_ops` | Allowed operations for the key if the metadata uses this field. |
| `n`, `e` or `crv`, `x`, `y` | Public key components depending on the key type. |

A public JWKS must never contain private keys or HMAC secrets. `kid` is a key selection hint, not proof of trust, and must never be used as a file path or URL. Resource servers must fetch JWKS from a trusted configured issuer/metadata endpoint; never load keys from arbitrary URLs in token headers such as `jku` or `x5u`.

## Planned Signing Key Rotation

Periodic rotation reduces the lifetime of a single key and exercises the operational readiness of the process. A typical rotation requires coordination among the issuer, JWKS caches, and all resource servers verifying tokens.

```mermaid
flowchart TD
    A[Old key currently signing tokens] --> B[Generate new key in KMS/HSM]
    B --> C[Publish new public key in JWKS]
    C --> D[Wait for verifiers to fetch updated JWKS]
    D --> E[Issuer switches signing to new key]
    E --> F[Keep old public key in JWKS during transition]
    F --> G[Tokens signed by old key expire and caches update]
    G --> H[Remove old public key from JWKS]
```

The procedure should define:

1. Generate the new key and confirm the public key/JWK matches the private key in the KMS/HSM.
2. Assign a new `kid` and verify `kty`, `use`, `alg`, and key operations metadata.
3. Publish the new public key in JWKS before issuing tokens signed with that key.
4. Wait for or verify that verifiers can fetch the new JWKS, accounting for cache TTLs and propagation time.
5. Switch the issuer to sign with the new key; monitor verification failures and unknown `kid` metrics.
6. Retain the old public key long enough to verify existing valid old tokens, plus clock skew and cache margin per policy.
7. Once no valid tokens require the old key, remove the old public key from JWKS and revoke signing permissions on the old private key.
8. Record rotation metadata, timestamps, approver, and verification results; do not store private keys in reports.

Do not remove the old public key as soon as the issuer starts signing with the new key if valid tokens signed by the old key are still in circulation. Conversely, do not retain the old key indefinitely, as that extends the time a retired key remains trusted.

Verifiers should cache JWKS with bounded TTLs, refresh on encountering an unknown `kid` under abuse-prevention controls, and avoid fetching JWKS on every request. Concurrent requests seeing an unknown `kid` should coalesce into a single refresh; rate-limit refreshes to prevent tokens with random `kid` values from triggering a request storm.

## Handling a Compromised Private Signing Key

A compromised private signing key is far more severe than a compromised client secret. An attacker can forge JWTs with signatures accepted by any verifier trusting the corresponding public key. Treat this as an issuer/resource-server-wide incident:

1. Activate incident response and identify the issuer, `kid`, algorithm, detection time, and all workloads with signing access.
2. Stop using the affected private key and revoke signing permissions in the KMS/HSM; preserve evidence per forensic procedures.
3. Generate a new key in a trusted environment, publish the new public key, and switch the issuer to the new key under the emergency procedure.
4. Remove the compromised public key from verifier trust under the emergency plan; identify JWKS caches, local caches, and pinned configs that may retain the old key.
5. Assess what forged tokens may have been issued; increase monitoring, review API activity, and identify which resource servers accepted which tokens.
6. Invalidate affected tokens/sessions/grants using stateful checks, denylists, introspection, or equivalent controls; do not assume key replacement automatically revokes active tokens.
7. Notify operations teams and API owners per procedure; confirm all verifiers have received the updated key policy.
8. Review the root cause of the compromise, KMS/HSM access permissions, admin logs, and deployment pipeline before closing the incident.

If the old key is removed immediately, legitimate JWTs signed earlier may also be rejected. In a key compromise incident, this may be a necessary trade-off; coordinate with resource servers and prepare for reauthentication or reissuance. Do not keep a compromised key trusted merely to avoid disruption if doing so allows forged tokens to continue being accepted.

## Monitoring and Periodic Reviews

Operations must detect expiring credentials, ownerless registrations, anomalous changes, and spikes in authentication errors.

Signals to monitor:

- Client authentication failures by client ID, issuer, and authentication method.
- Secrets, certificates, or keys approaching expiration or already expired.
- Unusual secret reads or signing requests by workload, tenant, time, and location.
- Changes to client registrations, redirect URIs, grants, scopes, JWKS, and signing keys.
- Rates of unknown `kid`, JWKS fetch errors, signature errors, and audience errors.
- Tokens signed with an old `kid` after the planned cutover time.
- Clients inactive for extended periods or lacking an active owner.

Periodic reviews must confirm each client still has a valid purpose, scopes/resources are still required, redirect URIs are still in use, credentials have an owner, keys have clear lifecycle states, and secret access remains least-privilege. Remove or disable stale registrations through a process with notifications, dependency checks, and appropriate rollback capability.

Operational logs must never contain client secrets, private keys, access tokens, refresh tokens, or raw client assertions. Log client ID, credential version/reference, `kid`, issuer, correlation ID, outcome, and normalized error codes to support investigation.

## Comparing Incident Scenarios

| Incident | Attacker Capability | Response Priority |
|---|---|---|
| Compromised client secret | Can authenticate as that client and request tokens within its allowed grants/permissions. Cannot inherently sign issuer JWTs. | Revoke/rotate the secret, inspect issued tokens/grants, tighten scopes if needed, review requests, and secure the workload. |
| Compromised client private key | Can forge client assertions or authenticate using the corresponding key-based method. | Remove the public key/certificate from the registration, issue a new key, inspect assertions/tokens, and audit. |
| Compromised issuer private signing key | Can forge tokens for the affected issuer/key. | Stop signing with the key, perform emergency rotation, update JWKS/verifiers, and review accepted tokens and activity. |
| Tampered or hijacked public JWKS | Verifiers may trust untrusted keys if issuer/metadata or the distribution channel is compromised. | Secure domain/metadata/TLS, verify the issuer, restore trusted JWKS, and inspect caches. |

When a client secret is compromised, rotating the secret does not automatically revoke already issued access tokens. When a signing key is compromised, publishing a new key does not immediately cause every verifier to drop the old key. In both cases, examine how tokens are verified and how state is propagated to resource servers.

## Sample Periodic Rotation Runbook

Suppose a confidential backend client uses a client secret and the authorization server issues JWT access tokens signed with an asymmetric key. Operations can schedule two separate runbooks:

**Client secret:** owner confirms workloads → create new version in secret manager → update registration → deploy workloads using the new version → test token requests → revoke old version → update inventory and audit records.

**Issuer signing key:** generate new key in KMS/HSM → verify public JWK → publish JWKS containing both new and old keys → wait for verifiers to refresh → switch issuer to the new `kid` → monitor verification errors → wait for old tokens to expire and caches to update → remove old public key → revoke signing permissions on the old key.

The two runbooks may run during the same period, but should not be merged into a single operation. They affect different parties and require different completion criteria.

## Operational Checklist

- [ ] Maintain an inventory of client registrations, owners, environments, grants, redirect URIs, scopes, and resources.
- [ ] Classify public vs. confidential clients based on actual ability to keep secrets confidential.
- [ ] Never embed secrets in SPAs or native apps.
- [ ] Generate client credentials securely and store them in a secret manager/KMS/HSM.
- [ ] Restrict secret read permissions and signing permissions by workload identity.
- [ ] Every credential has a version, owner, review date, rotation plan, and revocation procedure.
- [ ] Client registrations allow only the necessary grants, redirect URIs, and scopes.
- [ ] Private signing keys are isolated by issuer/environment/purpose and protected in a KMS/HSM.
- [ ] JWKS publishes only public keys; `kid` and metadata are managed under change control.
- [ ] Verifiers fetch JWKS from a trusted issuer, cache with bounded TTLs, and handle unknown `kid` with abuse protection.
- [ ] Key rotation includes publish, cutover, overlap, and retirement phases sized to TTLs/token lifetimes.
- [ ] Emergency runbooks exist for compromised client secrets, client private keys, and issuer signing keys.
- [ ] Monitor expirations, client authentication failures, signature errors, registration changes, and KMS/HSM access.
- [ ] Logs never contain secrets, private keys, tokens, or raw assertions.
- [ ] Periodically review ownerless clients and decommission stale registrations through a controlled process.

Managing clients, credentials, and signing keys is an ongoing operational responsibility. Registrations must have clear owners and least-privilege permissions; credentials must be stored, rotated, and revoked securely; and signing keys must be protected and rotated in coordination with JWKS and all verifiers. Keeping these lifecycles separate limits incident blast radius and maintains reliable token verification.

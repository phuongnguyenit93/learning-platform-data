# Choosing a method based on credential protection capability

OAuth 2.0 distinguishes **public clients** from **confidential clients** based on their ability to keep application credentials secret. When choosing a client authentication method at the token endpoint, examine where credentials are stored, who can access them, how rotation and revocation are implemented, and the trustworthiness of the runtime environment. A secret embedded in a browser app or mobile installation package does not become secret merely because it is encrypted, obfuscated, or packaged in hard-to-read form.

For backends or services with a controlled secret store, you can use `client_secret_basic`, `private_key_jwt`, or mutual TLS (mTLS) depending on operational capabilities. For SPAs and native apps, a shared secret cannot be protected from the device owner; they are public clients and must not rely on static client secrets. PKCE protects the authorization code for public clients, yet it does not replace client authentication for confidential clients.

## 1. Determining whether a client is public or confidential

OAuth 2.0 classifies clients according to whether they can keep credentials secret in their actual deployment environment.

- **Confidential client:** has a controlled execution environment and can protect credentials from end users or unauthorized actors. Examples: web app with backend, BFF, backend-to-backend services running in managed infrastructure.
- **Public client:** cannot guarantee secrecy of credentials embedded in the app. Examples: browser-based JavaScript, mobile apps, or desktop apps installed on user devices.

`client_id` is a public identifier of the client, not a password. Knowing `client_id` is not enough to authenticate a confidential client. Conversely, you cannot turn a public client into a confidential client by embedding the same `client_secret` into every installation.

| Application type | Typical classification | Reason |
|---|---|---|
| Website with backend | Confidential | The backend keeps credentials server-side; the browser only uses an application session. |
| Backend for Frontend (BFF) | Confidential | Tokens and credentials stay on the backend, never exposed to JavaScript. |
| Browser-based SPA | Public | Users can inspect code and runtime data, including bundled configuration. |
| Native mobile app | Public | Users installing the app can analyze the package, memory, and traffic on their device. |
| Broadly distributed desktop app | Public | Cannot protect a shared secret from a user who controls the machine. |
| Internal service or workload | Confidential if a credential protection mechanism exists | Can use a secret manager, hardware-backed keys, workload identity, or managed certificates. |

Classification depends on architecture and operating environment, not just platform names. A mobile app with its own backend remains a public client, while the backend can be a confidential client. Never treat controlling the server as proof that every frontend component can also keep secrets.

## 2. Common client authentication methods

The authorization server publishes or configures supported methods at the token endpoint. Common methods include:

| Method | Credential / proof | Key model | Suitable when |
|---|---|---|---|
| `none` | No client authentication at the token endpoint. | No shared secret used. | Public clients, paired with PKCE in the Authorization Code Flow. |
| `client_secret_basic` | Client sends client ID and secret via HTTP Basic Authentication. | Symmetric secret shared between client and authorization server. | Confidential clients whose secret is securely stored and rotated. |
| `client_secret_post` | Client sends ID and secret in the token request form body. | Symmetric secret. | Only when required by the provider with controls; generally prefer other supported methods. |
| `private_key_jwt` | Client signs a JWT assertion with a private key; server verifies with a registered public key. | Asymmetric keys. | Backends/workloads capable of protecting private keys and managing key lifecycles. |
| `tls_client_auth` | Client proves possession of an X.509 certificate via TLS mutual authentication. | Private key bound to a client certificate. | Infrastructure with PKI, certificate management, and appropriate TLS termination. |
| `self_signed_tls_client_auth` | Client uses a registered self-signed certificate to authenticate over mTLS. | Asymmetric keys and pre-registered certificates. | Systems with reliable certificate registration, rotation, and revocation processes. |

Methods and registration names must be cross-checked against authorization server metadata, documentation, and the applicable OAuth profile. Not all providers support all methods.

## 3. When to use a client secret?

`client_secret_basic` is a common choice for confidential clients that can store secrets safely. The client sends credentials in the HTTP Basic header when calling the token endpoint over TLS. The secret must be generated with high entropy, stored in a secret manager or suitable vault, access-restricted, and backed by a rotation plan.

Example request:

```http
POST /token HTTP/1.1
Host: id.example.com
Authorization: Basic BASE64(client_id:client_secret)
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback
```

This is an illustrative example. Under OAuth `client_secret_basic` rules, client ID and secret are individually form-URL-encoded and joined with a colon before Base64-encoding; Base64 is only a representation, not cryptographic encryption. TLS is mandatory to protect data in transit. Never log the `Authorization` header, and never put secrets into URLs, query strings, frontend source code, or analytics systems.

`client_secret_post` sends the secret in the token request body. This approach may be supported for compatibility, yet it easily leaks through body logging, tracing, or diagnostic tools if misconfigured. When the authorization server supports `client_secret_basic` or a stronger method, prefer that instead. Never send secrets as query parameters.

### Conditions for a secret to genuinely remain secret

- The secret exists only on the backend or a controlled execution environment.
- It is retrieved from a secret manager or secure provisioning mechanism; never committed to a repository.
- Secret read permissions are restricted by workload, operator, and environment.
- Processes exist for rotation, revocation, compromise handling, and access auditing.
- Secrets differ across development, staging, and production; never shared across unrelated clients.
- Logs, crash dumps, tracing, and backups do not inadvertently capture the secret.

If a secret is embedded in an SPA or mobile app, an attacker can extract it from the bundle, binary, memory, or controlled device. Obfuscation and encrypting with a key embedded inside the same app only raise analysis effort; they do not establish a reliable secrecy boundary.

## 4. When to use `private_key_jwt`?

With `private_key_jwt`, the client constructs a JWT assertion and signs it with its private key. The authorization server already knows the corresponding public key through client registration, JWKS, or a configured trust mechanism. This approach avoids sharing a symmetric secret between client and server.

A JWT assertion typically includes these claims:

| Claim | Meaning |
|---|---|
| `iss` | Client ID of the client creating the assertion. |
| `sub` | Client ID that the assertion is authenticating. |
| `aud` | Token endpoint or audience specified by the authorization server. |
| `iat` | Timestamp when the assertion was issued. |
| `exp` | Timestamp when the assertion expires; should use a short lifetime. |
| `jti` | Unique ID to support replay detection. |

Condensed payload example:

```json
{
  "iss": "orders-backend",
  "sub": "orders-backend",
  "aud": "https://id.example.com/token",
  "iat": 1796396400,
  "exp": 1796396460,
  "jti": "a-random-unique-assertion-id"
}
```

The client sends the assertion at the token endpoint using the `client_assertion` parameter and specifies the assertion type per RFC 7523:

```text
client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
client_assertion=SIGNED_JWT_ASSERTION
```

The authorization server verifies the signature, issuer, subject, audience, timestamps, and anti-replay conditions. The assertion must have a short lifetime; `jti` must be handled under the server's anti-replay policy. The client must protect the private key in a KMS/HSM or controlled key vault, restrict signing permissions, and maintain a key replacement plan. Public keys must be registered/updated before the client switches to signing with a new key.

`private_key_jwt` suits backends or workloads capable of protecting private keys. It is unsuitable for embedding a shared private key into an SPA or broadly distributed mobile app, because users who install the app can extract the key.

## 5. When to use mutual TLS?

Mutual TLS (mTLS) requires both the client and server to authenticate each other with certificates during the TLS handshake. In OAuth, `tls_client_auth` or `self_signed_tls_client_auth` can use the client certificate for authentication at the token endpoint. RFC 8705 also defines certificate-bound access tokens, binding tokens to the client certificate when supported by the resource server.

mTLS is appropriate when the organization already has:

- PKI or a trusted certificate issuance workflow.
- Suitable private key vaults and key protection devices.
- Processes for provisioning, renewal, rotation, and revocation of certificates.
- Capability to configure end-to-end TLS or preserve certificate identity across proxies/gateways.
- Resource servers able to validate token-bound certificates if using certificate-bound access tokens.

Architecture example:

```text
Client workload
  |-- client certificate + private key
  |
  |  TLS mutual authentication
  v
Authorization server / token endpoint
  |
  |  access token (optionally certificate-bound)
  v
Resource server
  |-- verify token and matching certificate
```

If TLS terminates at a reverse proxy, determine whether the proxy verifies the client certificate and how certificate identity is passed to the backend. Never trust headers containing certificate subjects/fingerprints if internet clients can send them directly or if the proxy does not overwrite them. Trust boundaries must be explicitly designed.

mTLS carries higher PKI operational and infrastructure integration costs than regular secrets. Do not choose it solely because it sounds stronger; you need certificate management capabilities and support across the authorization server, gateway, and resource server.

## 6. Public clients: using `none` with PKCE

SPAs, mobile apps, and user-distributed desktop apps are typically public clients. They do not authenticate at the token endpoint with a shared secret. In the Authorization Code Flow, the client uses PKCE to bind the authorization code to the `code_verifier` generated by that exact transaction.

Conceptual flow:

1. The client generates a random `code_verifier` and computes `code_challenge` using `S256`.
2. The client sends the authorization request with `client_id`, redirect URI, `code_challenge`, and `code_challenge_method=S256`.
3. The authorization server binds the challenge to the authorization code.
4. The client receives the code via the redirect URI and sends the code along with `code_verifier` to the token endpoint.
5. The authorization server confirms the verifier matches the challenge before issuing tokens.

PKCE does not prove an application is a confidential client and does not protect a client secret embedded in a binary. It protects the authorization code from being stolen and exchanged by a party lacking the verifier. With OIDC, the client still must fully verify the ID token before establishing a session.

Native apps should use an external user-agent/system browser and registered redirect URIs; never collect user credentials via a self-controlled embedded webview. SPAs must defend against XSS and protect tokens in runtime memory. A BFF is an option to move token holding and confidential client authentication onto the backend.

## 7. Selecting a method by credential protection capability

The decision should start with the question: where can the client protect credentials, and who controls that environment?

| Capability and constraint | Typically suitable choice | Rationale / notes |
|---|---|---|
| Cannot keep secrets because code runs on user devices or in the browser | `none` + Authorization Code Flow + PKCE `S256` | Never embed shared secrets; PKCE protects the code. |
| Backend can hold a secret in a secret manager and needs simple deployment | `client_secret_basic` | Easy to integrate; must manage entropy, read permissions, rotation, and logs. |
| Backend has KMS/HSM or asymmetric keystore and wants to avoid shared secrets | `private_key_jwt` | Private key stays on client, public key registered at authorization server; requires key rotation and assertion replay protection. |
| Workload has PKI and requires certificate-based authentication | `tls_client_auth` or `self_signed_tls_client_auth` | Authenticates over TLS; requires certificate lifecycle management and proxy path handling. |
| Legacy system only supports secrets in the body | `client_secret_post` within compatibility scope | Use only when necessary; protect bodies from logging and prioritize upgrading when feasible. |
| Cloud backend-to-backend with workload identity/federation | Workload identity binding mechanism supported by the authorization server, potentially leading to `private_key_jwt` or mTLS | Avoids long-lived static secrets; binds identity to workload and environment. |

Selection examples by architecture:

- **E-commerce website with backend:** the backend is a confidential client; it can use `private_key_jwt` if KMS is available or `client_secret_basic` if a secret manager and rotation are well-managed. The browser only holds a session cookie.
- **Profile management SPA:** public client, uses Authorization Code Flow with PKCE; no client secret.
- **Mobile application:** public client, uses the system browser, PKCE, and registered redirect URI; no embedded secret.
- **Internal payment service:** confidential workload; choose `private_key_jwt` or mTLS if key/certificate infrastructure is well-operated.
- **Cloud-hosted service:** prefer workload identity/federation if supported by the authorization server instead of issuing a long-lived static secret.

No single method is best in every environment. A strong method that cannot be operated properly can create greater risk than a simpler method managed rigorously. Evaluate key protection, rotation capability, monitoring, recovery on compromise, and provider support.

## 8. Credential management, rotation, and exposure incidents

Client credentials are high-value targets: an attacker can impersonate a confidential client at the token endpoint, obtain tokens under granted permissions, or disrupt service when credentials are revoked. Each client should have dedicated credentials, scoped permissions, and an appropriate lifetime.

### Secret lifecycle

1. **Provisioning:** generate secrets using a secure random source or credential management system; avoid choosing predictable secrets manually.
2. **Storage:** store in a secret manager, vault, or equivalent protected system; never commit to source code, images, or public configurations.
3. **Access control:** grant least-privilege read access to the exact workload; audit who or which component accesses them.
4. **Rotation:** support transition windows if the authorization server allows multiple credentials; update clients, verify operation, then revoke old credentials.
5. **Revocation:** when exposure is suspected, disable credentials, review related tokens/grants, inspect logs, and issue new credentials.
6. **Decommissioning:** remove credentials from secret managers, pipelines, backups, and retired environments per retention policy.

### Private key and certificate lifecycle

Private keys should be generated/stored in a KMS, HSM, or suitable secure enclave to reduce key exportability. Grant signing permissions only to necessary workloads. For mTLS certificates, monitor expiration dates, issuers, serial numbers, fingerprints, and revocation status; renew ahead of expiration to avoid outages.

Rotation requires coordination between the client and authorization server. With `private_key_jwt`, register the new public key before the client starts signing with the new private key. With mTLS, update the trust store or register the new certificate before switching connections. Do not remove old keys too early if assertions or tokens still need verification per policy, yet never retain compromised keys merely to preserve compatibility.

## 9. Distinguishing client authentication from adjacent mechanisms

Several mechanisms are frequently confused with client authentication:

| Mechanism | What does it prove? | Does it replace client authentication? |
|---|---|---|
| PKCE | The party exchanging the authorization code holds the verifier bound to the initial request. | No. It protects the code exchange, not confidential client authentication. |
| `state` | The callback correlates with a client-initiated transaction. | No. It helps prevent callback forgery/CSRF. |
| OIDC `nonce` | The ID token is bound to a specific Authentication Request. | No. It protects ID token binding, not client authentication at the token endpoint. |
| DPoP | The sender holds the private key matching the proof and token binding per profile. | Not a conventional token endpoint client authentication method; it sender-constrains tokens at supported points. |
| User authentication | The user proved their identity to the OP. | No. User authentication differs from application authentication. |
| API key | A credential string used by an API/provider to identify an app or account. | Only if integrated as a client authentication method per an appropriate profile/registration; not OAuth client authentication by default. |

Client authentication also differs from authorization. Client authentication identifies which application is calling the token endpoint; the authorization server still must check grant, scope, audience, consent, and policies before issuing tokens. An authenticated client must never automatically receive all permissions.

## 10. Checklist for selecting and operating a method

Before registering a client or deploying the token endpoint, confirm:

1. The client is classified based on actual credential protection capability, not whether source code is obfuscated.
2. Public clients contain no shared secrets; Authorization Code Flow uses PKCE `S256`.
3. Confidential clients choose a method supported by the authorization server that matches their capacity to protect secrets/private keys/certificates.
4. `client_id` is treated as a public identifier, not a secret credential.
5. Secrets, private keys, and certificates have secure storage, least-privilege access, rotation, revocation, and auditing.
6. The token endpoint is called only over TLS; credentials never appear in URLs, logs, tracing, or telemetry.
7. `private_key_jwt` checks signatures, issuer, subject, audience, lifetime, and assertion replay protection.
8. mTLS has PKI, a certificate lifecycle process, and explicit trust boundaries across reverse proxies/gateways.
9. PKCE, `state`, `nonce`, DPoP, or user authentication are never confused with client authentication.
10. The authorization server issues scopes/audiences strictly according to grant, consent, and policy after proper client authentication.
11. Procedures exist for handling leaked credentials, revocation, key replacement, and service recovery.
12. Tests cover invalid credentials, expired/revoked credentials, invalid algorithms/certificates, replayed assertions, and public clients attempting to send secrets.

Choosing a client authentication method is a decision grounded in the credential protection boundary. Public clients cannot keep shared secrets and therefore use PKCE to protect the Authorization Code Flow; confidential clients can use secrets, private keys, or certificates provided they have matching operational capabilities. When credentials are stored, restricted, rotated, and revoked properly, the authorization server can reliably identify clients before evaluating grants and issuing tokens.

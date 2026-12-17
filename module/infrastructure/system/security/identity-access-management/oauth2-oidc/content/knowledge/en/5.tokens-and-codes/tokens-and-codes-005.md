# Bearer Tokens and Sender-Constrained Tokens

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, an access token is the credential a client uses to request protected resources from a resource server. How the resource server accepts the token determines the impact if the token is leaked. With a **bearer token**, any party holding the token can present it to gain access within its validity period and scope. With a **sender-constrained token**, the token is bound to a cryptographic key or certificate; the API caller must prove possession of the corresponding key.

This distinction is important when designing token protection for web applications, SPAs, mobile apps, and services. OAuth 2.0 provides the authorization mechanism; OpenID Connect (OIDC) adds identity authentication. Regardless of which token type is used, applications must still verify the issuer, audience, expiration, scope, and business permissions. The concepts apply at the general protocol and security architecture level, independent of Java or Spring Security.

## 1. How Is a Token Sent to the Resource Server?

After the client completes a valid OAuth flow, the authorization server may issue an access token. The client sends the token to the resource server when calling an API. The token represents access permissions under the issued policy and grant; it does not automatically prove that every action performed by the token holder is permitted.

An access token may be:

- **Opaque token:** a random identifier string or one without a publicly readable structure. The resource server typically checks its status and metadata via introspection or an internal mechanism of the authorization server.
- **JWT access token:** a token structured with claims and a signature. The resource server can verify it locally if the profile, issuer, and keys are configured as trusted.

The token format does not determine whether a token is bearer or sender-constrained. A JWT access token can still be a bearer token; an opaque token can also be bound to a certificate or key. The binding mechanism must be understood, stored, and verified consistently by both the authorization server and the resource server.

For bearer tokens, the common delivery method is the HTTP Authorization header:

~~~http
GET /v1/calendar HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJhbGciOi...
~~~

The client should send the token in a header over HTTPS. Do not place access tokens in query strings or URLs because URLs may appear in browser history, access logs, analytics systems, screenshots, or the `Referer` header. TLS protects data in transit, but does not prevent tokens from being leaked via logs, memory, client-side code, or compromised devices.

## 2. Bearer Tokens: Access Based on Token Possession

A **bearer token** is a token that a resource server accepts based on the caller presenting a valid token. The resource server does not require the caller to prove possession of a private key bound to the token. Consequently, anyone who obtains a copy of the token can attempt to use it until the token expires or is invalidated, within the permitted audience, scope, and policy.

This property makes bearer tokens simple and widely compatible. Many HTTP libraries, API gateways, and service platforms directly support the `Authorization` header with the `Bearer` scheme. The client does not need to sign a separate proof for each request.

However, the token becomes a copyable credential. Common sources of leakage include:

- Application logs, reverse proxies, API gateways, or observability systems recording the `Authorization` header.
- URLs, query strings, browser history, or telemetry data containing the token.
- XSS reading the token from JavaScript-accessible storage.
- Malware, rooted/jailbroken devices, or other processes reading application data.
- Configuration files, screenshots, error logs, backups, or CI/CD pipelines containing tokens.
- A compromised internal service exposing tokens held in memory.

For example, an SPA receives an access token with calendar read scope. If the token is copied from browser memory or debug logs, an attacker can send the same request from another machine. The API cannot distinguish the legitimate caller from someone holding a copy of the token if both present a valid bearer token.

Bearer tokens are not inherently insecure. With short lifetimes, narrow audiences, minimal scopes, secure storage, TLS, and appropriate revocation procedures, bearer tokens can meet the needs of many systems. The issue is that once a token is stolen, a copy can be replayed without additional proof of possession.

## 3. Sender-Constrained Tokens: Binding a Token to a Specific Caller

A **sender-constrained token** is an access token bound to a client's cryptographic key or certificate. When calling an API, the client must provide proof demonstrating control over that key or certificate. Possessing the token alone is not enough.

The core idea is separating two factors:

1. **Token:** specifies the access permissions issued by the authorization server.
2. **Proof of possession:** proves the caller holds the key bound to the token.

If an attacker only copies the token without obtaining the corresponding private key, the resource server can reject the request. This mechanism reduces the risk of a token being replayed from another device or process.

Two common implementations in OAuth are:

- **DPoP (Demonstrating Proof of Possession):** the client signs a proof JWT at the application layer to prove control of a key.
- **mTLS certificate-bound access token:** the token is bound to the client certificate used in the TLS connection; the resource server verifies the connection's certificate when receiving the token.

| Characteristic | Bearer token | DPoP | mTLS certificate-bound token |
|---|---|---|---|
| Proof when calling API | Presenting the token alone suffices | Token and signed DPoP proof | Token and client certificate in the TLS connection |
| Bound to | No caller key binding | Public key corresponding to the client's private key | Client's X.509 certificate |
| Verification point | Resource server checks the token | Resource server checks the token and proof | TLS endpoint/gateway and resource server check the binding |
| Suitability | Broadly compatible systems | SPAs, mobile apps, and clients capable of managing keys | Workloads or clients with certificate infrastructure |
| Main limitation | A copied token can be replayed | Requires signing and verifying proofs per request | Requires certificate management and end-to-end mTLS support |

A sender-constrained token does not prove the identity of the human operator, nor does it automatically restrict business permissions. It binds token usage to the party holding the key or certificate. The API must still check the token and resource permissions.

## 4. How Does DPoP Work?

DPoP is an application-layer proof-of-possession mechanism. The client generates or uses an asymmetric key pair; the private key signs proofs, while the public key is included in the proof header. The authorization server binds the token to the thumbprint of the public key. When calling an API, the client signs a fresh proof to demonstrate possession of the corresponding private key.

Overview flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>C: Generate or retrieve DPoP key pair
    C->>AS: Authorization Code + PKCE and DPoP proof
    AS->>AS: Verify proof and record key
    AS->>C: Key-bound access token
    C->>API: Access token + fresh DPoP proof
    API->>API: Verify token, proof, and bound key
    API->>C: Return data if valid
~~~

In real transactions, the client sends a DPoP proof to the token endpoint as required by the authorization server. When calling a resource server, the client generates a fresh proof for that request. An old proof must not be reused across different requests.

A DPoP proof JWT typically has headers and claims as follows:

~~~json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "public-key-coordinate-x",
    "y": "public-key-coordinate-y"
  }
}
~~~

~~~json
{
  "jti": "unique-proof-id",
  "htm": "GET",
  "htu": "https://api.example.com/v1/calendar",
  "iat": 1800000000,
  "ath": "base64url-access-token-hash"
}
~~~

This is an illustrative structural example, not a usable proof. Key fields include:

- **typ:** indicates this is a DPoP proof JWT.
- **alg:** permitted asymmetric signing algorithm; the server must enforce a safe algorithm allowlist.
- **jwk:** public key used to verify the signature. Never put the private key in the header.
- **jti:** unique proof identifier supporting replay detection.
- **htm:** HTTP method for which the proof was created, such as GET or POST.
- **htu:** target URI of the request following DPoP normalization rules.
- **iat:** timestamp when the proof was created.
- **ath:** hash of the access token, used to bind the proof to the token in requests to the resource server.

In an authorization response or token response, a DPoP access token can be represented with a confirmation claim **cnf** containing the key thumbprint, such as **jkt**. The resource server compares the key in the proof against the key bound to the token. The token response uses token type `DPoP` so the client knows how to present the token under this profile.

When calling an API, the client sends the access token along with the proof:

~~~http
GET /v1/calendar HTTP/1.1
Host: api.example.com
Authorization: DPoP eyJhbGciOi...
DPoP: eyJ0eXAiOiJkcG9wK2p3dCIs...
~~~

The resource server must verify the proof signature, public key, method, URI, timestamp, `jti`, and access token hash. The server must also match the proof key against the binding in the access token. If the authorization server or resource server requires a nonce, the client must obtain and use a valid nonce following the server's procedure.

A DPoP proof is bound to a specific request. If a proof is signed for a GET to one URI, it cannot be transferred to a POST or another endpoint. `ath` binds the proof to a specific access token. The validity time window must be short; the resource server should store seen `jti` values for an appropriate period to detect replay.

DPoP does not encrypt requests and does not replace TLS. It adds proof of key possession; HTTPS remains necessary to protect confidentiality, integrity, and prevent tampering in transit.

## 5. mTLS and Certificate-Bound Access Tokens

Mutual TLS (mTLS) is a TLS connection in which both the server and client authenticate using certificates. With certificate-bound access tokens, the authorization server binds the token to the client certificate. When calling an API, the client must establish an mTLS connection using the certificate with the corresponding private key.

The resource server inspects the certificate presented in the connection and compares the certificate thumbprint against the access token's binding. With JWTs, the binding is typically represented in the confirmation claim **cnf**, such as **x5t#S256**, which is the SHA-256 thumbprint of the certificate. With opaque tokens, the resource server may receive binding metadata via introspection or an implemented mechanism.

Overview flow:

~~~mermaid
sequenceDiagram
    participant C as Client with certificate
    participant AS as Authorization Server
    participant API as Resource Server
    C->>AS: mTLS connection and token request
    AS->>AS: Verify client and certificate
    AS->>C: Certificate-bound token
    C->>API: mTLS connection using corresponding certificate
    C->>API: Send access token
    API->>API: Match connection certificate against token binding
    API->>C: Return data if valid
~~~

Two purposes of mTLS must be distinguished:

- **Client authentication:** the certificate helps the client authenticate to the authorization server at the token endpoint.
- **Certificate-bound token:** the access token is bound to the certificate, and the resource server also checks the certificate when the client calls the API.

A system may use mTLS for client authentication while still issuing unbound bearer tokens. In that case, an attacker who obtains the token can still use it from another connection if the API only checks bearer tokens. To achieve sender constraint, the authorization server must issue tokens with a binding and the resource server must verify that binding.

mTLS is well suited for server-side services, workloads in managed networks, or environments with certificate issuance infrastructure. Organizations must manage the certificate lifecycle, including issuance, private key protection, renewal, rotation, revocation, and trusted CA distribution.

If TLS terminates at a load balancer or API gateway, the system must ensure client certificate information is forwarded to the verifying component over a trusted internal channel. Do not trust a header containing certificate information if external clients can supply or spoof that header directly. The gateway must strip externally supplied headers and set verified metadata itself.

## 6. Resource Server Verification of Sender-Constrained Tokens

The resource server must verify both the permissions in the token and the sender-constraint proof. Verifying a JWT signature or calling introspection alone is insufficient if the token was issued with DPoP or mTLS binding requirements.

A verification workflow may include:

1. **Verify the token:** check signature or introspection, issuer, audience, expiration, status, and token type.
2. **Check permissions:** verify scope, client, subject, and claims required by the API.
3. **Determine token type:** distinguish bearer tokens from DPoP tokens or certificate-bound tokens per the configured profile.
4. **Verify proof or certificate:** for DPoP, check signature, `htm`, `htu`, `iat`, `jti`, `ath`, and `nonce` if required; for mTLS, check the connection certificate and thumbprint.
5. **Match the binding:** confirm the key or certificate being used matches the key/certificate referenced by the token.
6. **Prevent replay:** reject duplicate proofs, expired proofs, mismatched requests, or mismatched tokens; maintain replay state for the necessary window.
7. **Apply business policy:** verify permissions on the specific resource before returning data.

If the token is a JWT, the resource server must not merely decode the payload and trust its claims. It must verify the signature, algorithm, issuer, audience, and validity conditions. If the token is opaque, introspection must be protected and results cached according to a secure policy. Binding metadata must come from the verified token or verified introspection response, not from self-asserted client data.

When verification fails, the API should return an appropriate error without disclosing sensitive internal information. Logs may record error type, client, request ID, and policy outcome, but must not record full tokens or proofs that could be reused.

## 7. Attack Vectors and Limitations of Each Mechanism

| Scenario | Bearer token | Sender-constrained token |
|---|---|---|
| Only access token is copied | Can be replayed if still valid | Typically blocked without the corresponding key/certificate |
| Both token and private key are leaked | Can be used | Can be used; binding no longer protects |
| Same-origin XSS | Can read token if stored in accessible storage | May still invoke signing operations with the key even if non-exportable, depending on environment |
| Compromised device | Token can be extracted or used directly | Attacker can use the on-device key if they control the process |
| Replayed proof | No separate proof to check | Requires `jti`, `nonce`, timestamps, and replay detection |
| API does not check binding | Stolen token can still be accepted | Token may effectively be treated as bearer if the server ignores the binding |

Sender constraints reduce the value of a single copied token, but do not solve every risk:

- If an attacker obtains both the token and the private key, they can generate valid proofs.
- If malware can ask the device to sign data, even a non-exportable private key can be abused.
- If the resource server does not verify the binding, sender constraints have no effect at that API.
- If proofs lack replay protection or have an overly wide time window, an attacker can replay proofs under suitable conditions.
- If the API does not check audience and scope, a key-bound token can still be used beyond its intended scope.
- If logs contain tokens and proofs, operators may inadvertently create sensitive data that can be reused.

Therefore, sender-constrained tokens should be combined with reasonable token lifetimes, least privilege, TLS, key protection, monitoring, and revocation procedures.

## 8. Protecting DPoP Keys and mTLS Certificates

The private key determines the effectiveness of a sender constraint. If the key is copied or abused, an attacker can prove possession just like a legitimate client.

For DPoP:

- Generate keys per client or installation session as designed; avoid sharing one global key across many users or environments.
- Store keys in the OS secure keystore or hardware-backed storage whenever possible.
- Do not write private keys into logs, config files, unprotected backups, or source repositories.
- Even if a key is marked non-exportable, still protect the application against malware that can invoke signing operations.
- Maintain a rotation policy, replacing keys when devices are lost or compromise is suspected; tokens bound to old keys must follow revocation policies.
- Generate a fresh proof for every request and handle nonce challenges if required by the authorization server or resource server.

For mTLS:

- Use separate certificates for each workload or operational boundary requiring isolation.
- Protect private keys using a secret manager, HSM, or appropriate key storage mechanism.
- Automate renewal and rotation before certificates expire.
- Maintain processes for certificate revocation and trust store updates.
- Restrict CA permissions and certificate-to-client mapping rules.
- Ensure gateways never trust certificate metadata self-asserted by external requests.

Never treat a certificate or public key as a kind of password. Public keys and certificates can be public; the private key is what must be protected. Binding a token to a public key is only useful when the caller must prove possession of the corresponding private key.

## 9. Choosing a Mechanism by Application Type

No single option fits every client. Evaluate where the application runs, key management capabilities, TLS infrastructure, API sensitivity, and operational cost.

| Application Type | Options to Consider | Key Considerations |
|---|---|---|
| Web backend | Bearer token in a protected backend; DPoP or mTLS when risk demands | Keep tokens on the server; limit exposing tokens to the browser |
| SPA | Short-lived bearer token or DPoP if supported by authorization server and API | XSS can still abuse JavaScript; BFF can reduce token exposure |
| Mobile | DPoP with keys stored in secure keystore; or bearer token with strong storage protection | Use the system browser for OAuth; handle device loss and rotation |
| Service-to-service | mTLS certificate-bound token or DPoP; bearer token with appropriate controls | Manage workload identity, certificates, secrets, and revocation |
| Sensitive internal API | Sender-constrained token combined with narrow audience and gateway/API policy | Every token-receiving point must verify the binding consistently |

For SPAs, DPoP can reduce the risk of a copied access token being used elsewhere, but it is not a shield against XSS. Malicious code running on the same origin can issue requests and ask the key to sign proofs even when the private key is non-exportable. Thus, XSS defenses, an appropriate CSP, reduced script dependencies, and considering a BFF remain necessary.

For mobile apps, DPoP keys can be stored in the OS keystore. If the app is uninstalled, reinstalled, or moved to another device, a login and key-issuance flow is needed. Do not treat an old key as a permanent user identity.

For server-side services, mTLS can leverage workload certificate infrastructure. DPoP may fit when application-layer proofs are needed or environments do not easily support client certificates. Account for TLS termination, service mesh, gateways, and how verified certificate metadata is propagated.

## 10. Refresh Tokens and Revocation with Sender Constraints

Refresh tokens can have longer lifetimes than access tokens and allow clients to request new access tokens. If a refresh token is stolen, an attacker can keep obtaining new tokens under the granted permissions. Therefore, authorization servers can apply rotation, reuse detection, token family revocation, and bind refresh tokens to clients or keys when supported by the profile.

With DPoP, a client may be required to provide a proof when sending a refresh token to the token endpoint. If the refresh token is key-bound, merely copying the refresh token is insufficient to obtain new tokens. With mTLS, the authorization server may require the client's bound certificate during refresh requests. Specific capabilities depend on provider configuration and support.

Access token revocation must also account for how resource servers verify tokens. Locally verified JWTs may remain valid until expiration unless state-checking mechanisms exist. Opaque tokens can be checked via introspection. Sender constraints do not replace revocation; they reduce the usability of copied tokens, but tokens still need expiration or revocation when permissions are no longer valid.

When key compromise is detected, the organization must identify which tokens are bound to that key, revoke related refresh tokens and grants, invalidate or wait out access token expiration per policy, rotate keys/certificates, and inspect usage logs. Rotating keys alone without handling tokens bound to the old key can leave an unwanted access window.

## 11. Example: Protecting a Calendar API with DPoP

A mobile app needs to read a user's calendar. The client is registered as a public client and uses Authorization Code + PKCE. When initiating the transaction, the app uses a DPoP key stored in the OS secure enclave/keystore. The authorization server verifies the request and issues an access token bound to the public key thumbprint.

When calling the API, the app creates a fresh proof for the exact HTTP method and URI, binds the proof to the access token, and sends both over HTTPS. The API verifies the proof signature, checks the token, matches the key thumbprint, and validates the timestamp and used proof identifier. Next, the API checks scopes and the user's permissions on the specific calendar.

If an attacker only obtains the access token string from logs, they lack the private key to create a valid proof. The API rejects requests missing a proof or carrying a proof signed by a different key. If the device is compromised to the point where an attacker can invoke the key for signing, sender constraints are no longer enough to prevent abuse; the system must revoke tokens, rotate keys, and remediate the device.

This example shows that DPoP adds proof of key possession to the token. It does not replace Authorization Code + PKCE, token verification, business authorization, or device security.

## 12. Implementation Checklist

Before deploying bearer or sender-constrained tokens, the implementation team should verify:

- [ ] Tokens are sent over HTTPS and only via the `Authorization` header.
- [ ] Tokens do not appear in URLs, logs, telemetry, or error messages.
- [ ] Access tokens have appropriate audiences, scopes, and lifetimes.
- [ ] Resource servers accurately distinguish bearer tokens from sender-constrained tokens.
- [ ] If using DPoP, clients and APIs verify proofs, methods, URIs, token hashes, timestamps, `jti`, and `nonce` per policy.
- [ ] If using mTLS, tokens carry certificate bindings and APIs match connection certificates to the bindings.
- [ ] All intermediate gateways or services preserve or forward verification evidence reliably.
- [ ] Private keys and certificates are protected, rotated, and revoked.
- [ ] Refresh tokens have protection policies, rotation, reuse detection, and revocation.
- [ ] Audit logs exist without storing reusable tokens or proofs.
- [ ] Procedures exist for compromised tokens or keys, lost devices, and compromised workloads.

## 13. Key Takeaways

- Bearer tokens can be used by any party holding the token; token theft creates replay risk.
- Sender-constrained tokens bind token usage to a key or certificate and require proof-of-possession.
- DPoP uses application-layer proof JWTs; mTLS certificate-bound tokens rely on the client certificate in the TLS connection.
- Using mTLS for client authentication does not automatically mean issued access tokens are certificate-bound.
- Resource servers must verify both the token and the binding; skipping proof or certificate checks allows tokens to be treated as bearer tokens.
- Sender constraints do not protect when both the token and key are compromised, nor do they replace TLS, short token lifetimes, least-privilege scopes, session management, and revocation.
- Selecting a mechanism should be based on application type, key management capability, and operational readiness.

When designing access token protection, determine the impact if a token is copied, where the private key is held, which component verifies proofs, and how the system revokes access when a key or device is compromised. Those answers help decide whether bearer tokens suffice or whether sender constraints via DPoP or mTLS are needed.

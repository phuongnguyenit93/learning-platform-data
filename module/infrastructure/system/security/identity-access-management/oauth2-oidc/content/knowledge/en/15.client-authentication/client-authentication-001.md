# Client authentication at the token endpoint

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, an OAuth 2.0/OIDC client needs to prove the identity of the application itself when calling the token endpoint if the client is registered as a type capable of keeping a secret. This mechanism is called **client authentication**. The authorization server uses it to identify the client requesting to exchange an authorization code, refresh a token, or execute another grant that requires client authentication.

Client authentication represents the identity of the application, not the identity of the user. The user is authenticated through the OP in OIDC; the client proves the identity of the software or workload communicating with the authorization server. Both layers can appear in the same flow, but they answer two different questions.

OAuth 2.0 is an authorization framework, whereas OpenID Connect adds user identity authentication. This lesson focuses on client authentication at the token endpoint, how to choose and operate an authentication method, and how to distinguish it from PKCE, access tokens, and other protection mechanisms. The scope applies generally to web, SPA, mobile, and services; it does not depend on Java or Spring Security.

## 1. What is client authentication?

Client authentication is the process by which a client proves to the authorization server that a request at the token endpoint comes from the corresponding client registration. When a client is registered with a specific authentication method, the token endpoint verifies that proof before processing the request.

For example, a backend web application exchanges an authorization code for a token. The authorization server needs to determine:

- Which client initiated the authorization request.
- Whether the client is allowed to exchange that code.
- Whether the client is using the exact registered authentication method.
- Whether the authorization code was issued to that client and that redirect URI.
- Whether the grant, scope, and policy permit issuing tokens.

Client authentication helps bind the request to a client registration. It does not by itself prove who the user is, does not by itself grant API access permissions, and does not replace checking the authorization code, redirect URI, PKCE, or token issuance policy.

## 2. Client ID, client secret, and client types

When registering an application, the authorization server issues a **client_id**. This is a public identifier used to distinguish the client in authorization requests and token requests. A Client ID is not a password and does not need to be kept secret.

A **client_secret** is a secret credential issued to a client capable of protecting secrets. The client uses it according to the registered method, such as HTTP Basic or the request body. The secret must be kept in a trusted environment and must not be embedded in applications distributed to users.

OAuth 2.0 generally distinguishes two client types:

| Client type | Ability to keep secrets | Examples | Handling approach |
|---|---|---|---|
| Confidential client | Has a server environment or managed device trusted enough to protect credentials | Web backend, API gateway, workload service | Can use client_secret, private_key_jwt, or mTLS according to policy |
| Public client | Cannot keep static credentials secure because users can extract them from distributed software | Browser-based SPA, mobile app installed on user devices, broadly distributed desktop app | Do not rely on client_secret; use Authorization Code + PKCE and appropriate safeguards |

A native application may store data in the operating system's secure storage, but a secret packaged into the binary can still be extracted or shared across all installations. Therefore, a shared secret in a mobile application does not turn it into a confidential client.

## 3. Where does client authentication happen in the Authorization Code Flow?

In the Authorization Code Flow, the browser redirects the user to the authorization endpoint. The client sends `client_id` in the authorization request; for many client types, `client_id` is public information. After the user authenticates and grants consent, the authorization server returns the code to the redirect URI.

When exchanging the code at the token endpoint:

- A confidential client must authenticate using its registered method.
- A public client has no secret to prove; it sends `code_verifier` if PKCE was used.
- The authorization server verifies that the code belongs to the matching `client_id` and `redirect_uri`, and verifies PKCE when the request includes a challenge.
- If all conditions pass, the authorization server issues tokens according to the grant and policy.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    U->>C: Start sign-in
    C->>AS: Authorization Request with client_id, state, PKCE challenge
    AS->>U: Authenticate and request consent
    U->>AS: Complete
    AS->>C: Redirect callback with authorization code
    C->>AS: Token Request with code and redirect_uri
    Note over C,AS: Confidential client also authenticates client
    Note over C,AS: Public client proves PKCE verifier
    AS->>AS: Verify client, code, redirect_uri, and PKCE
    AS->>C: Access token and ID token if OIDC
    C->>API: Call API with access token
~~~

Client authentication typically takes place at the token endpoint. The authorization endpoint mainly receives `client_id`, `redirect_uri`, `response_type`, `scope`, and transaction parameters; do not send `client_secret` or a private key to the browser.

## 4. Distinguishing client authentication from PKCE

Client authentication and PKCE both protect the token request, but they have different goals.

- **Client authentication:** proves that the application calling the token endpoint is the registered client, typically intended for confidential clients.
- **PKCE:** binds the authorization code to the transaction that created `code_challenge`; when exchanging the code, the client sends the corresponding `code_verifier`.
- **state:** links the authorization response to the transaction initiated by the client and helps prevent CSRF.
- **nonce:** binds the ID token to the Authentication Request in OIDC.

PKCE is not client authentication. Public clients still need PKCE because they cannot keep a client secret. Confidential clients should also use PKCE in the Authorization Code Flow for an additional layer of protection against code interception and code injection.

For example, if an authorization code is stolen from a callback, PKCE prevents another party from exchanging the code without the verifier. However, PKCE does not prove that a client is authorized to use a confidential client registration or possesses the private key of that registration.

| Question | Mechanism that answers it |
|---|---|
| Which application is calling the token endpoint? | Client authentication for confidential clients |
| Does the code exchange request have the verifier for the right transaction? | PKCE |
| Does the callback belong to a pending transaction? | state and transaction binding |
| Does the ID token belong to this Authentication Request? | nonce |

## 5. Common client authentication methods

OAuth 2.0 and related profiles support multiple ways to authenticate a client. Which method is used depends on the client type, assurance level, authorization server capabilities, and registration configuration.

| Method | Mechanism | Typical suitability |
|---|---|---|
| client_secret_basic | Sends client_id and client_secret in the HTTP Basic Authorization header | Confidential client with a secret |
| client_secret_post | Sends client_id and client_secret in the form body | Only when required by the provider or needed by legacy systems |
| private_key_jwt | Client signs a JWT assertion with a private key; server verifies using the registered public key | Confidential client requiring asymmetric-key authentication |
| tls_client_auth | Client proves possession of an X.509 certificate in a mutual TLS connection | Backend, workload, and environments with PKI |
| self_signed_tls_client_auth | Client uses a self-signed certificate whose public key/certificate is registered with the authorization server | Systems with their own certificate management processes |
| none | No client authentication via secret/key at the token endpoint | Public client; usually combined with PKCE |

Not every authorization server supports all methods. Clients need to consult provider documentation and the relevant metadata, especially the `token_endpoint_auth_methods_supported` attribute in Authorization Server Metadata or OpenID Provider Configuration.

## 6. client_secret_basic

With `client_secret_basic`, the client sends `client_id` and `client_secret` via HTTP Basic Authentication in the `Authorization` header. Under OAuth 2.0, the two values are encoded according to `application/x-www-form-urlencoded` rules before being concatenated and Base64-encoded for HTTP Basic.

Illustrative example:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic BASE64_ENCODED_CLIENT_CREDENTIALS

grant_type=authorization_code&
code=AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
code_verifier=PKCE_VERIFIER
~~~

The `Authorization` header contains Base64-encoded credentials, not cryptographically encrypted data. Anyone who obtains the header can recover the client ID and secret. Therefore:

- Only send over HTTPS with server certificate verification.
- Do not write the `Authorization` header to access logs, traces, error reports, or analytics.
- Do not place the secret in a URL or query string.
- Use a separate secret per client registration and per environment.
- Maintain a secret rotation and revocation process.
- Do not reuse the same secret across development, staging, and production.

`client_secret_basic` is a common method, but static secrets can leak through configuration, logs, container images, or deployment pipelines. For systems with stricter requirements, consider `private_key_jwt` or mTLS.

## 7. client_secret_post and its limitations

`client_secret_post` sends `client_id` and `client_secret` in the `application/x-www-form-urlencoded` body:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
client_id=service-client&
client_secret=CLIENT_SECRET
~~~

This method may be necessary when a provider or legacy integration system requires it, but it should not be chosen by default if `client_secret_basic` or a stronger method is supported. The request body can also be logged or captured by proxies or monitoring tools if misconfigured.

If `client_secret_post` must be used:

- Ensure requests are sent only over HTTPS.
- Disable logging or redact the `client_secret` field.
- Do not send the secret in the URL.
- Do not share a secret across multiple applications.
- Restrict the permissions and validity lifetime of the credential.
- Plan to migrate to a more suitable method when possible.

Do not send the same client credential in both the Basic header and the body at the same time. The client and server must agree on one registered method to avoid ambiguous handling.

## 8. private_key_jwt

With `private_key_jwt`, the client creates a JWT assertion and signs it with its private key. The authorization server uses the registered public key or certificate to verify the signature. The client does not send the private key over the network.

An assertion typically includes the following claims:

| Claim | Role |
|---|---|
| iss | Client identifier; usually client_id |
| sub | Identifier of the authenticating client; usually client_id |
| aud | Authorization server or token endpoint specified in the contract |
| jti | Unique assertion ID for replay prevention |
| exp | Short expiration timestamp |
| iat | Issued-at timestamp |

Illustrative payload example:

~~~json
{
  "iss": "service-client",
  "sub": "service-client",
  "aud": "https://identity.example.com/oauth2/token",
  "jti": "unique-random-assertion-id",
  "iat": 1800000000,
  "exp": 1800000060
}
~~~

Request sending the assertion:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
client_id=service-client&
client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer&
client_assertion=SIGNED_JWT_ASSERTION
~~~

Important principles:

- Only use signing algorithms permitted by both parties; reject insecure or unconfigured algorithms.
- The private key must reside in a secret manager, HSM, or appropriate key-protection system.
- The assertion should have a short lifetime and a unique `jti`.
- The authorization server should have an assertion replay detection mechanism within the validity window.
- Validate `audience` against the exact agreed endpoint or AS identifier.
- Manage key rotation, key IDs, and when old public keys stop being trusted.
- Avoid using the same key for all clients when separation is possible.

`private_key_jwt` is client authentication via JWT signature. It is neither an ID token nor an access token. The assertion is used solely to prove the client at the token endpoint; do not send this assertion to a resource server.

## 9. Mutual TLS client authentication

Mutual TLS (mTLS) requires both the server and the client to present certificates during the TLS handshake. The server verifies the client certificate against the configured trust store, PKI, or registration rules. In OAuth, mTLS can be used as a client authentication method at the token endpoint.

mTLS suits backends or workloads capable of managing certificates and private keys. It can provide proof of key possession bound to the TLS connection, but it requires disciplined PKI operations.

Components that must be managed:

- Provisioning certificates for each client or workload.
- Verifying the certificate chain, validity period, issuer, and revocation status according to policy.
- Storing private keys in an appropriate protected area.
- Rotating certificates before expiration.
- Revoking certificates when a client is compromised or decommissioned.
- Configuring proxies/load balancers to forward certificate information securely if TLS terminates at an intermediary layer.
- Never trusting headers self-submitted by clients to declare certificate identity unless the proxy has authenticated and overwritten those headers.

If the authorization server supports OAuth mTLS certificate-bound access tokens, the access token can be bound to the client certificate. The resource server then requires the client to prove possession of the corresponding certificate when using the token. This is a sender-constrained token mechanism, reducing the ability to use a token stolen from another client.

## 10. Distinguishing client authentication from sender-constrained tokens

Client authentication identifies the client when calling the token endpoint. A sender-constrained token binds an issued token to proof of possession of a key or certificate when calling a resource server.

These two concepts are related but not identical:

| Mechanism | Timing | Goal |
|---|---|---|
| client_secret_basic | Token endpoint | Authenticate a confidential client using a secret |
| private_key_jwt | Token endpoint | Authenticate a client using a signed JWT assertion |
| mTLS client authentication | TLS/token endpoint | Authenticate a client using a certificate |
| mTLS certificate-bound token | When calling resource server | Bind an access token to a certificate |
| DPoP | Token endpoint and resource requests per profile | Prove private key possession per request |
| PKCE | Authorization code exchange | Bind the code to the client transaction |

DPoP is an application-layer proof-of-possession mechanism; it does not by default replace registered client authentication for a confidential client. A public client may use DPoP under a supported profile, while the authorization server still enforces client authentication rules appropriate to the client type.

## 11. Client authentication in the Client Credentials Grant

In the Client Credentials Grant, the client requests an access token to represent the workload or application itself, with no end user involved in the grant. Because this grant relies on client identity, the authorization server typically requires client authentication.

Example:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_ENCODED_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=inventory.read%20inventory.update
~~~

The authorization server authenticates the client, checks the permissions granted to the client and resource policies, and then returns an access token with the appropriate scope/audience. Do not issue an ID token merely because the client authenticated; the Client Credentials Grant is not an OIDC user authentication flow.

The client must not request scopes beyond its registered permissions. The resource server still has to verify the access token and access policy. Client authentication only answers "which workload is calling the token endpoint"; scope and authorization policy answer "what the workload is allowed to do."

## 12. Client authentication when refreshing tokens

When a confidential client uses a refresh token to obtain a new access token, the authorization server may require the client to re-authenticate at the token endpoint using its registered method. This helps bind the refresh request to the right client registration.

Example:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_ENCODED_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=REFRESH_TOKEN
~~~

The authorization server verifies client authentication, confirms the refresh token is still valid, belongs to the right client, has not been revoked, and satisfies relevant policies. For a public client, there is no client secret; the authorization server relies on appropriate constraints such as refresh token rotation, sender constraints, or other profile-specific measures.

Do not share refresh tokens across client registrations. If a client's configuration changes or credentials are revoked, subsequent refresh requests must be handled according to policy. Clients should handle `invalid_client` and `invalid_grant` errors separately to avoid infinite retry loops.

## 13. Public clients and the `none` method

Public clients cannot protect a static `client_secret` from users who own the device or browser. Therefore, a client registration can use `token_endpoint_auth_method=none`, meaning there is no client authentication with a secret or key at the token endpoint.

This does not mean the token endpoint skips all checks. With the Authorization Code Flow, a public client still must:

- Send the `client_id` matching the registration.
- Use a registered `redirect_uri`.
- Send a `code_verifier` matching the `code_challenge`.
- Exchange an unused, unexpired authorization code.
- Verify `state` at the callback and `nonce` in the ID token if using OIDC.
- Comply with granted scopes, audience, and policies.

Do not embed `client_secret` into JavaScript, mobile binaries, desktop installers, or configuration files distributed to users and treat it as secret. If an application genuinely needs to keep a credential secret, place that operation in a trusted backend and design a server-side component as a confidential client.

## 14. Obtaining supported methods from metadata and client registration

Authorization Server Metadata (RFC 8414) and OpenID Provider Configuration can publish supported client authentication methods via `token_endpoint_auth_methods_supported`. Clients should use metadata from a trusted issuer, cross-check against registration configuration, and never infer the method solely from endpoint names.

Illustrative metadata example:

~~~json
{
  "issuer": "https://identity.example.com",
  "token_endpoint": "https://identity.example.com/oauth2/token",
  "token_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "private_key_jwt",
    "tls_client_auth",
    "none"
  ]
}
~~~

Metadata describes the general capabilities of the authorization server; it does not by itself prove that a specific client is permitted to use every method. A client registration may be configured with one specific method and related parameters. If metadata does not publish this field, the client must follow provider documentation and administered configuration rather than guessing.

## 15. Managing secrets, keys, and certificates

Client authentication is only as strong as how credentials are protected and operated. Credentials can be secrets, private keys, or certificates; each type has distinct risks and lifecycle processes.

### For client secrets

- Generate sufficiently strong secrets; do not hand-craft them from application or environment names.
- Store them in a secret manager or access-controlled secret vault.
- Never commit them to source control, container images, logs, or public configuration files.
- Separate secrets by environment and by client.
- Implement rotation with a controlled transition window.
- Revoke old secrets after confirming clients are using the new credential.
- Monitor for unusual secret usage or requests from unexpected sources.

### For private keys

- Generate keys inside an HSM, KMS, or appropriate protected boundary if possible.
- Restrict signing permissions per workload.
- Do not export private keys if the architecture allows signing directly inside the HSM/KMS.
- Manage public keys, key IDs, algorithms, and trust lifetimes.
- Maintain an emergency procedure for suspected key compromise.
- Rotate keys without disrupting transitioning clients.

### For certificates

- Track expiration dates and renewal cycles.
- Maintain a certificate inventory by client and environment.
- Verify certificate chains and revocation status.
- Test rotation before old certificates expire.
- Synchronize trust configurations across proxies, the authorization server, and clients.

## 16. Credential rotation and revocation

Client credentials need a clear lifecycle: provisioning, distribution, usage, rotation, revocation, and auditing. Do not wait until a secret or certificate is leaked to design a replacement process.

A secure rotation process typically includes:

1. Creating a new credential for the same client registration or a replacement registration per policy.
2. Updating the client's secret manager, key store, or certificate store.
3. Testing token requests using the new credential in a test environment.
4. Rolling out the client in stages if multiple instances exist.
5. Monitoring `invalid_client` errors and confirming instances have switched over.
6. Revoking the old credential.
7. Recording the timestamp, operator, and outcome.

If a credential is suspected of being compromised, revoke it immediately following the incident response process. Then evaluate tokens/grants issued from that client, revoke refresh tokens or grants where appropriate, disable compromised workloads, and review anomalous requests. Changing a client secret does not automatically invalidate all previously issued access tokens; a separate token revocation and resource server enforcement strategy is required.

## 17. Handling client authentication errors

The token endpoint can return errors when client authentication fails. Clients need to handle errors clearly without exposing credentials or creating retry loops.

| Error | Common causes | Handling approach |
|---|---|---|
| invalid_client | Wrong client ID/secret, invalid assertion, untrusted certificate, or method mismatch | Check registration, credential, audience, key/certificate, and auth method |
| invalid_grant | Authorization code/refresh token expired, already used, belongs to another client, or grant no longer valid | Re-initiate the flow or require sign-in per policy |
| invalid_request | Missing parameters, malformed request, or invalid combination of methods | Verify request against the specification |
| unauthorized_client | Client is not permitted to use the requested grant or response type | Check grant configuration and policy |
| unsupported_grant_type | Authorization server does not support the submitted grant | Use a grant supported by the provider |

Do not log `client_secret`, full assertions, private keys, access tokens, or refresh tokens when investigating errors. You may log `client_id`, correlation ID, error code, timestamp, and non-sensitive configuration details. Do not automatically try every authentication method until one succeeds; ambiguous fallback can mask configuration errors or widen the attack surface.

## 18. Applying by application type

### Web backend

A web backend is a typical confidential client because credentials can be stored on the server. It can use `client_secret_basic`, `private_key_jwt`, or mTLS depending on policy. Secrets/keys must not be sent down to the browser. The backend uses Authorization Code Flow, PKCE, and authenticates the client at the token endpoint when required by registration.

### SPA

An SPA running in the browser is a public client. Do not embed `client_secret` or a static private key into the bundle. Use Authorization Code + PKCE; if access/refresh tokens need stronger protection, consider a BFF to move credential and token management to the server.

### Mobile and desktop

Applications distributed to users are typically public clients. Use the system browser, Authorization Code + PKCE, and registered redirect URIs/app links. Do not treat a secret packaged in the binary as a shared secret. Secure storage can protect per-device tokens, but it does not turn a static secret distributed to all devices into a confidential credential.

### Service-to-service and workloads

Backend workloads are typically confidential clients. They can use `private_key_jwt` or mTLS to reduce reliance on static secrets. Grant least-privilege scopes, specific audiences, appropriate token lifetimes, and separate credentials per workload. Do not share one client credential across unrelated services.

## 19. End-to-end example: inventory service calling the token endpoint

An inventory service needs to call the inventory management API. The organization registers the workload as a confidential client and selects `private_key_jwt`. The workload's public key is registered with the authorization server; the private key resides in KMS.

When an access token is needed, the workload creates a short-lived assertion with `iss` and `sub` set to `client_id`, `aud` pointing to the token endpoint per the contract, a unique `jti`, `iat`, and a short `exp`. The workload signs the assertion in KMS and sends a token request with `grant_type=client_credentials`, scope `inventory.read`, and the assertion.

The authorization server verifies the signature, issuer/client registration, audience, lifetime, `jti`, and policy. If valid, the server issues an access token scoped by audience and permissions. The workload uses the access token to call the resource server; the API verifies the token and checks the `inventory.read` permission.

If the private key shows signs of compromise, an administrator revokes the corresponding public key from the client registration, deploys a new key, and evaluates related tokens/grants. Rotating the key does not automatically guarantee that all old access tokens become invalid; the resource server and authorization server need to enforce separate revocation policies.

## 20. Client authentication design checklist

Before deploying token endpoint authentication, verify:

- [ ] The client is properly classified as confidential or public.
- [ ] The Client ID is treated as a public identifier, not a secret.
- [ ] The authentication method matches the client registration exactly.
- [ ] No static secrets or private keys are embedded in SPA/mobile/desktop binaries.
- [ ] Confidential clients use an appropriate method such as `client_secret_basic`, `private_key_jwt`, or mTLS.
- [ ] Public clients use Authorization Code + PKCE and do not pretend to authenticate with a shared secret.
- [ ] PKCE is not treated as a replacement for client authentication.
- [ ] Client secrets, private keys, and certificates are stored in appropriate protected locations.
- [ ] Token requests are sent only over HTTPS and do not leak credentials in URLs or logs.
- [ ] JWT assertions have `iss`, `sub`, `aud`, `exp`, `iat`, and `jti` matching the contract, with replay protection.
- [ ] Certificates and keys have inventory, rotation, revocation, and monitoring.
- [ ] Provider metadata and documentation are used to determine supported methods; specific registrations are still checked separately.
- [ ] Client authentication is clearly distinguished from user authentication, scopes, and API authorization.
- [ ] `invalid_client`, `invalid_grant`, and configuration errors are handled without infinite retries or logging secrets.
- [ ] Rotation, credential compromise, key/certificate expiration, and multi-instance deployments are tested.

## 21. Key takeaways

- Client authentication proves the application's identity at the token endpoint; it does not prove user identity.
- `client_id` is a public identifier; `client_secret` is a secret credential of a confidential client.
- Public clients cannot safely hold static secrets; do not embed secrets in SPAs, mobile apps, or desktop apps.
- `client_secret_basic`, `client_secret_post`, `private_key_jwt`, and mTLS are distinct methods that must be explicitly registered and supported.
- `private_key_jwt` uses an assertion signed by the client; the private key is not sent over the network, and the assertion requires an audience, short lifetime, and anti-replay `jti`.
- mTLS can authenticate the client at the token endpoint and, if certificate-bound tokens are implemented, bind the access token to the certificate.
- PKCE protects the authorization code; it complements rather than replaces client authentication.
- DPoP and sender-constrained tokens protect token usage via proof-of-possession; they do not by default replace registered client authentication methods.
- Client Credentials Grant represents a workload, not a user login.
- Rotating or revoking a client credential does not automatically invalidate all previously issued access tokens; coordinate token revocation and resource server policies.

When designing client authentication, identify the client type, which credentials can be protected, which methods the token endpoint supports, and how credentials are rotated or revoked. Clearly separating client identity, user identity, PKCE, and API permissions ensures OAuth 2.0/OIDC flows maintain well-defined trust boundaries across web, mobile, and services.

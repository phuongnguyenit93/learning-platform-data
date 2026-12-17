# Refresh Tokens Bound to Client or Sender Key

A refresh token is a credential sent by a client to the token endpoint to request a new access token when the current access token expires or is about to expire. Because refresh tokens generally have a longer lifecycle and can mint multiple access tokens, protecting them is even more critical than protecting a single short-lived access token.

OAuth 2.0 binds a refresh token to the client to which the authorization server issued it. When receiving a refresh request, the server must determine which client and grant the token belongs to, and verify the client via the appropriate method. However, binding a token to a client registration does not necessarily prove the process sending the request is the legitimate application: public clients lack a confidential client secret, and a client ID can be publicly known.

To reduce the risk of a stolen refresh token being reused, the authorization server can bind the token to a key that the client must prove it possesses. This is called a **sender-constrained refresh token**. Two common mechanisms are DPoP and mutual TLS (mTLS). When a token is copied without the corresponding private key or certificate, using the token will fail.

Within the SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC module, this lesson clarifies three layers: which client a refresh token is issued to, how the client proves its right to use the token, and how the authorization server detects replay. These concepts apply to web backends, SPAs, mobile apps, and services, independent of Java or Spring Security.

## Binding Refresh Tokens to a Client

When issuing a refresh token, the authorization server stores the association between the token and the client registration that initiated the grant. This association typically includes the client ID, the grant/authorization approved by the user or policy, scope, resource/audience, and token status. The exact storage structure is internal to the authorization server.

When a client sends a refresh request:

- A confidential client must authenticate using its registered method, such as client_secret_basic, private_key_jwt, or mTLS.
- A public client cannot rely on a shared client secret embedded in the application. The request must identify the client ID per the authorization server's rules; client ID is merely an identifier, not authentication proof.
- The authorization server verifies whether the refresh token was issued to that client, whether it is still active, and whether it belongs to a valid grant.
- The server must never allow one client to use a refresh token issued to a different client registration.

Example: mobile app A and desktop app B are both public clients. If a refresh token is issued to A, submitting that token with B's client_id must be rejected. Knowing A's client_id does not by itself prove B is A.

Client binding prevents tokens from being arbitrarily transferred between client registrations. Yet if an attacker steals a token and spoofs a request under the same client ID of a public client, client ID alone cannot prevent usage. Thus, for public clients, additional safeguards like refresh token rotation or sender constraints are needed per OAuth 2.0 Security Best Current Practice.

## How Does Client Binding Differ from Sender Constraints?

The two mechanisms answer different questions:

| Mechanism | Question Answered | How It Is Controlled |
|---|---|---|
| Client binding | Which client registration was the refresh token issued to? | Authorization server stores which client ID/grant owns the token and checks the client on refresh |
| Sender constraint | Does the party sending the refresh request hold the key/certificate bound to the token? | Client creates a proof with its private key or presents the matching certificate; server verifies the proof |
| Refresh token rotation | Has the old token already been used and is it being replayed? | Each refresh issues a replacement token and invalidates the old token; reuse can trigger revoking the whole token family |

Client binding is the foundation of refresh token validation. Sender constraints add proof of key possession. Rotation limits the ability of a copied token to remain usable after the original token has been exchanged. These measures can be combined based on authorization server capabilities.

## Client-Bound Refresh Requests

A basic refresh request uses grant_type=refresh_token:

~~~http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

grant_type=refresh_token&
refresh_token=<current-refresh-token>
~~~

This example shows a confidential client using client authentication via HTTP Basic. For public clients, the request omits a client secret; it must identify the client per applicable rules and use appropriate additional refresh token protections. Clients must never send refresh tokens via URLs, query strings, or to resource servers.

At a minimum, the authorization server must verify:

1. The refresh token exists, has not expired, and has not been revoked.
2. The token was issued to the client requesting the refresh.
3. Client authentication is valid if the client is a confidential client.
4. The grant remains active and has not been revoked by the user, administrator, or policy.
5. Requested scopes and resources fall within the granted scope; the refresh request does not expand permissions.
6. Additional conditions such as rotation, sender constraints, tenant, account status, and risk checks all pass.

If verification fails, the token endpoint typically returns errors such as invalid_grant or invalid_client depending on cause and policy. Clients should not retry infinitely or swap client IDs/credentials to bypass errors.

## Sender-Constrained Refresh Tokens

With a standard bearer refresh token, any party holding the token can attempt to use it at the token endpoint, provided it passes applicable client/grant checks. Sender constraints bind the refresh token to a key or certificate. On every use, the client must prove possession of the matching cryptographic material.

General model:

1. The client generates or is provisioned a key pair, keeping the private key in an appropriate protected location.
2. During token issuance, the authorization server records the public key or thumbprint/certificate bound to the refresh token.
3. On refresh, the client sends the token along with a proof or performs TLS client authentication using the agreed mechanism.
4. The authorization server verifies the proof/certificate and checks that it matches the stored binding.
5. If the token is copied without the corresponding key/certificate, the server rejects the request.

Sender constraints reduce the value of an isolated stolen token. They do not protect when both the client process and private key are compromised, when keys are exported and stolen, or when an attacker controls the legitimate app to request proofs on their behalf.

## Binding with DPoP

DPoP (Demonstrating Proof of Possession) is an application-layer mechanism using digital signatures to prove a client holds the private key matching the public key declared in the proof. DPoP can bind access tokens and refresh tokens to a client's key if supported by the authorization server.

When using DPoP:

- The client generates a key pair; the private key is kept in the most secure storage supported by the platform.
- The client sends a DPoP proof in the HTTP `DPoP` header when calling the token endpoint.
- The proof is a JWT signed with the private key containing fields such as the HTTP method (htm), target URL (htu), creation timestamp (iat), unique identifier (jti), and the public key in the header.
- The authorization server verifies the signature, timestamp, method, URL, nonce if required, and replay protections.
- When a refresh token is key-bound, the server checks that the proof uses that exact key before issuing a new token.

High-level header example:

~~~http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
DPoP: <signed-dpop-proof-jwt>

grant_type=refresh_token&
refresh_token=<dpop-bound-refresh-token>
~~~

A DPoP proof is not a refresh token and does not replace a refresh token. The proof demonstrates key possession for the current request; the refresh token identifies the grant the client wants to continue using. The authorization server must support DPoP and record the key binding when issuing the refresh token. Merely adding a DPoP header to a request does not retroactively turn an old bearer refresh token into a sender-constrained token.

A fresh DPoP proof must be generated for every request. Do not reuse one proof JWT across multiple requests; jti and iat help the server detect replayed proofs. The authorization server may use nonces to strengthen replay resistance. When a refresh token is key-bound, the client must retain the exact private key across refreshes; losing the key can make the token unusable.

## Binding with Mutual TLS

mTLS uses a client certificate during the TLS handshake. The client proves possession of the private key matching a certificate trusted by or registered with the authorization server. The authorization server can bind the refresh token to that certificate and only accept refresh requests when the client presents the exact certificate.

Distinctions to keep clear:

- mTLS client authentication authenticates a confidential client at the token endpoint.
- Certificate-bound tokens bind tokens to a certificate so the resource server can also verify the client presents the matching certificate when using an access token.
- Refresh token certificate binding requires the authorization server to maintain and check that association during the refresh flow.

These three concepts can be used together, but are not synonymous. Having mTLS on the transport connection does not automatically provide sender-constrained refresh tokens if the server does not record and enforce the corresponding binding.

mTLS fits server-to-server or workload environments capable of managing certificates. Certificate lifecycles must cover issuance, renewal, rotation, revocation, and incident response. If a certificate expires or is revoked, the client must update credentials via process before refreshing further.

## DPoP vs. mTLS: Choosing by Operational Capability

| Criterion | DPoP | mTLS |
|---|---|---|
| Proof material | Private key signing a DPoP proof at the HTTP layer | Private key matching a client certificate in TLS |
| Binding scope | Can apply at token endpoint and resource requests | Tied to TLS connection and certificate-bound tokens per configuration |
| Infrastructure | No client certificate required, but requires key and proof management | Requires PKI, certificate provisioning and operations, mTLS support at endpoints |
| Best fit | Native apps, clients, or environments needing app-layer proof if OP supports it | Backends, gateways, and workloads with managed certificate infrastructure |
| Operational risks | Must protect private keys, prevent proof replay, handle nonces and clock skew | Must protect private keys/certificates, rotate, and synchronize TLS configurations |

No single option automatically suits every client. Verify which profiles the authorization server and resource servers support, which keys can be protected on each platform, and how operations handle lost or revoked keys/certificates.

## Sender Constraints and Refresh Token Rotation

Sender constraints and rotation complement each other:

- Sender constraints make an isolated stolen token difficult to use if the attacker lacks the key/certificate.
- Rotation makes each refresh token single-use under a token family model; the old token is invalidated after exchange.
- Replay detection catches reuse of an old token and can revoke the entire token family to block the attacker from using a copy.

An implementation may mandate sender constraints, rotation, or both depending on client type and OP capabilities. For public clients, OAuth 2.0 Security BCP recommends authorization servers use sender-constrained refresh tokens or refresh token rotation to detect/mitigate replay risks. Never treat a public client ID as the sole protection.

Rotation example:

1. Client sends refresh token R1 along with a proof for key K to the token endpoint.
2. Server verifies client, grant, binding K, and R1 status.
3. Server invalidates R1 and issues R2, binding R2 to the same client/grant and key K per policy.
4. Client stores R2 securely and removes R1 from active state.
5. If R1 reappears, the server detects replay of an old token and may revoke the token family.

Rotation does not replace sender constraints; sender constraints do not by themselves replace replay detection. Combining them must be supported and implemented consistently by both the authorization server and the client.

## Binding Does Not Expand Scopes or Resources

A refresh token enables obtaining new access tokens within the original grant scope. Binding to a client or sender key does not increase permissions. When refreshing:

- The client requests only previously granted scopes or a subset permitted by the authorization server.
- Resources/audiences must align with the grant and OP policy.
- Do not use one refresh token to obtain access tokens for APIs or tenants outside the grant.
- Do not transfer tokens to another client registration or share across multiple workloads.
- If new permissions are needed, the client must go through an appropriate authorization flow and consent; never tamper with caches or requests to expand scopes.

The authorization server should store the grant and enforce scope/resource checks during refresh rather than trusting client-supplied data. The resource server must still validate access tokens and enforce resource authorization; sender constraints do not replace authorization.

## Key and Token Storage by Platform

Both refresh tokens and private keys are credentials. Sender constraints are only meaningful when the private key is well protected:

| Platform | Refresh Token Storage | Sender Key Protection |
|---|---|---|
| Web backend | Server-side credential store, encrypted at rest with restricted access | Secret manager, HSM, or key service; never send private keys to browsers |
| SPA | Avoid storing long-lived refresh tokens in JavaScript environments if possible; consider BFF | If DPoP is used, keys must be managed in the browser environment within practical limits; XSS can still drive the legitimate app |
| Mobile | Keychain/Keystore or OS-provided secure storage | Prefer non-exportable keys if supported by platform and OP for DPoP; mTLS requires proper certificate management |
| Service/workload | Secret manager or controlled credential store; isolate by workload and environment | HSM, workload key service, or PKI/mTLS; restrict key usage rights per workload |

Never write refresh tokens, DPoP proofs containing transaction details, private keys, or sensitive certificate material to logs. Avoid passing tokens in URLs, shell history, crash reports, or analytics. Caches and backups must have defined retention, access controls, and deletion procedures.

## Handling Key Loss, Key Rotation, and Revocation

If a client loses the private key or certificate bound to a refresh token, it may no longer be able to prove authority to use the token. Do not bypass sender constraints or send the token without proof to keep running.

A recovery procedure should include:

1. Stopping refreshes with the unusable credential.
2. Determining whether the key/certificate was lost, expired, revoked, or suspected compromised.
3. If compromise is suspected, revoking the related refresh token/grant and investigating past usages.
4. Requiring the user or administrator to perform a new authorization flow per policy.
5. Registering or generating a new key and establishing a new sender binding if supported by the OP.
6. Deleting old credentials from caches and storage; revoking old certificates/keys per procedure.

During planned key rotation, coordinate between the client and authorization server to avoid a window where tokens cannot refresh. Some systems allow migrating bindings or issuing new tokens in one transaction; others require a new authorization flow. Behavior depends on the provider and supported profile.

Revoking a refresh token prevents using that token to request new access tokens. Already issued access tokens may remain valid until expiration unless the resource server implements status checks or immediate revocation. Therefore, key/token incidents must be addressed at both the authorization server and resource servers proportional to risk.

## Example: Mobile App Using a DPoP-Bound Refresh Token

A mobile app signs a user in via Authorization Code Flow with PKCE. The authorization server supports DPoP and allows binding refresh tokens to the device's public key:

1. The app generates a DPoP key pair in OS-protected storage if possible; the private key is non-exportable.
2. The app sends a DPoP proof in the token request when exchanging the authorization code. The OP verifies the proof and enforces sender constraint policy.
3. The OP issues an access token and refresh token, while storing the binding between the refresh token and the public key/thumbprint.
4. When the access token nears expiration, the app sends the refresh token to the token endpoint along with a fresh DPoP proof signed by the matching private key.
5. The OP validates the refresh token, grant, client, proof, timestamp, method, URL, and nonce if applicable.
6. If all checks pass, the OP issues a new access token and may issue a replacement refresh token per rotation policy.
7. If an attacker copies only the refresh token without the private key, their refresh request is rejected.
8. If the device is lost or the key is suspected compromised, the user/administrator revokes the grant; the app deletes old tokens and keys per procedure.

This example does not mean DPoP protects a fully compromised device. If an attacker can control the legitimate app or invoke APIs that sign proofs using the on-device key, sender constraints may not prevent that action. Combine device protection, session controls, scope limits, anomaly detection, and revocation.

## Mistakes to Avoid

- Assuming client ID is a secret or by itself proves a public client is sending the request.
- Confusing client binding with sender constraints; the two mechanisms serve different purposes.
- Thinking adding a DPoP header to a refresh request automatically binds a previously issued bearer refresh token.
- Reusing a DPoP proof across multiple requests or skipping iat, jti, htm, htu, and nonce checks when required by the OP.
- Assuming transport mTLS means refresh tokens are certificate-bound.
- Storing private keys or refresh tokens in logs, source code, or uncontrolled storage.
- Sharing refresh tokens across multiple clients, tenants, or workloads.
- Skipping rotation/replay detection for public clients when required by security policy.
- Expanding scopes/resources in a refresh request.
- Dropping proofs or downgrading to bearer refresh tokens when a key is lost.
- Assuming revoking a refresh token immediately invalidates all already issued access tokens.

## Self-Check

1. Which client registration is a refresh token bound to, and how does the authorization server verify that relationship?
2. Why is client ID insufficient to protect a public client's refresh token?
3. How do client binding, sender constraints, and refresh token rotation solve different problems?
4. What does a DPoP proof demonstrate in a refresh request? Which fields bind the proof to a specific request?
5. How does mTLS client authentication differ from certificate-bound tokens and refresh-token certificate binding?
6. Why do sender constraints fail to protect if both the legitimate app and private key are compromised?
7. When a key is lost or suspected exposed, how should the client and authorization server respond?

Learners master this lesson when they can explain refresh token client binding, distinguish client authentication from sender constraints, describe DPoP/mTLS and rotation, and design appropriate storage, key rotation, and revocation for each client type.

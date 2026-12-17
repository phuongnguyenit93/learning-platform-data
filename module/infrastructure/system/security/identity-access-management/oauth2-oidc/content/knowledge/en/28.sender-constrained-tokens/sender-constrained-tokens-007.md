# Binding Refresh Tokens Based on Supported Mechanisms

Refresh tokens typically have longer lifetimes than access tokens and are used to request new access tokens without requiring the user to log in again. Because of their high value, a stolen refresh token can allow an attacker to maintain access across multiple token issuances. With a bearer refresh token, any party holding the token string can attempt to use it at the token endpoint.

Sender constraints reduce this risk by requiring the client to prove possession of a key or certificate bound to the refresh token. Two commonly used mechanisms are Demonstrating Proof of Possession (DPoP) and mutual TLS (mTLS), depending on the authorization server's capabilities and the client type.

**A bound refresh token can only be used when the refresh request proves possession of the corresponding key or certificate.** Sending the right refresh token string is not enough. The client, authorization server, and TLS infrastructure must work together to maintain that binding throughout the token's lifecycle.

## 1. Why Bind Refresh Tokens?

Access tokens are frequently sent to resource servers across many requests. Refresh tokens are sent to the authorization server to exchange for new access tokens. If a refresh token is stolen from memory, logs, backups, or a device, an attacker can use it to sustain a session long after the current access token expires.

Two token types can be distinguished:

- **Bearer refresh token:** the sender only needs to present the right token string. The authorization server has no cryptographic proof that the request came from the original client.
- **Sender-constrained refresh token:** the authorization server additionally requires proof of possession of the key or certificate bound to the token when it was issued or when the binding relationship was established.

Sender constraints do not eliminate every risk. If an attacker compromises both the refresh token and the private key, certificate, or environment capable of generating proofs, they can still use the token. The goal is to ensure stealing the token string alone is insufficient to hijack the session.

RFC 9700 (OAuth 2.0 Security Best Current Practice) requires authorization servers to protect public client refresh tokens with either sender constraints or refresh token rotation to detect replays. Both measures can be combined when appropriate for the system.

## 2. The Link Between Refresh Token and Sender Key

When issuing a sender-constrained refresh token, the authorization server must store the association between the token and the proof of possession. That association may be based on:

- Thumbprint of a DPoP public key.
- Thumbprint of an mTLS client certificate.
- A client or session bound to a key/certificate per policy.
- Expiration, status, issuer, and the grant to which the token belongs.

Upon receiving a refresh request, the authorization server validates the refresh token, checks the binding, and verifies the corresponding proof. If the token was bound to key A, a request proving key B must be rejected even if the refresh token string is correct.

Conceptual model:

```text
Issue refresh token
          |
          v
Store refresh token + binding key/certificate
          |
          v
Client sends refresh request
          |
          v
Verify token and proof of possession
          |
          v
Binding matches?
     /         \
    No          Yes
    |            |
  Reject      Evaluate grant,
              rotation, and policy
                  |
                  v
             Issue new token
```

Binding must be explicitly recorded in authorization server state. Never rely solely on client ID or IP address as proof of sender constraint: client IDs can be public, and IP addresses can change or be shared across NAT and proxies.

## 3. Binding with DPoP

DPoP is described in RFC 9449. It is an application-layer proof-of-possession mechanism where the client creates a DPoP proof as a JWT signed with its private key. The corresponding public key is included in the JWT header so the server can verify the signature and compute the binding.

When issuing a DPoP-bound refresh token, the authorization server binds the token to the DPoP public key thumbprint. On subsequent refreshes, the client must build proofs using the exact matching private key.

### 3.1. What Does a DPoP Proof Contain?

A DPoP proof JWT typically contains:

- Header `typ` set to `dpop+jwt`.
- Header `alg` set to an allowed asymmetric signing algorithm.
- Header `jwk` containing the public key to verify the signature.
- Claim `htm` containing the HTTP method.
- Claim `htu` containing the target URI per DPoP rules.
- Claim `iat` recording proof creation time.
- Claim `jti` as a unique identifier for anti-replay.
- Claim `nonce` if the server requires a DPoP nonce.

For requests sent to the token endpoint to use a refresh token, the proof must bind to the method and URI of the token endpoint. Because this request presents a refresh token rather than an access token, the `ath` claim is not used in the same way as in an access-token-bound proof on a resource request.

Every request requires a fresh proof with a new `jti`. Never reuse the exact same proof JWT across multiple requests.

### 3.2. Refresh Token Flow with DPoP

1. The client receives a refresh token bound by the authorization server to a DPoP public key.
2. The client keeps the private key in appropriate storage, such as a secure enclave or hardware-backed keystore if supported by the platform.
3. When refreshing, the client generates a fresh DPoP proof using the bound private key.
4. The client sends the refresh token and proof to the token endpoint.
5. The authorization server verifies the proof signature, `htm`, `htu`, `iat`, `jti`, nonce if applicable, and key thumbprint.
6. The server verifies the refresh token belongs to the right grant, client, and key.
7. If all checks pass, the server applies rotation and issuance policies for the new token.
8. Any newly issued refresh token remains bound to the key per server policy.

Abbreviated request example:

```http
POST /token HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded
DPoP: <signed-dpop-proof>

grant_type=refresh_token
&refresh_token=<url-encoded-refresh-token>
&scope=orders%3Aread
```

This example is purely structural. The client must send the parameters supported by the authorization server, use TLS, and never log refresh tokens or proofs.

### 3.3. Checking DPoP Proofs at the Token Endpoint

The authorization server must verify at least:

- Valid signature using the public key in the `jwk` header.
- Algorithm is on the allowlist; reject insecure algorithms.
- `typ` is strictly `dpop+jwt`.
- `htm` matches the request method.
- `htu` matches the token endpoint URI under RFC 9449 normalization rules.
- `iat` falls within the accepted time window.
- `jti` has not already been used within the anti-replay scope.
- `nonce` matches if the authorization server required a nonce.
- Public key thumbprint matches the binding stored for the refresh token.

The server must bound the acceptance window for proofs and record `jti` values long enough to prevent replays within that window. If the server supports DPoP nonces, nonces bind proofs to a challenge close to the request timestamp, reducing the usability of pre-collected proofs.

### 3.4. DPoP and Token Responses

When the authorization server issues a DPoP-bound sender-constrained access token, the token is bound to the matching public key and the response typically uses `token_type=DPoP`. The resource server must validate the DPoP proof on API requests and verify the token-to-key binding.

For refresh tokens, the client must retain the private key long enough to perform subsequent refreshes. If the application deletes the key while retaining the refresh token, the token may become unusable. Recovering or changing keys must follow a process supported by the authorization server; the client cannot invent a new key and keep using the old token.

## 4. Binding with Mutual TLS

mTLS uses two-way TLS authentication. Beyond the client verifying the server certificate, the client also presents its own certificate during the TLS handshake. The server validates the certificate and the client proves it holds the corresponding private key through TLS protocol operations.

The authorization server can bind a refresh token to the client certificate's thumbprint. On refresh, the request must arrive over an mTLS connection with the matching certificate. If the refresh token was bound to certificate A, a request presenting only certificate B must be rejected.

RFC 8705 defines OAuth 2.0 Mutual-TLS Client Authentication and certificate-bound access tokens. Binding refresh tokens to certificates must be supported by the authorization server and documented in deployment policy; do not assume every server supporting mTLS client authentication automatically binds refresh tokens.

### 4.1. Refresh Flow with mTLS

1. The client is issued a certificate and private key via workload or client identity provisioning.
2. The authorization server issues a refresh token and records the certificate binding per policy.
3. On refresh, the client opens a TLS connection and presents its certificate.
4. The server validates the certificate chain, validity period, revocation status, and certificate usage permissions.
5. The server compares the certificate thumbprint against the refresh token's binding.
6. The server verifies the grant, client, token state, and rotation policy.
7. If valid, the server issues new tokens per policy.

The HTTP request may look like a normal refresh request:

```http
POST /token HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token
&refresh_token=<url-encoded-refresh-token>
```

The difference is at the TLS connection: the client must present the right certificate and prove private key possession. It cannot be represented by an arbitrary header like `X-Client-Certificate` treated as mTLS. If TLS terminates at a reverse proxy, the proxy must validate the client certificate and pass verified metadata to the authorization server over a trusted internal channel; the server must strip or overwrite any externally supplied client headers.

### 4.2. Distinguishing mTLS Client Authentication from Token Binding

mTLS client authentication proves the OAuth client's identity at the token endpoint. Certificate-bound tokens bind the token to a certificate so the resource server requires the same certificate when the token is used. These two goals are related but not identical.

A shared client secret or fleet-wide certificate may authenticate an organizational client, yet fail to distinguish individual installations or devices. When protecting a public client's refresh token, certificates must be issued and managed in a way that creates proof of possession specific to each client instance. The authorization server must store and verify the exact binding, not just the client ID.

## 5. DPoP vs. mTLS: Choosing the Right Mechanism

| Criterion | DPoP | mTLS |
|---|---|---|
| Operating Layer | HTTP/application layer | TLS transport layer |
| Proof | JWT proof signed with private key | Client certificate and private key in TLS handshake |
| Binding | Thumbprint of DPoP public key | Thumbprint of client certificate |
| Infrastructure | Works across networks/proxies if proofs are preserved | Requires client certificate support along the TLS connection path |
| Key Management | DPoP private key and key lifecycle | Private key, certificate issuance, renewal, and revocation |
| Best Suited For | Mobile, desktop, browser-based public clients with suitable key storage | Workloads, services, and environments with managed certificate infrastructure |
| Operational Risks | Proof replay, clock skew, nonces, and key loss | Certificate rotation, proxy termination, and private key loss |

DPoP is often convenient when clients need to prove key possession at the HTTP layer without configuring client certificates on every connection. mTLS fits workloads or services with solid certificate and TLS management infrastructure. Both require explicit authorization server support and strict profile verification at the resource server/token endpoint.

Never choose a mechanism solely because a client library can generate proofs. Evaluate the entire path: where private keys live, rotation workflows, proxies, gateways, token endpoints, resource servers, and key-loss recovery.

## 6. Combining Sender Constraints with Refresh Token Rotation

Sender constraints and refresh token rotation address different dimensions:

- Sender constraints require proof of possession of a key or certificate.
- Rotation replaces an old refresh token with a new one after use, while enabling policy-driven detection when a replaced token is reused.

A system can combine both. For example, on each DPoP refresh, the client submits a proof with the bound key; the authorization server validates the proof, invalidates the old refresh token, and issues a new refresh token still bound to the same key. If the old token is replayed, the server detects reuse and applies token-family or grant revocation policies.

With mTLS, the new token can remain bound to the current certificate. If the certificate is rotated, the server needs a controlled rebinding process. Never automatically allow any arbitrary new certificate to use an old refresh token, as doing so undermines the sender constraint.

### 6.1. Detecting Replays

If a refresh token has been rotated yet the old token reappears, there are two possible causes:

- An attacker copied the refresh token and attempted to reuse it.
- A legitimate client retried the request because the first response was lost or the network timed out.

The authorization server cannot always distinguish these cases from the token string alone. Sender constraints provide additional evidence: does the request carry the matching key or certificate? Rotation and token-family state determine whether the token was already replaced.

Policy should:

- Reject refresh tokens that have already been replaced.
- Record reuse events per grant/token family.
- Revoke or require re-authentication based on risk level and client model.
- Prevent issuing two valid branches of refresh tokens from the same prior token.
- Define clear retry handling so legitimate clients do not accidentally break their session on a lost response.

If a client fails to receive the response after the server rotated the token, the client may not know the new refresh token. Design appropriate recovery, such as forcing re-authentication or using a server-supported idempotency mechanism. Never keep the old token alive indefinitely just to work around timeouts.

## 7. Key and Certificate Management in the Refresh Token Lifecycle

Sender constraints are effective only if the private key or certificate is well protected. The lifecycle must cover provisioning, storage, usage, rotation, recovery, and revocation.

### 7.1. Storing Private Keys

- Mobile apps should use a secure enclave or hardware-backed keystore when supported by the platform.
- Workloads should obtain keys from a key management system or protected identity agent.
- Avoid putting private keys in source code, container images, public config files, or logs.
- Restrict read and signing permissions per workload or client instance.
- Audit DPoP proof signing or certificate usage activities.
- Do not export private keys if the architecture can perform signing operations inside hardware or a keystore.

### 7.2. Rotating DPoP Keys

When a DPoP key needs rotation, a refresh token bound to the old key does not automatically migrate to the new key. The authorization server needs an authenticated process to rebind or issue new tokens after appropriate authentication/authorization.

A possible workflow:

1. The client generates a new key in secure storage.
2. The client proves possession of both the old key and the new key per a server-supported protocol or dedicated flow.
3. The authorization server validates the grant, session state, and risk policies.
4. The server updates the binding or requires the client to reauthorize.
5. The client deletes the old key only after confirming the new token and binding work.

If the old key is lost or suspected of compromise, do not allow rebinding solely via the refresh token. An attacker holding the token could abuse the key-change flow to hijack the binding. Independent proof is required, such as user re-authentication, account recovery, or workload administration procedures.

### 7.3. Rotating mTLS Certificates

Certificates can expire, be revoked, or be replaced periodically. If a refresh token is bound to the old certificate's thumbprint, the client must know whether the authorization server supports binding migration or requires reauthorization.

When using proxies or service meshes, define which component presents the certificate to the authorization server and where verification occurs. Never let a proxy use a single shared certificate for all workloads when per-workload binding is required.

## 8. Key Loss, Key Exposure, and Refresh Token Revocation

Different key-loss scenarios require different responses:

| Scenario | Action to Consider |
|---|---|
| Private key lost with no signs of exposure | The refresh token may be unusable; perform recovery or reauthorization |
| Private key suspected of exposure | Revoke the refresh token/grant and key binding; audit issued tokens |
| Certificate expired | Renew or issue a new certificate via a supported rebinding process |
| Certificate revoked | Reject refreshes using that certificate and evaluate revoking related tokens |
| Lost device | Revoke the device's session/tokens and invalidate device credentials |
| Compromised workload | Revoke workload identity, tokens, and mappings; inspect exchanged access tokens |

Revoking a refresh token does not necessarily invalidate already-issued access tokens immediately. If resource servers verify JWTs offline, access tokens may continue to be accepted until expiration unless a denylist, introspection, or other stateful mechanism exists. For sensitive operations, factor this window into incident response.

## 9. Common Implementation Pitfalls

| Mistake | Consequence | Prevention |
|---|---|---|
| Storing only the refresh token without the matching private key | Client cannot prove binding during refresh | Manage the token and key as a paired credential |
| Sending a fresh DPoP proof signed with a different key | Binding mismatch; request rejected | Use the exact bound key or follow a supported rebind flow |
| Reusing a DPoP proof | Server rejection or replay risk | Generate a fresh proof with a new `jti` per request |
| Using the wrong `htu` or `htm` | Proof does not bind to the right request | Generate the proof from the actual URI and method |
| Treating client ID as a sender constraint | Another party can learn the client ID and attempt token use | Verify proof of possession of the key/certificate |
| Assuming mTLS client authentication always equals token binding | May authenticate the organization without binding the client instance | Store and verify the refresh token's certificate thumbprint |
| Rotating certificates without a rebind plan | Legitimate clients get locked out of refresh tokens | Plan overlap and controlled binding transitions |
| Proxy trusting client-supplied certificate headers | Attackers can spoof certificate identities | Accept certificate metadata only from authenticated proxies |
| Unspecified rotation and retry rules | Legitimate clients lose sessions or create token forks | Define timeout, reuse, and token family handling |
| Revoking only the refresh token | Existing access tokens can still be used | Use short TTLs and API revocation mechanisms matched to risk |

## 10. Testing Sender-Constrained Refresh Tokens

Test the happy path, mismatched bindings, and network errors:

- Issue a refresh token bound to DPoP key A; refreshing with key A must succeed.
- Use the same refresh token with a proof signed by key B; the server must reject it.
- Send a proof with an incorrect `htm`, `htu`, or `iat`; the server must reject it.
- Replay the same DPoP proof and `jti`; the server must detect the replay within the anti-replay window.
- When the server requires a nonce, proofs missing a nonce or using a stale nonce must be rejected.
- Issue a refresh token bound to certificate A; refreshing with certificate B must be rejected.
- Test expired, revoked, or thumbprint-mismatched certificates.
- Rotate keys or certificates; confirm only supported rebind workflows change the binding.
- Simulate a lost response after rotation commits; verify the client cannot spawn uncontrolled refresh token branches.
- Revoke the refresh token and check issued access tokens per resource server policy.
- Inspect logs, proxies, traces, and crash dumps to verify refresh tokens, private keys, and sensitive proofs never leak.
- Test clock drift and clock skew so valid DPoP proofs are not unexpectedly rejected.

Metrics to monitor include refresh requests by binding mechanism, invalid proof rate, binding mismatch rate, DPoP replays, certificate errors, refresh token reuse events, rebind counts, refresh success rate, and revocation propagation latency. Logs should record only correlation IDs, client, issuer, high-level reason, and status—never tokens or private keys.

## 11. Key Principles to Remember

- Refresh tokens carry high value because they mint new access tokens; protect them more strongly than short-lived access tokens.
- Sender constraints require clients to prove possession of the key or certificate bound to the refresh token.
- DPoP uses HTTP-layer JWT proofs; refresh requests need a fresh proof, matching method/URI, and the exact bound key.
- mTLS uses client certificates in TLS; binding refresh tokens to certificates must be explicitly supported by the authorization server.
- Client authentication and sender constraints are related but not synonymous.
- Sender constraints can be paired with refresh token rotation to reduce replay risk and detect reuse of old tokens.
- Key/certificate loss or rotation requires a rebind or reauthorization workflow; never allow rebinding using only the existing refresh token.
- Revoking a refresh token does not guarantee immediate rejection of already-issued access tokens; account for TTL, introspection, denylists, and session state.
- Protect keys, tokens, proxies, and logs throughout the lifecycle; test mismatched bindings, replays, timeouts, and recovery.

A solid design must clearly establish which key or certificate each refresh token is bound to, how refresh requests verify possession, and what happens when credentials are lost, exposed, or rotated.

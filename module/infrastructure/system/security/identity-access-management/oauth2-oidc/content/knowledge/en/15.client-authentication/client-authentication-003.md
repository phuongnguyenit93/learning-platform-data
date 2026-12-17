# Private_key_jwt and client assertions

## 1. Objectives and scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module distinguishes OAuth 2.0 used for authorization from OpenID Connect (OIDC) used for authentication, and then explores authorization codes, PKCE, scopes, access tokens, ID tokens, token verification, session management, consent, refresh, revocation, and attack defenses in web, mobile, and service applications.

This lesson explains how an OAuth client proves its identity to an authorization server using the **private_key_jwt** method. The client creates a JWT assertion, signs it with a private key controlled by the client, and sends the assertion to the token endpoint. The authorization server uses the public key registered for the client to verify the signature and validate required claims.

This method is typically suited for confidential clients capable of protecting signing keys, such as an application backend or a workload running in a controlled environment. A private key hardcoded into an SPA or mobile binary does not become secret simply because it is called a private key. A public client does not gain a trustworthy shared key store merely by packaging a key inside the app.

After this lesson, learners can:

- Explain client authentication and its role in OAuth 2.0/OIDC.
- Describe `private_key_jwt` and the structure of a client assertion.
- Identify the meaning of `iss`, `sub`, `aud`, `exp`, `iat`, and `jti`.
- Distinguish a client assertion from a JWT bearer authorization grant.
- Design signature, audience, lifetime, and anti-replay checks.
- Manage public keys, JWKS, `kid`, and signing key lifecycles.
- Recognize mistakes such as using the wrong audience, accepting arbitrary algorithms, reusing assertions, or leaking private keys.

The scope covers general protocol and security architecture; it does not depend on Java, Spring Security, or any specific framework.

## 2. What is client authentication?

OAuth 2.0 distinguishes the client from the resource owner. The client is the application requesting that the authorization server issue tokens to access resources. When a client needs to prove its own identity, it performs **client authentication** according to its registered method.

Client authentication is not user authentication:

- **User authentication:** verifies who the user is, usually taking place at the authorization endpoint or OpenID Provider.
- **Client authentication:** verifies which application is sending the request to the authorization server.
- **Authorization:** determines what the client or user is permitted to do with resources.

For example, a backend exchanges an authorization code for a token. The authorization code is bound to a user's authorization grant; client authentication proves which backend is performing the code exchange. The two checks serve different purposes and do not replace each other.

Client authentication usually takes place at the token endpoint, depending on the grant and authorization server policy. Common methods include:

| Method | How the client proves identity | Key considerations |
|---|---|---|
| client_secret_basic | Sends client ID and client secret via HTTP Basic over TLS | Shared secret must be protected and rotated |
| client_secret_post | Sends client ID and secret in the form body | Easy to leak via logs/body capture; usually avoided if a more suitable method exists |
| client_secret_jwt | Signs a client assertion using a shared symmetric secret | Both sides must protect the shared secret; algorithms and key usage must be restricted |
| private_key_jwt | Signs a client assertion with a private key; server verifies using registered public key | No need to transmit the private key; signing keys must be protected and managed |
| tls_client_auth / self_signed_tls_client_auth | Authenticates the client using a configured TLS certificate | Requires certificate management and client binding |
| none | Client does not authenticate via secret/key at the token endpoint | Typically used for public clients; must rely on appropriate measures such as PKCE and exact redirect URIs |

The authorization server and client must agree on the method through client registration or trust configuration. A client must not arbitrarily switch methods merely by sending a different parameter in a request.

## 3. How does `private_key_jwt` work?

`private_key_jwt` is a client authentication method in which the client constructs a JWT assertion and signs it with a private key. The authorization server holds the corresponding public key that was registered or fetched from a trusted JWKS URI of the client.

General workflow:

1. During client registration, the client provides a public key or JWKS URI following an authorization-server-approved process.
2. The authorization server stores the association between the client ID and the allowed set of public keys/key attributes.
3. When authenticating at the token endpoint, the client builds a JWT assertion containing claims that identify the client and bind the assertion to the authorization server.
4. The client signs the JWT with the corresponding private key.
5. The client sends the assertion in the token request along with the client ID and `client_assertion_type`.
6. The authorization server looks up the registered public key for the client, verifies the signature, and validates claims, lifetime, audience, and replay.
7. If all checks pass, the authorization server proceeds to process the grant request; otherwise, it rejects the request.

Flow diagram:

    Client backend                    Authorization server
         |                                      |
         |-- Build JWT assertion                |
         |   iss = client_id                    |
         |   sub = client_id                    |
         |   aud = token endpoint               |
         |   exp, iat, jti                      |
         |                                      |
         |-- Sign with private key              |
         |                                      |
         |-- POST /token ---------------------->|
         |   client_id                          |
         |   client_assertion_type              |
         |   client_assertion                   |
         |                                      |
         |                         Fetch registered public key
         |                         Verify signature and claims
         |                         Check replay and lifetime
         |                                      |
         |<-- Token response or error ----------|

The private key is never sent in the token request. The authorization server only needs the registered public key to verify the signature. The client proving possession of the corresponding private key serves as client authentication proof under this method.

## 4. What is a client assertion?

A client assertion is a JWT used as proof of client authentication in a token request. In `private_key_jwt`, the assertion is signed with the client's private key. The OAuth 2.0 JWT Profile (RFC 7523) specifies how JWTs are used for client authentication; OIDC Core also describes `private_key_jwt` in the Client Authentication section.

A client assertion is not an ID token, access token, or authorization code:

- An ID token is an assertion about user authentication results, intended for the OIDC client.
- An access token is a credential intended for a resource server.
- An authorization code is a single-use code exchanged for tokens.
- A client assertion proves which client is sending the request to the authorization server.

The assertion should have a short lifetime, an exact audience, and a unique identifier to limit replay potential. Generate a fresh assertion for each token request rather than reusing one JWT across multiple transactions.

## 5. Claims in a client assertion

Commonly used claims per profile:

| Claim | Meaning | Processing rules |
|---|---|---|
| iss | Issuer of the assertion | For client authentication, usually `client_id` |
| sub | Subject of the assertion | Must identify the exact client; usually equals `client_id` |
| aud | Audience of the assertion | Must match the audience required by the authorization server, usually the token endpoint URL |
| exp | Expiration timestamp of the assertion | Must be in the future with a short lifetime |
| iat | Issued-at timestamp of the assertion | Supports freshness validation if required by profile/policy |
| jti | Unique JWT ID | Should be unique per assertion; the server may store it for replay prevention |
| nbf | Not valid before this timestamp | Use only when needed and handle with bounded clock skew |

### 5.1. iss and sub

In client authentication, `iss` and `sub` usually both carry `client_id`. They identify which client is asserting identity. The authorization server must match them against the client registration; do not accept a client assertion with an arbitrary subject.

Do not read `client_id` from an unverified claim to implicitly trust the assertion. The server identifies the client record from the request/configuration, then verifies that `iss` and `sub` in the assertion match that client's rules.

### 5.2. aud

Audience binds the assertion to its intended recipient. In OIDC `private_key_jwt`, `audience` is typically the token endpoint URL. Some profiles or implementations may specify `audience` as another authorization server identifier; the client must follow the exact metadata and contract of the server.

Do not guess the audience, do not use the issuer URL instead of the token endpoint URL if the server requires the token endpoint, and do not accept any audience merely because the signature is valid. Compare the audience according to profile rules, including string or array forms if supported.

### 5.3. exp and iat

`exp` limits the window during which the assertion is accepted. The assertion should live just long enough to complete the request, rather than acting as a long-lived credential. `iat` helps the server evaluate whether the assertion is fresh.

The server must enforce a small, bounded clock skew and keep clocks synchronized. Do not accept expired assertions merely because client and server clocks differ significantly; operate NTP or an appropriate time synchronization mechanism.

### 5.4. jti and anti-replay

`jti` is the unique identifier of the JWT. The authorization server can track used `jti` values during the assertion's validity window. If the same `jti` is received again within the replay-prevention window, the server rejects the request.

Merely adding `jti` to the JWT without the server checking or storing state does not achieve replay prevention. Requirements:

- The client generates a random, non-reused `jti`.
- The server checks that `jti` has not appeared within the issuer/client scope and time window.
- Checking and recording `jti` must be atomic to prevent two concurrent requests from both being accepted.
- Replay-prevention records are retained at least until the assertion is guaranteed to have expired, accounting for clock skew.

## 6. Client assertion example

The following header and payload examples illustrate structure only. Timestamps, client ID, audience, algorithm, and key ID must be replaced with real registered configuration values.

Header:

    {
      "alg": "PS256",
      "kid": "client-signing-key-2026-01"
    }

Payload:

    {
      "iss": "orders-backend",
      "sub": "orders-backend",
      "aud": "https://as.example.com/oauth2/token",
      "iat": 1796382000,
      "exp": 1796382060,
      "jti": "unique-random-assertion-id"
    }

The client signs the header and payload with a securely managed private key. The complete JWT takes the form of three Base64url parts separated by dots when using JWS compact serialization.

Illustrative token request:

    POST /oauth2/token HTTP/1.1
    Host: as.example.com
    Content-Type: application/x-www-form-urlencoded

    grant_type=authorization_code
    &code=AUTHORIZATION_CODE
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
    &client_id=orders-backend
    &code_verifier=PKCE_CODE_VERIFIER
    &client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
    &client_assertion=SIGNED_CLIENT_ASSERTION

In the example:

- `grant_type` indicates the grant being processed.
- `code` is the authorization code.
- `code_verifier` binds to the PKCE transaction.
- `client_assertion_type` specifies that the assertion is used for client authentication.
- `client_assertion` is the signed JWT.

These parameters serve distinct purposes. PKCE proves the party exchanging the code possesses the verifier corresponding to the code challenge; the client assertion authenticates the application. Both may be required in the same request.

## 7. Distinguishing client assertion from JWT bearer authorization grant

These are two uses of JWT that are easy to confuse because both send a JWT to the token endpoint and both are described in RFC 7523.

| Criterion | JWT client authentication | JWT bearer authorization grant |
|---|---|---|
| Purpose | Authenticate the application calling the token endpoint | Use a JWT as an authorization grant to request tokens |
| Parameters | `client_assertion_type` and `client_assertion` | `grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer` and `assertion` |
| Question answered | Which client is sending the request? | Which grant/authorization does this JWT represent? |
| Role | Client authentication | Provides the basis for issuing permissions/tokens |
| RFC 7523 section | Section 2.2 | Section 2.1 |

Example request with a JWT bearer authorization grant:

    grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer
    &assertion=SIGNED_GRANT_ASSERTION

Example request using `private_key_jwt` for client authentication:

    client_id=orders-backend
    &client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
    &client_assertion=SIGNED_CLIENT_ASSERTION

A single request may require both a grant and client authentication if supported by the authorization server and required by policy. In that case, each assertion must have its own purpose, audience, subject, and verification rules. Do not use the same JWT for both roles merely because it has a valid signature.

## 8. Registering public keys and JWKS

The authorization server needs to know which public keys belong to the client. Two common deployment patterns exist:

- The client provides a public key during a controlled registration process.
- The client registers an HTTPS `jwks_uri` so the authorization server can fetch the JWKS containing public keys.

JWKS stands for JSON Web Key Set, a collection of public JWKs. Each JWK may have a `kid` to identify the key. `kid` is a hint for selecting a key within an already trusted key set; it is not proof that the key or issuer is trustworthy.

In client metadata, the token endpoint authentication method is typically declared via `token_endpoint_auth_method` with the value `private_key_jwt`. If a JWKS URI is used, `jwks_uri` points to the client's public key set. Permitted signing algorithms must be agreed upon according to metadata and configurations supported by the authorization server; do not let clients pick a new algorithm per request.

### 8.1. Binding keys to the client

The authorization server must associate the public key set with the exact client registration. Do not look up keys globally by `kid` without scoping to the client, issuer, or trust domain. If multiple clients accidentally use the same `kid`, the server must still select the key from the exact set registered for the authenticating client.

Do not allow a JWT to specify an arbitrary key URL via `jku` or `x5u` that the server automatically fetches for verification. Doing so can turn JWT verification into SSRF or allow an attacker to supply their own keys. Key sources must come from trusted registration/metadata.

### 8.2. Selecting algorithms

The client and authorization server must agree on the list of permitted signing algorithms. The server needs to:

- Enforce an algorithm allowlist per client/profile.
- Reject `alg=none` and unconfigured algorithms.
- Verify key type and algorithm compatibility.
- Never automatically switch from interpreting a key as a public key to a shared secret.
- Never let the JWT header dictate cryptographic policy.

`PS256`, `ES256`, or other algorithms may be used if both client and server support them and security policy permits. Examples in this lesson are not requirements that every system choose the exact same algorithm.

### 8.3. Key usage and purpose separation

Separate client assertion signing keys from keys used for other purposes when required by the threat model or operational policy. At a minimum, explicitly manage the algorithm, key ID, client registration, validity period, and purpose of each key.

Do not reuse a private key for signing client assertions as a data encryption key or to sign unrelated artifacts without a risk assessment. Separating keys reduces blast radius if one system or workflow is compromised.

## 9. Protecting the private key

The private key is the core secret of `private_key_jwt`. If an attacker obtains the key, they can forge assertions impersonating the client until the key is revoked or the registration is updated.

Protection measures:

- Prefer an HSM, KMS, or centralized signing service with access controls when supported by the environment.
- If stored in a file or secret store, restrict read permissions, encrypt at rest, and control backups.
- Never include private keys in source code, image/container layers, client packages, repositories, logs, or exposed configuration variables.
- Restrict which workloads/identities are permitted to invoke signing operations.
- Monitor key usage and alert on anomalies.
- Maintain procedures for rotation, revocation, and incident response when a key is exposed.
- Avoid creating unnecessary copies of keys across multiple machines or environments.

Do not confuse encrypting a key file with protecting the entire workflow. If the decryption passphrase, KMS invocation permissions, or the host running the client is compromised, an attacker can still use the key.

## 10. Key rotation and revocation

Keys require a managed lifecycle. A rotation workflow typically includes:

1. Generating a new key pair in a protected environment.
2. Registering the new public key or updating the client's JWKS.
3. Waiting for the authorization server to pick up the new key set according to its refresh/cache process.
4. Having the client start signing assertions with the new private key and new `kid`.
5. Retaining the old public key during a short transition window if needed to support in-flight requests.
6. Confirming no valid requests still require the old key.
7. Removing the old public key from registration/JWKS and disabling the old private key.
8. Logging an audit event and testing token requests after rotation.

If a private key is compromised:

- Stop using the affected key.
- Remove or disable the corresponding public key at the authorization server.
- Provision a new key pair and update the registration.
- Review tokens or activity generated during the exposure window.
- Revoke related credentials per policy and notify operations teams.
- Investigate logs without copying the private key or full assertions into reports.

Deleting the private key on one machine is insufficient if the public key is still trusted by the authorization server and an attacker already possesses a copy of the private key.

## 11. Authorization server-side verification

The authorization server must not simply verify the signature and accept the assertion. Verification checks should confirm:

1. The client registration exists and is active.
2. The registration's client authentication method is `private_key_jwt`.
3. The JWT is structurally valid and uses an algorithm on the allowlist.
4. `kid` selects a public key belonging to the exact client registration.
5. The signature is valid under that public key.
6. `iss` and `sub` identify the exact client according to the profile.
7. `aud` matches the audience required by the server.
8. `exp` has not expired; `iat`/`nbf` are valid per time policy.
9. `jti` has not been used within the anti-replay window if the server implements this check.
10. The assertion has not been used for another client or another purpose.
11. The request grant, redirect URI, PKCE, and other conditions remain valid independently of client authentication.

If any step fails, the server rejects client authentication and does not proceed to issue tokens. External error responses should conform to the protocol and avoid leaking details that aid probing public keys, client registrations, or internal state.

## 12. Anti-replay and handling concurrent requests

A client assertion acts as a bearer-like proof during the window in which it is accepted. If an assertion is stolen from logs, proxies, traces, or memory dumps, an attacker can try replaying it.

Risk reduction:

- Use TLS for all token requests.
- Generate a fresh assertion for every request.
- Use a short `exp` and reasonable `iat`.
- Use a random, non-reused `jti`.
- Have the server record seen `jti` values and reject reuse.
- Bind the assertion to the exact client, audience, and token endpoint.
- Never log raw assertions intact.
- Restrict access to logs, traces, crash dumps, and observability systems.

Anti-replay must handle concurrency. If two concurrent requests submit the same assertion, the "check not present then record" operation must be atomic. Otherwise, both requests could pass the check together.

Do not confuse client assertion replay protection with PKCE. PKCE binds an authorization code to the transaction's `code_verifier`; `jti`/replay cache protects the client assertion from reuse.

## 13. Does `private_key_jwt` replace mTLS or DPoP?

`private_key_jwt` authenticates the client at the token endpoint using a JWT signature. It does not automatically bind the access token to a client private key, nor does it automatically protect every request to the resource server.

Distinction:

| Mechanism | Primary protection | Scope |
|---|---|---|
| private_key_jwt | Proves the client holds the registered private key | Client authentication at the token endpoint |
| Mutual TLS (mTLS) | Proves the client has the TLS certificate's private key when establishing the connection | TLS connection and can be used to bind access tokens per profile |
| DPoP | Client generates per-request proof-of-possession using a client key | Binds requests/tokens according to the supported DPoP mechanism |
| PKCE | Proves the party exchanging the authorization code has the matching `code_verifier` | Protects the authorization code flow |

An architecture can combine these mechanisms if supported by the authorization server and resource server. Do not treat `private_key_jwt` as proof that every subsequent API request is signed by the same private key.

## 14. Choosing a method by client type

| Client type | Ability to protect private key | Design guidance |
|---|---|---|
| Web backend/confidential client | Can use KMS/HSM, secret manager, and workload controls | `private_key_jwt` can be suitable if supported by the authorization server |
| Service-to-service | Can tie signing permissions to workload identity and runtime environment | `private_key_jwt` or mTLS depending on architecture and policy |
| Browser-based SPA | Browser code can be inspected by users or XSS; static keys in bundles are not secret | Do not embed shared private keys; use a public-client flow with PKCE or BFF |
| Mobile/native app | May have hardware-backed secure storage, but the device is controlled by the user and has many installations | Use a public-client flow with PKCE by default; only design per-installation client keys when there is an explicit enrollment, protection, and support model |

Do not turn a public client into a confidential client merely by placing a private key file inside the application. Secrets packaged into software distributed to users can be extracted.

## 15. Common implementation mistakes

| Mistake | Consequence | Defense |
|---|---|---|
| Using an ID token as a client assertion | Confuses user login proof with application authentication | Build a dedicated assertion according to the client authentication profile |
| Using an access token as an assertion | Confuses a resource server credential with client proof at the token endpoint | Use the proper assertion type and audience |
| Using the same JWT for client auth and JWT bearer grant | One assertion can be accepted for the wrong purpose | Separate claims, audience, validators, and request parameters |
| Overly broad or unvalidated audience | Assertion can be replayed at another token endpoint | Match audience according to authorization server configuration |
| Not checking `exp`/`iat` | Old assertions continue to be accepted | Short lifetime and time checks |
| No anti-replay protection | Stolen assertions can be replayed | Unique `jti` and atomic replay cache |
| Accepting `alg` self-declared by the JWT | Attacker can force an insecure algorithm | Algorithm allowlist per client registration |
| Dynamically fetching `jku`/`x5u` from header | SSRF risk or use of attacker-controlled keys | Only fetch keys from trusted registration/JWKS URI |
| Embedding private key in SPA/mobile binary | Key can be extracted to impersonate the client | Do not embed shared keys; use public client or BFF |
| No key rotation/revocation | Leaked old keys remain trusted | Clear rotation, overlap, and revoke procedures |
| Logging assertions or private keys | Credentials leak through observability systems | Redact, do not log credentials, and restrict access |

## 16. `private_key_jwt` implementation checklist

- [ ] Client registration declares the `private_key_jwt` method accurately.
- [ ] The authorization server has the public key/JWKS linked to the exact client.
- [ ] The private key is kept in KMS/HSM or suitably controlled secret storage.
- [ ] No shared keys are embedded in SPAs, mobile binaries, source code, or container images.
- [ ] Each assertion is freshly generated for a single token request.
- [ ] `iss` and `sub` match `client_id` according to the profile.
- [ ] `aud` matches the exact token endpoint/audience required by the server.
- [ ] `exp` is short; `iat` and `nbf` are checked per clock policy.
- [ ] `jti` is unique and the authorization server performs real anti-replay checks.
- [ ] Signing algorithm is on the allowlist; `kid` selects keys only from the client's trusted set.
- [ ] Server does not fetch arbitrary `jku`/`x5u` URLs from the JWT header.
- [ ] Assertions are not misused as ID tokens, access tokens, or JWT bearer grants.
- [ ] PKCE, redirect URI, and grant validation remain checked independently.
- [ ] Procedures exist for key rotation, key revocation, and key compromise response.
- [ ] Logs/traces do not contain private keys, raw assertions, authorization codes, or tokens.
- [ ] Client authentication is clearly separated from user authentication and API authorization.

## 17. Practice exercises

1. A backend exchanges an authorization code at the token endpoint. Explain why the request may need both `code_verifier` and `client_assertion`.
2. A client assertion has a valid signature, but `aud` points to the token endpoint of a different authorization server. How should the current server handle it?
3. Two concurrent requests send the exact same assertion with the same `jti`. Describe how the replay cache must operate so that only one request is accepted.
4. An SPA packages a private key inside its JavaScript bundle and uses `private_key_jwt`. Analyze why this approach does not establish client confidentiality.
5. A JWT has `iss=sub=client_id` and a valid `exp`, yet its `jti` has already been used. Explain why the server must still reject it.
6. Distinguish a request using `client_assertion` from a request using the JWT bearer `grant_type`. Which entity does each JWT represent?
7. Propose a rotation workflow when a client has an old public key in its JWKS and needs to transition to a new key without disrupting token requests.
8. A client assertion is leaked in a trace. List the containment actions, key rotation steps, and log reviews that should be carried out.

## 18. Key terms to remember

| Term | Meaning |
|---|---|
| Client authentication | Verifying the OAuth application sending the request |
| private_key_jwt | Client authentication method using a JWT signed with a private key |
| Client assertion | JWT sent to prove client identity |
| iss | Issuer of the assertion |
| sub | Subject of the assertion |
| aud | Intended recipient of the assertion |
| exp | Assertion expiration timestamp |
| iat | Assertion issued-at timestamp |
| jti | JWT identifier used to support replay prevention |
| JWKS | Set of public keys of the client or issuer per trusted configuration |
| kid | Key ID used to select a key within a registered key set |
| KMS/HSM | Cryptographic key management or hardware protection system |
| JWT bearer grant | Using a JWT as an authorization grant under RFC 7523 |
| PKCE | Mechanism binding an authorization code to a `code_verifier` |
| mTLS | Mutually authenticated TLS |
| DPoP | Proof-of-possession mechanism for requests/tokens |

`private_key_jwt` allows confidential clients to prove their identity to an authorization server without sending a private key or using a shared secret in every request. The security of the method depends on binding the assertion to the exact client and token endpoint, validating all claims, preventing replay, protecting the private key, and managing the public key lifecycle. A valid signature is a necessary condition; audience, lifetime, purpose, and client status must also be valid.

# Invalid_client and client authentication method errors

When a client calls the OAuth 2.0 token endpoint, the authorization server must identify which client is making the request and verify that the client proves its identity using its registered method. If the credentials are invalid, the submitted method does not match the configuration, or the client cannot be identified, the server may return the `invalid_client` error.

This error frequently appears after client configuration changes, secret rotation, environment migrations, or certificate updates. However, `invalid_client` does not necessarily mean the client password is wrong: the cause may lie in the client ID, authentication method, HTTP Basic encoding, a header stripped by a proxy, a JWT assertion, or a TLS certificate. This lesson explains how to interpret the error and diagnose it by authentication method, while distinguishing `invalid_client` from similar OAuth errors.

## 1. What is client authentication?

Client authentication is the step in which a client proves the identity of the application or workload itself to the authorization server. It typically occurs at the token endpoint when the client exchanges an authorization code, uses a refresh token, or performs a grant requiring client authentication.

Client authentication is distinct from user authentication. A user may sign in successfully on the OpenID Provider's page, yet the client can still be rejected at the token endpoint due to an incorrect secret or invalid certificate. Conversely, successful client authentication does not mean a user has signed in or that the client is authorized to access every API.

| Concept | Question | Example |
|---|---|---|
| Client authentication | Which application is sending the request? | `orders-backend` proves its identity using a secret or private key |
| User authentication | Who is the user? | The user signs in via the OpenID Provider |
| Client authorization | Which grants or resources is the client permitted to use? | The client is allowed Authorization Code but not Client Credentials |
| Resource authorization | Does the principal have permission to perform the API operation? | The token has scope `orders:read` and the user is permitted to read that order |

Do not use a client secret as a substitute for a user password. Do not use a user's access token as a client credential unless a specific profile explicitly defines another mechanism.

## 2. What does `invalid_client` mean?

`invalid_client` is the OAuth 2.0 error code returned when client authentication fails. The authorization server cannot authenticate the client with the credentials or method provided. Depending on configuration and policy, conditions that lead to this error include:

- `client_id` does not exist, belongs to the wrong environment, or is sent improperly.
- The client sends a wrong secret, or an expired, revoked secret, or one belonging to another client.
- The client uses an authentication method different from the registered method.
- Basic Authentication credentials are encoded improperly, or the `Authorization` header is dropped in transit.
- A JWT client assertion has an invalid signature, wrong audience, is expired, or uses an unregistered `kid`.
- A TLS client certificate is invalid, untrusted, or fails to map to a registered client.
- The client is disabled or locked under authorization server policy.

Error messages typically omit credential failure details to avoid creating a guessing oracle for attackers. As a result, a client may receive only `invalid_client` even when the true cause lies in registration configuration or network infrastructure.

Example OAuth response:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
WWW-Authenticate: Basic realm="token"

{
  "error": "invalid_client",
  "error_description": "Client authentication failed"
}
```

If the client attempted to authenticate via the HTTP `Authorization` request header, RFC 6749 requires the authorization server to return HTTP 401 with an appropriate `WWW-Authenticate` header when authentication fails. For other methods, the status code may vary by protocol and implementation. Do not rely solely on the HTTP status code to guess which credential failed; read the OAuth error code and securely compare configurations on both sides.

## 3. Distinguishing client authentication methods

The authentication method is configured during client registration. The authorization server and client must agree on the method; sending valid credentials via a different method can still result in rejection.

| Method | How the client proves identity | Common use case | What to check |
|---|---|---|---|
| `client_secret_basic` | Client ID and secret in the HTTP Basic `Authorization` header | Confidential web client or workload with a secret | Does the header reach the token endpoint; are encoding and secret correct? |
| `client_secret_post` | Client ID and secret in the form body | Some legacy systems or clients unable to use Basic | Is the body properly form-encoded; does the server allow this method? |
| `private_key_jwt` | JWT assertion signed by a registered private key | Workload or confidential client with key management | Signature, `kid`, `iss`, `sub`, `aud`, `exp`, `jti`, and algorithm |
| `tls_client_auth` | Client certificate signed by a trusted CA and verified over mTLS | Service-to-service with PKI infrastructure | TLS handshake, chain, validity period, trust anchor, and certificate-to-client mapping |
| `self_signed_tls_client_auth` | Registered self-signed certificate for the client presented over mTLS | Workload managing its own key/certificate | Does the thumbprint or certificate match registration? |
| `none` | No client authentication at the token endpoint | Public clients such as SPAs or native apps | Do not send a fake secret; use PKCE and public-client controls |

Not every authorization server supports all methods. Check the provider's metadata or configuration documentation and the `token_endpoint_auth_method` value in the registration. Do not switch methods simply because another method appears easier to use.

## 4. `client_secret_basic`

With `client_secret_basic`, the client sends credentials in the HTTP Basic `Authorization` header. Conceptually, the header carries a username/password pair consisting of the client ID and client secret:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic BASE64_ENCODED_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read
```

According to RFC 6749, the client ID and client secret are URL-encoded using `application/x-www-form-urlencoded` rules before forming the username/password string for HTTP Basic, and then Base64-encoded. Do not simply concatenate raw values if they contain special characters. The `:` separator between username and password in Basic auth must also respect encoding rules.

Common causes:

- Client ID or secret pulled from the wrong environment (development instead of production).
- A new secret was created, but the application still uses the old secret.
- The secret contains special characters and was double-encoded or double-decoded.
- The secret contains a newline, leading/trailing whitespace, or was truncated when stored in environment variables/secret store.
- A proxy or gateway strips, overwrites, or fails to forward the `Authorization` header.
- The application sends both a Basic header and credentials in the body, causing the server to reject multiple authentication methods.
- The client sends the Basic header to the wrong token endpoint or wrong issuer.

Do not log the Basic header for debugging. Base64 is not encryption; anyone with the header can decode the client ID/secret pair. Verify only the presence and forwarding path of the header with controlled tools; never print credential values to the console or tickets.

## 5. `client_secret_post`

With `client_secret_post`, the client sends `client_id` and `client_secret` in the form body of the token request:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
client_id=orders-backend&
client_secret=REDACTED_SECRET&
scope=orders.read
```

This method should only be used when registered and permitted by the authorization server. RFC 6749 recommends against sending client credentials in the request body when HTTP Basic can be used, because request bodies are easily captured by request-logging middleware, debug logs, or monitoring systems.

If `client_secret_post` is rejected, check:

- Does the registration explicitly specify `client_secret_post`?
- Is `Content-Type` set to `application/x-www-form-urlencoded`?
- Do `client_id` and `client_secret` appear exactly once and are they properly form-encoded?
- Does a gateway, WAF, or middleware alter the body, strip fields, or enforce a size limit?
- Is the application inadvertently sending a Basic header at the same time?

Do not switch to `client_secret_post` to bypass a Basic auth issue if the authorization server has not permitted it. Do not send secrets in the query string; URLs can appear in browser history, proxy logs, and telemetry.

## 6. `private_key_jwt`

With `private_key_jwt`, the client creates a JWT client assertion and signs it with the private key corresponding to the public key registered with the authorization server. The client sends the assertion to the token endpoint along with the declared assertion type.

Example request fields:

```text
client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
client_assertion=<SIGNED_CLIENT_ASSERTION_JWT>
```

The JWT assertion typically contains these claims:

| Claim | Meaning | What to check |
|---|---|---|
| `iss` | Client issuing the assertion | Usually must equal the registered `client_id` |
| `sub` | Client being authenticated | Usually must equal `client_id` |
| `aud` | Authorization server receiving the assertion | Must match the server-specified audience, typically the token endpoint or issuer identifier per configuration |
| `exp` | Expiration time of the assertion | Must still be valid; the lifetime window should be short |
| `iat` | Time the assertion was issued | Check clock skew and timing policy |
| `jti` | Unique identifier of the assertion | Should be unique to prevent replay; the server may track used values |

The JWT header typically includes `kid` to select a registered key. The signing algorithm must belong to an allowlist and match the key type. The authorization server verifies the signature using a trusted public key; it must not fetch keys from arbitrary URLs specified in the JWT header.

Common causes of `invalid_client` with `private_key_jwt`:

- The private key does not match the registered public key, or key rotation is out of sync.
- `kid` is incorrect, missing from the client's JWKS, or points to a removed old key.
- The algorithm is unacceptable to the server or incompatible with the key type.
- `aud` does not match the server's expected value; confusing the issuer URL with the token endpoint URL.
- `iss` or `sub` does not equal the client ID per the registration profile.
- The assertion has expired, `iat` falls outside the allowed window, or the client clock has drifted.
- `jti` was reused and the server detected a replay.
- The assertion was signed with a key from another environment, or the credential was revoked.

Do not resolve the error by excessively extending `exp` or disabling audience validation. Verify expected values in registration/metadata, synchronize clocks, and implement rotation with a transition overlap period.

## 7. mTLS client authentication

With `tls_client_auth`, the client presents an X.509 certificate during the TLS handshake. The authorization server validates the certificate chain against configured trust anchors, checks validity dates and key usage policies, and maps the certificate to a client registration.

With `self_signed_tls_client_auth`, the client may use a registered self-signed certificate. The server must verify that the presented certificate matches the exact registered details, such as thumbprint, rather than trusting any self-signed certificate.

Common causes:

- The client does not send a certificate because TLS client authentication is not enabled in the HTTP client.
- The certificate is expired, not yet valid, or the chain is missing an intermediate certificate.
- The certificate is not trusted by the authorization server's CA/trust store.
- The certificate was issued to a different client or does not match the registration.
- A load balancer terminates TLS in front of the authorization server without forwarding the certificate identity via a trusted mechanism.
- A new certificate was installed on the workload, while the registration or gateway still trusts only the old certificate.
- The private key does not match the certificate, or the workload cannot access the key.

If TLS terminates at a reverse proxy, clearly define which component verifies the client certificate and how authenticated metadata is passed to the authorization server. Never trust a certificate header supplied by the client itself. The proxy must strip same-named headers from external requests, construct fresh metadata after verification, and secure the backend channel.

mTLS client authentication and certificate-bound access tokens are two separate capabilities. Authenticating the client at the token endpoint does not automatically bind access tokens to the certificate. If the system requires sender-constrained tokens, the contract must additionally configure and verify certificate binding per RFC 8705.

## 8. Public clients and the `none` method

SPAs running in a browser and native apps are typically public clients because they cannot securely hold a shared client secret. For these clients, the authorization server can register `token_endpoint_auth_method=none` to indicate that the client does not perform client authentication with a secret or private key at the token endpoint.

`none` does not mean the token endpoint bypasses all controls. For the Authorization Code Flow, public clients should use PKCE, exact redirect URIs, `state`, and required OIDC checks. The authorization server still validates the authorization code, client ID, redirect URI, code verifier, expiration, and code status.

Do not embed a client secret in JavaScript, mobile apps, or configuration files distributed to users. Any secret included in an installation bundle can be extracted and is no longer secret. If a public client sends a dummy secret copied from a confidential client configuration, the server may return `invalid_client` because the authentication method does not match.

## 9. Do not mix multiple authentication methods in one request

OAuth 2.0 specifies that a client must not use multiple authentication methods in the same request. For example, do not send simultaneously:

- `Authorization: Basic ...` and `client_secret` in the body;
- `private_key_jwt` together with `client_secret_basic`;
- mTLS client authentication together with another client authentication method if the server treats that as two methods in the same request.

Some platforms may use multiple transport protection layers, so distinguish the TLS transport layer from the registered OAuth client authentication method. The authorization server's contract must explicitly state supported configurations. During diagnosis, inspect the actual request to ensure only one client authentication method matching the registration is present.

## 10. Diagnostic workflow for `invalid_client`

Perform checks in order to isolate the failure without exposing credentials:

### Step 1: Confirm the correct issuer and environment

- Verify the token endpoint obtained from issuer metadata or trusted configuration.
- Compare development, staging, and production environments.
- Confirm the client ID belongs to the right issuer and environment.
- Verify DNS, TLS hostname, and proxy routes forward to the right authorization server.

### Step 2: Check client registration

- Confirm the client is active and not disabled/locked.
- Read the registered `token_endpoint_auth_method`.
- Verify the grant type in use is permitted.
- Confirm whether the client type is public or confidential.
- Verify certificates/public keys/JWKS and the credential versions currently trusted by the server.

### Step 3: Verify the request method

- `client_secret_basic`: verify the Basic header is properly constructed, form-encoded correctly, and forwarded.
- `client_secret_post`: verify `Content-Type`, form fields, encoding, and that no other method is sent.
- `private_key_jwt`: verify assertion type, signature, `kid`, `iss`, `sub`, `aud`, `exp`, `iat`, and `jti`.
- `tls_client_auth`: verify the TLS handshake, certificate chain, validity period, trust, and mapping to the client.
- `none`: confirm the client is a public client and does not send a secret; verify PKCE in the Authorization Code flow.

### Step 4: Inspect the network path

- Verify proxies do not strip the `Authorization` header or modify the request body.
- Check whether a WAF/API gateway blocks headers, certificates, or content types.
- If TLS termination occurs at a proxy, verify the mechanism forwarding certificate identity.
- Compare requests at the client and server using redacted metadata; do not store raw credentials.

### Step 5: Check timing and credential lifecycle

- Confirm secrets, certificates, and keys are still valid.
- Synchronize clocks across the client, proxy, and authorization server.
- Verify the new credential has been deployed to all instances.
- Confirm no stale instance continues using a revoked secret/certificate.

### Step 6: Test in a safe environment

- Use a staging client and test credentials.
- Reproduce the request with exactly one authentication method.
- Change one factor at a time to pinpoint the mismatch.
- Use the correlation ID to ask operations to look up server-side events.
- After fixing, verify both that the flow succeeds and that old credentials are rejected per policy.

## 11. Symptom and first-check table

| Symptom | Possible cause | First check |
|---|---|---|
| Only production returns `invalid_client` | Wrong client ID/secret or different registration across environments | Compare aliases, methods, and credential versions; do not paste secrets into tickets |
| Works after deploy, then fails | Rotation or stale instance still using the old secret | Check rollout, secret version, and revocation timestamp |
| Basic works directly but fails through gateway | `Authorization` header stripped or overwritten | Check proxy policy and upstream header forwarding |
| `client_secret_post` returns an error | Server has not registered this method or body encoding is wrong | Check registration, `Content-Type`, and form parser |
| `private_key_jwt` fails after rotation | `kid` or public key not synchronized | Check JWKS/registration, `kid`, signature, and overlap |
| Errors occur intermittently across instances | Different secrets/certificates across instances or clock skew | Check per-instance configuration and time synchronization |
| mTLS succeeds in one environment but fails in another | Different trust store, chain, or TLS termination | Check certificate chain, CA, and proxy topology |
| Public SPA receives `invalid_client` | Sending a secret or registration is not `none` | Confirm public client registration and PKCE; remove embedded secret |

## 12. Distinguishing `invalid_client` from other OAuth errors

Not every error at the token endpoint is a client authentication failure. Identifying the right error code prevents rotating secrets when the real issue lies in an authorization code, grant, or scope.

| Error code | Meaning | Action |
|---|---|---|
| `invalid_client` | Client authentication failed or client could not be identified under the provided method | Check client ID, method, secret/key/certificate, and registration |
| `unauthorized_client` | Client was authenticated, but is not authorized to use the requested grant type or method | Check enabled grant types and client policy |
| `invalid_grant` | Authorization grant or refresh token is invalid, expired, revoked, or mismatched with client/redirect/PKCE | Check code, redirect URI, verifier, refresh rotation, and lifetime |
| `invalid_request` | Request is missing a parameter, has duplicate parameters, or is malformed | Check form body, `Content-Type`, and request structure |
| `invalid_scope` | Requested scope is invalid or exceeds policy | Compare against scopes granted to the client/resource |
| `unsupported_grant_type` | Authorization server does not support the submitted grant type | Check endpoint and grant configuration |
| `invalid_token` | Resource server does not accept the access token | Check signature/active state, issuer, audience, lifetime, and sender binding |

For example, a client that authenticates successfully but sends a `grant_type` that is not enabled may receive `unauthorized_client`. A client that authenticates successfully but sends an already-used authorization code may receive `invalid_grant`. Rotating secrets in either case will not solve the root cause.

## 13. Rotating and recovering client credentials

When a secret, private key, or certificate expires or is compromised, perform a controlled rotation:

1. Identify the client, environment, credential version, and workloads using it.
2. Generate the new credential through an approved secret/key/certificate management process.
3. Update the authorization server registration or trust configuration.
4. Deploy the new credential to workloads via a secret manager or secure key distribution system.
5. Test one instance and confirm authentication succeeds.
6. Roll out to all instances, monitor errors, and verify no workload still uses the old credential.
7. Revoke the old credential at the agreed time; if compromise is suspected, prioritize containment and emergency revocation.
8. Review logs/audits to determine whether unauthorized usage occurred.

Do not send secrets via email, chat, issue trackers, or environment variables exposed in logs. Do not hard-code secrets in source code or container images. For `private_key_jwt` and mTLS, prefer protecting private keys using an HSM or platform-appropriate secure key storage.

During transition periods, if the server supports multiple active credentials, clearly define the overlap window and the retirement date for the old credential. Do not leave old secrets active indefinitely just to avoid updating an unmanaged workload.

## 14. Safe logging and observability during diagnosis

Diagnosing `invalid_client` requires enough data to identify the method and point of failure, without ever logging verbatim credentials.

Information that may be logged:

- client alias or client ID if policy permits;
- issuer/environment alias;
- expected authentication method, such as `client_secret_basic` or `private_key_jwt`;
- grant type, endpoint alias, HTTP status, and OAuth error code;
- correlation ID, timestamp, instance ID, and processing duration;
- normalized failure categories such as `method_mismatch`, `assertion_expired`, `certificate_untrusted`.

Do not log:

- client secret or Basic header;
- complete `client_assertion` JWT;
- private keys, certificate private material, or secret manager payloads;
- access tokens, refresh tokens, authorization codes, cookies, or full request bodies;
- URLs containing credentials or unnecessary account data.

For mTLS, thumbprints or certificate serials may be logged per policy when truly needed for correlation, but treat them as correlatable metadata and restrict retention/access. Never log private keys. For `private_key_jwt`, logging `kid` and the assertion validation category can be helpful; do not log the full assertion.

## 15. `invalid_client` troubleshooting checklist

- [ ] Confirmed the correct issuer, token endpoint, and environment.
- [ ] `client_id` belongs to the right registration and the client is active.
- [ ] `token_endpoint_auth_method` in registration matches the actual request method.
- [ ] The request uses only one client authentication method.
- [ ] For Basic, the header is properly encoded and not stripped by a proxy.
- [ ] For `client_secret_post`, the body uses proper form encoding and the server allows the method.
- [ ] For `private_key_jwt`, verified `client_assertion_type`, signature, `kid`, `iss`, `sub`, `aud`, `exp`, `iat`, and `jti`.
- [ ] For mTLS, verified certificate chain, validity period, trust, private key, and client mapping.
- [ ] For public client `none`, no secret is sent and the Authorization Code flow uses PKCE.
- [ ] Secrets/keys/certificates are deployed consistently across all instances and clocks are synchronized.
- [ ] Proxies, gateways, and WAFs do not drop headers, bodies, or certificate identity.
- [ ] Distinguished `invalid_client` from `unauthorized_client`, `invalid_grant`, `invalid_request`, and `invalid_scope`.
- [ ] Diagnosis uses correlation IDs and redacted logs; no raw credentials are recorded.
- [ ] Have a rotation, revocation, and post-change verification plan.

`invalid_client` signals that the authorization server could not authenticate the client under the current configuration. Effective resolution compares registration against the request method and systematically checks credentials, encoding, assertions, certificates, and transit paths while keeping all authentication values confidential during diagnosis.

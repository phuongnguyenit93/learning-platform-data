# Token Revocation Endpoint and Client Authentication

OAuth 2.0 defines a revocation endpoint so clients can request that an authorization server revoke an issued token. The client sends the token along with the required identification details; the authorization server authenticates the client according to its registration configuration, verifies ownership or the relationship between the client and the token, and then processes the revocation according to policy.

This endpoint allows applications to proactively terminate token usability, such as when a user logs out, uninstalls an application, changes accounts, or detects a lost device. However, a successful endpoint call and the moment all resource servers stop accepting the token may occur at different times. How an API enforces revocation status depends on the token type, how the authorization server manages grants, and the token verification mechanism at the resource server.

## 1. Role of the Revocation Endpoint

In OAuth 2.0, the authorization server issues an access token and may issue a refresh token. The client holds these tokens to access resources or request new access tokens. When a token should no longer be used, the client sends a request to the revocation endpoint.

A basic revocation flow:

1. The client identifies the token to revoke, typically a refresh token when ending a session or an access token when blocking a specific credential.
2. The client sends an HTTPS request to the revocation endpoint published by the authorization server.
3. The client authenticates using its registered method if it is a confidential client; a public client sends its client identifier and must be checked by the authorization server for its association with the token.
4. The authorization server locates the token, validates the client, and applies the revocation policy.
5. The authorization server returns a response according to protocol rules.
6. The client deletes its local copy of the token from storage and updates the application session state.

The revocation endpoint belongs to the authorization server. A resource server normally does not receive revocation requests directly; it needs a way to learn that a token has been revoked, such as introspection, a denylist, events, or session state. For JWTs verified entirely offline, the signature and claims of an already-issued token do not automatically change after the endpoint records the revocation.

Revocation must also be distinguished from deleting a token from a device. Deleting a local copy prevents the current application from continuing to send the token, but does not invalidate copies that were previously extracted. Calling the revocation endpoint aims to change the token state on the authorization server side.

## 2. Endpoint Discovery and Configuration

The client needs to know the exact revocation endpoint of the authorization server. If the server publishes compatible OAuth Authorization Server Metadata or OpenID Provider Metadata, the client can read the `revocation_endpoint` field from the metadata document. This field may not be published; in that case, the endpoint must be configured according to the provider's official documentation and onboarding details.

Abbreviated metadata example:

```json
{
  "issuer": "https://identity.example",
  "authorization_endpoint": "https://identity.example/authorize",
  "token_endpoint": "https://identity.example/token",
  "jwks_uri": "https://identity.example/.well-known/jwks.json",
  "revocation_endpoint": "https://identity.example/revoke"
}
```

This is an illustrative example. The client must verify that the metadata issuer matches the expected issuer, fetch metadata over HTTPS, and only use endpoints belonging to a trusted authorization server. Do not take an arbitrary revocation URL from user input, unverified tokens, or unchecked redirects.

During client registration, the following should be determined:

- Whether the client is confidential or public.
- Which client authentication method is supported by the authorization server and registered.
- Which token types the client is permitted to revoke.
- How the authorization server handles tokens by grant, session, and related tokens.
- Whether the endpoint is published via metadata and whether there are special requirements for sender constraints.

Endpoint configuration and authentication methods must be consistent across development, testing, and production environments. Do not use endpoints or client credentials from one environment in another.

## 3. Revocation Request Structure

According to OAuth 2.0 Token Revocation (RFC 7009), the client sends an HTTP POST with `application/x-www-form-urlencoded` content. The most important parameter is `token`, containing the token to be revoked. The client may also send `token_type_hint` to suggest the token type.

| Parameter | Required | Meaning |
|---|---|---|
| `token` | Yes | The token string to revoke |
| `token_type_hint` | No | Hint indicating whether the token is `access_token` or `refresh_token` |
| `client_id` | When the client does not authenticate | Identifier of the public client sending the request |

Common hint values are `access_token` and `refresh_token`. The hint only helps the authorization server locate the token more efficiently; it does not prove that the token belongs to the declared type. The server may ignore an unrecognized hint and search across supported token types. Clients should not rely on the hint as a substitute for authorization or authentication checks.

Example request from a confidential client using HTTP Basic:

```http
POST /revoke HTTP/1.1
Host: identity.example
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<url-encoded-token>&token_type_hint=refresh_token
```

Example public client without a client secret:

```http
POST /revoke HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded

token=<url-encoded-token>&token_type_hint=refresh_token&client_id=mobile-app
```

The values in the examples are placeholders. The token must be sent in the body per the protocol, not placed in the query string or URL, because URLs can appear in browser history, access logs, proxy logs, and monitoring systems. Requests and responses must travel over TLS; the client must verify the server certificate.

## 4. Client Authentication at the Revocation Endpoint

Client authentication lets the authorization server know who is requesting token revocation and check whether the client is authorized to perform that operation. The authentication mechanism depends on the client type and registered method.

### 4.1. Confidential Client

A confidential client is capable of keeping credentials in a protected environment, such as a web application backend or a service running inside infrastructure managed by the organization. The authorization server typically requires the client to authenticate at the revocation endpoint using one of its registered methods.

Methods may include:

- `client_secret_basic`: sending client ID and client secret via HTTP Basic over TLS.
- `client_secret_post`: sending client ID and secret in the body if supported by the authorization server; care is needed because secrets in the body can be easier to log accidentally.
- `private_key_jwt`: the client signs a JWT assertion using a registered private key.
- TLS client authentication or another asymmetric method if supported by the authorization server.

The client must use the exact registered method and adhere to the authorization server's metadata or documentation. Do not fall back to a weaker method when the primary method fails. For new systems, prefer methods that protect credentials well and avoid storing long-lived secrets in many places.

### 4.2. Public Client

Mobile apps, browser-based apps, and desktop apps distributed to users are typically public clients. Their source code and configuration can be inspected, so they cannot hold a client secret as a trustworthy secret. Embedding a shared secret into an application does not turn it into a confidential client.

A public client typically sends `client_id` in the request if it does not perform client authentication. The authorization server must still ensure the token was issued to the exact client requesting revocation, through token ownership data, grant, session, or an equivalent mechanism. Merely knowing `client_id` is not sufficient to allow one application to revoke another application's tokens.

PKCE protects the authorization code during the token issuance flow. PKCE is not client authentication for the revocation endpoint and does not replace the authorization server determining which client owns the token.

### 4.3. Client Authentication and Token Ownership Are Two Separate Checks

Client authentication answers the question "which client is sending the request?". Checking the token association answers "is this client allowed to revoke this specific token?". Even a successfully authenticated confidential client should not be permitted to revoke tokens outside its scope unless policy allows it.

The authorization server must bind tokens to the client, grant, or session upon issuance, and then use that relationship when processing revocation. For public clients, this step is especially important because there is no secret to prove identity using traditional methods.

## 5. Endpoint Responses

An important characteristic of RFC 7009 is that the authorization server returns HTTP 200 when the token is successfully revoked **or when the submitted token is already invalid**. A successful response typically has no body.

This uniform response avoids disclosing whether a token exists, has expired, or has already been revoked. Clients should not interpret HTTP 200 as proof that the token previously existed; it only indicates that the server processed the request according to the endpoint's success semantics.

Common errors:

| Status / Error Code | Meaning | Client Action |
|---|---|---|
| `200 OK` | Token has been processed; may have been revoked or was already invalid | Complete the revocation flow according to policy |
| `400 invalid_request` | Missing parameter or invalid request | Check formatting and parameters |
| `400 unsupported_token_type` | Authorization server does not support revoking the submitted token type | Check token type and server capabilities |
| `401 invalid_client` | Client authentication failed | Check credentials, method, and client registration |
| `503 Service Unavailable` | Server is temporarily unable to handle the request | Assume the token may still be valid; retry with appropriate backoff |

Do not use response bodies or response timing differences to infer whether a token exists. The authorization server should limit token probing and avoid returning unnecessary internal details.

When returning success, the authorization server should send appropriate anti-caching headers such as `Cache-Control: no-store` and `Pragma: no-cache`. Tokens and credentials must not be stored in intermediate caches.

If the client encounters a network error or timeout, it does not know whether the server processed the request before the connection dropped. Therefore, timeouts must be distinguished from a 200 response. The same request can be retried according to retry policy; revoking an already-invalid token must be safely handled as a successful request. On a 503 response, the client should assume the token still exists and retry after a bounded wait.

## 6. Which Token to Revoke and Impact on Related Tokens

The revocation endpoint can accept an access token or a refresh token if the authorization server supports the corresponding type. The scope of impact depends on the relationship between tokens, grants, and the issuer's policy.

### 6.1. Revoking a Refresh Token

A refresh token allows the client to obtain new access tokens. When a refresh token is revoked, the authorization server must reject its use for refreshing. Per RFC 7009, when revoking a refresh token, the authorization server SHOULD also revoke access tokens based on the same authorization grant if they can be identified.

This is usually the right choice when a user logs out from a device, uninstalls an app, or the system detects a compromised refresh token. Still, the client must understand how resource servers detect that an access token has been revoked. If the access token is a JWT and APIs only verify signatures offline, it may still be accepted until expiration unless an additional state check exists.

### 6.2. Revoking an Access Token

When an access token is revoked, the authorization server stops recognizing that token according to policy. RFC 7009 allows the authorization server to also revoke the corresponding refresh token if the access token belongs to the same grant. This can help block new token issuance after an access token compromise is detected.

If only the access token is revoked while the refresh token remains valid, the client can request a new access token. Therefore, during incident response, evaluate whether the compromised token is an access token or a refresh token, and whether the entire grant or related sessions need to be revoked.

### 6.3. Tokens Belonging to the Same Grant

A grant can produce multiple access tokens across refreshes and an active refresh token. The system must define the revocation scope:

- Only the submitted token.
- The token and other tokens based on the same grant.
- All user sessions on one client.
- All user sessions across all clients, if required by policy.

These are distinct business and implementation scopes. Do not assume every authorization server revokes all sessions or all devices upon receiving a single revocation request.

## 7. Revocation, Logout, and Consent Revocation

The following operations are often related but are not synonymous:

- **Application logout:** the application clears local login state and stops using tokens.
- **OIDC logout:** the relying party and OpenID Provider coordinate to end the login session via the supported logout mechanism.
- **Token revocation:** the client asks the authorization server to invalidate a specific token or related tokens per policy.
- **Consent or grant revocation:** the user or administrator withdraws granted permissions; the authorization server may invalidate tokens based on that grant.

An application may need to combine steps. For example, when a user chooses "Sign out from this device", the application may call the revocation endpoint with the refresh token, delete the access token and refresh token from storage, and end the local session. If the product requires signing out from the OpenID Provider as well, the application must also execute the appropriate logout flow.

Do not send an ID token to the revocation endpoint as if it were an access token. An ID token is authentication evidence intended for the client under OpenID Connect; it is not an API access credential. Only send token types that the authorization server advertises as supported for revocation.

## 8. Securing the Revocation Endpoint

The revocation endpoint processes bearer tokens and may receive client credentials, so it must be protected as a sensitive surface of the authorization server.

Key requirements:

- **Require HTTPS/TLS:** tokens and client credentials must never travel over unprotected connections.
- **Authenticate clients using the proper method:** verify the registered method, client status, and scope of tokens permitted for revocation.
- **Bind tokens to client/grant:** prevent a client from revoking another client's tokens.
- **Do not log plaintext tokens:** logs should only record correlation IDs, client IDs, operation types, high-level outcomes, and hashed or protected identifiers.
- **Do not place tokens in URLs:** send only in the form body.
- **Rate limiting and abuse protection:** apply rate limits by client, network address, and appropriate signals; prevent the endpoint from becoming a load-amplification vector.
- **Non-disclosing responses:** follow the RFC 7009 rule of returning 200 for valid or invalid tokens.
- **Prevent caching:** responses must not be cached.
- **Client secret management:** secrets must be stored in a secret manager or secure vault, rotated, and access-restricted.
- **Anomaly monitoring:** detect sudden spikes in revocation requests, clients probing many tokens, or repeated authentication failures.

If the system uses sender-constrained tokens, such as tokens bound to an mTLS certificate or DPoP, follow the authorization server's requirements for that token type. Do not assume a revocation request can bypass sender-constraint checks.

## 9. Integrating Revocation into Applications

A practical logout flow can be implemented as follows:

```text
User selects Sign Out
          |
          v
Application stops issuing new API requests
          |
          v
Retrieve the refresh token to revoke
          |
          v
POST revocation endpoint over HTTPS
          |
          v
Handle 200 / auth error / transient error
          |
          v
Delete tokens from local storage
          |
          v
End application session and update UI
```

The application should predefine behavior when the endpoint is unreachable. A logout UI may need to end the local session immediately so the user cannot continue using the app on that device. If security requirements demand server-side revocation confirmation, the application can store the pending request in a protected queue and retry with bounds. Do not keep tokens in logs or unencrypted queues just for retries.

For confidential client backends, credentials can be retrieved from a secret manager and used to authenticate the request. For mobile or public clients, do not embed a secret; send `client_id` and let the authorization server verify that the token belongs to that client. Do not include client secrets in frontend apps or installation packages.

Pseudocode example:

```text
function logout():
    stopStartingProtectedRequests()

    token = secureTokenStore.getRefreshToken()

    if token exists:
        result = postForm(
            revocationEndpoint,
            {
                token: token,
                token_type_hint: "refresh_token",
                client_id: publicClientIdIfRequired
            },
            configuredClientAuthentication
        )

        if result is 200:
            markRevocationProcessed()
        else if result is 503 or networkTimeout:
            scheduleBoundedRetryIfPolicyAllows()
        else:
            recordSafeFailureMetadata()

    secureTokenStore.deleteAccessToken()
    secureTokenStore.deleteRefreshToken()
    endLocalApplicationSession()
```

This is pseudocode illustrating the sequence, not a runnable library. Authentication and retry details must match the methods published by the authorization server. Local token deletion and server revocation acknowledgment are two separate states that should be tracked independently if the product needs accurate reporting.

## 10. Testing and Operations

The revocation endpoint should be tested for success cases, authentication errors, and infrastructure failures:

- Revoke a valid access token; confirm the server returns the protocol-compliant response and APIs enforce the state as designed.
- Revoke a refresh token; confirm it cannot be used to obtain new access tokens.
- Submit an expired, non-existent, or already-revoked token; confirm the response does not reveal whether the token existed.
- Send requests missing `token`, with wrong content type, or invalid parameters; confirm request error handling.
- Send requests with wrong client credentials; confirm the client cannot revoke tokens.
- Use a public client ID different from the client that received the token; confirm the server rejects or does not execute revocation.
- Submit a token belonging to another client using an authenticated confidential client; confirm token ownership checks.
- Send a mismatched token type hint; confirm the server handles the hint per protocol and policy.
- Simulate timeouts or HTTP 503; confirm the client retries with backoff and does not report guaranteed revocation without a success response.
- Verify the effect on access tokens under the same grant when a refresh token is revoked.
- Inspect logs, traces, proxies, and telemetry to ensure no tokens or secrets are recorded.
- Test TLS, certificates, rate limits, and load resilience under high revocation volume.

Useful operational metrics include revocation requests by client and token type, rates of 200, 400, 401, and 503 responses, processing latency, retry counts, client authentication errors, and the time from when the server records revocation until resource servers reject the token. Logs should not contain bearer tokens, refresh tokens, client secrets, or sensitive authentication data.

## 11. Key Principles to Remember

- The revocation endpoint lets clients request that the authorization server revoke issued tokens per RFC 7009.
- Requests use HTTP POST, URL-encoded forms, and send the token in the body over TLS.
- Confidential clients authenticate via registered methods; public clients do not use embedded secrets and must be checked by the server for token association.
- Client authentication and token ownership checks are two distinct steps.
- HTTP 200 can mean the token was revoked or was already invalid; the response does not reveal token existence.
- Revoking a refresh token may cascade to access tokens in the same grant; exact scope depends on authorization server policy and capabilities.
- Logout, OIDC logout, token revocation, and consent revocation are distinct operations that may need coordination.
- Clients must treat timeouts and 503 responses as uncertain states, retry with bounds, and protect tokens during that process.
- Never log tokens or client secrets; rate-limit, protect the endpoint, and monitor revocation enforcement latency at resource servers.

A solid implementation must clearly define which client can request revocation of which token, how the authorization server validates the request, and how long it takes for resource servers to enforce the revocation result.

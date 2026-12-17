# Pushed Authorization Requests and Pushing Requests via the Back-Channel

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Request Protection** chapter. The module helps learners distinguish OAuth 2.0 used for authorization from OpenID Connect used for authentication, and understand authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh, revocation, and defense against attacks on web, mobile, and service applications.

This is protocol-level security knowledge that applies across platforms. The content does not depend on Java, Spring, or Spring Security.

In OAuth 2.0, an authorization request is typically sent through the browser to the Authorization Endpoint using query parameters. When a request has many parameters, the URL can become very long; some information about permissions, resources, or context may appear in browser history, proxy logs, telemetry, or the `Referer` header. In addition, parameters placed in the front-channel can be modified or replaced if the client and Authorization Server do not tightly bind the transaction.

**Pushed Authorization Requests (PAR)** per RFC 9126 allows a client to send the entire authorization request payload directly to the Authorization Server's Pushed Authorization Request Endpoint over the back-channel. The server authenticates the client, validates the request, and returns a `request_uri` referencing the stored request. The client then sends only `client_id` and `request_uri` through the browser to the Authorization Endpoint.

PAR moves most authorization parameters out of the front-channel and enables the Authorization Server to authenticate the client and validate the request before the user is directed to the login/consent screen. PAR does not replace PKCE, `state`, `nonce`, redirect URI validation, or token verification; it adds a layer of protection to the process of sending the authorization request.

After this lesson, learners can:

- Describe the PAR flow from the back-channel POST to the Authorization Endpoint.
- Distinguish PAR from authorization requests sent directly through the browser and from JWT-Secured Authorization Request (JAR).
- Read the `request_uri`/`expires_in` response and understand client binding, lifetime, entropy, and single-use semantics.
- Identify metadata indicating support for and mandatory requirement of PAR.
- Combine PAR with client authentication, PKCE, `state`, `nonce`, and registered redirect URIs.
- Handle errors, expired/replayed request URIs, and safe fallback scenarios.

## What Problem Does PAR Solve?

In the standard flow, the client directs the browser to the Authorization Endpoint with parameters such as `response_type`, `client_id`, `redirect_uri`, `scope`, `state`, `nonce`, and PKCE challenge. These parameters are placed in the URL or a front-channel form.

PAR changes how the payload is sent:

1. The client sends the authorization request to the PAR Endpoint over a direct back-channel connection to the Authorization Server.
2. The Authorization Server authenticates the client using its registered method and validates the parameters that can be verified at that time.
3. If accepted, the server stores the request and returns a random, time-limited `request_uri`.
4. The client directs the browser to the Authorization Endpoint with `client_id` and `request_uri`.
5. The Authorization Server looks up the stored request, re-checks the necessary conditions, and then executes the normal authorization procedure.

```mermaid
sequenceDiagram
    participant C as OAuth Client / RP
    participant AS as Authorization Server
    participant U as Browser / User Agent
    participant E as End-User
    C->>AS: POST PAR endpoint: authorization parameters
    Note over C,AS: Back-channel over TLS; client authentication per registration
    AS->>AS: Authenticate client and validate request
    AS->>AS: Store payload, generate high-entropy request_uri
    AS-->>C: 201 Created: request_uri + expires_in
    C->>U: Redirect to Authorization Endpoint with client_id + request_uri
    U->>AS: GET /authorize?client_id=...&request_uri=...
    AS->>AS: Retrieve stored request, check binding/expiry/policy
    AS->>E: Login and consent if needed
    E-->>AS: Complete authentication/consent
    AS-->>U: Redirect to callback with code or error
    U->>C: Callback
    C->>AS: Token request per Authorization Code Flow
    AS-->>C: Token response
```

The browser carries only a short reference instead of the entire authorization payload. The payload is sent to and stored at the Authorization Server according to the server's implementation; the RFC does not require `request_uri` to be a public URL from which the request content can be fetched.

## Sending Requests to the PAR Endpoint

The client obtains the PAR Endpoint URL from Authorization Server Metadata, via trusted issuer/discovery or administrative configuration. Metadata uses the `pushed_authorization_request_endpoint` field to advertise the endpoint.

The client sends the authorization request parameters via HTTP POST, typically using `application/x-www-form-urlencoded`. A typical parameter set includes:

- `client_id`.
- `response_type=code`.
- Registered `redirect_uri`.
- `scope`, for example `openid profile`.
- Random `state`.
- `nonce` if using OIDC.
- `code_challenge` and `code_challenge_method=S256` if using PKCE.
- Extension parameters appropriate for the authorization endpoint, such as `resource`, `acr_values`, or profile-specific transaction requirements.

Illustrative request example:

```http
POST /par HTTP/1.1
Host: identity.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

client_id=web-client&response_type=code&redirect_uri=https%3A%2F%2Fapp.example%2Foidc%2Fcallback&scope=openid%20profile&state=st-7f91&nonce=no-82a1&code_challenge=challenge-value&code_challenge_method=S256
```

The example above illustrates a confidential client authenticating with HTTP Basic. The actual authentication method must follow the client registration and the Authorization Server's policy. If the client uses `private_key_jwt`, mTLS, or another method, the request must carry the corresponding authentication credentials as specified by that method.

`request_uri` is a parameter returned by the Authorization Server, not a parameter sent by the client in the PAR request. RFC 9126 requires the server to reject a PAR request if the client sends `request_uri` in the payload.

### Client Authentication and Public Clients

The Authorization Server handles client authentication at the PAR Endpoint in the same way it applies to the Token Endpoint and registration. Confidential clients use registered methods such as `client_secret_basic`, `private_key_jwt`, or mTLS.

A public client cannot safely keep a static client secret inside a browser/mobile binary. Do not embed a secret assumed to be confidential into an SPA or widely distributed application. The Authorization Server identifies a public client by its registration and `client_id`; `client_id` is an identifier, not proof of a secret. PKCE is still required to bind the authorization code to the original transaction.

PAR does not turn a public client into a confidential client. Sending the payload over the back-channel does not change the client's ability to keep a secret credential.

### Early Validation at the Authorization Server

The Authorization Server must process a PAR request as an authorization request, including authenticating the client and validating verifiable parameters. For example:

- `redirect_uri` matches a registered URI or allowed rule.
- The client is allowed to use the corresponding grant/response type.
- The scopes requested by the client are within the permissions the client is allowed to request.
- Required parameters and the relationships between them are valid.
- Client authentication matches the client registration.

The server may defer certain checks that cannot be performed before user interaction, but it must perform them when processing the authorization request at the Authorization Endpoint. PAR does not allow skipping validation merely because the request was pushed beforehand.

## The `request_uri` Response and Lifetime

When the request is accepted, the Authorization Server returns HTTP `201 Created` with a JSON body containing `request_uri` and `expires_in`.

Example:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Cache-Control: no-cache, no-store

{
  "request_uri": "urn:ietf:params:oauth:request_uri:6esc_11ACC5bwc014eY22c",
  "expires_in": 90
}
```

Meaning:

| Field | Meaning | Usage |
|---|---|---|
| `request_uri` | Reference to the stored authorization request payload | The client passes this exact value in the subsequent authorization request. |
| `expires_in` | Lifetime of the request URI in seconds | The client must initiate the authorization flow before the URI expires. |

The request URI must contain a cryptographically strong random component so it cannot be reasonably guessed; it must be bound to the client that sent the PAR request. The lifetime is determined by the Authorization Server and is usually short. The example value of 90 seconds is not a mandatory constant.

A request URI is a capability-bearing reference for the authorization request. Do not publish it or log it unnecessarily. Do not modify, fabricate, or reuse a request URI for another transaction.

### Single-Use Semantics and Browser Reloads

The client must use each `request_uri` only once. The Authorization Server should treat the request URI as one-time use; the server may allow some duplicate requests caused by the user reloading/refreshing the browser depending on the implementation. Expired request URIs must be rejected.

This creates an operational situation that must be handled: if the browser reloads after the request URI has been consumed, authorization may not be able to continue. The client should initiate a new PAR request with a new transaction instead of trying to reuse the old URI. The server may support duplicate requests within safe limits, but the client must not rely on that behavior as a protocol guarantee.

## Directing the Browser to the Authorization Endpoint

After receiving `request_uri`, the client constructs a short front-channel authorization request:

```http
GET /authorize?client_id=web-client&request_uri=urn%3Aietf%3Aparams%3Aoauth%3Arequest_uri%3A6esc_11ACC5bwc014eY22c HTTP/1.1
Host: identity.example
```

The browser carries only `client_id` and `request_uri` needed for the Authorization Server to locate the payload. The client does not resend parameters such as scope, redirect URI, state, or PKCE challenge if they were already in the pushed request; the server retrieves the values from the stored request and applies PAR processing rules.

The Authorization Server must validate the request resulting from PAR like a normal authorization request. The server may skip checks already performed earlier if it can prove the request and policy have not changed in a way that affects the outcome; all remaining checks must still be performed.

### Mandatory Use of PAR

The Authorization Server may require PAR as the only way for clients to submit authorization requests. The `require_pushed_authorization_requests` metadata indicates that the server only accepts authorization request payloads pushed via PAR. Client registration may also have metadata of the same name indicating that the client is required to use PAR.

If the server requires PAR, a request to the Authorization Endpoint missing a valid `request_uri` may be rejected with `invalid_request`. The client must read metadata and registration configuration, and not assume PAR is always optional or always required.

## How Does PAR Differ from JAR?

PAR and JWT-Secured Authorization Request (JAR, RFC 9101) are related but not synonymous:

| Aspect | PAR | JAR |
|---|---|---|
| How the request is transmitted | The client POSTs the payload directly to the PAR Endpoint; the server returns `request_uri` | The client encapsulates authorization parameters in a Request Object JWT. |
| Primary protection | Pushes the payload over the back-channel and stores the request at the Authorization Server, reducing data in the front-channel | Signature and optional encryption of the Request Object to protect integrity/confidentiality per configuration. |
| Role of `request_uri` | Reference to the request pushed/stored at the Authorization Server | Can reference a Request Object under the JAR mechanism; not necessarily PAR. |
| Can they be combined? | Yes | PAR can accept the `request` parameter containing a JAR Request Object. |

Basic PAR does not itself create a cryptographic signature for the authorization request. It uses a TLS-protected back-channel and client authentication, then stores the payload at the server. If cryptographic proof of the origin/content of the Request Object is needed, the client can combine JAR with PAR.

### Combining PAR and JAR

When using the JAR `request` parameter in a PAR request, the authorization parameters are placed inside the JWT Request Object. The Request Object must be processed according to JAR rules, including signature verification and decryption if applicable. Parameters for client authentication are still sent directly according to the registered authentication method.

The Authorization Server needs to check whether the authenticated client matches `client_id` in the Request Object. A Request Object with a valid signature belonging to a different client must not be used.

Combining PAR and JAR is appropriate when you need both to keep large/sensitive payloads out of the browser and to maintain cryptographic integrity of the Request Object. However, configuration is more complex, and both sides must agree on algorithms, keys, issuer/audience, and rotation procedures.

## Combining PAR with PKCE, state, and nonce

PAR reduces the chance of the payload being modified in the front-channel, but the client must still bind the authorization response to the original transaction.

- **PKCE**: generate a random `code_verifier`, send `code_challenge` in the PAR request, and use the verifier when exchanging the authorization code. This helps prevent code interception and request URI swapping.
- **`state`**: generate a random value, store it with the browser/session transaction, and check it at the callback. It binds the response to the client-initiated request and mitigates CSRF under the OAuth model.
- **`nonce`**: for OIDC, send nonce in the PAR request and verify nonce in the ID Token to bind the authentication result to the authentication request.
- **Redirect URI**: use the exact registered URI and re-verify it during authorization processing/callback.
- **Issuer binding**: if multiple Authorization Servers/OPs are supported, record the transaction's issuer and check the response to prevent authorization server mix-up.

RFC 9126 notes the risk of request URI swapping between transactions. For example, an attacker replaces the URI of a high-assurance request with the URI of a low-assurance request. PKCE, a unique `state`, or an OIDC `nonce` in the pushed request binds the transaction and prevents this swap.

PAR does not make `state`, `nonce`, or PKCE redundant. Values must be generated uniquely for each transaction and not reused across logins.

## Metadata and Interoperability

Authorization Server Metadata may advertise:

| Metadata | Meaning |
|---|---|
| `pushed_authorization_request_endpoint` | URL of the PAR Endpoint. Its presence indicates the client may use PAR. |
| `require_pushed_authorization_requests` | Boolean indicating whether the server only accepts authorization request payloads via PAR; if omitted, defaults to `false`. |

Client metadata may also use `require_pushed_authorization_requests` to indicate that the client is only permitted to initiate authorization requests using PAR. Clients should check metadata from a verified issuer and registration configuration before deployment.

If `pushed_authorization_request_endpoint` is absent, the client cannot assume a `/par` endpoint exists by manually constructing the URL. Use the metadata/configuration published by the provider.

## Client Assertion and PAR Endpoint Audience

Confidential clients can use a JWT client assertion to authenticate at the PAR Endpoint. The assertion's audience must unambiguously identify the Authorization Server receiving the assertion, without using an ambiguous value that could be interpreted for multiple endpoints.

RFC 10070 (updating RFC 9126) specifies that the `aud` of a JWT client authentication assertion must be solely the Authorization Server's issuer identifier URL from verified metadata; the Authorization Server must reject any assertion that does not have that exact issuer identifier as its single audience value. JWT client authentication assertions should also use the explicit type `client-authentication+jwt` or a more specific type per profile. When implementing `private_key_jwt`/`client_secret_jwt` at the PAR Endpoint, follow this update alongside current client authentication requirements.

Do not reuse a JWT assertion across multiple endpoints or multiple Authorization Servers. Generate short-lived assertions and verify `exp`, `jti`, signature, issuer/client, and audience per the profile.

## Error Handling and Abnormal Scenarios

| Scenario | Possible Cause | Client/AS Behavior |
|---|---|---|
| PAR returns `invalid_client` | Invalid client authentication or unrecognized client | Check registration/credentials; do not downgrade to a weaker method. |
| PAR returns `invalid_request` | Missing/extra parameters, malformed format, or client sent `request_uri` in PAR payload | Fix request per profile; create a new transaction. |
| PAR returns `unauthorized_client` | Client is not permitted to use the grant/response type or corresponding policy | Stop the flow and request client/policy administration. |
| PAR returns `invalid_scope` | Invalid scope or exceeds what the client is permitted to request | Narrow scope or request approval of new configuration. |
| Authorization Endpoint reports expired request URI | `expires_in` has elapsed or request URI is no longer valid | Create a new PAR request; do not reuse the old URI. |
| Authorization Endpoint rejects because PAR is required | Client sent direct authorization request without `request_uri` | Read metadata, send PAR, and redirect again. |
| Browser reload and URI already consumed | Server enforces one-time use | Create a new transaction/PAR request if duplicate handling is not supported. |
| `request_uri` belongs to another client | URI swapped or client binding mismatch | AS rejects; client must not use a URI obtained from another transaction. |
| JWT client assertion has wrong `aud` | Assertion targets wrong endpoint/issuer or follows old rules | Generate new assertion with the single issuer identifier per RFC 10070. |

Do not fall back to a direct front-channel authorization request if client registration or server policy requires PAR. If the PAR endpoint is temporarily unavailable, fail in a controlled way, retry with bounded backoff if appropriate, or stop the flow; do not put sensitive payloads into the URL to "save" the transaction.

## Security Considerations

### Preventing Request URI Guessing and Replay

- Request URIs must have high cryptographic entropy and be practically unguessable.
- The Authorization Server must bind the request URI to the client that sent the PAR request.
- Clients use the URI only once; servers should enforce one-time use and must reject expired URIs.
- Do not log the full request URI if unnecessary; treat it as a sensitive reference while valid.
- Check `state`, PKCE, and `nonce` to bind the response to the right transaction.

### Preventing Open Redirect

PAR enables the Authorization Server to authenticate the client and validate the redirect URI earlier, but it does not eliminate open redirects. The server should only accept registered redirect URIs using exact matching rules. Adding a new redirect URI via a pushed request must be restricted to authenticated clients and follow governance policy.

### Preventing Policy Changes Between Push and Authorize

Client policy may change after PAR is accepted but before the browser uses `request_uri`. The Authorization Server needs to re-check relevant policies when processing the authorization request, or prove that the request/policy has not changed in a way that affects the outcome. Do not rely on a stale check if the client state has changed.

### Protecting Data in Logs and Telemetry

PAR reduces authorization data appearing in browser URLs, but the payload still exists at the client and Authorization Server. You need to:

- Use TLS for the back-channel.
- Never log access tokens, client secrets, private keys, PKCE verifiers, or full request payloads containing sensitive data.
- Protect `request_uri`, state, and nonce from unnecessary collection.
- Limit retention of stored requests based on `expires_in` and operational needs.
- Write audit logs using sanitized client ID, transaction ID, and reason codes instead of credentials.

## End-to-End Example

A bank provides a payment web application. The authorization request requires `openid`, transaction scopes, PKCE, nonce, and a high assurance authentication level. The Authorization Server requires clients to use PAR.

1. The application backend generates a unique `state`, `nonce`, `code_verifier`, and `code_challenge` for the transaction.
2. The backend sends the authorization payload to `pushed_authorization_request_endpoint` over HTTPS. The client authenticates with its registered `private_key_jwt`.
3. The Authorization Server verifies the client assertion, checks `aud` against the single issuer identifier, and validates redirect URI, response type, scope, and policy parameters.
4. The server stores the request, binds it to the client, and returns a high-entropy `request_uri` with a short `expires_in`.
5. The backend redirects the browser to the Authorization Endpoint with only `client_id` and `request_uri`.
6. The Authorization Server retrieves the stored request, verifies the request URI is unexpired and matches the client, and applies current policy; it then presents login/consent or step-up authentication.
7. The OP returns the authorization code to the registered redirect URI. The backend checks state, exchanges the code with the PKCE verifier, and verifies the ID Token, including nonce, issuer, audience, and required claims.
8. If a browser reload causes the request URI to be expired or consumed, the application creates a new transaction and performs a new PAR request. It does not reuse the old URI or bypass the PAR requirement.

With this configuration, primary authorization parameters do not pass through the browser as a long URL. The Authorization Server validates the request before user interaction, while PKCE/state/nonce continue to protect the transaction and callback.

## Key Principles to Remember

- PAR per RFC 9126 pushes the authorization request via a back-channel POST to the PAR Endpoint and obtains a `request_uri` for the browser to use at the Authorization Endpoint.
- The Authorization Server authenticates the client and validates the request early; checks that cannot yet be performed must be completed when processing the authorization request.
- A successful response is typically HTTP 201 with `request_uri` and `expires_in`; the URI must be random, bound to the client, time-limited, and used only once by the client.
- `request_uri` is a reference to the stored request, not an authorization code, access token, or URL for the client to download the payload.
- `pushed_authorization_request_endpoint` advertises PAR capability; `require_pushed_authorization_requests` indicates whether PAR is mandatory.
- PAR differs from JAR but can be combined: PAR sends the payload over the back-channel; JAR provides a signed and optionally encrypted JWT Request Object.
- PAR does not replace PKCE, `state`, `nonce`, redirect URI validation, issuer binding, or token validation.
- Do not reuse request URIs, do not accept expired URIs or URIs belonging to another client; avoid front-channel fallback when policy requires PAR.
- For JWT client assertions at the PAR Endpoint, apply the single issuer identifier audience requirement per RFC 10070.

## References

- [RFC 9126 — OAuth 2.0 Pushed Authorization Requests](https://www.rfc-editor.org/rfc/rfc9126.html)
- [RFC 10070 — Updates to OAuth 2.0 JWT Client Authentication and Assertion-Based Authorization Grants](https://www.rfc-editor.org/rfc/rfc10070.html)
- [RFC 9101 — The OAuth 2.0 Authorization Framework: JWT-Secured Authorization Request (JAR)](https://www.rfc-editor.org/rfc/rfc9101.html)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414.html)
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html)

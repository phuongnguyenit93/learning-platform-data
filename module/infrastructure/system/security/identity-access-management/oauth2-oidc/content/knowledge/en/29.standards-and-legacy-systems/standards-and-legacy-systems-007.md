# Difference Between Grant Type and Response Type

## 1. Objectives and Scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps learners distinguish OAuth 2.0 for authorization from OpenID Connect (OIDC) for authentication, and covers authorization codes, PKCE, scopes, access tokens, ID tokens, token validation, session management, consent, refresh, revocation, and attack defenses in web, mobile, and service applications.

This lesson clarifies two concepts frequently confused in OAuth 2.0 and OIDC: **grant type** and **response type**. They appear at two different stages of the protocol, are sent to two different endpoints, and answer two different questions.

- Grant type describes the kind of authorization grant the client uses to request tokens; for grants processed at the token endpoint, the client declares it using the `grant_type` parameter.
- Response type describes the kind of result the client asks the authorization endpoint to return in the authorization response.

In addition, response mode is a third concept: it determines how the authorization response is delivered back to the client, such as `query`, `fragment`, or `form_post`. Response type and response mode are not interchangeable.

After this lesson, learners can:

- Distinguish authorization grant, grant type, response type, and response mode.
- Identify the endpoint and timing for sending each parameter.
- Properly pair `response_type=code` with `grant_type=authorization_code` in the Authorization Code Flow.
- Understand why client credentials and refresh token grants do not need `response_type`.
- Recognize implicit and OIDC hybrid response types in legacy systems.
- Distinguish OAuth grants from OIDC authentication responses.
- Read client registrations and server metadata to verify supported capabilities.
- Diagnose `unsupported_response_type`, `unsupported_grant_type`, and `invalid_grant` errors.
- Design new configurations aligned with modern security practices and handle legacy compatibility safely.

The scope is general protocol and security architecture applicable to web apps, SPAs, BFFs, mobile/native apps, and services. No Java-, Spring-, or Spring Security-specific guidance is used.

## 2. Two Questions at Two Different Stages

An OAuth/OIDC flow can span multiple steps. In the Authorization Code Flow, the client first directs the user through the authorization endpoint. After the user authenticates and grants consent, the authorization server returns an authorization code. The client then sends that code to the token endpoint to exchange it for tokens.

The two parameters appear at two points in time:

| Parameter | Endpoint | Question answered | Example |
|---|---|---|---|
| `response_type` | Authorization endpoint | What type of authorization result does the client want to receive? | `code` |
| `grant_type` | Token endpoint | Which grant type is the client using to request tokens? | `authorization_code` |
| `response_mode` | Authorization endpoint / authorization response | How is the result delivered back to the client? | `query`, `fragment`, `form_post` |

Therefore, in the Authorization Code Flow:

1. The authorization request sends `response_type=code`.
2. The authorization response returns `code`.
3. The token request sends `grant_type=authorization_code` along with the `code`.
4. The token response returns an access token and, in OIDC, usually an ID token.

Do not send `response_type` in place of `grant_type` at the token endpoint. Do not send `grant_type` in place of `response_type` in the authorization request.

## 3. Authorization Grant and Grant Type

An authorization grant is the evidence or mechanism a client uses to request an access token. RFC 6749 defines the original grants, while extension RFCs add new grant types.

For grants processed at the token endpoint, the grant type is expressed via the `grant_type` parameter in the token request. It tells the authorization server which mechanism the client is using to obtain tokens. The Implicit Grant is a special legacy case: it is still classified as an authorization grant in OAuth and may appear in client registrations, yet the access token is returned directly in the authorization response so there is no token-endpoint request carrying `grant_type=implicit`.

Common grant types:

| Grant type | `grant_type` value | Purpose |
|---|---|---|
| Authorization Code | `authorization_code` | Exchanges an authorization code for tokens |
| Client Credentials | `client_credentials` | Obtains tokens representing a confidential client/workload |
| Refresh Token | `refresh_token` | Uses a refresh token to request a new access token |
| Device Authorization | `urn:ietf:params:oauth:grant-type:device_code` | Completes the device authorization flow using `device_code` |
| Token Exchange | `urn:ietf:params:oauth:grant-type:token-exchange` | Exchanges an input security token for another token per policy |

The authorization server only accepts grant types it implements and allows for that client. A client may be registered with multiple grant types, which does not mean every grant is suitable for every application.

### 3.1. Grant type is used at the token endpoint

Example authorization code exchange request:

    POST /oauth2/token HTTP/1.1
    Host: as.example.com
    Content-Type: application/x-www-form-urlencoded

    grant_type=authorization_code
    &code=AUTHORIZATION_CODE
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
    &code_verifier=PKCE_CODE_VERIFIER

The authorization server reads `grant_type` to choose how to process the request. For `authorization_code`, the server validates the code, client, redirect URI, PKCE verifier, and authorization transaction bindings.

### 3.2. Grant type is not the name of an entire product or protocol

A flow can involve multiple endpoints and messages. `grant_type` only determines how the token endpoint handles a token issuance request. It does not describe the entire login UI, consent flow, redirects, or how the browser delivers responses.

For example, the Authorization Code Flow comprises an authorization request, authorization response, token request, and token response. The `authorization_code` grant type appears only in the token request step.

## 4. Response Type

Response type is a parameter in the authorization request sent to the authorization endpoint. It tells the authorization server what kind of result the client wants in the authorization response.

In original OAuth 2.0:

- `code` requests an authorization code.
- `token` requests an access token returned directly in the authorization response under the implicit grant.

OIDC extends response types so clients can request an ID token with or without an authorization code or access token. Supported response types depend on the profile and flow.

Example authorization request:

    GET /authorize?
      response_type=code
      &client_id=web-client
      &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
      &scope=openid%20profile
      &state=RANDOM_STATE
      &nonce=RANDOM_NONCE

Here, `response_type=code` means the authorization server is asked to return an authorization code in the authorization response if the request is approved. It is not yet a direct request to issue an access token at the token endpoint.

### 4.1. Response type is not a token type

Response type describes the authorization response payload. A response type can request a code, token, ID token, or a combination defined by a profile.

Do not infer that `response_type=code` means the response contains an access token. In the Authorization Code Flow, the code is returned first; the access token is returned in the token response after the client exchanges the code.

Similarly, `response_type=id_token` is an OIDC request for an ID token in the authorization response; it does not mean there is a `grant_type=id_token` at the token endpoint.

## 5. Response Mode

Response mode determines how the authorization server delivers the authorization response back to the redirect URI. It answers "by what mechanism is it sent?", whereas response type answers "what kind of result is sent?".

Common response modes:

| Response mode | Delivery mechanism | Notes |
|---|---|---|
| `query` | Parameters are placed in the redirect URI query string | Commonly used with `response_type=code` |
| `fragment` | Parameters follow `#` in the URI | Previously widely used with the implicit flow |
| `form_post` | Browser submits an HTML form POST to the redirect URI | Extension supported by many OPs; requires checking cookie `SameSite` and CSRF/correlation |

Examples:

    response_type=code
    response_mode=query

and:

    response_type=code
    response_mode=form_post

Both request an authorization code; they differ in how the browser delivers the response to the client.

Response mode does not turn a code into a token or a token into a code. Nor does it change the grant type the client will use at the token endpoint.

## 6. Mapping in the Authorization Code Flow

This is the most common pairing:

| Stage | Parameter | Value | Meaning |
|---|---|---|---|
| Authorization request | `response_type` | `code` | Requests an authorization code |
| Authorization response | `code` | short-lived code | Authorization server returns the code |
| Token request | `grant_type` | `authorization_code` | Requests exchanging the code for tokens |
| Token response | `access_token` | token | Credential for calling resource servers |
| Token response in OIDC | `id_token` | JWT ID token | User authentication assertion for the OIDC client |

Diagram:

    Client
      |
      | response_type=code
      v
    Authorization Endpoint
      |
      | user authentication/consent
      v
    Authorization Response
      |
      | code + state
      v
    Client
      |
      | grant_type=authorization_code
      | code + code_verifier
      v
    Token Endpoint
      |
      | access_token (+ id_token in OIDC)
      v
    Client

PKCE adds `code_challenge` in the authorization request and `code_verifier` in the token request. PKCE is neither a response type nor a grant type; it is a protection mechanism for the authorization code.

## 7. Client Credentials Flow: Has Grant Type, No Response Type

Client Credentials is suited for confidential clients or workloads calling APIs under the client's own identity, without representing an end user.

The client sends a token request directly:

    POST /oauth2/token HTTP/1.1
    Host: as.example.com
    Authorization: Basic BASE64(client_id:client_secret)
    Content-Type: application/x-www-form-urlencoded

    grant_type=client_credentials
    &scope=reports.read

There is no browser authorization request, no authorization response, and no `response_type` needed. The client authenticates at the token endpoint using its registered method.

The issued token represents the client/workload per policy. Do not use Client Credentials when the API needs to know which user is performing an action or must enforce that user's permissions.

## 8. Refresh Token Flow: Another Grant Type, No Response Type

When an access token expires or is about to expire, the client can use a refresh token if the authorization server issued one and the client is authorized to use it.

Example:

    POST /oauth2/token HTTP/1.1
    Host: as.example.com
    Content-Type: application/x-www-form-urlencoded

    grant_type=refresh_token
    &refresh_token=REFRESH_TOKEN

This is a direct token request. There is no `response_type` because the client is not requesting an authorization response from the authorization endpoint.

The authorization server validates the refresh token, client binding, rotation/reuse policy, scopes, and grant conditions. When refresh-token rotation is enabled, the client must update its token set atomically to avoid races across concurrent requests.

A refresh token is not a response type. It is the input credential of a grant at the token endpoint.

## 9. Device Authorization Grant

The Device Authorization Grant (RFC 8628) is designed for input-constrained devices such as smart TVs or display-only devices.

High-level flow:

1. The device sends a device authorization request.
2. The authorization server returns `device_code`, `user_code`, `verification_uri`, and expiration.
3. The user opens `verification_uri` on another device and enters `user_code`.
4. The device periodically sends token requests with the device-code grant URN as `grant_type` and `device_code`.
5. Once the user completes authentication/consent, the token endpoint returns tokens.

Token request:

    POST /oauth2/token
    Content-Type: application/x-www-form-urlencoded

    grant_type=urn:ietf:params:oauth:grant-type:device_code
    &device_code=DEVICE_CODE

This flow does not use `response_type=code` like the Authorization Code Flow. The device authorization response and user verification page are separate steps; the token endpoint receives `device_code` under its corresponding grant type.

The device must honor the polling interval and handle `authorization_pending`, `slow_down`, `access_denied`, and `expired_token` per RFC 8628. Do not poll too aggressively or allow `device_code`/`user_code` to appear in logs.

## 10. Token Exchange Grant

Token Exchange per RFC 8693 allows a client to present a subject token and optionally an actor token to request a new token suited to a target and policy.

The token request has the form:

    POST /oauth2/token
    Content-Type: application/x-www-form-urlencoded

    grant_type=urn:ietf:params:oauth:grant-type:token-exchange
    &subject_token=SUBJECT_TOKEN
    &subject_token_type=urn:ietf:params:oauth:token-type:access_token
    &requested_token_type=urn:ietf:params:oauth:token-type:access_token
    &audience=orders-api
    &scope=orders.read

This is an extension grant type at the token endpoint. There is no `response_type` because the client is not requesting a browser-based authorization response.

The authorization server must verify the subject token, requesting client, actor if present, audience/resource, and scopes. Not every authorization server supports Token Exchange or the same set of token types.

## 11. Implicit Grant and `response_type=token` in Legacy Systems

The Implicit Grant was formerly used for browser-based clients unable to keep a client secret. The authorization server returns the access token directly in the authorization response instead of returning a code to exchange at the token endpoint.

The authorization request typically uses:

    response_type=token

The token is typically returned in the URI fragment using response mode `fragment`. Because the access token traverses the browser/front-channel, it faces exposure risks via browser history, scripts, extensions, redirect handling, or URL-processing components.

In this model, there is no token request using `grant_type=authorization_code` because no authorization code is exchanged. Do not invent a fictional `grant_type=implicit` token request at the token endpoint to simulate this flow.

The Implicit Grant is no longer recommended for new deployments. The OAuth 2.0 Security Best Current Practice recommends avoiding the implicit grant due to front-channel access token leakage and replay risks. New applications should use Authorization Code Flow with PKCE.

When maintaining legacy systems:

- Identify the exact `response_type` and `response_mode` in use.
- Check whether tokens appear in fragments or URL logs.
- Restrict token scopes and lifetimes.
- Plan migration to Authorization Code Flow with PKCE.
- Do not enable implicit for new clients simply because the server still supports it.

## 12. OIDC Response Types and Hybrid Flow

OIDC extends response types so clients can receive an ID token and/or access token from the authorization endpoint alongside an authorization code.

Common OIDC response types:

| `response_type` | Authorization response result | Model |
|---|---|---|
| `code` | Authorization code | Authorization Code Flow |
| `id_token` | ID token | OIDC Implicit Flow |
| `id_token token` | ID token and access token | OIDC Implicit Flow |
| `code id_token` | Authorization code and ID token | OIDC Hybrid Flow |
| `code token` | Authorization code and access token | OIDC Hybrid Flow |
| `code id_token token` | Code, ID token, and access token | OIDC Hybrid Flow |

Specific values must be supported by the OP and permitted by the client registration. Not every authorization server enables all response types.

### 12.1. Hybrid Flow

The Hybrid Flow combines partial results returned at the authorization endpoint with tokens retrieved at the token endpoint. For example, `response_type=code id_token` can return a code and an ID token in the authorization response; the client then exchanges the code at the token endpoint using `grant_type=authorization_code`.

Because an ID token appears in the front channel, the client must perform the corresponding OIDC checks such as signature, issuer, audience, `nonce`, and flow-specific hash claims when applicable. Receiving an ID token from the redirect URI must never be treated as sufficient proof on its own.

The Hybrid Flow serves specialized use cases and carries higher complexity. For typical new deployments, Authorization Code Flow with PKCE is simpler and recommended.

### 12.2. Response type is not grant type

For example:

    response_type=code id_token

is sent to the authorization endpoint. After receiving the code, the token request still uses:

    grant_type=authorization_code

There is no `grant_type=code_id_token`. A composite response type string is never copied verbatim to the token endpoint.

## 13. Flow-by-Flow Comparison Summary

| Flow | Authorization endpoint? | `response_type` | Token endpoint? | `grant_type` |
|---|---|---|---|---|
| Authorization Code | Yes | `code` | Yes | `authorization_code` |
| OIDC Authorization Code | Yes | `code` | Yes | `authorization_code` |
| Client Credentials | No browser authorization needed | None | Yes | `client_credentials` |
| Refresh Token | No browser authorization needed | None | Yes | `refresh_token` |
| Device Authorization | Has device authorization endpoint and user verification | Does not use `response_type` for device grant | Yes | Device-code grant URN |
| Token Exchange | No browser authorization needed | None | Yes | Token-exchange grant URN |
| OAuth Implicit (legacy) | Yes | `token` | No code exchange at token endpoint | No token-endpoint `grant_type` for direct token return; legacy registration may still list `implicit` |
| OIDC Hybrid | Yes | Supported `code`/`id_token`/`token` combination | Yes if response includes `code` | `authorization_code` |

This table describes common flows. Extensions or specific profiles may add endpoints, parameters, and grant types; read the exact specification rather than guessing from names.

## 14. Client Registration: `grant_types` and `response_types`

Client registrations typically contain two distinct configuration lists:

- `grant_types`: the grant types the client is permitted to use at the token endpoint.
- `response_types`: the response types the client is permitted to request at the authorization endpoint.

Conceptual configuration example:

    {
      "client_id": "web-client",
      "grant_types": [
        "authorization_code",
        "refresh_token"
      ],
      "response_types": [
        "code"
      ]
    }

In this configuration, the client may request `response_type=code` and exchange the code with `grant_type=authorization_code`; if issued a refresh token, it may use `grant_type=refresh_token` per policy.

For a client using Client Credentials, `grant_types` may include `client_credentials` and `response_types` may declare no response types because the client does not use the authorization endpoint in that flow.

Do not configure `response_types` and `grant_types` as synonymous lists. They must align with the actual flow, yet represent distinct capabilities.

## 15. Metadata and Discovery

Authorization server metadata per RFC 8414 and OpenID Provider Configuration per OIDC Discovery can advertise supported capabilities, including separate fields for grant types and response types.

Common fields to inspect:

| Metadata | Meaning |
|---|---|
| `grant_types_supported` | Supported token endpoint grant types |
| `response_types_supported` | Supported authorization endpoint response types |
| `response_modes_supported` | Supported response modes if published in metadata |
| `token_endpoint_auth_methods_supported` | Client authentication methods at the token endpoint |
| `code_challenge_methods_supported` | Supported PKCE methods if published in metadata |

Metadata reflects server capabilities, not automatic permission for a specific client. Client registration and OP policy still govern which values a given client may use.

When reading metadata:

1. Verify the trusted issuer and metadata source.
2. Read `response_types_supported` to see what the authorization endpoint supports.
3. Read `grant_types_supported` to see what the token endpoint supports.
4. Cross-check against the client registration.
5. Test the actual flow in an appropriate environment.

Never fetch metadata from an issuer URL supplied by an unverified token and automatically trust every advertised endpoint.

## 16. Distinguishing Errors Across the Two Endpoints

Because grant type and response type are processed at different endpoints, their error codes also differ.

| Error | Typical endpoint | Meaning |
|---|---|---|
| `unsupported_response_type` | Authorization endpoint | Server does not support the requested response type or client is not permitted to use it |
| `invalid_request` | Authorization endpoint or token endpoint | Request has missing/invalid parameters or is malformed |
| `unauthorized_client` | Depends on endpoint/flow | Client is not authorized to use the corresponding flow/grant |
| `unsupported_grant_type` | Token endpoint | Server does not support the submitted `grant_type` |
| `invalid_grant` | Token endpoint | Authorization code, refresh token, device code, or input grant is invalid |
| `invalid_scope` | Usually token endpoint or authorization endpoint per request | Scope is invalid or not permitted |

Diagnostic examples:

- Authorization request sends `response_type=code id_token` but the OP only supports `code`: inspect `response_types_supported` and client registration.
- Token request sends `grant_type=code`: invalid value; for authorization codes, use `authorization_code`.
- Token request sends `grant_type=authorization_code` with a reused code or mismatched `redirect_uri`: may return `invalid_grant`.
- Client Credentials request sends `response_type=token`: that parameter does not belong to the client credentials flow.

Do not troubleshoot by randomly swapping `response_type` or `grant_type`. Identify which endpoint received the request and which flow is being implemented.

## 17. Security and Modern Flow Selection

For new web, SPA, and native applications:

- Prefer Authorization Code Flow with PKCE.
- Use `response_type=code` at the authorization endpoint.
- Use `grant_type=authorization_code` at the token endpoint.
- Use PKCE `S256` and verify `state`; with OIDC, use `nonce` as required by the flow.
- Register exact redirect URIs.
- Use an external user-agent for native apps.
- Avoid the implicit flow and avoid returning access tokens via the front channel unless a specific compatibility reason exists.
- Do not use the Resource Owner Password Credentials grant for new systems; RFC 9700 recommends not using this grant.
- Use Client Credentials for workloads/confidential clients when not acting on behalf of a user.
- Use Refresh Tokens when maintaining granted access is required, subject to rotation and reuse detection policies.
- Use Token Exchange when transitioning tokens to another audience or delegation context and supported by the authorization server.

`response_type` and `grant_type` must reflect the chosen flow. Do not try to turn a legacy flow into a modern one merely by changing one parameter string; update the endpoint interactions, credential storage, and validation logic as well.

## 18. Common Mistakes

| Mistake | Reality | How to remember |
|---|---|---|
| `response_type=code` is the same as `grant_type=authorization_code` | The two values belong to two different endpoints and stages | Authorization endpoint selects response; token endpoint selects grant |
| `response_type=token` means the token endpoint receives `grant_type=token` | Implicit returns the token in the authorization response; no code is exchanged at the token endpoint | Token response and authorization response are distinct messages |
| `response_mode=form_post` is a grant type | It only specifies how the authorization response is delivered | Mode is the delivery mechanism |
| Client Credentials needs `response_type=code` | Client Credentials calls the token endpoint directly | There is no browser authorization response |
| Refresh Token is a response type | A refresh token is the input credential of the `refresh_token` grant | Used at the token endpoint |
| PKCE is a grant type | PKCE binds the code to the verifier | PKCE protects the Authorization Code |
| OIDC Hybrid `response_type=code id_token` has a matching `grant_type` | The code is still exchanged using `authorization_code` | Do not combine response types into a grant type |
| Client registration only needs `grant_types` | The authorization endpoint also uses `response_types` | Configure both lists separately |
| Server support for a value means every client can use it | Client policy/registration still restricts access | Server capability is not client authorization |

## 19. Example: Diagnosing a Legacy System

Suppose an application's logs show:

    /authorize?response_type=token&client_id=legacy-spa

with no code exchange request at the token endpoint. This is an indicator that the application may be using the implicit flow. Check whether tokens are returned in fragments or another response mode, where tokens are stored, and what leakage risks exist.

Another system shows:

    /authorize?response_type=code&client_id=web-app

    POST /token
    grant_type=authorization_code

This matches the Authorization Code Flow. If the token request lacks `code_verifier` for a public client or a PKCE-enforced flow, review the PKCE configuration.

A service sends only:

    POST /token
    grant_type=client_credentials

This is a service-to-service flow requiring no browser authorization response. If logs show `response_type` included in this request, the client may be mixing parameters from two stages.

When investigating, record:

- Which endpoint received the request.
- HTTP method and content type.
- Actual `response_type` or `grant_type` parameter.
- Client registration.
- Server metadata.
- Response/error from that specific endpoint.
- The documented flow for that client.

Never log authorization codes, access tokens, refresh tokens, client secrets, or PKCE verifiers in diagnostic logs.

## 20. Design and Operations Checklist

- [ ] Separate the authorization endpoint and token endpoint clearly.
- [ ] Authorization requests use a `response_type` supported by the OP.
- [ ] Token requests use a `grant_type` supported by the authorization server.
- [ ] Never send `response_type` instead of `grant_type` or vice versa.
- [ ] Choose `response_mode` independently based on how the browser delivers the authorization response.
- [ ] Client registration has `grant_types` and `response_types` matching the flow.
- [ ] Issuer metadata is verified before use.
- [ ] Authorization Code Flow uses `response_type=code` and `grant_type=authorization_code`.
- [ ] PKCE `S256` is used for public clients and policy-governed clients.
- [ ] `state` is verified; OIDC `nonce` is verified when applicable.
- [ ] Redirect URIs are registered and exact-matched.
- [ ] Client Credentials does not send browser-flow `response_type` parameters.
- [ ] Refresh tokens are handled via `grant_type=refresh_token`.
- [ ] Device flow uses the device-code grant URN and obeys polling intervals.
- [ ] Token Exchange uses its dedicated grant URN and validates subject/actor tokens.
- [ ] Implicit/legacy response types are identified and have a migration plan.
- [ ] Resource Owner Password Credentials is not used for new deployments.
- [ ] `unsupported_response_type` errors are investigated at the authorization endpoint.
- [ ] `unsupported_grant_type` and `invalid_grant` errors are investigated at the token endpoint.
- [ ] Logs never contain codes, tokens, client secrets, or verifiers.

## 21. Practice Exercises

1. An authorization request uses `response_type=code`. When exchanging the code, which `grant_type` must the client send? Explain both steps.
2. A token request sends `grant_type=authorization_code` without a `code`. Classify the likely error and explain why.
3. An application uses `response_type=token` and receives an access token in the authorization response. Identify the flow and its primary risk.
4. A service uses `grant_type=client_credentials`. Why is `response_type` unnecessary?
5. An OIDC client uses `response_type=code id_token`. When the token endpoint receives the code, what does `grant_type` remain?
6. Distinguish `response_mode=form_post` from `response_type=code`.
7. Given metadata where `grant_types_supported` includes `authorization_code` and `client_credentials`, and `response_types_supported` includes only `code`, list the flows a client can consider and what registration limits still need checking.
8. A legacy client uses implicit. Outline a migration plan to Authorization Code Flow with PKCE that goes beyond just changing `response_type`.

## 22. Key Terms to Remember

| Term | Meaning |
|---|---|
| Authorization grant | Mechanism/evidence used by a client to request a token |
| Grant type | Grant category declared at the token endpoint |
| `response_type` | Authorization result type requested by the client |
| `response_mode` | Method by which the authorization response is delivered to the client |
| Authorization endpoint | Endpoint that processes authorization requests and produces authorization responses |
| Token endpoint | Endpoint that processes grants and issues tokens |
| Authorization Code | Short-lived code exchanged for tokens |
| Client Credentials | Grant representing a confidential client/workload |
| Refresh Token | Credential used to request new tokens under an existing grant |
| Implicit Grant | Legacy flow returning access tokens directly via the authorization response |
| Hybrid Flow | OIDC flow combining a code with an ID token and/or access token in the authorization response |
| Device Authorization Grant | Flow for input-constrained devices |
| Token Exchange | Extension grant for exchanging tokens per RFC 8693 |
| Client registration | Configuration of grant types and response types permitted for a client |

Grant type and response type are two choices at two different stages. The authorization endpoint uses `response_type` to determine the kind of authorization response; the token endpoint uses `grant_type` to determine how tokens are issued from the input grant. Response mode specifies how the response is delivered. Mastering these three concepts enables accurate log reading, client configuration, and legacy system handling while avoiding confusion across Authorization Code, Client Credentials, Refresh Token, Device Authorization, Token Exchange, and legacy implicit/hybrid response types.

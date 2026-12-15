# Form body in the token endpoint

In OAuth 2.0, the **token endpoint** is where a client makes an **HTTP POST** request to exchange an authorization code, use a refresh token, authenticate via Client Credentials, or execute another supported grant to obtain an access token. Standard token request parameters are transmitted in a **form body** using the **`application/x-www-form-urlencoded`** media type with **UTF-8** character encoding. This is neither a JSON body nor a place to pass credentials in the query string.

A concise Authorization Code + PKCE example:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&code=CODE_THU_NGHIEM&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&client_id=public-web-app&code_verifier=PKCE_VERIFIER_THU_NGHIEM
```

The strings `CODE_THU_NGHIEM` and `PKCE_VERIFIER_THU_NGHIEM` are **placeholders**, not usable credentials. In an actual flow, the authorization code must be a valid random value issued by the authorization server; the PKCE verifier must be generated with the length, entropy, and format specified by RFC 7636. For a **confidential client**, the token endpoint also requires client authentication as configured on the authorization server, not just passing `client_id`.

**Core message:** *a form body is a parameter serialization format for requests, not a security mechanism in itself*. The endpoint still requires HTTPS/TLS, grant and client validation, protection against code/refresh-token replay, scope/audience governance, and strict avoidance of logging secret parameters. This lesson belongs to the **Token transport** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, connecting to the lifecycle of JWT/opaque access tokens, refresh tokens, OAuth 2.0/OIDC, claims, scopes, audiences, revocation, and token theft prevention.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why the OAuth 2.0 token endpoint uses **POST + `application/x-www-form-urlencoded` + UTF-8** for standard grants.
2. Distinguish **form body**, **query string**, **HTTP Authorization header**, **JSON response**, and **Bearer tokens used at resource servers**.
3. Construct valid forms for **Authorization Code + PKCE**, **Refresh Token**, and **Client Credentials**, and handle extension grants such as Device Authorization and Token Exchange.
4. Accurately percent-encode spaces, plus signs, colons, slashes, and Unicode; avoid double-encoding or repeated decoding.
5. Distinguish client authentication via **HTTP Basic**, `private_key_jwt`, mTLS, or profile-specific methods from the `client_id` parameter and grant fields in the body.
6. Understand how the authorization server parses, validates, and rejects malformed, missing-field, duplicate-field, unauthorized-grant, or replayed forms.
7. Protect `code`, `code_verifier`, `refresh_token`, `client_secret`, and `client_assertion` in requests; protect access/refresh/ID tokens in responses.
8. Write a Java HTTP client and a test matrix verifying encoding, error states, scopes, audiences, and safe logging.

## 2. Where does the token endpoint sit in OAuth 2.0?

OAuth 2.0 separates the **authorization endpoint** from the **token endpoint**:

- **Authorization endpoint:** the client directs the user to authenticate and consent in interactive flows. The output of the Authorization Code Flow is an **authorization code** delivered to the redirect URI.
- **Token endpoint:** the client exchanges the code or uses an authorized grant/credential to **obtain tokens**; the request body is form-urlencoded per the protocol.
- **Resource server:** the API receives an **access token** with the proper audience, typically via `Authorization: Bearer ...`, and validates its validity, scope, and resource permissions.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>AS: /authorize (redirect, scope, state, PKCE challenge)
    AS->>U: Sign in / consent / MFA if required
    U-->>AS: Complete requirements
    AS-->>C: Authorization code to redirect URI
    C->>AS: POST /token, form body: grant_type, code, code_verifier...
    AS->>AS: Verify code, client, redirect_uri, PKCE, grant
    AS-->>C: JSON: access_token, token_type, expires_in...
    C->>API: Authorization: Bearer <access token>
    API->>API: Verify token, aud, scope, resource policy
    API-->>C: Data or denial
```

**Do not confuse three pieces of data:**

1. `code_challenge` appears in the **authorization request** for PKCE.
2. `code_verifier` goes in the **form body of the token request** when exchanging the authorization code.
3. `access_token` is returned in the **JSON token response**, after which the client uses it to call the resource server; the token response is not form-urlencoded.

The diagram shows the common case and does not mean every token request involves live user login at that moment. **Client Credentials** authenticates/authorizes the client; **Refresh Token Grant** relies on an active refresh grant and AS policy.

## 3. HTTP contract: POST, Content-Type, and UTF-8

### 3.1. Standard request shape

Under OAuth 2.0 (RFC 6749), the client sends requests to the token endpoint using **HTTP POST**; parameters in the entity-body are formatted as `application/x-www-form-urlencoded` with **UTF-8**:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=reports%3Aread
```

This request illustrates **only the grant parameters**; in a real Client Credentials flow, a confidential client must also **authenticate to the AS** using an accepted mechanism. Do not treat a request without client authentication as automatically authorized.

Key elements:

| Component | Role | Warning |
| --- | --- | --- |
| `POST` | Method used to exchange grants and issue tokens | Never use GET to exchange codes or refresh tokens |
| HTTPS/TLS | Protects credentials and tokens in transit | Form body **does not encrypt** data by itself |
| `Content-Type: application/x-www-form-urlencoded` | Defines how the request body is parsed | Do not swap for `application/json` unless permitted by grant/profile |
| UTF-8 | Character encoding prior to percent-encoding | Never rely on the OS default charset |
| `grant_type` | Specifies the grant the client is invoking | Must match a grant supported/allowed by the AS |
| Form parameters | Carry code, verifier, refresh token, scope, etc., per grant | Never log the raw body |
| Client authentication | Proves confidential client identity when required | Bare `client_id` is not a secret |

The `application/x-www-form-urlencoded` format originated from HTML forms, yet OAuth token requests may be constructed by **Java, mobile, CLI, backend, or SDK** clients. No user-facing HTML form is required.

### 3.2. A form body is not JSON

**Incorrect** if the token endpoint only supports standard OAuth forms:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/json

{"grant_type":"refresh_token","refresh_token":"FAKE_REFRESH_TOKEN"}
```

**Correct form formatting**:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=FAKE_REFRESH_TOKEN
```

A form body is a `name=value` sequence, with pairs separated by `&` and special characters encoded. Conversely, the token response is typically **JSON**. Do not infer from `Accept: application/json` that the request itself can be sent as JSON.

### 3.3. Never move credentials into the URL

Unsafe example:

```text
GET /oauth2/token?grant_type=refresh_token&refresh_token=TOKEN_THAT
```

Tokens, authorization codes, and client secrets in URLs leak easily through browser history, access logs, reverse proxies, analytics, caches, HTTP copies, and observability tools. **Place them in the form body over TLS**, while also protecting against request-body logging. Both safeguards are **mutually required**: using POST alone does not protect secrets if middleware logs raw bodies.

### 3.4. Use the issuer's exact token endpoint

The endpoint URL must come from **trusted configuration** or issuer metadata/discovery validated per profile. Never send refresh tokens, authorization codes, or client secrets to a URL supplied by user input, uncontrolled redirects, or values inside an unverified JWT.

For sensitive clients, enforce platform TLS certificate validation and disable automatic redirects that could forward requests carrying credentials to another host. Never disable TLS verification just to make a test environment work.

## 4. Form-urlencoded encoding: byte-level understanding

### 4.1. Basic rules

In `application/x-www-form-urlencoded`:

- Each parameter pair is `name=value`.
- Pairs are joined with `&`.
- Spaces in values are represented as `+` (or equivalent appropriate percent-encoding).
- A **literal** plus sign in a value must be encoded as `%2B`.
- Non-safe UTF-8 bytes are represented as `%HH`.
- `:`, `/`, `?`, and `&` inside **values** must be encoded so they do not corrupt form structure.

Examples:

| Unencoded Value | Inside Form Value | Reason |
| --- | --- | --- |
| `orders:read orders:write` | `orders%3Aread+orders%3Awrite` | Encode colons and space |
| `https://app.example.test/callback` | `https%3A%2F%2Fapp.example.test%2Fcallback` | Encode URL delimiters inside value |
| `a+b` | `a%2Bb` | Prevent `+` from being decoded as space |
| `a&b` | `a%26b` | Prevent `&` from acting as a new pair delimiter |
| `A=B` | `A%3DB` | Preserve `=` as part of the value |
| `50%` | `50%25` | Prevent `%` from forming an invalid percent escape |
| `tiếng Việt` | UTF-8 bytes percent-encoded | Never assume ANSI or platform charset |

**Input data must be encoded exactly once at the form-building boundary.** If the client pre-encodes `%3A` as literal text and the library encodes it again, the AS receives `%253A`, which after one decode remains `%3A` instead of `:`. Double-encoding breaks scopes, redirect URIs, client IDs, and other fields.

### 4.2. Form decoding differs from arbitrary URI decoding

Suppose:

```text
scope=orders%3Aread+orders%3Awrite
```

After **one** UTF-8 form decode, the `scope` value is:

```text
orders:read orders:write
```

A parser that "decodes one more time if it sees a percent sign" can produce diverging interpretations, leading to **request smuggling logic** across proxies, frameworks, and the authorization server. Use a standard form parser and do not chain manual decoders.

### 4.3. Parameter order grants no precedence

These two forms typically represent the same parameter set:

```text
grant_type=client_credentials&scope=reports%3Aread
scope=reports%3Aread&grant_type=client_credentials
```

Do not safely handle **duplicate parameter names** via "last pair wins." RFC 6749 requires request parameters not to occur more than once; the AS should reject forms with duplicate `grant_type`, `code`, `refresh_token`, or `client_id`, rather than letting different layers pick different values.

### 4.4. Avoid overly permissive form parsers

Dangerous example:

```text
grant_type=refresh_token&grant_type=client_credentials
refresh_token=FAKE_RT&client_id=some-other-client
```

If a gateway reads the first `grant_type` while the AS reads the last, different layers may believe they are processing different grants. Always:

1. Enforce request size limits.
2. Reject duplicate parameters, malformed percent encoding, and invalid data.
3. Validate types, charset, and required fields per grant.
4. Do not assign implicit semantics to nested fields or array syntax unless defined by the profile.
5. Use only parsers supported and tested by the OAuth framework.

## 5. Authorization Code + PKCE: practical form

In the Authorization Code Flow, the client receives an authorization code after the AS completes mandatory authentication/authorization checks. The client sends a `POST` to the token endpoint to exchange the code.

### 5.1. Public client using PKCE

Illustrative request:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&code=CODE_THU_NGHIEM&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&client_id=public-web-app&code_verifier=PKCE_VERIFIER_THU_NGHIEM
```

| Parameter | When required? | AS checks |
| --- | --- | --- |
| `grant_type=authorization_code` | Authorization Code exchange | Permitted grant for the client |
| `code` | Required | Code issued by AS, unexpired, unused, bound to client |
| `redirect_uri` | Required if included in the authorization request per RFC 6749; profiles may require stricter binding | **Matches the value used** in the authorization request per contract |
| `client_id` | Especially important for public clients lacking client authentication | Code must be bound to this client; not proof of client authentication |
| `code_verifier` | When using PKCE; commonly required by modern profiles | Must match the `code_challenge` bound to the code |

**PKCE is not "resending the code challenge."** In the authorization request, the client sends a `code_challenge` derived from the verifier; in the token request, the client proves possession of the original **`code_verifier`**. For `S256`, the AS checks:

```text
BASE64URL-ENCODE(SHA256(ASCII(code_verifier))) == saved_code_challenge
```

The verifier must be randomly generated with sufficient entropy and comply with RFC 7636 length and character rules. Never use placeholder strings in production.

### 5.2. Confidential client

A confidential client may need to authenticate via `client_secret_basic`, `private_key_jwt`, mTLS, or another registered method. When using HTTP Basic, the credentials reside in the **`Authorization` header**, while `grant_type`, `code`, `redirect_uri`, and `code_verifier` remain in the form body.

Structural example:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <BASE64_CREDENTIALS_THU_NGHIEM>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_THU_NGHIEM&redirect_uri=https%3A%2F%2Fbackend.example.test%2Fcallback&code_verifier=PKCE_VERIFIER_THU_NGHIEM
```

The Basic value here is purely a placeholder; **never place real client secrets in examples, source code, URLs, or logs**. Which authentication method a confidential client must use is governed by registration and token endpoint policy. **PKCE remains beneficial for confidential clients**, not just SPAs or mobile apps.

### 5.3. Common Authorization Code mistakes

- Sending `code` in the query string `/token?code=...`: exposes the code and violates form request rules.
- Sending `code_challenge` instead of `code_verifier`: fails to prove possession of the verifier.
- Generating a fresh verifier instead of the one created for the authorization request: `invalid_grant`.
- Altering trailing slashes, hostnames, or encoding in `redirect_uri`: fails binding verification.
- Reusing an authorization code a second time: the AS must reject it and may apply grant-revocation safeguards per policy.
- Public client sending a `client_secret` embedded in app code and calling it confidential: secrets shipped in public clients cannot be treated as confidential secrets.
- AS issuing tokens while MFA, consent, or grant completion is still pending: a **broken issuance gate**, not a mere form error.

## 6. Refresh Token Grant: form for renewing tokens

When an access token expires, a client holding a valid refresh token can send:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <CLIENT_AUTH_THU_NGHIEM>

grant_type=refresh_token&refresh_token=FAKE_REFRESH_TOKEN
```

In the example above, Basic illustrates a confidential client; the client authentication method varies by client type and registration. Public clients must not be forced to fabricate a client secret.

| Parameter | Meaning |
| --- | --- |
| `grant_type=refresh_token` | Selects the refresh grant |
| `refresh_token` | Credential issued by the AS, not for calling business APIs |
| `scope` (optional) | If sent, must not include any scope beyond what was originally granted |
| Client authentication/binding | Binds the refresh token to the authorized client; may include sender constraints |

Example where the client **downscopes** previously granted permissions:

```text
grant_type=refresh_token&refresh_token=FAKE_REFRESH_TOKEN&scope=orders%3Aread
```

The authorization server must verify:

1. Whether the refresh token exists, is unexpired, is unrevoked, and belongs to the correct grant and client.
2. Whether sender constraints are satisfied if the token is bound to mTLS/DPoP or another mechanism.
3. Whether the requested scope is within the originally granted permissions and current policy.
4. Whether the audience/resource remains permitted; never allow refresh tokens to escalate to another API outside the grant.
5. Whether refresh token rotation/reuse detection and session state are handled safely across multiple nodes.

If the refresh token is revoked, rotated out of order, or invalid, the token endpoint typically returns `invalid_grant`; **do not issue a new access token**. Store connectivity failures must never cause the AS to skip revocation checks.

### 6.1. A body containing a refresh token is highly sensitive data

Because the form body can carry a live refresh token, **do not enable generic request-body logging on `/oauth2/token`**. Log only metadata such as `grant_type=refresh_token`, permitted `client_id`, outcome, reason code, latency, and request ID; never log `refresh_token`, `client_secret`, `Authorization`, or the full request.

### 6.2. Rotation and unsafe retries

If the AS uses **refresh token rotation**, an active refresh token should be consumed once per policy; a successful refresh may issue a new token. If the response is lost and the client retries the old token, the AS must handle it according to its **designed idempotency/reuse policy**, rather than leaving the old token indefinitely reusable.

The form body does not alter rotation security rules; it is simply **the transport for passing the refresh credential** to the AS.

## 7. Client Credentials Grant: form for services

Client Credentials is used when a client requests an access token **under the client's own authority**, not on behalf of a logged-in user.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <SERVICE_CLIENT_AUTH_THU_NGHIEM>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports%3Aread
```

With client credentials, the AS must authenticate the client per its registration, verify that the client is authorized for the grant, and issue appropriate scopes/audiences.

**Do not infer** that this token represents User A. `client_id` is the client's identity; if the system needs to act on behalf of a user, a dedicated delegation model and constraints are required.

### 7.1. `scope` is requested permission, not yet granted permission

Suppose a client requests:

```text
scope=reports%3Aread+payments%3Arefund
```

The AS authorizes the client for `reports:read` only. The client must never assume `payments:refund` was granted just because the form request contained that string. **Granted scope** is determined by the AS and reflected accurately in the token/token response.

### 7.2. Resource Indicator (RFC 8707)

If the AS supports RFC 8707, the token request may include the **`resource`** parameter to indicate the target resource server:

```text
grant_type=client_credentials&scope=reports%3Aread&resource=https%3A%2F%2Fapi.example.test%2Freports
```

The `resource` value is a request for the **AS to evaluate**, not a way to arbitrarily mint audiences. The AS must verify whether the client is permitted tokens for that resource; the resource server must verify `aud`/resource binding from the access token or trusted introspection.

## 8. Extension grants still use form bodies per profile

Not every `grant_type` is a simple keyword. OAuth allows extension grants to use a **grant-type URI identifier**. When passed in a form, URI characters must be encoded like any other value.

### 8.1. Device Authorization Grant (RFC 8628)

The device first obtains a `device_code` from the **device authorization endpoint**. The token endpoint is then polled using a form body:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code&device_code=DEVICE_CODE_THU_NGHIEM&client_id=device-public-client
```

While the user has not yet approved or completed authentication/consent, the AS **does not issue an access token**, returning an RFC 8628 error such as `authorization_pending`—or `slow_down` if polling intervals must increase. Once the grant succeeds, the AS returns the token JSON according to spec.

`device_code` must never be presented as a Bearer access token at an API. The client must respect `interval`/expiry and AS polling limits, never hammering the endpoint to force a grant.

### 8.2. Token Exchange (RFC 8693)

A system may support OAuth 2.0 Token Exchange. Illustrative form request:

```text
grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&subject_token=TOKEN_SUBJECT_THU_NGHIEM
&subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&audience=downstream-api
&scope=orders%3Aread
```

Line breaks above are for readability; **the actual form must join pairs in a single entity-body** with `&`. This is a conceptual example; the AS must authenticate the client, validate `subject_token`, and enforce delegation, audience, and scope constraints; a token exchange request **does not automatically grant access** merely because the body specifies `audience=downstream-api`.

Token Exchange may support parameters such as `resource`, `requested_token_type`, or `actor_token` per profile. Credentials inside `subject_token`/`actor_token` **must never be logged** and must be validated as sensitive tokens.

### 8.3. JWT Bearer Grant and client assertions

Profiles such as JWT Bearer Authorization Grant or JWT-based Client Authentication use form parameters like `assertion` or `client_assertion`. These are signed credentials/proofs and **are not inherently safe to log just because they have JWT structure**.

**Do not mix field names across unrelated extensions.** Send only parameters supported by the profile and AS; `grant_type` determines which business fields must be processed.

## 9. Client authentication: headers and form bodies have distinct roles

The token endpoint may require **two layers of data**:

- **Grant parameters** in the form body: `grant_type`, `code`, `code_verifier`, `refresh_token`, `scope`, `resource`, etc.
- **Client authentication** per registered method: HTTP Basic, `private_key_jwt`, mTLS, or another mechanism.

### 9.1. `client_id` is not a client secret

`client_id` is generally a client identifier, **not a secret**. Sending `client_id=mobile-app` in a form does not prove the request came from the genuine application, especially for public clients. PKCE, redirect URI restrictions, grant binding, and other controls provide the necessary safeguards.

Confidential clients are protected by an appropriate client authentication method, such as a backend-held secret, a private key signing assertions, or an mTLS certificate.

### 9.2. `client_secret_basic`

In OAuth 2.0, clients with secrets can authenticate via HTTP Basic (when supported by the AS and registered for the client). Specifically, RFC 6749 section 2.3.1 stipulates that **client ID and client secret are encoded using `application/x-www-form-urlencoded`** before serving as username and password in Basic authentication.

```text
usernamePart = FORM_URLENCODE_UTF8(client_id)
passwordPart = FORM_URLENCODE_UTF8(client_secret)
Authorization = "Basic " + BASE64(usernamePart + ":" + passwordPart)
```

This formula is descriptive, not an invitation to hand-roll auth protocols when an OAuth client library supports it. When secrets contain `:`, `+`, or Unicode characters, use a compliant OAuth library and run interoperability tests rather than manually concatenating Basic strings under ASCII assumptions.

**The Basic header is also a secret.** Never log `Authorization`. Base64 encoding **is not security encryption**; TLS and secret storage remain mandatory.

### 9.3. Should `client_secret_post` be used?

Some servers support sending:

```text
grant_type=client_credentials&client_id=service-app&client_secret=SECRET_GIA_LAP
```

RFC 6749 allows sending client credentials in the body under certain conditions, yet **discourages it relative to HTTP Basic**; when alternatives exist, modern designs prefer risk-appropriate methods such as `private_key_jwt` or mTLS. Never assume `client_secret_post` is inherently safe simply because it is out of the URL; request bodies are frequently logged when debugging is enabled.

A single request must never use **multiple client authentication methods simultaneously** to avoid binding ambiguity. The client must use one registered method, and the AS must reject ambiguity.

### 9.4. `private_key_jwt` in the form body

When using JWT assertions to authenticate a client, the form request typically includes:

```text
client_id=service-app
&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
&client_assertion=SIGNED_ASSERTION_THU_NGHIEM
&grant_type=client_credentials
```

Line breaks are for readability; real requests must be properly form-encoded. The AS verifies the assertion signature against registered keys, issuer/subject/audience, expiry, and anti-replay constraints per profile; never trust `client_assertion` merely because it is a three-segment string.

### 9.5. mTLS and sender constraints

With mTLS, **client authentication proof resides in the TLS connection**, while grant parameters remain in the form body. If tokens are sender-constrained via mTLS or DPoP, the AS/RS must verify the corresponding proof; one cannot simply swap a Bearer header for a form and assume the token is sender-constrained.

## 10. Form requests and JSON responses

A common point of confusion:

| Direction | Content Type | Example Fields |
| --- | --- | --- |
| **Client → AS token endpoint** | `application/x-www-form-urlencoded`; UTF-8 | `grant_type`, `code`, `refresh_token`, `scope` |
| **AS → Client token response** | `application/json` | `access_token`, `token_type`, `expires_in`, `refresh_token` |
| **Client → Resource Server** | Typically `Authorization: Bearer ...` in HTTP header | Access token targeting the API |

Example successful token response:

```http
HTTP/1.1 200 OK
Content-Type: application/json;charset=UTF-8
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "FAKE_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "FAKE_REFRESH_TOKEN",
  "scope": "orders:read"
}
```

This is dummy data, not a valid token pair. **Not every response includes a refresh token**; the AS issues one only according to grant and policy. `scope` may be returned to reflect the actually granted scopes; under OAuth 2.0, returning `scope` is required whenever it differs from what was requested.

`Cache-Control: no-store` and `Pragma: no-cache` are critical directives for responses carrying tokens under RFC 6749; meanwhile, the client must secure tokens in storage and avoid accidentally logging the JSON response in logs/APM.

### 10.1. OIDC may include an ID token

In OpenID Connect, the token response for an appropriate flow may additionally contain `id_token`. The ID token is issued to the OIDC client, carrying `aud` and authentication claims that must be verified per OIDC. **An ID token is not an access token for calling business APIs.**

Requesting `openid` usually occurs at the authorization request; do not assume every token request needs `scope=openid` in the body. Grants, profiles, and required parameters must follow the specific OIDC flow.

### 10.2. Scope and audience after token issuance

The AS decides the approved `scope` and intended audience/resource. The resource server must never trust:

- A `scope` string sent by the client in the form.
- A `resource` or `audience` requested by the client but unapproved by the AS.
- Only `client_id` or issuer while skipping audience checks.

At the API, rely strictly on **verified access token claims** or trusted introspection metadata. Beyond that, still enforce resource-specific permissions: owner, tenant, state, and policy.

## 11. Token endpoint errors and client handling

The OAuth token endpoint uses a standardized error structure. Example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_grant"}
```

Common errors:

| `error` | Example Context | Handling Principle |
| --- | --- | --- |
| `invalid_request` | Missing required field, duplicate parameters, or malformed request | Fix the form; AS issues no token |
| `invalid_client` | Client authentication failed | Fix client configuration/auth; never bypass |
| `invalid_grant` | Wrong/expired/used code, mismatched verifier, revoked refresh token | Do not retry endlessly with the same credential; restart the appropriate flow |
| `unauthorized_client` | Client is not permitted to use this grant | Review client registration and AS policy |
| `unsupported_grant_type` | Grant type is not supported | Do not simulate grants by arbitrarily tweaking form names |
| `invalid_scope` | Requested scope is invalid or unauthorized | Request valid scopes within the granted authority |

For client authentication via HTTP Basic, error responses and `WWW-Authenticate` must follow OAuth 2.0; some cases return `401 Unauthorized` instead of `400`. Never hardcode the assumption that every token error is HTTP 400.

**Errors must never echo raw `refresh_token`, `code`, `client_assertion`, or request bodies** in JSON error descriptions. Clients should log reason codes/correlation IDs rather than raw requests or responses.

### 11.1. `invalid_grant` differs from resource server errors

A token endpoint rejecting a refresh token or authorization code typically returns the OAuth error `invalid_grant`. A resource server rejecting an access token with a bad signature, issuer, expiry, or audience typically returns `401` with an appropriate Bearer error; a valid token with insufficient scope typically returns `403`.

Do not conflate the two layers:

```text
POST /oauth2/token -> invalid_grant: cannot issue new access token
GET /api/orders   -> invalid_token: access token is invalid
GET /api/orders   -> insufficient_scope: valid token but missing scope
```

## 12. Java: creating form-urlencoded payloads properly

A Java client can use a tested OAuth client SDK to avoid encoding, PKCE, and client authentication bugs. To understand how it works at the HTTP layer, use `java.net.http.HttpClient` and `URLEncoder` as follows.

### 12.1. UTF-8 form-encoding helper

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.stream.Collectors;

public final class OAuthFormEncoder {
    private OAuthFormEncoder() {}

    static String encode(Map<String, String> parameters) {
        return parameters.entrySet().stream()
            .map(e -> formValue(e.getKey()) + "=" + formValue(e.getValue()))
            .collect(Collectors.joining("&"));
    }

    private static String formValue(String value) {
        if (value == null) {
            throw new IllegalArgumentException("Form value cannot be null");
        }
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }

    public static void main(String[] args) {
        Map<String, String> form = new LinkedHashMap<>();
        form.put("grant_type", "client_credentials");
        form.put("scope", "reports:read reports:export");

        // For learning encoding only; client must still authenticate to AS.
        System.out.println(encode(form));
        // grant_type=client_credentials&scope=reports%3Aread+reports%3Aexport
    }
}
```

**Note:** the `main` example prints only a **credential-free** form to observe percent-encoding. **Never print forms containing codes, refresh tokens, or client secrets in production**, even to a console used solely for debugging. Java's `URLEncoder` is designed for form URL encoding, not for building JWTs or generic URIs.

### 12.2. Sending Authorization Code + PKCE with Java HttpClient

Example public client that already possesses a valid `authorizationCode` and `pkceVerifier`; both values must originate from a trusted flow:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;

public final class OAuthTokenClient {
    private final HttpClient httpClient = HttpClient.newHttpClient();
    private final URI tokenEndpoint =
        URI.create("https://auth.example.test/oauth2/token");

    public HttpResponse<String> exchangeAuthorizationCode(
        String authorizationCode,
        String pkceVerifier
    ) throws Exception {
        Map<String, String> params = new LinkedHashMap<>();
        params.put("grant_type", "authorization_code");
        params.put("code", authorizationCode);
        params.put("redirect_uri", "https://app.example.test/callback");
        params.put("client_id", "public-web-app");
        params.put("code_verifier", pkceVerifier);

        String form = OAuthFormEncoder.encode(params);

        HttpRequest request = HttpRequest.newBuilder(tokenEndpoint)
            .header("Content-Type", "application/x-www-form-urlencoded")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                form, StandardCharsets.UTF_8
            ))
            .build();

        // Do not log request, form, Authorization header, or response body.
        return httpClient.send(
            request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );
    }
}
```

This is an **instructional example**, not a complete production OAuth client. Add error handling, timeouts, JSON parsing, secure token storage, TLS policies, prevention of credential-carrying redirects, PKCE generation, and profile checks. For confidential clients, add **real registered client authentication**; never hardcode secrets in source code.

### 12.3. Avoid logging bodies on error handling

Anti-pattern example:

```java
// WRONG: both the request form and response may contain credentials.
log.error("oauth request={} response={}", form, tokenResponse.body());
```

Replace with a secret-free audit event:

```java
log.warn("oauth_exchange_failed grant_type={} http_status={} request_id={}",
         "authorization_code", tokenResponse.statusCode(), requestId);
```

Use `requestId` only from a controlled source, and never attach raw tokens or JSON responses to exception messages, MDC, tracing spans, or metric labels.

## 13. Spring WebClient: frameworks can encode forms automatically

With WebFlux or a Java application using Spring `WebClient`, `BodyInserters.fromFormData` lets the framework serialize to form-urlencoded.

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public class TokenExchangeClient {
    private final WebClient webClient = WebClient.builder()
        .baseUrl("https://auth.example.test")
        .build();

    public Mono<String> exchangeCode(
        String code,
        String verifier
    ) {
        return webClient.post()
            .uri("/oauth2/token")
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .accept(MediaType.APPLICATION_JSON)
            .body(BodyInserters.fromFormData(
                "grant_type", "authorization_code")
                .with("code", code)
                .with("redirect_uri", "https://app.example.test/callback")
                .with("client_id", "public-web-app")
                .with("code_verifier", verifier))
            .retrieve()
            .bodyToMono(String.class);
    }
}
```

This example demonstrates **public client/encoding only** and omits code/verifier generation and token verification. For confidential clients, choose Spring Security's OAuth client support (or a standard library) to handle registered client authentication and secure token storage. Returning a `String` body here merely illustrates the request/response; production code should parse responses into controlled types and **never log a `String` containing access/refresh tokens**.

### 13.1. Never use Spring form login in place of an OAuth token endpoint

Spring Security's `UsernamePasswordAuthenticationFilter` and HTML form login implement application session login; they **do not turn an endpoint into an OAuth 2.0 token endpoint**. An authorization server requires grant processors, client authentication, PKCE, consent, token issuance, and standard revocation.

Never convert `username/password` from a login form directly into an OAuth-style token response while bypassing the authorization server or issuance gates. The legacy Resource Owner Password Credentials Grant is **deprecated/must not be deployed in modern designs** per OAuth Security BCP (RFC 9700), because it breaks delegation boundaries and fails to accommodate many MFA mechanisms. Prefer Authorization Code + PKCE or another appropriate grant.

## 14. AS side: layered form parsing and grant validation

A secure token endpoint does more than turn a body into a `Map` and mint tokens. Validation pipeline:

```mermaid
flowchart TD
    A[POST /token over TLS] --> B{Valid Content-Type/form/UTF-8?}
    B -->|No| X[OAuth protocol error; issue no token]
    B -->|Yes| C{Valid parameters, no duplicates, valid types?}
    C -->|No| X
    C -->|Yes| D{Valid client authentication/binding?}
    D -->|No| X
    D -->|Yes| E{Grant type permitted and supported?}
    E -->|No| X
    E -->|Yes| F{Valid, unused code, verifier, or refresh grant?}
    F -->|No| X
    F -->|Yes| G{Authentication/consent/policy completed?}
    G -->|No| X
    G -->|Yes| H{Audience/resource/scope approved?}
    H -->|No| X
    H -->|Yes| I[Commit one-time state/rotation if needed]
    I --> J{Commit succeeded?}
    J -->|No| X
    J -->|Yes| K[Return JSON token response over TLS]
```

These steps represent a **generalized model** and do not imply every grant involves an authorization code or user interaction. For `client_credentials`, the code verification branch does not apply; for refresh, refresh token/rotation checks apply; for Device Flow, the grant must be approved by the user.

### 14.1. Pseudocode for safe form handling

```text
handleTokenRequest(httpRequest):
    require HTTPS and POST
    require Content-Type compatible with form-urlencoded
    params = strictFormParser.parseUtf8(httpRequest.body)
    reject malformed encoding, oversized body, duplicate parameters

    client = authenticateOrBindClient(httpRequest, params)
    require grant type allowed for client

    if grant_type == "authorization_code":
        check one-time code, redirect_uri and PKCE verifier
        check authorization and authentication completed
    else if grant_type == "refresh_token":
        check refresh token active, unrevoked, client-bound
        rotate atomically if required
    else if grant_type == "client_credentials":
        require authorized client authentication and grant
    else:
        validate supported extension grant or reject

    granted = authorizeScopeAudienceUnderCurrentPolicy(...)
    commit grant/rotation/usage state
    return JSON token response with no-store cache directives
```

**Do not build a production token endpoint from this pseudocode if a tested Authorization Server framework is available.** The pseudocode clarifies why the body must be parsed and validated per protocol before signing or issuing tokens.

### 14.2. Never trust `grant_type` before verifying client and policy

Because the form body is client-supplied, a client can easily submit:

```text
grant_type=client_credentials&scope=admin
```

The mere presence of `admin` or `client_credentials` grants no authority. The AS must verify whether the client is allowed to use that grant, resource, audience, and scope; otherwise, reject.

### 14.3. Replay prevention at the token endpoint

- Authorization codes must be short-lived, **single-use**, and bound to the right client, redirect URI, and PKCE challenge.
- Refresh tokens require stateful storage and revocation checks; if rotated, prevent two concurrent requests from consuming the same token.
- Device codes must be bound to the client/flow, expire properly, enforce polling intervals, and require completed authorization.
- Client assertions such as `private_key_jwt` must have valid lifetimes/audiences and replay protection per profile.
- Never allow a request body carrying the same credential to be replayed repeatedly to mint unauthorized tokens.

Form-urlencoded **does not** prevent replay by itself. That responsibility belongs to grant logic, token binding, and server-side state controls.

## 15. Secrets inside the form must be protected

Several form fields are credentials:

| Parameter | Secret/asset needing protection? | Risk if logged |
| --- | --- | --- |
| `code` | Yes | Could be exchanged for tokens if other bindings are bypassed |
| `code_verifier` | Yes in PKCE grant context | Lets an attacker defeat PKCE if they also obtain the code |
| `refresh_token` | **Highly sensitive** | Can request new access tokens |
| `client_secret` | **Highly sensitive** | Confidential client impersonation |
| `client_assertion` | Yes | Can be replayed or leak identity/claims if unprotected |
| `subject_token` / `actor_token` | Yes | May be a bearer credential in a token exchange flow |
| `grant_type` | Not a secret, metadata | Can be logged after evaluation |
| `scope` / `resource` | Usually not secret, but reveals permission structure | Log only with clear purpose and policy |
| `client_id` | Usually not secret, may relate to identity/tenant | Log according to policy |

**Never log the entire form body**, even when a code fails with `invalid_grant`. Rejected tokens might still be valid elsewhere in the system or tied to an active session.

### 15.1. Layers to inspect for logging

- **Client:** browser/mobile/CLI/backend HTTP interceptors, exceptions, debug logs.
- **Authorization server:** filters, controllers, OAuth libraries, token issuers, database audits.
- **Gateway/ingress/reverse proxy:** request/response body captures, query strings, headers.
- **APM/distributed tracing:** span attributes, baggage, logs, error captures.
- **Token stores and queues:** avoid serializing raw tokens into jobs, messages, or logs.
- **Support/troubleshooting:** never paste raw requests, responses, or secrets into issue trackers or chats.

Log only request ID, route template `POST /oauth2/token`, grant type, appropriate client ID, status, latency, and **reason codes** such as `INVALID_GRANT` or `CLIENT_AUTH_FAILED`. Avoid logging `Authorization`, `Cookie`, `Set-Cookie`, or form bodies.

### 15.2. TLS does not protect credentials once logged

TLS protects transit between TLS termination points, yet a proxy or server can **decrypt first and then log** data at the application layer. Prevent this at the logging source, restrict log access, and audit retention/exports. The best strategy is **never ingesting tokens into observability pipelines in the first place**.

## 16. Java and OAuth: handling refresh and logout

For a client storing a refresh token securely, the refresh procedure is:

1. Check whether refresh is needed; do not call the endpoint on every request if the access token is still valid.
2. Resolve the issuer's exact token endpoint.
3. Build a UTF-8 encoded form with `grant_type=refresh_token` and `refresh_token=...`.
4. Authenticate the client if required by the grant/client type.
5. Send an HTTPS POST with timeouts and without logging the body.
6. Parse the JSON response; if rotation returns a new refresh token, **persist the new value securely** per policy.
7. If `invalid_grant` is returned, stop any refresh loop; clear the invalidated credential and re-initiate the appropriate flow.

### 16.1. Do not confuse refresh with revoke

**Refresh**:

```text
POST /oauth2/token
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=FAKE_REFRESH_TOKEN
```

**Revocation** per RFC 7009:

```text
POST /oauth2/revoke
Content-Type: application/x-www-form-urlencoded

token=FAKE_REFRESH_TOKEN&token_type_hint=refresh_token
```

Both endpoints can use form-urlencoded payloads, yet they serve **different purposes**. Sending `grant_type=refresh_token` to the revocation endpoint does not automatically revoke, and sending `token_type_hint` to the token endpoint does not mint an access token.

The revocation endpoint requires client authentication/binding and responds per RFC 7009, typically returning **HTTP 200** even for invalid tokens to avoid leaking token status. Once a refresh token is revoked, the token endpoint must reject subsequent attempts to use it.

### 16.2. Deleting on the client does not guarantee AS revocation

If a client logs out merely by deleting its local refresh token, previously stolen copies can still be used. Logout requires **server-side revocation** scoped to the session/grant/token family, alongside local credential cleanup and access-token blocking policies when needed.

## 17. Token endpoint forms across browsers, mobile, and backends

### 17.1. Backend/confidential client

- Keep client secrets, private keys, and refresh tokens server-side or in a secret manager.
- Use an OAuth client library supporting the registered client authentication method.
- Send form bodies over HTTPS; enforce timeouts and disable sensitive HTTP request/response logging.
- Never allow external callers to supply arbitrary token endpoint URLs.

### 17.2. Browser/public client

- Use Authorization Code + PKCE as supported by the AS architecture.
- Never embed a client secret in JavaScript and call the client confidential.
- If the browser calls the token endpoint directly, the AS must support appropriate CORS policies; **CORS does not replace PKCE, grant validation, or client binding**.
- Consider a BFF when the product needs to keep refresh tokens server-side to shrink JavaScript exposure.
- Mitigate XSS, protect redirect URIs/state and token storage; never put tokens in URLs or analytics.

### 17.3. Native mobile/desktop

- Use the system browser and PKCE where appropriate; do not collect passwords directly in the app to exchange for tokens under legacy patterns.
- Protect code verifiers and refresh tokens with secure platform storage; never log network requests.
- Bind redirect URIs and callbacks per platform; handle deep links/app links securely.
- When a device is lost, ensure policy supports revoking the grant/refresh token at the AS.

### 17.4. Machine-to-machine

- Use Client Credentials or another AS-approved grant.
- Authenticate the client via securely managed secrets, assertions, or mTLS; never commit real secrets to repositories.
- Issue access tokens with narrow audience/scope, avoiding the assumption that a client token represents a human user.

## 18. Implementation mistakes and remediations

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Sending a JSON body instead of a form to a standard endpoint | AS fails to parse; protocol mismatch | Use form-urlencoded/UTF-8 |
| Sending `refresh_token` in the query string | Leaks into URLs, logs, and history | POST form body over TLS |
| Sending token requests via GET | Violates token endpoint rules; leaks credentials | Use POST |
| Passing raw `scope=read write` unencoded | Unencoded space breaks body format | Use a form encoder library |
| Leaving `+` unencoded in secrets | Parser decodes `+` as a space | Percent-encode as `%2B` |
| Double-encoding `redirect_uri` | Mismatch with authorization request | Encode exactly once at boundary |
| Duplicating `grant_type` or `code` | Different layers may pick different values | Reject duplicate parameters |
| Treating `client_id` as client authentication | Public client IDs can be spoofed | Enforce client binding, PKCE, and proper auth methods |
| Storing client secrets in SPA/mobile | Secrets can be extracted | Public client + PKCE; backend/BFF when needed |
| Logging form requests/JSON responses | Exposes codes/refresh/access tokens | Logging allowlist, audit log sinks |
| Returning tokens before MFA/consent finishes | Bypasses auth/authorization gates | Enforce grant issuance gating at AS |
| Allowing code reuse or skipping PKCE verification | Unauthorized code replay/exchange | Single-use codes, verifier, client/redirect binding |
| Accepting revoked refresh tokens | Mints unauthorized access tokens | Check AS state, rotation, and reuse detection |
| Trusting client-sent `scope` or `resource` | Privilege escalation / cross-audience use | AS issues per policy; RS validates audience/scope |
| Arbitrarily accepting mismatched `Content-Type` | Parser confusion and validation bypass | Strict parser contract; reject ambiguous input |
| Checking status 200 only without parsing JSON errors | Masks `invalid_grant`/`invalid_client` | Handle HTTP status + standard OAuth errors |
| Failing open when grant/introspection store errors | Issues tokens without verification | Fail closed |

## 19. Token endpoint test matrix

Assume the AS supports Authorization Code + PKCE, Refresh Token, and Client Credentials per policy:

| Test Case | Input | Expected Outcome |
| --- | --- | --- |
| Valid code exchange | POST form, unexpired code, matching verifier/client | JSON token response per grant |
| Reordered form fields | Same parameters in a different order | Not rejected solely due to ordering |
| Wrong Content-Type | `application/json` with JSON body | Rejected per contract; no token issued |
| GET instead of POST | `GET /oauth2/token` | No token issued |
| Missing `grant_type` | Form omits grant | `invalid_request` |
| Duplicate `grant_type` | Two fields with the same name | `invalid_request`/rejected |
| Unsupported grant | `grant_type=unknown` | `unsupported_grant_type` |
| Client not permitted for grant | `client_credentials` for disallowed client | `unauthorized_client` |
| Invalid client authentication | Invalid secret/assertion/mTLS | `invalid_client` |
| Public client with spoofed client ID | Valid syntax client ID not bound to code | Code exchange rejected |
| Already-used code | Same code submitted a second time | `invalid_grant` |
| Wrong PKCE verifier | Valid code, mismatched verifier | `invalid_grant` |
| Redirect URI mismatch | Value differs from code binding | Rejected |
| Revoked refresh token | `grant_type=refresh_token` | `invalid_grant` |
| Another client's refresh token | Form contains RT belonging to another client | No new token |
| Refresh requesting broader scope | Scope outside grant | No privilege escalation |
| Invalid resource indicator | Requests unpermitted API | Rejected or restricted per profile |
| Device Flow pending | `device_code` awaiting user | `authorization_pending`, no access token |
| Token Exchange invalid subject token | Forged/invalid `subject_token` | No new token |
| Literal `+` in form value | Encoded as `%2B` | AS receives literal plus sign |
| UTF-8 Unicode | Valid form value with multibyte characters | Decoded properly or rejected per schema, no mojibake |
| Double encoding | `%253A` instead of `%3A` | Does not repeatedly decode to "fix" client bug |
| Malformed percent escape | `%ZZ` or `%` | Rejected |
| Oversized body | Megabytes of unnecessary fields | Bounded without overloading server |
| Log/capture audit | Request carrying sentinel secrets | No raw secrets in app/proxy/APM logs |
| Grant store failure | Unable to read code/RT state | No token issued |
| Concurrent refresh requests | Same RT under rotation | No branching into unauthorized valid tokens |

### 19.1. Testing encoding with JUnit

```java
import static org.assertj.core.api.Assertions.assertThat;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;

class OAuthFormEncoderTest {
    @Test
    void mustEncodeSpacePlusAndReservedCharacters() {
        Map<String, String> data = new LinkedHashMap<>();
        data.put("scope", "orders:read orders:write");
        data.put("reference", "a+b&c");

        String encoded = OAuthFormEncoder.encode(data);

        assertThat(encoded).contains("scope=orders%3Aread+orders%3Awrite");
        assertThat(encoded).contains("reference=a%2Bb%26c");
        assertThat(URLDecoder.decode(
            "a%2Bb%26c", StandardCharsets.UTF_8
        )).isEqualTo("a+b&c");
    }
}
```

This test measures **form encoding only**. It does not prove PKCE, TLS, client authentication, or safe token responses; those must be verified separately at the integration layer.

### 19.2. Security integration testing

Beyond unit tests:

1. Use a **test authorization server** and valid PKCE codes generated from a real flow.
2. Observe the token request at a controlled test proxy: `POST` method, proper `Content-Type`, form body rather than JSON.
3. Verify the token endpoint rejects wrong verifiers/codes, reused codes, invalid client auth, and duplicate parameters.
4. Verify the AS never issues out-of-policy scopes/audiences, and the RS rejects tokens with wrong issuer/audience/token type.
5. Submit a revoked test refresh token and fire concurrent refresh requests to detect race conditions.
6. Inspect app logs, gateway logs, APM, and token endpoint telemetry: sentinel `code`, `refresh_token`, `client_secret`, and `access_token` values must not appear.
7. Test network retries/timeouts: ensure grants are not minted repeatedly and rotation is not bypassed.

## 20. Hands-on scenarios

### Exercise A — Fix a malformed request

Given the request:

```http
POST /oauth2/token?code=CODE_THU_NGHIEM HTTP/1.1
Content-Type: application/json

{"grant_type":"authorization_code","code_verifier":"VERIFIER_THU_NGHIEM"}
```

Rewrite it as a **POST form-urlencoded** request moving `code` into the body; add `client_id`, `redirect_uri`, and client authentication if required by the client type. Explain why both `code` and `verifier` must be protected from logging.

**Acceptance criteria:** no query parameters, UTF-8 form-encoded body, grant/client/PKCE aligned with the flow.

### Exercise B — Encode special characters

Given the values:

```text
scope = orders:read orders:write
reference = a+b&c
redirect_uri = https://app.example.test/callback?next=/orders
```

Write the form body manually, then compare against `URLEncoder.encode(value, UTF_8)`. Explain why `+` must become `%2B` and why `&` cannot remain unencoded inside a value.

**Acceptance criteria:** each value is encoded **once**, and the parser recovers the exact original strings upon decoding.

### Exercise C — Wrong grant and token type

A client sends:

```text
grant_type=refresh_token
refresh_token=FAKE_REFRESH_TOKEN
scope=payments:refund
```

The original grant only authorized `orders:read`. Explain why the AS cannot issue `payments:refund`, and why a refresh token cannot be used in place of an access token to call `payments-api`.

**Acceptance criteria:** scope cannot exceed the grant, audience must match the resource, and the token endpoint and RS have distinct roles.

### Exercise D — Client authentication

A confidential client sends its secret as `client_secret` in the body with debug logging enabled, producing a log entry like:

```text
POST /token payload=grant_type=client_credentials&client_secret=<SECRET_THAT>
```

Redesign this setup:

1. Use a registered client authentication method supported by the AS (HTTP Basic, `private_key_jwt`, or mTLS).
2. Never log headers or bodies containing credentials.
3. Manage credentials using a secret store.
4. Verify the client is permitted the grant, scope, and target API.

**Acceptance criteria:** do not treat Base64 in Basic as security encryption; TLS and secure secret sources remain mandatory.

### Exercise E — Device Flow awaiting user approval

A device holds a `device_code` and continuously sends `grant_type=...device_code` forms to the token endpoint. The user has not finished authenticating.

Describe the `authorization_pending` response, the polling interval/`slow_down` rules, and the condition under which the AS transitions to returning an access token JSON.

**Acceptance criteria:** never issue access tokens while authentication/authorization remains incomplete.

### Exercise F — Design an anti-leakage test suite

You have a token endpoint handling codes, refresh tokens, and client assertions. Create non-production sentinel strings, send successful and failing requests through the gateway, and verify:

- No sentinel appears in application logs, proxy logs, APM, or error traces.
- Logs still record request ID, grant type, HTTP status, latency, and error reason.
- Raw JSON token responses are never logged.
- Invalid tokens are not granted access merely because the form parsed cleanly.

**Acceptance criteria:** tests run through **real log sinks**, not just a single controller logger check.

## 21. Production deployment checklist

- [ ] Token endpoint enforces **HTTPS/TLS** and `POST`.
- [ ] Standard grants send request parameters as **`application/x-www-form-urlencoded` UTF-8**; never swap arbitrarily to JSON or query strings.
- [ ] A standard form encoder is applied **once** at the boundary; tested with spaces/`+`/`&`/Unicode/URIs.
- [ ] AS rejects malformed requests, duplicate parameters, and oversized bodies.
- [ ] `grant_type` is validated against grants registered for the client and supported by the AS.
- [ ] Appropriate client authentication/binding: public clients do not claim secrets; confidential clients protect secrets/private keys/certificates.
- [ ] Authorization Code + PKCE checks unused codes, client, redirect URI, and matching `code_verifier`.
- [ ] Refresh Token Grant checks active status, client binding, scope, rotation/reuse/revocation per policy.
- [ ] Client Credentials grants client-level authority only without assuming a user context.
- [ ] Extension grants (Device Flow/Token Exchange) match profile `grant_type` and parameters, never issuing tokens before grant approval.
- [ ] `scope`, `resource`, and `audience` in the form **are requests only**; AS approves permissions and RS verifies token audience/scope.
- [ ] Token responses use **JSON**, contain `token_type`/`access_token` and granted fields, and set `Cache-Control: no-store` and `Pragma: no-cache` per OAuth.
- [ ] Never log `code`, `code_verifier`, `refresh_token`, `client_secret`, `client_assertion`, `subject_token`, or token responses.
- [ ] Gateway, AS, clients, APM/tracing, and error handlers all enforce logging allowlists/redaction.
- [ ] Proper handling of `invalid_request`, `invalid_client`, `invalid_grant`, `unauthorized_client`, `unsupported_grant_type`, and `invalid_scope`.
- [ ] AS never issues tokens before mandatory authentication/consent/grants complete, or when state cannot be verified.
- [ ] Negative tests cover JSON bodies, GET, query secrets, duplicate forms, invalid PKCE, revoked refresh, replay, races, and logging.
- [ ] Resource server checks token type, issuer, signature/introspection, audience, lifetime, scope, and resource permissions; **never accepts refresh/ID tokens as access tokens**.

## 22. Self-check questions

**1. Does a standard token endpoint expect JSON or form-urlencoded in the request body?** For common OAuth 2.0 grants, request parameters are sent as **`application/x-www-form-urlencoded` UTF-8** in an HTTP POST. The token response is normally JSON.

**2. Does `Accept: application/json` mean the request body must be JSON?** No. `Accept` declares the desired response format; `Content-Type` declares the request body format.

**3. Why not send a refresh token in the query string?** Queries are easily logged, copied, cached, and recorded in history; a refresh token is a credential that must be protected.

**4. When form-encoding, how are spaces and plus signs handled?** Spaces typically become `+`; literal plus signs must be encoded as `%2B`.

**5. In PKCE, does `code_challenge` or `code_verifier` go in the token request?** `code_verifier`; `code_challenge` was sent earlier in the authorization request.

**6. Is `client_id` in the form enough to authenticate a confidential client?** No. Confidential clients require an AS-accepted client authentication method; public clients require proper grant/PKCE binding.

**7. Can Authorization Code Flow and Refresh Token Grant share the same token endpoint?** Yes. `grant_type` and the parameter set select the flow, while the AS enforces the corresponding policy and credentials.

**8. Can the JSON token response be passed directly as form input for the next request without encoding?** No. The client must extract the issued refresh token, construct a form-urlencoded refresh request, and protect credentials at rest and in transit.

**9. What does the token endpoint return while Device Flow is waiting for the user?** Errors such as `authorization_pending` per RFC 8628, never a usable access token.

**10. Does sending `scope=admin` force the AS to grant admin permissions?** No. The client merely requests it; the AS decides the granted scope based on client, grant, user, and resource.

**11. Why must the token endpoint reject duplicate parameter names?** To avoid parser ambiguity where different layers pick different values and create validation bypasses.

**12. Does HTTP Basic mean the client secret is securely encrypted?** No. Base64 is encoding, so TLS and secret management are mandatory; never log the `Authorization` header.

**13. Must a JWT access token used for calling APIs go into the token endpoint's form body?** No. A JWT access token is normally **returned in the JSON response** and presented to the RS via `Authorization: Bearer`; certain extensions like Token Exchange may pass a token as `subject_token` per profile.

**14. If a refresh token is revoked, what should the AS return when the client attempts a refresh?** Issue no new token and typically return `invalid_grant` per OAuth.

**15. Why is HTTPS alone insufficient to protect secrets in a form body?** After TLS termination, applications, proxies, or APM tools can still log the raw body if misconfigured.

**16. Does an `aud` mismatch at the resource server necessarily mean the token request form body had a syntax error?** No. The form may be syntactically valid while the AS issued the wrong resource or the client sent the wrong token; check both grant issuance and RS audience validation.

## 23. Related standards

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** token endpoint, `application/x-www-form-urlencoded` UTF-8, authorization codes, refresh tokens, client credentials, client authentication, and JSON token responses.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** `code_challenge`, `code_verifier`, and Authorization Code binding.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** access token usage at resource servers and URL token leakage risks.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint via form POST.
- **RFC 8628 — OAuth 2.0 Device Authorization Grant:** token endpoint polling, `device_code`, `authorization_pending`, `slow_down`.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** `resource` parameter for requesting tokens scoped to a specific resource.
- **RFC 8693 — OAuth 2.0 Token Exchange:** form parameters for the token exchange grant.
- **RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants:** JWT assertions in forms and client authentication.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting clients/grants/tokens, PKCE, and unsafe legacy grants.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** claims and verification of JWT access tokens at APIs.
- **OpenID Connect Core 1.0:** ID tokens, OAuth-based token responses, and OIDC constraints.

**Conclusion:** the token endpoint uses **HTTP POST + form-urlencoded UTF-8** to receive requests to issue or refresh tokens; **JSON is the standard response format**, while access tokens are presented to resource servers via separate mechanisms such as the Bearer header. The form body merely transports data: real security comes from **TLS, client/grant authentication, PKCE, scope/audience policies, replay protection, revocation, and zero credential logging**. Even a syntactically valid request must be rejected if the **client, grant, token, or granted permissions** are invalid.

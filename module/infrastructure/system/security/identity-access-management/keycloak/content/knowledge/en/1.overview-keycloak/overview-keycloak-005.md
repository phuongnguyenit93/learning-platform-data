# Flows Across User, Browser, Keycloak, and Resource API

When a user clicks "Log in," the browser may hop across several addresses before returning to the application. When the user clicks "View orders," the browser or backend sends an API call instead. These two interaction sequences serve different purposes: the first establishes identity and login state; the second accesses resources according to granted permissions.

This lesson builds a consistent, language-agnostic model for reading that flow. The main example uses OpenID Connect with Authorization Code and PKCE. This is an illustrative model: implementation details must follow the client type, protocol library, and Keycloak configuration of your environment.

## 1. Identify the Actors Before Reading the Flow

Suppose the system uses these illustrative addresses:

```text
Application: https://shop.example.test
Keycloak:    https://login.example.test
API:         https://api.example.test
Realm:       commerce
Client:      shop-web
```

The `.test` domain is used for illustration and does not represent a live service.

| Actor | Responsibility | Should not be confused with |
| --- | --- | --- |
| User | Initiates actions and completes authentication steps | A machine-to-machine HTTP client |
| Browser | Renders pages, holds cookies per browser policy, follows redirects | Authorization server or final permission decision point |
| Application/client | Starts login, processes protocol results, builds user experience | Just the visible UI layer |
| Keycloak | Authenticates or brokers authentication, manages sessions, issues protocol results | Automatic enforcer of all API business rules |
| Resource API | Verifies access permissions and handles resources | Login page or token endpoint |

In a web application with a backend, the client includes the server component. In an SPA, code running in the browser may assume the OIDC client role. Therefore, you must ask **which component handles the callback, exchanges the code, and holds tokens**, rather than merely saying "the frontend logs in."

## 2. Two Types of Communication Channels

### Browser-Mediated Channel

Redirects from the application to Keycloak and from Keycloak back to the application's callback pass through the user agent. The user can observe URLs and transition pages. Data crossing this channel can appear in history, logs, or browser tools if handled improperly.

An authorization code is designed to be short-lived and single-use in valid transactions. Even so, it remains sensitive login-transaction data: do not log it indiscriminately or treat code exposure as harmless.

### Direct Endpoint Channel

The client calls the token endpoint to exchange the code for tokens. For clients with a backend, this is typically a call from the application server to Keycloak over TLS. The browser does not need to receive the access token if the backend architecture keeps tokens server-side and only issues an application session to the browser.

With an SPA, code inside the browser itself may call the token endpoint via a supported mechanism. Hence "calling the token endpoint" does not always mean server-to-server. Whether a backend exists and whether the client can keep secrets must be explicitly established.

## 3. Full Flow Overview with an Application Backend

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as App Backend
    participant K as Keycloak
    participant R as Resource API
    U->>B: Open orders page
    B->>A: GET /orders
    A-->>B: Redirect to Keycloak login
    B->>K: Authorization request
    K-->>B: Authentication page or interaction
    U->>B: Complete authentication
    B->>K: Submit interaction result
    K-->>B: Redirect to callback with code and state
    B->>A: GET /oidc/callback?code=...&state=...
    A->>K: Exchange code with PKCE verifier and client auth when applicable
    K-->>A: Token response
    A->>A: Validate result and create app session
    A-->>B: App session cookie and orders page
    B->>A: Request data using app session
    A->>R: Call API with access token
    R->>R: Validate token and check order permissions
    R-->>A: Permitted data
    A-->>B: Rendered result
```

The diagram simplifies interaction steps and does not depict all anti-forgery mechanisms, session storage, or error handling. The key points to retain are **the callback receives the code**, **the token endpoint issues tokens**, and **the API accepts an appropriate access token**.

## 4. Step 1 — Application Starts a Login Transaction

The application detects no valid session, generates transaction data, and redirects the browser to the authorization endpoint. An illustrative request wrapped across lines for readability:

```http
GET /realms/commerce/protocol/openid-connect/auth?
    client_id=shop-web&
    response_type=code&
    scope=openid%20profile&
    redirect_uri=https%3A%2F%2Fshop.example.test%2Foidc%2Fcallback&
    state=RANDOM_TRANSACTION_STATE&
    nonce=RANDOM_NONCE&
    code_challenge=BASE64URL_SHA256_OF_VERIFIER&
    code_challenge_method=S256
Host: login.example.test
```

This is an explanatory parameter representation, not a ready-to-send raw request. Random values must be generated using a cryptographic random source, bound to the current transaction, and validated according to the protocol.

| Parameter | Meaning in the example |
| --- | --- |
| `client_id` | Identifies the client registration in Keycloak |
| `response_type=code` | Requests the Authorization Code Flow |
| `scope=openid` | Indicates an OIDC request |
| `redirect_uri` | Registered and permitted callback address |
| `state` | Binds the response to the initiated application transaction |
| `nonce` | Value binding the authentication request to the ID token; must be verified when used |
| `code_challenge` | Value derived from the PKCE verifier to bind the code exchange step |

The client must store transaction state securely as fits the architecture. Do not include `client_secret` in the login URL. Do not place the PKCE verifier in the authorization request; this step only sends the challenge.

Keycloak's endpoints can be obtained from the discovery document at `/realms/{realm}/.well-known/openid-configuration`. The document publishes the authorization endpoint, token endpoint, and related protocol metadata. See [Keycloak OIDC layers](https://www.keycloak.org/securing-apps/oidc-layers).

## 5. Step 2 — Browser Interacts with Keycloak

Keycloak processes the request for the registered client. If no suitable session exists, the server requires authentication per the configured flow: password, MFA, passwordless method, or redirect to a linked IdP.

In this redirect flow, the application does not need to collect the Keycloak password. The user enters credentials at the designated authentication endpoint. The browser must still ensure it is connecting to the proper trusted origin; a page that looks like a login page is not proof of server authenticity.

If an SSO session already exists and satisfies requirements, Keycloak can complete this step without re-entering credentials. However, policies, re-authentication requirements, or required actions may trigger additional interaction.

In the case of an external IdP link, the flow can become:

```text
Application → Keycloak → External IdP → Keycloak → Application callback
```

The application still needs to validate the result issued by Keycloak per its integration contract. Do not directly trust a response from an external IdP that is not bound into a configured trust relationship.

## 6. Step 3 — Callback Receives the Result via Browser

When the request succeeds, the browser is redirected back to the allowed callback:

```http
GET /oidc/callback?code=ONE_TIME_CODE&state=RANDOM_TRANSACTION_STATE
Host: shop.example.test
```

The client must treat the callback as an untrusted input endpoint until protocol checks finish. Match the transaction, state, and errors using your OIDC library; do not open a login session merely because the query string contains `code`.

The client must also handle failure responses, such as when the user cancels or the server returns an error. Do not attempt to exchange an `error` value as a code and do not enter an infinite redirect loop.

An authorization code is an intermediate result, not an access token. It does not tell the API that the caller is permitted to read orders. The browser is only transporting the code to where the client registered to receive responses.

## 7. Step 4 — Client Exchanges the Code at the Token Endpoint

The client sends the code to Keycloak over a TLS connection. Example request body, formatted for readability:

```http
POST /realms/commerce/protocol/openid-connect/token
Host: login.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=shop-web&
code=ONE_TIME_CODE&
redirect_uri=https%3A%2F%2Fshop.example.test%2Foidc%2Fcallback&
code_verifier=ORIGINAL_RANDOM_VERIFIER
```

A confidential client must also authenticate using its registered method; the example above intentionally does not assume a specific method. A public client does not gain the ability to keep a secret just by embedding a string in UI code.

PKCE binds the code exchange to the party holding the verifier matching the transaction's challenge. It does not replace redirect URI validation, secure transaction handling, or protecting the browser from malicious scripts.

A successful token response may include:

| Value | Primary consumer | Purpose |
| --- | --- | --- |
| `id_token` | OIDC client | User authentication result and related claims |
| `access_token` | Client sent to API/resource server | Resource access within granted scopes |
| `refresh_token`, when issued | Client at token endpoint | Request new tokens per policy |
| `expires_in` | Client | Access token lifetime info in the response |

The client must validate the ID token and protocol result according to the applicable profile, including constraints such as issuer, audience, expiration, and nonce when sent. The structure and processing steps of the Authorization Code Flow are defined in [OpenID Connect Core, Section 3.1](https://openid.net/specs/openid-connect-core-1_0.html#CodeFlowAuth).

## 8. Step 5 — Application Creates Its Own Session

In a backend model, the application typically keeps tokens server-side and returns an application session cookie to the browser. Cookies must be designed with appropriate protective attributes, lifetimes, and anti-CSRF mechanisms. `SameSite` configuration must be compatible with the actual login flow; do not pick a value mechanically and ignore broken callbacks.

Three artifacts have different scopes:

```text
Keycloak session cookie → sent by the browser per Keycloak's origin/domain/path
App session cookie      → used within the application's scope
Access token            → sent intentionally by the client to the appropriate API
```

Keycloak's cookie is not a cookie for every business API to read. If the backend calls an API using an access token, the API validates that token; it does not need to receive the browser's SSO cookie.

The existence of an application session also does not prove that tokens held by the backend are still valid. The application must manage expiration, refresh failures, and session termination states.

## 9. Step 6 — API Verifies and Processes the Resource

A typical business request:

```http
GET /orders/123
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN
```

The API must complete two layers of checks before returning data:

1. **Accept the access credential**: the token is of the right type, right issuer, matches the audience, is still valid, and is verified by the designed mechanism.
2. **Permit the specific action**: the caller has permission to read this order, belongs to the right tenant or owner, and violates no business conditions.

If the access token is a JWT and the API is configured for local verification, the API can use trusted public keys cached from JWKS. Calling Keycloak on every request is not strictly necessary. If the system uses introspection or remote evaluation, you must account for latency, availability, and the contract of that mechanism.

A token with a valid signature must still be rejected if it is intended for another API. A completely valid token may still not be allowed to read `/orders/123` when the order belongs to a different user or tenant.

Do not send a refresh token instead of an access token to the API. Do not log the full `Authorization` header for error diagnosis.

## 10. How the Flow Changes by Client Architecture

| Model | Who receives callback and exchanges code? | Where do tokens usually live? | Path to the API |
| --- | --- | --- | --- |
| Web with backend/BFF | Application backend | Server-side per session design | Browser calls backend; backend calls API |
| SPA using OIDC directly | Client code in browser | In browser environment per library mechanism | Browser sends access token to API |
| Mobile app | On-device client using user agent per protocol model | Appropriate device secure storage | App calls API |
| Automated service | No user-login callback in Client Credentials | Service process | Service sends token to API |

For SPAs, CORS is a browser policy controlling whether JavaScript can read responses across origins. CORS does not replace authentication or authorization at the API; tools outside the browser can still send requests.

With a backend/BFF, keeping tokens out of the browser does not automatically eliminate all risks. Session cookies, CSRF, XSS, and backend protection must still be addressed.

With Client Credentials, there is no human user clicking log in. The API must distinguish workload identities from human identities and must not assume a service token represents a specific employee.

## 11. Failure Points and Where to Observe

| Symptom | First area to inspect | Appropriate observability data |
| --- | --- | --- |
| Cannot reach login page | DNS, TLS, Keycloak URL, or proxy | Hostname, connection error code, correlation ID |
| Keycloak rejects login request | Client, redirect URI, protocol parameters | Error code and permitted configuration, without copying credentials |
| Callback mismatches transaction | State, transaction cookie, multiple open tabs, session | Internal transaction ID and timestamp |
| Code exchange fails | Reused/expired code, PKCE, redirect URI, client authentication | Token endpoint error code and sanitized transaction trace |
| API returns 401 | Missing/invalid/expired token, issuer, audience, keys | Controlled verification reason, without logging raw tokens |
| API returns 403 | Permissions, tenant, resource ownership, policy | Internal principal, operation, resource, and decision outcome |
| Logged out, yet API still accessible | Token lifetime, app session, how API validates | Token expiration and status of associated sessions |

Do not fix issues by disabling signature verification, dropping audience checks, or allowing every redirect URI. Such adjustments may mask symptoms while destroying the trust boundaries of the flow.

## 12. Exercise: Tracing the Flow from Evidence

Draw a diagram containing the browser, application, Keycloak, and API, then mark:

1. Which requests are sent by the browser and which are sent by the backend?
2. Where are user credentials entered?
3. Who generates and who validates `state`, `nonce`, and the PKCE verifier?
4. Where does the code travel; where are tokens held?
5. Which cookies go to the application, and which go to Keycloak?
6. Does the API validate tokens using local keys or a remote mechanism?
7. Which conditions cause an already logged-in user to be denied reading a resource?
8. During a temporary Keycloak outage, which requests can still be served and which require reconnecting?

Try swapping Authorization Code with ID token in the API call on your diagram: if the model still treats them as arbitrarily interchangeable values, revisit the contract between client and resource server. A sound flow must clarify the purpose, recipient, and verification point of each artifact from end to end.
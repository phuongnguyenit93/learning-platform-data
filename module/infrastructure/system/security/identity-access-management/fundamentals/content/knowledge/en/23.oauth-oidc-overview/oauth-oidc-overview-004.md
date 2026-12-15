# Client in OAuth and OpenID Connect

## 1. Client Is the Application Requesting Authorization

In OAuth, the **client** is the application obtaining an access token to call a protected resource. The application can act on a user's delegation or, in an appropriate flow, under its own identity. Client is not synonymous with the user, browser, or target API. It is a **protocol role**. [RFC 6749, Section 1.1](https://www.rfc-editor.org/rfc/rfc6749.html#section-1.1).

Consider a situation where an employee opens a training portal to view courses:

| Component in the scenario | Role |
|---|---|
| Employee | User using the application; resource owner in this delegation example |
| Training portal | Client requesting tokens and calling the course API |
| Enterprise IAM service | Authorization server; also the OpenID Provider if providing OIDC |
| Course API | Resource server protecting data |
| Browser | Interaction environment; may merely transport redirects, or run the client itself if the app is an SPA |

A backend can also hold multiple roles. When receiving calls with a token, it plays the resource server role; when requesting a token to call another service, it plays the client role. Roles must be identified **per interaction**, rather than attaching a single label to the entire system.

## 2. Public Client and Confidential Client

Classification is based on the ability to protect client authentication credentials in the deployment environment:

| Type | Characteristics | Typical example |
|---|---|---|
| **Public client** | Cannot keep credentials used for client authentication confidential and trustworthy | SPA running directly in the browser |
| **Confidential client** | Can protect credentials or use another secure client authentication mechanism | Backend running in controlled infrastructure |

`client_id` only identifies the application at the authorization server; it is not a secret and does not by itself prove the sender is the genuine application. Having a `client_secret` field in configuration also does not automatically turn an application into a confidential client. [RFC 6749, Sections 2.1–2.2](https://www.rfc-editor.org/rfc/rfc6749.html#section-2.1).

Native applications distributed to users must generally be treated as public clients: a shared secret embedded in an installation package can be extracted. When performing sign-in, native apps use an external browser or an appropriate system browser mechanism, rather than collecting passwords directly in an embedded UI controlled by the app. [RFC 8252, Sections 4 and 8.5](https://www.rfc-editor.org/rfc/rfc8252.html#section-4).

### Example Decision Based on Where Tokens Are Handled

The development team has two options for the training portal:

- **Direct SPA:** JavaScript receives the OAuth result and holds tokens to call APIs. The client boundary lies in the browser; a secret cannot be tucked into a bundle and treated as confidential.
- **Backend for Frontend (BFF):** the backend handles the callback, keeps credentials and tokens; the browser uses a session with the backend. The backend portion can be operated as a confidential client if credentials can be controlled.

These are two illustrative architectural choices. A BFF still needs to protect cookies, sessions, and requests from the browser; moving tokens to the server does not solve all web application security concerns on its own.

## 3. Client Registration Creates a Configuration Contract

The authorization server needs to know which application is participating, where responses go, and which mechanisms it is permitted to use. Metadata typically includes application name, `redirect_uris`, `grant_types`, `response_types`, requested scopes, and `token_endpoint_auth_method`. Depending on the system, administrators create registrations beforehand or use Dynamic Client Registration. [RFC 7591, Section 2](https://www.rfc-editor.org/rfc/rfc7591.html#section-2).

Example metadata of a public client after registration; this is illustrative data, not a configuration file for a specific product:

```json
{
  "client_id": "training-spa-prod",
  "client_name": "Training Portal SPA",
  "redirect_uris": [
    "https://learn.example.com/oauth/callback"
  ],
  "grant_types": ["authorization_code"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "none",
  "scope": "openid profile courses.read"
}
```

`none` describes that the client does not authenticate using a credential at the token endpoint; it does not mean every token request is accepted. Registered `scope` is also not proof that permissions have been granted for every user.

In this example, the operations team should create separate registrations for `training-spa-dev`, `training-spa-prod`, and `training-admin-prod`. Each registration has a clear owner and purpose. That way, an experimental change in the development environment does not accidentally open an extra callback for the production admin portal.

Redirect URIs must be checked using exact matching rules; standard exceptions for the port of a native app's loopback redirect are not license to use arbitrary wildcards. A client's callback must also not become an open redirect to any URL supplied by input. [RFC 9700, Section 2.1](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.1).

## 4. What Does the Client Do in Authorization Code with PKCE?

PKCE binds the authorization code exchange to a `code_verifier` value generated by the client for that transaction. The client sends the derived `code_challenge` when requesting the code, then sends the verifier when exchanging the code. With the `S256` method:

```text
code_challenge = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))
```

The verifier must be randomly generated using a cryptographic source, kept specific to the transaction, and never hardcoded in source code. The authorization server matches the two steps to prevent an attacker who only obtains the code from exchanging it for tokens. [RFC 7636, Section 4](https://www.rfc-editor.org/rfc/rfc7636.html#section-4).

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant A as Authorization Server
    participant R as Course API
    U->>C: Open feature requiring sign-in
    C->>C: Generate state, verifier, and challenge
    C->>A: Redirect to request code with challenge
    A->>U: Authenticate and process authorization grant
    A-->>C: Callback containing code and state via browser
    C->>C: Match pending transaction
    C->>A: Exchange code with verifier
    Note over C,A: Confidential client also authenticates client
    A-->>C: Return tokens
    C->>R: Call API with access token
    R-->>C: Return permitted data
```

Public clients must use PKCE; confidential clients are also recommended to use it. In the illustrative design, always use `S256` together with a random `state` bound to the transaction and verify it when the callback returns. PKCE does not replace client authentication, and client authentication does not replace PKCE. [RFC 9700, Section 2.1.1](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.1.1).

Example: Minh opens two tabs to sign in to the training portal. The client must store two separate transactions, rather than placing a single global verifier and letting the second tab overwrite the first. When the callback returns, the client retrieves the matching transaction, validates the response, completes it once, and discards the temporary state. This applies transaction binding to a multi-tab scenario, not a reason to reuse a single PKCE value.

## 5. Distinguishing Client Authentication, User Authentication, and Authorization

The following three questions must be resolved separately:

| Question | Example in the training portal |
|---|---|
| Which application is exchanging the token? | Training portal backend proves client identity with its registered credential |
| Who is signing in? | IAM authenticates Minh with password and MFA |
| What is this request allowed to do? | API decides whether Minh is permitted to read courses of that department |

With `private_key_jwt`, the client signs a JWT assertion with a private key and uses the assertion to authenticate at the token endpoint. The assertion has an audience, expiration, and corresponding validation conditions; it is neither the user's ID token nor an access token for calling APIs. The private key must be protected, while the verifying side uses a trusted public key. [RFC 7523, Sections 2.2 and 3.2](https://www.rfc-editor.org/rfc/rfc7523.html#section-2.2).

In deployments that support them properly, asymmetric methods such as `private_key_jwt` or mutual TLS are recommended for client authentication. [RFC 9700, Section 2.5](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.5).

Situation to avoid: the backend authenticates the client successfully and then concludes every employee using the backend has administrative privileges. That credential only proves the application side according to the established mechanism. Policies for individual users and individual resources still must be evaluated separately.

## 6. When Using OIDC, the Client Is Also a Relying Party

In OpenID Connect, the client is called a **Relying Party (RP)**: an application that relies on the authentication result of an OpenID Provider. An OIDC request includes the `openid` scope; the ID token provides the authentication result to the client. Access tokens are used to access resources according to those resources' protocols. Do not use an ID token in place of an access token to call an API. [OpenID Connect Core, Sections 1 and 2](https://openid.net/specs/openid-connect-core-1_0.html#Introduction).

When processing an ID token, the client must verify the trusted issuer, that the audience includes its own `client_id`, expiration, and cryptographic conditions per secure configuration. If `nonce` was sent, the corresponding claim must be matched. Simply Base64-decoding to read the payload does not verify a token. Use an OIDC library that implements the full validation rules. [OpenID Connect Core, Section 3.1.3.7](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation).

Example: an ID token with `aud=training-spa-prod` cannot implicitly be accepted by the admin portal as a sign-in result intended for `training-admin-prod`. Having the same employee and the same IAM does not erase the boundary between two applications.

## 7. Clients Must Handle Tokens as Privileged Data

With bearer access tokens, any party holding the token can use it within the scope the token permits. Tokens must be protected in storage and transit; use TLS, send via the `Authorization: Bearer ...` header when supported by the API, and avoid leaking tokens into URLs or logs. Refresh tokens are not tokens to send to business APIs. [RFC 6750, Sections 2 and 5](https://www.rfc-editor.org/rfc/rfc6750.html#section-2).

Example request from client to API:

```http
GET /courses/enrolled HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
```

In the training portal, token storage choices must match the architecture. If the backend holds tokens, logging the entire token response still defeats the protective boundary. If JavaScript holds tokens, malicious code running in the same context can cause severe consequences. Do not choose a storage location merely because it is convenient for a single read call.

Clients should also not request overly broad permissions for small features. For example, a course-viewing screen only needs read permission; adding content-editing permission just in case it might be used later means an incident on this screen can have much wider impact.

## 8. Managing Clients in the IAM Lifecycle

For an organization, a client is an object requiring long-term governance. The following management record can be applied to the training portal:

| Management attribute | Example |
|---|---|
| Owner | Learning Platform team |
| Purpose | Learner sign-in and reading courses |
| Environment | Production |
| Approved callback | `https://learn.example.com/oauth/callback` |
| Required permissions | List serving current features |
| Credential, if any | Storage location, accountable person, and rotation schedule |
| When decommissioned | Revoke related grants, handle credentials, and delete registration per process |

Incident example: the development team changes the learning portal domain name but forgets to remove the old callback. A record with an owner and review schedule helps spot configurations no longer serving any feature. When handling a leaked secret incident, credentials, tokens, and related sessions must all be reviewed according to the system's capabilities; simply rotating one configuration string is not enough to conclude all old access has ceased.

## 9. Self-Check with a Scenario

A project team wants to share the learner SPA's `client_id` with the admin backend, place a secret in JavaScript, and use an ID token to call the exam scores API. Three separate issues must be pointed out:

1. Two components with different purposes and deployment boundaries need separate registration evaluations; sharing makes limiting permissions and tracing harder.
2. A secret in JavaScript cannot provide confidential credential storage capability for an SPA.
3. An ID token intended for a client does not replace the access token required by the exam scores API.

A clear design must answer: which client requests the token, which component holds the token, which user is authenticated, who the token is intended for, and which policy the API relies on to allow the operation. That is the foundation for connecting OAuth/OIDC with the principle of least privilege in IAM.

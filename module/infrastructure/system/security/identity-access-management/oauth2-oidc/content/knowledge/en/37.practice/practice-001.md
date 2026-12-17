# Drawing OAuth and OIDC Flows for a Sample Application

This practice asks you to design and draw the login, authorization, and API calling flows for an order management application. The goal is to show who authenticates the user, who issues tokens, which token is sent to the API, what the API verifies, and where permissions are decided. The diagrams need to show both the success flow and the critical security boundaries.

OAuth 2.0 solves **resource access delegation**: the client requests permissions and receives an access token to call a resource server. OpenID Connect (OIDC) adds an **authentication** layer on top of OAuth 2.0: the client uses a verified ID token to know which subject at which issuer the login event is bound to. The two goals are related but not identical. Authenticating a user with OIDC does not automatically give the access token permission on every API; having an access token does not by itself prove the user logged in via OIDC.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, this practice connects authorization code, PKCE, state, nonce, scope, access token, ID token, resource server, session, refresh, and logout into an auditable design. The scope applies to web, mobile, and service applications; the diagrams and examples do not depend on Java, Spring, or Spring Security.

## 1. Sample Application Context

You are assigned to design **Order Desk**, an application for employees to view and manage enterprise customer orders. The system has the following components:

| Component | Role | Responsibilities |
|---|---|---|
| Browser | Employee web UI | Displays pages and sends requests to the BFF; does not hold a client secret |
| Order Desk BFF | Backend for Frontend and OIDC relying party | Initiates login, maintains the web session, stores tokens server-side, and calls APIs on behalf of the browser |
| Identity Provider (OP/AS) | OpenID Provider and Authorization Server | Authenticates users, handles consent/policy, and issues codes/tokens |
| Orders API | Resource server | Verifies access tokens and decides read/update order permissions |
| Customer API | Another resource server | Provides customer data according to its own audience/scope |
| Fulfillment Worker | Background workload | Calls the shipping API using a service identity, does not impersonate employees |
| Audit Service | Activity logging service | Receives audit events with sensitive data redacted |

Employees use the browser to log in and operate. The BFF calls the Orders API and Customer API on behalf of the browser. The Fulfillment Worker runs in the background to update delivery status. The worker has its own workload identity; it does not use an employee's ID token or the browser's refresh token.

### Business Requirements

- Employees must log in with an enterprise account.
- Employees can view orders they are permitted to access.
- A group of employees is permitted to update order status.
- Customer data is only retrieved when the business workflow requires it and appropriate permissions exist.
- The Fulfillment Worker is permitted to update delivery status, and must not read customer profiles outside its scope of work.
- When a user logs out, their web session must end; new access must follow the current session/token state.

### Technical Assumptions

- The BFF is a confidential client because credentials are held server-side.
- The BFF uses the Authorization Code Flow with PKCE `S256` and the OIDC scope `openid`.
- The browser receives the BFF's session cookie; access tokens and refresh tokens are kept server-side.
- The Fulfillment Worker uses the Client Credentials Grant with appropriate client authentication.
- The access token may be JWT or opaque. The diagram must explicitly state the choice and how the Orders API verifies it.
- Each API has its own resource/audience; a single broad token must not be used for all services.

## 2. Learner Tasks

Create a set of diagrams and design notes for Order Desk. You need to demonstrate:

1. Architecture and trust boundary diagram of the Browser, BFF, OP/AS, resource servers, and workload.
2. OIDC Authorization Code employee login flow from initiation until the BFF creates a session.
3. Orders API call flow using an access token and the authorization step at the API.
4. Client Credentials flow of the Fulfillment Worker.
5. Refresh and logout flows, including access token revocation limitations.
6. Key failure cases: invalid state, invalid PKCE verifier, invalid ID token, access token with wrong audience/scope, and expired or reused refresh token.

For each arrow in the diagrams, note at least: **sender, receiver, front-channel/back-channel, data or credential transmitted, and the party responsible for verification**. If a step does not apply, explicitly state why.

## 3. Distinguishing OAuth 2.0 and OIDC Before Drawing

Fill out the following table using the terminology of the sample application:

| Question | OAuth 2.0 | OpenID Connect |
|---|---|---|
| Goal | Delegate client access to a resource | Authenticate the user and convey the authentication result to the client |
| Key credential | Access token; possibly a refresh token | ID token along with required OAuth components; may call UserInfo with an access token |
| Primary recipient | Resource server receiving the access token | OIDC client receiving and verifying the ID token |
| Permission scope | Scope/resource/audience and API policy | `openid` activates OIDC; other OIDC scopes request corresponding claims |
| What must not be inferred | An access token is not inherently proof of login for the client | An ID token is not an access token to call the Orders API |

In Order Desk, the OP authenticates the employee and returns an ID token to the BFF. The BFF verifies the ID token to create an application session. The BFF uses an access token intended for the Orders API when calling the API. The Orders API does not use the ID token to decide permission to read orders.

## 4. Step 1 — Draw the Architecture and Trust Boundaries

First, draw the components and mark the trust zones. The browser is an untrusted environment: the user can control the device, extensions, or browser content. The BFF is a backend operated by the organization. The OP/AS is an independent trust domain. The Orders API and Customer API must independently verify tokens and access permissions; do not trust a request merely because it passes through the BFF.

```mermaid
flowchart LR
    subgraph UserZone[User device - untrusted]
        B[Browser]
    end
    subgraph AppZone[Order Desk application domain]
        F[Order Desk BFF]
        A[Audit Service]
    end
    subgraph IdentityZone[Identity domain]
        OP[OIDC Provider / Authorization Server]
    end
    subgraph ResourceZone[API domain]
        O[Orders API]
        C[Customer API]
    end
    subgraph WorkloadZone[Workload domain]
        W[Fulfillment Worker]
    end
    B <-->|HTTPS: app session cookie| F
    B <-->|Browser redirect: authorization request/response| OP
    F <-->|Back-channel HTTPS: code/token/refresh| OP
    F -->|Access token for orders audience| O
    F -->|Access token for customer audience| C
    W <-->|Client authentication and access token| OP
    W -->|Access token for fulfillment API| O
    F -->|Audited business event| A
    O -->|Audit event| A
```

### Mandatory Notes on the Diagram

- The browser does not contain the BFF's client secret or shared private key.
- The browser holds the BFF's session cookie; the cookie needs `Secure`, `HttpOnly`, appropriate `SameSite`, and CSRF protection.
- The BFF holds tokens server-side, restricts access to the token store, and does not return refresh tokens to the browser.
- The BFF uses an access token with the right audience for each API.
- Resource servers verify tokens and check permissions on each resource.
- The Fulfillment Worker has its own client registration and permissions, and does not use a user identity.
- All channels between components use TLS; back-channel communication uses client authentication when required by the endpoint.

## 5. Step 2 — Draw the OIDC Authorization Code Flow for Browser and BFF

The BFF is the OIDC client. When an employee selects "Sign in", the BFF creates a new transaction containing `state`, `nonce`, `code_verifier`, and `code_challenge`. The BFF stores the transaction server-side, then returns a redirect to send the browser to the OP's authorization endpoint.

```mermaid
sequenceDiagram
    actor U as Employee
    participant B as Browser
    participant F as Order Desk BFF
    participant OP as OIDC Provider / AS
    U->>B: Open Order Desk and choose sign in
    B->>F: GET /login
    F->>F: Generate state, nonce, code_verifier
    F->>F: Compute code_challenge = S256(verifier)
    F->>F: Store login transaction with TTL
    F-->>B: 302 to authorization endpoint
    B->>OP: Authorization request (front-channel)
    OP->>U: Login/MFA/consent per policy
    U->>OP: Complete authentication
    OP-->>B: Redirect callback with code + state
    B->>F: GET /oidc/callback?code=...&state=...
    F->>F: Verify state and one-time transaction
    F->>OP: POST /token with code + verifier (back-channel)
    OP->>OP: Verify code, client, redirect URI, PKCE
    OP-->>F: ID token + access token (+ refresh token if issued)
    F->>F: Verify ID token and nonce
    F->>F: Create RP session, store tokens server-side
    F-->>B: Set-Cookie session; redirect into application
```

### Illustrative Authorization Request

```http
GET /authorize?
  response_type=code&
  client_id=order-desk-bff&
  redirect_uri=https%3A%2F%2Forders.example.org%2Foidc%2Fcallback&
  scope=openid%20profile%20orders.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: id.example.org
```

This is a simplified example. If the implementation uses PAR/JAR, the request may be pushed via back-channel or packaged as a Request Object according to the profile. Do not put the client secret, access token, or refresh token into the authorization URL.

### Illustrative Token Request

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: CLIENT_AUTHENTICATION

grant_type=authorization_code&
client_id=order-desk-bff&
code=REDACTED_AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Forders.example.org%2Foidc%2Fcallback&
code_verifier=REDACTED_ORIGINAL_VERIFIER
```

`CLIENT_AUTHENTICATION` is a placeholder for the registered method, such as `private_key_jwt`, mTLS, or a client secret kept server-side. Do not copy this literal placeholder into a real request.

## 6. Step 3 — Specify ID Token Verification Responsibilities

After the token response, the BFF must not merely decode the payload and trust the claims. The BFF must verify the ID token according to OIDC Core and the trusted issuer configuration.

| Check | What to verify | If failed |
|---|---|---|
| Signature | Valid signature using a trusted key from the configured issuer's JWKS | Reject login |
| `iss` | Exact match with the expected issuer | Reject token from another issuer |
| `aud` | Contains the BFF's client ID; handle `azp` when applicable | Reject token not intended for the client |
| `exp` | Token is not expired per clock-skew policy | Reject and do not create a session |
| `iat` | Issued-at timestamp is valid per policy | Reject anomalous token |
| `nonce` | Matches the nonce of the pending transaction | Reject misbound/replayed ID token |
| `sub` | Present and interpreted within the issuer's namespace | Do not link by email alone |

Redacted example of an ID token payload:

```json
{
  "iss": "https://id.example.org",
  "sub": "employee-1042",
  "aud": "order-desk-bff",
  "iat": 1796374800,
  "exp": 1796375400,
  "nonce": "RANDOM_NONCE_FROM_LOGIN_TRANSACTION",
  "email": "staff@example.org",
  "email_verified": true
}
```

The ID token confirms authentication information per issuer. The BFF should identify the user by `(iss, sub)`. Email is a profile attribute, not a durable linking key, and does not by itself prove the user has permission to access all orders.

## 7. Step 4 — Draw the Orders API Call Flow

After verifying the ID token, the BFF creates a local session and uses the access token intended for the Orders API to call the API. The browser only sends the BFF's session cookie; OAuth tokens do not need to appear in JavaScript/browser storage.

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as Order Desk BFF
    participant O as Orders API
    B->>F: GET /orders with session cookie
    F->>F: Verify RP session and CSRF if state-changing request
    F->>F: Retrieve access token for Orders API
    F->>O: GET /orders Authorization: Bearer access_token
    O->>O: Verify issuer, signature/introspection, audience, exp
    O->>O: Check scope and per-order permissions
    O-->>F: Return only permitted orders
    F-->>B: Render/JSON response per session
```

If the system uses DPoP-bound access tokens, the BFF must send the appropriate proof and the resource server must verify the proof alongside the token. If opaque tokens are used, the Orders API can introspect with the AS. Clearly note the choice in the diagram; do not draw a single token as both JWT and opaque.

### Example Access Token for the Orders API

```json
{
  "iss": "https://id.example.org",
  "sub": "employee-1042",
  "aud": "https://api.example.org/orders",
  "scope": "orders.read orders.update",
  "client_id": "order-desk-bff",
  "exp": 1796375400
}
```

The payload is illustrative only. The API needs to verify the access token according to the actual profile. If the token is a JWT per RFC 9068, it must comply with the JWT access token profile; if opaque, use introspection or the mechanism published by the AS. Do not infer `aud` or claim format solely from the example.

### Scope Does Not Replace Business Authorization

`orders.read` may allow the client to call the order-reading function, but the API still needs to check whether the user is permitted to view the **specific order**. For example, an employee belonging to tenant A must not view tenant B's orders merely because the access token has `orders.read`.

The API needs to check at a minimum:

- Correct issuer and audience.
- Token is still valid and of the correct type.
- Scope/permission for the operation.
- Trusted subject/actor and tenant context.
- Ownership, employee/customer relationship, and policy on the object.
- Order status and business rules.

## 8. Step 5 — Draw the Client Credentials Flow for Fulfillment Worker

The Fulfillment Worker is a background workload with no interactive user. It uses the Client Credentials Grant to request an access token for the workload itself. This flow is OAuth authorization; no ID token is needed because no user login via OIDC is performed.

```mermaid
sequenceDiagram
    participant W as Fulfillment Worker
    participant AS as Authorization Server
    participant O as Orders/Fulfillment API
    W->>AS: POST /token with grant_type=client_credentials
    Note over W,AS: Client authentication via private_key_jwt or mTLS
    AS->>AS: Verify client, scope, and resource policy
    AS-->>W: Access token for fulfillment API
    W->>O: PATCH shipment status with access token
    O->>O: Verify issuer, audience, scope, and workload identity
    O->>O: Check shipment is within worker scope
    O-->>W: Update result
```

Example request:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: CLIENT_AUTHENTICATION

grant_type=client_credentials&
scope=fulfillment.status.write
```

The worker does not use a refresh token like a user session; when the access token expires, the workload can request a new token using client authentication per policy. Do not embed long-lived secrets into images/containers; use workload identity, a secret manager, KMS, or mTLS according to the architecture.

## 9. Step 6 — Design Scopes, Resources, and Audiences

Scope describes the permissions a client requests from the AS. Resource/audience identifies the API receiving the token. Both elements need to be designed together.

| Client | Resource | Example Scope | Meaning |
|---|---|---|---|
| Order Desk BFF | Orders API | `orders.read` | Read orders the user is permitted to view |
| Order Desk BFF | Orders API | `orders.update` | Request order status updates per policy |
| Order Desk BFF | Customer API | `customers.read` | Read customer information per business workflow |
| Fulfillment Worker | Fulfillment API | `fulfillment.status.write` | Write delivery status within workload scope |

Do not grant `customers.read` to the Fulfillment Worker if the worker does not need customer data. Do not use a scope like `admin` for every operation. If the AS supports Resource Indicators (RFC 8707), the client can explicitly specify the resource; how the resource is passed must follow the provider/configuration.

## 10. Step 7 — Draw Refresh and Expired Access Token Handling

If the AS issues a refresh token to the BFF, the BFF stores it server-side and uses it to request a new access token. With refresh token rotation, each successful refresh may return a successor; the BFF must update the successor atomically and avoid multiple concurrent requests using the same predecessor.

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server
    participant API as Orders API
    B->>F: Request with RP session cookie
    F->>F: Access token about to expire
    F->>AS: Refresh token grant (back-channel)
    AS->>AS: Check grant, rotation, and policy
    AS-->>F: New access token + successor refresh token if any
    F->>F: Store new tokens atomically
    F->>API: Call API with new access token
    API-->>F: Response
    F-->>B: Response
```

If refresh returns `invalid_grant`, the BFF must not infinitely retry the old token. Check idle/absolute lifetime, revocation, reuse detection, the token store, and refresh concurrency. If the grant is no longer valid, require the user to re-authenticate per policy.

Not every client should have a refresh token. With a BFF, tokens can be protected server-side; with a direct SPA, XSS risks and browser storage must be evaluated separately. Access tokens should have an appropriate lifetime, narrow audience, and minimal scope.

## 11. Step 8 — Draw Logout and Revocation

Logout at Order Desk needs to terminate the RP session at the BFF. If policy requires, the BFF can call the revocation endpoint to revoke the refresh token/grant and redirect the browser to the OP logout endpoint to terminate the SSO session.

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server / OP
    participant API as Orders API
    B->>F: POST /logout with session cookie + CSRF token
    F->>F: Invalidate RP session server-side
    F->>AS: Revoke refresh token if required by policy
    AS-->>F: Revocation response
    F-->>B: Clear cookie and redirect per logout flow
    B->>AS: OP end-session endpoint if configured
    AS-->>B: End OP session/redirect back to application
    Note over API: JWT access token may remain valid until exp if API does not check state
```

The limitations must be explicitly noted: clearing a cookie does not automatically revoke the OP session; revoking a refresh token does not always invalidate already-issued JWT access tokens; logging out of one RP does not necessarily log out of other RPs. If rapid revocation is needed, consider introspection, a denylist/session state, event propagation, or short access token lifetimes.

## 12. Mobile Branch: Replacing Browser/BFF with a Native Client

If Order Desk has a native mobile app, do not embed the login page in an application-controlled embedded webview. Native apps use an external user-agent/system browser and Authorization Code Flow with PKCE `S256`.

```mermaid
sequenceDiagram
    participant M as Mobile App (public client)
    participant BR as System Browser
    participant OP as OIDC Provider / AS
    participant API as Orders API
    M->>M: Generate state, nonce, verifier, and challenge
    M->>BR: Open authorization request
    BR->>OP: Front-channel authorization
    OP-->>BR: Callback redirect with code + state
    BR-->>M: App Link/Universal Link/custom URI callback
    M->>M: Verify state and transaction
    M->>OP: Token request with code + verifier
    OP-->>M: ID token + access token
    M->>M: Verify ID token; store tokens securely
    M->>API: API request with access token for right audience
    API-->>M: Response per scope and object policy
```

A native app is a public client: do not embed a client secret. Redirect URIs must be registered exactly; prefer claimed HTTPS links when the platform supports them. PKCE protects against code interception, `state` binds the callback to the transaction, and `nonce` binds the ID token to the OIDC request. These controls do not replace each other.

## 13. Producing the Complete Diagram Set

Submit at least four diagrams:

| Diagram | Required Content |
|---|---|
| A. Architecture/trust boundary | Browser, BFF, OP/AS, APIs, worker, trust zones, and credential types between zones |
| B. User login | Authorization Code + PKCE, state, nonce, callback, token exchange, and ID token validation |
| C. API authorization | Access token with right audience, token validation, scope, and object-level authorization |
| D. Lifecycle | Refresh rotation, RP/OP logout, revocation, and limitations of still-valid access tokens |

If mobile or workloads are included, add diagrams for native external browser and Client Credentials. Each diagram needs a symbol legend:

- Browser redirect arrows are front-channel.
- Server-to-server arrows are back-channel.
- The authorization code only traverses the callback and token endpoint.
- The access token only goes to a resource server with the matching audience.
- The ID token goes to the OIDC client to verify login.
- The refresh token only goes to the token endpoint.
- The session cookie is only used for the session between the browser and the BFF.

## 14. Message Inventory Table in the Flow

Fill out this table for every important arrow in the diagrams:

| Step | Sender → Receiver | Channel | Data/credential | Verifier |
|---|---|---|---|---|
| Open login | Browser → BFF | HTTPS | Login initiation request | BFF |
| Authorization request | Browser → OP/AS | Front-channel redirect | `client_id`, `redirect_uri`, scope, state, nonce, PKCE challenge | OP/AS |
| Callback | OP → Browser → BFF | Front-channel redirect | Code and state or error | BFF checks state/transaction |
| Token exchange | BFF → AS | Back-channel HTTPS | Code, verifier, client authentication | AS |
| Token response | AS → BFF | Back-channel HTTPS | ID token, access token, refresh token if issued | BFF verifies ID token and stores tokens securely |
| API request | BFF → Orders API | Back-channel HTTPS | Access token for Orders API | Orders API |
| Refresh | BFF → AS | Back-channel HTTPS | Refresh token | AS |
| Logout/revoke | BFF → AS/OP | Back-channel or browser redirect | Revocation request/end-session request | AS/OP and BFF |
| Workload token | Worker → AS | Back-channel HTTPS | Client authentication, Client Credentials grant | AS |

Do not include real secrets/tokens in the table. Use credential type names or redacted dummy values.

## 15. Failure Paths to Draw or Annotate

A diagram with only the happy path is insufficient for a security review. At a minimum, document how to handle the following scenarios:

| Failure | Detection Point | Expected Behavior |
|---|---|---|
| Missing/invalid state | BFF callback handler | Reject callback, do not exchange code |
| Callback sent twice | BFF transaction store | Only one handler is allowed to exchange the code |
| Wrong PKCE verifier | AS token endpoint | Reject, do not issue tokens |
| Expired/already-used code | AS token endpoint | Reject; create a new authorization transaction if needed |
| ID token invalid signature/issuer/audience/nonce | BFF OIDC validation | Do not create RP session |
| Access token wrong audience/expired | Resource server | Reject request |
| Missing scope | Resource server | Reject operation per policy |
| User does not own order | Orders API | Reject object access even if scope is valid |
| Refresh token expired/revoked/reused | AS token endpoint | Stop refresh, require re-authentication when needed |
| Logout when OP is unavailable | BFF | Complete local logout; record OP logout/revocation limitation |
| API cannot reach introspection | Resource server | Apply designed fail policy, do not skip verification |

## 16. Additional Design Exercises

After drawing the basic flows, answer the following questions using your own diagrams:

1. If the browser suffers XSS, which credentials can an attacker steal? What risks does the BFF design reduce and what risks does it not solve?
2. If the authorization code is intercepted at the callback, what does PKCE protect? What does `state` protect?
3. If an ID token has a valid signature but `aud` is not the BFF's client ID, how does the BFF handle it?
4. If an access token has scope `orders.read` but the audience is Customer API, does the Orders API accept it? Why?
5. If the scope is valid but an employee in tenant A requests tenant B's order, what does the API need to check?
6. If refresh token rotation succeeds on the AS but the response is lost, may the BFF retry the old token? What must be checked?
7. During logout, which component deletes the RP session, which component terminates the OP session, and which component revokes the grant?
8. If the access token is a self-contained JWT, why might revocation not take effect immediately?
9. Why does the Fulfillment Worker use Client Credentials and not receive an employee's ID token?
10. If a mobile app is added, why must it use an external user-agent and PKCE?

## 17. Deliverables to Submit

A complete design should include:

- At least four diagrams per Section 13, in Mermaid, UML sequence, or an equivalent drawing tool.
- Component and trust boundary table.
- Scope/resource/audience table.
- Message table by sender, receiver, channel, credential, and verifier.
- Description of ID token validation and access token validation.
- Session, refresh, logout, and revocation policies.
- At least eight failure paths from Section 15.
- Answers to the ten design questions in Section 16.
- List of assumptions, open decisions, and risks to confirm with the IdP provider.

### Self-Evaluation Criteria

| Criterion | Passing Standard |
|---|---|
| OAuth/OIDC distinction | Correctly states that access tokens and ID tokens have different purposes/recipients |
| Login flow | Shows code flow, PKCE, state, nonce, callback, and token exchange |
| Token validation | Includes signature/issuer/audience/time/nonce for ID token; issuer/audience/time/type for access token per profile |
| API authorization | Includes scope and object/tenant permission checks |
| Client type | Distinguishes BFF confidential client, native public client, and workload |
| Lifecycle | Includes refresh, rotation, logout, and revocation limitations |
| Trust boundary | Does not place server-side client secrets/tokens in the browser; does not trust client-supplied headers/identities |
| Error handling | Includes negative paths and avoids blind retries of one-time credentials |
| Consistency | Audiences/scopes/redirects/issuers do not conflict across diagrams and tables |

## 18. Review Checklist Before Finalizing Diagrams

- [ ] Identified client, AS/OP, and resource server roles.
- [ ] Marked the browser as an untrusted environment and the BFF as a confidential client.
- [ ] Distinguished OAuth authorization from OIDC authentication.
- [ ] Drawn Authorization Code Flow and token exchange over the back-channel.
- [ ] Shown PKCE `S256`, `state`, and `nonce` with their distinct purposes.
- [ ] Specified who verifies the ID token and which claims are checked.
- [ ] Specified which API/audience each access token is intended for.
- [ ] Shown the API verifying the token, scope, and object/tenant permissions.
- [ ] Separated the session cookie from OAuth tokens.
- [ ] Designed refresh token rotation/concurrency if refresh tokens are issued.
- [ ] Noted logout and revocation limitations for self-contained JWTs.
- [ ] Separated workload Client Credentials from user login.
- [ ] Included failure branches for state, PKCE, code replay/expiry, token validation, and authorization.
- [ ] Noted TLS, CSRF, XSS, secret storage, and logging redaction where appropriate.
- [ ] Verified diagrams do not send ID tokens to APIs or refresh tokens to resource servers.

## 19. Reference Standards

- **OAuth 2.0 – RFC 6749:** authorization framework, Authorization Code Grant, Client Credentials, and refresh tokens.
- **Proof Key for Code Exchange (PKCE) – RFC 7636:** binds the authorization code to the client that initiated the transaction.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** current OAuth security recommendations.
- **OpenID Connect Core 1.0:** ID token, authentication request, nonce, UserInfo, and identity verification.
- **OAuth 2.0 for Native Apps – RFC 8252:** external user-agent and Authorization Code + PKCE for native applications.
- **JWT Profile for OAuth 2.0 Access Tokens – RFC 9068:** JWT-formatted access token profile.
- **OAuth 2.0 Token Revocation – RFC 7009:** token revocation.
- **OAuth 2.0 Token Introspection – RFC 7662:** checking opaque token state.
- **OAuth 2.0 Resource Indicators – RFC 8707:** explicitly specifying the receiving resource server.
- **OpenID Connect RP-Initiated Logout 1.0:** RP-initiated logout at the OP.

## 20. Expected Outcome

Upon completion, learners can present an end-to-end flow without confusing login and authorization: the OP authenticates the user; the OIDC client verifies the ID token; the client uses an access token with the right audience to call the resource server; the resource server independently verifies the token and business permissions. The drawings must also show that PKCE protects the code, `state` binds the callback, `nonce` binds the ID token, refresh maintains the grant, and logout/revocation have limitations depending on each session/token type.

A good design does not just have a "login succeeded" arrow. It clearly specifies which data passes through the browser, which credentials stay server-side, which party verifies each token, and which API is responsible for making permission decisions on resources. When those responsibilities are clearly expressed, development and operations teams can review, test, and implement OAuth/OIDC consistently across web, mobile, and services.

# Access Token

## Learning Objectives

After this lesson, you will be able to:

- Explain what an access token is, where it is used, and how it differs from a session, ID token, refresh token, or API key.
- Describe the roles of the authorization server, client, and resource server in the token lifecycle.
- Distinguish Bearer tokens, opaque tokens, and JWT access tokens.
- Read key claims such as issuer, subject, audience, scope, client ID, and expiration.
- Design a token verification workflow tailored to the token type and receiving API.
- Manage lifetimes, refreshes, rotation, revocation, and client binding for tokens.
- Protect tokens during storage, network transmission, logging, and incident response.
- Test access tokens within an approved scope and track policy changes.

## 1. What is an Access Token?

An **access token** is a credential issued to a client to access a resource server or API within an authorized scope of permissions. The token indicates which permissions the request exercises, which system issued it, and under what conditions it may be used. The resource server validates the token before processing the request.

In OAuth 2.0, a client obtains an access token from an authorization server and sends it to an API. The API uses the token to determine access rights according to its contract and policies. A user may be the subject who authorized access, though a token can also represent a workload or application itself.

An access token is a valuable credential. If exposed, another party can use it for the duration and within the scope it remains valid, unless supplemental controls prevent its use. Therefore, tokens must be protected like secrets, even when their payloads are readable.

### 1.1. What is an Access Token Used For?

An access token can allow a client to:

- Read a user's profile or resources.
- Call business APIs with a granted set of scopes.
- Perform service-to-service operations.
- Access a specific service or resource server.
- Perform administrative operations if granted appropriate permissions.

A token does not automatically grant access to every endpoint. The resource server must still check scopes, roles, tenants, object ownership, and business conditions. For instance, a token with scope `files.read` does not mean the user may read every file in the system.

### 1.2. Where Do Access Tokens Sit in the Attack Surface?

The attack surface of an access token includes:

- Token issuance and refresh token endpoints at the authorization server.
- Clients storing and transmitting tokens: browsers, mobile apps, backends, or workloads.
- APIs/resource servers receiving and verifying tokens.
- Signing keys, JWKS, introspection endpoints, and issuer configurations.
- Gateways, proxies, caches, and middleware handling the `Authorization` header.
- Logs, tracing, crash reports, analytics, and support systems.
- Refresh, rotation, revocation, logout, and compromised credential response workflows.

Tokens must be tracked from issuance until expiration or revocation, covering all locations where they are stored, copied, or used.

## 2. Roles in the Access Token Lifecycle

| Component | Role | Primary Responsibility |
|---|---|---|
| Resource Owner | Subject holding rights to resources, typically a user | Grants access when flow requires consent or policy permits |
| Client | Application or workload requesting the token | Stores token securely and sends it to the right resource server |
| Authorization Server | System issuing tokens | Authenticates client/user, enforces policy, and issues tokens |
| Resource Server | API receiving the token | Verifies the token and decides whether the request is permitted |
| Identity Provider | System authenticating users | Supplies authentication outcomes to the authorization server when integrated |
| Key / token service | Component managing keys or token state | Protects signing keys, JWKS, introspection, and revocation |

Within a system, the authorization server and identity provider may belong to the same platform yet serve distinct protocol roles. The resource server may also be an API gateway or backend service depending on architecture.

### 2.1. Token Issuance and Usage Flow

~~~text
User / Workload
      |
      v
     Client
      |
      | 1. Authorization grant / client authentication
      v
Authorization Server
      |
      | 2. Validate request and policy
      | 3. Issue access token
      v
     Client
      |
      | 4. API request + access token
      v
Resource Server
      |
      | 5. Validate token and authorization
      v
Protected resource
~~~

Clients cannot mint access tokens trusted by resource servers. Tokens must come from a configured issuer and satisfy the receiving API's requirements.

## 3. Distinguishing Access Tokens from Other Credentials

| Type | Purpose | Who Typically Consumes It? |
|---|---|---|
| Access token | Access APIs/resources per granted permissions | Resource server |
| ID token | Convey user authentication info to an OIDC client | OIDC client |
| Refresh token | Request a new access token | Authorization server |
| Session cookie | Maintain application session between browser and server | Session-issuing application |
| API key | Identify a consumer or client under a simple mechanism | API/gateway |
| Client secret | Authenticate a confidential client to the authorization server | Authorization server |

Do not send ID tokens to APIs in place of access tokens. ID tokens are designed for OIDC clients to learn the result of user authentication; access tokens are designed for resource servers to enforce access control.

Refresh tokens are also not merely longer-lived access tokens. They carry the ability to request new access tokens and are generally higher value. Send refresh tokens only to the authorization server per the appropriate flow; do not send refresh tokens in ordinary API requests.

Session cookies are an application's session mechanism. An application might use cookies to maintain a browser session while the backend keeps access tokens server-side. These two layers require separate policies for lifetimes, CSRF, logout, and revocation.

## 4. Bearer Tokens, Opaque Tokens, and JWTs

### 4.1. Bearer Token

A Bearer token is a token that any holder can use. Resource servers typically receive the token via the HTTP `Authorization` header:

~~~http
GET /v1/documents HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

This is an illustrative example, not a real token. If the token is copied, another party can send requests acting as the legitimate client within the token's scope. Bearer tokens therefore require TLS, secure storage, appropriate lifetimes, and revocation capabilities.

"Bearer" describes how a token is used, not necessarily its internal format. A Bearer token can be an opaque token or a JWT.

### 4.2. Opaque Access Token

An opaque token is typically a random string containing no claims that a resource server can verify independently. The API can send the token to the authorization server's introspection endpoint to ask whether the token is still active and to whom, which client, which audience, and which scopes it was issued.

Advantages:

- Token contents do not expose claims if the token is observed.
- The authorization server can update status and revoke tokens centrally.
- Resource servers do not need to manage token signing key sets themselves.

Trade-offs:

- APIs depend on the availability and latency of the introspection service.
- Credentials between the resource server and authorization server must be protected.
- Caching too long can delay revocation effectiveness.
- Not caching can increase load and create bottlenecks.

### 4.3. JWT Access Token

JWT (JSON Web Token) is a format for representing claims. A JWT can be signed or encrypted. In many OAuth systems, JWT access tokens are signed as JWS so resource servers can verify them locally.

Signed JWTs typically have three Base64URL parts: header, payload, and signature. The header and payload are not encrypted merely because the token is signed; anyone holding the token can usually read the claims. Do not put passwords, private keys, API secrets, or sensitive data into the payload.

Not every JWT is an access token. Resource servers must check the token type and issuer contract rather than seeing three dot-separated segments and accepting it.

### 4.4. Choosing a Token Type

| Condition | Potentially Suitable Choice | Considerations |
|---|---|---|
| Need local verification, many APIs, low latency | JWT access token | Managing signing keys, claims, caching, and revocation |
| Need centralized state or rapid revocation | Opaque token + introspection | Availability, caching, and securing the introspection channel |
| Token at risk of theft from client | Sender-constrained token | Client and API support for DPoP or mTLS |
| Simple integration, low sensitivity | Policy-governed API key | Does not replace user identity or object authorization |

No single format is automatically secure across all architectures. The decision must be based on client type, resource value, revocation requirements, number of APIs, and operational capability.

## 5. Scope, Audience, and Access Control

### 5.1. Scope

Scope describes the range of permissions granted to a client. For example:

- `profile.read`: read profile info per policy.
- `documents.read`: read permitted documents.
- `documents.write`: create or update documents per policy.
- `payments.initiate`: initiate payment operations if granted.

Scope names are simply a contract among the authorization server, client, and resource server. The API must define precisely what actions each scope permits. Do not use overly broad scopes like `admin` for every function when finer-grained permissions can be separated.

### 5.2. Audience

Audience identifies the resource server or API for which the token was issued. The API must verify the token is intended specifically for it. A token issued for API A must not be accepted by API B simply because its signature is valid.

If a client calls multiple APIs, separate tokens per audience or resource may be needed. Do not use a single token with an overly broad audience across the entire system unless required by architecture.

### 5.3. Scope Does Not Replace Business Authorization

Scopes typically describe API-level or feature-level permissions. They do not necessarily describe object-level permissions. For instance, `documents.read` allows using the document-reading feature, yet the API must still verify the document belongs to a tenant, user, or group the subject is permitted to access.

Validate across multiple layers:

1. Token is valid and intended for the API.
2. Scope/role permits the function.
3. Subject or client is authorized to act on the object.
4. Tenant, state, and business conditions satisfy policy.
5. Request does not violate quotas or supplemental limits.

### 5.4. Least Privilege

Grant the minimal scopes needed for the use case. If a workload only needs to read transaction statuses, do not grant creation or refund permissions. If a token only needs to access one API, do not grant a broader audience or resource than necessary.

Review scopes when client functionality changes, ownership shifts, or integrations end. Revoke unneeded scopes rather than retaining them to avoid disruption.

## 6. Key Claims in a JWT Access Token

Claims are pieces of information carried in the JWT payload. Specific names and semantics must adhere to the chosen profile and token contract.

| Claim | Meaning | How Resource Server Uses It |
|---|---|---|
| `iss` | Token issuer | Exact match against trusted issuer |
| `sub` | Subject of token | Identifies user or principal per issuer |
| `aud` | Audience | Verifies the API/resource server is the intended recipient |
| `exp` | Expiration time | Rejects token after expiration timestamp |
| `nbf` | Not before | Rejects token before validity window begins |
| `iat` | Issued at | Checks issuance timestamp per policy |
| `jti` | JWT ID | Can be used for tracing or replay detection |
| `client_id` | Client issued the token | Distinguishes the calling application |
| `scope` | Permission scope | Enforces API-level authorization |
| `cnf` | Confirmation claim | Binds token to a key/certificate in sender-constrained profiles |

Not every token contains all the claims above. Some issuers use custom claims or different structures. Resource servers must establish a clear contract and reject tokens missing mandatory claims.

### 6.1. Subject and Client Are Two Different Concepts

In a user-delegated token, the subject may be the user while the client ID is the application calling the API on the user's behalf. In client credentials, the token may represent the workload/client itself with no interactive user.

The API must understand the context in which the token was issued. Do not attribute a workload's actions to a user if the token does not represent that user.

### 6.2. Time and Clock Skew

Resource servers check `exp` and `nbf` against synchronized system clocks. A small clock skew allowance may be permitted per policy, but should not be widened arbitrarily. Incorrect clocks can cause valid tokens to be rejected or expired tokens to be accepted longer than intended.

### 6.3. Token Type

If using JWT access tokens following the OAuth JWT Access Token profile, verify the token type per the profile, such as `at+jwt` in the `typ` header. Verification rules must align with the issuer and applied profile; do not apply a single rule to every kind of JWT.

## 7. Verifying JWT Access Tokens

A resource server must never accept a JWT simply because its payload can be decoded. Decoding only reads data; verifying the signature and claims determines whether the token is trustworthy under configuration.

### 7.1. Verification Workflow

1. Receive the token over a protected channel, typically HTTPS.
2. Verify format and token type per the API contract.
3. Select the algorithm from the issuer's configured allowlist; do not let the token dictate which algorithm is accepted.
4. Retrieve verification keys from configuration or a trusted JWKS endpoint tied to the issuer.
5. Verify the signature over the exact token contents.
6. Verify `iss` matches exactly.
7. Verify `aud` includes the current API.
8. Verify `exp`, `nbf`, and issuance times per policy.
9. Verify token type, client, scope, and mandatory claims.
10. Perform endpoint, object, and tenant authorization.

If any mandatory check fails, reject the token. Never fall back to allow on verification errors or inability to fetch trusted keys.

### 7.2. Signing Algorithms

Allow only configured and supported signing algorithms. Never accept unsigned algorithms or weak algorithms simply because the token declares them. Avoid writing custom signature validation logic; use a maintained, properly configured JWT library.

### 7.3. JWKS and Signing Keys

JWKS is a public key set published by the issuer for resource servers to verify signatures. A token may include `kid` to indicate the corresponding key.

- The JWKS URL must be obtained from a trusted issuer configuration.
- Do not use `jku` or `x5u` supplied by an untrusted token as a key source.
- Cache JWKS with an appropriate lifetime and support key rollover.
- Upon encountering an unknown `kid`, rate-limit JWKS refreshes to prevent request amplification.
- Reject duplicate keys or ambiguous configurations.
- Establish a procedure for when JWKS is unreachable or a key is revoked.

### 7.4. Token Confusion

A token with a valid signature can still be inappropriate for an API. Common risks include:

- Accepting tokens from the wrong issuer.
- Ignoring audience or accepting an overly broad audience.
- Using an ID token in place of an access token.
- Accepting a JWT intended for a different purpose.
- Reusing the same signing key across multiple token types without distinguishing profiles.
- Interpreting claims differently from the issuer.

Mitigate risks through exact issuer/audience checks, explicit token types, managed keys and profiles, and resource server authorization.

## 8. Opaque Tokens and Introspection

With opaque tokens, resource servers cannot verify claims locally by signature. They must query the authorization server or look up via a trusted mechanism.

### 8.1. Introspection Response

An introspection endpoint can return `active` status, subject, client ID, scope, audience, and validity timestamps depending on configuration. Resource servers must rely only on responses from a trusted, authenticated endpoint.

### 8.2. Securing Introspection

- Only authorized resource servers may call the introspection endpoint.
- Use TLS and distinct credentials per resource server where appropriate.
- Do not send tokens to endpoints specified by the client.
- Do not log raw tokens or sensitive responses.
- Bound timeouts, retries, and concurrency.
- Verify audience/resource and scope per contract.

### 8.3. Caching and Availability

Caching introspection responses reduces latency and load. However, long caches delay revocation effectiveness. For sensitive resources, use short cache durations or check state more frequently. When introspection fails, enforce a defined failure policy; never accept tokens automatically simply because the auth system is disrupted.

## 9. Lifetimes, Refresh, and Revocation

### 9.1. Access Token Lifetime

Token lifetimes must balance security, user experience, and operational load. Overly long tokens expand the window in which exposed credentials can be abused. Overly short tokens generate frequent refreshes and increase dependency on the authorization server.

Select lifetimes based on:

- Sensitivity of data and actions.
- Client type and ability to protect tokens.
- Whether refresh tokens exist.
- Whether introspection or revocation checks exist.
- Ability to detect and respond when a token is exposed.
- Application availability requirements.

Do not apply a single fixed lifetime across all client types and APIs when risks differ.

### 9.2. Refresh Tokens

Refresh tokens are used at the authorization server to request new access tokens. They must not be sent to resource servers in API requests. Because they can mint new access tokens, refresh tokens require strict protection.

Controls may include:

- Refresh token rotation.
- Reuse detection for replaced tokens.
- Binding to client and session.
- Idle and absolute lifetimes.
- Revocation on logout, password change, user disablement, or detected compromise per policy.
- Secure storage tailored to client type.

### 9.3. Revoking JWT Access Tokens

Self-verifying JWTs may continue to be accepted until `exp` if resource servers do not check external state. Choose appropriate mechanisms:

- Short access token lifetimes.
- Denylist or revocation store for specific tokens.
- Token/session version checks.
- Introspection or centralized state checking.
- Revoking refresh tokens to prevent issuing new access tokens.
- Disabling the client or issuer during major incidents.

Each approach carries different costs and latencies. Revoking a refresh token does not automatically invalidate already-issued access tokens immediately.

### 9.4. Logout

Client-side logout typically deletes tokens from local storage, which does not necessarily revoke tokens at the authorization server. If logout must invalidate sessions on the server, use proper revocation/session management and assess impacts on resource servers.

## 10. Sender-Constrained Tokens: DPoP and mTLS

Bearer tokens can be replayed if stolen. Sender-constrained tokens bind token usage to a key or certificate held by the client.

### 10.1. Mutual TLS-Bound Access Tokens

With mTLS-bound tokens, the authorization server links the token to the client's certificate. The resource server verifies the client certificate during TLS and checks the corresponding confirmation claim in the token per the profile.

This makes simply copied tokens harder to use from another client. However, if the private key or client environment is compromised, an attacker can still use the token alongside the key.

### 10.2. Demonstrating Proof of Possession (DPoP)

DPoP is an application-layer proof-of-possession mechanism. The client creates a proof signed by its private key and sends it alongside the access token. The resource server verifies the proof and binds it to the token per the deployed mechanism.

Elements to verify may include:

- Proof signature and public key.
- Target HTTP method and URI.
- Proof issuance timestamp.
- JWT ID to prevent replay.
- Hash of the access token inside the proof when required by the profile.
- Server nonce if utilized.
- Confirmation claim binding the token to the client key.

DPoP and mTLS require support at the authorization server, client, and resource server. You cannot enable it on only one side and consider the token constrained.

### 10.3. When Are Sender Constraints Needed?

Consider them for sensitive APIs, highly privileged workloads, clients struggling to protect tokens, or environments with token-copying risks. In all cases, proper lifetimes, scopes, audiences, authorization, and logging remain necessary.

## 11. Storing and Transmitting Access Tokens

### 11.1. Transmitting Tokens

- Use HTTPS with properly configured TLS.
- Send Bearer tokens via the `Authorization` header.
- Do not put tokens in query strings, URL paths, or fragments when calling APIs.
- Do not send tokens to domains outside the audience.
- Do not forward tokens to other services if the token is not intended for those services.
- Prevent reverse proxies, analytics, or error trackers from logging the `Authorization` header.

### 11.2. Browser Applications

Tokens in browsers can be stolen via XSS if stored where JavaScript can read them. Local storage is convenient but does not protect tokens from scripts running on the same origin.

A Backend for Frontend (BFF) architecture can keep access tokens on the server while the browser holds only a protected session cookie. When using cookies, handle CSRF, `SameSite`, `Secure`, `HttpOnly`, session expiry, and logout.

There is no single storage choice right for every application. Decisions must weigh XSS/CSRF threat models, architecture, and operational capability.

### 11.3. Mobile and Native Apps

Native apps are public clients and cannot keep static client secrets like backends. Use Authorization Code with PKCE; store refresh tokens or credentials in platform secure storage where appropriate. Avoid exposing tokens in unprotected backups, crash reports, clipboards, or deep links.

### 11.4. Backends and Workloads

Backends should use secret managers or workload identities to obtain credentials. Restrict secret read permissions, use short-lived tokens, separate credentials by environment, and keep tokens out of images, source code, or logs.

CI/CD pipelines must not issue production tokens to jobs running untrusted source code. With workload federation, bind subject, repository, branch, environment, or identity per policy.

## 12. API Gateways and Resource Servers

An API gateway can validate tokens centrally, enforce rate limits, route traffic, and emit telemetry. However, the gateway should not be the sole layer deciding resource access rights.

Principles:

- Gateways trust only configured issuers and audiences.
- Do not trust client-asserted tokens or identity headers.
- Strip or overwrite client-supplied identity headers.
- Backends accept traffic only through controlled paths if relying on the gateway.
- Resource servers verify tokens or identity assertions through trusted mechanisms.
- Object-level and tenant-level authorization resides in the service owning the business logic.
- Do not forward access tokens to other APIs with mismatched audiences.
- Separate gateway tokens from backend-intended tokens when required by architecture.

If multiple services share signing keys or accept the same overly broad audience, a flaw in one component increases the blast radius. Isolate trust by resource and purpose.

## 13. Error Handling and API Responses

| Scenario | Common Response | Notes |
|---|---|---|
| Missing or invalid token | 401 Unauthorized | May return appropriate `WWW-Authenticate` |
| Valid token lacking scope | 403 Forbidden | Do not execute operation |
| Subject lacks permission on object | 403 or 404 per policy | Avoid disclosing object existence if needed |
| Expired token | 401 Unauthorized | Client refreshes via authorization server if flow permits |
| Introspection/JWKS failure | 5xx or appropriate service error | Do not fall back to allow |
| Rate limit | 429 Too Many Requests | May include `Retry-After` |

Do not return tokens, sensitive claims, signing keys, stack traces, or internal details in error responses. Messages should suffice for client handling without aiding identity or configuration enumeration.

## 14. Logging, Monitoring, and Incident Response

### 14.1. Events to Record

- Timestamp, API, resource server, and client ID.
- Issuer, audience, subject, or principal in loggable form.
- Scopes/roles used and authorization decisions.
- Token verification outcomes and error types.
- Token ID or session correlation ID if needed and protected.
- Issuance, refresh, rotation, revocation, and key rollover events.
- Changes to JWKS, issuer configuration, or introspection policies.
- Request/correlation IDs to link gateways and backends.

Do not log raw access tokens, refresh tokens, API keys, passwords, or `Authorization` headers. If tracing a specific token is necessary, use a non-sensitive identifier or hash per approved policy.

### 14.2. Signals to Alert On

- A token used from an unusual client, location, or environment.
- A token appearing across incompatible sources or devices.
- High volume of requests rejected due to bad issuer/audience/scope.
- Spikes in refreshes or introspection calls.
- A token used after its revocation time under stateful mechanisms.
- API keys or tokens appearing in repositories, artifacts, or logs.
- Unscheduled JWKS or signing key changes.
- A client exercising scopes or APIs beyond baseline.
- Spikes in signature validation errors or unusual clock skew.

### 14.3. Responding to an Exposed Token

1. Identify the token type, issuer, client, audience, scope, and affected resource servers.
2. Preserve logs and evidence; do not paste tokens into tickets or insecure chats.
3. Revoke refresh tokens, sessions, or client credentials via corresponding mechanisms.
4. Invalidate access tokens via introspection, denylists, or appropriate measures if available.
5. If a signing key was exposed, coordinate with the issuer and resource servers to execute key rollover/incident procedures.
6. Determine which APIs, objects, and data were accessed.
7. Rotate credentials where tokens are stored or issued.
8. Verify old tokens are no longer accepted per policy and update the inventory.

If an exposed token lacks an immediate revocation mechanism, reduce acceptance windows per incident procedures and assess requests made during the risk window.

## 15. Scoped Access Token Testing

Testing must clearly define the issuer, client, API, audience, token type, principal, environment, and test data. Use only test tokens and resources within the approved scope.

| Category | Case to Verify | Expected Result |
|---|---|---|
| Missing token | Request without token | Rejected |
| Invalid signature | JWT with bad signature or untrusted key | Rejected |
| Issuer | Token from another issuer | Rejected |
| Audience | Token intended for another API | Rejected |
| Expiration | Expired token or before `nbf` | Rejected |
| Algorithm | Algorithm outside allowlist | Rejected |
| Token type | ID token or wrong-profile JWT sent to API | Rejected |
| Scope | Token lacking required scope | Rejected |
| Object access | Valid token but subject accesses out-of-bounds object | Rejected |
| Opaque introspection | Inactive token or introspection error | Not accepted per policy |
| Refresh/revocation | Revoked or reused refresh token | No new access token issued |
| Key rotation | Token signed with new key during rollover window | Verified properly within trust window |
| Replay | Sender-constrained proof or request reused | Detected/rejected per profile |
| Storage | Token written to logs, URLs, or artifacts | Absent from observable data |
| Failure mode | JWKS or authorization server unavailable | No fallback to allow |

### 15.1. Testing After Changes

Re-evaluate when:

- Adding an issuer, client, or resource server.
- Changing audience, scope, role, or token profile.
- Changing signing algorithms, JWKS, or signing keys.
- Changing token lifetimes, refresh, or revocation policies.
- Switching from JWT to opaque tokens or vice versa.
- Adding introspection, DPoP, or mTLS.
- Changing gateways, proxies, or client token storage.
- Changing tenant-level or object-level authorization.
- Changing logging, caching, or failure policies.

Each finding must link client, token profile, API, configuration, evidence, owner, and retest results.

## 16. Example: Access Token for a Document API

Suppose a platform has a web client, a document API, and a reporting worker. Users log in via OIDC; the worker calls the API using a workload identity.

### 16.1. User Token

- Client requests scope `documents.read` and the document API's audience.
- Authorization server issues an access token after processing the flow and policy.
- API validates issuer, signature, audience, lifetime, and token type.
- API checks scopes and subject permissions on tenant documents.
- Token cannot be used to call the billing API due to a different audience.

### 16.2. Worker Token

- Worker uses workload identity or client credentials.
- Token holds only required scopes, such as report metadata read permission.
- Token has a short lifetime and the target API's audience.
- API identifies the client/workload and checks resource permissions.
- Credentials are managed through a secret manager or federation.

### 16.3. Handling an Exposed Token

If a user token is exposed, operations identify the issuer, subject, client, audience, and scope; inspect request logs; revoke the session/refresh token; and invalidate the access token where supported. If the token is a self-verifying JWT, the API may continue accepting it until `exp` unless state checking exists. Therefore, short lifetimes and incident response procedures are integral to the design.

### 16.4. Layered Controls

| Layer | Control |
|---|---|
| Issuance | Authorization server, client policy, and minimal scopes |
| Token | Audience, expiry, token type, and contract claims |
| Validation | Signature or introspection, issuer, and timestamps |
| Authorization | Scopes, tenant, and object-level permissions |
| Client | Secure storage, TLS, and no token logging |
| Operations | Rotation, revocation, monitoring, and incident response |

## 17. Common Mistakes

- **Treating tokens as universal login proof:** tokens only carry defined semantics and audiences.
- **Using ID tokens as access tokens:** confusing OIDC client purposes with resource server purposes.
- **Only decoding JWTs:** skipping signature and claim verification.
- **Skipping audience checks:** accepting tokens intended for other APIs.
- **Granting overly broad scopes:** increasing blast radius if a token is exposed.
- **Setting overly long token lifetimes:** extending the abuse window for exposed credentials.
- **Sending refresh tokens to resource servers:** exposing credentials capable of minting new tokens.
- **Putting tokens in URLs or logs:** creating uncontrolled locations where tokens are saved.
- **Trusting token-supplied `kid` or JWKS URLs:** letting untrusted data influence key sources.
- **Caching introspection too long:** delaying revocation effectiveness.
- **Lacking a failure policy:** inadvertently permitting requests when the issuer or JWKS errors.
- **Sharing tokens across multiple clients:** making individual revocation and abuse tracing difficult.
- **Treating scopes as permission for every object:** bypassing tenant and business-relationship authorization.
- **Ignoring sender constraints:** allowing copied tokens to be replayed from other clients.

## 18. Access Token Review Checklist

- [ ] Every token has a clear issuer, client, audience, purpose, and owner.
- [ ] APIs distinguish access tokens, ID tokens, refresh tokens, and sessions.
- [ ] Clients transmit access tokens over TLS and in the proper `Authorization` header.
- [ ] Tokens do not appear in URLs, logs, source code, artifacts, or analytics.
- [ ] Scopes are restricted by function and use case.
- [ ] Audience is verified accurately at each resource server.
- [ ] JWTs have signatures, issuer, audience, lifetimes, algorithms, and token types verified.
- [ ] JWKS is fetched from a trusted issuer; caching and key rollover are controlled.
- [ ] Opaque token introspection has authentication, timeouts, caching, and failure policies.
- [ ] Authorization is enforced by endpoint, object, and tenant.
- [ ] Access token lifetime fits data sensitivity and revocation capability.
- [ ] Refresh tokens are protected, with rotation and reuse detection evaluated.
- [ ] Mechanisms exist to revoke tokens or shorten acceptance windows during incidents.
- [ ] DPoP or mTLS are considered for sensitive clients/APIs.
- [ ] Token storage matches browser, mobile, and backend threat models.
- [ ] Gateways do not forward tokens to APIs with mismatched audiences.
- [ ] Logging enables tracing without recording raw tokens.
- [ ] Alerts exist for token misuse, anomalous refreshes, and key/config drift.
- [ ] Incident response and revocation verification procedures exist for exposed tokens.
- [ ] Testing is executed within approved scope and after changes.

## Conclusion

Access tokens authorize clients to access APIs within the permissions and conditions granted by an authorization server. Resource servers must validate tokens for exact issuer, audience, lifetimes, token type, and signature or introspection; then check scopes alongside object-level permissions. Protecting tokens requires lifecycle management, secure storage and transmission, revocation capabilities, monitoring, and scoped testing. When tokens are treated as sensitive credentials and managed across their entire lifecycle, organizations reduce impersonation, replay, and privilege-escalation risks across APIs.

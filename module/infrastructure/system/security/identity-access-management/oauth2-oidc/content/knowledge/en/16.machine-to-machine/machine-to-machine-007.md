# Restrictions on Using Client Credentials in Public Applications

## 1. Objectives and Scope

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module distinguishes OAuth 2.0 used for authorization from OpenID Connect (OIDC) used for authentication, and then covers authorization code, PKCE, scopes, access tokens, ID tokens, token verification, session management, consent, refresh, revocation, and defenses against attacks in web, mobile, and service applications.

This lesson focuses on the limitations of the **Client Credentials Grant** when used with public applications (public clients), such as SPAs running in a browser or mobile applications distributed to many users. The core point is that this grant is intended for confidential clients capable of authenticating themselves to the authorization server. Source code and data distributed to a user's device cannot reliably protect a shared secret.

Distinguish the following:

- **Public-facing application:** a website or service accessible to the public. It can still have a confidential client backend.
- **Public client:** software running in an environment where the application owner cannot protect a shared client credential, such as an SPA or a native app installed on a user's device.
- **Confidential client:** a component whose execution environment is controlled by the organization and capable of protecting credentials, such as a backend or server-side workload.

An e-commerce website may be a public product while its backend remains a confidential client. Conversely, an internal SPA is still a public client if its code executes entirely in the browser and users can inspect, modify, or extract packaged data.

After this lesson, learners can:

- Explain the Client Credentials Grant and why it is only suitable for confidential clients.
- Distinguish application/workload identity from end-user identity and permissions.
- Identify risks of embedding shared client secrets or private keys in SPAs, mobile apps, or desktop apps.
- Choose appropriate backend, BFF, workload identity, or user-delegated flows.
- Constrain scopes, audiences, tenants, and lifetimes of access tokens.
- Analyze confused deputy flaws when a backend uses application permissions in place of user permissions.

The scope is general protocol and security architecture; it is not tied to Java, Spring Security, or any specific framework.

## 2. What is the Client Credentials Grant?

The Client Credentials Grant is an OAuth 2.0 grant in which a client requests an access token using the client's own identity and permissions. No end user participates in the token issuance transaction. The authorization server authenticates the client using a registered method and decides whether to issue a token for the permitted resource/audience and scopes.

This grant is commonly used for:

- One service calling another service's API.
- Workers or batch jobs accessing internal resources.
- Scheduled tasks synchronizing data.
- Backends processing background tasks not tied to a specific user session.
- Server-side integrations that are explicitly governed and authorized.

Example: the `invoice-worker` service periodically fetches pending invoices from `billing-api`. It needs the permissions of the `invoice-worker` workload, without impersonating a specific user.

The Client Credentials Grant does not log in a user, redirect a user to an authorization endpoint, use a redirect URI, or create an ID token. The primary output is an access token representing the client per the authorization server's policy.

## 3. Client Credentials flow

A confidential client authenticates with the token endpoint using its registered method, then requests a token:

    POST /oauth2/token HTTP/1.1
    Host: as.example.com
    Authorization: Basic BASE64(client_id:client_secret)
    Content-Type: application/x-www-form-urlencoded

    grant_type=client_credentials
    &scope=reports.read

The authorization server:

1. Identifies the client registration.
2. Authenticates the client using the registered client authentication method.
3. Checks whether the `client_credentials` grant is enabled for the client.
4. Checks whether requested scopes and resource/audience fall within the client's granted permissions.
5. Issues an access token according to policy.

The client then calls the API with the token:

    GET /v1/reports
    Host: reports-api.example.com
    Authorization: Bearer ACCESS_TOKEN

Real-world token requests may use `client_secret_basic`, `private_key_jwt`, or mTLS depending on configuration. The example above illustrates only one method; clients must strictly adhere to the method in registration.

### 3.1. Whom does the token represent?

An access token from Client Credentials represents the authenticated client/workload. It does not prove a user has logged in and does not carry end-user permissions by itself.

Depending on the profile, an access token may contain claims such as `client_id`, `sub`, `scope`, `aud`, `iss`, `exp`, or custom authorization server claims. Do not assume every server issues the exact same claim set or always uses `sub` in one way. The resource server must verify tokens according to the agreed profile and contract.

Conceptual example:

    {
      "iss": "https://as.example.com",
      "sub": "invoice-worker",
      "client_id": "invoice-worker",
      "aud": "billing-api",
      "scope": "invoices.read invoices.process",
      "exp": 1796385600
    }

This example describes a token for the `invoice-worker` workload. It does not mean user Alice granted permission or Alice executed the task.

### 3.2. This grant does not create a user session

Client Credentials does not establish a user login session, verify a user password, or create an OIDC ID token. Do not use this token to sign users into an interface, populate personal profiles, or identify the active user.

If an API needs to know which user initiated an action, an appropriate delegated authorization mechanism or trusted audit context model is required. Never infer user identity from `client_id`.

## 4. Why should public clients not use Client Credentials?

OAuth 2.0 specifies that the Client Credentials Grant must only be used by confidential clients. The reason is that the authorization server needs to authenticate the client, whereas a public client cannot protect a shared credential from anyone able to inspect the software or the device running it.

An SPA is downloaded to the user's browser. The user can inspect JavaScript bundles, source maps, network requests, and runtime memory. A mobile or desktop app installed on a user's device can likewise be analyzed, debugged, unpacked, or run in a tampered environment.

If a client secret is embedded in the application:

- The secret can be extracted from bundles, packages, or binaries.
- Users can observe the secret in memory or requests.
- Attackers can automate extraction across many installations.
- A single leaked shared secret impacts every user and every device sharing that client registration.
- Rotating the secret may force an application release or still fail to block older versions from using the secret until the server disables it.

Placing a secret in build-time environment variables, encrypting strings, obfuscating, minifying, or renaming variables does not make it secret. If the application must decrypt or use the credential on the user's device, anyone controlling the device can find a way to obtain or invoke that credential.

`client_id` is not a secret and does not need to be hidden. Knowing a client ID is not equivalent to permission to authenticate as the client. The risk lies in giving a public client a credential or server-side permissions that any installation can exercise.

## 5. Public-facing application does not mean public client

The terminology can be confusing: a product can serve the general public yet still have a confidential client backend.

| Component | Typical classification | Can hold credentials server-side? |
|---|---|---|
| JavaScript SPA in browser | Public client | Cannot protect shared secrets |
| Native mobile app distributed via store | Public client | Cannot protect shared secrets embedded in the app |
| Desktop app installed on user machines | Public client | Cannot protect shared secrets embedded in the app |
| Website backend | Confidential client | Yes, if the environment and access are controlled |
| BFF serving an SPA | Confidential client | Yes, if credentials remain server-side |
| Worker or service in a managed environment | Confidential client/workload | Can use workload identity, keys, or managed secrets |

For instance, an e-commerce site has a public frontend and a dedicated backend. The browser UI must not hold a client secret. The backend can authenticate to the authorization server using server-side credentials to call internal APIs for tasks that truly belong to the backend's permissions.

Never use the fact that the backend holds client credentials as a reason to allow the browser to ask the backend to execute arbitrary operations with the service's full permissions. The backend must still authenticate the user session, verify object-level permissions, and constrain actions to the user's context.

## 6. Risks of embedding credentials in SPAs or mobile apps

### 6.1. Credential extraction

Static credentials in JavaScript, config files, resource bundles, or mobile binaries can be discovered by downloading the app, unpacking packages, checking source maps, analyzing strings, or inspecting requests.

An attacker does not need to break encryption algorithms. If the application must use a secret to construct requests, the secret or the capability to use it can be observed on a user-controlled device.

### 6.2. Impersonating all installations

If every installation shares one client secret, an attacker who obtains the secret can send token requests directly to the authorization server without running the official application. The authorization server cannot distinguish a legitimate installation from an attacker's script based solely on the copied secret.

### 6.3. Overly broad permissions

Client Credentials typically grants permissions at the workload level. If a client registration has scopes like `users.read`, `payments.write`, or broad admin permissions, anyone extracting the credential can exercise those permissions within the token and policy boundaries.

A token representing a service may have access to data across many users or tenants. The fact that a token is not tied to a user does not make it lower risk; sometimes its blast radius is larger than a single user's token.

### 6.4. Leakage via observability systems

Credentials and tokens can leak through:

- JavaScript consoles, debug logs, or mobile crash reports.
- URLs, query strings, source maps, or config files.
- Proxy logs, request captures, tracing, and telemetry.
- CI/CD artifacts, container images, or repositories.
- Screenshots, support tickets, or deployment documentation.

Never write client secrets, private keys, client assertions, or full access tokens to logs. Redact sensitive fields across layers and restrict access to observability systems.

## 7. Appropriate architectures for public applications

### 7.1. SPA using Authorization Code with PKCE

When an SPA needs to call APIs on behalf of a signed-in user, the standard choice is the Authorization Code Flow with PKCE:

1. The SPA generates a random `code_verifier` and an `S256` `code_challenge`.
2. The browser redirects the user to the authorization endpoint.
3. The user authenticates at the OpenID Provider/authorization server and grants consent if needed.
4. The client receives an authorization code at the redirect URI.
5. The SPA exchanges the code with `code_verifier`; the public client sends no client secret.
6. The authorization server verifies PKCE and issues an access token per user/authorization policy permissions.
7. The SPA calls APIs using the access token with the right audience.

PKCE protects the authorization code from being redeemed by another party without the verifier. PKCE does not turn an SPA into a confidential client and does not create a client secret. It is a mechanism protecting the authorization code flow for public clients.

The ID token, if the OIDC `openid` scope is present, is used by the RP to verify sign-in. The access token is used to call APIs. Never use an ID token as an access token.

### 7.2. BFF keeping tokens server-side

A BFF architecture can:

- Keep client credentials and tokens on the server.
- Execute the OIDC Authorization Code Flow and PKCE per appropriate configuration.
- Create a dedicated application session for the browser using secure cookies.
- Avoid returning refresh tokens or client secrets to JavaScript.
- Check user permissions before every sensitive action.
- Call downstream APIs using delegated access tokens or service tokens depending on the exact purpose.

The browser sends session cookies to the BFF; the BFF identifies the user from the session store. If the BFF uses Client Credentials to call an API, the API sees the service identity and does not automatically know the user. The BFF must verify user permissions before exercising service permissions and record the appropriate audit context.

### 7.3. Mobile/native using public-client flows

Native applications typically use an external user-agent and the Authorization Code Flow with PKCE. Do not embed shared client secrets in the binary.

If a product needs to identify individual devices, a dedicated enrollment process can be designed with per-installation private keys, secure hardware-backed storage, or device attestation when supported by the platform. This is a device identity model and requires evaluating trust, recovery, device loss, and revocation. It does not make a shared secret inside the app safe, nor does it prove a user has permission to access data.

## 8. When is Client Credentials an appropriate choice?

Client Credentials is appropriate when all of the following key conditions are met:

- The task is between a workload/service and a resource server, without needing to represent an interactive user.
- The client runs in an environment controlled by the organization and can protect credentials.
- The client is registered separately with a clear owner and purpose.
- Scopes and audiences are restricted to the exact API and operations required.
- Tokens have appropriate lifetimes and credentials have rotation/revocation processes.
- The resource server understands the token represents the client and applies corresponding policies.

Appropriate examples:

| Task | Reason |
|---|---|
| Nightly worker reading aggregated data from reporting API | Background task owned by a workload, not representing a signed-in user |
| Service A sending events to Service B | Service identity and API calling permissions are governed separately |
| Backend syncing catalog from a partner | Server-side integration with managed credentials |
| Backup job calling storage API | Workload has dedicated scopes and bounded access |

Inappropriate:

| Task | Reason |
|---|---|
| SPA calling token endpoint with client secret embedded in JavaScript | Secret can be extracted from the browser |
| Mobile app using a shared client secret across all installations | One analyzed device exposes the entire app's credential |
| Desktop app storing secret in a config file installed with the app | Users controlling the machine can read files or inspect runtime |
| Backend using a service token to bypass user permissions | API only sees the service principal and may execute actions exceeding user authority |
| Using client credentials to create user sessions or ID tokens | Grant does not perform user authentication and does not represent a user |

## 9. Client Credentials does not replace delegated authorization

Distinguish two questions:

- **Application permission:** what is this service allowed to do with the API?
- **Delegated user permission:** what is a specific signed-in user allowed to do, and on whose behalf is the client acting?

Client Credentials answers the first question. It does not answer the second.

If a user opens a page and asks to view their invoices, the backend should not simply use an `invoice-service` token with permissions to read all invoices and trust a `user_id` sent by the browser. The backend must authenticate the user session, verify access to that invoice, and use an appropriate delegated token if the downstream API requires user identity.

Options may include:

- Authorization Code Flow with PKCE to obtain delegated tokens for public clients.
- BFF performing the Authorization Code Flow and keeping tokens server-side.
- OAuth 2.0 Token Exchange (RFC 8693) or platform on-behalf-of mechanisms, if supported by the authorization server, to exchange an incoming token for one with an appropriate audience/actor.
- An API gateway or backend verifying user authorization before calling downstream using service identity, while forwarding verified context over a trusted internal contract.

Never fabricate an `X-User-Id` header from client-sent data and treat it as proof of an authenticated user. If user context is passed between services, mechanisms for sender authentication, integrity, trust boundaries, and anti-spoofing rules must be in place.

## 10. Confused deputy risk

A confused deputy occurs when a component with higher privileges than the caller is tricked into using its own privileges to perform an action the caller is not permitted to perform.

Example:

1. The `portal-api` backend has client credentials with scope `documents.read.all`.
2. The browser sends `GET /documents/other-user-document` with Alice's session cookie.
3. The backend uses its service token to call the document API.
4. The backend skips verifying document ownership for Alice.
5. The document API sees a valid token from `portal-api` and returns the data.

Result: the backend used its broad service privileges to bypass Alice's restrictions.

Measures:

- Authenticate user sessions independently from service identity.
- Enforce object-level authorization at the backend before calling downstream.
- Derive tenant and user context from verified sources, never directly from untrusted parameters.
- If the API needs to check the user itself, use delegated tokens or properly configured token exchange.
- Grant only the minimum required service scopes; avoid system-wide read/write permissions when a task only needs a subset.
- Audit both the service principal and the verified user context when an operation is executed on behalf of a user.

## 11. Constraining scopes, audiences, and tenants

A leaked client credential can cause severe impact if tokens carry broad scopes or work across many APIs.

### 11.1. Minimal scopes

Request only the scopes required for the task. For example, a read-only reporting worker should use `reports.read`, never `reports.write` or `admin`. The authorization server must restrict granted scopes per client registration and policy, rather than automatically granting every scope a client requests.

Scopes do not replace fine-grained authorization. The resource server still needs to verify object permissions, resource state, and tenant context.

### 11.2. Restricted audience/resource

Tokens should be issued for the exact resource server. If the authorization server supports Resource Indicators (RFC 8707), the client can specify `resource` per configured rules; some systems use a dedicated `audience` parameter. Client and server must agree on the specific mechanism.

Do not use one broad-audience token across many APIs unnecessarily. The resource server must reject tokens whose audience is not intended for it.

### 11.3. Tenant context

A service token does not prove the workload has access across all tenants. If a workload operates across multiple tenants:

- Determine the tenant via governed relationships and policies.
- Never trust a `tenant_id` sent unilaterally by a browser or untrusted caller.
- Bind the tenant to the resource, scope, or authorization context per the system model.
- Check tenant at every API and every object.
- Do not share authorization result caches across tenants if the cache key lacks tenant context.

If the authorization server issues tenant-specific tokens, verify tenant claims/metadata per the trust contract. Never infer a tenant from an email domain or client name.

## 12. Authenticating confidential clients

A workload using Client Credentials needs an appropriate client authentication method:

| Method | Description | Security considerations |
|---|---|---|
| `client_secret_basic` | Client sends ID and secret via HTTP Basic over TLS | Secret storage, rotation, never log headers |
| `private_key_jwt` | Client signs an assertion with private key; server verifies public key | Key custody, audience, lifetime, `jti`, and anti-replay |
| `tls_client_auth` | Client authenticates with a TLS certificate | Certificate issuance, storage, renewal, and revocation |
| Workload identity federation | Authorization server trusts identity assertions from configured environment/workload | Trust policy, issuer, audience, subject, and environment boundaries |

Prefer short-lived credentials or workload identity when supported by the platform. If using static client secrets, store them in a secret manager, restrict read permissions, rotate them, and revoke upon suspected exposure.

Never share the same credential across development, staging, and production. Each workload should have its own client registration and permissions to reduce blast radius.

## 13. Access token and credential lifecycle

Access tokens from Client Credentials typically have relatively short lifetimes. When a token expires, the confidential client can re-authenticate and request a new token under the granted authorization.

For this grant, the authorization server usually does not issue a refresh token; RFC 6749 states that a refresh token should not be included in the Client Credentials Grant response. Clients must follow the authorization server's behavior and policy, never assuming a refresh token exists.

Practices:

- Store access tokens only in memory or protected server-side storage, depending on environment.
- Cache tokens by client, audience/resource, and scope set; do not reuse broad tokens for tasks with different permissions.
- Refresh tokens ahead of expiration with a small buffer to avoid sending expired tokens.
- Prevent multiple workers from unnecessarily refreshing/requesting tokens concurrently via single-flight or cache coordination.
- Evict tokens from cache when a client is disabled or credentials are revoked.
- The resource server verifies JWTs per profile or introspects opaque tokens per contract.
- For already-issued JWT bearer tokens, revocation may not take immediate effect if the resource server only checks signature and `exp`; consider short lifetimes, introspection, denylists, or sender-constrained tokens as needed.

Do not log access tokens or client assertions. Tokens are credentials that can be replayed if stolen.

## 14. Reference architectural patterns

### 14.1. SPA and backend

    Browser / SPA
        |
        | OIDC Authorization Code + PKCE
        v
    Authorization server
        |
        | delegated access token
        v
    Browser or BFF
        |
        | user session / authorization context
        v
    Application backend
        |
        | check user + object + tenant policy
        |
        | if needed: delegated token or service token
        v
    Resource API

The SPA holds no client secret. The backend only uses service tokens for tasks belonging to service permissions and must enforce user authorization if requests originate from a user.

### 14.2. Service-to-service

    Scheduled worker
        |
        | client authentication
        | grant_type=client_credentials
        v
    Authorization server
        |
        | access token: aud=reporting-api
        | scope=reports.read
        v
    Reporting API

In this model, there is no browser or end user. The token represents the scheduled worker. Reporting API applies policies for that workload.

### 14.3. Mobile app with backend

    Mobile app -- Authorization Code + PKCE --> Authorization server
        |
        | delegated access token or app session
        v
    Application backend
        |
        | check user authorization
        | workload credential used only for dedicated service tasks
        v
    Downstream API

Do not embed shared client secrets in mobile apps. If device identification is needed, design dedicated device enrollment and do not confuse device identity with user authorization.

## 15. Common mistakes

| Mistake | Risk | Fix |
|---|---|---|
| Embedding client secret in SPA/mobile | Secret is extracted, client is impersonated | Use public-client flow with PKCE or a BFF |
| Using Client Credentials to sign in users | No user authentication; token represents client | Use OIDC Authorization Code Flow |
| Using service token to replace user permissions | Confused deputy and cross-user access | Check user/object policy or use delegated tokens |
| Granting overly broad scopes | Exposed credential causes wide impact | Minimal scopes and restricted audience |
| Using one client registration for all workloads | Hard to revoke individually, larger blast radius | Separate client identities by workload/environment |
| Letting browser send `user_id`/`tenant_id` for backend service-token calls | Caller can spoof context | Derive context from verified session/token and enforce permissions |
| Assuming CORS protects client secrets | CORS does not hide code or credentials downloaded to the browser | Never place secrets in public clients |
| Obfuscating or encrypting secrets in apps and calling them safe | Credentials can still be extracted or exercised at runtime | Keep credentials on the backend or use dedicated workload identity |
| Failing to restrict audience | Token used on other APIs if accepted mistakenly | Resource server verifies `aud` |
| Missing rotation/revocation | Exposed secret can be used long-term | Rotation procedures, client disabling, and monitoring |

## 16. Checklist for deciding whether to use Client Credentials

- [ ] Is the task truly service-to-service, without representing an interactive user?
- [ ] Does the client run in an environment controlled by the organization?
- [ ] Can client credentials be protected with a secret manager, KMS/HSM, mTLS, or workload identity?
- [ ] Is a separate client registration created per workload and environment?
- [ ] Is the `client_credentials` grant explicitly enabled for the client?
- [ ] Do scopes include only necessary permissions?
- [ ] Is audience/resource restricted to the target API?
- [ ] Does the resource server understand the token represents the client and not confuse it with a user?
- [ ] If requests originate from a user, does the backend verify user and object-level permissions?
- [ ] Is tenant context obtained from a trusted source and verified at the API?
- [ ] Do tokens have reasonable lifetimes and get cached properly by scope/audience?
- [ ] Are rotation, revocation, monitoring, and incident response in place for compromised credentials?
- [ ] Are there no shared client secrets or private keys in SPA/mobile/desktop packages?

If confidential client conditions are not met, do not use Client Credentials in software distributed to users. Choose a public-client flow with PKCE or move service-side tasks to a governed backend.

## 17. Practice exercises

1. An SPA needs to read a signed-in user's profile. Explain why Client Credentials is inappropriate and propose an alternative flow.
2. A mobile app contains a `client_secret` in its binary. Describe the steps an attacker could take to extract and abuse the secret.
3. A backend holds a `documents.read.all` service token and receives `document_id` from a browser. Design checks so Alice cannot read Bob's documents.
4. A scheduled worker reads reports for one tenant. Identify the client identity, audience, scope, and how to bind the tenant.
5. Distinguish an access token representing a service from a delegated access token representing user permissions.
6. A team wants to use the same client registration for staging and production. Analyze the risks and propose how to separate environments.
7. The authorization server issues opaque tokens instead of JWTs for Client Credentials. How must the resource server verify the token?
8. A workload's credentials are leaked. List actions to disable the client, rotate credentials, revoke tokens, inspect logs, and limit the blast radius.

## 18. Key terminology

| Term | Meaning |
|---|---|
| Client Credentials Grant | Grant issuing an access token based on the client's identity |
| Public client | Client unable to protect shared credentials |
| Confidential client | Client capable of protecting credentials in a controlled environment |
| Workload identity | Identity of a service, job, or workload |
| Client authentication | Verifying a client with the authorization server |
| Delegated authorization | Permission for a client to act on behalf of a user |
| BFF | Backend for Frontend, keeping tokens/credentials server-side |
| PKCE | Mechanism binding an authorization code to a `code_verifier` |
| Scope | Permission requested/granted according to policy |
| Audience | Intended resource server receiving the token |
| Token Exchange | Mechanism to exchange tokens per RFC 8693 when supported by the authorization server |
| Confused deputy | A privileged component abused to exceed the caller's permissions |
| Least privilege | Granting only the minimum permissions needed for a task |

## 19. Related standard references

- **RFC 6749, Sections 4.4 and 4.4.3:** Client Credentials Grant, requiring the client to be a confidential client and how to handle token responses.
- **RFC 7636:** PKCE, mechanism protecting authorization codes for public clients.
- **RFC 8693:** OAuth 2.0 Token Exchange, used when exchanging tokens by actor, subject, or audience as supported by the authorization server.
- **RFC 8707:** Resource Indicators for OAuth 2.0, how to specify target resource/audience in authorization requests.

Client Credentials is the choice for confidential workloads needing to access resources using the workload's own permissions. It is not a way to ship a secret to every installation of an SPA or mobile app, and it does not represent an end user. When a public application needs user-scoped access, use an appropriate delegated flow; when background tasks are needed, move credentials and grants to a governed backend/workload, restrict scopes/audiences, and enforce permissions at every boundary.

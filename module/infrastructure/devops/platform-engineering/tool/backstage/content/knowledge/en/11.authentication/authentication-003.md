# Configuring Callback URLs and Authentication Environments

## 1. Lesson Objectives

When a developer signs in to Backstage, the browser is redirected to an Identity Provider (IdP) such as GitHub, Google, or Microsoft. After authentication, the IdP redirects the browser back to a Backstage endpoint so the backend can complete the sign-in flow. This return address is the **callback URL**, often also called a redirect URI.

If the callback URL does not match the IdP configuration, users may encounter `redirect_uri_mismatch`, `callback URL is invalid`, login loops, or a login popup that never completes. When deploying behind a reverse proxy, Ingress, or across multiple domains, errors frequently stem from confusing the frontend URL, public backend URL, and internal backend listen port.

This lesson is part of the **Authentication** chapter of **DEVOPS_BACKSTAGE**. After completing it, you will be able to:

- Distinguish `app.baseUrl`, `backend.baseUrl`, and `backend.listen`.
- Explain callback URLs and their role in OAuth/OIDC.
- Determine callback URLs for local, staging, and production environments.
- Configure providers by `auth.environment` and manage client credentials with environment variables.
- Design routing through a reverse proxy/Ingress so callbacks reach the right backend.
- Distinguish Backstage sign-in, User entity mapping, and permissions to call external system APIs.
- Diagnose callback, CORS, HTTPS, state, and redirect issues.

## 2. Distinguishing Frontend, Backend, and Callback URLs

### 2.1. Frontend URL — `app.baseUrl`

`app.baseUrl` is the address users open for the Backstage UI. Examples:

```text
http://localhost:3000
https://portal.example.com
```

This is the frontend URL seen by the browser. In development, the frontend usually runs on port `3000`; in production, users may access it over HTTPS on the default port `443`.

### 2.2. Backend URL — `backend.baseUrl`

`backend.baseUrl` is the public address that the frontend/clients use to call the Backstage backend. Plugin endpoints, including authentication APIs, typically sit under the `/api` prefix.

Examples:

```text
http://localhost:7007
https://portal.example.com
https://api.portal.example.com
```

Do not append `/api` to the end of `backend.baseUrl`; specific routes such as `/api/auth/github/...` are appended by clients/providers.

Crucial point for callbacks: **the IdP must be able to reach the backend via a public URL**. Callbacks normally go to `backend.baseUrl`, not `app.baseUrl` by default. If the frontend and backend are exposed under the same domain, both values may be identical; if domains are separated, the callback must go to the backend domain.

### 2.3. Backend Listen Port — `backend.listen`

`backend.listen.port` is the port the Node.js process listens on inside the host/container. The commonly used development port is `7007`.

For example, a production backend may listen on:

```yaml
backend:
  listen:
    host: 0.0.0.0
    port: 7007
```

Meanwhile, users connect over HTTPS port `443` at the Ingress. The reverse proxy accepts public requests and forwards them to backend port `7007`. Therefore, the callback URL does not necessarily include the internal port `7007`.

### 2.4. Comparison Table

| Setting | Meaning | Example |
| --- | --- | --- |
| `app.baseUrl` | Frontend URL opened by users | `https://portal.example.com` |
| `backend.baseUrl` | Backend URL reachable by browser/IdP | `https://portal.example.com` |
| `backend.listen.port` | Backend process port | `7007` |
| `backend.cors.origin` | Frontend origin permitted to make cross-origin calls to backend | `https://portal.example.com` |
| `auth.environment` | Environment name used to select provider configuration | `production` |

```mermaid
flowchart TB
    B["Browser<br/>app.baseUrl"]
    I["Identity Provider"]
    P["Reverse proxy / Ingress<br/>HTTPS :443"]
    BE["Backstage backend<br/>listen :7007"]
    B -->|"Initiate sign-in"| P
    P -->|"Forward /api/auth/*"| BE
    BE -->|"Redirect to IdP"| I
    I -->|"Callback to backend URL"| P
    P -->|"Forward callback"| BE
    BE -->|"Authentication result"| B
```

The diagram illustrates the logical flow. Frontend and backend may share an origin or use separate origins; callbacks still need to reach the backend's authentication route.

## 3. Callback URLs in OAuth/OIDC

### 3.1. Role of the Callback

The callback URL is the endpoint the Identity Provider redirects the browser back to after the user completes or denies authentication. In OAuth 2.0/OIDC, this URL is commonly known as `redirect_uri`.

A typical flow:

1. The user clicks **Sign in** in Backstage.
2. The frontend starts the sign-in flow via the backend auth API.
3. The backend generates an authorization request and sends the browser to the IdP.
4. The user signs in and grants requested permissions (if applicable).
5. The IdP redirects the browser to the registered callback URL.
6. The backend receives the authorization response, verifies `state`, and exchanges the code/token per provider.
7. Backstage completes authentication, creates internal identity/token information per configuration, and returns the result to the frontend.
8. The frontend uses the authentication credentials to call authorized Backstage APIs.

```mermaid
sequenceDiagram
    actor User as User
    participant FE as Backstage frontend
    participant BE as Backstage auth backend
    participant IdP as Identity Provider

    User->>FE: Click Sign in
    FE->>BE: Start auth provider
    BE-->>FE: Authorization URL
    FE->>IdP: Redirect / open popup
    User->>IdP: Sign in and consent
    IdP->>BE: Redirect to callback URL
    BE->>BE: Validate state and process code
    BE-->>FE: Authentication result
    FE-->>User: Sign-in complete
```

Response details and how the frontend receives results depend on the provider, flow, and Backstage version. The diagram illustrates the core principle: the backend must expose the callback endpoint at the exact address the IdP sends back to.

### 3.2. What Does a Typical Callback URL Look Like?

For many Backstage auth providers, the callback for the popup flow takes the form:

```text
<backend.baseUrl>/api/auth/<provider>/handler/frame
```

Local GitHub example:

```text
http://localhost:7007/api/auth/github/handler/frame
```

Production example:

```text
https://portal.example.com/api/auth/github/handler/frame
```

Some providers or flows use different handlers/routes, such as a redirect flow instead of a popup. Always use **the callback path specified by the documentation of the Backstage provider you are configuring** and register the exact URL in the IdP management console. Never assume every provider uses the same suffix.

### 3.3. Callback Differs from the Sign-In Start Endpoint

| Endpoint | Who Calls It? | Purpose |
| --- | --- | --- |
| Auth start endpoint | Frontend calling backend | Starts the sign-in flow |
| IdP authorization endpoint | Browser visiting IdP | Sign-in / consent |
| Callback handler | IdP redirecting browser back to backend | Receives authorization result |
| Post-login Backstage APIs | Frontend calling backend | Accesses Catalog, Scaffolder, and plugins |

Do not register the start endpoint URL as the callback in the OAuth application. The callback is the address the IdP redirects back to after authorization completes.

## 4. Configuring Authentication for Local Environments

### 4.1. Choosing Local URLs

A common development layout:

| Component | Value |
| --- | --- |
| Frontend | `http://localhost:3000` |
| Backend public URL | `http://localhost:7007` |
| Backend listen | `0.0.0.0:7007` or environment-appropriate host |
| GitHub popup callback | `http://localhost:7007/api/auth/github/handler/frame` |
| Frontend origin | `http://localhost:3000` |

If frontend and backend run on the same machine, the browser can reach both ports. When running inside Docker, ensure the backend port is published to the host if the IdP returns the callback to `localhost:7007`.

### 4.2. Example `app-config.local.yaml`

```yaml
app:
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: http://localhost:3000
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true

auth:
  environment: development
  providers:
    github:
      development:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: usernameMatchingUserEntityName
```

This is an illustrative example for the GitHub provider. Environment variables holding the client ID/secret must be provided to the backend process at startup. Do not write real secret values into configuration files committed to Git.

### 4.3. Registering the Callback in the OAuth Application

In the provider's OAuth application settings:

1. Create or select an OAuth application dedicated to development.
2. Set the homepage/application URL to the local frontend if required by the provider.
3. Set the authorization callback URL to Backstage's callback handler, e.g., `http://localhost:7007/api/auth/github/handler/frame` for the corresponding flow.
4. Store the client ID and client secret in environment variables `AUTH_GITHUB_CLIENT_ID` and `AUTH_GITHUB_CLIENT_SECRET`.
5. Start the backend with `auth.environment: development`.
6. Try signing in and inspect the callback URL in errors/Network tab if the provider rejects it.

Some providers enforce specific policies around `localhost`, callback paths, or the number of registered redirect URIs. Follow the requirements of the provider in use.

## 5. Production Configuration Behind a Reverse Proxy

### 5.1. Single Domain for Portal and API

A common pattern serves both frontend and backend APIs under one public domain:

```text
https://portal.example.com/
https://portal.example.com/api/*
```

Example configuration:

```yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://portal.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://portal.example.com

auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: usernameMatchingUserEntityName
```

The GitHub popup callback in this case is typically:

```text
https://portal.example.com/api/auth/github/handler/frame
```

In the Ingress/reverse proxy configuration:

- Requests to `/` and static assets are routed to wherever the frontend is served.
- Requests to `/api/*`, especially `/api/auth/*`, are routed to the Backstage backend.
- The proxy preserves the callback path or rewrites it only by intentional configuration.
- TLS is terminated at the Ingress/proxy or backend per the deployment architecture.
- The backend receives accurate forwarded host/protocol headers so it generates valid redirect URLs.

The backend can still listen on port `7007` inside the container. Users and the IdP connect over HTTPS `443`; the proxy forwards traffic to the internal port.

### 5.2. Separate Domains for Frontend and Backend

Some organizations deploy:

```text
Frontend: https://portal.example.com
Backend:  https://api.portal.example.com
```

Configuration:

```yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://api.portal.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://portal.example.com
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true

auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
```

The callback now goes to the backend domain:

```text
https://api.portal.example.com/api/auth/github/handler/frame
```

Because the frontend and backend have different origins, CORS must be configured accurately. The origin must match the frontend's scheme, host, and port. Browsers block an HTTPS frontend from calling an HTTP backend as mixed content; both public URLs should use HTTPS in production.

Do not set `backend.baseUrl` to an internal hostname like `http://backstage-backend:7007` if callbacks are sent by an IdP from the Internet. Internal hostnames are only for networking between the proxy and service, not for public callback addresses.

### 5.3. URL and Port Mapping

| Perspective | Local | Same-Domain Production |
| --- | --- | --- |
| User opens frontend | `http://localhost:3000` | `https://portal.example.com` |
| Backend public URL | `http://localhost:7007` | `https://portal.example.com` |
| Backend listen | `7007` | `7007` internal |
| Public ports | `3000`, `7007` | `443` |
| GitHub popup callback | `http://localhost:7007/api/auth/github/handler/frame` | `https://portal.example.com/api/auth/github/handler/frame` |
| CORS origin | `http://localhost:3000` | Same origin, per configuration |

These domains and ports are examples; replace them with your organization's actual DNS, TLS, and routing setup.

## 6. Selecting Authentication Environments with `auth.environment`

### 6.1. Why Are Environments Needed?

A Backstage deployment may need different provider configurations for development, staging, and production. For example:

- Development uses a dedicated OAuth application, localhost callbacks, and test accounts.
- Staging uses a staging domain, a separate IdP client, and test data.
- Production uses the official domain, platform-managed secrets, and production login policies.

`auth.environment` determines which environment configuration Backstage uses under a provider block. Example:

```yaml
auth:
  environment: staging
  providers:
    github:
      staging:
        clientId: ${AUTH_GITHUB_STAGING_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_STAGING_CLIENT_SECRET}
```

When switching to `production`, a corresponding provider configuration under the `production` key must exist. If the environment does not match any declared configuration block, the provider may fail to initialize or report missing configuration.

### 6.2. Organizing Configuration by Environment

| Environment | auth.environment | OAuth Application | Callback |
| --- | --- | --- | --- |
| Development | development | Development client | Localhost URL |
| Staging | staging | Staging client | Staging domain |
| Production | production | Production client | Production portal/API domain |

Use separate clients per environment when allowed by the provider and organizational policy. This isolates callbacks, secrets, scopes, and credential revocation. Even if a provider supports multiple redirect URIs, each exact URL must be registered as required.

### 6.3. Separating Configuration from Secrets

Example configuration referencing environment variables:

```yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
```

Inject environment variables into the backend from the deployment platform's secret manager. Never put client secrets into frontend bundles, repositories, logs, screenshots, or documentation examples with real values.

## 7. Provider Callbacks, Sign-In Resolvers, and User Entities

### 7.1. Providers Authenticate External Identities

An auth provider connects Backstage to an IdP. The provider executes the authorization flow, receives the callback, and fetches profile/token information according to its capabilities. Configuring the client ID/secret and callback URL ensures the backend trusts the right OAuth application.

GitHub provider example:

```yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
```

The exact provider name and settings depend on the backend auth provider package installed in the project.

### 7.2. Sign-In Resolvers Map to Catalog Users

Authenticating successfully with GitHub does not automatically identify which entity in the Software Catalog corresponds to that user. Backstage needs a resolver to map provider identity data to a User entity.

Resolver example:

```yaml
auth:
  providers:
    github:
      production:
        signIn:
          resolvers:
            - resolver: usernameMatchingUserEntityName
```

The `usernameMatchingUserEntityName` resolver looks up a User entity whose entity name matches the username. Other resolvers may rely on email or claims depending on the provider and organizational policy. Choose a unique resolver aligned with Catalog data; do not rely on unverified emails if the provider does not guarantee that attribute.

The User entity must be ingested into the Catalog with a consistent entity reference. If the sign-in resolver cannot find a matching User, the user can authenticate at the IdP yet still fail to complete signing into Backstage.

### 7.3. Authentication Does Not Equal Authorization

Distinguish clearly:

- **Authentication:** determines who the user is.
- **Identity resolution:** links the provider identity to a Backstage User entity.
- **Authorization:** decides what the user is permitted to do.
- **Ownership:** metadata indicating which User/Group is responsible for an entity.

For example, User `linh` signs in via GitHub and maps to `user:default/linh`. That user may belong to Group `payments`; that does not automatically grant permission to deploy to production or read secrets. Operational permissions must be configured via permission policies and target system permissions.

## 8. Callback URLs and External System Integrations

### 8.1. Backstage Auth vs. SCM Integration

Auth provider configuration serves user sign-in. SCM integration configuration serves operations such as reading repositories, registering Catalog locations, or creating repositories from Scaffolder. Both features can use GitHub, yet they have different credentials and purposes.

| Feature | Typical Credential | Purpose |
| --- | --- | --- |
| GitHub sign-in | OAuth client ID/secret | Sign-in and receiving identity info |
| GitHub integration | Backend token/app credential | Reading repositories, discovery, and SCM integrations |
| Delegated user auth | Access token per supported flow/provider | Calling external APIs on behalf of the user |

Do not use an OAuth client secret as a GitHub API token, and do not expose backend tokens to the frontend. Grant minimal scopes per task.

### 8.2. Callback URLs for Multiple Providers

Each provider may have its own callback rules, flows, and endpoints. When adding Google, Microsoft, or another provider:

1. Install the corresponding backend auth provider package.
2. Determine the environment config the deployment uses.
3. Read the callback route required by that provider integration.
4. Register that exact URL in the IdP application.
5. Supply client credentials via a secret manager.
6. Verify redirect URI, scopes, state, and profile/resolver.
7. Test sign-in on the target domain and environment.

Do not copy GitHub's callback path to another provider if that provider's documentation specifies a different route or flow.

## 9. Securing Callbacks and Authentication Environments

### 9.1. Registering Exact Callbacks

The callback URL must match every component validated by the provider:

- Scheme: `http` in some local setups, `https` in production.
- Hostname: `localhost`, staging domain, or production domain.
- Port: explicitly specified when using a non-default port.
- Path: exact callback handler for the provider and flow.
- Trailing slash: match the exact URI expected by the provider.

`http://portal.example.com/...` differs from `https://portal.example.com/...`; `localhost` differs from `127.0.0.1`; `/handler/frame` differs from `/handler/redirect`. Do not use broad wildcard callbacks if the provider supports registering exact URLs.

### 9.2. Protecting OAuth State and Redirect Flows

OAuth flows use the `state` parameter to bind the authorization response to the initial sign-in request, mitigating request forgery risks. Do not skip or disable `state` validation to work around callback errors. If the provider/flow supports PKCE, enable and follow the provider's recommendations.

Validate redirect destinations to avoid sending users to unintended URLs. Use only registered callbacks, HTTPS in production, and trusted reverse proxy configurations.

### 9.3. Managing Client Secrets and Tokens

- Store client secrets in a secret manager or backend runtime environment.
- Rotate secrets if exposure is suspected or according to organizational policy.
- Never log authorization codes, access tokens, refresh tokens, or client secrets.
- Never place backend credentials in frontend config or bundles.
- Restrict scopes strictly to what the provider needs.
- Separate OAuth clients by environment where appropriate.
- Protect auth endpoints via TLS and backend access control layers.

### 9.4. Reverse Proxies and Forwarded Headers

When TLS terminates at the Ingress/proxy, the backend may receive internal HTTP connections. The proxy must forward the original host/protocol information accurately so the backend constructs correct redirect URLs. Trust forwarded headers only from trusted proxies per your deployment architecture; prevent external clients from spoofing headers to alter redirect URLs.

Ensure the proxy forwards `/api/auth/*` intact, supports required HTTP methods/responses, and does not strip OAuth callback query parameters.

## 10. Troubleshooting Callback URLs

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `redirect_uri_mismatch` | Callback in request differs from callback registered at IdP | Compare scheme, host, port, and path; update IdP or Backstage |
| `Callback URL is invalid` | URL not allowlisted or wrong format for provider | Check OAuth application settings and callback route |
| Browser reports `ERR_CONNECTION_REFUSED` | Callback host/port unreachable | Check DNS, port mapping, backend process, and proxy |
| Callback returns `404` | Proxy not routing `/api/auth/*` or wrong provider handler | Check plugin registration and path forwarding |
| Callback returns `502` | Proxy cannot reach upstream backend | Check Service, targetPort, pod readiness, and backend listen |
| Login returns to portal with no User | Sign-in resolver cannot find Catalog User | Check resolver, username/email claim, and User entity |
| CORS error | Frontend and backend have different origins with misconfigured CORS | Compare origin scheme/host/port and backend CORS config |
| Mixed content | HTTPS frontend calling HTTP backend | Use public HTTPS backend URL |
| Works locally but fails in production | OAuth app still has localhost callback or wrong environment | Check `auth.environment`, production domain, and OAuth client |
| Login succeeds but GitHub API calls fail | Confusing sign-in credential with SCM/delegated token | Check integration credentials, delegated auth, and scopes |
| Callback redirects to wrong host/protocol | Incorrect proxy forwarded headers or `baseUrl` | Check `backend.baseUrl`, proxy host/proto, and routing |

### 10.1. Investigation Checklist

1. Read `app.baseUrl` and `backend.baseUrl` for the running environment.
2. Identify the actual callback route used by the provider.
3. Compare the callback in the OAuth application with the URL observed in the request.
4. Check whether `auth.environment` matches the provider config block.
5. Confirm the backend auth provider is registered and listening.
6. Check DNS, TLS, Ingress, and `/api/auth/*` routing.
7. Inspect backend logs to distinguish state errors, code exchange errors, resolver errors, and network errors.
8. Verify the User entity and sign-in resolver after OAuth completes.

Do not share authorization codes, tokens, or client secrets when submitting support logs. Redact sensitive values before attaching logs.

## 11. Hands-On Exercise: Configuring GitHub Sign-In for Local and Production

### Scenario

A platform team wants developers to sign in to Backstage with GitHub. Local development uses frontend port `3000` and backend port `7007`; production is accessed at `https://portal.example.com` through an Ingress.

### Steps

1. Confirm the GitHub backend auth provider is installed and registered in the backend.
2. Create an OAuth application for development and register the local callback matching the active flow, e.g., `http://localhost:7007/api/auth/github/handler/frame`.
3. Provide the client ID/secret via environment variables; do not write secrets into the repository.
4. Configure `app.baseUrl`, `backend.baseUrl`, `backend.listen`, and `auth.environment: development`.
5. Configure the GitHub sign-in resolver to map usernames to User entities in the Catalog.
6. Ensure a matching User entity exists and is ingested by the Catalog.
7. Start Backstage, attempt sign-in, and inspect Network/logs during the callback.
8. Create a separate OAuth application for production if provider policy allows; register the callback using the public domain.
9. Set `app.baseUrl` and `backend.baseUrl` for the production topology; keep the backend listen port internal.
10. Configure Ingress to forward `/api/auth/*` to the backend and ensure HTTPS.
11. Supply production secrets via a secret manager; set `auth.environment: production`.
12. Sign in on the production domain; verify User identity, Catalog APIs, and protected features.

### Completion Criteria

- Frontend and backend URLs are configured accurately per environment.
- Callback URL registered at the IdP matches the actual callback.
- Backend listens on the right port and the proxy routes the expected endpoints.
- Secrets are absent from the repository and frontend bundle.
- OAuth flow completes and the sign-in resolver maps to a valid User entity.
- Authentication, Identity resolution, Authorization, and SCM integration are clearly distinguished.
- Able to explain how to diagnose `redirect_uri_mismatch`, CORS, 404, and 502 errors.

### Self-Check Questions

1. Why is the callback URL usually based on `backend.baseUrl`?
2. How do `app.baseUrl` and `backend.listen.port` differ?
3. Why cannot a local callback URL be used for production?
4. How does `auth.environment` select provider configuration?
5. What role does the sign-in resolver play after the IdP authenticates a user?
6. Why must OAuth client secrets never be placed in the frontend?
7. Why does a successful sign-in not imply permission to deploy?

## 12. Principles for Configuring Callback URLs

- Set frontend and backend URLs accurately according to the actual topology.
- Register callbacks with the exact scheme, host, port, path, and provider flow.
- Use HTTPS for production domains; keep the backend listen port internal behind a reverse proxy.
- Align `auth.environment` with the provider environment blocks.
- Supply client ID/secrets to the backend via a secret manager or environment variables.
- Verify the sign-in resolver and User entity after the callback succeeds.
- Configure CORS when frontend and backend use different origins.
- Protect state, redirects, secrets, and tokens; never disable security checks to bypass errors.
- Distinguish Backstage sign-in from SCM integration, delegated auth, and authorization.

## References

- [Backstage — Authentication](https://backstage.io/docs/auth/): authentication system overview.
- [Backstage — Sign-in Identity Resolution](https://backstage.io/docs/auth/identity-resolver/): choosing resolvers and linking User entities.
- [Backstage — Configuration](https://backstage.io/docs/conf/): environment configuration and environment variables.
- [Backstage — Deployment](https://backstage.io/docs/deployment/): deploying backend and frontend across production infrastructure.

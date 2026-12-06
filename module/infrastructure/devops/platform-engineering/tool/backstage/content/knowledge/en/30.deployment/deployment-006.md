# Configuring Real Auth Providers and Callbacks for the Deployment Domain

## Learning objectives

After this lesson in the **Deployment** chapter of **DEVOPS_BACKSTAGE**, you can:

1. Distinguish signing into Backstage from delegating access to third-party services.
2. Select an auth provider suited to the organization's identity system, such as GitHub, Google, Okta, or an identity proxy.
3. Create an OAuth/OIDC application with the right Homepage URL, JavaScript origin, redirect URI, and sign-out URI.
4. Install a provider module into the Auth backend and configure `SignInPage` on the frontend.
5. Configure a sign-in resolver to map an external identity to a `User` entity in the Software Catalog.
6. Configure client ID, client secret, environment, and sessions for production.
7. Distinguish `app.baseUrl`, `backend.baseUrl`, `backend.listen`, and the callback URL.
8. Configure callbacks for public domains when Backstage runs behind an ingress, reverse proxy, or uses separate frontend/backend domains.
9. Verify TLS, CORS, cookies, origins, and route forwarding in the OAuth flow.
10. Verify end-to-end login and troubleshoot `redirect_uri_mismatch`, origin mismatch, and `User not found`.
11. Protect credentials, resolvers, provider scopes, and production sign-in policies.
12. Build checklists for domain changes, secret rotation, and operating auth providers in DEVOPS_BACKSTAGE.

## 1. Why configure a real auth provider?

Backstage often starts with guest sign-in so developers can run the portal on their local machines. The Guest provider maps every user to the same identity. This is helpful when learning or inspecting the UI, but unsuitable for production because the system cannot identify who is actually signing in.

When deploying DEVOPS_BACKSTAGE for an organization, connect Backstage to a real identity system:

- GitHub or GitHub Enterprise OAuth for organizations managing accounts on GitHub.
- Google OAuth for organizations using Google Workspace.
- Okta or an OpenID Connect (OIDC) provider for corporate identity.
- Microsoft Entra ID, GitLab, or other providers supported by Backstage.
- AWS ALB, Google IAP, or Cloudflare Access if the organization authenticates users at an identity-aware proxy.

Provider settings must match the deployment domain. An app running on localhost can use a localhost callback; when deployed behind HTTPS ingress, the Identity Provider must redirect the browser back to the Auth backend's public callback. If the registered URL does not match the URL Backstage uses, the provider will reject the OAuth flow.

A complete configuration has three parts:

1. Provider application in the identity system: client ID, client secret, allowed origin, and redirect URI.
2. Backstage Auth backend: provider module, credentials configuration, callback endpoint, and sign-in resolver.
3. Backstage frontend: `SignInPage` displaying the sign-in method and delivering the result to the app.

Missing any one of these three parts can leave the provider created yet users still unable to sign in.

## 2. Distinguishing sign-in and access delegation

Backstage auth supports two different purposes.

| Purpose | Meaning | Example |
| --- | --- | --- |
| Sign-in | Identifies the person using Backstage and creates a Backstage user identity | An employee signs into the portal using GitHub or Okta |
| Access delegation | Allows plugins to call third-party services on the user's behalf | A CI/CD plugin uses a GitHub token to view workflows or trigger a rebuild |

A provider can be configured for access delegation without being permitted for sign-in. To use a provider as a login method, declare a sign-in resolver in the backend and add the provider to `SignInPage` in the frontend.

An organization may install multiple providers for various plugins, yet typically needs only one primary provider for sign-in. If allowing the same person to sign in with multiple providers, resolvers must map them to the exact same Backstage user identity. Otherwise, one person could receive multiple identities or inconsistent ownership.

### 2.1. General OAuth flow

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as Backstage Frontend
    participant A as Auth Backend
    participant I as Identity Provider
    participant C as Software Catalog

    B->>F: Open portal and choose Sign in
    F->>A: GET /api/auth/github/start
    A->>I: Redirect to OAuth authorize
    I->>B: Display login and consent page
    B->>I: User authenticates
    I->>A: Redirect back to /api/auth/github/handler/frame
    A->>I: Exchange authorization code for token
    A->>C: Sign-in resolver looks up User entity
    C-->>A: User entity and ownership
    A-->>F: Return auth response via popup
    F-->>B: Complete sign-in to Backstage
~~~

Common endpoints for a provider:

| Endpoint | Role |
| --- | --- |
| `/api/auth/{provider}/start` | Starts the authentication flow and redirects to the Identity Provider |
| `/api/auth/{provider}/handler/frame` | Receives the OAuth callback and completes handling inside the popup |
| `/api/auth/{provider}/refresh` | Refreshes the session/token when supported by the provider |
| `/api/auth/{provider}/logout` | Ends the provider session when supported |

The callback is typically the `handler/frame` endpoint. This is the address the Identity Provider calls back after the user finishes logging in. It belongs to the Auth backend, not the frontend homepage.

## 3. Getting Backstage URLs right

Four settings commonly confused during deployment are `app.baseUrl`, `backend.baseUrl`, `backend.listen`, and the callback URL.

| Setting | Meaning | Production example |
| --- | --- | --- |
| `app.baseUrl` | Public URL of the frontend seen by users in their browser | `https://backstage.example.com` |
| `backend.baseUrl` | Public URL used by the frontend to call the backend | `https://backstage.example.com` |
| `backend.listen` | Address and port the backend process binds inside the container/host | `0.0.0.0:7007` |
| OAuth callback URL | Public URL of the Auth backend for Identity Provider redirects | `https://backstage.example.com/api/auth/github/handler/frame` |

### 3.1. app.baseUrl

`app.baseUrl` must match the origin users see in the browser address bar, including scheme, hostname, and port if any.

Example:

~~~yaml
app:
  baseUrl: https://backstage.example.com
~~~

If users open the portal at `https://portal.example.com` while `app.baseUrl` is set to `http://backstage.internal:3000`, the Auth backend can reject the origin when completing sign-in.

Do not set `app.baseUrl` to a Kubernetes service name, Docker hostname, or `localhost` in production.

### 3.2. backend.baseUrl

`backend.baseUrl` is the URL the frontend uses to reach the Backstage backend. For same-domain deployments, it usually matches `app.baseUrl` because the reverse proxy receives public requests and routes API paths to the backend.

~~~yaml
backend:
  baseUrl: https://backstage.example.com
~~~

If the frontend and backend are exposed on two different domains, `backend.baseUrl` must be the backend domain reachable by browsers. Never use an internal service DNS as `backend.baseUrl` if browsers cannot resolve or connect to that address.

### 3.3. backend.listen

`backend.listen` controls where the backend process listens. This value can be an internal address inside the container:

~~~yaml
backend:
  listen:
    host: 0.0.0.0
    port: 7007
~~~

`backend.listen` is not the callback URL. A backend can listen on `0.0.0.0:7007` while being publicly exposed by a reverse proxy at `https://backstage.example.com`.

### 3.4. Callback URL

With the GitHub provider, the default callback typically takes the form:

~~~text
https://BACKEND_PUBLIC_DOMAIN/api/auth/github/handler/frame
~~~

If the Auth backend is exposed at `https://backstage.example.com`, the corresponding callback is:

~~~text
https://backstage.example.com/api/auth/github/handler/frame
~~~

The callback must satisfy:

- Uses HTTPS scheme in production.
- Has the exact public hostname reachable by the Identity Provider.
- Has the exact provider ID in the path, e.g., `github`, `google`, or `okta`.
- Has the exact path `/api/auth/{provider}/handler/frame`.
- Is not incorrectly rewritten or path-stripped by a reverse proxy.
- Is declared accurately in the OAuth/OIDC application.

Never register a callback with `localhost`, an internal hostname, a private IP, or HTTP when the production portal runs on HTTPS.

## 4. Choosing a domain topology for deployment

There are two common topologies. Decide on the topology before creating the OAuth application to avoid changing callbacks after release.

### 4.1. Frontend and backend on the same public domain

This is the simple, commonly recommended setup:

~~~text
Browser
  |
  | https://backstage.example.com
  v
Ingress / Reverse Proxy
  |-- /          -> Frontend
  |-- /api/*     -> Backstage Backend
                       |
                       | /api/auth/github/handler/frame
                       v
                 Auth Backend
~~~

Configuration:

~~~yaml
app:
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com
  listen:
    host: 0.0.0.0
    port: 7007
~~~

GitHub OAuth App:

~~~text
Homepage URL:
https://backstage.example.com

Authorization callback URL:
https://backstage.example.com/api/auth/github/handler/frame
~~~

In this topology, browser and APIs share the same origin. The reverse proxy must route `/api/*` to the backend and everything else to the frontend. The public callback still passes through the reverse proxy and ultimately reaches the Auth backend.

### 4.2. Frontend and backend on separate domains

Some organizations expose frontend and backend across two subdomains:

~~~text
Browser
  |
  | https://portal.example.com
  v
Frontend
  |
  | API calls
  v
https://portal-api.example.com
  |
  v
Auth Backend
~~~

Configuration:

~~~yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://portal-api.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://portal.example.com
    credentials: true
~~~

GitHub OAuth App:

~~~text
Homepage URL:
https://portal.example.com

Authorization callback URL:
https://portal-api.example.com/api/auth/github/handler/frame
~~~

In this case:

- `app.baseUrl` is the frontend origin.
- `backend.baseUrl` is the public backend origin.
- `backend.cors.origin` must permit the exact frontend origin.
- If the frontend needs to send credentials/cookies to the backend, CORS must support credentials and not use a wildcard origin.
- Both domains require valid TLS.
- Browsers must be able to reach both the backend API and the callback endpoint.

Do not use a CORS wildcard when credentials are enabled. Allow only the origins strictly needed.

### 4.3. Avoid deploying under unverified path prefixes

Some ingresses place the portal under a subpath such as `/developer` or `/backstage`. Subpath configurations can affect asset paths, API routes, callback URIs, and reverse proxy rewrites.

If deploying this way, verify that your Backstage version and ingress support base paths properly. Do not prepend a prefix to the callback URL expecting Backstage to detect it automatically. Inspect the final public route the Auth backend actually receives and register that exact URI with the Identity Provider.

If possible, use a dedicated subdomain like `backstage.example.com` to reduce routing and OAuth callback complexity.

## 5. Creating a real OAuth application on GitHub

The primary example in this lesson uses GitHub OAuth. Similar steps apply to other providers, though field names may vary.

### 5.1. Creating the OAuth App

In GitHub Developer Settings, create an OAuth App for Backstage.

Settings:

| GitHub field | Value |
| --- | --- |
| Application name | Backstage Developer Portal |
| Homepage URL | Public frontend URL |
| Authorization callback URL | Public Auth backend URL ending in `/api/auth/github/handler/frame` |

Example when sharing a domain:

~~~text
Homepage URL:
https://backstage.example.com

Authorization callback URL:
https://backstage.example.com/api/auth/github/handler/frame
~~~

If the backend is on a separate domain:

~~~text
Homepage URL:
https://portal.example.com

Authorization callback URL:
https://portal-api.example.com/api/auth/github/handler/frame
~~~

Homepage URL and callback URL serve different purposes. Homepage is where users go; callback is the backend endpoint receiving the authorization response.

### 5.2. Storing Client ID and Client Secret

After creating the OAuth App, GitHub provides a Client ID and Client Secret.

- Client ID identifies the OAuth application.
- Client Secret is used by the Auth backend when exchanging the authorization code for a token.
- Never put the Client Secret in the frontend bundle.
- Never commit secrets to `app-config.yaml`.
- Never pass secrets via template inputs, Catalog annotations, or logs.
- Use a secret manager or runtime environment variables.

Do not share a single OAuth App across local, staging, and production if that makes callbacks and access harder to control. Separating applications by environment keeps redirect URIs, secrets, and permissions clear.

### 5.3. OAuth App and GitHub App

GitHub OAuth Apps and GitHub Apps manage scopes differently.

- OAuth Apps use OAuth scopes requested during the authentication flow.
- GitHub Apps manage permissions via the app's installation configuration; scopes requested from the frontend do not override permissions granted to the GitHub App.
- Check the README of installed GitHub plugins to see required permissions.
- Grant only the minimum permissions needed for required features.

Never grant repository write or organization administration permissions just so users can sign into Backstage.

## 6. Installing the GitHub provider into the Auth backend

With the new Backstage backend system, providers are installed as backend modules.

From the Backstage root directory:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-auth-backend-module-github-provider
~~~

In `packages/backend/src/index.ts`, register the Auth backend and the GitHub provider module:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-auth-backend'));
backend.add(import('@backstage/plugin-auth-backend-module-github-provider'));

// Other plugins and modules of the application are registered here.

backend.start();
~~~

If the project already registers the auth backend, do not add the plugin twice. Just confirm the GitHub provider module is installed and loaded in the same backend instance.

### 6.1. Configuring the provider ID

In config, the provider ID is `github`:

~~~yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
~~~

The provider ID in config must match the registered provider module. If config uses `github` but the backend does not load the GitHub provider module, the Auth backend cannot handle that provider.

## 7. Configuring app-config for production

The following example uses the same public domain for frontend and backend:

~~~yaml
app:
  title: DEVOPS_BACKSTAGE
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com
  listen:
    host: 0.0.0.0
    port: 7007

auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

`AUTH_GITHUB_CLIENT_ID` and `AUTH_GITHUB_CLIENT_SECRET` must be injected into the backend process from a secret manager or runtime environment.

### 7.1. Environment-specific configuration

Keep shared config in `app-config.yaml` and environment-specific config in `app-config.production.yaml`.

Production file example:

~~~yaml
app:
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com

auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

In the development file:

~~~yaml
app:
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007

auth:
  environment: development
  providers:
    github:
      development:
        clientId: ${AUTH_GITHUB_DEV_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_DEV_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

Backstage selects the provider configuration matching `auth.environment`. If `auth.environment` is `production` while only `github.development` is declared, the provider will lack configuration for the active environment.

### 7.2. Environment variables and secrets

Commonly used variables:

~~~text
AUTH_GITHUB_CLIENT_ID
AUTH_GITHUB_CLIENT_SECRET
AUTH_GITHUB_DEV_CLIENT_ID
AUTH_GITHUB_DEV_CLIENT_SECRET
~~~

In Kubernetes, values can be injected from Secrets via environment variables or secret manager integrations. On other container platforms, use an equivalent secret management mechanism.

Notes:

- Environment variables must exist in the actual running backend process.
- Do not assume variables in `.env` files are automatically read by a production Auth backend.
- Never print the full environment to logs.
- Never run `config print` in production if the output might contain secrets.
- Rotate client secrets per your Identity Provider's procedure and update runtime secrets.
- Never share the same client secret between development and production.

## 8. Adding GitHub to the frontend SignInPage

The backend provider only supplies authentication endpoints. The frontend must also display the sign-in option.

The following example uses Backstage's new frontend system:

~~~tsx
import { githubAuthApiRef } from '@backstage/core-plugin-api';
import { SignInPage } from '@backstage/core-components';
import { SignInPageBlueprint } from '@backstage/plugin-app-react';
import { createFrontendModule } from '@backstage/frontend-plugin-api';

const signInPage = SignInPageBlueprint.make({
  params: {
    loader: async () => props => (
      <SignInPage
        {...props}
        provider={{
          id: 'github-auth-provider',
          title: 'GitHub',
          message: 'Sign in using GitHub',
          apiRef: githubAuthApiRef,
        }}
      />
    ),
  },
});

export const authFrontendModule = createFrontendModule({
  pluginId: 'app',
  extensions: [signInPage],
});
~~~

Add `authFrontendModule` to the `features` list of `createApp` in `packages/app/src/App.tsx` alongside existing frontend plugins/modules.

If your application still uses the legacy frontend system, use the `SignInPage` configuration approach for that frontend version. Do not mix new frontend system APIs with legacy examples.

### 8.1. Provider IDs on frontend and backend

The frontend uses the corresponding `apiRef` to call the auth API. The backend uses the provider ID in `app-config` and module registration.

For GitHub:

- Backend provider config key: `github`.
- Backend package: `@backstage/plugin-auth-backend-module-github-provider`.
- Frontend API ref: `githubAuthApiRef`.
- Frontend `SignInPage` provider displays the name GitHub.

Ensure the frontend API ref and backend provider point to GitHub together. If the frontend shows the button while the backend has not registered the provider, login will fail.

### 8.2. Do not leave Guest in production

Development setups may keep Guest so developers can run locally quickly. In production:

- Remove the guest provider from `SignInPage`.
- Do not register the guest provider in production config.
- Display only providers approved by the organization.
- Verify routes and policies so unauthenticated users cannot access internal data.

Guest identity is not a safe fallback when an OAuth provider experiences an outage.

## 9. Configuring sign-in resolvers and User Catalog

Successful OAuth only proves the Identity Provider authenticated an account. Backstage also needs to determine which `User` entity that account corresponds to.

A sign-in resolver performs the mapping between external identities and Backstage identities.

### 9.1. Prefer immutable GitHub user IDs

GitHub usernames can be renamed and later claimed by someone else. Therefore, for GitHub, use the `userIdMatchingUserEntityAnnotation` resolver based on the immutable GitHub user ID.

Configuration:

~~~yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

The corresponding `User` entity needs the annotation:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: platform-engineer
  annotations:
    github.com/user-id: '12345678'
spec:
  profile:
    displayName: Platform Engineer
    email: engineer@example.com
  memberOf:
    - platform-engineering
~~~

`12345678` is an illustrative ID. Sync the real GitHub user ID from a trusted organizational source.

### 9.2. Email-based resolvers

Some providers such as Google or Okta can use an email resolver:

~~~yaml
signIn:
  resolvers:
    - resolver: emailMatchingUserEntityAnnotation
~~~

The resolver must rely on an email that is verified or supplied by an authoritative organizational source. An email merely matching a Catalog entity does not prove the person signing in owns that address.

If using `emailLocalPartMatchingUserEntityName`, configure `allowedDomains` to restrict organizational domains:

~~~yaml
signIn:
  resolvers:
    - resolver: emailLocalPartMatchingUserEntityName
      allowedDomains:
        - example.com
~~~

Do not use the email local-part as an identifier if the organization can have duplicate names or uncontrolled email domains.

### 9.3. Configure only the resolvers actually needed

Backstage recommends using only one sign-in resolver per provider in typical cases. Adding multiple resolvers increases complexity and can introduce account hijacking risks if resolvers map inconsistently.

If users can sign in with multiple providers, ensure the providers map the same person to the same `user:default/name` and identical ownership references.

### 9.4. Do not bypass the Catalog user check in production

Many built-in resolvers require a `User` entity to exist in the Catalog. If the identity provider authenticates successfully but no `User` is found, Backstage rejects the sign-in.

The right solution is usually syncing Users/Groups from HR, Entra ID, a GitHub organization, or an authoritative identity source. Do not enable `dangerouslyAllowSignInWithoutUserInCatalog` just to skip provisioning errors without reviewing permissions and onboarding.

## 10. Google OAuth and Okta OIDC

GitHub is the main example. Other providers follow a similar structure, though field names and Identity Provider settings differ.

### 10.1. Google OAuth

In Google Cloud Console, create an OAuth Client ID of type Web Application.

Settings:

| Google field | Production value |
| --- | --- |
| Authorized JavaScript origins | `https://backstage.example.com` |
| Authorized Redirect URIs | `https://backstage.example.com/api/auth/google/handler/frame` |

If frontend/backend use separate domains:

- JavaScript origin is the frontend domain.
- Redirect URI is the public backend domain ending in `/api/auth/google/handler/frame`.

Backstage configuration:

~~~yaml
auth:
  environment: production
  providers:
    google:
      production:
        clientId: ${AUTH_GOOGLE_CLIENT_ID}
        clientSecret: ${AUTH_GOOGLE_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: emailMatchingUserEntityAnnotation
~~~

The Google provider requires OpenID profile/email scopes suited to the login flow. If using a Google OAuth consent screen in External mode, check publishing status and test user lists per Google Workspace policy.

User entities can use the `google.com/email` annotation if the chosen resolver is `emailMatchingUserEntityAnnotation`.

### 10.2. Okta OIDC

In the Okta Admin Console, create an Application Integration with:

- Sign-in method: `OIDC - OpenID Connect`.
- Application type: `Web Application`.
- Grant type: `Authorization Code`, plus `Refresh Token` if session refresh is needed.
- Sign-in redirect URI: public Auth backend domain plus `/api/auth/okta/handler/frame`.
- Sign-out redirect URI: public Backstage URL per app config.

Example:

~~~text
Sign-in redirect URI:
https://backstage.example.com/api/auth/okta/handler/frame

Sign-out redirect URI:
https://backstage.example.com
~~~

Backstage configuration:

~~~yaml
auth:
  environment: production
  providers:
    okta:
      production:
        clientId: ${AUTH_OKTA_CLIENT_ID}
        clientSecret: ${AUTH_OKTA_CLIENT_SECRET}
        audience: ${AUTH_OKTA_DOMAIN}
        signIn:
          resolvers:
            - resolver: emailMatchingUserEntityAnnotation
~~~

The `audience` value and auth server options depend on your Okta organization. Retrieve the exact domain and authorization server ID from the created Okta application.

### 10.3. Choosing a provider by identity architecture

| Scenario | Selection direction |
| --- | --- |
| Developer accounts reside on GitHub | GitHub OAuth or GitHub Enterprise |
| Employees use Google Workspace | Google OAuth |
| Enterprise manages SSO via Okta | Okta OIDC |
| Organization uses Microsoft Entra ID | Microsoft/Azure provider |
| Identity-aware proxy already at ingress | Corresponding provider such as AWS ALB, Google IAP, or Cloudflare Access |
| Custom OAuth/OIDC gateway | OAuth 2 Custom Proxy or suitable provider |

If ingress already authenticates users via a proxy, decide explicitly whether Backstage trusts identity from the proxy via the matching provider or performs OAuth directly. Avoid creating two overlapping sign-in flows without unified identity mapping.

## 11. Configuring the reverse proxy and ingress

Auth callbacks must travel over the same public path configured on the Identity Provider. The reverse proxy must not send callbacks to a static frontend server or another backend lacking the Auth plugin.

### 11.1. Routing callbacks to the Auth backend

With a single-domain topology, ingress needs to route:

~~~text
/                  -> Backstage frontend
/api/*             -> Backstage backend
/api/auth/*        -> Auth backend routes inside Backstage backend
~~~

If there is a specific rule for `/api/auth/*`, ensure it is not overridden by another broader route.

Conditions to check:

- Preserve the `/api/auth/{provider}/handler/frame` path.
- Preserve OAuth callback query parameters.
- Forward public HTTPS requests to the right backend.
- Do not rewrite the provider path into another path.
- Do not redirect callbacks to an internal hostname.
- Ensure callbacks are not blocked by a WAF due to valid query strings or methods.
- Keep public host/protocol configuration consistent across the proxy.
- Both browsers and the Identity Provider must be able to reach the public endpoint.

### 11.2. TLS and scheme

Production should use HTTPS from browsers to ingress and HTTPS for callbacks registered with the Identity Provider.

If TLS terminates at the load balancer:

- External URLs must still be HTTPS.
- The backend must receive proxied requests properly configured.
- Do not allow callbacks to be generated as HTTP or pointing to internal ports.
- Cookies/sessions must operate in a secure context.
- Certificates for public domains must be valid and trusted by browsers.

### 11.3. CORS when separating domains

If app and backend reside on two separate origins, configure CORS for the exact frontend origin:

~~~yaml
backend:
  cors:
    origin: https://portal.example.com
    credentials: true
~~~

Do not use a wildcard origin when credentials are enabled. If multiple frontend domains exist, list permitted origins per organizational policy. Do not open CORS to all domains just to bypass login errors.

### 11.4. Do not confuse callback with callbackUrl

Some providers offer an optional `callbackUrl` config. With GitHub, `callbackUrl` is only needed when the Auth backend is not the direct recipient of callbacks—for example, when using an intermediate service or a shared OAuth app across multiple Backstage instances.

In common topologies:

- Do not manually set `callbackUrl`.
- The Identity Provider registers the Auth backend's default callback.
- The callback URI must match the public domain and actual path.
- Do not set `callbackUrl` to the frontend root URL.

If using a callback intermediary, ensure the intermediary securely forwards authorization responses to the right Backstage instance and protects state/nonce per that design.

## 12. Verifying origins, cookies, and sessions

Backstage Auth uses a popup-based flow where the callback handler returns results to the frontend window. This flow enforces nonce checks and CSRF protection. Do not disable these checks or write an arbitrary custom callback route to bypass them.

Items to verify:

- `app.baseUrl` origin matches the origin open in the browser.
- The backend base URL called by the frontend is a valid public address.
- Callbacks complete on the exact expected domain.
- Browsers permit popups under current policies.
- Provider cookies are created and sent with the right domain/scheme.
- The `/refresh` endpoint succeeds after a page reload.
- No proxy rewrites strip required headers or cookies.
- Multiple host aliases do not cause origins to change mid-flow.

If users can reach the portal via multiple domain aliases, pick one canonical domain and redirect aliases to it. Allowing multiple origins for sign-in uses experimental configuration and requires careful security review; never replace canonical URLs with wildcards.

### 12.1. Session duration

Providers may support `sessionDuration`. Example:

~~~yaml
auth:
  providers:
    github:
      production:
        sessionDuration: 24h
~~~

Exact values depend on the provider and supported duration formats. Balance login experience against security policy, token lifetimes, and refresh capability. Do not set overly long sessions solely to prevent users from signing in again.

## 13. Pre-deployment configuration checks

Before releasing to production:

1. Verify production `app-config` has the right `app.baseUrl`.
2. Verify `backend.baseUrl` is a public URL reachable by browsers.
3. Verify `backend.listen` is used only for internal binding.
4. Verify `auth.environment` is `production`.
5. Verify `auth.providers.github.production` has both client ID and secret.
6. Verify the provider module is installed and registered.
7. Verify `SignInPage` includes the GitHub provider.
8. Verify the sign-in resolver maps to the right Catalog User.
9. Verify the OAuth App callback URL matches character-for-character.
10. Verify ingress routes `/api/auth/*` to the backend.
11. Verify TLS certificates and CORS if using separate origins.
12. Verify production no longer includes the guest provider.

You can validate configuration using:

~~~bash
yarn backstage-cli config:check --strict
~~~

This command checks config schemas and structure. If you need to diagnose runtime config, use `config print` in a local/test environment and ensure outputs containing client secrets or sensitive data are never shared.

### 13.1. Checking backend startup logs

When a provider is configured properly, the Auth backend registers the provider. If a package is missing, config is wrong, or environment variables are absent, the backend may skip the provider in development or fail during production startup.

Inspect startup logs to confirm the provider is configured. Never log client secret values.

### 13.2. Testing the OAuth start route

You can open the start endpoint in a browser to observe the redirect:

~~~text
https://backstage.example.com/api/auth/github/start?env=production
~~~

Expected:

- Auth backend receives the request.
- Provider is selected per `env=production`.
- Browser redirects to the GitHub authorize endpoint.
- After login, GitHub redirects back to the registered callback.

Do not manually call the callback with a fake code to test. The callback requires an authorization code/state issued by the Identity Provider in a valid flow.

## 14. Post-deployment end-to-end testing

Perform in staging before production, then run a production smoke test with an authorized account.

### 14.1. Testing sign-in

1. Open the portal's canonical URL.
2. Confirm `SignInPage` displays GitHub or the selected provider.
3. Click sign in.
4. Confirm the browser redirects to the right Identity Provider.
5. Sign in with an authorized staging account.
6. Approve the requested scopes.
7. Confirm the callback returns to the public Auth backend.
8. Confirm the popup closes and Backstage displays the user identity.
9. Confirm the `User` entity resolves.
10. Reload the page and verify the session persists per policy.

### 14.2. Checking identity

After sign-in:

- User entity reference has the right namespace/name.
- User has appropriate ownership references attached.
- Group membership reflects the Catalog.
- Component owners display the right groups.
- Users not on allowlists or lacking a valid User entity are rejected per policy.

Do not merely check that the Sign in button disappears. Verify identity and ownership are assigned accurately.

### 14.3. Testing refresh

Open browser Developer Tools, go to Network, and filter for `/refresh`. Verify requests to:

~~~text
https://backstage.example.com/api/auth/github/refresh
~~~

Inspect responses, cookies, and origins. Some providers may report no session if the user has never logged into that provider; focus on the provider under test.

## 15. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `redirect_uri_mismatch` | Registered callback differs from what Backstage sends | Compare scheme, host, port, and path character by character |
| GitHub reports invalid redirect URI | Using `localhost` or internal service URL in production | Register the Auth backend's public HTTPS callback |
| Callback returns 404 | Ingress does not route `/api/auth/*` to backend | Check routing and rewrite rules |
| Callback returns 502/504 | Backend unreachable or timed out | Check service, port, readiness, and upstream |
| `Login failed: Origin is not allowed` | `app.baseUrl` does not match browser origin | Set `app.baseUrl` to the canonical public frontend URL |
| `Provider is not configured to support sign-in` | Missing `signIn.resolvers` or provider only for delegation | Add the right resolver for the provider and check config |
| `Auth provider registered ... is misconfigured` | Missing client ID/secret, wrong environment, or missing module | Check runtime env, provider block, and backend registration |
| `User not found` | Resolver cannot find `User` entity | Check Catalog User, annotations, and identity ID |
| User gets multiple identities | Multiple provider resolvers inconsistent | Standardize mapping to the same entity reference |
| Popup opens then closes with error | Incorrect callback or `postMessage` origin | Check `app.baseUrl`, `backend.baseUrl`, and browser console |
| Login succeeds but reload logs out | Refresh request/cookie failing | Check `/refresh`, domain, HTTPS, CORS, and cookies |
| CORS error when frontend/backend split | Wrong `backend.cors.origin` or missing credentials | Permit exact frontend origin and configure credentials |
| Provider missing from `SignInPage` | Frontend API ref or module not added | Check `SignInPage` and frontend features |
| Backend lacks provider route | Auth provider module not registered | Check `packages/backend/src/index.ts` |
| Callback goes to internal hostname | Wrong `backend.baseUrl` or proxy host | Set `backend.baseUrl` to the public backend URL |
| Login fails only in production | Production config differs from dev or secrets not injected | Check `auth.environment` and runtime environment variables |
| Google reports invalid origin | Wrong Authorized JavaScript origin | Declare exact frontend origin in Google Console |
| Okta reports invalid redirect URI | Sign-in redirect URI domain not updated | Update Okta redirect URI and sign-out URI |
| GitHub user does not match Catalog | Missing or wrong user ID annotation | Sync accurate `github.com/user-id` |
| Email sign-in resolver misses user | Email mismatch with annotation/profile | Sync authoritative emails and pick fitting resolver |

### 15.1. redirect_uri_mismatch

This is the most common error when changing domains. Check in order:

1. Read the callback URL registered on GitHub/Google/Okta.
2. Identify the public backend URL Backstage is using.
3. Append `/api/auth/{provider}/handler/frame`.
4. Verify HTTPS/HTTP and port.
5. Check whether the reverse proxy adds or strips path segments.
6. Update the provider app and deploy aligned config together.

Do not "fix" callbacks by switching to an internal URL just to make an error disappear. The Identity Provider must redirect to a reachable public endpoint.

### 15.2. Origin not allowed

`NotAllowedError` typically occurs when `app.baseUrl` does not match the origin at which the user opened the portal.

For instance, the browser opens `https://portal.example.com` while config sets `app.baseUrl` to `https://backstage.example.com`. Pick one canonical domain and align DNS/ingress/redirects to that domain.

### 15.3. User not found

The OAuth callback may succeed while the resolver fails to find a `User` entity. Check:

- Has the `User` entity been ingested into the Catalog?
- Are the annotation name and value exact?
- Was a GitHub username mistakenly used instead of the GitHub user ID?
- Was the email verified by the provider and synced accurately?
- Does the active resolver match the provider?

If the organization's directory lacks Users/Groups yet, set up proper ingestion or entity providers before opening sign-in organization-wide.

### 15.4. Session lost on reload

Inspect the `/refresh` request in browser Network:

- Does the request go to the right `backend.baseUrl`?
- Is the cookie sent?
- Is there a CORS credentials mismatch?
- Are the cookie domain or secure flags wrong?
- Does the reverse proxy strip `Set-Cookie` or `Cookie` headers?
- Do all backend replicas share the same auth config/secrets?

If running multiple backend replicas, confirm configuration and secrets are identical across replicas so refresh does not fail intermittently.

## 16. Changing domains after going to production

Changing domains is not just updating DNS. The OAuth application, Backstage config, and ingress must change in lockstep.

Example migration from `backstage.old.example.com` to `backstage.example.com`:

1. Create DNS records and TLS certificates for the new domain.
2. Configure ingress routes for frontend and backend.
3. Update `app.baseUrl`.
4. Update `backend.baseUrl`.
5. Update `backend.cors.origin` if frontend/backend use different origins.
6. Update Homepage URL on the OAuth application.
7. Update callback URL to the new domain.
8. Update sign-out redirect URI if required by the provider.
9. Configure canonical host redirects to avoid running two origins simultaneously by accident.
10. Deploy configuration and test the OAuth flow.
11. Monitor logs, session refresh, and sign-in errors.
12. Remove the old domain callback after the transition window expires.

If the Identity Provider permits multiple redirect URIs, you can temporarily retain the old URI during a controlled migration. Remove the old URI once traffic ceases and the new domain is verified stable.

Never leave both old and new domains issuing conflicting identities or running with out-of-sync secrets for an extended period.

## 17. Production auth security

### 17.1. Credentials and secrets

- Client secrets exist only in the backend runtime.
- Use a secret manager or Kubernetes Secrets.
- Never commit secrets to Git.
- Never place secrets in frontend config or static bundles.
- Never log authorization codes, access tokens, refresh tokens, or client secrets.
- Rotate secrets when personnel, app permissions, or risk posture change.
- Use dedicated OAuth applications per environment.

### 17.2. Redirect URIs and origins

- Register only specific callback URIs.
- Do not use wildcard domains unless explicitly required by the provider.
- Use HTTPS in production.
- Use a canonical frontend domain.
- Never point callbacks to internal hostnames.
- Permit only required frontend origins in CORS.
- Never widen allowed origins with wildcards to work around temporary errors.

### 17.3. Identity mapping

- Prefer immutable provider IDs when supported by the provider.
- With email resolvers, require verified or authoritative emails.
- Configure only necessary resolvers.
- Sync Users/Groups from an authoritative source.
- Never enable guest sign-in in production.
- Never enable `dangerouslyAllowSignInWithoutUserInCatalog` without a security review.
- Audit ownership references to prevent unintended group privilege grants.

### 17.4. Auth backend and plugins

The Backstage Auth backend is a sensitive component. Therefore:

- Install only needed provider modules.
- Keep packages updated and audit dependencies.
- Do not leave the backend behind uncontrolled public routes if deployment requires a protected environment.
- Never enable `backend.auth.dangerouslyDisableDefaultAuthPolicy` in production.
- Use the permission framework for sensitive actions.
- Monitor login failures, callback errors, and token refresh failures.
- Restrict administrative access to the OAuth application.

### 17.5. Separation of responsibilities

| Role | Responsibility |
| --- | --- |
| Identity administrator | Creates OAuth/OIDC apps, manages client IDs/secrets and redirect URIs |
| Platform engineer | Configures Backstage, ingress, provider modules, and `SignInPage` |
| Catalog owner | Syncs Users/Groups and identity annotations |
| Security team | Reviews resolvers, scopes, origins, sessions, and policies |
| Service owner | Verifies access permissions and plugin behavior post-sign-in |

## 18. Hands-on exercise for DEVOPS_BACKSTAGE

The Platform team is preparing to deploy Backstage at `https://backstage.example.com`. The organization uses GitHub Enterprise to manage developer accounts.

Deploy in staging:

1. Create a dedicated GitHub OAuth App for staging.
2. Set Homepage URL to the staging frontend domain.
3. Set callback URL to the public staging Auth backend domain plus `/api/auth/github/handler/frame`.
4. Generate client ID and client secret.
5. Install `@backstage/plugin-auth-backend-module-github-provider`.
6. Register the auth backend and GitHub provider module in the backend.
7. Set `auth.environment` to `staging`.
8. Inject client ID/secret via runtime secrets.
9. Add `githubAuthApiRef` to `SignInPage`.
10. Choose the `userIdMatchingUserEntityAnnotation` resolver.
11. Sync `User` entities carrying the `github.com/user-id` annotation.
12. Set `app.baseUrl` and `backend.baseUrl` to the public domain.
13. Configure ingress to route `/api/*` to the backend.
14. Verify TLS and callback URLs.
15. Sign in with an authorized staging account.
16. Verify `User` identity and ownership references.
17. Reload the portal and inspect `/refresh`.
18. Test a wrong-domain callback to observe `redirect_uri_mismatch`.
19. Test the resolver with a non-existent `User` entity and observe the error.
20. Remove the Guest provider from production `SignInPage`.
21. Write runbooks for client secret rotation and domain changes.
22. Document the exact callback URL in TechDocs operations documentation.

**Verification hints:**

- Homepage URL is the frontend; OAuth callback is the Auth backend.
- `app.baseUrl` must match the browser origin.
- `backend.baseUrl` must be the backend URL reachable by browsers.
- `backend.listen` is the internal bind address.
- Default GitHub callback path is `/api/auth/github/handler/frame`.
- Provider must be installed in the backend and added to frontend `SignInPage`.
- Sign-in resolver must map external identity to a `User` entity in the Catalog.
- Immutable GitHub user ID is safer than username.
- Never use Guest or resolvers bypassing Catalog User in production.
- Reverse proxy must route callbacks to the Auth backend.
- CORS should permit only necessary frontend origins.
- When changing domains, update the OAuth app, Backstage config, and ingress together.

## 19. Production checklist

### Identity Provider

- [ ] Dedicated OAuth/OIDC application created for production.
- [ ] Homepage URL or JavaScript origin points to public frontend.
- [ ] Callback URL points to public Auth backend.
- [ ] Callback scheme, hostname, port, and path match exactly.
- [ ] Sign-out URI configured if required by provider.
- [ ] Client ID and client secret stored in a secret manager.
- [ ] Scopes/permissions kept at minimum.
- [ ] No localhost or internal hostname callbacks used.

### Backstage configuration

- [ ] `app.baseUrl` matches canonical browser origin.
- [ ] `backend.baseUrl` is the public backend URL.
- [ ] `backend.listen` specifies internal bind host/port.
- [ ] `auth.environment` matches the provider config environment.
- [ ] Provider module is installed and registered.
- [ ] `SignInPage` includes the right provider API reference.
- [ ] Sign-in resolver is explicitly configured.
- [ ] Guest provider is not enabled in production.
- [ ] `dangerouslyDisableDefaultAuthPolicy` is not enabled.
- [ ] Configuration validated via `config:check`.

### Network and reverse proxy

- [ ] DNS and TLS certificates are valid.
- [ ] Frontend and backend routes are correct.
- [ ] `/api/auth/*` forwards to the Auth backend.
- [ ] Callback query strings and paths are preserved.
- [ ] No redirects to internal hostnames.
- [ ] CORS origin is exact when frontend/backend are separated.
- [ ] Credentials/cookies are handled properly.
- [ ] Browsers can reach the public backend URL.

### Identity and operations

- [ ] `User` entities are synced from an authoritative source.
- [ ] Resolver uses immutable ID or authoritative email.
- [ ] Ownership references reflect accurate memberships.
- [ ] Unauthorized users are denied sign-in.
- [ ] Refresh/session persists across reloads.
- [ ] Runbooks exist for secret rotation and domain changes.
- [ ] Monitoring covers callback, sign-in, and refresh failures.
- [ ] Audit trail exists for OAuth application changes.
- [ ] Staging tests precede every domain or provider change.

## 20. Key takeaways

- Auth providers can serve sign-in or access delegation; these two purposes require separate configuration.
- Sign-in requires configuring both the Auth backend and frontend `SignInPage`.
- `app.baseUrl` is the frontend origin users see.
- `backend.baseUrl` is the public URL used by the frontend to call the backend.
- `backend.listen` is the backend process's internal bind address.
- OAuth callbacks always point to the Auth backend, never to frontend pages.
- The default GitHub callback takes the form `/api/auth/github/handler/frame`.
- An OAuth App's Homepage URL points to the frontend.
- The Identity Provider must register the exact callback matching the public domain.
- Sign-in resolvers map external identities to `User` entities in the Catalog.
- For GitHub, prefer `userIdMatchingUserEntityAnnotation` using the immutable GitHub user ID.
- The Guest provider is unsuitable for production.
- Reverse proxies must forward callbacks to the Auth backend and preserve paths.
- When frontend/backend have different origins, CORS must allow the exact frontend origin.
- Never use wildcard origins or wildcard callbacks to mask errors.
- When changing domains, update app config, ingress, and the OAuth application in sync.
- Secrets are supplied only to the backend runtime and must have a rotation process.

## References

1. [Backstage — Authentication](https://backstage.io/docs/auth/) — auth providers, backend configuration, and frontend `SignInPage`.
2. [Backstage — GitHub Authentication Provider](https://backstage.io/docs/auth/github/provider/) — creating GitHub OAuth Apps, callback URLs, provider config, and installing backend modules.
3. [Backstage — Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/) — mapping external identities, resolvers, Catalog Users, and ownership references.
4. [Backstage — Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/) — origin mismatches, provider misconfiguration, User not found, and refresh troubleshooting.
5. [Backstage — Writing Configuration Files](https://backstage.io/docs/conf/writing/) — `app.baseUrl`, `backend.baseUrl`, and environment config.
6. [Backstage — OAuth and OpenID Connect](https://backstage.io/docs/auth/oauth/) — OAuth popup flow, callback handler, token exchange, nonce, and CSRF checks.
7. [Backstage — Google Authentication Provider](https://backstage.io/docs/auth/google/provider/) — Google OAuth clients, JavaScript origins, and redirect URIs.
8. [Backstage — Okta Authentication Provider](https://backstage.io/docs/auth/okta/provider/) — Okta OIDC, sign-in redirect URIs, and sign-out URIs.
9. [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/) — operator responsibilities, authentication, and protecting Backstage deployments.
10. [Backstage — Getting Started Authentication](https://backstage.io/docs/getting-started/config/authentication/) — installing providers, configuring resolvers, and verifying user identities.

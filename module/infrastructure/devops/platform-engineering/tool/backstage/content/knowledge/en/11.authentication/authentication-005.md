# Managing Login Sessions, Tokens, and User Information

## 1. The Authentication Picture in Backstage

In the **DEVOPS_BACKSTAGE** module, Backstage serves as a developer portal connecting the Software Catalog, Software Templates, TechDocs, and DevOps tools. Users need to sign in to obtain a unified identity in the portal; plugins need to know who is calling APIs; and some features need to access GitHub, GitLab, or external services on behalf of users.

Backstage authentication addresses two related yet distinct needs:

1. **Sign-in and user identification:** authenticating with an Identity Provider (IdP), then mapping the external identity to a Backstage User identity.
2. **Delegated access:** granting permission for plugins to access external system resources under the user's identity or consent.

After sign-in, Backstage creates an internal identity that frontend/backend plugins can use. Tokens and login sessions maintain that identity across requests. However, each token type has a different purpose, principal, and lifecycle; you should not reuse one token across every flow.

In this lesson, we will clarify:

- OAuth/OIDC sign-in and how Backstage maps user identities.
- Backstage identity, ownership references, and the User Info API.
- Sessions, cookies, refresh, and logout.
- Token types: user tokens, provider access tokens, refresh tokens, service tokens, and limited-access cookies.
- Frontend Identity API and backend Auth/HttpAuth/User Info services.
- Session revocation, lifetime management, and token security.

## 2. Layers of Identity and User Information

A user passes through multiple layers of identity information:

| Layer | Component | Example |
| --- | --- | --- |
| External identity | Identity Provider | GitHub account, Microsoft Entra ID, Google Workspace, Okta |
| Backstage user identity | Entity reference | `user:default/jane-doe` |
| Ownership references | Entities the user represents or owns | `group:default/team-platform`, `group:default/security-reviewers` |
| User profile | Display information | Name, email, avatar |
| Session | Persisted login state | OAuth provider session, refresh token session |
| Credentials | Authentication proof for a request | Backstage user token or service token |

A Backstage identity typically consists of two main components:

- **User entity reference:** identifies the user in Backstage, e.g., `user:default/jane-doe`.
- **Ownership references:** list of EntityRefs representing the groups or entities the user represents, such as the User themselves and direct Group memberships.

Example where Jane belongs to Platform Engineering:

~~~text
User identity:
  userEntityRef: user:default/jane-doe

Ownership references:
  - user:default/jane-doe
  - group:default/team-platform
  - group:default/security-reviewers
~~~

Ownership references can be used in permission policies and plugins to determine which assets fall within a user's scope. They do not automatically grant permissions on GitHub, Kubernetes, or cloud platforms; each target system maintains its own authorization mechanism.

### 2.1. User Identity Need Not Match the IdP Account Name

An IdP may identify users by an immutable subject or object ID. Backstage uses its own EntityRef. The sign-in resolver is responsible for mapping external identity to Backstage identity.

Use a stable identifier such as an immutable subject/object ID or an organization-managed annotation. Emails and display names can change or be reassigned, so avoid using them as the sole key unless the source guarantees authenticity and stability.

Having a User entity in the Software Catalog is recommended to store profiles, memberships, and ownership. However, Backstage still permits a custom resolver to create an identity without querying the Catalog; in that case, the organization must enforce allowed users and compute ownership references itself.

## 3. OAuth/OIDC Sign-In and Session Creation Flow

Backstage supports many authentication providers such as GitHub, GitLab, Google, Microsoft/Azure, Okta, Auth0, and community providers. Typically, an organization chooses one provider as the primary sign-in method; other providers can be used solely to delegate access to external resources.

A sign-in provider must be configured on both the frontend and the auth backend:

- Frontend displays the Sign-In Page or invokes the configured provider.
- Auth backend handles the OAuth/OIDC flow, callback, authorization code exchange, and Backstage identity creation.
- Sign-in resolver maps the IdP result into a User EntityRef and ownership references.

### 3.1. OAuth Authorization Code Flow

The popup flow typically runs as follows:

~~~mermaid
sequenceDiagram
    participant U as User / Browser
    participant F as Backstage Frontend
    participant A as Auth Backend
    participant I as Identity Provider
    participant C as Software Catalog
    U->>F: Select Sign in
    F->>A: /api/auth/{provider}/start
    A->>I: Redirect to authorization endpoint
    I-->>U: Sign-in and consent
    I->>A: Redirect callback /handler/frame
    A->>I: Exchange authorization code for tokens
    A->>C: Resolver looks up User and memberships (if configured)
    C-->>A: User EntityRef and ownership
    A-->>F: Send result via postMessage
    F->>A: Refresh/session when needed
    A-->>F: Backstage identity/token
~~~

Auth backend endpoints typically follow this pattern:

| Endpoint | Role |
| --- | --- |
| `/api/auth/{provider}/start` | Starts sign-in or delegated authorization |
| `/api/auth/{provider}/handler/frame` | Receives callback and returns result to frontend window |
| `/api/auth/{provider}/refresh` | Checks/restores session and refreshes credentials when supported by provider |
| `/api/auth/{provider}/logout` | Ends provider session per integration capability |

In the OAuth flow, the auth backend generates a nonce and validates state/cookies to mitigate login CSRF or attacker-chosen account logins. Callbacks are posted back to the configured frontend origin; therefore, `app.baseUrl` must match the origin accessed by users.

### 3.2. Configuring a Sign-In Provider

GitHub configuration example:

~~~yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        sessionDuration: { hours: 24 }
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

This is a structural example. `sessionDuration` sets the GitHub provider session lifetime using duration syntax supported by the provider. The `userIdMatchingUserEntityAnnotation` resolver belongs to the GitHub provider and requires the `github.com/user-id` annotation on the User entity containing the immutable GitHub numeric user ID. Available resolvers vary by auth provider; choose a resolver matching the returned data and your organization's identity policy.

Corresponding User entity example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jane-doe
  namespace: default
  annotations:
    github.com/user-id: '12345678'
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@acme.example
~~~

Key principles:

- Configure only one sign-in resolver per provider unless the organization intentionally supports multiple login matching strategies.
- If multiple providers allow the same person to sign in, they must map to the same Backstage identity.
- Email resolvers are safe only when the provider supplies verified or immutable emails from a trusted source.
- For resolvers using the email local-part as the User name, restrict `allowedDomains`.
- Never use the Guest provider in production; Guest causes multiple users to share one identity.

## 4. Backstage User Tokens and Ownership Claims

After sign-in succeeds, Backstage issues a user token to identify the user in internal requests. This token is a JWT signed by Backstage and verified by the backend.

In the traditional identity model:

| Claim | Meaning |
| --- | --- |
| `sub` | User EntityRef, e.g., `user:default/jane-doe` |
| `ent` | Ownership EntityRefs; typically contains User and Group memberships |

Illustrative payload example:

~~~json
{
  "sub": "user:default/jane-doe",
  "ent": [
    "user:default/jane-doe",
    "group:default/team-platform"
  ]
}
~~~

However, in the new backend system, ownership references are fetched via the auth backend's User Info API rather than relying on the `ent` claim inside the JWT. Starting with Backstage 1.50, `auth.omitIdentityTokenOwnershipClaim` defaults to `true`; therefore, new plugins should not decode JWTs manually to read `ent`.

Use the frontend Identity API or the backend User Info Service to obtain identity and ownership. The JWT is a credential for authenticating requests; do not treat manual token payload parsing as a stable API.

### 4.1. EntityRefs Must Be Fully Qualified

User identity and ownership references should use full EntityRefs:

~~~text
user:default/jane-doe
group:default/team-platform
~~~

Avoid storing shorthand forms like `jane-doe` or `group:team-platform` at system boundaries, because default namespaces can differ by context.

### 4.2. Ownership Is Not All Ancestor Groups

Default resolvers may compute ownership from the User and Groups with direct `MEMBER_OF` relations. Do not assume all ancestor Groups in the org hierarchy automatically appear in ownership references. If permission policies require transitive membership, design and test those rules explicitly.

## 5. Token Types in Backstage

Not every token serves the same purpose:

| Type | Issued By | Purpose |
| --- | --- | --- |
| Backstage user token | Auth backend | Identifies the user when calling Backstage backend plugins |
| Provider OAuth access token | GitHub, Google, GitLab, or IdP/resource provider | Accesses external APIs/resources with granted permissions |
| Refresh token | OAuth provider or Auth backend in offline access flows | Requests new access tokens without requiring re-login |
| Plugin-to-plugin token | Backstage Auth Service | Backend plugin calling another backend plugin with service/user principal |
| Limited-access cookie token | Backstage backend framework | Special routes needing scoped access, e.g., static resources |

### 5.1. Backstage User Token

This token proves user identity within Backstage. The frontend sends this token when calling backend plugins; the backend verifies the token and constructs the corresponding credentials object.

A Backstage user token is not a GitHub token, Kubernetes bearer token, or cloud access key. Do not send it to external APIs unless the target system is explicitly designed to trust Backstage tokens.

### 5.2. OAuth Access Token for External Services

When a plugin needs to call the GitHub API on behalf of the user, the frontend can request a short-lived token from the GitHub auth API. APIs such as `githubAuthApiRef`, `gitlabAuthApiRef`, or SCM auth utilities provide suitable abstractions.

Conceptual example:

~~~ts
const token = await githubAuthApi.getAccessToken([
  'read:user',
]);

// Use the token for a GitHub API call reading the user's profile.
~~~

Illustrative snippet; exact scopes and methods depend on the provider/API. For repository, workflow, or organization operations, select scopes/permissions matching GitHub documentation and the active plugin; never request broader scopes than required. For operations needing privileged secrets or system permissions, route requests through a backend plugin to keep credentials server-side.

### 5.3. Refresh Token

Refresh tokens obtain new access tokens without forcing users to sign in again. Because they live longer than access tokens, they must be tightly protected.

In Backstage's OAuth provider flow, if the upstream provider supports offline refresh, the refresh token can be kept in an HTTP-only cookie bound to the provider in the auth backend. The frontend calls the refresh endpoint to restore sessions; never read cookies manually or copy refresh tokens into JavaScript storage.

### 5.4. Plugin-to-Plugin Service Token

Backend plugins call other backend plugins using the Auth Service. Tokens are scoped to the target plugin and can represent either the service itself or the originating user.

Example:

~~~ts
const credentials = await httpAuth.credentials(req);

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: credentials,
  targetPluginId: 'catalog',
});

// Send the token immediately in the request to the Catalog backend.
~~~

If the request is initiated by the plugin itself (with no user on an incoming request), use `auth.getOwnServiceCredentials()` as `onBehalfOf`. Never store and reuse plugin-to-plugin tokens; generate a fresh token right before each request to avoid expired tokens or wrong principals.

### 5.5. Limited-Access Cookie

Some routes must allow browsers to fetch static resources using a scoped credential. This is a special case, such as certain TechDocs serving flows. Ordinary plugins should not mint or handle such cookies themselves; use standard HTTP Auth and backend framework route policies.

## 6. Session Management and Refresh

A session maintains state so users can continue working without repeating the full OAuth flow for every request. In Backstage, sessions can be maintained through provider cookies/refresh mechanisms; access tokens are reissued as needed.

### 6.1. Browser Session Persistence

After sign-in, the frontend can call:

~~~http
GET /api/auth/github/refresh
~~~

The auth backend checks the provider's cookie/session and returns credentials if the session remains valid. If reloading the page signs the user out, inspect the `/refresh` request in the Network panel:

- Is the cookie sent to the backend?
- Are Domain, Path, Secure, and SameSite configured appropriately?
- Do frontend and backend share the expected origin/CORS configuration?
- Does the provider hold a refresh token and valid refresh permissions?
- Does the auth backend log errors when verifying the session or exchanging tokens?

Not all providers support refresh identically. Some maintain sessions via cookies, while others require users to re-authenticate when access tokens expire or consent is revoked.

### 6.2. Frontend Session API

For auth providers with persistent sessions, `SessionApi` exposes:

| Method | Role |
| --- | --- |
| `sessionState$()` | Observe session state via an Observable |
| `signIn()` | Start sign-in |
| `signOut()` | End provider session; may reload the page |

Not every provider implements a persistent session API. Plugins should use the provider-supported API abstractions rather than calling internal auth endpoints directly.

### 6.3. Offline Access for CLI and MCP Clients

Backstage has a dedicated refresh token mechanism for clients signing in via the auth backend's OAuth flow, such as the Backstage CLI or MCP clients. Clients can request the `offline_access` scope; refresh tokens are stored in the auth backend database and tied to an offline session.

This feature is currently documented under experimental configuration and disabled by default:

~~~yaml
auth:
  experimentalRefreshToken:
    enabled: true
~~~

Defaults in current documentation:

| Setting | Default | Meaning |
| --- | --- | --- |
| `tokenLifetime` | 30 days | How long a refresh token stays valid if unused; each use rotates the token |
| `maxRotationLifetime` | 1 year | Maximum lifetime of a session even with continuous refreshes |
| `maxTokensPerUser` | 20 | Maximum sessions per user; oldest least-recently-used session is evicted when exceeded |
| `dangerouslyDisableCatalogPresenceCheck` | `false` | Whether to verify the User still exists in the Catalog during refresh |

Because this setting is experimental, verify documentation for your actual Backstage version before enabling it in production. Do not enable offline access simply to extend browser sessions; these two session mechanisms serve different clients/flows.

### 6.4. Session Revocation

A client can revoke its own refresh token via:

~~~http
POST /api/auth/v1/revoke
~~~

The endpoint requires identifying the client via `client_id`. Dynamically registered clients may also require authentication with a client secret.

An authorized backend service can revoke all offline sessions for a User:

~~~http
POST /api/auth/v1/offline-sessions/revoke
Content-Type: application/json

{
  "userEntityRef": "user:default/jane-doe"
}
~~~

This endpoint accepts service credentials only; do not allow users to invoke it directly. Any service calling it must verify the requester's permissions—for example, restricting it to admins.

Revoking a session prevents clients from obtaining new tokens. Previously issued access tokens remain valid until they expire; you can shorten their lifetime using `auth.backstageTokenExpiration`.

## 7. Logout and Automatic Session Termination

Logout in Backstage typically involves:

1. Frontend calls `IdentityApi.signOut()` or `SessionApi.signOut()`.
2. The auth provider handles the logout endpoint and clears provider sessions/cookies if supported.
3. Frontend clears the current identity and returns to the Sign-In Page.
4. If the IdP retains its own active session, subsequent sign-ins may re-authenticate automatically without prompting for a password.

Therefore, **Backstage logout is not necessarily IdP global logout**. If your organization requires single logout across multiple applications, configure the corresponding logout mechanism at the IdP/OIDC/SAML layer and test end-to-end.

### 7.1. Auto Logout on Inactivity

Backstage provides an `AutoLogout` component to terminate sessions after a period of user inactivity. Example:

~~~tsx
import { AutoLogout } from '@backstage/core-components';

export default app.createRoot(
  <>
    <AutoLogout
      idleTimeoutMinutes={30}
      promptBeforeIdleSeconds={60}
    />
    <AppRouter>
      <Root>{routes}</Root>
    </AppRouter>
  </>,
);
~~~

It can also be configured via app-config:

~~~yaml
auth:
  autologout:
    enabled: true
    idleTimeoutMinutes: 30
    promptBeforeIdleSeconds: 60
    logoutIfDisconnected: true
~~~

Auto Logout monitors activity such as mouse movement, clicks, key presses, and touch events. When the idle timeout expires, it terminates the session and redirects the user to the sign-in page. Configuration in app-config takes precedence over component props. Pick timeouts suited to organizational policy and user experience, especially on shared workstations.

## 8. Frontend: Reading Identity and Calling the Backend Safely

Frontend plugins can use `IdentityApi` via `identityApiRef` to retrieve user details:

~~~tsx
import {
  identityApiRef,
  useApi,
} from '@backstage/core-plugin-api';

function CurrentUserPanel() {
  const identityApi = useApi(identityApiRef);

  const loadIdentity = async () => {
    const identity = await identityApi.getBackstageIdentity();
    const profile = await identityApi.getProfileInfo();

    return {
      userEntityRef: identity.userEntityRef,
      ownershipEntityRefs: identity.ownershipEntityRefs,
      displayName: profile.displayName,
      email: profile.email,
    };
  };

  return null;
}
~~~

Key methods:

| Method | Result |
| --- | --- |
| `getBackstageIdentity()` | User EntityRef and ownership references in Backstage |
| `getProfileInfo()` | Lightweight user profile |
| `getCredentials()` | Token proving user identity; may be `undefined` for demo/mock identities |
| `signOut()` | Signs out the current user |

The example illustrates calling the API inside a plugin; in real UIs, manage loading/error states and avoid re-invoking on every render.

### 8.1. Prefer `FetchApi` When Calling Backend Plugins

When the frontend calls the Catalog or Backstage backend plugins, use `fetchApiRef`. `FetchApi` automatically attaches the appropriate Backstage token to requests:

~~~tsx
import {
  fetchApiRef,
  useApi,
} from '@backstage/core-plugin-api';

function useCatalogRequest() {
  const fetchApi = useApi(fetchApiRef);

  const loadEntities = async (backendBaseUrl: string) => {
    const response = await fetchApi.fetch(
      `${backendBaseUrl}/api/catalog/entities`,
    );

    if (!response.ok) {
      throw new Error(`Catalog request failed: ${response.status}`);
    }

    return response.json();
  };

  return { loadEntities };
}
~~~

This avoids plugins manually fetching tokens, attaching Authorization headers, and handling auth details. Use `getCredentials()` only when you genuinely need to pass a token to an API or library that does not integrate with `FetchApi`.

### 8.2. Accessing Third-Party Resources

If a plugin needs to access the GitHub API, use the GitHub auth API to obtain an OAuth access token with minimal scopes. If an operation requires privileged secrets or server-side execution, route the request through a backend plugin and store credentials in a secret manager/backend config.

Never send a Backstage identity token to GitHub, GitLab, or Kubernetes as though it were an access token for those systems. Likewise, never store tokens arbitrarily in `localStorage`, URL query strings, logs, or analytics events.

## 9. Backend: Auth, HttpAuth, and User Info Services

In the new backend system, core services handle credentials and identity:

| Service | Responsibility |
| --- | --- |
| `coreServices.auth` | Verify tokens, create credentials objects, issue tokens for other plugins/services |
| `coreServices.httpAuth` | Extract and validate credentials from HTTP requests/responses |
| `coreServices.userInfo` | Retrieve User EntityRef and ownership references from user credentials |

`coreServices.identity` and `coreServices.tokenManager` are legacy/deprecated services in the new backend system; new plugins should use Auth, HttpAuth, and User Info services.

### 9.1. Getting User Identity in a Backend Plugin

Example backend plugin allowing only user principals to call `/me`:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { Router } from 'express';

export default createBackendPlugin({
  pluginId: 'account-info',
  register(env) {
    env.registerInit({
      deps: {
        auth: coreServices.auth,
        httpAuth: coreServices.httpAuth,
        userInfo: coreServices.userInfo,
        httpRouter: coreServices.httpRouter,
      },
      async init({ auth, httpAuth, userInfo, httpRouter }) {
        const router = Router();

        router.get('/me', async (req, res) => {
          const credentials = await httpAuth.credentials(req, {
            allow: ['user'],
          });

          const user = await userInfo.getUserInfo(credentials);

          res.json({
            userEntityRef: user.userEntityRef,
            ownershipEntityRefs: user.ownershipEntityRefs,
          });
        });

        httpRouter.use(router);
      },
    });
  },
});
~~~

In this example:

1. `httpAuth.credentials(req, { allow: ['user'] })` accepts only requests with a user principal.
2. `userInfo.getUserInfo(credentials)` returns `userEntityRef` and `ownershipEntityRefs`.
3. The plugin returns the needed info to the client without decoding JWTs manually.

If an endpoint accepts both user and service principals, extract credentials per the appropriate policy and check `auth.isPrincipal(credentials, 'user')` before calling the User Info Service. The User Info Service does not accept service principals.

### 9.2. Verifying Request Credentials

Most plugins do not need to touch raw tokens directly. The backend framework enforces the route's auth policy before the handler runs; when the handler needs to know who the principal is, call `httpAuth.credentials(req)`.

User-only example:

~~~ts
const credentials = await httpAuth.credentials(req, {
  allow: ['user'],
});
~~~

By default, HttpAuth accepts user and service credentials, excluding limited-access credentials. Enable `allowLimitedAccess: true` only when a route is explicitly designed to accept limited-access cookies.

### 9.3. Minting Tokens to Call Other Plugins

When a backend plugin calls the Catalog on behalf of the originating user:

~~~ts
const credentials = await httpAuth.credentials(req);

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: credentials,
  targetPluginId: 'catalog',
});

const response = await fetch(
  `${catalogBaseUrl}/entities`,
  {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  },
);
~~~

If the task is initiated by the plugin itself with no incoming user request:

~~~ts
const { token } = await auth.getPluginRequestToken({
  onBehalfOf: await auth.getOwnServiceCredentials(),
  targetPluginId: 'catalog',
});
~~~

Tokens are issued per target plugin and principal. Never cache tokens for long-term reuse; generate them right before calling. For on-behalf-of flows, preserve the original credentials so permissions and identity propagate accurately down the call chain.

## 10. Sessions, Tokens, and User Data in DEVOPS_BACKSTAGE Workflows

A practical example:

1. Jane opens Backstage and signs in using GitHub Enterprise or the company's OIDC provider.
2. The auth backend authenticates with the IdP, and the resolver maps the account to `user:default/jane-doe`.
3. The resolver computes ownership references from the User and Catalog memberships.
4. Backstage issues a user token so the frontend can call Catalog, Scaffolder, and internal plugins.
5. When the frontend calls the GitHub API, the GitHub auth API supplies an OAuth access token with appropriate scopes.
6. When a backend plugin calls Catalog, the Auth Service creates a service/plugin token scoped to the target.
7. When Jane logs out, the frontend calls `signOut` and the auth provider closes the session as supported.
8. If Jane leaves the organization, the IdP locks the account; sessions must be revoked, external credentials revoked, and Catalog Users/Groups updated.

~~~mermaid
flowchart TD
    USER["Jane / Browser"]
    IDP["GitHub Enterprise / OIDC"]
    AUTH["Backstage Auth Backend"]
    RES["Sign-in resolver"]
    CAT["Software Catalog<br/>User + Group"]
    FRONT["Frontend IdentityApi<br/>FetchApi"]
    PLUGIN["Backend plugin"]
    SVC["Auth / HttpAuth / UserInfo"]
    EXT["GitHub API / CI / Kubernetes"]
    USER --> IDP --> AUTH --> RES
    RES <--> CAT
    AUTH --> FRONT
    FRONT --> PLUGIN
    PLUGIN --> SVC
    FRONT --> EXT
    SVC --> CAT
~~~

The diagram shows that different tokens are used across different boundaries. For instance, the Backstage user token serves internal requests; the GitHub OAuth token serves the GitHub API; service tokens serve plugin-to-plugin communication.

## 11. Session and Token Security

### 11.1. Protecting Secrets and Tokens

- Store OAuth client secrets, private keys, and provider credentials in a secret manager or managed environment variables.
- Never commit tokens into `app-config.yaml`, repositories, or Software Templates.
- Never log Authorization headers, cookies, refresh tokens, raw auth responses, or full JWTs.
- Never pass tokens via URL query strings; URLs appear in browser history, proxy logs, and analytics.
- Use HTTPS for frontend/backend and IdP endpoints.
- Restrict OAuth scopes following the principle of least privilege.
- Do not store tokens manually in `localStorage` or `IndexedDB` when Backstage already provides credential management APIs.
- For cookies, keep `Domain`/`Path`/`Secure`/`HttpOnly`/`SameSite` attributes aligned with your origins and reverse proxy architecture.

### 11.2. Protecting Resolvers and Identity Mapping

The sign-in resolver is part of the security boundary. A weak resolver can map an external account to an internal User or allow outsiders into the portal.

- Permit only one trusted resolver per provider unless there is an explicit need.
- Use immutable IDs or controlled annotations.
- If using email, ensure it is authoritative and belongs to allowed domains.
- Never enable sign-in without a Catalog User unless alternative allow-lists or membership checks exist.
- If multiple providers support login, ensure the same individual always receives the same Backstage identity.

### 11.3. Preserve the Backend's Default Auth Policy

The new backend system enforces a default auth policy verifying requests between plugins. Do not enable:

~~~yaml
backend:
  auth:
    dangerouslyDisableDefaultAuthPolicy: true
~~~

except in extraordinary cases with an explicit risk assessment and compensating ingress protection. This setting weakens or disables token issuance/verification across backend plugins, leaving endpoints exposed without required authentication.

### 11.4. Session Expiration and Revocation

When a user leaves or a credential is exposed:

1. Disable the account in the IdP.
2. Revoke provider refresh tokens/sessions.
3. Revoke Backstage offline sessions if enabled.
4. Revoke access and credentials in Git, CI/CD, cloud, Kubernetes, and secret managers.
5. Shorten the Backstage token lifetime if necessary to limit the window in which issued tokens stay valid.
6. Inspect active sessions and audit events after revocation.

Revoking a refresh session does not immediately invalidate all previously issued access tokens; existing tokens may stay valid until expiry. Therefore, token lifetimes and incident response procedures must be designed together.

## 12. Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Sign-in says provider does not support sign-in | Provider configured only for delegated access | Check `signIn.resolvers` and frontend `SignInPage` |
| Provider misconfigured | Missing client ID/secret, wrong environment, or wrong URL | Check config, environment variables, and backend logs |
| Origin not allowed | `app.baseUrl` does not match browser origin | Check browser address and auth configuration |
| User not found error | Resolver requires User entity missing from Catalog | Check EntityRef, annotations, and Catalog ingestion |
| Page reload signs user out | Refresh endpoint fails or cookie not sent | Network panel, filter `/api/auth/{provider}/refresh` |
| Expired token calling backend | Client using stale token or bypassing `FetchApi` | Use `FetchApi` or obtain fresh credentials |
| Backend plugin rejects service token | Wrong target plugin ID, principal, or expired token | Check `getPluginRequestToken` and target plugin |
| User Info fails | Credentials are a service principal, not a user principal | Check `httpAuth.credentials` and `auth.isPrincipal` |
| User still has old ownership | Catalog membership not updated or identity not refreshed | Check User/Group relations and session refresh |
| Logging out signs right back in | IdP still holds an active SSO session | Check IdP and Backstage provider logout flows |
| Session revoked but requests still succeed | Issued access token has not expired yet | Check token expiration and backend policy |

### 12.1. Checking Refresh

If reloading the page logs the user out:

1. Open Developer Tools → Network.
2. Filter requests containing `/refresh`.
3. Locate requests to `{backend.baseUrl}/api/auth/{provider}/refresh`.
4. Inspect status code, response body, and request/response cookies.
5. Check backend logs to pinpoint provider, refresh token, or origin errors.

Multiple refresh requests may appear as the frontend checks various providers. Focus on the primary sign-in provider.

### 12.2. Checking Identity and Tokens

If sign-in succeeds yet a plugin receives the wrong user:

- Check the active resolver and resulting User EntityRef.
- Check ownership references returned by the User Info API.
- Confirm User/Group entities and membership relations were processed by the Catalog.
- Verify the plugin uses Auth/HttpAuth/UserInfo services rather than legacy services.
- Never debug by logging raw tokens or cookies; log only authenticated principal details as needed.

## 13. Authentication Implementation Checklist for DEVOPS_BACKSTAGE

### Pre-Production

- [ ] Select IdP/provider aligned with organizational policy.
- [ ] Configure auth backend and frontend Sign-In Page.
- [ ] Choose a stable sign-in resolver mapping accurately to User EntityRefs.
- [ ] Sync Users/Groups into the Catalog if resolvers and ownership rely on this data.
- [ ] Verify profile emails/subjects and identity annotations.
- [ ] Supply secrets via secret manager/environment variables.
- [ ] Ensure `app.baseUrl`, `backend.baseUrl`, CORS, and origins align.
- [ ] Use `FetchApi` for frontend calls to the backend.
- [ ] Use Auth/HttpAuth/UserInfo services in backend plugins.
- [ ] Keep the default backend auth policy enabled.
- [ ] Configure session lifetimes, logout, and auto logout per security requirements.
- [ ] Define how sessions are revoked on offboarding or credential compromise.
- [ ] Verify logs/audits contain no tokens or secrets.

### Operational Testing

- Sign in with a valid account.
- Reject accounts outside the organization or lacking valid User mapping.
- Reload the page and verify session refresh.
- Call Catalog API via `FetchApi`.
- Inspect User Info and ownership references.
- Log out and confirm session termination.
- Test expired or revoked tokens.
- Verify permissions after membership changes.
- Run an offboarding test and confirm target systems revoke access.

## 14. Guided Practice Exercise

Design authentication for Acme's Backstage portal:

1. Use GitHub Enterprise or the company's OIDC provider as primary sign-in.
2. Configure the frontend Sign-In Page and auth backend provider.
3. Choose a sign-in resolver mapping external identities to `user:default/<name>` via an immutable identifier.
4. Sync Users/Groups from the organizational source so ownership references are computed accurately.
5. Build a frontend component reading `IdentityApi` and displaying the user profile.
6. Use `FetchApi` to call the Catalog API and verify the Backstage token is attached automatically.
7. Write a backend `/me` endpoint using `httpAuth.credentials` and `userInfo.getUserInfo`.
8. Make a plugin-to-plugin request using `auth.getPluginRequestToken` targeting Catalog.
9. Enable auto logout with a 30-minute idle timeout.
10. If enabling offline access for CLI/MCP, configure session lifetimes and test revoking a session.
11. Simulate employee offboarding: disable in IdP, revoke sessions, update Catalog memberships, and test stale tokens.

**Expected outcome:** learners distinguish sessions, Backstage user tokens, OAuth access tokens, and service tokens; retrieve identities in frontend/backend via official APIs; understand refresh/logout/revocation; and design workflows protecting identities, login sessions, and access rights in DEVOPS_BACKSTAGE.

## References

- [Backstage – Authentication in Backstage](https://backstage.io/docs/auth/)
- [Backstage – Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/)
- [Backstage – OAuth and OpenID Connect](https://backstage.io/docs/auth/oauth/)
- [Backstage – Offline Access](https://backstage.io/docs/auth/offline-access/)
- [Backstage – Auto Logout](https://backstage.io/docs/auth/autologout/)
- [Backstage – Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/)
- [Backstage – Auth Service](https://backstage.io/docs/backend-system/core-services/auth/)
- [Backstage – Http Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/)
- [Backstage – User Info Service](https://backstage.io/docs/backend-system/core-services/user-info/)
- [Backstage – Service to Service Auth](https://backstage.io/docs/auth/service-to-service-auth/)
- [Backstage – IdentityApi reference](https://backstage.io/api/stable/types/_backstage_core-plugin-api.index.IdentityApi.html)
- [Backstage – SessionApi reference](https://backstage.io/api/next/types/_backstage_frontend-plugin-api.index.SessionApi.html)

# Root URL, Home URL, and Application Paths

A client can have multiple addresses serving different roles: the application's base address, the page opened when a user selects the application, the callback receiving login results, and the destination to return to after logout. In Keycloak, **Root URL** and **Home URL** help describe the client's address, but they do not replace the allowed redirect URI list or origin configuration.

This lesson belongs to the **Client Registration** chapter and focuses on setting clear application addresses, handling subpaths, and verifying behavior behind a reverse proxy. The content applies to centralized identity systems and multiple application platforms, independent of language or security framework.

## 1. An Application Has Multiple Different URLs

Suppose the learning platform is served at:

```text
https://learn.example.com/training/
```

The related addresses may include:

| Purpose | Example |
|---|---|
| Main application page | `https://learn.example.com/training/` |
| OIDC callback | `https://learn.example.com/training/auth/callback` |
| Post-logout page | `https://learn.example.com/training/signed-out` |
| A business page | `https://learn.example.com/training/courses/417` |
| Frontend origin | `https://learn.example.com` |
| Keycloak realm issuer | `https://sso.example.com/realms/learning` |

These URLs may relate to the same login flow, yet they are not interchangeable. Setting all fields to the same address to configure quickly often causes callback, CORS, or navigation errors.

## 2. What Is Root URL Used For?

Root URL is the base address Keycloak uses when resolving a client's relative URLs in fields that support that declaration style.

Simple illustrative example:

```text
Root URL: https://learn.example.com
Relative Home URL: /training/
Desired target address: https://learn.example.com/training/
```

When using relative URLs, verify how your Keycloak version and specific configuration field resolve that value. Do not assume every input box containing the word `URL` supports the same mechanism.

### 2.1. Root URL Is Not Keycloak's URL

In the example above:

```text
Client Root URL: https://learn.example.com
Keycloak:        https://sso.example.com
```

Root URL describes the application side. It does not change the realm's issuer, does not change the token endpoint, and does not cause Keycloak to be served under the application's domain.

### 2.2. Root URL Does Not Automatically Allow All Redirects Beneath It

Setting Root URL to `https://learn.example.com` does not mean every path under that domain is allowed to receive authorization responses.

Login callbacks must still conform to **Valid redirect URIs** and active validation rules. Root URL is an address resolution base, not a domain-wide allowlist.

### 2.3. Dependency on Relative Resolution Can Be Avoided

If related URLs are all declared as absolute URLs, configurations are easier to inspect directly:

```text
Home URL: https://learn.example.com/training/
Valid redirect URI: https://learn.example.com/training/auth/callback
```

In that case, there is no need to rely on Root URL to derive each destination. This is a helpful option when multiple teams operate together or configurations must be compared across environments.

Root URL can still serve as a shared convention, but avoid letting a change to the resolution base silently alter numerous relative addresses.

## 3. What Is Home URL Used For?

Home URL is the default address Keycloak uses to link to or send users back to the application in contexts that reference the client's main page address.

Example:

```text
https://learn.example.com/training/
```

This address is typically the application entry page, not the endpoint dedicated to processing authorization codes. Whether a specific UI or flow uses Home URL depends on the feature and configuration.

### 3.1. Home URL Is Not the Default Login Callback for All Flows

In OIDC, the application sends `redirect_uri` for the login transaction and Keycloak validates it against permitted configurations. Do not expect Home URL to fix a missing or incorrect callback.

Example of proper role separation:

```text
Home URL:
https://learn.example.com/training/

OIDC Callback:
https://learn.example.com/training/auth/callback
```

If an application genuinely handles callbacks at its root page, the two addresses may coincide. That must be an intentional application design, not a Keycloak requirement.

### 3.2. Home URL Does Not Automatically Create Routes in the Application

Declaring `/training/` does not make the reverse proxy or application automatically serve that path. The application server must still have matching routing, asset configuration, and navigation logic.

Similarly, setting Home URL to an admin page does not protect that page. The application must authenticate sessions and verify visitor permissions.

### 3.3. Field Names in the Admin API

In the common client representation of the Admin REST API:

- `rootUrl` corresponds to Root URL.
- `baseUrl` corresponds to Home URL.

The name `baseUrl` can be confused with a frontend library's base path concept. Read it according to its Keycloak field meaning; do not infer that it configures the application's router or public path.

## 4. Distinguishing Related Fields

| Field or Concept | Primary Responsibility | Does Not Replace |
|---|---|---|
| Root URL | Base for resolving relative URLs where supported | Redirect allowlist, issuer, routing configuration |
| Home URL | Main page address for linking or navigating in matching contexts | OIDC callback for every transaction |
| Valid redirect URIs | Restricts where login redirect results may be sent | CORS or business access permissions |
| Valid post logout redirect URIs | Restricts where users return after logout in flows using that feature | Login callbacks |
| Web origins | Origin config serving CORS for corresponding features | Client authentication or allowlist for all URLs |
| Admin URL | Address used for management/integration features when supported and configured | Regular user home page |
| Keycloak issuer/hostname | Identity server identifier and address | Client Root URL |

For logout, a URL configuration alone does not create the ability to terminate all sessions. Back-channel logout, front-channel logout, application sessions, and old tokens have separate mechanisms that must be designed if used.

## 5. Clear Declarations for Applications on a Subpath

An application served under `/training/` can use either of the two approaches below.

### 5.1. Declare Absolute URLs

```text
Root URL: https://learn.example.com
Home URL: https://learn.example.com/training/
Valid redirect URIs:
  https://learn.example.com/training/auth/callback
Valid post logout redirect URIs:
  https://learn.example.com/training/signed-out
Web origins:
  https://learn.example.com
```

This keeps each address readable and independently verifiable. Moving environments requires updating all relevant fields completely.

### 5.2. Use Root URL and Relative URLs Where Supported

Example with Root URL containing only the origin:

```text
Root URL: https://learn.example.com
Home URL: /training/
Relative valid redirect URI: /training/auth/callback
```

Confirm that the values are resolved by Keycloak into the right public URLs on your running version. For Web origins, declare the origin in this field's expected format; do not copy a relative callback path into origin.

Relative declarations can reduce hostname repetition, but make changes to Root URL wider in blast radius. During review, inspect both the root value and all dependent fields.

### 5.3. Root URLs Containing Paths Must Be Tested Carefully

If setting:

```text
Root URL: https://learn.example.com/training/
```

do not guess how every relative field combines with the `/training/` segment. Value resolution rules inside Keycloak and how browsers resolve HTML links are two separate matters to distinguish.

An easy-to-govern choice is keeping Root URL at the origin level and writing out subpaths explicitly in URLs, or using absolute URLs. If the organization chooses a Root URL with a path, document the actual resulting URLs and run regression checks when changing configurations.

## 6. Trailing Slashes and How Browsers Resolve Paths

Beyond Keycloak configuration, browsers also resolve relative URLs inside the application itself. A trailing `/` can make a significant difference.

The table below describes **browser URL resolution behavior**, not a replacement rule for every Keycloak configuration field:

| Base URL in Browser | Relative Reference | Target |
|---|---|---|
| `https://learn.example.com/training/` | `assets/app.js` | `https://learn.example.com/training/assets/app.js` |
| `https://learn.example.com/training` | `assets/app.js` | `https://learn.example.com/assets/app.js` |
| `https://learn.example.com/training/` | `/assets/app.js` | `https://learn.example.com/assets/app.js` |
| `https://learn.example.com/training/` | `auth/callback` | `https://learn.example.com/training/auth/callback` |

An application may open the Home page correctly yet lose CSS or JavaScript because the asset public path is wrong. Editing Root URL in Keycloak will not fix asset URLs generated by the application.

Align across:

- Application mount point at the reverse proxy.
- Router base path.
- Asset public path.
- OIDC callback generated by the library.
- Home URL used to open the application.

## 7. SPAs and Post-Login Deep Links

### 7.1. Use a Stable Callback

Suppose a user opens:

```text
https://learn.example.com/training/courses/417
```

The application does not need to use that exact URL as the OIDC callback. An easier-to-control design is using a stable callback:

```text
https://learn.example.com/training/auth/callback
```

After completing authentication, the application navigates to the business page recorded in the transaction context.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant K as Keycloak
    U->>A: Open course 417
    A->>A: Record internal return destination
    A-->>U: Redirect for authentication
    U->>K: Log in
    K-->>U: Redirect to registered callback
    U->>A: Callback with login result
    A->>A: Verify transaction and finalize session
    A-->>U: Open course 417 if permitted
```

Home URL can remain the application's main page. It does not need to change per course or per user.

### 7.2. Protect the Return Address Inside the Application

A parameter like `returnTo` or `next` must not allow redirecting to arbitrary URLs simply because Keycloak validated the callback.

Risk example:

```text
https://learn.example.com/training/auth/callback?next=https://untrusted.example
```

The application must manage return destinations via transaction state and an appropriate allowlist policy, such as validated internal paths. Do not use `state` as an arbitrary URL while skipping correlation and transaction validity checks.

Keycloak validating its own redirect cannot protect against an open redirect created by the application after the callback.

### 7.3. Hash Routes Do Not Replace Protocol Callbacks

An SPA may use fragments for internal routing, yet an arbitrary URL containing `#` should not be treated as a valid OIDC callback across all libraries and configurations. Use a callback endpoint as supported by the library and let the router handle business pages after the authentication flow finishes.

## 8. Reverse Proxies and Public Addresses

### 8.1. Which URL Does the User See?

Suppose the deployment is:

```text
User:
https://learn.example.com/training/

Reverse proxy → application server:
http://learning-web:8080/
```

Root URL, Home URL, and browser-facing callbacks must be based on the appropriate public address. Internal addresses are meaningful only within the service network and should not appear unexpectedly in authorization responses or user links.

### 8.2. Proxies May Strip Prefixes or Change Schemes

If a proxy strips `/training/` before forwarding, the backend or authentication library still needs to know the public address to build the right callback.

Common error:

```text
Registered callback:
https://learn.example.com/training/auth/callback

Application-generated callback:
http://learning-web:8080/auth/callback
```

Fix the public URL and proxy trust configuration in the application. Do not widen the allowlist to accept every hostname or scheme just to mask this mismatch.

### 8.3. Host and Forwarded Headers Are Data Requiring a Trust Boundary

Applications or proxies should not build redirect URLs from arbitrary `Host` or forwarded headers controllable by callers. Configure trusted proxies and public hostnames according to the real topology.

Similarly, Keycloak's hostname configuration must reflect the identity address trusted by clients. Changing an application's Root URL will not fix a wrong Keycloak issuer.

## 9. Root URL, Home URL, and HTTPS

In production environments, use public URLs with HTTPS per architecture. A URL string configured with the right path is still insufficient if delivering authorization responses or application sessions passes over an inappropriate channel.

Verify:

- Certificates and hostnames used by real browsers.
- No redirect loops between HTTP and HTTPS.
- Callbacks not rewritten by proxies into internal addresses.
- Session cookies sent under the right scheme and application policy.
- Home links not pointing to domains no longer under control.

Domains and paths have an operational lifecycle. When an application changes owners or is decommissioned, audit clients rather than keeping a Home URL pointing to an unmanaged destination.

## 10. Multiple Environments and Multi-Tenancy

### 10.1. Separating Environments

Example:

| Environment | Client ID | Home URL |
|---|---|---|
| Development | `learning-web-dev` | Controlled development URL |
| Staging | `learning-web-staging` | `https://learn-staging.example.com/training/` |
| Production | `learning-web-prod` | `https://learn.example.com/training/` |

Credentials and callbacks must also be separated by environment. Do not add localhost to production out of habit without a specific confirmed need.

When using automation, parameterize hostnames and paths safely and verify resulting configs. Do not treat strings containing unsubstituted placeholders as production-ready URLs.

### 10.2. Multiple Tenants Sharing a Client

A static Home URL does not automatically select a tenant-specific page by identity. If the product requires routing by tenant, a shared entry page can be used where the application decides based on the authenticated tenant relationship.

If multiple domains share one client, manage specific callbacks and domain ownership. Do not take user-entered domains and place them straight into redirect URIs.

Separating clients by tenant or domain can be appropriate when ownership and policies differ. If shared, prove tenant boundaries in the application; Root URL does not create data isolation on its own.

## 11. Configuration Example via Admin API

The snippet below illustrates only address fields in a client representation, not a full request to create a complete client:

```json
{
  "clientId": "learning-web-prod",
  "rootUrl": "https://learn.example.com",
  "baseUrl": "https://learn.example.com/training/",
  "redirectUris": [
    "https://learn.example.com/training/auth/callback"
  ],
  "webOrigins": [
    "https://learn.example.com"
  ]
}
```

Client authentication settings, flows, PKCE, post-logout redirects, scopes, and mappers must be configured separately per architecture.

When updating an existing client, read back the configuration and use a supported update mechanism. Do not assume sending a partial representation always has patch semantics updating only present fields; understand the endpoint and tooling behavior to avoid wiping other settings.

After updating, verify both the saved values and navigation behavior. Do not merely compare strings in the source config file, since actual URLs are also consumed by the application and proxy.

## 12. Changing Application Domains or Paths

Example migrating from:

```text
https://learn.example.com/training/
```

to:

```text
https://academy.example.com/
```

This is a multi-point change, not just one Root URL field.

Reference procedure:

1. Confirm domain ownership, HTTPS, and routing at the new destination.
2. Update the application's public URL configuration and library-generated callbacks.
3. Update Home URL, redirect URIs, post-logout redirects, and required origins.
4. Check relative URLs depending on Root URL.
5. If a transition period is needed, clearly bound old addresses and their retention window.
6. Test fresh logins, existing sessions, logout, and deep links.
7. Remove old addresses once no longer needed.

Changing only Root URL can leave an absolute Home URL pointing to the old domain, or shift a relative callback while the application is not ready. Inventory which fields are absolute, which are relative, and which reside in other systems.

Do not keep a broad wildcard as an indefinite transition workaround. Every permitted callback must remain under organizational control.

## 13. Diagnosing Common Errors

| Symptom | Points to Check |
|---|---|
| Selecting app opens the wrong page | Home URL, relative URLs, and Root URL of the right client |
| Login reports invalid redirect URI | Actual `redirect_uri` and allowlist, not just Home URL |
| Login finishes at a 404 page | Whether callback exists, proxy prefixes, and app routing |
| Main page opens yet assets are missing | Trailing `/`, public path, frontend base path |
| Browser reports CORS | Actual origin and Web origins; callback path is not an origin |
| Post-logout reaches wrong domain | Post-logout redirect and logout request; do not assume Home URL governs all cases |
| Internal URL appears in browser | Application public URL, proxy, and trusted header config |
| Changed Root URL yet still goes to old domain | Home/callback may be absolute URLs, or app/cache holds stale config |
| Fails only through one node | App/proxy configs may be inconsistent across instances |
| Can return to arbitrary domains | Check open redirect in app and callback policy |

Protocol error codes and logs are investigation inputs, not reasons to automatically widen allowed URLs. When capturing requests, avoid storing authorization codes, tokens, or sensitive session info in unprotected locations.

## 14. Practical Verification Workflow

### 14.1. Verify the Main Page Address

Open Home URL as a real user. Confirm HTTPS, paths, assets, and router. If a feature in Keycloak links to the application, open it from that feature to inspect the resolved target.

### 14.2. Verify Login

Start from the application and observe the `redirect_uri` sent. Compare against registered callbacks and confirm the callback endpoint completes the transaction properly.

Test an unlisted redirect URI in a test environment to confirm rejection. Do not test only the valid case.

### 14.3. Verify Deep Links

Open a business page directly without a session. After login, the application must return to the valid internal destination or a defined fallback page. It must not redirect to an arbitrary domain via input parameters.

### 14.4. Verify Logout

Observe the post-logout destination under the configured flow. Separately verify application session state and old token usability per design; returning to the right URL does not prove all sessions ended.

### 14.5. Verify Through Production Access Paths

Go through the actual reverse proxy and load balancer, not just hitting the application server directly. If multiple instances exist, confirm they produce the same public URLs and use the same required configuration.

## 15. Lab Exercise

Create a test client for an application served under `/training/` and perform:

1. Declare Home URL and callback using absolute URLs.
2. Verify main page, login, and deep links.
3. Convert Home URL to relative form with Root URL at origin level, then observe the actual destination.
4. Change one path value in a test environment to distinguish Home, callback, and routing errors.
5. Test the application with and without a trailing `/` at the entry point.
6. Test a valid post-logout redirect and an unauthorized destination.
7. Compare application, Keycloak, and reverse proxy configs in a single table.

The target outcome is being able to explain which URL Keycloak uses, which URL the application generates, and which URL the proxy transforms. Root URL and Home URL only work clearly when placed within that full navigation chain, with callbacks and origins keeping their distinct responsibilities and every public destination remaining under control.
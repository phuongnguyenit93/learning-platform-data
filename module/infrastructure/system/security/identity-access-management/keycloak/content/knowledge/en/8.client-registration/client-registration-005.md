# Exact Redirect URIs and the Risks of Broad Wildcards

A Redirect URI is an address to which Keycloak is permitted to return the browser after a step in the OIDC flow. It is part of the trust boundary: protocol results must only be sent to endpoints approved for the exact client.

A broad wildcard can widen that boundary from a callback controlled by the application to many pages, multiple environments, or a location someone else can control. Login may still appear to work normally, while the protection around delivering the authorization code has been significantly weakened.

## 1. Lesson Objectives

After this lesson, you will be able to:

- Explain the role of the redirect URI in the Authorization Code Flow.
- Design a specific callback list for each client and environment.
- Distinguish redirect URIs from Web Origins, Root URL, post-logout URLs, and post-login business URLs.
- Identify risks from wildcards, open redirects, untrusted content, and proxy configurations.
- Test which URIs are accepted and which must be rejected.
- Handle narrowing configurations without leaving trust granted to legacy environments.

This lesson focuses on Keycloak OIDC clients and the Authorization Code flow. It is independent of application language or framework. With SAML, the ACS and SAML endpoints also need to be restricted, but they have separate validation mechanisms and do not directly substitute for OIDC redirect URI configuration.

## 2. Where Does the Redirect URI Participate in the Flow?

Suppose an application has client ID `employee-portal` and callback:

```text
https://portal.example.internal/oidc/callback
```

Overview of the flow:

```text
1. The user opens the application.
2. The application creates a login transaction and corresponding protection data.
3. The browser goes to Keycloak's authorization endpoint with:
   client_id=employee-portal
   redirect_uri=https://portal.example.internal/oidc/callback
   response_type=code
   along with state, PKCE, and required parameters.
4. Keycloak checks redirect_uri against the client's registration.
5. Keycloak authenticates the user according to policy.
6. Keycloak redirects the browser to the approved callback, along with the code.
7. The application checks transaction binding and exchanges the code for tokens.
8. The application creates login state per design.
```

The Client ID is not a secret. Another party can know the client ID and craft an authorization request. Therefore, Keycloak cannot rely on the request containing the right client ID to trust every accompanying redirect URI.

If the redirect URI is invalid, the server should not redirect the error to that untrusted address itself. During testing, observe the rejection at the server or an appropriate error page, rather than expecting an unregistered callback to still receive a result.

## 3. Exact Means Controlling the Entire Callback

A callback has multiple components:

```text
https://portal.example.internal:443/oidc/callback
|       |                       |   |
scheme  host                    port path
```

A query string can also be part of the registered URI when the protocol and deployment permit. Fragments must not be used as part of an OAuth redirect URI.

The design should choose a canonical, stable URI and use it consistently in both the application and Keycloak. Do not expect the system to automatically treat nearly similar representations as equivalent.

| Component | Examples of Differences to Check |
|---|---|
| Scheme | `https` vs. `http` |
| Host | `portal.example.internal` vs. `portal-test.example.internal` |
| Port | Standard port vs. another port |
| Path | `/oidc/callback` vs. `/callback` |
| Trailing slash | `/oidc/callback` vs. `/oidc/callback/` |
| Path case sensitivity | `/oidc/callback` vs. `/OIDC/callback` |
| Configured query | Presence or absence of a fixed parameter |
| Encoding form | Characters encoded once, twice, or normalized differently |

Not every difference in the table is handled the same way by every version and library. Policy should require one canonical representation; testing confirms actual behavior rather than relying on assumptions about URL normalization.

In the Authorization Code Flow, the redirect URI used during the code exchange step must match the URI bound to the initial request per protocol requirements. A callback accepted at the authorization step is not enough to skip validation at the token step.

## 4. Specific Callback Configuration in Keycloak

A simple list for a production client:

```json
{
  "clientId": "employee-portal",
  "redirectUris": [
    "https://portal.example.internal/oidc/callback"
  ]
}
```

This is an illustrative configuration snippet, not the full representation to create a client. Do not use it directly to overwrite other configuration fields.

If the application genuinely has two independent callbacks, list both:

```json
{
  "redirectUris": [
    "https://portal.example.internal/oidc/callback",
    "https://portal.example.internal/admin/oidc/callback"
  ]
}
```

Before adding a second callback, confirm why it needs to exist, who controls the endpoint, and whether it shares the same trust level as the client.

The name and location of the Valid Redirect URIs field in the Admin Console may change across versions, but the goal stays the same: this list must describe the approved endpoints receiving protocol results.

### Do Not Add Every Path Just to Avoid Errors

If the application reports a mismatch because it auto-generates `/signin-oidc` while Keycloak registered `/oidc/callback`, reconcile the configurations to align on one endpoint.

Adding `/*` may make the error disappear, but it also allows endpoints outside the callback contract. It hides the root cause instead of confirming the application is using the right address.

## 5. How Do Wildcards Widen the Trust Boundary?

A common pattern is:

```text
https://portal.example.internal/*
```

In Keycloak configurations that support the corresponding path wildcard pattern, this pattern can accept many paths under that origin, instead of a single callback.

Destinations brought into the trust scope may include:

```text
/oidc/callback
/help
/uploads/untrusted.html
/redirect
/old-app/callback
```

Not every path among these is designed to receive login results.

An even broader pattern such as `*` removes the callback boundary on a larger scale and is unsuitable as a normal production configuration.

### Do Not Assume All Wildcard Syntaxes Are Supported

Systems can use different wildcard rules. Do not infer from another product that Keycloak definitely supports mid-hostname wildcards, wildcards in any position, or arbitrary regular expressions.

When reviewing configurations, know the exact syntax of the deployed version and test sample URLs. A pattern not behaving as expected is not a reason to replace it with a broader wildcard.

### Trusted Path Does Not Mean the Origin Always Has Uniform Trust

One origin may host both the main application callback and uploaded content, legacy apps, or routes operated by another team. Even on the same hostname, they do not necessarily share the same ability to protect protocol data.

Registering specific callbacks reduces which endpoints can receive authorization codes. It does not replace protecting the origin from XSS, web server misconfigurations, or untrusted content running on the same origin.

## 6. Risk Scenario: A Third-Party-Controlled Page Under a Broad Path

Suppose a client registers:

```text
https://portal.example.internal/*
```

On the same origin, there is a feature storing HTML pages that an untrusted party can control at:

```text
https://portal.example.internal/uploads/untrusted.html
```

An authorization request using that URI can pass the wildcard filter if the pattern permits the corresponding path. When the result is sent to this page, code running on the page can read URL data meant for the callback.

```text
Wildcard accepts non-callback page
    -> browser receives result at untrusted page
    -> protocol data may be observed or forwarded
    -> other protection layers determine the extent of further exploitation
```

One should not claim that merely obtaining the code always allows exchanging it for a token. Exploitability still depends on PKCE, client authentication, transaction binding, and other conditions.

However, protocol data reaching an endpoint not designed to receive it is already a trust boundary violation. Additional protection layers are not a reason to keep a broad callback configuration.

## 7. Open Redirects in the Application Must Also Be Controlled

An open redirect is a condition where an endpoint allows redirecting to a caller-chosen address without sufficiently strict validation.

Example endpoint:

```text
https://portal.example.internal/redirect?to=https://outside.example
```

If a wildcard permits using this endpoint as a redirect URI, protocol results can enter a non-callback route. Subsequent leakage risk depends on how the endpoint retains, appends, or forwards data, as well as application and browser behaviors.

One should not assume every open redirect automatically leaks the code. A redirect might drop parameters or not forward sensitive data externally. Nonetheless, an arbitrary redirect route should never be a destination for login results, and forwarding chains must be verified in practice.

### Open Redirect After an Exact Callback

Even when Keycloak only allows an exact callback, the application can still have a flaw:

```text
/oidc/callback
  -> incomplete transaction handling
  -> redirects to caller-controlled returnTo
  -> carries code, token, or data that should not be forwarded
```

The application should complete transaction verification, process the code per flow, and then navigate internally under a safe policy. Do not forward the entire callback query string to the next URL.

## 8. PKCE, State, and Client Secret Do Not Replace Redirect URIs

Protection mechanisms answer different questions:

| Mechanism | Primary Question |
|---|---|
| Registered Redirect URI | To which endpoints is Keycloak allowed to send results? |
| PKCE | Does the party exchanging the code have data proving it initiated the matching transaction? |
| `state` | Does the application bind the response to the browser transaction it initiated? |
| Confidential client authentication | Does the caller to the token endpoint prove client identity via the configured mechanism? |
| `nonce`, when applicable | Is the ID token result bound to the expected authentication context? |
| Issuer/audience validation | Did the result come from a trusted source and is it intended for the right recipient? |

Use mechanisms appropriate to the application type and flow. Do not omit one mechanism simply because another is present.

A confidential client with a backend secret still needs specific callbacks. A public client using PKCE still needs specific callbacks. Do not move secrets into the browser to compensate for a broad redirect configuration.

### Callback Must Not Merely Check for the Presence of a Code Parameter

The callback endpoint must use a trusted protocol library to handle errors, bind transactions, exchange the code, and verify results per design.

If it merely sees `code` and treats the user as logged in, the application has skipped checks that the redirect URI is not responsible for solving.

## 9. Separating the Callback from the Post-Login Business Address

Applications often want to return users to the page they were viewing, such as:

```text
/orders/123
/reports/monthly
/settings/profile
```

There is no need to make every business URL a redirect URI. A clean design is to use a fixed callback:

```text
Fixed Redirect URI:
  https://portal.example.internal/oidc/callback

Internal post-login destination:
  /orders/123
```

The application stores the internal destination in the login transaction on the appropriate side, binds it with random data, and verifies it upon return. Do not use `state` as a container for an arbitrary URL and redirect without verifying integrity, binding, and destination policy.

### Restricting returnTo

A policy can accept only normalized internal routes known to the application. Test cases prone to divergent interpretation:

```text
/orders/123
//outside.example/path
https://outside.example/path
/redirect?to=https://outside.example
strings encoded or normalized into one of the forms above
```

Do not validate merely by searching for a domain substring or an easily confused prefix. Use a proper URL parser and an explicit allowlist rule.

Even an internal destination must undergo post-login authorization checks. Knowing the URL `/admin` does not mean permission to open administrative functions.

## 10. Distinguishing URL Fields in Client Registration

| Field or Concept | Purpose | Does Not Replace |
|---|---|---|
| Valid Redirect URIs | Allowed callback destinations for corresponding flows | CORS or business permission checks |
| Web Origins | Allowed origins for related browser requests | Callback list |
| Root URL | Base for resolving certain relative URLs per configuration | Declaring all trusted callbacks |
| Home URL / Base URL | Entry point or application page per configured feature | Endpoint processing OIDC results |
| Post-logout redirect | Navigation destination after logout per mechanism used | Login callback |
| Internal ReturnTo | Business page after the application completes login | Redirect URI sent to Keycloak |

Example:

```text
Web origin:
https://portal.example.internal

OIDC callback:
https://portal.example.internal/oidc/callback

Home page:
https://portal.example.internal/

Post-logout page:
https://portal.example.internal/signed-out
```

CORS does not block a normal browser navigation to a callback. Enabling CORS accurately does not make a wildcard redirect safe.

Post-logout URLs must also be restricted under their own policy. Do not assume every URI allowed for login is automatically a valid destination for logout, or vice versa.

## 11. Multiple Environments, Previews, and Multiple Domains

### Development, Testing, and Production

Typically there should be separate clients or configuration boundaries for environments with different trust levels.

```text
employee-portal-dev
  -> development environment callbacks

employee-portal-test
  -> test environment callbacks

employee-portal-prod
  -> https://portal.example.internal/oidc/callback
```

A development environment may contain untested code, broader access, or temporary hostnames. Putting its callbacks into a production client can bridge two trust scopes the organization did not intend to connect.

Do not leave old callbacks around forever after an environment is decommissioned. An unmanaged domain or hosting resource can change owners while Keycloak still trusts the old address.

### Preview Deployments

If each branch has a preview hostname, controlled registration and revocation are needed. You can use temporary clients in an appropriate environment or update specific callback lists through an authenticated workflow.

Do not replace lifecycle management by allowing a very broad address family without knowing who can create applications within it.

When automatically updating clients, the updating service must have restricted permissions and must not accept an arbitrary callback from an unauthorized person.

### Multiple Domains or Deployment Regions

If the same application has multiple valid domains, list specific callbacks for each necessary domain or design a single stable callback point fitting the architecture.

A tenant requesting a custom domain needs ownership verification and an operational process. Do not turn a user-entered "tenant domain" field into a trusted redirect URI immediately.

## 12. Native Applications and Loopback Are Special Cases

Native applications may use callbacks via custom URI schemes, app-claimed HTTPS URIs, or loopback depending on platform capabilities and protocol design.

Some loopback models require dynamic ports. This is an exception handled according to native application guidance and Keycloak version capabilities, not a reason to allow every port, host, or path on production web clients.

Distinguish between:

- Loopback on a user's device vs. an endpoint on a network server.
- Public client vs. an application holding a secret on a backend.
- Ownership of a callback scheme or domain vs. the fact that any app might register a similar scheme.

Use PKCE and platform-appropriate browser mechanisms. Do not embed a shared secret into a native app to create the impression that callbacks no longer matter.

For development environments using HTTP on loopback, separate the configuration from production. Do not open HTTP rules for hostnames outside the test scope just to share one client.

## 13. Reverse Proxies and Application-Generated URIs

Many redirect errors happen because an application receives internal requests over HTTP while users access it externally via HTTPS.

```text
Browser:
  https://portal.example.internal

Reverse proxy -> application:
  http://app-container:8080
```

If the application generates callbacks from internal host or scheme, it may send:

```text
http://app-container:8080/oidc/callback
```

Adding internal URLs or wildcards to Keycloak is not the right fix when the public callback must be HTTPS. Configure the application's external URL and proxy trust rules accurately.

### Do Not Trust Arbitrary Forwarded Headers

If the application relies on `Host` or forwarded headers to build callbacks, trust only information supplied by accepted proxies and configure appropriate header handling.

A header controlled arbitrarily by the caller must not become a URL used in authentication transactions. Prefer a fixed public base URL or the framework/library's vetted URL resolution mechanism.

Keycloak also needs a consistent public hostname and context path. Issuer, authorization endpoint, and other endpoints must not accidentally point to internal addresses outside the deployment contract.

## 14. Protecting the Callback Endpoint

Exact registration only defines the recipient; that endpoint must still be properly protected.

Practical requirements include:

- Valid HTTPS and consistent proxy configuration.
- Transaction processing via a trusted protocol library.
- Not logging codes, tokens, or full callback queries unnecessarily.
- Not loading unnecessary scripts before processing results.
- Not forwarding protocol query parameters to business pages or external services.
- Avoiding putting sensitive data in URLs that persist long-term in history and analytics tools.
- Cleaning up the URL after processing completes using an architecture-appropriate method.

If the callback passes through CDNs, access logs, error trackers, or analytics, check whether those components capture URLs containing protocol data. Do not inspect only the main application's logs.

Different response modes can change how data is returned, but they do not eliminate the need to restrict callbacks and protect the receiving endpoint.

## 15. Acceptance and Rejection Test Suite

Suppose the canonical URI is:

```text
https://portal.example.internal/oidc/callback
```

In a test environment, build test cases matching the desired policy:

| Test URI | Design Expectation |
|---|---|
| Registered canonical URI | Accepted |
| `https://portal-test.example.internal/oidc/callback` | Rejected unless registered separately |
| `http://portal.example.internal/oidc/callback` | Rejected on HTTPS-only production client |
| `https://portal.example.internal/other-path` | Rejected |
| `https://portal.example.internal/uploads/untrusted.html` | Rejected |
| `https://portal.example.internal/redirect?to=https://outside.example` | Rejected as an unregistered callback |
| `https://portal.example.internal.outside.example/oidc/callback` | Rejected |
| `https://outside.example/oidc/callback` | Rejected |
| An unregistered port | Rejected per this web client's policy |
| URI with out-of-contract query | Rejected or handled strictly by verified rules, never allowed by default |

Test adding trailing slashes, path uppercase, and encoding variants to confirm the system does not accept more destinations than designed. Any differences normalized by the system must be understood, not left as an unknown exception.

The test suite should not observe only the final page. It must confirm whether Keycloak accepted the redirect URI and whether protocol results were sent to any out-of-contract destination.

## 16. Process for Narrowing an Active Wildcard Configuration

### Step 1: Find Callbacks Actually Used

Cross-reference application configurations, login flows, and appropriate operational data. Do not log full URLs containing codes or tokens just to inventory callbacks.

Classify endpoints by application, environment, owner, and trust level.

### Step 2: Define Canonical URIs

Choose stable callbacks for each required flow. Fix application configuration if it uses multiple URLs simply because the business page changes.

### Step 3: Add Specific Callbacks and Test

Prepare an explicit list in a test environment or appropriate deployment pipeline. Verify representative login paths before removing broad patterns.

### Step 4: Remove Wildcards and Legacy Endpoints

After confirming canonical callbacks, remove overly broad allowances along with URLs no longer owned or used.

If responding to an actively exploited risk, prioritize blocking untrusted destinations under the incident plan instead of prolonging wildcard allowance while waiting for minor subtasks.

### Step 5: Reconcile All Configuration Sources

Update automated configurations, client templates, imports, and environment provisioning workflows. If you only edit the Admin Console manually, provisioning tools may bring the wildcard back.

### Step 6: Assess Impact Prior to the Change

Narrowing redirect URIs prevents subsequent requests from using removed destinations. It does not automatically revoke already issued tokens or terminate existing sessions.

If there is evidence that authentication results reached an untrusted endpoint, investigate scope and handle sessions, tokens, and credentials appropriately for the situation. Do not conclude remediation is complete merely because the current configuration looks stricter.

## 17. Governing Callback Lists Across the Application Lifecycle

Each callback should have:

| Information | Purpose |
|---|---|
| Client and realm | Define the trust contract |
| Specific URI | Know which endpoint receives results |
| Application owner | Assign responsibility for protecting the endpoint |
| Environment | Avoid mixing trust levels |
| Reason for existence | Avoid redundant callbacks or mindless copying |
| Decommission condition | Clean up when the application or environment ends |
| Corresponding test | Confirm valid URIs are accepted and invalid ones rejected |

A new callback is a new trusted destination. Reviewing this change requires checking hostname ownership, path, content served there, and whether routes forward elsewhere.

With automated client registration or Admin REST API, policy must still limit who can add which callbacks. A client creation service should not have full permissions to edit every client just to serve a preview environment.

Track administrative changes at an appropriate level while avoiding storing protocol secrets in evidence. Non-existent destination configurations must be cleaned up alongside hosting, DNS, and application lifecycles.

## 18. Common Mistakes

| Mistake | Correction |
|---|---|
| Using `*` to bypass all mismatch errors | Define canonical callbacks and declare them explicitly |
| Allowing all paths because they share a hostname | Inspect content, routes, and trust level of each endpoint |
| Treating Web Origins as a callback list | Configure CORS and redirects for their separate purposes |
| Having PKCE means broad callbacks are fine | Maintain all protection layers; do not trade them off |
| Using one client for dev and prod | Separate by environment and credential boundaries |
| Putting business URLs directly into redirect URIs | Use a fixed callback and manage internal destinations in the transaction |
| Trusting arbitrary `returnTo` or forwarded hosts | Parse URLs and control data sources |
| Deleting environment but keeping callback | Revoke trusted destinations alongside hostname and hosting lifecycles |
| Editing UI without updating templates | Update authoritative configuration sources |
| Narrowing URI means old tokens are revoked | Handle previously issued access separately if needed |

## 19. Self-Assessment Questions

1. Why is a matching client ID insufficient to trust the redirect URI in a request?
2. What kinds of non-callback endpoints can a path wildcard bring into the trust scope?
3. In a scenario where a code is observed at an untrusted destination, how do PKCE and client authentication affect exploitability?
4. Why does an exact callback still require checking `state` and transaction binding?
5. How does a Redirect URI differ from an internal post-login URL?
6. Does CORS prevent redirecting a browser to a wrong callback?
7. Why should proxy configuration be fixed instead of adding internal URLs to the production callback list?
8. When removing a wildcard, how do you verify legitimate applications can still log in?
9. When and in which configuration sources should a preview deployment's callback be revoked?
10. Does narrowing redirect URIs immediately invalidate already issued access tokens?

A good redirect URI list is a list of endpoints truly designed to receive and process protocol results. Keep callbacks specific, separate environments with different trust levels, control redirects inside the application, and fully verify transactions. That way, authentication results are delivered to the right application through the right approved destination.
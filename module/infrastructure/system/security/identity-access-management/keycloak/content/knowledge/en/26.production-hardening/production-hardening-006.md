# Redirect URIs, Web Origins, and Restricted Client Addresses

A Keycloak client represents a trust relationship: the identity system knows which application is requesting login, where results are allowed to be sent, and which browser origins are permitted to perform related interactions. Overly broad configurations on these addresses can send login results to unintended destinations or expand the browser interaction surface.

This lesson belongs to the **Production Hardening** chapter and focuses on configuring OIDC clients with specific allowlists, distinguishing redirect URIs from Web Origins and other address fields. The principles apply to server-side web apps, browser-based apps, mobile apps, and services integrating with Keycloak, independent of framework.

## 1. Each Address Field Protects a Different Relationship

A single URL cannot be used to assume all other address groups are safe.

| Field / concept | Primary purpose | Does not replace |
|---|---|---|
| Valid Redirect URIs | Restrict where an OIDC client's authorization results may be sent | API audience, `state` validation, or open-redirect prevention in the app |
| Web Origins | Restrict browser origins allowed to interact via CORS on supported endpoints/configs | Redirect URIs, client authentication, or business API authorization |
| Root URL | Base used to resolve certain relative addresses in client config | An independent allowlist of callbacks |
| Home URL (may have different name in older UIs) | Homepage / return address associated with the client | The client's overall redirect policy |
| Client Admin URL | Admin/callback address for certain supported integrations | Keycloak's Admin Console hostname or Admin REST API address |
| Valid Post Logout Redirect URIs | Restrict return destinations after logout per corresponding feature/protocol | Login callbacks or backchannel logout endpoints |
| Frontchannel/Backchannel Logout URL | Address receiving logout notifications per enabled mechanism | Destination where browser returns after logout |

Field names and options may vary by version. Understand the purpose first and cross-check actual configuration instead of pasting the same wildcard into every field to fix integration errors.

## 2. Where Do Redirect URIs Fit in OIDC Login?

In the authorization code flow, the application redirects the user to the authorization endpoint with `redirect_uri`. After authentication and relevant checks, Keycloak sends the browser back to an accepted URI, usually carrying an authorization code.

```mermaid
sequenceDiagram
    participant B as Browser
    participant APP as Application
    participant KC as Keycloak
    B->>APP: Start login
    APP-->>B: Redirect to authorization endpoint with redirect_uri
    B->>KC: Authorization request
    Note over KC: Validate client and allowed redirect_uri
    KC-->>B: Redirect to valid callback with code
    B->>APP: Call callback
    APP->>KC: Exchange code for token per flow
    Note over APP,KC: Verify redirect_uri and flow constraints
```

The redirect URI allowlist answers the question: **to which addresses may authorization results for this client be delivered?** It does not grant access to an API and does not prove that destination has no vulnerabilities.

An authorization code remains sensitive data even with a short lifetime and token-exchange bindings. Never rely on PKCE or a client secret to justify allowing codes to be sent to uncontrolled destinations.

## 3. Prefer Full and Specific Callbacks

For a production application:

```text
https://learn.example.com/oidc/callback
```

is easier to evaluate than a configuration permitting every path or multiple hostnames beyond actual need.

A client may need multiple callbacks, but each entry needs a justification and an owner. For example:

```text
https://learn.example.com/oidc/callback
https://learn.example.com/mobile-web/oidc/callback
```

If two applications have different trust boundaries, owners, or privilege sets, consider separate clients instead of continually appending callbacks to a shared client.

### Differences That Must Be Preserved

The following URIs have different meanings:

```text
https://learn.example.com/oidc/callback
http://learn.example.com/oidc/callback
https://learn.example.com:8443/oidc/callback
https://learn.example.com/oidc/callback-v2
https://preview.learn.example.com/oidc/callback
```

Scheme, hostname, port, and path all require evaluation. Do not treat similar-looking hostnames or the same parent domain as the same result destination.

For production web apps, prefer HTTPS. Exceptions for native apps or development environments should be designed separately according to protocol and supported capabilities, never becoming an excuse to keep HTTP and localhost in production clients.

### Do Not Rely on Hostname Prefix Substrings

Addresses such as:

```text
https://learn.example.com.evil.invalid/oidc/callback
https://learn.example.com@evil.invalid/oidc/callback
```

do not share the same hostname as `learn.example.com`. Searching for the substring `learn.example.com` inside a URL or using arbitrary prefix matching is not safe URI validation.

Use Keycloak's allowlist mechanism per the supported version, test actual behavior, and avoid replacing it with custom string checks in the application or proxy.

## 4. How Do Wildcards Expand Trust Scope?

Some versions/configurations support certain pattern forms; others may reject them. Do not assume every string containing `*` is valid or means the same thing across versions.

What must be evaluated is the scope of addresses the pattern actually permits. A configuration intent equivalent to "any path on the app" trusts both current routes and routes added later. A configuration intent equivalent to "any subdomain" can expand to preview environments, systems run by other teams, or subdomains no longer properly controlled.

| Configuration scope | Risk to evaluate |
|---|---|
| Single full callback | Small target set, easy to test and inventory |
| Multiple specific callbacks | Requires owner and lifecycle per entry |
| Any path under an app | May include redirect routes, user-generated content, or future features |
| Multiple subdomains | May include hosts across different trust boundaries or subdomain takeover risk |
| Any URI or any origin | Eliminates meaningful bounds on the client relationship |

If a pattern is unavoidable, know exactly how the pattern is implemented, document the rationale, test both allowed and forbidden cases, and plan to narrow the scope. Never pick a wildcard simply because the app's real callback is not yet known.

### Open Redirects at the Callback Remain Dangerous

Suppose Keycloak permits only the application's exact callback, yet the application accepts a `next` parameter and redirects the browser to any URL without validation. Keycloak-side boundaries do not fix that flaw.

The application must:

- Handle codes/tokens at the callback properly.
- Validate state, nonce, and PKCE per flow/library used.
- Restrict return targets internally using explicit rules.
- Never forward codes, tokens, or sensitive data to an unintended subsequent URL.

Similarly, do not let an otherwise valid intermediate endpoint forward the entire query string to another domain.

## 5. Web Origins Is CORS Configuration, Not a Callback Allowlist

A browser origin consists of scheme, hostname, and port. Path is not part of an origin.

For example:

```text
https://learn.example.com
```

is an origin, whereas:

```text
https://learn.example.com/oidc/callback
```

is a full URI and not a representation of an origin for the same purpose.

The following origins are distinct:

```text
https://learn.example.com
http://learn.example.com
https://learn.example.com:8443
https://admin.learn.example.com
```

### What Does CORS Do?

Browsers enforce CORS for cross-origin requests within that mechanism's scope. The server returns corresponding headers so the browser decides whether JavaScript can read the response and whether to execute the post-preflight request where applicable.

CORS is not a general caller authentication layer:

- Non-browser programs are not bound by browser CORS policies.
- CORS does not grant roles, scopes, or audiences.
- A request whose response JavaScript cannot read can still carry security impact depending on request type and endpoint.
- CORS does not replace CSRF protections in flows/applications.

Therefore, wide Web Origins must not be dismissed as "fine because tokens still need a secret," and narrow Web Origins are insufficient to protect an API that fails to check authorization.

### When Are Web Origins Needed?

If an application runs JavaScript in the browser and calls Keycloak endpoints that support CORS, the application's origin may need to be configured. For a backend making server-side token requests, Web Origins is not the way to authorize the backend to call the token endpoint.

Do not add origins merely because a server-side HTTP call failed. Check the real error: client authentication, grant, redirect URI, TLS, network, or browser CORS.

### Special Values and Origin Inference

Some Keycloak configurations support a special value to infer Web Origins from redirect URIs, often represented as `+`. Check the behavior of the running version.

If using inference, any change to redirect URIs also changes CORS scope. Do not treat it as a specific origin or a guarantee of narrow scope.

Wildcard values for Web Origins should be avoided in production when no clearly evaluated justification exists. How it interacts with credentials, headers, and endpoints also depends on browsers and configuration; do not assume a single `*` behaves identically and safely in all cases.

## 6. Root URL, Home URL, and Admin URL Need Inventorying

### Root URL

Root URL can serve as the base for certain relative addresses. If it changes across environments, URIs resolved from relative settings can also change.

Conceptual example:

```text
Root URL:       https://learn.example.com
Callback path:  /oidc/callback
Effective URI:  https://learn.example.com/oidc/callback
```

Verify how the running version resolves each relative field. Do not inspect only the raw UI value and ignore the effective URI after resolution.

For critical callbacks, full URLs make it easier for reviewers to see the trusted destination set. If an organization uses relative addresses or environment-templated configs, include a step verifying the final resolved output.

### Home URL

The client homepage URL should point to a page controlled and genuinely used by the organization. A valid Home URL does not prove Valid Redirect URIs or logout URIs are correct.

When an application is decommissioned or changes domains, update/remove this address along with related fields, avoiding leaving links to expired or transferred domains.

### Client Admin URL

This field relates to certain integration/administrative callback mechanisms for supporting clients. It is not where Keycloak's Admin Console URL goes.

Configure it only when the integration genuinely needs it and you understand the associated protocol. Because it can involve server-side requests, evaluate network targets, HTTPS, and domain control; never fill in arbitrary addresses supplied by untrusted parties.

A rarely used address can still become an outbound request path once an integration feature or library is enabled. Do not leave ownerless legacy values behind.

## 7. Logout Has Its Own Address Set

Login callbacks and post-logout destinations serve different points in the lifecycle. Depending on version/protocol, Keycloak supports configuring Valid Post Logout Redirect URIs and related options.

Example of a narrow target set:

```text
https://learn.example.com/signed-out
```

Do not assume every URL ever used for login or every path on the application must be permitted as a logout target.

Distinguish:

| Address | Who calls / navigates to it? | Purpose |
|---|---|---|
| Post logout redirect URI | Browser after logout flow | Return to an authorized page |
| Frontchannel logout URL | Browser per frontchannel logout mechanism | Notify or handle client-side logout |
| Backchannel logout URL | Server per backchannel logout mechanism | Receive protocol-level logout notifications |

Backchannel logout endpoints must validate notifications per protocol, signature, and relevant claims. A narrow URL alone does not replace validating message contents.

Never use an open redirect as the `signed-out` page. Even without an authorization code present, it can still enable confusion, phishing, or violate expectations about where users are sent.

## 8. Environment Separation and Application Boundaries

A production client should not accumulate a running list of every domain ever used in development:

```text
localhost
developer workstations
per-branch previews
staging
production
```

Each entry expands the set of places able to receive results for the same client. Less-protected environments can become attack paths into production's trust relationship.

Prefer clients/environments separated according to architecture and organizational requirements. Separating clients must also align with issuers, permissions, scopes, and data; merely renaming a client while sharing all credentials and domains does not achieve full isolation.

### Preview Deployments

If preview environments are needed, provisioning pipelines should create configurations matching those environments with a cleanup lifecycle. Do not handle all previews with a broad wildcard inside the production client.

When a preview is deleted, associated callbacks, origins, logout URLs, and credentials must be revoked per workflow. A domain disappearing from DNS does not cause Keycloak to delete the allowlist entry automatically.

### Multi-Tenant Domains

If each tenant has its own hostname, define who controls each domain, how ownership is verified, and how it is removed when a tenant ceases use. Do not let one tenant register callbacks for another tenant's domain or uncontrolled domains.

If multiple tenants share a client, analyze consequences for roles, scopes, sessions, and how compromising one destination affects remaining tenants. Separate clients per tenant or trust-boundary group is an option to evaluate, not a wildcard substituting for design.

## 9. Browser and Native Apps Require Appropriate Handling

### 9.1. Browser-Based Applications

A public client cannot protect a client secret by embedding it in JavaScript. Use an appropriate flow, typically with PKCE per design and support capabilities.

Redirect URIs and Web Origins still must remain narrow. PKCE is no reason to accept an uncontrolled callback or arbitrary origin.

If the architecture uses a backend handling OIDC and issuing a session to the browser, the frontend's origin and the backend's callback may differ. Do not copy both into every field out of habit; determine who calls which endpoint.

### 9.2. Native Applications

Native apps may use app links/universal links or platform URI schemes. Some flows use loopback redirects with runtime-selected ports per protocol requirements and server support.

These exceptions must be configured specifically for the right client type, paired with PKCE and appropriate constraints. Never turn a loopback exception into allowing arbitrary HTTP on the Internet or wildcard hostnames on production web clients.

With custom URI schemes, assess the risk of multiple apps registering the same scheme on a device. Keycloak-side allowlists are one part of the design, while platform callback handling and PKCE are other parts.

## 10. Example Target Configuration

A learning platform has a server-side web application at `learn.example.com`. The backend handles OIDC; browsers do not call Keycloak's token endpoint directly.

Design-level target configuration:

| Group | Value / intent |
|---|---|
| Client ID | `learning-web` |
| Client authentication | Appropriate for confidential client and chosen method |
| Root/Home URL | `https://learn.example.com` if needed |
| Valid Redirect URIs | `https://learn.example.com/oidc/callback` |
| Web Origins | Configure only origins genuinely needed for CORS interactions; do not add just because backend calls token endpoint |
| Post logout redirect | `https://learn.example.com/signed-out` |
| Logout notification endpoint | Enable/configure only when application implements the corresponding mechanism |
| Development addresses | Absent from production client |

A browser-running application at `https://practice.example.com` needs a separate client per chosen architecture, its own callback, and specific Web Origins when CORS interactions require them. Do not reuse the web backend's secret for that application.

The values above do not constitute a complete import file. Flows, PKCE, scopes, mappers, sessions, and permissions still must be configured for actual needs.

## 11. Workflow for Reviewing and Narrowing Existing Configurations

### Step 1: Inventory Effective Addresses

Collect relevant fields for the exact client, including relative addresses resolved against Root URL. Tag each entry with environment, owner, and justification.

Do not place client secrets or tokens in review documents. URLs can also disclose internal topology, so review documents still need appropriate access controls.

### Step 2: Identify Actual Traffic

Cross-check application configurations and logs sufficiently to know which callbacks/origins remain in use. An entry absent from a few hours of logs is not guaranteed unused, as some apps have low activity or rare recovery flows.

Conversely, "used in the past" is not a reason to retain a domain no longer under your control.

### Step 3: Build a Narrow Allowlist

Prefer full URLs, HTTPS for production web, and origins with exact scheme/host/port. Remove localhost, legacy domains, expired previews, and unowned entries.

When replacing a wildcard with multiple specific entries, identify the complete required set before switching to avoid unnecessary outages.

### Step 4: Test Actual Flows

Test fresh logins, refreshes if used, logout, account linking, and active callback paths. For CORS, use a browser or tool capable of clearly observing preflight/response headers; a server-side HTTP command does not fully simulate browser decisions.

### Step 5: Apply and Monitor

Deploy changes via change management and watch for redirect URI, CORS, callback, and logout errors. Keep a targeted remediation plan ready, avoiding rolling back by opening `*` across all address groups.

### Step 6: Maintain the Lifecycle

Add configuration checks when creating clients, changing domains, or retiring applications. Permissions to edit clients must also be restricted because anyone able to modify allowlists can alter where login results are sent.

## 12. Allowed and Forbidden Test Suite

A test table might start as follows:

| Scenario | Expected result |
|---|---|
| Exact registered production callback | Valid authorization flow proceeds |
| Callback with same hostname but path outside chosen set | Rejected per narrow policy |
| Hostname with deceptive suffix | Rejected |
| HTTP instead of HTTPS for production web callback | Rejected unless intentionally registered |
| Port outside chosen set | Rejected |
| Developer localhost callback using production client | Rejected |
| Allowed browser origin calling CORS-enabled endpoint | Receives proper CORS headers per config/protocol |
| Origin outside allowed set | Denied ability to read cross-origin response outside policy |
| Backend calling token endpoint with valid client auth | Does not depend on adding backend origin to Web Origins |
| Post-logout redirect outside allowlist | Not accepted as return destination |
| Valid callback with internal destination parameter | App allows only chosen internal destinations, no open redirect |
| Revoked preview domain | No longer accepted by production config |

When a case is rejected, identify the exact layer and reason. Network errors, wrong flows, or failed client authentication do not prove the redirect URI was checked properly.

### Do Not Rely Solely on HTTP Status Codes When Testing CORS

A response can return `200` yet the browser forbids JavaScript from reading it due to missing CORS headers. Conversely, an accepted preflight does not prove the caller holds a token or permission to perform the action.

Observe `Origin`, preflight if present, relevant response headers, and actual browser behavior. Never switch the server to arbitrary origins just to silence a console error message.

## 13. When Integration Errors Appear

### Keycloak Reports Invalid Redirect URI

Compare the `redirect_uri` the application actually sends against the effective allowlist. Check scheme, host, port, prefix, path, parameters, and URL encoding according to version/protocol behavior.

A misconfigured reverse proxy can cause the application to construct callbacks with an internal hostname or HTTP. Fix the source constructing the URL rather than widening the allowlist to trust wrong addresses.

### Browser Reports CORS Errors

Determine whether the request targets Keycloak or a business API. Keycloak's Web Origins does not configure CORS for your application's API.

Check the page's real origin, endpoint, method, and response/preflight. If the request arises from flawed architecture or credentials placed in the frontend, resolve that design before adding origins.

### Login Works but Logout Does Not Return

Check post-logout redirects, parameters, and logout flow conditions. Never add logout targets to login callbacks and assume every mechanism shares one allowlist.

### Only One Environment Works

Check client/realm/issuer, Root URL, proxy-generated callbacks, and environment-specific values. Do not share one broad address list to mask staging and production mixing configurations.

### Domain Changed Yet Traffic Still Hits the Old Domain

Review all URL fields, not just Valid Redirect URIs: Home URL, origins, logout endpoints, app configs, and related caches/links. Also check whether control over the old domain is still properly maintained.

## 14. SAML Scope Must Be Evaluated Separately

For SAML clients, ACS, bindings, recipients, audiences, and logout endpoints are protocol-specific concepts. Never copy an OIDC Redirect URIs or Web Origins list verbatim and assume SAML is properly restricted.

The general principle remains identifying the exact recipient, specific URL, domain control, signatures, and protocol constraints. A configuration allowing an overly broad destination still expands the trust domain even if the field names differ from OIDC.

## 15. Completion Criteria

A client with properly restricted addresses needs evidence that:

- Every redirect URI has a clear purpose, appropriate ownership/control, and has been tested.
- Web Origins contains only the scope genuinely needed for CORS and is not used in place of authentication or authorization.
- Root/Home/Admin URLs and logout URLs have been reviewed separately.
- Production does not accumulate development, preview, or unowned domains.
- Applications do not turn valid callbacks into open redirects.
- Essential flows still work after narrowing the allowlist.
- Deceptive URLs, wrong schemes/ports/paths, and out-of-scope targets are handled properly.
- Permissions to modify clients and address-revocation lifecycles are managed.

Restricting client addresses limits where a trust relationship can lead. A sound configuration makes each permitted target specific, owned, and verifiable through system behavior.
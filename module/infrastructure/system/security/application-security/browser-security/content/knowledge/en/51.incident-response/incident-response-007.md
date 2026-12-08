# Client containment

Client containment is the set of emergency actions aimed at limiting an incident's impact on the browser, active sessions, and code running on the user's side. In a web application, clients may retain session cookies, access tokens, in-memory data, Cache Storage, service workers, and previously downloaded JavaScript bundles. When XSS, dependency compromise, token leaks, or malicious frontend code occurs, these client states can sustain ongoing risk even after the server has been patched.

The goal of containment is to stop clients from continuing dangerous behavior, reduce privileges of affected sessions, prevent loading further malicious code, and retain necessary evidence for investigation. Blocking must be enforced by mechanisms the organization controls—especially servers, gateways, and device management platforms. JavaScript executing inside a user's browser can be modified or bypassed, so a frontend "disable" button can never be the sole containment control.

Within the web application security module, client containment connects to boundaries involving the browser, origin, cookies, CSP, Trusted Types, service workers, and security headers. This lesson explains how to select measures by incident type, isolate sessions and features, handle stale caches/clients, coordinate with users, and verify that dangerous behavior has stopped.

## Objectives

After this lesson, you will be able to:

- Identify clients, sessions, and frontend resources that may remain impacted after an incident.
- Choose containment measures suited to XSS, token leaks, dependency compromises, or anomalous cross-origin behavior.
- Revoke sessions and tokens on the server while restricting access for affected clients.
- Disable features or dangerous code-loading paths using feature flags, gateways, and deployment configurations.
- Handle service workers, Cache Storage, CDN caches, and stale bundles in a controlled manner.
- Preserve evidence, notify users, and verify containment effectiveness.
- Plan recovery once the root cause has been remediated.

## Client containment in the incident response lifecycle

Containment is the phase that limits damage while engineering teams investigate and prepare permanent remediation. You do not need to wait until every root cause is known before acting if credible evidence shows malicious code running or sessions being abused. However, blocking severity must stay proportionate to impact and carry explicit accountability.

```mermaid
flowchart TD
    A[Detect client-side incident] --> B[Assess scope and confidence]
    B --> C{Ongoing risk?}
    C -->|Yes| D[Select containment measures]
    C -->|Unclear| E[Preserve evidence and increase monitoring]
    D --> F[Revoke sessions/tokens and access privileges]
    D --> G[Disable dangerous feature or code source]
    D --> H[Handle service workers, caches, and assets]
    F --> I[Verify dangerous requests are blocked]
    G --> I
    H --> I
    E --> I
    I --> J[Monitor, remediate root cause, and recover]
```

A strong containment plan answers four questions: which clients may be impacted, which privileges require revocation, which code or features must stop being served, and how risk reduction will be confirmed. Record timestamps, decision makers, applied scope, and rollback conditions for every action.

## Identifying the affected client surface

Before selecting actions, identify which components can sustain the incident:

| Component | Risk example | Questions to verify |
|---|---|---|
| Session cookie | Attacker continues using a stolen session | Can the session be revoked immediately on the server? |
| Access/refresh token | Token read via XSS or written to logs | How long does the token remain valid and does a revocation mechanism exist? |
| JavaScript bundle | Clients keep executing buggy or injected code | Which assets contain the code and which URLs/versions are distributed? |
| Service worker | Old worker keeps controlling pages and serving cached assets | What are the worker scope, version, and activation state? |
| Cache Storage | Stale HTML/API responses or assets still used | Which caches are app-managed and safe to delete? |
| CDN/browser cache | Clients re-fetch old assets from cache | How are cache keys, TTLs, and invalidation configured? |
| Third-party script | External SDK or script keeps running in the app origin | Which hosts serve the script and can the integration be disabled? |
| Feature/route | Exploitable functionality remains open | Can it be disabled at the server or via feature flags? |
| Browser extension/device | Malicious extension or compromised device | Is an endpoint management platform available to isolate it? |

Classify clients by exposed data and privileges: standard users, administrators, support staff, tenants, browser families, bundle versions, and code-load time windows. Do not collect excessive fingerprints or log raw session identifiers just to determine scope. Prefer request IDs, pseudonymous session identifiers, and organization-approved inventory data.

## Choosing the containment level

Not every incident requires shutting down the entire application. Choose the narrowest scope that still halts dangerous behavior, while expanding immediately if impact boundaries cannot be established.

| Level | Measure | When appropriate |
|---|---|---|
| Enhanced monitoring | Increase decision logging, rate limits, and alerts | Unconfirmed signals or low impact requiring more evidence |
| Feature restriction | Disable specific routes, buttons, APIs, or integrations | A clearly bounded feature or processing flow is impacted |
| Session revocation | Revoke related sessions, refresh tokens, or credentials | Risk of session/token exposure or unauthorized usage |
| Tenant/client group isolation | Deny access by tenant, user, or client group | Scope is well-defined and safely distinguishable |
| Block code source | Remove compromised scripts, packages, CDN paths, or assets | A specific code source is serving malicious content |
| Pause application/flow | Place routes or the entire application into maintenance mode | Impact cannot be stopped through narrower measures |

Document why the level was chosen, residual risks, and reopening conditions. If sensitive data faces ongoing unauthorized access, prioritize cutting off access before optimizing user experience.

## Revoking sessions and tokens on the server

If clients may have exposed session cookies or tokens, the most effective measure is usually server-side privilege revocation. Deleting cookies via JavaScript cannot remove `HttpOnly` cookies and does not invalidate stolen copies.

### Session cookies

For server-managed sessions, mark sessions revoked or delete corresponding session records. If an incident affects many sessions, revoke by user, tenant, session cohort, or creation timestamp window. For privileged accounts, consider requiring fresh login and step-up authentication post-revocation.

Responses may instruct browsers to clear cookies via `Set-Cookie` using matching name, domain, and path, though this only cleans browser-side state. The decisive control remains the server rejecting revoked sessions.

```http
HTTP/1.1 401 Unauthorized
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store
```

The header above illustrates deleting a `__Host-` prefixed cookie; name, attributes, and domain/path must match the actual cookie. A single template header cannot serve all cookies. With `__Host-`, cookies require `Secure`, `Path=/`, and no `Domain` attribute.

### Access tokens and refresh tokens

Revoke refresh tokens or token families to stop minting new tokens. If access tokens are self-contained JWTs and APIs do not check revocation status, tokens may remain accepted until expiration. Operational options include:

- Short access token lifetimes to bound the risk window.
- Token introspection or denylist/version checks at API gateways/servers.
- Revoking token families and forcing re-authentication for fresh refreshes.
- Rotating signing keys only when key exposure scope requires it and system-wide impact is assessed.

Do not reflexively rotate signing keys or globally revoke all tokens if only a single session is impacted. That action can disrupt multiple services. Record token type, issuer, audience, and revocation scope using safe metadata; never insert raw tokens into incident logs.

### Post-revocation verification

Verify that:

1. Requests using old sessions/tokens are rejected by the server.
2. Revoked refresh tokens cannot obtain new access tokens.
3. Clients are prompted to sign in again or receive an appropriate state.
4. Out-of-scope sessions keep working if permitted by policy.
5. Logs record revocation decisions without containing credentials.

If APIs still accept old access tokens because verification mechanisms lack revocation support, explicitly document the remaining validity window and apply compensating controls such as denylists, reduced TTLs, or blocking sensitive routes.

## Disabling features and restricting privileges from the server

Feature flags disable an affected feature without waiting for a new frontend build. However, flags carry security value only when the backend also enforces the state. Hiding buttons or removing routes from the UI does not stop users from calling APIs directly.

Common actions:

- Disable vulnerable endpoints or state-mutating operations.
- Reject requests to specific routes at the gateway or middleware.
- Disable compromised third-party script, widget, or SDK integrations.
- Block uploads or content previews capable of triggering XSS.
- Restrict administrative privileges and enforce re-authentication for sensitive actions.
- Disable callback or postMessage flows identified as unsafe.

Example server-side logic:

```js
async function updateAccountEmail(req, res, next) {
  if (featureFlags.disableEmailChange) {
    return res.status(503).json({
      code: "FEATURE_TEMPORARILY_UNAVAILABLE",
      message: "This feature is temporarily unavailable."
    });
  }

  // Proceed with authentication, CSRF validation, authorization, and input validation.
  return performEmailChange(req, res, next);
}
```

This example only illustrates where to check the flag. In real applications, flags must be read from access-controlled, audited, and safely updated configurations. Never let clients pass parameters like `?disableSecurity=true` to determine protection state.

When disabling features, user messages should explain the temporary action and support contact paths. Never return stack traces, internal system names, or exploitation details.

## Blocking or replacing affected frontend code

If a bundle or third-party script is compromised, prevent browsers from loading more of that content. Identify the exact URL, version, hash, CDN host, and pages embedding the resource.

Possible measures include:

- Removing the script from HTML/templates and loader configurations.
- Blocking hosts/paths via CSP `script-src`, `worker-src`, or appropriate directives.
- Updating assets to verified builds and releasing new bundles.
- Revoking or rotating keys and credentials accessible to the third-party script.
- Disabling tag managers or widgets from the vendor's administrative console.
- Auditing source maps, dynamic imports, and workers to ensure no stale code-loading paths remain.

CSP helps block loading or executing certain code sources, but it is not a session revocation tool. If a malicious script already ran, it may have read data or sent requests before the new policy took effect. Investigate whether tokens, form inputs, and user info were exposed.

Never add `unsafe-inline`, `unsafe-eval`, or wildcard hosts to CSP as a quick fix for post-containment breakages. Policy changes must be tested on affected routes and monitored via reports prior to broad rollout.

## Handling service workers and Cache Storage

Service workers can keep controlling open pages and serving content from Cache Storage. When a worker or asset is compromised, merely deploying a new bundle to the server may fail to deliver clean code to all clients.

### Deploying a replacement service worker

A new worker can be deployed to replace the old worker through the install and activation lifecycle. Define scope, worker file, update strategy, and activation conditions. Never assume browsers immediately switch every open tab to the new worker; controlled pages may keep using the old worker until the appropriate lifecycle completes.

A workflow may include:

1. Verify the clean worker artifact and accurate scope configuration.
2. Release the new worker with a fresh version/cache namespace.
3. Verify updates are detected on target browsers.
4. When the new worker activates, delete app-managed caches identified as unsafe.
5. Navigate or prompt clients to reload at appropriate moments.
6. Monitor the ratio of clients still running the old worker and asset load errors.

Example deleting application-owned namespaced caches inside the new service worker:

```js
const ACTIVE_CACHE_PREFIX = "browser-security-app-";
const CURRENT_CACHE = "browser-security-app-v8";

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(
      names
        .filter((name) => name.startsWith(ACTIVE_CACHE_PREFIX) && name !== CURRENT_CACHE)
        .map((name) => caches.delete(name))
    );

    await self.clients.claim();
  })());
});
```

This snippet deletes only caches within the namespace owned by the application. Never delete every cache in the origin because other apps or features may rely on them. `clients.claim()` lets the active worker take control of matching clients within scope; it does not guarantee every tab reloaded fresh application code. Test the update flow on real browsers.

### Cache clearing limitations

A web application cannot arbitrarily clear the browser's entire HTTP cache or another origin's data. It can:

- Clear Cache Storage managed by the application's service worker.
- Change asset URLs/versions so clients fetch new bundles.
- Invalidate CDN/reverse proxy caches per vendor procedures.
- Return appropriate cache headers for HTML, manifests, and sensitive responses.
- Instruct users to reload pages or re-login when needed.

Never deploy `Clear-Site-Data` broadly without assessing its impact. Scope varies by directive: `storage` and `cache` apply to origin data, whereas `cookies` can delete cookies belonging to the registrable domain and its subdomains. Consequently, clearing cookies can log users out of multiple apps sharing the root domain. Choose narrow directives, verify behavior across target browsers, and test beforehand.

## Containment by incident type

### Actively exploited XSS

When exploitable stored/reflected/DOM XSS is discovered:

1. Disable or restrict the route/feature containing the dangerous sink.
2. Block payloads or malicious data on the server per business rules; do not merely hide content on the frontend.
3. Fix output encoding, sanitizers, or DOM sinks; deploy appropriate CSP/Trusted Types as supplemental defenses.
4. Identify sessions that visited affected pages during the suspected timeframe.
5. Revoke sessions/tokens if scripts could have accessed or used them.
6. Audit anomalous request behavior, email changes, added credentials, or actions taken on users' behalf.
7. Deploy clean assets, handle service workers/caches, and require clients to update.

Never assume XSS impacts only users viewing the page at detection time. Stored XSS can keep triggering for users opening affected records later. Remediate stored data and associated rendering paths.

### Exposed tokens or sessions

Identify credential type, exposure window, issuer, audience, and accepting APIs. Revoke within proper scope, block refreshes, require re-authentication, and monitor usage of old tokens. If tokens appeared in URLs, logs, analytics, or browser storage, fix both the emission source and collection pipelines to prevent recurring leaks.

If credentials were transmitted to third parties, assess what data those credentials can access. Removing tokens from UI displays does not invalidate external copies.

### Compromised dependencies or third-party scripts

Cut off the code distribution source, strip affected versions from bundles/CDNs, verify clean packages, and rebuild in a trusted environment. Audit install scripts, pipelines, registry tokens, and vendor permissions. If the script ran inside the primary origin, evaluate sessions/tokens and readable data.

If the exact impacted script cannot be pinned down, pause dependent integrations or routes. Never simply swap one CDN URL for another unverified URL.

### Misconfigured origin or CORS

Tighten allowlists to exact origins, stop arbitrary `Origin` reflection, and disable credentials unless needed. Inspect routes returning session-authenticated data, preflights, and response caches. If an unfamiliar origin could read responses, investigate potentially leaked data scope and revoke sessions where appropriate.

Do not treat a CORS denial as proof a request never reached the server. For simple requests or side-effecting operations, verify backend data state.

### Compromised browser extensions or devices

Web applications cannot uninstall an extension or isolate a user's device using JavaScript alone. For organization-managed devices, coordinate with endpoint management/IT to disable extensions, isolate devices, or revoke certificates/credentials per workflow. For external users, provide support guidance and revoke server-side sessions. Never tell users to install a new unverified extension to "clean" their browser.

## Communicating with and assisting users

Containment notices should be clear, accurately scoped, and omit details useful for reproducing attacks. Typical points to cover:

- Which features are temporarily unavailable.
- Whether users must reload pages, sign in again, or complete verification.
- How to contact support through official channels.
- What users should check, such as reviewing recent account activity.
- Next update timing if disruption persists.

Never send login links through unverified channels or ask users for passwords, OTPs, cookies, or tokens via support. If re-authentication is needed, direct users to the official login page within the verified origin.

For internal apps, coordinate with helpdesk to prepare instructions for users experiencing logouts or cache resets. For public apps, consider status pages and in-app banners. Communicate only confirmed scope; never claim data was unaffected before investigation finishes.

## Preserving evidence during containment

Containment alters client and server state. Prior to or alongside actions, save essential evidence without delaying urgent blocking measures:

- Timestamps, request IDs, routes, methods, and server decisions.
- Bundle versions, artifact hashes, script URLs, and service worker versions.
- Filtered CSP violations, browser errors, and telemetry events.
- Configuration changes to feature flags, CORS, CSP, gateways, and caches.
- Lists of revoked sessions/tokens recorded as safe identifiers.
- Client/tenant scope and post-action verification results.

Never store tokens, cookies, passwords, OTPs, or full form submissions in tickets. When forensic samples are needed from managed devices, follow approved forensic workflows and access controls. Never ask users to submit full browser profiles or personal data beyond necessity.

Record before-and-after timestamps for each change to reconstruct timelines. Store old and new configs in controlled repositories alongside actor and rationale. If deleting assets or caches, save hashes and metadata beforehand to aid investigation.

## Verifying containment effectiveness

Do not end containment simply because the UI shows an error banner or one request returns `403`. Verify from multiple angles:

| Check | Expected evidence |
|---|---|
| Old sessions | Requests using revoked sessions rejected by server |
| Old tokens | Refreshes rejected; old access tokens lose privileges or expire as planned |
| Disabled APIs | Direct endpoint calls also rejected at server/gateway |
| Removed scripts | New HTML/bundles no longer reference compromised code sources |
| New CSP | Response headers carry intended policy on relevant routes; violations monitored |
| Service worker | Clients receive new worker; old app-owned cache namespaces cleaned |
| CDN/caches | Fresh requests receive clean assets matching verified versions/hashes |
| Business data | No further unauthorized mutations after containment timestamp |
| Legitimate integrations | SSO, payments, and unrelated flows continue working as designed |
| Telemetry | Events record decisions accurately without leaking secrets |

Test both new clients and previously open clients. Check supported browser engines, active tabs, tabs reopened after offline periods, and devices returning after extended absence. Some clients may retain stale assets or not receive the new worker right away.

## Recovering after containment

Containment is temporary. Re-enable features only once the root cause is fixed and test evidence satisfies requirements.

Before recovery:

1. Confirm the vulnerability or malicious code source is eliminated.
2. Complete code/config reviews and relevant security testing.
3. Verify clean state across sessions/tokens, caches, service workers, and bundles.
4. Roll out via canary or a limited user cohort first.
5. Monitor errors, CSP reports, rejected requests, and recurrence indicators.
6. Gradually reopen features per plan; keep rapid rollback ready.
7. Update runbooks, baselines, and support documentation.

If safe recovery cannot occur within the expected timeframe, maintain restricted state and inform users clearly. Do not silence alerts or close the incident merely because anomalous traffic dropped after blocking.

## Sample runbook: XSS in an account route

Scenario: monitoring detects a stored XSS payload in a profile field. When users open the profile page, the script runs inside the primary origin and can send requests using current session privileges.

| Time | Action | Owner | Verification |
|---|---|---|---|
| T0 | Open incident, save request IDs, and identify affected routes/data | Incident lead | Initial timeline and preliminary scope established |
| T0 + few minutes | Disable the affected route or field rendering on the server | Application team | Direct requests also blocked |
| Concurrently | Audit accessible sessions/tokens; revoke sessions within appropriate scope | Identity team | Old credentials rejected |
| Next | Fix encoding/sanitizer, test payload, and deploy clean bundle | Frontend team | Payload renders as text without executing |
| Next | Update CSP/Trusted Types if appropriate; release new service worker/cache version | Platform team | Clients receive clean assets |
| Post-deploy | Check requests, CSP reports, sessions, and profile states | SOC/Application team | No ongoing unauthorized behavior |
| Recovery | Reopen route via canary after review | Incident lead | Stable monitoring and rollback ready |

Timelines are illustrative only. In a real incident, prioritize by impact severity, exploitability, and organizational response procedures. Never wait for every team to assemble before executing pre-approved blocking measures.

## Practice exercise

In a lab environment, build a simulated application with session cookies, a route displaying user data, and a versioned cache-managing service worker. Use dummy data, never real accounts.

Run a simulated XSS scenario:

1. Record initial route, bundle version, service worker version, and session state.
2. Simulate detecting data capable of triggering XSS; disable the rendering route on the server using a feature flag.
3. Revoke the test session and verify requests carrying the old cookie are rejected.
4. Deploy a fix rendering data via safe DOM APIs and verify payloads do not execute.
5. Release a new service worker version and delete only caches within the application-owned namespace.
6. Reload the page in both a new client and a previously opened client; confirm new assets are active.
7. Monitor logs, CSP reports, and business state to verify no unauthorized requests remain.
8. Restore the route via canary and drill a rollback.

Complete a report covering client scope, containment decisions, pseudonymized revoked sessions/tokens, altered assets/caches, verification evidence, and recovery conditions. Note residual limitations, such as self-contained access tokens that cannot be revoked instantly or offline clients not yet updated.

## Key takeaways

- Client containment limits impact on browsers, sessions, frontend code, and existing caches.
- Session/token revocation must be enforced on the server; deleting cookies in JavaScript does not invalidate stolen copies.
- Feature flags provide security only when backends or gateways also enforce the state.
- CSP and Trusted Types are defense layers; they do not replace data investigations or credential revocation after XSS.
- Service workers and Cache Storage must follow lifecycle updates; apps cannot arbitrarily wipe the entire browser cache.
- Preserve evidence without storing unnecessary tokens, cookies, passwords, or personal data.
- Verify with live requests, business state, and both old/new clients before ending containment.
- Recover only once the root cause is resolved, tests pass, and rollback capability is in place.

# Case study: Misconfigured OAuth Redirect URI

A web application uses single sign-on (SSO) via OAuth 2.0 and OpenID Connect (OIDC). After the operations team changes the domain, users begin encountering `invalid_redirect_uri` errors. To restore login quickly, the team configures the IdP to permit callbacks using a wildcard across all subdomains. An old preview subdomain still points to a decommissioned hosting service, and an attacker can re-register that service.

Because the application is a public client, PKCE is not yet enforced, and the IdP accepts wildcard callbacks, an attacker can route a victim's browser through a legitimate login flow and receive the authorization code at a subdomain under the attacker's control. The code can be exchanged for tokens if no additional binding mechanism exists. This incident stems from an overly broad trusted redirect URI combined with unsafe subdomain lifecycle management and client configuration.

This case study analyzes the timeline, broken trust boundaries, root causes, remediation, and required tests to prevent recurrence. The focus is redirect validation in OIDC/OAuth, protecting authorization codes, and handling browser redirects.

## 1. System context

The Portal application serves customers at `https://portal.example.test`. The IdP runs at `https://id.example.test`. Portal is an SPA public client that calls a dedicated API to read profiles and orders.

Prior to the domain migration, the registered callback was:

```text
https://portal-old.example.test/oidc/callback
```

After switching to the new domain, the team updated the frontend and DNS but missed updating the redirect URI configuration in the IdP. Logging-in users hit an `invalid_redirect_uri` error page because authorization requests sent the new `redirect_uri` which was not yet on the allowlist.

As a hotfix, the client configuration was changed to:

```text
https://*.example.test/oidc/callback
```

This rule permitted any subdomain matching the pattern. Meanwhile, `preview-legacy.example.test` was an old hostname with a CNAME pointing to a hosting service whose project had been deleted. An external party could re-claim that project and control content served on that hostname.

Key characteristics of the system at the time of the incident:

| Component | State before fix |
|---|---|
| Client type | SPA public client |
| OAuth flow | Authorization Code |
| PKCE | Not enforced at IdP/client |
| Redirect URI | Wildcard across all subdomains |
| Old subdomain | DNS still pointed to hosting service with deleted project |
| State | Sent in authorization request, but valid callback was only checked in Portal |
| ID token | Processed in Portal after callback |
| Token storage | Access token held in JavaScript runtime |

OAuth Authorization Code is the right choice for SPAs when paired with PKCE. However, selecting the code flow alone is not enough; redirect URIs must be strictly bound and public clients must require PKCE.

## 2. Incident timeline and mechanics

### 2.1. Timeline

| Time | Event | Impact |
|---|---|---|
| T-30 days | Portal begins migrating to new domain | Old callback remains in IdP |
| T-1 day | DNS and frontend updated | Authorization requests use new callback |
| T+0 | Users receive `invalid_redirect_uri` | Login flow disrupted |
| T+15 mins | Operations adds wildcard callback to restore service | IdP begins trusting every pattern-matching subdomain |
| T+2 days | Old preview subdomain found to be hijackable | Callback exists outside Portal's control |
| T+2 days | Security reproduces IdP sending authorization codes to untrusted subdomain | Confirms code exposure risk |
| T+2 days | Wildcard removed, exact callback registered, and PKCE S256 enforced | Invalid redirect URIs rejected; PKCE adds protection for legitimate transaction codes |
| T+3 days | Audited all callbacks, DNS, and authentication logs | Verified new configuration and checked for signs of abuse |

### 2.2. Normal login flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant I as Identity Provider
    participant A as Resource API
    B->>B: SPA generates state, nonce, and PKCE verifier
    B->>I: Authorization request + redirect_uri + challenge
    I->>B: Login and authenticate user
    I->>B: Redirect to callback with code + state
    B->>B: SPA verifies state and retrieves verifier
    B->>I: Token request + code_verifier
    I->>B: ID token and access token
    B->>B: OIDC library verifies ID token
    B->>A: Call API with access token
    A->>A: Verify access token and permissions
```

Crucially, the authorization code is transmitted via the browser to `redirect_uri`. Therefore, the IdP must be certain the callback is an endpoint explicitly registered for that client. Browsers do not inherently know which subdomains belong under organizational control; determining trusted endpoints rests on the authorization server's configuration and validation.

### 2.3. Exploited flow

The attacker controls `preview-legacy.example.test` after reclaiming the old hosting project. Because the IdP accepts wildcards, authorization requests can specify a callback on this hostname.

```mermaid
sequenceDiagram
    participant X as Attacker
    participant B as Victim Browser
    participant I as Identity Provider
    participant S as Hijacked Subdomain
    X->>X: Generate own state and (if using PKCE) verifier/challenge
    X->>B: Send authorization request link for Portal client
    B->>I: Authorization request with redirect_uri on preview subdomain
    I->>B: User logs in successfully
    I->>B: Redirect to preview-legacy.example.test with code
    B->>S: GET callback?code=...&state=...
    S->>X: Attacker captures authorization code
    X->>I: Exchange code using own verifier (if request used PKCE)
    I->>X: Tokens if all other conditions are satisfied
```

This flow illustrates a simulated environment. At the time of the incident, the client did not enforce PKCE, so codes could be exchanged without a verifier. Even if the IdP required PKCE, an attacker could generate their own challenge for an authorization request they initiated; thus, a wildcard callback still routes codes to an untrusted endpoint. The deciding factor is that the IdP accepted an invalid redirect URI for the client.

### 2.4. Why state did not stop the incident

`state` is generated by Portal to bind callbacks to login transactions initiated by Portal. However, the authorization response was delivered to the attacker's hostname, where Portal does not run and performs no `state` verification. The attacker received the code before Portal's legitimate callback ever had a chance to validate the transaction.

`state` protects callbacks when responses return to the rightful RP and the RP checks the value. `state` cannot fix an invalid redirect URI accepted by the authorization server.

### 2.5. Why PKCE cannot rescue an invalid redirect URI

PKCE S256 protects an authorization code when an attacker intercepts the code of a transaction initiated by a legitimate client without knowing that transaction's `code_verifier`. However, in this case study, the attacker can craft the authorization request themselves, pick their own `code_verifier`, compute `code_challenge`, and set `redirect_uri` to an attacker-controlled subdomain.

When the victim opens the link and logs in at the IdP, the authorization code is issued for the Portal client yet returned to the attacker's callback. Since the attacker generated the verifier matching the request's challenge, they can exchange the code if the IdP allows public clients to use that flow. `state` and `nonce` in that request were also created by the attacker; Portal's callback is never invoked, leaving Portal no opportunity to check `state` for that transaction.

Therefore, PKCE is mandatory and vital for public clients, but it does not replace exact redirect URI validation. In an attacker-initiated authorization request scenario, PKCE alone does not stop codes from being issued to an unauthorized callback. The fundamental control remains that the authorization server must accept only redirect URIs strictly registered for that client, while the application validates `state`/`nonce` on the legitimate callback.

PKCE still protects a different scenario: if an attacker merely intercepts an authorization code from a Portal-initiated transaction, they cannot exchange it without Portal's verifier. Distinguish these two scenarios when assessing impact.

## 3. Root cause analysis

The incident did not stem from a single mistake. The following conditions combined to form the attack path.

| Cause | Evidence in scenario | Consequence |
|---|---|---|
| Wildcard redirect URI | IdP accepted `https://*.example.test/oidc/callback` | Unintended subdomains treated as valid callbacks |
| Unmanaged subdomain | DNS retained CNAME to hosting service with deleted project | Outsiders could claim a hostname under the org domain |
| PKCE not enforced | Public client omitted or IdP did not require verifier | Intercepted authorization codes could be exchanged for tokens |
| Unreviewed hotfix | Wildcard added to fix login outage | Expanded trust scope without threat model review |
| Missing redirect inventory | No per-client/per-environment callback list | Legacy callbacks and preview hostnames went unnoticed |
| Happy-path-only testing | Tested only successful login on primary domain | Missed IdP accepting redirects outside exact allowlist |

### 3.1. Configuration flaws vs. application flaws

Distinguish two redirect layers:

1. **OAuth `redirect_uri`:** URL the authorization server uses to return authorization responses to the client. The authorization server must validate this URL against the exact list registered for that client.
2. **Post-login return URL:** application path used to send the user to a destination page after callback processing completes. The application must control this value independently without letting arbitrary URLs dictate `Location`.

A system can configure OAuth `redirect_uri` accurately yet still contain an open redirect in the application. Conversely, an application may lack open redirects while the IdP accepts wildcard callbacks, still exposing authorization codes to untrusted endpoints.

### 3.2. Why simple string checks are insufficient

Checks like `startsWith("https://portal.example.test")`, `endsWith("example.test")`, or substring domain searches can all fail due to userinfo syntax, lookalike hostnames, ports, schemes, path normalization, or URL encoding.

Examples of URLs that look similar yet are not the same origin:

```text
https://portal.example.test.attacker.example/oidc/callback
https://portal.example.test@attacker.example/oidc/callback
http://portal.example.test/oidc/callback
https://portal.example.test:8443/oidc/callback
```

For web clients, the safe practice is registering and exact-matching the configured redirect URI across scheme, host, port, path, and protocol-permitted components. Never use wildcards for ordinary web callbacks. Exceptions with dedicated rules, such as loopback redirect URIs for native apps, must never be misapplied to SPAs or web servers.

## 4. Impact on users and systems

If an authorization code is stolen and exchanged for tokens, the attacker can assume the victim's identity or access rights granted for that client, scope, audience, and IdP policy. Specific impact depends on token lifetimes, scopes, API authorization, and session revocation capabilities.

Risks include:

- Session hijacking or data access within access token scopes.
- Profile exposure if scopes like `openid profile email` are granted and permitted by tokens/userinfo.
- API access if access tokens carry matching audiences and scopes.
- Login CSRF or account confusion if the app fails to bind transactions to browser sessions.
- Phishing when users are redirected to hostnames appearing to belong to the organization's domain.
- Code exposure in browser history, proxy logs, access logs, or analytics if callbacks are mishandled.

Do not conclude every exposed code leads to full account takeover. For confidential clients, client authentication can stop third parties from exchanging codes; for public clients, PKCE is an important binding control. Nevertheless, delivering authorization responses to untrusted origins remains a security breach requiring remediation.

## 5. Immediate containment during the incident

The response team must close the attack path first before refining callback governance.

### 5.1. Narrow redirect URIs at the IdP

Remove wildcards and register the exact production callback:

```text
https://portal.example.test/oidc/callback
```

If staging exists, register the staging callback separately on its appropriate client or tenant:

```text
https://portal-staging.example.test/oidc/callback
```

Never share a single wildcard across production, staging, preview, and developer environments. Each environment should use separate managed client IDs and redirect URIs whenever possible.

### 5.2. Enforce PKCE S256

For SPA/public clients, require Authorization Code + PKCE with `code_challenge_method=S256`. Reject flows lacking PKCE for these clients. `code_verifier` must be generated randomly per transaction and kept scoped to the initiating client session; never log verifiers or place them in URLs.

PKCE does not replace `state`, `nonce`, or redirect URI validation. All three must be validated independently.

### 5.3. Remediate legacy subdomains

- Remove unneeded DNS records/CNAMEs.
- Inventory all subdomains and linked hosting services.
- Purge unused callbacks, redirects, CORS allowlists, and certificate mappings.
- Monitor Certificate Transparency, DNS changes, and domain ownership per org policy.
- Assign owners to every subdomain and enforce decommissioning workflows that delete hosting services before or alongside DNS records.

Deleting DNS alone is not always sufficient if another service can still be claimed via the old hostname. Verify provider state and ownership before closing the finding.

### 5.4. Audit potentially affected tokens and sessions

Review authorization logs, token endpoint logs, callback access logs, and anomalous login events during the window the wildcard was active. Never search or report by printing or copying raw tokens. Use client IDs, redirect URIs, timestamps, request IDs, and sanitized fingerprints.

If evidence indicates code/token exposure or abuse cannot be ruled out:

1. Disable the client configuration or wildcard callback immediately.
2. Rotate client credentials if the client holds a secret and compromise is suspected.
3. Revoke related refresh tokens/sessions per IdP capabilities.
4. Force re-authentication for affected cohorts if risk assessment warrants.
5. Audit API logs for unexpected access.
6. Communicate per incident response policy and store evidence stripped of tokens/PII.

Authorization codes are typically short-lived and single-use, yet never simply wait for codes to expire if refresh tokens or sessions may already have been minted.

## 6. Secure redirect design

### 6.1. Exact redirect URI allowlist

The authorization server must store registered redirect URIs per client. Upon receiving an authorization request, the server exact-matches the URI per protocol rules and rejects mismatches. Never auto-normalize or rewrite URLs in ways that shift trusted destinations.

Authorization server pseudocode:

```javascript
const registeredRedirectUris = new Set([
  "https://portal.example.test/oidc/callback"
]);

function validateRedirectUri(client, redirectUri) {
  const allowed = new Set(client.registeredRedirectUris);

  if (typeof redirectUri !== "string" || !allowed.has(redirectUri)) {
    throw new Error("invalid_redirect_uri");
  }

  return redirectUri;
}
```

This snippet illustrates exact matching at the authorization server; production systems should use vetted authorization servers rather than hand-rolling OAuth protocols. URI lists must be governed per client, environment, and owner.

### 6.2. Avoid arbitrary post-callback redirects

Callbacks must validate the authorization response before navigating the user. Never read `returnUrl`, `next`, `continue`, or `redirect` from query strings and pass them straight into `Location`.

Unsafe example:

```javascript
app.get("/oidc/callback", async (req, res) => {
  // Wrong: external URLs can receive code/state before RP validation.
  res.redirect(req.query.returnUrl);
});
```

Safer example using an allowlisted route key stored in the server-side transaction:

```javascript
const returnRoutes = {
  dashboard: "/dashboard",
  orders: "/orders",
  profile: "/profile"
};

app.get("/oidc/callback", async (req, res, next) => {
  try {
    const transaction = await loadPendingLogin(req);
    if (!transaction) return res.status(400).send("Invalid login transaction");

    if (typeof req.query.state !== "string" ||
        !constantTimeEqual(req.query.state, transaction.state)) {
      return res.status(400).send("Invalid state");
    }

    if (typeof req.query.code !== "string") {
      return res.status(400).send("Missing authorization code");
    }

    const tokens = await exchangeCode({
      code: req.query.code,
      redirectUri: "https://portal.example.test/oidc/callback",
      codeVerifier: transaction.codeVerifier
    });

    const identity = await validateIdToken(tokens.id_token, {
      issuer: transaction.issuer,
      audience: transaction.clientId,
      nonce: transaction.nonce
    });

    await createRotatedApplicationSession(req, res, identity, tokens);
    await consumePendingLogin(transaction.id);

    const destination = returnRoutes[transaction.returnRoute] ?? "/";
    res.set("Cache-Control", "no-store");
    res.set("Referrer-Policy", "no-referrer");
    return res.redirect(303, destination);
  } catch (error) {
    return next(error);
  }
});
```

This is server/BFF callback pseudocode illustrating validation order. In a pure SPA, code exchange may happen in the browser with PKCE; in that case, the verifier remains scoped to the client transaction and the callback must still validate `state`/`nonce` before accepting results. `exchangeCode` and `validateIdToken` must use vetted OIDC libraries with proper error handling and full claim checks. For OIDC response mode `form_post`, the callback uses POST and requires matching routes/middleware. Never implement JWT signature verification manually.

### 6.3. Keep callbacks clean and avoid leaking codes

Authorization codes can appear in callback query strings when using response mode `query`. Callbacks should:

- Validate `state` and transaction state before processing.
- Exchange codes immediately over back-channel TLS using the exact `redirect_uri` from the authorization request.
- Load no analytics, ads, or third-party assets prior to stripping the code from the URL.
- Never log callback queries into access logs, APM, error reports, or analytics.
- Return `Cache-Control: no-store` and `Referrer-Policy: no-referrer` on callback responses.
- Redirect browsers to allowlisted internal URLs once processing finishes.

Never use URL fragments or query parameters to share access tokens across pages. Never send codes or tokens via `window.postMessage` without strict origin validation and deliberate architectural necessity.

## 7. Mechanisms that must work together

Exact redirect URIs are one defense layer. Secure OIDC flows require multiple coordinated controls:

| Mechanism | Protects | Does not replace |
|---|---|---|
| Exact redirect URI | Limits where authorization responses can be delivered | `state`, PKCE, token validation |
| `state` | Binds callback to RP-initiated transaction; mitigates login CSRF | PKCE or redirect allowlist |
| PKCE S256 | Binds code to client's verifier | Redirect URI validation, `state`, `nonce` |
| `nonce` | Links ID token to OIDC request; detects replay/mix-up | `state` and token signatures |
| ID token validation | Verifies issuer, audience, expiry, signature, and claims | API authorization |
| Access token validation | Restricts API by audience, scope, and permissions | RP callback authentication |
| Cookie/session policy | Protects browser application session | CSRF protection and token validation |
| Return URL allowlist | Prevents post-login open redirects | OAuth redirect URI allowlist |

No single control replaces all the others.

## 8. Post-fix testing

Test against an IdP tenant and staging app before broad deployment. Tests must verify both happy-path logins and rejected redirects.

### 8.1. Redirect URI test matrix

| Test case | Input | Expected result |
|---|---|---|
| Valid production callback | Exact registered URI | Authorization server continues flow |
| Valid staging callback | Staging URI registered for matching client | Usable only by authorized client/environment |
| Arbitrary subdomain | `https://other.example.test/oidc/callback` | Rejected unless explicitly registered |
| Lookalike hostname | `portal.example.test.attacker.example` | Rejected |
| Userinfo trick | `portal.example.test@attacker.example` | Rejected |
| Wrong scheme | `http://portal.example.test/oidc/callback` | Rejected in production |
| Wrong port | `https://portal.example.test:8443/oidc/callback` | Rejected unless explicitly registered |
| Wrong path | `/oidc/callback/extra` | Rejected |
| External return URL | `https://attacker.example/` | Never used as post-login target |
| Callback open redirect | Callback receives non-allowlisted `next` | Redirects only to allowed internal routes |

### 8.2. Testing state, nonce, and PKCE

- Missing, wrong, or already-used `state` must be rejected.
- Expired login transactions must be rejected.
- `nonce` inside ID token must match stored `nonce`.
- Codes cannot be exchanged without a verifier or with the wrong verifier.
- Authorization codes can be exchanged only once.
- ID tokens with wrong issuer, audience, signature, or expiry must be rejected.
- Public clients must never embed client secrets in JavaScript.

### 8.3. Browser and log testing

1. Open DevTools Network before logging in.
2. Inspect the authorization request and confirm `redirect_uri` matches exactly.
3. Confirm `code_challenge_method=S256` and no `code_verifier` appears in URLs.
4. Inspect the callback, confirm `state` handling, and verify `code` is absent from the URL after clean redirect.
5. Check session cookies for `Secure`, `HttpOnly`, `SameSite`, and proper scope.
6. Confirm the callback loads no third-party assets prior to processing the code.
7. Verify access logs/APM do not log authorization codes, sensitive `state`, or tokens.
8. Test an invalid return URL and confirm the browser lands only on an internal route.

Never share HARs or Network screenshots containing codes, cookies, or tokens. Redact values before attaching evidence to tickets.

## 9. Operational recurrence prevention

### 9.1. Govern redirect URIs as sensitive configuration

Every client needs an inventory recording owner, client ID, environment, redirect URIs, post-logout redirect URIs, response mode, and review date. Callback modifications require approval from the application owner and identity/security teams.

Never use wildcards to cut down administrative overhead. If multiple apps need callbacks, register each exact URI or route through a single hardened centralized callback dispatching internally via trusted transaction state.

### 9.2. Subdomain lifecycle management

- Assign an owner and purpose to every subdomain.
- During decommissioning, sever hosting links before relinquishing project control.
- Periodically audit CNAMEs, DNS records, redirects, and certificate mappings.
- Monitor for hostnames pointing to unmanaged services.
- Never issue IdP callbacks for shared preview domains lacking clear isolation and lifecycles.

### 9.3. Environment and client isolation

Separate production, staging, and development clients. Production must reject `localhost` or preview domain callbacks. Public clients must enforce PKCE S256. Confidential clients must secure secrets server-side and use registered client authentication methods.

### 9.4. Automate checks in CI/CD

Pipelines can verify:

- Redirect URI lists contain no unapproved wildcards.
- Production callbacks use HTTPS and official hostnames only.
- No callbacks point to decommissioned domains.
- PKCE is enabled for public clients.
- `state`/`nonce`/token validation tests run in integration suites.
- Callback responses include proper cache and referrer policies.
- Return URL handlers reject external redirects.

Automated config checks must read from managed configuration sources rather than hardcoding stale lists in tests and missing live IdP changes.

## 10. Case study exercises

Perform on an IdP tenant and test domains under your control. Never attempt to hijack subdomains or capture real users' authorization codes.

### Exercise A: Reproduce the misconfiguration

1. Create a test public client.
2. Register one exact callback and one test preview subdomain.
3. Configure the test authorization server to accept a wildcard callback to simulate the bug.
4. Send an authorization request targeting the preview callback.
5. Observe the authorization response sent to the requested hostname.

Expected outcome: explain why wildcards expand the set of endpoints receiving authorization codes.

### Exercise B: Enable PKCE and narrow callbacks

1. Remove the wildcard from the client configuration.
2. Register only the exact callback.
3. Enforce PKCE S256.
4. Attempt code exchange with both valid and invalid verifiers.
5. Attempt an unregistered callback.

Expected outcome: unregistered callbacks are rejected and codes cannot be exchanged without the matching verifier.

### Exercise C: Test post-callback open redirects

1. Build a login callback handler in staging.
2. Pass an allowlisted internal return URL.
3. Pass an absolute return URL to another test domain.
4. Pass protocol-relative URLs and lookalike hostnames.
5. Verify every non-allowlisted value is rejected or defaults safely to an internal page.

Expected outcome: OAuth redirect URIs and post-login return URLs are validated independently.

## 11. Lessons learned

The incident began with an understandable operational mistake: updating callbacks was missed during a domain migration. Yet applying a wildcard as a quick fix turned an availability issue into a security vulnerability. Any forgotten subdomain became a valid destination for authorization responses simply by matching the wildcard.

Design principles to uphold:

- Authorization servers must redirect only to URIs explicitly registered for the client.
- Public clients must use Authorization Code + PKCE S256.
- Relying parties must verify `state`, `nonce`, and the entire ID token before creating sessions.
- Post-login return URLs must be validated independently without accepting arbitrary URLs.
- Callbacks must process codes rapidly, avoid logging them, and load no third-party assets before cleaning the URL.
- DNS/subdomains and redirect URIs require owners, inventories, and decommissioning processes.
- Negative-case testing is a mandatory release gate.

## 12. Incident closure checklist

- [ ] Wildcard redirect URIs removed from all affected clients.
- [ ] Production and staging callbacks registered precisely and isolated by environment.
- [ ] Public clients enforce PKCE S256.
- [ ] `state` and `nonce` generated, stored, validated, and consumed once.
- [ ] ID tokens verified for signature, issuer, audience, expiry, and `nonce`.
- [ ] Post-login return URLs accept allowlisted internal routes only.
- [ ] Legacy subdomains and dangling CNAMEs to unowned services resolved.
- [ ] IdP, callback, and token endpoint logs audited without leaking tokens.
- [ ] Potentially affected refresh tokens/sessions revoked per risk assessment.
- [ ] Tests verify invalid redirect URIs, lookalike hosts, and wrong schemes/ports/paths are rejected.
- [ ] Browser tests confirm clean callbacks, compliant cookies, and no early third-party loads.
- [ ] Inventory, ownership, and redirect change review processes updated.

Secure OAuth redirects depend on strictly confining where authorization responses can be sent and binding responses to client-initiated transactions. Wildcard callbacks, unmanaged subdomains, and arbitrary return URLs break browser trust boundaries. Exact redirect URIs, PKCE, `state`/`nonce`, full token validation, and negative testing prevent a login configuration error from becoming an identity or token compromise incident.

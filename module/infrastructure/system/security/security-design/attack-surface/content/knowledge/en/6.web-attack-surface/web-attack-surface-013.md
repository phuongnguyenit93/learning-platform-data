# Redirect endpoint: inventorying and protecting redirect endpoints

A **redirect endpoint** is a URL or feature that directs a browser or client application from its current address to another address. Redirects can be performed server-side via HTTP 3xx responses and the `Location` header, by JavaScript, meta refresh tags, or client-side framework routing. Redirect endpoints commonly appear in login, logout, email verification, account recovery, payments, campaign links, and post-action navigation.

Redirection is a normal web application feature, yet it creates a trust boundary: the application decides where the user goes next. If the destination is derived from user-supplied input without proper verification, attackers can abuse a trusted website to send users to unwanted sites—a flaw commonly called **open redirect**. In certain authentication flows, improperly constrained redirects can also expose authorization codes, tokens, or session data.

A **redirect endpoint inventory** is a catalog documenting endpoints and features capable of redirecting users, sources producing destinations, triggering conditions, valid destinations, authentication and validation controls, dependent services, and owners. The goal is to understand every significant redirect path, verify destinations are appropriately constrained, and track changes across the application lifecycle.

## 1. Why inventory redirect endpoints?

An application may perform several kinds of redirects across different layers. The backend may return `302` after login; a reverse proxy may redirect HTTP to HTTPS; the frontend may navigate after form submission; an identity provider may call a callback; a payment system may return to a result page. Inventorying only visible UI page URLs misses many of these flows.

Inventorying redirect endpoints helps organizations:

- Identify every point accepting parameters or state used to decide a redirect target.
- Distinguish internal redirects from redirects to external domains or vendors.
- Detect endpoints accepting arbitrary destinations or enforcing weak domain checks.
- Protect login, logout, OAuth/OIDC, SAML, and transaction callback flows.
- Prevent leaking authorization codes, tokens, personal data, or session details via URLs and headers.
- Identify redirect chains, loops, and legacy endpoints still operating.
- Link redirects to owners, APIs, identity providers, CDNs, and business services.
- Prioritize fixes based on reachability, data sensitivity, and associated privileges.

Not every redirect to another domain is a bug. Payment flows or federated logins legitimately navigate externally. What matters is that destinations derive from trusted configuration, bind to the right transaction or identity, and are verified server-side.

## 2. Redirect categories to include in the inventory

| Category | Mechanism | Example purposes |
|---|---|---|
| HTTP redirect | Server returns 3xx status and `Location` header | HTTP to HTTPS, migrating old URLs to new URLs |
| Post-login redirect | Application sends user back to initial or default page | Completing login and returning to requested page |
| Post-logout redirect | Sends user to notice page or home page | Completing logout and clearing session state |
| OAuth/OIDC callback | Identity provider returns result to registered URI | Receiving authorization code or auth result |
| SAML assertion consumer endpoint | Identity provider posts response to ACS URL | Completing SAML federated login |
| Email action link | Verification, password reset, or user invitation links | Confirming email or completing account recovery |
| Payment return endpoint | Payment provider navigates back to application | Displaying payment or order status |
| Parameterized redirect | Target provided via query, form, or header | `next`, `returnUrl`, `continue`, `destination` |
| Client-side navigation | JavaScript or router navigates in browser | Switching views after completing an operation |
| Meta refresh | Browser navigates after a preset delay | Notice page forwarding to new content |
| Canonical / legacy redirect | Redirecting from legacy hostname or path | Normalizing domains, versions, or paths |

One endpoint may span multiple categories. For example, `/auth/callback` is both an authentication endpoint and a provider return target. Record functionality, initiating actor, and exchanged data rather than categorizing solely by path name.

## 3. Identifying navigation endpoints and parameters

Redirect endpoints may not contain the word `redirect` in their URL. Search by behavior and data sources used to construct destinations.

### 3.1. Common parameters

These parameter names commonly specify the next page or destination address:

- `next`, `next_url`, `return`, `returnUrl`, `return_to`.
- `redirect`, `redirect_url`, `redirect_uri`, `destination`, `target`.
- `continue`, `callback`, `callback_url`, `success_url`, `failure_url`.
- `post_logout_redirect_uri`, `RelayState`, or provider-specific parameters.

Parameter names are only search clues. A `url` parameter might merely render a display link, while a differently named field dictates redirection. Trace data from input through to actual navigation calls.

### 3.2. Data sources building redirect targets

Targets can originate from query strings, form bodies, cookies, sessions, headers, tenant configs, database records, or provider responses. Identify which sources are user-controlled, which are internally configured, and how values persist across steps.

Pay special attention when applications accept an initial URL, store it in session, and reuse it after login. Data may cross several steps before populating `Location` or a client router. Checking only on the input screen is insufficient if data can be altered or pulled from elsewhere before redirecting.

### 3.3. Redirect implementation locations

Review places capable of generating navigation:

- Backend frameworks and helpers such as `redirect()`, `sendRedirect()`, or 3xx responses.
- Direct setting of the `Location` header.
- JavaScript calling `window.location`, `location.assign()`, or `location.replace()`.
- Client-side routers and post-form-submission callbacks.
- HTML meta refresh tags.
- Reverse proxies, web servers, CDNs, WAFs, and rewrite rules.
- Redirect rules at DNS, hosting platforms, or domain management services.

Do not inspect source code alone. Some redirects live in infrastructure or vendor configs absent from application repositories.

## 4. Discovery sources and inventory workflow

Combine source code, configurations, runtime observation, and integration records to avoid missing redirect endpoints.

### 4.1. Code and configuration sources

Useful sources include frontend/backend repositories, routers, middleware, API specs, IaC, reverse proxy configs, CDNs, API gateways, OAuth/OIDC client registrations, SAML metadata, and payment provider configs. When searching code, search both parameter names and navigation statements or `Location` assignments.

### 4.2. HTTP and browser observation

Within approved scope, observe URLs and HTTP responses of legitimate flows. Record status codes, `Location` headers, redirect chains, timestamps, and triggering conditions. For client-side redirects, track URLs before and after actions along with resulting requests.

Never include tokens, auth codes, or full personal data in evidence. If URLs carry sensitive values, redact values and retain only needed parameter structure.

### 4.3. Authentication and integration records

Reconcile redirect URIs in OAuth/OIDC configs, SAML ACS URLs, post-logout URIs, payment callbacks, webhooks, and email action links. Identify internal owners, associated tenants or client IDs, environments, and how allowed URI lists are updated.

### 4.4. Execution steps

1. Confirm in-scope domains, applications, environments, and integration flows.
2. Collect URLs, routes, parameters, redirect calls, and callback configs from authorized sources.
3. Normalize endpoints and group variants by functionality.
4. Document target data sources, triggering conditions, and receiving actors.
5. Record valid target domains/paths and verification mechanisms.
6. Reconcile against authentication, payment, email, and third-party service flows.
7. Assess risk of unexpected redirection and data exposure.
8. Assign owners to verify, prioritize fixes, and update the inventory.
9. Track changes in code, configs, callback registrations, and infrastructure.

```mermaid
flowchart TD
    A[Confirmed application and domain scope] --> B[Collect code, configs, and endpoints]
    B --> C[Find redirect calls and target parameters]
    C --> D[Link data sources to navigation behavior]
    D --> E[Reconcile allowlists and registered callbacks]
    E --> F{Target bound and has owner?}
    F -->|Yes| G[Assess data, permissions, and redirect chains]
    F -->|No| H[Mark pending validation]
    H --> I[Owner verifies and adds evidence]
    I --> G
    G --> J[Prioritize remediation and update inventory]
```

## 5. Open redirect and risk scenarios

An open redirect occurs when an application lets callers control a redirect target without proper restriction or verification. Users see a URL starting with a legitimate domain yet get sent to another website controlled by an untrusted party.

### 5.1. Uncontrolled redirection to external domains

An endpoint such as `/redirect?url=...` might accept arbitrary addresses and emit a matching `Location` header. Without checks, a trusted site can serve as an intermediary in phishing emails, messages, or deceptive links. Recipients see a familiar domain at the start of the URL and may be less suspicious.

### 5.2. Abusing redirects in authentication flows

OAuth/OIDC uses redirect URIs to return authentication results to applications. If registered URIs are overly broad or matched loosely, results may be sent to unintended clients or endpoints. In certain cases, authorization codes or tokens can leak, especially when combined with other flaws in the authentication flow.

Callback registrations must exactly match approved URIs, including scheme, hostname, port, and path per provider rules. Avoid wildcards or broad prefix matching. For OAuth authorization code flows, use PKCE and validate `state`; for OpenID Connect, verify `nonce` as implemented. These mechanisms complement redirect URI validation rather than replacing it.

### 5.3. Data leakage through URLs and redirect chains

Query strings or fragments can contain authorization codes, tokens, emails, transaction IDs, or identifying details. URLs can appear in browser history, access logs, analytics, screenshots, or `Referer` headers depending on browser policies and page settings.

The inventory must record which data traverses each step, whether it is cleared after processing, and whether subsequent destinations receive unneeded data. Never put access tokens or secrets in navigation parameters. For pages handling sensitive data, review `Referrer-Policy`, caching, and logging to reduce leakage.

### 5.4. Redirect chains and loops

A URL may bounce across multiple domains or endpoints before reaching its final page. Each hop can append parameters, alter schemes, or send data to other systems. Long chains hinder verifying the final target and can open opportunities to abuse a weak intermediary endpoint.

Document full redirect chains, cap hops cleanly on clients where appropriate, and avoid forwarding sensitive data through unnecessary domains. Redirect loops or anomalous chains should be addressed as reliability and operational issues.

## 6. Controlling redirect destinations safely

The best mitigation depends on the flow's purpose. If the application only needs to return to a page within the same website, prefer internal relative paths or server-stored state identifiers. When external navigation is required, enforce an approved destination allowlist tied to the exact integration.

### 6.1. Prefer internal paths

For post-login or post-action navigation, prefer storing normalized internal routes such as `/account/orders` instead of accepting user-supplied absolute URLs. Route checks must reject protocol-relative forms like `//other.example`, unexpected schemes, or paths parsed as external hosts.

Never build URLs by concatenating hostnames with input strings. Use a platform-appropriate URL parser, then verify scheme, host, port, path, and related components against policy. Enforce consistent canonicalization so checking and browser interpretation never diverge.

### 6.2. Enforce allowlists for external domains

When business logic requires redirecting to other domains, predefine valid hostnames. Compare the parsed hostname against exact allowlist entries; enforce HTTPS where required; restrict ports and paths if needed. Never use naive string matches like `endsWith("example.com")` without checking hostname boundaries, as domains like `notexample.com` or `example.com.attacker.invalid` can bypass them.

Allowlists should bind to purpose and environment. For example, staging callbacks must never be accepted automatically in production. Owners must manage list updates with approvals and change history.

### 6.3. Handle URLs and encoding consistently

URL representations can be complex due to percent-encoding, Unicode/IDN characters, trailing dots on hostnames, userinfo, ports, backslashes, and nested URLs. Validation must rely on standard parsing matching the exact interpretation used by the redirecting component. Avoid multi-step decoding or normalization that changes meaning after checks pass.

If a target cannot be safely verified, deny the redirect or display an interstitial page showing the destination domain for user confirmation. Never forward unverified inputs automatically.

### 6.4. Bind authentication callbacks

For OAuth/OIDC:

- Register exact redirect URIs per client and environment.
- Reject user-supplied URIs that fail to match registered configs.
- Avoid wildcards and broad prefix-matching rules.
- Validate `state` to bind responses to the login-initiating request.
- Use PKCE for authorization code flows per protocol recommendations.
- Verify `nonce` in OIDC where applicable.
- Never place access tokens or secrets in target URLs.
- Restrict post-logout redirect URIs just like login callbacks.

For SAML, verify ACS URLs and audience/recipient settings against trusted metadata. For payments, use registered callbacks and verify transaction status server-to-server or via provider signatures; never treat the browser returning to a "success" URL as proof of payment.

### 6.5. Minimize data and enforce browser controls

Avoid passing credentials or unnecessary personal data in URLs. Strip temporary parameters after processing where appropriate, set proper cache policies, and configure `Referrer-Policy` to limit leaking source URLs. Ensure redirect endpoints do not emit cacheable sensitive responses or write sensitive details to logs.

## 7. Verification checks to record in the inventory

Evaluate each endpoint across these dimensions:

| Item | Verification question | Evidence to store |
|---|---|---|
| Target source | Does target come from query, body, session, cookie, or config? | Parameter name and data flow, never secret values |
| Domain scope | Can it redirect to external domains? | Allowlist and hostname check results |
| Scheme and port | Are HTTPS and valid ports enforced? | Configuration and URL parser checks |
| Path | Are specific paths or callbacks restricted? | Route patterns and callback registrations |
| Canonicalization | Are parsing and decoding consistent? | URL handling rules and boundary tests |
| Authentication | Does the endpoint require a valid session or transaction state? | Auth configuration and business flow |
| Authorization | Who can initiate or alter targets? | Roles, scopes, and permission checks |
| State binding | Is the callback bound to the initiating session or request? | `state`, PKCE, `nonce`, or transaction ID checks |
| Data exposure | Do URLs, queries, fragments, or Referer carry sensitive data? | Masked samples and log/header policies |
| Redirect chain | How many hops and which domains are traversed? | Sanitized URL chain and HTTP statuses |
| Ownership | Who manages the endpoint and allowlist? | Service catalog, owner, and review schedule |
| Lifecycle | Is the endpoint still needed? | Status and most recent confirmation date |

## 8. Prioritizing findings and remediation

Not every redirect endpoint carries identical risk. Prioritize by external reachability, target controllability, transmitted data, and role in authentication or transactions.

| Finding | Potential impact | Initial remediation direction |
|---|---|---|
| Endpoint redirects to arbitrary URLs | Can be abused in phishing or unintended navigation | Replace with internal routes or exact allowlists |
| Broad string-based domain matching | May accept spoofed or lookalike hostnames | Parse URLs and compare exact hostnames |
| OAuth redirect URI wildcard | Can send auth results to unintended endpoints | Narrow callback registrations per client and environment |
| Callback missing state or PKCE checks | Weakens binding between auth request and response | Add protocol-appropriate binding checks |
| URL contains tokens or sensitive codes | May leak via history, logs, or Referer | Remove sensitive data from URLs, minimize, and redact logs |
| CNAME or redirect to legacy service | May send users to unmaintained assets | Owner verifies and updates or retires endpoint |
| Long redirect chain or unowned hops | Difficult to verify final target and data destinations | Shorten chain and clarify per-hop accountability |
| Unrestricted post-logout redirect | Can send users to unwanted domains | Enforce dedicated allowlist for post-logout URIs |

An open redirect does not automatically equate to account takeover or token theft. Reports should distinguish exploitable conditions from proven impact and document any preconditions required.

## 9. Scoped testing

Testing redirect endpoints must stay within approved domains, apps, environments, and flows. Confirm approver, schedule window, methodology, test data, and fallback procedures if auth or transaction flows are disrupted.

Safe verification steps may include:

1. Inspect source code and configurations for data sources, redirect locations, and target policies.
2. Observe 3xx responses and `Location` headers in legitimate flows.
3. Trace client-side navigation and redirect chains in a test browser.
4. Use an organization-controlled test domain to confirm the allowlist rejects unlisted targets.
5. Test URL equivalence edge cases across parsing, encoding, and normalization.
6. Reconcile OAuth/OIDC/SAML callbacks and post-logout URIs against approved configs.
7. Confirm sensitive data does not appear unexpectedly in URLs, logs, history, or `Referer`.
8. Record redacted evidence and inspection timestamps.

Never use third-party domains or credential-harvesting pages to demonstrate open redirects. Never distribute test links to real users, use real tokens, or alter production callbacks without explicit approval. Prefer test environments and test accounts.

## 10. Lifecycle and change tracking

Redirect endpoints frequently change when adding identity providers, switching domains, launching campaigns, migrating apps, or updating login flows. Keep the catalog synchronized with application and integration change workflows.

Reference lifecycle:

1. **Registration:** owner declares purpose, target source, valid domains, and business flow.
2. **Design:** define allowlists, URL parsing rules, callback binding, and allowed transmitted data.
3. **Approval:** security review for auth, payment, or external-domain redirect flows.
4. **Deployment:** apply configuration, verify, and log change history.
5. **Operation:** monitor anomalous redirects, failed callbacks, new domains, and sensitive data in URLs.
6. **Review:** confirm whether endpoints, domains, owners, and integrations remain needed.
7. **Decommissioning:** remove routes, callback URIs, allowlists, and proxy rules; revoke related tokens or secrets if applicable.

Changes to monitor include new redirect parameters, newly added allowlist domains, added/modified callback URIs, scheme/port changes, logout config changes, unowned endpoints, and redirect chains involving new providers.

Tracking metrics may include:

- Percentage of redirect endpoints with confirmed owners and purposes.
- Percentage of endpoints enforcing reviewed internal routes or allowlists.
- Number of OAuth/OIDC/SAML callbacks unreconciled with official registrations.
- Number of endpoints accepting URLs outside approved lists.
- Number of redirect chains containing domains without clear owners.
- Time to handle new redirect endpoints or out-of-process callback configs.
- Percentage of critical endpoints tested periodically.

Metrics require clear scope and denominators. For example, percentage of reviewed callbacks is meaningful only when clients, tenants, and providers are completely inventoried in scope.

## 11. Example redirect endpoint record

The example below illustrates a post-login return flow. Values only illustrate inventory structure.

```yaml
redirect_endpoint:
  id: REDIR-AUTH-001
  name: Post-login return
  route: /auth/complete
  service: customer-portal
  environment: production
  purpose: Return the user to an approved internal route after login
  ownership:
    owner_team: identity-platform
    technical_contact: portal-oncall
  redirect:
    mechanism: server-side-http-302
    input_parameter: return_to
    input_source: session-bound-request
    destination_policy: same-origin-relative-path-only
    external_domains: []
    allowed_schemes:
      - https
  authentication:
    required_session: true
    state_validation: enabled
  data_handling:
    sensitive_values_in_url: prohibited
    referrer_policy: strict-origin-when-cross-origin
    logging: redact-query-values
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
  evidence:
    source: application-router-and-auth-flow
    validation_status: owner-confirmed
```

During verification, confirm the route truly accepts only internal paths, session data binds to the exact login request, and the endpoint does not let another query value override the target. When external domains are needed, list them explicitly and verify per integration.

## 12. Redirect endpoint inventory checklist

- [ ] In-scope domains, apps, environments, and auth/transaction flows are confirmed.
- [ ] Server-side, JavaScript, router, meta refresh, proxy, and vendor redirects are discovered.
- [ ] `next`, `returnUrl`, `redirect_uri`, `continue`, and variants are reviewed.
- [ ] Target data sources and triggering conditions are recorded.
- [ ] Each endpoint has an owner, purpose, target asset, and lifecycle status.
- [ ] Internal targets are constrained to relative routes or equivalent controls.
- [ ] External domains are controlled via exact allowlists with owners.
- [ ] URLs are parsed and normalized consistently before validation.
- [ ] Scheme, hostname, port, and path are constrained as required.
- [ ] OAuth/OIDC redirect URIs and post-logout URIs match registered configurations.
- [ ] State, PKCE, and nonce are verified per applicable flow.
- [ ] SAML ACS and payment callbacks are reconciled with trusted configurations.
- [ ] Tokens, auth codes, and personal data are kept out of unnecessary URLs.
- [ ] Redirect chains, caching, logging, and `Referrer-Policy` are reviewed.
- [ ] Testing uses approved test domains and test accounts within scope.
- [ ] Changes to endpoints, allowlists, and callbacks are tracked and reviewed periodically.

## Conclusion

Redirect endpoints are control points where an application decides where users or browsers navigate next. Complete inventories must cover HTTP redirects, client-side navigation, authentication flows, callbacks, and infrastructure configs. By tracing target sources, enforcing internal routes or exact allowlists, binding callbacks to exact requests, keeping sensitive data out of URLs, and monitoring changes, organizations limit open redirects, protect authentication flows, and keep web navigation paths within trusted boundaries.

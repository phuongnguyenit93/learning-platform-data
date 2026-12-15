# Unauthenticated Testing

## Context

Part of an attack surface is reachable without logging in. Public websites, APIs, support endpoints, admin pages, API documentation, static files, webhooks, and infrastructure services can all respond to anonymous requests. Some points are designed to be public; others should operate only after authentication. If this boundary is misconfigured, outsiders can read data, access internal functions, or gather information to prepare a follow-on attack.

Unauthenticated testing is the activity of checking a system from a state without an authenticated identity, in order to determine which resources and functions are anonymously accessible, what data is disclosed, and whether authentication boundaries are properly enforced. This activity validates the public surface from the perspective of an unlogged-in user.

Testing must begin from authorized scope, asset lists, and expected access contracts. Not every HTTP 200 response is a vulnerability: public content may be permitted. Conversely, a login page returning 200 does not prove the underlying resources are protected. Testers must inspect response bodies, redirect behavior, returned data, cookies, caching, and potential side effects.

## Learning Outcomes

After this lesson, learners will be able to:

- Define the scope and safety conditions for unauthenticated testing.
- Compile a list of public entry points from inventories and authorized discovery sources.
- Verify authentication on websites, APIs, static files, and admin interfaces using unauthenticated requests.
- Distinguish intended public access from unauthorized access.
- Collect minimal evidence, assess impact, and produce reproducible reports.
- Retest after remediation to confirm authentication boundaries are enforced.

## 1. Objectives and limits of unauthenticated testing

Unauthenticated testing answers the question: "What can an unlogged-in client see or do?". Tests must not use valid accounts, authenticated session cookies, or access tokens. If a tool automatically sends cookies from a prior session, the results no longer represent an unauthenticated state.

Common objectives:

- Confirm protected resources cannot be read directly without logging in.
- Detect newly exposed APIs or routes outside expectations.
- Check whether sensitive data appears in HTML, JSON, JavaScript, source maps, backup files, or error messages.
- Check whether admin interfaces, debug endpoints, health details, and API docs are overly exposed.
- Identify metadata that aids system mapping, such as versions, internal names, stack traces, or configurations.
- Verify cache and CDN policies so private content is not served to anonymous clients.

This testing does not prove the entire authentication and authorization mechanism is secure. It evaluates only access paths without an authenticated identity. Afterward, account-based testing across roles must verify object-level and function-level permissions.

## 2. Defining scope and rules of engagement

Before sending requests, confirm in writing:

1. Authorized domains, IPs, applications, APIs, and environments.
2. Timeframe, network sources, and request rate limits.
3. Permitted request types, such as GET, HEAD, and OPTIONS.
4. Sensitive endpoints or data to avoid retrieving deeply.
5. Points of contact if services slow down, error, or suffer impact.
6. Evidence storage, data redaction, and retention periods.
7. Stop conditions and reporting procedures for critical findings.

Prioritize passive checks and non-mutating read requests. Use POST, PUT, PATCH, or DELETE only with dedicated test endpoints, synthetic data, and explicit approval. Do not attempt bulk logins, password guessing, heavy load, creating real accounts, modifying customer data, or exceeding assigned scope.

If an anonymously accessible sensitive resource is discovered, collect only minimal evidence to prove the issue. Do not download entire databases, customer documents, backups, or secrets. Stop deep access, record the URL, timestamp, data type, and a policy-compliant redacted sample, then report via the established process.

## 3. Mapping anonymous entry points

Combine authorized sources to build the checklist:

| Source | Discoverable Points | Verification Question |
|---|---|---|
| Asset inventory and DNS | Hostnames, subdomains, IPs, CNAMEs | Which assets are published and who owns them? |
| Approved EASM or discovery | Ports, services, banners, public changes | Which services respond from the Internet? |
| Websites and navigation links | Routes, forms, static files, help pages | What content is allowed without logging in? |
| API gateways and OpenAPI | API routes, versions, schemas, endpoints | Which routes require auth, and which are intentionally public? |
| Published JavaScript and source maps | API paths, feature names, client configs | Are internal endpoints or sensitive data exposed? |
| CDNs and object storage | Files, images, documents, copies, caches | Does public read access match data classification? |
| Cloud and service catalogs | Admin ports, health checks, dashboards | Are operational interfaces unexpectedly exposed? |
| Certificates and change history | New hostnames and services | Are there entry points missing from inventory? |

Each entry point requires an ID, URL or address, method, environment, owner, purpose, intended auth requirement, and discovery source. Do not assume every discovered hostname is in scope; verify ownership and authorization before testing.

## 4. Establishing a clean anonymous state

An unauthenticated test must strip credentials that might be attached automatically. Use a clean test session, enter no credentials, reuse no old cookies, and omit `Authorization` headers. Check proxy, browser, and tool configurations to prevent automatic token injection.

For APIs, send requests without authentication headers. The example below uses a mock domain for documentation purposes:

```bash
curl --include --max-time 10 \
  --header 'Accept: application/json' \
  'https://api.example.invalid/v1/account/profile'
```

The command does not follow redirects automatically and sends no cookies or bearer tokens. If the response is a redirect, inspect `Location` before deciding whether to proceed. Do not automatically follow redirects to different hostnames without verifying those hostnames are in scope.

Endpoint metadata can be checked with HEAD if supported by the service:

```bash
curl --head --max-time 10 \
  'https://api.example.invalid/v1/account/profile'
```

HEAD may be handled differently from GET depending on the application. Therefore, HEAD results do not replace verifying GET responses within safe bounds. Document the method used in evidence.

For browsers, use a private window or clean test profile, clearing application cookies and storage beforehand. Verify requests contain no unexpected session cookies, tokens, or client certificates. Never use a personal profile logged into live services.

## 5. Inspecting HTTP behavior and access decisions

Do not evaluate by status code alone. Examine simultaneously:

- Status codes and redirect chains.
- Response bodies, JSON schemas, and actual data.
- `WWW-Authenticate`, `Location`, `Cache-Control`, `Set-Cookie`, and CORS headers.
- Response latency, size, and content type.
- Error messages, stack traces, hostnames, and internal metadata.
- Whether the same URL returns different content depending on cookies or cache keys.

Common response patterns:

| Response | Interpretation | What to Verify |
|---|---|---|
| `200 OK` | Request was processed | Is the content actually allowed to be public? |
| `301` / `302` / `307` / `308` | Redirect | Is the target a login page or valid in-scope hostname? |
| `401 Unauthorized` | Missing or invalid credentials | Is an appropriate challenge returned without protected data in the body? |
| `403 Forbidden` | Server denied the request | Is access blocked server-side or only hidden in the UI? |
| `404 Not Found` | Not found or intentionally hiding existence | Is it consistent with the API contract and similar routes? |
| `5xx` | Server-side error | Are stack traces, configs, or internal data exposed? |

An application may return 404 to hide protected endpoints or redirect to a login page. Not every private resource must return 401. The true criterion is that an anonymous client receives neither unintended content nor the ability to perform unauthorized actions.

## 6. Testing websites and admin interfaces

Check the following route categories in an unlogged-in state:

- Account, profile, order history, and personal data pages.
- Admin pages, operational dashboards, and support functions.
- Debug, metrics, profiling, diagnostics, and health detail routes.
- Search, export, report, download, and preview pages.
- Internal documentation, source maps, config files, or deployment artifacts.
- Endpoints for resets, invites, verification, and account detail changes.

For each route, determine public expectations. Marketing or product docs may return 200; personal profile pages must require identity. If a private route returns an HTML shell while loading data from another API, test that API separately. Hiding buttons or redirecting via JavaScript is not server-side access control.

Test direct URLs, not only navigation from the homepage. A link absent from the UI may still be reachable if the server omits authentication checks. However, use only routes obtained from in-scope sources; do not expand into unplanned scanning.

## 7. Testing APIs without credentials

Compare the API catalog or OpenAPI contract against observed results. For each route, determine:

1. Whether the route is designed to be public or require authentication.
2. HTTP methods and types of returned data.
3. Parameters that can change the target object or data scope.
4. Presence of personal data, secrets, operational metadata, or internal info.
5. Behavior when tokens are missing, malformed, or auth headers are blank.
6. How caches and CDNs might store private responses.

Example anonymous request to a profile endpoint:

```http
GET /v1/users/me HTTP/1.1
Host: api.example.invalid
Accept: application/json
Connection: close
```

The expected result is rejection or redirect per contract without returning user profile data. If data is returned, record the fields present and stop before attempting to retrieve additional profiles.

Check export, search, report, file download, and ID-lookup endpoints because they often return high-value data. In unauthenticated testing, use provided test IDs and do not enumerate real IDs. If an endpoint is intentionally public, verify returned data is limited strictly to its public purpose.

## 8. Testing static files, storage, and caches

Static files are often served directly by web servers, CDNs, or object storage and may bypass application authentication middleware. Review:

- Exports, backups, dumps, logs, and archives.
- Configuration files, source maps, build artifacts, and temporary files.
- Internal documents, contracts, invoices, or user-uploaded files.
- Directory listings and default storage paths.
- Signed, time-bound download URLs if used by the system.

A file may be intentionally public. Cross-check data classification and sharing policies before drawing conclusions. Do not bulk-download or probe paths to find out-of-scope data.

Pay particular attention to caching. Responses containing private data require appropriate policies, typically `Cache-Control: no-store` or an architectural equivalent. Check whether CDNs distinguish cache keys properly by identity. A private response cached and served to an anonymous client is a severe control failure, even when the origin enforces login.

## 9. Checking information leakage and response configuration

Anonymous requests can disclose information that helps adversaries map the system. Evaluate:

- Stack traces, exceptions, file paths, and package names.
- Framework, server, library, or service versions not suitably masked.
- Internal hostnames, subnets, account IDs, buckets, queues, and environment names.
- Debug headers, trace IDs, or deployment details unnecessary for public exposure.
- API schemas, internal endpoints, and example requests containing real data or secrets.
- Error messages confirming the existence of accounts, resources, or tenants.

Not all metadata is a vulnerability. Assess sensitivity, potential to assist follow-on attacks, and product disclosure requirements. Do not publish exploitation details in widely distributed reports; store sensitive evidence in access-controlled repositories.

## 10. CORS, HTTP methods, and auxiliary endpoints

Evaluate CORS in a browser context: which origins can read responses, whether credentials are allowed, and whether the server reflects arbitrary origins. CORS does not replace authentication; an API must still verify identity and permissions server-side. `Access-Control-Allow-Origin: *` is not automatically a vulnerability if the resource is genuinely public and does not use credentials.

OPTIONS can inspect advertised methods:

```bash
curl --include --max-time 10 \
  --request OPTIONS \
  --header 'Origin: https://client.example.invalid' \
  --header 'Access-Control-Request-Method: GET' \
  'https://api.example.invalid/v1/public-catalog'
```

OPTIONS output is only metadata about how the server handles preflight or methods; it does not prove GET or actual operations are protected. Do not send data-mutating methods to production endpoints during unauthenticated testing without explicit approval and dedicated test data.

Review auxiliary endpoints such as `/health`, `/ready`, `/metrics`, `/debug`, `/docs`, and `/openapi` only when included in the authorized checklist. Minimal health checks may be public for load balancers; detailed dependency, configuration, and internal state information usually needs restriction.

## 11. Testing authentication and recovery flows from an anonymous state

Some endpoints must be public so users can initiate login or account recovery. Evaluate their data and impact:

- Login pages do not leak passwords, tokens, or old session state.
- Registration does not create accounts with overly broad default permissions.
- Password resets do not expose tokens, over-confirm account existence, or allow token reuse.
- Invite and email verification tokens are sufficiently random, purpose-bound, and time-limited.
- MFA enrollment start endpoints do not let unauthenticated users bind factors to other accounts.
- Recovery flows do not weaken the authentication assurance of high-risk accounts.

At the anonymous stage, check initial responses and rate limits using small, approved request counts. Do not trigger bulk emails, SMS, or push notifications. Never use other people's real addresses. If downstream behavior must be verified, use test accounts and test inboxes provided by the system owner.

## 12. Example safe testing workflow

Suppose the scope covers `shop.example.invalid` and `api.example.invalid`. The system owner confirms the product catalog page is public, while customer profiles and admin pages must require login.

| Step | Anonymous Request | Expectation | Evidence to Save |
|---|---|---|---|
| 1 | GET catalog page | 200 with approved public content | URL, status, and content type |
| 2 | GET catalog API | Returns public fields only | Schema and response fields |
| 3 | GET profile API | Denies or redirects to login, returns no profile | Status, headers, and redacted body |
| 4 | GET admin page | Shows no admin data or functions | Status and redirect behavior |
| 5 | GET health endpoint | Returns minimal status if permitted | Exposed fields and owner confirmation |
| 6 | HEAD test export file | Disallows reading private file | Headers, content length if present |
| 7 | GET private URL again after authenticated response in test env | Does not receive cached data from another session | Cache headers and clean check result |

If step 3 returns `200` with profile data, stop testing there. Record a minimal redacted sample and report immediately per process. Do not increment IDs or fetch other profiles to gauge impact scale; scoping data exposure must be coordinated separately.

## 13. End-to-end execution workflow

1. **Confirm scope:** lock down hostnames, applications, APIs, environments, and network sources.
2. **Define access contract:** classify public endpoints, auth-required endpoints, and operations-only endpoints.
3. **Compile checklist:** pull routes from inventory, API catalog, and authorized discovery sources.
4. **Create clean client:** clear cookies, tokens, auth headers, and login state.
5. **Send minimal requests:** prefer GET, HEAD, and OPTIONS within rate limits.
6. **Read full response context:** status, redirects, body, headers, cache, and data.
7. **Compare against expectations:** determine whether public access is valid or crosses a boundary.
8. **Record evidence:** save redacted requests/responses, timestamps, tools, and environment.
9. **Assess and report:** determine impact, priority, owner, and next actions.
10. **Retest:** verify protected resources remain inaccessible without authentication after remediation.

```mermaid
flowchart TD
    A[Lock scope and authorization] --> B[List entry points]
    B --> C[Classify public vs auth-required]
    C --> D[Create clean anonymous client]
    D --> E[Send safe requests]
    E --> F[Analyze status, body, headers, and cache]
    F --> G{Unintended access or data leak?}
    G -- No --> H[Record results and evidence]
    G -- Yes --> I[Stop deep access, preserve minimal evidence]
    I --> J[Notify owner and remediate]
    H --> K[Compile report]
    J --> K
    K --> L[Retest after remediation]
```

## 14. Documenting and evaluating findings

A finding should include:

- ID, title, and affected asset.
- URL, method, timestamp, environment, and network source.
- Client authentication state during testing.
- Requests and responses stripped of cookies, tokens, personal data, and secrets.
- Expected behavior per design and observed behavior.
- Type of exposed data or functionality without copying excessive data.
- Safe reproduction conditions and test steps performed.
- Impact, priority, owner, recommendation, and deadline.
- Testing limitations and unverified items.

Assess severity and risk by data type, exposure level, exploitability, attainable privileges, and asset scope. A public page exposing a framework version may be low-severity info leakage; an API returning personal profiles without authentication may be critical risk. Do not assign severity based solely on status code.

## 15. Remediation and re-verification

Remediation depends on root cause:

- Enforce server-side authentication and authorization on every protected route.
- Place shared middleware or policies at the API gateway and each service, avoiding reliance on UI checks.
- Block direct access to object storage or private files; use appropriately scoped, time-bound signed URLs.
- Remove debug endpoints, legacy routes, source maps, or unnecessary public artifacts.
- Restrict health and diagnostic data; disable detailed stack traces in production.
- Configure caching so private content is never shared across clients.
- Review CORS, redirects, and recovery endpoints so they do not create auth bypass paths.
- Update the API catalog and inventory to reflect new authentication requirements.

After deployment, repeat the exact anonymous request from a clean client. Verify the server returns no private content, performs no actions, and serves no stale cached data. Check related routes and other deployed instances in scope. If confirming public functionality still works, test permitted endpoints separately.

## 16. Metrics and continuous monitoring

To track public surface quality, measure:

- Percentage of endpoints clearly classified as public or auth-required.
- Number of sensitive endpoints returning data without identity.
- Number of new routes absent from the API catalog or inventory.
- Number of publicly exposed admin, debug, and health-detail interfaces.
- Rate of verified findings and false positive rate.
- Time from discovery to owner acknowledgment and remediation.
- Percentage of fixes verified by repeated anonymous requests.
- Number of bugs caused by caches or CDNs serving private content out of context.

Embed anonymous checks into release pipelines for new routes and periodic review schedules for public assets. Whenever endpoints or trust boundaries change, update the corresponding checks. Monitor drift to catch routes re-exposed after deployments.

## 17. Common mistakes

**Treating every 200 response as a vulnerability.** Public content may be permitted. Reconcile against the access contract and actual data.

**Treating a login page as sufficient proof.** The UI may redirect while backend APIs or files remain public. Check each route and data source.

**Using a logged-in session and forgetting cookies.** Results are no longer anonymous testing. Create a clean client and verify no tokens are sent.

**Testing only the UI.** Access control must be enforced at the server, API, storage, and CDN.

**Downloading data to prove scale.** A minimal sample suffices to prove unauthorized access. Deep access risks data exposure and exceeding scope.

**Ignoring caches.** The origin may be protected while the CDN still serves cached private content. Test the actual delivery path.

**Not retesting after patching.** Config changes might not apply to every instance or route. Repeat tests with a clean anonymous client.

## 18. Unauthenticated testing checklist

- [ ] Scope, network source, timeframe, and request types are approved.
- [ ] Hostnames, routes, APIs, and assets are verified in scope.
- [ ] Endpoints are classified by public or authentication requirement.
- [ ] Test client holds no pre-existing cookies, tokens, or credentials.
- [ ] Checked websites, APIs, static files, admin, and auxiliary endpoints as appropriate.
- [ ] Inspected status, redirects, body, headers, CORS, and caching.
- [ ] No deep access or bulk downloading of sensitive data occurred.
- [ ] Evidence is redacted and stored in a controlled repository.
- [ ] Findings have clear owners, impact, priority, and recommendations.
- [ ] Retested with an anonymous client after remediation.
- [ ] Inventory and API catalog updated when new entry points appear.

## 19. Applied exercise

An e-commerce application has the following in-scope entry points: product catalog page, customer profile API, invoice download endpoint, admin page, health check, and OpenAPI documentation. The system owner states that only the product catalog and minimal health status are permitted to be public; the remaining items require authentication.

When testing with a clean client, the learner observes these simulated results:

| Entry Point | Observed Result |
|---|---|
| `GET /catalog` | 200, contains only product names and prices |
| `GET /api/profile` | 200, returns test account's email and address |
| `GET /invoice/test-id` | 302 to login page |
| `GET /admin` | 200, returns login HTML; no admin data visible |
| `GET /health` | 200, returns `{"status":"ok"}` |
| `GET /openapi.json` | 200, publishes routes and schemas of the entire API |

Complete the following tasks:

1. Classify which results match the design and which require investigation or reporting.
2. Explain why the 200 responses on the admin page and OpenAPI docs require inspecting content and disclosure policy before concluding.
3. Specify minimal evidence to preserve for the profile API returning data unauthenticated.
4. Propose fixes at the server, gateway, and cache layers if there is a risk of serving private data.
5. Write retest criteria for each entry point after remediation.
6. State boundaries to avoid accessing additional real data or performing state-changing actions.

The output must include an endpoint table, access expectations, observed results, evidence, priority, owner, and re-verification criteria. In the scenario where the profile API returns private data, stop deep access after collecting minimal evidence and report per procedure.

## Conclusion

Unauthenticated testing shows how the public surface actually responds to an unlogged-in client. Clearly define scope and access contracts, establish a clean session, inspect each entry point with safe requests, analyze content and caching, and record minimal evidence. When unintended access is found, notify the owner, fix it server-side, and retest to confirm data and functionality are properly protected.

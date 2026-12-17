# Checking Logs, Artifacts, and Browser Storage Against Design

An OAuth 2.0/OpenID Connect (OIDC) design may stipulate that tokens stay strictly in the backend, callbacks never log authorization codes, and browsers never store long-lived refresh tokens. Yet those rules only hold value when verified against the running system and the artifacts actually shipped. Middleware may unexpectedly log headers, APMs may capture full URLs, source maps may retain internal config, and frontends may inadvertently persist tokens into `localStorage`.

Data-protection testing must cover three surfaces: logs and telemetry, built or distributed artifacts, and browser storage state. The objective is to prove credentials and account data appear solely where permitted by design, without being copied into diagnostic channels or release packages unintentionally. This lesson shows how to turn design requirements into testable criteria, use safe canary data, audit end-to-end pipelines, and integrate checks into CI/CD.

## 1. Testing Objectives and Scope

OAuth/OIDC uses multiple data types with differing sensitivity. Before testing, specify each data type and where it is permitted to exist.

| Data | Example | Typical Testing Requirement |
|---|---|---|
| Access token | Bearer token for calling APIs | Must not appear in URLs, logs, traces, crash reports, or artifacts; sent only to resource servers over designed channels |
| Refresh token | Credential for obtaining new access tokens | Absent from browser storage when design uses BFF; never logged or packaged into artifacts |
| Authorization code | Callback code exchanged for tokens | Never logged at proxy/app/APM; callback processes quickly and scrubs URL after extracting parameters |
| ID Token | OIDC assertion | Never logged raw or sent to analytics; retained only at components performing verification per design |
| `code_verifier` | Per-transaction PKCE secret | Absent from logs, URLs, source maps, or telemetry; bound to the exact transaction |
| Client secret / private key | Confidential client credential | Absent from frontend bundles, source maps, packages, images, logs, or CI artifacts |
| Session cookie | Application session cookie | Value never logged; cookie attributes match chosen session model |
| Account data | Email, subject, tenant, profile info | Collected only where permitted; absent from metric labels or unintended public artifacts |

Scope extends beyond the application itself. A request can traverse browsers, CDNs, WAFs, reverse proxies, gateways, backends, token endpoints, APIs, log collectors, APMs, and storage backends. An artifact can pass through build runners, package registries, container registries, CDNs, and user devices. Testing only one layer does not prove the remaining layers are safe.

## 2. Turning Design Into Testable Criteria

Before writing tests, build a matrix linking each security requirement to inspection locations and expected evidence. Example:

| Design Requirement | Inspection Location | Expected Outcome |
|---|---|---|
| Never log `Authorization` or cookies | Application logs, proxy logs, APM, and traces | No canary values or encoded variants present |
| Callback does not retain codes in URL long-term | Browser history and callback flow | URL is cleaned after handling; code never enters logs |
| BFF keeps OAuth tokens server-side | Browser storage, cookies, and network | Browser holds only designed session cookie; receives no access/refresh tokens |
| SPA keeps access tokens in memory only | `localStorage`, `sessionStorage`, IndexedDB, Cache Storage | No tokens after reload or inside persistent storage |
| Client secret exists only on backend | JS bundles, source maps, packages, images | No secret canary found in frontend or release artifacts |
| Telemetry uses allowlisting | Logs, metrics, traces, baggage | Only approved fields present; no raw claims or credentials |
| Diagnostic artifacts are scrubbed | HARs, crash reports, support bundles | No tokens, cookies, codes, or unnecessary account data |

Every criterion needs an owner, severity, test environment, evidence collection method, and pass/fail rule. If design permits data at a specific location, document the rationale, retention window, and authorized access group. Avoid vague statements like "do not store sensitive data" without specifying which data and where.

### Test Policy Example

```yaml
security_data_policy:
  browser:
    bff:
      allowed_persistent_values:
        - application_session_cookie
      forbidden_values:
        - access_token
        - refresh_token
        - id_token
        - client_secret
    spa:
      persistent_token_storage: forbidden
      access_token_memory_only: true
  telemetry:
    forbidden_fields:
      - authorization
      - cookie
      - set-cookie
      - access_token
      - refresh_token
      - id_token
      - code
      - code_verifier
      - client_secret
      - private_key
  artifacts:
    forbidden_content:
      - production_credentials
      - private_keys
      - live_tokens
      - environment_secret_files
```

This is an illustrative policy, not a standard schema. Tailor it to your actual architecture. SPAs and BFFs follow different storage models; never apply identical expectations to every client type.

## 3. Using Canary Data Instead of Real Credentials

Never use production access tokens, refresh tokens, session cookies, client secrets, or private keys as test data. Instead, create distinct canary strings with no real access that are easy to locate during inspection.

Examples:

```text
CANARY_ACCESS_TOKEN_DO_NOT_USE_7f31
CANARY_REFRESH_TOKEN_DO_NOT_USE_2a91
CANARY_ID_TOKEN_DO_NOT_USE_4c82
CANARY_AUTH_CODE_DO_NOT_USE_9d10
CANARY_CODE_VERIFIER_DO_NOT_USE_6e53
CANARY_CLIENT_SECRET_DO_NOT_USE_1b74
CANARY_SESSION_COOKIE_DO_NOT_USE_8a26
CANARY_PRIVATE_KEY_MARKER_DO_NOT_USE_3f19
```

Canaries should be unique per test run to trace copies. Never craft strings easily mistaken for live tokens or use partially masked real secrets. For private keys, use an untrusted test key and a dedicated marker; never place production private keys in fixtures.

Check both literal forms and transformed representations that may occur across the system:

- URL percent-encoded, Base64, or JSON-escaped;
- varying header capitalization;
- values nested inside JSON or form bodies;
- strings inside exception messages, stack traces, or breadcrumbs;
- values containing whitespace, newlines, or delimiters;
- fake tokens placed inside callback fragments or queries;
- values copied via trace baggage or log contexts.

Not every encoding needs detection by one universal regex. Check formats actually produced by each component and verify filters miss no known variants.

## 4. End-to-End Log and Telemetry Inspection

Logging tests must cover the entire request path, not just the application logger. For the Authorization Code Flow, create a synthetic transaction and trace canary codes, verifiers, and tokens across callback, token exchange, API calls, refresh, revocation, and logout.

Sources to inspect:

- Browser console, client-side logs, and frontend error reporting.
- CDN, WAF, load balancer, reverse proxy, and API gateway logs.
- Web server access/error logs.
- Application logs and exception reports.
- APM spans, distributed traces, span attributes, and baggage.
- Metric labels, exemplars, and alert annotations if present.
- Crash reports, analytics events, and support/diagnostic bundles.
- Log collectors, intermediate queues, backend indices, and investigative exports.

### Header and Body Checks

Ensure the following fields are stripped or redacted wherever unneeded:

```text
Authorization
Proxy-Authorization
Cookie
Set-Cookie
access_token
refresh_token
id_token
client_assertion
client_secret
code_verifier
```

For the token endpoint, never capture full request/response bodies in traces or debug logs. For callbacks, never log full URLs carrying `code` and `state`. For APIs, log route templates, status codes, durations, and error categories rather than full URLs with query strings.

### Metrics and Traces Checks

Metrics must never use emails, `sub`, session IDs, token IDs, or IPs as labels without explicit purpose and controls. High-cardinality values inflate cost and enable correlating user account activity.

Traces must not contain credentials in span attributes or baggage. Audit automatic HTTP instrumentation, which often captures URLs, headers, and exception contexts. Use allowlists for collected headers and disable body capture unless explicitly approved.

### Test Outcome Criteria

A passing test must prove the canary appears in zero telemetry layers within scope. If a canary surfaces in an export or intermediate queue, that remains a failure even if the primary dashboard redacts it. Record pipeline name, timestamp, test run ID, and inspected locations; omit canary credentials from reports outside necessary scope.

## 5. Inspecting Build and Release Artifacts

Artifacts encompass any file or package built, stored, or distributed during development. In OAuth/OIDC, artifacts can inadvertently embed credentials via build configurations, environment files, source maps, debug outputs, or test data.

Artifact types to inspect:

| Artifact | Common Risk | Inspection |
|---|---|---|
| Frontend bundle | Client secrets, internal endpoints, sample tokens, or test data | Scan minified JS/CSS and chunk files |
| Source map | Source code, comments, config variables, internal paths, and sensitive strings | Inspect published `.map` files; verify whether public publishing is needed |
| Mobile package | Embedded secrets, fixture tokens, debug configs, or verbose logs | Scan APKs/IPAs and packaged resources |
| Backend package | `.env` files, sample credentials, keystores, or production configs | List archive contents and scan for secrets |
| Container image | Secrets in layers, build arguments, environment, or history | Scan every layer and image metadata |
| CI artifacts | Test reports, console output, HARs, snapshots, and environment dumps | Scan every uploaded job file |
| SBOM/manifest | Package info and dependency versions | Ensure no secrets or account data are attached to metadata |
| Support bundle | Logs, configs, caches, database snapshots, or browser exports | Check allowlists and redaction prior to sharing |

### Scanning Secrets in Artifacts

Run secret scanners against post-build output directories, not only the source repository. Build-time environment substitution or plugins can inject secrets into bundles. Scan inside archives and extracted contents; inspect container image layer history because deleting a file in the final layer does not erase it from earlier layers.

Do not rely solely on finding one exact canary string. Combine:

- Secret scanning with suitable patterns and entropy checks.
- Time-bound, owner-assigned allowlists for known test strings.
- Checks for sensitive files/paths like `.env`, key stores, PEM, P12/PFX, JSON credentials, and debug configs.
- Inspection of source maps, bundles, package metadata, and container layers.
- Per-run canary scans to confirm the scanner actually detects planted test fixtures.

Handle false positives under strict governance. Never exempt entire directories or broad patterns, as that can mask real credentials. Record exact file, line or fingerprint, justification, and review date.

### Checking Configuration Sources

Client secrets and private keys must never enter frontend builds. For SPAs or native public clients, never embed shared secrets in bundles or packages; use Authorization Code + PKCE and public client configuration. Backend credentials should be injected at runtime from a secret manager or key management system rather than baked into images.

Build logs are artifacts too. Audit build commands, environment dumps, debug outputs, and CI steps to verify they do not print environment variables or secret-store contents. Never run `set`, `env`, `printenv`, or similar commands in production pipelines if outputs may be persisted unfiltered.

## 6. Inspecting Diagnostic Artifacts and Support Data

When users encounter login errors, support teams may ask for HAR files, screenshots, browser console logs, or diagnostic bundles. These often contain:

- Callback URLs with authorization codes and `state`;
- `Authorization` or `Cookie` request headers;
- Token endpoint request/response bodies;
- UserInfo or API responses containing account data;
- Browser storage exports;
- URLs containing query strings or fragments;
- Tenant details, emails, IPs, and device identifiers.

Build export workflows using allowlists. Never collect full HARs or storage dumps by default. If network captures are necessary, provide credential-scrubbing instructions prior to upload and automated product-side redaction tooling. Remind users never to send tokens or cookies over chat, email, or issue trackers.

Test support bundles using synthetic accounts and canary data. Inspect raw files, archives, filenames, manifests, previews, and data transmitted to support systems. Do not check only UI previews if downloadable bundles carry extra data.

## 7. Inspecting Browser Storage by Application Model

Browser storage must be tested against the concrete design. No single expectation applies to both SPAs and BFFs.

| Storage Location | Inspection | Risk to Detect |
|---|---|---|
| `localStorage` | Enumerate all keys/values after login, refresh, logout, and reload | Access/refresh/ID Tokens or personal data persisting beyond design |
| `sessionStorage` | Inspect per tab and after closing/reopening tabs | Tokens or sensitive data retained longer than required |
| IndexedDB | Inspect databases, object stores, and records | Tokens, claims, or sensitive responses persisted by SDKs/caches |
| Cache Storage | Inspect service worker caches and API responses | Responses with profiles or auth data cached unintentionally |
| Cookies | Inspect name, value, domain, path, expiry, `Secure`, `HttpOnly`, `SameSite` | Insecure session cookies or tokens placed directly in cookies against design |
| Browser history | Inspect URLs after callback and navigation | Codes/tokens lingering in URLs or history |
| In-memory state | Inspect via test hooks or instrumentation in test environments | Tokens retained after logout or shared outside session scope |
| Service worker | Inspect scripts, messages, caches, and lifecycle | Tokens or sensitive responses cached/forwarded unintentionally |

### For SPAs

If design mandates access tokens reside strictly in JavaScript memory, verify post-login that tokens are never written to `localStorage`, `sessionStorage`, IndexedDB, or Cache Storage. After reload, the app must perform its designed session recovery flow; it must never silently retrieve tokens from an unapproved persistent store.

Inspect SDKs, state managers, persistence middleware, and debug plugins. A library may automatically serialize entire application state into `localStorage`, dragging tokens along even when login code does not write there directly. Also verify state after logout and when users switch accounts.

### For BFFs

When a BFF holds access/refresh tokens server-side, the browser must never receive those tokens in response bodies, JavaScript state, storage, or URLs. The browser typically holds only an application session cookie. Verify cookies have appropriate `HttpOnly`, `Secure`, `SameSite`, constrained domain/path, and designed lifetime.

An `HttpOnly` cookie does not stop browsers from sending the cookie automatically and does not prevent CSRF on its own. Test CSRF tokens or equivalent protections, `Origin` validation per policy, and confirm state-changing endpoints never accept GET. Never confuse a BFF session cookie with an OAuth refresh token.

### For Native Apps

Native apps do not use browser storage like SPAs, yet they may store tokens in platform secure storage, backups, shared preferences, or app files. Check designed storage locations, access permissions, backup policies, logs, and crash dumps. Never embed client secrets in packages, since public clients cannot protect shared secrets.

## 8. Inspecting Callbacks, History, and Post-Login URLs

Authorization Code Flow still delivers authorization codes to callbacks via the front-channel. Codes are single-use credentials and must be processed promptly.

Verify the following:

1. Callback receives exact `code` and `state`; rejects duplicate, missing, or malformed parameters.
2. `state` matches the pending transaction and is used only once.
3. Code is exchanged at a trusted token endpoint over HTTPS with the transaction's matching PKCE verifier.
4. Callback does not load analytics, tracking pixels, or third-party scripts prior to handling the code.
5. URL is scrubbed after extracting needed parameters, e.g., via `history.replaceState`.
6. Response carries `Referrer-Policy: no-referrer` and `Cache-Control: no-store` per callback design.
7. Proxies, web servers, and APMs do not log raw callback queries.
8. No access tokens or refresh tokens appear in URLs after redirects.

Cleaning URLs in the browser does not erase copies already recorded by proxies or APMs. Tests must inspect both browser history and log pipelines.

## 9. Inspecting Cookies, Caches, and Service Workers

Session cookies must be verified on live responses, not merely by reading source code:

| Attribute | Typical Expectation | What to Confirm |
|---|---|---|
| `Secure` | Set in HTTPS environments | Cookie is never sent over plain HTTP |
| `HttpOnly` | Set on BFF session cookies | JavaScript cannot read cookie value |
| `SameSite` | `Lax`, `Strict`, or `None` per flow | Matches redirect and cross-site needs; `None` requires `Secure` |
| `Domain` | Scoped tightly | Cookie is not exposed to unnecessary subdomains |
| `Path` | Route-restricted if suitable | Cookie sent only to required application paths |
| `Expires`/`Max-Age` | Matches session lifetime | Cookie does not outlive policy |

Verify cache headers on callbacks, token endpoints, and responses carrying personal data. Sensitive responses typically need `Cache-Control: no-store` or explicit policy headers. Confirm CDNs, browser caches, and service workers do not cache responses containing tokens or account data against design.

Service workers can intercept requests, cache responses, or post messages across pages. Audit caching strategies, URL matching, message payloads, and persisted data. Never apply a blanket caching rule to token endpoint responses or sensitive API responses.

## 10. Testing After Logout, Account Switch, and Expiration

Signing out must clear or invalidate state per the application model. Verify:

- Access/refresh/ID Tokens are absent from storage locations designated for deletion.
- BFF session cookies are cleared or server-side sessions invalidated.
- Late-arriving refresh responses do not restore a logged-out session.
- Browser back/forward does not reveal sensitive data from cached pages.
- Switching accounts retains no data, claims, or caches from the prior account.
- Switching tenants does not bleed caches or state from the old tenant.
- Expired access tokens do not cause the app to store copies of new tokens outside designed locations.
- Refresh token rotation does not leave multiple credential copies across tabs or processes.

Test open tabs, new tabs, browser restarts, private browsing if supported, and multiple profiles. Clearing local state does not replace revocation at the authorization server; verify both layers when required by design.

## 11. Automating in CI/CD

Checks can be staged to catch flaws early:

| Stage | Checks | Release Gate |
|---|---|---|
| Pull request | Secret scan source, config, and fixtures; logging schema tests | Real secrets or disallowed fields in event schemas found |
| Build | Scan bundles, source maps, packages, archives, and container layers | Canary credentials or real secrets present in unauthorized artifacts |
| Integration test | Execute OAuth/OIDC flows with canaries; collect logs/traces and browser state | Credentials appear in telemetry or disallowed storage |
| Browser E2E | Inspect storage, cookies, history, caches, logout, and account switching | Tokens stored wrongly or cookies missing required flags |
| Staging | Inspect proxies/APMs/collectors/exports end-to-end | Telemetry paths or artifacts contain forbidden data |
| Release | Scan final artifacts and verify production configuration | Real secrets, env files, or disallowed debug configs present |
| Post-deploy | Controlled canaries; monitor redaction errors and storage behavior | New leakage evidence or out-of-contract changes detected |

Never run scanners solely on the source repository. Scan built outputs and final packages before publishing. Never use production tokens in CI; use test issuers/clients and unprivileged canaries.

### Pipeline Logic Example

```text
build application
scan source and configuration
scan built artifacts and container layers
run OAuth/OIDC integration tests with canary values
collect logs, traces and browser diagnostics
assert forbidden canary values are absent
inspect browser storage and cookie attributes
run logout, refresh and account-switch tests
publish only if all required checks pass
```

Pipelines must archive test results and scanned artifact locations. If a scanner fails or cannot read an artifact, do not treat that as a pass. Distinguish "no secrets found" from "unable to inspect file."

## 12. Governing False Positives and Exceptions

Secret scanners can flag public strings, fixtures, or test markers. A valid exception must:

- specify the exact file and exempted pattern;
- explain why the value is not a real credential;
- include an owner and expiration date;
- never exempt whole directories or file extensions;
- be re-reviewed whenever artifacts or dependencies change.

If a scanner fails to detect a canary planted in a fixture, the scanner test has not proven detection works. Maintain dedicated tests for the scanner and pipeline itself. If an artifact is encrypted or compressed in a format the tool cannot read, unpack it or use a compatible scanner before concluding.

## 13. Evidence and Test Reports

Reports must allow others to reproduce findings without exposing credentials. Record:

- test run ID and app/SDK/instrumentation versions;
- environment, browser/version, and client type;
- canary categories used without copying full values;
- log pipelines, artifacts, and storage areas inspected;
- counts of checked locations and pass/fail results;
- exposed files/fields by path and data type with values redacted;
- severity, remediation owner, and retest criteria.

Never attach HARs, browser storage dumps, raw traces, or credential-bearing artifacts to ordinary reports. When detailed evidence is required, store it in an access-controlled incident vault with short retention and sensitive-data handling procedures.

## 14. Reference Test Case Matrix

| ID | Scenario | Evidence Checked | Expectation |
|---|---|---|---|
| TEL-01 | Canary tokens traverse token exchange | App/proxy/APM logs and traces | No access/refresh tokens or codes present |
| TEL-02 | Callback carries code and state | Web server logs, APM, and browser history | Code unlogged; URL scrubbed |
| TEL-03 | Request carries `Authorization` and `Cookie` | Gateway, proxy, and app logs | Header values stripped or redacted |
| TEL-04 | API error raises exception | Error logs and crash reports | No request bodies, tokens, or cookies |
| ART-01 | Production frontend build | JS bundles and source maps | No client secrets, private keys, or sensitive token fixtures |
| ART-02 | Backend container build | Image layers, configs, and history | No secrets in layers or metadata |
| ART-03 | CI report upload | Test reports, console output, and artifact archives | No real credentials or real account data |
| BRW-01 | Login per SPA memory-only design | `localStorage`, `sessionStorage`, IndexedDB, Cache Storage | No persistent tokens |
| BRW-02 | Login per BFF design | Browser network and storage | Only session cookie present; browser receives no OAuth tokens |
| BRW-03 | Logout | Storage, cookies, history, and back navigation | Session invalidated and sensitive data cleared per design |
| BRW-04 | Multi-tab concurrent refresh | Storage and network requests | One refresh operation per token generation; no old tokens saved |
| BRW-05 | Account/tenant switch | Storage, caches, and UI state | No residual data from prior account/tenant |
| SW-01 | Service worker handling API responses | Cache Storage and worker messages | No tokens or sensitive responses cached against design |

This matrix is a baseline. Each product must add tests tailored to its actual flows, token types, storage targets, and telemetry providers.

## 15. Handling Detected Leaks

If a canary or real credential surfaces in logs, artifacts, or browser storage against design, follow incident procedures:

1. Halt publishing or distribution of affected artifacts if they contain real credentials.
2. Identify data types, environments, timestamps, and copies created.
3. If real credentials leaked, revoke tokens/grants or rotate secrets/keys/certificates across the impact scope.
4. Restrict access to affected logs, traces, artifact registries, and support bundles.
5. Purge copies per retention policies, legal holds, and applicable regulations.
6. Audit for anomalous credential usage; never paste credentials into tickets or chat.
7. Fix the capture source, build configuration, or storage behavior causing the leak.
8. Re-run tests with fresh canaries and verify all related pipelines.

Do not delete a single log entry and consider the incident closed. Copies may linger in replicas, exports, backups, caches, or user devices. Document everything verified and any copies that could not be purged.

## 16. Design-Verification Checklist

- [ ] Maintain a security requirement matrix mapping data, storage location, test cases, and expected results.
- [ ] Use unprivileged canary data; never use production credentials in tests.
- [ ] Application/proxy/APM logs contain no tokens, codes, verifiers, cookies, or secrets.
- [ ] Metrics never use subject, email, session ID, or tokens as labels outside policy.
- [ ] Traces/baggage and crash reports contain no credentials or unnecessary account payloads.
- [ ] Callback codes are unlogged; URLs are scrubbed with proper cache/referrer headers.
- [ ] Frontend bundles, source maps, mobile packages, backend archives, and container layers are scanned.
- [ ] CI outputs, test reports, HARs, and support bundles are inspected/redacted.
- [ ] Browser storage is inspected across `localStorage`, `sessionStorage`, IndexedDB, Cache Storage, and in-memory state per design.
- [ ] Cookies are inspected directly for `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, and lifetime.
- [ ] Service workers and browser caches do not store sensitive responses against design.
- [ ] Logout, refresh, account switches, and tenant switches leave no stale credentials/data against design.
- [ ] CI/CD blocks artifacts containing real secrets or disallowed canary credentials.
- [ ] Scanners are tested with planted canaries, govern false positives, and never exempt entire directories.
- [ ] Redacted reporting and leak-response runbooks are in place.

Inspecting logs, artifacts, and browser storage must prove the design is enforced across data creation, transmission, storage, and distribution layers. Using safe canaries, scanning post-build outputs, observing end-to-end telemetry, and verifying client-specific storage exposes unintended credential copies before they become production incidents.

# Selecting Scan Capabilities Based on Edition and Granted License

**Seeing a "Scan" button in a tutorial or an extension named "scanner" does not prove the running tool is licensed to execute Burp Scanner.** A user of Burp Suite Community Edition can intercept HTTP, edit requests in Repeater, and manually examine application behavior. A user of Burp Suite Professional gains **Burp Scanner** for automated crawling and auditing. An organization holding **Burp Suite DAST** can orchestrate multi-site/API scanning, manage resources, use API users, and integrate with CI/CD. These workflows differ across **licensing, permissions, execution capabilities, target impact, and evidence**.

This lesson belongs to the **DAST with Burp Suite** chapter of the **DEVSECOPS_SAST_DAST** module. The module's goal is **distinguishing SAST and DAST; reading, verifying vulnerabilities, and integrating Semgrep, CodeQL, and OWASP ZAP with CI/CD**. In this lesson, you learn how to **select Burp features appropriate to your edition and granted license**, rather than treating Community, Professional, DAST, legacy Enterprise, and Burp AT as interchangeable packages.

**Reference baseline:** PortSwigger documentation was reviewed through **2026-12-07**, including pages updated **2026-12-02**. PortSwigger changes product names, features, settings, and license terms over time. The comparison tables here are a **starting point for evaluation**, never a substitute for contracts, account pages, the licensing UI, and hands-on verification on the exact running version.

**Learning outcomes:** After this lesson, you will be able to:

- Accurately distinguish **Community Edition, Professional, Burp Suite DAST Cloud/self-hosted**, and **Burp AT** as separate products.
- Differentiate **Proxy, HTTP history, Repeater, Intruder, Decoder, Sequencer, Comparer, Collaborator, Burp Scanner, and BChecks/BApps** by task and entitlement.
- Select the right task: **manual interception, crawl, crawl-and-audit, audit selected items, live passive crawl/live audit, API-only scans**.
- Verify **license activation, edition, version, scan concurrency, deployment type, extensions, and API permissions** before planning usage.
- Design **safe test scans** bounding scope, rate, destructive routes, accounts, sessions, and test data.
- Measure **discovery/execution/validated endpoint coverage** without concluding 0 alerts = 0 vulnerabilities.
- Deploy Burp Suite DAST **CI-driven scans** when the proper server/license exists; when limited to Community or Professional, never claim enterprise orchestration.
- Analyze **false positives/false negatives, evidence quality, and quality gates**, complementing with Semgrep/CodeQL SAST, ZAP, or security integration tests as fit.

> **Usage boundary:** Intercept, test, replay, or scan only applications and accounts authorized by their owner. Active scanning can send payloads, write/delete data, create accounts, and impact databases and downstream services. Never scan production or third-party systems without explicit approval and scope. All examples use `example.test` domains, synthetic data, tenant A/B accounts, and isolated staging environments; no live attack commands target public systems. **The illustrative commands and configs in this lesson have not been executed.**

## 1. Core Question: How Does "Licensed" Differ from "Runnable"?

Check at least **five layers**:

1. **Product:** Burp Suite Community, Professional, DAST, or Burp AT?
2. **Version/build:** current desktop/scanner/server build supporting the features and config syntax?
3. **License/contract:** is the Professional key activated? Is the DAST server active? Are concurrent scans and add-on entitlements sufficient?
4. **Configuration/permission:** is Burp Scanner selected, BCheck enabled, scan configuration properly scoped, and the user permitted to start scans?
5. **Verified behavior:** did a real scan run inside a sandbox, detect a fixture case, or at least produce valid traffic and a report with a healthy scan status?

Distinguish these labels:

| Conclusion Level | Meaning | Evidence |
|---|---|---|
| **DOCUMENTED** | Vendor documents the capability for a specific product/release | Official doc link, update date |
| **LICENSED** | Entitlement granted by key/contract/license instance | Shareable license summary |
| **AVAILABLE** | Feature and permission exist in UI/API | Version, user role, feature setting |
| **CONFIGURED** | Scope, scan profile, auth, checks, and resources are set | Secret-redacted config snapshot |
| **VERIFIED** | Ran cleanly on target build and defined case | Scan ID, traffic, and report |
| **PARTIAL** | Met only a subset of protocols/roles/methods or has constraints | Gap table and test evidence |
| **NOT_LICENSED** | Feature omitted from entitlement | Edition/license evidence |
| **NOT_SUPPORTED** | Absent in this version/product | Product/version-specific docs |
| **INCOMPLETE** | Unresolved due to network/scan/login/resource failure | Errors/statuses/logs, never 0 issues |
| **NOT_TESTED** | Not yet run; insufficient evidence | Testing backlog |

**Do not equate `NOT_LICENSED`, `NOT_SUPPORTED`, and `INCOMPLETE`.** A CI request returning 401 may indicate missing API permissions rather than proving the company lacks a DAST license.

### 1.1. Capability Selection Flowchart

~~~mermaid
flowchart TD
    G["Testing objective"] --> E{"Product/edition verified?"}
    E -- "Community" --> C["Proxy, Repeater, Decoder, Intruder demo"]
    E -- "Professional" --> P["Manual toolkit + Burp Scanner + Collaborator"]
    E -- "Burp Suite DAST" --> D["Site/API scans, schedules, CI-driven scans, APIs"]
    E -- "Burp AT" --> AT["Agentic tests - separate license, Cloud"]
    E -- "Unknown" --> V["Verify version/license first"]
    C --> R["Manual evidence + independent tests"]
    P --> S["Crawl/audit config + authenticated lab scan"]
    D --> S
    S --> T["Scope, consent, credentials, limits"]
    R --> F["Triage + coverage + CI policy"]
    T --> F
~~~

## 2. Product Line: Burp Suite Is Not Just "Free vs. Paid"

### 2.1. Burp Suite Community Edition

Community supplies essential **manual testing** tools:

- **Proxy** for intercepting HTTP(S), with WebSocket support and history.
- **Repeater** for deliberate request resending.
- **Decoder**, **Sequencer**, and **Comparer** as supporting utilities.
- **Intruder demo** with restrictions compared to Professional.
- Certain **extensions**, though some require Professional features/versions or runtime support.

**Lacks the full automated Burp Scanner web vulnerability scanner of Professional.** You cannot call a manual Repeater campaign an **automatic crawl-and-audit** merely because an operator inspected many requests.

### 2.2. Burp Suite Professional

Professional includes Community features plus:

- **Burp Scanner**: crawls web apps/APIs and audits vulnerabilities.
- **Automatic crawl/content discovery**, including browser-powered scans.
- **Full Intruder** and related scan options.
- **Burp Collaborator** for out-of-band (OAST) checks.
- **Project files**, reporting/scan workflows, and **Pro-exclusive extensions**.
- **Custom scan checks** such as **BChecks** and Java/Montoya scripts per version.

Professional targets a **desktop-driven workflow** for an individual tester or licensed user; **it does not imply a DAST server, central scheduling, API orchestration, or a licensed concurrent scanning fleet**.

### 2.3. Burp Suite DAST

Late-2026 PortSwigger docs use **Burp Suite DAST** for the organizational-scale scanning product in the **Burp Suite enterprise platform**. DAST offers **Cloud and self-hosted** options and provides:

- Management of **Sites** (web applications, APIs), folders, and scan configurations.
- Schedules, scan history, issues, reporting, and team RBAC.
- Scanning resources/scanning machines and concurrency limits.
- API users and **GraphQL API/REST API** per entitlement/permissions.
- **CI-driven scans** running Burp Scanner inside a CI Docker runner and reporting back to the DAST server.
- Integrations with CI/CD, issue trackers, and notifications per configuration.
- Features like API schema import, recorded logins, and BApps/BChecks depending on support/version.

**DAST is not merely a larger Burp Professional window.** It requires its own server instance, licensing, accounts/roles, scanning infrastructure, and data governance.

### 2.4. Burp AT Is a Separate Product

In 2026, **Burp Suite enterprise platform** documentation distinguishes **Burp Suite DAST** from **Burp AT** (agentic tests), which is **purchased separately** and currently described as **Cloud-only**. Never assume owning DAST entitles you to Burp AT or agentic features. For any AI/agentic capability, verify **entitlement, data handling, access controls, and safety policies** separately.

### 2.5. Legacy "Burp Suite Enterprise Edition" Documentation

When reading older blogs, videos, or CI guides referencing **Burp Suite Enterprise Edition**, reconcile them with your live **Burp Suite DAST** deployment, version, and migration guidance. Never copy API payloads or CI plugins from legacy Enterprise into newer DAST without checking compatibility.

## 3. Feature Matrix by Product

| Feature | Community | Professional | Burp Suite DAST | Burp AT |
|---|---|---|---|---|
| Interactive manual Proxy/HTTP history | Yes | Yes | Does not replace desktop proxy | Not a manual toolkit |
| Repeater/Decoder/Comparer/Sequencer | Yes as desktop tools | Yes | Not assumed inside dashboard | Separate workflow |
| Intruder | Demo/throttled | Full | Not desktop Intruder by default | Agentic tests may use distinct capabilities per docs |
| Automated **Burp Scanner** | **No** | **Yes** | **Yes** for sites/APIs | Independent workflow |
| Desktop crawl and audit | No | Yes | Configured per site/scan in DAST | Not a desktop scanner |
| Live passive crawl/live audit | Not Scanner automation | Yes per scan tasks/profile | Managed per site | Not equivalent |
| API-only scans | No automated Burp Scanner | Yes | Yes | Different workflow |
| Burp Collaborator/OAST | No full Pro support | Yes | Scanner supports checks per config | Do not assume |
| BChecks/custom scanner checks | No full scanner to execute them | Yes | Runs in scans when configured | Verify separately |
| BApp/extensions | Partial | Broad, including Pro-only | DAST supports extensions/BChecks per deployment | Do not assume same entitlement |
| Desktop project files saving state | Limited | Yes | Site/scan database/reports instead | Not equivalent |
| Organization-wide scheduled scans | No | No DAST server included | Yes | Product-specific schedules/agentic workflows |
| DAST CI-driven Docker scans | **No** | Not granted by Professional key alone | Yes, requires DAST server | Do not assume bundled |
| GraphQL/REST DAST management via API user | No | Desktop license grants no DAST API | Yes | Separate API if any |

**Legend:** "Yes" means documentation describes the feature for that product—**it does not guarantee every version, platform, or license supports it**. "No" entries do not prevent scripting external tools yourself; they state **you must not claim native licensed Burp Scanner/DAST capabilities**.

### 3.1. Do Not Confuse "Intruder" with an "Automated Vulnerability Scanner"

Intruder repeats requests by injecting payload lists into insertion points; the tester designs payloads, rates, response comparisons, and conclusions. It **does not replace Burp Scanner's crawl→audit checks**. Community provides a demo Intruder; Professional provides the full version. Respect scope/rates and avoid brute-forcing or locking out real accounts.

### 3.2. Do Not Confuse an Extension Named "Scanner" with Scanner Licensing

A BApp may emit requests or raise alerts, yet installing an extension **never grants a Burp Scanner license** if the product lacks it. Some BApps require Professional APIs or versions and won't load in Community. Verify support, licensing, and extension source before use.

## 4. Choose Based on Objective, Not Software Branding

| Team Question | Appropriate Check | Minimum Prerequisites |
|---|---|---|
| "How does the app transmit cookies and CSRF tokens?" | Proxy/HTTP history + Repeater | Community suffices for manual review |
| "Test one request with valid and malformed inputs?" | Repeater | Scope, test account, no destructive actions |
| "Compare two responses for tenant B data leaks?" | Repeater + Comparer, integration tests | A/B fixtures and expected oracles |
| "Automatically discover new pages/flows?" | Burp Scanner Crawl | Professional/DAST and scan profile |
| "Automatically run checks across insertion points?" | Burp Scanner Audit or BChecks | Professional/DAST, active consent |
| "Spot bugs passively while a tester browses?" | Live passive crawl / Live audit | Professional, proper config |
| "Scan an OpenAPI 3.1 API periodically?" | API-only scan / DAST API site | Professional/DAST, schema, auth |
| "Run nightly scans across 300 sites with resource pools?" | Burp Suite DAST | License, concurrency, RBAC, fleet |
| "Emit JUnit XML for CI?" | DAST CI-driven scans | DAST server, API user, Docker runner |
| "Trace source code to SQL sinks?" | Semgrep/CodeQL SAST | Not Burp Scanner |
| "Test business BOLA across owners A/B?" | API integration security tests + manual Burp | Fixtures, roles, state assertions |
| "Want targeted agentic testing?" | Burp AT under separate purchase | Separate Cloud & entitlement |

### 4.1. Rule of Choice Under Tight Budgets

If you only have **Community**, never try to "simulate Burp Scanner" via reckless blasting and report it as vendor-supported automation. Use **manual Proxy/Repeater** for triage, **OWASP ZAP** in test environments for automated DAST, and **Semgrep/CodeQL** for SAST. Evaluate Professional or DAST later based on target count, scan budget, alert quality, session handling, and operational overhead.

## 5. Threat Model for Scanning: "Licensed" Does Not Mean "Target Authorized"

A Professional or DAST license grants permission to run software features—**it grants zero permission to scan any website**. A valid engagement needs:

- **System owner authorization** and an in-scope target definition.
- Explicit allowlist of hostnames, IPs, schemes, ports, and paths.
- Explicit exclusions: real payments, deletes, external mail/SMS, destructive admin routes.
- Test accounts/identities with synthetic roles and tenant IDs, never real customers.
- Scan time window, CPU/request budget, and rate throttling.
- Stop conditions: elevated error rates, latency, queue backlogs, DB growth.
- Restore/cleanup plan and backups per policy.
- Rules for OAST callbacks, DNS, redirects, and external IdPs.
- Post-scan protection of cookies, Authorization headers, scan data, and evidence.
- On-call owner, incident contacts, audit trail, and artifact retention window.

**Burp Scanner can have side effects** when crawling forms or auditing requests. Never label a scan "passive" if the tool still **crawls actively** or runs live audit probes.

### 5.1. Sample Pre-Scan Authorization

~~~yaml
# Illustrative plan, NOT a native Burp config format.
scanAuthorization:
  environment: isolated-staging
  owner: api-team
  authorizedBy: security-owner
  target: https://billing.example.test
  allowedSchemes: [https]
  includedPaths:
    - /api/v1/catalog
    - /api/v1/invoices
    - /ui
  excludedPaths:
    - /api/v1/payments/settle
    - /api/v1/admin/delete
    - /api/v1/exports/email
  permittedMethods: [GET, POST]
  testAccounts: [viewer-A, viewer-B, editor-A]
  maxRequestsPerSecond: 2
  maxDurationMinutes: 20
  oastPolicy: internal-approved-only
  stopOn:
    - persistent-5xx
    - db-fixture-unavailable
    - requests-outside-allowlist
  evidence: restricted-store
  cleanup: restore-test-fixtures
~~~

**Never paste this sample into the Burp UI assuming the scanner enforces it.** It is a policy spec to translate into concrete **Scope, Scan configurations, site logins, network controls, and harness assertions**.

## 6. Checking Desktop Version and Professional License Activation

For **Burp Suite Community/Professional Desktop**, verify:

1. In the app, open **Help → About** (or equivalent for your version) and record build/version/edition. Check PortSwigger docs if menus changed.
2. For **Professional**, enter the **license key** during startup/activation (using proxy/manual activation per docs if needed).
3. Verify the running UI displays the real active edition—not just an icon or installer file named "pro."
4. Open **Dashboard → New scan** in a **test project**; confirm **Crawl**, **Crawl and audit**, **API-only scan**, and **Audit selected items** are present.
5. Run a narrow **sandbox site** trial, confirming actual scan execution and report generation.
6. Monitor network/rates, engine errors, license expiry, and update status.
7. For BApps/Pro-only extensions, verify compatibility/version and load status.

### 6.1. Unified Installer Does Not Change Edition

PortSwigger's 2026 **unified installer** docs explain installation changes—**they do not alter Community features or activate a Professional license**. Never infer from a shared installer that Community now includes Scanner; running edition and activation decide.

### 6.2. Never Share Keys or Bypass Licensing

If a Professional license key expires, isn't activated, or hits contract limits, record **LICENSE_UNAVAILABLE** and have your admin/account owner resolve it. Never borrow unauthorized keys, patch binaries/configs to unlock features, or paste keys into repositories, screenshots, chats, or tickets.

### 6.3. Distinguishing License Errors from Scanner Errors

| Symptom | Likely Cause | Check |
|---|---|---|
| No New scan button in Community | No native Burp Scanner | Verify product/edition |
| Pro opens yet scan launcher is disabled | License/config/version/sandbox issue | Check license, updates, logs |
| Scanner runs yet login gets 401 | Wrong auth/test credentials | Login status / scope |
| Scanner sees only public pages | Session/crawl limits | Recorded login and auth trace |
| Audit finds zero issues | Either clean or low coverage | Scan profile, insertion points, evidence |
| BApp fails to install | API/version/Pro-only dependency | Extension requirements |
| Missing report file | Scan incomplete, export failure, or write permissions | Task status and output path |
| Scan throws certificate errors | Trust/proxy/TLS environment | Trust only authorized test certs |

## 7. Checking Burp Suite DAST Licensing and Quotas

For the new **Burp Suite DAST**, verify **Cloud vs. self-hosted** and the licensing model before configuring fleets.

### 7.1. Inspecting Licenses on a DAST Instance

In the DAST UI, open **Settings → Licensing** (menu names vary by release) to inspect entitlements and status. For self-hosted, docs state **one license covers one DAST server instance**; **scanning machines** attached to that server **do not require separate licenses**, whereas **deploying a second DAST server** requires another license. Never assume buying one Professional seat licenses a DAST server.

### 7.2. Concurrent Scans and Scanning Machines

A **Classic** self-hosted license may specify **concurrent scans**. Alongside licensing lies a **machine resource cap**: a scanning machine has finite CPU/RAM, and site/scan configs enforce timeouts and limits. DAST docs note that when configuring a fixed scanning machine, the **default concurrent scan limit is 1** and can be raised gradually as capacity allows. Check your actual contract: cloud licensing or other models may calculate concurrency differently.

~~~text
Effective parallel scans may be limited by:
  licensed scan concurrency
  scanning machine CPU/RAM and machine scan limit
  scan pool scheduling
  site-level scan schedules and application stability
  organization operational policy
~~~

**Never claim buying 10 scanners grants unlimited parallelism**; license limits and hardware capacity are separate bottlenecks.

### 7.3. Additional Servers and Staging

If you want separate **production** and **staging DAST servers**, self-hosted docs specify a second server instance requires its own license. Attaching a scanner container/worker to an already-licensed server **does not create a second server instance**, provided it complies with contract and deployment docs.

### 7.4. License Differs from Site/Scan Budget

An organization may own a valid DAST entitlement while hitting:

- Scanning pool lacks network access to staging.
- User/API account lacks permission to start scans.
- Site is undefined or mis-scoped.
- Authentication fails.
- Scan config depth/breadth is overly restricted.
- Concurrent scan slots are exhausted.
- API version mismatch.

These are **CONFIGURATION/RESOURCE/ACCESS GAPS**; a hidden "New scan" button does not automatically mean a missing license.

## 8. Classifying Scan Modes Before Selecting One

A DAST engagement breaks down into distinct modes:

| Mode | Burp Feature | Primary Behavior | Risk |
|---|---|---|---|
| **Manual observation** | Proxy + HTTP history | Logs user/tester browser traffic | Browser still emits real requests |
| **Manual verification** | Repeater/Comparer | Replays/edits a single request | Can mutate state |
| **Custom request tests** | Intruder | Sends templated variants | Rate limits / lockouts / side effects |
| **Crawl only** | Burp Scanner Crawl | Discovers routes, links, forms, logins | Crawling sends requests and can submit forms |
| **Crawl and audit** | Burp Scanner | Discovers + runs passive/active checks | Potentially impactful |
| **Audit selected items** | Burp Scanner | Audits specific chosen requests | Does not discover other routes |
| **Live passive crawl** | Live task | Populates Site map from observed traffic | Does not replace full-site scanning |
| **Live audit** | Live task | Audits incoming observed requests | Issues active probes per scan config |
| **API-only scan** | Burp Scanner | Imports/scans an API definition | Must check auth/schemas/method state |
| **Scheduled enterprise scan** | Burp Suite DAST | Runs scheduled scans via pools | Multi-target governance, roles, concurrency |
| **CI-driven scan** | Burp Suite DAST | Docker scanner in CI reporting to server | Runner/secrets/data governance |

**Crawl-only is not "passive" in the sense of zero interaction.** Likewise, **live passive crawl** ingests live user/harness traffic and does not equate to a passive vulnerability audit. Record exact task names when reporting coverage.

## 9. Community Edition: Proxy to Understand Requests and Responses

**Proxy** is valuable even without Professional.

~~~mermaid
flowchart LR
    B["Lab browser/app"] --> P["Burp Proxy"]
    P --> T["Allowed test server"]
    T --> P
    P --> B
    P --> H["HTTP history"]
    H --> R["Repeater / Comparer"]
    R --> V["Manual security assertion"]
~~~

### 9.1. When to Use Proxy

- Inspect how the browser transmits **Cookies, Authorization, Content-Type, Origin, and CSRF headers**.
- Verify redirects, statuses, CORS headers, and caching headers.
- Capture clean baseline requests for Repeater.
- Discover which APIs an SPA actually calls beyond the address bar URL.
- Spot protocol upgrades like WebSockets (message security needs separate testing).
- Separate gateway/IdP responses from actual application responses.

### 9.2. Safe Setup

1. Start Burp Community/Professional with a temporary project; Professional supports persistent project files when needed.
2. Use **Burp's browser** or a dedicated test browser profile; avoid altering OS-wide proxy settings.
3. Configure **Target scope** by scheme, host, port, and paths; exclude out-of-scope redirects.
4. Authenticate with **test identities** on authorized staging.
5. Never capture personal or production traffic in HTTP history.
6. Export only **redacted evidence**, enforcing access control and retention limits.
7. Revoke test tokens and clean up fixtures afterward.

### 9.3. Harmless Request Example

~~~http
GET /api/v1/me HTTP/1.1
Host: billing.example.test
Authorization: Bearer [TEST_TOKEN_A]
Accept: application/json
X-Test-Run: burp-poc-001
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"userId":"test-A","tenantId":"tenant-A","roles":["viewer"]}
~~~

This is a synthetic fixture. If it returns 302 to login or 401, troubleshoot session/auth first rather than claiming `/me` passed under `viewer-A`.

## 10. Repeater: Verifying Individual Requests Against Expected/Observed

**Repeater** replays a specific request while deliberately modifying a field. It excels at checking validation, auth/session, CORS, headers, and cross-tenant data leakage.

### 10.1. A/B Authorization Example

Provision **invoice-A1** owned by tenant A and **invoice-B1** owned by tenant B:

| Test Case | Identity | Resource | Expected |
|---|---|---|---|
| AUTHZ-01 | viewer-A | invoice-A1 | 200, marker `A_ONLY_TEST` |
| AUTHZ-02 | viewer-B | invoice-B1 | 200, marker `B_ONLY_TEST` |
| AUTHZ-03 | viewer-A | invoice-B1 | 403/404 per policy, no B data |
| AUTHZ-04 | viewer-B | invoice-A1 | 403/404 per policy, no A data |

**Both positive controls are essential.** If B1 doesn't exist or sessions expired, 404/401 proves nothing about BOLA protections.

### 10.2. Repeater Does Not Replace an Authenticated Full Scan

Replaying `/invoices/{id}` as user A tests a single **route-method-role-state scenario**. It won't uncover hidden endpoints, run full audit checks, or verify other roles.

### 10.3. Verifying Side Effects on Write Methods

For PATCH/DELETE, use authorized fixtures and verify DB/event/queue state before and after. A 403 response isn't safe if the handler mutated state before checking permissions. Integration security tests often offer tighter state oracles than Repeater.

## 11. Intruder: Controlled Variations, Not Reckless Brute-Forcing

**Intruder** fires varied requests across insertion points. **Community offers only a throttled Intruder demo**, while **Professional includes full Intruder**. It assists repetitive manual tests, not full app scanning.

### 11.1. Good Fits

- A small, approved set of **boundary values** for input validation.
- Comparing empty/null/missing API fields.
- Testing a handful of enum options, parser quirks, and headers in a lab.
- Measuring error normalization across input formats.
- Testing rate limits at **very low quotas** in staging.
- Avoiding lockouts, enumeration, and overload.

### 11.2. Bad Fits

- Real password wordlists or account brute-forcing.
- Thousands of requests against production or out-of-scope targets.
- Repeating side-effecting POST payments or DELETE exports.
- Unauthorized cross-tenant token/ID sweeping.
- Calling Intruder demo "Burp Scanner automated DAST."

### 11.3. Safe Variant Matrix

| Input | Synthetic Data | Objective |
|---|---|---|
| Empty | Empty string | Required/optional validation |
| JSON null | `null` | Nullability and deserialization |
| Unicode | Accented Vietnamese text | Encoding consistency |
| Apostrophe | `O'Reilly` | SQL value binding / error handling |
| Long bounded | 256 chars within lab quota | Length validation |
| Duplicate query | `tag=a`, `tag=b` | Parser precedence |
| Allowlisted enum | `date`, `amount` | Business validation |
| Unknown field | `isAdmin=true` on dummy object | Mass assignment policy |
| Expired token | Expired test token | Session expiration |

**HTTP 500 does not prove SQLi or XSS.** Inspect errors, leaks, statuses, and impact; never file findings from status codes alone.

## 12. Burp Scanner: Crawl and Audit Are Two Separate Phases

**Burp Scanner** is the DAST engine inside Professional and Burp Suite DAST. It runs:

1. **Crawl:** follows links, forms, navigation, logins, and browser state to map the attack surface.
2. **Audit:** passively observes and actively sends checks across requests/insertion points to surface vulnerabilities.

~~~mermaid
flowchart LR
    S["Start URLs / API definition"] --> C["Crawl + login + browser"]
    C --> I["Requests + insertion points"]
    I --> A["Audit passive/active checks"]
    A --> E["Issues + evidence"]
    E --> T["Triage + retest"]
~~~

In a full crawl-and-audit, phases can **overlap concurrently** depending on settings rather than waiting for the entire crawl to finish first.

### 12.1. Scan Types in Professional

| Type | Task | Coverage Limits |
|---|---|---|
| **Crawl** | Discovers routes/links/forms | Not a vulnerability audit |
| **Crawl and audit** | Discovery + vulnerability checks | Bounded by auth, scope, and scan profile |
| **Audit selected items** | Audits pre-selected requests | Does not discover other routes |
| **API-only scan** | Imports and scans API definitions | Requires valid bodies, auth, and states |

### 12.2. Running Crawl-and-Audit on 2026 Desktop Versions

1. Open **Dashboard → New scan**.
2. Select **Crawl and audit** (Professional feature).
3. Enter authorized sandbox **Start URL(s)**.
4. Set exact **Target scope**, protocols, and exclusions.
5. Pick a **preset/custom scan configuration** fitting your budget and risk.
6. Configure **Application login** when required and test authentication.
7. Cap crawl depth/duration, concurrency, and request throttling.
8. Exclude payment and destructive admin routes.
9. Monitor the run; watch for 5xx, timeouts, rate limits, and fixture health.
10. Export redacted reports and evaluate executed coverage.

**Never force active scanning just to hit a KPI.** If a target isn't safely isolated, use manual observation or a sandbox before auditing.

### 12.3. Crawling Does Not Guarantee Reaching Every Endpoint

SPAs build dynamic client routes; APIs gate on auth, feature flags, and multi-step flows. Even Burp's browser-powered scanner needs valid sessions and preconditions. If it hits only `/login`, 0 issues on private APIs is an **AUTH_COVERAGE_GAP**.

## 13. Live Tasks: Choosing Live Passive Crawl vs. Live Audit

In **Burp Suite Professional**, Live tasks process traffic captured while the tester browses or uses Repeater/Intruder.

- **Live passive crawl:** updates the **Target site map** from observed requests.
- **Live audit:** executes audit checks against requests matching configured scope.

### 13.1. Risks by Mode

| Live Task | Activity | Invalid Inference to Avoid |
|---|---|---|
| Live passive crawl | Adds site map items from HTTP traffic | Does not auto-audit the site |
| Live audit | Actively runs scan checks on in-scope items | Does not mean passive-only analysis |
| Passive issue analysis | Inspects responses/headers per scan profile | Does not prove runtime SQLi like active checks |

**"Live" does not mean "passive."** Live means the task reacts to traffic in real time, whereas passive/active indicates whether extra probes and payloads are emitted.

### 13.2. Live Tasks Can Fire Unexpectedly

Suppose a tester replays a POST in Repeater; a live audit watching Repeater traffic may automatically run active checks against that POST. Therefore:

1. Restrict **Tools scope**, **Target scope**, and enabled scan checks.
2. Never run live audit on order-creating or payment routes.
3. Bound rate and duration.
4. Track issue provenance: live audit vs. manual?
5. Separate accounts and state to avoid cross-test interference.
6. Confirm scanner tasks finished and queues emptied before exporting reports.

**Community can view Proxy traffic**, yet you must never log that as Professional live auditing.

## 14. Audit Selected Items: Focusing on Existing Requests

When a tester selects a specific HTTP request in Proxy or Target site map, **Audit selected items** in Professional audits that exact item.

~~~http
GET /api/v1/catalog?sort=date HTTP/1.1
Host: billing.example.test
Authorization: Bearer [TEST_TOKEN_A]
Accept: application/json
~~~

### 14.1. Pre-Audit Checks

- Request/session is still valid with the right identity.
- Endpoint is allowlisted and in the right business state.
- Enabled audit checks and their side effects are understood.
- Scan profile enforces time/request limits.
- Baseline response suffices to distinguish 401/404 from handler success.
- Operator on watch, stop conditions set, and sandbox fixtures ready.

### 14.2. Does Not Configure Application Logins Like Full Crawl

PortSwigger notes **application logins** apply to **crawling**, so **Audit selected items** does not expose the same application login workflow in the scan launcher. If the selected request holds an expired token, the scanner may audit only unauthorized 401 responses. Never claim that as 100% protected-endpoint coverage.

### 14.3. Strengths and Limits

**Strengths:** saves budget, drills deep into one endpoint, easily reproduces findings.

**Limits:** misses hidden routes, does not replace A/B multi-role tests, does not cover full API inventories.

## 15. API-Only Scans: Importing a Definition Does Not Prove Testing Succeeded

Per PortSwigger **API Scanning FAQs (2026-12-02)**, Burp Scanner supports these formats in **Professional** and **DAST**:

| Format | Documented Support | Notes |
|---|---|---|
| **OpenAPI 3.0** | Yes | JSON/YAML |
| **OpenAPI 3.1** | Yes | JSON/YAML |
| **OpenAPI 3.2** | **Provisional** | Newer constructs may not parse fully |
| **Swagger 2.0** | Yes | JSON/YAML |
| **Postman Collections 2.1.0** | Yes | Variables/environments must resolve accurately |
| **SOAP WSDL 1.1/1.2** | Yes | Operations and schemas differ from REST |
| **GraphQL** | Yes | Introspection or uploaded schema |
| **HAR/Burp XML captured traffic** | DAST import per docs | Depends on version/format |

### 15.1. Running API-Only Scans in Professional

1. Open **Dashboard → New scan**.
2. Choose **API-only scan**.
3. Load the OpenAPI/Swagger/WSDL/Postman definition from an approved file or URL.
4. Inspect **servers/hosts/base URLs** and variables—avoid production URLs.
5. Inspect listed operations, methods, request bodies, and required params.
6. Provide test credentials and pick scan config/scope/limits.
7. Exclude destructive mutations lacking fixtures or approval.
8. Run the scan and inspect **actual requests/responses** per method.
9. Check whether calls stalled at 400/401/415 or actually reached handlers.
10. Record **coverage gaps** for unexercised operations.

### 15.2. GraphQL Is More Than One URL

~~~graphql
query InvoiceById($id: ID!) {
  invoice(id: $id) {
    id
    amount
    status
  }
}
~~~

A single **/graphql** URL spans many queries, mutations, and fields/resolvers. Measure coverage by operation/field × role × tenant rather than claiming 100% coverage after hitting `/graphql` once. An HTTP 200 carrying GraphQL **errors** does not mean the operation succeeded.

### 15.3. Captured Traffic Still Needs an Inventory

A HAR or Burp XML file holds only whatever requests a tester clicked once. It won't surface admin routes, feature flags, or tenant-specific operations. Maintain a **team-verified denominator** from OpenAPI, route maps, or GraphQL schemas.

### 15.4. Watch for Partial Format Support

If an OpenAPI 3.2 construct imports only partially, mark **PARTIAL / SCHEMA_GAP**; supply a compatible spec or dedicated test harness rather than silently deleting endpoints from your coverage denominator.

## 16. Authentication: Successful Login Does Not Mean Valid Permissions

Burp Scanner supports **simple login credentials** and **recorded login sequences** for web app crawling. Per current docs:

- Username/password fits simple single-step login forms.
- **Recorded login** handles multi-step flows and complex SSO.
- Only **one login mechanism** runs per scan; if both simple creds and a recorded sequence exist, **recorded sequence** takes priority.
- Recorded logins include a **status checker** helping Scanner confirm authentication remains active, plus pre-scan checks in DAST.
- Flows like TOTP/WebAuthn work with recorded logins per docs, yet verify your IdP/test environment—never assume all MFA/CAPTCHA flows are supported.
- Recorded logins may temporarily traverse out-of-scope URLs to sign in per docs, **yet those URLs are not crawled/audited as targets**. You still need authorization for IdP URLs and network access.

### 16.1. Verifying Login State

~~~text
Given:
  test user A / B
  valid invoice A1 / B1
  identity endpoint /api/me

Before:
  login A -> /me returns A and tenant-A
  login B -> /me returns B and tenant-B

During:
  crawler hits protected route as intended identity
  session remains logged in or scanner successfully re-authenticates
  no A/B cookie contamination

After:
  own resources -> permitted
  cross-tenant resources -> denied
  no unauthorized write side effects
~~~

**Multi-role/multi-tenant checks** often require separate scan profiles/identities or an integration test harness. Never merge two sessions into one cookie store and claim BOLA testing passed.

### 16.2. Pre-Scan Checks and Status Checkers

In Burp Suite DAST, the **recorded login pre-scan check** verifies replay and authentication before scanning begins. If the pre-scan check fails, never blindly launch active auditing; mark **AUTH_INCOMPLETE**.

### 16.3. Login Flow Limitations

Per **Best practice for recorded logins**, recorded logins require browser-powered scans; never auto-register accounts or run intentional failed-login attacks. Some MFA like TOTP/WebAuthn is documented as supported, while CAPTCHAs or other 2FA may not work. Use **test realms and valid accounts**—never bypass production MFA. Record manual-assisted coverage when needed.

### 16.4. One Admin Recorded Login Does Not Cover Every Role

Scanning as an admin reveals more endpoints yet never proves **viewers are properly blocked**. Authenticated DAST needs positive/negative authorization oracles across distinct identities, or complementary **API integration tests**.

## 17. Configuring API Authentication in Burp Suite DAST

DAST API sites support protocol-appropriate authentication settings. 2026 PortSwigger docs cover **OAuth 2.0 client credentials** and **dynamic tokens**, configured with token URL, client ID, secret, scopes, and refresh intervals.

### 17.1. Verification Points

- Is the API OAuth flow actually **client credentials**, or Authorization Code/PKCE?
- Does the token URL point to an approved **test identity provider**?
- Are client ID/secret stored in a secret manager rather than exported in reports?
- Do scopes, audiences, and roles match target endpoints?
- Do token TTLs and refreshes keep working throughout long scans?
- Does the scanner preserve `Authorization` headers across mutations?
- Does the API gateway reject calls with 401/403 before handlers due to wrong scopes?
- Are API keys, bearer tokens, cookies, and mTLS cleanly distinguished?
- What CSRF/signature or input schemas do POST/PATCH ops require?
- Do users A/B maintain separate test owner-state?

### 17.2. Auth Smoke Request Template

~~~http
GET /api/v1/me HTTP/1.1
Host: billing.example.test
Authorization: Bearer [SHORT_LIVED_TEST_TOKEN]
X-Test-Run: dast-auth-smoke-001
~~~

~~~text
Expected:
  response status 200
  identity marker matches requested test user
  tenant/roles match scope
  no real token in logs or artifacts

Failure:
  401 after token expiry -> refresh/re-auth check
  403 due to missing scopes -> wrong test identity
  302 to production IdP -> scope misconfiguration; stop
~~~

### 17.3. Never Turn Auth Failures into Engine False Negatives

If 35 API operations import cleanly yet 30 return 401/415, zero findings says nothing about check quality: **fix auth and request bodies first**, then evaluate scanner recall. Record **AUTH/REQUEST_COVERAGE_GAP**—never "full scan completed, no vulnerabilities."

## 18. Scan Profiles: Match Fast vs. Deep Presets to Your Goal

Burp Scanner provides **preset scan modes** and **custom configurations**; DAST docs mention presets like **Lightweight, Fast, Balanced, and Deep** by use case. Exact names, menus, and defaults vary by release.

| Context | Suggested Scan | Rationale |
|---|---|---|
| Short-lived PR preview | Narrowly scoped Lightweight/Fast | Stay inside time budget; fast feedback |
| Critical API with good fixtures | Audit selected items or API-only profile | Focuses on methods and schemas |
| Nightly isolated staging | Controlled Balanced/deeper scan | Allows broader time and coverage |
| Monthly deep assurance | Deep scan + manual security regression | Approved risk and resource window |
| SPA with rich dynamic routes | Broad custom crawl strategy + browser | Must explore JS navigation |
| Simple legacy HTML | Lean crawl strategy | Avoids unnecessary browser overhead |
| Rate-limited target | Request throttling + scan duration cap | Avoids lockouts / DoS |
| System lacking active-scan approval | Proxy/manual passive review | Lacks authorization for active probes |

**Never assume "Fast" sends only harmless requests or "Deep" catches everything.** Open **Scan configuration** to inspect real checks and limits and test on your app.

### 18.1. Custom Settings That Shape Outcomes

- Max crawl depth/time and request caps.
- Browser crawl vs. traditional link navigation.
- SPA fragment routing and JS execution.
- Audit insertion points (query, path, JSON, cookies, etc.).
- Passive vs. active checks and severity categories.
- Included/excluded issue types and custom BChecks.
- Request throttling, concurrency, and timeouts.
- Login sequences and session status checks.
- Protocol options, exclusions, and scope inheritance.
- OAST Collaborator usage and egress policy.

### 18.2. Keeping Historical Comparisons Honest

If you run Lightweight today and Deep next month, higher finding counts may reflect **wider coverage/profile changes**, not worsening code. Log profile, version, scope, identity, and target SHA in every report and annotate trends whenever settings shift.

## 19. SPAs and Modern Apps: When Browser-Powered Crawling Matters

SPAs route through JavaScript, emit XHR/fetch calls, lazy-load components, and track navigation state. Traditional link crawling easily misses API calls.

### 19.1. Typical Flow

~~~text
GET /ui                     -> HTML shell
JavaScript route /invoices  -> fetch GET /api/v1/invoices
Click "Details"              -> GET /api/v1/invoices/{id}
Click "Export"               -> POST /api/v1/exports
Role admin menu              -> GET /api/v1/admin/audit
~~~

Measuring only HTML URLs makes the app look single-route. Scanning needs a browser session and proper roles to surface XHR traffic.

### 19.2. Tuning Configuration

Per PortSwigger DAST Best Practices 2026, SPAs may need **Crawl strategy: Most complete**; if using `#` URL fragments for routing, set **Application uses fragments for routing: Yes** in the custom config. These are **vendor tuning suggestions**, not mandatory for every SPA.

### 19.3. When Switching Profiles

- Log config version/baseline for coverage comparisons.
- Restrict forms triggering POST/DELETE state mutations.
- Confirm the browser engine launches and completes SSO cleanly.
- Run with role-specific test accounts.
- Maintain an independent route/API inventory rather than using Site map node count as denominator.
- If an API appears only post-checkout, use a mock fixture or API-only test instead of real payments.

### 19.4. "Browser Crawl" Does Not Replace Manual Logic Review

A crawler clicks menus, yet cannot deduce that user A must be blocked from reading B's invoice. **Business authorization** requires A/B test oracles; SAST via Semgrep/CodeQL helps locate missing authorization checks in source when rules/queries apply.

## 20. Burp Collaborator / OAST: Entitlements and Callback Boundaries

**Burp Collaborator** detects out-of-band activity via DNS/HTTP interactions or related techniques. PortSwigger lists **automatic and manual OAST** as Professional capabilities relative to Community. Burp Scanner uses OAST as evidence for specific bug classes.

### 20.1. When Is It Valuable?

- App accepts a user-supplied URL and makes server-side outbound calls.
- Blind input handling where direct responses don't disclose execution.
- Callbacks carry unique markers correlating individual test attempts.

### 20.2. Must Be Separately Authorized

Never send callbacks carrying **tokens, internal hostnames, or PII** to a public OAST server without company approval. In labs, prefer an **internal controlled callback sink** when data residency or network policies restrict egress. Never probe cloud metadata or secret files.

### 20.3. Negative Results Are Not Proof of Safety

Seeing no Collaborator interaction could mean egress blocks, DNS blocks, proxy errors, unreached code paths, or disabled checks. Mark **INCONCLUSIVE/COVERAGE_GAP** without a positive control.

### 20.4. Selection by License

| Product | Conclusion |
|---|---|
| Community | No full automatic/manual Collaborator capability by default |
| Professional | Comparison docs list Collaborator as supported |
| DAST | OAST/scan behavior depends on scan config, deployment, and policy |
| Burp AT | Do not infer features/endpoints from desktop Collaborator |

## 21. BChecks: Custom Scan Checks Are Not "Free Extra Licensing"

**BChecks** define custom checks in the `.bcheck` language; Burp Scanner executes them alongside built-in checks in **Professional** or **DAST** when configured and supported by product/version.

### 21.1. When to Use a BCheck

- Flagging an org-specific header/cookie misconfiguration.
- Detecting **sandbox-only** diagnostic markers in responses (never real PII).
- Adding passive detectors for custom framework patterns.
- Authoring small reviewed checks backed by positive/negative fixtures.

### 21.2. Separating Passive from Active

A **passive** custom check inspects existing responses, whereas **active** checks emit extra probes. PortSwigger docs define check types (**Active/Passive/Unspecified**) and execution scope (**per insertion point/per request/per host**). Never assume a BCheck named "audit-helper" is passive.

### 21.3. Planning Spec, Not BCheck Syntax

~~~yaml
# This is a review specification, NOT runnable .bcheck syntax.
customCheck:
  id: demo-missing-security-header
  intendedType: passive
  source: response-headers
  targetScope: isolated-staging-only
  assertion: "Response lacks an approved baseline header"
  allowedSideEffects: none
  positiveFixture: insecure-response-from-mock-server
  negativeFixture: compliant-response-from-mock-server
  author: appsec
  reviewedBy: service-owner
  resultFormat: burp-issue-with-redacted-evidence
~~~

**Never paste this YAML into the BCheck editor.** It only helps teams review what a check will do before authoring `.bcheck` syntax per docs.

### 21.4. Auditing Version and Provenance

Community-shared BChecks online may be outdated, syntactically incompatible, noisy, or send requests out of scope if poorly written. Review source, test locally, pin versions, log license/author, and enable per policy. **Never deploy unreviewed extensions or BChecks across a multi-project scan pool.**

## 22. BApp Extensions, Montoya API, and Supply-Chain Risk

The BApp Store hosts PortSwigger and community extensions that can:

- Modify requests/responses.
- Add UI tabs or HTTP message parsers.
- Integrate external tools.
- Generate extra requests.
- Add scanner checks in Professional/DAST.

**BApps carry no blanket accuracy or safety warranty.** PortSwigger reviews BApp Store submissions yet does not warrant suitability for every app; some BApps require **Professional**, specific versions/APIs, or extra runtimes.

### 22.1. Pre-Install BApp Checklist

- Author, source repository, license, and last update date?
- Does it transmit data or tokens to external domains?
- Does it emit autonomous HTTP requests or auto-scans?
- Are required version/Pro-only APIs satisfied?
- Does Jython/JRuby/Java/Montoya API require extra runtime setup?
- Impact on memory/CPU and scan duration?
- Can it mutate HTTP messages before Scanner sees them?
- Runs with Burp process privileges and reads project data?
- Can it be toggled per project with logging and rollback?
- Approved by AppSec/platform for enterprise use?

### 22.2. Do Not Confuse Desktop Extensions with Enterprise DAST Extensions

An extension working on Professional Desktop **is not guaranteed to work inside a Burp Suite DAST scanner container**. Verify DAST extension support, CI-driven scan configs, and permissions. Extensions relying on interactive GUI prompts fail in unattended scans.

### 22.3. Extensions Can Distort Evidence

An extension altering `Authorization`, injecting cookies, or rewriting responses makes the scanner see something different from the real target. During triage, record installed extensions/versions and run an **extension-free control scan** if needed. Results are reproducible only when raw traffic and environment state are clear.

## 23. Burp Suite DAST: Choosing Between Cloud and Self-Hosted

Burp Suite DAST supports **Cloud** and **self-hosted** deployments. Pick based on data governance, target networking, and operations.

| Criterion | Cloud DAST | Self-Hosted DAST |
|---|---|---|
| Control plane location | Vendor-hosted cloud service | Organization-deployed server |
| Reaching private targets | Needs configured connectivity/tunneling | Scanners can sit near test networks |
| Operations burden | Vendor runs platform; org still owns policy | Org manages servers, backups, upgrades, scanners |
| Licensing/billing | Per active contract/plan | Server instance / concurrent scans per model |
| Data residency | Verify region and data-transfer terms | Full control over storage, logs, and network |
| CI/CD | CI-driven workflows where deployment supports | CI-driven workflows tied to DAST server |
| RBAC/API users | Per product/plan and org settings | Supported per DAST docs |
| Extensions/custom checks | Verify support per deployment | Verify server/scanner compatibility |
| Air-gapped / no internet | Requires approved connector/network design | Better fit, though activation/updates need planning |

**Never choose Cloud solely to skip server setup** if compliance bans sending raw traffic or PII off-prem. Conversely, self-hosted demands backups, availability, scanner pools, patching, and lifecycle management.

### 23.1. DAST Sites and Folders

In DAST, a **Site** models a target web app/API; folders organize Sites and support **scan configuration inheritance**. Editing a folder config affects every child Site: review blast radius before enabling active checks or altering throttling.

### 23.2. What Belongs in a Site Configuration?

- Site type: web app or API.
- Start URLs/definitions and deployment environment.
- Included/excluded URLs, schemes, and redirect policy.
- Authentication: credentials, recorded login, or API auth.
- Scan profile presets/custom configs.
- Scan schedules and notifications.
- Scanning pool and network routing.
- Authorization owner and destructive-route exclusions.
- Artifact retention and issue triage owner.

### 23.3. Adding a New Scan Configuration

PortSwigger warns that changing scan configurations can **skew issue-count trends and scan time estimates**. To compare Deep vs. Fast on one app, explicitly tag the profile and consider a separate test Site entry per docs rather than mixing incompatible metrics.

## 24. DAST API Users, GraphQL API, and REST API

Burp Suite DAST exposes platform APIs. 2026 docs highlight a broad **GraphQL API** recommended for new integrations, alongside a **REST API** for specific workflows and migrations.

### 24.1. API User Permissions

- Create a **dedicated API user** with least-privilege roles.
- Grant only needed scopes (view Sites, start scans, read results)—never blanket admin.
- Store API keys inside the CI secret manager.
- Never print keys in logs or commit them into config files.
- Enforce rotation, revocation, and audit logging.
- Verify exact API versions and paths against your DAST instance docs.
- Never try using a desktop Professional license key as a DAST API key.

### 24.2. Illustrative GraphQL Endpoint

2026 DAST docs expose the public GraphQL API schema at:

~~~text
POST https://[DAST-SERVER-URL]/graphql/v1
~~~

This is an **illustrative endpoint format**, not a live hostname. Before using, inspect the live schema, permitted operations, and permissions on your instance rather than guessing mutation names.

### 24.3. Why Calling the GraphQL API Does Not Instantly Finish a Scan

You still need a configured DAST Site, scope, scan config, user role, scanning pool capacity, and reachable target. A 200/accepted mutation only starts/queues the job; scans stay **queued, running, or failed**. Poll lifecycle status and require a **terminal completed status** before evaluating outputs.

### 24.4. Platform DAST GraphQL API vs. Target App GraphQL API

**/graphql/v1** manages the **Burp Suite DAST scanner platform**; **/graphql** on a business application is the **target** under test. Never mix credentials, scopes, or permissions between these two layers.

## 25. CI-Driven Scans: Use Only When You Have a Burp Suite DAST Server

PortSwigger documents DAST **CI-driven scans** running **Burp Scanner inside a CI Docker container** and reporting back to the **DAST server**. Results export as **JUnit XML or Burp XML** per workflow and version.

### 25.1. Prerequisites

1. A licensed, running **Burp Suite DAST server**.
2. A **dedicated API user** holding the **CI-driven scan initiator** permission.
3. API key stored in CI secrets, accessible only to trusted jobs.
4. Docker/container-capable CI runner per docs with adequate CPU/RAM and network routing.
5. Target URL pointing to an **ephemeral preview or isolated staging**, never production.
6. A **config YAML matching the vendor schema** defining start URLs, scope, scan configuration, and site login.
7. Egress/callback controls preventing data leakage.
8. Failure handling for scan errors, auth failures, and report parsing errors.
9. Clear ownership for the DAST server, quotas, and concurrency.
10. Artifact retention and cleanup rules per project.

### 25.2. Architecture

~~~mermaid
flowchart LR
    PR["Pull request build"] --> PRE["Isolated preview with fake data"]
    PR --> CI["CI runner with Docker"]
    CI --> SC["Burp Scanner CI-driven container"]
    SC --> PRE
    SC --> DAST["Licensed Burp Suite DAST server"]
    DAST --> ART["JUnit/Burp XML + issues"]
    ART --> GATE["Independent CI policy gate"]
    GATE --> FIX["Dev/AppSec triage"]
~~~

### 25.3. Never Fake DAST Integration with a Professional Key

A Burp Suite Professional Desktop license **confers no DAST server entitlement**. CI-driven Docker scanning requires a **Burp Suite DAST server, API key, and config**—installing Desktop Professional onto a CI runner does not reproduce DAST APIs or orchestration.

### 25.4. CI Policy Sample — Not a Native Docker Command

~~~yaml
# This is a design illustration, NOT runnable Burp CI config.
job: burp-dast-ci-driven
prerequisites:
  serverLicense: VERIFIED
  apiUser: CI_SCANNER_ONLY
  target: PREVIEW_ONLY
  fixtures: SYNTHETIC
scan:
  configPath: security/burp-dast-sandbox.yml
  profile: FAST_APPROVED
  allowedHosts: [billing.example.test]
  timeoutMinutes: 20
  requireSuccessfulAuthentication: true
  requireExpectedRouteCoverage: true
outputs:
  - JUnitXml
  - BurpXml
  - RedactedEvidence
policy:
  ifNoReport: INCOMPLETE
  ifUnauthorizedRedirect: FAIL
  ifCoverageBelowThreshold: COVERAGE_GAP
  ifBlockingFinding: FAIL
  ifAllChecksPass: PASS_FOR_TESTED_SCOPE
~~~

**Never paste this file into CI pretending it is valid Burp syntax.** Pull official configs and container commands **from the "Integrating CI-driven scans" docs matching your exact version**, inject secrets from your CI vault, have AppSec review the script, and validate in a sandbox. Never invent Docker image names or hardcode API keys.

### 25.5. Legacy CI/CD Plugins Differ from CI-Driven Scans

PortSwigger retains docs for **legacy Jenkins/TeamCity plugins** that trigger scans on the DAST server—architecturally different from the **Docker CI-driven scanner**. Do not read legacy docs expecting identical flags or permissions on modern scan containers.

## 26. Scan Reports, Exports, and Triage Permissions

A scan can emit many alerts, yet **issue count is not coverage**. Every report should attach:

~~~text
product: Burp Suite Professional or Burp Suite DAST
version: exact client/scanner/server version
entitlement: verified at scan time
scanId: [record]
targetBuild: [SHA/image digest]
targetEnvironment: [isolated staging]
scanProfile: [version/config hash]
authContext: [viewer-A, etc.]
discovery: [route-method inventory matched]
execution: [requests sent with valid preconditions]
findings: [canonical issue IDs and evidence]
scanHealth: [complete/failed/partial]
dataHandling: [redacted, retention, ACL]
~~~

### 26.1. "Issue Confidence" Never Replaces Triage

Burp issues report type, severity, and confidence per engine/report. Reviewers still inspect **requests, responses, evidence, reproduction, affected tenant/asset, and controls**. A "tentative" warning isn't automatically harmless, and a "low severity" alert can become critical in context.

### 26.2. Responsible Issue Suppression

Never suppress an entire alert class because of one false positive. Document **rule/check name, evidence, affected URL/method, scanner config**, and exception boundaries. In DAST, bulk issue-management rules alter dashboards and gates **without fixing the app**—require approval and periodic audits.

### 26.3. What a Report Does Not Automatically Prove

- Zero SQLi alerts does not prove JDBC queries are parameterized.
- Zero BOLA alerts does not prove tenant A cannot access tenant B.
- 500 requests does not mean 500 distinct endpoints were checked.
- Having a recorded login does not guarantee every request ran authenticated.
- An active DAST license does not guarantee the API scanner imported your schema cleanly.
- Exporting Burp XML does not prove the CI gate ingested the latest run.

## 27. Workflow to Verify Capabilities Before Planning

Never build a "product X supports feature Y" table from marketing copy alone. Follow these **repeatable steps**:

### Step 1 — Identify Product

~~~text
Product:
  Community / Professional / Burp Suite DAST / Burp AT
Deployment:
  Desktop / Cloud / Self-hosted
Version:
  exact version and build date
Owner:
  approved license owner / platform administrator
~~~

### Step 2 — Check Entitlement and Activation

- **Community:** no Professional/DAST scanner license; verify manual tools.
- **Professional:** record active subscription/key and edition inside desktop without exposing keys.
- **DAST self-hosted:** check Settings → Licensing, server activation, and concurrency model.
- **DAST Cloud:** verify subscription, plan, contract, and org permissions.
- **Burp AT:** confirm separate purchase rather than inferring from DAST.
- **Extensions:** verify version compatibility and Pro-only API requirements.

### Step 3 — Check Configuration and User Permissions

Select an authorized sandbox site and check scan launcher / site settings. For DAST APIs, verify the API user has initiator rights and proper RBAC. For Professional, never confuse an active license with configured browser proxying or OS trust.

### Step 4 — Safe Smoke Test

~~~text
Given: test app, GET /health, GET /me
1. Confirm initial response and build SHA.
2. Launch the intended scan mode with narrow scope.
3. Observe Burp task status and requests actually sent.
4. If auth required, verify /me identity during scan.
5. Confirm report generated and linked to same build.
6. Stop and clean up fixtures.
~~~

### Step 5 — Record Verdict

| Verdict | Condition |
|---|---|
| `VERIFIED` | License, config, permissions, and smoke test all pass |
| `LICENSED_NOT_CONFIGURED` | Entitled, yet missing scan profile/site/user setup |
| `PARTIAL` | Runs yet lacks roles, API format coverage, or endpoint depth |
| `NOT_ENTITLED` | Not granted by license/contract |
| `NOT_SUPPORTED_IN_VERSION` | Docs state unsupported in this version |
| `NOT_TESTED` | Not yet tried; no conclusion |
| `INCOMPLETE` | Task, auth, network, report, or fixture error |
| `EXCLUDED_BY_POLICY` | Prohibited from scanning; requires alternative test |
| `BLOCKED_BY_CAPACITY` | Insufficient licensed or machine scan slots |

### 27.1. Single-Capability Evaluation Record

~~~yaml
# Internal evaluation record, NOT Burp API schema.
capabilityId: "DAST-CI-DRIVEN"
product: "Burp Suite DAST"
deployment: "self-hosted"
version: "RECORD_ACTUAL_VERSION"
license:
  active: "CHECK_IN_LICENSE_SETTINGS"
  scanConcurrency: "RECORD_CONTRACT_LIMIT"
permissions:
  apiUser: "CI_SCAN_INITIATOR_ROLE"
test:
  target: "https://billing.example.test"
  profile: "approved-fast-sandbox"
  expected: "scanner container runs, report reaches DAST server"
  observed: "RECORD_AFTER_TEST"
  scanId: "RECORD_ACTUAL_ID"
  sourceSha: "RECORD_SHA"
verdict: "NOT_TESTED"
reviewer: "platform-and-appsec"
reviewAgainOn:
  - "License renewal"
  - "Burp Scanner upgrade"
  - "CI runner change"
~~~

**Never pre-fill `VERIFIED` before real observation.** Keep license keys and test credentials out of the record.

## 28. Capability and License Scorecard for Team Needs

Before scoring options, establish **hard gates**:

- Target only systems with written approval; enforce scope and egress limits.
- Never send PII/secrets to unapproved external platforms.
- Required scanner features must be **validly licensed**.
- Auth/session handling, false-positive triage, and reporting workflows must exist.
- CI must surface **scan failures and coverage gaps**, not only alert counts.
- Active DAST must use isolated test data, cleanup, and impact guards.
- DAST server/scan concurrency must match target scale.

**Never trade high UI scores against a licensing or data-privacy violation.**

### 28.1. Example DAST Stack Weighting

| Criterion | Weight |
|---|---:|
| Capabilities matching tasks and target protocols | 25% |
| Login/session/tenant coverage | 25% |
| Endpoint/parameter discovery and audit evidence | 20% |
| CI/CD, team RBAC, and report governance | 15% |
| Safety, licensing, and resource capacity | 15% |
| **Total** | **100%** |

Score 0–5 with evidence:

- **0:** unsupported or unlicensed.
- **1:** brittle manual workarounds.
- **2:** partial; requires heavy custom scripting.
- **3:** meets most needs with documented gaps.
- **4:** reliable, evidenced, operationally sound.
- **5:** passes all must-have PoC cases.

### 28.2. Example Three Hypothetical Options

| Criterion | Weight | A: Manual-Heavy | B: Pro-Focused | C: DAST Fleet |
|---|---:|---:|---:|---:|
| Function/protocol | 25 | 2 | 4 | 4 |
| Auth/tenant coverage | 25 | 3 | 4 | 4 |
| Endpoint/evidence | 20 | 2 | 4 | 5 |
| CI/team reports | 15 | 1 | 2 | 5 |
| Safety/license/capacity | 15 | 5 | 4 | 4 |

~~~text
A = 25*2/5 + 25*3/5 + 20*2/5 + 15*1/5 + 15*5/5
  = 10 + 15 + 8 + 3 + 15 = 51/100

B = 25*4/5 + 25*4/5 + 20*4/5 + 15*2/5 + 15*4/5
  = 20 + 20 + 16 + 6 + 12 = 74/100

C = 25*4/5 + 25*4/5 + 20*5/5 + 15*5/5 + 15*4/5
  = 20 + 20 + 20 + 15 + 12 = 87/100
~~~

These are **synthetic illustrative scores**, not real product benchmarks or pricing. A team reviewing 1–2 manual endpoints optimizes costs with A despite its score, whereas 200 sites with nightly pipelines justify C. If C fails a data-residency hard gate, disqualify C despite scoring 87.

### 28.3. Never Penalize Community for Manual Tasks

When the goal is checking a cookie and verifying one lab request, Community is **fully capable**. Do not score Community 0 simply for lacking Enterprise CI; design scorecards around **actual job requirements**, not out-of-scope features.

### 28.4. Total Cost of Ownership Goes Beyond License Price

Operational costs include:

- Professional subscriptions per licensed operator.
- DAST subscriptions, server instances, and concurrency tiers per contract.
- Scanning machine CPU/RAM/storage and networking.
- API auth, test identities, and secret rotation.
- Fixture provisioning and cleanup engineering.
- Maintaining custom BChecks and BApps.
- Analyst hours triaging FPs and tuning scanner rules.
- CI runner minutes, scan durations, and scheduling.
- Data retention, ACLs, audits, backups, and disaster recovery.
- Ongoing manual security testing required for business logic.

Never cite specific pricing without a current vendor quote or contract.

## 29. Measuring Endpoint Coverage Across Four Tiers

You cannot claim "100% API scanned" merely from a long URL list.

~~~mermaid
flowchart LR
    I["Inventory from OpenAPI/route map"] --> D["Discovered / imported"]
    D --> E["Exercised with valid request"]
    E --> V["Validated with security oracle"]
    V --> R["Coverage report + gaps"]
~~~

### 29.1. Definitions

1. **INVENTORIED:** route-method or GraphQL operation placed in scope with a clear contract.
2. **DISCOVERED/IMPORTED:** recognized by Burp from crawl, API schema, or captured traffic.
3. **EXERCISED:** request hit the real handler with valid method, identity, and preconditions.
4. **VALIDATED:** assertions verified security behavior, responses, ownership, and side effects per test plan.

~~~text
DiscoveryCoverage =
  discovered in-scope route-method operations / inventoried operations

MethodExecutionCoverage =
  validly exercised in-scope route-method operations / inventoried operations

ScenarioValidationCoverage =
  validated risk-based security scenarios / required scenarios
~~~

Every denominator comes from a **versioned inventory**. For GraphQL, count operations/fields; for WebSockets, message actions; for async jobs, state transitions where required.

### 29.2. Quantitative Example

Suppose the staging API defines **12 operations**:

~~~text
Inventoried operations: 12
Burp imported/discovered: 10       -> 83.3%
Actually exercised with valid auth/body: 8 -> 66.7%
Operations with security oracles: 5 -> 41.7%
~~~

These rates are **synthetic examples**. Never interpret 41.7% validated operations as "41.7% of vulnerabilities found." One operation often requires multiple positive and negative scenarios.

### 29.3. Method/Role Matrix

| Operation | Anonymous | Viewer-A Own | Viewer-A Other Tenant | Editor-A Own | Admin-A |
|---|---|---|---|---|---|
| `GET /catalog` | Allowed | Allowed | N/A | Allowed | Allowed |
| `GET /invoices/{id}` | Denied | Allowed | Denied | Allowed | Per policy |
| `PATCH /invoices/{id}` | Denied | Denied | Denied | Allowed | Per policy |
| `DELETE /invoices/{id}` | Denied | Denied | Denied | Per policy | Allowed |
| `POST /exports` | Denied | Per policy | N/A | Allowed | Allowed |

**"Per policy" cells must be defined by the product owner**, never guessed. Burp Scanner cannot infer object ownership invariants, requiring API integration tests.

### 29.4. Exclusion Does Not Equal Coverage

If `DELETE /invoices/{id}` is skipped for side-effect safety, record **EXCLUDED_BY_POLICY** and test it via isolated fixtures/integration suites. Never quietly remove it from the system denominator to inflate coverage.

## 30. False Positives, False Negatives, and When Scanner Stays Silent

| Symptom | Likely Cause | Decision |
|---|---|---|
| Scanner flags SQLi because response contains the word "SQL" in a tutorial | Textual false positive | Inspect response source |
| Scanner flags cookie flags on a non-auth preference cookie | Context-dependent | Review cookie semantics |
| Scanner misses private routes | Login failed or low role | `AUTH_COVERAGE_GAP` |
| Many API ops imported yet return 400/415 | Missing schema-valid bodies | `REQUEST_COVERAGE_GAP` |
| DAST misses GraphQL mutations | Import/field/role gap | Add protocol-aware tests |
| App returns 429 | Request rate too high | Throttle down; never brute-force |
| Scan times out | Insufficient budget or huge site | `INCOMPLETE/PARTIAL` |
| Pro extension crashes while core Scanner runs | Incompatible BApp/API | Disable/test extension |
| DAST API user lacks privileges | RBAC | `PERMISSION_GAP`, not `NOT_LICENSED` |
| DAST slots full | Concurrency/capacity | `QUEUED/BLOCKED_BY_CAPACITY` |
| Collaborator gets no callbacks | Egress/policy/path/engine | `INCONCLUSIVE` |
| 0 alerts in Community | Lacks automated Burp Scanner audit | `NOT_TESTED_BY_TOOL` |
| 0 alerts in Professional with 401 auth | Private APIs untested | `AUTH_INCOMPLETE` |
| DAST server key expired | License unavailable | `TOOL_UNAVAILABLE` |
| Same alert across many URLs from one root cause | Duplicates | Canonical triage |
| Status 403 yet DB mutated | Missing side-effect oracle | Integration/state test |
| Proxy headers differ from direct backend | Ingress boundary | Test at the right boundary |
| Alerts drop after switching Deep→Fast | Narrower profile coverage | Never conclude code improved |

### 30.1. Verifying a Finding

1. Right **target build**, run ID, version, and login context?
2. What do issue type, check, and confidence indicate?
3. Is request/response evidence from real runtime execution?
4. Reproducible on **isolated staging** via Repeater?
5. Confirmed side effects or sensitive data exposure?
6. Any guards/mitigations reducing impact?
7. Do Semgrep/CodeQL SAST show related code paths/traces?
8. Could a WAF, test data, or API parser cause a false positive?
9. Which code/config change resolves the root cause?
10. Retest both manual DAST and security regressions.

### 30.2. Narrowly Scoping False-Positive Handling

Never suppress an entire vulnerability class because of one FP. Record issue fingerprint, path, check, affected method/role, scanner version, code evidence, reviewer, and rationale. In DAST, inspect how bulk issue-management rules affect other Sites and re-review periodically.

### 30.3. Zero Issues ≠ Zero Vulnerabilities

A completed scan with 0 issues proves only **none of the enabled checks fired on the processed requests**. It does not prove:

- Every endpoint was discovered.
- API bearer/SSO sessions stayed valid.
- Scanner understood business permissions.
- Rate limits didn't block probes.
- Your DAST version supports every protocol.
- SAST reviewed the source code.
- Extensions didn't alter requests and skew results.

## 31. Distinguishing License, Permission, Config, and Target Errors

~~~mermaid
flowchart TD
    A["Feature does not run"] --> B{"Right product/edition?"}
    B -- "No" --> E["NOT_ENTITLED or NOT_SUPPORTED"]
    B -- "Yes" --> C{"License active and capacity free?"}
    C -- "No" --> L["LICENSE / CAPACITY GAP"]
    C -- "Yes" --> D{"API user / UI permissions?"}
    D -- "No" --> P["PERMISSION GAP"]
    D -- "Yes" --> F{"Config, network, auth, target READY?"}
    F -- "No" --> G["CONFIG/ENV/AUTH GAP"]
    F -- "Yes" --> S{"Task complete + evidence?"}
    S -- "No" --> I["INCOMPLETE"]
    S -- "Yes" --> V["VERIFIED for test scope"]
~~~

### 31.1. Ordered Diagnostic Checklist

1. Confirm exact product name; never confuse Professional and DAST.
2. Check version/build and matching docs.
3. Check active license key/contract without exposing keys.
4. Check concurrency/worker capacity for DAST.
5. Check user roles and API key permissions.
6. Verify the scan config actually assigned to the Site.
7. Check DNS, network routing, certificate trust, and scope.
8. Check target health, expected SHA, and synthetic fixtures.
9. Check login/recorded sequences/API auth and positive controls.
10. Check queued/running/failed/completed job states and report output.
11. Check content/rule scope: are active checks permitted?
12. Only then evaluate detector capability.

### 31.2. Avoid Misdiagnosing Permissions as License Errors in CI

If the Burp Suite DAST API returns 403 when a CI user tries creating a scan, that likely reflects **role permissions**; check Licensing UI/admins rather than declaring the license lacks the feature from HTTP status alone.

### 31.3. Avoid Misdiagnosing Expired Licenses as Permission Errors

If an expired contract blocks scan creation, granting the CI user broader admin rights fixes nothing and widens blast radius. Escalate to the license administrator first.

## 32. Upgrade/Version Drift: When Checks Evolve Across Releases

A newer Burp release may:

- Add scan checks, update BCheck syntax, or introduce new issue types.
- Add support for newer schema versions or API constructs.
- Update scanner crawl strategies or browser engines.
- Modify recorded logins and session status checkers.
- Change report formats or GraphQL API schemas.
- Change scan resource UIs, licensing models, or concurrency semantics.
- Deprecate old APIs or legacy CI plugins.
- Break compatibility with older BApps/extensions.
- Shift default severity/confidence ratings.
- Alter default presets or timeouts.

### 32.1. Pre-Upgrade Snapshot

~~~text
Record:
  Community/Professional/DAST/AT product
  versions and deployment model
  active license status, concurrency model
  scanner profile IDs, scope, login sequences
  enabled custom checks/BApps and versions
  baseline API inventory and valid request coverage
  representative positive/negative test fixtures
  report schema and CI parser behavior
  scan failure rates, request budget, issues and triage
~~~

### 32.2. Post-Upgrade Validation

1. Verify licenses/entitlements remain active.
2. Run a short sandbox scan—never production.
3. Replay recorded logins and inspect status checkers.
4. Compare route-method coverage against baseline.
5. Verify custom extensions and BChecks remain compatible.
6. Test DAST API / CI-driven flows for valid reports and statuses.
7. Verify detection on a known-weakness fixture.
8. Review changes to scan configs, presets, and engines.
9. Re-run CI parsers and security policy gates.
10. Update docs and exception review triggers.

**A new alert after upgrading the scanner is not automatically a code regression**, nor should it be marked FP merely because source code didn't change. Review the evidence.

## 33. Case Study: Selecting Burp Across a Multi-Environment DevSecOps Team

### 33.1. Context

A hypothetical team runs:

~~~text
Product: Billing Portal
Backend: Java/Spring REST API
Frontend: TypeScript SPA
Identity: OIDC test realm + API bearer token
Data: PostgreSQL test DB
Tenants: A and B, test invoices A1/B1
Environments:
  local dev, ephemeral PR preview, nightly staging
Scanners already used:
  Semgrep, CodeQL, OWASP ZAP
Available Burp entitlements:
  5 Community users
  2 Professional seats
  1 self-hosted Burp Suite DAST server
  Burp AT: NOT_PURCHASED
Required outputs:
  PR feedback, nightly API DAST, A/B authorization evidence,
  security findings with correct build SHA and restricted artifacts
~~~

All figures are **hypothetical**. Real teams must confirm seats, instances, concurrent scans, data policies, and budgets with their license admin.

### 33.2. Matching Features to Goals

| Need | Selection | Why |
|---|---|---|
| Developer inspecting login HTTP headers | Community Proxy | Manual inspection suffices |
| AppSec verifying a JWT/session issue | Professional Repeater | Reproduces and compares with test identities |
| Analyst testing six boundary values | Intruder per edition/limits | Bounded manual check, not site-wide scan |
| Periodic SPA staging scans | Burp Suite DAST site/schedule | Server, browser crawl, and multi-scan management |
| PR preview scanning in CI | DAST CI-driven scan | Verified server/license/API user |
| Java/JS dataflow tracing | Semgrep + CodeQL | SAST |
| Testing A→B invoice access | API security tests + Repeater | Business authorization oracle |
| Comparing passive HTTP findings | Authorized ZAP / Burp Scanner | Complementary DAST evidence |
| Autonomous agentic testing | Do not use Burp AT | Separate license not purchased |

### 33.3. Phase A: Verifying Capabilities

1. Community runs Proxy/Repeater against **billing.example.test**.
2. Professional records version/active license and runs a narrowly scoped **Crawl only**.
3. DAST admin confirms active license, concurrency, API user role, and scanning pool.
4. CI triggers a preview scan and verifies JUnit/Burp XML outputs per docs.
5. Auth smoke tests confirm distinct A/B sessions rather than using admin everywhere.
6. OpenAPI 3.1 import verifies route-methods, params, and required bodies.
7. BChecks run only after code review and compatibility checks.
8. Burp AT stays marked **NOT_ENTITLED**.
9. Every check logs scan ID, config, SHA, and reviewer.

### 33.4. Phase B: Measuring Coverage

With an inventory of 12 REST operations, hypothetical outcomes:

~~~text
12 operations in approved inventory
10 discovered/imported
 8 exercised under valid test credentials
 5 validated against security expectations
 2 deliberately excluded by policy due to destructive side effects
~~~

- Discovered = **10/12 = 83.3%**.
- Exercised = **8/12 = 66.7%**.
- Operations with at least one oracle = **5/12 = 41.7%**.
- The two excluded operations do not count as tested; provide approved alternative tests.

**Never equate these percentages with TP/FP/FN.** They measure coverage, not detector recall.

### 33.5. Phase C: Triaging Findings

Suppose Professional flags a cookie missing `Secure` on a local direct backend, while staging DAST through the gateway sees `Secure`. The takeaway isn't "one scanner is buggy," but pinpointing **deployment boundaries** and cookie ownership. If production ingress adds flags absent on the direct app, document edge config, trust assumptions, and tests.

Suppose CodeQL flags an SSRF source→URL sink while Burp OAST sees no callback. Outbound egress blocking may stop the callback; never auto-mark CodeQL FP. Inspect app code, network policies, and an internal test sink.

Suppose an integration test shows A→B invoice reads exposing `B_ONLY_TEST` while Burp stays silent. That is a **business authorization finding** that must block release per policy; SAST/DAST silence never overrides it.

### 33.6. Phase D: Deployment Decision

~~~text
Community:
  Manual Proxy/Repeater for developers, restricted test sessions

Professional:
  AppSec exploratory crawl-and-audit, selected-item verification,
  dedicated scanner projects and evidence review

Burp Suite DAST:
  Nightly staging scan, approved CI-driven PR scan,
  narrow scan config, separate roles and authentication,
  license/concurrency monitoring, report retention

Burp AT:
  Not licensed, not included in required pipeline

Other:
  Semgrep and CodeQL for SAST
  ZAP as supplemental/baseline DAST where approved
  API integration tests for BOLA and business-state permissions
~~~

This illustrative stack is **not a universal purchasing template**. With just two manual endpoints or strict prohibitions against cloud DAST, a simpler setup works better. Capabilities must be backed by licensing and a PoC, never product names alone.

## 34. 40-Case Product/Edition/License and Feature Verification Matrix

All cases use **test accounts, synthetic data, and sandbox targets**. Never intentionally disrupt production licenses, escalate real admin privileges, or scan public targets.

| ID | Test Scenario | Outcome / What to Verify |
|---|---|---|
| L01 | Community opens Proxy | Captures lab HTTP request |
| L02 | Community uses Repeater | Replays 1 valid request |
| L03 | Community uses Intruder demo | Throttling noted; never labeled full |
| L04 | Community attempts automated Burp Scanner | `NOT_ENTITLED` |
| L05 | Professional license activated | Right product/version and New scan available |
| L06 | Professional Crawl only | Discovers routes without running audit |
| L07 | Professional Crawl and audit | Tasks complete with scope and findings |
| L08 | Professional Audit selected items | Audits only chosen requests |
| L09 | Professional Live passive crawl | Updates Site map without active audit |
| L10 | Professional Live audit | Scan checks and side effects controlled |
| L11 | Professional full Intruder | Feature/license verified |
| L12 | Professional Burp Collaborator | OAST enabled and egress permitted |
| L13 | Community attempts Pro-only BApp | Logs requirement/version; never fakes support |
| L14 | Pro custom passive BCheck | Runs against controlled response |
| L15 | Pro custom active BCheck | Runs only after approval and request caps |
| L16 | DAST Cloud subscription | Entitlement and deployment verified |
| L17 | DAST self-hosted active license | Server instance entitlement verified |
| L18 | Second DAST scanning machine | Confirm whether a second server license is needed |
| L19 | Second DAST server instance | Requires separate license per self-hosted docs |
| L20 | DAST concurrency saturated | `QUEUED/BLOCKED_BY_CAPACITY` |
| L21 | API user lacks scan permission | `PERMISSION_GAP`, not `NOT_LICENSED` |
| L22 | CI-driven scan without DAST server | `BLOCKED_BY_PREREQUISITE` |
| L23 | CI Docker scanner lacks network route to preview | `NETWORK_GAP/INCOMPLETE` |
| L24 | CI-driven scan outputs JUnit XML | Report matches run/SHA and parses cleanly |
| L25 | Legacy Jenkins plugin using old docs | Version/API compatibility verified |
| L26 | Burp AT unpurchased | `NOT_ENTITLED`; never inferred from DAST |
| A01 | Simple username/password login | Scanner authenticates as test user |
| A02 | Recorded SSO login | Status checker verifies `/me` |
| A03 | Session expires mid-scan | Re-auth or `AUTH_INCOMPLETE` |
| A04 | Recorded login traverses out-of-scope IdP | Follows approved login flow only; never audits IdP |
| A05 | Two roles share cookie jar | Invalid authorization evidence |
| A06 | API OAuth client credentials dynamic token | Scopes, audience, and refresh verified |
| A07 | OpenAPI 3.1 API definition | Imported/exercised separately |
| A08 | New OpenAPI 3.2 construct | `PARTIAL` if parser skips field |
| A09 | GraphQL one URL, many ops | Operations/fields denominator tracked |
| A10 | SOAP WSDL definition | Accurate operation/body semantics |
| A11 | SPA fragment routing | Browser config and API traffic observed |
| A12 | POST mutation excluded for side effects | `EXCLUDED_BY_POLICY`, alternative test |
| A13 | Active audit triggers 429 | Throttled/stopped per policy |
| A14 | Scan gets 0 alerts yet all 401s | `AUTH_COVERAGE_GAP` |

### 34.1. Recording Individual Case Results

~~~yaml
# Test record, not native Burp XML/GraphQL format.
testCaseId: L07
product: "Burp Suite Professional"
version: "RECORD_ACTUAL"
licenseState: "ACTIVE_VERIFIED"
target: "https://billing.example.test"
scanType: "Crawl and audit"
scope: "/api/v1/catalog"
expected: "Only scoped requests, scan ends with report"
observed: "RECORD_AFTER_RUN"
status: "NOT_TESTED"
evidence: "restricted-evidence-ref"
owner: "appsec"
~~~

### 34.2. Out-of-Scope and Unlicensed Outcomes

- **NOT_ENTITLED:** feature absent from license.
- **EXCLUDED_BY_POLICY:** feature exists yet prohibited on this target.
- **INCOMPLETE:** feature exists yet scan failed on infra/auth.
- **PARTIAL:** feature ran yet covered only a subset of formats/roles.
- **NOT_TESTED:** not executed; no verdict.
- **VERIFIED:** all criteria backed by passing evidence.

Never fold `NOT_ENTITLED`, `EXCLUDED`, or `INCOMPLETE` into "no vulnerabilities found."

## 35. Scenario Exercises with Answers

### Case 1 — Is Community Enough to Find SQLi Automatically?

**Scenario:** A team has Community and wants to run Burp Scanner crawl-and-audit across 100 URLs.

**Answer:** Community lacks automated Burp Scanner scans. Use Proxy/Repeater manually on authorized requests, or run ZAP in a sandbox per policy; automated Burp Scanner requires Professional or Burp Suite DAST with proper licensing.

### Case 2 — Does Having a Repeater Tab Mean Professional?

**Scenario:** A developer sees Repeater on desktop and asserts the team bought Professional.

**Answer:** Repeater is part of Community's core manual toolkit. Check the actual product edition and activated Professional license rather than trusting a shared UI tab.

### Case 3 — Can Professional Automatically CI-Scan Hundreds of Services?

**Scenario:** A team holds one Professional seat and wants PortSwigger's CI-driven DAST Docker integration.

**Answer:** Documented CI-driven scan workflows require a **Burp Suite DAST server and API user/license**. Desktop Professional includes a scanner yet confers no server entitlement. Choose DAST or another authorized CI solution.

### Case 4 — Has DAST, Lacks Burp AT

**Scenario:** A manager wants to enable agentic testing because the company bought DAST.

**Answer:** Burp AT is purchased separately and currently Cloud-only per docs. Mark `NOT_ENTITLED` unless the contract explicitly includes it; never attempt to enable it unofficially.

### Case 5 — A BApp Named "Scanner" Installs in Community

**Scenario:** A team claims that BApp gives them Burp Scanner.

**Answer:** No. Extensions do not confer core Burp Scanner licensing; audit what the BApp actually does, which requests it sends, version/API/Pro-only dependencies, and test separately.

### Case 6 — Intruder Demo and 20 Synthetic Accounts

**Scenario:** QA wants to use Intruder demo to test password strength across 20 test accounts.

**Answer:** Do not turn it into brute-forcing. Test auth controls via unit/integration suites and a small set of approved cases; Intruder demo is throttled and is not an automated DAST scanner.

### Case 7 — Crawler Misses `/admin`

**Scenario:** Burp Professional crawl hits only `/login` and `/catalog`.

**Answer:** Inspect site scope, user role, recorded login, and browser navigation. If admin wasn't part of the role, never claim `/admin` was tested. Measure coverage against the route inventory.

### Case 8 — Audit Selected Items Lacks Application Login

**Scenario:** A tester selects a protected request yet finds no application login setting in the scan launcher.

**Answer:** Audit selected items does not crawl, so it omits crawl-style application logins. Ensure the selected request carries a valid session or use crawl-and-audit with login configured.

### Case 9 — Live Audit "Runs in the Background" So It's Harmless?

**Scenario:** A reviewer enables live audit across all Repeater traffic on staging.

**Answer:** Live audit can send active checks; restrict scope, tools, throttling, and exclusions. "Live" does not mean passive.

### Case 10 — API-Only Imports 50 Routes Returning 401

**Scenario:** Burp reports 50 imported operations yet 47 were rejected by auth.

**Answer:** Discovery ≠ execution ≠ validated. Fix API auth/requests, verify `/me` identity, and run positive controls before counting protected coverage.

### Case 11 — GraphQL Single URL Crawled

**Scenario:** `/graphql` appears in Site map, reported as 100% API coverage.

**Answer:** Wrong denominator. Track query/mutation/field/resolver operations and role/tenant scenarios.

### Case 12 — OpenAPI 3.2 Schema Fails to Parse One Property

**Scenario:** Current docs list provisional support for newer 3.2 constructs.

**Answer:** Record `PARTIAL/SCHEMA_GAP`, supply a compatible spec or integration tests, and never delete operations from inventory to fake 100%.

### Case 13 — Recorded Login Crosses a Third-Party Domain

**Scenario:** SSO redirects to a test IdP domain outside target scope.

**Answer:** Burp can traverse it during the **login sequence** per docs, yet must never audit that domain; enforce authorization and routing rules. If it redirects to a live production IdP out of policy, halt and fix the test realm.

### Case 14 — MFA Not Automatable

**Scenario:** Login is gated by CAPTCHA requiring manual completion.

**Answer:** Never bypass production protections. Use an authorized test realm/provider, manual-assisted flow, or API contract tests, and document the auth-automation limitation.

### Case 15 — Collaborator Sees No Callbacks

**Scenario:** Scanner tests a lab SSRF candidate and sees zero OAST events.

**Answer:** Could be blocked egress or unreached path. Use an internal sink and positive/negative controls; never declare SSRF absent merely due to missing callbacks.

### Case 16 — DAST Concurrency Saturated

**Scenario:** An API user submits a scan yet the job sits `QUEUED`.

**Answer:** Check licensed concurrent scans, scanning machine caps, and scheduling. Never blame "scanner doesn't support API" or blindly crank up threads.

### Case 17 — Second DAST Server Fails Activation

**Scenario:** A team clones a self-hosted instance for staging and hits an invalid license error.

**Answer:** Docs state each DAST server instance requires its own license, whereas attached scanning machines do not. Work with your vendor/license admin per contract; never copy keys illicitly.

### Case 18 — Active License, Missing Start Scan Button

**Scenario:** A developer's DAST account can only view Sites.

**Answer:** Check RBAC / API user roles. Classify `PERMISSION_GAP`, not `NOT_LICENSED`.

### Case 19 — JUnit Report Shows 0 Failures Despite Broken Scanner Login

**Scenario:** CI passes because JUnit XML has zero failures, while all private APIs returned 401.

**Answer:** Quality gates must check scan health, pre-scan auth, route-method coverage, and report age/SHA. Unreached private handlers mean `AUTH_INCOMPLETE`.

### Case 20 — BCheck Issues Unintended Active Requests

**Scenario:** Team adds a custom check labeled "passive" without verifying source.

**Answer:** Audit `.bcheck` source, declared check type, and test traffic; active checks require approval, rate limits, and fixtures. Never deploy unreviewed BChecks across a DAST fleet.

### Case 21 — Proxy Capture Differs from Production

**Scenario:** Local backend omits `Secure` on cookies while production gateway adds it.

**Answer:** Pick the right test boundary; verify real ingress responses, edge controls, and residual risk. Never mark an issue FP solely because direct backend differs from gateway.

### Case 22 — Findings Rise After Scanner Upgrade

**Scenario:** Code is unchanged, yet a new Burp release reports 10 new issues.

**Answer:** Record scanner/check/profile updates, review each issue, and verify reproduction. Never auto-label false positive or regression without evidence.

### Case 23 — DAST GraphQL API Returns HTTP 200

**Scenario:** CI fires a start-scan GraphQL mutation to DAST and gets HTTP 200.

**Answer:** Inspect GraphQL `data`/`errors`, scan ID/lifecycle, task completion, and actual report outputs. HTTP 200 does not prove the scan finished.

### Case 24 — Testing BOLA with an Admin Account

**Scenario:** Scanner authenticates as admin, every invoice returns 200, and zero alerts fire.

**Answer:** Proves nothing about viewer A reading invoice B. Use A/B identities, ownership fixtures, and integration assertions / Repeater.

### Case 25 — Out-of-Scope Target Reached via Redirect

**Scenario:** Scanner follows a redirect onto an external partner API.

**Answer:** Stop and report a scope violation; tighten redirects and network allowlists. Product licenses grant zero authority over partner systems.

### Case 26 — Team Has Only Community Under Tight Deadline

**Scenario:** Needs quick validation of CORS and session cookies on two test endpoints.

**Answer:** Community Proxy + Repeater suffice for those manual assertions. No need to buy Professional/DAST for a narrow manual check; continue using approved ZAP/SAST per policy.

## 36. Self-Assessment Questions

**Q1.** What is the main difference between Community and Professional for automated DAST?

**Answer:** Professional includes automated Burp Scanner crawl/audit; Community is a core manual toolkit without the full scanner.

**Q2.** Does Professional automatically include a Burp Suite DAST server license?

**Answer:** No. Those are separate entitlements and workflows.

**Q3.** Is Burp AT bundled with DAST by default?

**Answer:** No; PortSwigger describes Burp AT as separately purchased and currently Cloud-only.

**Q4.** What does Repeater do?

**Answer:** Manually edits and resends individual requests; it does not discover the whole web app.

**Q5.** Is Community Intruder equivalent to full Professional Intruder?

**Answer:** No. Community provides a throttled demo.

**Q6.** What are the two main phases of Burp Scanner?

**Answer:** Crawl (to discover app content) and Audit (to test for issues).

**Q7.** Is crawl-only equivalent to a passive security audit?

**Answer:** No. Crawling emits requests and discovers content without automatically running full audit checks.

**Q8.** Is live audit passive just because it runs in the background?

**Answer:** No; it can emit active probes depending on scan configuration.

**Q9.** Why doesn't Audit selected items configure application logins like full crawl?

**Answer:** It has no crawl phase using application logins; the selected request/session must already be valid.

**Q10.** Is API-only scanning supported in Community?

**Answer:** Community lacks native automated Burp Scanner; Professional and DAST support API-only scanning per docs.

**Q11.** Is OpenAPI 3.2 considered fully supported?

**Answer:** 2026 docs classify support as provisional; verify specific constructs used by your app.

**Q12.** Does one GraphQL URL mean one operation?

**Answer:** No. One URL multiplexes many queries, mutations, and fields; measure by operations and roles.

**Q13.** What benefit does recorded login provide?

**Answer:** Automatically replays multi-step/SSO logins and status checks, preserving Scanner's authenticated coverage.

**Q14.** If a scan gets 401 on login throughout, can it report zero vulnerabilities?

**Answer:** No. `AUTH_INCOMPLETE/COVERAGE_GAP`.

**Q15.** What kind of evidence is Collaborator used for?

**Answer:** OAST / out-of-band interactions for applicable vulnerabilities within authorized scope.

**Q16.** Does installing a BApp mean you bought a scanner license?

**Answer:** No. Extensions never upgrade product editions or entitlements.

**Q17.** When do custom BChecks execute?

**Answer:** Inside Burp Scanner in Professional/DAST when enabled and supported; verify Active/Passive mode and scan profile.

**Q18.** Does self-hosted DAST need a separate license for each scanning machine?

**Answer:** Docs state scanning machines attached to a DAST server need no separate license, while each server instance requires its own license.

**Q19.** What governs effective concurrent scans in DAST?

**Answer:** Licensed concurrency, scanning machine limits/resources, scheduler, and operational policy.

**Q20.** What do CI-driven scans require per docs?

**Answer:** Burp Suite DAST server, API user/key, Docker-capable CI runner, config YAML, target connectivity, and scan safety.

**Q21.** How does DAST's GraphQL API differ from an app's `/graphql`?

**Answer:** One manages the scanner platform; the other is the target business API. Never mix credentials or roles.

**Q22.** Does receiving a JUnit scan report mean PASS?

**Answer:** Not alone; verify scan completion, matching SHA, auth coverage, policy, and findings.

**Q23.** How does `NOT_ENTITLED` differ from `INCOMPLETE`?

**Answer:** Not licensed means contract lacks the feature; incomplete means missing evidence due to tool/target/config failures.

**Q24.** Do zero scanner alerts guarantee no BOLA exists?

**Answer:** No. A/B object-ownership security oracles are required.

**Q25.** When should you use Community instead of DAST?

**Answer:** Small manual checks like header/cookie/single-request verification when scope requires no automation.

**Q26.** What is the final requirement to mark a capability `VERIFIED`?

**Answer:** Confirmed product/version, license, permissions, config, and an evidenced smoke test on an authorized target.

## 37. Checklist for Selecting Burp Features by Edition and License

### A. Product, Version, and Entitlement

- [ ] Clearly identified Community, Professional, DAST, or Burp AT.
- [ ] For DAST, identified Cloud vs. self-hosted.
- [ ] Recorded exact version/build of Burp Desktop or DAST Server.
- [ ] Documentation matches the exact running product/version.
- [ ] Community is never claimed to include full Burp Scanner.
- [ ] Active Professional license verified in app/account.
- [ ] DAST server subscription/license active for the exact instance.
- [ ] Burp AT tracked separately, never inferred from DAST.
- [ ] License type and terms confirmed by license admin.
- [ ] Keys never shared in code, reports, screenshots, or tickets.
- [ ] No license circumvention or unauthorized feature unlocking.
- [ ] Owner assigned for renewals and activation failures.
- [ ] Total operational cost evaluated, not merely license fees.

### B. Desktop Manual Features

- [ ] Proxy interception limited strictly to authorized traffic.
- [ ] Browser profiles/trust certificates isolated from production profiles.
- [ ] HTTP history protected against capturing real PII/tokens.
- [ ] Repeater uses valid sample requests and test sessions.
- [ ] Comparer/Sequencer/Decoder used within proper roles.
- [ ] Intruder bounded by request count, rate, and insertion points.
- [ ] No unauthorized password spraying or brute-forcing.
- [ ] For Community, Intruder recorded as demo/throttled.
- [ ] Manual Repeater never reported as a full Burp Scanner scan.
- [ ] Request/response evidence redacted and ACL-protected.
- [ ] Test identity/tenant confirmed before modifying Authorization headers.
- [ ] Positive controls accompany unauthorized-access checks.

### C. Burp Scanner and Scan Profiles

- [ ] Product/license genuinely supports Burp Scanner.
- [ ] Correct mode chosen: Crawl, Crawl-and-audit, Audit selected items, or API-only.
- [ ] Crawl-only never confused with a full vulnerability audit.
- [ ] Live audit understood as potentially sending active probes.
- [ ] Live task tools scope and target scope constrained.
- [ ] Active scan config/preset recorded and versioned.
- [ ] Max crawl duration/depth and rate throttling enforced.
- [ ] Exclusions cover payments, destructive admin routes, and callbacks.
- [ ] Scope enforces scheme, host, port, paths, and redirect rules.
- [ ] Scan owner, approval, and stop conditions clearly defined.
- [ ] Fixture reset/rollback ready for staging mutations.
- [ ] Request budget sized to target capacity.
- [ ] Scanner logs contain no unreviewed auth secrets.
- [ ] Evidence confirms task completion and clean scanner queue.
- [ ] Timed-out/short scans marked `PARTIAL/INCOMPLETE`.
- [ ] "Zero alerts" without appropriate active checks never declared safe.

### D. API Formats and Authenticated Coverage

- [ ] OpenAPI/Swagger/Postman/WSDL/GraphQL parser support matches version.
- [ ] Provisional OpenAPI 3.2 usage explicitly noted if applicable.
- [ ] API definitions do not inadvertently point at production servers.
- [ ] Imported operations reconciled against route map inventory.
- [ ] Required JSON body fields and content types match schemas.
- [ ] Positive controls verify status and expected identity response.
- [ ] Recorded login replays cleanly and status checker works.
- [ ] SSO/OIDC apps use authorized test IdPs.
- [ ] MFA/CAPTCHA never bypassed on production to run scans.
- [ ] API OAuth client-credentials flows accurately configured.
- [ ] Short-lived test tokens have refresh policies and stay out of logs.
- [ ] Role/tenant A/B sessions isolated for BOLA testing.
- [ ] GraphQL operations/fields tracked with their own scenario denominator.
- [ ] API-only scans never equate imported with exercised.
- [ ] Audit selected items never counted as full authenticated site crawl.
- [ ] SPA browser navigation and fragment routes checked.
- [ ] WebSocket/gRPC/async API gaps covered by complementary test harnesses.
- [ ] Gateway 401/403/415 rejections never counted as positive handler coverage.
- [ ] Denied write requests verified to produce zero side effects.
- [ ] Excluded operations covered by alternative tests or risk owners.

### E. Collaborator, BChecks, and BApps

- [ ] Collaborator/OAST run only when licensed and permitted by egress policy.
- [ ] Callback sinks receive no real secrets or PII.
- [ ] Absence of OAST callbacks never misread as bug-free backend.
- [ ] BChecks classified Active or Passive via code review.
- [ ] Custom checks use synthetic fixtures and bounded scope.
- [ ] BApp source, author, version, and compatibility audited.
- [ ] BApps needing Professional APIs distinguished from Community.
- [ ] Extensions verified not to mutate HTTP messages unexpectedly.
- [ ] CPU/RAM/duration overhead of BApps measured on scanner.
- [ ] Procedures exist to disable and roll back misbehaving extensions.
- [ ] Unreviewed active custom checks barred from enterprise fleet.
- [ ] Extension-free baseline scan run when triaging request rewrites.
- [ ] BApp extensions never misrepresented as upgrading Burp Scanner licenses.

### F. DAST Fleet, Cloud, and CI-Driven

- [ ] DAST server instance and deployment model verified.
- [ ] DAST server license and concurrency verified in UI/contract.
- [ ] Scanning machines not mistaken for extra licensed servers.
- [ ] Additional server instances separately licensed if deployed.
- [ ] Scanning pools have network access to sandbox targets.
- [ ] CPU/RAM/disk and max concurrent scan caps properly sized.
- [ ] API users granted least-privilege roles rather than blanket admin.
- [ ] API keys stored in secret manager with rotation/revocation.
- [ ] GraphQL/REST DAST APIs matched against version docs rather than guessed.
- [ ] DAST management GraphQL API never confused with target `/graphql`.
- [ ] CI-driven workflows enabled only after verifying DAST server entitlement.
- [ ] Docker runners use trusted pinned images/versions and network policies.
- [ ] CI config YAML matches the installed release's vendor schema.
- [ ] Legacy Jenkins/TeamCity plugin workflows not blindly copied into CI-driven jobs.
- [ ] XML reports tied to exact target source SHA and scan ID.
- [ ] CI checks queued/running/complete/failed states rather than HTTP 200 submit.
- [ ] JUnit/Burp XML parsing failures never fall back to PASS.
- [ ] ACLs and retention set for issue details, raw HTTP, and auth evidence.
- [ ] DAST site/folder config inheritance reviewed before preset changes.
- [ ] CI Docker scans blocked from targeting production via untrusted PR scripts.
- [ ] Professional keys never used to fake DAST server/API features.
- [ ] Unpurchased Burp AT recorded as `NOT_ENTITLED`.

### G. Evidence, False Positives, and Quality Gates

- [ ] Pre-scan route-method/operation inventory exists.
- [ ] Discovered, exercised, and validated coverage reported separately.
- [ ] Coverage denominator not inflated by query/ID variants.
- [ ] Positive/negative fixtures verify API security assertions.
- [ ] Scan health, login, version, task state, and scope logged.
- [ ] 0 scanner alerts never equated with 0 vulnerabilities.
- [ ] False positives backed by response/code/context evidence.
- [ ] Confirmed findings carry owner, severity, and remediation ticket.
- [ ] Accepted risks carry approver, expiry, and residual risk record.
- [ ] Findings from Burp, ZAP, and SAST deduplicated by root cause preserving provenance.
- [ ] Semgrep/CodeQL used for source dataflow rather than replaced by Burp.
- [ ] Authorized runtime ZAP/DAST tests never replace code review.
- [ ] Business BOLA checked via A/B tenant owners and side-effect oracles.
- [ ] Failed scans or expired licenses marked `INCOMPLETE`.
- [ ] Missing scanner checks never hardcoded as zero findings.
- [ ] Retests run post-fix on exact matching build/source/config.
- [ ] Review cadence defined for BApps, scan profiles, API versions, and entitlements.
- [ ] Final reports keep `VERIFIED`, `PARTIAL`, `NOT_ENTITLED`, and `INCOMPLETE` separate.
- [ ] Final approvers weigh risk, coverage, and licensing—not alert count alone.

## 38. Scan Capability Decision Record Template

~~~yaml
# Internal report template, NOT a Burp Suite native configuration.
assessmentId: "BURP-CAPABILITY-001"
date: "2026-12-07"
application:
  name: "Billing Sandbox"
  targetUrl: "https://billing.example.test"
  sourceSha: "RECORD_SOURCE_SHA"
  environment: "isolated-staging"
  owner: "api-team"
burp:
  product: "Community | Professional | Burp Suite DAST | Burp AT"
  deployment: "desktop | cloud | self-hosted"
  exactVersion: "RECORD_ACTUAL_VERSION"
  license:
    active: "RECORD_ACTUAL_STATE"
    serverOrSeat: "RECORD_ENTITLEMENT"
    concurrentScans: "RECORD_IF_APPLICABLE"
  userPermissions: "RECORD_ROLE"
plannedCapability:
  task: "manual-verify | crawl | audit | api-only | ci-driven"
  requiredFeature: "RECORD_FEATURE"
  licenseVerified: "YES | NO | UNKNOWN"
  configurationVerified: "YES | NO"
  evidenceStatus: "VERIFIED | PARTIAL | NOT_TESTED | INCOMPLETE"
scan:
  scanId: "RECORD_ACTUAL_ID"
  configVersion: "RECORD_CONFIG_HASH"
  authenticatedRole: "viewer-A"
  inventoryOperations: "COUNT"
  discoveredOperations: "COUNT"
  executedOperations: "COUNT"
  validatedScenarios: "COUNT"
  scannerHealth: "COMPLETE | INCOMPLETE"
  reportRef: "RESTRICTED_REF"
securityDecision:
  blockingFindings: "COUNT"
  falsePositivesReviewed: "COUNT"
  exceptionIds: "RESTRICTED_REFS"
  verdict: "PASS_FOR_TESTED_SCOPE | FAIL | REVIEW | INCOMPLETE"
  approver: "AUTHORIZED_ROLE"
  followUp: "RECORD_ACTION_AND_DATE"
~~~

**This template must be populated from live systems post-PoC**, never treated as a pre-filled certificate. Separate **purchased features** from **features properly verified against the target**. A licensed feature lacking auth, scope, and coverage evidence is not yet `VERIFIED`.

## Official References

**Products, Versions, and Licensing:**

- [PortSwigger — Burp Suite Community Edition vs Professional](https://portswigger.net/burp/communitydownload) — manual tools, Intruder demo, Scanner, Collaborator, Pro-only BApps.
- [PortSwigger — Installing Burp Community/Professional](https://portswigger.net/burp/documentation/desktop/getting-started/download-and-install) — installer and Professional key.
- [PortSwigger — Activating your Burp Suite license](https://portswigger.net/burp/documentation/desktop/getting-started/activating-burp-license) — license activation.
- [PortSwigger — Unified installer FAQs](https://portswigger.net/burp/documentation/desktop/getting-started/unified-installer-faqs) — does not alter entitlements.
- [PortSwigger — Burp Suite enterprise platform](https://portswigger.net/burp/documentation/platform) — distinguishing Burp Suite DAST and Burp AT.
- [PortSwigger — Burp Suite DAST overview](https://portswigger.net/burp/documentation/dast) — Cloud/self-hosted.
- [PortSwigger — DAST Licensing settings](https://portswigger.net/burp/documentation/dast/user-guide/reference/settings-menu) — navigating Licensing.
- [PortSwigger — Activating DAST license on Kubernetes](https://portswigger.net/burp/documentation/dast/setup/self-hosted/kubernetes/activate-license) — server/scanning machine licensing and concurrency.
- [PortSwigger — Unattended DAST installation](https://portswigger.net/burp/documentation/dast/user-guide/reference/unattended-installation) — multi-server licensing requirements.

**Scanner, Scan Types, and APIs:**

- [PortSwigger — Burp Scanner](https://portswigger.net/burp/documentation/scanner) — crawling and auditing.
- [PortSwigger — Running scans in manual workflow](https://portswigger.net/burp/documentation/desktop/running-scans) — desktop scan options.
- [PortSwigger — Full crawl and audit](https://portswigger.net/burp/documentation/desktop/running-scans/webapp-scans/full-crawl-and-audit) — scan launcher workflow.
- [PortSwigger — Live tasks](https://portswigger.net/burp/documentation/desktop/running-scans/live-tasks) — live passive crawl vs. live audit.
- [PortSwigger — API-only scans](https://portswigger.net/burp/documentation/desktop/running-scans/api-scans) — Professional API scan workflow.
- [PortSwigger — API scanning FAQs](https://portswigger.net/burp/documentation/scanner/api-scanning-faq) — OpenAPI/Swagger/Postman/WSDL/GraphQL formats.
- [PortSwigger — Requirements for API scanning](https://portswigger.net/burp/documentation/scanner/api-scanning-reqs) — API definition criteria.
- [PortSwigger — Authenticated scanning](https://portswigger.net/burp/documentation/scanner/authenticated-scanning) — login credentials and recorded sequences.
- [PortSwigger — Recorded login sequences](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/recorded-login-sequences) — session status checker, SSO, MFA.
- [PortSwigger — Best practices for recorded logins](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/recorded-login-best-practice) — limitations and browser behavior.
- [PortSwigger — Scan configurations](https://portswigger.net/burp/documentation/scanner/scan-configurations) — presets/custom configs.
- [PortSwigger — Best practices for scanning](https://portswigger.net/burp/documentation/dast/user-guide/working-with-scans/best-scanning-practices) — SPAs, limits, rate, and recorded logins.
- [PortSwigger — Burp Intruder](https://portswigger.net/burp/documentation/desktop/tools/intruder) — Intruder tool.

**Extensions, DAST API, and CI:**

- [PortSwigger — Extending Burp](https://portswigger.net/burp/documentation/desktop/extend-burp) — extensions, Bambdas, custom checks.
- [PortSwigger — BCheck definitions](https://portswigger.net/burp/documentation/scanner/bchecks) — BCheck language and integration.
- [PortSwigger — Creating custom scan checks](https://portswigger.net/burp/documentation/desktop/extend-burp/custom-scan-checks/creating) — Java/Montoya and BChecks.
- [PortSwigger — BApp Store and extension security](https://portswigger.net/burp/documentation/desktop/extend-burp/extensions/installing/bapp-store) — provenance, compatibility, and performance.
- [PortSwigger — DAST API overview](https://portswigger.net/burp/documentation/dast/user-guide/api-documentation) — GraphQL/REST API, RBAC/API users.
- [PortSwigger — DAST CI/CD integrations](https://portswigger.net/burp/documentation/dast/user-guide/ci-cd) — CI-driven and legacy plugins.
- [PortSwigger — DAST CI-driven scans](https://portswigger.net/burp/documentation/dast/user-guide/ci-cd/ci-driven-scans) — Docker scanner, YAML, JUnit/Burp XML.
- [PortSwigger — DAST scan limits](https://portswigger.net/burp/documentation/dast/user-guide/managing-scanning-resources/assigning-scan-limits) — concurrency/CPU.
- [PortSwigger — DAST API authentication](https://portswigger.net/burp/documentation/dast/user-guide/scanning-apis/configuring-api-authentication) — API auth and dynamic tokens.

**DevSecOps Cross-References:**

- [Semgrep Documentation](https://semgrep.dev/docs/) — SAST rules/taint models.
- [CodeQL Documentation](https://codeql.github.com/docs/) — source-to-sink code analysis.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — complementary DAST scanner and CI testing.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — scope and runtime verification methodology.
- [OWASP API Security Project](https://owasp.org/API-Security/) — BOLA, broken authorization, and API inventories.

**Practical takeaway:** Choose **Community** for authorized manual checks, **Professional** when desktop Burp Scanner crawl/audit/Collaborator and custom checks are needed, and **Burp Suite DAST** for orchestration, CI-driven Docker scans, and multi-site/API management with valid server licensing; **Burp AT** is a separate product. Product names and UI buttons are never enough: verify **version → license → permissions → configuration → real safe scan result**. Apply **Semgrep/CodeQL** to source analysis, **ZAP/Burp** to runtime DAST, and **security integration tests** to business authorization. Never substitute a 0-alert report or an active license for evidence of coverage, triage, and testing authorization.

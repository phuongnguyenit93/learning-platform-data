# Observing Traffic and Analyzing Passive Alerts

## 1. Traffic Observation Is the Foundation of DAST with OWASP ZAP

**OWASP ZAP (Zed Attack Proxy)** is a web application security testing tool that can act as an **intercepting proxy**, observing HTTP requests/responses from a browser or API client to a running application. Unlike **SAST**, where Semgrep or CodeQL reads source code without deploying the application, ZAP analyzes **HTTP behavior in a specific environment**: which URLs are actually called, which cookies are sent, which headers are returned, and whether response content shows notable security configuration signals.

In ZAP, **passive scanning** is the activity of analyzing **messages that have already been observed**. The scanner can read requests/responses and raise alerts on risky patterns **without needing to send dedicated attack payloads solely to check passive rules**. However, **browsing, spider crawling, logging in, running API tests, or using a ZAP Baseline script can still generate HTTP requests to the target**. "Passive" describes **the analysis performed on messages**, not a guarantee that the entire workflow generates zero traffic or has zero side effects.

For example, when a test account opens an orders page through ZAP, History may record a response lacking an appropriate `Cache-Control` directive or a session cookie missing a protective attribute. A passive rule can flag that response. The tester must still verify **whether it is a real session cookie or an auxiliary cookie**, **whether the content is sensitive**, and **the HTTPS and browser context**, before assessing risk.

In the **DEVSECOPS_SAST_DAST** module, this lesson belongs to the **DAST with ZAP** chapter and focuses on **traffic observation, reading passive alerts, distinguishing evidence from assumptions, reducing false positives, and conditionally integrating results into CI/CD**. All hands-on activities are performed only on **applications/environments owned or authorized by the team**, using synthetic data and accounts.

## 2. Expected Learning Outcomes

After this lesson, the reader can:

1. Accurately describe the roles of the **intercepting proxy**, HTTP History, Sites tree, Context, and Passive Scan.
2. Configure a browser or API client to route through ZAP, understanding **TLS trust/CA** requirements in a lab.
3. Observe and cross-check methods, URLs, headers, cookies, bodies, response codes, and redirects.
4. Distinguish **passive scanner**, **traditional/AJAX spider**, **active scanner**, and **manual replay**.
5. Read an alert's structure: rule, risk, confidence, evidence, parameter, request/response, and observed scope.
6. Analyze alerts involving **cookies, HSTS, CSP, MIME/nosniff, cache, CORS, and information disclosure** without assuming impact.
7. Verify **false positives, false negatives, duplicates, and missing authentication/coverage** using positive/negative controls.
8. Run a bounded ZAP Baseline, store reports, understand alerts in CI/CD, and follow the **fail-closed principle when scanning is incomplete**.
9. Combine DAST results with **Semgrep/CodeQL** and regression tests to fix **root causes** rather than merely hiding alerts.

## 3. SAST and DAST View the Same Application Through Two Lenses

| Question | SAST: Semgrep/CodeQL | DAST: ZAP Passive Scanning |
|---|---|---|
| **Analysis input** | Source code, syntax structure, dataflow, and build model | HTTP requests/responses observed by proxy/crawler/client |
| **Needs a running app?** | Usually no; CodeQL may require build/extraction | Yes, requires a live HTTP target |
| **Knows the code?** | Yes, per language and model | Does not need source; sees protocol behavior |
| **Example evidence** | Source→sink raw SQL, unsafe DOM call | Response missing header, cookie attributes, info leaked in response |
| **Primary limitation** | Does not automatically know runtime deployment, real auth/session | Does not see uncalled routes or undeployed code |
| **Coverage measured by?** | Modules/files/languages/rules/build paths | Hosts/paths/methods/actors/sessions/API states observed |
| **Proves BOLA?** | Needs policy and review, not automatic | Passive scan does not compare two actors; needs negative API tests |
| **Generates probing requests?** | No | **Passive rules** do not attack; spider/active/manual replay can send requests |

**A report with zero ZAP alerts does not mean the application is secure**: if the browser only visited `/login`, ZAP never observed authenticated `/api/orders`. Likewise, Semgrep/CodeQL cannot see the response headers of the actual staging reverse proxy if it only analyzes the repository.

## 4. Proxy and Passive Scan Mechanics in One Interaction Cycle

```mermaid
flowchart LR
    A["Browser / API client (test account)"] -->|"HTTP(S) via proxy"| B["ZAP local proxy"]
    B -->|"Forward normal requests"| C["Authorized staging app"]
    C -->|"HTTP(S) responses"| B
    B -->|"Original responses"| A
    B --> D["History / Sites tree"]
    D --> E["Passive scan queue + rules"]
    E --> F["Alerts: risk, confidence, evidence"]
    F --> G["Reviewer: inspect raw HTTP, policy, context"]
    G --> H["Fix / exception / retest"]
```

In a typical proxy workflow, ZAP keeps protocol records in **History** and organizes endpoints in the **Sites tree**. **Passive scan rules** inspect messages that have passed through the proxy. Other tools in ZAP—such as the spider, active scanner, fuzzer, request editor, or scripts—can **generate requests on their own**; they must not be equated with passive analysis.

### 4.1. Milestones to Record in the Lab

Before observing, record the **origin, app/build digest, environment, ZAP version/add-ons, account/role, proxy settings, and timestamp**. After observing, record the **set of routes/methods seen**, session state, alert count, and triage results. Do not merge alerts across multiple runs/deployments into one measurement lacking provenance.

## 5. Safety Rules and Authorized Testing Scope

**Permitted when:**

- The target is a test application owned by the team or has an approved testing scope.
- Hosts/origins, paths, accounts, roles, time windows, and request limits are agreed upon.
- Test data is synthetic; no PII, real bearer tokens, or real session cookies are saved in shared artifacts.
- A fixture reset plan exists if browsing/API calls mutate state.
- Operators understand that **GET is not always harmless** in poorly designed apps; automated crawling can hit routes with side effects.
- Limits are set for request rate, timeouts, API budgets, response sizes, and outbound networking.

**Do not infer** "ZAP is in passive mode so it's fine to scan any host." Passive analysis of observed messages is different from arbitrarily generating requests to production, internal services, or third parties.

### 5.1. Recommended Demo Environment

Assume target `https://staging.example.test` is an **illustrative** address, not a website being scanned by this lesson. Synthetic actors:

| Actor | Tenant | Assumed Permission | Data Marker |
|---|---|---|---|
| `alice-blue` | `tenant-blue` | View Alice's order | `SYNTHETIC_ORDER_A` |
| `bob-blue` | `tenant-blue` | View Bob's order | `SYNTHETIC_ORDER_B` |
| `carol-red` | `tenant-red` | View Carol's order | `SYNTHETIC_ORDER_C` |
| `anonymous` | None | View public pages only | No sensitive data |

These actors support **coverage/auth checks and separate negative tests**; ZAP passive scanning does not automatically detect BOLA from a single session.

## 6. The HTTP Message Is the Key Unit of Observation

An HTTP exchange consists of a **request and response**. ZAP can display both, including:

| Property | Example | What to Watch |
|---|---|---|
| HTTP method | `GET`, `POST`, `PUT`, `PATCH` | Method affects expectations around side effects |
| Scheme/origin/path | `https://staging.example.test/api/orders` | Correct host and API version? |
| Request headers | `Accept`, `Origin`, `Authorization` | Sensitive data requiring redaction |
| Request body | JSON/form data | Contains PII/secrets or state-changing permission? |
| Response status | `200`, `302`, `401`, `403`, `500` | Do not treat every `200` as business success |
| Response headers | `Set-Cookie`, `Cache-Control`, `CSP` | Actual security controls being sent |
| Response body | HTML/JSON/JS/text | Sensitive data or error stack traces? |
| Timing and redirects | Latency/Location | Context per session and route |

### 6.1. A Sanitized **Illustrative** Request/Response

```http
GET /api/orders/order-a HTTP/1.1
Host: staging.example.test
Accept: application/json
Cookie: SESSION=<REDACTED_TEST_COOKIE>

HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
Set-Cookie: SESSION=<REDACTED>; Path=/; Secure; HttpOnly; SameSite=Lax
X-Content-Type-Options: nosniff

{"id":"order-a","reference":"SYNTHETIC_ORDER_A"}
```

This is a **hypothetical exchange** for reading practice, not an actual capture. `Cache-Control: no-store` expresses the response's no-caching policy; `Secure; HttpOnly; SameSite=Lax` are cookie-specific attributes. Their presence does not automatically prove **authorization** is right for every order ID.

### 6.2. Recording Requests Does Not Mean Storing Every Value

History can contain URL query parameters, request bodies, bearer tokens, session IDs, CSRF tokens, and personal-data responses. A **ZAP session/HAR/report file** can be a sensitive artifact; enforce access control, retention limits, encryption, and data handling per policy. When creating exercises or tickets, use **redacted headers, case IDs, and synthetic markers** rather than sharing real raw traces.

## 7. HTTPS and ZAP's Certificate as an Intercepting Proxy

For HTTPS, browsers send CONNECT through the proxy; to **view plaintext HTTP requests/responses** during testing, ZAP typically uses a **ZAP-managed root CA** to generate/sign certificates for test connections. The browser/API client must trust that CA in a **controlled test environment**.

### 7.1. Mandatory Principles

1. Preferably use a **dedicated browser profile launched/managed by ZAP** rather than altering the machine-wide trust store unnecessarily.
2. If importing the ZAP CA, import it only into the **test browser/test truststore**, with limited scope and duration.
3. Never install a testing proxy CA on production devices or setups shared with many people.
4. Never use "Disable certificate verification" as a default fix for certificate errors.
5. Never push ZAP CA private keys, certificates, or session artifacts to a repository.
6. After the lab, close the profile, revoke trust per procedure, and delete sensitive data.

**HTTPS interception is a sensitive activity**: a trusted proxy can read test-session requests and responses. Managing the CA, machine permissions, logs, and tokens is as important as the scanner configuration itself.

### 7.2. What If HTTPS Does Not Appear in History?

Check step by step: is the browser using the right proxy host/port, is there a proxy bypass for localhost/internal domains, are there certificate/TLS errors, client certificates, certificate pinning, or an HTTP/3/QUIC path bypassing the proxy? **Never disable production app protections** to force traffic through ZAP; instead use a test client and an authorized environment.

## 8. Setting Up the ZAP Desktop Proxy and Test Browser

A common UI workflow (menu names may vary by version/add-ons):

1. Launch ZAP and pick a **session** storage option appropriate for sensitivity; avoid storing real credentials.
2. Check the default or configured proxy listener address, e.g., `127.0.0.1:8080`.
3. Use ZAP's **Launch Browser** feature if available, or manually configure a test browser profile to point to the verified host/port.
4. For HTTPS, configure trust for the ZAP CA in the test browser/profile per Section 7.
5. Open a public route on `staging.example.test`; observe the new exchange in **History**.
6. Select the request and response and inspect intact headers/status alongside redacted fields.
7. Only after confirming the proxy and target are right should you run the test login workflow using a synthetic account.
8. Confirm **breakpoints/intercept pause** are not holding requests and causing unintended script timeouts.

### 8.1. Port 8080 Is an Example, Not a Mandatory Value

If the port is occupied or the runner uses a container/network namespace, configure a different proxy address and match it in the client. Do not assume `127.0.0.1` inside a container equals `127.0.0.1` on the host; network routing must be tested with a test HTTP request. The proxy port should not be open publicly or accessible to arbitrary machines unless required.

## 9. Context, Sites, and Scope: Limiting Observation to the Right Application

ZAP provides **Sites tree** and **Contexts** to organize/restrict URLs, authentication, and users within a workflow. A context is a set of URLs governed by **include/exclude rules** and associated session/actor info. **Scope** for automated actions must be understood properly; a URL appearing in History does not mean it is approved for every scan type.

| Concept | Purpose | Must Not Infer |
|---|---|---|
| **Sites tree** | View seen hosts/paths and app structure | All real routes appear here |
| **History** | Sequence of observed requests/responses | All records are safe, valid tests |
| **Context include** | Describe URLs belonging to the tested app | Every regex-matched URL is approved for active attack |
| **Context exclude** | Exclude out-of-scope/sensitive URLs per workflow | No need to record exclusion rationale |
| **In-scope status** | Assist filtering/controlling ZAP operations | Replaces authorization from the target owner |
| **Authentication/session config** | Assist maintaining test actors | Any 200 status proves the session is still active |

### 9.1. Scope Restriction Recommendations

In the lab, allow only `https://staging.example.test` and designated paths. Exclude logout endpoints, destructive actions, payment callbacks, or side-effect routes from crawlers unless approved. Do not treat regexes as an **independent authorization mechanism**: external scope agreement is required.

**Important:** the proxy can observe browser HTTP to third parties (fonts, CDNs, analytics, SSO) if visited in the test profile. **Do not add them to automated scans** simply because they appear in the Sites tree.

## 10. How Does a Controlled Observation Session Start?

Follow a fixed script:

```text
Preflight:
  correct staging origin, build digest, proxy host/port, ZAP version
  synthetic accounts and test fixtures reset

Observation:
  1. Open /health or a safe authorized public page
  2. Verify exchange in ZAP History
  3. Log in with an approved test user
  4. Open an expected page/list/API
  5. Open a test resource owned by that same user
  6. Log out/cleanup per test plan (avoid auto-crawling logout)

Postflight:
  verify routes/methods seen in History
  wait for passive queue to complete
  export redacted report and scan identity
  do not assume unvisited routes are clean
```

### 10.1. Login Session Positive Control

Before stating "ZAP observed protected responses for the customer role," you need a **positive control**: the test customer calls an authorized route and receives the expected synthetic marker. If every request to `/api/orders` returns `302 /login` or `401`, ZAP only observed the **unauthenticated flow**, not API responses containing data needing evaluation.

## 11. Sites Tree, History, and Alerts Serve Three Different Questions

| ZAP Area | Primary Question | Example |
|---|---|---|
| **History** | Which requests/responses actually passed through the proxy? | `GET /api/orders/order-a` returned `200` |
| **Sites tree** | Which URLs/paths have appeared? | `/api/orders`, `/api/profile` |
| **Alerts** | What signals did passive/active rules flag in messages? | Missing `X-Content-Type-Options` |
| **Request/Response viewer** | What is the raw evidence? | `Set-Cookie` lacks `HttpOnly` |
| **Passive Scan status/queue** | Have all messages been processed by rules? | Many items still pending |
| **Context/Users** | Which routes/user sessions belong to the test? | Authenticated customer context |

**The Sites tree is not a comprehensive API inventory.** APIs behind disabled feature flags or only called via WebSockets, mobile clients, or scheduled background tasks may never appear. Testers must compare real coverage against a route inventory from documentation, telemetry, or approved sources (no need to open documents outside this article's scope).

## 12. Observing a Login and API Request Sequence Without Leaking Tokens

A workflow might include:

```http
POST /auth/login HTTP/1.1
Host: staging.example.test
Content-Type: application/json

{"username":"alice-blue","password":"<REDACTED_SYNTHETIC_SECRET>"}

HTTP/1.1 200 OK
Set-Cookie: SESSION=<REDACTED>; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
Cache-Control: no-store

{"authenticated":true}
```

Followed by:

```http
GET /api/orders/order-a HTTP/1.1
Host: staging.example.test
Cookie: SESSION=<REDACTED>

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"orderId":"order-a","marker":"SYNTHETIC_ORDER_A"}
```

**These are sanitized hypothetical messages**, not real captures. Observe **whether the browser sends the cookie under the right scope, whether status/redirects match, whether the response has the test marker, and whether cache rules fit data classification**. Avoid screenshotting History with unredacted secrets; even fields in URL query strings can hold tokens.

## 13. How Does Passive Scanning Work in ZAP?

Once a request/response is recorded, ZAP can place the message into the **passive scan queue** for rules to analyze in context. A passive rule may inspect one or more properties:

- Response headers, such as CSP, HSTS, cookie attributes, content type.
- Response bodies, such as exposed framework/version info or stack traces.
- Request/response metadata like URL, method, status, redirect, and size.
- MIME/scheme/path context; rules may apply only to HTML, HTTPS, or relevant cookie types.
- Scripts/HTML/JavaScript that may expose sensitive details or review-worthy patterns.

**Passive scan does not actively manipulate payloads to confirm SQLi, reflected XSS, or SSRF** the way active scanning can. It only infers signals **visible in traffic**. Individual rules may have version/add-on limits, thresholds, and specific interpretations; do not assert every ZAP build has the exact same rule set.

### 13.1. Results Are Incomplete If the Queue Is Still Processing

Especially in batch automation, browsers/crawlers may finish sending requests while the passive scanner still has pending messages. Exporting the report immediately can miss alerts. Wait until the **passive scan queue finishes processing or yields an explicit timeout/incomplete status**; never mark PASS without evidence of this state.

## 14. Distinguishing Four Activities Commonly Lumped Together as "ZAP Scanning"

| Activity | Generates HTTP Requests Itself? | Typical Analysis/Impact | Approval |
|---|---|---|---|
| **Proxy observation** | Browser/API client sends normal traffic through ZAP | ZAP stores and views messages | User operation scope |
| **Passive Scan rules** | **Do not send separate payloads solely for passive rules** | Checks headers/body/meta of seen messages | Data control and observation permission |
| **Spider/AJAX Spider** | **Can send very many HTTP requests** | Discovers links/routes, sometimes triggers state | Requires scope, method/path safety, and budget |
| **Active Scan/Fuzzer/Manual replay** | **Yes** | Tests payloads/mutates requests, can cause side effects | Separate approval, isolation, and cleanup |

**ZAP Baseline** typically combines a **spider/crawl step to capture traffic** with **passive scanning to analyze it**. Calling Baseline "passive-only, generates zero requests" is therefore wrong. The passive part does not actively attack; **crawling can still impact the application**.

### 14.1. Normal Browser Actions Also Have Side Effects

When you click "Save info," the application may write to the database. ZAP passively observes that request, yet **the request still changes state** because the browser sent it. Lab scenarios should use only authorized actions and resettable data; do not click buttons or replay requests just to provoke alerts without understanding consequences.

## 15. "Scan Health" Status Before Reading Alerts

Every report should answer these questions:

1. Did ZAP start with the right version/add-ons and listen on the proxy?
2. Were requests/responses seen from the right **target origin** and build?
3. Did the browser/crawler successfully access the routes needing inspection?
4. Was login effective; was `200` actual API data or login HTML?
5. Did test cookies/sessions/CSRF stay valid without expiring mid-run?
6. Did the passive queue finish before export?
7. Were any rules/configs disabled, or were there report/parser errors?
8. Did the run hit timeouts/throttling or skip large responses?
9. Are there WebSocket/SPA/GraphQL endpoints that appear only on user interaction and were never triggered?
10. Are source SHA/artifact digests recorded for the tested deployment?

**If an area is mandatory and the run did not observe it, the status is `NOT_ASSESSED` or `BLOCKED`**, not `0 vulnerabilities`.

## 16. A ZAP Alert's Structure Must Be Read Completely

Fields commonly seen in UI/reports (field names may vary by version/add-on):

| Field | How to Read | Common Trap |
|---|---|---|
| **Alert name / rule ID** | Type of security signal flagged by the rule | Not a substitute for exploit proof |
| **Risk** | Priority level assigned by the rule, e.g., High/Medium/Low/Informational | Not identical to CVSS or business impact |
| **Confidence** | Rule's certainty about the signal it detected | Not synonymous with confirmed exploit |
| **URL / Method** | Request associated with the finding | Is host/route in scope? |
| **Parameter** | Header, cookie, or input pointed out by the rule | Is it actually a sensitive parameter? |
| **Evidence** | Header/body fragment seen by the rule | From the right current response/actor? |
| **Attack** | Test value if applicable to alert type | Passive alerts usually have no payload |
| **Other Info / Description** | Conditions, advice, and caveats | Generic template inapplicable to this case? |
| **Solution / References** | Remediation guidance and docs | Needs verification against framework/threat model |
| **CWE/WASC/tags** | Classification metadata if provided by rule | Mapping is not guaranteed always accurate |
| **Occurrences/instances** | URLs/messages sharing the same alert type | Do not count raw instances as unique logic bugs |

A passive alert with `evidence="Set-Cookie: SESSION=..."` typically supports concluding **the cookie attribute is present/absent on that response**. It does not prove an attacker hijacked a session or that the cookie is used on every route.

## 17. Risk Differs from Confidence, and Both Differ from Impact

**Risk** is typically the rule's priority classification. **Confidence** indicates how sure the detector is about the pattern it identified. **Final impact** requires asset, data, actor, browser, and policy context.

| Scenario | Alert Evidence | Still Must Verify |
|---|---|---|
| Cookie missing `Secure` | `Set-Cookie` lacks flag | Is cookie a session/secret, HTTPS/HSTS, scope? |
| HTML page missing CSP | HTML response lacks CSP header | Does page have sensitive sinks/inline scripts/which threat model? |
| Response missing `X-Content-Type-Options` | Missing `nosniff` | Real Content-Type, browser sniffing feasibility? |
| API response missing `Cache-Control` | Missing from current headers | Does response contain private/confidential data? |
| Server banner leaks version | `Server` or `X-Powered-By` | Is the version accurate/sensitive? |

A high-confidence passive rule may merely confirm **a header is absent on one response**. That **does not automatically turn the finding into a critical breach**. Conversely, a Low alert on a multi-tenant data export route may warrant faster review due to sensitive context.

### 17.1. Proper Conclusion Phrasing

Instead of "ZAP proved the application is vulnerable to session hijacking," write:

> On the `POST /auth/login` response of the test build, ZAP observed that cookie `SESSION` lacked the `Secure` attribute. Verify whether the cookie is used for authentication, HTTPS enforcement, and the application's cookie policy; then fix and verify the header on the exact deployment.

This conclusion separates **direct evidence** from **risk still requiring verification**.

## 18. Read Raw HTTP Before Accepting an Alert

Suppose a request and response:

```http
GET /account HTTP/1.1
Host: staging.example.test
Cookie: SESSION=<REDACTED>

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Set-Cookie: SESSION=<REDACTED>; Path=/; HttpOnly
Cache-Control: private

<html><body>Account dashboard - SYNTHETIC_USER_A</body></html>
```

A reviewer might see `Secure` missing on `Set-Cookie` over HTTPS. Yet one must also check:

- Was this genuinely an **HTTPS exchange**, not an HTTP response in a mock fixture?
- Is another `SESSION` cookie set at a different path/domain, or rewritten by a proxy?
- Is this cookie used for auth or only UI preferences?
- Is `Cache-Control: private` appropriate for a sensitive page or does policy require `no-store`?
- Did the response mix multiple `Set-Cookie` headers; is ZAP showing the right instance?
- Does the page/account contain real PII or only synthetic markers?

**Never evaluate from alert names alone.** Open the raw response, inspect the exact cookie/header, and keep a redacted copy.

## 19. Contextual Analysis of Cookie Flags and Scope

| Attribute | Primary Meaning | How to Review |
|---|---|---|
| `Secure` | Browser sends cookie only over appropriate secure connections | Sensitive session cookies should use it over HTTPS |
| `HttpOnly` | Restricts client JavaScript access to cookie | Needed for auth/session cookies when JS does not need to read them |
| `SameSite` | Restricts sending cookie in cross-site contexts per policy | Pick `Lax`/`Strict`/`None` per workflow/CSRF threat model |
| `Domain` | Which domain/hosts the cookie applies to | Avoid unnecessarily broad subdomains |
| `Path` | Which paths receive the cookie | Do not treat Path as an authorization boundary |
| `Max-Age/Expires` | Client cookie lifetime | Appropriate for timeout and session rotation? |
| Cookie name | `SESSION`, `csrfToken`, `theme` | Distinguish secret cookies from preferences |

### 19.1. SameSite Does Not Replace CSRF Protection

`SameSite=Lax` reduces some cross-site cookie-sending contexts, but does not automatically protect all state-changing requests and does not replace **CSRF tokens/origin checks** per threat model. `SameSite=None` generally requires `Secure` in modern browsers to be accepted; if SSO/cross-site embeds need `None`, proper CSRF defenses must exist rather than tweaking flags just to silence ZAP.

### 19.2. Do Not Assign Equal Risk to Every Cookie

A `theme=dark` cookie lacking `HttpOnly` is not equivalent to a session cookie `SESSION=<secret>` lacking `HttpOnly`. Sometimes client JavaScript must read a non-sensitive cookie. During triage, record **cookie purpose, data, lifetime, and browser behavior** before deciding false positive vs policy violation.

## 20. HSTS: Meaningful Only on the Right HTTPS Origin

`Strict-Transport-Security` informs browsers to use only HTTPS for a host for a period of time (and optionally subdomains if configured). Example header:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

**Points to check:**

- HSTS headers are accepted by browsers over **HTTPS**; do not rely on HSTS headers sent over HTTP.
- `max-age` and `includeSubDomains` affect scope; choices must match HTTPS readiness across all subdomains.
- `preload` is a long-term operational commitment with extra conditions and consequences; **never enable it just to make a scanner green**.
- `localhost`, IPs, or non-public staging domains have different browser behavior/triage than production hostnames.
- Reverse proxies may add HSTS at the edge; app source may lack the header while runtime responses have it, or vice versa.

If ZAP reports "HSTS header not set," open the **specific HTTPS response** and inspect the redirect chain/origin. Lab environment findings do not automatically describe production policy.

## 21. Content Security Policy: Observing Policy, Not Assuming XSS Is Blocked

`Content-Security-Policy` (CSP) is a browser mechanism restricting resource origins and certain script execution modes. Illustrative example:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

ZAP passive rules may warn about **missing CSP, weak policy, or review-worthy directives** depending on version/add-on. When reading:

1. Is the response an **HTML document** or a JSON API not parsed as a page by browsers?
2. Is the policy in an enforced header, or only `Content-Security-Policy-Report-Only` (not enforcing)?
3. Are there `unsafe-inline`, wildcards/broadly allowlisted origins, or script injection exceptions?
4. Are valid nonces/hashes actually used in the real app?
5. Do `frame-ancestors` and clickjacking policies fit embedding requirements?
6. Which browsers are supported, and does a reverse proxy override the policy?

### 21.1. CSP and Output Encoding Are Two Different Layers

An app inserting client-controlled data into `innerHTML` may still have DOM XSS or unintended behavior if policy is misconfigured or changes. **CSP is complementary**, not a replacement for contextual output encoding, sanitizers, and safe DOM sinks. A passive CSP alert is a **browser policy signal**, not full proof of an XSS exploit.

### 21.2. X-Frame-Options and frame-ancestors

`X-Frame-Options` and CSP `frame-ancestors` both govern page framing, yet have different semantics, browser support, and scope. Do not assume "missing `X-Frame-Options` = confirmed clickjacking" if an effective CSP `frame-ancestors` is active; conversely, do not see one header and skip checking actual controls.

## 22. Content-Type and X-Content-Type-Options: nosniff

`X-Content-Type-Options: nosniff` helps browsers limit MIME sniffing in certain resource-loading contexts. A response:

```http
HTTP/1.1 200 OK
Content-Type: application/javascript
X-Content-Type-Options: nosniff
```

Missing `nosniff` may be reported by a ZAP rule. Still, check the **actual Content-Type**, response type, browser consumption context, and upload/download policy:

- APIs returning JSON should use `application/json`, not carelessly label responses `text/html`.
- HTML pages should serve HTML with proper MIME types, escaping, and output policies.
- User-uploaded files must be stored and served with appropriate content disposition/type and isolation.
- `nosniff` does not validate uploaded magic bytes or fix file-path traversal.
- Harmless responses like `204 No Content` may triage differently from responses with bodies.

**Do not count missing nosniff alerts across every static asset as independent vulnerabilities.** It may be a single shared response middleware/edge configuration requiring one fix.

## 23. Cache-Control and Private Content

A passive rule may identify responses lacking cache directives or having review-worthy configurations. Example:

```http
GET /api/profile HTTP/1.1
Host: staging.example.test
Cookie: SESSION=<REDACTED>

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"name":"SYNTHETIC_USER_A","balance":100}
```

For responses containing account details or sensitive tokens, `no-store` is often appropriate to restrict caching by clients/intermediaries. Yet **not every response needs no-store**: versioned CSS/JS can benefit from safe caching, and public data has a different policy than personal profiles.

| Cache Directive | Triage Meaning | Notes |
|---|---|---|
| `no-store` | Instructs caches not to store the response | Suitable for many sensitive responses |
| `no-cache` | Caches may store but must revalidate before reuse | **Not synonymous with no-store** |
| `private` | Response for private caches, not shared caches | Browser may still store it |
| `public` | Allows shared caching when appropriate | Dangerous if response is personalized without key separation |
| `max-age` | Sets freshness lifetime | Must match sensitivity and invalidation |
| `Vary` | Affects cache key by request headers | Does not automatically stop all cross-user leaks |

### 23.1. Common False Positive

A public URL `/assets/app.4f2a.js` missing `Cache-Control: no-store` is not a private-data exposure bug. A generic baseline cache rule may require a policy exception or tuning when business/security invariants differ. Before dismissing, confirm **the response contains no user/session-specific data** and cache keys/vary cannot mix tenants.

## 24. CORS: Reading Response Headers with Origin and Credentials

**Cross-Origin Resource Sharing (CORS)** is the browser mechanism deciding whether scripts from another origin can read a response. ZAP can record the request `Origin` and response headers `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, and `Vary`.

```http
GET /api/public-catalog HTTP/1.1
Host: staging.example.test
Origin: https://app.example.test

HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

{"catalog":"synthetic-public"}
```

### 24.1. Questions the Reviewer Must Answer

1. Does the API return **public data** or private responses depending on cookies/tokens?
2. Is `Access-Control-Allow-Origin` a fixed origin allowlist, wildcard, or input reflection?
3. Is `Access-Control-Allow-Credentials` enabled, and do clients send credentials?
4. Is `Vary: Origin` present when responses vary by Origin, and does the cache layer honor it?
5. Are `OPTIONS` preflights and allowed methods/headers aligned with policy?
6. Can an untrusted origin actually read the response in a browser test, or is only the header seen?
7. Are authn/authz enforced server-side regardless of whether CORS blocks browser reads?

**CORS is neither an authentication nor an authorization mechanism.** Browsers blocking cross-origin script reads does not stop direct API clients from calling the API. A ZAP passive CORS alert does not automatically prove data leaked; inspect credential mode, origin matching, caching, and response data. Never reflect arbitrary Origins on private APIs while relying solely on SameSite for protection.

## 25. Information Disclosure: Banners, Stack Traces, Paths, and Tokens in Responses

Passive rules can observe **configuration details or sensitive content** returned over HTTP. Signals worth reviewing:

| Signal | Possible Evidence | Conclusion Limitation |
|---|---|---|
| Framework/server banner | `Server`, `X-Powered-By` | Value may be altered by reverse proxy or intentionally masked |
| Stack trace on `500` error | Class names, packages, file paths, queries | Does not prove attacker can execute other actions |
| API debug info | JSON containing `debug`, `environment`, internal URLs | Need to determine if allowed to be public |
| Token/secret pattern | String resembling API key in body/script | May be a dummy/placeholder/test value |
| Endpoint/admin route names | Links or JS bundles containing paths | Knowing a path does not bypass authentication |
| Overly detailed error messages | Internal DB/table/service names | Severity depends on route and exposed details |

### 25.1. Illustrative Error Response

```http
GET /api/orders/unknown HTTP/1.1
Host: staging.example.test

HTTP/1.1 500 Internal Server Error
Content-Type: application/json
Cache-Control: no-store

{
  "error": "Unexpected error",
  "debug": "OrderRepositoryException at com.example.orders.OrderDao:142",
  "traceId": "synthetic-trace-0001"
}
```

The example response exposes class name/line numbers that should generally not reach clients. However, a **random `traceId` containing no secrets** can be a safe way to aid support. Typical remediation returns a **stable error code and harmless trace ID**, logging stack traces to access-controlled logs. Never "delete all logging" just to quiet the scanner.

### 25.2. Header Banners and Version Fingerprinting

Reducing unnecessary details in `Server`/`X-Powered-By` can be defense-in-depth. However, **hiding a banner does not patch an outdated library**. Manage dependencies/patching and real runtime config; a passive banner alert does not replace dependency inventory and vulnerability management.

## 26. HTML/JavaScript/Response Bodies: What Can and Cannot Be Seen?

When a browser loads HTML, script bundles, or JSON through the proxy, ZAP can observe:

- Loaded URLs, response MIME types, and security headers.
- HTML forms, links, inline scripts, and content that should not appear.
- Certain token/config patterns in JavaScript or comments.
- Browser policy configurations such as CSP, caching, and referrer policy.
- Session-related request/response patterns if the scenario actually went through the proxy.

**Do not infer** that because ZAP received `app.js`, it executed every JavaScript branch or discovered every runtime API call. An SPA may have routes triggered only after user gestures, feature flags, or server-supplied data. Depending on add-ons and browser behavior, transports such as **WebSockets**, service workers, or other protocols may need separate configuration/testing.

### 26.1. Token Disclosure in Client Bundles

An `API_KEY_EXAMPLE` string in JS may be a **non-working placeholder**; a real access token embedded in public code is a far more serious issue. To verify, inspect **credential lifecycle, permission scope, public accessibility, and whether the system accepts that token**. Never paste real tokens into tickets as proof; record only a masked fingerprint, location, and approved revoke/rotate process.

## 27. Direct Evidence, Rule Conclusions, and Impact Hypotheses

A sound triage workflow separates three layers:

```mermaid
flowchart TD
    A["Observed HTTP request/response"] --> B["Direct evidence: header/body/status"]
    B --> C["Passive rule identifies condition"]
    C --> D["ZAP alert: name, risk, confidence"]
    D --> E{"Reviewer verifies context"}
    E --> F["Valid finding per policy"]
    E --> G["False positive / not applicable"]
    E --> H["Missing evidence: NEEDS_REVIEW"]
    F --> I["Assess impact + root cause"]
    I --> J["Fix + retest exact build"]
    G --> K["Reason, scope, and review record"]
    H --> L["Add safe observation/test"]
```

**Example:**

- **Evidence:** `/account` response lacks `Cache-Control` and body has `SYNTHETIC_USER_A`.
- **Rule conclusion:** signs of sensitive response lacking appropriate cache directives.
- **Impact hypothesis:** data could be stored in unintended places, depending on client/shared cache config.
- **Verification:** check real data, CDN/reverse proxy, cache key, policy, user session, and post-fix response headers.

**Never write "data leaked"** solely from a missing header without evidence of improper storage/retrieval. Yet do not dismiss as FP either just because a cache test did not succeed in an environment unlike production.

## 28. Eight-Step Process for Analyzing a Passive Alert

1. **Select the right run:** ZAP version, passive rule ID, report/session, target origin, and build digest.
2. **Check scope:** is the URL/method/actor within authorized and assessed scope?
3. **Read raw HTTP:** inspect redacted request and response, not just the alert title.
4. **Identify evidence:** the specific header, cookie, parameter, or response fragment the rule relied on.
5. **Understand the security invariant:** what does policy require for this response/asset type?
6. **Evaluate context:** authenticated/public, content type, sensitive data, reverse proxy, browser, and cache.
7. **Classify:** confirmed policy violation, false positive, not applicable, or needs review, documenting rationale.
8. **Assign action:** owner, fix/regression test, impact-based severity, retest, and deadline.

### 28.1. Sample Reviewer Note

```yaml
# Illustrative internal triage record, NOT native ZAP schema.
finding_id: DAST-PASSIVE-023
tool: OWASP_ZAP
mode: passive
scan_run_id: zap-staging-1042
target_origin: "https://staging.example.test"
artifact_digest: "sha256:<SYNTHETIC_ARTIFACT_DIGEST>"
method: GET
path: /api/orders/order-a
actor: alice-blue
alert:
  name: "Missing cache protection for private response"
  risk_from_rule: Medium
  confidence_from_rule: Medium
  evidence_summary: "Response contains synthetic private order marker"
review:
  security_invariant: "Private order details must not be stored by shared caches"
  raw_evidence_ref: "secure-evidence/zap-1042-redacted"
  disposition: NEEDS_REVIEW
  missing_evidence: "CDN cache policy and response-specific headers"
  owner: orders-api-team
  next_action: "Confirm edge/cache policy and add regression assertion"
```

**This is a record design example, not a real ZAP alert and not a replacement for controlled raw HTTP data.** Never store raw tokens/cookies in public records. `risk_from_rule` and `confidence_from_rule` are not yet an AppSec-approved risk rating.

## 29. False Positive: A Syntactically True Alert Can Still Be Wrong on Risk

A **False Positive (FP)** is an alert that does not meet the definition of a security issue within the proven scope. Examples:

| Alert | Possible FP or Not Applicable Scenario | Must Prove |
|---|---|---|
| Missing `HttpOnly` | `theme` cookie must be read by JS, holds no secret | Cookie is genuinely not a credential/session |
| Missing `no-store` | Versioned public static asset | Not personalized, cache config is right |
| Missing CSP | Endpoint returns `application/json`, not rendered as HTML | MIME/browser context and policy goal |
| Missing HSTS | Response on lab hostname has special HTTP-only test | Which environments HSTS policy mandates |
| Version disclosure | Header is a dummy value not reflecting real version | No sensitive info exposed per policy |
| Insecure redirect | Route redirects only to server-chosen paths | Valid allowlist/guard and tests exist |
| CORS concern | Public API allows public reads and sends no credentials | Data classification and browser request behavior |

### 29.1. "Could Not Reproduce" Is Insufficient to Prove a False Positive

If ZAP flagged a missing header on a response, but a reviewer retests a **different route, different actor, or newer image**, the result does not contradict the old alert. To verify, use **the exact origin/path/method/response type, auth context, and artifact version**. If initial conditions cannot be reproduced, mark **INCONCLUSIVE/NEEDS_REVIEW** rather than deleting the finding.

### 29.2. Do Not Disable an Entire Passive Rule Because of One Valid Endpoint

A "cookie without HttpOnly" rule may produce an FP for a UI cookie while remaining valuable for session cookies. When accepting an exception, prefer a **narrow scope: cookie name + path + host + rationale + reviewer + expiry/review trigger**. Disabling the rule server-wide to avoid one alert risks missing new session cookies.

## 30. False Negative: Zero Alerts Because the Right Message Was Never Seen

Pipeline **False Negatives (FNs)** can stem from **coverage**, not just rule detection:

1. Browser was unauthenticated and saw only `302 /login` instead of API responses.
2. SPA page never triggered the route needing inspection.
3. API used WebSocket/another method not captured by the proxy profile.
4. HTTPS client bypassed ZAP proxy or certificate pinning prevented interception.
5. Route excluded by scope, traffic filter, or crawler policy.
6. Passive rule disabled or add-on not installed/configured.
7. Passive queue did not finish before report export.
8. Response held info in compressed/encoded body unhandled per rule config.
9. Session expired mid-scan, returning `401` for later steps.
10. Vulnerability requires active probes or multi-account comparison beyond passive scanning.

### 30.1. Separating "Detector Miss" from "No Opportunity to Observe"

If ZAP **never saw `/api/billing`**, you cannot mark that route a safe true negative. Mark `NOT_ASSESSED`. If ZAP clearly saw a response containing a `SESSION` cookie lacking `HttpOnly` yet the in-scope rule failed to alert, that may be a **detector false negative** warranting rule/version/filter review. The two errors have different fixes.

## 31. Checking Authenticated Coverage by Actor, Route, and State

An application can return different responses on the same endpoint depending on role, tenant, or session. Do not merely write "`/api/orders` was crawled"; record **actor + method + status + marker + build**.

| Actor/Route | Expected Status & Marker | ZAP Observation | Coverage Conclusion |
|---|---|---|---|
| Anonymous `GET /health` | `200` public | `200` | Public endpoint observed |
| Alice `GET /api/orders/order-a` | `200`, marker A | `200`, A | Authenticated owner flow observed |
| Alice `GET /api/orders/order-c` | Denied, no C | Not tested | Authorization **NOT_ASSESSED** |
| Carol `GET /api/orders/order-c` | `200`, marker C | `302 /login` | Authentication **FAILED** |
| Admin `GET /api/admin` | Per admin policy | Not tested | Admin route **NOT_ASSESSED** |

**ZAP passive scan does not run cross-tenant negative controls on its own.** For BOLA/IDOR, you need authorized API/browser scenarios and oracles: Alice cannot view marker C, cannot mutate state, and statuses/side effects match policy. Passive alerts on that traffic can supply HTTP evidence, not replace authorization verdicts.

### 31.1. Signs of a Dropped Session

If responses suddenly switch from order JSON to login HTML, even with HTTP status `200`, inspect **body/marker/content type**, not just status. Rotating CSRF tokens, expired cookies, redirects, and cross-origin SSO can all cause the scanner to record something different from expectations.

## 32. SPA, AJAX, GraphQL, and WebSockets: Conditional Coverage

In modern applications:

- **SPA (React/Vue/Angular):** routes and APIs appear only after browser rendering or user interaction; traditional spiders may miss them.
- **AJAX API:** XHR/fetch calls are seen by the proxy when the browser actually sends them; passive rules analyze responses without building the full state machine.
- **GraphQL:** a single `/graphql` endpoint can serve many operations; HTTP path counts do not measure operation coverage.
- **WebSockets:** data frames and rules depend on ZAP support/add-ons; do not assume the passive HTTP scanner covers all frames.
- **Service workers/offline caches:** browsers can serve resources without generating proxy requests in some scenarios.
- **Mobile clients/certificate pinning:** proxy capture requires test builds and proper trust; never bypass production controls.

### 32.1. Coverage Should Use a "Required Behavior Set"

A minimum inventory may include **origin, route, method, operation, role, tenant, auth state, content type, and state transition**. If a lab has 20 HTTP paths yet only 2 critical paths were observed with a valid session, true coverage is lower than "20 URLs visited."

## 33. Alert Deduplication: One Root Cause Can Generate Hundreds of Instances

If a reverse proxy omits `X-Content-Type-Options: nosniff` on every response, ZAP may log many URLs/instances. That does not mean 200 independent root causes. Conversely, two cookie issues on **two different domains** may need separate owners and fixes.

| Unit | Example | Used For |
|---|---|---|
| **Raw alert occurrence** | Header missing at `GET /account` in run X | Concrete citation |
| **Rule finding group** | 20 occurrences sharing the same ZAP rule ID | Scale reporting |
| **Logical root cause** | Shared response filter not setting header | Assigning remediation to one owner |
| **Security invariant** | Private data must not be shared-cached | Regression suite and policy |
| **Release gate item** | One unresolved blocking issue | Ship/hold decision |

### 33.1. Deduplication Must Not Lose Evidence

When grouping findings by root cause, retain at least one or several **representative exchanges** and the list of affected endpoints. If a header is missing only on `500` error responses while `200` responses have it, the fix may lie in a different **error handler/proxy**. Grouping too early can hide critical conditions.

## 34. Responsibly Tuning Passive Rules and Alert Filters

Depending on version/add-ons, ZAP lets you inspect **passive scan rules**, toggle them, change thresholds, or filter alerts. Principles:

1. Snapshot **ZAP version, add-on versions, and scan configuration** before any adjustments.
2. Maintain independent **positive/negative fixtures** for each important policy.
3. Verify rule changes do not suppress real findings on cookies/sessions/private responses.
4. If only one endpoint is exempt from policy, prefer a scope-limited exception with an owner.
5. Distinguish **rule did not run**, **rule ran without matching**, and **alert filtered post-scan**.
6. Weigh false-positive burden against recall/coverage impact.
7. Never quietly suppress Critical/High alerts just because CI went red.

### 34.1. Passive Rule Configuration Is Not Fixing the Application

If the scanner alerts on a header, "disabling the rule" only changes **observability**. The real fix is configuring response headers/cookies/cache policies as required. After fixing, rerun on the exact build and verify raw HTTP. If a rule is genuinely an FP, record disposition and applicability conditions rather than marking it "fixed."

## 35. Baseline Scan: Practical Workflow vs. Passive-Only Proxy Session

**ZAP Baseline Scan** is a popular wrapper running an automated session: discovering URLs via spider and passively analyzing recorded messages. Depending on version/options, it can emit HTML/JSON/XML reports and use rule configuration for WARN/FAIL/IGNORE actions.

Example:

```bash
# Run only on authorized staging with clear crawl/GET limits.
# Volume paths must belong to the test working directory.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.test \
  -m 2 \
  -r zap-baseline.html \
  -J zap-baseline.json
```

**Mandatory reading notes:**

- `-t` is the target URL; must be in scope and never unauthorized production.
- `-m 2` is the **spider duration limit in minutes** in the Baseline workflow, **not total scan time**, and certainly not a guarantee that all routes were covered.
- `-r` and `-J` are examples for exporting HTML/JSON reports per supported script profile; versions/policies may vary.
- Spidering sends HTTP GETs which **can still cause side effects on poorly designed apps**; verify route safety first.
- The report is meaningful only if the job finished, the passive queue drained, and sufficient authenticated route coverage was achieved.
- The `stable` tag is an example only; **reproducible pipelines should pin an image digest or org-verified release**, not rely on a mutable tag.

### 35.1. Do Not Treat "Baseline" as Testing All Web Vulnerabilities

Baseline does not automatically perform full active checks, multi-user BOLA, business workflow tampering, or multi-request/stateful API flows. It is useful for fast **HTTP response policy** observation on staging, but must be supplemented with **authenticated browser/API tests** and SAST for other risks.

## 36. Baseline Rule Config: WARN/FAIL/IGNORE and Exit Code Semantics

Some Baseline script versions support **generating a rule config file** and using actions like WARN/FAIL/IGNORE. However, **generate the template using the exact tool version** and edit it instead of inventing rule IDs/syntax. Statuses reflect **script alert-handling policy**, not certified security impact.

| Desired Action | Operational Meaning | Supplementary Control Needed |
|---|---|---|
| **WARN** | Logs alert for review, usually non-blocking | Owner and triage SLA |
| **FAIL** | Blocking-policy alert that can fail the job | Only for reviewed rules + sensible quality threshold |
| **IGNORE** | Excludes that alert type from decision per config | Scope/rationale/expiry and preserve raw evidence per policy |
| **ERROR/INCOMPLETE** | Tool, scope, timeout, or report error | **BLOCKED**; never equate zero alerts with PASS |

### 36.1. Do Not Equate Wrapper Exit Code with Vulnerability Count

ZAP Baseline exit codes and alert handling can depend on **version/flags/report config**. A WARN status differs from a process error; job failure due to DNS/auth/crawl timeout is not a High security finding. **The pipeline must evaluate health, report validity, required coverage, and policy decisions separately**; never check only `exit_code == 0` and assume security.

### 36.2. Why Never Use `|| true`?

```bash
# Anti-pattern: failing command still causes the shell job to succeed.
zap-baseline.py -t https://staging.example.test || true
```

If the target is unreachable, the report may be empty or uncreated while CI turns green. Instead, CI wrappers must **capture status and classify: scanner error/incomplete coverage → BLOCKED; policy FAIL → FAIL; nonblocking findings → REVIEW/WARN; criteria met → PASS**.

## 37. Automation Framework: Describing Authorized Scans and Waiting on the Queue

ZAP provides the **Automation Framework** with various jobs depending on version and add-ons. Workflows can include jobs for **spider**, **passiveScan-wait**, **report**, and exit status. Never copy an arbitrary YAML file and assume it runs on every ZAP release.

This is a **conceptual YAML workflow-contract diagram**, **not a directly runnable Automation Framework config**:

```yaml
workflow: zap-passive-observation-staging
authorization:
  target_origin: "https://staging.example.test"
  scope_document: "approved-staging-scope-v3"
  active_scan_allowed: false
steps:
  - name: preflight
    require_target_digest: true
    require_synthetic_account: true
    require_proxy_and_tls_checks: true
  - name: observe
    client: authorized_test_browser_or_api_client
    routes: ["/", "/api/orders/order-a"]
    limits:
      max_requests: 120
      no_destructive_workflows: true
  - name: passive_scan
    wait_for_queue_empty: true
    require_ruleset_revision: true
  - name: report
    output: redacted_alerts_with_evidence
    require_route_and_auth_coverage: true
  - name: gate
    on_tool_error: BLOCKED
    on_incomplete_coverage: BLOCKED
    on_new_blocking_finding: FAIL
    on_unresolved_alerts: NEEDS_REVIEW
```

**This is not a schema automatically understood by ZAP.** To run it for real, translate it into the **official Automation Framework config** for your pinned version, configuring contexts/users/jobs/reports, report-checking wrappers, and CI gates. Fields like `require_target_digest` and `on_incomplete_coverage` express **organizational policy**, not native ZAP flags.

### 37.1. PassiveScan-Wait Does Not Replace Achieving Coverage

A queue can be empty because **zero requests arrived**. Therefore verify **queue drained** **and** **visited route set/auth success**. A job finishing very quickly because it could not reach the target or only hit `/login` is **INCOMPLETE**, even if passive wait returns success.

## 38. Detecting Incomplete Queue State via the ZAP API

In some ZAP versions, the API reports the number of messages **awaiting passive scan** (for example, a view corresponding to `pscan/recordsToScan`). Usage must respect ZAP API key/access restrictions:

```text
ZAP API (conceptual local query):
  GET /JSON/pscan/view/recordsToScan/

Response example (illustrative):
  {"recordsToScan": "0"}
```

**Do not assume endpoint/response shapes are always identical**; check the API docs of your running ZAP version. The ZAP API should generally listen only on **localhost/trusted networks**, be protected by an API key when required, and never be exposed publicly unauthenticated. If CI must inspect the queue, use supported clients/ZAP Automation Framework and never print keys to logs.

### 38.1. Safe Completion Conditions

A passive job has **sufficient technical evidence** when:

- The browser/crawler finished in-scope steps with no abnormal pending requests.
- The passive scan queue reached completion per API/job logs.
- Reports exported cleanly and metadata confirms the right target/build/config.
- **Mandatory** routes/actors were observed successfully, not just returning auth errors.
- No hidden parser errors/timeouts or missing mandatory add-ons occurred.

If any mandatory part is missing, record `BLOCKED` or `NOT_ASSESSED` per policy before debating alert counts.

## 39. Reading JSON/HTML Reports: Which Fields to Trust and Which to Re-Verify?

Passive findings appear in both the **Alerts UI** and HTML/JSON reports. Report fields can include name, risk, confidence, URL, parameter, evidence, solution, references, CWE tags, and instances. **JSON field names/structure vary by ZAP version and report options**, so the example below is an **illustrative schema**, not real ZAP output:

```json
{
  "scanRunId": "zap-staging-1042",
  "target": "https://staging.example.test",
  "mode": "passive-observation",
  "appDigest": "sha256:<SYNTHETIC_DIGEST>",
  "visitedRoutes": [
    "GET /",
    "POST /auth/login",
    "GET /api/orders/order-a"
  ],
  "queueState": "complete",
  "alerts": [
    {
      "ruleId": "<PINNED_PASSIVE_RULE_ID>",
      "name": "Session cookie missing Secure attribute",
      "risk": "Medium",
      "confidence": "Medium",
      "method": "POST",
      "path": "/auth/login",
      "parameter": "SESSION",
      "evidence": "Set-Cookie: SESSION=<REDACTED>; Path=/; HttpOnly",
      "triage": "NEEDS_REVIEW"
    }
  ]
}
```

Before gating on it, **validate the actual report schema**, group instances properly, store the report hash, and verify routes/builds. **Never treat illustrative values as real measurements.**

### 39.1. Minimum Required Manifest Fields

| Field | Why |
|---|---|
| `scanRunId` | Links results and logs |
| `targetOrigin` | Prevents wrong-host confusion |
| `sourceSha/artifactDigest` | Prevents scanning stale images |
| `zapVersion/addons` | Rulesets and behavior change across versions |
| `context/actor` | Avoids confusing public vs authenticated |
| `visitedRoutes/methods` | Shows coverage |
| `passiveQueueStatus` | Prevents premature export |
| `reportHash` | Detects report tampering |
| `timeout/errorCount` | Prevents failing open |
| `triagePolicyRevision` | Reproduces PASS/FAIL decisions |

## 40. CI/CD: Blending Passive Findings into the Security Gate Properly

A possible workflow for the DevSecOps module:

```mermaid
flowchart TD
    A["Source SHA + immutable build artifact"] --> B["Deploy isolated staging"]
    B --> C["Verify target digest, account, and fixture"]
    C --> D["Authorized browser/API traffic or bounded spider"]
    D --> E["ZAP History + Passive Scan"]
    E --> F{"Queue, report, and route coverage complete?"}
    F -- "No" --> X["BLOCKED / NOT_ASSESSED"]
    F -- "Yes" --> G["Normalize alerts + dedup + triage evidence"]
    G --> H{"New blocking policy violation?"}
    H -- "Yes" --> I["FAIL + remediation"]
    H -- "Unverified" --> J["NEEDS_REVIEW + owner"]
    H -- "No" --> K["PASS for passive DAST stage"]
    K --> L["Combine Semgrep/CodeQL + API authz tests"]
    L --> M["Release decision with audit evidence"]
```

**PASS for the passive DAST stage** only confirms the checked conditions/routes/rules. It **does not** assert that active DAST, SQLi, SSRF, BOLA, business logic, or all code paths were tested. Release policy must inspect results from all required testing layers.

## 41. Gate Policy Matrix for Passive Alerts

| Scenario | Internal Label | Action |
|---|---|---|
| ZAP cannot connect to staging | **BLOCKED** | Fix network/target, rerun |
| Proxy capture ran, but customer session expired | **NOT_ASSESSED/BLOCKED** | Redo auth preflight and capture |
| Passive queue still has 350 messages | **INCOMPLETE** | Wait/investigate timeout; do not publish final conclusion |
| Missing security header on public resource, policy allows review | **WARN/NEEDS_REVIEW** | Assign owner, verify context |
| Session cookie missing `Secure` and policy confirms session cookie | **CONFIRMED** | Prioritize fix, may FAIL per risk gate |
| Header issue only on third-party out-of-scope CDN asset | **OUT_OF_SCOPE** | Do not active-scan; note limitation and relevant owner |
| Verified FP alert with evidence and reviewer | **FALSE_POSITIVE** | Scoped suppression/record and review trigger |
| Missing `no-store` on private multi-tenant response with shared-cache risk | **CONFIRMED/FAIL** | Review impact and fix per policy |
| No alerts on sufficiently observed mandatory routes/actors | **PASS (stage)** | Still requires SAST, other DAST, and business tests |

### 41.1. Quality Gates Need Policy Versions and Owners

Do not map `alertRisk=High` directly to **final business severity** without risk evaluation, especially at low confidence or on insensitive routes. However, if the pipeline must block any new High, clearly define **criteria and exception approvals**, and never allow PR authors to disable rulesets or change WARN to IGNORE to merge.

## 42. How to Verify a Fix for a Passive Alert

Suppose ZAP observed `Set-Cookie: SESSION` lacking `Secure`:

1. **Pre-fix:** save case ID, redacted request/response, exact route, test actor, origin, and build digest.
2. **Identify root cause:** cookie setter in app, reverse proxy, or auth gateway? Are there multiple instances?
3. **Write a regression assertion:** HTTPS login responses must carry the cookie flags required by policy.
4. **Fix at the right layer:** app/session config or reverse proxy—not merely hiding the alert in ZAP.
5. **Build and deploy a new candidate** with a verified source SHA/artifact digest.
6. **Reset test session**, log in again with synthetic credentials, and capture fresh request/response.
7. **Wait for the passive queue**, then verify the header actually changed and the report lacks the same alert in scope.
8. **Verify nothing broke:** cookie still works; SSO/CSRF/origin/caching behavior matches policy.
9. Only with complete evidence mark `FIXED_VERIFIED`; if the artifact is wrong or route unseen, mark `BLOCKED`.

### 42.1. Example HTTP Assertion in an Integration Test

Platform-neutral pseudocode (not a ZAP command):

```python
def assert_secure_session_cookie(login_response):
    # Login response over HTTPS using synthetic credentials.
    values = login_response.headers.get_all("Set-Cookie") or []
    session_cookies = [
        value for value in values
        if value.lstrip().startswith("SESSION=")
    ]
    assert session_cookies, "Missing SESSION cookie in expected response"
    for cookie in session_cookies:
        attributes = {
            part.strip().lower()
            for part in cookie.split(";")[1:]
        }
        assert "secure" in attributes
        assert "httponly" in attributes
        assert any(a.startswith("samesite=") for a in attributes)
```

**Pseudocode must be adapted to your actual HTTP client, header API, and cookie parser.** Splitting `Set-Cookie` on commas is unreliable in many cases, and checking `SameSite` requires the **policy-approved value**, not mere presence. The purpose is to illustrate turning an alert into a verifiable regression test.

## 43. Connecting to Semgrep and CodeQL: Finding the Source of Header/Cookie Alerts

Passive alerts report **runtime responses**. To fix quickly, we can use **SAST** to locate where settings originate:

| ZAP Evidence | What to Search in Code | Tool/Method |
|---|---|---|
| `SESSION` lacks `Secure` | Session cookie setter / Spring Security / reverse proxy config | Code search, Semgrep config rule, review |
| Response lacks `Cache-Control` | API middleware/filter and gateway policy | Static review, Spring filters/config, tests |
| `CSP` absent | Security headers config and proxy overrides | Semgrep/CodeQL when rules/models support |
| Stack trace leaked in `500` | Exception handlers/debug flags | SAST and integration error tests |
| Reflected untrusted content in HTML | Template/DOM sinks, source–sink dataflow | Semgrep taint/CodeQL and browser tests |
| CORS origin reflection | CORS config/response filter | Static config review, API/browser negative controls |

**Not every server header lives in the source repository**: ingress controllers, CDNs, WAFs, service meshes, and reverse proxies can add/strip headers. Clean SAST does not refute ZAP evidence; missing ZAP alerts do not refute a CodeQL source-to-sink trace if the route was never visited.

### 43.1. Both Evidence Layers Must Share the Same Artifact

If Semgrep/CodeQL scanned source commit `c2`, while ZAP observed staging running an image from `c1`, you cannot use a clean DAST result to conclude `c2`'s fix worked. Record **source SHA, image digest, deployment config revision, and report IDs**; verification across app/gateway/edge configs may be needed simultaneously.

## 44. Case Study A: A Cookie Alert Misjudged

**Hypothetical scenario:** ZAP Baseline on staging returns three "Cookie No HttpOnly Flag" alerts. Reviewer A wants to mark all High; Reviewer B wants to IGNORE all because the app uses HTTPS.

Responses:

```http
HTTP/1.1 200 OK
Set-Cookie: theme=dark; Path=/; SameSite=Lax
Set-Cookie: SESSION=<REDACTED>; Path=/; Secure; SameSite=Lax
Set-Cookie: XSRF-TOKEN=<REDACTED>; Path=/; Secure; SameSite=Lax
```

### 44.1. Analysis

- `theme` is a non-sensitive preference meant to be read by client scripts; **missing HttpOnly is not necessarily a vulnerability**.
- `SESSION` is an auth/session cookie; missing `HttpOnly` warrants priority review and remediation—HTTPS/`Secure` **does not replace `HttpOnly`**.
- `XSRF-TOKEN` may be **intentionally readable by JavaScript to send back** under a valid CSRF mechanism; do not blindly mandate HttpOnly if architecture requires JS access, though token binding, CSRF policy, and XSS exposure must be reviewed.
- All three `Set-Cookie` headers appear in one response yet require **classification by function**; you cannot apply "all High" or "all Ignore" uniformly.

### 44.2. Right Actions

Assign separate dispositions: `theme` may be safe/policy-accepted, `SESSION` is a finding requiring remediation if policy mandates it, and `XSRF-TOKEN` requires CSRF design verification. Retain redacted raw responses, cookie names, and version/owner; fix and retest. **Do not fix by enabling HttpOnly on every cookie if the app needs JS to read the XSRF token and the workflow does not support changing that.**

## 45. Case Study B: "0 Alerts" Report While Authenticated Routes Went Unscanned

**Hypothetical scenario:** a ZAP Baseline job runs and outputs:

```text
Target: https://staging.example.test
Spider visited:
  GET /                 -> 200
  GET /login            -> 200
  GET /api/orders       -> 302 Location: /login

Passive queue: 0 pending
Alerts after filters: 0
Build digest: d2
Expected mandatory route:
  GET /api/orders/order-a as alice-blue -> 200 with SYNTHETIC_ORDER_A
```

### 45.1. Why Is This Not a PASS?

1. `302 /login` shows the **authenticated API flow was never observed**.
2. An empty passive queue only proves **available messages were processed**, not route coverage.
3. `0 alerts` provides no evidence that the orders API has proper cache/cookie/response policies.
4. **Auth preflight** is needed: valid login cookie/session, right actor Alice, and positive control marker A.
5. If target d2 is not the release candidate digest, fix identity before comparing findings.

**Conclusion:** `INCOMPLETE/BLOCKED` for a security gate requiring authenticated order coverage. Rerun with an authorized session, visit the right routes, wait for the passive queue, then evaluate alerts. Even with zero alerts after full coverage, state only **"no alerts detected under the observed rules and traffic."**

## 46. Hands-On Lab: Observing, Reading, and Triaging in ZAP

**Goal:** conduct a safe observation session with ZAP on staging using synthetic accounts, producing an evidence-backed passive alert record and a coverage conclusion.

### 46.1. Preparation

1. Record target origin, authorized scope, build/artifact digest, ZAP version, and policy revision.
2. Prepare a dedicated test browser profile, ZAP proxy address, and approved CA trust.
3. Prepare `alice-blue` and fixture `order-a` containing a synthetic marker.
4. Ensure no automatic active scan/fuzzer is enabled outside the plan.
5. List mandatory routes: public homepage, login, owner order API, and logout/cleanup if allowed.
6. Define the request budget and endpoints **crawlers must not invoke**.

### 46.2. Observation

1. Open the public page; confirm HTTP messages appear in History.
2. Log in with the test user and observe redacted `Set-Cookie`.
3. Call Alice's own order API and confirm marker A.
4. Open raw requests/responses; record `Content-Type`, `Cache-Control`, CSP/HSTS/nosniff if present, and cookie flags.
5. Review alerts generated after the passive queue finishes.
6. **Do not** add active-scan payloads just to "get more results."

### 46.3. Analysis

1. Pick a real cookie/cache/header alert **if one appeared**; otherwise pick a hypothetical case from Section 44 and clearly mark it not a real finding.
2. Identify rule, risk, confidence, method, URL, and response evidence.
3. Evaluate the **security invariant** by data sensitivity/public vs private.
4. Distinguish **confirmed policy violation, false positive, needs review**.
5. Find root cause: app response filter, auth/session config, or reverse proxy/gateway.
6. Propose a concise regression test and remediation; assign an owner.

### 46.4. Required Outputs

| Artifact | Contents |
|---|---|
| Observation manifest | Target, build digest, ZAP version, scope, roles |
| Coverage matrix | Route/method/actor/expected marker/observed status |
| Passive queue evidence | Run complete or reason incomplete |
| Redacted HTTP evidence | Header/body fragments sufficient to prove |
| Alert triage | Rule ID, risk/confidence, invariant, disposition, owner |
| Fix/regression plan | Code/config change and post-deploy check |
| CI decision | PASS/FAIL/NEEDS_REVIEW/BLOCKED with explanation |

Never submit a ZAP session file containing real tokens. If using only simulated data, label it **"hypothetical exercise"** rather than implying a product was scanned and found buggy.

## 47. Gherkin: Acceptance Criteria for Observation and Passive Alerts

```gherkin
Feature: HTTP observation and passive alert analysis with OWASP ZAP

  Scenario: Observing valid responses when browser proxy is configured
    Given the test browser uses an approved ZAP proxy
    And the staging target is within testing scope
    When the test browser opens a safe public route
    Then ZAP History records the matching request and response
    And no real credentials are sent to shared reports

  Scenario: Not confusing passive rules with the spider
    Given a ZAP Baseline run has spider enabled to discover URLs
    When the pipeline evaluates impact on the target
    Then spider requests are counted in the traffic budget
    And passive rules are not described as active attack payloads

  Scenario: Session cookie lacking HttpOnly must be classified by function
    Given a response contains the test app's SESSION cookie
    And the cookie lacks the HttpOnly attribute
    When the reviewer analyzes the passive alert
    Then the reviewer inspects cookie purpose, scope, and browser behavior
    And does not label it exploited solely from the missing flag

  Scenario: Preference cookie is not equated with a session cookie
    Given a response sets a non-sensitive theme cookie read by JavaScript
    When ZAP alerts on missing HttpOnly
    Then the reviewer may conclude not applicable per documented policy
    And the decision records owner, scope, and rationale

  Scenario: Report is not ready while passive queue is unfinished
    Given HTTP capture contains messages needing analysis
    And the passive scan queue still has pending messages
    When CI prepares to collect results
    Then the pipeline records INCOMPLETE or waits within approved budget
    And does not declare scan PASS just because zero alerts appeared yet

  Scenario: Missing authenticated route coverage is not zero vulnerabilities
    Given the orders API requires the alice-blue session
    And ZAP receives only 302 redirects to login
    When the report has zero passive alerts
    Then the orders API is marked NOT_ASSESSED or BLOCKED
    And CI does not release under a gate requiring that route

  Scenario: Cookie flag fix must be retested on the right artifact
    Given the SESSION cookie fix is in image digest d2
    And staging currently runs image digest d1
    When ZAP observes a response with full cookie flags
    Then fix d2 is not automatically marked FIXED_VERIFIED
    And runtime retest of d2 stays BLOCKED until the right artifact deploys

  Scenario: Header absence does not automatically prove severe impact
    Given ZAP reports missing Cache-Control on a response
    When the reviewer checks content and cache context
    Then the reviewer determines whether data is public or private
    And only rates risk after checking the security invariant
```

**Gherkin defines acceptance criteria**, not immediately runnable automated tests. Implementation requires step definitions, browser/API clients, ZAP setup, scan manifests, report parsers, test accounts, fixture resets, and policy evaluators. The scenarios do not require actively exploiting a live application.

## 48. Checklist Before Using Passive Scan as DevSecOps Evidence

- [ ] Target, origin, build digest, and staging environment are approved.
- [ ] Testing authorization, URL/method/actor scope, and request budget are clear.
- [ ] No real customer data, real tokens/cookies, or secrets in shared reports.
- [ ] ZAP version, add-ons, and passive ruleset/config are recorded.
- [ ] Browser/API client genuinely routes HTTP(S) through the ZAP proxy.
- [ ] ZAP CA is trusted only in authorized test profiles/truststores.
- [ ] TLS errors are handled safely; verification is not disabled in production.
- [ ] Sites tree, History, and Alerts are not confused as the same data type.
- [ ] Positive control verifies the test session/user is still valid.
- [ ] Context/include/exclude and scan scope do not open to third-party hosts.
- [ ] Active scan/fuzzers are not enabled outside lab approval.
- [ ] Browser clicks and spider requests can cause side effects and are controlled.
- [ ] ZAP Baseline is understood to include a traffic-generating crawl, not "zero requests."
- [ ] Reports state URL/method/actor/route coverage, not just alert counts.
- [ ] Passive queue finishes or clearly logs INCOMPLETE/BLOCKED.
- [ ] Unobserved routes/roles are marked NOT_ASSESSED, not safe.
- [ ] Each alert records rule ID, risk, confidence, evidence, URL, and response context.
- [ ] Scanner risk is separated from reviewer confidence and business impact.
- [ ] Header/cookie findings are classified by **session vs preference, HTML vs JSON, private vs public**.
- [ ] Missing `Secure`, `HttpOnly`, and `SameSite` are reviewed individually by cookie purpose.
- [ ] HSTS is evaluated on the exact HTTPS origin and subdomain policy.
- [ ] CSP/report-only/`frame-ancestors` are checked in the right browser context.
- [ ] `X-Content-Type-Options` and Content-Type are inspected together on the response.
- [ ] Cache-Control is evaluated against data sensitivity and shared cache context.
- [ ] CORS is inspected alongside Origin/credentials/Vary and authorization policy.
- [ ] Information disclosure alerts have real evidence, not just generic regex matches.
- [ ] False positives have reviewer, reason, scope, and expiry/review triggers.
- [ ] Entire rules are not disabled simply because one endpoint is exempt.
- [ ] Duplicate occurrences are grouped by root cause while preserving HTTP evidence.
- [ ] API BOLA/field authorization is tested with separate actor/tenant tests.
- [ ] Uncovered SPA/GraphQL/WebSocket areas are stated in residual risk.
- [ ] CI separates tool failures, incomplete coverage, findings, and policy gates.
- [ ] `|| true` is never used to hide scanner errors or missing reports.
- [ ] Report/parser format is validated for the exact version; illustrative schemas are not treated as real output.
- [ ] Semgrep/CodeQL SAST and DAST findings are linked via source/build identity.
- [ ] Fixes are verified on the right image digest/config revision, not merely because an alert disappeared.
- [ ] Owners, deadlines, evidence refs, and PASS/FAIL/NEEDS_REVIEW/BLOCKED decisions exist.
- [ ] "0 alerts" dashboards are interpreted within **observed rules and traffic**, never as whole-product security certification.

## 49. Summary

**Observing traffic and analyzing passive alerts** with **OWASP ZAP** is the skill of accurately reading **HTTP requests/responses** before drawing security conclusions. ZAP acts as a proxy recording History and the Sites tree; **passive scanning** checks seen messages to raise alerts on cookies, headers, CSP, HSTS, MIME/nosniff, cache, CORS, or information disclosed in responses. When evaluating, testers must examine **raw evidence, URL/method/actor, data type, risk/confidence, and business rules**, rather than treating an alert name as a proven exploit.

The core insight is that **passive rules do not generate attack payloads on their own, yet browser/spider/baseline workflows still generate requests and side effects**. A report is trustworthy only when **targeting the right build, having necessary authenticated coverage, finishing the passive queue, validating report integrity, and not masking scan errors**. Distinguish false positives from insufficient evidence; document untested routes explicitly and never assume `0 alerts` means `0 vulnerabilities`.

In **DEVSECOPS_SAST_DAST**, use ZAP to verify HTTP behavior in authorized environments, use **Semgrep/CodeQL** to trace root causes in source code, and use **API/browser regression tests** to validate authorization/business logic that passive scanning cannot test alone. **A good passive scan is not measured by alert count, but by observing the right scope, explaining every piece of evidence, and driving verifiable fixes in CI/CD.**

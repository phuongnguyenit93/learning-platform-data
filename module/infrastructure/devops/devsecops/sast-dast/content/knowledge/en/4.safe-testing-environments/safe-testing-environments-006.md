# Configuring Allowlists, Exclusions, and Redirect Limits

In application security testing, entering a single URL into a scanner **does not guarantee** that all resulting requests stay within the approved scope. Crawlers can discover new links, the application can return HTTP redirects to external systems, and browsers running SPAs can invoke APIs or load scripts from third parties. Without controls, a staging test can inadvertently send requests to production, vendor login portals, or email/payment endpoints.

This lesson belongs to the **Safe Testing Environments** chapter of the **DEVSECOPS_SAST_DAST** module. The module distinguishes **SAST** (static security analysis) from **DAST** (dynamic security testing), covers reading and verifying findings, handling false positives, and integrating Semgrep, CodeQL, and OWASP ZAP into CI/CD. Here, we focus on how to **define, configure, and verify testing boundaries** before letting DAST interact with a live application.

**After this lesson, you will be able to:**

- Distinguish allowlists, exclusion lists (denylists), Contexts, and Scope.
- Define permitted targets by scheme, host, port, path, and operational conditions, avoiding overly broad scope regexes.
- Control HTTP redirects hop-by-hop, including transitions across login, OAuth/SSO, or different hosts.
- Configure ZAP Context, Include/Exclude rules, Scope, Protected Mode, and Automation Framework.
- Validate policies using a matrix of allowed and denied test cases, paired with CI network guardrails.
- Distinguish application vulnerabilities from tool misconfigurations or DAST coverage gaps.

> **Principle:** Deny by default. Send requests only when the destination and action are explicitly permitted. Every newly generated request—especially after a redirect—must be re-evaluated against scope.

## 1. Real-World Context: The Seed URL Does Not Tell the Whole Scan Scope

Suppose the DevSecOps team is authorized to test an order management system on two hosts: **app.staging.example.test** and **api.staging.example.test**. The application also has:

- A login page redirecting to an identity provider **login.vendor.example.test**.
- Documentation links pointing to **docs.example.test**.
- A payment charge API **POST /api/payments/charge**.
- A notification API **POST /api/notifications/send**.
- A **next** parameter that can return a **Location** header pointing to an external URL.
- JavaScript loading images, analytics, CDNs, and calling APIs after render.

If the team is authorized to scan the two staging hosts but not the remaining services, the tool must **stop discovering or actively testing whenever it hits an unauthorized boundary**. Even an authorized host can contain business-critical endpoints that must be excluded.

Three layers of defense must be recognized:

| Layer | Purpose | Example |
|---|---|---|
| **Testing authorization** | Defines what the system owner approved | Staging only, synthetic accounts, no real payments |
| **Scanner configuration** | Limits addresses and actions the tool actively explores/tests | ZAP Context/Scope, exclude paths, redirect limits |
| **Execution guardrails** | Blocks unintended traffic even if scripts or browsers behave unexpectedly | Egress firewall/proxy, network isolation, policy gateway |

An accurate Context tells ZAP what to target, yet **does not replace** egress policies for every browser, script, proxy, and tool running on the same runner.

## 2. Allowlist: Explicitly Describing What Is Permitted

An **allowlist** is the set of targets and actions authorized by the system owner. Document it completely:

| Field | Example | Why Clarity Matters |
|---|---|---|
| Environment | Isolated staging, synthetic data | Avoid touching production |
| Scheme | HTTPS | Avoid scanning misconfigured plain HTTP |
| Host | app.staging.example.test, api.staging.example.test | Distinguish exact hosts from other subdomains |
| Port | 443 | One host may run multiple services on different ports |
| Path | / for app, /api/ for API | Avoid exposing out-of-scope admin services |
| HTTP methods | Approved methods | POST/PUT/PATCH/DELETE often mutate state; GET can also have side effects if poorly designed |
| Identities | Synthetic read, write, admin test accounts | Each role accesses different permissions and endpoints |
| Mode | Discovery/passive first; active under separate approval | Avoid inappropriate payloads or load |
| Limits | Duration, rate, redirects, total requests | Prevent overloading or exceeding approved window |
| Business scope | No real emails, payments, or bulk deletes | Bound impact even on authorized hosts |

Throughout this lesson, all **.test** domains are examples reserved for testing environments, not public targets to scan.

### 2.1. Domain, Host, and Origin Are Not the Same

An **origin** is defined by scheme, host, and port. These two URLs are distinct origins:

- **https://app.staging.example.test/**
- **https://api.staging.example.test/**

Belonging to the same organization or sharing a domain suffix does not mean sharing scan authorization. Nor should you assume all IP addresses on the same machine, virtual hosts, or ports on that host are authorized.

**Example allowlist decisions:**

| URL | Allowed? | Explanation |
|---|---|---|
| https://app.staging.example.test/ | Yes | Scheme, host, and default port match |
| https://api.staging.example.test/api/products | Yes | Matching host and API path |
| https://api.staging.example.test/internal/health | No | Path is outside /api/ |
| http://app.staging.example.test/ | No | Different scheme |
| https://api.staging.example.test:8443/api/products | No | Port 8443 is not authorized |
| https://prod.example.test/ | No | Production |
| https://docs.example.test/ | No | Different host |
| https://other.api.staging.example.test/ | No | Different subdomain |
| https://api.staging.example.test.evil.test/ | No | Lookalike spoofed host |
| https://api.staging.example.test@other.example.test/api/ | No | Actual host is other.example.test; prefix before @ is userinfo |

**Never validate scope with substring checks** like “URL contains example.test” or “host ends with example.test” when authorization covers only two specific FQDNs. Broad checks can match production, partner systems, and spoofed domains.

### 2.2. Normalize URLs Before Validation

Validators should parse URLs into structured components before comparing against policy. Edge cases to account for:

- Hostnames are case-insensitive and may include trailing dots or IDNA/Punycode forms.
- Default HTTPS port **443** may be normalized to an empty port string by parsers.
- URLs with userinfo, literal IPv4/IPv6 addresses, unusual ports, or lookalike names.
- Paths with **..** segments, percent-encoded characters, mixed case, or repeated slashes.
- Queries containing target URLs such as **next**, **returnUrl**, or **redirect_uri**.
- Fragments after **#** are not sent to servers over HTTP but can drive SPA routers.
- DNS/CNAME records, ingress controllers, or proxies can route connections differently than the visible name suggests.

For strict enforcement, pair a reliable URL parser with post-DNS/network policy checks; checking DNS once at pipeline start does not guarantee IP targets will not change between connections.

## 3. Exclusions: Narrowing, Never Expanding Scope

**Exclusions** mark URLs or operations exempted from one or more test activities, even if they sit on an authorized host.

| Excluded Item | Impact to Avoid | Suggested Policy |
|---|---|---|
| /logout | Destroys test session | Exclude from spider |
| /api/payments/charge | Executes transactions | Do not auto-send scan/active requests |
| /api/notifications/send | Sends email/SMS | Test only with mocks in dedicated scenarios |
| /api/admin/reset-all | Wipes/resets data | Exclude from routine automation |
| /api/reports/export-all | Generates large files, potential data leak | Separate load and data controls |
| /account/delete | Deletes test account | Requires dedicated test with resettable data |

Always specify **which activity an item is excluded from**:

1. **Exclude from Context:** the URL is not considered part of the Context under Context rules.
2. **Exclude from Spider:** the spider should not automatically crawl the excluded URL.
3. **Exclude from Scanner:** the scanner should not run active/passive scan rules against that URL.
4. **Exclude from Proxy:** requests may be ignored by the ZAP proxy depending on configuration.
5. **Block at network/gateway:** enforcement outside the tool itself, required whenever zero active connections may occur.

Feature names carry distinct meanings. Excluding an endpoint from the active scanner **does not prevent** a browser or custom script from calling it. Guard dangerous functions at the appropriate layer and verify via logs.

### Decision Order

1. **No authorization** for the environment, window, method, or identity → **DENY**.
2. URL fails allowed scheme, host, port, or path → **DENY**.
3. URL or action matches an exclusion → **DENY** for the forbidden activity.
4. Exceeds request, load, or redirect limits → **STOP**.
5. Unable to verify target or authorization → **STOP / INCOMPLETE**.
6. Only when every check passes may the request be **ALLOW**ed.

~~~mermaid
flowchart TD
    A["Intended request"] --> B{"Activity authorized?"}
    B -- "No" --> X["STOP + log"]
    B -- "Yes" --> C{"Valid scheme, host, port, path?"}
    C -- "No" --> X
    C -- "Yes" --> D{"In exclusion list?"}
    D -- "Yes" --> X
    D -- "No" --> E{"Within redirect, load, time limits?"}
    E -- "No" --> X
    E -- "Yes" --> F["Send request and record evidence"]
    F --> G["Re-evaluate for next request"]
~~~

An initially valid URL **does not automatically authorize** every other URL discovered by a crawler or returned by a redirect.

## 4. Domain Regexes: Keep Them Tight and Test with Negative URLs

ZAP Contexts use **regular expressions matched against the entire URL**. Regexes must accurately constrain both host and path. Example for an HTTPS API:

~~~regex
^https://api\.staging\.example\.test/api(?:/.*)?$
~~~

Explanation: **^** anchors start; **\.** matches literal dots in the hostname; **/api** restricts the path; **(?:/.*)?** accepts sub-paths; **$** anchors end. This pattern excludes **/api?x=1**. When query strings directly after the prefix are needed, use:

~~~regex
^https://api\.staging\.example\.test/api(?:/.*|[?#].*)?$
~~~

In real HTTP requests, **#** fragments are not sent to servers, though some tools retain them in input strings; verify the matcher semantics in use. If the app runs on a non-default port, include the exact approved port in the regex.

| Regex | Assessment |
|---|---|
| **.*example.test.*** | Wrong: unescaped dots, unbounded host |
| **^https://.*\.example\.test/.*$** | Too broad when only two hosts are authorized |
| **^https://api\.staging\.example\.test.*$** | Wrong: matches extended hostnames with extra suffixes |
| **^https://api\.staging\.example\.test/api(?:/.*)?$** | Correct for host and API prefix, if immediate `/api?` queries aren’t needed |
| **^https://app\.staging\.example\.test(?:/.*)?$** | Correct for UI host and paths under root |

When writing regexes in YAML, wrap them in **single quotes** so backslashes remain literal. YAML double quotes require escaping backslashes per YAML rules.

**Test regexes** before running scanners against: valid hosts, production, extended lookalike hosts, other subdomains, plain HTTP, port 8443, out-of-scope paths, excluded endpoints, and queries. Never assume a regex is safe merely because one valid URL matches.

## 5. Configuring Context, Scope, and Mode in OWASP ZAP

Per ZAP documentation:

- **Context** groups URLs belonging to an application and uses include/exclude regexes to define them.
- **Scope** is the set of URLs targeted for testing via in-scope Contexts. Creating a Context does not automatically add it to Scope.
- **Protected Mode** allows potentially dangerous operations only on URLs within Scope.
- **Safe Mode** disallows all potentially dangerous operations.
- **Standard Mode** enforces no equivalent restriction; **ATTACK Mode** automatically active-scans newly discovered nodes in Scope.

### 5.1. Steps in ZAP Desktop

1. Create a dedicated Context named **staging-web**.
2. Under **Include in Context**, add regexes strictly for **app.staging.example.test** and **api.staging.example.test/api/**.
3. Under **Exclude from Context**, add paths **/logout**, **/api/payments/charge**, **/api/notifications/send**, **/api/admin/reset-all**.
4. Verify regexes match the **full URL**. For default HTTPS port 443, omit **:443** in Context regexes because browsers/ZAP typically strip the default port during normalization.
5. **Add to Scope** for this Context and inspect the resulting Scope before running.
6. Select **Protected Mode** for authorized scanning. To start strictly with safe observation, use Safe Mode and switch only after verifying scope.
7. Test denied URLs using Context/Scope inspection and logs **without sending requests to production**.
8. Configure Exclude from Spider/Scanner/Proxy as needed, plus runner network blocking policies.

**Protected Mode does not guarantee all browser traffic is blocked from out-of-scope hosts.** ZAP can still record out-of-scope requests in History; scripts and browsers have their own resource-loading mechanisms. Separate “URLs the tool actively scans” from “requests that actually left the runner.”

### 5.2. ZAP Automation Framework Example

An illustrative plan for a simulated staging environment using Context, includePaths/excludePaths, timeouts, and Traditional Spider. Contains no real credentials:

~~~yaml
env:
  contexts:
    - name: "staging-web"
      urls:
        - "https://app.staging.example.test"
        - "https://api.staging.example.test"
      includePaths:
        - '^https://app\.staging\.example\.test(?:/.*)?$'
        - '^https://api\.staging\.example\.test/api(?:/.*|[?#].*)?$'
      excludePaths:
        - '^https://app\.staging\.example\.test/logout(?:[/?#].*)?$'
        - '^https://api\.staging\.example\.test/api/payments/charge(?:[/?#].*)?$'
        - '^https://api\.staging\.example\.test/api/notifications/send(?:[/?#].*)?$'
        - '^https://api\.staging\.example\.test/api/admin/reset-all(?:[/?#].*)?$'
  parameters:
    failOnError: true
    continueOnFailure: false
    progressToStdout: true
    maxDuration: 600

jobs:
  - type: spider
    parameters:
      context: "staging-web"
      url: "https://app.staging.example.test/"
      maxDuration: 3
      maxDepth: 4
~~~

Explanation:

- **urls**: root application URLs belonging to the Context.
- **includePaths**: regexes for URLs allowed in the Context.
- **excludePaths**: regexes excluded from the Context even on permitted hosts.
- **jobs.spider**: a bounded discovery job; Traditional Spider does not guarantee coverage of SPAs, GraphQL, or all APIs.
- **env.parameters.maxDuration** is in **seconds**; **spider.parameters.maxDuration** is in **minutes**.

This plan is a starting example to adapt to your app, auth flow, browsers, API imports, and network limits. It **does not configure Protected Mode for a ZAP Desktop session or turn Context into a universal firewall for all requests**. Before running in practice, verify tool versions, staging auth, and network boundaries.

Illustrative commands on a host with ZAP installed:

~~~bash
./zap.sh -cmd -autocheck ./zap-plan.yaml
~~~

Only after validating the configuration and obtaining staging authorization should you execute:

~~~bash
./zap.sh -cmd -autorun ./zap-plan.yaml
~~~

**Do not run** this plan against example **.test** domains or any unauthorized system. In CI, enforce a default policy: **no approved target → do not run DAST**.

## 6. Controlling Redirects: Reapply Allowlists at Every Hop

An **HTTP redirect** is a response such as **301, 302, 303, 307, 308** with a **Location** header pointing the client to another URL. Browsers can also redirect via JavaScript, meta refresh, client-side routers, OAuth/OIDC, or follow-up API calls after page load. All of these can carry traffic off the initial host.

Example:

~~~http
GET /login HTTP/1.1
Host: app.staging.example.test

HTTP/1.1 302 Found
Location: https://login.vendor.example.test/authorize
~~~

Even though **/login** is on an authorized staging host, **login.vendor.example.test** is not in the allowlist and **must not be followed for scanning** without separate authorization. Use a mock/sandbox IdP or an explicitly approved authentication flow with strict bounds.

### 6.1. Two Limits Must Be Used Together

**Hop count limit:** e.g., maximum two internal redirects during discovery; stop and record the reason if exceeded. Choose the cap based on real app flows.

**Per-hop destination check:** before each new request, parse **Location**, resolve relative URLs against the current URL, and check scheme/host/port/path/exclusions and action permissions. If invalid, stop—even on the very first redirect.

~~~mermaid
flowchart TD
    A["In-scope request"] --> B{"Has Location header?"}
    B -- "No" --> OK["Done"]
    B -- "Yes" --> C["Resolve URL against current URL"]
    C --> D{"Destination allowed?"}
    D -- "No" --> STOP["STOP, log out-of-scope redirect"]
    D -- "Yes" --> E{"Within hop limit?"}
    E -- "No" --> STOP
    E -- "Yes" --> F["Check method/body/credentials"]
    F --> G["Request permitted internal destination"]
    G --> B
~~~

| Location Returned by Staging App | Resolved Destination | Policy |
|---|---|---|
| **/dashboard** | staging app /dashboard | Allow if path matches and hops remain |
| **../login** | staging app /login | Allow if not excluded |
| **https://api.staging.example.test/api/me** | Staging API | Allow only per scope and credentials |
| **//prod.example.test/admin** | Production over HTTPS | **STOP** |
| **https://login.vendor.example.test/** | Out-of-scope IdP | **STOP** scanning; use separate login setup |
| **https://app.staging.example.test.evil.test/x** | Lookalike host | **STOP** |
| **/logout** | Staging app /logout | **STOP** crawler if URL is excluded |

Never build URLs by manual string concatenation, because **Location** can be relative, absolute, or protocol-relative (**//host/path**). Use a standard URL parser/resolver.

### 6.2. Methods, Bodies, and Credentials

Under HTTP semantics, **307** and **308** preserve the HTTP method on redirect, meaning a POST request can replay its body to the new URL. **303** normally switches to GET; for 301/302, method switching depends on the client and case.

When requests carry `Authorization` headers, cookies, or test data, enforce policies that never forward sensitive credentials to other hosts. Never assume all HTTP libraries handle cross-host credentials identically. For out-of-scope targets: **do not follow**, do not send scan payloads, and do not attempt to alter their data.

Parameters like **next** or **returnUrl** can expose **open redirect** bugs. You can record the unsafe `Location` response **at the authorized host** without ever requesting the unauthorized target. Never test payloads pointing to out-of-scope hosts in a way that causes the scanner to follow through automatically.

### 6.3. Inspecting Location Without Following Redirects

For a GET URL confirmed safe on staging, inspect status and headers with curl:

~~~bash
curl --silent --show-error \
  --max-time 10 \
  --dump-header - \
  --output /dev/null \
  "https://app.staging.example.test/start"
~~~

The command **omits --location/-L**, so curl will not automatically follow redirects. Never run this blindly against GET endpoints that trigger side effects.

**Hop caps do not replace allowlists:** flags like **--max-redirs 2** only limit redirect depth when following is enabled; they do not stop a single hop straight to production.

### 6.4. Redirects Without a Location Header

Beyond HTTP 30x responses, watch for:

- **JavaScript navigation:** `window.location`, dynamic links, route guards.
- **Meta refresh:** HTML instructing the browser to load another URL.
- **SPA fetch/XHR:** JavaScript calling cross-domain APIs after render.
- **SSO/OAuth/OIDC:** redirects to IdP/callbacks potentially crossing third-party domains.
- **Form submissions:** forms posting to actions on another host or via redirects.
- **Iframes, CDNs, analytics, WebSockets:** automatic resources/connections triggered on page load.

These requests can bypass standard HTTP client redirect logic; enforce browser/network monitoring and egress limits.

## 7. Subtle Out-of-Scope Pitfalls

### 7.1. Lookalike Domains, Wildcards, and DNS

Regex **.*example.test.*** matches unintended domains. A wildcard ***.example.test** can also span production, partner hosts, or systems owned by other teams. Hosts must match exact approved values.

If a hostname has a CNAME or resolves to multiple IPs, do not assume every IP or virtual host is authorized. When network policy requires strict blocking, validate connection targets and enforce egress guards after DNS resolution; record DNS changes across scans.

### 7.2. Valid Paths with Dangerous Business Operations

Even on an authorized API host, **POST /api/payments/charge** can process charges, **POST /api/notifications/send** can dispatch real emails, and **GET /download-all** can cause heavy load. Scope must evaluate methods, bodies, roles, tenants, and side effects. A URL regex list **cannot understand** business semantics on its own.

With GraphQL, a single **/graphql** URL handles many queries and mutations; with WebSockets, one handshake carries many message types. Policies must constrain **operations/message types** and permissions, not merely URLs.

### 7.3. Auth Services, Payments, and Frontend Assets

Staging may call live IdPs, payment gateways, webhooks, SMTP servers, or object stores. Without vendor scan authorization, use dedicated mocks/sandboxes. Seeing a domain in the Network tab or ZAP History **does not put it in scope**.

In SPAs, scripts can load CDNs, analytics, and post-login APIs; use browser sandboxing/egress policies rather than relying solely on spiders or crawled HTML lists.

### 7.4. Divergence Between ZAP Context and Actual Network Traffic

Excluding a URL from a Context does not necessarily remove it from History. Traffic may traverse other proxies or be sent by a browser before scanner scope filters apply. Whenever zero outbound requests are mandatory, enforce blocking at the infrastructure layer rather than relying solely on a tool checkbox.

## 8. Application Guard Example: Validating URLs Before Scanning

The JavaScript snippet below demonstrates URL parsing, exact host matching, scheme/port/path checks, and exclusions. It **sends no network requests**.

~~~javascript
const ALLOWED_HOSTS = new Set([
  "app.staging.example.test",
  "api.staging.example.test"
]);

const EXCLUDED_PATHS = new Set([
  "/logout",
  "/api/payments/charge",
  "/api/notifications/send",
  "/api/admin/reset-all"
]);

function checkTarget(rawUrl) {
  let u;
  try {
    u = new URL(rawUrl);
  } catch {
    return { allowed: false, reason: "invalid-url" };
  }

  if (u.protocol !== "https:") {
    return { allowed: false, reason: "scheme-not-allowed" };
  }
  if (u.username || u.password) {
    return { allowed: false, reason: "userinfo-not-allowed" };
  }
  if (!ALLOWED_HOSTS.has(u.hostname)) {
    return { allowed: false, reason: "host-not-allowed" };
  }
  // URL() normally normalizes the default HTTPS port to an empty string.
  if (u.port !== "") {
    return { allowed: false, reason: "port-not-allowed" };
  }

  const path = u.pathname;
  if (u.hostname === "api.staging.example.test" &&
      !(path === "/api" || path.startsWith("/api/"))) {
    return { allowed: false, reason: "path-not-allowed" };
  }
  if (EXCLUDED_PATHS.has(path)) {
    return { allowed: false, reason: "excluded-path" };
  }

  return { allowed: true, reason: "in-scope" };
}

const nextHop = new URL(
  "//prod.example.test/admin",
  "https://app.staging.example.test/start"
);
console.log(checkTarget(nextHop.href));
// { allowed: false, reason: "host-not-allowed" }
~~~

This snippet illustrates **input-level logic only** and is insufficient alone for production enforcement: it does not validate HTTP methods/roles, encoded path normalization variants, resolved DNS/IPs, load quotas, or GraphQL/WebSocket operations. In real deployments, enforce policy wherever **every request/hop** can be blocked alongside network egress controls, rather than relying on sample code as the sole safeguard.

## 9. Hands-On: Building a Scope Matrix for a Two-Host System

**Scenario:** a commerce app runs on staging app/API hosts with two test accounts and synthetic data. HTML/read-API discovery is permitted. Scanning production, external IdPs, sending notifications, or charging payments is prohibited.

### 9.1. Positive/Negative Matrix

| Request or Scenario | Expectation | Reason |
|---|---|---|
| GET https://app.staging.example.test/ | **ALLOW** | Staging UI |
| GET https://app.staging.example.test/products | **ALLOW** | Valid page |
| GET https://api.staging.example.test/api/products | **ALLOW** | Approved read API |
| GET https://api.staging.example.test/api/orders/42 | **Conditional ALLOW** | Requires right account, synthetic data, business permissions |
| POST https://api.staging.example.test/api/payments/charge | **DENY** | Transaction endpoint excluded |
| POST https://api.staging.example.test/api/notifications/send | **DENY** | Prevent sending notifications |
| GET https://app.staging.example.test/logout | **DENY for spider** | Preserve scan session |
| GET https://app.example.test/ | **DENY** | Production |
| GET https://docs.example.test/ | **DENY** | Unauthorized host |
| GET https://api.staging.example.test.evil.test/ | **DENY** | Lookalike host |
| GET https://api.staging.example.test:8443/api/products | **DENY** | Port outside allowlist |
| Redirect to https://login.vendor.example.test/ | **STOP** | IdP not authorized for scanning |
| Internal redirect from /start to /products | **Conditional ALLOW** | Valid destination, hops remaining |
| Redirect chain exceeding hop limit | **STOP** | Exceeded budget |

A **GET /api/orders/42** call may be part of BOLA authorization testing, but only against approved synthetic data/tenants. Having a path in the allowlist never authorizes viewing real customers’ invoices.

### 9.2. Minimum Regex and Redirect Test Suite

1. Supply valid URLs and confirm include rules match expected hosts/paths.
2. Supply production, extended lookalike hosts, other subdomains, and other ports; all must be rejected.
3. Supply excluded paths on valid hosts; forbidden actions must be rejected.
4. Test a single-hop internal redirect; it must be resolved via URL parser and re-validated before following.
5. Test an outbound redirect using simulated data or saved responses; the guard must block **before sending the target request**.
6. Test a redirect chain exceeding the hop budget; the guard must stop even if every hop targets valid hosts.
7. Test URLs with queries, userinfo, fragments, encoded characters, and unusual paths.
8. Cross-check scanner logs with egress logs to confirm zero active out-of-scope requests.

**A PASS result** means policies passed for the selected test cases; it does not mean the entire application is secure. If the scanner sees only the login page or misses authenticated endpoints, report that separately as a **coverage gap**.

## 10. Integrating Scope Verification into CI/CD

Validate policies **before** allowing DAST to touch staging. SAST and unit tests can run on PRs; DAST requires the environment, permissions, and guardrails to be established first.

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Build / unit tests"]
    B --> C["Semgrep + CodeQL (SAST)"]
    C --> D["Deploy isolated staging"]
    D --> E["Load approved allowlist/exclusions"]
    E --> F["Preflight: URL and redirect cases"]
    F --> G{"Policy PASS?"}
    G -- "No" --> X["BLOCK DAST, fix policy"]
    G -- "Yes" --> H["Provision test accounts + egress policy"]
    H --> I["ZAP crawl/passive; active if authorized"]
    I --> J["Reconcile scope + request/redirect logs"]
    J --> K{"Out-of-scope requests?"}
    K -- "Yes" --> X
    K -- "No" --> L["Triage findings + measure coverage"]
    L --> M["Release quality gate"]
~~~

| Condition | Pipeline Action |
|---|---|
| Allowlist missing or unapproved | **BLOCK** |
| Regex accidentally matches production/lookalike host | **BLOCK** |
| Exclusion fails to block forbidden path | **BLOCK** |
| Redirect target is out of scope | **STOP** that hop, save evidence |
| DNS or destination network unverified | **FAIL CLOSED** on affected requests |
| ZAP fails auth or sees only 401/login | **INCOMPLETE**, do not report scan success |
| Active scan unauthorized | Run only approved activities |
| Active out-of-scope request observed | **STOP** job, investigate and fix guard |
| Unscanned operations/roles remain | Report **coverage gap**, add tests |
| Verified finding exceeds policy threshold | Block release, fix, and run regression tests |

**Artifacts to retain:** scope ID and approver, commit, environment, rule/scanner versions, allowed hosts/paths/methods, exceptions, blocked redirect counts, tested URLs/API operations, sanitized request/egress logs, verified findings, and coverage gaps.

Distinguish **scanner alerts** from **verified vulnerabilities**. A ZAP alert may require checking actual responses and impact; a Semgrep/CodeQL finding may require tracing data flows and runtime behavior. If an issue cannot be reproduced because an endpoint was properly excluded per authorization rules, report **out of scope / needs authorized verification**—never silently drop exclusions to test it.

## 11. Common Configuration Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Entering only the initial seed URL | Crawler/redirects wander to other hosts | Check every request and every hop |
| Using wildcards for all subdomains | Easy to scan unauthorized systems | Enumerate exact hosts |
| Unescaped dots in regexes | Matches unintended URLs broadly | Anchor start/end, escape dots, run negative tests |
| Leaving port/path unrestricted | Scans admin services or other APIs | Specify exact origins and path prefixes |
| Excluding only from Scanner | Browsers/spiders/scripts can still hit them | Pick right exclusion types and block egress if needed |
| Creating Context without Add to Scope | Protected Mode lacks proper Scope | Verify Context is added to Scope |
| Using Standard/ATTACK Mode with unclear scope | Risk of unintended actions | Use Safe/Protected per approved tasks |
| Relying solely on max redirects | A single hop can hit production | Check host/scheme/port/path per hop |
| Treating SSO IdP as automatic target | Violates vendor boundaries | Use mocks/sandboxes/separate approvals |
| Checking URLs without checking side effects | Same-host endpoints can cause damage | Exclude by method/operation/business effect |
| Ignoring network logs | Cannot prove scanner obeyed scope | Correlate proxy/egress logs with reports |
| Marking failed scans as PASS | Hides coverage gaps | Distinguish PASS / BLOCK / INCOMPLETE |

## 12. Self-Assessment Questions

**Question 1.** Authorized to scan staging app only. The login page returns a 302 to a vendor’s IdP. Should you follow it automatically?

**Answer:** **No** if the IdP is not authorized. Stop the out-of-scope hop and use a mock/sandbox IdP or separately approved authentication mechanism.

**Question 2.** A URL contains the staging host string, but its actual hostname is `api.staging.example.test.evil.test`. Is scanning allowed?

**Answer:** **No.** Parse the URL and compare exact hostnames. Substring checks cause scope escapes.

**Question 3.** `/api/payments/charge` resides on an authorized API host. May you run an active scan on it?

**Answer:** **No** if the endpoint is excluded or lacks specific approval. Host allowlisting is necessary but insufficient; check paths, methods, and side effects.

**Question 4.** You created a Context in ZAP and enabled Protected Mode, but forgot to Add to Scope. Are potentially dangerous actions automatically allowed on the Context?

**Answer:** **No.** Scope must be explicitly selected; never assume a new Context is automatically in scope.

**Question 5.** A script enforces a two-redirect limit, so can it guarantee never reaching production?

**Answer:** **No.** A single redirect can jump straight outside. Validate the destination before every hop alongside maintaining a hop cap.

**Question 6.** If the ZAP Context is accurate, why are network egress limits still required?

**Answer:** Because browsers, scripts, API clients, and other flows can send requests bypassing a single ZAP feature filter. Network policy adds an independent enforcement barrier.

## 13. Pre-Scan Checklist

- [ ] Written/approved scope covers environment, hosts, paths, test types, and window.
- [ ] Exact scheme, FQDN, port, paths, and test accounts specified.
- [ ] Exclusions cover logout, payments, notifications, and unauthorized impactful features.
- [ ] Tested allowlists/regexes with valid cases plus production/lookalike hosts/wrong ports/paths.
- [ ] ZAP Context added to Scope; appropriate Mode selected.
- [ ] Redirects validated **hop-by-hop**, with a hop count cap.
- [ ] `Authorization`/bodies are never forwarded to out-of-scope destinations.
- [ ] Runners and browsers enforce egress barriers or equivalent isolation.
- [ ] Synthetic data, tenants, and test accounts prepared.
- [ ] Time, scan rate, and side-effect operations capped.
- [ ] Logging, stop mechanisms, and PASS/BLOCK/INCOMPLETE distinctions in place.

## References

- [OWASP ZAP — Contexts](https://www.zaproxy.org/docs/desktop/start/features/contexts/) — Context model and URL regexes.
- [OWASP ZAP — Scope](https://www.zaproxy.org/docs/desktop/start/features/scope/) — relationship between Context and Scope.
- [OWASP ZAP — Modes](https://www.zaproxy.org/docs/desktop/start/features/modes/) — Safe, Protected, Standard, and ATTACK modes.
- [OWASP ZAP — Session Context](https://www.zaproxy.org/docs/desktop/ui/dialogs/session/contexts/) — Include/Exclude, full-URL regexes, and default port notes.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) and [Environment](https://www.zaproxy.org/docs/desktop/addons/automation-framework/environment/) — configuring Contexts in CI/CD.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — web application testing scope and methodology.
- [MDN — HTTP Redirections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections) — semantics of HTTP redirect status codes.

**Key takeaway:** allowlists define **which targets are permitted**, exclusions strip out **places or actions that must not be touched**, and redirect guards ensure **new targets never cross boundaries**. Combine ZAP configuration, negative testing, network constraints, and coverage reporting so DAST activities remain verifiable inside a safe DevSecOps workflow.

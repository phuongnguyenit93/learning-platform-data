# Discovering Links Using a Traditional Crawler

## 1. Where Does a Traditional Crawler Sit in DAST?

In **DAST (Dynamic Application Security Testing)**, the tool observes a **running** application over HTTP(S) to determine its testable surface: pages, endpoints, parameters, forms, session state, and responses. Before testing for SQL Injection, XSS, security misconfiguration, or authorization flaws, the tool generally must know **which URLs exist and can be reached**. This process is called **discovery**.

A **traditional crawler** (also known as a *traditional spider* or *HTML spider*) typically starts from one or more root URLs, fetches HTTP responses, extracts followable paths from content and navigation info, and sequentially sends requests to newly discovered URLs within a configured scope. This is a technique for **finding the testing surface**, not proof that the tool tested all vulnerabilities on the discovered URLs.

In the **DEVSECOPS_SAST_DAST** module, learners must distinguish:

- **SAST** like Semgrep/CodeQL analyzes code and can see routes or logic that have never been invoked.
- **DAST** like OWASP ZAP tests the HTTP behavior of a deployment, yet depends on endpoints and states that were discovered.
- **Traditional crawlers** help DAST collect URLs, links, and some input points; their capability is constrained by HTML, scope configuration, authentication, and dynamically generated page content.

Order application example:

```text
https://staging.example.test/
  ├── /products
  │    └── /products/sku-001
  ├── /help
  ├── /login
  └── /orders             (requires account)
       └── /orders/order-a
```

If the homepage contains HTML links to `/products`, the crawler can discover them. However, if `/orders` appears only after login and is navigated via JavaScript, **an unauthenticated HTML crawler might never find or reach the order URLs**. A "zero DAST alerts" result for the uncrawled portion of the application carries no conclusive weight for that portion.

**Learning objectives:** explain the traditional crawler loop, choosing seed URLs and scope; analyze URL normalization, redirects, cookies, forms, and limitations on SPAs; practice safely planning **ZAP Spider**, measuring discovery quality, supplementing missing endpoint sources, and integrating results into an evidence-backed CI/CD workflow.

## 2. General Mechanism: From Seed URLs to a Link Queue

A typical crawler manages:

1. **Seed URLs:** initial permitted addresses, such as the staging homepage and `/help`.
2. **Frontier/queue:** list of unprocessed URLs.
3. **Visited set:** set of already-seen URLs/URL representations to reduce duplicate load.
4. **Scope policy:** allowed hosts, schemes, ports, paths, and crawl conditions.
5. **Fetcher:** component sending HTTP requests, enforcing rate limits, timeouts, and handling responses.
6. **Extractor:** component parsing HTML/metadata to detect new links.
7. **Recorder:** component logging URLs, status, redirects, content types, discovery source, and skip reasons.

```mermaid
flowchart TD
    A["Approved Seed URL"] --> B["Frontier queue"]
    B --> C{"Budget and URLs remaining?"}
    C -- "No" --> Z["Discovery and limits report"]
    C -- "Yes" --> D["Normalize URL, check scope/visited"]
    D --> E{"Allowed and unprocessed?"}
    E -- "No" --> C
    E -- "Yes" --> F["Send rate-limited HTTP request"]
    F --> G["Record status, redirect, content type"]
    G --> H["Parse links from suitable response"]
    H --> I["Enqueue new URLs into frontier"]
    I --> C
```

A crawler may use **BFS (breadth-first search)**, **DFS (depth-first search)**, or another priority strategy. BFS usually explores many pages near the seed first, whereas DFS tends to go deep along one branch. The exact traversal behavior of OWASP ZAP depends on the tool/version and configuration; **do not assume it is always pure BFS**.

### 2.1. Tool-Agnostic Pseudocode

```python
# Illustrative model; NOT a production scanning script.
frontier = queue(seed_urls)
visited = set()

while frontier and within_time_and_request_budget():
    candidate = frontier.pop()
    url = normalize(candidate)

    if not in_approved_scope(url):
        record_skipped(url, reason="out_of_scope")
        continue
    if url in visited:
        continue

    visited.add(url)
    response = fetch_with_rate_limit_and_session(url)
    record_result(url, response.status, response.content_type)

    if response.is_html:
        for link in extract_navigation_urls(response, base=url):
            if allowed_for_follow_up(link):
                frontier.push(link)
```

**The pseudocode is intentionally simplified.** Real crawlers must handle many URL variations, redirects, fragments, forms, duplicate content, sessions, connection errors, caches, depth limits, and content types. Marking "visited" prior to requesting helps prevent loops; when retrying transient errors, a separate retry policy is needed rather than counting every attempted URL as successfully discovered.

### 2.2. Baseline Metrics

| Metric | Meaning | What cannot be concluded |
|---|---|---|
| `queued URLs` | Number of URLs ever placed in the queue | Not necessarily requested |
| `requested URLs` | Number of URLs attempted | Not necessarily returning `2xx` or parsed |
| `successful pages` | Responses meeting defined success criteria | Not necessarily distinct functional pages |
| `new endpoints` | Newly discovered entry points in scope | Not all endpoints of the application |
| `redirects / auth failures` | Signals of redirection or missing privileges | Cannot measure logged-in area coverage without a session |
| `skipped / out of scope` | URLs not followed further | Does not mean "the app lacks that URL" |
| `crawl duration / budget` | Resources and time consumed | High speed does not equate to complete discovery |

## 3. Where Does a Traditional Crawler Extract Links From?

Given server-returned HTML, a crawler can locate navigation structures. Exact scope depends on the parser and tool; not every crawler supports every resource format.

| Source | Example | Discovery value | Notes |
|---|---|---|---|
| Anchor | `<a href="/products">` | Discovers navigation pages | Link may point to another host or just a fragment |
| Frame/iframe | `<iframe src="/embedded">` | Hints at embedded content | Scope and security policies must be respected |
| Form | `<form action="/search" method="get">` | Discovers endpoints and field names | Submitting forms can produce state-changing requests |
| HTTP Redirect | `Location: /dashboard` | Finds target URLs from `3xx` responses | Scope must be checked after redirect |
| Canonical/reference | `<link rel="canonical" href="...">` | Suggests representative content URL | Canonical does not govern permissions or scope |
| `robots.txt` / sitemap | Public path lists | Suggests URLs absent from menus | Not an authorization mechanism |
| Links in static HTML | URLs inside supported attributes/parser structures | Supplements followable paths | Never assume every URL string is recognized by the crawler |

An illustrative page:

```html
<!doctype html>
<html lang="en">
  <head><title>Test Application</title></head>
  <body>
    <a href="/products">Products</a>
    <a href="/help/faq">FAQ</a>
    <a href="#details">Details on same page</a>
    <form action="/search" method="get">
      <input name="q" />
      <button type="submit">Search</button>
    </form>
    <script src="/assets/app.js"></script>
  </body>
</html>
```

From `https://staging.example.test/`, potential navigation targets are `/products`, `/help/faq`, and `/search?q=...` depending on how the tool handles forms. The `#details` link only changes the **fragment** on the same document; fragments are normally not sent to the HTTP server. The JavaScript file may be fetched as an asset, yet **there is no guarantee the crawler executes the script to find routes generated inside it**.

### 3.1. Relative, Absolute Links, and Base URL

```text
Current page: https://staging.example.test/catalog/items/

href="../featured"           -> https://staging.example.test/catalog/featured
href="/support"              -> https://staging.example.test/support
href="https://docs.example.invalid/" -> different host, not automatically in scope
href="#reviews"              -> same document, fragment only
```

The crawler must resolve relative links against the document's actual **base URL**, accounting for the HTML `<base href="...">` element when supported by the parser. Never naively concatenate `currentURL + href`, as it can construct invalid addresses or distort host boundaries.

### 3.2. Forms Are Not Like Anchors

`<a href>` normally triggers GET navigation. Forms can use GET or POST and carry multiple fields, including hidden fields or CSRF tokens. Some spiders can extract form info and **may submit forms depending on configuration**, so spider behavior must not be assumed "read-only" by default.

For login forms, repeatedly auto-submitting bad sample data can trigger rate limits or account lockouts; for admin forms, submitting can alter data. Testing teams must **define form-handling rules**, disable or constrain unauthorized actions, and use synthetic data environments.

## 4. URL Normalization and Avoiding Infinite Loops

The same resource can be represented by multiple URLs. Without normalization, a crawler easily resends requests or falls into infinite generated URL traps.

```text
https://staging.example.test/products
https://staging.example.test/products#top
https://staging.example.test:443/products
https://staging.example.test/products?sort=price
https://staging.example.test/products?page=2
```

The first three addresses may point to the same HTTP resource under standard assumptions (`#top` as a fragment and `:443` as the default HTTPS port). The remaining two URLs **may represent different content**, so do not strip all query parameters merely to reduce duplicates.

Considerations:

1. **Scheme/host/port:** normalize origin comparisons, but do not automatically rewrite `http` to `https` unless justified/allowed by redirect policy.
2. **Fragment:** typically not sent in HTTP requests; can be dropped when identifying traditional fetch URLs.
3. **Path:** resolve `.` and `..` using standard URL libraries rather than ad-hoc string parsers.
4. **Query string:** retain parameters that alter resources; drop only tracking parameters verified not to affect content/functionality.
5. **Trailing slashes and casing:** never assume the server always treats `/orders` and `/orders/`, or uppercase/lowercase, identically.
6. **Redirects:** record the redirect chain and enforce scope at every hop; do not assume destination URLs remain allowed.
7. **Session IDs/tokens in URLs:** never log raw sensitive values and avoid generating infinite session-based variants.

### 4.1. Common Crawl Traps

| Trap | Example | How to constrain |
|---|---|---|
| Infinite calendar | `/calendar?month=...` | Limit path/depth/parameter variation count |
| Infinite pagination | `/products?page=999999` | Cap `page` threshold and max requests |
| Combinatorial parameters | `?sort=...&filter=...&page=...` | Pick representative parameters per coverage needs |
| Session in URL | `?sid=random-value` | Manage sessions via cookies; exclude secret-varying URLs |
| Redirect loops | `/a → /b → /a` | Limit redirect hops and detect cycles |
| Self-referencing links | Pages generating URLs with timestamps | Budgets/timeouts, controlled canonicalization |
| Free-text search | Every keyword generates a distinct page | Fixed test value list, no brute-forcing |

Limits protect infrastructure and keep results reproducible, though with a **trade-off**: too tight a budget may miss a valid branch. Thus reports must record both **how far the crawl reached** and **why it stopped**.

## 5. Scope Is a Mandatory Boundary Before Crawling

From a staging page, HTML may point to CDNs, payment services, external documentation, or production endpoints. If a crawler automatically follows all links, it may accidentally send requests to systems **outside the permitted scope**.

Example approved scope:

```text
Allowed origin:
  https://staging.example.test

Allowed paths:
  /products
  /products/*
  /help/*
  /login                   (GET only if appropriate)
  /orders/*                (use test accounts, dedicated policy)

Excluded paths:
  /admin/delete/*
  /logout
  /payments/*
  /api/actions/destructive/*

Request budget:
  up to N requests, rate R requests/sec as agreed
```

Values `N` and `R` must derive from **the resource budget agreed upon with the environment owner**, never hardcoded universally for all systems. If a path is out of scope even on the same host, do not probe it merely because the crawler found a link.

**Scope** must check at minimum scheme, hostname, port, and path; many organizations also constrain accounts/tenants, time windows, HTTP method types, and third-party services. **Setting the right seed URL alone does not make every discovered link safe to follow**.

### 5.1. `robots.txt` Is Not a Data Protection Mechanism

`robots.txt` is designed to guide compliant web crawlers, not act as an authentication/authorization layer. A path marked `Disallow` can still exist and be called directly; conversely, absence from a sitemap/robots file does not prove non-existence.

In authorized testing, project policy and approved scope determine which paths may be accessed, **not `robots.txt` contents alone**. Never use `robots.txt` as evidence that sensitive APIs are protected.

### 5.2. GET Can Also Mutate State

Even though HTTP principles expect GET to be a *safe method*, poorly designed applications might use `GET /orders/delete?id=...` to delete data. A crawler that only follows GET links **can still produce side effects** if such endpoints exist. Before scanning, review dangerous paths, fixture reset mechanisms, and run inside isolated staging.

**Do not infer "traditional spider" means "cannot impact the system."** Safety depends on the application, configured methods, actual requests, and permitted scope.

## 6. Redirects, Cookies, Sessions, and Authentication

An unauthenticated crawler typically sees only the **public surface** and login-prompt pages. To discover post-login functionality, the tool needs a **valid session context** and a way to ensure sessions do not expire or get logged out midway.

### 6.1. Unauthenticated Flow Example

```http
GET /orders HTTP/1.1
Host: staging.example.test

HTTP/1.1 302 Found
Location: /login
```

If the spider follows the redirect, it may record `/login` and **fail to collect links inside the orders page**. The `/orders` surface remains unexplored in depth; this is not a sign that order functionality is secure.

### 6.2. Flow with a Test Account

```mermaid
sequenceDiagram
    participant S as Traditional spider
    participant A as Staging app
    participant ID as Test identity/session
    S->>ID: Obtain authorized test session
    ID-->>S: Short-lived cookie/token
    S->>A: GET /orders with test session
    A-->>S: 200 HTML containing /orders/order-a link
    S->>A: GET /orders/order-a with test session
    A-->>S: 200 HTML or API response
    Note over S,A: Scope and access permissions checked at every step
```

Points to verify:

- **Accounts and roles:** each account sees only the parts it is authorized for. Crawling as account A does not represent every role or tenant.
- **Cookies/sessions:** use staging-specific credentials; never emit real tokens into artifacts. `Secure`, `HttpOnly`, and `SameSite` attributes affect how browsers send cookies; HTTP crawlers do not always mirror browser behavior completely.
- **CSRF tokens:** some forms carry dynamic tokens; a crawler lacking proper context may be rejected or send unwanted requests.
- **Re-authentication:** if the spider begins receiving `302` or `401` after session expiration, log the result as **authentication lost**—never count that region as covered.
- **Logout and password changes:** exclude from scope when discovery is the sole goal, preventing self-termination of sessions or state corruption.
- **Multiple roles:** to discover admin and customer privileges, run under separate managed contexts/accounts and cross-check results without mixing sessions/privileges.

Crawlers do not replace **authorization** testing. Account A seeing a link to `/orders/order-a` does not prove A cannot fetch `/orders/order-b` directly by URL. Testing BOLA/IDOR requires two-account API test cases inspecting returned data.

## 7. How Does a Traditional Crawler Differ from a Browser-Based Crawler?

**Traditional spiders** work primarily via HTTP requests and HTML/response parsers. In contrast, a **browser-based crawler/AJAX spider** uses a browser engine or browser automation to execute JavaScript and follow actions leading to new routes. This is not merely a speed difference.

| Property | Traditional spider | Browser/AJAX spider |
|---|---|---|
| Primary discovery source | Links/forms/redirects in received content | DOM after running scripts, UI actions, and simulated navigation |
| Executes JavaScript like a browser? | Usually **no**; may extract some static references depending on tool | Yes, within browser and automation support limits |
| Server-rendered HTML pages | Usually efficient, fast, and easy to observe | Works as well, though at higher resource cost |
| SPAs rendering only after API calls | May see very few routes | Often discovers better if workflows are triggered |
| Clicking menus, modals, lazy-load | Does not usually trigger UI actions itself | Can simulate some interactions, though still limited |
| Auth and state | Needs configured context/cookies/headers | Needs browser profiles/sessions and login workflows |
| Speed/resources | Generally lighter | Generally higher CPU/RAM/time cost |
| Blind spots | JS-generated URLs, unlinked routes, UI states | Untriggered events, missing data, complex flows |

SPA example:

```html
<div id="app"></div>
<script src="/assets/dashboard.js"></script>
```

```javascript
// Navigation model after JavaScript runs.
const button = document.querySelector("#open-orders");
if (button) {
  button.addEventListener("click", () => {
    window.location.assign("/orders");
  });
}
```

Initial HTML contains no anchor to `/orders`, so an HTML-only traditional spider misses this URL. Browser automation sees it **only if the button exists, the script executes, and the action is triggered**. Neither technique guarantees discovering every path in an application.

**Selection guidance:** SSR apps with clear links → prioritize traditional spider for the base surface; SPAs → combine browser crawler, OpenAPI, and workflow tests; apps with internal-only endpoints → supplement with inventory/router specifications rather than expecting crawlers to guess.

## 8. Sample Problem: Link Graph of a Sales Application

Assume a simulated environment:

```text
GET /                 -> HTML: /products, /help, /login
GET /products         -> HTML: /products/sku-001, /products/sku-002
GET /products/sku-001 -> HTML: /cart (link)
GET /help             -> HTML: /help/faq
GET /login            -> HTML with form POST /login
GET /orders           -> 302 /login if unauthenticated
GET /app              -> HTML shell; JS loads order list
GET /api/orders       -> JSON, not directly linked in HTML
```

With seed `/` and no session, `/products` and `/help` are easily found. `/orders` and `/api/orders` will be missed if unlinked in public HTML. Crawlers **do not automatically "guess" missing JSON endpoints**; achieving coverage requires supplementary sources:

| Endpoint type | Seed or supplementary method | Verification method |
|---|---|---|
| Public HTML link | Seed `/` then spider | Record URL, link source, HTTP status |
| Post-login route | Seed `/orders` with test session | Check status and role-appropriate content |
| Unlinked JSON API | OpenAPI/Swagger, test collection, API inventory | Compare imported path + method against defined API list |
| Click-triggered SPA route | Browser/AJAX spider, E2E workflows | Record UI state, URL, and generated requests |
| Route from email or deep link | Permitted route list and test accounts | Seed directly, confirm no leak to external systems |
| Inactive endpoint | Inventory and staging logs | Classify obsolete/deprecated; do not assume non-existence |

### 8.1. Computing Coverage with the Right Denominator

Suppose the **approved inventory** contains 20 GET endpoints relevant to the test; the traditional spider confirms reaching 12 endpoints:

```text
Discovery coverage (against this inventory) = 12 / 20 = 60%
```

That 60% figure **is not** "60% of code tested", "60% of vulnerabilities found", or "the remaining 40% definitely do not exist." Remaining endpoints might require login, appear only in an SPA, sit out of scope, or be excluded by scanner policy.

At least two separate numbers should be kept:

- **Known-endpoint reachability:** endpoints/methods successfully reached compared to the in-scope inventory.
- **Crawl-discovered links:** new URLs found by the spider, potentially with parameter variants and redirects.

For APIs, path `/orders/{id}` and values `/orders/order-a`, `/orders/order-b` share one **route pattern** while representing different authorization conditions. Never count individual ID-parameterized URLs as independent security endpoints without stating the definition.

## 9. Practicing with OWASP ZAP Traditional Spider

**OWASP ZAP** provides a Spider component to discover pages/paths; it also offers AJAX Spider or other techniques depending on version/configuration. When configuring, distinguish **finding URLs** from **actively scanning for vulnerabilities**. Spidering sends discovery requests; passive scanning analyzes responses; active scanning may send diverse probing inputs and must not be enabled automatically out of scope.

### 9.1. Preparing Staging Before Running

1. Verify hostname, DNS, and certificates belong to the **authorized** environment; never point at production.
2. Seed the database with **synthetic data**, least-privilege test accounts, and reset capability.
3. Establish host/path allowlists and forbidden endpoints such as logout, data deletion, fund transfers, or state-mutating operations.
4. Agree on request caps, duration, thread counts, and form-submission policies to avoid side effects.
5. Choose how to obtain test sessions and detect logged-out/expired states.
6. Define required discovery criteria, e.g., test sitemap URLs, published API routes, and mandatory workflows.

### 9.2. Conceptual ZAP UI Workflow

In ZAP versions supporting these features:

1. Configure a **Context** containing allowed URLs and **Exclude from Context/Spider** for dangerous paths.
2. Configure **authentication, session management, and users** if authenticated areas must be crawled; verify via a test request that session/role works.
3. Select the staging starting point from the Sites tab or a known URL, and run **Spider** with the proper context and limits.
4. Monitor new URL counts, response codes, DNS/TLS errors, redirects, and signs of sessions redirecting back to login.
5. Post-crawl, reconcile the Sites tree and results against the endpoint inventory; import API descriptions or use browser crawling for missing routes.
6. Use **Active Scan** only after separate approval of scope and impact; never treat it as a default discovery step.

Do not assume every ZAP version has identical menu locations or options; verify your team's actual installation. When using contexts, ensure **the right context/user is selected for the spider**, rather than creating a context and running the default spider.

### 9.3. ZAP Baseline Example for Staging

Illustrative command using a stable ZAP image in an authorized environment where Docker can reach the staging URL:

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 \
  -r zap-baseline.html \
  -J zap-baseline.json
```

`-m 2` is an example of limiting spider duration in minutes within the ZAP Baseline script. The Baseline script typically runs the spider to collect URLs, then runs **passive scanning** and generates reports. Even though it is not an active attack scan, **discovery requests can still mutate state** if the application uses unsafe GETs or the spider is configured to submit forms. Run only against risk-reviewed environments.

The command above provides neither an authentication context nor an API inventory; if the application requires login or relies on JavaScript, **a baseline report does not prove sufficient discovery**. In CI, pin an approved image version/digest instead of relying indefinitely on `stable` for reproducibility, and verify exit codes and report semantics for the exact script version used.

### 9.4. Observing with an HTTP Client to Debug Discovery

```bash
# Check response of an authorized seed.
curl -i 'https://staging.example.test/products'

# Check response of a route that may require a session.
curl -i 'https://staging.example.test/orders'
```

`curl` reveals status, `Location`, `Content-Type`, and partial HTML. However, `curl` does not crawl automatically, execute JavaScript like a browser, or carry a test session unless configured. For instance, `302 /login` on `/orders` shows a **need for an authenticated context**, not proof that the orders endpoint is absent.

## 10. When Does a Spider Find URLs Yet DAST Still Lacks Coverage?

| Symptom | Possible cause | Next step |
|---|---|---|
| URL returns `200` but only an SPA shell | Content renders after JavaScript | Use browser crawler/E2E or API descriptions |
| All `/orders/*` return `302` to login | Missing or expired session | Check context and test user; do not widen scope arbitrarily |
| URL consistently returns `403` | Valid authorization, WAF, proxy, or policy | Verify role and access path; do not bypass controls |
| Vast numbers of `?page=...` | Pagination loop / crawl trap | Limit parameters, depth, time, and budget |
| Only HTML seen, no JSON APIs | APIs invoked dynamically or unlinked in HTML | Import OpenAPI, seed endpoints, workflow tests |
| Many off-host links | CDNs, social, payments, docs | Enforce scope/excludes; do not follow out of scope |
| TLS/DNS errors | Misconfigured staging or scanner network | Fix environment, mark `BLOCKED` |
| Link exists yet not picked by spider | Unsupported structure, excluded, normalization, budget | Inspect skip reason and use valid supplementary seeds |
| URL results vary between two crawls | Data, session, build, or feature flags changed | Pin version, reset fixtures, and compare under controls |

**Discovering a URL ≠ testing all parameters.** A crawler might record `/search` without submitting representative values to `q`, testing authorization, or exercising error cases. After discovery, **dedicated tests must be built for in-scope input points**; this belongs to actual security/DAST testing, not an automatic byproduct of crawling.

## 11. Distinguishing Crawler Limitations from Application Security Flaws

### 11.1. Not Finding a Path Does Not Mean a Security Flaw

If `/api/admin/reports` is called only by JavaScript post-login, a traditional spider missing this URL is a **discovery limitation**, not a vulnerability. Likewise, having an admin link in public HTML is not automatically a vulnerability if the backend enforces authorization properly. Evaluate **reachability and impact**, not merely the presence or absence of a link.

### 11.2. Hidden Links Do Not Replace Authorization

A page might omit the link `/orders/order-b` for account A, yet A might still call that URL directly. That is why **API authorization tests** or two-account ZAP/test harnesses are necessary. Never conclude BOLA/IDOR is prevented simply because private links did not appear during account A's crawl.

### 11.3. Contextless DAST Alerts Can Be Wrong

ZAP may generate security header or cookie alerts on a login page, yet risk assessment requires examining the **final response, environment, sensitive content, application policy, and reproducibility**. It may also report zero issues on endpoints never reached. Triage teams must record **scanned URLs, accounts, authentication state, and rules** before judging.

## 12. Combining Traditional Crawling with SAST and Inventory Sources

**SAST and DAST complement one another but do not share the same coverage definition.** Crawlers observe links and requests on a deployment. Semgrep/CodeQL observe **code paths**, route annotations, controllers, API wrappers, or source–sink paths recognized by rules. A route found in code might not be deployed; a route on staging might originate from a dependency or proxy unknown to SAST scanning a single repository.

Suggested reconciliation workflow:

1. Build an **endpoint inventory** from OpenAPI docs, reviewed routers, and authorized test collections.
2. Run traditional spider on staging with confirmed scope/accounts.
3. Compare by **method + route pattern + role** rather than raw absolute URL strings alone.
4. For routes in inventory missed by the crawl, check whether they require sessions, JavaScript, direct seeds, or operate out of scope.
5. For new URLs found by the crawler outside inventory, investigate whether they are new/deprecated endpoints, redirects, or URL variants.
6. Use SAST to check **risky code paths** on identified routes and use API tests/DAST to verify deployed behavior.

Spring route check example:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    @GetMapping("/{id}")
    OrderDto getOrder(@PathVariable String id) {
        return service.findVisibleOrder(id);
    }
}
```

With this snippet, SAST seeing `GET /api/orders/{id}` helps **raise questions** about ownership checks and the origin of `id`. An HTML traditional spider may never see a corresponding link. Neither alone suffices to conclude the route is secure or insecure; test with accounts A/B or inspect `findVisibleOrder` logic.

**Do not force one tool to do the other's job.** Semgrep/CodeQL do not replace spiders for observing real redirects/cookies; ZAP Spider cannot read all source call paths like static analysis.

## 13. Designing Discovery Verification with Clear Oracles

A good crawl run should have **success criteria**, not merely "the spider finished without errors." Example for sales staging:

| ID | Preconditions | Check | Expected outcome |
|---|---|---|---|
| `CRAWL-01` | Seed `/` and valid scope | Spider on public HTML | Discovers `/products`, `/help`, `/login` if links appear |
| `CRAWL-02` | Valid `customer-a` session | Spider orders area in context A | Sees routes granted to A; no token leaks in report |
| `CRAWL-03` | No session | Access `/orders` | Records redirect/unauthorized; does not count order content as covered |
| `CRAWL-04` | `/app` built as SPA | HTML-only crawl | Clearly marks JS routes as unverified |
| `CRAWL-05` | Endpoint inventory has `GET /api/orders` | Compare crawled URLs vs inventory | Places missing endpoints on supplemental test list |
| `CRAWL-06` | Page has off-domain links | Monitor outbound URLs | Sends zero requests out of scope |
| `CRAWL-07` | Staging has state-mutating routes | Run spider under safety policy | Causes no unintended data changes outside defined scope |
| `CRAWL-08` | Run has time/request limits | Monitor stop reason | Reports `COMPLETE_WITHIN_BUDGET` or `INCOMPLETE` accurately |

Labels `COMPLETE_WITHIN_BUDGET` and `INCOMPLETE` are **illustrative internal reporting statuses**, not default statuses emitted by ZAP. "Complete within budget" does not mean "100% of the application discovered"; it only means the defined plan executed properly.

### 13.1. Minimum Evidence Package

Each crawl run should store:

- Staging **commit/build ID**, environment, and timestamp.
- **Seed URLs**, allowed/excluded scope, time/request budget, and form configuration.
- **User/role/tenant type**, how session validity was confirmed (without saving tokens).
- List of attempted URLs, statuses, redirects, and skip reasons, with **redaction** when URLs hold sensitive data.
- URL/route count against inventory and **denominator definition**.
- Gaps uncovered due to JavaScript, missing sessions, crawler limits, or out-of-scope exclusions.
- ZAP/report results, triaged alerts, and supplemental test scenarios.

If the tool stops due to TLS errors, network loss, timeouts, authentication failure, or crawl traps, record **BLOCKED/INCOMPLETE** accordingly. Never convert that outcome into "no vulnerabilities."

## 14. Safely Integrating Link Discovery into CI/CD

A DevSecOps loop can use a spider to assess the **discovered surface**, not as the sole security gate:

```mermaid
flowchart TD
    A["Pull request / merge"] --> B["SAST Semgrep/CodeQL"]
    B --> C["Build and unit/integration tests"]
    C --> D["Deploy staging + synthetic fixtures"]
    D --> E["Verify scope and test sessions"]
    E --> F["Budgeted Traditional Spider"]
    F --> G["Reconcile against route inventory"]
    G --> H{"Coverage/verification criteria met?"}
    H -- "No" --> I["Add seeds, API tests, browser crawler, or fix config"]
    I --> E
    H -- "Yes" --> J["DAST/passive scan and risk-based testing"]
    J --> K["Triage findings + save redacted evidence"]
    K --> L["Security release decision"]
```

One possible allocation:

| Stage | Goal | Decision criteria |
|---|---|---|
| PR | SAST reviews code/routes and unit tests | Valid scan output; new findings assigned |
| Staging setup | Create accounts/fixtures and verify host/egress | Does not point to production or send to out-of-scope third parties |
| Discovery | Traditional Spider with seeds and budget | URL/status/coverage report and gap reasons produced |
| Coverage completion | OpenAPI, browser crawl, supplemental E2E/API tests | Mandatory endpoints verified via suitable methods |
| Security verification | Approved ZAP passive/active and integration tests | Verified issues triaged; permissions and valid inputs tested |
| Release gate | Aggregate outcomes and gaps | `PASS/FAIL/BLOCKED/NEEDS_REVIEW` per project policy |

### 14.1. Preventing False "Green Pipelines"

A script running cleanly and producing a report file does not prove the scan covered critical routes. Gates must check **required URLs present**, **authenticated properly**, **no accidental scope breach**, **tool completed its task**, and **mandatory security checks executed**. If an app returns only an SPA HTML shell, the report must flag missing coverage and trigger supplemental steps rather than marking all endpoints PASS.

Changes such as adding new routes, migrating SSR to SPA, altering login policies, or adding tenants can shrink discovery coverage. Thus endpoint inventories and test workflows must be updated alongside releases.

### 14.2. Result Governance and CI Permissions

- Run scanners with least privilege; untrusted PR jobs should not receive production secrets.
- Use test sessions with TTLs, revoking or resetting after scanning.
- Never emit raw `Cookie`, `Authorization`, token-bearing URLs, or personal data into artifacts.
- Pin scanner versions, scripts, and scope configurations; retain build/fixture metadata for reproduction.
- If policy permits coverage exceptions, document **owner, reason, scope, and expiration**.
- Separate permissions for running crawls versus active scans because risk changes by request type.

## 15. Handling Misleading Results

### 15.1. "ZAP Found Very Few URLs, So the App Is Small"

Not necessarily. The frontend might be an SPA, the session expired, the bot only saw the login page, or scope exclusions are overly broad. Cross-check **endpoint inventory and network traces** in a test environment to catch routes hidden from an HTML spider.

### 15.2. "The Spider Visited `/orders`, So Order Functionality Was Tested"

Insufficient. It might have received `302` to login or `200` from an empty HTML shell. Verify **response, authentication, route pattern, and API requests**. After discovery, inputs, authorization, and data state must still be tested.

### 15.3. "No Alerts Means No Vulnerabilities"

Incorrect. Crawlers do not run all flows, test all roles, automatically evaluate business authorization, or guarantee finding every flaw. DAST scans can also miss undiscovered endpoints. **No findings** describes results strictly within the documented **scan scope**.

### 15.4. "Crawling Doesn't Mutate Data So It's Always Safe"

Cannot be assumed by default. GET endpoints can have side effects due to poor design, and crawlers may submit forms per configuration. Ensure **isolated staging, synthetic fixtures, excluded endpoints, budgets, and reset capability** before running.

### 15.5. "Adding More Seed URLs Is Always Better"

More seeds can boost coverage, yet they can also trigger duplicate queries, stray out of scope, or add load. Seeds should come from a **managed inventory**, prioritized by role and criticality. Measure effectiveness by catalog coverage, not merely total requests sent.

## 16. Practice Exercise: Reading Discovery Results and Choosing Next Steps

A team runs traditional spider with seed `https://staging.example.test/` and no session. Results:

```text
/                  200 text/html
/products          200 text/html
/products/sku-001  200 text/html
/help              200 text/html
/login             200 text/html
/orders            302 Location: /login
/app               200 text/html (only <div id="app">)
```

Approved inventory for the test run:

```text
GET  /products
GET  /products/{sku}
GET  /help
GET  /orders
GET  /orders/{id}
GET  /api/orders
POST /api/cart/items
```

### 16.1. Tasks

1. Identify routes with **confirmed successful HTTP response evidence**, redirected routes, and routes **lacking evidence** in the spider results.
2. Distinguish `/orders` appearing in the URL list from **having crawled order contents**.
3. Explain why `/app` returning `200` does not prove JavaScript-called APIs were discovered.
4. Propose the order of supplemental steps: synthetic-account context, API/OpenAPI inventory, browser crawling, or integration tests.
5. Pick one `CRAWL-*` criterion and design a PASS/FAIL/BLOCKED oracle, specifying conditions the spider did not yet meet.
6. Propose how to measure coverage by **route pattern + method** and store evidence without leaking session tokens.
7. State why these results must not be used to conclude authorization or SQL Injection were thoroughly checked.

### 16.2. Suggested Solutions

- `/products`, `/products/sku-001`, and `/help` have `200` response evidence in scope. `/orders` only has redirect evidence without a session; it must not count as post-login content tested.
- `/orders/{id}` and `/api/orders` have not appeared yet. `POST /api/cart/items` needs contract/method API tests; traditional spiders do not guarantee discovering and invoking this method properly.
- For the SPA at `/app`, add browser crawler/E2E workflows and OpenAPI, yet still verify permissions/tenants with explicit role tests.
- Create accounts A/B and synthetic orders, test owner GET, unauthenticated GET, and cross-owner GET; **never use real data deletion/modification functions** to test.
- Save the seed list, context, redacted requests/statuses/redirects, route inventory, budget, and reasons for missing routes. Never record `PASS` if tests lacked data or failed to execute.

## 17. Checklist Before and After Traditional Crawling

- [ ] Confirmed target is **staging/test** within permitted scope, not production or third-party systems.
- [ ] Defined seed URLs, allowed/excluded hosts/paths, and request/depth/time budgets.
- [ ] Reviewed endpoints with side effects, including GETs, and form-submission rules.
- [ ] Prepared test accounts, valid sessions, and synthetic fixtures if login areas need discovery.
- [ ] Distinguished traditional HTML crawling from browser/AJAX crawling for SPAs.
- [ ] Applied sensible URL normalization without blindly stripping meaningful query parameters.
- [ ] Constrained crawl traps, redirect loops, search, and infinite pagination.
- [ ] Monitored statuses, redirects, `401/403`, and session expiration timing.
- [ ] Built endpoint inventory by method + route pattern, not absolute URL counts alone.
- [ ] Arranged supplemental paths for spider-missed routes: OpenAPI, seeds, or browser/workflow tests.
- [ ] Avoided inferring "no vulnerabilities" from "no findings" or spider completion.
- [ ] Redacted cookies, tokens, PII from reports and logs; restricted artifact access and retention.
- [ ] Configured CI to reflect `BLOCKED/INCOMPLETE` when tools, networks, or auth fail.
- [ ] Established triage, dedicated security tests, and evidence-backed release decisions.

## 18. Summary

A **traditional crawler** discovers the web surface by fetching documents within permitted scope, parsing links/forms/redirects, and following new URLs via a controlled queue. It excels on server-rendered HTML with clear navigation, yet misses SPAs, unlinked endpoints, post-login states, and routes requiring UI actions or specialized workflows.

In **DEVSECOPS_SAST_DAST**, treat ZAP Spider output as a **bounded discovery map**, never a security certification. Pair it with inventories, **Semgrep/CodeQL SAST**, browser/API workflows, and targeted DAST checks; manage scope, sessions, budgets, synthetic data, and CI/CD evidence. This approach surfaces coverage gaps early, cuts false alerts, and prioritizes verifying parts of the application that truly matter.

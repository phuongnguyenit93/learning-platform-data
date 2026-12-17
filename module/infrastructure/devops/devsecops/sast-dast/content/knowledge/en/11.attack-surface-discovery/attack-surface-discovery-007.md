# Controlling URL Duplication, Dynamic Parameters, and Crawler Traps

## 1. The Problem in Attack Surface Discovery

**DAST (Dynamic Application Security Testing)** needs to discover the pages, APIs, and input entry points of a running application before it can test many classes of vulnerabilities. A crawler/spider typically starts from initial URLs (*seeds*), fetches documents or observes navigation, extracts links, and continues visiting new URLs. When an application uses search, filters, pagination, calendars, session tokens, or time-generated URLs, URL counts can explode rapidly even when the number of actual security functions is small.

For example, a website has URLs:

```text
https://staging.example.test/products?page=1
https://staging.example.test/products?page=2
https://staging.example.test/products?page=3
https://staging.example.test/products?sort=price
https://staging.example.test/products?sort=price&utm_source=test
https://staging.example.test/calendar?month=2027-01
https://staging.example.test/calendar?month=2027-02
...
```

If the crawler treats every distinct URL string as a brand-new page, it can fall into a **crawl trap** and exhaust its budget on near-identical variants. Conversely, if it strips the entire query string to deduplicate, it may **skip parameters affecting queries, access permissions, or business state**, leaving critical input entry points uncovered by DAST.

In the **Attack Surface Discovery** chapter of the **DEVSECOPS_SAST_DAST** module, the goal is not "as few URLs as possible", but **discovering sufficient security-relevant surfaces within safe scope and budget, with reporting that explains what was merged or skipped**. SAST tools like **Semgrep/CodeQL** expose routes and data flows in code; **OWASP ZAP** provides evidence of surfaces reachable while the application runs. Both sources must be cross-checked rather than substituted for one another.

After this lesson, learners can:

1. Distinguish **raw URLs**, **normalized URLs**, **endpoints/route patterns**, and **test scenarios**.
2. Design deduplication keys (*deduplication key*) that preserve path, query, session, and URL signature semantics.
3. Classify **time-varying parameters, tracking parameters, business parameters, and sensitive parameters**.
4. Recognize crawler traps such as infinite calendars, pagination, search, filter combinations, URL-embedded sessions, and redirect loops.
5. Set limits on depth, request count, rate, duration, scope, and per-route budgets; use ZAP Spider purposefully.
6. Measure coverage against an inventory, document false positives/false negatives of URL merging, and integrate discovery controls into CI/CD.

## 2. Four Types of "Duplication" Not to Confuse

| Unit | Example | When Are Two Items Considered Identical? | What to Be Careful About |
|---|---|---|---|
| **Raw URL string** | `/products?page=1`, `/products?page=01` | Only when character strings match exactly | How the server parses numbers may make them equivalent, yet never assume automatically |
| **Normalized URL** | `https://EXAMPLE.test:443/a#top`, `https://example.test/a` | Equivalent under normalization rules accepted for a specific goal | Fragments, hosts, ports, percent encoding, redirects, and server path case sensitivity |
| **Route pattern / endpoint** | `GET /orders/order-a`, `GET /orders/order-b` → `GET /orders/{id}` | Same method and route structure confirmed by inventory | Two IDs may belong to different users/tenants |
| **Security scenario** | A reads order A, A reads order B | Merged only when target, role, state, and expectation match | Never merge distinct authentication, authorization, or validation cases |

A crawler can reasonably use **one representative** across URL variants to avoid redundant fetches. Yet DAST still needs representative values for **inputs, roles, and states**: for example, `/orders/order-a` and `/orders/order-b` share a route pattern, yet require **two separate test cases** to detect BOLA/IDOR.

**Principle:** clearly define the purpose of each merge. Merging at the **network fetch** level differs from merging in the **route inventory**, and both differ from **reducing test cases**.

### 2.1. Do Not Confuse "Different URL" with "Different Resource"

```text
/products?page=1&utm_source=ci
/products?utm_source=ci&page=1
/products?page=1
```

On a page **verified** not to use `utm_source` as business data and independent of parameter order, these three URLs can be treated as the same variant for **page-fetch scheduling**. However, this is a **per-endpoint assumption**, not a system-wide rule: a backend might read duplicate parameters in order, verify signatures over the raw query string, or branch based on parameter values.

### 2.2. Do Not Confuse "Same Route" with "Same Authorization"

```text
GET /orders/order-a    (owner = customer-a)
GET /orders/order-b    (owner = customer-b)
```

If you keep only one representative URL for `GET /orders/{id}`, the scanner may fail to verify behavior across **different owners**. For security analysis, a test's identity key also requires at minimum **role, account/tenant, data state, and expected outcome**.

## 3. URL Processing Flow: From Link to Crawl Decision

A safe discovery pipeline may include these steps:

```mermaid
flowchart TD
    A["Seeds and discovered links"] --> B["Parse URL with standard parser"]
    B --> C{"Origin and path in scope?"}
    C -- "No" --> D["Skip + record reason"]
    C -- "Yes" --> E["Check method, auth, side effects"]
    E --> F{"Allowed to send request?"}
    F -- "No" --> D
    F -- "Yes" --> G["Build dedup key per endpoint policy"]
    G --> H{"Equivalent key already handled?"}
    H -- "Yes" --> I["Record alias/link to representative"]
    H -- "No" --> J["Check budget and priority"]
    J --> K{"Budget sufficient?"}
    K -- "No" --> L["Record uncovered: budget/depth"]
    K -- "Yes" --> M["Fetch original URL under control"]
    M --> N["Record HTTP status, redirect, and response"]
    N --> O["Extract new links/forms/entry points"]
    O --> A
```

Note three points:

- **Check scope before sending requests**, even for URLs extracted from trusted responses. Also re-verify destinations after redirects.
- **The dedup key decides whether to fetch redundantly**; do not rewrite it into a new URL to send as a request if transformations could break signatures or semantics.
- **Record skip reasons**: valid duplicate, out of scope, insufficient privileges, budget exceeded, side-effect endpoint, unrecognized query, or tool error. These reasons carry different meanings in coverage reporting.

### 3.1. Queue Management Pseudocode

```python
# Educational pseudocode, not a complete crawler.
queue = make_queue(approved_seeds)
seen_keys = set()

while queue and budget.remaining():
    candidate = queue.pop()
    parsed = parse_url(candidate)

    if not is_in_approved_scope(parsed):
        record_skip(candidate, "OUT_OF_SCOPE")
        continue

    if not is_request_safe_for_this_campaign(parsed):
        record_skip(candidate, "STATE_CHANGE_RISK")
        continue

    key = dedup_key(parsed, endpoint_policy)
    if key in seen_keys:
        record_alias(candidate, key)
        continue

    if not budget.allow(parsed):
        record_skip(candidate, "BUDGET_EXHAUSTED")
        continue

    seen_keys.add(key)
    response = request_with_limits(candidate)  # Use original URL, not the key.
    record_response(candidate, key, response)

    for link in extract_links(response):
        queue.push(link)
```

This pseudocode does not handle retries, signed URLs, HTTP methods other than GET, redirects, authentication, or browser-based crawling. In practice, **stop points and state history** must reflect network errors and expired sessions rather than marking everything in `seen_keys` as successfully tested.

## 4. URL Normalization: Which Operations Are Relatively Safe vs. Risky?

**URL normalization/canonicalization** converts multiple potentially equivalent representations into a consistent comparison form. No single "strip all differences" rule works for every application.

| Component | Usually Useful Handling | When to Keep Separate / Must Verify |
|---|---|---|
| Scheme `http`/`https` | Compare scheme explicitly in origin | **Never auto-merge** HTTP and HTTPS; mechanisms, cookies, and redirects differ |
| Host | Compare case-insensitively per DNS rules; check IDN/punycode | Do not change `www` to apex or merge subdomains without proof |
| Default port | `https://host:443` can equal `https://host` for origin checks | Preserve non-default ports and proxy/config differences |
| Fragment `#...` | Not sent in standard HTTP requests | **SPA hash-routers** use fragments for browser-side navigation state |
| Path `/a/../b` | Use standard parser/URL resolver per request semantics | Proxies/backends may handle encoded paths and slashes differently |
| Path case | Preserve as-is | `/Orders` and `/orders` may be two different routes |
| Trailing slash | Preserve unless redirects/equivalence verified | `/api/item` and `/api/item/` may be handled differently |
| Percent encoding | Parse/compare carefully; never double-decode | `%2F`, `%252F`, or encoded delimiters can alter path structure |
| Query parameters | Per-endpoint policy; keep meaningful parameters | Order, duplicate parameters, empty values, URL signatures may carry semantics |

### 4.1. Example of Different Strings Targeting the Same Hypothetical HTTP Endpoint

```text
https://STAGING.example.test:443/products#overview
https://staging.example.test/products
```

For a standard HTTP client **without hash-routing**, these two representations can point to `/products` on origin `https://staging.example.test`. Yet `#overview` can still change the browser UI; when covering SPA flows, store **UI navigation state** separately.

### 4.2. Dangerous Examples of "Over-Normalization"

```text
/users/123                  ≠ /users/456          (different resource and possibly permissions)
/api/search?q=alpha         ≠ /api/search?q=beta  (different input)
/reports?tenant=A           ≠ /reports?tenant=B   (different data scope)
/download?file=a&sig=abc    ≠ /download?file=a&sig=xyz  (different signature)
/path%2Fpart                ? /path/part          (do not assume equivalence)
/orders/                    ? /orders             (must verify routing/redirects)
```

Do not **lowercase the entire URL**, **percent-decode repeatedly**, **strip all queries**, or **force all URLs to HTTPS** to generate keys. Those actions can alter requests or erase critical security test cases.

### 4.3. Scope Enforcement Matters More Than Deduplication

A URL on a staging page might point to an external host, internal address, or production endpoint. The URL parser must extract the **true host and port**, not check via substring matches like `url.includes("example.test")`, because `staging.example.test.attacker.invalid` is not an authorized host.

Verify the **exact origin in the allowlist** and network/redirect policy; be especially careful with URL userinfo, host encodings, DNS/proxies, and internal addresses. A crawler must never go out of scope simply because a URL appeared in HTML. On redirects, re-check the **destination after each hop**; never forward credentials to out-of-scope hosts.

## 5. Classifying Query Parameters Before Deduplication

Not all query parameters play the same role. Every application needs a **per-route parameter semantics** table; if unclear, default to **keeping separate** and requesting review rather than dropping the parameter.

| Category | Example | Recommended Management |
|---|---|---|
| **Business / data control** | `tenant`, `owner`, `status`, `q`, `filter` | Keep in key; pick representative values by risk and permissions |
| **Pagination** | `page`, `offset`, `cursor` | Enforce page/depth limits and stop conditions; do not collapse all pages |
| **Sorting** | `sort`, `order`, `direction` | Check allowlisted values; keep several security-relevant combinations |
| **Tracking / analytics** | `utm_source`, `utm_campaign`, `gclid` | Drop from key only after verifying zero effect on routing, authz, or signatures |
| **Cache-buster or timestamp** | `_`, `t`, `cacheBust` | May be noise; drop only per route-specific policy and source review |
| **Session or sensitive identifiers** | `sid`, `session`, `token` | Avoid putting in URLs; never log values; use test sessions and redaction |
| **Signatures and expiration** | `sig`, `signature`, `expires` | **Never delete, arbitrarily reorder, or alter**; modifying invalidates signatures |
| **Feature flag / variant** | `mode`, `variant`, `locale` | Retain or group under control, as they can alter code paths and languages |

### 5.1. Dynamic Parameters Are Not Necessarily Meaningless

For example:

```text
/products?sort=price&_ts=1730000000
/products?sort=price&_ts=1730000001
```

If `_ts` is used purely to bust cache and plays no role in logic/security, it can be omitted from the **dedup key** to avoid redundant fetches. However, verify this from code, API docs, or staging behavior. Another parameter named `timestamp` might be a **data-selection condition** or **signature component**, so never strip parameters site-wide purely by name.

### 5.2. Query Order and Duplicate Parameters

```text
/search?tag=red&tag=blue
/search?tag=blue&tag=red
/search?role=user&role=admin
/search?role=admin&role=user
```

Depending on the framework, the backend may use the first value, last value, a multi-value list, or reject duplicate parameters. Request signatures may also rely on a specific canonical form. Therefore, **never automatically sort or drop duplicate parameters** on endpoints not verified to be *order-insensitive*. Repeated parameters can even form a dedicated HTTP parameter pollution security test.

### 5.3. High-Entropy Values

Session IDs, UUIDs, nonces, timestamps, and tokens can produce thousands of near-identical URLs. A long random string **is not enough to conclude it is meaningless**. Ask: is it an **access control key**, pagination cursor, record selector, cache-buster, or anti-CSRF token? Each category requires a different crawl policy.

**Never log raw tokens into duplicate URL lists.** Reports should store field names, routes, classification labels, and sanitized identifiers; if comparing whether two tokens match is necessary, use data-handling controls compliant with internal security policy without publishing raw values.

## 6. Building Dedup Keys by Verified Purpose and Scope

A reasonable structure for a **document refetch key** may include:

```text
dedup_key = (
  request_method,
  normalized_origin,
  path_without_unnecessary_changes,
  retained_query_pairs,
  session_scope_or_role_if_relevant,
  representative_state_class
)
```

**Do not stuff raw bodies or cookies into keys exported to artifacts**; when evaluating POST/PUT requests, use a dedicated request model and protect sensitive data. For a traditional spider discovering GET pages, a simple URL key often suffices for the fetch loop, yet **does not adequately represent all API or authorization cases**.

### 6.1. Python Example: Building Keys Without Altering Sent URLs

This code uses the **Python standard library** to illustrate a *per-endpoint* policy. It fetches no resources, logs no tokens, and never modifies original URLs. The example is limited to HTTPS, an approved staging host, and GET requests.

```python
from urllib.parse import urlsplit, parse_qsl

# Illustrative config: only this route was reviewed to ignore analytics params.
IGNORABLE_PARAMS_BY_PATH = {
    "/products": {"utm_source", "utm_campaign"},
}

# Use only after verifying the backend does not depend on query order.
ORDER_INSENSITIVE_PATHS = {"/products"}
ALLOWED_ORIGINS = {("https", "staging.example.test", 443)}


def canonical_fetch_key(raw_url: str, role: str):
    parts = urlsplit(raw_url)
    if parts.username is not None or parts.password is not None:
        raise ValueError("URLs with userinfo are not permitted")

    scheme = parts.scheme.lower()
    host = parts.hostname  # urllib.parse normalizes hostname to lowercase.
    if host is None:
        raise ValueError("URL is missing hostname")

    # Accessing .port can raise ValueError if the port is malformed.
    port = parts.port or (443 if scheme == "https" else None)
    origin = (scheme, host, port)
    if origin not in ALLOWED_ORIGINS:
        raise ValueError("URL is outside allowed origins")

    path = parts.path or "/"
    pairs = parse_qsl(parts.query, keep_blank_values=True)

    # Drop only fields reviewed for the specific path.
    noise = IGNORABLE_PARAMS_BY_PATH.get(path, set())
    if any(k in {"sig", "signature", "token", "sid"} for k, _ in pairs):
        # Do not normalize sensitive/signed queries with this simple policy.
        raise ValueError("Dedicated workflow required for signed/credential URLs")

    retained = [(k, v) for k, v in pairs if k not in noise]

    # When order semantics are unknown, preserve order and duplicates.
    if path in ORDER_INSENSITIVE_PATHS:
        retained = sorted(retained)

    return ("GET", origin, path, tuple(retained), role)


u1 = "https://staging.example.test/products?page=1&utm_source=ci"
u2 = "https://staging.example.test/products?utm_source=mail&page=1"
assert canonical_fetch_key(u1, "anonymous") == canonical_fetch_key(
    u2, "anonymous"
)
assert canonical_fetch_key(u1, "customer-a") != canonical_fetch_key(
    u1, "anonymous"
)
```

Important caveats:

- `IGNORABLE_PARAMS_BY_PATH` and `ORDER_INSENSITIVE_PATHS` must be **reviewed per route**. Never apply across an entire domain merely because one endpoint works properly.
- `parse_qsl` is an illustrative parser; it interprets encoding per URL form rules. **Never re-serialize a parsed key as the actual URL sent**, especially for signatures and special query encodings.
- `role` is merely a test context label, **not a credential**. When two users share the same role yet own different resources, BOLA tests still require distinguishing accounts and resources.
- `urlsplit`/`hostname` does not replace complete checks for **redirects, DNS, proxies, IP addresses, and network policies**. A real crawler must verify the network destination before sending requests and after every redirect.
- The example does not handle all SPA fragments, special encoded paths, retries, non-GET HTTP methods, or bodies. Use it strictly as a **discussion model for dedup keys**, not a production crawler implementation.

### 6.2. Testing Positive and Negative URL Pairs

A policy test suite must include both **"should merge"** and **"must not merge"**:

| URL Pair | Expectation Under Example Policy | Reason |
|---|---|---|
| `/products?page=1&utm_source=ci` and `/products?utm_source=mail&page=1` | **Merge** | `utm_source` reviewed as noise on `/products` |
| `/products?page=1` and `/products?page=2` | **Keep separate** | Pages may contain different products or entry points |
| `/products?sort=price` and `/products?sort=name` | **Keep separate** | Alters display order and handler branches |
| `/reports?tenant=A` and `/reports?tenant=B` | **Keep separate** | Different data/permission scope |
| `/orders/order-a` and `/orders/order-b` | **Keep separate** in fetch/tests; can share route pattern | Different resources; critical for BOLA |
| `/download?sig=...` with two different signatures | **Route to separate review** | Must not drop or normalize signatures |
| `/search?tag=a&tag=b` vs. `tag=b&tag=a` | **Keep separate by default** | Order and duplicates may carry meaning |

Having **unit tests** for the policy keeps configuration changes controlled. If a new rule sharply increases merged URL counts, compare against the endpoint inventory and security scenarios before accepting.

## 7. Recognizing Crawler Traps

A *crawl trap* is a link/state structure that causes a crawler to endlessly generate new items or loop unproductively, inflating load and runtime while obscuring important surfaces. Not every trap is malicious; many are legitimate application features.

| Trap Type | Example | Observable Signal | Limiting Measure |
|---|---|---|---|
| **Infinite calendar** | `/calendar?month=2027-01` incrementing forever | Each page generates a new month | Approved date range, page/depth budget |
| **Unbounded pagination** | `?page=1,2,3,...` | Empty page still has Next link | Cap page count and verify stop condition |
| **Combinatorial filters** | `?color=...&size=...&brand=...` | URL count grows as Cartesian product of choices | Pairwise/representative values by risk |
| **Free-text search** | `/search?q=...` | Each value produces a new URL | Fixed test query set; do not expand from infinite results |
| **URL-embedded session/token** | `?sid=random` | Every request generates a new value | Use test cookies/sessions; never log secrets; dedicated policy |
| **Timestamp/cache-buster** | `?_ts=...` | Same content while URL changes continuously | Drop from key only after review |
| **Redirect loop** | `/a → /b → /a` | Repeating redirect chain | Cap redirects and detect cycles |
| **Infinite dynamic path** | `/item/next/next/...` | Path depth grows steadily | Cap depth and route rules |
| **External domain links** | Staging points to payment/CDN | Frontier expands to external systems | Origin allowlist and post-redirect block |
| **Hash-router/SPA** | `/#/orders?page=...` | Multiple UI states | Manage state in browser crawler; do not treat fragments as new HTTP targets |

### 7.1. Combinatorial Trap Example

A page with **8 colors × 6 sizes × 10 brands × 20 pages** can generate:

\[
8 \times 6 \times 10 \times 20 = 9{,}600
\]

URL variants for a single route type alone, not counting parameter order and tracking values. You do not need to send 9,600 requests to understand SQL Injection, XSS, or authorization risks. Retain **boundary points, invalid values, security-meaningful combinations, and special results**, rather than traversing the entire Cartesian product.

### 7.2. Distinguishing Traps from Real Features

Pagination and calendars are legitimate features. If a crawler strips all `page` or `month` values, it may miss bugs appearing only on distant pages, month-based access permissions, or boundary conditions. Policy should state: **test a few representative variants and stop per budget**, rather than claiming "this parameter does not exist".

## 8. Detecting Traps via Metrics and Behavior

Several signals can be monitored mid-run without waiting for thousands of requests:

| Metric | Calculation / Observation | When Worth Investigating |
|---|---|---|
| **Raw-to-key ratio** | Raw URLs / unique dedup keys | Rises sharply: many variants or noisy parameters |
| **New-route rate** | New route patterns / recent requests | Heavy crawling yields almost no new routes |
| **Queue growth** | URLs added to frontier vs. URLs processed | Queue grows rapidly or unstably |
| **Repeated content** | Post-normalization content looks duplicated | Many distinct URLs return near-identical results |
| **Redirect/auth error rate** | Rate of `3xx`, `401`, `403` | Lost session, redirect loop, or wrong scope |
| **Rate limit/server errors** | `429`, `5xx`, and timeouts | Overload risk; throttle down or stop |
| **High-variation parameter** | One key has many rapidly changing values | Timestamp, session, cursor, or meaningful variant |
| **Increasing path depth** | Paths continuously adding segments | Path loop or abnormal navigation structure |

No single numerical threshold fits every application. For example, a large catalog can legitimately have many product pages, whereas a banking app has few endpoints requiring very deep testing. Choose **thresholds based on baseline, budget, and endpoint classification**, rather than enforcing a fixed ratio as a PASS/FAIL gate.

**Content similarity** is only a signal: responses containing different CSRF nonces, timestamps, random IDs, or synthetic personal data can yield different hashes despite identical structure. Conversely, two pages sharing an SPA HTML shell can load **different API data**, so identical hashes do not imply identical security surfaces.

## 9. Budgeting by Source and Priority

Instead of a single limit like "crawl up to 1 million URLs", combine multiple coordinated budgets:

- **Global request/time budget:** maximum requests, duration, and load for the whole run.
- **Per-origin/per-path budget:** one paginated route cannot consume the budget of other routes.
- **Depth and redirect limit:** cap depth and redirect hops.
- **Concurrency/rate limit:** avoid overloading services; honor `429` and overload signals.
- **Parameter variation budget:** cap distinct values tested for `page`, `month`, `sort`, `q`.
- **Role/session budget:** separate crawls for public, customer, and admin test accounts; never share credentials.
- **Coverage priority:** prioritize endpoints with sensitive data, role/tenant logic, state-changing actions, or critical inputs.

```mermaid
flowchart LR
    A["Frontier with many URLs"] --> B["Classify by route, role, parameters"]
    B --> C["Global run budget"]
    C --> D["Per-route / per-variant budget"]
    D --> E{"Security-relevant and quota left?"}
    E -- "Yes" --> F["Crawl within scope"]
    E -- "No" --> G["Record skipped / review"]
    F --> H["Record coverage and traps"]
    H --> B
```

### 9.1. Do Not Ignore State and HTTP Methods

A `GET /orders/{id}` endpoint may be read-only, yet legacy systems sometimes use GET to delete data. For `POST/PUT/DELETE` or forms, state-changing risks are even clearer. **Traditional crawlers are not inherently "read-only"**: even GET can have side effects in poorly designed apps, and tools may submit forms depending on configuration.

Before scanning, exclude destructive functions, real email/SMS sending, payments, or password changes; use isolated staging, synthetic data, and reset mechanisms. Never raise budgets merely to "achieve coverage" when unauthorized state changes are possible.

### 9.2. Purposeful Selection of Representative Values

| Parameter | Sample Values | Goal |
|---|---|---|
| `page` | 1, 2, known last page, out-of-bounds page | Detect pagination and boundary handling |
| `sort` | name, price, invalid value | Inspect allowlist and error responses |
| `status` | created, paid, cancelled, unknown | Cover business branches |
| `q` | synthetic keyword, empty string, valid long string | Validation and search responses |
| `tenant` | tenant-blue, tenant-red per test accounts | Test data boundaries via dedicated checks |
| `cursor` | Value issued by staging API in test session | Test stateful pagination; never guess real tokens |

Abnormal values must be tested strictly per policy and authorized environment. A discovery crawler need not emit attack payloads or infinite value permutations; injection/authorization testing is a separate phase with its own plan and bounds.

## 10. Sessions, Roles, and Permissions in Dedup Keys

**A single URL can return different results depending on session.** If a crawler marks `/orders` as "visited" while unauthenticated and reuses that key for a customer session, it can skip the real post-login order page.

```text
GET /orders  | anonymous   -> 302 /login
GET /orders  | customer-a  -> 200 A's list
GET /orders  | customer-b  -> 200 B's list
GET /orders  | admin-test  -> potentially different admin view
```

These runs **must not be merged into a single coverage item**. Proper practice:

1. Create separate contexts per tested role/tenant.
2. Verify valid session with an identity request before spidering.
3. Explicitly record lost sessions, login redirects, or denials—never count them as content coverage.
4. Never share session tokens across jobs or accounts.
5. For BOLA/IDOR, run **cross-owner tests** with account A and resource B; spiders cannot infer permissions solely from visible links.

Cookies, `Authorization`, and tokens **should not be used as display key strings in reports**. Replace them with test context labels like `customer-a/tenant-blue`; those labels represent test scope only, never credential values.

## 11. Redirect Traps, Signed URLs, and Out-of-Scope Sources

Situations that easily break deduplication or scope:

### 11.1. Redirect Loops and Host Changes

```text
GET /old          -> 302 /new
GET /new          -> 302 /old
GET /checkout     -> 302 https://payment.example.invalid/...
```

Crawlers must cap redirects, detect cycles, and **check the target host before following automatically**. Never send staging cookies/tokens to external hosts. If a payment URL is out of scope, record `OUT_OF_SCOPE_REDIRECT` and stop; do not expand testing authorization yourself.

### 11.2. Signed URLs

```text
/download?file=report-a&expires=...&sig=...
```

Changing order, encoding, `expires`, or `sig` can invalidate the signature. Signatures may grant **temporary access privileges**; saving raw URLs into reports is risky. Use fixtures/signed URLs **strictly for test environments**, with short lifetimes and dedicated evidence-extraction rules. Never merge signed URLs solely by `file` without understanding the authorization mechanism.

### 11.3. An Address in Documentation Does Not Imply Permission to Access

Even when a staging page returns an `href` to a third-party domain, internal address, or redirect URL, the crawler may only follow **within the approved scope**. Enforce at the URL level and, when required, at the network level after DNS resolution. This is an operational safety control, not just a performance optimization.

## 12. Hands-On with OWASP ZAP Spider

**OWASP ZAP** supports **Traditional Spider** for link/URL discovery plus browser/AJAX-based discovery depending on version. In ZAP, duplication and trap control involve **context, include/exclude, depth, spider limits, sessions, and seed URL scope**. Exact option names and capabilities vary by version; verify against the version you run.

### 12.1. Preparing Policies Before Running

| Control | Configuration / Task | Reason |
|---|---|---|
| **Target** | Only authorized `https://staging.example.test` | Avoid hitting production or third parties |
| **Include / exclude scope** | Include target routes; exclude logout, reset, delete/payment | Block unintended side effects |
| **Seed list** | `/`, `/products`, `/help`, and authenticated routes if permitted | Avoid missing unlinked areas |
| **Authentication context** | Synthetic accounts per role | Preserve separation between public and post-login coverage |
| **Spider limits** | Max depth, child URLs, duration, request/rate per policy | Prevent calendars/pagination/queries from overloading |
| **Query policy** | Which parameters to keep, drop, or review | Avoid losing critical surface |
| **Report security** | Mask URLs with tokens/cookies; restrict artifacts | Prevent leaking credentials and sensitive test data |
| **Stop conditions** | `429`, high `5xx`, redirect loops, lost session | Stop before causing negative impact |

When using regex exclusions, carefully check **host/path boundaries**. For example, excluding `/orders/delete` does not protect other side-effect routes; path exclusions supplement an **approved scope and safe staging setup**.

### 12.2. Example Running ZAP Baseline on Staging

The following command **illustrates** a baseline run in Docker using a non-real URL. The current directory must be writable for reports and the Docker host must be able to reach staging:

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py \
  -t https://staging.example.test \
  -m 2 \
  -r zap-baseline.html \
  -J zap-baseline.json
```

In ZAP Baseline, `-m 2` is an illustrative spider duration in minutes; verify its exact meaning for your script version. Baseline can use the traditional spider to collect URLs and **passive scan** responses. It **does not replace** authenticated API testing, AJAX spidering, or approved active scanning. Spider requests still risk side effects on non-standard GET endpoints.

This illustrative command **has no authentication context or path exclusions**; use only when **all reachable content from the seed is verified safe to spider**. For applications with dangerous paths, **configure contexts/exclusions beforehand or use an appropriate controlled workflow**, never running the raw command and hoping the crawler recognizes destructive functions itself.

**Do not assume ZAP automatically strips all noisy queries or handles signed URLs per your team's policy.** Inspect the actual config used, test on fixtures, review Sites/History, and verify skipped URLs. For fine-grained control, use scope, seeds, discovery inventories, and organization-managed utilities/scripts supported by your ZAP version.

### 12.3. Combining Traditional and AJAX Spiders When Needed

Traditional Spider primarily follows HTML links and responses. An **SPA** may generate paths only when JavaScript executes or users click. In that case, having few URLs is not necessarily over-deduplication—it may be **missing browser crawling**. Supplement with AJAX Spider / browser E2E and authorized OpenAPI/API collections, then cross-check by **method + route pattern + role**.

## 13. Cross-Checking with SAST to Reduce Missed Routes and Entry Points

**Semgrep** and **CodeQL** do not replace crawlers, yet they help DevSecOps teams inspect source code:

- Identify controllers/routers containing routes missed by the spider.
- Locate input binders such as `@RequestParam`, `@RequestBody`, or `req.query` to design representative value sets.
- Review code generating pagination links, cursors, redirects, and signed URLs to decide which parameters are noise vs. substantive.
- Spot anti-patterns that may cause side effects over GET or lack permission checks.
- Verify source–sink flows on discovered endpoints where DAST lacks internal logic visibility.

Spring controller example:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    @GetMapping
    List<OrderDto> list(@RequestParam(defaultValue = "1") int page) {
        return orderService.listVisibleOrders(page);
    }

    @GetMapping("/{id}")
    OrderDto detail(@PathVariable String id) {
        return orderService.getVisibleOrder(id);
    }
}
```

SAST can reveal `GET /api/orders` and `GET /api/orders/{id}`, whereas Traditional Spider may see only UI `/orders` or no APIs at all. That signals a need to **supplement the inventory/OpenAPI and integration tests**, not proof that the routes exist on staging (which still depends on build/config). Conversely, URLs generated by proxies or external services may not exist in the scanned repository.

### 13.1. Incorporating Findings into the Plan

| Source | Evidence | Appropriate Action |
|---|---|---|
| ZAP Spider | Observed URLs and responses | Record coverage, status, route pattern |
| OpenAPI / API inventory | Expected endpoints/methods | Compare untested routes |
| Semgrep | Pattern locations and sensitive APIs | Review code, build input-based test cases |
| CodeQL | Data/control flow paths if queries support | Review source–sink, conditions, and models |
| Integration tests | Behavior on staging build | Verify permissions, validation, and data state |
| AJAX/browser crawler | Post-JS URLs/actions | Supplement SPA surfaces missed by traditional spider |

Do not use SAST "no warnings" to claim complete URL crawling; do not use DAST "0 findings" to conclude source code is vulnerability-free.

## 14. Measuring Coverage and Deduplication Effectiveness

A useful report requires multiple denominators rather than a single "URLs scanned" count.

### 14.1. Illustrative Formulas

\[
\text{Dedup ratio} = 1 - \frac{\text{unique fetch keys}}{\text{raw URLs in frontier}}
\]

\[
\text{Route coverage} = \frac{\text{required routes tested per criteria}}{\text{total required routes in inventory}}
\]

\[
\text{Auth coverage}_{role} = \frac{\text{role-required routes tested with valid session}}{\text{total routes in role scope}}
\]

**Illustrative example:** the frontier receives 240 raw URLs, leaving 100 unique fetch keys after dedup policy:

\[
\text{Dedup ratio} = 1 - 100/240 \approx 58.3\%
\]

If the inventory lists 20 required GET routes and only 12 have valid request + response evidence on staging:

\[
\text{Route coverage} = 12/20 = 60\%
\]

**58.3%** measures duplication reduction under the **chosen key policy**, without proving the policy itself is right or wrong. **60%** is route coverage against the defined inventory, **not 60% of vulnerabilities found or 60% security**.

### 14.2. Distinguish Discovery Statuses

| Status | Meaning | Counts Toward Functional Coverage? |
|---|---|---|
| `FETCHED_2XX_HTML` | Received expected document | Possibly, if test conditions match |
| `REDIRECT_LOGIN` | Did not reach authenticated area | Not for post-login coverage |
| `UNAUTHORIZED_401_403` | Denied in current context | Evidence of denial, not content coverage |
| `SKIPPED_DUPLICATE` | Merged into representative key | Inherits coverage only if equivalence policy was verified |
| `SKIPPED_OUT_OF_SCOPE` | Not authorized for testing | Excluded from approved-scope denominator |
| `SKIPPED_TRAP_BUDGET` | Stopped due to trap or limit | **Uncovered**; document trade-off |
| `FETCH_ERROR` | DNS/TLS/timeout/`5xx` error | `BLOCKED/INCOMPLETE` per policy |
| `NEEDS_MANUAL_REVIEW` | Query/signed URL cannot be safely merged | Do not auto-count as PASS |

These labels are **illustrative internal conventions**, not default ZAP status codes.

## 15. Handling False Positives and False Negatives from Dedup Policies

### 15.1. False Positive: Different URLs Without New Surface

The crawler discovers hundreds of links differing only by `utm_source`. Once proven on `/products` that it is purely tracking metadata with no server impact, they can be **duplicates for fetching**. Record: route, exclusion rationale, verification method, and policy version. No need to test every tracking value as a separate test case.

### 15.2. False Negative: Merging Away Security-Relevant Variants

If a policy strips all `tenant`, `role`, or `status` parameters, the scanner may **skip** critical authorization or business-state branches. For instance, `/reports?tenant=blue` and `/reports?tenant=red` differ by one parameter yet represent **two trust boundaries to verify**. Merging them merely for "same path" defeats the purpose.

### 15.3. Same Key Yet Different Content Due to Session

An `anonymous` session receives a login redirect, while `customer-a` receives the order page. If the dedup key omits **test context/role**, results may be falsely recorded as covered. Simply switching role context does not guarantee full BOLA coverage; **test two users and two resources**.

### 15.4. Inability to Reproduce Does Not Close an Alert

If ZAP fails to find a route present in code or the inventory, the cause could be scope, session, seeds, JavaScript, budget, or environment—do not call the route "non-existent". Classify as `NEEDS_REVIEW/BLOCKED` with missing preconditions, add suitable tests, and re-evaluate.

## 16. Integrating Crawler Policies into CI/CD

A pipeline can structure steps to **detect coverage gaps without driving tools into traps**:

```mermaid
flowchart TD
    A["Commit / pull request"] --> B["SAST Semgrep/CodeQL + tests"]
    B --> C["Build and deploy staging with synthetic data"]
    C --> D["Verify origin, scope, auth, budgets"]
    D --> E["Planned ZAP Traditional Spider / browser tests"]
    E --> F["Dedup & trap metrics + redacted request log"]
    F --> G["Reconcile route + method + role inventory"]
    G --> H{"Mandatory coverage met?"}
    H -- "No" --> I["Review skip reasons, add seeds/API/E2E tests"]
    I --> E
    H -- "Yes" --> J["DAST/passive checks and targeted security tests"]
    J --> K["Triage findings and evidence"]
    K --> L["Security release decision"]
```

| Stage | Check Criteria | If Not Met |
|---|---|---|
| **Preflight** | Valid staging origin, excluded paths, sessions, and reset fixtures ready | **BLOCKED**: do not send requests |
| **Discovery** | Completed within budget, stayed in scope, zero side effects | Stop, log reason, mark **INCOMPLETE** |
| **Dedup validation** | "Should merge / must not merge" URL pair tests pass | Block policy changes that drop critical routes |
| **Coverage** | Mandatory routes/methods/roles have valid evidence | Add crawler/browser/API tests; never auto-PASS |
| **Security verification** | Selected authz, validation, injection cases run with test data | Triage and fix verified flaws |
| **Release gate** | Zero blocking flaws; gaps addressed/accepted per policy | **FAIL/NEEDS_REVIEW/BLOCKED** with owner and deadline |

### 16.1. Avoiding "False Green Pipelines"

Ensure jobs do not report success simply because ZAP exited zero or wrote an HTML report. If authentication fails to reach logged-in areas, if the crawler visits only 5 URLs due to overly narrow scope, or if it times out before mandatory routes, record **insufficient coverage**. A `0 alerts` run does not prove `0 vulnerabilities`.

### 16.2. Storing Evidence Without Leaking Data

Store `commit SHA`, build/image digest, ZAP version, dedup policy version, seed URLs, allowed/excluded paths, budgets, role labels, sanitized route/HTTP status lists, dropped parameter names and reasons, inventory-based coverage, and job status. **Never store raw signed URLs, session cookies, Authorization headers, tokens, or real personal data** in general CI artifacts.

When granting an exception for an uncovered route, document **owner, rationale, compensating controls, scope, and expiration date**. Never use open-ended exceptions to hide crawler traps or sensitive URLs.

## 17. Hands-On Exercise: Designing Dedup Keys and a Crawl Plan

A team runs Traditional Spider on staging and receives these URLs:

```text
A. /products?page=1&utm_source=ci
B. /products?utm_source=mail&page=1
C. /products?page=2
D. /products?page=2&sort=price
E. /products?page=2&sort=name
F. /calendar?month=2027-01
G. /calendar?month=2027-02
H. /calendar?month=2035-10
I. /orders/order-a
J. /orders/order-b
K. /download?file=report-a&expires=...&sig=...
L. /search?tag=red&tag=blue
M. /search?tag=blue&tag=red
```

Additional facts:

- On `/products`, `utm_source` is verified as analytics-only; query order does not affect results. Other parameters have no exclusion policy.
- `/calendar` generates unbounded previous/next month links.
- `order-a` belongs to `customer-a` and `order-b` belongs to `customer-b`.
- `/download` is a short-lived signed URL; `sig` must neither be logged nor modified.
- `/search`'s backend handling of duplicate `tag` parameters is unverified.

### 17.1. Tasks

1. Select which URLs can be **merged at the fetch-key level** given current evidence, and why.
2. Identify pairs that **must not be merged** due to meaningful or unclarified parameter semantics.
3. Propose specific limits for `/calendar` yielding representative coverage without infinite crawling.
4. Explain why `I` and `J` must stay separate when testing authorization, even though they share `/orders/{id}`.
5. Propose how to handle `K` without logging signatures or corrupting the URL.
6. Specify when `L` and `M` may be merged, and what to do while semantics are unknown.
7. Write at least three CI acceptance criteria in **Given–When–Then** format or a PASS/FAIL/BLOCKED table.

### 17.2. Suggested Solutions

- **A/B:** can merge under the **`/products`-only policy**; retain an original URL as the representative fetch request rather than reconstructing URLs from the key.
- **C/D/E:** preserve meaningful `page` and `sort` values; representative sampling can save budget, yet **untested branches must be documented**.
- **F/G/H:** do not crawl every month; test the current month per test fixtures, an adjacent month, and one approved boundary case, then stop per budget. Never assume unsampled months are meaningless.
- **I/J:** distinct resources/owners; both owner and cross-owner tests are mandatory for authorization policy.
- **K:** route through the staging signed-URL workflow, preserve signature intact when sending requests, **do not store raw queries**; never create rules dropping `expires`/`sig`.
- **L/M:** keep separate by default until evidence proves the backend treats repeated parameter order identically; this can also be an appropriate HTTP parameter pollution test case.

Example acceptance criteria:

```gherkin
Feature: URL control in staging discovery

  Scenario: Correctly merge approved tracking parameters
    Given route /products has a policy excluding utm_source from fetch keys
    When the crawler receives URL A and URL B
    Then they share the same fetch key
    And the report records both source URLs in sanitized form

  Scenario: Preserve boundaries between two owners
    Given order-a belongs to customer-a and order-b belongs to customer-b
    When generating the test plan for GET /orders/{id}
    Then separate owner and cross-owner cases exist
    And a single representative URL is not substituted for both checks

  Scenario: Calendar trap exceeds budget
    Given calendar continuously generates next-month links
    When the variant count exceeds the approved limit
    Then the crawler stops per policy
    And logs reason SKIPPED_TRAP_BUDGET
    And untested portions are never counted as PASS
```

## 18. Practical Checklist

- [ ] Defined **origin/path/method/role** scope and authorized staging environment.
- [ ] Built endpoint inventory distinguishing raw URLs, fetch keys, route patterns, and test cases.
- [ ] Normalization policy **does not** blindly lowercase paths, strip queries, or double-decode.
- [ ] Parameters classified per route: business, pagination, tracking, token, signature, variant.
- [ ] Duplicate parameters are not reordered or merged when backend semantics are unknown.
- [ ] Signed URLs and credentials in queries are excluded from public logs/reports.
- [ ] Sessions, roles, and tenants are separated in discovery plans and authorization tests.
- [ ] Request/time/depth/redirect caps, per-route budgets, and variation budgets are enforced.
- [ ] Crawl traps detected: calendars, search, pagination, faceted filters, sessions, redirect loops.
- [ ] Out-of-scope URLs blocked pre-request and post-redirect; credentials never leaked across hosts.
- [ ] Checked for GET endpoints with side effects and state-changing forms.
- [ ] Positive/negative unit tests exist for dedup rules, especially on sensitive routes.
- [ ] ZAP Spider configured with right context and dangerous-area exclusions; baseline not confused with active scan.
- [ ] Missing endpoints supplemented with OpenAPI, browser crawlers, or API tests where appropriate.
- [ ] Report provides coverage by **method + route pattern + role** and reasons for all gaps.
- [ ] CI reports meaningful `PASS/FAIL/BLOCKED/NEEDS_REVIEW` with redacted artifacts.

## 19. Summary

**Controlling URL duplication, dynamic parameters, and crawler traps** is a balancing act between **attack surface coverage** and **testing safety and cost**. An effective crawler knows not only when to stop before infinite calendars or thousands of tracking URLs, but also **never to collapse URLs differing in authorization, data, business parameters, or signatures**.

In **DEVSECOPS_SAST_DAST**, operate ZAP Spider under governed scope, sessions, and budgets; normalize and deduplicate based on **per-endpoint semantics**; reconcile results against route inventories alongside **Semgrep/CodeQL**; and design DAST/API tests around critical security boundaries. Trustworthy CI/CD outputs explicitly state **what was visited, what was merged, what was skipped, why, and what risks still need verification**—never equating low URL counts or an alert-free report with a secure application.

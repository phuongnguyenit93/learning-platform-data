# Handling Pagination, Localization, and Infinite Data Generation

An e-commerce system may have 30 endpoint types yet generate millions of URLs when combining `page=...`, `sort=...`, `lang=...`, date filters, search terms, and individual product IDs. If a DAST scanner attempts to visit **every URL**, it can run indefinitely, overload the environment, spend hours on structurally identical pages, and still miss critical authorization functionality. Conversely, if the crawler over-normalizes, it may treat two URLs with genuinely different security policies as identical and **miss a vulnerability**.

This lesson belongs to the **Attack Surface Discovery** chapter of the **DEVSECOPS_SAST_DAST** module. The focus is on designing discovery strategies for **pagination, multi-language localization, and infinitely generated data** during dynamic testing (DAST), while combining results with static analysis (SAST) via **Semgrep, CodeQL** and running **OWASP ZAP** in a controlled CI/CD workflow.

**Learning objectives:**

- Distinguish offset/page pagination, cursor/keyset pagination, infinite scroll, and connection/stream-based paginated APIs.
- Identify sources of state-space explosion: dynamic IDs, locales, sort/filters, dates, cache busters, search terms, and infinite links.
- Build a **representative discovery** strategy driven by risk, route templates, business journeys, and authorization boundaries rather than traversing every record.
- Define **budgets and stop conditions** for crawlers, protecting test applications from loops, duplicate requests, and non-progress states.
- Ensure security-meaningful localization variants are tested without uselessly multiplying scan runs.
- Write bounded Playwright pagination scripts, route results into ZAP, and measure coverage reliably for CI/CD.

> **Important boundary:** crawl only systems authorized for testing, preferring **isolated staging and synthetic data**. The examples below describe strategy and measurement, not an invitation to scan public websites outside scope. Even `GET` requests can cause side effects if an application is poorly designed; verify behavior before increasing load.

## 1. Why "Every URL" Does Not Equal "Every Attack Surface"

The surface an application must protect is not identical to the set of URLs it can generate. For example:

```text
/orders?page=1&size=20
/orders?page=2&size=20
/orders?page=999999&size=20
/orders?sort=createdAt&direction=asc
/orders?sort=createdAt&direction=desc
/vi/orders?page=1
/en/orders?page=1
/orders/1001
/orders/1002
/orders/1003
```

Behind these URLs there may only be two **functional groups**: listing orders and viewing order details. Yet the number of records, offsets, and locales is practically unbounded. At the same time, certain variants still carry **distinct security meanings**: `/orders/1001` belongs to user A, `/orders/1002` belongs to user B; or `/admin/orders` and `/orders` have different permissions.

Instead of treating URLs as the sole unit, model the attack surface as:

`AttackSurface = (route template, HTTP method, auth role, resource relationship, business state, parameter class, locale behavior)`

For example, `GET /orders/1001` and `GET /orders/1002` belong to the **same route template** `GET /orders/{id}`, yet require **two separate authorization tests** if one order belongs to another user. Normalization reduces redundant crawling; it **must not discard variants needed to verify permissions or input handling**.

### Distinguishing Coverage Layers

| Coverage Layer | Measurement Unit | Example |
|---|---|---|
| Route/API | Method + route template | `GET /api/orders/{id}` |
| Parameters | Parameter types and boundary points | `page=1`, `page=0`, `size=max`, malformed cursor |
| Business state | Resource/conditions | `PENDING` and `CANCELED` orders |
| Identity and permissions | Role/owner/tenant | Buyer A reads A's order; buyer B is denied reading A's order |
| User interface | UI states + actions | History tab, status filter, role-based menu |
| Localization | Route/content variants affecting behavior | `/vi/orders` and `/en/orders` |
| Security scenarios | Behavior to verify | No data leak past last page or upon ID swap |

A crawler collecting 10,000 URLs does not necessarily achieve better coverage than a crawler with 100 URLs **accurately representing permission boundaries and data consumption points**.

## 2. Pagination Patterns to Recognize

### 2.1. Page-Number or Offset Pagination

Common across web and APIs:

```http
GET /api/orders?page=1&size=20
GET /api/orders?offset=20&limit=20
```

You may encounter 0-based or 1-based `page`, 0-based `offset`, `limit` as max elements, and `sort` specifying ordering. Never assume the starting index before reading the API contract or inspecting real UI requests.

Security-valuable test cases: first page; next page; last page; past-last page; `page=0`, negative, overly large; `size` exceeding limit; sorting by disallowed fields; lists containing records from another tenant. There is **no need** to traverse 1 through 100,000 when pages repeat the same logic and policy.

Bugs to watch out for:

- Server **fails to cap `size`**, causing memory/CPU exhaustion.
- Overly large `offset` slows queries or triggers errors; logs may leak sensitive info.
- Paginating before authorization filtering in the wrong order, causing **record-count leaks** or exposing cross-tenant data.
- A page allowing `sort` to be interpolated as raw SQL syntax without validation.
- Continuously changing data causing offset pagination to duplicate or skip records; unstable page counts do not automatically mean the crawler failed.

### 2.2. Cursor/Keyset Pagination

The API returns a token representing the next position, commonly named `nextCursor`, `after`, or `pageToken`:

```json
{
  "items": [{"id": "test-101"}, {"id": "test-102"}],
  "pageInfo": {
    "hasNextPage": true,
    "endCursor": "opaque-cursor-from-server"
  }
}
```

The browser passes the server-returned cursor:

```http
GET /api/orders?limit=20&after=opaque-cursor-from-server
```

**A cursor is part of the protocol, not a page index.** It may be opaque, encode sort keys, or be a signed token. Never compute the next cursor by incrementing a number, and never log raw cursors if they might disclose IDs/state or carry sensitive info.

To avoid loops:

1. Cap **step counts** per endpoint group.
2. Store cursor fingerprints or hashes in test memory (never emit sensitive values into reports).
3. If the server returns the same cursor or a repeating cursor sequence, stop and report **non-progress**.
4. Check `hasNextPage=false` or cursor absence per the API contract to terminate cleanly.
5. Watch for `items.length=0` combined with `hasNextPage=true`: this may indicate an API bug or filtered records; do not loop indefinitely.

**Cursor-specific security:** A cursor must never be treated as proof of access permission. If user B supplies A's cursor, the server must still enforce authorization/tenant filtering. Some APIs issue time-limited position cursors; tests must distinguish expired cursors from denied permissions.

### 2.3. Infinite Scroll, "Load More" Buttons, and Lazy Loading

SPAs can load additional data upon scrolling to the bottom without changing the URL:

- Scroll/IntersectionObserver events call `GET /api/items?cursor=...`.
- A "Load more" button triggers the next request.
- Virtualized lists only render visible items in the DOM.
- Hidden tabs load data only after user clicks.

If a crawler inspects only the initial DOM, it misses lazy-loaded endpoints and records. If it endlessly scrolls to the end, news feeds, logs, calendars, activity feeds, or search results **may never terminate**.

Approach: scroll/click **with hard bounds and checkpoints**, monitoring **new endpoint counts, new item types, and cursor changes**, stopping once priority coverage is achieved or no new states appear. Never rely solely on page height growth, as infinite scroll and virtualized lists can reuse DOM nodes.

### 2.4. GraphQL Connections and Streams

GraphQL typically multiplexes many operations over one `POST /graphql` URL. A connection model may return `edges`, `pageInfo.hasNextPage`, and `endCursor`. Therefore, **never count one GraphQL URL as a single operation**. Record operation names and key fields/relationships while avoiding storing variables with sensitive data.

For WebSockets/Server-Sent Events, data can flow continuously. That is not finite pagination; cap observation duration, message count, or event types, and evaluate using protocol-aware tools. Never force a browser spider to wait until a stream "ends".

## 3. How Localization Creates Multiple Entry Points

Internationalized (i18n/l10n) applications may accept locale via several channels:

| Locale Selection Mechanism | Example | Impact on Discovery |
|---|---|---|
| Path prefix | `/vi/orders`, `/en/orders` | Can generate distinct URLs for the same feature |
| Subdomain/domain | `vi.example.test`, `en.example.test` | Separate hosts/origins; require separate scope and test approval |
| Query parameter | `/orders?lang=vi` | Multiplies query combinations; may switch templates, responses, or backends |
| Header | `Accept-Language: vi-VN` | Same URL yet different content/state |
| Cookie/session/user profile | `locale=vi` or account preference | Same URL yet different users see different UIs |
| Client-side i18n | JS dictionaries, localized route maps | Can alter selectors, internal URLs, and lazy-load behavior |

**Two similar-looking pages do not imply identical security configurations.** One locale may hit legacy routes/controllers, different templates, different translation bundle versions, or improper output encoding. Conversely, when all locales share the same API endpoints and only swap UI strings, scanning every page × language × page-number × filter combination rarely adds proportional value.

### i18n Risks Worth Including in Scope

1. **Context-aware encoding/escaping:** Translations contain rich text/HTML; one locale renders via `innerHTML` or fails to encode templates properly.
2. **Locale control parameters:** Unallowlisted `lang` values affecting file read paths, template names, or resource URLs.
3. **Different routes and permissions:** `/en/admin` having different middleware than `/vi/admin`, or localized routes hitting older API versions.
4. **Header/cookie caching:** Locale-dependent responses with improper cache keys/`Vary` headers, risking cross-identity or cross-language data leaks in misconfigured deployments.
5. **Redirects and fallbacks:** Invalid locales triggering unexpected redirects, open redirects via language selectors, or redirect loops.
6. **Sensitive details in messages:** One language using verbose error strings exposing stack traces, internal IDs, or oracle differences.
7. **Unicode and canonicalization:** Non-ASCII characters, Unicode normalization, repeated URL encoding/decoding, and query ordering interpreted differently between gateway and backend.

Do not assume every locale difference is a vulnerability. Compare **actual outputs, authorization policies, and sensitive data** against expected behavior.

## 4. Three Causes of Crawl Space Explosion

### Finite Yet Combinatorially Huge

Suppose one screen has:

- 4 locales, 6 roles or account states.
- 20 filter options, 5 sort modes, 100 pages.
- 1,000 records with detail links.

Just `4 × 6 × 20 × 5 × 100` equals **1,200,000 list states**, not counting individual records, modals, and mutating data. Most states exercise identical code paths. DAST requires **risk-based representative selection** rather than enumerating every combination.

### Unbounded or Practically Infinite Values

Values like `q=...`, date ranges, timestamps, cursors, object IDs, free-form sort fields, search results, calendar months/days, or `page` numbers can generate endless URLs even when the app has only a handful of route templates. A "follow every next" crawler will fall into a crawler trap.

### State Mutating During Discovery

Product/order lists evolve over time; polling, live notifications, cache busters, or rotating access tokens cause requests to look continuously different. If the crawler treats each new timestamp or cursor query as a new endpoint, reported coverage climbs endlessly **without exercising new security behaviors**.

Common trap examples:

```text
/reports?page=1
/reports?page=2
/reports?page=3
...
/events?since=2026-01-01T00:00:00
/events?since=2026-01-01T00:00:01
...
/search?q=a
/search?q=aa
/search?q=aaa
...
/calendar/2026/12
/calendar/2027/01
/calendar/2027/02
...
/api/items?cursor=<new-opaque-token>
```

Crawlers must distinguish **reaching a genuinely new state** from **merely seeing a new value on the same route**.

## 5. Safe Route Templating and Canonicalization

**Canonicalization for crawl coordination** collapses structurally identical requests into a grouping key. It must never replace input-value testing or authorization testing.

Examples:

| URL or Request | Suggested Grouping Key | What Must Still Be Retained for Testing |
|---|---|---|
| `GET /api/orders?page=1` | `GET /api/orders?page={page}` | First, last, and out-of-bounds pages |
| `GET /api/orders?page=2` | Same as above | Verify page progression works without looping |
| `GET /api/orders/1001` | `GET /api/orders/{id}` | Owner/tenant of 1001 |
| `GET /api/orders/1002` | Same as above | Owner/tenant of 1002 |
| `GET /vi/products` | `GET /{locale}/products` | Compare locales and route policies |
| `GET /en/products` | Same as above | Check escaping, redirects, fallbacks |
| `GET /search?q=coffee` | `GET /search?q={search-term}` | One normal string + selected boundary cases |
| `POST /graphql`, operation `Orders` | `POST /graphql#Orders` | Operation name and field-level permissions |
| `POST /graphql`, operation `AdminExport` | `POST /graphql#AdminExport` | Different permissions; never merge with `Orders` |

**Never blindly strip all query parameters.** Parameters like `tenantId`, `ownerId`, `role`, `path`, `redirect`, `template`, `includeSensitive`, or GraphQL field selections can alter security decisions. Treating them as "noise" and dropping them across both crawling and testing can hide the exact vulnerable path.

### Separate Two Goals: Crawl Dedup vs. Security Testing

- **Crawl dedup key** prevents opening the same structure thousands of times. It can collapse `id`, `page`, or locale values into templates to save budget.
- **Security test cases** deliberately select representative and boundary values. Swapping IDs is a crucial authorization test; varying `lang` can uncover path traversal, cache issues, or encoding differences.
- **Evidence keys** must distinguish tests across roles/tenants/states so an ALLOW is never merged with a DENY.

A sensible discovery key may combine `method + routeTemplate + parameterShape + role + localeClass + UIStateClass`. Never rely on `pathname` alone to assume requests are equivalent.

### Which Values Should Be Normalized?

Grouping must reflect the API spec and observed behavior:

1. Normalize UUID/numeric IDs **only at resource ID positions**; do not replace every number in a path (e.g., `/v2` versions, status codes, or quantities may carry semantics).
2. Classify `page`/`offset`/`cursor` into a **pagination parameter class**, while keeping boundary/stop checks for security tests.
3. Retain filter names and meaningful value classes: `PENDING` differs from `CANCELED`; `includeDeleted=true` may change permissions.
4. For `lang`/locale, group shared code paths after verification while still sampling risky variants.
5. Strip/group cache busters like `_ts` or tracking parameters **only after confirming they do not affect handlers/security**.
6. Normalize parameter order in keys only when the server treats them identically; never drop duplicate query keys automatically, because `?role=user&role=admin` may be parsed differently by proxies and frameworks.

**Common pitfall:** Unicode normalization, path casing, trailing slashes, URL decoding, and redirects may differ between gateways and backends. A dedup key does not prove two requests behave identically.

## 6. Setting Discovery Budgets and Stop Conditions

A reliable crawler needs **session-wide budgets** as well as **per-route/state-group budgets**. All limits below are **learning examples**, not universal defaults.

| Budget | Starting Example | Reason |
|---|---|---|
| Total session duration | 10–20 minutes on staging | Prevent unbounded runs |
| Total requests | 500–2,000 authorized requests | Control load and log volume |
| Rate/concurrency | Start low, scale per SLO and test approval | Avoid disrupting the service |
| Pages per route + role | First page, a few middle/next pages, last page if determinable | Avoid traversing thousands of equivalent pages |
| Cursor steps | Max 3–5 steps or early stop by state | Avoid infinite token chains |
| Deeply tested locales | 1 baseline locale + risk-selected others | Avoid multiplying the entire suite by language count |
| Sample records | Owner, another user, another tenant, key states | Still verifies authorization boundaries |
| Scroll/load-more rounds | 2–4 rounds while observing deltas | Avoid infinite scroll traps |
| Non-progress rounds | Stop after consecutive steps yield no new route/state/operation | Focus on coverage rather than URL count |
| Error retries | Limited count with backoff on `429`/`503` | Prevent load amplification |

Do not treat examples like 500 requests or 5 pages as a "standard". Real environments require thresholds calibrated to **scale, operational policy, rate limits, endpoint characteristics, and risk**; scanners must honor approved limits.

### Positive Stop Conditions

Stop exploring a branch when:

- The API returns `hasNext=false` or no `rel=next` link per contract.
- The "Next" button is disabled and no other valid data-loading trigger exists.
- A cursor repeats or the server returns identical content/next pointers abnormally.
- Consecutive steps uncover no new **route template/API operation/UI state**.
- Request/time/scroll budgets for that endpoint group are reached.
- `429 Too Many Requests` or system errors appear; throttle down/stop and report status.
- The crawler is about to follow an out-of-scope link or encounter an unauthorized write action.
- The session expires and cannot be recovered via valid test mechanisms.
- Test fixtures are exhausted or unexpectedly mutated.

**Stopping due to achieving coverage** differs from **stopping due to failure**. If an API only returns `401` because login failed, never report "scanned 5 pages with zero vulnerabilities". Reporting systems must distinguish `COMPLETED`, `PARTIAL`, `BLOCKED_BY_AUTH`, `RATE_LIMITED`, `OUT_OF_SCOPE`, and `FAILED` per team conventions.

## 7. Risk-Based Representative Variant Selection Workflow

A testing strategy can apply a **layered matrix**:

### Tier A — Functional Coverage First

Inventory routes/APIs from trusted sources: business menus, OpenAPI/GraphQL specs, discovered pages, router configs, and API inventories. Ensure every critical group has at least **one valid case** reaching the corresponding handler/operation.

### Tier B — Authorization Boundary Coverage

For each sensitive resource group, pick data for **same owner**, **different owner same tenant**, **different tenant**, different roles, and non-existent resources. For example, `GET /api/orders/{id}` needs only a handful of purposeful IDs to evaluate BOLA, not 10,000 IDs.

### Tier C — Pagination and Filter Boundaries

Test the first page, last page (when known), out-of-bounds pages, `size` above limit, malformed/expired cursors, distinct sort orders, and filters capable of altering permissions or performance. When an API hides total count, do not increment offsets endlessly to find the last page; use small test fixtures or rely on `hasNext`/next links.

### Tier D — Locale Variants

Select a baseline locale for common security checks plus locales with **significant differences**: separate routes, scripts handling non-ASCII characters, translated HTML, right-to-left layouts, fallback paths, or distinct backend services. Verify at least auth/authorization and cache consistency when locales change.

### Tier E — Infinite Data Generators

Exercise infinite scroll, calendars, search, and event streams under hard budgets and non-progress detection. Focus on verifying whether **a path reaches new logic** rather than merely generating more records on the same handler.

### Example Test Matrix

| Group | Representative Cases | What We Want to Prove |
|---|---|---|
| `GET /api/orders` | `page=1` and `page=2`, buyer A | "Next" button/response produces valid subsequent page |
| `GET /api/orders` | Overly large `page`, `size` over max | Server enforces limits, handles errors cleanly, leaks no data |
| `GET /api/orders` | Sort by allowed vs. disallowed fields | No arbitrary query interpolation; input validated |
| `GET /api/orders/{id}` | A views A's order; B views A's order | ALLOW/DENY matches permissions |
| `GET /api/orders` | Admin T1 querying tenant T2 | No data or total count leakage across tenants |
| `GET /{locale}/orders` | `vi`, `en`, unsupported locale | Consistent routing/auth/fallbacks |
| Cursor API | Valid, repeated, expired/invalid, cross-role cursors | No loops, no data exposure through cursors |
| Infinite scroll | 3 scroll rounds with synthetic data | New routes/APIs recorded, stops within budget |
| GraphQL connection | `Orders` with `first/after`, `AdminExport` separately | Do not collapse operations sharing a URL |

## 8. Hands-On with ZAP: Avoiding Spider Traps While Preserving Coverage

**OWASP ZAP** can discover via Traditional Spider, browser-based spiders (named AJAX Spider/Client Spider depending on version or add-on), and API definition import. For pagination and localization, the challenge is **controlling discovery direction** and **evaluating outcomes**, rather than simply increasing crawl duration.

### Step 1 — Confirm Scope and Seeds

- Create a context containing only authorized staging hosts/origins, test accounts, and fixture data.
- Configure seeds prioritizing routes with new logic: lists, details, search, export, profile, admin.
- Separate roles or clearly track which session generated each request; avoid using one session and inferring coverage across all privileges.
- Exclude logout, delete, payment, side-effect form submits, and out-of-scope origins.
- Configure duration, depth, and crawl limits per tool/version features; if the scanner lacks a specific budget type, enforce it via an **authorized orchestration script** or wrapper rather than pretending the tool supports it.

### Step 2 — Isolate Traps

Monitor `History/Sites` and group requests:

- `/calendar/YYYY/MM` incrementing months endlessly;
- unbounded `page=N`;
- `?t=timestamp` changing every request;
- `?q=...` self-generating numerous keywords;
- `/items/{id}` hitting the same handler across thousands of records;
- locale-switcher links flipping back and forth or redirect loops.

Tune exclusions/parameter handling and seeds: **stop scanning infinite values** that introduce no new functionality, while preserving dedicated tests for security-relevant values. Never exclude all of `/api/orders` simply because it has many pages; doing so drops a critical handler.

### Step 3 — Combine Browser-Guided Crawling

An SPA may have no `next` links in HTML; "Load more" buttons are JS-driven or triggered on scroll. Use scripted browser automation to step through a few rounds, routing in-scope requests/responses through ZAP proxy. Verify actual captured traffic; if ZAP records nothing while the browser loads pages, inspect proxy config, TLS, API subdomains, and service workers.

### Step 4 — Evaluate and Scan per Policy

From normalized routes/templates, choose targeted security scenarios rather than active-scanning every generated URL. **Passive scan** analyzes captured traffic; **active scan** sends extra probe requests, risks side effects, and requires separate authorization and load/target limits. For multi-role APIs, run independent ALLOW/DENY checks per owner/tenant; spiders cannot prove authorization merely by viewing pages.

### Step 5 — Document Limitations

Reports should include: discovered routes/APIs; chosen query/cursor/locale variants; budget consumed; stop points; ratio of critical routes traversed; uncovered areas and reasons. A scan terminating on timeout after visiting 1 of 20 routes must be recorded as **PARTIAL**, not "zero vulnerabilities".

## 9. Playwright Example: Bounded Pagination Navigation

Suppose the staging SPA displays order lists across `vi` and `en` locales with a "Next page" button. The TypeScript example below illustrates **capping step count**, observing **emitted API routes**, avoiding write actions, and verifying progress on every step.

**Assumptions:** The test runner already holds a buyer test account session in a secure browser context; staging data has at least two list pages. Accessible labels and paths must be adapted to the real UI. Never run this script against production.

```typescript
// tests/security/discover-pagination.spec.ts
import { test, expect } from '@playwright/test';

const MAX_PAGES_PER_LOCALE = 4;
const LOCALES = ['vi', 'en'];

test('bounded read-only list crawl', async ({ page }) => {
  const baseUrl = process.env.DAST_BASE_URL;
  if (!baseUrl) throw new Error('Missing staging URL');

  const allowedOrigin = new URL(baseUrl).origin;
  const apiTemplates = new Set<string>();
  let apiRequests = 0;
  const MAX_API_REQUESTS = 80;

  page.on('request', request => {
    const parsed = new URL(request.url());
    if (parsed.origin !== allowedOrigin) return;
    if (!parsed.pathname.startsWith('/api/')) return;
    apiRequests += 1;

    // Record only method + pathname; do not collect tokens, queries, or bodies.
    // In real environments sanitize IDs/PII that may appear in paths.
    apiTemplates.add(request.method() + ' ' + parsed.pathname);
  });

  for (const locale of LOCALES) {
    // Verify the localized path stays within the allowed origin.
    const target = new URL('/' + locale + '/orders', baseUrl);
    if (target.origin !== allowedOrigin) {
      throw new Error('URL out of scope');
    }

    await page.goto(target.toString(), { waitUntil: 'domcontentloaded' });
    await expect(page.getByRole('heading', { name: /đơn hàng|orders/i }))
      .toBeVisible();

    let previousMarker = '';
    let reachedEnd = false;

    for (let pageNumber = 1; pageNumber <= MAX_PAGES_PER_LOCALE; pageNumber++) {
      if (apiRequests > MAX_API_REQUESTS) {
        throw new Error('API request budget exceeded');
      }

      // Marker based on the ID of the first row in the test dataset.
      // In real UIs, use a stable data-testid/response marker.
      const marker = await page.locator('[data-testid="first-order-id"]')
        .textContent();

      if (!marker) throw new Error('Missing fixture or empty list');
      if (pageNumber > 1 && marker === previousMarker) {
        throw new Error('Page did not advance; stopping to avoid loop');
      }
      previousMarker = marker;

      // Next button is permitted because it only navigates the list.
      const next = page.getByRole('button', {
        name: /trang tiếp|next page/i
      });

      if (!(await next.isVisible()) || !(await next.isEnabled())) {
        reachedEnd = true;
        break;
      }

      // If budget is reached, stop without clicking again.
      if (pageNumber === MAX_PAGES_PER_LOCALE) break;

      await next.click();
      await expect(page.locator('[data-testid="first-order-id"]'))
        .not.toHaveText(marker);
    }

    console.log('Locale', locale, 'reachedEnd:', reachedEnd);
  }

  console.log('Number of API path observations:', apiTemplates.size);
});
```

**Limitations of this example:**

- Using the first row as `marker` suits **fixed fixtures**; if multiple valid pages start with the same ID due to mutating data, the test may report false non-progress. For cursor APIs, also check the next pointer and response metadata.
- `apiRequests` increments when requests start; some requests may still be in flight. The pattern detects budget overrun **after a few steps**, not as a real-time rate limiter. To enforce hard limits, use proxy/network orchestration or pre-action guards monitoring all traffic.
- The snippet does not log in automatically. The test must receive a valid session via secure fixture/setup; otherwise, the login page will fail assertions and results must record **AUTH_FAILURE**.
- The snippet observes only same-origin APIs prefixed with `/api/`. If APIs live on a separate subdomain, add the approved origin explicitly; never use host wildcards.
- The snippet only logs observed path count, whereas storing route templates in reports requires **masking IDs, emails, and tokens inside pathnames**, not just dropping queries. For GraphQL, track operation names separately.
- Locales come from a fixed list rather than iterating every `lang` value selectable in the UI.
- Each run may use different fixtures/roles; avoid comparing endpoint counts across roles where permissions hide data without understanding policy.

### Testing Bounded Infinite Scroll

For infinite-scroll UIs, replace "click next" logic with a max-iteration loop, await meaningful response checkpoints or new items, and stop after consecutive non-progress iterations. Avoid relying solely on `scrollHeight` or fixed sleeps, because virtualized lists swap DOM nodes without changing height, while polling increases requests without increasing coverage.

Short directional example:

```typescript
const MAX_SCROLLS = 3;
let noProgress = 0;
let previousCount = await page.locator('[data-testid="order-row"]').count();

for (let i = 0; i < MAX_SCROLLS; i++) {
  await page.locator('[data-testid="orders-scroll-container"]')
    .evaluate(element => element.scrollTop = element.scrollHeight);

  // Wait for an app-specific event/response in real tests.
  // If virtualized list keeps DOM node count fixed, track item keys/cursors.
  const currentCount =
    await page.locator('[data-testid="order-row"]').count();

  noProgress = currentCount > previousCount ? 0 : noProgress + 1;
  previousCount = currentCount;
  if (noProgress >= 2) break;
}
```

This snippet is **not yet a complete infinite-scroll test**: it must await async data loading to avoid counting too early, and DOM counts may stay constant in virtualized lists. It illustrates two key ideas: a **hard budget** and a **non-progress signal**. In CI, choose checkpoints matching the implementation or use `pageInfo`/cursors on authorized API tests.

## 10. How Pagination and Localization Affect Security Testing

A good discovery mechanism should highlight **risk-bearing representative values**, rather than just fetching all pages.

### 10.1. Data Leakage in Pagination

Suppose users A and B belong to two tenants. `GET /api/orders?page=N` must filter tenant/owner **on the server** before returning results, rather than filtering in the UI after loading data. Check:

- Do records from another tenant leak onto page two under sorting/filtering?
- Do `totalCount`, `hasNext` metadata, or cursors reveal counts of unauthorized records?
- When B uses A's cursor, does the server enforce permissions for the caller or "trust" the cursor-encoded position?
- Do large `size` queries return excess data or skip permission checks?
- Does export/all-pages hit an API path with a different policy than the list view?

Do not test only `page=1`: filtering/join logic flaws can surface on later pages or under different sort orders.

### 10.2. Vulnerabilities from Sort/Filter/Search Parameters

SAST can locate where code interpolates inputs into queries, templates, filenames, or URLs. DAST verifies the corresponding request at runtime. For example, if the server allows `sort=createdAt` or `sort=name` yet concatenates `sort` directly into SQL syntax, enforce an **allowlist of field names and sort directions** rather than expecting parameter binding for identifiers (SQL placeholders normally bind values only).

For `q`, pick valid, empty, policy-length, Unicode, and policy-permitted special characters; never generate infinite random keywords. Tests capable of impacting infrastructure must run in an authorized environment with rate limits.

### 10.3. Cross-Locale Discrepancies

Suppose the same product description renders at `/vi/products/123` and `/en/products/123`. DAST must verify output encoding per template if renderers differ; SAST helps locate DOM sinks, raw HTML rendering, and request-locale handling. If two locales share identical components and APIs differing only in text, use **one full suite on the baseline locale** plus a **cross-check suite on other locales**, rather than needlessly doubling all scenarios.

Situations requiring dedicated tests:

- Path/query locale outside the allowlist; is the fallback safe without creating redirect loops?
- `Accept-Language` header with multiple preferences; does the server pick a valid value per contract?
- Do localized routes enforce the same auth/authorization and CSRF rules?
- Does caching differentiate **users/tenants** alongside locale when content is private?
- Are Unicode or URL-encoded values parsed differently between gateway and backend?

Do not treat pure wording differences as vulnerabilities; assess **security impact**.

### 10.4. Performance and Availability Impacts

Unbounded pagination, uncapped sizes, or arbitrary sort/filter operations can lead to application/database DoS. However, **never use DAST as an out-of-scope stress test**. Verify limits with reasonable boundary values on staging while observing response times, status codes, and queries; load tests serve a separate goal and must be coordinated operationally.

## 11. Combining SAST, DAST, and Result Triage

**Semgrep/CodeQL:** read source code to spot risky input usage, missing validation, or code paths hard to hit from the UI. For instance:

- `pageSize`/`limit` used in queries without explicit bounds.
- `sort` entering query builders as raw SQL text.
- `locale` or `templateName` concatenated into file/template paths.
- Authorization enforced only after querying/returning the list.
- Cursor/token handling unbound to tenant/user or lacking boundary checks.

Do not assume scanners catch all such flaws by variable names alone: detection quality depends on rules/queries, library models, language, and source coverage.

**ZAP and browser-guided DAST:** explore real flows using selected representative variants, observing responses/cursors/redirects and sending appropriate test requests. It can expose configuration/runtime issues invisible to SAST; conversely, DAST failing to reach a branch does not prove that branch is safe.

### Example Finding Triage Flow

An SAST rule warns that `sort` is concatenated into SQL in `OrderRepository.findPage`.

1. Identify the source: caller-controlled query parameter or internal enum only?
2. Check if the controller applies an allowlist or maps `sort=createdAt` to predefined columns.
3. Inspect the repository wrapper and driver to see how parameters are handled.
4. Use staging with small fixtures to compare allowed vs. disallowed value behavior without testing endless generated strings.
5. If raw SQL remains and the endpoint is reachable, document the risk and implement an allowlist fix.
6. Add regression tests for valid/invalid sort values, then re-run SAST and DAST/API tests.
7. Tie evidence to commit/artifact/role/locale without logging sensitive data.

**False positives** can occur when the scanner fails to recognize a strong wrapper-level allowlist. **False negatives** can occur when queries pass through unmodeled internal builders/APIs. Record clear evidence and update rules/summaries as appropriate; never declare one scanner "wrong" merely because another scanner stayed silent.

## 12. Measuring Coverage and Integrating into CI/CD

### Before Running

Build an **expected inventory** from API contracts, business flows, frontend routers, and product owners. Assign each route group:

- Risk level, owner, and test data requirements.
- Pagination: type, parameters, stop rules, size caps.
- Locale variants, shared vs. template-specific languages.
- Critical states/roles/tenants and fixtures.
- Crawl budgets, exclusions, allowed origins, and action policies.

### Suggested Pipeline Flow

```mermaid
flowchart LR
    A["Pull request / API, locale change"] --> B["SAST: Semgrep / CodeQL"]
    B --> C["Build + input/authorization tests"]
    C --> D["Deploy staging + seed fixtures"]
    D --> E["Budgeted ZAP + browser journeys"]
    E --> F["Normalize + route/state inventory"]
    F --> G["Boundary, role, representative locale tests"]
    G --> H{"Coverage + security gates met?"}
    H -->|No| I["Fix code/scope/fixtures or triage"]
    I --> B
    H -->|Yes| J["Promote per workflow"]
```

### Metrics to Track Separately

| Metric | How to Read It |
|---|---|
| Requests executed | Measures cost/load, **not coverage** |
| Unique URLs | Raw metric, easily inflated by IDs/pages/locales |
| Method + route templates | Measures API surface more meaningfully than URLs |
| Business states/roles traversed | Reveals whether permission/state flaws could be tested |
| Verified locale/route behaviors | Measures i18n functionally without infinite multiplication |
| High-risk endpoints with ALLOW/DENY tests | Connects discovery with security coverage |
| Scans stopped by budget/timeout | Separates intentional strategy from incomplete coverage |
| Non-progress rounds and duplicate cursors | Signals crawler traps or pagination bugs |
| Verified findings | Prioritizes finding quality over raw alert counts |
| Regression test pass rate | Ability to prevent issue recurrence |

**Coverage metrics with explicit denominators:**

`Coverage_API = count of observed/tested critical method + route template groups / total critical groups in scope`

`Coverage_Security = count of executed ALLOW/DENY and critical boundary cases / total designed critical cases`

If a crawler knows only 20 of 30 APIs, scanning "100% of discovered APIs" is **not** 100% application coverage.

### Status-Based Quality Gates

| Outcome | Action |
|---|---|
| Crawl completes within budget covering critical scope | Store metrics and proceed to security gate |
| Budget exhausted with high-risk routes unexplored | **PARTIAL**; add seeds/guided tests, do not mark clean |
| Session expired, login failed, responses only `401` | **BLOCKED_BY_AUTH**; fix environment/tests |
| Crawler left scope or clicked write actions | Stop, investigate, fix policy before re-running |
| Repeating cursors and non-progress | Stop branch, log evidence, inspect API/crawler |
| `429`/`503` due to load | Throttle/stop, coordinate with ops; never increase concurrency |
| SAST/DAST failed to run or report corrupted | **SCAN_FAILED**, never interpret as 0 findings |
| Verified data leak/authorization flaw | Fix and add regression test before promotion per policy |
| Tests pass and findings time-bound accepted | Record owner, rationale, compensating control, expiry date |

### Protecting Collected Data

ZAP reports, HARs, screenshots, and Playwright traces can contain cookies, tokens, sensitive cursors, signed URLs, emails, and user data. Always:

- Use synthetic accounts and fixtures with least privilege; never feed production credentials to crawlers.
- Store only **method, route template, locale class, state, status code, counters** when sufficient for coverage.
- Redact both **paths** and queries: IDs or tokens can live inside paths.
- Never publish raw HARs/reports publicly; enforce access controls, encryption, and retention limits.
- Never escalate privileges or include extra origins to "hit coverage" without explicit authorization.

## 13. Hands-On Exercise: Designing Bounded Discovery for a Multi-Locale System

**Context:** A shop's staging environment has:

- Two locales `vi` and `en` via path prefixes.
- List page `/{locale}/orders` using `page` and `size`; activity page using cursors; product page using infinite scroll.
- API `GET /api/orders/{id}`; buyer A has own orders, buyer B has others, admin T1 manages tenant T1 only.
- `status` and `sort` filters; a `/calendar/YYYY/MM` page with a "Next month" button lacking any natural end.
- Only **read** operations are permitted during discovery; delete/cancel/approve actions are prohibited.

### Task 1 — Group Routes

Create an inventory containing at least `GET /{locale}/orders`, `GET /api/orders`, `GET /api/orders/{id}`, `GET /api/orders/{id}/events`, `GET /api/products`, `GET /calendar/{year}/{month}`. Record observed HTTP methods/operations as well; never assume every UI URL is an API.

### Task 2 — Select Representative Data

Pick synthetic data for first page, next page, `PENDING`/`CANCELED` states, orders of A/B, and tenants T1/T2. Test pages 1/2, valid vs. over-limit `size`, and valid/repeating/malformed cursors; never scan to page one million.

### Task 3 — Locale Matrix

Use `vi` as the primary locale for list/detail read journeys; use `en` to verify routing, auth/authorization, encoding/fallback, and locale-specific UI states. If the two locales hit different backends, expand security testing per backend rather than assuming equivalence.

### Task 4 — Anti-Infinite Budgets

Set caps such as 4 pages per route/role, 3 scroll rounds, 3 cursor steps, 2 calendar months, and a session-wide request limit per staging SLO. Stop a branch when cursors repeat or no new endpoints appear. Report **PARTIAL/FAILED** on rate limiting or lost auth without increasing load to compensate.

### Task 5 — Execute and Verify

Run browser-guided tests within ZAP proxy scope; verify traffic hits the right roles, locales, and handlers. Normalize routes for deduplication while keeping the test where B attempts reading A's order ID. Use Semgrep/CodeQL to locate suspicious sinks for `sort`/`locale`/`size` and cross-check with controlled runtime tests.

### Task 6 — Produce a Report

The report should include a table:

| Item | Example |
|---|---|
| Artifact/environment | Commit SHA + staging image digest |
| Roles/locales | Buyer A, buyer B, tenant admin; vi/en |
| Critical endpoints | Expected list and observed group count |
| Pagination | First/next/boundary pages; valid/invalid cursors |
| Infinite generators | Infinite scroll, calendar, and stop reasons |
| Budget | Requests/duration/scrolls consumed |
| Security tests | ALLOW/DENY, `size` limits, sort allowlist, locale fallback |
| Findings | Rule/query ID, evidence, triage status |
| Gaps | Unvisited routes, unverified roles/locales |
| Decision | Pass / insufficient coverage / scanner error / fix required |

### Guiding Answers

- Reading all 100 list pages as buyer A without testing buyer B accessing A's order leaves an **authorization coverage gap**.
- Advancing from `page=1` to `page=2` increases URL count without necessarily uncovering a new **endpoint**; still test a few pagination boundaries.
- If `nextCursor` loops endlessly, the crawler must stop and log this event rather than treating repeated responses as "thoroughly tested".
- `/vi/orders` and `/en/orders` can group under one route template when backed by the same handler; still test consistency of auth, fallback, encoding, and caching when security differences could exist.
- `/calendar/2030/01`, `/calendar/2030/02` do not need crawling through year 2100 to prove the date picker works; use finite steps and defined boundary tests.
- Higher URL/alert counts are not automatically better; the criterion is **critical routes/states covered and risks verified**.

### Self-Check Questions

1. **Why is URL count insufficient to measure attack surface?** Pagination, IDs, locales, and queries can generate endless URLs over one handler while authorization checks remain missing.
2. **Should `tenantId` be stripped from all crawl keys and security tests?** No. It may be normalized for crawl dedup while retaining tenant variants for authorization testing.
3. **Why must `nextCursor` be handled differently from `page=N`?** Opaque cursors must come from the server and may enforce integrity/expiration; crawlers should not guess next values.
4. **When infinite scroll keeps emitting requests, when should it stop?** Upon hitting budget, seeing no new state, repeating cursors, rate limits, or contract stop signals; log the reason.
5. **Is running all tests solely in `vi` locale sufficient?** Not necessarily. Evaluate route/template/auth/cache differences across other locales and sample by risk.
6. **The scanner exhausted its budget with zero alerts—what status should be reported?** If major gaps remain, report PARTIAL, never "no vulnerabilities".
7. **ZAP found nothing yet CodeQL warns `sort` enters raw SQL. Can the alert be closed?** No. Inspect handler, allowlist, build/runtime context, and add appropriate tests.
8. **A UI "Next page" button mutates server data due to a design bug. Can it be treated as read-only?** No. Actual behavior governs safety; update scope/scenarios and investigate side effects.

## 14. Checklist Before Concluding Discovery

- [ ] Inventory lists method + route templates and key business journeys with a clear coverage denominator.
- [ ] Distinguished page/offset, cursor, infinite scroll, GraphQL connections, and streams.
- [ ] Enforced budgets for duration, requests, depth, page/cursor/scroll counts, rate, and stop conditions.
- [ ] Defined route/crawl keys to reduce duplication while preserving authorization, filters, and boundary checks.
- [ ] Identified traps: calendars, search terms, timestamps, cache busters, dynamic IDs, redirect loops, polling.
- [ ] Selected baseline and supplementary locales based on route/template/auth/cache/encoding differences.
- [ ] Verified sessions/login and test fixtures; never mixed roles into one coverage bucket.
- [ ] Enforced strict scope/action allowlists, avoiding unplanned data-mutating clicks.
- [ ] Included ALLOW/DENY test cases by owner and tenant beyond browsing list pages.
- [ ] Captured evidence of first/subsequent/boundary pages, valid/invalid/looping cursors, and bounded infinite states.
- [ ] Cross-checked Semgrep/CodeQL against actual DAST endpoints/parameters; triaged alerts across code and runtime.
- [ ] Reported all unscanned regions as gaps rather than converting them into zero findings.
- [ ] Redacted tokens, cursors, sensitive IDs, and personal data from reports/traces; applied artifact permissions and TTL.
- [ ] Configured CI/CD quality gates for scanner health, critical coverage, verified flaws, and time-bound exceptions.

**Conclusion:** When discovering the attack surface of applications with pagination, localization, and continuously generated data, optimize not for **maximum URL count**, but for **security behavior coverage across critical functional groups**. Combining route templates, risk-based value sampling, finite budgets, and non-progress detection keeps ZAP/browser crawlers out of traps. SAST via Semgrep/CodeQL adds visibility into code paths and parameter usage, while DAST and ALLOW/DENY tests verify running system behavior. CI/CD workflows should explicitly record what was checked, what remained unchecked, and the evidence behind every conclusion.

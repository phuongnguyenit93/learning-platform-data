# Pagination Using API-Returned `next` Links

## 1. Learning Objectives

The Bitbucket Cloud REST API enables development teams to read repositories, branches, commits, pull requests (PRs), builds, and information supporting code review, Bitbucket Pipelines, webhooks, runners, and release workflows. For a repository with hundreds of PRs or thousands of commits, **a single HTTP request does not return all results**. The API splits lists into pages and returns a `next` link so the client can fetch the subsequent page.

This lesson belongs to the **REST API** chapter in module `COLLABORATION_BITBUCKET`. After studying it, you will be able to:

- Recognize the `values` and `next` response structure, distinguishing them from `size`, `page`, `pagelen`, and `previous`.
- Understand why you **must follow the exact URL in `next`**, without manually incrementing `page` or appending extra parameters.
- Distinguish **list-based pagination** from **iterator-based pagination**, especially when listing commit history.
- Implement loops in cURL/Python/JavaScript to fetch multiple pages and stop on the right condition.
- Combine `pagelen`, `q`, `sort`, and `fields` without accidentally dropping the `next` field.
- Handle HTTP 401/403/404, 429, 5xx, timeouts, invalid responses, and repeated cursors.
- Identify duplicates or missing items when data shifts during traversal, and design deduplication and reconciliation.
- Keep tokens safe and avoid sending credentials to untrusted hosts from a suspicious `next` URL.

> **Scope:** Bitbucket **Cloud REST API 2.0**, typically prefixed with `https://api.bitbucket.org/2.0`. Bitbucket Data Center and certain specialized endpoints use separate pagination mechanisms. Illustrative examples perform GET only and do not alter code or settings in real repositories.

## 2. Pagination Mindset: One Page Is Not the Entire Dataset

Suppose workspace `nhom-san-pham` has repository `api-service` with 135 PRs. A client needs to tally open PRs for the review team. The server does not need to send every PR at once; instead:

```text
Client                                Bitbucket Cloud
  |                                          |
  |  GET pull requests list                  |
  |----------------------------------------->|
  |  {values: [PR1, PR2], next: URL_B}       |
  |<-----------------------------------------|
  |                                          |
  |  GET URL_B (verbatim)                    |
  |----------------------------------------->|
  |  {values: [PR3, PR4], next: URL_C}       |
  |<-----------------------------------------|
  |                                          |
  |  GET URL_C (verbatim)                    |
  |----------------------------------------->|
  |  {values: [PR5]}                         |
  |<-----------------------------------------|
  |                                          |
  v                                          v
STOP because the final response has no next, not because of item count.
```

**Rule:** Read items from `values`; if the response contains `next`, call that exact URL; if **`next` is absent**, stop.

The following approaches are **unreliable**:

- Calling the API once and treating the first 10, 20, or 100 items as the complete set.
- Constructing `?page=2`, `?page=3` yourself without reading `next`.
- Calculating `offset`/`page` from `size` and `pagelen`.
- Stopping simply because the current page has fewer items than `pagelen`.
- Assuming `values=[]` always means the end if the response still includes `next`.

## 3. JSON Structure of a Paginated Response

An **illustrative** response, assuming a page length of two PRs:

```json
{
  "size": 5,
  "page": 1,
  "pagelen": 2,
  "next": "https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service/pullrequests?state=OPEN&pagelen=2&page=2",
  "values": [
    { "id": 36, "title": "API-142 Validate tokens", "state": "OPEN" },
    { "id": 37, "title": "API-151 Add regression tests", "state": "OPEN" }
  ]
}
```

**This is not a live response** from that repository. The `next` URL only illustrates a page-numbered format; actual values must come directly from the API.

| Field | Meaning | Important notes |
| --- | --- | --- |
| **`values`** | Array of objects on the current page | Read each item; not an array of the entire collection. |
| **`next`** | Link to the next page | **Absent on the last page**; standard stopping condition. |
| `pagelen` | Current page length / maximum page size | Default may vary by endpoint. |
| `size` | Total number of objects if determinable by the API | **Optional**; not returned by every endpoint. |
| `page` | Page number for pagination types that support it | **Optional**; notably absent in some iterators. |
| `previous` | Link to the previous page | **Optional**; not every collection supports backward traversal. |

Example last page:

```json
{
  "pagelen": 2,
  "values": [
    { "id": 40, "title": "API-170 Improve audit logs", "state": "OPEN" }
  ]
}
```

Absence of `next` means **end of traversal**. The last page can have fewer items, full `pagelen` items, or even zero items; never turn array length into the primary stop condition.

**Two points to remember:** (1) `size`, `page`, and `previous` may not exist; (2) `next` is a server-supplied address, not a hint for the client to rewrite query parameters.

## 4. List-Based and Iterator-Based Pagination

### 4.1. List-Based: Pages Usually Have Numbers

For some lists such as repositories or PRs, the response may include `page`, `previous`, and a `next` URL looking like:

```text
https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service/pullrequests?pagelen=20&page=2
```

However, **even when seeing `page=2`**, the client should still use the **exact URL** in `next`. Do not guess `page=3` for the next page, as the server may change paging logic or add internal navigation parameters.

### 4.2. Iterator-Based: Next Page May Be an Unpredictable Cursor

Some collections are not finite, immutable, random-access arrays. Bitbucket Cloud's **commit history** is a classic example of **iterator-based pagination**. Responses may contain only `pagelen`, `values`, and `next`, without `size`, `page`, or `previous`.

```json
{
  "pagelen": 10,
  "values": [
    { "hash": "a1b2c3d", "message": "API-142 Add token tests" }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service/commits?pagelen=10&page=opaque-token-from-server"
}
```

In this example, `opaque-token-from-server` **is not a real cursor**. The client does not need to understand the parameter and must not alter it; simply pass the URL along as an **opaque location**.

| Characteristic | List-based | Iterator-based |
| --- | --- | --- |
| Typical URL | Contains `page`/offset | Contains cursor/token or unpredictable position |
| `size`, `page`, `previous` | May be provided | May be absent |
| Backward traversal | Supported by some endpoints | May be forward-only |
| Construct `next` by incrementing numbers? | **No** | **No** |
| Real-world example | Many repository/PR lists | **Commits** |
| Client algorithm | `values` then `next` | **The exact same algorithm** |

In Git, commit history is a DAG and refs can shift via merges, rebases, or force-pushes; do not treat it like a stable numbered array.

## 5. The Right Algorithm: Follow `next`

### 5.1. Minimal Pseudocode

```text
url = first_collection_url

while url is not empty:
    response = GET(url, with_authentication)
    page = parse_json(response)

    process(page["values"])
    url = page.get("next")  # absent -> stop
```

**Only the first URL** is constructed by the client with the desired endpoint and filters. Subsequent URLs come from `next` in the prior response.

### 5.2. Extending for Production

A reliable client requires:

1. **Timeouts** for connect/read; never let HTTP requests hang indefinitely.
2. **HTTP error handling:** 401/403/404 usually require investigation; transient 429 and 5xx can be retried.
3. **Bounded retries:** Exponential backoff with jitter; never skip failed pages.
4. **Schema validation:** `values` must be an array; `next`, if present, must be a valid URL.
5. **Page cap:** `max_pages` or a deadline to catch runaway or stuck jobs.
6. **Loop prevention:** Track a `visited_urls` set and stop if the same `next` repeats.
7. **Token protection:** Send Authorization only to trusted API hosts over HTTPS.
8. **Progress tracking:** Log page count, item count, errors, and relevant commits/PRs while **never logging tokens**.
9. **Streaming per page:** For large datasets, persist or upsert into a database; do not hold every object in RAM.

**Note:** "`next` is opaque" means do not guess or synthesize cursors. It does **not** mean blindly sending Bearer tokens to whatever URL appears: always validate **host, HTTPS, and API path** before requesting.

## 6. Manual Testing with cURL

Suppose you have an appropriate token to read a private repository. The token is supplied in environment variable `BITBUCKET_TOKEN` via a secret manager or securely configured shell.

```bash
# Bash example; never hardcode token values directly in scripts.
curl --silent --show-error --fail \
  --header "Authorization: Bearer $BITBUCKET_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service/pullrequests?state=OPEN&pagelen=20"
```

From the returned JSON:

1. Read `values` and inspect actual PRs.
2. Find `next`.
3. If present, **copy the exact URL** into the next request (same auth mechanism, after verifying the URL).
4. Repeat until the response no longer includes `next`.

**Do not manually fill in** `page=2` if the JSON omits that link; in this lesson, any subsequent-page URLs are illustrative only. In other shells like PowerShell, environment variable syntax and cURL invocation differ.

## 7. Python Example with Retries, Timeouts, and Loop Prevention

The example below uses `requests` and makes GET requests only, modifying nothing in the repository. A valid Bearer token is held in `BITBUCKET_TOKEN`. To run it against real data, install `requests` in your environment and substitute workspace/repository names you are authorized to access.

```python
import os
import random
import time
from urllib.parse import quote, urlencode, urlsplit

import requests

API_ROOT = "https://api.bitbucket.org"
WORKSPACE = "nhom-san-pham"
REPO_SLUG = "api-service"


def check_api_url(url: str) -> None:
    """Never send credentials to URLs outside the Bitbucket API."""
    parts = urlsplit(url)
    if (parts.scheme != "https"
            or parts.netloc.lower() != "api.bitbucket.org"
            or not parts.path.startswith("/2.0/")):
        raise ValueError("Refusing untrusted next URL")


def fetch_page(session: requests.Session, url: str):
    check_api_url(url)
    max_attempts = 5

    for attempt in range(max_attempts):
        try:
            response = session.get(
                url, timeout=(5, 30), allow_redirects=False
            )
        except requests.RequestException:
            if attempt == max_attempts - 1:
                raise
            time.sleep(min(30, 2 ** attempt) + random.random())
            continue

        # Do not automatically follow HTTP redirects while sending tokens.
        if 300 <= response.status_code < 400:
            raise RuntimeError("Unexpected redirect")

        if response.status_code in (429, 500, 502, 503, 504):
            if attempt == max_attempts - 1:
                response.raise_for_status()

            # Retry-After may be absent; this example expects seconds.
            try:
                delay = float(response.headers.get("Retry-After", ""))
                if not (0 <= delay <= 300):
                    raise ValueError("Invalid delay")
            except ValueError:
                delay = min(60, 2 ** attempt)

            time.sleep(delay + random.random())
            continue

        # For 401/403/404, do not retry blindly; check permissions.
        response.raise_for_status()
        return response.json()

    raise RuntimeError("Retry budget exhausted")


def iter_pages(session: requests.Session, first_url: str,
               max_pages: int = 200):
    next_url = first_url
    visited = set()
    count = 0

    while next_url:
        if count >= max_pages:
            raise RuntimeError("Maximum pages reached; scan incomplete")

        check_api_url(next_url)
        if next_url in visited:
            raise RuntimeError("Detected loop in pagination URLs")
        visited.add(next_url)

        page = fetch_page(session, next_url)
        if not isinstance(page, dict):
            raise ValueError("Unexpected JSON envelope")

        values = page.get("values")
        if not isinstance(values, list):
            raise ValueError("Missing/invalid values array")

        for item in values:
            yield item

        count += 1
        candidate = page.get("next")
        if candidate is not None and (
                not isinstance(candidate, str) or not candidate):
            raise ValueError("Invalid next link")
        next_url = candidate  # KEEP VERBATIM, do not alter page/cursor.


def main():
    token = os.environ["BITBUCKET_TOKEN"]
    path = (
        "/2.0/repositories/"
        + quote(WORKSPACE, safe="")
        + "/"
        + quote(REPO_SLUG, safe="")
        + "/pullrequests"
    )
    # Build only the first URL with desired filters.
    first_url = (
        API_ROOT + path + "?"
        + urlencode({"state": "OPEN", "pagelen": 50})
    )

    with requests.Session() as session:
        session.headers.update({
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
        })

        seen_ids = set()
        for pr in iter_pages(session, first_url):
            pr_id = pr.get("id")
            if pr_id is None:
                raise ValueError("PR missing id")
            if pr_id in seen_ids:
                continue
            seen_ids.add(pr_id)
            print(pr_id, pr.get("title"), pr.get("state"))

        print("Unique PRs:", len(seen_ids))


if __name__ == "__main__":
    main()
```

### 7.1. Engineering Decisions in the Example

| Component | Reason |
| --- | --- |
| `requests.Session` | Reuses connections and auth headers across requests. |
| `urlencode` | Properly builds query string of the **first URL**. |
| `page.get("next")` | Follows the server-supplied link rather than incrementing page numbers. |
| `check_api_url` | Prevents sending Bearer tokens to unfamiliar hosts or protocols. |
| `allow_redirects=False` | Prevents accidentally following redirects while carrying tokens. |
| `timeout=(5,30)` | Bounds connect and read durations. |
| Retry `429/5xx` | Waits before retrying the same page; never skips failing pages. |
| `max_pages` | Prevents infinite loops or runaway scans. |
| `visited` | Detects repeated `next` URLs. |
| `seen_ids` | Reduces duplicates when PRs shift positions between pages. |

**Limitations:** The script uses RAM proportional to PRs recorded in `seen_ids`. For massive datasets, process in batches and persist to a database with a unique key. `Retry-After` may also use HTTP-date format instead of seconds; the illustrative code falls back to default backoff if unparseable. When `max_pages` is reached, treat the scan as **incomplete**, never pretending all items were collected.

### 7.2. Reading Endpoints with Proper Permissions and Scopes

A Bitbucket REST API token requires an appropriate authentication method and scopes. The example uses a **Bearer access token**; personal API tokens, OAuth, or repository-scoped tokens have specific requirements.

- Having Bitbucket **Read** access on a private repo does not guarantee an API token holds pull request read scope.
- `read:repository:bitbucket` applies to certain repository read APIs; other endpoints may require separate scopes.
- Never place access tokens in URL queries, commits, PR comments, or Pipelines logs.
- HTTP 401/403 requires checking authentication and actual permissions, never defaulting to Admin privileges.

## 8. JavaScript Example: Same `next` Logic

A modern Node.js program using `fetch` can implement the equivalent algorithm:

```javascript
async function* allPages(firstUrl, accessToken, maxPages = 100) {
  let url = firstUrl;
  const visited = new Set();
  let pages = 0;

  while (url) {
    if (pages >= maxPages) throw new Error("Too many pages");
    const parsed = new URL(url);

    if (parsed.protocol !== "https:" ||
        parsed.host !== "api.bitbucket.org" ||
        !parsed.pathname.startsWith("/2.0/")) {
      throw new Error("Untrusted next URL");
    }
    if (visited.has(url)) throw new Error("Repeated next URL");
    visited.add(url);

    const response = await fetch(url, {
      headers: {
        Authorization: "Bearer " + accessToken,
        Accept: "application/json"
      },
      redirect: "manual",
      signal: AbortSignal.timeout(30000)
    });

    if (!response.ok) {
      throw new Error("Bitbucket HTTP " + response.status);
    }

    const page = await response.json();
    if (!Array.isArray(page.values)) {
      throw new Error("Invalid page.values");
    }
    for (const value of page.values) yield value;

    pages += 1;
    url = page.next ?? null; // Keep URL verbatim; do not construct page numbers.
  }
}
```

This snippet illustrates **page traversal** without `429/5xx` retry/backoff. For production deployment, add bounded retries, telemetry, non-string `next` validation, and resource limits. Data handling across Python and JavaScript stays identical: **`values` → `next` → stop when `next` is absent**.

## 9. Combining Pagination with `pagelen`, `q`, `sort`, and `fields`

### 9.1. Parameters on the First Page

| Parameter | Purpose | Caution |
| --- | --- | --- |
| `pagelen` | Adjust number of items requested per page. | General docs often suggest 10–100, though **endpoints may specify otherwise**. |
| `q` | Filter data using API-supported syntax. | Not all endpoints/fields support it; URL-encode properly. |
| `sort` | Sort results, e.g., `-updated_on` on supported endpoints. | Sorting does not create an immutable snapshot. |
| `fields` | Select fields to shrink JSON size. | If include-only, retain **`next` and `values`**. |

Readable illustrative query fetching PRs with filter, sort, and page size:

```text
GET /2.0/repositories/nhom-san-pham/api-service/pullrequests
    ?q=state%3D%22OPEN%22
    &sort=-updated_on
    &pagelen=50
```

An actual request must be a **URL-encoded single URL**. Only the first URL is configured with these parameters by the client; on subsequent pages **use `next` verbatim** without re-appending `q`, `sort`, or `pagelen`.

### 9.2. Watch Out for Partial Responses

When selecting only specific fields with `fields`, you can accidentally strip pagination metadata:

```text
# Likely to drop next:
fields=values.id,values.title

# Retrieve needed data while keeping next:
fields=next,values.id,values.title,values.state
```

If the server returns `values` but `next` is omitted due to `fields`, the client stops prematurely. After adding partial response optimization, **inspect the actual JSON structure** and confirm `next` still appears on non-final pages.

### 9.3. Choosing an Appropriate Page Size

Increasing `pagelen` reduces request counts but enlarges JSON payloads. When pulling code review and Pipelines data, balance it:

- Start with `pagelen=50` or `100` **if supported by the endpoint**.
- Select only required fields using `fields`.
- Process each page immediately instead of buffering unbounded items in RAM.
- Do not try to parallelize iterator pages using guessed cursors.
- You can process multiple independent repositories while respecting concurrency/rate limits.

Allowed `pagelen` values and rate limits may change by endpoint/service plan and are not immutable contracts.

## 10. Three Real-World Scenarios in Bitbucket

### 10.1. Aggregating PRs Pending Review

```text
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests?state=OPEN&pagelen=50
```

Collect `id`, `title`, source/destination, and reviewers if present. Follow `next` to the end; never conclude "there are only 50 PRs" when the first page returns 50. For dashboards, upsert by **repo UUID + PR ID** and sync periodically.

### 10.2. Tracing Commit History

```text
GET /2.0/repositories/{workspace}/{repo_slug}/commits/main?pagelen=50
```

Commit history uses iterator-based pagination; `size`, `page`, and `previous` may be missing. Never construct `page=2`. If auditing a fixed release, target an appropriate commit/tag rather than assuming `main` stays static during the scan.

### 10.3. Inventorying Branches

```text
GET /2.0/repositories/{workspace}/{repo_slug}/refs/branches
```

Branch lists can paginate. Follow `next` to collect all branches and check naming conventions or branch protection policies. API read permission does not substitute for push/merge permissions, branch restrictions, or merge checks.

## 11. Common Errors and Diagnostics

| Symptom | Possible cause | Appropriate action |
| --- | --- | --- |
| Only receive 10/20/50/100 items | Only read the first page. | Loop through `next` to the end. |
| Fetching commits page 2 fails | Manually built `page=2` for an iterator. | Use the exact `next` returned by the server. |
| No `previous` link | Endpoint only supports forward traversal. | Do not infer a previous-page URL. |
| `values` shorter than `pagelen` | Page has fewer items. | Still check `next` before stopping. |
| `size` never appears | API does not return total count metadata. | Stop based on `next`, not `size`. |
| `next` vanishes after enabling `fields` | Partial response stripped the field. | Add `next` to the selected fields list. |
| `next` repeats an old URL | Pagination bug or proxy/cache issue. | Detect via `visited` and abort with alert. |
| Malformed JSON / missing `values` | Error response or wrong endpoint. | Check status, schema, and content type. |
| HTTP 401 | Expired/wrong credential type. | Check token and auth scheme. |
| HTTP 403 | Missing permission or scope. | Verify repo access and scopes. |
| HTTP 404 | Wrong repo/slug/URL, private resource. | Check URL and permissions; never increment page manually. |
| HTTP 429 | Rate limit exceeded. | Back off, wait for quota recovery, reduce requests. |
| HTTP 5xx | Server/transient error. | Bounded GET retries with jitter. |
| High RAM usage during scan | Accumulating all items in an array. | Batch/stream to DB, cap max pages. |
| Duplicate PRs appear | Dataset changed between page fetches. | Deduplicate by repo+PR ID and upsert. |
| Missing PRs during active edits | Item shifted position between pages. | Reconcile periodically and scope scans. |
| `next` points to external host | Abnormal or tampered URL. | Never send Bearer tokens to unfamiliar hosts. |

## 12. Handling Rate Limits and Consistency

### 12.1. Never Skip a Failing Page

If two pages succeeded and the third-page request returns HTTP 429:

1. **Keep the third-page URL as-is**.
2. Read rate-limit info / `Retry-After` **if present**.
3. Wait with backoff and jitter, then retry **that exact URL**.
4. If the retry budget is exhausted, explicitly mark the scan **incomplete**.
5. Never skip ahead to a fabricated "page four" URL or pretend two pages were enough.

Bitbucket Cloud rate limits are computed over a sliding window and may vary by resource/authentication. Avoid rapid tight retry loops when throttled.

### 12.2. `next` Does Not Guarantee an Immutable Snapshot

Suppose a client scans PRs sorted by update time:

```text
10:00 Page 1: PR-50, PR-49, PR-48
10:01 PR-45 receives a comment -> jumps to top of list
10:02 Page 2: items have shifted positions
```

Even when following `next` faithfully, mutating source data can cause the client to observe **duplicate or skipped objects** across pages; list-based and cursor styles differ, yet neither should be assumed to provide a transactional collection snapshot.

To mitigate risk:

- Persist items with a **unique key** (`repoUUID + prID` or commit hash depending on object).
- For periodic syncs, apply controllable time filters/sorts where supported by the API.
- Use **watermarks and overlapping scan windows** when detecting recent updates.
- Combine webhooks with API **reconciliation** for dashboards/CI.
- To pin a release, use an exact commit/tag instead of a moving branch.
- Never rely on `size` to assert result stability.

### 12.3. Checkpointing When Resumability Is Needed

You can record the **API-issued `next` URL**, saved items, and processing state. However, do not assume cursors remain valid forever. If a token expires or source data shifts heavily, you may need to **rescan from the beginning with upsert/idempotency**.

Safe batch flow:

```text
GET current URL
   -> validate JSON and values
   -> write/upsert records in DB
   -> commit records + next checkpoint atomically
   -> GET next URL
```

If a job crashes before checkpointing, reprocessing the same page must not create duplicate side effects. If the job triggers emails, Jira tasks, or CI builds per PR, add an **idempotency key** on downstream actions: read-side deduplication alone is insufficient.

## 13. Hands-On Exercise: Scanning Three Pages of PRs

Suppose Bitbucket Cloud returns the following **mock** responses.

**Page 1:**

```json
{
  "pagelen": 2,
  "values": [
    { "id": 11, "state": "OPEN" },
    { "id": 12, "state": "OPEN" }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service-lab/pullrequests?pagelen=2&page=2"
}
```

**Page 2:**

```json
{
  "pagelen": 2,
  "values": [
    { "id": 13, "state": "OPEN" },
    { "id": 14, "state": "OPEN" }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/nhom-san-pham/api-service-lab/pullrequests?pagelen=2&page=opaque-token-3"
}
```

**Page 3:**

```json
{
  "pagelen": 2,
  "values": [
    { "id": 15, "state": "OPEN" }
  ]
}
```

### Task A — Reading Responses

1. How many pages are there? **3 pages**, because pages 1 and 2 have `next`, while page 3 does not.
2. Total unique PRs? **5 PRs**, IDs 11 through 15.
3. Why not construct `page=3` manually? Because the third URL is an **API-issued opaque link**.
4. Why aren't `size` or `page` required? They are optional metadata.
5. What if page 2 returns 429? Retry **page 2's URL**; never skip past it.

### Task B — Practicing with an API Client

1. Pick a **test** repository where you have Read access and a properly scoped token.
2. Use the Python client from section 7, replacing `WORKSPACE` and `REPO_SLUG` with authorized values.
3. Record the unique PR count and verify termination when `next` is absent.
4. Simulate a response returning the same `next` URL twice in a **mock test**; verify the client flags a loop.
5. Simulate 429, 5xx, 403, and a body missing `values`; verify retry/abort behavior per case.
6. Confirm no token appears in logs, errors, or dashboards.

### Task C — Designing Dashboard Sync

A PR is updated while the client is paginating. Propose a mechanism to prevent duplicates and recover missed records.

**Suggested answer:** (a) unique key on repo+PR ID; (b) upsert latest state and use overlapping time windows where the API supports time filters; (c) periodic reconciliation or webhook integration rather than treating one paginated sweep as a perfect snapshot.

### Result Report

| Field | Required content |
| --- | --- |
| Workspace/repository | Names of authorized resources |
| Initial endpoint | URL, filter/sort/pagelen |
| Auth | Token type/scopes, **never record actual tokens** |
| Pages traversed | Count of successful responses |
| Termination | Final response lacked `next` |
| Unique item count | Count after deduplication |
| HTTP errors | 429/5xx and retry behavior |
| Consistency | Duplicates/missing items and reconciliation plan |
| Conclusion | Whether scan completed fully |

## 14. Self-Check Questions

1. Why should you not increment `page` manually on every Bitbucket Cloud endpoint?
2. Which field holds a page's items, and which indicates the next page's location?
3. When does a pagination loop stop?
4. Why might `size` and `previous` not be returned?
5. Why does commit history fit iterator-based pagination?
6. If `values` is empty while `next` is still present, what should the client do?
7. Why can `fields` cause a client to stop prematurely?
8. When the API returns 429 on page four, which URL must the client retry?
9. Why validate HTTPS and host before sending a Bearer token to `next`?
10. Does one proper `next` traversal guarantee the PR list is an immutable snapshot?
11. Why use unique keys and reconciliation for dashboards?
12. When should you use a fixed commit hash or tag instead of a moving branch?

## 15. Completion Checklist

- [ ] I can explain `values` and `next` in paginated responses.
- [ ] I know never to fabricate `next` or increment `page` to traverse pages.
- [ ] I understand `size`, `page`, and `previous` may be absent.
- [ ] I know commit history is an example of iterator-based pagination.
- [ ] I stop when **`next` is absent**, rather than relying on `pagelen` or `size`.
- [ ] I follow exact API-returned URLs over HTTPS and verify the host.
- [ ] I handle timeouts, auth/permission errors, 429, and 5xx without skipping failed pages.
- [ ] I know how to pass `pagelen`, `q`, `sort`, and `fields` on the initial request.
- [ ] I can paginate in Python or JavaScript with page caps and loop detection.
- [ ] I know how to deduplicate and reconcile when PR/commit data shifts.
- [ ] I never log tokens, read repos outside permissions, or equate read APIs with merge authority.
- [ ] I solved the three-page exercise and reported results accurately.

**Conclusion:** `next` is a **query continuation link issued by Bitbucket Cloud**, not merely a page-number hint. When clients preserve URLs verbatim, terminate on the right condition, guard tokens/rate limits, and reconcile shifting data, team workflows for PR analytics, commit tracing, branch audits, and CI integration gain a dependable foundation.

## Official Reference Documentation

- [Bitbucket Cloud REST API — Pagination — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#pagination)
- [Bitbucket Cloud REST API — Partial responses — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#partial-responses)
- [Bitbucket Cloud REST API — Commits — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commits/)
- [Bitbucket Cloud REST API — Pull requests — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/)
- [Bitbucket Cloud REST API — Refs — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-refs/)
- [Bitbucket Cloud REST API — Repositories — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/)
- [API request limits — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/api-request-limits/)
- [Bitbucket Cloud rate limit troubleshooting — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-rate-limit-troubleshooting/)

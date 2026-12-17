# Filtering, Sorting, and Limiting Response Fields When Supported by Endpoints

> **Module:** `COLLABORATION_BITBUCKET` — learning collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, and code review; using merge checks, Bitbucket Pipelines, webhooks, runners, and security to manage source code and team releases.  
> **Chapter:** REST API  
> **Scope:** **Bitbucket Cloud REST API 2.0**. Does not apply verbatim to Bitbucket Data Center. Examples use fictional workspace `acme-engineering` and repository `checkout-api-training`. Depending on the endpoint, not all parameters are supported.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **object filtering** with `q`, **sorting** with `sort`, and **JSON field selection** with `fields`.
2. Write Bitbucket Query Language (BBQL) queries using `=`, `!=`, `~`, `!~`, comparisons, `IN`, `NOT IN`, and logical operators.
3. Sort ascending/descending on a single field and understand the limitation against sorting on multiple fields in one query.
4. Use all three `fields` modes: exclude fields, add fields, and include only listed fields.
5. Distinguish object attribute names in `q` from `values[]` response paths in `fields`.
6. Combine `q`, `sort`, `fields`, and `pagelen`, and read all pages through `next`.
7. Understand the default of returning only OPEN PRs and how to repeat the `state` parameter when other states are needed.
8. Avoid URL encoding bugs, `+` handling mistakes, missing data, and querying unsupported endpoints.
9. Build safely authenticated queries, handle HTTP errors, and produce verifiable Git collaboration reports.

## 1. Why Filter, Sort, and Slim Down Responses?

Suppose a repository has 3,000 pull requests (PRs). A team dashboard only needs **OPEN** PRs targeting `main` whose titles contain "timeout", sorted by recent updates, displaying ID, title, state, and the two branch names. Downloading everything and processing locally often causes:

- Transferring JSON payloads full of unused fields and links.
- Wasting parse time, memory, and extra requests.
- Reading only the first page and mistaking it for the complete result set.
- Overlooking privacy boundaries or accidentally logging unnecessary metadata.
- Wrong ordering or inaccurate counts if data mutates during the scan.

Four key parameters:

| Parameter | Purpose | Example |
| --- | --- | --- |
| `q` | **Filter matching objects** | `q=state = "OPEN"` |
| `sort` | **Sort objects** | `sort=-updated_on` |
| `fields` | **Include/exclude fields in JSON response** | `fields=values.id,values.title,next` |
| `pagelen` | Request page item count within API limits | `pagelen=20` |

```mermaid
flowchart LR
  A["Repository data"] --> B["q: filter objects"]
  B --> C["sort: order results"]
  C --> D["Pagination: split into pages"]
  D --> E["fields: slim JSON"]
  E --> F["Bot / dashboard / script"]
  F --> G["Fetch next if more pages"]
  G --> D
```

This diagram illustrates logical consumer-side steps, not a guarantee of Bitbucket's internal evaluation order.

**Note:** `q` does not control which fields appear; `fields` does not filter out PRs; `sort` does not reduce the count of matching PRs. Every operation must be **supported by the specific endpoint**.

## 2. Choosing the Right REST Endpoint and Permissions

Bitbucket Cloud Base URL:

```text
https://api.bitbucket.org/2.0
```

Common collaboration endpoints:

| Need | GET endpoint | Notes |
| --- | --- | --- |
| List pull requests | `/repositories/{workspace}/{repo_slug}/pullrequests` | Filter/sort; has a dedicated `state` parameter |
| List branches | `/repositories/{workspace}/{repo_slug}/refs/branches` | `q`, `sort` |
| List tags | `/repositories/{workspace}/{repo_slug}/refs/tags` | `q`, `sort` |
| List branches and tags | `/repositories/{workspace}/{repo_slug}/refs` | Collection, paginated |
| Workspace repositories | `/repositories/{workspace}` | Check query parameters in API reference |
| List files in source directory | `/repositories/{workspace}/{repo_slug}/src/{commit}/{path}` | Supports filtering/sorting when returning directory listings; not applicable as a list for raw files |
| Single specific PR | `/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}` | Single object; `q` and `sort` have no collection to act on |

Before building a query, inspect the endpoint's **Query parameters** section. Some endpoints accept custom filters or different syntax; never assume all `/2.0` APIs support identical `q`, `sort`, and `fields`.

### Access Permissions

- Reading PRs may require `read:pullrequest:bitbucket` with an API token/Forge, or `pullrequest` with OAuth/Connect depending on app type.
- Reading refs and repositories may require `read:repository:bitbucket` or `repository` accordingly.
- The account/app must still have read access to private repositories.
- `fields` **does not grant new permissions**; fields hidden due to permissions will not appear simply by writing `fields=*`.

Inspect the exact endpoint's **Scopes** section, use a supported credential type, and never request Admin privileges if the task only needs GET.

## 3. Bitbucket Query Language (BBQL): `q` Syntax

BBQL filters many API 2.0 collection endpoints using SQL-like syntax. The entire expression sits in **one** `q` parameter.

Example:

```text
destination.branch.name = "main" AND title ~ "timeout"
```

This is the human-readable expression; when sent in an actual URL, it must be encoded.

### 3.1. Operators

| Operator | Meaning | Example |
| --- | --- | --- |
| `=` | Equals | `state = "OPEN"` |
| `!=` | Not equals | `is_private != true` |
| `~` | Text contains substring, **case-insensitive** | `title ~ "timeout"` |
| `!~` | Text does not contain substring | `description !~ "deprecated"` |
| `>` | Greater than | `id > 100` |
| `>=` | Greater than or equal | `updated_on >= 2026-12-01` |
| `<` | Less than | `id < 500` |
| `<=` | Less than or equal | `updated_on <= 2026-12-14` |
| `IN` | In value set | `state IN ("OPEN", "MERGED")` |
| `NOT IN` | Not in value set | `state NOT IN ("DECLINED")` |

`~` performs **case-insensitive contains**, which does not mean Bitbucket supports arbitrary regular expressions. Never use SQL `LIKE` or regex assuming default BBQL support.

### 3.2. Data Types

| Type | Syntax | Example |
| --- | --- | --- |
| String | Enclosed in **double quotes** | `"main"`, `"OPEN"` |
| Number | Unquoted | `10`, `-3.5` |
| Boolean | `true` or `false` | `is_private = true` |
| Null | `null` | `assignee = null` |
| Datetime | ISO 8601, optional timezone offset | `updated_on > 2026-12-01T00:00:00+07:00` |
| List | Elements inside parentheses | `("OPEN", "MERGED")` |

If a datetime omits timezone, the API may default to UTC; specify explicitly when reports require Vietnam day boundaries. Never use local formats like `15/12/2026` instead of ISO 8601.

### 3.3. AND, OR, and Parentheses Grouping

```text
(state = "OPEN" OR state = "MERGED") AND destination.branch.name = "main"
```

```text
(title ~ "retry" OR title ~ "timeout") AND destination.branch.name = "main"
```

Use parentheses for condition groups to avoid operator precedence bugs.

### 3.4. Nested Attributes

```text
destination.branch.name = "main"
source.repository.full_name != "acme-engineering/checkout-api-training"
author.uuid = "{11111111-2222-3333-4444-555555555555}"
```

The UUID above is a **placeholder**, not a real user. Atlassian docs note **filtering by username is deprecated** due to privacy changes; use identifiers currently supported by the endpoint.

### 3.5. Wrong and Right

| Incorrect | Why | Write instead |
| --- | --- | --- |
| `values.state = "OPEN"` | `values` is the response envelope | `state = "OPEN"` |
| `state = OPEN` | Strings need double quotes | `state = "OPEN"` |
| `state == "OPEN"` | BBQL uses `=` | `state = "OPEN"` |
| `title ~ timeout` | Text missing quotes | `title ~ "timeout"` |
| `title LIKE "%timeout%"` | Not plain SQL | `title ~ "timeout"` |
| `state = "OPEN" && title ~ "timeout"` | Use `AND`, not JavaScript operators | `state = "OPEN" AND title ~ "timeout"` |
| `is_private = "true"` | String instead of Boolean | `is_private = true` |

## 4. Practical Filters

### 4.1. PRs with "timeout" in Title Targeting main

```text
q=destination.branch.name = "main" AND title ~ "timeout"
```

### 4.2. OPEN PRs Updated in a Period

```text
q=state = "OPEN" AND updated_on >= 2026-12-01T00:00:00+07:00
```

**Caution:** `updated_on` can change due to comments or metadata edits, not necessarily when code was pushed or a PR was merged.

### 4.3. PRs with "retry" or "timeout" in Title

```text
q=(title ~ "retry" OR title ~ "timeout") AND destination.branch.name = "main"
```

### 4.4. PRs from Another Repository (e.g., Fork)

```text
q=source.repository.full_name != "acme-engineering/checkout-api-training" AND destination.branch.name = "main"
```

A PR from a fork is not inherently suspicious; evaluate origin and permissions.

### 4.5. Branches with Prefix feature/

```text
GET /repositories/acme-engineering/checkout-api-training/refs/branches
q=name ~ "feature/"
```

### 4.6. Directory Listing by Size

For source APIs **returning a directory listing**, Atlassian docs show:

```text
q=size > 1024 AND attributes = "binary"
sort=-size
```

Do not apply `q`/`sort` above expecting an endpoint that downloads a single **raw file** to become a JSON list.

## 5. Sorting with sort

| Parameter | Meaning |
| --- | --- |
| `sort=updated_on` | Oldest updated first |
| `sort=-updated_on` | Most recently updated first |
| `sort=created_on` | Oldest created first |
| `sort=-created_on` | Most recently created first |
| `sort=name` | Name ascending if supported |
| `sort=-name` | Name descending |

The minus `-` is an ASCII hyphen immediately before the field name. Never confuse it with a Unicode dash.

### 5.1. Single Field Only

Atlassian confirms API sorting supports **a single field**, not composite sorts like:

```text
sort=state,updated_on
sort=-state,-updated_on
```

To sort by state and then update time, split queries into groups or fetch **all pages** to the client and sort locally. Sorting on the **first page only** does not prove you found the repository-wide top items.

### 5.2. Natural Sorting of Refs

On refs endpoints, default order may resemble `git show-ref`: `branch1`, `branch10`, `branch2`. Atlassian documentation notes that using `?sort=name` sorts refs using natural ordering: `branch1`, `branch2`, `branch10`. This applies to supporting endpoints and should not be assumed across every endpoint.

### 5.3. Data Changing Mid-Scan

If a PR receives a comment while the program fetches page 1 and then page 2, `updated_on` can shift its order. Record the query timestamp, deduplicate by `workspace/repository/PR ID`, and reconcile for strict reporting. Never assume a multi-page scan is an immutable transactional snapshot.

## 6. Limiting JSON Responses with fields

`fields` is **partial responses**, not BBQL. It has three modes:

| Mode | Example | Behavior |
| --- | --- | --- |
| Exclude field | `fields=-links` | Return default data minus `links` |
| Add field | `fields=+reviewers` | Keep default data and include extra property if supported by endpoint |
| Include only fields | `fields=values.id,values.title,next` | Keep only listed fields |

### 6.1. `q` Has No `values.`, Collection `fields` Needs `values.`

Filter each PR:

```text
q=state = "OPEN" AND destination.branch.name = "main"
```

Select fields on the response wrapper:

```text
fields=values.id,values.title,values.state,values.destination.branch.name,next,pagelen
```

Because collection responses wrap items in `values[]`, `fields` needs the `values.` prefix to select per-item fields. In `q`, however, the server evaluates **each PR object**, so do **not** write `values.state`.

For **GET on a single specific PR** without `values[]`, use `fields=id,title,state` instead of `values.id`.

### 6.2. Slimmed JSON Example

```json
{
  "pagelen": 20,
  "values": [
    {"id": 58, "title": "COM-142: Add timeout", "state": "OPEN"},
    {"id": 54, "title": "COM-133: Retry on 429", "state": "OPEN"}
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/.../pullrequests?...opaque..."
}
```

This JSON is **fictional** and has trimmed `values`. `next` appears only when more pages remain; `size` and `page` may be absent.

### 6.3. Adding Nested Fields Omitted by Default

Some objects in collections are **condensed**, returning only a subset of properties. Atlassian gives the example:

```text
fields=+values.destination.repository.owner
```

**Important:** `+` in URLs must be encoded as **`%2B`**:

```text
?fields=%2Bvalues.destination.repository.owner
```

If written raw as `?fields=+values.destination.repository.owner`, query parsers may decode `+` as a space and fail to select the attribute.

### 6.4. Wildcards

```text
fields=*
fields=-links.*
fields=-*,+foo,+bar
```

Per documentation, `fields=*` helps discover fields omitted by default but increases server load; `-links.*` may leave `links: {}`. Use wildcards intentionally in labs and **never make `fields=*` a production default**.

### 6.5. Pagination Easily Loses `next`

If you select:

```text
fields=values.id,values.title
```

you can accidentally **strip `next`** from the JSON. Not seeing `next`, your program stops even when pages remain. When traversing lists, specify:

```text
fields=values.id,values.title,next,pagelen
```

If `size` is needed, check whether the endpoint provides it; **never** treat the absence of `size` as an automatic error.

## 7. Combining q, sort, fields, and pagelen with cURL

Goal: retrieve **OPEN** PRs targeting `main`, title containing "timeout", most recently updated first, returning only fields needed for a dashboard.

### 7.1. Authentication and Setup

Example uses an **OAuth access token** supporting Bearer; other API token types must follow their documented authentication methods. Tokens are injected from secure CI variables or a secret manager, **never hardcoded** in code.

```bash
BB_WORKSPACE="acme-engineering"
BB_REPO="checkout-api-training"

test -n "$BB_OAUTH_ACCESS_TOKEN" || {
  echo "Missing secure OAuth access token" >&2
  exit 1
}
```

### 7.2. Complete Request

```bash
curl --fail --silent --show-error \
  --get \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests" \
  --header "Accept: application/json" \
  --header "Authorization: Bearer $BB_OAUTH_ACCESS_TOKEN" \
  --data-urlencode 'state=OPEN' \
  --data-urlencode 'q=destination.branch.name = "main" AND title ~ "timeout"' \
  --data-urlencode 'sort=-updated_on' \
  --data-urlencode 'fields=values.id,values.title,values.state,values.updated_on,values.source.branch.name,values.destination.branch.name,next,pagelen' \
  --data-urlencode 'pagelen=20'
```

| Component | Role |
| --- | --- |
| `state=OPEN` | Selects PR state via the dedicated PR list parameter |
| `q=...` | Further filters by destination and title |
| `sort=-updated_on` | Most recently updated first |
| `fields=...` | Slims JSON, **retaining next** |
| `pagelen=20` | Requests page size within allowed limits |
| `Authorization` | Valid access permissions for the repository |

**Why use `--get` and `--data-urlencode`?** They encode BBQL expressions, spaces, double quotes, and special characters in the URL automatically. No need to hand-craft long `%22`, `%3D`, and `%20` strings.

### 7.3. Debugging Parameter by Parameter

If the full request returns HTTP 400:

1. Try GET list without `q`/`sort`/`fields`.
2. Add `state=OPEN` and test.
3. Add `q=title ~ "timeout"`.
4. Add nested condition `destination.branch.name`.
5. Add `sort=-updated_on`.
6. Finally add `fields` and `pagelen`, inspecting JSON shape.

A query returning 200 with empty `values` may simply mean zero PRs match; check data and default state before reporting a product bug.

## 8. URL Encoding: `&`, `+`, and Special Characters

A BBQL expression:

```text
state = "OPEN"
```

May be encoded as:

```text
q=state%20%3D%20%22OPEN%22
```

| Character | Encoded form in query string |
| --- | --- |
| Space | `%20` or `+` per form encoding |
| Double quote `"` | `%22` |
| `=` in value | `%3D` |
| `~` | `%7E` if encoded by encoder |
| `&` in value | `%26` |
| `+` meaning include field | **`%2B`** |
| `/` in value | `%2F` when needed |

### 8.1. Text Containing `&`

```bash
curl --get \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests" \
  --header "Authorization: Bearer $BB_OAUTH_ACCESS_TOKEN" \
  --data-urlencode 'state=OPEN' \
  --data-urlencode 'q=title ~ "retry & timeout"'
```

If written raw as `?q=title ~ "retry & timeout"`, `&` may be parsed as a parameter separator, truncating `q`. Always use the HTTP client's encoder.

### 8.2. Plus Sign in fields

```text
Correct after encoding: fields=%2Bvalues.reviewers
Risky raw syntax:       fields=+values.reviewers
```

Many URL parsers decode `+` as a space, breaking the add-field syntax.

### 8.3. Avoid Double Encoding

If you encode `"` into `%22` and pass it through an encoder a second time, `%` turns into `%25` and the API receives mangled characters. In applications, use `URLSearchParams`, `urllib.parse.urlencode`, or HTTP client `params` **exactly once**.

`workspace` and `repo_slug` sit in the **path**, not `q`; validate and encode path segments per URL rules when sourced from dynamic input.

## 9. Pagination: Fetching All Data via next

Most collection endpoints return a JSON envelope like:

```json
{
  "pagelen": 20,
  "size": 130,
  "page": 1,
  "values": [
    {"id": 58, "title": "COM-142: Add timeout"},
    {"id": 54, "title": "COM-133: Retry on 429"}
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/.../pullrequests?...opaque..."
}
```

This is an **abbreviated illustrative response**, not live data. `size`, `page`, and `previous` may be **absent** depending on endpoint.

| Field | Meaning |
| --- | --- |
| `values` | List of objects on current page |
| `pagelen` | Page length, within endpoint limits |
| `size` | Total object count, optional |
| `page` | Page number, optional |
| `next` | Next page URL if remaining |
| `previous` | Previous page URL if present, not guaranteed |

Per Atlassian overview docs, `pagelen` typically ranges from min 10 to max 100, though endpoints may specify differently. Never request `pagelen=100000` to skip pagination.

### 9.1. Right Workflow

1. Call the first page with `q`, `sort`, `fields`, and `pagelen`.
2. Process `values`.
3. If `next` exists, use **that exact URL** for the next request.
4. Stop when `next` is absent.
5. Apply bounded retries for 429/5xx; never skip failing pages.
6. Deduplicate by ID if data can mutate during the scan.

**Never manually increment `page=page+1`.** `next` URLs are opaque; Bitbucket Cloud uses both page-based and iterator/cursor pagination, and some APIs omit `size`, `page`, and `previous`.

### 9.2. Pitfall When `fields` Drops `next`

```text
fields=values.id,values.title
```

can strip `next` **from the JSON**, causing loops to stop prematurely. For multi-page scans:

```text
fields=values.id,values.title,next,pagelen
```

Do not use `values.length` of page one as the total PR count. If `size` is absent, count items after traversing all pages or use an appropriate analytics approach.

### 9.3. Data Mutating Mid-Scan

If sorting by `sort=-updated_on` and a PR gets a comment, items can shift between pages. Record fetch timestamp, deduplicate by `workspace/repo/id`, and reconcile when auditing is required. Never assume a multi-page scan is an immutable snapshot.

## 10. Pull Requests Have a Dedicated `state` Parameter

Endpoint:

```http
GET /2.0/repositories/{workspace}/{repo_slug}/pullrequests
```

**By default, it returns only OPEN PRs.** To fetch multiple states, Atlassian docs instruct **repeating the `state` parameter**:

```text
?state=OPEN
?state=MERGED
?state=DECLINED
?state=OPEN&state=MERGED
?state=OPEN&state=MERGED&state=DECLINED
```

Do not assume `state=OPEN,MERGED` is split into two states by the API. For clarity, use `state` explicitly and use `q` for branches/titles/times.

### 10.1. MERGED PRs Updated After a Timestamp

```bash
curl --fail --silent --show-error \
  --get \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests" \
  --header "Authorization: Bearer $BB_OAUTH_ACCESS_TOKEN" \
  --data-urlencode 'state=MERGED' \
  --data-urlencode 'q=updated_on >= 2026-12-01T00:00:00+07:00' \
  --data-urlencode 'sort=-updated_on' \
  --data-urlencode 'fields=values.id,values.title,values.state,values.updated_on,next,pagelen'
```

**Important:** the condition above finds `MERGED` PRs whose `updated_on` falls in the period, **not necessarily merged in that period**. To measure merge throughput, identify the merge timestamp in the schema and verify whether the endpoint allows querying it.

### 10.2. Fetching Both OPEN and MERGED

```bash
curl --fail --silent --show-error \
  --get \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/pullrequests" \
  --header "Authorization: Bearer $BB_OAUTH_ACCESS_TOKEN" \
  --data-urlencode 'state=OPEN' \
  --data-urlencode 'state=MERGED' \
  --data-urlencode 'sort=-updated_on' \
  --data-urlencode 'fields=values.id,values.title,values.state,next,pagelen'
```

When PRs come from forks, distinguish `source.repository.full_name` from `destination.repository.full_name`, and `source.branch.name` from `destination.branch.name`.

## 11. Reference Script: Safe Multi-Page Reader in Python 3

This script performs **GET only**, using Python 3's standard library and an OAuth token passed via environment variable. It is not executed while reading; to run against live data, substitute your lab repo and an authorized token.

```python
import json
import os
from urllib.parse import urlencode, urlparse
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

class NoRedirect(HTTPRedirectHandler):
    # Do not forward Authorization headers to redirect URLs.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

opener = build_opener(NoRedirect())

workspace = "acme-engineering"
repo_slug = "checkout-api-training"
token = os.environ.get("BB_OAUTH_ACCESS_TOKEN")
if not token:
    raise SystemExit("Missing secure OAuth token")

base = (
    "https://api.bitbucket.org/2.0/repositories/"
    + workspace + "/" + repo_slug + "/pullrequests"
)
params = [
    ("state", "OPEN"),
    ("q", 'destination.branch.name = "main"'),
    ("sort", "-updated_on"),
    ("fields", "values.id,values.title,values.state,values.updated_on,next,pagelen"),
    ("pagelen", "20"),
]
next_url = base + "?" + urlencode(params)
seen = set()
pages = 0

while next_url:
    parsed = urlparse(next_url)
    # Never send bearer tokens to another domain or scheme.
    if (
        parsed.scheme != "https"
        or parsed.hostname != "api.bitbucket.org"
        or parsed.port not in (None, 443)
        or not parsed.path.startswith("/2.0/repositories/")
    ):
        raise RuntimeError("Unsafe next URL")

    req = Request(
        next_url,
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
        },
        method="GET",
    )
    try:
        with opener.open(req, timeout=20) as response:
            payload = json.load(response)
    except HTTPError as exc:
        raise SystemExit("API HTTP error: " + str(exc.code))
    except URLError as exc:
        raise SystemExit("Bitbucket network error") from exc

    pages += 1
    for pr in payload.get("values", []):
        key = pr.get("id")
        if key in seen:
            continue
        seen.add(key)
        print(key, pr.get("state"), pr.get("updated_on"), pr.get("title"))

    next_url = payload.get("next")

print("Pages:", pages, "Unique PRs:", len(seen))
```

### Example Limitations

- `urlencode` encodes queries properly, and `next` is used verbatim after host validation.
- The client refuses HTTP redirects to prevent forwarding `Authorization` to unexpected URLs; on 3xx, inspect the endpoint and handle redirects per policy.
- `fields` retains `next`; omitting it causes the script to stop early.
- Deduplicating by ID avoids some duplicates, though it does not create a perfect snapshot.
- Lacks HTTP 429/5xx retry/backoff, checkpointing, and production logging/auditing.
- If accepting workspace/repo from users, validate path segments/allowlists.
- Bearer header fits OAuth tokens; other token types must follow their own authentication docs.

## 12. Dashboards That Benefit from Querying

### 12.1. Dashboard of OPEN PRs into main

```text
Endpoint: GET .../pullrequests
state: OPEN
q: destination.branch.name = "main"
sort: -updated_on
fields: values.id,values.title,values.state,values.updated_on,
        values.source.branch.name,values.destination.branch.name,next,pagelen
```

This data only locates candidate PRs to inspect; `OPEN` does not mean a specific reviewer is blocking or waiting. If reviewers/participants are needed, request additional fields or GET details per API reference and permissions.

### 12.2. Inventorying Feature Branches

```text
Endpoint: GET .../refs/branches
q: name ~ "feature/"
sort: name
fields: values.name,values.target.hash,next,pagelen
```

Do not assume branches starting with `feature/` are stale purely from their name: verify PRs, commits, owners, and release policies before cleanup.

### 12.3. Listing Private Repositories

```text
Endpoint: GET /2.0/repositories/{workspace}
q: is_private = true
sort: -updated_on
fields: values.name,values.slug,values.is_private,next,pagelen
```

This pattern **checks compatibility with the live endpoint**; never expose private repository info publicly or use overly broad tokens.

## 13. Performance, Security, and Reliability

### 13.1. Query Optimization Order

To build resilient scripts/bots:

1. Pick the **narrowest endpoint** answering your question.
2. Check **Query parameters** of that endpoint; never assume support.
3. Filter server-side with `q` when available.
4. Sort server-side on **one clear field**.
5. Limit `fields` to genuinely needed fields, **retaining `next`**.
6. Pick a valid `pagelen` rather than blindly maximizing it.
7. Follow `next` to completion when full tallies are needed.
8. Use caching/reconciliation appropriately if multiple dashboards fetch similar data.
9. Handle HTTP 429 and transient failures with **bounded** retry/backoff.
10. Protect tokens, logs, and private data end-to-end.

### 13.2. Why Not Use `fields=*` on Every Request?

`fields=*` can pull verbose or expensive-to-compute fields omitted by default, such as deeply nested objects. Use it sparingly in labs to explore schemas, then switch to an explicit field list.

This optimizes **response payloads**, not authorization. If an app lacks permission to read a private repository, adding `fields` will not bypass that control.

### 13.3. Avoiding Data Skew During Concurrent PR Edits

PRs can change state, title, reviewers, tasks, and timestamps while a script reads. Good practices:

- Record `fetched_at` and timezone in your system; do not fabricate fields absent from the API.
- Deduplicate by ID or stable repo-scoped UUID.
- For accurate weekly reports, enforce time-boundary rules and post-run reconciliation.
- Clearly distinguish "recently updated", "recently merged", and "awaiting review" as **separate metrics**.
- Never pull just one page of `sort=-updated_on` and assume you know the full history.

### 13.4. Protecting Credentials and Metadata

- Never commit OAuth tokens, API tokens, or app passwords.
- Never place tokens in query strings, clone URLs, source code, or Markdown files.
- Use secret managers/secured variables; grant read scopes scoped to the job.
- Never enable debug printing of raw `Authorization` headers or unneeded sensitive responses.
- When following `next`, never send bearer tokens to untrusted domains/schemes.
- Never publish listings of private repos, reviewers, or internal branches in unauthorized places.
- If a token leaks, revoke/rotate it; deleting a log line does not guarantee all copies are purged.
- Enforce access controls on both the bot and dashboard viewers.

### 13.5. Common HTTP Errors

| Response | Practical interpretation | Action |
| --- | --- | --- |
| `200 OK` | API returned JSON | Inspect `values`, shape, and `next` |
| `400 Bad Request` | Bad BBQL, invalid field, or unsupported parameter | Simplify query, verify endpoint docs |
| `401 Unauthorized` | Missing/expired/wrongly formatted credential | Check OAuth/token type |
| `403 Forbidden` | Missing scope or repo permission | Check permissions and Scopes |
| `404 Not Found` | Wrong workspace/repo/path or invisible resource | Verify URL and permissions |
| `429 Too Many Requests` | Rate limit | Use `Retry-After` if present, exponential backoff |
| `5xx` | Temporary service error | Bounded retries, log status/timestamp |
| `200` with `values=[]` | Zero matching objects, or default state filter too narrow | Check data, filter, and state |

On 400, **do not retry endlessly**; fix the query. On 403, do not escalate to workspace Admin just to read ordinary metrics.

## 14. Troubleshooting Table for Filtering, Sorting, and Fields

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| `q` raises parser error | Invalid BBQL syntax | Check double quotes, `AND`/`OR`, parentheses |
| Used `values.state` in `q` | Confused with response wrapper | `q=state = "OPEN"` |
| Used `state = OPEN` | Missing String quotes | `state = "OPEN"` |
| Used `title LIKE "%retry%"` | Unsupported SQL syntax | `title ~ "retry"` |
| `q` text with `&` breaks | Query not URL-encoded | `--data-urlencode` |
| Timestamps off by a day | UTC vs. +07:00 or boundary error | Use ISO 8601 with offset |
| Username filter fails | Username filter deprecated | Use endpoint-supported UUID/id |
| `sort=-values.updated_on` fails | Used wrapper path in sort | `sort=-updated_on` |
| `sort=state,-updated_on` misbehaves | Single-field sort only | Pick one field; sort remaining criteria client-side after fetching all |
| Branch names do not sort naturally | Default Git ref ordering | Try `sort=name` on refs |
| `fields=state` on PR list returns nothing | Missing `values.` | `fields=values.state,next` |
| `fields=values.state` on PR detail returns nothing | Detail lacks `values` wrapper | `fields=state` |
| `fields=+values.reviewers` has no effect | `+` unencoded | Encode as `%2B` or use encoder |
| Only first page returned | `next` stripped by partial response | Add `next,pagelen` |
| No `size`/`page` | Iterator pagination, optional fields | Drive loop by `next` |
| MERGED PRs missing | PR list defaults to OPEN | Add `state=MERGED` |
| `state=OPEN,MERGED` fails to return expected results | Wrong multi-state syntax | Repeat `state=OPEN&state=MERGED` |
| `pagelen=5000` rejected | Exceeds endpoint cap | Lower value and paginate |
| GET JSON has unexpected shape | `fields` omitted nested object | Inspect actual response shape |
| `fields=*` is slow | Returning costly fields | Select minimal fields |
| Dashboard shows duplicate rows | Collection mutated mid-scan | Deduplicate and reconcile |
| PR OPEN yet reviewers unknown | Missing review data | Check `reviewers`/`participants` support and scopes |
| Repeated HTTP 429 | Tight polling, no backoff | Honor `Retry-After` and lower frequency |
| Valid token yet private repo missing | Insufficient repo permissions | Check account/app permissions |

### Safe Debugging Workflow

1. Call a **GET** endpoint on a lab repository you have read permission for.
2. Omit `q`/`sort`/`fields` to inspect a baseline response schema.
3. Add parameters one by one, checking HTTP status after each step.
4. Inspect one item's JSON to confirm exact field names (never guess from UI).
5. With `fields`, verify the response contains both `values` and `next`.
6. If multi-page, follow the real `next` links.
7. Log HTTP codes, timestamps, and **secret-redacted** queries.
8. Deploy to production only after verifying permissions, data volume, and termination conditions.

## 15. Real-World Scenario: End-of-Sprint Review Dashboard

**Context:** Commerce team owns `acme-engineering/checkout-api-training`. Tech lead needs OPEN PRs into `main`, titles containing "timeout" or "retry", most recently updated first.

### 15.1. Query Design

```text
Endpoint:
GET /2.0/repositories/acme-engineering/checkout-api-training/pullrequests

state:
OPEN

q:
destination.branch.name = "main" AND
(title ~ "timeout" OR title ~ "retry")

sort:
-updated_on

fields:
values.id,values.title,values.state,values.updated_on,
values.source.branch.name,values.destination.branch.name,
values.links.html.href,next,pagelen

pagelen:
20
```

### 15.2. Result Data (Fictional)

| PR | Title | State | Destination | Updated (UTC) | Next action |
| --- | --- | --- | --- | --- | --- |
| #58 | COM-142: Add timeout | OPEN | main | 2026-12-10 08:00 | Reviewer checks CI/tasks |
| #54 | COM-133: Retry on 429 | OPEN | main | 2026-12-09 10:30 | Author updates tests |
| #49 | COM-121: Retry backoff | OPEN | main | 2026-12-07 09:00 | Assign reviewer |

This table is a **learning example**, not a live API response. Even though state is OPEN, do not infer who is blocking or whether work is delayed. Verify approvals, tasks, builds, and source commit state with appropriate data.

### 15.3. Report Quality Checks

- Do PR IDs belong to the right repository and URL?
- Is `destination.branch.name` truly `main`?
- Do titles contain at least one matching keyword?
- Is `updated_on` descending across pages?
- Was `next` accidentally dropped by partial responses?
- Were any PRs duplicated during the scan?
- Are export timestamp and timezone explicitly recorded?
- Are there inferred labels (e.g., "review overdue") not directly proven by the API?

### 15.4. From Metadata to Decisions

The REST API helps identify **candidates to inspect**, while merge decisions must rest on reviews, merge checks, and CI on the current commit. A sleek dashboard should never turn `updated_on` into an out-of-context individual productivity or quality metric.

## 16. Tiered Hands-On Practice

**Environment:** Bitbucket Cloud lab repository with valid permissions. No live requests are required without a token; mock JSON may be used to explain logic. Never include credentials in reports.

### 16.1. Exercise A — Write BBQL

Write `q` for:

1. PRs whose title contains "security".
2. PRs targeting `main` with title containing "timeout".
3. PRs with state in OPEN/MERGED, where supported by the endpoint.
4. PRs updated after an ISO 8601 timestamp with timezone.
5. Branch names containing `feature/`.
6. Repositories with `is_private = true` if supported by the endpoint.

For each expression, specify the **endpoint** and never use `values.` inside `q`.

### 16.2. Exercise B — Sorting

1. Sort PRs most recently updated first using `-updated_on`.
2. Sort branches by `name` and compare against default ref ordering.
3. Explain why `sort=state,-updated_on` is not a supported compound sort.
4. If two sort criteria are needed, describe fetching all pages and sorting client-side.

### 16.3. Exercise C — Partial Responses

1. Fetch `values.id`, `values.title`, `values.state`, and `next`.
2. Exclude `links` when unneeded.
3. Add a nested field with `+`, encoding `%2B` properly.
4. State when `fields=id,title` is right vs. when `values.id` is needed.
5. Explain why `fields=*` should not be a production default.

### 16.4. Exercise D — Combining Parameters

1. Call the lab PR list with `state=OPEN`, `q` by destination, and `sort=-updated_on`.
2. Keep `next` and request `pagelen=20`.
3. Follow `next` if a second page exists, without incrementing `page`.
4. Repeat `state=OPEN` and `state=MERGED` in another request to compare against the default.
5. Print only ID, state, title, and updated time; never print tokens.
6. Note if the lab only has one page: multi-page pagination remains unverified in live data.
7. Verify HTTP codes, scopes, and permission boundaries.

### 16.5. Evaluation Rubric

| Criterion | Evidence |
| --- | --- |
| Right API chosen | API reference confirms endpoint support |
| Valid BBQL | Proper operators, quotes, nested fields |
| Valid Sort | Single field, `-` for descending |
| Valid Fields | `values.` accurate for collections, `next` retained |
| URL encoding | `q` encoded, `+` as `%2B` |
| PR states | Distinguishes default OPEN from repeated states |
| Pagination | Follows opaque `next` and verifies termination |
| Security | Token via secure variable, absent from logs |
| Accuracy | Never equates updated time with merge time |
| Operations | Handling plan for 400/401/403/404/429 and retries |

### 16.6. Self-Check Questions

1. How do `q`, `sort`, and `fields` differ?
2. Why verify endpoint support before using `q`?
3. Why is `q=values.state = "OPEN"` incorrect for the PR collection?
4. What is the case-insensitive substring operator?
5. What bugs do parentheses prevent when combining `AND` and `OR`?
6. What does `sort=-updated_on` mean?
7. Does Bitbucket Cloud support sorting by two fields simultaneously via `sort`?
8. Why can `sort=name` on refs differ from the default order?
9. How do `fields=-links` and `fields=+reviewers` differ?
10. Why can `fields=values.id,values.title` lose the next page?
11. When do you use `fields=state` instead of `fields=values.state`?
12. Why must `+` in URLs be encoded as `%2B`?
13. Does a response without `size` guarantee an API error?
14. Why must you follow the server's `next` URL?
15. Which states does the PR list return by default?
16. How do you write a query to fetch both OPEN and MERGED PRs?
17. Why does `updated_on` not prove merge timestamp?
18. Why should filtering by username no longer be used?
19. How do you prevent sending Bearer tokens to untrusted hosts when following `next`?
20. If a response is 200 with `values=[]`, what should you check?
21. How should you react to HTTP 429?
22. Does `fields` let you view a private repo without permission?
23. If you only sort the first page, are you guaranteed the top 20 across the whole repo?
24. If a PR updates metadata during pagination, how should you reconcile?

## 17. Official Reference Documentation

- [Atlassian Developer — Bitbucket Cloud REST API: Filter and sort API objects](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#filtering): BBQL, operators, nested fields, `q`, and single sort key.
- [Atlassian Developer — Bitbucket Cloud REST API: Partial responses](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#partial-responses): `fields`, `-`, `+`, select-only modes, wildcards, and `%2B` encoding.
- [Atlassian Developer — Bitbucket Cloud REST API: Pagination](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#pagination): `values`, `pagelen`, optional `size`/`page`, opaque `next`.
- [Atlassian Developer — Pullrequests API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/): PR list default OPEN, repeated `state`, and PR read scopes.
- [Atlassian Developer — Refs API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-refs/): listing branches/tags, `q`/`sort`, natural sorting of ref names.
- [Atlassian Developer — Repositories API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): repository listing, metadata, and permissions.
- [Atlassian Developer — Source API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-source/): source directory listings with q/sort when returning a collection.
- [Atlassian Developer — Authentication methods](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#authentication): OAuth, scopes, and credential types.
- [Atlassian Support — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): current scopes for pull requests/repositories.
- [cURL manual — --data-urlencode](https://curl.se/docs/manpage.html#--data-urlencode): proper query parameter encoding.
- [Python documentation — urllib.parse.urlencode](https://docs.python.org/3/library/urllib.parse.html#urllib.parse.urlencode): encoding from key-value lists.

> **Remember:** In Bitbucket Cloud, **`q` filters objects**, **`sort` orders by a single field**, and **`fields` slims down JSON responses**. For list objects, `q` omits `values.` while `fields` requires `values.`. Always encode queries, retain `next` when paginating, and use only parameters supported by the endpoint; never expose tokens or private data.

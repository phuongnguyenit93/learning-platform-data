# Listing Repositories, Branches, Tags, and Commits

## Lesson Objectives

In the **REST API** chapter of the **COLLABORATION_BITBUCKET** module, learners already know how to coordinate code development using workspaces, Git repositories, branches, pull requests, and code reviews. When a workspace contains many repositories, opening each Bitbucket page to inventory source code, find development branches, track release tags, or verify commits is time-consuming. **Bitbucket Cloud REST API 2.0** allows querying these resources in a structured, automatable way.

Data read via the REST API can support DevOps reporting, release verification, dashboard building, pre-configuration repository checks before setting up Pipelines, webhooks, or runners, and preparing information for pull requests. This lesson performs **read-only queries (GET)** only; it does not create repositories, branches, tags, or commits, nor modify permissions.

After completing this lesson, you will be able to:

1. Identify exact URLs to list **repositories in a workspace**, **branches**, **tags**, and **commits** in Bitbucket Cloud.
2. Send GET requests via cURL with minimal read-only tokens without exposing secrets.
3. Read JSON fields such as `values`, `full_name`, `is_private`, `mainbranch`, `name`, `target.hash`, `hash`, `date`, and `message`.
4. Filter, sort, restrict returned fields, and handle **pagination using the `next` link**.
5. Distinguish repository-wide commit lists from a single branch's history, combining `include`, `exclude`, and `path`.
6. Write a small Python utility using only the standard library to safely list multi-page data.
7. Diagnose authentication failures, missing scopes, invalid workspace/repo names, private repository restrictions, and transient API errors.

> **Scope:** Endpoints follow **Bitbucket Cloud REST API 2.0** at `https://api.bitbucket.org/2.0`, not Bitbucket Data Center's REST API. Workspace `team-platform`, repository `orders-api`, branch `main`, tag `v1.2.0`, and hashes in examples are all **mock data**. Replace them with details from a sandbox workspace you are permitted to access. UI and token policies may evolve; official Atlassian documentation at the end of this lesson is the authoritative reference.

## 1. From Git to REST API Resources

### 1.1. Objects Being Listed

| Object | Meaning in Git/Bitbucket | Commonly needed data |
| --- | --- | --- |
| **Workspace** | Space organizing projects, repositories, and members | Workspace slug used in URLs |
| **Repository** | Git repo storing code, history, and collaboration settings | `full_name`, `name`, `slug`, `is_private`, `mainbranch`, `project` |
| **Branch** | Reference name that moves with new commits | `name`, `target.hash`, link to branch |
| **Tag** | Reference name typically marking a version or release milestone | `name`, `target`, tagger/message info if present |
| **Commit** | Git object recording a source state and parent relationships | `hash`, `date`, `message`, `author`, `parents` |

**Branches and tags are both Git refs**, but serve different purposes. Branches typically advance with new commits; tags typically mark a release. A **lightweight** tag and an **annotated** tag may expose different metadata. Do not assume every tag has `tagger`, `date`, and `message`.

### 1.2. Query Flow Diagram

~~~mermaid
flowchart LR
    A["Client: cURL / Python / dashboard"] -->|"HTTPS GET + token"| B["Bitbucket Cloud REST API 2.0"]
    B --> C["Workspace / repositories"]
    B --> D["Repository / refs / branches"]
    B --> E["Repository / refs / tags"]
    B --> F["Repository / commits"]
    C --> G["JSON: values, next"]
    D --> G
    E --> G
    F --> G
    G --> H["Inventory / release / review report"]
~~~

Each list may span **multiple pages**. The first response does not necessarily contain every repository, branch, tag, or commit.

## 2. Four Endpoint Groups to Remember

### 2.1. Quick Mapping Table

All paths below are prefixed with `https://api.bitbucket.org/2.0`.

| Goal | HTTP method and path |
| --- | --- |
| List repositories in a workspace | `GET /repositories/{workspace}` |
| Get details of a single repository | `GET /repositories/{workspace}/{repo_slug}` |
| List both branches and tags | `GET /repositories/{workspace}/{repo_slug}/refs` |
| List branches | `GET /repositories/{workspace}/{repo_slug}/refs/branches` |
| List tags | `GET /repositories/{workspace}/{repo_slug}/refs/tags` |
| List commits across the whole repository | `GET /repositories/{workspace}/{repo_slug}/commits` |
| List commits reachable from a revision/branch | `GET /repositories/{workspace}/{repo_slug}/commits/{revision}` |
| Get details of a single commit | `GET /repositories/{workspace}/{repo_slug}/commit/{commit}` |

**Note the difference between `commit` and `commits`:** the single-commit detail endpoint uses `/commit/{commit}` (singular), whereas the **listing** endpoint uses `/commits` (plural). This is a common typo.

### 2.2. Choosing the Right Workspace and Repo Slug

Suppose the repository page in the browser has the URL:

~~~text
https://bitbucket.org/team-platform/orders-api
~~~

Then:

- Workspace slug: `team-platform`.
- Repository slug: `orders-api`.
- API base: `https://api.bitbucket.org/2.0/repositories/team-platform/orders-api`.
- Default branch must be read from `mainbranch.name` metadata; **do not assume every repo uses `main`**.

If a repository's display name contains spaces or uppercase letters, URLs/APIs still use the **repo slug**; do not guess the slug from the display name. Branch names containing slashes, such as `feature/payment-retry`, must be properly encoded when placed in a **path segment**. Initial examples use `main` for simplicity.

## 3. Authentication and Least-Privilege Read Access

### 3.1. Tokens for This Practice

For APIs reading repositories, branches, tags, and commits, Bitbucket Cloud documentation specifies:

| Integration method | Reference read permission/scope |
| --- | --- |
| **Scoped Atlassian API token** | `read:repository:bitbucket` |
| **OAuth 2.0 / Connect app** | `repository` |
| **Repository/project/workspace access token** | Matching repository read permission per token type and granted resource |

A token carrying only a read scope still cannot view a **private repository that the identity/token has no access to**. **Scope is a necessary condition**, while resource permission is an independent condition.

When inventorying many repositories, use a governed identity/integration granted access only to the target repositories. Do not escalate scopes to Write/Admin just to work around a GET error.

**Current note:** Bitbucket Cloud discontinued support for legacy app passwords starting **09/06/2026**; use scoped API tokens or current authentication mechanisms supported by Atlassian. Never substitute an Atlassian login password for an API token.

### 3.2. Two API Token Authentication Styles

Per Atlassian guidance, API tokens for the Bitbucket Cloud REST API support:

- **Bearer:** HTTP header `Authorization: Bearer TOKEN`. No need to include the Atlassian email alongside the token.
- **Basic:** Atlassian account email and API token, e.g., cURL `--user EMAIL:TOKEN`. This is the **Atlassian account email**, not the Bitbucket username used in Git URLs.

Example Bearer HTTP request:

~~~http
GET /2.0/repositories/team-platform HTTP/1.1
Host: api.bitbucket.org
Authorization: Bearer <SCOPED_API_TOKEN>
Accept: application/json
~~~

The token in the example is a placeholder only. Never place real tokens in documentation, screenshots, commits, issues, URLs, or logs.

### 3.3. Configuring the Token for cURL in Bash

On Linux/macOS/Git Bash, you can read the token via a silent prompt:

~~~bash
# Read token via prompt; never type tokens inline in commands.
read -r -s -p "Bitbucket scoped API token: " BB_TOKEN
printf '\n'
export BB_TOKEN

# Verify variable is populated without printing the token:
test -n "$BB_TOKEN" && printf 'Token available\n'
~~~

The examples below use the `Authorization: Bearer $BB_TOKEN` header. When finished, run:

~~~bash
unset BB_TOKEN
~~~

If using PowerShell on Windows, obtain the token via PowerShell secret mechanisms or your organization's secret store and invoke `curl.exe` instead of the `curl` alias in Windows PowerShell 5.1. Never paste tokens directly into shared script files.

## 4. Listing Repositories in a Workspace

### 4.1. Basic GET Request

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/team-platform"
~~~

The endpoint returns only repositories **belonging to the specified workspace** that the identity can access. Do not treat the output of a restricted-access token as an exhaustive catalog of the entire organization.

**Illustrative JSON** example (abbreviated, not a live response):

~~~json
{
  "pagelen": 2,
  "values": [
    {
      "type": "repository",
      "name": "Orders API",
      "full_name": "team-platform/orders-api",
      "is_private": true,
      "mainbranch": {"name": "main"},
      "project": {"key": "BACKEND"},
      "links": {"html": {"href": "https://bitbucket.org/team-platform/orders-api"}}
    },
    {
      "type": "repository",
      "name": "Developer Docs",
      "full_name": "team-platform/developer-docs",
      "is_private": true,
      "mainbranch": {"name": "main"}
    }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/team-platform?page=2"
}
~~~

Meaning:

- `values`: list of repositories on the **current page**.
- `full_name`: `workspace/repo_slug` identifier.
- `name`: display name.
- `is_private`: repository privacy flag.
- `mainbranch.name`: default branch name when the repo has branches.
- `project.key`: owning project when this metadata is returned.
- `links.html.href`: link to open the repository in Bitbucket.
- `next`: next page if more results exist.

Some fields may be missing or null, for example in a newly created repo with no default branch yet. In code, handle missing fields rather than deep-dereferencing without checks.

### 4.2. Filtering Repositories by Role

The `role` parameter is documented as supported. For instance, listing only repositories where the calling token/identity has **Write or higher**:

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/team-platform?role=contributor"
~~~

Per documentation, `role=contributor` filters repositories with write permission, including Admin since Admin implies Write. It **does not mean** everyone listed is a contributor; it filters by the **API caller identity's** permission level.

### 4.3. Filtering and Sorting Repositories

Collection endpoints support `q` and `sort` where available. Example fetching private repositories:

~~~bash
curl --fail --silent --show-error --get \
  --header "Authorization: Bearer $BB_TOKEN" \
  --data-urlencode 'q=is_private=true' \
  --data-urlencode 'sort=-updated_on' \
  "https://api.bitbucket.org/2.0/repositories/team-platform"
~~~

- `q=is_private=true`: selects only private repositories if the field and syntax are supported by the endpoint.
- `sort=-updated_on`: sorts most recently updated first by `updated_on`.
- `--data-urlencode`: cURL automatically encodes query characters, avoiding manual escaping of spaces/quotes.

This can be combined with pagination, e.g., adding `--data-urlencode 'pagelen=50'`. Always follow `next` to retrieve all pages, even if the first page appears complete.

## 5. Listing Branches

### 5.1. Dedicated Branch Endpoint

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/refs/branches"
~~~

The `/refs/branches` endpoint returns branches per Bitbucket Cloud documentation. You can query `/refs` if you need a combined list of both branches and tags; the `type` field distinguishes them.

Illustrative JSON:

~~~json
{
  "pagelen": 2,
  "values": [
    {
      "type": "branch",
      "name": "main",
      "target": {"hash": "a1b2c3d4e5f6"},
      "links": {"html": {"href": "https://bitbucket.org/team-platform/orders-api/branch/main"}}
    },
    {
      "type": "branch",
      "name": "feature/payment-retry",
      "target": {"hash": "b7c8d9e0f1a2"}
    }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/refs/branches?page=2"
}
~~~

- `name`: Git branch name.
- `target.hash`: commit hash the branch points to at the moment of the API call.
- `links.html.href`: UI link if provided in the response.

**The target hash is a point-in-time snapshot.** A branch can be updated immediately after the API returns. For strict release reporting, store both the query timestamp and the hash for traceability rather than only the branch name.

### 5.2. Finding Branches by Name

Per documentation examples, `/refs/branches` supports filtering with `q`:

~~~bash
curl --fail --silent --show-error --get \
  --header "Authorization: Bearer $BB_TOKEN" \
  --data-urlencode 'q=name ~ "release/"' \
  --data-urlencode 'sort=name' \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/refs/branches"
~~~

The `~` operator checks substring containment, useful for finding branches like `release/1.2`. `sort=name` uses natural sorting for ref names, which works better than pure lexicographical sorting when numbers like `release/2` and `release/10` are present.

### 5.3. Do Not Confuse Current Branch with Default Branch

- `mainbranch.name` from repository metadata indicates the default branch.
- `/refs/branches` returns multiple branches.
- `target.hash` shows the commit at the tip of a branch.
- `/commits/main` lists **commit history reachable** from `main`, rather than only the branch tip hash.

These read APIs do not create branches or merge PRs. To control who can push/merge, configure **Branch restrictions** and **Merge checks** separately in Bitbucket; the branch listing endpoint does not reflect complete write policies.

## 6. Listing Tags

### 6.1. Tags Endpoint

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/refs/tags"
~~~

Illustrative JSON:

~~~json
{
  "values": [
    {
      "type": "tag",
      "name": "v1.2.0",
      "target": {"hash": "c1d2e3f4a5b6"},
      "message": "Release 1.2.0",
      "date": "2026-12-10T08:00:00+00:00"
    },
    {
      "type": "tag",
      "name": "v1.1.0",
      "target": {"hash": "d7e8f9a0b1c2"}
    }
  ]
}
~~~

Fields `message`, `tagger`, or `date` may be present or absent depending on tag type and returned data. `target` may represent the associated Git object; for annotated tags, understand the dereferencing through the tag object before inferring the final commit.

### 6.2. Filtering Release Tags

~~~bash
curl --fail --silent --show-error --get \
  --header "Authorization: Bearer $BB_TOKEN" \
  --data-urlencode 'q=name ~ "v1."' \
  --data-urlencode 'sort=name' \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/refs/tags"
~~~

Note: `sort=name` provides natural name sorting; it is **not** a full SemVer comparator. If your team uses tags like `v1.2.0-rc.1`, `v1.2.0`, `v1.10.0` or non-SemVer tags, use a SemVer library when determining the latest release according to versioning rules.

### 6.3. A Tag Is a Release Marker, Not an Independent History

A release tag simply points to a commit in the Git graph; a tag alone does not tell you:

- Whether deployment Pipelines succeeded.
- Which artifacts were published.
- Which version production is currently running.
- Which merge checks the PR review passed.

For reliable release reporting, cross-check Pipelines, deployments, artifacts, and release workflows. Never infer deployment status merely from a tag's existence.

## 7. Listing Commits

### 7.1. All Reachable Commits in the Repository

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/commits"
~~~

Per documentation, this endpoint returns commit history across refs (similar to `git log --all`), following Git ancestry and usually returning newer commits first. **Do not treat this as the commit list of the default branch alone.**

Abbreviated response example:

~~~json
{
  "values": [
    {
      "hash": "a1b2c3d4e5f6",
      "date": "2026-12-12T09:30:00+00:00",
      "message": "fix: handle retry backoff\n",
      "author": {"raw": "Mai <mai@example.invalid>"},
      "parents": [{"hash": "0f1e2d3c4b5a"}]
    }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/commits?pagelen=20&next=opaque"
}
~~~

`next` here is an illustrative example only: real Bitbucket URLs may contain different cursors/hashes. **Never synthesize the next page URL** from examples or manually increment `page`.

### 7.2. History of a Specific Branch or Revision

To fetch commits reachable from `main`:

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/commits/main"
~~~

For repositories using `master` or `develop` as default branch, replace `main` with the actual name. You can pass a tag or commit hash as an appropriate `revision`.

**Note:** If a branch name contains `/`, encode the name when placing it in the API path. For example, `feature/payment-retry` must be encoded as a single revision path parameter; in Python use `urllib.parse.quote(name, safe="")`.

### 7.3. Comparing Reachable Commits Using include/exclude

Documentation supports repeatable parameters:

~~~text
GET /2.0/repositories/team-platform/orders-api/commits?include=feature%2Fpayment-retry&exclude=main
~~~

Meaning: list commits reachable from `feature/payment-retry` **that are not yet reachable** from `main`, analogous to Git revision range comparisons. This helps inspect commits that a PR is about to bring into the target branch.

Multiple parameters can be passed:

~~~bash
curl --fail --silent --show-error --get \
  --header "Authorization: Bearer $BB_TOKEN" \
  --data-urlencode "include=feature/payment-retry" \
  --data-urlencode "include=feature/refactor" \
  --data-urlencode "exclude=main" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/commits"
~~~

`include` and `exclude` operate on **reachability in the Git graph**, not commit message substring filtering. If many ref names exceed URL length limits, Bitbucket provides **POST /commits** with a form body for long include/exclude lists; that POST endpoint **still only lists commits**, and does not create new commits.

### 7.4. Filtering History by File or Directory

To view commits affecting a single file:

~~~bash
curl --fail --silent --show-error --get \
  --header "Authorization: Bearer $BB_TOKEN" \
  --data-urlencode "path=README.md" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/commits/main"
~~~

To view history within a directory:

~~~bash
curl --fail --silent --show-error --get \
  --header "Authorization: Bearer $BB_TOKEN" \
  --data-urlencode "path=src/orders/" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/commits/main"
~~~

With `path`, results may omit parent commits that did not modify that file/directory; **the list is no longer the full commit graph**. Therefore, do not use `path`-filtered output to reconstruct the intact parent/child DAG.

### 7.5. Getting Details of a Single Commit

To look up a specific hash:

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/commit/a1b2c3d4e5f6"
~~~

Notice the endpoint uses `/commit/` **singular**. For reports requiring exact source code verification, store the real full hash returned by the API rather than a truncated mock hash.

## 8. Pagination and JSON Data

### 8.1. Collection Response Structure

Listing endpoints typically return an object like:

~~~json
{
  "pagelen": 20,
  "size": 135,
  "page": 1,
  "values": [
    {"name": "example-item-1"},
    {"name": "example-item-2"}
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/example?page=2"
}
~~~

- `values`: items on the current page.
- `pagelen`: number of items on the current page or page size.
- `next`: absolute link to the next page, **which may be absent on the last page**.
- `size`, `page`, and `previous`: optional fields, not guaranteed in every response.

**Most important rule:** Always follow the **server-returned `next` value**, treating it as an opaque URL; never calculate `page+1` or fabricate cursors, especially on the commits endpoint which uses iterator-style pagination.

### 8.2. Limiting Items per Page

You can request `pagelen` where supported by the endpoint:

~~~bash
curl --fail --silent --show-error --get \
  --header "Authorization: Bearer $BB_TOKEN" \
  --data-urlencode "pagelen=50" \
  "https://api.bitbucket.org/2.0/repositories/team-platform"
~~~

A `pagelen=50` request does not guarantee all results fit in one response. The API enforces page size caps and may apply endpoint-specific rules. Never write scripts that process only `values` from the first response when tallying an entire workspace.

### 8.3. Reducing Payloads with fields

Bitbucket Cloud REST API supports **partial responses** via the `fields` query parameter. For example, fetching only repository name and privacy status while keeping `next` for pagination:

~~~bash
curl --fail --silent --show-error --get \
  --header "Authorization: Bearer $BB_TOKEN" \
  --data-urlencode "fields=next,values.full_name,values.is_private" \
  "https://api.bitbucket.org/2.0/repositories/team-platform"
~~~

If you omit `next` from a partial response, pagination logic may stop after the first page. For dashboards, select only the genuinely needed fields and **retain enough metadata to read all pages**.

## 9. Multi-Page Listing Example in Python

Below is an example using **Python 3 and the standard library**, with no extra packages needed. The program reads the token via a hidden prompt, fetches read-only data from Bitbucket, validates the `api.bitbucket.org` host before following `next`, and prints a clean terminal table.

The program supports four options: `repos`, `branches`, `tags`, and `commits`. Enter your sandbox workspace slug and repo slug.

~~~python
import getpass
import json
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

BASE = "https://api.bitbucket.org/2.0"
workspace = input("Workspace slug: ").strip()
mode = input("Mode (repos/branches/tags/commits): ").strip().lower()

if not workspace or mode not in {"repos", "branches", "tags", "commits"}:
    raise SystemExit("Workspace or mode is invalid")

repo = ""
if mode != "repos":
    repo = input("Repository slug: ").strip()
    if not repo:
        raise SystemExit("Repository slug is required")

token = getpass.getpass("Scoped API token (read repository): ")
if not token:
    raise SystemExit("Token is required")

base_url = BASE + "/repositories/" + quote(workspace, safe="")
if repo:
    base_url += "/" + quote(repo, safe="")

suffix = {
    "repos": "",
    "branches": "/refs/branches",
    "tags": "/refs/tags",
    "commits": "/commits",
}[mode]

next_url = base_url + suffix + "?pagelen=50"
count = 0

while next_url:
    parsed = urlsplit(next_url)
    if parsed.scheme != "https" or parsed.netloc != "api.bitbucket.org":
        raise SystemExit("Unexpected pagination host; request stopped")

    request = Request(
        next_url,
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
        },
        method="GET",
    )

    try:
        with urlopen(request, timeout=20) as response:
            payload = json.load(response)
    except HTTPError as exc:
        raise SystemExit("Bitbucket HTTP status: " + str(exc.code))
    except URLError as exc:
        raise SystemExit("Network error: " + str(exc.reason))

    for item in payload.get("values", []):
        if mode == "repos":
            label = item.get("full_name", "<unknown>")
            detail = "private=" + str(item.get("is_private"))
        elif mode in {"branches", "tags"}:
            label = item.get("name", "<unknown>")
            target = item.get("target") or {}
            detail = str(target.get("hash", "<no hash>"))
        else:
            label = str(item.get("hash", "<unknown>"))
            detail = str(item.get("message", "")).splitlines()[0:1]
            detail = detail[0] if detail else ""

        print(label, "|", detail)
        count += 1

    next_url = payload.get("next")

print("Total items returned:", count)
~~~

**This example is read-only**, writing no data back to Bitbucket. If the list is large, total runtime depends on page count and API limits; you can stop after a few pages during practice. For production use, add HTTP 429 handling, bounded retry/backoff, secret-redacted logging, and checkpointing. Never print the `Authorization` header.

**Branch names containing slashes:** The script above only lists items. If you add a mode to fetch commits of a specific branch, use `quote(branch_name, safe="")` when placing the branch name in the path segment.

## 10. Common Errors and How to Handle Them

| Error code / symptom | Common likelihood | How to check |
| --- | --- | --- |
| **401 Unauthorized** | Wrong/expired token, wrong token type, missing Authorization header | Create/rotate valid token; check Bearer or email + token for Basic |
| **403 Forbidden** | Missing scope or repository access, blocked by policy | Check `read:repository:bitbucket` and actual Read permission |
| **404 Not Found** | Wrong workspace/repo_slug/revision, or private resource hidden for identity | Compare URL in Bitbucket, check branch name and permissions |
| **429 Too Many Requests** | Hit rate limit | Respect `Retry-After` if present, use bounded retry/backoff |
| **5xx** | Temporary service error | Retry a bounded number of times and check service status |
| **200 but `values` empty** | No matching items, overly narrow filter, or restricted permissions | Remove `q`/`role` to check and compare caller permissions |
| Only see partial list | Not following `next` | Process all pages |
| Branch filter yields no results | `q` not properly encoded, actual branch named differently | Use cURL `--data-urlencode` and check unfiltered list |
| Commit missing from `/commits/main` | Commit exists only on another branch | Check `/commits` or `/commits/BRANCH_NAME` |
| Cannot find `mainbranch.name` | Uninitialized repo or partial response stripped the field | Inspect actual JSON and handle null/missing |
| Tag lacks `tagger`/`message` | Lightweight tag or data absent | Handle optional fields |
| Used `/commit/...` URL to list | Confused singular/plural endpoint | `/commits` to list; `/commit/{hash}` to fetch one |
| Running `curl` on Windows PowerShell 5.1 behaves unexpectedly | `curl` may alias `Invoke-WebRequest` | Use `curl.exe` or appropriate PowerShell cmdlets |

Do not run DELETE, POST to create resources, or print tokens just to check whether an error disappeared. For GET requests, you can inspect response headers and HTTP status without printing secrets, for example:

~~~bash
curl --silent --show-error --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  --header "Authorization: Bearer $BB_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api"
~~~

The snippet above is for Bash/Linux/macOS. On Windows PowerShell, use `curl.exe` and appropriate output handling; never type real tokens directly on the command line.

## 11. Hands-On Exercise: Inventorying a Sandbox Repository

### 11.1. Prerequisites

- Atlassian account or access token with **Read** permission on a sandbox workspace/repository.
- Token with appropriate read scope; do not use production tokens unnecessarily.
- cURL and a JSON reader (optionally `jq`).
- A repository containing at least two branches, one tag, and several commits to observe.

### 11.2. Part A — List Repositories

1. Call `GET /repositories/{workspace}`.
2. Record `full_name`, `is_private`, and `mainbranch.name` for the study repository.
3. Add `role=contributor` and explain why the result count might decrease.
4. Try a small `pagelen` and observe `next`; follow pages until the end.

### 11.3. Part B — List Branches/Tags

1. Call `GET /refs/branches` on the chosen repo.
2. Record the name and `target.hash` of two branches.
3. Use `q=name ~ "feature/"` or an existing prefix in the repo.
4. Call `GET /refs/tags` and record two tags if present.
5. Compare `target` between branches and tags; explain why a tag does not reflect deployment state.

### 11.4. Part C — Fetch Commits

1. Call `GET /commits`, record the first three hashes.
2. Call `GET /commits/{default_branch}` to observe history specific to the default branch.
3. Try `include=FEATURE_BRANCH_NAME&exclude=DEFAULT_BRANCH_NAME` when an appropriate feature branch exists.
4. Call `GET /commits/{default_branch}?path=README.md` if that file exists.
5. Fetch `GET /commit/{hash}` for one hash and match metadata against the Commits page in Bitbucket.

### 11.5. Part D — Run Script and Assess Safety

1. Enter the token via the hidden prompt in the Python script in section 9.
2. Run modes `repos`, `branches`, `tags`, and `commits` in turn.
3. Verify the script reads all `next` pages and prints the accurate item count retrieved.
4. Check that no token appears in stdout, logs, Markdown files, or Git history.
5. Unset the token from the shell environment upon completion.

### 11.6. Acceptance Rubric

| Criterion | Expected outcome |
| --- | --- |
| HTTP status | Valid resource GET returns 200 |
| Workspace | Correct slug, not confused with display name |
| Repository | Reads `full_name`, `is_private`, and default branch if present |
| Branch | Reads `name` and `target.hash` |
| Tag | Reads name; handles optional metadata |
| Commit | Reads hash, date, message, parents |
| Pagination | Follows `next` until exhausted |
| Filters | Finds matching repo/branch/tag and distinguishes include/exclude |
| Token | Read-only scope only, never placed in URLs/logs |
| Safety | No Bitbucket resources created, modified, or deleted |

## 12. Self-Check Questions

1. Why can `/repositories/{workspace}` not be assumed to represent every repository across the entire organization?
2. What is the difference between `/refs`, `/refs/branches`, and `/refs/tags`?
3. What does a branch's `target.hash` indicate, and why can its value change?
4. Why should you read `mainbranch.name` before calling `/commits/{revision}`?
5. How does `/commits` differ from `/commits/main`?
6. What does `include=feature&exclude=main` express on the Git graph?
7. Why can the `path` filter cause results to no longer represent the full DAG?
8. Why must you follow `next` instead of incrementing a `page` parameter yourself?
9. When using `fields`, which field must you keep to continue paginating?
10. An API token has `read:repository:bitbucket` yet cannot see a private repo: what else must be checked?
11. Why is a `v1.2.0` tag insufficient to prove production has deployed release 1.2.0?
12. In Bitbucket Cloud REST API, why are `/commit/{hash}` and `/commits` not interchangeable?

## 13. Pre-Automation Checklist for Teams

- [ ] I am using **Bitbucket Cloud API 2.0**, with the right workspace and repo slug.
- [ ] The token has minimal **Read** scope and the identity has read permission on the target resources.
- [ ] I do not write tokens into files, logs, URLs, commits, or screenshots.
- [ ] I use `GET` for listing purposes; I do not accidentally call write endpoints.
- [ ] I handle JSON with `values` and `next`, without assuming `page`/`size` are always present.
- [ ] I encode `q`, `sort`, and revisions containing special characters.
- [ ] I read `mainbranch.name` instead of assuming every repo uses `main`.
- [ ] I distinguish branches, tags, and commits, along with optional fields in responses.
- [ ] I understand `include`, `exclude`, and `path` are Git history filters.
- [ ] I handle 401/403/404/429/5xx statuses appropriately without unnecessarily expanding permissions.
- [ ] I have cross-checked results with a sandbox in the Bitbucket UI.
- [ ] I know ref data is a snapshot at query time; release reports need additional evidence from Pipelines, PRs, and deployments.

## Official Reference Documentation

- [Atlassian Developer — Bitbucket Cloud REST API: Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): `GET /repositories/{workspace}`, role, q, sort, repository metadata.
- [Atlassian Developer — Bitbucket Cloud REST API: Refs](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-refs/): listing branches/tags, `q` and `sort`.
- [Atlassian Developer — Bitbucket Cloud REST API: Commits](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commits/): `/commits`, `/commits/{revision}`, include/exclude/path, and `/commit/{commit}`.
- [Atlassian Developer — Bitbucket Cloud REST API Reference](https://developer.atlassian.com/cloud/bitbucket/rest/intro/): authentication, filtering, sorting, pagination, and partial responses.
- [Atlassian Support — Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/): Basic/Bearer and sending tokens to Bitbucket Cloud APIs.
- [Atlassian Support — API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens/): scopes, limits, and API token lifecycle management.
- [Atlassian Support — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): scope of `read:repository:bitbucket` and other permissions.

> **Remember:** In Bitbucket Cloud, use `/repositories/{workspace}` to inventory repositories, `/refs/branches` to read branches, `/refs/tags` to read tags, and `/commits` or `/commits/{revision}` to inspect history. Always grant least-privilege read access, fetch all pages via `next`, and cross-check Git data with your team's review, pipeline, and release processes.

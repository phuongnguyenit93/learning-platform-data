# Identifying Cloud REST API 2.0 and Data Center's Own API

In teams using Bitbucket, the REST API helps automate reading repositories, listing branches, tracking pull requests (PRs), fetching commits, administering webhooks, and supporting code inspection workflows. However, **Bitbucket Cloud** and **Bitbucket Data Center** do not share the same REST API contract. They have in common that they communicate over HTTP(S) and JSON, but **hostnames, path prefixes, repository identifiers, pagination mechanisms, authentication, and data structures** differ. Copying a Cloud URL verbatim into Data Center — or vice versa — commonly causes errors and can even lead to unintended operations against the wrong environment.

This lesson belongs to the **REST API** chapter of the **`COLLABORATION_BITBUCKET`** module. In the context of organizing workspaces, Git repositories, permissions, branches, PRs, code review, merge checks, Bitbucket Pipelines, webhooks, runners, and security, learners must **identify the right product before calling an API**, select the corresponding endpoint and permissions, and inspect responses in a controlled manner.

> **Scope:** Examples reference Atlassian's **Bitbucket Cloud API 2.0** and **Bitbucket Data Center API** REST documentation. The actual Data Center version must be verified against the running instance; some additional REST modules use prefixes other than `/rest/api/...`. Do not confuse the number `1.0` in the Data Center API path with **Cloud API 1.0** or with the Data Center application version.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish Bitbucket Cloud and Bitbucket Data Center by **base URL**, path structure, and repository identifiers.
2. Recognize Cloud API 2.0 under the prefix `https://api.bitbucket.org/2.0` and Data Center API under a custom hostname, typically at `/rest/api/1.0` or `/rest/api/latest`.
3. Translate **business intent**, rather than mechanically translating URLs, when implementing the same integration for both products.
4. Make **read-only** test API calls to retrieve a repository or PR on each platform.
5. Distinguish OAuth 2.0 authentication, Cloud API tokens, and Data Center HTTP access tokens.
6. Properly handle Cloud's `next` pagination and Data Center's `isLastPage/nextPageStart` pagination.
7. Understand differences in JSON schemas, permission scopes, HTTP errors, and extension endpoints such as branch permissions.
8. Design a test suite before connecting bots, webhooks, scanners, or pipelines to real repositories.

## 2. What Is a REST API in Bitbucket?

A REST API is an HTTP(S) interface for external applications to access permitted resources and operations. A typical request contains:

~~~text
METHOD  BASE_URL / RESOURCE_PATH ? QUERY
Authorization: <the scheme supported by this product and credential>
Accept: application/json
Content-Type: application/json   # When sending JSON
~~~

Example operations:

| HTTP method | Common meaning | Example |
| --- | --- | --- |
| **GET** | Read resource state or a list. | Retrieve repository, PR, or branch information. |
| **POST** | Create a resource or trigger an action. | Create a PR, add a comment, trigger a supported operation. |
| **PUT** | Update or create/update on endpoints whose contract supports it. | Update settings, Cloud Code Insights reports. |
| **PATCH** | Partial update if supported by the endpoint. | Not every Bitbucket endpoint supports PATCH for the same resource by default. |
| **DELETE** | Delete/remove a resource if permitted and supported by the endpoint. | Delete a webhook in an approved environment. |

**Note:** The actual semantics of each method are determined by the **endpoint documentation**. Do not assume POST and PUT are interchangeable or that every GET request is completely harmless regarding data exposure. A script with read permissions can still leak sensitive metadata if results are logged in the wrong place.

### 2.1. Do Not Confuse Three Types of URLs

- **Git clone URL:** for example `git@bitbucket.org:acme-engineering/payments-api.git`, used to exchange Git data over SSH.
- **Repository web page:** for example `https://bitbucket.org/acme-engineering/payments-api`, used for the browser UI.
- **REST API URL:** for example `https://api.bitbucket.org/2.0/repositories/acme-engineering/payments-api`, used for HTTP requests following an API schema.

A PR page path in the browser is not necessarily a REST endpoint; replacing the hostname with `api.bitbucket.org` without adjusting the path is not guaranteed to work. You must obtain paths from the API documentation of the **correct product**.

## 3. Quick Identification of Cloud vs. Data Center

| Indicator | **Bitbucket Cloud** | **Bitbucket Data Center** |
| --- | --- | --- |
| System | Cloud service operated by Atlassian. | Server/cluster deployed and administered by the organization. |
| API base URL | **`https://api.bitbucket.org/2.0`**. | **`https://<your-bitbucket-host>/<context>/rest/api/1.0`** or **`.../rest/api/latest`**. |
| Host | `api.bitbucket.org`. | Organization's host, e.g., `bitbucket.example.org`. |
| Repository hierarchy | `workspace` and `repo_slug`. | `projectKey` and `repositorySlug`, typically under `projects/{projectKey}/repos/{repositorySlug}`. |
| Repo list | `GET /repositories/{workspace}`. | `GET /rest/api/latest/projects/{projectKey}/repos`. |
| PR | `.../pullrequests` (no hyphen). | `.../pull-requests` (with hyphen). |
| Pagination JSON | `values` + `next` link if more pages exist. | `values` + `isLastPage` and `nextPageStart` if more pages exist. |
| Authentication | OAuth 2.0 Bearer, Cloud API token, resource access token, or endpoint-supported flow. | HTTP access tokens, Basic/OAuth/cookie depending on deployment and configuration. |
| Permissions | Credential scopes and workspace/repository permissions. | Global/project/repository permissions, token scopes, and system configuration. |
| Documentation | `developer.atlassian.com/cloud/bitbucket/rest/`. | `developer.atlassian.com/server/bitbucket/rest/...`. |

**Note on context path:** Data Center can run at the domain root (without `/bitbucket`) or under a context path such as `/bitbucket`. Therefore, actual URLs may look like:

~~~text
https://bitbucket.example.org/rest/api/1.0/projects/PAY/repos/payments-api
https://git.example.org/bitbucket/rest/api/1.0/projects/PAY/repos/payments-api
~~~

Both URLs are **examples of the same Data Center style**, not public hosts for direct testing. Do not hard-code `/bitbucket` if the reverse proxy configures a different context.

## 4. Meaning of 2.0, 1.0, and latest

The most commonly confused numbers:

1. **Cloud API 2.0**: The primary API of Bitbucket Cloud, prefixed with `https://api.bitbucket.org/2.0`.
2. **Cloud API 1.0**: Legacy Cloud endpoint family that appeared in historical documentation. It is **not** the Data Center API. Availability of legacy endpoints changes over the product lifecycle.
3. **Data Center `/rest/api/1.0`**: The standard Data Center REST module version, even though the actual **Data Center application** may be version 8.x, 9.x, 10.x, or 11.x.
4. **Data Center `/rest/api/latest`**: An alias to the currently deployed REST version of that module; convenient, though compatibility still needs verification during application upgrades.
5. **Data Center documentation `/rest/v1100/...` on the Developer website**: This number selects the **reference documentation version** (e.g., 11.0.0); it **does not mean** the server API starts with `/rest/v1100`.

Example:

~~~text
# Cloud API:
https://api.bitbucket.org/2.0/repositories/acme-engineering/payments-api

# Data Center API:
https://bitbucket.example.org/rest/api/1.0/projects/PAY/repos/payments-api

# Data Center same resource, alias:
https://bitbucket.example.org/rest/api/latest/projects/PAY/repos/payments-api
~~~

**Engineering rule:** Do not "upgrade" Data Center API from `1.0` to `2.0` just because Cloud documentation uses 2.0. Likewise, do not put `/rest/api/latest` into a Cloud URL. Any version change must be based on the specific reference for each product and endpoint.

Source: [Bitbucket Cloud REST API](https://developer.atlassian.com/cloud/bitbucket/rest/) and [Bitbucket Data Center REST API](https://developer.atlassian.com/server/bitbucket/rest/v1100/intro/).

## 5. Comparing Resources Through Concrete Examples

Suppose the same Payments team has:

- Cloud workspace: `acme-engineering`.
- Cloud repository slug: `payments-api`.
- Data Center project key: `PAY`.
- Data Center repository slug: `payments-api`.
- Data Center hostname: `bitbucket.example.org`.

| Task | Cloud API 2.0 | Data Center REST API |
| --- | --- | --- |
| List repositories by scope | `GET /repositories/acme-engineering` | `GET /rest/api/latest/projects/PAY/repos` |
| Single repository details | `GET /repositories/acme-engineering/payments-api` | `GET /rest/api/latest/projects/PAY/repos/payments-api` |
| List PRs | `GET /repositories/acme-engineering/payments-api/pullrequests` | `GET /rest/api/latest/projects/PAY/repos/payments-api/pull-requests` |
| PR details | `GET /repositories/acme-engineering/payments-api/pullrequests/42` | `GET /rest/api/latest/projects/PAY/repos/payments-api/pull-requests/42` |
| List branches | `GET /repositories/acme-engineering/payments-api/refs/branches` | `GET /rest/api/latest/projects/PAY/repos/payments-api/branches` |
| List commits | `GET /repositories/acme-engineering/payments-api/commits` | `GET /rest/api/latest/projects/PAY/repos/payments-api/commits` |
| Repository webhooks | `GET /repositories/acme-engineering/payments-api/hooks` | `GET /rest/api/latest/projects/PAY/repos/payments-api/webhooks` |

**How to read the table:** Cloud paths in the table are appended to `https://api.bitbucket.org/2.0`; Data Center paths are appended to the system's **hostname + context path**. The paths only indicate equivalence in intent; they do not prove that **payloads, filters, permissions, or response behaviors** are identical.

### 5.1. Cases with Other REST Modules

Some Data Center features live in **separate REST modules**, such as branch permissions:

~~~text
# Bitbucket Data Center - branch permissions module:
https://bitbucket.example.org/rest/branch-permissions/latest/projects/PAY/repos/payments-api/restrictions
~~~

Not every Data Center endpoint lives under `/rest/api/1.0`. In Cloud, branch restrictions are a separate feature within the Cloud API and must be looked up under the corresponding endpoint group. Integration features such as **Code Insights**, build statuses, merge checks, webhooks, or runners can differ significantly in product model and version.

**Do not convert using string replacement** such as "Cloud `/repositories` → DC `/projects`" and send identical request bodies. Map each operation individually.

## 6. Authentication: Same HTTP, Different Token Systems

### 6.1. Bitbucket Cloud

Common methods in Cloud documentation:

- **OAuth 2.0 access token:** sends `Authorization: Bearer <access-token>` to `https://api.bitbucket.org`.
- **Atlassian API token** for Bitbucket Cloud: current documentation specifies **HTTP Basic Authentication**, where the username is the **Atlassian email** and the password is the API token. This differs from OAuth Bearer.
- **Repository/project/workspace access tokens:** resource-bound credentials with their own scopes/boundaries; authentication method and endpoint restrictions must follow the documentation for **that specific token type**.
- **App passwords:** marked **deprecated** by Atlassian; prefer API tokens and current methods instead of building new integrations dependent on app passwords.

Example of reading a repository with a properly scoped **OAuth 2.0 Bearer token**:

~~~bash
CLOUD_API="https://api.bitbucket.org/2.0"
WORKSPACE="acme-engineering"
REPO="payments-api"

# CLOUD_OAUTH_TOKEN is issued via a valid OAuth flow and passed from a secret store.
curl --fail --silent --show-error \
  --request GET \
  --url "$CLOUD_API/repositories/$WORKSPACE/$REPO" \
  --header "Authorization: Bearer $CLOUD_OAUTH_TOKEN" \
  --header "Accept: application/json"
~~~

If using a personal Cloud **API token** instead of OAuth, use **HTTP Basic** per the API token guide, rather than just renaming the variable while keeping Bearer. When deploying, avoid passing tokens on the command line/logs if the runner could expose them in process lists or traces; use a secret manager and an approved secure client mechanism.

**2026 update note:** Current Cloud documentation notes that starting **04/05/2026**, API calls using OAuth 2.0 must send the access token as Bearer to `https://api.bitbucket.org`. Do not apply OAuth examples using other hosts from older articles without checking current announcements.

Source: [Bitbucket Cloud — Authentication methods](https://developer.atlassian.com/cloud/bitbucket/rest/).

### 6.2. Bitbucket Data Center

Data Center uses the authentication mechanism of the **deployed instance**. Current documentation describes **HTTP access tokens**, alongside Basic/OAuth/session options depending on configuration. Tokens can be bound to a user, project, or repository based on version capabilities and administrator limits.

Example of reading a repository with a **Bearer-capable HTTP access token**:

~~~bash
DC_BASE="https://bitbucket.example.org"
PROJECT_KEY="PAY"
REPO="payments-api"

# DC_HTTP_TOKEN is a valid token issued by the Data Center system, not a Cloud token.
curl --fail --silent --show-error \
  --request GET \
  --url "$DC_BASE/rest/api/latest/projects/$PROJECT_KEY/repos/$REPO" \
  --header "Authorization: Bearer $DC_HTTP_TOKEN" \
  --header "Accept: application/json"
~~~

If Data Center uses the context path `/bitbucket`, set `DC_BASE` to `https://git.example.org/bitbucket`. Verify whether the token type supports Bearer on the current version/configuration; some environments require Basic or another administrator-approved method. **A Cloud token does not automatically work on Data Center, and a DC token has no permissions on Cloud.**

According to Data Center documentation, if using **Basic Auth** with a **project/repository-scoped** token, the username is typically `x-token-auth`. Do not assume a Cloud Atlassian email username works on a DC instance.

Source: [Bitbucket Data Center — HTTP access tokens](https://confluence.atlassian.com/bitbucketserver/http-access-tokens-939515499.html).

### 6.3. Access Permissions and Scopes

| Need | Cloud | Data Center |
| --- | --- | --- |
| Read private repository | Token has **appropriate read scope** and repo access. | Token/user has **REPO_READ** or equivalent configured permission. |
| Read PR | PR access scope/permission per endpoint reference. | Repo/PR read permission per DC reference. |
| Write PR comment | PR/comment write scope required by the endpoint. | Repo/PR permission and user policy. |
| Configure webhook | Hook management scope/permission, usually higher than read-only. | Repo/project admin permission per webhook API. |
| Merge PR | Merge permission + branch restrictions + merge checks. | Permissions and hooks/merge checks/branch permissions on DC. |

Do not see HTTP 200 on a read endpoint and conclude that the token can create or merge PRs. **Credential scopes and identity permissions** jointly determine whether an action is allowed. Use a dedicated credential per integration and resource type where appropriate; do not grant workspace/project admin just to run a read-only report.

## 7. Differences in JSON Response Format

Both return JSON with familiar fields such as `id`, `name`, `slug`, `links`, and `values`, but **the schemas are not identical**.

### 7.1. Cloud Example (Abbreviated)

~~~json
{
  "type": "repository",
  "uuid": "{example-repository-uuid}",
  "name": "Payments API",
  "slug": "payments-api",
  "full_name": "acme-engineering/payments-api",
  "is_private": true,
  "links": {
    "html": { "href": "https://bitbucket.org/acme-engineering/payments-api" }
  }
}
~~~

This structure illustrates a few typical fields and is **not the full payload** of an actual response. `uuid`/`full_name` are Cloud conveniences; do not mechanically swap them for `project.key` on DC.

### 7.2. Data Center Example (Abbreviated)

~~~json
{
  "id": 123,
  "slug": "payments-api",
  "name": "Payments API",
  "scmId": "git",
  "project": {
    "key": "PAY",
    "name": "Payments"
  },
  "links": {
    "self": [
      { "href": "https://bitbucket.example.org/projects/PAY/repos/payments-api" }
    ]
  }
}
~~~

Data Center typically includes **project key, numeric repository ID, and a project object**, and `links.self` may be an array in some resources. Do not assume `links.html.href` is always present or represented the same way.

### 7.3. Client Contract

When writing shared code for both platforms, use **two adapters**:

~~~text
BitbucketService
  ├── CloudAdapter
  │     GET /2.0/repositories/{workspace}/{repo_slug}
  │     parse: full_name, uuid, links, ...
  └── DataCenterAdapter
        GET /rest/api/latest/projects/{projectKey}/repos/{slug}
        parse: id, project.key, links, ...
~~~

The processor should map responses into a **minimal internal model**:

~~~json
{
  "provider": "bitbucket-cloud-or-datacenter",
  "repositoryKey": "internal-repository-id",
  "displayName": "Payments API",
  "webUrl": "https://trusted-host.example/path-to-repository",
  "private": true
}
~~~

The values in the example above are a **team-designed internal contract**, not Bitbucket API JSON. Handle missing or differently typed fields explicitly instead of forcing all responses into a single Cloud schema.

## 8. Pagination Differences: Cloud `next`, Data Center `nextPageStart`

Repository/PR/commit data frequently spans more than one page. The two products use different pagination methods; this is one of the most common integration bugs.

### 8.1. Cloud: Follow the `next` URL

Example Cloud response (abbreviated):

~~~json
{
  "pagelen": 10,
  "values": [
    { "slug": "payments-api" },
    { "slug": "payments-web" }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/acme-engineering?page=2"
}
~~~

**Rule:** When the response contains `next`, the client sends a GET request to **the exact URL returned by the server**; when `next` is absent, stop.

- Do not increment `page` manually because some Cloud APIs use iterator-style pagination with unpredictable tokens/identifiers.
- `size`, `page`, and `previous` may be **absent** in some responses.
- `pagelen` is the page limit/size, not proof that all data has been fetched.
- If a user gains access to more repositories or data changes between pages, design appropriate consistency handling.

~~~text
url = first_cloud_url
while url exists:
    response = GET(url, cloud_credentials)
    process(response.values)
    url = response.next if present else null
~~~

**Security:** When automatically following `next`, the client must verify that the URL truly belongs to the allowed API host/HTTPS and does not accidentally forward the Bearer token to a host outside the trusted list. In a secure HTTP client, avoid automatically sending `Authorization` on redirects to unfamiliar domains.

### 8.2. Data Center: Use `start` and `nextPageStart`

Data Center example (abbreviated):

~~~json
{
  "size": 2,
  "limit": 25,
  "isLastPage": false,
  "values": [
    { "slug": "payments-api" },
    { "slug": "payments-web" }
  ],
  "start": 0,
  "nextPageStart": 25
}
~~~

**Rule:** If `isLastPage: false`, take the **server's `nextPageStart`** and send the next request with `?start=<nextPageStart>`. When `isLastPage: true`, stop.

~~~text
start = 0
loop:
    response = GET(dc_endpoint with query start=start, dc_credentials)
    process(response.values)
    if response.isLastPage:
        break
    start = response.nextPageStart
~~~

Do not compute `start + limit` or `start + size` to find the next page. Atlassian documentation emphasizes that `nextPageStart` values are **not necessarily contiguous**, and the server may enforce a lower `limit` than requested due to resource policies.

### 8.3. Pagination Comparison Table

| Attribute | Cloud | Data Center |
| --- | --- | --- |
| Result array | `values` | `values` |
| More pages indicator | `next` is present. | `isLastPage: false`. |
| How to fetch next page | Follow the `next` URL. | `start=<nextPageStart>`. |
| What not to do | Construct `?page=N+1` manually. | Compute `start + limit` manually. |
| Fields that may be missing | `size`, `page`, `previous`. | `nextPageStart` is absent on the last page. |
| Notes | Has list-based and iterator-based pagination. | `limit` may be capped by the server. |

Source: [Cloud REST — Pagination](https://developer.atlassian.com/cloud/bitbucket/rest/intro/) and [Data Center REST — Paged APIs](https://developer.atlassian.com/server/bitbucket/rest/v1100/intro/).

## 9. Queries, Filters, and Data Limits

### 9.1. Cloud Supports `q`, `sort`, `fields` on Many Endpoints

Example:

~~~text
GET /2.0/repositories/acme-engineering?q=is_private=true
GET /2.0/repositories/acme-engineering?sort=-updated_on
GET /2.0/repositories/acme-engineering?fields=values.slug,next
~~~

These expressions only illustrate filtering/sorting/field-reduction ideas; syntax and fields must be checked against each API operation. Query strings must be **URL-encoded** when containing spaces or special characters. Do not assume every Cloud endpoint supports the same fields.

### 9.2. Data Center Has Operation-Specific Query Parameters

Data Center provides parameters such as `start`, `limit`, `filter`, `state`, or `order` **depending on the endpoint**. You cannot simply take Cloud-style `q`/`sort`/`fields` to DC and expect identical results.

If you need only open PRs, find the exact parameter in the **Get pull requests for repository** documentation for the running Data Center version. Do not build queries from Cloud examples without checking the endpoint contract.

## 10. Safe PR Read Examples on Both Platforms

### 10.1. Cloud

~~~bash
CLOUD_BASE="https://api.bitbucket.org/2.0"
WORKSPACE="acme-engineering"
REPO="payments-api"

curl --fail --silent --show-error \
  --request GET \
  --url "$CLOUD_BASE/repositories/$WORKSPACE/$REPO/pullrequests" \
  --header "Authorization: Bearer $CLOUD_OAUTH_TOKEN" \
  --header "Accept: application/json"
~~~

The result is a paginated Cloud PR list. For a specific PR, use `.../pullrequests/42`; do not use `pull-requests` as in Data Center.

### 10.2. Data Center

~~~bash
DC_BASE="https://bitbucket.example.org"
PROJECT_KEY="PAY"
REPO="payments-api"

curl --fail --silent --show-error \
  --request GET \
  --url "$DC_BASE/rest/api/latest/projects/$PROJECT_KEY/repos/$REPO/pull-requests?start=0&limit=25" \
  --header "Authorization: Bearer $DC_HTTP_TOKEN" \
  --header "Accept: application/json"
~~~

Data Center uses the `pull-requests` path and `start`/`limit` pagination per contract. For a specific PR, append `/42` after `pull-requests`. Do not assume reviewer info, approvals, and merge status in JSON share the same fields, values, and structure across the two platforms.

## 11. Collaboration Feature APIs Also Differ

### 11.1. Branch Restrictions and Merge Checks

- **Cloud:** check branch restrictions, repository permissions, and pull requests endpoint groups in REST API 2.0.
- **Data Center:** branch permissions have the `/rest/branch-permissions/latest/...` module, and restrictions/merge conditions/hooks have corresponding Data Center endpoints.
- **Do not** carry a Cloud branch restriction creation body verbatim into DC. One system may represent patterns/actors/permissions differently and require different roles.

An API returning `200` when reading restrictions does not prove every push/merge command is blocked as intended. After changing policies, test with a representative account in a test repository.

### 11.2. Webhooks

- **Cloud:** repository hooks endpoints under `/2.0/repositories/{workspace}/{repo_slug}/hooks`.
- **Data Center:** repository webhooks typically under `/rest/api/latest/projects/{projectKey}/repos/{slug}/webhooks`.
- Event payloads, event names, signature headers, secret configuration, and retries may differ. Receivers must have **provider-specific parsers and signature verification**, rather than relying on a single shared JSON schema.

A successfully delivered webhook does not automatically grant permission to modify code or deploy. Verify the source, idempotency/event ID, and permissions for subsequent actions.

### 11.3. Code Insights and Build Status

- Cloud Code Insights uses Cloud APIs, e.g., `/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}`.
- Data Center Insights has its own REST contract and report identifiers per version/module.
- A `PASSED` report does not replace Bitbucket Pipelines/build status or merge checks; actual policy gating must be verified.

### 11.4. Jira Integration and Deployment

When integrating Jira or release tools:
- Do not infer that a Jira work item moved to `Done` simply because a PR was merged.
- Do not use a token issued for Jira Cloud as a Bitbucket Data Center credential.
- Do not treat a branch name like `release/prod` as proof of production approval.
- Verify Bitbucket and Jira APIs **separately per platform**; they are distinct products with different auth and URLs.

## 12. Designing a Client Supporting Both Products

An organization's application may need to read PRs from Cloud repositories and a DC cluster. A safe design separates **provider-specific drivers/adapters**.

~~~mermaid
flowchart TD
    U["Job: list pull requests"] --> S{"Configured provider?"}
    S -->|"bitbucket-cloud"| C["Cloud adapter"]
    S -->|"bitbucket-datacenter"| D["Data Center adapter"]
    C --> C1["api.bitbucket.org/2.0"]
    D --> D1["server-host/rest/api/latest"]
    C1 --> P1["parse Cloud JSON; follow next"]
    D1 --> P2["parse DC JSON; follow nextPageStart"]
    P1 --> N["Normalize into internal PR model"]
    P2 --> N
    N --> X["Policy / reporting / audit"]
~~~

### 12.1. Explicit Provider Configuration, Not Ambiguous Inference

Internal configuration example, **not an auto-discovered Bitbucket file**:

~~~yaml
integrations:
  - name: payments-cloud
    provider: bitbucket-cloud
    api_base_url: https://api.bitbucket.org/2.0
    workspace: acme-engineering
    credential_ref: secret-manager/bitbucket/cloud-payments-read
  - name: payments-dc
    provider: bitbucket-datacenter
    api_base_url: https://bitbucket.example.org/rest/api/latest
    project_key: PAY
    credential_ref: secret-manager/bitbucket/dc-payments-read
~~~

Do not use an address supplied by an untrusted request to arbitrarily override `api_base_url` and send tokens to it; enforce **hostname allowlists, TLS, and per-provider credential binding**. Each adapter validates its own response schema, pagination, auth, and HTTP errors.

### 12.2. Do Not Guess the System Solely from Hostname

The Cloud API hostname is a strong signal, but enterprises may place a **reverse proxy, gateway, or DNS alias** in front of Data Center. Therefore, applications should have **explicit provider configuration**, verified against instance documentation and a successful read-only GET. Do not probe a series of write endpoints to "detect" which server type it is.

## 13. Handling HTTP Errors, Quotas, and Retries

| Code or situation | Common meaning | Safe handling |
| --- | --- | --- |
| **200 OK** | GET or valid operation returning data. | Verify schema and correct resource. |
| **201 Created** | New resource created. | Record official ID/link. |
| **202 Accepted** | Request accepted, may process asynchronously. | Check status per contract; do not treat as completed. |
| **204 No Content** | Success with no body, depending on endpoint. | Do not attempt to parse body as JSON. |
| **400 Bad Request** | Invalid parameters/body. | Check method, fields, data types, and API reference for the right product. |
| **401 Unauthorized** | Missing/invalid auth, expired token. | Check auth scheme, expiration; never log tokens. |
| **403 Forbidden** | Insufficient permissions or policy denial. | Check token scopes, repo permissions, branch/hook policies. |
| **404 Not Found** | Wrong URL/resource, hidden by permissions, or wrong context. | Check host, path, project/workspace, slug, and permissions. |
| **409 Conflict** | Conflicting resource state (if reported by endpoint). | Re-read state before retrying. |
| **429 Too Many Requests** | Rate-limited if the platform returns this code. | Respect retry headers and apply backoff. |
| **5xx** | Temporary server/gateway failure. | Bounded retries with monitoring. |
| **TLS/certificate error** | Wrong certificate, untrusted CA, proxy failure. | Configure proper CA/hostname; **never use `-k` to disable TLS verification**. |

**Retry rule:** Read-only GETs are generally safer to retry than POSTs that create PRs or trigger merges. For write commands, check server state, use idempotency when supported by the API, and avoid creating duplicate resources. Only retry when you understand what happened to the previous request. Paginated and high-volume requests should cap page counts/total records to avoid placing unnecessary load on the server.

### 13.1. Protecting Data While Debugging

Do not put into tickets/logs:
- Authorization headers, Bearer tokens, Basic-encoded credentials.
- Cookie/session IDs, webhook secrets, or passwords.
- Responses containing private code or user info beyond what is needed.

Instead, record safe metadata: provider, endpoint path **stripped of tokens/sensitive queries**, HTTP status, request ID if available, timestamp, workspace/project key, and secret-redacted error messages.

## 14. Hands-On Exercise: Same Goal, Two Different APIs

### 14.1. Scenario

The Payments team has:
- A Bitbucket Cloud workspace `acme-engineering` with repository `payments-api`.
- An internal Bitbucket Data Center cluster at `bitbucket.example.org`, project `PAY`, repository `payments-api`.
- Two validly issued **read-only** credentials stored separately per provider.

Requirement: **list repositories and PRs**, without modifying permissions, merging, or creating webhooks.

### 14.2. Steps

1. **Identify provider:** Record `bitbucket-cloud` and `bitbucket-datacenter` in the configuration table.
2. **Confirm base URL:** Cloud must use `api.bitbucket.org/2.0`; DC uses the organization hostname and `/rest/api/latest` or `/rest/api/1.0` depending on version.
3. **Verify credentials:** Cloud OAuth Bearer or approved Cloud method; DC instance HTTP access token. Do not swap tokens.
4. **GET repository:** Send a read request for a repo using each verified URL and check HTTP status codes.
5. **Inspect JSON:** Compare Cloud `uuid/full_name` with DC `project.key/id`; list the fields the client genuinely needs.
6. **GET PR list:** Cloud `pullrequests`, DC `pull-requests`; compare state, reviewers, and links.
7. **Test pagination:** Create/observe enough PRs in a test environment so Cloud shows `next` and Data Center shows `isLastPage` and `nextPageStart`. Fetch all pages.
8. **Verify read-only:** Use read-only tokens; do not attempt POST/PUT/DELETE operations on production repositories.
9. **Controlled error testing:** Query a wrong slug **on a test repository** to observe 404; use an under-privileged test credential if approved to observe 401/403.
10. **Record results:** Sensitive-data-redacted URLs, provider, status, abbreviated schema, record counts, and differences.
11. **Design adapter:** Write internal models `RepositorySummary` and `PullRequestSummary` that do not depend wholly on Cloud JSON.
12. **Security check:** No tokens in shell history, logs, screenshots, or submission files; any host outside the trusted list is rejected.

### 14.3. Evaluation Rubric

| Criterion | Expected outcome |
| --- | --- |
| URL identification | Knows `api.bitbucket.org/2.0` differs from `<host>/rest/api/1.0`. |
| Repo identification | Distinguishes `workspace/repo_slug` and `projectKey/repositorySlug`. |
| PR endpoint | Cloud `pullrequests`, DC `pull-requests`. |
| Authentication | Each token uses the right provider and auth scheme. |
| JSON | Does not parse Cloud and DC with one rigid schema. |
| Pagination | Cloud follows `next`; DC follows `nextPageStart`. |
| Safety | No leaked credentials, no real write commands executed. |
| Extensibility | Adapter can add branch/commit/webhook support per platform. |

## 15. Quick Troubleshooting When the API Does Not Work

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Cloud returns 404 when using `/rest/api/1.0`. | Using a Data Center path on the Cloud hostname. | Check product and `/2.0` base URL. |
| DC returns 404 with `/2.0/repositories/...`. | Using a Cloud path on a DC hostname. | Verify `/rest/api/latest/projects/.../repos/...`. |
| DC returns 404 even though project key exists. | Wrong context path, project key casing, or repo slug. | Check instance URL and reference version. |
| Cloud token gets 401. | Wrong scheme, expired token, or sent to wrong host. | Check OAuth Bearer vs. API token Basic and expiry. |
| DC token gets 403. | Insufficient project/repo scope or permissions. | Check HTTP token and permissions on DC. |
| Only partial PRs retrieved. | Not paginating or stopping early. | Cloud follows `next`, DC follows `isLastPage/nextPageStart`. |
| Client fails parsing `links`. | Cloud/DC JSON differs between array and object. | Use separate models/adapters, verify schema. |
| Cloud filter does not work on DC. | `q`/`fields` parameters not supported by DC endpoint. | Look up DC operation reference. |
| Code Insights does not appear. | Wrong product endpoint/payload or wrong commit. | Verify API module and commit SHA. |
| Merge fails despite write permission. | Branch restrictions, merge checks, or permissions. | Read PR state and policies; do not bypass as admin. |
| Webhook does not arrive. | Event/schema, network, or signature differs by provider. | Verify event type, secret, proxy, and safe logs. |
| Command works on test but fails in production. | Different DC version, permissions, or reverse proxy. | Record host/version/base path and compare settings. |

Diagnostic order should be: **provider → hostname/context → API family/version → path/ID → auth/scope → params → JSON/pagination → policies and infrastructure**.

## 16. Checklist Before Writing a Bitbucket Integration

**Product identification**
- [ ] Explicitly documented whether integrating with Bitbucket Cloud or Data Center.
- [ ] Stored the base URL of the correct product and correct instance.
- [ ] Distinguished Cloud API 2.0 from Data Center `/rest/api/1.0`/`latest`.
- [ ] Verified workspace/repo slug or project key/repository slug.

**API calls**
- [ ] Checked version-accurate endpoint reference and HTTP method.
- [ ] Credential has the right scheme and permissions, stored in a secret manager.
- [ ] URL/query variables are safely encoded.
- [ ] Handled error responses, timeouts, and bounded retries.
- [ ] Cloud pagination follows `next`; Data Center follows `nextPageStart`.
- [ ] Dedicated JSON parsing adapters and schema tests exist.

**Security and operations**
- [ ] No arbitrary hardcoded hostnames or forwarding tokens on untrusted redirects.
- [ ] No passwords/tokens in source code, logs, URLs, or artifacts.
- [ ] Only required permissions used; credentials separated across read, review, webhook, and deployment.
- [ ] Do not infer merge permission from HTTP GET or Jira status.
- [ ] Tested on an authorized test repository/instance.
- [ ] Assigned an owner to track API lifecycle, version changes, and Atlassian documentation.
- [ ] If integrating both providers, do not use URL string replacement instead of two adapters.

## 17. Atlassian Reference Documentation

1. [Bitbucket Cloud REST APIs — Overview, authentication, pagination](https://developer.atlassian.com/cloud/bitbucket/rest/): `/2.0` base URL, token/API token, OAuth, fields, `next`.
2. [Bitbucket Cloud — Repositories REST endpoints](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): workspace/repository operations and schema.
3. [Bitbucket Cloud — Pullrequests REST endpoints](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/): `pullrequests` and PR operations.
4. [Bitbucket Data Center REST API — Intro (v11.0 reference)](https://developer.atlassian.com/server/bitbucket/rest/v1100/intro/): `/rest/api/1.0` URI, authentication, and `nextPageStart` pagination.
5. [Bitbucket Data Center — Project API](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-project/): `projects/{projectKey}/repos`.
6. [Bitbucket Data Center — Repository API](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-repository/): branches, commits, webhooks, repository data, and supporting modules.
7. [Bitbucket Data Center — HTTP access tokens](https://confluence.atlassian.com/bitbucketserver/http-access-tokens-939515499.html): authentication methods, permissions, and token stewardship.

## 18. Key Takeaways

**Bitbucket Cloud API 2.0** starts at **`https://api.bitbucket.org/2.0`** and typically identifies repositories by **workspace + repo_slug**, PRs via **`pullrequests`**, and pagination via **`next`**. **Bitbucket Data Center API** resides at a **custom hostname/context**, typically **`/rest/api/1.0`** or **`/rest/api/latest`**, identifies repositories by **projectKey + repositorySlug**, PRs via **`pull-requests`**, and pagination via **`isLastPage/nextPageStart`**. The number `1.0` in Data Center is **not Cloud 1.0** and `latest` is not a Cloud URL. When writing an integration, confirm the exact product and version, use dedicated least-privilege credentials, parse schemas properly, monitor errors, and test operations in an authorized environment. **Understanding both APIs cannot be replaced by swapping hostnames or altering a path segment.**

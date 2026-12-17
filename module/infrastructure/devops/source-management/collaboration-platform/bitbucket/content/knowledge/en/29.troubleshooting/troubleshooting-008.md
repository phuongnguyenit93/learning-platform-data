# Troubleshooting REST API Responses Returning 401, 403, 404, or 429

## 1. Lesson Objectives

The Bitbucket REST API supports automating repository listing, creating pull requests, checking build statuses, managing webhooks, retrieving commit details, and Jira/CI integrations. When requests fail, the HTTP status code is the first signal for classifying the cause.

Four common codes carry general meanings:

- **401 Unauthorized:** request is unauthenticated or credentials are invalid/expired.
- **403 Forbidden:** principal was identified, yet the action is denied due to scope, permission, policy, or service conditions.
- **404 Not Found:** endpoint or resource was not found at the requested address.
- **429 Too Many Requests:** requests exceeded rate limits or hit throttling.

Do not apply a single rigid interpretation across all Bitbucket versions. **Bitbucket Data Center** REST documentation describes certain cases of missing resource permissions returning 401, whereas 403 can relate to license limits or actions lowering a user's permission level. **Bitbucket Cloud** has distinct API tokens, OAuth scopes, and rate limits.

This lesson belongs to the **Troubleshooting** chapter of the `COLLABORATION_BITBUCKET` module. API failures can disrupt PR creation bots, branch automation, webhook consumers, repository reporting, pipelines, or migration tooling.

After this lesson, you will be able to:
- Distinguish 401, 403, 404, and 429 in Bitbucket REST APIs.
- Identify whether requests call Bitbucket Cloud or Bitbucket Data Center.
- Inspect Basic authentication, Bearer tokens, OAuth, and Personal Access Tokens.
- Distinguish account API tokens from workspace/project/repository access tokens.
- Match token scopes against endpoints and effective user permissions.
- Check workspace slugs, project keys, repository slugs, API versions, and context paths.
- Analyze JSON error responses, response headers, and request IDs.
- Handle Cloud rate limits via queues, pagination, caching, and exponential backoff.
- Distinguish Cloud rate limiting from 429s returned by reverse proxies or gateways in Data Center.
- Build reproducible investigation workflows and gather sufficient evidence for Atlassian Support.

> **Scope:** Focuses on Bitbucket Cloud 2.0 and Bitbucket Data Center REST APIs. Error codes can differ by endpoint, version, reverse proxy, SSO, plugin, or gateway. Always check API documentation for the exact running version and inspect the actual response body.

## 2. First Step: Identify Platform and Request Details

Before changing tokens or permissions, record the exact request.

### 2.1. Distinguish Cloud and Data Center

| Platform | Typical API base URL | Common identifiers |
| --- | --- | --- |
| Bitbucket Cloud | `https://api.bitbucket.org/2.0` | workspace slug, repository slug, UUID |
| Bitbucket Data Center | `https://host/context/rest/api/latest` | project key, repository slug |
| Data Center without context path | `https://host/rest/api/latest` | project key, repository slug |

Example read repository endpoints:

```text
# Bitbucket Cloud
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}

# Bitbucket Data Center
GET https://bitbucket.example.com/rest/api/latest/projects/{projectKey}/repos/{repositorySlug}
```

Do not guess API URLs by altering browser UI URLs. Browser repository pages and API endpoints follow different path structures.

### 2.2. Collect Request Context

| Field | Example | Why needed |
| --- | --- | --- |
| Platform | Cloud / Data Center | Auth, scopes, rate limits, and error mappings differ |
| HTTP method | GET / POST / PUT / DELETE | Endpoint may not support the method used |
| API endpoint | `/2.0/repositories/...` | Detect wrong path or API version |
| HTTP status | 401 / 403 / 404 / 429 | Classify error |
| Response body | JSON error or HTML | Separate Bitbucket errors from proxy/SSO errors |
| Response headers | `WWW-Authenticate`, `Retry-After`, `X-RateLimit-*` | Diagnose auth and throttling |
| Timestamp | UTC timestamp | Correlate server logs and rate windows |
| Request ID | `error.id` if present | Helpful when filing Atlassian Support tickets |
| Token type | API token / OAuth / access token / PAT | Verify exact authentication method |
| Principal | user/service account/token | Determine permissions and rate-limit identity |

Never post tokens, passwords, cookies, or Authorization headers into tickets, chat, or public logs. Redact credentials before sharing requests.

### 2.3. Capture Responses Safely with `curl`

Cloud example using an account API token:

```bash
# Set environment variables in a secure shell session:
export ATLASSIAN_EMAIL="developer@example.com"
export BB_API_TOKEN="replace-with-secret"

curl --silent --show-error --include \
  --user "$ATLASSIAN_EMAIL:$BB_API_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}"
```

Data Center example using a Personal Access Token:

```bash
export BB_DC_USER="api-user"
export BB_DC_PAT="replace-with-secret"

curl --silent --show-error --include \
  --user "$BB_DC_USER:$BB_DC_PAT" \
  --header "Accept: application/json" \
  "https://bitbucket.example.com/rest/api/latest/projects/{PROJECT}/repos/{repo-slug}"
```

These are illustrative examples; how username/PAT are passed depends on token type and Data Center version. Use HTTPS. Do not enable verbose tracing where Authorization headers could be logged. If `curl -v` is necessary, treat output as sensitive data and scrub credentials before sharing.

## 3. Understanding HTTP Codes by Platform

### 3.1. General Diagnostic Table

| Code | Bitbucket Cloud | Bitbucket Data Center | First step |
| --- | --- | --- | --- |
| 401 | Wrong/expired credential, missing auth, or invalid token | Auth missing or failed; per REST docs, some resources also use 401 when user lacks permission | Check scheme, identity, token, and expiry |
| 403 | Missing scope, missing workspace/project/repository permission, or policy block | Can relate to license limits or actions reducing permission levels; check endpoint docs | Compare permissions, scopes, policies, and licenses |
| 404 | Endpoint or resource does not exist/not found | Entity, project, or repository does not exist; or wrong context path | Check URL and resource identifiers |
| 429 | Cloud API rate limit or throttling | Check reverse proxy, gateway, WAF, plugins, or environment throttling | Inspect headers, logs, and reduce request rate |

HTTP codes are only a classification starting point. Response bodies, endpoint documentation, and platform logs pinpoint the exact root cause.

### 3.2. Data Center Has Distinct 401/403 Semantics

Bitbucket Data Center REST API documentation specifies:
- **401:** authentication was not attempted, authentication failed, or authentication succeeded yet the user lacks necessary permissions for the resource.
- **403:** certain actions are forbidden due to exceeding licensed user limits or lowering the authenticated user's permission level.
- **404:** the entity, project, or repository containing that entity does not exist.

Therefore, if Data Center returns 401 while credentials appear valid, do not immediately create a new token. Check which permission the endpoint requires, the user's permissions, and the response body. Similarly, 403 does not automatically mean the user lacks repository read access.

## 4. Handling 401 Unauthorized

401 indicates the request failed authentication. Causes typically involve credentials, token types, usernames, auth headers, expiry, or proxy/SSO settings.

### 4.1. Check the Authentication Header

Common forms:

```http
Authorization: Basic <base64(username:token)>
Authorization: Bearer <access-token>
```

Do not use web login username/password in place of an API token when the platform requires tokens. Basic and Bearer are not freely interchangeable: use the scheme supported by the token/endpoint.

### 4.2. Bitbucket Cloud: API Tokens for Basic Authentication

Effective **June 9, 2026**, API tokens are the only supported method for Basic authentication against the Bitbucket Cloud REST API. App passwords stopped being creatable on September 9, 2025 and are no longer appropriate for current APIs.

For account API tokens:
- Basic auth username is the **Atlassian account email**.
- Password is the **API token** created with Bitbucket scopes.
- Do not use Bitbucket username, token name, or Atlassian login password as Basic auth username/password.
- The token needs scopes matching the endpoint.
- API tokens have expiration dates; create a new token if expired or if scopes must change.

Example:

```bash
curl --include --user "$ATLASSIAN_EMAIL:$BB_API_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}"
```

If the API returns 401:
1. Verify the exact email of the account that generated the token.
2. Verify the token is scoped to Bitbucket and neither expired nor revoked.
3. Verify the token includes required scopes.
4. Create a new token if the old one was lost or lacks scopes; existing token secrets and scopes cannot be viewed or edited post-creation.
5. Update the secret in CI/CD or secret manager.
6. Re-test with a lightweight GET request to confirm.

API tokens cannot log in to the Bitbucket web UI. Do not use an account token as a web password.

### 4.3. Bitbucket Cloud: Bearer Tokens and OAuth

Bitbucket Cloud also supports Bearer authentication for eligible tokens:

```bash
curl --include \
  --header "Authorization: Bearer $BB_ACCESS_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}"
```

If using OAuth:
- Confirm the access token has not expired.
- Confirm the token was issued by the right OAuth consumer/client.
- Confirm consumer scopes cover the endpoint's required permissions.
- When an access token expires, use the refresh token per OAuth flow to obtain a fresh access token.
- Never send the refresh token to API resource endpoints; refresh tokens belong only at the token endpoint.

Atlassian documentation notes OAuth access tokens expire after two hours. Upon expiration, APIs return 401; refresh tokens obtain new access tokens without requiring interactive user login every time.

### 4.4. Bitbucket Cloud: Distinguishing Token Types

| Token type | Attached to | When appropriate |
| --- | --- | --- |
| Account API token | One Atlassian account | Scripts or integrations acting under user permissions |
| Repository access token | One repository | Bots needing access only within a single repository |
| Project access token | One project | Automation accessing repositories inside a project |
| Workspace access token | One workspace | Automation scoped to a granted workspace |

Repository/project/workspace access tokens are not account API tokens. Access tokens bind to resources, have dedicated privilege scopes, and appear as the token's own principal inside Bitbucket. They cannot log in to the web UI and cannot manage all permission APIs.

When 401 occurs, confirm the token belongs to the right repository/project/workspace, that the resource still exists, and that the token was not revoked when a repository changed workspaces or was deleted.

### 4.5. Bitbucket Data Center: PATs and Authentication

In Bitbucket Data Center, Personal Access Tokens (PATs) can replace passwords for Git over HTTPS or REST APIs where supported by version and settings.

Check:
- Token belongs to the right user.
- Token is neither expired nor revoked.
- Token carries permissions matching the resource.
- User is not disabled or locked out.
- Basic auth is not blocked by instance policy.
- SSO, reverse proxy, or authentication gateway does not strip the Authorization header.
- URL uses the exact HTTPS scheme and context path.

If the instance enforces SSO or proxy auth, test from the same network using an administrator-approved client and compare with the API request. Never disable SSO or security policies just to make requests pass.

### 4.6. 401 Troubleshooting Checklist

- [ ] Confirmed Cloud vs. Data Center.
- [ ] Confirmed URL and endpoint are accurate.
- [ ] Confirmed Authorization header is sent.
- [ ] Confirmed Basic/Bearer matches token type.
- [ ] Verified email/username.
- [ ] Checked token expiry/revocation.
- [ ] Checked Cloud API token scopes or Data Center PAT permissions.
- [ ] Checked OAuth access token expiry/refresh.
- [ ] Checked proxy, SSO, TLS, and header forwarding.
- [ ] Inspected response body and timestamped logs.

## 5. Handling 403 Forbidden

403 typically means the request reached the platform yet was denied. In Bitbucket Cloud, inspect scopes and resource permissions. In Data Center, read the specific message because 403 can also relate to licensing or actions reducing permission levels.

### 5.1. Separating Token Scopes and User Permissions

These two layers are independent:
- **Token scope:** limits which API operations the token may perform.
- **User/resource permission:** limits what the principal may do in a workspace, project, or repository.

A broadly scoped token cannot exceed the user's permissions. Conversely, an Admin user whose token lacks a required scope will still be denied.

Examples:
- User has repository Read, yet token only carries user profile scope.
- Token carries repository write scope, yet is attached to a different repository.
- User has repository access, yet pull request endpoints require dedicated PR scopes.
- Access token carries repository read scope yet lacks PR write scope.

### 5.2. Inspecting Bitbucket Cloud API Token Scopes

For account API tokens, select scopes matching the endpoint under least privilege. Illustrative permission groups include:

| Need | Illustrative API token scope |
| --- | --- |
| Read repository | `read:repository:bitbucket` |
| Write repository | `write:repository:bitbucket` |
| Read pull requests | Pull requests: Read |
| Create/update pull request | Pull requests: Write |
| Read pipelines | Pipelines: Read |
| Manage webhooks | Webhooks: Read/Write |

Permission names and groups must be checked against the current API token permissions page and endpoint reference. Never guess scopes from endpoint names.

For repository/project/workspace access tokens, privilege scopes use different naming such as `repository`, `repository:write`, `pullrequest`, `pullrequest:write`, `webhook`, `pipeline`, or `runner`. Do not mechanically copy account API token scopes to access tokens or OAuth consumers.

### 5.3. Checking Resource Permissions

Verify the principal holds permissions to:
- Access the workspace.
- Read or write the project.
- Read/write the repository.
- View or edit pull requests.
- Manage webhooks.
- View/run pipelines or runners.
- Perform specific actions such as merging, branch restrictions, or project administration.

Compare using a user/token with known permissions. If an admin request succeeds while the service account receives 403, the cause likely lies in scopes, resource permissions, or token association.

### 5.4. Data Center: Checking Permissions and Licenses

For Data Center:
- Read endpoint documentation for mandatory permissions.
- Check the user's project/repository permissions.
- Confirm the token does not request higher permissions than the user holds.
- Verify license user limits and licensed user status.
- Check whether the action lowers the authenticated user's permission or removes the last administrative privilege.
- Check whether policies or plugins intercept the endpoint.

Do not fix 403 by granting Global Admin to a bot. Find the minimum permission required by the API function.

### 5.5. Example 403 Investigation

Suppose automation calls:

```http
POST /2.0/repositories/acme/platform/pullrequests
```

and receives 403. Check sequentially:
1. Does the token have pull request write scope?
2. Does the token have access to repository `acme/platform`?
3. Does the user/token have permission to create PRs on that repository?
4. Do the source branch and destination branch exist and remain visible?
5. Does the endpoint require extra permissions or merge policy conditions?
6. Does the JSON response include `message`, `detail`, or `fields` explaining the rejection?

If the same token calls GET repository successfully while POST PR returns 403, that does not prove the token has PR write access. Reading a repository and creating a PR are two distinct capabilities.

### 5.6. 403 Troubleshooting Checklist

- [ ] Read response body and endpoint documentation.
- [ ] Checked token scopes for the exact token type.
- [ ] Confirmed token binds to the right resource.
- [ ] Checked user/group permissions across workspace, project, and repository.
- [ ] Checked permission inheritance and branch restrictions.
- [ ] Checked dedicated permissions for PRs, webhooks, pipelines, runners, or projects.
- [ ] For Data Center, checked license limits and endpoint messages.
- [ ] Compared with a confirmed minimal-privilege user/token.
- [ ] Avoided granting broad Admin permissions just to mask the error.

## 6. Handling 404 Not Found

404 can mean the endpoint does not exist or the resource was not found. In Bitbucket, common causes include wrong workspace slug, project key, repository slug, context path, or API version.

### 6.1. Verify URL by Platform

Cloud:

```text
https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}
```

Data Center:

```text
https://bitbucket.example.com/{context}/rest/api/latest/projects/{PROJECT}/repos/{repo-slug}
```

Check:
- Was a web UI URL mistakenly used instead of an API URL?
- Is `/2.0` or `/rest/api/` missing?
- Does Data Center have a context path such as `/bitbucket`?
- Is the project key spelled accurately?
- Is the repository slug accurate?
- Was the workspace slug renamed or did the repository move workspaces?
- Does the API resource exist in the running version?

### 6.2. Distinguish Slug, Display Name, and UUID

Display names are not always endpoint identifiers.

| Identifier | Meaning |
| --- | --- |
| Workspace slug | Workspace identifier in Cloud URLs |
| Repository slug | Repository identifier in paths |
| Repository name | Display name, which can differ from slug |
| Project key | Project key in Data Center |
| Repository UUID | Unique Cloud API identifier, useful when names/slugs change |

When a repository is renamed or moved to another workspace, scripts hardcoding old slugs can return 404. If automation stores UUIDs, API lookups can resolve updated mappings instead of guessing slugs.

### 6.3. Check API Version and Endpoint

Bitbucket Cloud REST API 2.0 uses the `/2.0` prefix. Some legacy resources belonged to API 1.0, yet older endpoints should not be assumed supported.

Bitbucket Data Center typically uses `/rest/api/latest` or a specific API version. `latest` resolves to the newest API supported by the instance, yet features and endpoints vary across Data Center versions. Consult the REST reference for the instance's exact version.

Calling the wrong HTTP method typically warrants inspecting 405 Method Not Allowed rather than 404. If a resource is absent in that version or the path is malformed, 404 may appear.

### 6.4. Distinguish 404 from Insufficient Permissions

Some systems or endpoints intentionally avoid revealing the existence of private resources to unauthorized principals. Therefore, never conclude a resource was deleted solely from a 404 response.

How to verify:
1. Call the exact same endpoint with a confirmed administrator account.
2. Open the resource in the UI with that same account.
3. Confirm workspace/project/repository existence.
4. Compare endpoints and identifiers against API responses containing `self` links or UUIDs.
5. Check permissions of the original principal.
6. Inspect server logs if using Data Center.

If the admin also receives 404, prioritize checking paths, resource lifecycle, versions, and context paths.

### 6.5. Example Data Center Repository Lookup

```bash
# Check the project first:
curl --include --user "$BB_DC_USER:$BB_DC_PAT" \
  "https://bitbucket.example.com/rest/api/latest/projects/{PROJECT}"

# Then check the repository:
curl --include --user "$BB_DC_USER:$BB_DC_PAT" \
  "https://bitbucket.example.com/rest/api/latest/projects/{PROJECT}/repos/{repo-slug}"
```

If the project endpoint returns 200 yet the repository endpoint returns 404, inspect repository slug, project membership, repository status, and endpoint path.

## 7. Handling 429 Too Many Requests

429 indicates requests exceeded limits or hit throttling. Distinguish Bitbucket Cloud's rate-limit policy from limits configured in Data Center infrastructure.

### 7.1. Bitbucket Cloud Rate Limits

Bitbucket Cloud enforces a rolling one-hour window. Per Atlassian documentation:
- Unauthenticated requests are metered by IP.
- Authenticated requests are metered by user ID or the identity matching the auth method.
- Anonymous requests are limited to 60 requests/hour.
- API endpoints have differing limits; current docs list repository data groups at 1,000–10,000 requests/hour depending on conditions and scaled rate limits.
- Limits and page sizes may change over time.

Do not assume 1,000 or 10,000 applies to every endpoint. Endpoint, token type, plan, and auth method affect actual limits.

### 7.2. Scaled Rate Limits

Per current Atlassian documentation, scaled rate limits for eligible API groups require:
- Workspace on Standard or Premium.
- At least 100 paid users.
- Using a workspace, project, or repository access token, or a Forge app using programmatic `asApp` access.

The boost adds 10 requests/hour per paid user above 100, capped at 10,000 requests/hour for applicable endpoint groups. This is conditional; not every token or endpoint receives the higher ceiling automatically.

Some responses include headers:
- `X-RateLimit-Limit`: total allowed requests per hour, not remaining requests.
- `X-RateLimit-Resource`: resource group under scaled limits.
- `X-RateLimit-NearLimit`: `true` when remaining requests drop below 20%.

Monitor these headers when returned by an endpoint. Do not assume they appear on all endpoints or all token types.

### 7.3. Bitbucket Data Center Returning 429

Never apply Cloud quotas to Data Center. When Data Center returns 429, check:
- Reverse proxy or API gateway.
- WAF/load balancer.
- Plugins or integrations enforcing rate limiting.
- Ingress/service mesh throttling policies.
- Proxy and Bitbucket application logs.
- `Server`, `Via`, `Retry-After`, and custom headers.

If the response body is proxy HTML rather than Bitbucket JSON, the request was likely blocked before reaching the REST resource. Identify the layer emitting 429 before modifying the API client.

### 7.4. `Retry-After` and Exponential Backoff

When receiving 429:
1. Read `Retry-After` if present in response headers.
2. Otherwise, wait incrementally using exponential backoff.
3. Add random jitter so multiple clients do not retry in lockstep.
4. Cap retry attempts and set an overall timeout.
5. Enqueue requests rather than tight-loop retrying.
6. Monitor 429 rates and wait durations.
7. Never blindly retry mutating requests without knowing whether the prior attempt succeeded.

Conceptual backoff example:

```text
attempt 1 -> wait 1 second
attempt 2 -> wait 2 seconds
attempt 3 -> wait 4 seconds
attempt 4 -> wait 8 seconds
attempt 5 -> wait 16 seconds
...
Apply jitter and a maximum wait.
Respect Retry-After when supplied.
```

These values are illustrative, not a mandatory Atlassian retry schedule. If systems continuously hit 429, reduce concurrency and adjust workloads rather than merely increasing retry counts.

### 7.5. Reducing Request Rates

- Paginate properly instead of reloading full lists every loop.
- Cache infrequently changing metadata such as project/repository details.
- Use batching or endpoints returning embedded objects where supported.
- Poll resources only when changes matter; increase polling intervals.
- Queue requests and bound concurrency.
- Pace POST/PUT/DELETE calls; Atlassian Support recommends spacing mutative requests by at least roughly one second to avoid rate limits.
- Avoid multiple pipelines or bots hitting the same endpoint under one shared identity.
- Watch `X-RateLimit-NearLimit` where available.
- Follow `next` or `nextPageStart` pagination links instead of repeatedly querying the same page.

Do not create multiple tokens or accounts merely to evade rate limits. Design workloads and identities within permission, audit, and organizational boundaries.

## 8. Reading Response Bodies and Headers

### 8.1. Bitbucket Cloud REST API 2.0

API 2.0 standardizes error responses as JSON:

```json
{
  "type": "error",
  "error": {
    "message": "Short description",
    "fields": {
      "fieldName": [
        "Validation message"
      ]
    },
    "detail": "Additional explanation",
    "id": "unique-error-id",
    "data": {
      "extra": "Endpoint-specific information"
    }
  }
}
```

Field meanings:
- `message`: concise description; always present.
- `fields`: field-level validation info, common on POST/PUT.
- `detail`: further explanation when supplied.
- `id`: unique error identifier in Bitbucket logs; keep this when contacting Support.
- `data`: endpoint-specific extra details.

Do not capture only the HTTP status. Error IDs and details help Atlassian locate the exact log entry.

### 8.2. Data Center Responses

Data Center response bodies vary by REST resource and version. Some endpoints return JSON errors; others return short strings or HTML from proxies/SSO.

Save:
- HTTP status.
- `Content-Type`.
- Redacted response body.
- `WWW-Authenticate` if present.
- `X-Request-Id` or request identifier if supplied by proxy/server.
- Server/application version.
- Timestamp and endpoint.

If `Content-Type` is `text/html` when JSON was expected, check whether the request redirected to a login page, reverse proxy, or error page.

### 8.3. Inspecting Headers Without Leaking Tokens

Use `curl -i` to inspect response headers and bodies. Never enable traces capturing Authorization in shared logs. Before sharing output, redact:
- `Authorization`.
- `Cookie`/`Set-Cookie`.
- API tokens, PATs, OAuth access/refresh tokens.
- Personal emails or usernames if unnecessary.
- URLs containing query secrets or signed URLs.

## 9. Separating Authentication Errors from Request Errors

Not every 4xx error is an auth or permission issue.

| Code | Common meaning | Investigation path |
| --- | --- | --- |
| 400 Bad Request | Missing fields, malformed JSON, or invalid parameters | Request body, schema, and field validation |
| 401 Unauthorized | Authentication failed or Data Center-specific resource case | Credentials, tokens, permissions per endpoint |
| 403 Forbidden | Action denied | Scopes, resource permissions, policy, license |
| 404 Not Found | Endpoint/resource not found | URL, slug, project key, version, context path |
| 405 Method Not Allowed | HTTP method unsupported by endpoint | GET/POST/PUT/DELETE and API reference |
| 409 Conflict | Conflicting resource state | Version, PR state, duplicate resource, concurrent update |
| 415 Unsupported Media Type | Unsupported `Content-Type` | `application/json` if required by endpoint |
| 429 Too Many Requests | Rate limit/throttling | Queues, backoff, headers, proxy logs |
| 5xx | Server or infrastructure error | Status page, logs, controlled retries, and Support |

Example POST/PUT JSON requiring proper headers:

```bash
curl --request POST \
  --header "Authorization: Bearer $BB_ACCESS_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data '{"title":"Example pull request"}' \
  "https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests"
```

The body above illustrates headers and JSON submission only; actual endpoints require complete schemas such as source/destination branches and title. Consult endpoint references before sending requests.

## 10. Pagination and Polling to Avoid 429

### 10.1. Bitbucket Cloud Pagination

Cloud REST APIs typically return a `next` URL when more pages remain. Follow that URL until `next` is absent; do not manually increment page numbers when endpoints use cursor or URL paging.

Logic pattern:

```text
response = GET first_page

while response.next exists:
    process(response.values)
    response = GET response.next
```

Never re-fetch the first page on every iteration or set oversized page sizes beyond endpoint limits.

### 10.2. Data Center Pagination

Many Data Center endpoints use `start`, `limit`, `isLastPage`, and `nextPageStart`.

Logic pattern:

```text
start = 0

repeat:
    page = GET endpoint?start=start&limit=100
    process(page.values)

    if page.isLastPage:
        stop

    start = page.nextPageStart
```

Verify exact response schemas because not all endpoints share identical pagination formats.

### 10.3. Sensible Polling

Bad pattern: a bot polls the API every second to check pipelines or PRs even when nothing changed.

Optimizations:
- Use webhooks when events fit and delivery/retries are reliable.
- If polling is unavoidable, increase intervals based on state and elapsed wait.
- Filter using `updated_on`, `status`, or cursors to query only deltas.
- Cache static metadata.
- Stagger schedules across multiple bots.
- Implement circuit breakers when 429/5xx rates climb.

Webhook management operations also have API quotas. Never replace polling by repeatedly creating/deleting webhooks.

## 11. Step-by-Step Diagnostic Procedure

Apply this procedure to every incident:

1. **Identify platform:** Cloud or Data Center, version, and API base URL.
2. **Minimal reproduction:** a low-risk read GET request.
3. **Record request:** method, endpoint, query parameters, `Content-Type`, and timestamp.
4. **Inspect status/body/headers:** capture error message, error ID, and rate-limit headers.
5. **Verify identity:** token type, principal, and expiry.
6. **Verify authorization:** token scopes and resource permissions.
7. **Verify identifiers:** workspace, project, repository, slug, UUID, and context path.
8. **Check infrastructure:** proxy, SSO, WAF, network, and TLS.
9. **Check load:** request rate, concurrency, polling, and pagination.
10. **Make one controlled change:** fix one suspected cause at a time.
11. **Re-run request:** hit the same endpoint and record results.
12. **Document conclusion:** root cause, fix, owner, and preventive measures.

Never change token, permissions, URL, and proxy simultaneously. If a request succeeds after multiple simultaneous edits, you lose root-cause clarity and risk recurring failures.

## 12. Real-World Incident Examples

### 12.1. PR Creation Bot Receives 401

**Symptom:** CI job calls POST to create a pull request and gets 401.

**Investigation:**
- Confirmed API is Bitbucket Cloud.
- Script still uses a Bitbucket username and legacy App password.
- Currently, REST API Basic auth requires Atlassian account email and an API token.
- Newly created token lacked the `Pull requests: Write` scope.

**Remediation:**
1. Create a new API token with minimal required scopes.
2. Store the token in the CI secret store.
3. Set the Atlassian account email as username.
4. Use the token as password in Basic auth.
5. Test GET repository first.
6. Then run POST PR with a valid body.
7. Revoke old credentials and update the runbook.

### 12.2. GET Repository Succeeds yet POST PR Returns 403

**Symptom:** automation reads repository metadata yet cannot create PRs.

**Possible causes:** token has only repository read scope, lacks PR write scope, or the principal lacks needed permissions.

**Remediation:**
- Cross-check PR endpoint against the token permission reference.
- Add required PR write scope to the token.
- Confirm user/token permissions on the repository.
- Check source and destination branches.
- Test POST on a test repository.
- Keep token privileges minimal.

### 12.3. Private Repository Returns 404

**Symptom:** API returns 404 while an administrator sees the repository in the UI.

**Possible causes:**
- Script uses an outdated workspace slug.
- Repository moved workspaces or changed slug.
- Token lacks permission to read the resource.
- API URL mistakenly uses repository display name instead of slug.

**Remediation:**
- Open the repository as admin and verify slug/workspace.
- Retrieve the self URL/API link from UI/API.
- Call the same endpoint with an approved admin token.
- Compare service account permissions.
- Fix the mapping in automation.

### 12.4. Repository Reporting Job Receives 429

**Symptom:** nightly job enumerates thousands of repositories and commits, then hits 429.

**Possible causes:**
- Job repeatedly queries initial pages.
- Multiple workers hit repository endpoints under one shared identity.
- Polling occurs too frequently.
- No queue or caching exists.

**Remediation:**
- Follow pagination links properly.
- Persist cursors/checkpoints.
- Reduce concurrency.
- Cache project/repository metadata.
- Add exponential backoff and jitter.
- Monitor rate-limit headers.
- Partition jobs by workspace or time without exceeding per-resource limits.

### 12.5. Data Center Returns 403 After License Change

**Symptom:** certain administrative REST API calls return 403 after a license or user-limit change.

**Investigation:**
- Read response body and endpoint documentation.
- Check current license and licensed user counts.
- Check whether the operation reduces the principal's administrative privileges.
- Inspect Bitbucket application logs at matching timestamps.

**Remediation:** resolve license or permission state per administrative documentation. Do not grant extra repository permissions to users if the actual cause is a license limit.

## 13. Logging, Monitoring, and Escalation

### 13.1. Minimum Recommended Logging

Each API call in automation should log:
- UTC timestamp.
- Service/job name and version.
- HTTP method and secret-free endpoint.
- Status code.
- Duration.
- Retry count.
- Error message and error ID if present.
- Principal/token label without the token value.
- Workspace/project/repository identifier.
- Rate-limit headers if returned.

Never log:
- Raw Authorization headers.
- API tokens/PATs/OAuth tokens.
- Cookies/session IDs.
- Passwords or private keys.
- Payloads containing source code or sensitive data unless required.

### 13.2. Metrics to Monitor

| Metric | Purpose |
| --- | --- |
| Request count by endpoint/status | Spot frequently failing endpoints |
| 401 rate | Detect token expiry or credential regressions |
| 403 rate | Detect scope/permission/policy changes |
| 404 rate | Detect slug drift or wrong endpoints |
| 429 rate | Detect quota exhaustion/throttling |
| Request latency p50/p95/p99 | Detect performance degradation |
| Retry count and retry success | Verify backoff effectiveness |
| Token expiry date | Proactively rotate credentials |
| Pagination pages processed | Detect jobs failing to finish datasets |
| Webhook delivery failures | Monitor event-driven integrations |

Alert on abnormal spikes in 401/403/404/429 rates relative to baseline, not solely on a single failed request.

### 13.3. When to Contact Atlassian Support

Escalate when:
- Requests use accurate endpoints, auth, and permissions yet fail repeatedly.
- Multiple users or workspaces fail concurrently.
- Broad 5xx or widespread service disruptions occur.
- Data Center REST API behaves inconsistently with version documentation.
- Cloud rate limiting cannot be explained by workload and headers.
- An error ID or request needs lookup in backend logs.

Prepare:
1. Product: Bitbucket Cloud or Data Center.
2. Data Center version/build if applicable.
3. Endpoint and HTTP method.
4. UTC timestamp and timezone.
5. Status code and redacted response body.
6. Relevant response headers.
7. Error ID/request ID.
8. Token type and scopes (never send token values).
9. Checked principal and permissions.
10. Minimal reproduction steps.

## 14. Hands-On Lab: Investigating All Four Error Codes

### 14.1. Context

A DevOps team operates automation for workspace `acme-platform`. On the same day, the team receives four errors:

| Incident | Request | Response |
| --- | --- | --- |
| A | Cloud GET repository | 401 |
| B | Cloud POST create PR | 403 |
| C | Data Center GET repository | 404 |
| D | Cloud bulk GET commits | 429 |

### 14.2. Part A — Investigating 401

The current token is stored in the pipeline. Determine:
- Is the token an API token, OAuth, or access token?
- If using Cloud Basic auth, what must the username be?
- Is the token expired or missing scopes?
- Which GET endpoint can validate credentials before running POST?

Write up the root cause conclusion and secret update steps without exposing tokens.

### 14.3. Part B — Investigating 403

GET repository succeeds, yet POST create PR is rejected.

Check:
- Repository and PR scopes.
- User/service account permissions.
- Whether the token belongs to the right workspace/repository.
- Whether source/destination branches are valid.
- Which `message`, `detail`, or `fields` appear in the response body.

Propose minimal permissions enabling the bot to create PRs.

### 14.4. Part C — Investigating 404

Data Center URL used:

```text
https://bitbucket.example.com/rest/api/latest/projects/PLAT/repos/backend-service
```

The UI shows the repository exists. Check:
- Does the instance use a context path?
- Is the project key accurate?
- Did the repository slug change?
- Does the token/user have access?
- Does the API version support the resource?
- Does an admin request return 200?

### 14.5. Part D — Investigating 429

A job loops across 10 workers and each worker continuously polls the commit list.

Propose:
- Pagination strategy.
- Queue/concurrency limits.
- Caching.
- Backoff and jitter.
- How to log rate-limit headers.
- How to determine which quota applies to the token/identity.
- Circuit-breaker conditions to halt the job and prevent further load.

### 14.6. Incident Report Template

```text
Incident ID: [id]
Product: [Cloud / Data Center]
Version: [version if applicable]
Timestamp UTC: [time]
HTTP method: [GET / POST / PUT / DELETE]
Endpoint: [sanitized path]
Status: [401 / 403 / 404 / 429]
Response message: [sanitized]
Error ID: [id or none]
Auth method: [API token / OAuth / access token / PAT]
Principal: [service account or token label]
Scopes/permissions checked: [list]
Resource identity checked: [workspace/project/repo]
Headers: [relevant response headers]
Proxy/gateway involved: [yes/no/unknown]
Root cause: [cause]
Resolution: [action]
Validation: [request/test and result]
Preventive action: [monitoring/runbook]
Owner: [role]
```

## 15. Self-Check Questions

1. Why must Cloud vs. Data Center be identified before interpreting error codes?
2. How do 401 and 403 differ in typical Cloud scenarios?
3. Why might the Data Center REST API return 401 when a user lacks resource permissions?
4. When can 403 in Data Center relate to licensing?
5. Effective June 9, 2026, which credentials does Basic authentication use with the Cloud REST API?
6. How does an account API token differ from a repository access token?
7. Why can an Admin user still receive HTTP 403 from an API call?
8. Does repository Read scope automatically permit reading pull requests?
9. When does an OAuth token need refreshing?
10. What causes can lead an endpoint to return 404?
11. Why can display names and repository slugs differ?
12. How does a Data Center context path affect API URLs?
13. Why should you not conclude a repository was deleted solely from a 404?
14. Over what time window are Cloud rate limits calculated?
15. What rate limit applies to anonymous requests per current documentation?
16. Which plan/user/token conditions are required for scaled rate limits?
17. Does `X-RateLimit-Limit` mean remaining requests or total limit?
18. Why shouldn't Cloud quotas be applied to Data Center?
19. Upon receiving 429, how should `Retry-After` and exponential backoff be used?
20. Why shouldn't POST/DELETE requests be retried blindly?
21. How do pagination and caching reduce 429 errors?
22. Which fields must be recorded for Atlassian Support escalations?

## 16. Completion Checklist

- [ ] I identify whether the API belongs to Bitbucket Cloud or Data Center.
- [ ] I record method, URL, status, body, headers, and timestamp.
- [ ] I know 401 usually points to authentication yet must account for Data Center endpoint semantics.
- [ ] I authenticate Cloud using Atlassian email + API token when using Basic auth.
- [ ] I know App passwords are no longer an appropriate method for current Cloud REST APIs.
- [ ] I distinguish API tokens, OAuth tokens, repository/project/workspace access tokens, and Data Center PATs.
- [ ] I verify token expiry, scopes, and resource associations.
- [ ] I verify user/group permissions at workspace, project, and repository levels.
- [ ] I know 403 can relate to scopes, permissions, policies, or licensing.
- [ ] I check workspace slug, project key, repository slug, UUID, and context path upon 404.
- [ ] I do not conclude a resource was deleted based solely on 404.
- [ ] I distinguish Cloud API rate limits from throttling in Data Center.
- [ ] I know Cloud rate limits use a rolling one-hour window and vary by resource.
- [ ] I track `X-RateLimit-Limit`, `X-RateLimit-Resource`, and `X-RateLimit-NearLimit` where available.
- [ ] I implement queues, pagination, caching, concurrency limits, and exponential backoff.
- [ ] I do not blindly retry mutations or leak tokens in logs.
- [ ] I retain error IDs/request IDs and required evidence for Support.
- [ ] I maintain runbooks for handling 401, 403, 404, and 429 in automation.

**Conclusion:** Effective REST API troubleshooting starts by identifying the exact product, request, and principal. For 401, verify credentials and authentication scheme; for 403, cross-check token scopes, resource permissions, and policies; for 404, verify endpoints and resource identifiers; for 429, reduce load and apply controlled retries. Bitbucket Cloud and Data Center differ in specifics, so consult documentation for your exact platform/version and preserve response evidence for reproducible diagnosis.

## Official References

- [The Bitbucket Cloud REST API — Authentication methods and errors](https://developer.atlassian.com/cloud/bitbucket/rest/intro/)
- [API tokens — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens/)
- [Using API tokens — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/)
- [API token permissions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/)
- [Use OAuth on Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-oauth-on-bitbucket-cloud/)
- [API request limits — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/api-request-limits/)
- [Bitbucket Cloud Rate Limit Troubleshooting](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-rate-limit-troubleshooting/)
- [Getting 401 HTTP error when using Basic authentication with Bitbucket Cloud REST APIs](https://support.atlassian.com/bitbucket-cloud/kb/getting-401-http-error-while-authenticating-to-bitbucket-cloud-rest-apis/)
- [The Bitbucket Data Center REST API — Authentication and errors](https://developer.atlassian.com/server/bitbucket/rest/v1004/)
- [Personal access tokens — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver076/personal-access-tokens-1026534797.html)
- [Bitbucket Cloud REST API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/)

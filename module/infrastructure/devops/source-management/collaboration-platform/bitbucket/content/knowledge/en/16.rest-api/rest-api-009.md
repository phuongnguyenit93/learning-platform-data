# Handling Permission Errors, Rate Limits, and Backoff Retries

A Bitbucket integration may work fine during testing yet fail as the number of repositories, pull requests (PRs), or pipelines grows. The most common failures are not just URL typos: **401/403** signals incorrect authentication or permissions; **429** indicates rate limits were reached; **5xx** can reflect transient service or infrastructure outages; and **409** typically requires re-reading state before proceeding. If an application immediately retries failed requests, it can worsen the condition, trigger account lockouts, or create duplicate resources.

This lesson belongs to the **REST API** chapter of the **`COLLABORATION_BITBUCKET`** module. While organizing collaboration across workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security, a solid API client must **classify errors before retrying**, respect Bitbucket Cloud quotas or Data Center rate-limiting policies, and log enough detail to investigate without exposing credentials.

> **Scope:** This lesson covers Bitbucket Cloud REST API 2.0 and Bitbucket Data Center REST API. Cloud enforces quotas per resource and authenticated identity over a sliding time window; limits can change. Data Center can enable administrator-configured token-bucket rate limiting. No single number, header, or wait time applies uniformly across every endpoint, service plan, and version.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish authentication errors, authorization errors, request errors, state conflicts, rate limits, and server errors.
2. Handle **401 Unauthorized** and **403 Forbidden** by inspecting credentials, scopes, repository/project/workspace permissions, and policies.
3. Recognize **429 Too Many Requests**, understand how Bitbucket Cloud counts requests, and how Data Center protects instances.
4. Design retries with **exponential backoff, jitter, max retry counts, and total elapsed time limits**.
5. Decide which operations are safe to retry and which require re-reading state before resending.
6. Reduce unnecessary requests using pagination, webhooks, caching, and concurrency coordination.
7. Monitor response headers, rate-limit logs, and operational metrics.
8. Protect tokens, pipelines, runners, and webhooks while handling API errors.

## 2. Classify Errors Before Acting

HTTP status is only the first signal. Always inspect the **response body, headers, target endpoint, credential type, and caller permissions** before drawing conclusions.

| Code/Status | Common meaning | Initial handling direction |
| --- | --- | --- |
| **200/201/202/204** | Request succeeded; 202 may mean accepted for asynchronous processing. | Verify resource content/state; do not parse body on 204. |
| **400 Bad Request** | Missing parameter, malformed JSON, invalid value, or wrong context. | Fix request/payload; do not resend verbatim. |
| **401 Unauthorized** | Credential missing, invalid, expired, or rejected. Some Data Center endpoints may also return 401 for authenticated callers lacking permission. | Check scheme, token, expiry, endpoint, and required permissions. |
| **403 Forbidden** | Caller denied due to scope, permission, policy, or product condition. | Check scopes/permissions/plan/branch policies; retrying unchanged permissions is usually futile. |
| **404 Not Found** | Wrong endpoint, resource does not exist, or invisible to caller. | Check host, context path, workspace/project/repository/ID, and read access. |
| **405 Method Not Allowed** | HTTP method unsuitable for endpoint. | Check API reference and change method. |
| **409 Conflict** | Operation conflicts with current state. | Re-GET resource, resolve state, then attempt the appropriate action. |
| **415 Unsupported Media Type** | Content-Type not supported by endpoint. | Use the right format, typically `application/json` when required by the API. |
| **429 Too Many Requests** | Exceeded rate limit/quota or blocked by instance request limiter. | Stop bursting, wait per guidance, reduce load, and retry under control. |
| **500/502/503/504** | Server, gateway, upstream service error, or temporary overload. | Bounded retries with backoff if operation is safe; monitor incidents. |
| **Timeout/DNS/TLS** | Request timed out or failed to establish connection. | Determine whether the request could have reached the server; never blindly resend write commands. |

### 2.1. Do Not Equate 401 with 403 Across All Versions

In Bitbucket Cloud, **401** usually indicates invalid/missing/expired credentials; **403** usually indicates the caller lacks the required scope/permission or the endpoint rejects that authentication method.

Data Center REST documentation notes **401** can appear when unauthenticated, authentication fails, or an authenticated user lacks the required permission. **403** is also used for forbidden actions, such as exceeding license limits or downgrading user permission levels. Therefore, when operating Data Center, read the messages inside the error array and the specific endpoint's Responses section rather than applying one generic HTTP table across all resources.

Source: [Bitbucket Data Center REST API — Errors & Validation](https://developer.atlassian.com/server/bitbucket/rest/v1004/).

### 2.2. Reading Response Bodies and Headers Safely

Some Data Center errors return bodies shaped like:

~~~json
{
  "errors": [
    {
      "context": "name",
      "message": "The name should be between 1 and 255 characters.",
      "exceptionName": null
    }
  ]
}
~~~

Cloud typically has its own error envelope, e.g., error type and message fields. Exact schemas depend on the endpoint. Log:
- HTTP status and method.
- Endpoint path stripped of tokens, sensitive queries, and private data.
- Request ID / correlation ID if supplied in the response.
- Timestamp, retry count, and duration.
- Error code, context, or secret-sanitized message.

Never write Authorization headers, cookies, API tokens, webhook secrets, or full payloads containing source/private data into logs.

## 3. Authentication and Permissions: Handling 401/403

### 3.1. Ordered Verification Steps

When receiving 401/403, verify sequentially:

1. **Right product and host:** Cloud uses `https://api.bitbucket.org/2.0/...`; Data Center uses the instance hostname/context path and corresponding REST endpoint.
2. **Right credential type:** OAuth Bearer, API token Basic, resource access token, Data Center HTTP access token, or another endpoint-supported mechanism.
3. **Right header/scheme:** do not send an API token as OAuth Bearer if documentation requires Basic; do not send DC tokens to Cloud.
4. **Token still valid:** check expiry, revocation, rotation, and OAuth refresh.
5. **Scopes:** does the credential have the required scopes for the endpoint?
6. **Resource permissions:** does the caller have access on the target workspace/project/repository/PR?
7. **Additional policies:** are branch restrictions, merge checks, licensing, IP allowlists, SSO, or proxies rejecting the call?
8. **Specific endpoint:** does the operation documentation require additional permissions or disallow a credential type?

### 3.2. Bitbucket Cloud: API Tokens, OAuth, and Access Tokens

Common cases:

| Credential | Common submission method | Frequent mistakes |
| --- | --- | --- |
| **Atlassian API token** | HTTP Basic: username is Atlassian email, password is API token. | Using Bitbucket username, token name, or account password instead of email/token. |
| **OAuth 2.0 access token** | `Authorization: Bearer <access_token>` to `https://api.bitbucket.org`. | Expired token, improper refresh, missing scope, or sent to wrong host. |
| **Workspace/project/repository access token** | Bearer per token/endpoint docs; scopes and permissions bound to resource. | Using token on wrong repository/workspace or insufficient scopes. |
| **App password** | Deprecated for new integrations; from 09/06/2026 no longer usable for Basic REST API per Atlassian notice. | Legacy client still sending username/app password and getting 401. |

OAuth access tokens expire; in OAuth flows with refresh tokens, on a successful refresh the server issues a **new refresh token** and the old one must be replaced per workflow. Never infinitely reuse an already-consumed refresh token. If using a personal API token that expired or was revoked, provision a new credential per policy; an API token is not an OAuth refresh token.

Source: [Bitbucket Cloud REST API — Authentication methods](https://developer.atlassian.com/cloud/bitbucket/rest/), [Atlassian Support — 401 with Basic authentication](https://support.atlassian.com/bitbucket-cloud/kb/getting-401-http-error-while-authenticating-to-bitbucket-cloud-rest-apis/).

### 3.3. Bitbucket Data Center

Data Center supports authentication methods based on instance version/configuration; documentation lists HTTP Basic (over SSL), OAuth, HTTP cookies, and HTTP access tokens. On error:
- Verify the token belongs to the **right instance** and right user/project/repository.
- Verify the token is still valid and not revoked.
- Verify username/scheme for the token type. For some project/repository HTTP access tokens, Data Center guidance uses username `x-token-auth` with Basic Auth; do not assume this rule applies to every token type.
- Verify the URL has the proper context path.
- Check user/token permissions on the endpoint.
- Inspect logs and error responses; avoid repeatedly retrying invalid credentials, which may trigger account lockout/CAPTCHA protections on the instance.

Docs: [Bitbucket Data Center — Authentication](https://developer.atlassian.com/server/bitbucket/rest/v1100/intro/).

### 3.4. When Not to Retry

- **401:** do not resend the same invalid credential. If an OAuth token is refreshable, refresh once via the valid flow and retry once. If still failing, stop and fix the credential.
- **403:** do not loop retries; verify scopes, permissions, licensing, branch policies, and auth type.
- **400/405/415:** fix request/method/content type first.
- **404:** verify host/path/ID and permissions; a missing resource will not magically succeed after sleeping.
- **409:** read current state and resolve the conflict; retrying the stale request usually conflicts again.

## 4. What Is Rate Limiting?

Rate limiting caps requests over a time interval or limits bursts to protect service stability. When exceeded, Bitbucket may return **429 Too Many Requests**. This does not necessarily mean the system is broken; a client may be sending too many requests, multiple workers may be polling together, or one token may be shared across too many integrations.

The two platforms use different models:

| Criterion | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| Mechanism | Quotas per resource and caller identity in a sliding time window. | Instance-side rate limiter can be enabled, typically using a token bucket. |
| Who configures? | Atlassian manages service quotas; eligible workspaces can receive scaled rate limits. | System Admin/Admin configures token buckets and exemptions. |
| Request counting | Anonymous by IP; authenticated by user ID, access token, or OAuth consumer depending on method. | When HTTP rate limiting is enabled, buckets apply per user on the instance/node. |
| Indicators | HTTP 429; some responses include quota headers. | HTTP 429; access logs contain `rate-limited` events, UI and JMX expose stats. |
| Remediation | Reduce polling/concurrency, paginate, use webhooks, use appropriate tokens, wait for quota recovery. | Throttle bursts, serialize calls, inspect logs/JMX, and tune instance settings appropriately. |

## 5. Bitbucket Cloud: Understanding Quotas and Headers

### 5.1. Sliding Time Window

Cloud measures requests over a **rolling one-hour window**, rather than resetting on a fixed clock hour. Accounting depends on request type:

- **Unauthenticated:** counted by IP address.
- **Personal Atlassian API token:** counted by user ID.
- **Workspace/project/repository access token:** counted per access token.
- **OAuth:** counted per OAuth consumer.

Current Atlassian documentation states anonymous requests are capped at **60 requests/hour**. Some API endpoint groups have a base quota of **1,000 requests/hour**; eligible workspaces may receive scaled rate limits increasing with paid seats up to a maximum cap under current policy. **Do not treat 1,000 as a fixed limit for every endpoint**: quotas and pagination limits vary by resource and service policy.

Atlassian's criteria for scaled rate limits include Standard/Premium plans, at least 100 paid users, and using workspace/project/repository access tokens or Forge programmatic access in supported ways. Increases scale with paid seats up to a ceiling. Check your workspace's latest quota page rather than hardcoding numbers into applications.

### 5.2. Quota Tracking Headers

Some endpoints return additional headers:

| Header | Meaning |
| --- | --- |
| `X-RateLimit-Limit` | Total requests permitted per hour for the applicable resource; **not** remaining requests. |
| `X-RateLimit-Resource` | Resource group subject to scaled rate limiting, e.g., `api`. |
| `X-RateLimit-NearLimit` | `true` when remaining quota drops below 20%, if returned by the endpoint. |

Not every endpoint or credential type returns all headers. When headers are absent, do not guess remaining quota by subtracting sent requests from the limit; the server may count across a resource group or shared identity.

Source: [Atlassian — API request limits](https://support.atlassian.com/bitbucket-cloud/docs/api-request-limits/).

### 5.3. Upon Receiving 429

1. Halt the API-calling loop immediately; do not retry right away.
2. Read the response body and headers; if `Retry-After` is present, honor the server-requested wait time.
3. If `Retry-After` is absent, use backoff with jitter and bounded retries.
4. Reduce concurrent requests, reduce polling, and increase page length within endpoint limits.
5. Use webhooks instead of polling for branch/PR/build events.
6. Cache infrequently changing data and refresh only on events or scheduled intervals.
7. Monitor `X-RateLimit-NearLimit` and `X-RateLimit-Limit` when provided by endpoints.
8. If errors persist, identify which token/user/OAuth consumer is consuming quota and check other integrations sharing it.

Atlassian recommends minimizing polling, paginating properly, making sequential calls instead of high-concurrency bursts, and pausing for a few seconds during heavy calling. For **mutative** requests like POST/PUT/DELETE, troubleshooting docs recommend at least one second between consecutive operations to improve reliability. This is operational guidance, not a fixed quota guarantee.

Source: [Atlassian — Bitbucket Cloud Rate Limit Troubleshooting](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-rate-limit-troubleshooting/).

## 6. Bitbucket Data Center: Token Bucket and Administrative Configuration

Data Center can enable rate limiting for HTTP requests using Basic or Bearer authentication, covering REST API and Git over HTTP. **Git over SSH has its own limiting mechanism**, separate from the HTTP counters described in this documentation.

### 6.1. How Does the Token Bucket Work?

Each user has a bucket:
- The bucket holds at most a set number of tokens, called **capacity**.
- Each HTTP request consumes one token.
- Tokens replenish at the **refill rate**.
- When the bucket empties, subsequent requests can receive 429 until tokens refill.

Bitbucket Data Center 10.3 documentation notes initial defaults when enabled of **capacity 60** and **refill 5 tokens/second**. These are illustrative defaults from that version's docs, not mandatory settings for every DC release or instance.

### 6.2. Observing Rate Limits

Administrators can:
- View the **Users rate limited in the past 24 hours** table on the Rate limiting settings page.
- Inspect the **Bitbucket access log**; each throttled user generates a `rate-limited` event.
- Use JMX metrics to track rate-limited request counts and users in the map.
- Review configured token bucket size, refill rate, and exemptions.
- Correlate 429 timestamps with automation runs, imports, polling, or webhook processing.

In a cluster, 10.3 documentation describes user buckets as residing **per node**. Thus, when requests traverse a load balancer, counters distribute across nodes; inspect logs/metrics across the entire cluster before drawing conclusions.

### 6.3. Managing Exemptions Carefully

Data Center supports exemptions to assign custom buckets or exempt users from rate limits. This is a sensitive administrative privilege:
- Never grant unlimited whitelisting to a bot simply because it sends too many requests.
- First optimize the client, pagination, queuing, and concurrency.
- If a custom tier is justified, document owner, reason, capacity/refill rate, and review date.
- Assess impact across cluster nodes.
- Revoke the exemption once the workload or incident concludes.

Disabling rate limiting instance-wide or granting unlimited exemptions is not a default fix; it weakens Bitbucket's self-protection against runaway automation bursts.

Source: [Atlassian — Improving instance stability with rate limiting (Data Center 10.3)](https://confluence.atlassian.com/bitbucketserver103/improving-instance-stability-with-rate-limiting-1822722388.html).

## 7. Backoff Retries: Exponential Backoff and Jitter

### 7.1. Exponential Backoff

Instead of retrying every 100 ms, wait time grows with failure count:

| Retry attempt | Example base wait time |
| --- | --- |
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| 5 | 16 seconds |

These are illustrative examples, not mandatory values. Basic formula:

`delay = min(maxDelay, baseDelay × 2^attempt)`

### 7.2. Jitter Prevents Many Clients Waking Up Simultaneously

If hundreds of runners hit 429 together and each waits exactly 8 seconds, they fire together again and cause a new burst. **Jitter** adds randomness to the wait time:

`wait = random(0, min(maxDelay, baseDelay × 2^attempt))`

When a response contains `Retry-After`, prioritize waiting at least the server-specified duration; jitter may be added on top of that point to desynchronize clients. Only use this header when actually present and validly formatted; general rate-limit docs do not promise every endpoint returns `Retry-After`.

### 7.3. Setting Retry Bounds

A policy must define:
- **Max attempts:** maximum number of retries.
- **Max elapsed time:** total time budget for a request/workflow.
- **Max delay:** cap on single wait duration.
- **Retryable status:** only potentially transient errors.
- **Safe operation:** operations that can be resent without duplicate side effects.
- **Cancellation:** stop retrying when the job is canceled or deadline expires.
- **Observability:** log attempt count, wait time, status, and request ID.

Never retry indefinitely. An API may return 429 for an extended period or 403 due to missing permissions; endless retries only amplify load and mask misconfigurations.

## 8. Deciding Which Operations Are Safe to Retry

Not every HTTP request can be resent unconditionally.

| Operation | When to retry? | Cautions |
| --- | --- | --- |
| **GET** reading repo/PR/branch | Safe to retry on 429/5xx/timeout with backoff. | Results may change between reads; handle pagination/cursors. |
| **HEAD** | Usually safe to retry. | Confirm the endpoint supports HEAD. |
| **PUT** updating same value/resource | Retry only if endpoint has idempotent semantics and payload/target remain unchanged. | Some APIs have side effects; check endpoint docs. |
| **DELETE** | May need to re-read to verify deletion. | Retry may return 404 after the first call succeeded. |
| **POST** creating PR/comment/webhook | Never blindly retry on timeout when unsure whether the server created it. | Risks duplicate resources; GET/list to verify first. |
| **Merge PR** or workflow actions | Never auto-retry solely due to client timeout. | PR may already be merged; inspect PR/commit state before acting again. |

### 8.1. Handling Timeouts After Write Requests

For example, a client sends POST to create a PR; the server may create the PR while the network drops the response. Resending POST immediately risks creating a second PR or hitting a conflict error.

Safe workflow:
1. Record endpoint, source/destination branches, and non-sensitive request details.
2. On timeout, **do not immediately resend** the create operation.
3. GET/list PRs in the repository and check for duplicates by source branch, destination branch, and identifying content.
4. If the PR already exists, capture that resource's ID/URL.
5. Only resend after confirming the prior request did not create the resource and the endpoint permits it.
6. Log reconciliation results.

If the API supports an idempotency key on a specific endpoint, follow its documentation. Do not invent an `Idempotency-Key` header assuming Bitbucket understands it if the operation does not support it.

## 9. Retry Algorithm Pattern

The following pseudocode shows the decision order. `send`, `refreshCredential`, `retryAfter`, and `sleep` are application implementation functions, not Bitbucket APIs:

~~~text
attempt = 0
credentialRefreshed = false

while attempt <= MAX_RETRIES:
    response = send(request)

    if response is successful:
        return response

    if response.status == 401:
        if credential can refresh and not credentialRefreshed:
            refreshCredential()
            credentialRefreshed = true
            continue
        stop and report authentication failure

    if response.status == 403:
        stop and report scope/permission/policy failure

    if response.status in [400, 404, 405, 409, 415]:
        stop or reconcile state according to endpoint

    if response.status == 429 or response.status in [500, 502, 503, 504]:
        if operation is not safe to retry:
            reconcile server state before another write
            stop if outcome is ambiguous

        delay = retryAfter(response) if present
        otherwise delay = exponentialBackoffWithJitter(attempt)

        if max elapsed time would be exceeded:
            stop and report retry budget exhausted

        wait(delay)
        attempt += 1
        continue

    stop and report unexpected response
~~~

A real client should distinguish:
- OAuth refresh tokens can mint new access tokens via the proper flow.
- Expired/revoked personal API tokens must be rotated via token management procedures; they cannot refresh like OAuth.
- Data Center HTTP access tokens require checking status and reissuance rules for the version.
- If refresh fails, stop; never loop requests with the stale credential.

## 10. Example Observing 429 with curl

You can use `curl` to save headers and body separately when diagnosing in an authorized environment:

~~~bash
API_URL="https://api.bitbucket.org/2.0/repositories/acme-engineering/payments-api"
HEADER_FILE="response-headers.txt"
BODY_FILE="response-body.json"

curl --silent --show-error \
  --dump-header "$HEADER_FILE" \
  --output "$BODY_FILE" \
  --write-out "HTTP %{http_code}\n" \
  --request GET \
  --url "$API_URL" \
  --header "Authorization: Bearer $BITBUCKET_OAUTH_TOKEN" \
  --header "Accept: application/json"
~~~

After the request:
1. Read the status code.
2. Check for `X-RateLimit-Limit`, `X-RateLimit-Resource`, and `X-RateLimit-NearLimit` if returned by the endpoint.
3. Check for `Retry-After` if present.
4. Read the error message in the body.
5. Never print tokens or Authorization headers to terminal logs.
6. If 429, reduce load before retrying.

This is a **single diagnostic request**; `curl` here does not build a full retry policy. In production, implement retries in the HTTP client layer with bounded attempts, jitter, deadlines, safe-method checks, and structured logging.

## 11. Reduce Requests Instead of Only Increasing Retries

Retries handle transient failures; designing to reduce baseline requests is far more sustainable.

### 11.1. Use Pagination Properly

When listing repositories, PRs, or commits:
- Increase page length within endpoint limits.
- Cloud: follow server-returned `next` links.
- Data Center: use `nextPageStart` and `isLastPage`.
- Do not re-fetch page one on every processing step.
- Persist cursors/resume checkpoints for long-running or interruptible jobs.

### 11.2. Use Webhooks Instead of Polling

If an integration only needs to know when PRs open/merge or branches change:
- Subscribe to exact webhook events.
- Verify signatures/secrets and request origin.
- Process events idempotently.
- Enqueue events to prevent webhook bursts from overwhelming downstream workers.
- Use GET APIs to fetch details when needed rather than polling every repository continuously.

Webhooks cut periodic polling calls, yet receivers still need controls for retries, duplicate deliveries, and out-of-order events.

### 11.3. Caching and Incremental Sync

- Cache slowly changing metadata such as repository descriptions or configurations.
- Fetch only PRs/commits created or updated since a valid checkpoint.
- Set TTLs for display data that does not require real-time accuracy.
- Use ETag/conditional requests if supported by the endpoint.
- Never re-download raw files, archives, or full lists when only one resource is needed.
- Partition queues by workspace/repository so one overloaded project does not starve others.

### 11.4. Coordinating Concurrency

- Limit concurrent requests per credential/resource.
- Use a rate-limited queue instead of letting many workers fire independently.
- For write operations, introduce pacing delays and ordering controls.
- Use webhooks to wake workers when events arrive.
- Avoid sharing one personal token across dozens of unrelated integrations; each application needs a scoped credential with an owner.
- Never create multiple identities/tokens solely to evade quotas; use proper application access token types, minimal scopes, and legitimate quotas.

## 12. Operating Rate Limits on Data Center

### 12.1. Investigating 429

When Data Center returns 429:
1. Record the user/token making the request and timestamp.
2. Check the rate-limited users table on the Rate limiting page.
3. Inspect the access log for `rate-limited` entries.
4. Check JMX metrics for cluster-wide analysis.
5. Check whether multiple concurrent jobs or tight API loops are running.
6. Review bucket capacity/refill rate and user exemptions.
7. Throttle the client before considering instance configuration changes.

### 12.2. Considerations for Administrators

Rate limiting is a guardrail for instance health. When tuning:
- Assess CPU, database load, node count, and legitimate request volume.
- Adjust capacity/refill rate based on measurements, not a single noisy bot.
- Never grant unlimited exemptions to service accounts without formal review and approval.
- Check impact across the cluster and individual nodes.
- Document justification, approver, expiry date, and rollback plan.

**Note:** Data Center may enforce separate rate limits for Git SSH; do not assume raising HTTP buckets alters SSH limits. Consult documentation for your deployed version.

## 13. Integrating Bitbucket Pipelines, Runners, and Webhooks

CI/CD integrations easily cause request bursts:
- Every PR triggers multiple jobs, each calling APIs to list repos/PRs.
- Runners retry simultaneously after network recovery.
- Webhook receivers poll to confirm events instead of reading event payloads.
- Pipelines call APIs repeatedly inside every test loop.
- Many repositories share one OAuth consumer or token.

Mitigations:
1. Read metadata already available in pipeline variables (commit/repository) instead of re-GETting unnecessarily.
2. Call only endpoints needed by the job; do not list the entire workspace on every build.
3. Use webhooks/events to synchronize changes.
4. Partition queues by resource/credential and cap concurrency.
5. Retry with backoff + jitter; never blindly retry POST create PR/merge.
6. Protect tokens in secured variables/secret managers; never echo variables.
7. Self-hosted runners need timeouts, worker caps, and network controls.
8. On 429, allow jobs to stop or defer cleanly; never spin in infinite loops exhausting runner resources.

Webhooks and Pipelines belong to the same event ecosystem, yet a buggy webhook receiver can trigger request storms if it repeatedly queries the API to confirm status. Design queues, idempotency, and backoff on both sides.

## 14. Hands-On Exercise: Handling 401, 403, 429, and Retries

### 14.1. Context

The Payments team has workspace `acme-engineering`, repository `payments-api`, and a bot reading PRs to update a dashboard. Initially the bot used a personal credential; as concurrent PRs grew, jobs hit 401/403/429 and occasionally posted duplicate comments due to retries.

### 14.2. Tasks

1. Record the bot's provider, base URL, endpoints, HTTP methods, and credential type.
2. For 401, verify email/API token or OAuth Bearer, expiry, and scopes; never log credentials.
3. For 403, verify repository access, scopes, policies, and endpoint type; do not loop retries.
4. Simulate 429 with a mock/stub or test environment; record headers and body the client must inspect.
5. Design bounded exponential backoff + jitter and `Retry-After` support if present.
6. Implement paginated PR list GETs following only API-issued cursor/next tokens.
7. Replace continuous polling with webhooks for PR opened/merged events.
8. Route outbound requests through a queue and cap concurrency.
9. Simulate a timeout after POST comment; re-read state before resending to avoid duplicates.
10. On a Data Center test instance with rate limiting, inspect `rate-limited` logs, token buckets, and burst effects.
11. Confirm runners never print tokens and fork PR jobs do not receive unnecessary secrets.
12. Build a dashboard tracking 401/403/429/5xx by endpoint, credential alias, retry count, and wait duration.

### 14.3. Test Matrix

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| T1 | Cloud API token with wrong email or expired token | 401; stop with that credential and report auth failure. |
| T2 | Valid token lacking scope | 403 or corresponding endpoint error; guide scope/permission fix. |
| T3 | OAuth access token expired | Refresh once per flow; replace rotated access/refresh tokens. |
| T4 | Cloud API returns 429 | Stop burst, honor Retry-After if present, backoff and bounded retry. |
| T5 | Data Center bucket empty | 429; logs/metrics record rate-limited. |
| T6 | GET returns transient 503 | Retry with jitter within time budget. |
| T7 | POST create PR times out | Reconcile via GET before resending POST. |
| T8 | 409 when merging PR | Read PR/branch state and resolve conflict. |
| T9 | 400 from payload missing field | Fix payload; do not retry same body. |
| T10 | Webhook delivers duplicate event | Receiver handles idempotently without duplicate actions. |
| T11 | 100 runners calling concurrently | Queue/concurrency limiter dampens burst. |
| T12 | Token leaked in logs | Revoke/rotate, scrub logs, and audit blast radius. |

## 15. Common Troubleshooting Scenarios

| Symptom | Common cause | Resolution direction |
| --- | --- | --- |
| 401 after switching to API token | Using Bitbucket username instead of Atlassian email for Basic Auth API token, or wrong token. | Verify username/email, token, and scopes. |
| 401 appears only after an hour | OAuth access token expired. | Refresh via proper flow, store new refresh token, never reuse old one. |
| 403 despite GET repository succeeding | Credential has read only while endpoint needs write/admin, or another policy applies. | Check scopes and permissions for that exact operation. |
| 429 in pipeline waves | Many jobs share one user/OAuth consumer/token or poll aggressively. | Queue, cap concurrency, use webhooks, use properly scoped app tokens. |
| 429 even with low total requests | Quota counted per resource/token/user or another integration shares identity. | Inspect resource headers, credential type, and other callers. |
| Persistent 429 after retries | Client retrying too soon, unbounded retries, or rolling quota hasn't recovered. | Stop retrying, wait longer, audit usage. |
| DC returns 429 while Cloud does not | DC instance enabled its own token bucket; policies and capacity differ from Cloud. | Inspect Rate limiting page, access logs, and JMX. |
| Repeated 500/502/503 | Instance/gateway/database or upstream service overloaded. | Shed load, bounded retries, check health/logs, escalate to admin if prolonged. |
| Duplicate PRs/comments created | Blind retries after timeouts or lost responses. | Reconcile resources before resending; enforce client-side idempotency. |
| Pipeline timeout despite 200 API response | Runner/job taking too long processing response or downloading artifacts. | Separate HTTP duration from post-processing; check step timeouts. |
| API errors after token rotation | A worker still holds old secret or secret store failed to sync. | Synchronize rotation, restart jobs/caches, revoke old credential after verification. |
| 404 calling properly named endpoint | Wrong context path/host or caller lacks visibility into resource. | Check provider, URL, slug/ID, and permissions. |

## 16. Pre-Production Checklist for REST API Clients

**Authentication and permissions**
- [ ] Each integration has its own credential and owner.
- [ ] Uses the right Cloud or Data Center auth scheme.
- [ ] Scopes/permissions cover only required endpoints.
- [ ] Expiry, rotation, revocation, and refresh workflows exist.
- [ ] No tokens/cookies/secrets in source code, URLs, or logs.

**Rate limiting**
- [ ] Client handles 429 and quota headers when present.
- [ ] Implements backoff, jitter, max attempts, and max elapsed time.
- [ ] Enforces queue/concurrency limits and delays between write requests.
- [ ] Uses pagination, caching, and webhooks instead of polling.
- [ ] Cloud quotas understood per resource/identity; DC rate limiter verified on instance.
- [ ] Does not create multiple identities/tokens to evade quotas or grant unapproved unlimited exemptions.

**Retries and consistency**
- [ ] Retries only transient errors and safe operations.
- [ ] 401 refreshes at most per flow; 403/400/404 are never blindly retried.
- [ ] POST/merge/write operations reconcile state after timeouts.
- [ ] 409 is handled by re-reading state and resolving conflicts.
- [ ] Logs retry count, wait duration, endpoint, status, and request ID.

**CI/CD and operations**
- [ ] Pipelines/runners do not generate uncontrolled bursts.
- [ ] Webhook receivers authenticate events and handle duplicates.
- [ ] Secrets are never exposed to untrusted PR jobs.
- [ ] Dashboard monitors 401/403/429/5xx with rate-limit alerts.
- [ ] Runbook exists for quota exhaustion or DC user rate limiting.

## 17. Atlassian Reference Documentation

1. [Bitbucket Cloud — API request limits](https://support.atlassian.com/bitbucket-cloud/docs/api-request-limits/): request accounting, per-resource quotas, rolling windows, and scaled rate limits.
2. [Bitbucket Cloud — Rate Limit Troubleshooting](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-rate-limit-troubleshooting/): handling 429, reducing polling, pagination, webhooks, concurrency, and quota headers.
3. [Bitbucket Cloud REST API — Authentication methods](https://developer.atlassian.com/cloud/bitbucket/rest/): OAuth 2.0, API tokens, access tokens, and authentication methods.
4. [Atlassian Support — 401 with Basic authentication](https://support.atlassian.com/bitbucket-cloud/kb/getting-401-http-error-while-authenticating-to-bitbucket-cloud-rest-apis/): email/API token and Cloud auth failures.
5. [Bitbucket Data Center — Improving instance stability with rate limiting (10.3)](https://confluence.atlassian.com/bitbucketserver103/improving-instance-stability-with-rate-limiting-1822722388.html): token buckets, 429, access logs, JMX, and exemptions.
6. [Bitbucket Data Center REST API — Intro and Errors & Validation](https://developer.atlassian.com/server/bitbucket/rest/v1004/intro/): meaning of 400/401/403/404/405/409/415/500 and error responses.
7. [Bitbucket Data Center — HTTP access tokens](https://confluence.atlassian.com/bitbucketserver/http-access-tokens-939515499.html): token management and HTTP authentication.

## 18. Key Takeaways

**401/403 indicate authentication or permission issues; 429 indicates request rate limits; 5xx typically require transient-error handling; and 409 requires re-reading state.** Never apply one blanket retry policy to every status code. In Bitbucket Cloud, quotas depend on resource and credential type within a rolling window; watch headers when provided, use pagination/webhooks, and minimize polling/concurrency. In Data Center, admins can enable token buckets, observe 429s via access logs/JMX, and tune according to instance load. A safe client must enforce **bounded retries, exponential backoff, and jitter**, honor `Retry-After` when returned, retry only safely retryable operations, and reconcile write requests whose outcomes are uncertain. Protecting credentials, runners, and webhooks is mandatory for reliable REST API operations.

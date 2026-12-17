# Tracking Delivery History and Diagnosing HTTP Responses

> **Module:** `COLLABORATION_BITBUCKET` — collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, and code reviews; combining merge checks, Bitbucket Pipelines, webhooks, runners, and security to govern code changes and team releases.  
> **Chapter:** Webhook  
> **Scope:** **Bitbucket Cloud** repository webhooks. Menu paths, UI states, and operational limits are cross-checked against Atlassian Cloud documentation. Do not use Bitbucket Data Center's webhook *invocations* REST API in place of Cloud's request history UI. Repositories, URLs, and results below are illustrative lab data.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the Bitbucket Cloud webhook delivery cycle and the relationship between **event**, **delivery/request**, and **attempt**.
2. Turn on **Enable history** for a webhook, locate **View requests**, refresh with **Load new requests**, and inspect **View details**.
3. Distinguish HTTP **2xx**, **3xx**, **4xx**, **5xx**, **TIMEOUT**, and **NETWORK ERROR** from both sender and receiver perspectives.
4. Understand the **10-second** response limit, the automatic retry policy on **500–599** responses, and the risk of duplicate processing.
5. Correlate Bitbucket history with endpoint logs using `X-Request-UUID`, `X-Hook-UUID`, `X-Event-Key`, and `X-Attempt-Number`.
6. Diagnose missing events, failed authentication responses, reverse proxies, firewalls, TLS, oversized payloads, and asynchronous processing issues.
7. Build a monitoring, incident investigation, retry/idempotency, and controlled evidence-recording workflow without leaking secrets.
8. Practice on **test** repositories and receivers without affecting production pipelines or data.

## 1. What Is a Webhook, and What Questions Does Delivery History Answer?

A webhook is an **event-driven push notification** mechanism from Bitbucket Cloud to an HTTP endpoint configured by a repository admin. When an event occurs matching the triggers list (e.g., push, PR created, PR merged), Bitbucket sends an **HTTP POST** containing a JSON payload.

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant BB as Bitbucket Cloud
    participant RC as Webhook receiver
    participant Q as Queue / worker
    Dev->>BB: Push commit / merge PR
    BB->>RC: HTTP POST + headers + JSON body
    RC->>RC: Verify signature & format
    RC->>Q: Persist job to durable queue
    RC-->>BB: HTTP 202 Accepted
    Q->>Q: Run time-consuming tasks
    BB->>BB: Record request history / response
```

History records help separate questions that often get conflated:

- **Did the event actually happen in the repository?** For instance, was PR #42 actually merged?
- **Is the webhook subscribed to that event and currently Active?**
- **Did Bitbucket attempt to send the request?** Is there an entry in Request logs?
- **Did the network reach the receiver?** Is there an HTTP code or a NETWORK ERROR?
- **Did the receiver reply in time?** HTTP 2xx or TIMEOUT?
- **What did the receiver return?** Inspect response body/headers if available.
- **Did the downstream application actually finish the job?** Inspect the **queue, worker, and application logs**, not just HTTP 200.

**Key principle:** HTTP 200/202 proves the receiver responded at the protocol layer as designed; **it does not prove** CI ran, Jira updated, notifications were delivered, or a deployment succeeded.

## 2. Distinguishing Event, Request, and Attempt

These three concepts must be read separately to avoid miscounting and to investigate errors properly.

| Concept | Definition | Example |
| --- | --- | --- |
| **Event** | A change occurring in Bitbucket that matches a trigger | `pullrequest:fulfilled` after merge |
| **Webhook** | A subscription configuration with URL, triggers, secret, and state | `Notify CI Service` |
| **Delivery/request** | A notification Bitbucket attempts to send to the URL for an event | POST payload for PR #42 |
| **Attempt** | One transmission try of the same request, including initial and retries | Attempt 1 returns 503, attempt 2 returns 200 |
| **Response** | HTTP status, headers, and body returned by the target server | `202 Accepted` |
| **Downstream job** | Work executed by the receiver after accepting the event | Enqueuing a test job onto a queue |

```text
Event: PR #42 merged
    |
    +-- Webhook A: Notify CI
    |      Request UUID: request-abc
    |        Attempt 1: HTTP 503
    |        Attempt 2: HTTP 202
    |
    +-- Webhook B: Notify Chat
           Request UUID: request-xyz
             Attempt 1: HTTP 200
```

**This example is an illustrative flow**, not real UUIDs. One event can trigger multiple webhook subscriptions; one subscription can make multiple attempts for the same event. Therefore:

- **Two HTTP log lines do not necessarily mean two different Git events.**
- The same event can be resent; the receiver needs **idempotency**.
- Never use `X-Attempt-Number` alone as an event ID, because many distinct events all have attempt 1.

## 3. Prerequisites and Access Permissions

### 3.1. What Do You Need?

- A Bitbucket Cloud repository with appropriate admin permissions, e.g., `acme-engineering/checkout-api-training`.
- A configured webhook, e.g., `Notify CI (lab)` pointing to `https://receiver.example.org/bitbucket/events`.
- Permissions to configure/inspect Webhooks (in the UI, **repository admin** is typically the role that creates and manages webhooks).
- An HTTPS endpoint **actually reachable by Bitbucket Cloud** and operated by your team with authorization.
- Access to the receiver's access logs, reverse proxy logs, and application logs for correlation.
- An authorized test event such as pushing a commit to a **lab** branch or opening a lab PR.
- If using a webhook secret, the receiver securely has the same secret; never store secrets in repositories or paste them into docs.

### 3.2. Do Not Assume Permissions

Repository **Read** permission lets you read code but does not imply permission to modify Webhooks. Branch push rights do not guarantee viewing request history or secrets. If the Webhooks menu does not appear, check your role with a repository admin rather than requesting overly broad **workspace Admin** access.

### 3.3. Terms Not to Misuse

| Term | Proper understanding |
| --- | --- |
| `URL` | Endpoint accepting POSTs from Bitbucket, **not** an arbitrary webpage URL |
| `Secret` | Key used to verify HMAC; **not** a credential sent back to Bitbucket |
| `Active` | Subscription is enabled; does not prove the endpoint is healthy |
| `Triggers` | List of subscribed event keys; does not default to all events |
| `Request history` | Bitbucket's delivery log; does not replace receiver logs |
| `Test endpoint` | A team-controlled test receiver; avoid public URLs that could expose payloads |

## 4. Opening and Enabling Webhook Request History

Per Atlassian's official **Troubleshoot webhooks** documentation, the primary path is:

1. Sign in to Bitbucket Cloud and choose the right repository.
2. Next to the repository name, open **More actions (…) → Settings** or **Repository settings** depending on the UI.
3. Under **Workflow**, select **Webhooks**.
4. Locate the webhook to investigate by **Title**, target URL, and triggers.
5. In that webhook's actions, select **View requests**.
6. If you see **Enable history**, click it to start recording request logs.
7. Generate a test event **after** enabling history, such as pushing a commit to a lab branch.
8. Return to the log page and click **Load new requests** if new entries have not appeared yet.
9. Select **View details** on a log entry to inspect request/response data and attempts.

**Easy to miss:** history **may be off by default**. Per Atlassian, **Bitbucket starts recording new requests only after you click Enable history**. Do not expect enabling history to retrieve requests sent weeks earlier.

### What to Note When First Opening the Page

| Field in Request logs | Meaning |
| --- | --- |
| **Events** | Event type that triggered the webhook |
| **Request time** | Timestamp when the event/request was recorded |
| **Status** | HTTP status or error status of the delivery |
| **View details** | Opens request payload, headers, response, and attempts |
| **Load new requests** | Refreshes the list to show newly emitted requests |

UI labels may evolve, but the diagnostic logic stays the same. Do not confuse **View requests** with the **Manage webhook** edit screen used only to change URL/triggers.

Source: <https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/>.

## 5. Reading Request Details in Sequence

A log entry showing `Status=500` or `TIMEOUT` is only the initial clue. **View details** helps pinpoint the sender, receiving server, payload, and root cause.

### 5.1. Ordered Inspection Steps

1. **Which webhook?** Check URL, subscription, and `X-Hook-UUID`.
2. **Which event?** Check `X-Event-Key`, timestamp, repository, and changed object in JSON.
3. **Which request?** Record `X-Request-UUID` to correlate with the receiver.
4. **Which attempt?** Record `X-Attempt-Number` and attempt count in the details page.
5. **Did the sender receive an HTTP response?** Check HTTP status / TIMEOUT / NETWORK ERROR.
6. **What headers/body did the receiver return?** If the server responded, check Response headers and Response body.
7. **What did the receiver log?** Search by request ID, event key, and timestamp.
8. **How did downstream work go?** Check queue, worker, pipeline, and final destination.
9. **Was there duplicate processing?** Compare payload, event object ID, request UUID, and attempts.

### 5.2. Typical Tabs Shown

Per Atlassian, Request details can display:

- **Request Headers:** headers sent by Bitbucket.
- **Request Body:** JSON payload of the event.
- **Response Headers:** headers returned by the receiver.
- **Response Body:** content returned by the receiver.
- **Request attempts:** Bitbucket's transmission tries; each attempt can be inspected.

If the server **failed to return a response** due to a network error or timeout, **Response Headers** or **Response Body** may be absent. That does not mean Bitbucket never sent the request; check request attempts and access/network logs.

### 5.3. Useful Payload Fields

| Illustrative JSON field | Use |
| --- | --- |
| `repository.full_name` | Confirms which repository emitted the event |
| `actor` | Account associated with the event |
| `push.changes` | Ref/commit details in `repo:push` |
| `pullrequest.id` | Related PR ID in pull request events |
| `pullrequest.state` | PR state when supplied by the event |
| `pullrequest.links.html.href` | Opens the PR in the right repository |
| `date` or other metadata | Use only if actually present in that specific event's payload |

Never assume **every event shares the same JSON structure**. `repo:push` and `pullrequest:fulfilled` have different schemas; consult [Event payloads](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/) before writing receivers.

## 6. HTTP Headers Used for Log Correlation

Per Bitbucket Cloud **Event payloads** documentation, event requests carry key headers:

| Header | Value/meaning | How to use |
| --- | --- | --- |
| `X-Event-Key` | Event type, e.g., `repo:push` | Select the right handler |
| `X-Hook-UUID` | UUID of the webhook subscription | Identify which config sent it |
| `X-Request-UUID` | Request UUID | Correlate logs across both sides |
| `X-Attempt-Number` | Number of times Bitbucket has tried sending the payload | Distinguish initial delivery vs. resend |
| `X-Hub-Signature` | `sha256=<hex>` when a webhook secret is configured | Verify raw-body HMAC |
| `Content-Type` | Usually a JSON media type | Verify parser/request handling |

**`X-Hub-Signature` is meaningful only when the webhook is configured with an appropriate secret.** In practice additional headers may be present; never write a receiver assuming only five headers exist.

### Redacted Request Example

```http
POST /bitbucket/events HTTP/1.1
Host: receiver.example.org
Content-Type: application/json
X-Event-Key: pullrequest:fulfilled
X-Hook-UUID: {lab-hook-uuid}
X-Request-UUID: lab-request-uuid
X-Attempt-Number: 1
X-Hub-Signature: sha256=<hmac-hex-redacted>

{"repository":{"full_name":"acme-engineering/checkout-api-training"},
 "pullrequest":{"id":42,"state":"MERGED"}}
```

The payload above only illustrates key fields; it is **not the complete JSON** of a real event and does not carry a valid HMAC. When testing signatures, use the exact raw payload sent by Bitbucket, not re-formatted JSON like this example.

### Why Not Rely Solely on Timestamps?

Many webhooks can arrive within a single second; reverse proxies, queues, and log aggregators can lag or use different time zones. For tracing, prefer **request UUID + hook UUID + event key + timestamp**. If the receiver generates its own request ID, log the mapping to `X-Request-UUID` in access/app logs so both sides trace the same transaction.

## 7. Interpreting HTTP Statuses from the Receiver Perspective

**Status in Request logs** shows the HTTP communication result observed by Bitbucket. It does not speak for the entire downstream business workflow.

| Code/status | HTTP-level meaning | Likely causes | Next step |
| --- | --- | --- | --- |
| `200 OK` | Receiver accepted/processed per contract | Synchronous endpoint or receipt confirmation | Check downstream execution if any |
| `201 Created` | Resource created | Endpoint designed to return 201 | Verify the app actually created the intended resource |
| `202 Accepted` | Receiver accepted for later processing | Job enqueued onto queue | Check queue, worker, dead-letter, and retries |
| `204 No Content` | Processed, no response body | Receiver merely acknowledges | Valid if allowed by receiver contract |
| `301/302/307/308` | Redirect | Wrong path, HTTP→HTTPS, login gateway | Configure the **direct target URL**; do not rely on redirects |
| `400 Bad Request` | Receiver rejected format/schema | JSON parser or validation error | Compare request body against event contract |
| `401 Unauthorized` | Insufficient authentication | Bad HMAC, auth middleware, secret mismatch | Check auth mechanism and raw-body signature |
| `403 Forbidden` | Receiver denied authorization | Firewall/WAF/IP allowlist, ACL, auth policy | Inspect response headers, WAF/ACL, secret |
| `404 Not Found` | URL path has no handler | Wrong URL or route/deployment | Verify path, HTTP method, route prefix |
| `405 Method Not Allowed` | Endpoint disallows POST | Handler supports only GET | Allow POST on the exact route |
| `413 Payload Too Large` | Receiver/proxy rejects large body | Proxy/framework body limit | Check payload size; adjust approved limit |
| `415 Unsupported Media Type` | Receiver rejects Content-Type | Misconfigured parser | Check JSON content-type and middleware |
| `429 Too Many Requests` | Receiver rate-limiting | Overload/quota | Design backpressure; do not expect Bitbucket to retry like 5xx |
| `500 Internal Server Error` | Exception in receiver | Parser/handler/DB bug | Check error stack traces in app logs |
| `502 Bad Gateway` | Proxy got invalid response from upstream | Backend crashed/reset or proxy misconfigured | Check proxy + upstream |
| `503 Service Unavailable` | Service temporarily unavailable | Overload, maintenance, or proxy/network policy | Check health, firewall, upstream |
| `504 Gateway Timeout` | Proxy waited too long for upstream | Slow worker/DB | Separate request ingestion from background processing |
| **TIMEOUT** | Bitbucket got no response in time | Slower than 10 seconds, stalled connection | Measure latency, optimize ack/queue |
| **NETWORK ERROR** | Could not establish suitable connection | DNS, TLS, firewall, port, or routing | Check public endpoint and network logs |

**2xx codes generally mean the receiver accepted the HTTP request**; Bitbucket does not verify business task completion. Conversely, `500` does not prove no side effect occurred: the job may have been enqueued before the response failed—hence the need for **idempotency**.

**Never assume every non-2xx status is automatically retried by Bitbucket.** Atlassian explicitly documents retries for **HTTP 500–599**; other errors must be inspected and handled with appropriate recovery mechanisms.

## 8. Bitbucket Cloud Timeout and Retry Policy

This section is critical when reading an event with multiple attempts.

### 8.1. 10-Second Response Limit

Per Atlassian, if Bitbucket **does not receive a response after 10 seconds**, the request is treated as a **timeout**. In **Request details**, the response status for a client timeout may appear as **`-1`**.

Example:

```text
11:00:00 Bitbucket sends POST
11:00:00 Receiver verifies HMAC
11:00:01 Receiver calls analysis service taking 14 seconds
11:00:10 Bitbucket has no response yet -> TIMEOUT
11:00:15 Receiver finishes DB write, tries returning 200 too late
```

The receiver may finish processing **after the sender has already timed out**. Therefore, "TIMEOUT" does not prove the event was "dropped", and manual retries can cause duplicate processing.

### 8.2. Retries for HTTP 5xx

Per the Troubleshoot webhooks guide, if the **HTTP response status is 500–599**, Bitbucket **automatically retries up to two times** after the initial attempt (up to **three total attempts** in this case).

```mermaid
flowchart TD
    A["POST attempt #1"] --> S{"HTTP response?"}
    S -- "2xx" --> OK["No 5xx retry needed"]
    S -- "500-599" --> B["POST attempt #2"]
    B --> T{"HTTP response?"}
    T -- "2xx" --> OK
    T -- "500-599" --> C["POST attempt #3"]
    C --> U{"HTTP response?"}
    U -- "2xx" --> OK
    U -- "500-599" --> FAIL["Documented auto-retries exhausted"]
    S -- "4xx/3xx/TIMEOUT/NETWORK ERROR" --> OTHER["Investigate by error type; do not assume 5xx retry policy"]
```

**Do not guess an exact second-by-second retry schedule** from examples. Inspect **Request attempts** and timestamps in history. Seeing **two** attempts does not mean Bitbucket sent two separate business events.

### 8.3. How to Use `X-Attempt-Number`

The `X-Attempt-Number` header indicates the attempt number. Example server log:

```text
2026-12-15T08:00:00Z request_uuid=abc event=repo:push hook=hook-1 attempt=1 status=503
2026-12-15T08:00:05Z request_uuid=abc event=repo:push hook=hook-1 attempt=2 status=202
```

**This is an illustrative log only.** In practice, observe actual Bitbucket request UUIDs, as receiver formatting and request-ID attachment may differ. Regardless of whether log fields match across attempts, combine **hook + request + payload object ID/event** to build idempotency keys rather than trusting attempt numbers alone.

### 8.4. When to Return 200 vs. 202?

- **`200 OK`:** suitable if the endpoint finishes fast and satisfies its processing contract synchronously.
- **`202 Accepted`:** suitable when the endpoint has **authenticated and persisted the job to a durable queue** for asynchronous worker processing.
- **`4xx`:** suitable when the request is genuinely invalid or unauthenticated; never return a fake 200 to mask errors.
- **`5xx`:** suitable for transient failures preventing safe ingestion, understanding that Bitbucket may retry.

**Never return 202 before the durable queue accepts the job.** If the receiver only stores it in process memory and crashes, Bitbucket may see "Accepted" while the job is lost.

## 9. Designing a Fast-Responding Receiver Without Losing Events

A sound model decouples **delivery acknowledgment** from **business processing**:

```mermaid
flowchart TD
    IN["Receive webhook POST"] --> MAX["Check body size and Content-Type"]
    MAX --> HMAC["Verify X-Hub-Signature on raw body"]
    HMAC --> VALID{"Valid?"}
    VALID -- "No" --> REJ["HTTP 400/401"]
    VALID -- "Yes" --> ID["Read X-Request-UUID / event / object key"]
    ID --> DEDUP["Check idempotency key"]
    DEDUP --> QUEUE{"Durable queue write succeeded?"}
    QUEUE -- "No" --> ERR["HTTP 5xx so sender can retry"]
    QUEUE -- "Yes" --> ACK["HTTP 202 under 10 seconds"]
    ACK --> WORK["Worker processes, internal retry, records audit"]
```

A production receiver must define its **idempotency unit** clearly: e.g., webhook subscription UUID + request UUID (where appropriately stable) combined with event key and business entity. If two different subscriptions deliver the same event yet downstream work should execute once, key on **entity + action + version/commit**, keeping in mind that two legitimate update events can share a PR ID while carrying different changes.

### 9.1. Processing Pseudocode (Not a Complete Server)

```javascript
async function handleBitbucketWebhook(request) {
  const rawBody = request.rawBody;     // Original Buffer, not JSON-parsed or reformatted
  const signature = request.headers["x-hub-signature"];
  const event = request.headers["x-event-key"];
  const requestUuid = request.headers["x-request-uuid"];
  const hookUuid = request.headers["x-hook-uuid"];

  if (!verifyHmac(rawBody, signature, webhookSecret)) {
    return { status: 401, body: "invalid signature" };
  }

  const payload = JSON.parse(rawBody.toString("utf8"));
  const deliveryKey = makeStableKey(hookUuid, requestUuid, event, payload);

  // Atomic insert/uniqueness + durable queue: not an in-memory Set.
  const accepted = await durableQueue.enqueueOnce(deliveryKey, {
    event,
    requestUuid,
    payload: redactSensitivePayload(payload)
  });

  if (!accepted && !durableQueue.isAlreadyRecorded(deliveryKey)) {
    return { status: 503, body: "queue unavailable" };
  }

  return { status: 202, body: "accepted" };
}
```

The `verifyHmac`, `makeStableKey`, `durableQueue`, and `redactSensitivePayload` functions are **conceptual/pseudocode**, not runnable production code. The `enqueueOnce` call and duplicate check must be **atomic** with durable persistence; otherwise two concurrent requests can spawn duplicate jobs.

### 9.2. Separating Access Logs, App Logs, and Worker Logs

| Log location | Should contain |
| --- | --- |
| Reverse proxy/access | Time, route, HTTP status, latency, `X-Request-UUID` |
| Receiver | Event key, hook ID, auth pass/fail, idempotency outcome |
| Durable queue | Queue job ID, enqueue time, retry count |
| Worker/CI | Job ID, business object, start/end, outcome |
| Notification/deployment | Actual outcome, recipients, processed commit/PR |

If Bitbucket Request log shows **202** and the receiver access log shows **202**, yet the queue worker failed, that is an **internal post-ingestion processing failure**, not a Bitbucket webhook delivery failure.

## 10. Diagnosing Missing Entries in History

"No request seen" can have many causes; it does **not** always mean Bitbucket is experiencing an outage.

### 10.1. Outside-In Checklist

1. **Right repository?** Verify workspace/repo names in the UI.
2. **Does the webhook exist and is it Active?** Webhooks → find the exact Title/URL.
3. **Is the right trigger subscribed?** New webhooks often default only to **Repository push**, not all PR events.
4. **Did the event happen *after* history was enabled?** Check PR/commit/timestamps.
5. **Was history enabled before the event?** If not, enable it and trigger a new lab event.
6. **Did you click Load new requests?** Do not rely strictly on a stale open list.
7. **Was the payload too large?** Bitbucket Cloud has a **256 KB** limit.
8. **Is the webhook at the right subscription level and do you have view rights?** Repo vs. workspace/project differ.
9. **If still missing**, check system status notices and contact admins/Atlassian Support with redacted details.

### 10.2. 256 KB Payload Limit

Atlassian documents a **256 KB** maximum webhook payload. In some cases when a payload is too large, the webhook may **fail to trigger with no clear error** in logs—especially on commits with huge messages or large pushes. <https://support.atlassian.com/bitbucket-cloud/kb/webhook-fails-without-an-error-message/>

Therefore if:

- webhook is Active,
- trigger matches,
- history is enabled,
- the push occurred,
- yet no new log entry appears,

inspect the event characteristics and **payload size**. Do not arbitrarily rewrite history to "re-emit" ungenerated requests. If caused by overly long commit messages, adjust commit practices per team rules; avoid rewriting shared Git history without authorization.

### 10.3. Trigger Differs from Actual Event

| Action | Reference event key | Fires if subscribed only to `repo:push`? |
| --- | --- | --- |
| Push commit | `repo:push` | Yes |
| Create PR | `pullrequest:created` | No |
| Update PR | `pullrequest:updated` | No |
| Approve PR | `pullrequest:approved` | No |
| Merge PR | `pullrequest:fulfilled` | No |
| Decline PR | `pullrequest:rejected` | No |

In the UI, event names display friendly labels like "Merged" or "Declined", whereas `X-Event-Key` uses programmatic names like `pullrequest:fulfilled` and `pullrequest:rejected`. Never guess keys from display labels; check the [Event payloads](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/) page.

## 11. Diagnosing by HTTP Code and System Layer

### 11.1. HTTP 400/415: Bad Payload/Parser

**Symptom:** Request logs show an HTTP error code; receiver logs show JSON parse failure or unsupported media type.

Check:

- Do the path and method send POST to the right handler?
- Does the receiver read raw bytes before HMAC verification?
- Did middleware alter body encoding or `Content-Type`?
- Did the handler confuse `repo:push` and `pullrequest:created` schemas?
- Was the JSON body read completely within approved size limits?

**Never** fix this by removing signature verification to accept everything; log a redacted parser error to fix the root cause.

### 11.2. HTTP 401/403: Authentication or Access Policy

Possible causes:

- Webhook secret in Bitbucket and receiver drifted out of sync.
- Reverse proxy/API gateway requires an OAuth/Bearer token that Bitbucket is not configured to send legitimately.
- WAF/firewall blocks Bitbucket Cloud IPs.
- Webhook route requires a user session/cookie like a browser webpage.
- Receiver computes HMAC over parsed/reformatted JSON instead of raw body.

**Diagnosis:** inspect Response Headers/Body, reverse proxy/access logs, and auth middleware error codes. If the request never reaches the app, check gateway/WAF first. Never broaden permissions or turn off auth/TLS to "test" in production.

### 11.3. HTTP 404/405: Wrong Route or Method

- Webhook URL has a typo or missing `/api`/`/webhook` prefix.
- Reverse proxy rewrote the path incorrectly.
- Endpoint accepts only GET while Bitbucket sends POST.
- A recent deployment removed the old route before updating the webhook URL.

Send a test request **with no real data** to the lab environment and verify the POST endpoint is wired properly. Never rely on login redirects, as a webhook client is not a user browser.

### 11.4. HTTP 500/502/503/504: Application and Proxy Layers

- **500:** exception/bug, DB unavailable, schema mismatch.
- **502:** proxy received an invalid response from upstream.
- **503:** service unavailable, maintenance, connection/network policy.
- **504:** proxy/upstream timed out waiting.

For 5xx codes, Bitbucket may retry up to two times. Investigate both **attempts** and **idempotency** before manually replaying, as the first attempt may already have produced side effects.

### 11.5. TIMEOUT: No Response Within 10 Seconds

- Measure response time at the load balancer and endpoint.
- Trace by request UUID to see whether the bottleneck is auth, DB, external API, or queue.
- Move long tasks to a durable queue and return 202 once persisted.
- Do not raise internal timeouts to several minutes expecting Bitbucket to wait.
- Check whether the receiver finished processing late before retrying, to avoid duplicate actions.

### 11.6. NETWORK ERROR and TLS/DNS

- Domain name does not resolve publicly from Bitbucket's network.
- Endpoint has only a private IP or blocks inbound Internet traffic.
- Firewall/security group/ACL blocks the connection.
- HTTPS port is closed; proxy does not forward properly.
- Certificate expired, invalid, or missing intermediate chain.
- URL contains invalid characters or is improperly URL-encoded.

Use a valid TLS certificate from a trusted CA. Atlassian provides a **Skip certificate verification** option, **but disabling certificate checks is discouraged** due to server spoofing and man-in-the-middle risks. <https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/>

### 11.7. Source IP Addresses and Allowlists

Some organizations require allowlisting Bitbucket Cloud outbound IPs. **Do not copy IPs from outdated documents** without checking date and scope; consult the official guide **What are the Bitbucket Cloud IP addresses I should use to configure my corporate firewall?** and Atlassian's update schedule. When proxy errors mention `X-Squid-Error: ERR_CONNECT_FAIL 110`, inspect ACLs, ports, and routes to the server rather than disabling the entire firewall.

## 12. Verifying Webhook Signatures and Diagnosing HMAC Mismatches

Webhooks should have a strong random **Secret**. Bitbucket Cloud sends `X-Hub-Signature` formatted as `sha256=<hex>` per current documentation; the algorithm is indicated in the header value and may evolve over time.

### 12.1. Proper Verification Flow

1. Capture the **raw bytes of the request body** before parsing/beautifying JSON.
2. Read `X-Hub-Signature` and verify the algorithm prefix is supported by your app (currently `sha256`).
3. Use the subscription's secret to compute HMAC over the **raw bytes**.
4. Compare the received and expected signatures using a **constant-time** function.
5. Reject the request if the signature is missing or invalid per policy.
6. Only after authentication passes should you parse JSON and execute business logic.
7. Log the verification outcome **without** logging the secret or raw HMAC in ways that could be unnecessarily exposed.

### 12.2. Node.js Verification Function Example

```javascript
const { createHmac, timingSafeEqual } = require("node:crypto");

// rawBody is the original Buffer received from the HTTP request.
// secret is fetched from a secret manager, NEVER hardcoded in source.
function verifyBitbucketSignature(rawBody, signatureHeader, secret) {
  if (!Buffer.isBuffer(rawBody) || typeof signatureHeader !== "string") {
    return false;
  }
  const match = /^sha256=([0-9a-f]{64})$/i.exec(signatureHeader);
  if (!match || !secret) return false;

  const expected = createHmac("sha256", secret).update(rawBody).digest();
  const supplied = Buffer.from(match[1], "hex");
  return supplied.length === expected.length &&
         timingSafeEqual(supplied, expected);
}
```

This is a **standalone illustrative function** for checking HMAC, not a complete HTTP server. When integrating into Express or another framework, configure middleware to preserve the exact **rawBody bytes**; if middleware parses JSON and re-serializes with `JSON.stringify`, the bytes change and HMAC verification fails.

### 12.3. Common Causes of Signature Mismatch

| Cause | Symptom | Resolution |
| --- | --- | --- |
| Secret out of sync | HMAC always fails after rotation | Update both Bitbucket and receiver per procedure |
| Body parsed and re-serialized | Signature fails even though JSON looks identical | Use raw bytes before parsing |
| Wrong encoding | Unicode payloads produce mismatched HMAC | Preserve original UTF-8 bytes |
| Header read incorrectly | Case-sensitivity or wrong header name | Use case-insensitive header lookup |
| Reverse proxy mutates body | Signed and verified bytes differ | Check middleware/proxy and avoid mutating body |
| Standard string comparison | Side-channel risk | Use `timingSafeEqual`/constant-time comparison |

Never paste real webhook secrets into docs, Jira issues, PR comments, or public payload testing tools.

## 13. End-to-End Webhook Incident Investigation Workflow

Suppose a team uses webhook `Notify Release Service` when merging PRs.

### 13.1. Hypothetical Scenario

```text
Repository: acme-engineering/checkout-api-training
Webhook title: Notify Release Service
Endpoint: https://receiver.example.org/bitbucket/events
Trigger: Pull request merged (pullrequest:fulfilled)

PR #42 was MERGED at 09:00 UTC.
The release system did not create a corresponding job.
```

**Do not immediately conclude "Bitbucket didn't send it."** Investigate in order:

1. Open PR #42 to confirm it is genuinely MERGED in the right repository/branch.
2. Go to Repository settings → Webhooks, check the right subscription, Active status, and triggers.
3. Open View requests; verify history was enabled **before** 09:00 UTC.
4. Click Load new requests and filter/search around that timestamp.
5. Open View details and note event key, request UUID, hook UUID, and status.
6. If status is `503`, check the number of attempts and each attempt's outcome.
7. Search receiver access logs using the request UUID and timestamp.
8. If the receiver returned `202`, inspect queue jobs, worker jobs, and why no release was created.
9. If no logs exist at all, check event subscription, payload size, permissions/network, and consult admins.
10. Fix the bug at the exact failing layer, re-test in lab, and record evidence to close the incident.

### 13.2. Example Attempt Sequence

```text
09:00:00  Event pullrequest:fulfilled
09:00:01  Attempt 1 -> HTTP 503
09:00:04  Attempt 2 -> HTTP 503
09:00:09  Attempt 3 -> HTTP 202
09:00:10  Receiver queue has 1 job (deduplicated)
09:00:30  Worker finishes job and updates release system
```

Timings are illustrative only, **not Bitbucket's exact retry schedule**. The desired behavior is 3 attempts producing **only one business task** because the receiver deduplicated properly.

### 13.3. How to Record an Investigation Report

| Field | Illustrative example |
| --- | --- |
| Timestamp (UTC) | 2026-12-15 09:00 |
| Repo / webhook title | `checkout-api-training` / `Notify Release Service` |
| Event key | `pullrequest:fulfilled` |
| Hook UUID | Redacted or approved reference |
| Request UUID | Correlation ID |
| Request status | 503, 503, 202 |
| Attempts | 3 |
| Receiver response time | Per reverse proxy log |
| Business job ID | `release-job-xxx` |
| Root cause | Receiver DB pool exhausted; third attempt succeeded in queuing |
| Remediation | Fixed pool/health checks; added queue lag monitoring |
| Evidence | Restricted internal dashboard URL + time range |
| Owner / follow-up | Assigned owner and preventive action |

This is a **report template**, not a real production report. Never copy raw payloads containing user data or tokens into broadly accessible reports.

## 14. Stable Operations: Monitoring, Alerts, and Idempotency

### 14.1. Metrics to Track

| Metric | Purpose |
| --- | --- |
| HTTP 2xx response rate | Request ingestion availability |
| HTTP 5xx count | Transient errors that may trigger retries |
| TIMEOUT / NETWORK ERROR | Network and latency risks |
| P50/P95/P99 response time | Ensure ACKs stay well under the 10-second limit |
| Skipped duplicate deliveries | Verify idempotency is working |
| Queue backlog/age | Detect slow background processing despite fast ACKs |
| Dead-letter queue | Handle events that failed completion |
| Gap between received events and completed jobs | Spot downstream silent drops |

Never base an SLO solely on 2xx rates when downstream workers can fail. Configure alerts for **receiver down**, **queue lag**, **dead-letter growth**, and **missing expected webhook traffic** (calibrated to repository activity).

### 14.2. Internal Retries Differ from Bitbucket Retries

- **Bitbucket retry** resends the **delivery** per HTTP policy (such as 5xx).
- **Receiver retry** re-processes the **job** managed by the queue/worker.
- **Business retry** may retry notifications/deployments to third-party systems.

These three layers can multiply execution counts without deduplication/idempotency. Cap maximum retries, apply exponential backoff where suitable, and deduplicate by business key.

### 14.3. Relationship with Bitbucket Pipelines

Webhooks sent to external CI systems can trigger builds. **Built-in Bitbucket Pipelines** has its own triggers such as repository push/PR events; never assume every pipeline is triggered by a custom repository webhook. When CI fails to run, inspect **webhook logs if CI uses webhooks**, or **Pipelines build logs and `bitbucket-pipelines.yml`** if using native Pipelines triggers.

### 14.4. Protecting Secrets and Logs

- Use valid HTTPS; do not disable certificate verification in production.
- Verify `X-Hub-Signature` using a dedicated webhook secret.
- Store secrets in a secret manager or secured variables.
- Never log raw Authorization headers, cookies, credentials, customer emails, or full sensitive payloads in standard logs.
- Log **request UUID, event key, hook UUID, attempt, latency, and status**—enough to correlate without full payloads.
- Restrict log retention and access with redaction/retention policies.
- Never turn the webhook receiver into an open proxy or execute arbitrary actions from unverified JSON content.
- Never replay sensitive events through third-party tools without authorization.

## 15. Quick Troubleshooting Table for Common Scenarios

| Scenario | Clue to inspect | Next investigation |
| --- | --- | --- |
| Push occurred, no log entry | History, Active, triggers, payload size | Enable history before test, verify `repo:push`, 256 KB limit |
| PR merged, no webhook | Triggers only have Repository push | Select Pull request merged, test with a lab PR |
| Status `200`, notification didn't arrive | Receiver/queue logs | Check worker job and downstream, don't immediately blame Bitbucket |
| Status `202`, job lost | Durable queue/transaction | Did it ACK before queue commit? |
| Status `401` | Auth middleware, HMAC | Sync secret, raw body, policy |
| Status `403` | WAF/firewall/API gateway | Permissions, allowlist, ACL, signature |
| Status `404` | Route/path | Target URL, reverse proxy rewrite |
| Status `405` | Handler method | Support POST |
| Status `413` | Proxy body limit | Oversized payload or receiver limit |
| Status `429` | Receiver throttling | Backpressure; do not expect 5xx retries |
| Status `500` | App logs | Exception, DB, and transaction rollback |
| Status `502` | Proxy/upstream | Check upstream health and port |
| Status `503` | Server/load balancer/network | Capacity, maintenance, allowlist |
| Status `504` | Reverse proxy waited too long | Move business processing to queue |
| Status `TIMEOUT` | Request details -1, latency | ACK under 10s, check whether processed late |
| Status `NETWORK ERROR` | DNS/TLS/firewall | Check public endpoint and certificate |
| Two attempts for one event | `X-Attempt-Number` | Job idempotency/deduplication |
| Missing response body | No valid response | Check app/proxy/network logs |
| Signature fails when JSON is prettified | Raw body altered | Compute HMAC on original bytes |

## 16. Hands-On Lab and Evaluation Criteria

**Operate only on test repositories and receivers where you have permission.** Never alter production webhook URLs/secrets or emit real release events for testing.

### 16.1. Preparation

1. Create or use lab repository `acme-engineering/checkout-api-training`.
2. Stand up a lab receiver with valid HTTPS and control over response status codes. Never use unapproved public services to capture private payloads.
3. Create webhook `Webhook Diagnostics Lab`, URL `https://receiver.example.org/bitbucket/events` (substitute your real lab URL).
4. Select **Repository push** and **Pull request merged** triggers if permitted in the lab.
5. Configure a strong secret, store it in Bitbucket and the receiver via a secure channel, and verify signatures.
6. Select **View requests → Enable history** before generating events.

### 16.2. Generating Test Scenarios

| Scenario | Lab receiver returns | Expected in Request logs |
| --- | --- | --- |
| A. Normal | `200` or `202` in under 10 s | HTTP 2xx, request details present |
| B. Wrong route | `404` | HTTP 404, verify URL/path |
| C. Bad auth | `401` | HTTP 401, verify HMAC/middleware |
| D. Transient failure | `503` once, then `200` | Multiple attempts per 5xx retry behavior |
| E. Persistent failure | `503` continuously | Up to 3 documented attempts |
| F. Slow processing | Responds after 12 s | TIMEOUT (details may show -1) |
| G. Blocked connection | Block port/DNS only in lab environment | NETWORK ERROR or network status per environment |
| H. PR merge | Webhook subscribes to `pullrequest:fulfilled` | Matching event key and request entry |
| I. Unsubscribed trigger | Only push subscribed, PR created | No PR event expected in that webhook |

**Do not try to simulate every error by changing production firewalls.** If the lab cannot simulate a specific state, analyze sample logs and clearly note it was not tested live.

### 16.3. Execution Steps

1. Push a non-sensitive commit to a lab branch; click **Load new requests**.
2. Open **View details**; record status, event key, request UUID, hook UUID, and attempt.
3. Match receiver access logs by request UUID and timestamp.
4. Simulate a `503` response in the lab and observe attempts and `X-Attempt-Number`.
5. Confirm the queue/worker creates **only one business job** despite multiple attempts.
6. Simulate a >10-second response in the lab and confirm TIMEOUT; check whether the receiver processed late.
7. Fix the receiver to verify HMAC, enqueue durably, and return `202` under 10 seconds.
8. Create a lab PR and merge it if permitted; inspect the `pullrequest:fulfilled` event.
9. Document root causes and fixes for each case without copying secrets or real payloads.
10. Convert findings into an operational checklist and appropriate alert thresholds.

### 16.4. Lab Report Template

```text
Repository / Webhook:
Event key:
Event time (UTC):
Hook UUID (redacted/reference):
Request UUID:
Attempt number(s):
Status(es):
Receiver HTTP route:
Response time:
Receiver log correlation:
Queue/job ID:
Root cause:
Fix / verification:
Security notes (no secrets):
```

### 16.5. Completion Criteria

| Criterion | Evidence |
| --- | --- |
| Proper configuration | Active, right URL and triggers |
| History enabled in time | Enabled before test events |
| Full details inspected | Request/response headers/body, attempts |
| Status distinction | HTTP codes, TIMEOUT, NETWORK ERROR |
| Retry understanding | Knows 5xx gets up to 2 resends |
| Correlation | Uses request UUID and attempt to link with receiver logs |
| Timeout handling | Fast ACK after durable enqueue |
| Idempotency | Retries cause no duplicate side effects |
| Security | Raw-body HMAC, valid TLS, no leaked secrets |
| Full-chain investigation | Distinguishes webhook delivery from downstream execution |

### 16.6. Self-Check Questions

1. Where do you go to open Request logs for a Bitbucket Cloud webhook?
2. Why does clicking Enable history today not let you read requests from last week?
3. When do you use Load new requests?
4. How do `X-Event-Key` and `X-Hook-UUID` differ?
5. Which system layer does `X-Request-UUID` help look up?
6. Is `X-Attempt-Number` a unique identifier for an event?
7. For HTTP 503, up to how many additional times does Bitbucket Cloud retry?
8. How is a response slower than 10 seconds reported? Why might the receiver still finish processing?
9. What is the difference between TIMEOUT, NETWORK ERROR, and 504?
10. Does HTTP 202 prove the downstream job completed?
11. Why must the job be written to a durable queue before returning 202?
12. At which layers should HTTP 401 and 403 be investigated?
13. Why can 5xx retries cause duplicate job creation?
14. Should HMAC be computed before or after `JSON.stringify`?
15. Why should you never disable TLS certificate verification to fix a webhook error?
16. When can a payload over 256 KB result in no request log appearing?
17. Will `pullrequest:fulfilled` be emitted if only the `repo:push` trigger is selected?
18. When Request logs show HTTP 200 yet chat never got notified, what is the next step?
19. Can Bitbucket Data Center's invocation REST API be used to read Cloud request history?
20. Which data must never be recorded in troubleshooting logs or reports?

## 17. Official References

- [Atlassian — Troubleshoot webhooks](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/): Enable history, View requests, Load new requests, View details, HTTP codes/TIMEOUT/NETWORK ERROR, 5xx retries, 10-second timeout, and 256 KB limit.
- [Atlassian — Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/): creating webhooks, Active, Secret, triggers, HTTPS certificates, IP allowlist, and verifying `X-Hub-Signature`.
- [Atlassian — Event payloads](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/): `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID`, `X-Attempt-Number` headers and event keys/schemas.
- [Atlassian — Verify webhook signature with example Python code](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-python-sample-code-to-verify-webhook-signature/): inspecting request details and verifying signatures over raw bodies.
- [Atlassian — Webhook fails without an error message](https://support.atlassian.com/bitbucket-cloud/kb/webhook-fails-without-an-error-message/): payloads over 256 KB and hard-to-observe failures.
- [Atlassian — ERR_CONNECT_FAIL 110 in Webhooks connection](https://support.atlassian.com/bitbucket-cloud/kb/err_connect_fail-110-in-webhooks-connection/): firewalls, IP allowlists, proxy ACLs, and TCP connections.
- [Atlassian — How to fix 503 Error code from Webhooks response](https://support.atlassian.com/bitbucket-cloud/kb/how-to-fix-503-error-code-from-webhooks-response/): checking networks, ports, allowlists, and proxy connectivity.
- [Atlassian Developer — Bitbucket Cloud REST API: Webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/): **Cloud** subscription/events APIs. Read the specific API reference; do not assume a request-history endpoint like Data Center's exists.
- [Atlassian Developer — Bitbucket Cloud REST API: Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): endpoints and scopes for managing repository webhooks.
- [Atlassian — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): webhook read/write scopes for API tokens used in administrative automation.
- [Node.js — crypto.timingSafeEqual](https://nodejs.org/api/crypto.html#cryptotimingsafeequala-b): near-constant-time HMAC comparison to defend against timing attacks.

> **Takeaway:** In Bitbucket Cloud, click **Enable history** before creating test events, open **View requests → View details**, and correlate each attempt via identifying headers. **HTTP 5xx** is retried up to two times, requests **time out after 10 seconds**, and payloads **above 256 KB** can fail silently. Build receivers that verify HMAC, persist to a durable queue, respond quickly, and **process idempotently**; HTTP 2xx never replaces proof of downstream task completion.

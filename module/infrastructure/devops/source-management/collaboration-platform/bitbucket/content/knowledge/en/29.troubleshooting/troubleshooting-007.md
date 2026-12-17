# Diagnosing Missing, Duplicate, or Signature-Failing Webhooks

Webhooks allow Bitbucket Data Center to send HTTP notifications to external systems when events occur in a repository, pull request, or project. Jenkins/Bamboo can receive push events to trigger builds; chat systems can receive PR notifications; automation services can process review or merge state transitions.

When webhooks do not arrive, fire multiple times, or are rejected by the endpoint due to signature errors, you must determine whether the fault lies in **event configuration, the dispatch queue, outbound connectivity from Bitbucket, the receiving endpoint, or payload verification**. This lesson walks through each stage using the Event log, application logs, JMX, and HMAC verification to pinpoint the root cause.

> **Scope:** Self-managed Bitbucket Data Center. UI paths and configurations are illustrated per Data Center 11.0 documentation; menu names may vary slightly across versions. Default values in `bitbucket.properties` must be cross-checked against documentation for your exact version before making changes.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the webhook lifecycle from an event inside Bitbucket to an HTTP endpoint.
2. Inspect webhooks at project and repository levels, selected events, and Active status.
3. Use the Event log and request details to distinguish un-emitted events, skipped invocations, and sent requests.
4. Interpret HTTP statuses, timeouts, TLS, and network errors to isolate faults.
5. Detect queue saturation, circuit breakers, and dispatch backlogs.
6. Distinguish valid distinct events from duplicate webhook deliveries caused by overlapping configs or multiple branches/events.
7. Design idempotent endpoints to handle duplicate deliveries safely.
8. Verify `X-Hub-Signature` using HMAC-SHA256 over the raw request body.
9. Diagnose wrong secrets, mismatched algorithms, and payloads altered by middleware/proxies.
10. Enable time-bounded TRACE/DEBUG logging, use JMX, and revert loggers back to INFO after investigation.
11. Build a testing runbook and incident closure evidence.

## 2. How Webhooks Work

A webhook consists of at least:

- **Event:** the trigger to observe, e.g., repository push or pull request opened.
- **URL:** HTTP(S) address of the receiving endpoint.
- **Authentication (optional):** secret token or Basic authentication.
- **Payload:** data describing the actor, repository, branch, commit, or pull request involved.

When a matching event occurs, Bitbucket creates a webhook invocation, enqueues the job onto the dispatch queue, sends an HTTP request to the URL, and records the outcome.

```mermaid
flowchart TD
    A["User performs action in Bitbucket"] --> B["Event is generated"]
    B --> C["Webhook filter: event + scope + Active"]
    C --> D{"Matching webhook?"}
    D -->|"No"| E["No invocation created"]
    D -->|"Yes"| F["Enqueue to dispatch queue"]
    F --> G{"Queue and dispatcher ready?"}
    G -->|"No"| H["Timeout / skip / circuit breaker"]
    G -->|"Yes"| I["Send HTTP(S) request"]
    I --> J["DNS / TCP / TLS / proxy"]
    J --> K["Endpoint receives raw body + headers"]
    K --> L["Verify secret / signature"]
    L --> M{"Valid payload?"}
    M -->|"No"| N["Endpoint returns error or rejects"]
    M -->|"Yes"| O["Persist durably / enqueue processing"]
    O --> P["Return HTTP 2xx"]
    P --> Q["Process business logic asynchronously"]
```

Failures at each stage manifest differently. For example, if the Event log shows no invocation, check event/scope settings; if an invocation exists yet times out, check network and endpoint; if the endpoint returns 401, check authentication or signatures.

## 3. Verifying Webhooks Are Configured Properly

Webhooks can be created at two levels:

- **Project-level webhook:** managed by project admins and inherited by repositories in the project.
- **Repository-level webhook:** managed by repository admins, applying only to that specific repository.

### Configuration Checks

1. Open the relevant project or repository.
2. Select **Project Settings → Webhooks** or **Repository Settings → Webhooks**.
3. Confirm the webhook exists and is **Active**.
4. Check URL, `https://` scheme, hostname, port, context path, and route.
5. Confirm the right events are selected.
6. Check authentication method, secret, and SSL/TLS configuration.
7. Use **Test connection** if appropriate.
8. Trigger a controlled real event and inspect the Event log.

Do not assume project-level webhooks appear only at the project level. Project-level webhooks are inherited and can also appear in a repository's webhook list. When investigating duplicates, inspect both levels.

### Do Selected Events Match the Action?

Commonly used events:

| Group | Event | Example action |
| --- | --- | --- |
| Repository | Push | Push commits to a branch |
| Repository | Modified | Rename repository |
| Repository | Forked | Fork repository |
| Repository | Comment added | Add a comment to a commit |
| Pull request | Opened | Create a PR |
| Pull request | Source branch updated | Push new commits to PR's source branch |
| Pull request | Reviewers updated | Change reviewers |
| Pull request | Approved | Approve PR |
| Pull request | Changes requested | Request changes |
| Pull request | Merged | Merge PR |
| Pull request | Declined | Decline PR |

One webhook can subscribe to multiple events. If only `Repository push` is selected, opening a PR or adding reviewers will not trigger that webhook.

Source: [Manage webhooks — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/manage-webhooks-938025878.html).

## 4. Starting Diagnosis from the Event Log

The Event log is the best starting point because it shows whether Bitbucket recorded an invocation and its delivery result.

### Steps

1. Open the Webhooks page on the exact project/repository.
2. Locate the failing webhook.
3. Under the **Actions** column, select **View details**.
4. Open the most recent requests.
5. Record the event, timestamp, status, and request details.
6. Compare against the receiving endpoint's access logs/application logs.

### Initial Interpretation

| Event log result | Investigation path |
| --- | --- |
| No new request | Event did not occur, event not selected, webhook inactive, wrong scope, or filter mismatch. |
| Request skipped | Check circuit breaker, dispatch queue, in-flight invocations, and JMX. |
| Timeout | Slow endpoint response, incomplete connection, proxy/firewall, or TLS handshake. |
| Network error | DNS, routing, firewall, port, proxy, or endpoint not listening. |
| HTTP 401/403 | Basic auth, secret/signature, endpoint authorization, or WAF. |
| HTTP 404/405 | Wrong URL path, missing route, or endpoint rejects POST. |
| HTTP 429 | Endpoint or gateway rate-limiting requests. |
| HTTP 5xx | Endpoint received request yet failed in processing or downstream dependency. |
| HTTP 2xx yet no action | Endpoint received it; check consumer's internal queue, business logic, filters, and logs. |

A 2xx status proves the endpoint returned a successful HTTP response; it does not prove downstream business work finished. Endpoints should persist the request or durably enqueue work before returning 2xx.

## 5. Webhook Does Not Appear in the Event Log

If the action occurred yet no new request appears, check in order:

### 5.1. Confirm the Event Actually Occurred

- Try pushing a new commit to a test branch.
- Confirm the PR was created or its state transitioned.
- Record timestamp and timezone.
- Identify exact project key, repository slug, and branch.

### 5.2. Confirm Scope and Inheritance

- Check whether a project-level webhook applies to the repository.
- Check whether the repository-level webhook is Active.
- Look for duplicate URLs across both levels.
- Confirm project/repository is not confused between test and production environments.

### 5.3. Confirm Event and URL

- Is the event checked?
- Does the URL target the right receiving endpoint?
- Is a context path like `/bitbucket` missing?
- Are `http` vs. `https`, hostname, port, or route mixed up?
- Does the endpoint accept HTTP POST?

### 5.4. Check Plugins and Logs

If the webhook feature fails instance-wide, inspect webhook app/plugin status under **Administration → Manage apps** and application logs. Never disable or reinstall plugins on production just to test; collect logs, versions, and plugin states first.

## 6. Webhooks Skipped: Full Queue and Circuit Breaker

Bitbucket uses a dispatch queue and circuit breaker to protect the application when endpoints repeatedly fail or request volume exceeds capacity.

### Full Queue

Webhook events must be added to the dispatch queue before sending. If the queue is full, new events wait up to the allowed timeout and then get skipped.

Atlassian Support describes this scenario in [Webhook events are skipped because the queue is full](https://support.atlassian.com/bitbucket-data-center/kb/webhook-events-are-skipped-because-the-queue-is-full/).

### Circuit Breaker

If a webhook repeatedly fails, Bitbucket may mark it unhealthy and skip invocations for a backoff period. By default, `plugin.webhooks.http.backoff.trigger.count` is **5 consecutive failures** per Data Center 11.0 configuration documentation. Backoff duration increases per configuration. A successful request clears that webhook's failure streak.

Do not treat skips simply as lost events caused by the endpoint alone. They can indicate repeated endpoint failures, queue congestion, or excessive concurrent invocations.

### Notable Queue Settings

Bitbucket Data Center 11.0 documentation lists these defaults:

| Property | 11.0 Default | Meaning |
| --- | ---: | --- |
| `plugin.webhooks.dispatch.queue.size` | `250` | Maximum items in the dispatch queue |
| `plugin.webhooks.dispatch.queue.timeout` | `250` ms | Maximum wait time to enter the queue when full |
| `plugin.webhooks.dispatch.inflight.max` | `500` | Maximum requests running or awaiting HTTP connections |
| `plugin.webhooks.http.backoff.trigger.count` | `5` | Consecutive failures before a webhook is marked unhealthy |
| `plugin.webhooks.connection.timeout` | `20000` ms | TCP connection establishment timeout |
| `plugin.webhooks.socket.timeout` | `20000` ms | Wait time for response data |
| `plugin.webhooks.signature.algorithm` | `sha256` | Payload signing algorithm when a webhook has a secret |

These are 11.0 documentation defaults; inspect `bitbucket.properties` and documentation for your exact running version before changing anything.

### Do Not Immediately Increase Queue Size on Seeing Skips

Before raising `plugin.webhooks.dispatch.queue.size`, check:

- Is the endpoint slow or returning errors?
- Are there too many webhooks targeting the same URL?
- Is a consumer synchronously running heavy work before responding?
- Are too many events firing simultaneously?
- Are too many requests waiting on the same host?
- Is a third-party plugin generating extra events or consuming event threads?

Increasing the queue only adds buffering capacity; if the endpoint stays slow, backlog will continue growing. Atlassian recommends testing queue changes in lower environments and scaling gradually under change management.

## 7. Enabling Detailed Logging to Trace Dispatch

When the Event log lacks sufficient detail, Atlassian Support instructs enabling verbose logging for three classes:

| Logger | Suggested level | Information |
| --- | --- | --- |
| `com.atlassian.bitbucket.internal.webhook.ApplicationWebhookEventDispatcher` | TRACE | Event published and source project/repository |
| `com.atlassian.webhooks.internal.DefaultWebhookService` | TRACE | Queue ID, webhook ID, and invocation ID |
| `com.atlassian.webhooks.internal.publish.DefaultWebhookDispatcher` | DEBUG | Dispatch start, request success, or skip |

### Example Enabling Logs via REST API

Replace `<BITBUCKET_BASE_URL>` with the actual base URL, including context path if present. Use a system administrator account; do not put passwords in shell history.

```bash
curl -u <admin-user> \
  -X PUT \
  -H "Accept: application/json" \
  -H "Content-Type: application/json" \
  "https://<BITBUCKET_BASE_URL>/rest/api/latest/logs/logger/com.atlassian.bitbucket.internal.webhook.ApplicationWebhookEventDispatcher/TRACE"

curl -u <admin-user> \
  -X PUT \
  -H "Accept: application/json" \
  -H "Content-Type: application/json" \
  "https://<BITBUCKET_BASE_URL>/rest/api/latest/logs/logger/com.atlassian.webhooks.internal.DefaultWebhookService/TRACE"

curl -u <admin-user> \
  -X PUT \
  -H "Accept: application/json" \
  -H "Content-Type: application/json" \
  "https://<BITBUCKET_BASE_URL>/rest/api/latest/logs/logger/com.atlassian.webhooks.internal.publish.DefaultWebhookDispatcher/DEBUG"
```

Logger names and REST endpoints must be verified against the running version. Example commands use `curl -u <admin-user>` to prompt interactively for the password; avoid placing passwords directly on the command line.

### What to Look For in Logs

- `Publishing webhook event`: the event was generated.
- `Adding to webhook service dispatch queue`: the event entered the queue.
- `A new webhook invocation has been created`: Bitbucket created an invocation for a specific webhook.
- `Webhook has started execution`: the dispatcher began processing.
- `Request has completed ... Status code = 200`: the endpoint returned a successful result.
- `Skipping webhook invocation`: the invocation was skipped; inspect the reason and queue/backoff state.

Logs can provide **webhook ID**, **invocation request ID**, and **queue ID**. Use them to correlate Bitbucket logs with gateway and endpoint logs.

### Always Revert Loggers to INFO

Once investigation finishes, set all three loggers back to `INFO` via the same REST endpoint by changing the log level at the end of the URL to `/INFO`. Never leave TRACE/DEBUG enabled long-term in production, as log volume grows rapidly and may capture sensitive request details.

Source: [Atlassian Support — Webhook events are skipped because the queue is full](https://support.atlassian.com/bitbucket-data-center/kb/webhook-events-are-skipped-because-the-queue-is-full/).

## 8. Using JMX to Observe Webhooks

Bitbucket exposes webhook statistics via JMX. When issues occur intermittently or only under high load, JMX reveals trends instead of inspecting a single request.

Monitor the metric groups exposed by your running version:

MBean `com.atlassian.webhooks:name=Webhooks` provides useful attributes:

| JMX attribute | Diagnostic meaning |
| --- | --- |
| `PublishCount` | Published events eligible to trigger webhooks; one publish can generate multiple dispatches. |
| `DispatchCount` | Total webhook dispatches attempted. |
| `DispatchSuccessCount` | Dispatches receiving a successful HTTP response. |
| `DispatchRejectedCount` | Dispatches rejected from execution, e.g., due to circuit breaker or excessive in-flight requests. |
| `DispatchInFlightCount` | Dispatches triggered without a final result yet. |
| `DispatchFailureCount` | Requests sent that received an error HTTP response (non-2xx). |
| `DispatchErrorCount` | Requests encountering errors during dispatch. |

Compare `PublishCount`, `DispatchCount`, `DispatchSuccessCount`, and `DispatchRejectedCount` to see whether events are emitted yet dispatches are rejected. If `DispatchFailureCount` rises, check endpoint status codes; if `DispatchErrorCount` rises, inspect network/TLS/dispatch logs.

Correlate JMX counters with incident timestamps, the Event log, application logs, and endpoint metrics. If invocations climb without matching successful requests, examine the queue, outbound connections, and endpoint throughput.

Refer to [Enabling JMX counters for performance monitoring](https://confluence.atlassian.com/bitbucketserver/enabling-jmx-counters-for-performance-monitoring-776640189.html) and the Webhooks section of [Configuration properties — Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-config-properties-776640155.html).

## 9. Unreachable Endpoint: DNS, Firewall, and Proxy

Webhooks are **outbound requests from Bitbucket to the endpoint**. Test connectivity from the application nodes themselves, not merely from an administrator's laptop.

### Layered Checks

| Layer | Question | Example errors |
| --- | --- | --- |
| DNS | Does the node resolve the hostname accurately? | `NXDOMAIN`, wrong IP, split DNS |
| Route | Does the node have a route to the target network? | Network unreachable |
| Firewall | Is the outbound port permitted? | Connection timeout/refused |
| Proxy | Does Bitbucket require an outbound proxy? | Proxy auth/connection failure |
| TLS | Are certificate chain, hostname, and expiry valid? | TLS handshake/PKIX error |
| HTTP | Are URL path and method right? | 404, 405, redirect |
| Endpoint | Is the service listening with sufficient capacity? | 5xx, timeout, 429 |

### Testing Connectivity from an Application Node

Example checking DNS and TLS/HTTP to an authorized test endpoint:

```bash
# Check DNS
nslookup hooks.example.internal

# Check HTTPS connectivity and certificate chain
curl -v --connect-timeout 5 https://hooks.example.internal/bitbucket/events
```

This `curl` command is a general path/HTTP connectivity check and does not generate a signed Bitbucket webhook event. Never target production URLs or sensitive endpoints without permission from the service owner.

### Reverse Proxies and Load Balancers

- Confirm proxies allow outbound POSTs to the endpoint.
- Check URL rewrites, path prefixes, and redirects.
- Ensure request bodies and headers are not modified by middleware.
- Confirm gateways do not strip `X-Hub-Signature`, `X-Event-Key`, or `X-Request-Id`.
- Check that proxy timeouts are no shorter than the endpoint needs to accept and acknowledge requests.
- Check whether a WAF/rate limiter returns 403/429.

In a multi-node cluster, verify DNS, firewall rules, and truststores across every node. One node may deliver cleanly while another fails due to differing network configs or certificates.

## 10. Reading HTTP Statuses and Endpoint Handling

Bitbucket sends requests to the configured URL; the endpoint must respond quickly with an appropriate status.

| Result | Common cause | Action needed |
| --- | --- | --- |
| `200` / `202` | Endpoint accepted request | Verify event was persisted durably or enqueued. |
| `301` / `302` | URL redirects, altering scheme/host/path | Configure direct target URL; avoid relying on redirects. |
| `400` | Payload schema mismatch or parser error | Capture safe sample request, inspect parser and schema version. |
| `401` | Invalid secret/Basic auth | Check credentials and HMAC. |
| `403` | WAF, ACL, or authorization denial | Check gateway policy and endpoint permissions. |
| `404` | Wrong path or route | Check context path, route, and base URL. |
| `405` | Endpoint rejects HTTP POST | Allow exact method and content type. |
| `413` | Request body exceeds gateway limit | Check body-size limits at proxy/app; do not raise indefinitely. |
| `429` | Rate limit or overloaded endpoint | Optimize consumer, queue, and concurrency limits. |
| `500–599` | Processing or dependency failure | Check application logs and downstream services. |
| `TIMEOUT` | Endpoint fails to respond in time | Decouple connect/ack time from processing time; enqueue asynchronously. |
| `NETWORK ERROR` | Unable to establish connection | Check DNS, routing, firewall, proxy, and TLS. |

### Designing a Fast-Responding Endpoint

A solid pattern:

1. Receive request and raw body.
2. Verify signature and inspect event headers.
3. Write payload to a durable queue/database.
4. Return `202 Accepted` or `200 OK`.
5. Workers process heavy tasks asynchronously.
6. Record processing status and perform controlled internal retries.

Never run builds, call numerous APIs, or execute long tasks before returning the HTTP response. If synchronous processing takes too long, Bitbucket records a timeout even though the endpoint already partially executed the work.

## 11. Why Do Webhooks Appear to Send Duplicates?

Multiple requests do not automatically mean one event was sent twice. Compare events, webhook IDs, invocation IDs, `X-Request-Id`, and payloads.

### Common Causes

1. **Project-level and repository-level webhooks point to the same URL:** project-level webhooks inherit down to repositories; if the repository also defines its own webhook, the endpoint receives both.
2. **Multiple webhooks share one URL:** one webhook for CI, one for chat, or two created during migration.
3. **Multiple events fire together:** a push can trigger PR updates; a webhook subscribed to multiple events receives each matching event.
4. **Multi-branch push:** Bitbucket sends a separate request for each branch change.
5. **Closely spaced business actions:** a PR may generate `Opened`, `Reviewers updated`, `Approved`, or `Merged` depending on actions.
6. **Endpoint/proxy processes request yet response is lost:** Bitbucket may log a timeout after the endpoint already executed partial work; subsequent processing or integration-layer retries can appear duplicated.
7. **Internal consumer retry:** the webhook sent one request, yet endpoint workers/queues reprocessed the same message multiple times.
8. **Operators click Test connection or repeat test actions multiple times.**

### Comparing IDs

Bitbucket Data Center event payloads include HTTP headers such as:

| Header | Meaning |
| --- | --- |
| `X-Request-Id` | Unique UUID for each webhook request |
| `X-Event-Key` | Event that triggered the request, e.g., `repo:refs_changed` |
| `X-Hub-Signature` | HMAC signature when the webhook has a secret |
| `Authorization` | Basic authentication if configured |

If two requests have different `X-Request-Id` values yet identical event keys and payloads, inspect duplicate webhook definitions, project/repository inheritance, and branch changes. If the exact same `X-Request-Id` appears multiple times in endpoint logs, a gateway or consumer may be duplicating delivery/recording; correlate logs by timestamp and proxy trace.

Source: [Event payload — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/event-payload-938025882.html).

## 12. Designing Idempotent Endpoints

Never build a consumer assuming "each event arrives exactly once." Webhooks are network integration messages; timeouts, proxies, and internal queues can cause the same logical event to be observed multiple times.

### Two Deduplication Layers

**Layer 1 — Request-level deduplication**

- Extract `X-Request-Id`.
- Store the ID alongside processing status in durable storage.
- If the ID already completed, return 2xx without repeating side effects.
- If the ID is currently processing, avoid spawning a second worker.

**Layer 2 — Business-level idempotency**

One logical event may arrive across distinct requests. Construct a business idempotency key, such as:

- Repository push: repository ID + event key + commit SHA/ref transition.
- Pull request: repository ID + PR ID + event key + version/update timestamp.
- Do not rely solely on `X-Request-Id` when deduplicating identical logical events carrying different request IDs.

### Example Processing Table

| request_id | event_key | repository | business_key | status |
| --- | --- | --- | --- | --- |
| UUID-001 | `repo:refs_changed` | `payments-api` | `push:main:abc123` | processed |
| UUID-002 | `repo:refs_changed` | `payments-api` | `push:main:abc123` | duplicate |
| UUID-003 | `pr:merged` | `payments-api` | `pr:42:merged:v7` | queued |

The consumer must atomically check the key and record status. Checking first and inserting later without a unique constraint or transaction still allows two concurrent workers to run duplicate work.

## 13. Signature Errors: Understanding HMAC and `X-Hub-Signature`

When a webhook has a secret, Bitbucket signs the request body using **Hash-based Message Authentication Code (HMAC)**. The default algorithm is **HMAC-SHA256**. The signature is sent in the `X-Hub-Signature` header, e.g.:

```http
X-Hub-Signature: sha256=<hex-digest>
```

The endpoint uses the exact secret configured in the webhook to compute HMAC over the **raw HTTP request body**. If the computed digest mismatches the received digest, the endpoint must reject the request.

### Causes of Mismatch

- Secret in Bitbucket and secret at endpoint do not match.
- Secret rotated on one side ahead of the other.
- Endpoint computes SHA-1 while header specifies SHA-256.
- Middleware parses JSON and re-serializes it before computing HMAC.
- Body encoding, line endings, whitespace, or characters were altered.
- Reverse proxy/API gateway modifies payload or converts content.
- Endpoint validates hex/base64 digest in the wrong format.
- Secret was trimmed or gained a trailing newline when loaded from a secret manager.

### Verification Rules

1. Read `X-Hub-Signature`.
2. Identify the algorithm from the prefix, e.g., `sha256=`.
3. Capture raw bytes of the body before any JSON parser alters the data.
4. Compute HMAC with the corresponding secret.
5. Compare digests using constant-time comparison.
6. Parse JSON and process business logic only after signature validation succeeds.
7. Never log secrets, full signatures, or sensitive payloads.

## 14. Node.js HMAC-SHA256 Verification Example

The Express example below uses raw body middleware to preserve exact bytes. The route must be registered before any global JSON middleware that reads/serializes the body.

```javascript
const express = require("express");
const crypto = require("node:crypto");

const app = express();

app.post(
  "/hooks/bitbucket",
  express.raw({ type: "application/json", limit: "1mb" }),
  async (req, res) => {
    const secret = process.env.BITBUCKET_WEBHOOK_SECRET;
    const signature = req.get("X-Hub-Signature") || "";
    const match = /^sha256=([a-f0-9]{64})$/i.exec(signature);

    if (!secret || !Buffer.isBuffer(req.body) || !match) {
      return res.status(401).send("Invalid webhook signature");
    }

    const expected = crypto
      .createHmac("sha256", secret)
      .update(req.body)
      .digest();

    const received = Buffer.from(match[1], "hex");

    const valid =
      received.length === expected.length &&
      crypto.timingSafeEqual(received, expected);

    if (!valid) {
      return res.status(401).send("Invalid webhook signature");
    }

    const requestId = req.get("X-Request-Id");
    const eventKey = req.get("X-Event-Key");

    // TODO: enqueue raw payload durably with requestId/eventKey.
    // Parse JSON only after signature verification.
    const payload = JSON.parse(req.body.toString("utf8"));

    // TODO: persist the event before acknowledging it.
    console.log("Accepted webhook", { requestId, eventKey });

    return res.status(202).end();
  }
);

app.listen(3000);
```

**Implementation notes:**

- `BITBUCKET_WEBHOOK_SECRET` must come from a secret manager, never hardcoded.
- Never log raw bodies or secrets in production.
- If `express.json()` runs ahead of this route, `req.body` becomes a parsed object and raw bytes are lost for HMAC calculation.
- Limit body size to actual requirements and handle JSON parse errors.
- Return 2xx only after durably persisting the payload; do not wait for builds or deployments to finish.
- If changing the signing algorithm via `plugin.webhooks.signature.algorithm`, the receiver must verify the matching algorithm and header prefix.

Source: [Manage webhooks — Securing your webhook](https://confluence.atlassian.com/bitbucketserver/manage-webhooks-938025878.html), [Configuration properties — Webhooks](https://confluence.atlassian.com/bitbucketserver/bitbucket-config-properties-776640155.html).

## 15. Safe Secret Rotation Procedure

If a secret is exposed or due for rotation:

1. Generate a new secret in the secret manager.
2. Identify every endpoint using the old secret.
3. Schedule a maintenance/change plan to update both sides cleanly.
4. Update the webhook secret in Bitbucket and the receiving endpoint.
5. Send a controlled test event.
6. Confirm valid signature and clean event processing.
7. Revoke the old secret.
8. Inspect logs to confirm no requests remain on the old configuration.

If the receiver requires zero-downtime cutover, a short-lived dual-key validation window can be implemented on the receiver if design permits. Never retain the old secret indefinitely and never record secrets in tickets.

## 16. TLS Errors and Self-Signed Certificates

Bitbucket Data Center Event payload documentation requires HTTPS endpoints to present a valid SSL certificate signed by a public certificate authority for Bitbucket to deliver event payloads.

If an internal endpoint uses a self-signed certificate, Bitbucket provides an option to skip SSL/TLS certificate verification per webhook. This is an exception requiring security review and should not be used as a default production solution.

Check:

- Certificate has not expired.
- Hostname in SAN/CN matches the webhook URL.
- Certificate chain is complete and the application node's truststore trusts the CA.
- Reverse proxy is not serving the wrong certificate for a virtual host.
- System clocks on nodes and endpoints are accurate.
- TLS protocols/ciphers are mutually supported on both ends.

If an endpoint deploys a new certificate yet only one node trusts the CA, failures will appear intermittently across the cluster. Verify trust configuration and test from every node.

Source: [Event payload — HTTPS endpoints](https://confluence.atlassian.com/bitbucketserver/event-payload-938025882.html), [If you use self-signed certificates](https://confluence.atlassian.com/bitbucketserver/if-you-use-self-signed-certificates-938028692.html).

## 17. Endpoint Returns 2xx Yet Target System Does Not Run

If the Event log shows HTTP 2xx, shift investigation to the endpoint:

- Was the request persisted to a durable queue?
- Are workers dequeuing messages?
- Are there filters by repository, branch, or event key?
- Is an event name check misspelled?
- Is the consumer paused or out of workers?
- Is there a dead-letter queue or retry backlog?
- Does the service account have permission to invoke Jenkins/Bamboo/automation APIs?
- Did an error occur after enqueueing yet before triggering the build/job?

Trace correlation via `X-Request-Id` and `X-Event-Key` across all layers: reverse proxy → webhook receiver → queue → worker → Jenkins/Bamboo. Avoid relying solely on Bitbucket's 200 status to conclude the integration workflow succeeded.

## 18. Webhook Security and SSRF Controls

Webhooks cause Bitbucket to issue HTTP requests to administrator-configured URLs. If unauthorized users gain permission to create webhooks pointing at internal services, the system could be abused as a pivot for server-side request forgery (SSRF).

Governance controls:

- Grant project/repository webhook creation permissions only to appropriate roles.
- Restrict target endpoints via outbound firewall/egress allowlists.
- Prefer HTTPS with certificate validation.
- Use secret tokens or Basic authentication over TLS.
- Never place credentials in URL query strings.
- Validate redirect targets and block endpoints accessing sensitive metadata/internal services.
- Monitor webhook modifications in audit logs.
- Never open outbound access to all internal addresses just to make a webhook "work."

Bitbucket Data Center 11.0 includes the `plugin.webhooks.http.ip.blacklist` property; by default, documentation lists the AWS metadata address `169.254.169.254`. This does not replace firewall/egress policies and is not an exhaustive SSRF blocklist. Never remove or relax the blocklist without security impact assessment.

Source: [Manage webhooks — Disabling webhooks/SSRF](https://confluence.atlassian.com/bitbucketserver/manage-webhooks-938025878.html), [Configuration properties](https://confluence.atlassian.com/bitbucketserver/bitbucket-config-properties-776640155.html).

## 19. Ordered Troubleshooting Runbook

When receiving a "webhook not working" ticket, collect details before changing settings.

### Phase A — Collection

- Webhook ID, project key, and repository slug.
- Redacted endpoint URL.
- Selected events and action timestamp.
- Whether webhook is created at project or repository level.
- Bitbucket version and node list.
- Event log details, HTTP status, and timestamp.
- `X-Request-Id`/invocation ID if available.
- Endpoint, reverse proxy, and queue logs.
- Whether secret authentication is enabled; never ask the user to send the secret.

### Phase B — Isolation

1. No invocation: check event selection, Active flag, scope, inheritance, and plugins.
2. Invocation skipped: check queue, backoff, JMX, and dispatcher logs.
3. Request sent yet timeout/network error: check DNS, routing, firewall, proxy, and TLS.
4. Endpoint returns 401/403: check auth, secret, and HMAC.
5. Endpoint returns 2xx yet no job runs: check receiver queue/worker/business logic.
6. Multiple requests: compare webhook ID, event key, request ID, payload, and project/repository scope.

### Phase C — Recovery

- Fix the verified root cause.
- Test in a sandbox repository/project.
- Observe the Event log and endpoint logs.
- Re-enable webhook or clear backoff once endpoint stabilizes per version mechanics.
- Revert loggers back to INFO.
- Record results and evidence in the ticket.

Never increase queue sizes, disable TLS verification, or drop HMAC validation before identifying the root cause.

## 20. Practice Scenario 1: Webhook Never Reaches Jenkins

**Context:** Push to `main` on repository `payments-api`; Jenkins fails to start a build.

1. Open Repository Settings → Webhooks.
2. Confirm webhook is Active and Repository push is checked.
3. Check whether an inherited project-level webhook exists.
4. Open Actions → View details.
5. If no invocation exists, confirm event and scope via a fresh sandbox push.
6. If `NETWORK ERROR` appears, run DNS/TLS tests from a Bitbucket application node.
7. If HTTP 401/403 appears, inspect Jenkins endpoint authentication and reverse proxy.
8. If HTTP 2xx appears, inspect Jenkins access logs, queue, and job trigger filters.
9. Record `X-Request-Id` to correlate requests end-to-end.

**Expected result:** determine whether no request was created, invocation was skipped, connection failed, or Jenkins received the request without triggering a job.

## 21. Practice Scenario 2: Build Fires Twice After One Push

**Context:** A single push to branch `release/2.4` spawns two builds in Jenkins.

Investigation:

1. Compare webhook IDs in the Event log.
2. Check whether both project-level and repository-level webhooks share the same URL.
3. Confirm whether the push updated multiple branches.
4. Compare `X-Event-Key`, `X-Request-Id`, repository, and commit SHA.
5. Check whether Jenkins triggers concurrently from both webhook and SCM polling.
6. Check whether the Jenkins job auto-retries or the consumer queue reprocesses duplicate messages.
7. Add a business idempotency key by repository/branch/commit transition.

**Expected result:** exactly one build per logical push, while valid distinct events still process normally.

## 22. Practice Scenario 3: Endpoint Reports Invalid Signature

**Context:** Bitbucket Event log shows HTTP 401 from the receiver after the team rotated the secret.

Investigation:

1. Confirm the new secret is updated in both Bitbucket and the receiver.
2. Confirm `X-Hub-Signature` includes the `sha256=` prefix.
3. Confirm the receiver uses HMAC-SHA256 matching configuration.
4. Capture raw request body before JSON parsing.
5. Compute HMAC over raw bytes, never re-serialized JSON.
6. Check whether a proxy alters body, charset, or line endings.
7. Verify using constant-time comparison.
8. Send a test event once both sides align.

**Expected result:** signature validates cleanly, receiver enqueues payload and returns HTTP 2xx; secret never appears in logs.

## 23. Self-Check Exercises

1. How do project-level webhooks differ from repository-level webhooks?
2. Where is the Event log located and which action opens request details?
3. How do `X-Event-Key` and `X-Request-Id` differ?
4. Why can a multi-branch push generate multiple requests?
5. What is the circuit breaker used for?
6. Which property sets the consecutive failure count before a webhook is marked unhealthy?
7. How can a full queue affect event processing?
8. Why shouldn't queue size be increased before checking endpoint latency?
9. What is the default signature header?
10. Why must HMAC be computed over the raw request body?
11. Why does constant-time comparison matter?
12. Does HTTP 2xx prove a build has finished?
13. How do you distinguish duplicate webhooks from duplicate consumer processing?
14. After enabling TRACE/DEBUG, what must be done once investigation finishes?
15. Why should endpoints enqueue work and return 2xx quickly?

**Hints:** (1) project-level webhooks inherit down to repositories; (2) Webhooks → Actions → View details; (3) event key identifies the event type, request ID uniquely identifies the HTTP request; (4) Bitbucket sends a separate request per branch change; (5) temporarily skips persistently failing webhooks to protect the instance; (6) `plugin.webhooks.http.backoff.trigger.count`; (7) waits up to queue timeout and may get skipped; (8) queue only buffers backlog, it does not fix a slow endpoint; (9) `X-Hub-Signature`; (10) JSON parse/serialize can alter bytes; (11) prevents timing side-channels during digest comparison; (12) no; (13) compare webhook IDs/request IDs and inspect consumer queues; (14) revert loggers to INFO; (15) reduces timeouts and decouples heavy processing asynchronously.

## 24. Webhook Incident Closure Checklist

- [ ] Confirmed project key, repository slug, and webhook ID.
- [ ] Confirmed webhook is Active and properly scoped.
- [ ] Checked project-level inheritance and repository-level definitions.
- [ ] Confirmed selected events match the actual action.
- [ ] Inspected Event log → View details.
- [ ] Recorded timestamp, status, request ID, and invocation ID.
- [ ] Distinguished un-emitted events from skipped invocations.
- [ ] Checked queue, circuit breaker, and JMX when needed.
- [ ] Checked DNS, outbound firewall, proxy, and TLS from application nodes.
- [ ] Confirmed endpoint returns appropriate HTTP responses.
- [ ] Checked duplicate webhook definitions and multi-branch/event triggers.
- [ ] Receiver handles events idempotently by request/business key.
- [ ] HMAC verified over raw body with matching secret/algorithm.
- [ ] Secrets kept out of logs and tickets.
- [ ] TRACE/DEBUG reverted to INFO.
- [ ] Tested a fresh event and confirmed endpoint receipt.
- [ ] Verified downstream queue/workers, not solely HTTP 2xx.
- [ ] Saved logs, request IDs, and root cause in the incident ticket.

## 25. Official Atlassian References

1. [Manage webhooks — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/manage-webhooks-938025878.html): webhook configuration, project/repository scope, events, HMAC, Event log, circuit breaking, and SSRF.
2. [Event payload — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/event-payload-938025882.html): payloads, event types, and HTTP headers `X-Request-Id`, `X-Event-Key`, `X-Hub-Signature`.
3. [Configuration properties — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-config-properties-776640155.html): queue, timeout, backoff, signature algorithm, and dispatch limits.
4. [Webhook events are skipped because the queue is full](https://support.atlassian.com/bitbucket-data-center/kb/webhook-events-are-skipped-because-the-queue-is-full/): TRACE/DEBUG logging, queue diagnostics, JMX, and workarounds.
5. [If you use self-signed certificates](https://confluence.atlassian.com/bitbucketserver/if-you-use-self-signed-certificates-938028692.html): TLS certificates for internal webhook endpoints.
6. [Enabling JMX counters for performance monitoring — Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/enabling-jmx-counters-for-performance-monitoring-776640189.html): MBean `com.atlassian.webhooks:name=Webhooks` and dispatch counters.
7. [HTTP timeouts and errors 502, 503, 504, 499 with Bitbucket Data Center](https://support.atlassian.com/bitbucket-data-center/kb/http-timeouts-and-errors-502-503-504-499-logged-by-reverse-proxy-with-bitbucket-data-center/): troubleshooting reverse proxy errors and request volume.

## Summary

To troubleshoot Bitbucket Data Center webhooks, trace the entire path: **event and scope → dispatch queue → HTTP connection → endpoint → authentication/signature → consumer**. The Event log and request IDs reveal whether a request was created, sent, or skipped. Queues and circuit breakers explain skipped webhooks under high load or repeated endpoint failures. Duplicates must be separated into valid multi-webhook/multi-event triggers vs. consumer reprocessing; endpoints should be idempotent. For signature failures, verify HMAC-SHA256 over the raw body with the exact secret and constant-time comparison. After fixing, test with a real event, revert loggers to INFO, and archive evidence in the incident ticket.

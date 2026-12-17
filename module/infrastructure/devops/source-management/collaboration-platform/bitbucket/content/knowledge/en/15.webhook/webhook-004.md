# Securing Endpoints with HTTPS and Verifying Signatures with a Webhook Secret

A webhook allows Bitbucket Cloud to send events to another system almost immediately whenever repository activity occurs: pushing commits, opening or merging a pull request (PR), updating build status, and so on. Teams can use these events to trigger CI, sync work items, send notifications, or start a release workflow. However, a webhook endpoint is typically a network address receiving `HTTP POST` requests from outside. If an application accepts every request and executes actions immediately, anyone else could forge a "PR merged" event to trigger unauthorized operations.

The solution combines **HTTPS with server certificate verification** and a **webhook secret with an HMAC signature over the payload**. HTTPS protects the transport channel; HMAC lets the receiver verify whether the body was actually signed with the shared secret agreed upon with Bitbucket. Both are necessary, yet neither replaces authorization and business-state checks before high-impact actions.

This lesson belongs to the **Webhook** chapter of the **COLLABORATION_BITBUCKET** module: learning collaborative development across workspaces and Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and securing team change/release workflows. The main guide covers **Bitbucket Cloud**. Bitbucket Data Center or apps using custom authentication mechanisms may have different headers and signing schemes; **never copy Cloud formulas to another product without consulting its documentation**.

## 1. Learning Objectives

After this lesson, the learner will be able to:

1. Explain the risks when a public webhook endpoint accepts unauthenticated requests.
2. Distinguish the roles of **HTTPS/TLS**, **webhook secret**, **HMAC SHA-256**, **signature header**, and **IP allowlist**.
3. Create a Bitbucket Cloud webhook with an HTTPS URL, a strong random secret, and certificate verification enabled.
4. Compute and verify `X-Hub-Signature` from the **raw request body** using near-constant-time comparison.
5. Handle missing or malformed headers/signatures, mismatched secrets, tampered payloads, and invalid repository/event cases.
6. Explain replay attacks, duplicate deliveries, timeouts, retries, and why consumers need **idempotency**.
7. Design secret storage/rotation, safe logging, and endpoint validation.
8. Practice testing valid/invalid signatures with sample data and build a deployment checklist.

## 2. Trust Model of a Webhook

Suppose private repository `acme-eng/checkout-api` has a webhook pointing to the endpoint:

```text
https://events.example.net/webhooks/bitbucket
```

When `repo:push` or `pullrequest:fulfilled` occurs, Bitbucket sends a `POST` request containing JSON about the activity. An attacker who knows the URL can still send HTTP requests to it from their own machine if the endpoint is open to the Internet. **An obscure URL, a secret placed in a query string, or a self-asserted `X-Event-Key` header is not enough to authenticate the sender.**

```mermaid
flowchart LR
    BB["Bitbucket Cloud<br/>webhook + secret"]
    TLS["HTTPS / TLS<br/>certificate verification"]
    API["Webhook endpoint<br/>reads raw body"]
    HMAC{"Valid HMAC?"}
    SCOPE{"Right repo, event,<br/>policy, unprocessed?"}
    Q["Persist / enqueue to<br/>processing queue"]
    REJ["Reject / do not run job"]
    BB --> TLS --> API --> HMAC
    HMAC -->|"Yes"| SCOPE
    HMAC -->|"No"| REJ
    SCOPE -->|"Yes"| Q
    SCOPE -->|"No"| REJ
```

Each layer addresses a distinct threat:

| Mechanism | Primary guarantee | What it does **not** guarantee |
| --- | --- | --- |
| **HTTPS/TLS with a valid certificate** | Encrypts transport, authenticates the endpoint server to the sender, and prevents network tampering. | Who sent the request to the server; any client can still POST over HTTPS. |
| **Webhook secret + HMAC** | The body matches a signature created from a secret known to the signer. | That the body was never replayed; that the event actor has permission for every downstream action. |
| **Repo/event/policy checks** | The event belongs to a repository, event type, and behavior the application is permitted to handle. | Transport security or anti-spoofing when the signature has not been checked. |
| **Idempotency and replay controls** | Prevents duplicate processing or double execution due to retries/replays. | A substitute for HMAC or access control. |
| **IP allowlist / firewall** | Narrows the network sources allowed to reach the endpoint. | Payload authenticity; IPs can change and proxy configuration can be misapplied. |

**Standard sequence:** read body as raw bytes → verify HMAC → parse/validate data → confirm repo and event type → deduplicate/authorize → durably persist job → return HTTP response.

## 3. Configuring HTTPS for the Webhook Receiver Endpoint

### 3.1. Minimum Requirements

1. Use a URL starting with `https://` and a domain name managed by the team.
2. Configure a valid TLS certificate matching the hostname, unexpired, with a complete intermediate certificate chain; prefer certificates issued by a trusted CA.
3. The receiving system (or reverse proxy/load balancer) must terminate TLS securely and forward the request body to the application **without modifying the content used to compute HMAC**.
4. Open only the ports and paths actually required. If using HTTP behind internal TLS termination, protect the internal hop under an approved trust model.
5. Maintain certificate renewal and TLS error monitoring so webhooks do not stop delivering upon expiration.

An HTTPS endpoint using a self-signed certificate can prevent Bitbucket from verifying the receiver's identity. Bitbucket Cloud's UI offers a **Skip certificate verification** option, but **it should not be enabled**: disabling certificate verification weakens defense against *man-in-the-middle* attacks. If a test environment needs special certificates, use a governed secure connectivity approach instead of carrying this exception into production.

### 3.2. How Does HTTPS Differ from HMAC?

- HTTPS is established **before the server processes the body**; it protects data in transit and lets Bitbucket confirm it is talking to the right server.
- HMAC is computed **over the body content** and checked by the server after receiving the request.
- An attacker can use valid HTTPS to send a forged request to your endpoint; without knowing the webhook secret, they cannot produce a valid HMAC for arbitrary content.
- If the secret is leaked, HTTPS **cannot save** payload authentication: anyone with the secret can sign forged bodies. Therefore, secrets must be protected and rotated.

## 4. Creating a Webhook with a Secret in Bitbucket Cloud

Users creating/updating repository webhooks need **repository administrator** permission per Bitbucket Cloud guidance.

1. Open the right repository and confirm the workspace and repository slug.
2. Next to the repository name, select **More actions (…) → Settings**.
3. Under **Workflow**, select **Webhooks → Add webhook**.
4. Enter a descriptive **Title**, e.g., `CI events receiver`.
5. Enter the **HTTPS URL** with verified TLS and the exact endpoint path.
6. In the **Secret** field, click **Generate secret** or enter a high-entropy random string; use a **separate secret per webhook/integration** when manageable.
7. Transfer the secret via a secure channel to the receiving application's **secret manager** or protected configuration; never paste it into a Git repository, PR, public doc, or URL.
8. Keep the webhook **Active** when ready to receive events. Select only the **Triggers** actually needed, such as Repository push or PR merged.
9. **Do not enable Skip certificate verification** for production.
10. Click **Save**, then verify the webhook list and configuration.

Per Atlassian documentation, **a secret cannot be viewed again or retrieved from the UI after saving**. If a secret is lost, generate/set a new secret and update the receiver in coordination instead of trying to recover it from the UI.

### 4.1. When Creating Webhooks via REST API

The Bitbucket Cloud REST API allows creating/updating a webhook with a `secret` property. When a webhook has a secret, the system generates the `X-Hub-Signature` header on deliveries; if there is no secret or an empty secret, no signature **is generated**.

Therefore, production endpoints should enforce a policy to **reject requests missing a signature**, never treating unsigned webhooks as a "compatibility mode" that continues running jobs.

## 5. How Does the HMAC SHA-256 Signature Work?

Bitbucket Cloud currently sends the signature in the header:

```http
X-Hub-Signature: sha256=<64-hex-characters>
```

The general format follows WebSub's `method=signature`, where:

- `method`: the hash algorithm used in HMAC; Bitbucket Cloud currently uses **sha256**, though Atlassian notes this may change in the future.
- `signature`: the **hex digest** of the HMAC computed from the **webhook secret** and the **original body**.
- The secret is the **HMAC key**, not a string prepended or appended to the body for a plain SHA-256 hash.

Conceptually:

```text
digest = HMAC_SHA256(key = webhook_secret, message = raw_request_body)
header = "sha256=" + lower_hex(digest)
```

### 5.1. Why Must You Capture the Raw Request Body?

HMAC depends on **every byte**, not JSON semantics. Two JSON strings representing the same object with different whitespace produce different signatures:

```json
{"event":"push","count":1}
```

```json
{
  "event": "push",
  "count": 1
}
```

If middleware parses JSON first and then calls `JSON.stringify` or pretty-prints it to compute HMAC, bytes can change due to whitespace, property order, or encoding. The result will not match Bitbucket's signature.

**Correct:** Compute HMAC over the **raw bytes Buffer** received by the HTTP server; only after the signature validates should you call `JSON.parse` to read repository/event fields. For bodies containing Vietnamese or other Unicode characters, preserve the raw UTF-8 bytes. Proxies, WAFs, or middleware that alter the body before verification will cause hard-to-diagnose failures.

### 5.2. Why Use Constant-Time Comparison?

Comparing strings with `===` or `==` can short-circuit on the first differing byte. Under certain threat models, timing differences can leak information helping an adversary deduce the secret value.

Use `crypto.timingSafeEqual` (Node.js), `hmac.compare_digest` (Python), or an equivalent API. When comparing two Buffers in Node.js, **check that their lengths match first** because `timingSafeEqual` throws an error if lengths differ. Also reject malformed signatures before hex decoding.

### 5.3. Enforce the Exact Algorithm, Do Not Open Weak Modes

The endpoint can strictly accept `sha256=<64 hex>` per current Bitbucket Cloud behavior; if Atlassian later changes the algorithm, check the documentation and add the new algorithm **via an allowlist**. Never blindly trust any `method` string claimed by the request, and never enable legacy/weak algorithms just to "make it work."

## 6. Node.js/Express Example: Verifying HMAC with Raw Body

The snippet below is a **runnable illustrative receiver**. It only verifies the delivery and returns `204 No Content`; **it does not run CI jobs, deployments, or queue writes**. In a real system, persist the event to a durable queue and only acknowledge success after safe persistence.

Assumptions:

- Node.js and Express are installed in the webhook receiver application project (not in the curriculum repository).
- An HTTPS reverse proxy forwards `POST /webhooks/bitbucket` to the app without modifying the payload.
- `BITBUCKET_WEBHOOK_SECRET` holds the secret saved in Bitbucket.
- `EXPECTED_REPOSITORY_UUID` holds the exact UUID of the permitted repository from trusted configuration.
- The webhook subscribes only to `repo:push` in this example.

```javascript
"use strict";

const express = require("express");
const { createHmac, timingSafeEqual } = require("node:crypto");

const secret = process.env.BITBUCKET_WEBHOOK_SECRET;
const expectedRepoUuid = process.env.EXPECTED_REPOSITORY_UUID;
if (!secret || !expectedRepoUuid) {
  throw new Error("Missing required webhook configuration");
}

const app = express();

// IMPORTANT: Webhook route uses raw body before any global express.json().
app.post(
  "/webhooks/bitbucket",
  express.raw({ type: "application/json", limit: "256kb" }),
  (req, res) => {
    if (!Buffer.isBuffer(req.body)) {
      return res.sendStatus(415);
    }

    const supplied = req.get("X-Hub-Signature");
    if (
      typeof supplied !== "string" ||
      !/^sha256=[0-9a-f]{64}$/i.test(supplied)
    ) {
      return res.sendStatus(401);
    }

    // Compute HMAC SHA-256 over RAW BYTES, not JSON.stringify(body).
    const digest = createHmac("sha256", secret)
      .update(req.body)
      .digest();
    const received = Buffer.from(supplied.slice("sha256=".length), "hex");

    if (
      received.length !== digest.length ||
      !timingSafeEqual(received, digest)
    ) {
      return res.sendStatus(401);
    }

    // Parse JSON only after signature verification succeeds.
    let payload;
    try {
      payload = JSON.parse(req.body.toString("utf8"));
    } catch {
      return res.sendStatus(400);
    }

    if (payload?.repository?.uuid !== expectedRepoUuid) {
      return res.sendStatus(403);
    }
    if (req.get("X-Event-Key") !== "repo:push") {
      return res.sendStatus(403);
    }

    // DEMO: perform no side effects; only confirm request validity.
    // Production: validate event schema further, prevent replay,
    // persist to durable queue; ACK only after persistence succeeds.
    return res.status(204).end();
  }
);

// Run internally behind a TLS reverse proxy; do not expose this port publicly.
app.listen(Number(process.env.PORT || 3000), "127.0.0.1");
```

**Security highlights in this example:**

1. No secret in source code; the app refuses to start if the secret is missing.
2. `express.raw` captures a Buffer on the **exact webhook route**. Never place `express.json()` or a body parser consuming requests before this route.
3. The `X-Hub-Signature` header must match an explicit format, currently accepting only sha256.
4. `createHmac` operates on the raw Buffer; `timingSafeEqual` compares two equal-length binary digests.
5. Requests missing a signature or failing verification return `401` before JSON parsing.
6. Properly signed bodies with invalid JSON receive `400`; repositories or events outside policy receive `403`.
7. The demo endpoint **has no side effects**: `204` confirms validation only, without pretending a pipeline ran.

**What must be added before production:** `413 Payload Too Large` error-handling middleware, per-IP rate limiting, durable deduplication, queue persistence, monitoring, timeouts and circuit breakers, strict payload schema validation, internal retries, secret rotation/multi-webhook secret handling, and a policy to query the Bitbucket API to verify live state for critical actions.

### 6.1. Why Middleware Ordering Matters So Much

If the application registers:

```javascript
app.use(express.json());
```

**before** the webhook route, `req.body` may become a parsed object instead of a raw Buffer. Place the raw route before any global JSON parser, use the framework's `rawBody` capture hook, or apply an equivalent mechanism. Never serialize an object back into JSON to compute the signature.

When running behind a reverse proxy, ensure the proxy does not transcode, compress/decompress, or mutate the body before HMAC verification. If an environment prevents capturing raw bytes, fix the request ingestion layer instead of turning off signature checks.

## 7. Testing HMAC with Atlassian's Official Test Vector

Atlassian provides a test vector independent of live webhooks:

| Component | Value |
| --- | --- |
| Secret (TEST ONLY) | `It's a Secret to Everybody` |
| Raw body | `Hello World!` |
| Algorithm | `sha256` |
| Expected hex HMAC | `a4771c39fbe90f317c7824e83ddef3caae9cb3d976c214ace1f2937e133263c9` |
| Expected header | `sha256=a4771c39fbe90f317c7824e83ddef3caae9cb3d976c214ace1f2937e133263c9` |

**The secret in the table is a public string for testing—never use it as a real webhook secret.**

JavaScript example computing the signature:

```javascript
const { createHmac, timingSafeEqual } = require("node:crypto");

const secret = "It's a Secret to Everybody"; // TEST VECTOR ONLY
const body = Buffer.from("Hello World!", "utf8");
const received =
  "sha256=a4771c39fbe90f317c7824e83ddef3caae9cb3d976c214ace1f2937e133263c9";
const calculated = "sha256=" +
  createHmac("sha256", secret).update(body).digest("hex");

const a = Buffer.from(calculated, "utf8");
const b = Buffer.from(received, "utf8");
console.log(a.length === b.length && timingSafeEqual(a, b));
// Expected: true
```

If the official vector fails to match, check the apostrophe in the secret, exclamation mark, trailing newline in the body, UTF-8 encoding, and hex output encoding. Never alter incoming data by trimming or reformatting just to make a signature match: **in live requests, the body must remain untouched as received**.

### 7.1. Mandatory Test Matrix

| Case | Submitted data | Expected outcome |
| --- | --- | --- |
| **T1 — Standard HMAC** | Secret/body per official vector. | Digest matches; comparison returns true. |
| **T2 — Modified body** | Change `Hello World!` to `Hello World?` while keeping the old signature. | HMAC rejected. |
| **T3 — Wrong secret** | Right body, computed with a different secret. | HMAC rejected. |
| **T4 — Missing header** | POST without `X-Hub-Signature`. | Return 401, do not process event. |
| **T5 — Malformed header** | `sha256=xyz`, truncated hex, or unexpected characters. | Return 401 cleanly without throwing an exception. |
| **T6 — Different algorithm** | `sha1=...` when policy only permits sha256. | Rejected by allowlist. |
| **T7 — Reformatted JSON** | Sign single-line string, transmit pretty-printed copy. | Rejected because bytes differ. |
| **T8 — Valid body but wrong repo** | Valid HMAC with same secret, different `repository.uuid`. | Return 403, do not run job. |
| **T9 — Same event redelivered** | Duplicate delivery from retry or replay. | Produces no second side effect once already processed. |
| **T10 — Payload too large** | Exceeds service body limit. | Return 413/appropriate error path without exhausting resources. |

T1 is an **HMAC unit test**, not a direct test of the Section 6 endpoint (since that endpoint requires JSON and a repository UUID). For end-to-end testing, use a sandbox repository, a dedicated test secret, and an event with a real JSON payload.

## 8. Which Headers Should Be Read and How Much to Trust Them?

Bitbucket Cloud sends several metadata headers:

| Header | Practical use | Security limitation |
| --- | --- | --- |
| `X-Hub-Signature` | HMAC verifying the raw body when the webhook has a secret. | Must be **recomputed and compared**; the header is merely a claim until verified. |
| `X-Event-Key` | Identifies event type such as `repo:push`, `pullrequest:created`, `pullrequest:fulfilled`. | **Not a signature** and does not prove the event is authentic. |
| `X-Hook-UUID` | Identifies the webhook subscription emitting the delivery. | Can serve as a **lookup key for candidate secret**, but HMAC must be checked before trusting the request. |
| `X-Request-UUID` | Assists request correlation/troubleshooting. | Does not replace HMAC or replay protection. |
| `X-Attempt-Number` | Reflects Bitbucket's delivery attempt number. | Does not indicate whether the request has already been processed. |

Bitbucket Cloud computes the signature over the **body**, not all headers. Thus, someone without the secret could forge an `X-Event-Key` header; **verifying the body HMAC alone does not cryptographically bind headers to the event type**. After authenticating the body, the application must still verify:

- Is the event key in the allowed set?
- Does the payload structure match the event key?
- Does `repository.uuid` or equivalent identifier in the body match a registered repository?
- Do branch/PR/commit fields satisfy business policy?
- For high-impact actions (e.g., deployment), should the Bitbucket API be queried with a separate read credential to confirm live state?

If multiple webhooks point to one endpoint, store a **hook UUID → secret** mapping in secure configuration. Use `X-Hook-UUID` strictly as a **hint to look up the secret**, verify the HMAC with that secret, and then check that metadata/body belong to the expected subscription and repository. Never grant permissions based solely on the hook UUID header.

## 9. Replay Protection and Handling Duplicate Deliveries

### 9.1. HMAC Does Not Include Timestamp Freshness by Default

Someone who obtains a **previously valid body and signature** could replay that exact pair. The HMAC still matches because the body has not changed. Bitbucket Cloud signatures as described above **do not inherently enforce request expiration**. Therefore, never claim "having HMAC eliminates replay attacks."

Required measures:

1. Use TLS and restrict logging of payloads/signatures to reduce exposure of valid deliveries.
2. Record an idempotency key **durably** before executing side effects.
3. Build keys from the event's **business identifiers**, such as repository UUID + event type + commit/PR ID + relevant state transition.
4. Store states such as `PENDING`, `PROCESSING`, `DONE`, or equivalent to handle redeliveries safely.
5. For sensitive actions, re-verify PR/branch state via REST API and execute under least privilege.

`X-Request-UUID` is useful for correlation, **but should not be the sole replay defense** unless its stability across attempts is verified. For events lacking clear business identifiers, you can fingerprint the raw body alongside hook/repository/event within an appropriate retention window, while distinguishing two legitimate events that happen to share identical payloads.

### 9.2. Queue-Based Receiver Architecture

```mermaid
flowchart TD
    A["HTTPS POST receives raw body"]
    B{"Signature + repo/event valid?"}
    C{"Idempotency key already processed?"}
    D["Persist event to durable queue/DB"]
    E["Fast 2xx ACK"]
    W["Worker processes with retry/backoff"]
    X["401/403 or 400"]
    K["2xx: event already received"]
    Z["5xx when unable to persist<br/>and Bitbucket retry is needed"]
    A --> B
    B -->|"No"| X
    B -->|"Yes"| C
    C -->|"Processed"| K
    C -->|"New"| D
    D -->|"Success"| E --> W
    D -->|"Transient failure"| Z
```

If the service returns `200/202/204` **before writing the event to the queue** and crashes, Bitbucket may treat the delivery as successful and not resend it. For real workloads, ACK only after safely persisting data for processing or completing the work safely.

### 9.3. Timeouts, Retries, and Payload Size Limits

Per Atlassian's troubleshooting guide:

- If Bitbucket receives no response within roughly **10 seconds**, the delivery is marked timeout; offload long processing to a worker after a fast ACK.
- For **HTTP 500–599** responses, Bitbucket may retry up to **two more times**; receivers must tolerate duplicate deliveries.
- Cloud webhook payloads have a limit around **256 KB**; oversized payloads may fail to trigger/deliver per documented behavior.

Do not rely on infinite retries from Bitbucket. Set up alerts, keep summary delivery logs, and implement reconciliation for critical events. For clear authentication failures, return 401/403 rather than 5xx so they are not treated as transient server errors.

## 10. Storing, Authorizing, and Rotating Webhook Secrets

### 10.1. What Does a Strong Secret Look Like?

- Use a cryptographic random generator or Bitbucket's **Generate secret** button—never repository names, user passwords, or guessable strings.
- Use distinct secrets per webhook/consumer whenever feasible.
- A secret is not a Bitbucket API token and carries no API permissions, yet **anyone who knows the secret can sign forged payloads** for that webhook.
- Never place secrets in URL query parameters, commits, `bitbucket-pipelines.yml`, Docker images, screenshots, PR comments, or log files.

Store secrets in a secret manager or securely managed environment variables; grant read access only to the webhook receiver process or signature-verifying service. Restrict CI configuration read access and enforce role-based access control.

### 10.2. Secret Rotation Procedure

1. Generate a new random secret and identify which webhook will be updated.
2. Update the receiver's secret store and prepare the cutover window.
3. If supported, use a **brief overlap window** during which the receiver temporarily accepts **both the explicitly configured old and new secrets**.
4. Update the webhook Secret in Bitbucket Cloud; verify new deliveries validate with the new secret.
5. Remove the old secret as soon as the new flow is confirmed healthy; verify all service/runner instances picked up the update.
6. Record timestamp, operator, webhook ID, and verification result **without logging the secret value**.

During the overlap window, the old secret remains valid for authentication, so do not extend it unnecessarily. If a secret is exposed, rotate it immediately in an emergency and audit any actions that may have been triggered; do not merely change the URL.

### 10.3. When Managing Multiple Webhooks or Workspaces

Do not share a single secret across the entire organization unnecessarily. Keep the `X-Hook-UUID → secret` mapping in trusted configuration; after HMAC passes, also verify the repository UUID and allowed events for that hook. A secret for repository A's webhook **must never allow triggering jobs for repository B**.

## 11. Logging, Monitoring, and Endpoint Protection

Log useful operational fields without exposing sensitive data:

| Log | Avoid logging |
| --- | --- |
| Timestamp, route, HTTP status, latency. | Webhook secret, Authorization headers. |
| Hook UUID/request UUID for correlation, sanitized for logs. | Full raw body containing repo, PR, user, or sensitive metadata. |
| Event type, authorized repository ID, HMAC result `valid/invalid`. | Full HMAC signature in public logs. |
| Idempotency key or secret-free fingerprint. | Tokens in URLs, payloads with credentials or personal data. |
| Error code, retry count, enqueued job count, worker outcome. | Stack traces or responses exposing internal config to clients. |

Additional controls:

- **Rate limits and body size limits** at/before the receiving route to prevent CPU abuse during HMAC computation or memory exhaustion.
- **IP allowlist** matching Bitbucket Cloud's published IP ranges if appropriate for your firewall, treated strictly as a secondary layer; track IP updates and configure proxies accurately.
- **WAF/reverse proxy** must not modify the body prior to signature verification; restrict body logging at these tiers.
- **Schema validation** after HMAC passes: never trust paths, URLs, or shell arguments from events; prevent SSRF/command injection.
- **Least-privilege credentials** for workers reading PRs, calling APIs, starting CI/CD, or deploying.
- **Monitor 401/403 rates, 5xx, timeouts, duplicate events, and queue backlog**; alert when an integration stops receiving expected valid events.

HMAC proves a request was signed with a shared secret; **it does not prove the commit or PR author has permission to deploy to production**. If an event can lead to deployment, still enforce branch protections, approvals/merge checks, deployment environment gates, CI runner permissions, and release identity checks.

## 12. Lab: Securing the Payments Team Webhook

### 12.1. Scenario

The team has an illustrative private repository `acme-eng/checkout-api`. Webhook `payments-ci-events` sends `repo:push` to `https://events.example.net/webhooks/bitbucket`. The receiver must verify the secret before creating a CI job. Roles:

- **An**: developer with Write permission on feature branches.
- **Bình**: reviewer checking PRs.
- **Chi**: repository admin configuring the webhook and provisioning the secret per process.
- **Dũng**: receiver/CI operator managing secrets and logs.

The lab objective is to prove the endpoint **rejects unauthenticated requests**, not to deploy the actual application.

### 12.2. Lab Steps

1. Chi creates a **webhook in the sandbox repository** using a real team-controlled HTTPS URL with certificate verification enabled.
2. Chi generates a strong secret; Dũng stores it in the secret manager and configures the receiver without copying the secret into Git.
3. Dũng verifies the HMAC function against the official `Hello World!` test vector.
4. Dũng runs the demo receiver (or a queue-backed version) and verifies `EXPECTED_REPOSITORY_UUID`.
5. An pushes a commit **to a sandbox feature branch** to trigger `repo:push`; do not push directly to `main`.
6. Inspect the webhook delivery history in Bitbucket and confirm the valid request receives `204` from the demo receiver.
7. Execute unit tests T2–T8 to prove modified bodies/headers are rejected; **never use a production secret in tests**.
8. Simulate a duplicate delivery in a test environment and verify idempotency if a worker is implemented.
9. Dũng enables error monitoring and records results; Chi reviews webhook permissions and secret rotation policy.

### 12.3. Verification Table

| Item to verify | Expected result | Evidence |
| --- | --- | --- |
| URL/Certificate | Valid HTTPS; Skip certificate verification disabled. | Webhook/TLS configuration. |
| Secret | Randomly generated and stored securely. | `secret_set` status or config entry, **without revealing secret**. |
| HMAC test vector | Digest matches the official signature. | Unit test output. |
| Valid delivery | Valid signature, right repo/event; demo returns 204. | Logs containing only sanitized metadata. |
| Invalid signature delivery | Returns 401, no job launched. | Negative test result. |
| Invalid repo/event | Returns 403 or corresponding rejection. | Policy test result. |
| Modified body | HMAC mismatch even if JSON still parses. | Raw-body tamper test. |
| Duplicate delivery | Produces no extra side effects. | Idempotency record in sandbox. |
| Secret rotation | Deliveries with new secret succeed; old secret rejected. | Redacted rotation record. |

**Passing criteria:** The learner explains why **HTTPS and HMAC do not replace each other**, identifies the exact bytes used for HMAC, and proves altered or unsigned requests are rejected; production systems must add idempotency and business authorization checks.

## 13. Diagnosing Webhook Issues

Bitbucket Cloud provides a UI to inspect webhook request history:

1. Open repository → **Settings → Webhooks**.
2. On the webhook to inspect, select **View requests**.
3. If history is not yet enabled, click **Enable history**, then emit a test event.
4. Click **Load new requests**, and open **View details** to inspect timestamps, status codes, and request/response details.
5. Correlate with receiver logs, avoiding copying secrets or sensitive payloads into public tickets.

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| No new deliveries | Webhook inactive, wrong trigger, oversized payload, or no matching event. | Check Active, Triggers, size, View requests, and actual events. |
| `NETWORK ERROR` | DNS, firewall, port, route, or unreachable server. | Check HTTPS URL, firewall, and DNS; allowlist IPs if required by network policy. |
| TLS certificate error | Expired certificate, wrong hostname, or missing CA chain. | Fix TLS/certificate; **never enable Skip certificate verification** to bypass production errors. |
| `401 Unauthorized` | Missing `X-Hub-Signature`, wrong secret, mutated body, or unsupported algorithm. | Check both sides' secrets, raw bytes, parser ordering, and `sha256=hex` format. |
| `403 Forbidden` | Repo UUID/event not allowlisted, or policy rejection. | Cross-check hook UUID, repo UUID, event, and authorization config. |
| `400 Bad Request` | Malformed JSON or schema failure after verification. | Check payload structure, charset, and input limits. |
| `413 Payload Too Large` | Receiver rejects payload exceeding limit. | Configure appropriate size limit and event scope; keep Cloud limits in mind. |
| `500–599` then repeated deliveries | Receiver error or queue unavailable; Bitbucket retries per policy. | Fix transient bug, apply idempotency, inspect retries/attempts. |
| `TIMEOUT` | Processing too slow; failed to respond before Cloud threshold. | Enqueue quickly then ACK; run heavy work in worker. |
| Signature mismatch only on Unicode payloads | Transcoding, altered line endings, or re-serialized body. | Compute HMAC on raw Buffer, preserving UTF-8. |
| Valid signature triggers job on wrong repo | Checked HMAC without verifying `repository.uuid` or scope. | Enforce hook/secret → repository/event binding and verify policy. |
| Multiple jobs for a single push | Retry/replay or overlapping webhook subscriptions. | Use idempotency keys and audit webhook/trigger lists. |

### 13.1. Layered Investigation Order

**TLS/network → webhook Active/Triggers → signature header present → raw body/HMAC → schema/repository/event → idempotency → queue/worker → business action.**

Do not rush to disable certificate verification, remove HMAC, or broaden permissions before identifying which layer failed. In production, any change to security controls must be reviewed like a critical code change.

## 14. Production Deployment Checklist

- [ ] Receiving webhook URL uses **HTTPS** with a trusted CA certificate, exact hostname, and renewal/monitoring.
- [ ] **Skip certificate verification** is not enabled.
- [ ] Secret is sufficiently random, unique per webhook/consumer, and stored only in a secret manager.
- [ ] No secrets appear in URLs, source code, PRs, pipeline YAML, or logs.
- [ ] Receiver rejects requests missing or failing `X-Hub-Signature`.
- [ ] HMAC is computed on the **raw request body**; JSON is never parsed/re-serialized before verification.
- [ ] Header accepts only allowlisted hash algorithms; Cloud currently uses sha256.
- [ ] Signature comparison uses a constant-time API with a prior length check.
- [ ] After HMAC, receiver validates repository, event type, schema, branch/PR, and policy.
- [ ] `X-Event-Key`, `X-Hook-UUID`, and source IP are never trusted as standalone proof.
- [ ] Body size limits, rate limits, timeouts, and a durable queue are implemented.
- [ ] Idempotency keys are persisted so retries/replays create no duplicate side effects.
- [ ] 2xx ACK is returned only after safely recording the event; heavy work runs out-of-band.
- [ ] Secret rotation is planned with a short overlap window and rapid revocation capability.
- [ ] Raw bodies, signatures, and sensitive tokens are never written to logs or error responses.
- [ ] Monitoring covers TLS errors, 401/403, 5xx, timeouts, retries, and backlogs.
- [ ] Workers operate with least privilege; deployment tasks re-verify live state from Bitbucket.
- [ ] Official test vector unit tests and negative tests pass in sandbox.

## 15. Self-Check Questions

**Q1.** The endpoint already uses HTTPS. Can we drop the webhook secret since transport is encrypted?  
**A:** No. HTTPS protects the connection and authenticates the server to Bitbucket, but any client can send a POST over HTTPS. HMAC with a secret authenticates the delivery body.

**Q2.** Which header holds the signature on a Bitbucket Cloud webhook configured with a secret?  
**A:** `X-Hub-Signature`, currently formatted as `sha256=<64 hex characters>`.

**Q3.** Is HMAC computed over the parsed JSON object or the raw body?  
**A:** Over the **raw request body** byte-for-byte, before parsing or reformatting JSON.

**Q4.** If two JSON payloads have identical meaning but different whitespace, will their signatures match?  
**A:** No. HMAC depends on exact bytes; different whitespace formatting produces a different digest.

**Q5.** Why should you not use `===` to compare HMACs?  
**A:** Standard equality checks can leak information via timing differences. Use `timingSafeEqual` or an equivalent constant-time API after checking lengths.

**Q6.** If no secret is configured on a webhook, does Bitbucket Cloud automatically send `X-Hub-Signature`?  
**A:** No. Production endpoints should reject deliveries missing signatures when policy requires a secret.

**Q7.** Should you enable `Skip certificate verification` as a quick fix for an expired certificate?  
**A:** Not in production. Fix the certificate/CA chain and hostname; disabling verification introduces MITM risk.

**Q8.** The signature is valid, but `repository.uuid` differs from the permitted repository. Should CI run?  
**A:** No. Enforce the binding between the secret/hook, repository, and event type before allowing processing.

**Q9.** Does the header `X-Event-Key: pullrequest:fulfilled` by itself prove a PR was merged?  
**A:** No. The header is not signed and can be forged. After HMAC, validate payload structure and call the REST API to confirm PR state before critical actions.

**Q10.** Does HMAC prevent all replay attacks?  
**A:** Not yet. A previously captured request with a valid body and signature can be replayed; idempotency, live state checks, and additional controls are needed.

**Q11.** A request takes 30 seconds to run a build before returning 200. Is that suitable for Bitbucket Cloud webhooks?  
**A:** No. Cloud enforces roughly a 10-second timeout; enqueue quickly, ACK, and run long tasks in a worker.

**Q12.** A webhook receives the same event twice due to a retry. Should the consumer run the deployment twice?  
**A:** No. Consumers need idempotency and live state checks; one event should produce only the intended valid side effect.

**Q13.** The secret was just changed in Bitbucket while the receiver still holds the old secret. What happens?  
**A:** HMAC verification fails and the receiver returns 401. Coordinate secret updates, verify new deliveries, and revoke the old secret.

**Q14.** When authenticating webhooks from multiple repositories, can you look up the secret using `X-Hook-UUID` and immediately trust that UUID?  
**A:** You can use the UUID as a **hint to select a candidate secret**, but you must verify the HMAC and then cross-check repository/event against trusted mappings before processing.

## 16. Key Takeaways

A secure Bitbucket Cloud webhook requires **valid HTTPS with certificate verification enabled**, a **strong secret**, **raw-body HMAC**, and **constant-time comparison**. The `X-Hub-Signature` header is trustworthy only after recomputation and successful verification; afterward, the application must still verify repository, event, permissions, and business state. In real operations, add **idempotency against replays/duplicates, durable queuing, fast responses, resource limits, secret rotation, and safe logging**. Never trade security to "get the webhook working" by turning off TLS verification or skipping signature validation.

### Official References

- [Atlassian — Manage webhooks (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/): creating webhooks, Secret, `X-Hub-Signature`, raw body, HMAC SHA-256, certificate verification controls, and test vector.
- [Atlassian — Event payloads (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/): `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID`, `X-Attempt-Number`, and event structures.
- [Atlassian — Troubleshoot webhooks](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/): View requests, Enable history, network/TIMEOUT errors, retries, and payload limits.
- [Atlassian — Bitbucket Cloud REST API: repository webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): creating and updating the secret property; signatures sent only when a secret is set.
- [Atlassian — Verify webhook signature with example Python code](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-python-sample-code-to-verify-webhook-signature/): verifying signatures against real Bitbucket Cloud payloads.

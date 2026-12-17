# Testing Webhooks During Development and Integration Deployment

Webhooks let Bitbucket notify another application immediately whenever events occur—such as **pushing a commit**, **creating a pull request**, **approving a PR**, or **merging a PR**. For instance, a team can use webhooks to wake up an external CI system, send review notifications to an internal channel, update a dashboard, or trigger a deployment workflow **once conditions are met**. However, "configured a URL" does not mean the integration works: network connectivity can fail, signatures can mismatch, payloads may differ from expectations, processing can be too slow, or the same event can be redelivered and execute work twice.

This lesson belongs to the **Webhook** chapter of the **COLLABORATION_BITBUCKET** module. Learners combine webhook testing with workspaces, Git repositories, access permissions, branches, pull requests/code reviews, merge checks, Bitbucket Pipelines, runners, and security to control code changes and team releases.

> **Core principle:** Webhook testing must verify **both the HTTP transport and the business effect**, not just receiving a `200` status. In **Bitbucket Cloud**, use **View requests → Enable history** and trigger **real events** on a test repository to verify end-to-end. **Bitbucket Data Center** adds a **Test connection** button, though connectivity checks never replace real push/PR testing. Every incoming webhook must have its signature verified and be processed safely before calling CI or deploying.

## 1. Learning Objectives

Upon completion, learners will be able to:

1. Explain the roles of **webhook**, **event**, **HTTP endpoint**, **payload**, **secret**, **request history**, and **receiver**.
2. Create a test webhook on **Bitbucket Cloud** with a URL, secret, and minimal trigger set.
3. Build a local receiver featuring **HMAC SHA-256 verification over the raw request body**, payload size limits, and fast responses.
4. Test across **three tiers**: simulated HTTP calls, real Bitbucket triggers, and downstream effect verification.
5. Read **View requests/Request details** on Cloud and **Event log/Test connection** on Data Center.
6. Explain Cloud's **10-second** timeout, **up to two additional 5xx retries**, **256 KB** payload limit, and their impact on idempotent design.
7. Diagnose **TLS, DNS, firewall, 401/403/404/429/5xx, timeout, HMAC, missing trigger, and payload** failures.
8. Roll out integrations across dev → staging → production with proper secrets, permissions, monitoring, rollback, and CI/CD checks.

## 2. What Is a Webhook and How Does Delivery Work?

A webhook is an **HTTP callback**: when a qualifying event occurs in a repository, Bitbucket sends an **HTTP POST** containing JSON data to the configured URL. The receiving service is called the **receiver** or **webhook consumer**.

A typical webhook setup includes:

| Component | Example | Purpose |
| --- | --- | --- |
| **Subject** | Repository `shop-team/checkout-api` | Event-emitting source |
| **Event trigger** | `repo:push`, `pullrequest:created` | Which events should be delivered |
| **URL** | `https://hooks.example.org/bitbucket/events` | Endpoint receiving HTTP POST |
| **Secret** | Random value stored in a secret manager | HMAC payload authentication |
| **Active** | Enabled | Allows deliveries; can be disabled to pause integration |
| **HTTPS/TLS** | Trusted certificate, valid hostname | Protects data in transit |
| **Receiver** | Team-operated API/worker | Validates, records, and processes events |
| **Observability** | Request history, logs/metrics/traces | Diagnoses root causes of errors |

### Processing Sequence

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant B as Bitbucket
    participant H as HTTPS Receiver
    participant Q as Durable Queue
    participant W as Integration Worker
    participant C as CI / Bot / Jira
    D->>B: Push or open/merge PR
    B->>H: POST JSON + X-Event-Key + X-Hub-Signature
    H->>H: Verify HMAC, enforce size limit, check event/repo
    H->>Q: Persist event + durable idempotency key
    H-->>B: Fast HTTP 2xx
    Q->>W: Authenticated job
    W->>C: Trigger action per policy
    C-->>W: Execution outcome
    W->>W: Log, internal retry, final status
~~~

This is a **recommended production architecture**, not a built-in Bitbucket feature. Bitbucket is responsible for **sending the request**; the receiving system is responsible for **validating and processing accurately and safely**. A `200` or `202` code only indicates the receiver accepted the HTTP request; it does not guarantee asynchronous downstream tasks finished.

### How Do Webhooks Differ from REST API, Pipelines, and Polling?

| Mechanism | Who initiates? | Purpose | Key limitations |
| --- | --- | --- | --- |
| **Webhook** | Bitbucket sends after an event | Notify external applications | Can duplicate, drop, or arrive late; receiver must secure endpoint |
| **Bitbucket REST API** | Application proactively calls | Query data / verify current state | Requires auth, scopes, rate-limit handling |
| **Bitbucket Pipelines** | CI/CD trigger on Bitbucket Cloud | Run builds/tests/deploys | Configured in `bitbucket-pipelines.yml`; webhooks do not replace pipelines |
| **Polling** | Application periodically queries | Sync data or recover missed events | Request overhead, latency, needs checkpoints |

For critical actions, receivers commonly **receive an event via webhook and then re-read current state via the API** before executing. For instance, receiving `pullrequest:fulfilled` only signals a PR just merged; before deploying to production, you must still verify environment, permissions, artifacts, and release state.

## 3. Bitbucket Cloud vs. Data Center: Do Not Mix Up Interfaces

| Aspect | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| Common config level | Webhooks at **repository** | Webhooks at **project or repository** |
| GUI path | Repository → **More actions (…) → Settings → Webhooks** | **Project settings → Webhooks** or **Repository settings → Webhooks** |
| Connectivity testing in GUI | Use **real events** and **View requests** per Cloud guide; do not assume a Test connection button exists | Has a **Test connection** button when creating/editing webhooks |
| Viewing history | **View requests → Enable history → Load new requests → View details** | **View details/Event log** on the Webhooks page |
| Cloud event headers | `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID`, `X-Attempt-Number` | Event schema/headers vary by instance version |
| Signing requests | `X-Hub-Signature` when Secret is set | HMAC when Secret is configured, per Data Center settings |
| Webhook limit | Cloud allows **up to 50 webhooks/repository** per docs | Depends on instance configuration/resources |
| Network to receiver | From Atlassian Cloud infrastructure to URL | From organization-hosted Bitbucket infrastructure |
| Project inheritance | Data Center's project-webhook inheritance does not apply identically | Project webhooks apply to child repositories |
| Overload protection | Cloud timeout/retries are documented | Configurable **circuit breaking** and concurrent delivery limits |

**Never copy Data Center URLs, payload parsers, or event keys straight to Cloud** without checking. Event names like `repo:push` and `pullrequest:fulfilled` are **Cloud** names. Data Center may use different event names such as `repo:refs_changed` or `pr:merged` in its instance payloads/APIs.

## 4. Before Testing: Design a Small, Safe Plan

### 4.1. Pick a Test Scope

Suppose a team has:

~~~text
Bitbucket Cloud workspace : shop-team
Test repository           : checkout-webhook-lab
Test branch               : feature/HOOK-81-test-events
Dev receiver              : https://<tunnel-host>/hooks/bitbucket
Staging receiver          : https://hooks-staging.example.org/bitbucket/events
Production receiver       : https://hooks.example.org/bitbucket/events
Events to test            : repo:push, pullrequest:created, pullrequest:fulfilled
Downstream action         : log only or post to a test channel
~~~

These hosts are **illustrative**, not live services. Never use a production release repository to test merge events, force-pushes, or broad tokens.

### 4.2. Required Permissions and Tools

- **Repository admin on Cloud** to create/edit webhooks in the repository; Read/Write users may not be able to alter settings.
- Permissions to create branches/push/PRs on the **test repository** to trigger events.
- A runtime environment for the receiver (Node.js, Python, Go, or another framework) capable of accepting HTTP POST.
- An **HTTPS address reachable by Bitbucket**. A laptop's `localhost` generally **cannot** be reached directly by Bitbucket Cloud.
- A random **Secret** existing only in a secret store or environment variable; the **exact same value** must be set in Bitbucket and the receiver.
- Tools to view app/CI logs and permission to read **Request history**.
- A test notification channel or sandbox API, never a bot carrying production deploy credentials.

### 4.3. Three Levels of Testing

| Level | Driven by you | What it verifies | What it cannot prove |
| --- | --- | --- | --- |
| **Unit/HTTP local** | Send simulated JSON POST via `curl`/HTTP client | Parser, HMAC, status codes, size limits, routing | Whether Bitbucket can actually deliver to your URL |
| **End-to-end integration** | Real push/PR on test repository | Triggers, network path, TLS, secret, event headers, delivery logs | Safe production behavior if policies aren't checked |
| **Staging/production smoke test** | Approved harmless event | Environment config, secrets, queues, monitoring, stability | Correctness across all event types or future failures |

**Never test solely with a self-crafted POST** and declare the Bitbucket webhook working: simulated requests only test the receiver. At least one **real event** plus delivery history inspection is required.

## 5. Creating a Webhook in Bitbucket Cloud

### 5.1. UI Configuration

1. Sign in to Bitbucket Cloud and open the **exact workspace and test repository**.
2. Next to the repository name, select **More actions (…) → Settings**.
3. Under **Workflow**, select **Webhooks → Add webhook**.
4. Set a **Title**, e.g., `checkout-staging-integration`.
5. Enter the test receiver's **HTTPS URL**. Ensure DNS hostname, path, and port are correct.
6. Enter a random **Secret** (strongly recommended); use the UI's secret generator or your organization's secret vault.
7. Keep **Active** checked when testing, or leave unchecked to save configuration first.
8. Under **Triggers**, select **Repository push** and required PR events. Default is usually push; do not select "all" if unused.
9. Keep **TLS certificate verification** enabled; never enable **Skip certificate verification** just because a dev cert is misconfigured.
10. Click **Save**. Verify the URL, trigger list, Active status, and secret custodian.

**Security note:** Once saved, a secret **cannot be viewed again** in Bitbucket per Atlassian guidance. If lost, set/rotate a new secret and sync the receiver; never hunt for secrets in commits or logs.

### 5.2. Choose Just Enough Triggers

| Need | Typical Cloud event key | Example handling |
| --- | --- | --- |
| Ref changes from push | `repo:push` | Wake up CI, update search index |
| New PR | `pullrequest:created` | Notify review team |
| PR updated | `pullrequest:updated` | Sync PR metadata |
| PR approved | `pullrequest:approved` | Update review dashboard |
| Approval withdrawn | `pullrequest:unapproved` | Re-evaluate review status |
| Change request added/removed | `pullrequest:changes_request_created` / `pullrequest:changes_request_removed` | Sync review status |
| PR merged | `pullrequest:fulfilled` | Run post-merge steps **per policy** |
| PR declined | `pullrequest:rejected` | Close review notification |
| Commit build status changed | `repo:commit_status_created` / `repo:commit_status_updated` | Track CI status |

**Beware of event loops:** a bot receiving `repo:commit_status_updated` that writes back a commit status can trigger another similar webhook. Filter by **event key, repository, build key, actor, and business state** to prevent loops.

### 5.3. Secrets and Networking

For Cloud webhooks configured with a Secret, incoming requests include the **`X-Hub-Signature`** header. Its value is typically `sha256=<hex HMAC>`, computed over the **raw HTTP request body** and registered secret.

The receiver must:

- Read **raw bytes** before parsing or reformatting JSON.
- Enforce an **allowed algorithm** (currently SHA-256).
- Compare signatures using **constant-time comparison**.
- Reject requests missing or failing signatures with `401` or `403`.
- After authentication, check that the repository is allowlisted and the event is permitted.

Allowlisting Atlassian IPs alone **does not replace HMAC**. At the same time, ensure firewalls permit Cloud's current documented IP ranges rather than hardcoding historical addresses. Valid HTTPS is the baseline requirement for Internet transport.

## 6. Testing During Local Development

### 6.1. Why Can't `localhost` Receive Cloud Webhooks?

A receiver running on a laptop, e.g., `http://127.0.0.1:3000/hooks/bitbucket`, is reachable only from that machine. Bitbucket Cloud runs on Atlassian infrastructure and cannot route to a developer's `localhost`.

To receive real events in dev, pick **one** organization-approved option:

1. Deploy the receiver to an **HTTPS dev/staging environment** reachable from Cloud.
2. Use a **controlled HTTPS tunnel** forwarding requests to `127.0.0.1:3000` during the test session.
3. If testing only parser/HMAC logic, send **local HTTP POSTs** without a live webhook.

**Never expose dev endpoints carrying secrets or deployment commands just for convenience.** If using a tunnel, enforce HMAC protection, limit session lifetime, avoid storing private payloads in public observability tools, and **delete or disable the test webhook/tunnel after testing**.

### 6.2. Testing Workflow with an HTTPS Tunnel

~~~text
Dev machine: receiver listening on 127.0.0.1:3000
       |
Approved HTTPS tunnel, session-scoped URL
       |
Bitbucket Cloud webhook URL = https://<tunnel-host>/hooks/bitbucket
       |
Push/create PR on test repository
       |
Bitbucket sends HTTP POST → tunnel → receiver
~~~

Steps:

1. Run the receiver locally and verify `GET /healthz` returns `200` (a health check, not a webhook test).
2. Start the organization's tunnel and verify the public HTTPS URL and TLS.
3. Use an HTTP client to send **one simulated POST with a valid signature** through the tunnel URL to verify routing.
4. Configure that URL and Secret in the **test repository's webhook**.
5. Perform a small push and inspect Cloud **View requests** alongside local logs.
6. Test a PR creation; verify the event key and handling differ from push.
7. Shut down the tunnel and **disable/delete the test webhook** when finished; rotate the secret if there is any exposure risk.

**Do not treat success in step 3 as proof of receiving real Bitbucket events.** Steps 5 and 6 prove end-to-end delivery.

## 7. Node.js Receiver Example with HMAC Verification

This example is for **learning and local testing**, requiring no frameworks or dependencies outside Node.js. It checks path, method, body size, signature, event key, and repository, then returns **202 Accepted**. In production, replace the log line with **persisting to a durable queue/database transaction** before acknowledging the request.

### 7.1. Sample `receiver.mjs`

~~~javascript
import http from "node:http";
import { createHmac, timingSafeEqual } from "node:crypto";

const PORT = Number(process.env.PORT ?? 3000);
const SECRET = process.env.BB_WEBHOOK_SECRET;
const EXPECTED_REPO = process.env.BB_EXPECTED_REPO ?? "shop-team/checkout-webhook-lab";
const ALLOWED_EVENTS = new Set([
  "repo:push",
  "pullrequest:created",
  "pullrequest:fulfilled",
]);

if (!SECRET) {
  throw new Error("Missing BB_WEBHOOK_SECRET");
}

function send(res, status, message) {
  res.writeHead(status, {
    "content-type": "text/plain; charset=utf-8",
    "cache-control": "no-store",
  });
  res.end(message);
}

function validSignature(rawBody, headerValue) {
  if (typeof headerValue !== "string") return false;
  // Example accepts only SHA-256; do not run arbitrary header-specified algorithms.
  if (!/^sha256=[0-9a-f]{64}$/i.test(headerValue)) return false;
  const supplied = Buffer.from(headerValue.slice(7), "hex");
  const expected = createHmac("sha256", SECRET).update(rawBody).digest();
  return (
    supplied.length === expected.length &&
    timingSafeEqual(supplied, expected)
  );
}

const server = http.createServer(async (req, res) => {
  if (req.method === "GET" && req.url === "/healthz") {
    return send(res, 200, "ok");
  }
  if (req.method !== "POST" || req.url !== "/hooks/bitbucket") {
    return send(res, 404, "not found");
  }

  const chunks = [];
  let bytes = 0;
  try {
    for await (const chunk of req) {
      bytes += chunk.length;
      if (bytes > 256 * 1024) {
        return send(res, 413, "payload too large");
      }
      chunks.push(chunk);
    }
  } catch {
    return send(res, 400, "cannot read body");
  }

  const rawBody = Buffer.concat(chunks);
  if (!validSignature(rawBody, req.headers["x-hub-signature"])) {
    return send(res, 401, "invalid signature");
  }

  const event = req.headers["x-event-key"];
  if (typeof event !== "string" || !ALLOWED_EVENTS.has(event)) {
    return send(res, 400, "unsupported event");
  }

  let payload;
  try {
    payload = JSON.parse(rawBody.toString("utf8"));
  } catch {
    return send(res, 400, "invalid JSON");
  }

  if (payload?.repository?.full_name !== EXPECTED_REPO) {
    return send(res, 403, "unexpected repository");
  }

  // DEV ONLY: log minimal fields; never run real deployments.
  console.log({
    event,
    repo: EXPECTED_REPO,
    hook: req.headers["x-hook-uuid"],
    requestId: req.headers["x-request-uuid"],
    attempt: req.headers["x-attempt-number"],
  });
  // PRODUCTION: persist durable job + dedupe before returning 2xx.
  return send(res, 202, "accepted for dev inspection");
});

server.listen(PORT, "127.0.0.1", () => {
  console.log("Webhook dev receiver listening on", PORT);
});
~~~

**Example limitations:** The receiver binds only to `127.0.0.1`, suitable behind an internal tunnel; it is **not a production server**. It lacks a database/queue, internal retries, idempotency, rate limits, structured auditing, TLS termination, and secret rotation handling. `202` in this example merely indicates a valid payload reached a dev process; **no downstream job was committed**.

### 7.2. Starting in Dev

In **Bash**:

~~~bash
# This secret is a dev example only; NEVER use in production
export BB_WEBHOOK_SECRET='local-test-secret-only'
export BB_EXPECTED_REPO='shop-team/checkout-webhook-lab'
node receiver.mjs
~~~

In **PowerShell**:

~~~powershell
$env:BB_WEBHOOK_SECRET = "local-test-secret-only"
$env:BB_EXPECTED_REPO = "shop-team/checkout-webhook-lab"
node .\receiver.mjs
~~~

In production, load secrets via a **secret manager/runtime injection**; never put real secrets in scripts, committed `.env` files, or documentation. When ending a dev session, clear sensitive environment variables per OS practice.

## 8. Testing Locally Over HTTP Before Enabling Live Webhooks

### 8.1. Preparing a Sample Payload

Create a test file `payload.json` **in an isolated practice directory** (do not commit secrets to Git):

~~~json
{
  "repository": {
    "full_name": "shop-team/checkout-webhook-lab"
  },
  "actor": {
    "display_name": "Test Developer"
  },
  "push": {
    "changes": [
      {
        "new": {
          "type": "branch",
          "name": "feature/HOOK-81-test-events",
          "target": { "hash": "abc1234" }
        },
        "old": null,
        "created": true,
        "closed": false
      }
    ]
  }
}
~~~

This is a **learner-crafted condensed payload**, not representative of every field Bitbucket actually sends. Use it solely to test the receiver; never treat `abc1234` as a real commit SHA.

### 8.2. Generating a Signature from the File's **Exact Bytes**

One way to generate the HMAC header in Bash with Node.js:

~~~bash
export BB_WEBHOOK_SECRET='local-test-secret-only'

SIG=$(node -e '
  const fs = require("node:fs");
  const crypto = require("node:crypto");
  const body = fs.readFileSync("payload.json");
  const digest = crypto
    .createHmac("sha256", process.env.BB_WEBHOOK_SECRET)
    .update(body).digest("hex");
  process.stdout.write("sha256=" + digest);
')

curl -i \
  -X POST http://127.0.0.1:3000/hooks/bitbucket \
  -H "Content-Type: application/json" \
  -H "X-Event-Key: repo:push" \
  -H "X-Hub-Signature: $SIG" \
  --data-binary @payload.json
~~~

Expected output if the receiver is running, the repo matches, and the signature is valid:

~~~text
HTTP/1.1 202 Accepted

accepted for dev inspection
~~~

**Why use `--data-binary @payload.json`?** Because the signature is computed over the file's **raw bytes**. Using `-d` or adding/removing newlines, whitespace, or altering encoding can break signature matching. Never copy JSON from logs and reformat it before checking HMAC.

In PowerShell, you can compute the signature with Node similarly:

~~~powershell
$env:BB_WEBHOOK_SECRET = "local-test-secret-only"
$signature = node -e 'const fs=require("node:fs"); const c=require("node:crypto"); const b=fs.readFileSync("payload.json"); process.stdout.write("sha256="+c.createHmac("sha256",process.env.BB_WEBHOOK_SECRET).update(b).digest("hex"));'
curl.exe -i -X POST "http://127.0.0.1:3000/hooks/bitbucket" -H "Content-Type: application/json" -H "X-Event-Key: repo:push" -H "X-Hub-Signature: $signature" --data-binary "@payload.json"
~~~

### 8.3. Testing an Invalid Signature

~~~bash
curl -i \
  -X POST http://127.0.0.1:3000/hooks/bitbucket \
  -H "Content-Type: application/json" \
  -H "X-Event-Key: repo:push" \
  -H "X-Hub-Signature: sha256=0000000000000000000000000000000000000000000000000000000000000000" \
  --data-binary @payload.json
~~~

Expected **`401 invalid signature`**; no job recorded or CI triggered. Other essential test cases:

| Case | Simulated modification | Expected result |
| --- | --- | --- |
| Valid signature | Payload unchanged after signing | `202` on dev receiver |
| Missing signature | Omit `X-Hub-Signature` header | `401` |
| Wrong secret | Signed with a different secret | `401` |
| Payload modified after signing | Change one character/whitespace in `payload.json` | `401` |
| Disallowed event | `X-Event-Key: pullrequest:updated` when receiver allows only 3 types | `400` |
| Different repository | `repository.full_name` outside allowlist; re-sign body properly | `403` |
| Invalid JSON with valid signature | Send unparseable raw text | `400` |
| Wrong path/method | POST to `/wrong-path` or GET to webhook endpoint | `404` |
| Body too large | Exceeds receiver limit | `413` or connection closed per client |
| Receiver down | Send to a port with no process | Connection refused / network error |

Never send production secrets through public request-testing tools. **Use a dedicated secret and repository for exercises**, and never capture real URLs or accounts in screenshots or forums.

### 8.4. Checking Atlassian's Official HMAC Test Vector

Bitbucket Cloud's **Manage webhooks** documentation provides a verification vector:

~~~text
Secret    : It's a Secret to Everybody
Payload   : Hello World!
Algorithm : sha256
X-Hub-Signature:
sha256=a4771c39fbe90f317c7824e83ddef3caae9cb3d976c214ace1f2937e133263c9
~~~

This vector is strictly for **signature unit tests**, never as a production secret. If your code generates a different signature for that exact byte string and secret, fix your HMAC implementation before testing live events.

## 9. End-to-End: Triggering Real Events on Bitbucket Cloud

Once the receiver is running and the webhook is Active with a valid HTTPS URL, try a **real Git/PR action** in a **training** repository.

### 9.1. Testing `repo:push`

In an authorized clone of the test repository:

~~~bash
git status --short --branch
git remote -v
git fetch origin
git switch -c feature/HOOK-81-test-events origin/main

# Make a safe documentation edit in the test repository, then:
git add README.md
git diff --cached
git commit -m "test: verify webhook delivery"
git push -u origin feature/HOOK-81-test-events
~~~

These commands assume `main` and `README.md` exist; otherwise substitute the test repository's actual branch and file. Do not run `git switch -c` if the branch already exists, and do not discard uncommitted changes. **Never force-push or test on production branches**.

Upon a successful push:

1. Bitbucket updates the branch.
2. Webhooks subscribed to **Repository push** evaluate sending POST `repo:push`.
3. The dev receiver verifies HMAC and repo/event.
4. The receiver logs event metadata.
5. Cloud request history shows the HTTP status returned by the receiver.

### 9.2. Testing `pullrequest:created`

1. Go to **test repository → Pull requests → Create pull request**.
2. Choose **source = feature/HOOK-81-test-events**, **destination = main**.
3. Set a title such as `HOOK-81: Test webhook created event`.
4. Create the PR per team permissions; no merge is required to test the created event.
5. Verify the receiver receives `X-Event-Key: pullrequest:created` and a payload containing PR details.
6. Confirm PR ID/source/destination in the downstream system.

### 9.3. Testing `pullrequest:fulfilled` in a Controlled Manner

The **PR merged** event is where unintended deployments most easily occur. Test it only when:

- The repository is purely a **sandbox** with no CI/CD configured to deploy to production.
- The PR is reviewed/merged per the test repository's policy.
- The receiver is in **dry-run** mode, logging only "would trigger deployment".
- The tester is authorized and permitted to merge in that environment.

If merging safely is not possible, **do not force a `fulfilled` event in production**. You can test parser logic using sanitized simulated/recorded payloads while restricting end-to-end tests to push/created.

## 10. Reading Request History in Bitbucket Cloud

Atlassian advises enabling **per-webhook history** to observe deliveries. History may be off initially; **enabling it records only new requests**.

### 10.1. Enabling and Viewing Logs

1. Open **Repository → Settings → Webhooks**.
2. Find the webhook to inspect and click **View requests**.
3. If **Enable history** appears, click it to start saving logs.
4. **Trigger a real event** such as pushing or creating a PR in the test repository.
5. Click **Load new requests** as needed to refresh the list.
6. Read **Event**, **Request time**, **Status**, and **View details**.
7. Inside **View details**, inspect **request headers/body**, **response headers/body**, and attempt history.

**Not seeing older historical events right after enabling history is not a webhook bug.** Emit a new event to verify.

### 10.2. Understanding Log Statuses

| Cloud log status | Common meaning | Next step |
| --- | --- | --- |
| `200` / `201` / `202` / `204` | Receiver responded successfully at HTTP layer | Verify **side effects**: did job/notification/build complete? |
| `400` | Receiver rejected invalid payload/event | Check schema/event, raw body, content-type |
| `401` / `403` | Auth/HMAC/allowlist/permissions rejected | Verify aligned secret, repo allowlist, and auth |
| `404` | Wrong URL path or missing route | Check endpoint, ingress, reverse proxy |
| `405` | Receiver does not accept POST | Fix method/routing configuration |
| `413` | Receiver rejected oversized body | Check size, Cloud payload limit, and design |
| `429` | Receiver rate limit/queue overloaded | Adjust capacity, backpressure; **do not assume Cloud always retries 429** |
| `500–599` | Receiver server error | Fix app; Cloud is documented to auto-retry up to two more times |
| **TIMEOUT** | Bitbucket received no response in time | Return 2xx quickly after enqueuing; check network/latency |
| **NETWORK ERROR** | TCP/DNS/TLS/firewall/route failed | Check DNS, certificate, IP allowlist, proxy/tunnel |

**Never equate 2xx with business success.** If the receiver returns `202` promptly yet the background queue worker crashes, Bitbucket still considers the delivery successful; logging, metrics, alerts, and internal retries are essential.

### 10.3. Cloud Timeouts and Retries

Per the **Troubleshoot webhooks** article:

- **Timeout: 10 seconds** if Bitbucket receives no response within that window.
- If the receiver returns **HTTP 500–599**, Bitbucket **automatically retries up to two more times** (up to three total attempts including the initial try).
- When multiple attempts occur, check **Request attempts**; the `X-Attempt-Number` header identifies the attempt.
- `X-Request-UUID` is useful for request correlation; **do not rely on it as the sole unique key guaranteeing deduplication across business logic**.
- **Cloud webhook payloads max out at 256 KB**; oversized payloads **may fail to fire without showing a clear error**.

These limits are **Cloud characteristics** and do not automatically apply to Data Center. **Never claim Bitbucket Cloud retries infinitely or guarantees exactly-once delivery**. For responses outside 5xx, verify logs and current documentation; never design critical event handling assuming 4xx/429 will be automatically retried.

## 11. Reading and Verifying Event Payloads

### 11.1. Bitbucket Cloud Headers

| Header | Meaning | How to use |
| --- | --- | --- |
| `X-Event-Key` | Cloud event type, such as `repo:push` | Dispatch only allowlisted events |
| `X-Hook-UUID` | UUID of emitting webhook | Check webhook/config and logs |
| `X-Request-UUID` | Request UUID | Correlation/tracing |
| `X-Attempt-Number` | Delivery attempt number | Retry diagnostics |
| `X-Hub-Signature` | HMAC of raw body when Secret is configured | **Authenticate before processing** |
| `Content-Type` | Request body format | Expect JSON and validate schema |

Read headers in **View details** rather than guessing from the payload alone. Even when the event header looks right, verify `repository.uuid`/`full_name` inside the body to prevent misrouting or webhook abuse.

### 11.2. Example `repo:push` Structure

Cloud `repo:push` payloads typically contain `actor`, `repository`, and `push.changes[]`. Each element describes a created/updated/deleted ref:

~~~json
{
  "repository": {
    "full_name": "shop-team/checkout-webhook-lab",
    "uuid": "{example-repository-uuid}"
  },
  "push": {
    "changes": [
      {
        "new": {
          "type": "branch",
          "name": "feature/HOOK-81-test-events",
          "target": { "hash": "abc1234" }
        },
        "old": {
          "type": "branch",
          "name": "feature/HOOK-81-test-events",
          "target": { "hash": "def5678" }
        },
        "created": false,
        "closed": false,
        "forced": false
      }
    ]
  }
}
~~~

**This is a condensed payload** to illustrate schema; the SHA and UUID values are placeholders. For `repo:push`:

- When a **branch is created**, `old` can be `null`.
- When a **branch is deleted**, `new` can be `null`.
- **A single push can change multiple refs**, so iterate through all of `push.changes[]`.
- `push.changes[].commits` per docs may include **at most the 5 most recent commits**, accompanied by a `truncated` flag. Never treat this array as the **complete commit list** for a large push; query the Bitbucket API when full history is needed.
- `forced: true` requires special handling if your system compares Git history.

### 11.3. Example `pullrequest:created` and `pullrequest:fulfilled`

A PR payload includes `pullrequest`, `repository`, `actor`, source/destination branches, and PR state:

~~~json
{
  "repository": {
    "full_name": "shop-team/checkout-webhook-lab"
  },
  "pullrequest": {
    "id": 42,
    "title": "HOOK-81: Test webhook",
    "state": "OPEN",
    "draft": false,
    "source": {
      "branch": { "name": "feature/HOOK-81-test-events" },
      "commit": { "hash": "abc1234" }
    },
    "destination": {
      "branch": { "name": "main" }
    }
  }
}
~~~

The event type resides in the **`X-Event-Key` header**, not necessarily in an `event` or `event_key` field inside the body. When handling PR merged events, check `state`, `merge_commit`, PR ID, and destination branch in the payload/REST API as appropriate. **Never treat PR created/approved as PR merged**, and never deploy based solely on PR title.

## 12. Handling Duplicates, Retries, and Out-of-Sync Tasks

### 12.1. Why Is Idempotency Mandatory?

Suppose a receiver gets `pullrequest:fulfilled` and calls an API to start a deployment. The worker deploys successfully, yet the HTTP response back to Bitbucket drops, causing Bitbucket to retry. If the receiver repeats the **deploy** or **creates another Jira ticket**, the fallout can be severe.

**Idempotent processing** means the same **business event** delivered multiple times produces the **intended side effect only once** or converges on the exact same state.

Examples:

| Task | Risk on duplicate delivery | Safe design |
| --- | --- | --- |
| Send notification | Spams two identical messages | Unique key by event/repo/PR |
| Create Jira bug | Creates two duplicate tickets | Look up existing ticket or use idempotency key |
| Start CI | Runs duplicate builds, wastes resources | Key by repo + SHA + job type |
| Create deployment | Redeploys unnecessarily | Idempotent deployment ID and release state checks |
| Sync dashboard | Overwrites fresh data with stale event | Version/timestamp check or query latest state |

### 12.2. Choosing Business-Driven Idempotency Keys

`X-Request-UUID` serves **request tracing**; for business effects, derive durable keys from verified data, such as:

~~~text
repo:push:
  repo UUID + ref name + new target SHA + ref action type

pullrequest:created:
  repo UUID + PR ID + event key

pullrequest:fulfilled:
  repo UUID + PR ID + merge commit SHA + event key

build status updated:
  repo UUID + SHA + build key + state/version
~~~

These are **design examples**, not universal keys fitting every event type. For `repo:push`, a push without a changed target SHA (edge case) or legitimate repeated events must be evaluated per business rules. For PR update events, a PR can genuinely be edited **many times**, so never key solely on PR ID and discard legitimate subsequent updates.

### 12.3. Production Implementation Pattern

~~~text
HTTP receiver
  1. Verify HTTPS/TLS at ingress; check raw-body HMAC.
  2. Validate event, repo allowlist, payload size/schema.
  3. Derive business idempotency key for the event.
  4. Inside transaction: insert new event into inbox/durable queue
     if absent; if already present, acknowledge duplicate.
  5. Return 2xx only after data is durably persisted.

Background worker
  6. Read event from queue; re-verify live state via Bitbucket API
     for high-impact decisions.
  7. Execute task using an idempotent API or conditional update.
  8. Save processed state, errors, and internal retry count.
  9. If retries exhaust, move to dead-letter queue + alert.
~~~

If the database/queue is down, **never return a fake `202`** that drops events; return an error per policy so Cloud retries when appropriate. At the same time, never run a service that **returns 5xx indefinitely**: Cloud retries are bounded and delivery-limited; add a **reconciliation** job that reads source state via API to catch gaps.

## 13. Monitoring Webhooks with Logs, Metrics, and Periodic Checks

### 13.1. Fields Worth Recording

| Log/metric field | Example | Meaning |
| --- | --- | --- |
| `received_at` | ISO-8601 UTC | When endpoint received request |
| `event_key` | `repo:push` | Business classification |
| `hook_uuid` | UUID | Identifies webhook config |
| `request_uuid` | UUID | Correlates with Cloud View requests |
| `attempt_number` | 1, 2, 3 | Identifies retries |
| `repository_uuid` | Repo UUID | Allowlist verification |
| `pr_id` / `commit_sha` | 42 / full SHA | Links to code and work item |
| `http_status` | 202 / 401 / 500 | HTTP-layer status |
| `latency_ms` | 83 | Timeout and latency monitoring |
| `queue_enqueued` | true/false | Was job durably persisted? |
| `deduplicated` | true/false | Was it a duplicate event? |
| `process_status` | success/retry/dead-letter | Business processing outcome |

Never log **Bearer tokens, webhook Secrets, raw Authorization headers, or full private payloads** by default. If payload capture is needed for debugging, **restrict access, limit retention, redact sensitive fields**, and follow organizational policy.

### 13.2. Alerts to Configure

- Sudden spikes in `5xx` or `401` responses.
- Rising **TIMEOUT** or **NETWORK ERROR** rates.
- Endpoint receives no events during expected active windows.
- Growing queue backlog, rising dead-letter count, or processing latency exceeding SLO.
- Unusual spikes in retries/deduplicated events.
- Events arriving from repositories or hook UUIDs outside the allowlist.
- Sudden HMAC failures immediately following secret rotation or ingress/TLS changes.

**Do not alert purely on "no webhooks in 5 minutes"** for quiet repositories; calibrate health probes and thresholds to realistic traffic.

## 14. Bitbucket Data Center: Test Connection, Event Log, and Circuit Breaker

Bitbucket Data Center is typically hosted internally by organizations. Webhooks can be created at the **project** or **repository** level; project webhooks are inherited by child repositories.

### 14.1. Creating and Testing Connectivity

1. Open **project → Project settings → Webhooks** or **repository → Repository settings → Webhooks**.
2. Click **Create webhook**.
3. Enter title, HTTPS URL, and authentication/Secret if configured.
4. Select appropriate **Webhook events**; push is typically default.
5. Click **Test connection** to check connectivity to the endpoint and record the result.
6. Set **Active** and click **Create**.
7. **Emit a real event** in a test repo (push/PR) to verify schema, signature, and business handling.
8. Open **Webhooks → View details/Event log** to inspect request outcomes and errors.

**Test connection only checks basic connectivity**; it does not prove event-specific payloads, permissions, deduplication, or downstream APIs work. Never skip steps 7 and 8.

### 14.2. Event Log and Circuit Breaking

Per **Bitbucket Data Center 10.2** documentation:

- When a webhook fails consecutively, a **circuit breaker** may temporarily **skip** new deliveries to protect the instance.
- The documented default threshold is **5 consecutive failures** before temporarily skipping.
- Skip duration backs off from roughly **10 seconds**, up to **10 hours** on continued failures.
- When too many webhook requests are concurrently active (documented default **250 in flight**), additional requests may be skipped until load subsides.
- These values are **configuration properties** adjustable by admins.

If **no requests appear in receiver logs**, do not look only at firewalls: Data Center may have **skipped the webhook due to circuit breaking or concurrency limits**. Inspect the Event log, server logs/JMX, and instance configuration.

### 14.3. Security Differences from Cloud

Data Center supports HMAC secrets, authentication, and URL variables like `project.key`, `repo.slug`, and `pr.fromRef.branchName` per version docs. For internal instances:

- Administrators must govern **outbound networking** from the Bitbucket server, DNS, proxies, and TLS.
- Webhook URLs can pose **SSRF** risks if authorized users can point the server at sensitive internal endpoints; restrict webhook creation rights and apply egress allowlists.
- Never casually turn off SSL/TLS verification for self-signed certificates; prefer a trusted internal CA.
- Never apply Cloud timeouts, retry counts, or schemas blindly to Data Center.

## 15. Promoting Integrations from Dev to Staging and Production

### 15.1. Separating Environment Configurations

| Attribute | Dev | Staging | Production |
| --- | --- | --- | --- |
| Repository | Sandbox/test repo | Approved staging repo or branch | Real repository per policy |
| Webhook URL | HTTPS tunnel or dev endpoint | Staging host with TLS | HA/TLS production host |
| Secret | Dev-only, short-lived | Dedicated secret | Dedicated secret, scheduled rotation |
| Downstream action | Log/dry-run | CI/Jira sandbox, test notices | Controlled real actions |
| Data | Synthetic or sanitized payloads | Staging data | Scoped by real permissions |
| Monitoring | Console/HTTP logs | Test metrics, traces, alerts | Monitoring/SLO/alerts, runbook |
| Rollback | Disable webhook/tunnel | Disable webhook/rollback receiver | Controlled rollback per change management |

**Never share the same secret and URL across all three environments.** Separation prevents dev events from triggering production deployments when a config is accidentally copied.

### 15.2. Phased Rollout Plan

1. **Design:** define event keys, repository allowlist, business side effects, owner, and rollback triggers.
2. **Local tests:** verify HTTP parser, raw-body signature, wrong secret, unsupported events, oversized bodies.
3. **End-to-end sandbox:** configure Cloud webhook, enable history, make push/PR, verify request details.
4. **Staging:** use real HTTPS, staging secret, full queue and workers; test retries, downtime, and duplicates.
5. **Security review:** verify TLS, ingress, firewall, IP allowlist if needed, rate limits, and CI/Jira scopes.
6. **Bounded load test:** simulate expected traffic against the staging endpoint; never blast load tests straight at Bitbucket Cloud.
7. **Deploy production receiver** before enabling production events; ensure health checks and permissions/secrets are ready.
8. **Enable webhooks incrementally:** start with low-risk events (e.g., PR created), then add push/PR fulfilled if needed.
9. **Harmless smoke test:** confirm 2xx, request IDs, event processing, audit records, and dashboards.
10. **Post-deploy monitoring:** error rates, latency, queue backlog, event counts, and downstream health.
11. **Rollback:** toggle webhook Active off or switch receiver to dry-run per runbook without accidentally deleting unprocessed events.

### 15.3. Rotating Webhook Secrets

When a secret reaches policy expiration or is suspected leaked:

1. Prepare the new secret in the secret manager and test on the staging receiver.
2. Plan the transition **per webhook**, avoiding long windows where Bitbucket and the receiver hold mismatched secrets.
3. Where supported, temporarily deploy **dual-secret verification during a bounded rotation window**, then remove the old secret.
4. Update the webhook Secret in Bitbucket; record operator and timestamp.
5. Emit a test event and confirm `X-Hub-Signature` verifies and history records 2xx.
6. Purge the old secret from receiver, logs, and vault per policy.

**Never put secrets in webhook URL query strings.** Query strings leak into access logs, monitoring, proxies, and screenshots. Never turn off HMAC just to "get past rollout."

## 16. Connecting Webhooks with PRs, Merge Checks, and CI/CD

### 16.1. Example: Webhook Waking Up Jenkins

~~~text
Bitbucket repo: repo:push
  -> Receiver verifies HMAC and filters branch
  -> Enqueue job keyed by repo + SHA + pipeline name
  -> Jenkins runs tests
  -> Jenkins posts commit/build status back to exact SHA
  -> Bitbucket PR displays build result
  -> Merge checks evaluate approvals, tasks, successful builds
~~~

**Never let a webhook receiver auto-merge a PR just from receiving a push event.** Merging remains governed by **branch restrictions, merge checks, and merger permissions**.

### 16.2. Bitbucket Pipelines Has Its Own Triggers

**Bitbucket Pipelines Cloud** runs from branch/PR triggers in `bitbucket-pipelines.yml` **without needing an external webhook** to start tests. Webhooks are valuable when:

- CI runs **outside Bitbucket** (Jenkins, Bamboo, or internal systems).
- Integrating with dashboards, notification bots, compliance systems, or Jira.
- Using a unified receiver across multiple event sources.

Never configure **both auto-triggered Pipelines and a webhook invoking the same job** without deduplication/idempotency; that can cause double builds, duplicate commit statuses, or conflicting deploy schedules.

### 16.3. When Merge Checks Block a PR

Example CI failing after a push:

~~~text
repo:push → external CI → status FAILED
PR: remains Open
Code review: 2 approvals
Merge check: require successful build on last commit
~~~

If Cloud uses **Premium with "Prevent a merge with unresolved merge checks" enabled**, merge checks can block merging based on build status. On **Free/Standard**, built-in checks may only warn. **A successful webhook delivery does not automatically turn on enforcement.**

### 16.4. PR Merged Does Not Equal Production Deploy

`pullrequest:fulfilled` is a **signal that a PR was merged**, not an unchecked "deploy now" order. When building release pipelines:

- Permit only destination repos/branches on an allowlist.
- Confirm PR state and merge commit via REST API for sensitive actions.
- Verify artifacts are built, scanned, and signed/verified per policy.
- Check approvals for the **deployment environment**, feature flags, and deploy windows.
- Use a **least-privilege** service account with rollback/audit tracking.
- On duplicate events, idempotency ensures the same artifact deploys only once per policy.

## 17. Securing Webhook Integrations

### 17.1. HMAC, TLS, and Never Trusting Unverified Payloads

Recommended verification sequence:

1. TLS terminates at a trusted ingress routing to the exact receiver.
2. Enforce method, route, `Content-Type`, body size, and rate limits.
3. Capture **raw body** and verify HMAC **before JSON parsing or side effects**.
4. Reject unsupported signature algorithms/formats.
5. Use constant-time comparison and secrets from a secret manager.
6. Validate `X-Event-Key`, repository UUID/full_name, and required branch/PR fields.
7. Validate JSON schema, handling missing/null fields and unsupported events.
8. Persist events durably, deduplicate, and process business logic under proper permissions.

**Never execute shell commands directly from `branch_name` or `PR title`** read from payloads. These are user-controlled strings that can hold special characters; use safe APIs/templates rather than string-concatenating into `bash -c`, SQL, internal URLs, or deploy commands.

### 17.2. SSRF Risks and Outgoing Webhooks

On **Data Center**, webhook URLs are outbound calls made by the Bitbucket server; if an authorized user sets an arbitrary URL, the server could be tricked into calling metadata endpoints or internal services. Mitigations:

- Restrict who can create/edit webhooks.
- Apply egress allowlists or a governed proxy at the infrastructure layer.
- Block access to metadata/management endpoints from the webhook tier.
- Monitor webhook URL inventories and audit unusual changes.

On the **receiver side**, never automatically fetch arbitrary URLs found inside payloads even after HMAC verification: payloads can carry user-influenced URLs. Only call allowlisted API domains when needed.

### 17.3. Replays and Duplicate Delivery

HMAC **proves the payload likely came from a configuration holding the secret**, but does not inherently prevent **replaying** a captured valid request. Implement:

- Business-event idempotency keys.
- Correlation/request tracing with receipt timestamps.
- If strict replay protection is required, add a proven anti-replay layer rather than assuming Cloud embeds signed timestamps in every webhook.
- Protect transport, logs, retention, and secrets; rotate on exposure.

### 17.4. Never Use Payloads as Final Proof for Risky Actions

For example, a PR payload showing `MERGED` might arrive late; before deploying, re-check the Bitbucket API and release policy. If a CI token leaks, attackers could post forged commit statuses; protect credentials and verify status/runner sources.

## 18. Real-World Scenario: From Push to a Release Notification

**Context:** Checkout team has private repo `shop-team/checkout-api` with `main` protected. A `team-hooks` service ingests events to remind reviewers and sync CI status; production deployments still require human approval.

### Phase A — Dev

1. Developer runs the Node receiver on `127.0.0.1:3000` with a dev secret.
2. Generates a signature for a sample payload and tests via `curl`: `202` when valid, `401` when invalid.
3. Starts an approved HTTPS tunnel and adds a Cloud webhook on the sandbox repo.
4. Selects `repo:push` and `pullrequest:created` triggers.
5. Pushes a commit to a test branch, clicks **View requests → Enable history**, and verifies the event.
6. Opens a test PR and confirms a dry-run notification is generated.

### Phase B — Staging

1. Deploys receiver behind HTTPS ingress with a **staging secret**.
2. Replaces console logging with a **durable queue** and idempotent worker.
3. Uses a staging PR to verify payloads, request correlation, and build statuses.
4. Simulates worker failure and restart; verifies jobs are neither lost nor produce duplicate side effects.
5. Triggers a failing scanner/CI check; confirms webhooks never mark the PR "approved" or "ready to deploy".

### Phase C — Production

1. Configures the production webhook on the real repo under change approval, subscribing only to required events.
2. Monitors 2xx, 4xx/5xx, timeouts, queue lag, and alerts.
3. On `pullrequest:fulfilled`, the worker checks destination `main`, merge commit, and release status; **only releases if policy permits**.
4. Logs audit outcomes, approvers, artifact versions, and rollback metadata.
5. During incidents, disables the webhook or switches the receiver to dry-run per runbook while draining in-flight queued events.

### Exercise Completion Criteria

| Verification | Required evidence |
| --- | --- |
| Receiver blocks forged requests | `401` on invalid HMAC |
| Receiver accepts test payloads | `202` on valid HMAC and permitted repo/event |
| Bitbucket actually sends requests | Cloud **View requests** shows new event and HTTP status |
| Right event selected | Logs show `X-Event-Key` matching push/PR |
| No unintended side effects | Dev/staging run only dry-run or sandbox actions |
| Retry resilient | Idempotent jobs create no duplicate tickets/deploys |
| CI/CD policy compliant | Does not merge/deploy when merge checks or release policies fail |
| Security | TLS, HMAC, least-privilege secrets/scopes, sanitized logs |

## 19. Troubleshooting Table

| Symptom | Common cause | Safe resolution |
| --- | --- | --- |
| No requests in Cloud history | Forgot **Enable history**, webhook inactive, or no new event yet | Enable history, check Active/Triggers, trigger new event |
| Push succeeded, no `repo:push` | Wrong trigger selected, wrong repo, oversized payload | Check triggers, repository, and **256 KB** limit |
| URL is `localhost`, Cloud can't connect | Localhost exists only on developer's laptop | Use HTTPS dev/staging host or an authorized tunnel |
| `NETWORK ERROR` | DNS, firewall, IP allowlist, routing, TLS error | Check ingress, DNS/cert, and outbound reachability to receiver |
| `TIMEOUT` | Receiver too slow or network lag | Acknowledge within **10 seconds**, enqueue and process asynchronously |
| `401` at receiver | Missing/bad `X-Hub-Signature`, secret mismatch | Check raw body/secret and rotation status |
| `403` at receiver | Repo/hook outside allowlist or policy denial | Check subject repo and actual permissions |
| `404` | Wrong URL path, reverse proxy rewrite mismatch | Check route and configured webhook URL |
| `405` | Endpoint supports only GET | Receiver must accept POST |
| `413` | Body exceeds receiver limit | Check body size, routing, and Cloud limits |
| `429` | Rate limit or queue overload | Scale capacity safely; never assume Cloud retries 429 |
| `500` then same event appears multiple times | Cloud auto-retries 5xx | Fix error and enforce idempotency |
| `200` yet notifications/Jira did not update | Receiver returned success before persisting job, or worker failed | Check queue/outbox and downstream logs |
| Same CI job runs twice | Dual triggers/attempts or Pipelines + webhook both firing | Deduplicate by repo/SHA/job, remove overlapping triggers |
| Signature passes locally, fails on live Cloud | JSON reformatted before HMAC, UTF-8 mismatch, env secret mismatch | Check **raw bytes** and secret mapping |
| Branch/PR name fails to parse | Assumed field always exists; hit `new:null` on branch deletion | Validate schema, handle nulls |
| Large push has incomplete `commits` array | Cloud includes at most 5 recent commits per change | Query API for the full commit list |
| Missing **Test connection** button in Cloud | That is a **Data Center** workflow | Cloud: emit real events and use View requests |
| Data Center Test connection passes, no events arrive | Only tests connectivity; triggers/receiver may still be misconfigured | Emit real push/PR and inspect Event log |
| Data Center webhook skipped | Circuit breaker or high in-flight count | Check Event log, server log/JMX, admin config |
| Data Center fails to reach internal URL | DNS/proxy/egress policy or instance TLS | Test from the Bitbucket server host, not just a laptop |
| Bot posts duplicate messages after deploy | Un-deduplicated replay/retry | Durable inbox + idempotency key |
| Webhook POST gets 2xx yet PR cannot merge | Merge checks and PR permissions are independent of delivery | Inspect reviewers, builds, tasks, and branch restrictions |
| Every delivery gets 401 after secret rotation | Bitbucket and receiver secrets out of sync | Re-run controlled rotation and test with an event |

### Recommended Diagnostic Sequence

1. **Platform:** Cloud or Data Center? Which Test/History menus apply?
2. **Configuration:** right repo, event triggers, Active, URL/path, Secret?
3. **Event:** was a real push/PR created **after enabling history**?
4. **Delivery:** what HTTP/status does Cloud View requests or Data Center Event log show?
5. **Network:** are DNS, TLS, firewall/egress/IP allowlists, and reverse proxies healthy?
6. **Authentication:** are raw-body HMAC, algorithm, secret, and repo allowlist correct?
7. **Application:** JSON parsing, null handling, event routing, size limits, and latency?
8. **Business logic:** was the job enqueued, processed by worker, deduplicated, or dead-lettered?
9. **Policy:** do PR/CI/merge checks/deploy permissions permit the side effect?
10. **Correlation:** save request ID, SHA, PR ID, and check results; never log secrets.

## 20. Self-Check Questions

1. **Is a Cloud webhook HTTP polling or server-pushed POST?** Bitbucket actively sends a POST when events occur, eliminating continuous consumer polling.
2. **Why can't Cloud deliver to `http://localhost:3000` on a laptop?** `localhost` is the receiver machine's loopback address, unreachable from Cloud infrastructure.
3. **Is Cloud guaranteed to have a Test connection button like Data Center?** Never assume so; use View requests and trigger real events per Cloud docs.
4. **Should HMAC be verified before or after `JSON.parse`?** On the **raw body**, before parsing/reformatting and before any side effects.
5. **Which header identifies the Cloud event type?** `X-Event-Key`.
6. **Which header carries the signature when a webhook has a Secret?** `X-Hub-Signature`.
7. **How long before Cloud times out waiting for an HTTP response?** Per Troubleshoot webhooks docs: **10 seconds**.
8. **Up to how many times does Cloud auto-retry on HTTP 5xx?** Up to **two more times** after the first attempt per documentation.
9. **If the receiver returns 202 and the worker fails afterward, does Cloud know?** Not from 202 alone; you need a durable queue, monitoring, and internal retries.
10. **Can `X-Request-UUID` replace a business idempotency key?** No; use it for correlation, and base deduplication on business meaning.
11. **Does a `repo:push` payload always contain every commit of a large push?** No; the `commits` array inside changes may contain at most the 5 most recent commits.
12. **Does passing Data Center Test connection prove a PR merged webhook will deploy properly?** No; test events and policies end-to-end.
13. **Why might Data Center skip a webhook even after the URL recovers?** Circuit breaker / in-flight concurrency limits and instance state.
14. **Does a `pullrequest:fulfilled` event allow bypassing merge checks when deploying?** No; verify PR state, artifacts, and release permissions.
15. **Should you turn off TLS certificate verification to bypass staging errors?** No; configure a valid certificate chain and trusted CA.

## 21. Webhook Testing and Release Checklist

**Configuration**

- [ ] Correctly identified Cloud vs. Data Center and project/repository scope.
- [ ] Valid HTTPS URL, POST route, and DNS; never use localhost directly for Cloud.
- [ ] Selected only truly needed triggers; webhook Active during testing.
- [ ] Random Secret stored in a secret manager, never committed to Git.
- [ ] TLS validation active; ingress/egress/firewalls permit required addresses.

**Dev testing**

- [ ] Receiver returns 2xx for valid HMAC payloads and permitted repo/events.
- [ ] Receiver returns 401 for missing/invalid signatures, 400/403 for invalid input.
- [ ] Tested raw-body HMAC, Unicode, altered whitespace, malformed JSON, and oversized payloads.
- [ ] Tested real pushes/PRs in a training repository.
- [ ] Cloud View requests had history enabled prior to events; View details inspected.
- [ ] Correlated event key, SHA, PR ID, request UUID, and receiver status.

**Reliability**

- [ ] Receiver responds before Cloud timeout and **persists jobs durably before 2xx** in production.
- [ ] Idempotency, internal retries, dead-letter queue, and reconciliation for missed events are implemented.
- [ ] Does not depend on the 5-commit array for large pushes.
- [ ] Monitors 401/403/5xx, TIMEOUT, NETWORK ERROR, and queue lag.
- [ ] Data Center (if used) checks Event log/circuit breaker.

**Security and CI/CD**

- [ ] Checked least-privilege token/scope policies, TLS, and SSRF/command injection protections.
- [ ] Never logs secrets, raw private payloads, or customer data against policy.
- [ ] Separate URLs and secrets for dev/staging/production with a rotation plan.
- [ ] Webhooks cannot auto-merge/deploy bypassing branch restrictions, merge checks, and release policy.
- [ ] Audited for duplicate triggers between Pipelines and external CI webhooks.
- [ ] Rollback/dry-run procedure and owner assigned for downstream failures.

## 22. Summary and References

**Successful webhook testing requires four pieces of evidence:** **(1)** Bitbucket emitted the right event, **(2)** the request reached the receiver and passed authentication, **(3)** the receiver responded fast and persisted work safely, and **(4)** the business effect is accurate, non-duplicated, and within authorized bounds.

- On **Cloud**, create webhooks in **repository settings**, use **View requests → Enable history**, and trigger **real events** to inspect status, headers, body, and attempts.
- Cloud enforces a **10-second timeout**, **up to two 5xx retries**, and a **256 KB payload limit** per support documentation; design receivers to respond quickly and handle missed, malformed, or duplicate events.
- **Secret + raw-body HMAC SHA-256 + HTTPS** form the authentication baseline; never use IP allowlists or 2xx status as sole proof.
- On **Data Center**, you have **Test connection**, **Event log**, project-level webhooks, and a **circuit breaker**; verify details against your instance version.
- Webhooks bridge Bitbucket to **CI, notifications, Jira, and release workflows**—they never replace **Pipelines, code reviews, branch protections, or merge checks**.

**Official Atlassian and Technical Documentation:**

1. [Atlassian — Manage webhooks, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/) — creating webhooks, 50 webhooks/repository, triggers, HTTPS, HMAC, and signature test vector.
2. [Atlassian — Troubleshoot webhooks, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/) — **View requests**, **Enable history**, HTTP statuses, 5xx retries, 10s timeout, 256 KB payload.
3. [Atlassian — Event payloads, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/) — `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID`, `X-Attempt-Number` headers, push/PR schemas.
4. [Atlassian — Create and trigger a webhook tutorial](https://support.atlassian.com/bitbucket-cloud/docs/create-and-trigger-a-webhook/) — Cloud webhook creation and triggering lifecycle.
5. [Atlassian — Verify webhook signature using Python](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-python-sample-code-to-verify-webhook-signature/) — reading headers/raw payloads from Request History to verify HMAC.
6. [Atlassian — Bitbucket Cloud REST API, Webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/) — managing webhooks via API and scopes.
7. [Atlassian — Bitbucket Cloud REST API, Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/) — associating CI build statuses with commit SHAs.
8. [Atlassian — Manage webhooks, Bitbucket Data Center 10.2](https://confluence.atlassian.com/bitbucketserver102/manage-webhooks-1791787843.html) — Test connection, Event log, project/repository hooks, URL variables, circuit breaking.
9. [Atlassian — Bitbucket Data Center REST API, Test webhook](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-repository/) — repository-level connectivity test endpoint.
10. [Atlassian — Bitbucket webhook infrastructure updates](https://developer.atlassian.com/cloud/bitbucket/bitbucket-webhooks-update/) — outbound IP updates; checking current Atlassian ranges recommended.
11. [Git — git-push](https://git-scm.com/docs/git-push) — pushing Git changes on test branches.

*Version note:* Written against Atlassian documentation cross-checked in **December 2026**. Delivery mechanisms/limits and menus may change; always check against **Cloud or your running Data Center version**. Never run tests capable of deploying, writing production data, or exposing secrets without authorization.

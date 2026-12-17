# Webhook Principles and Choosing Push or Pull Request Events

## 1. Lesson Objectives

In Bitbucket Cloud, development teams collaborate through workspaces, Git repositories, branches, pull requests (PRs), code reviews, and Bitbucket Pipelines. Beyond direct actions in the UI, another system may need to know **immediately when a push happens or when a PR changes** in order to run checks, create notifications, update tracking dashboards, or trigger internal workflows. A **webhook** is the mechanism by which Bitbucket proactively sends an HTTP notification to that system when a selected event occurs.

After completing this lesson in the **Webhook** chapter, you will be able to:

- Explain webhooks using the **event → HTTP POST → receiver → processing** model and distinguish them from polling or automatically running Bitbucket Pipelines.
- Understand the configuration components: **subject, events, URL, Active, and secret**.
- Choose the right **`repo:push`** trigger or **`pullrequest:*`** event family for a specific requirement.
- Read basic fields in payloads and headers to identify the branch, commit, PR ID, source/destination, and action type.
- Create a webhook in a sandbox repository and inspect request logs and endpoint responses.
- Understand why a single workflow can receive multiple related events, and design **idempotency**, branch filtering, and asynchronous processing.
- Protect webhooks with HTTPS, **HMAC signatures**, least-privilege permissions, and secure secret storage.
- Troubleshoot issues where webhooks do not fire, fail to reach the destination, time out, return 4xx/5xx, or deliver unexpected payloads.

> **Scope:** This lesson applies to **Bitbucket Cloud** at `https://bitbucket.org` and webhooks managed at the **repository** level. UI labels, limits, and event lists may be updated by Atlassian. Bitbucket Data Center has different endpoints, configuration flows, and signing mechanisms. Never trigger production webhooks on your own or send private repository data to unauthorized public services.

## 2. Webhook Principles: Bitbucket Sends Notifications When Events Occur

### 2.1. Basic Structure

A webhook consists of three main components:

1. **Subject:** The resource emitting events—in this hands-on flow, a **Bitbucket repository**.
2. **Events:** One or more events that the receiver wants to subscribe to, typically **Repository push** by default.
3. **URL:** The HTTPS address of the endpoint receiving the **HTTP POST containing a JSON payload**.

```text
Developer pushes a commit or creates a pull request
                  |
                  v
         Bitbucket Cloud
       (specific repository)
                  |
     Check active webhook status
          and subscribed events
                  |
                  v
        POST https://hooks.example.invalid/bitbucket
        Headers: X-Event-Key, X-Request-UUID, ...
        Body: JSON describing the event
                  |
                  v
            Webhook receiver
        1. Verify HMAC signature
        2. Identify event + repository + branch/PR
        3. Detect duplicate events
        4. Enqueue work onto a queue
        5. Return HTTP 2xx quickly
                  |
                  v
           Worker executes tasks
        - Send review notifications
        - Sync dashboard
        - Trigger authorized CI
```

Webhooks are a form of **push-based notification**: Bitbucket sends a request when an event occurs instead of an external system repeatedly calling the REST API to ask "has anything changed yet?".

A successful delivery only proves that **the endpoint received the request and returned a response**. It **does not prove** that downstream tasks have finished processing, that tests have passed, or that a PR is eligible to merge.

### 2.2. Comparing Webhooks, Polling, and Bitbucket Pipelines

| Option | Mechanism | Best suited when |
| --- | --- | --- |
| **Webhook** | Bitbucket sends a JSON event to a registered URL. | Notifying external applications, syncing data, triggering workers on events. |
| **REST API polling** | An external application proactively calls the API on a schedule to find changes. | Reconciliation is needed, recovering missed events, or the source does not support webhooks. |
| **Bitbucket Pipelines** | Bitbucket runs CI/CD steps according to pipeline triggers/configuration. | Controlled builds, tests, code checks, and deployments within the Git/PR flow. |
| **Merge checks** | Evaluates conditions before allowing a PR merge. | Protecting target branches with approvals, builds, and tasks per policy. |

**Do not conflate them:** Sending `repo:push` to an external endpoint **does not automatically start Bitbucket Pipelines**. Pipelines has its **own triggers** configured in `bitbucket-pipelines.yml`; a webhook can be used to trigger an **external** CI system if the receiver is authorized.

## 3. When to Choose the `repo:push` Event?

### 3.1. Exact Meaning of Repository Push

The event key is **`repo:push`**. Bitbucket emits this event when a push modifies the repository's Git refs, such as:

- Pushing new commits to the `feature/login` branch.
- Pushing commits directly to `main` if permitted.
- Pushing a tag.
- Creating or deleting a branch via a pushed ref update.
- Force-pushing (when allowed by policy).
- Merging a PR that updates the destination branch can also result in a related push event.

**Fits the need when:** "A Git ref just changed—which system needs to react?" Examples include updating a read-only mirror, refreshing a code search index, running code change checks, or notifying about new commits.

**Insufficient if the question is:** "Who requested a review?", "Has the PR been approved?", or "Was the PR just declined?" These belong to the PR lifecycle and cannot be reliably inferred solely from a branch change.

### 3.2. Important Fields in the Push Payload

Atlassian's documentation describes the `repo:push` payload as including:

- `actor`: the user performing the action recorded in Bitbucket.
- `repository`: the repository that received the change, for example `full_name`.
- `push.changes[]`: the list of modified refs.
- `changes[].old` and `changes[].new`: the state of the ref before and after the change.
- `created`, `closed`, `forced`: flags indicating a new ref, a closed/deleted ref, or a force-push.
- `commits` and `truncated`: a summary list of commits in the payload; **the commits array includes at most the 5 most recent commits**. When `truncated=true`, you must query the API for the full list if needed.

**Condensed JSON** example for reading the structure (not a full payload):

```json
{
  "actor": { "display_name": "Linh" },
  "repository": { "full_name": "nhom-san-pham/api-service" },
  "push": {
    "changes": [
      {
        "new": {
          "type": "branch",
          "name": "feature/login",
          "target": { "hash": "a1b2c3d" }
        },
        "old": {
          "type": "branch",
          "name": "feature/login",
          "target": { "hash": "8e9f0a1" }
        },
        "created": false,
        "closed": false,
        "forced": false,
        "commits": [
          { "hash": "a1b2c3d", "message": "Add login validation" }
        ],
        "truncated": false
      }
    ]
  }
}
```

**Safety checks before processing:** `push.changes` is an **array**—do not assume only one ref changed. When a branch is deleted, `new` can be `null`; when a branch is created, `old` can be `null`. For deleted branches or force-pushes, do not blindly trigger a deployment assuming `new.target.hash` always exists.

### 3.3. Filtering Branches on the Receiver Side

When a webhook subscribes to `repo:push`, Bitbucket can send events for **every matching branch/tag** in the repository. If you only want to run a job on pushes to `main`, the receiver must iterate over `changes[]` and check:

```text
event = repo:push
repository.full_name = nhom-san-pham/api-service
change.new != null
change.new.type = branch
change.new.name = main
change.closed = false
```

These conditions filter out tags, feature branches, branch deletions, and irrelevant data. Only use the **branch name from the payload** after **verifying the signature and source**; never pass a raw branch string directly into an uncontrolled shell command.

## 4. When to Choose Pull Request Events?

A PR represents a **proposal to bring changes from a source branch into a destination branch** and carries metadata about reviewers, discussions, and merge status. Bitbucket Cloud provides commonly used event keys:

| Event key | When emitted | Example receiver task |
| --- | --- | --- |
| **`pullrequest:created`** | A new PR is created. | Notify the reviewer group, create a review item in a dashboard. |
| **`pullrequest:updated`** | A PR is updated. | Refresh PR details; inspect specifics before deciding what to do. |
| **`pullrequest:approved`** | A reviewer approves the PR. | Update the review status display. |
| **`pullrequest:unapproved`** | A reviewer removes an approval. | Clear the approved status in an external dashboard. |
| **`pullrequest:changes_request_created`** | A reviewer requests changes. | Flag the PR as needing fixes. |
| **`pullrequest:changes_request_removed`** | A change request is removed. | Re-sync the review status. |
| **`pullrequest:fulfilled`** | The PR is **merged**. | Notify that changes are integrated; sync release status. |
| **`pullrequest:rejected`** | The PR is **declined**. | Close the external review task. |
| **`pullrequest:comment_created`** | A new PR comment is posted. | Notify the team of new discussion. |

The full list also includes comment updated/deleted and other event types under **Manage webhooks / Event payloads**. Only enable the events you truly need to reduce traffic, duplicate notifications, and unnecessary permissions.

### 4.1. Data in the PR Payload

Payloads for `pullrequest:created`, `pullrequest:updated`, or `pullrequest:fulfilled` typically contain:

- `actor`: the user who performed the action;
- `repository`: the repository associated with the event by Bitbucket;
- `pullrequest`: PR details such as `id`, `title`, `state`, `source`, `destination`, `links`.

**Condensed** example:

```json
{
  "actor": { "display_name": "Minh" },
  "repository": { "full_name": "nhom-san-pham/api-service" },
  "pullrequest": {
    "id": 36,
    "title": "Add login validation",
    "state": "OPEN",
    "source": {
      "branch": { "name": "feature/login" }
    },
    "destination": {
      "branch": { "name": "main" }
    }
  }
}
```

In a PR from a fork, **the source repository may differ from the destination repository**; read the repository fields inside source/destination when needed instead of assuming there is only one repo. When receiving `pullrequest:updated`, do not assume the PR was merged; to notify on merge, prefer `pullrequest:fulfilled`.

### 4.2. Note That Push and PR Events Are Not Equivalent

A developer might:

1. Push the `feature/login` branch → triggers `repo:push`.
2. Open PR `#36` → triggers `pullrequest:created`.
3. Continue pushing commits to the source branch → still triggers `repo:push`, and depending on the change may also trigger PR update events.
4. Reviewer approves → triggers `pullrequest:approved`, with **no** push required.
5. Merge the PR → triggers `pullrequest:fulfilled`; creating the commit/updating the destination ref can also generate a push signal.

If an external application **subscribes to both `repo:push` and `pullrequest:fulfilled`** and both trigger "deploy main", a single merge can cause **two deploy jobs** to be queued. This is a **duplicate task bug caused by trigger design**, not necessarily Bitbucket misfiring.

> **Selection rule:** Need to know **which Git ref just changed** → `repo:push`. Need to know a **specific PR state** → the `pullrequest:*` event family. Need both → subscribe to both, but enforce separate filters, idempotency, and responsibilities for each flow.

## 5. Trigger Selection Matrix by Goal

| External system goal | Preferred trigger | Distinctions and notes |
| --- | --- | --- |
| Run external CI whenever a feature branch receives commits | `repo:push` | Filter branch and `new.target.hash`; avoid relying on incomplete commits when `truncated`. |
| Update a mirror or cache only when `main` changes | `repo:push` | Filter for `main`; covers changes from PR merges or other valid pushes. |
| Notify reviewers when a new PR is opened | `pullrequest:created` | Do not use every push, because a push does not necessarily have a PR. |
| Sync PR metadata to a dashboard | `pullrequest:created`, `pullrequest:updated` | Treat state as PR data source; guard against redundant notifications. |
| Send an alert when a reviewer requests changes | `pullrequest:changes_request_created` | Do not infer from pushes or commit counts. |
| Record that a PR was merged | `pullrequest:fulfilled` | Verify destination repo/branch before marking a release. |
| Record that a PR was declined | `pullrequest:rejected` | Do not confuse with a merge. |
| Send a notification for a new review comment | `pullrequest:comment_created` | No need to subscribe to all comment events if only created is used. |
| Trigger production deploy after code actually lands on `main` | Usually `repo:push` filtered to `main`, or `pullrequest:fulfilled` if policy deploys only via PR merge | Choose **one primary signal**; require checks/permissions before deploying, deduplicate, and verify commit. |
| Require PR approvals/builds before merge | **Merge checks**, not just webhooks | External webhooks can supply status info, not enforce merges by default. |

**There is no single "best" event for every system.** Choose triggers based on the **business fact you need to know**, not because an event name sounds similar to the team's workflow.

## 6. Guide to Configuring a Repository Webhook in Bitbucket Cloud

### 6.1. Preparation

1. Have **repository Admin** permission to create webhooks in the Bitbucket Cloud repository.
2. Select the right sandbox workspace/repository, e.g., `nhom-san-pham/api-service-lab`.
3. Prepare the receiving application's **HTTPS endpoint** with a valid TLS certificate from a trusted CA.
4. Design the required events, such as only `Repository push` or `Pull request created/merged`.
5. Generate a **high-entropy random secret**, store it in a secure secret manager, and ensure the receiver can use it to verify HMAC.
6. Agree on who owns processing, log security, and payload/rate limits on the endpoint.

Bitbucket Cloud allows up to **50 webhooks per repository** according to support documentation. Avoid creating multiple webhooks for overlapping purposes; instead, build a single secure receiver that routes internally where appropriate.

### 6.2. UI Steps

1. Open the Bitbucket Cloud repository.
2. Select **More actions (…) → Settings**.
3. Under **Workflow**, select **Webhooks**.
4. Select **Add webhook**.
5. Enter a recognizable **Title**, e.g., `Notify PR review dashboard`.
6. Enter the HTTPS **URL** of the authorized endpoint, e.g., `https://hooks.example.invalid/bitbucket`.
7. Enter a **Secret** (recommended) so Bitbucket signs the payload. **Never put the secret in the URL query string**.
8. Keep **Active** checked if you want to receive events immediately after saving.
9. Under **Triggers**, the default is usually **Repository push**. For PRs, select **Choose from a full list of triggers**, uncheck unneeded events, and select the appropriate PR events.
10. Check TLS settings and keep **certificate verification enabled**. Never select **Skip certificate verification** for production endpoints.
11. Click **Save** and confirm the webhook appears in the list.

Only a repository admin can create webhooks in this UI flow. The Webhooks API can also manage webhooks using a token with appropriate scopes, and certain event types may require additional scopes; a token that can read the repository cannot automatically create webhooks.

### 6.3. Choosing Appropriate Permissions and Scope

Webhooks can be configured at the repository level via the UI. The REST API also supports **workspace webhooks**, which can receive events from multiple repositories in a workspace, though that scope is broader and requires proper governance. For learning purposes, start with a **repository webhook** to tightly control where events originate.

Never point a webhook to a third-party endpoint just because a service offers a "test URL" if the payload might contain private repository names, commit messages, file paths, or sensitive data. Use an internal/approved endpoint or a test environment without confidential data.

## 7. Reading the HTTP Request and Key Headers

Bitbucket sends webhooks as **HTTP POST** requests with a JSON body. Key headers documented by Atlassian include:

| Header | Meaning | Usage |
| --- | --- | --- |
| **`X-Event-Key`** | Event key, e.g., `repo:push` or `pullrequest:created`. | Router selects the handler branch for the event type. |
| **`X-Hook-UUID`** | Identifier of the webhook that emitted the event. | Distinguishes configured hooks/sources. |
| **`X-Request-UUID`** | Identifier of the request/delivery. | Correlates request logs and helps detect replays/duplicates. |
| **`X-Attempt-Number`** | Delivery attempt count for the request. | Identifies initial attempt vs. retry; avoids duplicate side effects. |
| **`X-Hub-Signature`** | HMAC of the **raw request body**, present only when the webhook has a secret. | Verifies integrity and sender before parsing/processing. |

Conceptual example:

```http
POST /bitbucket HTTP/1.1
Host: hooks.example.invalid
Content-Type: application/json
X-Event-Key: pullrequest:created
X-Hook-UUID: {webhook-uuid}
X-Request-UUID: {delivery-uuid}
X-Attempt-Number: 1
X-Hub-Signature: sha256=<64-hex-characters>

{ "repository": { "full_name": "nhom-san-pham/api-service" },
  "pullrequest": { "id": 36 } }
```

The headers and body above are a **condensed example**, not a real request with a valid signature. In particular, `X-Hub-Signature` appears only when the webhook is configured with a **Secret**.

### 7.1. What Response Counts as Successful Delivery?

The receiver should:

1. Enforce a body size limit, verify the signature, and identify the event and repository.
2. Safely and durably record/enqueue the job onto a queue.
3. Return **HTTP 2xx** quickly so Bitbucket knows the delivery was accepted.
4. Let a worker process the business logic afterward without holding the HTTP connection open too long.

Bitbucket has a timeout of roughly **10 seconds** if no response is received. When an endpoint returns a **5xx** status, Bitbucket may automatically retry **up to two more times**. Do not design under the assumption that every network error, 4xx, or timeout is retried the same way as 5xx; inspect Request logs to see actual delivery behavior.

**Important:** If the receiver returns 2xx before **durably persisting** the event and the process then crashes, the task can be lost even though Bitbucket records the delivery as successful. Only return success once the system has reliably accepted the event; heavy processing belongs afterward in a queue/worker.

## 8. Authenticating Webhooks with HMAC and TLS

### 8.1. Why Is a Secret Needed?

A webhook URL can be guessed or leaked. An unauthorized party could send a forged HTTP POST for `repo:push`, for example asking CI to deploy a nonexistent commit. Therefore, **never trust JSON content or event headers solely because a request arrived at the right URL**.

Bitbucket Cloud supports setting a secret when creating or editing a webhook:

- Bitbucket computes an **HMAC over the raw request body** using the stored secret.
- The receiving system recomputes the HMAC using the **same secret** and the algorithm specified in the header.
- The result is compared using a **constant-time/timing-safe** function.
- Only after the signature matches should the payload be trusted and processed, alongside checking that the repository/event/branch is allowed.

Current Atlassian documentation uses **SHA-256**, with headers formatted as `X-Hub-Signature: sha256=<hex-digest>`. Never compute the HMAC over a "parsed and re-stringified payload" because changing whitespace or field order alters the HMAC.

### 8.2. Minimal Node.js Receiver Sample (Illustrative)

The snippet below uses Express and Node.js's `crypto` module, assuming `express` is installed in the project. It is an educational example for receiving `repo:push` and `pullrequest:created`, **not a complete production server**:

```javascript
const express = require('express');
const { createHmac, timingSafeEqual } = require('node:crypto');

const app = express();
const secret = process.env.BITBUCKET_WEBHOOK_SECRET;
if (!secret) throw new Error('Missing webhook secret');

// Keep the raw body intact; do not parse JSON before verifying.
app.post('/bitbucket', express.raw({
  type: 'application/json',
  limit: '256kb'
}), (req, res) => {
  const signature = req.get('X-Hub-Signature') || '';
  const match = /^sha256=([0-9a-f]{64})$/i.exec(signature);
  if (!match || !Buffer.isBuffer(req.body)) {
    return res.sendStatus(401);
  }

  const expected = createHmac('sha256', secret).update(req.body).digest();
  const received = Buffer.from(match[1], 'hex');
  if (received.length !== expected.length ||
      !timingSafeEqual(received, expected)) {
    return res.sendStatus(401);
  }

  let payload;
  try {
    payload = JSON.parse(req.body.toString('utf8'));
  } catch {
    return res.sendStatus(400);
  }

  const event = req.get('X-Event-Key');
  const repo = payload.repository?.full_name;
  if (repo !== 'nhom-san-pham/api-service-lab') {
    return res.sendStatus(403);
  }

  if (event === 'repo:push') {
    const onMain = (payload.push?.changes || []).some(
      c => c.new?.type === 'branch' && c.new.name === 'main'
    );
    if (onMain) {
      // Production: durably persist the event to a queue and deduplicate.
      console.log('Accepted main push', req.get('X-Request-UUID'));
    }
  } else if (event === 'pullrequest:created') {
    // Production: enqueue review notification, deduplicate by PR/event.
    console.log('Accepted new PR', payload.pullrequest?.id);
  }

  // Demo: logging only; in production return 2xx only after queue persistence succeeds.
  return res.sendStatus(204);
});

app.listen(3000, () => console.log('Receiver listening on 3000'));
```

**Example limitations:** A `localhost:3000` endpoint **cannot be called directly by Bitbucket Cloud** over the Internet. To test with Bitbucket, the system needs an authorized HTTPS endpoint routed to the receiver. The code above lacks a queue, persistence, rate limiting, audit logging, and additional authentication; do not use it as-is in production.

### 8.3. Advanced Security

- **HTTPS:** use a certificate from a trusted CA; do not disable certificate verification.
- **HMAC:** use a high-entropy random secret, store it in a secret manager, and rotate it per policy.
- **IP allowlist:** you can supplement with Bitbucket Cloud's documented IP ranges, but it does not replace HMAC and must be updated whenever Atlassian changes IPs.
- **Body size limit:** webhook payloads have a documented limit of around **256 KB**; the receiver should also enforce an input size limit.
- **SSRF/command injection prevention:** never pass commit messages, branch names, or payload links into shell commands, HTTP request URLs, or database queries without validation/escaping.
- **Do not log secrets:** never print raw payloads or signature/token headers to production logs without redacting sensitive data.
- **Principle of least privilege:** the receiver should only have permissions to call the necessary CI and API endpoints—never use a workspace Admin account just to send notifications.
- **When rotating secrets:** update the secret on the receiver and in Bitbucket in a coordinated rollout to avoid downtime; a saved secret in Bitbucket cannot be viewed again in the UI.

## 9. Deduplication and Reliable Design

### 9.1. Why Can One Event Arrive Multiple Times?

Webhooks travel over the network and use retries; Bitbucket sends additional attempts upon eligible server errors. At the same time, a single user action can generate **multiple different event types**. For example, merging a PR can emit `pullrequest:fulfilled` and update `main`, leading to `repo:push`.

Therefore:

1. **Delivery deduplication:** use `X-Hook-UUID` and `X-Request-UUID`/event IDs in logs to detect the same request being resent.
2. **Business deduplication:** construct a key from **repository + event + entity + revision**, e.g., `repo-full-name:push:main:commit-hash` for deploying `main` or `repo-full-name:pr-merged:pr-id` for a merge notification.
3. **Pin to a specific commit:** when starting a job, store the source hash from the payload and verify it is still valid before critical actions.
4. **Do not assume delivery order:** multiple events may be processed concurrently or out of order; query the REST API when the latest state is needed for a decision.
5. **Handle replays:** only accept properly signed events belonging to the right repository, and block re-executing destructive or deployment actions if an outcome already exists.

**Example:** A deployment driven by `repo:push` on `main` uses the key `deploy:api-service:main:a1b2c3d`. If the receiver receives the same push again or the same hash via a PR-merge path, the system will not trigger an unintended second deployment.

### 9.2. Queues and Response Time

For long-running work such as running tests, code analysis, or initiating a deployment:

```text
Webhook HTTP POST
    |
    +--> Verify HMAC + input
    |
    +--> Persist to queue/dedupe transaction
    |
    +--> Fast HTTP 2xx (after durable persistence)
                       |
                       v
                  Worker consumes
                   - Bounded internal retries
                   - Record status/job ID
                   - Handle dead-letter if needed
```

Never hold the webhook HTTP connection open until the entire pipeline finishes; Bitbucket enforces a response timeout. The receiver must manage retries internally once it has acknowledged receipt of the event.

## 10. Monitoring Deliveries and Troubleshooting

Bitbucket Cloud provides **Request logs** for webhooks. When a webhook does not trigger as expected:

1. Open **Repository → Settings → Webhooks**.
2. Open the webhook to inspect and select **View requests**.
3. Select **Enable history** if not yet enabled; per documentation, history records **only new requests after enabling**, and does not backfill older logs.
4. Trigger an authorized event on the test repository.
5. Select **Load new requests** if needed; inspect **event, timestamp, status, and View details**.
6. Open the details to compare request headers/body, HTTP response, and attempts.

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| No requests in history | Webhook inactive, wrong event selected, history not enabled, event occurred in another repo | Check Active, Triggers, correct repository, and when history was enabled. |
| `repo:push` appears but no PR notification | Only Repository push selected, or no matching PR event occurred | Enable `pullrequest:created`/`updated`/`fulfilled` as needed. |
| PR created appears but receiver ignores it | Router does not read `X-Event-Key`, incorrect JSON/payload check | Inspect Request details, match the exact event key and PR schema. |
| Returns HTTP **401/403** | Wrong secret/HMAC failure, repo not allowlisted, or endpoint requires other auth | Check secret, raw body, repo allowlist, and reverse proxy. |
| Returns HTTP **404** | Wrong URL/path or endpoint not deployed | Compare configured URL with the application route. |
| Returns HTTP **5xx** with multiple attempts | Receiver error, queue/database unavailable | Check app logs and fix the error; Bitbucket may retry up to 2 times. |
| **TIMEOUT** | Endpoint slow or failed to respond within ~10 seconds | Offload heavy work to a queue; return 2xx quickly after durable persistence. |
| **NETWORK ERROR** | DNS, firewall, TLS, or unreachable URL | Check HTTPS, certificate, DNS, IP allowlist, and Internet connectivity. |
| Event missing on a very large push | Payload exceeds ~256 KB | Check payload size; consider REST API reconciliation. |
| Signature mismatch | Read body after parsing/re-stringifying, wrong secret, or encoding mismatch | Use raw UTF-8 bytes, correct hash algorithm, and timing-safe comparison. |
| Push received with null branch | Branch was deleted, `new=null` | Check `closed`/`new` before accessing target hash. |
| Only 5 commits shown in a large push | `commits` payload is truncated | Read `truncated` and fetch the full list via API if needed. |
| One merge triggers two notifications/deploys | Subscribed to both push and PR merged | Filter target, use one primary signal, and deduplicate by commit/PR. |

Do not paste raw private repository payloads onto public support forums. When asking an admin for help, provide the **webhook UUID, event key, request UUID, attempt number, HTTP status, timestamp**, and redacted logs.

## 11. Guided Hands-On Lab

**Scenario:** A team has private repository `nhom-san-pham/api-service-lab` with permission to create webhooks on the test repository. There are two requirements:

- **Requirement A:** When a developer pushes new commits to `feature/*`, an external CI app records the new commit to schedule tests.
- **Requirement B:** When a new PR targeting `main` is created, the review dashboard receives a notification; when the PR is merged, the dashboard updates the status to "merged".

### Part A — Decide the Triggers

| Requirement | Event key | Receiver filter |
| --- | --- | --- |
| A: Code pushed to feature branch | `repo:push` | `changes[].new.type=branch` and name starts with `feature/`; ignore deleted branches. |
| B1: New PR created | `pullrequest:created` | `pullrequest.destination.branch.name=main` and matching repository. |
| B2: PR merged | `pullrequest:fulfilled` | Check PR ID/destination; do not confuse with rejected. |

Do not use `pullrequest:updated` as definitive proof of "merged": it is a PR update event, not the dedicated merge event.

### Part B — Configuration

1. Choose an HTTPS endpoint **in an approved test environment** and deploy a receiver with HMAC verification.
2. Under **Repository settings → Webhooks**, create a webhook named `Development event receiver`.
3. Fill in the URL, secret, enable Active, and select **Repository push**, **Pull request created**, and **Pull request merged**.
4. Enable request history to observe subsequent deliveries.
5. Verify a valid HMAC before accepting JSON; log a concise entry with request UUID and event key.

### Part C — Emit Valid Test Events

Run in a repository **where you have Write permission**, never on production branches:

```bash
# Inside a clone of the test repository:
git fetch origin
git switch -c feature/webhook-demo origin/main

# Edit a documentation or test file approved by the team.
git status
git diff
git add docs
git commit -m "docs: demonstrate Bitbucket webhook events"
git push -u origin feature/webhook-demo
```

The illustrative commands assume changes were made under `docs/`. If there are no changes, Git will not create a commit; never create empty commits just to force events on a production repository. `git push` modifies the remote repository; use it only with authorized permissions and environments.

Next, create a PR `feature/webhook-demo` → `main` via the UI. **Merging the PR is not required to complete the exercise**, unless the team permits practicing `pullrequest:fulfilled` in the test environment.

### Part D — Inspect Request Logs and Cross-Check Payloads

1. Under Webhooks → View requests, confirm `repo:push` appears for branch `feature/webhook-demo`.
2. Inspect `push.changes[].new.name`, commit hash, and `truncated`.
3. When creating the PR, confirm `pullrequest:created`, `pullrequest.id`, and destination `main`.
4. Verify the receiver did not accidentally trigger a `main` deploy job just from a feature branch push.
5. Replay the same request in a **team-controlled test environment** if tooling is available, and confirm deduplication prevents duplicate tasks.
6. Confirm an invalid HMAC is rejected (401) in the test environment and creates no job.

### Part E — Results Record

| Item | Value to record |
| --- | --- |
| Workspace / repository | Workspace, test repository name |
| Webhook | Title, UUID, Active, redacted URL |
| Subscribed events | `repo:push`, `pullrequest:created`, `pullrequest:fulfilled` |
| Delivery | X-Request-UUID, X-Attempt-Number, HTTP status |
| Push | Branch, commit hash, filter result |
| PR | PR ID, source/destination, filter result |
| Security | Was HMAC verified? Is TLS valid? |
| Reliability | Are dedupe, queue, and timeout/5xx handling in place? |
| Conclusion | Do the triggers meet the goal? What remains to be fixed? |

## 12. Self-Check Questions

1. How does a webhook differ from REST API polling?
2. What are the three essential components of a webhook?
3. If you want to run external CI whenever any branch receives new commits, which event should you choose?
4. If you want notifications for new PRs and merged PRs, which event keys must you select?
5. Does `repo:push` always include all commits from a large push?
6. When `push.changes[].new=null`, what should the receiver understand?
7. Why is it necessary to check `X-Event-Key`, repository, and branch/PR ID together?
8. What data is `X-Hub-Signature` computed from, and when is it present?
9. Why should you not return 2xx before the event is durably persisted?
10. What does Bitbucket do if the endpoint returns 5xx or responds after 10 seconds?
11. Can a single PR merge generate both a PR event and a push event? How do you prevent duplicate deployments?
12. If a webhook returns 2xx, does that mean CI succeeded?

## 13. Completion Checklist

- [ ] I can explain the event-driven HTTP POST mechanism of Bitbucket Cloud webhooks.
- [ ] I can distinguish webhooks, REST polling, Pipelines, and merge checks.
- [ ] I understand the subject, URL, Active, Secret, and Triggers settings.
- [ ] I can choose `repo:push` for Git ref changes and `pullrequest:*` for the PR lifecycle.
- [ ] I know `pullrequest:fulfilled` means merged and `pullrequest:rejected` means declined.
- [ ] I know the push payload has a `changes[]` array, nullable old/new objects, and potentially truncated commits.
- [ ] I know how to use `X-Event-Key`, `X-Request-UUID`, `X-Attempt-Number`, and HMAC.
- [ ] I verify signatures on the raw body, use HTTPS, and never log secrets.
- [ ] I design repo/branch/PR filters, idempotency, and queues before processing tasks.
- [ ] I know how to inspect Webhook Request logs and handle timeout/5xx, TLS errors, and payload size limits.
- [ ] I do not treat a successful delivery as a successful build or an approved PR merge.
- [ ] I practice only on authorized repositories and endpoints.

Webhooks allow the Bitbucket ecosystem to connect code review, external CI tools, notification systems, and release workflows in an event-driven manner. Good design starts with **choosing the exact events you need**, followed by **verifying payloads, scoping permissions, deduplicating, and recording outcomes** so workflows remain reliable and secure.

## Official References

- [Manage webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/)
- [Event payloads — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/)
- [Create and trigger a webhook tutorial — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-and-trigger-a-webhook/)
- [Troubleshoot Webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/)
- [Bitbucket Cloud REST API: Webhooks — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/)
- [Bitbucket Cloud REST API: Repositories (including repository hooks) — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)

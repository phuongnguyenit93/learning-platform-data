# Creating Webhooks and Scoping Subscribed Events in Bitbucket Cloud

> **Chapter:** Webhook  
> **Module:** `COLLABORATION_BITBUCKET` — learn how to organize collaborative development on Bitbucket via workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security.  
> **Scope:** **Bitbucket Cloud** webhooks: choosing the event-emitting resource, subscribing to the right triggers, building a receiving endpoint, authenticating requests, and processing only in-scope events. Repository names, endpoints, and company details in this lesson are illustrative examples.

A team wants Jenkins to run tests when code is pushed to `main` in the `payment-api` repository and wants the release management system notified when a pull request (PR) is merged. If the team subscribes to **all events** across the **entire workspace** and triggers a job on every request, the system will receive comments, issue updates, pushes to experimental branches, and unrelated repositories. The consequences can include redundant builds, wasted resources, duplicate notifications, or deploying the wrong version.

The right design limits scope across **two layers**: (1) **subject** — whether a repository or workspace emits the events; (2) **event keys** — which event types Bitbucket sends. Then, at the **receiver**, inspect additional conditions not directly selectable in trigger configuration, such as the `main` branch, a specific repository within a workspace, PR state, or execution environment.

**Guiding principle:** *Subscribe only to needed events, verify the sender, filter further by business rules, and handle retries safely.*

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how a webhook consists of a **subject**, **URL**, and **set of event keys**, and how it differs from API polling and Bitbucket Pipelines.
2. Choose the right **repository** or **workspace** scope based on the consuming system.
3. Create a webhook in the Bitbucket Cloud UI with Title, URL, Secret, Active, and Triggers.
4. Distinguish key events such as `repo:push`, `pullrequest:created`, `pullrequest:updated`, `pullrequest:fulfilled`, `pullrequest:approved`, and build status events.
5. Design a matrix mapping **requirement → subject → trigger → receiver filter → action**.
6. Read essential HTTP headers and payload fields to validate, route, and record deliveries.
7. Verify `X-Hub-Signature` using HMAC over the **raw request body** and manage secrets securely.
8. Restrict processing by branch/repository, prevent duplicate execution, and avoid running long tasks before acknowledging the webhook.
9. Use Request history/Request details to diagnose undelivered webhooks, retries, timeouts, or oversized payloads.
10. Inventory webhooks, manage admin permissions, and maintain least-privilege event scopes.

**Prerequisites:** **Repository Admin** permission on a Bitbucket Cloud sandbox repository and an organization-controlled test HTTPS endpoint. If operating on workspace-level webhooks or using the REST API, appropriate admin permissions/credentials are required. Never point test webhooks at production payment or deployment systems.

## 2. What Is a Webhook and Where Does It Operate?

A webhook is an **HTTP callback**: Bitbucket Cloud sends a request to a URL you configure whenever a subscribed event occurs. The receiver decides what to do with that notification.

```text
                     Bitbucket Cloud
           ┌──────────────────────────────────┐
           │ Repository: payment-api          │
           │ Webhook: payment-main-ci         │
           │ Events: repo:push                │
           └──────────────────────────────────┘
                            │
                            │ HTTP POST + JSON payload
                            │ X-Event-Key: repo:push
                            │ X-Hub-Signature: sha256=...
                            ▼
           ┌──────────────────────────────────┐
           │ HTTPS receiver                   │
           │ 1. Verify HMAC                   │
           │ 2. Confirm repo and branch       │
           │ 3. Deduplicate processing        │
           │ 4. Enqueue event onto queue      │
           └──────────────────────────────────┘
                            │
                            ▼
              Worker / Jenkins / Notification
                            │
                        CI result
                            │
                            ▼
             Bitbucket build status / PR
```

A webhook **does not automatically start Pipelines, merge PRs, or alter branch permissions**. Its impact depends on receiver logic, the CI system, and granted credentials.

### 2.1. Three Basic Components

| Component | Question to answer | Example |
| --- | --- | --- |
| **Subject** | Which resource emits the events? | Repository `payment-api` |
| **Events / Triggers** | Which actions trigger sending a request? | `repo:push`, `pullrequest:fulfilled` |
| **URL / Receiver** | Where does Bitbucket send the JSON? | `https://hooks.example.test/bitbucket/payment-api` |

A single webhook can select **multiple event keys**. However, if those events require different handling, security controls, and owners, splitting them into separate webhooks or receivers can be easier to operate.

### 2.2. Webhooks vs. REST API Polling

| Criterion | Webhook | Polling |
| --- | --- | --- |
| Initiation | Bitbucket pushes when an event occurs | Application calls the API on a schedule |
| Traffic | Depends on selected trigger types | Depends on polling frequency |
| Latency | Typically near event time, not guaranteed instantaneous | Can lag until the next check interval |
| Technical requirements | HTTP receiving endpoint, authentication, retry handling | API credentials, scheduler, pagination/rate limits |
| Risks | Duplicate deliveries, timeouts, connectivity loss, large payloads | Missing intermediate transitions, excessive API calls |
| Best fit | CI triggers, notifications, event-driven automation | State reconciliation, backfills, periodic reporting |

Webhooks should be treated as **signals that may require reconciliation**. For critical financial or release workflows, consider cross-checking actual state via the Bitbucket API before executing irreversible actions.

## 3. Choosing Scope: Repository vs. Workspace

There are two concepts—**resource scope** and **event type**—to distinguish before clicking Add webhook.

### 3.1. Repository Webhooks

Per the **Manage webhooks** guide, a Repository Admin can create a webhook directly under **Repository settings → Workflow → Webhooks**. This webhook receives events belonging to the configured repository.

Example:

```text
Workspace commerce-team
├── Repo payment-api       ← Webhook A: repo:push
├── Repo payment-worker    ← No Webhook A
└── Repo storefront-web    ← No Webhook A
```

Pros: narrow scope, clear per-project ownership, less event noise. This is the sensible default when only one repository needs integration.

**Current limit:** Atlassian documentation specifies a maximum of **50 webhooks per repository**. Do not create separate webhooks per branch or developer to simulate branch filtering; typically use one webhook subscribed to the right events and filter branches in the receiver.

### 3.2. Workspace Webhooks

The Bitbucket Cloud REST API supports **workspace webhooks** via the endpoint:

```text
POST /2.0/workspaces/{workspace}/hooks
```

A workspace-level webhook can emit events from **all repositories in the workspace**. API documentation specifies that only a **workspace owner** can install workspace-level webhooks; this permission is not automatically the same as Repository Admin.

Example:

```text
Workspace commerce-team
├── payment-api        ─┐
├── payment-worker      ├──► Workspace webhook → Central event service
├── storefront-web     ─┤
└── shared-tools       ─┘
```

Pros: useful for audit/inventory systems or a shared event bus. Cons: higher event volume, requiring the receiver to route by repository, owning team, and security policy.

**Do not assume the Project admin page has a dedicated webhook type just because Bitbucket has Projects.** For the operations covered in this lesson, the UI creates repository webhooks and the REST API additionally confirms workspace scope. To apply a policy across a project, identify the repositories belonging to that project and use supported configurations; do not assume a project webhook endpoint exists.

### 3.3. Scope Comparison by Scenario

| Requirement | Recommended subject | Reason |
| --- | --- | --- |
| Build only `payment-api` on push | Repository `payment-api` | No need to receive events from other repos |
| Notify when PRs merge in `storefront-web` | Repository `storefront-web` | Less noise |
| Aggregate Git activity across the entire workspace | Workspace | Centralized governance |
| Collect activity for three repos in the same project | Per-repo or workspace + filter | Do not assume project webhooks exist |
| Audit entire workspace but only care about merges | Workspace + `pullrequest:fulfilled` | Exact event type without all comments |
| Trigger deployment on merge into `release/*` | Repository + PR merged + destination check | Triggers do not filter by branch name |

### 3.4. Avoiding Overlapping Subscriptions

If a receiver gets the **same event** from both a repository webhook and a workspace webhook, it can receive **two requests** representing the same action. Never count received requests as business events without deduplicating.

Choose one authoritative source per workflow, or design explicit idempotency when multiple configurations must be consumed.

## 4. Essential Event Keys to Know

Bitbucket Cloud organizes events by **subject type**. The UI shows friendly labels; the REST API and HTTP headers use **event keys** such as `repo:push`.

### 4.1. Repository Events

| Event key | Source action | Use case |
| --- | --- | --- |
| `repo:push` | Push/update refs, possibly multiple commits or branch changes in one request | Trigger builds, sync indexes, track changes |
| `repo:fork` | Repository is forked | Track fork-related collaboration activity |
| `repo:updated` | Repository metadata/supported settings updated | Sync repository information |
| `repo:commit_comment_created` | Comment added on a commit | Review notifications or discussion coordination |
| `repo:commit_status_created` | New commit/build status created | Record CI integration results |
| `repo:commit_status_updated` | Commit/build status updated | Track build status transitions |

Avoid subscribing to **both `repo:push` and commit status events** for a job that should only build on push: if the receiver does not classify them properly, status updates posted by CI itself can cause notification loops or redundant builds.

### 4.2. Pull Request Events

| Event key | Situation | Appropriate action |
| --- | --- | --- |
| `pullrequest:created` | New PR created | Notify review team, create tracking ticket |
| `pullrequest:updated` | PR changed per Bitbucket-emitted updates | Sync PR metadata or state |
| `pullrequest:approved` | Reviewer approves | Update review tracking dashboard |
| `pullrequest:unapproved` | Approval removed | Update notifications/workflow |
| `pullrequest:changes_request_created` | Reviewer requests changes | Alert author or update tracking task |
| `pullrequest:changes_request_removed` | Change request removed | Sync review status |
| `pullrequest:fulfilled` | PR has been merged | Trigger post-merge steps, release notifications |
| `pullrequest:rejected` | PR is declined | Close PR tracking, do not deploy |
| `pullrequest:comment_created` | PR comment created | Send discussion notification if needed |
| `pullrequest:comment_updated` | Comment edited | Sync comment |
| `pullrequest:comment_deleted` | Comment deleted | Sync/handle per retention policy |

**Note:** The UI label is **Merged**, while the programmatic event key is `pullrequest:fulfilled`; the **Declined** label corresponds to `pullrequest:rejected`. Always use exact keys from the API documentation—never guess names like `pullrequest:merged` or `pullrequest:closed`.

### 4.3. Issue and Other Events

Bitbucket Cloud can also provide issue events such as `issue:created`, `issue:updated`, and `issue:comment_created` when the issue tracker feature applies. Other event types, including Pipelines/telemetry-related data, may appear in the trigger list depending on product configuration.

Do not assume an event like `pipeline:completed` exists simply because the system uses Pipelines. **The authoritative source** is the **Choose from a full list of triggers** UI or the current hook events listing endpoint.

### 4.4. Looking Up Official Event Lists via REST API

Subject type catalog:

```http
GET https://api.bitbucket.org/2.0/hook_events
```

Valid events for a subject type:

```http
GET https://api.bitbucket.org/2.0/hook_events/repository
```

Or:

```http
GET https://api.bitbucket.org/2.0/hook_events/workspace
```

Atlassian publishes these listing endpoints as **public**, requiring no authentication. The `event` field in the response is the key to pass when configuring webhooks via API.

## 5. Selecting Minimal Triggers by Business Goal

A good webhook starts with the question **"Who needs to do what after which action?"**, not "Check all events just to be safe."

### 5.1. Decision Matrix

| Need | Subject | Triggers to subscribe | Receiver filter |
| --- | --- | --- | --- |
| Build after push to `main` of `payment-api` | Repo `payment-api` | `repo:push` | `push.changes[].new.name === "main"` and `new.type === "branch"` |
| Notify on new PR in `payment-api` | Repo `payment-api` | `pullrequest:created` | Destination or source branch if needed |
| Create release record when PR merges into `release/2.1` | Repo `payment-api` | `pullrequest:fulfilled` | `pullrequest.destination.branch.name === "release/2.1"` |
| Remind reviewer when changes are requested | Repo | `pullrequest:changes_request_created` | Appropriate team/reviewer |
| Sync approvals to review governance system | Repo | `pullrequest:approved`, `pullrequest:unapproved` | PR ID and new status |
| Record build statuses across multiple repos | Workspace | `repo:commit_status_created`, `repo:commit_status_updated` | Repo in allowlist, prevent loops |
| Sync repository info across workspace | Workspace | `repo:updated` | Only metadata fields to retain |
| Update PR comment dashboard | Repo | `pullrequest:comment_created` | PR within tracked scope |

If a system needs to know both when a PR is **created** and when it is **merged**, subscribing to the two keys `pullrequest:created` and `pullrequest:fulfilled` is appropriate. There is no need to add every comment, approval, and repository push event.

### 5.2. The `main` Branch Is Not a Separate Trigger Option

The **Triggers** section selects by **event type**, not arbitrary branch filters. Selecting `repo:push` does not mean you only receive pushes to `main`: you may receive pushes to `feature/*`, branch creations/deletions, or multiple ref updates.

The receiver must read `push.changes` and check:

```text
Event: repo:push
Repository: commerce-team/payment-api
Changes:
  - new.type == "branch"
  - new.name == "main"
Decision:
  Process only if at least one change matches
```

For `pullrequest:fulfilled`, filter by the PR's **destination branch** if the goal is to notify when changes merge into a release branch. These are two different payload schemas and do not share a single field path.

### 5.3. Narrower Scope Also Reduces Risk

Selecting fewer triggers helps:

- Fewer redundant notifications, reducing logs and request handling costs.
- Lower chance of executing unintended actions.
- Easier tracking of who is authorized to change workflows.
- Less unnecessary data sent to external services.
- Easier verification of correctness and troubleshooting.
- Lower risk of webhooks from returned events creating self-triggering loops.

Review the trigger list whenever new features or release branches are introduced; do not leave old rules running indefinitely with no owner.

## 6. Creating a Repository Webhook in the Bitbucket Cloud UI

A user with **Repository Admin** permission performs this on a **sandbox** repository:

1. Sign in to Bitbucket Cloud and open the right workspace and repository.
2. Next to the repository name, select **More actions (…) → Settings**.
3. Under **Workflow**, open **Webhooks**.
4. Click **Add webhook**.
5. Enter a short, clear **Title**, e.g., `CI – payment-api main`.
6. Enter the receiving endpoint's **URL**, e.g., `https://hooks.example.test/bitbucket/payment-main`.
7. Generate a high-entropy random **Secret** using the Generate secret button or an organization-approved mechanism. Store it in the receiver's secret manager.
8. Check **Active** if you want to receive events immediately; uncheck Active if you want to pre-configure and enable later.
9. **Do not enable Skip certificate verification** in normal operating environments. The HTTPS endpoint should use a valid TLS certificate trusted by a public CA.
10. Under **Triggers**, **Repository push** is selected by default. For other goals, choose **Choose from a full list of triggers** and check only the required events.
11. Double-check Title, URL, Secret stored on the receiver, event keys, and Active status; click **Save**.
12. Perform an appropriate test action and inspect **View requests**.

**Sample case:** A webhook to trigger Jenkins on pushes to `main` should subscribe solely to `Repository push`. Filtering for `main` is done in Jenkins/the receiver, not by also checking PR Created, PR Updated, or Build Status Updated.

### 6.1. Illustrative Configuration

| Field | Example value |
| --- | --- |
| Title | `payment-api main CI` |
| URL | `https://hooks.example.test/bitbucket/payment-api` |
| Secret | Random value in secret manager; **do not write in documentation** |
| Active | `true` |
| Triggers | `Repository push` |
| Subject | Repository `commerce-team/payment-api` |
| Receiver filter | `repo:push`, exact repo, `new.type=branch`, `new.name=main` |
| Action | Enqueue Jenkins build for the new commit SHA |
| Owner | Platform CI team |
| Monitoring | Request history + logs + job dashboard |

### 6.2. When to Set Active = false?

- Pre-configuring before a system migration.
- The receiver is not yet deployed or the secret is not yet aligned.
- Temporarily disabling during incident response with approval.
- Stopping an unused integration before deciding to delete the webhook.

Do not use `Active=false` as a substitute for event filtering in regular operation. When re-enabling, never **assume** all events during the disabled window will be replayed automatically; have a reconciliation mechanism if data is critical.

### 6.3. Why Must the URL Be Valid?

Bitbucket Cloud must be able to connect from Atlassian's infrastructure to the declared endpoint. `http://localhost:3000/hook`, private IPs, or internal hostnames without a public route are **not** URLs that Bitbucket Cloud can reach directly.

Use **HTTPS**, valid DNS, a trusted TLS certificate, and an organization-managed gateway/receiver. If the receiver sits inside a corporate network, set up an authorized ingress path such as a reverse proxy or API gateway; do not carelessly expose the entire internal network to the Internet for testing.

## 7. Creating Webhooks via the Bitbucket Cloud REST API

When managing configurations as code or provisioning webhooks across many repositories, you can use REST API 2.0.

### 7.1. Creating at the Repository Level

Endpoint:

```http
POST https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/hooks
Content-Type: application/json
```

Illustrative JSON:

```json
{
  "description": "payment-api main CI",
  "url": "https://hooks.example.test/bitbucket/payment-api",
  "active": true,
  "events": [
    "repo:push"
  ],
  "secret": "<VALUE_FROM_APPROVED_SECRET_STORE>"
}
```

`description` is the REST field representing the webhook's description. If an empty `secret` is passed or omitted, the webhook will have **no secret**, and Bitbucket will not generate `X-Hub-Signature` for its deliveries. In real deployments, replace the placeholder with a high-entropy secret from a secure store; never commit payloads containing secrets to source control.

Creation typically returns **HTTP 201 Created**. Check the response, `uuid`, `events`, and `secret_set` (if returned), then verify the configuration on the repository.

### 7.2. Creating at the Workspace Level

```http
POST https://api.bitbucket.org/2.0/workspaces/{workspace}/hooks
Content-Type: application/json
```

Example workspace hook receiving only PR merge events:

```json
{
  "description": "Workspace release merge notifications",
  "url": "https://hooks.example.test/bitbucket/release-events",
  "active": true,
  "events": [
    "pullrequest:fulfilled"
  ],
  "secret": "<WORKSPACE_WEBHOOK_SECRET>"
}
```

This configuration **does not automatically filter `release/*`** and **does not select individual repositories**. The receiver must verify that the payload belongs to an allowed repository/branch before processing.

### 7.3. Scopes and Permissions When Calling the API

Per the Bitbucket Cloud REST reference:

- Managing repository webhooks requires appropriate permissions; the UI requires Repository Admin.
- Workspace webhooks require **workspace owner** per API documentation.
- OAuth/Connect uses the `webhook` scope and additional permissions depending on subscribed events.
- API tokens or Forge use corresponding webhook scopes such as `read:webhook:bitbucket` and `write:webhook:bitbucket` where required by the API; specific event types may require extra scopes.

**Never** assume a Read-only repository token is sufficient to create webhooks. Do not use a personal employee token for long-lived automation; choose a managed identity/credential with minimal scopes and a clear lifecycle.

### 7.4. Post-Creation Management

The repository REST API supports listing, retrieving, updating, and deleting webhooks:

```text
GET    /2.0/repositories/{workspace}/{repo_slug}/hooks
GET    /2.0/repositories/{workspace}/{repo_slug}/hooks/{uid}
PUT    /2.0/repositories/{workspace}/{repo_slug}/hooks/{uid}
DELETE /2.0/repositories/{workspace}/{repo_slug}/hooks/{uid}
```

Use **edit/PUT** when updating the URL, secret, or `events` list instead of creating near-duplicate webhooks. Before deleting, check which consumer systems depend on it to avoid breaking CI/releases unexpectedly.

## 8. Payloads and Headers: Understanding What to Filter

When an event matches a trigger, Bitbucket sends an HTTP request with a JSON payload and several dedicated headers.

### 8.1. Important HTTP Headers

| Header | Meaning | Usage |
| --- | --- | --- |
| `X-Event-Key` | Event key, e.g., `repo:push` | Route to the appropriate handler branch |
| `X-Hook-UUID` | UUID of the webhook that emitted the delivery | Correlate logs with webhook configuration |
| `X-Request-UUID` | UUID of the request/delivery | Tracing and assisting idempotency |
| `X-Attempt-Number` | Delivery attempt count | Distinguish delivery retries during investigation |
| `X-Hub-Signature` | HMAC signature over raw body when the webhook has a Secret | **Authenticate before processing content** |
| `Content-Type` | Body format sent by the sender | Verify the request is valid JSON |

**Never treat `X-Event-Key`, `X-Hook-UUID`, or `X-Request-UUID` as proof of authenticity.** Any client can spoof headers. Only trust the payload after verifying HMAC or an organization-approved authentication mechanism.

### 8.2. Condensed `repo:push` Example

```json
{
  "actor": {
    "display_name": "Developer Demo"
  },
  "repository": {
    "full_name": "commerce-team/payment-api",
    "name": "payment-api"
  },
  "push": {
    "changes": [
      {
        "old": {
          "type": "branch",
          "name": "main"
        },
        "new": {
          "type": "branch",
          "name": "main",
          "target": {
            "hash": "abcdef1234567890"
          }
        }
      }
    ]
  }
}
```

This is a **condensed** example. Real payloads contain many more fields. `push.changes` can contain **multiple elements**, so iterate over all changes rather than only `changes[0]`.

When a branch is deleted, `new` can be `null`. When a branch is newly created, `old` can be `null`. Code that reads `change.new.name` without optional chaining/null checks can crash.

### 8.3. Condensed `pullrequest:fulfilled` Example

```json
{
  "repository": {
    "full_name": "commerce-team/payment-api"
  },
  "pullrequest": {
    "id": 42,
    "state": "MERGED",
    "source": {
      "branch": {
        "name": "feature/payment-timeout"
      }
    },
    "destination": {
      "branch": {
        "name": "release/2.1"
      }
    }
  }
}
```

To trigger a workflow after merging into `release/2.1`, the receiver checks `X-Event-Key === "pullrequest:fulfilled"`, the matching repository, and `pullrequest.destination.branch.name === "release/2.1"`.

**Do not use the source branch as the release target.** A PR from `feature/payment-timeout` into `main` might contain the word `release` in its title, which does not prove it merged into a release branch.

### 8.4. Each Event Has a Different Schema

- `repo:push` typically has a `push.changes` structure.
- `pullrequest:*` has a `pullrequest` structure and related states.
- `issue:*` has an issue object.
- `repo:commit_status_*` has the corresponding build/commit status structure.

The receiver must **classify the event before reading event-specific fields**. Do not write a single parser expecting `push.changes` on every payload and route all events through it.

## 9. Authenticating the Source with Webhook Secret and HMAC

A public webhook receiver can receive forged requests. If the receiver triggers Jenkins or a deployment whenever it sees `X-Event-Key: repo:push` without checking the signature, an external party could attempt unauthorized job triggers.

### 9.1. Bitbucket Cloud Mechanism

1. An admin creates a random **Secret** and configures it on the webhook.
2. The receiver stores the same secret in a secret manager or protected environment variable.
3. Bitbucket computes an **HMAC** signature from the **raw request body** and the secret.
4. The `X-Hub-Signature` header has the form `method=hex_digest`, currently `sha256=...`.
5. The receiver computes the HMAC over the **exact raw bytes** received and compares using a near-constant-time comparison.
6. Only when the signature is valid does it parse JSON, filter the event, and enqueue the job.

**Never re-sign parsed JSON with `JSON.stringify`**: key order, whitespace, or encoding may change, causing a signature mismatch. Compare digests with `timingSafeEqual` or an equivalent API, never a simple string equality check.

### 9.2. Node.js Example: Verifying and Filtering at the Receiver

This is an **experimental logic sample** using built-in Node.js `node:http` and `node:crypto` with no external dependencies. It only prints output and returns an HTTP response, **without implementing a queue or Jenkins integration**.

```javascript
import { createServer } from "node:http";
import { createHmac, timingSafeEqual } from "node:crypto";

const SECRET = process.env.BITBUCKET_WEBHOOK_SECRET;
const PORT = Number(process.env.PORT ?? 3000);
const EXPECTED_REPO = "commerce-team/payment-api";
const MAX_BODY_BYTES = 300 * 1024; // Example receiver limit.

if (!SECRET) {
  throw new Error("BITBUCKET_WEBHOOK_SECRET is required");
}

function validSignature(rawBody, supplied) {
  if (typeof supplied !== "string") return false;

  // Example accepts SHA-256 per current Bitbucket mechanism.
  const match = /^sha256=([a-f0-9]{64})$/i.exec(supplied.trim());
  if (!match) return false;

  const actual = Buffer.from(match[1], "hex");
  const expected = createHmac("sha256", SECRET).update(rawBody).digest();

  return actual.length === expected.length &&
    timingSafeEqual(actual, expected);
}

createServer(async (req, res) => {
  if (req.method !== "POST" || req.url !== "/hooks/bitbucket") {
    res.writeHead(404).end();
    return;
  }

  const chunks = [];
  let size = 0;
  for await (const chunk of req) {
    size += chunk.length;
    if (size > MAX_BODY_BYTES) {
      res.writeHead(413).end();
      return;
    }
    chunks.push(chunk);
  }

  const rawBody = Buffer.concat(chunks);

  if (!validSignature(rawBody, req.headers["x-hub-signature"])) {
    res.writeHead(401).end();
    return;
  }

  let payload;
  try {
    payload = JSON.parse(rawBody.toString("utf8"));
  } catch {
    res.writeHead(400).end();
    return;
  }

  const event = req.headers["x-event-key"];
  const isExpectedRepo = payload.repository?.full_name === EXPECTED_REPO;

  if (!isExpectedRepo || event !== "repo:push") {
    res.writeHead(204).end();
    return;
  }

  const changes = Array.isArray(payload.push?.changes)
    ? payload.push.changes : [];

  const mainPush = changes.some(
    change => change.new?.type === "branch" &&
              change.new?.name === "main"
  );

  if (!mainPush) {
    res.writeHead(204).end();
    return;
  }

  const hashes = changes
    .filter(change => change.new?.name === "main")
    .map(change => change.new?.target?.hash)
    .filter(Boolean);

  // Demo: log minimal metadata only; do not trigger production builds.
  console.log({
    event,
    hook: req.headers["x-hook-uuid"],
    request: req.headers["x-request-uuid"],
    hashes
  });
  res.writeHead(202).end();
}).listen(PORT);
```

**Limitations of this example:**

- The code demonstrates **verify first, filter second**; it lacks a durable queue, deduplication, rate limiting, metrics, shutdown handling, or Jenkins invocation access controls.
- `console.log` is not reliable business processing. When actually triggering CI, you must **persist the job to a durable queue before returning 2xx**, avoiding acknowledging success and then losing the event.
- HTTPS should be terminated at a trusted reverse proxy/gateway; never expose a test HTTP receiver directly to the Internet.
- The sample supports only the current `sha256` algorithm. If Bitbucket changes algorithms per documentation, update policy and implementation with tests rather than accepting arbitrary algorithms from the request.
- Even though Bitbucket enforces its own payload limit, the receiver must still enforce a safe body size threshold and handle malformed requests.
- Use separate secrets per webhook or webhook group per policy; avoid a single org-wide secret unless required.

### 9.3. Testing HMAC Verification

Atlassian publishes a test vector:

```text
Secret:    It's a Secret to Everybody
Payload:   Hello World!
Method:    sha256
Expected:  sha256=a4771c39fbe90f317c7824e83ddef3caae9cb3d976c214ace1f2937e133263c9
```

This is a **public test vector** for validating HMAC code—**never use it as a real secret**. In real systems, secrets must have high entropy and never appear in source code or logs.

Test the following cases:

- Valid signature → passes authentication layer.
- Missing `X-Hub-Signature` → HTTP 401/403.
- Wrong digest, wrong length, or unsupported algorithm → rejected.
- Body altered by even a single character → signature no longer matches.
- Valid signature but event not in allowlist → ignored in a controlled way.
- Valid signature but repo/branch out of scope → does not trigger CI.

## 10. Filtering Events in the Receiver: Do Not Treat Every Webhook Alike

After authentication, apply an **allowlist** structure for events, repositories, branches, and permitted actions.

### 10.1. Recommended Filter Order

```text
Raw HTTP request
      │
      ▼
HTTPS/gateway checks and size limit
      │
      ▼
Verify X-Hub-Signature HMAC
      │
      ▼
Read X-Event-Key and parse JSON
      │
      ▼
Check repository UUID/full_name against allowlist
      │
      ▼
Check branch / PR destination / status
      │
      ▼
Deduplicate delivery and verify job permissions
      │
      ▼
Persist to durable queue
      │
      ▼
Return fast 2xx
```

Never invoke Jenkins before confirming the exact repository/branch, as webhooks can carry information outside the consumer's intended scope.

### 10.2. Filtering Pushes When a Payload Has Multiple Changes

A single push can update multiple refs. Do not inspect only the first element:

```javascript
const changes = Array.isArray(body.push?.changes)
  ? body.push.changes : [];

const relevant = changes.filter(c =>
  c.new?.type === "branch" &&
  c.new?.name === "main"
);

if (relevant.length === 0) {
  // Not a push to main that needs processing.
}
```

If a workflow also handles **branch deletion**, write a dedicated branch of logic where `old` exists and `new === null`. Never mix branch deletion with "new commit on main".

### 10.3. Filtering PR Merges by Destination

```javascript
const matched =
  eventKey === "pullrequest:fulfilled" &&
  body.repository?.full_name === "commerce-team/payment-api" &&
  body.pullrequest?.destination?.branch?.name === "release/2.1";

if (matched) {
  // Enqueue release notification after verifying HMAC.
}
```

`pullrequest:fulfilled` only signals that the PR was merged; if a **deployment** is needed, the receiver must also verify commit state, permissions, and release policy. Do not assume that a PR merged into `release/2.1` always deploys straight to production.

### 10.4. What About Filtering by File Path, Author, or Labels?

The webhook trigger list **is not an arbitrary query language**. When conditions go beyond event keys/branches, the receiver can:

1. Read whatever fields actually exist in the payload.
2. If insufficient, call the Bitbucket Cloud REST API to fetch the PR/commit/diff using least-privilege credentials.
3. Evaluate against business rules.
4. Create the task only once the condition is confirmed.

**Example:** "Run a security scan only when a PR touches `infra/terraform/`" may require fetching the changed file list from the PR/commit API. Never guess that a JSON field `changed_files` always exists in every webhook payload.

## 11. Delivery, Retries, and Idempotency

A webhook is an HTTP notification, not a synchronous transaction with the receiving system. The receiver must handle **duplicate deliveries**, delays, and network errors.

### 11.1. Response Time and Retries

According to Atlassian's **Troubleshoot webhooks** documentation:

- If the receiver does not respond within about **10 seconds**, the request may be marked **TIMEOUT**.
- For **HTTP 500–599** responses, Bitbucket automatically retries up to **two more times**.
- The `X-Attempt-Number` header and Request history help inspect attempt counts.
- If a connection cannot be established, the UI may show **NETWORK ERROR**.

Do not rely on an assumption that every `4xx`, timeout, or outage is guaranteed to be retried. If zero event loss is mandatory, implement **reconciliation** or recovery processes outside webhooks.

### 11.2. When to Return 2xx?

| Receiver behavior | Consequence | Assessment |
| --- | --- | --- |
| Return 2xx before persisting the event | Work can be lost if the process crashes | **Unsafe** for critical workflows |
| Run a long build before returning response | Prone to timeouts, may trigger duplicate deliveries | Not recommended |
| Verify HMAC, filter, persist to durable queue, then return 2xx | Minimizes timeouts and prevents work loss after ACK | **Recommended** |
| Return 5xx when queue/event store is unavailable | May trigger retries per Bitbucket rules | Appropriate when safe acceptance is impossible |
| Return 2xx/204 for valid but out-of-scope events | Avoids creating unnecessary jobs | Appropriate once authenticated and clearly filtered |

A well-designed webhook receiver **does not wait for Jenkins to finish a test suite** before returning a response; the build runs asynchronously on a worker/CI after the event has been durably persisted.

### 11.3. Designing Idempotency

Example delivery-level key:

```text
webhook_uuid + request_uuid + event_key
```

After verifying the signature, this metadata can identify an already-processed delivery. However, a business action may be replayed with a **different request**, or the same change may produce requests from two webhooks (repo and workspace). For critical operations, add a **business-level** idempotency key such as:

```text
repository + event_type + commit_sha + workflow_name
```

Or for PR merged:

```text
repository + pull_request_id + destination_branch + merged_commit_sha
```

Choose keys based on the payload and actual state rather than assuming a single header is always unique across every representation of a business event. Retain processing records long enough to survive retries and replays.

### 11.4. Do Not Assume Strict Ordering

A newer push can reach the receiver before the job for an older push finishes. For builds and deployments, implement mechanisms to:

- Check the commit SHA at execution time.
- Bind builds to a specific SHA, not just a branch name.
- Cancel or mark older jobs obsolete when policy permits.
- For releases, confirm that the approved HEAD/commit is still the version intended for deployment.

A webhook only reports that an event **occurred**; it does not guarantee that it is still the latest state when a worker starts running.

## 12. Size Limits, Networking, and Security

### 12.1. 256 KB Maximum Payload

Atlassian notes that Bitbucket Cloud webhook payloads have a **256 KB** limit. If an event payload exceeds this size, the webhook may **fail to trigger** without a clear error message in some cases.

This can happen when a push contains huge commit messages or excessive metadata. Receiver design should not depend on webhooks always carrying full commit data; use the Bitbucket API to fetch additional details by SHA when needed.

### 12.2. IP Allowlists Are Only an Additional Layer

You may need to allowlist Bitbucket Cloud's outbound webhook IP addresses in your firewall/reverse proxy. Use the **current official IP ranges** from Atlassian rather than copying outdated lists into code.

However, **IP addresses do not replace HMAC signatures**: networks change, gateways can alter the perceived source IP, and certain scaling topologies require custom rules. Solid design combines TLS, HMAC, network restrictions, and downstream authorization.

### 12.3. Never Disable TLS Verification in Production

The **Skip certificate verification** option can assist test environments using self-signed certificates, but Atlassian warns it weakens verification of the receiving server's identity. In environments handling sensitive data, **do not enable** this option. Use valid certificates and a monitored HTTPS endpoint.

### 12.4. Protecting Secrets and Data

- Secrets must have sufficient randomness, reside in a secret store, and be readable only by the receiver app.
- Never embed secrets in URLs, query strings, commits, public config files, or screenshots.
- When rotating a secret, update the receiver and webhook according to a cutover plan; avoid mismatched values between the two sides.
- Restrict admin permissions to edit webhook URLs: a destination URL can leak metadata about a repository.
- Do not log full request bodies or HMAC headers in standard application logs; log only event key, repo, SHA, delivery/request ID, and required status.
- Never let an unverified payload dictate Jenkins job names, shell commands, or outbound request URLs.
- Never execute code based on an event without checking repository/branch/permissions.

## 13. Testing Webhooks Within Scope

After creating the webhook in a sandbox repository:

### 13.1. Repo Push Test

1. Enable **Request history** on the webhook.
2. Create a harmless commit on `feature/webhook-test` and push to the sandbox repository.
3. Verify the `repo:push` event appears in Request history.
4. Confirm the receiver returns **2xx/204** and **does not trigger main CI** because the branch does not match.
5. Create a commit on the designated sandbox target branch, e.g., `main` of the test repo, if permitted.
6. Verify the receiver accepts the event, filters the repo/branch properly, and enqueues **one job** for the corresponding SHA.
7. Replay an existing delivery using a controlled test mechanism to verify idempotency.

Never push directly to production `main` for testing. Branch restrictions may block direct pushes; do not ask to relax production rules for an exercise.

### 13.2. PR Merged Test

1. Create a PR in the sandbox repository targeting `release/training`.
2. Configure the webhook to receive `pullrequest:fulfilled`.
3. Create and merge the PR according to sandbox permissions/policy.
4. Verify the `X-Event-Key` header is `pullrequest:fulfilled`.
5. Confirm the receiver reads `pullrequest.destination.branch.name` accurately.
6. Merge another PR into `develop` and confirm it does not trigger the release workflow when filtered to `release/training`.
7. Test declining a PR: ensure it is not treated as merged.

### 13.3. Test Matrix

| ID | Action | Does webhook fire? | Does receiver create a job? |
| --- | --- | --- | --- |
| T1 | Push `feature/*`, subscribed to `repo:push` | Yes | No, if job is only for main |
| T2 | Push `main`, subscribed to `repo:push` | Yes | Yes, when HMAC and repo are valid |
| T3 | Add PR comment, webhook only subscribed to push | No, trigger does not match | No |
| T4 | PR created, webhook subscribed to `pullrequest:created` | Yes | Yes, if workflow requires it |
| T5 | PR merged, webhook subscribed to `pullrequest:fulfilled` | Yes | Yes, if destination matches |
| T6 | PR declined, webhook only subscribed to merged | No, trigger does not match | No |
| T7 | Send forged HTTP POST with `X-Event-Key` and no valid HMAC | Not a valid Bitbucket delivery | **No** |
| T8 | Valid delivery resent | May retry | Does not create a duplicate job |
| T9 | Bitbucket sends valid event from another repo via workspace webhook | Yes | No, if repo is outside allowlist |
| T10 | Receiver times out or returns 503 | Error logged; 5xx retries | No job lost after false ACK |
| T11 | Webhook `Active=false` | No new events emitted per configuration | No |
| T12 | Payload exceeds platform limit | May fail to send | Reconciliation mechanism needed if critical |

**Mark PASS only after observing evidence** in both Bitbucket Request history and the receiver/queue. Do not conclude a trigger "did not fire" simply because the consumer did not create a job: the request may have arrived and been filtered out as designed.

## 14. Viewing Request History and Troubleshooting Delivery Errors

Bitbucket Cloud provides a delivery monitoring screen:

1. Open **Repository settings → Webhooks**.
2. On the webhook to inspect, select **View requests**.
3. If history is not yet enabled, select **Enable history**.
4. Trigger a test event **after enabling history**.
5. Click **Load new requests** to fetch new entries.
6. Open **View details** to inspect the event, request/response headers, body (per permissions), and delivery attempts.

### 14.1. Interpreting Statuses

| Status | Common interpretation | Investigation direction |
| --- | --- | --- |
| `200`, `202`, `204` | Receiver returned a success/accepted code | Check the queue and whether the workflow actually processed |
| `400` | Invalid body/format at the receiver | Check schema, content type, and parser |
| `401`/`403` | Authentication or authorization rejected | Check secret, HMAC, gateway auth |
| `404` | Wrong URL route or endpoint does not exist | Check path and reverse proxy config |
| `429` | Receiver overloaded/rate-limited | Check backpressure and custom retry plan |
| `500`–`599` | Server error | Bitbucket may automatically retry up to two more times |
| `TIMEOUT` | No response received within time limit | Check network, slow processing before ACK |
| `NETWORK ERROR` | Cannot connect to URL | DNS, firewall, TLS, IP allowlist |

### 14.2. Distinguishing "Not Emitted" vs. "Emitted but Not Processed"

**No entry in Request history:**

- Was history enabled before the event?
- Does the webhook have `Active=true`?
- Was the right event key selected?
- Does the event belong to the webhook's repo/workspace subject?
- Did the payload exceed the 256 KB limit?
- Did the action actually occur after the webhook was saved?

**Entry exists with HTTP 2xx, but no job:**

- Did the receiver filter out the branch as intended?
- Did the receiver ACK before enqueuing and fail afterward?
- Was the job deduplicated because it was already processed?
- Is the queue or Jenkins job name misconfigured?
- Do the event key/payload schema match the parser?

**Entry exists with HTTP 5xx or TIMEOUT:**

- Is the receiver running heavy tasks before returning a response?
- Is the queue or a dependency unavailable?
- Is there a TLS/network error?
- Is a large request body or abnormal JSON handling causing issues?
- Check `X-Attempt-Number` and logs by request ID to detect duplicates.

## 15. End-to-End Scenario: Run Jenkins Only When `payment-api/main` Is Pushed

### 15.1. Context

A team has three repositories:

```text
Workspace: commerce-team
├── payment-api
│   ├── main
│   ├── develop
│   └── feature/*
├── payment-worker
└── storefront-web
```

Requirements:

- Run Jenkins job `payment-api-main-ci` when a push updates `main` in `payment-api`.
- Do not run this job for `feature/*`, `develop`, or other repositories.
- Do not trigger on PR comments, approvals, or build status events.
- Do not allow forged Internet requests to trigger Jenkins.
- Do not run duplicate jobs due to webhook retries.

### 15.2. Design

| Layer | Decision |
| --- | --- |
| Subject | Repository `commerce-team/payment-api` |
| Trigger | Solely `repo:push` |
| Receiver URL | `https://hooks.example.test/bitbucket/payment-api` |
| Authentication | HMAC `X-Hub-Signature` with a dedicated secret |
| Repo filter | Match `full_name`/UUID against allowlist |
| Branch filter | `push.changes` has `new.type=branch`, `new.name=main` |
| Event identity | `X-Hook-UUID`/`X-Request-UUID` and SHA after verification |
| Enqueue | Durably persist job before HTTP 202 |
| Worker | Trigger Jenkins using least-privilege credential and explicit SHA |
| Audit | Request history, queue metrics, Jenkins build log |
| Owner | Platform CI, with designated backup |

### 15.3. Implementation Steps

1. Repository Admin creates the webhook with a clear Title and selects only Repository push.
2. Secret is stored on the receiver, never committed to Git or placed in a URL.
3. Receiver verifies the raw-body HMAC.
4. Receiver reads `repo:push`, repository, and branch changes.
5. Pushes to `feature/payment-timeout` are logged but **do not** create Jenkins job `payment-api-main-ci`.
6. Valid pushes to `main` are enqueued for the corresponding commit SHA.
7. If Bitbucket retries the same request, deduplication prevents creating a duplicate job.
8. Jenkins runs CI; build status and test results are published back to the commit via the approved integration.
9. The team cross-checks Request history against job IDs.
10. If no job runs after a new push, inspect the sender, receiver, filter, and queue layers rather than immediately enabling all triggers.

### 15.4. Expected Results

- Webhook configured on the exact **repository**.
- Short trigger list containing only `repo:push`.
- No wasted CI runs from pushes to other branches.
- No path to trigger jobs from requests lacking valid HMAC.
- Jobs reference the exact commit SHA with deduplication.
- Failures can be diagnosed without viewing the secret.
- No need to grant push permissions to `main` for the webhook to function; pushes/merges remain governed by branch restrictions and team policy.

## 16. Second Scenario: Notify When a PR Merges into a Release Branch

Requirement: the release team wants to be notified when a PR in `payment-api` **is merged** into any `release/*` branch.

**Design:**

- Subject: repository `payment-api`.
- Trigger: `pullrequest:fulfilled`.
- Receiver filter: `pullrequest.destination.branch.name` starts with `release/`.
- Action: create a release notification containing PR ID, destination, and related commit.
- Do not notify when a PR is created, approved, or declined.
- Do not treat this notification as a production deployment command without separate approvals and release tooling.

Illustrative check:

```javascript
const isReleaseMerge =
  eventKey === "pullrequest:fulfilled" &&
  payload.repository?.full_name === "commerce-team/payment-api" &&
  payload.pullrequest?.destination?.branch?.name?.startsWith("release/");

if (isReleaseMerge) {
  // Enqueue a notification with an idempotency key.
}
```

If you need to distinguish `release/2.1` from `release/2.2`, filter for the exact branch name or an agreed pattern. Never construct shell commands from unvalidated branch names.

## 17. Webhook Governance and Maintenance Checklist

### Before Creation

- [ ] Identify the **owner** of the integration and receiving system.
- [ ] Pick the narrowest subject that meets the goal (prefer repository for a single repo).
- [ ] Select exact event keys; avoid checking all events.
- [ ] Document additional filters: repo, branch, PR destination, action type.
- [ ] Ensure the HTTPS endpoint has a valid TLS certificate and controlled public routing.
- [ ] Provision a random Secret and secure Secret storage.
- [ ] Plan for retries, deduplication, queuing, timeouts, and observability.

### During Configuration

- [ ] Verify Title, URL, and Admin permission on the repository/workspace.
- [ ] Select only the required triggers.
- [ ] Set Active according to the rollout plan.
- [ ] Never enable Skip certificate verification in production.
- [ ] Configure the Secret on both sender and receiver without exposing it in files/logs.
- [ ] Stay within the webhook limit and avoid duplicate configurations.
- [ ] Enforce body size limits and malformed JSON handling at the receiver.

### After Creation

- [ ] Enable Request history and trigger a test event.
- [ ] Inspect `X-Event-Key`, HTTP status, and Request details.
- [ ] Test both **in-scope** and **out-of-scope** events.
- [ ] Verify invalid signatures are rejected before creating jobs.
- [ ] Verify retries do not create duplicate actions.
- [ ] Return fast responses after durable enqueuing.
- [ ] Emit logs/metrics keyed by webhook ID and request ID.
- [ ] Verify CI jobs map to the right SHA/PR ID.
- [ ] Establish a secret rotation plan and handoff procedure if an owner leaves.
- [ ] Periodically review event lists, unused webhooks, URLs, and permission scopes.

**Completion criteria:** the webhook emits the right event types from the right subject; the receiver processes only valid repos/branches/PRs after authentication; logs and safe handling exist for duplicate or failing requests.

## 18. Exercises and Self-Assessment Questions

### Exercise A — Design Webhook Configurations from Requirements

For each requirement, choose the **subject**, **triggers**, **receiver filter**, and **action**:

| Requirement | Recommended configuration |
| --- | --- |
| Run tests when `main` of one repo receives a push | Repo + `repo:push` + filter `main` |
| Notify when a PR is created | Repo + `pullrequest:created` |
| Notify only when a PR merges into release | Repo + `pullrequest:fulfilled` + filter destination `release/*` |
| Audit merges across all repos in a workspace | Workspace + `pullrequest:fulfilled` + route by repo |
| Track PR approvals | Repo + `pullrequest:approved` and `pullrequest:unapproved` |
| Sync CI status changes | Repo + `repo:commit_status_created/updated` keyed accurately, avoiding loops |

**Explain:** Why is "all events on all repositories" usually inappropriate for a single Jenkins job?

### Exercise B — Create a Sandbox Webhook

1. Open a sandbox repository where you hold Repository Admin permission.
2. Go to **Repository settings → Workflow → Webhooks → Add webhook**.
3. Set Title to `training-main-webhook`.
4. Choose a sandbox HTTPS endpoint controlled by you/your team.
5. Generate a Secret and store it via a secret manager; do not screenshot the secret.
6. Select only `Repository push`, setting Active per plan.
7. Save, and enable View requests → Enable history.
8. Push a test commit to a feature branch and observe the delivery.
9. Confirm the receiver does not trigger main CI.
10. Using an approved test branch such as `main` in the sandbox, verify the filter works.
11. Record non-sensitive details: event key, HTTP status, request ID, and filter result.

### Exercise C — Payload Analysis

Suppose you receive:

```json
{
  "repository": {
    "full_name": "commerce-team/payment-api"
  },
  "push": {
    "changes": [
      {
        "new": {
          "type": "branch",
          "name": "feature/cache",
          "target": { "hash": "aaa111" }
        }
      },
      {
        "new": {
          "type": "branch",
          "name": "main",
          "target": { "hash": "bbb222" }
        }
      }
    ]
  }
}
```

Header:

```text
X-Event-Key: repo:push
```

Questions:

1. If you only read `changes[0]`, will the receiver miss the push to `main`?
2. Should you trigger the Jenkins build for `aaa111` or `bbb222`?
3. If the payload is resent, how do you prevent a duplicate job?
4. What should you do if the request lacks a valid HMAC signature?

**Suggested answers:** Iterate over all `push.changes`; pick the `main` change with SHA `bbb222`; apply idempotency; reject requests that fail HMAC verification.

### Exercise D — Post-Configuration Troubleshooting

A webhook was created and a PR was merged, yet the receiver received no notification. Check:

- Was `pullrequest:fulfilled` selected instead of only `repo:push`?
- Is the webhook Active?
- Does the PR belong to the webhook's repository/workspace?
- Was history enabled before the merge?
- Is there a Request log entry with an HTTP status, TIMEOUT, or NETWORK ERROR?
- Is the HTTPS endpoint or firewall blocking requests?
- Did the receiver accidentally filter out the destination branch?
- Do the HMAC secrets on both sides match?

### Self-Assessment Questions

1. What are the three basic components of a webhook in Bitbucket Cloud?
2. Why is a repository webhook usually a better fit than a workspace webhook for a job serving a single repository?
3. What is the default trigger when creating a repo webhook?
4. Can you directly select "only branch main" in the event keys list? If not, what must you do?
5. What is the difference between `pullrequest:created` and `pullrequest:fulfilled`?
6. Why is `pullrequest:fulfilled` appropriate for **post-merge** notifications?
7. Can a single webhook subscribe to multiple event keys?
8. How do `X-Event-Key` and `X-Hub-Signature` differ in purpose?
9. Why must HMAC be computed over the raw body?
10. What does `X-Request-UUID` help with, and does it guarantee security/idempotency by itself?
11. When a `push.changes` payload has multiple entries, how must it be processed?
12. When a branch is deleted, why can `change.new` cause errors if code does not check for null?
13. How does Bitbucket respond to HTTP 5xx from a receiver?
14. Why should a receiver ACK after enqueuing rather than waiting for a Jenkins build to finish?
15. If webhook Request history shows 202 but Jenkins did not run, which layers should you inspect?
16. Why should Skip certificate verification never be enabled in production?
17. What causes an event not to appear in Request history even though a user says they performed the action?
18. Why cannot code review/merge checks be replaced by an automated webhook?

**Passing criteria:** The learner can create a repository-level webhook in a sandbox, subscribe only to needed events, read request payloads/headers, filter the right repo/branch/PR, and explain how to verify HMAC and handle retries/idempotency.

## 19. Official References

Sources used to verify **Bitbucket Cloud** behavior:

- [Manage webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/)
- [Event payloads — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/)
- [Troubleshoot webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/)
- [Bitbucket Cloud Webhooks REST API — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/)
- [Repository hooks REST API — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/)
- [Workspace hooks REST API — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-workspaces/)
- [Webhook fails without an error message — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/webhook-fails-without-an-error-message/)
- [Bitbucket Cloud IP addresses — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/what-are-the-bitbucket-cloud-ip-addresses-i-should-use-to-configure-my-corporate-firewall/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Bitbucket Cloud Python sample to verify webhook signature — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-python-sample-code-to-verify-webhook-signature/)
- [Node.js crypto — HMAC and timingSafeEqual](https://nodejs.org/api/crypto.html)

**Takeaway:** An effective webhook is not one that receives the most events. It is one with the **right subject**, **sufficient triggers**, a **secure HTTPS endpoint**, **HMAC verified on the raw body**, **accurate repo/branch/PR filtering**, **duplicate and retry handling**, and **Request history** for cross-checking. These practices keep Bitbucket Cloud automation accurate, resource-efficient, and respectful of existing permissions and merge checks.

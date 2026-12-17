# Receiving Webhooks and Updating Code Insights Reports for the Exact Commit

> **Module:** COLLABORATION_BITBUCKET — learn to organize collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, and code reviews. Learners apply merge checks, Bitbucket Pipelines, webhooks, runners, and security measures to manage code changes and team releases.  
> **Chapter:** Practice.  
> **Scope:** Bitbucket Cloud repository push webhooks, webhook receiver, asynchronous event processing, and the Code Insights Reports API. Examples use Node.js, Express, BullMQ/Redis, and a simulated scanner; workspace, repository, token, commit SHA, and findings are lab data.  
> **Reference date:** 2026-12-15. Event payloads, API scopes, limits, and UI may change; check current Atlassian documentation before deploying to production.

## Practice Objectives

After completing this lesson, learners will be able to:

1. Create a repository webhook for push events and configure an HTTPS endpoint.
2. Verify webhooks using HMAC SHA-256 over the raw request body.
3. Read `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID`, and `X-Attempt-Number`.
4. Parse the `repo:push` payload to extract the branch head commit from `changes[].new.target.hash`.
5. Ignore branch deletion and tag events when only branch scanning is needed.
6. Recognize that `commits[]` may be truncated and choose the right API when the full commit range must be processed.
7. Enqueue webhook events into a durable queue and return a fast response.
8. Design idempotency so retries do not create duplicate scans/reports.
9. Run the scanner on the exact commit SHA received from the webhook.
10. Create or update a Code Insights report via the REST API.
11. Attach annotations to the right file, line, and commit.
12. Use a stable report ID and stable annotation external IDs to upsert results.
13. Handle report/annotation limits, stale findings, and API retries.
14. Verify the report appears in a pull request containing the corresponding commit.
15. Diagnose webhook signature failures, delivery timeouts, API authentication errors, and reports attached to the wrong commit.

## 1. Lab Architecture

This lab builds an integration flow between Bitbucket Cloud and a code analysis system:

1. Developer pushes code to a branch.
2. Bitbucket sends a `repo:push` webhook to an HTTPS endpoint.
3. The receiver verifies the HMAC signature, checks the event, and extracts the new commit SHA.
4. The receiver writes one or more scan jobs into a durable queue and returns HTTP 202.
5. A worker pulls a job, checks out/scans the exact commit SHA, and produces analysis results.
6. The worker calls the Code Insights Reports API to upsert the report on that commit.
7. The worker sends annotations with stable finding IDs to the report.
8. A reviewer opens a pull request containing that commit and views the report/annotations in Code Insights.

```mermaid
flowchart TD
    A["Developer pushes branch"] --> B["Bitbucket Cloud repo:push"]
    B --> C["HTTPS webhook receiver"]
    C --> D{"Valid HMAC?"}
    D -- "No" --> E["401: reject"]
    D -- "Yes" --> F["Parse changes[].new.target.hash"]
    F --> G["Persist job into durable queue"]
    G --> H["HTTP 202 Accepted"]
    G --> I["Worker pulls job"]
    I --> J["Checkout and scan exact commit SHA"]
    J --> K["PUT Code Insights report"]
    K --> L["POST annotations in batches"]
    L --> M["Verify report by commit"]
    M --> N["Pull request displays report and annotations"]
```

### 1.1. Why Separate the Receiver and Worker?

The webhook sender waits briefly for an HTTP response. Atlassian notes that requests can time out if the server does not respond within 10 seconds; 5xx responses may be retried up to two times. A scanner can take several minutes and APIs can experience transient errors, so never run the full scan inside the HTTP request handler.

The receiver should only verify the request, parse the payload, validate an allowed repository/event, extract the commit SHA, persist the job to a durable queue, and return 2xx only after the queue accepts the job.

The worker handles scanning, API calls, retries, and logging. If the queue write fails, the receiver returns 503 so Bitbucket has an opportunity to retry. Never return 202 before the job has been persisted successfully.

### 1.2. Data and Systems to Prepare

| Component | Purpose | Preparation |
| --- | --- | --- |
| Bitbucket Cloud repository | Emit push events | Lab repository with `main` and feature branches |
| Webhook URL | Receive events | HTTPS endpoint with a valid certificate |
| Webhook secret | Authenticate payloads | High-entropy random string stored in a secret manager |
| Node.js | Run receiver/worker | Organization-supported Node.js LTS |
| Express | HTTP endpoint | Middleware capturing the raw body |
| Redis + BullMQ | Durable queue | Lab Redis or managed queue service |
| Scanner | Analyze commit | Stub script or SAST/test scanner |
| Bitbucket API credential | Write Code Insights | OAuth/API token/access token with required permissions |
| Report ID | Identify scanner in Code Insights | E.g., `org-sast` |
| Finding external ID | Upsert annotations | Stable ID based on rule/path/fingerprint |

Never put webhook secrets, API tokens, Basic Authorization headers, or private keys into source code, pipeline YAML, logs, or commits.

## 2. Creating a Repository Webhook in Bitbucket Cloud

### 2.1. Creating the Endpoint

Example lab endpoint:

`https://insights.example.net/webhooks/bitbucket`

The endpoint must be reachable from Bitbucket Cloud, use HTTPS with a certificate trusted by a public certificate authority, accept POST requests with a JSON body, enforce an appropriate body size limit, respond quickly after persisting jobs, and emit request logs.

Bitbucket Cloud troubleshooting documentation currently notes a 256 KB webhook payload limit. Never enable `Skip certificate verification` just to make a webhook work. If an endpoint uses a self-signed certificate, deploy a valid certificate or configure TLS properly.

### 2.2. Creating the Webhook

1. Open the repository in Bitbucket Cloud.
2. Select Repository settings → Webhooks.
3. Select Add webhook.
4. Enter a title, such as `Code Insights scanner`.
5. Enter the endpoint URL.
6. Generate a high-entropy secret token and store it in a secret manager.
   Once saved, the secret cannot be viewed again in the UI; if lost, generate/rotate a new secret and update the receiver simultaneously.
7. Select trigger Repository push.
8. Keep certificate verification enabled.
9. Save webhook.
10. Perform a test push to confirm delivery.

A repository administrator has permission to create repository webhooks. Bitbucket Cloud currently permits up to 50 webhooks per repository; check current documentation if the organization runs many integrations.

### 2.3. Webhook Request Headers

Bitbucket Cloud sends key headers:

| Header | Meaning | Usage |
| --- | --- | --- |
| X-Event-Key | Event type, e.g., `repo:push` | Select parser/handler |
| X-Hook-UUID | UUID of the webhook | Trace webhook configuration |
| X-Request-UUID | UUID of the request delivery | Idempotency and correlation |
| X-Attempt-Number | Delivery attempt counter | Distinguish initial delivery from retries |
| X-Hub-Signature | HMAC signature of raw payload | Authenticate body |

Do not rely solely on IP addresses or `User-Agent` to authenticate webhooks. Use a secret and HMAC signature; an IP allowlist can be added per network policy.

## 3. Reading the repo:push Payload Properly

### 3.1. Main Structure

A push event has event key `repo:push`. The payload includes `actor`, `repository`, and `push.changes`. Each change describes an updated reference.

Key fields to inspect:

- `repository.full_name`: `workspace/repository` identifying the source.
- `push.changes[]`: list of branch/tag refs updated in the push.
- `change.new.type`: ref type, such as `branch` or `tag`.
- `change.new.name`: ref name.
- `change.new.target.hash`: head commit after the push.
- `change.old.target.hash`: head commit before the push if present.
- `change.forced`: whether the push was forced.
- `change.new`: may be `null` when a branch is deleted.
- `change.commits`: list of up to 5 most recent commits in the payload.
- `change.truncated`: indicates whether the commits list was truncated.

Abbreviated payload example:

```json
{
  "actor": {
    "display_name": "Developer One"
  },
  "repository": {
    "full_name": "commerce/payment-api",
    "slug": "payment-api"
  },
  "push": {
    "changes": [
      {
        "created": false,
        "forced": false,
        "closed": false,
        "old": {
          "target": {
            "hash": "1111111111111111111111111111111111111111"
          }
        },
        "new": {
          "type": "branch",
          "name": "feature/retry-payment",
          "target": {
            "type": "commit",
            "hash": "a81f3c9d7e6b5a4c3d2e1f001122334455667788"
          }
        },
        "commits": [
          {
            "hash": "a81f3c9d7e6b5a4c3d2e1f001122334455667788",
            "message": "Add retry handling"
          }
        ],
        "truncated": false
      }
    ]
  }
}
```

### 3.2. Extracting the Exact Commit SHA

For each branch change, the head commit after the push is at:

`change.new.target.hash`

Do not use the following values as the target commit for the report:

- `change.old.target.hash`: this is the commit before the push.
- Branch names like `main` or `feature/retry-payment`.
- `repository.mainbranch`: the default branch is not necessarily the pushed branch.
- PR destination commit: that is code on the target branch, not the source commit being scanned.
- First commit in `change.commits[]`: array ordering and truncation make this unreliable for determining the head.

If reporting only for the latest state of the branch, use `change.new.target.hash`. This is the ref's SHA after the push and the commit to scan.

### 3.3. Branch Deletion, Tags, and Force Pushes

| Case | Payload | Action |
| --- | --- | --- |
| Normal branch push | `new.type = branch`, `new.target.hash` present | Queue scan for head SHA |
| Branch creation | `old = null`, `new.type = branch` | Queue scan for head SHA |
| Branch deletion | `new = null` | Do not create scan job |
| Tag push | `new.type = tag` | Ignore if policy scans only branches |
| Force push | `forced = true`, `new.target.hash` is new head | Scan new commit; do not use old SHA |
| Single push updates multiple refs | `changes[]` has multiple elements | Process each branch ref, dedupe by commit SHA |

One commit can appear on multiple branches in a single push. Deduplicate by repository + commit + scanner revision to avoid scanning the same SHA multiple times.

### 3.4. The Payload Does Not Include Every Commit

Bitbucket Cloud includes at most the 5 most recent commits in each change payload. When a push contains more than 5 commits, `truncated` is set to `true`.

- If updating Code Insights only for the branch head, `new.target.hash` is still sufficient to identify the exact commit.
- If reporting on every commit in the push, use the change's `commits` API link to query the commit range and handle pagination.
- Never assume `commits[]` represents the entire commit history.
- On a force push, the commits list reflects the new reference; commits dropped during a rebase/force push are not included in that list.

## 4. Verifying HMAC Before Parsing the Payload

### 4.1. How Bitbucket Signs Webhooks

When a webhook secret is configured, Bitbucket Cloud computes an HMAC over the raw payload body and secret. The signature is sent in `X-Hub-Signature` in the form:

`sha256=<hex-digest>`

As of the reference date, Bitbucket Cloud sends HMAC SHA-256. The header includes a method prefix indicating the algorithm; code should parse the method and permit only algorithms in a supported allowlist.

**Always verify over the raw body before parsing or formatting JSON.** Even a single whitespace or encoding change can alter the digest.

### 4.2. Node.js Signature Verification Example

```javascript
import { createHmac, timingSafeEqual } from "node:crypto";

export function verifyBitbucketSignature(rawBody, signatureHeader, secret) {
  if (!Buffer.isBuffer(rawBody) || !secret || !signatureHeader) {
    return false;
  }

  const parts = signatureHeader.split("=", 2);
  if (parts.length !== 2) return false;

  const method = parts[0];
  const suppliedHex = parts[1];

  // Current Bitbucket Cloud webhook documentation specifies sha256.
  // Extend this allowlist only when the provider documents another method.
  if (method !== "sha256") return false;
  if (!/^[0-9a-f]{64}$/i.test(suppliedHex)) return false;

  const expected = createHmac(method, secret)
    .update(rawBody)
    .digest();

  const supplied = Buffer.from(suppliedHex, "hex");

  return supplied.length === expected.length &&
    timingSafeEqual(expected, supplied);
}
```

Use `timingSafeEqual` to compare digests. Never use standard string equality for signatures. Store the secret in a secret manager or environment secret; never write it to logs.

### 4.3. Request Checks After Signature Passes

Once the signature passes:

1. Read `X-Event-Key`.
2. Read `X-Hook-UUID` and `X-Request-UUID`.
3. Parse JSON from the raw body.
4. Verify the repository belongs to an allowed workspace/repository allowlist.
5. Verify the event type is supported.
6. Extract commit SHAs and construct jobs.
7. Write jobs to the queue.
8. Return 202 only after the queue persists successfully.

If the signature is invalid, return 401. If the JSON body is invalid, return 400. If the queue write fails, return 503 so Bitbucket can retry.

## 5. Building the Webhook Receiver with Express and BullMQ

### 5.1. Installing Dependencies

The lab example uses Node.js and Redis:

```bash
npm init -y
npm install express bullmq ioredis
```

Create `webhook-server.mjs`. Set the environment variables:

- `PORT`
- `BITBUCKET_WEBHOOK_SECRET`
- `REDIS_URL`
- `SCANNER_REVISION`

Never hardcode secrets inside `.mjs` files.

### 5.2. Receiver Code

```javascript
import express from "express";
import { createHmac, timingSafeEqual } from "node:crypto";
import { Queue } from "bullmq";
import IORedis from "ioredis";

const app = express();
const redis = new IORedis(process.env.REDIS_URL, {
  maxRetriesPerRequest: null
});

const queue = new Queue("bitbucket-code-insights", {
  connection: redis
});

const secret = process.env.BITBUCKET_WEBHOOK_SECRET;
const scannerRevision = process.env.SCANNER_REVISION || "v1";

function verifySignature(rawBody, header) {
  if (!Buffer.isBuffer(rawBody) || !secret || !header) return false;

  const parts = header.split("=", 2);
  if (parts.length !== 2) return false;

  const method = parts[0];
  const suppliedHex = parts[1];

  if (method !== "sha256") return false;
  if (!/^[0-9a-f]{64}$/i.test(suppliedHex)) return false;

  const expected = createHmac(method, secret)
    .update(rawBody)
    .digest();

  const supplied = Buffer.from(suppliedHex, "hex");

  return supplied.length === expected.length &&
    timingSafeEqual(expected, supplied);
}

function makeScanJobs(payload, requestId, hookId) {
  const fullName = payload.repository?.full_name || "";
  const repoParts = fullName.split("/");

  if (repoParts.length !== 2 || !repoParts[0] || !repoParts[1]) {
    throw new Error("Invalid repository.full_name");
  }

  const workspace = repoParts[0];
  const repoSlug = repoParts[1];
  const changes = payload.push?.changes || [];
  const jobs = [];
  const seen = new Set();

  for (const change of changes) {
    const ref = change.new;

    // Branch deletion has new=null. Tags are outside this lab's scope.
    if (!ref || ref.type !== "branch") continue;

    const commit = ref.target?.hash;
    if (!commit || !/^[0-9a-f]{40}$/i.test(commit)) {
      throw new Error("Missing or invalid full commit SHA");
    }

    if (seen.has(commit)) continue;
    seen.add(commit);

    const jobId = [
      workspace,
      repoSlug,
      commit,
      scannerRevision
    ].join("-");

    jobs.push({
      name: "scan-commit",
      data: {
        workspace,
        repoSlug,
        branch: ref.name,
        commit,
        forced: Boolean(change.forced),
        requestId,
        hookId,
        scannerRevision
      },
      opts: {
        jobId,
        attempts: 4,
        backoff: {
          type: "exponential",
          delay: 5000
        },
        removeOnComplete: {
          age: 7 * 24 * 60 * 60
        },
        removeOnFail: false
      }
    });
  }

  return jobs;
}

// Keep raw body for HMAC validation. Do not add express.json() before this route.
app.post(
  "/webhooks/bitbucket",
  express.raw({
    type: "application/json",
    limit: "256kb"
  }),
  async (req, res) => {
    const signature = req.get("X-Hub-Signature");

    if (!verifySignature(req.body, signature)) {
      return res.sendStatus(401);
    }

    const eventKey = req.get("X-Event-Key") || "";
    const requestId = req.get("X-Request-UUID") || "";
    const hookId = req.get("X-Hook-UUID") || "";

    if (!requestId || !hookId) {
      return res.sendStatus(400);
    }

    if (eventKey !== "repo:push") {
      return res.sendStatus(204);
    }

    let payload;
    try {
      payload = JSON.parse(req.body.toString("utf8"));
    } catch {
      return res.sendStatus(400);
    }

    let jobs;
    try {
      jobs = makeScanJobs(payload, requestId, hookId);
    } catch (error) {
      console.error("Invalid push payload:", error.message);
      return res.sendStatus(400);
    }

    try {
      if (jobs.length > 0) {
        await queue.addBulk(jobs);
      }

      // Acknowledge only after the jobs are persisted in Redis.
      return res.sendStatus(202);
    } catch (error) {
      console.error("Unable to persist webhook jobs:", error.message);
      return res.sendStatus(503);
    }
  }
);

const port = Number(process.env.PORT || 3000);
app.listen(port, () => {
  console.log("Webhook receiver listening on port " + port);
});
```

This is a lab skeleton; before production, add a repository allowlist, structured logging, metrics, queue monitoring, Redis persistence/backups, and secret management. Do not log raw payloads if they contain unnecessary internal data.

### 5.3. Why Does the Job ID Omit the Branch Name?

One commit can be referenced by multiple branches. Code Insights reports attach to a commit SHA, not a branch. Therefore, job identity should be based on workspace, repository slug, commit SHA, and scanner revision/configuration.

If the scanner rule set changes substantially, increment `SCANNER_REVISION` to allow re-scanning the same commit. On mere delivery retries, BullMQ keeps the same job ID to avoid enqueueing the same work multiple times.

## 6. Choosing the Right Commit for Code Insights

### 6.1. Push Webhook: Use the New Branch Head

For `repo:push`, the report for the latest branch state should attach to:

`change.new.target.hash`

Example:

| Field | Value | Use as Report Commit? |
| --- | --- | --- |
| `change.old.target.hash` | `1111...` | No, this is the head before the push |
| `change.new.target.hash` | `a81f...` | Yes, this is the head after the push |
| `change.new.name` | `feature/retry-payment` | No, this is the branch name |
| `repository.mainbranch.name` | `main` | Not necessarily the pushed branch |
| `change.commits[0].hash` | A commit in the list | Do not infer head from this without verifying |

If a push adds 3 commits and only an aggregate report for the new branch state is needed, scan `new.target.hash`. The report attaches to that head commit.

### 6.2. If the Webhook Is a Pull Request Event

Pull request events contain:

- `pullrequest.source.commit.hash`: head commit of the source branch.
- `pullrequest.destination.commit.hash`: head commit of the destination branch.
- `pullrequest.merge_commit.hash`: merge commit if the PR has already been merged.

If a scanner runs on PR events, select the source commit hash when analyzing code proposed by the PR. Never attach the report to the destination commit merely because the PR targets `main`. If analyzing the merge result after a PR is merged, that is a separate workflow and must use the merge commit hash.

Note: pull request event payload examples may display source commit hashes in abbreviated form. The Reports API requires an exact commit identifier; if the hash in a payload is incomplete, query the source branch/commit via the REST API to obtain the full commit hash before constructing the report URL. Never pad characters or guess a SHA.

If the source repository is a fork, identify the actual repository holding the source commit and ensure the API credential has access to that repository.

### 6.3. Never Scan a Commit SHA Guessed by the Worker

A webhook is a snapshot of a ref update. A worker may start processing after the branch has received additional commits. Never replace the event's SHA with `git rev-parse origin/branch` at worker runtime, because the worker could scan a different commit than the event being processed.

Rules:

- The job stores the exact commit SHA from the webhook.
- The scanner checks out that exact SHA.
- The report URL contains that exact SHA.
- If an older job is superseded by a newer commit, it can be marked obsolete under an explicit policy; never write results from an older commit to the report path of a newer commit.

### 6.4. When Reporting on Every Commit in a Push

`commits[]` in a webhook holds at most 5 entries. When `truncated = true`:

1. Use `change.links.commits.href` or the corresponding commits endpoint.
2. Send an authenticated request.
3. Follow the `next` URL to paginate until all pages are read.
4. Determine the commit range using old/new refs.
5. Create a scan job for each commit to process.
6. Deduplicate by commit SHA and scanner revision.

Never increment/decrement SHAs or infer the commit list by reading only the 5 entries in the payload.

## 7. Code Insights Reports API

### 7.1. Reports Are Commit-Scoped Resources

Code Insights provides reports, metrics, and annotations for code review. The Reports API path has the form:

```text
PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
```

The `commit` segment in the path determines which commit the report attaches to. Reports are not created against a branch name or pull request ID.

### 7.2. Stable Report ID

Example report ID:

`org-sast`

The ID must be unique among reports on the same commit. Prefix it with the system name to prevent collisions with other scanners/integrations.

- The first PUT creates the report.
- Another PUT with the same report ID on the same commit updates the existing report.
- The same report ID on a different commit is a separate report because the commit path differs.
- GET reports by commit can be used to verify the report was created.

Do not generate a fresh UUID on every retry if you intend to upsert. Use a stable scanner-specific ID.

### 7.3. Report Payload

| Field | Meaning | Example |
| --- | --- | --- |
| title | Report title | `SAST security scan` |
| details | Summary description | `3 vulnerabilities found` |
| report_type | Report category | `SECURITY` |
| reporter | System creating the report | `org-sast` |
| result | Overall status | `PASSED`, `FAILED`, `PENDING` |
| link | URL to full results | Link to scanner run |
| data | Metrics displayed on report | Count, duration, coverage |

Report `data` can hold up to 10 elements. Always send at least one metric to provide a readable summary.

Common `report_type` values include `SECURITY`, `COVERAGE`, `TEST`, `BUG`. Metrics support types `BOOLEAN`, `DATE`, `DURATION`, `LINK`, `NUMBER`, `PERCENTAGE`, `TEXT`.

### 7.4. Report Payload Example

```json
{
  "title": "SAST security scan",
  "details": "The scanner found 2 vulnerabilities in this commit.",
  "report_type": "SECURITY",
  "reporter": "org-sast",
  "link": "https://scanner.example.net/runs/run-2026-001",
  "result": "FAILED",
  "data": [
    {
      "title": "Findings",
      "type": "NUMBER",
      "value": 2
    },
    {
      "title": "High or critical",
      "type": "NUMBER",
      "value": 1
    },
    {
      "title": "Scan duration",
      "type": "DURATION",
      "value": 18300
    }
  ]
}
```

`DURATION` uses milliseconds. `PERCENTAGE` uses a number from 0 to 100. `BOOLEAN` must be a JSON boolean, not the string `"true"`.

## 8. Creating Reports and Annotations from the Worker

### 8.1. Worker Implementation

Create `insights-worker.mjs`. The worker shares the same Redis connection and queue name with the receiver. In the example, `runScannerForCommit()` is an adapter to replace with your organization's real SAST/test tool.

```javascript
import { Worker } from "bullmq";
import IORedis from "ioredis";

const redis = new IORedis(process.env.REDIS_URL, {
  maxRetriesPerRequest: null
});

const queueName = "bitbucket-code-insights";
const reportId = "org-sast";
const authHeader = process.env.BITBUCKET_AUTH_HEADER;

if (!authHeader) {
  throw new Error("BITBUCKET_AUTH_HEADER is required");
}

function reportUrl(job) {
  return (
    "https://api.bitbucket.org/2.0/repositories/" +
    encodeURIComponent(job.workspace) + "/" +
    encodeURIComponent(job.repoSlug) +
    "/commit/" + encodeURIComponent(job.commit) +
    "/reports/" + encodeURIComponent(reportId)
  );
}

async function apiRequest(url, options) {
  const response = await fetch(url, {
    ...options,
    headers: {
      Authorization: authHeader,
      Accept: "application/json",
      ...(options.headers || {})
    }
  });

  if (!response.ok) {
    const body = await response.text();
    throw new Error(
      "Bitbucket API returned " + response.status + ": " + body
    );
  }

  return response;
}

function mapFinding(finding) {
  if (!finding.fingerprint || !finding.path) {
    throw new Error("Finding fingerprint and repository path are required");
  }
  if (finding.line !== undefined &&
      (!Number.isInteger(finding.line) || finding.line < 1)) {
    throw new Error("Finding line must be a 1-based positive integer");
  }

  const allowedSeverity = new Set([
    "CRITICAL",
    "HIGH",
    "MEDIUM",
    "LOW"
  ]);

  const severity = String(finding.severity || "MEDIUM").toUpperCase();
  const safeSeverity = allowedSeverity.has(severity)
    ? severity
    : "MEDIUM";

  return {
    external_id: finding.fingerprint,
    title: finding.ruleName,
    annotation_type: "VULNERABILITY",
    summary: finding.message,
    details: finding.description || finding.message,
    severity: safeSeverity,
    path: finding.path,
    line: finding.line
  };
}

async function publishReport(job, scan) {
  const findings = scan.findings || [];
  const criticalOrHigh = findings.filter((finding) => {
    const severity = String(finding.severity || "").toUpperCase();
    return severity === "CRITICAL" || severity === "HIGH";
  }).length;

  const report = {
    title: "SAST security scan",
    details: findings.length === 0
      ? "No security findings were reported."
      : findings.length + " finding(s) were reported.",
    report_type: "SECURITY",
    reporter: "org-sast",
    link: scan.reportUrl,
    result: criticalOrHigh > 0 ? "FAILED" : "PASSED",
    data: [
      {
        title: "Findings",
        type: "NUMBER",
        value: findings.length
      },
      {
        title: "High or critical",
        type: "NUMBER",
        value: criticalOrHigh
      },
      {
        title: "Duration",
        type: "DURATION",
        value: scan.durationMs
      }
    ]
  };

  const url = reportUrl(job);

  await apiRequest(url, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(report)
  });

  // Code Insights allows up to 1000 annotations per report.
  // Keep the most severe findings if the scanner produces more.
  const orderedFindings = [...findings].sort((a, b) => {
    const rank = {
      CRITICAL: 4,
      HIGH: 3,
      MEDIUM: 2,
      LOW: 1
    };
    const aRank = rank[String(a.severity).toUpperCase()] || 0;
    const bRank = rank[String(b.severity).toUpperCase()] || 0;
    return bRank - aRank;
  });

  const annotations = orderedFindings
    .slice(0, 1000)
    .map(mapFinding);

  const annotationsUrl = url + "/annotations";

  // Bulk annotation endpoint accepts at most 100 objects per request.
  for (let index = 0; index < annotations.length; index += 100) {
    const batch = annotations.slice(index, index + 100);

    await apiRequest(annotationsUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify(batch)
    });
  }
}

async function runScannerForCommit(job) {
  // Replace this stub with your scanner adapter.
  // It must checkout and analyze job.commit exactly.
  return {
    findings: [],
    durationMs: 1200,
    reportUrl: "https://scanner.example.net/runs/" + job.commit
  };
}

const worker = new Worker(
  queueName,
  async (job) => {
    const scan = await runScannerForCommit(job.data);
    await publishReport(job.data, scan);
    return {
      commit: job.data.commit,
      reportId
    };
  },
  {
    connection: redis,
    concurrency: 4
  }
);

worker.on("failed", (job, error) => {
  console.error(
    "Code Insights job failed",
    job?.id,
    job?.data?.commit,
    error.message
  );
});
```

In production, the scanner adapter must check out the commit by SHA rather than just branch name. `runScannerForCommit()` must also store result artifacts/logs in a controlled location and return a valid report URL.

### 8.2. Configuring Authentication

The example worker reads `BITBUCKET_AUTH_HEADER` from a secret manager. Its value must match the chosen authentication method:

- OAuth 2.0: use an access token and `Bearer` header.
- API token: use the authentication scheme supported by Atlassian for API tokens, typically `Basic` with Atlassian account email and API token.
- Access token: use the scheme specified by the corresponding token documentation.

`BITBUCKET_AUTH_HEADER` must include the scheme itself, e.g., `Bearer ...` or `Basic ...`; do not store a raw token and assume every credential type uses `Bearer`.

Do not assume all token types share identical scope semantics. The Reports API requires repository access and repository scopes matching the credential type. Follow least privilege; never grant workspace admin if the scanner only needs to write Code Insights to one repository.

If reports are generated directly from Bitbucket Pipelines, you can use the Reports API proxy at `localhost:29418` so Bitbucket adds the authorization header automatically; see section 12.

### 8.3. Report URL Must Use the Commit SHA from the Job

The worker builds the URL from `workspace`, `repoSlug`, `commit`, and `reportId`. Never fetch the latest SHA from the branch when the worker runs. For example, if a job receives `a81f...`, the report URL must contain `a81f...` exactly, even if the branch has since moved to another commit.

## 9. Creating Annotations with Stable IDs

### 9.1. Annotations Are Findings Attached to the Diff

Annotations can appear on files or lines of code inside the pull request diff. Common fields:

| Field | Meaning |
| --- | --- |
| external_id | Unique, stable ID for the finding |
| annotation_type | `VULNERABILITY`, `CODE_SMELL`, or `BUG` |
| summary | Short summary |
| details | Additional details |
| severity | `CRITICAL`, `HIGH`, `MEDIUM`, `LOW` |
| path | Relative path from repository root |
| line | Relevant line of code |
| link | URL to finding in scanner |

`annotation_type` and `summary` are required fields per the documentation. If a finding cannot attach to a specific line, create a file-level annotation by supplying `path` without `line`.

`path` must be relative to the repository root and match the file in the scanned commit. `line` is the 1-based line number in that file version at that exact commit. If the scanner outputs 0-based line numbers, convert them before sending. If `path`/`line` does not exist in the commit because the scanner analyzed the wrong revision, the annotation may fail to appear at the right position.

### 9.2. external_id Must Be Stable

Do not generate a random UUID on every retry. Use a scanner fingerprint or a stable composite:

- Rule ID.
- Repository-relative path.
- Finding fingerprint.
- Location/line if the scanner fingerprint does not already encode location.

Example:

`external_id = sast:SQLI:src/payment/query.ts:fingerprint-7f12`

The same finding in a subsequent scan must reuse the same external ID so the API updates the existing annotation instead of creating duplicates.

### 9.3. Annotation Limits

- One report allows at most 1,000 annotations.
- Bulk POST accepts at most 100 annotations per request.
- Each annotation needs a unique external ID within the report.
- If a scanner produces over 1,000 findings, prioritize higher severities and link to the full scanner results in report `details`.
- Split uploads into batches of 100.
- Check the response of every batch; never mark the job complete if any batch failed.

### 9.4. Deleting Stale Annotations

Bulk create/update does not automatically remove annotations from a prior scan if a finding no longer exists.

For instance, the first scan reported finding `F-100`, and a new scan fixed the issue so `F-100` is gone. If you only POST the new annotations, the old `F-100` annotation may remain in the report.

Reconciliation workflow:

1. GET the list of existing annotations for the report across all pages.
2. Build the set of `external_id` values from the new scan.
3. Compare against the set of IDs stored on Bitbucket.
4. PUT/POST to create or update remaining findings.
5. DELETE old annotation IDs no longer present in the scan results.
6. GET the report/annotations again to confirm final state.

If you prefer not to reconcile manually, you can delete the old report and recreate it under a controlled workflow, though that may briefly make the report disappear from the PR. Never delete reports belonging to other scanners.

## 10. Ensuring Reports Attach to the Right Commit in a Pull Request

### 10.1. Conditions for a Report to Appear in a PR

Code Insights reports are created per commit. For reviewers to see the report in a PR:

- The commit SHA in the Reports API must belong to the source branch/PR under review.
- The repository/workspace in the API path must be the repository holding the commit.
- The report is uploaded before or while the PR is under review.
- The integration has permission to write reports and annotations.
- Report type, data, and annotation payloads are valid.

A report attached to the destination commit or a commit outside the PR source history will not represent the code changes the reviewer is inspecting.

### 10.2. Comparison Example

PR `feature/retry-payment` → `main`:

| Commit | Role | Use as Code Insights Commit for Source Scan? |
| --- | --- | --- |
| `a81f...` | Source branch HEAD after push | Yes |
| `1111...` | Source branch HEAD before push | No for new scan results |
| `ce59...` | Destination `main` HEAD | No |
| `7644...` | Merge commit after PR merged | Only if scanning the merge result post-merge |

### 10.3. Verifying with the GET Reports API

After PUTting the report, call:

```bash
curl --request GET \
  "https://api.bitbucket.org/2.0/repositories/commerce/payment-api/commit/a81f3c9d7e6b5a4c3d2e1f001122334455667788/reports" \
  --header "Authorization: Bearer <access-token>" \
  --header "Accept: application/json"
```

Verify:

- Report ID `org-sast` appears in the results.
- `title`, `report_type`, and `result` are accurate.
- `data` contains the expected metrics.
- `updated_on` reflects the latest update.
- Annotations belong to the right report ID.

Then open the PR containing commit `a81f...` → Reports. In the diff view, confirm annotations point to the right file and line.

## 11. Handling Retries, Idempotency, and Out-of-Order Events

### 11.1. Webhook Delivery Retries

Atlassian Cloud webhook troubleshooting notes:

- Requests time out after 10 seconds if the endpoint does not respond.
- Responses 500–599 may be retried up to two times.
- `X-Attempt-Number` indicates the delivery attempt.
- Request logs show HTTP status, `TIMEOUT`, or `NETWORK ERROR`.
- Payloads have a 256 KB limit.

Therefore, the receiver must respond quickly after persisting jobs to the queue. Never run the scanner, clone the repository, or upload annotations synchronously inside the webhook HTTP request.

### 11.2. Two-Layer Idempotency

**Webhook/queue layer:**

- Log `X-Request-UUID`, `X-Hook-UUID`, and the event key.
- Deduplicate scan jobs by workspace/repository/commit/scanner revision.
- Retain completed job IDs long enough to discard duplicate deliveries.
- If queue persistence fails, return 503.

**Code Insights layer:**

- Use a stable report ID.
- Use stable annotation external IDs.
- PUT report with the same ID to update.
- POST annotations with external IDs to upsert.
- Reconcile/delete stale annotations after new scans.

### 11.3. Out-of-Order Events

Two push events can be processed out of push order if the queue runs multiple workers.

Never write results for an older commit to the URL of a newer commit. Every job must carry its own SHA. An older commit's report can remain on the older commit; the current PR shows the report for the commit currently at the source branch tip.

If policy only requires results for the latest branch head, you can compare against the current branch head before scanning to mark stale jobs obsolete. If skipping a job, log the reason; never overwrite a job's SHA with a newer SHA.

## 12. Creating Code Insights Directly from Bitbucket Pipelines

When a scanner runs inside Pipelines, you can use the Reports API proxy so Bitbucket automatically injects the authorization header. Atlassian documentation specifies the proxy inside each pipeline at `localhost:29418`.

Step example:

Assume `security-scan.sh` writes `report.json` from scan results before calling the Reports API.

```yaml
image: atlassian/default-image:4

pipelines:
  default:
    - step:
        name: Scan and publish Code Insights
        script:
          - ./scripts/security-scan.sh
          - >
            curl --proxy 'http://localhost:29418'
            --request PUT
            "http://api.bitbucket.org/2.0/repositories/$BITBUCKET_REPO_OWNER/$BITBUCKET_REPO_SLUG/commit/$BITBUCKET_COMMIT/reports/org-sast"
            --header 'Content-Type: application/json'
            --data @report.json
```

Inside a pipeline, `BITBUCKET_COMMIT` is the commit running the pipeline. This approach is ideal when the report is produced by that commit's own pipeline.

If code runs inside a custom pipe in a Docker container, documented proxy URLs use `http://host.docker.internal:29418`.

Do not mix the two flows:

- External webhook receiver: uses the SHA in the webhook job and the integration's authentication credentials.
- Pipeline step: uses the step's `BITBUCKET_COMMIT` and the Reports API proxy.

If using a pipeline to scan a commit selected by a webhook, ensure the pipeline is triggered for that exact SHA; never assume branch HEAD at pipeline start time equals the original event commit.

## 13. Troubleshooting Webhooks and Code Insights

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Receiver returns 401 | Wrong HMAC, mismatched secret, or raw body parsed/formatted before verification | Check secret, header, and verify over raw bytes |
| Signature valid in one environment, fails in another | Encoding/whitespace or body parser mutated payload | Use original `Buffer`, UTF-8, and HMAC before JSON parsing |
| Webhook request log reports TIMEOUT | Receiver scans synchronously or queue persist is too slow | Only verify, durably enqueue, and return 202 quickly |
| Bitbucket re-sends same event | 5xx response or timeout | Deduplicate by request UUID and job ID |
| No webhook request logs | Trigger disabled, wrong URL, or payload too large | Enable history, verify trigger/URL, and check payload limit |
| `new` is `null` | Branch deleted | Skip scan job |
| `new.type` is `tag` | Tag push | Apply separate tag policy or ignore |
| Report attached to old commit | Used `old.target.hash` or wrong commit array element | Use `new.target.hash` |
| Report missing from PR | Commit not in source branch/PR or wrong repository path | Check source head SHA and repository containing the commit |
| Report PUT returns 401/403 | Credential lacks permissions or wrong auth scheme | Check token type, repository access, and scopes |
| Report PUT returns 400 | Missing payload field, invalid enum, or wrong data type | Check `title`/`details`/`report_type`, `data`, and `result` |
| Duplicate reports created | Randomly generated report ID | Use a stable scanner-specific report ID |
| Duplicate annotations | `external_id` changes on every scan | Use a stable fingerprint |
| Old annotations remain after code fix | Stale annotations not deleted | GET existing IDs and DELETE absent findings |
| Annotation does not attach to code line | Path/line mismatch with file at commit SHA | Use repository-relative path and 1-based line number from exact SHA |
| Only first 100 findings appear | Bulk POST exceeded limit | Chunk batches up to 100 |
| Report has too many annotations | Exceeded 1,000 annotations/report | Prioritize top findings and link to full results |
| Worker retries continuously | API 429/5xx or scanner failure | Use backoff, inspect response body, monitor failure queue |
| New report not updated after force push | Worker replaced SHA with branch HEAD or stale job collided | Preserve event SHA and bump scanner revision when rescanning |

### 13.1. Using Webhook Request Logs

In Bitbucket Cloud:

1. Open Repository settings → Webhooks.
2. Select the webhook under investigation.
3. Open View requests.
4. Turn on Enable history if not already enabled.
5. Inspect event, request time, and delivery status.
6. Open Request details to view request headers/body and response.
7. Correlate `X-Request-UUID` and `X-Attempt-Number` with receiver logs.

Request history records only deliveries occurring after history is enabled. If the endpoint returned no response, response details may be absent.

### 13.2. Resolving 401/403 from the Reports API

Check in order:

1. Is the token still valid/unexpired?
2. Does the Authorization scheme match the token type?
3. Does the token principal have access to the repository?
4. Does the credential hold the required repository scopes?
5. Are workspace/repo slugs in the URL accurate?
6. Does the commit SHA exist in that repository?
7. Are report ID/annotation paths properly URL-encoded?

Never fix 401/403 by granting workspace admin or using an uncontrolled personal account. Grant only the minimum permissions needed by the integration identity.

## 14. Case Study: SAST Report Attached to Wrong Commit After Multi-Commit Push

### 14.1. Simulated Scenario

The commerce team integrates a scanner into `payment-api`. A developer pushes 8 commits to `feature/retry-payment`.

The push payload contains:

- `old.target.hash = 1111...`
- `new.target.hash = a81f...`
- `commits[]` contains only 5 commits.
- `truncated = true`
- `forced = false`

An old worker selected `commits[0].hash` and uploaded the report to that SHA. The reviewer opens the PR and does not see the report on the source head.

### 14.2. Root Cause

- The worker mistook a commit in the `commits` array for the branch head.
- The worker ignored `truncated`.
- Code Insights Reports API attaches reports to the commit specified in the URL.
- The PR source head is `a81f...`, yet the report was created on a different SHA.

### 14.3. Remediation

1. Fix the parser to extract `change.new.target.hash`.
2. Deduplicate jobs by workspace/repository/commit/scanner revision.
3. Check out `a81f...` exactly.
4. Run the scanner on that commit.
5. PUT report ID `org-sast` at the URL for commit `a81f...`.
6. POST annotations in batches using stable external IDs.
7. GET reports for `a81f...` to verify.
8. Open the PR and confirm the report/annotations appear.
9. If all 8 commits need reporting, query the commits API via `change.links.commits.href` and paginate; never rely solely on the 5 entries in the webhook payload.

### 14.4. Completion Criteria

- Receiver verifies HMAC successfully.
- Webhook request log records HTTP 202 delivery.
- Queue holds only one job per commit/scanner revision.
- Scanner checks out `a81f...` accurately.
- Reports API PUT returns 200.
- Report ID is stable and attached to `a81f...`.
- Annotation IDs are non-duplicated.
- PR displays the report and findings on the right diff.
- Retried events do not create duplicate reports/annotations.

## 15. Practice Lab: Receiving Webhooks and Updating a Code Insights Report

### 15.1. Preparation

- A Bitbucket Cloud workspace and test repository.
- A branch `feature/code-insights-lab`.
- A PR from this branch into `main`.
- A test HTTPS endpoint.
- Node.js, Redis, and dependencies from section 5.
- Webhook secret and API credential stored in environment variables.
- A scanner stub returning two simulated findings.

Never use production secrets or production scan results in the lab.

### 15.2. Creating the Webhook

1. Create endpoint `/webhooks/bitbucket`.
2. Create a repository webhook with trigger Repository push.
3. Assign the secret.
4. Enable webhook history.
5. Push a new commit to `feature/code-insights-lab`.
6. Verify `X-Event-Key` is `repo:push`.
7. Verify `X-Hub-Signature` validates successfully.
8. Confirm the receiver returns 202.

### 15.3. Testing Commit Extraction

Use a payload fixture containing:

```json
{
  "repository": {
    "full_name": "commerce/payment-api"
  },
  "push": {
    "changes": [
      {
        "new": {
          "type": "branch",
          "name": "feature/code-insights-lab",
          "target": {
            "hash": "a81f3c9d7e6b5a4c3d2e1f001122334455667788"
          }
        },
        "forced": false,
        "commits": [],
        "truncated": false
      }
    ]
  }
}
```

Expected results:

- Workspace: `commerce`
- Repository: `payment-api`
- Branch: `feature/code-insights-lab`
- Commit SHA: `a81f3c9d7e6b5a4c3d2e1f001122334455667788`

Also test fixtures with `new: null` and `new.type: tag`; neither should enqueue a scan job in this lab.

### 15.4. Running the Scanner Stub

Produce two findings:

```json
[
  {
    "fingerprint": "sast-001",
    "ruleName": "SQL injection",
    "severity": "HIGH",
    "message": "Query uses untrusted input.",
    "description": "Use a parameterized query.",
    "path": "src/payment/query.ts",
    "line": 42
  },
  {
    "fingerprint": "sast-002",
    "ruleName": "Weak random",
    "severity": "LOW",
    "message": "A non-cryptographic random source is used.",
    "description": "Use a cryptographic random generator.",
    "path": "src/payment/token.ts",
    "line": 18
  }
]
```

The worker must check out the exact commit SHA from the queue, not check out a branch name and use the current HEAD.

### 15.5. Uploading Report and Annotations

1. PUT report ID `org-sast` for the commit SHA.
2. Send `report_type` `SECURITY`.
3. Send `result` `FAILED` because a `HIGH` finding exists.
4. Send at least one metric in the `data` array.
5. POST two annotations with external IDs `sast-001` and `sast-002`.
6. GET the report and annotations to verify.
7. Open the PR containing that commit and view Reports/Annotations.

### 15.6. Testing Idempotency

1. Re-send the same webhook payload and commit SHA.
2. Confirm the queue does not create a duplicate job within retention.
3. If intentionally re-running the scanner on the same commit, confirm PUT updates the existing report ID.
4. Confirm annotations with the same external IDs update instead of creating duplicates.
5. Remove one finding from scanner output, re-run, and confirm the stale annotation is DELETEd.

### 15.7. Testing Retries and Errors

- Send an invalid signature: receiver returns 401, creates no job.
- Send invalid JSON: receiver returns 400.
- Pause Redis: receiver returns 503.
- Simulate transient worker error: queue retries with backoff.
- Send branch deletion: creates no scan job.
- Send tag event: creates no scan job.
- Send push with `truncated = true`: head report still uses `new.target.hash`.
- Stall receiver too long: observe TIMEOUT/retry in webhook request logs.

### 15.8. Submission Deliverables

- Screenshot of webhook configuration (secret redacted).
- Request log showing event and HTTP status.
- Receiver log showing request UUID, hook UUID, event key, and commit SHA.
- Queue job record for the scanned commit.
- Scanner output JSON.
- Report GET response.
- Annotation GET response.
- Screenshot of Code Insights inside the PR.
- Idempotency/retry test results.
- Root cause write-up if errors occurred.

## 16. Production Operations Checklist

### Webhook receiver

- [ ] Valid HTTPS certificate.
- [ ] High-entropy webhook secret stored in a secret manager.
- [ ] HMAC verified over raw body.
- [ ] Signature comparison uses constant-time comparison.
- [ ] Repository/workspace allowlist enforced.
- [ ] Payload size and request rate limits configured.
- [ ] Durable queue and retry policy in place.
- [ ] Receiver returns 2xx quickly after persisting job.
- [ ] Idempotency keys and correlation IDs present.
- [ ] No tokens, secrets, or sensitive raw payloads logged.
- [ ] Dead-letter/failure monitoring configured.

### Commit selection

- [ ] Push events use `new.target.hash`.
- [ ] Branch deletions (`new = null`) are ignored.
- [ ] Tag events follow explicit tag policy.
- [ ] Force pushes use the new head SHA.
- [ ] No confusion with old SHA, branch name, or destination SHA.
- [ ] `truncated = true` handled properly if all commits are needed.
- [ ] Worker checks out the exact SHA from the job.

### Code Insights

- [ ] Report ID is unique and stable per scanner.
- [ ] Report URL contains exact workspace/repo/commit.
- [ ] Report type/result enums are valid.
- [ ] `data` array contains at most 10 metrics.
- [ ] Annotation external IDs are stable and unique.
- [ ] `path` is a repository-relative path at the exact commit.
- [ ] `line` number matches the file at that commit.
- [ ] Annotation uploads are batched in sizes up to 100.
- [ ] Total annotations do not exceed 1,000/report.
- [ ] Stale annotations are reconciled.
- [ ] API credential follows least privilege.
- [ ] GET verification and PR acceptance test completed.

## 17. Self-Check Questions

1. What is a webhook and how does it differ from API polling?
2. Which event key does a repository push webhook use?
3. What is `X-Event-Key` used for?
4. What information does `X-Hub-Signature` contain?
5. Why must HMAC be computed over the raw request body before parsing JSON?
6. Why use `timingSafeEqual` instead of normal string comparison?
7. What roles do `X-Hook-UUID`, `X-Request-UUID`, and `X-Attempt-Number` play?
8. What is the webhook payload size limit noted in current troubleshooting documentation?
9. How long does Bitbucket Cloud wait for a webhook receiver response before timing out?
10. When a receiver returns HTTP 5xx, how many times may Bitbucket retry?
11. Why should a receiver enqueue the job to a durable queue and return 202?
12. If Redis/queue fails to persist the job, what status code should the receiver return?
13. Which field holds the head commit after a push?
14. How does `old.target.hash` differ from `new.target.hash`?
15. Why shouldn't a branch name be used in the commit path of the Reports API?
16. When a branch is deleted, what value does `new` have?
17. What should happen when `new.type` is `tag`?
18. How does `forced = true` affect commit SHA selection?
19. At most how many commits can a webhook payload contain in `commits[]`?
20. What does `truncated = true` mean?
21. If creating a report only for the branch head, do you need to fetch all commits?
22. If reporting on every commit in a push, which API should be used?
23. Why do Code Insights reports attach to commits instead of branches?
24. When scanning a PR, should you pick the source commit or destination commit?
25. In which scenario should `merge_commit.hash` be used?
26. Why must a worker never replace an event's commit SHA with the current branch HEAD?
27. Which HTTP method creates/updates a report in the Reports API?
28. What uniqueness condition must `reportId` satisfy?
29. Why prefix the report ID with the scanner name?
30. Which fields are needed in a report payload?
31. What values are valid for `report_type`?
32. What values are valid for `result`?
33. At most how many metrics can report `data` contain?
34. Which unit does `DURATION` use?
35. What is an annotation and how can it attach to files/lines?
36. What values are valid for `annotation_type`?
37. What values are valid for `severity`?
38. Why must annotation `external_id` be stable?
39. At most how many annotations can a single report have?
40. At most how many annotations can a single bulk POST contain?
41. Why must stale annotations be deleted when findings disappear?
42. At what address does the Bitbucket Pipelines Reports API proxy run?
43. Why shouldn't API token and OAuth scopes be assumed identical?
44. How do you verify a report is attached to the right commit?
45. When should webhook request logs be inspected?
46. Why must duplicate webhook deliveries not produce duplicate scans/reports?
47. When should scanner revision be incremented to rescan the same commit?
48. How should a push event updating multiple refs be handled?
49. Which cases should skip creating a scan job?
50. What evidence should be saved in an acceptance report?

## 18. Official References

### Webhooks and event payloads

- [Manage webhooks — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/): creating repository webhooks, secrets, HTTPS, and HMAC signatures.
- [Event payloads — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/): headers, `repo:push`, `changes`, `new.target.hash`, `truncated`, and pull request source/destination commits.
- [Troubleshoot webhooks — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/): request history, payload size, 10-second timeout, and retries.
- [Bitbucket Cloud REST API — Webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/): managing webhook subscriptions via REST API.

### Code Insights and Reports API

- [Code Insights — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/): reports, annotations, metrics, authentication, and Pipelines proxy.
- [Bitbucket Cloud REST API — Reports](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/): create/update/list/delete reports and annotations.
- [Bitbucket Cloud REST API scopes](https://developer.atlassian.com/cloud/bitbucket/bitbucket-cloud-rest-api-scopes/): scopes by authentication method.
- [API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): repository, Pipelines, and token permissions.

### Pipelines and deployment

- [Git clone behavior in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/git-clone-behavior/): environment variables and pipeline clone behavior.
- [Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): YAML configuration and step options.
- [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): storing secrets and variables safely.

> **Key takeaway:** A push webhook provides the new branch head at `changes[].new.target.hash`; the Code Insights Reports API attaches reports to the commit SHA in the URL. Verify HMAC over the raw body, persist events to a durable queue, and respond quickly. Workers check out the exact SHA, use a stable report ID and stable annotation external IDs, chunk annotations in batches of up to 100, and enforce the 1,000 annotations/report cap. Always GET to verify the report and open the PR containing the commit to confirm the report/annotations appear in the right place.

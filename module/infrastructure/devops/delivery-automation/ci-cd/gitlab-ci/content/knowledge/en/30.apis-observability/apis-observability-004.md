# Webhooks for Pipeline or Job Events

When a pipeline finishes or a job transitions to a failed state, GitLab can send an HTTP notification to an external system. That system can update a dashboard, send alerts, create an incident, record DORA metrics, or kick off a downstream workflow. This mechanism lets systems receive events as soon as states change rather than continuously polling GitLab via the API.

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. This lesson belongs to the **APIs and Observability** chapter and focuses on two important webhook types: **Pipeline events** and **Job events**. Learners will know how to choose the right event type, read payloads, build a webhook receiver endpoint, verify signatures, handle duplicate or out-of-order events, and monitor delivery status.

## 1. Webhooks are outbound event notifications

A webhook is an HTTP callback. When a selected event occurs in GitLab, GitLab sends an HTTP POST containing a JSON payload to the configured URL.

Basic flow:

~~~mermaid
sequenceDiagram
  participant G as GitLab
  participant Q as Sidekiq / webhook worker
  participant R as Webhook receiver
  participant D as Event store / queue
  participant W as Processing worker

  G->>Q: Pipeline or job changes status
  Q->>R: HTTP POST + JSON + headers
  R->>R: Verify signature and timestamp
  R->>D: Store event by webhook-id
  R-->>Q: 200 OK
  D->>W: Enqueue event for processing
  W->>W: Update dashboard / send alert
~~~

A webhook is a mechanism to **push information from GitLab to a receiver**. It does not automatically run a new job inside a pipeline. If an external system needs to ask GitLab to create a pipeline, that is an inbound trigger or Pipelines API flow, which uses a different endpoint and authentication mechanism.

Common use cases:

- Send notifications when a pipeline on the default branch fails.
- Update a dashboard with per-job statuses.
- Create an incident when a production deploy job fails.
- Measure Runner queue wait times and execution durations.
- Sync build statuses to a release management system.
- Trigger post-deploy workflows in an external system.

## 2. Choosing Pipeline events or Job events?

GitLab provides two separate webhook types because pipelines and jobs represent two different status levels.

| Webhook type | Event header | When is it sent? | Best suited for |
| --- | --- | --- | --- |
| Pipeline events | `X-Gitlab-Event: Pipeline Hook` | Pipeline status changes | Tracking overall build/test/deploy outcomes |
| Job events | `X-Gitlab-Event: Job Hook` | A job's status changes | Tracking individual steps, Runners, retries, and durations |

Example pipeline with jobs:

~~~text
Pipeline #8124
  build_api       success
  unit_tests      success
  security_scan   failed
  package_image   skipped

Pipeline status: failed
~~~

If you only need to send a single alert when the entire pipeline fails, Pipeline events are usually enough. If a dashboard needs to know exactly which job failed, which stage is slow, or which job was retried, enable Job events.

You can enable both types on the same project webhook. In that case, a single run can generate multiple requests: job status changes and pipeline status changes. The receiver must handle them as independent events and not assume each pipeline generates only one webhook.

## 3. What does a Pipeline event contain?

A Pipeline event is sent when the pipeline status changes. The payload has `object_kind: "pipeline"` and an `object_attributes` section describing the pipeline.

Common fields:

| Field | Meaning |
| --- | --- |
| `object_attributes.id` | Pipeline ID |
| `object_attributes.iid` | Pipeline IID within the project |
| `object_attributes.status` | Pipeline status at the time of the event |
| `object_attributes.ref` | Branch or tag |
| `object_attributes.sha` | Commit SHA |
| `object_attributes.source` | Pipeline creation source, such as push, web, schedule, or merge request |
| `object_attributes.duration` | Pipeline execution duration, if available |
| `object_attributes.queued_duration` | Pipeline queue duration, if available |
| `object_attributes.created_at` | Creation timestamp |
| `object_attributes.finished_at` | Completion timestamp, if finished |
| `object_attributes.url` | URL to open the pipeline |
| `project.path_with_namespace` | Project identifier |

Abbreviated illustrative payload:

~~~json
{
  "object_kind": "pipeline",
  "object_attributes": {
    "id": 8124,
    "iid": 42,
    "ref": "main",
    "sha": "8a7f2c1d...",
    "source": "push",
    "status": "failed",
    "duration": 184,
    "queued_duration": 12,
    "url": "https://gitlab.example.com/team/api/-/pipelines/8124"
  },
  "project": {
    "id": 120,
    "path_with_namespace": "team/api"
  }
}
~~~

The actual payload includes additional information about the user, commit, merge request, stages, and builds. Do not depend on every optional field always being present; some fields may be absent or null depending on the pipeline type and status.

Pipeline payloads may include a `variables` array with variable names and values. Therefore, a webhook receiver must be treated as receiving potentially sensitive data: restrict access, do not log the full body, and store only the fields actually needed. Do not assume all sensitive variables are masked the way GitLab masks them in job logs.

### Tracking parent and child pipelines

Pipeline events can provide parent-child pipeline relationships:

- `object_attributes.root_pipeline_id`: ID of the root pipeline in the pipeline tree; for a non-child pipeline, this is the pipeline's own ID.
- `source_pipeline`: information about the source pipeline that created the child pipeline, if applicable.
- `bridges`: list of trigger jobs in the pipeline; each entry has `bridge: true`.

These relational fields are useful when a dashboard needs to roll up the status of multiple child pipelines into a single overall run. Use `root_pipeline_id` and bridge metadata for correlation rather than relying only on pipeline names.

## 4. What does a Job event contain?

A Job event is sent when a job's status changes. The payload has `object_kind: "build"` and includes job, pipeline, commit, project, user, and Runner details.

Common fields:

| Field | Meaning |
| --- | --- |
| `build_id` | Job ID |
| `build_name` | Job name |
| `build_stage` | Job stage |
| `build_status` | Job status at the time of the event |
| `build_status_changed_at` | Timestamp when status changed |
| `build_status_changed_at_iso` | Timestamp in ISO 8601 format |
| `build_created_at` | Job creation timestamp |
| `build_started_at` | Job start timestamp |
| `build_finished_at` | Job completion timestamp |
| `build_duration` | Execution duration |
| `build_queued_duration` | Wait time before Runner execution |
| `retries_count` | Number of times the job has been retried |
| `pipeline_id` | Pipeline containing the job |
| `sha` | Commit SHA |
| `runner` | Details of the Runner executing the job, if available |
| `project_id` | Project ID |

Abbreviated illustrative payload:

~~~json
{
  "object_kind": "build",
  "build_id": 44120,
  "build_name": "unit_tests",
  "build_stage": "test",
  "build_status": "failed",
  "build_status_changed_at_iso": "2026-12-01T08:42:10Z",
  "build_duration": 47.3,
  "build_queued_duration": 8.6,
  "retries_count": 0,
  "pipeline_id": 8124,
  "sha": "8a7f2c1d...",
  "project_id": 120,
  "runner": {
    "id": 3001,
    "description": "linux-docker-runner",
    "tags": ["linux", "docker"]
  }
}
~~~

Some fields may be null when a job has not yet started or finished. For instance, an event emitted when a job is first created may not yet have `build_started_at`, `build_finished_at`, and `build_duration`.

**Important note:** the `commit.id` field in a Job event payload is the pipeline ID, not the commit SHA. Use `sha` or `commit.sha` to identify the commit; use `pipeline_id` to link the pipeline and job.

Job events do not include trigger jobs. To track trigger jobs in a pipeline, check the `bridges` section of a Pipeline event.

## 5. When should each event type be enabled?

Choose events based on the questions the receiving system needs to answer.

| Requirement | Appropriate event | Key data |
| --- | --- | --- |
| Report pipeline completion success/failure | Pipeline | Pipeline ID, status, ref, SHA |
| Report failed test or deploy job immediately when it happens | Job | Job ID, job name, stage, status |
| Calculate Runner wait time per job | Job | `build_queued_duration` |
| Calculate execution duration per job | Job | `build_duration` |
| Count job retry attempts | Job | `retries_count` |
| Calculate pipeline success rate by branch | Pipeline | status, ref, source |
| Track parent-child pipelines | Pipeline | root pipeline ID, bridges, source pipeline |
| Update overall deployment status | Pipeline or Deployment | Pipeline status or deployment lifecycle |

If the receiver only needs the final pipeline result, avoid enabling Job events for every job because request volume will be much higher. Conversely, if you need to find a bottleneck in a specific job, Pipeline events do not provide enough detail.

## 6. Project webhooks, group webhooks, and system hooks

GitLab offers multiple webhook scopes:

| Type | Scope | Configuration permissions | When appropriate |
| --- | --- | --- | --- |
| Project webhook | Single project | Maintainer or Owner | Monitoring one repository or service |
| Group webhook | Projects in a group and subgroups | Group Owner | Monitoring multiple services in the same group |
| System hook | Entire GitLab instance | GitLab administrator | Instance-level integrations, such as project or user administration |

Project and group webhooks support Pipeline events and Job events. Group webhooks can deliver events for projects inside the group and subgroups. If similar webhooks are configured at both project and group levels, a single event in that project can trigger both webhooks.

Group webhooks may depend on GitLab tier. System hooks are instance-administration scope and are not the typical choice for an application that only needs to monitor pipelines for a project.

## 7. Creating a project webhook in the GitLab UI

To create a webhook for tracking pipelines and jobs:

1. Open the project in GitLab.
2. Select **Settings > Webhooks**.
3. Select **Add new webhook**.
4. Enter the receiver's HTTPS URL, for example `https://events.example.net/gitlab`.
5. Set a name and description so administrators recognize its purpose.
6. Create or enter a signing token.
7. Under Trigger, enable **Pipeline events** and/or **Job events**.
8. Keep **Enable SSL verification** enabled.
9. Select **Add webhook**.
10. Use Test to send a test event if the event type is supported.

Project webhooks require Maintainer or Owner permissions. Group webhooks require Owner permissions.

Do not place tokens in the URL if you can use a signing token. URLs often appear in configurations, logs, or proxy systems; tokens in URLs are much more likely to be logged.

### Branch filtering for push events does not replace filtering pipeline/job events

GitLab supports branch filtering for Push events using wildcards or regex. That mechanism applies to Push events; do not assume it also filters Pipeline events or Job events.

If the receiver only wants to process pipelines on `main`, receive the Pipeline event and check `object_attributes.ref` in the payload. Similarly, check `build_name`, `build_stage`, `project_id`, or `pipeline_id` in Job events to filter at the receiver.

## 8. Creating a webhook with the Project Webhooks API

Webhooks can be created via the REST API. Endpoint:

~~~text
POST /projects/:id/hooks
~~~

Attributes relevant to this lesson:

- `url`: receiver URL.
- `pipeline_events`: enable Pipeline events.
- `job_events`: enable Job events.
- `enable_ssl_verification`: verify TLS certificates.
- `signing_token`: key used to compute HMAC signatures.
- `name`, `description`: webhook descriptive metadata.

Example JSON request body:

~~~json
{
  "url": "https://events.example.net/gitlab",
  "name": "Pipeline and job notifications",
  "description": "Send CI pipeline and job status changes to the event service",
  "pipeline_events": true,
  "job_events": true,
  "enable_ssl_verification": true,
  "signing_token": "<SIGNING_TOKEN>"
}
~~~

Send the request using an access token with appropriate permissions:

~~~bash
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  --header "Content-Type: application/json" \
  --data @webhook.json \
  "$CI_API_V4_URL/projects/$PROJECT_ID/hooks"
~~~

The `webhook.json` file is a local configuration example; do not commit the signing token to a repository or print the file contents to logs. The API does not return the signing token in its response. Store the token in a secret manager immediately upon creation.

You can use a URL-encoded project path instead of the ID. The Project Webhooks API requires administrator permissions or Maintainer/Owner role on the project.

## 9. Signing tokens and verifying the sender

A public receiver must not trust every POST request simply because its payload looks like GitLab's format. Anyone could send forged JSON to create incidents, update dashboards, or trigger unwanted actions.

GitLab supports two mechanisms:

| Mechanism | Header | Characteristics |
| --- | --- | --- |
| Legacy secret token | `X-Gitlab-Token` | Plaintext token value in header |
| Signing token | `webhook-signature` | HMAC-SHA256 over a message containing ID, timestamp, and raw body |

For new webhooks, prefer signing tokens. Secret tokens remain supported for legacy compatibility, but they do not verify payload integrity the way HMAC does.

When a signing token is configured, GitLab also sends:

- `webhook-id`: unique event ID; remains constant across retries.
- `webhook-timestamp`: Unix timestamp when the request was generated.
- `webhook-signature`: HMAC-SHA256 signature in the format `v1,{base64_signature}`.

GitLab computes the signature over the string:

~~~text
{webhook-id}.{webhook-timestamp}.{raw_request_body}
~~~

The signing token has the format `whsec_<base64>`, where the Base64 portion encodes a 32-byte key. The receiver must verify the signature against the exact raw body received, before parsing JSON or modifying the content.

## 10. Verifying HMAC-SHA256 in Python

Example verification function following GitLab's signing token format:

~~~python
import base64
import binascii
import hashlib
import hmac
import time


def verify_gitlab_signature(
    signing_token: str,
    message_id: str,
    timestamp: str,
    raw_body: bytes,
    signature_header: str,
    max_age_seconds: int = 300,
) -> bool:
    if not message_id or not timestamp or not signature_header:
        return False

    try:
        event_time = int(timestamp)
    except ValueError:
        return False

    if abs(int(time.time()) - event_time) > max_age_seconds:
        return False

    if not signing_token.startswith("whsec_"):
        return False

    try:
        key = base64.b64decode(
            signing_token.removeprefix("whsec_"),
            validate=True,
        )
    except (ValueError, binascii.Error):
        return False

    if len(key) != 32:
        return False

    signed_message = (
        message_id.encode("utf-8")
        + b"."
        + timestamp.encode("utf-8")
        + b"."
        + raw_body
    )

    digest = hmac.new(key, signed_message, hashlib.sha256).digest()
    expected = "v1," + base64.b64encode(digest).decode("ascii")

    # Header may contain multiple space-separated signatures.
    received_signatures = signature_header.split()

    return any(
        hmac.compare_digest(expected, received)
        for received in received_signatures
    )
~~~

Key steps:

1. Read `webhook-id`, `webhook-timestamp`, and `webhook-signature`.
2. Check whether the timestamp falls within the acceptable time window.
3. Strip the `whsec_` prefix and Base64-decode the signing key.
4. Construct the message from ID, timestamp, and raw body.
5. Compute HMAC-SHA256 and Base64-encode the digest.
6. Compare signatures using constant-time comparison.

Do not parse and re-serialize JSON before verification. Changing whitespace, field ordering, or escaping changes the raw body so the signature will no longer match.

This example demonstrates signature verification. Production applications also need token rotation management, body size limits, content-type validation, safe logging, and controlled event persistence.

## 11. Handling webhooks quickly and asynchronously

The receiver should not run the entire business workflow while GitLab waits for an HTTP response. For instance, when a pipeline fails, the receiver might need to send emails, create an incident, call multiple APIs, and update a dashboard. Running all of that before responding easily causes timeouts.

Recommended pattern:

1. Receive the request.
2. Verify the signature and timestamp.
3. Check whether the event ID has already been processed.
4. Persist the event to a durable database or message queue.
5. Return HTTP 200 or 201 quickly.
6. A background worker processes the event afterward.

~~~mermaid
flowchart TD
  A["POST webhook"] --> B["Limit body + verify HMAC"]
  B -->|Invalid| C["401 / reject"]
  B -->|Valid| D["Check webhook-id"]
  D -->|Already exists| E["200 OK, ignore duplicate"]
  D -->|New| F["Persist event durably"]
  F --> G["Enqueue"]
  G --> H["200 OK"]
  G --> I["Worker processes"]
  I --> J["Dashboard / alert / incident"]
~~~

Return 2xx only after the event is persisted safely enough for a worker to process it. If you hold the request only in RAM and return 200, a process crash can lose the event after GitLab already marked delivery as successful.

Do not return HTTP 500 for a valid event just because a downstream system is temporarily unavailable. Once the event is received and persisted, you can return 200 and retry internal processing via the queue.

## 12. Handling duplicate events with webhook-id

A webhook may be delivered again if GitLab does not receive a successful response, the receiver times out, or an operator chooses to resend it. Therefore, the receiver must be idempotent.

GitLab sends the `webhook-id` header; this value remains consistent across retries of the same event. The legacy `Idempotency-Key` header is also sent for compatibility with the same value. Prefer `webhook-id`.

Example table for storing events:

~~~sql
CREATE TABLE received_webhooks (
  webhook_id TEXT PRIMARY KEY,
  event_type TEXT NOT NULL,
  project_id BIGINT,
  received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  payload JSONB NOT NULL,
  processing_status TEXT NOT NULL DEFAULT 'queued'
);
~~~

When receiving a request:

- Attempt to insert `webhook_id` into the table.
- If the insert succeeds, enqueue the event for processing.
- If a unique key constraint violation occurs, the event was already received; return 200 and do not trigger side effects a second time.
- If the database could not save the event, return an appropriate error so GitLab can retry.

Use an insert-if-absent operation or transaction so two concurrent duplicate requests cannot both pass the check. Do not rely on a `SELECT` followed by an `INSERT`, as two parallel requests can both observe that the event does not yet exist.

## 13. Job events can arrive out of order

The receiver should not assume every Job event always arrives in exact state-transition order.

Under high load or when certain webhook processing mechanisms are active, a later state's event can arrive before an earlier state's event. For example, a receiver might receive `success` first and an older `running` event afterward.

`build_status` describes the job's status **at the time the event was generated**, not necessarily its current status when the receiver processes the request.

The `build_status_changed_at` and `build_status_changed_at_iso` fields were added in GitLab 19.7 to represent when the status changed. When available, use them to order events chronologically rather than relying on request arrival time at the receiver.

On older GitLab versions or payloads lacking status-change timestamps:

- Use `webhook-id` for deduplication, not for inferring order.
- When you need the current status, call the Jobs API to fetch the latest job state.
- Do not let an older event overwrite a newer stored status.
- Record both the event timestamp and the receiver's arrival timestamp.

Example update rule:

~~~text
If event_time > stored_status_changed_at:
    update job status
Else:
    store event for audit without overwriting the newer status
~~~

If timestamps are missing or incomparable, query the current job status via the API rather than guessing.

## 14. Correlating jobs with pipelines and projects

A CI/CD dashboard typically needs to group multiple Job events under a pipeline.

Use these keys:

- `project_id`: identifies the project.
- `pipeline_id`: identifies the pipeline.
- `build_id`: identifies the job instance.
- `sha`: identifies the commit.
- `build_name` and `build_stage`: identify the work item.
- `retries_count`: distinguishes the initial run from retry attempts.

Do not use the job name alone as a key because the same job name can appear across multiple pipelines, branches, or projects. Retried jobs have different IDs; store history per instance to analyze retries.

A simple data model:

~~~text
Project
  project_id
    └── Pipeline
          pipeline_id
          sha
          ref
          status
          └── Job attempts
                build_id
                build_name
                build_stage
                retries_count
                status
                queued_duration
                duration
~~~

Pipeline events update overall pipeline status. Job events update individual job attempts. Both event types can arrive independently and not necessarily together.

## 15. Minimal FastAPI receiver example

The following code illustrates endpoint structure: verify signature on raw body, deduplicate events, store in an inbox, and return 200. `store_if_new_and_enqueue` represents a durable database/queue operation in the application.

~~~python
import json
import os

from fastapi import FastAPI, Header, HTTPException, Request, Response

app = FastAPI()
SIGNING_TOKEN = os.environ["GITLAB_WEBHOOK_SIGNING_TOKEN"]


async def store_if_new_and_enqueue(event_id: str, event_type: str, payload: dict):
    """
    Implement with a transaction:
    - INSERT into inbox with UNIQUE(event_id).
    - If newly inserted, write to outbox/queue in the same transaction.
    - If event_id already exists, do not enqueue a second time.
    """
    raise NotImplementedError


@app.post("/gitlab/webhook")
async def receive_gitlab_webhook(
    request: Request,
    webhook_id: str | None = Header(default=None, alias="webhook-id"),
    webhook_timestamp: str | None = Header(default=None, alias="webhook-timestamp"),
    webhook_signature: str | None = Header(default=None, alias="webhook-signature"),
    gitlab_event: str | None = Header(default=None, alias="X-Gitlab-Event"),
):
    raw_body = await request.body()

    valid = verify_gitlab_signature(
        SIGNING_TOKEN,
        webhook_id or "",
        webhook_timestamp or "",
        raw_body,
        webhook_signature or "",
    )
    if not valid:
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    await store_if_new_and_enqueue(
        event_id=webhook_id,
        event_type=gitlab_event or "unknown",
        payload=payload,
    )

    return Response(status_code=200)
~~~

This is an illustrative skeleton; production deployments require real database/queue implementations, timestamp validation, body size limits, storage error handling, and queue monitoring. Do not replace `store_if_new_and_enqueue` with an in-memory set if the receiver runs multiple instances or can restart.

## 16. Distinguishing webhook notifications from pipeline triggers

Two integration directions are commonly confused:

| Flow | Request direction | Purpose | Mechanism |
| --- | --- | --- | --- |
| GitLab webhook | GitLab → external system | Notify pipeline/job events | Project/group webhook URL |
| Pipeline trigger | External system → GitLab | Create a new pipeline | Trigger token or API |
| Pipelines API | External system → GitLab | Create and manage pipelines | API token and REST API |

For example, when a pipeline fails, GitLab sends a Pipeline event to an incident service. The incident service can open a ticket. If the pipeline needs to be rerun later, the incident service calls the Pipelines API or trigger endpoint using separate credentials. A webhook does not automatically act as a pipeline trigger.

Do not use a webhook receiver URL as a pipeline trigger URL. The two endpoints have different directions, permissions, and purposes.

## 17. Observing webhook delivery history in GitLab

GitLab provides a **Recent events** section on the webhook configuration page.

To view it:

1. Open the project.
2. Select **Settings > Webhooks**.
3. Select **Edit** on the webhook.
4. Locate the **Recent events** section.
5. Select **View details** to inspect the request and response.

Recent events in the UI displays requests from the past two days, including:

- HTTP status code.
- Sent event type.
- Request elapsed duration.
- Timestamp when the request was sent.
- Request headers and body.
- Receiver response headers and body.

You can select **Resend Request** to resend the same payload and the same `Idempotency-Key`. If the webhook URL has changed, resending may be unavailable.

Do not conclude a receiver is working just because a webhook is configured. Verify with a test event, a 2xx response, and receiver processing logs.

## 18. Inspecting and resending webhooks via the API

The Project Webhooks API supports viewing event history and resending a specific event.

List webhook events from the past seven days:

~~~text
GET /projects/:id/hooks/:hook_id/events
~~~

You can filter by response status such as `200`, `500`, or categories `successful`, `client_failure`, `server_failure`.

Resend an event:

~~~text
POST /projects/:id/hooks/:hook_id/events/:hook_event_id/resend
~~~

Example:

~~~bash
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$CI_API_V4_URL/projects/$PROJECT_ID/hooks/$HOOK_ID/events/$EVENT_ID/resend"
~~~

The resend endpoint reuses the stored event payload and the same idempotency key. Thus, the receiver must still handle deliveries idempotently. Resending does not mean a new event is generated or assigned a new ID.

The resend API has its own request limits; avoid creating an automated loop that continuously resends before fixing the receiver.

## 19. Auto-disable and webhook limits

An unstable webhook may be automatically disabled by GitLab if the auto-disable feature is enabled on the instance.

According to current GitLab documentation:

- Four consecutive failures can cause a webhook to be temporarily disabled.
- The initial backoff pause is one minute and can increase up to 24 hours on subsequent failures.
- Forty consecutive failures can cause a webhook to be permanently disabled.
- A permanently disabled webhook does not automatically re-enable.

A delivery is considered failed when the receiver returns HTTP 4xx/5xx, times out connecting, or encounters another HTTP error. Exact features and behavior can depend on GitLab version and instance settings.

To recover, fix the root cause and send a Test webhook. If the test request returns 2xx, GitLab can re-enable the disabled webhook.

GitLab.com also enforces limits on webhook count, calls per minute, and timeouts. If a project has many jobs changing states, Job events can generate substantial traffic. Enable only the event types you actually need and respond quickly at the receiver.

## 20. Designing a secure receiver

A webhook receiver can become an entry point for triggering automated actions. Protect authenticity, data integrity, and execution permissions.

Principles:

- Use HTTPS and keep TLS verification enabled in GitLab.
- Prefer HMAC-SHA256 signing tokens for new webhooks.
- Verify the signature against the raw body before parsing JSON.
- Validate the timestamp to mitigate replay attacks.
- Use constant-time comparison when checking signatures.
- Use `webhook-id` to deduplicate events.
- Enforce request body size limits and rate limits.
- Never write signing tokens, secret tokens, or sensitive headers to logs.
- Treat pipeline payloads as potentially containing variable values; store and log only explicitly allowlisted fields.
- Allow only selected events to drive their corresponding features.
- Do not trust a payload simply because it contains a project name or status resembling GitLab.
- If an event triggers a deployment or privileged operation, re-verify the pipeline/job status via the GitLab API and enforce a project/ref/environment allowlist.

If the receiver must support older GitLab versions that only have secret tokens, compare the `X-Gitlab-Token` header using constant-time comparison and plan to migrate to signing tokens once supported. Secret tokens do not protect payload integrity like HMAC.

## 21. Troubleshooting pipeline/job webhooks

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| Not receiving Pipeline events | `pipeline_events` not enabled, wrong URL, or webhook disabled | Check Settings > Webhooks, Test, and Recent events |
| Not receiving Job events | `job_events` not enabled; waiting for a trigger job | Job events exclude trigger jobs; check Pipeline events and `bridges` |
| Receiver returns 401 | Wrong signing token, body parsed/re-serialized before verification, or timestamp too old | Verify raw body, headers, and key; check system clock |
| Valid signature but event processed twice | Receiver does not deduplicate or ID storage is non-atomic | Use a unique constraint on `webhook-id` |
| `success` job overwritten with `running` | Events arrived out of order | Use `build_status_changed_at_iso` or query the Jobs API |
| Commit SHA not found | Mistakenly used `commit.id` | Use `sha` or `commit.sha`; `commit.id` is the pipeline ID in Job events |
| GitLab shows 500 or timeout | Receiver takes too long or dependency is unavailable | Persist event to a queue, return 2xx quickly, and process in background |
| Webhook temporarily disabled | Four consecutive failures with auto-disable enabled | Fix the receiver, then send a Test event to re-enable |
| Webhook permanently disabled | Reached consecutive failure threshold | Inspect Recent events, fix endpoint, and re-enable with admin permissions |
| Old events missing in UI | Recent events retains only two days | Use the Project Webhooks API to view events from the past seven days |
| Cannot resend | Webhook URL changed or event is outside retention | Check webhook/event ID and endpoint configuration |
| Pipeline event lacks job details | Pipeline events reflect pipeline-level data only | Also enable Job events or call the Jobs API |

## 22. Hands-on exercise: alerting when a deploy job fails

Goal: create a webhook receiving Job events and send an alert when a deploy job in the project fails.

### Step 1: Create the receiver

Create an HTTPS endpoint, for example:

~~~text
POST https://events.example.net/gitlab
~~~

The receiver must:

- Verify the signing token.
- Parse JSON after verification.
- Deduplicate using `webhook-id`.
- Persist the event durably.
- Return 200 quickly.

### Step 2: Configure the GitLab webhook

In **Settings > Webhooks**:

- URL: receiver endpoint.
- Signing token: securely stored token.
- Enable **Job events**.
- Keep SSL verification enabled.
- Test the event if supported by the UI.

### Step 3: Filter failed deploy jobs

Worker logic:

~~~python
def handle_job_event(payload: dict) -> None:
    if payload.get("object_kind") != "build":
        return

    if payload.get("build_status") != "failed":
        return

    job_name = payload.get("build_name", "")
    stage = payload.get("build_stage", "")

    if stage != "deploy" and not job_name.startswith("deploy_"):
        return

    project = payload.get("project_name", "unknown-project")
    pipeline_id = payload.get("pipeline_id")
    job_id = payload.get("build_id")
    ref = payload.get("ref")
    sha = payload.get("sha")

    send_alert(
        title=f"Deployment job failed: {project}/{job_name}",
        details={
            "pipeline_id": pipeline_id,
            "job_id": job_id,
            "ref": ref,
            "sha": sha,
        },
    )
~~~

In a real application, `send_alert` is an adapter to chat, email, or an incident system. Never place the alerting system's token in the payload or logs.

### Step 4: Testing

- Run a pipeline with a succeeding deploy job.
- Run a test pipeline that intentionally causes the deploy job to fail safely.
- Verify the receiver gets `X-Gitlab-Event: Job Hook`.
- Verify `build_status=failed`.
- Confirm the event is persisted once.
- Resend the event from Recent events and verify no duplicate alert is created.
- Verify retry events have the expected `retries_count`.

### Step 5: Extend to Pipeline events

Enable Pipeline events so the dashboard updates overall status. When a pipeline transitions to `failed`, the dashboard marks the pipeline failed; Job events identify the exact failing job.

Do not create two identical alerts for the same incident once correlation logic between `pipeline_id` and `build_id` is in place.

## 23. Checklist for deploying pipeline/job webhooks

- [ ] Select the right event: Pipeline, Job, or both.
- [ ] Choose project webhook or group webhook according to observation scope.
- [ ] Receiver uses HTTPS and a valid certificate.
- [ ] Signing token is generated and stored securely.
- [ ] Verify HMAC on the raw body before parsing JSON.
- [ ] Validate timestamp and prevent replay.
- [ ] Use `webhook-id` for idempotent handling.
- [ ] Receiver persists events durably before returning 2xx.
- [ ] Process business logic asynchronously via a queue/worker.
- [ ] Do not assume webhooks arrive in order.
- [ ] Use job status timestamps or the Jobs API to determine the latest status.
- [ ] Use `pipeline_id`, `build_id`, and commit SHA properly.
- [ ] Do not confuse `commit.id` in Job events with commit SHA.
- [ ] Maintain dashboards tracking HTTP status, elapsed time, and queue backlog.
- [ ] Inspect Recent events and API event history.
- [ ] Test webhooks before enabling in production.
- [ ] Have a recovery procedure for auto-disabled webhooks.
- [ ] Enable only necessary events to control traffic.
- [ ] Never write tokens, secrets, or sensitive payloads to logs.
- [ ] For deploy/production actions, re-verify status via the GitLab API and enforce dedicated policies.

## 24. References

- [GitLab Webhooks](https://docs.gitlab.com/user/project/integrations/webhooks/) — creating webhooks, signing tokens, delivery headers, request history, receiver requirements, and auto-disable.
- [GitLab Webhook Events](https://docs.gitlab.com/user/project/integrations/webhook_events/) — payloads and semantics of Pipeline events, Job events, Deployment events, and other event types.
- [Project Webhooks API](https://docs.gitlab.com/api/project_webhooks/) — creating, listing, testing, resending, and managing project webhooks.
- [Group Webhooks API](https://docs.gitlab.com/api/group_webhooks/) — configuring webhooks at group scope.
- [Troubleshooting Webhooks](https://docs.gitlab.com/user/project/integrations/webhooks_troubleshooting/) — diagnosing endpoints, SSL, rate limits, and untriggered webhooks.

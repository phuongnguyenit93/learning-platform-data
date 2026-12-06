# Alerting on Production Pipeline Failures Through Approved Workflows

When a production-related pipeline fails, the operations team needs alerts with enough context to assess impact and begin incident response according to on-call procedures. Alerts must distinguish failures in build/test steps from failures during the actual production deployment, avoiding misclassified severity or duplicate incidents for a single outage.

In the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, learners practice designing pipelines with `.gitlab-ci.yml` from jobs, stages, rules, and Runners to building, testing, packaging, and deploying, while managing artifacts, cache, secrets, merge requests, and release environments. The APIs and observability section helps pipelines emit reliable events so operational systems can ingest, classify, record, and alert through channels approved by the organization.

This lesson uses GitLab webhooks as the primary event emission mechanism, the GitLab API for enrichment when needed, and approved alerting/incident systems to route notifications to the right on-call responder. Never send alerts directly to personal channels or create ad-hoc integrations outside the organization's governance processes.

## 1. Distinguishing pipeline failures from production deployment failures

A pipeline can fail before deployment even begins. For example:

- Unit tests fail in the `test` stage.
- Build fails to produce an image or artifact.
- Security scanning blocks the release.
- The production deploy job is not picked up by a Runner.
- The deploy job runs, but the environment update command fails.
- The deploy command succeeds, yet post-deploy health checks fail.

These scenarios do not carry the same operational meaning. If the goal is to alert when a production deployment fails, Deployment events are the more accurate source. If the goal is to alert whenever any pipeline classified as a production pipeline enters `failed` state, use Pipeline events and explicitly define the classification policy.

| Requirement | Event to use | Primary filter condition |
| --- | --- | --- |
| Alert on failed production deployment | Deployment Hook | `status == failed` and `environment_tier == production` |
| Alert on production pipeline failure at any stage | Pipeline Hook | `object_attributes.status == failed` and pipeline matches production scope by policy |
| Alert when a specific job fails | Job Hook | `build_status == failed` with job/project/ref in defined scope |
| Track deployment start, success, cancellation, or pending approval | Deployment Hook | `status` per tracked state |

GitLab emits Pipeline events when pipeline status changes. Deployment events are emitted when a deployment starts, succeeds, fails, is canceled, or is blocked awaiting action. Deployment payloads include `environment` and `environment_tier`, allowing direct identification of production.

## 2. Explicitly marking the production environment in `.gitlab-ci.yml`

Do not identify production solely by looking for `main`, `master`, or `release` in branch names. A project may deploy to production from tags, release branches, or manually triggered pipelines. Conversely, the default branch might deploy only to staging.

Declare the environment and deployment tier in the deploy job:

~~~yaml
deploy-production:
  stage: deploy
  script:
    - ./ci/deploy.sh production "$CI_COMMIT_SHA"
    - ./ci/wait-for-health.sh https://app.example.com "$CI_COMMIT_SHA"
  environment:
    name: production
    deployment_tier: production
    url: https://app.example.com
  resource_group: production
  interruptible: false
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
~~~

`environment.deployment_tier: production` attaches the environment tier to deployment records and webhooks. Environment name, tier, and URL should follow project conventions. If tier is not explicitly declared, GitLab may infer a tier from the environment name by default rules; explicit configuration keeps alert receivers from relying on arbitrary naming.

`resource_group: production` serializes jobs deploying concurrently to that environment. `interruptible: false` prevents auto-cancellation of redundant pipelines under `interruptible` policies once the deploy job has started; it does not prevent manual cancellation or Runner failures. `when: manual` illustrates requiring manual execution; adapt this to your organization's release process and protected environment rules.

## 3. Choosing the right webhook

In GitLab, a webhook is an HTTP POST sent when a selected event occurs. Project webhooks can be configured under Settings > Webhooks. Creating a project webhook requires Maintainer or Owner permissions.

For production alerting, you can choose:

- **Deployment events:** preferred choice for alerting on failed production deployments.
- **Pipeline events:** used when you need to know the overall pipeline failed, even before reaching deploy.
- **Job events:** used when tracking per-job status or monitoring a specific critical job.

If an organization-approved incident management system or alert gateway already exists, point the webhook to the endpoint managed by that system. The endpoint should have valid TLS, active monitoring, and an operational owner.

Configuration steps:

1. Open the project in GitLab.
2. Select Settings > Webhooks.
3. Enter the approved event receiver endpoint URL.
4. Provide a name and description so operators know the webhook serves production alerting.
5. Configure a signing token and store it in the endpoint's secret manager.
6. Select Deployment events; also select Pipeline or Job events if required by specific use cases.
7. Keep SSL verification enabled.
8. Send a test event in a test environment and verify the receiver checks signatures, filters events, persists events, and raises alerts per policy.

Never use webhook tests to send production data to unapproved endpoints. Never disable TLS verification to make a connection work; fix the certificate, trust chain, or endpoint configuration.

## 4. Filtering failed production deployments

Deployment Hooks carry the header `X-Gitlab-Event: Deployment Hook`. Key payload fields include:

- `status`: new deployment status.
- `deployment_id`: deployment identifier.
- `deployable_id` and `deployable_url`: the job that executed the deployment, if created by a CI job.
- `environment`, `environment_tier`, `environment_slug`.
- `environment_external_url`.
- `project.id`, `project.path_with_namespace`, `project.web_url`.
- `short_sha`, `commit_url`, `commit_title`.
- `status_changed_at`.

Abbreviated example payload:

~~~json
{
  "object_kind": "deployment",
  "status": "failed",
  "status_changed_at": "2026-12-01T10:15:00.000Z",
  "deployment_id": 150,
  "deployable_id": 796,
  "deployable_url": "https://gitlab.example.com/group/app/-/jobs/796",
  "environment": "production",
  "environment_tier": "production",
  "environment_slug": "production",
  "environment_external_url": "https://app.example.com",
  "project": {
    "id": 30,
    "path_with_namespace": "group/app",
    "web_url": "https://gitlab.example.com/group/app"
  },
  "short_sha": "279484c0",
  "commit_url": "https://gitlab.example.com/group/app/-/commit/279484c0"
}
~~~

This example is abbreviated with sample values. An alert creation rule can be written as:

~~~text
IF X-Gitlab-Event == "Deployment Hook"
AND object_kind == "deployment"
AND status == "failed"
AND environment_tier == "production"
THEN create_or_update_production_incident
~~~

If `environment_tier` is absent in your GitLab version's payload, apply an environment-name mapping policy that is governed and tested. Do not treat an environment as production simply because its name contains `prod` without an explicit convention.

Alert only on the terminal `failed` status by default. `running`, `success`, `canceled`, and `blocked` carry different meanings. If the organization wants alerts for canceled deployments or deployments blocked awaiting approval, create separate rules with appropriate severity and messaging.

## 5. Distinguishing deployment failures from pipeline failures

Pipeline Hooks carry the header `X-Gitlab-Event: Pipeline Hook`, and their payload usually contains:

- `object_kind: pipeline`.
- `object_attributes.id`, `ref`, `sha`, `source`, `status`, `detailed_status`.
- `object_attributes.root_pipeline_id` on supported versions.
- `project`, `commit`, `user`.
- `builds[]`: jobs in the pipeline, including name, stage, status, `allow_failure`, and environment metadata if declared on the job.

To alert on a failed production pipeline, the receiver needs two conditions:

1. The pipeline transitioned to the final `failed` status.
2. The pipeline is classified as within production scope under project policy.

You can classify via `builds[].environment.deployment_tier == production` when the payload includes that data. If the pipeline failed before any deployment job or lacks environment metadata, use an approved project/ref/source allowlist. Never infer production from free-form pipeline names or commit messages.

Example logic:

~~~python
def is_production_pipeline(payload):
    builds = payload.get("builds", [])

    if any(
        (build.get("environment") or {}).get("deployment_tier") == "production"
        for build in builds
    ):
        return True

    # Fallback policy must be configured by the project/organization.
    return approved_production_ref(
        project_id=payload["project"]["id"],
        ref=payload["object_attributes"]["ref"],
        source=payload["object_attributes"]["source"],
    )


def should_alert_pipeline(payload):
    return (
        payload.get("object_kind") == "pipeline"
        and payload.get("object_attributes", {}).get("status") == "failed"
        and is_production_pipeline(payload)
    )
~~~

`approved_production_ref` is an illustrative policy function, not a GitLab API. Approved lists of projects, refs, and pipeline sources must be managed under change control. If a pipeline cannot be determined to be production-related, record it as unclassified and route it to an appropriate review queue rather than sending a false production alert.

Pipelines may involve child pipelines or downstream pipelines. When a single alert is needed for the entire flow, use `root_pipeline_id` if provided by your GitLab version and decide clearly which level owns incident creation: root pipeline or child pipeline. Avoid opening multiple incidents for one release.

## 6. Securing webhooks with signing tokens

A webhook is an external inbound request entering the alerting system. The receiver must verify that the request originated from GitLab and that the payload was not tampered with before using it to create an incident.

On GitLab versions supporting signing tokens, prefer HMAC-SHA256 following Standard Webhooks:

- `webhook-id`: unique ID of the webhook delivery; preserved across retries.
- `webhook-timestamp`: timestamp when GitLab generated the request.
- `webhook-signature`: HMAC signature formatted as `v1,{base64_signature}`.
- The signing token starts with `whsec_`; the receiver strips the prefix and Base64-decodes the remainder to obtain the key.

Signing tokens were introduced in GitLab 19.0 and became generally available in GitLab 19.1. On older GitLab Self-Managed instances, check support before configuring; do not assume all versions emit signing headers.

The signature is computed over:

~~~text
{webhook-id}.{webhook-timestamp}.{raw_request_body}
~~~

Never parse JSON and re-serialize it before verifying the signature. Whitespace, field ordering, or escaping differences change the bytes and break signature matching. Keep the exact raw request body as received.

Example verification function using Python's standard library:

~~~python
import base64
import hashlib
import hmac
import time


def verify_gitlab_webhook(headers, raw_body, signing_token, max_age_seconds=300):
    message_id = headers.get("webhook-id")
    timestamp = headers.get("webhook-timestamp")
    signatures = headers.get("webhook-signature", "")

    if not message_id or not timestamp or not signatures:
        return False

    try:
        issued_at = int(timestamp)
    except ValueError:
        return False

    if abs(int(time.time()) - issued_at) > max_age_seconds:
        return False

    try:
        key = base64.b64decode(
            signing_token.removeprefix("whsec_"),
            validate=True,
        )
    except Exception:
        return False

    message = message_id.encode() + b"." + timestamp.encode() + b"." + raw_body
    digest = hmac.new(key, message, hashlib.sha256).digest()
    expected = "v1," + base64.b64encode(digest).decode()

    return any(
        hmac.compare_digest(expected, candidate)
        for candidate in signatures.split()
    )
~~~

This function demonstrates signature validation; production applications must also handle case-insensitive headers, secret management, body size limits, safe logging, and replay-prevention storage. Accept the request if any supplied signature matches, as the format permits multiple signatures in the future. Use constant-time comparison.

On older GitLab versions without signing token support, `X-Gitlab-Token` is a plaintext header secret with weaker guarantees. If you must use it, send only over HTTPS, use constant-time comparison, rotate tokens, and restrict endpoint exposure; upgrade to signing tokens when supported.

## 7. Preventing replays and handling duplicate webhooks

GitLab may redeliver a webhook when a prior delivery failed. Receivers must therefore process events idempotently.

Steps:

1. Verify the signature and timestamp.
2. Check whether `webhook-id` has already been processed.
3. Persist the event ID along with normalized payload and arrival timestamp.
4. If the event already exists, return success without creating a new incident.
5. If the event is new, enqueue it into a durable queue before returning HTTP 2xx.
6. A background worker sends the alert to the approved destination.
7. Record delivery outcomes and retry internally with bounded retries.

You can use business keys to deduplicate at the incident level:

- Deployment alert: `project_id + deployment_id + status`.
- Pipeline alert: `project_id + root_pipeline_id + status`.
- Job alert: `project_id + job_id + build_status_changed_at`.

`webhook-id` identifies a delivery and retries of that delivery. Business keys prevent multiple distinct webhooks from opening duplicate incidents for the same deployment or pipeline.

Timestamps reject stale requests, but do not replace deduplication. Relying solely on timestamps will not prevent two valid requests sent close together from creating duplicates. Retain processed IDs long enough to cover retry and investigation windows.

## 8. Responding fast and processing alerts asynchronously

The receiver must not hold the HTTP connection open while waiting to send messages to multiple downstream systems. If an alerting destination is slow or unreachable, the webhook can time out and GitLab will retry delivery.

The processing model should follow:

1. Accept the request and enforce size limits.
2. Verify signature, timestamp, and event type.
3. Parse the payload after verification.
4. Filter project, environment, status, and policy.
5. Persist the event to a database or durable queue.
6. Return HTTP 2xx after durable persistence.
7. Worker dispatches alerts, updates incidents, or escalates.
8. If the alert destination fails, retry with backoff while keeping the event queued.
9. Record an audit trail for ingestion, filtering, dispatch, retries, and incident closure.

Never return 2xx before the event is durably stored, or a process crash could silently drop an alert. Likewise, do not keep the webhook request open waiting for an on-call responder to acknowledge.

## 9. Enriching context with the GitLab API

Webhooks provide enough information for basic routing. When more detail is needed, the receiver can call the GitLab API to fetch the pipeline or job list.

Common endpoints:

~~~http
GET /api/v4/projects/:id/pipelines/:pipeline_id
GET /api/v4/projects/:id/pipelines/:pipeline_id/jobs
GET /api/v4/projects/:id/jobs/:job_id
~~~

The pipeline jobs endpoint returns 20 items per page by default. The API supports pagination; the pipeline jobs endpoint returns jobs for child pipelines only when queried for those pipelines, whereas `include_retried=true` should be considered when investigating retry chains since retried jobs are excluded by default.

Use a token with minimal read permissions, such as a project/group access token with `read_api` scope, stored in a secret manager and rotated by policy. Never embed tokens in URLs, webhook payloads, job logs, or source code. If enrichment is not needed, do not grant an API token to the receiver.

API enrichment should use timeouts and bounded retries. If the API is temporarily unavailable, still raise the alert with available webhook data and mark enrichment as incomplete. Never delay a production alert just because a secondary lookup failed.

## 10. Required alert content

A production alert should be concise yet carry enough data for the responder to open the right GitLab page and begin investigating:

| Field | Purpose |
| --- | --- |
| Severity | Classify urgency according to on-call policy |
| Project | Identify the repository/service |
| Environment and tier | Confirm production scope |
| Pipeline ID and URL | Open the overall pipeline |
| Deployment ID | Trace the exact deployment attempt |
| Failed job and URL | Open the failing job's log |
| Commit SHA/ref | Identify the code revision that ran |
| Failure reason/status | Classify the deployment step error |
| Timestamp | Align timeline and correlate with metrics |
| Runbook link | Approved operational procedure |

Example alert message:

~~~text
[SEV-2] Production deployment failed

Service: group/order-api
Environment: production
Deployment: 150
Pipeline: 4821
Commit: 279484c0
Failed job: deploy-production
Reason: script_failure
Occurred at: 2026-12-01 10:15 UTC

Pipeline: https://gitlab.example.com/group/order-api/-/pipelines/4821
Job: https://gitlab.example.com/group/order-api/-/jobs/796
Runbook: https://ops.example.com/runbooks/order-api-production
~~~

URLs and values in the example are illustrative. Never include access tokens, secrets, environment variables, unfiltered log snippets, or customer data in alerts. Include only enough details for authorized recipients to navigate into GitLab.

## 11. Routing, severity, and escalation

The alerting workflow must clearly define who receives notifications and when incidents escalate:

- Production deployment failed: route to the service's on-call rotation.
- Production pipeline failed before deploy: route per project/service owner and release policy.
- Deployment intentionally canceled: log status; alert only if policy requires.
- Deployment blocked awaiting approval: send approval reminder if needed; do not classify as a runtime failure.
- Protected environment rejection: use a dedicated approval event flow rather than lumping it into application errors.
- Repeated alerts for the same deployment/pipeline: update the existing incident rather than creating a new one.

Severity should reflect actual impact and SLOs. A deploy job failing before traffic shifts may warrant a different severity than a deployment that pushed a broken version to production. If health checks or synthetic monitoring confirm user-facing outage, use those signals to escalate severity.

An escalation procedure must define:

1. Primary on-call person/team.
2. Acknowledgement SLA.
3. Secondary escalation target if unacknowledged.
4. Runbook and authorized actions.
5. Criteria for transitioning from investigating to mitigated/resolved.
6. Who has authority to decide on rollback vs. roll-forward.

The receiver only creates and updates alerts according to policy. Retrying deployments, rolling back, shifting traffic, or editing production must follow organizational access controls and change procedures.

## 12. Using `when: on_failure` jobs as a supplemental mechanism

A notification job inside the pipeline can help smaller projects or send status to an approved internal endpoint:

~~~yaml
stages:
  - build
  - test
  - deploy
  - notify

notify-pipeline-failure:
  stage: notify
  when: on_failure
  allow_failure: true
  script:
    - ./ci/notify-approved-endpoint.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

If your pipeline already defines a custom `stages` list, append `notify` at the end so the job is scheduled after the stages being monitored.

`when: on_failure` runs the job when an earlier job in the pipeline fails according to `when` semantics. `allow_failure: true` keeps notification errors from changing pipeline status. The notification script must target an approved endpoint using least-privilege credentials.

This is a supplemental option and must not be the sole production alerting mechanism. If Runners are down, the pipeline is canceled, or the notify job is not scheduled, notifications may never run. GitLab webhooks emit server-side status events without relying on Runner availability.

If a notify job runs inside the pipeline, avoid triggering new pipelines or webhook loops from the notification action itself. Never pass secrets on command lines or print them to logs.

## 13. Distinguishing cancellation, failure, and approval rejection

Not every non-success status represents a runtime incident:

| Status | Meaning | Recommended handling |
| --- | --- | --- |
| `failed` | Deployment or pipeline failed | Create/update alert per environment and policy |
| `canceled` | Deployment canceled | Record; alert if an unexpected production cancellation occurred |
| `blocked` | Deployment awaiting approval or manual trigger | Send approval request/reminder, do not treat as application error |
| `rejected` | Approval rejected on protected environment | Record decision and approver; use a separate notification flow |
| `running` | Deployment running | Track duration; do not raise a failure alert yet |
| `success` | Deployment completed successfully | Resolve related alert if health gates also pass |

In approval workflows, a deployment may emit `blocked`, then `rejected`, and then `failed` when the deployment job is dropped. If a receiver inspects only `failed`, it may raise an inaccurate runtime alert. Persist `deployment_id` and approval state to distinguish rejections from actual deployment errors. On versions/tiers supporting approval events, payloads also include `approver` and `approval`.

## 14. Testing webhooks and alerts before production use

Testing should cover event filtering, security, and delivery resilience:

| Test case | Expected result |
| --- | --- |
| Deployment `failed`, tier `production` | Creates one production alert |
| Deployment `failed`, tier `staging` | Does not create a production alert |
| Deployment `success` | Does not create a failure alert; can update release status |
| Pipeline `failed` in production allowlist | Creates pipeline failure alert per policy |
| Pipeline `failed` from non-production merge request | Does not create a production alert |
| Job `failed` with `allow_failure` | Handled per policy; does not infer overall pipeline failure |
| Invalid or missing signature | Rejects request, logs security event |
| Expired timestamp | Rejects request to mitigate replay |
| Same `webhook-id` resent | Does not create a duplicate alert |
| Same deployment emits both `rejected` and `failed` | Records approval rejection separately without opening two runtime incidents |
| Alert destination temporarily down | Event remains queued and is retried |
| Both parent and child pipelines fail | Creates alert only per chosen root/child policy |

Test with webhook test events and lab projects. Never inject fake failures into production just to verify alert routing. Also test the case where the endpoint receives a request while the target alerting system is down to confirm no events are lost.

## 15. Handling a production alert

When an alert arrives:

1. Open the pipeline and failed job from the URLs in the alert.
2. Confirm the project, environment tier, deployment ID, commit SHA, and timestamp.
3. Check whether the deployment shifted traffic yet; distinguish pre-deploy failures from post-release failures.
4. Check rollout status, health checks, error rates, latency, and dependency metrics.
5. Correlate logs/traces with the deployment timestamp.
6. Perform mitigation or rollback strictly according to the runbook and authorized permissions.
7. After mitigation, re-verify health endpoints, running version, and synthetic checks.
8. Update the incident with root cause, impact, actions taken, and status.
9. Close the alert only once recovery conditions are verified, not merely when a pipeline/job finishes.

Never automatically retry a failed production deployment without understanding the root cause. Retrying may repeat migrations, data mutations, or other side effects. Rollbacks also require checking database, configuration, and traffic compatibility.

## 16. Practice exercise

Create a lab project with `deploy-staging` and `deploy-production` jobs. Declare the corresponding `environment.deployment_tier`. Configure a project webhook pointing to a test receiver with a signing token; enable Deployment events and Pipeline events.

In the receiver, verify HMAC from the raw body, validate timestamps, and deduplicate using `webhook-id`. Create a rule alerting only on deployments with `status == failed` and `environment_tier == production`. For Pipeline events, inspect `object_attributes.status` and classify production via environment metadata or a project/ref/source allowlist.

Trigger one failed lab deployment, one failed staging deployment, and one successful production deployment. Confirm only the failed production deployment generates an alert. Resend the same payload to verify idempotency; alter one byte of the payload while keeping the signature to confirm the receiver rejects it.

Next, cause a production pipeline to fail in the `test` stage before deployment. Verify the pipeline event is handled per policy while no deployment failure event is emitted because no deployment ran. Test parent/child pipelines and approval rejections to verify deduplication, classification, and false-alert prevention.

Finally, temporarily take down the alert destination in the lab environment. Verify the receiver still persists events, returns responses only after durable storage, and the worker retries with backoff. Write a runbook covering alert trigger criteria, owner, severity, escalation, GitLab links, investigation steps, and incident closure criteria.

## References

- [GitLab Docs: Webhook events — Pipeline events](https://docs.gitlab.com/user/project/integrations/webhook_events/#pipeline-events)
- [GitLab Docs: Webhook events — Deployment events](https://docs.gitlab.com/user/project/integrations/webhook_events/#deployment-events)
- [GitLab Docs: Webhooks and signing tokens](https://docs.gitlab.com/user/project/integrations/webhooks/)
- [GitLab Docs: Jobs API](https://docs.gitlab.com/api/jobs/)
- [GitLab Docs: Pipelines API](https://docs.gitlab.com/api/pipelines/)
- [GitLab Docs: Environments and deployments](https://docs.gitlab.com/ci/environments/)

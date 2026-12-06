# Handling Duplicate Webhooks and Verifying Sender Authenticity

Webhooks allow GitLab to notify external systems when events such as push, merge request, pipeline, job, or release occur. Receivers can use these events to update dashboards, create tickets, sync statuses, or trigger other workflows. However, webhooks are network messages: requests can be resent on timeout, two events can arrive out of order, and public endpoints can receive forged requests. Therefore, a receiver must authenticate the sender and handle duplicates safely.

This lesson belongs to the **APIs and Observability** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module teaches designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also need to manage artifacts, cache, secrets, merge requests, and release environments to automate software delivery safely. This lesson focuses on authenticating GitLab webhooks, preventing replays, deduplicating deliveries, and maintaining idempotency during event processing.

## Objectives

After this lesson, you will be able to:

- Explain why a webhook can be resent or arrive multiple times.
- Distinguish `webhook-id`, `Idempotency-Key`, `X-Gitlab-Event-UUID`, and event types.
- Verify a signing token with HMAC-SHA256 on the raw request body.
- Distinguish signing tokens from legacy secret tokens sent via `X-Gitlab-Token`.
- Validate timestamps to reduce replay request risk.
- Persist delivery IDs with a unique constraint for safe deduplication.
- Design a receiver that responds quickly and delegates business logic to a queue.
- Verify project, instance, event type, and action before executing side effects.
- Handle out-of-order events, retries, timeouts, and auto-disabled webhooks.
- Test authentication and idempotency using simulated payloads.

## 1. Webhook processing flow

A webhook is an HTTP request sent by GitLab to a URL configured in a project or group. The payload is typically JSON describing the event. The receiver accepts the request, verifies it, records the delivery, and hands the work to downstream processing components.

```text
GitLab event
    |
    v
Webhook delivery (HTTP + headers + JSON body)
    |
    v
Receiver endpoint
    |
    +--> Verify signature / secret
    +--> Check timestamp and event identity
    +--> Validate project, event and action
    +--> Store delivery in durable inbox (unique ID)
    +--> Return 2xx quickly
    |
    v
Background worker / queue
    +--> Apply idempotent business operation
    +--> Record result and observability data
```

For example, when a merge request is merged, GitLab sends a webhook to a release management system. The receiver verifies the request, writes the delivery ID into the inbox, and returns HTTP 200. A worker reads the inbox, updates the release tracker, and marks the event processed. If GitLab resends the same delivery because the previous attempt timed out, the receiver sees the ID already exists and returns 200 without creating a second release.

## 2. Why can webhooks be duplicated?

Do not assume webhooks are delivered *exactly once*. A request can arrive multiple times in scenarios such as:

- The receiver finished processing, but the response was lost in transit.
- GitLab timed out waiting for the receiver and marked the delivery as failed.
- The receiver returned an error code or was interrupted while writing data.
- An operator manually chose to resend the webhook from the GitLab UI.
- An intermediate proxy or gateway performed retries according to its configuration.
- Configuring webhooks at both group and project levels causes the same event to be sent to multiple endpoints.

A common scenario is that the receiver completed the side effect, yet GitLab never received a success response. GitLab may resend the exact same delivery. If the receiver creates a ticket, publishes a package, or sends a notification without checking idempotency, a single event can produce multiple identical outcomes.

Design under the principle that **at-least-once delivery can happen**: the same delivery may arrive multiple times, while the business side effect must be applied only once.

## 3. Identifying deliveries by headers

GitLab sends headers describing the event type, webhook, and delivery identity. Certain headers were introduced across different GitLab versions.

| Header | Meaning | How to use |
| --- | --- | --- |
| `webhook-id` | Unique message ID; stays the same across retries | Primary idempotency key on supported versions |
| `Idempotency-Key` | Legacy-compatible ID, consistent across retries | Fallback for receivers supporting older versions |
| `webhook-timestamp` | Unix timestamp when the request was generated | Freshness check and replay reduction |
| `webhook-signature` | HMAC-SHA256 signature when a signing token is configured | Verify sender authenticity and body integrity |
| `X-Gitlab-Event` | Event type name, such as `Push Hook` | Select the event handler |
| `X-Gitlab-Event-UUID` | Event ID; recursive webhooks may share the same value | Correlate events, not a substitute for delivery ID |
| `X-Gitlab-Webhook-UUID` | Configured webhook ID | Identify which webhook sent the request |
| `X-Gitlab-Instance` | URL/hostname of the sending instance | Verify instance after signature validation |
| `X-Gitlab-Token` | Plaintext secret token if configured | Legacy-style authentication |

`webhook-id` and `Idempotency-Key` share the same delivery-identification semantics in GitLab documentation; `webhook-id` is the preferred header on newer versions. `X-Gitlab-Event-UUID` is not an appropriate idempotency key for every delivery: recursive webhooks can share an event UUID. Never use event name, commit SHA, or project ID alone for deduplication because multiple valid events can share those values.

Notable version milestones:

- `Idempotency-Key` was introduced in GitLab 17.4.
- `webhook-id` and `webhook-timestamp` were introduced in GitLab 19.0.
- Signing tokens and `webhook-signature` were introduced in GitLab 19.0; signing tokens became generally available in GitLab 19.1.

If a receiver must support multiple GitLab versions, check which headers are present and implement controlled fallbacks. Do not assume older instances send all headers introduced in newer versions.

## 4. Preferring signing tokens for webhook authentication

Since GitLab 19.1, webhook signing tokens have been generally available. Signing tokens use HMAC-SHA256 over a message containing the delivery ID, timestamp, and raw body. The receiver can verify both the sender and the integrity of the payload.

Signing tokens are configured under Settings > Webhooks. GitLab displays the token only upon creation; store it securely on the receiver side. The token has the format `whsec_<base64-key>`, and the key portion is Base64-decoded before computing the HMAC.

When a signing token is configured, GitLab sends `webhook-id`, `webhook-timestamp`, and `webhook-signature`. Signatures have the format `v1,{base64_signature}`; the header may contain multiple space-separated signatures.

GitLab computes the signature over the byte string:

```text
{webhook-id}.{webhook-timestamp}.{raw-request-body}
```

The receiver must use the exact raw body received. If you parse JSON and re-serialize it, whitespace, key ordering, or escaping can change and cause the signature check to fail.

### Python HMAC-SHA256 verification example

```python
import base64
import hashlib
import hmac
import time


def verify_gitlab_signature(
    signing_token: str,
    webhook_id: str,
    webhook_timestamp: str,
    raw_body: bytes,
    signature_header: str,
) -> bool:
    if not all((signing_token, webhook_id, webhook_timestamp, signature_header)):
        return False

    try:
        encoded_key = signing_token.removeprefix("whsec_")
        secret_key = base64.b64decode(encoded_key, validate=True)
    except (ValueError, TypeError):
        return False

    if len(secret_key) != 32:
        return False
    signed_message = (
        webhook_id.encode("utf-8") + b"." + webhook_timestamp.encode("utf-8")
        + b"." + raw_body
    )
    digest = hmac.new(secret_key, signed_message, hashlib.sha256).digest()
    expected = "v1," + base64.b64encode(digest).decode("ascii")
    return any(
        hmac.compare_digest(expected, item)
        for item in signature_header.split()
    )


def timestamp_is_fresh(webhook_timestamp: str, max_age_seconds: int = 300) -> bool:
    try:
        timestamp_value = int(webhook_timestamp)
    except (ValueError, TypeError):
        return False
    return abs(int(time.time()) - timestamp_value) <= max_age_seconds
```

Key considerations:

- Read the body as raw bytes before parsing JSON.
- Keep the timestamp as its exact string value when constructing the signed message.
- Base64-decode the key portion after the `whsec_` prefix.
- Use `hmac.compare_digest` for constant-time comparison.
- Do not assume the signature header will always contain only a single signature in the future.
- Limit body size and reject requests missing required headers.
- Never write signing tokens or full signatures into logs.

This provides the core verification function; production endpoints also need secret rotation, clock synchronization, error handling, request rate limiting, and durable delivery ID persistence.

## 5. Checking timestamps to reduce replay attacks

A valid signature proves the request was created by a party holding the signing key and the body was not altered after signing. However, an attacker who captures an older valid request could replay it verbatim. `webhook-timestamp` lets the receiver restrict how old an accepted new request can be.

For example, a receiver accepts new requests within 5 minutes of the current time. The actual threshold should match clock skew, network latency, and organizational retry policies.

Recommended sequence:

1. Verify the signature against the raw body.
2. Read the delivery ID and check whether that ID has already been recorded.
3. If the ID already exists, return a success response without re-running side effects.
4. If the ID does not yet exist, verify that the timestamp falls within the allowed window.
5. If the timestamp is too old or too far in the future, reject it and log a security event.
6. If valid, atomically write the delivery to the inbox and enqueue it.

The order between duplicate checks and timestamp checks must be designed carefully. Legitimate retries may retain the original delivery ID and original timestamp. If a delivery has already been recorded, the receiver can verify the signature and return success for the known duplicate even if the original timestamp has aged out. For an unseen delivery ID with an expired timestamp, do not process it automatically; log it and use a controlled replay process if needed.

Receiver clocks must be synchronized using NTP or an equivalent mechanism. Clock drift can cause valid requests to be rejected or render the replay-protection window ineffective.

## 6. Legacy secret tokens and `X-Gitlab-Token`

Before signing tokens, GitLab supported a Secret token field. GitLab sends this value in the `X-Gitlab-Token` header as plaintext. The receiver compares the header against the server-side stored secret.

```python
import hmac


def verify_legacy_secret(expected_secret: str, received_token: str | None) -> bool:
    if not expected_secret or not received_token:
        return False
    return hmac.compare_digest(expected_secret, received_token)
```

A secret token proves the sender knows a shared secret, but it does not sign the body. If a request is intercepted or altered over an insecure channel, the receiver has no cryptographic proof of payload integrity. Therefore:

- Use HTTPS with TLS verification enabled.
- Never place secret tokens in URLs or query strings.
- Never log `X-Gitlab-Token` in access logs or application logs.
- Store tokens in a secret manager or protected environment variables.
- Use constant-time comparison.
- Prefer signing tokens for new webhooks on supported GitLab versions.

Do not treat `X-Gitlab-Event`, `X-Gitlab-Instance`, source IP, or User-Agent as standalone proof of authentication. Those fields serve as additional checks, not replacements for a signature or secret.

## 7. Migrating from secret tokens to signing tokens

GitLab supports configuring both a secret token and a signing token simultaneously for zero-downtime migration. During transition:

1. Configure a signing token on the webhook while keeping the existing secret token.
2. Update the receiver to verify `webhook-signature` whenever the header is present.
3. For legacy instances not yet sending signatures, temporarily verify `X-Gitlab-Token` under a compatibility policy.
4. Monitor the rate of requests successfully verified by signing token.
5. Once all senders/receivers support signing tokens, remove the legacy secret token.

Never fall back to secret token validation if a request includes `webhook-signature` with an invalid signature. Such requests must be rejected; allowing fallback lets an attacker intentionally send an invalid signature to downgrade authentication.

When updating a webhook URL via the API, note that some URL updates can cause GitLab to reset the secret token or related custom settings. After changing a URL, re-verify the token, signing token, and custom headers.

## 8. Deduplicating with a database inbox

Do not store delivery IDs only in memory or an ephemeral cache, because processes can restart, multiple receiver instances can run concurrently, and caches can expire or evict keys. Use a durable database with a unique constraint on the delivery ID.

```sql
CREATE TABLE webhook_inbox (
    delivery_id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    project_id BIGINT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    payload JSONB NOT NULL,
    processing_status TEXT NOT NULL DEFAULT 'pending',
    processed_at TIMESTAMPTZ
);
```

The receiver writes events using an insert with conflict handling:

```sql
INSERT INTO webhook_inbox (delivery_id, event_type, project_id, payload)
VALUES (:delivery_id, :event_type, :project_id, :payload)
ON CONFLICT (delivery_id) DO NOTHING;
```

If the insert creates a new row, the delivery is recorded and a worker can process it. If the unique key already exists, this is a duplicate delivery; the receiver does not create duplicate work and can return HTTP 200.

In environments with multiple GitLab instances or multiple webhook sources, namespace the key by instance/project/webhook as needed. Choose the key according to the sender's actual guarantees and receiver architecture.

### Do not mark as processed before durable persistence

A common mistake is writing the delivery ID to a cache and then executing business logic. If the process crashes between those steps, a retry will be mistaken for a duplicate even though the side effect never completed. The inbox pattern decouples event ingestion from processing:

- A transaction writes the delivery to the inbox.
- Return 2xx only after data is durably stored.
- Workers fetch `pending` records.
- Workers execute business operations idempotently.
- A transaction updates status to `processed` along with results.
- If a worker crashes, the record remains `pending` or is retried according to lease/timeout.

If the queue and database are separate systems, use a transactional outbox or another mechanism ensuring events cannot be lost between them. Never return 2xx before the event is stored in a recoverable location.

## 9. Example webhook receiver endpoint

The following example illustrates a FastAPI flow. `store_inbox_if_new` represents the database transaction with a unique constraint shown previously.

```python
import json
import os

from fastapi import FastAPI, Request, Response

app = FastAPI()
SIGNING_TOKEN = os.environ["GITLAB_WEBHOOK_SIGNING_TOKEN"]
EXPECTED_PROJECT_ID = 12345
ALLOWED_EVENTS = {"Push Hook", "Merge Request Hook", "Pipeline Hook"}


@app.post("/webhooks/gitlab")
async def receive_gitlab_webhook(request: Request):
    raw_body = await request.body()
    if len(raw_body) > 1_000_000:
        return Response(status_code=413)

    headers = request.headers
    delivery_id = headers.get("webhook-id") or headers.get("idempotency-key")
    timestamp = headers.get("webhook-timestamp")
    signature = headers.get("webhook-signature")
    if not delivery_id or not timestamp or not signature:
        return Response(status_code=401)

    if not verify_gitlab_signature(
        SIGNING_TOKEN, delivery_id, timestamp, raw_body, signature
    ):
        return Response(status_code=401)

    # An already-recorded retry still gets ACKed even if the original timestamp is old.
    if await delivery_already_recorded(delivery_id):
        return Response(status_code=200)
    if not timestamp_is_fresh(timestamp):
        return Response(status_code=401)

    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError:
        return Response(status_code=400)
    if not isinstance(payload, dict):
        return Response(status_code=400)

    event_type = headers.get("x-gitlab-event", "")
    project_id = (payload.get("project") or {}).get("id")
    if event_type not in ALLOWED_EVENTS or project_id != EXPECTED_PROJECT_ID:
        return Response(status_code=403)

    await store_inbox_if_new(
        delivery_id=delivery_id,
        event_type=event_type,
        project_id=project_id,
        payload=payload,
    )
    # Both new deliveries and authenticated duplicates receive a success ACK.
    return Response(status_code=200)
```

This is a skeleton illustrating the processing order; real database transactions, exception handling, timestamp policy, and a real queue are required before production use. If the delivery ID is missing, reject the request or apply an explicit fallback designed for legacy GitLab versions. Never use an empty string as a shared key across requests.

For receivers supporting only GitLab 19.1+, you can require signing tokens and their corresponding headers. If older instances must be supported, implement a separate legacy branch and document its weaker guarantees. Never let unsigned requests pass automatically simply because the JSON payload looks valid.

## 10. Verifying project and event after request authentication

A valid signature proves the request came from the holder of the configured webhook's signing key. The receiver still needs to verify that the payload belongs to a project, group, and event type the endpoint is authorized to handle.

Common checks:

- Does `X-Gitlab-Instance` belong to the allowed instance list?
- Does `project.id` or the project identifier in the payload match the configured project?
- Does `project.path_with_namespace` match the expected namespace?
- Is `X-Gitlab-Event` in the endpoint's event allowlist?
- Does `object_kind` match the event type?
- Are `object_attributes.action`, pipeline/job status, or ref within the handled actions?
- Is the branch/tag within permitted scope, such as protected release tags only?
- Is the resource ID valid and owned by the verified project?

Do not trust a payload merely because it contains the right `project.id`; the request must be signature-verified first. Conversely, a valid signature does not mean every action in the payload is authorized to trigger side effects. Origin authentication and business authorization are two separate steps.

## 11. IP and network checks as an additional defense layer

You can restrict an endpoint to accept connections only from known GitLab IP ranges or internal networks. However, an IP allowlist must not be the sole authentication mechanism:

- GitLab.com can change its IP ranges according to provider documentation.
- Traffic may pass through proxies, load balancers, or NAT.
- A valid source IP does not prove the payload was not forged.
- An incorrect IP allowlist can cause webhooks to fail and be temporarily disabled.

For GitLab Self-Managed, you can restrict sources according to your organization's network topology. For GitLab.com, track official IP lists and update firewall rules through change processes. Always combine TLS, signing tokens, and payload validation.

## 12. Handling out-of-order events

Webhooks can arrive delayed or out of the order expected by business systems. For instance, a pipeline transitions to `success`, but an older `running` event arrives later due to network latency. If the receiver updates status solely by arrival order, a dashboard can regress backward.

Mitigations:

- Store the event timestamp and previous/current state if provided in the payload.
- Use resource IDs to correlate events belonging to the same pipeline, job, merge request, or deployment.
- Do not overwrite a newer terminal state with an older event.
- For critical decisions, query the current state from the GitLab API after authenticating the webhook.
- Use versions, timestamps, or business state-transition rules rather than request arrival order alone.
- Log late-arriving events for investigation.

Not every event type includes a universal sequence number. When payloads do not provide reliable ordering, query the current resource state or design a state machine that permits only valid transitions.

## 13. Preventing webhook loops and duplicate side effects

A receiver may call the GitLab API to post comments, update issues, or change pipeline states. Those actions can emit additional webhooks, leading to loops.

For example: an issue webhook triggers a receiver, the receiver adds a comment to the issue, the comment emits a note webhook, and the note webhook triggers the receiver again. To prevent loops:

- Subscribe only to the events you need.
- Filter event types and actions before processing.
- Avoid reacting to the same event types generated by the integration itself when unnecessary.
- Record a correlation ID and action origin for integration actions.
- Include markers in content or metadata where appropriate to recognize self-generated actions.
- Make side effects idempotent by resource/action, not solely by delivery ID.
- Cap step counts and add a circuit breaker when loops are detected.

`X-Gitlab-Event-UUID` can help correlate related webhooks, though recursive webhooks can share an event UUID. Do not treat this header as sole proof that two requests represent the same delivery.

## 14. Responding fast with HTTP 2xx and using a queue

Webhook endpoints must not perform heavy work on the request path. GitLab recommends that receivers respond quickly with HTTP 200 or 201; slow or unstable receivers cause delivery failures and automatic webhook disabling.

Recommended design:

1. Read the body with a size limit.
2. Verify the signature/secret and basic format.
3. Check that the event/project is allowed.
4. Write the event to a durable inbox or queue.
5. Return 200/201 promptly after durable persistence.
6. Execute business logic in background workers.

Do not wait for workers to finish sending emails, updating multiple systems, or running deployments before returning a response. If the receiver returns 2xx before persisting durably, a subsequent crash loses the event. If it returns an error after a side effect already succeeded, the sender may retry and produce duplicates.

GitLab treats invalid responses, 4xx/5xx status codes, or timeouts as delivery failures. According to current documentation, webhooks are temporarily disabled after four consecutive failures; the initial pause is one minute and can increase up to 24 hours. After 40 consecutive failures, a webhook is permanently disabled and must be re-enabled. After fixing the endpoint, send a test request and verify a 2xx response.

Never return 500 just because a delivery is an already-processed duplicate. Valid duplicates must be acknowledged as successful so GitLab stops retrying.

## 15. Retries, resending, and handling duplicates

GitLab provides the Recent events page to view request/response details and resend a delivery. When resending, GitLab reuses the same payload and the same `Idempotency-Key` for that delivery. Receivers must treat this as the same delivery and return success if already processed.

Principles:

- Record the delivery ID before starting side effects.
- Use a unique constraint to guard against two identical requests arriving concurrently.
- For already-recorded duplicates, return 2xx and do not re-enqueue the work.
- If a worker fails after receiving an event, retry the worker based on inbox status; do not ask GitLab to resend if the event is already durably stored.
- If a business replay is needed, create a new operation with an audit trail instead of deleting the idempotency record and resending the old request.
- Retain idempotency records long enough to cover retry windows and organization-permitted replay periods.

### Delivery deduplication vs. business idempotency

These two layers solve two different problems:

| Layer | Key/identifier | Purpose |
| --- | --- | --- |
| Delivery dedupe | `webhook-id` or `Idempotency-Key` | Prevent processing the same HTTP delivery multiple times |
| Business idempotency | Resource ID + action/version or operation key | Prevent duplicate side effects when two different deliveries describe the same business change |

For example, a pipeline event and a deployment event have different delivery IDs, yet both might trigger the same release tracker update. Deduplicating only by delivery ID may not prevent duplicate business operations; an idempotency key per release/deployment/resource is also needed.

## 16. Testing webhook receivers

Write tests covering valid requests, forged requests, and duplicate requests.

| Test case | Expected result |
| --- | --- |
| Valid signature, fresh timestamp, valid project | Written to inbox and returns 2xx |
| Invalid signature | Rejected, not written to inbox, no side effects |
| Missing `webhook-id` or timestamp | Rejected according to version policy |
| Body altered after signing | Signature mismatch, rejected |
| Expired timestamp and unknown delivery ID | Rejected or routed to controlled exception workflow |
| Same delivery ID sent twice | Single record/side effect; both requests return success if validly authenticated |
| Two concurrent requests with the same ID | Unique constraint allows only one insert |
| Project ID outside allowlist | Rejected after request authentication |
| Unsubscribed event type | Ignored or rejected per endpoint contract; no side effects |
| Older event arrives after newer event | State machine does not regress state |
| Worker crashes after ingestion | Inbox retains status so worker retries safely |
| GitLab test webhook | Receiver returns 2xx and event appears in inbox |

Signature tests should use a mock signing key in a test environment. Construct a raw body, webhook ID, and timestamp, compute the HMAC using the formula, and send the request. After generating the signature, modify one byte in the body to confirm the receiver rejects tampered requests.

Never include signing tokens or secret tokens in test reports. To test production configuration, use GitLab's Test feature with a sample event and inspect Request details/Recent events; never copy real tokens into tickets or chats.

## 17. Observing and operating webhooks

The receiver should log enough metadata for investigation without storing secrets:

- `webhook-id` or `Idempotency-Key`.
- `X-Gitlab-Event` and `X-Gitlab-Webhook-UUID`.
- Validated project ID, resource ID, and action.
- Results of signature, timestamp, and policy checks.
- Arrival time, processing duration, and HTTP response.
- Inbox/worker state: pending, processing, processed, failed.
- Worker retry count and failure reasons.
- Correlation ID linking webhook, queue message, and business operation.

Never log raw signing tokens, `X-Gitlab-Token`, private keys, or full payloads if payloads contain personal data. If storing payloads for auditing, restrict access, retention, and fields by policy.

Useful metrics:

- Webhook count received by event type/project.
- Signature verification failure rate.
- Duplicate delivery and business duplicate counts.
- Age of oldest pending event.
- Queue lag and worker processing time.
- Rates of HTTP 2xx, 4xx, 5xx, and timeouts.
- Number of webhooks temporarily/permanently disabled by GitLab.
- Events rejected due to invalid timestamps or unauthorized projects.

Alert when authentication failure rates spike, queue backlogs grow persistently, or the endpoint starts returning errors. Do not alert on individual normal duplicates; monitor rates and trends instead.

## 18. Common mistakes

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| Every request fails signature check | Used parsed/re-serialized JSON instead of raw body, wrong key decoding, or wrong message format | Use raw bytes, strip `whsec_` prefix, and construct `id.timestamp.body` in the exact order |
| Signature valid but timestamp rejected | Clock drift or freshness window too narrow | Synchronize clocks and tune policy for retries/latency |
| Duplicates create multiple tickets | Not using delivery ID or deduplicating only in memory | Use a database inbox with unique constraint and business idempotency |
| Event lost after returning 2xx | Responded before durable persistence | Persist to durable inbox/queue before ACKing |
| Webhook retried repeatedly | Receiver times out or returns 4xx/5xx | Return 2xx quickly after durable persistence; move heavy work to workers |
| Webhook disabled by GitLab | Multiple consecutive delivery failures | Fix the endpoint, use Test webhook, and verify 2xx to re-enable |
| Requests from another project trigger workflow | Did not validate project/namespace after authentication | Enforce an allowlist of project IDs and events/actions |
| Event status rolls backward | Webhooks arrived out of order | Use state transitions, timestamps/resource versions, or query GitLab API |
| Receiver creates webhook loop | Integration side effects emit new events of the same type | Filter events, use correlation markers, and enforce business idempotency |
| Secret token exposed in logs | Logged full request headers | Redact `X-Gitlab-Token`; rotate secret |
| Receiver rejects GitLab.com webhooks | Stale IP allowlist or proxy changes | Update official IP ranges while keeping signature verification primary |

## 19. Safe deployment procedure

Before enabling webhooks for production workflows, follow this sequence:

1. Identify the required events and permitted sending projects/groups.
2. Choose signing tokens if supported by the GitLab instance; if using legacy secret tokens, document the security limitations.
3. Configure HTTPS and TLS verification on both sides.
4. Store signing keys/secrets in a secret manager and restrict read access.
5. Deploy a receiver that verifies signatures against the raw body.
6. Validate timestamp, delivery ID, project ID, event type, and action.
7. Write to the inbox using a unique constraint before returning 2xx.
8. Use a worker queue to execute side effects idempotently.
9. Test valid requests, invalid signatures, modified bodies, expired timestamps, and concurrent duplicates.
10. Verify logs/metrics, timeouts, and webhook re-enabling procedures.
11. Restrict the API token permissions used by workers; do not use admin tokens if only narrow project scopes are needed.
12. Monitor deliveries and rotate signing keys periodically according to procedure.

## Completion checklist

- [ ] Can explain why a webhook may be delivered multiple times.
- [ ] Uses `webhook-id` or `Idempotency-Key` as the delivery key.
- [ ] Distinguishes delivery ID from `X-Gitlab-Event-UUID`.
- [ ] Verifies HMAC-SHA256 on the raw body when using a signing token.
- [ ] Uses constant-time comparison and validates timestamps.
- [ ] Understands limitations of secret tokens via `X-Gitlab-Token`.
- [ ] Validates project, instance, event type, and action after authentication.
- [ ] Persists durably to an inbox with a unique constraint before ACKing.
- [ ] Handles duplicates and side effects idempotently.
- [ ] Returns HTTP 2xx quickly and offloads heavy work to a queue.
- [ ] Handles out-of-order events and prevents webhook loops.
- [ ] Has tests for invalid signatures, replays, concurrent duplicates, and worker retries.
- [ ] Monitors delivery failures, queue lag, and webhook health.

## References

- [GitLab Docs: Webhooks](https://docs.gitlab.com/user/project/integrations/webhooks/) — configuring signing tokens, secret tokens, delivery headers, HMAC verification, retries, and receiver requirements.
- [GitLab Docs: Webhook events](https://docs.gitlab.com/user/project/integrations/webhook_events/) — event types and payloads.
- [GitLab Docs: Troubleshooting webhooks](https://docs.gitlab.com/user/project/integrations/webhooks_troubleshooting/) — diagnosing webhook delivery issues.
- [GitLab Docs: Project webhooks API](https://docs.gitlab.com/api/project_webhooks/) — managing webhooks via the API.

When a receiver authenticates requests before trusting payloads, persists delivery IDs durably, and executes side effects idempotently, webhooks can be retried without creating duplicate results. That makes GitLab integrations resilient against timeouts, forged requests, and external state changes.

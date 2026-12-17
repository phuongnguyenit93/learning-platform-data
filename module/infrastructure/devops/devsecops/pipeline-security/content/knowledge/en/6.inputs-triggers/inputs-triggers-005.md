# Verifying webhook source, signature, expiration, and replay protection where applicable

## Why webhooks are inputs with power to impact the pipeline

A CI/CD pipeline does not start solely from source code pushes. It can be triggered by pull requests, release tags, events from source control systems, registry webhooks, schedules, manual commands, internal APIs, or notifications from a deployment platform. Every trigger brings data into the orchestration system and can cause a runner to execute code, read secrets, build artifacts, or mutate environments.

Webhooks typically carry information about the repository, sender, event type, commit SHA, branch, tag, pull request, release status, or results from another service. If an endpoint simply accepts JSON and trusts its contents, an external party can spoof events, replay old payloads, alter data, or cause the pipeline to run in a high-privilege context. Even a webhook with a valid signature does not mean every field in the payload is safe to pass into shell commands or use as authorization.

Within **DEVSECOPS_PIPELINE_SECURITY**, protecting inputs and triggers means identifying the sender source, verifying message integrity, checking freshness where the protocol supports it, preventing duplicate processing, verifying the exact repository and application identity, and only then deciding whether to create a pipeline run. These controls protect the boundary between external systems and the CI/CD control plane.

After this lesson, readers can:

- Classify trigger sources and determine the trust level of each source.
- Explain what webhook signatures, HMAC, certificates, and application identities prove.
- Verify signatures on the exact bytes of the request body and protect verification secrets.
- Distinguish signature verification from timestamp, delivery ID, and anti-replay checks.
- Design idempotent processing to defend against duplicate and out-of-order events.
- Check repository, installation, event type, action, ref, and commit SHA before creating a pipeline run.
- Separate trusted metadata handling from executing contributor-controlled code or data.
- Build an audit trail and incident response workflow when a webhook or trigger is abused.

## 1. Mapping CI/CD trigger sources

Each trigger has a distinct origin, payload, and potential impact. Catalog them before deciding which endpoints are allowed to create pipeline runs.

| Trigger source | Typically received data | Primary risks |
|---|---|---|
| Webhook from Git hosting | Repository, sender, event, branch, tag, commit SHA, pull request | Payload spoofing, replay, wrong-repository events, running fork code |
| Webhook from package/container registry | Package, version, digest, tag, publish or scan status | Fake packages, wrong-digest events, replayed release notifications |
| Webhook from build or scan system | Run ID, artifact, check results, report URL | Spoofed scan results, mismatched artifacts, builder impersonation |
| Webhook from deployment platform | Deployment, environment, rollout state, actor | Unauthorized deployment creation or mutation |
| API or manual command | Branch, tag, ref, parameters, environment | Caller selecting risky refs or passing out-of-policy parameters |
| Scheduled run | Timestamp, workflow, periodic configuration | Running with current privileges even though code changed or secrets expired |
| Merge queue | Merge group, head/base SHA, integration candidate | Checks running on wrong SHA or bypassing merge group events |
| Trigger from another workflow | Workflow run, artifact, job results, repository | Trusting outputs from wrong source or propagating rights via untrusted workflows |

Do not lump all triggers into the same trust level. A push to a protected release branch differs from a pull request from a fork; an authenticated registry webhook differs from a callback from a public URL; a release manager's manual command differs from parameters supplied by a pull request.

For each source, document:

- The owning service sending events and the team responsible for the receiving endpoint.
- The authentication mechanism and credential rotation procedure.
- Permitted repositories, projects, tenants, or installations.
- Accepted event types and actions.
- Which data is display-only versus which data can influence the pipeline.
- Maximum privileges that the trigger can cause the pipeline to use.
- Handling for duplicates, retries, out-of-order deliveries, and verification failures.
- Logs, metrics, and alert recipients for anomalies.

## 2. Defining the trust boundary of a webhook

A webhook is a message sent by one system to an HTTP endpoint of another. The fact that an endpoint is Internet-accessible does not make payloads trustworthy. Attackers can send direct requests, replay observed requests, exploit leaked secrets, or compromise accounts on the provider side.

A processing flow can be divided into domains:

```mermaid
flowchart LR
    A[Git hosting, registry or external service] --> B[Webhook endpoint]
    B --> C[Verify transport and signature]
    C --> D[Check source, event and freshness]
    D --> E[Deduplication and store event]
    E --> F[Processing queue]
    F --> G[Policy and trigger determination]
    G --> H[CI control plane]
    H --> I[Isolated runner]
    I --> J[Artifact and audit]
    K[Secret manager] --> C
    K --> H
```

Key boundaries:

1. **Provider → endpoint:** protect the transport channel and verify the request was genuinely signed by the provider's secret or identity.
2. **Endpoint → event processor:** forward only requests that passed structural, source, event-type, and policy checks.
3. **Event → pipeline run:** check repository, ref, SHA, actor, installation, environment, and permitted rights.
4. **Control plane → runner:** create runs with least privilege, trust-appropriate runners, and no arbitrary secret injection.
5. **Pipeline → artifact/deployment:** bind the trigger to commit, workflow, run ID, and artifact digest for traceability.

A valid request at the first boundary only proves the message was created by a party holding the corresponding secret or identity and was unaltered after signing. It does not prove the sender account is uncompromised, the repository is allowed to trigger every workflow, or user-controlled fields in the payload are safe.

## 3. Authenticating the sender via signature

### HMAC and shared secrets

Many webhook platforms use HMAC to authenticate the body. HMAC combines a secret known only to sender and receiver with a cryptographic hash function such as SHA-256. The sender computes the signature over the request body; the receiver recomputes it from the exact received body and compares.

With GitHub webhooks, the `X-Hub-Signature-256` header contains the hex-encoded HMAC-SHA256 signature. The endpoint must use the webhook secret configured for that webhook to compute the signature over the raw request body. Do not parse JSON and re-serialize it before verification, because whitespace, property order, encoding, or escaping can alter bytes and cause the signature to mismatch.

General verification flow:

1. Read the raw body under the allowed size limit.
2. Extract the signature from the header in the provider's exact format.
3. Compute the HMAC over the raw body using the corresponding secret.
4. Compare signatures in constant time to prevent timing side-channel leaks.
5. Only after the signature is valid, parse the payload and apply schema, source, and policy checks.
6. Do not write secrets, tokens, or full sensitive payloads to logs.

Pseudocode example:

```text
raw_body = read_request_bytes_with_size_limit()
provided_signature = request.header("X-Hub-Signature-256")

expected_signature = HMAC_SHA256(webhook_secret, raw_body)

if not constant_time_equal(provided_signature, expected_signature):
    reject_request()

event = parse_json(raw_body)
validate_event_schema(event)
validate_repository_and_event_policy(event)
```

This describes the flow, not production-ready copy-paste code. Use a maintained HMAC library, parse signature formatting precisely, handle missing or malformed headers, and ensure your framework does not consume or mutate the body prior to verification.

### What does a signature prove?

If the HMAC is valid, the receiver has evidence that the request was generated by a party knowing the shared secret and the body was not modified after the signature was computed. However:

- HMAC does not identify which individual sent the request; anyone holding the same secret can create a valid signature.
- HMAC does not guarantee accounts on the provider side are uncompromised.
- HMAC does not self-prove that the event belongs to a repository or project the endpoint is allowed to process.
- HMAC does not prevent replay if an old request still carries a valid signature.
- HMAC does not turn fields like branch name, pull request title, or script path into safe data for execution.

Thus, a signature verifies integrity and possession of a secret, not the entire authorization decision.

### Protecting and rotating webhook secrets

Webhook secrets must be generated with a cryptographic random number generator, be sufficiently long, and be unique per integration or endpoint. Do not share one secret across all repositories or services, because a single leak widens the blast radius.

Store secrets in a secrets manager or access-controlled vault. Only the webhook verification process should read the secret; never pass it into jobs running pull request code, commit it to repositories, or log it in traces. Restrict read permissions, monitor access, and support rapid revocation.

When rotating:

1. Generate a new secret and store it securely.
2. Configure the receiver to accept both old and new secrets for a short transition window if the provider supports it.
3. Update the webhook configuration on the sender side.
4. Verify incoming requests are signed with the new secret.
5. Stop accepting the old secret once migration completes.
6. Record timestamp, operator, and affected webhooks/integrations.

Do not leave dual-secret acceptance active indefinitely. If the old secret is suspected compromised, prioritize immediate revocation and handle pending events through re-verification.

## 4. Verifying the exact body, headers, and protocol

A signature is meaningful only when the receiver verifies the exact data the sender signed. Common implementation flaws include:

- Framework parses JSON before signature middleware runs, losing the raw body.
- Endpoint verifies a single payload field instead of the entire body.
- Reading the signature from a query string or client-supplied JSON field instead of the designated header.
- Accepting missing signature headers, malformed signatures, or multiple conflicting headers.
- Using standard string comparison instead of constant-time comparison.
- Allowing oversized request bodies that exhaust endpoint memory or CPU.
- Accepting unexpected content types, encodings, or HTTP methods.
- Logging raw requests containing PII, tokens, or secrets on verification failure.

Enforce body size limits, request read timeouts, per-endpoint rate limits, and method/content-type checks. Avoid letting invalid requests consume significant resources before rejection.

Use HTTPS to protect data in transit and authenticate the receiving server. If supported, add mTLS client certificate authentication for connections between managed services. TLS/mTLS complements application-level signatures; it does not replace event, repository, and authorization checks. Reverse proxies or API gateways in front of the endpoint must preserve raw bodies, pass signature headers intact, and route requests only along controlled paths.

## 5. Checking message expiration and freshness

### Not all protocols sign timestamps

Some providers include a timestamp in a header and sign the timestamp alongside the body. The receiver can then verify the signature and enforce a time skew limit, such as accepting requests only within a few minutes per policy. Slack is an example of a protocol using timestamps in request verification. Signature calculation and header names must follow each provider's documentation.

GitHub webhooks use `X-Hub-Signature-256` to sign the body and `X-GitHub-Delivery` as a delivery identifier; do not assume a signed timestamp exists in all GitHub webhooks. When a protocol lacks a signed timestamp, the receiver cannot deduce freshness from HMAC alone. In that case, use delivery IDs against duplicate processing, record server-side receipt timestamps, and apply stale-event policies based on other trusted data where possible.

### Time windows

When a provider signs timestamps, check:

- Whether the timestamp is present and validly formatted.
- Whether the timestamp falls within the allowed window relative to synchronized server time.
- Whether the timestamp is genuinely covered by the signature per protocol.
- Whether the request exceeds maximum skew.
- Whether server clocks use NTP synchronization with alerting for significant drift.

An overly wide window invites replay; an overly narrow window drops legitimate events due to network latency, retries, or clock skew. Choose limits based on provider SLA and observed latency. If requests are rejected due to stale timestamps, establish a retry or fresh-delivery workflow rather than arbitrarily widening the window.

### Business expiration differs from timestamps

An event may be validly signed and protocol-fresh yet still business-obsolete. For instance, a release tag may have been revoked, a pull request closed, an environment approval expired, or a commit no longer a merge candidate. Therefore, beyond timestamps, query current resource state via trusted APIs before high-impact actions.

Do not rely solely on a client-supplied timestamp inside the JSON payload for freshness. Payload time is only authenticated if the signature explicitly covers it; receipt time must be recorded by your own system.

## 6. Replay protection, duplicates, and idempotent processing

### What is replay?

Replay occurs when a previously sent valid request is resent. Because the signature on the old body remains valid, checking HMAC alone cannot stop repeated requests. Replay can cause pipelines to re-run, publish duplicate artifacts, trigger multiple deployments, send duplicate notifications, or exhaust resources.

Duplicate deliveries also occur benignly when providers retry after endpoint timeouts or error responses. Not every repeated request is an attack. Systems must handle both legitimate retries and malicious replays safely.

### Delivery IDs and idempotency keys

If the provider supplies a unique delivery ID, store that ID with source, event type, repository, and receipt time. With GitHub, `X-GitHub-Delivery` is a UUID identifying each webhook delivery. Use this ID to detect re-sent deliveries.

A straightforward workflow:

1. Verify the signature first.
2. Check that the delivery ID exists and is validly formatted.
3. Insert an event record with state `received`/`processing`/`completed`.
4. Enforce a unique constraint on provider and delivery ID so two concurrent requests are not both treated as new.
5. If the delivery ID is already completed, return an idempotent response without creating a new pipeline run.
6. If currently processing, do not launch another worker for the same event; let the active worker finish.
7. If prior processing failed, retry per policy with recorded state and attempt count.

If the provider lacks a delivery ID, build an idempotency key from stable business identifiers such as provider, repository ID, event type, action, object ID, commit SHA, and sequence/version if available. Do not arbitrarily hash payloads as a unique key if identical valid content can appear across independent deliveries. Define clearly what constitutes the same action.

### Concurrency and transactions

Deduplication is safe only if checking and recording the event is atomic. A "read whether ID exists, then insert" pattern suffers race conditions when two requests arrive simultaneously. Use database unique constraints or insert-if-absent operations. Only the worker owning the event record proceeds with execution.

Do not hold HTTP requests open throughout a build. After verifying and durably persisting the event, the endpoint can return an acceptance response while workers process the queue by state. If enqueueing fails, do not return false success causing the provider to stop retrying while the event is lost.

### Idempotency at the final action

Delivery deduplication is insufficient if the same intent arrives under different delivery IDs. For instance, two distinct events might both request deploying a digest to an environment. Deployment actions need independent idempotency keyed on business attributes like application, environment, artifact digest, and release intent ID.

Before executing the action, check current state and confirm whether the action already occurred. Record run ID, artifact digest, environment, and outcome. Retries should resume or verify the prior result rather than accidentally creating another release.

## 7. Preventing out-of-order events

Webhooks are often retried or processed asynchronously, so arrival order does not necessarily match occurrence order. An older update event may arrive after a newer one. If the pipeline applies the stale event as the latest state, it may revert valid state or trigger obsolete workflows.

Example: a registry sends a package-published event, followed by a package-revoked event. Due to network delay, the revocation arrives first and the older publish arrives second. If the consumer relies solely on arrival order, it might mark the revoked version as available.

Measures:

- Use sequence numbers, resource versions, or signed timestamps if provided and defined by the provider.
- Store the object's current state alongside the applied version/sequence.
- Apply an event only if it is newer per reliable provider rules.
- For unordered events or unverifiable freshness, query current state from the provider's API prior to sensitive actions.
- Treat events as "a change occurred requiring inspection" signals rather than always treating payloads as authoritative final state.
- Log late-arriving events, skips, or reprocessed events along with decision rationale.

Do not rely on server receipt time to infer business order if providers delay deliveries. Understand each event type's semantics and the authoritative source for current state.

## 8. Verifying source, repository, and application identity

Once the signature is valid, verify the request belongs to an integration permitted to trigger the pipeline. One valid secret might cover multiple repositories or event types; if an endpoint is shared, check specific scope.

Fields to verify depending on provider:

- Expected provider or issuer.
- Repository ID/project ID/tenant ID and owning organization.
- App ID, installation ID, client ID, or workload identity.
- Permitted event type and action.
- Sender/actor ID and actor permissions if the action depends on user rights.
- Ref type, branch/tag, commit SHA, and pull request state.
- Permitted environment or deployment target.
- Artifact digest, package name/version, and source registry.
- Workflow ID, run ID, conclusion, and builder identity when events come from another CI system.

Prefer immutable provider IDs over display names. Repositories can be renamed or transferred; names can be reclaimed. When policies use names, verify them alongside IDs and current ownership.

### GitHub Apps and installations

When integrating with a GitHub App, verify the installation has access to the requested repository and the App ID matches the registered integration. Installation tokens should be generated on demand, short-lived, and scoped only to needed permissions. Do not trust payloads simply because they contain an expected App or repository name; verify identity via webhook signatures, App configuration, and GitHub APIs when needed.

If an App is installed across multiple repositories, verify webhooks to ensure the event belongs to an installation/repository authorized for the specific workflow. Avoid a single broad webhook endpoint relying on unverified repository names from payloads.

### Events from external services

For registries, scanners, or deployment platforms, verify issuer, tenant/project, resource ID, and service account identity. If the service supports signed JWTs or certificate-based identities, verify issuer, audience, subject, expiration, and signature against trusted metadata/public keys. Audience checks prevent tokens issued for one service from being replayed against another endpoint.

Do not invent JWT verification rules. Follow exact provider-allowed algorithms, check key ID, issuer, audience, expiration, not-before, and key rotation. Reject disallowed algorithms, unknown keys, or expired tokens. Never accept public keys or issuer URLs supplied by the request itself unless already in trusted configuration.

## 9. Validating schema and payload content

A valid signature protects body integrity, yet payloads can still contain end-user-controlled data. For example, a pull request webhook can carry contributor-authored titles, descriptions, branch names, file paths, comments, and commit messages. Someone can generate a legitimately signed payload containing malicious strings simply by exercising their account permissions to trigger an event.

Therefore, after signature verification:

- Parse against a defined schema; reject missing required fields, wrong data types, or abnormal structures.
- Check event type and action against an allowlist; do not use one generic handler for all events.
- Limit string length, array element counts, JSON depth, and body size.
- Normalize ref, SHA, ID, and digest formats before comparison.
- Never pass titles, branch names, package names, or comments into shell commands, SQL, file paths, or workflow expressions.
- Escape or pass data as validated input; never concatenate payload strings directly into commands.
- Do not fetch URLs supplied by payloads without allowlists, host verification, redirect controls, and SSRF protection.
- Do not trust report or artifact URLs solely because the webhook is signed; verify storage origin and digest before downloading.

If a payload has unknown fields, log a sanitized record for investigation without automatically expanding privileges or actions based on unsupported fields. Manage schema versions; when providers add fields, handle compatibility without bypassing security checks.

## 10. From event to pipeline run decision

Not every valid event should create a pipeline run. A policy engine or orchestration layer must determine allowed actions.

Example conditions:

| Condition | Potentially allowed action | Actions to restrict |
|---|---|---|
| Pull request from fork | Run isolated tests with read permissions | Reading secrets, registry write, deploy |
| Push to protected branch | Run build/scan per policy | Using production rights before passing gates |
| Valid release tag | Create release candidate from verified commit | Trusting mutable tags without checking SHA |
| Merge queue event | Run checks on merge group SHA | Reporting status to a different head SHA |
| Registry publish event | Verify package/version/digest and run scans | Auto-promoting package to production on event alone |
| Manual command | Run permitted workflow after verifying actor and inputs | Letting caller freely pick environments or credentials |

The decision layer should produce a trigger record containing: provider, repository/project ID, event ID, event type, action, actor ID, ref, commit SHA, installation ID, timestamp received, verification outcome, policy version, and final decision. Trigger records enable auditing why pipelines started.

User-provided parameters must be validated against allowlists. For example, a manual command might allow choosing `staging` or `production`, yet permission to select `production` must be checked separately against actor, approvals, and release policy. Never use a caller-supplied environment string directly to pick secrets or credentials.

## 11. Separating event metadata from untrusted code execution

Pull request webhooks often require pipelines to check contributor code. That code can modify build scripts, tests, dependencies, or workflows. A webhook signature only confirms the event came from the platform; it does not make pull request content trustworthy.

A secure architecture separates:

- **Webhook receiver:** verifies signature, event, repository, installation, delivery ID, and saves the trigger record.
- **Policy dispatcher:** decides whether the event may run, which workflow is permitted, and what privilege level applies.
- **Untrusted execution job:** runs tests on ephemeral runners, minimal read permissions, zero release secrets or credentials.
- **Trusted release job:** runs only post-review/merge using trusted release configurations.
- **Deployment job:** verifies artifact digest, provenance, approvals, and dedicated deployment identity.

Never pass raw webhook payloads into shells or runners as scripts. Forward only verified, normalized fields. For jobs running untrusted code, never supply webhook receiver tokens, installation tokens, signing keys, or deploy credentials. If results must be shared across jobs, use identified artifacts or data and verify provenance.

Be especially cautious with triggers that run workflows from the target branch while operating on pull request code. In GitHub Actions, `pull_request_target` runs in the base repository context; if the workflow checks out or runs pull request code in a job with secrets or write access, it can create a privilege escalation path. Use `pull_request` for untrusted code testing or separate trusted metadata operations from candidate code execution. Use `pull_request_target` only for safe metadata tasks, never checking out or running pull request code.

## 12. Controlling manual, scheduled, and workflow-to-workflow triggers

Webhooks are not the only source needing verification. Manual triggers, schedules, and chained workflows can also open paths to elevated privileges.

### Manual triggers

- Authenticate callers via platform identity; do not trust usernames passed in inputs.
- Authorize per workflow, repository, and environment.
- Validate refs/tags/commit SHAs; prevent free-form inputs from selecting unauthorized branches or URLs.
- For production, require approvals or protected environments and log actor/approvers.
- Restrict who can submit sensitive inputs and never print secret-bearing inputs to logs.

### Scheduled triggers

- Scheduled workflows should run on reviewed configurations and protected branches.
- Check current secrets, tokens, and rights; schedules should not retain revoked credentials.
- Monitor schedule and workflow file changes.
- Avoid using schedules to auto-deploy artifacts merely because a new version exists without passing gates.

### Workflows calling other workflows

- Verify source repository, workflow identity, run ID, commit SHA, and artifact digest.
- Restrict caller and callee rights; never pass broad tokens via inputs or outputs.
- Do not trust a `success` status from another workflow without verifying source and mandatory jobs.
- Pin reusable workflows to immutable revisions whenever possible.
- Handle cases where workflows are called from forks or lower-trust repositories.

### Triggers from registries or scanners

- Verify service identity and resource ID.
- Reconcile packages, artifact digests, and reports with internal builds.
- Do not treat a "scan completed" event as proof of passing without reading results and policies.
- If reports are fetched via URL, check host/identity, enforce size limits, and verify digests/signatures.

## 13. Example webhook processing policy

The example below is **policy pseudocode**, not an executable configuration for a specific platform:

```yaml
webhook_endpoint:
  accepted_provider: source_control
  authentication:
    method: hmac_sha256
    verify_raw_body: true
    constant_time_compare: true
    secret_source: secret_manager
  request_limits:
    max_body_size: bounded
    timeout: bounded
  freshness:
    signed_timestamp_required_if_provider_supports: true
    max_clock_skew: provider_specific
  replay_protection:
    delivery_id_required_if_available: true
    unique_key: provider_and_delivery_id
    idempotent_processing: true

event_policy:
  allowed_repositories:
    - repository_id: approved_repository_id
      allowed_events:
        - pull_request
        - push
        - release
  pull_request:
    fork_trust: untrusted
    runner_pool: ephemeral_untrusted
    secrets: none
    permissions:
      repository_contents: read
      package_registry: none
      deployment: none
  release:
    require:
      - protected_tag
      - reviewed_commit
      - verified_artifact_digest
      - release_approval

audit:
  record:
    - provider
    - repository_id
    - installation_id
    - event_id
    - event_type
    - actor_id
    - commit_sha
    - received_at
    - verification_result
    - policy_version
    - decision
```

This model shows that signature verification, freshness, deduplication, event policy, and runner privileges are distinct stages. An endpoint can verify HMAC correctly yet still reject the event because the repository is unauthorized, the event type is outside the allowlist, or the actor lacks authority to request the action.

## 14. Analysis scenario: replayed release webhook

Suppose a valid webhook notifies that a release tag was created. The endpoint verifies the signature properly and launches the packaging workflow. Later, the exact same request is resent multiple times due to retries or attacker replay. If the system checks only HMAC, every receipt creates a new pipeline run, uploads duplicate artifacts, or triggers multiple deployments.

**Assets at risk:** release integrity, artifact registry, deployment rights, and audit trail.

**Attack path:** valid request captured → endpoint HMAC verification still passes → no delivery ID or idempotency check → multiple pipeline runs created → release/deploy jobs repeat or create ambiguous audit state.

**Indicators to watch for:** duplicate delivery IDs appearing; multiple run IDs for the same repository/tag/commit within a short span; duplicate artifact digests or release records written; events received after a release was revoked.

**Preventive controls:** verify signatures over raw bodies; persist delivery IDs with unique constraints; use idempotency keys for release intents; check current tag/commit state; require artifact digests and approvals; reject stale events overwriting newer state.

**Response if it occurred:** halt duplicate runs from promoting/deploying; determine which runs completed and which digests were produced; inspect environments for repeated mutations; revoke credentials if compromise is suspected; preserve events/logs; evaluate current release state and re-run required actions idempotently.

If the provider does not supply signed timestamps, freshness of old requests cannot be determined via HMAC alone. Delivery IDs, current business state, and idempotency keys are essential control layers.

## 15. Input monitoring and auditing

Every received webhook or trigger needs a record sufficient to answer: who sent it, via which provider, for which repository, what event, was the payload verified, is the event fresh, was it already processed, which policy decided, and which pipeline run was created?

An audit record should correlate:

provider → repository/project ID → App/installation → delivery/event ID → event type/action → actor → ref/commit SHA → received timestamp → signature/freshness result → dedup result → policy version → pipeline run ID → outcome

Monitor and alert on:

- Missing, invalid signatures, or signatures generated with retired secrets post-rotation.
- Requests from unauthorized repositories, installations, issuers, or audiences.
- Duplicate delivery IDs, stale events, out-of-window timestamps, or out-of-order events.
- Unusual spikes in webhook volume, oversized bodies, or high failure rates.
- Valid events requesting unauthorized refs, tags, environments, or artifacts.
- One event spawning multiple pipeline runs or runs lacking a matching trigger record.
- Changes to webhook URLs, secrets, App installations, permissions, or event allowlists.
- Pipelines triggered by new actors or integrations.

Logs must be protected from tampering/deletion by webhook receiver and pipeline run identities. Never store shared secrets, tokens, full signatures unnecessarily, or payloads holding sensitive data. Store digests of raw bodies alongside event IDs to aid reconciliation without retaining full content indefinitely.

## 16. Responding when webhook or trigger abuse is detected

When webhook spoofing, replay, or credential leakage is suspected:

1. **Block impactful actions:** pause affected triggers or workflows, halting promotions/deployments from related events.
2. **Preserve evidence:** retain needed headers, delivery IDs, sanitized bodies, receipt timestamps, verification results, queue logs, and pipeline run IDs.
3. **Determine scope:** identify affected endpoints, providers, repositories, installations, secret versions, event types, and time windows.
4. **Revoke or rotate credentials:** rotate webhook secrets, App tokens, or certificates; check where credentials may have been read.
5. **Triage events:** distinguish forged requests, replays, valid retries, stale events, and valid events requesting out-of-policy actions.
6. **Assess pipeline impact:** check which runners executed, which secrets were issued, which artifact digests were created, and which environments changed.
7. **Recover:** reprocess events only after verifying origin, current state, and idempotency; launch fresh pipeline runs from verified commits/artifacts if needed.
8. **Update controls:** narrow allowlists, fix dedup/freshness logic, enhance audits, and run tabletop exercises.

Do not delete events or queue records before preserving evidence. If an endpoint must be shut down urgently, document the time and impact on legitimate pending events. When an App credential is compromised, evaluate rights across all repositories/installations accessible to that App.

## 17. Checklist for reviewing webhooks and triggers

- [ ] All trigger sources are inventoried: webhooks, APIs, manual, schedules, merge queues, and workflow-to-workflow.
- [ ] Every endpoint has an owner, provider, repository/project scope, and event allowlist.
- [ ] HTTPS is enabled; mTLS is considered for appropriate service connections.
- [ ] Signatures are verified strictly per protocol over the raw request body.
- [ ] Signature checks use constant-time comparison and reject missing/malformed headers.
- [ ] Secrets are unique per integration, stored in a secrets manager, and covered by rotation procedures.
- [ ] Timestamps are used for freshness only when signed per protocol; server clocks are synchronized.
- [ ] Delivery IDs or idempotency keys are persisted durably with unique constraints.
- [ ] Duplicates, retries, concurrent deliveries, and out-of-order events are handled.
- [ ] Repository ID, App/installation, event type, action, actor, ref, and commit SHA are verified.
- [ ] Payloads undergo schema, size, data type, and allowlist validation prior to use.
- [ ] Contributor-controlled data is never concatenated directly into shells, SQL, paths, or workflow expressions.
- [ ] URLs inside payloads are controlled to prevent SSRF, untrusted redirects, and fake artifact downloads.
- [ ] Pull requests from forks run on isolated runners without secrets or release privileges.
- [ ] Production triggers require actors, approvals, environments, and artifact digests satisfying policy.
- [ ] Every pipeline run links back to a trigger record and audit event.
- [ ] Alerts exist for invalid signatures, replays, unexpected events, credential changes, or anomalous trigger volumes.
- [ ] Playbooks exist to revoke secrets, isolate events, stop pipelines, and identify impacted artifacts/environments.

## Conclusion

Webhooks and triggers are entry points to the CI/CD control plane. Signature verification helps prove requests came from a party holding the trusted secret or identity and bodies were unaltered; verifying source, repository, event, action, and SHA determines whether requests fall within permitted scope; signed timestamps or delivery IDs support freshness and anti-replay per protocol capabilities; idempotency ensures retries do not duplicate actions; and schema validation plus policies keep untrusted data bounded.

No single check suffices to secure the entire flow. A validly signed webhook still needs authorization and content checks; a fresh event can still arrive out of order; an authenticated request can still carry user-controlled branch names or pull request titles. Only when every verification layer executes before the pipeline receives privileges does a trigger become an auditable, controllable input.

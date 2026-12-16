# Designing Webhooks and Preventing Build Trigger Loops

In contract testing workflows, a consumer can publish a new Pact to the Pact Broker. The Broker sends a webhook to the provider's CI to request verification of that contract. Provider CI runs the Pact verifier and then publishes the verification result back to the Broker. This is a useful automated flow: the consumer gets early feedback without waiting for a new provider commit.

However, if webhooks are configured too broadly, the build's own output can trigger the next build. For example: consumer publishes Pact → Broker webhook runs provider build → provider publishes verification result → another webhook runs provider build again → the new job publishes results again. A similar loop occurs when CI commits generated files, updates versions, or writes deployment metadata and that commit re-triggers the pipeline.

This lesson belongs to the **CI/CD** chapter of the module on practicing Java/Spring contract testing with Pact, Pact Broker, and Spring Cloud Contract. The focus is designing event-driven webhooks for provider verification, distinguishing actionable events from recording events, preventing triggers from looping back to their source, handling retries/duplicates, controlling concurrency, securing receivers, and ensuring release gates have accurate evidence. The goal is **fast, traceable feedback without infinite build loops**.

## 1. What problem do webhooks solve in contract testing?

If provider CI only runs on commits, a new Pact published by a consumer might wait until the next provider build to be verified. Webhooks allow the Broker to proactively notify on a contract-related event so the provider pipeline starts early.

Basic flow:

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant W as Webhook receiver
    participant P as Provider CI
    participant V as Pact verifier

    C->>B: Publish consumer Pact
    B->>W: Event: contract requires verification
    W->>P: Dispatch verification job
    P->>V: Verify selected Pact on provider build
    V-->>P: PASS / FAIL
    P->>B: Publish verification result
    B-->>P: Result stored
```

Webhooks do not replace the Pact Broker or the Pact verifier. They are a **notification and job-initiation mechanism**:

- The Broker stores Pacts, participant versions, branches, and verification records.
- The webhook notifies an external system that an event occurred.
- The receiver authenticates the request, filters the event, and translates it into a CI job.
- The provider verifier runs interactions against the provider.
- Provider CI publishes results linked to the actual provider version.

A successful HTTP response from the receiver only proves the request was received or accepted for processing. It does not prove the Pact was downloaded, provider tests ran, or verification passed.

## 2. Identifying events that can cause loops

A webhook subscription should be chosen by **the job's purpose**, not merely "whenever anything changes in the Broker."

Events that may appear in workflows (exact names and conditions vary by Pact Broker/PactFlow version and configuration):

| Event group | Meaning | Should it launch provider verification? |
|---|---|---|
| Pact/contract published or requires verification | New consumer contract or version needs provider feedback | Usually yes, if right provider and policy |
| Contract content changed | Pact content for a participant pair changed | Possibly yes; filter by provider/pair |
| Provider verification result published | Provider just recorded PASS/FAIL for a Pact | Usually do not re-trigger the same verification |
| Deployment/release recorded | A version was deployed or released | Usually serves selection/release policy; do not re-run provider tests by default |
| Webhook delivery/test event | Testing receiver configuration | Do not run real verification |
| Administrative or metadata events | Branch/tag/environment or config changed | Run only when workflow explicitly requires it |

Actual event names, template variables, and payloads must come from the documentation/configuration of your deployed Broker. Do not assume every Pact Broker version emits the exact event names or payloads shown in examples here.

### 2.1. Distinguishing source events from feedback events

In consumer-driven flows:

- **Trigger source:** consumer publishes a Pact/version needing provider verification.
- **Feedback result:** provider publishes a verification result.
- **Release step:** pipeline records deployment/release after the application is actually deployed.

If a single webhook subscription listens to both source events and feedback events, a provider result can re-trigger the very job that produced it. Design an allowlist accepting only events that genuinely warrant creating a verification job.

## 3. How do build loops form?

### 3.1. Loop from listening to verification results

A misconfiguration may look like:

```text
1. checkout-service publishes Pact
2. Broker sends "Pact published" webhook
3. catalog-api CI runs provider verification
4. catalog-api CI publishes verification result
5. Broker sends "verification published" webhook
6. Same receiver treats this event as a reason to run provider verification
7. catalog-api CI publishes verification result again
8. Return to step 5
```

The job may make no code changes yet keep consuming runners, fetching Pacts, writing logs, and publishing duplicate results. If CI mints a new application version per job, the system can even generate a stream of meaningless versions.

### 3.2. Loop from the consumer re-publishing Pacts

Another loop:

```text
Consumer build
  -> run Pact tests
  -> publish Pact
  -> webhook starts provider build
  -> provider build triggers downstream consumer build
  -> consumer build runs Pact tests
  -> publish same Pact again
  -> webhook starts provider build again
```

The flaw is that the consumer build was triggered by a provider result yet still runs the publication step as if a new contract existed. If event subscriptions fail to distinguish content changes from result publications, or the consumer pipeline unconditionally re-publishes artifacts, the system can loop.

### 3.3. Loop from CI self-commits

Some pipelines update version files, badges, generated metadata, or status commits after builds:

```text
CI build
  -> writes generated file
  -> bot commits to same repository
  -> push event starts CI
  -> CI writes generated file again
  -> bot commits again
  -> ...
```

Not every generated commit is bad; however, if content changes every run or bot commits are unfiltered, pipelines can continuously re-trigger themselves.

### 3.4. Loop from deployment events

If a webhook runs verification when a deployment is recorded, while the verification job itself deploys a service or writes another deployment record, the event can return to the receiver. Deployment recording should be the output of a release pipeline after a successful deploy; it must never accidentally become the trigger to run that same release pipeline again.

## 4. Event flow diagram with anti-loop guards

A safe design separates **event ingestion**, **job dispatch**, **verification**, and **result publication**:

```mermaid
flowchart TD
    A["Pact Broker event"] --> B["Webhook receiver"]
    B --> C["Authenticate + validate payload"]
    C --> D{"Event type allowed?"}
    D -->|No| X["Acknowledge and ignore"]
    D -->|Yes| E["Resolve provider + Pact reference"]
    E --> F["Check idempotency key"]
    F --> G{"Already processed or running?"}
    G -->|Yes| H["Deduplicate / return accepted"]
    G -->|No| I["Enqueue bounded verification job"]
    I --> J["Pin provider build + verify Pact"]
    J --> K["Publish verification result"]
    K --> L["Audit completion; no self-trigger"]
```

Key guards:

1. **Event allowlist:** only appropriate events may create provider jobs.
2. **Participant/pair filter:** accept only events belonging to providers managed by the receiver.
3. **Idempotency:** the same event/contract/provider build never spawns infinite jobs.
4. **Correlation:** store the link between the source event and the job/result.
5. **Pinned build identity:** jobs run against a deterministic provider artifact/version.
6. **No self-trigger:** events produced by verification results or deployment steps do not feed back into the same subscription.
7. **Concurrency limit:** cap concurrent jobs per provider/resource.
8. **Dead-letter/reconciliation:** handle failed or missed events without infinite retries.

## 5. Choosing the right webhook subscription and filters

A receiver should typically accept only events meaningful to its workflow. For example, provider `catalog-api` needs to react to new Pacts where it is the provider. The receiver should check:

- Event type is in the allowlist.
- Provider participant is `catalog-api`.
- Consumer participant is within the scope managed or permitted for verification by the provider team.
- Contract reference/Pact URL originates from the trusted Broker.
- Consumer version/branch is valid and non-empty.
- Event has not already been processed and no job is already running for the same target.
- Event is not a verification result just published by the provider job itself.

Do not rely solely on the event name in the payload. Authenticate the request source before trusting participant/version fields.

### 5.1. Example policy for a provider webhook

A conceptual policy:

```yaml
webhookPolicy:
  provider: catalog-api
  allowedEventTypes:
    - contract-requiring-verification
  ignoredEventTypes:
    - provider-verification-published
    - deployment-recorded
  allowedBrokerHosts:
    - broker.example.internal
  maxConcurrentJobs: 3
  deduplicateBy:
    - provider
    - pactReference
    - providerBuildVersion
```

This is **pseudo-YAML describing receiver policy**, not a Pact Broker configuration schema. Replace event names with actual events emitted by your Broker version. If the Broker lacks distinct event types like those illustrated, the receiver must filter via event metadata/dedicated routes and inspect conditions carefully.

### 5.2. One subscription per provider or a shared subscription?

| Organization style | Advantages | Risks/conditions |
|---|---|---|
| Dedicated webhook per provider | Clear permissions, routing, and logs; easy scope limits | More configurations to manage |
| Shared receiver routing by provider | Fewer endpoints and reused logic | Needs strict allowlists, authorization, and rate limits |
| One umbrella job for all providers | Easy initial setup | Runs too broadly, hard to deduplicate, creates coupling |

If an organization has many providers, a shared receiver can be useful but must route by authenticated participant. Never let the payload dynamically choose arbitrary repositories/CI projects; that can become an unauthorized pipeline execution vector.

## 6. Idempotency: one event should create at most one logical job

Webhook deliveries can retry if the receiver times out or the Broker misses an acknowledgement. Therefore, the receiver must handle duplicates safely.

An idempotency key can combine:

```text
event type
+ Pact/contract reference or content digest
+ consumer application version
+ provider participant
+ provider build version (when pinned)
```

Example:

```text
contract-requiring-verification
| checkout-service
| c101
| catalog-api
| pact-digest-7f3a
| provider-build-p205
```

This is an example business key, not a default field/key emitted by the Pact Broker. You can use a delivery ID if the Broker provides one and guarantees uniqueness; otherwise, construct the key from stable event data.

### 6.1. Distinguishing duplicate delivery from new verification

- **Duplicate delivery:** same event re-sent due to timeout/retry; no need to create a second logical job if the first was accepted.
- **New Pact version, identical content:** may still be an application version needing evaluation under release policy; do not skip automatically just because the digest matches.
- **New Pact content:** requires verification per policy.
- **New provider build:** may require re-running verification on the new provider version, even if Pact content is unchanged.
- **Manual rerun:** may intentionally create a new job for investigation, but must record a separate reason and correlation ID.

Do not use only the Pact digest as the idempotency key if the goal is verifying each provider application version. Conversely, do not rely solely on a delivery ID if the same event is re-emitted under a new delivery ID for the same logical work.

### 6.2. Persisting idempotency state durably

The receiver can store event/job states in a database or deduplicating queue. Example states:

```text
RECEIVED -> VALIDATED -> QUEUED -> RUNNING
         -> SUCCEEDED
         -> FAILED
         -> RETRYABLE
         -> DEAD_LETTER
```

Do not store idempotency keys solely in a single pod's memory if the receiver runs multiple replicas or can restart. Two replicas could receive the same event concurrently and both enqueue jobs. Use unique constraints/atomic inserts or queue semantics so only one request wins dispatch ownership.

## 7. Correlation IDs enable traceability without re-triggering

Each source event should have a correlation identifier. The receiver passes this ID to the CI job, logs, and audit results:

```text
sourceEventId: evt-abc
correlationId: pact-catalog-checkout-c101
ciRunId: build-9821
providerVersion: p205
pactReference: trusted-reference
result: PASS
```

The correlation ID links steps:

- Which Broker event created the job?
- Which job ran which Pact?
- Which provider build/version was tested?
- Which verification result was published?
- If the job retried, which run was it retrying?

A correlation ID **is not a trigger** and must not be emitted back to the Broker as metadata that generates a new event. It is traceability data, not a signal to run builds.

### 7.1. Do not use CI run numbers as application versions

A CI run ID can serve as a job identifier, but the provider application version should be an immutable build identity aligned with release policy (such as Git SHA or artifact digest). Two retries of the same build must not accidentally become two different application versions when the artifact is unchanged.

## 8. Handling retries, timeouts, and queues

The receiver should not hold an HTTP connection open for the entire duration of provider verification. Builds can take several minutes or longer. A common pattern:

1. Authenticate the request.
2. Validate the event and idempotency.
3. Durably persist/enqueue the job.
4. Return HTTP 2xx/202 per receiver semantics.
5. Worker processes the job asynchronously.
6. Retry transient errors up to a limit.
7. Move unrecoverable errors to a dead-letter queue.
8. Run a reconciliation job to catch accepted events that never finished.

### 8.1. Retry only recoverable errors

| Error | Action |
|---|---|
| Broker temporarily unavailable | Retry Pact download with backoff |
| CI dispatcher timeout, unsure if job was created | Look up by idempotency/correlation before re-dispatching |
| Provider runner temporarily out of capacity | Requeue with bounded limit |
| Pact reference missing/invalid | Fail event, do not retry infinitely |
| Verification mismatch | Record FAIL; do not retry infinitely as this is a test outcome |
| Credentials revoked/403 | Halt and alert on configuration/permissions |
| Broker publish result 503 | Retry publishing the same result/version after checking state |
| Build cancelled by newer commit | Mark cancelled/superseded per policy, do not alter old job's version |

Use exponential backoff and jitter for infrastructure errors. Set maximum retry counts, event expiration times, and dead-letter handling. **Never retry a Pact mismatch as if it were a network glitch.**

### 8.2. HTTP acknowledgement must reflect event persistence

If the receiver returns 200 before saving and enqueuing the event, the process could crash immediately afterward and drop the event. Only return a success acknowledgement after durable persistence or successful enqueueing. `202` is commonly used for accepted asynchronous work; exact codes depend on the receiver/Broker contract.

## 9. Designing a receiver with Spring Boot

A Spring Boot webhook receiver can combine a thin controller with a policy-handling service. Skeleton example:

```java
@RestController
@RequestMapping("/webhooks/pact")
class PactWebhookController {

    private final PactWebhookService service;

    PactWebhookController(PactWebhookService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<Void> receive(
            @RequestHeader("X-Webhook-Token") String token,
            @RequestBody PactWebhookEvent event) {

        service.accept(token, event);
        return ResponseEntity.accepted().build();
    }
}
```

This illustrates an **organization-defined token header**, not a claim that Pact Broker sends this exact header name by default. Actual header/authentication configuration must match the Broker webhook template and receiver security policy.

Service layer:

```java
@Service
class PactWebhookService {

    private final WebhookAuthenticator authenticator;
    private final EventPolicy policy;
    private final WebhookInbox inbox;

    PactWebhookService(
            WebhookAuthenticator authenticator,
            EventPolicy policy,
            WebhookInbox inbox) {
        this.authenticator = authenticator;
        this.policy = policy;
        this.inbox = inbox;
    }

    void accept(String token, PactWebhookEvent event) {
        authenticator.verify(token);

        if (!policy.isAllowed(event)) {
            return;
        }

        // Persist event durably with a unique idempotency key.
        // A separate worker will dispatch CI after transaction commit.
        inbox.storeIfAbsent(event);
    }
}
```

The snippet omits schema validation, error mapping, auditing, and persistence implementation. Design highlights:

- The controller does not directly invoke shell commands or run Gradle.
- Authentication occurs before trusting the payload.
- Policy filters events/providers.
- The inbox persists durably and deduplicates.
- The worker dispatches CI asynchronously after the event is committed.

### 9.1. Never concatenate payloads into shell commands

A dangerous bug:

```java
String command = "trigger-build --branch " + event.branch();
Runtime.getRuntime().exec(command);
```

Branch names or request fields could contain characters altering the command. Beyond command injection risks, the receiver would also grant the request arbitrary branch/repository selection.

Use CI APIs/SDKs with validated arguments and fixed mappings from provider participant to pipeline/project. If invoking a process is unavoidable, pass separated argument arrays, never build a shell string from payloads, and restrict executable and working directory.

## 10. Authenticating and protecting the webhook endpoint

A webhook receiver can incur CI compute costs and trigger Broker access. Protect it like a critical internal API.

Control layers:

1. **TLS:** accept HTTPS only via trusted endpoints.
2. **Authentication:** secret/token, signature, or mechanism supported by the Broker.
3. **Authorization:** events may only trigger allowlisted providers/projects.
4. **Payload validation:** schema, field lengths, enum values, version format.
5. **Replay protection:** timestamp/signature/delivery ID if protocol supports it.
6. **Rate limiting:** cap requests and job creation.
7. **Network policy:** restrict callers to Broker or approved gateways where possible.
8. **Secret management:** never hardcode tokens in source or logs.
9. **Audit:** log actor/source/event type and outcome without storing secrets/PII.

If using HMAC signatures, verify the signature over the **raw request body** using the exact algorithm and header the sender actually supports; do not assume the Broker provides a specific signature header automatically. If the Broker only supports shared secret/header auth, configure the receiver accordingly and add network restrictions.

### 10.1. Pact URLs and SSRF

Payloads may include a Pact URL or contract reference. Never fetch an arbitrary URL supplied by the request. Risks include:

- URLs pointing to localhost/metadata services.
- URLs pointing to internal hosts outside the Broker.
- Redirects to untrusted addresses.
- URLs containing query-string tokens leaked into logs.

Resolve contracts through the configured Broker base URL, enforce host allowlists, and verify participant/version. If the API/tool requires passing a URL directly, accept only URLs belonging to the configured Broker origin.

### 10.2. Least-privilege CI permissions

A webhook-triggered job usually only needs:

- Read Pacts/contracts from the Broker.
- Check out/build the provider repository at a defined commit.
- Run tests.
- Publish provider verification results.
- Post status/logs back to CI.

It does not inherently need permission to deploy production, push to repositories, administer the Broker, or read all organizational secrets. Separating credentials by role limits damage if the endpoint is abused.

## 11. Preventing loops from CI commits or bot updates

Some CI providers create automated commits: updating versions, changelogs, generated sources, badges, or metadata. Those commits trigger push workflows.

Controls:

- Do not commit build outputs if they can be regenerated in CI.
- If a bot must commit, use a clearly identifiable author/bot identity.
- Filter bot-authored push events when they only touch generated/metadata files.
- Do not ignore all bot commits if the bot also creates important release/version commits.
- Run publication only when contract sources or relevant consumer code change.
- Never let a verification job modify the source/branch it is verifying.
- When updating status files, separate metadata aggregation workflows from contract verification workflows.

**Illustrative** GitHub Actions policy example:

```yaml
on:
  push:
    branches:
      - main
    paths:
      - "src/**"
      - "build.gradle"
      - "gradle/**"
      - "contracts/**"
jobs:
  verify:
    if: github.actor != 'contract-bot'
```

This is not a one-size-fits-all policy for every repository: ignoring every bot commit could skip a release created by the bot. Prefer targeted filtering by **event, actor, and paths**. If a bot updates version sources that genuinely affect the application build, ensure a dedicated release workflow verifies them.

### 11.1. Distinguishing bot commits from webhook events

Bot commits and Broker webhooks are two separate trigger channels. Filtering an actor on GitHub does not stop events from the Pact Broker. Conversely, a receiver with a strict allowlist does not prevent a pipeline from re-running due to push commits.

Create a trigger table for every workflow:

| Workflow | Allowed triggers | Triggers to ignore or handle separately |
|---|---|---|
| Consumer Pact publish | Consumer source/test/contract changes | Provider verification results, generated metadata-only commits |
| Provider webhook verification | Pact events needing provider verification | Verification results from the job itself, unrelated deployment events |
| Provider regular verification | Provider code/PR/release/schedule | Bot commits changing only reports/badges without affecting code |
| Deployment pipeline | Release approval/candidate | Verification result events or deployment records just written by the pipeline |

## 12. Event-driven jobs and regular provider CI must complement each other

Webhooks must not be the sole mechanism running provider verification. Provider code can change without any consumer publishing a new Pact. Therefore, regular CI is still required:

- Provider pull requests/commits run verification per selector policy.
- New consumer Pact publications trigger targeted verification via webhooks.
- Release pipelines run gates for candidate versions and target environments.
- Scheduled reconciliation checks for missed events or stale selection metadata.

| Flow | Trigger | Pact set | Goal |
|---|---|---|---|
| Provider regular CI | Commit/PR/release/schedule | Consumer versions protected per selectors | Prevent provider build regressions |
| Webhook targeted CI | Valid Pact event | Event-specified Pact or suite guaranteed to include it | Fast feedback for consumers |
| Release gate | Candidate about to deploy | Relationships tied to target environment | Evaluate `can-i-deploy` |
| Reconciliation | Periodic schedule | Defined selection set | Recover lost events and detect stale state |

Webhook jobs should not automatically trigger release pipelines simply because verification passed. Verification is one piece of evidence; releasing also requires artifact approvals, security checks, operational readiness, and deployment policies.

## 13. Concurrency and superseded builds

A consumer may publish several Pact versions in quick succession within minutes:

```text
checkout-service@c101 -> Pact A
checkout-service@c102 -> Pact B
checkout-service@c103 -> Pact C
```

If provider CI spawns three simultaneous jobs, they may contend for databases/Testcontainers, Broker rate limits, or runner capacity. Concurrency groups per provider and pair can help, while weighing objectives:

- Run all versions if every version carries release/audit significance.
- Cancel older queued jobs if policy only needs feedback on the latest branch candidate and the older job has not started.
- Never cancel a verification serving a release gate without replacement evidence.
- Never let `c101`'s job switch source to a newer provider HEAD and publish results under `c103`'s provider version.

Conceptual concurrency policy:

```yaml
providerVerification:
  maxConcurrentPerProvider: 2
  groupBy:
    - providerParticipant
    - consumerParticipant
  supersede:
    featureBranchCandidate: newest-only
    releaseCandidate: never
```

This is pseudo-configuration, not vendor CI syntax. Log why a job was superseded/cancelled and never treat cancelled as PASS.

### 13.1. Pinning the provider build

When an event arrives, the receiver needs to decide which provider build to verify:

- Provider branch HEAD at dispatch time.
- A commit SHA attached to a release candidate.
- A pre-built artifact digest.
- An ephemeral provider build created from a pinned commit.

Using a moving branch HEAD means two webhooks arriving moments apart might test two different commits. Resolve and record the SHA before running and keep the same SHA/artifact throughout the entire verification job.

## 14. Avoid re-publishing when contracts have not changed without reason

A consumer pipeline may run on every commit. If every commit publishes a Pact, the Broker may receive many application versions with identical contract content. That is not automatically a bug: a new application version may still need tracking for release policy. However, if a consumer build was triggered solely by a provider verification result, re-publishing Pacts generates unnecessary events.

Separate the cases:

| Consumer build trigger | Run consumer Pact tests? | Publish Pact? |
|---|---|---|
| Consumer source/contract change | Yes | Usually yes |
| Consumer dependency change affecting HTTP client | Yes | Per policy; Pact content may be unchanged yet new version matters |
| Provider verification result event | Integration tests maybe, avoid auto-publishing if unchanged/unneeded | Not by default |
| README/badge-only update | Usually no contract suite needed | No |
| New release candidate build | Yes, per release policy | Usually needs version linked to candidate artifact |

Checking a Pact content digest can reduce redundant publications, yet must not replace application version tracking when the organization needs new versions evaluated. Decisions should follow **the build's purpose**, not just minimizing event counts.

## 15. CI status and verification results are two different states

A pipeline can be green even if a WIP/pending Pact mismatch did not block the build. Conversely, a job can fail due to a Broker outage even though provider interactions passed. Distinguish:

- **Test result:** Pact interaction PASS/FAIL/ERROR.
- **CI job result:** job success/failure per policy, including infrastructure and publication.
- **Webhook delivery result:** whether the request was accepted or delivery failed.
- **Broker publication result:** whether the verification record was stored.
- **Deployability result:** whether the candidate is compatible with versions deployed in the target environment.

Example:

```text
Webhook delivery: accepted
Provider verifier: PASS
Publish verification result: failed (Broker 503)
CI job: FAILED (publication evidence missing)
can-i-deploy: UNKNOWN / insufficient evidence
```

This is not a contradiction. Provider tests passed, yet the Broker lacks the result, so the release gate must not infer evidence was stored. Publication of the exact same result/provider version can be retried after checking status, without re-running the entire build if artifacts and test reports remain valid per policy.

## 16. Observing and alerting on loops

A solid webhook system needs metrics/logs to spot anomalies:

| Metric/log | Warning sign |
|---|---|
| Webhook events received per provider | Sudden spike above baseline |
| Accepted vs ignored event count | Abnormal ignore ratio or unexpected events |
| Duplicate/idempotent hits | High volume, indicating continuous receiver/Broker retries |
| Jobs enqueued per event | One event creating multiple jobs |
| Jobs per Pact reference/provider version | Unusual repeated runs for the same pair |
| Average queue age | Growing queue backlog |
| CI build chain depth/correlation | One correlation spawning chained builds |
| Verification result publication count | Unnecessary duplicate publications |
| Self-generated event count | Provider job re-triggering the provider job itself |
| Dead-letter count | Rising unprocessable events |

Minimum logs should include event ID, correlation ID, event type, consumer/provider participants, redacted Pact reference if secrets could appear, provider SHA, CI run ID, idempotency outcome, and processing duration.

Never log tokens, raw `Authorization` headers, or full payloads containing sensitive data.

### 16.1. Detecting loops via correlation chains

If a source event carries correlation ID `corr-123`, every related job/result preserves that ID. Systems can enforce a dispatch cap per chain or alert when:

```text
same correlationId
+ same Pact reference
+ same provider version
+ multiple active jobs
```

A controlled retry is valid; dozens of jobs for the same pair indicate a loop misconfiguration or broken duplicate handling.

## 17. Hands-on exercise: designing non-looping webhooks

### Scenario A — verification results cause a loop

Current configuration listens to all events from the Broker. The provider job publishes a verification result; the Broker emits an event; the receiver spawns another provider job.

**Fix:** allowlist only events needing verification; ignore verification-result events in the subscription/receiver. Add idempotency so duplicate deliveries do not spawn multiple jobs.

### Scenario B — consumer build re-runs after provider results

Consumer CI listens to provider status. Whenever status changes, the consumer build runs and re-publishes its Pact even though consumer code did not change.

**Fix:** separate jobs checking provider status from consumer Pact publication. The consumer can run integration/release gates, while publication runs only when a consumer build/contract version needs publishing per policy.

### Scenario C — Broker timeout causes receiver to enqueue two jobs

The receiver enqueued a job, then the response timed out before the Broker got an acknowledgement. The Broker re-sent the same event.

**Fix:** persist events durably with a unique idempotency key prior to acknowledgement. The retry detects the already-received event and returns accepted without dispatching a second job.

### Scenario D — provider webhook job runs on a moving branch HEAD

An event arrives when provider commit `p205` is HEAD. Before the worker checks out source, `p206` is pushed. The job executes `p206` while logs record provider version `p205`.

**Fix:** resolve and pin the SHA/artifact before enqueueing; the provider version in verification publication must match the actual artifact executed.

### Scenario E — CI bot commits generated reports

A provider job updates a report in the repo. The push workflow re-runs verification, the report updates its timestamp, and the bot commits again.

**Fix:** keep reports as CI artifacts whenever possible; if committing is required, filter by actor and paths appropriately and prevent report-only commits from triggering contract publication. Avoid meaningless timestamp/content churn.

### Scenario F — webhook receives a Pact URL from an unknown host

A request carries a URL pointing to an internal host. The receiver fetches the URL directly and accesses an unintended resource.

**Fix:** authenticate requests, resolve Pacts from the configured Broker origin, allowlist hosts/paths, block redirects to untrusted hosts, and never write tokens into logs.

## 18. End-to-end architectural pattern for Java/Spring

A practical implementation can consist of four components:

1. **Pact Broker webhook:** emits an event when a consumer Pact requires provider verification.
2. **Spring Boot webhook receiver:** authenticates, validates, filters, and stores events in an inbox.
3. **Queue/worker:** deduplicates, enforces concurrency limits, resolves provider builds/Pact references, and invokes CI APIs.
4. **Provider CI:** runs the Pact JVM verifier, publishes results, and reports status to the receiver/audit.

```mermaid
flowchart LR
    B["Pact Broker"] -->|HTTPS event| R["Spring Boot receiver"]
    R --> A["Auth + event allowlist"]
    A --> I["Durable inbox / queue"]
    I --> W["Worker + idempotency"]
    W --> C["CI dispatcher"]
    C --> P["Provider build + Pact verifier"]
    P -->|verification result| B
    P --> O["Audit / metrics"]
    W --> O
```

The receiver does not need to execute Gradle directly inside a web request. Separating a queue handles bursts, retries, and backpressure. Provider CI remains responsible for building/testing with the standard toolchain; the receiver solely coordinates and tracks.

### 18.1. An internal event contract

Internal events can be normalized after an adapter reads the Broker payload:

```json
{
  "source": "pact-broker",
  "sourceEventId": "evt-abc",
  "correlationId": "corr-123",
  "eventType": "CONTRACT_REQUIRES_VERIFICATION",
  "consumer": {
    "name": "checkout-service",
    "version": "c101",
    "branch": "feature/new-checkout"
  },
  "provider": {
    "name": "catalog-api"
  },
  "contract": {
    "reference": "broker-managed-reference",
    "contentDigest": "sha256:example"
  },
  "receivedAt": "2026-12-12T10:30:00Z"
}
```

This is an **organization-defined internal schema**, not the Broker's default payload. The adapter is responsible for mapping real fields, validating, and stripping unnecessary data. The provider build version can be added when the worker resolves/pins the artifact, rather than pretending consumer events always know the provider SHA.

## 19. Release gates must still verify the exact environment

Webhook verification is only feedback for a provider build. Before deploying, the pipeline needs to query the Pact Broker with the specific candidate version and target environment:

```bash
pact-broker can-i-deploy \
  --pacticipant catalog-api \
  --version "$PROVIDER_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

After a successful deployment, record the version:

```bash
pact-broker record-deployment \
  --pacticipant catalog-api \
  --version "$PROVIDER_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Illustrative commands require a CLI version supporting the corresponding flags. Never call `record-deployment` simply because webhook verification passed; deployment records must reflect what is actually running in production.

The webhook receiver should not deploy services directly. Separating **verification events** from **release approval/deployment events** prevents loops and keeps deployment permissions inside controlled release pipelines.

## 20. Safe, loop-free webhook design checklist

- [ ] Clearly defined source events that trigger provider verification.
- [ ] Selected specific event subscriptions rather than listening to all Broker events.
- [ ] Filtered provider participants and consumer/provider pairs via allowlists.
- [ ] Ignored verification-result events produced by the job itself on the same trigger path.
- [ ] Distinguished contract content changes from new application versions needing verification.
- [ ] Authenticated requests before trusting payloads.
- [ ] Validated Pact references/URLs and accessed only the trusted Broker origin.
- [ ] Used durable idempotency keys for duplicate deliveries.
- [ ] Correlation IDs link events, CI jobs, and verification results.
- [ ] Acknowledged only after durable persistence/enqueueing.
- [ ] Retried infrastructure errors with backoff, jitter, and limits.
- [ ] Never retried Pact mismatches infinitely.
- [ ] Provided dead-letter queues and reconciliation for failed/missed events.
- [ ] Pinned provider SHA/artifact before running the verifier.
- [ ] Published results with the exact provider application version.
- [ ] Enforced concurrency limits per provider and test resources.
- [ ] Defined policies for superseded feature jobs without cancelling critical release evidence.
- [ ] Prevented webhook payloads from selecting shell commands, repositories, or branches arbitrarily.
- [ ] CI tokens restricted to reading Pacts and publishing verifications as needed.
- [ ] Separated regular provider CI from webhook-triggered feedback.
- [ ] Filtered bot/generated commits deliberately by actor and paths.
- [ ] Avoided unconditionally re-publishing Pacts when builds were triggered solely by verification results.
- [ ] Monitored event/job/result counts and alerted on repeating build chains.
- [ ] Release gates run `can-i-deploy` for the exact environment.
- [ ] Deployments recorded only after successful rollouts.
- [ ] Tracked webhook 2xx, CI job PASS, Broker results, and deployability separately.

## Conclusion

Webhooks help providers receive Pact verification requests as soon as consumers publish contracts, yet overly broad subscriptions can trigger loops: a build emits an event, the event triggers a build, and that build emits another event. Control comes from **choosing the right events, filtering the right participants, authenticating payloads, deduplicating deliveries, pinning provider builds, capping concurrency, and preventing verification results from re-triggering the same workflow**.

With Java/Spring, a thin Spring Boot receiver backed by a durable inbox/queue and provider CI handles webhooks asynchronously with retries and auditing. Provider verification must still run against the real application and publish results under immutable versions; regular provider CI continues protecting active consumer versions; release pipelines run `can-i-deploy` against target environments. Separating source events, verification outcomes, and deployment actions yields fast feedback without infinite build loops or mistaking a green job for release proof.

# Preparing for Slow, Failing, or Interface-Changing Dependencies

A production service rarely operates in isolation. It may call payment APIs, identity providers, email services, shipping systems, cloud storage, shared databases, or other internal platforms. When a dependency responds slowly, returns errors, or changes its interface, impact can cascade across layers: requests stall, threads and connections remain held, retries surge, queue backlogs accumulate, data drifts out of sync, or users receive inconsistent results.

Operational readiness for these scenarios means knowing which dependencies sit on the critical path, understanding their contracts and limits, designing bounded timeouts/retries/fallbacks, detecting compatibility changes, and verifying business journeys after dependency recovery. Teams must prepare for complete provider outages, partial feature failures, intermittent latency spikes, quota limits, expired certificates, delayed webhooks, or API schema/semantics changes.

Within `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, dependency readiness assessment is part of the production launch decision. The module evaluates operational readiness across ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response. Accordingly, every integration needs an owner, contract version, timeout budget, retry policy, load limits, degraded mode, dashboards, alerts, and vendor coordination procedures. Operational Readiness Review (ORR) must inspect evidence from code/configs, failure tests, and recovery drills rather than simply confirming a single API test call succeeded.

## 1. Identifying dependencies and failure modes

### 1.1. Classifying dependencies

Dependencies can be internal or external, synchronous or asynchronous, mandatory or optional. Classification clarifies impact when a dependency becomes unavailable.

| Type | Examples | Questions to answer |
|---|---|---|
| Synchronous API | Payment, identity, shipping quote | How long can requests wait? Is there a safe fallback? |
| Asynchronous integration | Webhooks, message brokers, event streams | How do retries, ordering, duplicates, and replays behave? |
| Data dependency | Databases, object storage, search indexes | What is the authoritative source? Can it be restored/rebuilt? |
| Platform dependency | DNS, certificates, secrets, cloud control plane | Which failure domain could break multiple services together? |
| Shared internal service | Customer profile, pricing, authorization | Are quotas, capacity, and on-call owners defined? |
| External SaaS/provider | Email, fraud detection, tax, analytics | What are the vendor SLAs/support entitlements and limits? |

A single dependency can span multiple modes simultaneously. For example, a payment provider offers synchronous APIs to create payment intents and sends asynchronous webhooks to notify outcomes. Both paths carry distinct failure modes and verification methods.

### 1.2. Distinguishing local errors from dependency failures

A request timeout does not prove a provider is down. Failures can originate in DNS, TLS handshakes, proxies, connection pools, networks, gateways, client timeouts, or provider-side processing. Distinguish:

- Hostname resolution failures.
- TCP/TLS connection establishment failures.
- Successful connection followed by slow response headers/bodies.
- Explicit provider error responses such as 429, 401, 403, or 5xx.
- Invalid or schema-incompatible responses.
- Client timeouts where the provider may already have executed side effects.
- Delayed, duplicated, out-of-order, or missing webhooks.
- Provider recovery while internal systems still hold backlogs or unsynced state.

Diagnosis must use timestamps, request/correlation references, and multi-layer signals. Never automatically blame the provider for every application 5xx error.

### 1.3. Determining criticality

For each dependency, classify it as:

- **Critical synchronous:** journeys cannot complete if the dependency stops responding.
- **Critical asynchronous:** journeys can accept requests temporarily but cannot finalize if events go unprocessed.
- **Degradable:** features can be disabled or substituted for a bounded time.
- **Optional/best-effort:** can be deferred or skipped without corrupting core state.

Do not judge solely by product name or technical severity. Ask the business owner: if this dependency stops for 5 minutes, 1 hour, or 1 day, what can users no longer do, what data is held up, and what obligations are affected?

### 1.4. Dependency map and blast radius

Trace the path from user request through services, adapters, networks, providers, and returning callbacks/events. Mark:

- Critical paths and optional paths.
- Timeouts/retries at each layer.
- Shared credentials, DNS, proxies, and network paths.
- Quotas/rate limits and concurrency caps.
- Authoritative data sources and idempotency reference stores.
- Internal owners, provider contacts, and escalation paths.
- Shared failure domains across multiple services.

A single provider may serve multiple products. If all services share credentials, regions, or endpoints, the blast radius exceeds any individual integration.

## 2. Defining integration contracts and expectations

### 2.1. Contracts are more than schemas

An API contract covers request/response structure, data types, required fields, error codes, authentication, pagination, idempotency, rate limits, timeout semantics, ordering, retryability, and change rules. A response matching the same JSON schema whose field meaning or side-effect behavior changed can still break integrations.

For each dependency, store:

- Environment base URLs/endpoints and DNS management.
- API/version and schema/event versions.
- Authentication methods, credential owners, and rotation processes.
- Sanitized request/response examples.
- Timeouts, rate limits, quotas, and concurrency limits.
- Error codes and retryable/permanent classifications.
- Idempotency semantics and provider key retention windows.
- Webhook signatures, retry schedules, and delivery semantics.
- Deprecation policies, notice periods, and change communication channels.

Never store real secrets or tokens inside contract documentation. Reference the secret manager and authorized owner instead.

### 2.2. Versioning and compatibility

API changes may be additive or breaking. Adding optional fields is typically safer than renaming fields, changing types, altering enums, or shifting status semantics. However, adding enum values can still break older consumers if code assumes a closed list.

Evaluate changes in both directions:

- **Backward compatibility:** can existing consumers continue working against the new provider version?
- **Forward compatibility:** can new consumers handle payloads from older providers or previously stored events?

Do not assume URL-based versioning suffices. Providers may alter behavior within the same version or update response headers, authentication, quotas, and webhook policies. Contract reviews must cover these dimensions.

### 2.3. Consumer-driven contract tests

Consumer-driven contract tests codify a consumer's specific expectations of a provider. Tests should check request shapes, consumed response fields, error mappings, and critical semantics using provider sandboxes, controlled mocks, or contract verification pipelines.

Contract tests do not replace live integration tests. Mocks may miss rate limits, TLS behavior, eventual consistency, or timeout dynamics. Combine:

- Schema/contract validation in CI.
- Provider compatibility verification on new releases.
- Integration tests against sandboxes/test tenants.
- Post-rollout canary/synthetic checks.
- Monitoring to detect production drift.

### 2.4. Unknown fields and open enums

Consumers should generally ignore unknown new fields safely when allowed by the contract, without silently dropping mandatory semantic fields. For enums, define explicit handling for unrecognized values: reject, map to `UNKNOWN`, preserve raw values in protected logs, or route to manual review.

Never treat an unrecognized provider status as success simply because the parser ignores it. Statuses like `PENDING`, `REQUIRES_ACTION`, `REVERSED`, or `UNKNOWN` must be handled by the business state machine.

### 2.5. Contract changes and deprecation calendars

Track active versions, provider end-of-support dates, certificate expirations, endpoint changes, quota limits, and maintenance schedules. Every change requires an internal owner, impact assessment, test plan, rollout/rollback plan, and completion ahead of provider deadlines.

Provider change notices are inputs requiring standard change management processing. Do not wait until old endpoints shut down to begin examining new versions.

## 3. Designing end-to-end timeout budgets

### 3.1. Timeouts must fit request deadlines

Layer timeouts must fit within the overall time budget. If the API gateway enforces a 3-second deadline, the application should not call a provider with a 10-second timeout and hold request threads past expiration. Allocate budget across:

- Pre-processing queueing/wait time.
- DNS lookup and connection establishment.
- TLS handshake.
- Provider processing/response.
- Retry attempts if remaining time allows.
- Serialization, database commits, and client response delivery.

Illustrative example: a 2.5-second total request budget might allocate up to 200 ms for connection, 1.2 seconds for the provider call, 500 ms for internal work, and the remainder as buffer. Actual figures must come from SLOs, latency distributions, and provider contracts.

### 3.2. Connect timeouts and response timeouts

Connect timeouts bound connection setup; response/read timeouts bound waiting for data after connecting. Clients may also need an overall request deadline spanning all retries and internal processing.

Overly long timeouts tie up resources and amplify outages. Overly short timeouts cause false failures under normal tail-latency variance. Choose values based on observed latency distributions, user targets, and failure tests.

### 3.3. Deadline propagation

Propagate deadlines or remaining budgets across services so downstream layers know how much time remains. Do not let downstream layers set longer timeouts than their callers. As the deadline nears exhaustion, stop retrying or transition to appropriate handling modes.

For async jobs, business deadlines may exceed synchronous request timeouts. Producers can return accepted, while consumers still track completion deadlines and queue age. Never confuse ingestion API timeouts with final job deadlines.

### 3.4. Connection pools and resource exhaustion

Long timeouts paired with high concurrency can exhaust connections, threads, sockets, and memory. Enforce pool/concurrency caps, bounded queues, and per-dependency bulkheads. Monitor pending acquisitions, active connections, in-flight requests, and timeout counts.

Dedicated pools for slow dependencies prevent them from starving the entire service. However, overly small pools can create artificial bottlenecks; tune under load testing and alert on saturation.

## 4. Controlled retries

### 4.1. Classifying errors before retrying

| Outcome | Typically appropriate handling |
|---|---|
| Transient DNS/connect reset | Bounded retry if remaining deadline suffices |
| Timeout with uncertain side effects | Query operation/idempotency status before retrying |
| HTTP 429 or quota exceeded | Honor `Retry-After`, throttle down, and rate limit |
| Transient HTTP 5xx | Retry with backoff if idempotent or keyed |
| HTTP 400/validation | Do not retry unchanged; fix data or route to error handling |
| HTTP 401/403 | Check credentials/scopes; do not retry aggressively |
| Schema/contract mismatch | Halt rollout or quarantine; route to integration owner |
| Business rejection | Handle per business rules; do not treat as infrastructure failure |

Provider error codes vary. Mappings must rely on contract docs and testing, not HTTP status classes alone.

### 4.2. Exponential backoff and jitter

Immediate retries can worsen provider overload. Exponential backoff increases wait times across attempts; jitter spreads retries across concurrent clients.

```text
delay = random(0, min(max_delay, base_delay * 2^attempt))
```

Configure `max_attempts`, `max_delay`, and total retry budgets. If the provider supplies `Retry-After`, respect it within deadline and contract bounds. Never retry infinitely.

### 4.3. Preventing retry amplification

If gateways, services, SDKs, and workers all retry independently, a single initial request can multiply into numerous provider calls. Assign primary retry ownership to a single layer or partition retry budgets explicitly across layers. Monitor attempts per operation and total retry rates.

### 4.4. Idempotency when retrying side effects

For operations creating payments, shipments, or provisioning resources, timeouts do not prove the provider failed to execute. Use a stable idempotency key per business operation across every retry. Store provider operation references and latest known states.

If a provider lacks idempotency support, query status before retrying or route unknown outcomes to reconciliation/manual review. Never generate fresh idempotency keys for the same intent after timeouts.

### 4.5. Retry queues and dead-letter queues

For asynchronous integrations, retries can use delayed queues or retry topics. Define ordering implications, TTLs, max delivery attempts, and DLQs. Poison messages or contract errors must not retry indefinitely.

DLQs require owners, alerts, retention policies, reason codes, and redrive procedures. Before replaying, verify schemas, idempotency, deadlines, and whether side effects already occurred.

## 5. Circuit breakers, bulkheads, and rate limiting

### 5.1. Circuit breakers

Circuit breakers track dependency errors/timeouts and block calls when a dependency appears unhealthy. Common states:

- **Closed:** requests pass through; the breaker monitors outcomes.
- **Open:** requests are short-circuited to preserve resources and avoid overloading the provider.
- **Half-open:** permits limited probe requests to test dependency recovery.

Define failure thresholds, rolling windows, open durations, half-open probe counts, and error classifications. Do not treat business rejections as dependency failures. Scope circuit breakers per dependency/operation appropriately so an auxiliary endpoint failure does not trip the entire provider.

### 5.2. Bulkheads

Bulkheads isolate resources per dependency or workload class using separate thread pools, connection pools, concurrency caps, or queues. A slow payment provider must not consume every worker serving catalog reads.

Bounds must include queue capacity and rejection behavior. Isolating thread pools with unbounded queues still risks memory exhaustion.

### 5.3. Rate limits and concurrency limits

Rate limits bound requests over time; concurrency limits bound requests in flight. Coordinate both with provider quotas, bursts, and retries. When throttled, reduce generation rates rather than continuing at full speed.

For shared providers, partition budgets by service/tenant/operation so one caller cannot monopolize quota. Monitor 429s, remaining quota where available, request rates, and queue age.

### 5.4. Load shedding and backpressure

When unable to serve all requests, prioritize critical traffic and shed best-effort requests early per policy. Backpressure signals producers to slow down when consumers or dependencies fall behind. Return retryable error codes only when callers implement safe retry behavior; otherwise, you risk triggering retry storms.

Never silently drop critical transactions. When rejecting or deferring, record explicit statuses and expose lookup mechanisms.

## 6. Fallbacks and degraded modes

### 6.1. Defining behavior during unavailability

For each dependency, specify behavior on timeout, error, quota exhaustion, or contract mismatch:

- **Fail closed:** reject operations when correctness/security cannot be guaranteed.
- **Fail open:** proceed within constraints under explicitly accepted risk.
- **Serve stale:** use cached data within bounded age and semantics.
- **Queue for later:** durably store commands for deferred execution.
- **Disable optional feature:** turn off secondary features while preserving core journeys.
- **Switch provider/region:** fail over to a tested backup endpoint or provider.
- **Manual review:** hold unknown states for authorized human handling.

Never select a fallback solely because it keeps API responses fast. Fallbacks must uphold business invariants and avoid corrupting data.

### 6.2. Fail open versus fail closed

For authentication, authorization, fraud controls, or compliance checks, failing open risks permitting unauthorized actions. Failing closed protects safety at the cost of feature availability. Decisions must stem from risk assessments, business owners, and policies—never a blanket default across all dependencies.

### 6.3. Caching and stale data

Caching reduces dependency calls but requires defining freshness, TTLs, invalidation, and stale-data tolerance. Never serve stale authorization, pricing, or payment states where doing so violates business rules. Dashboards must surface when stale modes are active.

### 6.4. Queueing for later

When requests can be accepted during provider outages, write commands to durable queues/outboxes with idempotency keys, deadlines, schema versions, and queryable statuses. Define capacity, retention, retry rules, and how users are informed of pending execution.

Never enqueue requests that will expire before the provider recovers or whose delayed execution could trigger unintended side effects.

### 6.5. Provider fallback and active-active

Switching to a backup provider requires verifying contracts, semantics, data compatibility, credentials, quotas, pricing, latency, and synchronization. Two providers rarely handle identical requests identically. Avoid fanning out concurrent side-effect calls to two providers unless proven idempotency and reconciliation mechanisms exist.

Failing back to the primary also requires stability criteria, data verification, and traffic ramping. Never oscillate rapidly between providers when health signals flicker.

### 6.6. Exit criteria for degraded modes

Predefine criteria to return to full operation: sustained provider health over an observation window, error/latency rates below thresholds, adequate quota, compatible contracts, a backlog drain plan, and resolved unknown outcomes. Document approvers, traffic ramp steps, and abort triggers.

## 7. Preparing for API or schema changes

### 7.1. Categorizing changes

| Change | Common risk | Control |
|---|---|---|
| Adding optional fields | Strict parsers or validators reject new fields | Test unknown fields and schema compatibility |
| Adding enum values | Older consumers fail on unrecognized values | Open enums, default/unknown states, and tests |
| Renaming/removing fields | Consumers lose data or fail parsing | Versioning, dual-read/write, and migration windows |
| Changing data types | Runtime/type errors, rounding, or serialization bugs | Contract tests and compatibility gates |
| Changing status semantics | State machine transitions erroneously | Business contract reviews and scenario tests |
| Changing auth/signatures | Requests hit 401/403 or webhooks fail | Credential/certificate rotation exercises |
| Changing rate limits/quotas | Throttling spikes under load | Load tests and budget updates |
| Changing webhook retries/order | Duplicate or out-of-order events | Idempotency, sequence/version checks, and replay tests |
| Retiring endpoints/versions | Outage at cutover | Deprecation calendars, canaries, and rollbacks |

### 7.2. Expand-and-contract migration

For breaking schema changes, apply expand-and-contract:

1. Expand schemas to support both old and new formats.
2. Deploy consumers capable of reading both formats.
3. Migrate producers/providers to the new format in phases.
4. Monitor consumer errors and data integrity.
5. Remove the old format only once evidence shows zero remaining consumers.

With external providers, organizations rarely control rollout timing. Use adapters/version translation, contract tests, and migration plans ahead of deprecation deadlines.

### 7.3. Adapter boundaries

Isolate provider-specific logic inside adapters so business domains do not couple directly to external payloads or error codes. Adapters map requests/responses to stable internal models, standardize error classes, and enforce timeout/retry policies.

Do not let abstractions hide critical business semantics differences across providers. For example, if provider A supports separate auth/capture while provider B only charges immediately, adapters must surface capability differences accurately rather than faking incompatible semantics.

### 7.4. Contract tests and release gates

Every adapter or provider version change should pass:

- Schema validation and serialization tests.
- Consumer contract tests.
- Error mapping and unknown enum tests.
- Timeout/retry/idempotency tests.
- Webhook signature, duplicate, and ordering tests.
- Sandbox integration tests.
- Canary/synthetic checks and rollback verification.

Where vendor sandboxes are incomplete, document untestable gaps and strengthen risk-bounded production monitoring. Never claim verified compatibility based solely on unit tests against mocks.

## 8. Webhook and event integrations

### 8.1. Webhook authentication

Webhook endpoints must verify signatures per provider specification, validate timestamps/tolerances against replays, support secret rotation, and enforce TLS. Never trust payloads solely because traffic originates from the internet or presumed provider IP ranges.

Note that signature checks often require raw request bodies; after verification, process and retain data per policy. Avoid logging secret/signature material or unnecessary sensitive payloads.

### 8.2. Duplicates and delivery semantics

Providers frequently redeliver webhooks when acknowledgements drop or time out. Consumers need stable event IDs, idempotency records, and atomic coupling between event recording and internal state transitions wherever possible.

Acknowledge events only after durable persistence under chosen delivery semantics. For long-running handlers, persist into a durable inbox and process asynchronously to avoid provider timeouts and redelivery loops.

### 8.3. Out-of-order delivery and event versioning

Never assume webhooks arrive in chronological order. Use sequence numbers/versions or fetch authoritative state from the provider when needed. An older `payment.updated` event must not overwrite a newer state. For strictly ordered flows, buffer or reconcile by business key.

### 8.4. Webhook retries, DLQs, and replays

Document provider retry schedules, event retention windows, status codes treated as acknowledgements, and redelivery request methods. Internally track delivery failures, signature errors, duplicate suppressions, processing lag, and DLQ counts.

Before replaying, verify original signatures/evidence if needed, schema versions, idempotency keys, and existing side effects. Throttle replay rates to avoid self-inflicted load spikes.

## 9. Credentials, certificates, and trust boundaries

### 9.1. Credential lifecycles

Assign owners for every API key, OAuth client, certificate, or workload identity. Store credentials in a secret manager with least-privilege scopes, rotation schedules, and compromise revocation procedures.

Never embed secrets in source code, images, logs, tickets, or runbooks. Avoid sharing credentials across services where per-workload isolation can minimize blast radius.

### 9.2. Zero-downtime rotation

Where providers allow two concurrent keys, use an overlap window: issue the new key, update the secret store, verify requests, shift all workloads, then revoke the old key. Monitor authentication failures throughout.

Without overlap, schedule coordinated maintenance windows/mitigations. Never rotate broadly without knowing every service using the credential.

### 9.3. Certificates and TLS

Monitor expirations, chains, hostnames, trust stores, and provider certificate updates. Alert early enough to complete rotations. Never disable TLS verification as a hotfix. When provider certificates change, validate chains in test and canary cohorts before expanding.

### 9.4. Least privilege and network controls

Grant credentials minimal required scope; restrict network egress to required endpoints where architecture supports it. Webhook ingresses must verify signatures and rate-limit traffic. Separate sandbox/test credentials from production credentials.

## 10. Dependency observability and degradation detection

### 10.1. Minimum metrics

Track per provider/operation with bounded label sets:

- Request rate and in-flight concurrency.
- Success/error rates by error category/status class.
- Connect latency, response latency, and end-to-end duration.
- Timeouts, connection failures, and DNS/TLS errors.
- 429/throttling rates and quota utilization where available.
- Retry attempts, retry successes, and retry exhaustion.
- Circuit breaker states and fallback activations.
- Queue age, webhook delivery lag, DLQ depth, and replay counts.
- Idempotency conflicts/duplicate suppressions.
- Credential/certificate expiry horizons.

Never attach request IDs, payment IDs, emails, or raw URLs as metric labels. Keep correlation IDs in access-controlled logs/traces.

### 10.2. Distinguishing provider health from consumer experience

A provider status page may show green while your specific region, tenant, operation, or credential fails. Conversely, a provider may declare an incident while your consumed capabilities stay healthy. Combine provider statuses, synthetic transactions, client-side metrics, and business journey SLIs.

### 10.3. Symptom- and impact-based alerts

Base alerts on error/latency deviations from baselines, missed deadlines, retry amplification, circuit open durations, queue age, and business completion rates. Separate alerts for:

- Degraded dependency where fallbacks preserve the journey.
- Dependency outage breaking critical paths.
- Approaching credential/certificate expirations.
- Rising contract/schema mismatches post-rollout.
- Webhook backlogs or DLQs crossing thresholds.
- Approaching quota exhaustion or provider throttling.

Every alert requires an owner, severity, runbook, and escalation path. Avoid paging continuously for errors already isolated by circuit breakers without user impact; continue tracking and remediating the root cause.

### 10.4. Dependency dashboards

Dashboards should support comparing latency/errors across operations, regions, versions, and providers; display retries, circuit states, quotas, queue age, fallback usage, and business SLIs; and link directly to provider status pages, contract versions, and runbooks.

## 11. Incident response procedure for slow or failing dependencies

### Step 1: Confirm symptoms and impact

Check request/error/latency metrics by operation, region, and service. Identify impacted journeys, severity, and onset timestamps. Do not rely exclusively on the provider status page.

### Step 2: Isolate the failure layer

Distinguish DNS, TLS, connect, timeout, provider response, quota, schema, auth, or webhook delivery failures using traces, logs, and client metrics to locate the boundary.

### Step 3: Check recent changes

Review deployments, configs, credential rotations, certificates, endpoints/versions, provider notices, and traffic shifts. Log hypotheses alongside supporting evidence.

### Step 4: Engage protections

Verify timeouts, retry budgets, circuit breakers, bulkheads, rate limits, and backpressure are active. If guardrails are missing, coordinate with the IC/owner before modifying production configs.

### Step 5: Select degraded mode

Choose fail closed/open, queueing, stale reads, disabling optional features, or switching providers. Confirm business invariants, user communications, and time bounds.

### Step 6: Coordinate with the provider

Open a case via approved support channels. Supply sanitized timestamps, regions, operations, request references, error codes, and impact summaries. Never send secrets or unnecessary customer data.

### Step 7: Monitor recovery and drain backlogs

Do not disable circuit breakers or restore full traffic after a single probe succeeds. Use half-open/synthetic checks, ramp traffic gradually, and monitor latency/errors. Replay queues at controlled rates while checking idempotency and deadlines.

### Step 8: Verify business journeys

Inspect completion rates, transaction states, webhooks, reconciliation, and unknown outcomes. Component or provider health alone is insufficient to close an incident.

### Step 9: Restore normal configuration

Exit degraded mode only when stability criteria pass, backlog plans are executing, and owners approve. Remove temporary workarounds, close vendor cases appropriately, and document timelines.

### Step 10: Post-incident review

Review timeout/retry/circuit policies, provider communications, contract tests, alerting, and runbooks. Assign action items with owners, deadlines, and verification steps.

## 12. Example: slow Payment API and status enum change

Suppose Order API calls a payment provider to create payment intents. The provider begins responding slowly; some requests time out after the provider may already have created the intent. Shortly after, the provider introduces a new status `REQUIRES_ACTION`, whereas the consumer currently handles only `AUTHORIZED`, `DECLINED`, and `PENDING`.

### 12.1. Responding to latency

Dashboards show rising response latency and timeout rates. The client enforces deadlines, connect/read timeouts, bounded retries, and a circuit breaker. Payment creation requests use stable idempotency keys per payment attempt. Upon ambiguous timeouts, the service queries operation references before retrying to prevent duplicate intents or charges.

### 12.2. Keeping the journey in a safe state

Orders do not automatically mark payments as failed solely on timeout. The system records `PAYMENT_UNKNOWN` (or equivalent), informs users per policy, and queues transactions for reconciliation. Non-payment features continue if business owners approve the degraded mode.

### 12.3. Handling the contract change

Contract monitoring or a provider notice detects the new enum. The consumer does not map `REQUIRES_ACTION` to success or decline. The adapter maps the new status to an explicit internal state requiring follow-up user action or manual review depending on semantics. Contract tests are added prior to broad rollout.

### 12.4. Post-recovery verification

Once provider latency normalizes, the circuit breaker transitions through half-open to closed after passing probes. The team resolves unknown transactions using provider references, processes delayed/duplicate webhooks, and reconciles orders against payments. Degraded mode ends only once business states are consistent.

### 12.5. Operational takeaway

This incident is not merely a "payment API timeout." It combines latency, uncertain side effects, contract evolution, and event delivery. Readiness must verify all four: timeout/retry policies, idempotency, unknown enum handling, and reconciliation.

## 13. Runbook and integration configuration templates

### 13.1. Dependency degradation runbook template

```yaml
dependency_runbook:
  service: <service-name>
  dependency: <provider-or-service>
  owner: <internal-owner>
  provider_contact: <approved-support-channel>
  operations:
    - <operation-name>
  contract_version: <version>
  symptoms:
    - <timeout-or-error-signal>
  checks:
    - question: <what-to-confirm>
      source: <dashboard-log-trace-provider-status>
      expected: <normal-or-abnormal-signal>
  protections:
    timeout_budget: <duration>
    retry_limit: <count>
    circuit_breaker: <policy-reference>
    concurrency_limit: <limit>
  degraded_mode:
    behavior: <fail-closed-queue-stale-disable-fallback>
    max_duration: <duration>
    exit_condition: <verified-condition>
  validation:
    business_sli: <journey-metric>
    reconciliation: <procedure-reference>
  escalation:
    trigger: <impact-or-duration>
    role: <incident-commander-or-owner>
```

### 13.2. Contract inventory template

```yaml
integration:
  name: <dependency-name>
  owner: <team-or-role>
  provider: <provider-name>
  environment_endpoints:
    sandbox: <endpoint-reference>
    production: <endpoint-reference>
  api_version: <version>
  auth_method: <workload-identity-oauth-mtls>
  timeout:
    connect: <duration>
    response: <duration>
    overall_deadline: <duration>
  retry:
    max_attempts: <count>
    backoff: <policy-reference>
    idempotency: <key-strategy>
  limits:
    requests_per_second: <agreed-limit>
    max_concurrency: <limit>
  contract_tests: <pipeline-reference>
  deprecation_date: <date-or-none>
  runbook: <runbook-reference>
```

These are reference structures. Never enter credentials, secrets, or sensitive internal URLs into broadly shared documents; use policy-managed references.

## 14. Evidence for Operational Readiness Review

| Item | Evidence to prepare | Verification method |
|---|---|---|
| Dependency inventory | Dependency map, criticality, owners, and failure domains | Tabletop dependency outage and blast radius analysis |
| Contract | API/schema version, error semantics, auth, quotas, and deprecations | Contract reviews and compatibility tests |
| Timeouts | End-to-end deadline budgets and connect/response timeouts | Latency tests, timeout injection, and resource observation |
| Retry/idempotency | Retry classifications, backoff, stable keys, and unknown outcome policies | Simulate timeouts after side effects and verify zero duplicates |
| Circuit/bulkhead | Thresholds, open/half-open states, pool/queue/concurrency limits | Fault injection and isolation verification |
| Rate limits | Quotas, 429 handling, `Retry-After`, and traffic shaping | Load tests up to thresholds and backpressure verification |
| Degraded modes | Fail-open/closed, queues/stale/fallbacks, and exit conditions | Provider outage drills and business validation |
| Contract evolution | Consumer contract tests, schema compatibility, and deprecation plans | Test enum/field/type changes before rollout |
| Webhooks/events | Signatures, duplicates, ordering, retries, DLQs, and replays | Inject duplicates/out-of-order/invalid signature tests |
| Credentials/trust | Secret owners, rotations, certificate expirations, and least privilege | Rotation exercises and authentication monitoring |
| Observability | Latency/error/retry/quota/circuit/queue/business SLIs | Dashboard and alert exercises |
| Incident response | Runbooks, provider contacts, escalations, and evidence packets | Tabletops covering slow/failing providers and contract changes |
| Recovery | Backlog drain, reconciliation, and return-to-normal criteria | End-to-end recovery drills |

### 14.1. Readiness criteria

An integration can be considered ready when:

- Dependencies, owners, criticality, blast radius, and support paths are defined.
- Contracts/versions, error semantics, quotas, and deprecations are managed.
- Timeouts fit overall deadlines without exhausting service resources.
- Retries enforce error classification, backoff/jitter, caps, and proper idempotency.
- Circuit breakers, bulkheads, rate limits, and backpressure are tested where needed.
- Degraded/fallback modes uphold business invariants and define exit conditions.
- Contract/schema changes are tested prior to rollout with migration plans.
- Webhooks/events validate signatures, handle duplicates/out-of-order delivery, and control replays.
- Credentials/certificates have owners, rotations, and expiry monitoring.
- Dashboards/alerts reflect both dependency health and business journey impact.
- Runbooks, escalations, and provider contacts are usable after hours.
- Dependency outages, latency, contract changes, and recovery/backlog drains have been rehearsed.

If a critical dependency has been tested only under normal conditions, there is no evidence the integration can withstand provider failures or changes.

## 15. Pre-production checklist

### Dependencies and contracts

- [ ] Dependency map, criticality, owners, and blast radius exist.
- [ ] Endpoints/versions and sandbox/production environments are documented.
- [ ] Contracts cover schemas, error semantics, auth, quotas, and webhooks.
- [ ] Deprecation calendars, certificate expirations, and provider change notices are tracked.
- [ ] Consumer contract/integration tests and release gates exist.

### Resilience

- [ ] Timeout budgets fit end-to-end deadlines.
- [ ] Retries classify errors, use backoff/jitter, and enforce caps.
- [ ] Side-effect calls implement idempotency or unknown outcome handling.
- [ ] Circuit breakers/bulkheads/rate limits are configured where appropriate.
- [ ] Backpressure/load shedding and bounded queue capacities exist.
- [ ] Degraded modes have bounds, notifications, and exit conditions.

### Events, security, and data

- [ ] Webhook signatures and replay protections are verified.
- [ ] Duplicate/out-of-order event policies exist.
- [ ] DLQs/replays have owners, retention, and rate controls.
- [ ] Secrets/certificates have owners, rotations, and expiry alerts.
- [ ] Sandbox credentials are isolated from production.
- [ ] Reconciliation covers unknown outcomes and external side effects.

### Operations and ORR

- [ ] Dependency and business SLI dashboards carry live data.
- [ ] Alerts have owners, severities, and runbooks.
- [ ] Provider support contacts and entitlements are confirmed.
- [ ] Runbooks exist for slow, failing, throttling, or contract-changing providers.
- [ ] Timeouts, outages, contract changes, and recovery have been rehearsed.
- [ ] Backlog drain, reconciliation, and return-to-normal have verification criteria.
- [ ] Findings have owners, deadlines, and closure evidence.

## 16. Common mistakes

**Testing only the happy path.** A single successful request does not prove tolerance to latency, outages, quotas, or schema changes. Exercise representative failure modes.

**Timeouts longer than caller deadlines.** Requests keep waiting after users time out, holding resources and amplifying load. Partition timeout budgets end-to-end.

**Retrying every error.** Retrying validation, auth, or business rejections cannot succeed and adds load. Classify error semantics per provider.

**Retrying without idempotency.** Timeouts can happen after side effects commit. Query state or use stable keys before resending.

**Sharing one circuit breaker across all operations.** An auxiliary endpoint failure can trip the whole provider. Isolate breakers by operation/failure domain.

**Fallbacks returning fake successes.** Users believe transactions completed when the dependency never executed. Represent pending/degraded states explicitly with lookup paths.

**Using mocks as the sole evidence.** Mocks omit quotas, TLS, eventual consistency, and provider retries. Supplement with sandboxes, canaries, and fault tests.

**Ignoring new enums or fields.** Parsers may run while state machines break. Test unknown values and business semantics.

**Not managing deprecations.** Providers may retire endpoints before migrations finish. Maintain calendars and owners.

**Disabling TLS or signature verification as a hotfix.** Breaks trust boundaries and invites forged requests. Use proper certificate/secret recovery procedures.

**Restoring full traffic immediately when provider status turns green.** Latency, quotas, or backlogs may still be unstable. Probe, half-open, ramp traffic, and verify business SLIs.

## 17. Sustaining integration resilience

Dependencies evolve over time: providers ship versions, adjust quotas, rotate certificates, alter endpoints, change retry schedules, or shift semantics; internal services modify schemas and traffic patterns. Process every change through change management with owners, impact assessments, test evidence, rollout plans, and rollback/degraded strategies.

Periodically review timeout distributions, retry amplification, circuit open durations, quota utilization, webhook lag, DLQs, unknown outcomes, and business completion rates. Compare against SLOs and operational costs; tune timeouts, concurrency, and rate limits based on observed load. Audit deprecation calendars, credential/certificate expirations, and provider contacts ahead of incidents.

After incidents, distinguish failures triggered by providers from those amplified by client behavior. A provider slowdown may normalize within minutes while retry storms, pool exhaustion, or internal queue backlogs prolong the outage. Update policies and re-rehearse to keep guardrails effective.

Service owners own journey impact; integration owners manage adapters/contracts; platform/operations owners manage timeouts, pools, networks, and observability; security owners govern trust, credentials, and webhook verification; provider relationship owners maintain support paths and change notices; incident commanders coordinate dependency-driven incidents. Document all roles and backups in the service catalog/runbooks.

A production-ready integration does more than call a provider when everything works. It bounds impact when the provider slows down, protects resources when it fails, preserves safe business states under uncertainty, and adapts controllably when contracts evolve. When these scenarios are designed, observed, and rehearsed upfront, teams sustain steadier services and make recovery decisions backed by evidence.

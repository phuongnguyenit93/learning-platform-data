# Designing Changes Compatible with Users and Running Workloads

## 1. Why Can a Technically Correct Change Still Disrupt Users?

An **Internal Developer Platform (IDP)** helps developers self-create services, provision resources, and deploy through standardized paths. As the platform evolves, APIs, schemas, project templates, runtime profiles, policies, and provider adapters all have to change. The challenge is not only releasing a new version; the challenge is that **the new version must safely coexist with old clients, old services, running jobs, and data already written under previous contracts**.

Consider the Checkout system. `orders-api` is upgraded to add the `fulfillmentRegion` field; `payment-events-worker` consumes the `OrderCreated` event; some external consumers still run an old image; the database holds millions of records under the previous schema; and the scheduled job `daily-reconciliation` starts at 01:00 and can run for over an hour. If the new API immediately requires clients to send the new field, requests from older mobile apps will fail. If the producer emits a new event that old workers cannot parse, messages end up in the dead-letter queue. If the database drops an old column before old pods stop running, the rollout may partially succeed and then fail. If a new template modifies workflows, existing repositories do not receive the update automatically.

A change can **build, test, and deploy successfully** yet still cause disruption because multiple versions coexist for a period of time. Rolling deployments, client caches, queue retention, batch jobs, and regional rollouts make this mixed state normal.

**Designing compatible changes means designing for the transition period, not just the end state.** You must know who is using the old contract, which versions can run concurrently, what data has already been written, when the old version can stop being supported, and how to recover if the migration pauses midway.

### Learning Outcomes

After this lesson, you will be able to:

1. Analyze change impact on users, API clients, event consumers, workloads, and existing data.
2. Distinguish backward, forward, behavioral, temporal, and operational compatibility.
3. Apply the Expand–Migrate–Contract pattern to APIs, events, databases, and configurations.
4. Execute rolling, canary, blue-green, and feature-flag rollouts while supporting coexisting versions.
5. Design graceful shutdown, connection draining, queue handling, and job coordination.
6. Build compatibility tests, consumer inventories, rollout gates, and deprecation windows.
7. Choose rollback or roll-forward based on data state and side effects.
8. Embed compatibility into IDP self-service workflows, service catalogs, and the operating model.

## 2. Compatibility Is a Contract Between Coexisting Versions

A compatible change must be evaluated across **consumer, provider, timing, and data state**.

| Compatibility type | Question | Example |
| --- | --- | --- |
| Backward compatibility | Can a new consumer work with an old provider/schema? | New app reads records without `fulfillmentRegion` |
| Forward compatibility | Can an old consumer tolerate a new provider/schema? | Old worker ignores a new optional event field |
| Behavioral compatibility | Do results preserve published semantics? | `amount` still represents the same unit and rounding rules |
| Source compatibility | Does old code still compile with the new interface? | SDK retains old methods during the support window |
| Binary/runtime compatibility | Does an old artifact still run on the new runtime? | Old workload still runs after a node image upgrade |
| Temporal compatibility | Can versions operate together during the rollout window? | v1 and v2 pods serve traffic simultaneously |
| Operational compatibility | Can old services still deploy, observe, drain, and recover? | New runtime profile still supports the old health contract |
| Data compatibility | Can old/new code read and write current data? | Both releases understand the DB schema during migration |

Not every change needs to be compatible forever. The goal is to **maintain compatibility within the published support window and scope**, then retire the old version via an evidence-backed process.

### Compatibility Has Multiple Dimensions

An API can be JSON-schema compatible yet authorization-incompatible. An event can parse successfully yet be semantically misprocessed by old consumers. An image can run on a new Kubernetes version yet its readiness probe no longer reflects traffic readiness. Therefore, compatibility reviews must cover syntax, semantics, permissions, timing, performance, data, and operations.

## 3. Identify Who May Be Affected Before Designing the Change

You cannot protect consumers you do not know exist. Before changing a contract, build a **consumer inventory** from multiple sources.

### Where to Look

- Service catalog: service refs, owners, environments, dependencies, and runtime profiles.
- API gateway: request counts by endpoint, client, and API version.
- Schema registry: producer/consumer subscriptions and schema versions.
- Queue/broker: consumer groups, lag, retention, and event age.
- Artifact/runtime inventory: image digests, deployment revisions, and pod versions.
- Repository metadata: template versions, SDK/CLI versions, generated configs.
- Audit/change records: owners, approvals, exceptions, and migration status.
- Telemetry: dependency spans and standardized, permissioned client identifiers.

### Sample Consumer Inventory

| Consumer | Owner | Current contract | Environment | Criticality | Latest evidence |
| --- | --- | --- | --- | --- | --- |
| Mobile checkout | Mobile Team | Orders API v1 | Production | High | Gateway usage |
| Web checkout | Web Team | Orders API v2 | Production | High | Client telemetry |
| payment-events-worker | Checkout | OrderCreated/v4 | Production | High | Broker subscription |
| daily-reconciliation | Finance | DB schema rev 18 | Production | High | Job/catalog metadata |
| Partner integration | Partner Ops | Orders API v1 | Production | High | API route usage |
| Test harness | Quality Engineering | API v2 | Staging | Medium | CI contract tests |

This table is an example. Do not store sensitive information such as tokens, customer payloads, or personal identities in shared inventories.

### Do Not Treat a Repository Grep as a Complete Inventory

Consumers can live in released mobile apps, partner integrations, scheduled jobs, BI/ETL pipelines, webhooks, or binaries whose source is no longer inside the organization. Combine declared dependencies with runtime usage and owner confirmation. If consumers cannot be observed, explicitly document what is unverified and choose a conservative compatibility window.

## 4. Define the Compatibility Contract Before Changing Anything

A good contract answers:

- Which interface/resource is being supported?
- Which consumers are allowed to use it?
- What are the field, default, enum, and error semantics?
- How long can the old and new versions run together?
- Is a data migration required?
- Can the change cause restarts, reconnects, rescheduling, or replays?
- Which health gates and acceptance criteria must pass?
- When will the old version be deprecated/end-of-support?
- Who decides on rollback, roll-forward, or exceptions?

### Illustrative Compatibility Record

~~~yaml
apiVersion: idp.example/v1
kind: ChangeCompatibilityPlan
metadata:
  changeId: checkout-orders-region-2026-12
  ownerRef: group:default/team-checkout
spec:
  target:
    serviceRef: component:default/orders-api
    contract: orders-api/v2
  coexistence:
    oldVersion: orders-api/v1
    newVersion: orders-api/v2
    minimumWindow: 30d
  data:
    strategy: expand-migrate-contract
    oldReadersSupported: true
  rollout:
    strategy: canary
    healthGateRef: orders-api-prod-gates
  retirement:
    oldContractEndOfSupport: "2027-03-01"
  evidence:
    consumerInventoryRef: change-records/checkout/consumers
    testPlanRef: change-records/checkout/compatibility-tests
~~~

This is an illustrative IDP schema, not a Kubernetes API. Dates, windows, and strategies must be chosen based on the actual consumer inventory, risk, and organization.

## 5. The Expand–Migrate–Contract Principle

**Expand–Migrate–Contract** is a change pattern that transitions a system from an old contract to a new contract while keeping active consumers running.

~~~mermaid
flowchart LR
    A[Old contract in production] --> B[EXPAND: add compatible capability]
    B --> C[COEXIST: old and new versions work]
    C --> D[MIGRATE: move consumers and data]
    D --> E[VERIFY: prove old usage is gone]
    E --> F[CONTRACT: remove old capability]
    F --> G[New contract only]
~~~

### Three Phases

1. **Expand:** add new fields, endpoints, columns, schemas, or capabilities in a way that does not break current consumers.
2. **Migrate:** move consumers, data, and workloads by cohort; during this time, old and new versions operate together.
3. **Contract:** remove the old parts only after proving no valid consumers still need them and the recovery window has been considered.

This pattern applies to APIs, event schemas, databases, configs, templates, and platform capabilities. However, execution details differ: databases need backfilling/locking; events need retention/replay; templates need generated-project migrations; and platform bundles need controller/CRD upgrade ordering.

### Why Not Do Everything in One Release?

A single release that adds a new field, makes it required, stops the old field, and drops the DB column creates a transition with zero coexistence time. If any consumer is slow to upgrade, the system suffers an outage. Splitting into phases makes each step verifiable and recoverable.

## 6. API Evolution: Add First, Migrate Consumers, Then Remove

Suppose the current API accepts:

~~~json
{
  "orderId": "ord-123",
  "shippingAddress": {
    "city": "Ho Chi Minh City"
  }
}
~~~

The new API wants to use `fulfillmentRegion` to route orders.

### Step 1 — Expand the Contract

Add the new field as optional or with a defined default. The API continues to accept old requests.

~~~json
{
  "orderId": "ord-123",
  "shippingAddress": {
    "city": "Ho Chi Minh City"
  },
  "fulfillmentRegion": "south"
}
~~~

The server must have clear semantics when the field is absent: infer from the address, use a default, or return a validation error depending on client/version. Do not let different service instances infer differently.

### Step 2 — Migrate Consumers

- Update web/mobile/partner clients to send the new field.
- Measure usage by API version and client cohort.
- Verify the server handles old and new requests according to the published contract.
- Update SDKs and examples.
- Keep the old API response throughout the coexistence window.

### Step 3 — Contract

Once the consumer inventory confirms no valid clients are sending old requests, you can make the field required or remove API v1 under the sunset policy. Notices, usage evidence, an exception process, and a rollback/recovery plan are required.

### Do Not Turn Optional into Required Immediately

A client may cache schemas or release apps on a multi-week cycle. Partners may have even longer release processes. The API server must support both request shapes during the committed transition window.

## 7. Response Evolution: Unknown Fields, Enums, and Defaults

Clients often have hidden assumptions in parsers or exhaustive switches.

| Change | Risk | Design approach |
| --- | --- | --- |
| Adding a response field | Strict parsers may reject | Clients ignore unknown fields or use tolerant schema mode |
| Adding an enum value | Exhaustive switches may crash | Provide `UNKNOWN`/fallback behavior |
| New nullable field | Client fails to handle null | Publish nullability and test |
| Changing a default | Behavior changes despite unchanged request | Explicit opt-in or API major version |
| Changing units | Business logic error while parsing passes | New field/contract; do not reuse names |
| Changing array order | Index-dependent consumers may break | Publish ordering semantics |
| Adding pagination | Clients only read the first page | Keep old behavior or versioned contract |

### Enums Must Have an Unknown Path

For example, the old response only had `PENDING`, `CONFIRMED`, and `CANCELLED`. The new API adds `REVIEW_REQUIRED`. Old clients need to display a fallback status and avoid taking dangerous actions. If a client treats any unknown value as `CONFIRMED`, the schema parses fine, but the behavior is wrong.

### Defaults Are Part of the Contract

Changing a default timeout from 2 seconds to 10 seconds can keep requests alive longer, increase connection occupancy, and alter retry behavior. Changing default exposure from internal to public can be a severe security change. Defaults must be versioned, materialized, or replaced with explicit opt-ins.

## 8. Event Schemas: Supporting Coexisting Old Producers and Consumers

In event-driven systems, producers and consumers deploy independently. A topic can hold old messages within its retention window, new messages from new producers, and retries from dead-letter queues.

### Scenario

- Producer v1 emits `OrderCreated/v4`.
- Consumer worker v1 reads schema v4.
- Producer v2 wants to add `fulfillmentRegion`.
- Consumer worker v2 understands schema v5.

If producer v2 emits schema v5 immediately while consumer v1 is still running, old consumers may fail parsing or miss required fields.

### Safe Workflow

1. Publish schema v5 with optional fields and clear semantics.
2. Upgrade consumers first to read both v4 and v5.
3. Verify consumer v2 works with old messages in the queue/replay.
4. Upgrade producers to emit v5.
5. Monitor parse errors, retries, DLQs, and business outcomes.
6. Wait through the retention/replay window and check consumer inventory.
7. Retire v4 once no messages or consumers need it.

### Do Not Test Only New Messages

Queues can retain old messages for days or weeks. Replays from DLQs or archives can reintroduce old schemas long after producers upgraded. Consumers should support schemas within the retention/replay contract or use a controlled converter.

### Idempotency and Ordering

During consumer migration, old and new consumers may run concurrently or messages may be redelivered. Use event IDs/idempotency keys, transactional outbox/inbox where appropriate, and understand ordering by partition/key. Never let dual consumers produce the same side effect twice.

## 9. Database Schemas: Keeping Old and New Code Compatible with Data

Databases often have multiple app versions accessing them simultaneously during rolling deployments. Migrations must allow old and new code to operate throughout the coexistence window.

### Example: Renaming `customer_name` to `display_name`

**Expand:** add a new nullable column while keeping the old column.

~~~sql
ALTER TABLE customers
ADD COLUMN display_name VARCHAR(200);
~~~

**Migrate:** the new app reads `display_name` if present, falling back to `customer_name`; during transition, both can be written through a controlled mechanism. Backfill existing data in batches with checkpoints and verification.

**Contract:** only after all readers/writers/reporting jobs have migrated, data is verified, and the rollback window has passed, stop writing to the old column and then drop it.

~~~sql
-- Execute only after consumer inventory and validation pass.
ALTER TABLE customers
DROP COLUMN customer_name;
~~~

The contract command above is illustrative. Database engines have different lock/transaction/DDL behaviors; always verify execution plans, lock duration, replication lag, index builds, and rollback semantics before running in production.

### Avoid Inconsistent Dual-Writes

If the app writes two columns in two independent operations, one can succeed while the other fails. Consider transactions, temporary triggers, outboxes, a single source of truth, or write-through logic with reconciliation. Choose an observable mechanism that can be removed post-migration; do not maintain dual-writes indefinitely.

### Backfills Must Be Bounded

- Batch size and rate limits.
- Checkpoint/resume support.
- Idempotency.
- Lock/replication lag monitoring.
- Error handling and retries.
- Pre/post data validation.
- Stop conditions and an owner.
- Ability to re-run without duplicating data.

## 10. Configuration Evolution: Do Not Let New Defaults Alter Old Workloads

A runtime profile or config schema can alter default CPU, timeouts, replica counts, health paths, endpoint exposure, or retries. These changes can affect running workloads even without an app deployment.

### Strategy

- Pin profile versions for production workloads.
- Add new fields as optional before making them required.
- Preserve old defaults in old versions.
- Use explicit migrations to move workloads to a new profile.
- Display diffs/default changes in the portal.
- Revalidate environment constraints before applying.
- Record desired and observed profile versions.

### Example

A workload uses `http-standard@3.2` with `terminationGraceSeconds=30`. Profile 4.0 wants to increase this to 60 seconds. Do not silently change all workloads pinned to 3.2. Publish profile 4.0, explain the impact on rollouts/draining, let developers test in staging, and promote after SLO/termination tests pass.

## 11. Rolling Deployment: Designing for Two Concurrent Versions

Rolling deployments replace instances in batches. For a period of time, old and new pods serve traffic or process queues simultaneously.

~~~mermaid
flowchart TD
    A[All instances v1] --> B[Start v2 instances]
    B --> C[Wait for v2 readiness]
    C --> D[Route eligible traffic to v2]
    D --> E[Drain v1 instances]
    E --> F[Verify no v1 instances remain]
    F --> G[All instances v2]
~~~

### Prerequisites

- v1 and v2 are compatible with the same database schema during the coexistence window.
- API clients can call both versions or route by contract.
- Session/cache formats do not prevent v1 instances from reading data written by v2.
- Event producers/consumers handle schemas during the mixed-version period.
- Readiness passes only when an instance can genuinely accept work.
- Capacity is sufficient to support surge/overlap.
- Rolling back to v1 still works with state created by v2.

### Rolling Updates Do Not Automatically Guarantee Zero Downtime

If v2 writes data that v1 cannot read, traffic returning to v1 can fail. If both versions run a background scheduler without leader election/leases, jobs may run twice. If readiness is misconfigured, load balancers may route traffic to unready instances.

**Compatibility must be tested in a mixed-version state**, not only by testing each version in isolation.

## 12. Blue-Green and Canary: Controlled Traffic Shifting

| Strategy | How it deploys | Compatibility conditions |
| --- | --- | --- |
| Rolling | Gradually replaces instances | Old/new coexist and share state safely |
| Blue-green | Runs two fleets then switches traffic | Data/schema compatible with both fleets |
| Canary | Shifts a small traffic cohort | Metrics broken down by revision/cohort |
| Shadow | Copies traffic to the new version | Shadow version produces no side effects |
| Feature flag | Deploys code but enables behavior per cohort | Code supports both behaviors while flag exists |

### Canary Is Not Just a Traffic Percentage

Choose meaningful cohorts: region, tenant, client version, request class, or internal users. Measure error rate, latency, business outcomes, dependency load, and security events per cohort. At low traffic levels, combine with synthetic/contract tests and do not draw conclusions from just a handful of requests.

### Blue-Green Can Expose Data Incompatibility

Green may run fine once new traffic shifts over, but if you roll back to blue, blue must be able to read data green wrote. Therefore, before cutover, you need a data compatibility plan and a rollback rehearsal.

## 13. Feature Flags: Decoupling Deployment from Release

Feature flags let you deploy code supporting new behavior before enabling it for users. They are a useful tool for controlling rollouts, but flags also introduce extra state to manage.

### A Typical Workflow

1. Deploy code containing both old and new paths.
2. Set the flag default to the safe state.
3. Enable for an internal cohort or small tenant.
4. Observe SLIs/business metrics.
5. Expand by percentage/cohort.
6. Disable the flag if regressions occur.
7. Once stable, remove the old path and the flag by a set deadline.

### Metadata for Feature Flags

- Owner.
- Purpose and ticket/change record.
- Default state.
- Allowed environments/cohorts.
- Expiry/review date.
- Kill switch behavior.
- Related metrics/alerts.
- Data migration dependencies.
- Removal conditions.

### Do Not Use Flags to Replace Authorization

A security control or access permission should not depend on a flag that an app developer can toggle at will. Flags can control feature rollouts; authorization must still be enforced via identity/policy on the backend.

### Flag Debt

Long-lived flags increase the number of combinations requiring testing. Establish owners, expirations, and stale-flag dashboards. Do not simply create new flags and forget to delete old branches after rollout finishes.

## 14. Graceful Shutdown: Protecting In-Flight Work

A workload must stop cleanly during rollouts, node drains, autoscaling, or maintenance. Killing a process abruptly can drop in-flight requests, messages, or transactions.

### Shutdown Sequence for an HTTP Service

1. Receive termination signal.
2. Mark the instance as no longer accepting new requests (readiness false).
3. Wait for routing/load balancers to update endpoint state.
4. Stop accepting new connections per server semantics.
5. Drain in-flight requests/connections within the allowed budget.
6. Flush necessary telemetry/buffers.
7. Close dependency connections.
8. Exit before the termination deadline; if exceeded, the process may be force-killed.

### Kubernetes Lifecycle Must Be Accounted For

Kubernetes can execute a `preStop` hook before sending `SIGTERM`; hook duration counts toward the termination grace period. Endpoint removal and proxy/load balancer propagation are not always instantaneous. Design drain delays based on the actual data plane rather than adding an arbitrary long sleep.

### Example Workload Settings

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: api
      lifecycle:
        preStop:
          exec:
            command: ["/app/bin/drain"]
~~~

This is an illustrative example. The command must exist in the image, be idempotent, and fit within the budget. The application must still handle `SIGTERM` properly; the hook does not replace in-process lifecycle logic.

## 15. Connection Draining and Long-Lived Sessions

HTTP keep-alive, WebSockets, gRPC streams, and database connections can live much longer than a typical request.

### What Needs to Be Defined

- Time to stop accepting new connections.
- Maximum request/stream duration.
- Behavior when the server begins shutting down.
- Client reconnect/backoff strategy.
- Session affinity and session state location.
- Deadline to complete or cancel operations.
- How to notify clients of retryable vs. non-retryable failures.

### Do Not Store Session State Only in Memory If Safe Rollouts Are Needed

If subsequent requests must return to the exact same old pod to find a session, rollouts or rescheduling can lose state. Consider external session stores, stateless tokens, or appropriate replication. External session data also requires schema compatibility between old and new app versions.

### Retries Are Not the Solution for Every Disconnect

Clients should only retry safe/idempotent operations or those with idempotency keys. Retrying a payment `POST` after a connection drops can cause duplicate side effects if the server committed before the response reached the client.

## 16. Queue Workers: Stop Taking New Work and Finish In-Flight Tasks

Worker rollouts carry different risks than HTTP APIs because messages may be leased, invisible, or received but unacknowledged.

### Shutdown Sequence

1. Stop polling/receiving new messages.
2. Maintain lease/visibility timeouts for in-flight messages if required by the broker.
3. Complete in-flight processing within the allowed time limit.
4. Commit transactions/side effects per the idempotency contract.
5. Ack the message only after durable completion.
6. If unable to finish, release/nack/let the visibility timeout expire per policy.
7. Exit before the runtime force-terminates.

### Invariants

- Never ack before results are durable.
- Redelivery must not cause duplicate side effects.
- Old and new worker versions must read event schemas during the coexistence window.
- Concurrency/partition ownership must prevent duplicate processing outside the contract.
- Retries/backoff and DLQs must have bounds, alerts, and replay procedures.

### Rolling Worker Deployment

~~~mermaid
sequenceDiagram
    participant Q as Queue
    participant W1 as Worker v1
    participant W2 as Worker v2
    W1->>Q: Receive message M1
    W2->>Q: Start and become ready
    W1->>Q: Stop fetching new messages
    W1->>W1: Finish M1 and persist result
    W1->>Q: Ack M1
    Q->>W2: Deliver next message M2
    W1->>W1: Exit gracefully
~~~

If worker v2 emits a new message schema, producer/consumer compatibility must be deployed in a verified order. Do not upgrade producers before consumers can read the new messages.

## 17. Scheduled Jobs and Long-Running Work

A scheduled job can start before a new deployment happens and finish after the deployment changes. You must know which artifact/config revision a running job instance is using.

### Fields to Record for Each Run

- Run ID and logical period key.
- Artifact digest and config revision.
- Schedule version/timezone.
- Start/end times and deadlines.
- Attempt/retry count.
- Lock/lease owner and fencing token if applicable.
- Input snapshot/reference.
- Output validation status.
- Recovery/checkpoint state.

### Choosing Behavior During Deployment

- **Allow old run to finish:** suitable if old and new code can read/write the schema together without conflict.
- **Wait for completion before rollout:** suitable for short jobs with clear deadlines.
- **Cancel and resume:** safe only if checkpoints and side effects are idempotent.
- **Run new version in parallel:** requires partitioning or isolation to avoid duplicate processing.

### Preventing Two Schedulers from Running the Same Period

Use distributed locks/leases or scheduler semantics with uniqueness per logical period. A lock needs an appropriate fencing token/lease expiry so an old process cannot keep writing after losing ownership. Never rely solely on a local mutex inside a single pod.

## 18. Stateful Workloads and Protocol Compatibility

Stateful services are harder to roll out than stateless APIs because of on-disk state, replication protocols, leader election, and write ordering.

### Questions to Ask

- Can the new binary read the old data format?
- Can the old binary read the new data format?
- Must nodes be upgraded in a specific order?
- Is the replication protocol compatible between old and new versions?
- Can you downgrade after metadata/data formats have been upgraded?
- Do backups/restores share the same version compatibility?
- Can quorum and leader election survive rolling restarts?

### Upgrade Protocol

Follow the specific database/broker/operator documentation. Some systems support rolling upgrades under a version-skew policy; others require an intermediate version or a full stop. **Do not infer downgrade support just because the old image still exists in the registry.**

### Snapshots and Restores

Before incompatible format changes, take backups/snapshots and run a restore rehearsal. A successful snapshot alone is not enough; you must verify it restores on the intended version with valid data and business state.

## 19. Cache and Session Compatibility

Caches are often overlooked in compatibility planning, yet they can cause old and new versions to interpret the same key differently.

### Risks

- Serialization format changes.
- Unversioned key naming/namespaces.
- Old app reads a new object missing expected fields.
- New app writes cache entries that the old app cannot parse.
- Cache invalidation spikes database load.
- Session/token format changes while user sessions remain active.

### Strategies

- Version cache keys or payload schemas when needed.
- Support reading both old and new formats during the migration window.
- Use cache-aside with controlled fallback to the data source.
- Use TTLs sufficient for old entries to expire if semantics allow.
- Never treat cache as the sole data source without a durability contract.
- Apply rate limiting/warm-up during widespread invalidations.

A common approach is dual-read (try new key first, fall back to old key), write-new, and backfill/warm, then stop old reads once usage drops to 0. However, dual-read has cost/latency; set expirations and telemetry.

## 20. Identity, Token, and Certificate Compatibility

A change to issuer, audience, claims, signing keys, or TLS trust can break connections for old clients/workloads even if the API schema does not change.

### Key/Certificate Changes

1. Publish trust for the new key/certificate before signing with it.
2. Configure verifiers to accept both old and new during the overlap window.
3. Transition issuers/signing workloads by cohort.
4. Monitor auth failures and token ages.
5. Wait for old tokens to expire or revoke per policy.
6. Remove old trust after consumer inventory confirms zero usage.

### Token Claim Evolution

Do not abruptly rename required claims or audiences. Add optional claims, update consumers to read both, and then switch the issuer. Unknown claims should be handled per contract; authorization must never guess based on missing claims.

### Emergency Revocation

If a key is compromised, an overlap window may be unsafe. The Security Incident Commander may require immediate revocation, accepting the impact with a communication/recovery plan. Compatibility must never be used as an excuse to keep compromised credentials active.

## 21. Network, DNS, and Endpoint Changes

Changing hostnames, certificates, gateways, egress routes, or service discovery can affect client caches and connection pools.

### Hostname Transition Pattern

- Publish the new hostname and provision certificates/trust first.
- Allow clients to resolve and connect to both old and new hostnames if possible.
- Move producers/servers to the new endpoint.
- Measure traffic on the old hostname.
- Lower TTLs only when resolver/client behavior is understood; low TTLs do not force all clients to refresh on time.
- Keep the old endpoint during the deprecation window.
- Remove the old route after usage verification.

### DNS Is Not an Instant Switch

Clients may cache DNS longer than TTL, use connection pools holding old IPs, or run private resolvers. An updated DNS record does not prove all connections have migrated. Combine DNS, TLS, routing, connection draining, and client telemetry.

### Egress Allowlists

When changing dependency IPs or domains, update allowlists before shifting traffic. Do not ask app teams to manually edit shared CNI/DNS policies during an application release; use approved network bindings/capabilities.

## 22. Policy and Security Control Changes

A new policy can prevent an old workload from deploying or cause admission denials. This is a behavioral change even though application code did not change.

### Staged Policy Rollout

1. Inventory workloads and evaluate the policy in audit/report mode.
2. Triage findings: true violations, false positives, valid exceptions.
3. Publish policy version, reason codes, and deadlines.
4. Provide remediation templates and migration guidance.
5. Enforce on sandbox/canary cohorts.
6. Expand to production by risk and severity.
7. Monitor denied operations, runtime violations, and exceptions.
8. Retire time-bound exceptions.

### Do Not Grandfather Everything Indefinitely

A policy may need to block new deployments while giving existing workloads a remediation window. If risk is severe, immediate enforcement may be required under incident/security authority. Specify whether the policy applies to new creates, updates, admission of existing pods, or runtime enforcement; these points have different semantics.

### Developers Need to See the Reason

The portal should display the rule ID, affected field/resource, scope, evidence, and remediation. Do not just return `POLICY_DENIED`. At the same time, do not leak confidential policy internals or allow users to infer how to bypass it.

## 23. Runtime Profile and Provider Capability Evolution

An IDP may support Kubernetes, VMs, managed containers, and serverless. A new profile may remove a field or change a default that a provider adapter does not yet support.

### Compatibility Review

- Which API/schema versions are accepted?
- Which provider adapter versions implement the field?
- Which runtime profiles remain supported?
- Which environments/regions have the capability?
- Are there behavioral differences between providers?
- Will existing workloads be mutated?
- Will the controller reconcile old workloads again?
- Does rolling back the profile preserve new state?

### Fail Closed on Unsupported Fields

If an intent requests node affinity but a serverless provider has no concept of nodes, the API must report `UNSUPPORTED_CAPABILITY`. Do not silently ignore the field and report the workload ready. You can suggest alternative profiles/providers, but keep semantics clear.

### Existing Workloads Do Not Automatically Upgrade Profiles

A new runtime profile version should only apply to workloads pinned/migrated per policy. Do not silently change all workloads via a `stable` alias if consumers lack the authority/ability to verify impact.

## 24. Template and Generated Project Compatibility

A new template may generate projects using a new API, SDK, runtime profile, or CI workflow. Existing generated projects still have their own owners and customizations.

### Two Distinct Lifecycles

- **Template release:** determines content for newly created projects.
- **Generated project migration:** updates existing repositories.

When template 3.0 replaces `workload-api/v1` with v2, existing projects may still send v1. The backend must continue supporting v1 during the support window, or migration tooling must upgrade repositories before sunset.

### Safe Migration PRs

- Identify template version and generated file ownership.
- Preview diffs against real repositories.
- Never overwrite customizations.
- Run codemods with test fixtures.
- Build/test/lint/security scan post-migration.
- Open PRs for owner review.
- Record source/target versions and operation IDs.
- Track environment rollouts, not just PR merges.

## 25. Compatibility Windows and Deprecation Policy

A compatibility window is the period during which old and new contracts are supported together. It must be based on **consumer release cadence, data retention, replay horizon, job duration, and operational recovery windows**.

### How to Choose the Duration

Consider:
- Mobile/client update adoption and app-store release delays.
- Partner onboarding/change windows.
- Event retention and DLQ replay age.
- Long-running job duration.
- Database backfill/migration duration.
- Regional rollout duration.
- Audit/compliance retention.
- Incident rollback windows.
- Security urgency and vulnerability exposure.

Do not pick 30 days just because it is a default number. For an external consumer releasing quarterly, 30 days may be too short; for a compromised credential, a long overlap window may be unacceptable.

### What a Deprecation Notice Needs

- Affected contract/artifact and versions.
- Reason for the change.
- Replacement/target version.
- Announcement, deprecation, end-of-support, and removal dates.
- Consumer inventory/usage evidence.
- Migration guide/tooling.
- Support route and exception expiry.
- Consequences upon expiration.

## 26. Rollback and Roll-Forward: Know How Far State Has Changed

Rollback is safe when the old version remains compatible with the current state. If a migration has dropped fields, converted formats, or triggered new side effects, rolling back the image may not be enough.

### Decision Matrix

| State | Typical recovery approach |
| --- | --- |
| New code has not received traffic, data unchanged | Code/config rollback is usually simple |
| New code wrote a new field that old code ignores | Rollback possible after verification |
| Schema already contracted / old column dropped | Roll forward or verified restore/reverse migration |
| New events already published and sitting in queue | Keep consumers understanding schema or converter/replay plan |
| External side effects already occurred | Compensating actions / idempotent corrections |
| New policy blocks old workloads | Remediation/exception or controlled policy rollback |
| Key compromised | Emergency revoke; do not preserve old trust compatibility |
| Shared platform upgrade with state migration | Follow vendor/platform recovery contract |

### A Rollback Plan Must Be Defined Upfront

- Triggers and thresholds.
- Decision owner.
- Target revision.
- Data/schema compatibility.
- Traffic/queue handling.
- Side effects/compensation.
- Verification signals.
- Stop conditions and roll-forward fallback.

**`git revert` is not a complete rollback.** It only changes the source revision; provider state, databases, messages, caches, external effects, and credentials may already have changed.

## 27. Consumer-Driven Contract Tests and Compatibility Suites

Testing a new version in isolation does not prove compatibility with an old version.

### Test Matrix

| Test | What it proves |
| --- | --- |
| Old consumer × new provider | Backward compatibility |
| New consumer × old provider | Forward compatibility |
| Old app × expanded DB schema | Old code still works |
| New app × old/new data records | Mixed data compatibility |
| Old/new producer × old/new consumer | Event coexistence |
| Old/new pods during rolling update | Temporal compatibility |
| New runtime profile × old workload | Operational compatibility |
| New policy × existing workload | Enforcement/exception behavior |
| Rollback old app after new writes | Recovery compatibility |
| Long-running job across deploy | Work completion correctness |

### Contract Tests in CI

- Schema compatibility diffs.
- Provider contract tests.
- Consumer-driven contracts.
- Golden fixtures of old payloads.
- Database migration tests on snapshots/representative data.
- Generated template project builds.
- Adapter conformance tests.
- Runtime mixed-version tests.
- Security negative tests.

You do not need to test infinite combinations; choose a matrix based on criticality, version support windows, and failure modes. However, you must test **coexistence states that can actually occur**, not just latest-to-latest.

## 28. Staging and Production-Like Validation

Staging should simulate conditions that can break compatibility:
- Old supported client/consumer versions.
- Data containing both old and new records.
- Queues containing old messages and DLQ replays.
- Workloads with long-lived connections and running jobs.
- Policy/quota/network differences from production.
- Traffic/capacity sufficient to test surge and drain.
- Provider/runtime versions matching production in the compatibility matrix.

Staging does not need a copy of production data. Use synthetic/masked data with appropriate distributions and edge cases. Also check staging permissions and secret bindings; avoid using production credentials to make tests realistic.

### Required Rehearsals

- Upgrade in exact production order.
- Pause/resume between each phase.
- Simulate partial failures.
- Rollback/roll-forward.
- Verify data and business invariants.
- Record duration and resource/cost impact.

## 29. Observability for Mixed-Version Operation

During rollouts, dashboards showing only service-level aggregates can mask errors in the new cohort.

### Useful Labels and Dimensions

- Service/environment/region.
- Artifact digest or release ID (using controlled-cardinality dimensions).
- API/schema version.
- Runtime profile/provider adapter version.
- Deployment cohort/revision.
- Client class or consumer group.
- Operation status/reason code.

Do not put user IDs, order IDs, tokens, or raw payloads into metric labels. Correlation IDs can reside in permissioned logs/traces.

### What to Monitor?

- Request success/latency by API version and cohort.
- Error codes/unknown enums/validation failures.
- Event parse errors, retries, oldest message age, DLQs.
- Old/new DB reads/writes and backfill progress.
- Job duration/deadlines/output validation.
- Readiness/drain duration/forced terminations.
- Auth failures and certificate/token versions.
- Policy deny rates.
- Consumer usage of old contracts.
- Rollback and recovery status.

### Missing Telemetry Does Not Mean Pass

If a canary collector loses data, the rollout gate must transition to `UNKNOWN`/`PAUSED` or require alternative checks. Never use green metrics from before the deployment as evidence for the new revision.

## 30. Migration State Machine and Self-Service Operations

An IDP can model migrations as trackable operations rather than stateless scripts.

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> PLANNED
    PLANNED --> VALIDATED
    VALIDATED --> EXPANDING
    EXPANDING --> MIGRATING
    MIGRATING --> VERIFYING
    VERIFYING --> CONTRACT_READY
    CONTRACT_READY --> CONTRACTING
    CONTRACTING --> COMPLETED
    VALIDATED --> BLOCKED
    MIGRATING --> PAUSED
    VERIFYING --> PAUSED
    PAUSED --> MIGRATING
    PAUSED --> ROLLING_BACK
    ROLLING_BACK --> RECOVERED
    CONTRACTING --> PARTIAL_FAILURE
~~~

### What an Operation Record Needs

- Operation ID, service, owner, and environment.
- Source/target contract versions.
- Consumer inventory snapshot.
- Expected revision and compatibility plan.
- Migration steps, preconditions, and postconditions.
- Data/schema state and checkpoints.
- Approvals/exceptions.
- Logs, metrics, and provider resource IDs.
- Current phase, failure reason, and recovery action.

### Illustrative API

~~~text
POST /v1/compatibility-plans
POST /v1/migrations/{migrationId}/validate
POST /v1/migrations/{migrationId}/apply
GET  /v1/migrations/{migrationId}
POST /v1/migrations/{migrationId}/pause
POST /v1/migrations/{migrationId}/resume
~~~

These endpoints are illustrative. Apply requires authorization, an idempotency key, an expected revision, policy re-evaluation, and auditing. A retry must never run a backfill or side effect twice outside defined semantics.

## 31. Emergency Incompatible Changes

There are cases where a compatibility window cannot be maintained: a compromised credential, an actively exploited vulnerability, data exposure, a critically broken protocol, or an immediate provider retirement requirement.

### What Emergency Changes Must Balance

- Identify the risk of continuing to support old behavior.
- Identify affected consumers and user impact.
- Choose the minimum revocation/blocking scope sufficient to mitigate the risk.
- Prepare a fallback/migration path if possible.
- Assign an Incident/Security decision owner.
- Communicate and escalate rapidly.
- Record exceptions/decisions/audits.
- Monitor failed requests/workloads and support recovery.
- Post-incident, add compatibility tests or architectural changes.

Never use compatibility as an excuse to delay security revocation. At the same time, do not ignore the impact: have a plan for consumers to upgrade and recover cleanly.

## 32. Changing Platform Capabilities Without Breaking Workloads

A runtime platform may upgrade Kubernetes, CNI, gateways, admission controllers, telemetry collectors, CSI, or provider adapters. These changes typically affect multiple services simultaneously.

### Workflow

1. Inventory clusters, capabilities, and consumers.
2. Check API deprecations, CRDs, and provider/runtime support.
3. Identify workload versions needing migration.
4. Run policy audits and compatibility suites.
5. Upgrade a sandbox/canary cluster.
6. Test HTTP, worker, scheduled job, and stateful workloads.
7. Roll out by cluster/zone/tenant.
8. Verify SLOs, DNS, gateways, storage, identity, and telemetry.
9. Update the capability registry and observed versions.
10. Retire the old bundle after consumers have migrated.

### Do Not Upgrade Everything in One Inseparable Change

If CNI, gateway, collector, and node image all change together, pinpointing root causes during failures becomes difficult. Split releases by dependency and blast radius; if they must be bundled, ensure integration evidence and a rollback/roll-forward plan for the entire set.

## 33. Case Study: Adding Fulfillment Region for Checkout Without Stopping the System

**Context:** `orders-api` stores `customer_name`, `payment-events-worker` reads `OrderCreated/v4`, and `daily-reconciliation` reads the database on a schedule. Checkout wants to add `fulfillmentRegion` to route orders.

### Step 1 — Inventory and Contract

The team identifies mobile/web/partner clients, worker consumers, BI jobs, and the reconciliation job. API v1 must still accept old requests. The DB has many records lacking a region. Event v4 sits inside the broker retention window.

### Step 2 — Expand Database and API

The DB adds a nullable `fulfillment_region`. The API adds an optional field with tested fallback logic. API responses may return the new field, but old clients must ignore unknown fields. Do not drop `customer_name` or require every client to send region immediately.

### Step 3 — Upgrade Consumers Before Producers

Worker v2 is deployed to read both event v4 and v5; old message replay and idempotency are tested. The reconciliation job is upgraded to handle records missing region via fallback rules and explicitly log data-quality metrics.

### Step 4 — Backfill Data

Run the backfill in batches with checkpoints, rate limits, and validation. Reconcile record counts, region mappings, and exception records. Do not enable new routing for records with undetermined regions if business rules require manual review.

### Step 5 — Migrate Clients and Producers

Web/mobile/partner clients are upgraded by cohort to send `fulfillmentRegion`. API usage telemetry identifies which clients still use old requests. Producers emit event v5 once consumers are ready; workers continue reading v4 throughout the retention/replay window.

### Step 6 — Canary Business Behavior

Enable new routing for a small cohort. Monitor order success, fulfillment latency, misrouted orders, worker lag, retries/DLQs, and database load. If business outcomes degrade, turn off the feature flag and revert to the fallback path; keep the expanded schema so no data is lost.

### Step 7 — Contract

Only after all clients have migrated, the queue holds no v4 messages within the replay window, and jobs/reporting have migrated does the team:
- Mark API v1 / old fields deprecated.
- Stop writing to `customer_name` per plan.
- Drop old fields/columns in a separate change after the recovery window.
- Retire event schema v4 after consumer confirmation.
- Update the catalog, compatibility matrix, and runbooks.

### Completion Evidence

- Consumer inventory shows zero active old clients or approved exceptions.
- Old/new contract tests pass.
- Backfill/data validation passes.
- Zero schema-related event parse/DLQ errors.
- Jobs ran successfully through a business cycle post-migration.
- Desired/observed versions match in production.
- Business owner accepts the results.

## 34. Metrics for Measuring Compatibility Engineering Quality

| Metric | Meaning |
| --- | --- |
| Change failure rate | Percentage of changes causing incidents, rollbacks, or hotfixes |
| Consumer migration completion | Percentage of consumers moved to the target version |
| Deprecated-version usage | Usage level of contracts nearing end of support |
| Mixed-version incident count | Incidents occurring during the coexistence phase |
| Compatibility test escape rate | Breaking changes slipping past CI into production |
| Forced termination count | Workloads failing to drain in time during rollouts |
| Event schema parse/DLQ rate | Whether consumers can parse old/new messages |
| Migration duration and retry count | Ability to complete migrations safely |
| Rollback success rate | Whether recovery succeeds after state changes |
| Old API request share | Which consumers still depend on old APIs |
| Template migration success | Generated projects upgrading without conflicts |
| Policy deny after release | Whether policy changes caused unexpected blocks |
| Time to identify affected consumers | Whether inventory/telemetry is sufficient |
| User-visible error during change | Actual impact on users |

Do not optimize solely for change lead time. A fast change that causes downtime, data inconsistency, or consumer breakage is not an improvement. Measure delivery speed, reliability, migration cost, and developer experience together.

## 35. Anti-Patterns When Designing Changes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Big-bang schema/API change | Old consumers fail simultaneously | Expand–Migrate–Contract |
| Testing only latest against latest | Misses mixed-version states | Old/new compatibility matrix |
| Adding a field and making it immediately required | Old clients cannot send it | Optional → migrate → required |
| Upgrading producer before consumer | Messages fail to parse | Consumer-first rollout |
| Dropping columns before old pods stop | Runtime errors during rolling deploys | Contract after inventory/verification |
| Retrying every request after disconnect | Duplicate side effects | Idempotency and retry classification |
| Force-killing workers mid-processing | Lost or duplicate messages | Stop intake, drain, ack at the right time |
| Running scheduled jobs in parallel without locks | Duplicate period processing | Leases / unique logical periods |
| Canary measuring only service aggregates | New revision errors masked | Metrics by cohort/version |
| Rolling back image while ignoring DB/event state | Old code does not understand new state | Recovery compatibility plan |
| Changing profile defaults for all workloads | Unintended behavioral changes | Pin profiles, migrate explicitly |
| Template update overwriting projects | Customizations lost | Generated-file ownership and migration PRs |
| DNS switch followed by immediate old endpoint removal | Old client caches/connections fail | Overlap windows and usage telemetry |
| Enforcing policies without prior auditing | Old workloads unexpectedly blocked | Report, remediate, canary |
| No owner for old contracts | Deprecation never finishes | Consumer inventory and accountable owner |

## 36. Compatible Change Design Checklist

### Before the Change

- [ ] Identify the contract/artifact/version being changed.
- [ ] Build a consumer inventory from catalog, runtime, gateway, broker, and repositories.
- [ ] Identify data state, queue retention, long-running jobs, and cache/session usage.
- [ ] Define required backward/forward/temporal compatibility.
- [ ] Assign an owner, support window, risk level, and rollback/roll-forward decision.
- [ ] Write a compatibility plan and acceptance criteria.

### During Development

- [ ] Prefer additive changes and explicit defaults.
- [ ] Use Expand–Migrate–Contract when old and new must coexist.
- [ ] Write provider/consumer contract tests and old/new fixtures.
- [ ] Check unknown fields/enums, auth, and semantic behavior.
- [ ] Design migrations/backfills with checkpoints and idempotency.
- [ ] Verify runtime/provider/profile compatibility.
- [ ] Add feature flags/kill switches where appropriate with clear owners/expiries.

### During Rollout

- [ ] Test mixed-version states, surge capacity, and connection draining.
- [ ] Workers stop taking new messages and safely finish/release in-flight work.
- [ ] Scheduled jobs have run identities, locks/leases, and recovery semantics.
- [ ] Canary by revision/cohort with business SLIs.
- [ ] Monitor schema errors, retries, DLQs, data validation, and policy denies.
- [ ] Pause if health data is stale/unknown.
- [ ] Ensure rollback does not corrupt data or created side effects.

### After Rollout

- [ ] Verify observed state and consumer adoption.
- [ ] Wait through appropriate queue/replay/job/recovery windows.
- [ ] Confirm old usage is 0 or covered by approved exceptions.
- [ ] Contract/remove old parts in a separate change.
- [ ] Update catalog, support matrix, docs, and runbooks.
- [ ] Retire temporary flags, shims, compatibility code, and exceptions by deadline.
- [ ] Record lessons and metrics to improve the process.

### Self-Check Questions

1. Why does a rolling deployment always require considering mixed-version compatibility?
2. When adding a new request field, why should it be optional before becoming required?
3. Why should consumers usually be upgraded before producers in an event schema migration?
4. A database migration added a new column; what conditions must be met before dropping the old column?
5. Why does rolling back an image not guarantee rolling back data/schema state?
6. How should a worker handle in-flight messages upon receiving `SIGTERM`?
7. Why does a scheduled job need a logical period key and distributed lease?
8. How can a canary appear healthy when the stable revision masks canary errors?
9. Why does updating a DNS record not mean all clients have switched endpoints?
10. In a key compromise scenario, why might security revocation have to break the compatibility window?
11. What evidence indicates an old API/schema version can be retired?
12. How do you distinguish a template update for new projects from a migration for existing generated repositories?

**Conclusion:** Designing changes compatible with users and running workloads requires accounting for the entire transition period: old consumers, new providers, coexisting pod versions, old/new data, queued messages, running jobs, and dependencies with their own caches/connections. An IDP should provide consumer inventories, contract tests, migration plans, rollout gates, graceful lifecycles, versioned observability, and deprecation workflows. With Expand–Migrate–Contract, additive changes, cohort-based rollouts, and verified recovery plans, the platform can evolve incrementally while active users and workloads continue completing their work.

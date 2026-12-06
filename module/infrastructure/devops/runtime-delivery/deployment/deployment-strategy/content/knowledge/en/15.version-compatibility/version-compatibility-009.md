# Testing Contracts and Communication Flows Across Version Combinations

## 1. Why Must We Test Multiple Version Combinations?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, you learn how to compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; and practice traffic shifting, health checks, release observation, ensuring data compatibility, and rollback on Kubernetes or cloud platforms. When N and N+1 coexist, the system is not just two isolated binaries—it consists of many communication flows across clients, APIs, workers, producers, consumers, and databases.

A unit test on N+1 may pass while client N still fails to send requests to server N+1. A new API may return valid responses to new clients yet break old clients by adding an unknown enum. Producer N+1 may emit events valid under the new schema while running consumer N fails to deserialize them from the queue. A migration may succeed yet binary N can no longer read post-migration data.

Therefore, contract testing must verify that **components can communicate with one another at every rollout stage**. Instead of testing only N with N or N+1 with N+1, teams must select realistic combinations that can appear across Rolling Update, Blue-Green, Canary, worker rollouts, and client lifecycles.

After this lesson, you will be able to:

- Identify contracts for synchronous APIs, asynchronous events, databases, caches, and integration interfaces.
- Build N/N+1 version combination matrices for consumers/providers and readers/writers.
- Design consumer-driven contract tests and provider verifications.
- Test backward/forward compatibility using schemas, fixtures, and mixed-version integration tests.
- Integrate contract tests into CI/CD and gate rollouts on them.
- Recognize the limits of contract testing and complement them with data, performance, security, and rollback tests.

## 2. What Is a Contract and What Does Contract Testing Verify?

A contract is an agreement on how two components communicate. It specifies the structure and semantics of requests, responses, messages, events, schemas, or protocols relied upon by both sender and receiver.

An API contract may define:

- HTTP methods, paths, headers, and authentication.
- Required/optional fields, data types, nullability, and valid values.
- HTTP statuses, error formats, and retry semantics.
- Pagination, ordering, timeouts, and idempotency.
- Business meaning, units, timezones, and key invariants.

An event contract may define event type, schema version, event ID, keys, ordering, delivery semantics, retries, and how consumers handle unknown fields.

**Contract testing** verifies that one side supplies data or behavior matching the agreement required by the other side. It catches communication-breaking changes before concurrent production deployment.

Contract testing alone does not prove the entire system is business-correct, handles load, is secure, or stays data-consistent. It focuses on communication boundaries. Combine it with unit, integration, end-to-end, migration, load, security, and rollback tests.

## 3. Identifying Communication Pairs to Test

For synchronous communication, one side is typically the consumer/client and the other is the provider/server. For asynchronous systems, producers emit messages/events and consumers receive them. For databases, the application is the reader/writer and the database schema is the storage contract.

| Boundary | Consumer/Reader | Provider/Writer | Contract to Verify |
| --- | --- | --- | --- |
| REST/HTTP API | Mobile app, frontend, calling service | API server | Request/response, status, auth, fields, errors, and semantics |
| gRPC | gRPC client | gRPC server | Protobuf schema, methods, status, metadata, and timeouts |
| Message queue | Worker/consumer | Producer/service emitting events | Event schema, keys, ordering, retries, idempotency |
| Database | Application, reports, batch jobs | Migrations and write code | Columns, types, constraints, enums, null/defaults, and semantics |
| Cache | App version reading cache | App version writing cache | Keys, serializer, TTL, and formats |
| Authentication | API/client verifying token | Identity provider/issuer | Claims, audience, issuer, signatures, and key rotation |
| File/object | Importer/downloader | Exporter/uploader | Format, encoding, metadata, version, and checksums |

One service can be both a consumer and a provider. For example, `orders-api` calls `payment-api` while also emitting `OrderCreated` to workers. List contracts per boundary, not merely per service name.

## 4. Version Matrix for Synchronous Communication

Suppose client and server have two versions, N and N+1. During rollout, these combinations can occur:

| Client | Server | Question to Verify |
| --- | --- | --- |
| N | N | Existing behavior still works |
| N | N+1 | Does the new server still accept requests and return responses old clients understand? |
| N+1 | N | Can the new client call the old server while the server has not upgraded yet? |
| N+1 | N+1 | Do both new sides operate properly under the new contract? |

Not every system needs to support all four combinations. For example, if client N+1 releases only after server N+1 is ready, N+1 → N may fall outside permitted topologies. However, that decision must be enforced by rollout order, capability negotiation, or version gates; never skip tests based on a mere assumption that both upgrade together.

For public APIs, mobile clients can outlive server rollouts. The N → N+1 combination is critical because the new server must serve old clients for a long time. In an internal service mesh, N+1 → N can occur when a new service calls an un-updated dependency.

### 4.1. Selecting Combinations Based on Actual Topology

Before writing tests, answer:

1. Can Rolling Update cause two server versions to receive requests concurrently?
2. Are clients deployed independently from servers?
3. Can service N+1 call dependency N during rollout?
4. Is sticky routing or version negotiation used?
5. Are there old external clients, batch jobs, partner integrations, or offline devices?
6. Could rollback revert the server to N while client N+1 remains active?

From the answers, select which matrix cells must pass. Every required cell needs tests and concrete evidence.

## 5. Producer/Consumer Matrix for Events and Queues

With asynchronous messaging, producers and consumers may deploy at different times. Messages can stay in queues after rollout finishes, so the contract lifetime can exceed Pod overlap duration.

| Producer | Consumer | What to Test |
| --- | --- | --- |
| N | N | Old events continue processing properly |
| N | N+1 | New consumer reads old events, missing fields, and legacy data |
| N+1 | N | Old consumer can read new events, or producer preserves compatible format |
| N+1 | N+1 | New events are processed accurately with intended delivery/side-effect semantics |

If consumer N cannot read N+1 events, deploy compatible consumers before enabling the producer to emit the new schema, or use a separate versioned topic with a migration workflow. Never assume queues are empty at deploy time; old messages may be retried, replayed, or sit in dead-letter queues for days.

### 5.1. Testing Properties Beyond Message Structure

Event contracts must also verify:

- Event type and schema version.
- Event ID, aggregate key, and partition key.
- Per-aggregate ordering if business rules require it.
- Delivery semantics (at-least-once, at-most-once, or other guarantees).
- Consumer idempotency and duplicate handling.
- Retries, poison messages, dead-letter handling, and replays.
- Optional fields, new enums, nulls/defaults, and unknown fields.
- Timestamps, timezones, sequences, and correlation IDs.

A valid schema does not ensure correct business processing. For example, a `PaymentCaptured` event may have valid fields yet cause the consumer to record payment twice if it is not idempotent.

## 6. Types of Contract Tests to Combine

| Test Type | Primary Question | When to Use |
| --- | --- | --- |
| Consumer-driven contract (CDC) | Does the provider satisfy actual consumer needs? | Multiple clients/services depend on an API and breaking changes must be caught early |
| Provider contract verification | Does the provider satisfy published consumer contracts? | Before deploying a provider or publishing a new contract |
| Schema compatibility test | Is the new schema compatible under backward/forward/full rules? | OpenAPI, JSON Schema, Avro, Protobuf, or event schema registries |
| API compatibility test | Do old and new requests/responses work across version combinations? | REST/gRPC and public/internal APIs |
| Mixed-version integration test | Can binaries of different versions communicate in one shared environment? | Rolling Update, Blue-Green, Canary, and worker rollouts |
| Replay/fixture test | Can consumers handle historical data/messages? | Queues, event stores, batches, and migrations |
| Database compatibility test | Do binaries N/N+1 run against intermediate schemas? | Expand-Migrate-Contract and releases with migrations |

Do not pick just one test type and assume full compatibility coverage. CDC verifies an API provider without testing database migrations; a schema registry blocks breaking schemas without verifying event semantics.

## 7. Consumer-Driven Contract Testing

Consumer-driven contracts (CDC) start from consumer needs. The consumer specifies the requests it sends and the parts of responses it actually uses. Contracts are stored as independently verifiable versioned artifacts. The provider runs verification to prove its current implementation satisfies those interactions.

General workflow:

1. The consumer writes tests for the interactions it requires.
2. Tests produce a contract artifact, typically recording provider, consumer, version, and interactions.
3. The contract is published to a shared repository/broker.
4. The provider fetches relevant contracts and runs verification against its implementation.
5. The pipeline records verification results by provider version and contract version.
6. The release pipeline checks that the provider version being deployed is verified against all supported consumers.

```mermaid
flowchart TD
    C[Consumer N / N+1] --> T[Consumer contract tests]
    T --> A[Versioned contract artifact]
    A --> B[Contract repository / broker]
    B --> V[Provider verification]
    P[Provider N+1 build] --> V
    V --> R[Verification result]
    R --> G{All required consumers pass?}
    G -->|Yes| D[Allow next release step]
    G -->|No| X[Block release and fix contract/implementation]
```

CDC tells providers what consumers actually depend on rather than relying solely on API docs. However, it covers only interactions declared by consumers. If consumer tests omit a field or edge case, provider verification will not catch that unstated requirement.

### 7.1. Specify Required Interactions Without Over-Constraining Details

If a consumer needs only `order_id` and `status`, the contract does not have to lock down every unrelated response field. Overly rigid contracts cause harmless additive changes to fail tests. Overly loose contracts can miss critical changes.

Specify explicitly:

- Required fields used by the consumer.
- Required data types and constraints.
- Statuses/errors handled by the consumer.
- Required headers/auth.
- Semantics such as pagination, ordering, idempotency, and timeouts when the consumer relies on them.
- Extensible fields or behaviors the consumer must safely ignore.

### 7.2. Provider Verification

Provider verification executes contract interactions against the real provider or a trustworthy test harness. Verify status codes, headers, bodies, authentication context, and relevant input conditions.

Never mock the provider to return the exact expected response and call the provider verified. Tests must run against the actual provider implementation or a representative verification environment. When interactions depend on a database, create consistent fixtures and clean up afterward.

### 7.3. Managing Contract Versions

Each contract artifact must record consumer version, provider name, commit/build version, creation timestamp, and verification status. When consumer N is replaced by N+1, do not delete contract N right away if client N remains supported.

Use the compatibility matrix to determine which consumer contracts are mandatory for a provider release. Retire old contracts only when usage/retention policies confirm no consumer N remains, not merely because contract N+1 exists in the repository.

## 8. Testing an API Contract by Example

Suppose client N calls an order retrieval endpoint:

```http
GET /api/orders/ORD-1001 HTTP/1.1
Accept: application/json
Authorization: Bearer <token>
```

Server N returns:

```json
{
  "order_id": "ORD-1001",
  "status": "PAID",
  "total": 125000
}
```

Server N+1 adds an optional field:

```json
{
  "order_id": "ORD-1001",
  "status": "PAID",
  "total": 125000,
  "delivery_window": null
}
```

If client N ignores unknown fields and the contract permits it, the client N / server N+1 pair can pass. However, if the client uses strict deserialization, run contract tests using client N's actual parser.

Example test cases:

| Case | Request | Provider | Expectation |
| --- | --- | --- | --- |
| API-01 | Client N request | Server N | Response N matches contract |
| API-02 | Client N request | Server N+1 | New field not required; old response still understood |
| API-03 | Client N+1 request | Server N | Mandatory only if topology allows new client calling old server |
| API-04 | Client N+1 request | Server N+1 | New contract passes |
| API-05 | Valid and invalid tokens/roles | Server N+1 | Status/auth semantics unchanged unless designed |
| API-06 | Missing/null/unknown optional fields | Server N+1 | Defaults and validation follow rules |

Tests should verify both response schema and semantics: which unit `total` uses, valid `status` values, whether the endpoint has side effects, and whether errors are safe to retry. Syntactically valid JSON alone does not prove contract correctness.

## 9. Schema Compatibility for OpenAPI, JSON Schema, Protobuf, and Avro

Schema formats have differing compatibility rules. Use ecosystem-appropriate schema checkers while still verifying semantics and consumer behavior.

### 9.1. OpenAPI / REST

Check changes:

- Removing or altering paths/methods.
- Adding required request fields.
- Changing types, formats, enums, or nullability.
- Changing status codes or error bodies.
- Changing authentication/authorization.
- Changing pagination, ordering, defaults, and semantics.

Adding response fields is often compatible with tolerant clients, yet not guaranteed for strict parsers. Adding enum values can break old clients even when the OpenAPI schema validates cleanly.

### 9.2. JSON Schema

Verify `required`, `type`, `enum`, `additionalProperties`, `oneOf/anyOf`, defaults, and nullability. In particular, `additionalProperties: false` can make consumers reject new fields. Agree upfront whether readers ignore unknown fields or reject them.

### 9.3. Protocol Buffers / gRPC

When modifying `.proto` files:

- Never reuse deleted field numbers; reserve field numbers/names where appropriate.
- Never change wire types or semantics of active fields.
- Add new fields so old clients can ignore them.
- Test new enums with old clients and fallbacks for unknown values.
- Retain old services/methods while old clients still call them.

A wire-compatible schema can still be semantically incompatible if units or meanings changed.

### 9.4. Avro or Event Schema Registries

Choose the compatibility mode (backward, forward, full, or transitive variants) matching how consumers read history. For instance, a consumer may read only new events or replay data across multiple old schema versions. Check transitive compatibility whenever any historical version can appear in queues, logs, or data lakes.

Do not rely solely on schema registry status. Run consumer tests with protected real event fixtures covering enums, nulls, missing fields, and old messages.

## 10. Testing Event Contracts and Replay

Suppose `OrderCreated` N has `order_id`, `customer_id`, and `created_at`. N+1 adds `delivery_window`.

Old event:

```json
{
  "event_type": "OrderCreated",
  "schema_version": 1,
  "event_id": "evt-100",
  "order_id": "ORD-1001",
  "customer_id": "CUS-10",
  "created_at": "2026-11-30T07:00:00Z"
}
```

New event:

```json
{
  "event_type": "OrderCreated",
  "schema_version": 2,
  "event_id": "evt-101",
  "order_id": "ORD-1002",
  "customer_id": "CUS-11",
  "created_at": "2026-11-30T07:05:00Z",
  "delivery_window": null
}
```

Tests must verify:

1. Consumer N+1 reads schema 1 events.
2. Consumer N reads schema 2 events if N can still receive those messages.
3. Consumers handle duplicate events without triggering side effects twice.
4. Events missing optional fields fall back properly.
5. Events with unknown enums/fields are handled per policy.
6. Old events in DLQ/replay still process cleanly after deployment.
7. Ordering and partition keys preserve business invariants.

Replay tests should use representative fixtures from all supported schema versions. Protect real data, strip sensitive fields, and avoid triggering production side effects during replays by pointing consumers at sandbox databases, mock providers, and dedicated queues.

## 11. Database Contracts and Intermediate Schemas

A database contract is not just a migration statement succeeding. It covers schemas, constraints, data semantics, and concurrent access by different binary versions.

### 11.1. Testing Intermediate Schema States

For Expand → Migrate → Contract migrations, test at minimum:

| Schema State | Binary N | Binary N+1 | Expected Result |
| --- | --- | --- | --- |
| S0: old schema | PASS | PASS if N+1 supports old schema | N+1 can deploy before migration completes if designed to |
| S1: expanded schema | PASS | PASS | Both versions run concurrently |
| S2: backfilled / dual-format data | PASS if N remains in rollback window | PASS | Readers handle both old and new data |
| S3: contracted schema with old structures dropped | Old N no longer supported | PASS | Reached only when N and all old consumers no longer need old schema |

If N+1 runs only from S1 onward, pipelines must guarantee Expand completes before N+1 deploys. If N cannot run on S2, defer writing new formats or upgrade N/consumers first.

### 11.2. Migration and Backfill Testing

- Run migrations on a copy matching production scale and distribution.
- Check duration, locks, I/O, WAL/replication lag, and resumability.
- Create fixtures with nulls, duplicates, legacy values, malformed data, and large records.
- Run N and N+1 queries against each schema state.
- Verify backfill does not overwrite newer data and can be re-run safely.
- Check business invariants before and after migration.

### 11.3. Data Rollback Testing

After N+1 has written data, start binary N against that same test database. If N cannot read it, workload rollback is unsafe. Change write behavior, add compatibility readers, or prepare a tested forward-fix/reconciliation procedure.

Do not run `DROP COLUMN` or destructive migrations during the N rollback testing phase. Contract must have its own gate after the compatibility window ends.

## 12. Testing Cache, Session, and Authentication Contracts

### 12.1. Cache

Create cache fixtures written by N and by N+1. Verify both versions read allowed formats. If formats are incompatible, use versioned keys like `cart:v1:{id}` and `cart:v2:{id}`; test cache misses, TTLs, invalidation, and database fallbacks.

### 12.2. Sessions and Tokens

Verify tokens created by issuer N are accepted by validator N+1, and tokens created by issuer N+1 are accepted by validator N if topology requires it. Check `iss`, `aud`, `exp`, `nbf`, claims, signature algorithms, and key rotation. Never place real production tokens in test artifacts.

### 12.3. Configuration

Test N and N+1 with old configs, new configs, missing fields, and unreachable config providers. Renaming environment variables or changing config semantics requires a transition phase supporting both old and new keys.

## 13. Mixed-Version Integration Tests

Standalone contract tests inspect individual boundaries. Mixed-version integration tests run multiple versions together in a single test environment to verify realistic rollout topologies.

Example test environment includes:

- API N and API N+1 receiving traffic concurrently.
- Worker N and worker N+1 consuming test queues per rollout configuration.
- Database at the Expand schema state.
- Cache namespaces/formats as planned.
- Client N and client N+1.
- Mock payment provider or sandbox dependency.

Flows to run:

1. Client N sends requests to API N+1.
2. Client N+1 sends requests to API N if supported.
3. API N+1 writes data, then API N reads it back.
4. Producer N+1 emits events; consumer N processes them if N remains active.
5. Producer N emits old events; consumer N+1 processes them.
6. Workers N and N+1 process messages per ownership rules without unintended duplicates.
7. Roll back to API N after N+1 has written a set of test data.
8. Inject retries, timeouts, duplicate messages, and Pod restarts while mixed versions coexist.

You do not need to test the full Cartesian product if many services and versions exist. Pick topologies that can arise during rollout and high-risk pairs; document which combinations are supported and which are prevented by deployment ordering.

## 14. Integrating Contract Tests into CI/CD

Contract tests must run early enough to catch failures before release artifacts are promoted.

```mermaid
flowchart TD
    A[Pull request] --> B[Unit and schema lint]
    B --> C[Consumer contract tests]
    C --> D[Publish contract artifact]
    D --> E[Provider verification]
    E --> F[Mixed-version integration tests]
    F --> G[Migration/replay/rollback checks]
    G --> H[Build immutable artifact]
    H --> I[Deploy staging or pre-production]
    I --> J[Canary / progressive rollout]
    J --> K[Observe contract-related signals]
    K --> L[Promote or rollback]
```

A pipeline can enforce gates like:

| Gate | Checks | Condition to Proceed |
| --- | --- | --- |
| Consumer pull request | Contract interactions and schemas | Consumer contracts pass |
| Provider pull request | Verify all supported consumers | No mandatory interaction fails |
| Integration | Mixed-version API/event/DB | Supported rollout combinations pass |
| Migration | Expand/backfill/contract rehearsal | Intermediate schemas compatible with evidence |
| Pre-production | Replay, load, security, and rollback rehearsal | No critical blockers remain |
| Production Canary | Runtime compatibility telemetry | Guardrails met before increasing traffic |

If provider verification fails, never simply update the contract to make tests pass. Verify whether the change is intentional or the provider broke consumer expectations. Contract updates must be reviewed alongside code changes and version bumps.

### 14.1. Pre-Deploy Compatibility Checks for Providers

A provider's release pipeline should verify:

- Which consumer versions are currently supported.
- The latest contract artifacts and still-valid older contracts.
- Provider verification results for the exact build/commit.
- Schema compatibility against running versions.
- Any consumers potentially missed due to unpublished contracts or stale metadata.

For public clients, you cannot know every consumer ahead of time. Combine version support policies, usage telemetry, deprecation notices, and API compatibility rules.

### 14.2. Pre-Deploy Compatibility Checks for Consumers

A new consumer can deploy before a new provider once backward compatibility is verified. Consumer pipelines should run contracts against the current provider version and old schema fixtures. If the new consumer requires a field available only on the new provider, enforce deployment ordering or explicit capability negotiation.

## 15. Kubernetes Practice During Overlap

Suppose Deployment `orders-api` has both N and N+1 Pods during a Rolling Update. Workers run independently, queues may hold old messages, and the database has been expanded.

These commands verify workload versions and rollout status; adjust namespace/context for your lab:

```bash
# Confirm the right cluster.
kubectl config current-context

# Inspect Deployment, ReplicaSets, and Pods by version.
kubectl -n orders get deployment orders-api -o wide
kubectl -n orders get replicasets -l app=orders-api
kubectl -n orders get pods -l app=orders-api -L version -o wide

# Observe rollout and events.
kubectl -n orders rollout status deployment/orders-api --timeout=180s
kubectl -n orders describe deployment orders-api
kubectl -n orders get events --sort-by=.metadata.creationTimestamp

# View logs of a selected N or N+1 Pod.
kubectl -n orders logs <pod-name> --since=15m
```

Keep the `version` label consistent across Pod templates. These commands verify workload state—they do not run contract tests on their own. Run contract tests from CI or a test harness targeting explicitly selected endpoints/Pods.

In a lab, you can create separate Services for N and N+1 to test each version directly, then route through a Gateway or test harness simulating mixed traffic. Never send test payloads with side effects to production endpoints.

## 16. Limitations and Anti-Patterns of Contract Testing

**Testing schema only, not semantics.** `total: 1000` is still a valid number if units switched from VND (đồng) to cents. Add invariant, unit, and business-rule tests.

**Testing only N+1 with N+1.** Misses old clients, old workers, and rollbacks to N. Cover all realistic version combinations.

**Overly rigid contracts.** Byte-for-byte full-response comparisons break on harmless additive fields or changing timestamps. Lock down only what consumers actually rely on plus semantic rules.

**Overly loose contracts.** Checking only HTTP 200 without verifying fields, errors, auth, and business meaning. Tests must capture required interactions explicitly.

**Mocking the provider inside provider verification.** Proves only that mock matches mock, not the real implementation. Run verification against the real provider implementation or an equivalent harness.

**Ignoring low-volume consumers.** Batch jobs, legacy clients, or partner integrations may be absent from main suites. Use inventories, telemetry, and support windows to include required consumers.

**Testing only fresh messages.** Queues can hold old messages or DLQ replays. Include historical fixtures and replay tests.

**Deleting contract N right after deploying N+1.** Consumer N may still be active. Retire contracts only after support ends and usage evidence confirms.

**Treating passing contracts as guaranteed release safety.** Contracts do not replace load, security, data migration, chaos, observability, or rollback rehearsals.

## 17. Practice Exercise: Testing N/N+1 Combinations for Orders

An e-commerce system has:

- `orders-api` running Rolling Update between N and N+1.
- Mobile client N still supported for 30 days.
- `billing-worker` N potentially running up to 24 hours to drain the queue.
- N+1 adding `delivery_window` to the API and `OrderCreated` event.
- N+1 adding enum `AWAITING_PAYMENT`.
- Database receiving nullable column `delivery_window` before deploy.

Design a test plan:

1. Build the client/API matrix for N/N+1 and identify mandatory pairs.
2. Build the producer/consumer matrix for `OrderCreated`.
3. Determine whether consumer N can handle the new enum and what tests are needed.
4. Write contract tests for old/new API responses and old/new events.
5. Identify which schema states must be tested against binaries N and N+1.
6. Design a mixed-version integration test with worker N and API N+1.
7. Define CI gates before deploying the new API, worker, and producer.
8. Define rollback conditions while client N and worker N remain supported.
9. Determine when old fields/schemas/events can be deleted.

### Reference Solution Approach

**API:** testing client N → API N+1 is mandatory because mobile client N remains supported for 30 days. API N+1 must retain old response fields and add `delivery_window` in a way old clients can ignore. If client parsers are strict, test with the actual N binary/parser. N+1 → API N is mandatory only if topology lets new clients hit old servers.

**Event:** consumer N+1 must read old event schemas. Producer N+1 must not emit fields/enums unknown to `billing-worker` N unless the worker has a compatible fallback. Upgrade consumers before producers or emit a separate event version. Test old events in queues/DLQs and duplicate deliveries.

**Enum:** if `billing-worker` N does not recognize `AWAITING_PAYMENT`, defer emitting the new enum until worker N upgrades or all old consumers drain. Never assume a nullable `delivery_window` field automatically makes the enum compatible.

**Database:** test both the old schema and the Expand schema against binaries N and N+1. A nullable new column lets N keep running; N+1 must read unbackfilled old records. Do not run Contract during the 30-day mobile support window or while workers still process old messages.

**Rollback:** before reverting the API to N, confirm N can read records and statuses written by N+1. Otherwise halt new-format writes, forward-fix, or convert data. Image rollback alone does not revert emitted events or database state.

## 18. Contract and Version Combination Testing Checklist

### Inventory and Version Matrix

- [ ] Listed clients, APIs, workers, producers, consumers, jobs, database readers/writers, and integrations.
- [ ] Identified which N/N, N/N+1, N+1/N, and N+1/N+1 pairs can occur.
- [ ] Identified old-client support windows and queue/job lifetimes.
- [ ] Documented unsupported combinations and rollout controls preventing them.

### Contracts and Schemas

- [ ] Consumer contracts reflect real needs without locking unnecessary details.
- [ ] Provider verification runs against real implementations or equivalent harnesses.
- [ ] API schemas verify fields, enums, nullability, statuses, auth, and semantics.
- [ ] Event schemas verify versions, ordering, retries, duplicates, and replays.
- [ ] Database schemas tested across old, Expand, Migrate, and Contract states.
- [ ] Caches, sessions, tokens, and configs tested across old and new formats.

### Pipeline and Operations

- [ ] CI runs contract tests and provider verification before release.
- [ ] Mixed-version integration tests cover realistic rollout topologies.
- [ ] Historical fixtures, replay tests, and migration tests exist.
- [ ] Dashboards segment by version and track contract/runtime errors.
- [ ] Separate rollback conditions exist for binaries and data.
- [ ] Old contracts retire only when consumers are out of support with evidence.
- [ ] Owners, support windows, and Go/No-Go decisions are recorded.

## 19. Key Operational Principles to Remember

Contract testing delivers value when it mirrors the version combinations that actually communicate during rollouts and across client/message lifecycles. Start from a consumer/provider inventory, build the N/N+1 matrix, test request/response alongside events and schemas, and enforce provider verification and mixed-version tests in CI/CD.

Passing contracts do not eliminate all risk. They prove declared interactions meet the agreement within test scope. Supplement them with semantic checks, historical data tests, load tests, security tests, and rollback rehearsals. Retire old contracts or run Contract migrations only when no clients, workers, jobs, or binaries still need the old version.

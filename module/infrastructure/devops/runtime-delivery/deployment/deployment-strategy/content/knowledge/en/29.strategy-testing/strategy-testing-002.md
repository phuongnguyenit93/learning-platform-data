# Testing Contracts Between Old Versions, New Versions, and Dependent Services

## 1. Why Is Contract Testing Needed Before Deployment?

A production application rarely operates in isolation. It calls APIs of other services, reads and writes databases, publishes and consumes events, and uses caches, queues, identity providers, and cloud services. When one component is upgraded, the remaining components may still be running older versions.

During Rolling Update, Blue-Green, or Canary deployments, two versions of the same service may receive traffic concurrently. During a multi-service deployment, a provider may already be upgraded while a consumer has not yet upgraded, or vice versa. Testing only new versions against new versions can miss failures that emerge during the coexistence phase.

Examples:

- Orders v2 sends a new required field to the Inventory API, but Inventory is still running v1 and does not understand the new payload.
- Pricing v2 changes an enum; Orders v1 fails to handle the unknown enum value and throws an error.
- Event producer v2 emits `OrderCreated` schema v3 while consumer v1 only reads schema v2.
- A migration adds a new column while old code still writes to the old column; rolling back the new code causes inconsistent reads.
- A new dependency changes error codes or timeout semantics, causing old consumers to retry excessively.

**Contract testing** verifies that both communicating sides continue to adhere to agreed rules: request/response structure, data types, required fields, semantics, errors, ordering, timeouts, retries, and relevant business invariants.

The goal is to prove that version pairs can coexist during deployment and rollback windows. It serves as a critical quality gate alongside unit tests, integration tests, smoke tests, and production observability.

## 2. What Is a Contract and Who Owns It?

A contract describes how one component consumes the capabilities of another component. Contracts can cover:

- HTTP APIs: method, path, headers, request, response, status codes, and error bodies.
- gRPC: service, RPC methods, messages, and field semantics.
- Events: event type, schema, version, ordering, and delivery expectations.
- Databases: tables, columns, constraints, transactions, and query behaviors the application relies on.
- Cache/session: key format, serialized value, TTL, and invalidation semantics.
- Configuration: environment variables, config keys, default values, and missing-value handling.
- Dependency behavior: timeouts, retries, rate limits, idempotency, and authentication.

Two fundamental roles:

| Role | Responsibility | Example |
| --- | --- | --- |
| Consumer | Calls APIs, reads events, or uses capabilities | Orders calls Inventory API |
| Provider | Exposes APIs, emits events, or owns capabilities | Inventory provides stock reservation |

A single service can be both a consumer and a provider. Orders consumes the Inventory API while also publishing `OrderCreated` for Shipping and Analytics.

### 2.1. Contracts Are More Than JSON Schemas

Two payloads can be syntactically valid yet differ in semantics. For example, an `amount` field previously represented currency in major units (VND/dollars), and a new version switches to minor units (cents) while keeping the same field name and integer type. Schema validators still pass, yet consumers miscalculate money.

A contract must also record:

- Field meaning and units.
- Whether a field may be absent, null, or always required.
- Default values and semantics when a value is missing.
- Whether enums are extensible or consumers must reject unknown values.
- Which error codes are retryable, permanent, or business rejections.
- Event ordering and duplication possibilities.
- Timeout budgets, rate limits, and idempotency.
- Business invariants to preserve.

### 2.2. Contracts Have Owners and Versions

Every contract needs an owner responsible for changes, a version or revision, a consumer list, a compatibility policy, and a storage location for the definition. Without knowing which consumers rely on an old field, it is impossible to determine when it is safe to delete it.

Maintain a catalog or registry recording provider, consumer, contract version, environment, active release, and deprecation/end-of-support dates. This is operational data for rollout decisions, not merely reference documentation.

## 3. Backward Compatibility, Forward Compatibility, and Version Skew

### 3.1. Backward Compatibility

A new provider is backward compatible when it continues to support old consumers using the prior contract.

Example: Inventory v2 adds the `availableQuantity` response field while retaining the `available` field and its old semantics. Orders v1 continues reading `available` normally.

### 3.2. Forward Compatibility

A new consumer is forward compatible when it can work with an old provider or old payload that lacks the new field/feature.

Example: Orders v2 knows how to process `availableQuantity`, but if Inventory still returns `available`, Orders v2 has a compatible fallback.

### 3.3. Version Skew

Version skew occurs when related components run different versions simultaneously. This is normal in distributed deployments:

- The provider is rolled out to 100%, while the new consumer is only at 20%.
- The new consumer is deployed while the provider remains on the old version.
- A queue holds events emitted by a prior producer.
- Blue and Green read/write to the same database concurrently.
- One region has upgraded while another remains on the old version.

Never assume deployments happen atomically across the entire system. Contract designs must tolerate version combinations present during the rollout window, retry/retention window, and rollback window.

### 3.4. Consumer/Provider Compatibility Matrix

Assume provider has v1 and v2; consumer has v1 and v2:

| Consumer | Provider v1 | Provider v2 |
| --- | --- | --- |
| Consumer v1 | Known baseline | Must verify backward compatibility |
| Consumer v2 | Must verify forward compatibility/fallback | Target version pair |

A pair is marked PASS only when contract tests and required semantic checks pass. If untested, the status must be UNKNOWN—never assume compatibility by default.

### 3.5. Matrix by Rollout Order

| Deployment Order | Pairs to Test | Reason |
| --- | --- | --- |
| Provider first, consumer second | Old consumer + new provider | New provider must serve old consumer |
| Consumer first, provider second | New consumer + old provider | New consumer must tolerate old provider |
| Concurrent rollout with overlap | Old/new consumer + old/new provider | Verify all pairs possible in the overlap window |
| Consumer rollback | Old consumer + new provider | Old code must read new contract/data |
| Provider rollback | New consumer + old provider | New consumer must fall back or require a different rollback order |

There is no need to test every combination across all historical versions. Select combinations that can arise given the deployment plan, retry/retention window, and rollback policy; explicitly document any excluded combinations.

## 4. How Contract Testing Differs from Other Test Types

| Test Type | Core Question | Scope |
| --- | --- | --- |
| Unit test | Is internal logic correct? | A single function/module |
| Component test | Does the component work with controlled dependencies? | One service with stubs/fakes or test dependencies |
| Contract test | Do both sides adhere to agreed interfaces and semantics? | Consumer-provider or producer-consumer |
| Integration test | Do real components coordinate properly? | Multiple services/databases/brokers |
| End-to-end test | Does the cross-system business flow complete? | Full workflow |
| Smoke test | Can the deployment serve basic flows? | Post-deploy environment |
| Load/resilience test | How does the system handle load and dependency failures? | Performance and failure behavior |

Contract tests are typically faster and more focused than end-to-end tests. They catch interface mismatches before deploying the entire system.

Contract tests do not replace integration tests. Nor do they prove that production latency, network policies, or database capacity will be adequate. Those must be tested at their respective layers.

## 5. Consumer-Driven Contract Testing

Consumer-driven contracts (CDC) start from the actual needs of the consumer:

1. The consumer captures the request/response or message shape it depends on.
2. The contract is published to a broker/registry with consumer name, provider name, and version.
3. The provider runs verification to confirm it satisfies the contract.
4. Verification results are stored alongside the provider build.
5. The deployment pipeline checks that intended version pairs have matching verifications.

Example where Orders calls Inventory API:

~~~http
GET /v1/inventory/SKU-100
Accept: application/json
~~~

The consumer contract may require the response:

~~~json
{
  "sku": "SKU-100",
  "available": 12
}
~~~

The provider is allowed to add fields that do not break the consumer:

~~~json
{
  "sku": "SKU-100",
  "available": 12,
  "availableQuantity": 12,
  "warehouse": "HCM-01"
}
~~~

If the consumer only needs `sku` and `available`, the contract should assert those fields and their semantics. It should not rigidly lock the response to exactly two fields if the provider is allowed to extend the schema.

### 5.1. Consumer Tests and Provider Verification

Consumer tests answer: does the consumer construct valid requests and handle responses per the contract?

Provider verification answers: can the real provider accept those requests and return compliant responses?

Consumer tests against mocks alone do not prove the real provider satisfies the contract. Provider schema tests alone do not prove the consumer interprets semantics correctly.

### 5.2. Contract Broker or Registry

A broker can store:

- Consumer/provider names.
- Contract content and version.
- Consumer application version or build SHA.
- Provider verification result and provider version.
- Environment or deployment tags.
- Publish, verification, and expiration timestamps.

Pipelines query this data to ask: is the new provider build compatible with consumer versions currently running in production? Is the new consumer build compatible with the currently running provider version?

### 5.3. Pact and CDC Tools

Pact is a popular tool for consumer-driven contract testing. Consumers generate pact files; provider verification runs against the provider implementation; a broker stores results and supports can-i-deploy decisions.

Other tools or custom contract suites can be used. What matters is that contracts derive from real consumer expectations, providers execute verification, and results are linked to specific versions.

Never mark a provider build as compatible merely because a contract file exists. A verification result for the exact provider artifact is required.

## 6. HTTP and REST API Contract Testing

### 6.1. Elements to Verify

- HTTP method and path.
- Request headers, content type, and authentication.
- Required/optional fields.
- Data types, formats, ranges, units, and enums.
- Response status codes and response bodies.
- Error models and retryability.
- Pagination, filtering, sorting, and default behavior.
- Idempotency keys and duplicate request semantics.
- Timeouts, rate limits, and version/deprecation policies.

### 6.2. Typically Compatible Changes

Usually compatible if permitted by the contract:

- Adding optional response fields.
- Adding new endpoints.
- Adding optional query parameters whose defaults preserve old behavior.
- Adding error details without changing legacy status codes/semantics.
- Relaxing limits so existing consumers continue to work.

However, adding fields is not always safe. Some clients use strict deserialization and reject unknown fields. Contract tests must reflect actual client behavior.

### 6.3. Potentially Breaking Changes

- Removing or renaming fields.
- Changing an optional field to required.
- Changing types or units.
- Changing the meaning of status codes.
- Modifying enums in ways consumers cannot handle new values.
- Changing defaults or pagination behavior.
- Tightening validation so previously valid requests are rejected.
- Changing authentication scopes or required headers.

### 6.4. OpenAPI Example

~~~yaml
openapi: 3.0.3
info:
  title: Inventory API
  version: 2.0.0
paths:
  /v1/inventory/{sku}:
    get:
      operationId: getInventory
      parameters:
        - name: sku
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Inventory information
          content:
            application/json:
              schema:
                type: object
                required: [sku, available]
                properties:
                  sku:
                    type: string
                  available:
                    type: integer
                    minimum: 0
                  availableQuantity:
                    type: integer
                    minimum: 0
                  warehouse:
                    type: string
~~~

Schemas must reflect contracts actually used by consumers. If `availableQuantity` is newly added, do not add it to `required` before all old consumers are upgraded.

### 6.5. Error Contracts

Do not test only the happy path. Consumers need to know:

- Are 400/422 non-retryable request errors?
- Do 401/403 require token refresh or scope changes?
- Does 404 mean non-existent or resource not yet synced?
- Can 409 be retried after re-reading fresh state?
- Does 429 include `Retry-After`?
- Are 5xx errors retryable and up to what limit?

Changing error codes or retry semantics can trigger retry storms or cause consumers to swallow business rejections.

## 7. gRPC and Protobuf Contract Testing

With gRPC/Protobuf, beyond RPC methods and status codes, verify schema compatibility rules:

- Never reuse deleted field numbers.
- Reserve field numbers/names when removing fields.
- Add new fields in a compatible manner.
- Do not change types/meanings of active fields if wire compatibility is not guaranteed.
- Ensure consumers handle unknown enum values safely.
- Do not arbitrarily rename packages/services/method paths.
- Verify deadline, cancellation, and status semantics.

Protobuf example:

~~~protobuf
message InventoryResponse {
  string sku = 1;
  int32 available = 2;
  string warehouse = 3;
}
~~~

If removing the `warehouse` field, reserve number 3 and the field name as needed:

~~~protobuf
message InventoryResponse {
  string sku = 1;
  int32 available = 2;
  reserved 3;
  reserved "warehouse";
}
~~~

Wire compatibility does not guarantee semantic compatibility. If `available` changes from physical stock count to sellable stock after subtracting reservations, the type remains `int32` yet consumers may miscalculate. Contracts must describe meaning.

## 8. Event and Message Contract Testing

### 8.1. Producers and Consumers Can Skew in Version

A producer publishes events to a queue/topic; a consumer might process them seconds, hours, or days later. Meanwhile, the producer may have upgraded multiple times. Consequently, event compatibility windows are often longer than HTTP request windows.

Verify:

- Event type/name and schema version.
- Required/optional fields and defaults.
- Enums, timestamps, currencies, and identifier formats.
- Ordering/partition keys.
- At-least-once delivery and duplicate handling.
- Retries, DLQ, replay, and retention.
- Whether consumers ignore unknown fields or fail closed.

### 8.2. Event Schema Example

~~~json
{
  "eventId": "evt-1042",
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "occurredAt": "2026-11-30T10:15:00Z",
  "data": {
    "orderId": "ORD-1042",
    "customerId": "CUS-22",
    "currency": "USD",
    "amountMinor": 125000
  }
}
~~~

The `amountMinor` field must specify minor currency units (cents for USD). If an older version used `amount` in whole currency units, changing semantics without updating the contract causes numerical errors even though JSON schema validation passes.

### 8.3. Schema Compatibility Policies

| Policy | Meaning | When to Use |
| --- | --- | --- |
| BACKWARD | New consumer reads old data/schemas | Upgrade consumer before producer |
| FORWARD | Old consumer reads new data/schemas | Upgrade producer before consumer |
| FULL | Both backward and forward | Bidirectional coexistence |
| NONE | No compatibility guarantee | Only with versioned topics/routes and a migration plan |

Exact policy names vary by Schema Registry. Always verify the semantics of your specific registry.

### 8.4. AsyncAPI and Schema Registry

AsyncAPI describes channels, messages, operations, and protocols. JSON Schema, Avro, or Protobuf defines payloads. Schema Registries perform compatibility checks before a producer publishes a new schema.

Schema checks must run in CI and bind to the producer artifact. Consumer contract tests still must verify that handlers process payloads accurately, including unknown fields, unknown enums, duplicates, and malformed events.

## 9. Database Contract Testing

Databases are often shared dependencies across versions. During Blue-Green or Rolling Updates, old and new code may access the same schema concurrently.

### 9.1. Expand-Contract Migrations

A safe sequence:

1. **Expand:** add new columns/tables/indexes without breaking old code.
2. **Dual-compatible application:** new code reads/writes in a manner supporting both old and new schemas.
3. **Backfill:** migrate old data to the new structure safely with checkpoints and retries.
4. **Switch reads:** switch reads to the new field/schema after verifying data.
5. **Stop old writes:** ensure no old instances continue writing to the old field.
6. **Contract:** drop the old field only after rollback and compatibility windows close.

Never combine expand and contract in a single release if old versions might still run.

### 9.2. Database Contract Tests

Verify:

- Column names/types/nullability/defaults.
- Constraints, unique keys, and foreign keys.
- Indexes required by new queries.
- Transaction isolation and locking assumptions.
- Stored procedure/function signatures.
- View/trigger semantics.
- Permissions and roles.
- Whether migrations run cleanly against production-like data volumes.
- Old and new code concurrently reading/writing the schema during overlap.

Schema diff tools detect structural changes but cannot validate query plans, lock durations, or business semantics. Dedicated migration and performance tests are required.

### 9.3. Expand-Contract Example

Suppose the `orders` table has column `total_amount`; the new release needs `amount_minor`:

~~~sql
-- Expand: additive change
ALTER TABLE orders ADD COLUMN amount_minor BIGINT NULL;

-- Application phase: write both fields while old code still exists
-- Backfill existing rows in bounded batches.

-- Contract: run only after old application versions are retired
-- and rollback/data compatibility window is closed.
-- ALTER TABLE orders DROP COLUMN total_amount;
~~~

This SQL is illustrative. Exact syntax, lock behavior, and backfill strategies depend on the database engine. Never run contract migrations inside the rollback window if old code still relies on `total_amount`.

## 10. Cache, Session, Configuration, and External Dependencies

### 10.1. Cache Contracts

Verify key formats, namespaces/versions, serialized values, TTLs, invalidation, and cache-miss behavior. If v2 writes an object v1 cannot deserialize, rollback can cause request failures even when API contracts pass.

Common solutions include versioning cache keys/values, keeping readers compatible during overlap, and purging old formats only after the rollback window closes.

### 10.2. Session Contracts

Blue and Green may read the same session store concurrently. Verify:

- Session schema and serialization format.
- Cookie names, signing/encryption keys, and expiry.
- Session migration or lazy upgrades.
- Concurrent updates and lost updates.
- Logout/revocation semantics.

Never rotate session encryption keys without a plan for active sessions.

### 10.3. Configuration Contracts

New code may require new environment variables or config keys. During rolling deployments, old instances may still restart after configs change. Add new configs as optional/defaulted first, deploy consumer code, and enforce new keys only after all old instances retire.

Test missing values, empty values, defaults, type parsing, and secret references. Never put real secret values into contract fixtures.

### 10.4. External Dependency Contracts

For payment, identity, email, shipping, or partner APIs, verify:

- Authentication scopes and certificates.
- Rate limits/quotas.
- Timeouts/deadlines.
- Retryability and `Retry-After`.
- Idempotency keys.
- Error mapping.
- Version/deprecation policies.
- Differences between sandbox and production behavior.

Mock-based contract tests must be supplemented by provider verification or sandbox testing when semantics depend on real external systems.

## 11. Designing a Compatibility Test Matrix

### 11.1. Start from the Dependency Graph

Map services and communication directions:

~~~mermaid
flowchart LR
    O[Orders] --> I[Inventory API]
    O --> P[Pricing API]
    O --> DB[(Orders DB)]
    O --> E[OrderCreated event]
    E --> S[Shipping consumer]
    E --> A[Analytics consumer]
    P --> C[(Price cache)]
~~~

Every edge represents a contract requiring an owner and tests. When a provider has multiple consumers, provider changes must be tested against every supported consumer.

### 11.2. Illustrative Test Matrix

Suppose a new release upgrades both Orders and Inventory:

| Consumer | Provider | Test | Objective |
| --- | --- | --- | --- |
| Orders v1 | Inventory v1 | Baseline | Confirm legacy fixtures |
| Orders v1 | Inventory v2 | Backward contract | New provider does not break old consumer |
| Orders v2 | Inventory v1 | Forward/fallback contract | New consumer works with old provider |
| Orders v2 | Inventory v2 | Target contract | Target version pair works |
| Shipping v1 | OrderCreated v2 | Event compatibility | Old consumer reads new event |
| Shipping v2 | OrderCreated v1 | Event fallback | New consumer reads old event |

Include old/new database schema pairs and corresponding cache/session versions. Pairs impossible under the deployment graph need not be tested, but exclusions must be documented with reasons.

### 11.3. Selecting the Matrix Based on Rollout Plan

For provider-first rollouts, prioritize old consumer/new provider. For consumer-first rollouts, prioritize new consumer/old provider. For Blue-Green, verify candidate and stable concurrently reading/writing shared dependencies. For rollback, re-test post-rollback version pairs, not just pre-cutover pairs.

### 11.4. N-1 and N+1

A common policy is supporting the immediately preceding version (N-1) throughout rollout and rollback windows. For long event retention or slow-updating clients, broader version support may be needed.

N+1 tests are valuable when a new consumer might encounter an even newer provider due to independent service rollouts. You do not need to promise support for every future version; define explicit compatibility windows and deprecation policies.

## 12. Integrating Contract Tests into CI/CD

### 12.1. Consumer Pipeline

1. Run unit/component tests.
2. Generate contracts from interactions the consumer actually uses.
3. Verify contracts contain no secrets or real data.
4. Publish contracts tagged with commit/build SHA.
5. Run consumer tests with mocks to verify contract consumption code.
6. Record the list of provider/versions required by the build.

### 12.2. Provider Pipeline

1. Fetch contracts for all supported consumers.
2. Start the provider build in a test environment.
3. Run provider verification against each consumer contract.
4. Verify schema compatibility and semantics.
5. Publish verification results linked to the provider artifact SHA.
6. Block release if any production consumer contract fails verification.

### 12.3. Deployment Gate

Before deploying:

- Identify consumer/provider versions currently running in production.
- Identify versions being deployed and the rollout sequence.
- Verify every coexisting version pair has PASSED.
- Verify database/event/cache contracts remain compatible throughout the rollback window.
- Allow deployment only when verification results belong to the exact artifact/build.

Never use test results from an older commit to approve a new artifact. Contract verifications must be traceable to exact versions.

### 12.4. Pipeline Logic Example

~~~yaml
stages:
  - unit
  - consumer-contract
  - provider-verification
  - compatibility-matrix
  - integration
  - deploy-canary

compatibility-matrix:
  script:
    - verify-contracts --consumer orders-v2 --provider inventory-v1
    - verify-contracts --consumer orders-v1 --provider inventory-v2
    - verify-contracts --consumer orders-v2 --provider inventory-v2
    - verify-event-schema --producer orders-v2 --consumer shipping-v1
  rules:
    - if: '$CI_COMMIT_BRANCH'
~~~

This is pseudo-configuration illustrating gate ordering, not mandatory syntax for any specific CI provider. Replace verification commands with actual repository tools and scripts.

## 13. Contract Gates by Deployment Strategy

| Strategy | Version Coexistence | Critical Contract Pairs | Pre-Promotion Conditions |
| --- | --- | --- | --- |
| Recreate | Potential downtime gap; new requests hit new version after replacement | New consumer/provider with current dependencies; data compatibility with rollback target | Startup, migration, and smoke tests pass |
| Rolling Update | Old/new instances run concurrently | Old consumer + new provider; new consumer + old provider | All overlap pairs PASS before advancing rollout |
| Blue-Green | Both environments run and typically share data/dependencies | Old/new apps against shared schema, cache, session, event contracts | Green passes contract and rollback compatibility before cutover |
| Canary | Candidate and stable both receive traffic | Candidate consumer/provider with production dependencies; downstream event consumers | Contracts PASS; metrics and business gates pass at each step |

### 13.1. Recreate

Recreate reduces application instance coexistence time but does not eliminate version skew across independent services. Queued events may still be processed by old consumers after a producer upgrades.

Test schemas and dependencies before the downtime window; verify migrations are compatible with the rollback target. If a migration is destructive, code rollback may no longer be safe.

### 13.2. Rolling Update

This scenario most clearly requires both backward and forward compatibility because old and new instances serve simultaneously. Do not test only new-new. Test old consumer/new provider and new consumer/old provider across every dependency edge.

### 13.3. Blue-Green

Blue and Green may write to the same database or cache. Test concurrency, sessions, event schemas, and write semantics. Green passing health checks does not guarantee Blue can continue reading data written by Green upon rollback.

### 13.4. Canary

Canary routes only a fraction of HTTP traffic to the candidate, yet an event producer may emit new events to all consumers. Isolate canary HTTP traffic from event publishing if necessary; use shadow events or separate topics to verify before widening producer rollouts.

Contract gates do not replace metric gates. A contract-compliant candidate can still be slow, exhaust connections, or cause business regressions.

## 14. Test Data and Testing Environments

### 14.1. Representative Data

Fixtures should include:

- Complete fields, missing optional fields, and null fields.
- Boundary values, empty strings, new enums, and unknown enums.
- Legacy payloads still sitting in queues.
- Duplicate events and out-of-order events.
- Error responses, timeouts, and partial failures.
- Backfilled data and un-backfilled data.
- Session/cache entries created by older versions.

Never use PII or production secrets in contract fixtures. Use synthetic or sanitized data.

### 14.2. Environment Parity

Test environments must match contract versions, auth policies, schemas, broker configurations, and API gateway behaviors. Copying all production data is unnecessary, but you must know which differences could produce false-positive test passes.

### 14.3. Real vs. Mock Consumer/Provider Testing

Mocks are useful for rapidly testing consumer logic. Provider verification must run against the real provider implementation or a sufficiently faithful provider environment. Integration tests must verify networking, auth, and serialization across real components.

Clearly distinguish which tests are mocked, which are provider verifications, and which run against real dependencies.

## 15. Contract Test Cases Commonly Missed

| Case | Why It Is Dangerous | How to Test |
| --- | --- | --- |
| Optional field becomes required | Old consumers omit the field | Test legacy payloads |
| Unknown enum | Strict client parsers may fail | Include unknown enum values in fixtures |
| Null vs. missing | Default behavior changes | Test both absent keys and explicit `null` |
| Unit/meaning changes | Schema validates yet results are wrong | Semantic assertions and documentation |
| Error code changes | Retry/alert behavior changes | Test error mapping and retryability |
| Timeout reduced | Old consumer misses deadline | Test end-to-end deadline budgets |
| Duplicate events | Side effects execute twice | Replay the same event ID |
| Out-of-order events | State is overwritten backward | Test sequence/version guards |
| DB column dropped too early | Old code crashes | Test old binary against new schema |
| Config key renamed | Old instances fail on startup | Test old/new configs coexisting |
| Auth scope narrowed | Production consumers lose access | Contract + identity integration tests |
| Pagination/defaults changed | Consumers miss records | Test multi-page and default behavior |

## 16. Rollback Readiness and Contract Compatibility

Rollback is not merely redeploying an old binary. Old code must read data created by new code and invoke current dependencies cleanly.

Before expanding a rollout:

1. Identify the rollback target for each service.
2. Verify old consumer/new provider.
3. Verify old application/new database schema.
4. Verify old event consumers against newly emitted events.
5. Verify cache/session data written by the new version.
6. Verify dependency APIs, auth scopes, and configs.
7. Identify irreversible migrations/side effects.

If rollback code is incompatible with the new schema or events, you may need a roll-forward, feature flag, adapter, or compatibility layer. Never automatically run destructive down-migrations simply because the application rolls back.

### 16.1. Rollback Contract Matrix

| Upgraded Component | Roll Back To | Safety Condition |
| --- | --- | --- |
| Consumer application | Old consumer | New provider retains the old contract |
| Provider API | Old provider | New consumer falls back cleanly on old responses |
| Event producer | Old producer | Newly emitted events remain supported by consumers |
| Database schema | Old code | New schema retains old columns/semantics |
| Cache/session writer | Old reader | Old reader understands written format or has migration |
| Auth/config | Old version | Old credentials/scopes/keys remain valid |

### 16.2. When Roll-Forward Is Needed

If the new version has already written data unreadable by old code, the safer option may be fixing the new version and rolling forward rather than rolling back. Alternatively, deploy a payload-translation adapter, keep both schemas during a compatibility window, and disable the new feature.

Decisions must be based on data integrity, business impact, and recoverability—not merely deployment controller status.

## 17. Observability After Contract Tests Pass

Contract tests verify interfaces at build time. Production must still monitor:

- Request/response validation failures.
- Unknown enum/field parsing errors.
- 4xx/5xx and timeouts by consumer/provider version.
- Retry rates, duplicate events, and DLQ counts.
- Event schema version distribution.
- Database migration progress and query errors.
- Cache/session deserialization failures.
- Dependency latency, rate limits, and circuit breaker states.
- Business invariants such as order/payment/shipment consistency.

Attach release ID, consumer version, provider version, contract version, and correlation ID to telemetry. Never put sensitive payloads into metric labels or logs.

When a production mismatch is detected, halt promotion, preserve request/event ID evidence, and identify the offending version pair. Update contracts and regression tests before resuming the rollout.

## 18. Contract Failure Handling Runbook

### Before Deploy

1. Identify the consumer/provider graph and owners.
2. List production and candidate versions.
3. Run contract verification for all overlap pairs.
4. Verify schema/database/event compatibility.
5. Document unsupported version pairs explicitly.

### When the CI Contract Gate Fails

1. Do not promote the artifact.
2. Identify whether the consumer or provider contract changed.
3. Inspect the diff for altered fields, semantics, or error behaviors.
4. Check which consumers depend on that contract.
5. Fix using additive/backward-compatible changes or introduce a versioned contract.
6. Re-run consumer tests and provider verification.

### When a Contract Failure Appears Post-Deploy

1. Freeze rollout/canary promotion.
2. Identify the failing consumer/provider version pair via traces and release IDs.
3. If possible, route traffic back to stable or disable the new feature.
4. Inspect emitted events, written data, and side effects.
5. Roll back only when contract/data compatibility permits.
6. If rollback is unsafe, roll forward or deploy an adapter.
7. Add a regression test reproducing the fault and update the compatibility matrix.

## 19. Lab Exercise: Verifying Orders and Inventory Contracts Across a Rollout

**Context:** Orders v1 calls Inventory v1. Inventory v2 is preparing to add `availableQuantity` and modify an error response. Orders v2 wants to adopt the new field. Both services deploy independently via Rolling Update; rollback to the prior version must remain feasible.

### Part A – Build the Contract Inventory

1. Draw the Orders → Inventory dependency graph.
2. Document request/response shapes, error semantics, and timeout budgets.
3. Specify required, optional, nullable fields, and units.
4. Record consumer/provider owners and contract versions.
5. Build a compatibility matrix for Orders v1/v2 against Inventory v1/v2.

**Deliverables:** contract document and version matrix.

### Part B – Create Consumer Contracts

1. Write consumer tests for Orders v1 using only `available`.
2. Write consumer tests for Orders v2 with a fallback when `availableQuantity` is absent.
3. Create response fixtures from Inventory v1 and v2.
4. Verify 404, 409, 429, and 5xx semantics.
5. Publish contracts tied to build SHAs.

**Deliverables:** consumer contract files and test report.

### Part C – Provider Verification and Rollout Gate

1. Run Inventory v2 provider verification against Orders v1 contract.
2. Run verification against Orders v2 contract.
3. Confirm the new field is additive and error behavior does not break old consumers.
4. Check version pairs that can coexist during Rolling Update.
5. Block rollout if any required pair fails or lacks verification.

**Deliverables:** provider verification report and deployment decision.

### Part D – Rollback Rehearsal

1. Deploy Inventory v2 while keeping Orders v1.
2. Verify Orders v1 still functions against Inventory v2.
3. Upgrade to Orders v2 and test fallback against Inventory v1.
4. Simulate an Orders v2 failure and roll back to v1.
5. Verify schemas/events/cache data written by v2 remain readable by v1.

**Completion criteria:** learners identify all version pairs needing testing; create consumer contracts and provider verifications; enforce results as a deployment gate; and prove rollback remains safe against current dependencies and data.

## 20. Cross-Version Contract Testing Checklist

### Contract Ownership

- [ ] Consumer, provider, and owner identified for each dependency edge.
- [ ] Contracts have explicit versions/revisions and semantics.
- [ ] Active consumers using each contract are listed.
- [ ] Deprecation and compatibility windows are defined.

### Compatibility Matrix

- [ ] Old consumer/new provider tested.
- [ ] New consumer/old provider tested.
- [ ] All pairs capable of coexisting during rollout tested.
- [ ] Rollback target tested against current dependencies/schema.
- [ ] Untested pairs marked UNKNOWN, never defaulted to PASS.

### API, Events, and Data

- [ ] Request/response fields, types, nullability, and units tested.
- [ ] Error/status/retry semantics tested.
- [ ] Event schemas, ordering, duplicates, and replay tested.
- [ ] Database expand-contract preserves compatibility with old code.
- [ ] Cache/session/config formats tested across versions.
- [ ] Secrets/PII excluded from contract fixtures.

### CI/CD and Rollout

- [ ] Consumer contracts published by build SHA.
- [ ] Provider verification executed on the exact artifact.
- [ ] CI checks the compatibility matrix matching the deployment plan.
- [ ] Recreate/Rolling/Blue-Green/Canary have appropriate gates.
- [ ] Canary promotion requires contract, health, and metric gates.
- [ ] Rollback/roll-forward decisions have compatibility evidence.

### Production Verification

- [ ] Telemetry includes consumer/provider/release/contract versions.
- [ ] Validation errors, timeouts, retries, DLQs, and business KPIs monitored.
- [ ] Runbook exists to freeze promotion and handle contract failures.
- [ ] Regression tests added for every encountered mismatch.

**Remember:** in distributed deployments, old and new versions will almost always need to communicate at some point. Test both old consumer/new provider and new consumer/old provider directions, check API, event, database, cache, and dependency semantics, and use those results to gate rollouts and rollbacks. Only a version pair with compatibility evidence should be marked PASS.

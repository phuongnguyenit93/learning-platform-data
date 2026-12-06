# Contract Testing Between Coexisting Versions

During a rolling update, canary, or blue-green deployment, old and new versions can run concurrently for a period of time. During that window, a service may receive requests from multiple consumer versions, send responses to multiple client versions, or read messages created by both old and new producers. An API change that appears completely reasonable for the new version can still break an un-updated consumer.

Contract testing checks the rules two components must follow when communicating: request/response structure, data types, headers, status codes, event schemas, and observable behaviors. When versions coexist, tests must verify the consumer/provider pairs that can actually encounter each other during rollout and rollback.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this lesson focuses on contract testing between coexisting versions. The emphasis is on defining API and message contracts, testing compatibility across a version matrix, provider verification, managing contracts in CI/CD, and using test results as a gate before shifting traffic or retiring old versions.

## 1. What Is Contract Testing?

Contract testing verifies whether a service provider satisfies the communication expectations of a service consumer. The contract describes the interface surface the consumer depends on, rather than testing the provider's entire internal implementation.

For example:

- A consumer sends a GET request to an endpoint to fetch a user profile.
- The provider accepts the specified path, query parameters, and headers.
- The provider returns a status code and response body containing the fields, data types, and semantics the consumer needs.
- The consumer handles valid responses and documented errors.

Contract testing usually consists of two parts:

1. **Consumer contract:** captures the requests the consumer sends and the portions of the response the consumer requires to function.
2. **Provider verification:** replays those interactions against the provider to confirm the provider actually fulfills the contract.

Other approaches use a schema or API specification as a central contract, then validate both consumer and provider against that schema. Consumer-driven contracts can be combined with schema validation and provider-driven contracts.

### 1.1. How Do Contracts Differ from Integration and End-to-End Tests?

| Test type | Scope | Core question |
|---|---|---|
| Unit test | A single function or module | Is internal logic correct? |
| Contract test | Interface between consumer and provider | Do both sides understand and obey the same contract? |
| Integration test | Multiple connected components | Do components coordinate properly in an integration environment? |
| End-to-end test | Business flow across multiple layers | Can users complete a realistic journey? |

Contract tests typically run faster and depend less on environments than end-to-end tests. They catch interface changes that could break consumers before deployment. However, they do not prove full business logic, production performance, runtime security, or that every dependency works properly.

### 1.2. Contracts Describe Observable Behavior

A contract should describe what the other party can observe and depend on:

- HTTP methods, paths, query parameters, and headers.
- Request body, response body, data types, and required fields.
- Status codes and error structures.
- Interface-level authentication and authorization rules.
- Event names, message keys, payload schemas, and metadata.
- Ordering, retry, or idempotency compatibility rules when part of the protocol.

Avoid putting internal implementation details—such as class names, private database structures, or algorithms that do not affect the interface—into the contract. Doing so makes the contract brittle and hinders internal provider refactoring.

## 2. Why Test When Multiple Versions Coexist?

In continuous deployment, not all instances are replaced simultaneously. Requests may land on old or new instances; a new service may call an un-upgraded dependency; a queue may hold messages created by an earlier version.

Common situations:

- A new API provider renames a response field while an old consumer still reads the old name.
- A new consumer sends an enum value an old provider does not recognize.
- A new provider changes a status code or error body, causing an old consumer to handle errors wrongly.
- A new producer emits messages using a new schema while an old consumer is still reading the queue.
- A new consumer requires an endpoint not yet supported by the current provider.
- Rolling back a consumer to an old version while the provider remains on the new version.
- A new version rolls out to one region before another region.

Testing only the new consumer against the new provider misses version pairs that can run together during rollout. Clearly define deployment order and test the pairs allowed to coexist.

### 2.1. Two-Way Compatibility

Two directions of compatibility must be considered:

- **Consumer compatibility:** the provider satisfies the requests and responses currently used by the consumer.
- **Provider compatibility:** the consumer can handle the responses and behaviors currently delivered by the provider.

When a provider is upgraded before the consumer, the new provider usually must continue supporting the old consumer. When a consumer is upgraded before the provider, the new consumer must be able to work with the current provider, or the rollout must guarantee the new provider is ready first.

Not every old/new combination must be supported. What matters is that the release plan states which combinations can occur and tests those exact combinations.

## 3. Consumer and Provider Version Matrix

Suppose a system has:

- Consumer C1: currently running version.
- Consumer C2: new version.
- Provider P1: currently running version.
- Provider P2: new version.

Basic matrix:

| Consumer | Provider | Question |
|---|---|---|
| C1 | P1 | Does the current combination continue to work? |
| C1 | P2 | Does the new provider maintain compatibility with the old consumer? |
| C2 | P1 | Does the new consumer work with the current provider? |
| C2 | P2 | Do both new versions work properly together? |

In some releases, only C1/P1, C1/P2, and C2/P2 occur because the provider deploys before the consumer. If the consumer deploys first, C1/P1, C2/P1, and C2/P2 may be needed. If rollback could bring back the old consumer after the new provider has deployed, C1/P2 must remain supported throughout the rollback window.

### 3.1. Deriving the Matrix from the Rollout Plan

Before writing tests:

1. List consumers and providers that can communicate.
2. Determine the deployment order of each service.
3. Determine overlap duration and rollback capability.
4. Identify versions that may process requests or messages concurrently.
5. Select the pairs that must be supported.
6. Set conditions for ending support for old versions.

Do not test every historical version combination if they can never meet and fall outside support policy. Conversely, never skip a combination that can occur just because it only lasts a few minutes during rollout.

### 3.2. Testing the Rollback Path as Well

Rollbacks typically focus on restoring old binaries, yet changed provider interfaces or data can prevent the old consumer from working.

For example, provider P2 dropped an old field and consumer C2 is running. If C2 rolls back to C1, C1 may fail to read P2's response. Therefore, contract tests must verify C1/P2 works while the rollback window remains open, or the release plan must rely on a roll-forward/compatibility adapter alternative.

## 4. Consumer-Driven Contract Testing

Consumer-driven contract testing (CDCT) starts from the consumer's actual needs. Each consumer describes the interactions it uses, and then the provider verifies it satisfies those interactions.

For example, a frontend might only need:

- Call GET /customers/{id}.
- Receive fields id, display_name, and status.
- Handle status values active or suspended.

If the provider returns additional fields the frontend does not use, the frontend's contract does not need to depend on all of them. This lets the provider evolve unused portions without triggering unnecessary test failures.

### 4.1. Consumer Contracts Should Be Specific Without Being Overly Strict

Contracts should specify:

- Required request method, path, query, and headers.
- Request fields the consumer actually sends.
- Response fields the consumer needs to use.
- Meaningful data types and constraints.
- Status codes and error behaviors the consumer must handle.
- Provider states needed to produce test responses.

Avoid byte-for-byte comparison of the entire JSON response if the consumer does not depend on every field. Adding unrelated metadata should not break consumer contracts.

### 4.2. Provider State

Provider state is the data state or precondition prepared before an interaction. For example:

- Customer with a specific ID exists and is active.
- Customer is suspended.
- No matching customer exists.
- Request carries valid permissions.
- An order has already been paid.

Provider verification must prepare state independently and clean up after tests. It should not depend on production data or the execution order of other tests.

### 4.3. Contracts Are Versioned Artifacts

Generated contracts should carry metadata:

- Consumer name and consumer version.
- Provider name and provider version verified.
- Contract revision or checksum.
- Interactions and provider states.
- Generation timestamp and verification results.
- Associated build/release ID.

Store contracts in a versioned contract broker/registry or artifact store. When a provider deploys, the pipeline can query contracts actively used by consumers and verify the provider satisfies them.

## 5. Provider Verification

Provider verification executes consumer contracts against the provider implementation or provider build candidate. The goal is to confirm actual responses match published expectations.

### 5.1. Verification Steps

1. Fetch contracts of supported consumers.
2. Identify consumer versions and provider states.
3. Start the provider candidate in an isolated environment.
4. Set up state or fixtures for each interaction.
5. Send requests according to the contract.
6. Check status, headers, body, and required semantics.
7. Collect results per consumer/interaction.
8. Save verification results linked to the provider build/digest.

Provider verification should run against the exact candidate artifact or build identity being promoted. If tests run against different source or a different artifact than production, the evidence no longer directly applies to the release.

### 5.2. Provider State Must Not Create Production Side Effects

Contract tests need databases, queues, email gateways, and API sandboxes. Test setup may create data or invoke writes, so environments and credentials must be isolated. Do not run provider verification with production secrets or real user data without an approved process.

### 5.3. Checking Both Success and Error Contracts

Consumers need to know both success and failure cases:

- Resource does not exist.
- Invalid request.
- Unauthenticated or unauthorized.
- Rate limited.
- Dependency unavailable.
- Conflict or disallowed business state.

If a provider changes an error from 404 to 200 with a special body, or alters an error schema unannounced, consumers can misinterpret the state. Error responses are part of the contract.

## 6. HTTP/API Contract Testing

For HTTP APIs, contracts can be described using OpenAPI or a consumer-driven format. Check both structure and behaviors meaningful to consumers.

### 6.1. Request Contract

Items to verify:

- Method and path.
- Path parameters and query parameters.
- Required headers and content type.
- Request body and schema.
- Authentication scheme, token audience, and scopes if relevant.
- Validation rules and status codes for invalid input.

Avoid forcing providers to accept headers or fields consumers do not actually need to send, unless required by protocol or security.

### 6.2. Response Contract

Check:

- Status code.
- Content type.
- Required fields and data types.
- Nullable/optional semantics.
- Formats for timestamps, identifiers, and decimals.
- Error codes and error bodies.
- Pagination, sorting, and filtering if consumers rely on them.

Adding fields is typically compatible with consumers that ignore unknown fields, though not all clients or deserializers ignore them. Verify the actual behavior of client SDKs and supported consumers.

### 6.3. Typically Compatible vs. Breaking Changes

| Change | Compatibility risk |
|---|---|
| Add optional response field | Usually compatible if consumers ignore unknown fields |
| Delete or rename used response field | Breaking change |
| Change integer type to string | Potentially breaking |
| Add optional request field with default | Usually compatible if provider handles properly |
| Add required request field | Can break old consumers |
| Change status code or error schema | Can break error-handling logic |
| Add enum value | Risky if consumers do not handle unknown values |
| Change semantics while keeping field name | Breaking change despite unchanged schema |
| Change pagination or sorting behavior | Can produce incorrect consumer results |

Syntactic compatibility does not equal semantic compatibility. For instance, keeping a `total` field as a number while switching units from VND to thousands of VND can cause consumers to miscalculate even though schema validation passes.

### 6.4. Response Contract Example

Current provider returns:

~~~json
{
  "id": "cust-2048",
  "display_name": "An Nguyen",
  "status": "active"
}
~~~

New provider adds locale:

~~~json
{
  "id": "cust-2048",
  "display_name": "An Nguyen",
  "status": "active",
  "locale": "vi-VN"
}
~~~

If the old consumer only uses `id`, `display_name`, and `status`, adding `locale` typically does not break the contract. However, if the provider turns `status` into an object or alters enum values, verify every old consumer can handle it before promoting.

## 7. Asynchronous and Message Contract Testing

Contracts do not apply only to HTTP. Queue/event producers and consumers must also understand the same schemas and semantics.

Elements of a message contract:

- Topic/queue or event type.
- Message key and routing metadata.
- Payload schema.
- Schema version or event version.
- Timestamp, correlation ID, and causation ID.
- Ordering, partitioning, and delivery semantics.
- Retry, dead-letter, and duplicate handling.

### 7.1. Producers and Consumers Can Upgrade Out of Sync

During a rolling deployment, a new producer might emit messages using a new schema while an old consumer is still reading the queue. If the old consumer does not understand the payload, messages may retry endlessly or move to a dead-letter queue.

Conversely, a new consumer may be deployed before the new producer. It must be able to read old messages until the producer upgrades and the old backlog finishes draining.

### 7.2. Schema Compatibility

With JSON, Avro, Protobuf, or other schema registries, define a compatibility policy:

- Add fields with appropriate defaults.
- Retain old fields during the transition window.
- Never reuse removed field numbers or enum values in Protobuf.
- Never alter semantics or units without versioning.
- Readers handle unknown fields/values safely.
- Producers emit only schemas readable by all supported consumers.

Exact policies depend on the format and schema registry. Check the rules of your chosen tooling rather than applying one blanket rule to every schema format.

### 7.3. Contract Tests for Messages

Tests should verify:

- Producers create messages with valid schemas and metadata.
- Consumers read messages from both old and new producers across supported combinations.
- Consumers handle unknown/optional fields per policy.
- Duplicate messages do not cause duplicate side effects when the system requires idempotency.
- Ordering and retry behaviors are unbroken by changes.
- Invalid messages are handled or routed to dead-letter queues per rules.

Contract tests do not replace durability, throughput, or exactly-once semantics testing. Those properties require separate integration and operational testing.

## 8. Testing by Rollout Strategy

Deployment order dictates the contract matrix to test.

### 8.1. Provider-First Rollout

The provider deploys before the consumer:

1. The new provider must satisfy the old consumer's contract.
2. Deploy the new provider via rolling or canary.
3. Verify all running provider instances support the old consumer.
4. Deploy the new consumer.
5. Verify the new consumer works with the new provider.
6. Drop support for the old contract only after the old consumer has retired and the rollback window closes.

### 8.2. Consumer-First Rollout

The consumer deploys before the provider:

1. The new consumer must work with the current provider.
2. Deploy the new consumer within a rollback-safe scope.
3. Verify the new consumer still handles old provider responses.
4. Deploy the new provider.
5. Verify both new and old interactions during the overlap window.
6. Remove compatibility code once no old consumers remain.

### 8.3. Canary

Canary rollouts can route a percentage of requests to a candidate consumer/provider. Contract tests must run before opening traffic; runtime telemetry then monitors actual behavior.

Passing contracts is a necessary condition, yet canaries still must watch:

- Error rate by consumer/provider version.
- Latency and timeouts.
- Rate of response mismatches or business failures.
- Retry and dead-letter volumes.
- Dependency saturation.

### 8.4. Blue-Green

In blue-green, the green environment may host a new provider while consumers or external dependencies remain on the old version. The contract matrix must account for cross-environment connections that can occur during traffic shifts and rollbacks.

Do not assume shifting traffic to green simultaneously shifts all consumers. Service-to-service calls, queue backlogs, mobile clients, and external integrations may continue using the old contract.

## 9. Compatibility Policies and Contract Registries

With multiple consumers, providers need to know which contracts remain in use. A contract registry/broker stores contracts, consumer versions, provider verifications, and support status.

### 9.1. Metadata to Store

- Consumer name/version.
- Provider name.
- Contract revision and checksum.
- Interaction or schema references.
- Provider verification results.
- Verified artifact digest or build ID.
- Test environment and timestamp.
- Consumer status: active, deprecated, or retired.
- Support expiration and owner.

A registry tells pipelines which consumers a new provider must stay compatible with. Without a registry, teams easily overlook infrequently deployed consumers or external clients outside the organization.

### 9.2. Active Consumer Versions

An old contract should not be deleted merely because a new version was released. Verify old consumers have stopped sending traffic, old queue backlogs have drained, and external clients have passed their support window.

For mobile apps or third-party clients, providers may have to support multiple contracts for an extended period. Deprecation policies need notices, adoption metrics, and clear end-of-life dates.

### 9.3. Contract Verification Matrix

Pipelines can generate a matrix:

| Provider candidate | Consumer contract | Result |
|---|---|---|
| P2 | C1 contract | PASS/FAIL |
| P2 | C2 contract | PASS/FAIL |
| P2 | External client contract | PASS/FAIL |
| P2 | Producer/consumer event schema | PASS/FAIL |

Promotion gates should fail if a mandatory contract fails. If a contract is retired or granted an exemption, document the decision with an owner and expiration date.

## 10. Integrating Contract Testing into CI/CD

Contract testing works best when automated and tied to specific artifacts/versions.

### 10.1. In the Consumer Pipeline

1. Consumer runs interaction tests against a provider mock or stub.
2. Tests generate a contract artifact.
3. Contract is published along with the consumer version.
4. CI validates schemas and contract rules.
5. Results are bound to the commit/build ID.

Mocks only help consumer tests produce contracts. They do not prove the real provider satisfies the contract until provider verification runs.

### 10.2. In the Provider Pipeline

1. Provider retrieves the list of active contracts.
2. Starts the candidate build.
3. Runs provider verification for each contract.
4. Collects results by consumer version and interaction.
5. Publishes verification results bound to the provider artifact digest.
6. Blocks promotion if a mandatory contract fails.

### 10.3. Before Production

Production gates may require:

- Contract verification for all active consumers.
- Compatibility matrix covering version pairs in the rollout.
- No unapproved breaking changes in the schema registry.
- Contract results bound to the exact provider artifact digest.
- Rollback compatibility verified.
- Explicit list of consumers/contracts approved for deprecation.

### 10.4. Conceptual Pipeline Example

~~~yaml
contract_verification:
  provider: customer-api
  candidate:
    version: 4.8.0
    artifact_digest: sha256:abc123...789
  required_consumers:
    - name: checkout-web
      version: 7.2.0
    - name: order-service
      version: 3.6.1
    - name: customer-mobile
      version: supported-range
  gates:
    - verify_consumer_contracts
    - verify_error_contracts
    - verify_event_schemas
    - verify_rollback_pairs
~~~

This is pseudoconfiguration, not a generic schema for any specific CI/CD tool. Consumer names, version ranges, and gates should come from the actual contract registry and release policy.

## 11. What Contract Tests Do Not Prove

Contract tests focus on interfaces. Passing contracts does not prove:

- Business logic is correct for all inputs.
- Database migrations are safe or data is fully backfilled.
- The system meets target throughput, latency, or availability.
- Authorization is configured properly in production.
- TLS, DNS, network routes, and runtime secrets work.
- External dependencies are always available.
- Messages are processed in order under all circumstances.
- Retries do not create duplicate side effects unless separately tested.

Therefore, contract testing should be one layer in a testing system encompassing unit, integration, schema validation, performance, security, smoke, and post-deployment verification.

## 12. Common Contract Testing Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Testing only new consumer with new provider | Misses old/new combinations during rollout | Build version matrix based on rollout and rollback |
| Overly strict contracts checking entire responses | Unrelated changes break tests | Constrain only fields and semantics the consumer uses |
| Using mocks without verifying the provider | Mocks pass while real provider violates contract | Run provider verification on the candidate |
| Ignoring error responses | Consumers mis-handle errors or retries | Include status/error schemas in contracts |
| Adding new enum without old consumer handling | Consumers may crash or misbehave | Unknown-value policy and compatibility tests |
| Changing semantics while keeping schema | Schema passes while business logic breaks | Contracts specify units and semantics |
| Not versioning contracts | Unclear which consumers need support | Store consumer/provider versions and checksums |
| Deleting old contracts right after release | Breaks rollbacks or legacy clients | Retire based on adoption and support windows |
| Unisolated shared provider state | Order-dependent tests and potential side effects | Dedicated fixtures, sandboxes, and cleanup |
| Not binding tests to artifact digest | Evidence does not prove tested binary matches | Record digest/build ID in verification |
| Checking only sync APIs, ignoring event schemas | Queue backlogs can contain unreadable messages | Test producer/consumer schemas across versions |
| Treating passing contracts as enough to release | Misses runtime, performance, and data risks | Combine with other gates |

## 13. Release Contract Testing Checklist

### Scope and versions

- [ ] Relevant consumers, providers, producers, and message consumers are listed.
- [ ] Deployment order, overlap, and rollback window are defined.
- [ ] Compatibility matrix covers coexisting version pairs.
- [ ] Old contracts remain active while old consumers remain active.
- [ ] External/mobile clients have clear support windows.

### Contracts and testing

- [ ] Request, response, status, and error behaviors are described.
- [ ] Event/message schemas and metadata are tested.
- [ ] Unknown fields/enums have defined handling.
- [ ] Semantics, units, pagination, and ordering are tested as needed.
- [ ] Consumer contracts are generated from real interactions.
- [ ] Provider verification runs on candidate builds.
- [ ] Provider state and fixtures are isolated.
- [ ] Tests produce no production side effects.

### CI/CD and evidence

- [ ] Contracts carry version, checksum, owner, and active/retired status.
- [ ] Verification results bind to the provider artifact digest.
- [ ] Promotion gates block failed mandatory contracts.
- [ ] Exemptions have rationale, owner, and expiration.
- [ ] Rollback pairs are tested.
- [ ] Results are stored with release evidence.

### Post-deployment

- [ ] Monitor errors by consumer/provider version.
- [ ] Monitor error rates, timeouts, retries, and dead-letters.
- [ ] Verify actual clients transitioned versions per plan.
- [ ] Deprecate old contracts only once consumers stop using them.
- [ ] Remediation plan exists if contract violations emerge post-deploy.

## 14. Measuring Contract and Compatibility Quality

Useful metrics include:

- **Contract coverage:** percentage of critical consumer/provider interactions covered by contracts.
- **Provider verification pass rate:** percentage of mandatory contracts satisfied by the provider candidate.
- **Compatibility matrix coverage:** percentage of coexisting version combinations tested.
- **Breaking change detection rate:** breaking changes caught before promotion.
- **Contract drift count:** instances where implementation diverges from the published contract.
- **Deprecated contract usage:** traffic still hitting contracts nearing end-of-support.
- **Post-deploy contract error rate:** communication errors by consumer/provider version post-release.
- **Rollback compatibility coverage:** percentage of required rollback paths tested.
- **Time to resolve contract failure:** time from test failure to fix or exemption decision.

Do not optimize coverage by writing contracts for every internal detail. Prioritize interactions impacting releases, active consumers, and interfaces at risk of change. A small contract faithful to actual dependencies is worth more than a large one that fails to reflect how consumers use the provider.

## 15. Conclusion

Contract testing verifies that consumers and providers adhere to a shared interface while multiple versions operate concurrently. For rolling, canary, and blue-green deployments, derive the version matrix from deployment order, overlap duration, and rollback capability. Consumer contracts capture actual interactions; provider verification checks whether the candidate meets those contracts.

Contracts should cover requests/responses, errors, schemas, and message semantics affecting consumers. Contracts must be versioned, stored with metadata, and bound to artifact/build identities. Integrated into CI/CD, promotion gates can block changes that break active consumers. Combining contract testing with integration, performance, security, smoke, and post-deployment verification catches communication bugs early before expanding traffic or retiring old versions.

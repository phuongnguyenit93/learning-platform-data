# Consumer and Provider Deployment Order in Coordinated Changes

When both a consumer and a provider must change a contract, deployment order determines whether the system stays operational during the transition period. If `checkout-service` starts sending a new header before `pricing-service` knows how to handle it, requests may be rejected or priced wrongly. If the provider drops a response field before consumers stop reading it, old consumers may fail immediately after deployment.

There is no absolute rule saying **always deploy the provider first** or **always deploy the consumer first**. Safe ordering depends on compatibility between old and new versions, communication directions, rollout strategies, and whether old and new versions can run concurrently.

This lesson belongs to the **Contract Evolution** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module. Content focuses on contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract; building compatibility matrices; applying expand–migrate–contract; verifying versions through CI/CD; handling rolling deployments; and coordinating simultaneous changes in HTTP APIs or message schemas.

**Decision principle:** before picking a rollout order, prove that every consumer/provider version pair capable of coexisting in each phase is compatible. If they cannot be made simultaneously compatible, another coordination mechanism is needed, such as separate versioned endpoints/topics, feature flags, traffic routing, or a controlled maintenance window.

## 1. Why Deployment Order Matters

A distributed system rarely deploys all services at the exact same instant. During a rolling deployment:

- Some consumer replicas still run the old version.
- Some consumer replicas already run the new version.
- The provider may also be in a mixed old/new state.
- Messages published before deployment may still sit in queues/topics.
- Retries, delayed jobs, and scheduled tasks may emit requests/messages from old code after deployment finishes.

Therefore, even though every service will eventually run the new version, **intermediate version pairs** must still be accounted for.

Example API change:

- Old Consumer C1 sends old requests and reads old responses.
- New Consumer C2 sends new requests and reads new responses.
- Old Provider P1 supports only the old contract.
- New Provider P2 supports the new contract.

Four pairs can appear:

| Consumer | Provider | Meaning |
|---|---|---|
| C1 | P1 | Old baseline |
| C1 | P2 | Old consumer meets new provider |
| C2 | P1 | New consumer meets old provider |
| C2 | P2 | Final new state |

Testing only C1/P1 and C2/P2 is insufficient if rollout can produce C1/P2 or C2/P1.

## 2. The Four-Pair Matrix Is the Basis for Choosing Order

Notation:

- **C1:** old consumer.
- **C2:** new consumer.
- **P1:** old provider.
- **P2:** new provider.

```mermaid
flowchart TD
    C1[Old Consumer C1] --> P1[Old Provider P1]
    C1 --> P2[New Provider P2]
    C2[New Consumer C2] --> P1
    C2 --> P2
    P1 --> M[Compatibility matrix]
    P2 --> M
```

Before deploying, evaluate each pair:

| Pair | Question to answer |
|---|---|
| C1/P1 | Does the current baseline still work? |
| C1/P2 | Does the new provider continue supporting the old consumer? |
| C2/P1 | Does the new consumer work against the old provider? |
| C2/P2 | Do the new versions satisfy the new contract? |

If all four pairs are compatible, rollout order can be flexible. If only C1/P2 is compatible while C2/P1 is incompatible, you usually must **deploy the provider first**. If only C2/P1 is compatible while C1/P2 is incompatible, you usually must **deploy the consumer first**. If both cross pairs fail, ordinary rolling deployment is unsafe; you must expand the interface, split versions, or coordinate traffic routing.

### 2.1. Not All Four Pairs Always Need Support

If architecture and orchestration guarantee certain pairs cannot occur, supporting them may be unnecessary. For example, new consumers receive traffic only after the new provider is healthy and routing sends zero requests to old providers. However, enforcing mechanisms and operational evidence must exist for that condition.

Never omit pair C1/P2 just because you expect "the provider deploys really fast." During a rolling deployment, C1 can still call P2 until every old consumer replica has stopped.

## 3. Distinguishing Request and Response Directions

An HTTP interaction has two data directions:

- **Request:** consumer writes/sends, provider reads.
- **Response:** provider writes/returns, consumer reads.

A change can be compatible in one direction while breaking the other.

Suppose the new consumer adds request header `X-Market: VN`, and the new provider reads it. Simultaneously, the new provider adds response field `expiresAt`.

Pair C2/P1 may fail if P1 does not understand the new header. Pair C1/P2 may keep working if P2 allows the header to be missing and C1 ignores the new response field. Therefore, evaluate separately:

| Direction | Question |
|---|---|
| Old request → new provider | Does P2 keep accepting requests built by C1? |
| New request → old provider | Does P1 accept requests built by C2? |
| Old response → new consumer | Can C2 read responses returned by P1? |
| New response → old consumer | Can C1 read responses returned by P2? |

For messaging, the equivalents are producer payload emission and consumer payload deserialization/handling.

## 4. When Should the Provider Deploy First?

Provider-first fits when **the new provider can support both old and new consumers**, while the new consumer needs a capability available only on the new provider.

For example, the new consumer wants to send `X-Market` to pick a market, while the old consumer omits it. The new provider can apply the old default when the header is absent:

```java
@GetMapping("/v1/quotes")
QuoteResponse quote(
        @RequestParam String sku,
        @RequestHeader(
            name = "X-Market",
            required = false
        ) String market) {

    String effectiveMarket =
        market == null ? "VN" : market;

    return pricingService.quote(sku, effectiveMarket);
}
```

Abbreviated example illustrating an optional header; production endpoints may use POST/body and separate validation.

Sequence:

1. P2 deploys and continues handling old requests lacking `X-Market`.
2. C1 keeps working with P2.
3. C2 deploys and begins sending `X-Market`.
4. Once C1 no longer needs support, removing the fallback can be planned for a later release.

Provider-first works when P2 **widens capabilities** without breaking old requests/responses.

### 4.1. Conditions for Safe Provider-First Rollout

- P2 still accepts old requests.
- P2 still returns responses readable by C1.
- Database migrations remain compatible with P1/C1 if they coexist.
- New features have safe defaults when consumers do not send new data yet.
- Pact/SCC tests prove C1/P2 and C2/P2 across required interactions.
- Provider deployment is recorded before new consumers are allowed to roll out.

### 4.2. Example of Unsafe Provider-First Rollout

If P2 requires header `X-Market` and returns `400` when missing, C1 fails. Simply deploying P2 before C2 is unsafe.

The fix is deploying P2 in tolerant mode first: allow the header to be missing, then let C2 begin sending it. If both forms cannot be supported, use a new endpoint version or traffic routing.

## 5. When Should the Consumer Deploy First?

Consumer-first fits when **the new consumer can continue operating against the old provider**, while the new provider will later take advantage of the consumer's new capability.

For example, P2 will add response field `expiresAt`, yet C2 is designed to read it optionally and fall back when P1 does not return it yet:

```java
record QuoteResponse(
    String quoteId,
    BigDecimal amount,
    String currency,
    Instant expiresAt
) {}

Duration remaining(QuoteResponse quote) {
    if (quote.expiresAt() == null) {
        return Duration.ZERO; // fallback per agreed business rule
    }

    return Duration.between(
        Instant.now(),
        quote.expiresAt()
    );
}
```

The fallback in this example is valid only if the domain explicitly defines what `null` means. Never assign `Duration.ZERO` arbitrarily if business logic must distinguish "never expires" from "provider has not sent field yet."

Sequence:

1. C2 deploys while still handling old responses from P1.
2. P2 deploys and begins returning `expiresAt`.
3. C2 utilizes the new field when present.
4. Once the new provider is verified and deployed, the field can be considered required in a later consumer version if needed.

### 5.1. Conditions for Safe Consumer-First Rollout

- C2 can read responses returned by P1.
- C2 does not send requests P1 does not understand yet.
- C2 handles cases where the new field is absent/null.
- C2 maintains valid business semantics before the provider upgrades.
- Pact/SCC tests prove C2/P1 and C2/P2.
- No new side effects call the old provider via an unsupported protocol.

### 5.2. Consumer-First Does Not Mean Guessing

If C2 needs a new value to compute prices accurately and P1 cannot supply it, falling back may yield wrong results. In that case, C2 is not genuinely compatible with P1; keep the feature off until P2 is ready or use separate routing/endpoint versions.

## 6. When Is Simple Rolling Deployment Impossible?

There are three cases:

1. C1/P2 is incompatible.
2. C2/P1 is incompatible.
3. Both cross pairs are incompatible.

If both C1/P2 and C2/P1 fail, deployment order alone cannot solve it. For example:

- P2 accepts only the new request.
- C2 reads only the new response.
- P1 does not understand the new request.
- C1 does not understand the new response.

A standard rolling deployment always creates at least one cross pair. You must change the design or coordination method:

- **Expand contract:** create an intermediate provider/consumer phase supporting both.
- **Versioned endpoint:** keep `/v1` and add `/v2`.
- **Versioned topic:** emit new events to a different topic while maintaining old subscribers.
- **Traffic routing:** route C2 exclusively to P2 after P2 is ready.
- **Feature flags:** decouple code deployment from enabling the new protocol.
- **Coordinated cutover:** maintenance window or controlled traffic switch if cross-compatibility is impossible.

Never treat "simultaneous deployment" as the default solution. Unless both deployments are truly atomic, a window exists where one side is new while the other is old.

## 7. The Expand–Migrate–Contract Strategy

This is a common strategy for evolving APIs without forcing every consumer to upgrade simultaneously.

```mermaid
flowchart LR
    A[Expand: provider supports old + new] --> B[Migrate: consumers move gradually]
    B --> C[Observe: confirm zero old consumers]
    C --> D[Contract: remove old interface]
```

### 7.1. Expand

Provider adds new capabilities while keeping old ones:

- Accept both old and new fields/headers.
- Return both old and new response fields if needed.
- Keep old endpoints while adding new endpoints.
- Read both old and new schemas.
- Database adds new columns/indexes without dropping old columns yet.

Goal: both C1/P2 and C2/P2 work.

### 7.2. Migrate

Consumers transition to the new interface:

- C2 sends new fields or calls new endpoints.
- C2 prefers new response fields with fallback if design permits.
- Message consumers support the new schema before producers begin emitting it.
- Track adoption by version/traffic.
- Update Pact/SCC contracts and verification.

Goal: shift traffic gradually to the new version without an abrupt protocol break.

### 7.3. Contract

Only after confirming old consumers no longer need the old behavior:

- Stop returning old fields.
- Remove old request aliases/headers.
- Retire old endpoint routes.
- Drop old database columns once applications no longer access them.
- Stop publishing old event schemas or close old subscriptions as planned.

Do not rely solely on "`main` branch upgraded." Account for running consumer versions, scheduled jobs, batch processes, delayed messages, and external clients.

## 8. End-to-End Example: Renaming customerId to buyerId

Suppose `order-service` returns V1 response:

```json
{
  "orderId": "ORD-42",
  "customerId": "CUS-42"
}
```

Consumers `fulfillment-service` and `invoice-service` both read `customerId`. The provider wants to rename it to `buyerId`.

### 8.1. Phase 1: Provider Expands Response

P2 returns both fields:

```json
{
  "orderId": "ORD-42",
  "customerId": "CUS-42",
  "buyerId": "CUS-42"
}
```

Old C1 keeps reading `customerId`. New C2 can read `buyerId`. Provider must ensure both fields share identical values during transition.

### 8.2. Phase 2: Consumers Migrate

New consumers read `buyerId`, and if they must tolerate old providers during rollout, they can have an explicit fallback:

```java
String buyerId(OrderResponse response) {
    if (response.buyerId() != null) {
        return response.buyerId();
    }
    return response.customerId();
}
```

This fallback is illustrative. If both fields are present with conflicting values, do not pick one arbitrarily; treat it as conflicting data and define handling rules.

### 8.3. Phase 3: Observe

Monitor:

- Which Fulfillment versions still read `customerId`?
- Which Invoice versions have switched to `buyerId`?
- Are there batch jobs or old clients beyond those two services?
- Does Pact Broker have verifications for supported consumer versions?
- Does production telemetry record the old field still in use?

### 8.4. Phase 4: Remove the Old Field

Once all supported consumers have migrated, P3 can remove `customerId`. Prior to that, verify P3 against new C2 and confirm zero C1 remains in the target environment.

**Never delete an old field just because the main consumer repository merged.** Runtime versions and deployment records are the ground truth.

## 9. Request-Side Migration: Adding a Required Field

Consumer sends old request:

```json
{
  "sku": "SKU-42",
  "quantity": 2
}
```

New consumer wants to add `market`:

```json
{
  "sku": "SKU-42",
  "quantity": 2,
  "market": "VN"
}
```

A safe sequence:

1. P2 accepts old requests; if `market` is missing, apply the old default.
2. Deploy P2 and verify C1/P2.
3. Deploy C2 and start sending `market`.
4. P2 executes market-specific behavior for new requests.
5. Monitor whether C1 still sends old requests.
6. Only after C1 leaves support, consider making `market` required in the next API version.

If the new `market` affects pricing logic, defaults must be agreed upon. Never let the provider infer market silently from IP or locale unbeknownst to consumers, unless that is an agreed contract semantics.

## 10. Database Migrations Must Also Follow Compatibility Order

API changes may require database schema changes. For example, renaming column `customer_id` to `buyer_id`.

A safe sequence is typically:

1. **Expand DB:** add `buyer_id`, keep `customer_id`.
2. New provider reads both or synchronizes data during transition.
3. Backfill historical rows.
4. New provider code writes following rules ensuring both old/new applications can read.
5. Roll out consumer/provider applications per compatibility matrix.
6. Verify no code still accesses the old column.
7. **Contract DB:** drop `customer_id` in a later migration.

Dropping the column before P1 stops breaks old instances even if the HTTP contract did not change. Thus, API compatibility gates do not replace migration compatibility tests.

### 10.1. Avoid Inconsistent Dual-Writes

If writing both columns, keep them from drifting:

- Same transaction whenever possible.
- Backfill and reconciliation.
- Synchronized update/delete handling.
- Metrics detecting nulls/mismatches.
- A rollback plan.

Dual-writing is not automatically safe; it introduces extra state to control.

## 11. Message/Event Rollout: Consumers Must Be Ready Before Producers

For asynchronous events, ordering typically differs from HTTP request/response because messages can linger in brokers longer than deployment lifecycles.

Suppose a producer wants to emit V2 events adding `buyerId`:

- Old consumer reads only V1.
- New consumer reads both V1 and V2.
- Old producer emits only V1.
- New producer emits V2.

Matrix:

| Producer | Consumer | Desired outcome |
|---|---|---|
| P1 emits V1 | C1 reads V1 | Baseline |
| P1 emits V1 | C2 reads V1 | C2 must support old events |
| P2 emits V2 | C1 reads V2 | Must pass or never occur |
| P2 emits V2 | C2 reads V2 | New state |

If C1 cannot read V2, **deploy the new consumer first**. C2 must read both V1 and V2; only then enable the producer to emit V2.

Sequence:

1. Deploy C2, still reading V1 events.
2. Verify C2/P1.
3. Deploy P2, starting V2 emission behind a feature flag or canary.
4. Verify C2/P2.
5. Wait for old V1 messages in topics/queues to drain or age out per retention policy.
6. Remove V1 reading code in a later release once no messages/consumers need support.

### 11.1. Messages Already in Queues Do Not Vanish When Consumers Deploy

A newly deployed consumer can receive old messages published prior to deployment. Hence C2 must read V1 while V1 messages remain queued. Likewise, rolling back a consumer to C1 after the producer emitted V2 exposes C1 to unreadable payloads.

Account for:

- Queue/topic retention and backlogs.
- Retries/DLQs containing old messages.
- Consumer group rebalances and offsets.
- Delayed messages.
- Event store replays.
- Producer/consumer rollbacks.
- Schema registry compatibility modes.

### 11.2. Use a New Topic Version When Cross-Reading Is Impossible

If V1 and V2 cannot coexist in one consumer:

- Emit V2 to a new topic.
- New consumers subscribe to topic V2.
- Maintain topic V1 for old consumers.
- Migrate consumers on schedule.
- Retire V1 after backlogs and old subscribers are drained.

Topic versioning adds operational cost, yet is cleaner than injecting incompatible payloads into the same channel.

## 12. Pact: Verifying Each Pair Before Picking Rollout Order

Pact consumer tests describe interactions needed by consumers; provider verification proves a provider build satisfies corresponding pacts.

Example where consumer C2 starts sending header `X-Market`:

```java
@Pact(consumer = "checkout-service")
RequestResponsePact quoteForMarket(
        PactDslWithProvider builder) {

    return builder
        .given("SKU-42 is available in market VN")
        .uponReceiving("checkout requests a market quote")
        .path("/v1/quotes")
        .method("POST")
        .headers(Map.of(
            "Content-Type", "application/json",
            "X-Market", "VN"
        ))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .integerType("quantity", 2))
        .willRespondWith()
        .status(201)
        .body(new PactDslJsonBody()
            .stringType("quoteId", "Q-100")
            .numberType("amount", 250000)
            .stringValue("currency", "VND"))
        .toPact();
}
```

This is an illustrative Pact JVM JUnit 5 pattern; imports, matcher overloads, and specifications must match your pinned version.

To choose provider-first, you need evidence that P2 also satisfies **C1's old pact**. A passing new C2/P2 pact does not prove that by itself.

### 12.1. Pair C1/P2

Keep old consumer C1's pact in the verification set. Provider P2 must verify the old interaction, including requests missing the new header and old responses C1 needs.

### 12.2. Pair C2/P1

If intending to deploy consumer-first, C2 must run against pacts/mocks or integration tests representing behavior P1 currently supports. A consumer pact test passing against a mock server does not prove production P1 actually satisfies it; gather appropriate provider verification/evidence for that pair.

### 12.3. Pact Broker and can-i-deploy

Illustrative gate:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version "$CONSUMER_VERSION" \
  --to-environment production
```

Invoke with an immutable application version and a target environment holding accurate deployment metadata. The Broker must know relevant consumer/provider versions and verification results. Never substitute `latest`, branch names, or local test logs for application versions and evidence.

After deployment succeeds, record the exact deployed version. Syntax and workflows for recording deployments/releases depend on your Pact Broker CLI version and organizational environment model.

## 13. Spring Cloud Contract: Generated Tests and Stubs for Rollout

SCC can keep contract sources in the producer repo, generating provider tests and stub mappings. When coordinating changes:

- Old contracts preserve behavior needed by old consumers.
- New contracts add behavior needed by new consumers.
- Generated provider tests verify the provider satisfies the full supported contract set.
- Stub artifacts are published with explicit versions.
- Consumer tests pin stub versions matching the rollout phase.

Groovy DSL example describing a new request with a header:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Quote request for market VN"

    request {
        method POST()
        urlPath("/v1/quotes")
        headers {
            header("X-Market", "VN")
            contentType(applicationJson())
        }
        body(
            sku: "SKU-42",
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            quoteId: "Q-100",
            currency: "VND"
        )
    }
}
```

This contract covers only the new interaction; to prove provider-first safety, retain/generate tests for the old interaction lacking the header. Publishing only the new stub lets the new consumer pass while old providers still fail to support it.

### 13.1. Pinning Stub Versions by Phase

Consumer C1 may need the old stub artifact version; C2 uses the new stub artifact. Never let both fetch `latest-SNAPSHOT` and lose track of which contract was tested.

Stub Runner verifies consumers against stubs; generated provider tests verify providers. Store both results alongside application/stub versions for traceability.

## 14. Feature Flags: Decoupling Code Deployment from Protocol Activation

Feature flags are useful when a new provider is deployed yet should not activate new behavior for all consumers yet.

For instance, provider P2 can handle `X-Market`, yet flag `market-pricing-v2` is off. While off, P2 keeps old behavior. Once C2 is deployed and verified, teams enable the flag via canary.

Considerations:

- Default flag state must be safe for old consumers.
- Test both flag on and off when they alter wire behavior.
- Never use flags to hide a contract mismatch in CI.
- Record who enabled it, in which environment, and when.
- Clean up flags once migration completes to prevent permanent dead branches.

A deployment containing new code with flags off still exhibits old behavior. Contract evidence must match the **actual configuration** running in production.

## 15. Canary and Traffic Routing

If cross-compatibility across all consumer/provider replicas cannot be guaranteed, routing can help:

- C1 continues routing to P1.
- C2 routes exclusively to P2.
- Once C2 stabilizes, shift traffic incrementally.
- Once P2 stabilizes and consumers upgrade, shift all traffic.
- Retain rollback routing during the observation window.

However, routing works only when reliable consumer version/identity signals exist and gateways/service meshes enforce them properly. Never trust an unverified client-supplied header claiming version identity; authenticate sources and enforce policies.

### 15.1. Canary Does Not Replace Contract Verification

Canaries reveal live behavior under small traffic; Pact/SCC prove declared interactions are compatible in tests. Both complement each other. Never replace contract tests with canaries because low-volume canaries often miss rare error branches.

## 16. Rollback Must Be Part of the Deployment Order Plan

A rollout may succeed at provider P2 and then hit bugs in consumer C2. If C2 rolls back to C1, P2 must still support C1. This is why provider-first expansion is often advantageous: the provider maintains backward compatibility throughout the rollback window.

Conversely, with consumer-first rollouts, provider P1 must keep supporting C2 during upgrades/rollbacks. If C2 already emitted fields P1 cannot understand, rolling back P2 does not help because incoming requests stay new.

Before rolling out, answer:

- If C2 fails, can we roll back to C1?
- If P2 fails, can we roll back to P1 while C2 is running?
- Have V2 messages already been emitted? Can P1/C1 read them?
- Can the database migration roll back, or is only roll-forward possible?
- Can feature flags be turned off without data loss?
- Can traffic route back to a known-compatible version pair?

Never delete old compatibility code immediately after the first green deployment. Keep it through an appropriate rollback window.

## 17. Phased CI/CD Workflow

A coordinated pipeline can be split into phases:

```mermaid
flowchart TD
    A[Define new consumer requirement] --> B[Update contract and version]
    B --> C[Verify provider supports old + new]
    C --> D{Old consumer / new provider PASS?}
    D -->|No| X[Hold: extend provider compatibility]
    D -->|Yes| E[Deploy provider expand version]
    E --> F[Record provider deployment]
    F --> G[Verify new consumer against deployed provider]
    G --> H{Compatibility evidence PASS?}
    H -->|No| Y[Hold consumer rollout]
    H -->|Yes| I[Deploy consumer]
    I --> J[Record consumer deployment]
    J --> K[Observe adoption and old versions]
    K --> L[Contract: remove old behavior in later release]
```

This is a common provider-first flow, not a rigid rule. When the matrix proves consumer-first is safer, reversing the order makes sense.

### 17.1. Gates to Distinguish

| Gate | Evidence |
|---|---|
| Consumer contract test | Consumer adapter performs the right interaction |
| Provider verification | Provider build satisfies selected Pact/SCC contracts |
| Cross-version compatibility | Required old/new pairs have been tested |
| `can-i-deploy` | Candidate is compatible with partner versions in target environment |
| Deployment health | New application is healthy post-deploy |
| Adoption/telemetry | Old consumers stopped using old behavior |
| Contract removal gate | Zero consumers/versions require the old field/route/schema |

One green job does not cover all gates. Specifically, a consumer test passing against a stub is not evidence the provider has been deployed.

## 18. Order-Selection Examples for Three Changes

### 18.1. Adding an Optional Response Field

Provider P2 adds `expiresAt`; consumer C1 ignores unknown fields, C2 reads it with a fallback when absent.

- C1/P2: PASS.
- C2/P1: PASS via fallback.
- C2/P2: PASS.
- Either provider-first or consumer-first works depending on dependencies/flags. Provider-first is usually simpler because adding the field in P2 does not break C1.

### 18.2. Adding a Required Request Field

C2 starts sending `market` and P2 requires the field. P1 does not recognize it.

- C1/P2: FAIL if P2 rejects missing header.
- C2/P1: FAIL if P1 rejects new header.
- Simple rolling rollout is impossible.
- Must make P2 tolerant to missing headers, or use a V2 endpoint/routing/feature flag so only C2 calls P2.

### 18.3. Changing Response Field and Semantics

Provider drops `amount` and returns `amountMinor`. New consumers read only `amountMinor`; old consumers read only `amount`.

- P2 must dual-write both fields so C1/P2 passes.
- C2 must dual-read or fall back if C2/P1 can occur.
- Migrate consumers gradually.
- Drop `amount` in a later provider version after zero C1 remains.

When `amount` changes units, define conversions clearly and avoid returning two fields with unclear semantics.

## 19. Hands-On Exercise: Changing the Quote API Contract

Current state:

- Consumer C1 sends `POST /v1/quotes` with `sku` and `quantity`.
- Provider P1 returns `quoteId`, `amount`, and `currency`.
- C2 needs to send `X-Market` and also read `expiresAt`.
- P1 does not understand `X-Market`.
- C1 has a strict parser rejecting responses with unknown fields.
- P2 can be built to accept old/new requests and shape responses via a feature flag.

### 19.1. Questions

1. Can P2 deploy before C2? Under what conditions?
2. If P2 starts returning `expiresAt` immediately, does C1 fail?
3. Can a feature flag let P2 return the new field only to C2?
4. What happens if C2 sends `X-Market` before P2 supports it?
5. Which Pact interactions are needed to test C1/P2 and C2/P2?
6. How would you test C2/P1 if choosing consumer-first?
7. When can old `amount` or V1 behavior be removed?
8. If P2 deploys before the database migration finishes, which gate should block it?
9. If C2 rolls back to C1 after P2 deployed, what condition keeps the system working?
10. If C2 emits V2 event schemas, how must downstream consumers handle V1/V2?

### 19.2. Solution Guide

| Pair/phase | Decision |
|---|---|
| C1/P2 | Fails if C1 is strict on unknown fields and P2 returns `expiresAt` unconditionally. Keep old response for C1 or upgrade consumer parser first |
| C2/P1 | Fails if C2 requires sending `X-Market` and P1 rejects/ignores it; requires fallback/feature flag/routing |
| C2/P2 | New contract must PASS provider verification |
| Provider-first | P2 must tolerate old requests and control responses for C1 |
| Consumer-first | C2 must send old requests until P2 is ready, and read old responses |
| Contract removal | Only after old consumers leave deployed/released state and telemetry/evidence confirm |
| DB migration | Expand schema first; test P1/P2 against transition schema |
| Rollback | P2 must still support C1; retain old fields/routes during rollback window |
| Message V2 | New consumers must read V1; producers emit V2 only once all receiving consumers handle it or via separate routing |

A practical solution: deploy P2 first with a feature flag keeping V1 responses for C1; P2 accepts requests missing `X-Market` via old default; deploy C2 sending the new header; enable the flag for C2; monitor; and only remove old behavior in a separate later release.

## 20. Checklist for Choosing Consumer/Provider Order

- [ ] Identified whether the change affects requests, responses, event payloads, headers, or transport.
- [ ] Identified writer/reader in every direction.
- [ ] Constructed the C1/P1, C1/P2, C2/P1, C2/P2 matrix.
- [ ] Determined which pairs can genuinely occur during rolling deployment.
- [ ] Gathered evidence for every required pair, not just current/current.
- [ ] If provider-first, new provider still supports old consumers.
- [ ] If consumer-first, new consumer still supports old providers.
- [ ] If both cross pairs fail, designed expand, versioning, routing, or cutover.
- [ ] Contract sources/Pact interactions reflect genuine consumer needs.
- [ ] Provider verification runs with corresponding implementation and configuration.
- [ ] Consumer tests use production client/decoder adapters.
- [ ] SCC stub artifacts/Pact contents are explicitly versioned and pinned.
- [ ] Pact Broker selectors cover deployed/released consumer versions.
- [ ] `can-i-deploy` queried with exact candidate version and target environment.
- [ ] Database migrations are compatible with coexisting application versions.
- [ ] Message backlogs, retries, DLQs, and replay are accounted for.
- [ ] Feature flags have safe defaults and cleanup plans.
- [ ] Canary/routing genuinely isolates version pairs.
- [ ] Rollbacks are tested or clearly planned for both consumers and providers.
- [ ] Old contracts are narrowed only after confirming zero consumers still need that behavior.
- [ ] Deployment records accurately reflect running application versions.

**Consumer and provider deployment order must be derived from the compatibility matrix, not from a blanket "provider first" rule applied everywhere.** Provider-first is safe when the new provider still supports old consumers; consumer-first is safe when the new consumer still works with old providers. When neither direction permits cross-rollout, expand the interface or orchestrate traffic to avoid incompatible pairs. Combining Pact/Spring Cloud Contract verification, versioned deployment evidence, expand–migrate–contract, and rollback planning enables coordinated changes step by step without disrupting active consumers.

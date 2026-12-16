# The Expand–Migrate–Contract Strategy

## 1. Why Evolve Contracts in Phases?

In Java/Spring systems with multiple independently deployed applications, API changes often cannot be released simultaneously across all consumers and providers. A provider may be updated right away, yet web frontends, mobile apps, batch jobs, and internal services each have their own release schedules. During the transition window, multiple consumer versions continue calling the same provider.

If the provider deletes a field or changes a data type as soon as a new consumer is ready, older active consumers can fail. Conversely, if a new consumer is released before the provider supplies the new data, the consumer receives responses missing fields or encounters unexpected statuses.

The **expand–migrate–contract** strategy solves this by splitting an incompatible change into small steps that can be deployed independently:

1. **Expand:** the provider adds the new structure or behavior while keeping the ability to serve the old way.
2. **Migrate:** consumers are gradually updated to use the new way; versions still using the old way are monitored.
3. **Contract:** the old structure/behavior is removed only after confirming no supported consumers still depend on it.

In the **Java/Spring contract testing** module, we use Pact, Pact Broker, and Spring Cloud Contract to verify each phase. Consumer tests describe needed interactions; provider verification checks the implementation; the Broker manages versions and results; CI/CD coordinates deployment order.

This lesson belongs to the **Contract Evolution** chapter. The running example involves:

- `product-provider`: a Spring Boot application serving a product information API.
- `checkout-consumer`: a Spring Boot application calling that API to create orders.
- Other consumers such as `checkout-mobile` and `shipping-service` that may still use the old API version.

After this lesson, you will be able to plan API changes without disrupting active consumers, define entry/exit criteria for each phase, write contract tests for both old and new shapes, and use Pact Broker data to decide when removing old compatibility logic is safe.

## 2. Scenario: Restructuring the Product API

Suppose the provider currently returns:

```http
GET /products/sku-42
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "price": 49.90
}
```

The old consumer reads DTO:

```java
public record ProductDto(
        String id,
        String name,
        BigDecimal price
) {}
```

The team wants to evolve the API to represent currency explicitly while standardizing the price field name:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "unitPrice": {
    "amount": 49.90,
    "currency": "USD"
  }
}
```

The new consumer needs DTOs:

```java
public record MoneyDto(
        BigDecimal amount,
        String currency
) {}

public record ProductV2Dto(
        String id,
        String name,
        MoneyDto unitPrice
) {}
```

This is a potentially compatibility-breaking change:

- Old consumers read `price` as a number.
- New consumers read `unitPrice.amount` and `unitPrice.currency`.
- If the provider deletes `price` immediately, old consumers may receive `null` or fail deserialization.
- If the provider returns only the new structure, old consumers lack logic to read the new price format.
- If the provider returns both yet computes them from different sources, values can diverge.

Never resolve this by forcing all applications to swap in a single coordinated deploy. The goal is for the provider to support both forms during transition, migrate consumers one by one, and only then remove the old form.

## 3. Three Phases and Control Criteria

| Phase | Provider | Consumer | Required evidence | Criteria to advance |
|---|---|---|---|---|
| Expand | Adds new API/fields, retains old API | Still uses old way; may begin testing new way | Provider verification for old and new contracts; integration tests | Provider serves both forms stably in parallel |
| Migrate | Maintains both old and new | Gradually moves each consumer to new way | New consumer Pact/SC Contract, provider verification, deployment records | All supported consumers have migrated or have a clear plan |
| Contract | Drops old form once eligible | Uses only new way | Zero deployed/released consumers depending on old form; verification and release gate pass | Evidence proves dropping old part breaks no active consumer |

```mermaid
flowchart LR
    A[Expand<br/>Provider supports old + new] --> B[Migrate<br/>Consumers move gradually]
    B --> C[Contract<br/>Provider removes old form]
    A --> D[Verify old and new contracts]
    B --> E[Monitor consumer versions]
    E --> F{Any consumer still using old API?}
    F -->|Yes| B
    F -->|No, confirmed| C
```

Crucially, **never advance phases based solely on a release calendar**. You need evidence that running application versions have reached the required state. Deploying one new consumer does not mean all old consumers have disappeared.

## 4. Expand Phase: Extending the Provider While Keeping Old Behavior

In the first phase, the provider modifies its response to supply both old and new fields:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "price": 49.90,
  "unitPrice": {
    "amount": 49.90,
    "currency": "USD"
  }
}
```

Old consumers keep reading `price`. New consumers can start reading `unitPrice`. The provider must guarantee both representations reflect the same business value.

### Provider-Side DTO

A response DTO can retain both fields:

```java
public record MoneyResponse(
        BigDecimal amount,
        String currency
) {}

public record ProductResponse(
        String id,
        String name,
        BigDecimal price,
        MoneyResponse unitPrice
) {}
```

The mapper should derive both fields from a single data source and identical rounding rules:

```java
ProductResponse toResponse(Product product) {
    BigDecimal amount = product.priceAmount();
    String currency = product.currencyCode();

    return new ProductResponse(
            product.id(),
            product.name(),
            amount,
            new MoneyResponse(amount, currency)
    );
}
```

This example assumes the domain already stores amount and currency separately. If the legacy database stored only a `price` number without currency, the provider must resolve currency from a reliable source or business rule before publishing the new field. Never hardcode `USD` just to turn tests green.

### Contract Tests During the Expand Phase

The provider must continue satisfying old consumer contracts while adding contracts for new consumers. With Pact, there can exist:

- Contract A: response has `id`, `name`, and `price`.
- Contract B: response has `id`, `name`, and `unitPrice.amount`/`unitPrice.currency`.

Provider verification must execute against both. If the provider drops `price` while Contract A still belongs to a deployed consumer, verification A must fail.

With Spring Cloud Contract, the provider can maintain two corresponding contract DSLs, generating tests for both old and new responses. Stub artifacts are published only after generated provider tests pass.

### Verifying Data Edge Cases

Expanding is not just adding fields to a single sample response. Check:

- Zero prices, negative prices rejected per business rules, prices with many decimal places.
- Different currencies and their scale/rounding rules.
- Products without a price or unpriced items.
- Error responses, missing products, and disallowed sale states.
- Whether other endpoints returning the Product DTO are affected.

If `price` and `unitPrice.amount` are computed via two distinct code paths, values can diverge. Use one shared domain/mapping function to avoid dual calculation sources.

### Exit Criteria for Expand

Move to Migrate only when:

1. The new provider build verifies PASS against still-used old contracts.
2. The new contract has been reviewed with consumers and provider verification PASSES.
3. Old consumers still function with responses containing both old and new fields.
4. New data has a reliable source and clear mapping rules.
5. The provider version is safely deployed into the target transition environment and the Broker has updated deployment records.

## 5. Migrate Phase: Moving Consumers Step by Step

Once the provider supports both forms, consumers can migrate independently. For example:

| Consumer | Initial state | Change | Target state |
|---|---|---|---|
| `checkout-web` | Reads `price` | Update DTO to `unitPrice` | Reads new structure |
| `checkout-mobile` | Reads `price` | Release new mobile version | Reads new structure once users update |
| `shipping-service` | Does not use price | No change needed if not dependent on this field | Continues using relevant fields |
| `invoice-service` | Reads `price` | Migrates on its own schedule | Reads new structure |

Not every consumer must migrate if it does not use the changed part of the API. What needs confirmation is that **no remaining consumer depends on the field/behavior about to be removed**.

### Updating Consumer DTO and Mapping

The new consumer switches to:

```java
public record MoneyDto(
        BigDecimal amount,
        String currency
) {}

public record ProductV2Dto(
        String id,
        String name,
        MoneyDto unitPrice
) {}
```

The client can keep the same endpoint and HTTP method:

```java
public ProductV2Dto findProduct(String id) {
    return restClient.get()
            .uri("/products/{id}", id)
            .retrieve()
            .body(ProductV2Dto.class);
}
```

New consumer Pact tests should specify only the fields it genuinely uses. If the consumer only needs `amount` and `currency`, omit unrelated internal fields from the contract. Provider verification against Contract B must prove the provider returns the new fields.

### Transitioning Multiple Consumer Versions

In practice, `checkout-web@web-108` may have migrated while `checkout-mobile@mobile-42` still uses the old field. A mobile app can be released to app stores yet users do not update immediately. Thus, publishing a new mobile release does not prove old builds stopped calling the API.

Maintain a migration tracking table using deployment/release data and telemetry:

| Consumer/version | Environment/status | Data shape used | Evidence to inspect |
|---|---|---|---|
| `web-108` | Production | `unitPrice` | Pact B published and provider verified |
| `mobile-42` | Released, still supported | `price` | Pact A must still be satisfied by provider |
| `mobile-43` | Released, gradual rollout | `unitPrice` | Pact B and active usage share |
| `invoice-27` | Production | `price` | Pact A or corresponding contract |

Pact Broker links consumer versions with Pact contents, verification results, and environments. However, the Broker reflects only what pipelines publish/record. For mobile apps, define explicit release recording policies and support windows; you cannot rely solely on server deployments.

### Observing Before Removing Old Fields

Beyond contract tests, monitor telemetry on the provider:

- Request counts by client/version when clients can be safely identified.
- Consumer versions still sending requests reliant on old fields/behaviors.
- Deserialization errors, HTTP 4xx/5xx rates, and retry spikes after releasing new consumers.
- Unidentified consumers lacking version headers or client identity.

Telemetry does not replace Pact, yet confirms real-world usage. If the provider cannot distinguish client versions, improve observability before deciding to contract.

### Exit Criteria for Migrate

Consider Contract only when:

1. Supported consumers have switched to the new structure or formally confirmed they do not use the old field.
2. Deployed/released consumer versions are accurately recorded.
3. Provider verification against the new contract continues to PASS.
4. Zero real requests depend on the old field over an observation window suited to usage cycles.
5. A rollback or temporary compatibility plan exists if an unrecognized old consumer surfaces.

## 6. Contract Phase: Narrowing After Transition Completes

Once sufficient evidence exists, the provider removes the `price` field:

```json
{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "unitPrice": {
    "amount": 49.90,
    "currency": "USD"
  }
}
```

In this phase:

- Provider DTOs and mappers remove the old field.
- OpenAPI/JSON Schema removes `price` from the response.
- Old Contract A is marked outside the supported consumer scope after retirement confirmation.
- New Contract B continues being provider-verified.
- Consumer tests and release gates check versions using the new structure.

Do not delete Contract A from history just to shorten test lists. Keeping Pact/contract history and verification results preserves traceability for why the old API was removed. Update selectors/policies so retired consumer contracts are no longer mandatory gates, rather than erasing historical records arbitrarily.

### What Must Contract Tests Prove?

In the provider build preparing to drop `price`:

- Provider verification against Contract B must PASS.
- If Contract A is still selected for a deployed/released consumer, verification A must FAIL or indicate the change no longer satisfies the old contract. This signals that removing the field has impact.
- Only after consumers depending on A have migrated/retired and policy confirms it does the team remove A from the required contract set.

Never turn all verifications green by editing Pact A to drop `price` while old consumers still use it. Updating contracts must reflect real consumer changes, not mask a provider breaking change.

### Exit Criteria for Contract

1. Zero supported/deployed/released consumer versions require the old field.
2. Deployment/release metadata in the Broker accurately reflects reality.
3. New provider PASSES all new contracts and any remaining required old contracts.
4. Release gates approve the provider version for the target environment.
5. API/schema docs, code, stub artifacts, and consumer tests are updated consistently.

## 7. Organizing Pact and Pact Broker Across Phases

Pact is consumer-driven, so each consumer generates contracts from interactions it actually uses. In expand–migrate–contract, progression can look like:

```text
Expand:
  checkout-web@web-108      -> Pact A (old)
  checkout-web@web-109-rc   -> Pact B (new)
  product-provider@p205 verifies A PASS, B PASS

Migrate:
  checkout-web@web-110      -> Pact B
  checkout-mobile@mobile-42 -> Pact A (still supported)
  invoice-service@inv-27    -> Pact A
  product-provider@p206 verifies A PASS, B PASS

Contract:
  checkout-web@web-110      -> Pact B
  checkout-mobile@mobile-45 -> Pact B
  invoice-service@inv-29    -> Pact B
  old consumer versions retired by policy
  product-provider@p210 verifies B PASS
```

This is a hypothetical version diagram, not Broker output. The key point is that the provider must maintain Contract A while consumer versions still depend on it. Only once migration completes and old versions are validly retired may the provider drop A.

### Consumer Version Selectors

Provider verification can use consumer version selectors to fetch:

- Deployed/released consumer versions per Broker records.
- Latest Pact on the main branch to detect new contracts.
- WIP/pending Pacts per team policy to surface in-progress changes.

Example selector meaning deployed/released versions and the latest Pact on `main`:

```json
[
  { "deployedOrReleased": true },
  { "branch": "main", "latest": true }
]
```

This structure is illustrative; actual syntax depends on your Pact JVM/plugin version. Do not select only the latest Pact if old supported consumers remain active. Pending Pacts help handle new contracts during development, yet a failure is still a failure; pending is not PASS evidence and does not authorize ignoring old consumers.

### Pre-Deployment Verification

After provider verification runs and publishes results for the exact provider version, use `can-i-deploy` to ask whether the candidate version is compatible with consumer versions in the target environment.

Illustrative CLI example:

```bash
pact-broker can-i-deploy \
  --pacticipant "product-provider" \
  --version "$PROVIDER_VERSION" \
  --to-environment "production"
```

After deployment succeeds, record the deployment:

```bash
pact-broker record-deployment \
  --pacticipant "product-provider" \
  --version "$PROVIDER_VERSION" \
  --environment "production"
```

Commands use POSIX shell syntax and assume the CLI is installed, authenticated against the Broker, and receives immutable CI versions. In PowerShell or other CLI versions, variable/flag syntax may differ. Never use `main` or `latest` as application versions. Both consumers and providers must be recorded after deployment so the Broker knows which versions are running.

**Never bypass the gate just because provider verification is green.** If selectors failed to pick Pact A for a still-supported mobile version, a green verification does not prove compatibility with every production consumer.

## 8. Spring Cloud Contract in the Evolution Strategy

With Spring Cloud Contract, providers typically manage contract DSLs alongside their repository. During Expand, the provider can maintain two contracts:

- Old contract returning `price`.
- New contract returning `unitPrice.amount` and `unitPrice.currency`.

The plugin generates provider tests for both. Once the implementation satisfies both, the provider packages a versioned stub artifact and publishes it to the Maven repository. New consumers pull the new stub version for development; old consumers remain pinned to their corresponding stub version.

During Migrate, consumers upgrade stub dependencies and DTOs one by one. The provider keeps both contracts until old consumers leave support. During Contract, the provider removes the old contract from the active test set via code review while keeping Git/artifact history for traceability.

Abbreviated Groovy examples of two contracts:

```groovy
// Old contract
Contract.make {
    name "product_price_v1"
    request {
        method GET()
        urlPath("/products/sku-42")
    }
    response {
        status OK()
        body(
            id: "sku-42",
            name: "Keyboard",
            price: 49.90
        )
    }
}

// New contract
Contract.make {
    name "product_money_v2"
    request {
        method GET()
        urlPath("/products/sku-42")
    }
    response {
        status OK()
        body(
            id: "sku-42",
            name: "Keyboard",
            unitPrice: [
                amount: 49.90,
                currency: "USD"
            ]
        )
    }
}
```

These examples are illustrative; exact DSL syntax, file locations, and test/stub generation depend on your project's plugin version. If two contracts share the same request method/path yet expect different responses, determine how the framework selects stub mappings and avoid ambiguous mappings. Versioned paths or explicit request matchers/headers can disambiguate the two behaviors.

### Distributing Versioned Stubs

Never overwrite an old stub artifact with new contents under the same coordinates/version. Old consumers must be able to reproduce tests with the stub they used. For example:

| Stub artifact | Contents | Consumer |
|---|---|---|
| `product-provider:1.4.0:stubs` | Contract A, `price` field | Old consumer |
| `product-provider:1.5.0:stubs` | Contracts A and B during expand phase | Transitioning consumers |
| `product-provider:2.0.0:stubs` | Contract B only after retiring A | New consumer |

Specific versions are illustrative conventions; teams may version stub artifacts independently as long as a clear mapping exists to contract/provider builds. Pin exact versions in consumer builds for reproducible tests.

## 9. Common Anti-Patterns

| Anti-pattern | Consequence | Proper approach |
|---|---|---|
| Dropping old field while adding new field | Old consumers fail immediately on provider deploy | Expand by keeping both |
| Testing only the latest consumer | Misses active mobile/service versions | Verify deployed/released Pacts and new Pacts per policy |
| Adding new field computed with different logic | Two consumers see conflicting values | Share single data source and domain calculation |
| Arbitrary default values for legacy data | Data carries wrong business meaning | Define migration/backfill and semantics before publishing |
| Assuming new mobile release erases old builds | Un-updated users still call old API | Track release/support windows and consumer versions |
| Editing old Pact so new provider PASSES | Masks that provider broke old consumers | Keep contracts reflecting active consumers; update only after consumers migrate |
| Deleting old stub artifacts | Old consumer builds become unreproducible | Keep artifacts per retention policy and pin versions |
| Skipping deployment records | Broker lacks visibility into running versions | Record deployments/releases only after rollout actually succeeds |
| Advancing to Contract purely by calendar | Unmigrated consumers may still exist | Rely on version evidence, telemetry, and support policies |

## 10. Rollback and Mid-Transition Edge Cases

A three-phase strategy must account for rollbacks. Suppose the provider expanded, some consumers migrated, and then a bug is found in `unitPrice`.

### Rollback During Expand

If the provider added the new field yet no consumer uses it yet, you can roll back the new code or leave the new field in the response if it does not affect old consumers. Confirm the old response still satisfies published contracts.

### Rollback During Migrate

If `checkout-web` switched to B yet hits a production bug, you can roll the consumer back to the version using A. The provider must continue supporting A throughout this phase. This is why old fields must not be removed prematurely.

### Rollback After Contract

Once the old field is removed and an old consumer must revert, rolling back the consumer may no longer be compatible. In that case, you must restore the provider version supporting A or re-introduce a compatibility layer. Never assume single-service rollback stays safe after contracting.

### Data Migration

If the new structure requires data absent from the old schema/database, include a migration/backfill step:

1. Add new columns/tables in a state that can coexist with the old structure.
2. Dual-write or backfill according to verifiable rules.
3. Reconcile counts, values, and consistency.
4. Switch consumers/providers to read the new structure.
5. Drop old columns only when no code or job accesses them anymore.

Pact protects HTTP contracts; it does not validate database migration completeness. Separate migration tests and data checks are needed.

## 11. CI/CD: Gates for Each Phase

A pipeline can be structured around phase goals:

```mermaid
flowchart TD
    A[Contract change] --> B[Review with consumers]
    B --> C[Provider build + generated tests]
    C --> D[Consumer Pact/stub tests]
    D --> E[Publish versioned contract/evidence]
    E --> F[Verify old and new consumers]
    F --> G[can-i-deploy to environment]
    G --> H{Compatible?}
    H -->|Yes| I[Deploy expanded provider]
    H -->|No| J[Block and fix]
    I --> K[Consumers migrate version by version]
    K --> L[Monitor usage and retirement]
    L --> M{Any consumer still using old API?}
    M -->|Yes| K
    M -->|No| N[Contract: drop old API]
    N --> O[Verify new contract and deploy]
```

During Expand:

- Provider generated tests/Pact verification must PASS for both old and new contracts.
- New stub artifacts are published with immutable versions.
- Compatibility gates confirm the new provider still satisfies running consumer versions.

During Migrate:

- New consumers test against new contracts/stubs and publish Pacts/versions.
- Provider continues verifying old and new contracts.
- Broker deployment/release metadata updates after every deployment.
- Monitor production usage and errors.

During Contract:

- Retire old contracts only when zero supported consumers depend on them.
- Provider build must PASS all remaining required contracts.
- Deployment gates verify the exact environment and application version.
- Preserve artifacts/versions/history per traceability policies.

Never use a pipeline variable like `API_VERSION=2` to conclude all consumers migrated. API versions and application versions do not reveal live traffic/versions; actual deployment/release records and runtime evidence are required.

## 12. Decision Checklist Before Contracting

Before deleting old fields, endpoints, or behaviors, answer completely:

- [ ] Which consumers ever used the old contract?
- [ ] Which consumer versions remain deployed, released, or supported?
- [ ] Are there unrecorded mobile apps, batch jobs, scheduled tasks, or external clients?
- [ ] Have consumers moved to the new contract or confirmed they do not need the old field?
- [ ] Has provider verification run against all new contracts and still-required old contracts?
- [ ] Does Pact Broker have accurate deployment/release metadata for the target environment?
- [ ] Does telemetry confirm zero requests relying on old behavior over a suitable observation window?
- [ ] Do databases, caches, event consumers, and background jobs still read/write the old structure?
- [ ] Are stub artifacts and API docs properly versioned/retained?
- [ ] Is there a rollback or compatibility restoration plan if an unrecognized old consumer appears?

If a critical answer remains unknown, do not contract yet. Missing data does not mean zero consumers.

## 13. Hands-On Exercise with the Product API

Practice with `product-provider` and `checkout-consumer`:

1. Create Contract A for a response containing `id`, `name`, and `price`.
2. Write provider verification and consumer tests; publish Pact/verification or generate tests/stubs per your chosen tool.
3. Execute Expand: provider returns `unitPrice.amount` and `unitPrice.currency` while retaining `price`.
4. Create Contract B for the new consumer; verify provider satisfies both A and B.
5. Create two consumer versions: one continuing with A, one switching to B.
6. Record which versions are deployed/released; verify provider verification selectors pick both Pacts.
7. Migrate the old consumer to B across releases; monitor requests and test results.
8. Once no supported consumers use A, update policies and execute Contract by deleting `price`.
9. Run provider verification against the remaining required contract set and run compatibility gates before deploying.
10. Simulate rolling back a consumer to A and explain why the provider must keep supporting A until migration concludes.

### Practice Tracking Table

| Phase | Provider version | Consumer/version | Contracts to support | Verification result | Decision |
|---|---|---|---|---|---|
| Expand | `p205` | `web-108` | A and B | Record actual result | Deploy only when both old/new consumers are protected |
| Migrate | `p206` | `mobile-42` | A | Record actual result | Keep old API |
| Migrate | `p206` | `mobile-43` | B | Record actual result | Monitor rollout |
| Contract | `p210` | Supported versions | B | Record actual result | Drop A only after retirement is confirmed |

Never fill in PASS merely because consumer Pact tests passed against a mock server. The provider verification column must reflect tests running against the real provider implementation; deployment decisions must rest on real versions and environments.

## 14. Self-Assessment

You have mastered this strategy when you can explain:

1. Why must the provider retain old fields during the Expand phase?
2. Why does deploying a new consumer not prove old mobile consumers stopped calling the API?
3. Which consumer versions does Pact Broker help select for provider verification?
4. What conditions permit removing an old contract without breaking consumers?
5. Why do green stub tests not replace provider verification?
6. How can rolling back a consumer to an old version fail once the provider enters the Contract phase?

**Core takeaway:** Expand introduces new capabilities while preserving compatibility; Migrate moves each consumer and confirms old versions no longer depend on legacy behavior; Contract removes legacy parts only after obtaining evidence. Pact, Pact Broker, and Spring Cloud Contract verify commitments at each step, while deployment metadata and telemetry confirm which consumers actually remain active. Consequently, contract changes can ship incrementally without forcing the entire system to upgrade at once.

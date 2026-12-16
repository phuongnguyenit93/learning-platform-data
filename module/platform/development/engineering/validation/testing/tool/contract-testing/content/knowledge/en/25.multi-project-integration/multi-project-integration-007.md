# Limitations When One Consumer Depends on Multiple Providers

A consumer in a microservice system rarely calls just one service. For example, `checkout-app` may call `customer-service` for customer profiles, `inventory-service` to check stock, `pricing-service` to calculate prices, and `payment-service` to create payments. Contract testing protects each communication link between consumer and provider, yet **a full set of passing Pacts does not guarantee an entire multi-service workflow works correctly**.

The reason is that each contract normally describes a single consumer–provider boundary. A Pact can verify requests and responses between `checkout-app` and `inventory-service`, and a separate Pact between `checkout-app` and `payment-service`. Those contracts do not by themselves prove service call ordering, data consistency across providers, distributed transaction rollback capability, or behavior when one provider times out after another provider has already completed a side effect.

This lesson belongs to the **Multi-Project Integration** chapter of the practical module on contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract. It focuses on the limits of the pairwise model, managing multiple Pacts for the same consumer version, designing CI/CD gates covering all relevant providers, isolating provider states and test orchestration, and deciding when supplemental integration/E2E tests are needed.

## 1. One consumer, multiple providers: communication model

Suppose the checkout app runs an order-creation flow:

```mermaid
flowchart TD
    C[checkout-app]
    U[customer-service]
    I[inventory-service]
    P[pricing-service]
    Pay[payment-service]
    O[order-service]
    C -->|GET customer| U
    C -->|check/reserve stock| I
    C -->|calculate quote| P
    C -->|authorize payment| Pay
    C -->|create order| O
```

Each arrow is an integration boundary with its own request/response or message contract. If the checkout app calls five providers, the consumer can own five groups of Pact interactions, typically published under the same consumer application version with distinct provider names.

| Consumer | Provider | Example interaction |
|---|---|---|
| `checkout-app` | `customer-service` | Read customer profile and shipping address |
| `checkout-app` | `inventory-service` | Check or reserve stock |
| `checkout-app` | `pricing-service` | Calculate prices, taxes, and discounts |
| `checkout-app` | `payment-service` | Create authorization |
| `checkout-app` | `order-service` | Create and read orders |

The consumer can have multiple client adapters, each dedicated to one provider. Separating adapters clarifies contracts, timeouts, retries, authentication, and data mapping for every dependency.

## 2. Which boundary does contract testing protect?

A Pact consumer contract describes what the consumer sends and expects to receive from **one specific provider**. Provider verification then confirms that provider's implementation satisfies the interaction.

Example:

```text
Pact A: checkout-app -> inventory-service
  POST /reservations
  request: sku, quantity
  response: reservationId, status

Pact B: checkout-app -> payment-service
  POST /authorizations
  request: orderReference, amount, currency
  response: authorizationId, decision
```

Pact A does not verify the payment service. Pact B does not verify the inventory service. Both providers can verify independently, deploy independently, and follow separate release schedules.

**Pairwise scope is both a strength and a limitation:**

- Strength: fast tests, failures localized to a specific provider, no need to boot the entire system.
- Limitation: does not fully simulate runtime coordination across multiple providers inside one business transaction.
- Consequence: consumer orchestration logic and certain high-risk cross-service integration flows still require dedicated tests.

Do not turn a single Pact into a composite scenario pretending multiple providers are one provider. Every participant must own its contracts and verification evidence at the right boundary.

## 3. Multiple Pacts for the same consumer version

Suppose a checkout app commit has version `C42`. Consumer tests generate Pacts with these providers:

| Consumer version | Provider | Published Pact |
|---|---|---|
| `checkout-app C42` | `customer-service` | Customer Pact |
| `checkout-app C42` | `inventory-service` | Inventory Pact |
| `checkout-app C42` | `pricing-service` | Pricing Pact |
| `checkout-app C42` | `payment-service` | Payment Pact |
| `checkout-app C42` | `order-service` | Order Pact |

All Pacts must be published under the **exact same consumer version identifier `C42`** if generated from the same artifact/commit. Do not assign different versions per provider simply because tests run in separate jobs. Doing so causes the Broker to treat them as different consumer application versions, and the compatibility matrix no longer reflects the deployable checkout app build.

The pipeline should:

1. Produce one immutable consumer version from the commit/artifact.
2. Run contract tests for each provider adapter.
3. Publish all generated Pacts under that exact consumer version.
4. Confirm no critical provider contract was skipped due to job failure or broken test discovery.
5. Release the consumer artifact only after required gates evaluate all provider dependencies.

If a provider Pact is neither generated nor published, the Broker cannot infer that dependency from source code. The list of provider dependencies must be explicitly tracked and checked in CI.

## 4. Do not merge multiple providers into one synthetic contract

An anti-pattern is spinning up a single mock server returning responses for customer, inventory, payment, and order and treating that as one contract. This loses participant identity and prevents provider verification from knowing which implementation is accountable.

Keep boundaries distinct:

```text
checkout-app
  CustomerClient  <-> Pact with customer-service
  InventoryClient <-> Pact with inventory-service
  PaymentClient    <-> Pact with payment-service
  OrderClient      <-> Pact with order-service
```

Each Pact has:

- The exact provider name matching the participant.
- Interactions describing that provider's requests and responses.
- Provider states preparing only data owned by that provider.
- Verification results attached to the provider version that ran the tests.

If a consumer runs a workflow calling multiple clients sequentially, that workflow belongs to consumer orchestration tests or integration tests. Never cram multiple providers' responses into a single Pact interaction, because the test ceases to represent a real provider boundary.

## 5. Designing dedicated adapters in Java/Spring

The consumer should separate clients from orchestration services:

```java
public interface CustomerClient {
    CustomerProfile getProfile(String customerId);
}

public interface InventoryClient {
    Reservation reserve(String sku, int quantity);
}

public interface PaymentClient {
    PaymentAuthorization authorize(
        String orderReference,
        Money amount
    );
}

public interface OrderClient {
    OrderReceipt create(CreateOrderRequest request);
}
```

The orchestration service uses these ports:

```java
public class CheckoutService {
    private final CustomerClient customers;
    private final InventoryClient inventory;
    private final PaymentClient payments;
    private final OrderClient orders;

    public CheckoutService(
            CustomerClient customers,
            InventoryClient inventory,
            PaymentClient payments,
            OrderClient orders) {
        this.customers = customers;
        this.inventory = inventory;
        this.payments = payments;
        this.orders = orders;
    }

    public OrderReceipt checkout(CheckoutCommand command) {
        CustomerProfile customer =
            customers.getProfile(command.customerId());

        Reservation reservation =
            inventory.reserve(command.sku(), command.quantity());

        PaymentAuthorization payment =
            payments.authorize(
                command.orderReference(),
                command.amount()
            );

        return orders.create(
            CreateOrderRequest.from(
                customer, reservation, payment, command
            )
        );
    }
}
```

This is an illustrative skeleton showing boundaries and call flow; it does not yet depict full error handling or compensation. Each real HTTP adapter carries its own configuration for base URL, authentication, serialization, timeouts, and error mapping. Contract tests for each adapter use the Pact mock server to check the URL/path/headers/body actually emitted by the client and how it parses responses.

Separating adapters makes it easy to swap a mock server or test double for one provider without standing up all other providers. It also makes clear which provider caused a failure when contract verification breaks.

## 6. One consumer test per provider

With Pact JVM, each test class or test group declares its corresponding provider. Illustrative example for inventory:

```java
@Pact(consumer = "checkout-app", provider = "inventory-service")
RequestResponsePact reserveInventory(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 has sufficient stock")
        .uponReceiving("reserve two units")
            .method("POST")
            .path("/reservations")
            .headers("Content-Type", "application/json")
            .body(Map.of("sku", "SKU-42", "quantity", 2))
        .willRespondWith()
            .status(201)
            .body(Map.of(
                "reservationId", "R-700",
                "status", "RESERVED"
            ))
        .toPact();
}
```

Another Pact for payment:

```java
@Pact(consumer = "checkout-app", provider = "payment-service")
RequestResponsePact authorizePayment(PactDslWithProvider builder) {
    return builder
        .given("payment authorization is accepted")
        .uponReceiving("authorize an order payment")
            .method("POST")
            .path("/authorizations")
            .headers("Content-Type", "application/json")
            .body(Map.of(
                "orderReference", "O-700",
                "amount", 125000,
                "currency", "VND"
            ))
        .willRespondWith()
            .status(201)
            .body(Map.of(
                "authorizationId", "A-700",
                "decision", "APPROVED"
            ))
        .toPact();
}
```

Both examples share the same consumer version when published, yet target different providers. Annotations, imports, and mock server wiring depend on your Pact JVM version; these illustrate the DSL rather than complete copy-paste test classes. Real tests must invoke the **production adapter** (such as `InventoryHttpClient` or `PaymentHttpClient`) pointed at the mock server URL supplied by the Pact test.

Never assert against a sample response by building DTOs manually inside the test. The objective is testing requests produced by the HTTP client and responses deserialized/mapped by that client.

## 7. Single-provider Pacts do not replace orchestration tests

The inventory Pact can prove the adapter sends the right SKU/quantity and understands the reservation response. The payment Pact can prove the adapter sends amount/currency and reads the authorization. Neither proves `CheckoutService` calls inventory before payment, or skips order creation when payment is declined.

Orchestration tests can use deterministic fake clients:

```java
@Test
void doesNotCreateOrderWhenPaymentIsDeclined() {
    when(customers.getProfile("C-1"))
        .thenReturn(customer);
    when(inventory.reserve("SKU-42", 2))
        .thenReturn(reservation);
    when(payments.authorize("O-700", amount))
        .thenReturn(PaymentAuthorization.declined());

    assertThrows(
        PaymentDeclinedException.class,
        () -> checkout.checkout(command)
    );

    verify(orders, never()).create(any());
}
```

This test verifies **consumer orchestration logic**, not HTTP contracts. The two test types complement each other:

| Test | Depends on | What does it protect? |
|---|---|---|
| Pact consumer test | One provider mock server | Requests and responses of one adapter |
| Provider verification | One provider implementation | Provider satisfies consumer Pacts |
| Orchestration unit test | Fake client ports | Call ordering, business branches, and compensation triggers |
| Integration test | Multiple real services or containers | Selected runtime interactions across components |
| End-to-end test | Production-like environment | Critical cross-system business workflows |

If orchestration tests are omitted, individual Pacts can all pass while the consumer still combines results improperly or calls services in an unsafe order.

## 8. Provider states must remain independent per provider

A provider state is a precondition scoped to the provider currently under verification. When the checkout app depends on multiple providers, never design a composite state requiring all providers to have seeded data during a single verification run.

Example:

| Pact | Provider state | Data owned by provider |
|---|---|---|
| Customer Pact | `Customer C-1 exists` | Customer profile and address |
| Inventory Pact | `SKU-42 has stock` | Stock quantities |
| Payment Pact | `Authorization is accepted` | Simulated payment provider outcome |
| Order Pact | `Order O-700 can be created` | Order data and creation rules |

Provider verification for `inventory-service` only prepares suitable inventory stock. It should never call `payment-service` to create an authorization or seed `order-service`'s database. Doing so couples a contract to external infrastructure and turns setup errors into hard-to-diagnose failures.

In Pact JVM, state handlers attach to the provider being verified. When a Pact passes state parameters, supply only parameters needed by that provider's fixtures. Never share a static mutable fixture across provider test classes if they can execute in parallel.

## 9. Pact Broker stores multiple relationships, not an auto-discovered dependency graph

For consumer version `C42`, the Broker can store separate Pacts:

```text
checkout-app C42 -> customer-service
checkout-app C42 -> inventory-service
checkout-app C42 -> pricing-service
checkout-app C42 -> payment-service
checkout-app C42 -> order-service
```

The Broker knows only the relationships that have been published. It does not inspect `checkout-app` source code to discover that a new code path started calling `tax-service`. If no Pact for that new provider was generated or published, that relationship does not exist in Broker data.

Consequently, **the Broker can evaluate compatibility only within the scope of published contracts and lifecycle metadata**. The consumer team must actively maintain a dependency inventory: which providers are called, which Pact protects each adapter, which job generates/publishes each Pact, and which consumer version includes the change.

An internal manifest or CI configuration can list provider dependencies, yet that belongs to repository/pipeline metadata; never expect the Broker to deduce the full graph automatically from participant names.

## 10. Compatibility matrix for a consumer with multiple providers

Suppose `checkout-app` version `C42` is a candidate for production deployment. Recorded provider versions are:

| Provider | Production version | Verification for `C42` | Illustrative result |
|---|---|---|---|
| `customer-service` | `U18` | Customer Pact | PASS |
| `inventory-service` | `I31` | Inventory Pact | PASS |
| `pricing-service` | `PR9` | Pricing Pact | FAIL |
| `payment-service` | `PA22` | Payment Pact | PASS |
| `order-service` | `O52` | Order Pact | No evidence yet |

Consumer `C42` cannot yet be considered compatible with all provider dependencies: the pricing Pact has a mismatch and the order Pact lacks verification evidence. Four green pairs out of five do not excuse a failure on the fifth.

### Consumer deployment gates must check all relevant dependencies

When deploying a consumer, the gate must evaluate the candidate consumer version against provider versions recorded in the target environment. Illustrative Pact Broker CLI command:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-app \
  --version "$CONSUMER_VERSION" \
  --to-environment production
```

This command checks one consumer candidate. The Broker evaluates all known Pacts for that consumer version against provider versions recorded in that environment according to your Broker/CLI semantics. It is not a "ping all services" command and does not detect providers lacking Pacts.

If the pipeline includes optional dependencies or ones gated by feature flags, define an explicit policy: whether that provider is part of the candidate's compatibility gate or scoped to a specific feature/cohort. Never silently skip an important provider merely because its Pact is failing.

### Provider deployments must also check consumer versions

Conversely, when deploying `inventory-service I32`, the provider gate must protect deployed/released consumer versions holding Pacts with inventory. The fact that the checkout app calls five providers does not alter the rule: each provider pipeline verifies Pacts for consumer versions relevant to that provider alone.

The two gate directions differ:

- Deploying consumer `C42`: evaluates `C42` against active provider versions in the target environment.
- Deploying provider `I32`: evaluates `I32` against active consumer versions and selected Pacts for the inventory service.

Never substitute one direction for the other. A consumer may be compatible with today's provider while a new provider candidate could still break another consumer using the same provider.

## 11. Publishing and versioning multiple Pacts in CI

When consumer tests run across multiple jobs, ensure all Pacts receive the same consumer version. For example:

```text
CONSUMER_VERSION = immutable commit SHA

Job customer-contract:
  test CustomerClient
  publish Pact checkout-app@CONSUMER_VERSION -> customer-service

Job inventory-contract:
  test InventoryClient
  publish Pact checkout-app@CONSUMER_VERSION -> inventory-service

Job payment-contract:
  test PaymentClient
  publish Pact checkout-app@CONSUMER_VERSION -> payment-service

Job order-contract:
  test OrderClient
  publish Pact checkout-app@CONSUMER_VERSION -> order-service

Release gate:
  require all mandatory provider-contract jobs
  evaluate can-i-deploy for consumer version
```

This is a workflow outline, not vendor-specific CI syntax. In a real pipeline:

- Each job must report status clearly: tests executed, Pact count produced, publish succeeded.
- Never mark a job successful if zero interactions were generated due to broken test discovery.
- Never publish a Pact from a different build while tagging it with the same version.
- Never let one job publish a new Pact while another job publishes a stale Pact from an artifact cache.
- Open the release gate only once all mandatory jobs complete with a consistent version.

If Pacts publish piecemeal and the pipeline later fails, the Broker may hold a partial set of Pacts for that candidate. That does not permit deployment. The release gate must track completion of the entire consumer contract suite, not merely the presence of any single Pact.

## 12. Multiple providers can change independently

Suppose `checkout-app C42` is compatible with inventory `I31` and payment `PA22`. Both provider teams can release `I32` and `PA23` at different times. The consumer does not have to wait for all providers to ship in one release as long as contracts remain compatible.

Matrix:

| Consumer | Inventory | Payment | Can proceed? |
|---|---|---|---|
| `C42` | `I31` PASS | `PA22` PASS | Evidence exists for current pair |
| `C42` | `I32` PASS | `PA22` PASS | Can use new inventory per gate |
| `C42` | `I32` PASS | `PA23` FAIL | Not fully compatible |
| `C42` | `I32` missing result | `PA23` PASS | Insufficient evidence for inventory |

Crucially, do not invent a fake combined "platform version" across providers if they release independently. Recording each provider version individually and evaluating by environment reveals exactly which pair blocks release.

### Avoid checking a stale matrix

If consumer `C42` is checked at 10:00 yet provider `PA23` deploys at 10:05, the candidate may need re-evaluation prior to a 10:30 rollout. Compatibility outcomes depend on versions recorded in the Broker at gate evaluation time. Pipelines should invoke the gate close to deployment using up-to-date lifecycle data.

Pact Broker does not lock all services against concurrent changes after a gate responds. In systems with parallel deployment pipelines, establish coordination policies, rollout ordering, or re-gating immediately before critical steps.

## 13. Fan-out, latency, and contract boundaries

A consumer calling multiple providers creates fan-out. Calling five services sequentially yields response time close to the sum of dependency latencies. Calling in parallel approaches the slowest dependency, yet introduces trickier error and cancellation behavior.

Pact verifies requests and responses per contract; it does not prove:

- Combined latency across five providers stays within SLO.
- Per-call timeouts align with the overall request deadline.
- Retries do not amplify load onto an overloaded dependency.
- Circuit breakers open and close at the right thresholds.
- Remaining calls cancel properly when one provider fails.
- Thread pools and connection pools have enough capacity when multiple dependencies slow down together.

Those concerns require dedicated resilience and performance tests. Still, **observable error responses and timeout semantics relied upon by the consumer** can be captured at the contract level—such as a provider returning `429`/`503` or structured business errors.

## 14. One provider fails: where do fallback and compensation belong?

In a checkout flow:

1. Inventory reserves stock successfully.
2. Payment provider times out.
3. Consumer does not know whether payment authorization succeeded.
4. Consumer must decide whether to safely retry, query status, or release the reservation.

The inventory Pact can protect the reservation request and its response containing a reservation ID. The payment Pact can protect authorization requests, accepted/declined responses, and defined error payloads. However, **individual Pacts do not prove the compensation workflow** that releases inventory upon payment timeout.

That workflow requires orchestration tests and integration tests:

```mermaid
sequenceDiagram
    participant C as checkout-app
    participant I as inventory-service
    participant P as payment-service
    participant O as order-service
    C->>I: reserve stock
    I-->>C: reservation R-700
    C->>P: authorize payment
    P--xC: timeout / unknown outcome
    C->>P: query authorization status (if supported)
    C->>I: release reservation if safe
    Note over C,O: Order creation waits for a valid outcome
```

This diagram illustrates one strategy; real systems may use sagas, outbox patterns, idempotency keys, or pending states. Tests must verify side effects and safe retries according to the chosen architecture. Never assume a timeout means the provider did not process the request.

## 15. Describing per-provider errors and fallback behavior

Each provider can have distinct error semantics:

| Provider | Observable error | Consumer behavior to test |
|---|---|---|
| `customer-service` | `404` customer not found | Reject checkout with clear business error |
| `inventory-service` | `409` insufficient stock | Show out-of-stock, do not call payment |
| `pricing-service` | `503` quote unavailable | Retry or ask user to retry; never silently reuse stale prices unless permitted |
| `payment-service` | Declined / timeout / unknown outcome | Distinguish explicit decline from indeterminate outcome |
| `order-service` | `409` duplicate order reference | Look up existing order or return idempotent result per contract |

Consumer Pacts should include interactions for error responses that the adapter must handle. For instance, inventory has one Pact interaction for successful reservation and another for insufficient stock; payment may need separate interactions for declined and accepted authorizations. Each interaction remains scoped to its respective provider.

Orchestration tests verify how the consumer combines those errors—for example, if inventory returns `409`, the consumer must never invoke payment; if payment times out after reservation, the consumer follows compensation policy. Never force error responses from multiple providers into a single Pact.

## 16. Shared schemas and provider-to-provider dependencies

Multiple providers may return shared concepts such as `Money`, `Address`, or `CustomerReference`. Sharing Java DTOs or schema artifacts reduces duplication, yet introduces coupling if all services must upgrade simultaneously.

Guidelines:

- **A contract is observable communication**, not necessarily a shared Java class.
- If a shared schema is used, its versioning and compatibility policy must be explicit.
- A consumer should not deserialize provider A's payload using a DTO assumed to be owned by provider B when their contracts differ.
- Changing a shared DTO library can impact multiple adapters; test all affected provider boundaries.
- Provider A must never depend directly on provider B's database or test fixtures merely to verify a Pact.

For example, pricing service's `Money` may carry `amount` and `currency`, whereas payment service includes `minorUnits` or `paymentAmount`. Even with identical field names, semantics and scale must be captured explicitly in contracts. Sharing one DTO can silently hide differences.

### Consumer calling a provider indirectly through another provider

If the checkout app calls only `order-service`, and `order-service` calls inventory and payment, the checkout app does not own direct Pacts with inventory or payment unless it directly calls them. Instead:

- Checkout ↔ order: contract belongs to checkout app and `order-service`.
- Order ↔ inventory: contract belongs to `order-service` and `inventory-service`.
- Order ↔ payment: contract belongs to `order-service` and `payment-service`.

Do not write a `checkout-app` ↔ `inventory-service` Pact solely because inventory sits behind `order-service`. Model the direct caller of each API or message.

## 17. Spring Cloud Contract in multi-provider systems

Spring Cloud Contract can be applied independently per producer/consumer boundary. If the checkout app calls multiple providers, each provider manages its contract DSL and generated provider tests in its own repository; stub artifacts publish with separate coordinates and versions.

Example:

| Provider project | Contract/stub artifact | Consumer usage |
|---|---|---|
| `inventory-service` | `com.acme:inventory-service:stubs:2.8.0` | `InventoryClient` tests |
| `payment-service` | `com.acme:payment-service:stubs:5.1.2` | `PaymentClient` tests |
| `order-service` | `com.acme:order-service:stubs:3.4.0` | `OrderClient` tests |

Consumer tests using Stub Runner can load multiple stub artifacts if SCC configuration and versions support it. Each stub still represents one provider. Never rely on a single combined artifact that obscures which provider's contract source produced it.

SCC generated provider tests protect each provider implementation. Orchestration logic inside the checkout app still needs dedicated tests. If the organization also uses Pact Broker for lifecycle and compatibility tracking, define clearly which system is the source of truth per relationship; do not treat SCC stub artifacts as Pact Broker contracts.

## 18. CI/CD strategy when one consumer has multiple providers

A consumer pipeline can split into independent jobs:

```mermaid
flowchart TD
    A[Build checkout-app C42]
    B[Customer adapter Pact]
    C[Inventory adapter Pact]
    D[Pricing adapter Pact]
    E[Payment adapter Pact]
    F[Order adapter Pact]
    G[Publish all Pact files as C42]
    H[Orchestration tests]
    I[Consumer compatibility gate]
    J[Package and deploy C42]
    A --> B
    A --> C
    A --> D
    A --> E
    A --> F
    B --> G
    C --> G
    D --> G
    E --> G
    F --> G
    A --> H
    G --> I
    H --> I
    I --> J
```

Jobs can run in parallel to shorten feedback loops, yet the release gate must wait for every mandatory job. One job succeeding at Pact publishing does not imply the other Pacts were published.

A controlled pipeline:

1. Derive `CONSUMER_VERSION` from an immutable commit or artifact identity.
2. Run separate adapter contract tests for each provider.
3. Publish all generated Pacts under the same consumer version.
4. Run orchestration tests for critical business branches.
5. Run `can-i-deploy` for the consumer candidate targeting the destination environment.
6. Verify all mandatory provider dependencies have evidence and no job was skipped.
7. Deploy the exact verified artifact.
8. Record the deployment once deployment succeeds.

If a dependency is optional behind a feature flag, the gate may need to evaluate by cohort or deployment scope. Express that rule explicitly in the pipeline rather than inferring it from a missing Pact file.

## 19. `can-i-deploy` does not prove the whole runtime workflow

Pact Broker aggregates compatibility evidence for published Pacts and recorded deployment/release records. While invaluable when a consumer depends on multiple providers, it still has boundaries:

- The Broker does not discover missing dependencies in source code.
- The Broker does not execute the checkout workflow across five providers.
- The Broker does not verify call ordering or transaction orchestration.
- The Broker does not prove timeouts, retries, or circuit breakers behave properly.
- The Broker does not prove data across providers A and B is consistent.
- The Broker does not test performance, capacity, or network topology.
- The Broker does not itself ensure deployment records reflect live traffic.

A passing compatibility result means only that **known contract relationships evaluated by the Broker have matching evidence**. It is not a certification of the entire business process.

For consumer candidate `C42`, invoke:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-app \
  --version "$CONSUMER_VERSION" \
  --to-environment production
```

The command must supply your organization's real Broker CLI, participant, version, and environment. If an important provider's Pact is missing or deployment metadata is absent, no other passing Pact can compensate for it.

## 20. When are integration tests or end-to-end tests needed?

Do not turn every consumer workflow into an E2E suite. Choose by risk:

| Risk | Pairwise contract test | Orchestration test | Integration/E2E |
|---|---|---|---|
| Client sends wrong URL/header/body | Very well suited | Not needed | Not needed for every case |
| Provider changes response schema | Very well suited | Can supplement | Not the primary layer |
| Consumer calls providers in wrong order | Insufficient | Very well suited | Can verify real flow |
| Payment times out after reservation | Protects individual error contracts only | Tests compensation branches | Needed for real side effects and integration |
| Two providers hold inconsistent data | Insufficient | Can test consumer decisions | Needed for integration/consistency tests |
| Total latency exceeds SLO | No | Limited | Performance/load testing |
| Cross-service authentication | Can protect header/claim contracts | Verifies client setup | Needed for security/integration coverage |

Favor broad contract tests per adapter because they are fast and pinpoint failures cleanly. Add orchestration tests for consumer business decisions. Reserve integration and E2E tests selectively for multi-provider workflows, side effects, consistency, and failure modes that pairwise tests cannot capture.

## 21. Anti-patterns and remedies

| Anti-pattern | Consequence | Remedy |
|---|---|---|
| One synthetic Pact representing multiple providers | Loses participant ownership and cannot verify providers properly | One Pact boundary per provider |
| Different consumer versions per job | Broker treats them as separate application versions | Share one immutable consumer version |
| Publishing Pacts only for easy-to-test providers | Critical dependencies are missed | Maintain a mandatory provider list in CI |
| One provider state seeding every system | Couples provider verifications | State handlers prepare only data owned by that provider |
| Skipping orchestration tests because all Pacts pass | Workflows can still call in the wrong order or combine data incorrectly | Test orchestration separately |
| Replacing all Pact tests with E2E | Slow suite, hard to isolate failures | Pairwise contracts + orchestration + selective E2E |
| Skipping optional providers without policy | Feature flags/cohorts can hit unverified providers | Document dependency scope and gating rules |
| Retrying all errors identically | Duplicate side effects or amplified load on failing providers | Define per-provider error semantics and retry/idempotency policies |
| Using `latest` across multiple stub/provider versions | Non-reproducible results | Pin versions and artifact digests |
| Gating on only one provider | Remaining providers may be incompatible | Gate all mandatory dependencies |
| Treating `can-i-deploy` as E2E certification | Misses runtime coordination and resilience | Add tests at the right risk layer |
| Creating direct Pacts for indirectly called providers | Inaccurate dependency model | Scope contracts to the actual direct API/message caller |

## 22. Checklist for a consumer depending on multiple providers

- [ ] List all providers directly called by the consumer, separating mandatory from optional dependencies.
- [ ] Each provider boundary has its own Pact/contract and exact provider name.
- [ ] All Pacts from the same consumer artifact use the same immutable consumer version.
- [ ] Every adapter test invokes the production client against the corresponding provider's mock server or stub.
- [ ] Provider states prepare only data owned by the provider under verification.
- [ ] Multiple providers are never combined into one Pact or one composite provider state.
- [ ] CI confirms all mandatory contract jobs ran and published successfully.
- [ ] `can-i-deploy` is invoked for the consumer candidate targeting the intended environment.
- [ ] Provider deploy pipelines also verify relevant consumer versions for each provider.
- [ ] Orchestration tests verify call ordering, error branches, and compensation triggers.
- [ ] Error responses, timeouts, and idempotency semantics are defined per provider.
- [ ] Workflows with cross-provider side effects are covered by suitable integration tests.
- [ ] Performance, resilience, and consistency are tested at their respective layers.
- [ ] Deployment/release records reflect active consumer and provider versions.
- [ ] Stub/Pact artifacts are version-pinned and traceable to commits/builds.
- [ ] Whole-workflow safety is never concluded solely from passing pairwise Pacts.

**Key takeaway:** when a consumer depends on multiple providers, contract testing should be structured as **multiple independent pairwise contracts**, each protecting one adapter and one provider. The Pact Broker aggregates evidence and assesses compatibility across published consumer/provider versions, yet does not discover missing dependencies or verify cross-service orchestration. Combining Pact/Spring Cloud Contract with orchestration tests and selective integration/E2E tests preserves fast feedback while controlling risks that emerge only when multiple providers participate in a workflow.

# Per-Integration-Pair Contracts When One Provider Serves Multiple Consumers

A provider service can serve multiple consumers with differing needs. For example, `catalog-api` supplies product data to `web-store`, `pricing-engine`, and `warehouse-sync`. All three call `GET /products/42`, yet each consumer uses only part of the response and holds distinct assumptions about the data. If the provider team maintains one overly broad shared contract, a small change for one consumer can inadvertently affect the other two. Conversely, if a contract is too loose, breaking integration changes go undetected.

The right strategy is describing and verifying contracts per consumer-provider integration pair. Each pair captures the interactions that specific consumer actually uses. The provider is still verified on a single deployable build, yet must satisfy all active contracts of its consumers. With Java/Spring, Pact and Pact Broker explicitly support this consumer-driven model; Spring Cloud Contract can organize contracts by consumer group when the provider manages contracts.

## 1. Why per-pair contracts?

In contract testing, the consumer is the application calling an API or receiving messages; the provider is the application providing an API or emitting messages. One service can hold both roles at different boundaries. An **integration pair** is identified by one specific consumer participant and one specific provider participant.

A pair's contract does not have to contain only a single endpoint. It can contain multiple interactions that consumer uses from that provider: fetching products, checking stock, creating orders, or handling errors. What matters is that every interaction in the contract belongs to the same consumer-provider relationship and can be managed under that pair's version lifecycle.

Consider `catalog-api` returning a product:

| Consumer | Purpose of call | Data consumer depends on |
|---|---|---|
| `web-store` | Display product page | `id`, `name`, `available` |
| `pricing-engine` | Calculate selling price | `id`, `price`, `currency` |
| `warehouse-sync` | Synchronize inventory | `id`, `sku`, `quantityOnHand` |

The provider may return a full response containing all the fields above. However, `web-store` does not need `quantityOnHand`; `warehouse-sync` does not need the display name; `pricing-engine` does not need purchasability status. Each pair's contract should represent the exact subset of data that consumer uses.

```mermaid
flowchart TD
    A[web-store] -->|Pact: product card| P[catalog-api]
    B[pricing-engine] -->|Pact: product price| P
    C[warehouse-sync] -->|Pact: stock item| P
    P --> V[Provider CI: verify all active contracts]
    V --> R[Pact Broker: results per pair and version]
    R --> D[can-i-deploy per environment]
```

This model solves three problems:

- **Clear accountability:** each consumer owns expectations for how it uses the provider; the provider is responsible for fulfilling published expectations.
- **Scoped impact:** changing a field affects only the contracts that actually depend on that field.
- **Compatibility evidence:** verification results are tied to consumer version, provider version, and deployment environment.

Per-pair contracts do not mean the provider is allowed to deploy separate API versions for every consumer. The provider still serves one shared API. Independent contracts clarify which sets of interactions must remain supported concurrently.

## 2. Identifying exact consumer-provider boundaries

Before writing contracts, teams must agree on participant names and the scope of each pair.

**Consumer participant** should represent an application or component with a release and deployment lifecycle independent enough to require separate tracking. Do not name consumers after endpoints, test classes, or developer team names. If two applications can release at different times, they generally need two distinct consumer identities.

**Provider participant** represents the service supplying the tested interface. If multiple consumers call the same `catalog-api`, all contracts must share the same provider identity so the evidence system aggregates relationships properly.

Identity examples:

| Pair | Consumer participant | Provider participant |
|---|---|---|
| Product page | `web-store` | `catalog-api` |
| Price calculation | `pricing-engine` | `catalog-api` |
| Stock sync | `warehouse-sync` | `catalog-api` |

Avoid creating provider names such as `catalog-api-for-web`, `catalog-api-for-pricing`, and `catalog-api-for-warehouse` if they are actually the same deployed provider. Doing so fragments evidence and obscures whether one provider version satisfies all consumers.

Conversely, if two endpoints share a name yet belong to two independently deployed services, they need distinct provider identities. Identities must reflect deployment boundaries and operational ownership, not merely URLs or domain names.

One consumer can call multiple providers. Each relationship is then managed as a separate pair. For example, `checkout-service` can have contracts with `catalog-api`, `payment-api`, and `delivery-api`. A change in `catalog-api` only needs evaluating contracts tied to that provider, whereas the consumer's overall pipeline must still check all required dependencies before deploying.

## 3. Writing separate contracts per consumer with Pact

Pact generates contracts from consumer tests. Each consumer runs tests against a mock provider, specifies required requests and responses, and publishes the pact using the agreed consumer and provider names.

In the example, two consumers call `GET /products/42` yet inspect different fields. The snippets below illustrate interaction definitions; Pact JUnit 5 imports and setup are omitted to focus on contract structure.

Contract for `web-store`:

```java
@Pact(consumer = "web-store")
RequestResponsePact productCard(PactDslWithProvider builder) {
    return builder
        .given("product 42 is published")
        .uponReceiving("a request for a product card")
            .method("GET")
            .path("/products/42")
        .willRespondWith()
            .status(200)
            .body(new PactDslJsonBody()
                .stringType("id", "42")
                .stringType("name", "Coffee Grinder")
                .booleanType("available", true))
        .toPact();
}
```

Contract for `pricing-engine`:

```java
@Pact(consumer = "pricing-engine")
RequestResponsePact productPrice(PactDslWithProvider builder) {
    return builder
        .given("product 42 has an active price")
        .uponReceiving("a request for product pricing")
            .method("GET")
            .path("/products/42")
        .willRespondWith()
            .status(200)
            .body(new PactDslJsonBody()
                .stringType("id", "42")
                .decimalType("price", 89.90)
                .stringValue("currency", "USD"))
        .toPact();
}
```

Both pacts share provider name `catalog-api`, yet differ in consumer name and data expectations. If `catalog-api` returns a JSON payload containing `id`, `name`, `available`, `price`, and `currency`, the provider can satisfy both contracts.

Design rules to preserve:

- Each consumer declares only interactions its code actually invokes. Do not copy the provider's entire response schema into every pact.
- Use data-type or format matchers for variable values where the consumer does not depend on exact content. Use exact values when consumer behavior depends on that specific value.
- If the same consumer calls multiple endpoints on the provider, group those interactions into that pair's pact.
- If one interaction requires multiple states, describe each state separately. Do not collapse scenarios into one ambiguous example response.
- Keep consumer names, provider names, and versions consistent across tests, publishing, provider verification, and deployability checks.

A per-pair contract reflects **how the consumer uses the API**, not the full API design. If the provider adds a new field the consumer ignores, that consumer's contract generally does not need updating. If the provider removes a field the consumer depends on, that specific contract must expose the incompatibility.

## 4. Verifying one provider against multiple pacts

Consumer tests only prove the client works with mocked responses as described. Provider CI must verify the real application build against all relevant pacts.

For instance, a `catalog-api` build must be checked against:

1. `web-store`'s Pact.
2. `pricing-engine`'s Pact.
3. `warehouse-sync`'s Pact.

All pacts are verified against the same provider build. Results must be published tagged with that specific provider version. If one pact fails, the provider build lacks evidence of satisfying the full selected set of contracts.

With Pact JVM and JUnit 5, provider tests can use `@Provider`, `@PactBroker`, and `PactVerificationInvocationContextProvider`. The skeleton below shows running each interaction fetched from the Broker:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT)
@Provider("catalog-api")
@PactBroker
class CatalogProviderPactTest {

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product 42 is published")
    void product42IsPublished() {
        // Seed product 42 fixture in test database.
    }

    @State("product 42 has an active price")
    void product42HasAnActivePrice() {
        // Seed product and price data needed for interaction.
    }
}
```

Broker configuration must specify the pact source and which consumer versions to verify. In practice, teams typically select versions from active development branches plus relevant deployed or released versions. Selection must ensure consumers running in production are not skipped simply because their branch is old or inactive.

Provider verification must handle provider states deterministically. A state like `product 42 is published` must create the exact data required by the interaction. If two consumers need the same business state, they can share a state handler. If two consumers need different preconditions, name states to reflect those conditions, such as `product 42 has an active price` or `product 42 is visible to retail channel`.

Never rely on interaction execution order to prepare data. Each state handler must run independently, be repeatable, and prevent one consumer's data from affecting the next consumer. Databases, clocks, random IDs, and auxiliary services must be isolated or controlled in the test environment.

### Selecting which pacts to verify

The provider does not necessarily have to verify every pact ever published in history. A consumer can have many versions and branches. Verifying only the globally latest pact risks missing a version still running in production. Verifying all historical versions slows pipelines and may fail on retired contracts.

With Pact Broker, configure consumer version selectors to pick meaningful pacts, typically:

- Pacts from active development branches the team wants early feedback on.
- Pacts of consumer versions currently deployed or released in environments requiring protection.
- Newly published pacts to catch integration needs the provider does not yet satisfy.

Exact configuration depends on your organization's branching and release strategy. Clarify which environments are protected, which versions count as active, and who is responsible for retiring tracking on a decommissioned consumer. When changing selectors, verify that consumers running in critical environments remain included in the verified set.

## 5. Using Pact Broker to manage the compatibility matrix

Pact Broker stores pacts by consumer version and provider version, alongside provider verification results and deployment records. This allows one provider with multiple consumers to be modeled as multiple independent compatibility relationships.

Simple matrix example:

| Consumer version | Provider version | Verification result |
|---|---|---|
| `web-store@a12f` | `catalog-api@c91d` | Passed |
| `pricing-engine@b34e` | `catalog-api@c91d` | Passed |
| `warehouse-sync@d56a` | `catalog-api@c91d` | Failed |

In the example, provider version `c91d` satisfies two consumers but fails `warehouse-sync`. This result does not mean every consumer is broken or every provider API is wrong. It pinpoints the exact pair with an incompatible interaction and lets teams inspect the corresponding pact.

Versions must be immutable identifiers, usually a Git SHA or unique build version. Never use `latest` as a test version because that label can point to different artifacts over time. Branches categorize development streams; immutable versions provide exact traceability to the build that produced the evidence.

### Pre-deployment checks

`can-i-deploy` queries the Broker whether a participant version can deploy to a target environment based on known compatibility relationships.

When deploying the provider, check the provider version against consumer versions recorded in that environment:

```bash
pact-broker can-i-deploy \
  --pacticipant catalog-api \
  --version "$GIT_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

When deploying a consumer, check the consumer version against the provider version currently deployed in the target environment:

```bash
pact-broker can-i-deploy \
  --pacticipant web-store \
  --version "$GIT_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

After a successful deployment, the pipeline must record the deployment in the Broker so subsequent checks know exactly which versions run in that environment. Publishing pacts without verification results, or deploying without recording deployments, leaves gaps in the compatibility matrix and decisions may no longer reflect actual state.

A `can-i-deploy` result is meaningful only when the Broker holds all relevant pacts, verification results, versions, and deployment records. It does not replace functional testing or end-to-end testing; it provides a compatibility check gate across declared participants.

## 6. Organizing contracts per consumer with Spring Cloud Contract

Spring Cloud Contract (SCC) generally follows a provider-driven model: the provider team manages contracts and uses those definitions to generate provider tests and consumer stub artifacts. When one provider serves multiple consumers, the team still needs to clarify which contracts serve which consumers.

A repository structure can organize contracts by consumer group:

```text
catalog-api/
  src/
    test/
      resources/
        contracts/
          web-store/
            product-card.groovy
          pricing-engine/
            product-price.groovy
          warehouse-sync/
            stock-item.groovy
```

This is repository-level organization; your project's SCC configuration must point to the appropriate contracts directory. From these definitions, SCC generates provider tests to verify interactions. When building stub artifacts, determine which consumers are allowed or expected to use which stub sets. You can distribute one artifact containing all provider stubs if that is shared policy, or configure distinct artifact classifiers/groups when clearer distribution boundaries are needed.

Example contract for `web-store`:

```groovy
Contract.make {
    description "web-store reads a product card"

    request {
        method GET()
        urlPath("/products/42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "42",
            name: "Coffee Grinder",
            available: true
        )
    }
}
```

The contract for `pricing-engine` can describe the same endpoint with responses and states matching pricing needs:

```groovy
Contract.make {
    description "pricing-engine reads an active product price"

    request {
        method GET()
        urlPath("/products/42")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "42",
            price: 89.90,
            currency: "USD"
        )
    }
}
```

Both contracts must be verified by provider tests against the real application. Consumers can use Stub Runner to fetch the suitable stub artifact and test integration. However, placing files in folders `web-store` or `pricing-engine` does not by itself create separate participants or a compatibility matrix like Pact Broker. Teams must design packaging, versioning, and artifact distribution rules so consumers receive the right stub set.

SCC works well when the provider is the formal contract owner and wants centralized change control. If the organization needs explicit tracking per consumer version, per pact, and per verification result across consumer-provider relationships, Pact Broker offers that model more directly. Regardless of tool choice, each consumer group still needs clear identification so differing requirements do not accidentally merge into one shared contract.

## 7. Handling changes when multiple consumers depend on the provider

When the provider changes, the question to ask is which consumers actually depend on the changed part. Per-pair contracts answer that question through concrete interactions.

| Provider change | Potentially affected consumers | Handling approach |
|---|---|---|
| Remove `name` from response | `web-store` if displaying names | Keep old field during transition or update consumer first |
| Change `price` from number to string | `pricing-engine` | Agree on new schema and coordinate release |
| Change `quantityOnHand` to nested object | `warehouse-sync` | Update warehouse consumer's mapper and contract |
| Add `imageUrl` field | Whichever consumer starts using new field | Usually backward compatible if older consumers ignore it |
| Require `X-Channel` header | Any consumer not yet sending the header | Allow transition period or roll out consumers in phases |

Never conclude a change is safe just because one pact passes. If `web-store` does not use `price`, its pact will not catch the provider breaking price data. Verify all contracts associated with the provider, then read results per pair.

When a breaking change is needed, use an expand-then-remove path:

1. Provider adds new behavior while still supporting old behavior.
2. Consumers are updated in a controlled sequence.
3. Consumers publish new contracts and the provider verifies the new interactions.
4. Check the Broker to confirm no deployed consumer version still depends on the old behavior.
5. Remove the old behavior only after relevant environments have migrated.

If two consumers have conflicting demands that the provider cannot satisfy simultaneously, revisit the API design. Use endpoint versioning, content negotiation, semantically clear headers, or split responsibilities into separate APIs. Do not silently serve consumer-specific responses if that rule is undocumented, untested, and unmaintained.

## 8. Common design mistakes

**Merging multiple consumers into one pseudo-consumer.** This misleads the Broker about version lifecycles. One consumer may deploy a new version while another still runs an old version; a single shared identity cannot accurately represent that difference. Use distinct participants for every application with an independent lifecycle.

**Creating separate provider names per consumer for the same service.** This fragments evidence and prevents one provider build from being recognized as one version that must satisfy all relationships. Use one shared provider identity when one deployed service serves those consumers.

**Copying the full response schema into every pact.** Consumers become coupled to changes in fields they do not use. Limit each contract to requests/responses meaningful to that consumer; use overall schema contracts or API docs to describe the full API surface.

**Verifying only the latest pact.** Older consumer versions may still run in production. Select pacts based on branches and deployed/released status, not merely most recent publish time.

**Running provider verification only on provider commits.** A consumer may publish a new interaction the provider has not yet checked. Trigger verification both when new pacts are published and when the provider changes.

**Sharing mutable test data across consumers.** One state handler can overwrite data another interaction needs. Create independent fixtures, clean up data consistently, and avoid test order dependencies.

**Treating stub tests as proof of provider compatibility.** A consumer running against a stub only proves how the consumer interacts with that stub. The provider must still run verification against the real app to prove it satisfies the contract.

**Not recording deployments.** The Broker cannot know which versions run in an environment if pipelines skip deployment records. Compatibility gates will then lack the data needed to evaluate active consumers.

## 9. Rollout workflow for a per-pair contract strategy

A workflow applicable to Java/Spring teams:

1. **Inventory integration relationships.** Record consumer participant, provider participant, deployment environments, and endpoints or messages used by each pair.
2. **Lock down participant identities.** Ensure consumer and provider names stay consistent across code, CI, and Broker.
3. **Author contracts on consumer or provider side.** With Pact, each consumer creates its own pact for the provider. With SCC, the provider organizes contracts by consumer or clearly owned interaction group.
4. **Run consumer-side tests.** Verify client code builds requests and handles responses as expected.
5. **Publish contracts and versions.** Use Git SHAs or immutable build versions; record branches for appropriate pact selection.
6. **Run provider verification.** Fetch active contracts, set up independent states, and verify against the same provider build.
7. **Publish results.** Attach verification results to the exact provider version and contract.
8. **Check before deploy.** Use the compatibility matrix or version-pinned stub artifacts to decide whether deployment can proceed.
9. **Record deployments.** Update environment state in the Broker after successful deployment.
10. **Review retired relationships.** When a consumer is retired, update deployment/release records so selectors stop treating it as an active consumer.

For a provider with many consumers, the provider pipeline should include a summary step grouped by pair. Reports should clearly state which consumers passed, which failed, which interactions mismatched, and which provider version was verified. This enables the exact consumer team to coordinate with the provider team without guessing from a generic failure log.

## 10. Checklist for a provider serving multiple consumers

- [ ] Each consumer with an independent deployment lifecycle has its own participant identity.
- [ ] All contracts for the same provider share a single provider identity.
- [ ] Each pact includes only interactions the corresponding consumer actually uses.
- [ ] Interactions have clear descriptions and provider states.
- [ ] Provider CI verifies all active pacts on the same provider build.
- [ ] Consumer versions and provider versions are immutable identifiers.
- [ ] Selectors retain pacts of consumer versions deployed or released in environments needing protection.
- [ ] New pacts can trigger provider verification.
- [ ] State handlers are independent, repeatable, and test data is isolated.
- [ ] `can-i-deploy` checks the right participant version and target environment.
- [ ] Pipelines record deployments after successful deploys.
- [ ] Breaking changes are evaluated per pair with migration paths for active consumers.

Per-pair contracts let a single provider serve multiple consumers while keeping each integration's expectations and risks under control. Each consumer describes only the interface surface it actually uses; the provider verifies all active contracts on its build version; the Broker stores evidence by version and environment. With Pact, consumer-provider relationships and compatibility matrices are represented directly. With Spring Cloud Contract, providers can organize contracts and stubs by consumer group while explicitly defining packaging and distribution rules. When identities, versions, states, and deployment records are governed consistently, changes in any consumer or provider can be evaluated at the exact right scope before release.

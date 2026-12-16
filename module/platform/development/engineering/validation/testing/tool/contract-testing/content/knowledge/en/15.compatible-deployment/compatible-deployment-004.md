# Checking a Provider Against Consumers Currently in Use

## 1. Why Must a Provider Check Currently Running Consumers?

In Java/Spring microservice systems, a single provider often serves multiple independent consumers. For example, `product-provider` may be called by `checkout-web`, `checkout-mobile`, and `shipping-service`. These consumers release on separate schedules, so production can simultaneously have multiple client versions.

When a provider changes a controller, DTO, Jackson configuration, authentication filter, or error-handling logic, a test suite checking only the latest consumer may miss an older consumer still in use. A new provider build might satisfy the API that `checkout-web@v8` needs while breaking requests from `checkout-mobile@v4` running on users' devices.

**A provider must be verified against the contracts of consumer versions still in use**, rather than solely against the latest newly published Pact. This is a crucial part of contract testing with Pact and Pact Broker: consumers describe the interactions they need, the provider runs verification against the appropriate contracts, and the Broker stores results by version and environment to support deployment decisions.

This lesson belongs to the **Compatible Deployment** chapter in the practical Java/Spring contract testing automation module. Using `product-provider` and multiple consumers as an example, we will explore how to select Pacts by deployment/branch, prepare provider states, handle rolling deployments, and connect verification with `can-i-deploy` in CI/CD.

After this lesson, you will be able to:

- Explain why the “latest Pact” does not necessarily represent every running consumer.
- Identify which consumers a provider must support in a given environment.
- Select Pacts using appropriate consumer version selectors during provider verification.
- Design test data and provider states to run multiple contracts reliably.
- Distinguish provider verification from checking deployability into a target environment.
- Handle multiple consumer versions during rolling, canary, and API upgrade processes.

## 2. A Provider Can Have Multiple Active Consumer Versions

Suppose provider `product-provider` exposes:

```http
GET /products/{id}
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "sku-42",
  "name": "Mechanical Keyboard",
  "available": true
}
```

Three consumers use this API:

| Consumer | Running version | Communication requirements |
|---|---|---|
| `checkout-web` | `web-108` | Reads `id`, `name`, and `available` |
| `checkout-mobile` | `mobile-42` | Reads `id`, `name`; older app unaware of new fields |
| `shipping-service` | `shipping-27` | Reads `id` and product status to decide shippability |

These versions may be deployed at different times. During a rollout, production can even have both `checkout-web@web-107` and `checkout-web@web-108` serving traffic simultaneously.

The provider team prepares build `product-provider@provider-205` to change DTO serialization. If only `checkout-web`'s latest Pact is verified, the provider might PASS while another active consumer's response is broken.

```mermaid
flowchart TD
    W[checkout-web<br/>web-108] -->|Pact A| P[product-provider<br/>provider-205]
    M[checkout-mobile<br/>mobile-42] -->|Pact B| P
    S[shipping-service<br/>shipping-27] -->|Pact C| P
    P --> V[Provider verification]
    V --> R[Publish result to Pact Broker]
```

A single provider verification run can execute multiple interactions pulled from multiple Pacts. The goal is to test communication requirements that still matter to the running system, not merely to make an arbitrary contract file green.

## 3. What Does “Consumers Currently in Use” Mean?

Not every consumer that has ever published a Pact is still running. A consumer version may be:

- Currently deployed in production or staging.
- Released and still supported, such as a mobile app distributed to users who have not updated yet.
- Undergoing a rollout, canary, or blue/green deployment.
- Existing only on an experimental branch, not yet released/deployed.
- Decommissioned and confirmed by the team to be outside the support scope.

When checking a provider before deployment, select the right set of consumer versions according to the organization's **usage and environment policy**.

| Consumer version state | Consider in provider verification? | Reason |
|---|---|---|
| Deployed in production | Yes | Directly calling the provider |
| Deployed in staging | Yes when checking a staging release | Must ensure the combination in the staging environment |
| Undergoing rollout/canary | Yes | A portion of traffic may still reach that version |
| Mobile app released, still supported | Usually yes | Users may not have updated the app; the version can still call the API |
| Only on a personal branch, unreleased/undeployed | Policy-dependent; may be WIP/pending | Does not necessarily block provider release immediately |
| End-of-support and no longer deployed | Usually no | No consumer left to guarantee, once end-of-support is confirmed |

**Do not infer usage status from version names or branches.** A Pact with the newest version name is not necessarily the consumer running in production. Conversely, an older version may still be a client actively used by customers.

For mobile apps, recording deployments differs from a backend service always running on servers. Teams must agree on the meaning of the `released` state: a version published to an app store and still supported can keep calling the provider for a long time. Selecting only server-side deployed versions risks omitting active mobile versions.

## 4. Pact Broker Helps Identify Relevant Consumer Versions

Pact Broker stores participants (consumers/providers), application versions, Pact content, branch metadata, verification results, and deployment/release records if pipelines report them.

Example Broker data:

| Participant | Version | Branch | Environment / status |
|---|---|---|---|
| `checkout-web` | `web-108` | `main` | Deployed production |
| `checkout-web` | `web-107` | `release/8.x` | Still part of production rollout |
| `checkout-mobile` | `mobile-42` | `main` | Released, still supported |
| `shipping-service` | `shipping-27` | `main` | Deployed production |
| `checkout-web` | `web-109-rc1` | `feature/new-price` | Unreleased, under testing |

The Broker cannot automatically guess which versions are running if CI/CD does not send publish, deployment/release, and branch information properly. Provider verification selectors only pick from data the Broker knows. Therefore, **recording deployments/releases is part of pipeline design**, not optional note-taking.

### Application Version, Branch, and Environment Differ

- **Application version:** immutable build identifier, e.g., commit SHA or build ID.
- **Branch:** development line from which the version was published, e.g., `main` or `release/8.x`; branches move.
- **Environment:** where the version is deployed, e.g., `production` or `staging`.
- **Released:** version recorded as distributed per organizational policy; for mobile apps, this state can be critical even without a server deployment.
- **Pact content:** interactions and matchers the consumer needs the provider to support.
- **Verification result:** evidence that a provider version tested specific Pact content.

A new provider version must not automatically be assumed compatible merely because its branch is `main`. Likewise, a Pact from a feature branch does not necessarily represent consumers running in production.

## 5. Consumer Version Selectors: Selecting the Right Pacts to Verify

Pact Broker supports **consumer version selectors** so provider verification pulls appropriate Pacts from the Broker. Rather than taking only a single latest Pact, the provider can select deployed/released versions and main-branch versions according to team strategy.

A common policy includes:

1. Deployed or released consumer versions, to protect applications in use.
2. The latest Pact from the main branch, for early detection of evolving consumer changes.
3. WIP/Pending Pacts if the team wants to test new contracts without immediately failing all provider builds when a new contract appears.

**Selectors define the scope of Pacts to verify; they do not prove compatibility.** Only actual verification results show whether the provider satisfies the selected interactions.

### Conceptual Selector Example

The following conceptual payload illustrates one selector fetching deployed/released versions and one fetching the latest version of the `main` branch:

```json
[
  {
    "deployedOrReleased": true
  },
  {
    "branch": "main",
    "latest": true
  }
]
```

This is a **Pact Broker selector structure example**, not a complete configuration file for every plugin. How selectors are passed depends on the Pact JVM/plugin and version in use. If a specific environment must be targeted, use the selector/environment options supported by your tool version and inspect deployment data in the Broker.

The `deployedOrReleased` selector is useful when the provider needs to check consumer versions still in use per Broker data. The `main` branch selector adds the newest contract from the primary development line, helping the provider detect upcoming API changes early before consumers release.

Do not select only `latest: true` across all consumers if the goal is protecting all deployed/released consumer versions. The newest consumer may have replaced an old Pact on main while an older mobile build is still used by customers.

### A Provider Verification Configuration Example

With Pact JVM/JUnit 5, provider verification configuration usually ties the provider name and Broker to a test class. Illustrative example:

```java
@Provider("product-provider")
@PactBroker
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ProductProviderVerificationTest {
    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifySelectedPacts(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is a test skeleton; selector configuration, Broker URL/credentials, provider version, branch, and verification result publishing must be declared according to the Pact JVM version in use. Never assume `@PactBroker` alone selects all right consumer versions. Inspect logs showing which Pacts were downloaded and which interactions ran.

## 6. Multi-Consumer Example and the Risk of Verifying Only the Latest Pact

Suppose the Broker holds:

| Consumer | Version in use | Pact | What the provider must satisfy |
|---|---|---|---|
| `checkout-web` | `web-108` | A | `name` is string, `available` is boolean |
| `checkout-mobile` | `mobile-42` | B | `name` is string, 404 response has agreed error structure |
| `shipping-service` | `shipping-27` | C | `available` and `shippingClass` per declared matchers |
| `checkout-web` | `web-109-rc1` | D | Adds `unitPrice`; only on experimental branch |

If the provider verifies only Pact D (latest), it fails to check B and C. A response refactor might cause the old mobile app to fail parsing 404 errors, or shipping service to stop reading `shippingClass`.

| Pact selection strategy | What is checked | Remaining risk |
|---|---|---|
| Latest Pact on main only | Latest development contract | Misses older consumers still in use |
| Deployed/released only | Consumer versions in use | May miss testing new contracts on main |
| Deployed/released + latest main | Active consumers and primary evolving contracts | Requires handling WIP/pending per policy |
| All Pacts ever published | Broadest historical scope | Many obsolete contracts with no users; verification time and fixture overhead grow |

The practical choice is typically **deployed/released plus latest main**, combined with a policy to retire obsolete consumer versions. If an application has hundreds of mobile versions still supported, teams need clear lifecycle management and can bound scope via release policy/environments. Never delete or skip an old Pact just to speed up the pipeline while that version is still actively used.

## 7. Provider Verification Runs Against the Real Application and Isolated Data

Provider verification must test requests/responses through real controllers, services, HTTP message converters, and Spring configuration. With Spring Boot, the application can run on a random port and configure the Pact target:

```java
@Provider("product-provider")
@PactBroker
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ProductProviderPactTest {
    @LocalServerPort
    int port;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product sku-42 exists")
    void productExists() {
        // Prepare sku-42 data in the test database.
    }
}
```

When a provider loads multiple Pacts, the same provider state may be used across several interactions. State handlers must create deterministic data and be repeatable. Example:

```java
@State("product sku-42 exists")
void productExists() {
    productRepository.deleteById("sku-42");
    productRepository.save(
            new ProductEntity("sku-42", "Keyboard", true, "STANDARD"));
}

@State("product sku-42 does not exist")
void productDoesNotExist() {
    productRepository.deleteById("sku-42");
}
```

The code above only illustrates fixture intent. Entities, repositories, and transactions must be adapted to the real application. Never use a production database or data created by real users. If provider verification runs in parallel, avoid interactions overwriting the same record; use distinct IDs, separate databases/schemas, or safe reset mechanisms.

### Why Must the Same Provider State Be Consistent?

Consumer A and consumer B may both declare `given("product sku-42 exists")` yet expect different parts of the response. The provider state must set up the business condition satisfying both, without depending on the order of previous interactions. If one state handler leaves behind data that alters the next test's outcome, verification can flake between PASS and FAIL.

If two consumers describe different states, create distinct, meaningfully named provider states, such as:

- `product sku-42 exists and is available`
- `product sku-42 exists but is discontinued`
- `product sku-42 does not exist`

The state name on the provider must match the name declared in the Pact. A state name is a data-preparation condition, not an endpoint name or application version.

## 8. When an Old Consumer Is No Longer Relevant

A provider does not have to support every Pact that ever existed forever. A consumer version may be superseded, retired, or past its support policy expiration. However, ending support must be **a verifiable decision**, not arbitrarily deleting Pacts.

A retirement process should include:

1. Identifying consumer versions deployed/released in each environment.
2. Confirming the old version no longer receives traffic or is outside its support window.
3. Completing rollout/upgrades, especially for mobile apps with long update cycles.
4. Recording accurate deployment/release status in the Broker and updating version selector policies.
5. Only then removing the version from the mandatory Pact set supported by the provider.

For example, `checkout-mobile@mobile-42` is supported for 12 months. Even after `mobile-43` is released, one cannot assume every device has updated. A provider changing responses and verifying only mobile-43's Pact could break users still on mobile-42.

Conversely, if mobile-42 is out of support, no longer deployed/released per policy, and the organization confirms service can stop, the team may exclude that Pact from mandatory scope. Keep contract/verification history for traceability; there is no need to purge all historical data from the Broker.

## 9. WIP and Pending Pacts: Protecting Active Consumers While Adopting New Changes

During development, a consumer feature branch may publish a new Pact before the provider is ready to satisfy it. If every new Pact immediately became a mandatory condition on all provider builds, teams could block one another.

Pact Broker/Pact JVM support WIP and pending Pact mechanisms in appropriate versions/configurations. Common semantics:

- **Deployed/released selectors:** prioritize consumer versions actively in use or still supported.
- **Latest main selector:** adds the latest contract from the primary development line.
- **WIP Pact:** helps the provider pipeline discover and attempt verifying newly published Pacts from a given point onward, per configuration.
- **Pending Pact:** allows applying a policy for handling new-contract failures without necessarily failing the provider build as if it were an accepted mandatory Pact.

Pending does not mean the interaction PASSed. If the provider fails a pending Pact, that result must still be surfaced and addressed before the consumer releases. Once a Pact is accepted as an official contract and becomes a deployment requirement, policy must ensure compatibility evidence exists.

Never use pending to hide a provider breaking an already-deployed consumer version. Contracts of consumers actively in use must stay within mandatory protection per policy.

## 10. Combining Provider Verification with `can-i-deploy`

Provider verification and `can-i-deploy` are two related yet distinct steps:

| Step | Question |
|---|---|
| Provider verification | Does the running provider build satisfy each selected Pact? |
| Publish verification result | Has the Broker received evidence for the exact provider version and Pact? |
| `can-i-deploy` | Is this provider version compatible with the consumer versions recorded in the target environment? |
| Record deployment | After real deployment, does the Broker know which version is now in use? |

Example provider pipeline:

```mermaid
flowchart TD
    A[Provider commit] --> B[Build product-provider@p205]
    B --> C[Load deployed/released consumer Pact selectors]
    C --> D[Run provider verification]
    D --> E[Publish result for p205]
    E --> F[can-i-deploy p205 to production]
    F --> G{Compatible with consumers in production?}
    G -->|Yes| H[Deploy p205]
    G -->|No or unknown| I[Block and investigate]
    H --> J[Record provider deployment]
```

If provider verification PASSes against three selected Pacts, yet selectors missed a deployed mobile consumer, that result is not enough to allow deployment. `can-i-deploy` checks against environment data and relationships known to the Broker, though it also relies on consumer/provider deployments being accurately recorded.

Some illustrative CLI commands:

```bash
# Provider version comes from the immutable commit/build under test.
pact-broker can-i-deploy \
  --pacticipant "product-provider" \
  --version "$PROVIDER_VERSION" \
  --to-environment "production"

# Run only after the provider artifact has deployed successfully.
pact-broker record-deployment \
  --pacticipant "product-provider" \
  --version "$PROVIDER_VERSION" \
  --environment "production"
```

These are Pact Broker CLI examples; URLs, credentials, and versions must be supplied per the CI environment. Use the exact syntax of the installed CLI. Never use `main` or `latest` instead of an immutable artifact version. If the gate returns missing evidence, inspect selectors, verification publishing, and environment data; never ignore errors by forcing the exit code to succeed.

## 11. Rolling Deployments: Multiple Consumer Versions Can Coexist

In a rolling deployment, neither provider nor consumer replaces all instances simultaneously. For instance, checkout-web has some instances on `web-107` and some on `web-108`. Both can send requests to the provider during the same time window.

The new provider must be compatible with **all consumer versions still capable of sending requests** during the transition period. If provider p205 only supports web-108's Pact while web-107 still receives traffic, the rollout can cause intermittent errors depending on which instance handles requests.

Risk mitigation strategies:

- Use expand–migrate–contract: the provider expands to support both old and new APIs, consumers upgrade, and only then is the old API removed.
- Maintain backward compatibility throughout rolling/canary periods.
- Accurately record deployment versions in the Broker as each stage completes.
- Do not retire old Pacts before confirming no instances/consumers still require them.
- On rollback, update deployment status so the Broker reflects the actual running version.

With canary releases, a new version might receive only a small percentage of traffic. It is still an active consumer version; do not ignore its Pact just because its traffic share is small. Meanwhile, the old version still needs support for the remaining traffic.

## 12. Common Mistakes When Selecting Consumers to Verify

| Symptom | Common cause | Resolution |
|---|---|---|
| Provider PASSes yet old consumer breaks after deploy | Selector only pulls latest Pact on main | Add deployed/released consumer versions to the selection set |
| Old mobile app breaks after API change | Only backend deployments considered, released mobile versions omitted | Record/reconcile mobile release status and support policy |
| Feature-branch Pact turns provider pipeline red | New Pact not categorized as WIP/pending per policy | Design appropriate selectors and pending rules without skipping deployed Pacts |
| Provider verification fails to load expected Pacts | Wrong participant name, Broker credentials, or selector/branch | Verify consumer/provider names, selector logs, and publish metadata |
| An interaction PASSes in isolation yet FAILs in suite | Provider states share data or depend on order | Build independent, repeatable, parallel-safe fixtures |
| Provider tests green yet `can-i-deploy` reports missing evidence | Verification result unpublished or environment unrecorded | Publish under exact provider version, update deployment metadata |
| Old version still selected despite retirement | Broker retains stale deployed/released data or retirement unrecorded | Verify actual status and update deployment/release lifecycle |
| New provider compatible with main yet incompatible with production | Deployed consumer Pact differs from latest Pact | Verify both deployed/released consumers and main Pact per policy |

When provider verification fails, read logs to pinpoint which interaction, which consumer Pact, and which state caused the failure. Never merely log "provider verification failed" and widen matchers indiscriminately. Determine whether the provider changed the HTTP method/path/status/header/body or whether fixture data was wrong.

## 13. Practice with Three Spring Consumers

Suppose you have:

- `checkout-web` calls `GET /products/{id}` and uses `name`, `available`.
- `checkout-mobile` calls the same endpoint yet requires preserving the old 404 error structure.
- `shipping-service` uses `shippingClass` to determine delivery routing.

Practice in order:

1. Each consumer runs Pact tests with a real HTTP client and publishes its Pact with an immutable application version.
2. Record currently deployed/released versions in the test Broker environment.
3. Configure provider verification selectors to fetch deployed/released consumer versions and latest main.
4. In `product-provider`, implement provider states matching each Pact's preconditions; fixtures must be isolated.
5. Run verification against the new provider build and observe each interaction and consumer Pact selected.
6. Intentionally rename the `shippingClass` field or 404 error structure to see which Pact catches the discrepancy.
7. Publish verification results with the provider version and check `can-i-deploy` for the test environment.
8. Simulate retiring a consumer version; update deployment/release metadata per policy and observe how the selected Pact scope changes.

### Result Recording Table

| Consumer | Version | Usage status | Pact selected? | Verification against new provider |
|---|---|---|---|---|
| checkout-web | web-108 | Deployed production | Record actual result | PASS/FAIL |
| checkout-mobile | mobile-42 | Released, still supported | Record actual result | PASS/FAIL |
| shipping-service | shipping-27 | Deployed production | Record actual result | PASS/FAIL |
| checkout-web | web-109-rc1 | Feature branch, unreleased | Per WIP/main policy | Pending/PASS/FAIL |

Do not mark PASS merely because that application's consumer Pact test is green. The verification column must reflect the result of the real provider actually executed and published. If a Pact was not selected by selectors, record "not selected" explicitly and verify whether that was intentional per policy or a configuration gap.

## 14. Pre-Release Checklist for a Provider

- [ ] The list of consumer participants calling the provider is complete.
- [ ] Deployed/released versions are accurately recorded in Pact Broker.
- [ ] Versions still present in rolling/canary or still supported have been accounted for.
- [ ] Provider verification selectors pull the right consumer versions—not just latest main if older clients remain.
- [ ] New Pacts on main/WIP are handled according to a clear pending policy.
- [ ] Provider verification runs on the artifact about to be deployed, via real HTTP endpoints and Spring configuration.
- [ ] Provider states create deterministic, isolated, repeatable fixtures.
- [ ] Verification results are published with an immutable provider version.
- [ ] `can-i-deploy` is called for the provider version and target environment.
- [ ] Post-deploy/rollback, deployment metadata is updated so the Broker reflects actual state.

## 15. Self-Assessment

You have mastered this topic when you can answer:

1. Why is verifying `checkout-web`'s latest Pact insufficient to ensure `product-provider` is compatible with supported `checkout-mobile`?
2. Which data do consumer version selectors use to pick Pacts to verify?
3. Why does the `main` branch not replace the list of deployed/released versions?
4. How does a pending Pact differ from a PASS result?
5. When a rolling deployment still has two consumer versions, which contracts must the new provider satisfy?
6. If provider verification PASSes yet `can-i-deploy` lacks evidence, which data should be inspected?

**Core point:** a provider must be verified against contracts representing **the consumer versions that may still use it**, not only against the latest consumer under active development. Pact Broker selectors help pick the right contract set; provider verification creates evidence for the real build; deployment metadata and `can-i-deploy` tie that evidence to the target environment. When these three pieces are kept accurate, teams can release independently while protecting active consumers.

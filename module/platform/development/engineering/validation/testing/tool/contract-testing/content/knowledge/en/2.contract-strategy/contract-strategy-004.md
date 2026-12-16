# Contract Authorship and Storage Location Are Two Different Decisions

## Lesson Objectives

In a **contract testing** strategy, two questions are often conflated into one: **who writes and decides the content of the contract?** and **where is the contract stored?** After this lesson, you will be able to:

- Distinguish **authorship**, **approval authority**, **storage management**, and **contract verification responsibility**.
- Design ways to organize contracts in the consumer repository, the provider repository, a dedicated contract repository, or Pact Broker without confusing storage location with the source of requirements.
- Explain the roles of **Pact/Pact Broker** and **Spring Cloud Contract** in Java/Spring, including when contracts are authored and distributed in different places.
- Define rules for versioning, provenance, CI/CD, access control, and handling breaking integration changes.
- Choose a model suited to the number of consumers, API ownership, and how teams deploy independently.

## 1. Ask the right four questions before picking a tool

Suppose there are two Spring Boot services:

- **Checkout** is the *consumer*: needs to call an HTTP API to fetch product prices before finalizing an order.
- **Pricing** is the *provider*: provides the price-lookup API and is responsible for returning accurate data.

Both teams agree on an interaction:

~~~http
GET /api/v1/prices/sku-42 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND"
}
~~~

From this single interaction, four decisions must be separated:

| Question | Decision to make explicit | Example |
|---|---|---|
| **Who is the author?** | Which party states concrete requirements and writes/edits the contract content? | Checkout writes the expectations it needs from Pricing |
| **Who has approval authority?** | Who confirms the contract is valid, avoiding unsupported demands or breaking changes? | Checkout approves expectations; Pricing reviews feasibility |
| **Where is the contract stored?** | Where does the editable source live and where is the version used for testing published? | Source in Checkout repo; Pact artifact published to Broker |
| **Who verifies and when?** | Which build runs the interaction against the real implementation? | Pricing CI verifies the Pact on the candidate provider build |

**Authorship** here means the *technical responsibility of establishing the commitments to be tested*, not a legal copyright question. **Storage location** is how contract artifacts are placed, managed, discovered, and distributed. Having merge permissions to a repository does not necessarily make someone the author of the requirement: one team can open a pull request while another team holds approval authority.

Key point to remember: *moving a contract from a consumer repo to a provider repo does not automatically turn a consumer-driven contract into a provider-driven one*. Likewise, publishing a Pact to a central server does not make Pact Broker the designer of the interaction.

## 2. Two independent axes: authorship and storage location

### 2.1. Axis A — Who decides the content?

**Consumer-authored / consumer-driven contract**

The consumer describes **the interactions it actually needs**: which requests are sent, which responses the client knows how to handle, and which errors the client depends on. The provider verifies it satisfies those expectations. This suits cases where multiple consumers use different parts of an API and provider changes can impact each consumer differently.

Example: Checkout only needs `sku`, `priceMinor`, and `currency`. An internal dashboard might also need `priceListId`. Two separate Pacts reflect two concrete needs. Consumers are not forced to know Pricing's full schema or every endpoint.

**Provider-authored / provider-driven contract**

The provider defines the **published interface** and request/response rules, and proactively publishes documentation or stubs. Consumers implement against these commitments and raise feedback when gaps appear. This model fits platform APIs, public APIs, or centrally governed APIs.

Example: Pricing commits to a price schema with ISO currencies and standard error codes; the Pricing team authors the Spring Cloud Contract DSL, using those contracts to verify the provider and publish stubs.

**Shared authorship**

The consumer team can propose interactions via PR into a shared repository, the provider reviews feasibility, and an architecture group approves compatibility policies. What matters is not the "shared ownership" label, but **who makes the final call on each change and who is accountable when a contract no longer reflects reality**.

### 2.2. Axis B — Where does the contract source live and how is it distributed?

Common locations:

1. **Consumer repo:** contracts are maintained alongside client code/tests. When the client changes expectations, the same PR updates tests and contracts.
2. **Provider repo:** contracts are maintained alongside endpoints/controllers. The provider easily runs verification within the same build.
3. **Dedicated contract repo:** contracts form a separate project with its own versions, review permissions, and pipeline. Suits cases where multiple repos share a canonical rule set.
4. **Registry/Broker or artifact repository:** stores generated contracts or packaged stubs so other systems can access them by version. For example, **Pact Broker** holds Pacts and verification results; a Maven artifact repository stores **Spring Cloud Contract stubs**.

Do not equate **where editable source lives** with **where published artifacts go**. With Pact, Java tests in the consumer are usually the source generating the Pact; the exported Pact JSON file is the artifact; the Broker stores published releases with metadata. With Spring Cloud Contract, the DSL may live in the provider repo or a dedicated repo, while stub ZIPs/JARs may be published to a Maven repository.

### 2.3. Combination matrix

| Author → Source location | Consumer repo | Provider repo | Dedicated contract repo |
|---|---|---|---|
| **Consumer-authored** | Natural fit with Pact: tests and expectations travel with client | Consumer opens PR contributing contracts; provider reviews and verifies | Consumer submits PRs to shared repo under review policy |
| **Provider-authored** | Can provide provider-generated specs for consumer use; avoid stale copies | Natural fit with Spring Cloud Contract and API docs in provider repo | Provider maintains shared DSL/OpenAPI consumed by multiple repos |
| **Shared authorship** | Consumer stores source, provider reviews PRs or published versions | Provider stores source, consumer reviews API changes | Cross-team review workflow in one repository |

**No cell is automatically "right" or "wrong".** Each cell requires suitable synchronization, permissions, and verification. Pact Broker or an artifact repository itself is a **versioned distribution/storage layer** that can be layered onto most cells.

~~~mermaid
flowchart TB
    C["Who writes content and states expectations?"]
    S["Where is the versioned contract source stored?"]
    V["Who verifies which provider build?"]
    P["Where are contracts / stubs published?"]
    C --> V
    S --> V
    V --> P
    P --> U["Consumers and CI/CD gates select exact version"]
~~~

The diagram illustrates **related** yet non-identical decisions: author, source location, verifier, and distribution location all need explicit assignment.

## 3. Example A: Consumer writes Pact, but published artifact lives in Pact Broker

### 3.1. Division of responsibilities

Checkout writes a consumer test for the exact interaction it needs. When the test passes against the mock server, the Pact is generated and Checkout CI publishes the Pact along with the **Checkout version** to the Broker. Pricing CI fetches relevant Pacts to verify the real implementation. The Broker stores contracts and verification results, but **does not infer contracts from source code and does not test the provider itself**.

| Action | Responsible party |
|---|---|
| Decide which fields Checkout needs | Checkout |
| Write and update Pact consumer tests | Checkout |
| Publish Pact with consumer version/branch | Checkout CI |
| Store Pact versions and verification history | Pact Broker |
| Prepare fixtures and verify interactions on Pricing | Pricing |
| Publish provider verification result with provider version | Pricing CI |
| Evaluate deployability in target environment | Deployment pipeline using matching version/deployment data |

### 3.2. Pact consumer test in Java

Simplified example (JUnit 5 and Pact JVM; imports/dependencies must match your project's library versions):

~~~java
@ExtendWith(PactConsumerTestExt.class)
class PricingContractTest {

    @Pact(consumer = "checkout", provider = "pricing")
    RequestResponsePact checkoutNeedsPrice(
            PactDslWithProvider builder) {
        return builder
            .given("SKU sku-42 has a VND price")
            .uponReceiving("checkout requests the item price")
            .path("/api/v1/prices/sku-42")
            .method("GET")
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body("""
                {"sku":"sku-42",
                 "priceMinor":199000,
                 "currency":"VND"}
                """)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "checkoutNeedsPrice")
    void checkoutCanReadPrice(MockServer mockServer) {
        // Illustrates communication through Pact mock server.
        var http = new RestTemplate();
        var price = http.getForObject(
            mockServer.getUrl() + "/api/v1/prices/sku-42",
            PriceDto.class
        );
        assertNotNull(price);
        assertEquals(199000, price.priceMinor());
        assertEquals("VND", price.currency());
    }
}
~~~

Here `PriceDto` is Checkout's model. In a real project, use the **actual `PricingClient` used by Checkout** (pointing its base URL to the mock server) to test serialization, error mapping, and client response handling. The example above is intentionally kept brief to highlight the Pact flow.

The consumer test proves: when the provider returns a response matching expectations, Checkout can process it. It **does not yet prove** the running Pricing build behaves correctly: reaching that conclusion requires verifying the contract against the real provider build.

### 3.3. Provider verifies published Pacts

A verification skeleton with Spring Boot and Pact JUnit 5:

~~~java
@Provider("pricing")
@PactBroker
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
class PricingProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void target(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU sku-42 has a VND price")
    void preparePrice() {
        // Prepare fixture sku-42, price 199000 VND in a
        // datastore dedicated to tests.
    }
}
~~~

This is an **illustrative skeleton**: Broker connection settings, credentials, Pact selection configuration, compatible Pact Spring/HTTP libraries, dependency injection, and real fixtures are required. `@State` establishes the condition for the endpoint to fulfill the interaction; never mock out the expected response at the HTTP layer and treat that as verifying the implementation.

CI should publish verification results tagged with **provider version/branch**, while recording deployed application versions in each environment. When using Pact Broker, `can-i-deploy` can answer "is the candidate version compatible with the relevant versions currently in the target environment?" based on the verification matrix and published deployment records.

~~~mermaid
sequenceDiagram
    participant C as Checkout CI
    participant B as Pact Broker
    participant P as Pricing CI
    C->>C: Run consumer Pact tests
    C->>B: Publish Pact + Checkout version/branch
    P->>B: Select and fetch Pacts to verify
    P->>P: Run tests against Pricing build and fixtures
    P->>B: Publish verification + Pricing version
    C->>B: Check deployability for target environment
    B-->>C: Status: sufficient / insufficient compatibility evidence
~~~

**Conclusion from Example A:** Checkout remains the author of the requirement even though the Pact JSON is stored in the Broker; Pricing verifies even though it did not author the interaction. Moving Pact JSON files into a directory in the Pricing repo would not change the origin of expectations if Checkout is still the side writing and requiring them.

## 4. Example B: Provider writes Spring Cloud Contract, but source lives in a shared repo

Suppose Pricing is organized as a platform API. The Pricing team specifies a canonical interface shared by multiple clients. Contract DSL files do not have to live inside the Spring Boot project itself: the organization can maintain a `pricing-api-contracts` repository with Pricing review ownership, and have the Pricing build pull the corresponding contract version.

### 4.1. DSL contract authored by Pricing

Spring Cloud Contract Groovy DSL example:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Pricing API returns a VND price"

    request {
        method GET()
        url "/api/v1/prices/sku-42"
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "sku-42",
            priceMinor: 199000,
            currency: "VND"
        )
        bodyMatchers {
            jsonPath('$.sku', byRegex('sku-[0-9]+'))
            jsonPath('$.priceMinor', byType())
            jsonPath('$.currency', byRegex('VND'))
        }
    }
}
~~~

From the DSL, Spring Cloud Contract can generate **provider verification tests** and **stubs** (depending on plugin/configuration). In this lesson, `priceMinor` is an integer in the smallest currency unit per API convention; `byType()` only checks type, so **non-negativity** rules, currency constraints, or price conversion require appropriate additional tests/schemas/validation.

When contracts live in a separate repo, the pipeline must specify the exact **contract commit or tag** that the Pricing build pulls. You can use external-contract support in your Spring Cloud Contract version or a controlled checkout/pin-dependency step. Never let builds silently pull latest `main`: the same provider commit could run two different contract sets across two builds.

### 4.2. Source and stubs do not have to live in the same place

~~~text
pricing-api-contracts (shared repo, Pricing approves PRs)
  contracts/pricing/get-price.groovy
                |
                | pin commit/tag
                v
pricing-service (provider repo, Spring Boot)
  CI: generate tests -> verify implementation -> package stub
                |
                v
Maven/Gradle artifact repository
  com.example:pricing-service:2.3.0:stubs
                |
                v
checkout-service (consumer repo)
  CI: download stub 2.3.0 -> test PricingClient
~~~

In this case, **Pricing is the author** even though the contract source lives in a shared repo; **the artifact repository only stores published stubs** even though consumers fetch stubs from it. Do not call the Maven repository the "owner of contract requirements".

### 4.3. Required check gates

If the canonical contract source lives in a separate repo:

1. Pull requests modifying contracts must be reviewed for **API semantics** and consumer impact, not merely formatting lint.
2. The provider pipeline must pin a **specific contract version**, generate tests, and verify real endpoints with isolated fixtures.
3. Stub artifacts must be traceable to the **contract revision** and **provider build** that passed verification.
4. The consumer pipeline must use the **selected candidate/pinned stub version** and invoke the real client implementation. Green stub tests when the provider is unverified or version-mismatched constitute incomplete evidence.
5. Removing a field in use requires a migration plan across consumers, not just editing the Groovy DSL and publishing a new artifact.

**Conclusion from Example B:** moving DSL sources to a dedicated repository changes storage organization and review mechanics, but does not automatically change Pricing's design responsibility.

## 5. Distinguishing "source of truth", copies, and published artifacts

A system can simultaneously contain `OpenAPI.yaml`, Spring Cloud Contract `*.groovy` files, Pact JSON, WireMock stubs, and generated tests. Without assigning roles, teams end up with multiple conflicting "official contracts".

| Artifact | What is it? | Should it be edited manually? |
|---|---|---|
| Consumer test written in Java/Pact DSL | Source of consumer expectations; generates Pacts | **Yes**, via consumer PRs/tests |
| Generated Pact JSON | Snapshot of interactions at a consumer version | **Usually no**; edit source tests and regenerate/republish |
| Entry in Pact Broker | Published Pact and verification/branch/version metadata | Governed via publish workflows and APIs, not edited by hand like source files |
| Spring Cloud Contract Groovy/YAML DSL | Executable contract source under provider-managed model | **Yes**, in the designated source repo |
| OpenAPI | Overall API/schema description; can be canonical or generated | Depends on convention; keep one clear synchronization direction |
| Stubs artifact | Mock data and mappings packaged from contracts | **No**; regenerate from reviewed contracts |
| Generated provider tests | Tests generated from contracts to check provider builds | **No**; edit contract source or generator config |

The **source of truth** is where changes must originate, be reviewed, and be versioned. Multiple source types can serve different goals (OpenAPI for the overall interface, Pact for individual consumer expectations), but never let two artifacts assert contradictory commitments without precedence rules and consistency checks.

Dangerous example: Pricing edits OpenAPI to mark `priceMinor` as a string, while Spring Cloud Contract DSL still says number, Checkout's Pact still expects number, and stubs are built from the old DSL. Documentation, stubs, and implementation will drift apart. A pipeline check comparing schemas/contracts—or at least a review step reconciling overlapping commitments—is needed.

## 6. Versioning strategy and change traceability

Storing contracts in the right place is still insufficient if you cannot tell **which version matches which build and consumer**.

### 6.1. When using Pact Broker

Each publish requires consistent consumer/provider identities and an unambiguous **consumer version**, usually tied to a commit or build identifier; branches/tags are published according to Pact workflow conventions. Provider verification results must attach to the exact **provider version**. Deployed or released versions in each environment must be kept up to date so compatibility checks do not rely on stale data.

Example event sequence:

~~~text
Checkout commit C102 (branch feature/price-view)
  -> publish Pact Checkout C102 -> Pricing

Pricing commit P208
  -> verify Checkout C102's Pact: PASS
  -> publish result: Pricing P208 + Checkout C102

Deployment:
  -> select exact Pricing P208 version to evaluate deploy
  -> compare against consumers currently recorded in target environment
~~~

A PASS check between Pricing P207 and Checkout C100 **does not automatically prove** the P208/C102 pair is compatible. If the Broker lacks verification or deployment data, treat it as **missing evidence**, do not infer PASS.

### 6.2. When using Spring Cloud Contract and a stub repository

Record the chain explicitly:

~~~text
contract-repo commit K17
    -> pricing-service build P208
    -> provider contract tests: PASS
    -> stubs artifact pricing-service:2.3.0:stubs
    -> checkout consumer tests: PASS with 2.3.0
~~~

Store contract revisions and build provenance in build/release metadata to trace integration failures back to the source used. `/api/v1` in the URL is the interface version; `2.3.0` on the artifact is the software release version; **these two values can change independently**.

Never let consumers depend on `latest` or uncontrolled changing snapshots for release gates, because tests stop being reproducible once artifacts mutate.

## 7. Review rights and cross-team governance

Separating authorship from storage location has consequences for the **approval workflow**:

| Situation | Who proposes/edits content | Who needs to review | Sensible gate |
|---|---|---|---|
| Checkout adds a Pact expectation | Checkout | Checkout owner; Pricing collaborates if new behavior is introduced | Consumer test PASS, provider verifies on candidate build |
| Pricing edits canonical contract spec | Pricing | Pricing owner and impacted consumers | Provider verification + consumer compatibility check |
| Consumer opens PR into provider-managed contract repo | Checkout | Pricing owner, Checkout owner | Merge when expectation is agreed and matching implementation/test exists |
| Contract in shared repo changes a required field | Proposing team | Dependent teams and API owner | Breaking change analysis and migration plan |

Principles:

- **CODEOWNERS/branch protection** enforce repository review permissions, but **do not replace** defining who authors requirements and who signs off on compatibility.
- When a consumer proposes a new contract before the provider implements it, verification status may fail intentionally. Distinguish **negotiated pending changes** from **published contracts that must remain unbroken**.
- When a shared contract repo needs multiple reviewers, designate final owners per API/interaction. Avoid "anyone can approve", which leaves nobody accountable.
- Editors must state **what behavior changed**, **which consumers are affected**, and **which version introduces the change**.

A small Architecture Decision Record (ADR) is often enough to eliminate ambiguity:

~~~yaml
# Governance decision example, NOT Pact/SCC configuration.
interface: pricing-api
contract_author: pricing-team
source_repository: pricing-api-contracts
source_path: contracts/pricing/
required_reviewers:
  - pricing-team
  - affected-consumer-owners
provider_verification: pricing-service-ci
distribution: maven-stubs-artifact
version_reference: contract-tag-and-provider-build
breaking_change_process: expand-migrate-remove
~~~

This example describes a **provider-authored** model. For Checkout's Pacts, `contract_author` would be `checkout-team`, the source would be consumer tests, and distribution would be Pact Broker. There is no need to feed the ADR into testing tools as runtime config.

## 8. Designing CI/CD around responsibilities, not directories

The problem to solve is **who signals when a contract changes, who verifies which implementation, and who is permitted to decide deployment**.

### 8.1. Consumer-authored + Pact Broker model

~~~mermaid
flowchart TD
    A["Checkout PR: change client / Pact test"] --> B["Consumer Pact test"]
    B --> C["Publish Pact with consumer version"]
    C --> D["Pricing CI receives contracts to verify"]
    D --> E["Verify against Pricing build + fixtures"]
    E --> F["Publish verification result"]
    F --> G{"Sufficient compatibility data for target env?"}
    G -- "No" --> H["Block deploy, add verification or migrate"]
    G -- "Yes" --> I["Allow deploying candidate version"]
~~~

Do not simply tell Checkout CI to "call the Pricing API running in staging" to verify contracts: such tests depend on environment state and can test the wrong version. The Pact mock server lets Checkout establish expectations independently; Pricing verification ensures those expectations are met by the **specific build**.

### 8.2. Provider-authored + shared contract repo model

~~~mermaid
flowchart TD
    A["PR in shared contract repo"] --> B["Review API changes"]
    B --> C["Pin contract revision"]
    C --> D["Build Pricing + generated contract tests"]
    D --> E{"Provider verification passes?"}
    E -- "No" --> F["Fix code or contract proposal"]
    E -- "Yes" --> G["Publish versioned candidate stubs"]
    G --> H["Run Checkout/PricingClient tests with stub"]
    H --> I{"Consumer compatible?"}
    I -- "No" --> J["Adjust or plan migration"]
    I -- "Yes" --> K["Allow release, record provenance"]
~~~

When contracts live outside the provider repo, jobs must know **which revision** to build against accurately. When they live inside the provider repo, still ensure stubs come from a verified build and consumer tests use the exact version.

### 8.3. Minimum required gates

| Gate | Question proved | Expected evidence |
|---|---|---|
| Contract source review | Does new content have an owner and agreement? | PR/review, semantic changes, consumer impact |
| Producer/provider verification | Does the candidate provider code satisfy commitments? | Test results against provider revision, isolated data |
| Consumer compatibility | Does the current client handle candidate stubs/responses? | Consumer test results against exact candidate |
| Provenance | Do tests and artifacts share the same revision? | Commit, contract tag/version, artifact version |
| Deployment gate | Have related versions in target environment been cross-checked? | Pact Broker matrix or cross-repo verification data |

## 9. Breaking contract changes: who holds blocking power?

Pricing plans to rename `priceMinor` to `amount`. If only the controller and Pricing-owned canonical contract are changed, the existing Checkout consumer will fail to read prices. If only Checkout's Pact is edited before Pricing supports the new request/response, provider verification will fail.

A safe process regardless of where contracts are stored:

1. **Discover real dependencies:** Checkout uses `priceMinor`, and Reporting might also depend on it. Identify running consumer versions.
2. **Temporarily expand the contract:** Pricing returns both `priceMinor` and `amount`, or provides a new API version. Conditions and duration of parallel support must be documented.
3. **Update consumers:** Checkout updates its client for the new version and runs contract/stub tests; if using Pact, publish the new expectations and have Pricing verify.
4. **Check deployments:** PASS test data must match **actual consumer/provider versions** in the target environment.
5. **Contract after migration:** remove `priceMinor` only once old consumers stop depending on it; mark breaking changes/major API versions clearly per policy.

Authors **do not have an implicit right to force-deploy a breaking change**. Blocking power belongs at the gate holding compatibility evidence and operational owners, regardless of which team administers the repository.

## 10. Test data, environments, and security when moving storage locations

Contracts can contain paths, request bodies, response examples, provider states, and related metadata. Moving from a private repository to a Broker or shared artifact repository can unintentionally expose data.

- Use **dummy fixtures** such as `sku-42` and test prices; never put real tokens, customer info, or confidential production endpoints into Pacts/DSLs.
- Provider state `SKU sku-42 has a VND price` must create isolated data so each verification run yields identical results; reset data after tests or use test transactions/databases.
- Grant **publish/verify/read permissions** by role: consumer CI publishes consumer expectations, provider CI publishes provider verifications, consuming teams only read appropriate artifacts. Use CI secret stores for credentials.
- When other teams fetch stubs from a registry, allow access only to **version-identified artifacts**. Avoid using a single overwritten stub URL for all environments.
- Never leak internal logic or runtime data outside the interface into contracts just to make tests "easily pass". Contracts must protect real integration boundaries.

In particular, **provider mock configurations** can let tests pass even when production controllers/serializers are broken. Provider verification must traverse the real handling path at the appropriate level (HTTP, routing, serialization, validation) and isolate only out-of-scope dependencies.

## 11. Signs of confusing authorship with storage location

| Wrong statement or symptom | Problem | Accurate phrasing / action |
|---|---|---|
| "Pacts live in the Broker, so the Broker owns the contract" | A registry does not invent business expectations | Identify which consumer/test creates the Pact and which version was published |
| "Contract is in provider repo so it is provider-driven by default" | Consumers may actually propose and maintain the interactions | Check PR workflow, decision authority, and who defines expectations |
| "Everything is in a shared repo so all teams co-author" | Merge rights do not equal content accountability | Assign owners, reviewers, and conflict resolution steps |
| "Moving the contract file changes the strategy" | Ownership, verification, and CI triggers have not changed | Redesign responsibilities, publish flows, and deploy gates |
| "Having a new stub means the provider is definitely right" | Stubs may differ from real provider builds | Tie stubs to builds that passed provider verification |
| "Consumer test is green so Pricing can deploy" | Consumer talked to a mock, not the candidate provider build | Run provider verification and check matching versions |
| "One Pact PASS means all consumers PASS" | Different consumers/versions have different expectations | Verify relevant version pairs and environment states |
| "Contract is in a separate repo so pulling main anytime is fine" | Builds are irreproducible if contract sources shift | Pin commits/tags/versions and store provenance |

## 12. Applied exercise

Consider a system where **Checkout** calls **Pricing**, and **Admin** also calls Pricing for prices and discount rules. The Pricing team uses Spring Boot; Checkout uses Java/Spring; Admin deploys independently.

### Part A — Option analysis

Propose two options:

1. **Consumer-authored:** Checkout writes a Pact for `GET /api/v1/prices/sku-42`; Admin writes another Pact for the interactions it uses; Pacts are published to Broker; Pricing verifies them.
2. **Provider-authored:** Pricing writes Spring Cloud Contracts in a shared contract repo; both consumers fetch exact-version stubs from an artifact repository.

For each option, explicitly state **author**, **approvers**, **source repo**, **distribution location**, **verifier**, **version identity**, and **deploy gate**. Do not answer with just a directory name.

### Part B — Testing a change

Pricing wants to rename `priceMinor` to `amount`. Create a test proving old Checkout fails when `priceMinor` is gone; identify where this test lives under each option. Design dual-field support during migration, then describe the evidence needed to delete the old field.

### Part C — Locking provenance

Suppose provider build `P208` uses contract commit `K17` and produces stub `2.3.0`. Show which stub the consumer test uses, what metadata must be saved to reproduce results, and why moving DSL files into the `pricing-service` repo **does not change authorship** if Pricing still decides the content.

**Completion criteria:** both options fully describe the four decisions (authorship, approval, storage/distribution, verification), select exact versions for each gate, and explain how breaking integration changes are blocked.

## Summary

In contract testing, **who writes the content** and **where the contract lives** are two axes that must be decided independently. Consumers can write Pacts in their own repo while publishing to Pact Broker for provider verification; providers can write Spring Cloud Contract DSL in a shared repo and distribute stubs via a Maven repository. Storage choices affect review workflows, permissions, traceability, and CI triggers; authorship choices affect expectation sources and interface maintenance accountability. A sound process makes both explicit, verifies against real builds, uses isolated data, and cross-checks exact versions before deployment.

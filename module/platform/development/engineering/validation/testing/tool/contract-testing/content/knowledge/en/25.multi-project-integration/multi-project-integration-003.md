# Sharing Configuration While Keeping Each Consumer and Provider Identity Separate

## 1. Goal and context

A single Java/Spring repository can contain multiple independent applications: `checkout-service`, `warehouse-ui`, `inventory-service`, `billing-service`, and shared libraries. These projects often share a JDK, Maven or Gradle, a Pact Broker, CI rules, timeouts, and reporting conventions. However, each application may act as a consumer, a provider, or both across different integrations.

Copying contract testing configuration into every module causes drift: one module uses a new Broker URL while another uses an old token; one publishes branch metadata while another omits it; one runs the verifier with a different timeout. Sharing configuration reduces duplication and establishes a consistent workflow.

Risk arises when shared configuration accidentally shares **integration identity** as well. For example, every module publishes pacts under `consumer-app`, or every provider verifier identifies itself as `provider-service`. The Pact Broker can then no longer tell which application created the contract, which application provides the API, and which version was deployed. As a result, pacts get grouped together mistakenly, verifications attach to the wrong participant, or `can-i-deploy` makes decisions based on data from the wrong application.

The principle of this lesson is: **share the mechanism, keep each deployable application's identity separate**. Shared configuration can manage dependency versions, Broker endpoints, authentication mechanisms, logging, retries, timeouts, reporting, and CI workflows. Each consumer and provider must still declare its own participant name, version, branch, pact output, provider states, and environment lifecycle.

This lesson belongs to the **Multi-Project Integration** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. The module practices contract testing in Java/Spring using Pact, Pact Broker, and Spring Cloud Contract, from consumer interactions to provider verification, stub generation, data isolation, version management, and CI/CD integration. This lesson focuses on organizing shared configuration in a multi-project repository without losing consumer/provider identity.

After this lesson, you will be able to:

1. Distinguish shared configuration from pacticipant identity.
2. Identify which application boundaries require distinct consumer/provider identities.
3. Structure Maven multi-module or Gradle multi-project builds to reuse configuration.
4. Use helpers and convention plugins while still declaring explicit consumers/providers per project.
5. Publish pacts and provider verifications with the right participant name, version, and branch.
6. Avoid sharing output directories, version metadata, or provider states across applications.
7. Integrate Pact Broker and Spring Cloud Contract into CI/CD for multiple independent projects.

## 2. What are consumer and provider identities?

In Pact, a **pacticipant** is an application participating in a contract. That application may act as a consumer in one pact and a provider in another. The pacticipant name must stably identify the same application across builds and releases.

~~~text
checkout-service  ---- consumes ----> inventory-service
warehouse-ui      ---- consumes ----> inventory-service
mobile-backend    ---- consumes ----> inventory-service
inventory-service ---- consumes ----> pricing-service
~~~

| Application | Role in integration | Pacticipant name |
| --- | --- | --- |
| checkout-service | Consumer of inventory | checkout-service |
| warehouse-ui | Consumer of inventory | warehouse-ui |
| mobile-backend | Consumer of inventory | mobile-backend |
| inventory-service | Provider to three consumers; consumer of pricing | inventory-service |
| pricing-service | Provider to inventory | pricing-service |

`inventory-service` must keep the same pacticipant name in both roles. Do not name it `inventory-provider` in one pact and `inventory-consumer` in another if they are genuinely the same deployable application. Role is defined by position in each pact; identity is the application itself.

### Module names are not always pacticipant names

~~~text
platform/
  contract-test-support/
  checkout-service/
  warehouse-ui/
  inventory-service/
~~~

`contract-test-support` is a shared library, not an application communicating with a provider. It does not need a pacticipant name merely because it contains helper classes. Conversely, if `checkout-service` and `warehouse-ui` are deployed independently, each needs its own identity even if both use the shared library.

**The decisive boundary is the unit with an independent deployment and versioning lifecycle**, not directory count, Maven modules, or Gradle subprojects.

## 3. Why not use one shared consumer/provider name?

Suppose both `checkout-service` and `warehouse-ui` use:

~~~java
@Pact(consumer = "consumer-app", provider = "inventory-service")
~~~

The Broker sees pacts created under the same consumer name. When two projects publish pacts with unmanaged version/branch metadata, they mix into the history of one imaginary application. That destroys answers to questions such as:

- Which consumer requires the `legacyStockLabel` field?
- Which consumer version was released/deployed?
- Can we stop supporting `warehouse-ui`'s old contract?
- Which verification proves `checkout-service` is compatible?
- Which application version is `can-i-deploy` checking?

If all provider modules declare `provider = provider-service`, the Broker can attach verification results to one participant even though actual APIs come from different services. One provider passing does not prove another provider passes.

| Misconfiguration | Consequence |
| --- | --- |
| Multiple consumers share one name | Pacts from separate apps merge under one participant. |
| Multiple providers share one name | Verification results attach to the wrong provider identity. |
| Every module shares version alias `latest` | Impossible to trace which build produced a pact or verification. |
| Every module publishes to the same directory | Artifacts can overwrite one another or publish the wrong pacts. |
| Shared helper sets a default name | New modules may silently publish under another app's identity. |
| CI passes one consumer version for the whole matrix | Version metadata does not reflect each participant's own build. |

## 4. Defining participant boundaries in a multi-project repository

Before creating shared configuration, map out your deployable applications:

| Project/module | Independently deployed? | API/event consumer? | API/event provider? | Pacticipant |
| --- | --- | --- | --- | --- |
| contract-test-support | No, internal library | Not directly | Not directly | Not needed |
| checkout-service | Yes | Yes | Possibly | checkout-service |
| warehouse-ui backend | Yes | Yes | Possibly | warehouse-ui |
| inventory-service | Yes | Yes | Yes | inventory-service |
| shared-domain-model | No, library | Not directly | Not directly | Not needed |

One project can consume multiple providers. For example, `checkout-service` calls inventory and pricing; in both pacts the consumer remains `checkout-service`, while the provider changes per integration.

One project can also be both consumer and provider:

~~~text
checkout-service
  consumer -> inventory-service
  provider -> mobile-checkout-api
~~~

This remains one application if both roles belong to the same deployable unit and version lifecycle. Split participants only when there are genuinely two applications with independent lifecycles.

## 5. Splitting configuration into three layers

### Layer 1 — shared platform configuration

- JDK, Maven/Gradle, and plugin versions.
- Pact JVM dependencies or plugin versions.
- Pact Broker URL and authentication mechanism.
- Logging, report format, timeout, and retry policies.
- How branch and commit are extracted from CI.
- Rules for running contract tests and storing artifacts.

### Layer 2 — application-specific configuration

- Consumer/provider participant name.
- Application version/build identifier.
- Provider base URL or test target.
- Pact output directory.
- Provider state handlers and fixture namespaces.
- Contract source directory or stub artifact coordinates.
- Test groups and tags to execute.

### Layer 3 — per-run / environment configuration

- Current branch.
- Commit SHA or build number.
- Target environment such as staging/production.
- Broker token supplied by CI secret store.
- Dynamic URLs from Testcontainers or service deployments.
- Pipeline feature flags.

~~~text
Shared build conventions
       |
       +---- Broker, dependencies, reports, test defaults
       |
       +---- checkout-service
       |       +-- identity: checkout-service
       |       +-- version: dedicated commit/build
       |       +-- consumer contracts
       |
       +---- warehouse-ui
       |       +-- identity: warehouse-ui
       |       +-- version: dedicated commit/build
       |       +-- consumer contracts
       |
       +---- inventory-service
               +-- identity: inventory-service
               +-- version: dedicated commit/build
               +-- provider verification
~~~

**The platform layer is inherited; the identity layer must be explicitly declared in the project owning the application.** The runtime layer is supplied by the pipeline for the specific project being built.

## 6. Managing separate participant identities and versions

Each participant needs a stable name, an immutable version traceable to source/build, branch metadata matching the built branch, and artifact outputs isolated from other projects.

~~~text
checkout-service:
  pacticipant = checkout-service
  version     = 4.8.1+commit.a13f9c2
  branch      = main

warehouse-ui:
  pacticipant = warehouse-ui
  version     = 2.6.0+commit.5b9d031
  branch      = release/2.6

inventory-service:
  pacticipant = inventory-service
  version     = 7.3.0+commit.1d80f4a
  branch      = main
~~~

Version strings do not need the same format across projects, but they must be immutable within a participant. Using a commit SHA or unique build ID is a solid choice for CI. Never reuse a version string for different code because the Broker must distinguish verification evidence per build.

If a monorepo shares a commit SHA across multiple applications, the same SHA may appear under different pacticipants since identities are separate. Even so, CI should publish versions only for the right participants and never assume building one module means every module in the repository was built or released.

## 7. Maven multi-module: using a parent POM for shared parts

~~~text
platform-contracts/
  pom.xml
  contract-test-support/
    pom.xml
  checkout-service/
    pom.xml
  warehouse-ui/
    pom.xml
  inventory-service/
    pom.xml
~~~

A parent POM can manage plugin versions and common defaults:

~~~xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <surefire.version>3.5.4</surefire.version>
    <failsafe.version>3.5.4</failsafe.version>
    <pact.version>4.6.17</pact.version>
</properties>

<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>${surefire.version}</version>
                <configuration>
                    <useModulePath>false</useModulePath>
                    <systemPropertyVariables>
                        <spring.profiles.active>contract-test</spring.profiles.active>
                    </systemPropertyVariables>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>${failsafe.version}</version>
                <configuration>
                    <systemPropertyVariables>
                        <spring.profiles.active>contract-test</spring.profiles.active>
                    </systemPropertyVariables>
                </configuration>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

The parent snippet illustrates version management and test defaults. Modules activate only the plugins they actually need. Shared configuration must not assign a single literal `pacticipant` name to all child modules.

### Declaring identity in each module

In `checkout-service/pom.xml`:

~~~xml
<properties>
    <pact.participant.name>checkout-service</pact.participant.name>
    <pact.output.dir>${project.build.directory}/pacts</pact.output.dir>
</properties>
~~~

In `warehouse-ui/pom.xml`:

~~~xml
<properties>
    <pact.participant.name>warehouse-ui</pact.participant.name>
    <pact.output.dir>${project.build.directory}/pacts</pact.output.dir>
</properties>
~~~

Each module has its own `target` directory so pact outputs never overwrite each other. When publishing, the pipeline uses the current module's identity. Never write outputs from all modules into a single `target/pacts` directory at the repository root if jobs can run in parallel or write identical filenames.

## 8. Maven: reusing test support without sharing identity

A `contract-test-support` module can hold JSON fixtures/builders, functions to construct request/response bodies, test utilities for `Clock` and test databases, Broker connectivity helpers, and base classes free of hardcoded participant names.

Example JSON body helper:

~~~java
public final class PactBodyExamples {
    private PactBodyExamples() {}

    public static PactDslJsonBody stockResponse() {
        return new PactDslJsonBody()
            .stringValue("sku", "SKU-123")
            .integerType("available", 7);
    }
}
~~~

Each consumer test declares its own identity:

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact checkoutStockPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 is in stock")
        .uponReceiving("Checkout queries stock")
        .path("/api/stocks/SKU-123")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(PactBodyExamples.stockResponse())
        .toPact();
}
~~~

Another consumer can reuse the body helper while still declaring its own name:

~~~java
@Pact(consumer = "warehouse-ui", provider = "inventory-service")
RequestResponsePact warehouseStockPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 is in stock")
        .uponReceiving("Warehouse UI displays stock")
        .path("/api/stocks/SKU-123")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(PactBodyExamples.stockResponse())
        .toPact();
}
~~~

Both interactions currently share a body shape, yet they belong to two different consumers. When `warehouse-ui` needs `warehouseName`, only `warehouse-ui`'s pact must change. Shared helpers should not force identical needs onto all consumers.

## 9. Gradle multi-project: shared convention plugins

~~~text
platform/
  settings.gradle.kts
  build-logic/
    convention/
  contract-test-support/
  checkout-service/
  warehouse-ui/
  inventory-service/
~~~

A Gradle convention plugin works well for standardizing JUnit Platform, test logging/reporting, dependency constraints, Broker URL mapping, common test tags, and JVM defaults. It should not assign the same consumer/provider name to all subprojects.

Kotlin DSL convention plugin example (shared part):

~~~kotlin
class ContractTestConventionPlugin : Plugin<Project> {
    override fun apply(project: Project) {
        project.tasks.withType<Test>().configureEach {
            useJUnitPlatform()
            systemProperty(
                "spring.profiles.active",
                "contract-test"
            )
            systemProperty(
                "contract.broker.url",
                project.providers.gradleProperty("contractBrokerUrl")
                    .orElse("https://pact-broker.example.test")
                    .get()
            )
        }
    }
}
~~~

The convention plugin above configures only the test environment. Participant identity is provided separately in each subproject or by that subproject's pipeline.

In `checkout-service/build.gradle.kts`:

~~~kotlin
extra["pactParticipantName"] = "checkout-service"
~~~

In `warehouse-ui/build.gradle.kts`:

~~~kotlin
extra["pactParticipantName"] = "warehouse-ui"
~~~

When writing a publish task, read the current project's property and fail if missing. Never provide a generic fallback such as `consumer-app`, because that lets new projects accidentally publish under the wrong name while appearing green.

A safer approach requires the property via a Gradle project property:

~~~kotlin
val pactParticipantName =
    providers.gradleProperty("pactParticipantName")
        .orElse(providers.provider {
            error("Missing pactParticipantName for this project")
        })
~~~

In real build logic, avoid evaluating the provider eagerly if the task does not yet need the value. You can validate when configuring the publish task or inside the task action per Gradle conventions. The core idea is that **a missing identity must stop the pipeline clearly** rather than defaulting to a shared fallback name.

## 10. Separating consumer test tasks and provider verification tasks

One project can have both consumer tests and provider verification. Do not lump both duties into a single task sharing one identity.

~~~text
checkout-service
  consumerContractTest
    -> creates pact checkout-service -> inventory-service
    -> publishes under checkout-service version

inventory-service
  providerContractTest
    -> verifies pacts of checkout-service, warehouse-ui, mobile-backend
    -> publishes verification under inventory-service version
~~~

The consumer task generates pacts from consumer code and must attach the consumer version. The provider task runs the provider implementation and must attach the provider version. They may share the Broker URL and token mechanism, but never the participant name or version.

| Attribute | Consumer publish | Provider verification |
| --- | --- | --- |
| Participant | Current consumer | Current provider |
| Version | Consumer build version | Provider build version |
| Branch | Consumer branch | Provider branch |
| Artifact input | Newly generated pact | Pacts selected from Broker |
| Test target | Consumer client/adapter | Provider application |
| Output | Pact artifact | Verification result |

## 11. Using the same provider for multiple consumers

~~~text
checkout-service  --\
warehouse-ui       ---+--> inventory-service
mobile-backend    --/
~~~

Each consumer publishes a pact with provider name `inventory-service`. `inventory-service`'s provider verifier downloads matching pacts according to consumer version selectors and verifies them against the same implementation.

This **does not mean** consumers share a name or version. Each consumer has its own release schedule, branch, and support window. The inventory provider can deploy version `7.3.0` once verification passes across all consumer versions that must be supported.

| Consumer | Consumer version | Pact to protect |
| --- | --- | --- |
| checkout-service | 4.8.1 | GET stock, POST reservation |
| warehouse-ui | 2.6.0 | GET stock, warehouse label |
| mobile-backend | 5.1.2 | GET stock, availability status |

If the provider removes the `warehouseName` field, only `warehouse-ui`'s pact detects it if that is the only consumer using the field. If all consumers are lumped under one name, the team struggles to tell who still depends on what.

## 12. One application can be both consumer and provider

~~~text
mobile-api -> checkout-service -> inventory-service
                              \-> pricing-service
~~~

`checkout-service` consumes inventory and pricing while providing an API to `mobile-api`. It keeps a single identity `checkout-service`:

- In its pact with inventory, `checkout-service` is the consumer.
- In its pact with pricing, `checkout-service` is the consumer.
- In its pact with `mobile-api`, `checkout-service` is the provider.

Do not invent `checkout-consumer` and `checkout-provider` just to distinguish roles if both belong to the same deployable application and version lifecycle. What matters is setting provider/consumer names in the right direction in each pact while keeping participant identity stable.

## 13. Versions and branches must not be taken from another module

A monorepo often has one commit modifying multiple modules. Not every module needs a new version released in the same build.

~~~text
commit 5b9d031:
  checkout-service changed
  inventory-service unchanged
  warehouse-ui unchanged
~~~

The pipeline can build/test `checkout-service` and publish pact version `5b9d031` for participant `checkout-service`. Do not automatically publish a new version for `inventory-service` just because the repository commit SHA changed if provider code/build artifacts did not change and your versioning workflow does not require it.

If an organization uses the commit SHA as the version for all modules, that remains valid provided each participant uses only the SHA matching the code that was built. Still, CI must know which modules were actually built and which artifacts were published.

Branch metadata must also match the branch being built. If the pipeline runs a matrix, each matrix entry should carry:

~~~text
project_path
pacticipant_name
version
branch
artifact_directory
test_role
~~~

Do not use a single shared `CONSUMER_NAME` variable across the whole matrix. Every entry must specify the identity of its specific application.

## 14. Publishing pacts with the right consumer identity

Example publishing from `checkout-service`'s pact directory:

~~~bash
pact-broker publish checkout-service/target/pacts \
  --consumer-app-version "$CHECKOUT_VERSION" \
  --branch "$CHECKOUT_BRANCH" \
  --broker-base-url "$PACT_BROKER_URL"
~~~

For `warehouse-ui`:

~~~bash
pact-broker publish warehouse-ui/target/pacts \
  --consumer-app-version "$WAREHOUSE_VERSION" \
  --branch "$WAREHOUSE_BRANCH" \
  --broker-base-url "$PACT_BROKER_URL"
~~~

Tokens are supplied via the secure authentication mechanism of the CLI/CI version in use; never write literal tokens into scripts or logs. The examples above illustrate two independent publications, not one publication from a shared directory.

Before publishing, verify:

- The output directory holds pacts for the right consumer.
- Consumer/provider names inside the pact match the real applications.
- The version is an immutable consumer build version.
- Branch metadata reflects the actual branch.
- No stale pacts remain in the output directory from a previous build.

## 15. Provider verification preserves the right provider identity

`inventory-service`'s provider verification can fetch multiple consumer pacts, yet results must be published under `inventory-service`'s provider version.

~~~text
Provider verifier:
  provider = inventory-service
  provider version = 7.3.0+commit.1d80f4a
  provider branch = main
  consumers selected:
    checkout-service
    warehouse-ui
    mobile-backend
~~~

The provider name in the verifier must match the pact provider name published by consumers. If a module renames its verifier to `inventory-provider` while pacts declare `inventory-service`, the Broker cannot link the relationship properly.

The provider version must identify the actual implementation under verification. Never use a generic value such as `local`, `latest`, or `provider-build` across provider projects. When a provider has multiple builds, verification results must trace back to the corresponding build.

## 16. Consumer version selectors still apply per consumer

Provider verification can select:

- Each consumer's `mainBranch`.
- `deployedOrReleased` consumer versions recorded by the Broker.
- `matchingBranch` when two teams coordinate across branches.
- Specific branches/tags per release workflow.

Selectors are evaluated against each respective pacticipant. Therefore, keeping consumer names distinct lets the Broker tell which versions belong to `checkout-service` and which belong to `warehouse-ui`.

~~~text
inventory provider verification:
  checkout-service:
    mainBranch + deployedOrReleased
  warehouse-ui:
    mainBranch + deployedOrReleased
  mobile-backend:
    deployedOrReleased
~~~

This expresses policy conceptually; concrete selector configuration depends on the Pact JVM/plugin API version used by your project. Do not assume a selector for one consumer automatically protects all other consumers.

## 17. Spring Cloud Contract: share the plugin while keeping contract sources separate

When a multi-project repository uses Spring Cloud Contract (SCC), a parent POM or Gradle convention plugin can manage the SCC plugin version, JDK/Java compatibility, test framework and base test dependencies, Stub Runner defaults, naming conventions, and report settings.

Each provider project still keeps its own contract sources and generated artifacts:

~~~text
inventory-service/
  src/test/resources/contracts/
  src/test/java/.../InventoryBase.java

pricing-service/
  src/test/resources/contracts/
  src/test/java/.../PricingBase.java
~~~

Inventory contracts describe the inventory API; pricing contracts describe the pricing API. Do not combine both into a single shared contract directory if they belong to different providers without clear ownership processes.

### Generated stub artifacts must have separate coordinates

~~~text
com.example:inventory-service-stubs:7.3.0
com.example:pricing-service-stubs:5.2.1
~~~

A consumer uses the exact stub artifact of the provider under test. Do not release both under a shared `service-stubs` artifactId when version lifecycles and contents are independent; doing so easily causes consumers to pull the wrong stub.

Base classes can share MockMvc configuration, JSON comparison, test data, or Spring setup. However, provider-specific setup, base URLs, states, contract directories, and stub artifacts must belong to their respective projects. When SCC uses `baseClassForTests`, each provider must map to its own base class; do not let a shared base class accidentally point to another service's endpoints or states.

## 18. Sharing fixture libraries within limits

A shared fixture library can hold safe, stable test values; builders for genuinely shared domain data types; a fixed `Clock`; JSON helpers; Testcontainers setups; and database reset functions.

However, avoid:

- One provider state handler shared across all providers.
- One shared ID set causing database/schema collisions.
- One shared DTO across APIs with differing semantics.
- A pacticipant name hardcoded in a helper.
- A default provider URL applied to all services.

Example helper accepting explicit state scope:

~~~java
public final class StockFixtures {
    private final StockRepository repository;

    public StockFixtures(StockRepository repository) {
        this.repository = repository;
    }

    public void replaceStock(
            String sku,
            String warehouseId,
            int quantity) {
        repository.deleteBySkuAndWarehouseId(sku, warehouseId);
        repository.save(new StockEntity(
            sku, warehouseId, quantity
        ));
    }
}
~~~

The inventory provider can use this helper. The pricing provider should not use `StockFixtures` just because both services need a fixture library; share abstractions only when semantics are genuinely shared.

## 19. Isolating provider states and data across projects

~~~text
checkout pact verification ----\
warehouse pact verification -----+--> inventory-service test environment
mobile pact verification -------/
~~~

If each verifier resets the same database or uses the same IDs, they can corrupt one another's state. Options include:

1. Dedicated database/schema per verifier.
2. Namespacing fixtures by test run and consumer interaction.
3. Dedicated containers per job.
4. Sequential execution if the test environment does not support isolation.

Shared data does not mean shared mutable state. Provider states must be reproducible and affect only the scope owned by the running verifier.

## 20. CI matrix for multiple consumer/provider projects

~~~yaml
strategy:
  matrix:
    include:
      - project: checkout-service
        pacticipant: checkout-service
        role: consumer
      - project: warehouse-ui
        pacticipant: warehouse-ui
        role: consumer
      - project: inventory-service
        pacticipant: inventory-service
        role: provider
~~~

This is illustrative data for a CI matrix; exact job syntax depends on your CI platform. Each entry selects tasks and artifact directories appropriate to its role. A shared pipeline can install the JDK, restore caches, inject Broker URL/tokens, and upload reports. Still, publish/verify steps must use the current entry's identity and version.

### Consumer pipeline

~~~text
checkout-service job
  -> run consumer contract tests
  -> generate target/pacts
  -> publish as checkout-service + checkout version

warehouse-ui job
  -> run consumer contract tests
  -> generate target/pacts
  -> publish as warehouse-ui + warehouse version
~~~

### Provider pipeline

~~~text
inventory-service job
  -> run provider verification
  -> select pacts for required consumers
  -> publish verification as inventory-service + inventory version
  -> can-i-deploy inventory version to target environment
~~~

A shared pipeline orchestrates jobs without replacing identity. If the pipeline runs a matrix, never share a single writable output directory across all entries.

## 21. `can-i-deploy` must target the right participant and environment

Before deploying `checkout-service`:

~~~bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version "$CHECKOUT_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL"
~~~

Before deploying `inventory-service`:

~~~bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version "$INVENTORY_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL"
~~~

Do not hardcode an `APP_NAME` variable in a reusable workflow and call `can-i-deploy` for every module under it. Each job must pass the participant and version of the exact application being deployed.

`can-i-deploy` checks compatibility evidence already published to the Broker for the target version/environment. It does not replace running consumer tests or provider verification, and it does not automatically detect which modules changed in a monorepo.

## 22. Common shared-configuration mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Pacts from two consumers appear under one name | Consumer name hardcoded in shared test helper | Declare consumer identity in each project/test class. |
| Provider verification finds no pacts | Provider name differs from name in consumer pact | Align provider name with the deployable application. |
| One provider passes and another service gets marked passed | Multiple providers share an identity | Separate provider participant names and versions. |
| Pact outputs missing or mixed up | Shared output directory | Use per-project build directories and clean before publish. |
| CI publishes wrong version | Single shared version variable for the whole matrix | Generate versions per participant/build entry. |
| Old consumers ignored | Incomplete selector policy or lifecycle data | Check deployed/released versions for each consumer. |
| SCC pulls the wrong stub | Multiple providers share artifact coordinates | Use distinct `artifactId`/versions per provider. |
| Provider state flakes | Shared database/fixture collision | Separate schemas/containers or namespace state. |
| New module publishes under default name | Convention plugin fallback identity | Fail fast if a project omits participant name. |
| Shared base class points to wrong service | Provider-specific URL/state placed in shared layer | Move endpoint and state config to the provider-owning project. |
| Wrong branch metadata | Pipeline uses repository root or another job's branch | Pass the branch of the current build. |
| Module skips contract tests yet still publishes | CI matrix uses generic task ignoring role | Separate consumer publish and provider verify tasks. |

## 23. Multi-project configuration design checklist

- [ ] Deployable application boundaries are defined.
- [ ] Every independent application has a stable pacticipant name.
- [ ] Internal libraries are not assigned participant identities merely for being modules.
- [ ] An application acting as both consumer and provider maintains one unified identity.
- [ ] Consumer and provider names in pacts match real applications.
- [ ] Dependency versions, JDK, and test defaults are managed centrally.
- [ ] Broker URL and auth mechanism are shared per environment.
- [ ] Broker tokens come from the CI secret store.
- [ ] Participant names have no generic fallback that causes accidental publishing.
- [ ] Version and branch metadata belong to the right project/build.
- [ ] Pact output directories are isolated across modules.
- [ ] Consumer test tasks and provider verification tasks have separate responsibilities.
- [ ] Provider verifiers select pacts for every consumer requiring support.
- [ ] Provider states and test databases are isolated across jobs.
- [ ] Shared fixtures contain no hardcoded participant names or wrong default endpoints.
- [ ] SCC contract directories and base test classes belong to the right provider.
- [ ] Stub artifact coordinates distinguish each provider.
- [ ] CI matrix passes project, role, identity, and version per entry.
- [ ] `can-i-deploy` uses the right application's participant, version, and environment.
- [ ] Nothing is published or deployed solely because another monorepo module built.
- [ ] Logs contain no Broker tokens or credentials.

## 24. Scenario exercise

A monorepo contains three independently deployed applications:

| Project | Role |
| --- | --- |
| `checkout-service` | Consumer of `inventory-service` |
| `warehouse-ui` | Consumer of `inventory-service` |
| `inventory-service` | Provider to both |

The team creates a convention plugin so all projects share the same Pact JVM version, Broker URL, and test logging. However, the plugin also sets:

~~~text
PACTICIPANT_NAME=consumer-app
PACT_OUTPUT_DIR=build/pacts
PACT_VERSION=latest
~~~

After a pipeline run, the Broker shows only one consumer participant `consumer-app`; checkout and warehouse pacts can no longer be told apart. Provider verification also reports missing pacts for `warehouse-ui`.

### Task A — classify configuration

- Pact JVM version, Broker URL, and test logging: can be shared.
- Participant name: must be separate (`checkout-service` and `warehouse-ui`).
- Pact output directory: must sit inside each project's own build directory.
- Pact version: must be an immutable version per participant/build, never `latest`.

### Task B — fix identities

~~~text
checkout-service:
  consumer = checkout-service
  provider = inventory-service

warehouse-ui:
  consumer = warehouse-ui
  provider = inventory-service

inventory-service:
  provider verification identity = inventory-service
~~~

### Task C — fix CI

Create two consumer jobs to publish pacts with separate versions/branches. `inventory-service`'s provider job fetches pacts from both consumers according to selector policy, verifies its implementation, and publishes results under the `inventory-service` version.

### Task D — deployment gate

When deploying `inventory-service`, run `can-i-deploy` with participant `inventory-service`, the build version being deployed, and environment `production`. Never run the gate under a consumer name or a shared module name.

### Self-check questions

1. Does a shared test support library need a pacticipant name?
2. Can two independent consumers use the same provider name?
3. Does an application that is both consumer and provider need two separate identities?
4. Why should a shared convention plugin not set a participant name automatically?
5. If two modules publish into the same output directory, what risk arises?

**Answers:** (1) No, if it is only a support library that does not communicate independently. (2) Yes, if both call the same deployable provider. (3) No, if it is still the same deployable application; roles vary per pact. (4) Because identity depends on the specific application, not a shared convention. (5) Pacts can overwrite one another or get mixed before publishing.

## 25. Summary

**Shared configuration lets multiple projects run contract tests to a single standard; separate identity lets the Pact Broker accurately track which applications consume and provide APIs.** Identity boundaries follow deployable applications and version lifecycles, not directory counts or build modules.

~~~text
Shared conventions
  - JDK / build plugins / Pact dependencies
  - Broker URL / authentication mechanism
  - test logging / reports / timeouts
  - common CI workflow

Each deployable project
  - explicit pacticipant name
  - own version and branch
  - own pact output / contract source
  - own provider states and fixtures
  - own deploy/release lifecycle
~~~

Three principles to remember:

1. **Share mechanics, never share participant identity.** Every independently deployed application needs a traceable name and version.
2. **Reuse helpers while letting consumers/providers declare their own needs.** A shared library must not impose the same interactions, endpoints, or states on every service.
3. **Keep CI/CD scoped to the project being built/deployed.** Pact publishing, provider verification, and `can-i-deploy` must use the right participant, version, branch, and environment.

Organizing multi-project builds this way allows a team to maintain consistent Java/Spring settings, reduce duplication in Maven/Gradle, and still know precisely which consumer requested a contract, which provider verified it, which versions are supported, and which applications are eligible for deployment.

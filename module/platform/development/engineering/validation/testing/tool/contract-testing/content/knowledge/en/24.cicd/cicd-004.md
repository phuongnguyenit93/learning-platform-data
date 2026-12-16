# Separating Contract Tests in the Maven Lifecycle on Demand

## Lesson Objectives

In a Java/Spring project using **Pact, Pact Broker, and Spring Cloud Contract**, contract tests have different purposes and costs. Consumer contract tests typically run fast and need immediate feedback when the client changes. Provider verification may need to boot Spring Boot, test databases, provider states, and mocked dependencies; it belongs in a controlled integration test step. Publishing Pacts, checking deployability, and recording deployments belong to separate CI/CD steps.

If all tests are placed into one default group, developers might have to run the entire heavy provider verification suite for every UI change. Conversely, a release pipeline might skip provider verification because it only runs `mvn test`.

This lesson shows how to **separate contract tests on demand within the Maven lifecycle**. After this lesson, you will be able to:

- Distinguish consumer contract tests, provider verification, generated contract tests, and publish/deploy steps.
- Understand the roles of Maven phases `test`, `integration-test`, `verify`, and `deploy`.
- Use Maven Surefire for fast tests and Maven Failsafe for integration/provider verification.
- Organize Maven profiles to run consumer contracts or provider contracts on demand.
- Select tests by class name, property, profile, or CI job without skipping mandatory checks.
- Connect Pact JVM and Spring Cloud Contract with the Maven lifecycle.
- Design local commands and CI pipelines for pull requests, provider builds, and releases.
- Avoid pitfalls such as running Failsafe in an insufficient phase, publishing Pacts before tests pass, or confusing Maven `deploy` with application deployment.

## 1. Why separate contract tests?

Suppose a system has two applications:

- **Checkout** is the consumer calling the pricing API of **Pricing**.
- **Pricing** is the Spring Boot provider returning pricing and product availability information.
- **Pact Broker** stores Pacts published by Checkout and verification results from Pricing.
- **Maven** manages builds, tests, packaging, and verification steps for each project.

| Test type | Where it runs | Main work | Typical cost |
| --- | --- | --- | --- |
| Consumer contract test | Checkout project | Runs client against mock Pact server, generates Pact file | Low to medium |
| Provider verification | Pricing project | Starts provider, prepares state, calls real endpoints and matches Pact | Medium to high |
| Generated contract test | Per Spring Cloud Contract config | Runs tests generated from contracts | Depends on contract count and infrastructure |
| Contract publication | CI step after consumer tests | Publishes generated Pact to Broker | Network/API call |
| Compatibility gate | CI before deploy | Checks matrix via `can-i-deploy` | Network/API call |
| Deployment record | CI after successful deploy | Records the version actually deployed | Network/API call |

If Checkout only changes how prices are displayed, running full provider verification on Pricing may be unnecessary. However, when Pricing changes its response, provider verification against relevant consumer Pacts is vital integration evidence.

Separating tests gives developers fast feedback, keeps CI running all mandatory checks, avoids unnecessary repeats of heavy infrastructure tests, and publishes results with accurate versions.

**Separating tests does not mean weakening quality gates.** Every test type must have a mandatory place to run; the release pipeline must never accidentally omit provider verification or compatibility gates.

## 2. Maven lifecycle: which phase runs what?

When invoking a Maven phase, Maven executes all preceding phases in the same lifecycle in order. A subset of test-related phases:

~~~text
validate
  -> compile
  -> test-compile
  -> test
  -> package
  -> pre-integration-test
  -> integration-test
  -> post-integration-test
  -> verify
  -> install
  -> deploy
~~~

- `test` is the common phase for running unit tests and consumer contract tests via Maven Surefire.
- `integration-test` typically runs integration tests via Maven Failsafe.
- `verify` checks integration test outcomes and additional verification conditions.
- `install` installs the artifact into the local Maven repository.
- Maven's `deploy` publishes the artifact to a remote Maven repository.

### 2.1. `mvn test` does not run provider integration tests

~~~bash
mvn test
~~~

This command runs the lifecycle up to the `test` phase. It does not proceed to `integration-test` or `verify`. Therefore, if provider verification is configured with Failsafe in `integration-test`/`verify`, `mvn test` does not run provider verification. This is intentional to keep the inner test loop fast.

### 2.2. Why use Failsafe?

Maven Surefire normally runs unit tests in the `test` phase. Maven Failsafe has two main goals:

- `failsafe:integration-test` runs tests in the `integration-test` phase.
- `failsafe:verify` checks results and fails the build if integration tests failed.

Failsafe records failures during `integration-test` and reports the final failure in `verify`, giving post-integration-test setup/teardown steps a chance to run.

Standard practice is to invoke:

~~~bash
mvn verify
~~~

**Do not invoke only `mvn integration-test` and assume Failsafe completed.** That command may run tests without executing `failsafe:verify` to check final results.

### 2.3. Maven `deploy` is not application deployment

Distinguish:

- `mvn deploy`: pushes Maven artifacts (JAR, POM, etc.) to a repository.
- Application deployment: deploys a container/image or package to staging/production.

The Maven `deploy` phase runs after `verify` and may publish artifacts. It **does not prove** the application is running in production and does not replace Pact Broker's `record-deployment`.

## 3. Naming tests so Maven picks the right group

Example structure:

~~~text
src/test/java/
  com/example/checkout/
    PriceClientTest.java
    CheckoutConsumerPactTest.java

src/test/java/
  com/example/pricing/
    PricingServiceTest.java
    PricingProviderPactIT.java
    PricingRepositoryIT.java
~~~

A common convention:

- Fast tests end with `Test`, `Tests`, or default Surefire patterns.
- Integration tests end with `IT` or `ITCase` matching Failsafe include patterns.
- Consumer Pact tests can be named `CheckoutConsumerPactTest` and run with Surefire.
- Provider Pact tests can be named `PricingProviderPactIT` and run with Failsafe.

Class names do not determine test semantics by themselves; plugin include/exclude patterns decide which classes Maven picks.

### 3.1. Avoiding running a provider test twice

If a provider test is named `PricingProviderPactTest`, Surefire may pick it up by default pattern while Failsafe may also include it. To avoid this:

- Use the `IT` suffix for provider integration tests.
- Set explicit include patterns for Failsafe.
- Verify Surefire does not include `IT` classes.
- Avoid overly broad includes like `**/*Pact*.java` in both plugins.

Classify tests by **role and cost**, not merely by the keyword `Pact` in the name.

## 4. Configuring Surefire for consumer contract tests

Consumer contract tests typically run alongside the consumer's fast test suite. Example Surefire configuration:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <version>3.5.2</version>
  <configuration>
    <includes>
      <include>**/*ConsumerPactTest.java</include>
    </includes>
  </configuration>
</plugin>
~~~

This is an example configuration; pin and update plugin versions per project policy. If the project has many unit tests, do not set an overly narrow include like the above that accidentally excludes other tests. Use naming conventions, tags, or separate executions to keep both unit tests and consumer Pact tests.

Run:

~~~bash
mvn -Pconsumer-contract test
~~~

Expected results:

- The consumer client is called through the mock Pact server.
- Requests/responses are matched against interactions.
- Pact files are created in the Pact JVM configured output directory.
- The build fails if consumer behavior no longer matches expectations.

**Consumer Pact tests must invoke the consumer's real client**, rather than creating Pact JSON manually and treating it as proof the client works.

### 4.1. Running a single class quickly

~~~bash
mvn -Pconsumer-contract -Dtest=CheckoutConsumerPactTest test
~~~

`-Dtest` is Surefire's test selection mechanism. This command suits a developer loop; CI protecting branches must still run the prescribed set of consumer tests.

## 5. Configuring Failsafe for provider verification

Provider verification typically requires a Spring Boot application context, test database, provider states, and Pact Broker access.

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-failsafe-plugin</artifactId>
  <version>3.5.2</version>
  <configuration>
    <includes>
      <include>**/*ProviderPactIT.java</include>
    </includes>
    <systemPropertyVariables>
      <pact.provider.version>\${project.version}</pact.provider.version>
      <pact.provider.branch>\${env.GIT_BRANCH}</pact.provider.branch>
      <pactbroker.url>\${env.PACT_BROKER_URL}</pactbroker.url>
    </systemPropertyVariables>
  </configuration>
  <executions>
    <execution>
      <goals>
        <goal>integration-test</goal>
        <goal>verify</goal>
      </goals>
    </execution>
  </executions>
</plugin>
~~~

This is an illustrative configuration. In CI, provider version should be an immutable commit SHA or build ID; branch is additional metadata. Broker URL and token must be provided via CI secrets/configuration; never commit tokens to the POM.

Run:

~~~bash
mvn -Pprovider-contract verify
~~~

Failsafe executes provider integration tests and checks results in the `verify` phase.

### 5.1. Provider version must be immutable

The Pact Broker needs to know exactly which provider build was verified. Using a branch name like `main` as the provider version fails to distinguish two different builds on the same branch.

Use commit SHA, build ID, or an immutable artifact version. Branch is supplementary metadata so selectors can pick appropriate versions.

~~~text
provider name: pricing
provider version: 8c2e9f1...
provider branch: main
image digest: sha256:...
~~~

Provider verification results must be attached to the exact provider version actually tested. Never use a version from an artifact other than the code running in the tests.

### 5.2. Provider tests must check the real implementation

~~~java
@Provider("pricing")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderPactIT {

    @LocalServerPort
    int port;

    @Autowired
    PriceRepository repository;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port)
        );
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("sku-42 has an available VND price")
    void seedPrice() {
        repository.deleteBySku("sku-42");
        repository.save(
            new PriceEntity("sku-42", 199000L, "VND", true)
        );
    }

    @AfterEach
    void cleanup() {
        repository.deleteBySku("sku-42");
    }
}
~~~

This is an illustrative skeleton; add imports, Pact JVM JUnit 5 dependencies, test datasource, provider state setup, and Broker configuration per project version.

The test sends HTTP calls to the real Pricing application running on a random port. Downstream dependencies outside the contract boundary may be stubbed, but do not mock the main controller/service to the point where tests only verify canned responses.

## 6. Using Maven profiles to run on demand

A project can define two separate profiles:

- `consumer-contract`: runs fast consumer Pact tests in Surefire.
- `provider-contract`: runs provider verification in Failsafe.

~~~xml
<profiles>
  <profile>
    <id>consumer-contract</id>
    <build>
      <plugins>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-surefire-plugin</artifactId>
          <configuration>
            <includes>
              <include>**/*ConsumerPactTest.java</include>
            </includes>
          </configuration>
        </plugin>
      </plugins>
    </build>
  </profile>

  <profile>
    <id>provider-contract</id>
    <build>
      <plugins>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-failsafe-plugin</artifactId>
          <configuration>
            <includes>
              <include>**/*ProviderPactIT.java</include>
            </includes>
          </configuration>
          <executions>
            <execution>
              <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
              </goals>
            </execution>
          </executions>
        </plugin>
      </plugins>
    </build>
  </profile>
</profiles>
~~~

Plugin versions should be managed centrally in `pluginManagement` or declared explicitly per project convention. Profiles should contain only necessary differences; avoid duplicating full plugin configuration across multiple places.

### 6.1. Running each group

~~~bash
mvn -Pconsumer-contract test
mvn -Pprovider-contract verify
mvn -Pconsumer-contract,provider-contract verify
~~~

When running both profiles, ensure Surefire and Failsafe select non-overlapping classes. The last command proceeds to `verify`, so it runs both the `test` phase and `integration-test`/`verify` as configured.

### 6.2. Profiles are not switches to bypass quality gates

Profiles allow selecting **groups of work**, not a way for releases to skip tests.

- Developers can run consumer contracts quickly when editing clients.
- Provider pull requests must run provider verification with the policy-defined Pact set.
- Release candidates must run mandatory checks and compatibility gates.
- Deployment jobs must not skip provider verification simply because a default profile is not activated.

Explicitly specify in the pipeline which jobs must enable which profiles. A green build because the `provider-contract` profile did not run is not evidence of provider compatibility.

## 7. Selecting tests on demand while maintaining control

| Mechanism | Purpose | Example |
| --- | --- | --- |
| Maven profile | Select a plugin/config group | `-Pprovider-contract` |
| Surefire `-Dtest` | Quickly select class/method | `-Dtest=CheckoutConsumerPactTest` |
| Failsafe `-Dit.test` | Select integration tests | `-Dit.test=PricingProviderPactIT` |
| JUnit tags/categories | Categorize tests by annotation | `@Tag("contract")` |
| Plugin includes/excludes | Select classes by pattern | `**/*ProviderPactIT.java` |
| Maven property | Intentionally toggle a group | `-DskipITs=true` in local workflows |

Do not create too many overlapping selection mechanisms. A simple convention is easier to operate: profiles select test groups, naming conventions identify classes, and CI jobs define when they run.

### 7.1. Skip flags must be controlled

- `-DskipTests` usually skips running tests while still compiling test sources depending on plugin/config.
- `-Dmaven.test.skip=true` skips both compiling and running tests in many plugins.
- `-DskipITs` is the property commonly used by Failsafe to skip integration tests.
- `-Dtest` selects Surefire tests.
- `-Dit.test` selects Failsafe integration tests.

Never pass skip flags to release jobs unless an exception is approved and controlled. Local debugging commands must never be copied verbatim into release pipelines.

### 7.2. Do not activate the provider profile by default unintentionally

If the `provider-contract` profile has `activateByDefault`, a `mvn test` command could pull in confusing configuration or make local builds require Broker/database access even before reaching Failsafe phases. Usually, activate profiles explicitly via CI/local commands.

If a profile depends on environment variables, handle missing variables cleanly. Avoid letting local machines accidentally point to the production Broker or use production credentials.

## 8. Connecting Pact publication with Maven

Consumer Pact tests typically write Pact files into the build output. **Publishing to the Pact Broker** should run after consumer tests succeed.

~~~text
Checkout CI:
  mvn -Pconsumer-contract test
       |
       +-- fail -> stop, do not publish
       |
       +-- pass -> Pact file generated
                    |
                    v
               Publish Pact to Broker
                    |
                    v
               record consumer version/branch metadata
~~~

The Pact Broker CLI can be invoked in a separate CI step:

~~~bash
pact-broker publish target/pacts --consumer-app-version "$GIT_COMMIT" --branch "$GIT_BRANCH"
~~~

This is an illustrative command; configure the Broker URL, credentials, and output path accurately for the project. CLI syntax and branch options may depend on version. Consumer version should be immutable, such as a commit SHA; branch metadata is passed separately for selectors to use.

**Do not publish Pacts before consumer tests pass.** If a Pact is published from a failing test build, the Broker could receive a contract artifact that does not represent an accepted build.

### 8.1. Publishing does not replace verification

After Checkout publishes a Pact, Pricing must be verified via webhook or provider CI. Publishing only states the consumer announced expectations, not that Pricing meets them.

Provider verification PASS must also be published back to the Broker with the right provider version. If tests pass locally without a published verification result, the compatibility matrix lacks evidence.

## 9. Connecting Spring Cloud Contract with the Maven lifecycle

Spring Cloud Contract provides a Maven plugin to work with contract DSLs and generate tests or stubs per project configuration. Specific workflows depend on plugin version and contract type, typically including:

1. Reading source contracts.
2. Generating test sources or required artifacts.
3. Compiling generated test sources.
4. Running generated contract tests.
5. Packaging/publishing stub artifacts if required by the workflow.

~~~xml
<plugin>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-contract-maven-plugin</artifactId>
  <version>@@SCC_VERSION@@</version>
  <extensions>true</extensions>
  <configuration>
    <testFramework>JUNIT5</testFramework>
    <baseClassForTests>
      com.example.contract.BaseContractTest
    </baseClassForTests>
  </configuration>
</plugin>
~~~

`@@SCC_VERSION@@` is a placeholder; use a version compatible with the Spring Cloud release train and application dependency management. Do not upgrade the plugin independently to an arbitrary version without checking the compatibility matrix.

Some projects bind the test generation goal to `generate-test-sources` and let Surefire run generated tests during `test`. Other projects isolate generated integration tests into Failsafe. **The deciding factor is the test type and infrastructure required**, not simply that the tests are auto-generated.

### 9.1. Contract sources and generated tests must be managed clearly

- Contracts are the reviewed source describing interactions.
- Generated tests are build outputs, usually uncommitted unless project policy requires it.
- Base test classes provide server, database, or fixture setup.
- Generated stubs can be published as artifacts for consumer use.
- Provider verification or generated tests must run against the implementation matching their purpose.

Do not manually edit generated sources to fix failures; update the contract or base class and regenerate.

## 10. Designing CI jobs by consumer/provider role

### 10.1. Consumer pull request

~~~text
1. Compile Checkout.
2. Run unit tests.
3. Run CheckoutConsumerPactTest via Surefire.
4. Verify Pact files were generated.
5. Publish Pact from trusted CI context after tests pass.
6. Trigger/notify provider verification through Broker workflow.
~~~

The goal is verifying the consumer client constructs requests and handles responses per contract. Consumer PRs do not necessarily boot a production-like Pricing instance if the Pact mock server suffices for consumer tests.

### 10.2. Provider pull request

~~~text
1. Compile Pricing.
2. Run unit tests via Surefire.
3. Start test infrastructure if required.
4. Run PricingProviderPactIT via Failsafe.
5. Verify selected Pact versions from Broker.
6. Publish provider verification results with immutable provider version.
7. Fail PR when required consumer compatibility is broken.
~~~

The selected Pact set must reflect policy, such as deployed/released consumer versions and the main branch. Do not select only the latest consumer `main` Pact if older consumers remain supported.

### 10.3. Release candidate

~~~text
1. Build immutable provider artifact.
2. Run unit + integration + provider contract tests.
3. Publish verification results.
4. Run can-i-deploy for target environment.
5. If allowed, deploy exact artifact.
6. Wait for rollout/readiness/smoke criteria.
7. Record deployment in Pact Broker after success.
8. Monitor and reconcile Broker metadata if needed.
~~~

The release pipeline must verify the exact artifact about to be deployed. Never verify commit A and deploy an image from commit B.

### 10.4. Trigger matrix

| Event | Consumer tests | Provider verification | Publish Pact | `can-i-deploy` |
| --- | --- | --- | --- | --- |
| Consumer PR | Mandatory | May trigger provider via Broker | After tests pass in trusted CI | Typically at consumer release step |
| Provider PR | Per client changes if any | Mandatory per policy | Do not publish consumer Pact unless consumer artifact exists | Can gate pre-environment |
| Consumer publishes new Pact | Consumer tests already ran | Triggers needed provider verification | Published | Does not replace provider verify |
| Provider release | Per policy | Mandatory | Not necessarily | Mandatory before deploy per policy |
| Successful deploy | No | Do not re-run just to record | No | Already checked pre-deploy |

## 11. Optimizing execution time without losing evidence

- Run Surefire tests in parallel when tests are independent and fixtures are safe.
- Use Failsafe for tests needing server/database setup.
- Reuse Testcontainers or infrastructure lifecycles when appropriate while still resetting data between interactions.
- Select a specific Pact test when debugging locally, then run the full selector set in CI.
- Cache Maven dependencies and build artifacts; do not cache uncontrolled test state or database data.
- Split consumer/provider CI jobs by dependency so they can run in parallel.
- Avoid duplicating provider verification across multiple jobs when checking the exact same provider version and Pact set, unless for a specific purpose.

### 11.1. Parallel execution requires isolated data

If Failsafe runs multiple provider tests in parallel, two tests might both seed `sku-42` and delete each other's data. Before enabling parallelism:

- Use separate databases/schemas or namespaced fixtures.
- Do not share fixed IDs if tests share a store.
- Ensure provider states are idempotent.
- Reset caches and downstream stubs.
- Do not depend on interaction order.

Faster runtimes are meaningless if test outcomes become non-deterministic.

### 11.2. Do not shrink selectors just to make CI fast

If provider verification takes long due to many Pact versions, optimize via caching, sharding, or selecting Pact sets under clear policies. Do not drop deployed/released consumer versions merely to reduce test count.

Selectors like `mainBranch`, `deployedOrReleased`, and WIP/pending must be configured deliberately in Pact Broker/Pact JVM. A green pipeline with missing selectors is incomplete evidence.

## 12. Diagnosing when Maven fails to run the right test group

| Symptom | Common cause | How to check |
| --- | --- | --- |
| `mvn test` green while provider contract broken | Provider tests live in Failsafe | Run provider profile with `mvn verify` |
| `mvn integration-test` doesn't fail build as expected | Failsafe `verify` goal didn't run | Run through phase `verify` |
| Provider test runs twice | Surefire and Failsafe includes overlap | Check naming and include/exclude patterns |
| Consumer Pact generates no file | Test not selected or mock server/client didn't execute interaction | Check Surefire reports and Pact output directory |
| Pact file published despite test failure | Publish step doesn't depend on test outcome | Place publish after tests, use fail-fast |
| Provider verification misses new Pacts | Wrong Broker URL, selectors, branch, or credentials | Log selectors and selected Pact identities |
| Verification PASS yet Broker lacks result | Verification result not published or wrong provider version | Check provider verification publisher |
| Passes locally, fails in CI | Different profiles/properties/environment | Compare active profiles, Java/Maven, and env vars |
| `-DskipTests` makes release green | Skip flag passed into release job | Remove skip flags from protected pipelines |
| Failsafe test not discovered | Class does not match include pattern | Check `IT` suffix and plugin includes |
| Generated SCC tests don't run | Plugin goal unbound or generated sources uncompiled | Check Maven executions and `generated-test-sources` |
| Test runs without provider state | State name mismatch or wrong extension/config | Match state names between Pact and provider test |
| `can-i-deploy` FAILS despite provider tests PASS | Missing result for another version or another consumer Pact FAILS | Inspect matrix, not only Surefire/Failsafe reports |

## 13. Reference POM

The snippet below illustrates general structure. Plugin versions, dependencies, Pact JVM settings, Broker properties, and profile details must be tailored to your project; this is not a complete POM to copy into every project.

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example</groupId>
  <artifactId>pricing</artifactId>
  <version>1.0.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <surefire.version>3.5.2</surefire.version>
    <failsafe.version>3.5.2</failsafe.version>
  </properties>

  <build>
    <pluginManagement>
      <plugins>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-surefire-plugin</artifactId>
          <version>\${surefire.version}</version>
        </plugin>
        <plugin>
          <groupId>org.apache.maven.plugins</groupId>
          <artifactId>maven-failsafe-plugin</artifactId>
          <version>\${failsafe.version}</version>
        </plugin>
      </plugins>
    </pluginManagement>
  </build>

  <profiles>
    <profile>
      <id>consumer-contract</id>
      <build>
        <plugins>
          <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <configuration>
              <includes>
                <include>**/*ConsumerPactTest.java</include>
              </includes>
            </configuration>
          </plugin>
        </plugins>
      </build>
    </profile>

    <profile>
      <id>provider-contract</id>
      <build>
        <plugins>
          <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <configuration>
              <includes>
                <include>**/*ProviderPactIT.java</include>
              </includes>
            </configuration>
          </plugin>
        </plugins>
      </build>
    </profile>
  </profiles>
</project>
~~~

In this example, plugin versions are managed centrally via properties. A real POM needs Failsafe executions bound to `integration-test` and `verify`; the consumer profile also needs to ensure other unit tests are not accidentally excluded by `includes`.

If the project already configures plugins in a parent POM or `pluginManagement`, avoid duplicate declarations and inspect the effective POM to see the final configuration Maven applies.

### 13.1. Using effective POM to understand actual configuration

~~~bash
mvn help:active-profiles
mvn help:effective-pom
~~~

These two commands check which profiles are active and the final plugin configuration. They are Maven configuration diagnostics; they do not replace test reports or Pact Broker checks.

## 14. Command conventions for developers and CI

| Need | Command | Expectation |
| --- | --- | --- |
| Fast Checkout consumer test | `mvn -Pconsumer-contract test` | Surefire runs consumer Pact tests |
| Debug one consumer Pact | `mvn -Pconsumer-contract -Dtest=CheckoutConsumerPactTest test` | Only selected test runs |
| Full provider verification | `mvn -Pprovider-contract verify` | Failsafe runs and verifies integration tests |
| Debug one provider Pact | `mvn -Pprovider-contract -Dit.test=PricingProviderPactIT verify` | Selects integration test |
| Run all contract groups | `mvn -Pconsumer-contract,provider-contract verify` | Both groups per configuration |
| View active profiles | `mvn help:active-profiles` | List of active profiles |
| View final plugin configuration | `mvn help:effective-pom` | Effective configuration |

Never use a single-class debug command as the default command of a release pipeline. CI must run the full mandated test set and fail when results are missing.

## 15. Maven contract lifecycle design checklist

### Test classification

- [ ] Consumer Pact tests are separated from provider integration tests.
- [ ] Fast tests run via Surefire in the `test` phase.
- [ ] Provider verification runs via Failsafe in `integration-test` and `verify`.
- [ ] Naming conventions do not cause a class to execute twice.
- [ ] Generated Spring Cloud Contract tests are bound to the appropriate phase.

### Profiles and selection

- [ ] Profile names clearly describe test roles.
- [ ] Profiles do not activate by default unintentionally.
- [ ] Mandatory CI jobs enable the right profiles.
- [ ] Skip flags are used only for controlled local/debug runs.
- [ ] Release jobs do not use `-DskipTests`, `-Dmaven.test.skip`, or `-DskipITs` to bypass quality gates.
- [ ] Include/exclude patterns do not omit other unit tests.

### Pact and Broker

- [ ] Consumer Pact tests call the consumer's real client.
- [ ] Pacts are published only after consumer tests pass.
- [ ] Consumer version is an immutable identifier and branch is passed separately.
- [ ] Provider verification runs the real implementation at the contract boundary.
- [ ] Provider states and test data are isolated and deterministic.
- [ ] Provider verification results are published with the exact provider version.
- [ ] Selectors include consumer versions needing protection.
- [ ] `can-i-deploy` runs before application deployment per policy.
- [ ] `record-deployment` runs only after deployment succeeds.

### CI/CD and operations

- [ ] Consumer PR, provider PR, and release have clear test matrices.
- [ ] Maven `deploy` phase is not confused with application deployment.
- [ ] Broker credentials are supplied through secret management.
- [ ] Test reports and Pact identities are traceable from CI jobs.
- [ ] There is a way to debug individual tests while releases still run the full required suite.
- [ ] Alerts exist if tests are skipped or provider verification was not executed.

## 16. Hands-on exercise

You have two Maven modules:

- `checkout-client`: Spring Boot consumer generating Pacts with Pricing.
- `pricing-service`: Spring Boot provider verifying Pacts from the Broker.

### Part A — Separating the lifecycle

1. Name the consumer test `CheckoutConsumerPactTest`.
2. Name the provider test `PricingProviderPactIT`.
3. Configure Surefire to run consumer Pacts in the `test` phase.
4. Configure Failsafe to run provider Pacts in `integration-test` and `verify`.
5. Create two profiles: `consumer-contract` and `provider-contract`.
6. Run `mvn -Pconsumer-contract test` and observe the generated Pact file.
7. Run `mvn -Pprovider-contract verify` and observe the provider verification report.
8. Try running `mvn -Pprovider-contract integration-test` and explain why the `verify` phase is needed to complete the Failsafe result check.

### Part B — Connecting the Pact Broker

9. Publish Checkout's Pact only after consumer tests pass.
10. Use an immutable consumer version and separate branch metadata.
11. Configure Pricing provider verification to fetch Pacts using agreed selectors.
12. Publish verification results with the exact provider version.
13. Intentionally make the provider omit a field the consumer requires; confirm Failsafe fails the build at `verify`.
14. Verify `can-i-deploy` uses appropriate version and environment data.

### Part C — Designing CI

15. Create a consumer PR job running the consumer profile.
16. Create a provider PR job running the provider profile.
17. Create a release job running all mandatory checks before deployment.
18. Try passing `-DskipITs` in local debug and define how to prevent this flag from appearing in protected release jobs.
19. Add test reports, Pact identity, provider version, and commit SHA to traceability metadata.
20. Simulate Broker unavailability during publish/verification; define clear retries and job status handling.

**Success criteria:** developers can quickly run needed test groups; CI executes the right consumer/provider suites in their respective phases; provider verification completion is checked in `verify`; Pacts/verifications are published with accurate versions; release gates are never bypassed due to profiles or skip flags.

## Summary

**Separating contract tests in the Maven lifecycle on demand is a way to organize the test lifecycle, not to reduce the required evidence.** Use Surefire for fast consumer contract tests in the `test` phase; use Failsafe for provider verification and integration tests across `integration-test`/`verify`; use Maven profiles to deliberately select work groups. Publish Pacts only after consumer tests pass, publish provider verification attached to the exact version, and run `can-i-deploy` before deploying the application. Finally, clearly distinguish Maven `deploy` (publishing artifacts to a repository) from application deployment and `record-deployment` after a successful rollout. When these steps are wired properly into CI, developers receive fast feedback while release pipelines continue protecting compatibility.

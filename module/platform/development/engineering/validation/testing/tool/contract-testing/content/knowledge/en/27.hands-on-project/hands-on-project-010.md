# Integrating Pre-Deployment Checks into a Trial Pipeline

A pipeline can run unit tests, build cleanly, and still deploy a service version that breaks integration with another service. The reason is that isolated testing proves only that a component works according to its own tests; it does not prove that consumer and provider use compatible contracts at rollout time.

This exercise builds a pre-deployment check gate for a Java/Spring system using Pact, Pact Broker, and Spring Cloud Contract. The pipeline collects contracts from consumers, verifies the provider candidate, runs consumer tests with pinned stub versions, and evaluates compatibility before permitting deployment. Results must bind to the exact commit, artifact version, and environment.

**A pre-deployment contract gate is a decision grounded in published evidence linked to the version about to be deployed.** It does not replace unit, integration, security, or smoke tests; it adds a layer verifying cross-service compatibility.

This lesson belongs to the **Hands-on Project** chapter within Java/Spring contract testing using Pact, Pact Broker, and Spring Cloud Contract. You progress from pipeline design, version/provenance setup, integrating check commands, and handling missing evidence, to recording deployments after rollout succeeds.

## 1. Expected Outcomes

After this exercise, you will be able to:

1. Distinguish test stages from pre-deployment compatibility gates.
2. Identify consumer and provider versions that must be checked before rollout.
3. Design pipelines that generate and publish Pacts from consumer builds.
4. Run provider verification and publish results under the exact provider version.
5. Use Pact Broker compatibility checks to evaluate a candidate against versions deployed in the target environment.
6. Integrate Spring Cloud Contract generated tests and Stub Runner tests into CI.
7. Pin stub artifacts and avoid dynamic `latest` in release evidence.
8. Handle missing verification, skipped tests, pending/WIP Pacts, and stale deployment records.
9. Protect credentials and isolate test data/resources.
10. Record deployments only after rollout actually succeeds.
11. Build pipelines with auditable logs, artifacts, and gate decisions.
12. Handle rollbacks and update deployment state accordingly.

## 2. Practice Scenario

Suppose we have two services:

- **order-service** is the consumer, calling the catalog API for product details before creating orders.
- **catalog-service** is the provider, exposing the product API.
- Both are developed and deployed independently.
- The consumer generates Pacts during tests; Pacts are published to Pact Broker.
- The provider pipeline verifies selected Pacts against the real implementation.
- Before deploying a provider candidate, the pipeline asks the Broker whether the candidate is compatible with consumer versions currently running in production.

With Spring Cloud Contract, the provider can also publish a stub artifact so consumers run Stub Runner tests. Generated provider tests verify the provider implementation against contract DSLs. These pieces of evidence integrate into the pipeline, though version selection and deployment compatibility mechanisms differ from Pact Broker.

~~~mermaid
flowchart TD
    C["Consumer build: order-service"]
    P["Pact consumer tests"]
    B["Publish Pact to Pact Broker"]
    V["Provider build: catalog-service"]
    G["Provider verification"]
    R["Publish verification result"]
    Q["Pre-deployment compatibility gate"]
    D{"Can deploy?"}
    X["Block deployment and report"]
    U["Deploy candidate"]
    E["Record actual deployment"]

    C --> P --> B
    V --> G --> R
    B --> G
    R --> Q
    Q --> D
    D -->|"No"| X
    D -->|"Yes"| U --> E
~~~

The essential point is that the pipeline must verify **the exact provider candidate version** against relevant Pacts, then evaluate that candidate against the actual deployment state of the target environment.

## 3. Distinguishing Four Types of Checks

Do not lump every outcome under one "tests passed" label.

| Check type | Question answered | Example |
|---|---|---|
| Unit test | Is small logic correct? | Price calculation, input validation |
| Component/integration test | How does the service behave with test dependencies? | Spring context, database, broker |
| Contract verification | Does the provider satisfy interactions described by consumers? | Pact provider verification, SCC generated tests |
| Pre-deployment compatibility gate | Is the candidate compatible with versions running in the target environment? | Pact Broker `can-i-deploy` |

Contract verification can `PASS` while the pre-deployment gate still `FAILS`. For instance, a provider candidate passed verification against a consumer's new Pact, yet production still runs an older consumer expecting a different field or status behavior. Conversely, a pipeline may lack sufficient verification records to reach a conclusion even when test sources look sound.

**The gate does not re-run all tests; the gate evaluates evidence already attached to the relevant versions and environment.**

## 4. Defining Version Identity Before Writing the Pipeline

Pipelines must use stable identifiers. Never use branch names or the `latest` label as sole versions.

A common convention:
- Consumer version = commit SHA or immutable build version.
- Provider version = commit SHA or immutable build version.
- Docker image tag = commit SHA / build ID.
- Artifact digest = checksum / image digest.
- Branch metadata = branch name recorded separately.
- Environment = `production`, `staging`, or registered environment name.

Example:

~~~text
consumer: order-service
consumerVersion: 8f31c2a
consumerBranch: main

provider: catalog-service
providerVersion: a72d911
providerBranch: main

image: registry.example.test/catalog-service:a72d911
targetEnvironment: production
~~~

Participant versions in Pact Broker must match those used by provider verification and deployment records. If a consumer publishes a Pact under `8f31c2a` yet the pipeline deploys `order-service:build-184` and records a different version, the Broker cannot link verification to deployment accurately.

### Never Use Mutable Versions

Avoid:
- `latest`.
- `dev`.
- `staging`.
- `main`.
- Shared overwritten `SNAPSHOT`s.

These values can point to different contents over time. You can record branch/tag metadata separately, yet participant versions should remain immutable and map to concrete build artifacts.

## 5. Designing Pipeline Stages

A provider deployment pipeline can be divided into stages:

1. Checkout source and determine immutable version.
2. Compile and run unit tests.
3. Run component/integration tests.
4. Generate contract tests/stubs if using Spring Cloud Contract.
5. Run provider contract verification.
6. Publish verification results and artifact provenance.
7. Package immutable image/artifact.
8. Run pre-deployment compatibility gate.
9. Deploy candidate.
10. Post-deployment smoke/health checks.
11. Record deployment in Pact Broker or deployment inventory.
12. Archive logs, reports, and decision evidence.

~~~mermaid
flowchart TD
    A["Checkout + immutable version"]
    B["Compile + unit tests"]
    C["Component/integration tests"]
    D["Generate contract tests and stubs"]
    E["Provider contract verification"]
    F["Publish verification evidence"]
    G["Build immutable artifact"]
    H["Pre-deployment gate"]
    I{"Gate PASS?"}
    J["Deploy"]
    K["Post-deploy smoke checks"]
    L["Record deployment"]
    X["Stop and report"]

    A --> B --> C --> D --> E --> F --> G --> H --> I
    I -->|"No"| X
    I -->|"Yes"| J --> K --> L
~~~

Some stages can run in parallel once version identity is established. However, provider verification results must be published before the gate relies on them.

## 6. Consumer Pipeline: Generating and Publishing Pacts

The consumer pipeline typically:
1. Runs consumer tests with Pact mock/provider interactions.
2. Generates Pact files.
3. Publishes Pacts to the Broker with an immutable consumer version.
4. Attaches branch metadata.
5. Saves Pact test reports and build links.

Example publish command via Pact Broker CLI:

~~~bash
pact-broker publish build/pacts \
  --consumer-app-version "$GIT_COMMIT" \
  --branch "$GIT_BRANCH" \
  --broker-base-url "$PACT_BROKER_BASE_URL" \
  --broker-username "$PACT_BROKER_USERNAME" \
  --broker-password "$PACT_BROKER_PASSWORD"
~~~

Exact Pact directory names, environment variables, and publish mechanisms depend on your Pact JVM/build integration. Some projects publish via plugin/task instead of the CLI. Either way, ensure:
- Pacts are generated from executed tests.
- Consumer versions are immutable.
- Branch metadata reflects the actual branch.
- Publish failures fail the pipeline explicitly.
- Broker credentials come from a secret store.
- Pacts are never published under a shared overwritten version.

### Why Publish Pacts from Consumer Tests?

The Broker needs to know which consumer version created an interaction. Simply uploading a file without clear version/provenance makes verification and deployment compatibility hard to tie back to the real build.

Never manually edit generated Pact JSON. When consumer expectations change, update consumer tests, re-run, and publish a new Pact under a new version.

## 7. Provider Pipeline: Verifying the Right Consumer Contracts

The provider pipeline must fetch relevant Pacts and run the verifier against the real provider implementation. With Pact JVM, provider verification config must bind the provider version and branch metadata matching the active build. Exact DSL/task syntax depends on your Pact JVM release; pin plugin/dependency versions and use the official configuration for that version.

General flow:

~~~text
1. Checkout catalog-service commit a72d911.
2. Start provider in verification test context.
3. Fetch selected Pact interactions from Pact Broker.
4. Prepare provider state for each interaction.
5. Send requests to the real provider.
6. Match responses against Pacts.
7. Publish verification result tied to provider version a72d911.
8. Save raw reports and logs.
~~~

A provider verification result is meaningful only when tied accurately to:
- Provider participant.
- Provider version.
- Pact revision / consumer version.
- Interaction results.
- Verified build/commit.

### Never Verify Against a Mock Implementation

If the provider verifier calls a mock controller or stub response instead of the application being deployed, the pipeline tests only a mock. Provider verification must exercise the implementation/provider adapter carried by the candidate artifact. External dependencies may be mocked, but the verified boundary must be the real provider.

## 8. Selecting Pact Versions to Verify

Providers should not verify random Pact files. Define a selector policy fitting your workflow.

Groups of Pacts to consider:
- Pacts from active consumer development branches.
- Pacts from the `main` branch.
- Pacts belonging to consumer versions currently deployed in production.
- Pacts belonging to released consumer versions not yet deployed.
- New Pacts treated as work in progress.
- Pacts currently pending per provider verification policy.

Pact Broker supports branch/deployment-aware selectors and WIP/pending behavior. Selector names and configuration depend on the Pact verifier/CLI version. The policy's goal is verifying the provider candidate against consumer versions meaningful to rollout—especially versions running in the target environment.

### WIP and Pending Are Not PASS

Pending Pacts help provider teams receive early feedback on new mismatches without breaking builds in the same way accepted contracts do. Yet an unverified pending or WIP interaction is not compatibility proof. Release gates must enforce clear policies and never interpret "allowed to be pending" as "passed."

## 9. Pre-Deployment Gate with Pact Broker

Once provider verification results are published, the pipeline can call Pact Broker `can-i-deploy` to ask whether the candidate is compatible with versions deployed/released in the target environment.

Example:

~~~bash
pact-broker can-i-deploy \
  --pacticipant catalog-service \
  --version "$GIT_COMMIT" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL" \
  --broker-username "$PACT_BROKER_USERNAME" \
  --broker-password "$PACT_BROKER_PASSWORD"
~~~

This example uses the Pact Broker CLI. Ensure:
- Provider version in the command matches the exact verified version.
- The `production` environment exists in the Broker and is used consistently.
- Deployment records for running consumer versions are up to date.
- Required verification results have been published.
- Credentials have permission to read compatibility data.
- CLI and Broker versions are compatible.

**`can-i-deploy` is a compatibility query—it neither runs tests nor deploys artifacts.** It relies on Pact documents, verification records, and deployment/release metadata in the Broker.

### When Does the Gate PASS?

Typically, a candidate may deploy only when the Broker has enough evidence proving compatibility with consumer versions selected by policy for that environment. Missing Pacts, missing verification results, or wrong deployment metadata can cause the gate to reject or fail to decide safely.

### Gate FAIL vs. Gate UNKNOWN

Distinguish clearly:
- **FAIL:** mismatch evidence exists between the provider candidate and a supported consumer Pact.
- **UNKNOWN / MISSING EVIDENCE:** Broker lacks sufficient records, versions, or deployment metadata to prove compatibility.
- **PASS:** selected policy and available evidence indicate the candidate is compatible.

Never turn `UNKNOWN` into `PASS` simply because unit tests are green. Treat missing evidence as a pipeline error requiring investigation or an explicitly approved exception.

## 10. Recording Deployments After Deployment Succeeds

Sequence matters:

1. Run `can-i-deploy` before deploying.
2. On `PASS`, deploy the exact immutable artifact tested.
3. Run health/smoke checks.
4. Only when rollout succeeds, record the deployed version in Pact Broker.

Example:

~~~bash
pact-broker record-deployment \
  --pacticipant catalog-service \
  --version "$GIT_COMMIT" \
  --environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL" \
  --broker-username "$PACT_BROKER_USERNAME" \
  --broker-password "$PACT_BROKER_PASSWORD"
~~~

Check command names and flags against your Pact Broker CLI version. Deployment records must reflect the version actually running, not an intended version or an un-rolled-out candidate.

If deployment fails before traffic shifts to the candidate, never record the candidate as deployed. If rolling back to an older version, update deployment metadata per your organization's workflow so the Broker reflects the real version running after rollback.

## 11. Spring Cloud Contract in the Same Pipeline

Spring Cloud Contract provides an alternative contract testing flow:
- Provider writes contract DSLs.
- Plugin generates provider tests and stub mappings.
- Provider tests execute against the real implementation.
- Stub artifact is published to a Maven repository.
- Consumers use Stub Runner to load/run stubs and test clients.

A provider pipeline can perform these conceptual steps:

~~~text
Generate provider tests from contract DSL
Generate stub mappings
Run generated provider tests
Package stub artifact
Publish immutable stub artifact
Publish test reports and provenance
~~~

Exact task names depend on plugin version and Gradle/Maven setup. Some projects attach generated tests to the standard test source set; others use a dedicated task/source set. Inspect your project's build configuration and confirm the pipeline actually runs generated tests.

### SCC Does Not Share Pact Broker's can-i-deploy Workflow

Spring Cloud Contract stub artifacts are typically resolved from classpath, local, or remote Maven repositories. SCC generated provider tests prove the provider implementation satisfies the contract DSL; Stub Runner tests prove the consumer works against the generated stub.

Do not call Pact Broker `can-i-deploy` expecting it to understand SCC stub artifacts unless those artifacts/evidence follow Pact formats. For SCC, enforce a compatibility gate built on:
- Stub coordinates/version.
- Provider verification report.
- Currently deployed consumer versions.
- Artifact/deployment inventory.
- Compatibility policy enforced by the pipeline or organization release system.

If an organization uses both Pact and SCC, keep each workflow's evidence separate and combine them in a single release decision.

## 12. Running Consumer Stub Runner Tests with Exact Stub Versions

Example consumer test configuration:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:catalog-service:2.4.2:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CatalogClientContractTest {
    // Tests call the real consumer HTTP client.
}
~~~

The configuration above illustrates an exact stub version. In CI:
- Stub artifacts must be published to a shared repository.
- Consumer tests must resolve exact coordinates.
- Reports must record the resolved version.
- Repositories must never overwrite release versions.
- Never use `+` or `latest` as sole release evidence.

If using `CLASSPATH` mode, pin stub dependencies in the build graph. If using `LOCAL` mode, understand that a local Maven repository is not a shared CI source. `REMOTE` mode usually suits pipelines sharing a central artifact repository.

### A Passing Consumer Test Does Not Prove Provider Deployment

Stub artifacts can be published before provider rollout. Consumer tests against new stubs prove only that the client interacts cleanly with the simulated contract. To deploy a consumer safely, confirm the running provider version or candidate provider already satisfies the corresponding contract.

## 13. Integrating Gradle Tasks

In a Gradle project, steps can be grouped into lifecycle tasks easy to invoke from CI. The task names below are project-defined illustrations; actual Spring Cloud Contract / Pact plugin tasks vary by version.

~~~kotlin
tasks.register("contractVerification") {
    dependsOn("test")
    // Add the generated provider verification task or source set
    // used by this project's Spring Cloud Contract configuration.
}

tasks.register("preDeployChecks") {
    dependsOn("check")
    dependsOn("contractVerification")
}
~~~

Points to verify:
- Are generated provider tests actually wired as dependencies of the task?
- Does the task run the proper JUnit Jupiter engine?
- Are tests skipped via profiles or properties?
- Are build reports uploaded even when tasks fail?
- Do consumer Pact tests produce fresh Pact artifacts?
- Does the publish verification step run after tests using the exact build version?

Never create a task named `contractVerification` that depends solely on unit tests and treat it as provider verification. The task graph must include actual generated tests/verifiers.

Example CI command:

~~~bash
./gradlew clean check preDeployChecks
~~~

This command applies only if your project declares those tasks. With Maven, invoke equivalent lifecycle goals/profiles and log the exact command run.

## 14. Conditional Pipeline Stages Example

A pipeline might express its logic like this:

~~~yaml
stages:
  - compile
  - unit-tests
  - integration-tests
  - contract-generation
  - provider-verification
  - publish-evidence
  - build-artifact
  - compatibility-gate
  - deploy
  - post-deploy-checks
  - record-deployment

compatibility-gate:
  command: pact-broker can-i-deploy
  requires:
    - provider-verification-result
    - immutable-provider-version
    - target-environment
    - deployment-records

deploy:
  when: compatibility-gate == PASS

record-deployment:
  when: deploy == SUCCESS and smoke-tests == PASS
~~~

This pseudoconfiguration illustrates dependencies and conditions; every CI system has its own YAML syntax. Never copy this block verbatim as a GitHub Actions, GitLab, or Jenkins workflow without translating it to your actual runner.

What matters is that the pipeline never deploys if the gate fails or lacks policy-required evidence, and deployment recording runs after rollout and smoke checks succeed.

## 15. Handling Pact Verification Failures

When provider verification fails:
1. Preserve raw reports and build IDs.
2. Identify the consumer version / Pact revision.
3. Read mismatch paths and expected/actual values.
4. Check provider states.
5. Confirm the verifier targeted the right provider version.
6. Classify the error as consumer contract, provider implementation, or test setup.
7. Never publish a fake `PASS` or tweak matchers merely to clear the pipeline.
8. Fix the true source of truth and re-run.
9. Publish the new verification result tied to the new provider version.
10. Re-run the compatibility gate.

If a provider version was already published as immutable, never overwrite the same version with changed contents. Create a new build/version so reports and deployment provenance never contradict each other.

### Do Not Ignore an Older Deployed Consumer

If a provider candidate fails against an old consumer version while passing against a new `main`-branch Pact, it can still cause a production outage. Exclude an old consumer from the gate only after it is genuinely undeployed/retired and deployment metadata reflects that.

## 16. Handling Missing Pacts or Verification Results

Common situations:
- Consumer test has not published its Pact yet.
- Provider verifier missed the Pact due to wrong selectors.
- Verification result was published under a different version from the candidate image.
- Pact Broker credentials lack permissions.
- Wrong Broker URL or environment name.
- Pact revision was retired while the consumer remains deployed.
- Consumer deployment record was never recorded.

This is missing evidence—not an automatic compatibility `PASS`.

Investigation checklist:
- Are participant names exact?
- Is the version the exact immutable build?
- Does the Pact revision exist?
- Did the provider verifier actually execute?
- Was the result published?
- Does the result bind to the right provider version?
- Is the environment name exact?
- Do deployment records reflect actual state?

When evidence is missing, the gate should halt and identify missing records so the team can supply them. Never proceed with deployment merely because `can-i-deploy` failed to run or the Broker was temporarily unreachable.

## 17. Pending and WIP in Provider Pipelines

Pact Broker can support pending Pacts and WIP Pacts so provider teams integrate new contracts without turning every new mismatch into a build blocker under the same policy.

Use as intended:
- WIP selectors help providers test new Pacts early during development.
- Pending behavior handles new mismatches per configured policy.
- Verification results must still be published.
- An unpassed pending Pact must not count as completed compatibility proof.
- Release gates must define which consumer versions are required to pass.

Never use WIP to skip Pacts of deployed consumers. Selector policies must protect deployed/released consumers before rolling out a provider candidate.

## 18. Deployment Records Must Always Reflect Reality

Pact Broker compatibility queries rely on metadata of deployed/released versions. If records go stale:
- The Broker may evaluate candidates against stopped consumer versions.
- The Broker may miss newly deployed consumer versions.
- Rollbacks go unrecorded.
- Gates may pass or fail based on outdated state.

Hence deployment automation must manage records as part of the rollout lifecycle:
- Record after deployment succeeds.
- Never record candidates on failed rollouts.
- Record new versions after successful rollouts.
- Update metadata on rollbacks.
- Retire/undeploy versions per proper workflow.
- Audit environment records periodically against actual inventory.

A deployment record is not an optional log; it is a direct input to compatibility decisions.

## 19. Integrating Multiple Consumers and Providers

A provider can serve multiple consumers. For example, `catalog-service` serves `order-service`, `search-service`, and `recommendation-service`.

The gate must evaluate all consumer versions deployed or within support policy for the target environment—not merely the Pact from the consumer team developing the newest feature.

~~~mermaid
flowchart TD
    O["order-service deployed version"]
    S["search-service deployed version"]
    R["recommendation-service deployed version"]
    B["Pact Broker"]
    P["catalog-service candidate"]
    G["can-i-deploy gate"]

    O --> B
    S --> B
    R --> B
    B --> G
    P --> G
~~~

If a consumer does not publish Pacts, the Broker cannot infer that dependency contract on its own. Organizations need policies ensuring every consumer boundary is governed or backed by alternative integration evidence. "No Pact" cannot mean "no consumer."

## 20. Test Data and Resource Isolation in Pipelines

Contract tests often run concurrently in CI. If multiple jobs share databases, queues, topics, ports, or provider states, results can flake or contaminate one another.

Design for isolation:
- Dedicated database/schema per job or test suite.
- Dedicated queue/topic namespaces.
- Dedicated consumer groups.
- Dynamic ports or isolated container networks.
- Fixture IDs scoped to build/run.
- Ownership-based cleanup.
- No production data.
- Explicit timeouts and bounded asynchronous assertions.
- Never share mutable stub artifacts across jobs.

For provider verification, provider state setup must be idempotent and runnable independently. One interaction must never depend on an earlier test creating data.

## 21. Managing Credentials and Access Controls

Pipelines require credentials to:
- Publish Pacts.
- Fetch Pact/verification data.
- Publish verification results.
- Publish stub artifacts.
- Deploy applications.
- Record deployments.

Principles:
- Use a CI secret store or workload identity.
- Separate publish, read, and deploy permissions per job.
- Never print tokens into build logs.
- Never commit Broker credentials into repositories.
- Rotate secrets per policy.
- Scope permissions by environment.
- Never use production credentials in local tests.

If the gate cannot reach the Broker due to auth or network failures, the gate outcome is incomplete—never `PASS`.

## 22. Artifact Provenance and Immutability

Every piece of evidence must attach to a concrete artifact:
- Git commit.
- Build ID.
- Image digest.
- Pact participant version.
- Stub artifact coordinates.
- Contract source revision.
- Plugin/tool versions.
- Verification report.
- Environment/deployment record.

Release artifacts should be immutable. If an image tag or stub version can be overwritten, an old `PASS` report no longer describes the current artifact.

Illustrative manifest:

~~~yaml
service: catalog-service
version: a72d911
commit: a72d911
image: registry.example.test/catalog-service:a72d911
imageDigest: sha256:example-digest
contractTool: Pact
pactPluginVersion: pinned-version
providerVerification: PASS
stubArtifact:
  group: com.example
  artifact: catalog-service
  version: 2.4.2
  classifier: stubs
~~~

Digest and version values are illustrative. Manifests should be generated from real build metadata and archived alongside release artifacts.

## 23. Distinguishing Provider Verification from Post-Deploy Smoke Tests

Provider verification runs before deployment against candidate implementations/test environments. Post-deploy smoke tests check that the application started and basic behavior works in the live environment.

| Check | Timing | Goal |
|---|---|---|
| Provider contract verification | Before deploy | Candidate satisfies consumer contracts |
| `can-i-deploy` | Before deploy | Candidate is compatible with versions deployed in target environment |
| Deployment health check | After deploy | Instances/containers are healthy |
| Smoke test | After deploy | Selected real requests succeed |
| Deployment record | After successful rollout | Broker knows which version is running |

Passing smoke tests does not replace contract verification. Passing contract verification likewise does not prove networking, DNS, credentials, or environment deployment succeeded.

## 24. Rollback and Compatibility Gates

If a candidate deploys yet smoke tests fail:
- Halt rollout or roll back per deployment strategy.
- Confirm which version is actually running after rollback.
- Update deployment records so the Broker reflects the real version.
- Retain reports of the failed candidate and rollback.
- Never delete verification history.
- Investigate environment/runtime causes.

When rolling back to an older provider version, the new candidate may still hold a `PASS` verification while no longer being the deployed version. Subsequent compatibility queries must use the accurate deployment state.

## 25. Gate Report Structure

A gate report can include:

~~~yaml
gate:
  id: "predeploy-catalog-1842"
  environment: "production"
  decision: "PASS"
  timestamp: "2026-12-12T10:30:00Z"

candidate:
  participant: "catalog-service"
  version: "a72d911"
  imageDigest: "sha256:example-digest"

verification:
  pactBroker: "https://pact.example.test"
  providerVerification: "PASS"
  verifiedConsumerVersions:
    - "order-service:8f31c2a"
    - "search-service:2c19d88"

checks:
  unitTests: "PASS"
  integrationTests: "PASS"
  providerContracts: "PASS"
  compatibility: "PASS"

deployment:
  attempted: false
  recorded: false
~~~

If the gate FAILS, record the relevant participant/version and Pact interaction. If `UNKNOWN`, record missing records or Broker errors. Never record a bare boolean that leaves reviewers unable to see why the pipeline halted.

## 26. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Deploying straight after unit tests | Consumer/provider compatibility unchecked | Add contract verification and gate |
| Using `latest` as participant version | Builds cannot be traced | Use immutable commit/build versions |
| Verifying Pacts without publishing results | Broker lacks evidence for the gate | Publish results under provider version |
| Running `can-i-deploy` before verification | Gate lacks data | Enforce proper stage dependencies |
| Recording deployments before deploying | Broker reflects false state | Record after rollout and smoke checks |
| Ignoring old consumers | Production consumers can break | Include currently deployed versions |
| Treating pending/WIP as `PASS` | Missing evidence gets masked | Enforce explicit release policies |
| Using Pact Broker as a Maven repo for SCC stubs | Confuses two artifact workflows | Use Maven repo for stubs, Broker for Pacts |
| Using Stub Runner tests instead of provider verification | Tests consumer with mocks only | Run generated provider tests |
| Dynamic stub versions in releases | Test inputs shift | Pin exact stub versions |
| Missing deployment records | Compatibility queries fail or mislead | Sync records with environment inventory |
| Treating Broker outages as `PASS` | Dangerous fail-open | `UNKNOWN` gate must halt per policy |
| Republishing same version with new contents | Provenance invalidated | Keep artifacts immutable |
| Relying solely on post-deploy smoke tests | Issues caught too late | Block before deploy via gates |

## 27. Pre-Deployment Pipeline Review Checklist

- [ ] Consumer tests generate Pacts from real client behavior.
- [ ] Pacts are published with immutable consumer versions.
- [ ] Branch metadata is recorded accurately.
- [ ] Provider verification runs against the real implementation.
- [ ] Provider version in verifier matches the candidate artifact.
- [ ] Verification results are published to the Broker.
- [ ] Selector policy covers consumer versions needing support.
- [ ] Deployed consumer versions have accurate deployment records.
- [ ] `can-i-deploy` runs before deployment.
- [ ] `PASS`/`FAIL`/`UNKNOWN` are handled distinctly.
- [ ] Missing evidence never silently becomes `PASS`.
- [ ] Pending/WIP are not interpreted as verified.
- [ ] SCC generated provider tests actually execute.
- [ ] SCC stub artifacts are published immutably.
- [ ] Consumer Stub Runner tests pin exact stub versions.
- [ ] SCC compatibility evidence is aggregated per dedicated policy.
- [ ] Build/image/stub provenance is retained.
- [ ] Credentials use secret stores and least privilege.
- [ ] Test data, ports, queues, and databases are isolated.
- [ ] Reports and raw logs are preserved even on pipeline failure.
- [ ] Deployment records update only after rollout succeeds.
- [ ] Rollbacks update deployment metadata.
- [ ] Smoke tests run after deployment.
- [ ] Gate decisions include rationale and links to evidence.

## 28. Hands-on Exercises

### Part A — Prepare the Consumer

1. Run `order-service` consumer tests.
2. Confirm Pact files are created.
3. Publish the Pact with commit SHA as version.
4. Attach branch metadata.
5. Open the Broker record and confirm consumer/version match.
6. Save the Pact revision link in the build report.

### Part B — Prepare the Provider

1. Checkout a specific `catalog-service` commit.
2. Run unit and integration tests.
3. Run Pact provider verification with an appropriate Pact selector policy.
4. Publish verification results under the same provider commit SHA.
5. Confirm the Broker displays the provider version and result.
6. Build an immutable image and record its digest.

### Part C — Run the Pre-Deployment Gate

1. Select target environment `production`.
2. Confirm Broker deployment records for running consumers are current.
3. Run `can-i-deploy` for the provider candidate version.
4. Save exit status and raw output.
5. On `PASS`, allow the deploy stage to proceed.
6. On `FAIL`, identify the mismatching consumer Pact/interaction.
7. On `UNKNOWN`, locate missing records or verification evidence.
8. Never deploy unless the gate reaches `PASS` per policy.

### Part D — Complete Rollout

1. Deploy the exact image digest that passed the gate.
2. Run health checks and smoke tests.
3. Once successful, record the provider version deployment in the Broker.
4. Confirm the Broker reflects the right production version.
5. On rollback, update the record to the actual running version.
6. Archive deployment reports and gate evidence.

### Part E — Try with Spring Cloud Contract

1. Create a provider contract DSL for an endpoint.
2. Generate provider tests and stub mappings.
3. Run generated provider tests against the provider implementation.
4. Publish an immutable stub artifact version to a Maven repository.
5. Configure consumer Stub Runner with exact coordinates.
6. Run consumer tests.
7. Combine provider test reports, stub provenance, and consumer test results into the release gate.
8. Explicitly note that SCC evidence is not a Pact Broker verification record.

## 29. Scenarios and How to Handle Them

### Scenario A — Unit Tests Green Yet can-i-deploy FAILS

A provider candidate passes unit/integration tests, yet the Broker reports incompatibility with `order-service` running in production.

**Analysis:** Unit tests do not check consumer contracts. Inspect the Pact interaction mismatch and the deployed consumer version. Hold the provider candidate until fixed or an approved migration/rollout plan exists.

### Scenario B — Provider Verification PASSES Yet Gate Is UNKNOWN

Provider tests ran green, yet `can-i-deploy` lacks sufficient evidence.

**Analysis:** Verify whether verification results published under the exact provider version, whether Broker URL/environment match, and whether consumer deployment records exist. Never infer compatibility from local test logs.

### Scenario C — Gate PASSES Yet Wrong Image Deploys

The pipeline checked version `a72d911`, yet the deployment job pulled the `latest` tag pointing to a different image.

**Analysis:** Gate and deployment did not share artifact identity. Pass the immutable digest from build to deploy; never re-resolve `latest` after the gate.

### Scenario D — Legacy Consumer Missing from Broker

A consumer still runs in production, yet its team never published Pacts or deployment records.

**Analysis:** The Broker cannot evaluate undeclared dependencies. Supply contract evidence or an alternative policy governing that consumer boundary; never treat missing Pacts as zero consumers.

### Scenario E — Verification Result Bound to Wrong Provider Version

The provider verifier ran the new candidate commit yet published results under the previous build's version.

**Analysis:** The gate can read stale evidence. Propagate the provider version from the exact build identity variable used to tag the artifact/image; record the version in logs and reports.

### Scenario F — Pending Pact Keeps Pipeline Green

The provider mismatches a new Pact marked pending, so the test job does not fail.

**Analysis:** Pending behavior manages feedback rather than proving compatibility `PASS`. Review release policy and ensure Pacts of deployed consumers remain strictly enforced.

### Scenario G — SCC Stub Runner PASSES Yet Provider Not Deployed

Consumer tests pass against a new stub version while production still runs an older provider version.

**Analysis:** Stub tests check the consumer against a simulated artifact. Cross-check provider verification and deployment inventory; never assume production already supports the new behavior.

### Scenario H — Broker Unreachable

`can-i-deploy` cannot connect to the Broker during release.

**Analysis:** The outcome is `UNKNOWN`, not `PASS`. Halt per policy, restore connectivity, or follow an exception workflow with an accountable owner and recorded alternative evidence.

### Scenario I — Deployment Record Written Before Rollout

The deploy job writes the new version to the Broker, then health checks fail and deployment rolls back.

**Analysis:** The Broker reflects false state. Update records to match the version actually running after rollback; preserve failure history of the gate and deployment.

### Scenario J — Two Consumers Deploy Concurrently

`order-service` and `search-service` change versions in the same release wave; the gate runs when only one deployment record has updated.

**Analysis:** Compatibility decisions depend on order and environment state. Define rollout units, record each successful deployment, and re-run the gate for the next candidate against updated state.

## 30. Conclusion

A reliable pre-deployment pipeline connects **consumer Pacts, provider verification, immutable versions, deployment records, and compatibility decisions**. Pact Broker `can-i-deploy` evaluates candidates against consumer versions recorded in an environment; it neither runs tests nor replaces deploy/health checks. Spring Cloud Contract adds generated provider tests and Stub Runner consumer tests, yet stub artifacts require separate artifact-repository management and compatibility evidence.

Publish Pacts and verification results under exact participant versions, run gates before deployment, record deployments only after rollout succeeds, and treat missing evidence as `UNKNOWN`. With Spring Cloud Contract, pin stub versions and archive provider/consumer test reports. When pipelines preserve one artifact identity from verification through deployment, teams catch incompatibilities before rollout and maintain complete traceability for release decisions.

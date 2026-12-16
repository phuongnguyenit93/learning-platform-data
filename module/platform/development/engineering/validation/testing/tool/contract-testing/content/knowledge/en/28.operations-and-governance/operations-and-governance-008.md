# Upgrading Tools and Checking Artifact Compatibility

## 1. Objective and Context

A team may write valid contract tests yet still encounter failures after upgrading tools. For instance, a newer Pact JVM generates a Pact file using a specification version unsupported by an older provider verifier; a newer Spring Cloud Contract Maven plugin alters stub generation; an older Stub Runner fails to read metadata from a newer stub artifact; or Pact Broker is upgraded while pipeline CLIs use incompatible APIs.

Upgrading contract testing tools must therefore be treated as a change impacting the **toolchain**, **artifacts**, and **release workflows** together. Checking whether an application compiles is insufficient. You must verify artifacts produced by the new tool version remain readable, verifiable, and usable by downstream components.

This lesson belongs to the **Operations and Governance** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. The module practices automating contract testing in Java/Spring using Pact, Pact Broker, and Spring Cloud Contract—from consumer interactions to provider verification and stub generation—while managing versioning, data isolation, breaking-change detection, and CI/CD integration.

After this lesson, you will be able to:

1. Inventory tools and artifacts impacted during an upgrade;
2. Distinguish source, binary, wire-format, metadata, and behavioral compatibility;
3. Build a version matrix across producer/consumer/verifier/Stub Runner;
4. Upgrade Pact JVM, Pact Broker, Broker CLI, and Spring Cloud Contract step by step;
5. Test Pact files and stub artifacts using the exact toolchain intended to consume them;
6. Structure CI to detect incompatibilities before publishing or deploying;
7. Plan rollout, rollback, and retain upgrade evidence.

## 2. Why Can Tool Upgrades Break Artifacts?

Contract testing involves multiple independently developed and released components:

~~~text
Consumer source
    |
    v
Pact consumer library
    |
    v
Pact file ----------------------+
    |                           |
    v                           v
Pact Broker                Provider verifier
    |                           |
    +------ selected pact -------+
                                |
                                v
                         Verification result

Provider source
    |
    v
Spring Cloud Contract plugin
    |
    +--> Generated provider tests
    |
    +--> Stub mappings / stub JAR
                 |
                 v
          Stub Runner in consumer tests
~~~

An upgrade can alter:

- How consumer libraries generate Pacts;
- Pact specification versions or serialized matching rules;
- How verifiers interpret interactions and provider states;
- APIs used by CLIs to publish Pacts or query the Broker;
- How SCC plugins parse contract DSLs and generate tests;
- Stub mapping layouts or JAR metadata;
- How Stub Runner locates artifacts and boots stub servers;
- Java, Spring Boot, Spring Cloud, or Maven/Gradle compatibility.

Consequently, an artifact is truly compatible only when every tool reading or executing it supports the corresponding format and semantics.

## 3. Distinguishing Tools, Artifacts, and Runtimes

| Group | Component | Examples |
| --- | --- | --- |
| Authoring tool | Contract creation library | Pact JVM consumer, SCC DSL |
| Build plugin | Compile/generate/verify plugin | Pact plugin, Spring Cloud Contract Maven plugin |
| Registry/Broker | Service storing contracts and results | Pact Broker, Schema Registry if used |
| CLI/API client | Tool calling Broker | Pact Broker CLI, CI integrations |
| Verifier | Provider-checking tool | Pact provider verifier, SCC generated tests |
| Artifact | Exchanged files | Pact JSON, stub JAR, generated test reports |
| Runtime | Execution environment | Java, Spring Boot, Spring Cloud, servlet container |
| Repository | Artifact distribution store | Maven repository, artifact store |

Upgrading Pact JVM does not upgrade Pact Broker. Upgrading the SCC plugin does not mean stub artifacts were regenerated. Upgrading Spring Boot can also impact test runtimes even when contract files remain unchanged.

Identify the exact component being upgraded and every downstream component consuming its output.

## 4. Compatibility Layers to Verify

An artifact can be compatible at one layer yet incompatible at another.

| Layer | Question |
| --- | --- |
| Source compatibility | Does existing source code compile against the new API/library? |
| Binary compatibility | Do compiled classes/JARs run with the new dependency? |
| File-format compatibility | Can new tools read old artifacts and old tools read new artifacts? |
| Protocol/API compatibility | Do CLIs/plugins communicate cleanly with the Broker/API server? |
| Runtime compatibility | Do Java/Spring/containers support the new library version? |
| Behavioral compatibility | Does the same contract yield identical match/verify outcomes as before? |
| Operational compatibility | Do CI, credentials, repositories, networking, and deployment flows still work? |

For example: Pact JSON may still parse cleanly while matcher semantics shift or older verifiers lack support for a new feature. Here file-format parsing succeeds yet behavioral compatibility remains unproven.

## 5. Inventorying the Toolchain Before Upgrading

Before changing versions, record current versions across each service and pipeline.

Example:

| Component | Consumer CI | Provider CI | Broker |
| --- | --- | --- | --- |
| Java | 21 | 21 | Per Broker runtime |
| Spring Boot | 3.x | 3.x | Not applicable |
| Pact JVM | Consumer module version A | Provider module version B | Not applicable |
| Pact Broker | Client calls API only | Client calls API only | Server version C |
| Pact Broker CLI | Version D | Version D | Not applicable |
| Spring Cloud Contract | Stub Runner version E | Plugin/verifier version E | Not applicable |
| Maven | Wrapper version M | Wrapper version M | Not applicable |

Letters A/B/C/D/E/M are placeholders. Record the actual versions in your repositories and environments rather than treating the example table as version recommendations.

Your inventory should capture:

- Direct and transitive dependencies;
- Maven/Gradle plugins;
- Java toolchain;
- Spring Boot and Spring Cloud release trains;
- Pact Broker server and CLI;
- Pact specification versions generated/read;
- SCC contract DSL, generated tests, and stub formats;
- Artifact coordinates and repositories;
- CI images/containers and build caches;
- Supported consumer/provider versions.

## 6. Defining Upgrade Goals and Rationale

Never upgrade merely because a newer version exists. State the objective clearly:

- Patch a security vulnerability;
- Support a newer Java or Spring Boot release;
- Fix verifier or serializer bugs;
- Enable a needed Pact specification feature;
- Improve Broker API or authentication;
- Align SCC with the Spring Cloud release train;
- Remove deprecated dependencies;
- Standardize build plugins and reproducibility.

Tie every goal to acceptance criteria. Example:

~~~text
Goal:
  Upgrade provider verifier library

Reason:
  Current verifier cannot process the pact feature used by consumer CI

Acceptance:
  - Reads existing pact artifacts
  - Verifies current consumer pact set
  - Publishes results to the configured Broker
  - Does not change expected provider behavior
  - Runs on the supported Java/Spring baseline
~~~

If you cannot name the behavior improved or risk mitigated, defer the upgrade and assess first.

## 7. Reading Release Notes and Migration Guides Within Scope

For each component, review:

1. Breaking changes;
2. Deprecated APIs or configuration keys;
3. Java/Spring/Maven/Gradle baselines;
4. Artifact format or default behavior changes;
5. Network/API authentication changes;
6. Plugin goal or lifecycle changes;
7. Test annotations, extensions, or generated code changes;
8. Security fixes and new configuration requirements.

Do not read release notes for only the direct library. Upgrading Spring Boot may mandate updating the Spring Cloud release train; upgrading the SCC plugin may require newer Java/Maven; upgrading Pact JVM may require updating JUnit integration.

Build a before/after table:

| Component | Current | Target | Migration action | Evidence |
| --- | --- | --- | --- | --- |
| Java | Current baseline | Target LTS | Update toolchain and CI image | Build report |
| Pact JVM | Pinned version | Approved version | Align consumer/provider modules | Pact regression |
| Broker CLI | Pinned version | Approved version | Validate CLI/API calls | Broker smoke test |
| SCC plugin | Pinned version | Approved version | Review plugin config and generated tests | Provider test + stub test |

## 8. Avoid Upgrading Multiple Layers Simultaneously Without Fault Isolation

Changing Java, Spring Boot, Pact JVM, Broker CLI, and SCC plugins at once makes build failures hard to diagnose.

A practical sequence:

1. Lock down baselines and sample artifacts;
2. Upgrade Java/build tools if they are prerequisites;
3. Upgrade Pact consumer/provider libraries;
4. Verify Pact formats and verifiers;
5. Upgrade Broker server/CLI under a separate operational plan;
6. Upgrade SCC plugin and Stub Runner;
7. Upgrade Spring Boot/Cloud if needed;
8. Re-run the full compatibility matrix;
9. Roll out across environments.

Order may adjust when release notes mandate specific prerequisites. What matters is keeping each step verifiable and attributable.

## 9. Managing Versions in Maven

Centralized version pinning ensures reproducible dependency sets across consumers and providers.

~~~xml
<properties>
  <java.version>21</java.version>
  <pact.version>REPLACE_WITH_APPROVED_PACT_VERSION</pact.version>
  <spring-cloud-contract.version>REPLACE_WITH_APPROVED_SCC_VERSION</spring-cloud-contract.version>
</properties>

<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>au.com.dius.pact</groupId>
      <artifactId>pact-jvm-consumer-junit5</artifactId>
      <version>REPLACE_WITH_APPROVED_PACT_VERSION</version>
    </dependency>
    <dependency>
      <groupId>au.com.dius.pact</groupId>
      <artifactId>pact-jvm-provider-junit5</artifactId>
      <version>REPLACE_WITH_APPROVED_PACT_VERSION</version>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

This XML snippet illustrates version centralization; exact artifact IDs and BOM strategies must match your chosen Pact JVM release. Never copy placeholder versions/properties into a build without replacing them with organization-approved versions.

For SCC, use the Spring Cloud BOM/release train supported alongside your Spring Boot version. Avoid forcing an SCC plugin version outside the Spring Cloud project compatibility matrix.

## 10. Managing Maven/Gradle Plugins

Test dependencies and build plugins follow separate lifecycles. Upgrading a test dependency does not upgrade a Maven plugin; upgrading a plugin can alter generated sources, test names, stub packaging, or execution phases.

Example SCC Maven plugin:

~~~xml
<plugin>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-contract-maven-plugin</artifactId>
  <version>REPLACE_WITH_APPROVED_SCC_VERSION</version>
  <extensions>true</extensions>
  <configuration>
    <baseClassForTests>
      com.acme.catalog.CatalogContractBase
    </baseClassForTests>
  </configuration>
</plugin>
~~~

After upgrading, verify:

- The plugin resolves the exact target version;
- Goals/execution phases did not shift unexpectedly;
- Contract files are discovered properly;
- Generated tests compile;
- Base classes and test frameworks remain compatible;
- Stub JARs generate with the expected classifier/metadata.

Do not judge plugin upgrades solely by Maven exiting with code 0. Inspect output artifacts and test reports.

## 11. Upgrading the Pact JVM Consumer Library

The Pact consumer library creates Pact files from interactions. When upgrading, inspect:

- DSL APIs and annotations;
- JUnit 4/JUnit 5 integration;
- Generated Pact specification version;
- Matching rules and generators;
- JSON serialization;
- Provider state parameters;
- Plugin/transport support if used;
- Output directory and pacticipant naming behavior.

Several Pact versions support multiple specification versions. Pact V3/V4 offer differing expressiveness; downstream verifiers must support the actual features a Pact uses. Never assume successful JSON generation guarantees older verifiers understand every feature.

### Retaining sample Pacts prior to upgrading

Select a representative Pact set:

- Success interaction;
- Error response;
- Optional field;
- Matching rule;
- Provider state;
- Message or plugin interaction if used by the system.

Save immutable baseline artifacts. After upgrading, generate fresh Pacts and compare:

- Consumer/provider names;
- Pact specification version;
- Request/response structure;
- Matching rules;
- Generators;
- Provider states;
- Metadata.

Differences are not automatically bugs. However, every diff must be explainable, and the provider verifier must read the new artifact.

## 12. Upgrading the Pact Provider Verifier

The provider verifier consumes Pact artifacts and invokes the provider application. When upgrading, verify:

- Can it read all currently published Pact specification versions?
- Does it support matching rules/generators produced by consumers?
- Does it handle provider state setups properly?
- Does it support authentication and target configuration?
- Does it publish verification results to the right Broker?
- Did defaults change for pending Pacts or selectors?
- Did failure handling change for interactions?

Run the new provider verifier against old Pact artifacts first, then against new Pact artifacts. These two checks separate historical-read compatibility from reading outputs of the new consumer library.

If the new verifier passes new Pacts yet fails on supported legacy Pacts, plan a migration or maintain a compatibility window.

## 13. Pact Specification Versions and Broker Compatibility

Pact files are structured artifacts declaring specification versions. Newer consumer libraries can emit features older provider verifiers do not understand.

| Pact producer | Pact format/features | Pact consumer | Check to verify |
| --- | --- | --- | --- |
| Old consumer library | Old format/features | New verifier | New verifier reads legacy artifacts |
| New consumer library | New format/features | New verifier | New toolchain pair operates cleanly |
| New consumer library | New format/features | Old verifier | Can it read them; never assume |
| Old Broker | Stored Pacts/metadata | New CLI | Are API/metadata interactions compatible? |
| New Broker | Stored Pacts/metadata | Old CLI | Does old CLI still work in migration window? |

The Broker stores and serves Pact artifacts; it does not magically teach an under-featured verifier to understand newer Pact specifications. Check consumer libraries, the Broker, and verifiers individually.

## 14. Upgrading the Pact Broker Server

Pact Broker is an operational service with a database, APIs, authentication, webhooks, and historical data. Server upgrades need a dedicated plan:

1. Record server version and deployment config;
2. Review release and migration notes;
3. Back up database and configuration;
4. Test the upgrade on staging with a realistic data copy;
5. Verify logins/tokens and permissions;
6. Publish a test Pact version to the staging Broker;
7. Run provider verification and publish results;
8. Run `can-i-deploy` on test data;
9. Test webhooks, UI/API, and query selectors;
10. Prepare a rollback/restore plan before production upgrade.

Do not merely verify the Broker UI opens. CI typically depends on APIs, token scopes, version endpoints, webhooks, and compatibility queries.

### Broker data is critical operational state

The Broker may hold Pact history, verification results, branch/tag metadata, and deployment records. Backups must include both the database and configuration/secret references needed to restore service. A fresh Broker lacking history can return `unknown` even when application code is unchanged.

## 15. Upgrading Pact Broker CLI and Client Integrations

The CLI acts as a Broker API client. When upgrading the CLI:

- Check CLI version compatibility with the Broker server version;
- Check command names/options;
- Check authentication methods;
- Check exit codes relied upon by pipelines;
- Check JSON output/report formats;
- Check branch/deployment commands;
- Check `can-i-deploy` behavior and environment naming.

Typical pipeline operations:

~~~text
publish pact artifact
record consumer version/branch
verify selected pacts
publish provider verification
query can-i-deploy
record deployment after success
~~~

Option names and exact APIs vary across CLI releases. Pin the CLI version, inspect help/release notes, and run smoke tests against a staging Broker. Never replace a global binary on build agents without version control.

## 16. Upgrading the Spring Cloud Contract Plugin

SCC spans several coupled parts:

- Contract DSL parser;
- Maven/Gradle plugin;
- Contract Verifier;
- Generated provider tests;
- Stub mappings;
- Stub JAR packaging;
- Stub Runner;
- Spring Cloud BOM/release train.

When upgrading, do not merely check whether contract files parse. Compare generated tests and stub artifacts before and after:

| Artifact/output | Check |
| --- | --- |
| Generated test source | Imports, base class, annotations, and assertions |
| Test execution | Generated tests execute against provider app |
| Stub mappings | Request matchers, responses, headers, and bodies |
| Stub JAR | Classifier, internal layout, and metadata |
| Stub Runner | Locates artifact and starts expected mappings |
| Maven metadata | Group, artifact, version, and dependency resolution |

If generated tests change due to a plugin upgrade, review diffs to separate formatting shifts from semantic changes.

## 17. Stub Artifact Compatibility

A stub artifact is downloaded and executed by consumer tests. It typically bundles stub mappings plus metadata for Stub Runner discovery.

Example Maven coordinate:

~~~text
com.acme:catalog-service:5.8.0:stubs
~~~

Compatibility factors:

- `groupId`/`artifactId`/`classifier`;
- Version and repository metadata;
- Internal JAR file layout;
- Stub mapping format;
- Provider/contract metadata;
- Stub Runner version;
- Dynamic port behavior;
- HTTP matching semantics;
- Java/Maven repository access.

Do not assume any SCC Stub Runner version reads stub artifacts generated by any plugin version. Verify with actual consumer tests.

### Never overwrite published artifacts

If stub artifact version `5.8.0` is already published, never rebuild and replace contents under the same version. Consumers might receive mismatched content depending on caches or repository mirrors. Assign a new version or immutable build identity for new artifacts.

## 18. End-to-End Stub Artifact Verification

Workflow:

1. Build the provider using the new SCC plugin version;
2. Run generated provider tests;
3. Package the stub JAR;
4. Inspect the JAR to confirm mappings and metadata exist;
5. Publish to a test Maven repository;
6. Run the intended Stub Runner version in consumer CI;
7. Resolve exact GAV/classifier/version;
8. Obtain dynamic URL/port from `StubFinder`;
9. Call endpoints via the real HTTP client;
10. Assert status, headers, and body.

Example consumer test:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = {"com.acme:catalog-service:5.8.0:stubs"},
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CatalogStubCompatibilityTest {

    @Autowired
    StubFinder stubFinder;

    @Test
    void startsCatalogStub() {
        URL baseUrl = stubFinder.findStubUrl(
            "com.acme", "catalog-service"
        );
        assertNotNull(baseUrl);

        // Configure the real HTTP client with baseUrl.
        // Send a request and assert the contract response.
    }
}
~~~

This illustrates the Stub Runner API; imports and config must match your pinned SCC version. Never hard-code ports. Tests must fetch URLs after stubs start.

## 19. Java, Spring Boot, and Spring Cloud Compatibility

Upgrading contract tooling can entail runtime shifts:

- Java baseline or bytecode target;
- Spring Boot APIs/autoconfiguration;
- Spring Cloud release train;
- JUnit Platform;
- Jackson;
- HTTP clients;
- Servlet/Jakarta namespaces;
- Maven/Gradle versions.

A dependency may compile yet fail at application context startup due to altered autoconfiguration or namespaces.

Build a matrix:

| Java | Spring Boot | Spring Cloud/SCC | Pact JVM | Result |
| --- | --- | --- | --- | --- |
| Current | Current | Current | Current | Baseline |
| Target | Current | Current | Current | Java compatibility |
| Target | Target | Target | Current | Spring/plugin compatibility |
| Target | Target | Target | Target | Full target stack |

You need not test every conceivable permutation. Test the baseline, transitional steps, and target stack, documenting which combinations are supported.

## 20. Artifact Compatibility Matrix

A minimal matrix for an upgrade:

| Artifact producer | Artifact version/format | Reader/consumer | Check |
| --- | --- | --- | --- |
| Old Pact consumer library | Old Pact | New provider verifier | Read and verify old Pacts |
| New Pact consumer library | New Pact | New provider verifier | Read and verify new Pacts |
| New Pact consumer library | New Pact | Old provider verifier | Determine support or migration need |
| Old SCC plugin | Old stub JAR | New Stub Runner | Resolve and start stub |
| New SCC plugin | New stub JAR | New Stub Runner | Resolve and start stub |
| New SCC plugin | New stub JAR | Old Stub Runner | Check compatibility window |
| New Broker server | New Broker API | Pinned CLI/CI clients | Publish, verify, `can-i-deploy` |

Matrices must reflect real tool versions. Never mark PASS simply because files exist or JARs download; execute readers/verifiers against artifacts.

## 21. Regression Testing with Sample Artifacts

Maintain a versioned sample artifact suite:

- Pact success interaction;
- Pact error interaction;
- Pact with matching rules;
- Pact message interaction if applicable;
- SCC stub JAR;
- Generated provider test report;
- Schema/contract metadata if used by the project.

For each upgrade:

1. Read old artifacts with the new toolchain;
2. Generate new artifacts with the new toolchain;
3. Read new artifacts with the target toolchain;
4. Compare semantics;
5. Run provider/consumer regressions;
6. Save reports and digests.

Sample artifacts must contain no production data or secrets. Use synthetic fixtures and stable values.

## 22. Comparing Artifacts Before and After Upgrades

Raw file diffs introduce noise from JSON key order, timestamps, generated metadata, or file mtimes. Compare structurally and semantically:

### Pact

- Consumer/provider identities;
- Pact specification version;
- Request method/path/query/headers/body;
- Response status/headers/body;
- Matching rules;
- Generators;
- Provider states;
- Metadata and plugins.

### SCC stub

- Request method/path/query/headers/body matchers;
- Response status/headers/body;
- Priority/ordering if present;
- Mapping metadata;
- Artifact coordinates;
- Stub Runner behavior.

### Build metadata

- Source revision;
- Dependency versions;
- Plugin versions;
- Artifact digests;
- Build environment.

If diffs show only metadata timestamp changes, behavior may be unaffected. If a matching rule shifts from a type matcher to an equality matcher, that semantic shift requires review.

## 23. Separating File Compatibility Checks from Behavioral Checks

Two distinct questions:

1. Can the tool read/parse the artifact?
2. When executing that artifact, are contract outcomes correct?

For example, Stub Runner may download a JAR and load mappings, yet a request matcher fails to match the consumer's URL. Similarly, the provider verifier may parse Pact JSON while provider interactions still fail.

| Check | Proves | Does not prove |
| --- | --- | --- |
| JAR resolves | Repository and coordinates work | Stub responses are correct |
| Pact parses | Verifier can read structure | Provider satisfies interaction |
| Generated tests compile | Code generation and compile work | Runtime behavior is right |
| Provider verification passes | Provider satisfies selected Pacts | All consumers/versions are compatible |
| `can-i-deploy` allowed | Broker policy and evidence permit target scope | Production rollout is guaranteed bug-free |

Each layer requires its own evidence.

## 24. Staged Upgrade Workflow

A safe workflow:

### Phase A — baseline

1. Record toolchain inventory;
2. Select representative Pact and stub artifacts;
3. Save current consumer/provider test outcomes;
4. Record Broker version, CLI version, selectors, and deployment state;
5. Record artifact digests and build revisions.

### Phase B — trial

1. Create an upgrade branch;
2. Update one directly coupled version group;
3. Build and run tests;
4. Generate new artifacts;
5. Read old artifacts with the new reader;
6. Read new artifacts with the target reader;
7. Run regressions against staging Broker/repositories.

### Phase C — rollout

1. Publish the new toolchain to experimental CI;
2. Run in parallel with old pipelines if needed;
3. Compare artifacts and verification outcomes;
4. Migrate one service/consumer group first;
5. Monitor parse/verify/stub resolution errors;
6. Expand to providers and remaining services.

### Phase D — closing migration

1. Confirm no builds remain on the legacy toolchain beyond the support window;
2. Update version catalogs and documentation;
3. Remove temporary configuration;
4. Archive migration reports;
5. Confirm rollback paths are no longer needed or are superseded.

## 25. Dual-Run and Canarying for Toolchains

For high-risk upgrades, run old and new pipelines in parallel against identical source revisions and fixtures.

~~~text
Same source revision
       |
       +--> Old toolchain --> old pact/stub/report
       |
       +--> New toolchain --> new pact/stub/report
                              |
                              v
                       Compare semantics
~~~

Compare:

- Build pass/fail;
- Artifact formats;
- Pact specification versions;
- Provider verification outcomes;
- Stub mapping behavior;
- Runtime duration and resource consumption;
- Broker API responses;
- Exit codes and deployment decisions.

Canaries can start with a non-critical consumer/provider or a CI branch. Never use canaries to skip compatibility checks with production consumers.

## 26. CI Pipeline for Artifact Compatibility

~~~mermaid
flowchart TD
    A["Resolve pinned toolchain"] --> B["Build with target Java/Spring"]
    B --> C["Read previous Pact artifacts"]
    C --> D["Generate new Pact artifacts"]
    D --> E["Verify provider with target verifier"]
    E --> F["Generate SCC tests and stub JAR"]
    F --> G["Run Stub Runner compatibility tests"]
    G --> H["Publish reports and immutable artifacts"]
    H --> I["Check Broker/API and deployment gate"]
    I --> J["Approve staged rollout"]
~~~

CI should fail when:

- Artifacts fail to parse;
- Readers/verifiers lack support for required formats;
- Generated tests fail to compile/run;
- Provider verification fails;
- Stub Runner fails to resolve or requests mismatch;
- Broker publish/verification APIs fail;
- Versions/digests mismatch deployed builds.

Warnings suit non-semantic metadata changes, provided they are reviewed and documented. Never downgrade all errors to warnings merely to force pipelines green.

## 27. Ensuring Artifact Immutability and Provenance

Every artifact should carry:

- Application/service;
- Source revision;
- Toolchain versions;
- Build ID;
- Artifact coordinates;
- Artifact digest;
- Contract/Pact version;
- Creation timestamp;
- Test report reference.

Never overwrite Pact/stub artifacts under an existing version when contents change. Immutable artifacts keep rollbacks, caches, and audits reliable.

Example metadata:

~~~json
{
  "service": "catalog-service",
  "sourceRevision": "91bc7e0",
  "buildId": "1842",
  "sccPluginVersion": "approved-version",
  "stubCoordinate": "com.acme:catalog-service:5.8.0:stubs",
  "artifactDigest": "sha256:example",
  "verification": "passed"
}
~~~

Version values in this example are illustrative. Use actual build versions and digests.

## 28. Toolchain Rollback vs. Artifact Rollback

Rolling back a toolchain differs from rolling back an application:

- Toolchain rollback: revert to older Pact/SCC/CLI/plugin versions;
- Artifact rollback: re-use previously published Pact/stub artifacts;
- Application rollback: redeploy older service binaries/containers;
- Broker rollback: restore server/database/config per backups and migration plans.

Some Broker upgrades run database migrations that cannot downgrade simply by swapping container images. Check rollback/restore support prior to production upgrades.

If a new toolchain already published new artifacts, you need not delete them immediately. Keep both versions and pin consumers/providers to compatible artifact versions during the migration window.

## 29. Security and Supply Chain During Upgrades

CI tooling accesses source code, artifact repositories, Broker tokens, and sometimes environment secrets. When upgrading dependencies/plugins, check:

- Artifacts originate from trusted repositories;
- Dependency/plugin versions are pinned;
- Checksums/signatures adhere to organizational policy;
- Uncontrolled snapshot dependencies do not enter release builds;
- Broker tokens hold least-privilege scopes;
- Secrets never print to logs;
- Maven/Gradle settings do not commit credentials to Git;
- Build images and plugins run without excessive privileges;
- Dependency vulnerability scans and license policies apply.

Never download an unapproved CLI binary from an untrusted source merely because it fixes a build error. Use organization-controlled repositories and tool installation paths.

## 30. Post-Upgrade Observability

After rollout, monitor:

- Pact publish success rate;
- Provider verification pass/fail/unknown rates;
- Verifier execution duration;
- Stub Runner resolution failure rate;
- Build failures tied to generated tests;
- Broker API errors and latency;
- Consumer deserialization/HTTP integration errors;
- `can-i-deploy` unknowns or denials;
- Artifact repository download failures.

An upgrade is stable only after pipelines and service consumers operate across multiple build/release cycles, not just one smoke test.

## 31. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Verifier fails to parse new Pact | Unsupported Pact spec feature | Check Pact specification version and verifier support |
| Old Pact fails verification post-upgrade | Reader regression or altered matching behavior | Run old artifact on old/new verifiers and diff reports |
| Broker publish throws API error | CLI/server API mismatch or auth issue | Check server/CLI versions, tokens, and endpoints |
| `can-i-deploy` output shifts unexpectedly | Selector or deployment metadata changed | Inspect selected versions and Broker records |
| SCC generated tests fail to compile | Plugin, Spring/JUnit/API incompatibility | Inspect generated sources and dependency trees |
| Stub JAR downloads yet requests fail to match | Altered mapping semantics or URLs | Send HTTP requests through Stub Runner and inspect mismatch |
| Stub Runner cannot locate artifact | Wrong GAV/classifier/repository | Check Maven coordinates and metadata |
| Passes locally, fails in CI | Differing Java/Maven/plugin or repository | Compare toolchain inventory and build images |
| Same version holds differing contents | Version overwritten | Assign new version and immutable digest |
| Provider verifies green yet deploy breaks | Deployed artifact differs from verified build | Compare participant version and artifact digest |
| Upgraded Broker lost history | Incomplete database migration/restore | Inspect backups, migrations, and deployment records |
| Consumer fails after Jackson upgrade | Altered serialization/deserialization behavior | Run wire-format regressions with representative payloads |

## 32. Practical Example: Upgrading the Pact Verifier

Suppose consumer CI just upgraded Pact JVM and began emitting Pacts using a new feature. Provider CI still uses an older verifier.

### Current state

~~~text
Consumer library: new
Pact artifact: new specification/features
Provider verifier: old
Pact Broker: unchanged
~~~

Consumer tests pass and publish cleanly. Provider verification fails before sending any request to the application because the verifier lacks support for the Pact feature.

### Resolution

1. Confirm whether failure occurred during Pact parsing/interpretation or provider response mismatch;
2. Read verifier release notes and compatibility matrix;
3. Upgrade the provider verifier in an experimental branch;
4. Run the new verifier against supported legacy Pact artifacts;
5. Run the new verifier against the new Pact;
6. Publish verification results under the new provider build version;
7. Run `can-i-deploy` with real consumer/provider versions;
8. Roll out the new verifier to provider CI.

Never modify the provider API to work around a verifier parser error. Identify which layer failed before touching contracts.

## 33. Practical Example: Upgrading the SCC Plugin and Stub Runner

Suppose `catalog-service` upgrades its Spring Cloud Contract plugin. Provider generated tests pass and the stub JAR publishes, yet `order-service` on an older Stub Runner fails to find mappings.

Layer-by-layer investigation:

1. Confirm stub JAR was built with the right classifier;
2. Check artifact coordinates and Maven metadata;
3. Inspect internal JAR layout;
4. Check whether the Stub Runner version supports the new layout/metadata;
5. Run consumer tests with the target Stub Runner version;
6. Send HTTP requests and verify matching behavior;
7. If necessary, upgrade Stub Runner together or maintain compatible artifact formats during the migration window.

Passing generated provider tests proves only that the provider meets the SCC contract. It does not prove consumers can download and execute the stub artifact.

## 34. Acceptance Criteria for an Upgrade

A contract toolchain upgrade is complete only with evidence across:

| Item | Criterion |
| --- | --- |
| Inventory | Current/target versions fully recorded |
| Migration review | Breaking changes and prerequisites addressed |
| Build | Java/Spring/Maven/Gradle builds succeed |
| Old Pact artifacts | Target verifier reads and processes supported legacy artifacts |
| New Pact artifacts | Target verifier reads and verifies new artifacts |
| Broker | Publish, verify, selectors, and `can-i-deploy` operate cleanly |
| SCC | Generated tests execute and stub JAR builds |
| Stub Runner | Consumers download and invoke stub artifacts cleanly |
| Provenance | Version, branch, commit, build, and digest link accurately |
| Rollback | Path exists to revert to prior toolchain/artifacts |
| Security | Credentials and dependency sources comply with policy |
| Observability | Metrics/logs detect post-rollout errors |

Never mark PASS merely because dependencies resolved.

## 35. Pre- and Post-Upgrade Checklist

### Before upgrading

- [ ] Record toolchain inventory and current versions.
- [ ] Define goals and acceptance criteria.
- [ ] Read release notes/migration guides per component.
- [ ] Verify Java, Spring Boot, Spring Cloud, and build tool compatibility.
- [ ] Select immutable sample Pact/stub artifacts.
- [ ] Record Broker server/CLI versions and selector policies.
- [ ] Back up Broker database/configuration if upgrading server.
- [ ] Identify supported consumer/provider versions.
- [ ] Prepare staging environment and rollback plan.

### During upgrading

- [ ] Upgrade coupled dependency groups incrementally.
- [ ] Pin dependency and plugin versions.
- [ ] Build using target Java/Spring.
- [ ] Verify reading legacy artifacts.
- [ ] Generate and verify new artifacts.
- [ ] Run Pact consumer/provider regressions.
- [ ] Run SCC generated tests.
- [ ] Test stub JARs via Stub Runner.
- [ ] Test Broker publish/verification/`can-i-deploy`.
- [ ] Compare artifact semantics before/after.

### After upgrading

- [ ] Publish immutable artifacts with new versions.
- [ ] Record provenance and digests.
- [ ] Roll out canary/staged by service.
- [ ] Monitor verification, Broker, and stub resolution metrics.
- [ ] Confirm deployed artifacts match verified builds.
- [ ] Update version catalogs and documentation.
- [ ] Close migration window and remove temporary configs.
- [ ] Retain reports and rollback evidence.

## 36. Exercise: Evaluating an Artifact Matrix

A team prepares a toolchain upgrade with this matrix:

| Artifact | Producer | Current reader | Target reader | Initial outcome |
| --- | --- | --- | --- | --- |
| Old Pact JSON | Pact JVM A | Verifier B | Verifier C | Untested |
| New Pact JSON | Pact JVM C | Verifier B | Verifier C | Verifier B lacks feature support |
| Old SCC stub | Plugin D | Stub Runner E | Stub Runner F | Untested |
| New SCC stub | Plugin F | Stub Runner E | Stub Runner F | Stub Runner E fails to resolve metadata |

### Task A — identify needed migrations

**Guided answer:** Test Verifier C reading both old and new Pact JSON; do not roll out consumer Pact JVM C while provider verification remains on B if B lacks feature support. Test Stub Runner F reading both old and new stubs; do not assume E can read new metadata produced by Plugin F.

### Task B — identify artifacts to regenerate

Generate new Pacts using Pact JVM C while keeping old Pacts as regression inputs. Build new stubs using Plugin F while keeping old stubs to test backward consumption. Never overwrite old artifacts under existing versions.

### Task C — rollout decision

Run Verifier C and Stub Runner F in staging CI first. Once the matrix passes, upgrade provider/consumer pipelines per service, then monitor the Broker and artifact repository.

### Task D — evidence to retain

Save tool versions, source revisions, artifact digests, compatibility test reports, Broker verification references, stub coordinates, and deployment decisions. Clearly mark end-of-support legacy combinations so they are not reused accidentally.

## 37. Exercise: Distinguishing Tool Bugs from Contract Violations

Provider verification fails. Logs show:

~~~text
Could not parse interaction matching rule
No HTTP request was sent to provider
~~~

This signals an error at the verifier/artifact compatibility layer, not proof the provider API violated the contract. Inspect Pact specification, matching rules, and verifier version.

If logs show:

~~~text
Request sent: GET /api/products/SKU-123
Expected status: 200
Actual status: 404
~~~

then the verifier executed the interaction and detected a behavioral mismatch. Investigate provider states, fixtures, and application responses.

**Lesson:** read where pipelines fail before editing APIs or contracts. Parser failures and interaction mismatches demand different remedies.

## 38. Summary

**Upgrading contract testing tools is a compatibility problem spanning artifact producers, artifact formats, readers/verifiers, and runtimes.** Pact consumer libraries produce Pacts; provider verifiers read and execute Pacts; Pact Broker stores versions, verifications, and deployment evidence; SCC plugins produce generated tests and stub artifacts; Stub Runner consumes stubs in consumer tests. Every link must be tested with real artifacts.

~~~text
Inventory current toolchain
          |
          v
Review target versions and migration notes
          |
          v
Keep immutable old Pact/stub artifacts
          |
          v
Build with target toolchain
          |
          v
Read old artifacts + generate new artifacts
          |
          v
Verify provider / run Stub Runner
          |
          v
Check Broker API and compatibility decisions
          |
          v
Roll out in stages and monitor
          |
          v
Record provenance, digest and migration evidence
~~~

Three principles to remember:

1. **Test artifacts in both directions.** New tools must read supported legacy artifacts; target readers/verifiers must read new artifacts.
2. **Separate parsing from behavior.** Successful parsing does not prove providers pass; downloading a stub does not prove requests match.
3. **Preserve immutable versions and provenance.** Link source revisions, toolchains, builds, artifact digests, and deployments so release decisions stay traceable.

With inventories, compatibility matrices, regression artifacts, CI gates, and rollback plans, Java/Spring teams can upgrade Pact, Pact Broker, Spring Cloud Contract, and Stub Runner under control while keeping compatibility evidence intact throughout development and deployment.

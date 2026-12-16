# Fetching Stubs from Maven Repositories, Nexus, or Artifactory

## Lesson objectives

In Spring Cloud Contract, a provider can generate stubs from contract sources and publish them as a versioned artifact. Consumers use **Stub Runner** to download the artifact from a Maven repository and start an HTTP stub server during tests. This lets consumers test their clients and adapters against provider-published contracts without crafting WireMock mappings by hand or starting the live provider on every test run.

To make this workflow reliable, you must understand artifact coordinates, classifiers, repository endpoints, release/snapshot versions, authentication, caching, and download modes. A single Nexus or Artifactory URL is not enough to guarantee the right stub loads: the repository must contain the right artifact, metadata must be consistent, and the consumer must request the right version.

This lesson belongs to the **Stub Runner** chapter of module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. The module covers Java/Spring contract testing automation with Pact, Pact Broker, and Spring Cloud Contract, from consumer interactions to provider verification, stub generation, data isolation, and CI/CD integration.

After this lesson, you will be able to:

- Explain how stub artifacts are built by Spring Cloud Contract and distributed through Maven repositories.
- Distinguish standard Maven coordinates from stub artifacts carrying a classifier.
- Configure producers to publish stubs to Nexus or Artifactory.
- Configure consumers to use Stub Runner in REMOTE mode and download the exact version.
- Choose releases, snapshots, fixed versions, or dynamic versions by purpose.
- Manage repository URLs, credentials, proxies, caches, and permissions in CI.
- Diagnose missing artifacts, wrong classifiers, metadata errors, authentication failures, and stale caches.
- Keep provider verification as independent evidence without confusing consumer tests with real provider verification.
- Design promotion, retention, and traceability workflows for stub artifacts.

## 1. What is a stub artifact and what is it used for?

Suppose there are two services:

- **Pricing Service** is the provider, exposing an API to fetch product prices.
- **Checkout Service** is the consumer, calling Pricing over HTTP.

Pricing owns Spring Cloud Contract sources describing requests and responses. The Spring Cloud Contract plugin can generate:

1. Provider-side tests to verify the Pricing implementation.
2. Stub mappings to simulate responses the consumer may receive.

Stub mappings are packaged into an artifact publishable to a Maven-compatible repository. Checkout uses **Spring Cloud Contract Stub Runner** to download the artifact, start a stub server, and point its HTTP client to that server.

~~~text
Pricing Service repository
  Contract source
      |
      v
  Spring Cloud Contract plugin
      |
      +--> Generated provider tests
      |       |
      |       v
      |   Verify Pricing implementation
      |
      +--> Stub mappings
              |
              v
       Stub artifact (classifier: stubs)
              |
              v
       Maven repository manager
        Nexus / Artifactory
              |
              v
Checkout Service tests
  Stub Runner downloads artifact
              |
              v
  Local HTTP stub server
              |
              v
  Checkout HTTP client test
~~~

A stub artifact is a **versioned simulation of contract behavior**. It is not a running Pricing service, contains no real business logic, and does not prove that Pricing's database or repositories work properly.

### 1.1. Why distribute stubs through a repository?

A centralized repository provides several benefits:

- Providers publish stubs versioned alongside contracts and builds.
- Consumers fetch the exact artifact via Maven coordinates.
- Multiple consumers can share the same contract artifact.
- CI reuses immutable versions rather than copying mapping files around.
- Publish/read permissions, retention, and auditing can be enforced.
- Artifacts can be promoted across repositories or repository groups per policy.

Storing stubs in Nexus or Artifactory leverages your organization's standard artifact distribution infrastructure. Still, stub quality depends on contract sources and provider verification.

## 2. Understanding stub Maven coordinates

Maven artifacts are normally identified by:

~~~text
groupId:artifactId:version[:classifier][:type]
~~~

Example:

~~~text
com.acme.pricing:pricing-service:1.4.2
~~~

These are the coordinates of the primary artifact, such as the application JAR or POM. Stub Runner needs the **stub artifact**, normally distinguished by classifier **stubs**:

~~~text
com.acme.pricing:pricing-service:1.4.2:stubs
~~~

When specifying a port for Stub Runner, the typical ID format is:

~~~text
groupId:artifactId:version:classifier:port
~~~

Example:

~~~text
com.acme.pricing:pricing-service:1.4.2:stubs:8080
~~~

Meaning of each part:

| Component | Example | Meaning |
| --- | --- | --- |
| groupId | com.acme.pricing | Organization/team namespace |
| artifactId | pricing-service | Provider artifact name |
| version | 1.4.2 | Stub version to download |
| classifier | stubs | Selects the stub artifact rather than the primary artifact |
| port | 8080 | HTTP port Stub Runner uses for the stub server in this example |

Component order matters greatly. Omitting the classifier or placing the port in the version position causes Stub Runner to fetch the wrong artifact or fail to download.

### 2.1. Primary artifact vs. stub artifact have different contents

In the repository, you might find:

~~~text
pricing-service-1.4.2.jar
pricing-service-1.4.2.pom
pricing-service-1.4.2-stubs.jar
~~~

Exact filenames may vary by packaging and plugin configuration, but the Maven semantics are:

- Primary artifact holds the provider application/library.
- POM describes coordinates and dependency metadata.
- Classifier **stubs** artifact holds the mappings required by Stub Runner.

Never download the application JAR and rename it with a `-stubs` suffix. Stub Runner expects the artifact layout produced by Spring Cloud Contract.

### 2.2. Versions must represent exact contracts

A stub version should correspond to a specific contract/provider state. Example:

~~~text
pricing-service:1.4.2:stubs
~~~

Never overwrite a version with different contents after Checkout starts using it. If mappings change under the same version, one consumer CI worker may read an old copy from cache while another downloads the new copy from the repository.

Key principles:

- Release versions are immutable.
- Snapshots are strictly for controlled development workflows.
- Meaningful contract changes require a new version/build identity per policy.
- Record commit SHAs or build metadata to trace the source that generated the stub.

## 3. What roles do Nexus and Artifactory play?

**Nexus Repository Manager** and **JFrog Artifactory** can manage Maven repositories hosting artifacts. Spring Cloud Contract Stub Runner downloads stubs from a Maven-compatible repository endpoint; it does not care which product backs it as long as the endpoint and repository metadata comply with what the downloader expects.

A typical repository model includes:

| Repository role | Purpose | Who uses it |
| --- | --- | --- |
| Hosted/local releases | Stores immutable release artifacts | Producer publishes; consumer reads |
| Hosted/local snapshots | Stores snapshot builds | Producer publishes snapshots; CI/dev reads |
| Group/virtual repository | Aggregates multiple repositories under one URL | Consumer reads through a single endpoint |
| Proxy/remote repository | Caches artifacts from upstream repositories | Repository manager and consumers |

Exact naming differs between Nexus and Artifactory:

- Nexus typically has hosted repositories for releases/snapshots, group repositories for aggregation, and proxy repositories for upstream caching.
- Artifactory typically has local repositories, remote repositories, and virtual repositories.
- Consumers should normally target a stable centrally managed **read endpoint** (group/virtual).
- Producers publish to a **write endpoint** of the hosted/local repository matching the version type.

Do not use the web admin UI URL instead of the Maven repository URL. The URL must be the Maven repository endpoint exposing the `groupId/artifactId/version` directory hierarchy.

### 3.1. Choosing the right repository endpoint

Illustrative examples:

~~~text
Nexus releases:
https://nexus.example.test/repository/maven-releases/

Nexus snapshots:
https://nexus.example.test/repository/maven-snapshots/

Nexus group:
https://nexus.example.test/repository/maven-public/

Artifactory virtual:
https://artifactory.example.test/artifactory/maven-virtual/
~~~

These URLs only illustrate structure; real endpoints are managed by your organization. Never copy example domains into live projects.

Distinguish clearly:

- Producers deploy stubs to a hosted/local release or snapshot repository.
- Consumers download stubs from a group/virtual repository with read permissions.
- Repository managers can proxy or group sources, provided they allow the required classifiers, types, and metadata.
- If consumers read from a repository group while producers publish to a repository excluded from that group, the artifact will not appear at the consumer endpoint.

### 3.2. Do not mix release and snapshot repositories

Many organizations separate snapshots and releases to enforce distinct policies:

- Release repositories reject redeploying the same version.
- Snapshot repositories allow metadata pointing to timestamped snapshot builds.
- Group/virtual repositories may combine both, though resolution order can matter.

If a consumer requests **1.5.0-SNAPSHOT**, the read endpoint must include the snapshot repository. If it requests **1.4.2**, the endpoint must contain the corresponding release artifact.

## 4. Producer: generating and publishing stub artifacts

In the Pricing project, contract sources sit in the directory configured by the Spring Cloud Contract plugin. The plugin generates tests and stubs from those contracts.

Illustrative Maven plugin configuration:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-contract-maven-plugin</artifactId>
      <version>PROJECT_SCC_VERSION</version>
      <extensions>true</extensions>
      <configuration>
        <baseClassForTests>
          com.acme.pricing.contract.BaseContractTest
        </baseClassForTests>
        <testMode>MOCKMVC</testMode>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

`PROJECT_SCC_VERSION` is a placeholder; replace it with the version compatible with your project's Spring Boot/Spring Cloud release train and dependency management. Actual plugin config must follow the guide for your version. Test mode affects only how generated provider tests execute, not the meaning of publishing the stub artifact.

### 4.1. Declaring where to deploy artifacts

In Maven, producers configure `distributionManagement`:

~~~xml
<distributionManagement>
  <repository>
    <id>company-releases</id>
    <url>https://nexus.example.test/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>company-snapshots</id>
    <url>https://nexus.example.test/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

The IDs must match corresponding `<server>` entries in Maven settings when deploy requires authentication. With Artifactory, URLs point to the appropriate local repository or organization deploy endpoint.

Example settings entry (never placing secrets directly in the POM):

~~~xml
<settings>
  <servers>
    <server>
      <id>company-releases</id>
      <username>CI_REPOSITORY_USER</username>
      <password>INJECTED_SECRET</password>
    </server>
    <server>
      <id>company-snapshots</id>
      <username>CI_REPOSITORY_USER</username>
      <password>INJECTED_SECRET</password>
    </server>
  </servers>
</settings>
~~~

`CI_REPOSITORY_USER` and `INJECTED_SECRET` are illustrative placeholders. In CI, inject credentials via secret stores, masked variables, or organization-approved encrypted Maven settings. Never commit passwords, access tokens, or settings containing credentials to source repositories.

### 4.2. Building and deploying stubs

A typical producer workflow:

~~~text
1. Checkout provider commit.
2. Resolve dependencies/plugin versions.
3. Compile provider.
4. Generate contract tests and stubs.
5. Run generated provider tests.
6. Run required unit/integration tests.
7. Package application and stub artifact.
8. Deploy artifacts to the selected Maven repository.
9. Record coordinates, commit SHA and build URL.
~~~

Maven command commonly run in CI:

~~~bash
mvn clean deploy
~~~

This runs the lifecycle through the `deploy` phase, but publishes the stub classifier only if the project's Spring Cloud Contract plugin/packaging setup actually generates and attaches the stub artifact. After the build, inspect deployment logs or the repository artifact listing to confirm the `stubs` classifier was uploaded. Never treat publication of the POM/application JAR as proof that the stub JAR exists too.

### 4.3. Provider tests must PASS before publishing stubs

Stubs are generated from contract sources, yet the provider implementation might fail to follow those sources. Publishing stubs before generated provider tests succeed lets consumers test against idealized behavior the live provider does not satisfy.

Release pipelines should:

- Generate provider tests.
- Run them against the real implementation and appropriate provider states.
- Fail the build if contract verification fails.
- Publish release stubs only after required checks PASS.
- Tie the artifact to the exact tested provider version/commit.

During active development, snapshot stubs may be published per policy for consumer experimentation. Never confuse snapshot availability with approved release compatibility.

## 5. Consumer: downloading stubs with Stub Runner in REMOTE mode

In the Checkout project, add the Spring Cloud Contract Stub Runner dependency matching the application's Spring Cloud version. The dependency is normally managed through the Spring Cloud dependency BOM or project dependency management.

Illustrative Maven dependency:

~~~xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-contract-stub-runner</artifactId>
  <scope>test</scope>
</dependency>
~~~

Stub Runner can be configured to resolve stub artifacts from a remote repository:

~~~yaml
stubrunner:
  ids: "com.acme.pricing:pricing-service:1.4.2:stubs:8080"
  stubs-mode: REMOTE
  repository-root: "https://nexus.example.test/repository/maven-public/"
~~~

Where:

- `ids` specifies stub artifact coordinates and port.
- `stubs-mode` REMOTE directs Stub Runner to download stubs from a remote repository.
- `repository-root` is the Maven repository root used by the downloader to locate artifacts.

Exact property names and binding rules may vary across Spring Cloud Contract release trains. Confirm property prefixes, defaults, and credential configuration for your project's version. Never assume Maven's dependency `<repositories>` automatically become the endpoint Stub Runner's downloader uses.

### 5.1. Configuring in tests via annotation

Annotation example:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.acme.pricing:pricing-service:1.4.2:stubs:8080",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE,
    repositoryRoot = "https://nexus.example.test/repository/maven-public/"
)
class CheckoutPricingClientIT {

    @Autowired
    PricingClient pricingClient;

    @Test
    void readsPriceFromPricingStub() {
        PriceResponse response = pricingClient.getPrice("sku-42");

        assertThat(response.priceMinor()).isEqualTo(199000L);
        assertThat(response.currency()).isEqualTo("VND");
    }
}
~~~

This is a skeleton example; package/import names, property support, and annotation attributes must match your Stub Runner version. If an annotation version lacks a given attribute, configure it via application or test properties per that version's docs.

The essential rule is that the test calls Checkout's **real `PricingClient`**. Stub Runner only replaces the Pricing HTTP endpoint with a stub server. Mocking `PricingClient` itself defeats testing the HTTP adapter and wastes the stub setup.

### 5.2. Using dynamic ports when fixed ports are unnecessary

Fixed ports like 8080 collide easily when multiple tests run in parallel or multiple CI workers share a host. Stub Runner supports dynamic port allocation depending on version and ID format. With dynamic ports, consumer tests must retrieve the allocated port from Stub Runner instead of hardcoding URLs.

Conceptual example:

~~~java
@StubRunnerPort("pricing-service")
int pricingPort;
~~~

Artifact/port mapping names and injection must match your Stub Runner version. Alternatively, assign distinct ports per CI job or use dynamic ports when supported by the test framework. Avoid multiple suites binding the same fixed port on the same agent.

## 6. Configuring the remote repository root

Stub Runner needs to know where to find artifacts. In enterprise setups, the repository root is usually a Maven group/virtual endpoint aggregating multiple repositories.

~~~yaml
stubrunner:
  ids:
    - com.acme.pricing:pricing-service:1.4.2:stubs:8080
    - com.acme.inventory:inventory-service:2.1.0:stubs:8081
  stubs-mode: REMOTE
  repository-root: https://artifactory.example.test/artifactory/maven-virtual/
~~~

A single repository root can serve multiple stubs if all artifacts resolve from that endpoint. If one stub lives in a separate repository excluded from the group/virtual repo, adjust the endpoint or update the repository manager group.

### 6.1. Repository root differs from Maven project repositories

Do not confuse:

- `<repositories>` in POM: used by Maven to resolve project dependencies.
- `<distributionManagement>`: used by Maven to deploy project artifacts.
- `stubrunner.repository-root`: where Stub Runner's downloader looks for stub artifacts in remote mode.

A project may use the same URL for all three, but it must be configured explicitly. Do not assume Stub Runner automatically reads every POM `<repository>` or applies all `settings.xml` rules identically to Maven's dependency resolver.

### 6.2. Using group/virtual repositories for consumers

~~~text
Checkout tests
   |
   v
Nexus group / Artifactory virtual
   |
   +--> pricing releases
   +--> pricing snapshots (if policy allows)
   +--> inventory releases
   +--> shared stubs
~~~

Benefits:

- Consumers do not need to track individual hosted/local repositories.
- Repository admins can reorganize backends without editing every consumer.
- Uniform read permissions can be applied centrally.
- Proxying/caching for CI agents is straightforward to configure.

Verify that the group/virtual repository actually includes the repo where classified stubs are published and enforces no rule blocking `stubs` classifiers or types.

## 7. Authentication and security when downloading from Nexus/Artifactory

Stub artifacts are rarely public. Stub Runner's downloader needs credentials if the repository requires authentication.

Core principles:

1. Create a service account with **read-only** access to stub repositories for consumer CI.
2. Use a separate account with deploy permissions for producer CI.
3. Inject usernames/passwords/tokens from the CI secret store.
4. Never place credentials in contracts, source code, annotation literals, or logs.
5. Enforce TLS and proper certificate trust.
6. Rotate credentials per organizational policy.
7. Never use repository admin accounts for test jobs.
8. Restrict snapshot/release read access as needed.

### 7.1. Is Maven `settings.xml` used automatically?

Maven `settings.xml` stores server credentials keyed by repository ID for Maven deploys and dependency resolution. However, Stub Runner's downloader has its own mechanisms, and auth configuration depends on version, downloader implementation, and project integration.

Therefore:

- Never assume adding a `<server>` entry to `settings.xml` makes every Stub Runner version use those credentials automatically.
- Check docs for your running version regarding Stub Runner `username`/`password`, repository authentication, or equivalent mechanisms.
- If the downloader supports `username`/`password` properties, inject them from runtime secrets.
- If your project uses repository manager-specific credential mechanisms, confirm downloader support and test against a protected artifact.
- Never log `Authorization` headers, tokens, or settings containing secrets.

Conceptual property setup (verify exact keys with your version):

~~~yaml
stubrunner:
  username: ENV_STUB_REPOSITORY_USER
  password: ENV_STUB_REPOSITORY_TOKEN
~~~

Environment variables must be injected by CI. Never commit real values into YAML.

### 7.2. Read and write permissions should be separated

| Identity | Permissions | Used by |
| --- | --- | --- |
| Producer CI | Deploy release/snapshot stubs per policy | Pricing build |
| Consumer CI | Read stub artifacts | Checkout tests |
| Local developer | Read permitted artifacts | Developer workstation |
| Repository admin | Manage repos/permissions | Platform team |

Never share a single credential with deploy and broad read/write privileges across consumer jobs. If a consumer test job is compromised, a read-only token limits blast radius.

## 8. Choosing releases, snapshots, and dynamic versions

Stub Runner must know which version to download. Three options are common.

### 8.1. Fixed release version

~~~yaml
stubrunner:
  ids: "com.acme.pricing:pricing-service:1.4.2:stubs:8080"
  stubs-mode: REMOTE
~~~

Pros:

- Reproducible.
- Easily traceable to a provider build.
- Ideal for stable CI and release verification.

Con: consumers must bump the version to test newer contracts.

### 8.2. Snapshot version

~~~yaml
stubrunner:
  ids: "com.acme.pricing:pricing-service:1.5.0-SNAPSHOT:stubs:8080"
  stubs-mode: REMOTE
~~~

Snapshots help during coordinated development when the provider is changing rapidly. However, snapshots can be republished repeatedly, and repositories usually maintain timestamped snapshots alongside metadata.

Risks:

- Two runs with identical configuration may download different snapshot builds.
- Stale caches may retain old mappings.
- Local and CI runs may diverge if a snapshot is published in between.
- Hard to reproduce failures unless resolved timestamped versions or build identities are saved.

Never rely on mutable snapshots as final proof of release compatibility.

### 8.3. Dynamic versions or latest selectors

Some Stub Runner setups support version selectors such as `+` to pick the newest matching version per downloader rules. Example:

~~~yaml
stubrunner:
  ids: "com.acme.pricing:pricing-service:+:stubs:8080"
  stubs-mode: REMOTE
~~~

Convenient for trying the newest stub in developer workflows, yet unsafe for release pipelines. "Latest" can shift based on repository metadata, cache state, and execution timing.

When using dynamic versions:

- Log the actual resolved version in test logs/artifact metadata.
- Never treat two builds with identical config as having used the same contract.
- Acceptable for smoke-testing an integration branch, but pin versions when reproducibility is needed.
- Ensure repository policies do not unexpectedly return snapshots instead of releases.

### 8.4. Version selection matrix

| Goal | Suitable version | Reason |
| --- | --- | --- |
| Developer testing newest stub quickly | Dynamic/latest or controlled snapshot | Fast, easy collaboration |
| Consumer pull request needing reproducibility | Release version or immutable build version | Same input, same stub |
| Cross-team contract migration | Immutable candidate version | Traceable |
| Release verification | Version pinned to verified provider candidate | Prevents silent swaps |
| Debugging an old CI failure | Exact version/commit/timestamp | Recreates exact artifact |

## 9. Caching and stub consistency

Stub Runner may cache downloaded artifacts to speed up builds. Caching is a performance optimization and must never become the source of truth.

Potential issues:

- Repository holds a new version while local cache still serves an old artifact.
- Snapshot metadata updates while resolver cache remains unrefreshed.
- Independent CI workers maintain separate caches and resolve differently.
- A release version was overwritten contrary to policy.
- Stub artifact was purged by a retention policy.

How to manage:

- Use immutable release versions.
- Never redeploy different bytes under an existing release version.
- Have a cache refresh/clear mechanism per downloader/version for debugging.
- Avoid wiping caches on every test run unnecessarily.
- Record resolved artifact coordinates and checksum/build metadata.
- Keep retention windows long enough for active consumer versions.

### 9.1. Do not fix bugs by always clearing the cache

If tests pass only after wiping the cache, find the root cause:

- Is a dynamic version being used?
- Did snapshot metadata fail to refresh?
- Does the repository group have an unintended resolution order?
- Was a release version redeployed?
- Do artifact checksums differ across agents?
- Does the cache hold an artifact with a different classifier?

Clearing caches aids diagnosis, but cannot replace proper version management and repository immutability.

## 10. Maven repository layout and inspecting artifacts

A Maven repository typically stores artifacts at paths derived from groupId, artifactId, and version.

Given:

~~~text
groupId:    com.acme.pricing
artifactId: pricing-service
version:    1.4.2
classifier: stubs
~~~

the corresponding path looks like:

~~~text
com/acme/pricing/pricing-service/1.4.2/
  pricing-service-1.4.2.pom
  pricing-service-1.4.2.jar
  pricing-service-1.4.2-stubs.jar
  maven-metadata.xml (at appropriate directory levels when metadata is present)
~~~

Exact filenames and metadata depend on packaging/deploy plugins, but the repository must hold the classified artifact for the downloader to resolve it.

### 10.1. Layer-by-layer inspection

When Stub Runner fails to download:

1. **Repository URL:** is the endpoint a Maven repository root?
2. **Group membership:** does the group/virtual repository include the repo where stubs were published?
3. **Artifact path:** are groupId/artifactId/version exact?
4. **Classifier:** does the `stubs` artifact exist?
5. **POM/metadata:** can Maven metadata resolve that version?
6. **Permissions:** does the service account have read access to the path?
7. **TLS/proxy:** does the CI agent trust the certificate and reach the host?
8. **Cache:** is the resolver reading stale metadata or cached artifacts?
9. **Stub format:** does the artifact hold mappings generated by a compatible tool/version?

### 10.2. Do not verify availability by downloading the application JAR alone

If the repository holds `pricing-service-1.4.2.jar` yet lacks the `stubs` classifier JAR, provider deployment may appear successful while Stub Runner still fails.

Confirm that the `stubs` classifier was attached and deployed. Even if downloaded cleanly, an artifact lacking mappings in a format Stub Runner understands is insufficient.

## 11. Structuring consumer tests with Stub Runner

Consumer tests must call Checkout's real HTTP client against the stub server.

Example:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.acme.pricing:pricing-service:1.4.2:stubs:8080",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE,
    repositoryRoot = "https://nexus.example.test/repository/maven-public/"
)
class CheckoutPricingClientTest {

    @Autowired
    PricingClient pricingClient;

    @Test
    void mapsPricingResponse() {
        PriceResponse price = pricingClient.getPrice("sku-42");

        assertThat(price.sku()).isEqualTo("sku-42");
        assertThat(price.priceMinor()).isEqualTo(199000L);
        assertThat(price.currency()).isEqualTo("VND");
        assertThat(price.available()).isTrue();
    }
}
~~~

This test proves Checkout's client interacts properly with the published stub behavior. It catches wrong URLs/paths/methods, incompatible headers/query params, JSON deserialization errors, field mapping bugs, and flawed response handling logic.

It does not prove the real Pricing implementation meets the contract. That proof comes from provider generated tests or Pact provider verification running on Pricing.

### 11.1. Stub server port must match client base URL

If `PricingClient` expects `localhost:8080`, the stub must listen on port 8080 or the test must override the base URL to the port assigned by Stub Runner.

Never leave the client pointing to a container service hostname while the stub runs on `localhost`, unless test networking explicitly routes that hostname to the stub.

### 11.2. Multiple stubs in the same test

Checkout may depend on both Pricing and Inventory. Stub Runner can load multiple stub IDs:

~~~yaml
stubrunner:
  ids:
    - com.acme.pricing:pricing-service:1.4.2:stubs:8080
    - com.acme.inventory:inventory-service:2.1.0:stubs:8081
  stubs-mode: REMOTE
  repository-root: https://nexus.example.test/repository/maven-public/
~~~

Each client must point to its respective port/stub. Avoid assigning the same port to two artifacts. With dynamic ports, fetch each port by stub identity and inject it into client configuration.

### 11.3. Use stubs for the right testing goals

Do not use stubs for every test type:

- Consumer adapter/client tests: stubs fit well.
- Provider contract verification: run against real provider implementation.
- Repository tests: use an appropriate database.
- Business/domain tests: test logic directly.
- Deployed smoke/E2E: call a real environment within chosen scope.

A test suite relying purely on stubs can stay green even when the provider is completely broken.

## 12. Integrating Nexus or Artifactory into CI

A two-pipeline workflow:

~~~text
Pricing provider CI
  |
  +--> Generate SCC tests and stubs
  +--> Run provider tests
  +--> Package artifact + stubs classifier
  +--> Deploy to Nexus/Artifactory
  +--> Publish build metadata
                 |
                 v
Checkout consumer CI
  |
  +--> Resolve exact stub coordinates
  +--> Stub Runner downloads from read endpoint
  +--> Start local stub server(s)
  +--> Run consumer client tests
  +--> Publish test reports
~~~

### 12.1. Producer pipeline

- Target the release/snapshot repository matching policy.
- Publish release stubs only after generated provider tests and required quality gates PASS.
- Use immutable versions or recorded snapshot build identities.
- Verify both primary artifact and `stubs` classifier are deployed.
- Record commit SHA, contract revision, plugin version, and build URL.
- Never require consumer pipelines to reach into provider CI workspaces for temporary files.

### 12.2. Consumer pipeline

- Use read-only credentials.
- Target the group/virtual repository endpoint.
- Pin stub versions for release/PR reproducibility.
- Apply reasonable timeouts/retries for transient repository outages.
- Log resolved coordinates in test reports.
- Do not silently skip tests if stub download fails; fail clearly or follow an approved fallback policy.
- Never silently fall back from REMOTE to a stale CLASSPATH stub, as that creates false greens.

### 12.3. Promoting across repository environments

Some organizations use staging repositories or repository promotion:

1. Producer deploys artifacts to a staging repository.
2. Pipeline verifies artifacts, checksums, generated tests, and metadata.
3. Artifact is promoted/copied to the release repository without modifying bytes.
4. Consumer release tests read from the release/group endpoint.
5. Repository manager records an audit trail for promotions.

Promotion must never rebuild the stub under the same version with altered contents. Promoted artifacts must keep identical checksums so consumers receive the exact bytes that passed verification.

## 13. Common errors when downloading stubs

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Artifact not found | Wrong groupId/artifactId/version | Compare against producer-deployed coordinates |
| Primary JAR found, stubs missing | `stubs` classifier never attached/deployed | Check packaging/plugin output |
| 401 Unauthorized | Missing/wrong credentials or downloader unconfigured | Check secret injection and auth mechanism |
| 403 Forbidden | Account lacks read access | Grant minimum read permission |
| 404 on repository group | Repo holding artifact is not inside group/virtual repo | Verify group membership and endpoint |
| Snapshot resolves old version | Metadata/cache not refreshed | Check snapshot metadata and cache |
| Local passes, CI fails | Local cache/credentials differ from CI | Compare resolved artifact, settings, and network |
| SSL handshake fails | CA/certificate trust or TLS proxy | Configure truststore per policy |
| Connection timeout | Firewall, DNS, proxy, or repository manager | Check network routes and service health |
| Stub downloads yet fails to start | Corrupted artifact or incompatible version | Inspect stub mappings and SCC version |
| Client calls wrong port | Configured port mismatches Stub Runner | Use port injection or override URL |
| Two stubs collide on port | Multiple IDs share the same port | Assign separate ports or dynamic ports |
| Tests green with stale stub | Dynamic version/cache/CLASSPATH fallback | Pin version and log resolved coordinates |
| Consumer test passes, real provider fails | Only tested stub | Run mandatory provider verification |
| Maven deploy passes, Stub Runner fails to find | Deploy only uploaded primary artifact | Verify `stubs` classifier and repo path |

## 14. Configuring LOCAL, REMOTE, and CLASSPATH modes

Stub Runner provides several stub-loading modes. Verify exact names and behavior against your version, though common semantics are:

| Mode | Stub source | When to use |
| --- | --- | --- |
| REMOTE | Maven-compatible remote repository | CI or integration tests using published artifacts |
| LOCAL | Local Maven repository/cache | Developers testing locally installed/fetched artifacts |
| CLASSPATH | Stub mappings on the classpath | Tests bundling stubs inside app/test resources |

### 14.1. REMOTE

REMOTE fits when you want to test the exact artifact published by the provider to Nexus/Artifactory. It validates repository resolution, access permissions, and artifact coordinates.

This is usually the right mode for consumer CI, provided versions are pinned and endpoints/credentials are stable.

### 14.2. LOCAL

LOCAL helps when a developer builds stubs into the local Maven repository for quick testing. However, local repositories can hold stale or manually installed artifacts that do not reflect CI. Never treat LOCAL results as proof that consumer CI downloaded the right release artifact.

### 14.3. CLASSPATH

CLASSPATH fits when stub mappings are packaged into test resources or classpath dependencies per config. It reduces repository dependencies during tests, yet does not validate Nexus/Artifactory publish/download flows.

If a test aims to verify repository distribution works, CLASSPATH cannot substitute for REMOTE.

### 14.4. Do not let fallbacks distort test goals

Choose modes based on the question you want answered:

- "Does the consumer client handle contract responses?" — CLASSPATH or REMOTE can work.
- "Can the published artifact be fetched from the enterprise repository?" — requires REMOTE.
- "Is a developer testing new stubs locally?" — LOCAL can be convenient.
- "Does the provider implementation comply with the contract?" — run provider verification, do not rely on consumer stub modes.

## 15. Versioning and traceability between stubs and providers

Every stub artifact must be traceable back to:

- Provider name and artifact coordinates.
- Provider version/commit SHA.
- Contract source revision.
- Spring Cloud Contract plugin version.
- Generated stub checksum.
- Build pipeline URL and creation timestamp.
- Corresponding provider verification outcome.

Example metadata in a build record:

~~~text
provider: pricing-service
artifact: com.acme.pricing:pricing-service:1.4.2:stubs
commit: 8c2e9f1...
contract-revision: 8c2e9f1...
scc-version: PROJECT_SCC_VERSION
repository: company-releases
checksum: SHA256_VALUE
provider-tests: PASS
~~~

Placeholder values must be populated from the actual build. Metadata does not all have to live inside the stub JAR itself; it can reside in build provenance, repository properties, or CI artifacts.

### 15.1. Do not overwrite release versions

Suppose `1.4.2` is already used by Checkout. If Pricing republishes different contents under `1.4.2`, consumer CI may read stale caches while another worker pulls new content. Test results sharing the same version are no longer comparable.

Rules:

- Never redeploy different contents under a release version.
- Publish a new release version for each contract change per versioning policy.
- Use snapshots strictly for development and record resolved timestamps/builds.
- If the repository manager permits redeploying releases, lock that behavior down via policy.

### 15.2. Stub version does not imply provider deployment

Stub artifact `1.4.2` may be published even when provider application `1.4.2` is not yet deployed. Artifact publication only means the stub sits in the repository.

To track running provider versions, use your deployment system or Pact Broker deployment records per chosen workflow. Never infer deployment from a stub JAR existing in a Maven repository.

## 16. How to combine Stub Runner with Pact?

Pact Broker and Spring Cloud Contract stub repositories serve different workflows.

- Pact Broker manages consumer/provider Pact relationships, versions, and verification results.
- Spring Cloud Contract produces provider-owned contracts, generated tests, and stub artifacts.
- Stub Runner fetches SCC stub artifacts from Maven-compatible repositories.
- You cannot upload SCC YAML/Groovy sources to Pact Broker expecting the Broker to treat them as Pact JSON.
- You cannot use a stub JAR as a Pact provider verification result.

One system can use both if justified—for instance, some boundaries using Pact consumer-driven flows and others using Spring Cloud Contract provider-owned flows. Document clearly which boundary uses Pact and which uses SCC, who owns the source of truth, where artifacts are published, which tool runs provider verification, and which system supplies release gate evidence.

Avoid duplicating contracts across both tools for the same boundary if they will drift without a synchronization mechanism.

## 17. Review checklist before using remote stubs

### Producer

- [ ] Contract sources reside in the plugin-discovered directory.
- [ ] Spring Cloud Contract version is pinned.
- [ ] Generated provider tests are created and executed.
- [ ] Stub artifact is packaged with the right classifier.
- [ ] Version ties to a specific commit/build.
- [ ] Appropriate release/snapshot repository selected.
- [ ] Deploy log confirms the stub artifact uploaded.
- [ ] Producer CI uses a dedicated deploy credential.
- [ ] Release artifacts cannot be overwritten.

### Repository manager

- [ ] Endpoint is the Maven repository root, not the web UI URL.
- [ ] Consumer read endpoint includes the repo hosting published stubs.
- [ ] Release/snapshot policies are properly configured.
- [ ] Classifier `stubs` resolves and serves cleanly.
- [ ] Read and write permissions are separated.
- [ ] TLS/proxy and repository health verified.
- [ ] Retention spans all consumer versions still needing that artifact.

### Consumer

- [ ] Stub Runner dependency aligns with Spring Cloud version.
- [ ] `ids` specifies exact groupId, artifactId, version, classifier, and port.
- [ ] `stubs-mode` is REMOTE when testing remote distribution.
- [ ] `repository-root` points to the right group/virtual endpoint.
- [ ] Credentials are securely injected per downloader version.
- [ ] HTTP client targets the right stub port.
- [ ] Tests invoke the real client adapter, not a mock of the adapter.
- [ ] Resolved coordinates are logged.
- [ ] Tests fail explicitly if artifacts cannot be downloaded.
- [ ] Provider verification still executes separately in the provider pipeline.

## 18. Hands-on exercise

You have two Maven projects:

- `pricing-service`: Spring Boot provider owning contract sources and generating stubs.
- `checkout-service`: Spring Boot consumer calling the API via `PricingClient`.

The repository manager is Nexus or Artifactory.

### Part A — Publishing stubs

1. Configure the Spring Cloud Contract Maven plugin for Pricing.
2. Author GET price and SKU-not-found contracts.
3. Configure the base class for generated provider tests.
4. Run generated provider tests and verify the implementation PASSES.
5. Configure `distributionManagement` for release and snapshot repositories.
6. Deploy artifacts to the repository manager.
7. Verify exact coordinates of the `stubs` classifier artifact.
8. Record the commit SHA and stub artifact checksum.

### Part B — Consumer downloading stubs

9. Add the Stub Runner dependency to Checkout's test scope.
10. Configure REMOTE mode and `repository-root` pointing to the Nexus/Artifactory read endpoint.
11. Specify `com.acme.pricing:pricing-service:1.4.2:stubs:8080`.
12. Configure `PricingClient` to point to the stub server port.
13. Run consumer tests calling the real `PricingClient`.
14. Intentionally change a path or field in the client to observe tests failing.
15. Run two stub IDs on two separate ports if Checkout depends on multiple services.

### Part C — CI, versioning, and security

16. Separate Pricing's deploy credentials from Checkout's read credentials.
17. Test downloading a pinned release version.
18. Test a snapshot version and log the resolved build/metadata.
19. Intentionally supply the wrong classifier to observe artifact resolution errors.
20. Intentionally exclude the repository from the group/virtual endpoint to diagnose 404s.
21. Verify the consumer pipeline fails when the remote repository is unavailable instead of silently falling back to an old stub.
22. Verify release versions cannot be overwritten by repository policy.
23. Attach provider verification results and stub coordinates to build provenance.
24. Identify what evidence the release pipeline requires beyond consumer tests against stubs.

**Passing criteria:** Pricing builds and publishes the right stub classifier; Checkout downloads the exact artifact/version from Nexus/Artifactory in REMOTE mode; the client adapter is exercised against the stub server; credentials and repository policies are secure; and the provider implementation is still verified independently.

## Summary

**Fetching stubs from Maven repositories, Nexus, or Artifactory is a versioned artifact distribution workflow, not just setting a URL.** Providers must generate stubs from Spring Cloud Contract, run generated provider tests, package the right classifier, and publish artifacts to release/snapshot repositories. Consumers use Stub Runner REMOTE with exact coordinates and an appropriate read endpoint while configuring credentials per downloader/version. Pin release versions for reproducible CI, manage snapshots and caches deliberately, separate read/write permissions, and record provenance. Consumer tests against stubs prove the client interacts cleanly with the contract artifact; provider verification must still run against the real implementation to confirm the provider satisfies the contract.

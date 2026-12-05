# Evaluating Upgrades, Regression Testing, and Rollback Strategies

Upgrading Spring Cloud Config is not simply bumping a version in Maven or Gradle. A centralized configuration system spans Config Server, multiple Config Clients, Git or other backends, a message broker, authentication mechanisms, secrets, and refresh workflows. One dependency change can prevent applications from starting, read the wrong profile, fail authentication against Config Server, drop refresh notifications, or fail to decrypt legacy secrets.

A safe upgrade must answer three questions: is the target version compatible with the current Java, Spring Boot, and Spring Cloud release train; do configuration flows preserve their behavior after the upgrade; and can the system return to a stable state if the rollout hits errors.

This lesson presents a pre-upgrade evaluation workflow, compatibility matrix planning, regression testing for Config Server/Client/Git/Bus/secrets, phased rollouts, and rollback preparation. The goal is to control change across the entire system rather than merely confirming the application compiles.

After this lesson, you will be able to:

- Inventory components and versions across a Spring Cloud Config system.
- Select a Spring Cloud release train compatible with Spring Boot and Java.
- Review release notes, migration guides, and security advisories per upgrade step.
- Detect overridden dependencies or conflicts across BOMs.
- Build a regression suite for Config Server, Config Client, Git, refresh, Bus, and secrets.
- Compare pre- and post-upgrade behavior using baselines and measurable metrics.
- Execute canary or blue-green deployments and define rollout stop conditions.
- Prepare rollbacks for applications, Config Server, Git revisions, brokers, and encryption keys.
- Distinguish rollback from roll-forward when irreversible changes have already occurred.

## 1. Why Evaluate the Entire System?

A system may comprise the following components:

| Component | What to Evaluate |
|---|---|
| Java runtime | Minimum Java version, TLS provider, truststore, and container base image |
| Spring Boot | Deprecated/removed APIs, renamed properties, Actuator, and Config Data |
| Spring Cloud release train | Compatibility with Spring Boot and managed Cloud modules |
| Config Server | REST API, Git/JDBC/Vault/S3 backends, encryption, security, and health |
| Config Client | `spring.config.import`, legacy bootstrap, retries, profiles, and property precedence |
| Spring Cloud Bus / Stream | Artifacts, binders, message formats, broker credentials, and destinations |
| Git provider | HTTPS/SSH, deploy keys, host keys, branches/labels, and webhooks |
| Secret backend | Vault auth, leases, encryption keys, secret rotation, and access permissions |
| Deployment platform | Images, readiness/liveness, rolling updates, environment variables, and secret mounts |
| Observability | Metrics, traces, log formats, alerts, and dashboards |

Upgrading Config Client alone may prevent the client from fetching configuration from an older Config Server. Upgrading Config Server first may prevent older clients from understanding a new authentication mechanism. Upgrading Spring Cloud Stream or the broker may prevent Bus events from reaching consumers. Therefore, you must test both Server/Client pairs and every integration along the configuration path.

Draw a dependency map before making changes:

~~~mermaid
flowchart TD
    Build["Build: Java + Spring Boot + Spring Cloud BOM"] --> Server["Config Server"]
    Build --> Client["Config Clients"]
    Server --> Git["Git / JDBC / Vault / S3"]
    Server --> Security["Authentication + TLS + encryption"]
    Client --> Security
    Server --> Bus["Spring Cloud Bus / Stream"]
    Client --> Bus
    Bus --> Broker["RabbitMQ / Kafka"]
    Server --> Observe["Metrics + traces + logs"]
    Client --> Observe
    Platform["Kubernetes / VM / container platform"] --> Server
    Platform --> Client
~~~

A good dependency map must show both versions and connection directions. Record which clients talk to which Config Servers, which servers read which repositories, which workloads use which broker destinations, and which keys are needed to decrypt configuration.

## 2. Selecting the Right Spring Cloud Release Train

Spring Cloud is released in release trains. One train manages multiple modules such as Config, Commons, Stream, Vault, Zookeeper, and Gateway. Select the train compatible with your Spring Boot version, then use the Spring Cloud BOM to manage module versions.

The compatibility snapshot below reflects release documentation as of November 27, 2026. Compatibility tables and support status can change; before choosing a production version, re-check the Spring Cloud project page and latest release notes.

| Spring Cloud Release Train | Announced Compatible Spring Boot | Notes |
|---|---|---|
| 2026.0.0 (Paddington) | 4.2.0 | GA on November 20, 2026 |
| 2025.1.x (Oakwood) | 4.0.x; supports 4.1.x starting in 2025.1.2 | Use the latest suitable patch |
| 2025.0.x (Northfields) | 3.5.x | Check current support status |
| 2024.0.x (Moorgate) | 3.4.x | Check current support status |
| 2023.0.x (Leyton) | 3.2.x, 3.3.x from corresponding service releases | Older train |

Spring Cloud 2026.0.0 is built on Spring Boot 4.2.0. In this train, core Spring Cloud modules are released at version 5.1.0. Spring Cloud Bus has been integrated into Spring Cloud Stream; Bus artifact coordinates remain unchanged, though project location and release organization changed. This is a point to verify when upgrading builds and dependency management.

Compatibility does not equal ongoing support. A train may run with Spring Boot yet have reached end of support. Verify all of:

- The Spring Boot compatibility table.
- The Spring Cloud Supported Versions page.
- Release notes for the target train.
- End-of-support dates for Spring Boot, Spring Cloud, and the Java runtime.
- Security advisories for Config, Stream, Vault, and related backends.

Do not arbitrarily pair Spring Boot 4.2 with an older Spring Cloud train just because individual dependencies resolve from Maven Central. A successful build does not prove the version combination is supported.

## 3. Using the BOM to Keep Dependencies Consistent

Maven should import the Spring Cloud BOM and let the BOM manage Cloud module versions:

~~~xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.2.0</version>
    <relativePath/>
</parent>

<properties>
    <java.version>17</java.version>
    <spring-cloud.version>2026.0.0</spring-cloud.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>${spring-cloud.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-bus-amqp</artifactId>
    </dependency>
</dependencies>
~~~

Gradle example using the Spring Boot plugin and Spring Cloud BOM:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.2.0'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'com.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

ext {
    set('springCloudVersion', '2026.0.0')
}

dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-config'
    implementation 'org.springframework.cloud:spring-cloud-starter-bus-amqp'
}

dependencyManagement {
    imports {
        mavenBom "org.springframework.cloud:spring-cloud-dependencies:${springCloudVersion}"
    }
}
~~~

Starter coordinates in examples must be verified for the modules and release train in use. Do not manually pin versions on individual Spring Cloud dependencies when managed by the BOM.

### Inspecting Resolved Dependencies

Maven:

~~~bash
./mvnw help:effective-pom
./mvnw dependency:tree
./mvnw dependency:tree -Dincludes=org.springframework.boot,org.springframework.cloud,org.springframework
~~~

Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-cloud-config --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-cloud-stream --configuration runtimeClasspath
~~~

Watch for signs such as:

- Two different versions of the same Spring Cloud module.
- Spring Framework modules overridden outside the Boot BOM.
- A starter pulling in an older module via transitive dependencies.
- Dependencies manually declared with versions despite being BOM-managed.
- Two BOMs managing the same artifact with unclear import precedence.
- Leftover legacy dependencies after migrating from bootstrap to Config Data.

Do not use dependency overrides to bypass the compatibility verifier without understanding the root cause. Fix the release train or dependency conflict at the proper layer.

## 4. Assessing Runtime Requirements When Upgrading Spring Boot

When upgrading major Spring Boot versions, check Java, Spring Framework, Jakarta APIs, and the embedded server. For example, Spring Boot 4.0 requires Java 17 or newer, Spring Framework 7.x, Jakarta EE 11, and Servlet 6.1. APIs or properties deprecated in Boot 3 may have been removed in Boot 4.

For a Config Server/Client system, these changes can affect:

- Security filter chains and OAuth2 resource/client setup.
- Servlet containers, HTTP clients, and TLS providers.
- Actuator endpoints, health groups, and security.
- Configuration property binding.
- Jackson serialization of `Environment` responses.
- Spring Cloud Stream binders and message conversion.
- Custom `EnvironmentRepository`, `PropertySourceLocator`, or `EnvironmentPostProcessor` implementations.
- Test frameworks, `MockMvc`/`WebTestClient`, and test slices.

If the project is upgrading across multiple major releases, read the release notes for every intermediate version. Do not read only the target version's migration guide; changes may have been introduced in an earlier minor or patch release.

## 5. Building an Inventory and Baseline Before Upgrading

Before changing versions, capture the current state for comparison and restoration.

A minimum inventory should include:

| Item | Example |
|---|---|
| Java runtime | Java 17 |
| Spring Boot | 3.5.x |
| Spring Cloud train | 2025.0.x |
| Config Server artifact/image | Version, image digest |
| Config Client artifact/image | Per-service versions |
| Git backend | Git provider, branch, search paths, refresh-rate |
| Config Data | `configserver:` or legacy bootstrap |
| Security | Basic/JWT, TLS certificates, Git credentials |
| Encryption | Key version, keystore reference, cipher format |
| Bus | Binder, broker version, topic/queue, consumer group |
| Deployment | Namespace, replica count, rollout strategy |
| Config revision | Currently served commit SHA/label |

Capture baselines from the running environment:

- Startup duration and configuration fetch duration.
- Config Server HTTP statuses and latency.
- Git revision served by each replica.
- Order and names of property sources in `Environment`.
- Actual profiles/labels of each client.
- Results of individual refreshes and Bus refreshes.
- Bus event counts, acknowledgements, and consumer errors.
- Secret decryption status and access permissions.
- Health, readiness, CPU, heap, GC, and error rates.

Do not store secret values in the baseline. You can store property names, presence status, property sources, and approved fingerprints to compare without exposing contents.

### Creating a Test Configuration Dataset

Choose a representative set of application/profile/label combinations:

- `application/default` for shared configuration.
- `order-service/dev` and `order-service/prod`.
- `payment-service/prod`.
- A specific release branch or tag.
- A composite repository if production uses multiple backends.
- Configuration with cipher values or a secret manager to test decryption.

Record expected values for non-sensitive properties and their corresponding property sources. This dataset acts as the golden baseline for pre- and post-upgrade comparisons.

## 6. Reading Release Notes and Classifying Risks

Do not read release notes solely looking for new APIs. For each change, classify its impact:

| Change Category | Question to Answer |
|---|---|
| Breaking change | Which APIs, properties, or behaviors changed/were removed? |
| Deprecation | Can it be replaced before a major upgrade? |
| Security fix | Are there new default settings or validations to enable? |
| Dependency upgrade | Did Git, broker, Vault, servlet, or HTTP clients change? |
| Behavior change | Did retries, timeouts, refresh, labels, or property precedence change? |
| Operational change | Did endpoints, metrics, logs, or health indicators change? |
| New feature | Does it affect formats, API responses, or transitive dependencies? |

Specifically inspect:

- Config Server APIs and `Environment` responses.
- Git HTTPS/SSH, host key verification, credential masking, and repository patterns.
- Client OAuth2/JWT, Config Data imports, and retries.
- Encryption/decryption and key management.
- Bus events, binders, serialization, and broker compatibility.
- Vault lease/session lifecycles.
- Kubernetes ConfigMap/Secret watchers.
- Actuator endpoint exposure and security.
- Micrometer metrics, Observation, and tracing.

### Example Notable Changes in Spring Cloud 2026.0.0

Spring Cloud 2026.0.0 includes several important changes for configuration modules:

- Config Server fixes security vulnerabilities involving Git/SVN credential leakage in property source names, SSH host key verification, and man-in-the-middle risk with Git SSH.
- Config Client adds OAuth2 support for authenticating to Config Server.
- Spring Cloud Bus is integrated into Spring Cloud Stream; Bus artifact coordinates remain unchanged.
- The Spring Cloud Config module in this train is version 5.1.0.

This is why the regression suite must test credential masking, SSH host verification, OAuth2 client authorization, and Bus event delivery. An upgrade may patch a vulnerability while exposing legacy configuration that relied on insecure behavior.

## 7. Migrating Properties and Boot Configuration

Spring Boot may rename or remove application properties across feature releases. `spring-boot-properties-migrator` analyzes the Environment at startup, logs diagnostics, and temporarily maps certain properties to new names.

Add the dependency during migration:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-properties-migrator</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

After updating properties to their new names and confirming no warnings remain, remove the migrator dependency from the project. It is a transition tool, not a long-term production dependency.

This tool does not replace auditing Spring Cloud-specific properties or application-defined custom properties. Properties added late to the Environment, such as via certain `PropertySource`s, may also not be analyzed by the migrator.

Beyond properties, review:

- `spring.config.import=configserver:...` versus legacy bootstrap.
- `spring.application.name`, active profiles, and config label.
- `spring.cloud.config.*` on both server and client.
- `spring.cloud.config.server.git.*` and repository-specific settings.
- Security filter chains and Actuator exposure.
- Bus binders, destinations, consumer groups, and credentials.
- Property source overrides and precedence order.
- Deprecated bean names, packages, and APIs in custom code.

Do not bulk-rename properties solely by string search. A property may appear in tests, documentation, Git config repositories, and deployment environment variables; update every source and verify runtime results.

## 8. Regression Tests for Config Server

Config Server serves configuration to many clients, so test both its API and backends.

| Test Group | Scenario | Expected Result |
|---|---|---|
| API | Valid `GET` application/profile/label | `Environment` has exact name, profile, label |
| API | Non-existent application or label | Status/error matches defined contract |
| Property source | Shared and specific files present | Ordering and final values match baseline |
| Git | Read branch, tag, and commit SHA | Exact revision |
| Git | Private repository over HTTPS/SSH | Authentication succeeds, credentials do not leak |
| Git | Mismatched SSH host key | Connection is rejected |
| Git cache | `refresh-rate`, `clone-on-start`, and `basedir` | Cache behaves as designed |
| Search path | Files inside subdirectories | Properties are found |
| Composite | Multiple backends return properties | Precedence order is accurate |
| Secrets | Cipher values | Decryption succeeds, old keys retained during overlap window |
| Security | Client lacks permission to read another app | Access is denied |
| Health | Production repository probe | Health reflects backend per policy |
| Resource | Fetch configuration file as resource | Content type and body match if applications use this API |

### Per-Backend Regression Matrix

In addition to Config Server's common contract, run fixtures and negative tests tailored to the actual backend. Every test must verify both read outputs and behavior under invalid identity, network, or data conditions.

| Backend | Backend-Specific Regression Checks |
|---|---|
| Git | HTTPS/SSH credentials, host keys, branch/tag/commit, fetch/cache, refresh policy, webhooks, and revision metadata. |
| Native | Search locations, filesystem read permissions, path resolution, file encoding, mounted volumes, and runtime file changes. |
| Vault | Auth methods, allow/deny policies, KV v1/v2 paths, namespaces, token TTL/renewal, leases, TLS, and secret rotation. |
| Consul | ACL tokens, prefix/context, KEY_VALUE/YAML/PROPERTIES formats, watch/reload, session reconnect, and denied access. |
| ZooKeeper | Connect strings, parent/child znode authentication/ACLs, session expiration, reconnect, and watcher re-registration. |
| Kubernetes ConfigMap/Secret | Service account/RBAC, namespaces, API or volume/configtree access, update propagation, rotation, and denied access. |
| Custom repository | Repository contract, version/snapshot, precedence, concurrency, cache invalidation, timeouts, and failure mapping. |

For Kubernetes, clearly distinguish custom Config Server backends from Config Clients reading ConfigMaps/Secrets via volumes or `configtree:`. Test the exact loading path your application uses. Run tests in environments with network policies, service identities, TLS trust, and filesystem permissions close to production.

### Inspecting Environment Responses

For each application/profile/label, compare:

- `name`
- `profiles`
- `label`
- `version`
- Names and ordering of `propertySources`
- Selected non-sensitive properties
- Status code and response time

Do not snapshot full responses if they contain passwords, tokens, or private endpoints. Write assertions for representative properties and verify secrets exist only where permitted.

## 9. Regression Tests for Config Client

Config Client can boot successfully yet read the wrong configuration. Verify behavior both at startup and after refresh.

| Group | Scenario | Expected Result |
|---|---|---|
| Config Data | Import Config Server at startup | Properties loaded before dependent beans initialize |
| Profile | Default profile then active profiles | Exact property sources and precedence |
| Label | Specific branch/tag/commit | Client reads exact revision |
| Fail-fast | Config Server unavailable | Startup fails per policy |
| Retry | Server recovers within retry window | Client starts after successful retry |
| Timeout | Server responds slowly | Client respects connect/read timeouts |
| Local override | Environment variable overrides remote | Final value matches precedence |
| Refresh | `/actuator/refresh` | Environment is reloaded |
| RefreshScope | Beans marked for refresh | Beans receive updated values |
| Validation | Missing or malformed new property | Failure caught before serving traffic |
| Security | Expired token or wrong scope | Request rejected explicitly |
| Health | Config Server temporarily down | Health and readiness reflect policy |

Test both clients using `spring.config.import` and clients still using legacy bootstrap if the system maintains both. Never assume the two mechanisms share identical loading order or initialization timing.

## 10. Regression Tests for Spring Cloud Bus and Broker

If the system uses Bus, upgrades must test the message path from publisher to consumers.

Tests should cover:

- Clients publishing or receiving events on the broker.
- `busrefresh` delivering events to the target service or instances.
- Events received by intended clients without reaching out-of-scope destinations.
- Duplicate refresh events causing no dangerous side effects.
- Broker reconnects, redeliveries, and consumer restarts.
- Message formats and serialization between old/new producer/consumer versions.
- Per-principal broker ACLs/credentials.
- TLS certificates and hostname verification.
- Queue/topic retention, consumer groups, and DLQ behavior.

### Waiting for Asynchronous Refresh Outcomes

Bus only transports refresh notifications; consumers receiving the event, calling Config Server, and rebinding beans happen asynchronously. Do not use fixed `Thread.sleep` calls, which slow down fast environments and flake in slower ones. Use Awaitility or bounded polling to wait for final state:

Before publishing the event, capture `expectedInstanceIds` of all instances in the target cohort from the test fixture or orchestrator. Keep this list fixed throughout polling so an instance disappearing from the cohort is not overlooked. In the example, `targetCohort.instanceIds()` represents capturing that snapshot.

~~~java
import java.time.Duration;
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

var expectedInstanceIds = targetCohort.instanceIds();
// Publish the Bus refresh event after taking this snapshot.
await()
    .pollInterval(Duration.ofMillis(250))
    .atMost(Duration.ofSeconds(30))
    .untilAsserted(() -> {
        var revisions = configProbe.appliedRevisions("order-service");
        assertThat(revisions.keySet())
            .containsExactlyInAnyOrderElementsOf(expectedInstanceIds);
        assertThat(revisions.values())
            .allMatch(expectedRevision::equals);
    });
~~~

`configProbe` is a test helper aggregating results across every instance in the target cohort: `appliedRevisions` queries each instance and returns an `instanceId -> revision` map. `expectedInstanceIds` is the expected cohort instance list; assertions verify no instance is missing and every instance applied the expected revision. The helper can read the revision or a marker property from a test endpoint on each client; this endpoint should only be exposed in test environments. Set timeouts per the refresh SLO while recording actual elapsed time from publishing the event until all target instances apply the configuration.

For startup-only properties or properties that do not support rebinding, tests must verify rolling restarts instead of expecting Bus to alter beans.

With Spring Cloud 2026.0.0, Bus is integrated into Spring Cloud Stream. Artifact coordinates remain unchanged, but inspect the dependency tree, binders, and Stream configuration after upgrading. If the project uses custom binders or message converters, test compatibility independently.

Do not verify only that a `busrefresh` event succeeded. Verify each client fetched the new revision from Config Server and refresh-eligible beans applied the updated configuration.

## 11. Regression Tests for Security and Secrets

Upgrades may alter TLS, OAuth2, SSH libraries, or property source handling. Security tests must include:

| Area | Checks |
|---|---|
| Config Server authentication | Basic/JWT/OAuth2 validates issuer, audience, expiry, and scopes |
| Authorization | Clients can read only granted applications/profiles |
| Git HTTPS | Certificate validation and credential masking |
| Git SSH | Host key validation, `known_hosts`, and rejection of spoofed hosts |
| Secrets | Cipher decryption, Vault authentication, and lease lifecycles |
| Actuator | Only permitted endpoints are exposed |
| Bus | Broker ACLs and TLS |
| Logs | No leaked tokens, passwords, private keys, or decrypted properties |
| Audit | Records who triggered refreshes and configuration changes |

When rotating encryption keys, preserve decryption capability for legacy configuration during the transition window. You can deploy the new key to encrypt new secrets while keeping the old key read-only to decrypt un-re-encrypted ciphertexts. Revoke the old key only after inventorying and migrating all ciphertexts.

If an upgrade touches SSH security, test changed or mismatched host keys. Never disable host key verification just to turn pipelines green again.

## 12. Comparing Pre- and Post-Upgrade Results

A regression suite is valuable when results can be compared against a baseline. You can use the following table:

| Metric | Baseline | Candidate | Acceptance Criterion |
|---|---:|---:|---|
| Config Server startup | Measured prior | Re-measured | Within startup budget |
| Config fetch p95 | Measured prior | Re-measured | Within agreed SLO |
| Config Client startup | Measured prior | Re-measured | Does not increase beyond threshold |
| Retry attempts | Measured prior | Re-measured | No abnormal increase |
| Git fetch failures | Measured prior | Re-measured | No unexplained new errors |
| Bus delivery | Measured prior | Re-measured | All in-scope clients receive events |
| Config revision | SHA/label | SHA/label | Matches expected revision |
| Secret resolution | PASS/FAIL | PASS/FAIL | 100% of required properties work |
| Security tests | PASS/FAIL | PASS/FAIL | Zero security regressions |
| Error rate/readiness | Measured prior | Re-measured | Within SLO threshold |

Set concrete numeric thresholds tailored to your system. For example, if baseline Config Client startup p95 is 2.5 seconds and the SLO is 4 seconds, a candidate at 3.0 seconds may be acceptable; if it jumps to 8 seconds, investigate root cause before continuing the rollout.

Do not judge solely by average latency. Use p95/p99, error rates, retry durations, and per-replica results to catch tail latency.

### Burst and Thundering Herd Testing

Simulate many Config Clients restarting simultaneously after a deploy or node recovery. Run both cold starts and warm starts, as cold starts can cause Config Server to concurrently clone/fetch Git or open many connections to Vault/Consul. Record request rates, p95/p99, backend fetch counts, connection pools, retries, CPU/heap, and startup times per cohort.

To keep results reproducible, distinguish three states:

- **Cold Config Server repository cache:** use an empty or fresh `basedir` with no pre-cloned working copy; the first request must clone the repository (and fetch the required revision).
- **Warm Config Server repository cache:** use a `basedir` already containing a working copy with a pre-warmed cache before measurement; record when the cache was fetched and which ref the server resolves.
- **Client-only cold restart:** restart Config Clients while Config Server remains running with a warmed repository cache. This state measures client startup/fetch without Config Server's initial clone cost.

For every run, record whether Config Server `basedir` was empty or populated, the backend/cache used, application/profile/label, remote ref (branch/tag), actual commit SHA or `Environment.version`, last fetch/refresh timestamp, and measured cohort/instance IDs. If the backend is not Git, record the equivalent cache or state exposed by that backend. Never mix cold server cache runs with client-only restarts in the same baseline.

If bursts exceed the SLO:

- Split rollouts into batches; configure `maxUnavailable`/`maxSurge` or limit concurrent client restarts.
- Limit pipeline/orchestrator concurrency and apply jittered backoff so clients do not retry simultaneously.
- Pre-warm required repositories/caches before opening traffic if architecture allows.
- Monitor rate limits and connection quotas on Git providers, Vault, Consul, or brokers.
- Ensure retry budgets and timeouts do not drive sustained request floods from the whole cohort into a degraded backend.

Compare against the baseline using identical replica counts, data, profiles, network paths, and cache states. Do not look only at average latency; a handful of clients with very high p99 startup times can stall an entire rollout.

## 13. Phased Rollout

A rollout should have control gates:

1. **Build gate:** clean dependency tree, compatibility verifier reports no mismatches, compilation and unit tests pass.
2. **Integration gate:** Config Server/Client, Git, broker, Vault, and TLS work in staging.
3. **Regression gate:** golden `Environment`, profile/label, property precedence, refresh, and security tests pass.
4. **Canary gate:** deploy a single Config Server replica or a small client group.
5. **Observation gate:** monitor latency, error rates, revisions, health, and Bus delivery during an observation window.
6. **Expansion gate:** expand rollout by service/environment waves.
7. **Completion gate:** all instances run the target version, pull the right config revision, and show no errors above thresholds.

### Go/No-Go Decision Gates

Set thresholds from system SLOs and baselines before starting the rollout. If any mandatory criterion fails, hold the current cohort, pause expansion, and investigate; roll back only once rollback itself is verified safe.

| Category | GO – Proceed to Next Phase | NO-GO – Stop Rollout |
|---|---|---|
| Config API | Status, schema, application/profile/label, property sources, and revision match fixtures. | `5xx` spikes, missing required properties, or wrong revision. |
| Client startup | Startup p95 within budget, no crash loops or unexpected fail-fast failures. | Startup exceeds budget, crash loops, or many clients fail to load config. |
| Precedence/binding | Winning values, data types, and validation match golden baseline. | Properties overridden wrongly, binding/validation failures. |
| Refresh/Bus | All cohort clients receive the right revision within timeout; out-of-scope clients are unaffected. | Events fail to arrive, refresh timeouts, or wrong cohort receives events. |
| Backend/security | Git/Vault/Consul/ZooKeeper/Kubernetes health, auth, TLS, and ACLs pass; no leaked secrets. | Credential/ACL/TLS errors, unauthorized access, or secrets appear in logs. |
| Performance | p95/p99, error rate, CPU, memory, and backend request rate within thresholds. | Regressions exceed thresholds, connection pool saturation, or backend rate limits. |
| Rollback readiness | Old artifacts, config revisions, keys/credentials, and recovery procedures verified. | Cannot restore old binaries or decrypt legacy configuration safely. |

Record GO/NO-GO decisions, metric snapshots, revisions, cohorts, and approvers at each step. Never treat a lone `Healthy` pod status as completion criteria.

### Server and Client Upgrade Order

No single order is universally safe across all architectures. Test the compatibility matrix in staging:

| Config Server | Config Client | Purpose |
|---|---|---|
| Old | Old | Baseline |
| New | Old | Verify new server still serves old clients |
| New | New | Target candidate |
| Old | New | Test only if rollback requires new clients to talk to old servers |

If new clients rely on new APIs or authentication mechanisms, do not assume compatibility with old servers. If new servers alter security defaults, old clients may need updated tokens or trust configuration. Choose rollout order based on the tested compatibility matrix.

A common rollout pattern upgrades Config Server in staging, tests old clients, then upgrades a canary client group. Apply this only after old/new pair tests prove compatibility.

## 14. Canary and Blue-Green for Config Server

For Config Server, blue-green can stand up two server groups:

- Blue: current version serving production clients.
- Green: candidate version with new image and configuration, pointing to a test Git/backend or pinned revision.

Before shifting traffic, verify Green returns the expected `Environment` for representative application/profile/label sets. When shifting a client group to Green, record server instances, revisions, and fetch errors.

Do not let Blue and Green share and mutate the same mutable local working directory. Each group should have its own working copy or safe repository management. If both groups read from the same Git remote, monitor rate limits and credentials.

For Config Clients, run canary per service or per replica percentage. Do not flip all clients at once before verifying Bus events, refreshes, and readiness on the candidate.

## 15. Preparing Rollback Before Rollout

Rollback is not a decision to invent for the first time during a production outage. Before upgrading, archive:

- Current image digests and artifact versions.
- Current Spring Boot and Spring Cloud BOMs.
- Dependency lockfiles/effective POMs.
- Config Server and Client deployment manifests.
- Stable Git commit SHAs or configuration tags.
- Config Server Git repository settings and `basedir` strategy.
- Broker destinations, binders, and credential references.
- Secret key references, truststores, and certificate versions.
- Database/schema versions if migrations apply.
- Baseline and regression suite results.

Keep old artifacts in the registry and verify pipelines can redeploy them. Test rollback in staging at least once; a rollback YAML file alone does not prove old containers, dependencies, and secrets still work.

### Application Rollback

1. Halt rollout expansion.
2. Point traffic or deployments back to the old image digest.
3. Restore the old Spring Boot/Spring Cloud BOM along with the tested dependency set.
4. Confirm clients connect to the corresponding Config Server.
5. Verify readiness, config revision, and error rates.
6. Keep the candidate isolated to collect logs and traces.

### Git Configuration Rollback

Never force-push to rewrite production configuration history. Create a new revert commit or point Config Server to a verified tag/commit. Verify application/profile/label and revision before triggering refreshes.

If new configuration deleted a legacy property still needed by older client versions, restore that property before rolling back clients. During transitions, keep old and new keys side-by-side if they do not conflict and do not expose secrets.

### Bus and Broker Rollback

If binders, brokers, or message schemas changed, check whether older consumer versions can read events emitted by newer producers. If not, return both producers and consumers to compatible versions or deploy a tested bridge/dual-publishing setup. Do not merely roll back applications while ignoring messages sitting in queues/topics.

### Secrets and Encryption Key Rollback

Never delete old keys immediately after rolling out a candidate. If the candidate encrypted secrets using a new key, older servers may fail to decrypt them. Maintain overlap between old and new keys until the rollback window closes and all ciphertexts are handled.

### Operational Rollback Sequence

Once a NO-GO gate triggers and rollback is confirmed, execute in order:

1. Freeze the rollout, stop cohort expansion, and record the timestamp/running revision.
2. Classify the failure across Config Server, Config Client, Git/backend, Bus/broker, secret/key, or configuration schema changes.
3. Shift Config Server traffic back to the old fleet/image or roll back the server canary; keep the candidate isolated to collect logs/traces.
4. Roll back affected client cohorts to known-good images and dependency sets.
5. If Git configuration is the cause, pin the server to a verified commit/tag or create a revert commit; restore legacy keys/properties/schemas needed by old clients.
6. Restore required broker destinations, credentials, truststores, and key overlaps; never revoke old keys while ciphertexts still require decryption.
7. Trigger refreshes for reloadable properties; restart cohorts for startup-only properties or non-refreshable beans.
8. Verify `Environment` responses, labels/versions, property sources, bean values, readiness, business metrics, and Bus delivery before reopening traffic.
9. Record artifacts, revisions, cohorts, and rollback outcomes in the change record.

Never force-push to rewrite production Git history. Prefer revert commits or tested immutable labels; rollback must restore both binaries and compatible configuration.

## 16. When to Roll Back vs. When to Roll Forward?

Rollback is appropriate when:

- The candidate fails to start or crash-loops.
- Config Client cannot load mandatory configuration.
- Config Server returns the wrong `Environment` or revision.
- Bus refreshes fail to reach in-scope clients.
- Security regressions expose data or wrongly deny permissions.
- Latency/error rates exceed thresholds and rollback has been proven safe.

Roll-forward is typically appropriate when:

- An irreversible data migration has occurred.
- New configuration is already consumed by newer client versions that old versions cannot interpret.
- Secrets/keys have been rotated such that old keys no longer exist.
- Broker messages or schemas switched to a new format unreadable by old consumers.
- Rolling back would cause data loss or leave inconsistent state.

If rolling forward is required, limit blast radius, ship the smallest possible fix, and keep control gates active. Do not force a rollback merely because a rollback playbook exists; assess the actual state of data, keys, and messages.

~~~mermaid
flowchart TD
    A["Canary candidate"] --> B{"SLO and regression gates pass?"}
    B -->|Yes| C["Expand rollout"]
    B -->|No| D{"Rollback verified and safe?"}
    D -->|Yes| E["Stop rollout, deploy old artifact"]
    D -->|No| F["Isolate candidate, prepare roll-forward"]
    E --> G["Verify health, config revision, and traffic"]
    F --> H["Apply minimal fix and re-run regression"]
    C --> I["Verify all instances"]
~~~

## 17. Maintaining Configuration Compatibility During Transitions

Applications and Config Server may be upgraded at different times. During overlap windows, design Git configuration to be backward-compatible:

- Add new properties with safe defaults before new clients require them.
- Retain old properties while old clients remain running.
- Do not change the data type of a key consumed by multiple versions without testing.
- Do not rename a key and delete the old key in the same rollout.
- Do not switch default profiles or labels simultaneously with major dependency changes.
- Use immutable tags/commits for reproducible rollouts.
- Check property precedence when both old and new keys coexist.

For secrets, deploy new keys and new properties first, confirm candidates read them, and only then switch clients. Never delete old ciphertexts or old decryption keys until the rollback window closes.

For Bus, if changing custom event schemas, use a version field or producer/consumer compatibility strategy. Spring Cloud's default refresh event compatibility does not automatically make application custom events compatible.

## 18. Sample Upgrade Runbook

A runbook can be used for each upgrade:

| Phase | Actions | Completion Evidence |
|---|---|---|
| Prepare | Inventory, baseline, target matrix, release notes | Approved upgrade record |
| Build | Update BOM, dependency tree, Java/toolchain | Clean build, zero version conflicts |
| Migrate | Fix APIs/properties/config imports/deprecations | Migration diagnostics resolved |
| Test | Unit, integration, regression, security, failure tests | Passing test reports |
| Stage | Deploy staging, run load and outage simulations | Metrics within thresholds |
| Canary | One server/small client group | Health and config revisions accurate |
| Expand | Expand in waves | Error rate and latency stable |
| Complete | All instances on target version | Post-rollout inventory matches plan |
| Close rollback | Close rollback window, retire old artifacts/keys per policy | Complete change record and audit trail |

The upgrade record should include owner, timestamps, source/target versions, configuration commits, artifact digests, test results, rollback triggers, and who holds authority to halt the rollout.

## 19. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Build passes but startup fails | Runtime/API or property removed | Read migration guide, inspect logs and compatibility verifier |
| Newer Boot with older Spring Cloud | Incompatible release train | Pick BOM matching the Boot version |
| Multiple `spring-cloud` versions in dependency tree | Overrides or BOM conflicts | Remove manual versions, inspect effective POM |
| New client cannot fetch config | Config Server/API/auth incompatible | Check Server/Client pair and OAuth2/TLS |
| Client starts but reads different values | Property precedence or profiles changed | Compare `Environment` and golden baseline |
| Bus events do not arrive | Binder, broker ACLs, or destinations changed | Check producer/consumer, queues, and event traces |
| Config Server returns `Environment` but secrets fail | Encryption keys or Vault auth incompatible | Check key overlap and secret lifecycle |
| App rolled back but config still fails | Git config removed old keys or changed labels | Revert config via new commit and check revisions |
| Rollback cannot decrypt secrets | Old key already revoked | Maintain key overlap and test rollback beforehand |
| Some replicas run different versions | Incomplete rollout or load balancer still hitting candidate | Reconcile image digests and instance inventory |
| Canary stable but broad rollout fails | Git/broker load or client scale exposes bottleneck | Load-test near production scale and roll out in small batches |

## 20. Pre-Approval Upgrade Checklist

- [ ] Compatible Java, Spring Boot, and Spring Cloud release train identified.
- [ ] Support status and latest service releases verified.
- [ ] Release notes read for every intermediate version.
- [ ] Breaking changes, deprecations, and security advisories reviewed.
- [ ] Current inventory, BOM, dependency tree, and artifact digests archived.
- [ ] Golden baseline created for `Environment` responses and property precedence.
- [ ] Config Server tested against all Config Client versions requiring support.
- [ ] Git backend, labels, branches, SSH/TLS, and `refresh-rate` tested.
- [ ] Config Data imports, legacy bootstrap, retries, and timeouts tested.
- [ ] Bus, binders, brokers, message delivery, and ACLs tested.
- [ ] Encryption keys, Vault auth, secret leases, and rotation tested.
- [ ] Regression, integration, security, and failure tests executed.
- [ ] Canary/blue-green plan and rollout stop conditions defined.
- [ ] Images, BOMs, Git revisions, and key references saved for rollback.
- [ ] Rollback rehearsed in staging.
- [ ] Designated owner authorized to make stop/rollback decisions.

## 21. Self-Check

1. Why must you choose the Spring Cloud release train based on Spring Boot version instead of upgrading modules independently?
2. What types of dependency conflicts does a BOM help prevent?
3. Why does a successful build not prove Config Client is compatible with Config Server?
4. What does `spring-boot-properties-migrator` help with, and why must it be removed after migration?
5. Which properties and behaviors belong in a golden baseline?
6. Why must you test both startup fetches and runtime refreshes?
7. What does integrating Spring Cloud Bus into Spring Cloud Stream in release train 2026.0.0 mean for dependencies and regression tests?
8. Why must you test SSH host keys, credential masking, and OAuth2 after upgrading Config Server?
9. When should Config Server be upgraded before clients, and when must they upgrade as a pair?
10. Why does keeping old and new properties side-by-side help rollback?
11. Which artifacts and metadata must be saved before rollout to enable recovery?
12. When is roll-forward safer than rollback?

Choose a staging system with Config Server, at least two Config Clients, a Git backend, and a broker if using Bus. Record baseline versions, dependency trees, `Environment` responses, startup times, refresh results, and security tests. Build a candidate using a compatible release train; run migration diagnostics, the regression matrix, and fault injection. Then deploy a canary, monitor revision/latency/error rates, and execute a controlled rollback. Finally, verify images, BOMs, Git revisions, secrets, and broker state all return to a compatible combination. Document which conditions would lead the team to choose roll-forward instead of rollback during the production release.

## Conclusion

A Spring Cloud Config upgrade is complete only when versions, configuration, backends, security, and refresh flows all pass tested contracts. Maintain reproducible baselines and revisions, test each backend according to its specifics, roll out by cohort with clear go/no-go gates, and close the rollback window only once every client has received the right configuration and old artifacts/keys are no longer needed.

## References

- [Spring Cloud — Project and Boot Compatibility Matrix](https://spring.io/projects/spring-cloud/)
- [Spring Cloud 2026.0.0 (Paddington) Release Announcement](https://spring.io/blog/2026/11/20/spring-cloud-2026-0-0-has-been-released/)
- [Spring Cloud Release Train — Supported Versions and Release Notes](https://github.com/spring-cloud/spring-cloud-release/wiki)
- [Spring Boot — Upgrading](https://docs.spring.io/spring-boot/upgrading.html)
- [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide)
- [Spring Boot — Deprecated Application Properties](https://docs.spring.io/spring-boot/appendix/deprecated-application-properties/)
- [Spring Cloud Config — Reference Documentation](https://docs.spring.io/spring-cloud-config/reference/)
- [Spring Cloud Stream — Reference Documentation](https://docs.spring.io/spring-cloud-stream/reference/)
- [Spring Cloud Bus — Reference Documentation](https://docs.spring.io/spring-cloud-bus/reference/)

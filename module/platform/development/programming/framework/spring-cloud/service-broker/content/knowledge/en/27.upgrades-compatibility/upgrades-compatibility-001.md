# Distinguishing Framework, Spring Boot, and OSB API Versions

When upgrading a service broker that uses Spring Cloud Open Service Broker, there are at least three version axes to track independently: the library/framework version, the Spring Boot version, and the Open Service Broker API (OSB API) protocol version. These three axes have compatibility relationships, but they are not synonymous.

For example, an application can use Spring Cloud Open Service Broker 4.4.1, run on a compatible Spring Boot version, and communicate with Cloud Foundry using OSB API 2.17. Upgrading the library to a new release does not automatically mean the broker has moved to a new protocol version; changing Spring Boot does not automatically alter the requests/responses sent by the platform; and configuring the OSB API version does not determine the Java runtime or framework dependencies.

Conflating these three concepts into one easily causes failures across multiple layers during an upgrade: the application fails to start due to incompatible dependencies, auto-configuration changes, controllers handle requests differently than before, or the platform rejects the API contract. This lesson helps you build a compatibility matrix and upgrade each axis in a controlled manner.

## 1. Three Independent Version Axes

| Axis | What the version represents | Example | Who controls it? |
|---|---|---|---|
| Framework/library | Java APIs, auto-configuration, service interfaces, and dependencies of Spring Cloud Open Service Broker | `spring-cloud-starter-open-service-broker:4.4.1` | Application build/dependency management |
| Spring Boot | Application runtime, auto-configuration, embedded server, Actuator, configuration, and integration testing | A Spring Boot 3.x version compatible with the library | Build/dependency management and runtime |
| OSB API | HTTP contract between the platform and broker: endpoints, headers, request/response, status codes, and semantics | OSB API `2.17` in `X-Broker-API-Version` | Platform and broker configuration/implementation |

Beyond these three main axes, the broker also depends on the Java runtime, Spring Framework, Spring Security, Reactor, database drivers, provider SDKs, database schemas, and platform extensions such as the Cloud Foundry profile. Together, these factors form a broader compatibility matrix.

```mermaid
flowchart TD
    APP[Service broker application]
    LIB[Spring Cloud Open Service Broker version]
    BOOT[Spring Boot version]
    OSB[OSB API protocol version]
    JAVA[Java runtime version]
    PLATFORM[Cloud Foundry / other platform]
    PROVIDER[Provider API and SDK]
    DB[Database schema and driver]

    APP --> LIB
    APP --> BOOT
    APP --> JAVA
    LIB --> BOOT
    BOOT --> JAVA
    PLATFORM <-->|OSB HTTP contract| OSB
    APP <-->|Implements / validates| OSB
    APP --> PROVIDER
    APP --> DB
```

The relationships in the diagram do not mean the versions must have the same number. They must be compatible according to each component's contract and support matrix.

## 2. Spring Cloud Open Service Broker Version

Spring Cloud Open Service Broker is the library/framework for building brokers according to the OSB API. The version of an artifact such as `spring-cloud-starter-open-service-broker` determines what the application can use at the Java and Spring layers:

- Service interfaces for service instances and service bindings.
- Request/response models and validation.
- Controllers for Spring MVC or Spring WebFlux.
- Auto-configuration and default beans.
- Event flow registry and operation handling.
- Integration with Spring Boot, Reactor, and related libraries.

Example Gradle dependency declaration:

```groovy
dependencies {
    implementation "org.springframework.cloud:spring-cloud-starter-open-service-broker:4.4.1"
}
```

The number `4.4.1` is the library version, not the OSB API version. It does not mean the platform must send `X-Broker-API-Version: 4.4.1`.

When upgrading the framework, read the release notes and API docs for the exact version to check:

1. Whether interfaces or methods changed names, added parameters, or changed return types.
2. Whether request/response models changed constructors, builders, fields, or validation.
3. Whether auto-configuration added/removed default beans or changed conditions.
4. Whether the event flow registry changed ordering or semantics.
5. Whether Spring MVC/WebFlux controller mappings changed.
6. Whether minimum Spring Boot, Spring Framework, Reactor, and Java dependencies changed.
7. Whether errors and HTTP statuses are mapped differently than before.

A patch upgrade might only fix bugs, but you should not assume every patch has zero behavioral impact. Review release notes, dependency changes, and test the broker in practice.

## 3. Spring Boot Version

Spring Boot manages the Spring application lifecycle: auto-configuration, embedded web server, logging, Actuator, configuration binding, dependency management, and test support.

The Spring Boot version affects:

- The underlying Spring Framework version.
- The Java baseline and runtime compatibility.
- API namespaces such as `javax.*` or `jakarta.*` across corresponding Spring generations.
- How configuration properties and auto-configuration are processed.
- Security defaults, embedded server, and HTTP stack.
- Micrometer, Actuator, and observation APIs.
- Test framework and test slices.

For example, moving from Spring Boot 2 to Spring Boot 3 typically comes with Spring Framework 6 and the Jakarta namespace. Legacy Java EE imports such as `javax.servlet.*` in servlet code may need to change to `jakarta.servlet.*`. This is a change at the Spring/Java API foundation layer, not an OSB protocol change.

When upgrading Boot, check at a minimum:

| Component | Compatibility question |
|---|---|
| Java | Do the runtime/build tools meet Boot's Java baseline? |
| Spring Framework | Are beans, lifecycle, web configuration, and APIs still compatible? |
| Spring Cloud Open Service Broker | Does the library version support the target Boot version? |
| Web stack | MVC or WebFlux; are the server adapter and security chain correct? |
| Spring Security | Have the DSL, filter chain, authentication providers, and defaults changed? |
| Actuator/Micrometer | Have metric names, health groups, endpoint exposure, and observation changed? |
| Persistence | Are Spring Data, Hibernate/JPA, JDBC drivers, and migration tools compatible? |
| Build plugin | Do Maven/Gradle plugins and compiler targets support the new JDK? |

Do not upgrade an individual `spring-boot-starter-*` to an arbitrary version while other Spring Boot modules remain on a different version. Let the Spring Boot parent or BOM manage Boot-owned dependencies.

## 4. OSB API Version

The OSB API version is the HTTP contract version between the platform and the service broker. It defines how the platform calls the broker and how the broker returns results, including:

- Catalog, provision, update, deprovision, bind, and unbind endpoints.
- The `X-Broker-API-Version` header.
- JSON request/response structures.
- Optional/required fields and semantics of context/parameters.
- HTTP status codes and error responses.
- Asynchronous operation behavior and last-operation polling.
- Capabilities such as binding retrieval, instance retrieval, plan updateability, and context updates.

Example request with the header:

```http
PUT /v2/service_instances/pg-orders-01 HTTP/1.1
Host: broker.example.com
Content-Type: application/json
X-Broker-API-Version: 2.17
Authorization: Basic <redacted>
```

The `X-Broker-API-Version` header represents the protocol version used by the platform. It is not the version of Spring Boot, Spring Cloud Open Service Broker, Java, or the provider SDK.

A framework library may support multiple OSB API versions or a set of protocol semantics; the broker needs to identify the version the platform sends and the behavior the application actually implements. Simply setting a header/version configuration does not automatically add business behavior for a capability.

### 4.1. OSB API Version Is Not the Endpoint Version

The path `/v2/...` is the API route version segment. The `X-Broker-API-Version` header carries the specific protocol version, such as `2.17`. Do not infer that every request to `/v2` uses the same feature set based solely on the path.

In the OSB API, the version header helps the platform and broker agree on a contract. The broker needs to validate the header according to its published compatibility policy and what the framework supports. If strict version validation is enabled, a request sending an unaccepted version may receive `412 Precondition Failed` depending on implementation/framework configuration. Test actual behavior rather than assuming every broker validates identically.

### 4.2. OSB API Version and Cloud Foundry Profile

Cloud Foundry adds profile-specific fields and behavior, such as context containing organization/space GUIDs, service plan access, service instance sharing, and originating identity. These extensions do not turn a Spring Cloud Open Service Broker library version into a Cloud Foundry version.

A broker must verify separately:

- The OSB API version sent by the platform.
- The Cloud Foundry profile fields actually provided by the foundation.
- The Cloud Controller version and support for the relevant fields/features.
- How the broker handles optional metadata when an older platform does not send it.

A broker may support an OSB API version without implementing every Cloud Foundry profile extension. Likewise, Cloud Foundry may support a feature that the broker has not yet advertised or implemented.

## 5. Comparison Table: Which Version Change Affects What?

| Change | Directly affected layer | Automatically changes OSB contract? | Example risk |
|---|---|---|---|
| Spring Cloud Open Service Broker 4.4.1 → newer release | Java API, controllers, auto-configuration, dependencies | Not automatically | Service interface or bean condition changes |
| Spring Boot 3.x → compatible newer release | Runtime, Spring Framework, web/security, Actuator | Not automatically | Security chain or health endpoints change |
| OSB API 2.16 → 2.17 | Platform/broker HTTP contract and semantics | Yes, if the broker chooses to support new behavior | New request fields or capabilities |
| Java 17 → newer Java runtime | Runtime, compiler, and dependency compatibility | No | Bytecode, TLS provider, or library behavior |
| Provider SDK/API version | Broker-to-provider integration | Does not change OSB protocol directly | Provider response/error schema changes |
| Database schema migration | Persistence and recovery | Does not change HTTP contract directly | Old operations cannot be read after deploy |
| Cloud Foundry foundation upgrade | Platform profile, context, and control plane behavior | Can impact integration | Context fields or feature availability change |

When reviewing an upgrade pull request, clearly state which axis is being changed. A pull request upgrading Spring Boot should not be described as "upgrade OSB API" if there is no protocol contract change.

## 6. Building a Compatibility Matrix Before Upgrading

Do not pick a version simply because it is the latest. First, build a compatibility matrix for the components currently in use and the target versions.

Illustrative matrix example:

| Component | Current | Target | Conditions to verify |
|---|---|---|---|
| Java runtime | Java 17 | Java 21 | All plugins and provider SDKs support the target runtime |
| Spring Boot | Current 3.x minor | Compatible newer minor/patch | Release notes, Java baseline, Spring Framework |
| Spring Cloud Open Service Broker | 4.4.1 | Version compatible with target Boot | API docs, auto-config, and dependency graph |
| Spring Security | BOM-managed | BOM-managed with Boot | Authentication chain and security tests |
| OSB API | 2.17 | 2.17 or newer version supported by platform | Protocol contract, header validation, and capabilities |
| Provider SDK | Current version | Compatible version | API behavior, retries, and error mapping |
| Database schema | Schema N | Schema N+1 | Migration compatible with rolling deployment |
| Platform | Current Cloud Foundry foundation | Target foundation | Context profile, service access, and sharing |

This is not a recommended version matrix for every project. Cells must be populated with real versions from your active build and running platform. If a relationship has not been verified yet, mark it `unknown` and do not treat it as compatible.

### 6.1. Classifying Compatibility Levels

Each relationship can be evaluated across these layers:

- **Source compatibility:** does the code compile after the upgrade?
- **Binary compatibility:** do compiled artifacts run against the new dependencies?
- **Runtime compatibility:** do the application context, server, and provider clients start/run properly?
- **Protocol compatibility:** do the platform and broker understand the same request/response semantics?
- **Data compatibility:** can the new version read state, operations, and schemas created by the old version?
- **Operational compatibility:** do health checks, metrics, logs, secrets, rolling deployments, and rollbacks work?

A successful build only partially proves source compatibility. It does not prove protocol, data, or operational compatibility.

## 7. Managing Dependencies with BOMs and Dependency Management

The Spring Boot BOM manages Boot ecosystem dependencies. Spring Cloud has its own release train/BOM to manage related Spring Cloud modules. Applications should use compatible BOMs instead of picking versions for individual Spring libraries manually.

Gradle example using the Spring Boot plugin and Spring Cloud BOM:

```groovy
plugins {
    id "java"
    id "org.springframework.boot" version "<boot-version>"
    id "io.spring.dependency-management" version "<dependency-management-plugin-version>"
}

dependencyManagement {
    imports {
        mavenBom "org.springframework.cloud:spring-cloud-dependencies:<compatible-cloud-release>"
    }
}

dependencies {
    implementation "org.springframework.boot:spring-boot-starter-actuator"
    implementation "org.springframework.cloud:spring-cloud-starter-open-service-broker:<osb-library-version>"
}
```

Placeholders must be replaced with compatible versions verified from release train documentation and release notes. Do not copy a set of example versions from another project without checking the corresponding Boot/Cloud matrix.

If the BOM does not manage the Spring Cloud Open Service Broker artifact in your specific configuration, pin the artifact version explicitly. Neither remove versions mechanically nor assume every release train manages every Spring Cloud subproject.

### 7.1. Maven Dependency Management

With Maven, you can import BOMs under `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>${spring-boot.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>${spring-cloud.release}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

When the parent POM is already `spring-boot-starter-parent`, part of Boot's dependency management is already inherited. Avoid redundant BOM/parent declarations. When importing multiple BOMs, understand dependency management ordering and precedence to avoid unintended version overrides.

### 7.2. Do Not Mix Versions Arbitrarily

Risky configuration example:

```groovy
dependencies {
    implementation "org.springframework:spring-context:6.x.y"
    implementation "org.springframework:spring-webflux:6.a.b"
    implementation "org.springframework.boot:spring-boot-starter-webflux:3.c.d"
}
```

Mismatched Spring Framework versions can cause `NoSuchMethodError`, `ClassNotFoundException`, or context initialization failures. Let the BOM manage modules from the same release train unless an override is verified and documented.

## 8. Inspecting the Actual Dependency Graph

Dependency declarations in a build file do not show the full final resolved versions. Transitive dependencies can pull in a different version than expected.

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-boot --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-cloud-open-service-broker --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-framework --configuration runtimeClasspath
```

With Maven:

```bash
./mvnw dependency:tree
./mvnw dependency:tree -Dincludes=org.springframework.boot
./mvnw dependency:tree -Dincludes=org.springframework.cloud
./mvnw help:effective-pom
```

Check:

- Are there multiple Spring Framework versions on the runtime classpath?
- Do Spring Boot modules share the same version?
- Is Spring Security properly managed by the BOM?
- Are Reactor and Netty on compatible versions?
- Which dependencies and versions does Spring Cloud Open Service Broker pull in?
- Are there legacy dependencies using `javax.*` in an application that has moved to Jakarta?
- Does the provider SDK pull in logging, Jackson, or HTTP client versions that cause conflicts?

If an override exists, document which dependency needs overriding, why, its scope of impact, and which tests prove it is safe.

## 9. Managing the OSB API Version in the Broker

The protocol version must be treated as a separate configuration/contract. The platform sends `X-Broker-API-Version`; the broker defines the supported versions and how requests are handled.

Framework configuration example:

```yaml
spring:
  cloud:
    openservicebroker:
      api-version: 2.17
```

In Spring Cloud Open Service Broker, you can configure a `BrokerApiVersion` bean to control version checking according to the API of the framework version in use:

```java
@Configuration(proxyBeanMethods = false)
public class BrokerProtocolConfiguration {

    @Bean
    BrokerApiVersion brokerApiVersion() {
        return new BrokerApiVersion("2.17");
    }
}
```

Properties and bean APIs must be verified against the exact Spring Cloud Open Service Broker version in the project. When a specific version is configured, the framework can check the platform header and reject mismatched versions according to that version's behavior. If strict version checking is not configured, default behavior may differ; do not rely on defaults without testing.

### 9.1. Version Checking Is Not Feature Implementation

Suppose the broker configures version `2.17`. That does not automatically mean:

- The broker supports every optional field of OSB 2.17.
- The catalog advertises the right capabilities.
- Provision/update/bind properly handle all new requests.
- Async operations comply with all semantics.
- The platform has enabled or supports proprietary extensions.

The application must implement and test the corresponding behavior before accepting a protocol version. If only a subset is supported, advertise capabilities accurately and handle unsupported features per the contract.

### 9.2. Accepting Multiple Protocol Versions

If the broker serves multiple platforms or platforms upgrade asynchronously, you may need to support multiple OSB API versions during a transition period. Clearly determine:

1. Whether the framework supports version negotiation/ranges or only exact version checks.
2. Whether request models preserve field differences across versions.
3. Whether the broker can handle old and new requests using the same domain model.
4. Whether responses are compatible with each platform version.
5. When to deprecate old version support and how to notify platform owners.

Do not write a custom version parser using string comparison such as `"2.9" > "2.17"`. If version comparison is needed, use a parser/version type with clear semantics. Protocol compatibility is also not just numeric comparison; feature and semantic checks are required.

## 10. OSB Protocol Compatibility When Adding or Changing Fields

When upgrading the OSB API version or supporting a new platform profile, evaluate each field:

| Change | Compatibility impact | Handling approach |
|---|---|---|
| Adding an optional request field | Usually compatible if the broker ignores unknown fields and older platforms omit it | Deserialize/validate flexibly; add tests with the field absent |
| Adding a required field | Can break older platforms | Require only when the protocol version/capability guarantees the platform sends it |
| Renaming a field or changing its data type | Breaking change | Maintain compatibility adapters or version-specific mappings |
| Removing a response field used by the platform | Can break consumers | Deprecate, observe usage, and plan removal |
| Changing HTTP status semantics | Can cause wrong platform retries or polling | Contract tests and coordinated platform migration |
| Changing async behavior | Affects operation polling and timeouts | Test `accepts_incomplete`, operation IDs, and last operation |
| Changing catalog capabilities | Alters platform behavior | Update catalog in a controlled way and test against the platform |

With the Cloud Foundry profile, fields such as annotations may be optional and only appear on supporting foundation/Cloud Controller versions. The broker should handle absent fields according to its compatibility policy rather than assuming every foundation sends everything.

## 11. Upgrading Spring Boot and Libraries Without Changing the OSB Contract

A safe strategy is to keep the OSB API version unchanged while upgrading the runtime/framework. That way, if contract tests still pass, regressions can be attributed more easily to Java/Spring/dependency changes.

Recommended sequence:

1. Choose a target Spring Boot version supported by the Java runtime and Spring Cloud Open Service Broker.
2. Choose a compatible Spring Cloud release train/BOM.
3. Choose the corresponding Spring Cloud Open Service Broker artifact version.
4. Keep the OSB API version and catalog contract unchanged in the first upgrade.
5. Update code for API deprecations, namespaces, or auto-configuration changes.
6. Run unit, context, integration, and OSB contract tests.
7. Deploy to staging with the same catalog and protocol version.
8. Perform canary/rolling deployment and monitor operation failures, latency, and provider errors.
9. Only after the runtime is stable, consider upgrading the OSB API version or enabling new capabilities in a separate change.

Separating runtime and protocol changes reduces the number of variables in a single release.

## 12. Controlled OSB API Version Upgrades

When a protocol version upgrade is needed, follow a dedicated process:

1. Read the spec/release notes for the target OSB API version.
2. Identify new or changed fields, endpoints, headers, status codes, and behaviors.
3. Identify which version the platform currently runs and when it can upgrade.
4. Verify the framework version has models/controllers supporting the required contract.
5. Add adapters for old/new requests if necessary.
6. Update catalog capabilities only after implementation is complete.
7. Add contract tests for both old and new versions.
8. Roll out the broker first or in the sequence supported by the platform.
9. Monitor actual version headers and request compatibility.
10. Deprecate old version support only after platform owners confirm migration is complete.

Do not bump version headers/configs just to "keep up with newer numbers." There should be a clear reason around features, security, interoperability, or platform support.

## 13. Database Schema and Operation Compatibility

Brokers persist state across multiple application versions. Upgrading the framework or protocol can change how requests, operation state, provider metadata, or catalog snapshots are serialized. Ensure the new version can read data written by the previous version.

Examples of data a schema may store:

| Data | Upgrade risk |
|---|---|
| Service instance state | New/renamed enums cause deserialization failures |
| Binding credentials reference | Secret store path or key version changes |
| Operation record | New state is not understood by older workers |
| Request fingerprint | Changed canonicalization causes old retries to be treated as new requests |
| Provider resource metadata | New SDK changes response models or ID mappings |
| Catalog snapshot | Plan/service IDs or capabilities change |

### 13.1. Expand-and-Contract Migration

A safe process:

1. **Expand:** add new columns/tables/fields in a state compatible with old code.
2. **Dual read/write or backfill:** new code reads both old and new data and writes in a compatible format during the transition.
3. **Migrate:** convert old data in batches and verify results.
4. **Switch:** move all replicas to the new format.
5. **Contract:** remove old fields only after no code/worker still needs them.

Do not deploy breaking schema changes before old application versions are removed from the cluster. For brokers with async workers, account for older workers still processing operations before dropping old state formats.

### 13.2. Preserving Idempotency Compatibility

If the fingerprint algorithm or idempotency scope changes, retry requests from the platform may no longer match old records. Store a `fingerprint_version` and keep reader logic for old versions throughout the operation retention period. Do not change canonicalization without a migration or compatibility adapter.

## 14. Multi-Layer Compatibility Testing

A testing strategy must verify both dependencies/runtime and the OSB protocol.

| Test layer | Scope | What it catches |
|---|---|---|
| Dependency resolution | Inspect BOM and `runtimeClasspath` | Version conflicts, unexpected transitive dependencies |
| Compile/source | Compile all modules | Removed/changed API signatures, namespace mismatches |
| Application context | Boot Spring context and inspect beans | Auto-configuration back-offs, missing beans, duplicate beans |
| Unit | Test services/use cases and mappers | Business behavior changes |
| OSB contract | Send requests/responses per spec version | Endpoints, JSON fields, status codes, and async semantics |
| Platform integration | Run with Cloud Foundry or platform test harness | Profile fields, authentication, plan access, and binding |
| Persistence compatibility | Read old records, migrations, and rollbacks | Schema/state incompatibilities |
| Runtime smoke | Startup, health, catalog, and provider sandbox | Config, TLS, secret, or provider SDK errors |
| Load/resilience | Retries, timeouts, concurrent requests, and multi-replica | Latency regressions, duplicate side effects, deadlocks |

### 14.1. Contract Tests for Protocol Versions

A test suite should verify:

- Requests with a supported `X-Broker-API-Version` are accepted.
- Unsupported versions are handled according to the published policy.
- Absent optional request fields do not crash the broker.
- New request fields do not drop data when mapping into the domain model.
- HTTP statuses and error bodies match OSB semantics.
- Async responses return an operation ID and last-operation polling works.
- The catalog advertises only capabilities the broker actually supports.

### 14.2. Version Matrix Testing

When multiple platform versions exist, run the contract suite across a matrix:

| Broker build | Platform OSB version | Outcome to verify |
|---|---|---|
| Current build | Production version | Baseline without regression |
| New build | Production version | Framework upgrade does not break the old protocol |
| New build | Target version | New protocol works |
| Rollback build | Production version | Rollback can still read state and operations |

You do not need to test every imaginable combination. Prioritize the current production versions, target versions, and realistic rollback versions.

## 15. Step-by-Step Upgrade Process

An upgrade can be divided into phases:

```mermaid
flowchart TD
    INVENTORY[Inventory Java, Boot, Cloud, OSB API, provider, schema]
    MATRIX[Build compatibility matrix]
    TARGET[Select target versions from release notes]
    DEP[Align BOM and dependency graph]
    CODE[Update API/namespace/deprecated code]
    TEST[Compile, context, unit, contract, and integration tests]
    STAGING[Deploy staging with protocol contract kept stable]
    OBS[Monitor latency, errors, and operation state]
    PROMOTE[Promote / rolling production deploy]
    VERIFY[Smoke test and verify rollback]

    INVENTORY --> MATRIX --> TARGET --> DEP --> CODE --> TEST
    TEST -->|Fail| CODE
    TEST -->|Pass| STAGING --> OBS
    OBS -->|Regression| CODE
    OBS -->|Stable| PROMOTE --> VERIFY
```

### 15.1. Before Upgrading

- Record current versions from the build and runtime, not inferred from module names.
- Save the dependency tree/effective POM as a baseline.
- Identify the platform OSB API version via configuration and redacted request logs.
- Record the currently advertised catalog, service IDs, plan IDs, and capabilities.
- Check schema state, active operations, and queue backlog.
- Verify backups/restores and rollback artifacts.
- Read breaking changes and deprecation notes for every component.

### 15.2. During the Upgrade

- Upgrade clearly related dependency groups together.
- Do not simultaneously change protocol behavior if the goal is only a framework/runtime upgrade.
- Fix deprecated APIs and namespaces according to compiler errors.
- Inspect auto-configuration conditions and the bean graph.
- Run contract tests after every change that could impact endpoints.
- Keep the schema compatible with the old application version during rolling deployments.

### 15.3. After Upgrading

- Check startup, readiness, and dependency health.
- Query the catalog using platform credentials/test client.
- Test provision/bind/unbind/deprovision in a sandbox.
- Test async operations and polling.
- Monitor HTTP 4xx/5xx responses, operation failures, and provider latency.
- Check actual incoming request version headers.
- Verify all replicas are running the intended image/dependency versions.
- Save test results and the updated compatibility matrix.

## 16. Deprecation and Version Support Policy

A service broker should clearly publish supported versions and end-of-support timelines. The policy may cover:

- Built and tested framework versions.
- Supported Spring Boot/Java runtimes.
- Accepted OSB API versions.
- Integration-tested platform versions.
- Validated provider API/SDK versions.
- Database schema migration compatibility window.

When retiring a protocol version or capability:

1. Identify which consumers/platforms still use it.
2. Record version headers and request patterns without sensitive data.
3. Notify platform owners and publish the migration schedule.
4. Provide a parallel-run period or compatibility adapter if needed.
5. Remove support only after verifying no consumers still depend on it.

Do not use a single version number in release documentation to represent the entire compatibility matrix.

## 17. Common Pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Confusing Spring Cloud Open Service Broker version with OSB API version | Misconfigured headers or misunderstood contract | List artifact names and protocol versions separately |
| Assuming upgrading Boot upgrades the OSB API | Platform may still send old versions; behavior does not change as expected | Manage the protocol version separately |
| Choosing Boot and Cloud versions independently | Dependency conflicts or context fails to start | Use a compatible release train/BOM |
| Overriding individual Spring Framework modules | `NoSuchMethodError`, `ClassNotFoundException` | Let the BOM manage them; document and test any justified override |
| Only compiling after an upgrade | Runtime or protocol may still fail | Run context, integration, and contract tests |
| Only changing the `api-version` property | Does not implement new fields/capabilities automatically | Implement behavior and test before advertising |
| Comparing versions as strings | Incorrectly compares `2.9` and `2.17` | Use a version parser with clear semantics |
| Ignoring the Cloud Foundry profile | Missing context or sharing behavior | Test foundation/CAPI versions and optional fields |
| Breaking schema migration during rolling deploy | Old replicas cannot read new data | Use expand-and-contract |
| Changing fingerprint without versioning | Old retries may cause duplicate side effects | Store fingerprint version and support reading old formats |
| Dropping an old API version too early | Un-upgraded platforms cannot call the broker | Maintain a deprecation window and telemetry |

## 18. Compatibility Checklist

- [ ] Record Java, Spring Boot, Spring Cloud Open Service Broker, and OSB API versions separately.
- [ ] Record the Spring Cloud release train/BOM, provider SDK, and database schema versions as well.
- [ ] Verify the Java baseline and Boot/Cloud compatibility matrix.
- [ ] Let the BOM manage ecosystem dependencies; avoid ad-hoc version overrides.
- [ ] Inspect the resolved runtime dependency graph.
- [ ] Read release notes, migration guides, and deprecation notes for every version.
- [ ] Verify the OSB API version via `X-Broker-API-Version` and broker policy.
- [ ] Do not treat version checking as proof that the broker implements every capability.
- [ ] Verify the Cloud Foundry profile and platform-specific fields separately from the core OSB version.
- [ ] Keep the protocol contract stable when upgrading only the framework/Boot.
- [ ] Use contract tests for both old and target versions.
- [ ] Keep database and operation state compatible during rolling deployments.
- [ ] Version fingerprints if idempotency semantics change.
- [ ] Have staging, canary, monitoring, and rollback plans in place.
- [ ] Publish a clear support matrix and deprecation window.

## 19. References

- [Open Service Broker API v2.17 Specification](https://github.com/openservicebrokerapi/servicebroker/blob/v2.17/spec.md)
- [Spring Cloud Open Service Broker 4.4.1 — Reference Guide](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/reference/)
- [Spring Cloud Open Service Broker — API Documentation](https://docs.spring.io/spring-cloud-open-service-broker/docs/4.4.1/apidocs/)
- [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html)
- [Spring Boot — Upgrading](https://docs.spring.io/spring-boot/how-to/upgrading.html)
- [Spring Cloud — Supported Versions](https://spring.io/projects/spring-cloud#overview)
- [Spring Cloud — Release Train Reference](https://docs.spring.io/spring-cloud-release/reference/)
- [Spring Framework — Upgrading](https://docs.spring.io/spring-framework/reference/overview.html)

Versions `4.4.1` and `2.17` in the examples only illustrate two independent axes. When choosing real versions, cross-check release notes, system requirements, the Spring Cloud compatibility matrix, and your running platform's capabilities. Never upgrade one axis based solely on the version number of another.

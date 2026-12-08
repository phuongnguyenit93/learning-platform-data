# Managing Dependency Versions and Testing Cloud Adapter Layers in Java

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Alibaba Cloud Java SDK V1 (Classic)**, **SDK V2.0 (Darabonba/Tea)**, and the **asynchronous SDK**; select the right Maven coordinates, API version, and Java runtime for each product.
2. Manage **direct and transitive dependencies**, Maven dependency mediation, Gradle constraints, BOMs/platforms, dependency locks, exclusions, and binary compatibility.
3. Pin Java SDK versions, Credentials, Tea/OpenAPI runtimes, HTTP transports, and plugins; generate **dependency trees and SBOMs**, scan for vulnerabilities, and plan upgrades.
4. Design **ports-and-adapters**, decoupling domain/application use cases from Alibaba Cloud SDK request/response models, exceptions, pagination, credentials, endpoints, retries, and timeouts.
5. Implement an adapter that reads **ECS instances** via **`DescribeInstances`** using secure credentials and **read-only permissions**.
6. Write **unit tests** with fakes/Mockito for business ports, mappers, validation, and pagination without network access or AccessKeys.
7. Write **adapter contract tests** using fake transports or WireMock to verify serialization, mapping, non-2xx handling, throttling, malformed responses, timeouts, and request correlation.
8. Organize separate **integration tests** against an Alibaba Cloud lab account, verifying Region/VPC/RAM, costs, quotas, cleanup, and isolation from production.
9. Build CI/CD gates: compilation, unit tests, dependency convergence, SBOM/security scanning, conditional integration tests, artifact provenance, canarying, and rollbacks.
10. Diagnose **`NoSuchMethodError`, `ClassNotFoundException`, `TeaException`, `TeaUnretryableException`, signature/endpoint mismatches, throttling, and credential refresh failures**.

## 1. Context: When Cloud SDKs Leak Directly Into Business Code

In the **CLOUD_PROVIDERS_ALIBABA** module, Spring Boot/Java applications integrate with **ECS, VPC, OSS, RDS, ACK, Function Compute, RocketMQ, CloudMonitor**, and other OpenAPIs to manage infrastructure. An internal platform application might use ECS OpenAPI to list virtual machines, the OSS SDK to store files, and RAM/STS to obtain credentials.

Here is an approach to avoid:

~~~java
// Anti-pattern: business layer coupled directly to SDK structures and credentials.
public class InstanceBusinessService {
    public Object findMachines() throws Exception {
        var config = new com.aliyun.teaopenapi.models.Config()
            .setAccessKeyId("hard-coded-id")       // DO NOT DO THIS
            .setAccessKeySecret("hard-coded-key")  // DO NOT DO THIS
            .setEndpoint("ecs.cn-hangzhou.aliyuncs.com");
        var sdk = new com.aliyun.ecs20140526.Client(config);
        return sdk.describeInstances(
            new com.aliyun.ecs20140526.models.DescribeInstancesRequest()
                .setRegionId("cn-hangzhou"));
    }
}
~~~

Consequences:

- Upgrading **`ecs20140526`** can change generated models, forcing edits across many business classes.
- Transitive dependencies **`tea`, `tea-openapi`, `credentials-java`** conflict with other SDKs, causing **`NoSuchMethodError`** at runtime.
- Unit tests end up calling the real cloud or becoming brittle to mock, adding **cost, flakiness, and credential leakage risks**.
- SDK exceptions leak into business APIs instead of domain errors like **`PermissionDenied`, `TemporarilyUnavailable`, `RateLimited`**.
- **Timeouts, retries, pagination, quotas, and `RequestId` handling** cannot be governed in one consistent place.
- Tests accidentally running with write permissions can create or delete real ECS resources.

**Solution:** Confine SDKs inside **infrastructure adapters**, govern dependencies in the build system, and layer your tests. A business use case knows **"return the list of cloud VMs"** without needing to know what Java class `DescribeInstancesResponseBody` is.

~~~mermaid
flowchart LR
    API["Spring REST / Internal CLI"] --> APP["Application Use Case"]
    APP --> PORT["CloudInstanceCatalog port"]
    PORT -. "Implemented by" .-> ADAPTER["AlibabaEcsAdapter"]
    ADAPTER --> SDK["ECS Java SDK V2"]
    SDK --> CREDS["Credentials Provider"]
    SDK --> HTTP["HTTPS / VPC Endpoint"]
    HTTP --> ECS["Alibaba Cloud ECS OpenAPI"]
    APP -. "Unit test" .-> FAKE["FakeCloudInstanceCatalog"]
    ADAPTER -. "Adapter test" .-> TEST["Mock transport / WireMock"]
~~~

### 1.1. Three Boundaries to Lock Down

| Boundary | Allowed dependencies | Avoid |
| --- | --- | --- |
| **Domain / application** | Java records/value objects, port interfaces, business errors | Importing `com.aliyun` models or credentials |
| **Infrastructure adapter** | SDK clients, generated requests/responses, credentials, HTTP/timeouts | Letting raw SDK exceptions escape to public APIs |
| **Build / operations** | Maven/Gradle, BOMs, locks/SBOMs, test suites, deployment secrets | Using `LATEST`/`RELEASE` or uncontrolled plugin upgrades |

### 1.2. From Runtime Failures to Operational Costs

Suppose Service A pulls in the ECS V2 SDK, Service B pulls in the OSS V2 SDK, and an admin module still pulls in SDK V1. When assembled into a Spring Boot fat JAR, Maven resolves one version of `com.aliyun:credentials-java` or `tea-openapi`. That resolved version may lack a method expected by one of the SDKs.

Compilation of each module passes; application startup passes too; only when calling the ECS OpenAPI at runtime does **`java.lang.NoSuchMethodError`** appear. Without adapter tests exercising the actual SDK call path, the defect ships to production. Such a release can leave automated ECS/VPC/OSS provisioning half-finished, and rolling back the JAR will not automatically clean up orphaned cloud resources.

## 2. Selecting the Right Java SDK and Maven Coordinates

### 2.1. Differences Across SDK V1, V2.0, and Asynchronous

| SDK line | Example Maven coordinates | Java client package | Notes |
| --- | --- | --- | --- |
| **Classic Java SDK V1** | `com.aliyun:aliyun-java-sdk-core` + `com.aliyun:aliyun-java-sdk-ecs` | `com.aliyuncs.*` | Legacy use; plan migration |
| **Java SDK V2.0** | `com.aliyun:ecs20140526` | `com.aliyun.ecs20140526.*` | Generated models, Tea runtime, recommended |
| **Java SDK V2 generic call** | `com.aliyun:tea-openapi` | `com.aliyun.teaopenapi.*` | Requires API metadata, signing, and request parameters |
| **Asynchronous SDK** | Product-specific artifact/package | `com.aliyun.sdk.service.*` | Does not share V2 synchronous clients/models |
| **Other product-specific SDKs** | OSS V1/V2, SLS, MQ | Product-dependent | Do not force one request signature style across all |

Per Alibaba Cloud's **Upgrade V1 SDK to V2 SDK** guide, Classic and Darabonba are **not API-compatible**, yet can **coexist side by side** via distinct Maven coordinates and packages during migration. Never change only the `artifactId` while keeping old imports.

### 2.2. API Version in `artifactId` Differs From the JAR Release Version

~~~text
com.aliyun:ecs20140526:5.3.0
            └───────┘ └───┘
          API version   Maven library release
           2014-05-26

com.aliyun:vpc20160428:7.12.0
            └───────┘ └────┘
          API version   Maven library release
           2016-04-28
~~~

2026 ECS documentation illustrates **`ecs20140526:5.3.0`**, and ECS/VPC creation docs illustrate **`vpc20160428:7.12.0`**. These are **illustrative versions cited from official docs**, **not claims of the latest Maven Central releases**. In real projects, check **SDK Center → product → Java V2 → Install**, changelogs, breaking changes, and Security Advisories.

**Never rename `ecs20140526` to `ecs2026...`** simply because the calendar year is 2026; API version and library release number are separate concepts.

### 2.3. Common Runtime Dependencies of SDK V2

Per **V2.0 Java SDK – Common dependencies (06/2026)**, these libraries are typically brought in **transitively**:

| Artifact (`com.aliyun` group) | General role |
| --- | --- |
| `tea` | Tea model/exception runtime |
| `tea-util` | `RuntimeOptions` and helpers |
| `tea-openapi` | OpenAPI client/config routines |
| `credentials-java`, `credentials-api` | Credential providers and rotation |
| `openapiutil` | OpenAPI normalization and signing |
| `tea-xml` | XML serialization when required by an API |
| `alibabacloud-gateway-spi` | Client gateway extensibility |

**Do not declare all of the above as direct dependencies by habit.** Add them directly only when your code explicitly references their APIs or requires a verified version override; overriding versions carelessly can break binary compatibility for another SDK.

### 2.4. Multi-Dimensional Version Compatibility

~~~mermaid
flowchart TB
    SDK["Product SDK version"] --> BIN["Tea/OpenAPI/Credentials runtime"]
    SDK --> API["OpenAPI schema/version"]
    SDK --> JAVA["JDK compatibility"]
    SDK --> HTTP["HTTP transport/TLS"]
    BIN --> APP["Spring Boot + other SDKs"]
    HTTP --> NET["Region/endpoint/VPC/proxy"]
    APP --> TESTS["Unit + adapter + integration tests"]
    API --> TESTS
    NET --> TESTS
~~~

Even a minor version bump can alter model shapes, HTTP defaults, exception mappings, or credential behavior. **Never treat SemVer as an absolute guarantee across generated SDKs.** Verify compilation, runtime classpath, and OpenAPI contract behavior before release.

## 3. Maven: Pinning Versions, BOMs, and Controlling Transitive Dependencies

### 3.1. Pin Product SDKs Directly and Centralize Versions With Properties

Example Spring Boot 3.5 lab project on Java 21, using product SDK versions from **Alibaba Cloud ECS/VPC examples (04/2026)**:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.shop</groupId>
  <artifactId>cloud-ecs-adapter</artifactId>
  <version>1.0.0</version>
  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.0</version>
    <relativePath/>
  </parent>
  <properties>
    <java.version>21</java.version>
    <alibaba.ecs.sdk.version>5.3.0</alibaba.ecs.sdk.version>
    <alibaba.vpc.sdk.version>7.12.0</alibaba.vpc.sdk.version>
  </properties>
  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>com.aliyun</groupId>
        <artifactId>ecs20140526</artifactId>
        <version>${alibaba.ecs.sdk.version}</version>
      </dependency>
      <dependency>
        <groupId>com.aliyun</groupId>
        <artifactId>vpc20160428</artifactId>
        <version>${alibaba.vpc.sdk.version}</version>
      </dependency>
    </dependencies>
  </dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.aliyun</groupId>
      <artifactId>ecs20140526</artifactId>
    </dependency>
    <!-- Add vpc20160428 only when this module actually calls VPC OpenAPI. -->
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-test</artifactId>
      <scope>test</scope>
    </dependency>
  </dependencies>
</project>
~~~

**This is a minimal `pom.xml` usable as a lab skeleton** when Maven repositories allow artifact downloads; apply your repository's build plugins and real test configuration. Pinned versions are not "latest"; upgrade intentionally via PRs and CI gates. Do not declare the VPC SDK when the module only reads ECS.

**Key distinctions:**

- `<dependencies>` adds libraries to the classpath.
- `<dependencyManagement>` **manages** versions/scopes when declared; it **does not automatically add** artifacts to the classpath.
- Importing a **BOM** aligns versions across a family of artifacts; **do not assume Alibaba Cloud publishes one universal BOM covering every product SDK** equivalent to the Spring Boot BOM.
- The Spring Boot parent manages many web/test/Jackson libraries; product SDKs alongside transitive Tea libraries still require conflict review.

### 3.2. One BOM Does Not Resolve Every Conflict

Suppose two product SDKs pull in:

~~~text
cloud-platform
├── com.aliyun:ecs20140526:5.3.0
│   └── com.aliyun:tea-openapi:A
│       └── com.aliyun:credentials-java:X
└── com.aliyun:vpc20160428:7.12.0
    └── com.aliyun:tea-openapi:B
        └── com.aliyun:credentials-java:Y
~~~

**`A`/`B`/`X`/`Y` are hypothetical placeholders, not the real dependency trees of those exact releases.** Maven picks the "nearest" dependency definition in the tree—or the first declared at equal depth. The nearest version might lack methods expected by the other SDK.

When conflicts occur, never blindly add "the newest version" at the top of `<dependencies>`. Follow this workflow:

1. Run `mvn dependency:tree` and trace every path pulling `com.aliyun`.
2. Identify the missing API/method from the stack trace (e.g., `com.aliyun.credentials.Client.getCredential()`).
3. Inspect release notes/changelogs and **API compatibility** for Tea/Credentials across both SDK lines.
4. Pick a **resolved version** supported by both SDKs, aligning it via `<dependencyManagement>` if needed.
5. Add **adapter tests** exercising real call paths of both SDKs—not just `mvn compile`.
6. Enforce locks, SBOMs, and version reviews to prevent regressions.

Alibaba Cloud's **Java SDK FAQ (2026)** explicitly lists **`NoSuchMethodError`** caused by dependency mediation, stale caches, compile vs. runtime classpath mismatches, and incompatible Credentials/Tea versions.

### 3.3. Dependency Tree, Effective POM, and Resolution Inspection

~~~bash
# Run only in a standalone sample project when needed; do not run during authoring.
mvn -version
mvn -q help:effective-pom
mvn dependency:tree
mvn dependency:tree -Dincludes=com.aliyun
mvn dependency:tree -Dverbose
mvn dependency:analyze
mvn -U -DskipTests clean package
~~~

Explanation:

- `dependency:tree` shows **Maven's actual resolved graph**, which matters more than what you assume is in your POM.
- `-Dverbose` reveals branches omitted due to conflict or duplication depending on plugin version.
- `dependency:analyze` detects used-but-undeclared or unused-declared dependencies, though reflection and annotation processors can cause false positives requiring review.
- `-U` forces Maven to refresh remote metadata/SNAPSHOTs; **never use `-U` as a mechanism to silently auto-upgrade versions** in production. When clearing broken Maven caches, delete the specific corrupted artifact directory rather than wiping all of `~/.m2`.
- `help:effective-pom` can be huge and contain repository configuration; never print secrets from CI `settings.xml`.

### 3.4. Maven Enforcer: Fail Builds Instead of Discovering Bugs at Runtime

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-enforcer-plugin</artifactId>
      <version>3.6.2</version>
      <executions>
        <execution>
          <id>enforce-versions-and-dependencies</id>
          <goals><goal>enforce</goal></goals>
          <configuration>
            <rules>
              <requireJavaVersion>
                <version>[21,22)</version>
              </requireJavaVersion>
              <requireReleaseDeps/>
              <requireUpperBoundDeps/>
              <!-- Add dependencyConvergence scoped across a compatible tree
                   once transitive conflicts have been resolved. -->
            </rules>
            <fail>true</fail>
          </configuration>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

This is a **reference configuration snippet**; verify approved Enforcer plugin versions in your repository first. `requireUpperBoundDeps` requires that resolved dependency versions are never older than any transitive upper bound. `dependencyConvergence` is stricter: every path to an artifact must converge on the exact same version. Rules may fail even for legitimately published SDKs; **never disable the rule project-wide** to silence a conflict—analyze scope and apply time-bounded waivers where justified.

Additional useful rules:

- `requirePluginVersions` prevents unpinned Maven plugin versions.
- `requireMavenVersion` / `requireJavaVersion` guard the build runtime.
- `banDuplicatePomDependencyVersions` catches duplicate dependency blocks.
- Ban `-SNAPSHOT` dependencies in release builds, allowing exceptions only under approved time-boxed waivers.

### 3.5. Exclusions Are Not a Permanent "Fix" Button

~~~xml
<dependency>
  <groupId>com.aliyun</groupId>
  <artifactId>ecs20140526</artifactId>
  <version>${alibaba.ecs.sdk.version}</version>
  <exclusions>
    <!-- ILLUSTRATIVE ONLY: never exclude tea-openapi in production
         without a tested compatible replacement version. -->
    <exclusion>
      <groupId>com.aliyun</groupId>
      <artifactId>tea-openapi</artifactId>
    </exclusion>
  </exclusions>
</dependency>
~~~

**The example above is a negative example**, not something to copy: excluding a required library triggers `ClassNotFoundException`. If you must exclude an incompatible transitive version, declare a compatible replacement in `<dependencyManagement>` and verify with tests. Document **reason, owner, issue ID, and removal criteria** for every exclusion.

## 4. Gradle: Platforms, Version Catalogs, and Dependency Locking

Maven and Gradle resolve dependency versions differently. Per **Gradle dependency locking** and **Gradle platforms**:

| Mechanism | Maven | Gradle |
| --- | --- | --- |
| Pin direct SDK version | POM version/property | Version in `build.gradle(.kts)` or version catalog |
| Central dependency constraints | `dependencyManagement` / BOM | `platform` / `enforcedPlatform` / `constraints` |
| Lock resolved transitive graph | Pinning versions + plugins/workflows | Gradle lockfiles per configuration |
| Inspect why a version was chosen | `dependency:tree` / `effective-pom` | `dependencyInsight` / `dependencies` |
| Security / SBOM | CycloneDX Maven + scanner | CycloneDX Gradle + scanner |

Example **Gradle Kotlin DSL** for an ECS adapter module:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

dependencies {
    implementation("com.aliyun:ecs20140526:5.3.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.12.0")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

dependencyLocking {
    lockAllConfigurations()
}

tasks.test {
    useJUnitPlatform()
}
~~~

Test versions shown are **illustrative pins**. In Spring Boot projects using `io.spring.dependency-management` or Spring Boot's Gradle platform, align test libraries with the Spring Boot BOM rather than overriding JUnit blindly.

Gradle inspection commands:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency credentials-java \
  --configuration runtimeClasspath
./gradlew dependencies --write-locks
./gradlew test
~~~

**Commit Gradle lockfiles to version control.** A version catalog centralizes coordinates, yet **does not lock resolution by itself** against transitive constraints or platforms. For multi-module builds, lock all relevant configurations and forbid dynamic versions like `5.+` or `latest.release` in releases.

### 4.1. Aim for "Minimum Diff" During Upgrades

Example PR scope:

~~~text
Before:
  ECS SDK 5.1.x + Tea version resolved X
After:
  ECS SDK 5.3.0 + Tea version resolved Y

Do NOT also:
  upgrade JDK 17 → 21
  migrate SDK V1 → V2
  switch HTTP transport
  rotate all credentials
  change VPC endpoint
in the same unreviewable PR.
~~~

Large migrations belong across separate PRs and canary stages so regressions isolate cleanly. **Pinning and locking** do not mean **never upgrading**: maintain regular CVE scanning and scheduled compatibility testing.

## 5. Designing Cloud Adapters With Ports-and-Adapters

### 5.1. Package / Module Boundaries

Sample layout:

~~~text
cloud-platform/
  domain/
    CloudVm.java
    CloudQueryFailure.java
  application/
    EcsQueryPort.java
    CloudVmInventoryService.java
  infrastructure/
    alibaba/
      AlibabaEcsQueryAdapter.java
      AlibabaSdkClientConfig.java
      EcsSdkErrorMapper.java
  api/
    CloudVmController.java
  test/
    FakeEcsQueryPort.java
    CloudVmInventoryServiceTest.java
    AlibabaEcsQueryAdapterTest.java
~~~

Each listed entry is a **separate Java source file**, not multiple `public` classes stuffed into one file. Examples focus on read-only ECS operations to avoid spinning up cloud resources during learning exercises.

### 5.2. Domain Models Independent of Alibaba Cloud

~~~java
// domain/CloudVm.java
package com.example.cloud.domain;

public record CloudVm(String id, String status, String regionId) {
    public CloudVm {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Instance id is required");
        }
        if (regionId == null || regionId.isBlank()) {
            throw new IllegalArgumentException("Region id is required");
        }
    }
}
~~~

Never expose `DescribeInstancesResponse` in controller response contracts. When Alibaba changes generated model structures or adds fields, your domain layer stays insulated unless business needs truly change.

### 5.3. Port and Paginated Result

~~~java
// application/EcsQueryPort.java
package com.example.cloud.application;

import com.example.cloud.domain.CloudVm;
import java.util.List;

public interface EcsQueryPort {
    EcsPage listPage(String regionId, int pageSize, String nextToken);

    record EcsPage(List<CloudVm> items, String nextToken) {
        public EcsPage {
            items = List.copyOf(items);
        }
    }
}
~~~

This is a **business-facing port** with zero `com.aliyun.*` dependencies. In multi-module projects, place the port in the domain/application module so **dependencies point inward from adapters toward core**.

### 5.4. Application Service With Bounded Pagination

ECS `DescribeInstances` supports `MaxResults` and `NextToken` per ECS documentation. Never write an unbounded loop in case the cloud API returns a repeating token, omits fields, or receives an oversized page limit.

~~~java
// application/CloudVmInventoryService.java
package com.example.cloud.application;

import com.example.cloud.domain.CloudVm;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class CloudVmInventoryService {
    private final EcsQueryPort queryPort;
    private final int maxPages;

    public CloudVmInventoryService(EcsQueryPort queryPort, int maxPages) {
        if (maxPages < 1 || maxPages > 100) {
            throw new IllegalArgumentException("Invalid page limit");
        }
        this.queryPort = queryPort;
        this.maxPages = maxPages;
    }

    public List<CloudVm> list(String regionId, int requestedPageSize) {
        if (regionId == null || !regionId.matches("[a-z0-9-]{4,64}")) {
            throw new IllegalArgumentException("Invalid regionId");
        }
        if (requestedPageSize < 1 || requestedPageSize > 100) {
            throw new IllegalArgumentException("Page size must be 1..100");
        }
        List<CloudVm> all = new ArrayList<>();
        Set<String> visitedTokens = new HashSet<>();
        String token = null;

        for (int page = 0; page < maxPages; page++) {
            EcsQueryPort.EcsPage result =
                queryPort.listPage(regionId, requestedPageSize, token);
            all.addAll(result.items());

            String next = result.nextToken();
            if (next == null || next.isBlank()) {
                return List.copyOf(all);
            }
            if (!visitedTokens.add(next)) {
                throw new IllegalStateException("Repeated pagination token");
            }
            token = next;
        }
        throw new IllegalStateException("Pagination limit reached");
    }
}
~~~

**Lab policy note:** `maxPages=100` and `pageSize <= 100` cap API calls here, though real deployments must match actual ECS quotas and product requirements. For large inventories, **avoid** collecting all records in heap as shown above—stream pages, apply record/byte caps, or pass cursors back to callers.

If eventual consistency causes an ECS instance to appear across two pages, apply domain-level deduplication by instance ID when required; pagination tokens **do not guarantee snapshot isolation**.

### 5.5. Enforcing Dependency Direction

~~~mermaid
flowchart LR
    CORE["application/core"] --> PORT["EcsQueryPort"]
    ADAPTER["infrastructure/alibaba"] --> PORT
    ADAPTER --> SDK["com.aliyun:ecs20140526"]
    UNIT["Unit tests"] --> CORE
    UNIT --> FAKE["Fake port"]
    CONTRACT["Adapter tests"] --> ADAPTER
    CONTRACT --> MOCK["Stubbed SDK/network"]
~~~

**The domain layer never imports the SDK.** In multi-module Maven builds, restrict `com.aliyun:ecs20140526` strictly to `cloud-alibaba-adapter` so web, API, and domain modules remain clean.

## 6. Implementing the Alibaba ECS SDK V2 Adapter

### 6.1. Client Initialization: Endpoint, Region, Credentials

Per ECS SDK V2 docs, initialization looks like:

~~~java
import com.aliyun.ecs20140526.Client;
import com.aliyun.teaopenapi.models.Config;

// Lives in infrastructure configuration, never in domain code:
Config sdkConfig = new Config()
    .setRegionId("cn-hangzhou")
    .setEndpoint("ecs.cn-hangzhou.aliyuncs.com");

// ATTACH a proper credential provider per section 7 before constructing Client.
Client ecsClient = new Client(sdkConfig);
~~~

**Never deploy credential-less client snippets to production assuming auth is configured.** The object may instantiate while requests fail as unauthorized. `ecs.cn-hangzhou.aliyuncs.com` is the **public** documentation endpoint, not necessarily the right VPC endpoint for every Region. On ECS/ACK inside a VPC, retrieve the **official VPC endpoint from OpenAPI Portal** and pass it to `Config.setEndpoint(...)` rather than string-concatenating guesses.

### 6.2. Credential Provider (Recommended Over Long-Lived AccessKeys)

Documentation **Manage access credentials – V2 Java SDK** shows instantiating `com.aliyun.credentials.Client` and attaching it to `com.aliyun.teaopenapi.models.Config`:

~~~java
// Placed in a Spring @Configuration / infrastructure module.
import com.aliyun.credentials.Client;
import com.aliyun.teaopenapi.models.Config;

Client credentialClient = new Client();  // Default provider chain for your SDK version.
Config config = new Config()
    .setCredential(credentialClient)
    .setRegionId("cn-hangzhou")
    .setEndpoint("ecs.cn-hangzhou.aliyuncs.com");

com.aliyun.ecs20140526.Client client =
    new com.aliyun.ecs20140526.Client(config);
~~~

**Java import note:** both the Credentials client and ECS client share the class name `Client`. Use the fully qualified name for at least one of them (or wrap one in a helper type), since Java has **no import aliases**. With `new Client()`, verify your resolved `credentials-java` version and chain behavior; on ECS/ACK, prefer RAM roles, STS, or OIDC workload identity supported by Alibaba Cloud instead of passing `accessKeyId`/`accessKeySecret` in constructors.

### 6.3. Adding an SDK Call Seam in the Adapter

To unit-test the infrastructure adapter without network calls, introduce a **minimal seam interface** wrapping the generated SDK client:

~~~java
// infrastructure/alibaba/EcsSdkTransport.java
package com.example.cloud.infrastructure.alibaba;

import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.teautil.models.RuntimeOptions;

@FunctionalInterface
public interface EcsSdkTransport {
    DescribeInstancesResponse describe(
        DescribeInstancesRequest request, RuntimeOptions runtime
    ) throws Exception;
}
~~~

Production wiring:

~~~java
// Once ECS Client is initialized with credentials/endpoint:
EcsSdkTransport transport = ecsClient::describeInstancesWithOptions;
EcsQueryPort port = new AlibabaEcsQueryAdapter(transport);
~~~

With this seam, **adapter unit tests** pass a lambda/fake transport; **contract tests** wire the real SDK `Client` pointed at WireMock; **staging integration tests** point the real SDK `Client` at Alibaba Cloud.

### 6.4. Mapping Typed Responses, Pagination, and `RuntimeOptions`

~~~java
// infrastructure/alibaba/AlibabaEcsQueryAdapter.java
package com.example.cloud.infrastructure.alibaba;

import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.teautil.models.RuntimeOptions;
import com.example.cloud.application.EcsQueryPort;
import com.example.cloud.domain.CloudVm;
import java.util.List;

public final class AlibabaEcsQueryAdapter implements EcsQueryPort {
    private final EcsSdkTransport sdk;

    public AlibabaEcsQueryAdapter(EcsSdkTransport sdk) {
        this.sdk = sdk;
    }

    @Override
    public EcsPage listPage(String regionId, int pageSize, String nextToken) {
        DescribeInstancesRequest req = new DescribeInstancesRequest()
            .setRegionId(regionId)
            .setMaxResults(pageSize);
        if (nextToken != null && !nextToken.isBlank()) {
            req.setNextToken(nextToken);
        }
        RuntimeOptions runtime = new RuntimeOptions();
        runtime.connectTimeout = 3000;
        runtime.readTimeout = 6000;
        runtime.autoretry = false; // Chosen policy for read-only example.
        try {
            DescribeInstancesResponse response = sdk.describe(req, runtime);
            if (response == null || response.body == null) {
                throw new IllegalStateException("Empty ECS response");
            }
            var body = response.body;
            var block = body.getInstances();
            if (block == null || block.getInstance() == null) {
                return new EcsPage(List.of(), body.getNextToken());
            }
            List<CloudVm> result = block.getInstance().stream()
                .map(item -> new CloudVm(
                    item.getInstanceId(), item.getStatus(), regionId))
                .toList();
            return new EcsPage(result, body.getNextToken());
        } catch (Exception error) {
            throw EcsSdkErrorMapper.translate(error);
        }
    }
}
~~~

**Compilation note:** generated class and getter names can shift across SDK versions; inspect `DescribeInstancesResponseBody` in your IDE or Javadoc for your exact version. This snippet uses `var` to avoid hardcoding nested generated type names and has not been compiled/executed during authoring of this lesson.

### 6.5. Null-Safe Mapping Rules

If you extract mapping into a standalone mapper for independent testing:

~~~java
var body = response.body;
var instancesBlock = body.getInstances();
if (instancesBlock == null || instancesBlock.getInstance() == null) {
    return new EcsPage(List.of(), body.getNextToken());
}
List<CloudVm> items = instancesBlock.getInstance().stream()
    .map(item -> new CloudVm(
        item.getInstanceId(), item.getStatus(), regionId))
    .toList();
return new EcsPage(items, body.getNextToken());
~~~

This preserves the exact null checks from the adapter above in an isolated helper. Always verify generated getter names against your resolved SDK artifact. While Java SDK V2 official samples also show `response.body.toMap()`, verify exact typed object-graph getters in Javadoc before releasing. Never use reflection hacks or parse `toString()` as a JSON contract.

### 6.6. What Belongs Inside the Adapter?

| Responsibility | In the adapter? | Example |
| --- | --- | --- |
| Setting `RegionId`, `NextToken`, `MaxResults` | Yes | Mapping port input → `DescribeInstancesRequest` |
| Choosing endpoint / credential provider | Infrastructure config | MSE/ACK/ECS RAM role; OpenAPI endpoint |
| Setting SDK timeouts / retries | Yes, per shared policy | `RuntimeOptions` |
| Mapping SDK model to `CloudVm` | Yes | `instanceId`, `status`, `regionId` |
| Translating Tea exceptions to domain faults | Yes | `Throttled`/`PermissionDenied`/`Unavailable` |
| Limiting excessive page counts | Application service | `maxPages`, total record cap |
| Deciding "which VMs may this user view?" | Domain / application / RAM | Tenant authorization |
| Persisting business audits / asset inventories | Application | Storing records in RDS if required |
| Logging `AccessKey` / `SecretKey` | **No** | Strictly redact |

## 7. Managing Credentials and Endpoints per Environment

### 7.1. Separate Application Config From Long-Lived Secrets

Per **Alibaba Cloud SDK V2 Java – Manage access credentials (2026)**, the default credential provider chain inspects **JVM properties, environment variables, OIDC RAM roles, credentials profiles, ECS instance RAM roles, and CredentialsURI** in version-defined order.

In a Spring Boot application:

~~~yaml
cloud:
  alibaba:
    region-id: ${ALIBABA_CLOUD_REGION_ID:cn-hangzhou}
    ecs:
      endpoint: ${ALIBABA_ECS_ENDPOINT:ecs.cn-hangzhou.aliyuncs.com}
      connect-timeout-ms: 3000
      read-timeout-ms: 6000
      max-pages: 20
~~~

**Never store passwords, AKs, or SKs in YAML.** `cloud.alibaba...` is an **application-defined namespace**, not automatically bound by Spring Boot or the Alibaba SDK; bind it cleanly with `@ConfigurationProperties` inside the infrastructure module.

### 7.2. Credentials by Environment

| Environment | Recommendation | What to avoid |
| --- | --- | --- |
| Local developer | Short-lived STS / scoped read-only credentials profile | Copying account-root AccessKeys into source |
| ECS | Instance RAM role + hardened instance metadata | Baking static AKs into images or user-data scripts |
| ACK on Alibaba Cloud | Workload identity / OIDC RAM role or approved workload auth | Sharing one cluster-wide admin AK across all Pods |
| ECI / SAE / Function Compute | Product-specific execution role / temp tokens per docs | Assuming ECS metadata endpoints always exist |
| CI unit tests | **No credentials supplied** | Injecting production credentials to run Mockito tests |
| CI integration tests | Dedicated RAM identity, read-only policies, short-lived creds | Granting create/delete permissions outside sandbox |

**Key warning:** The default chain can resolve an earlier source—such as a leftover developer static AccessKey environment variable—before the ECS role. Therefore **test and log the active identity/role** without printing secrets.

### 7.3. Rotation and Caching

- Create one shared credentials provider/client across the application lifecycle—**never `new` a provider per API request**.
- For RAM roles/STS, providers handle token auto-refresh, yet you **must test** expiry handling and IMDSv2/OIDC paths.
- When refresh fails, emit **`CredentialUnavailable`** and fail appropriately rather than falling back to root keys.
- If storing credentials in Kubernetes Secrets, plan rotation/restarts or dynamic reloading; updating a Secret in a cluster does not automatically reload in-memory SDK state.
- Never leak tokens or AccessKeys into logs, SLS, traces, `exception.toString()`, URL query strings, or HTTP responses.

### 7.4. What to Test for `DefaultCredentialProvider`

| Case | Expectation |
| --- | --- |
| Unit tests with zero credentials | **Never instantiate real SDK clients**; use fake ports |
| Expired local profile | Adapter/integration returns a clear error without printing tokens |
| Valid ECS RAM role | Read-only API calls succeed |
| OIDC token rotation | Provider fetches fresh token before expiry |
| Stale static AK left in env | Detect unexpected identity/source instead of using it silently |
| IMDS unreachable/blocked | Credential lookup fails cleanly within timeout rather than hanging |
| Role lacks `ecs:DescribeInstances` | Maps `PermissionDenied` and records `RequestId` |

### 7.5. Regions and Endpoints Are Not Arbitrary Strings

Alibaba Cloud **Configure endpoints for V2 Java SDK (08/2026)** notes:

1. `Config.setEndpoint(...)`: explicitly specifies the exact endpoint.
2. `Config.setRegionId(...)`: lets the SDK resolve the endpoint automatically when omitted, using SDK/service mappings.
3. Public and VPC endpoints differ. For VPC access, copy the **product/Region VPC endpoint from OpenAPI Portal** instead of guessing `ecs-vpc.<region>.aliyuncs.com`.
4. Query/update/delete calls must target **the Region where the resource resides**, not automatically the Region closest to the caller.

Letting users supply arbitrary endpoint URLs creates **SSRF and credential exfiltration risks**. Only allow endpoints from a **reviewed configuration/deployment allowlist**, keep TLS validation mandatory, and enforce proxy/`noProxy` rules.

## 8. Exception Mapping, Retries, and Returned Data

### 8.1. Mapping `TeaException` to Application Faults

Alibaba Cloud **Exception handling for V2.0 Java SDK (06/2026)** outlines two main exception groups:

- **`TeaUnretryableException`**: typically thrown when network errors exhaust configured retries; exposes `getLastRequest()` for diagnostics.
- **`TeaException`**: OpenAPI/business errors returned by the cloud, exposing **`code`, `message`, `data`, and `RequestId`** for investigation.

Never return raw Tea exceptions in public JSON. Translate them into domain/application faults while retaining internal causes for SLS/ARMS tracing.

| Source failure | Domain category | Retry? | Suggested internal HTTP status |
| --- | --- | --- | --- |
| Parameter validation 400 | `INVALID_ARGUMENT` | No | `400` |
| RAM `AccessDenied`/`Forbidden` 403 | `PERMISSION_DENIED` | No | `403` (or `502` if server identity is misconfigured) |
| Credential chain failure | `CREDENTIAL_UNAVAILABLE` | Not blindly | `503` with internal code |
| OpenAPI throttling/quota | `THROTTLED` | Within budget / `Retry-After` if supported | `429` or `503` |
| Connect/read timeout / network | `TEMPORARILY_UNAVAILABLE` | Bounded, if idempotent | `503`/`504` |
| Instance not found (product-specific) | `NOT_FOUND` | Not arbitrarily | `404` |
| Unexpected SDK model/protocol | `BAD_UPSTREAM_RESPONSE` | No blind retries | `502` |
| Unknown SDK exception | `UNKNOWN` | No automatic retry | `502`/`500` per fault boundary |

OpenAPI error codes **vary across services and APIs**; never apply one generic substring matcher across all Alibaba products without contract tests and docs verification.

### 8.2. SDK-Independent Domain Exception

~~~java
// domain/CloudAdapterException.java
package com.example.cloud.domain;

public final class CloudAdapterException extends RuntimeException {
    public enum Kind {
        PERMISSION_DENIED, THROTTLED, CREDENTIAL_UNAVAILABLE,
        TEMPORARILY_UNAVAILABLE, INVALID_RESPONSE, UNKNOWN
    }

    private final Kind kind;

    public CloudAdapterException(Kind kind, String safeMessage, Throwable cause) {
        super(safeMessage, cause);
        this.kind = kind;
    }

    public Kind kind() {
        return kind;
    }
}
~~~

**`safeMessage`** includes only approved business categories, region, or service names—**never raw requests, tokens, or headers** exposed in public responses.

### 8.3. Adapter Exception Mapper

~~~java
// infrastructure/alibaba/EcsSdkErrorMapper.java
package com.example.cloud.infrastructure.alibaba;

import com.aliyun.tea.TeaException;
import com.aliyun.tea.TeaUnretryableException;
import com.example.cloud.domain.CloudAdapterException;
import java.util.Locale;

import static com.example.cloud.domain.CloudAdapterException.Kind;

public final class EcsSdkErrorMapper {
    private EcsSdkErrorMapper() {}

    public static RuntimeException translate(Exception failure) {
        if (failure instanceof TeaUnretryableException) {
            return new CloudAdapterException(
                Kind.TEMPORARILY_UNAVAILABLE, "Cloud network unavailable", failure);
        }
        if (failure instanceof TeaException tea) {
            String code = tea.getCode() == null
                ? "" : tea.getCode().toLowerCase(Locale.ROOT);
            if (code.contains("throttling") || code.contains("quota")) {
                return new CloudAdapterException(
                    Kind.THROTTLED, "Cloud request throttled", failure);
            }
            if (code.contains("forbidden") || code.contains("accessdenied")
                || code.contains("unauthorized")) {
                return new CloudAdapterException(
                    Kind.PERMISSION_DENIED, "Cloud access denied", failure);
            }
            return new CloudAdapterException(
                Kind.UNKNOWN, "Cloud API rejected request", failure);
        }
        if (failure instanceof CloudAdapterException known) {
            return known;
        }
        return new CloudAdapterException(
            Kind.UNKNOWN, "Unexpected cloud adapter error", failure);
    }
}
~~~

**Illustrative classifier only**; notice it avoids blindly retrying "every quota error." Product APIs may return `QuotaExceeded`, `Throttling.User`, or other codes documented in product references. `QuotaExceeded` may reflect a **hard quota** requiring an operator increase rather than disappearing after 100 ms. Refine mappings with **exact documented error codes** per API before production.

### 8.4. Timeouts and Retries in SDK V2 Are Two Distinct Layers

Per **Java V2 SDK Timeout mechanism**:

~~~java
RuntimeOptions options = new RuntimeOptions();
options.connectTimeout = 3000;  // ms
options.readTimeout = 6000;     // ms
options.autoretry = false;
~~~

`Config` also exposes `setConnectTimeout` and `setReadTimeout` at the client level; **`RuntimeOptions` overrides `Config`**, which overrides defaults. Docs specify default connect timeout **5,000 ms** and read timeout **10,000 ms**, though versions and HTTP transports can vary.

Per **Java V2 SDK retry mechanism**:

~~~java
RuntimeOptions options = new RuntimeOptions();
options.autoretry = true;
options.maxAttempts = 3; // Verify how your SDK version counts attempts.
~~~

Docs state **auto-retry is off by default**, and when enabled without an explicit count, the SDK retries up to its default threshold. Never assume application retries, SDK `autoretry`, and gateway retries stay independent—they stack. For read-only **`DescribeInstances`**, bounded network retries are reasonable; for **`RunInstances`/`TerminateInstances`**, evaluate `ClientToken`/idempotency and ambiguous outcomes first.

### 8.5. Retry Cost and Cancellation

If the application retries 2 attempts while SDK `autoretry` allows 3 attempts, downstream endpoints may receive up to **6 physical attempts** per logical call if both layers retry; exact totals depend on SDK semantics, error types, timeouts, and propagation. Adding API gateway/proxy retries multiplies this further.

A sound policy:

~~~text
Operation: ECS DescribeInstances (read-only)
Total app deadline:    8 seconds
SDK connect timeout:   2 seconds
SDK read timeout:      5 seconds
SDK autoretry:         false (retry owned by application)
App retry:             max 1 extra attempt for transient network failures
Backoff:               jitter, only when remaining deadline allows
Throttle handling:     respect product backoff and quota
~~~

**Do not copy these numbers blindly across Regions or products.** A caller-side read timeout does not stop the cloud API from finishing work. For resource create/delete APIs, implement state reconciliation and client tokens where supported.

### 8.6. Pagination, Nulls, and Missing Data

`DescribeInstances` may return:

~~~json
{
  "RequestId": "req-lab-001",
  "Instances": {
    "Instance": [
      {"InstanceId": "i-lab-001", "Status": "Running"}
    ]
  },
  "NextToken": "TOKEN_PAGE_2"
}
~~~

**Abbreviated test fixture only**, not the complete JSON schema. Your adapter should handle:

- `Instances == null` or `Instance == null`: resolve to empty per product contract with zero NPEs.
- `NextToken == null/blank`: end of pagination.
- Repeated token or page limit reached: fail predictably instead of infinite looping.
- Duplicate IDs across pages: deduplicate if asset inventory semantics require it.
- Missing `InstanceId`: **invalid upstream payload**—never silently drop entries if asset tracking depends on them.
- Response `RequestId`: log inside the adapter where permitted without dumping raw SDK responses containing sensitive data.

### 8.7. Data Consistency Strategy

ECS OpenAPI is a **control-plane API** subject to convergence lag after mutations. Lists returned by the adapter **are not snapshot-isolated database reads**. If business logic requires "proceed only once every ECS instance has stopped":

1. Execute the write API with its dedicated idempotency/retry policy.
2. Poll **`DescribeInstances`/`DescribeInstanceStatus`** bounded by a deadline.
3. Respect eventual consistency and terminal states per documentation.
4. Never assume HTTP 200 from a mutation means the resource reached its final state.
5. Persist request IDs, operation IDs, and audit trails for reconciliation.

## 9. A Test Pyramid Tailored for Cloud Adapters

### 9.1. Never Rely Solely on "Calling the Real Cloud Worked"

~~~mermaid
flowchart TB
    E2E["E2E staging/canary: very few, explicit permissions"] --> LIVE["Live cloud integration: few, budgeted"]
    LIVE --> CONTRACT["Adapter/HTTP contract tests: many, offline"]
    CONTRACT --> UNIT["Domain + fake port unit tests: extensive, < 1 s/test"]
~~~

| Layer | Calls real Alibaba Cloud? | What does it test? | When does it run? |
| --- | --- | --- | --- |
| **Pure unit** | No | Business rules, validation, pagination, error handling on ports | Every PR, every developer |
| **Adapter unit** | No | SDK request fields, mapping, exception translation, retry settings | Every PR |
| **HTTP contract / stub** | No | SDK serialization, path/query/headers, response parsing, 4xx/5xx, malformed JSON | Every PR / SDK change |
| **Component test** | No (or local containers only) | Spring wiring, bean lifecycle, actuators, no eager credential init | Every PR (speed permitting) |
| **Live read-only integration** | Yes, lab account | RAM role/STS, Region, signing, endpoints, OpenAPI compatibility | Nightly / pre-release / manual approval |
| **Destructive integration** | Yes, creates/deletes resources | Provision/mutate/cleanup flows, retries, idempotency, billing | Dedicated sandbox, manual approval, rare |
| **Production canary** | Yes, prod read-only/limited | Credentials, deployed artifact, observability | Controlled rollout, zero destructive tests |

**Never couple unit tests to a Region, ECS pricing, internet access, or developer RAM credentials.** "Testing SDK integration" does not require creating ECS instances—read-only `DescribeInstances` exercises bootstrap, auth, signing, and response mapping.

### 9.2. Test Naming and Tagging Conventions

~~~text
*Test.java                   → Unit tests, Maven Surefire
*AdapterTest.java            → Adapter unit tests, fake SDK
*ContractTest.java           → Local WireMock/HTTP contract tests
*IT.java                     → Integration tests, Maven Failsafe
@Tag("cloud-live")           → Requires explicit cloud lab context
@Tag("cloud-destructive")    → Requires stronger guard/approval
~~~

**Tags are merely conventions** and provide no isolation unless Maven Surefire/Failsafe are configured to enforce them. Every live test must execute a runtime guard validating **account/Region/resource tags/credentials** before touching the SDK—even when launched directly from an IDE.

### 9.3. Test Data and Fixtures

Maintain fixtures covering:

- Page 1 with 2 instances plus a token for Page 2.
- Page 2 with no token; empty data; null nested instances; duplicate IDs.
- Malformed payloads missing `InstanceId`, null `Status`, unrecognized enums.
- HTTP 400 invalid region, 401/403 RAM failures, 429/throttling, 500/503.
- Connect timeouts, socket read timeouts, TLS handshake failures, DNS failures.
- Responses containing `RequestId` to verify sanitized logging correlation.
- Credential provider missing tokens or rotating expired tokens.
- Model differences across SDK upgrades (new/removed optional fields).

**Fixtures must contain zero real account data.** Use fake IDs like `i-lab-001`, fake tokens, and synthetic `RequestId`s.

## 10. Unit Tests: Fake Ports for Application Services

### 10.1. Never Initialize the SDK When Testing Use Cases

~~~java
// src/test/java/.../CloudVmInventoryServiceTest.java
package com.example.cloud.application;

import com.example.cloud.domain.CloudVm;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CloudVmInventoryServiceTest {

    @Test
    void collectsAllPagesWithoutCloudAccess() {
        List<String> observedTokens = new ArrayList<>();
        EcsQueryPort fake = (region, size, token) -> {
            observedTokens.add(token);
            assertEquals("cn-hangzhou", region);
            assertEquals(2, size);
            if (token == null) {
                return new EcsQueryPort.EcsPage(
                    List.of(new CloudVm("i-lab-001", "Running", region)),
                    "page-two");
            }
            if ("page-two".equals(token)) {
                return new EcsQueryPort.EcsPage(
                    List.of(new CloudVm("i-lab-002", "Stopped", region)),
                    null);
            }
            fail("Unexpected token: " + token);
            return null;
        };

        var service = new CloudVmInventoryService(fake, 5);
        var items = service.list("cn-hangzhou", 2);

        assertEquals(2, items.size());
        assertEquals("i-lab-001", items.get(0).id());
        assertEquals("i-lab-002", items.get(1).id());
        assertEquals(2, observedTokens.size());
        assertNull(observedTokens.get(0));
        assertEquals("page-two", observedTokens.get(1));
    }

    @Test
    void rejectsRepeatedNextToken() {
        EcsQueryPort repeating = (region, size, token) ->
            new EcsQueryPort.EcsPage(List.of(), "repeated-token");

        var service = new CloudVmInventoryService(repeating, 10);
        var failure = assertThrows(IllegalStateException.class,
            () -> service.list("cn-hangzhou", 10));
        assertTrue(failure.getMessage().contains("Repeated"));
    }

    @Test
    void rejectsUnboundedPageSizeBeforeCallingPort() {
        EcsQueryPort shouldNeverCall = (region, size, token) -> {
            fail("Port should not be called");
            return null;
        };
        var service = new CloudVmInventoryService(shouldNeverCall, 5);
        assertThrows(IllegalArgumentException.class,
            () -> service.list("cn-hangzhou", 100000));
    }
}
~~~

These tests **import nothing from `com.aliyun.*`, construct zero SDK clients, and need no credentials or network**. If running them forces developers to supply an AccessKey, the architectural boundary has been broken.

### 10.2. Pagination Test Matrix

| Input / fake behavior | Expected result |
| --- | --- |
| Page 1 → token A; Page 2 → null | Returns combined items |
| Empty first page, no token | Returns empty list |
| Empty first page with token A; Page 2 has items | Continues rather than stopping early |
| Token A repeats | Throws controlled error without infinite looping |
| `maxPages` reached while token remains | Controlled pagination-limit failure |
| `pageSize` 0 or 100000 | Rejects before invoking SDK |
| Null or invalid Region | Rejects before invoking SDK |
| Fake port throws `TEMPORARILY_UNAVAILABLE` | Propagates application fault cleanly |
| Duplicate instance IDs across pages | Tests deduplication rule if required |
| Single page returning 100,000 mocked items | Enforces record/memory cap if required |

### 10.3. Testing Adapter Request Construction via the Transport Seam

~~~java
// Adapter unit test without full response construction:
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

@Test
void adapterSetsRegionPageAndTimeouts() {
    var seen = new AtomicReference<
        com.aliyun.ecs20140526.models.DescribeInstancesRequest>();
    var opts = new AtomicReference<
        com.aliyun.teautil.models.RuntimeOptions>();

    EcsSdkTransport fakeTransport = (request, runtime) -> {
        seen.set(request);
        opts.set(runtime);
        // Intentionally empty response to stay offline.
        return new com.aliyun.ecs20140526.models.DescribeInstancesResponse();
    };

    var adapter = new AlibabaEcsQueryAdapter(fakeTransport);
    assertThrows(
        com.example.cloud.domain.CloudAdapterException.class,
        () -> adapter.listPage("cn-hangzhou", 25, "cursor-2"));

    assertEquals("cn-hangzhou", seen.get().getRegionId());
    assertEquals(25, seen.get().getMaxResults());
    assertEquals("cursor-2", seen.get().getNextToken());
    assertEquals(3000, opts.get().connectTimeout);
    assertEquals(6000, opts.get().readTimeout);
    assertFalse(opts.get().autoretry);
}
~~~

**Test fragment requiring proper imports/packages in your test source set**; `RuntimeOptions.autoretry` may be a boxed `Boolean` in some generated SDK versions, in which case prefer `Boolean.FALSE.equals(opts.get().autoretry)`. Never assert against raw secrets. This proves the **adapter builds SDK requests/options accurately**, yet still relies on contract tests to prove HTTP serialization and signatures on the wire.

### 10.4. Using Mockito for Complex Interfaces

When a transport interface grows or requires call-count verification:

~~~java
// Mockito pseudocode separated from test fixture setup:
EcsSdkTransport transport = mock(EcsSdkTransport.class);
when(transport.describe(any(), any()))
    .thenThrow(new java.io.IOException("synthetic network failure"));

// Verify 1 call, not infinite retries:
assertThrows(CloudAdapterException.class,
    () -> adapter.listPage("cn-hangzhou", 10, null));
verify(transport, times(1)).describe(any(), any());
~~~

**Pseudocode assumes the adapter is constructed with the mocked transport** and `CloudAdapterException` is imported. Mockito **cannot test** real request signing or serialization unless you pair it with contract tests running the real SDK `Client` against an HTTP stub.

### 10.5. Keeping Unit Tests Free From Flakiness

- Never call `Thread.sleep(5000)` waiting for responses.
- Never rely on production wall clocks; inject `Clock` when testing expirations.
- Never rely on unseeded randomness or nondeterministic iteration orders.
- Never depend on IAM credentials or local developer profile files.
- Never assume ECS API result ordering unless guaranteed by documentation.
- Never write temp files to shared global paths without cleanup.
- Never spawn background threads without shutting them down after the test.

## 11. Adapter Contract Tests: Running the Real SDK Against an HTTP Stub

### 11.1. Why WireMock Matters

A fake `EcsQueryPort` tests business logic and Mockito tests adapter wiring, yet neither proves the Java SDK can:

- Sign OpenAPI requests with expected actions/headers.
- Serialize `RegionId`, `MaxResults`, and `NextToken` into HTTP requests matching server expectations.
- Parse nested JSON `Instances.Instance[]` responses.
- Translate HTTP 429/403/5xx into the expected Tea exceptions.
- Respect timeout, proxy, and endpoint overrides.
- Avoid `NoSuchMethodError` across runtime dependencies.

**WireMock** starts a local HTTP server on an ephemeral port; the real SDK `Client` talks directly to loopback without internet access or Aliyun IAM. This is a **local protocol contract test**, not proof that Alibaba Cloud accepts your signature or grants RAM authorization.

### 11.2. Test-Scoped Dependency

Maven example:

~~~xml
<dependency>
  <groupId>org.wiremock</groupId>
  <artifactId>wiremock</artifactId>
  <version>3.9.2</version>
  <scope>test</scope>
</dependency>
~~~

**`3.9.2` is an illustrative version—check Maven Central and security policy.** If a parent BOM already manages WireMock, avoid overriding it without verifying JUnit/Jetty/Servlet compatibility.

### 11.3. WireMock JUnit Jupiter Checking Response Mapping

~~~java
// src/test/java/.../EcsWireContractTest.java
// Contract test skeleton; import packages matching your WireMock version.
import com.github.tomakehurst.wiremock.junit5.WireMockTest;
import com.github.tomakehurst.wiremock.junit5.WireMockRuntimeInfo;
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.teautil.models.RuntimeOptions;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static com.github.tomakehurst.wiremock.client.WireMock.*;

@WireMockTest
class EcsWireContractTest {

    @Test
    void parsesResponseFromLocalStub(WireMockRuntimeInfo server)
        throws Exception {
        String fakeBody = """
            {
              "RequestId":"req-contract-001",
              "TotalCount":1,
              "Instances":{"Instance":[
                {"InstanceId":"i-lab-001","Status":"Running"}
              ]}
            }
            """;

        // Match any HTTP method on local loopback in this skeleton.
        // Tighten to Action/Version/RegionId once SDK wire format is verified.
        stubFor(any(urlPathMatching(".*"))
            .willReturn(okJson(fakeBody)));

        Config config = new Config()
            .setAccessKeyId("FAKE_TEST_AK_ONLY")
            .setAccessKeySecret("FAKE_TEST_SECRET_ONLY")
            .setEndpoint("127.0.0.1:" + server.getHttpPort())
            .setProtocol("HTTP");

        Client client = new Client(config);
        RuntimeOptions options = new RuntimeOptions();
        options.autoretry = false;
        options.readTimeout = 2000;

        var response = client.describeInstancesWithOptions(
            new DescribeInstancesRequest().setRegionId("cn-hangzhou"),
            options);
        assertNotNull(response.body);
        assertNotNull(response.body.getInstances());
        assertEquals("i-lab-001",
            response.body.getInstances().getInstance()
                .get(0).getInstanceId());
    }
}
~~~

**Skeleton limitations:**

- ECS uses RPC-style OpenAPI; verify exact **method/query/header shapes** in your SDK version before tightening matchers.
- Use `setProtocol("HTTP")` strictly for **WireMock on loopback**—**never pair HTTP + fake AKs with real endpoints**.
- Some SDK clients perform extra endpoint/region validation; if response parsing returns empty fields, inspect the response schema expected by SDK 5.3.0.
- Passing shape checks against canned responses **never validates RAM auth, service activation, regional availability, or live signing acceptance**. Those belong in live integration tests.
- Never place real AccessKeys even in localhost WireMock tests: logs, proxies, or debuggers can expose headers.

### 11.4. Tightening Contracts Once Wire Format Is Observed

After inspecting real SDK V2 HTTP traffic in WireMock's request journal, replace broad matchers with assertions on **`Action`/`Version`, `RegionId`/`NextToken`/`MaxResults`, and the presence of authorization headers** matching the **actual API style**. Never assert an exact hardcoded signature string (it embeds timestamps/nonces that vary per request).

Conceptual example:

~~~java
// Idea; assert query params or headers matching observed SDK wire format:
verify(1, anyRequestedFor(urlPathMatching(".*"))
    .withQueryParam("RegionId", equalTo("cn-hangzhou")));
~~~

Strong contract tests also check that **unauthorized filter fields are never sent**, `Authorization` is never logged, user-supplied endpoints are rejected, and 403 errors trigger zero retries.

### 11.5. Error Fixtures at the HTTP Layer

| Stub response | SDK / adapter behavior to verify |
| --- | --- |
| Valid HTTP 200 JSON | Maps instances and `nextToken` accurately |
| HTTP 200 missing `Instances` | Null-safe empty page per contract |
| HTTP 200 malformed JSON | Maps to `INVALID_RESPONSE` / controlled fault |
| HTTP 400 `InvalidRegionId` | Zero retries, validation error |
| HTTP 403 missing RAM permission | `PERMISSION_DENIED`, hides raw account details |
| HTTP 429 throttling | `THROTTLED`, bounded retry only if allowed by policy |
| HTTP 500/503 `ServiceUnavailable` | Maps to `TEMPORARILY_UNAVAILABLE` |
| Response slower than `readTimeout` | Fails within timeout rather than hanging |
| Connection reset / EOF | Propagates network category, no infinite loop |
| `RequestId` header/field present | Captured safely in sanitized logs |
| Duplicate or missing fields | Follows clear mapper policy, zero NPEs |

Never assume `TeaException` codes look identical across every product. Cross-reference **product OpenAPI error tables** and capture **redacted** staging fixtures.

### 11.6. Testing Network Faults and Retry Budgets

WireMock supports:

~~~java
// WireMock fragment inside an appropriately imported test class:
stubFor(any(urlPathMatching(".*"))
    .willReturn(aResponse()
        .withStatus(503)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"Code":"ServiceUnavailable","Message":"synthetic test"}
            """)));
~~~

Verify **exactly one request** with `autoretry=false`. Then run a separate test with `autoretry=true` and a small `maxAttempts`, checking actual call counts while remembering SDK retry logic primarily targets **network exceptions** rather than all HTTP 503s. Observing one request on a 503 may simply reflect SDK design. For timeout fixtures, pair WireMock `fixedDelay` with a low client `readTimeout` so tests stay fast.

### 11.7. Pact, OpenAPI Metadata, and Backward Compatibility

Team-authored WireMock stubs carry the hazard that **both code and test can misunderstand the real API simultaneously**. Mitigate this by verifying against:

- **SDK Center API metadata** and generated Java request/response classes.
- **`DescribeInstances` OpenAPI documentation**: pagination, field types, required `RegionId`, error codes.
- Canned responses captured from lab/staging with IDs and account info redacted.
- **Schema diffs**: number→string type changes, nested list changes, newly mandatory fields.
- Consumer contracts on your domain REST DTOs when multiple internal services share the adapter.

Pact works well for consumer-driven contracts across **team-owned microservices**; do not expect Alibaba Cloud to execute Pact provider verification against your contract.

## 12. Live Integration Tests in an Alibaba Cloud Lab Account

### 12.1. Principle: Deny by Default

Live integration tests must stay isolated from unit/contract suites and **never run by default on every PR**.

~~~text
Default:
  mvn test        → pure unit + local adapter contract

Explicit lab:
  CLOUD_LIVE_TESTS=true
  expected lab account / region allowlist / RAM role / budget
  mvn verify -Plive-cloud-tests

Never:
  root AccessKey
  production Region/account by inference
  mutate/delete cloud resources during unit suite
~~~

The `live-cloud-tests` Maven profile is **project-defined** in your POM/Failsafe setup, not a built-in Maven profile. Keep profile names synchronized with CI commands.

### 12.2. JUnit Guard Running Before Any SDK Call

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import static org.junit.jupiter.api.Assertions.*;

@EnabledIfEnvironmentVariable(
    named = "CLOUD_LIVE_TESTS", matches = "true")
class EcsReadOnlyIT {

    @Test
    void readsOnlyInApprovedLab() throws Exception {
        String region = System.getenv("CLOUD_LAB_REGION");
        String account = System.getenv("CLOUD_LAB_ACCOUNT_ID");

        assertNotNull(region, "Lab region must be explicitly set");
        assertNotNull(account, "Lab account must be explicitly set");
        assertTrue(region.matches("[a-z0-9-]{4,64}"));
        // Account must appear in a CI-admin-controlled allowlist.
        assertTrue(ApprovedLabAccounts.contains(account),
            "Refusing non-lab account");

        // Obtain credential provider via approved CI identity/STS.
        // Call only DescribeInstances, then assert response schema.
        // NEVER create/delete ECS or log raw responses/AccessKeys.
    }
}
~~~

**`ApprovedLabAccounts` is a team-defined policy class**, not built into JUnit or the SDK; this snippet illustrates **guard design**, not a standalone runnable test. Protect allowlists in CI-admin-locked environment settings so contributors cannot alter them via PR, and verify actual caller account identity via **STS `GetCallerIdentity`** where supported.

### 12.3. IAM/RAM Scope for Live Read-Only Tests

For ECS listing tests, attach a custom RAM policy granting minimal **`ecs:DescribeInstances`** plus only required read permissions. Docs often demonstrate `AliyunECSReadonlyAccess`, though built-in read-only policies may grant broader scope than needed. **Check each API's RAM authorization reference** rather than guessing whether list APIs accept resource-level ARN filters.

**Critical danger:** testing read credentials with code that accidentally calls `RunInstances` is hazardous. Separate read-only and destructive adapters at the port boundary, and run live read-only suites under an identity strictly denied write permissions.

### 12.4. What Should Staging Smoke Tests Prove?

| Invariant | Verification |
| --- | --- |
| Auth / identity | Expected RAM role/STS principal; expired token refresh |
| Region / endpoint | OpenAPI endpoint resolves to intended Region |
| VPC networking | Private endpoint reachable if supported by product |
| Read-only scope | `DescribeInstances` succeeds; write calls return `DENIED` |
| Response schema | `RequestId`, instance page structure, optional null handling |
| Pagination | Multi-page traversal if lab has enough instances (do not launch VMs solely to force extra pages) |
| Throttling | Backoff/quota behavior verified safely without intentionally flooding cloud APIs |
| Runtime timeouts | Fails bounded on unreachable network/endpoint |
| Cloud audit | STS/RAM trails and OpenAPI Diagnostics |
| Billing | Zero new ECS charges from read-only tests |

### 12.5. Destructive Tests Have Their Own Lifecycle

When testing `RunInstances`, `DeleteInstance`, `PutObject`, or Security Group edits is genuinely needed:

1. **Secure explicit approval** for budget and destructive sandbox privileges.
2. Run strictly in a tagged sandbox account/Region/resource group (`owner=cloud-adapter-lab`).
3. Assign unique names/IDs with TTLs and cleanup metadata.
4. Estimate costs before creating and enforce hard quantity caps.
5. Supply `ClientToken` / idempotency if supported and track via an operation ledger.
6. Combine `try/finally` cleanup **with** an out-of-band sweeper job in case runners crash.
7. Clean up by **explicit recorded resource ID**, never wildcard name prefixes.
8. Verify asynchronous deletion completion and confirm zero lingering billable assets.
9. If cleanup fails, raise an incident/report and **halt further test creations**.
10. Never run destructive cloud tests merely to check whether an SDK upgrade compiles.

Live tests do not have to create resources when authorization hasn't been granted. This lesson focuses on **read-only ECS**, treating destructive tests strictly as safe workflow design.

### 12.6. Where Does Testcontainers Fit?

**Testcontainers** excels at running **RDS-compatible MySQL/PostgreSQL, Redis-compatible caches, local queue stubs, or downstream services** in containers:

- Test transactional outboxes, DB unique constraints, and adapter persistence.
- Test transaction boundaries, concurrency, and retry state against a real DB engine.
- Reproduce realistic infrastructure behavior locally.

However, **Testcontainers cannot faithfully emulate the Alibaba ECS OpenAPI**. Never claim a local container validates ECS IAM policies, request signing, regional routing, billing, or control-plane eventual consistency. Combine **WireMock + controlled live lab tests** for Alibaba OpenAPIs.

## 13. Designing Adapters Across Multiple Alibaba Cloud Products

### 13.1. Never Force Every SDK Behind One Bloated Interface

Applications spanning ECS, OSS, VPC, and SLS should expose focused ports:

~~~mermaid
flowchart TB
    APP["Application use cases"] --> E["CloudVmCatalog"]
    APP --> O["ObjectStore"]
    APP --> V["NetworkTopology"]
    APP --> L["AuditLogSink"]
    E --> ECS["ECS OpenAPI Adapter"]
    O --> OSS["OSS Adapter"]
    V --> VPC["VPC OpenAPI Adapter"]
    L --> SLS["SLS Adapter"]
~~~

Never build a 200-method `CloudServiceAdapter` dumping every product behind generic `Object`/`Map` signatures. Operations with distinct semantics (object PUT, ECS mutation, log queries) deserve **dedicated port contracts and error/pagination/idempotency models**.

### 13.2. Example `ObjectStore` Port

~~~java
public interface ObjectStore {
    void put(String bucket, String key, byte[] bytes, String contentType);
    byte[] get(String bucket, String key);
    void delete(String bucket, String key);
}
~~~

**Illustrative interface only**; real implementations must address large-file streaming, memory bounds, conditional writes, ETags, encryption, multipart uploads, checksums, and versioning. Never allow users to pass arbitrary buckets/keys outside an allowlist (path traversal and cross-tenant exposure risk).

### 13.3. OSS V1/V2 Differences Across Versions

OSS SDKs differ in coordinates, packages, and signing behavior between V1 and V2. When upgrading:

- Confirm **bucket Region, public/VPC domain endpoints**, TLS, and client builder APIs.
- Compare **Signature V1/V4** and credential provider support in the target OSS SDK.
- Test object metadata, `Content-Length`, checksums, `Content-Type`, `versionId`/ETags, and `ListObjects` pagination.
- Test PUT/MultipartUpload retries with **request idempotency** and incomplete multipart cleanup.
- Never assume OSS SDK V2 shares ECS SDK V2 dependencies or request classes like `DescribeInstancesRequest`.

**Isolating the OSS adapter** allows upgrading the OSS SDK without rewriting core object-storage contracts.

### 13.4. Coordinating Ownership Across ECS/VPC Adapters

A provisioning workflow might span:

~~~text
Create vSwitch (VPC API) →
Create security group (ECS API) →
RunInstances (ECS API) →
DescribeInstances until Running →
Register app/load balancer →
Cleanup on error
~~~

No ACID transaction spans multiple OpenAPI products. Use an **operation state machine / saga**, idempotency tokens, durable journals, compensating actions, and cleanup guards. Test workflow orchestration using fake ports before running cloud sandboxes.

### 13.5. Consistency and Pagination Semantics Vary by Product

| Product / API | Key testing risks to cover |
| --- | --- |
| ECS `DescribeInstances` | Region, `NextToken`/`MaxResults`, eventual consistency, nullable fields |
| ECS `RunInstances` | `ClientToken` if supported, quotas/stock, async state, cleanup |
| VPC `DescribeVpcs` | Resource authorization, cross-region visibility, paging model |
| OSS `ListObjects` | Prefix, delimiter, continuation token, concurrent mutations |
| OSS `PutObject` | Overwrites/versioning, checksums, SSE/KMS, incomplete multiparts |
| SLS `QueryLogs` | Query syntax/window, pagination/limits, timezones, retention |
| RocketMQ `SendMessage` | Message IDs, producer retries, ordered-group semantics, duplicates |
| ACK management API | Cluster Region/context, async node/pod lifecycle, auth |

**A shared adapter test harness** can standardize error-category assertions, trace checks, and timeout bounds, while **contract fixtures must remain specific to each OpenAPI product**.

### 13.6. Contract Versioning at the Domain Boundary

To expose a new `zone` field on `CloudVm`:

1. Add tests covering older ECS SDK payloads missing the field.
2. Check REST JSON backward compatibility with consumers.
3. Model optional fields cleanly with nullable/explicit `Unknown` handling—zero NPEs.
4. Upgrade the product SDK only if the field requires a newer model.
5. Re-run adapter contract tests and staging read-only smoke tests.
6. Only then expose `zone` on API v2 or backward-compatible DTOs.

Never serialize generated SDK models straight out of public REST controllers: an SDK upgrade adding fields could silently expose internal IPs, user metadata, or billing details.

## 14. CI/CD Pipeline: Verifying Dependencies Before Deployment

### 14.1. Ordered CI/CD Gates

~~~mermaid
flowchart LR
    PR["PR changed pom/gradle"] --> RESOLVE["Resolve + dependency tree"]
    RESOLVE --> ENF["Enforcer / version lock"]
    ENF --> UNIT["Unit + adapter tests"]
    UNIT --> CONTRACT["WireMock contract tests"]
    CONTRACT --> SBOM["SBOM + vulnerability scan"]
    SBOM --> BUILD["Reproducible artifact"]
    BUILD --> IT["Approved staging read-only smoke"]
    IT --> CANARY["Canary deployment"]
    CANARY --> MON["ARMS/CloudMonitor SLO"]
~~~

**Not every PR needs live cloud calls.** Keep live smoke checks gated behind trusted branches, nightly jobs, or release pipelines with tightly scoped identities and quotas—never expose cloud tokens to unreviewed fork PRs.

### 14.2. Configuring Maven Test Plugins

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <version>3.5.3</version>
    </plugin>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
      <version>3.5.3</version>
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
~~~

Plugin versions shown are **illustrative pins**; check Maven Central and your parent POM first. Failsafe picks up `*IT` classes on `mvn verify`, so still enforce **tags/environment guards** or dedicated profiles to ensure PR pipelines never hit cloud endpoints with live credentials.

### 14.3. Generating a CycloneDX SBOM

**SBOM (Software Bill of Materials)** inventories all direct and transitive components bundled into an artifact—distinct from a Maven BOM managing build versions.

~~~xml
<plugin>
  <groupId>org.cyclonedx</groupId>
  <artifactId>cyclonedx-maven-plugin</artifactId>
  <version>2.9.3</version>
  <executions>
    <execution>
      <phase>package</phase>
      <goals><goal>makeAggregateBom</goal></goals>
    </execution>
  </executions>
</plugin>
~~~

**Version `2.9.3` is illustrative**; verify approved plugin policies and schemas before release. The CycloneDX Maven plugin emits aggregate direct/transitive dependency manifests in XML/JSON. Store SBOMs alongside artifact digests and deployment records without substituting them for static analysis, image scanning, or runtime testing.

### 14.4. Vulnerability Scanning and False Positives

When a scanner flags a CVE in `tea-openapi`, Apache HttpClient, Jackson, or Log4j, never:

- Dismiss it merely as "only a transitive dependency."
- Blindly force the newest version without running compatibility suites.
- Update the POM while an old JAR remains cached in container layers.
- Strip CVEs from SBOMs or reports.

Workflow:

1. Confirm the flagged artifact is **actually resolved/shipped** and whether the vulnerable code path is reachable.
2. Locate the minimal compatible fix (product SDK, BOM, or runtime patch).
3. Run the full test stack; document approved VEX/waivers with security review if unreachable/non-exploitable.
4. Attach an owner and expiration date to every waiver.
5. Rebuild, redeploy, and verify the **runtime classpath** and regenerated SBOM.

**An SBOM alone does not prevent vulnerabilities or misconfigurations**; conversely, a CVE-free cloud SDK can still be misconfigured with unsafe endpoints or credentials.

### 14.5. CI Pipeline Pseudo-YAML

~~~yaml
# Generic CI pipeline illustration, not executable workflow syntax.
stages:
  - resolve-and-validate
  - unit-tests
  - adapter-contract
  - sbom-security
  - build-package
  - staging-smoke-approved
  - canary-deploy

policies:
  on_untrusted_pr:
    cloud_credentials: denied
    live_cloud_tests: disabled
  on_release:
    require_approved_ram_role: true
    region_allowlist: required
    artifact_digest_pin: required
    rollback_plan: required
~~~

**Do not copy verbatim into GitHub Actions, GitLab CI, or Jenkins**; adapt to your CI engine's schema while enforcing **identity gating, version reproducibility, test separation, and traceability**.

### 14.6. Artifact Provenance and Rollback

Before releasing:

- Record commit SHA, JDK version, Maven/Gradle version, SDK coordinates, resolved dependency tree, and SBOM.
- Pin container images by **immutable digest**, never mutable `latest` tags.
- Archive adapter contract and staging smoke reports.
- Log deployment changes touching endpoints, credentials, or timeouts.
- Roll out via 1–5% canary monitoring SDK error codes, latency, and `RequestId` trends.
- Remember that **rolling back an application JAR never rolls back cloud mutations**; inspect resource state after rollback.

## 15. Disciplined Version Upgrades and Compatibility Testing

### 15.1. Questions Every Dependency-Update PR Must Answer

| Review question | Evidence |
| --- | --- |
| Which artifact is changing and why? | CVE / bugfix / feature / compatibility note |
| Before → after versions? | POM/Gradle diff and release notes |
| What changed in Tea/Credentials/HTTP runtimes? | Before/after resolved dependency trees |
| Any model or API signature changes? | Compilation, binary/API diff, contract tests |
| Any changes to retry/timeout/auth defaults? | Config diff + fault-injection tests |
| Any IAM/Region/endpoint impacts? | Staging read-only smoke test |
| Does dependency convergence still pass? | Maven Enforcer / Gradle lock evidence |
| Does SBOM/CVE scan pass? | Artifact SBOM + security report |
| Canary and rollback plan? | SLO thresholds, owner, rollback command |

### 15.2. Migrating Classic V1 → V2 Safely

Never replace live production calls in a single massive rewrite. Lower-risk steps:

1. Extract the domain port first, keeping the **V1 adapter** behind it.
2. Add the **V2 adapter** alongside it in the infrastructure module without accidentally injecting both beans into Spring DI.
3. Run the identical **contract test suite** (same semantic expectations) against both V1 and V2.
4. For non-sensitive read-only APIs, optionally shadow-compare outputs within rate limits and budget.
5. Flip the V2 adapter on via configuration in staging, then canary.
6. Monitor exceptions, pagination, statuses, `RequestId`s, and latency.
7. Remove V1 SDK dependencies once confidence stabilizes, shrinking classpath conflict surface.
8. If response schemas differ, adapt inside the V2 mapper—**never mutate the domain port merely for SDK churn**.

### 15.3. Avoid Big-Bang Migrations

Never bundle all of these into one PR:

~~~text
JDK 17 → 21
Spring Boot 3.x → 4.x
ECS V1 → ECS V2
OSS V1 → OSS V2
Credential AK → OIDC
Public endpoint → VPC endpoint
Timeout/retry policy changes
~~~

If everything changes at once, a `403` might come from credentials/RAM, endpoint Region, SDK signing, or application code—making isolation painful. Split into small PRs and canary each layer with a clean rollback path.

### 15.4. Why Upgrades Require Executable Runtime Tests

`mvn compile` mainly proves your source matches the **compile-time classpath**. It never proves:

- The packaged fat/shaded JAR runtime classpath matches compile time.
- Tea/Credentials methods exist identically at runtime.
- SDK serialization matches the OpenAPI server.
- The credential chain works on ACK/ECS rather than just a laptop.
- Connection pools, TLS certificates, proxies, and regional endpoints connect properly.
- Async/multithreaded client lifecycle and shutdown behave safely.

That is why release gates require at least **unit + adapter contract + live read-only smoke tests** with controlled cloud exposure.

## 16. Troubleshooting Dependencies and Adapters on Alibaba Cloud

### 16.1. Symptom Matrix

| Symptom | Common cause | First check | Fix |
| --- | --- | --- | --- |
| `ClassNotFoundException` | Missing Tea/Credentials class, wrong scope, shading | `dependency:tree`, packaged JAR | Restore compatible dependency |
| `NoSuchMethodError` | Older runtime JAR than compile-time API | `dependency:tree -Dverbose`, runtime classpath | Align compatible Tea/Credentials, rebuild |
| `NoSuchFieldError` | Model fields/signature version mismatch | Generated model, shaded JARs | Pin and test product SDK |
| `UnsupportedClassVersionError` | Runtime JDK older than class bytecode | `java -version` vs. Maven toolchain | Align runtime JDK |
| `Could not find artifact` | Wrong coordinates/version/repo | SDK Center / Maven Central | Pin valid version, check mirrors |
| `unable to get credentials` | Missing env/role/OIDC/profile, IMDS unreachable | Credential chain, caller identity | Fix role/provider; no root AK |
| HTTP 403 | Missing RAM action, wrong account, policy condition | `RequestId` + OpenAPI Diagnostics | Fix least-privilege policy |
| HTTP 400 missing `RegionId` | Bad request mapping | Request fixture/validation | Map required fields |
| `SignatureDoesNotMatch` | Bad AK/STS, clock skew, wrong endpoint/proxy | Timestamp/NTP, Region, credential provider | Fix signing/clock; keep TLS on |
| `TeaUnretryableException` | Network timeout/DNS after attempts | VPC/SG/DNS/proxy/client timeouts | Fix transport and bound retries |
| `TeaException` | OpenAPI business error | `code`/`RequestId`/product docs | Classify; never blindly retry |
| `Throttling` | Excessive QPS or quota exhaustion | QPS per app, retry ratio | Backoff/jitter, cap concurrency |
| Missing `Instances` in body | Empty page or SDK schema mismatch | Raw fixture / SDK version | Null-safe mapping / schema check |
| Pages loop forever | Broken `NextToken` handling | Page trace / captured requests | Guard repeated tokens + `maxPages` |
| Test unexpectedly launches ECS | Test invoked write API | IAM, test tags/profiles, audit logs | Revoke write role, halt tests, clean up |
| Passes locally, fails on ACK | Different credentials/VPC/DNS/JDK | Runtime classpath/IMDS/OIDC/endpoint | Compare container image and env |
| Unit tests require an AK | App constructs SDK directly | Module imports / dependency graph | Extract port and inject fake |
| SDK upgrade compiles yet fails in prod | Missing contract/runtime tests | Before/deployed SBOM | Roll back, add runtime contracts |

### 16.2. Analyzing `NoSuchMethodError`

Example:

~~~text
java.lang.NoSuchMethodError:
  com.aliyun.credentials.Client.getCredential()
  at com.aliyun.teaopenapi.Client...
~~~

Investigation steps:

1. Record deployed SDK artifacts/versions, commit SHA, JDK, and container digest.
2. Locate the exact missing class/method in the stack trace.
3. Inspect `dependency:tree` / `dependencyInsight` for `credentials-java`, `tea-openapi`, and `tea`.
4. Check `BOOT-INF/lib` inside the fat/shaded JAR against the compile classpath.
5. Diff dependency graphs before and after the PR.
6. Align compatible versions via `dependencyManagement`/constraints.
7. Run an adapter contract test invoking the real SDK from the packaged artifact, not just interface mocks.
8. Canary safely; on failure, roll back the artifact and reconcile any cloud mutations.

Never rely on `mvn -U` alone—it refreshes metadata/cache without fixing version incompatibilities.

### 16.3. Credential Chain Precedence Hitting the Wrong Account

Suppose a CI runner holds `ALIBABA_CLOUD_ACCESS_KEY_ID` for a shared account alongside an OIDC lab role:

- The default chain may pick the static AK env var **ahead of OIDC**.
- Read-only tests silently query the **wrong account**.
- The build turns green while account isolation is violated.

Fixes:

1. Keep static AK environment variables out of OIDC runners.
2. Assert expected account identity via STS `GetCallerIdentity` in live tests.
3. Fail closed on allowlist mismatches.
4. Isolate dedicated principals, tags, and quotas.

### 16.4. Connect Timeouts Differ From Permission Errors

On **`TeaUnretryableException: timeout`**:

1. Verify DNS resolution for the endpoint inside the ECS instance or ACK Pod.
2. Verify HTTPS TCP 443 connectivity to the product endpoint per network policy.
3. Check VPC routes, DNS, Security Groups/NACLs, proxy/`noProxy`, and CA trust stores.
4. Verify Region and public/VPC endpoint selection before raising timeouts.
5. Never switch to plain HTTP or `ignoreSSL=true` in production.

On **HTTP `403`**:

1. Network connectivity and basic request delivery likely reached the server.
2. Inspect `code` and `RequestId` on `TeaException`.
3. Check RAM actions, resource scopes, policy conditions, and token expiration.
4. Use OpenAPI Diagnostics rather than testing resource creation just to "see if the role works."

### 16.5. Throttling and Retry Storms

Suppose an adapter polls `DescribeInstances` at 5 req/s per Pod, and HPA scales from 10 to 100 Pods:

~~~text
Before: 10 pods × 5 req/s  = 50 OpenAPI req/s
After: 100 pods × 5 req/s = 500 OpenAPI req/s
SDK autoretry could increase actual physical attempts further
~~~

These are **illustrative upper-bound calculations**, not official Alibaba Cloud ECS quotas. Remediations:

- Replace per-Pod polling with a scheduled **central inventory collector** and TTL cache.
- Enforce global/per-account rate limits and bounded concurrency.
- Use exponential backoff with jitter per product throttling docs.
- Measure retry ratios, throughput, `RequestId`s, and costs.
- Never bump `maxAttempts` on 429 without checking quotas first.

### 16.6. 12-Step Production Incident Runbook

1. **Open incident:** UTC timestamp, app/JDK/image digest, product, Region, and redacted account ID.
2. **Assess impact:** are only read-only ECS calls failing, or were create/delete workflows interrupted mid-flight?
3. **Protect resources:** pause destructive automation and preserve the operation journal.
4. **Classify fault:** classloading, Tea network failure, 403/400 business error, throttling, or mapping bug.
5. **Check runtime dependencies:** SDK, Tea/Credentials versions, HTTP transport, packaged JAR contents.
6. **Check identity/endpoint:** RAM/STS, Region, VPC/public endpoint, TLS, and DNS.
7. **Check OpenAPI status/quotas:** `RequestId`, OpenAPI Diagnostics, throttling counters.
8. **Check attempt amplification:** SDK `autoretry` vs. app retries, HPA scale, burst QPS.
9. **Mitigate:** roll back artifact, disable unsafe retries, fix credentials/network, or throttle polling.
10. **Canary:** pass contracts and read-only smoke checks with zero unexpected mutations.
11. **Reconcile:** verify resources touched before the incident and clean up via owner approvals.
12. **Postmortem:** add missing test fixtures, lock dependencies, update CVE policies, runbooks, and budget guards.

### 16.7. Application Rollbacks Never Automatically Roll Back Resources

If automation creates a vSwitch before `RunInstances` fails prior to persisting state:

- Rolling back the JAR restores code only; the vSwitch remains in the cloud.
- Inspect the operation journal, `ResourceId`, and ActionTrail—**never sweep-delete every vSwitch matching a similar name**.
- Never delete resources owned by other workloads.
- Ensure re-runs enforce idempotency and reconciliation to avoid double-creating.

### 16.8. Safe Diagnostic Record

~~~json
{
  "utc": "2026-11-29T10:00:00Z",
  "service": "cloud-inventory",
  "sdk_artifact": "com.aliyun:ecs20140526",
  "sdk_version": "5.3.0",
  "region": "cn-hangzhou",
  "operation": "DescribeInstances",
  "request_id": "req-redacted-lab",
  "error_category": "THROTTLED",
  "attempts": 1,
  "total_duration_ms": 850,
  "retry_enabled": false,
  "role_identity": "approved-lab-role",
  "artifact_digest": "sha256:REDACTED",
  "cloud_resources_mutated": false
}
~~~

**Illustrative log record, not default SDK output.** Never log AccessKeys, SecretKeys, STS tokens, `Authorization` signatures, raw headers, or PII into SLS. `RequestId` suffices to look up OpenAPI Diagnostics under proper permissions.

## 17. Capstone Lab: Upgrading the ECS SDK and Testing the Adapter

### 17.1. Scope and Safety Rules

You act as a platform engineer tasked with upgrading the ECS Java SDK in an instance inventory service. Your goal is to prove the SDK upgrade **preserves domain behavior** while requiring **zero live cloud calls for unit and contract tests**.

| Item | Lab value |
| --- | --- |
| Service | `cloud-inventory` (Spring Boot) |
| Operation | `DescribeInstances` (read-only) |
| Java | 21 |
| Sample SDK | `com.aliyun:ecs20140526:5.3.0` |
| Region | `cn-hangzhou` (hypothetical; swap for your lab Region) |
| `MaxResults` | `2` in test fixtures |
| Domain port | `EcsQueryPort` |
| Domain type | `CloudVm` |
| Unit test tools | JUnit Jupiter, fake transport / optional Mockito |
| Adapter contract | WireMock JUnit Jupiter |
| Live test | Optional, read-only RAM role in lab only |
| Runtime | Spring Boot 3.5 / Java 21 demo; verify against your target |
| Expected spend | **0** when running offline tests only |

**Never invoke live ECS create or delete APIs** in this lab. Without a cloud account, you can complete everything using Maven/Gradle, unit/contract suites, and simulated/expected reporting. Never use root AccessKeys.

### 17.2. Lab Architecture Diagram

~~~mermaid
flowchart LR
    CLI["Test/CLI"] --> SVC["CloudVmInventoryService"]
    SVC --> PORT["EcsQueryPort"]
    PORT --> ADP["AlibabaEcsQueryAdapter"]
    ADP --> SDK["ECS SDK V2"]
    SDK --> CLOUD["Alibaba ECS OpenAPI"]
    UNIT["Unit tests"] -. "Fake port" .-> PORT
    CONTRACT["Contract tests"] -. "WireMock" .-> SDK
    STAGING["Read-only smoke (optional)"] -. "Approved role" .-> CLOUD
~~~

### 17.3. Task A — Pick Versions and Build an Inventory

1. Look up ECS SDK V2 in Alibaba Cloud SDK Center.
2. Record Maven coordinates (`groupId`/`artifactId`/`version`), API version, and JDK requirement.
3. Record resolved versions of **Tea/OpenAPI/Credentials** from `dependency:tree` rather than guessing from POMs.
4. Inventory any existing V1/V2 dependencies plus Spring Boot, JUnit, WireMock, and HTTP client versions.
5. Save before/after dependency trees as CI artifacts.

Template:

| Artifact | Before | After | Reason | Owner |
| --- | --- | --- | --- | --- |
| `com.aliyun:ecs20140526` | Fill in | e.g. `5.3.0` | Bugfix / feature / security | App owner |
| `com.aliyun:tea-openapi` | Resolved | Resolved | Compatibility | Platform |
| `com.aliyun:credentials-java` | Resolved | Resolved | Credential refresh | Security |
| HTTP client | Resolved | Resolved | TLS / timeouts | Platform |
| JDK | 21 | 21 | Avoid simultaneous major upgrade | Platform |

### 17.4. Task B — Create a Version-Pinned `pom.xml`

Start from the POM in section 3.1; add test-scoped JUnit/Mockito/WireMock plus Maven Enforcer and CycloneDX if permitted. Run in your **lab project**:

~~~bash
mvn -version
mvn dependency:tree -Dincludes=com.aliyun
mvn help:effective-pom
mvn -q -DskipTests package
~~~

Verify that the chosen ECS SDK version and common runtime dependencies exhibit no unexplained conflicts.

### 17.5. Task C — Isolate Port and Domain

Create `CloudVm`, `EcsQueryPort`, and `CloudVmInventoryService` as in section 5. Confirm:

- Zero `com.aliyun.*` imports exist in domain/application packages.
- `list(region, pageSize)` rejects invalid inputs before reaching the SDK.
- Pagination bounds page counts and catches repeated `NextToken` values.
- Public API DTOs never expose raw SDK models.
- Unit tests instantiate the application service directly with a fake port.

### 17.6. Task D — Fake Two-Page Inventory

Use fake fixtures:

~~~json
{"page":1,"instances":[
  {"id":"i-lab-001","status":"Running"},
  {"id":"i-lab-002","status":"Stopped"}
],"nextToken":"page-two"}
~~~

~~~json
{"page":2,"instances":[
  {"id":"i-lab-003","status":"Running"}
],"nextToken":null}
~~~

Verify the service returns 3 `CloudVm` records across 2 pages with zero live calls. Add edge-case tests for empty pages, repeated tokens, missing IDs, page caps, and invalid Regions.

### 17.7. Task E — Verify Request Translation

Wire a fake `EcsSdkTransport` capturing `DescribeInstancesRequest` and `RuntimeOptions`:

- `RegionId=cn-hangzhou`.
- `MaxResults=2`.
- Page 1 keeps `NextToken` unset/null per SDK contract.
- Page 2 sets `NextToken=page-two`.
- `connectTimeout`/`readTimeout` stay within lab bounds.
- `autoretry=false` in the baseline test.

Ensure the adapter **never hardcodes RAM AccessKeys** and never logs `Authorization`.

### 17.8. Task F — WireMock Adapter Contract

1. Start WireMock on a dynamic loopback port.
2. Initialize the **real ECS SDK `Client`** pointing at loopback with fake test credentials.
3. Stub HTTP 200 matching the ECS response schema.
4. Confirm **the SDK parses the response** and the adapter maps items accurately.
5. Assert against WireMock's request journal for `RegionId`, `MaxResults`, `NextToken`, and API action per observed wire format.
6. Test empty/malformed JSON, HTTP 403/429/503, and read timeouts.
7. Confirm zero outbound HTTP traffic leaves toward Alibaba Cloud domains.

**Never treat passing local WireMock tests as proof of IAM permissions, server-side signature validation, or account activation.**

### 17.9. Task G — Simulate a Dependency Conflict

On a **separate lab branch**:

1. Construct a sample POM where two dependencies pull incompatible `tea-openapi` versions.
2. Run `mvn dependency:tree -Dverbose` and inspect resolved vs. omitted paths.
3. Run Maven Enforcer (`requireUpperBoundDeps` / `dependencyConvergence`).
4. Deliberately introduce a mismatched version if needed to observe missing-method failures (never in production).
5. Determine whether to upgrade the product SDK or align the common runtime.
6. Resolve via `dependencyManagement` and re-run adapter contract tests.
7. Document the diff and rationale.

If `ClassNotFound`/`NoSuchMethod` cannot be reproduced practically, **do not fabricate logs**—document the expected conflict graph and mitigation cleanly.

### 17.10. Task H — Retries and Error Translation

| Synthetic error | Expectation |
| --- | --- |
| HTTP 403 | `PERMISSION_DENIED`, zero retries |
| Network failure | `TEMPORARILY_UNAVAILABLE` / controlled error |
| HTTP 429 | `THROTTLED`, bounded retries only |
| Invalid JSON / empty body | `INVALID_RESPONSE` / `UNKNOWN` with audit log |
| Excess pages | Controlled pagination-limit error |
| Repeated `NextToken` | Fail fast |
| Unknown error code | `UNKNOWN`, never swallowed |

**Do not retry mutating APIs in this lab**; keep live checks read-only, and analyze on paper how `RunInstances` differs.

### 17.11. Task I — Generate and Scan an SBOM

In a project configured with the approved plugin:

~~~bash
mvn -DskipTests package
mvn org.cyclonedx:cyclonedx-maven-plugin:2.9.3:makeAggregateBom
~~~

Inspect the generated SBOM for resolved versions of `com.aliyun:ecs20140526`, `tea`, `tea-openapi`, and `credentials-java`, attaching your application digest and any **CVE scan report**. Record owner-approved waivers for false positives without deleting evidence.

### 17.12. Task J — CI Gate Separation

Define three pipeline tiers:

~~~text
1) PR (untrusted):
   compile → unit → contract → dependency scan → SBOM
   zero cloud credentials

2) Trusted release:
   all PR checks → artifact digest → optional read-only cloud smoke
   STS/OIDC role, region/account allowlist

3) Destructive sandbox only (not part of this lesson):
   explicit approval → tagged resources → cleanup and billing audit
~~~

Test a failing PR with broken dependency convergence to verify CI blocks it, confirming unit tests need no credentials or egress.

### 17.13. Task K — Optional Live Read-Only Smoke Test

Only inside an authorized cloud lab:

1. Configure an external **account/Region allowlist**.
2. Use a dedicated read-only RAM role/STS identity.
3. Call `DescribeInstances` with a small page size and short timeout.
4. Do not force instances to exist—**an empty list is a valid response**.
5. Log redacted `RequestId`, outcome/latency, identity, and SDK/runtime versions.
6. Never create or delete VMs just to populate sample data.
7. Stop and investigate on 403/429 rather than retrying endlessly.

If no account/budget exists, record **`NOT RUN – optional live verification`** rather than reporting a fake PASS.

### 17.14. Task L — Canary and Rollback Checklist

Assuming `cloud-inventory` deploys to ACK/ECS:

- Pin the container image digest and verify Java runtime version.
- Monitor `TeaException` and `TeaUnretryableException` rates.
- Monitor OpenAPI p95/p99 latency and 4xx/5xx counts.
- Monitor instance/page count variance and duplicate IDs.
- Monitor credential refresh failures, caller identity, and active endpoint Region.
- Diff normalized outputs from old vs. new adapters across read-only fixtures.
- Keep an artifact revert command ready with zero destructive canary tests.

### 17.15. Task M — Cleanup

- Shut down WireMock and local stubs after tests.
- Keep fake credentials out of logs and persisted artifacts.
- Revoke/expire temporary CI tokens per policy.
- Leave shared MSE/ACK/ECS resources untouched.
- If any dedicated sandbox resource was approved and created, delete strictly by **recorded resource ID** and verify zero ongoing billing.
- Archive SBOMs, dependency trees, test reports, and runbooks in the approved artifact repository.

### 17.16. Lab Report Deliverables

| Deliverable | Acceptance criteria |
| --- | --- |
| Dependency inventory | Direct/transitive versions, provenance, compatibility |
| Build reproducibility | Pinned/locked versions, Enforcer passing, zero surprise upgrades |
| Architecture | Domain port → Alibaba adapter → SDK separation |
| Unit tests | Offline, zero AKs, covers pagination and validation |
| Adapter tests | Request fields, `RuntimeOptions`, mapping, and error translation |
| Contract tests | Real SDK via WireMock + schema/timeout/4xx/5xx coverage |
| IAM and endpoint design | RAM roles, Region, VPC/TLS, and endpoint allowlists |
| Security | SBOM/CVE scan, zero leaked secrets, read-only access |
| Optional cloud smoke | Accurately recorded as `PASS` or `NOT RUN` |
| Release | Canarying, rollback plan, trace/`RequestId`s |
| Cost / cleanup | Zero unauthorized cloud resources provisioned |

**Technical completion** requires concrete test evidence and clear policies—not just "mvn package built." A green build missing adapter contract tests or using root credentials is not production-ready.

## 18. Case Study: An SDK Upgrade Breaks ECS Management Only in Production

### 18.1. Hypothetical Context

An internal Java platform runs:

~~~text
Application: cloud-control-api
Runtime: Spring Boot + Java 21
Modules:
  - ecs-adapter (SDK V2)
  - vpc-adapter (SDK V2)
  - legacy-audit-adapter (SDK V1)
  - cloud-inventory-usecase

Build: mvn package PASS
Local tests: mocked client methods PASS
After deploy: DescribeInstances throws NoSuchMethodError
~~~

This is a **hypothetical case study**, not an incident reported by any real organization.

### 18.2. Technical Root Cause

Inside `pom.xml`:

~~~text
ecs20140526 update
  └── expects Tea/Credentials runtime method M

Other transitive dependency branch
  └── Maven resolves older Credentials jar missing method M
~~~

Unit tests mocked `Client.describeInstances(...)` via Mockito, bypassing SDK signing and serialization paths. The build succeeded while the runtime classpath broke.

### 18.3. Controlled Recovery

1. Pause write-enabled jobs on `cloud-control-api` if side effects exist.
2. Capture the failing commit, image digest, and resolved dependency tree.
3. Filter the dependency tree for `credentials-java` and `tea-openapi` to confirm runtime JAR versions.
4. Roll back the image to the last digest verified by staging smoke and adapter contracts.
5. Reconcile any partial cloud operations dispatched prior to rollback via `RequestId`/operation IDs.
6. On a fix branch, unify versions for true compatibility rather than blindly copying the latest version.
7. Add WireMock contract tests running the real SDK `Client` against ECS fixtures.
8. Enable Enforcer rules/locks and generate SBOM/dependency diffs.
9. Validate via lab read-only integration tests and a controlled canary.
10. Roll out fully once runtime metrics and schemas stabilize.

### 18.4. Before and After Improvements

| Aspect | Before | After |
| --- | --- | --- |
| Where does the SDK live? | Imported across business classes | Isolated in one infrastructure adapter |
| Version policy | Implicit transitive drift | Pinned versions + dependency graph reviews |
| Testing strategy | Mockito on all SDK client calls | Fake domain units + real SDK WireMock contracts |
| Cloud testing | CI using shared AccessKeys | Optional read-only lab STS role |
| Release gates | Compilation passes | Enforcer, contract, SBOM, smoke gates |
| Rollback | Redeploy JAR and hope | Immutable digests, version locks, resource reconciliation |
| Error mapping | Raw `TeaException` leaks | Domain categories + sanitized diagnostics |
| Observability | Generic 500s | Product, Region, `RequestId`, attempt tracking |

### 18.5. Second Scenario: Right Versions, Wrong Endpoint

Even with clean dependencies, an adapter may misconfigure:

~~~text
Config endpoint: ecs.cn-hangzhou.aliyuncs.com
Runtime RegionId:  cn-beijing
Resource actual Region: cn-beijing
~~~

Requests may hit the wrong Region, get rejected/misrouted, or return empty results depending on the API. **Not every cloud adapter bug is a dependency conflict.** Before forcing library upgrades, check Region/endpoint configuration, RAM identity, and SDK error codes.

**Core lesson:** Test at the proper layer. Fake ports validate domain logic, WireMock validates SDK adapter serialization/mapping, and live staging smoke checks verify real IAM/network/service behavior. None completely replaces the other two.

## 19. Common Pitfalls

| Pitfall | Consequence | Correct approach |
| --- | --- | --- |
| Using `LATEST`/`RELEASE`/dynamic ranges in prod | Builds vary unpredictably day to day | Pin and lock versions |
| Copying outdated `artifactId`/versions from blogs | Missing artifacts or legacy V1 pulled in | Check SDK Center for exact product/API version |
| Confusing `ecs20140526` with Maven release numbers | Upgrading wrong artifact | Distinguish API version from JAR version |
| Mixing Classic V1 imports into V2 clients | Compile/runtime errors | Isolate migration adapters in separate packages |
| Treating the async SDK like the sync SDK | Incompatible builders, models, and runtimes | Pick one family and test accordingly |
| Adding every Tea JAR manually at latest version | Binary compatibility breaks | Manage common runtimes deliberately with tests |
| Adding a BOM assuming it adds the dependency | `ClassNotFoundException` | Declare dependencies under `<dependencies>` |
| Disabling failing Enforcer rules globally | Hides future conflicts | Inspect the graph and scope time-boxed waivers |
| Reading `pom.xml` without inspecting resolved trees | Misses winning transitive versions | Run `dependency:tree` / `dependencyInsight` |
| Upgrading JDK, Boot, SDK, and endpoints together | Extremely hard to root-cause | Ship incremental PRs and canaries |
| Fixing `NoSuchMethodError` by wiping all of `~/.m2` | Fails to solve version mediation | Diagnose the runtime classpath |
| Excluding `tea-openapi` with no replacement | Missing classes at runtime | Override only with tested compatible versions |
| Running only compilation checks on SDK upgrades | Runtime/signing bugs reach prod | Run contract tests + smoke checks |
| Importing `DescribeInstancesResponse` in domain code | Tight SDK coupling | Expose domain ports and normalized DTOs |
| Returning raw SDK responses from controllers | Exposes metadata and breaks schemas | Map to domain response DTOs |
| Mocking every SDK method without running real client | Misses binary contract breaks | Test real SDK clients via WireMock |
| Running tests with production credentials | Risk of mutations, PII exposure, cost | Keep unit tests offline without credentials |
| Running live cloud tests on every untrusted PR | Secret leakage, quota/spend hits | Gate behind allowlists + trusted pipelines |
| Using a root AccessKey for read-only tests | Excessive blast radius | Scope to read-only STS/RAM roles |
| Using default chains without verifying identity | Tests quietly hit the wrong account | Verify caller identity and account allowlists |
| Logging `getLastRequest()` verbatim | Exposes signed headers | Redact; log `RequestId` and error category |
| Disabling TLS checks to fix connection errors | MitM and credential theft | Fix trust stores and endpoints properly |
| Allowing users to supply arbitrary endpoint URLs | SSRF and credential exfiltration | Enforce server-side Region/endpoint allowlists |
| Using public endpoints instead of available VPC ones | Extra latency, egress cost, and exposure | Verify official product VPC endpoints |
| Ignoring `NextToken`/`MaxResults` | Dropped data or infinite loops | Loop guards + `maxPages` caps |
| Catching `Exception` and returning empty lists | Masks 403s as "no ECS instances" | Surface typed domain errors cleanly |
| Retrying 403/400 responses | Wastes quota needlessly | Fix permissions or parameters |
| Letting SDK, app, and gateway all retry | Severe attempt amplification | Designate one retry owner and deadline |
| Retrying `RunInstances` blindly after timeouts | Launches duplicate ECS VMs | Use `ClientToken` + reconcile where supported |
| Calling live ECS in unit tests just for 2 pages | Incurs unnecessary cloud setup/spend | Use offline fake multi-page ports |
| Treating WireMock HTTP 200 as proof of IAM | Cloud auth remains untested | Verify via optional read-only smoke test |
| Expecting Alibaba Cloud to run Pact provider checks | No provider verification exists | Combine contract fixtures, docs, and staging |
| Turning off CVE scanners over false positives | Real vulnerabilities slip through | Triage reachability and track waivers |
| Failing to archive SBOMs and artifact digests | Cannot trace deployed JARs during CVEs/bugs | Archive SBOMs, digests, and dependency graphs |
| Rolling back code while leaving created resources | Orphaned infrastructure and billing | Maintain operation journals and reconciliation |
| Sweeping deletions by wildcard name prefix | Risks deleting unrelated workloads | Delete strictly by verified resource ID and owner |

## 20. Self-Check Questions

**1. Why must Alibaba Cloud SDK versions be managed deliberately?**

Because product SDKs transitively pull in Tea, Credentials, and HTTP libraries; a runtime clash can break OpenAPI calls even when code compiles cleanly. Pinning/locking versions, inspecting dependency trees, running adapter tests, and canarying prevent production outages.

**2. Is the API version inside `ecs20140526` the JAR library version?**

No. It identifies the **`2014-05-26`** API version; the JAR version sits afterward in the Maven coordinates (e.g., **`5.3.0`**).

**3. How does V1 Classic Java SDK differ from V2 Darabonba?**

V1 centers on `com.aliyuncs.*` and `aliyun-java-sdk-*` artifacts, whereas V2 uses `com.aliyun.<product><apiversion>.*`, the Tea/OpenAPI runtime, and generated request/response models; their APIs are not drop-in replacements.

**4. Can V1 and V2 coexist inside the same application?**

Yes during gradual migrations via their separate Maven coordinates and packages, provided you verify common runtime conflicts and never mix their client or request models.

**5. Does the asynchronous SDK share the exact `Client` class with ECS V2 synchronous?**

No. The async SDK uses distinct Maven coordinates, packages, request/response builders, and credential types; pick one family intentionally and test it accordingly.

**6. What is the difference between direct and transitive dependencies?**

Direct dependencies are declared explicitly in your build file; transitive dependencies are pulled in by other dependencies. Both land on the runtime classpath and affect compatibility and supply-chain security.

**7. Does adding an artifact to `<dependencyManagement>` place the ECS SDK on the classpath?**

No. `<dependencyManagement>` only governs version/scope defaults; the artifact must still appear in `<dependencies>` (or be pulled transitively).

**8. How do a Maven BOM and an SBOM differ?**

A Maven BOM aligns dependency versions/constraints at build time; an SBOM catalogs all resolved and packaged components for security scanning, auditing, and provenance.

**9. Why might Maven pick an older Tea version than expected?**

Maven dependency mediation selects the nearest definition in the tree—or the first declared at equal depth—not necessarily the highest version.

**10. Which Maven command reveals direct and transitive conflicts?**

`mvn dependency:tree -Dverbose` (optionally filtered with `-Dincludes=com.aliyun`), paired with inspecting the effective POM and packaged JAR contents.

**11. How do Enforcer's `dependencyConvergence` and `requireUpperBoundDeps` differ?**

Convergence enforces that all paths to an artifact agree on one identical version; upper-bound enforcement ensures the resolved version is never lower than any transitively declared version.

**12. Should you blindly exclude `tea-openapi` to silence a `NoSuchMethodError`?**

No. Excluding required runtime artifacts without a compatible replacement usually causes `ClassNotFoundException`. Diagnose the dependency graph and verify method compatibility instead.

**13. Does a Gradle version catalog automatically lock resolved transitive versions?**

No. A version catalog centralizes coordinates; you need platforms/constraints and Gradle dependency locking to pin resolved transitive versions.

**14. Why forbid dynamic dependency ranges like `5.+` in release builds?**

Because building the exact same source commit on two different days can resolve different binaries, undermining reproducibility and security stability.

**15. What is a port in hexagonal architecture?**

An SDK-independent interface expressing an application/domain need (such as `EcsQueryPort.listPage`), implemented externally by an adapter using the SDK.

**16. Why avoid returning `DescribeInstancesResponse` directly from REST controllers?**

It leaks generated schemas and sensitive metadata to callers and causes breaking API changes whenever the SDK updates; map to domain/API DTOs instead.

**17. Should the adapter handle iterating through 10,000 pages internally?**

The adapter should fetch and map single pages; the application layer sets page caps, record/memory limits, or streaming policies.

**18. What risk does a repeating `NextToken` pose?**

Infinite loops, runaway OpenAPI billing, and quota exhaustion. Detect repeating tokens and enforce `maxPages`.

**19. Does receiving zero ECS instances mean an empty Region or missing permissions?**

You may conclude the Region is empty only on a **successful empty response**. Never map HTTP 403 or timeouts to an empty list.

**20. Should good application-service unit tests call live Alibaba Cloud endpoints?**

No. They use fake ports to test validation, pagination, and business rules offline with zero network calls or credentials.

**21. Does mocking SDK methods with Mockito adequately test serialization and signing?**

No. Mocking skips real SDK execution; adapter contract tests running the real SDK against HTTP stubs are still needed.

**22. What role does WireMock play in this test architecture?**

Local adapter/protocol contract testing: the real SDK sends HTTP requests to a loopback stub to test serialization, parsing, and error handling—without proving live IAM, Region routing, or server-side signing.

**23. If WireMock returns HTTP 200, are your Alibaba Cloud RAM permissions confirmed?**

No. Only a live read-only integration test in an approved lab account confirms real RAM permissions.

**24. Why must test suites never use production AccessKeys?**

Risks leaking secrets, mutating live resources, exhausting quotas/budgets, and breaking CI isolation. Offline suites need zero AKs.

**25. How can the credential provider chain accidentally hit the wrong account?**

A leftover static AccessKey environment variable can take precedence over OIDC or a lab RAM role. Always verify actual caller identity.

**26. Which credentials are preferred on ECS and ACK?**

Supported RAM roles, STS, and OIDC workload identities scoped by least privilege with token auto-refresh—never root AccessKeys baked into code or images.

**27. Why reject arbitrary endpoint URLs from user HTTP requests?**

Risks SSRF, credential exfiltration, Region mismatches, and TLS/proxy bypasses. Select endpoints from server-side allowlists.

**28. How do `Config.setEndpoint` and `setRegionId` differ?**

`setEndpoint` pins the exact service host, whereas `setRegionId` helps the SDK resolve endpoints automatically when omitted. Always look up official VPC endpoints in docs rather than assembling strings.

**29. In Java V2 SDK, which timeout configuration takes precedence?**

Per docs, per-request `RuntimeOptions` overrides client `Config`, which overrides SDK defaults.

**30. Does the V2 SDK automatically retry every 4xx business error?**

No. Docs state auto-retry targets network failures when enabled; business errors like invalid parameters or nonexistent resources require dedicated handling.

**31. Why avoid running SDK retries and application retries simultaneously?**

Attempts multiply across layers, tripping quotas and inflating timeouts and costs; designate one retry owner and a global deadline.

**32. What should you log when a `TeaException` occurs?**

Error code, sanitized message/category, `RequestId`, operation, Region, elapsed time, and attempt count—never credentials, `Authorization` headers, or sensitive payloads.

**33. Does `TeaUnretryableException` prove the cloud rejected the business request?**

No. It generally signals network/transport exhaustion with an uncertain outcome; mutating calls may already have executed server-side.

**34. Why are idempotency and `ClientToken` vital when creating resources?**

On lost responses or timeouts, blind retries risk duplicate resources; supply `ClientToken` where supported and reconcile resource states.

**35. What safeguards must surround live read-only integration tests?**

Explicit opt-in environment flags, account/Region allowlists, dedicated read-only RAM roles, short-lived credentials, bounded timeouts/QPS, and zero mutations.

**36. What is a "destructive test" and why disable it by default?**

Any test calling create/modify/delete APIs, carrying financial cost and state risk. Run only in isolated sandboxes with approval, ownership tags, cost caps, and automated cleanup.

**37. Can Testcontainers replace live Alibaba ECS integration tests?**

No. It emulates dependencies like MySQL or Redis, not Alibaba Cloud ECS OpenAPI IAM, signing, regional routing, or control-plane behavior.

**38. Why archive an SBOM and image digest with every release?**

To trace the exact code and direct/transitive libraries running in production during incidents or CVEs instead of guessing from current git branches.

**39. Does a passing compile after an SDK upgrade prove production safety?**

No. You still need adapter/HTTP contract tests, credential/network/Region verification, canaries, rollbacks, and reconciliation plans.

**40. What defines closure of an SDK version regression incident?**

A converged dependency graph, resolved runtime errors, passing adapter contracts, passing (or explicitly justified `NOT RUN`) live read-only smoke tests, recovered service SLOs, reconciled cloud mutations, and archived artifacts/waivers/rollback records.

## 21. Glossary

| Term | Meaning |
| --- | --- |
| **Alibaba Cloud SDK V1 (Classic)** | Legacy SDK family using `com.aliyuncs.*` packages |
| **Alibaba Cloud SDK V2 (Darabonba)** | Tea/OpenAPI SDK generated per product API version |
| **Java Async SDK** | Separate asynchronous SDK with distinct packages, clients, and credential types |
| **OpenAPI** | APIs for managing Alibaba Cloud resources and services |
| **SDK Center** | Portal listing product SDKs, versions, install instructions, and API metadata |
| **API Version** | Product API specification version, e.g., ECS `2014-05-26` |
| **Artifact Version** | Specific JAR release version on Maven |
| **Maven Coordinates** | `groupId` + `artifactId` + `version` (+ classifier/type if applicable) |
| **Direct Dependency** | Library declared directly by the project |
| **Transitive Dependency** | Library pulled in indirectly via another dependency |
| **Dependency Graph** | Graph of all resolved project dependencies |
| **Dependency Mediation** | Maven's rules for picking one version when conflicts occur |
| **BOM (Bill of Materials)** | Build manifest aligning compatible dependency versions |
| **SBOM (Software Bill of Materials)** | Inventory of an artifact's components for auditing and security |
| **`dependencyManagement`** | Maven block controlling transitive/declared versions and scopes |
| **Version Catalog** | Gradle mechanism centralizing coordinates and version aliases |
| **Gradle Platform** | Gradle dependency constraint alignment mechanism |
| **Dependency Locking** | Persisting resolved dependency versions for reproducible builds |
| **Maven Enforcer** | Plugin enforcing JDK, dependency, and version rules |
| **`dependencyConvergence`** | Rule requiring all paths to an artifact to agree on one version |
| **`requireUpperBoundDeps`** | Rule preventing resolved versions older than any transitive bound |
| **Exclusion** | Explicitly omitting a transitive artifact |
| **Binary Compatibility** | Runtime compatibility of class and method signatures |
| **`NoSuchMethodError`** | JVM error when runtime bytecode lacks a method expected at compile time |
| **`ClassNotFoundException`** | Error when the JVM/classloader cannot locate a class |
| **Shading / Fat JAR** | Packaging dependencies into a single runnable release artifact |
| **Hexagonal Architecture** | Architecture separating domain ports from infrastructure adapters |
| **Port** | SDK-independent interface expressing an application need |
| **Adapter** | Concrete implementation of a port using an SDK, HTTP client, or DB |
| **Anti-Corruption Layer** | Layer translating external models/errors into clean domain types |
| **DTO / Record** | Data-transfer structure / Java record |
| **SDK Transport Seam** | Thin interface enabling offline faking/mocking of SDK calls |
| **`DescribeInstances`** | ECS OpenAPI listing ECS instance metadata |
| **`RegionId`** | Region identifier targeted by an API call or resource |
| **Endpoint** | Service hostname/address used for OpenAPI requests |
| **VPC Endpoint** | Private endpoint accessed over a VPC where supported |
| **`NextToken`/`MaxResults`** | Token-based ECS pagination parameters |
| **Eventual Consistency** | Distributed reads may temporarily lag recent mutations |
| **`TeaException`** | SDK V2 exception representing OpenAPI/business errors |
| **`TeaUnretryableException`** | Exception typically signaling exhausted network retries |
| **`RuntimeOptions`** | Per-call timeout/retry/proxy overrides in SDK V2 |
| **Credentials Provider** | Component resolving and refreshing STS/AccessKey credentials |
| **Default Credential Chain** | Ordered lookup sequence across credential sources |
| **RAM / STS / OIDC** | Access control, temporary tokens, and identity federation |
| **IMDSv2** | Session-hardened instance metadata service |
| **TLS / mTLS** | Transport encryption and optional mutual authentication |
| **`RequestId`** | Server-generated request identifier used in OpenAPI Diagnostics |
| **Unit Test** | Fast in-process test with zero cloud dependencies |
| **Fake / Mock** | Test double substituting real dependencies or stubbing behavior |
| **Contract Test** | Test checking serialization, wire format, and schema mapping |
| **WireMock** | Local HTTP stub server used in contract/integration tests |
| **Testcontainers** | Runs real containerized dependencies (like DBs) during tests |
| **Integration Test** | Tests interacting across real components or staging cloud |
| **Smoke Test** | Quick validation of a critical path in a realistic environment |
| **Test Pyramid** | Strategy favoring many unit tests, fewer integration tests, minimal E2E |
| **CI/CD Gate** | Automated verification required prior to promotion/deployment |
| **Canary Release** | Exposing a new release to a small traffic slice before full rollout |
| **Rollback / Reconciliation** | Reverting application artifacts and reconciling lingering cloud side effects |
| **CVE / VEX** | Vulnerability identifier / Vulnerability Exploitability Exchange |
| **Artifact Digest** | Cryptographic hash uniquely identifying a built artifact/image |
| **Provenance** | Verifiable metadata linking build inputs, outputs, and origin |
| **Idempotency** | Repeating an intent without producing duplicate side effects |
| **`ClientToken`** | Deduplication token supported by select mutating OpenAPIs |
| **Throttling / Backoff** | Rate limiting and waiting progressively between retries |
| **SLS / ARMS / CloudMonitor** | Alibaba Cloud logging, tracing/APM, and monitoring services |

## Official References

Sources verified for the **2026** ecosystem, prioritizing Alibaba Cloud SDK/OpenAPI Documentation, Apache Maven/Gradle, WireMock, and CycloneDX. Java APIs, Maven plugin versions, SDK security defaults, and ECS/VPC endpoints vary across Regions, product versions, and runtimes. **Check SDK Center / Maven Central for currently supported versions in production—never assume versions shown in examples remain the latest.**

### A. Alibaba Cloud Java SDK V2 and OpenAPI

1. [Alibaba Cloud SDK – V2.0 Java SDK common dependencies/configuration](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/).
2. [Alibaba Cloud SDK – Integrate Java SDK V2 and initialize client](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk).
3. [Alibaba Cloud ECS – SDK V2.0 Java DescribeInstances example](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java).
4. [Alibaba Cloud ECS – ECS/VPC SDK installation example](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-an-sdk-to-create-ecs-instances).
5. [Alibaba Cloud SDK – Upgrade from Classic V1 to V2](https://www.alibabacloud.com/help/en/sdk/developer-reference/upgrade-v1-sdk-guide).
6. [Alibaba Cloud SDK – V1/V2 compatibility and artifact naming](https://www.alibabacloud.com/help/en/sdk/dependencies-1).
7. [Alibaba Cloud SDK – Common Java SDK errors/NoSuchMethodError](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq).
8. [Alibaba Cloud SDK – Manage V2 Java credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials).
9. [Alibaba Cloud SDK – Java V2 configure endpoint/Region/VPC](https://www.alibabacloud.com/help/en/sdk/developer-reference/endpoint-configuration).
10. [Alibaba Cloud SDK – Java V2 timeout mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/timeout-configuration).
11. [Alibaba Cloud SDK – Java V2 retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries).
12. [Alibaba Cloud SDK – Java V2 exception handling](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling).
13. [Alibaba Cloud SDK – Generic API calls with Java V2](https://www.alibabacloud.com/help/en/sdk/developer-reference/generalized-call-java).
14. [Alibaba Cloud ECS – DescribeInstances API contract and pagination](https://www.alibabacloud.com/help/en/ecs/api-describeinstances).

### B. Maven and Gradle

15. [Apache Maven – Introduction to dependency mechanism, BOM and mediation](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism).
16. [Apache Maven Enforcer – dependencyConvergence](https://maven.apache.org/components/enforcer/enforcer-rules/dependencyConvergence.html).
17. [Apache Maven Enforcer – requireUpperBoundDeps](https://maven.apache.org/components/enforcer/enforcer-rules/requireUpperBoundDeps.html).
18. [Gradle – Dependency locking](https://docs.gradle.org/current/userguide/dependency_locking.html).
19. [Gradle – Platforms and version alignment](https://docs.gradle.org/current/userguide/platforms.html).

### C. Testing and SBOM

20. [WireMock – JUnit 5/Jupiter extension](https://wiremock.org/docs/junit-jupiter/).
21. [CycloneDX Maven plugin – Aggregate SBOM](https://cyclonedx.github.io/cyclonedx-maven-plugin/index.html).

### Summary

Effective dependency management and cloud adapter testing rest on **three core principles**: **SDK/runtime versions must be traceable, pinned, and tested against the real runtime classpath**; **domain code must stay decoupled from generated SDK models** via ports and adapters translating requests, responses, and errors; and **tests must be layered**—credential-free unit tests, real-SDK contract tests against HTTP stubs, and read-only cloud lab integration tests using approved RAM roles. Upgrades demand dependency graph diffs, CI/SBOM/security gates, explicit timeout/retry policies, `RequestId` diagnostics, canaries, and rollbacks **paired with resource reconciliation**. A passing build alone **never proves** an application calls Alibaba Cloud OpenAPI safely.

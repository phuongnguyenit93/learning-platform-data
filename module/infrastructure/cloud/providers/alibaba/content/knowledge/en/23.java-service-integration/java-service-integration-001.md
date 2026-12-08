# Designing Application Interfaces and Adapters for Alibaba Cloud Services

## 1. The problem: Java applications need cloud services, but should not depend on SDKs everywhere

An online store runs **Spring Boot 3/Java 17** on **Alibaba Cloud ACK/ECS**. The API accepts orders, saves records to **ApsaraDB RDS MySQL**, generates CSV reports in **Object Storage Service (OSS)**, and publishes events to other systems via **EventBridge/MNS**. The system also involves **RAM/STS**, **VPC**, **CloudMonitor/SLS**, and dev/staging/prod environments.

An initial solution often has controllers calling SDKs directly:

~~~java
// ANTI-PATTERN: illustrates mixed dependencies, not runnable code.
@PostMapping("/reports")
public Object createReport(@RequestBody ReportRequest request) {
    // 1. Validate user / business rules in the controller.
    // 2. Call JdbcTemplate and update data.
    // 3. Call OSSClient.putObject directly.
    // 4. Call EventBridge client to publish event directly.
    // 5. Catch every Exception and return HTTP 200 or 500 arbitrarily.
    return "done";
}
~~~

When switching the OSS SDK, changing Regions, or deploying a test environment without Alibaba Cloud, **controllers, services, business models, and tests all have to be modified**. If OSS has already uploaded the file but RDS rolls back, the system ends up with an orphan file; if RDS commits but event publishing fails, downstream systems are not notified. When an SDK times out or returns `AccessDenied`, the application cannot distinguish between an invalid request, missing permissions, a transient error, and an undetermined result state.

That is why **application interfaces (ports)** and **adapters** are needed:

- **Port** describes what the application **needs to do** in business language (`storeReport`, `saveMetadata`, `publishOrderCreated`), without mentioning SDK classes.
- **Adapter** implements a port using **OSS Java SDK, RDS/JDBC, EventBridge SDK, HTTP API**, or a fake in tests.
- **Use case/application service** orchestrates business logic through ports, without managing AccessKeys, endpoints, HTTP retries, or `OSSClient`.
- **Configuration/composition root** selects which adapter runs in each environment and provides credentials/clients with the right lifecycle.

This lesson belongs to the **Service Integration in Java** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The goal is to integrate Alibaba Cloud in the right place within a Spring Boot system while protecting data, scalability, testability, observability, and cost. The content uses **Java 17** and **Spring Boot 3** for design examples and cross-references Alibaba Cloud SDKs up to **2026-11-29**. All Regions, buckets, accounts, and resources are hypothetical; do not run delete commands or put secrets into code.

### Learning objectives

1. Distinguish **domain layer, application layer, ports, infrastructure adapters, inbound adapters, and composition root**.
2. Design interfaces with **business vocabulary**, inputs/outputs, invariants, idempotency, and errors at a stable level of abstraction.
3. Separate **Alibaba Cloud OSS Java SDK 2.0** from **Alibaba Cloud OpenAPI Java SDK V2.0** and other service-specific SDKs.
4. Write an OSS Java V2 adapter for small CSV files, handling body/close/capacity and identity.
5. Separate the RDS repository using a JDBC/Spring Data/JPA adapter, placing the transaction boundary in the right place.
6. Design an outbound EventBridge/MNS port and a **transactional outbox** to prevent dual-write inconsistency.
7. Configure Spring dependency injection, client lifecycle, per-Region endpoints, and **RAM role/STS/RRSA**.
8. Standardize **timeouts, retries, error taxonomy, idempotency, security, auditing, and observability** at adapter boundaries.
9. Write fake/contract/failure tests, swapping cloud adapters without modifying use cases.
10. Practice labs, review anti-patterns, design deployments, and estimate FinOps costs.

## 2. What is Ports-and-Adapters (Hexagonal Architecture)?

The name **ports-and-adapters** emphasizes one rule: **the application core only knows the abstractions it owns**, while infrastructure depends on the core. Frameworks/SDKs are replaceable details at the edge of the system.

~~~mermaid
flowchart TB
  HTTP["REST Controller (inbound adapter)"] --> UC["CreateReportUseCase (application)"]
  TIMER["SchedulerX job (inbound adapter)"] --> UC
  UC --> PORT1["ReportStorage port"]
  UC --> PORT2["ReportMetadata port"]
  UC --> PORT3["EventOutbox port"]
  PORT1 -. "implemented by" .-> OSS["AlibabaOssReportStorage adapter"]
  PORT2 -. "implemented by" .-> JDBC["RdsJdbcReportRepository adapter"]
  PORT3 -. "implemented by" .-> OUT["RdsOutboxRepository adapter"]
  OUT --> PUBLISHER["EventBridgePublisher worker"]
  OSS --> ALIOSS["OSS Java SDK V2"]
  JDBC --> RDS["RDS MySQL"]
  PUBLISHER --> EB["EventBridge API"]
~~~

*Dependency direction in source code:* inbound/outbound adapters **import core interfaces**; application code **does not import `com.aliyun.*`**. The dashed arrow from port to adapter in the diagram only represents implementation, **it does not mean the Java interface imports the adapter**.

### 2.1. Clean/Hexagonal architecture does not require excessive modules

It can be organized within **a single Maven module** using separated packages, or across multiple modules when the codebase is large. What matters is not the number of folders, but that:

1. **Application core** defines port interfaces and value objects.
2. **Infrastructure adapter** implements the interfaces and maps SDK models.
3. **Configuration root** creates the implementation beans.
4. **Tests** can replace real adapters with fakes without spinning up the entire cloud.
5. **The dependency rule** is verified via ArchUnit/compilation/review.

Do not create an interface just to wrap an SDK function with no business meaning (for example, `OssClientFacade.callPutObjectRequest`). A good port should express an **application capability**, allowing OSS to be swapped with local/S3-compatible storage when an architectural decision permits, while **not pretending every provider has identical features and consistency guarantees**.

### 2.2. Domain, application, infrastructure: who does what?

| Layer | Allowed to know | Should not know |
| --- | --- | --- |
| **Domain** | Order, ReportId, BusinessDate, states, invariants | Bucket, OSS endpoint, AccessKey, HTTP status |
| **Application/use case** | `ReportStorage`, `ReportRepository`, `Clock`, transaction/outbox contract | `OSSClient`, SDK request/response, `JdbcTemplate` |
| **Outbound adapter** | OSS SDK, RDS driver, EventBridge API, error mapping | Deciding whether a user has permission to create a report |
| **Inbound adapter** | HTTP/Jackson, SchedulerX job, event listener | SQL details or arbitrary SDK retries |
| **Composition root** | Beans, env config, credentials provider, client timeouts | Business transitions/validation |

A domain service may use **domain errors**, but the domain does not need to know whether Alibaba Cloud returned `NoSuchKey`, `InvalidAccessKeyId`, or `Throttling`. Those technical errors belong to the adapter and must be **classified** before crossing the boundary.

## 3. Think from the use case before choosing an SDK

Consider the requirement: **"Generate and publish a daily sales report after data has been reconciled"**.

| Question | Decision before SDK |
| --- | --- |
| Who is allowed to run it? | Finance/admin role, permitted business date |
| What is the input? | `tenantId`, `businessDate`, `reportVersion` or `requestId` |
| Is the data valid? | Date is not past the period, totals/data sources are finalized |
| What is the output? | Opaque `ReportRef` + status + checksum/size |
| Re-invoking the same request? | Do not create duplicate reports or move the current pointer unchecked |
| When upload fails? | Keep state pending/failed, do not publish pointer |
| When DB commits but event publish fails? | Outbox worker retries without losing the event |
| When adapter is timing out? | Do not conclude on your own that "upload did not happen" |
| Audit? | Masked user/tenant ID, report ID, correlation ID, request ID, result |

From there, the ports can be `ReportStorage`, `ReportRepository`, and `Outbox`. **Do not start with `PutObjectRequest` and build your business API around SDK fields.**

### 3.1. Separating commands from queries

| Command/Query | Input | Output | Constraints |
| --- | --- | --- | --- |
| `prepareReport` | Tenant, date, input version | PreparedReport | No publish side effects |
| `storeReport` | Report ID, content | StoredReport | Has retry-safe key |
| `verifyReport` | ReportRef | Verification | Verifies checksum/size/manifest |
| `markPublished` | Report ID + expected version | PublishedReport | Conditional update |
| `appendOutboxEvent` | Event ID + payload | Acknowledgement | Same DB transaction |
| `getReport` | Report ID + caller | ReportDetails | Authorization in app/domain |

## 4. Reference package structure for Spring Boot

~~~text
com.example.retail
  domain/
    ReportId.java
    BusinessDate.java
    ReportStatus.java
    ReportAccessPolicy.java
  application/
    GenerateSalesReportUseCase.java
    port/
      ReportStorage.java
      ReportRepository.java
      Outbox.java
      ClockPort.java
    error/
      InvalidReportRequest.java
      DependencyUnavailable.java
      StorageConflict.java
  adapter/
    in/
      http/ReportController.java
      scheduler/SalesReportSchedulerJob.java
    out/
      oss/AlibabaOssReportStorage.java
      rds/JdbcReportRepository.java
      eventbridge/EventBridgeEventAdapter.java
      local/InMemoryReportStorage.java
  config/
    OssClientConfig.java
    AdapterWiringConfig.java
    ReportConfigurationProperties.java
~~~

The structure above illustrates a **package layout**, not a requirement to create multiple Maven modules in one lesson. In a large codebase, this can be built as `report-domain`, `report-application`, `report-adapters`, `report-boot`; verify that dependencies point inward toward the core. Do not place all interfaces in a vague `common-utils` module that causes business domains to depend on each other.

## 5. Designing ports in application language

A good port has a **short, clear contract that rarely changes when upgrading an SDK**. For small reports:

~~~java
// file: application/port/ReportStorage.java
package com.example.retail.application.port;

import com.example.retail.domain.ReportId;
import java.util.Optional;

public interface ReportStorage {
    StoredReport saveCsv(ReportId id, String csv);
    Optional<String> readCsv(StoredReport reference);
}
~~~

~~~java
// file: application/port/StoredReport.java
package com.example.retail.application.port;

public record StoredReport(String opaqueKey) {
    public StoredReport {
        if (opaqueKey == null || opaqueKey.isBlank()) {
            throw new IllegalArgumentException("Missing report object reference");
        }
    }
}
~~~

~~~java
// file: domain/ReportId.java
package com.example.retail.domain;

import java.util.UUID;

public record ReportId(UUID value) {
    public ReportId {
        if (value == null) throw new IllegalArgumentException("id required");
    }
}
~~~

In this design, `StoredReport` **does not contain `bucket`, `OSSClient`, endpoint, or AccessKey**; `opaqueKey` is a reference that the adapter can resolve within a **fixed configured bucket**. If the system has **multiple buckets/regions**, design the reference to include a verified `storageProfileId + key/version` or repository metadata mapping, rather than passing an arbitrary bucket in HTTP input.

### 5.1. Choosing data types by volume

`String csv` is only suitable for **small files** and interface illustration. For multi-GB reports, avoid holding the entire payload in heap. Change the contract along one of these lines:

- `InputStream` + **contentLength** + `contentType` + checksum; specify **who owns/decides when to close the stream**.
- `Path` or `ReadableByteChannel` for files a worker already generated on temporary disk.
- A Publisher/reactive stream with backpressure if both the SDK and application genuinely support it.
- An `UploadSession`/multipart API if resume, integrity checks, and partial cleanup are required.

Do not force every provider into an `upload(byte[])` API and let a 2 GiB file cause an `OutOfMemoryError`.

### 5.2. Which semantics should a port expose?

| Semantics | Belongs in port? | Reason |
| --- | --- | --- |
| `reportId`, `businessDate`, `contentType` | Yes | Part of the use case |
| Opaque reference/version | Yes, when needed | Used for storing & retrieving |
| Expected checksum/size | Yes, when business requires integrity | Do not assume ETag = MD5 |
| Retention/legal hold | Yes, at the appropriate policy layer | Do not let the storage adapter decide compliance obligations |
| OSS bucket region/endpoint | No, or separate config profile | Infrastructure |
| Raw `PutObjectRequest`/`Response` | No | SDK coupling |
| HTTP 403/429 code | Not a business API contract | Adapter maps to typed failures |
| Timeout/circuit/retry | Usually in adapter/config, with SLO from app | Do not leak implementation |

### 5.3. Guarding against an "over-generalized port"

An interface like `CloudService.invoke(String service, String action, Map<String,Object>)` avoids compile-time coupling, but **loses type safety, invariants, error semantics, and security scope**. Nor do you need 200 interfaces for every SDK method; create ports around **business capabilities** with clear owners.

## 6. Inbound ports and outbound ports

An **inbound port** is a use case that a REST Controller, SchedulerX job, or Kafka/MNS consumer can invoke. An **outbound port** is a dependency the application needs in order to complete the use case.

~~~java
// file: application/GenerateSalesReport.java
package com.example.retail.application;

import com.example.retail.domain.ReportId;
import java.time.LocalDate;

public interface GenerateSalesReport {
    ReportId generate(String tenantId, LocalDate businessDate);
}
~~~

A REST Controller converts HTTP parameters into verified `tenantId` and `businessDate`; a SchedulerX job converts schedule context into the same types. Both call **the same use case** and share input validation/idempotency. Do not implement separate business logic per inbound adapter.

### 6.1. Inbound REST pattern

~~~java
// Controller logic excerpt; imports/config omitted for readability.
@RestController
@RequestMapping("/internal/reports")
final class ReportController {
    private final GenerateSalesReport reports;
    ReportController(GenerateSalesReport reports) { this.reports = reports; }

    @PostMapping
    ResponseEntity<String> create(@RequestParam LocalDate businessDate,
                                  Authentication authentication) {
        String tenantId = verifiedTenant(authentication);
        ReportId id = reports.generate(tenantId, businessDate);
        return ResponseEntity.accepted().body(id.value().toString());
    }
}
~~~

`verifiedTenant(authentication)` is an **application function you must implement yourself**, not a built-in Spring Security API; it must extract the tenant from a **verified JWT/identity**, never trusting a raw client-sent `X-Tenant-Id`. This snippet only illustrates dependency pointing inward toward the use case. `202 Accepted` is only appropriate when the report creation workflow is **asynchronous**; if creation completes synchronously, choose the response code according to the real contract.

## 7. Distinguishing three "SDK V2" offerings in the Alibaba Cloud ecosystem

Version names can be confusing, especially when searching for `OSSClient` examples:

| SDK / framework | Maven/Java namespace | What it is for |
| --- | --- | --- |
| **OSS SDK for Java 2.0** | `com.aliyun:alibabacloud-oss-v2`, `com.aliyun.sdk.service.oss2.OSSClient` | Object Storage Service, OSS-specific APIs |
| **OSS SDK for Java 1.0** | `com.aliyun.oss.OSS`, `OSSClientBuilder` | Legacy OSS line that still has separate docs |
| **Alibaba Cloud SDK V2.0** | Service-specific generated client + `com.aliyun.teaopenapi.models.Config` | RPC/ROA OpenAPI for ECS, EventBridge, SMS, and many services |
| **credentials-java** | `com.aliyun.credentials.Client` | Manages/refreshes credential providers |
| **Spring Cloud Alibaba** | BOM, Nacos, Sentinel, RocketMQ modules | Microservices patterns; does not automatically replace the OSS SDK |

**Rule:** do not mix `com.aliyun.oss.OSSClientBuilder` (OSS v1) with `OSSClient.newBuilder()` (OSS v2), and do not force a `tea-openapi` client to perform all OSS object operations. According to the OSS SDK Java 2.0 docs as of **2026-05-27**, SDK v2 was marked **preview** at that time; verify maturity/version support before production.

### 7.1. SDK selection policy

1. Choose an SDK **supported** for the specific service/use case.
2. Pin a **tested fixed** SDK version, never `LATEST`/dynamic.
3. Verify **Maven coordinates** and imports against the matching version's documentation.
4. Check **JDK/Spring Boot compatibility**, transitive dependencies, and potential `NoSuchMethodError`.
5. Check whether the **CredentialProvider** supports auto refresh, IAM role options, and endpoint behavior.
6. Wrap the SDK in an adapter so upgrades do not alter application contracts.

## 8. Dependencies and configuration for OSS Java V2

The **OSS SDK quick start** documentation updated 2026-10-12 uses `alibabacloud-oss-v2` with an example version `0.5.1`:

~~~xml
<!-- Snippet to add to pom.xml dependencies, not a complete POM. -->
<dependency>
    <groupId>com.aliyun</groupId>
    <artifactId>alibabacloud-oss-v2</artifactId>
    <version>0.5.1</version>
</dependency>
~~~

This is the **version in the October 2026 documentation**, not a claim about future latest versions; pin versions via dependency management and test in CI before upgrading.

### 8.1. Create OSSClient once at the composition root

~~~java
// file: config/OssClientConfiguration.java
package com.example.retail.config;

import com.aliyun.sdk.service.oss2.OSSClient;
import com.aliyun.sdk.service.oss2.credentials.EnvironmentVariableCredentialsProvider;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OssClientConfiguration {
    @Bean(destroyMethod = "close")
    OSSClient reportOssClient(@Value("${retail.oss.region}") String region) {
        return OSSClient.newBuilder()
                .credentialsProvider(new EnvironmentVariableCredentialsProvider())
                .region(region)
                .build();
    }
}
~~~

This is a **local lab configuration example** reading `OSS_ACCESS_KEY_ID` and `OSS_ACCESS_KEY_SECRET` from the environment. **In production**, prefer RAM role/STS/RRSA with a provider that **auto-refreshes** credentials; OSS v2 SDK uses its **own provider** and requires bridging with `credentials-java` for many role-based types. See section 17 before real deployment.

### 8.2. Client lifecycle

- `OSSClient` should be **reused** across requests to avoid repeatedly opening connection pools.
- The Spring bean uses `destroyMethod="close"` on shutdown to prevent socket/thread leaks.
- Do not create a new client **for each object upload** unless the architecture requires identity separation and explicit lifecycle management.
- Keep `region`, endpoint, HTTP timeouts, and retry policies in **configuration**, not inside each use case.
- Only use internal endpoints when the **network/Region supports it**; do not assume VPC routing works across arbitrary Regions.

## 9. OSS adapter: implementing a port with the SDK instead of leaking the SDK into use cases

We implement `ReportStorage` using **OSS Java SDK V2**. When production handles large CSV files, replace the `String` version with streaming/multipart as described in section 5; this section limits payloads to **64 KiB** solely to illustrate the technique and prevent heap explosion.

~~~java
// file: adapter/out/oss/AlibabaOssReportStorage.java
package com.example.retail.adapter.out.oss;

import com.aliyun.sdk.service.oss2.OSSClient;
import com.aliyun.sdk.service.oss2.models.PutObjectRequest;
import com.aliyun.sdk.service.oss2.models.GetObjectRequest;
import com.aliyun.sdk.service.oss2.models.GetObjectResult;
import com.aliyun.sdk.service.oss2.transport.BinaryData;
import com.aliyun.sdk.service.oss2.utils.IOUtils;
import com.example.retail.application.port.ReportStorage;
import com.example.retail.application.port.StoredReport;
import com.example.retail.domain.ReportId;
import java.nio.charset.StandardCharsets;
import java.util.Optional;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Repository;

@Repository
public final class AlibabaOssReportStorage implements ReportStorage {
    private static final int MAX_CSV_BYTES = 64 * 1024;
    private final OSSClient client;
    private final String bucket;

    public AlibabaOssReportStorage(
            OSSClient client,
            @Value("${retail.oss.bucket}") String bucket) {
        this.client = client;
        this.bucket = bucket;
        if (bucket == null || bucket.isBlank()) {
            throw new IllegalArgumentException("bucket must be configured");
        }
    }

    @Override
    public StoredReport saveCsv(ReportId id, String csv) {
        if (id == null || csv == null) throw new IllegalArgumentException();
        if (csv.getBytes(StandardCharsets.UTF_8).length > MAX_CSV_BYTES) {
            throw new IllegalArgumentException("Use streaming adapter for large CSV");
        }
        String key = "reports/" + id.value() + "/sales.csv";
        try {
            client.putObject(PutObjectRequest.newBuilder()
                    .bucket(bucket)
                    .key(key)
                    .body(BinaryData.fromString(csv))
                    .build());
            return new StoredReport(key);
        } catch (Exception cause) {
            throw new ReportStorageAccessException("OSS write failed", cause);
        }
    }

    @Override
    public Optional<String> readCsv(StoredReport reference) {
        String key = reference.opaqueKey();
        if (!key.matches("reports/[0-9a-fA-F-]{36}/sales\\.csv")) {
            throw new IllegalArgumentException("Invalid report reference");
        }
        try (GetObjectResult result = client.getObject(
                GetObjectRequest.newBuilder().bucket(bucket).key(key).build())) {
            byte[] bytes = IOUtils.toByteArray(result.body());
            if (bytes.length > MAX_CSV_BYTES) {
                throw new IllegalArgumentException("CSV exceeds small-object limit");
            }
            return Optional.of(new String(bytes, StandardCharsets.UTF_8));
        } catch (Exception cause) {
            throw new ReportStorageAccessException("OSS read failed", cause);
        }
    }
}
~~~

~~~java
// file: adapter/out/oss/ReportStorageAccessException.java
package com.example.retail.adapter.out.oss;

public final class ReportStorageAccessException extends RuntimeException {
    public ReportStorageAccessException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

**Snippet reliability:** packages, `OSSClient.newBuilder`, `PutObjectRequest`, `BinaryData.fromString`, and `GetObjectResult`/`IOUtils` are based on the **OSS SDK quick start from 2026-10-12**. However, the exception handling and download limits below are a **minimal version for teaching design**, not sufficiently hardened for production.

### 9.1. What needs fixing before production?

1. **Separate error types**: `NoSuchKey` must map to `Optional.empty()` or `ReportNotFound` per contract; `AccessDenied` must never become `empty`.
2. **Bound the stream while reading**, do not call `IOUtils.toByteArray()` and check size afterward if an uncontrolled object might be several GB; use a bounded reader or streaming client.
3. **Validate tenant/authorization** in the application layer before constructing `StoredReport`; do not trust an opaque key from a REST request.
4. `saveCsv` uses a fixed key per `ReportId`; retries **overwrite** and can corrupt the report if the content differs. Consider `If-None-Match`/conditional writes and version IDs if the SDK/bucket policy supports them, or a content-digest key.
5. Distinguish **timeout after commit**: if the upload succeeded on the server but the ACK response was lost, `ReportStorageAccessException` does not prove the object does not exist. Verify via HEAD/Get, checksum/version.
6. For data requiring confidentiality/compliance, check **SSE-KMS/SSE-OSS, versioning/WORM, tags, and retention** per policy; never make the bucket public.
7. Close the client via Spring lifecycle; for `GetObjectResult`, use **try-with-resources** to close the response body.
8. If a **SHA-256 checksum** is needed, compute it over the exact bytes before upload; do not assume OSS ETag defaults to MD5 in all scenarios.

### 9.2. Did the adapter leak technical errors into the port?

In the minimal code, `ReportStorageAccessException` lives in the adapter package yet propagates through the use case. A better production organization places **typed failures** in the application package—such as `StorageTemporarilyUnavailable`, `StoragePermissionDenied`, `ReportNotFound`, `StorageConflict`—and the adapter maps technical exceptions to those types. Do not expose SDK exception classes to the REST controller or domain.

## 10. Designing object keys, tenant boundaries, and idempotent uploads

An object key is not just a path string. It affects **RAM prefix permissions, cost allocation, deletion lifecycle, tenant isolation, and traceability**.

~~~text
Bucket (set by configuration): retail-reports-prod
Key design:
  reports/{tenantOpaqueId}/{businessDate}/{reportVersion}/{digest}.csv

Examples:
  reports/tn_a9d/2026-11-28/v3/sha256_abcdef.csv

Not recommended:
  reports/{userSuppliedPath}       # path injection / unauthorized prefix
  reports/{customerFullName}.csv   # PII leaked through key/logs
  reports/latest.csv               # concurrent overwrites without version guard
~~~

### 10.1. Business ID differs from object key

`ReportId` is a domain identifier; `StoredReport.opaqueKey` is an infrastructure reference mapped by the repository. Do not pass raw bucket/key through public APIs if clients could supply them arbitrarily. When retrieving a report, the use case looks up metadata **scoped to the authenticated tenant**, then calls the storage port. Check policies before issuing a presigned GET URL.

### 10.2. "Idempotent" upload must be clearly defined

| Same key, retry | Safety level |
| --- | --- |
| Identical body and overwrite allowed | Usually creates no new logical data, though versioning can store a new version and incur charges |
| Different body but same key | Dangerous, old report is replaced |
| Bucket has versioning enabled | Can create **noncurrent versions** even for logically equivalent retries |
| Client times out after upload | Outcome unknown; readback required |
| Key includes content digest | Supports content immutability, still requires concurrency/overwrite/WORM checks |
| Conditional upload | Can block overwrites if SDK/OSS API supports it; must be tested |

**Do not** assume `PUT` is exactly-once and free when retried. The port can add `expectedDigest`, `expectedVersion`, or `overwritePolicy` when business semantics require them.

### 10.3. Sensitive data and signed URLs

A presigned URL is typically a **bearer capability** while valid; anyone possessing the URL can access the object under the signed permissions. Only issue it after authorization, keep its lifetime short, avoid logging it to SLS/access logs/analytics, and never put it in public messages. If a user/tenant has access revoked while an issued URL is still valid, consider **short expiry** or another revocation/object policy mechanism.

## 11. Spring configuration and environment-specific adapters

~~~yaml
retail:
  oss:
    region: ${RETAIL_OSS_REGION}
    bucket: ${RETAIL_OSS_BUCKET}
  report:
    max-small-csv-bytes: 65536

spring:
  datasource:
    url: ${RETAIL_RDS_JDBC_URL}
    username: ${RETAIL_RDS_USERNAME}
    password: ${RETAIL_RDS_PASSWORD}
    hikari:
      maximum-pool-size: 12
~~~

The Hikari parameter is only **illustrative**, not a sizing rule for all RDS instances. In production, use a secret manager/DB credential rotation instead of long-lived env passwords; separate **application config**, **secret config**, **feature flags**, and **runtime defaults**.

### 11.1. Selecting adapters by profile

~~~java
// file: config/ReportStorageWiring.java
@Configuration
public class ReportStorageWiring {
    @Bean
    @Profile("local")
    ReportStorage localReportStorage() {
        return new InMemoryReportStorage();
    }

    // For the cloud profile, @Repository AlibabaOssReportStorage is auto-scanned.
    // Exclude @Repository from the local profile or annotate the adapter class
    // with @Profile("cloud") so TWO beans for the same interface are NOT created.
}
~~~

`InMemoryReportStorage` is the fake shown below; the config snippet is a **fragment** needing imports and `@Profile("cloud")` on the real adapter to avoid two candidates. For production, use **explicit `@Bean` + `@ConditionalOnProperty` or `@Profile`** consistently, rather than scattering `if (System.getenv(...) != null)` across use cases.

### 11.2. Endpoint and Region are independent settings

- OSS SDK V2 needs a **Region**; the endpoint can be inferred from Region or declared explicitly.
- Alibaba Cloud generic OpenAPI SDK V2 clients usually need a **service-specific endpoint** and have `Config.setCredential(...)`.
- RDS uses a **JDBC URL/driver/DB user**; do not use OSS credentials to authenticate to the database.
- EventBridge has distinct **data plane PutEvents** and **management plane** endpoints. Do not confuse endpoints/permissions.
- SLS/CloudMonitor/FC each have their own endpoints and permission models.

**Network reachability** is not IAM permission: a client can resolve DNS and still get 403 if missing `oss:PutObject`; having `oss:GetObject` still fails if an ACK Pod is blocked by a NetworkPolicy.

## 12. RDS adapter using JdbcTemplate: data and transactions

Java integration with RDS MySQL primarily uses **JDBC/MySQL driver, Spring Data/JPA/JdbcTemplate**, not an "OSS-style service OpenAPI" for each SQL query. Ports should be defined in business terms:

~~~java
// file: application/port/ReportRepository.java
package com.example.retail.application.port;

import com.example.retail.domain.ReportId;
import java.time.LocalDate;
import java.util.Optional;

public interface ReportRepository {
    Optional<ReportRecord> findById(ReportId id);
    boolean markPublished(ReportId id, String expectedStatus);
    void createPending(ReportRecord record);
}

// file: application/port/ReportRecord.java (separate file)
public record ReportRecord(
    ReportId id,
    String tenantId,
    LocalDate businessDate,
    String status,
    String storageReference
) {}
~~~

**Snippet split into two source files**: `ReportRecord` needs package/imports for `ReportId` and `LocalDate` when implemented. The interface only knows business state and does not expose `ResultSet`, `Connection`, MySQL error SQLState, or RDS hostname.

### 12.1. Minimal JDBC adapter

~~~java
// file: adapter/out/rds/JdbcReportRepository.java
@Repository
public final class JdbcReportRepository implements ReportRepository {
    private final JdbcTemplate jdbc;

    public JdbcReportRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public boolean markPublished(ReportId id, String expectedStatus) {
        int changed = jdbc.update(
            "UPDATE reports SET status = ? WHERE id = ? AND status = ?",
            "PUBLISHED", id.value().toString(), expectedStatus
        );
        return changed == 1;
    }

    // findById/createPending need full implementations with parameterized SQL.
    // Do not leak ResultSet or DataAccessException into the domain.
}
~~~

The snippet above is **intentionally a fragment** focusing on conditional transition; `findById/createPending` are not implemented yet. `JdbcTemplate` throws `DataAccessException` and some operations can time out; in production, map errors to typed application errors and handle `DuplicateKeyException` for business-key idempotency.

### 12.2. Spring transaction boundary

`@Transactional` on an application service uses the **RDS datasource** transaction manager. It **does not** bring OSS, EventBridge, or FC into a single ACID transaction.

~~~text
@Transactional:
  RDS insert/update                  → rolls back within the same datasource.
  OSS putObject                      → does NOT roll back when DB rolls back.
  EventBridge PutEvents              → does NOT roll back when DB rolls back.
~~~

Do not place both `OSSClient.putObject` and `jdbc.update` inside one `@Transactional` and assume they are atomic. A transaction held open across network calls increases lock contention; use a **state machine + outbox / saga + reconciliation** instead.

## 13. EventBridge adapter and transactional outbox

EventBridge accepts events following **CloudEvents 1.0**; published data is sent via the **PutEvents data API**. EventBridge documentation distinguishes **management APIs** (creating buses/rules) from **data APIs** (publishing events). The port should speak in **business events**, without exposing raw API transport:

~~~java
// file: application/port/DomainEventPublisher.java
package com.example.retail.application.port;

public interface DomainEventPublisher {
    PublishOutcome publish(DomainEvent event);
}

public record DomainEvent(
    String eventId, String type, String aggregateId, String payloadJson
) {}

public enum PublishOutcome { ACCEPTED, REJECTED_TRANSIENTLY }
~~~

**Public types must be split into separate files per Java rules**; the snippet illustrates the contract. `payloadJson` is constructed by the application from an approved schema without secrets or unnecessary PII; `eventId` must remain stable across retries.

### 13.1. Why not publish directly inside the transaction?

~~~mermaid
flowchart LR
  REQUEST["Create report"] --> DB["RDS transaction"]
  DB --> LEDGER["Report metadata + outbox row (atomic)"]
  LEDGER --> POLLER["Outbox relay worker"]
  POLLER --> EB["EventBridge PutEvents"]
  EB --> CONSUMER["Downstream consumer idempotent"]
~~~

Suppose the DB commits successfully but EventBridge temporarily returns 503: if the use case calls EventBridge directly and fails, the business row exists without the event. The **Outbox** saves the event intent **in the same RDS transaction**; a worker/relay reads pending rows, sends to EventBridge, and marks them delivered/acknowledged.

### 13.2. Reference outbox schema

~~~sql
CREATE TABLE integration_outbox (
    event_id VARCHAR(128) PRIMARY KEY,
    aggregate_id VARCHAR(128) NOT NULL,
    event_type VARCHAR(128) NOT NULL,
    payload_json JSON NOT NULL,
    state VARCHAR(20) NOT NULL,
    attempt_count INT NOT NULL DEFAULT 0,
    created_at DATETIME(6) NOT NULL,
    next_attempt_at DATETIME(6),
    delivered_at DATETIME(6)
);
~~~

The relay can run via **SchedulerX**, an ACK worker, Function Compute, or an appropriate message pipeline; however, **locking/leases** are needed so two workers do not needlessly publish concurrently. Even with leases, a worker can send successfully and then lose the ACK/DB update, so **consumers must deduplicate by event ID**.

### 13.3. Producer/consumer semantics

| Step | Success | On failure |
| --- | --- | --- |
| Commit domain change + outbox | Data and event intent saved together | RDS rollback |
| Publish EventBridge | Bus accepts event | Bounded retry, do not delete outbox |
| Mark outbox delivered | State synchronized | May duplicate publish on retry |
| Consumer handle event | Idempotent side effect | Dead-letter/retry, dedup |

**Do not claim outbox provides exactly-once delivery.** It reduces the risk of **losing events**, while delivery usually provides **at-least-once semantics** to downstream consumers. When event streaming from RDS binlog/CDC is an option, evaluate that alternative and its corresponding data contract.

### 13.4. EventBridge specifics

EventBridge **SDK for Java** documentation distinguishes `eventbridge20200401` (management API) from `eventbridge-client` (data API), and the **CloudEvents SDK docs (2026-03-11)** describe HTTP binary/structured modes. **Do not assume you can use the management SDK for `PutEvents` if that SDK lacks the proper data operation/transport.** Choose the method matching the actual SDK/version and keep client/signature logic inside `adapter.out.eventbridge`.

## 14. Implementing multi-service use cases without 2PC

A report must be written to OSS and then recorded in RDS, so no single `@Transactional` spans both. There are at least two strategies:

| Strategy | How it works | Trade-offs |
| --- | --- | --- |
| **Upload first, DB metadata after** | Write immutable object, DB marks ready, outbox | If DB fails → orphan object must be cleaned up |
| **DB PENDING first, upload after** | Commit PENDING, upload, mark VERIFIED/PUBLISHED | If upload fails → PENDING cleanup/retry |
| **Transactional outbox** | DB mutation + outbox, relay publishes event | Eventual consistency, dedup |
| **Saga/compensation** | Each system has steps and compensations | Compensation does not equal full rollback |

### 14.1. Recommended state machine

~~~text
NEW → PENDING_STORAGE → STORED → VERIFIED → PUBLISHED
          │               │          │
          └── FAILED ─────┴──────────┘
               │
               └→ RETRY_ELIGIBLE / MANUAL_REVIEW
~~~

The use case writes `PENDING_STORAGE` with a **business idempotency key**, the adapter uploads to an immutable key, verifies size/checksum, and then a transaction transitions to `VERIFIED` and inserts a `ReportPublished` outbox row before publishing the pointer. **Do not publish the link before verification.**

### 14.2. Crashes between steps

| Where crash occurs? | What data remains? | Recovery |
| --- | --- | --- |
| Before RDS PENDING commit | No durable intent | Retry creating pending |
| After PENDING before OSS PUT | Pending record | Retry upload |
| After OSS PUT before response | Object may already exist | HEAD/verify checksum/version |
| After OSS PUT before DB STORED | Potential orphan | Reconcile object key with RDS |
| After DB VERIFIED before outbox | If same transaction, no gap exists | Design inside the same RDS tx |
| After EventBridge accepted before mark delivered | Event sent but outbox still pending | Re-publish with same eventId; consumer dedups |

**Rule:** an adapter may retry transport operations, but the **application state machine** decides which side effects are safe to repeat, compensate, or escalate to manual review.

## 15. Standardizing errors: SDK exceptions are not domain exceptions

An adapter should not simply `catch (Exception) → RuntimeException("Cloud error")`. Stable error categories help the application decide whether to **retry, return 4xx, alert, or trigger manual review**:

| Application error type | Alibaba/RDS examples | Retry? | Action |
| --- | --- | --- | --- |
| `ResourceNotFound` | OSS `NoSuchKey`; query finds no report | No | 404 if resource is in scope |
| `PermissionDenied` | RAM `AccessDenied`, DB privilege denied | No | 403/5xx depending on trust boundary; security alert |
| `InvalidExternalRequest` | Invalid bucket name, malformed SDK API param | No | Fix code/config/input |
| `Throttled` | Cloud OpenAPI 429/throttling code | Conditional | Backoff/jitter, rate-limit |
| `DependencyUnavailable` | 502/503, connection reset, DNS/network failure | Conditional | Bounded retry and alert |
| `DeadlineExceeded` | Read/connect timeout | Conditional | If side effect may have occurred, verify before retry |
| `Conflict` | Conditional overwrite/version mismatch | Not blindly | Refetch/version reconciliation |
| `DataIntegrityFailure` | Checksum mismatch, wrong content | Do not publish | Quarantine/repair |
| `UnknownOutcome` | Timeout after upload/EventBridge publish | Unknown | Readback/ledger/dedup |

### 15.1. Application-level failure example

~~~java
// file: application/error/DependencyUnavailable.java
package com.example.retail.application.error;

public final class DependencyUnavailable extends RuntimeException {
    public DependencyUnavailable(String operation, Throwable cause) {
        super(operation + " temporarily unavailable", cause);
    }
}
~~~

OSS/EventBridge/RDS adapters should map SDK-specific classes/codes to an **actionable taxonomy**. Do not **translate `AccessDenied` into `ResourceNotFound`** when the real issue is missing permissions, except for intentional resource-hiding at the **authorization controller** layer.

### 15.2. Alibaba SDK V2 OpenAPI exceptions

SDK V2 **Exception handling docs (2026-06-04)** distinguish:

- `TeaException`: the service returned a **business error**; read error code, message, request ID/data.
- `TeaUnretryableException`: usually network/retries exhausted; inspect the last request.
- Parameter validation errors occur before the request is sent.

OSS SDK V1 has `OSSException`/`ClientException`; OSS SDK V2 has its own error model, so you must **rely on the matching documentation and class versions**. Do not write `catch (OSSException)` from v1 next to `com.aliyun.sdk.service.oss2.OSSClient` and expect it to compile or behave properly.

### 15.3. Do not leak infrastructure details into API responses

~~~json
{
  "type": "https://api.example.test/problems/dependency-unavailable",
  "title": "Report storage temporarily unavailable",
  "status": 503,
  "correlationId": "req-demo-4f38"
}
~~~

Do not return internal bucket names, AccessKeys, `x-oss-*` security metadata, full stack traces, or DB hostnames to end users. Server logs retain the request ID and redacted technical details for SRE investigation.

## 16. Retry rules: judge by side effects, not HTTP method alone

| Adapter task | Retry safety | Conditions |
| --- | --- | --- |
| OSS GetObject/HeadObject | Usually safe for transient errors | Read-only, bounded attempts |
| OSS PutObject same key/content | Possible | No overwriting with different content, watch versioning/storage costs |
| OSS DeleteObject | Only when business/retention allows | Version ID/marker/WORM/idempotency |
| RDS `UPDATE ... WHERE status='PENDING'` | Possible | Conditional transition, transaction |
| RDS `INSERT` with unique business key | Possible | Conflict means already-processed when payload matches |
| EventBridge PutEvents | Can redeliver/duplicate | Same eventId, downstream dedup |
| FC invoke function creating payment | **Not** blindly | Business idempotency, verify result |
| SDK call missing IAM permissions | No | Fix role/policy |

### 16.1. Multi-layer retry budget

Suppose the Gateway/HTTP client retries **3 times**, the adapter SDK retries **3 times**, and the outbox worker retries **5 times**: a single logical business operation can generate up to **45 network attempts** in a worst-case scenario if uncontrolled. Each layer needs a **request deadline**, max attempts, exponential backoff/jitter, circuit breaker, and concurrency limit. OSS Java V2 parameters such as `retryMaxAttempts`, `connectTimeout`, and `readWriteTimeout` must be chosen according to the **latency budget**, not left to arbitrary unknown defaults.

### 16.2. Do not storm RDS/OSS with simultaneous retries during overload

When 503/429 occurs:

1. Read `Retry-After`/service codes if supported by the API.
2. Cap **max attempts** and **total elapsed time**.
3. Use **jitter** to avoid synchronized retries every 1 second.
4. Stop early once the client deadline has expired.
5. For unknown outcomes, **query state** before replaying a command.
6. Provide dead-letter/manual review when the budget is exhausted.

## 17. Credentials and RAM roles: an adapter dependency, not a business input

2026 RAM/STS documentation recommends **temporary credentials** instead of long-lived root AccessKeys. When a RAM role is assumed, STS issues a **temporary AccessKey ID, AccessKey secret, and security token** for a limited duration; effective permissions are bounded by the role policy and session policy.

~~~mermaid
flowchart LR
  WORKER["Spring Boot ACK/ECS"] --> PROVIDER["Credential provider / auto refresh"]
  PROVIDER --> ROLE["RAM Role / STS / OIDC (RRSA)"]
  ROLE --> SDK["OSS / OpenAPI client"]
  SDK --> OSS["OSS report bucket"]
  SDK --> EB["EventBridge bus"]
~~~

### 17.1. Choosing identity by environment

| Environment | Recommended identity | Notes |
| --- | --- | --- |
| Local developer | SSO/temporary credential, scoped sandbox RAM user when required | Never use root AccessKey, never commit `.env` |
| ECS | **ECS instance RAM role** | Metadata credential provider/auto refresh, protect IMDS |
| ACK | **RRSA / OIDC role per ServiceAccount** | Pod-level least privilege; do not rely on overly broad node role |
| FC | Role/permission integration per FC model | Function-specific scope |
| CI/CD | Short-lived STS/OIDC federation | Never hardcode AccessKeys in pipelines |
| Cross-account | Role ARN + trust policy, scoped session policy | Verify account/Region/resource ARNs |

**OSS V2 note:** Role-based providers are documented as **extended support** when adding `credentials-java` and `CredentialsProviderSupplier`; **do not assume `new EnvironmentVariableCredentialsProvider()` automatically picks up RRSA/ECS roles** unless a suitable source is configured. Conversely, Alibaba **OpenAPI SDK V2** can instantiate `new com.aliyun.credentials.Client()` and attach it to `Config`.

### 17.2. Java SDK V2 generic client with credentials chain

~~~java
// For Alibaba Cloud OpenAPI SDK V2, NOT OSS SDK V2.
com.aliyun.credentials.Client credentials =
        new com.aliyun.credentials.Client();
com.aliyun.teaopenapi.models.Config config =
        new com.aliyun.teaopenapi.models.Config()
                .setCredential(credentials)
                .setEndpoint("ecs.cn-hangzhou.aliyuncs.com");

// Example creating a generated ECS client for the API version:
// com.aliyun.ecs20140526.Client client = new
//     com.aliyun.ecs20140526.Client(config);
~~~

This follows the pattern in the [Alibaba SDK V2 Java documentation](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials). `ecs.cn-hangzhou.aliyuncs.com` is only an **illustrative ECS endpoint**, not for EventBridge/OSS. In real usage, you need `credentials-java`, `tea-openapi`, and the generated service SDK matching the API version. The default chain only works if an appropriate credential source is provisioned.

### 17.3. Bridging role-based credentials to OSS Java V2

Per the **OSS SDK Java 2.0** documentation, the approach is:

~~~java
// Pseudocode based on OSS V2 CredentialsProviderSupplier + credentials-java.
// Credentials/Config variables must be configured for a real ECS/RRSA role.
com.aliyun.credentials.Client credentialClient =
        new com.aliyun.credentials.Client();
com.aliyun.sdk.service.oss2.credentials.CredentialsProvider provider =
        new com.aliyun.sdk.service.oss2.credentials.CredentialsProviderSupplier(() -> {
            try {
                var c = credentialClient.getCredential();
                return new com.aliyun.sdk.service.oss2.credentials.Credentials(
                        c.getAccessKeyId(),
                        c.getAccessKeySecret(),
                        c.getSecurityToken());
            } catch (Exception e) {
                throw new IllegalStateException("Cannot refresh OSS credential", e);
            }
        });
~~~

Read [OSS Java 2.0 credential integration](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-sdk-for-java-2-0/) and [ACK RRSA authorization](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/authorization-overview/) for your **specific client version/Region and role type**. The provider must **refresh STS before expiry**; homegrown static credential caching can cause all requests to return 403 after one hour.

### 17.4. Least privilege and resource scoping

For example, a report writer only needs `oss:PutObject` and `oss:GetObject` on the **reports/prod/** prefix of a chosen bucket; never grant `oss:*` across all buckets. If event publishing is needed, allow only the corresponding event bus/operations. The **RAM trust policy** controls who can assume the role; the **access policy** controls what the role can do; and the **bucket policy** can restrict access further. Test denied cases such as attempting to read another bucket.

### 17.5. Secret rotation and incidents

- Never log AccessKeys, STS tokens, signed URLs, or DB passwords.
- Include correlation IDs and **cloud request IDs**, never log full signed HTTP headers.
- When the credentials chain reports "unable to get credentials", check **role binding, OIDC token, trust policy, and endpoint** first.
- On 403 AccessDenied, do not "fix" it with root keys; inspect **effective policies, resource ARN, action, Region/namespace**, and ActionTrail if needed.
- Separate dev/prod roles so local tests cannot accidentally use a production bucket.

## 18. Endpoints, Regions, DNS, and VPC connectivity for Java adapters

| Adapter | Endpoint/connection | Common mistakes |
| --- | --- | --- |
| OSS Java V2 | `region`, OSS public/internal/CNAME endpoint | Bucket in another Region; using public endpoint when private is needed |
| RDS MySQL | JDBC URL, port 3306 per instance, whitelist/SG | Using public RDS unnecessarily, opening whitelist to the entire Internet |
| EventBridge | PutEvents data endpoint per Region/bus | Confusing management endpoint with data endpoint |
| FC | Function-specific invoke endpoint/version | Invoking wrong alias/version, missing invoke role |
| SLS | Project/Logstore Region endpoint | Logs going to the wrong Region or incurring egress fees |
| Tair/Redis | Private host/port/TLS/auth | Missing VPC route or misconfigured connection pool |
| ACK internal services | K8s Service DNS, mesh/ALB/gateway | Calling unstable Pod IPs directly |

### 18.1. OSS mainland CNAME restriction

According to the OSS Quick Start updated 2026-10-12, effective **2025-03-20**, **new OSS users** accessing data APIs on buckets in **Chinese mainland Regions** face restrictions on using **default public endpoints**, and require a CNAME in announced scenarios. Do not assume default Region endpoints always suffice across all accounts/Regions; verify policies and bind TLS certificates when using HTTPS custom domains.

### 18.2. Network diagram

~~~mermaid
flowchart LR
  POD["ACK Spring Boot Pod, VPC A"] --> SDK["Outbound adapters"]
  SDK --> OSS["OSS same-Region private endpoint"]
  SDK --> DB["RDS MySQL private endpoint"]
  SDK --> EB["EventBridge Region endpoint"]
  SDK --> SLS["SLS log project"]
  POD -. "RRSA/OIDC identity" .-> STS["RAM/STS"]
  SDK -. "Cross VPC" .-> NET["CEN/PrivateLink/peering routes as designed"]
~~~

**Private endpoints do not automatically grant permissions.** Across VPCs or Regions, proper routes/DNS, VPC/SG/NetworkPolicy are needed and inter-region/egress charges may apply. Do not put **exact private IPs** into the application core; use controlled DNS configuration so resources can be replaced easily.

## 19. Testing application services without the cloud: Fake adapters

A major advantage of ports-and-adapters is that **business tests run in memory** without needing a real Account/Bucket/RDS. A fake must honor the contract promised by the production adapter, rather than returning arbitrary dummy values.

~~~java
// file: adapter/out/local/InMemoryReportStorage.java
package com.example.retail.adapter.out.local;

import com.example.retail.application.port.ReportStorage;
import com.example.retail.application.port.StoredReport;
import com.example.retail.domain.ReportId;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

public final class InMemoryReportStorage implements ReportStorage {
    private final Map<String, String> objects = new ConcurrentHashMap<>();

    @Override
    public StoredReport saveCsv(ReportId id, String csv) {
        String key = "reports/" + id.value() + "/sales.csv";
        objects.put(key, csv);
        return new StoredReport(key);
    }

    @Override
    public Optional<String> readCsv(StoredReport reference) {
        return Optional.ofNullable(objects.get(reference.opaqueKey()));
    }
}
~~~

This fake is suitable for **use-case unit tests**, though it does not simulate OSS versioning, 403s, latency, eventual operations, or STS expiry. If the production adapter changes from "overwrite" to "reject existing", **the fake must also update its contract semantics**; do not leave unit tests green while the real adapter behaves differently.

### 19.1. Port contract tests

An abstract contract test or test harness shared by both the **in-memory fake** and the **OSS sandbox adapter**:

| Test | Input | Expectation |
| --- | --- | --- |
| Save/read round-trip | Small UTF-8 CSV | Reads back identical content |
| Distinct Report IDs | Two IDs | Two non-colliding references |
| Save same ID/same content | Same command | Follows approved overwrite policy |
| Save same ID/different content | Two different CSVs | Rejects or versions per contract |
| Read missing reference | Non-existent | Empty/NotFound per contract |
| Read wrong tenant | Different caller tenant | Blocked in use case before touching SDK |
| Oversize content | File above limit | Validation/configuration behaves properly |
| Transient failure | Adapter simulates timeout | Application keeps pending state, retry-safe |

**Do not force sandbox contract tests to run without authorization.** Fake unit tests verify logic and state machines; sandbox tests verify the real SDK/bucket/network, uncovering behavioral discrepancies.

### 19.2. Controlled fault injection

~~~java
// Fake wrapping a delegate and failing once to test recovery paths.
final class FailOnceReportStorage implements ReportStorage {
    private final ReportStorage delegate;
    private boolean first = true;

    FailOnceReportStorage(ReportStorage delegate) {
        this.delegate = delegate;
    }

    @Override
    public StoredReport saveCsv(ReportId id, String csv) {
        if (first) {
            first = false;
            throw new IllegalStateException("simulated transient failure");
        }
        return delegate.saveCsv(id, csv);
    }

    @Override
    public Optional<String> readCsv(StoredReport ref) {
        return delegate.readCsv(ref);
    }
}
~~~

**This is a single-threaded test fake**; for concurrency tests, use `AtomicBoolean` so fault injection does not race. You can also build a **timeout-after-write fake**: the delegate saves successfully and then throws to simulate a lost response. This is an even more important test than "fail before upload" because the business side effect has already occurred.

## 20. JUnit 5 unit test example for a fake port

~~~java
// Package/imports corresponding to the source files in sections 5 and 19.
import static org.junit.jupiter.api.Assertions.*;
import java.util.UUID;
import org.junit.jupiter.api.Test;

final class InMemoryReportStorageTest {
    @Test
    void savesAndReadsUtf8Csv() {
        ReportStorage store = new InMemoryReportStorage();
        ReportId id = new ReportId(UUID.randomUUID());
        String csv = "orderId,total\nA-1,120000\n";

        StoredReport ref = store.saveCsv(id, csv);

        assertEquals(csv, store.readCsv(ref).orElseThrow());
    }

    @Test
    void keepsIndependentReportIds() {
        ReportStorage store = new InMemoryReportStorage();
        StoredReport a = store.saveCsv(
            new ReportId(UUID.randomUUID()), "a");
        StoredReport b = store.saveCsv(
            new ReportId(UUID.randomUUID()), "b");

        assertNotEquals(a.opaqueKey(), b.opaqueKey());
        assertEquals("a", store.readCsv(a).orElseThrow());
        assertEquals("b", store.readCsv(b).orElseThrow());
    }
}
~~~

These are two **illustrative unit tests** requiring the JUnit Jupiter dependency and application package imports. They make no cloud calls, need no credentials, and create no buckets. Do not test real OSS behavior by mocking every SDK exception and assuming runtime credentials/endpoints are verified.

## 21. Contract tests for real adapters: when is a sandbox needed?

An **adapter contract test** verifies what fakes cannot reliably simulate:

1. The SDK version has the exact classes/methods/serialization.
2. The credentials chain/STS token auto-refresh works over long lifecycles.
3. Region/endpoint/DNS/VPC/SG settings are accurate.
4. Request signing, timeouts, and HTTP connection reuse behave properly.
5. Bucket ACL/policy/prefix permissions and denied cases work as intended.
6. `PutObject`/`GetObject`/`NoSuchKey` behavior and optional versioning.
7. Character encoding, MIME type, checksum, and content length.
8. Concurrent writes and conditional overwrite semantics.
9. Client close and leaked response streams.
10. Log redaction, request IDs, and estimated billing.

### 21.1. Separating test environments

| Test type | Real cloud? | When to run |
| --- | --- | --- |
| Domain/use-case unit | No | Every commit |
| Fake adapter contract | No | Every commit |
| SDK adapter unit mock | No | Every commit; avoid overly detailed mocks |
| OSS/RDS sandbox integration | Yes | PR/nightly, only when authorized |
| Multi-service failure test | Yes/controlled sandbox | Pre-release, with quota/budget |
| Production smoke | Yes, read-only/minimal | After change approval |
| Production destructive test | Not by default | Only under special approved procedure |

### 21.2. At which layer should you test?

**Business invariants** like "do not create reports for another tenant" belong in use-case/domain tests; **SDK request signing, timeouts, and correct endpoints** belong in adapter integration tests; **WAF/ALB/API Gateway routing** belongs in end-to-end tests. Do not cram everything into `@SpringBootTest`, turning the unit suite into a 10-minute run requiring AccessKeys on developer laptops.

## 22. Java/SDK dependency governance and binary compatibility

Alibaba Cloud SDKs bring many modules and transitive dependencies: `credentials-java`, `tea-openapi`, `tea`, Jackson, HTTP transport, OSS V2, and service-specific generated clients. If BOM/Maven conflict resolution picks the wrong version, it can cause:

- `NoSuchMethodError` / `NoSuchFieldError` at runtime.
- `ClassNotFoundException` from a missing module.
- Altered `TeaException` mapping or different generated `models` signatures.
- Credential provider failing to read roles/OIDC as expected.
- Conflicting logging bridges and SLF4J bindings.

### 22.1. Dependency rules

~~~xml
<!-- Illustrates only part of pom.xml; versions must be pinned in the project. -->
<dependencyManagement>
    <dependencies>
        <!-- Manage SDK versions and transitive libs via an organization-tested
             BOM/version catalog. -->
    </dependencies>
</dependencyManagement>
~~~

**Do not assume a single Alibaba SDK BOM covers every service/product.** Check Maven Central, dependency trees, and generated SDK requirements before locking versions; in Gradle use `dependencyInsight`, though this lesson does not require running builds/tests in the workspace.

### 22.2. Upgrade procedure

1. Identify the **SDK family**: OSS Java V1/V2 or OpenAPI Java SDK V2.
2. Record old/new versions, Java runtime, and Spring Boot compatibility.
3. Scan the dependency tree, CVEs/licenses, and binary conflicts.
4. Run unit/contract tests with fakes.
5. Run sandbox adapter tests (STS expiry, NoSuchKey, slow response, rate limit).
6. Canary a single worker/backend with a release/rollback plan.
7. Monitor 403s, 5xx, p95/p99 latency, retries, connection pools, and costs.
8. Do not remove the old adapter while clients/workflows still use that code path.

**Owning the adapter** allows swapping SDK implementations without changing use-case signatures. However, if provider semantics change (such as versioning, consistency, event ordering), the application contract must be updated intentionally rather than hidden unsafely.

## 23. Controlling timeouts, connection pools, and resource lifecycles

| Layer | Timeout/budget | Owner |
| --- | --- | --- |
| Client/API Gateway | Total HTTP request deadline | API owner |
| Application use case | Business deadline/cancellation | Application service |
| OSS adapter | Connect/readWrite timeout, retry max, stream close | OSS adapter |
| RDS adapter | JDBC connection pool wait, query timeout, transaction timeout | Repository/platform |
| EventBridge adapter | Connect/read timeout, publisher retry | Event adapter |
| Outbox relay | Job lease/attempt budget/nextAttemptAt | Worker scheduler |

### 23.1. Avoiding "unbounded nested timeouts"

~~~text
REST client total deadline: 5 s (hypothetical)
  → use case deadline:      4.5 s
     → OSS connect:         1.0 s
     → OSS read/write:      2.0 s
     → RDS transaction:     0.5 s
     → reserve for overhead and recovery decision.
~~~

This illustrates **budgeting** only; it does not imply operations must run sequentially or finish in 4.5s. If generating a report takes 3 minutes, provide an async API returning `202 Accepted + jobId` with a worker persisting state and status queries, rather than holding an HTTP connection open for 3 minutes.

### 23.2. Connection pools vs cloud quotas

- HikariCP 12 connections per Pod × 8 Pods ≈ 96 connections **not counting** migrations/admin/backups/other microservices.
- OSS SDK HTTP pools/threads must be reused and closed; connection counts must not exceed outbound NAT/VPC quotas.
- EventBridge API rate limits and retry storms can multiply throughput.
- With WebFlux/reactive stacks, never block the Netty event loop with synchronous SDK calls; use bounded schedulers/threads or supported async SDKs.

### 23.3. Recording API latency from the caller's side

Measure **queue wait, connect time, SDK retries, transfer duration, and end-to-end duration**. A 5s operation may have retried 3 times; logging only the final attempt hides overload signals. Never log full payloads to "debug performance".

## 24. Observability across adapters

A report creation request flowing through REST → application → OSS → RDS → EventBridge needs **correlation**:

~~~mermaid
flowchart LR
  REQUEST["HTTP correlationId / traceId"] --> APP["Application use case span"]
  APP --> OSS["OSS adapter: putObject span"]
  APP --> RDS["RDS adapter: metadata span"]
  RDS --> OUT["Outbox record carries eventId/correlationId"]
  OUT --> EB["EventBridge publisher span"]
  EB --> WORKER["Consumer span keyed by eventId"]
~~~

### 24.1. Minimal log record

~~~json
{
  "operation": "generate-sales-report",
  "tenantRef": "tn_demo_masked",
  "reportRef": "report-demo-93",
  "correlationId": "req-91d2",
  "adapter": "oss-v2",
  "targetRegion": "ap-southeast-1",
  "attempts": 2,
  "durationMs": 862,
  "result": "STORED",
  "requestId": "cloud-request-id-example"
}
~~~

This is **sample JSON**, not field names guaranteed by Alibaba SDKs. For `requestId`, extract the **actual request ID from the SDK response/exception** per the product API when available; never fabricate a request ID and claim it came from the provider.

### 24.2. Essential metrics

| Metric | Why |
| --- | --- |
| `adapter_requests_total{operation,result}` | Success/failure rate |
| `adapter_latency_seconds{operation}` p95/p99 | SLO and retry impact |
| `cloud_throttled_total` | Quota exhaustion |
| `credential_refresh_failure_total` | STS/RRSA outage/rotation |
| `outbox_pending_age_seconds` | Event delivery delay |
| `reports_pending_storage` | Orphan/failed uploads |
| `report_verify_mismatch_total` | Data integrity |
| `sdk_connection_pool_pending` | Saturation/network |
| `storage_bytes_written` | OSS billing/FinOps |

**Avoid cardinality explosions**: never put `orderId`, object key, request ID, or raw tenant ID into **metric labels**. Log/trace contexts have separate policies and redaction/retention rules.

### 24.3. SLS/ARMS and ActionTrail

- **Simple Log Service (SLS):** structured application/SDK logs with data retention, PII masking, and credential masking.
- **Application Real-Time Monitoring Service (ARMS):** JVM traces/metrics, RDS/HTTP spans per instrumentation.
- **ActionTrail:** audits **control-plane actions** such as IAM policy or OSS bucket config changes per product coverage; **do not assume ActionTrail automatically logs every per-object data PUT/GET** unless data event support is enabled.
- **CloudMonitor:** service metrics/alerts for OSS/RDS/FC; correlate with application metrics.

### 24.4. Alerts and runbooks

Alert on **symptoms and business impact**: sudden `AccessDenied` after role rotation, OSS 5xx errors, RDS pool exhaustion, outbox pending age exceeding SLA, report checksum mismatches, STS refresh failures. Include owner/Region/correlationId and a concrete runbook, avoiding alert spam on every successful PUT.

## 25. Security-by-design: trust boundaries of ports and adapters

A port does not replace authorization checks. To store a report for tenant A, the application layer must verify the caller has permission for tenant A **before** calling the adapter, while the SDK identity must hold **least privilege** scoped to the assigned bucket/prefix.

~~~mermaid
flowchart TB
  USER["Authenticated user/worker"] --> AUTH["Application authorization"]
  AUTH --> UC["Use case business validation"]
  UC --> PORT["ReportStorage port"]
  PORT --> SDK["OSS adapter + RAM role"]
  SDK --> OSS["Private bucket / prefix policy"]
~~~

### 25.1. Three independent permission layers

| Layer | Decides | Does not replace |
| --- | --- | --- |
| HTTP/JWT/Spring Security | Caller has a valid identity/role | Tenant/resource ownership |
| Application/domain ACL | Caller can view/create a specific report | RAM access to OSS |
| RAM/OSS policy | Workload can only access permitted bucket/prefix | Business tenant policy |

If a RAM role grants `oss:*` on all buckets, a bug in `tenantId` can allow cross-tenant reads. If you rely solely on an IAM prefix while allowing users to supply `tenantRef` freely in the API, users can still abuse prefixes accessible to the application's role. Both **business ACLs** and **cloud resource policies** are required.

### 25.2. Input validation and key/path injection

- Never accept an object key/path directly from a public API and concatenate it into a bucket path.
- Restrict content type, size, file extension, and charset without trusting client headers blindly.
- Never use `..`, slashes, or `${...}` from user input to build dynamic keys without an allowlist.
- Use opaque UUID/storage IDs mapped in RDS; avoid PII in object keys.
- When issuing signed GET URLs, **do not log the query string** and issue only after authorization.
- When exporting CSV/Excel, guard against **CSV formula injection** (`=`, `+`, `-`, `@`) when user-supplied data may be opened in spreadsheets.

### 25.3. Encrypt-at-rest and data lifecycle

OSS supports encryption/storage classes/lifecycle/versioning, and RDS supports encryption/backups/PITR by configuration. **Adapters must not disable encryption**, write public objects, or shorten retention just to make a test pass. Data classification, **Region residency**, legal hold, and deletion policies belong to governance. A `deleteReport` port should distinguish **business deletion** from **physical purging of all versions/backups**.

### 25.4. Endpoint SSRF

Never pass an arbitrary endpoint provided by an HTTP client into `OSSClient.newBuilder().endpoint(...)` or generic OpenAPI `Config.setEndpoint(...)`. URLs/endpoints must be allowlisted via deployment configuration. If an adapter accepts dynamic URLs, attackers can trigger **SSRF** against IMDS/ECS metadata or internal services; protect network egress and DNS, not just regexes on request bodies.

## 26. Migrating adapters without breaking application contracts

Suppose an organization currently uses OSS Java SDK V1 in `LegacyOssReportStorage` and wants to replace it with V2:

| Component | Needs changes? | Why |
| --- | --- | --- |
| `GenerateSalesReport` | No, if business semantics hold | Only sees `ReportStorage` |
| `ReportStorage` port | No, unless capabilities change | Port is stable |
| Domain `ReportId` | No | SDK-unaware |
| REST Controller | No | Inbound has no SDK dependency |
| `LegacyOssReportStorage` | Replace/keep as fallback | SDK V1 |
| `AlibabaOssReportStorage` | New | SDK V2 |
| Spring configuration | Yes | Credentials/client/beans |
| Adapter contract tests | Re-run | Request signing, endpoint, versioning/errors |
| Operational runbook | Update | Metrics/exception classes/rollback |

### 26.1. Strangler/dual-read strategy

1. Build the V2 adapter alongside V1, **without enabling concurrent writes to the same key** unintentionally.
2. Run port contract tests against fake + V1 + V2 sandbox, comparing round-trips, latency, and error mapping.
3. Deploy V2 for reads first or canary writes on a dedicated **sandbox prefix** with monitoring.
4. Test **STS refresh**, `AccessDenied`, NoSuchKey, timeout-after-write, and checksum/versioning.
5. Shift write traffic once the backend/SDK meets SLOs; roll back via configuration.
6. Do not delete object data written by V2 when rolling back application code; data has its own lifecycle.

### 26.2. Capability-based interfaces

If the OSS adapter supports **presigned URLs** while the local adapter does not, do not force every `ReportStorage` to carry 30 methods. Split `ReportStorage`, `ReportDownloadLinkIssuer`, and `ReportRetentionManager` by use case and requirement; each capability carries its own contract and permissions. This avoids violating the **Interface Segregation Principle** by forcing adapters to throw `UnsupportedOperationException` for half their methods.

### 26.3. Avoid illusory "cloud agnosticism"

A domain requiring **OSS WORM/immutability** cannot simply swap to local/S3 storage and preserve identical semantics. Adapter abstractions **control coupling**; they do not guarantee absolute vendor independence. Document required capabilities and tests before switching providers.

## 27. When should multiple cloud APIs be combined in one adapter?

| Design | Appropriate for | Risk |
| --- | --- | --- |
| One OSS `ReportStorage` adapter | Report storage capability | Clear contract, easy to test |
| One EventBridge `MessagePublisher` adapter | Event publishing | Separate retry semantics |
| One RDS `CustomerRepository` adapter | Domain data queries | Transaction control |
| One `AlibabaCloudService` adapter for all APIs | Only when building a purely technical SDK platform library | Coupling and loss of business semantics |
| One `ReportWorkflowAdapter` calling OSS+RDS+EventBridge | Possible in a special **anti-corruption layer** | Obscures transaction boundaries and retries |

The application should orchestrate via **use cases**, while each adapter keeps a narrow responsibility. For a very complex vendor API, an anti-corruption adapter can combine multiple SDK calls **provided it exposes a business contract** and explicitly declares transactional semantics.

## 28. FinOps: good interfaces help measure and reduce cloud costs

The cost of a "Generate report" use case is not just OSS storage:

~~~text
Total report cost =
    OSS PUT/GET + storage class + versions + retrieval/egress
  + RDS queries/transactions/backup/IO
  + EventBridge API/events/rules/delivery
  + ACK/ECS/FC compute and memory
  + SLS/ARMS ingest/traces/storage
  + retries/duplicate messages/orphan objects
  + data transfer across Regions/VPC and VAT/tax if applicable.
~~~

### 28.1. Workload calculation example

Assume 40,000 small reports are generated per day (each **250 KiB**), with 2 reads on average:

\[
\text{Data uploaded/day} =
40{,}000 \times 250\ \text{KiB} \approx 9.54\ \text{GiB}.
\]

If each report has 2 GETs, that is roughly **80,000 GETs/day**; if just 1% of requests unexpectedly retry PUT, that adds roughly **400 PUT requests/day**, and if the bucket has versioning enabled, it can generate additional noncurrent versions. **These are volume estimates, not a bill**: charges depend on Region, storage class, billing method, transfer path, and applicable minimum storage durations.

### 28.2. Adapter metrics help calculate cost per outcome

Define:

\[
\text{cost per verified report}
=\frac{\text{cloud cost attributed to report workflow}}
{\text{number of reports verified and published}}.
\]

Do not count only `PUT success`, because a report may fail validation and become an orphan. Attributing cost by business outcome exposes retry storms, oversized uploads, duplicate events, and cache misses.

### 28.3. Optimization levers

- Use sensible file/part sizes; avoid creating 1 object per row.
- Use **batch/keyset pagination** on RDS; avoid full table scans per request.
- Minimize cross-Region traffic; choose internal endpoints when valid.
- Clean up **orphan uploads** using jobs with dry-run/approval; never delete broad prefixes.
- Use event-driven triggers only when events occur; avoid polling EventBridge continuously.
- Tune retry budgets and streaming memory to reduce ECS/ACK replicas.
- Enable log sampling while preserving essential error/audit signals.

### 28.4. Optimizations that can break business requirements

Moving OSS to Deep Cold solely for lower per-GB pricing can violate retrieval RTO; shortening SLS retention destroys audit trails; disabling versioning/WORM against policy can violate compliance. FinOps must **measure total cost while preserving business and security constraints**.

## 29. Architecture checklist before merging a PR

### 29.1. Contracts and dependencies

- [ ] Ports are owned by application/domain and named after **business capabilities**.
- [ ] Core does not import `com.aliyun.*`, `com.mysql.*`, `JdbcTemplate`, or HTTP transport.
- [ ] Use case performs validation and tenant/actor authorization.
- [ ] Port specifies success/not-found/conflict/unknown outcomes clearly.
- [ ] SDK exceptions are mapped consistently to application errors.
- [ ] Not wrapping an entire 200-method SDK behind one generic interface.
- [ ] Idempotency keys and expected overwrite/version semantics are explicitly defined.

### 29.2. SDKs, credentials, and networking

- [ ] OSS Java SDK V2 is distinguished from OpenAPI SDK V2; dependencies are appropriate.
- [ ] SDK versions are pinned in dependency management and checked for transitive collisions.
- [ ] Client reuse/close, timeout/retry configs, and safe SDK metadata logging are in place.
- [ ] ECS/ACK uses RAM role/STS/RRSA with credential refresh and least privilege.
- [ ] No root AccessKey/STS token/HMAC secret in committed code/logs/configs.
- [ ] Region/endpoint/VPC/SG/NetworkPolicy and CNAME/HTTPS (where needed) are verified.
- [ ] OSS bucket is private with prefix scope, server-side encryption, and retention per policy.
- [ ] RDS DB account has least-privilege table/query grants and properly sized connection pools.

### 29.3. Data consistency

- [ ] `@Transactional` covers only the RDS datasource; no false rollback assumptions for OSS/EB.
- [ ] Multi-resource workflows have a state machine, orphan cleanup, and reconciliation.
- [ ] Outbox rows are written in the same transaction as domain changes.
- [ ] Publishers/consumers handle duplicate events via event ID.
- [ ] Timeouts after side effects perform readback rather than blind infinite replays.
- [ ] Report checksum/size/content version are verified before publishing.

### 29.4. Testing, monitoring, and operations

- [ ] Unit tests use fake ports, covering fail-before-write and fail-after-write.
- [ ] Sandbox adapter contract tests cover SDK + STS + endpoint + permissions.
- [ ] Integration tests cover controller/job through application + adapters.
- [ ] Metrics track latencies/errors/throttling/credential refresh/outbox lag.
- [ ] Logs/traces carry correlation IDs, mask PII/AccessKeys, and use appropriate SLS retention.
- [ ] Runbooks exist for AccessDenied/NoSuchKey, timeouts, 429, NoSuchMethodError, and DB pool exhaustion.
- [ ] Cost allocation/budgets and sandbox cleanup plans are defined.
- [ ] Production changes have owners, approvals, and rollbacks without granting account-wide admin.

## 30. Lab 1: Draw a dependency diagram and write ports without the cloud

**Goal:** Refactor an "all-in-one" Java controller into **application ports, use case, and outbound adapters**. This lab needs only an IDE or paper, with no Alibaba Cloud login.

### 30.1. Problem statement

The application receives a request to export an order report for `reportDate=2026-11-28`, fetches data from RDS, writes a CSV to OSS, and emits a `ReportReady` event once the report is valid. Requirements:

- Only the account/tenant owner can export their own report.
- Repeating the same `idempotencyKey` must not create two logical reports.
- Do not publish an event if the upload fails or the checksum mismatches.
- The API returns `202 + reportId`, and clients poll `GET /reports/{id}` to track status.
- The core must not import any classes from Alibaba SDKs or Spring JDBC.

### 30.2. Exercises

1. Draw a **ports-and-adapters diagram** with `GenerateReportUseCase`, `ReportRepository`, `ReportStorage`, and `Outbox`.
2. Define `ReportId`, `BusinessDate`, `ReportStatus`, and an exception taxonomy.
3. Create 4 source interfaces/records; never put `OSSClient` in any signature.
4. Write a fake `InMemoryReportStorage` and a map-backed fake repository.
5. Write a unit test verifying "same businessDate and idempotencyKey" returns the same logical report.
6. Write a test verifying "caller from tenant A requesting tenant B's report" is blocked **before any adapter is called**.
7. Add `getReportStatus` and an opaque `ReportRef`.
8. Review: when replacing OSS with a local adapter, **does the use case have to change**?

### 30.3. Expected outcomes

| Artifact | Pass condition |
| --- | --- |
| Diagram | Dependency arrows point from adapters into the core |
| Ports | Business vocabulary, typed data/error semantics |
| Unit tests | No AWS/Alibaba/local credentials required |
| Authorization | Never relies on caller-supplied tenant ID |
| Idempotency | Retrying the same request creates no new logical report |
| Event publishing | Outbox intent created only after valid data state |

## 31. Lab 2: OSS Java SDK V2 sandbox adapter

**Goal:** Run the adapter against a **dedicated private sandbox bucket**, only when the account has approved budget and permissions. Never use a production bucket or enable public-read.

### 31.1. Preparation

1. Create/obtain a **sandbox bucket** in a Region supporting SDK V2 and an IAM policy scoped to prefix `reports/lab/`.
2. Provision **RAM role/STS/RRSA** per lab infrastructure; if using environment credentials for experimentation, use a least-privileged sandbox RAM user.
3. Pin the `alibabacloud-oss-v2` dependency to a tested version.
4. Create `OSSClient` once with the right Region and provider, using HTTPS by default.
5. For mainland Regions/new OSS users, check **CNAME/endpoint policies**; prefer a Region with straightforward, compliant lab conditions.
6. Put the bucket name in configuration, not in the domain model.

### 31.2. Experiment

~~~java
// Fragment of a test authorized on a sandbox bucket.
ReportId reportId = new ReportId(java.util.UUID.randomUUID());
StoredReport ref = storage.saveCsv(
    reportId, "orderId,totalMinorUnits\nlab-1,100000\n");
String csv = storage.readCsv(ref).orElseThrow();
if (!csv.contains("lab-1")) {
    throw new IllegalStateException("Unexpected CSV payload");
}
~~~

With `AlibabaOssReportStorage` from section 9, keys are created under `reports/{uuid}/sales.csv`; to test an IAM prefix like `reports/lab/`, **adjust the key strategy in adapter config/tests** rather than granting `oss:*` just to make the test pass. Never allow the domain/client to pass an arbitrary prefix to bypass policy.

### 31.3. Negative tests

| Test | Expectation |
| --- | --- |
| Wrong OSS credentials | Adapter reports auth/permission failure |
| GET-only role tries PUT | Denied; never auto-escalates |
| Bucket in wrong Region | Endpoint error/signed request failure requiring investigation |
| Get non-existent key | Mapped to NotFound, distinct from AccessDenied |
| 70 KiB file | Small CSV adapter rejects; requires streaming adapter |
| Timeout after PUT | Do not assume object does not exist; HEAD/verify |
| Repeated PUT same key | Verify overwrite/versioning behavior |
| SDK closed too early | Test catches resource lifecycle bug |

### 31.4. Safe cleanup

When the lab finishes, clean up **only the confirmed sandbox prefix**, checking versioning/WORM and object inventory before deleting. Never delete shared buckets or another team's prefix. Record PUT/GET counts, storage bytes, and estimated charges. If WORM/legal hold is active, do not attempt to bypass it.

## 32. Lab 3: RDS/JDBC adapter and outbox without double publishing

**Goal:** Understand RDS transaction boundaries and dual-write failures. The lab can use an authorized local/isolated MySQL sandbox; **never create/drop production tables**.

### 32.1. Logical schema

~~~sql
CREATE TABLE reports_lab (
  id VARCHAR(36) PRIMARY KEY,
  tenant_ref VARCHAR(64) NOT NULL,
  business_date DATE NOT NULL,
  status VARCHAR(32) NOT NULL,
  object_key VARCHAR(512),
  UNIQUE KEY uq_tenant_day (tenant_ref, business_date)
);

CREATE TABLE outbox_lab (
  event_id VARCHAR(128) PRIMARY KEY,
  report_id VARCHAR(36) NOT NULL,
  payload_json JSON NOT NULL,
  state VARCHAR(20) NOT NULL,
  created_at DATETIME(6) NOT NULL
);
~~~

This schema is purely **illustrative for the lab**: if a tenant is allowed to generate **multiple report versions per day**, the unique key must include version/input hash rather than using `uq_tenant_day` system-wide.

### 32.2. Transaction exercises

1. Create a report in `PENDING_STORAGE` state with a unique business key.
2. Fake OSS upload succeeds; the application verifies the checksum and updates the report to `VERIFIED`.
3. Within the **same RDS transaction**, execute a conditional `UPDATE` and `INSERT outbox(eventId)`.
4. Simulate a DB rollback: both the report state update and the outbox insert must roll back.
5. Simulate the relay calling EventBridge, receiving 503, and retrying with the **same eventId**.
6. Simulate EventBridge accepting the event while the relay crashes before marking delivered, then resending after restart; the consumer **deduplicates**.
7. Query the data and prove no duplicate logical reports/events exist for the business key.
8. Compare with calling EventBridge directly inside `@Transactional`, identifying the race window.

### 32.3. Expected outcomes

| Failure point | RDS state | Event state | Next action |
| --- | --- | --- | --- |
| Before report commit | No durable report | No event | Retry request |
| After report pending | Pending | No publish | Retry upload |
| After OSS PUT before DB update | Pending + object possibly present | No publish | Verify/reconcile object |
| After DB report verified+outbox commit | Verified | Outbox pending | Relay publish |
| EventBridge 503 | Verified | Outbox pending/retry | Backoff |
| EventBridge accepted, DB mark failed | Verified | May be duplicated on replay | Consumer event ID dedup |

## 33. Lab 4: Fault injection and typed error mapping

**Goal:** Verify **failed-before-effect** and **failed-after-effect** states, ensuring faulty reports are never published.

### 33.1. Fault cases

| Case | Fake adapter simulation | What the app must do |
| --- | --- | --- |
| F1 | Throw before saving to OSS | Keep PENDING/FAILED, do not publish |
| F2 | Save to OSS succeeds, then timeout | Readback/verify before retry |
| F3 | OSS `NoSuchKey` | Scoped NotFound |
| F4 | OSS `AccessDenied` | Permission error + alert |
| F5 | RDS `DuplicateKeyException` | Return prior result if idempotency key/payload match |
| F6 | RDS deadlock | Bounded transaction retry, no duplicate event |
| F7 | EventBridge 429 | Backoff/jitter, outbox pending |
| F8 | EventBridge accepted then ACK lost | Retry same event ID, downstream dedup |
| F9 | Checksum mismatch | Reject PUBLISHED, mark manual review |
| F10 | STS token expired | Provider refresh/alert, never use root key |
| F11 | SDK client closed before call | Config bug, no infinite retry |
| F12 | Network DNS resolution failure | Check endpoint/VPC, bounded policy |

### 33.2. Independent testing

1. Run F1/F2/F5/F8 via fakes without needing an Alibaba account.
2. Verify request handlers return proper status/correlationId without raw secrets/stack traces.
3. Verify report state transitions **only when preconditions hold** and test concurrent requests.
4. Count how many times adapter methods are invoked; prevent retry storms of hundreds of attempts.
5. Record expected `Status`, `Retryable`, and `BusinessEffectKnown/Unknown`.
6. When running sandbox fault tests, use a dedicated dummy bucket/prefix with approval, and never intentionally cause a service-wide outage.

### 33.3. Key criterion

A test asserting "SDK exception was caught" is **not enough**. You must prove that **a failure after commit still does not cause a second logical side effect** and that the state machine recovers after a crash.

## 34. Lab 5: Migrating OSS SDK V1 to V2

**Goal:** Ensure swapping the SDK affects only the adapter and config, leaving `GenerateSalesReport` untouched.

### 34.1. Checklist

1. Create the `ReportStorage` contract as in section 5; keep it stable.
2. Implement the V1 adapter using `com.aliyun.oss.OSS/OSSClientBuilder`.
3. Implement the V2 adapter using `com.aliyun.sdk.service.oss2.OSSClient`.
4. Wire explicit profiles/beans so only one implementation is active at a time.
5. Run the exact same unit/contract test suite against both.
6. Compare responses/statuses/`NoSuchKey`/`AccessDenied`/stream closing/request signing.
7. Verify the V2 credential bridge under RRSA/ECS roles, especially refresh after STS expiry.
8. Run a canary on a sandbox prefix and compare checksum/latency/cost.
9. Prepare a config rollback plan that neither loses metadata nor overwrites data.

### 34.2. Architecture check questions

| Scenario | Changes application core? |
| --- | --- |
| Replacing `OSSClientBuilder` with `OSSClient.newBuilder()` | **No** |
| Switching to RRSA credentials provider | No, only composition root/adapter |
| Changing bucket/Region on deploy | Usually no, only config/data residency review |
| Changing port error taxonomy | Yes, if contract semantics change |
| Switching from String CSV to multipart streaming | May require updating the port **because the capability changed** |
| Data requires 7-year WORM/legal hold | Policy/port capability must be modeled explicitly, not hidden |

## 35. Lab 6: Complete report system design with Spring Boot on ACK

**Goal:** Produce a reviewable, testable architecture before provisioning real cloud resources.

### 35.1. Assumed system

- Spring Boot 3/Java 17 on ACK (3 replicas) handling REST requests and SchedulerX jobs.
- RDS MySQL storing metadata, outbox, and idempotency ledger.
- Private OSS bucket storing CSV reports.
- EventBridge delivering `ReportPublished` to notification/BI consumers.
- RRSA granting a RAM role per Pod, scoped strictly to the report prefix.
- SLS/ARMS storing structured logs, metrics, and traces.

### 35.2. Business sequence design

~~~mermaid
sequenceDiagram
  participant Client as REST / Scheduler job
  participant App as ReportUseCase
  participant DB as RDS repository
  participant OSS as ReportStorage adapter
  participant Relay as Outbox relay
  participant EB as EventBridge
  Client->>App: GenerateReport(tenant, date, requestKey)
  App->>DB: Upsert PENDING by unique business key
  DB-->>App: ReportId
  App->>OSS: Save deterministic object key
  OSS-->>App: StoredReport ref
  App->>OSS: Verify size/checksum
  App->>DB: Commit VERIFIED + outbox event atomically
  DB-->>App: Durable state
  App-->>Client: Accepted/ReportId
  Relay->>DB: Claim pending outbox
  Relay->>EB: PutEvents(eventId)
  EB-->>Relay: Accepted
  Relay->>DB: Mark delivered
~~~

### 35.3. Architecture exercises

1. Define the **ports** (`GenerateReport`, `ReportRepository`, `ReportStorage`, `Outbox`).
2. Define **outbound adapters** for RDS/OSS/EventBridge and **inbound adapters** for REST/SchedulerX.
3. Draw the **package dependency rule** and bean injection separating local and cloud.
4. Specify the **transactional RDS boundary** and describe orphan object reconciliation.
5. Design `ReportId`, `businessDate`, `inputVersion`, checksum, and idempotency ledger.
6. Bind the ACK ServiceAccount RAM role via RRSA; define the bucket/prefix IAM policy.
7. Document each adapter's endpoint/Region, timeouts, retry budget, and SLOs.
8. Define dashboards for `outbox pending age`, `report verified fraction`, `OSS errors`, `RDS pool wait`, and `cost per report`.
9. Specify the client API contract for `PENDING`, `VERIFIED`, `PUBLISHED`, and `FAILED` states.
10. Write recovery runbooks for crashes after OSS upload and after EventBridge acceptance.
11. Estimate costs for 40,000 reports/day; explain versioning/egress/retries.
12. Demo tests with fakes; only test in cloud sandbox if approved.

### 35.4. Acceptance deliverables

| Artifact | What it must demonstrate |
| --- | --- |
| Architecture diagram | Core → ports, adapters implement, no SDK in core |
| Contract spec | Typed inputs/results/errors, auth/idempotency |
| Run sequence | No false ACID across OSS+RDS+EventBridge |
| SDK plan | OSS SDK V2 distinguished from generic OpenAPI SDK V2 |
| Credentials plan | RRSA/STS refresh, least privilege |
| Tests | Fake, fault injection, sandbox contract |
| Observability | Request IDs, latency, retry, outbox age |
| FinOps | OSS/ACK/RDS/EventBridge/SLS + retries |

## 36. Ports-and-adapters acceptance matrix for Alibaba Cloud

| ID | Case | Expectation |
| --- | --- | --- |
| PA01 | Domain imports Alibaba OSS SDK class | Blocked by architecture test/review |
| PA02 | Application port exposes raw `PutObjectRequest` | Refactored into business types |
| PA03 | Controller instantiates `OSSClient` per request | Blocked; client managed by configuration |
| PA04 | `ReportStorage.saveCsv` with valid report ID | Returns opaque reference |
| PA05 | Fake adapter save/read UTF-8 | Round-trip preserves exact content |
| PA06 | Distinct Report IDs | Never generate the same object key |
| PA07 | Two tenants try reading each other's reports | Application ACL denies before adapter |
| PA08 | Caller supplies arbitrary bucket name | Rejected; bucket comes from trusted config |
| PA09 | Object key contains customer PII | Blocked by data classification review |
| PA10 | Switch OSS SDK V1 → V2 | Use case signature unchanged |
| PA11 | Mixing OSS V1 builder with OSS V2 imports | Caught by compile/architecture check |
| PA12 | Passing OpenAPI SDK V2 config to OSS V2 | Identified as different credential provider model |
| PA13 | GET missing file | Mapped to NotFound, never false success |
| PA14 | OSS AccessDenied | Mapped to PermissionDenied, alerted, no root key |
| PA15 | OSS PutObject timeout before write | Bounded retry or wait per policy |
| PA16 | OSS PutObject commits then response lost | Verify object/manifest before replay |
| PA17 | PUT same key with different content | Conflict/version policy enforced |
| PA18 | Bucket versioning enabled and writes retried | Versioning not treated as free/exactly-once |
| PA19 | GetObject body left unclosed | Test detects leaked response stream |
| PA20 | Download file > max allowed bytes | Bounded streaming rejects before OOM |
| PA21 | Uploading multi-GB CSV via String | Rejected; use streaming/multipart port |
| PA22 | OSS ETag assumed to be MD5 in all cases | Blocked by quality review; independent checksum |
| PA23 | RAM role missing `oss:PutObject` | Real 403, not masked as ResourceNotFound |
| PA24 | STS role expires in long-running Pod | Provider refreshes or alerts |
| PA25 | ACK Pod uses overly broad node role | Security review requires RRSA/least privilege |
| PA26 | Dev config points to production bucket | Blocked by env isolation policy |
| PA27 | CNAME/endpoint in wrong Region | Categorized as network/endpoint error |
| PA28 | RDS JDBC account lacks table privileges | DB auth error, no infinite retry |
| PA29 | RDS query slow/locked | Query timeout/circuit/alert per SLO |
| PA30 | RDS conditional update affected rows = 0 | No new outbox event emitted |
| PA31 | RDS report state + outbox transaction rolls back | No orphaned outbox event |
| PA32 | OSS upload before DB, DB commit fails | Orphan object handled by reconciliation |
| PA33 | DB verified + outbox committed, EventBridge down | Outbox remains pending for retry |
| PA34 | EventBridge accepted then relay crashes | Retries same event ID, consumer dedups |
| PA35 | EventBridge returns 4xx invalid request | No infinite retry |
| PA36 | EventBridge returns transient 5xx | Bounded retry/backoff |
| PA37 | Event payload contains raw credentials/PII | Rejected/redacted by security check |
| PA38 | Same idempotency key, different body | Conflict, never serves wrong result |
| PA39 | Publish report before checksum verification | Blocked by data quality gate |
| PA40 | `@Transactional` wrapping OSS+EventBridge | No false claim of cross-service atomicity |
| PA41 | HTTP API request cancelled | Do not assume uncommitted/uncommitted state blindly |
| PA42 | SDK retry 3 × relay retry 5 × caller retry 3 | Global retry budget/capacity tested |
| PA43 | Logs contain AccessKey/STSToken/signed URL | Fails security check |
| PA44 | Request IDs used as metric labels | Blocked by cardinality review |
| PA45 | Client SDK upgrade causes `NoSuchMethodError` | Caught by dependency tree/contract tests |
| PA46 | Adapter closes client before test finishes | Fails lifecycle test |
| PA47 | Local profile registers two `ReportStorage` beans | DI startup fails, explicit selection |
| PA48 | Sandbox test tries deleting production bucket | Never executed; blocked by approvals/guardrails |
| PA49 | `deleteReport` adapter ignores WORM/versioning | Blocked by governance review |
| PA50 | Total cloud PUTs rise while verified reports stay flat | Cost/duplication alert |

**Acceptance evidence:** source dependency graph, OpenAPI contract, test reports, stable idempotency keys, `correlationId`, adapter operations, cloud request IDs, state transitions, checksum/size, IAM role/Region config, SLS/ARMS logs, downstream event acknowledgments, and cost estimates. An SDK `HTTP 200` does not prove **the entire report workflow completed**.

## 37. Runbook: troubleshooting Java integration with Alibaba Cloud

### 37.1. `unable to get credentials from any of the providers in the chain`

1. Verify the SDK family: OSS Java V2 provider vs generic credentials-java.
2. Confirm the runtime actually has a role/OIDC/env source; never log secret values.
3. For ACK RRSA, verify ServiceAccount annotation, projected token/role trust policy, and network path to STS.
4. For ECS roles, check instance role binding and IMDS security mode.
5. Check credential refresh before expiry, clock skew, and session policy.
6. Never swap in a root AccessKey as a "quick fix".

### 37.2. `403 AccessDenied` from OSS/RAM

1. Record the **masked** resource ID/bucket/prefix, operation, Region, requestId, and role session.
2. Check IAM action (`oss:PutObject`/`oss:GetObject`), resource ARN, and bucket policy.
3. Verify the key prefix falls within the granted scope.
4. Check KMS permissions if the encryption mode requires them.
5. Check CNAME/endpoint restrictions by Region/account, and trust policy if using a cross-account role.
6. Fix with **least privilege** for the exact scope; never grant FullAccess across all resources.

### 37.3. `NoSuchKey` or GET returns 404

1. Confirm report metadata belongs to the authenticated tenant.
2. Compare the opaque reference with the mapped real key; never accept keys directly from URLs.
3. Check bucket/Region/endpoint, object versions, and delete markers.
4. If DB state is `PENDING_STORAGE`, clients must see pending rather than assuming the report was lost.
5. If state is `PUBLISHED` but the object is gone, treat it as a **data integrity incident** and reconcile.

### 37.4. `TeaUnretryableException`/timeout or `SDK.ServerUnreachable`

1. Check DNS/endpoint/HTTPS/SG/NAT/NetworkPolicy and connection timeouts.
2. Distinguish client deadline exhaustion from service HTTP errors.
3. Check retry counts across SDK/relay/API Gateway to prevent retry storms.
4. Check outcome: the upload/event may have completed before the timeout.
5. Use the RDS ledger/OSS HEAD/consumer dedup to decide whether to retry.
6. Monitor p95, RDS pool, network egress, and signed request IDs.

### 37.5. `NoSuchMethodError` after SDK upgrade

1. Identify the exact class and dependency version loaded at runtime.
2. Check the Maven/Gradle dependency graph against the SDK compatibility matrix.
3. Resolve collisions across `credentials-java`, `tea`, `tea-openapi`, HTTP transport, and logging.
4. Test with the real deployment artifact, not just inside the IDE.
5. Roll back the verified **adapter binary/config**, rather than hastily modifying domain use cases.

### 37.6. Report appears twice

1. Identify whether the duplication is in the logical request, OSS object versions, RDS rows, or EventBridge delivery.
2. Check the business idempotency key and unique index.
3. If the upload repeated, check **same key/content digest**, versioning, and timeouts.
4. If the message duplicated, check event ID/consumer dedup and outbox delivery state.
5. If a scheduler job ran twice, check SchedulerX Standalone/Broadcast mode, retries, and failover.
6. Fix the root cause and then reconcile; never bulk-delete files or records without approval.

### 37.7. Sudden cost spike

1. Break down PUT/GET request counts, object versions, bytes, transfer, and early deletion charges.
2. Break down RDS query/connection saturation and ACK/FC compute.
3. Check outbox pending count, retry attempts, duplicate events, and SDK calls per request.
4. Review SLS logging/tracing sampling and retention.
5. Check cross-Region traffic and endpoint selection.
6. Validate cost-saving actions with **safety checks** before rolling out.

## 38. Common design mistakes

| Mistake | Consequence | Better design |
| --- | --- | --- |
| Controller calls OSS/RDS/EventBridge directly | Hard to test, unclear transactions | Use cases and outbound ports |
| Defining ports with SDK class names | Vendor-coupled core | Business vocabulary |
| One `CloudServiceFacade` with maps/strings for all APIs | Loses type safety and error semantics | Focused ports |
| Port lets clients pass arbitrary endpoint/bucket | SSRF and cross-tenant leakage | Trusted config |
| Fake adapter only returns success | Unit tests hide retry/failure gaps | Fault-injection fakes/contract tests |
| Upgrading SDK without running contract tests | Broken NoSuchKey/stream/version behavior | Adapter tests and canary |
| Mixing OSS SDK V1 and V2 imports | Compile/runtime errors | Pin SDK family |
| Creating a new `OSSClient` per request | Socket/connection overhead | Singleton bean + close on shutdown |
| Reading entire large objects into a byte array | OOM | Bounded streaming |
| Treating ETag as SHA-256/MD5 unchecked | Incorrect data integrity | Independent checksum |
| Exposing raw object keys in public APIs | Leaks bucket/PII/prefixes | Opaque ID + metadata lookup |
| Putting root AccessKeys in code | Full account compromise | STS/RAM/RRSA least privilege |
| Assuming OSS V2 env provider reads RRSA roles | Authentication failures | `credentials-java` bridge |
| Logging signed URLs | Bearer capability exposed | Redaction/short TTL |
| `@Transactional` over OSS + RDS + EventBridge | No distributed rollback | State machine + outbox |
| Retrying all 5xx/timeouts infinitely | Duplicate actions and cost | Deadline/retry budgets |
| Calling EventBridge directly inside DB transaction | Lost/inconsistent events | Transactional outbox |
| Outbox without consumer deduplication | Duplicate notifications | Stable event IDs |
| `DataAccessException` propagated to HTTP JSON | Internal SQL leakage | Adapter error mapping |
| Mapping `AccessDenied` to `NotFound` to "reduce errors" | Masks misconfiguration | Auth/permission taxonomy |
| Retrying 429 in a tight loop with no backoff | Service overload storm | Exponential backoff/jitter |
| Hikari pool 50 × 20 Pods | Exhausts RDS connections | Capacity budgeting |
| SDK retries ×10 and app retries ×10 | Retry amplification | End-to-end attempt budget |
| Metric labels containing object keys | Cardinality/cost explosion | Fixed operation/result labels |
| Deleting OSS objects in production during unit tests | Risk to real data | Fakes/isolated test sandbox |
| Hiding WORM/versioning differences behind a generic interface | Compliance failures | Capability policy + contract |

## 39. Self-check questions

**1. What is a port?** An interface describing a dependency or capability that the application needs in business language, decoupled from specific SDKs.

**2. What is an outbound adapter?** An implementation connecting a port to an external system such as OSS SDK, RDS JDBC, or EventBridge PutEvents.

**3. What is an inbound adapter?** A REST Controller, SchedulerX processor, or message consumer that translates input into a use-case invocation.

**4. What is the dependency rule in Hexagonal Architecture?** Infrastructure depends on abstractions owned by the application/domain; the core never imports infrastructure SDKs/frameworks.

**5. Why keep `OSSClient` out of `GenerateReportUseCase`?** To enable independent testing and avoid coupling to provider request models and credentials.

**6. Does a port need to be strictly "cloud agnostic"?** No; it must expose clear capabilities and semantics, especially for WORM/versioning.

**7. Why is a port like `CloudService.invoke(Map)` usually poor design?** It loses type safety, business intent, and error taxonomy.

**8. How does OSS SDK Java V1 differ from V2?** V1 uses `com.aliyun.oss.OSS`/`OSSClientBuilder`; V2 uses `com.aliyun.sdk.service.oss2.OSSClient`.

**9. How does Alibaba Cloud SDK Java V2.0 differ from OSS SDK Java 2.0?** Generic OpenAPI SDK uses generated clients and `tea-openapi.Config`; OSS SDK V2 is a dedicated client for object storage.

**10. What Maven dependency does the 10/2026 Quick Start docs use for OSS Java V2?** `com.aliyun:alibabacloud-oss-v2` with example version `0.5.1`.

**11. What advantages do Java 17 records offer for contracts?** Simple immutable value objects with validation in compact constructors, keeping SDK models out of the core.

**12. Should bucket names be a public input to a use case?** Not by default; they should come from trusted configuration or policy-controlled storage profiles.

**13. How does a report reference differ from a raw object key?** A reference is a managed opaque identifier/capability; the object key belongs to the adapter/metadata.

**14. Why should String CSV only be used for small payloads?** Holding the entire payload in memory risks OOM.

**15. How should multi-GB files be handled?** With a streaming/multipart/resumable adapter specifying content length, checksum, bounded buffers, and stream ownership.

**16. Must `GetObjectResult` be closed?** Yes, close the body/response using try-with-resources to avoid connection leaks.

**17. Can OSS ETag always be treated as MD5?** No, multipart uploads, encryption, and transforms can have different semantics.

**18. Why include tenant opaque ID, date, and version in keys?** It aids authorization, lifecycle management, and lookup/tracing without putting PII in paths.

**19. Is calling `PutObject` twice on the same key free and exactly-once?** No, extra requests/versions/storage can be billed and different content can overwrite incorrectly.

**20. Do presigned URLs need protection?** Yes, they act as bearer capabilities while valid.

**21. How does Spring Boot primarily access RDS data?** Via JDBC/MySQL driver/JPA/JdbcTemplate; not via the OSS SDK.

**22. Does `@Transactional` roll back an OSS `PutObject`?** No. It only manages compatible transactional resources, such as the RDS datasource.

**23. What is the outbox used for?** Storing event intent in the same DB transaction so a relay can publish asynchronously and retry on transport failure.

**24. Does an outbox guarantee exactly-once event delivery?** No; the relay can republish, so consumers must deduplicate.

**25. How does the EventBridge management API differ from the data API?** Management administers buses/rules; the `PutEvents` data API publishes events.

**26. Why must an event ID remain stable across retries?** So downstream consumers can detect duplicate deliveries.

**27. When an OSS upload succeeds on the server but the response times out, what state is it in?** Unknown outcome; verify the object before replaying.

**28. Should `NoSuchKey` and `AccessDenied` both map to `Optional.empty`?** No; one is a missing resource while the other is unauthorized/missing IAM permissions.

**29. What does `TeaUnretryableException` indicate?** The generic OpenAPI SDK exhausted attempts or hit a transport error; inspect network/last request per docs.

**30. How should 429/503 be retried?** With bounded attempts and exponential backoff/jitter, never infinitely.

**31. Why avoid long-lived static AccessKeys on ACK?** Leakage risks and difficult rotation; prefer RRSA/OIDC/STS roles.

**32. How does a RAM trust policy differ from an access policy?** Trust controls who can assume the role; access controls which resources and actions the role can perform.

**33. Does OSS V2 `EnvironmentVariableCredentialsProvider` automatically pick up RRSA?** Do not assume so; docs use a `credentials-java` bridge for extended providers.

**34. If an ACK Pod reaches the OSS endpoint and gets 403, is it a network error?** Usually not; it typically indicates IAM/bucket policy/signing issues—inspect the request ID.

**35. What is the benefit of fake adapters?** Fast, cloud-independent use-case testing and failure-path verification.

**36. Can fake unit tests replace sandbox contract tests?** No; fakes do not test request signing, networking, SDK versions, or provider semantics.

**37. Why test timeout-after-write?** Because the side effect may have already occurred even though the caller saw an error, risking duplicate effects on retry.

**38. Why shouldn't local and cloud profiles both register a bean for the same port?** DI fails with an ambiguous candidate or picks the wrong environment adapter.

**39. What is the purpose of checking the dependency tree when upgrading an SDK?** Detecting binary/transitive conflicts that cause `NoSuchMethodError`.

**40. Should metric labels contain object keys or request IDs?** No; unbounded unique values cause cardinality and cost explosions.

**41. What determines Hikari pool sizing?** Total Pods, RDS max connections, expected concurrency, and SLOs—never pick an arbitrarily large number.

**42. Should the `ReportStorage` port hold SSL private keys?** No; manage secrets in infrastructure/composition root.

**43. How do you prevent endpoint SSRF?** Allowlist endpoints from configuration and restrict network egress; never trust caller-supplied URLs.

**44. When upgrading OSS SDK V1→V2, must the REST Controller change?** No, provided the application port semantics remain unchanged.

**45. Why doesn't a single standard `DeleteObject` purge a versioned OSS report?** Previous versions and delete markers may remain, and retention/WORM may block deletion.

**46. When is `202 Accepted` appropriate?** When the API only accepts the request for asynchronous processing and provides job/report status tracking.

**47. Why verify checksums before publishing?** To avoid serving corrupted or incomplete reports even when OSS PUT returned success.

**48. How do you establish ownership of report creation?** Bind authenticated tenant, business date, code version, and correlation ID.

**49. How does cost per verified report differ from cost per PUT?** It accounts for all consumed resources divided only by verified, published reports rather than raw PUTs.

**50. What defines a complete, reliable integration?** Clear contracts, idempotent state machine, security/least privilege, proper networking and SDK usage, tests/metrics/runbooks/FinOps—not merely one happy-path SDK call succeeding.

## 40. Official documentation and references

Sources were cross-referenced up to **2026-11-29**. Documentation pages may update SDK versions, service endpoints, role types, IAM actions, Region availability, or restrictions over time. For production code, check the **exact pinned API/reference version** to confirm constructor/exception fields before building and deploying.

1. [OSS SDK for Java 2.0 (preview)](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-sdk-for-java-2-0/) — Maven `alibabacloud-oss-v2`, credentials providers, client builder, timeouts, retries, private endpoints, STS/RRSA bridge; updated 2026-05-27.
2. [OSS SDK quick start](https://www.alibabacloud.com/help/en/oss/user-guide/oss-sdk-quick-start) — Java V2 `PutObjectRequest`/`BinaryData`/`GetObjectResult`, Maven `0.5.1` example, and CNAME policy; updated 2026-10-12.
3. [OSS SDK Java V1](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-java-sdk/) — `com.aliyun.oss.OSS`, `OSSClientBuilder`, and client exception/transport handling.
4. [OSS Java V1 – Download objects](https://www.alibabacloud.com/help/en/oss/developer-reference/download-objects-9) — versioned buckets/current version/delete markers, `GetObject` semantics; updated 2026-08-21.
5. [OSS – Query metadata](https://www.alibabacloud.com/help/en/oss/developer-reference/query-object-metadata-3) — `HeadObject`, current version, and request permissions; updated 2026-09-21.
6. [Alibaba Cloud SDK V2 Java integration](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk) — generated OpenAPI Java clients, credentials, and SDK versions; updated 2026-09-11.
7. [SDK V2 Java common dependencies/config](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/) — `tea-openapi.Config`, HTTP/proxy/timeout config, shared dependencies.
8. [Alibaba Cloud SDK V2 credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — `credentials-java`, provider chain, ECS role, OIDC/RAM role ARN.
9. [Alibaba Cloud SDK Java FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) — AK/provider errors, SDK runtime version collisions, timeout errors; updated 2026-10-22.
10. [Alibaba Cloud SDK V2 exception handling](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling) — `TeaException`, `TeaUnretryableException`, error metadata; updated 2026-06-04.
11. [Alibaba Cloud SDK Java generalized API call](https://www.alibabacloud.com/help/en/sdk/developer-reference/generalized-call-java) — `teaopenapi.Client` and Params when no generated SDK method exists.
12. [RAM – Assume a role](https://www.alibabacloud.com/help/en/ram/user-guide/assume-a-ram-role) — STS assume role, trust, session policies; updated 2026-09-01.
13. [RAM – RAM role overview](https://www.alibabacloud.com/help/en/ram/user-guide/ram-role-overview) — temporary STS credentials, principal/trust/access policy; updated 2026-10-13.
14. [RAM – What is STS](https://www.alibabacloud.com/help/en/ram/user-guide/what-is-sts) — identity credential components and session expiration; updated 2026-09-11.
15. [ECS – Prevent credential leakage](https://www.alibabacloud.com/help/en/ecs/user-guide/protect-alibaba-cloud-accounts-and-prevent-credential-leakage) — instance roles and secure metadata.
16. [ACK – Authorization overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/authorization-overview/) — RBAC/RAM, RRSA ServiceAccount-level cloud permissions.
17. [RDS MySQL – Connect from application](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-an-application-to-connect-to-an-apsaradb-rds-for-mysql-instance) — Java JDBC, DB endpoint/whitelist/private access; updated 2026-03-30.
18. [EventBridge – SDK for Java](https://www.alibabacloud.com/help/en/eventbridge/developer-reference/sdk-for-java-user-guide) — data SDK vs management SDK and PutEvents.
19. [EventBridge – CloudEvents SDK Java](https://www.alibabacloud.com/help/en/eventbridge/developer-reference/use-sdk-for-java-to-publish-events) — CloudEvents 1.0, binary/structured HTTP, event attributes, status checks; updated 2026-03-11.
20. [EventBridge – PutEvents API](https://www.alibabacloud.com/help/en/eventbridge/developer-reference/api-eventbridge-2020-04-01-putevents) — data API parameters, event bus, request/result semantics; updated 2026-09-08.
21. [EventBridge – PutEvents limits](https://www.alibabacloud.com/help/en/eventbridge/putevents) — event size/batch limits per legacy API docs; verify current versions when operating.
22. [OSS – Data protection overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-protection-overview) — versioning, replication, and integrity controls.
23. [OSS – Versioning overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/) — current/previous versions, delete markers, costs.
24. [OSS – Retention policies](https://www.alibabacloud.com/help/en/oss/user-guide/oss-retention-policies) — WORM/retention and immutable data; verify before cleanup.
25. [OSS – Data lifecycle overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-54/) — lifecycle/storage class, object expiration, and asynchronous operations.

### Summary

Designing **application interfaces and adapters** is how you integrate OSS, RDS, EventBridge, RAM/STS, and other Alibaba Cloud services **without tying business logic to SDKs**. The core should express **what the application needs to do** through typed business contracts; each outbound adapter owns **its service SDK, credentials, endpoints, timeouts/retries, error mapping, and resources**.

To keep the system reliable during real failures, add **business idempotency keys, an RDS transactional outbox, deterministic object references, readback/checksums, safe retries, credential rotation, and reconciliation**. An integration is only complete when it is **business-correct, leaks no data, tolerates timeouts/retries, is testable without the cloud, observable in production, and cost-effective**—not merely when a single SDK method succeeds.

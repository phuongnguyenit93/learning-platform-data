# Thiết kế interface ứng dụng và adapter cho dịch vụ Alibaba Cloud

## 1. Bài toán: ứng dụng Java cần dịch vụ cloud nhưng không nên phụ thuộc SDK ở mọi nơi

Một cửa hàng trực tuyến dùng **Spring Boot 3/Java 17** trên **Alibaba Cloud ACK/ECS**. API nhận đơn hàng, lưu hồ sơ vào **ApsaraDB RDS MySQL**, tạo báo cáo CSV trong **Object Storage Service (OSS)** và thông báo sự kiện cho hệ thống khác qua **EventBridge/MNS**. Hệ thống còn có **RAM/STS**, **VPC**, **CloudMonitor/SLS** và môi trường dev/staging/prod.

Giải pháp ban đầu thường có controller gọi trực tiếp các SDK:

~~~java
// ANTI-PATTERN: minh họa phụ thuộc bị trộn, không phải mã để chạy.
@PostMapping("/reports")
public Object createReport(@RequestBody ReportRequest request) {
    // 1. Validate người dùng / nghiệp vụ ở controller.
    // 2. Gọi JdbcTemplate và cập nhật dữ liệu.
    // 3. Gọi OSSClient.putObject trực tiếp.
    // 4. Gọi EventBridge client phát sự kiện trực tiếp.
    // 5. Catch mọi Exception rồi trả HTTP 200 hoặc 500 tùy ý.
    return "done";
}
~~~

Khi đổi OSS SDK, đổi Region hoặc triển khai một môi trường test không có Alibaba Cloud, **controller, service, model nghiệp vụ và test đều bị sửa**. Nếu OSS đã upload nhưng RDS rollback, hệ thống có file mồ côi; nếu RDS commit nhưng phát sự kiện thất bại, downstream không được thông báo. Khi SDK timeout hoặc trả `AccessDenied`, ứng dụng không phân biệt được yêu cầu sai, quyền thiếu, lỗi transient và trạng thái kết quả chưa xác định.

Đó là lý do cần **application interface (port)** và **adapter**:

- **Port** mô tả điều ứng dụng **cần làm** bằng ngôn ngữ nghiệp vụ (`storeReport`, `saveMetadata`, `publishOrderCreated`), không nhắc đến class SDK.
- **Adapter** triển khai port bằng **OSS Java SDK, RDS/JDBC, EventBridge SDK, HTTP API**, hoặc fake trong kiểm thử.
- **Use case/application service** điều phối nghiệp vụ qua các ports, không quản lý AccessKey, endpoint, HTTP retry hay `OSSClient`.
- **Configuration/composition root** chọn adapter nào chạy ở từng môi trường và cấp credentials/client đúng lifecycle.

Bài thuộc chương **Tích hợp dịch vụ trong Java** của module **CLOUD_PROVIDERS_ALIBABA**. Mục tiêu là tích hợp Alibaba Cloud đúng chỗ trong hệ Spring Boot, đồng thời bảo vệ dữ liệu, khả năng mở rộng, kiểm thử, quan sát và chi phí. Nội dung sử dụng **Java 17**, **Spring Boot 3** cho ví dụ thiết kế và đối chiếu SDK Alibaba Cloud tới **29/11/2026**. Các Region, bucket, tài khoản và tài nguyên là giả định; không chạy lệnh xóa hoặc đưa secret vào mã.

### Mục tiêu học tập

1. Phân biệt **domain layer, application layer, ports, infrastructure adapters, inbound adapters và composition root**.
2. Thiết kế interfaces với **business vocabulary**, input/output, invariant, idempotency và lỗi theo mức trừu tượng ổn định.
3. Tách **Alibaba Cloud OSS Java SDK 2.0** khỏi **Alibaba Cloud OpenAPI Java SDK V2.0** và các service-specific SDK khác.
4. Viết một adapter OSS Java V2 cho file CSV nhỏ, xử lý body/close/capacity và identity.
5. Tách RDS repository bằng JDBC/Spring Data/JPA adapter, đặt transaction boundary đúng nơi.
6. Thiết kế outbound EventBridge/MNS port và **transactional outbox** chống dual-write inconsistency.
7. Cấu hình Spring dependency injection, client lifecycle, per-Region endpoints và **RAM role/STS/RRSA**.
8. Chuẩn hóa **timeout, retry, error taxonomy, idempotency, security, audit và observability** ở adapter boundaries.
9. Viết fake/contract/failure tests, thay cloud adapter mà không sửa use case.
10. Thực hành lab, rà soát anti-pattern, thiết kế deployment và lập dự toán FinOps.

## 2. Ports-and-adapters (Hexagonal Architecture) là gì?

Tên gọi **ports-and-adapters** nhấn mạnh một quy tắc: **core ứng dụng chỉ biết các abstractions do nó sở hữu**, còn infrastructure phụ thuộc vào core. Framework/SDK là chi tiết thay thế được ở rìa hệ thống.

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

*Hướng dependency trong mã nguồn:* inbound/outbound adapters **import core interfaces**; application code **không import `com.aliyun.*`**. Mũi tên từ port tới adapter trong sơ đồ chỉ biểu diễn implementation, **không có nghĩa Java interface import adapter**.

### 2.1. Clean/Hexagonal architecture không buộc quá nhiều modules

Có thể tổ chức trong **một Maven module** bằng packages tách biệt, hoặc trong nhiều modules khi codebase lớn. Điều quan trọng không phải số lượng folder mà là:

1. **Application core** định nghĩa port interface và value objects.
2. **Infrastructure adapter** implement interface và map SDK models.
3. **Configuration root** tạo bean implementation.
4. **Tests** có thể thay adapter thật bằng fake mà không dựng toàn bộ cloud.
5. **Dependency rule** được kiểm bằng ArchUnit/compilation/review.

Không tạo interface chỉ để bọc một hàm SDK không có ý nghĩa nghiệp vụ (ví dụ `OssClientFacade.callPutObjectRequest`). Port tốt phải diễn tả **capability ứng dụng**, giúp thay OSS bằng local/S3-compatible storage khi quyết định kiến trúc cho phép, nhưng **không giả vờ mọi provider có tính năng và consistency giống nhau**.

### 2.2. Domain, application, infrastructure: ai làm gì?

| Lớp | Được biết | Không nên biết |
| --- | --- | --- |
| **Domain** | Order, ReportId, BusinessDate, trạng thái, invariants | Bucket, OSS endpoint, AccessKey, HTTP status |
| **Application/use case** | `ReportStorage`, `ReportRepository`, `Clock`, transaction/outbox contract | `OSSClient`, SDK request/response, `JdbcTemplate` |
| **Outbound adapter** | OSS SDK, RDS driver, EventBridge API, mapping lỗi | Quyết định người dùng có quyền tạo report hay không |
| **Inbound adapter** | HTTP/Jackson, SchedulerX job, event listener | SQL detail hoặc retry SDK tùy hứng |
| **Composition root** | Beans, env config, credentials provider, client timeouts | Business transition/validation |

Một domain service có thể dùng **domain errors**, nhưng domain không cần biết Alibaba Cloud trả `NoSuchKey`, `InvalidAccessKeyId` hay `Throttling`. Những lỗi kỹ thuật thuộc adapter và cần được **phân loại** trước khi vượt ranh giới.

## 3. Tư duy từ use case trước khi chọn SDK

Xét yêu cầu: **“Tạo và công bố báo cáo doanh thu theo ngày sau khi dữ liệu đã đối soát”**.

| Câu hỏi | Quyết định trước SDK |
| --- | --- |
| Ai được chạy? | Finance/admin role, business date được phép |
| Input là gì? | `tenantId`, `businessDate`, `reportVersion` hoặc `requestId` |
| Dữ liệu hợp lệ? | Ngày không vượt kỳ, tổng tiền/nguồn dữ liệu đã finalized |
| Output là gì? | `ReportRef` opaque + status + checksum/size |
| Gọi lại cùng request? | Không tạo report trùng hoặc đổi current pointer không kiểm |
| Khi upload thất bại? | Giữ state pending/failed, không publish pointer |
| Khi DB commit nhưng event publish lỗi? | Outbox worker retry không mất sự kiện |
| Khi adapter đang timeout? | Không tự kết luận “chưa upload” |
| Audit? | User/tenant ID được mask, report ID, correlation ID, request ID, result |

Từ đó, port có thể là `ReportStorage`, `ReportRepository` và `Outbox`. **Không bắt đầu bằng `PutObjectRequest` rồi xây business API theo fields của SDK**.

### 3.1. Phân tách command với query

| Command/Query | Input | Output | Ràng buộc |
| --- | --- | --- | --- |
| `prepareReport` | Tenant, date, input version | PreparedReport | Không có side effect publish |
| `storeReport` | Report ID, content | StoredReport | Có retry-safe key |
| `verifyReport` | ReportRef | Verification | Kiểm checksum/size/manifest |
| `markPublished` | Report ID + expected version | PublishedReport | Conditional update |
| `appendOutboxEvent` | Event ID + payload | Acknowledgement | Cùng transaction DB |
| `getReport` | Report ID + caller | ReportDetails | Authorization ở app/domain |

## 4. Cấu trúc package tham chiếu cho Spring Boot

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

Mô hình trên minh họa **package layout**, không yêu cầu tạo nhiều module Maven trong một bài. Trong codebase lớn, có thể build thành `report-domain`, `report-application`, `report-adapters`, `report-boot`; hãy kiểm dependency hướng vào core. Không đặt tất cả interfaces trong một `common-utils` mơ hồ làm các business domains phụ thuộc lẫn nhau.

## 5. Thiết kế port theo ngôn ngữ ứng dụng

Một port tốt có hợp đồng **ngắn, dễ hiểu, ít thay đổi khi SDK upgrade**. Với report nhỏ:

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

Trong thiết kế này, `StoredReport` **không chứa `bucket`, `OSSClient`, endpoint hoặc AccessKey**; `opaqueKey` là reference mà adapter có thể resolve trong **bucket cố định đã được cấu hình**. Nếu hệ thống có **nhiều buckets/regions**, cần thiết kế reference gồm `storageProfileId + key/version` đã xác minh hoặc repository metadata mapping, không gửi arbitrary bucket trong HTTP input.

### 5.1. Chọn kiểu dữ liệu theo khối lượng

`String csv` chỉ phù hợp **file nhỏ** và minh họa interface. Với báo cáo hàng GB, tránh giữ toàn bộ dữ liệu trong heap. Đổi contract sang một trong các hướng:

- `InputStream` + **contentLength** + `contentType` + checksum; mô tả **ai sở hữu/quyết định đóng stream**.
- `Path` hoặc `ReadableByteChannel` cho file worker đã tạo trên disk tạm.
- Publisher/reactive stream có backpressure nếu SDK và ứng dụng thực sự hỗ trợ.
- `UploadSession`/multipart API nếu cần resume, kiểm integrity và partial cleanup.

Đừng ép mọi provider vào một API `upload(byte[])` rồi để 2 GiB file gây `OutOfMemoryError`.

### 5.2. Port nên lộ những semantics nào?

| Semantics | Có nên trong port? | Lý do |
| --- | --- | --- |
| `reportId`, `businessDate`, `contentType` | Có | Thuộc use case |
| Opaque reference/version | Có khi cần | Dùng để lưu & truy lại |
| Expected checksum/size | Có khi business cần integrity | Không buộc ETag = MD5 |
| Retention/legal hold | Có ở policy layer phù hợp | Không để storage adapter tự quyết nghĩa vụ |
| OSS bucket region/endpoint | Không hoặc config profile riêng | Hạ tầng |
| Raw `PutObjectRequest`/`Response` | Không | SDK coupling |
| HTTP 403/429 code | Không là business API contract | Adapter map thành typed failures |
| Timeout/circuit/retry | Thường ở adapter/config, có SLO từ ứng dụng | Không leak implementation |

### 5.3. Ranh giới chống “port quá tổng quát”

Một interface `CloudService.invoke(String service, String action, Map<String,Object>)` tránh compile-time coupling nhưng **đánh mất type safety, invariants, error semantics và security scope**. Cũng không cần 200 interfaces cho mỗi SDK method; tạo ports theo **business capabilities** có chủ sở hữu rõ.

## 6. Inbound port và outbound port

**Inbound port** là use case mà REST Controller, SchedulerX job hoặc Kafka/MNS consumer có thể gọi. **Outbound port** là dependency application cần để hoàn thành use case.

~~~java
// file: application/GenerateSalesReport.java
package com.example.retail.application;

import com.example.retail.domain.ReportId;
import java.time.LocalDate;

public interface GenerateSalesReport {
    ReportId generate(String tenantId, LocalDate businessDate);
}
~~~

Một REST Controller chuyển HTTP parameters thành `tenantId` và `businessDate` đã xác minh; SchedulerX job chuyển schedule context thành cùng kiểu dữ liệu. Cả hai gọi **một use case** và hưởng chung input validation/idempotency. Không implement business logic riêng cho mỗi inbound adapter.

### 6.1. Mẫu inbound REST

~~~java
// Trích đoạn logic controller, bỏ qua imports/config cho dễ đọc.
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

`verifiedTenant(authentication)` là **hàm ứng dụng cần tự triển khai**, không phải API Spring Security có sẵn; phải lấy tenant từ **JWT/identity đã được xác thực**, không tin `X-Tenant-Id` thô do client gửi. Đoạn này chỉ minh họa dependency hướng vào use case. `202 Accepted` chỉ phù hợp khi workflow tạo report **bất đồng bộ**; nếu create chạy hoàn tất đồng bộ phải chọn response code theo contract thật.

## 7. Phân biệt ba “SDK V2” trong hệ Alibaba Cloud

Tên version có thể gây nhầm lẫn, đặc biệt khi tìm ví dụ `OSSClient`:

| SDK / framework | Maven/Java namespace | Dùng để làm gì |
| --- | --- | --- |
| **OSS SDK for Java 2.0** | `com.aliyun:alibabacloud-oss-v2`, `com.aliyun.sdk.service.oss2.OSSClient` | Object Storage Service, API đặc thù OSS |
| **OSS SDK for Java 1.0** | `com.aliyun.oss.OSS`, `OSSClientBuilder` | Hệ OSS legacy vẫn có docs riêng |
| **Alibaba Cloud SDK V2.0** | Service-specific generated client + `com.aliyun.teaopenapi.models.Config` | RPC/ROA OpenAPI của ECS, EventBridge, SMS và nhiều services |
| **credentials-java** | `com.aliyun.credentials.Client` | Quản lý/refresh credential providers |
| **Spring Cloud Alibaba** | BOM, Nacos, Sentinel, RocketMQ modules | Microservices patterns; không tự thay OSS SDK |

**Quy tắc:** không trộn `com.aliyun.oss.OSSClientBuilder` (OSS v1) với `OSSClient.newBuilder()` (OSS v2), và không ép một `tea-openapi` client để thực hiện mọi OSS object operation. Theo tài liệu OSS SDK Java 2.0 **27/05/2026**, SDK v2 thời điểm đó được ghi **preview**; kiểm maturity/version support trước production.

### 7.1. Chính sách lựa chọn SDK

1. Chọn SDK **được hỗ trợ** cho chính service/use case.
2. Chọn SDK version **cố định đã test**, không `LATEST`/dynamic.
3. Tìm **Maven coordinates** và imports đúng tài liệu cùng phiên bản.
4. Kiểm **JDK/Spring Boot compatibility**, transitive dependencies/NoSuchMethodError.
5. Kiểm **CredentialProvider** có auto refresh, IAM role option và endpoint behavior.
6. Bọc SDK vào adapter; để upgrade không làm thay application contract.

## 8. Dependency và cấu hình cho OSS Java V2

Tài liệu **OSS SDK quick start** cập nhật 12/10/2026 dùng `alibabacloud-oss-v2` phiên bản ví dụ `0.5.1`:

~~~xml
<!-- Đoạn thêm vào dependencies của pom.xml, chưa phải POM hoàn chỉnh. -->
<dependency>
    <groupId>com.aliyun</groupId>
    <artifactId>alibabacloud-oss-v2</artifactId>
    <version>0.5.1</version>
</dependency>
~~~

Đây là **phiên bản trong tài liệu 10/2026**, không phải khẳng định phiên bản mới nhất của tương lai; phải pin phiên bản qua dependency management và thử trong CI trước khi cập nhật.

### 8.1. Tạo OSSClient một lần ở composition root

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

Đây là **ví dụ cấu hình local lab** dùng `OSS_ACCESS_KEY_ID` và `OSS_ACCESS_KEY_SECRET` từ environment. **Trong production**, ưu tiên RAM role/STS/RRSA với provider **tự làm mới** credentials; OSS v2 SDK dùng **provider riêng** và cần bridge với `credentials-java` cho nhiều role-based types. Xem mục 17 trước khi triển khai thật.

### 8.2. Client lifecycle

- `OSSClient` nên được **reuse** giữa requests để tránh mở connection pools liên tục.
- Spring bean dùng `destroyMethod="close"` khi shutdown, tránh leak sockets/threads.
- Không tạo client mới **cho từng object upload** trừ khi kiến trúc cần tách identity và quản lý lifecycle rõ ràng.
- Gắn `region`, endpoint, HTTP timeouts/retry policy ở **configuration**, không trong mỗi use case.
- Chỉ dùng internal endpoint khi **network/Region hỗ trợ**; không giả định VPC tự thông mọi Region.

## 9. OSS adapter: thực hiện một port bằng SDK thay vì rò SDK vào use case

Ta triển khai `ReportStorage` bằng **OSS Java SDK V2**. Khi production dùng file CSV lớn, thay bản `String` bằng streaming/multipart như mục 5; phần này giới hạn **64 KiB** chỉ để minh họa kỹ thuật và tránh heap bùng nổ.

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

**Độ tin cậy của snippet:** package, `OSSClient.newBuilder`, `PutObjectRequest`, `BinaryData.fromString`, `GetObjectResult`/`IOUtils` dựa trên **OSS SDK quick start 12/10/2026**. Tuy vậy đoạn xử lý exception và giới hạn download bên dưới là **phiên bản tối giản để dạy thiết kế**, không đủ hardened cho production.

### 9.1. Cần sửa gì trước production?

1. **Tách loại lỗi**: `NoSuchKey` phải map thành `Optional.empty()` hoặc `ReportNotFound` đúng contract; `AccessDenied` không được thành `empty`.
2. **Giới hạn stream khi đang đọc**, không gọi `IOUtils.toByteArray()` rồi mới kiểm size nếu object ngoài vùng kiểm soát có thể là vài GB; dùng bounded reader hoặc streaming client.
3. **Validate tenant/authorization** tại application trước khi tạo `StoredReport`, không tin opaque key từ REST request.
4. `saveCsv` dùng key cố định cho mỗi `ReportId`; retry **ghi đè** có thể làm sai report nếu nội dung khác. Cân nhắc `If-None-Match`/conditional writes và version ID nếu SDK/bucket policy hỗ trợ, hoặc key có content digest.
5. Phân biệt **timeout sau commit**: nếu upload đã thành công nhưng ACK response mất, `ReportStorageAccessException` không chứng minh object chưa tồn tại. Verify bằng HEAD/Get, checksum/version.
6. Với data cần confidentiality/compliance, kiểm **SSE-KMS/SSE-OSS, versioning/WORM, tags, retention** theo policy; không tự làm bucket public.
7. Đóng client ở Spring lifecycle; với `GetObjectResult`, dùng **try-with-resources** để đóng response body.
8. Nếu cần **checksum SHA-256**, tính trên bytes chính xác trước upload; không coi OSS ETag mặc định bằng MD5 trong mọi tình huống.

### 9.2. Adapter đã trộn technical error vào port chưa?

Ở code tối giản, `ReportStorageAccessException` nằm trong adapter nhưng vượt qua use case. Một cách tổ chức production tốt hơn là đặt **typed failures** tại application package như `StorageTemporarilyUnavailable`, `StoragePermissionDenied`, `ReportNotFound`, `StorageConflict`, rồi adapter map kỹ thuật sang nhóm đó. Không phơi SDK exception classes tới REST controller hoặc domain.

## 10. Thiết kế object key, tenant boundary và idempotent upload

Object key không chỉ là path string. Nó ảnh hưởng **phân quyền RAM prefix, cost allocation, deletion lifecycle, tenant isolation và traceability**.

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

### 10.1. Business ID khác object key

`ReportId` là định danh domain; `StoredReport.opaqueKey` là reference hạ tầng được repository map. Không đưa bucket/key thô qua public API nếu client được quyền tự điền. Khi lấy report, use case tra metadata **theo tenant đã xác thực**, rồi mới gọi storage port. Kiểm policy trước khi tạo presigned GET URL.

### 10.2. Upload “idempotent” phải định nghĩa rõ

| Cùng key, retry | Mức an toàn |
| --- | --- |
| Body giống hệt và overwrite được cho phép | Thường không tạo dữ liệu logic mới, nhưng versioning có thể lưu phiên bản mới và tính phí |
| Body khác nhưng key giống | Nguy hiểm, report cũ bị thay |
| Bucket bật versioning | Có thể tạo **noncurrent versions** dù retry business tương đương |
| Client timeout sau upload | Không biết chắc kết quả; cần readback |
| Dùng key chứa content digest | Hỗ trợ bất biến nội dung, nhưng vẫn cần kiểm concurrency/overwrite/WORM |
| Conditional upload | Có thể chặn ghi đè nếu SDK/OSS API hỗ trợ, phải test |

**Không** cho rằng `PUT` là exactly-once và miễn phí khi gọi lại. Port có thể bổ sung `expectedDigest`, `expectedVersion` hoặc `overwritePolicy` khi business semantics cần.

### 10.3. Dữ liệu nhạy cảm và signed URL

Presigned URL thường là **bearer capability** trong thời gian hiệu lực; ai sở hữu URL có thể truy cập theo quyền đã ký. Chỉ cấp sau authorization, hạn chế thời gian sống, tránh ghi vào SLS/access logs/analytics và không đặt URL trong message công khai. Nếu user/tenant bị revoke quyền nhưng URL đã cấp còn hiệu lực, phải xét **short expiry** hoặc cơ chế revoke/object policy khác.

## 11. Spring configuration và environment-specific adapters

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

Tham số Hikari chỉ **minh họa**, không phải sizing rule cho mọi RDS instance. Trong production có thể dùng secret manager/DB credential rotation thay vì env long-lived password; tách **application config**, **secret config**, **feature flags** và **runtime defaults**.

### 11.1. Chọn adapter theo profile

~~~java
// file: config/ReportStorageWiring.java
@Configuration
public class ReportStorageWiring {
    @Bean
    @Profile("local")
    ReportStorage localReportStorage() {
        return new InMemoryReportStorage();
    }

    // Với profile cloud, @Repository AlibabaOssReportStorage được auto-scan.
    // Cần exclude @Repository khỏi local profile hoặc dùng @Profile("cloud")
    // trên class adapter để KHÔNG tạo hai beans cùng interface.
}
~~~

`InMemoryReportStorage` là fake bên dưới, đoạn config là **fragment** cần imports và `@Profile("cloud")` trên adapter thực để tránh hai candidates. Với production nên dùng **explicit `@Bean` + `@ConditionalOnProperty` hoặc `@Profile`** nhất quán, không chọn implementation bằng `if (System.getenv(...) != null)` rải rác trong use case.

### 11.2. Endpoint và Region là cấu hình độc lập

- OSS SDK V2 cần **Region**; endpoint có thể suy từ Region hoặc khai báo thủ công.
- Alibaba Cloud generic OpenAPI SDK V2 clients thường cần **service-specific endpoint** và có `Config.setCredential(...)`.
- RDS là **JDBC URL/driver/DB user**; không dùng OSS credentials để xác thực database.
- EventBridge có **data plane PutEvents** và **management plane** khác nhau. Đừng nhầm endpoint/permission.
- SLS/CloudMonitor/FC lại có endpoints và permission models riêng.

**Network reachability** không phải quyền IAM: client DNS resolve được nhưng thiếu `oss:PutObject` vẫn 403; có `oss:GetObject` nhưng ACK Pod bị NetworkPolicy chặn cũng thất bại.

## 12. Adapter RDS bằng JdbcTemplate: dữ liệu và transactions

RDS MySQL tích hợp Java chủ yếu qua **JDBC/MySQL driver, Spring Data/JPA/JdbcTemplate**, không phải “OSS-style service OpenAPI” cho từng SQL query. Port nên được định nghĩa theo nghiệp vụ:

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

// file: application/port/ReportRecord.java (tệp riêng)
public record ReportRecord(
    ReportId id,
    String tenantId,
    LocalDate businessDate,
    String status,
    String storageReference
) {}
~~~

**Snippet phân tách thành hai source files**: `ReportRecord` cần package/import cho `ReportId` và `LocalDate` khi triển khai. Interface chỉ biết state nghiệp vụ, không lộ `ResultSet`, `Connection`, MySQL error SQLState hay RDS hostname.

### 12.1. JDBC adapter tối giản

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

    // findById/createPending cần cài đặt đầy đủ và parameterized SQL.
    // Không trả ResultSet hoặc DataAccessException vào domain.
}
~~~

Đoạn trên **cố ý là fragment** để tập trung vào conditional transition; chưa cài `findById/createPending`. `JdbcTemplate` ném `DataAccessException` và một số operations có thể timeout; ở production map errors sang typed application errors, xử lý `DuplicateKeyException` cho idempotency theo business key.

### 12.2. Boundary của Spring transaction

`@Transactional` tại application service dùng transaction manager của **RDS datasource**. Nó **không** đưa OSS, EventBridge hoặc FC vào cùng một transaction ACID.

~~~text
@Transactional:
  RDS insert/update                  → rollback được trong cùng datasource.
  OSS putObject                      → không rollback khi DB rollback.
  EventBridge PutEvents              → không rollback khi DB rollback.
~~~

Không đặt cả `OSSClient.putObject` và `jdbc.update` trong một `@Transactional` rồi nghĩ chúng atomic. Transaction có thể mở quá lâu khi đợi network, làm tăng lock contention; nên dùng **state machine + outbox / saga + reconciliation**.

## 13. EventBridge adapter và transactional outbox

EventBridge nhận sự kiện theo **CloudEvents 1.0**; dữ liệu phát được gửi qua **data API PutEvents**. Tài liệu EventBridge phân biệt **management APIs** (tạo bus/rule) với **data APIs** (phát event). Port cần nói chuyện bằng **event nghiệp vụ**, không lộ raw API transport:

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

**Các public types phải tách files đúng chuẩn Java**, snippet minh họa hợp đồng. `payloadJson` do ứng dụng tạo từ approved schema, không chứa bí mật hoặc PII không cần thiết; `eventId` phải ổn định trong retry.

### 13.1. Vì sao không publish trực tiếp trong transaction?

~~~mermaid
flowchart LR
  REQUEST["Create report"] --> DB["RDS transaction"]
  DB --> LEDGER["Report metadata + outbox row (atomic)"]
  LEDGER --> POLLER["Outbox relay worker"]
  POLLER --> EB["EventBridge PutEvents"]
  EB --> CONSUMER["Downstream consumer idempotent"]
~~~

Giả sử DB commit thành công nhưng EventBridge tạm thời 503: nếu use case gọi EventBridge trực tiếp rồi thất bại, business row đã tồn tại nhưng event không có. **Outbox** lưu event intent **cùng RDS transaction**; worker/relay lấy hàng pending, gửi EventBridge rồi đánh dấu delivered/acknowledged.

### 13.2. Outbox schema tham khảo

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

Relay có thể chạy bằng **SchedulerX**, ACK worker, Function Compute hoặc message pipeline phù hợp; nhưng cần **locking/leases** để hai workers không publish cùng lúc quá mức cần thiết. Dù lease, một worker có thể gửi thành công rồi mất ACK/DB update, nên **consumer phải dedup theo event ID**.

### 13.3. Producer/consumer semantics

| Bước | Thành công | Nếu thất bại |
| --- | --- | --- |
| Commit domain change + outbox | Dữ liệu và event intent cùng lưu | RDS rollback |
| Publish EventBridge | Bus chấp nhận event | Retry bounded, không xóa outbox |
| Mark outbox delivered | Trạng thái đã đồng bộ | Có thể publish trùng khi retry |
| Consumer handle event | Side effect idempotent | Dead-letter/retry, dedup |

**Không tuyên bố outbox tạo exactly-once delivery**. Nó giảm nguy cơ **mất sự kiện**, nhưng delivery thường mang **at-least-once semantics** đối với downstream. Khi source có event streaming từ RDS binlog/CDC, cần đánh giá một alternative và data contract tương ứng.

### 13.4. Điểm riêng của EventBridge

Tài liệu EventBridge **SDK for Java** phân biệt `eventbridge20200401` (management API) và `eventbridge-client` (data API), còn tài liệu **CloudEvents SDK 11/03/2026** mô tả HTTP binary/structured modes. **Không tự dùng management SDK cho `PutEvents` nếu SDK đó không có đúng operation/data transport**. Chọn method theo SDK/version thực, giữ client/signature logic trong `adapter.out.eventbridge`.

## 14. Cách triển khai use case đa dịch vụ không có 2PC

Một report phải ghi OSS rồi cập nhật RDS, nên không có một `@Transactional` bao trùm cả hai. Có ít nhất hai chiến lược:

| Chiến lược | Cách thực hiện | Đổi lại |
| --- | --- | --- |
| **Upload trước, DB metadata sau** | Ghi object immutable, DB mark ready, outbox | Nếu DB fail → orphan object phải dọn |
| **DB PENDING trước, upload sau** | Commit PENDING, upload, mark VERIFIED/PUBLISHED | Nếu upload fail → PENDING cleanup/retry |
| **Transactional outbox** | DB mutation + outbox, relay publish event | Eventual consistency, dedup |
| **Saga/compensation** | Mỗi hệ có bước và bù trừ | Compensation không đồng nghĩa rollback hoàn toàn |

### 14.1. State machine đề xuất

~~~text
NEW → PENDING_STORAGE → STORED → VERIFIED → PUBLISHED
          │               │          │
          └── FAILED ─────┴──────────┘
               │
               └→ RETRY_ELIGIBLE / MANUAL_REVIEW
~~~

Use case ghi `PENDING_STORAGE` với **business idempotency key**, adapter upload vào key không đổi, xác minh size/checksum, sau đó transaction đổi `VERIFIED` và thêm outbox `ReportPublished` trước khi publish pointer. **Không publish link trước verify**.

### 14.2. Tình huống crash giữa các bước

| Crash ở đâu? | Dữ liệu còn gì? | Recovery |
| --- | --- | --- |
| Trước RDS PENDING commit | Không có intent durable | Retry tạo pending |
| Sau PENDING trước OSS PUT | Pending record | Retry upload |
| Sau OSS PUT trước response | Object có thể đã có | HEAD/verify checksum/version |
| Sau OSS PUT trước DB STORED | Orphan tiềm năng | Reconcile object key với RDS |
| Sau DB VERIFIED trước outbox | Nếu same transaction không có khoảng này | Thiết kế cùng RDS tx |
| Sau EventBridge accepted trước mark delivered | Event đã phát nhưng outbox pending | Publish lại với cùng eventId; consumer dedup |

**Quy tắc:** một adapter có thể retry transport operation, nhưng **application state machine** mới quyết định side effect nào an toàn để lặp, bù trừ hoặc đòi manual review.

## 15. Chuẩn hóa lỗi: SDK exception không phải domain exception

Một adapter không nên chỉ `catch (Exception) → RuntimeException("Cloud error")`. Nhóm lỗi ổn định giúp application quyết định **retry, return 4xx, alert hoặc manual review**:

| Loại ứng dụng | Ví dụ từ Alibaba/RDS | Retry? | Hành động |
| --- | --- | --- | --- |
| `ResourceNotFound` | OSS `NoSuchKey`; query không có report | Không | 404 nếu resource trong scope |
| `PermissionDenied` | RAM `AccessDenied`, DB privilege denied | Không | 403/5xx tùy trust boundary; security alert |
| `InvalidExternalRequest` | Bucket name sai, malformed SDK API param | Không | Sửa code/config/input |
| `Throttled` | Cloud OpenAPI 429/throttling code | Có điều kiện | Backoff/jitter, rate-limit |
| `DependencyUnavailable` | 502/503, connection reset, DNS/network lỗi | Có điều kiện | Bounded retry và alert |
| `DeadlineExceeded` | Read/connect timeout | Có điều kiện | Nếu đã side effect, verify trước retry |
| `Conflict` | Conditional overwrite/version mismatch | Không mù quáng | Refetch/version reconciliation |
| `DataIntegrityFailure` | Checksum mismatch, wrong content | Không tự publish | Quarantine/repair |
| `UnknownOutcome` | Timeout sau upload/EventBridge publish | Không xác định | Readback/ledger/dedup |

### 15.1. Ví dụ application-level failure

~~~java
// file: application/error/DependencyUnavailable.java
package com.example.retail.application.error;

public final class DependencyUnavailable extends RuntimeException {
    public DependencyUnavailable(String operation, Throwable cause) {
        super(operation + " temporarily unavailable", cause);
    }
}
~~~

Adapter OSS/EventBridge/RDS nên map SDK-specific classes/codes sang **taxonomy có khả năng hành động**. Đừng **dịch `AccessDenied` thành `ResourceNotFound`** khi sự cố thực sự là thiếu quyền, trừ trường hợp intentional resource-hiding ở tầng **authorization controller**.

### 15.2. Alibaba SDK V2 OpenAPI exceptions

Tài liệu SDK V2 **Exception handling (04/06/2026)** phân biệt:

- `TeaException`: service trả **business error**; đọc error code, message, request ID/data.
- `TeaUnretryableException`: thường là network/retry exhausted, xem last request.
- Parameter validation errors xuất hiện trước khi request gửi.

OSS SDK V1 có `OSSException`/`ClientException`; OSS SDK V2 có model riêng, phải **dựa vào tài liệu và class version tương ứng**. Không viết `catch (OSSException)` của v1 bên cạnh `com.aliyun.sdk.service.oss2.OSSClient` rồi mong compile/đúng.

### 15.3. Không lộ chi tiết hạ tầng ra API response

~~~json
{
  "type": "https://api.example.test/problems/dependency-unavailable",
  "title": "Report storage temporarily unavailable",
  "status": 503,
  "correlationId": "req-demo-4f38"
}
~~~

Không trả bucket nội bộ, AccessKey, `x-oss-*` security metadata, full stack trace hoặc DB hostname cho end user. Server logs giữ request ID và technical detail đã redacted để SRE điều tra.

## 16. Quy tắc retry: phán đoán theo side effects, không theo HTTP method đơn thuần

| Tác vụ adapter | Mức độ retry-safe | Điều kiện |
| --- | --- | --- |
| OSS GetObject/HeadObject | Thường có thể retry transient | Read-only, giới hạn số attempts |
| OSS PutObject cùng key/content | Có thể | Không ghi đè khác content, versioning/storage cost |
| OSS DeleteObject | Chỉ khi nghiệp vụ/retention cho phép | Version ID/marker/WORM/idempotency |
| RDS `UPDATE ... WHERE status='PENDING'` | Có thể | Conditional transition, transaction |
| RDS `INSERT` với unique business key | Có thể | Conflict là already-processed khi payload khớp |
| EventBridge PutEvents | Có thể phát trùng | Cùng eventId, downstream dedup |
| FC invoke function tạo thanh toán | **Không** mù quáng | Business idempotency, check result |
| SDK call thiếu IAM quyền | Không | Fix role/policy |

### 16.1. Retry budget nhiều tầng

Giả sử Gateway/HTTP client retry **3 lần**, adapter SDK retry **3 lần**, outbox worker retry **5 lần**: một logical business operation có thể phát sinh tới **45 network attempts** trong tình huống xấu nếu không kiểm soát. Mỗi lớp cần **request deadline**, max attempts, exponential backoff/jitter, circuit breaker và concurrency limit. Tham số OSS Java V2 như `retryMaxAttempts`, `connectTimeout`, `readWriteTimeout` phải được chọn theo **latency budget** chứ không để mặc định không ai biết.

### 16.2. Không tạo nhiều retries cùng lúc khi RDS/OSS overload

Khi có 503/429:

1. Đọc `Retry-After`/service code nếu API hỗ trợ.
2. Giới hạn **max attempts** và **total elapsed time**.
3. Dùng **jitter** để tránh đồng loạt gửi lại sau 1 giây.
4. Dừng sớm khi client deadline đã hết.
5. Với outcome unknown, **truy vấn state** trước khi replay command.
6. Có dead-letter/manual review khi vượt budget.

## 17. Credentials và RAM role: dependency của adapter, không phải input nghiệp vụ

Tài liệu RAM/STS năm 2026 khuyến nghị **temporary credentials** thay root AccessKey lâu dài. Khi một RAM role được assume, STS trả **AccessKey ID, AccessKey secret và security token tạm thời** trong thời gian giới hạn; effective permissions bị chặn bởi role policy và session policy.

~~~mermaid
flowchart LR
  WORKER["Spring Boot ACK/ECS"] --> PROVIDER["Credential provider / auto refresh"]
  PROVIDER --> ROLE["RAM Role / STS / OIDC (RRSA)"]
  ROLE --> SDK["OSS / OpenAPI client"]
  SDK --> OSS["OSS report bucket"]
  SDK --> EB["EventBridge bus"]
~~~

### 17.1. Chọn identity theo môi trường

| Môi trường | Identity đề xuất | Lưu ý |
| --- | --- | --- |
| Local developer | SSO/temporary credential, RAM user giới hạn cho sandbox khi bắt buộc | Không dùng root AccessKey, không commit `.env` |
| ECS | **ECS instance RAM role** | Metadata credential provider/auto refresh, bảo vệ IMDS |
| ACK | **RRSA / OIDC role per ServiceAccount** | Pod-level least privilege; không dùng quyền node role quá rộng |
| FC | Role/permission integration theo FC model | Scope function-specific |
| CI/CD | Short-lived STS/OIDC federation | Không hardcode AccessKey pipeline |
| Cross-account | Role ARN + trust policy, scoped session policy | Kiểm account/Region/resource ARNs |

**Lưu ý OSS V2:** Role-based providers được mô tả là **extended support** khi dùng thêm `credentials-java` và `CredentialsProviderSupplier`; **không giả định `new EnvironmentVariableCredentialsProvider()` tự lấy RRSA/ECS role** nếu không cấu hình nguồn phù hợp. Ngược lại Alibaba **OpenAPI SDK V2** có thể khởi tạo `new com.aliyun.credentials.Client()` và gắn vào `Config`.

### 17.2. Java SDK V2 generic client với credentials chain

~~~java
// Dùng cho Alibaba Cloud OpenAPI SDK V2, không phải OSS SDK V2.
com.aliyun.credentials.Client credentials =
        new com.aliyun.credentials.Client();
com.aliyun.teaopenapi.models.Config config =
        new com.aliyun.teaopenapi.models.Config()
                .setCredential(credentials)
                .setEndpoint("ecs.cn-hangzhou.aliyuncs.com");

// Ví dụ tạo generated ECS client tương ứng API version:
// com.aliyun.ecs20140526.Client client = new
//     com.aliyun.ecs20140526.Client(config);
~~~

Đây là pattern theo [Alibaba SDK V2 Java documentation](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials). `ecs.cn-hangzhou.aliyuncs.com` chỉ là endpoint **ECS minh họa**, không dùng cho EventBridge/OSS. Khi chạy thật cần dependency `credentials-java`, `tea-openapi` và generated service SDK đúng API version. Default chain chỉ hoạt động khi một nguồn credentials tương ứng đã được provision.

### 17.3. Bridge role-based credentials sang OSS Java V2

Theo tài liệu **OSS SDK Java 2.0**, ý tưởng:

~~~java
// Pseudocode dựa trên OSS V2 CredentialsProviderSupplier + credentials-java.
// Những biến credentials/Config phải được cấu hình theo ECS/RRSA role thật.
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

Phải đọc [OSS Java 2.0 credential integration](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-sdk-for-java-2-0/) và [ACK RRSA authorization](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/authorization-overview/) cho **client version/Region và role type cụ thể**. Provider cần khả năng **refresh STS trước expiry**; cache static credential tự chế có thể làm tất cả requests 403 sau một giờ.

### 17.4. Least privilege và resource scoping

Ví dụ report writer chỉ cần `oss:PutObject`, `oss:GetObject` ở prefix **reports/prod/** của một bucket đã chọn; không cấp `oss:*` trên mọi buckets. Nếu cần event publishing, cho phép đúng event bus/operations tương ứng. **RAM trust policy** kiểm ai có quyền assume role; **access policy** kiểm role được làm gì; **bucket policy** còn có thể hạn chế thêm. Test denied cases như cố đọc bucket khác.

### 17.5. Secret rotation và incident

- Không bao giờ log AccessKey, STS token, signed URLs, DB password.
- Gắn correlation ID và **cloud request ID**, không log full signed HTTP headers.
- Khi credentials chain báo “unable to get credentials”, kiểm **role binding, OIDC token, trust policy, endpoint** trước.
- Khi 403 AccessDenied, đừng “fix” bằng root keys; xem **effective policies, resource ARN, action, Region/namespace**, ActionTrail nếu cần.
- Tách dev/prod roles để không dùng nhầm bucket production từ local tests.

## 18. Endpoint, Region, DNS và VPC kết nối Java adapters

| Adapter | Endpoint/connection | Sai lầm thường gặp |
| --- | --- | --- |
| OSS Java V2 | `region`, OSS public/internal/CNAME endpoint | Bucket ở Region khác; dùng public endpoint khi cần private |
| RDS MySQL | JDBC URL, port 3306 tùy instance, whitelist/SG | Dùng public RDS bất đắc dĩ, mở whitelist cả Internet |
| EventBridge | Data endpoint PutEvents theo Region/bus | Nhầm management endpoint/data endpoint |
| FC | Function-specific invoke endpoint/version | Gọi nhầm alias/version, thiếu invoke role |
| SLS | Project/Logstore Region endpoint | Logs không về đúng Region hoặc tạo phí egress |
| Tair/Redis | Private host/port/TLS/auth | Không có VPC route hoặc dùng connection pool sai |
| ACK internal services | K8s Service DNS, mesh/ALB/gateway | Gọi trực tiếp Pod IP không ổn định |

### 18.1. OSS mainland CNAME restriction

Theo OSS Quick Start cập nhật 12/10/2026, từ **20/03/2025**, **người dùng OSS mới** truy cập data APIs trên buckets thuộc **Region Trung Quốc đại lục** có những hạn chế dùng **default public endpoints**, và cần CNAME tùy trường hợp được công bố. Không coi endpoint mặc định từ Region luôn đủ ở mọi account/Region; kiểm chính sách và bind certificate khi dùng HTTPS custom domain.

### 18.2. Sơ đồ mạng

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

**Private endpoint không tự bảo đảm permission**. Với cross-VPC hay khác Region, cần route/DNS, VPC/SG/NetworkPolicy và có thể phát sinh inter-region/egress charges. Không đưa **exact private IP** vào application core; cấu hình DNS có kiểm soát để thay tài nguyên dễ dàng.

## 19. Kiểm thử application service mà không có cloud: Fake adapters

Một lợi thế chính của ports-and-adapters là **business tests chạy bằng memory**, không cần Account/Bucket/RDS thật. Fake phải tuân hợp đồng mà production adapter hứa, không chỉ trả dữ liệu giả ngẫu nhiên.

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

Fake này phù hợp **unit tests cho use case**, chưa mô phỏng OSS versioning, 403, latency, eventual operations hoặc STS expiry. Nếu production adapter đổi từ “overwrite” sang “reject existing”, **fake cũng phải đổi contract semantics**; không để unit tests xanh nhưng adapter thật khác.

### 19.1. Test hợp đồng port

Một abstract contract test hoặc test harness dùng cho cả **in-memory fake** lẫn **OSS sandbox adapter**:

| Test | Input | Kỳ vọng |
| --- | --- | --- |
| Save/read round-trip | CSV UTF-8 nhỏ | Read lại cùng nội dung |
| Report ID khác | Hai IDs | Hai references không đụng nhau |
| Save cùng ID/same content | Cùng command | Theo overwrite policy đã duyệt |
| Save cùng ID/different content | Hai CSV khác | Reject hoặc version theo contract |
| Read missing reference | Không tồn tại | Empty/NotFound theo contract |
| Read wrong tenant | Caller tenant khác | Bị ngăn ở use case, không chạm SDK |
| Oversize content | File quá giới hạn | Validation/cấu hình đúng |
| Transient failure | Adapter giả lập timeout | Ứng dụng giữ state pending, retry-safe |

**Không ép sandbox contract test chạy khi chưa được phép**. Unit fake tests kiểm logic và state machine; sandbox tests kiểm SDK/bucket/network thực, từ đó phát hiện khác biệt.

### 19.2. Inject lỗi có kiểm soát

~~~java
// Fake bọc delegate và gây lỗi một lần để test recovery path.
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

**Đây là fake test đơn luồng**; nếu concurrency tests, dùng `AtomicBoolean` để fault injection không race. Có thể tạo **timeout-after-write fake**: delegate save thành công rồi throw để mô phỏng lost response. Đây là test quan trọng hơn case “thất bại trước upload” vì tác động nghiệp vụ đã xảy ra.

## 20. Ví dụ unit test JUnit 5 cho port fake

~~~java
// package/import tương ứng các source files ở mục 5 và 19.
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

Đây là hai **unit tests minh họa**, cần JUnit Jupiter dependency và imports từ package ứng dụng. Không gọi cloud, không cần credentials và không tạo bucket. Đừng kiểm hành vi OSS thật bằng cách mock tất cả SDK exceptions rồi cho rằng runtime credentials/endpoint đã được kiểm chứng.

## 21. Contract tests cho adapter thật: khi nào cần sandbox?

Một **adapter contract test** cần kiểm những điều fake không thể mô phỏng đáng tin:

1. SDK version có đúng class/method/serialization.
2. Credentials chain/STS token auto refresh hoạt động qua vòng đời dài.
3. Region/endpoint/DNS/VPC/SG đúng.
4. Request signing, timeouts và HTTP connection reuse.
5. Bucket ACL/policy/prefix permissions và denied cases.
6. Behavior `PutObject`/`GetObject`/`NoSuchKey`, optional versioning.
7. Character encoding, MIME type, checksum và content length.
8. Concurrent writes và conditional overwrite semantics.
9. Client close và leaked response streams.
10. Log redaction, request IDs và estimated billing.

### 21.1. Tách môi trường kiểm thử

| Loại test | Cloud thật? | Chạy khi |
| --- | --- | --- |
| Domain/use-case unit | Không | Mỗi commit |
| Fake adapter contract | Không | Mỗi commit |
| SDK adapter unit mock | Không | Mỗi commit, tránh mock quá chi tiết |
| OSS/RDS sandbox integration | Có | PR/nightly, chỉ khi có quyền |
| Multi-service failure test | Có/sandbox controlled | Trước release, có quota/budget |
| Production smoke | Có nhưng read-only/minimal | Sau change approval |
| Production destructive test | Không mặc định | Chỉ theo procedure đặc biệt |

### 21.2. Nên test ở tầng nào?

**Business invariants** như “không tạo báo cáo cho tenant khác” thuộc use case/domain test; **SDK request signing, timeout, correct endpoint** thuộc adapter integration tests; **WAF/ALB/API Gateway routing** thuộc end-to-end tests. Đừng nhồi toàn bộ vào `@SpringBootTest` khiến unit suite mất 10 phút và yêu cầu AccessKey trên developer laptop.

## 22. Java/SDK dependency governance và binary compatibility

SDK của Alibaba Cloud có nhiều modules và transitive dependencies: `credentials-java`, `tea-openapi`, `tea`, Jackson, HTTP transport, OSS V2 và service-specific generated clients. Nếu BOM/maven conflict chọn sai version có thể gây:

- `NoSuchMethodError` / `NoSuchFieldError` lúc runtime.
- `ClassNotFoundException` do thiếu module.
- `TeaException` mapping thay đổi hoặc generated `models` signature khác.
- Credential provider không đọc role/OIDC như mong đợi.
- Logging bridge và SLF4J binding xung đột.

### 22.1. Dependency rules

~~~xml
<!-- Chỉ minh họa một phần pom.xml; versions cần được pin trong project. -->
<dependencyManagement>
    <dependencies>
        <!-- Quản lý phiên bản SDK và transitive libs theo BOM/version catalog
             đã được tổ chức kiểm thử. -->
    </dependencies>
</dependencyManagement>
~~~

**Không mặc định có một Alibaba SDK BOM bao phủ mọi service/product**. Cần xem Maven Central, dependency trees và generated SDK requirements trước khi khóa versions; với Gradle có `dependencyInsight`, nhưng bài này không yêu cầu chạy build/test trên workspace.

### 22.2. Upgrade procedure

1. Xác định **SDK family**: OSS Java V1/V2 hay OpenAPI Java SDK V2.
2. Ghi version cũ/mới, Java runtime và Spring Boot compatibility.
3. Quét dependency tree, CVE/license và binary conflicts.
4. Chạy unit/contract tests với fake.
5. Chạy sandbox adapter tests (STS expiry, NoSuchKey, slow response, rate limit).
6. Canary một worker/backend có release/rollback plan.
7. Quan sát 403, 5xx, p95/p99 latency, retries, connection pools và costs.
8. Không xóa adapter cũ khi còn clients/workflows dùng đường code đó.

**Sở hữu adapter** giúp đổi SDK implementation mà không thay use case signature. Tuy vậy nếu provider semantics đổi (ví dụ versioning, consistency, event ordering), contract application phải được cập nhật có chủ đích, không thể giấu một cách an toàn.

## 23. Kiểm soát timeout, connection pool và resource lifecycle

| Tầng | Timeout/budget | Owner |
| --- | --- | --- |
| Client/API Gateway | Total HTTP request deadline | API owner |
| Application use case | Business deadline/cancellation | Application service |
| OSS adapter | Connect/readWrite timeout, retry max, stream close | OSS adapter |
| RDS adapter | JDBC connection pool wait, query timeout, transaction timeout | Repository/platform |
| EventBridge adapter | Connect/read timeout, publisher retry | Event adapter |
| Outbox relay | Job lease/attempt budget/nextAttemptAt | Worker scheduler |

### 23.1. Tránh timeout “lồng nhau vô hạn”

~~~text
REST client total deadline: 5 s (giả định)
  → use case deadline:      4.5 s
     → OSS connect:         1.0 s
     → OSS read/write:      2.0 s
     → RDS transaction:     0.5 s
     → reserve for overhead and recovery decision.
~~~

Chỉ minh họa **budgeting**, không nói các thao tác bắt buộc diễn ra tuần tự hoặc có thể hoàn tất trong 4.5s. Nếu tạo report mất 3 phút, cần API bất đồng bộ trả `202 Accepted + jobId`, worker lưu state và query status, không giữ HTTP connection 3 phút.

### 23.2. Connection pool vs cloud quota

- HikariCP 12 connections mỗi Pod × 8 Pods ≈ 96 connections **chưa kể** migration/admin/backup/other microservices.
- OSS SDK HTTP pool/threads phải close và sử dụng lại; số connections không nên vượt outbound NAT/VPC quotas.
- EventBridge API rate limits và retry storm có thể nhân throughput.
- Với WebFlux/reactive, không chặn Netty event loop bằng SDK synchronous call; dùng bounded scheduler/thread hoặc async SDK hỗ trợ.

### 23.3. Ghi nhận API latency từ caller

Measure **queue wait, connect time, SDK retries, transfer duration và end-to-end duration**. Một operation 5s có thể đã retry 3 lần; logging chỉ lần cuối che tín hiệu overload. Đừng log toàn bộ payload để “debug hiệu năng”.

## 24. Observability xuyên các adapters

Một request tạo báo cáo qua REST → application → OSS → RDS → EventBridge cần **correlation**:

~~~mermaid
flowchart LR
  REQUEST["HTTP correlationId / traceId"] --> APP["Application use case span"]
  APP --> OSS["OSS adapter: putObject span"]
  APP --> RDS["RDS adapter: metadata span"]
  RDS --> OUT["Outbox record carries eventId/correlationId"]
  OUT --> EB["EventBridge publisher span"]
  EB --> WORKER["Consumer span keyed by eventId"]
~~~

### 24.1. Log record tối thiểu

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

Đây là **JSON mẫu**, không phải field names Alibaba SDK bảo đảm. Với `requestId`, lấy **request ID thực từ response/exception SDK** theo product API khi có, không tạo một request ID giả rồi bảo là từ provider.

### 24.2. Metrics cần có

| Metric | Vì sao |
| --- | --- |
| `adapter_requests_total{operation,result}` | Tỷ lệ thành công/lỗi |
| `adapter_latency_seconds{operation}` p95/p99 | SLO và retry impact |
| `cloud_throttled_total` | Quota exhausted |
| `credential_refresh_failure_total` | STS/RRSA outage/rotation |
| `outbox_pending_age_seconds` | Event delivery delay |
| `reports_pending_storage` | Orphan/failed uploads |
| `report_verify_mismatch_total` | Data integrity |
| `sdk_connection_pool_pending` | Saturation/network |
| `storage_bytes_written` | OSS billing/FinOps |

**Tránh cardinality nổ**: không đưa `orderId`, object key, request ID, raw tenant ID vào **metric labels**. Log/trace context có policy riêng và redaction/retention.

### 24.3. SLS/ARMS và ActionTrail

- **Simple Log Service (SLS):** ứng dụng/SDK structured logs theo data retention, mask PII và credentials.
- **Application Real-Time Monitoring Service (ARMS):** traces/metrics JVM, RDS/HTTP spans theo instrumentation.
- **ActionTrail:** audit **control-plane actions** như thay IAM policy/OSS bucket config phù hợp product coverage; **không coi ActionTrail tự ghi mọi từng-object data PUT/GET** nếu không có data event support được bật.
- **CloudMonitor:** service metrics/alerts về OSS/RDS/FC; đối chiếu với application metrics.

### 24.4. Cảnh báo và runbook

Alert theo **symptom và business impact**: `AccessDenied` đột ngột sau role rotation, OSS errors 5xx, RDS pool exhausted, pending outbox quá SLA, report checksum mismatch, STS refresh failures. Có owner/Region/correlationId và runbook cụ thể, tránh spam alert cho mọi successful PUT.

## 25. Security-by-design: ranh giới tin cậy của ports và adapters

Một port không thay cơ chế kiểm quyền. Để lưu báo cáo tenant A, lớp application phải kiểm caller có quyền tenant A **trước** khi gọi adapter, đồng thời SDK identity chỉ có **least privilege** trên bucket/prefix được phân bổ.

~~~mermaid
flowchart TB
  USER["Authenticated user/worker"] --> AUTH["Application authorization"]
  AUTH --> UC["Use case business validation"]
  UC --> PORT["ReportStorage port"]
  PORT --> SDK["OSS adapter + RAM role"]
  SDK --> OSS["Private bucket / prefix policy"]
~~~

### 25.1. Ba lớp quyền độc lập

| Lớp | Quyết định | Không thay thế |
| --- | --- | --- |
| HTTP/JWT/Spring Security | Người gọi có identity/role hợp lệ | Tenant/resource ownership |
| Application/domain ACL | Người gọi được xem/tạo report cụ thể | RAM access tới OSS |
| RAM/OSS policy | Workload chỉ truy cập bucket/prefix cho phép | Chính sách business tenant |

Nếu cấp RAM role `oss:*` cho mọi buckets, bug ở `tenantId` có thể đọc chéo tenant. Nếu chỉ dựa vào IAM prefix nhưng API cho user tùy ý gán `tenantRef`, user vẫn có thể lợi dụng prefix cùng role của ứng dụng. Cả **business ACL** và **cloud resource policy** đều cần.

### 25.2. Input validation và key/path injection

- Không nhận object key/path trực tiếp từ API public rồi nối vào bucket.
- Giới hạn content type, kích thước, file extension và charset, không tin header client đơn thuần.
- Không dùng `..`, slash hoặc `${...}` từ user để tạo key động mà không có allowlist.
- Dùng opaque UUID/storage ID và mapping trong RDS; tránh PII trong object key.
- Nếu URL được signed cho GET, **không log query** và chỉ cấp sau kiểm quyền.
- Nếu xử lý CSV/Excel export, bảo vệ **CSV formula injection** (`=`, `+`, `-`, `@`) khi dữ liệu người dùng được mở bằng spreadsheet app.

### 25.3. Encrypt-at-rest và data lifecycle

OSS hỗ trợ encryption/storage classes/lifecycle/versioning, RDS có encryption/backup/PITR theo configuration. **Adapter không nên tự tắt encryption**, ghi object public hoặc rút ngắn retention để pass test. Data classification, **residency Region**, legal hold và deletion policies thuộc governance. Một `deleteReport` port cần mô tả **business delete** khác với **physical purge all versions/backups**.

### 25.4. Endpoint SSRF

Không truyền arbitrary endpoint do HTTP client cung cấp vào `OSSClient.newBuilder().endpoint(...)` hoặc generic OpenAPI `Config.setEndpoint(...)`. URL/endpoint phải được allowlist bởi deployment config. Nếu adapter nhận URL động, attacker có thể tạo **SSRF** tới IMDS/ECS metadata hoặc nội bộ; bảo vệ network egress và DNS, không chỉ regex ở request body.

## 26. Di chuyển adapter mà không phá hợp đồng ứng dụng

Ví dụ tổ chức đang dùng OSS Java SDK V1 trong `LegacyOssReportStorage` và muốn thay bằng V2:

| Thành phần | Có cần đổi? | Tại sao |
| --- | --- | --- |
| `GenerateSalesReport` | Không nếu business semantics giữ | Chỉ thấy `ReportStorage` |
| `ReportStorage` port | Không, trừ capability thay đổi | Port ổn định |
| Domain `ReportId` | Không | Không biết SDK |
| REST Controller | Không | Inbound không phụ thuộc SDK |
| `LegacyOssReportStorage` | Thay/giữ làm fallback | SDK V1 |
| `AlibabaOssReportStorage` | Mới | SDK V2 |
| Spring configuration | Có | Credentials/client/beans |
| Adapter contract tests | Chạy lại | Request signs, endpoint, versioning/errors |
| Operational runbook | Cập nhật | Metrics/exception classes/rollback |

### 26.1. Chiến lược strangler/dual-read

1. Tạo V2 adapter song song với V1 nhưng **không bật cùng lúc write cho cùng key** vô chủ đích.
2. Dùng port contract tests với fake + V1 + V2 sandbox, so round-trip, latency, error mapping.
3. Deploy V2 đọc trước hoặc canary writes trên **prefix sandbox** riêng, có monitoring.
4. Test **STS refresh**, `AccessDenied`, NoSuchKey, timeout-after-write, checksum/versioning.
5. Chuyển write traffic khi backend/SDK đạt SLO; rollback bằng configuration.
6. Không xóa dữ liệu object đã ghi bằng V2 khi rollback application code; dữ liệu có lifecycle riêng.

### 26.2. Capability-based interfaces

Nếu OSS adapter hỗ trợ **presigned URL** nhưng local adapter không, không buộc mọi `ReportStorage` có 30 method. Tách `ReportStorage`, `ReportDownloadLinkIssuer`, `ReportRetentionManager` theo use case và requirement; mỗi capability có contract/permissions riêng. Điều này tránh **Interface Segregation Principle** bị vi phạm bởi adapter phải ném `UnsupportedOperationException` cho nửa methods.

### 26.3. Không cố “cloud agnostic” ảo

Một domain cần **OSS WORM/immutability** có thể không chuyển sang local/S3 đơn giản mà giữ hoàn toàn semantics. Adapter abstraction giúp **kiểm soát coupling**, không chứng minh vendor independence tuyệt đối. Ghi rõ required capabilities và tests trước khi thay provider.

## 27. Khi nào nên gom nhiều cloud APIs vào một adapter?

| Thiết kế | Phù hợp | Rủi ro |
| --- | --- | --- |
| Một `ReportStorage` adapter OSS | Tính năng lưu trữ báo cáo | Hợp đồng rõ, dễ test |
| Một `MessagePublisher` adapter EventBridge | Phát event | Retry semantics tách |
| Một `CustomerRepository` adapter RDS | Query dữ liệu domain | Kiểm transaction |
| Một `AlibabaCloudService` adapter cho mọi APIs | Chỉ khi xây SDK platform library thuần kỹ thuật | Coupling và thiếu business semantics |
| Một `ReportWorkflowAdapter` gọi OSS+RDS+EventBridge | Có thể trong **anti-corruption layer** đặc biệt | Che mất transaction boundaries và retry |

Ứng dụng nên orchestration qua **use case**, còn adapter mỗi loại có trách nhiệm hẹp. Với một API vendor rất phức tạp, anti-corruption adapter có thể gom nhiều SDK calls **nhưng phải giữ một contract nghiệp vụ** và khai báo rõ transactional semantics.

## 28. FinOps: interface tốt giúp đo và giảm cloud costs

Cost của một use case “Generate report” không chỉ là tiền OSS storage:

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

### 28.1. Ví dụ tính tải

Giả định mỗi ngày tạo 40.000 báo cáo nhỏ (mỗi file **250 KiB**), 2 lần đọc trung bình:

\[
\text{Data uploaded/day} =
40{,}000 \times 250\ \text{KiB} \approx 9.54\ \text{GiB}.
\]

Nếu mỗi report có 2 GET thì khoảng **80.000 GET/day**; nếu chỉ 1% requests retry PUT ngoài dự kiến, có thể có thêm khoảng **400 PUT requests/day** và nếu bucket bật versioning có thể sinh thêm noncurrent versions. **Đó là khối lượng ước tính, không phải bill**: phí theo Region, object class, billing method, transfer path và minimum duration hiện hành.

### 28.2. Adapter metrics giúp tính cost per outcome

Đặt:

\[
\text{cost per verified report}
=\frac{\text{cloud cost attributed to report workflow}}
{\text{number of reports verified and published}}.
\]

Không tính chỉ `PUT success` vì report có thể fail validation và trở thành orphan. Phân chia chi phí theo business outcome giúp phát hiện retry storm, upload files quá lớn, duplicate event và cache miss.

### 28.3. Các phương án tối ưu

- Gộp file/part size hợp lý, tránh 1 object cho mỗi row.
- Dùng **batch/keyset pagination** trên RDS, tránh full scan mỗi request.
- Giảm cross-Region traffic, chọn internal endpoints khi hợp lệ.
- Dọn **orphan uploads** bằng job có dry-run/approval, không xóa prefixes rộng.
- Dùng event-driven chỉ khi có event, tránh poll EventBridge liên tục.
- Tối ưu retry budget và streaming memory để giảm ECS/ACK replicas.
- Bật log sampling nhưng vẫn giữ error/audit signal cần thiết.

### 28.4. Tối ưu có thể làm sai nghiệp vụ

Chuyển OSS sang Deep Cold chỉ vì giá/GB thấp có thể làm RTO retrieval không đáp ứng; rút SLS retention gây mất audit; tắt versioning/WORM sai policy có thể trái compliance. FinOps phải **đo tổng chi phí nhưng giữ các business/security constraints**.

## 29. Checklist kiến trúc trước khi merge PR

### 29.1. Hợp đồng và dependency

- [ ] Ports do application/domain sở hữu, đặt tên theo **business capability**.
- [ ] Core không import `com.aliyun.*`, `com.mysql.*`, `JdbcTemplate`, HTTP transport.
- [ ] Use case có validation và authorization theo tenant/actor.
- [ ] Port nói rõ success/not-found/conflict/unknown outcome.
- [ ] Các exceptions SDK được map sang application errors nhất quán.
- [ ] Không bọc cả một SDK 200 methods vào một interface chung.
- [ ] Định nghĩa rõ idempotency key và expected overwrite/version semantics.

### 29.2. SDK, credential và mạng

- [ ] Đã phân biệt OSS Java SDK V2 với OpenAPI SDK V2; dependencies phù hợp.
- [ ] SDK version pin trong dependency management, kiểm transitive collisions.
- [ ] Client reuse/close, timeout/retry config, SDK metadata logging an toàn.
- [ ] ECS/ACK dùng RAM role/STS/RRSA với credential refresh và least privilege.
- [ ] Không có root AccessKey/STS token/HMAC secret trong code/log/config commit.
- [ ] Region/endpoint/VPC/SG/NetworkPolicy và CNAME/HTTPS nếu cần được kiểm.
- [ ] OSS bucket private, prefix scope, server-side encryption và retention theo policy.
- [ ] RDS DB account có quyền bảng/query cần thiết, connection pool sizing.

### 29.3. Nhất quán dữ liệu

- [ ] `@Transactional` chỉ bao phủ RDS datasource, không giả rollback OSS/EB.
- [ ] Workflow nhiều resources có state machine, orphan cleanup và reconciliation.
- [ ] Outbox được ghi cùng transaction với domain change.
- [ ] Publisher/consumer xử lý duplicate events bằng event ID.
- [ ] Timeouts after effects có readback và không tự replay vô hạn.
- [ ] Report checksum/size/content version được verify trước publish.

### 29.4. Test, monitoring và vận hành

- [ ] Có unit tests với fake ports, fail-before-write và fail-after-write.
- [ ] Có sandbox adapter contract tests (SDK + STS + endpoint + permissions).
- [ ] Có integration tests từ controller/job tới application + adapters.
- [ ] Metrics latencies/errors/throttling/credential refresh/outbox lag.
- [ ] Logs/traces dùng correlation ID, mask PII/AccessKeys, SLS retention phù hợp.
- [ ] Runbook cho AccessDenied/NoSuchKey, timeout, 429, NoSuchMethodError, DB pool exhaustion.
- [ ] Có cost allocation/budget và cleanup plan cho sandbox.
- [ ] Production changes có owner, approval và rollback, không cần mở admin toàn account.

## 30. Lab 1: vẽ dependency diagram và viết port không cần cloud

**Mục tiêu:** người học tách một controller Java “all-in-one” thành **application port, use case, outbound adapters**. Lab chỉ cần IDE/giấy, không đăng nhập Alibaba Cloud.

### 30.1. Bài toán

Ứng dụng cần nhận yêu cầu xuất báo cáo đơn hàng `reportDate=2026-11-28`, lấy dữ liệu từ RDS, ghi CSV lên OSS, phát event `ReportReady` sau khi báo cáo hợp lệ. Yêu cầu:

- Chỉ chủ tài khoản/tenant được xuất report của mình.
- Gọi cùng `idempotencyKey` không tạo hai logical reports.
- Không publish event nếu upload thất bại hoặc checksum không khớp.
- API trả `202 + reportId`, client gọi `GET /reports/{id}` để theo dõi.
- Core không import class nào từ Alibaba SDK hoặc Spring JDBC.

### 30.2. Bài thực hành

1. Vẽ **ports-and-adapters diagram** với `GenerateReportUseCase`, `ReportRepository`, `ReportStorage`, `Outbox`.
2. Định nghĩa `ReportId`, `BusinessDate`, `ReportStatus` và exception taxonomy.
3. Tạo 4 source interfaces/records; tuyệt đối không dùng `OSSClient` trong chữ ký.
4. Viết một fake `InMemoryReportStorage`, một fake repository lưu vào map.
5. Viết unit test “cùng businessDate và idempotencyKey” trả cùng logical report.
6. Viết test “caller tenant A xin report tenant B” bị chặn **trước khi adapter được gọi**.
7. Thêm operation `getReportStatus` và `ReportRef` opaque.
8. Review khi thay OSS bằng local adapter, **có phải sửa use case không**?

### 30.3. Kết quả mong đợi

| Artifact | Pass condition |
| --- | --- |
| Diagram | Dependency arrows hướng từ adapters vào core |
| Ports | Business vocabulary, typed data/error semantics |
| Unit tests | Không cần AWS/Alibaba/local credentials |
| Authorization | Không dựa vào caller-supplied tenant ID |
| Idempotency | Retry cùng request không sinh báo cáo logic mới |
| Event publishing | Outbox intent tạo sau data state hợp lệ |

## 31. Lab 2: OSS Java SDK V2 sandbox adapter

**Mục tiêu:** chạy adapter trong bucket **sandbox private riêng**, chỉ khi tài khoản đã được cấp budget/quyền. Không dùng production bucket, không mở public-read.

### 31.1. Chuẩn bị

1. Tạo/được cấp **bucket sandbox** đúng Region hỗ trợ SDK V2 và IAM policy scoped prefix `reports/lab/`.
2. Provision **RAM role/STS/RRSA** theo hạ tầng lab; nếu dùng environment credentials cho thử nghiệm, dùng RAM user sandbox quyền tối thiểu.
3. Pin dependency `alibabacloud-oss-v2` theo version đã kiểm thử.
4. Tạo `OSSClient` một lần với Region và provider đúng, HTTPS mặc định.
5. Với mainland Region/new OSS users, kiểm **CNAME/endpoint policy**; ưu tiên nơi có điều kiện lab đơn giản và hợp pháp.
6. Đặt bucket trong configuration, không trong domain model.

### 31.2. Thử nghiệm

~~~java
// Đây là fragment của một test có quyền trên bucket sandbox.
ReportId reportId = new ReportId(java.util.UUID.randomUUID());
StoredReport ref = storage.saveCsv(
    reportId, "orderId,totalMinorUnits\nlab-1,100000\n");
String csv = storage.readCsv(ref).orElseThrow();
if (!csv.contains("lab-1")) {
    throw new IllegalStateException("Unexpected CSV payload");
}
~~~

Với `AlibabaOssReportStorage` ở mục 9, key được tạo dưới prefix `reports/{uuid}/sales.csv`; nếu muốn test IAM prefix `reports/lab/`, **phải điều chỉnh key strategy trong adapter config/test**, không cấp thêm `oss:*` chỉ để thử. Không ép domain/client nhận arbitrary prefix để lách policy.

### 31.3. Negative tests

| Test | Kỳ vọng |
| --- | --- |
| OSS credentials sai | Adapter báo auth/permission failure |
| Role chỉ được GET, cố PUT | Denied; không tự escalates |
| Bucket khác Region | Endpoint error/signed request failure cần điều tra |
| Get key không tồn tại | NotFound mapping, không cùng loại với AccessDenied |
| File 70 KiB | Small CSV adapter reject; streaming adapter mới dùng được |
| Timeout sau PUT | Không tin object chưa tồn tại; HEAD/verify |
| Repeated PUT same key | Kiểm overwrite/versioning behavior |
| SDK close quá sớm | Test phát hiện resource lifecycle lỗi |

### 31.4. Cleanup an toàn

Khi lab xong, dọn **đúng prefix sandbox đã xác nhận**, kiểm versioning/WORM và object inventory trước khi xóa. Không xóa bucket hay prefix rộng của nhóm khác. Ghi số PUT/GET, storage bytes và estimated charges. Nếu có WORM/legal hold không thử bypass.

## 32. Lab 3: RDS/JDBC adapter và outbox không double publish

**Mục tiêu:** hiểu RDS transaction boundary và lỗi dual-write. Lab có thể dùng MySQL local/isolated sandbox theo quyền; **không tạo/xóa bảng production**.

### 32.1. Schema logic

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

Schema trên chỉ là **lab minh họa**: nếu một tenant được phép tạo **nhiều report versions mỗi ngày**, unique key cần thêm version/input hash, không dùng `uq_tenant_day` làm quy tắc toàn hệ.

### 32.2. Bài tập transaction

1. Tạo report ở trạng thái `PENDING_STORAGE` bằng unique business key.
2. Fake OSS upload thành công, application verify checksum và cập nhật report `VERIFIED`.
3. Trong **cùng RDS transaction** thực hiện conditional `UPDATE` và `INSERT outbox(eventId)`.
4. Mô phỏng DB rollback: cả report state update và outbox insert phải rollback.
5. Giả lập relay gọi EventBridge trả 503 rồi retry với **same eventId**.
6. Giả lập EventBridge accepted nhưng relay crash trước mark delivered, sau restart gửi lại; consumer **dedup**.
7. Query data và chứng minh không xuất hiện duplicate logical reports/events trên business key.
8. So sánh với cách gọi EventBridge trực tiếp trong `@Transactional`, chỉ ra race window.

### 32.3. Expected outcomes

| Failure point | RDS state | Event state | Next action |
| --- | --- | --- | --- |
| Trước commit report | No durable report | No event | Retry request |
| Sau report pending | Pending | No publish | Retry upload |
| Sau OSS PUT before DB update | Pending + object possibly present | No publish | Verify/reconcile object |
| Sau DB report verified+outbox commit | Verified | Outbox pending | Relay publish |
| EventBridge 503 | Verified | Outbox pending/retry | Backoff |
| EventBridge accepted, DB mark failed | Verified | May be duplicated on replay | Consumer event ID dedup |

## 33. Lab 4: Fault injection và typed error mapping

**Mục tiêu:** kiểm các trạng thái **failed-before-effect** và **failed-after-effect**, đảm bảo không publish báo cáo sai.

### 33.1. Các fault cases

| Case | Mô phỏng bằng fake adapter | Ứng dụng phải làm |
| --- | --- | --- |
| F1 | Throw trước lưu OSS | Giữ PENDING/FAILED, không publish |
| F2 | Lưu OSS thành công rồi timeout | Readback/verify trước retry |
| F3 | OSS `NoSuchKey` | NotFound đúng scope |
| F4 | OSS `AccessDenied` | Permission error + alert |
| F5 | RDS `DuplicateKeyException` | Return prior result nếu idempotency key/payload khớp |
| F6 | RDS deadlock | Bounded retry transaction, không duplicate event |
| F7 | EventBridge 429 | Backoff/jitter, outbox pending |
| F8 | EventBridge accepted rồi mất ACK | Retry same event ID, downstream dedup |
| F9 | Checksum mismatch | Reject PUBLISHED, mark manual review |
| F10 | STS token expired | Provider refresh/alert, không dùng root key |
| F11 | SDK client closed trước call | Config bug, không vô hạn retry |
| F12 | Network DNS resolution failure | Check endpoint/VPC, bounded policy |

### 33.2. Test độc lập

1. Không cần Alibaba account để chạy F1/F2/F5/F8 qua fakes.
2. Kiểm request handler trả status/correlationId phù hợp, không raw secret/stack trace.
3. Kiểm report state transition **chỉ khi điều kiện đủ** và test concurrent request.
4. Đo số lần adapter method được gọi; không để retry storm làm vài trăm attempts.
5. Ghi expected `Status`, `Retryable`, `BusinessEffectKnown/Unknown`.
6. Khi chạy sandbox faults, dùng bucket/prefix giả riêng và có approval, không chủ động gây service-wide outage.

### 33.3. Tiêu chí quan trọng

Một test “SDK exception được catch” **chưa đủ**. Phải chứng minh **lỗi sau commit vẫn không dẫn tới một logical side effect thứ hai** và state machine có thể phục hồi sau crash.

## 34. Lab 5: Migration OSS SDK V1 sang V2

**Mục tiêu:** bảo đảm việc đổi SDK chỉ ảnh hưởng adapter/config, không đổi `GenerateSalesReport`.

### 34.1. Checklist

1. Tạo `ReportStorage` contract như mục 5; giữ stable.
2. V1 adapter dùng `com.aliyun.oss.OSS/OSSClientBuilder`.
3. V2 adapter dùng `com.aliyun.sdk.service.oss2.OSSClient`.
4. Gắn explicit profiles/beans để chỉ một implementation được active.
5. Chạy cùng unit/contract test suite cho cả hai.
6. So response/status/NoSuchKey/AccessDenied/stream close/cert signing.
7. Kiểm V2 credential bridge khi chạy RRSA/ECS role, nhất là refresh sau STS expiry.
8. Chạy canary sandbox prefix và so checksum/latency/cost.
9. Chuẩn bị rollback config không mất metadata hoặc overwrite data.

### 34.2. Câu hỏi kiểm kiến trúc

| Tình huống | Có đổi application core? |
| --- | --- |
| `OSSClientBuilder` thay bằng `OSSClient.newBuilder()` | **Không** |
| Cần dùng RRSA credentials provider | Không, chỉ composition root/adapter |
| Đổi bucket/Region khi deploy | Thường không, chỉ config/data residency review |
| Thay error taxonomy của port | Có, nếu contract semantics đổi |
| Chuyển từ String CSV sang multipart streaming | Có thể cần cập nhật port **vì capability thay đổi** |
| Dữ liệu phải WORM/legal hold trong 7 năm | Policy/port capability cần thiết kế rõ, không giấu |

## 35. Lab 6: thiết kế hoàn chỉnh hệ báo cáo với Spring Boot trên ACK

**Mục tiêu:** tạo một kiến trúc có thể review và kiểm thử trước khi cấu hình cloud thật.

### 35.1. Hệ thống giả định

- Spring Boot 3/Java 17 trên ACK (3 replicas) nhận REST và SchedulerX jobs.
- RDS MySQL lưu metadata, outbox và idempotency ledger.
- OSS private bucket lưu các CSV reports.
- EventBridge chuyển `ReportPublished` đến notification/BI consumer.
- RRSA cấp RAM role cho Pod, quota hạn chế chỉ report prefix.
- SLS/ARMS lưu structured logs, metrics và traces.

### 35.2. Thiết kế thứ tự nghiệp vụ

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

### 35.3. Bài tập kiến trúc

1. Chọn các **ports** (GenerateReport, ReportRepository, ReportStorage, Outbox).
2. Chọn **outbound adapters** cho RDS/OSS/EventBridge và **inbound adapters** REST/SchedulerX.
3. Vẽ **package dependency rule** và bean injection, tách local/cloud.
4. Chỉ rõ **transactional RDS boundary**, mô tả orphan object reconciliation.
5. Thiết kế `ReportId`, `businessDate`, `inputVersion`, checksum và idempotency ledger.
6. Gán RAM role của ACK ServiceAccount bằng RRSA; khai báo bucket/prefix IAM policy.
7. Ghi mỗi adapter endpoint/Region, timeout, retry budget và SLO.
8. Định nghĩa dashboards `outbox pending age`, `report verified fraction`, `OSS errors`, `RDS pool wait`, `cost per report`.
9. Xác định API contract client trạng thái `PENDING`, `VERIFIED`, `PUBLISHED`, `FAILED`.
10. Viết recovery runbook cho crash sau OSS upload và sau EventBridge accepted.
11. Lập cost estimate cho 40.000 reports/ngày; giải thích versioning/egress/retries.
12. Demo tests bằng fakes; chỉ thử sandbox cloud nếu được duyệt.

### 35.4. Đầu ra nghiệm thu

| Artifact | Điều phải thể hiện |
| --- | --- |
| Architecture diagram | Core → ports, adapters implement, no SDK in core |
| Contract spec | Typed inputs/results/errors, auth/idempotency |
| Run sequence | Không giả ACID OSS+RDS+EventBridge |
| SDK plan | OSS SDK V2 khác generic OpenAPI SDK V2 |
| Credentials plan | RRSA/STS refresh, least privilege |
| Tests | Fake, fault injection, sandbox contract |
| Observability | Request IDs, latency, retry, outbox age |
| FinOps | OSS/ACK/RDS/EventBridge/SLS + retries |

## 36. Ma trận nghiệm thu ports-and-adapters cho Alibaba Cloud

| ID | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| PA01 | Domain import Alibaba OSS SDK class | Bị architecture test/review chặn |
| PA02 | Application port chứa raw `PutObjectRequest` | Bị yêu cầu refactor thành business types |
| PA03 | Controller tự new OSSClient mỗi request | Bị chặn; client quản lý bởi configuration |
| PA04 | `ReportStorage.saveCsv` với report ID hợp lệ | Tạo opaque reference |
| PA05 | Fake adapter save/read UTF-8 | Round-trip đúng nội dung |
| PA06 | Report ID khác nhau | Không sinh cùng object key |
| PA07 | Hai tenants cố đọc lẫn reports | Application ACL từ chối trước adapter |
| PA08 | Caller đưa arbitrary bucket name | Bị reject; bucket lấy từ trusted configuration |
| PA09 | Key chứa PII khách hàng | Bị data classification review chặn |
| PA10 | Đổi OSS SDK V1 → V2 | Use case signature không đổi |
| PA11 | Lẫn OSS V1 builder với OSS V2 imports | Bị compilation/architecture check bắt |
| PA12 | Dùng OpenAPI SDK V2 config cho OSS V2 | Được nhận diện khác credential provider model |
| PA13 | GET file chưa tồn tại | Map đúng NotFound, không false success |
| PA14 | OSS AccessDenied | Map PermissionDenied, alert và không lạm dụng root key |
| PA15 | OSS PutObject timeout trước write | Retry bounded hoặc wait theo policy |
| PA16 | OSS PutObject commit rồi response mất | Verify object/manifest trước replay |
| PA17 | PUT cùng key nhưng content khác | Conflict/version policy được thực thi |
| PA18 | Bucket bật versioning và retry writes | Không gọi versioning miễn phí/exactly once |
| PA19 | GetObject body không đóng | Test phát hiện leaked response stream |
| PA20 | Download file > max allowed bytes | Bounded streaming reject trước OOM |
| PA21 | Upload CSV vài GB qua String | Reject, dùng streaming/multipart port |
| PA22 | OSS object ETag được coi MD5 trong mọi trường hợp | Bị quality review chặn; checksum độc lập |
| PA23 | RAM role thiếu `oss:PutObject` | 403 thật, không che thành ResourceNotFound |
| PA24 | STS role hết hạn trong long-running Pod | Provider refresh hoặc alert |
| PA25 | ACK Pod dùng node role quá rộng | Security review yêu cầu RRSA/least privilege |
| PA26 | Dev config trỏ bucket production | Env isolation policy chặn |
| PA27 | CNAME/endpoint sai Region | Network/endpoint error được phân loại |
| PA28 | RDS JDBC account thiếu quyền bảng | DB auth error, không retry vô hạn |
| PA29 | RDS query bị slow/lock | Query timeout/circuit/alert theo SLO |
| PA30 | RDS conditional update affected rows = 0 | Không phát outbox event mới |
| PA31 | RDS report state + outbox cùng transaction rollback | Không có outbox event bị orphan |
| PA32 | OSS upload trước DB, DB commit fail | Object orphan có reconciliation |
| PA33 | DB verified + outbox commit, EventBridge down | Outbox vẫn pending để retry |
| PA34 | EventBridge accepted nhưng relay crash | Retry same event ID, consumer dedup |
| PA35 | EventBridge returns 4xx invalid request | Không retry vô hạn |
| PA36 | EventBridge returns transient 5xx | Bounded retry/backoff |
| PA37 | Event payload chứa raw credentials/PII | Security reject/redaction |
| PA38 | Cùng idempotency key body khác | Conflict, không phục vụ kết quả sai |
| PA39 | Publish report trước verify checksum | Data quality gate chặn |
| PA40 | `@Transactional` dùng OSS+EventBridge | Không tuyên bố atomic cross-service |
| PA41 | API HTTP request bị cancel | Không suy work chưa commit |
| PA42 | SDK retry 3 × relay retry 5 × caller retry 3 | Có global retry budget/capacity test |
| PA43 | Logs chứa AccessKey/STSToken/signed URL | Security check fail |
| PA44 | Request IDs làm metric labels | Bị cardinality review chặn |
| PA45 | Client SDK upgrade gây NoSuchMethodError | Dependency tree/contract tests phát hiện |
| PA46 | Một adapter đóng client trước test | Lifecycle test fail |
| PA47 | Local profile có hai `ReportStorage` beans | DI startup fail, explicit choice |
| PA48 | Sandbox test cố xóa production bucket | Không được chạy; approval/guardrails |
| PA49 | Adapter `deleteReport` bỏ qua WORM/versioning | Governance review chặn |
| PA50 | Tổng số cloud PUTs tăng trong khi reports verified giữ nguyên | Cost/duplication alert |

**Bằng chứng nghiệm thu:** source dependency graph, OpenAPI contract, test reports, stable idempotency keys, `correlationId`, adapter operations, cloud request IDs, state transitions, Checksum/size, IAM role/Region config, SLS/ARMS logs, downstream event acknowledgments và cost estimates. Một `HTTP 200` của SDK không chứng minh **toàn bộ workflow báo cáo đã hoàn tất**.

## 37. Runbook: chẩn đoán lỗi khi tích hợp Java với Alibaba Cloud

### 37.1. `unable to get credentials from any of the providers in the chain`

1. Kiểm đúng SDK family: OSS Java V2 provider hay generic credentials-java.
2. Kiểm runtime thực sự có role/OIDC/env source; không log secret value.
3. Với ACK RRSA, kiểm ServiceAccount annotation, projected token/role trust policy và network đến STS.
4. Với ECS role, kiểm instance role binding và IMDS security mode.
5. Kiểm credential refresh trước expiry, clock skew và session policy.
6. Không tự thay bằng root AccessKey để “sửa cho nhanh”.

### 37.2. `403 AccessDenied` từ OSS/RAM

1. Ghi resource ID/bucket/prefix đã **mask**, operation, Region, requestId và role session.
2. Kiểm IAM action `oss:PutObject`/`oss:GetObject`, resource ARN và bucket policy.
3. Kiểm key prefix thuộc phạm vi được cấp quyền.
4. Kiểm KMS permissions nếu encryption mode yêu cầu.
5. Kiểm CNAME/endpoint restriction theo Region/account, và trust policy nếu dùng cross-account role.
6. Sửa **quyền tối thiểu** đúng scope, không cấp FullAccess trên tất cả resources.

### 37.3. `NoSuchKey` hoặc GET trả 404

1. Xác nhận report metadata thuộc tenant đã xác thực.
2. So opaque reference với key thực sau mapping, không tự nhận key từ URL.
3. Kiểm bucket/Region/endpoint, object version/delete marker.
4. Nếu DB state `PENDING_STORAGE`, client phải nhận pending, không hiểu là report đã mất.
5. Nếu state `PUBLISHED` nhưng object không còn, có **data integrity incident** và reconcile.

### 37.4. `TeaUnretryableException`/timeout hoặc `SDK.ServerUnreachable`

1. Kiểm DNS/endpoint/HTTPS/SG/NAT/NetworkPolicy, connection timeouts.
2. Phân biệt client deadline với service HTTP error.
3. Kiểm retry counts ở SDK/relay/API Gateway, tránh retry storm.
4. Kiểm outcome: upload/event có thể đã hoàn tất trước timeout.
5. Dùng RDS ledger/OSS HEAD/consumer dedup để quyết định retry.
6. Theo dõi p95, RDS pool, network egress và signed request IDs.

### 37.5. `NoSuchMethodError` sau SDK upgrade

1. Xác định class và dependency version được load lúc runtime.
2. So Maven/Gradle dependency graph với SDK version compatibility.
3. Loại xung đột `credentials-java`, `tea`, `tea-openapi`, HTTP transport, logging.
4. Test bằng deployment artifact thực, không chỉ IDE.
5. Rollback **adapter binary/config** đã kiểm chứng, không sửa domain use case vội.

### 37.6. Report xuất hiện hai lần

1. Xác định duplicate logical request, OSS object versions, RDS rows hay EventBridge delivery.
2. Kiểm business idempotency key và unique index.
3. Nếu upload lặp, kiểm **same key/content digest**, versioning và timeout.
4. Nếu message trùng, kiểm event ID/consumer dedup và outbox delivery state.
5. Nếu scheduler job lặp, kiểm SchedulerX Standalone/Broadcast mode, retries/failover.
6. Sửa root cause rồi reconcile, không xóa hàng loạt file/bản ghi nếu chưa có approval.

### 37.7. Chi phí tăng đột biến

1. Tách PUT/GET request counts, object versions, bytes, transfer và early deletion charges.
2. Tách RDS query/connection saturation và ACK/FC compute.
3. Kiểm outbox pending, retry attempts, duplicate events, SDK calls per request.
4. Kiểm SLS logging/tracing sampling và retention.
5. Kiểm cross-Region traffic và endpoint lựa chọn.
6. Chốt action tiết kiệm có **safety checks** trước khi triển khai.

## 38. Các sai lầm thiết kế thường gặp

| Sai lầm | Hậu quả | Thiết kế thay thế |
| --- | --- | --- |
| Controller gọi OSS/RDS/EventBridge trực tiếp | Test khó, transaction mơ hồ | Use case và outbound ports |
| Định nghĩa port bằng tên class SDK | Core vendor-coupled | Business vocabulary |
| Một `CloudServiceFacade` map/string cho mọi APIs | Mất type safety và error semantics | Focused ports |
| Port cho phép client tự truyền endpoint/bucket | SSRF và cross-tenant leakage | Trusted config |
| Fake adapter chỉ trả success | Unit tests che retry/failure gaps | Fault-injection fake/contract tests |
| Đổi SDK nhưng không chạy contract tests | Sai behavior NoSuchKey/stream/version | Adapter tests và canary |
| OSS SDK V1 và V2 imports trộn | Compile/runtime error | Pin SDK family |
| Dùng `OSSClient` một lần mỗi request | Socket/connection overhead | Singleton bean + close on shutdown |
| Đọc toàn bộ object lớn thành byte array | OOM | Bounded streaming |
| Trả ETag như SHA-256/MD5 không kiểm | Data integrity sai | Independent checksum |
| Đưa raw object key vào API public | Dễ lộ bucket/PII/prefix | Opaque ID + metadata lookup |
| Dùng root AccessKey trong code | Lộ toàn tài khoản | STS/RAM/RRSA least privilege |
| Tưởng OSS V2 env provider tự lấy RRSA role | Authentication failure | credentials-java bridge |
| Lưu signed URL trong logs | URL bearer token bị lộ | Redaction/short TTL |
| `@Transactional` cho cả OSS + RDS + EventBridge | Không có distributed rollback | State machine + outbox |
| Retry mọi 5xx/timeout vô hạn | Duplicate actions và cost | Deadline/retry budgets |
| Gọi EventBridge trực tiếp trong DB transaction | Lost/inconsistent events | Transactional outbox |
| Outbox không có consumer dedup | Duplicate notifications | Stable event IDs |
| `DataAccessException` đi thẳng ra HTTP JSON | Leak SQL nội bộ | Adapter error mapping |
| Map AccessDenied thành NotFound để “giảm lỗi” | Che cấu hình sai | Auth/permission taxonomy |
| 429 được xử lý bằng vòng lặp không backoff | Bão dịch vụ | Exponential backoff/jitter |
| Hikari pool 50 × 20 Pods | RDS quá nhiều connections | Capacity budgeting |
| SDK retry và application retry cùng x10 | Retry amplification | End-to-end attempt budget |
| Metric label dùng object key | Cardinality/cost tăng | Fixed operation/result labels |
| Xóa OSS object trong unit test production | Rủi ro dữ liệu thật | Fake/test isolated sandbox |
| Giấu khác biệt WORM/versioning sau generic interface | Compliance sai | Capability policy+contract |

## 39. Câu hỏi tự kiểm tra

**1. Port là gì?** Interface mô tả dependency hoặc capability mà ứng dụng cần theo ngôn ngữ nghiệp vụ, không bị buộc vào SDK cụ thể.

**2. Outbound adapter là gì?** Implementation kết nối port với hệ ngoài như OSS SDK, RDS JDBC hay EventBridge PutEvents.

**3. Inbound adapter là gì?** REST Controller, SchedulerX processor hoặc message consumer chuyển input thành lời gọi use case.

**4. Dependency rule trong Hexagonal Architecture?** Infrastructure phụ thuộc vào abstractions do application/domain sở hữu; core không import SDK/framework hạ tầng.

**5. Tại sao không đặt `OSSClient` trong `GenerateReportUseCase`?** Để test độc lập và tránh coupling vào provider/request model/credentials.

**6. Port có cần “cloud agnostic” tuyệt đối không?** Không; phải có capability/semantics rõ, đặc biệt với WORM/versioning.

**7. Tại sao port tên `CloudService.invoke(Map)` thường kém?** Mất type safety, business intent và error taxonomy.

**8. OSS SDK Java V1 khác V2?** V1 dùng `com.aliyun.oss.OSS`/`OSSClientBuilder`, V2 dùng `com.aliyun.sdk.service.oss2.OSSClient`.

**9. Alibaba Cloud SDK Java V2.0 khác OSS SDK Java 2.0 ở đâu?** Generic OpenAPI SDK dùng generated clients, `tea-openapi.Config`; OSS SDK V2 là client riêng cho object storage.

**10. Maven dependency OSS Java V2 được docs Quick Start 10/2026 dùng?** `com.aliyun:alibabacloud-oss-v2` với ví dụ version `0.5.1`.

**11. Java 17 record có ưu điểm gì trong contract?** Immutable value object đơn giản, validation trong compact constructor; không để SDK models xâm nhập core.

**12. Bucket name có nên là input public của use case?** Không mặc định; phải từ trusted configuration hoặc policy-controlled storage profile.

**13. Report reference khác object key thô?** Reference là opaque identifier/capability đã quản lý; object key thuộc adapter/metadata.

**14. Vì sao String CSV chỉ nên dùng dữ liệu nhỏ?** Giữ toàn bộ nội dung trong memory, có nguy cơ OOM.

**15. Làm sao xử lý file vài GB?** Streaming/multipart/resumable adapter với content length, checksum, bounded buffer và stream ownership.

**16. `GetObjectResult` phải được đóng?** Có, đóng body/response bằng try-with-resources để tránh leak connections.

**17. Có thể coi OSS ETag luôn là MD5 không?** Không, multipart/encryption/transform có thể có semantics khác.

**18. Vì sao key nên có tenant opaque ID, date, version?** Giúp phân quyền, quản lý lifecycle, tìm kiếm/trace mà không đưa PII vào path.

**19. Gọi PutObject cùng key hai lần có miễn phí và exactly-once?** Không, requests/versions/storage có thể phát sinh thêm và overwrite sai nội dung.

**20. Presigned URL có cần bảo vệ?** Có, nó là bearer capability trong thời gian còn hạn.

**21. RDS trong Spring Boot truy cập dữ liệu chủ yếu bằng gì?** JDBC/MySQL driver/JPA/JdbcTemplate; không dùng OSS SDK.

**22. `@Transactional` có rollback OSS PutObject không?** Không. Nó chỉ quản lý transaction resource phù hợp, ví dụ RDS datasource.

**23. Outbox dùng để làm gì?** Lưu event intent cùng DB transaction, relay chuyển bất đồng bộ và retry nếu transport lỗi.

**24. Outbox có tạo exactly-once event delivery không?** Không; relay có thể publish lại, consumer cần dedup.

**25. EventBridge management API khác data API?** Management quản trị bus/rules; PutEvents data API để phát event.

**26. Vì sao event ID phải ổn định khi retry?** Để downstream nhận ra duplicate delivery.

**27. Khi OSS upload đã thành công nhưng response bị timeout, trạng thái là gì?** Unknown outcome; verify object trước replay.

**28. `NoSuchKey` và `AccessDenied` có nên map chung thành Optional.empty không?** Không, một bên thiếu resource, một bên không được phép/thiếu IAM.

**29. `TeaUnretryableException` gợi ý điều gì?** Generic SDK OpenAPI đã hết attempts hoặc lỗi transport; cần kiểm network/last request theo docs.

**30. Retry 429/503 nên thế nào?** Bounded attempts và exponential backoff/jitter, không vô hạn.

**31. Vì sao không dùng static AccessKey lâu dài trên ACK?** Rò rỉ và rotation khó; ưu tiên RRSA/OIDC/STS role.

**32. RAM trust policy và access policy khác gì?** Trust quyết định ai có thể assume; access quyết định role có quyền thao tác tài nguyên nào.

**33. `EnvironmentVariableCredentialsProvider` của OSS V2 tự động lấy RRSA không?** Không giả định; docs dùng `credentials-java` bridge cho extended providers.

**34. Nếu ACK Pod đến được OSS endpoint nhưng 403, đó là lỗi mạng?** Chưa chắc; thường IAM/bucket policy/signing, phải đối chiếu request ID.

**35. Lợi ích của Fake adapter?** Test use case nhanh/độc lập cloud và kiểm failure paths.

**36. Fake unit test có thay sandbox contract test được không?** Không, không kiểm signing/network/SDK versions và provider semantics.

**37. Vì sao cần test timeout-after-write?** Vì effect có thể đã xảy ra dù caller nhận lỗi, retry có nguy cơ trùng.

**38. Vì sao local và cloud profiles không nên cùng cung cấp một port bean?** DI có ambiguous candidate và sai adapter môi trường.

**39. Mục đích dependency tree khi upgrade SDK?** Phát hiện xung đột binary/transitive gây `NoSuchMethodError`.

**40. Metric labels có nên chứa object key/request ID không?** Không; rất nhiều giá trị unique làm tăng cardinality và chi phí.

**41. Hikari pool sizing theo gì?** Tổng Pods, RDS max connections, expected concurrency và SLO, không chọn một số lớn tuỳ ý.

**42. `ReportStorage` port có nên chứa SSL private key?** Không; quản lý secret ở infrastructure/composition root.

**43. Làm sao tránh endpoint SSRF?** Endpoint allowlist từ config, giới hạn network egress; không tin URL do caller truyền.

**44. Khi đổi OSS SDK V1→V2, có phải sửa REST Controller không?** Không nếu application port semantics giữ nguyên.

**45. Vì sao không thể xóa versioned OSS reports bằng một `DeleteObject` thông thường rồi báo purge?** Previous versions/delete markers có thể còn, retention/WORM có thể chặn.

**46. `202 Accepted` thích hợp khi nào?** API chỉ nhận yêu cầu và xử lý bất đồng bộ, cung cấp job/report status.

**47. Tại sao phải kiểm checksum trước publish?** Tránh cung cấp báo cáo thiếu/sai dữ liệu dù OSS PUT đã trả thành công.

**48. Cách làm rõ owner của report creation?** Gắn tenant authenticated, business date, code version và correlation ID.

**49. Cost per verified report khác cost per PUT ra sao?** Đếm toàn bộ resources và chỉ report đạt quality/published, thay vì mọi PUT.

**50. Điều kiện hoàn thành một tích hợp đáng tin cậy?** Contract rõ, idempotent state machine, security/least privilege, network & SDK đúng, có tests/metrics/runbooks/FinOps, không chỉ chạy một happy-path request.

## 40. Tài liệu chính thức và nguồn tham khảo

Các nguồn đã được đối chiếu đến **ngày 29/11/2026**. Trang docs có thể cập nhật SDK version, service endpoints, role types, IAM actions, Region availability hoặc restrictions theo từng thời điểm. Với code production, mở **cùng API/reference version đã pin** để xác nhận constructor/exception fields trước khi build và triển khai.

1. [OSS SDK for Java 2.0 (preview)](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-sdk-for-java-2-0/) — Maven `alibabacloud-oss-v2`, credentials providers, client builder, timeouts, retry, private endpoints, STS/RRSA bridge; cập nhật 27/05/2026.
2. [OSS SDK quick start](https://www.alibabacloud.com/help/en/oss/user-guide/oss-sdk-quick-start) — Java V2 `PutObjectRequest`/`BinaryData`/`GetObjectResult`, ví dụ Maven `0.5.1` và chính sách CNAME; cập nhật 12/10/2026.
3. [OSS SDK Java V1](https://www.alibabacloud.com/help/en/oss/developer-reference/oss-java-sdk/) — `com.aliyun.oss.OSS`, `OSSClientBuilder` và client exception/transport handling.
4. [OSS Java V1 – Download objects](https://www.alibabacloud.com/help/en/oss/developer-reference/download-objects-9) — versioned bucket/current version/delete markers, `GetObject` semantics; cập nhật 21/08/2026.
5. [OSS – Query metadata](https://www.alibabacloud.com/help/en/oss/developer-reference/query-object-metadata-3) — `HeadObject`, current version và request permissions; cập nhật 21/09/2026.
6. [Alibaba Cloud SDK V2 Java integration](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk) — generated OpenAPI Java clients, credentials và SDK version; cập nhật 11/09/2026.
7. [SDK V2 Java common dependencies/config](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/) — `tea-openapi.Config`, HTTP/proxy/timeout config, shared dependencies.
8. [Alibaba Cloud SDK V2 credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — `credentials-java`, provider chain, ECS role, OIDC/RAM role ARN.
9. [Alibaba Cloud SDK Java FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) — AK/provider errors, SDK runtime version collisions, timeout errors; cập nhật 22/10/2026.
10. [Alibaba Cloud SDK V2 exception handling](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling) — `TeaException`, `TeaUnretryableException`, error metadata; cập nhật 04/06/2026.
11. [Alibaba Cloud SDK Java generalized API call](https://www.alibabacloud.com/help/en/sdk/developer-reference/generalized-call-java) — `teaopenapi.Client` và Params khi không có generated SDK method.
12. [RAM – Assume a role](https://www.alibabacloud.com/help/en/ram/user-guide/assume-a-ram-role) — STS assume role, trust, session policies; cập nhật 01/09/2026.
13. [RAM – RAM role overview](https://www.alibabacloud.com/help/en/ram/user-guide/ram-role-overview) — temporary STS credentials, principal/trust/access policy; cập nhật 13/10/2026.
14. [RAM – What is STS](https://www.alibabacloud.com/help/en/ram/user-guide/what-is-sts) — identity credential components và session expiration; cập nhật 11/09/2026.
15. [ECS – Prevent credential leakage](https://www.alibabacloud.com/help/en/ecs/user-guide/protect-alibaba-cloud-accounts-and-prevent-credential-leakage) — instance roles và secure metadata.
16. [ACK – Authorization overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/authorization-overview/) — RBAC/RAM, RRSA ServiceAccount-level cloud permissions.
17. [RDS MySQL – Connect from application](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-an-application-to-connect-to-an-apsaradb-rds-for-mysql-instance) — Java JDBC, DB endpoint/whitelist/private access; cập nhật 30/03/2026.
18. [EventBridge – SDK for Java](https://www.alibabacloud.com/help/en/eventbridge/developer-reference/sdk-for-java-user-guide) — data SDK vs management SDK và PutEvents.
19. [EventBridge – CloudEvents SDK Java](https://www.alibabacloud.com/help/en/eventbridge/developer-reference/use-sdk-for-java-to-publish-events) — CloudEvents 1.0, binary/structured HTTP, event attributes, status checks; cập nhật 11/03/2026.
20. [EventBridge – PutEvents API](https://www.alibabacloud.com/help/en/eventbridge/developer-reference/api-eventbridge-2020-04-01-putevents) — data API parameters, event bus, request/result semantics; cập nhật 08/09/2026.
21. [EventBridge – PutEvents limits](https://www.alibabacloud.com/help/en/eventbridge/putevents) — event size/batch limits, theo tài liệu API legacy; kiểm phiên bản mới khi vận hành.
22. [OSS – Data protection overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-protection-overview) — versioning, replication và integrity controls.
23. [OSS – Versioning overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/) — current/previous versions, delete markers, costs.
24. [OSS – Retention policies](https://www.alibabacloud.com/help/en/oss/user-guide/oss-retention-policies) — WORM/retention và immutable data; kiểm trước cleanup.
25. [OSS – Data lifecycle overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-54/) — lifecycle/storage class, object expiration và asynchronous operations.

### Tổng kết

Thiết kế **application interfaces và adapters** là cách tích hợp OSS, RDS, EventBridge, RAM/STS và các dịch vụ Alibaba Cloud **mà không trói nghiệp vụ vào SDK**. Core nên mô tả **điều ứng dụng cần làm** bằng typed business contracts; mỗi outbound adapter chịu trách nhiệm **service SDK, credentials, endpoint, timeouts/retry, mapping lỗi và resources**.

Để hệ thống đáng tin khi có lỗi thật, cần bổ sung **business idempotency keys, RDS transactional outbox, deterministic object references, readback/checksum, safe retries, credential rotation và reconciliation**. Một tích hợp chỉ hoàn tất khi **đúng nghiệp vụ, không lộ dữ liệu, chịu được timeout/retry, kiểm thử được không cần cloud, quan sát được ở production và có chi phí hợp lý** – không phải chỉ khi một SDK method chạy thành công.

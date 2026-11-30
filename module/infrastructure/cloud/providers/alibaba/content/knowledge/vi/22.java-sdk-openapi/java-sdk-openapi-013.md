# Quản lý phiên bản dependency và kiểm thử lớp adapter cloud trong Java

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt **Alibaba Cloud Java SDK V1 (Classic)**, **SDK V2.0 (Darabonba/Tea)** và **SDK asynchronous**; chọn đúng Maven coordinates, API version và Java runtime cho từng sản phẩm.
2. Quản lý **direct/transitive dependencies**, Maven dependency mediation, Gradle constraints, BOM/platform, dependency locks, exclusions và binary compatibility.
3. Khóa phiên bản Java SDK, Credentials, Tea/OpenAPI runtime, HTTP transport và plugin; tạo **dependency tree, SBOM**, kiểm tra vulnerabilities và kế hoạch nâng cấp.
4. Thiết kế **ports-and-adapters**, tách domain/application use case khỏi request/response, exceptions, pagination, credentials, endpoints, retries và timeouts của Alibaba Cloud SDK.
5. Cài đặt một adapter đọc danh sách **ECS instances** qua **DescribeInstances**, sử dụng credentials an toàn và **read-only permissions**.
6. Viết **unit tests** với fake/Mockito cho business port, mapper, validation và pagination; không cần mạng/AccessKey.
7. Viết **adapter contract tests** bằng fake transport hoặc WireMock, kiểm tra serialization, mapping, non-2xx, throttling, bad response, timeout và request correlation.
8. Tổ chức **integration tests** riêng với tài khoản Alibaba Cloud lab, xác minh Region/VPC/RAM, chi phí, quota, cleanup và ranh giới không động tới production.
9. Xây dựng CI/CD gates: compile, unit, dependency convergence, SBOM/security scan, integration test có điều kiện, artifact provenance, canary và rollback.
10. Chẩn đoán **NoSuchMethodError, ClassNotFoundException, TeaException, TeaUnretryableException, signature/endpoint mismatch, throttling và credential refresh failure**.

## 1. Bối cảnh: khi cloud SDK nằm thẳng trong business code

Trong module **CLOUD_PROVIDERS_ALIBABA**, ứng dụng Spring Boot/Java làm việc với **ECS, VPC, OSS, RDS, ACK, Function Compute, RocketMQ, CloudMonitor** và OpenAPI khác để quản trị tài nguyên. Một ứng dụng internal platform có thể dùng ECS OpenAPI để liệt kê máy ảo, OSS SDK để lưu file và RAM/STS để lấy credentials.

Đây là một cách viết cần tránh:

~~~java
// Anti-pattern: business layer phụ thuộc cấu trúc SDK và credentials.
public class InstanceBusinessService {
    public Object findMachines() throws Exception {
        var config = new com.aliyun.teaopenapi.models.Config()
            .setAccessKeyId("hard-coded-id")       // KHÔNG LÀM VẬY
            .setAccessKeySecret("hard-coded-key")  // KHÔNG LÀM VẬY
            .setEndpoint("ecs.cn-hangzhou.aliyuncs.com");
        var sdk = new com.aliyun.ecs20140526.Client(config);
        return sdk.describeInstances(
            new com.aliyun.ecs20140526.models.DescribeInstancesRequest()
                .setRegionId("cn-hangzhou"));
    }
}
~~~

Hệ quả:

- Nâng **ecs20140526** có thể đổi generated model; business code phải sửa nhiều nơi.
- Transitive dependencies **tea, tea-openapi, credentials-java** xung đột với SDK khác, gây **NoSuchMethodError** lúc chạy.
- Unit tests phải gọi cloud thật hoặc mô phỏng khó, gây **chi phí, flakiness và nguy cơ rò rỉ credentials**.
- SDK exceptions lộ vào business API thay vì domain errors **PermissionDenied, TemporarilyUnavailable, RateLimited**.
- Không kiểm soát được **timeout, retry, pagination, quota, RequestId** tại một nơi thống nhất.
- Tests dùng nhầm quyền ghi có thể vô tình tạo/xóa tài nguyên ECS thật.

**Hướng giải quyết:** Giữ SDK trong **infrastructure adapter**, quản lý dependency ở build system và phân tầng kiểm thử. Business use case biết **“trả danh sách máy ảo cloud”**, không cần biết **DescribeInstancesResponseBody** là lớp Java nào.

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

### 1.1. Ba ranh giới cần khóa

| Ranh giới | Phụ thuộc được phép | Tránh |
| --- | --- | --- |
| **Domain/application** | Java records/value objects, port interface, business errors | Import com.aliyun models/credentials |
| **Infrastructure adapter** | SDK client, generated requests/responses, credentials, HTTP/timeouts | Để SDK exceptions thoát thẳng ra public API |
| **Build/operations** | Maven/Gradle, BOM, locks/SBOM, tests, deployment secrets | Dùng LATEST/RELEASE, plugin đổi version không kiểm soát |

### 1.2. Từ lỗi runtime tới chi phí vận hành

Giả sử service A dùng ECS V2 SDK, service B dùng OSS V2 SDK, module quản trị sử dụng thêm SDK V1. Khi ghép vào Spring Boot fat JAR, Maven chọn một version của `com.aliyun:credentials-java` hoặc `tea-openapi`. Version được chọn có thể thiếu method mà một SDK kỳ vọng.

Compile từng module PASS; startup cũng PASS; chỉ khi gọi ECS OpenAPI mới gặp **java.lang.NoSuchMethodError**. Nếu không có adapter test thực thi call path, lỗi lọt production. Một release như vậy có thể khiến automation tạo tài nguyên ECS/VPC/OSS dở dang; rollback JAR không tự dọn cloud resources.

## 2. Chọn đúng Java SDK và Maven coordinates

### 2.1. SDK V1, V2.0 và asynchronous khác nhau

| Nhánh | Ví dụ Maven coordinates | Package client Java | Lưu ý |
| --- | --- | --- | --- |
| **Classic Java SDK V1** | `com.aliyun:aliyun-java-sdk-core` + `com.aliyun:aliyun-java-sdk-ecs` | `com.aliyuncs.*` | Dùng cho legacy, cần migration plan |
| **Java SDK V2.0** | `com.aliyun:ecs20140526` | `com.aliyun.ecs20140526.*` | Generated models, Tea runtime, recommended |
| **Java SDK V2 generic call** | `com.aliyun:tea-openapi` | `com.aliyun.teaopenapi.*` | Cần API metadata, signing và request parameters |
| **Asynchronous SDK** | Artifact/package riêng theo sản phẩm | `com.aliyun.sdk.service.*` | Không dùng cùng client/model V2 synchronous |
| **Product-specific SDK khác** | OSS V1/V2, SLS, MQ | Tùy product | Không ép một request signature cho tất cả |

Theo hướng dẫn **Alibaba Cloud Upgrade V1 SDK to V2 SDK**, Classic và Darabonba **không tương thích API-level**, nhưng có thể **tồn tại side-by-side** qua coordinates/packages riêng trong giai đoạn di chuyển. Không chỉ đổi artifactId rồi giữ nguyên imports.

### 2.2. API version trong artifactId khác phiên bản JAR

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

Tài liệu ECS năm 2026 minh họa **ecs20140526:5.3.0**, tài liệu tạo ECS/VPC minh họa **vpc20160428:7.12.0**. Đây là **phiên bản minh họa có nguồn chính thức**, **không khẳng định mới nhất Maven Central**. Khi triển khai thực tế hãy tra **SDK Center → product → Java V2 → Install**, changelog, breaking changes và Security Advisories.

**Không đổi `ecs20140526` thành `ecs2026...`** chỉ vì năm hiện tại là 2026; API version và library release là hai khái niệm khác nhau.

### 2.3. Common runtime dependencies của SDK V2

Theo **V2.0 Java SDK – Common dependencies (06/2026)**, các thư viện thường là **transitive**:

| Artifact (group com.aliyun) | Vai trò khái quát |
| --- | --- |
| `tea` | Tea model/exception runtime |
| `tea-util` | RuntimeOptions và helper |
| `tea-openapi` | OpenAPI config/client routines |
| `credentials-java`, `credentials-api` | Credential provider/rotation |
| `openapiutil` | OpenAPI normalization/signing |
| `tea-xml` | Serialization XML khi API cần |
| `alibabacloud-gateway-spi` | Client gateway extensibility |

**Không thêm tất cả artifacts trên thành direct dependencies theo thói quen.** Chỉ thêm khi code trực tiếp dùng API hoặc cần version override đã xác minh; override có thể phá binary compatibility của SDK khác.

### 2.4. Version compatibility có nhiều chiều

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

Một bản nâng minor version vẫn có thể đổi cấu trúc model, HTTP defaults, exception mapping hoặc credential behavior. **Không mặc định SemVer là cam kết tuyệt đối cho mọi generated SDK**. Test cả compile/classpath, runtime và OpenAPI contract trước phát hành.

## 3. Maven: pin phiên bản, BOM và kiểm soát transitive dependencies

### 3.1. Pin trực tiếp product SDK, quản lý chung bằng properties

Ví dụ project Spring Boot 3.5 lab với Java 21. Phiên bản product SDK chọn từ **ví dụ Alibaba Cloud ECS/VPC tháng 04/2026**:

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
    <!-- Chỉ thêm vpc20160428 khi module thật sự gọi VPC OpenAPI. -->
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-test</artifactId>
      <scope>test</scope>
    </dependency>
  </dependencies>
</project>
~~~

**Đây là một pom.xml tối giản có thể dùng làm khung lab** khi Maven repository cho phép tải artifacts; áp dụng build plugins/testing thật của repository. Version được pin không phải “latest”; nâng theo PR và CI gates. Không nên khai báo VPC SDK khi ứng dụng chỉ đọc ECS.

**Phân biệt:**

- `<dependencies>` thêm thư viện vào classpath.
- `<dependencyManagement>` **quản lý** version/scope của dependency khi được khai báo; nó **không tự thêm** artifact vào classpath.
- Import một **BOM** là cơ chế phối hợp phiên bản của một tập artifacts; **không giả định Alibaba Cloud phát hành một BOM chung cho tất cả product SDKs** tương đương Spring Boot BOM.
- Parent Spring Boot quản lý nhiều thư viện web/test/Jackson; product SDK cùng transitive Tea có thể vẫn cần conflict review.

### 3.2. Một BOM không giải quyết mọi xung đột

Giả định hai product SDKs kéo theo:

~~~text
cloud-platform
├── com.aliyun:ecs20140526:5.3.0
│   └── com.aliyun:tea-openapi:A
│       └── com.aliyun:credentials-java:X
└── com.aliyun:vpc20160428:7.12.0
    └── com.aliyun:tea-openapi:B
        └── com.aliyun:credentials-java:Y
~~~

**A/B/X/Y là phiên bản giả định, không phải dependency tree thật của artifacts nêu trên.** Maven có thể chọn artifact “gần” hơn hoặc khi cùng độ sâu theo thứ tự khai báo. Version gần nhất chưa chắc đủ method cho SDK khác.

Khi có xung đột, không chữa bằng cách mù quáng thêm “bản mới nhất” lên đầu `<dependencies>`. Quy trình:

1. Chạy `mvn dependency:tree` và xem đường kéo `com.aliyun`.
2. Xác định API/method bị thiếu từ stack trace, ví dụ `com.aliyun.credentials.Client.getCredential()`.
3. Tra release notes/changelog và **API compatibility** của Tea/Credentials cả hai nhánh.
4. Chọn một **resolved version** được cả hai SDK hỗ trợ; dùng dependencyManagement nếu cần.
5. Thêm **adapter tests** chạy đường gọi thật của cả hai SDKs, không chỉ `mvn compile`.
6. Dùng lock/SBOM và version review để tránh conflict tái diễn.

Tài liệu Alibaba Cloud **Java SDK FAQ (2026)** liệt kê **NoSuchMethodError** do dependency mediation, stale cache, compile/runtime classpath khác nhau và phiên bản Credentials/Tea không phù hợp.

### 3.3. Dependency tree, effective POM và offline resolution

~~~bash
# Chỉ chạy ở dự án minh họa riêng khi cần; không chạy trong worker authoring.
mvn -version
mvn -q help:effective-pom
mvn dependency:tree
mvn dependency:tree -Dincludes=com.aliyun
mvn dependency:tree -Dverbose
mvn dependency:analyze
mvn -U -DskipTests clean package
~~~

Giải thích:

- `dependency:tree` là kết quả resolution **theo Maven thực tế**, quan trọng hơn danh sách dependencies bạn tưởng trong POM.
- `-Dverbose` có thể cho thấy các nhánh bị omitted for conflict/duplicate tùy version plugin.
- `dependency:analyze` phát hiện used-but-undeclared/unused-declared nhưng có thể báo false positives với reflection/annotation processors; cần review.
- `-U` yêu cầu Maven cập nhật metadata/SNAPSHOT; **không dùng `-U` như cách tự nâng versions** trên production. Nếu phải xóa Maven cache, khoanh vùng artifact hỏng, không xóa vô tội vạ toàn `~/.m2`.
- `help:effective-pom` có thể rất dài và chứa repository settings; không in secrets từ CI settings.xml.

### 3.4. Maven Enforcer: fail build thay vì đợi runtime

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
              <!-- Chọn thêm dependencyConvergence có scope/phạm vi
                   tương thích toàn dependency tree khi đã xử lý xung đột. -->
            </rules>
            <fail>true</fail>
          </configuration>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

Đây là **đoạn cấu hình tham khảo**; bản Maven Enforcer/plugin được phê duyệt trong repository phải được kiểm tra trước khi copy. `requireUpperBoundDeps` yêu cầu resolved dependency version không thấp hơn transitive upper bound. `dependencyConvergence` khắt khe hơn: mọi đường trong dependency tree về cùng một artifact phải hội tụ. Các rules có thể fail với một SDK được publish hợp lệ; **không tắt toàn rule toàn dự án khi có conflict** mà phải phân tích scope và waiver có expiry.

Ngoài các rules trên:

- `requirePluginVersions` giúp tránh plugin phiên bản bất định.
- `requireMavenVersion`/`requireJavaVersion` bảo vệ build runtime.
- `banDuplicatePomDependencyVersions` phát hiện duplicate dependency declarations.
- Có thể cấm `-SNAPSHOT` cho release; exceptions phải theo policy và có expiry.

### 3.5. Exclusions không phải nút “sửa lỗi” vĩnh viễn

~~~xml
<dependency>
  <groupId>com.aliyun</groupId>
  <artifactId>ecs20140526</artifactId>
  <version>${alibaba.ecs.sdk.version}</version>
  <exclusions>
    <!-- CHỈ MINH HỌA: không exclude tea-openapi trong production
         nếu không có replacement version tương thích đã được test. -->
    <exclusion>
      <groupId>com.aliyun</groupId>
      <artifactId>tea-openapi</artifactId>
    </exclusion>
  </exclusions>
</dependency>
~~~

**Ví dụ trên là negative example**, không phải đề nghị copy: exclude thư viện bắt buộc có thể làm `ClassNotFoundException`. Nếu phải loại một phiên bản transitively kéo theo, hãy khai báo replacement compatible trong `dependencyManagement` và chạy tests. Ghi **lý do, owner, issue ID và điều kiện gỡ exclusion**.

## 4. Gradle: platform, version catalog, dependency locking

Maven và Gradle chọn phiên bản khác nhau. Theo **Gradle dependency locking** và **Gradle platforms**:

| Cơ chế | Maven | Gradle |
| --- | --- | --- |
| Pin direct SDK version | POM version/property | Version in build.gradle(.kts) hoặc version catalog |
| Central dependency constraints | dependencyManagement/BOM | platform/enforcedPlatform/constraints |
| Resolved transitive lock | Maven dependency versions pin + plugin/workflow | Gradle lockfile theo configurations |
| Tìm nguyên nhân chọn version | dependency:tree/effective-pom | dependencyInsight/dependencies |
| Security/SBOM | CycloneDX Maven + scanner | CycloneDX Gradle + scanner |

Ví dụ **Gradle Kotlin DSL** cho module dùng ECS:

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

Test dependencies/version trong ví dụ chỉ là **pin minh họa**. Trên project Spring Boot có `io.spring.dependency-management` hoặc Gradle platform từ Spring Boot, cần đồng bộ test libraries với Spring Boot BOM, không override JUnit mà thiếu review.

Lệnh điều tra Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency credentials-java \
  --configuration runtimeClasspath
./gradlew dependencies --write-locks
./gradlew test
~~~

**Commit Gradle lockfile vào version control.** Version catalog chỉ giúp tập trung tọa độ; **không tự ép dependency resolution** nếu còn constraints từ transitive/platform. Với multi-module build, khóa configurations cần thiết, tránh dynamic versions kiểu `5.+` hoặc `latest.release` trong release.

### 4.1. Khi upgrade nên chọn “minimum diff”

Ví dụ một PR có:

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

Thay đổi lớn cần nhiều PR/canary phases để xác định layer gây lỗi. **Pin và lock** không đồng nghĩa **không bao giờ nâng cấp**: cần lịch scan CVE và test compatibility khi nâng.

## 5. Thiết kế cloud adapter theo ports-and-adapters

### 5.1. Ranh giới package/module

Một cấu trúc mẫu:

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

Các ví dụ là **các file Java riêng**, không phải một file chứa nhiều `public` classes. Chúng tập trung vào ECS read-only để tránh tạo tài nguyên cloud trong bài học.

### 5.2. Model domain độc lập với Alibaba Cloud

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

Không đưa `DescribeInstancesResponse` vào response contract của controller. Nếu API của Alibaba thêm trường hoặc thay model generated, ứng dụng không cần thay domain type ngoài trường hợp business thực sự cần.

### 5.3. Port và pagination result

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

Đây là **business-facing port**, không dùng classes `com.aliyun.*`. Trên một dự án lớn có thể đặt port ở domain/application module tùy dependency direction; nguyên tắc là **dependency hướng từ adapter vào core**.

### 5.4. Application service có bounded pagination

OpenAPI `DescribeInstances` hỗ trợ `MaxResults` và `NextToken` theo tài liệu ECS. Không viết vòng lặp vô hạn khi cloud API trả token lặp, response thiếu trường hoặc ai đó cấu hình page size cực lớn.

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

**Đây là policy lab:** maxPages=100 và pageSize ≤100 để hạn chế calls, nhưng cần xem quota thực của ECS và yêu cầu product. Với inventory lớn, **không** thu toàn bộ results vào RAM theo cách trên: stream pages, dùng cursor và upper-bound total records/bytes, hoặc trả response theo page cho caller.

Nếu eventual consistency làm một ECS instance xuất hiện ở hai pages, cần domain-level dedup theo instance ID khi use case yêu cầu; phân trang token **không phải snapshot consistency guarantee**.

### 5.5. Chọn hướng dependency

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

**Domain không import SDK**. Với Maven multi-module, đặt `com.aliyun:ecs20140526` chỉ trong `cloud-alibaba-adapter`, tránh để web/API/domain modules phụ thuộc SDK một cách transitively không cần thiết.

## 6. Hiện thực Alibaba ECS SDK V2 adapter

### 6.1. Client construction: endpoint, Region, credentials

Theo ECS SDK V2 docs, mô hình gồm:

~~~java
import com.aliyun.ecs20140526.Client;
import com.aliyun.teaopenapi.models.Config;

// Fragment chạy ở cấu hình infrastructure, không ở domain:
Config sdkConfig = new Config()
    .setRegionId("cn-hangzhou")
    .setEndpoint("ecs.cn-hangzhou.aliyuncs.com");

// BỔ SUNG credential provider phù hợp theo mục 7 trước khi tạo Client.
Client ecsClient = new Client(sdkConfig);
~~~

**Không copy code thiếu credentials trên vào production rồi coi đã đăng nhập.** Client có thể khởi tạo nhưng request bị unauthorized. `ecs.cn-hangzhou.aliyuncs.com` là endpoint **công khai** dùng trong docs, không phải endpoint VPC bắt buộc cho mọi Region. Với ECS/ACK trong VPC, tra **VPC endpoint chính thức trong OpenAPI portal** rồi dùng `Config.setEndpoint(...)`; không tự ghép chuỗi để đoán.

### 6.2. Credential provider (khuyến nghị thay long-lived AccessKey)

Tài liệu **Manage access credentials – V2 Java SDK** mô tả dùng `com.aliyun.credentials.Client` và truyền vào `com.aliyun.teaopenapi.models.Config`:

~~~java
// Đặt trong Spring @Configuration/infrastructure module.
import com.aliyun.credentials.Client;
import com.aliyun.teaopenapi.models.Config;

Client credentialClient = new Client();  // Default provider chain theo version.
Config config = new Config()
    .setCredential(credentialClient)
    .setRegionId("cn-hangzhou")
    .setEndpoint("ecs.cn-hangzhou.aliyuncs.com");

com.aliyun.ecs20140526.Client client =
    new com.aliyun.ecs20140526.Client(config);
~~~

**Chú ý Java imports:** hai lớp Client của Credentials và ECS trùng tên. Dùng fully qualified name cho một lớp hoặc đặt biệt danh qua field type; Java **không có import alias**. Với `new Client()`, xác minh phiên bản credentials-java mặc định và provider chain; nếu deploy trên ECS/ACK, ưu tiên RAM role/STS/OIDC hoặc cơ chế credential provider được Alibaba Cloud hỗ trợ. Không tự set accessKeyId/SecretKey trong constructor.

### 6.3. Adapter SDK call seam

Để unit test infrastructure adapter mà không gọi cloud, tạo một **interface tối thiểu** quanh generated SDK Client:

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
// Sau khi khởi tạo ECS Client có credentials/endpoint:
EcsSdkTransport transport = ecsClient::describeInstancesWithOptions;
EcsQueryPort port = new AlibabaEcsQueryAdapter(transport);
~~~

Với cách này, **unit test adapter** có thể thay transport bằng lambda/fake; **contract test** có thể chạy SDK Client thật qua WireMock; **staging integration test** dùng SDK Client thật qua Alibaba Cloud.

### 6.4. Mapping typed response, phân trang và RuntimeOptions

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
        runtime.autoretry = false; // Policy lựa chọn cho ví dụ read-only.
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

**Lưu ý compilation:** Tên generated classes/getters có thể đổi giữa các versions; kiểm tra `DescribeInstancesResponseBody` của phiên bản đang resolve bằng IDE/Javadoc. Đoạn mã đã tránh khai báo nested generic type cụ thể; không khẳng định đã được compile/test trong phiên biên soạn nội dung này.

### 6.5. Quy tắc mapping null-safe

Nếu muốn tách mapper khỏi adapter để test độc lập, có thể tạo phương thức mapping chuyên dụng:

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

Đây là cùng nhánh kiểm tra null như đoạn adapter phía trên, tách riêng để dễ viết tests. SDK generated model field/getter names phải được kiểm tra với version resolved. Trong Java SDK V2, ví dụ chính thức truy cập `response.body.toMap()`; getter names cho object graph cần IDE/Javadoc xác thực trước release. Không nên dùng reflection tùy tiện hoặc parse `toString()` của SDK response như JSON contract.

### 6.6. Adapter nên có trách nhiệm gì?

| Trách nhiệm | Ở adapter? | Ví dụ |
| --- | --- | --- |
| Set `RegionId`, `NextToken`, `MaxResults` | Có | Mapping port input → DescribeInstancesRequest |
| Chọn endpoint/credential provider | Infrastructure configuration | MSE/ACK/ECS RAM role; OpenAPI endpoint |
| Chọn timeouts/retry SDK | Có, theo policy dùng chung | RuntimeOptions |
| Convert SDK model thành CloudVm | Có | instanceId, status, regionId |
| Convert Tea exceptions thành domain errors | Có | Throttled/PermissionDenied/Unavailable |
| Quyết định xử lý quá nhiều pages | Application service | maxPages, total cap |
| Xử lý “người dùng được xem máy nào” | Domain/application/RAM | Tenant authorization |
| Viết business audit/asset inventory | Application | Persist result vào RDS nếu cần |
| Log AccessKey/SecretKey | **Không** | Tuyệt đối redact |

## 7. Quản lý credentials và endpoint theo môi trường

### 7.1. Không trộn cấu hình ứng dụng với bí mật dài hạn

Theo **Alibaba Cloud SDK V2 Java – Manage access credentials (2026)**, default credential provider chain có thể xét lần lượt **JVM properties, environment variables, OIDC RAM role, credentials profile, ECS instance RAM role, CredentialsURI** theo version/provider chain hiện hành.

Trong ứng dụng Spring Boot:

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

**Không có password/AK/SK trong YAML.** `cloud.alibaba...` là configuration namespace **do ứng dụng tự định nghĩa**, không phải Spring Boot hay Alibaba SDK tự nhận; cần bind bằng `@ConfigurationProperties` vào infrastructure module.

### 7.2. Credentials theo môi trường

| Môi trường | Khuyến nghị | Điều cần tránh |
| --- | --- | --- |
| Local developer | Credentials profile/STS ngắn hạn, scoped RAM read-only | Chép account-root AccessKey vào source |
| ECS | Gắn instance RAM role + secured instance metadata | Ghi static AK vào image hoặc launch script |
| ACK trên Alibaba Cloud | Workload identity/OIDC RAM role hoặc cơ chế workload credential được phê duyệt | Dùng shared AK của toàn cluster cho mọi Pods |
| ECI/SAE/Function Compute | Product-specific role/temporary token theo hướng dẫn | Giả định ECS metadata luôn tồn tại |
| CI unit tests | **Không cấp credentials** | Dùng production credentials để chạy Mockito tests |
| CI integration tests | Dedicated RAM identity, read-only policies, short-lived credentials | Có quyền tạo/xóa resources ngoài lab |

**Mấu chốt:** Default chain sẽ ưu tiên một nguồn đã cấu hình sẵn, chẳng hạn biến môi trường AccessKey của developer, trước ECS role. Do đó **test và ghi nhận identity/role kỳ vọng**; không in full credentials để xác định identity.

### 7.3. Rotation và cache

- Tạo một credentials provider/client được chia sẻ theo lifecycle ứng dụng, **không new provider cho mỗi API request**.
- Với role/STS, provider có thể tự refresh token, nhưng **phải test** expiry và IMDSv2/OIDC path.
- Khi refresh lỗi, adapter báo **CredentialUnavailable** và fail appropriately; không fallback sang root key.
- Nếu cấu hình credential trong Kubernetes Secret, phải có kế hoạch rotate/restart hoặc dynamic reload thích hợp. Secret tồn tại trong cluster không có nghĩa SDK tự reload.
- Không gửi token/AccessKey vào log, SLS, traces, exception-toString, query parameters hoặc HTTP response.

### 7.4. Các điểm cần test cho DefaultCredentialProvider

| Case | Mong đợi |
| --- | --- |
| Unit test không có credentials | **Không khởi tạo SDK thật**, dùng fake port |
| Local profile hết hạn | Adapter/integration trả lỗi rõ, không in token |
| ECS RAM role hợp lệ | Có thể gọi API read-only |
| OIDC token rotation | Credential provider lấy token mới đúng thời hạn |
| Một static AK cũ còn trong environment | Phát hiện sai identity/source, không vô tình dùng nó |
| IMDS blocked | Credentials failure bounded, không treo vô hạn |
| Role không có ecs:DescribeInstances | PermissionDenied và RequestId được lưu |

### 7.5. Region và endpoint không phải một chuỗi tùy ý

Alibaba Cloud **Configure endpoints for V2 Java SDK (08/2026)** mô tả:

1. `Config.setEndpoint(...)`: chỉ định chính xác endpoint.
2. `Config.setRegionId(...)`: tự resolve endpoint khi không đặt endpoint, dựa trên SDK/service mapping.
3. Public và VPC endpoints khác nhau. Với VPC, nên lấy **endpoint product/Region trong OpenAPI portal**, không tự nối chuỗi `ecs-vpc.<region>.aliyuncs.com`.
4. Thao tác query/update/delete tài nguyên theo **Region nơi tài nguyên tồn tại**, không mặc định Region gần nhất với user.

Nếu endpoint do request user tùy ý truyền, ứng dụng có rủi ro **SSRF/credential exfiltration**. Chỉ cho phép endpoint từ **allowlist cấu hình/triển khai đã được review**, TLS certificate validation bắt buộc, proxy/noProxy có policy.

## 8. Exception mapping, retry và dữ liệu trả về

### 8.1. Phân loại từ TeaException sang application fault

Tài liệu Alibaba Cloud **Exception handling for V2.0 Java SDK (06/2026)** mô tả hai nhóm chính:

- **TeaUnretryableException**: thường gặp khi network bị lỗi và retry (nếu có) đã cạn; có `getLastRequest()` để chẩn đoán.
- **TeaException**: lỗi từ cloud OpenAPI, có **code, message, data và RequestId** phục vụ điều tra.

Không leak Tea exceptions như public JSON raw. Chuyển sang domain/application error, vẫn giữ **cause** nội bộ để SLS/ARMS truy vết.

| Lỗi nguồn | Domain category | Retry? | HTTP internal API gợi ý |
| --- | --- | --- | --- |
| Parameter validation 400 | INVALID_ARGUMENT | Không | 400 |
| RAM AccessDenied/Forbidden 403 | PERMISSION_DENIED | Không | 403 hoặc 502 nếu server identity lỗi |
| Credential chain failure | CREDENTIAL_UNAVAILABLE | Không mù | 503 với mã nội bộ |
| OpenAPI throttling/quota | THROTTLED | Theo retry budget/Retry-After nếu supported | 429 hoặc 503 |
| Connect/read timeout/network | TEMPORARILY_UNAVAILABLE | Hạn chế, idempotent operation | 503/504 |
| Instance not found (theo product) | NOT_FOUND | Không tùy tiện | 404 |
| SDK model/protocol unexpected | BAD_UPSTREAM_RESPONSE | Không retry mù | 502 |
| Unknown SDK exception | UNKNOWN | Không tự động | 502/500 theo ranh giới lỗi |

Các mã từ OpenAPI **khác theo service/API**; không tạo một bảng string matching chung cho mọi Alibaba product mà thiếu case tests và docs.

### 8.2. Domain exception không phụ thuộc SDK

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

**Safe message** chỉ chứa business category, region/service name đã được phép hiển thị; **không đưa raw request, token, headers** vào public response.

### 8.3. Adapter exception mapper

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

**Đây là classifier minh họa**, cố ý không retry “mọi quota error”. Cloud error codes có thể dùng “QuotaExceeded”, “Throttling.User” hoặc tên khác; cần đối chiếu product-specific docs. “QuotaExceeded” có thể là **hard quota** cần operator nâng quota, không phải lỗi sẽ hết sau 100 ms. Bổ sung phép phân loại theo **exact error codes** cho từng API trước production.

### 8.4. Timeout/retry SDK V2 là hai layers riêng

Theo **Java V2 SDK Timeout mechanism**:

~~~java
RuntimeOptions options = new RuntimeOptions();
options.connectTimeout = 3000;  // ms
options.readTimeout = 6000;     // ms
options.autoretry = false;
~~~

Trong `Config` cũng có `setConnectTimeout` và `setReadTimeout` cho client; **RuntimeOptions ưu tiên cao hơn Config**, rồi mới đến defaults. Docs ghi default connect timeout **5.000 ms**, read timeout **10.000 ms**, nhưng version/HTTP transport có thể có khác biệt.

Theo **Java V2 SDK retry mechanism**:

~~~java
RuntimeOptions options = new RuntimeOptions();
options.autoretry = true;
options.maxAttempts = 3; // Xem cách SDK version định nghĩa retry attempts.
~~~

Tài liệu ghi **auto retry mặc định tắt**, khi bật không chỉ rõ count thì SDK có thể thử lại tới ngưỡng mặc định. Không giả định user-level retry, SDK autoretry và gateway retry không chồng lên nhau. Với **DescribeInstances** read-only có thể cho retry network lỗi được giới hạn; với **RunInstances/TerminateInstances** phải xét client token/idempotency và ambiguous outcome trước khi bật.

### 8.5. Retry cost và cancellation

Nếu application retry 2 attempts, SDK autoretry 3 attempts, downstream có thể thấy tới **6 physical attempts** trên một logical call trong trường hợp cả hai layers đều thử lại; con số thực phụ thuộc SDK semantics, errors, timeouts và propagation. Nếu thêm API gateway/proxy retry thì còn cao hơn.

Một policy nên có:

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

**Không copy số này cho mọi Region/product**. Read timeout kết thúc ở caller không chứng minh cloud API đã dừng. Với API tạo/xóa tài nguyên, cần resource state reconciliation và client token nếu API hỗ trợ.

### 8.6. Pagination, nulls và dữ liệu thiếu

DescribeInstances có thể trả:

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

**Đây là response fixture rút gọn cho test**, không phải full JSON schema. Adapter cần xử lý:

- `Instances == null` hoặc `Instance == null`: quyết định rỗng theo contract product, không NPE.
- `NextToken == null/blank`: hết trang.
- Token lặp hoặc page cap: fail có kiểm soát, không infinite loop.
- Duplicate IDs giữa trang: dedup nếu inventory semantics cần.
- Thiếu InstanceId: **invalid upstream payload**, không âm thầm bỏ qua nếu ảnh hưởng asset accounting.
- Response RequestId: log ở adapter khi được phép, không hiển thị raw SDK response chứa dữ liệu nhạy cảm.

### 8.7. Chiến lược nhất quán dữ liệu

ECS OpenAPI là **control-plane API**, có thể có độ trễ hội tụ sau thay đổi tài nguyên. Adapter trả danh sách vừa query **không mặc nhiên là database snapshot**. Nếu business yêu cầu “chỉ chạy khi mọi ECS instances chắc chắn đã dừng”:

1. Thực hiện write API với idempotency/retry policy riêng.
2. Poll **DescribeInstances/DescribeInstanceStatus** bounded theo deadline.
3. Chấp nhận eventual consistency và terminal states theo docs.
4. Không assume HTTP 200 từ mutation đồng nghĩa resource đã chuyển trạng thái cuối.
5. Ghi request IDs, operation IDs và audit để reconciliation.

## 9. Test pyramid dành riêng cho cloud adapter

### 9.1. Không lấy “gọi cloud thành công” làm toàn bộ chiến lược kiểm thử

~~~mermaid
flowchart TB
    E2E["E2E staging/canary: rất ít, quyền rõ"] --> LIVE["Live cloud integration: ít, theo budget"]
    LIVE --> CONTRACT["Adapter/HTTP contract tests: nhiều, offline"]
    CONTRACT --> UNIT["Domain + fake port unit tests: rất nhiều, < 1 s/test"]
~~~

| Layer | Gọi Alibaba Cloud thật? | Test cái gì? | Chạy khi nào? |
| --- | --- | --- | --- |
| **Pure unit** | Không | Business rules, validation, pagination, error handling trên port | Mọi PR, mọi developer |
| **Adapter unit** | Không | SDK request fields, mapping, exception translation, retry settings | Mọi PR |
| **HTTP contract/stub** | Không | SDK serialization, endpoint path/query/headers, response parsing, 4xx/5xx, malformed JSON | Mọi PR/changing SDK |
| **Component test** | Không hoặc chỉ local containers | Spring injection, bean lifecycle, actuator, no credential init before use | Mọi PR tùy tốc độ |
| **Live read-only integration** | Có, tài khoản lab | RAM role/STS, Region, signing, endpoint, OpenAPI compatibility | Nightly/pre-release hoặc manual approved |
| **Destructive integration** | Có, tạo/xóa tài nguyên | Provision/mutate/cleanup state, retries, idempotency, billing | Dedicated sandbox, manual approval, hiếm |
| **Production canary** | Có trên prod read-only/limited | Credentials, deployed artifact và observability | Controlled rollout, no destructive tests |

**Không để unit tests phụ thuộc một Region, giá ECS, mạng Internet hoặc user RAM credentials.** “Test được SDK” không có nghĩa bạn phải tạo ECS instance: DescribeInstances read-only đủ kiểm chứng phần lớn bootstrap, auth và response mapping.

### 9.2. Quy tắc đặt tên test và tags

~~~text
*Test.java                   → Unit tests, Maven Surefire
*AdapterTest.java            → Adapter unit tests, fake SDK
*ContractTest.java           → Local WireMock/HTTP contract tests
*IT.java                     → Integration tests, Maven Failsafe
@Tag("cloud-live")           → Requires explicit cloud lab context
@Tag("cloud-destructive")    → Requires stronger guard/approval
~~~

**Tags là convention**, không tự bật/test isolation nếu Maven Surefire/Failsafe chưa được cấu hình. Tất cả live tests phải có guard kiểm tra **account/Region/resource tags/credentials** trước khi gọi SDK, kể cả khi ai đó cố chạy test class trực tiếp từ IDE.

### 9.3. Test data và fixtures

Nên có fixtures với:

- Trang đầu có 2 instances, token cho trang hai.
- Trang sau hết token; dữ liệu rỗng; null nested instances; duplicate IDs.
- Bad response thiếu InstanceId, Status null, unknown enum.
- HTTP 400 invalid region, 401/403 RAM, 429/throttling, 500/503.
- Network connect timeout, socket read timeout, TLS handshake error, DNS resolution error.
- Response có RequestId để kiểm correlation.
- Credential provider không tìm được token, token hết hạn/refresh.
- SDK model version trước/sau nâng cấp thay đổi field optional.

**Fixtures phải không chứa thông tin tài khoản thật**. Dùng instance IDs giả như `i-lab-001`, token giả và RequestId không có giá trị định danh thật.

## 10. Unit tests: fake port cho application service

### 10.1. Không khởi tạo SDK khi test use case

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

Các tests trên **không import `com.aliyun.*`, không new SDK client, không cần credential/network**. Nếu bắt buộc developer phải nhập AccessKey mới chạy được chúng, dependency boundary đã bị vi phạm.

### 10.2. Test matrix cho pagination

| Input/fake behavior | Kết quả mong đợi |
| --- | --- |
| Page 1 → token A; page 2 → null | Return combined items |
| First page empty, no token | Return empty list |
| First page empty, token A; second page has data | Tiếp tục, không dừng sớm |
| Token A lặp lại | Throw controlled error, không loop |
| MaxPages reached còn token | Controlled pagination-limit error |
| PageSize=0 hoặc 100000 | Reject trước SDK call |
| Region null hoặc không hợp lệ | Reject trước SDK call |
| Fake port throws TEMPORARILY_UNAVAILABLE | Propagate application fault, không swallow |
| Duplicate instance IDs ở pages khác nhau | Test dedup policy nếu use case yêu cầu |
| Một trang có 100000 items từ mocked port | Áp record/memory cap nếu business cần |

### 10.3. Test adapter request construction qua transport seam

~~~java
// Adapter test không cần response model đầy đủ:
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
        // Cố tình empty response để test không phụ thuộc network.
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

**Đoạn test là fragment cần imports/packages đúng trong test module**; `RuntimeOptions.autoretry` có thể là boxed Boolean theo generated version, nên dùng `Boolean.FALSE.equals(opts.get().autoretry)` khi compiler/test API đòi. Không dùng assertions trên raw secret. Đoạn test chứng minh **SDK request/options do adapter tạo**, nhưng chưa chứng minh HTTP payload/signature trên wire đúng; đó là việc của contract test.

### 10.4. Dùng Mockito khi có dependency phức tạp

Nếu interface transport có nhiều methods hoặc cần xác minh call counts:

~~~java
// Pseudocode using Mockito, tách biệt test fixture:
EcsSdkTransport transport = mock(EcsSdkTransport.class);
when(transport.describe(any(), any()))
    .thenThrow(new java.io.IOException("synthetic network failure"));

// Verify 1 call, not infinite retry:
assertThrows(CloudAdapterException.class,
    () -> adapter.listPage("cn-hangzhou", 10, null));
verify(transport, times(1)).describe(any(), any());
~~~

**Pseudocode yêu cầu khởi tạo adapter bằng transport mock**; `CloudAdapterException` cũng phải được import. Mockito **không test được** request signing hay serialization thật trừ khi có contract test chạy SDK Client qua HTTP stub.

### 10.5. Unit test nên tránh flaky factors

- Không dùng `Thread.sleep(5000)` để “đợi cloud response”.
- Không phụ thuộc wall-clock production time; inject `Clock` khi test expiry.
- Không dùng random số trang không seed hoặc order iteration không xác định.
- Không phụ thuộc IAM credentials hoặc file profile của developer.
- Không dựa vào thứ tự kết quả ECS API nếu docs không hứa order.
- Không dùng real temporary files/resources ở path global mà không cleanup.
- Không bật asynchronous/background threads mà thiếu shutdown ở cuối test.

## 11. Adapter contract tests: chạy SDK thật với HTTP stub

### 11.1. Tại sao cần WireMock?

Fake `EcsQueryPort` chứng minh business logic, Mockito transport chứng minh adapter tạo request. Nhưng cả hai **chưa bảo đảm** Java SDK:

- Ký đúng OpenAPI request với API action/headers.
- Serialize `RegionId`, `MaxResults`, `NextToken` thành HTTP request như server mong đợi.
- Parse được JSON response nested `Instances.Instance[]`.
- Chuyển HTTP 429/403/5xx thành Tea exception đúng loại.
- Tuân timeout/proxy/endpoint settings.
- Có method bị thiếu khi dependency runtime xung đột.

**WireMock** tạo server HTTP local với cổng động; SDK Client thật trỏ tới đó, không cần Internet/Aliyun IAM. Đây là **local protocol contract test**, không phải chứng nhận request signature được Alibaba Cloud chấp nhận hoặc quyền RAM đầy đủ.

### 11.2. Dependency test-scoped

Ví dụ Maven:

~~~xml
<dependency>
  <groupId>org.wiremock</groupId>
  <artifactId>wiremock</artifactId>
  <version>3.9.2</version>
  <scope>test</scope>
</dependency>
~~~

**3.9.2 là version minh họa cần đối chiếu Maven Central và security policy.** Nếu parent/BOM quản lý WireMock, tránh override khi chưa test compatibility với JUnit/Jetty/Servlet dependencies.

### 11.3. WireMock JUnit Jupiter kiểm tra response mapping

~~~java
// src/test/java/.../EcsWireContractTest.java
// Đây là skeleton contract test; import đúng packages theo WireMock version.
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

        // Match mọi HTTP method ở local endpoint trong skeleton.
        // Khi SDK request shape đã xác minh, siết Action/Version/RegionId.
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

**Giới hạn của skeleton:**

- ECS là RPC-style OpenAPI; **method/query/header signature** cần xác minh với version cụ thể trước khi thay matcher rộng bằng matcher chặt.
- Dùng `setProtocol("HTTP")` chỉ để nói chuyện với **WireMock trên loopback**, **không bao giờ dùng HTTP + fake AK cho endpoint thật**.
- Một số SDK clients cần thêm endpoint configuration/region validation; nếu test không parse, kiểm tra metadata/cấu trúc response API được SDK 5.3.0 mong đợi.
- Canned response hợp lệ về shape **không test RAM auth, service activation, regional support hay signing acceptance** của Alibaba Cloud. Những điều này thuộc live integration.
- Không sử dụng AccessKey thật ngay cả khi WireMock chạy localhost: software logs/proxy/debug đôi khi lộ headers.

### 11.4. Siết contract khi đã xác minh wire format

Sau khi quan sát HTTP từ SDK V2 trong WireMock journal, thay matcher rộng bằng kiểm tra **Action/Version, RegionId/NextToken/MaxResults và authorization header có mặt** theo **API style thực**. Không assert nguyên vẹn raw signature value (chứa timestamp/nonce và thay đổi theo request).

Ví dụ conceptual:

~~~java
// Ý tưởng; chọn query parameter hay header theo SDK wire format thật:
verify(1, anyRequestedFor(urlPathMatching(".*"))
    .withQueryParam("RegionId", equalTo("cn-hangzhou")));
~~~

Test chuẩn còn kiểm tra **không gửi field filter không được cấp phép**, không log Authorization, không tự thêm endpoint user cung cấp, và không retry một lỗi 403.

### 11.5. Error fixtures tại HTTP layer

| Stub response | Adapter/SDK behavior cần kiểm |
| --- | --- |
| HTTP 200 JSON hợp lệ | Mapping instances và nextToken |
| HTTP 200 body thiếu Instances | Null-safe empty theo contract |
| HTTP 200 JSON malformed | INVALID_RESPONSE/controlled error |
| HTTP 400 InvalidRegionId | Không retry, lỗi validation |
| HTTP 403 Missing RAM permission | PERMISSION_DENIED, không tiết lộ details |
| HTTP 429 Throttling | THROTTLED, retry bounded nếu policy cho phép |
| HTTP 500/503 ServiceUnavailable | TEMPORARILY_UNAVAILABLE sau phân loại |
| Response chậm hơn readTimeout | Fail bounded, không treo test |
| Connection reset/EOF | Propagate network category, no infinite retry |
| Header RequestId present | Có correlation trong sanitized logger |
| Duplicate/missing fields | Mapper policy rõ, không NPE |

Không hứa các mã TeaException sẽ giống nhau cho tất cả products. Dùng **OpenAPI product error code docs** và capture response fixture từ **staging đã được redact**.

### 11.6. Test network fault và retry budget

WireMock hỗ trợ:

~~~java
// Fragment WireMock, dùng trong test class và imports thích hợp:
stubFor(any(urlPathMatching(".*"))
    .willReturn(aResponse()
        .withStatus(503)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"Code":"ServiceUnavailable","Message":"synthetic test"}
            """)));
~~~

Đặt SDK `autoretry=false` để verify đúng **một request**. Sau đó làm một test riêng `autoretry=true`, có maxAttempts nhỏ, kiểm call count nhưng nhớ SDK retry policy thường chỉ retry **network exceptions**, không nhất thiết retry mọi HTTP 503. Nếu chọn 503 mà thấy chỉ một call, đó có thể là behavior đúng của SDK. Khi cần timeout fixture, dùng WireMock fixedDelay với client readTimeout thấp, tránh sleep dài/giữ test suite chậm.

### 11.7. Pact/OpenAPI metadata và backward compatibility

WireMock chỉ làm stub mà team tự viết, dễ rơi vào tình huống **cả code và test cùng hiểu sai API**. Do đó nên đối chiếu:

- **SDK Center API metadata** và generated Java request/response models.
- **DescribeInstances OpenAPI docs**: paging, field types, required RegionId, error codes.
- Canned responses lấy từ lab/staging, đã redact IDs/account metadata.
- **Schema diff**: field type thay từ number→string, nested list đổi, mandatory fields mới.
- Consumer contract cho domain output ở REST API (JSON schema/DTO) nếu nhiều services dùng adapter.

Pact là lựa chọn cho consumer-driven contracts giữa **các microservices do team kiểm soát**; không giả định Alibaba Cloud sẽ chạy Pact provider verification theo contract của bạn.

## 12. Live integration tests trong tài khoản Alibaba Cloud lab

### 12.1. Nguyên tắc: deny by default

Live integration test phải được tách khỏi unit/contract tests và **không chạy mặc định trong mọi PR**.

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

Profile `live-cloud-tests` là **project-defined**, cần được khai báo trong POM/Failsafe; nó không phải Maven builtin. Không tự đổi tên profile mà quên cập nhật CI commands.

### 12.2. JUnit guard chạy trước SDK call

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
        // Account phải nằm trong allowlist do CI admin kiểm soát.
        assertTrue(ApprovedLabAccounts.contains(account),
            "Refusing non-lab account");

        // Obtain credential provider via approved CI identity/STS.
        // Call only DescribeInstances, then assert response schema.
        // KHÔNG tạo/xóa ECS hoặc log raw response/AccessKey.
    }
}
~~~

**ApprovedLabAccounts là lớp/policy do team định nghĩa**, không có sẵn trong JUnit/SDK; ví dụ hướng dẫn **guard design**, chưa phải test hoàn chỉnh. Bảo vệ account ID allowlist bằng CI environment/secret policy **không cho contributor tùy ý sửa**, và đối chiếu actual account identity từ **STS GetCallerIdentity** nếu kỹ thuật đang dùng hỗ trợ.

### 12.3. IAM/RAM scope cho live read-only

Nếu chỉ kiểm ECS listing, dùng RAM custom policy có tối thiểu **ecs:DescribeInstances**, cộng các read operations thực sự cần. Tài liệu ECS ví dụ **AliyunECSReadonlyAccess** nhưng policy toàn hệ có thể rộng hơn cần thiết. **Action permissions và resource scope của từng ECS API cần tra authorization reference**, không đoán rằng mọi List API hỗ trợ giới hạn resource ARN theo ID.

**Đặc biệt:** Test credentials để verify role mà code lại chạy `RunInstances` là nguy hiểm. Tách read-only và destructive adapters ngay ở port level, dùng identity không có quyền write cho bộ live read-only tests.

### 12.4. Trong staging thật cần chứng minh những gì?

| Invariant | Test/observation |
| --- | --- |
| Auth/identity | Expected RAM role/STS principal; expired token refresh |
| Region/endpoint | OpenAPI endpoint tương ứng Region |
| VPC networking | Private endpoint reachable nếu product hỗ trợ |
| Read-only scope | DescribeInstances chạy; write operations bị DENIED |
| Response schema | RequestId, instance page fields, optional nulls |
| Pagination | Multi-page data nếu lab có đủ resources; không ép tạo ECS để đủ trang |
| Throttling | Có backoff/quota logic, không cố tình spam cloud API |
| Runtime timeouts | Caller fail bounded nếu network/endpoint lỗi |
| Cloud audit | STS/RAM operation evidence và OpenAPI diagnostics |
| Billing | Không phát sinh ECS mới từ read-only test |

### 12.5. Destructive tests có vòng đời riêng

Khi cần test `RunInstances`, `DeleteInstance`, `PutObject` hay thay đổi Security Group:

1. **Có phê duyệt** chi phí và quyền destructive sandbox.
2. Chỉ hoạt động trong account/Region/resource group lab có tag `owner=cloud-adapter-lab`.
3. Tạo tên/ID duy nhất có TTL và metadata để cleanup.
4. Ước lượng chi phí trước khi create, hạn mức số lượng tối đa.
5. Có idempotency/clientToken nếu OpenAPI hỗ trợ và cần operation ledger.
6. Dùng `try/finally` **cộng** cleanup job độc lập để xử lý runner crash.
7. Cleanup bằng **resource ID đã tạo**, không quét/xóa theo prefix chung.
8. Kiểm tra trạng thái xóa bất đồng bộ, billing/resources còn tồn tại.
9. Nếu cleanup fail, tạo incident/artifact report và **không tiếp tục tạo thêm**.
10. Không chạy test destructive chỉ để “xác minh SDK update có compile”.

Live tests không bắt buộc phải tạo tài nguyên nếu user chưa cho phép. Bài học tập trung **read-only ECS**, destructive tests chỉ là thiết kế quy trình an toàn.

### 12.6. Có thể dùng Testcontainers ở đâu?

**Testcontainers** rất hữu ích để chạy **RDS-compatible MySQL/PostgreSQL, Redis-compatible cache, local queue stub hoặc application dependency** trong container:

- Test event outbox, DB unique keys và adapter persistence.
- Test transactional boundaries/coroutines/retries theo database thực.
- Test service dependency behavior trên môi trường gần production.

Nhưng **Testcontainers không tự cung cấp Alibaba ECS OpenAPI giả hoàn chỉnh**. Không dùng một container local để tuyên bố đã verify IAM, signature, Region, billing và control-plane eventual consistency của ECS. Đối với Alibaba OpenAPI, cần **WireMock + live lab tests**.

## 13. Thiết kế adapter cho nhiều Alibaba Cloud products

### 13.1. Không ép mọi SDK vào một interface chung quá rộng

Một dự án có ECS, OSS, VPC và SLS có thể có nhiều ports:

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

Không tạo `CloudServiceAdapter` với 200 methods đại diện mọi Alibaba products và để domain cast Object/Map. Nếu các operations có semantics khác nhau (object PUT, ECS mutation, message publish), cần **port contract và error/pagination/idempotency riêng**.

### 13.2. Ví dụ ObjectStore port

~~~java
public interface ObjectStore {
    void put(String bucket, String key, byte[] bytes, String contentType);
    byte[] get(String bucket, String key);
    void delete(String bucket, String key);
}
~~~

**Đây chỉ là interface minh họa**, cần policy cho streaming files lớn, memory caps, conditional writes, ETag, encryption, multipart uploads, content checksums và versioning. Không cho user tùy ý truyền bucket/key ngoài allowlist, tránh path traversal và cross-tenant data access.

### 13.3. OSS V1/V2 và khác biệt version

OSS SDK phát hành/đặt package và signing khác nhau theo V1/V2. Khi upgrade:

- Xác nhận **bucket Region, endpoint/VPC domain**, TLS và client initialization API.
- So **Signature V1/V4** và credentials provider support theo OSS SDK.
- Test object metadata, content length, checksum, Content-Type, versionId/ETag và pagination của ListObjects.
- Test retry PUT/MultipartUpload với **request idempotency** và cleanup incomplete multipart uploads.
- Không tự suy OSS SDK V2 dùng cùng dependencies hoặc `DescribeInstancesRequest` từ ECS SDK V2.

**Cách ly OSS adapter** cho phép upgrade OSS SDK mà không buộc core/application đổi object storage API contract.

### 13.4. ECS/VPC adapter có liên quan resource ownership

Một workflow có thể:

~~~text
Create vSwitch (VPC API) →
Create security group (ECS API) →
RunInstances (ECS API) →
DescribeInstances until Running →
Register app/load balancer →
Cleanup on error
~~~

Không có ACID transaction chung giữa các OpenAPI khác sản phẩm. Dùng **operation state machine/saga**, idempotency tokens, durable operation journal, compensating actions và cleanup guard. Test application workflow bằng fake ports trước khi cho phép cloud destructive tests.

### 13.5. Consistency và pagination là semantics của product

| Product/API | Các rủi ro test cần phủ |
| --- | --- |
| ECS DescribeInstances | Region, NextToken/MaxResults, eventual consistency, nullable fields |
| ECS RunInstances | ClientToken nếu supported, quota/stock, async instance state, cleanup |
| VPC DescribeVpcs | Resource authorization, cross-region visibility, page model |
| OSS ListObjects | Prefix, delimiter, continuation token, eventual changes during listing |
| OSS PutObject | Object overwrites/versioning, checksum, SSE/KMS, multipart/incomplete uploads |
| SLS Query Logs | Query syntax/window, pagination/limits, time zone, retention |
| RocketMQ SendMessage | Message ID/producer retry, ordered group semantics, duplicates |
| ACK management API | Cluster Region/context, async node/pod lifecycle, auth |

**Một reusable adapter test harness** có thể chia sẻ error-category assertions, trace metadata và timeout bounds, nhưng **contract fixtures phải theo từng OpenAPI product**.

### 13.6. Contract versioning ở domain boundary

Nếu domain API `CloudVm` muốn thêm field `zone`:

1. Tạo test cho behavior khi old ECS SDK response thiếu field.
2. Kiểm tra JSON REST schema/backward compatibility với consumer.
3. Tách optional field thành nullable/explicit Unknown value, không NPE.
4. Nâng product SDK nếu thực sự cần field mới.
5. Chạy adapter contract và staging read-only tests.
6. Chỉ sau đó expose field ở API v2 hoặc backward-compatible response.

Không sử dụng SDK generated model trực tiếp làm public JSON DTO: khi SDK thêm field, có thể vô tình lộ IP, user metadata hoặc billing data không nên công bố.

## 14. CI/CD pipeline: kiểm dependency trước khi deploy

### 14.1. Các gates cần nối theo thứ tự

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

**Không phải mọi PR đều cần live staging call**. Đặt live smoke ở pipeline trusted branch, nightly hoặc release gate với identity/quota rõ, không cấp token cho pull request từ fork/chưa được review.

### 14.2. Cấu hình Maven test modules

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

Các plugin versions ở đây là **ví dụ pin**; kiểm tra Maven Central/parent trước triển khai. Với cấu hình trên, Failsafe có thể chạy `*IT` khi gọi `mvn verify`; **tag/guard** vẫn cần bảo vệ cloud calls. Có thể tạo profile chỉ enable Failsafe live tests; không để PR pipeline tự chạy tất cả integration tests với production credentials.

### 14.3. Generate CycloneDX SBOM

**SBOM (Software Bill of Materials)** là danh sách các direct/transitive components và versions của artifact, không phải Maven BOM quản lý versions.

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

**Version 2.9.3 được dùng làm ví dụ**, kiểm tra chính sách plugin và schema trước release. CycloneDX Maven plugin tạo danh sách direct/transitive dependencies toàn reactor, có XML/JSON output theo config. Lưu SBOM cùng artifact digest và deploy metadata; không thay thế static analysis, container scanning hoặc runtime tests.

### 14.4. Vulnerability scanning và false positives

Một vulnerability scanner có thể đánh dấu `tea-openapi`, Apache HttpClient, Jackson hoặc Log4j vì CVE; không nên:

- Bỏ qua scanner vì “chỉ là transitive dependency”.
- Tự force phiên bản mới nhất mà không chạy compatibility tests.
- Chỉ sửa POM nhưng container image vẫn dùng JAR cũ.
- Xóa thông tin CVE khỏi SBOM hoặc báo cáo.

Quy trình:

1. Xác minh artifact **thực sự được resolve/shipped** và vulnerability có ảnh hưởng pathway của ứng dụng.
2. Tìm bản fix tối thiểu tương thích (product SDK/BOM/runtime).
3. Chạy tests toàn stack; ghi VEX/waiver theo security policy nếu false positive/not exploitable.
4. Đặt expiry và owner cho waiver.
5. Rebuild/redeploy và kiểm **runtime classpath**/SBOM mới.

**SBOM không tự bảo đảm không có CVE**. Một dependency chứa CVE nhưng không được sử dụng có thể cần đánh giá reachability; ngược lại cloud SDK không bị CVE vẫn có thể cấu hình endpoint/credentials sai.

### 14.5. CI pipeline pseudo-YAML

~~~yaml
# Khung minh họa CI engine bất kỳ, không phải cú pháp đã chạy thực tế.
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

**Không dùng đoạn này nguyên trạng như workflow cho GitHub Actions/GitLab/Jenkins**; mỗi CI có schema riêng. Điểm bắt buộc là **identity gating, version reproducibility, test separation và traceability**.

### 14.6. Artifact provenance và rollback

Trước khi phát hành:

- Lưu commit SHA, JDK version, Maven/Gradle version, SDK coordinates, resolved dependency tree/SBOM.
- Pin container image bằng **digest**, không chỉ tag mutable `latest`.
- Lưu test report cho adapter contract và staging smoke.
- Cập nhật deployment changelog khi đổi endpoint/credential/timeout.
- Có canary 1–5% tùy traffic và SLO; theo dõi SDK error codes, latency, RequestId rate.
- Rollback **application artifact** không tự khôi phục cloud infrastructure đã thay đổi; kiểm resource states sau rollback.

## 15. Nâng phiên bản có kỷ luật và kiểm thử compatibility

### 15.1. Một dependency update PR phải trả lời gì?

| Câu hỏi review | Bằng chứng |
| --- | --- |
| Đang nâng artifact nào và vì sao? | CVE/fix/feature/compatibility note |
| Before → after là bao nhiêu? | POM/Gradle diff và release notes |
| Tea/Credentials/HTTP runtime đổi gì? | Before/after dependency tree |
| Có model/API signature thay đổi? | Compile, binary/API diff, contract tests |
| Retry/timeout/auth defaults đổi không? | Config diff + fault-injection tests |
| IAM/Region/endpoint thay đổi không? | Staging read-only smoke |
| Dependency convergence còn pass? | Maven Enforcer/Gradle lock evidence |
| SBOM/CVE scan pass? | Artifact SBOM + security report |
| Canary và rollback? | SLO thresholds, owner, rollback command |

### 15.2. Migration Classic V1 → V2

Không thay một callsite đang chạy production bằng one-shot refactor. Cách ít rủi ro:

1. Tạo domain port trước, để **V1 adapter** implement cùng port.
2. Thêm **V2 adapter** song song trong infrastructure module, nhưng **không expose cả hai implementation ngẫu nhiên** tới Spring DI.
3. Chạy cùng bộ **contract tests** (chung semantic expectations) cho V1 và V2.
4. Với read-only API, có thể shadow compare results dưới rate limit nếu dữ liệu không nhạy cảm và chi phí cho phép.
5. Chọn V2 adapter theo configuration flag ở staging, rồi canary.
6. Theo dõi exceptions, pagination, statuses, RequestId/latency.
7. Gỡ V1 SDK sau khi confidence đủ; giảm classpath/conflict surface.
8. Nếu response schema khác, sửa mapper ở adapter, **không sửa domain port chỉ vì SDK API đổi**.

### 15.3. Avoid major-bang migration

Không kết hợp trong một PR:

~~~text
JDK 17 → 21
Spring Boot 3.x → 4.x
ECS V1 → ECS V2
OSS V1 → OSS V2
Credential AK → OIDC
Public endpoint → VPC endpoint
Timeout/retry policy changes
~~~

Nếu tất cả cùng đổi, một lỗi `403` có thể do credential/RAM, endpoint Region, SDK signing hoặc application code; rất khó khoanh vùng. Chia PR và canary ở mỗi lớp, có rollback.

### 15.4. Vì sao upgrade dependency phải kèm tests thực thi?

`mvn compile` chủ yếu chứng minh source của mình tương thích với **compile-time classpath**. Nó không bảo đảm:

- Fat JAR/shaded JAR runtime classpath giống compile.
- Tea/Credentials method thực sự tồn tại khi call.
- SDK serialization đúng với OpenAPI server.
- Credentials chain hoạt động trên ACK/ECS chứ không chỉ máy dev.
- Connection pool, TLS cert, proxy và region endpoint reachability.
- Async/multithread client lifecycle/close behavior.

Đó là lý do cần tối thiểu **unit + adapter contract + live read-only smoke** trong release gate, với mức độ phụ thuộc cloud được kiểm soát.

## 16. Troubleshooting dependency và adapter trên Alibaba Cloud

### 16.1. Bảng triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra đầu tiên | Khắc phục |
| --- | --- | --- | --- |
| `ClassNotFoundException` | Thiếu Tea/Credentials class, wrong scope, shading | `dependency:tree`, packaged JAR | Restore compatible dependency |
| `NoSuchMethodError` | Runtime jar cũ hơn compile-time API | `dependency:tree -Dverbose`, runtime classpath | Align compatible Tea/Credentials, rebuild |
| `NoSuchFieldError` | Model fields/signature khác version | Generated model, shaded jars | Pin and test product SDK |
| `UnsupportedClassVersionError` | JDK runtime thấp hơn bytecode | `java -version` vs Maven toolchain | Match runtime JDK |
| `Could not find artifact` | Sai coordinates/version/repository | SDK Center/Maven Central | Pin available version, check mirror |
| `unable to get credentials` | Missing env/role/OIDC/profile, IMDS unreachable | Credential chain, caller identity | Fix role/provider; no root AK |
| HTTP 403 | RAM missing action, wrong account, policy condition | RequestId + OpenAPI Diagnostics | Least-privilege policy correction |
| HTTP 400 missing RegionId | Request mapping invalid | Request fixture/validation | Map required field |
| `SignatureDoesNotMatch` | Wrong AK/STS, signing clock/endpoint, proxy | Timestamp/NTP, Region, credential provider | Fix signing inputs/clock, don't disable TLS |
| `TeaUnretryableException` | Network timeouts/DNS after attempts | VPC/SG/DNS/proxy/client timeout | Diagnose transport and bound retries |
| `TeaException` | OpenAPI business error | code/RequestId/product docs | Classify, no blanket retry |
| `Throttling` | Too many API calls, quota | QPS per app, retry ratio | Backoff/jitter, concurrency rate cap |
| Body missing instances | Empty page or SDK schema mismatch | Raw fixture/SDK version | Null-safe mapping/schema review |
| Pages repeat forever | Incorrect NextToken handling | Page sequence/captured request | Detect repeated token, maxPages |
| A test unexpectedly creates ECS | Test called mutation API | IAM, test tag/profile, audit logs | Revoke write role, stop tests, cleanup |
| Test works locally, fails ACK | Different credentials/VPC/DNS/JDK | Runtime classpath/IMDS/OIDC/endpoint | Compare image/env |
| Unit test needs AK | Application constructed SDK directly | Module imports/dependency direction | Extract port and inject fake |
| SDK upgrade passes compile but prod fails | Missing contract/runtime tests | Before/deployed SBOM | Rollback, add runtime contract coverage |

### 16.2. Phân tích `NoSuchMethodError`

Ví dụ:

~~~text
java.lang.NoSuchMethodError:
  com.aliyun.credentials.Client.getCredential()
  at com.aliyun.teaopenapi.Client...
~~~

Điều tra:

1. Ghi SDK artifacts + versions đang chạy, commit SHA, JDK và container digest.
2. Tìm class/method từ stack trace.
3. Kiểm tra `dependency:tree` / `dependencyInsight` cho `credentials-java`, `tea-openapi`, `tea`.
4. Kiểm tra fat JAR/shaded JAR, `BOOT-INF/lib` khác compile classpath.
5. So dependency graph trước/sau PR.
6. Chọn compatible versions, pin qua dependencyManagement/constraints.
7. Chạy adapter contract test gọi SDK thật từ packaged artifact, không chỉ mock interface.
8. Canary; nếu còn lỗi, rollback artifact và đối soát cloud resources.

Không dùng `mvn -U` như phương thuốc duy nhất: nó cập nhật metadata/cache nhưng **không tự đảm bảo một version có method đã thiếu**.

### 16.3. Credential chain precedence khiến test dùng nhầm account

CI job có `ALIBABA_CLOUD_ACCESS_KEY_ID` của shared account và OIDC role lab:

- Default chain có thể chọn static AK env **trước OIDC**.
- Test read-only truy cập account **khác** với lab dự kiến.
- Build xanh nhưng account segregation thất bại.

Giải pháp:

1. Không inject static AK vào runner dùng OIDC.
2. Với live test, xác minh actual identity/account qua approved STS/GetCallerIdentity path.
3. Fail closed nếu không trùng allowlist.
4. Dùng dedicated principal và tags/quota.

### 16.4. Connect timeout khác permission error

Nếu `TeaUnretryableException: timeout`:

1. Resolve endpoint DNS từ chính ECS/ACK Pod.
2. Kiểm HTTPS TCP 443 tới product endpoint theo policy.
3. Kiểm VPC route, DNS, Security Group/NACL, proxy/noProxy và CA trust store.
4. Kiểm Region và endpoint public/VPC trước khi tăng timeout.
5. Không chuyển sang HTTP hoặc `ignoreSSL=true` cho production.

Nếu HTTP **403**:

1. Network/credentials có khả năng đã tới server.
2. Kiểm code/RequestId trong TeaException.
3. Kiểm RAM action, resource scope, policy condition, token expiry.
4. Dùng OpenAPI Diagnostics, không thử tạo resource mới để “xem role có quyền không”.

### 16.5. Throttling và retry storms

Giả định adapter poll DescribeInstances 5 requests/giây trên mỗi Pod, HPA 10→100:

~~~text
Before: 10 pods × 5 req/s  = 50 OpenAPI req/s
After: 100 pods × 5 req/s = 500 OpenAPI req/s
SDK autoretry could increase actual physical attempts further
~~~

Đây là **upper-bound arithmetic minh họa**, không phải quota ECS của Alibaba Cloud. Hành động:

- Dùng scheduled **central inventory collector** hoặc cache có TTL thay vì mọi request tự poll OpenAPI.
- Global/per-account rate limit, bounded concurrency.
- Retry exponential backoff có jitter, tuân product throttling guidance.
- Đo retry ratio, success throughput, RequestId và cost.
- Không tăng maxAttempts khi thấy 429 mà chưa biết quota.

### 16.6. Production incident runbook theo 12 bước

1. **Mở incident:** time UTC, app/JDK/image digest, product, Region và account redacted.
2. **Xác định tác động:** chỉ read-only ECS lỗi hay có workflow tạo/xóa bị dở dang?
3. **Bảo vệ tài nguyên:** tạm dừng destructive automation, giữ operation journal.
4. **Phân loại lỗi:** classload, Tea network, business 403/400, throttling, mapping.
5. **Kiểm dependency runtime:** SDK, Tea/Credentials, HTTP transport, packaged JAR.
6. **Kiểm identity/endpoint:** RAM/STS, Region, VPC/public endpoint, TLS, DNS.
7. **Kiểm OpenAPI status/quota:** RequestId, Diagnostics, throttling.
8. **Kiểm attempts:** SDK autoretry vs app retry, HPA scale, burst QPS.
9. **Mitigate:** rollback version, tắt unsafe retries, sửa credentials/network hoặc giảm polling.
10. **Canary:** contract PASS, read-only live smoke PASS, không mutation ngoài dự kiến.
11. **Reconcile:** tài nguyên đã tạo/đổi trước incident, cleanup theo owner.
12. **Postmortem:** test fixture, dependency lock, CVE policy, runbook/budget guard.

### 16.7. Rollback ứng dụng không luôn đồng nghĩa rollback tài nguyên

Nếu automation đã tạo vSwitch rồi `RunInstances` gặp lỗi trước khi lưu state:

- Rollback JAR chỉ đưa code cũ về, vSwitch có thể vẫn còn.
- Tìm operation journal/ResourceId/ActionTrail, **không quét/xóa mọi vSwitch có tên gần giống**.
- Nếu resource owner khác đang dùng, không xóa.
- Khi chạy lại, cần idempotency/reconciliation tránh tạo tài nguyên lần hai.

### 16.8. Dữ liệu điều tra an toàn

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

**Log minh họa, không phải format SDK mặc định**. Không ghi AccessKey, SecretKey, STS token, request Authorization signature, raw headers hoặc full PII vào SLS. RequestId đủ để tra OpenAPI Diagnostics với quyền phù hợp.

## 17. Bài thực hành tổng hợp: nâng ECS SDK và kiểm thử adapter

### 17.1. Phạm vi và quy tắc an toàn

Người học đóng vai platform engineer cần nâng ECS Java SDK trong ứng dụng quản lý danh sách ECS instances. Mục tiêu là chứng minh việc nâng SDK **không làm đổi behavior domain** và **không yêu cầu cloud thật cho unit/contract tests**.

| Yếu tố | Giá trị lab |
| --- | --- |
| Service | cloud-inventory (Spring Boot) |
| Operation | `DescribeInstances` (read-only) |
| Java | 21 |
| SDK ví dụ | `com.aliyun:ecs20140526:5.3.0` |
| Region | `cn-hangzhou` (giả định, thay bằng Region lab thật) |
| MaxResults | 2 trong fixture test |
| Domain port | `EcsQueryPort` |
| Domain type | `CloudVm` |
| Tool unit test | JUnit Jupiter, fake transport/Mockito tùy chọn |
| Adapter contract | WireMock JUnit Jupiter |
| Live test | Tùy chọn, chỉ RAM read-only trong lab |
| Runtime | Spring Boot 3.5/Java 21 demo; đối chiếu bản thật |
| Kinh phí dự kiến | **0** khi chỉ chạy offline tests |

**Không chạy API tạo/xóa ECS thật** trong bài lab. Nếu không có account cloud, vẫn hoàn thành đầy đủ bằng Maven/Gradle, unit/contract tests và báo cáo simulated/expected. Không dùng root AccessKey.

### 17.2. Sơ đồ bài thực hành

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

### 17.3. Nhiệm vụ A — Chọn phiên bản và lập inventory

1. Tra ECS SDK V2 trong Alibaba Cloud SDK Center.
2. Ghi Maven coordinates **groupId/artifactId/version**, API version, JDK requirement.
3. Ghi version **Tea/OpenAPI/Credentials** đã resolve bằng dependency tree; không đoán từ POM.
4. Ghi hiện trạng V1/V2 nếu có, version của Spring Boot, JUnit, WireMock, HTTP client.
5. Lưu before/after dependency tree dưới dạng artifact CI (không tạo file mới trong bước Worker này).

Mẫu:

| Artifact | Before | After | Reason | Owner |
| --- | --- | --- | --- | --- |
| `com.aliyun:ecs20140526` | Điền | 5.3.0 ví dụ | Bugfix/feature/security | App owner |
| `com.aliyun:tea-openapi` | Resolved | Resolved | Compatibility | Platform |
| `com.aliyun:credentials-java` | Resolved | Resolved | Credential refresh | Security |
| HTTP client | Resolved | Resolved | TLS/timeout | Platform |
| JDK | 21 | 21 | No simultaneous major upgrade | Platform |

### 17.4. Nhiệm vụ B — Tạo pom.xml với dependency pin

Dùng POM ở mục 3.1; thêm JUnit/Mockito/WireMock test-scoped, Maven Enforcer, CycloneDX tùy permission. Chạy trong **project lab**, không trong module-generator worker.

~~~bash
mvn -version
mvn dependency:tree -Dincludes=com.aliyun
mvn help:effective-pom
mvn -q -DskipTests package
~~~

Kiểm tra một bản version ECS SDK được chọn và common runtime không có conflict chưa giải thích.

### 17.5. Nhiệm vụ C — Tách port/domain

Tạo `CloudVm`, `EcsQueryPort` và `CloudVmInventoryService` như mục 5. Xác nhận:

- Không có import `com.aliyun.*` trong package domain/application.
- `list(region,pageSize)` reject invalid arguments trước SDK.
- Pagination giới hạn số trang, detect repeated NextToken.
- Các DTO public API không expose nguyên SDK generated model.
- Unit tests có thể new application service với fake port.

### 17.6. Nhiệm vụ D — Fake two-page inventory

Sử dụng dữ liệu giả:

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

Kỳ vọng service trả đúng 3 `CloudVm`, gọi 2 pages, không gọi endpoint thật. Bổ sung cases empty page, repeated token, missing id, page limit và invalid region. Lưu test runtime/coverage, không cần test tạo ECS thật.

### 17.7. Nhiệm vụ E — Kiểm tra request translation

Tạo fake `EcsSdkTransport` capture `DescribeInstancesRequest` và `RuntimeOptions`:

- `RegionId=cn-hangzhou`.
- `MaxResults=2`.
- First page không set NextToken hoặc null theo SDK contract.
- Second page set `NextToken=page-two`.
- `connectTimeout/readTimeout` trong ngưỡng lab.
- `autoretry=false` trong test baseline.

Đảm bảo adapter **không tự set RAM AccessKey** và không log Authorization.

### 17.8. Nhiệm vụ F — WireMock adapter contract

1. Chạy WireMock cổng động trên loopback.
2. Khởi tạo **ECS SDK thật** trỏ local endpoint, dùng test-only fake credentials.
3. Stub HTTP 200 theo schema ECS response.
4. Kiểm **SDK parses response** và adapter mapping chính xác.
5. Dùng request journal xác minh RegionId, MaxResults, NextToken và API action theo wire format SDK đã quan sát.
6. Thử response empty/malformed JSON, HTTP 403/429/503 và timeout.
7. Đảm bảo không có outgoing HTTP tới Alibaba Cloud domain từ suite này.

**Không coi local WireMock PASS là chứng minh IAM, signature server-side hay account activation đúng**.

### 17.9. Nhiệm vụ G — Mô phỏng conflict dependency

Trong **nhánh lab riêng**:

1. Dùng POM giả định có hai dependencies cùng kéo khác version `tea-openapi`.
2. Chạy `mvn dependency:tree -Dverbose`; ghi resolved version và omitted paths.
3. Chạy Maven Enforcer `requireUpperBoundDeps`/`dependencyConvergence` phù hợp.
4. Tạo **controlled bad version** nếu cần chứng minh method thiếu; không áp vào production.
5. Xác định phải nâng product SDK hay override common library.
6. Sửa bằng dependencyManagement và chạy adapter tests.
7. Lưu diff/justification.

Nếu cannot reproduce ClassNotFound/NoSuchMethod trên thực tế, **không bịa log**; mô tả expected failure graph và mitigation là đủ.

### 17.10. Nhiệm vụ H — Retry và error translation

| Synthetic error | Kỳ vọng |
| --- | --- |
| HTTP 403 | PERMISSION_DENIED, no retry |
| Network failure | TEMPORARILY_UNAVAILABLE/controlled error |
| HTTP 429 | THROTTLED, retry không vô hạn |
| Invalid JSON/empty body | INVALID_RESPONSE/UNKNOWN có audit |
| Too many pages | Pagination limit error |
| Repeated NextToken | Fail fast |
| Unknown error code | UNKNOWN, không swallow |

**Không retry mutation API trong lab**; chỉ đọc ECS, và phân tích trên giấy cách khác biệt với `RunInstances`.

### 17.11. Nhiệm vụ I — Tạo SBOM và scan

Trong project có plugin đã được review:

~~~bash
mvn -DskipTests package
mvn org.cyclonedx:cyclonedx-maven-plugin:2.9.3:makeAggregateBom
~~~

Sau khi generate, xem SBOM có `com.aliyun:ecs20140526`, `tea`, `tea-openapi` và `credentials-java` theo resolved versions hay không. Kèm version/digest của ứng dụng và **CVE scanner report** nếu môi trường có. Ghi rõ false positives/waivers có owner, không xóa bằng chứng.

### 17.12. Nhiệm vụ J — CI gate separation

Định nghĩa ba pipelines:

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

Chạy thử một PR lỗi dependency convergence để xác nhận CI fail. Ghi bằng chứng môi trường unit tests không có credentials và không có cloud egress.

### 17.13. Nhiệm vụ K — Live read-only smoke tùy chọn

Chỉ khi đã có cloud lab được phê duyệt:

1. Ghi **account/Region allowlist** ngoài source.
2. Dùng dedicated RAM role/STS read-only.
3. Chạy `DescribeInstances` với page size nhỏ và request timeout.
4. Không bắt buộc có ECS instance trong Region: **empty list là kết quả hợp lệ**.
5. Ghi RequestId, success/latency, identity và SDK/runtime versions đã redact.
6. Không tạo/xóa bất kỳ instance nào để làm data mẫu.
7. Nếu 403/429, dừng và điều tra, không retry vô hạn.

Nếu không có account/budget, ghi **NOT RUN – optional live verification**, không gọi live test là PASS.

### 17.14. Nhiệm vụ L — Canary và rollback checklist

Giả định cloud-inventory deploy trên ACK/ECS:

- App image digest pinned và Java version đúng.
- Monitor TeaException/TeaUnretryableException rate.
- Monitor OpenAPI call latency p95/p99, status 4xx/5xx.
- Monitor instances/page count variation và duplicate IDs.
- Monitor credential refresh failures, role identity và endpoint Region.
- Compare old/new adapter normalized output trên read-only fixtures.
- Có command revert artifact và không thực hiện destructive tests trong canary.

### 17.15. Nhiệm vụ M — Cleanup

- Dừng WireMock/local services sau tests.
- Không giữ fake credentials trong log/artifact.
- Nếu CI có token tạm, revoke/expire đúng policy.
- Không release MSE/ACK/ECS shared resources.
- Nếu có test infrastructure riêng được tạo theo approval, xóa đúng **resource ID đã ghi** và kiểm cost.
- Giữ SBOM, dependency tree, test reports và runbook ở kho artifacts được duyệt.

### 17.16. Báo cáo cần nộp

| Deliverable | Điều kiện đạt |
| --- | --- |
| Dependency inventory | Direct/transitive versions, source, compatibility |
| Build reproducibility | Pin/lock, Enforcer, no surprise versions |
| Architecture | Domain port → Alibaba adapter → SDK |
| Unit tests | Không cloud/AK, pagination và validation |
| Adapter tests | Request fields, runtime options, mapping/errors |
| Contract tests | WireMock SDK thật + schema/timeout/4xx/5xx |
| IAM and endpoint design | RAM role, Region, VPC/TLS and allowlist |
| Security | SBOM/CVE scan, no secrets, read-only access |
| Optional cloud smoke | Ghi PASS/NOT RUN đúng thực tế |
| Release | Canary, rollback, trace/request IDs |
| Cost/cleanup | Không tạo resources trái phép |

**Hoàn thành về kỹ thuật** là có test evidence và policy rõ, không phải “mvn package chạy xong”. Một dự án build xanh nhưng thiếu adapter contract test hoặc dùng root credentials vẫn chưa sẵn sàng production.

## 18. Case study: đổi SDK làm quản trị ECS lỗi chỉ ở production

### 18.1. Bối cảnh giả định

Một nền tảng internal platform viết Java có:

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

Đây là **case giả lập**, không phải sự cố Alibaba Cloud đã xảy ra tại tổ chức nào.

### 18.2. Nguyên nhân kỹ thuật

Trong `pom.xml`:

~~~text
ecs20140526 update
  └── expects Tea/Credentials runtime method M

Other transitive dependency branch
  └── Maven resolves older Credentials jar missing method M
~~~

Unit tests dùng Mockito đã mock `Client.describeInstances(...)`; không có test thực sự đi qua SDK signing/serialization. Build xanh nhưng runtime classpath không tương thích.

### 18.3. Khôi phục có kiểm soát

1. Stop job có quyền write trên cloud-control-api nếu có side effects.
2. Ghi commit/image digest, dependency tree artifact từ release đang lỗi.
3. Lọc dependency tree cho `credentials-java`, `tea-openapi` và xác minh version runtime.
4. Rollback image về version đã qua staging smoke và adapter contract.
5. Đối soát cloud operations đã thực hiện trước rollback theo RequestId/operation ID.
6. Ở branch fix, thống nhất versions theo compatibility, không chỉ copy bản mới nhất.
7. Thêm WireMock contract test khởi tạo real SDK Client và parse ECS fixture.
8. Bật Enforcer/lock; tạo SBOM và dependency diff.
9. Chạy read-only integration test trên lab account và canary.
10. Chỉ triển khai toàn bộ khi runtime metrics/response schema ổn định.

### 18.4. So sánh trước và sau cải tiến

| Vấn đề | Trước | Sau |
| --- | --- | --- |
| SDK nằm đâu? | Nhiều business classes import SDK | Một infrastructure adapter |
| Version policy | Multiple implicit transitive versions | Pin, dependency graph review |
| Test behavior | Mockito mọi SDK client calls | Unit fake + real SDK WireMock contract |
| Cloud test | CI với shared AccessKey | Optional lab read-only STS role |
| Release gates | Compile/pass | Enforcer, contract, SBOM, smoke |
| Rollback | Redeploy JAR và hy vọng | Pin digest, version and resource reconciliation |
| Error mapping | Raw TeaException | Domain categories, safe diagnostics |
| Observability | Generic 500 | Product, Region, RequestId, attempts |

### 18.5. Giả định thứ hai: version đúng nhưng endpoint sai

Ngay cả khi dependencies không xung đột, adapter có thể dùng:

~~~text
Config endpoint: ecs.cn-hangzhou.aliyuncs.com
Runtime RegionId:  cn-beijing
Resource actual Region: cn-beijing
~~~

Kết quả có thể sai Region, rejected/misrouted OpenAPI request hoặc data rỗng, tùy API. **Không phải mọi lỗi cloud adapter đều là dependency**. Trước khi force upgrade, kiểm Region/endpoint, RAM identity và SDK error code.

**Bài học cốt lõi:** Test đúng tầng. Fake port xác minh domain logic, WireMock xác minh SDK adapter serialization/mapping, live staging smoke xác minh quyền/network/service thực. Không tầng nào thay hoàn toàn cho hai tầng còn lại.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách đúng |
| --- | --- | --- |
| Dùng `LATEST`/`RELEASE`/dynamic dependency trong prod | Build hôm nay và ngày mai khác nhau | Pin/lock versions |
| Copy artifactId/version sai từ blog cũ | Dependency không tìm thấy/SDK V1 | Tra SDK Center đúng product/API version |
| Nhầm `ecs20140526` với Maven release number | Nâng sai artifact | Phân biệt API version và JAR version |
| Trộn Classic V1 imports với V2 client | Compile/runtime lỗi | Migration adapter, dùng package riêng |
| Coi async SDK giống synchronous SDK | Builder/model/runtime không tương thích | Chọn đúng SDK family |
| Thêm mọi Tea jar bản mới nhất trực tiếp | Binary conflict | Quản lý common runtime có kiểm thử |
| Dùng BOM nhưng tưởng đã thêm dependency | ClassNotFoundException | Khai báo trong dependencies |
| Dùng Enforcer rule và tắt hết khi fail | Che xung đột tương lai | Phân tích graph, waiver hữu hạn |
| Chỉ đọc pom.xml, không xem resolved tree | Bỏ qua transitive version thực | `dependency:tree`/`dependencyInsight` |
| Nâng JDK/Boot/SDK/endpoint cùng lúc | Khó debug | Incremental PR/canary |
| Fix NoSuchMethodError bằng xóa .m2 toàn bộ | Không sửa version selection | Diagnose runtime classpath |
| Exclude `tea-openapi` không replacement | Missing classes | Only compatible overrides |
| Chỉ chạy compile trên SDK upgrade | Runtime/signing errors lọt prod | Contract tests + smoke |
| Business code import `DescribeInstancesResponse` | Domain coupling | Port + normalized DTO |
| Controller trả raw SDK response | Lộ metadata/schema churn | Domain response DTO |
| Mock mọi SDK method, không chạy SDK thật | Không phát hiện binary contract lỗi | WireMock với real client |
| Test dùng production credentials | Nguy cơ write/PII/chi phí | Offline tests no-credential |
| Live test chạy mặc định trong PR | Leak credentials, quota/charge | Allowlist + trusted pipeline |
| Dùng root AccessKey để kiểm read-only | Quyền quá rộng | STS/RAM role scoped |
| Dùng default chain không kiểm identity | Test gọi nhầm account | Check role/account allowlist |
| Log `getLastRequest()` nguyên văn | Lộ signed headers | Redact, log RequestId/category |
| Tắt TLS verification để chữa lỗi | MITM/credential leak | Fix truststore/endpoint |
| User tự nhập endpoint URL bất kỳ | SSRF/credential leak | Allowlisted region/endpoint |
| Đặt public endpoint khi có VPC endpoint phù hợp | Network/cost/security risks | Verify product-specific VPC |
| Bỏ qua NextToken/MaxResults | Mất dữ liệu/infinite loop | Token-loop guard/maxPages |
| Bắt `Exception` rồi return empty list | Giả “không có ECS” khi 403 | Typed errors, no silent fallback |
| Retry 403/400 | Tốn quota vô ích | Fix permission/parameters |
| SDK + app + Gateway đều retry | Retry amplification | One retry owner/deadline |
| Retry RunInstances mù sau timeout | Tạo ECS trùng | ClientToken/reconcile khi supported |
| Unit test gọi thật ECS để có 2 pages | Cần tạo resources có phí | Fake pages offline |
| WireMock 200 PASS coi như IAM OK | Cloud auth chưa được kiểm | Optional read-only smoke |
| Dùng Pact provider verification cho Alibaba | Không có Alibaba Pact provider | Contract fixtures + docs + staging |
| Tắt scanner vì false positives | Bỏ qua CVE thực | Review reachability/waivers |
| Không lưu SBOM/artifact digest | Không truy được runtime jar | Archive SBOM/digest/dependency graph |
| Rollback code nhưng bỏ resource đã tạo | Orphan resources/cost | Operation journal/reconciliation |
| Xóa resources bằng wildcard prefix | Xóa nhầm của người khác | Exact resource ID + owner |

## 20. Câu hỏi tự kiểm tra

**1. Tại sao cần quản lý phiên bản Alibaba Cloud SDK một cách có kiểm soát?**

Vì product SDK kéo transitive Tea/Credentials/HTTP libraries; một xung đột runtime có thể gây lỗi khi gọi OpenAPI dù code compile thành công. Pin/lock, dependency tree, adapter tests và canary ngăn lỗi lọt vào production.

**2. API version trong `ecs20140526` có phải là phiên bản JAR?**

Không. Nó biểu thị API version **2014-05-26**; version JAR là phần Maven coordinates phía sau, ví dụ **5.3.0**.

**3. V1 Classic Java SDK khác V2 Darabonba ở đâu?**

V1 chủ yếu có `com.aliyuncs.*` và artifacts `aliyun-java-sdk-*`, trong khi V2 dùng `com.aliyun.<product><apiversion>.*`, Tea/OpenAPI runtime và generated request/response; APIs không thay thế trực tiếp.

**4. Có thể cài V1 và V2 cùng một ứng dụng không?**

Có thể trong giai đoạn migration nếu dùng coordinates/packages riêng, nhưng phải kiểm conflicts/common runtimes và không nhầm client/request models.

**5. SDK asynchronous có phải cùng Client class của ECS V2 synchronous không?**

Không. SDK async có Maven coordinates, packages, request/response builders và credential types khác; cần chọn một family và test tương ứng.

**6. Direct dependency và transitive dependency khác nhau thế nào?**

Direct được khai báo trong project; transitive được kéo từ dependency của dependency. Tất cả ảnh hưởng runtime classpath và supply-chain risk.

**7. `dependencyManagement` có tự tải ECS SDK vào classpath không?**

Không. Nó quản lý version/scope; project vẫn cần khai báo artifact dưới `dependencies` hoặc được kéo theo từ dependency khác.

**8. BOM và SBOM khác nhau thế nào?**

Maven BOM chỉ định tập versions/constraints; SBOM ghi nhận các components trực tiếp/gián tiếp đã giải quyết và đóng gói để audit, scan và provenance.

**9. Vì sao Maven có thể chọn Tea version thấp hơn kỳ vọng?**

Maven dependency mediation có nguyên tắc nearest definition và thứ tự khi cùng độ sâu; không nhất thiết chọn highest version.

**10. Lệnh Maven nào để xem xung đột trực tiếp/gián tiếp?**

`mvn dependency:tree -Dverbose`, có thể lọc `-Dincludes=com.aliyun`; xem thêm effective POM và JAR runtime.

**11. Enforcer `dependencyConvergence` và `requireUpperBoundDeps` khác gì?**

Convergence yêu cầu các đường phụ thuộc vào cùng artifact thống nhất version; upper bound rule yêu cầu resolved version không thấp hơn upper bound đã khai báo transitively.

**12. Có nên tự exclude `tea-openapi` để chữa NoSuchMethodError không?**

Không. Exclusion không có replacement compatible thường gây ClassNotFound. Phải hiểu dependency graph và test method compatibility.

**13. Gradle version catalog có tự khóa resolved transitive versions không?**

Không. Version catalog tập trung coordinates; platform/constraints và dependency locking mới giúp điều khiển/khóa resolution theo Gradle.

**14. Vì sao không dùng dynamic dependency version kiểu `5.+` trong release?**

Vì build với source giống nhau có thể resolve một version khác ngày sau, làm production behavior và security reproducibility khó kiểm soát.

**15. Port trong hexagonal architecture là gì?**

Là interface mô tả nhu cầu của domain/application không phụ thuộc cloud SDK, ví dụ `EcsQueryPort.listPage`; adapter triển khai port bằng SDK.

**16. Tại sao không trả `DescribeInstancesResponse` từ REST controller?**

Nó làm public API phụ thuộc generated schema, dễ lộ metadata và bị breaking changes khi nâng SDK; nên map sang domain/response DTO.

**17. Adapter có nên chịu trách nhiệm phân trang toàn bộ 10.000 trang không?**

Adapter nên fetch/map một page; application định nghĩa policy số trang/records/memory cap và kết quả mong muốn. Có thể stream thay vì gom vào RAM.

**18. NextToken lặp lại có nguy cơ gì?**

Infinite loop, chi phí OpenAPI, hết quota. Phải detect token lặp và maxPages.

**19. Kết quả không có ECS instances nghĩa là region rỗng hay thiếu quyền?**

Chỉ được kết luận rỗng khi API trả **successful empty result**. HTTP 403/timeout không được map thành empty list.

**20. Unit test tốt cho application service có gọi Alibaba Cloud thật không?**

Không. Nó dùng fake port, test validation, pagination và business behavior, không cần network hoặc credentials.

**21. Mockito mock SDK method có đủ kiểm serializing/signing không?**

Không. Mock bỏ qua implementation SDK; cần adapter contract test dùng SDK thật qua HTTP stub.

**22. WireMock là loại test nào trong kiến trúc này?**

Local adapter/protocol contract test: SDK thực gửi HTTP tới stub để kiểm request/response/error handling, nhưng không chứng minh IAM/Region/server-side signature thật.

**23. Nếu WireMock trả HTTP 200, có chắc tài khoản Alibaba Cloud đủ RAM quyền không?**

Không. Cần live read-only integration test trong lab account được phê duyệt.

**24. Vì sao tests không nên dùng production AccessKey?**

Có thể rò rỉ secrets, ghi đè cloud resources, phá quota/tốn phí và làm CI không đáng tin. Offline tests không cần AK.

**25. Credential provider chain có thể gây lỗi identity như thế nào?**

Một static AK trong env có thể được ưu tiên hơn OIDC/RAM role lab, khiến test truy cập nhầm account. Cần xác minh actual identity.

**26. Trên ECS/ACK nên ưu tiên loại credentials nào?**

RAM role/STS/OIDC/workload identity theo nền tảng hỗ trợ, với least privilege và token refresh; không gắn root AccessKey vào source/container.

**27. Vì sao không nhận endpoint URL tùy ý từ HTTP request của user?**

Nguy cơ SSRF/credential exfiltration, Region confusion, TLS/proxy sai. Endpoint nên được lựa chọn từ allowlist server-side.

**28. `Config.setEndpoint` khác `setRegionId` thế nào?**

setEndpoint chỉ định endpoint cụ thể; setRegionId có thể giúp SDK resolve endpoint khi không setEndpoint. VPC endpoint phải tra từ product docs, không tự ghép chuỗi.

**29. Java V2 SDK connectTimeout/readTimeout nào ưu tiên cao hơn?**

Theo docs, `RuntimeOptions` cho request ưu tiên hơn `Config`, rồi mới tới default.

**30. V2 SDK có tự retry mọi lỗi business 4xx không?**

Không. Docs mô tả auto retry hướng tới network failures khi được bật; business errors như invalid params/resource missing cần xử lý riêng.

**31. Tại sao tránh SDK retry và application retry cùng lúc?**

Số physical attempts có thể nhân lên, vượt API quotas, làm timeout/cost tăng; phải chọn retry owner và total deadline.

**32. Khi `TeaException` xuất hiện, nên ghi những gì?**

Error code, sanitized message/category, RequestId, operation, Region, duration, retry attempts; không log credentials/Authorization/full sensitive payload.

**33. `TeaUnretryableException` chứng minh OpenAPI business đã thất bại hoàn toàn chưa?**

Không. Nó thường phản ánh network/request outcome không chắc chắn; với mutation operation, cloud side effect có thể đã xảy ra.

**34. Vì sao cần idempotency/clientToken khi tạo tài nguyên?**

Khi timeout/response mất, retry mù có thể tạo duplicate resources; phải dùng client token nếu product API hỗ trợ và reconcile resource states.

**35. Live read-only integration test cần điều kiện gì trước khi chạy?**

Environment flag rõ ràng, account/Region allowlist, dedicated RAM read-only role, short-lived credentials, bounded timeout/QPS và no mutation.

**36. Thế nào là “destructive test” và tại sao không chạy mặc định?**

Test gọi API tạo/xóa/sửa tài nguyên; có thể phát sinh phí hoặc làm hỏng trạng thái. Chỉ chạy trong dedicated sandbox với approval, ownership, tags, max cost và cleanup.

**37. Testcontainers có thay thế Alibaba ECS live tests được không?**

Không. Nó mô phỏng được các dependencies như MySQL/Redis, không mô phỏng đầy đủ Alibaba ECS OpenAPI IAM, signing, Region và control-plane behavior.

**38. Tại sao cần lưu SBOM và image digest cùng release?**

Để xác định chính xác code/runtime và direct/transitive components đã deploy khi điều tra lỗi/có CVE, thay vì đoán theo POM trên branch hiện tại.

**39. Một bản SDK upgrade compile PASS có đồng nghĩa production-safe không?**

Không. Cần runtime adapter/HTTP contract, credential, network, Region và canary validation, plus rollback/reconciliation plan.

**40. Điều kiện đóng sự cố SDK version regression là gì?**

Version graph ổn định, lỗi runtime được sửa, adapter contract PASS, live read-only smoke PASS hoặc NOT RUN có lý do, service SLO hồi phục, cloud mutation states được đối soát và artifacts/waiver/rollback được ghi lại.

## 21. Thuật ngữ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Alibaba Cloud SDK V1 (Classic)** | SDK cũ có các gói `com.aliyuncs.*` |
| **Alibaba Cloud SDK V2 (Darabonba)** | SDK generated Tea/OpenAPI theo product API version |
| **Java Async SDK** | SDK asynchronous riêng, package/client/credential types khác |
| **OpenAPI** | API điều khiển tài nguyên/dịch vụ Alibaba Cloud |
| **SDK Center** | Portal tra product SDK, version, install và API metadata |
| **API Version** | Phiên bản operation API gắn product, ví dụ ECS 2014-05-26 |
| **Artifact Version** | Phiên bản phát hành JAR cụ thể trên Maven |
| **Maven Coordinates** | Group ID + Artifact ID + version (+ classifier/type khi có) |
| **Direct Dependency** | Thư viện được khai báo trực tiếp |
| **Transitive Dependency** | Thư viện được kéo theo từ phụ thuộc khác |
| **Dependency Graph** | Đồ thị tất cả dependencies thực được chọn |
| **Dependency Mediation** | Quy tắc Maven chọn một version khi có xung đột |
| **BOM (Bill of Materials)** | Định nghĩa tập dependency versions cho build |
| **SBOM (Software Bill of Materials)** | Danh sách components của artifact để audit/security |
| **dependencyManagement** | Maven mechanism quản lý versions và dependency settings |
| **Version Catalog** | Gradle mechanism tập trung coordinates/version aliases |
| **Gradle Platform** | Dependency constraints alignment của Gradle |
| **Dependency Locking** | Khóa resolved dependency versions để build ổn định |
| **Maven Enforcer** | Plugin áp build rules về JDK, dependencies, versions |
| **dependencyConvergence** | Rule yêu cầu dependency graph hội tụ version |
| **requireUpperBoundDeps** | Rule tránh resolved dependency thấp hơn upper bound |
| **Exclusion** | Loại một transitive artifact có chủ đích |
| **Binary Compatibility** | Runtime method/class signatures tương thích |
| **NoSuchMethodError** | JVM không tìm thấy method mà bytecode gọi |
| **ClassNotFoundException** | JVM/classloader không tìm thấy class |
| **Shading/Fat JAR** | Đóng gói/gộp dependencies vào release artifact |
| **Hexagonal Architecture** | Kiến trúc domain ports và infrastructure adapters |
| **Port** | Interface độc lập SDK mô tả một nhu cầu ứng dụng |
| **Adapter** | Triển khai port bằng SDK/HTTP/DB cụ thể |
| **Anti-Corruption Layer** | Tầng chuyển model/errors ngoài thành domain model |
| **DTO/Record** | Cấu trúc dữ liệu trao đổi/giá trị trong Java |
| **SDK Transport Seam** | Interface mỏng dùng giả lập SDK calls trong tests |
| **DescribeInstances** | ECS OpenAPI liệt kê thông tin ECS instances |
| **RegionId** | Mã Region áp dụng cho lời gọi/resource |
| **Endpoint** | Host/API service address dùng gọi OpenAPI |
| **VPC Endpoint** | Endpoint truy cập qua mạng VPC theo sản phẩm |
| **NextToken/MaxResults** | Cơ chế phân trang token-based ECS |
| **Eventual Consistency** | Dữ liệu có thể chưa phản ánh thay đổi ngay lập tức |
| **TeaException** | Exception cho lỗi OpenAPI/business theo SDK V2 |
| **TeaUnretryableException** | Exception thường liên quan network retries đã cạn |
| **RuntimeOptions** | Cấu hình timeout/retry/proxy cho lần gọi SDK V2 |
| **Credentials Provider** | Đối tượng lấy/refresh STS/AccessKey theo nguồn |
| **Default Credential Chain** | Chuỗi thứ tự thử credential sources |
| **RAM/STS/OIDC** | Access control, token tạm và identity federation |
| **IMDSv2** | Cơ chế instance metadata được bảo vệ |
| **TLS/mTLS** | Mã hóa và (tùy chế độ) xác thực kết nối |
| **RequestId** | Mã yêu cầu từ Alibaba Cloud để tra OpenAPI Diagnostics |
| **Unit Test** | Test logic trong process, không phụ thuộc cloud |
| **Fake/Mock** | Thay dependency bằng implementation giả hoặc behavior stub |
| **Contract Test** | Kiểm mô tả và serialization giữa adapter và protocol/schema |
| **WireMock** | HTTP stub server thường dùng trong integration/contract tests |
| **Testcontainers** | Chạy local containers của phụ thuộc như database trong tests |
| **Integration Test** | Kiểm nhiều thành phần thực, có thể gọi staging cloud |
| **Smoke Test** | Kiểm nhanh một đường gọi trọng yếu trên môi trường gần thực |
| **Test Pyramid** | Tổ chức nhiều unit, ít integration, rất ít E2E |
| **CI/CD Gate** | Điều kiện kiểm tra bắt buộc trước promotion/deploy |
| **Canary Release** | Phát hành cho phần nhỏ traffic trước rollout toàn bộ |
| **Rollback/Reconciliation** | Trả code về bản cũ và đối soát side effects còn lại |
| **CVE/VEX** | Vulnerability identifier / Vulnerability Exploitability Exchange |
| **Artifact Digest** | Hash định danh build/container release |
| **Provenance** | Bằng chứng build inputs/outputs và nguồn gốc artifact |
| **Idempotency** | Lặp cùng ý định không tạo side effect trùng |
| **ClientToken** | Token chống trùng khi OpenAPI mutation hỗ trợ |
| **Throttling/Backoff** | Giới hạn QPS và thời gian chờ trước retry |
| **SLS/ARMS/CloudMonitor** | Logging/tracing/cloud monitoring trên Alibaba Cloud |

## Tài liệu tham khảo chính thức

Các nguồn được tham khảo cho môi trường **2026**, ưu tiên Alibaba Cloud SDK/OpenAPI Documentation, Apache Maven/Gradle, WireMock và CycloneDX. Các Java API, phiên bản Maven plugins, SDK security defaults và ECS/VPC endpoint có thể thay đổi theo Region, product version và runtime. **Hãy tra SDK Center/Maven Central để chọn phiên bản được hỗ trợ khi làm production, không coi phiên bản ví dụ trong bài là luôn mới nhất**.

### A. Alibaba Cloud Java SDK V2 và OpenAPI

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

### B. Maven và Gradle

15. [Apache Maven – Introduction to dependency mechanism, BOM và mediation](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism).
16. [Apache Maven Enforcer – dependencyConvergence](https://maven.apache.org/components/enforcer/enforcer-rules/dependencyConvergence.html).
17. [Apache Maven Enforcer – requireUpperBoundDeps](https://maven.apache.org/components/enforcer/enforcer-rules/requireUpperBoundDeps.html).
18. [Gradle – Dependency locking](https://docs.gradle.org/current/userguide/dependency_locking.html).
19. [Gradle – Platforms and version alignment](https://docs.gradle.org/current/userguide/platforms.html).

### C. Kiểm thử và SBOM

20. [WireMock – JUnit 5/Jupiter extension](https://wiremock.org/docs/junit-jupiter/).
21. [CycloneDX Maven plugin – Aggregate SBOM](https://cyclonedx.github.io/cyclonedx-maven-plugin/index.html).

### Tổng kết

Quản lý dependency và kiểm thử cloud adapter hiệu quả dựa trên **ba nguyên tắc**: **phiên bản SDK/runtime phải có nguồn gốc, được pin và kiểm tra classpath thực tế**; **domain không phụ thuộc trực tiếp generated SDK models**, mà giao tiếp qua port và adapter chuyển đổi request/response/errors; và **tests phải được phân tầng** — unit tests không cần credentials, adapter contract tests dùng SDK thật với HTTP stub, integration tests chỉ đọc trong cloud lab với RAM role được phê duyệt. Khi nâng cấp, phải có dependency graph diff, CI/SBOM/security gates, timeout/retry policy, RequestId diagnostics, canary và rollback **kèm đối soát tài nguyên đã thay đổi**. Một build xanh **không đủ chứng minh** ứng dụng đã an toàn khi gọi Alibaba Cloud OpenAPI.

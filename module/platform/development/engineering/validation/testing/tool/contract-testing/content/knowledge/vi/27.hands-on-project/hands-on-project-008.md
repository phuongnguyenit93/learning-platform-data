# Đóng gói và sử dụng stub từ một repository artifact

Trong hệ thống Java/Spring có nhiều service phát hành độc lập, consumer thường cần kiểm thử HTTP client mà không phải khởi động provider thật. Spring Cloud Contract (SCC) hỗ trợ tạo **stub mappings** từ contract Groovy/YAML, đóng gói chúng thành artifact có thể phân phối và cho consumer tải/chạy qua **Stub Runner**.

Quy trình này biến stub từ một file fixture cục bộ thành một sản phẩm có version và nguồn gốc rõ ràng. Provider team tạo stub artifact từ contract source, kiểm chứng provider implementation, đóng gói và publish lên Maven-compatible repository. Consumer team chọn đúng artifact version, cấu hình Stub Runner tải nó và gọi HTTP client thật đến stub server.

Cần phân biệt ba hoạt động:

- **Generate/package:** tạo stub mappings và JAR từ contract source.
- **Verify provider:** chạy generated provider tests trên implementation thật để xác nhận provider đáp ứng contract.
- **Publish/consume:** phân phối artifact lên repository và tải một version xác định vào consumer tests.

Stub JAR có thể được tạo ngay cả khi provider verification chưa chạy hoặc thất bại, tùy build lifecycle. Vì vậy, publication pipeline cần đặt quality gate buộc provider verification PASS trước khi công bố artifact như một bản stub đã được xác minh.

Bài thực hành thuộc chương **Thực hành tổng hợp** của mô-đun contract testing trong Java/Spring với Pact, Pact Broker và Spring Cloud Contract. Chúng ta sẽ đi từ contract source đến stub JAR, repository, consumer test dùng Stub Runner, CI/CD, bảo mật credentials và xử lý lỗi thường gặp.

## 1. Kiến trúc tổng thể

Xét Inventory Service là provider và Order Service là consumer. Inventory Service công bố API tạo reservation. Order Service cần kiểm thử HTTP client mà không phải khởi động provider trong mỗi consumer build.

```mermaid
flowchart TD
    A[Provider source + SCC contracts] --> B[Generate provider tests]
    A --> C[Generate stub mappings]
    B --> D[Run tests against real provider]
    D --> E{Verification PASS?}
    E -->|No| X[Block release]
    E -->|Yes| F[Package stub JAR]
    C --> F
    F --> G[Scan + provenance + version]
    G --> H[Publish Maven artifact]
    H --> I[Consumer CI / Stub Runner]
    I --> J[Start versioned stub server]
    J --> K[Real consumer HTTP client]
    K --> L[Consumer assertions]
```

SCC sử dụng cùng một contract source để tạo hai đầu ra có vai trò khác nhau:

| Đầu ra | Ai sử dụng | Mục đích |
|---|---|---|
| Generated provider tests | Provider CI | Gọi provider implementation và so sánh response với contract |
| Stub mappings/JAR | Consumer CI | Mô phỏng provider boundary để kiểm thử consumer client |

Stub Runner resolve artifact theo Maven coordinates, khởi chạy stub server và quản lý lifecycle trong test. Với HTTP stubs, runtime thường dựa trên WireMock. Consumer không cần tự chép mapping JSON vào từng repository.

## 2. Chọn contract làm nguồn tạo stub

Ví dụ contract Groovy cho API tạo reservation:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Create a reservation for an order'

    request {
        method POST()
        url '/api/reservations'

        headers {
            contentType(applicationJson())
            accept(applicationJson())
        }

        body(
            orderId: 'ord-test-801',
            sku: 'SKU-TEST-801',
            quantity: 2
        )
    }

    response {
        status CREATED()

        headers {
            contentType(applicationJson())
            header(
                'Location',
                '/api/reservations/res-test-801'
            )
        }

        body(
            reservationId: 'res-test-801',
            status: 'RESERVED',
            quantity: 2
        )
    }
}
```

Contract mô tả một interaction mà consumer cần: POST request với JSON body, response HTTP 201, Content-Type, Location và JSON body. SCC dùng contract này để tạo stub mapping. Khi consumer gửi request khớp điều kiện, stub trả response được định nghĩa.

Dữ liệu trong ví dụ là synthetic. Contract/stub artifact có thể được lưu trong repository và chia sẻ giữa nhiều nhóm, vì vậy không dùng access token, password, email khách hàng hoặc payload production thật.

### 2.1. Contract cần đủ cụ thể cho consumer

Trước khi publish, xem consumer thực sự phụ thuộc điều gì:

- Method và path.
- Query parameters nếu có.
- Content-Type và Accept.
- Request body field/type.
- Response status.
- Header như Location, ETag hoặc Retry-After nếu client dùng.
- Response body field/type.
- Error scenarios quan trọng.
- Matching rules cho ID/time động.

Không đưa toàn bộ API schema vào từng stub nếu consumer chỉ cần một phần nhỏ. Contract phải bảo vệ interaction cần thiết và tránh coupling không cần thiết.

## 3. Cấu trúc provider project

Một cách tổ chức thường gặp:

```text
inventory-service/
  src/
    main/
      java/
        com/example/inventory/
    test/
      java/
        com/example/inventory/contracts/
          ContractTestBase.java
      resources/
        contracts/
          reservations/
            createReservation.groovy
            reservationNotFound.groovy
  build.gradle
```

SCC plugin thường được cấu hình để đọc contract từ test resources của provider. Đường dẫn thực tế có thể tùy chỉnh; không coi convention này là bắt buộc cho mọi build.

Provider project nên giữ:

- Contract source và review history.
- Base class/provider state setup.
- Generated provider test source trong build output.
- Plugin/dependency versions được pin hoặc quản lý qua BOM.
- Cấu hình đóng gói stub artifact.
- Cấu hình publication tới artifact repository.

Generated Java source và stub mappings là build outputs. Không chỉnh tay các file được sinh ra; thay đổi behavior bằng contract source, plugin config hoặc provider test base.

## 4. Provider verification trước khi phát hành stub

Một contract có thể sinh stub mà không chứng minh provider implementation đáp ứng contract. Vì thế, provider CI cần chạy generated tests trên provider boundary thật.

Ví dụ base class cho Spring MVC/MockMvc:

```java
package com.example.inventory.contracts;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class ContractTestBase {

    @Autowired
    private MockMvc mockMvc;

    @BeforeEach
    void configureMockMvc() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

Generated test cần gọi controller/HTTP boundary thật trong Spring test context. Base class có thể chuẩn bị database fixture hoặc provider state bằng dữ liệu tổng hợp, nhưng không nên mock toàn bộ controller/service để luôn trả JSON trong contract.

Publication policy nên phân biệt:

1. Contract được parse.
2. Generated tests được sinh.
3. Generated tests compile.
4. Generated tests thực sự execute.
5. Tất cả scenarios bắt buộc PASS.
6. Stub JAR được package.
7. Artifact được scan và publish.

**Không dùng “stub JAR tồn tại” làm bằng chứng provider verification PASS.**

## 5. Gradle: sinh và đóng gói stub JAR

Với Gradle, SCC plugin cung cấp task sinh provider tests và task đóng gói stubs. Trong nhiều cấu hình Gradle plugin, task đóng gói thường có tên `verifierStubsJar`; tên task và wiring có thể khác theo SCC version.

Ví dụ khung cấu hình:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot'
    id 'org.springframework.cloud.contract'
    id 'maven-publish'
}

dependencies {
    testImplementation(
        'org.springframework.cloud:spring-cloud-starter-contract-verifier'
    )
}

contracts {
    baseClassForTests =
        'com.example.inventory.contracts.ContractTestBase'
}
```

Ví dụ chỉ minh họa cấu trúc. Project thực tế cần khai báo plugin version, Spring Cloud dependency management, JDK/toolchain và test framework tương thích.

Có thể khai báo publication cho stub artifact nếu plugin/build configuration không tự đăng ký publication theo cách dự án cần. Cấu trúc khái niệm:

```groovy
publishing {
    publications {
        stubs(MavenPublication) {
            artifact(
                tasks.named('verifierStubsJar')
            ) {
                classifier = 'stubs'
            }
        }
    }

    repositories {
        maven {
            name = 'contracts'
            url = uri(
                'https://artifacts.example.test/repository/contracts'
            )
            credentials {
                username = providers
                    .environmentVariable('ARTIFACT_REPO_USER')
                    .orNull
                password = providers
                    .environmentVariable('ARTIFACT_REPO_TOKEN')
                    .orNull
            }
        }
    }
}
```

Đây là minh họa publication model; kiểm tra plugin SCC version đang dùng có tự tạo MavenPublication, classifier hoặc task artifact riêng hay không để tránh đăng ký trùng. Cũng cần xác nhận artifact thực sự được publish là JAR stub với classifier `stubs`, không phải application JAR thông thường.

### 5.1. Kiểm tra artifact trước publish

Trước khi upload, cần xác minh:

- Artifact extension là JAR.
- Classifier đúng là `stubs`.
- Coordinates đúng groupId/artifactId/version.
- JAR có stub mappings được sinh từ contract source.
- Không có file ngoài dự kiến.
- Artifact được tạo từ đúng provider commit/contract revision.
- Provider verification report gắn với cùng build inputs.

Đường dẫn build output và task names thay đổi theo plugin version. Dùng output/log của build hiện tại làm nguồn xác định, không hardcode một path lấy từ dự án khác.

## 6. Maven: tạo stub artifact cùng version provider

Với Maven, SCC Maven plugin có thể generate provider tests và stub mappings. Plugin goals/executions được gắn với lifecycle theo version/cấu hình. Một cấu hình khung:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-contract-maven-plugin</artifactId>
      <extensions>true</extensions>
      <configuration>
        <baseClassForTests>
          com.example.inventory.contracts.ContractTestBase
        </baseClassForTests>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Verifier dependency trong test scope:

```xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-contract-verifier</artifactId>
  <scope>test</scope>
</dependency>
```

Version plugin và dependency cần tương thích với Spring Boot/Spring Cloud release train. Quá trình package thường có thể attach stub artifact với classifier `stubs`, nhưng cách attach và goal sinh stubs cần kiểm tra theo plugin version.

Một release pipeline Maven có thể chạy lifecycle từ clean đến verify trước, sau đó deploy artifact đã được xác minh. Cần bảo đảm deploy job dùng đúng source/build output và không bỏ qua test bằng flags như `skipTests` hoặc `maven.test.skip`.

### 6.1. Phân biệt application JAR và stub JAR

Provider project có thể tạo:

- Application JAR: chạy Inventory Service.
- Test reports/generated tests: bằng chứng provider verification.
- Stub JAR: chứa mappings dùng bởi consumer.

Ba đầu ra có thể được phát hành cùng version nhưng không có cùng nội dung hoặc mục đích. Consumer Stub Runner cần artifact classifier phù hợp, thường là `stubs`, chứ không phải application JAR.

## 7. Maven coordinates của stub artifact

Một artifact Maven được định danh bởi:

- `groupId`
- `artifactId`
- `version`
- `classifier` (nếu có)
- `extension`

Ví dụ:

```text
groupId:    com.example
artifactId: inventory-service
version:    4.2.0
classifier: stubs
extension:  jar
```

Consumer tham chiếu artifact dạng:

```text
com.example:inventory-service:4.2.0:stubs
```

Đây là tọa độ minh họa. Tên group/artifact/version cần theo naming policy của tổ chức. Version phải xác định chính xác provider/contract revision đã tạo stub.

### 7.1. Không dùng version trôi nổi cho build cần tái lập

Các dạng version như `+`, `latest`, hoặc snapshot thay đổi nội dung có thể khiến cùng một commit consumer tải các stub khác nhau ở những lần chạy khác nhau.

Trong release/CI gate, ưu tiên pin version bất biến:

```text
com.example:inventory-service:4.2.0:stubs
```

Nếu team dùng commit SHA làm version, cần giữ định dạng Maven hợp lệ và có quy ước nhất quán. Không overwrite cùng version bằng nội dung mới. Khi contract thay đổi, publish một version mới.

## 8. Publish lên Maven-compatible repository

Stub artifact có thể được lưu ở:

- Maven repository nội bộ.
- Nexus/Artifactory hoặc dịch vụ tương đương.
- GitHub Packages/GitLab Package Registry nếu hỗ trợ Maven format.
- Local Maven repository cho development.
- Repository proxy/cache được tổ chức quản lý.

Trong provider CI, publication thường diễn ra sau provider verification và artifact inspection. Một artifact publish thành công cần truy vết được provider version, contract revision, build ID và digest.

Ví dụ metadata phát hành:

```text
Provider: InventoryService
Provider commit: 82d9b17c...
Contract revision: 4f2c301a...
SCC version: pinned-compatible-version
Provider verification: PASSED
Generated tests executed: 8
Generated tests failed: 0
Stub coordinates: com.example:inventory-service:4.2.0:stubs
Artifact digest: sha256:<computed-digest>
```

Các giá trị trên chỉ minh họa. Không ghi credentials hoặc dữ liệu cá nhân vào metadata.

### 8.1. Local repository và remote repository

Trong development, provider có thể cài artifact vào local Maven repository để consumer thử:

- Gradle: publication local Maven hoặc `publishToMavenLocal` nếu đã cấu hình.
- Maven: `mvn install` với lifecycle/plugin đã cấu hình.

Consumer dùng Stub Runner ở chế độ LOCAL để tìm artifact trong local Maven cache/repository.

Trong CI và team integration, dùng remote repository với exact version, quyền read/write tách biệt và retention policy. Local repository chỉ phục vụ một máy/build environment; nó không phải kênh chia sẻ artifact đáng tin cậy giữa các developer.

## 9. Cấu hình Stub Runner trong consumer project

Consumer cần dependency Stub Runner phù hợp với Spring Cloud Contract version. Ví dụ test dependency theo Maven:

```xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-contract-stub-runner</artifactId>
  <scope>test</scope>
</dependency>
```

Gradle:

```groovy
dependencies {
    testImplementation(
        'org.springframework.cloud:spring-cloud-starter-contract-stub-runner'
    )
}
```

Version nên được quản lý qua Spring Cloud BOM/dependency management tương thích với provider artifact và consumer stack. Không trộn tùy tiện Stub Runner version mới với stub artifact được tạo bởi một SCC line không tương thích.

### 9.1. Annotation-based configuration

Ví dụ consumer test:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class InventoryClientStubTest {
    // Consumer test calls InventoryHttpClient.
}
```

`LOCAL` yêu cầu artifact có trong local Maven repository/cache mà Stub Runner sử dụng. Khi muốn tải từ remote Maven repository, dùng chế độ `REMOTE` và cấu hình repository root/credentials phù hợp.

Tọa độ và enum/API chính xác cần khớp SCC Stub Runner version. Không dùng `+` trong bài test release nếu cần tái lập.

## 10. Gọi stub HTTP qua port do Stub Runner cấp

Stub Runner khởi chạy server cho artifact được resolve. Consumer client cần biết port đó.

Có thể inject port bằng `@StubRunnerPort`:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class InventoryClientStubTest {

    @StubRunnerPort("inventory-service")
    int inventoryPort;

    @Test
    void createsReservationAgainstVersionedStub() {
        RestClient restClient = RestClient.builder()
            .baseUrl("http://localhost:" + inventoryPort)
            .build();

        InventoryHttpClient client =
            new InventoryHttpClient(restClient);

        ReservationResponse response = client.reserve(
            new ReservationRequest(
                "ord-test-801",
                "SKU-TEST-801",
                2
            )
        );

        assertThat(response.status()).isEqualTo("RESERVED");
        assertThat(response.reservationId())
            .isEqualTo("res-test-801");
    }
}
```

Ví dụ minh họa theo HTTP stub. Giá trị định danh trong `@StubRunnerPort` phải khớp service/artifact ID mà Runner quản lý theo version đang dùng. Có thể dùng port range được cấu hình để tránh xung đột. Trong project thật, nên giữ `InventoryHttpClient` là implementation production và chỉ thay base URL sang stub endpoint.

### 10.1. Kiểm tra cả request lẫn response

Không chỉ assert response object. Cần bảo đảm:

- Client gọi đúng method/path.
- Header Content-Type/Accept phù hợp.
- Request body đúng kiểu dữ liệu.
- Stub mapping đã match interaction.
- Client deserialize status/header/body đúng.
- Kết quả được đưa vào nghiệp vụ consumer.

Nếu stub trả 201 nhưng client gửi sai body mà mapping matcher quá rộng, test có thể vẫn xanh. Matching rules nên đủ chặt cho các field consumer thực sự cam kết.

## 11. Sử dụng Stub Runner REMOTE trong CI

Ở CI, artifact thường được tải từ remote repository. Annotation có thể cấu hình:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE,
    repositoryRoot =
        "https://artifacts.example.test/repository/contracts"
)
class InventoryClientRemoteStubTest {
}
```

Tên thuộc tính và cách cung cấp repository root có thể khác theo SCC version; có thể cấu hình bằng properties thay vì annotation. Điều cần đạt là Stub Runner truy cập đúng Maven repository và tải đúng classifier/version.

Một số property thường được dùng trong cấu hình Stub Runner gồm:

```properties
stubrunner.ids=com.example:inventory-service:4.2.0:stubs
stubrunner.stubs-mode=REMOTE
stubrunner.repository-root=https://artifacts.example.test/repository/contracts
```

Nếu repository yêu cầu authentication, cấu hình credentials qua secret store/CI environment theo cơ chế được version Stub Runner hỗ trợ. Không hardcode username/password vào source, annotation hoặc test report.

### 11.1. Repository root và Maven repository configuration

Consumer build tool có thể có repository configuration để resolve dependencies bình thường, nhưng Stub Runner cũng cần biết nơi lấy stub artifacts. Xác minh hai lớp:

1. Build tool có resolve được Stub Runner dependency.
2. Stub Runner có truy cập được repository chứa provider stub artifact.

Một project build thành công không tự chứng minh Stub Runner tải đúng stub. Kiểm tra log resolve, coordinates và version được chọn.

## 12. Cấu hình credentials an toàn

Không ghi token vào:

- build.gradle hoặc pom.xml.
- Contract Groovy/YAML.
- @AutoConfigureStubRunner annotation.
- File properties được commit.
- Shell command line bị ghi vào log.
- Stub JAR hoặc generated metadata.

Gradle publication có thể lấy credentials từ environment variables:

```groovy
credentials {
    username = providers
        .environmentVariable('ARTIFACT_REPO_USER')
        .orNull
    password = providers
        .environmentVariable('ARTIFACT_REPO_TOKEN')
        .orNull
}
```

Maven có thể dùng `settings.xml` được CI tạo/đưa vào runtime với server ID khớp repository ID. Không commit settings file chứa token thật.

Phân quyền nên tách:

| Identity | Quyền |
|---|---|
| Provider verification job | Đọc dependencies/contracts; không cần quyền publish nếu tách stage |
| Stub publisher | Write đúng repository/namespace cần thiết |
| Consumer CI | Read-only stub artifact |
| Developer local | Read-only hoặc publish snapshot vào namespace riêng |
| Repository administrator | Quản trị repository theo quy trình riêng |

Ưu tiên short-lived credential/workload identity nếu nền tảng hỗ trợ. Nếu dùng token tĩnh, giới hạn scope, thời hạn và có quy trình rotation/revocation.

## 13. Verify-before-publish: đặt gate đúng chỗ

Pipeline provider có thể chia stage:

```text
1. Checkout provider commit and contract revision.
2. Resolve pinned JDK/Spring/SCC toolchain.
3. Discover and parse contracts.
4. Generate provider verification tests.
5. Compile generated tests and base class.
6. Execute all required tests against provider implementation.
7. Fail on missing/zero expected tests or unexpected skips.
8. Package stub mappings/JAR from the same revision.
9. Scan artifact and calculate digest.
10. Publish immutable stub version using trusted identity.
11. Record provenance and publication result.
```

Một số plugin có thể package stubs trước khi provider tests hoàn tất. Điều đó không sao nếu artifact vẫn chỉ ở build workspace; publication stage phải phụ thuộc kết quả verification PASS.

Không chỉ dùng thứ tự task dạng “run A before B if both happen to execute”. Publish cần **dependency/gate bắt buộc** để không thể chạy khi verify bị skip hoặc fail.

### 13.1. Gate có thể bị vô hiệu hóa thế nào?

- CI dùng `-DskipTests` hoặc `-Dmaven.test.skip=true`.
- Gradle task `check` không bao gồm generated provider tests.
- Test framework không discovery generated class.
- Contract discovery trả 0 nhưng pipeline vẫn xanh.
- Job publish chạy độc lập, không cần verification job.
- Publish job checkout branch mới thay vì cùng commit đã verify.
- Artifact package từ cache/build output của commit khác.
- Test failures bị ignore/continue-on-error.
- Stub artifact được overwrite cùng version.

Gate phải xác nhận test thực sự chạy, đúng provider commit và đúng contract revision.

## 14. Versioning và tính bất biến của stub artifact

Stub artifact là một dependency của consumer tests. Cần coi nó như dependency versioned thông thường:

- Mỗi version gắn với một provider build/contract revision.
- Artifact cùng version không bị thay nội dung.
- Consumer pin version cụ thể.
- CI report ghi coordinates và digest.
- Có thể truy ngược source commit và contract revision.
- Khi contract thay đổi, tạo artifact version mới.

Ví dụ version scheme:

```text
4.2.0
4.2.1
4.3.0
82d9b17c (commit-derived build version)
```

Semantic version phù hợp khi team có release discipline. Commit-derived version phù hợp cho build liên tục nếu format tương thích repository và dễ truy vết. Snapshot có thể dùng trong development nhưng không nên làm dependency cố định của deployment gate.

### 14.1. Không publish lại nội dung khác dưới cùng version

Nếu `4.2.0:stubs` đã được consumer tải, không ghi đè artifact với mapping mới. Nếu cần sửa contract, publish version mới và cập nhật consumer dependency có review. Repository policy nên cấm redeploy release version.

## 15. Provenance: consumer cần biết stub đến từ đâu

Một stub JAR có thể được tải từ repository, nhưng consumer cần biết nó được sinh từ build nào.

Metadata hữu ích:

| Trường | Ví dụ |
|---|---|
| Provider | InventoryService |
| Provider commit | 82d9b17c... |
| Contract revision | 4f2c301a... |
| SCC plugin version | Phiên bản đã pin |
| JDK/build tool | Phiên bản toolchain |
| Verification status | PASSED |
| Generated tests | 8 executed, 0 failed |
| Coordinates | com.example:inventory-service:4.2.0:stubs |
| Artifact digest | SHA-256 |
| Publisher | CI identity |
| Build ID/time | Identifier của pipeline |

Không nhất thiết nhúng tất cả vào JAR. Có thể lưu build metadata, attestation hoặc CI report liên kết với artifact digest. Không ghi secret hoặc PII.

Chữ ký/digest giúp xác nhận nguồn gốc và tính toàn vẹn, nhưng không thay thế test evidence. Một artifact có chữ ký vẫn có thể được tạo từ contract chưa được provider verification.

## 16. Consumer test phải gọi client thật

Một test có thể tải Stub Runner thành công nhưng vẫn không dùng stub nếu client bean bị mock hoặc base URL không được cấu hình.

Consumer test cần:

1. Stub Runner resolve artifact version.
2. Stub server khởi động.
3. Test lấy port/base URL đúng.
4. Production HTTP client được inject hoặc khởi tạo.
5. Client gửi request đến stub server.
6. Stub mapping match request.
7. Client deserialize response.
8. Assertion kiểm tra kết quả nghiệp vụ.

Không mock chính HTTP client trong test nhằm chứng minh client contract. Unit test service với client mock vẫn có giá trị, nhưng là một loại test khác.

### 16.1. Cấu hình base URL cho Spring bean

Trong Spring Boot, client có thể được cấu hình qua property:

```java
@ConfigurationProperties(prefix = "inventory")
public record InventoryProperties(URI baseUrl) {}
```

Và factory:

```java
@Bean
InventoryHttpClient inventoryHttpClient(
        InventoryProperties properties) {

    RestClient restClient = RestClient.builder()
        .baseUrl(properties.baseUrl().toString())
        .build();

    return new InventoryHttpClient(restClient);
}
```

Trong test, có thể đưa base URL động từ Stub Runner vào context bằng test property source/context initializer hoặc cấu hình test riêng trước khi bean được khởi tạo. Đừng tạo client bean trước rồi thay property sau; singleton đã tạo không tự đổi endpoint.

## 17. Sử dụng Stub Runner cho nhiều provider

Một consumer có thể gọi nhiều provider. Ví dụ Order Service gọi Inventory Service và Payment Service. Có thể khai báo nhiều stub artifacts:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = {
        "com.example:inventory-service:4.2.0:stubs",
        "com.example:payment-service:2.8.1:stubs"
    },
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class OrderServiceContractTest {
}
```

Cần cấu hình port/service mapping riêng cho từng provider. Không để hai stub server dùng chung một port hoặc client trỏ nhầm endpoint.

Đối với nhiều stubs, quản lý version độc lập có thể làm consumer test kết hợp các provider contracts không cùng release window. Đó là điều bình thường nếu test case cần mô phỏng tổ hợp đó; nhưng CI report nên ghi rõ mỗi artifact version.

## 18. Trigger message stub cho messaging contracts

SCC Stub Runner không chỉ phục vụ HTTP. Với messaging contracts, stub artifact có thể chứa message stubs/labels để consumer test kích hoạt message theo contract.

Ví dụ khái niệm:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class ReservationEventConsumerTest {

    @Autowired
    StubTrigger stubTrigger;

    @Test
    void consumesReservationCreated() {
        boolean triggered =
            stubTrigger.trigger("reservation-created");

        assertThat(triggered).isTrue();

        // Verify consumer đã cập nhật order state.
    }
}
```

API trigger và messaging verifier/binder phụ thuộc SCC version và messaging integration. Test cần bảo đảm listener/binding đã sẵn sàng trước khi trigger message, rồi chờ asynchronous processing hoàn tất.

Stub trigger không phải Kafka/Rabbit broker thật. Nó giúp consumer nhận message mẫu từ contract artifact, nhưng không chứng minh partitioning, exchange routing, acknowledgments, offsets, retries, DLQ hoặc broker persistence.

## 19. Local workflow: provider publish local, consumer resolve local

Một vòng thực hành local có thể:

1. Provider sửa contract source.
2. Provider chạy generator/provider verification theo build lifecycle.
3. Provider package stub JAR.
4. Provider install/publish artifact vào local Maven repository.
5. Consumer cấu hình Stub Runner LOCAL với exact coordinates.
6. Consumer chạy client contract test.
7. Consumer ghi nhận artifact version đã dùng.

Lợi ích là nhanh và không cần remote repository. Giới hạn là local Maven cache không chia sẻ giữa máy developer, dễ còn artifact cũ và không cung cấp release provenance đáng tin cậy.

Nếu consumer vẫn dùng stub cũ sau khi provider vừa build, kiểm tra version và local repository path trước khi nghi ngờ contract mapping.

## 20. Remote workflow trong CI

Trong CI, provider và consumer thường là hai pipeline riêng:

```mermaid
sequenceDiagram
    participant P as Provider CI
    participant R as Maven Artifact Repository
    participant C as Consumer CI
    P->>P: Generate and run provider tests
    P->>P: Package and scan stub JAR
    P->>R: Publish immutable stub version
    C->>R: Resolve exact stub coordinates
    R-->>C: Stub JAR
    C->>C: Stub Runner starts server
    C->>C: Real HTTP client tests
    C->>C: Publish consumer test report
```

Consumer pipeline nên pin stub version theo release/build policy. Nếu consumer cần thử contract mới chưa phát hành chính thức, dùng version preview/snapshot trong repository/namespace riêng và không nhầm nó với release artifact.

## 21. Phân biệt artifact repository với Pact Broker

SCC stub JAR thường được lưu trong Maven-compatible artifact repository. Pact Broker lưu Pact content cùng metadata về consumer/provider versions, verification results và deployment/release records.

| Thành phần | Artifact repository | Pact Broker |
|---|---|---|
| Nội dung chính | JAR, POM, checksum, metadata | Pact JSON và metadata tương thích |
| Resolve | Maven coordinates/classifier | Pacticipant/version selectors |
| Consumer stub | SCC Stub Runner tải stub JAR | Pact mock server thường dùng trong consumer test |
| Provider verification | CI test report/provenance có thể lưu kèm | Verifier publish kết quả theo version |
| Deployment compatibility | Cần pipeline/policy tích hợp | Có thể dùng can-i-deploy với metadata đầy đủ |

Pact Broker không tự trở thành Maven repository cho SCC stub JAR chỉ vì cả hai đều là nơi chia sẻ contract-related artifacts. Nếu tổ chức dùng cả hai, cần liên kết rõ version và bằng chứng, không gộp hai loại kết quả.

## 22. Troubleshooting: Stub Runner không tìm thấy artifact

Triệu chứng thường gặp:

- Không resolve được coordinates.
- Không tìm thấy classifier stubs.
- Version không tồn tại.
- Repository root sai.
- Credentials bị từ chối.
- Artifact có trong local nhưng Stub Runner đang chạy REMOTE.
- Consumer dùng sai artifactId/groupId.
- Repository proxy chưa đồng bộ artifact.

Cách điều tra:

1. Copy exact coordinates từ consumer config.
2. Xác nhận groupId/artifactId/version/classifier/extension.
3. Kiểm tra artifact có được publish vào repository dự kiến không.
4. Kiểm tra repository root mà Stub Runner sử dụng.
5. Kiểm tra mode LOCAL/REMOTE.
6. Kiểm tra credentials và read permissions.
7. Đọc log resolve của Stub Runner.
8. Xác minh version không bị thay đổi hoặc xóa bởi retention policy.

Không chuyển sang `+` hoặc `latest` để che lỗi version sai. Điều đó làm build khó tái lập và có thể tải nhầm contract.

## 23. Troubleshooting: artifact tải được nhưng không có mapping

Nếu Stub Runner resolve JAR thành công nhưng không match request, kiểm tra:

- Artifact đúng classifier stubs chưa?
- JAR có chứa mapping files không?
- Mapping được sinh từ đúng contract revision không?
- URL/method/query có khớp không?
- Header/body matcher có quá chặt hoặc sai kiểu không?
- Consumer gửi Content-Type/Accept đúng không?
- Stub server port/service mapping có đúng không?
- Consumer có gọi đúng host/port không?
- Test có vô tình dùng client mock hoặc fallback/cache không?

Một artifact JAR tồn tại không chứng minh mapping trong đó phù hợp interaction consumer cần. Có thể xem cấu trúc JAR/mapping như dữ liệu build để chẩn đoán, nhưng không sửa generated mapping trực tiếp; sửa contract source và publish version mới.

## 24. Troubleshooting: Stub Runner khởi động nhưng client không gọi stub

Dấu hiệu:

- Stub Runner log báo server started.
- Test method PASS.
- Không có request trong stub server journal hoặc interaction không được match.
- Kết quả đến từ Mockito mock, cache hoặc fallback.

Kiểm tra:

- HTTP client bean có bị @MockBean/@MockitoBean thay thế không?
- Test có gọi đúng use case đi đến client không?
- Base URL đã dùng port Stub Runner cấp chưa?
- Client bean có được khởi tạo trước khi port/property sẵn sàng không?
- Reactive Mono/Flux có subscribe không?
- Future/callback có được await không?
- Test có kết thúc trước khi request hoàn tất không?

Consumer test PASS cần chứng minh client thật đã gửi request đến stub và sử dụng response. Chỉ xác nhận Runner start thành công là chưa đủ.

## 25. Troubleshooting: Provider verification fail nhưng stub vẫn publish được

Điều này có thể xảy ra nếu package/publish task không phụ thuộc provider verification. Khi đó artifact có thể tồn tại dù provider trả response sai.

Khắc phục:

- Tách stage verify và publish.
- Publish job phụ thuộc kết quả verify PASS.
- Kiểm tra expected contract/test count.
- Chặn skipped tests bất thường.
- Gắn provider commit và contract revision vào evidence.
- Không dùng test report từ build khác.
- Không publish từ cache hoặc workspace của source revision khác.
- Dùng immutable artifact version và không overwrite release.

Nếu stub đã publish nhầm, xử lý theo artifact governance: deprecate/quarantine version theo policy, thông báo consumer owners và phát hành version mới sau khi verify. Không âm thầm thay nội dung cùng coordinates.

## 26. Version mismatch và consumer compatibility

Consumer có thể tải stub version 4.2.0 trong khi provider production đang chạy 4.1.3. Test xanh với 4.2.0 chỉ chứng minh client tương thích với stub version đó; không tự chứng minh mọi deployment hiện tại đều tương thích.

Cần xác định:

- Consumer test đang nhắm provider version nào?
- Provider version nào đã deployed trong từng environment?
- Contract version mới có breaking change không?
- Consumer versions cũ có còn được hỗ trợ?
- Có cần kiểm tra các Pact interactions/contract revisions cũ?
- Stub artifact có đúng version của provider build sắp triển khai không?

SCC artifact repository không tự cung cấp toàn bộ deployment metadata như Pact Broker. Có thể cần pipeline compatibility policy riêng, hoặc tích hợp với registry/deployment system của tổ chức.

## 27. Anti-pattern khi đóng gói và dùng stub artifact

**Publish stub khi chưa verify provider.** Consumer dùng stub xanh nhưng provider thật không đáp ứng.

**Dùng version động trong release CI.** Cùng commit consumer có thể tải các mapping khác nhau.

**Overwrite cùng version.** Build tái lập và điều tra incident trở nên khó.

**Dùng application JAR thay cho stub JAR.** Stub Runner không tìm thấy mappings đúng classifier.

**Chép mapping thủ công vào consumer repository.** Nhiều nguồn sự thật dễ drift.

**Mock chính HTTP client trong consumer contract test.** Stub server khởi động nhưng request không bao giờ tới.

**Hardcode port.** Test có thể gọi nhầm service hoặc fail khi chạy song song.

**Để credentials trong build file.** Token có thể lộ qua source/log/artifact.

**Dùng một repository write token cho mọi job.** Untrusted PR có thể publish artifact giả hoặc lạm dụng quyền.

**Không ghi provenance.** Không biết stub được sinh từ provider commit/contract revision nào.

**Nhầm Stub Runner với Pact Broker.** Hai công cụ quản lý hai loại artifact/evidence khác nhau.

## 28. Bài thực hành end-to-end

Mục tiêu: Inventory Service publish một stub JAR có version; Order Service tải và dùng stub để kiểm thử client thật.

### Bước 1 — Viết contract ở provider

Tạo contract `createReservation.groovy` mô tả POST `/api/reservations`, request fields `orderId`, `sku`, `quantity`, response 201, Location và JSON reservation.

Dùng dữ liệu tổng hợp. Thêm contract lỗi 409 nếu consumer cần xử lý insufficient stock.

### Bước 2 — Cấu hình provider verification

- Apply SCC plugin vào Inventory Service module.
- Thêm verifier dependency.
- Cấu hình baseClassForTests.
- Chuẩn bị test database/state riêng.
- Bảo đảm generated tests chạy trên controller/provider boundary thật.

### Bước 3 — Sinh và chạy tests

- Xác nhận contract được phát hiện.
- Xác nhận generated test source được tạo.
- Compile base class và generated source.
- Chạy toàn bộ interactions bắt buộc.
- Kiểm tra test report: executed, failed, skipped.

### Bước 4 — Đóng gói stub JAR

- Chạy task/goal đóng gói stub theo SCC version.
- Xác nhận artifact classifier stubs.
- Kiểm tra JAR có mappings.
- Không chỉnh sửa generated mapping.
- Tính digest và ghi provider/contract revision.

### Bước 5 — Publish artifact

- Chỉ chạy trên trusted provider build.
- Dùng exact version, ví dụ 4.2.0.
- Credentials được inject từ CI secret store.
- Repository write permission giới hạn đúng namespace.
- Không overwrite version đã tồn tại.

### Bước 6 — Cấu hình consumer

- Thêm Stub Runner test dependency.
- Khai báo exact coordinates `com.example:inventory-service:4.2.0:stubs`.
- Dùng LOCAL khi artifact đã cài vào local Maven repository; dùng REMOTE trong CI.
- Cấu hình repository root và read credentials.
- Lấy port từ @StubRunnerPort hoặc cơ chế tương ứng.

### Bước 7 — Gọi client thật

- Không mock InventoryHttpClient.
- Cấu hình base URL client đến Stub Runner port.
- Gọi use case thực sự tạo reservation.
- Assert reservation ID/status được deserialize và dùng trong nghiệp vụ.
- Xác minh các error responses quan trọng nếu có.

### Bước 8 — Kiểm tra CI evidence

Provider pipeline lưu provider verification result, artifact digest và publication coordinates. Consumer pipeline lưu exact stub version, test report và commit consumer.

### Tiêu chí hoàn thành

- Provider generated tests được thực thi và PASS.
- Stub JAR được sinh từ cùng contract revision đã verify.
- Artifact có coordinates/classifier/version chính xác.
- Repository chứa artifact immutable và có thể resolve.
- Consumer Stub Runner tải đúng version.
- Consumer HTTP client thật gọi stub endpoint.
- Request/response được kiểm tra theo contract.
- Credentials không nằm trong source hoặc artifact.
- CI có thể truy vết provider commit, contract revision và stub digest.
- Provider verification failure chặn publication.

## 29. Checklist phát hành và tiêu thụ stub

### Provider side

- [ ] Contract source được review và version hóa.
- [ ] SCC plugin/dependencies tương thích và được pin.
- [ ] Contract discovery không trả 0 bất thường.
- [ ] Generated provider tests compile và thực sự execute.
- [ ] Provider boundary thật được kiểm tra.
- [ ] Test data/fixtures được cô lập.
- [ ] Tất cả scenarios bắt buộc PASS.
- [ ] Publish gate phụ thuộc verification result.
- [ ] Stub JAR có classifier/coordinates đúng.
- [ ] Artifact scan không phát hiện secret/PII.
- [ ] Provider commit và contract revision được ghi.
- [ ] Artifact digest/provenance được lưu.
- [ ] Release version bất biến.
- [ ] Publisher identity có quyền tối thiểu.

### Consumer side

- [ ] Stub Runner version tương thích SCC artifact.
- [ ] Exact coordinates/classifier được pin.
- [ ] Chọn đúng LOCAL/REMOTE mode.
- [ ] Repository root đúng.
- [ ] Read credentials được cấp qua secret store.
- [ ] Stub Runner resolve đúng artifact version.
- [ ] Client dùng đúng port/base URL.
- [ ] Client implementation thật được gọi.
- [ ] Request matcher đủ chặt.
- [ ] Response được deserialize và dùng trong nghiệp vụ.
- [ ] Reactive/async calls được chờ hoàn tất.
- [ ] Test report ghi stub version và consumer commit.

### CI/CD governance

- [ ] Publish job chỉ chạy từ trusted source.
- [ ] Không có skip/continue-on-error vô hiệu hóa gate.
- [ ] Test count/interaction inventory được kiểm soát.
- [ ] Verify và publish cùng provider commit/contract revision.
- [ ] Không overwrite artifact release.
- [ ] Consumer dùng version cụ thể thay vì latest.
- [ ] Repository outage được phân biệt với provider test failure.
- [ ] Rollback/deprecation có quy trình và owner.

## 30. Kết luận

Đóng gói stub thành artifact giúp nhiều consumer dùng chung một bộ mappings có version, thay vì sao chép WireMock JSON vào từng repository. Spring Cloud Contract tạo provider tests và stub mappings từ cùng contract source; provider CI xác minh implementation, đóng gói stub JAR và publish lên Maven-compatible repository. Consumer dùng Stub Runner để resolve artifact theo coordinates, khởi chạy stub server và gọi HTTP client thật.

Để quy trình đáng tin cậy, phải buộc publication phụ thuộc provider verification PASS, gắn artifact với provider commit và contract revision, giữ version bất biến, bảo vệ repository credentials và xác minh consumer thật sự gọi stub. Stub Runner khởi động thành công chưa chứng minh client đã gửi request; stub JAR được publish cũng chưa chứng minh provider tương thích nếu verification chưa chạy.

**Kết quả mong muốn:** provider có thể phát hành một stub artifact truy vết được; consumer có thể pin và sử dụng đúng artifact trong CI; và cả hai nhóm đều hiểu chính xác bằng chứng nào đã được tạo. Điều đó giúp phát hiện contract drift sớm, hỗ trợ phát triển độc lập và giảm rủi ro tích hợp khi các service Java/Spring phát hành theo nhịp riêng.

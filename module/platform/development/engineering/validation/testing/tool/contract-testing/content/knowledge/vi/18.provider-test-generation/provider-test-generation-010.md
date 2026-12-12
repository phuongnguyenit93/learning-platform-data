# Xác minh provider trước khi công bố stub artifact

Trong một hệ thống Java/Spring có nhiều ứng dụng phát hành độc lập, **stub artifact** giúp consumer team kiểm thử HTTP client hoặc message handler mà không phải khởi động provider thật. Với **Spring Cloud Contract (SCC)**, hợp đồng Groovy/YAML có thể được dùng để sinh **provider verification tests** và **stub mappings/JAR**. Đây là hai đầu ra từ cùng một nguồn, nhưng chúng trả lời hai câu hỏi khác nhau.

- **Stub được sinh thành công:** hệ thống build đã tạo được phản hồi mô phỏng từ nội dung hợp đồng.
- **Provider được xác minh thành công:** mã provider thực sự được chạy và các assertion trên status, header, body hoặc message đã đạt.
- **Stub được công bố an toàn:** artifact gắn với một phiên bản provider/contract xác định, chỉ được đưa lên repository sau khi các điều kiện kiểm chứng và kiểm soát phát hành đã đạt.

Nếu nhóm publish stub ngay khi generator xuất ra mapping mà **chưa chạy provider tests**, consumer có thể nhận một stub trả `201 Created` và JSON đúng chuẩn trong khi provider thật lại trả `200 OK`, thiếu `Location` hoặc đổi cấu trúc body. Consumer tests xanh sẽ tạo cảm giác an toàn giả.

Bài này thuộc chương **Sinh kiểm thử provider** của mô-đun thực hành contract testing với Java/Spring, Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là cách thiết kế **quality gate “verify before publish”**: viết hợp đồng, tạo và chạy generated tests, quản lý test environment, sinh stub artifact, gắn version/provenance, bảo vệ repository và xử lý trường hợp CI thất bại. Quy trình đối chiếu với Pact Broker để thấy khi nào nên dùng provider verification result, khi nào dùng SCC stub JAR, và vì sao không được đánh đồng chúng.

## 1. Hai đầu ra từ một contract source

Xét Order Service là consumer, Inventory Service là provider. Order Service muốn gửi:

```http
POST /api/reservations
Content-Type: application/json
Accept: application/json

{
  "orderId": "ord-test-801",
  "sku": "SKU-TEST-801",
  "quantity": 2
}
```

Provider cam kết trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/reservations/res-test-801

{
  "reservationId": "res-test-801",
  "status": "RESERVED"
}
```

SCC có thể sử dụng hợp đồng này để tạo hai sản phẩm:

| Đầu ra | Được sử dụng bởi | Công dụng |
|---|---|---|
| Generated provider test | Provider CI | Gửi request đến implementation và assert response |
| Generated stub mapping | Stub Runner/WireMock và consumer CI | Mô phỏng request/response cho consumer test |

Hai sản phẩm đều tham chiếu hợp đồng, nhưng **chỉ generated test chạy trên provider implementation mới cung cấp bằng chứng provider đáp ứng tương tác đã mô tả**.

Một stub hoàn toàn có thể trả JSON đúng chỉ vì JSON đó được ghi sẵn trong contract; điều này không đòi hỏi controller thực sự hoạt động.

## 2. Phân biệt generate, verify, package và publish

Bốn động từ thường bị gộp lại trong một từ “build”:

1. **Generate:** chuyển contract source thành mã provider tests và/hoặc stub mappings.
2. **Verify:** biên dịch và **thực thi** provider tests trên implementation phù hợp; tất cả assertions bắt buộc phải đạt.
3. **Package:** đóng gói stub mappings thành JAR hoặc một artifact tương đương với version/provenance.
4. **Publish:** tải artifact lên repository mà consumer projects có thể truy cập.

Một số plugin có thể sinh hoặc package stub trong build lifecycle mà không đợi toàn bộ test suite thành công. Vì vậy, cần cấu hình **publication gate** rõ ràng, không suy ra “plugin sinh stub nghĩa là đã verify”.

```mermaid
flowchart TD
    A[Provider commit + contract source] --> B[Parse SCC Groovy/YAML]
    B --> C[Generate provider tests]
    C --> D[Compile generated tests]
    D --> E[Run against real provider boundary]
    E --> F{Required checks PASS?}
    F -->|No| X[Block publish and investigate]
    F -->|Yes| G[Package stub mappings/JAR]
    G --> H[Scan artifact + record provenance]
    H --> I{Release policy PASS?}
    I -->|No| X
    I -->|Yes| J[Publish immutable version]
    J --> K[Consumer CI downloads exact stub]
    K --> L[Run consumer client tests]
```

Thời điểm **tạo file stub** có thể xảy ra trước hoặc song song với generated test execution tùy plugin; điều kiện bắt buộc là **không publish artifact cho consumer trước khi verification PASS và các gate phát hành hoàn tất**.

## 3. Một contract đầy đủ để kiểm chứng

Đặt hợp đồng trong provider project, ví dụ:

```text
inventory-service/
  src/
    main/
      java/com/example/inventory/
    test/
      java/com/example/inventory/contracts/
        ContractTestBase.java
      resources/contracts/
        reservations/
          createReservation.groovy
  build.gradle
```

Đường dẫn là convention thông dụng, có thể được cấu hình khác trong plugin. Hợp đồng Groovy:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Create a reservation when stock is available'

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
            header('Location',
                   '/api/reservations/res-test-801')
        }

        body(
            reservationId: 'res-test-801',
            status: 'RESERVED'
        )
    }
}
```

Nội dung chỉ dùng identifier tổng hợp. Không copy request production, access token, email hoặc dữ liệu khách hàng thật vào contract: chúng có thể bị ghi vào stub JAR, CI artifacts, repository và cache của consumer.

### 3.1. Contract mô tả cả request và response

Generated test dùng phần `request` để gửi HTTP POST. Phần `response` để kiểm tra:

- HTTP status bằng 201.
- Content-Type phù hợp JSON.
- `Location` trỏ đúng URI đã cam kết.
- JSON có `reservationId` và `status` đúng theo matching rules.

Nếu provider thực tế đổi status 201 thành 200, generated test phải fail. Nếu controller trả `Location` khác dù body đúng, test cũng cần phát hiện nếu hợp đồng ràng buộc header.

Đừng chỉ kiểm tra body rồi tuyên bố tương thích HTTP.

## 4. Generated provider test thật sự thực hiện gì?

Từ contract trên, SCC sinh mã Java kiểm thử tương đương về mặt hành vi với:

```java
// PSEUDOCODE minh họa logic; không phải output byte-for-byte của SCC.

@Test
void shouldCreateReservation() {
    given()
        .contentType("application/json")
        .accept("application/json")
        .body("""
            {
              "orderId": "ord-test-801",
              "sku": "SKU-TEST-801",
              "quantity": 2
            }
            """)
    .when()
        .post("/api/reservations")
    .then()
        .statusCode(201)
        .header("Location",
                "/api/reservations/res-test-801")
        .body("reservationId", equalTo("res-test-801"))
        .body("status", equalTo("RESERVED"));
}
```

Mã thực tế có thể dùng Rest Assured, RestAssuredMockMvc, WebTestClient hoặc test driver khác theo framework, test mode và SCC version. Ví dụ ở đây chỉ làm rõ ý tưởng: **thực thi request → quan sát response thật → đối chiếu expectations**.

Có ba mức thành công cần tách:

| Kết quả | Điều chứng minh |
|---|---|
| Contract parse PASS | DSL hợp lệ theo parser |
| Generated source compile PASS | Code/test dependencies phù hợp |
| Generated provider test PASS | Provider boundary đáp ứng assertions được thực thi |

Một pipeline chỉ chạy bước parse/generate/compile mà skip test execution chưa được xem là provider-verified.

## 5. Chạy trên provider implementation, không phải stub của chính mình

Một lỗi thiết kế nghiêm trọng: provider verification gửi request vào WireMock stub được sinh từ cùng contract. Khi đó stub trả đúng mọi giá trị đã ghi sẵn; test tự xác minh một bản sao của kỳ vọng.

Đường đi đúng:

```mermaid
flowchart LR
    A[Generated provider test] --> B[Spring HTTP boundary]
    B --> C[Controller and serializer]
    C --> D[Service and controlled fixtures]
    D --> E[Actual response]
    E --> A
```

Đường đi không đủ:

```mermaid
flowchart LR
    A[Generated provider test] --> B[Stub server generated from same contract]
    B --> C[Hardcoded example response]
    C --> A
```

Một số dependency ngoài boundary có thể được thay bằng fake được kiểm soát (ví dụ external payment gateway), nhưng controller, routing, JSON serialization, validation, error mapping và code provider cần bảo vệ nên được thực thi thực sự.

Không mock `ReservationController` hoặc toàn bộ `ReservationService` để luôn trả chính JSON trong contract nếu mục tiêu là bảo vệ behavior của provider.

## 6. Base test class gắn generated code với Spring Boot

SCC cần biết cách khởi động provider boundary và chuẩn bị state. Với Spring MVC/MockMvc, base class minh họa:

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

Generated tests có thể kế thừa class này nếu plugin được cấu hình đúng tên fully qualified. Test driver phải phù hợp với plugin configuration; WebFlux hoặc real HTTP server cần setup khác.

Base class giúp đảm bảo:

- Spring context của provider được khởi tạo.
- HTTP boundary thực có thể nhận request.
- Dependency/fixture được inject.
- Test framework biết gửi request tới đâu.
- Những preconditions cần thiết được chuẩn bị trước khi test chạy.

Đừng coi `@SpringBootTest` tự động bảo đảm kiểm thử production stack đầy đủ: MockMvc không kiểm tra TLS, reverse proxy, DNS hay actual network deployment.

### 6.1. Ví dụ provider controller

```java
@RestController
@RequestMapping("/api/reservations")
class ReservationController {

    private final ReservationService reservationService;

    ReservationController(ReservationService reservationService) {
        this.reservationService = reservationService;
    }

    @PostMapping
    ResponseEntity<ReservationResponse> reserve(
            @RequestBody ReservationRequest request) {

        ReservationResponse result =
            reservationService.reserve(request);

        URI uri = URI.create(
            "/api/reservations/" + result.reservationId()
        );

        return ResponseEntity.created(uri).body(result);
    }
}
```

Generated test sẽ quan sát status/header/body do Spring MVC và controller tạo ra. Nếu controller chuyển từ `ResponseEntity.created` sang `ResponseEntity.ok`, test 201 sẽ fail, dù body vẫn được serialize chính xác.

## 7. Provider state phải độc lập và có thể tái tạo

Một contract `GET /api/reservations/res-test-801` kỳ vọng status 200 chỉ đúng khi reservation tồn tại. Một contract `GET /api/reservations/res-missing-801` kỳ vọng 404 chỉ đúng khi record không tồn tại.

Generator không tự tạo database state dựa trên mô tả nghiệp vụ. Provider test environment phải chuẩn bị state.

Ví dụ seed fixture:

```java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class ContractTestBase {

    @Autowired MockMvc mockMvc;
    @Autowired ReservationRepository repository;

    @BeforeEach
    void setUp() {
        // CHỈ dùng test database độc lập/disposable.
        repository.deleteAll();

        repository.save(
            Reservation.reserved(
                "res-test-801",
                "ord-test-801",
                "SKU-TEST-801",
                2
            )
        );

        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

Ví dụ `deleteAll()` chỉ phù hợp khi test được cách ly khỏi mọi môi trường thật và việc reset không ảnh hưởng test chạy song song. Trong hệ thống lớn, nên dùng test-specific schema, transaction rollback, Testcontainers hoặc namespace theo build.

Các yêu cầu cốt lõi:

1. Data là synthetic; không lấy từ production.
2. Mỗi test có preconditions rõ.
3. Thứ tự thực thi test không làm thay đổi kết quả.
4. Test có cleanup/reset xác định.
5. CI chạy song song không dùng chung record mutable.
6. Fixture không gửi email, gọi payment thật hoặc tạo side effect ngoài ý muốn.

**Provider verification PASS chỉ đáng tin cậy khi state được kiểm soát.** Dùng shared staging database có dữ liệu thất thường sẽ tạo flaky failures hoặc false passes.

## 8. Kiểm tra cùng boundary mà stub cam kết mô phỏng

Nếu stub được publish cho `/api/reservations` của Inventory Service, generated provider tests phải gọi implementation tương ứng, không phải một controller mock hoặc endpoint admin khác.

Cần xác định rõ:

| Thành phần | Câu hỏi kiểm tra |
|---|---|
| Provider pacticipant/service | Có đúng service sở hữu endpoint không? |
| HTTP route | Test gửi đúng method/path/query không? |
| Request/response serialization | Có dùng cấu hình JSON/XML tương đương không? |
| Error mapping | Exception handlers có được nạp không? |
| Security | Test identity đi qua phần security contract cần bảo vệ không? |
| Database/state | Fixture phản ánh precondition của scenario không? |
| Version | Code chạy test có đúng commit sắp phát hành không? |

Nếu test gọi một controller tạo trước khi refactor nhưng stub lại mô tả API gateway mới, kết quả provider verification có thể không liên quan đến artifact consumer sẽ dùng.

### 8.1. Test double có giới hạn

Dùng test double là hợp lý cho dependency không thuộc phạm vi hợp đồng hiện tại, chẳng hạn external notification gateway. Nhưng mọi chỗ mock cần được ghi rõ, để không giả định contract test đã kiểm tra network, authentication bên ngoài hoặc transaction thật.

## 9. Kiểm chứng cả happy path và failure responses

Một stub chỉ mô phỏng thành công khiến consumer khó biết cách xử lý lỗi thực tế. Provider verification trước publish nên có bộ scenarios đúng theo consumer needs.

Ví dụ:

| Tình huống | Request | Response cần verify |
|---|---|---|
| Có hàng | POST quantity 2 | 201, Location, JSON status RESERVED |
| Quantity không hợp lệ | POST quantity 0 | 400, code INVALID_QUANTITY |
| SKU hết hàng | POST quantity 5 với tồn kho thấp | 409, code INSUFFICIENT_STOCK |
| Reservation tồn tại | GET theo ID | 200, JSON hợp lệ |
| Không tìm thấy | GET ID khác | 404, code RESERVATION_NOT_FOUND |
| Hủy thành công | DELETE theo ID | 204, không body |

Contract lỗi 409:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Reject reservation when stock is insufficient'

    request {
        method POST()
        url '/api/reservations'
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: 'ord-test-802',
            sku: 'SKU-LOW-801',
            quantity: 5
        )
    }

    response {
        status 409
        headers {
            contentType(applicationJson())
        }
        body(
            code: 'INSUFFICIENT_STOCK',
            sku: 'SKU-LOW-801'
        )
    }
}
```

Provider test cần trạng thái tồn kho thấp cho `SKU-LOW-801`. Nếu test base luôn seed đủ hàng, 409 có thể không xảy ra. Phải chuẩn bị fixture cho từng case thay vì sửa response kỳ vọng để test xanh.

## 10. Matchers: tránh khóa cứng dữ liệu động

Một provider tạo ID mới mỗi lần request có thể không trả đúng `res-test-801`. Nếu contract ràng buộc exact ID, generated test sẽ fail dù behavior tạo ID là hợp lệ.

Có thể mô tả response body bằng matcher:

```groovy
response {
    status CREATED()
    headers {
        contentType(applicationJson())
    }
    body(
        reservationId: 'res-test-801',
        status: 'RESERVED',
        quantity: 2
    )
    bodyMatchers {
        jsonPath('$.reservationId',
            byRegex('res-[A-Za-z0-9-]+'))
        jsonPath('$.status',
            byRegex('RESERVED'))
        jsonPath('$.quantity',
            byType())
    }
}
```

Example trong artifact vẫn là ID tổng hợp. Provider verification chấp nhận ID đúng format theo rule.

Nhưng tránh nới matcher quá rộng:

- `byType()` cho `status` chỉ yêu cầu string, có thể chấp nhận `ERROR` thay vì `RESERVED`.
- Regex `.*` cho ID không chứng minh format và có thể chấp nhận chuỗi rỗng.
- Type number không chứng minh quantity dương hoặc bằng quantity requested.
- Regex timestamp không chứng minh thời gian hợp lệ hoặc đúng timezone.

**Chỉ thay exact matching bằng matcher khi consumer thực sự chấp nhận miền giá trị rộng hơn.**

### 10.1. Stub example và provider rule có thể khác nhau

SCC Groovy DSL hỗ trợ dynamic properties cho response theo hướng consumer/producer. Ví dụ ý tưởng:

```groovy
response {
    status CREATED()
    body(
        reservationId: $(
            consumer('res-test-801'),
            producer(regex('res-[A-Za-z0-9-]+'))
        ),
        status: 'RESERVED'
    )
}
```

Stub phía consumer có example ổn định; provider test kiểm tra regex. Những overload cụ thể của `$(...)`, `consumer(...)`, `producer(...)` tùy version và DSL; có thể dùng `bodyMatchers` nếu phù hợp.

Không đảo chiều giá trị ở response hoặc đưa token thật vào example. Nếu cả stub và verification dùng matching rule sai, **cùng một contract source** vẫn có thể tạo hai kết quả sai cùng chiều.

## 11. Header động cần được xác minh đúng mức

Với HTTP 201, header `Location` thường chứa ID động:

```http
Location: /api/reservations/res-abc123
```

Nếu contract cố định Location thành `/api/reservations/res-test-801`, provider có thể fail khi ID thay đổi. Có thể:

- Seed deterministic ID trong test environment nếu behavior cho phép.
- Dùng dynamic header matcher được phiên bản SCC hỗ trợ.
- Kiểm tra path/format phù hợp.
- Bổ sung integration assertion về **tính nhất quán** giữa Location và body ID.

Một regex chỉ kiểm tra `/api/reservations/res-...` có thể cho phép Location trỏ ID khác body. Nếu consumer lấy Location để GET tiếp, quan hệ này rất quan trọng.

Không xóa header khỏi contract chỉ vì khó match nếu nó là cam kết consumer sử dụng.

## 12. Trường hợp không có body và response bất đồng bộ

Provider verification cũng phải kiểm tra semantics không có body.

Ví dụ DELETE trả 204:

```groovy
Contract.make {
    description 'Cancel an existing reservation'

    request {
        method DELETE()
        url '/api/reservations/res-test-801'
    }

    response {
        status NO_CONTENT()
    }
}
```

Một stub trả 204 đúng nhưng provider thật trả JSON với status 200 có thể khiến client gọi JSON parser ở nhánh sai. Đừng gộp `200` và `204` chỉ vì đều thành công.

Tương tự, `202 Accepted` nghĩa là request được nhận để xử lý về sau; response có thể chứa operation ID và `Location` để polling. Provider test cần xác minh cam kết ở thời điểm trả 202, còn completion event/polling là scenario khác. Không dùng stub 202 như bằng chứng tác vụ async luôn hoàn tất.

## 13. Spring Cloud Contract sinh test trước khi publish ra sao?

Một luồng kỹ thuật hợp lý cho provider Spring Boot:

1. Checkout **một provider source commit** và contract source revision được pin.
2. Cấu hình SCC verifier plugin và dependencies tương thích với Spring Boot/JDK.
3. Generator phát hiện các file Groovy/YAML.
4. Generator tạo Java test source.
5. Test compilation thành công.
6. Test base tạo fixture và khởi động provider boundary.
7. Test runner thực thi tất cả generated tests bắt buộc.
8. Kiểm tra kết quả, số lượng tests và không có skip trái phép.
9. Khi verification PASS, package stub JAR từ cùng contract revision.
10. Scan artifact và kiểm tra provenance/signature/policy.
11. Publish **một immutable artifact version** lên repository.
12. Consumer tải version cụ thể và chạy stub-based client tests.

Không phải plugin nào cũng ép thứ tự 8→9. Một số stub output có thể được tạo trước; người thiết kế pipeline phải đảm bảo **bước publish không thể chạy khi provider verification chưa hoàn tất hoặc thất bại**.

## 14. Gradle: cấu hình nền tảng ở provider project

Ví dụ cấu trúc Gradle Groovy DSL:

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

Đây là **khung cấu hình**, không phải project build file hoàn chỉnh. Cần cung cấp plugin versions, Spring Cloud/Spring Boot dependency management tương thích, test driver, repository và artifact publishing configuration theo toolchain thực tế.

Các phần bắt buộc cần xác nhận trong dự án:

- Contract root được plugin quét.
- Test base FQCN.
- Generated test source set.
- Task sinh test và task thực thi generated tests.
- Task package stub (thường gặp tên `verifierStubsJar` trong SCC Gradle plugin, nhưng phải xác nhận version).
- Task publish stub artifact lên Maven repository.
- Quan hệ phụ thuộc bắt buộc giữa verification và publication.

### 14.1. Chặn publish khi `check` chưa PASS

Một mô hình Gradle minh họa:

```groovy
// CHỈ minh họa điều kiện thứ tự; không thay thế publish config.
tasks.named('publish') {
    dependsOn tasks.named('check')
}
```

Chỉ an toàn nếu:

1. `check` thực sự bao gồm **generated provider tests** (không bị exclude/skip).
2. Task publish được dùng đúng là `publish`; không có đường upload khác bypass.
3. Các quality gates quan trọng khác đã nằm trong dependency chain.
4. Runner không dùng cơ chế “ignore failures” cho verification.
5. Job không xuất artifact từ workspace/cache của một build khác.

`mustRunAfter` chỉ áp đặt thứ tự **nếu cả hai task được chạy**; nó không tự làm verification thành dependency bắt buộc. Với publication gate, cần quan hệ dependency/CI stage thực sự bắt buộc.

Không giả định `assemble` hoặc `verifierStubsJar` tự chứng minh `test` đã chạy. Kiểm tra task graph theo project/version khi cấu hình thật.

### 14.2. Hai job có thể an toàn hơn một lệnh dài

Một lựa chọn là tách trusted pipeline:

```text
Job A: verify
  - checkout exact commit
  - resolve pinned toolchain
  - generate and compile provider tests
  - run required tests
  - emit verification evidence
  - fail on zero/ignored/skipped tests

Job B: publish
  - requires Job A successful result
  - consumes same immutable commit/build output
  - validate verification provenance
  - package/inspect stub JAR
  - publish with scoped credentials
```

Job B chỉ được chạy khi Job A thành công. Nếu Job B checkout lại một branch có thể dịch chuyển hoặc sinh artifact từ source khác, gate có thể không còn ràng buộc đúng source. Pin commit SHA và kiểm tra digest.

## 15. Maven: verify trước deploy

Với Maven, provider project có thể dùng SCC Maven plugin:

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

Và dependency test cần thiết:

```xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-contract-verifier</artifactId>
  <scope>test</scope>
</dependency>
```

Plugin/dependency versions phải được pin hoặc quản lý qua BOM/parent phù hợp. Tùy project, cần cấu hình executions, test runner và cách attach stub JAR. Ví dụ không phải một `pom.xml` dùng ngay nếu thiếu phần version/management.

Luồng release thông thường:

```text
provider source + contracts
  → generate contract tests
  → test compilation
  → execute provider verification
  → verify build/release checks
  → package/attach stubs
  → deploy to artifact repository
```

Một lựa chọn khái niệm:

```bash
# Trên trusted build, với plugin/lifecycle đã cấu hình:
mvn -B clean verify

# Chỉ sau khi verification và quality gates PASS:
mvn -B deploy
```

**Lưu ý quan trọng:** `mvn deploy` theo Maven lifecycle có thể tự chạy các phase trước đó, tùy cấu hình; việc chạy hai lệnh không tự bảo đảm atomicity nếu source/parameters thay đổi giữa hai lần. Hãy bảo đảm cùng commit, cùng contracts, không skip tests và không publish trước khi verify.

### 15.1. Những cấu hình làm gate vô hiệu

Kiểm tra để loại bỏ các trường hợp:

- `-DskipTests`, `-Dmaven.test.skip=true` hoặc option tương tự trong release job.
- Surefire/Failsafe không chạy generated class do naming/exclusion config.
- Build tiếp tục dù test failed.
- Deploy goal bị gọi trực tiếp trên artifact đã được package từ build chưa verify.
- Profile release vô tình không bật contract verifier.
- Plugin generator không phát hiện contract nào và build vẫn xanh.
- Artifact được lấy từ cache của commit khác.

Chỉ “CI job xanh” không đủ. Cần có bằng chứng **tests đã chạy, tests đúng scope và kết quả đạt**.

## 16. Xác minh generated test coverage trước publish

Một rủi ro khó phát hiện: provider không còn đọc contract source vì sai thư mục, nhưng build vẫn PASS do không có generated tests.

Đặt gate về test discovery:

- Danh sách contract files/interaction được mong đợi.
- Số generated tests hợp lý, không bất ngờ về 0.
- Các scenario critical có mặt.
- Nếu expected test count giảm, yêu cầu review.
- Không cho test bị skip âm thầm.
- Không dùng aggregate PASS chỉ từ unit tests khác.
- Lưu generated test report và contract revision.

Ví dụ trạng thái cần chặn:

```text
Contracts detected: 0
Generated provider tests: 0
Unit tests: 120 passed
Pipeline: green
```

Mặc dù unit tests xanh, chưa có provider contract verification. Publication gate phải fail hoặc yêu cầu xác nhận explicit nếu đây là module bắt buộc có contracts.

Số lượng file không nhất thiết bằng số methods sinh ra: một contract file/format có thể chứa nhiều interactions. Đặt threshold theo **tập scenario cần bảo vệ**, không chỉ theo số file.

## 17. Test report cần chứng minh đúng điều gì?

Một evidence record hữu ích cho stub publish gồm:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| Provider | `InventoryService` | Định danh hệ thống được xác minh |
| Provider commit | `4f2c301a...` | Source code đã chạy |
| Contract revision | `82d9b17c...` | Source của expectations |
| Contract interactions | 6 | Số trường hợp được phát hiện |
| Generated tests executed | 6 | Không bị bỏ qua |
| Failed/skipped | 0/0 | Bảo đảm gate |
| Test mode | MockMvc | Giới hạn phạm vi kiểm tra |
| Toolchain | JDK/SCC/Boot versions | Reproducibility |
| Artifact coordinates | `com.example:inventory-service:4f2c301a:stubs` | Consumer tải đúng bản |
| Artifact digest | `sha256:...` | Phát hiện bản bị thay đổi |
| Publish identity | `inventory-stub-publisher` | Audit ownership |

Không cần ghi secret hoặc PII vào provenance. Nếu có attestation/signing, private key ký phải được bảo vệ trong workload/key management service, không nằm trong source hoặc artifact.

### 17.1. Report test result khác report publication

`Provider verification PASS` là kết quả kiểm tra hành vi.
`Artifact published` là kết quả thao tác repository.

Cả hai cần được ghi rõ. Ví dụ verification PASS nhưng repository tạm thời unavailable thì build chưa hoàn tất phát hành stub. Ngược lại, publish 201 Created từ repository API không có nghĩa provider verification PASS.

## 18. Chính sách artifact version bất biến

Stub JAR nên gắn với provider application version và contract revision xác định. Ví dụ Maven coordinates:

```text
groupId   = com.example
artifactId= inventory-service
version   = 4f2c301a
classifier= stubs
extension = jar
```

Một tọa độ thường được thể hiện cho Stub Runner theo dạng:

```text
com.example:inventory-service:4f2c301a:stubs
```

Tọa độ là ví dụ, không phải version thực. Có thể dùng semantic version nếu có quy trình release ổn định; quan trọng là **một immutable version không bị thay nội dung sau khi publish**.

Tại sao?

- Consumer build chạy hôm nay và ngày mai phải tải cùng stub.
- Có thể truy vết contract về provider source đã verify.
- Rollback consumer/provider không bị thay đổi expectation âm thầm.
- Artifact cache không chứa nhiều bản khác nhau dưới cùng version.
- Điều tra incident có thể xác định artifact digest cụ thể.

### 18.1. Snapshot và `latest` có giới hạn

`SNAPSHOT` có thể hữu ích cho development nhưng thường cho phép thay đổi nội dung cùng logical version. Không dùng dynamic `latest` làm release gate nếu cần reproducibility. Với production/release, pin exact artifact version và lưu digest.

Nếu sửa contract nhưng giữ nguyên provider version, hãy cân nhắc tạo release build/version mới thay vì overwrite stub cũ.

## 19. Đảm bảo stub và verification cùng contract revision

Một drift nguy hiểm:

1. Provider CI verify `createReservation.groovy` ở commit A.
2. Contract được sửa ở commit B.
3. Job publish sinh stub từ commit B nhưng gắn report verification của A.
4. Consumer nhận stub mới mà provider chưa được kiểm tra theo contract mới.

Cách phòng tránh:

- Dùng immutable commit SHA thay vì nhánh động trong release pipeline.
- Sinh generated tests và stub mappings từ **cùng contract source revision**.
- Pin plugin/toolchain versions.
- Gắn contract revision vào artifact provenance.
- Kiểm tra checksum/digest của source hoặc generated output trước publish.
- Không nhận “verification passed” từ build không khớp provider commit.
- Không build từ untrusted/fork PR rồi publish bằng privileged job không kiểm tra provenance.

Nếu contract nằm repository riêng, phải pin revision của repository đó cùng provider revision. Cả hai đều là đầu vào của bằng chứng verification.

## 20. Dùng stub JAR trong consumer CI sau khi publish

Consumer Order Service có thể dùng Spring Cloud Contract Stub Runner:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4f2c301a:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class InventoryClientIntegrationTest {

    // Gọi InventoryHttpClient thật tới stub server.
    // Assert status/header/body được xử lý đúng.
}
```

Đây là code minh họa: project cần dependencies và repository configuration cho Stub Runner. Không giả định một annotation tự thiết lập HTTP client base URL; cần cấu hình client dùng stub port do runner cung cấp.

Consumer tests nên kiểm tra:

1. Client tạo đúng request method/path/headers/body.
2. Response 201 được parse thành reservation ID.
3. Header Location được sử dụng nếu client phụ thuộc.
4. Response lỗi 400/409 được map thành domain exception phù hợp.
5. Response 204 không bị parse thành JSON.
6. Retry semantics không gây duplicate side effects.

**Consumer stub test PASS không thay thế provider verification**. Sức mạnh nằm ở việc consumer sử dụng stub được sinh từ contract mà provider implementation đã chứng minh đáp ứng.

## 21. Trust boundary: ai được phép publish stub artifact?

Một provider build có thể chạy từ nhiều nguồn:

| Nguồn | Được generate/test? | Được publish release stub? |
|---|---|---|
| Developer local | Có | Thường không |
| Fork pull request | Có, không secret trusted | Không |
| Internal PR chưa merge | Có | Thường không vào release repository |
| Protected main/release branch | Có | Có, sau verification và policy gates |
| Manual release job | Có/kiểm tra evidence | Có, sau approval nếu policy yêu cầu |
| Nightly experiment | Có | Có thể publish snapshot vào namespace riêng, không release |

Nếu CI cấp artifact repository write token cho untrusted PR, PR có thể sửa build logic để tải token ra ngoài hoặc publish artifact giả. Chỉ trusted release job được nhận credential có quyền ghi.

Tách quyền:

- Consumer CI: read-only artifact access.
- Provider verification CI: read contract/dependencies; không nhất thiết cần write.
- Stub publication job: write đúng namespace/group.
- Repository administrator: quyền quản lý riêng.

## 22. CI secrets và artifact repository credentials

Không ghi repository token vào `build.gradle`, `pom.xml`, contract Groovy/YAML hoặc stub JAR.

Gradle có thể lấy credential theo environment variables:

```groovy
publishing {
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

Ví dụ chỉ minh họa repository credentials; project cần cấu hình publication chứa stub artifact ở đúng coordinates. Không in `ARTIFACT_REPO_TOKEN` hoặc dump environment variables.

Maven có thể nhận credentials qua `settings.xml` do CI tạo tạm. Các server IDs phải khớp repository configuration. Không commit file settings đã được render với token thật.

Ưu tiên short-lived credential/OIDC workload identity nếu repository hỗ trợ. Nếu phải dùng token tĩnh, giới hạn scope, thời hạn và có rotation/revocation.

## 23. Quét stub artifact trước khi công bố

Stub JAR có thể chứa:

- WireMock stub mappings.
- Example HTTP request/response bodies.
- Headers.
- Contract-related metadata.
- Tên endpoint, field và business codes nội bộ.

Ngay cả khi generated provider tests PASS, artifact vẫn có thể vi phạm policy về dữ liệu.

Các kiểm tra trước publish:

- Không có API key, token, password, private key.
- Không có PII hoặc bản sao production traffic.
- Không có endpoint nội bộ nhạy cảm ngoài phạm vi được phép chia sẻ.
- Không có artifact chứa test report hoặc CI environment dump vô tình.
- Archive structure có mappings/fixtures cần thiết.
- Tọa độ/version/digest đúng release metadata.
- Artifact được sinh từ cùng contract revision đã verify.
- Không có file không mong muốn do build workspace bị ô nhiễm.

Secret scanning có thể false positive; allowlist phải hẹp và có review. Đừng tắt scanner toàn repo vì placeholder `Bearer contract-test-token` vô hiệu.

## 24. Bảo mật Broker và artifact repository là hai vấn đề khác nhau

Nếu hệ thống dùng Pact Broker song song SCC, cần phân biệt:

| Thành phần | Lưu trữ/đảm nhiệm | Gate liên quan |
|---|---|---|
| SCC contract source | Groovy/YAML trong provider hoặc contract repo | Source review/versioning |
| SCC verifier result | Test report từ generated provider tests | Provider implementation PASS |
| SCC stub artifact | WireMock mappings/JAR | Publish sau verify và policy gates |
| Pact Broker | Pact content, pacticipant versions, verification/deployment metadata | `can-i-deploy` khi evidence phù hợp |
| Artifact repository | Stub JAR và coordinates/digest | Read/write permissions, immutable versions |

Pact Broker không tự động biết SCC generated tests đã pass chỉ vì Maven publish thành công. Ngược lại, một `can-i-deploy` PASS dựa trên Pact interactions không tự chứng minh mọi SCC stub contract đã được xác minh nếu những contracts đó không nằm trong Pact workflow.

Khi dùng cả hai, xác định rõ **nguồn authoritative** và cách kết hợp deployment gates. Không tạo một nhãn “contracts green” mà che mất một nhánh chưa chạy.

## 25. So sánh quy trình SCC và Pact trước phát hành

Hai hệ sinh thái dùng cách chia sẻ bằng chứng khác nhau:

```mermaid
flowchart TD
    subgraph SCC
      S1[SCC contract source] --> S2[Generated provider tests]
      S1 --> S3[Generated stubs]
      S2 --> S4[Provider verification]
      S4 --> S5{PASS?}
      S5 -->|Yes| S6[Publish immutable stub JAR]
      S3 --> S6
    end
    subgraph Pact
      P1[Consumer test] --> P2[Pact JSON]
      P2 --> P3[Pact Broker]
      P3 --> P4[Provider verifier]
      P4 --> P5[Publish verification result]
      P5 --> P6[Compatibility check]
    end
```

Pact provider verification thường chạy verifier đọc Pact JSON; nó **không mặc nhiên sinh Java test source cho từng Pact** giống SCC generated tests từ DSL. Broker có thể hỗ trợ selectors, pending/WIP pacts, verification results và deployment gating, nhưng những cơ chế đó không thay thế gate publish stub của SCC.

Trong SCC:

- Source contract được owner quản lý.
- Generated tests xác minh provider.
- Stub artifact được sinh để consumer dùng.
- Artifact repository giữ stub release version.

Trong Pact:

- Consumer tạo Pact từ consumer tests.
- Provider verify Pact được chọn.
- Broker lưu verification results gắn application versions.
- Deployment pipeline có thể kiểm tra `can-i-deploy`.

Hai quy trình đều có thể giảm breaking integrations, miễn là evidence được ghi nhận đúng nguồn.

## 26. Những điều generated provider tests không bảo đảm

Một provider contract test PASS có phạm vi xác định. Nó không tự bảo đảm:

- Dữ liệu production có cùng hình dạng/trạng thái.
- Database migration và indexing thành công.
- TLS/certificate, gateway và reverse proxy đúng.
- OAuth token validation/authorization chính xác nếu test bypass security.
- Hệ thống chịu được load/rate limit.
- Transactional outbox hoặc Kafka delivery hoạt động.
- Retry, idempotency và distributed failure handling đúng.
- Third-party dependency đang tương thích.
- Consumer runtime đã nâng lên đúng stub version.
- Các application versions đang deployed đều được xét.

Vì vậy, publication gate nên kết hợp đúng các lớp kiểm thử cần thiết: unit, generated contract tests, targeted integration tests, security tests, schema/message checks và deployment compatibility gate.

Nhưng không nên biến một stub artifact release thành E2E test toàn hệ thống quá chậm. Chọn các checks dựa trên rủi ro và ownership; giữ provider contract verification là điều kiện tối thiểu cho stub đã được xác nhận.

## 27. Kiểm tra messaging contracts trước publish stub

Với Spring Cloud Contract, messaging contract có thể mô tả payload, headers, destination và trigger; generated provider tests cần có setup để producer phát message tương ứng.

Khác HTTP:

- Không có status 201 hoặc header Content-Type HTTP trong response.
- Có message payload, Kafka/AMQP headers, key/destination tùy contract.
- Cần kích hoạt producer flow hoặc message publisher.
- Verification có thể phụ thuộc test binder/message verifier/config cụ thể.
- Message stub hoặc trigger behavior phải phù hợp contract.

Dù message test PASS, nó chưa chứng minh broker delivery, ordering, partitioning, retry, DLQ hoặc exactly-once business effect. Những thứ đó cần integration tests riêng.

Nguyên tắc “verify before publish” vẫn giữ: **không đưa message stub artifact chưa được xác minh vào release repository** rồi để consumer tưởng rằng producer thật đáp ứng.

## 28. Triển khai gate theo stage của CI/CD

Một pipeline tổng quát có thể thiết kế:

```yaml
# PSEUDOCODE: ví dụ logic pipeline, không phải YAML dùng
# trực tiếp cho mọi CI provider.
stages:
  - name: validate_contracts
    steps:
      - parse_groovy_yaml
      - ensure_expected_interactions_detected
  - name: provider_verification
    needs: [validate_contracts]
    steps:
      - generate_contract_tests
      - compile_provider_and_tests
      - execute_generated_tests_on_provider
      - assert_no_unexpected_skips
  - name: package_and_scan
    needs: [provider_verification]
    steps:
      - package_stubs_from_same_revision
      - scan_stub_jar_for_secrets_and_pii
      - compute_digest_and_provenance
  - name: publish_stubs
    needs: [package_and_scan]
    trusted_branch_only: true
    steps:
      - inject_scoped_artifact_write_identity
      - publish_immutable_stub_version
      - record_publication_evidence
```

Trong CI thực tế, sử dụng chính xác cơ chế dependencies/conditions và secret store của nền tảng, không chạy một job publish độc lập với verification state.

### 28.1. Gate failure phải chặn publish

Bảng quyết định:

| Provider tests | Artifact scan | Trust/approval | Publish? |
|---|---|---|---|
| PASS | PASS | Approved | Có |
| FAIL | PASS | Approved | Không |
| PASS | FAIL | Approved | Không |
| PASS | PASS | Untrusted PR | Không |
| SKIPPED | PASS | Approved | Không |
| No generated tests bất thường | PASS | Approved | Không |
| PASS nhưng source revision khác | PASS | Approved | Không |
| PASS từ verification build khác version | PASS | Approved | Không |
| PASS | PASS | Repository unavailable | Chưa publish; retry an toàn theo policy |

Không nên có chế độ “continue on error” cho provider verification nếu artifact sắp được phát hành như một stub đáng tin cậy.

## 29. Điều kiện nào khiến artifact chưa được công bố dù đã package?

Trong một build, bước `package` có thể tạo JAR trong workspace. JAR đó vẫn là output tạm của build và chưa được công bố.

Phân biệt:

- **Local package:** file tồn tại ở `build/` hoặc `target/`.
- **CI artifact:** có thể được upload để debug nhưng cần quyền/retention riêng.
- **Published stub release:** consumer projects có thể tải theo Maven coordinates.
- **Deployed provider:** binary đã chạy trong environment; không đồng nghĩa với published stub.

Nếu verification FAIL nhưng job vẫn giữ JAR để debug, đừng đặt file ở repository release hoặc gắn status “verified”. Có thể lưu trong quarantined CI artifacts với thời hạn và quyền phù hợp nếu policy cho phép.

## 30. Xử lý provider mismatch trước publish

Ví dụ generated test fail:

```text
Expected HTTP status: 201
Actual HTTP status:   200

Expected Location: /api/reservations/res-test-801
Actual Location:   (missing)
```

Quy trình xử lý:

1. Xác nhận test gọi đúng provider commit, profile và endpoint.
2. Kiểm tra fixture/preconditions đã tạo thành công.
3. Xem response thực tế theo log đã redaction.
4. So controller/serializer với contract.
5. Xác định contract phản ánh consumer requirement đúng hay đã stale.
6. Nếu implementation sai, sửa provider.
7. Nếu contract sai, trao đổi owner và sửa contract source có review.
8. Rerun provider verification; không re-use PASS của build cũ.
9. Package/publish lại với version mới khi mọi gate PASS.

Không tự sửa generated Java test để loại assertion. Không thay status 201 thành 200 chỉ vì controller hiện tại trả 200 nếu client còn phụ thuộc vào `201`.

## 31. Phân biệt lỗi parse, compile, execute và publish

| Giai đoạn | Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|---|
| Parse | Không load Groovy/YAML | Syntax/DSL mismatch | Sửa contract syntax theo SCC version |
| Discovery | Zero tests | Sai contract root/filter | Kiểm tra plugin config, fail nếu thiếu |
| Generate | Source không được sinh | Plugin task/extension sai | Kiểm tra toolchain/task wiring |
| Compile | Không tìm base class | Package/dependency thiếu | Cập nhật test classpath/base FQCN |
| Execute | 404 thay vì 200 | Provider state thiếu | Seed fixture test độc lập |
| Execute | 401/403 | Security test identity chưa đúng | Cấu hình test auth phù hợp |
| Execute | 200 thay vì 201 | Controller response sai | Sửa code hoặc contract đã thống nhất |
| Execute | ID mismatch | Literal cứng cho giá trị động | Matcher đúng mức |
| Execute | Test flaky | Shared DB/clock/parallelism | Cô lập state/time |
| Package | Stub mapping thiếu | Contract not detected/classifier wrong | Kiểm tra package content |
| Scan | Có credential/PII | Fixture production hoặc generated output lộ dữ liệu | Block, xử lý incident |
| Publish | 403 | Write identity thiếu scope | Cấp quyền hẹp, không dùng admin |
| Publish | 409 conflict | Version đã tồn tại | Không overwrite; tạo version mới |
| Consumer | Stub not found | Tọa độ/version/repository sai | Kiểm tra metadata và quyền read |

Không biến lỗi publish thành lỗi provider verification: một provider test PASS có thể đi cùng repository outage. Cần phân loại rõ để tránh sửa contract không liên quan.

## 32. Tình huống pipeline “xanh giả”

### 32.1. Generated tests bị skip

CI chạy unit tests PASS, không thấy generated contract tests vì plugin task bị exclude. Stub JAR vẫn publish.

**Khắc phục:** kiểm tra generated tests executed > 0 theo contract scope; fail build nếu skip trái phép. Gắn publish vào verification result cụ thể.

### 32.2. Stub được upload trước test

CI gọi publish task trước khi chạy provider tests; về sau test FAIL.

**Khắc phục:** tách stages và dependency gate. Artifact đã publish cần được xử lý theo policy (quarantine/deprecate) vì consumer có thể đã tải xuống.

### 32.3. Provider test chạy trên mock controller

Generated tests đều PASS vì test base trả JSON hardcode. Production controller khác.

**Khắc phục:** gọi HTTP boundary thực mà stub cam kết; chỉ fake dependency ngoài phạm vi có chủ đích.

### 32.4. Contract source đổi giữa verify và package

Verification dùng commit A, artifact package từ commit B.

**Khắc phục:** pin immutable revisions và kiểm tra provenance/digest. Không checkout dynamic branch giữa jobs.

### 32.5. Version cũ bị ghi đè

Stub release `1.2.0` bị publish lại với body khác.

**Khắc phục:** immutable repository policy; version mới cho content mới. Dùng digest trong audit.

### 32.6. Consumer dùng `latest`

Consumer CI lấy snapshot mới nhất bất kể provider deployed version.

**Khắc phục:** pin stub version. Phân biệt development snapshots với production/release gates.

### 32.7. Provider test chỉ có happy path

Provider POST thành công đúng 201 nhưng lỗi 409 bị đổi thành 500.

**Khắc phục:** thêm contract cho các error scenarios consumer dựa vào, đồng thời seed fixture phù hợp.

### 32.8. Repository token bị ghi vào JAR/log

Task debug in environment, CI upload toàn workspace.

**Khắc phục:** runtime secret injection, redaction, artifact allowlist, scanner và revoke/rotate nếu đã lộ.

## 33. Consumer cũ vẫn còn chạy thì sao?

Việc provider verification theo contract mới PASS không bảo đảm mọi consumer version cũ còn tương thích.

Ví dụ:

- Consumer v1 kỳ vọng field `reservationId`.
- Consumer v2 đổi sang `reservationKey`.
- Provider v3 chỉ trả `reservationKey`.
- Generated tests từ contract v2 PASS.
- Consumer v1 vẫn deployed và sẽ lỗi.

Vì vậy, trước khi publish stub “đã verify”, cần xác định chính sách:

1. Contract mới có cần tương thích với consumer đang deployed/released không?
2. Ai sở hữu inventory các consumer versions?
3. Có chạy verification cho tập contracts cũ còn được hỗ trợ không?
4. Có dùng Pact Broker selectors/deployment records để bổ sung compatibility evidence không?
5. Khi breaking change cần expand-contract hoặc API versioning không?

SCC-only workflow cần cơ chế quản lý compatibility/version chính sách của tổ chức. Pact Broker có thể hỗ trợ kiểm tra các version đã publish nếu interactions và deployment metadata đầy đủ. Không dùng một PASS của generated tests mới để xóa nghĩa vụ hỗ trợ consumer cũ.

### 33.1. “Verified stub” không phải “safe to deploy everywhere”

Stub artifact có thể được verify đúng cho provider build v3, nhưng chưa chắc v3 triển khai an toàn với mọi consumer hiện chạy. **Artifact publish gate** và **deployment compatibility gate** là hai quyết định khác nhau. Hãy ghi riêng.

## 34. Rollback: stub version và provider runtime phải theo dõi riêng

Giả sử provider v3 đã publish stub v3 rồi deploy production, sau đó phải rollback về v2.

Những việc cần làm:

- Xác nhận version provider **thực sự đang chạy** sau rollback.
- Ghi deployment/rollback metadata đúng theo hệ thống đang dùng.
- Không sửa nội dung stub v3 đã phát hành.
- Consumer tests cần dùng stub version phù hợp với provider mà release đang nhắm tới.
- Nếu cần phát hành lại artifact, tạo version mới theo policy thay vì overwrite.
- Kiểm tra contract compatibility cho v2 với consumer đang deployed.
- Phân biệt rollback application binary với “quay lại” contract artifact version.

Nếu dùng Pact Broker, deployment records cần phản ánh runtime sau rollback; nếu không, selector và `can-i-deploy` có thể đánh giá sai các version đang chạy.

## 35. Artifact integrity và supply-chain provenance

Ngoài test result, stub cần provenance:

```text
provider: InventoryService
providerCommit: 4f2c301a...
contractRevision: 82d9b17c...
sccVersion: pinned compatible version
jdkVersion: pinned build JDK
testMode: MockMvc
providerVerification: PASSED
generatedTestsExecuted: 6
generatedTestsFailed: 0
stubCoordinates: com.example:inventory-service:4f2c301a:stubs
artifactDigest: sha256:<computed-digest>
publisherIdentity: inventory-stub-publisher
```

Giá trị trong ví dụ là placeholders/metadata minh họa. Không ghi API keys, tokens, customer data hoặc private signing keys.

Nếu repository/pipeline hỗ trợ checksum, signature hoặc attestation, dùng chúng để consumer biết artifact được publish bởi trusted build. Nhưng chữ ký chỉ xác nhận nguồn/tính toàn vẹn; nó **không tự chứng minh provider verification** nếu quá trình phát hành không liên kết test evidence.

## 36. Bài thực hành: thiết kế gate cho Inventory Service

Một team có provider Inventory Service và consumer Order Service. Contract source gồm:

```text
contracts/
  reservations/
    createReservation.groovy
    invalidQuantity.groovy
    insufficientStock.groovy
    getReservation.groovy
    reservationNotFound.groovy
    cancelReservation.groovy
```

Mục tiêu: chỉ publish `inventory-service` stub JAR nếu toàn bộ provider-generated tests bắt buộc PASS.

### Bước 1 — Định nghĩa từng interaction

Với mỗi contract, ghi method, path, request body, status, headers, body, matcher và fixture cần thiết.

| Contract | Fixture | Response chính |
|---|---|---|
| createReservation | SKU còn hàng | 201, Location, JSON |
| invalidQuantity | Input quantity 0 | 400, code |
| insufficientStock | Tồn kho thấp | 409, code |
| getReservation | ID tồn tại | 200, JSON |
| reservationNotFound | ID không tồn tại | 404, code |
| cancelReservation | Reservation tồn tại | 204, không body |

### Bước 2 — Cấu hình test base

Dùng Spring Boot test context và một test database được cách ly. Không mock response của controller. Cấu hình test identity nếu API cần authentication. Không đưa secret vào contract.

### Bước 3 — Chạy generated provider tests theo build

Bảo đảm generator tìm được sáu interactions, generated tests compile và chạy trên implementation phù hợp. Nếu có nhiều generated methods hơn sáu do DSL format, kiểm tra tương ứng theo interaction inventory.

### Bước 4 — Tạo lỗi thử nghiệm

Trong môi trường phát triển, giả lập thay đổi code để endpoint POST trả 200 thay vì 201. Kết quả mong đợi: generated test cho `createReservation` fail và publication gate không chạy.

Không cần thật sự deploy hoặc publish artifact lỗi để kiểm tra cơ chế này.

### Bước 5 — Đặt CI gate

Job publish phải phụ thuộc verification PASS, artifact scan PASS và trusted release identity. Không có nhánh bypass khi generated tests bị skip hoặc count bất thường.

### Bước 6 — Publish version bất biến

Gắn provider commit và contract revision. Không overwrite artifact cùng version. Lưu checksum/provenance.

### Bước 7 — Consumer test

Order Service tải exact stub version. HTTP client thật gửi request tới Stub Runner; client đọc 201/Location/body và xử lý 400/409/404/204.

### Bước 8 — Ghi bằng chứng

Lưu test report, contract revision, provider version, artifact coordinates, digest và thời điểm publish; không ghi credentials.

### Tiêu chí đạt

- Provider-generated tests đã thực thi, không chỉ generate.
- Mọi interaction bắt buộc PASS.
- Sai status/header/body làm gate fail.
- Không publish từ untrusted PR.
- Artifact từ cùng contract revision với verification.
- Stub version là immutable và consumer có thể pin.
- Generated mapping/CI artifacts không chứa PII hoặc secret.
- Nếu repository unavailable, report chính xác “verification PASS, publication chưa thành công”.
- Rollback/deployment được quản lý riêng với stub publication.

## 37. Checklist trước khi công bố stub artifact

- [ ] Đã xác định rõ provider, consumer, contract owner và boundary.
- [ ] Contract source có version/revision bất biến.
- [ ] Request method/path/query/header/body phản ánh consumer expectations.
- [ ] Response status/header/body và business error semantics được bảo vệ.
- [ ] Matchers không quá rộng, dynamic fields có rules phù hợp.
- [ ] Provider state được chuẩn bị bằng synthetic fixtures độc lập.
- [ ] Generated tests gọi implementation thật của boundary cần verify.
- [ ] Base test class và test mode khớp SCC/Boot stack.
- [ ] Parse và test generation PASS.
- [ ] Generated test sources compile thành công.
- [ ] Generated tests thật sự được thực thi.
- [ ] Test discovery/count không bất ngờ bằng 0 hoặc giảm.
- [ ] Không có skipped/ignored failures trái policy.
- [ ] Provider verification result PASS cho đúng provider commit.
- [ ] HTTP success/error/no-body scenarios cần thiết đều có test.
- [ ] Security/integration checks bổ sung đã chạy theo release policy.
- [ ] Stub mapping/JAR sinh từ cùng contract revision được verify.
- [ ] Version artifact không bị tái sử dụng với nội dung khác.
- [ ] Artifact digest và provenance được ghi nhận.
- [ ] Không có token, password, private key, PII trong contract/stub/report.
- [ ] Artifact scan và access policy PASS.
- [ ] Publication job chỉ chạy từ trusted branch/release context.
- [ ] Repository publisher identity có quyền write tối thiểu.
- [ ] Consumer identity có read-only access.
- [ ] Không publish nếu verification FAIL, SKIPPED hoặc evidence thiếu.
- [ ] Stub artifact publish failure được báo riêng với test failure.
- [ ] Consumer pin exact stub version và test HTTP client thực.
- [ ] Broker/Pact workflow nếu có được đối chiếu, không đồng nhất với SCC.
- [ ] Consumer versions cũ/deployed được xét ở compatibility gate.
- [ ] Có owner/runbook cho mismatch, version conflict và rollback.
- [ ] Release evidence không ghi raw credentials.
- [ ] Không dùng `latest`/floating version cho deployment gate quan trọng.

## 38. Kết luận: publication gate là một lời cam kết có thể kiểm chứng

Spring Cloud Contract cho phép cùng một Groovy/YAML contract tạo **generated provider tests** và **stub mappings**. Tuy nhiên, việc sinh stub không tự chứng minh provider implementation đang trả đúng status, headers, body hoặc messages. Bởi vậy, quy trình đáng tin cậy phải phân biệt rõ **generate → execute verification → evaluate release policy → package/inspect → publish**.

Một stub artifact chỉ nên được công bố như bản đã xác minh khi các test bắt buộc **thực sự chạy và PASS trên đúng provider commit**, với dữ liệu cô lập, matcher có ý nghĩa, kết quả kiểm tra không bị skip và artifact dùng đúng contract revision. Sau đó, artifact cần version bất biến, provenance/digest, quyền repository hạn chế và CI secrets được bảo vệ. Consumer mới có thể tải stub theo version để phát triển độc lập mà không nhầm một phản hồi mô phỏng thành bằng chứng provider runtime.

**Điểm cần nhớ:** *publish stub* là hành động phân phối; *provider verification* là bằng chứng thực thi. Chỉ khi publication gate buộc hai việc liên kết bằng cùng source, contract revision và test result, contract testing mới giúp các team Java/Spring phát hiện thay đổi phá vỡ tích hợp **trước** khi phát hành, thay vì phát tán một giả định chưa được kiểm tra.

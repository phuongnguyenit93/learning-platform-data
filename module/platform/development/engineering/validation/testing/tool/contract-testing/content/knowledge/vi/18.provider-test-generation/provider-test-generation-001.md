# Quá trình chuyển hợp đồng thành mã kiểm thử

Trong hệ thống Java/Spring, **Spring Cloud Contract (SCC)** cho phép mô tả tương tác giữa consumer và provider dưới dạng hợp đồng HTTP hoặc messaging. Một hợp đồng không dừng ở mức tài liệu: plugin có thể đọc contract source, diễn giải request, response và matching rules, rồi **sinh mã kiểm thử phía provider**. Mã Java/JUnit được sinh ra sẽ chạy với ứng dụng hoặc lớp giao tiếp provider thật để xác minh implementation vẫn đáp ứng cam kết.

Quá trình này đặc biệt hữu ích khi nhiều service phát hành độc lập: provider đổi endpoint, kiểu dữ liệu, status hoặc header mà không nhận ra consumer đang phụ thuộc vào chúng. Thay vì chờ đến integration environment mới phát hiện lỗi, build provider có thể fail ngay khi một tương tác hợp đồng không còn đúng.

Bài học thuộc chương **Sinh kiểm thử provider**, trong phạm vi thực hành contract testing bằng Java/Spring, Pact, Pact Broker và Spring Cloud Contract. Trọng tâm ở đây là **cách SCC biến hợp đồng thành mã kiểm thử có thể chạy**: đầu vào là gì, trình sinh code làm gì, base class và test data kết nối ra sao, tại sao generated tests khác generated stubs, và CI/CD cần giữ lại bằng chứng nào. Pact cũng được đối chiếu để tránh nhầm lẫn giữa *sinh Java test* và *xác minh Pact tại runtime*.

## 1. Bức tranh tổng thể: từ hợp đồng đến test thực thi

Hãy xét Order Service là consumer, Inventory Service là provider. Order Service gửi:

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
  "status": "RESERVED",
  "quantity": 2
}
```

SCC cần chuyển cam kết này thành thao tác kiểm tra thực tế:

1. Khởi tạo provider/test environment và dữ liệu cần thiết.
2. Gửi HTTP POST với request body, path và headers trong hợp đồng.
3. Quan sát response của provider.
4. So sánh status với 201.
5. So sánh Content-Type, Location với các quy tắc đã khai báo.
6. So sánh JSON body với example và matchers.
7. Báo PASS nếu mọi assertion tương ứng đạt; báo FAIL nếu ít nhất một yêu cầu không đạt.

**Hợp đồng là đặc tả; generated Java test là chương trình thực thi đặc tả đó.** Hai thứ liên quan nhưng không thay thế cho nhau.

## 2. Sơ đồ pipeline sinh mã kiểm thử

```mermaid
flowchart TD
    A[Contract source: Groovy / YAML] --> B[Spring Cloud Contract plugin]
    B --> C[Parse and validate contract DSL]
    C --> D[Resolve request/response and matchers]
    D --> E[Generate Java/JUnit provider test source]
    E --> F[Compile generated source + test base]
    F --> G[Start provider test boundary and fixtures]
    G --> H[Execute generated request]
    H --> I[Assert response status / headers / body]
    I --> J{Result}
    J -->|PASS| K[Build can proceed]
    J -->|FAIL| L[Fail test/build and diagnose]
    C --> M[Generate stub mappings separately]
    M --> N[Package versioned stub artifact]
    N --> O[Consumer tests using Stub Runner]
```

Nhìn theo ba lớp:

- **Contract layer:** những tương tác và quy tắc được cam kết.
- **Generated test layer:** mã Java/JUnit được sinh ra để thực thi request và assertion.
- **Provider execution layer:** Spring Boot controller, serialization, authentication, service và dữ liệu test thực tế được gọi.

Các tên task, thư mục output và framework kiểm thử có thể thay đổi theo phiên bản SCC, Gradle/Maven và cấu hình dự án. Sơ đồ mô tả *vai trò* của từng giai đoạn, không yêu cầu mọi project dùng cùng tên task.

## 3. Đầu vào của generator là contract source

Spring Cloud Contract thường nhận hợp đồng dạng **Groovy DSL** hoặc **YAML DSL**; một số format/extension khác có thể cần converter hoặc hỗ trợ riêng.

Với Groovy, một contract có thể nằm trong:

```text
inventory-service/
  src/
    test/
      resources/
        contracts/
          reservations/
            createReservation.groovy
```

Đường dẫn trên là cách tổ chức phổ biến, không phải đường dẫn duy nhất có thể dùng. Nếu dùng repository contract riêng hoặc custom contracts directory, phải cấu hình plugin trỏ đúng nguồn.

Một contract HTTP cơ bản:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Reserve available stock for an order'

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
            status: 'RESERVED',
            quantity: 2
        )
    }
}
```

Contract này là nguồn để generator biết **gửi request nào** và **đòi hỏi response nào**. Nó không chứa code gọi controller hoặc assertion JUnit. Đó là phần generator thêm vào.

### 3.1. Contract source cần độc lập với dữ liệu production

Các ID, SKU và order trong ví dụ đều là synthetic data. Chúng có thể được ghi vào generated source, stub mapping, test report hoặc artifact repository. Không dùng token thật, email khách hàng hoặc bản sao traffic production để tạo ví dụ.

## 4. Generator đọc cấu trúc nào trong một contract?

Một interaction HTTP thường có bốn nhóm thông tin:

| Nguồn trong DSL | Ý nghĩa | Cách tác động đến generated test |
|---|---|---|
| `description`, `name` và metadata | Mô tả scenario | Tên hoặc thông tin hỗ trợ nhận diện test |
| `request` | Method, path, query, headers, body | Sinh HTTP request gửi đến provider |
| `response` | Status, headers, body | Sinh assertions trên HTTP response |
| Matchers/dynamic values | Định nghĩa kiểu, regex, giá trị động | Sinh so sánh linh hoạt thay vì chỉ exact literal |

Ví dụ:

```groovy
request {
    method GET()
    url '/api/reservations/res-test-801'
}

response {
    status OK()
    body(reservationId: 'res-test-801')
}
```

Về mặt logic, generator phải biết cách tạo một GET đến đúng path, rồi kiểm tra status 200 và JSON field `reservationId`.

Hãy phân biệt **một contract được parse hợp lệ** với **một provider đáp ứng contract**. Parse thành công chỉ cho biết DSL hợp lệ đối với generator. Nó không chứng minh controller, database, serializer và error handler đang đúng.

## 5. Giai đoạn phân tích và chuẩn hóa hợp đồng

Khi plugin xử lý Groovy/YAML contract, nó cần diễn giải thành mô hình nội bộ đủ để sinh code:

1. Nhận diện tên/mô tả interaction.
2. Xác định HTTP method và URL/path, query.
3. Xác định request headers, cookies và body.
4. Xác định response status, headers và body.
5. Nhận diện matching rules và biểu thức động.
6. Phân biệt dữ liệu để tạo stub với điều kiện để xác minh provider.
7. Chọn khuôn mẫu sinh test theo test mode/framework đã cấu hình.
8. Tạo class/method kiểm thử và phần assertion thích hợp.

Một contract có thể thiếu `response` hợp lệ, dùng matcher không được hỗ trợ, JSONPath sai hoặc đặt sai kiểu dữ liệu. Tùy loại lỗi, generator có thể fail ở lúc đọc DSL, sinh source, compile hoặc lúc chạy test.

### 5.1. Ba kiểu lỗi ở những giai đoạn khác nhau

| Giai đoạn | Ví dụ lỗi | Kết quả điển hình |
|---|---|---|
| Parse DSL | Sai cú pháp Groovy/YAML, cấu trúc contract không hợp lệ | Không sinh được source |
| Compile generated tests | Base class không tồn tại, dependency thiếu, import không tương thích | Lỗi biên dịch test |
| Execute generated tests | Response thực tế khác status/header/body đã mô tả | Test failed với assertion mismatch |

Phân loại đúng giai đoạn giúp không sửa nhầm controller khi nguyên nhân thật là config generator, hoặc không nới matcher khi test fixture sai.

## 6. Mã Java được sinh ra trông như thế nào?

Từ contract tạo reservation ở phần 3, generator có thể tạo một test có ý nghĩa tương đương đoạn sau:

```java
// PSEUDOCODE: minh họa logic generated test,
// không phải mã output byte-for-byte của một phiên bản SCC.

class CreateReservationTest extends ContractTestBase {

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
            .header("Content-Type", startsWith("application/json"))
            .header("Location",
                    "/api/reservations/res-test-801")
            .body("reservationId", equalTo("res-test-801"))
            .body("status", equalTo("RESERVED"))
            .body("quantity", equalTo(2));
    }
}
```

Đây là **mã giả theo phong cách Rest Assured** để minh họa luồng, không phải output được cam kết từ plugin. Test thực tế có thể dùng RestAssured, RestAssuredMockMvc, WebTestClient, JSONAssert hoặc helpers khác tùy `testMode`, framework và generator version.

Điểm quan trọng không nằm ở tên class hay phương thức được sinh, mà ở chuỗi:

**Contract request → HTTP call → actual response → assertions theo contract.**

### 6.1. Generated test là code có thể compile, không phải chỉ một JSON fixture

Generated source cần tham gia test compilation và test execution của build. Nếu contract đã được parse nhưng generated tests không chạy trong test phase, pipeline chưa có bằng chứng provider verification.

Một kiểm tra vận hành quan trọng là theo dõi số lượng generated tests và xác nhận ít nhất các interactions bắt buộc đã chạy.

## 7. Test framework và test mode quyết định mã được sinh

Spring Cloud Contract có thể tạo test theo cách gọi provider phù hợp với stack:

- **MockMvc:** chạy HTTP interface của Spring MVC trong test context mà không cần mở cổng TCP thật.
- **Embedded/mock web test:** các cơ chế dùng WebTestClient cho stack tương ứng nếu được cấu hình và hỗ trợ.
- **HTTP thực qua cổng test:** gửi request đến provider được khởi động trong test environment.
- **Messaging:** message contracts dùng cách trigger/verify message khác HTTP.

Những lựa chọn được hỗ trợ phụ thuộc phiên bản SCC và module verifier. Không giả định mọi tên `testMode` hoặc driver đều tồn tại trong mọi version.

| Cách chạy | Điều được kiểm tra tốt | Điều cần chú ý |
|---|---|---|
| MockMvc với Spring context | Request mappings, filters được nạp, serializers, HTTP response | Không có network/proxy/TLS thật |
| Standalone MockMvc | Controller và converters được cấu hình | Có thể bỏ sót security/filter/config production |
| Real HTTP với test server | Routing và HTTP stack tại test environment | Chậm hơn, cần quản lý port và lifecycle |
| Messaging verifier | Producer message shape/metadata | Cần trigger/state và serializer phù hợp |

**Không phải cứ gọi controller là đã bao phủ toàn hệ thống.** Contract tests bảo vệ boundary đã chọn; database transactions, broker delivery, TLS, retry và authorization có thể cần integration/security tests riêng.

## 8. Cấu hình base class cho generated tests

Generated tests thường cần một **base class** do dự án provider cung cấp. Base class không phải contract; nó là điểm kết nối test generated với Spring application/test environment.

Ví dụ provider sử dụng Spring MVC, Spring Boot và MockMvc:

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
    void configureRestAssuredMockMvc() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

Với test mode MockMvc và generator được cấu hình tương ứng, generated class có thể `extends ContractTestBase` và dùng môi trường đã thiết lập.

Cần bảo đảm:

- `ContractTestBase` nằm trong test source set của provider.
- Package và fully qualified class name khớp config plugin.
- Các dependency JUnit/RestAssuredMockMvc và Spring Test có sẵn.
- Base class không bị đặt thành `final` nếu generated tests cần kế thừa.
- @SpringBootTest tìm được application configuration thực.
- Test context và fixture được khởi tạo trước khi generated request chạy.

Các imports/tên class trên là ví dụ cho một tổ hợp thư viện; khi dùng WebFlux hoặc HTTP real server, base setup và dependency sẽ khác.

## 9. Base class không được làm giả toàn bộ provider

Một anti-pattern:

```java
@BeforeEach
void setUp() {
    // Sai mục tiêu nếu mock luôn trả đúng JSON contract:
    // when(service.reserve(any()))
    //     .thenReturn(new Reservation("res-test-801"));
}
```

Việc mock một số dependency ngoài boundary có thể hợp lệ, nhưng nếu mọi business behavior và response mapping đều bị hardcode để khớp ví dụ, provider verification mất ý nghĩa.

Ưu tiên khởi động controller, service mapping, serializer và validation path liên quan. Những dependency ngoài hệ thống như payment gateway/email service có thể dùng fake có kiểm soát, nhưng contract output vẫn phải đi qua code provider thực cần bảo vệ.

Khi provider state cần dữ liệu, hãy chuẩn bị dữ liệu riêng trong test database/container hoặc fixture isolated, thay vì làm test pass bằng một response trả sẵn.

## 10. Provider state và test data cho generated tests

Một contract GET cần reservation tồn tại:

```groovy
Contract.make {
    description 'Read an existing reservation'

    request {
        method GET()
        url '/api/reservations/res-test-801'
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: 'res-test-801',
            status: 'RESERVED'
        )
    }
}
```

Generated test chỉ mô tả request và response. **Nó không tự tạo database record tùy ý**. Provider project phải cung cấp state cần thiết trước khi request được thực thi.

Ví dụ ở test base:

```java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class ContractTestBase {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    ReservationRepository reservationRepository;

    @BeforeEach
    void prepare() {
        reservationRepository.deleteAll();
        reservationRepository.save(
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

Đây là ví dụ fixture đơn giản; trong ứng dụng thật, `deleteAll()` chỉ được gọi trên **test database độc lập** và không phải lúc nào cũng thích hợp khi nhiều tests chạy song song.

Các chiến lược tốt:

- Mỗi test có namespace/tenant tổng hợp riêng.
- Transaction rollback hoặc cleanup xác định.
- Testcontainers/database disposable nếu cần kiểm tra persistence.
- Clock cố định cho các test phụ thuộc thời gian.
- Không gọi production API hoặc dùng dữ liệu cá nhân thật.
- Không dùng shared database khiến thứ tự test quyết định kết quả.

### 10.1. Khi cần nhiều trạng thái khác nhau

Có thể có contract `GET existing reservation` và `GET missing reservation`. Một base class luôn seed `res-test-801` chỉ phục vụ case tồn tại. Với nhiều state, dùng fixture method có chủ đích hoặc mapping cấu hình base class theo test class/contract grouping, sao cho các cases có điều kiện độc lập.

Đừng chọn cách sửa contract 404 thành 200 chỉ vì test database chứa nhầm record.

## 11. Request DSL biến thành thao tác gửi request thế nào?

Generator cần chuyển từng thành phần request:

| DSL | Điều generated test thực hiện |
|---|---|
| `method GET()/POST()/DELETE()` | Chọn HTTP method |
| `url '/api/...'` hoặc `urlPath(...)` | Chọn path, query |
| `headers {...}` | Đưa request headers vào HTTP call |
| `body(...)` | Serialize request body |
| Request matchers | Phục vụ lựa chọn request phù hợp cho stub; cần hiểu chiều giá trị |
| Multipart/cookies | Tạo request theo contract nếu DSL hỗ trợ |

Ví dụ:

```groovy
request {
    method GET()
    urlPath('/api/reservations') {
        queryParameters {
            parameter 'orderId': 'ord-test-801'
            parameter 'status': 'RESERVED'
        }
    }
    headers {
        accept(applicationJson())
    }
}
```

Generated request cần truyền đúng query parameters, không đơn giản là so một chuỗi URL mẫu.

Nếu request có body JSON, các kiểu `2`, `"2"`, `true` và `"true"` có thể dẫn đến controller validation khác nhau. Vì vậy, contract source phải giữ đúng kiểu mà consumer thực sự gửi.

### 11.1. Không đánh đồng request matching với response matching

Trong request, provider verifier thường gửi dữ liệu cụ thể để thử controller. Trong response, verifier so sánh response thực tế với expectations. Một matcher dùng để cấu hình stub ở phía consumer không nhất thiết tương đương assertion ở phía provider. Luôn đọc đúng hướng diễn giải `consumer(...)`/`producer(...)` theo version SCC.

## 12. Response DSL chuyển thành assertions như thế nào?

Một response:

```groovy
response {
    status CREATED()

    headers {
        contentType(applicationJson())
        header('Location',
               '/api/reservations/res-test-801')
    }

    body(
        reservationId: 'res-test-801',
        status: 'RESERVED',
        quantity: 2
    )
}
```

sẽ tạo các nhóm assertion tương ứng:

1. **Status assertion:** phải là HTTP 201.
2. **Header assertions:** Content-Type thuộc loại JSON theo rule, Location có giá trị quy định.
3. **Body assertions:** đọc JSON field/paths và so theo literal hoặc matcher.
4. **Các quy tắc cấu trúc:** ví dụ field phải tồn tại/đúng kiểu, array phải đáp ứng matcher đã chọn.

Không được suy ra rằng một body JSON đúng đồng nghĩa status/header đúng. Consumer có thể sử dụng `Location` để truy vấn resource mới; thiếu header đó vẫn là breaking change dù JSON body có ID.

### 12.1. Ví dụ lỗi chéo giữa header và body

Provider trả:

```http
HTTP/1.1 201 Created
Location: /api/reservations/res-test-999
Content-Type: application/json

{"reservationId":"res-test-801","status":"RESERVED"}
```

Nếu contract yêu cầu Location chính xác `res-test-801` thì generated test sẽ bắt được sai lệch. Nếu contract dùng matcher quá rộng cho Location và ID, mỗi field có thể match riêng mà không chứng minh chúng nhất quán. Khi relation giữa các field quan trọng, bổ sung assertion/integration test cho invariant đó.

## 13. Matching rules thay đổi code assertion được sinh

Exact match phù hợp với status nghiệp vụ cố định; regex/type matcher phù hợp với ID hoặc timestamp động.

Một response dùng `bodyMatchers`:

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

Ý nghĩa mong đợi:

| Path | Rule | Kiểm tra |
|---|---|---|
| `$.reservationId` | Regex | ID có format được chấp nhận |
| `$.status` | Regex cố định | Trạng thái chính xác `RESERVED` |
| `$.quantity` | Type | Có kiểu tương thích example numeric |

Cẩn thận: `byType()` cho quantity không tự chứng minh quantity dương, số lượng đúng tồn kho hay mối quan hệ với request. `byRegex('.*')` cho status có thể chấp nhận trạng thái mới mà consumer chưa hỗ trợ. Contract cần đủ chặt để bảo vệ yêu cầu thực sự, không chỉ để tránh test fail.

### 13.1. Matcher không thay thế semantic assertions

Một số bất biến cần test bổ sung:

- `quantity` response bằng quantity thực sự được giữ.
- `Location` chứa chính `reservationId` trả về.
- `totalAmount` bằng tổng item amounts theo đơn vị tiền nhất quán.
- `expiresAt` sau `createdAt`.
- Event ID ổn định qua retry/idempotency.

Một JSONPath regex chỉ kiểm tra shape, không chứng minh quan hệ nghiệp vụ giữa nhiều field.

## 14. Dynamic values: vì sao cần hai phía consumer và producer?

Trong SCC, một số giá trị dùng cho stub phía consumer và assertion phía provider không nên giống hệt nhau.

Ví dụ provider sinh reservation ID động. Consumer stub cần một example ổn định để test client, trong khi provider verification chỉ cần ID đúng format:

```groovy
response {
    status CREATED()

    headers {
        contentType(applicationJson())
    }

    body(
        reservationId: $(
            consumer('res-test-801'),
            producer(regex('res-[A-Za-z0-9-]+'))
        ),
        status: 'RESERVED'
    )
}
```

Đây là ví dụ minh họa dynamic property của Groovy DSL. Ý tưởng:

- **Consumer side của response:** stub dùng example có thể dự đoán.
- **Producer side của response:** provider test dùng matcher thay vì buộc server sinh đúng literal.

Các overload `value(...)`/`$(...)` và matcher có thể khác giữa SCC versions; phải thống nhất với cách generator đang hỗ trợ. Một lựa chọn khác là giữ ví dụ tĩnh trong `body` và viết `bodyMatchers` cho response.

**Trong request và response, hướng consumer/producer cần đọc theo ngữ cảnh.** Không sao chép một dynamic rule từ response sang request mà không hiểu phía nào sinh dữ liệu và phía nào kiểm tra.

## 15. YAML DSL cũng tạo được provider tests

Contract không nhất thiết viết bằng Groovy:

```yaml
description: Read a reservation

request:
  method: GET
  url: /api/reservations/res-test-801
  headers:
    Accept: application/json

response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    reservationId: res-test-801
    status: RESERVED
    quantity: 2
```

Plugin đọc YAML và chuyển thành mô hình contract để sinh code tương ứng. Về nguyên tắc, hai format cùng mô tả interaction nên có cùng ý nghĩa, dù **cú pháp matcher, dynamic values và hỗ trợ tính năng** có thể khác.

YAML dễ review nhưng có các bẫy:

- Dấu quote có thể ảnh hưởng cách parser hiểu kiểu dữ liệu.
- `true`, `false`, `null`, số và chuỗi không đồng nghĩa.
- Giá trị ngày giờ có thể bị parser diễn giải khác nếu không quote phù hợp.
- Indentation quyết định cấu trúc.
- JSONPath/matcher syntax của YAML không phải syntax Groovy.
- Đừng đoán một field unsupported rồi để nó bị bỏ qua.

### 15.1. Matcher trong YAML

Ví dụ minh họa kiểu matcher YAML phổ biến:

```yaml
response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    reservationId: res-test-801
    status: RESERVED
  matchers:
    body:
      - path: $.reservationId
        type: by_regex
        value: 'res-[A-Za-z0-9-]+'
```

Phải kiểm tra khả năng hỗ trợ của phiên bản plugin thực tế đối với `path`, `type` và `value`. Mục tiêu không phải bắt buộc chọn Groovy hoặc YAML, mà là bảo đảm **contract được diễn giải và test sinh ra đúng kỳ vọng**.

## 16. Cấu hình dự án Gradle cho generated provider tests

Với Gradle, SCC Gradle plugin cần được cấu hình trong provider project. Ví dụ mức khái niệm:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot'
    id 'org.springframework.cloud.contract'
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

Ví dụ này cố ý không đóng đinh plugin/Boot versions: dự án thực tế phải dùng một tổ hợp Spring Boot, Spring Cloud Release Train và SCC plugin **tương thích**. Có thể cần dependency management và cấu hình test framework/test mode bổ sung.

Thông thường plugin cung cấp task để sinh contract tests, cùng cách kết nối vào test source sets và test lifecycle. Tên task và cách hook vào `test` hoặc `contractTest` phụ thuộc plugin version; hãy đối chiếu cấu hình đang dùng trước khi thiết kế CI gate. **Bài học không yêu cầu chạy Gradle**; ví dụ phục vụ hiểu quy trình sinh mã.

### 16.1. Đường dẫn contract và base class

Hãy xác định rõ:

- Contract source root nào đang được đọc?
- Class base nào dùng cho generated tests?
- Generated source nằm ở đâu trong build output?
- Generated tests thuộc test source set/task nào?
- Test runtime dùng MockMvc, WebTestClient hay HTTP thật?
- Có bao nhiêu contracts/interaction được phát hiện?
- Task nào làm build fail nếu generated test fail?

Nếu generator không tìm thấy contract do sai thư mục, build có thể vẫn xanh mà không kiểm tra interaction nào. Theo dõi count là biện pháp vận hành quan trọng.

## 17. Cấu hình Maven plugin cho provider

Với Maven, SCC Maven plugin thường được khai báo cùng cấu hình base test class. Ví dụ cấu trúc minh họa:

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

Phiên bản plugin có thể được cấu hình ở `pluginManagement` hoặc khai báo tường minh theo dependency management của dự án; **không** giả định Maven tự cấp một version hợp lệ khi chưa cấu hình. Các plugin executions/goals liên kết với Maven lifecycle cũng cần khớp với SCC version đang sử dụng.

Dependency phía provider test có thể cần starter contract verifier, test framework và HTTP test driver:

```xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-contract-verifier</artifactId>
  <scope>test</scope>
</dependency>
```

Project cần giải quyết dependency versions tương thích qua BOM/parent/dependency management. Trong workflow Maven, source được sinh và được đưa vào test compilation/test execution theo cấu hình plugin. Việc package stub artifact là bước riêng, không thay thế test verification.

### 17.1. Sinh code không có nghĩa code đã chạy

Ba kết quả khác nhau:

1. Plugin đọc contract và viết ra generated source.
2. Maven/Gradle compile được generated source.
3. Test runner chạy generated tests và kiểm tra provider.

Chỉ bước 3 mới cho bằng chứng hành vi provider. Nếu generated test source tồn tại nhưng task test bị skip hoặc cấu hình exclude class, provider chưa được xác minh.

## 18. Mã được sinh vào build output, không sửa tay

Generated test source thường nằm trong thư mục do plugin quản lý, chẳng hạn dưới `build/` hoặc `target/`. Tên chính xác cần nhìn theo cấu hình project/plugin; không dùng đường dẫn ví dụ như một API bất biến.

Không nên sửa trực tiếp generated Java source để “fix test”:

- Sinh lại có thể ghi đè sửa đổi.
- Build khác có thể sinh output khác.
- Nguồn cam kết trong Groovy/YAML vẫn sai.
- Consumer/provider teams không thấy thay đổi ở contract source.

Nếu cần đổi expectation, sửa contract source có review. Nếu cần đổi cách setup environment, sửa base class/fixture do provider kiểm soát. Nếu generator cấu hình sai, sửa plugin/testMode/version. **Generated source là sản phẩm của build, không phải nguồn chân lý.**

### 18.1. Nên xem generated source khi nào?

Dù không chỉnh sửa, developer có thể kiểm tra generated source khi:

- Matcher hoạt động khác dự đoán.
- Dynamic `consumer/producer` bị đảo chiều.
- Assertion header quá chặt hoặc quá lỏng.
- Test method/class bị đặt tên khó hiểu.
- Package/base class không như kỳ vọng.
- Contract được parse nhưng không sinh test.
- Chuyển từ Groovy sang YAML hoặc nâng SCC version.

Đây là kỹ thuật chẩn đoán quy trình, không phải lý do để duy trì bản copy của generated tests bằng tay.

## 19. Làm thế nào generated test chạy trên Spring Boot provider?

Giả sử provider có controller:

```java
@RestController
@RequestMapping("/api/reservations")
class ReservationController {

    private final ReservationService reservationService;

    ReservationController(ReservationService reservationService) {
        this.reservationService = reservationService;
    }

    @PostMapping
    ResponseEntity<ReservationResponse> create(
            @RequestBody CreateReservationRequest request) {

        ReservationResponse created =
            reservationService.reserve(request);

        URI location = URI.create(
            "/api/reservations/" + created.reservationId()
        );

        return ResponseEntity.created(location)
            .body(created);
    }
}
```

Provider test gửi POST theo contract. Spring MVC làm routing và deserialization; controller gọi service; response DTO được serialize thành JSON; status và headers được dựng. Generated test quan sát kết quả rồi assert.

Với REST API thật, cần lưu ý:

- `@PostMapping` có thể yêu cầu `consumes`/`produces` phù hợp.
- Request validation có thể trả 400 trước khi controller được gọi.
- Security filter có thể trả 401/403 nếu thiếu test identity.
- Exception handler có thể đổi error status/body.
- JSON naming strategy có thể đổi `reservationId` thành `reservation_id`.
- Jackson `null` inclusion có thể khiến field biến mất.
- Header Location có thể được tạo absolute/relative theo cấu hình.
- Controller có thể trả 200 thay vì 201 nếu không dùng `ResponseEntity.created`.

Chính các chi tiết này làm provider verification hữu ích hơn một unit test chỉ gọi trực tiếp Java method và so DTO.

## 20. Contract test không phải E2E test

Provider-generated contract tests tập trung vào boundary tương tác. Chúng thường nhanh hơn end-to-end tests toàn hệ thống, nhưng phạm vi không giống nhau.

| Loại test | Cần chạy gì? | Bắt lỗi nào? |
|---|---|---|
| DTO/unit test | Class/method cụ thể | Mapping/logic nhỏ |
| Generated provider contract test | Provider boundary và contract assertions | Sai HTTP method/path/status/header/body |
| Consumer stub test | Client thực gọi stub | Client mapping, error handling theo contract |
| Integration test | Database/broker/dependency được chọn | Transaction, serializer, persistence, network |
| E2E test | Nhiều service và workflow thực | Lỗi liên kết xuyên dịch vụ, orchestration |

Contract test PASS không chứng minh database migration, message broker delivery, TLS, infrastructure routing hoặc deploy order đã đúng. Ngược lại, E2E test PASS cho một happy path không bảo đảm mọi consumer-specific contract đều tương thích.

Các lớp test nên bổ sung nhau, không cạnh tranh để thay thế nhau.

## 21. Response 200, 201, 204 và lỗi tạo ra các assertions khác nhau

Một generator không chỉ kiểm tra JSON body. Ví dụ:

| Scenario | Contract response | Assertion quan trọng |
|---|---|---|
| Read thành công | 200 + Content-Type + JSON | Status, format, các field consumer đọc |
| Create thành công | 201 + Location + JSON | Status, Location và identifier |
| Async accepted | 202 + tracking ID | Chưa coi thao tác đã hoàn tất |
| Cancel thành công | 204 không body | Không có response content |
| Validation fail | 400 + error code | Consumer xác định lỗi input |
| Not found | 404 + error code | Consumer phân biệt missing resource |
| Conflict | 409 + business code | Không nhầm với retryable server error |
| Rate limit | 429 + Retry-After nếu cam kết | Client biết retry policy |

Với từng outcome, thường có một interaction riêng và fixture phù hợp. Không cố tạo một test “status 2xx bất kỳ” khi consumer thực sự phân biệt 200, 201, 202, 204.

### 21.1. Ví dụ 204 không có body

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

Generated test cần bảo vệ response 204 tương ứng. Client không nên cố deserialize JSON body. Đây là khác biệt thật giữa 204 và 200 với response JSON.

## 22. Sinh nhiều test từ nhiều contract files

Một provider thường có nhiều scenarios:

```text
src/test/resources/contracts/
  reservations/
    createReservation.groovy
    invalidQuantity.groovy
    getReservation.groovy
    reservationNotFound.groovy
    cancelReservation.groovy
```

Generator sẽ xử lý các interaction được hỗ trợ và tạo tests tương ứng. Tùy SCC version/cấu hình, quan hệ giữa file và generated test class/method có thể khác. Không giả định “một file luôn bằng đúng một test class” khi thiết kế count policy.

Các tiêu chí thực tế:

- Mỗi business scenario quan trọng phải xuất hiện trong tập được generator phát hiện.
- Tên contract dễ truy vết khi test fail.
- Tests không phụ thuộc thứ tự chạy.
- Các fixtures không xung đột.
- Sự thay đổi số lượng generated tests được review.
- Không bỏ qua lỗi bằng cách exclude tests hoặc tắt plugin.

### 22.1. Đặt tên scenario theo hành vi

Ưu tiên tên như `returns404WhenReservationMissing` hoặc `rejectsInvalidQuantity` hơn `contract1`. Khi CI fail, developer cần biết đó là behavior nào mà không phải mở mọi file.

## 23. Stub generation là nhánh song song, không phải bằng chứng provider

Từ cùng contract source, SCC có thể tạo stub mapping và đóng gói stub artifact cho consumer tests.

```mermaid
flowchart LR
    A[SCC Contract DSL] --> B[Generated provider tests]
    A --> C[Generated stub mappings]
    B --> D[Run on real provider boundary]
    C --> E[Stub JAR / Stub Runner]
    E --> F[Consumer client tests]
    D --> G[Provider-side evidence]
    F --> H[Consumer-side evidence]
```

Một stub có thể trả đúng `201`, header `Location` và body JSON vì tất cả đã được viết trong contract. Điều đó **không** chứng minh provider thật trả đúng như vậy.

Ví dụ consumer dùng Stub Runner:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderInventoryClientTest {
    // Gọi Inventory client thật tới stub server.
    // Assert client đọc status, Location và body đúng.
}
```

Ví dụ trên giả định Stub Runner dependencies, artifact coordinates và repository được cấu hình. Nó mô tả luồng tiêu thụ stub, không phải mã kiểm thử provider được sinh.

Để release đáng tin cậy, cần cả hai:

1. Provider test xác minh implementation so với contract.
2. Consumer test xác minh client hoạt động đúng với hợp đồng/stub.

## 24. So sánh với Pact: không phải cùng một cơ chế sinh mã

Pact cũng hỗ trợ consumer-driven contract testing, nhưng luồng thường khác SCC:

- Consumer test dùng Pact DSL và mock server để tạo **Pact JSON** mô tả interactions.
- Consumer publish Pact theo application version lên Pact Broker.
- Provider verifier lấy Pact đã chọn và **chạy các interactions để xác minh provider implementation**, thường thông qua test framework/verification engine.
- Provider CI publish verification result theo provider application version.
- Deployment gate có thể dùng `can-i-deploy` dựa trên bằng chứng Broker lưu.

**Pact provider verification không mặc nhiên sinh ra một Java/JUnit source file cho từng Pact như SCC plugin sinh tests từ Groovy/YAML DSL.** Nó chủ yếu diễn giải Pact và thực thi verification qua verifier được tích hợp.

| Khía cạnh | Spring Cloud Contract | Pact |
|---|---|---|
| Input chính | Groovy/YAML contract source | Pact JSON do consumer tests tạo |
| Sinh provider Java tests | Cơ chế đặc trưng của SCC verifier/generator | Không phải mặc định của Pact verification |
| Thực thi provider | Generated tests qua JUnit/test framework | Pact provider verifier |
| Stub cho consumer | Generated mappings/JAR, Stub Runner | Pact mock server / stub workflow |
| Registry/version evidence | Git/artifact repository và CI governance | Pact Broker có versions và verification results |
| Chọn hợp đồng | Contract source theo project/config | Consumer version selectors/deployment records |
| Compatibility gate | Tổ chức xây quy trình theo generated tests và artifact versions | Broker `can-i-deploy` khi metadata đủ |

Nếu một tổ chức dùng cả hai, không được gọi SCC generated test result là Pact Broker verification tự động. Cần integration riêng nếu muốn liên kết hai nguồn bằng chứng.

## 25. Provider test generation cho messaging có gì khác?

SCC cũng hỗ trợ messaging contracts. Với HTTP, generator biết method/path và HTTP response; với messaging, cần biết:

- Trigger nào khiến producer phát message.
- Channel/destination/topic nào được sử dụng.
- Payload/headers của message.
- Consumer/producer expectations cho message.
- Cách kiểm tra message được publish hoặc nhận.

Ví dụ, contract event `ReservationCreated` không có HTTP status 201; nó cần assertions về event type, payload và metadata. Nếu provider side không phát message trong test context, generated messaging test không thể pass chỉ nhờ có file contract.

Do đó, bài học này tập trung HTTP để giải thích rõ quá trình sinh Java tests. Kiến trúc đầu vào → sinh code → chạy provider → assertions vẫn tương tự, nhưng test driver, trigger và fixture khác.

## 26. CI/CD: giữ bằng chứng từ nguồn đến kết quả

Một provider CI pipeline có thể tổ chức các giai đoạn sau:

```text
1. Checkout provider source + contract revision.
2. Resolve pinned Spring/SCC toolchain versions.
3. Parse contracts and generate provider tests.
4. Compile generated tests and test base.
5. Start isolated provider test context + fixtures.
6. Execute all generated tests.
7. Fail build on mismatch or missing critical tests.
8. Generate/package stub artifact from same revision.
9. Publish immutable stub version from trusted build.
10. Record build, commit, contract revision and test result.
```

Nếu dùng Pact song song:

```text
Consumer CI → Pact JSON → Pact Broker
Provider CI → selected Pact verification → Broker result
Deployment CI → can-i-deploy → actual deployment record
```

Hai pipeline có thể bổ sung nhau nhưng không nên giả định một pipeline tự bảo vệ interactions chỉ tồn tại trong pipeline kia.

### 26.1. Đầu vào cần bất biến

Bằng chứng verification có ý nghĩa khi biết chính xác:

- Provider source commit/application version.
- Contract source commit hoặc immutable artifact version.
- SCC plugin và runtime dependencies.
- Generated test runner/framework mode.
- Test environment và dữ liệu fixture.
- Kết quả PASS/FAIL và thời điểm chạy.
- Stub artifact digest/version nếu đã publish.

Nếu contract source được tải “latest” từ một branch thay đổi liên tục, hai build cùng provider commit có thể sinh tests khác nhau. Ưu tiên version/commit cố định trong release pipeline.

## 27. Các tình huống lỗi và cách chẩn đoán

| Hiện tượng | Khả năng nguyên nhân | Hướng xử lý |
|---|---|---|
| Không sinh test nào | Sai contract path, source filter, DSL lỗi | Kiểm tra plugin input path và generated test count |
| Parse contract fail | Cú pháp Groovy/YAML hoặc matcher unsupported | Đối chiếu DSL version và source |
| Generated source không compile | Base class không đúng package, thiếu dependency | Kiểm tra generated extends/imports và test classpath |
| Generated test không chạy | Source set/task bị skip/exclude | Kiểm tra test lifecycle configuration |
| 404 thay vì 200 | Test state không seed, URL sai | Kiểm tra fixture và request mapping |
| 401/403 thay vì 200 | Test security chưa cấu hình | Dùng test identity hợp lệ và security integration tests riêng |
| 200 thay vì 201 | Controller trả status sai | Kiểm tra `ResponseEntity` và contract semantics |
| Missing Content-Type | Converter/produces khác | Kiểm tra response serializer/content negotiation |
| JSONPath mismatch | Path nesting sai hoặc response shape đổi | Đối chiếu actual JSON và contract path |
| ID exact mismatch | Generated ID động, contract khóa literal | Dùng matcher phù hợp |
| 204 có JSON | Controller còn trả content | Sửa implementation hoặc contract theo cam kết |
| Test chạy từng cái pass, chạy cùng nhau fail | Shared fixture, clock, parallelism | Cô lập state và thời gian |
| Stub pass nhưng provider fail | Stub phản ánh contract, provider code không tương thích | Không dùng stub PASS thay provider verification |
| Sau nâng plugin tests đổi hành vi | Generator/template/DSL compatibility thay đổi | Pin version và review generated output |

Không giải quyết bằng cách tắt generated tests, đổi matcher thành `.*` cho mọi field hoặc chỉnh sửa trực tiếp generated Java code. Hãy sửa đúng lớp: contract, plugin config, fixture hoặc implementation.

## 28. Anti-pattern phổ biến trong quá trình sinh test

### 28.1. Coi việc sinh file là tương đương verification

Source được sinh và compile thành công vẫn có thể chưa chạy. Cần đảm bảo test runner thật sự thực thi.

### 28.2. Chỉ kiểm tra happy path

Provider có thể trả 201 đúng nhưng 400/404/409 sai. Consumer thường phụ thuộc nhiều nhánh lỗi. Bổ sung contracts theo scenarios thực tế.

### 28.3. Mock toàn bộ provider để làm generated test xanh

Nếu base class thay toàn bộ business/serializer path bằng mock trả JSON mẫu, test không bảo vệ implementation cần bảo vệ.

### 28.4. Dùng literal cho dữ liệu động

ID, timestamp, token giả có thể cần matcher hoặc fixture clock. Literal không hợp lý làm test giòn.

### 28.5. Matcher quá rộng

`byType()` hoặc regex `.*` không chứng minh enum/value nghiệp vụ hợp lệ. Khi consumer có phân nhánh, bảo vệ tập giá trị cụ thể.

### 28.6. Bỏ qua security

Một generated test chạy trong cấu hình `permitAll` có thể xác minh response shape nhưng không chứng minh JWT signature/scope/authorization. Dùng security tests riêng mà không nhúng secret thật vào contract.

### 28.7. Để artifact chứa PII hoặc credentials

Contract response examples được đưa vào stub mapping hoặc báo cáo. Dùng synthetic data, test identities và secret injection riêng.

### 28.8. Quản lý nhiều nguồn contract không có owner

Khi cùng endpoint tồn tại ở Pact, SCC và OpenAPI, chọn nguồn sự thật/ownership cho mỗi tương tác; không để drift âm thầm.

### 28.9. Sửa source sinh ra

Đây là xử lý triệu chứng; lần sinh tiếp theo ghi đè thay đổi. Sửa contract source/base/config.

### 28.10. Không kiểm soát phiên bản generator

Nâng SCC plugin có thể thay templates, matching behavior hoặc dependency compatibility. Cần pin version, đánh giá output khi upgrade và giữ trace tới build.

## 29. Bài thực hành: từ Groovy contract đến JUnit assertion

Giả sử Inventory Service có endpoint `GET /api/stock/SKU-TEST-801`. Consumer cần:

- Status HTTP 200 khi SKU tồn tại.
- `Content-Type: application/json`.
- `sku` đúng chuỗi `SKU-TEST-801`.
- `availableQuantity` là number.
- `warehouseId` là string có dạng `wh-...`.
- Response 404 với business error code khi SKU không tồn tại.

### 29.1. Contract thứ nhất: SKU tồn tại

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Read available stock of an existing SKU'

    request {
        method GET()
        url '/api/stock/SKU-TEST-801'
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: 'SKU-TEST-801',
            availableQuantity: 5,
            warehouseId: 'wh-test-01'
        )
        bodyMatchers {
            jsonPath('$.availableQuantity', byType())
            jsonPath('$.warehouseId',
                     byRegex('wh-[A-Za-z0-9-]+'))
        }
    }
}
```

### 29.2. Contract thứ hai: SKU không tồn tại

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Return 404 when a SKU is missing'

    request {
        method GET()
        url '/api/stock/SKU-MISSING-801'
    }

    response {
        status NOT_FOUND()
        headers {
            contentType(applicationJson())
        }
        body(
            code: 'SKU_NOT_FOUND',
            sku: 'SKU-MISSING-801'
        )
    }
}
```

### 29.3. Hình dung test được sinh

Test cho case tồn tại về logic phải:

1. Gửi GET `/api/stock/SKU-TEST-801` và Accept JSON.
2. Kiểm tra status 200.
3. Kiểm tra Content-Type JSON.
4. Kiểm tra `sku` chính xác.
5. Kiểm tra `availableQuantity` có type phù hợp.
6. Kiểm tra `warehouseId` đúng regex.

Test 404 phải gửi GET tới SKU thiếu rồi xác minh status 404 và `code: SKU_NOT_FOUND`.

### 29.4. Chuẩn bị provider test base

Test base tạo dữ liệu:

- SKU-TEST-801 tồn tại, quantity 5, warehouse wh-test-01.
- SKU-MISSING-801 không tồn tại.
- Dữ liệu được reset giữa các test.
- Không gọi production Inventory Service hoặc dùng warehouse/customer record thật.

### 29.5. Tiêu chí hoàn thành bài thực hành

- Contract source được generator phát hiện.
- Generated test source có method/assertions đúng với hai interactions.
- Test base compile và chạy đúng context.
- Hai contracts PASS trên provider implementation phù hợp.
- Nếu đổi provider từ 200 sang 201, test case GET fail.
- Nếu đổi `availableQuantity` sang string, test fail theo rule.
- Nếu xóa `code` khỏi 404 response, test fail.
- Stub artifact được sinh từ cùng contract revision và có version.
- Consumer client tests qua Stub Runner đọc thành công các responses phù hợp.
- Không cần sửa generated Java code trực tiếp.

**Lưu ý:** đây là bài thực hành hướng dẫn; không yêu cầu chạy lệnh build hoặc kiểm thử trong quá trình biên soạn tài liệu.

## 30. Checklist vận hành khi dùng SCC provider test generation

- [ ] Đã chốt consumer/provider boundary và ownership.
- [ ] Hợp đồng mô tả request/response theo semantics consumer cần.
- [ ] Mọi contract source nằm trong đường dẫn được plugin đọc.
- [ ] Groovy/YAML syntax được version SCC hỗ trợ.
- [ ] Method/path/query/headers/body request được định nghĩa chính xác.
- [ ] Status/header/body response đủ bảo vệ hành vi consumer dùng.
- [ ] Matcher đủ chặt, không khóa dữ liệu động vô lý.
- [ ] Response có `null`, absent, empty array, no-body được phân biệt đúng.
- [ ] Các lỗi quan trọng 400/401/403/404/409/429 có interactions nếu consumer xử lý.
- [ ] Plugin/JDK/Boot/Spring Cloud versions tương thích và được pin.
- [ ] Base test class có package/name khớp cấu hình.
- [ ] Test mode phù hợp MVC/WebFlux/HTTP boundary được chọn.
- [ ] Generated source được đưa vào test compilation.
- [ ] Generated tests được thực thi, không bị skip/exclude.
- [ ] Có kiểm tra số lượng interactions/tests kỳ vọng.
- [ ] Provider test dùng implementation thật của boundary cần bảo vệ.
- [ ] Fixtures độc lập, synthetic, chạy lặp lại và song song an toàn.
- [ ] Không truy cập database/service production để seed test.
- [ ] Authentication được mô phỏng có kiểm soát và có security tests riêng.
- [ ] Mọi test failure được phân loại parse/compile/runtime mismatch.
- [ ] Không sửa generated source hoặc nới matcher chỉ để lấy PASS.
- [ ] Stub generation được phân biệt với provider verification.
- [ ] Stub JAR và generated reports không chứa PII/credentials.
- [ ] Contract revision, provider version và stub artifact version truy vết được.
- [ ] CI fail khi provider verification không đạt.
- [ ] Consumer tests tải đúng stub version và gọi client thật.
- [ ] Nếu dùng Pact, xác định riêng provider verification/Broker pipeline.
- [ ] Breaking changes được thảo luận với consumer owners trước khi phát hành.

## 31. Tổng kết: chuỗi biến đổi và giới hạn của bằng chứng

Quá trình sinh provider tests trong Spring Cloud Contract có thể ghi nhớ bằng chuỗi:

**Groovy/YAML contract → mô hình interaction → generated Java/JUnit test → compile → dựng provider state → gọi provider boundary → assertions status/header/body → kết quả CI.**

Một nhánh khác từ cùng contract source tạo **stub mappings/JAR** cho consumer testing. Hai nhánh phải cùng revision để tránh consumer chạy trên một hợp đồng trong khi provider được verify theo hợp đồng khác.

Điều cần nhớ là **sinh mã kiểm thử không tự đồng nghĩa với kiểm thử thành công**, và **stub xanh không chứng minh provider thật đúng**. Chỉ khi generated provider tests được thực thi trên implementation, với fixtures cô lập và assertions đủ chặt, kết quả mới là bằng chứng tương thích cho những interactions đã mô tả. Kết hợp cách làm này với versioning, ownership, consumer tests, Pact/Pact Broker khi phù hợp và CI/CD gates sẽ giúp các nhóm Java/Spring phát hiện thay đổi phá vỡ hợp đồng trước khi triển khai.

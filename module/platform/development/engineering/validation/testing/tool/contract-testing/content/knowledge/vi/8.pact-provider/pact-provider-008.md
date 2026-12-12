# Đối chiếu phản hồi thực tế với hợp đồng consumer

Một Pact consumer test chạy xanh cho biết HTTP client của consumer có thể gửi request phù hợp với tương tác đã khai báo và xử lý response mẫu do Pact mock server trả về. Nó **chưa chứng minh** Inventory Service thật sẽ trả response ấy. Công việc của **Pact provider verification** là lấy kỳ vọng do consumer công bố, tạo tiền điều kiện cần thiết tại provider, gửi request tới ứng dụng provider và **so response thực tế với hợp đồng** theo những matching rules đã được ghi nhận.

Ví dụ Order Service cần `POST /api/reservations` trả `201 Created` kèm JSON chứa `reservationId` và `status=RESERVED`. Sau khi refactor, Inventory Service vô tình trả `200` hoặc đổi trường `reservationId` thành `id`. API vẫn hoạt động với những client linh hoạt hơn và unit tests riêng của provider có thể vẫn xanh; nhưng Order Service có thể hỏng. Provider verification giúp phát hiện thay đổi này trước khi phát hành, đồng thời chỉ ra sai khác thuộc **status, header, body, matcher hay dữ liệu trạng thái**.

Bài học tập trung vào quy trình Pact JVM với Java/Spring, JUnit Jupiter, Pact Broker và CI/CD. Nó phân biệt response do provider thật tạo ra với response do Pact mock server dựng, hướng dẫn đọc lỗi mismatch, kiểm soát fixture và xử lý thay đổi mà không tùy tiện nới lỏng hợp đồng consumer.

## 1. Expected, actual và verification result là ba thứ khác nhau

| Thành phần | Xuất xứ | Nó có ý nghĩa gì? |
|---|---|---|
| **Expected response** | Interaction trong Pact được sinh từ consumer test | Trạng thái, header, body và matching rules mà consumer cần |
| **Actual response** | HTTP response do ứng dụng provider đang kiểm tra tạo ra | Hành vi thực của controller, service, serializer, filter và exception handler |
| **Verification result** | Pact provider verifier | Kết quả so khớp expected với actual, gắn với interaction/provider version nếu được publish |

Verifier không chỉ so hai chuỗi JSON. Các phần của response được kiểm tra theo quy tắc thích hợp: status code, header, kiểu dữ liệu, đường dẫn trường JSON, giá trị cố định, regex, mảng và object lồng nhau. Chính **matching rules trong Pact artifact** quyết định yêu cầu chính xác hay linh hoạt.

Cần tránh ba suy luận sai:

- Consumer test xanh **không** chứng minh provider đã được kiểm tra.
- Provider verification xanh **không** chứng minh mọi endpoint, mọi lỗi và mọi nghiệp vụ đều đúng: chỉ các interaction đã được định nghĩa được xác minh.
- Một kết quả xanh cho phiên bản provider A **không** tự động là kết quả của phiên bản B; phải lưu bằng chứng theo version.

Trong hệ thống có nhiều consumer, mỗi consumer có thể phụ thuộc một phần response khác nhau. Provider cần đối chiếu với những hợp đồng của các consumer đang được hỗ trợ, không chỉ một Pact mới nhất do một nhóm chọn.

## 2. Ví dụ xuyên suốt: API giữ hàng

Order Service gửi request:

```http
POST /api/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-901-reserve

{"sku":"SKU-901","quantity":2}
```

Consumer mong đợi:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "reservationId": "res-901",
  "status": "RESERVED",
  "expiresAt": "2026-12-12T11:00:00Z"
}
```

Các phần được phân loại theo ý nghĩa:

| Thành phần | Kỳ vọng thích hợp | Vì sao? |
|---|---|---|
| HTTP status | Chính xác `201` | Consumer dùng status để xử lý thành công |
| Response `Content-Type` | JSON đúng media type đã công bố | Client phải chọn được JSON converter |
| `reservationId` | String hoặc định dạng ID đã thỏa thuận | ID thường được sinh động |
| `status` | Chính xác `RESERVED` | Consumer quyết định luồng nghiệp vụ theo trạng thái |
| `expiresAt` | Timestamp đúng định dạng đã thỏa thuận | Ngày giờ thay đổi theo lần chạy |
| Request `sku` và `quantity` | Theo interaction cụ thể | Provider xử lý đúng hàng và số lượng |
| `given(...)` | State “SKU-901 còn ít nhất 2 đơn vị” | Provider phải có tiền điều kiện để trả 201 |

Một định nghĩa Pact JVM consumer-side minh họa:

```java
@Pact(consumer = "OrderService", provider = "InventoryService")
RequestResponsePact createReservation(PactDslWithProvider builder) {
    return builder
        .given("SKU-901 has at least two units available")
        .uponReceiving("a request to reserve two available units")
        .path("/api/reservations")
        .method("POST")
        .headers(Map.of(
            "Content-Type", "application/json",
            "Accept", "application/json",
            "Idempotency-Key", "order-901-reserve"
        ))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-901")
            .integerValue("quantity", 2))
        .willRespondWith()
        .status(201)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringType("reservationId", "res-901")
            .stringValue("status", "RESERVED")
            .stringMatcher(
                "expiresAt",
                "^[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                    + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
                "2026-12-12T11:00:00Z"))
        .toPact();
}
```

Đây là phần xây dựng Pact trong consumer test, với imports và bộ HTTP client được lược bỏ để tập trung vào matching. `stringType("reservationId", "res-901")` nghĩa là response mock có giá trị ví dụ, còn verifier kiểm tra trường theo matcher kiểu; provider **không** bị buộc trả đúng `res-901`. `stringValue("status", "RESERVED")` lại thể hiện giá trị cụ thể cần bảo vệ. Regex của `expiresAt` chỉ kiểm tra hình dạng, chưa chứng minh ngày hợp lệ hay TTL đúng.

### Response thực tế sai hợp đồng

Giả sử build provider mới trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "res-982",
  "status": "PENDING",
  "expiresAt": "12/12/2026 18:00"
}
```

| Thành phần | Pact expected | Provider actual | Loại sai khác |
|---|---|---|---|
| Status | `201` | `200` | Sai mã HTTP |
| `reservationId` | Trường string theo matcher | Không có | Missing JSON field |
| `status` | `RESERVED` | `PENDING` | Sai literal có ý nghĩa nghiệp vụ |
| `expiresAt` | Timestamp UTC có hậu tố Z | `12/12/2026 18:00` | Regex/format không khớp |
| `Content-Type` | `application/json` | `application/json` | Phần này vẫn phù hợp |

Việc có nhiều mismatch không có nghĩa phải sửa từng assertion cho xanh. Cần xác nhận cùng một nguyên nhân gốc, ví dụ controller đã chuyển sang flow bất đồng bộ trả `PENDING`, hay mô hình response/serializer đã thay đổi.

## 3. Luồng Pact provider verification

```mermaid
sequenceDiagram
    participant C as Pact consumer artifact
    participant V as Pact Provider Verifier
    participant S as Provider state setup
    participant P as Inventory Service thật
    V->>C: Nạp interactions và matching rules
    V->>S: Yêu cầu state tương ứng
    S-->>V: Dữ liệu test sẵn sàng
    V->>P: Gửi HTTP request theo Pact
    P-->>V: Actual status + headers + body
    V->>V: So actual với expected
    alt Pass
        V-->>C: Verification success theo version nếu cấu hình
    else Fail
        V-->>C: Mismatch details và failure theo version nếu cấu hình
    end
```

Thứ tự chẩn đoán nên đi từ **tiền điều kiện và request** trước, vì request không đến đúng handler sẽ tạo một response lỗi hoàn toàn khác kỳ vọng. Một request bị security filter chặn với `401` dẫn tới body thiếu `reservationId`, `status` không phải `RESERVED` và `Content-Type` khác. Những lỗi body là hệ quả của một nguyên nhân ở lớp xác thực, không nhất thiết là ba lỗi serializer.

Trong ứng dụng Spring, actual response có thể bị tác động bởi `@PostMapping`, `@RequestBody`, message converters, `ResponseEntity`, `@RestControllerAdvice`, security filter chain, gateway routing và các cấu hình runtime. Provider verifier phải quan sát response sau các lớp phù hợp với ranh giới được cam kết.

## 4. Cấu hình Pact JVM/JUnit Jupiter cho provider Spring Boot

Ví dụ dùng Pact JVM dòng 4.x và JUnit Jupiter. Trong dự án đã cấu hình JDK/Spring Boot, dependency Gradle có thể được thêm như sau:

```groovy
// build.gradle: minh họa phần test dependencies
def pactVersion = providers.gradleProperty("pactVersion").get()

dependencies {
    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation(
        "au.com.dius.pact.provider:junit5:" + pactVersion
    )
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

`pactVersion` cần được cung cấp bằng cấu hình phiên bản của dự án và cố định tại release tương thích với JDK, Spring và Pact specification đang dùng. Không dùng version trôi nổi trong CI. `useJUnitPlatform()` đảm bảo Gradle chạy JUnit Jupiter test template.

### 4.1. Test với Pact file cục bộ

Bắt đầu bằng một provider verification class đọc các Pact đã có trong môi trường của dự án:

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("InventoryService")
@PactFolder("src/test/resources/pacts")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        if (context != null) {
            context.setTarget(
                new HttpTestTarget("localhost", port)
            );
        }
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU-901 has at least two units available")
    void availableStock() {
        inventoryTestFixture.replaceAvailable("SKU-901", 5);
    }
}
```

`inventoryTestFixture` là một tiện ích test dự án phải tự cung cấp/inject, không phải API có sẵn của Pact. Code này mô tả bộ khung tích hợp, không phải class độc lập compile được nếu thiếu fixture và ứng dụng Spring.

Các annotation và API có vai trò khác nhau:

| API | Tác dụng |
|---|---|
| `@Provider("InventoryService")` | Xác định đúng provider được Pact khai báo |
| `@PactFolder(...)` | Nạp Pact files có sẵn ở nguồn local |
| `@SpringBootTest(RANDOM_PORT)` | Chạy provider Spring Boot thật trên cổng thử nghiệm |
| `@LocalServerPort` | Lấy port runtime của Spring |
| `HttpTestTarget("localhost", port)` | Định tuyến request verification đến provider |
| `@TestTemplate` | Để JUnit Jupiter tạo invocation cho các interaction |
| `PactVerificationInvocationContextProvider` | Cung cấp context tương tác cho Jupiter |
| `context.verifyInteraction()` | Gửi request và kiểm tra response |
| `@State(...)` | Thiết lập tiền điều kiện cho tương tác |

Nếu tên `@Provider` khác với tên trong Pact artifact, verifier có thể không nạp được hợp đồng cần thiết. Nếu `@TestTemplate` không chạy hoặc kết quả là “0 tests”, không thể coi là đã xác minh thành công. `@PactFolder` là ví dụ địa chỉ tài liệu của dự án áp dụng, không phải yêu cầu mở hoặc tạo file khác trong bài học hiện tại.

### 4.2. HttpTestTarget so với MockMvc và stub

`HttpTestTarget` gọi một HTTP server thật đang chạy trong Spring Boot test context; đây là cách phù hợp để kiểm tra routing, message converter, filter và response cuối cùng qua HTTP. Một số tích hợp Pact/Spring có thể kiểm tra với MockMvc target, nhưng phải xác định những thành phần nào tham gia trong cấu hình đó.

Không dùng Pact mock server phía consumer hoặc một stub khác thay thế implementation provider mà lại tuyên bố “provider đã verify”. Tương tự, mock chính controller/handler để luôn trả response mẫu sẽ làm mất cơ hội phát hiện bug trong implementation.

## 5. Provider state là điều kiện để response có ý nghĩa

Interaction success có thể đòi:

```java
.given("SKU-901 has at least two units available")
```

State handler tương ứng ở provider:

```java
@State("SKU-901 has at least two units available")
void sku901Available() {
    inventoryTestFixture.resetReservationsFor("SKU-901");
    inventoryTestFixture.replaceAvailable("SKU-901", 5);
}
```

Nhánh lỗi thiếu hàng có state riêng:

```java
@State("SKU-901 has zero units available")
void sku901Unavailable() {
    inventoryTestFixture.resetReservationsFor("SKU-901");
    inventoryTestFixture.replaceAvailable("SKU-901", 0);
}
```

Nếu test cần xác minh idempotency, phải điều chỉnh dữ liệu liên quan khóa `Idempotency-Key`: với lần tạo mới, xóa key từ test trước; với tương tác xung đột, chuẩn bị sẵn key đã được sử dụng theo chính sách API.

State setup đúng phải:

- Tái tạo được nhiều lần và không phụ thuộc test chạy trước.
- Dùng database/tenant/schema test, không đụng dữ liệu production.
- Bảo đảm fixture đã commit/visible đối với thread xử lý HTTP request.
- Cô lập state giữa các invocation và giữa các job CI chạy song song.
- Tránh clock thật hoặc ID ngẫu nhiên khi việc tái tạo đòi kết quả xác định.
- Không mock phần nghiệp vụ chính cần xác minh.

**Bẫy transaction:** khi state handler chạy trong transaction chưa commit, request gửi tới Spring Boot HTTP server ở connection khác có thể không thấy dữ liệu. Kết quả có thể là `404` hoặc `409` dù state handler đã chạy thành công. Cần thiết kế ranh giới transaction/fixture theo đúng cách provider được gọi.

### Tại sao không nên chỉ giả lập response?

Sai mục đích:

```java
@State("SKU-901 has at least two units available")
void prepareWrongly() {
    // Đừng mock toàn bộ reservation service để trả sẵn 201.
    // Mockito.when(service.reserve(...)).thenReturn(fakeReservation);
}
```

Nếu chỉ chứng minh controller có thể serialize một object mock mà không đi qua logic provider được cam kết, verification có thể đánh lừa nhóm. Có thể stub những phụ thuộc **bên ngoài phạm vi** như email gateway trong môi trường test, nhưng vẫn phải xác minh luồng quan trọng của provider.

## 6. Đối chiếu HTTP status trước khi đọc body

Status thường là nhánh đầu tiên consumer dùng để quyết định hành vi.

| Expected | Actual | Điều có thể xảy ra |
|---|---|---|
| `201 Created` | `200 OK` | Controller đã đổi mã phản hồi |
| `201 Created` | `202 Accepted` | API chuyển sang xử lý bất đồng bộ |
| `201 Created` | `400 Bad Request` | Request parser/validator từ chối body |
| `201 Created` | `401 Unauthorized` | Auth filter không chấp nhận verification request |
| `201 Created` | `403 Forbidden` | Role/scope test không đủ |
| `201 Created` | `404 Not Found` | Path/context prefix sai hoặc fixture vắng |
| `201 Created` | `409 Conflict` | Hết hàng, trùng key hoặc xung đột trạng thái |
| `201 Created` | `415 Unsupported Media Type` | Request `Content-Type` không được hỗ trợ |
| `201 Created` | `500 Internal Server Error` | Exception trong code hoặc môi trường |
| `409 Conflict` | `201 Created` | State/test setup không tạo tình huống lỗi mong đợi |

Một thay đổi `201` thành `202` không chỉ là “vẫn thuộc nhóm 2xx”: consumer có thể tưởng reservation đã được tạo trong khi provider mới chỉ tiếp nhận yêu cầu. Giữ expected status nếu nó vẫn phản ánh cam kết consumer cần.

Không sửa Pact cho khớp status thực tế trước khi xác định response đang đi qua controller nào và provider state có đúng hay không.

## 7. Header, Content-Type và representation lỗi

Ngay cả khi body trông giống JSON, consumer có thể không giải mã được nếu media type response sai. Ví dụ:

```text
Expected:
  HTTP status: 201
  Content-Type: application/json

Actual:
  HTTP status: 201
  Content-Type: text/plain
```

`Content-Type` có thể quyết định HTTP message converter trong Spring client. Với response lỗi, API có thể dùng `application/problem+json` thay vì `application/json`; Pact interaction lỗi nên mô tả representation mà consumer thật có thể đọc.

| Header | Khi nào cần có trong hợp đồng? | Kiểm tra phù hợp |
|---|---|---|
| `Content-Type` | Client dựa vào loại response | Media type theo API, xử lý tham số hợp lệ |
| `Location` | Tạo tài nguyên, client đọc URI | Có mặt/định dạng/đường dẫn phù hợp |
| `ETag` | Conditional request, cache/concurrency | Cú pháp và hành vi `If-Match` liên quan |
| `Retry-After` | Client áp dụng backoff sau 429/503 | Giá trị số giây hoặc HTTP-date đúng quy tắc |
| `Content-Language` | Client dùng nội dung đa ngôn ngữ | Lang tag/fallback đã thống nhất |
| `traceparent` hoặc correlation ID | Quan sát xuyên service nếu thuộc ranh giới | Format/truyền giá trị theo chính sách |

HTTP header names không phân biệt chữ hoa/thường. Giá trị header có ngữ pháp riêng: `application/json` và `application/json; charset=UTF-8` có thể tương thích theo chính sách API, còn `application/json` và `text/plain` không thể coi tương đương.

Đừng đóng băng `Date`, `Server`, `Content-Length`, trace ID runtime, hoặc boundary multipart nếu consumer không phụ thuộc. Những header đó có thể thay đổi do proxy, container hoặc serializer mà không phải breaking change.

## 8. JSON body: field, kiểu, literal và matcher

Khi response thực:

```json
{
  "reservationId": "res-982",
  "status": "RESERVED",
  "quantity": 2,
  "warehouse": {"code": "HCM"}
}
```

và Pact body mẫu dùng `reservationId=res-901`, **cần đọc matching rules** trước khi kết luận sai. Nếu Pact dùng string-type matcher cho ID, khác biệt về ký tự có thể hợp lệ. Nếu Pact dùng exact literal cho `status` thì `PENDING` không hợp lệ dù vẫn là chuỗi.

### 8.1. Bảng minh họa cách match

| Rule | Actual | Ý nghĩa |
|---|---|---|
| Exact `status=RESERVED` | `RESERVED` | Khớp |
| Exact `status=RESERVED` | `PENDING` | Không khớp |
| String type cho `reservationId` | `res-982` | Có thể khớp dù khác mẫu |
| String type cho `reservationId` | `982` kiểu number | Không khớp kiểu |
| Integer type cho `quantity` | `2` | Khớp kiểu |
| Integer type cho `quantity` | `"2"` | Không khớp |
| Regex UTC timestamp | `2026-12-12T11:00:00Z` | Khớp cú pháp đã mô tả |
| Regex UTC timestamp | `12/12/2026 18:00` | Không khớp |

Chú ý matcher kiểm tra cấu trúc/cú pháp, không tự chứng minh hết tất cả ngữ nghĩa. Timestamp hợp regex có thể không phải ngày lịch thật; quantity là integer không bảo đảm provider đã trừ hàng đúng.

### 8.2. Thiếu, null và rỗng

Các response này khác nhau:

```json
{}
```

```json
{"reservationId": null}
```

```json
{"reservationId": ""}
```

Nếu consumer dùng ID để gọi endpoint tiếp theo, cả ba trường hợp có thể gây vấn đề khác nhau. Một matcher string thường bảo vệ kiểu nhưng không nhất thiết bảo vệ **chuỗi không rỗng**. Nếu nonempty là cam kết, cần regex/matcher hoặc provider test phù hợp.

Với field `completedAt` chỉ xuất hiện sau khi hoàn tất, contract nên mô tả rõ khi state `RESERVED` có absent/null, và khi state `COMPLETED` có timestamp. Không dùng một contract có `completedAt` luôn là string cho mọi trạng thái nếu API không cam kết thế.

### 8.3. Trường bổ sung

Một response có thêm field `warehouseId` thường không làm hỏng consumer vốn chỉ đọc `reservationId` và `status`; Pact response matching trong workflow consumer-driven thường cho phép linh hoạt với những trường consumer không yêu cầu. Tuy nhiên, quy tắc cụ thể phụ thuộc Pact version, matching rules và cách biểu diễn JSON; không nên suy rộng rằng mọi trường dư ở request hoặc response đều được bỏ qua.

Ngược lại, **bỏ field consumer cần** là thay đổi có thể phá vỡ tích hợp. Không nới matcher để bỏ qua `reservationId` chỉ vì provider mới trả `id`.

### 8.4. Object lồng nhau và mảng

Giả sử provider trả:

```json
{
  "items": [
    {"sku":"SKU-901","quantity":2}
  ],
  "warehouse": {"code":"HCM"}
}
```

Pact array/object matcher có thể kiểm tra mỗi phần tử có đúng cấu trúc. Nhưng cần quyết định số phần tử phải bằng 1 hay chỉ cần ít nhất 1; thứ tự có ý nghĩa không; `sku` có được trùng không; và tổng quantity phải bằng số lượng yêu cầu hay không.

Các quy tắc tổng hợp hay liên quan nhiều lần gọi không tự được chứng minh bởi matcher riêng cho từng field. Provider integration test sẽ bổ sung cho những invariant này.

## 9. Những mismatch dễ bị hiểu sai

### 9.1. Số và tiền tệ

`2` là JSON number; `"2"` là JSON string. Số tiền `12.50` và `12.5` có thể tương đương về giá trị số nhưng khác scale ở mô hình `BigDecimal`; đổi `1250` thành `12.50` có thể là thay đổi đơn vị. Cần công bố đơn vị, precision và rounding thay vì chỉ viết matcher “number”.

### 9.2. Date-time, offset và precision

`2026-12-12T11:00:00Z` và `2026-12-12T18:00:00+07:00` là cùng một thời điểm nhưng khác biểu diễn. Nếu consumer parse offset linh hoạt, matcher chỉ cho `Z` có thể quá chặt. Nếu API cam kết UTC canonical, đổi thành local date-time không offset là breaking change.

`Instant`, `OffsetDateTime`, `DateTimeFormatter` và cấu hình Jackson cần được kiểm tra; regex không thay thế test TTL, ngày hợp lệ hay thứ tự thời gian.

### 9.3. Jackson và mapping DTO

Một trường biến mất có thể do `@JsonInclude(Include.NON_NULL)`, getter bị đổi tên, `@JsonProperty`, naming strategy camelCase/snake_case, enum serialization hoặc lazy field chưa được load. Khi actual response có JSON sai, hãy quan sát raw response rồi truy vào DTO/controller/converter, không chỉnh contract theo một serializer đang lỗi.

### 9.4. HTTP errors từ framework

`@RestControllerAdvice`, Spring Security hoặc gateway có thể tạo response lỗi mà controller không trực tiếp kiểm soát. Ví dụ Pact mong `409 application/problem+json` nhưng provider trả HTML 500. Phải xác định lỗi xuất phát từ provider domain handler, framework hay layer proxy, đặc biệt với các tương tác âm.

## 10. Đọc kết quả mismatch theo expected/actual/path

Các thông báo dưới đây là **minh họa định dạng chẩn đoán**, không phải log nguyên văn của một phiên bản Pact cụ thể:

```text
Interaction:
  a request to reserve two available units

Provider state:
  SKU-901 has at least two units available

Expected status: 201
Actual status:   200

Body mismatch at $.reservationId:
  expected: a string (type matching rule)
  actual:   field missing

Body mismatch at $.status:
  expected: RESERVED
  actual:   PENDING
```

Cách đọc:

1. Interaction và state xác định chính xác ngữ cảnh phải điều tra.
2. Status sai có thể chỉ ra provider đang trả response từ một nhánh khác.
3. `$.reservationId` thiếu hoàn toàn, không phải chỉ khác ID mẫu.
4. `$.status` sai literal nghiệp vụ.
5. Khi có nhiều sai khác, tìm xem chúng có chung một nguyên nhân, ví dụ response của handler khác, hay không.
6. Sau khi sửa nguyên nhân gốc, chạy lại verification để biết những mismatch còn lại.

Nếu Pact báo thiếu field `reservationId` trong response `401`, đừng vội sửa Jackson mapping của success DTO. Hãy kiểm tra tại sao request bị chặn trước controller.

## 11. Ma trận nguyên nhân và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra ưu tiên |
|---|---|---|
| `401` thay `201` | Thiếu test authentication | Security filter/principal/header trong request |
| `403` thay `201` | Sai quyền/scope | Test role và route security |
| `404` thay `201` | Sai path hoặc resource fixture thiếu | Target host/port/context path, state data |
| `409` thay `201` | Hết hàng, key đã dùng hoặc state sai | Tồn kho, idempotency store, fixture |
| `415` thay `201` | Sai media type request | `Content-Type` và `consumes` |
| `500` thay `201` | Exception provider/test infrastructure | Logs ứng dụng đã redacted |
| Status đúng, `Content-Type` sai | Converter/handler | Spring `produces`, `ResponseEntity` |
| Status đúng, thiếu JSON field | Serialization hoặc DTO đổi | Raw JSON, `@JsonProperty` và mapper |
| Field đúng nhưng type sai | DTO mapping | Jackson, record/model, numeric type |
| Field đúng kiểu nhưng literal sai | State hoặc business rule | Interaction state và domain logic |
| Timestamp fail regex | Format timezone/precision | `java.time` và serializer |
| Array shape mismatch | Dữ liệu collection sai | Fixture và Pact array matcher |
| Test chạy lúc xanh lúc đỏ | Shared data/clock/order | Isolation và concurrency |

Một provider verification fail không tự phân biệt “lỗi implementation” với “test state không đúng”. Quy trình debug cần sử dụng bằng chứng của request, actual response và setup state để xác định.

## 12. Kiểm tra response lỗi theo hợp đồng consumer

Nhánh thiếu hàng cũng phải được verify nếu consumer xử lý nó:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Insufficient stock",
  "status": 409,
  "code": "INSUFFICIENT_STOCK"
}
```

Provider state:

```java
@State("SKU-901 has zero units available")
void outOfStock() {
    inventoryTestFixture.resetReservationsFor("SKU-901");
    inventoryTestFixture.replaceAvailable("SKU-901", 0);
}
```

Những điều consumer có thể cần:

- Mã status `409` chứ không phải `201` hoặc một lỗi chung `500`.
- Media type `application/problem+json` để parser xử lý được.
- `code=INSUFFICIENT_STOCK` để hiển thị thiếu hàng thay vì retry vô hạn.
- `type` ổn định nếu client dựa vào định danh loại lỗi.
- Các field validation có đường dẫn đến thuộc tính sai khi đó là lỗi `422`.
- Không lộ exception, SQL, stack trace hoặc thông tin nhạy cảm trong public response.

Nếu provider đổi thành `422/OUT_OF_STOCK`, dù body vẫn là JSON, consumer đang phân nhánh theo `409/INSUFFICIENT_STOCK` có thể hỏng. Contract nên bắt được nếu kỳ vọng đó được mô tả.

`title` và `detail` trong Problem Details thường là nội dung cho con người và có thể được dịch/sửa; không nhất thiết phải so exact nếu consumer không dùng câu chữ làm khóa điều khiển luồng.

## 13. Response khớp chưa có nghĩa nghiệp vụ đúng

Verifier quan sát interaction HTTP đơn lẻ; nó chưa chứng minh:

- Sau `201` database đã trừ đúng hai đơn vị tồn kho.
- Gửi lại cùng `Idempotency-Key` không tạo reservation thứ hai.
- Hai request đồng thời không làm tồn kho âm.
- `expiresAt` đúng TTL và thực sự được áp dụng khi hết hạn.
- `reservationId` thực sự có thể truy vấn ở request kế tiếp.
- Các tenant không truy cập chéo dữ liệu.
- Một event được publish đúng một lần sau commit.

Với nghiệp vụ quan trọng, thêm stateful/integration test trên provider thật. Ví dụ minh họa:

```java
@Test
void reservesExactlyTwoUnits() throws Exception {
    inventoryTestFixture.replaceAvailable("SKU-901", 5);

    mvc.perform(post("/api/reservations")
            .contentType(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key", "int-order-901")
            .content("""
                {"sku":"SKU-901","quantity":2}
                """))
        .andExpect(status().isCreated());

    assertEquals(
        3,
        inventoryTestFixture.getAvailable("SKU-901")
    );
}
```

Đoạn mã giả định có `MockMvc mvc`, các imports và fixture test phù hợp. Đây không phải Pact verification; nó bổ sung bằng chứng về **hậu điều kiện**, không thể suy ra từ matcher status/body.

## 14. Khi nào sửa provider, khi nào sửa Pact?

Đừng “làm xanh” bằng cách sửa đồng thời cả implementation lẫn expectation mà không hiểu hợp đồng.

```mermaid
flowchart TD
    A[Provider verification fail] --> B{Target và state đúng?}
    B -->|Không| C[Sửa test setup / provider state]
    B -->|Có| D[So expected và actual theo status, header, body]
    D --> E{Consumer vẫn cần expectation này?}
    E -->|Có| F[Sửa provider hoặc migration có phối hợp]
    E -->|Không| G[Cập nhật consumer và Pact có chủ đích]
    C --> H[Chạy lại provider verification]
    F --> H
    G --> I[Chạy lại consumer test và publish Pact version mới]
    I --> H
    H --> J[Đánh giá các consumer version đang hỗ trợ]
```

Ví dụ:

- Controller đổi nhầm `201` thành `200`: sửa provider.
- Fixture trùng idempotency key nên trả `409`: sửa state/test setup.
- Pact exact-match `reservationId=res-901` dù client chỉ cần string ID: consumer chỉnh matcher, chạy lại consumer test và publish phiên bản Pact mới.
- Đổi response field `reservationId` thành `id` có chủ đích: cần migration, giữ field cũ khi còn consumer sử dụng hoặc phiên bản API phù hợp.

Không nên ghi đè Pact của cùng một **consumer version bất biến** bằng nội dung khác để che kết quả verification cũ. Version contract và kết quả cần truy vết được tới build đã chạy test.

## 15. Những nguyên nhân khiến provider verification flaky

### Đồng hồ và ID động

Provider tạo `createdAt = Instant.now()` và ID ngẫu nhiên; contract nên match định dạng/kiểu thích hợp, không khóa mọi response vào mẫu sinh trước. Nếu cần kiểm tra TTL, provider test nên inject `Clock` cố định hoặc đánh giá quan hệ thời gian trong khoảng cho phép.

### Dữ liệu dùng chung

Hai pipeline cùng dùng `SKU-901` trong database test: một test đặt stock=0, test kia mong stock=5. Kết quả `409` hoặc `201` phụ thuộc thời điểm, không phản ánh tính đúng của một state xác định. Cần tách database/schema/tenant/container, hoặc cô lập key và reset có kiểm soát.

### Transaction chưa commit

State handler tạo dữ liệu trong transaction test, request HTTP ở thread khác không thấy. Controller trả `404` dù state setup báo hoàn tất. Kiểm tra transaction boundaries và visibility.

### Phụ thuộc ngoài không ổn định

Nếu provider thực gọi email server, payment gateway hoặc upstream khác, verification có thể phụ thuộc mạng, quota và môi trường. Có thể dùng test doubles cho phụ thuộc bên ngoài ranh giới đang xác minh, nhưng không được mock response chính của provider.

### Profile không đại diện

Test profile vô tình bỏ qua validation hoặc thay đổi security/serializer. Verification xanh chỉ chứng minh cấu hình đã chạy; cần kiểm tra cấu hình đó đại diện cho hành vi API production cần bảo vệ.

### Test template không có invocation

JUnit Jupiter không phát hiện test hoặc Broker không trả Pact nào: build vẫn có thể kết thúc mà không có verification thực. Đừng coi số interaction bằng 0 là thành công tương thích. Phải kiểm soát nguồn, số lượng và tên consumer/provider được nạp.

## 16. Nhiều consumer và trách nhiệm tương thích

Một provider có thể phục vụ:

- OrderService: cần `reservationId`, `status`, `expiresAt`.
- ShippingService: cần `reservationId` và địa chỉ.
- BillingService: cần `reservationId` và giá trị thanh toán.

Provider có thể giữ hợp đồng BillingService nhưng làm hỏng OrderService khi bỏ `expiresAt`. Vì thế, xác minh các Pact từ những **phiên bản consumer đang còn được hỗ trợ** là quan trọng; không chỉ chạy hợp đồng mới nhất từ một nhánh.

Đánh giá breaking change phải nhìn từ hướng consumer:

| Thay đổi provider | Rủi ro |
|---|---|
| Xóa một field response đang được dùng | Client deserialize/mapping thất bại |
| Thêm field tùy chọn | Thường chấp nhận được nếu client bỏ qua field lạ; có ngoại lệ |
| Đổi enum `RESERVED` thành `CONFIRMED` | Nhánh trạng thái bị hỏng |
| Đổi `201` thành `202` | Consumer tưởng đã hoàn tất thao tác |
| Đổi media type lỗi thành HTML | Error mapper không parse được |
| Đổi đơn vị số tiền nhưng vẫn là number | Sai nghiệp vụ mà matcher kiểu không bắt được |
| Đổi policy idempotency | Retry có thể tạo giao dịch trùng |

Pact consumer-driven kiểm tra những gì consumer đã mô tả. Những phụ thuộc chưa được ghi trong Pact cần được phát hiện qua API spec diff, integration test hoặc theo dõi vận hành khác.

## 17. Pact Broker và CI/CD: biến verification thành bằng chứng phiên bản

Ở workflow nhiều repository, consumer publish Pact theo **consumer version/branch**, provider CI tải các Pact liên quan, chạy verification trên một build provider xác định rồi publish kết quả theo **provider version**. Pact Broker có thể hỗ trợ `can-i-deploy` để đánh giá khả năng triển khai của những tổ hợp phiên bản đã có bằng chứng.

```mermaid
flowchart TD
    A[Consumer CI sinh Pact] --> B[Publish Pact theo consumer version]
    B --> C[Provider CI chọn Pact cần xác minh]
    C --> D[Thiết lập provider state và HTTP target]
    D --> E[Chạy verify trên ứng dụng provider thật]
    E --> F{Response matches expected?}
    F -->|Không| G[Điều tra mismatch rồi sửa có chủ đích]
    G --> E
    F -->|Có| H[Publish verification result theo provider version]
    H --> I[can-i-deploy cho môi trường đích]
    I --> J[Triển khai khi đủ evidence và các gate khác]
```

Test từ Pact Broker có thể dùng `@PactBroker` thay cho `@PactFolder` (chọn một nguồn phù hợp với cấu hình cụ thể). Minh họa annotation:

```java
@Provider("InventoryService")
@PactBroker(host = "pact-broker.example.test", scheme = "https")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryProviderBrokerTest {
    // HttpTestTarget, JUnit test template và @State như ví dụ.
}
```

Khi triển khai, nhóm cần xác định consumer version selectors, đường kết nối Broker, cơ chế cấp token qua secret store, provider branch/version và chính sách publish kết quả phù hợp với bản Pact JVM đang dùng. Không ghi token thật vào Java annotation, Pact artifact hoặc CI logs.

Một verification report cần ghi:

```text
Provider: InventoryService
Provider version: <commit-sha>
Consumer: OrderService
Interaction: a request to reserve two available units
State: SKU-901 has at least two units available
Expected: 201 + application/json + status=RESERVED
Actual:   200 + application/json + status=PENDING
Result:   FAILED
```

Đây là ví dụ cách trình bày bằng chứng cho người phát triển, không phải log nguyên văn của Pact JVM.

**Lưu ý:** Broker không chạy test thay provider CI. Việc publish một Pact hoặc ghi nhận provider version không đủ để chứng minh compatibility; phải có kết quả verification khớp đúng nội dung Pact và phiên bản implementation. Thay đổi một provider build cần verification mới phù hợp trước khi sử dụng làm cổng triển khai.

## 18. Phân biệt với Spring Cloud Contract

Trong workflow Spring Cloud Contract (SCC), contract Groovy/YAML thường do provider quản lý. SCC có thể tạo **provider tests** và **stub artifacts** cho consumer. Ví dụ một contract minh họa:

```groovy
Contract.make {
    description "Reserve available stock"

    request {
        method POST()
        url "/api/reservations"
        headers {
            contentType(applicationJson())
        }
        body(sku: "SKU-901", quantity: 2)
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: "res-901",
            status: "RESERVED"
        )
    }
}
```

Generated provider tests đối chiếu response thật của provider với contract SCC, còn Stub Runner phục vụ consumer testing từ stub đã sinh. Tuy nhiên:

- Pact DSL và SCC DSL không dùng chung các matcher một cách tự động.
- Một stub SCC chạy xanh không chứng minh provider đang triển khai đã vượt generated tests.
- Literal `reservationId=res-901` trong ví dụ có thể quá chặt với ID động; cần matcher SCC phù hợp nếu đó là dữ liệu sinh động.
- Pact Broker hướng tới tương tác consumer-driven có kết quả verification theo cặp version; SCC quản lý contract/stub artifact theo workflow provider-driven hoặc tổ chức của nhóm.

Dù chọn Pact hay SCC, phép đối chiếu có ý nghĩa khi response quan sát được do **implementation provider thực** tạo ra, không phải response viết sẵn trong mock.

## 19. Bài thực hành: ba trường hợp đỏ, ba cách sửa khác nhau

Sử dụng cùng endpoint `POST /api/reservations`, với fixture test cô lập.

### Trường hợp A — Provider đổi status

- Expected: `201`, actual: `200`.
- State: còn hàng, request vào controller đúng.
- Phân tích: xem `ResponseEntity` và chính sách API; nếu consumer vẫn cần `201`, sửa provider.

```java
return ResponseEntity
    .status(HttpStatus.CREATED)
    .body(new ReservationResponse(id, "RESERVED"));
```

### Trường hợp B — Sai state

- Expected: `201`, actual: `409/INSUFFICIENT_STOCK`.
- State method báo đã chạy nhưng stock trong test DB bằng 0.
- Phân tích: kiểm tra reset dữ liệu, transaction visibility, key và chạy song song; sửa fixture trước khi đụng Pact.

### Trường hợp C — Matcher quá chặt

- Expected: `reservationId=res-901` là exact literal.
- Actual: `reservationId=res-982`, đều là chuỗi ID.
- Consumer chỉ lưu và dùng ID như opaque value.
- Phân tích: consumer có thể đổi sang matcher kiểu/định dạng phù hợp, chạy lại consumer test, publish Pact version mới và provider verify lại.

| Trường hợp | Ưu tiên sửa | Lý do |
|---|---|---|
| A | Provider code | Status là cam kết consumer còn phụ thuộc |
| B | Test state/fixture | Chưa kiểm tra trong đúng tiền điều kiện |
| C | Consumer contract | Expectation không phản ánh nhu cầu thật |

Đừng thay mọi matcher thành “bất kỳ” để giải quyết cả ba. Khi đó test xanh nhưng không còn khả năng bắt breaking change đáng kể.

## 20. Checklist trước khi kết luận provider tương thích

- [ ] Đúng tên provider và đúng Pact được chọn cho phiên bản consumer liên quan.
- [ ] JUnit Jupiter thực sự chạy test template; không có trạng thái “0 tests”.
- [ ] Request verification đi tới ứng dụng Spring provider thật, không phải stub response.
- [ ] Target HTTP host/port/path/context root chính xác.
- [ ] Authentication, authorization và header được cấu hình phù hợp ranh giới hợp đồng.
- [ ] Mỗi `given(...)` cần thiết có state handler và dữ liệu tương ứng.
- [ ] Fixture tách khỏi production, có thể chạy lại và visible cho HTTP request.
- [ ] HTTP status đúng với expectation, không chỉ đúng nhóm 2xx/4xx.
- [ ] Các response headers quan trọng như `Content-Type` được so khớp theo API.
- [ ] JSON field bắt buộc, kiểu dữ liệu, literal, null/absent và cấu trúc nested được kiểm tra.
- [ ] Giá trị động dùng matcher phù hợp; không cố định ID/timestamp nếu không cần.
- [ ] Đã đọc expected, actual và matching rules trước khi sửa contract.
- [ ] Đã phân biệt lỗi setup 401/404/409/500 với lỗi response nghiệp vụ thật.
- [ ] Các nhánh lỗi quan trọng với consumer có Pact interaction riêng.
- [ ] Bất biến stateful/idempotency/concurrency/TTL được test bổ sung.
- [ ] Provider verification failure làm CI đỏ và không bị nuốt exception.
- [ ] Verification result gắn đúng Pact content, consumer version và provider version.
- [ ] Pact Broker `can-i-deploy` đánh giá tổ hợp version đang triển khai, không chỉ build mới nhất.
- [ ] Mọi log/artifact tránh token, cookie, credential và dữ liệu nhạy cảm.
- [ ] Không sửa hoặc ghi đè hợp đồng cũ chỉ để bỏ qua một implementation regression.

**Kết luận:** đối chiếu phản hồi thực tế với hợp đồng consumer là kiểm tra **response do provider thật tạo ra**, trong **provider state xác định**, theo **status, header, body và matcher** mà consumer đã công bố. Khi verification thất bại, cần xác định request đã đến đúng nơi chưa, state đã được chuẩn bị chưa và actual khác expected ở phần nào trước khi chọn sửa provider, fixture hay hợp đồng. Kết hợp Pact provider verification với test nghiệp vụ có trạng thái và các cổng Pact Broker/CI/CD cho phép nhóm thu được bằng chứng tương thích có thể truy vết, phát hiện breaking change sớm mà không đánh đồng một mock test chạy xanh với khả năng tích hợp thực tế.

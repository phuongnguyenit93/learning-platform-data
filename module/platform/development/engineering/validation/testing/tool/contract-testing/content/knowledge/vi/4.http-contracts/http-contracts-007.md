# UUID, ngày giờ, múi giờ và giá trị được tạo động

Trong hợp đồng HTTP, một số giá trị thay đổi mỗi lần yêu cầu được xử lý: mã đơn hàng được tạo mới, thời điểm tạo bản ghi, hạn thanh toán, mã tương quan để theo dõi request hoặc đường dẫn của tài nguyên vừa được tạo. Nếu test so sánh toàn bộ response với một JSON cố định, những giá trị hợp lệ này có thể khiến bài kiểm thử thất bại dù consumer vẫn hoạt động đúng. Ngược lại, nếu nới lỏng đến mức “chỉ cần là chuỗi”, hợp đồng có thể bỏ lọt UUID sai định dạng, timestamp không có múi giờ hoặc thời hạn đã hết hiệu lực.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, bài học thuộc chương **Hợp đồng HTTP** và trình bày cách thiết kế hợp đồng cho UUID, ngày giờ, múi giờ và dữ liệu sinh động trong Java/Spring. Pact giúp consumer mô tả **kiểu, định dạng và kỳ vọng hành vi** bằng matcher và giá trị ví dụ; provider verification kiểm tra response của ứng dụng thật; Pact Broker liên kết kết quả với các phiên bản triển khai. Spring Cloud Contract cung cấp cách biểu diễn tương tự thông qua hợp đồng và stub. Điểm xuyên suốt là **tách phần có thể biến đổi khỏi phần mang ý nghĩa nghiệp vụ mà consumer cần bảo vệ**.

## 1. Vấn đề của giá trị động trong contract testing

Giả sử `checkout-service` gọi `orders-service` để tạo đơn:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json

{"sku":"SKU-42","quantity":2}
```

Provider có thể trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/550e8400-e29b-41d4-a716-446655440000

{
  "orderId": "550e8400-e29b-41d4-a716-446655440000",
  "status": "PENDING",
  "createdAt": "2026-12-12T10:00:00Z",
  "expiresAt": "2026-12-12T10:15:00Z"
}
```

Ở lần gọi tiếp theo, `orderId` và `createdAt` có thể đổi, nhưng những kỳ vọng sau vẫn cần đúng:

- Response có HTTP status `201`.
- `orderId` hiện diện, có định dạng UUID đã thỏa thuận và được consumer đọc thành công.
- `status` bằng `PENDING` nếu luồng tạo đơn yêu cầu trạng thái đó.
- `createdAt` và `expiresAt` biểu diễn mốc thời gian có thể parse theo quy ước API.
- `expiresAt` xảy ra **sau** `createdAt` và thời lượng hiệu lực phù hợp với quy tắc nghiệp vụ.
- Header `Location` có thể chứa đường dẫn tài nguyên mới, nếu consumer sử dụng nó.
- Nếu consumer cần liên hệ `orderId` và `Location`, chúng phải tham chiếu **cùng một đơn hàng**.

Một matcher kiểm tra “`orderId` là string” không đủ để bảo vệ định dạng UUID. Một matcher kiểm tra “`expiresAt` là timestamp” cũng không tự chứng minh nó muộn hơn `createdAt`. Khi thiết kế hợp đồng, phải phân biệt **hình dạng**, **giá trị**, **quan hệ giữa các trường** và **hành vi của consumer**.

## 2. Phân loại dữ liệu: cái gì ổn định, cái gì động?

| Trường/hành vi | Có thể đổi giữa các lần gọi? | Consumer thường cần gì? | Cách kiểm tra phù hợp |
|---|---|---|---|
| `status: "PENDING"` | Thường ổn định theo kịch bản | Đúng trạng thái nghiệp vụ | Giá trị chính xác |
| `orderId` | Có | UUID đúng quy ước; sử dụng được làm ID | Matcher UUID/regex và parse |
| `createdAt` | Có | Thời gian hợp lệ, có offset/UTC | Matcher định dạng + parse |
| `expiresAt` | Có | Thời điểm hết hạn và quan hệ với `createdAt` | Matcher + kiểm tra bất biến nghiệp vụ |
| `Location` | Có thể | URL/path trỏ đến tài nguyên mới | Matcher cấu trúc; kiểm tra quan hệ nếu cần |
| `X-Request-Id` | Có | Có giá trị hợp lệ nếu dùng theo dõi | Matcher hình dạng hoặc kiểm tra presence |
| `ETag` | Có | Token dùng cho yêu cầu điều kiện | Giá trị/định dạng theo giao thức; không khóa một token mẫu |
| `businessDate` | Có thể | Ngày theo lịch nghiệp vụ | Định dạng `yyyy-MM-dd` và quy tắc miền |
| `timeZone` | Tùy miền | Zone ID cụ thể hoặc thuộc tập hỗ trợ | Giá trị/miền hợp lệ, không tự gộp với offset |

**Một giá trị động vẫn có hợp đồng.** Việc không thể dự đoán chính xác `orderId` không có nghĩa provider được phép trả `"abc"`; việc thời gian thay đổi không có nghĩa provider được phép trả timestamp thiếu thông tin offset nếu consumer cần một instant xác định.

## 3. UUID: định dạng, phiên bản và tính duy nhất

UUID là định danh 128-bit, thường được truyền dưới dạng chuỗi có dấu gạch nối. Ví dụ phổ biến:

```text
550e8400-e29b-41d4-a716-446655440000
```

Dạng văn bản chuẩn thường gồm năm nhóm hex có độ dài `8-4-4-4-12`, phân cách bằng `-`. Một UUID không tự động thể hiện thứ tự tạo, tính bảo mật hay khả năng dự đoán. Tính duy nhất thực tế phụ thuộc thuật toán tạo và cách sử dụng; **matcher hợp đồng không thể chứng minh tính duy nhất toàn cục**.

### 3.1. Chọn mức ràng buộc phù hợp

- Nếu consumer chỉ lưu và truyền lại ID như opaque string, hợp đồng có thể cần bảo vệ định dạng do API đã hứa, không cần khóa nội dung.
- Nếu consumer parse ID bằng `UUID.fromString`, trường phải dùng biểu diễn mà parser chấp nhận.
- Nếu API cam kết **UUID v4**, matcher nên giới hạn ký tự phiên bản và variant tương ứng. Nếu API cho phép UUID v7 hoặc nhiều phiên bản, không được vô tình khóa chặt v4.
- Nếu ID phải xuất hiện trong cả body và `Location`, việc hai trường riêng lẻ “đều là UUID” không chứng minh chúng bằng nhau.

Ví dụ regex cho UUID v4 ở dạng canonical text:

```regex
^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-4[0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$
```

Regex này kiểm tra cấu trúc v4; nó không chứng minh ID chưa từng được tạo, không thể đoán trước hoặc có bản ghi tương ứng trong database. Nếu không có cam kết về phiên bản, nên dùng matcher UUID tổng quát mà thư viện hỗ trợ hoặc một mẫu được thống nhất cho API, thay vì giả định mọi UUID là v4.

### 3.2. Kiểm tra parser ở phía Java consumer

Giả sử consumer nhận `orderId` dưới dạng chuỗi và chuyển thành `UUID`:

```java
UUID orderId = UUID.fromString(response.orderId());
```

Nếu định dạng bị phá vỡ, consumer có thể ném `IllegalArgumentException`. Trong consumer contract test, hãy gọi adapter nhận response thật từ mock server và xác nhận mã production parse được. Khi cần bảo vệ **dạng văn bản canonical** ngoài khả năng parse, có thể kiểm tra riêng bằng regex hoặc quy ước serialization.

Đừng tạo một UUID ngẫu nhiên mới trong mỗi assertion rồi so sánh với response. Giá trị mong đợi chính xác sẽ không ổn định. Một ví dụ UUID **cố định trong mock response** là bình thường; matcher mới là thứ quyết định provider verification có được chấp nhận các UUID hợp lệ khác hay không.

## 4. Ngày, giờ và thời điểm tuyệt đối không phải một khái niệm

Các chuỗi sau đều có thể xuất hiện trong API nhưng mang ý nghĩa khác nhau:

| Biểu diễn | Loại dữ liệu gợi ý | Có xác định duy nhất một instant? |
|---|---|---|
| `2026-12-12` | Ngày theo lịch (`LocalDate`) | Không |
| `09:30:00` | Giờ trong ngày (`LocalTime`) | Không |
| `2026-12-12T09:30:00` | Ngày giờ địa phương (`LocalDateTime`) | Không |
| `2026-12-12T09:30:00+07:00` | Ngày giờ có UTC offset (`OffsetDateTime`) | Có |
| `2026-12-12T02:30:00Z` | Mốc UTC (`Instant`) | Có |
| `2026-12-12T09:30:00+07:00[Asia/Ho_Chi_Minh]` | Thời gian có vùng (`ZonedDateTime`) | Có, kèm quy tắc vùng |

Hai chuỗi:

```text
2026-12-12T09:30:00+07:00
2026-12-12T02:30:00Z
```

biểu diễn **cùng một instant**. Nếu consumer chỉ cần biết sự kiện xảy ra khi nào, so sánh nguyên văn hai chuỗi là quá chặt. Nhưng nếu consumer hiển thị đúng múi giờ của người dùng hoặc tạo lịch theo vùng, việc provider thay đổi offset hoặc zone ID có thể ảnh hưởng hành vi.

### 4.1. Nên chọn kiểu Java nào?

| Nhu cầu | Kiểu Java thường phù hợp | Lưu ý |
|---|---|---|
| Thời điểm tạo bản ghi, log sự kiện | `Instant` | Mốc thời gian tuyệt đối, không mang zone hiển thị |
| Timestamp API có offset `+07:00` hoặc `Z` | `OffsetDateTime` | Lưu được offset được gửi |
| Lịch cuộc hẹn theo quy tắc một vùng | `ZonedDateTime` + `ZoneId` | Xem xét DST và quy tắc vùng theo ngày |
| Ngày thanh toán hoặc ngày sinh | `LocalDate` | Không tự gán UTC |
| Giờ mở cửa hằng ngày | `LocalTime` cùng quy ước zone | Không phải timestamp tuyệt đối |
| Ngày giờ địa phương chưa có vùng | `LocalDateTime` | Không tự đổi thành `Instant` nếu chưa biết zone |

Trong Java/Spring, nên dùng `java.time` và cấu hình Jackson để serialize/deserialize theo định dạng đã thỏa thuận, thay vì tùy tiện chuyển ngày giờ sang chuỗi bằng `toString()` ở nhiều nơi.

### 4.2. ISO 8601, RFC 3339 và độ chính xác

Các API HTTP thường chọn một dạng RFC 3339/ISO 8601 có offset cho timestamp:

```text
2026-12-12T10:00:00Z
2026-12-12T17:00:00+07:00
2026-12-12T10:00:00.123Z
```

Cần thống nhất:

- Trường yêu cầu **UTC `Z`** hay cho phép offset như `+07:00`?
- Phần giây thập phân có tùy chọn không, tối đa bao nhiêu chữ số?
- Có cho phép bỏ giây, dùng dấu cách thay `T` hoặc dùng dấu phẩy thập phân không?
- Trường chứa **timestamp** hay chỉ là **ngày**?
- Provider có được trả epoch number không, hay phải là JSON string?

Nếu provider đổi từ `"2026-12-12T10:00:00Z"` sang số `1797069600000`, đó là thay đổi **kiểu dữ liệu** và **quy ước đơn vị**. Một giá trị epoch biểu diễn bằng giây khác với mili giây theo hệ số 1.000; matcher chỉ kiểm tra JSON number sẽ không bảo vệ được quy ước này.

Regex có thể kiểm tra **dáng vẻ** của timestamp, nhưng không đủ để xác minh mọi ngày đều hợp lệ: một chuỗi chứa ngày `2026-02-30` vẫn có thể khớp regex đơn giản. Khi consumer cần timestamp hợp lệ về ngữ nghĩa, dùng parser `OffsetDateTime.parse`, `Instant.parse` hoặc bộ định dạng `DateTimeFormatter` thích hợp.

## 5. Offset không đồng nghĩa với múi giờ theo khu vực

Offset `+07:00` là chênh lệch cố định so với UTC tại một thời điểm. Zone ID như `Asia/Ho_Chi_Minh` hoặc `America/New_York` biểu thị **bộ quy tắc thời gian** của một khu vực, có thể bao gồm thay đổi offset theo ngày.

```json
{
  "meetingAt": "2026-12-12T09:00:00+07:00",
  "timeZone": "Asia/Ho_Chi_Minh"
}
```

Nếu ứng dụng chỉ cần đối chiếu một sự kiện đã xảy ra, `meetingAt` có offset đủ để suy ra instant. Nếu hệ thống cần đặt lịch “09:00 mỗi thứ Hai theo giờ New York”, một offset cố định **không đủ** để tính các lần tiếp theo vì thời gian mùa hè có thể thay đổi. Khi đó phải thống nhất zone ID theo cơ sở dữ liệu IANA và quy tắc lịch.

### 5.1. DST tạo thời điểm mơ hồ và thời điểm không tồn tại

Ở các vùng chuyển giờ mùa hè, có thể xảy ra:

- **Gap:** một số giờ địa phương không tồn tại khi đồng hồ được đẩy tới.
- **Overlap:** một số giờ địa phương lặp hai lần khi đồng hồ được kéo lùi.

Ví dụ, tại `America/New_York` trong kỳ chuyển về giờ chuẩn, `01:30` có thể xảy ra hai lần với hai offset khác nhau. Chỉ gửi `2026-11-01T01:30:00` mà không có offset/zone có thể không đủ để chỉ ra một sự kiện duy nhất.

Nếu API nhận thời điểm đặt lịch theo `LocalDateTime + ZoneId`, provider cần quy tắc xử lý gap/overlap: từ chối, yêu cầu offset bổ sung, hoặc chọn một offset theo chính sách đã công bố. Contract test nên bảo vệ chính sách nào consumer thật sự phụ thuộc, đặc biệt với các kịch bản đặt lịch liên vùng.

### 5.2. Chuyển đổi đúng trong Java

```java
OffsetDateTime local =
    OffsetDateTime.parse("2026-12-12T17:00:00+07:00");

Instant instant = local.toInstant();

assertEquals(
    Instant.parse("2026-12-12T10:00:00Z"),
    instant
);

ZoneId userZone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime displayed = instant.atZone(userZone);

assertEquals(17, displayed.getHour());
```

Từ một `Instant`, có thể hiển thị theo nhiều vùng mà không đổi thời điểm thực tế. Nếu consumer cần **giữ nguyên offset gốc để hiển thị**, hãy lưu `OffsetDateTime` hoặc một trường offset riêng, thay vì chuyển hết về `Instant` rồi quên thông tin ban đầu.

## 6. Nguyên tắc thiết kế matcher cho dữ liệu động

Không nên áp dụng một matcher cho mọi trường. Dùng mức ràng buộc nhỏ nhất vẫn bảo vệ được hành vi.

| Phụ thuộc của consumer | Matcher/assertion nên cân nhắc | Vì sao |
|---|---|---|
| ID phải là UUID v4 | Regex UUID v4 hoặc UUID matcher tương ứng | Bắt sai cấu trúc và phiên bản |
| Chỉ cần opaque string không rỗng | String matcher có ràng buộc độ dài | Tránh gắn định dạng không có trong API |
| Timestamp có offset | Regex/format matcher cho offset + parse | Bảo vệ hình thức và khả năng đọc |
| Timestamp phải là UTC `Z` | Matcher yêu cầu `Z` | Bảo vệ quy ước canonical của API |
| `expiresAt` sau `createdAt` | Assertion nghiệp vụ dùng `Instant` | Hai regex độc lập không kiểm tra quan hệ |
| `status` phải bằng `PENDING` | So khớp chính xác | Đây là trạng thái nghiệp vụ |
| `Location` trỏ đến cùng ID trong body | Assertion quan hệ hoặc test provider bổ sung | Hai matcher độc lập không chứng minh hai ID bằng nhau |
| Ngày không được ở quá khứ | Assertion với `Clock` kiểm soát | So sánh cần khái niệm “hiện tại” xác định |
| Header `Date` theo HTTP-date | Parser/format theo HTTP-date | Không áp dụng máy móc regex ISO timestamp cho header HTTP |

Một giá trị mẫu trong pact giúp mock server sinh phản hồi cho consumer, nhưng **matching rule** mới quyết định những phản hồi thực tế nào của provider được chấp nhận. Ví dụ `createdAt: "2026-12-12T10:00:00Z"` có thể là dữ liệu mẫu cố định; provider được phép trả timestamp khác nếu hợp đồng chỉ yêu cầu đúng định dạng.

## 7. Consumer test với Pact JVM: UUID và timestamp động

Ví dụ sau minh họa consumer `checkout-service` gọi `orders-service` để tạo đơn. API trả một UUID v4 và timestamp có UTC offset. Dự án thực tế cần import, dependency Pact JVM/JUnit 5 và cấu hình Spring phù hợp; DSL có thể có các matcher chuyên biệt cho UUID/date-time tùy phiên bản, còn ví dụ dùng `stringMatcher` để làm rõ quy tắc.

### 7.1. Định nghĩa matcher và interaction

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "orders-service")
class CreateOrderPactTest {

    private static final String UUID_V4 =
        "^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-4[0-9a-fA-F]{3}-"
        + "[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$";

    private static final String OFFSET_TIMESTAMP =
        "^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}"
        + "(?:\\.\\d{1,9})?(?:Z|[+-]\\d{2}:\\d{2})$";

    @Pact(consumer = "checkout-service")
    RequestResponsePact createsPendingOrder(
            PactDslWithProvider pact) {
        return pact
            .given("SKU-42 is orderable")
            .uponReceiving("checkout creates an order")
            .path("/v1/orders")
            .method("POST")
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-42")
                .integerType("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of(
                "Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringMatcher(
                    "orderId",
                    UUID_V4,
                    "550e8400-e29b-41d4-a716-446655440000")
                .stringMatcher(
                    "createdAt",
                    OFFSET_TIMESTAMP,
                    "2026-12-12T10:00:00Z")
                .stringMatcher(
                    "expiresAt",
                    OFFSET_TIMESTAMP,
                    "2026-12-12T10:15:00Z")
                .stringValue("status", "PENDING"))
            .toPact();
    }
}
```

Ý nghĩa của từng lựa chọn:

- `orderId` được kiểm tra theo hình dạng UUID v4; **không khóa đúng một ID**.
- `createdAt` và `expiresAt` có thể thay đổi; matcher yêu cầu chuỗi theo hình dạng timestamp có offset. Regex này **không xác minh lịch hợp lệ**.
- `status` được khóa bằng giá trị `PENDING` vì trạng thái đó là phần consumer cần.
- Giá trị mẫu cho UUID và timestamp giúp consumer test chạy ổn định trước Pact mock server.
- Provider state `SKU-42 is orderable` là điều kiện dữ liệu để provider verification chuẩn bị; state không phải endpoint production.

Regex có `^` và `$` để diễn đạt yêu cầu khớp toàn chuỗi ngay cả khi engine mặc định áp dụng tìm một phần. Nếu Pact JVM phiên bản đang dùng có `uuid` hoặc matcher thời gian chuyên biệt, có thể ưu tiên matcher đó, nhưng vẫn cần kiểm tra nó có bắt buộc phiên bản UUID, offset và độ chính xác mong muốn hay không.

### 7.2. Gọi HTTP adapter thật của consumer

Để Pact test phản ánh hành vi thực, consumer phải gọi chính adapter dùng trong ứng dụng:

```java
record CreateOrderRequest(String sku, int quantity) {}

record CreatedOrder(
    UUID orderId,
    OffsetDateTime createdAt,
    OffsetDateTime expiresAt,
    String status
) {}

final class OrdersClient {
    private final RestClient http;

    OrdersClient(String baseUrl) {
        http = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    CreatedOrder create(String sku, int quantity) {
        return http.post()
            .uri("/v1/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .body(new CreateOrderRequest(sku, quantity))
            .retrieve()
            .body(CreatedOrder.class);
    }
}
```

Ví dụ consumer test đặt trong lớp `CreateOrderPactTest` ở trên:

```java
@Test
@PactTestFor(pactMethod = "createsPendingOrder")
void canParseCreatedOrder(MockServer server) {
    OrdersClient client = new OrdersClient(server.getUrl());

    CreatedOrder result = client.create("SKU-42", 2);

    assertNotNull(result);
    assertNotNull(result.orderId());
    assertNotNull(result.createdAt());
    assertNotNull(result.expiresAt());
    assertEquals("PENDING", result.status());

    assertTrue(result.expiresAt().toInstant()
        .isAfter(result.createdAt().toInstant()));
}
```

Test dùng `UUID` và `OffsetDateTime` trong DTO để Jackson của ứng dụng parse JSON, thay vì chỉ dùng `String.contains`. Với Spring Boot, cần bảo đảm module Jackson hỗ trợ `java.time` đã được cấu hình. Pact mock server trả các **ví dụ cố định**, giúp test không phụ thuộc đồng hồ hiện tại. Quan hệ `expiresAt > createdAt` được kiểm tra trên response ví dụ; muốn bảo vệ quan hệ đó đối với **provider thật**, cần test provider thích hợp vì hai matcher regex độc lập không bảo đảm quan hệ.

Nếu consumer cần khẳng định đơn hết hạn sau đúng 15 phút, có thể kiểm tra:

```java
Duration ttl = Duration.between(
    result.createdAt().toInstant(),
    result.expiresAt().toInstant()
);

assertEquals(Duration.ofMinutes(15), ttl);
```

Chỉ khóa TTL bằng đúng 15 phút nếu đó là cam kết thực sự của API. Nếu provider cho phép TTL nằm trong một khoảng, hãy thiết kế assertion theo khoảng đã thỏa thuận.

## 8. Provider verification: UUID vẫn động, dữ liệu test vẫn kiểm soát được

Ở phía provider Spring Boot, verification gửi request từ pact đến ứng dụng thật. Provider có thể tạo UUID mới mỗi lần nhận request; regex chấp nhận các UUID v4 hợp lệ. Không cần ép provider trả một ID cố định chỉ để test xanh.

Ví dụ khung JUnit 5/Pact provider:

```java
@Provider("orders-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrdersProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void target(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 is orderable")
    void skuIsOrderable() {
        // Tạo dữ liệu SKU-42 trong DB test hoặc stub
        // dependency tương ứng với ứng dụng provider.
    }

    @TestTemplate
    @ExtendWith(
        PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Phần cấu hình Broker, dependency, import và setup dữ liệu được lược bỏ. Provider state phải tự chuẩn bị dữ liệu, không dựa vào interaction chạy trước. Đơn tạo trong mỗi lần verification cần được dọn hoặc lưu vào database kiểm thử cô lập; dịch vụ bên ngoài nên được thay bằng dependency có kiểm soát khi cần.

### 8.1. Cố định đồng hồ khi nghiệp vụ phụ thuộc “bây giờ”

Mã production nên nhận `Clock` qua dependency injection:

```java
final class OrderService {
    private final Clock clock;

    OrderService(Clock clock) {
        this.clock = clock;
    }

    OrderTimes newOrderTimes() {
        Instant created = Instant.now(clock);
        return new OrderTimes(
            created,
            created.plus(Duration.ofMinutes(15))
        );
    }
}

record OrderTimes(Instant createdAt, Instant expiresAt) {}
```

Trong một **test riêng** cho logic thời gian, có thể tạo clock cố định:

```java
Clock fixed = Clock.fixed(
    Instant.parse("2026-12-12T10:00:00Z"),
    ZoneOffset.UTC
);

OrderService service = new OrderService(fixed);
OrderTimes times = service.newOrderTimes();

assertEquals(
    Instant.parse("2026-12-12T10:15:00Z"),
    times.expiresAt()
);
```

Sử dụng `Clock.fixed` giúp kiểm tra TTL mà không phải `Thread.sleep()` hoặc so sánh với đồng hồ hệ thống ở hai thời điểm gần nhau. Nếu muốn kiểm tra tuyến HTTP đầy đủ, có thể inject một clock test riêng cho môi trường provider verification. Không cần cố định clock nếu matcher thời gian cho phép timestamp động và hợp đồng không yêu cầu một giá trị chính xác; việc cố định clock chỉ nên phục vụ quy tắc nghiệp vụ cần chứng minh.

### 8.2. Test quan hệ giữa các trường

Provider verification với pact có thể xác minh **mỗi trường** đúng định dạng. Nó không mặc nhiên chứng minh:

- `orderId` trong body bằng ID ở `Location`.
- `expiresAt` muộn hơn `createdAt`.
- Thời hạn đúng 15 phút.
- Timestamp thuộc một cửa sổ thời gian hợp lệ quanh lúc tạo đơn.
- ID thực sự liên kết với bản ghi tồn tại trong provider.

Những yêu cầu này nên được bảo vệ bằng provider integration test (và consumer test tương ứng nếu consumer phụ thuộc). Ví dụ ý tưởng:

```java
JsonNode payload = objectMapper.readTree(responseBody);

UUID id = UUID.fromString(
    payload.get("orderId").asText()
);
Instant created = OffsetDateTime.parse(
    payload.get("createdAt").asText()
).toInstant();
Instant expires = OffsetDateTime.parse(
    payload.get("expiresAt").asText()
).toInstant();

assertEquals(
    Duration.ofMinutes(15),
    Duration.between(created, expires)
);
assertEquals(
    "/v1/orders/" + id,
    locationHeader
);
```

Ở đây `responseBody` và `locationHeader` được lấy từ **cùng một HTTP response** trong test provider; phần gửi request, lấy header và fixture được lược bỏ. Nếu contract chỉ hứa Location là một absolute URI, việc so sánh cần phân tích URI và đối chiếu path thay vì giả định chuỗi relative path như ví dụ.

## 9. Spring Cloud Contract: matcher và giá trị mẫu

Spring Cloud Contract có thể biểu diễn tương tự bằng cách phân biệt **giá trị dùng khi sinh stub** với **quy tắc dùng khi xác minh provider**. Ví dụ minh họa Groovy DSL:

```groovy
Contract.make {
    description 'Create order with dynamic identifiers and timestamps'

    request {
        method 'POST'
        url '/v1/orders'
        headers {
            contentType(applicationJson())
        }
        body([
            sku: 'SKU-42',
            quantity: 2
        ])
    }

    response {
        status 201
        headers {
            contentType(applicationJson())
        }
        body([
            orderId: $(consumer(regex(
                '[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-4[0-9a-fA-F]{3}-' +
                '[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}'
            )), producer('550e8400-e29b-41d4-a716-446655440000')),
            createdAt: $(consumer(regex(
                '\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}Z'
            )), producer('2026-12-12T10:00:00Z')),
            status: 'PENDING'
        ])
    }
}
```

Ở **response** của Spring Cloud Contract, phía `consumer(...)` thể hiện matcher dùng trong provider test, còn phía `producer(...)` cung cấp giá trị mẫu cho stub; cách sinh và cú pháp chi tiết phụ thuộc phiên bản Spring Cloud Contract đang dùng. Ví dụ ở đây cố ý giới hạn `createdAt` về UTC `Z` không có giây thập phân để minh họa quy tắc riêng; nếu API cho phép offset hoặc fractional seconds, phải nới matcher tương ứng.

Cũng như Pact, một regex thời gian không thay cho kiểm tra lịch hợp lệ hoặc quan hệ thời điểm. Stub với timestamp mẫu giúp consumer test chạy ổn định, còn provider verification kiểm tra provider thực tế. Khi dùng Spring Cloud Contract, quy trình thường sinh provider test và stub artifact; khi dùng Pact, consumer tạo pact và provider xác minh pact, có thể chia sẻ qua Pact Broker.

## 10. Date/time trong request cũng cần hợp đồng

Không phải mọi timestamp đều do provider trả. Consumer có thể gửi:

- `startAt` và `endAt` trong request đặt lịch.
- `If-Modified-Since` hoặc `If-Unmodified-Since` trong HTTP header.
- `clientTime` để đo độ trễ hoặc đồng bộ.
- `date=2026-12-12` làm query parameter cho báo cáo theo ngày.

Ví dụ:

```http
GET /v1/reports?date=2026-12-12&timeZone=Asia%2FHo_Chi_Minh
```

`date` biểu diễn **ngày theo lịch**, không phải instant. `timeZone` là tên vùng để provider xác định ranh giới ngày. Nếu consumer chuyển `date` thành UTC lúc nửa đêm rồi bỏ zone, báo cáo có thể lệch ngày hoặc khoảng giờ.

Với request body:

```json
{
  "appointmentAt": "2026-12-12T09:00:00+07:00",
  "timeZone": "Asia/Ho_Chi_Minh"
}
```

Hợp đồng nên bảo vệ cả offset và zone ID nếu cả hai đều mang ý nghĩa trong API. Không tự thay `+07:00` bằng `Z` mà không chuyển đổi **giờ hiển thị** tương ứng. `09:00+07:00` và `09:00Z` là hai instant khác nhau.

### 10.1. Date header của HTTP không dùng ISO timestamp tùy tiện

Header HTTP `Date` theo quy ước HTTP-date, thường ở dạng:

```http
Date: Sat, 12 Dec 2026 10:00:00 GMT
```

Đây không phải JSON timestamp `2026-12-12T10:00:00Z`. Các header có quy tắc riêng như `If-Modified-Since` hoặc `Last-Modified` cũng cần dùng định dạng HTTP-date. Không áp dụng một matcher RFC 3339 cho mọi nơi có chữ “date”; hãy chọn parser và matcher theo **ngữ cảnh giao thức**.

## 11. Biến động do độ chính xác, chuẩn hóa và đồng hồ lệch

### 11.1. Độ chính xác đến giây, mili giây hay nano giây

Hai timestamp có thể biểu diễn cùng một instant nhưng khác độ chính xác:

```text
2026-12-12T10:00:00Z
2026-12-12T10:00:00.000Z
2026-12-12T10:00:00.000000000Z
```

Nếu consumer parse thành `Instant`, chúng có thể tương đương. Nếu consumer dùng so sánh chuỗi, chữ ký request hoặc cách lưu nguyên văn, chúng có thể khác nhau. Nên công bố quy tắc serialization: có cho phép fractional seconds không, tối đa bao nhiêu chữ số, có yêu cầu canonical representation không.

Với database, timestamp có thể bị làm tròn hoặc cắt độ chính xác. Nếu provider lưu xuống cơ sở dữ liệu rồi đọc lại, một phần mili/nano có thể mất. Hãy xác định khi nào có thể so sánh **cùng instant với sai số cho phép** và khi nào bắt buộc giá trị tuyệt đối chính xác.

### 11.2. Clock skew và test không ổn định

Hai service không nhất thiết có đồng hồ chính xác tuyệt đối như nhau. Kiểu assert sau dễ không ổn định:

```java
assertEquals(Instant.now(), receivedCreatedAt);
```

Thời gian trôi qua giữa lúc tạo response và lúc test đọc dữ liệu, nên ngay cả đồng hồ chuẩn cũng không thể kỳ vọng bằng nhau tuyệt đối. Khi nghiệp vụ yêu cầu “tạo gần hiện tại”, hãy capture thời điểm **trước và sau** request hoặc dùng clock được kiểm soát, rồi so sánh theo khoảng cho phép.

Ví dụ ý tưởng:

```java
Instant before = clock.instant();
CreatedOrder order = client.create("SKU-42", 2);
Instant after = clock.instant();

Instant createdAt = order.createdAt().toInstant();

assertFalse(createdAt.isBefore(before.minusSeconds(2)));
assertFalse(createdAt.isAfter(after.plusSeconds(2)));
```

Khoảng ±2 giây chỉ là **ví dụ**, không phải tiêu chuẩn chung. Giá trị sai số cần dựa trên giới hạn đồng hồ, mạng và nghiệp vụ; tránh đưa một tolerance tùy tiện vào hợp đồng nếu consumer yêu cầu độ chính xác lớn hơn.

### 11.3. Timezone mặc định của môi trường

Tránh dùng `LocalDateTime.now()` hoặc `ZoneId.systemDefault()` mà không có chủ đích trong logic hợp đồng quan trọng. Test chạy ở laptop cấu hình UTC+7 và CI cấu hình UTC có thể tạo ra chuỗi khác nhau nếu code lén dựa vào zone của máy.

Nên inject `Clock`, biểu diễn instant bằng UTC hoặc offset rõ ràng và chỉ chuyển sang timezone nghiệp vụ ở điểm hiển thị hoặc tính lịch. Đối với test xử lý ngày theo múi giờ, đặt zone tường minh thay vì trông đợi cấu hình OS.

## 12. Giá trị động khác: Location, ETag và correlation ID

UUID và timestamp là hai dạng phổ biến, nhưng nguyên tắc tương tự áp dụng cho các giá trị động khác.

### Header Location

```http
Location: /v1/orders/550e8400-e29b-41d4-a716-446655440000
```

Nếu consumer sử dụng header để truy cập tài nguyên vừa tạo, cần bảo vệ cấu trúc đường dẫn và mối liên hệ với ID, nếu đó là cam kết API. Nếu consumer không đọc header, đừng ràng buộc tùy tiện toàn bộ host/port sinh động của môi trường test.

### ETag

```http
ETag: "rev-42"
```

ETag thường là **opaque validator**; consumer cần lưu và gửi lại trong `If-Match` hoặc `If-None-Match`. Không suy rằng nội dung của ETag là số revision hoặc UUID trừ khi giao thức ứng dụng có cam kết như vậy. Không nhầm strong ETag và weak ETag có tiền tố `W/`; chúng có quy tắc so sánh HTTP khác nhau.

### Request ID, correlation ID

```http
X-Request-Id: 4c79e443-bde8-48f7-bde0-d32d5d2ff657
```

Nếu consumer chỉ chuyển tiếp correlation ID, có thể yêu cầu header tồn tại, có kiểu hoặc định dạng phù hợp và giữ nguyên khi chuyển tiếp. Nếu định dạng không được API cam kết, việc khóa UUID v4 có thể quá chặt. Nếu ID dùng trong tracing nhưng không ảnh hưởng tương tác API của consumer, hãy cân nhắc test riêng ở tầng observability.

**Đừng đưa token bí mật, ID nhạy cảm hoặc timestamp thực của production vào pact/stub.** Dùng dữ liệu mẫu giả nhưng đúng định dạng; cấu hình Broker và các credential nên được quản lý ở môi trường CI.

## 13. Ma trận tình huống: thay đổi nào có thể phá vỡ tích hợp?

| Thay đổi | Có thể phá vỡ vì | Bài kiểm tra cần có |
|---|---|---|
| UUID v4 → chuỗi `"order-123"` | Consumer parse UUID | Matcher UUID + consumer deserialization |
| UUID v4 → UUID v7 | Có thể không phá vỡ nếu API chấp nhận mọi UUID, nhưng phá vỡ hợp đồng khóa v4 | Thống nhất rõ hỗ trợ version nào |
| `createdAt` có `Z` → local datetime thiếu offset | Consumer cần xác định instant | Matcher timestamp có offset + parser |
| `2026-12-12T10:00:00Z` → `2026-12-12T17:00:00+07:00` | Thường cùng instant; có thể ảnh hưởng nếu API cam kết UTC string | Matcher theo quy ước và test so sánh instant |
| `expiresAt` trước `createdAt` | Thời hạn bất hợp lệ | Provider test bất biến thời gian |
| Giây → mili giây epoch | Đổi đơn vị, số có thể sai 1.000 lần | Contract ghi kiểu/đơn vị + test miền |
| `Location` chứa ID khác body | Consumer truy vấn sai tài nguyên | Test quan hệ body/header |
| Thêm phần mili giây vào timestamp | String equality có thể thất bại, parser có thể chấp nhận | Matcher/formatter dựa vào nhu cầu |
| Lịch hẹn chỉ còn offset, mất zone ID | Lịch lặp qua DST có thể sai | Contract zone ID và test lịch |
| Dùng giờ máy chạy CI thay giờ đã cấu hình | Test lệch môi trường | `Clock` và `ZoneId` tường minh |

Không nên coi mọi thay đổi biểu diễn là breaking change. Tiêu chí là **mã consumer và cam kết API có còn đáp ứng được hay không**. Tương tự, matcher quá thoáng có thể báo xanh dù provider vi phạm quy ước quan trọng.

## 14. Quy trình đưa matcher động vào Pact Broker và CI/CD

Với hệ thống nhiều nhóm triển khai độc lập, nên tổ chức như sau:

1. **Consumer** truy vết chỗ sử dụng ID, timestamp và các header động; quyết định trường nào chỉ cần định dạng và trường nào có quan hệ nghiệp vụ.
2. **Consumer test** dùng mock server của Pact, lấy giá trị mẫu ổn định và gọi adapter production để kiểm tra parse, mapping và hành vi.
3. **Publish pact** với phiên bản consumer có thể truy ngược về build/commit; tránh sửa thủ công file pact đã sinh.
4. **Provider verification** chạy trên ứng dụng Spring thật, chuẩn bị provider state và dữ liệu độc lập; kiểm tra matcher đối với UUID/timestamp được sinh ra.
5. **Provider integration test** bổ sung các bất biến khó biểu diễn bằng matcher từng trường, ví dụ TTL hoặc ID trong `Location` phải khớp ID body.
6. **Publish verification** gắn với đúng phiên bản provider lên Pact Broker.
7. **Trước deploy**, kiểm tra tính tương thích với các phiên bản đang chạy (ví dụ `can-i-deploy` khi dùng Pact Broker và thông tin môi trường được quản lý đầy đủ).
8. **Ghi nhận deployment** để Broker có dữ liệu phiên bản môi trường cho các lần quyết định sau.

Nếu dùng Spring Cloud Contract, có thể sinh provider test và stub từ contract với matcher và giá trị mẫu tương ứng. Dù dùng công cụ nào, **dữ liệu động của production** và **ví dụ cố định phục vụ stub/mock** phải được quản lý tách biệt.

## 15. Bài thực hành: thiết kế hợp đồng cho thanh toán

Giả sử `payment-service` trả về:

```json
{
  "paymentId": "2c1d3eb4-0fe9-4a24-915c-fc24575412a0",
  "state": "AUTHORIZED",
  "authorizedAt": "2026-12-12T17:03:15+07:00",
  "expiresAt": "2026-12-12T10:18:15Z",
  "merchantTimeZone": "Asia/Ho_Chi_Minh",
  "traceId": "8f88f38c8bf2469ea5e0e7f93a748cad"
}
```

Consumer dùng `paymentId` để gọi API xác nhận, dùng `state` để mở khóa bước tiếp theo và dùng `expiresAt` để chặn thanh toán quá hạn. Nó không đọc `traceId`, nhưng chuyển `merchantTimeZone` vào giao diện lịch sử giao dịch.

Hãy tự trả lời:

1. Nên chọn matcher gì cho `paymentId`? Có cần khóa phiên bản UUID v4 không?
2. `state` có nên chỉ dùng string type matcher không?
3. `authorizedAt` và `expiresAt` đang dùng hai offset khác nhau; chúng có hợp lệ và thứ tự thời gian ra sao?
4. Nếu provider thay `expiresAt` bằng số epoch milliseconds, matcher nào có thể phát hiện?
5. Consumer cần giữ `merchantTimeZone` theo zone ID hay chỉ cần một offset?
6. Có nên yêu cầu `traceId` theo một UUID v4 nếu consumer không dùng và API không hứa định dạng đó?
7. Bài test nào chứng minh `expiresAt > authorizedAt`?

**Gợi ý:** `paymentId` cần định dạng theo cam kết API và parse được ở client. `state` nên dùng giá trị `AUTHORIZED` nếu đó là nhánh nghiệp vụ cần bảo vệ. `authorizedAt` tương đương `2026-12-12T10:03:15Z`, nên `expiresAt` trong ví dụ muộn hơn 15 phút. `merchantTimeZone` là zone ID cần giữ nếu giao diện dùng thông tin vùng. Quan hệ thời gian nên được kiểm tra trên các `Instant` đã parse, lý tưởng bằng provider integration test. Không tự áp đặt quy ước UUID cho `traceId` nếu API không cam kết.

## 16. Checklist trước khi chốt hợp đồng

- [ ] Đã phân biệt trường động với trường có giá trị nghiệp vụ phải khớp chính xác.
- [ ] Đã xác định UUID được phép phiên bản nào, dạng canonical nào và consumer parse ra sao.
- [ ] Đã thống nhất `LocalDate`, `Instant`, `OffsetDateTime` hoặc `ZonedDateTime` tùy ý nghĩa.
- [ ] Đã quy định timezone: UTC, offset được phép hay Zone ID cụ thể.
- [ ] Đã làm rõ fractional seconds, epoch unit, precision và cách chuẩn hóa.
- [ ] Đã chọn matcher phản ánh đúng điều consumer sử dụng; tránh chỉ dùng string matcher cho mọi field.
- [ ] Đã kiểm tra timestamp parse được và không chỉ dựa vào regex khi cần ngữ nghĩa lịch hợp lệ.
- [ ] Đã xác định bất biến giữa các trường như TTL hoặc ID trong `Location`.
- [ ] Đã dùng giá trị mẫu ổn định cho mock/stub và cho phép provider sinh giá trị hợp lệ khác.
- [ ] Đã gọi client production trong consumer contract test.
- [ ] Đã kiểm tra provider thật với dữ liệu độc lập, tránh dựa vào đồng hồ hoặc múi giờ mặc định.
- [ ] Đã dùng `Clock` kiểm soát cho logic phụ thuộc hiện tại, không dùng sleep trong test.
- [ ] Đã gắn hợp đồng và kết quả verification với phiên bản phù hợp trong CI/CD.

Một hợp đồng tốt không cố đoán UUID hoặc timestamp tiếp theo của provider. Nó xác định **dạng dữ liệu, ngữ nghĩa thời gian và quan hệ nghiệp vụ mà consumer thật sự phụ thuộc**, rồi kiểm chứng những điều đó ở đúng tầng test. Nhờ vậy, Pact hoặc Spring Cloud Contract có thể chấp nhận sự biến động hợp lệ nhưng vẫn phát hiện những thay đổi có khả năng phá vỡ tích hợp.

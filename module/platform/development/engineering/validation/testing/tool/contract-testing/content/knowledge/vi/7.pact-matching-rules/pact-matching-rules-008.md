# Định dạng ngày giờ và dữ liệu có cấu trúc đặc biệt

Một HTTP response có thể hoàn toàn hợp lệ về JSON nhưng vẫn làm consumer Java/Spring gặp lỗi nghiêm trọng: `createdAt` đổi từ UTC sang giờ địa phương không có offset; `eventId` trước là UUID giờ thành một chuỗi tùy ý; số tiền `12.50` trở thành `12.5` hoặc `1250`; hay mảng `items` trước chứa object nay chứa chuỗi. Các thay đổi đó thường không được phát hiện khi contract chỉ kiểm tra “field là string/number/array”.

Trong **Pact matching rules**, cần diễn đạt chính xác phần nào của giá trị là cam kết ổn định, phần nào được phép thay đổi theo từng request hoặc từng lần chạy. Bài học tập trung vào dữ liệu ngày giờ, timezone, timestamp, UUID, URI, decimal, chuỗi được mã hóa, object lồng nhau và mảng. Các ví dụ đặt trong bối cảnh **Order Service (consumer)** gọi **Inventory Service (provider)** qua HTTP, viết Pact JVM với **JUnit Jupiter**; kết quả hợp đồng có thể được publish lên Pact Broker, xác minh ở provider và dùng trong CI/CD.

Điểm xuyên suốt: **matcher xác minh hình dạng hoặc quy tắc so khớp đã khai báo, không tự chứng minh toàn bộ ý nghĩa nghiệp vụ**. Regex chấp nhận một chuỗi giống ngày giờ chưa đủ chứng minh đó là thời điểm tồn tại, lớn hơn thời điểm tạo, nằm trong timezone mong muốn hay có TTL đúng.

## 1. Vì sao dữ liệu đặc biệt cần matcher riêng?

Xét response mô tả một reservation:

```json
{
  "reservationId": "res-701",
  "status": "RESERVED",
  "createdAt": "2026-12-12T10:15:30Z",
  "expiresAt": "2026-12-12T10:30:30Z",
  "eventId": "1d9e8a0a-9b7e-4ae2-8cdf-91e16d37671b",
  "receiptUrl": "https://files.example.test/receipts/res-701",
  "amount": "12.50",
  "currency": "USD",
  "items": [
    {"sku": "SKU-701", "quantity": 2}
  ],
  "source": {
    "system": "INVENTORY",
    "region": "ap-southeast-1"
  }
}
```

Các trường này đều có thể “đúng kiểu” theo JSON mà vẫn phá vỡ consumer:

| Trường | Matcher quá lỏng | Consumer thực sự cần biết |
|---|---|---|
| `createdAt` | Bất kỳ chuỗi nào | Ngày giờ có offset/UTC, parse được và biểu diễn thời điểm |
| `expiresAt` | Bất kỳ chuỗi nào | Parse được; hạn sau thời điểm tạo theo quy tắc đã công bố |
| `eventId` | Bất kỳ chuỗi nào | Đúng cú pháp định danh và có thể dùng để deduplicate |
| `receiptUrl` | Bất kỳ chuỗi nào | URI/HTTPS hợp lệ; phạm vi host theo thỏa thuận |
| `amount` | Bất kỳ chuỗi nào | Biểu diễn decimal chính xác theo đơn vị, scale và quy tắc làm tròn |
| `items` | Bất kỳ mảng nào | Mỗi phần tử là object có `sku`, `quantity` đúng kiểu; có thể cần số phần tử tối thiểu |
| `source` | Bất kỳ object nào | Có các field consumer cần và giá trị ổn định nếu được quy định |
| `status` | Bất kỳ chuỗi nào | Phải bằng `RESERVED` trong tình huống giữ hàng thành công |

Điều phải làm trước khi chọn DSL là phân loại cam kết:

1. **Giá trị cố định trong tình huống:** `status=RESERVED`, mã lỗi `INSUFFICIENT_STOCK`, đơn vị `currency=USD` khi state đã định.
2. **Kiểu và cấu trúc ổn định nhưng giá trị động:** ID reservation, trace ID, ngày tạo, URL chứa mã mới.
3. **Cú pháp hoặc định dạng bắt buộc:** RFC 3339 với offset, UUID, HTTPS URL, decimal theo biểu thức chính quy.
4. **Quan hệ giữa nhiều giá trị:** `expiresAt > createdAt`, tổng tiền bằng tổng các dòng hàng, event ID không trùng.
5. **Cam kết theo thời gian hoặc trạng thái:** idempotency, TTL sau khi ghi, xử lý sự kiện đúng một lần.

Pact matcher phù hợp nhất cho ba nhóm đầu. Hai nhóm cuối thường cần kiểm thử ứng dụng hoặc scenario/stateful test bổ sung.

## 2. Những khái niệm ngày giờ phải phân biệt

Trong Java, các loại dữ liệu `java.time` mang ngữ nghĩa khác nhau:

| Khái niệm | Ví dụ JSON | Kiểu Java thường phù hợp | Điều cần thống nhất |
|---|---|---|---|
| Ngày lịch (date-only) | `"2026-12-12"` | `LocalDate` | Ngày theo lịch nào; không bao hàm giờ/offset |
| Giờ địa phương (time-only) | `"14:30:00"` | `LocalTime` | Có kèm offset hoặc phụ thuộc vùng không |
| Date-time có offset | `"2026-12-12T17:15:30+07:00"` | `OffsetDateTime` | Offset hợp lệ và độ chính xác |
| Thời điểm tuyệt đối UTC | `"2026-12-12T10:15:30Z"` | `Instant` | Được chuẩn hóa UTC hay chấp nhận các offset tương đương |
| Date-time gắn zone ID | `"2026-12-12T17:15:30+07:00[Asia/Ho_Chi_Minh]"` | `ZonedDateTime` | Zone ID và quy tắc chuyển đổi |
| Duration | `"PT15M"` | `Duration` | Đơn vị, cú pháp, có chấp nhận 0/âm không |
| Epoch timestamp | `1797070530000` | `Instant.ofEpochMilli(...)` | **Đơn vị giây hay mili giây**, giá trị có thể rất lớn |
| Date-time không offset | `"2026-12-12T17:15:30"` | `LocalDateTime` | Không đủ tự xác định một thời điểm toàn cầu |

Không nên dùng `LocalDateTime` để diễn đạt một thời điểm tuyệt đối nếu API không cung cấp timezone hoặc offset ở nơi khác. Ví dụ `2026-12-12T17:15:30` có thể chỉ nhiều thời điểm khác nhau tùy múi giờ.

### 2.1. Một thời điểm có thể có nhiều cách biểu diễn

Hai giá trị:

```text
2026-12-12T10:15:30Z
2026-12-12T17:15:30+07:00
```

biểu diễn **cùng một instant**. Nếu hợp đồng chỉ yêu cầu một thời điểm hợp lệ có offset, bắt chuỗi phải kết thúc bằng `Z` sẽ quá chặt. Nếu API đã công bố **mọi thời điểm phải chuẩn hóa UTC với hậu tố `Z`**, matcher kết thúc bằng `Z` lại đúng cam kết.

Hai contract khác nhau:

- **“Offset được phép”**: consumer cần parse cả `Z` và `+07:00`.
- **“Chỉ UTC canonical”**: provider luôn trả `Z`; client và hệ thống cache có thể dựa vào biểu diễn thống nhất.

Không tự chọn một chính sách mà hai phía chưa thỏa thuận.

### 2.2. ISO 8601, RFC 3339 và formatter Java

“ISO 8601” là một họ quy ước rộng. Trong HTTP/JSON API, RFC 3339 thường là lựa chọn định dạng timestamp dễ công bố hơn vì mô tả một profile cụ thể với date, time và offset. Ví dụ `2026-12-12T10:15:30Z`.

Java hỗ trợ các formatter như `DateTimeFormatter.ISO_LOCAL_DATE`, `ISO_OFFSET_DATE_TIME` và `ISO_INSTANT`. Chúng có phạm vi chấp nhận cụ thể, không nhất thiết chính xác bằng một regex do đội API tự viết.

Đặc biệt, trong các pattern ngày giờ:

- `yyyy` biểu diễn năm theo lịch thông thường; `YYYY` là **week-based year**, có thể cho kết quả khác ở gần ranh giới năm.
- `MM` là tháng, `mm` là phút.
- `dd` là ngày trong tháng, `DD` là ngày thứ mấy trong năm.
- `HH` là giờ 0–23, `hh` là giờ 1–12 trong hệ 12 giờ.
- `S` biểu thị phân số giây trong `DateTimeFormatter`; số chữ số dùng phải thống nhất.
- `X`/`XXX` liên quan biểu diễn zone offset; cần dùng đúng ngữ nghĩa formatter.

Những nhầm lẫn này có thể không làm JSON sai kiểu, nhưng khiến hợp đồng ngày giờ bị vi phạm trong production.

## 3. Matching rules trong Pact: không chỉ có exact value

Pact DSL có thể mô tả field theo giá trị cụ thể, theo kiểu hoặc theo pattern. Với Pact JVM 4.x, một số helper thông dụng trong `PactDslJsonBody` là:

```java
new PactDslJsonBody()
    .stringValue("status", "RESERVED")
    .stringType("reservationId", "res-701")
    .integerType("quantity", 2)
    .stringMatcher(
        "eventId",
        "^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
            + "[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$",
        "1d9e8a0a-9b7e-4ae2-8cdf-91e16d37671b"
    );
```

Ý nghĩa:

- `stringValue` giữ yêu cầu giá trị cụ thể, phù hợp với `status` trong interaction này.
- `stringType` cho một giá trị mẫu trong mock response và mong provider trả chuỗi tương ứng theo matcher kiểu; không bắt provider dùng đúng `res-701`.
- `integerType` yêu cầu kiểu số nguyên cho field được mô tả.
- `stringMatcher` áp dụng regex cho chuỗi; đối số giá trị mẫu giúp consumer mock server tạo response có dữ liệu cụ thể để client deserialize.

**Giá trị mẫu và luật so khớp là hai thứ khác nhau.** Mock server trả một mẫu đủ để consumer test, còn provider verification dùng luật tương ứng để đánh giá response của provider thật. Đọc Pact JSON sinh ra để thấy luật matching được ghi nhận; không suy diễn từ tên field.

### 3.1. Regex nào cũng có giới hạn

Một regex như:

```text
^[0-9]{4}-[0-9]{2}-[0-9]{2}$
```

có thể match `2026-02-30` mặc dù đó không phải ngày lịch hợp lệ. Tương tự, regex UUID theo nhóm hex không tự xác nhận phiên bản/variant cụ thể hoặc ID thực sự tồn tại.

**Matcher theo cú pháp không thay thế parser hoặc kiểm tra nghiệp vụ.** Khi correctness đòi hỏi giá trị có thật, hãy kiểm tra thêm ở lớp ứng dụng/provider bằng parser phù hợp, hoặc dùng matcher định dạng có semantics tương ứng nếu phiên bản Pact và dialect hỗ trợ đúng yêu cầu.

### 3.2. Pact có matcher ngày giờ chuyên dụng không?

Các bản Pact JVM và Pact specification có hỗ trợ các kiểu matcher về ngày, giờ và timestamp. Tuy nhiên, **tên DSL overload, cú pháp format pattern và mức hỗ trợ có thể khác theo phiên bản**, nhất là giữa các dòng thư viện và công cụ verifier. Với một bài học cần minh họa chính xác, các ví dụ sau sử dụng `stringMatcher` với regex tường minh để tránh phụ thuộc vào một overload cụ thể.

Khi dự án dùng matcher date/time/datetime chuyên dụng, cần:

1. Chốt đúng version Pact JVM và specification do toolchain hỗ trợ.
2. Kiểm tra pattern mà matcher đó sử dụng; tránh nhầm Java `DateTimeFormatter` với cú pháp pattern trong công cụ khác.
3. Sinh Pact JSON và xác minh matching rules thực tế.
4. Đảm bảo provider verifier hiểu cùng loại matching rule, thay vì chỉ mock test phía consumer chạy được.

## 4. Chọn chính sách cho timestamp trước khi viết matcher

Giả sử Inventory API có cam kết:

> `createdAt` và `expiresAt` là chuỗi timestamp UTC, có ngày/giờ đến giây và hậu tố `Z`; không chứa phân số giây.

Theo thiết kế này, một regex dạng khung phù hợp là:

```text
^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$
```

Ví dụ khớp:

- `2026-12-12T10:15:30Z`
- `2027-01-01T00:00:00Z`

Ví dụ không khớp:

- `2026-12-12 10:15:30` — thiếu `T` và offset.
- `2026-12-12T17:15:30+07:00` — hợp lệ như một offset timestamp nhưng **không phù hợp chính sách chỉ `Z`**.
- `2026-12-12T10:15:30.123Z` — có milliseconds trong khi contract chỉ cho đến giây.
- `12/12/2026 10:15:30` — dùng định dạng văn bản khác.

Cần nhớ regex trên vẫn chấp nhận những giá trị như `2026-13-40T27:90:99Z` về mặt hình dạng. Test parse và luật nghiệp vụ nên bổ sung.

Nếu contract yêu cầu cho phép offset, có thể dùng một pattern có nhánh `Z` hoặc `±HH:MM`, ví dụ:

```text
^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(Z|[+-][0-9]{2}:[0-9]{2})$
```

Pattern này minh họa **cú pháp**, không bảo đảm ngày, giờ hoặc offset nằm trong miền hợp lệ. Với offset timestamp, consumer nên parse bằng `OffsetDateTime.parse(...)` và kiểm tra nhu cầu cụ thể. Nếu có fractional seconds, cần công bố cho phép bao nhiêu chữ số (hoặc có linh hoạt hay không) rồi điều chỉnh pattern và test.

## 5. Pact JVM: xây dựng response có timestamp và UUID

Một interaction cho `GET /api/reservations/res-701` dùng Pact JVM với JUnit Jupiter. Ví dụ có import khi cần và đặt các field quan trọng trong response body:

```java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.core.model.RequestResponsePact;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
class ReservationMetadataPactTest {

    private static final String UTC_SECONDS =
        "^[0-9]{4}-[0-9]{2}-[0-9]{2}T"
            + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z$";

    private static final String UUID_PATTERN =
        "^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
            + "[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$";

    @Pact(consumer = "OrderService", provider = "InventoryService")
    RequestResponsePact readReservation(PactDslWithProvider builder) {
        PactDslJsonBody json = new PactDslJsonBody()
            .stringType("reservationId", "res-701")
            .stringValue("status", "RESERVED")
            .stringMatcher(
                "createdAt", UTC_SECONDS, "2026-12-12T10:15:30Z")
            .stringMatcher(
                "expiresAt", UTC_SECONDS, "2026-12-12T10:30:30Z")
            .stringMatcher(
                "eventId",
                UUID_PATTERN,
                "1d9e8a0a-9b7e-4ae2-8cdf-91e16d37671b");

        return builder
            .given("reservation res-701 exists and is RESERVED")
            .uponReceiving("a request for reservation metadata")
            .path("/api/reservations/res-701")
            .method("GET")
            .headers(Map.of("Accept", "application/json"))
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(json)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "readReservation")
    void consumerCanParseReservationMetadata(MockServer mockServer) {
        ReservationClient client =
            new ReservationClient(mockServer.getUrl());

        ReservationDto response = client.get("res-701");

        assertEquals("RESERVED", response.status());
        assertNotNull(response.eventId());
        assertTrue(response.expiresAt().isAfter(response.createdAt()));
    }
}
```

Trong ví dụ:

- `ReservationClient` là HTTP adapter thật của consumer; dự án phải cung cấp nó, trỏ base URL vào `mockServer.getUrl()`.
- `ReservationDto` có thể dùng `Instant` cho `createdAt`/`expiresAt` và `UUID` cho `eventId`; Jackson cần được cấu hình để deserialize các kiểu Java time nếu dự án yêu cầu.
- `given(...)` là **provider state** dùng ở bước provider verification; Pact mock server không tự thiết lập dữ liệu database.
- `stringMatcher` xác minh hình dạng timestamp/UUID trong interaction theo luật định nghĩa, còn JUnit assertion kiểm tra cách consumer parse và dùng các giá trị mẫu.

**Điểm giới hạn quan trọng:** assertion `expiresAt().isAfter(createdAt())` trong consumer mock test chỉ chứng minh **adapter có thể xử lý mẫu đã chọn**. Nó **không chứng minh** mọi response động của provider thật có `expiresAt > createdAt`. Muốn chứng minh bất biến đó, cần test gọi provider thật và so hai giá trị dưới state xác định.

### 5.1. Không test một HTTP client khác với production

Một adapter đơn giản dùng Spring `RestClient`:

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;
import java.time.Instant;
import java.util.UUID;

record ReservationDto(
    String reservationId,
    String status,
    Instant createdAt,
    Instant expiresAt,
    UUID eventId
) {}

final class ReservationClient {

    private final RestClient http;

    ReservationClient(String baseUrl) {
        this.http = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    ReservationDto get(String reservationId) {
        return http.get()
            .uri("/api/reservations/{id}", reservationId)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(ReservationDto.class);
    }
}
```

Với `Instant`/`UUID`, cần xác nhận Jackson và các module hỗ trợ Java time đã được cấu hình trong môi trường test giống production. Pact trả mẫu hợp lệ không đảm bảo một mapper tự tạo riêng của test có cấu hình giống mapper đang chạy thật. Nếu test dùng `new RestClient.Builder` khác với cấu hình Spring đã triển khai, hãy inject hoặc tái sử dụng phần cấu hình serializer/HTTP client phù hợp.

## 6. Phân số giây, độ chính xác và cách làm tròn

Ngày giờ có thể xuất hiện với các độ chính xác khác nhau:

```text
2026-12-12T10:15:30Z
2026-12-12T10:15:30.1Z
2026-12-12T10:15:30.123Z
2026-12-12T10:15:30.123456Z
```

Các giá trị trên đều có thể đại diện timestamp có phân số giây, nhưng một consumer dùng formatter cứng đúng ba chữ số milliseconds có thể thất bại với sáu chữ số microseconds. Ngược lại, một API đã cam kết **đúng millisecond precision** thì chuyển về giây hoặc microseconds có thể là thay đổi hợp đồng.

Hãy thỏa thuận:

- Có bắt buộc dấu phân cách `T` và hậu tố `Z` không?
- Có hỗ trợ các offset hay chỉ UTC canonical?
- Phân số giây có được phép không? Nếu có thì từ bao nhiêu đến bao nhiêu chữ số?
- Provider làm tròn hay cắt bỏ phần thập phân?
- Consumer so sánh **instant** hay cần giữ nguyên offset/biểu diễn chuỗi?
- Định dạng được version hóa thế nào khi thay đổi?

Một regex cho phép **không có hoặc có 1–9 chữ số phân số giây**, vẫn với hậu tố `Z`, có thể viết:

```text
^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,9})?Z$
```

Nếu đưa vào Java string literal, dấu chấm cần escape bằng `\\.`; ví dụ:

```java
String utcWithFraction =
    "^[0-9]{4}-[0-9]{2}-[0-9]{2}T"
        + "[0-9]{2}:[0-9]{2}:[0-9]{2}"
        + "(\\.[0-9]{1,9})?Z$";
```

Cần xác nhận công cụ regex đang dùng hiểu cùng các escape/matching rules. Regex này vẫn không kiểm tra lịch thực và không đo độ chính xác của timestamp provider so với dữ liệu hệ thống.

## 7. Timezone, DST và sai lệch do đồng hồ hệ thống

Timezone không chỉ là vấn đề định dạng. Nếu API trả local date-time mà không kèm offset, một thời điểm khi chuyển giờ mùa hè (DST) có thể **không tồn tại** hoặc xảy ra **hai lần** tại một số vùng.

Ví dụ tại một vùng áp dụng DST, `2026-11-01T01:30:00` có thể mang hai ý nghĩa khác nhau tùy offset. `2026-11-01T01:30:00-04:00` và `2026-11-01T01:30:00-05:00` là hai instant khác nhau dù cùng local time.

Các rủi ro thường gặp:

1. Provider serialize `LocalDateTime` nhưng consumer hiểu là UTC.
2. Client ở server chạy timezone khác local machine nên diễn giải sai.
3. Dùng `ZoneId.systemDefault()` trong test làm kết quả phụ thuộc CI runner.
4. Công cụ format dùng `YYYY` thay vì `yyyy`, khiến vài ngày cuối năm xuất hiện năm bất ngờ.
5. So sánh timestamp bằng string theo dạng địa phương thay vì chuyển về `Instant`.
6. Hai service có clock skew, khiến các assertion “thời gian tạo phải bằng hiện tại” thất bại.

Với một API dựa trên thời điểm tuyệt đối, cách đơn giản và ổn định là công bố UTC `Z` hoặc bắt buộc offset đầy đủ, sau đó parse bằng `Instant`/`OffsetDateTime`. Khi API thật sự cần **ngày giờ lịch tại vùng**, nên công bố vùng `ZoneId` hoặc quy tắc xử lý DST.

### 7.1. Cô lập đồng hồ ở provider

Provider verification cần chuẩn bị state, nhưng không nên buộc consumer test đòi timestamp của đúng thời điểm thực hiện test. Với Spring, có thể inject `Clock`:

```java
@Service
class ReservationClockService {

    private final Clock clock;

    ReservationClockService(Clock clock) {
        this.clock = clock;
    }

    Instant now() {
        return Instant.now(clock);
    }
}
```

Với integration test có thể cấp clock cố định:

```java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-12T10:15:30Z"),
    ZoneOffset.UTC
);
```

Đoạn mã trên minh họa fixture thời gian; dự án cần cấu hình bean/constructor injection để service thực dùng `fixedClock` trong test. Khi áp dụng, một reservation có TTL 15 phút sẽ có `createdAt=2026-12-12T10:15:30Z` và `expiresAt=2026-12-12T10:30:30Z` theo chính sách đã thống nhất.

Không dùng `Thread.sleep(...)` để “chờ tới khi hết hạn” nếu có thể kiểm soát clock và trạng thái. Test dựa vào thời gian thật vừa chậm vừa có thể flaky.

## 8. Kiểm tra tính hợp lệ và quan hệ giữa timestamp

Pact regex có thể xác minh timestamp có **hình dạng**, nhưng những quy tắc này không tự động được chứng minh:

- `createdAt` là ngày giờ tồn tại, parse được.
- `expiresAt` lớn hơn `createdAt`.
- TTL bằng 15 phút với một loại reservation cụ thể.
- Thời điểm sự kiện không trước thời điểm transaction được commit, nếu đó là cam kết.
- Timestamp không lệch quá ngưỡng cho phép theo chính sách API.

Ở provider integration test, có thể kiểm tra kết quả thật bằng Java time:

```java
@Test
void reservationHasExpectedTtl() throws Exception {
    // Fixture bảo đảm reservation res-701 tồn tại và Clock cố định.
    MvcResult mvcResult = mvc.perform(
            get("/api/reservations/res-701")
                .accept(MediaType.APPLICATION_JSON))
        .andExpect(status().isOk())
        .andReturn();

    JsonNode json = objectMapper.readTree(
        mvcResult.getResponse().getContentAsString());

    Instant createdAt = Instant.parse(
        json.path("createdAt").asText());
    Instant expiresAt = Instant.parse(
        json.path("expiresAt").asText());

    assertTrue(expiresAt.isAfter(createdAt));
    assertEquals(Duration.ofMinutes(15),
        Duration.between(createdAt, expiresAt));
}
```

Ví dụ giả định đã có `MockMvc mvc` và `ObjectMapper objectMapper` được inject, cùng fixture và `Clock` được kiểm soát. Nếu business cho phép TTL biến thiên theo SKU/loại đơn hàng, test phải dùng chính quy tắc đã công bố thay vì đóng băng 15 phút cho mọi tình huống.

Bài test này khác Pact consumer test: nó gọi ứng dụng provider thật và đánh giá **quan hệ giữa hai trường trong cùng response**. Pact verifier vẫn cần chạy riêng để bảo đảm response provider khớp các matching rules mà consumer yêu cầu.

## 9. UUID và những kiểu định danh có quy tắc

Một `eventId` kiểu UUID thường có dạng:

```text
1d9e8a0a-9b7e-4ae2-8cdf-91e16d37671b
```

Trong Pact JVM có thể dùng `stringMatcher` với regex nhóm hex:

```java
String uuidPattern =
    "^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
        + "[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$";

PactDslJsonBody json = new PactDslJsonBody()
    .stringMatcher(
        "eventId",
        uuidPattern,
        "1d9e8a0a-9b7e-4ae2-8cdf-91e16d37671b"
    );
```

Regex này chỉ xác minh **hình dạng** UUID chuẩn 8-4-4-4-12. Nó không xác minh variant/version có ý nghĩa với hệ thống và không chứng minh tính duy nhất theo thời gian. Nếu nghiệp vụ cần event ID không trùng, hãy kiểm tra database/idempotency store hoặc luồng xử lý nhiều message.

Ở consumer Java:

```java
UUID id = UUID.fromString(response.eventId());
```

Đây là phép parse hữu ích, nhưng đừng giả định `UUID.fromString` thay thế mọi chính sách định dạng chặt của API: cần kiểm tra thêm biểu diễn canonical hoặc yêu cầu version nếu chúng thuộc hợp đồng.

Không nên dùng một UUID cụ thể làm expectation cho **mọi** response provider nếu ID được sinh theo từng lần tạo. Giá trị mẫu dùng cho Pact mock không phải “ID mà provider phải phát hành”.

### 9.1. Các ID không phải UUID

`reservationId` có thể là `res-701`, ULID, Snowflake ID hoặc chuỗi opaque. Nếu API không công bố định dạng, consumer chỉ nên coi đó là **opaque identifier** và tránh tự parse thành UUID. Một matcher UUID sai có thể chặn provider vì lý do không thuộc hợp đồng.

Nếu consumer cần phân biệt prefix theo resource, ví dụ `^res-[0-9]+$`, hãy thỏa thuận chính sách này trước khi khóa vào Pact. Đổi từ `res-701` sang `reservation-701` có thể là breaking change nếu client thực sự dựa vào prefix, nhưng không nhất thiết là breaking change nếu client chỉ lưu và gửi lại opaque ID.

## 10. URI, URL và dữ liệu truy cập tài nguyên

Một response có thể chứa:

```json
{
  "receiptUrl": "https://files.example.test/receipts/res-701"
}
```

Có ba tầng cam kết cần tách biệt:

1. **Cú pháp:** string parse được thành `URI`, chứa scheme/authority/path phù hợp.
2. **Chính sách giao tiếp:** API chỉ dùng `https` hay cho phép relative URI; host/path có được ràng buộc không?
3. **Hành vi tài nguyên:** URL có thể truy cập không, có cần token, hết hạn sau bao lâu, có trả đúng content type không?

Một regex Pact phù hợp nếu host cố định là cam kết:

```java
new PactDslJsonBody()
    .stringMatcher(
        "receiptUrl",
        "^https://files[.]example[.]test/receipts/[A-Za-z0-9_-]+$",
        "https://files.example.test/receipts/res-701"
    );
```

Nhưng nếu provider sử dụng host theo vùng, CDN hoặc URL có query ký tên, pattern cố định vào một host có thể quá chặt. Khi đó có thể chỉ kiểm tra scheme/định dạng ở Pact, còn quy tắc host, chữ ký, thời hạn và khả năng truy cập kiểm tra ở lớp integration/security phù hợp.

Trong Java, `URI.create(...)` giúp parse cú pháp. Không nên tin một URL hợp lệ về cú pháp là an toàn để server gọi tùy ý; các vấn đề như SSRF, redirect, allowlist host và quyền truy cập cần được kiểm soát ngoài Pact matcher.

## 11. Số thập phân, tiền tệ và giá trị cần giữ độ chính xác

JSON có một loại `number`, không phân biệt rõ `BigDecimal` hay `double` trong biểu diễn dữ liệu. Java lại có nhiều kiểu số với đặc tính khác nhau. Với tiền, `double` có thể gây sai lệch khi tính toán do biểu diễn nhị phân; nhiều API chọn:

- **Số nguyên đơn vị nhỏ nhất:** `amountMinor: 1250` với `currency: "USD"`, mang nghĩa 12,50 USD theo quy ước tiền tệ.
- **Chuỗi decimal:** `amount: "12.50"` với quy tắc scale/precision rõ ràng.
- **JSON number:** `amount: 12.50` nhưng phải kiểm soát mapper/precision và ngữ nghĩa biểu diễn.

Nếu dùng chuỗi decimal với hai chữ số thập phân theo hợp đồng, có thể khai báo:

```java
new PactDslJsonBody()
    .stringMatcher(
        "amount",
        "^[0-9]+[.][0-9]{2}$",
        "12.50"
    )
    .stringValue("currency", "USD");
```

Pattern này cho phép các chuỗi không âm có đúng hai chữ số sau dấu chấm. Nó **không** kiểm tra số tiền tối đa, logic thuế, rounding mode hay mối quan hệ tổng tiền. Trong Java, dùng `new BigDecimal("12.50")` để tránh mất thông tin decimal vì chuyển qua `double` nếu chính sách cần scale chính xác.

Với số âm hoặc currency có đơn vị nhỏ nhất khác, pattern phải phản ánh hợp đồng thật; không dùng `[0-9]{2}` một cách máy móc cho mọi đồng tiền. Nếu consumer chỉ cần đọc JSON number và không phụ thuộc cách viết số, matcher kiểu số có thể phù hợp hơn việc bắt raw JSON text phải có đúng hai chữ số.

## 12. Dữ liệu được mã hóa: Base64, hash và chuỗi đặc biệt

Một field như `signature`, `payloadBase64`, `sha256` hoặc `tokenId` có thể đều là string nhưng không được hoán đổi matcher:

| Field | Cam kết cú pháp thường gặp | Phép kiểm tra cần bổ sung |
|---|---|---|
| `payloadBase64` | Base64 theo alphabet/variant đã quy định | Decode được, đúng kích thước, đúng nội dung nếu thuộc hợp đồng |
| `sha256` dạng hex | 64 ký tự hex | Hash có đúng với payload gốc không |
| `signature` | Dạng Base64/hex/structured signature | Xác minh chữ ký bằng khóa/cơ chế tin cậy |
| `duration` | Chuỗi dạng `PT15M` | Parse `Duration` và đối chiếu quy tắc TTL |
| `locale` | Tag ngôn ngữ như `vi-VN` | Có nằm trong tập hỗ trợ và fallback đúng không |
| `version` | Chuỗi theo semantic versioning nếu hệ thống dùng | Tương thích version, prerelease và so sánh đúng quy tắc |

Ví dụ matcher cho hash SHA-256 dạng hex:

```java
new PactDslJsonBody()
    .stringMatcher(
        "sha256",
        "^[0-9a-fA-F]{64}$",
        "0123456789abcdef0123456789abcdef"
            + "0123456789abcdef0123456789abcdef"
    );
```

Matcher chỉ chứng minh field trông giống một hash được mã hóa hex; **không** xác minh giá trị hash khớp nội dung. Với Base64, regex đúng alphabet cũng chưa đủ để chứng minh padding hoặc nội dung decode hợp lệ. Nếu consumer dựa vào nội dung đã decode, hãy thêm unit/integration test cho bộ giải mã và định dạng nội dung bên trong.

Không bao giờ dùng Pact artifact để chứa API key, token thực hoặc chữ ký bí mật sinh từ production. Dùng dữ liệu giả an toàn đủ để chứng minh cấu trúc.

## 13. Object lồng nhau và mảng: kiểm tra toàn bộ hình dạng cần thiết

Dữ liệu đặc biệt thường nằm trong object và array, không chỉ một field phẳng. Ví dụ:

```json
{
  "source": {
    "system": "INVENTORY",
    "region": "ap-southeast-1"
  },
  "items": [
    {"sku": "SKU-701", "quantity": 2}
  ]
}
```

Pact JVM DSL hỗ trợ xây dựng cấu trúc object/array và dùng matcher bên trong. Ví dụ minh họa:

```java
PactDslJsonBody json = new PactDslJsonBody()
    .object("source")
        .stringValue("system", "INVENTORY")
        .stringType("region", "ap-southeast-1")
    .closeObject()
    .minArrayLike("items", 1)
        .stringType("sku", "SKU-701")
        .integerType("quantity", 2)
    .closeObject()
    .closeArray();
```

Mục đích của `minArrayLike("items", 1)` là mô tả một mảng có số phần tử tối thiểu theo luật matcher, với phần tử mẫu là object có `sku` và `quantity`. Chi tiết builder và số phần tử mẫu có thể phụ thuộc overload/phiên bản Pact DSL; khi áp dụng cần xem matching rules được sinh trong Pact JSON.

Đừng xem một matcher kiểu mảng là bảo đảm tất cả quy tắc nghiệp vụ của collection:

- Consumer có cần **đúng một** item hay chỉ cần ít nhất một item?
- Thứ tự phần tử có ý nghĩa không?
- `sku` có được trùng trong cùng reservation không?
- Tổng `quantity` có bằng số lượng giữ hàng không?
- Provider có thể thêm field tùy chọn vào từng phần tử không?
- Mảng rỗng có hợp lệ cho trạng thái cụ thể không?

Những câu hỏi này quyết định có nên dùng matcher linh hoạt, exact array hay test provider stateful. Nếu consumer phụ thuộc số phần tử chính xác, chỉ matcher “at least one” có thể quá lỏng.

### 13.1. Map có khóa động và discriminated union

Một số API trả map với key không cố định:

```json
{
  "attributes": {
    "warehouse:HCM": "available",
    "warehouse:HAN": "reserved"
  }
}
```

Nếu consumer coi key là động, không nên viết contract bắt buộc đúng hai warehouse ID cụ thể trừ khi chúng thực sự là cam kết. Tuy nhiên, matcher “bất kỳ object nào” lại bỏ qua việc value phải là string trạng thái. Cần xem khả năng matcher mỗi key/value của Pact version đang dùng hoặc thiết kế response thành mảng object với schema rõ ràng hơn nếu API thuộc quyền kiểm soát nhóm.

Với payload nhiều dạng, dùng một trường phân biệt như `kind`:

```json
{"kind":"CARD","card":{"last4":"1234"}}
```

và

```json
{"kind":"BANK_TRANSFER","bankTransfer":{"reference":"TR-701"}}
```

Pact interaction riêng cho từng `kind` giúp consumer xác minh những nhánh họ thật sự hỗ trợ. Đừng match `kind` bằng “bất kỳ chuỗi nào” nếu logic phân nhánh dựa vào giá trị của nó. JSON Schema/OpenAPI có thể bổ sung `oneOf`/discriminator để công bố các biến thể payload; Pact test xác minh những tương tác đã mô tả.

## 14. Vắng mặt, null, rỗng và giá trị mặc định

Trong JSON, các tình huống sau có ngữ nghĩa khác nhau:

```json
{}
```

```json
{"completedAt": null}
```

```json
{"completedAt": ""}
```

```json
{"completedAt": "2026-12-12T10:15:30Z"}
```

Nếu reservation chưa hoàn tất, API có thể quy định `completedAt` **không xuất hiện**, hoặc xuất hiện với giá trị `null`. Matcher string thông thường yêu cầu field có giá trị string nên sẽ không phù hợp với một trong hai trạng thái đầu.

Cần công bố và kiểm tra:

- Field bắt buộc có mặt trong mọi response hay chỉ theo trạng thái?
- `null` có nghĩa “chưa hoàn tất”, “không biết” hay “không áp dụng”?
- Chuỗi rỗng có được chấp nhận không?
- Nếu field vắng mặt, Jackson record/DTO của consumer xử lý ra sao?
- Nếu thêm field `completedAt` vào response, consumer cũ có bỏ qua thuộc tính không biết không?

Với trạng thái thay đổi, có thể viết các Pact interaction riêng: `RESERVED` chưa có `completedAt`, `CONFIRMED` có timestamp hợp lệ. Nhưng quan hệ chuyển trạng thái nhiều bước vẫn cần provider integration test.

## 15. Matching rule, generator và provider state khác nhau thế nào?

Ba cơ chế này dễ bị nhầm lẫn:

| Cơ chế | Tác dụng chính | Không chứng minh điều gì? |
|---|---|---|
| **Matcher** | Cho biết actual value nào được coi là khớp expectation | Không tự tạo đúng trạng thái nghiệp vụ |
| **Giá trị mẫu / generator** | Cung cấp hoặc sinh giá trị cho mock/request/response tùy khả năng spec và tool | Không chứng minh provider thật có ngữ nghĩa phù hợp |
| **Provider state** | Chuẩn bị tiền điều kiện cho verification, ví dụ reservation tồn tại | Không tự thay thế test kiểm tra hậu điều kiện |

Trong ví dụ:

- `stringMatcher("createdAt", ..., "2026-12-12T10:15:30Z")` cung cấp một **giá trị mẫu** để mock response có thể trả và một **matcher** để verifier đối chiếu actual response.
- `given("reservation res-701 exists")` đặt tên **state** mà provider verification cần chuẩn bị.
- Một cơ chế generator (nếu sử dụng và được version Pact hỗ trợ) có thể thay dữ liệu trong interaction ở thời điểm phù hợp; nhưng phải kiểm tra artifact sinh ra và kết quả verification thay vì giả định dữ liệu được generate giống nhau ở mọi toolchain.

Không nên dùng runtime `Instant.now()` làm example value trong Pact rồi bắt nó đúng với giờ provider: thời điểm sinh contract và thời điểm verification có thể cách nhau nhiều giờ hoặc nhiều ngày. Chọn mẫu ổn định, dùng matcher cho thuộc tính có thể biến đổi, và dùng provider state/Clock để kiểm tra nghiệp vụ.

## 16. Provider verification và dữ liệu test có thời gian

Consumer Pact test chỉ chạy với mock server của Pact. Sau khi publish Pact lên Broker, provider dùng provider verification để gọi ứng dụng thật và so response theo matcher.

Ví dụ state cho Inventory Service:

```java
@State("reservation res-701 exists and is RESERVED")
void reservationExists() {
    inventoryTestFixture.replaceReservation(
        "res-701",
        "RESERVED",
        Instant.parse("2026-12-12T10:15:30Z"),
        Instant.parse("2026-12-12T10:30:30Z")
    );
}
```

`inventoryTestFixture` là tiện ích test dự án phải tự cung cấp; không phải API có sẵn của Pact. Khi chạy verifier, cần bảo đảm:

1. Test database có reservation `res-701` với dữ liệu tương ứng.
2. Test có thể chạy lại nhiều lần mà không bị ảnh hưởng bởi dữ liệu cũ.
3. State không phụ thuộc thứ tự các interaction.
4. Timestamp không thay đổi không kiểm soát do đồng hồ hệ thống.
5. Không cần truy cập hệ thống production.
6. Nếu test chạy song song, fixture không sử dụng cùng resource mutable mà thiếu cô lập.
7. Response được tạo bởi controller/service thật, không chỉ bởi mock ở tầng provider.

Nếu matcher timestamp chỉ kiểm tra định dạng mà provider trả thời hạn trước thời điểm tạo, provider verification có thể vẫn xanh. Đây không phải lỗi của Pact: hợp đồng chưa có kiểm tra quan hệ đó. Hãy thêm test stateful kiểm tra TTL hoặc quy tắc chuyển trạng thái.

## 17. Những thay đổi có thể phá vỡ consumer dù kiểu JSON không đổi

Một số thay đổi nhìn nhỏ nhưng ảnh hưởng đến client:

| Thay đổi provider | Vì sao có thể phá vỡ? | Phép kiểm tra nên có |
|---|---|---|
| UTC `Z` chuyển sang local date-time không offset | Consumer không xác định được instant | Pact matcher timestamp và test parse |
| Chuỗi timestamp chuyển sang epoch milliseconds | DTO `Instant` qua chuỗi có thể deserialize sai | Contract với kiểu/định dạng cụ thể |
| Fractional seconds 3 chữ số thành 9 chữ số | Parser/formatter cứng có thể lỗi | Matcher và test parser cho precision hợp lệ |
| `eventId` đổi từ UUID sang opaque string | Client parse bằng `UUID` thất bại | Matcher UUID khi UUID là cam kết |
| `amount` từ `"12.50"` thành `12.5` | Đổi string sang number và quy tắc scale | Pact matcher, JSON Schema và test tiền |
| `receiptUrl` chuyển thành relative URI | Client đang kỳ vọng HTTPS absolute URL | Matcher/parse URI phù hợp |
| `items` từ array object sang map | Cấu trúc DTO thay đổi | Pact DSL nested/array matcher |
| `completedAt` từ absent thành null | Consumer xử lý null khác field vắng mặt | Pact interactions theo trạng thái |
| Đổi thứ tự `items` có ý nghĩa nghiệp vụ | Consumer chọn sai phần tử nếu dựa thứ tự | Test quy tắc sort/ordering |
| `expiresAt` vẫn đúng timestamp nhưng TTL từ 15 phút thành 5 phút | Hỏng quy trình thời gian mà schema không đổi | Provider stateful test và review ngữ nghĩa |

Không nên kết luận “non-breaking” chỉ vì field vẫn là string. Khi thay đổi định dạng, hãy kiểm tra parser thật của consumer và luật nghiệp vụ đã công bố.

## 18. Dùng JSON Schema/OpenAPI và Spring Cloud Contract bổ sung cho Pact

Pact thể hiện các tương tác consumer sử dụng. Nếu cần mô tả rộng hơn về trường dữ liệu, OpenAPI 3.1/JSON Schema có thể khai báo:

```yaml
type: object
required: [reservationId, createdAt, expiresAt]
properties:
  reservationId:
    type: string
  createdAt:
    type: string
    format: date-time
  expiresAt:
    type: string
    format: date-time
  eventId:
    type: string
    format: uuid
  amount:
    type: string
    pattern: '^[0-9]+[.][0-9]{2}$'
```

`format: date-time` và `format: uuid` giúp người đọc và một số validator hiểu ý định, nhưng phải kiểm tra validator có đang thực thi `format` như assertion hay chỉ annotation. JSON Schema không tự chứng minh `expiresAt > createdAt` hoặc TTL. Cũng không nên đưa nguyên mọi từ khóa JSON Schema 2020-12 vào OpenAPI 3.0 rồi mặc định tool hiểu giống OpenAPI 3.1.

Nếu nhóm dùng Spring Cloud Contract (SCC), contract Groovy có thể mô tả request và response có field động, với matcher phù hợp:

```groovy
Contract.make {
    description "Read reservation metadata"

    request {
        method GET()
        url "/api/reservations/res-701"
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: "res-701",
            status: "RESERVED",
            createdAt: "2026-12-12T10:15:30Z"
        )
    }
}
```

Ví dụ SCC trên dùng literal response để minh họa skeleton, **chưa** có matcher động cho `createdAt`. Trong hệ thống thật, phải cấu hình matcher SCC theo DSL/version được chọn nếu thời điểm có thể thay đổi. Không tự đánh đồng matching syntax Pact với SCC: hai hệ thống dùng DSL và cơ chế sinh test/stub riêng. SCC Verifier giúp kiểm tra provider thật với generated test, còn Stub Runner phục vụ consumer test từ stub artifact.

## 19. CI/CD: giữ matcher nhất quán giữa các phiên bản

Một pipeline Pact thường diễn ra theo luồng:

```mermaid
flowchart TD
    A[Consumer viết matcher và dữ liệu mẫu] --> B[JUnit Jupiter Pact consumer test]
    B --> C[Pact JSON có matching rules]
    C --> D[Publish lên Pact Broker theo consumer version]
    D --> E[Provider thiết lập state và chạy verification]
    E --> F[Publish kết quả theo provider version]
    F --> G[Kiểm tra can-i-deploy theo môi trường đích]
    G --> H[Deploy và theo dõi dữ liệu thực tế]
```

Cách kiểm tra độ tin cậy của hợp đồng dữ liệu đặc biệt:

- **Tại consumer:** test dùng HTTP client và serializer/deserializer thật; không chỉ tạo Pact DSL rồi bỏ qua response.
- **Tại artifact:** xác nhận `Pact JSON` có matching rules đúng như thiết kế, đặc biệt regex, kiểu dữ liệu, array và field bắt buộc.
- **Tại provider:** state phải xác định và cô lập; response do controller/service thật tạo, không bị thay bằng mock trả sẵn body.
- **Tại lớp nghiệp vụ:** kiểm tra timestamp parse hợp lệ, TTL, deduplication, monetary invariants và các quan hệ nhiều field bằng integration/scenario test.
- **Trước deploy:** dùng bằng chứng verification theo phiên bản; `can-i-deploy` chỉ đánh giá những interaction đã được publish/verify, không tự chứng minh cam kết chưa được mô tả.
- **Sau deploy:** theo dõi lỗi parse timestamp, mất timezone, sai UUID, dữ liệu tiền và event processing, đồng thời không log token, chữ ký hay PII.

Nếu nâng cấp Pact JVM, Pact specification hoặc provider verifier, cần xác nhận matcher date/time/regex được hỗ trợ nhất quán. Đừng chỉ chạy consumer mock test rồi tin rằng một matcher mới chắc chắn sẽ hoạt động ở bước provider verification.

## 20. Sai lầm thường gặp khi dùng matcher cho dữ liệu đặc biệt

**Dùng `stringType` cho mọi timestamp.** Matcher chấp nhận những chuỗi không có timezone hoặc sai hoàn toàn. Nên chọn chính sách định dạng và test parse phù hợp.

**Dùng regex để “chứng minh ngày hợp lệ”.** Regex định dạng không loại trừ hết ngày 30/2 hoặc tháng 13. Dùng parser Java time và test ngữ nghĩa.

**Bắt giá trị thời gian cố định từ môi trường thực.** Khi provider trả `Instant.now()`, exact expectation khiến test thất bại theo thời gian. Dùng mẫu và matcher; nếu cần độ chính xác, cố định `Clock` ở test provider.

**Nhầm offset với timezone.** `+07:00` là một offset, không đồng nghĩa với toàn bộ quy tắc của `Asia/Ho_Chi_Minh` hay zone khác trong mọi thời điểm.

**Nhầm timestamp dạng số với chuỗi date-time.** Một field `173...` có thể biểu diễn giây hoặc mili giây; cùng JSON number nhưng khác một nghìn lần về thời điểm nếu đổi đơn vị.

**Bắt mọi UUID phải giống sample.** ID sinh động cần matcher định dạng nếu UUID là cam kết, không cần đúng literal qua mọi response.

**Ràng buộc host của URL khi chỉ cần một URI hợp lệ.** CDN hoặc host theo vùng có thể thay đổi hợp lệ. Nhưng nếu client phụ thuộc host/scheme, cần bảo vệ cam kết đó.

**Kiểm tra decimal bằng kiểu floating point mà bỏ qua đơn vị.** Giá trị `12.50` có thể là tiền USD, cents hoặc số đo khác. Cần tài liệu đơn vị và test chính sách làm tròn.

**Chấp nhận mọi object/array.** Matcher quá lỏng bỏ lọt đổi tên field, sai kiểu phần tử và thay đổi shape của collection.

**Tự giả định matcher chứng minh idempotency hoặc side effect.** Pact response matcher không tự chứng minh ID là duy nhất, thời hạn đúng hay stock được trừ chính xác. Dùng stateful tests thích hợp.

## 21. Checklist thiết kế và kiểm thử

- [ ] Đã xác định field nào cần exact value, type, regex hoặc matcher cấu trúc.
- [ ] Timestamp có chính sách rõ về date-only/instant/offset/zone, fractional seconds và đơn vị epoch.
- [ ] Matcher timestamp phản ánh đúng những biểu diễn consumer thật sự chấp nhận.
- [ ] Parser Java time của consumer được kiểm tra trên những mẫu định dạng hỗ trợ.
- [ ] Trường động như UUID/URI không bị cố định vào ID/host runtime ngoài hợp đồng.
- [ ] Quy tắc UUID/URI/hash/Base64 được xác minh ở mức cú pháp; semantics bổ sung được test riêng.
- [ ] Đã làm rõ decimal là JSON number, chuỗi decimal hay integer minor units và cách làm tròn.
- [ ] Nested object/array có matcher cho phần tử và số lượng/phần tử cần thiết.
- [ ] Null, absent và empty được xác định theo từng trạng thái.
- [ ] Contract không chứa timestamp từ hệ thống thật, token, chữ ký hoặc dữ liệu cá nhân nhạy cảm.
- [ ] Pact consumer test chạy qua HTTP adapter thực của consumer với JUnit Jupiter.
- [ ] Provider state được chuẩn bị và cô lập, có `Clock` kiểm soát nếu test dựa vào thời gian.
- [ ] Bất biến nhiều trường như `expiresAt > createdAt` được kiểm tra trên provider thật, không chỉ trên mock example.
- [ ] Pact JSON, matching rules và kết quả verification được quản lý theo version.
- [ ] Pipeline phân biệt consumer mock test, provider verification và test nghiệp vụ/stateful.
- [ ] Thay đổi định dạng hoặc đơn vị được đánh giá như breaking change tiềm năng ngay cả khi JSON type không đổi.

**Kết luận:** với dữ liệu ngày giờ và những kiểu dữ liệu đặc biệt, một matcher tốt không “càng rộng càng tốt” mà phải phản ánh đúng **phần giao diện consumer phụ thuộc**. Pact JVM giúp xác minh cú pháp, kiểu và cấu trúc tại ranh giới request/response; Java time, parser dữ liệu và kiểm thử trạng thái của provider chứng minh các ràng buộc mà một matcher riêng lẻ không thấy được. Kết hợp các lớp này với provider state, Pact Broker và CI/CD giúp phát hiện sự thay đổi định dạng và ngữ nghĩa trước khi nó làm hỏng tích hợp.

# Ngày giờ, múi giờ, enum và số thập phân qua ranh giới

## 1. Vì sao dữ liệu “đúng kiểu” vẫn có thể sai hợp đồng?

Một integration test có thể nhận HTTP 201, insert thành công vào PostgreSQL và phát một sự kiện Kafka, nhưng dữ liệu cuối cùng vẫn **sai về ý nghĩa**. Một thời điểm đặt hàng lúc 02:30 bị diễn giải thành giờ địa phương của CI; enum `BANK_TRANSFER` được đổi tên khiến consumer đời cũ không nhận; số tiền `1234.50` bị đưa qua `double` và được lưu với phần lẻ hoặc scale không như hợp đồng. Những lỗi này thường chỉ xuất hiện khi dữ liệu đi qua nhiều lớp hoặc môi trường khác múi giờ.

Trong chương **Dữ liệu và hợp đồng** thuộc module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, người học thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để xác minh tương tác thật giữa **API, service, database, messaging và phụ thuộc ngoài**. Với ngày giờ, múi giờ, enum và số thập phân, mục tiêu không chỉ là “JSON có thể deserialize”, mà là **giá trị giữ nguyên ý nghĩa sau mỗi ranh giới**.

Một đường đi điển hình:

```mermaid
flowchart LR
    C["HTTP client\nJSON contract"] --> A["Controller\nJackson / validation"]
    A --> S["Service\nJava time / enum / BigDecimal"]
    S --> D[("PostgreSQL\nTIMESTAMPTZ / NUMERIC")]
    S --> O[("Outbox\nJSON event")]
    O --> K[("Kafka / message broker")]
    K --> R["Consumer\nschema + semantic rules"]
    R --> P[("Projection DB")]
```

Nếu kiểm tra chỉ dừng ở `HTTP 201`, test chưa biết số tiền trong database có bị làm tròn không, thời điểm có bị dịch giờ không hoặc event có dùng enum wire value đúng không. Bài học này xây dựng **bộ assertion theo từng ranh giới**, đồng thời chỉ ra những điều cần tách khỏi phạm vi test khi dùng mock hoặc stub.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn đúng `Instant`, `OffsetDateTime`, `LocalDate`, `LocalDateTime` và `ZoneId` theo ý nghĩa của trường dữ liệu.
2. Phân biệt **UTC instant**, **UTC offset** và **IANA time zone**; xử lý khoảng thời gian không tồn tại hoặc bị lặp do DST.
3. Thiết kế JSON date/time contract có offset rõ ràng và phép kiểm tra chuyển sang UTC.
4. Kiểm tra PostgreSQL `TIMESTAMPTZ`/`TIMESTAMP` với Java time, không bị phụ thuộc timezone của runner CI.
5. Dùng enum wire value ổn định, xác định hành vi khi gặp giá trị lạ và tránh phụ thuộc tên hằng Java.
6. Dùng `BigDecimal`, SQL `NUMERIC(p,s)` và hợp đồng JSON decimal để bảo toàn độ chính xác và quy tắc làm tròn.
7. Viết JUnit/Spring Boot/Testcontainers integration test kiểm chứng **HTTP → service → PostgreSQL** và xác định cách mở rộng cho Kafka.
8. Chuẩn bị fixture, negative tests và bằng chứng CI để tái hiện lỗi do locale, timezone, precision hoặc schema version.

## 2. Bốn lớp của một hợp đồng dữ liệu

Không nên gọi một giá trị là “đúng” chỉ vì nó có kiểu Java hợp lệ. Hãy kiểm tra bốn lớp:

| Lớp | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| **Wire format** | Client và server thống nhất chuỗi/JSON nào? | `occurredAt: "2026-10-25 02:30"` thiếu offset; `"amount": 12.30` bị client làm mất số 0 cuối. |
| **Semantic type** | Dữ liệu biểu thị thời điểm, ngày lịch, trạng thái hay số tiền? | Dùng `LocalDateTime` cho timestamp sự kiện toàn cầu. |
| **Storage contract** | Database lưu đúng kiểu, precision, scale và ràng buộc không? | `NUMERIC(10,2)` bị ép/round khi ứng dụng gửi nhiều chữ số; `TIMESTAMP` không ghi timezone. |
| **Cross-service compatibility** | Consumer/producer đời khác có hiểu giá trị không? | Đổi Java enum `BANK_TRANSFER` thành `WIRE_TRANSFER` kéo theo JSON thay đổi ngoài ý muốn. |

**Một bài test qua ranh giới** cần xác định cả input wire và expected semantic. Ví dụ, hai chuỗi thời gian khác nhau có thể là **cùng một instant**, trong khi hai chuỗi tiền tệ `"1.20"` và `"1.2"` có thể là cùng một giá trị số học nhưng **khác định dạng contract** nếu chuẩn yêu cầu hai chữ số thập phân.

### Hợp đồng minh họa xuyên suốt bài

Giả sử API tạo đơn có những trường sau:

| JSON field | Hợp đồng được chọn | Java nội bộ | PostgreSQL |
|---|---|---|---|
| `requestId` | Chuỗi unique của client; giữ nguyên trong response | `String` | `TEXT UNIQUE` |
| `occurredAt` | RFC 3339/ISO offset date-time, ví dụ `2026-10-25T02:30:00+02:00` | `Instant` sau khi parse | `TIMESTAMPTZ` |
| `amount` | **Chuỗi decimal** đúng hai chữ số phần lẻ, ví dụ `"1234.50"` | `BigDecimal` | `NUMERIC(14,2)` |
| `currency` | Mã ba chữ cái theo whitelist, ví dụ `"USD"` | Kiểu/value object có validation | `VARCHAR(3)` |
| `paymentMethod` | Enum wire `"card"` hoặc `"bank_transfer"` | `PaymentMethod` | `VARCHAR(32)` |
| `status` (response) | Enum wire `"created"` | `OrderStatus` | `VARCHAR(32)` |

Đây là **quyết định thiết kế của ví dụ**, không phải yêu cầu chung mọi hệ thống. Có API chọn JSON number cho amount hoặc epoch milliseconds cho timestamp; những lựa chọn đó vẫn có thể hợp lệ nếu semantics, precision và khả năng tương thích được ghi và kiểm thử rõ ràng.

## 3. Chọn kiểu Java time theo câu hỏi nghiệp vụ

### 3.1. Các kiểu thời gian không thay thế được nhau

| Kiểu Java | Mang thông tin gì? | Dùng cho | Không phù hợp khi |
|---|---|---|---|
| `Instant` | Một mốc thời gian duy nhất trên UTC timeline | Event occurred-at, audit timestamp, token expiry | Cần giữ zone ID ban đầu để lập lịch địa phương. |
| `OffsetDateTime` | Ngày giờ địa phương kèm một UTC offset như `+02:00` | Parse wire timestamp có offset, API cần lưu/hiện offset | Cần luật DST của một vùng theo thời gian. |
| `ZonedDateTime` | Ngày giờ kèm `ZoneId`, tính theo time-zone rules | Lịch làm việc/giờ mở cửa theo khu vực | Chỉ cần lưu một instant mà không cần zone. |
| `LocalDate` | Ngày trên lịch, không có giờ/offset | Sinh nhật, ngày hóa đơn theo vùng, business date | Cần biểu diễn một instant chính xác. |
| `LocalTime` | Giờ trong ngày, không ngày/zone | Giờ mở cửa 09:00 của cửa hàng | Muốn biết event xảy ra lúc nào trên toàn cầu. |
| `LocalDateTime` | Ngày và giờ nhưng **không offset/zone** | Giờ hẹn địa phương trước khi resolve timezone | Log event xuyên service phải xác định instant. |
| `Duration` | Khoảng thời gian đo được | Request timeout, thời gian chờ | Thời lượng “một tháng theo lịch”. |
| `Period` | Khoảng thời gian lịch như 1 tháng | Cộng tháng vào ngày sinh/ngày hợp đồng | Đo chính xác 30 ngày theo số giây. |

Một mốc `Instant.parse("2026-10-25T00:30:00Z")` không nói người dùng ở đâu hay múi giờ nào được dùng để hiển thị. Nếu domain cần lập lịch giao hàng “09:00 tại Europe/Berlin”, hãy giữ **local time + zone ID + ngày luật áp dụng**; không chỉ lưu offset hiện tại như `+01:00` vì offset của zone có thể đổi theo mùa.

### 3.2. “UTC” và “offset” khác “múi giờ”

- **UTC instant:** điểm duy nhất trên dòng thời gian, không nhập nhằng.
- **UTC offset:** chênh lệch số giờ/phút so với UTC tại một thời điểm, ví dụ `+07:00`.
- **Time zone:** bộ quy tắc lịch sử và tương lai, ví dụ `Asia/Ho_Chi_Minh` hoặc `Europe/Berlin`. Zone có thể dùng nhiều offset vào những thời điểm khác nhau.

`+02:00` không phải tên khác của `Europe/Berlin`. Nhiều vùng cùng dùng `+02:00` trong một giai đoạn, nhưng chính sách DST của chúng có thể khác.

### 3.3. Hai chuỗi khác nhau có thể cùng instant

```java
import java.time.Instant;
import java.time.OffsetDateTime;

Instant first = OffsetDateTime
    .parse("2026-10-25T02:30:00+02:00")
    .toInstant();

Instant second = OffsetDateTime
    .parse("2026-10-25T01:30:00+01:00")
    .toInstant();

assertThat(first).isEqualTo(second);
assertThat(first).isEqualTo(
    Instant.parse("2026-10-25T00:30:00Z")
);
```

Nếu contract quy định lưu **instant**, assertion nên so sánh instant. Nếu contract yêu cầu bảo toàn **offset nguyên gốc**, hai wire values trên **không** tương đương về metadata đầu vào dù cùng instant: cần lưu offset gốc ở một field khác hoặc thay đổi dữ liệu theo yêu cầu nghiệp vụ.

## 4. DST: một giờ địa phương có thể không tồn tại hoặc xuất hiện hai lần

Đây là nguồn lỗi khó tái hiện khi CI dùng UTC còn người dùng chạy trong zone có daylight saving time.

### 4.1. Giờ bị lặp khi đồng hồ chuyển về

Tại `Europe/Berlin` ngày 25-10-2026, giờ địa phương `02:30` xuất hiện hai lần khi chuyển từ giờ mùa hè sang giờ tiêu chuẩn:

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

ZoneId berlin = ZoneId.of("Europe/Berlin");
LocalDateTime local = LocalDateTime.of(2026, 10, 25, 2, 30);

List<ZoneOffset> offsets =
    berlin.getRules().getValidOffsets(local);

assertThat(offsets).containsExactly(
    ZoneOffset.ofHours(2),
    ZoneOffset.ofHours(1)
);

Instant earlier = local.atOffset(offsets.get(0)).toInstant();
Instant later = local.atOffset(offsets.get(1)).toInstant();

assertThat(earlier).isEqualTo(
    Instant.parse("2026-10-25T00:30:00Z")
);
assertThat(later).isEqualTo(
    Instant.parse("2026-10-25T01:30:00Z")
);
```

Nếu client gửi chỉ `"2026-10-25T02:30:00"` cộng zone `Europe/Berlin` mà không có chính sách chọn offset, contract **chưa xác định duy nhất một instant**. Tùy nghiệp vụ, cần yêu cầu offset trong request, trả lỗi vì nhập nhằng hoặc có quy tắc chọn lần thứ nhất/thứ hai được đặc tả và test.

### 4.2. Giờ không tồn tại khi đồng hồ chuyển tới

```java
ZoneId berlin = ZoneId.of("Europe/Berlin");
LocalDateTime missing = LocalDateTime.of(2026, 3, 29, 2, 30);

assertThat(
    berlin.getRules().getValidOffsets(missing)
).isEmpty();
```

`02:30` vào ngày này bị bỏ qua tại Berlin khi chuyển sang giờ mùa hè. `LocalDateTime.atZone(...)` có thể tự điều chỉnh khoảng trống theo quy tắc Java thay vì phát lỗi như test mong đợi. Nếu nghiệp vụ yêu cầu từ chối thời gian địa phương không tồn tại, **kiểm tra `ZoneRules.getValidOffsets(...)` trước khi convert**, không dựa vào default resolver.

### 4.3. Chính sách input phải nói rõ độ nhập nhằng

Có ba thiết kế thường gặp:

1. Client gửi **instant hoặc offset timestamp**; server lưu instant. Phù hợp event và audit.
2. Client gửi **local date-time + IANA zone ID + quy tắc resolver**; server xác định offset. Phù hợp lịch hẹn.
3. Client gửi **local time + zone ID** cho một lịch lặp; mỗi lần thực hiện phải resolve zone rules theo ngày cụ thể.

Không thể thay thiết kế 2 hoặc 3 bằng cách lưu duy nhất `UTC offset` tại thời điểm tạo nếu nghiệp vụ cần giữ giờ địa phương qua nhiều lần thay đổi DST.

## 5. JSON date/time: parse, normalize và trả giá trị

Hợp đồng API minh họa chọn:

- Request `occurredAt` phải là chuỗi ISO offset date-time; **không nhận** local date-time thiếu offset.
- Server chuyển sang `Instant` và lưu TIMESTAMPTZ.
- Response trả **UTC ISO 8601** với hậu tố `Z`. Không cam kết giữ nguyên ký tự offset mà client gửi.
- Mức precision được xác định rõ (ví dụ milliseconds, microseconds hoặc đủ precision DB hỗ trợ); không ngầm so sánh nanoseconds nếu database giới hạn microseconds.

### Ví dụ request và response

```json
{
  "requestId": "it-time-001",
  "occurredAt": "2026-10-25T02:30:00+02:00",
  "amount": "1234.50",
  "currency": "USD",
  "paymentMethod": "bank_transfer"
}
```

```json
{
  "id": "430db9db-7bd5-49ef-9d9f-b6bb2ff65262",
  "requestId": "it-time-001",
  "occurredAt": "2026-10-25T00:30:00Z",
  "amount": "1234.50",
  "currency": "USD",
  "paymentMethod": "bank_transfer",
  "status": "created"
}
```

### Parse có offset, không thêm offset một cách đoán mò

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;

Instant parsed = OffsetDateTime.parse(
    "2026-10-25T02:30:00+02:00",
    DateTimeFormatter.ISO_OFFSET_DATE_TIME
).toInstant();

String canonical = parsed.toString();

assertThat(canonical).isEqualTo("2026-10-25T00:30:00Z");
```

Đừng tự sửa input `"2026-10-25T02:30:00"` thành `"...Z"`. Nếu không có offset/zone, server không biết người dùng muốn chỉ UTC hay giờ địa phương. Với lỗi parse, trả 4xx có mã lỗi rõ theo hợp đồng; không dùng timezone hệ thống của runner như giá trị mặc định âm thầm.

### Jackson và Java time

Spring Boot với Jackson Java Time support thường có khả năng serialize/deserialize kiểu `Instant`, `OffsetDateTime` khi module tương ứng được cấu hình. Nhưng output có thể phụ thuộc cấu hình serializer như dạng timestamp số hoặc chuỗi. Nếu wire contract quan trọng, kiểm tra **JSON thực trên HTTP** và pin formatting policy; không suy ra output chỉ từ kiểu field Java.

Ví dụ request record có thể sử dụng `String occurredAt` và parse tường minh để kiểm soát yêu cầu phải có offset; hoặc dùng `OffsetDateTime` trực tiếp cùng validation/converter. Mỗi cách đều cần test negative cho input không hợp lệ và cấu hình mapper thực trong Spring context.

## 6. PostgreSQL: `TIMESTAMPTZ` không lưu tên IANA zone

### 6.1. Chọn đúng cột

| SQL type PostgreSQL | Ý nghĩa | Java đọc/ghi gợi ý |
|---|---|---|
| `TIMESTAMP WITH TIME ZONE` / `TIMESTAMPTZ` | Giá trị biểu diễn một instant; cách hiển thị phụ thuộc session timezone. Không lưu tên IANA zone. | `Instant` ở domain, JDBC `OffsetDateTime` rồi `toInstant()`. |
| `TIMESTAMP WITHOUT TIME ZONE` | Ngày và giờ địa phương, không có instant/zone intrinsically. | `LocalDateTime` nếu domain cố ý lưu local timestamp. |
| `DATE` | Ngày lịch, không có giờ. | `LocalDate`. |
| `TIME WITHOUT TIME ZONE` | Giờ trong ngày, không ngày/offset. | `LocalTime`. |

PostgreSQL `timestamptz` **chuẩn hóa giá trị theo instant** và khi query dạng text có thể hiển thị theo `TimeZone` của session. Nó **không lưu** `Europe/Berlin` hay `Asia/Ho_Chi_Minh`, và cũng không bảo đảm round-trip của offset mà client gửi. Nếu cần truy nguyên “người dùng nhập ở zone nào”, lưu một cột riêng `zone_id TEXT` đã validate.

### 6.2. Migration ví dụ

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    request_id TEXT NOT NULL UNIQUE,
    occurred_at TIMESTAMPTZ NOT NULL,
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    currency VARCHAR(3) NOT NULL,
    payment_method VARCHAR(32) NOT NULL,
    status VARCHAR(32) NOT NULL,
    CONSTRAINT ck_payment_method
        CHECK (payment_method IN ('card', 'bank_transfer')),
    CONSTRAINT ck_order_status
        CHECK (status IN ('created', 'settled', 'rejected'))
);

CREATE INDEX ix_orders_occurred_at ON orders(occurred_at);
```

Schema chỉ minh họa cho ứng dụng ví dụ. Dự án thực tế cần migration của mình; test nên chạy đúng các migration đó trên PostgreSQL Testcontainers thay vì tự “giả lập” schema khác trong test method.

### 6.3. Ghi và đọc instant qua JDBC

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;

Instant occurred = Instant.parse("2026-10-25T00:30:00Z");

jdbc.update(
    """
    UPDATE orders
    SET occurred_at = ?
    WHERE request_id = ?
    """,
    OffsetDateTime.ofInstant(occurred, ZoneOffset.UTC),
    requestId
);

Instant stored = jdbc.queryForObject(
    """
    SELECT occurred_at FROM orders WHERE request_id = ?
    """,
    (rs, rowNum) ->
        rs.getObject(1, OffsetDateTime.class).toInstant(),
    requestId
);

assertThat(stored).isEqualTo(occurred);
```

Giả định record `requestId` đã tồn tại. PostgreSQL JDBC hỗ trợ mapping `TIMESTAMPTZ` sang `OffsetDateTime`, thường ở offset UTC khi đọc. Assert bằng `Instant` để không phụ thuộc biểu diễn offset hoặc timezone của session.

### 6.4. Precision: nanosecond không luôn được bảo toàn

Java `Instant` có precision nanosecond, trong khi PostgreSQL timestamp thường có độ chính xác **microsecond**. Nếu API gửi `2026-10-25T00:30:00.123456789Z`, giá trị đọc từ DB có thể không giữ đủ chín chữ số phần giây như Java ban đầu.

Cần chọn một contract:

- Giới hạn input ở mức milliseconds/microseconds đã định, từ chối precision vượt giới hạn nếu cần.
- Hoặc quy định cách normalize/round/truncate rồi kiểm tra lại theo cùng quy tắc.
- Không assert exact nanoseconds sau PostgreSQL khi không có khả năng lưu chúng.

Với thời điểm nghiệp vụ quan trọng, test các mốc ở gần ranh giới một giây và số chữ số phần giây khác nhau; tránh chỉ dùng timestamp tròn giây.

## 7. Enum: tên Java không phải hợp đồng wire ổn định

### 7.1. Rủi ro của `Enum.name()`

Giả sử Java dùng:

```java
enum PaymentMethod {
    CARD,
    BANK_TRANSFER
}
```

Nếu Jackson mặc định serialize enum bằng tên hằng, client thấy `"BANK_TRANSFER"`. Một refactor đổi tên Java `BANK_TRANSFER` thành `WIRE_TRANSFER` có thể thay đổi JSON và event schema ngoài ý muốn, dù nghiệp vụ “chuyển khoản” không đổi.

**Nguyên tắc:** phân biệt **enum identifier trong code** với **wire value công khai**. Khi wire value đã là hợp đồng API/Kafka, việc đổi tên enum không được làm thay đổi wire value một cách tình cờ.

### 7.2. Gắn giá trị wire rõ ràng

```java
import com.fasterxml.jackson.annotation.JsonCreator;
import com.fasterxml.jackson.annotation.JsonValue;

enum PaymentMethod {
    CARD("card"),
    BANK_TRANSFER("bank_transfer");

    private final String wire;

    PaymentMethod(String wire) {
        this.wire = wire;
    }

    @JsonValue
    public String wire() {
        return wire;
    }

    @JsonCreator
    public static PaymentMethod fromWire(String raw) {
        for (PaymentMethod value : values()) {
            if (value.wire.equals(raw)) {
                return value;
            }
        }
        throw new IllegalArgumentException(
            "Unsupported paymentMethod"
        );
    }
}
```

Ở đây API JSON nhận và trả `"bank_transfer"` kể cả khi tên enum Java sau này thay đổi. Tránh dùng `toLowerCase()` không có chính sách locale/case-sensitivity; ví dụ cố tình chỉ nhận đúng wire values. Với dữ liệu input sai, Spring/Jackson sẽ có lỗi binding; controller advice có thể chuyển thành error code 4xx theo hợp đồng.

### 7.3. Enum trên response và event

```java
enum OrderStatus {
    CREATED("created"),
    SETTLED("settled"),
    REJECTED("rejected");

    private final String wire;

    OrderStatus(String wire) {
        this.wire = wire;
    }

    @JsonValue
    public String wire() {
        return wire;
    }
}
```

Khi lưu DB hoặc phát event, dùng cùng mapping đã được thiết kế ổn định thay vì `name()` nếu DB/event contract yêu cầu wire value. **Không tự đổi** giá trị lưu `"created"` thành `"CREATED"` trong migration chỉ vì kiểu Java là uppercase.

### 7.4. Giá trị enum lạ: fail fast hay tương thích tiến hóa?

Hai chính sách phổ biến:

| Tình huống | Chính sách hợp lý | Vì sao |
|---|---|---|
| Request API ghi dữ liệu tài chính, payment method không hỗ trợ | **Từ chối 400** với error code rõ | Không được âm thầm đổi sang phương thức thanh toán khác. |
| Event consumer nhận trạng thái mới chưa hiểu | Xử lý theo version/schema policy: bỏ qua có chủ đích, đưa DLQ hoặc có trạng thái `UNKNOWN` khi domain cho phép | Tránh làm consumer crash vô hạn hoặc hiểu sai nghiệp vụ. |
| Trường enum tùy chọn mới được bổ sung | Giá trị mặc định/versioned field được đặc tả | Backward compatibility phải được kiểm tra, không tự đoán. |
| Dữ liệu DB chứa enum cũ sau migration | Migration/reader adapter có kế hoạch | Một deploy mới không tự khiến dữ liệu lịch sử mất khả năng đọc. |

`UNKNOWN` có thể phù hợp cho một số read model, nhưng không phù hợp nếu consumer sẽ dựa vào nó để tự động quyết toán. Không áp dụng “luôn map enum lạ thành UNKNOWN” như luật chung.

## 8. Số thập phân: `BigDecimal`, JSON và độ chính xác tiền tệ

### 8.1. Tránh `double` khi tiền phải chính xác

```java
import java.math.BigDecimal;

double approximate = 0.1 + 0.2;
// approximate thường không bằng chính xác 0.3.

BigDecimal exact = new BigDecimal("0.10")
    .add(new BigDecimal("0.20"));

assertThat(exact).isEqualByComparingTo("0.30");
```

`double` biểu diễn số nhị phân dấu chấm động; nhiều phần thập phân cơ số 10 không có biểu diễn nhị phân hữu hạn. Không chuyển số tiền qua `double` hoặc `new BigDecimal(0.1)` rồi kỳ vọng chính xác bằng giá trị decimal ban đầu. Hãy tạo `BigDecimal` từ **chuỗi decimal** hoặc từ dữ liệu exact theo contract.

### 8.2. Value và scale khác nhau

```java
BigDecimal a = new BigDecimal("1.20");
BigDecimal b = new BigDecimal("1.2");

assertThat(a.compareTo(b)).isZero();
assertThat(a.scale()).isEqualTo(2);
assertThat(b.scale()).isEqualTo(1);
```

`a` và `b` có cùng giá trị số học nhưng khác **scale**. `BigDecimal.equals(...)` quan tâm cả giá trị và scale, còn `compareTo(...)` so sánh theo thứ tự số học. Assertion phải bám vào hợp đồng:

- Khi kiểm tra số tiền bằng nhau về giá trị: dùng `compareTo(...) == 0` hoặc AssertJ `isEqualByComparingTo`.
- Khi kiểm tra format chuẩn hai chữ số phần lẻ: kiểm tra wire string `"1.20"` hoặc scale sau normalize.
- Khi kiểm tra PostgreSQL `NUMERIC(14,2)`: có thể kiểm tra giá trị và scale đọc về, nhưng scale trên driver/ORM cần được quan sát theo đúng mapping.

### 8.3. JSON number hay JSON string?

JSON hỗ trợ number nhưng **không bắt buộc** mọi client bảo toàn arbitrary precision/scale. Một client JavaScript dùng IEEE-754 `Number` có thể mất chính xác với số lớn hoặc phần lẻ; JSON parser khác có thể đọc thẳng sang decimal chính xác. Vì vậy API cần nói rõ:

- `"amount": "1234.50"`: **chuỗi decimal**, giữ được số 0 cuối, client phải parse bằng decimal-aware API; đây là lựa chọn của ví dụ.
- `"amount": 1234.50`: **JSON number**, có thể dùng được nếu mọi bên bảo đảm semantics và precision; không được giả định mọi client tự giữ scale 2.
- `"amountMinor": 123450`: integer minor units là lựa chọn khác, nhưng phải gắn currency/exponent và kiểm soát giới hạn số nguyên của client.

Không có một format đúng cho mọi hệ thống. Quan trọng nhất là **contract được công bố, versioned và kiểm thử từ client → storage → event**.

### 8.4. Tiền tệ phải đi với currency và quy tắc làm tròn

`"1234.50"` chưa đủ mô tả một số tiền nếu không có currency, đơn vị và scale. Ví dụ contract này giới hạn `currency = USD` và đúng hai chữ số phần lẻ; các currency khác có thể có số chữ số nhỏ nhất khác nhau. Nếu một hệ thống hỗ trợ nhiều currency, scale và rounding policy phải phụ thuộc vào domain/currency contract, không hard-code “mọi currency đều có hai chữ số”.

```java
import java.math.RoundingMode;

BigDecimal input = new BigDecimal("12.345");

BigDecimal rounded = input.setScale(
    2, RoundingMode.HALF_EVEN
);
assertThat(rounded.toPlainString()).isEqualTo("12.34");

// Nếu contract không cho phép làm tròn ngầm:
assertThatThrownBy(() ->
    input.setScale(2, RoundingMode.UNNECESSARY)
).isInstanceOf(ArithmeticException.class);
```

`HALF_EVEN` chỉ là một **chính sách minh họa**, không phải luật chung của kế toán hay thanh toán. Nếu request hợp đồng yêu cầu đúng hai chữ số, cách rõ hơn thường là **từ chối** input ba chữ số thay vì âm thầm làm tròn. Lỗi rounding phải có case test độc lập.

## 9. PostgreSQL `NUMERIC(p,s)` và giới hạn miền giá trị

Schema ví dụ dùng `NUMERIC(14,2)`:

- **Precision 14:** tối đa 14 chữ số thập phân có nghĩa theo cột.
- **Scale 2:** lưu hai chữ số sau dấu thập phân.
- Với các giá trị dương thông thường, tối đa 12 chữ số trước dấu thập phân khi phần lẻ chiếm hai chữ số.
- PostgreSQL có thể **làm tròn** input có hơn hai chữ số phần lẻ khi gán vào cột, và từ chối input tràn giới hạn precision/scale sau xử lý. Không dựa vào database để thay thế validation/hợp đồng API.

```sql
-- Cột NUMERIC(14,2) của ví dụ:
INSERT INTO orders (
    id, request_id, occurred_at, amount,
    currency, payment_method, status
) VALUES (
    '3cf709be-1788-424c-bfe0-f6eeffda6e2a',
    'decimal-demo-01',
    '2026-10-25T00:30:00Z',
    1234.50,
    'USD',
    'bank_transfer',
    'created'
);

SELECT amount FROM orders
WHERE request_id = 'decimal-demo-01';
```

Đoạn SQL minh họa trên giả định schema đã được tạo và không có row trùng. Không chạy script seed như một migration dùng chung trong production; bài test nên dùng fixture cô lập và cleanup rõ.

### Các trường hợp cần test

| Wire input `amount` | Contract yêu cầu đúng 2 chữ số | Kết quả theo contract ví dụ |
|---|---|---|
| `"1234.50"` | Hợp lệ | 201, lưu giá trị 1234.50. |
| `"0.01"` | Hợp lệ | Lưu giá trị dương nhỏ nhất theo quy tắc ví dụ. |
| `"0.00"` | Đúng format nhưng trái `amount > 0` | 400, không có row. |
| `"1.2"` | Thiếu chữ số thứ hai sau dấu chấm | 400, không tự format thành `"1.20"`. |
| `"1.234"` | Thừa precision phần lẻ | 400, không làm tròn ngầm. |
| `"1e3"` | Không theo canonical string format | 400, không suy diễn scientific notation. |
| `"1000000000000.00"` | 13 chữ số nguyên, vượt miền đã chọn | 400, không chờ DB overflow. |
| `"NaN"` / `"Infinity"` | Không phải decimal string hợp lệ | 400. |
| `1234.50` (JSON number) | Sai kiểu wire vì contract đòi string | 400 hoặc lỗi schema validation rõ ràng. |

Nếu ứng dụng chấp nhận `"1.2"` rồi normalize thành `"1.20"`, đó là một **hợp đồng khác**, không nhất thiết lỗi. Hãy viết test phản ánh chính sách được công bố, tránh biến lựa chọn thiết kế thành luật phổ quát.

## 10. Mẫu API contract đủ để tạo integration test

### 10.1. Request/response có ý nghĩa rõ

```json
{
  "requestId": "it-4dfc1",
  "occurredAt": "2026-10-25T02:30:00+02:00",
  "amount": "1234.50",
  "currency": "USD",
  "paymentMethod": "bank_transfer"
}
```

Response mong đợi:

```json
{
  "id": "b0ce6246-71a9-452a-9f83-6e9bce98ded9",
  "requestId": "it-4dfc1",
  "occurredAt": "2026-10-25T00:30:00Z",
  "amount": "1234.50",
  "currency": "USD",
  "paymentMethod": "bank_transfer",
  "status": "created"
}
```

Một contract dễ test nên làm rõ:

- `occurredAt` là timestamp của **sự kiện do client ghi nhận**, không phải server receipt time. Nếu server mới là nguồn tạo timestamp, contract cần quy định dùng `Clock` và trả thời điểm server ghi nhận thay vì tin client input.
- Offset của request có thể khác output vì output chuẩn UTC.
- `amount` là chuỗi decimal và có hai chữ số sau dấu chấm, không phải JSON number.
- `paymentMethod`/`status` là wire enum cố định, không phân biệt naming Java.
- `currency` là mã được validation; ví dụ chỉ xét USD để tránh chính sách scale đa currency.
- `requestId` được dùng cho idempotency/fixture isolation khi domain yêu cầu, không tự chứng minh xử lý retry/exactly-once chỉ bằng một request.

### 10.2. Assertion phải kiểm tra cả cấu trúc và nội dung

Nếu code chỉ viết:

```java
assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
```

thì chưa biết response body serialize có đúng `"amount": "1234.50"` không. Nếu JSON có `amount` kiểu number, một phép `asText()` có thể vẫn trả `"1234.5"` khiến test bỏ qua sai khác về kiểu. Khi contract yêu cầu string, cần assert **node là textual** và string chính xác. Khi contract yêu cầu ISO UTC, parse thành `Instant` **và** assert định dạng canonical `Z` nếu muốn cấm những biểu diễn khác.

## 11. Java DTO và validation tại ranh giới API

Một cách thiết kế rõ ràng là giữ các field có wire format chặt ở dạng `String` trong request, parse có kiểm soát vào kiểu domain:

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.math.BigDecimal;

import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

record CreateOrderRequest(
    String requestId,
    String occurredAt,
    String amount,
    String currency,
    PaymentMethod paymentMethod
) {}

record ValidatedOrderInput(
    String requestId,
    Instant occurredAt,
    BigDecimal amount,
    String currency,
    PaymentMethod paymentMethod
) {}

final class OrderInputParser {

    private OrderInputParser() {}

    static ValidatedOrderInput parse(CreateOrderRequest request) {
        if (request == null
            || request.requestId() == null
            || request.requestId().isBlank()
            || request.occurredAt() == null
            || request.amount() == null
            || request.paymentMethod() == null) {
            throw badInput("Missing required field");
        }

        Instant occurred;
        try {
            occurred = OffsetDateTime.parse(
                request.occurredAt(),
                DateTimeFormatter.ISO_OFFSET_DATE_TIME
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw badInput("occurredAt must include UTC offset");
        }

        // Ví dụ cố ý chỉ chấp nhận USD và hai chữ số phần lẻ.
        if (!"USD".equals(request.currency())
            || !request.amount().matches(
                "[0-9]{1,12}\\.[0-9]{2}"
            )) {
            throw badInput("Unsupported currency/amount format");
        }

        BigDecimal amount = new BigDecimal(request.amount());
        if (amount.signum() <= 0) {
            throw badInput("amount must be positive");
        }

        return new ValidatedOrderInput(
            request.requestId(),
            occurred,
            amount,
            request.currency(),
            request.paymentMethod()
        );
    }

    private static ResponseStatusException badInput(String message) {
        return new ResponseStatusException(
            HttpStatus.BAD_REQUEST, message
        );
    }
}
```

Đây là **một implementation minh họa**, không phải bộ validation hoàn chỉnh cho sản phẩm tài chính. Ví dụ không xử lý authentication, limit request size, duplicate ID, precision timestamp, mã lỗi JSON chuẩn hay business authorization. Cần test bổ sung cho các quy tắc đó nếu chúng nằm trong contract.

**Lưu ý:** `PaymentMethod` là enum `@JsonCreator` ở mục 7; input enum lạ có thể bị Jackson từ chối **trước khi** phương thức `OrderInputParser.parse(...)` được gọi. Test nên xác minh HTTP 400 từ đường thực và không có DB side effect, thay vì giả định mọi lỗi đều đi qua parser.

### 11.1. Không dùng default timezone của máy

Tránh:

```java
// Sai trong hợp đồng yêu cầu offset:
// LocalDateTime.parse(input).atZone(ZoneId.systemDefault())

// Dễ sai precision/scale tiền tệ:
// new BigDecimal(Double.parseDouble(request.amount()))
```

Lỗi timezone của môi trường thường không xuất hiện trên laptop của người viết test, nhưng fail trên runner có `TZ=UTC` hoặc server cấu hình zone khác. Input/response có offset và Java `Instant` làm giảm sự phụ thuộc này.

### 11.2. Phân biệt validation của parser và validation từ DB

API nên từ chối dữ liệu không hợp lệ **trước khi** ghi database nếu hợp đồng yêu cầu HTTP 400. PostgreSQL constraints vẫn cần như một lớp bảo vệ cuối, nhưng lỗi `NUMERIC` hoặc `CHECK` từ DB có thể phát sinh dưới dạng exception và cần được map đúng. Một test negative tốt assert cả **HTTP error contract** lẫn **không có row bị ghi**.

## 12. Integration test HTTP → Spring → PostgreSQL Testcontainers

Mục tiêu kiểm chứng:

1. HTTP request thực chứa timestamp với offset, enum lowercase và decimal string.
2. Controller/service xử lý input theo contract và trả HTTP 201.
3. Response đã canonicalize timestamp sang UTC, giữ amount text hai chữ số và enum wire values.
4. PostgreSQL thật lưu **cùng instant**, **cùng giá trị decimal** và **cùng enum code**.
5. Fixture được cô lập theo `requestId`, cleanup không dựa vào transaction rollback của luồng JUnit.

Giả định ứng dụng Spring Boot có endpoint `POST /api/orders`, DTO/parser và migration gần với ví dụ trên. Code sử dụng Java 17+, JUnit Jupiter, AssertJ, Spring Boot Test, Jackson, Spring JDBC, PostgreSQL driver và Testcontainers PostgreSQL. Đoạn test **không tự cung cấp controller/service implementation**.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderWireContractIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_contract_it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper jsonMapper;

    private String requestId;

    @Test
    void timestampEnumAndDecimal_surviveHttpToPostgres()
            throws Exception {
        requestId = "it-" + UUID.randomUUID();

        String body = """
            {
              "requestId": "%s",
              "occurredAt": "2026-10-25T02:30:00+02:00",
              "amount": "1234.50",
              "currency": "USD",
              "paymentMethod": "bank_transfer"
            }
            """.formatted(requestId);

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);

        ResponseEntity<String> response = http.exchange(
            "/api/orders",
            HttpMethod.POST,
            new HttpEntity<>(body, headers),
            String.class
        );

        // ASSERT API: không chỉ kiểm tra status.
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);

        JsonNode result = jsonMapper.readTree(response.getBody());
        assertThat(result.path("requestId").asText())
            .isEqualTo(requestId);
        assertThat(result.path("occurredAt").asText())
            .isEqualTo("2026-10-25T00:30:00Z");

        assertThat(result.path("amount").isTextual()).isTrue();
        assertThat(result.path("amount").asText())
            .isEqualTo("1234.50");

        assertThat(result.path("currency").asText())
            .isEqualTo("USD");
        assertThat(result.path("paymentMethod").asText())
            .isEqualTo("bank_transfer");
        assertThat(result.path("status").asText())
            .isEqualTo("created");

        // ASSERT DB thật, không đọc lại object cache của service.
        OrderRow stored = jdbc.queryForObject(
            """
            SELECT occurred_at, amount, currency,
                   payment_method, status
            FROM orders
            WHERE request_id = ?
            """,
            (rs, rowNum) -> new OrderRow(
                rs.getObject("occurred_at", OffsetDateTime.class)
                    .toInstant(),
                rs.getBigDecimal("amount"),
                rs.getString("currency"),
                rs.getString("payment_method"),
                rs.getString("status")
            ),
            requestId
        );

        assertThat(stored).isNotNull();
        assertThat(stored.occurredAt()).isEqualTo(
            Instant.parse("2026-10-25T00:30:00Z")
        );
        assertThat(
            stored.amount().compareTo(new BigDecimal("1234.50"))
        ).isZero();
        assertThat(stored.amount().scale()).isEqualTo(2);
        assertThat(stored.currency()).isEqualTo("USD");
        assertThat(stored.paymentMethod())
            .isEqualTo("bank_transfer");
        assertThat(stored.status()).isEqualTo("created");
    }

    @AfterEach
    void cleanup() {
        // Ví dụ giả định không có bảng con/outbox/consumer async.
        if (requestId != null) {
            jdbc.update(
                "DELETE FROM orders WHERE request_id = ?",
                requestId
            );
        }
    }

    record OrderRow(
        Instant occurredAt,
        BigDecimal amount,
        String currency,
        String paymentMethod,
        String status
    ) {}
}
```

### 12.1. Phân biệt điều test có thể và không thể chứng minh

| Assertion | Ranh giới được bảo vệ | Không tự chứng minh |
|---|---|---|
| HTTP 201 | Server thực nhận và xử lý request hợp lệ | DB có đúng dữ liệu. |
| Response `occurredAt` bằng UTC `Z` | Contract xuất timestamp canonical | Zone ID gốc đã được lưu. |
| Response `amount` là textual và đúng `"1234.50"` | JSON wire không âm thầm đổi sang number hoặc mất số 0 | Một client JS bất kỳ xử lý decimal đúng. |
| DB `occurred_at` là cùng `Instant` | Server → JDBC → PostgreSQL bảo toàn instant | Vùng `Europe/Berlin` được lưu lại. |
| DB `amount NUMERIC(14,2)` bằng BigDecimal/scale mong đợi | Persistence decimal giữ đúng giá trị và scale | Các quy tắc đổi tiền/thuế ở nghiệp vụ khác. |
| `payment_method`/`status` đúng wire strings | JSON/domain/storage dùng mã ổn định theo ví dụ | Consumer Kafka đời cũ hiểu event. |

### 12.2. Vì sao `@Transactional` không nằm trên test HTTP?

JUnit test gửi request qua cổng thực, server chạy transaction trong luồng khác. Test-managed transaction nếu được mở ở luồng JUnit **không rollback** row đã được server commit. Dùng ID riêng và cleanup có chủ đích. Nếu ứng dụng ghi `order_items`, `outbox` hoặc consumer async, cleanup phải bao phủ chúng theo thứ tự FK và thời điểm hoàn tất, hoặc dùng database/schema cô lập.

### 12.3. Nếu cần kiểm thử bằng một timezone khác

Không nhất thiết thay timezone toàn CI. Hãy chủ động gửi request timestamp có offset khác, ví dụ `2026-10-25T02:30:00+01:00`, và assert instant `2026-10-25T01:30:00Z`. Khi phát hiện bug liên quan `ZoneId.systemDefault()`, chạy test theo timezone runner khác có thể hữu ích, nhưng phải ghi rõ sự khác biệt và không để kết quả phụ thuộc môi trường ngoài tầm kiểm soát.

## 13. Negative tests: phát hiện lỗi trước khi có partial commit

Bài happy path không bắt lỗi input thiếu offset, enum không hỗ trợ hoặc amount quá precision. Cần kiểm tra các tình huống **không được phép tạo order**.

### 13.1. Bảng ca kiểm thử

| Trường hợp | Input thay đổi | Expected API | Expected DB |
|---|---|---|---|
| Timestamp thiếu offset | `"2026-10-25T02:30:00"` | 400 theo contract | Không row cho requestId |
| Timestamp sai ngày | `"2025-02-29T10:00:00Z"` | 400 | Không row |
| Hai offset cùng instant | `02:30+02:00` và `01:30+01:00` | Cùng UTC instant trong response (ở hai requestId khác nhau) | Hai instant bằng nhau |
| Giờ lặp Berlin nhưng offset khác | `02:30+02:00` và `02:30+01:00` | Hai instant khác nhau | DB giữ đúng hai instant |
| Payment method lạ | `"crypto_transfer"` | 400 | Không row |
| Sai phân biệt chữ hoa/thường (strict enum) | `"BANK_TRANSFER"` | 400 | Không row |
| Decimal thiếu scale | `"1234.5"` | 400 | Không row |
| Decimal quá scale | `"1234.567"` | 400 | Không row |
| Decimal không dương | `"0.00"` | 400 | Không row |
| Decimal tràn miền | `"1000000000000.00"` | 400 | Không row |
| Decimal là JSON number | `1234.50` | 400 theo string-only contract | Không row |
| Field bị null hoặc thiếu | `paymentMethod: null` | 400 | Không row |

Nếu service xác thực và ghi DB trong cùng transaction, phải khẳng định không có partial commit khi exception phát sinh sau khi đã có write. Một test chỉ assert HTTP 400 vẫn có thể bỏ sót việc ghi order sai.

### 13.2. Ví dụ test enum lạ không ghi DB

```java
@Test
void unknownPaymentMethod_isRejectedWithoutPersisting() {
    requestId = "it-" + UUID.randomUUID();

    String body = """
        {
          "requestId": "%s",
          "occurredAt": "2026-10-25T02:30:00+02:00",
          "amount": "1234.50",
          "currency": "USD",
          "paymentMethod": "crypto_transfer"
        }
        """.formatted(requestId);

    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.APPLICATION_JSON);

    ResponseEntity<String> response = http.exchange(
        "/api/orders",
        HttpMethod.POST,
        new HttpEntity<>(body, headers),
        String.class
    );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.BAD_REQUEST);

    Long rows = jdbc.queryForObject(
        "SELECT COUNT(*) FROM orders WHERE request_id = ?",
        Long.class,
        requestId
    );
    assertThat(rows).isZero();
}
```

Đoạn này giả định được thêm vào `OrderWireContractIT`, dùng các trường injected và cleanup đã định nghĩa; `PaymentMethod.fromWire` phải có chính sách reject. Với API có error schema như `{"code":"INVALID_PAYMENT_METHOD"}`, thêm assertion mã lỗi cụ thể, không chỉ status.

### 13.3. Test cả kiểu JSON, không chỉ giá trị chuỗi

Đặc biệt với `amount`, một converter có thể cho phép JSON number được coerce sang `String` tùy cấu hình Jackson. Nếu contract phải **từ chối JSON number**, không đủ để DTO dùng `String amount` rồi hy vọng converter tự reject. Cần cấu hình deserialization/schema validation hoặc custom JSON validation tường minh và test request `"amount": 1234.50` qua HTTP thật.

Vì vậy **kỳ vọng 400 trong bảng** là policy mục tiêu; implementation minh họa ở mục 11 chưa tự bảo đảm mọi rule về loại node JSON ở bước binding. Test phải làm rõ và kiểm tra behavior được yêu cầu, không suy diễn từ kiểu DTO.

## 14. Kafka/outbox: cùng dữ liệu nhưng thêm ranh giới schema version

Một API HTTP có thể xử lý đúng nhưng producer phát message khác contract. Ví dụ, event order-created có schema sau:

```json
{
  "eventType": "order.created.v1",
  "eventId": "evt-52a8",
  "requestId": "it-4dfc1",
  "occurredAt": "2026-10-25T00:30:00Z",
  "amount": "1234.50",
  "currency": "USD",
  "paymentMethod": "bank_transfer",
  "status": "created"
}
```

Với pipeline có Kafka thật:

1. API nhận timestamp offset, amount string và enum wire.
2. Service lưu PostgreSQL; nếu dùng transactional outbox, ghi event payload/fields trong **cùng DB transaction**.
3. Relay phát message sau commit.
4. Consumer deserialize theo schema version và lưu projection hoặc thực hiện nghiệp vụ.
5. JUnit/Awaitility hoặc StepVerifier chờ **kết quả đã quan sát** theo `eventId`/`requestId`, không chỉ chờ broker start.

### 14.1. Các case xuyên message cần bảo vệ

- **Producer serializes date:** event `occurredAt` là cùng instant với DB, canonical UTC.
- **Producer serializes money:** `amount` vẫn là chuỗi decimal đúng hai chữ số, không đổi thành `1234.5` dạng number.
- **Producer enum stability:** producer dùng `"bank_transfer"`, không dùng `BANK_TRANSFER` hoặc ordinal `1`.
- **Consumer compatibility:** schema version cũ/mới được xử lý theo policy, giá trị enum lạ không tự chuyển thành giá trị nghiệp vụ sai.
- **Idempotency:** nếu relay gửi trùng, consumer không tạo hai side effect ngoài mong muốn.
- **Negative path:** input HTTP không hợp lệ không tạo row order/outbox/event.

### 14.2. DB rollback và message đã publish

Local PostgreSQL transaction không tự hoàn tác Kafka event đã được broker nhận. Nếu service gửi Kafka **trước khi DB commit**, sau đó lỗi decimal/constraint khiến rollback, message có thể vẫn tồn tại. Outbox pattern giúp đồng bộ **business row + outbox row** trong một DB transaction, nhưng producer/consumer vẫn cần retry/idempotency.

Để chứng minh không phát event khi request sai, không chỉ assert “không có outbox row” nếu kiến trúc thực tế phát Kafka trực tiếp. Phải quan sát đúng ranh giới mà system design sử dụng.

### 14.3. Event time và processing time khác nhau

- `occurredAt`: khi business event xảy ra theo contract (có thể do client gửi).
- `receivedAt`: lúc API nhận request.
- `publishedAt`: lúc producer/relay phát.
- `processedAt`: lúc consumer xử lý.

Đừng thay các timestamp này cho nhau; event có thể được xử lý trễ hoặc replay. Nếu consumer đọc message cũ và tự đổi `occurredAt` thành `Instant.now()`, test nên phát hiện sai mất nghĩa lịch sử.

## 15. Fixture và clock: tránh phụ thuộc giờ máy CI

### 15.1. Dùng `Clock` khi code tự tạo timestamp

Nếu server tạo `createdAt` hoặc TTL, inject `Clock` vào service:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock testClock = Clock.fixed(
    Instant.parse("2026-10-25T00:30:00Z"),
    ZoneOffset.UTC
);

Instant createdAt = Instant.now(testClock);

assertThat(createdAt).isEqualTo(
    Instant.parse("2026-10-25T00:30:00Z")
);
```

Trong Spring TestContext, có thể cấu hình một `Clock` bean/override test phù hợp để service sử dụng. Không chỉnh đồng hồ OS của runner hoặc làm toàn bộ test phụ thuộc vào `LocalDateTime.now()` không kiểm soát.

### 15.2. Giữ locale độc lập khỏi decimal contract

Trong một số locale, số hiển thị `1.234,50` sử dụng dấu phẩy làm phần thập phân. Nhưng ví dụ API chọn canonical wire `"1234.50"`. Không dùng `NumberFormat.getInstance()` với default locale để build payload, trừ khi API chủ động cho phép locale-specific format.

**UI localization khác API persistence contract:**

- UI có thể hiển thị `1,234.50` hoặc `1.234,50` theo locale.
- API gửi canonical decimal string.
- Service parse bằng `BigDecimal(String)`.
- Database lưu `NUMERIC`.
- Event xuất cùng canonical representation được công bố.

Nếu cần hỗ trợ nhiều locale ở API, parser/formatter phải có thông tin locale rõ trong hợp đồng và test cho từng locale. Không dựa vào locale của máy chạy test.

### 15.3. ID, timezone và transaction isolation

- Mỗi test dùng `requestId` duy nhất hoặc DB/schema riêng.
- Khi replay chính xác, ghi lại requestId, timestamp và input decimal thực dùng.
- Không dùng default PostgreSQL timezone làm “nguồn chân lý” cho instant.
- Nếu test qua HTTP, fixture phải commit trước khi server thread đọc.
- Nếu có Kafka consumer async, chờ completion và cleanup sau khi side effect đã ổn định.
- Nếu dùng JUnit `@Transactional` với HTTP `RANDOM_PORT`, rollback của test không hoàn tác transaction server đã commit.

## 16. Ma trận chẩn đoán lỗi dữ liệu xuyên boundary

| Triệu chứng | Khả năng cao | Bằng chứng cần xem |
|---|---|---|
| Laptop pass, CI lệch 7 giờ | Dùng system default zone hoặc parse local timestamp thiếu offset | Raw request, `ZoneId.systemDefault()`, DB session TimeZone, code conversion. |
| Hai request `02:30` trả cùng instant dù hai offset khác nhau | App bỏ offset khi parse hoặc dùng `LocalDateTime` | Wire input, Java type, row TIMESTAMPTZ, expected instants. |
| Ngày 29-03-2026 02:30 Berlin bị tự dịch thành 03:30 | Resolver tự chỉnh DST gap | ZoneRules và policy cho local time không tồn tại. |
| API trả `"BANK_TRANSFER"` thay `"bank_transfer"` | Enum mặc định serialize bằng `name()` | Jackson config, `@JsonValue`, actual response/event. |
| Consumer crash sau khi thêm enum mới | Không có compatibility policy/schema version | Event schema, consumer enum parser, DLQ/retry logs. |
| HTTP 201 nhưng DB amount là 1234.51 | Làm tròn/calculate sai hoặc precision issue | Request decimal string, BigDecimal operations, SQL NUMERIC, rounding rules. |
| Response amount từ `"1.20"` thành `1.2` | DTO/serializer đổi string sang JSON number | JSON node type, serializer, contract tests. |
| PostgreSQL báo numeric field overflow | Giá trị vượt `NUMERIC(p,s)` hoặc validation bỏ sót | Precision/scale, actual parameter, SQLState. |
| Query timestamp trả offset khác sau khi đổi DB TimeZone | `TIMESTAMPTZ` hiển thị theo session, không hẳn instant sai | Compare `Instant`, không so raw formatted text khi contract không yêu cầu. |
| Test pass nhưng Kafka event có amount sai | Chỉ assert HTTP/DB, bỏ qua event serializer | Outbox payload, topic/key/event, consumer result. |
| Test chỉ chạy trên một timezone | Fixture không có case DST/offset và CI chạy cùng cấu hình | Test matrix và explicit date/zone inputs. |

### Trình tự điều tra thực tế

1. Giữ **raw JSON request/event** đã làm sạch và DB schema/migration version.
2. Xác minh wire type (string vs number), enum code và date/time offset.
3. Xác minh parser tạo Java type nào, có dùng default zone/locale không.
4. Kiểm tra persistence qua PostgreSQL Testcontainers bằng query type-safe và compare semantic.
5. Nếu có Kafka/outbox, xem serialized payload thật và schema version.
6. Chỉ sau đó kết luận lỗi nằm ở contract, code chuyển đổi, database hay test probe.
7. Lưu một fixture tối thiểu có thể replay để chuyển thành regression test.

## 17. Bài thực hành: phát hiện ba regression qua cùng API

**Bối cảnh:** nhóm vừa refactor ứng dụng Spring Boot từ JDBC repository sang Spring Data, thay đổi tên enum trong code và thêm một consumer Kafka xử lý `OrderCreated`. Một số build CI xanh nhưng dữ liệu nghiệp vụ bị lệch.

### Nhiệm vụ A — Phát hiện sai múi giờ

**Given:** request `occurredAt = "2026-10-25T02:30:00+01:00"`.

**When:** POST tạo order qua HTTP thật.

**Then:** HTTP response có UTC instant `2026-10-25T01:30:00Z`; PostgreSQL `TIMESTAMPTZ` đọc về cùng instant; không được thành `2026-10-25T00:30:00Z`.

Hãy thêm case `+02:00` để chứng minh **cùng local clock 02:30 nhưng là hai instant khác nhau**. Nếu API nhận thêm `zoneId=Europe/Berlin`, giải thích chính sách offset/zone validation.

### Nhiệm vụ B — Bảo vệ enum khi refactor

**Given:** request `paymentMethod = "bank_transfer"`.

**When:** đổi Java enum identifier nội bộ nhưng giữ wire code.

**Then:** HTTP response, PostgreSQL và Kafka event vẫn chứa `"bank_transfer"`; consumer đời cũ theo contract vẫn parse được. Gửi thêm `"unknown_method"` và assert 400, không có row mới.

Giải thích vì sao chỉ kiểm tra `enum == PaymentMethod.BANK_TRANSFER` trong unit test chưa bảo vệ JSON wire format.

### Nhiệm vụ C — Bảo toàn decimal

**Given:** `amount = "1234.50"`, `currency = "USD"`.

**When:** tạo order và phát event.

**Then:** HTTP body có `amount` kiểu **string**, DB lưu `NUMERIC(14,2)` với value 1234.50, event JSON cũng có `"1234.50"`. Gửi `"1234.567"` và assert lỗi validation chứ không được âm thầm round thành `1234.57`.

### Mẫu bảng bằng chứng để nộp

| Boundary | Expected | Actual cần thu |
|---|---|---|
| HTTP request | Offset timestamp, lowercase enum, decimal string | Raw JSON đã che secret |
| Java/domain | `Instant`, `PaymentMethod`, `BigDecimal` | Giá trị đã parse, không dùng `double` |
| Database | `TIMESTAMPTZ` instant, `NUMERIC(14,2)`, wire code | JDBC readback trên Testcontainers |
| HTTP response | UTC `Z`, amount textual, enum stable | JsonNode type + exact text |
| Kafka event | Schema version, event time, wire enum, decimal string | Actual broker record/outbox payload |
| Negative path | 400 + không có side effect | HTTP error + row/outbox count |
| CI | Test case thực sự chạy, fixture độc lập | JUnit XML, requestId, DB image/migrations |

**Điều kiện hoàn thành:** ít nhất một test qua HTTP và PostgreSQL thật; các test negative không để dữ liệu rò; nếu kiểm tra Kafka thì dùng broker/probe thật hoặc ghi rõ những dependency được thay và giới hạn bằng chứng. Không được gọi một test với mock repository là “đã xác nhận NUMERIC của PostgreSQL”.

## 18. Checklist trước khi merge

- [ ] Mỗi trường ngày giờ được phân loại là instant, local date/time hay lịch theo zone?
- [ ] Wire contract của event timestamp có offset/zone rõ; không parse bằng default timezone?
- [ ] Nếu dùng `ZonedDateTime`, đã xem xét DST overlap/gap và resolver policy?
- [ ] PostgreSQL `TIMESTAMPTZ` được dùng khi cần lưu instant; không giả định nó giữ IANA zone?
- [ ] Test compare `Instant` sau readback thay vì chỉ so string format của SQL session?
- [ ] Đã kiểm tra precision timestamp nếu Java có nanoseconds nhưng PostgreSQL lưu microseconds?
- [ ] Enum có wire value công khai độc lập với `name()` và chính sách unknown value?
- [ ] JSON enum trong HTTP và event được kiểm tra như đúng wire code?
- [ ] Decimal tiền dùng `BigDecimal` thay vì `double` cho các phép tính cần chính xác?
- [ ] Có quy định decimal là JSON string, number hay minor units và test đúng kiểu?
- [ ] Precision/scale/rounding policy được công bố, có test tràn miền và input không hợp lệ?
- [ ] DB `NUMERIC(p,s)`, constraints và Java mapping được kiểm thử trên engine thật?
- [ ] Currency/đơn vị đi kèm amount và không giả định mọi currency có cùng scale?
- [ ] Negative tests assert HTTP 4xx **và** không có row/outbox/event trái hợp đồng?
- [ ] Fixture có requestId riêng, time/locale rõ, và cleanup sau side effect async?
- [ ] JUnit HTTP test không dựa vào rollback của transaction JUnit để dọn row server?
- [ ] Kafka/outbox event giữ schema version, time semantics, decimal và enum wire codes?
- [ ] CI chạy đủ test bắt buộc, không skip vì Docker hoặc filter Gradle/Maven?
- [ ] Khi fail, log đủ raw input đã làm sạch, DB state, schema version và correlation ID?

## 19. Câu hỏi tự kiểm tra

**1. `LocalDateTime` có xác định được chính xác một event trên toàn cầu không?** Không. Nó thiếu offset hoặc zone/resolver; cùng local timestamp có thể tương ứng nhiều instant hoặc không tương ứng instant nào ở vùng có DST.

**2. `+07:00` có đồng nghĩa `Asia/Ho_Chi_Minh` không?** Không. Offset là một độ lệch; zone là tập luật theo thời gian. Dù hai khái niệm có thể trùng tại một thời điểm, chúng không lưu cùng ý nghĩa.

**3. Tại sao hai chuỗi `02:30+02:00` và `01:30+01:00` có thể bằng nhau?** Vì cả hai quy đổi ra cùng `00:30Z` ngày 25-10-2026.

**4. Khi `Europe/Berlin` có giờ 02:30 bị lặp, chỉ có `LocalDateTime` đã đủ chưa?** Chưa. Cần offset cụ thể hoặc policy chọn lần nào.

**5. `TIMESTAMPTZ` có lưu `Europe/Berlin` không?** Không. Nó biểu diễn instant; nếu cần zone gốc, lưu zone ID riêng.

**6. Vì sao Java `Instant` có nanoseconds nhưng PostgreSQL test đọc lại khác giá trị?** PostgreSQL timestamp thường có precision microsecond, nên phải thống nhất precision/rounding/truncation trong contract.

**7. Vì sao đổi tên enum Java có thể làm API hỏng?** Nếu Jackson serialize `enum.name()`, wire value thay theo tên hằng. Gắn wire code rõ và test response/event.

**8. Nên luôn map enum không hiểu thành `UNKNOWN` không?** Không. Cần domain policy; yêu cầu thanh toán không hỗ trợ thường phải reject, còn consumer read model có thể có policy versioning/DLQ.

**9. `BigDecimal("1.20")` và `BigDecimal("1.2")` có bằng nhau không?** Về giá trị số học chúng bằng theo `compareTo`, nhưng khác `scale` và không bằng theo `equals`.

**10. Vì sao JSON `1234.50` không bảo đảm mọi client giữ đúng scale?** JSON number không bắt client lưu decimal arbitrary precision/scale; một số runtime chuyển thành binary floating point. Contract string/minor units hoặc decimal-aware parsing phải được xác định.

**11. `NUMERIC(14,2)` có phải cách validation duy nhất cho amount không?** Không. PostgreSQL có thể round giá trị nhập, còn API contract có thể yêu cầu reject quá hai chữ số phần lẻ trước khi insert.

**12. Vì sao test chỉ assert HTTP 201 chưa đủ cho bài này?** Nó chưa kiểm tra giá trị instant/enum/decimal đã lưu ở DB hoặc event serializer.

**13. Nếu HTTP test gắn `@Transactional`, row do server đã commit có tự rollback cùng test không?** Không trong mô hình real HTTP server xử lý ở luồng/transaction khác; cần cleanup hoặc isolation thích hợp.

**14. Khi có Kafka, làm sao kiểm tra time và amount không bị đổi?** Quan sát payload thực ở outbox/broker cùng schema version, so với HTTP/DB và kiểm tra consumer outcome theo event ID.

**15. Nguyên tắc quan trọng nhất của test dữ liệu xuyên ranh giới là gì?** Assert **ý nghĩa dữ liệu** ở từng boundary quan trọng, không chỉ kiểu Java hoặc status HTTP.

**Kết luận:** Ngày giờ, múi giờ, enum và số thập phân là những trường dễ gây regression “âm thầm” khi đi từ HTTP JSON qua Java/Spring, PostgreSQL và messaging. Hãy biểu diễn event time bằng instant rõ ràng, tách offset khỏi zone ID, quy định DST policy, dùng enum wire values ổn định và số tiền chính xác với BigDecimal/NUMERIC cùng scale/rounding contract. Bộ integration test đáng tin phải kiểm tra cả wire format, semantic conversion, persisted state và event payload, đồng thời quản lý fixture, transaction và CI để lỗi có thể tái hiện và không bị che bởi một HTTP status xanh.

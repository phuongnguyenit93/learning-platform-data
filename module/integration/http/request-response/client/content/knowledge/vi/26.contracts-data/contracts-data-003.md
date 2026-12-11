# Ngày giờ, múi giờ, độ chính xác số và enum không nhận diện

## 1. Vì sao HTTP 200 vẫn có thể tạo ra dữ liệu sai?

Giả sử Order Service sử dụng HTTP client để gọi Inventory và Pricing. Cả hai API đều trả `200 OK`, JSON hợp lệ, schema trông quen thuộc:

```json
{
  "orderId": "ord-8291",
  "createdAt": "2026-11-01T01:30:00-04:00",
  "deliveryDate": "2026-11-03",
  "amount": 9007199254740993,
  "taxRate": 0.075,
  "status": "ON_HOLD_FOR_REVIEW"
}
```

Nhưng một client triển khai vội có thể:

- Parse `createdAt` vào `LocalDateTime` và **bỏ mất offset**, khiến một instant thực tế biến thành giờ địa phương không có ngữ cảnh.
- Chuyển `deliveryDate` thành `Instant` tại UTC midnight dù đó là **ngày dân sự** theo lịch kinh doanh của một khu vực.
- Đưa `9007199254740993` qua JavaScript `Number` hoặc `double`, làm mất số nguyên chính xác.
- Dùng `double` cho tiền và so sánh bằng `==`, tích lũy sai số.
- Chuyển `0.075` thành phần trăm/đơn vị khác không được contract chỉ rõ.
- Deserialization thất bại vì client chưa biết `ON_HOLD_FOR_REVIEW`, hoặc nguy hiểm hơn: tự diễn dịch nó thành `APPROVED`.

Đó là **contract compatibility failure**, không phải TCP/TLS/HTTP status failure. Từ góc nhìn mạng request đã thành công; từ góc nhìn nghiệp vụ dữ liệu có thể sai hoặc bị từ chối xử lý. Một HTTP client tin cậy phải bảo toàn ngữ nghĩa dữ liệu tại ranh giới giữa các dịch vụ.

Bài thuộc chương **Hợp đồng và dữ liệu** trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**. Module hướng đến thiết kế HTTP client tin cậy: URI, headers, phương thức, phản hồi, xác thực, timeout, retry, quản lý kết nối và kiểm thử mạng bất thường; thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi và quan sát. Bài này tập trung vào hợp đồng JSON của **ngày giờ/múi giờ, số chính xác và enum mới/không nhận diện**.

Mục tiêu:

1. Chọn đúng kiểu `Instant`, `OffsetDateTime`, `ZonedDateTime`, `LocalDate`, `LocalDateTime` và `Duration` theo **ý nghĩa nghiệp vụ**.
2. Phân biệt UTC, offset, time-zone ID, giờ địa phương, DST và precision của timestamp.
3. Quy định format, đơn vị, giới hạn, cách làm tròn và cách bảo toàn số lớn/tiền khi qua JSON.
4. Hiểu vì sao `BigDecimal`/`BigInteger` khác `double`/`long` và JavaScript `Number`.
5. Xử lý enum chưa từng thấy với forward compatibility, nhưng **không suy ra quyền hoặc thực hiện side effect nguy hiểm**.
6. Áp dụng Jackson và HTTP client adapters mà không leak model của upstream vào domain.
7. Kiểm thử hợp đồng success/error/edge cases, versioning và hành vi khi schema phát triển.

> **Phạm vi:** Ví dụ dùng Java 17+, Jackson 2.x (phổ biến cùng Spring Framework 6/Spring Boot 3), Spring RestClient/WebClient và JDK HttpClient. API, default và module cần thiết có thể khác theo version; phải xác minh cấu hình ObjectMapper thực tế. Ví dụ về tiền, ngày thanh toán, timezone và policy enum là **hợp đồng minh họa**, không phải quy tắc áp dụng cho mọi nghiệp vụ.

## 2. Phân biệt JSON syntax với ý nghĩa của field

JSON chỉ có các dạng giá trị cơ bản như **string, number, boolean, null, object và array**. JSON không có một primitive “datetime”, “money” hoặc “enum”.

```json
{
  "at": "2026-12-11T08:45:31.123+07:00",
  "date": "2026-12-11",
  "value": 12.50,
  "status": "PENDING"
}
```

Để hiểu đúng, cần **contract** nói rõ:

| Field | Kiểu JSON | Thông tin contract phải nêu |
| --- | --- | --- |
| `at` | String | Instant hay wall time? Offset/time zone? ISO 8601/RFC 3339? Precision? |
| `date` | String | Local date theo lịch nào, timezone nào quyết định? |
| `value` | Number | Đơn vị/scale/range/rounding; decimal hay integer? |
| `status` | String | Danh sách known values, unknown handling, security implications |
| `quantity` | Number | Nguyên, có âm được không, giới hạn bao nhiêu? |
| `windowMinutes` | Number | Đơn vị phút, integer, bounds; có dùng ISO duration không? |

Một JSON parser có thể đọc `12.50` và `12.5` thành cùng số toán học, nhưng trong tài chính `scale` có thể mang ý nghĩa hiển thị/làm tròn. Tương tự, `2026-12-11T08:45:31` thiếu offset không thể suy ngay là UTC.

### 2.1. Ba tầng cần tách

```mermaid
flowchart LR
    A["HTTP JSON payload"] --> B["Wire DTO + strict parsing"]
    B --> C["Validation + semantic mapping"]
    C --> D["Domain model"]
    D --> E["Business decision"]
```

- **Wire DTO** thể hiện hợp đồng của dịch vụ bên ngoài, có thể chứa giá trị chưa biết.
- **Validation/mapping** kiểm tra đúng format, timezone, number range, enum semantics.
- **Domain** giữ invariants và trạng thái được phép xử lý; không copy mọi field raw từ upstream vào quyết định nghiệp vụ.

## 3. Các loại thời gian: chọn kiểu theo câu hỏi đang hỏi

Java `java.time` cung cấp các kiểu có ngữ nghĩa khác nhau:

| Java type | Đại diện cho | Ví dụ | Cần lưu ý |
| --- | --- | --- | --- |
| `Instant` | Điểm thời gian trên UTC timeline | `2026-12-11T01:45:31Z` | Không chứa original zone ID |
| `OffsetDateTime` | Ngày giờ với UTC offset cố định | `2026-12-11T08:45:31+07:00` | Offset **không phải** time zone |
| `ZonedDateTime` | Ngày giờ + `ZoneId` và rules | Asia/Ho_Chi_Minh | Zone rules/DST có thể thay theo tzdb |
| `LocalDate` | Ngày trên lịch, không có giờ/zone | `2026-12-11` | Phù hợp sinh nhật, ngày giao hàng |
| `LocalTime` | Giờ trong ngày, không có ngày/zone | `09:00:00` | Không xác định một instant |
| `LocalDateTime` | Wall-clock date/time, không offset/zone | `2026-12-11T08:45:31` | Không xác định UTC instant |
| `Duration` | Khoảng thời gian theo seconds/nanos | `PT15M` | Khác lịch tháng/ngày `Period` |
| `Period` | Khoảng lịch theo năm/tháng/ngày | `P1M` | Tháng dài khác nhau |

**Đừng chọn `LocalDateTime` chỉ vì JSON field có chữ `time`.** Xác định field là **event đã xảy ra**, **giờ dự kiến theo địa phương** hay **ngày trên lịch**.

### 3.1. Quy tắc chọn type thực tế

| Câu hỏi nghiệp vụ | Type thường phù hợp | Wire contract gợi ý |
| --- | --- | --- |
| Thanh toán hoàn tất vào **thời điểm nào**? | `Instant` | Offset-aware RFC 3339 timestamp |
| API trả thời gian cùng offset ban đầu? | `OffsetDateTime` | RFC 3339 với `Z` hoặc `+HH:MM` |
| Lịch họp 09:00 ở Paris theo múi giờ khu vực? | `LocalDateTime` + `ZoneId` hoặc `ZonedDateTime` | Local date-time + IANA time zone ID |
| Ngày nghỉ/đến hạn theo lịch doanh nghiệp? | `LocalDate` và zone rule riêng | `YYYY-MM-DD` + business zone contract |
| Hết hạn sau 30 giây? | `Duration` | ISO duration hoặc integer seconds có đơn vị |
| Gia hạn một tháng dương lịch? | `Period` | Calendar rules riêng; không quy đổi mặc định thành 30 ngày |

## 4. UTC, offset và time-zone ID là ba khái niệm khác nhau

**UTC** là chuẩn tham chiếu timeline. **Offset** như `+07:00` là độ lệch số học so với UTC tại một thời điểm. **Time zone** như `Europe/Paris` là tập các quy tắc về offset qua lịch sử/tương lai, bao gồm DST ở nơi áp dụng.

```text
2026-12-11T08:45:31+07:00
  -> cùng instant với 2026-12-11T01:45:31Z

Asia/Ho_Chi_Minh
  -> ZoneId, cho biết quy tắc lịch sử/địa phương

+07:00
  -> Chỉ offset tại một thời điểm,
     không mô tả quy tắc zone trong tương lai.
```

### 4.1. Ví dụ Java: hai biểu diễn, một instant

```java
import java.time.Instant;
import java.time.OffsetDateTime;

OffsetDateTime local =
        OffsetDateTime.parse("2026-12-11T08:45:31+07:00");
Instant utc = Instant.parse("2026-12-11T01:45:31Z");

assert local.toInstant().equals(utc);
```

Khi so sánh thời điểm hai sự kiện, dùng `Instant`/timeline; khi hiển thị giờ cho người dùng, chuyển sang zone theo ngữ cảnh. **Không so raw string timestamp** để xác định thứ tự nếu các string có offsets/format khác nhau.

### 4.2. Offset không đủ cho lịch hẹn tương lai

Một lịch lặp lúc `09:00` tại `Europe/Paris` không thể được mô tả lâu dài chỉ bằng offset `+01:00`: Paris có thể chuyển sang `+02:00` theo DST. Giữ `ZoneId` nếu cần tính giờ địa phương trong tương lai.

### 4.3. Không áp timezone máy chủ làm mặc định ngầm

Code chạy ở laptop, container hoặc datacenter khác nhau có thể có default zone khác. Một phép parse/convert sử dụng `ZoneId.systemDefault()` sẽ tạo kết quả phụ thuộc deployment.

**Quy tắc:** Thời điểm đã biết → `Instant`; lịch theo khu vực → zone cấu hình tường minh; field thiếu zone → contract phải nói rõ xử lý, không “đoán bằng timezone server”.

## 5. Format timestamp: ISO 8601, RFC 3339 và những giới hạn

Các hợp đồng HTTP/JSON phổ biến dùng chuỗi timestamp dạng RFC 3339 hoặc profile ISO 8601:

```text
2026-12-11T01:45:31Z
2026-12-11T08:45:31+07:00
2026-12-11T01:45:31.123456Z
```

Một contract tốt chỉ rõ:

1. Field có **bắt buộc offset** không?
2. Có chấp nhận `Z` (UTC) và `+HH:MM` không?
3. Có yêu cầu seconds hoặc fractional seconds không?
4. Cho tối đa bao nhiêu fractional digits?
5. Có chấp nhận leap second `23:59:60` không? Parser hỗ trợ thế nào?
6. Khi gửi ra, chuẩn hóa thành UTC `Z` hay giữ original offset?
7. Có giới hạn khoảng ngày hợp lệ theo domain không?
8. Client có dùng parser strict hay cố parse nhiều format theo heuristics?

`RFC 3339` là một profile của định dạng ngày giờ, nhưng **không đồng nghĩa Java `Instant.parse` chấp nhận mọi chuỗi** mà upstream gọi là ISO 8601. Phải test đúng examples do provider phát hành.

### 5.1. Những chuỗi dễ bị diễn dịch sai

| Giá trị | Vấn đề |
| --- | --- |
| `2026-12-11T08:45:31` | Không offset/zone; chưa phải một instant |
| `2026-12-11 08:45:31` | Dấu cách thay `T`; format cần thỏa thuận |
| `2026-12-11T08:45:31Z` | UTC instant rõ ràng |
| `2026-12-11T08:45:31+07:00` | Offset rõ ràng |
| `2026-02-30` | Ngày không tồn tại |
| `2026-12-11T24:00:00Z` | Quy tắc 24:00 phụ thuộc parser/profile |
| `2026-12-11T08:45:31.123456789123Z` | Precision vượt nanoseconds của `java.time` |
| `2026-12-11T08:45:31+07:00[Asia/Ho_Chi_Minh]` | Java zoned form; **không phải** RFC 3339 thuần |

**Fail-fast khi format không đúng contract** thường an toàn hơn “sửa” string rồi thử parse theo nhiều kiểu, đặc biệt cho payment, expiry và security decisions.

## 6. Quy tắc cho timestamp trong outbound HTTP DTO

Đối với sự kiện có thời điểm tuyệt đối, có thể chọn:

```json
{
  "eventId": "evt-42",
  "occurredAt": "2026-12-11T01:45:31.123Z"
}
```

Domain dùng `Instant`; adapter parse chuỗi với offset hợp lệ và normalize về UTC:

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;

public final class TemporalContract {
    private TemporalContract() {}

    public static Instant parseOccurredAt(String wireValue) {
        if (wireValue == null || wireValue.length() > 64) {
            throw new IllegalArgumentException(
                    "occurredAt missing or too long");
        }
        try {
            return OffsetDateTime.parse(wireValue).toInstant();
        } catch (DateTimeParseException error) {
            throw new IllegalArgumentException(
                    "occurredAt must include offset", error);
        }
    }
}
```

Đây là parser cơ bản với `OffsetDateTime`: production còn cần validate format/precision/range theo contract, không log raw string nếu upstream có thể chứa dữ liệu không tin cậy. `DateTimeParseException` có thể giữ original input trong message; **không log cause message nguyên dạng**.

### 6.1. Không ép LocalDate vào Instant khi chưa chọn zone

Ngày `2026-12-11` có thể là ngày sinh, ngày giao hàng hoặc ngày hết hạn hợp đồng theo giờ địa phương. Không mặc định gọi `LocalDate.atStartOfDay(ZoneOffset.UTC)` rồi tuyên bố đó là “cùng dữ liệu”. Nếu cần chuyển, phải có **business zone** và quy tắc DST, cutoff, inclusive/exclusive.

## 7. Daylight Saving Time: giờ không tồn tại và giờ trùng

Ở các vùng có DST, một `LocalDateTime` có thể:

- **Gap:** Giờ trên đồng hồ bị bỏ qua khi tăng offset.
- **Overlap:** Một giờ xuất hiện hai lần khi giảm offset.

Ví dụ minh họa theo quy tắc `America/New_York` ở năm 2026:

```text
2026-03-08 02:30 local
  -> Không tồn tại tại New York (spring-forward gap).

2026-11-01 01:30 local
  -> Có thể tương ứng 2 instants khác nhau
     (fall-back overlap, -04:00 và -05:00).
```

Chọn `atZone(...)` rồi mặc định chấp nhận mọi `LocalDateTime` có thể gây điều chỉnh im lặng: Java có thể dời giờ gap và chọn offset mặc định trong overlap theo rules.

### 7.1. Phát hiện gap và overlap bằng ZoneRules

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.zone.ZoneRules;
import java.util.List;

ZoneId newYork = ZoneId.of("America/New_York");
ZoneRules rules = newYork.getRules();

LocalDateTime gap = LocalDateTime.of(2026, 3, 8, 2, 30);
List<ZoneOffset> gapOffsets = rules.getValidOffsets(gap);
assert gapOffsets.isEmpty();

LocalDateTime overlap = LocalDateTime.of(
        2026, 11, 1, 1, 30);
List<ZoneOffset> overlapOffsets =
        rules.getValidOffsets(overlap);
assert overlapOffsets.size() == 2;
```

Hành vi business phải được xác định:

- **Gap:** Từ chối giờ không tồn tại, hoặc dời theo quy tắc sản phẩm đã phê duyệt.
- **Overlap:** Yêu cầu offset cụ thể, hoặc chọn earlier/later offset theo contract.
- **Recurring schedule:** Lưu wall time + ZoneId và quy tắc xảy ra ở DST, không lưu mãi một offset cố định.

### 7.2. Tzdb cũng có phiên bản

Các chính phủ có thể đổi quy tắc DST/timezone. Runtime dùng một phiên bản timezone database (`tzdb`). Hai dịch vụ chạy JDK/tzdb khác nhau có thể tính lịch tương lai khác nhau. Với lịch hẹn quan trọng, cần cập nhật tzdb/JDK có kiểm soát, lưu zone ID và kiểm thử các năm/lịch liên quan.

## 8. Epoch seconds, milliseconds, microseconds: cùng số khác thời điểm

Một field kiểu number như `timestamp: 1700000000` không thể tự diễn giải chắc chắn. Các API dùng nhiều đơn vị:

| Dạng | Đơn vị | Ví dụ minh họa |
| --- | --- | --- |
| Unix epoch seconds | Giây từ Unix epoch | `1700000000` |
| Epoch milliseconds | Mili giây | `1700000000000` |
| Epoch microseconds | Micro giây | `1700000000000000` |
| Epoch nanoseconds | Nano giây | `1700000000000000000` |

Không đoán đơn vị bằng cách đếm chữ số: giá trị gần epoch, test fixtures, số âm hoặc ngày xa tương lai có thể phá heuristic. **Contract phải nêu rõ đơn vị, integer range và độ chính xác**.

### 8.1. Chuyển milli/second trong Java

```java
import java.time.Instant;

Instant fromSeconds =
        Instant.ofEpochSecond(1_700_000_000L);
Instant fromMillis =
        Instant.ofEpochMilli(1_700_000_000_000L);

assert fromSeconds.equals(fromMillis);
```

### 8.2. Microseconds không phải milliseconds

```java
long micros = 1_700_000_000_123_456L;
long seconds = Math.floorDiv(micros, 1_000_000L);
long microRemainder = Math.floorMod(
        micros, 1_000_000L);

Instant time = Instant.ofEpochSecond(
        seconds, microRemainder * 1_000L);
```

Dùng `Math.floorDiv`/`floorMod` giúp xử lý đúng giá trị âm trước 1970; chia/cắt theo `/` và `%` có thể làm sai ý nghĩa remainder khi timestamp âm. Nếu JSON number vượt `long`, parse `BigInteger` rồi validate range thay vì overflow ngầm.

### 8.3. Bảo toàn precision qua chuỗi

`Instant` hỗ trợ nanosecond precision trong Java, nhưng backend database, message broker, tracing instrumentation có thể chỉ giữ micro/milli seconds. Nếu contract yêu cầu microseconds, cần nêu **rounding/truncation policy**, tránh đọc nano rồi ghi milli mất dữ liệu mà không biết. Định dạng fractional seconds nên được test ở 0/3/6/9 chữ số.

## 9. Rounding thời gian, cutoff và khoảng thời gian nửa mở

Nhiều bug xuất hiện không ở parser mà ở phép so sánh. Giả sử Inventory reservation hết hạn tại `2026-12-11T01:45:31.125Z`. Nếu client truncate xuống milli/second trước khi so `now >= expiresAt`, kết quả ranh giới có thể đổi.

### 9.1. Quy ước inclusive/exclusive

Với khoảng `[start, end)`:

```text
start <= eventTime < end

Ví dụ:
  start = 09:00
  end   = 10:00

09:00:00.000 -> thuộc khoảng
09:59:59.999 -> thuộc khoảng
10:00:00.000 -> không thuộc khoảng
```

Khoảng nửa mở thường giảm lỗi “thời điểm cuối ngày 23:59:59.999” vì precision mỗi hệ thống khác nhau. Contract cần thống nhất inclusive/exclusive; không tự thay thế theo thói quen.

### 9.2. “Cuối ngày” phụ thuộc zone và DST

Không tạo `23:59:59.999999999` như một mốc chung. Khi cần tất cả sự kiện của một ngày theo zone:

```java
import java.time.*;

ZoneId zone = ZoneId.of("Europe/Paris");
LocalDate date = LocalDate.of(2026, 3, 29);

Instant start = date.atStartOfDay(zone).toInstant();
Instant end = date.plusDays(1)
        .atStartOfDay(zone).toInstant();

// Khoảng [start, end) có thể không đúng 24 giờ
// trên ngày chuyển DST.
Duration elapsed = Duration.between(start, end);
```

Đối với một zone có DST, **một ngày theo lịch có thể dài 23 hoặc 25 giờ**. Không mặc định `LocalDate.plusDays(1)` tương đương cộng `Duration.ofDays(1)` trên timeline.

### 9.3. Clock skew và expiry

`expiresAt` từ upstream có thể chịu clock skew giữa hệ thống, delay mạng và cache. Token/cached resource expiry cần safety skew/deadline theo contract. Không tự cộng hoặc trừ “5 phút” vào tất cả timestamps; policy phải được cấu hình theo loại dữ liệu và độ tin cậy clock. Không dùng thời gian nhận response làm thay thế cho timestamp nghiệp vụ phát sinh ở upstream.

## 10. Jackson + java.time: cấu hình ObjectMapper có chủ đích

Với Jackson 2.x, module `jackson-datatype-jsr310` hỗ trợ `java.time`. Một ObjectMapper riêng cho upstream có thể là:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

JsonMapper mapper = JsonMapper.builder()
        .addModule(new JavaTimeModule())
        .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
        .disable(DeserializationFeature.ADJUST_DATES_TO_CONTEXT_TIME_ZONE)
        .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
        .build();
```

**Ý nghĩa:**

- `JavaTimeModule` hỗ trợ các kiểu `Instant`/`OffsetDateTime`/`LocalDate` v.v.
- Tắt `WRITE_DATES_AS_TIMESTAMPS` để serialization dùng dạng text theo các serializer của module thay vì số timestamp/array tùy type.
- Tắt `ADJUST_DATES_TO_CONTEXT_TIME_ZONE` tránh deserialization tự điều chỉnh offset-aware types theo mapper context khi không mong muốn.
- `FAIL_ON_TRAILING_TOKENS` không chấp nhận JSON object hợp lệ rồi còn dữ liệu bất thường theo sau.

Không xem những flags này là **đủ để enforce RFC 3339, precision, domain range và mọi invariants**. Cần validation và custom deserializer nếu API chỉ chấp nhận profile hẹp. Trên Jackson/Boot khác version, behavior phải được xác minh bằng tests.

### 10.1. Jackson DTO có kiểu thời gian

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;

public record ShipmentWireDto(
        String shipmentId,
        Instant createdAt,
        LocalDate promisedDate,
        OffsetDateTime lastUpdatedAt) {}
```

`createdAt` là instant; `promisedDate` là ngày lịch; `lastUpdatedAt` còn giữ original offset nếu contract cần. Mapping sang domain nên kiểm required fields và range, không để `null` đi sâu vào use case.

### 10.2. Không cấu hình ObjectMapper toàn cục chỉ để sửa một upstream

Một service có thể gọi Vendor A dùng ISO timestamp và Vendor B dùng epoch milliseconds. Thay shared ObjectMapper để chấp nhận mọi timestamp có thể khiến API nội bộ trở nên lỏng lẻo và đổi serializer ngầm. Ưu tiên `ObjectReader`/`ObjectMapper` hoặc module/config riêng theo integration boundary, có shared policy rõ ràng nếu thực sự muốn dùng chung.

### 10.3. String date trong JSON không đủ để suy zone

Nếu upstream gửi:

```json
{"shippedAt":"2026-12-11T08:45:31"}
```

Client **không được tự gắn `ZoneId.systemDefault()`** để có `Instant`. Hoặc hợp đồng phải chỉ rõ business zone và DST policy, hoặc coi là invalid nếu field thực sự biểu diễn một event instant.

## 11. Độ chính xác số: tiền khác số đo

Giả sử Pricing API trả:

```json
{
  "currency": "VND",
  "unitPrice": 199.99,
  "quantity": 3,
  "taxRate": 0.075
}
```

Trước khi chọn Java type, cần phân biệt:

| Field | Ý nghĩa | Vấn đề cần giải quyết |
| --- | --- | --- |
| `unitPrice` | Giá đơn vị theo một currency | Precision/scale/currency minor units |
| `quantity` | Số lượng | Integer hay decimal? Min/max? |
| `taxRate` | Tỷ lệ, ví dụ 0.075 = 7.5% | Đơn vị, scale, rounding |
| `total` | Số tiền phải trả | Ai tính? Tính trước/sau tax? |
| `discountPercent` | Phần trăm hay tỷ lệ thập phân | Không nhầm 15 với 0.15 |

**Số đúng về mặt cú pháp nhưng sai đơn vị vẫn là bug hợp đồng.** Việc dùng `BigDecimal` không tự giải quyết nhầm VND/USD, tiền đơn vị chính/phụ, tax inclusive/exclusive hoặc rounding.

## 12. Vì sao không dùng double cho tiền?

IEEE 754 binary floating-point không biểu diễn chính xác nhiều số thập phân đơn giản như `0.1` và `0.2`:

```java
double a = 0.1;
double b = 0.2;
System.out.println(a + b == 0.3); // false
```

`BigDecimal` lưu một giá trị thập phân bằng unscaled integer và scale, thích hợp khi business contract cần decimal arithmetic chính xác:

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("0.10");
BigDecimal b = new BigDecimal("0.20");
BigDecimal sum = a.add(b);

assert sum.compareTo(new BigDecimal("0.30")) == 0;
```

**Đừng tạo BigDecimal từ double constructor:**

```java
BigDecimal wrong = new BigDecimal(0.1);
BigDecimal preferred = new BigDecimal("0.1");

// BigDecimal.valueOf(0.1) dùng biểu diễn decimal
// từ Double.toString, thường tốt hơn new BigDecimal(double).
BigDecimal alternative = BigDecimal.valueOf(0.1);
```

`BigDecimal.valueOf(double)` vẫn bắt đầu từ một `double` có thể đã mất thông tin nếu dữ liệu nguồn đã bị làm tròn; **tốt nhất nhận decimal trực tiếp từ JSON numeric token hoặc chuỗi decimal được contract xác định**, tránh convert qua `double`.

### 12.1. equals khác compareTo

```java
BigDecimal x = new BigDecimal("2.0");
BigDecimal y = new BigDecimal("2.00");

assert x.compareTo(y) == 0;
assert !x.equals(y);
```

`equals` xét cả scale; `compareTo` xét giá trị số. Khi kiểm bất biến tiền tệ, dùng quy tắc so sánh đã thống nhất và **normalize scale** tại boundary nếu hợp đồng yêu cầu. Đừng tự `stripTrailingZeros` nếu format/scale có ý nghĩa nghiệp vụ.

### 12.2. BigDecimal không tự bảo đảm giá hợp lệ

Một `BigDecimal` có thể rất lớn, âm, hoặc có scale quá cao. Validate:

- Giá trị tối thiểu/tối đa.
- `scale`/precision tối đa.
- Currency tương ứng.
- Quy tắc rounding/quantization được chấp thuận.
- Khả năng overflow khi chuyển sang `long` hoặc database numeric type.
- Giá trị thiếu/null khác 0.

## 13. Rounding: phải thống nhất ở đúng bước nghiệp vụ

Ví dụ giá nhân số lượng:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal price = new BigDecimal("19.995");
BigDecimal quantity = new BigDecimal("3");
BigDecimal unrounded = price.multiply(quantity);

BigDecimal payable = unrounded.setScale(
        2, RoundingMode.HALF_UP);

System.out.println(payable.toPlainString()); // 59.99
```

Ở ví dụ này `19.995 * 3 = 59.985`, làm tròn 2 decimal places theo `HALF_UP` → `59.99`. Đây chỉ là **policy minh họa**: nhiều thị trường, đơn vị tiền, tax rules hoặc payment provider dùng `HALF_EVEN`, tính rounding theo từng dòng hoặc tổng cuối.

### 13.1. Một giao dịch có thể có nhiều điểm làm tròn

So sánh:

```text
Phương án A:
  round(unit price) * quantity

Phương án B:
  round(unit price * quantity)

Phương án C:
  compute tax per line, round each line, then sum

Phương án D:
  sum raw line amounts, apply tax, round once at invoice
```

Không có phương án mặc định đúng cho mọi quốc gia/contract. Pricing, Order, Payment và Ledger phải đồng thuận **thuật toán, thứ tự phép toán, precision trung gian và rounding mode**, có golden test cases.

### 13.2. Phép chia BigDecimal cần scale hoặc MathContext

`BigDecimal.ONE.divide(new BigDecimal("3"))` có thể ném `ArithmeticException` vì decimal lặp vô hạn. Phải xác định `scale` và `RoundingMode`:

```java
BigDecimal third = BigDecimal.ONE.divide(
        new BigDecimal("3"),
        8,
        RoundingMode.HALF_EVEN);
```

Đừng catch `ArithmeticException` rồi silently trả 0; đó là làm thay đổi nghiệp vụ và có thể gây mất tiền.

## 14. JSON number qua JavaScript: giới hạn số nguyên an toàn

JSON syntax không có upper bound cố định cho integer, nhưng JavaScript `Number` dùng IEEE-754 double; chỉ bảo toàn chính xác mọi số nguyên trong khoảng `[-(2^53-1), 2^53-1]`.

```text
MAX_SAFE_INTEGER = 9007199254740991

9007199254740993
  -> có thể bị làm tròn khi đi qua JavaScript Number
  -> hai IDs/amounts khác nhau có thể thành cùng giá trị
```

Nếu backend phát IDs/số đếm cực lớn mà dữ liệu đi qua browser, Node, API gateway dùng JSON parser số dạng double, nên cân nhắc **string encoding cho integer** hoặc giao thức có numeric representation thích hợp:

```json
{
  "transactionId": "9007199254740993",
  "sequenceNumber": "18446744073709551615"
}
```

**Không tự đổi từ number sang string mà không version/contract change.** Phải quy định `pattern`, range, sign, leading zeros và parsing semantics. `long` Java có range giới hạn; `BigInteger` dùng cho integer lớn hơn khi cần.

### 14.1. ID không phải quantity

ID thường **không cần arithmetic**. Dùng string nếu provider định nghĩa nó là opaque identifier, ngay cả khi chỉ gồm chữ số. Không sort theo numeric value trừ khi contract nói rõ.

### 14.2. Giá trị decimal qua intermediary

Một Java client deserialize JSON numeric token trực tiếp vào `BigDecimal` có thể giữ decimal theo lexical representation. Nhưng nếu một intermediary đã parse → `double` → serialize lại, precision đã mất trước khi đến Java. Contract testing cần kiểm **toàn tuyến**, không chỉ final deserializer.

## 15. BigDecimal và JSON serialization bằng Jackson

DTO dùng `BigDecimal`:

```java
import java.math.BigDecimal;

public record PriceWireDto(
        String currency,
        BigDecimal unitPrice,
        BigDecimal taxRate,
        int quantity) {}
```

Khi Jackson đọc một field khai báo `BigDecimal`, có thể parse JSON number trực tiếp sang decimal mà không qua Java `double`:

```java
String json = """
        {
          "currency": "USD",
          "unitPrice": 19.995,
          "taxRate": 0.075,
          "quantity": 3
        }
        """;

PriceWireDto dto =
        mapper.readValue(json, PriceWireDto.class);
assert dto.unitPrice().compareTo(
        new BigDecimal("19.995")) == 0;
```

Nếu parse vào `Map<String,Object>` hoặc `JsonNode` rồi tự cast, hành vi phụ thuộc mapper configuration và type của node; đừng giả mọi untyped number đều thành `BigDecimal`. Với Jackson 2.x có thể cấu hình:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;

mapper.enable(
        DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);
mapper.enable(
        DeserializationFeature.USE_BIG_INTEGER_FOR_INTS);
```

Những flags hỗ trợ **untyped** floating/integer values, nhưng không thay type khai báo của mọi DTO, không sửa số đã bị intermediary làm tròn, và có thể ảnh hưởng memory/performance. Ưu tiên **strongly typed wire DTOs** hơn parse mọi dữ liệu sang `Object`/map rồi ép kiểu thủ công.

### 15.1. Serialization representation và exponent notation

`1E+3` và `1000` có cùng giá trị toán học nhưng khác lexical representation. Một API có thể chấp nhận scientific notation, API khác chỉ chấp nhận decimal text. Jackson có hỗ trợ cấu hình cách serialize BigDecimal dưới dạng plain string/numeric text theo version; **phải test wire JSON output đúng contract**, không coi `toString` là canonical money format.

Không áp `BigDecimal.setScale(2)` cho mọi currency: VND/JPY/USD/KWD và các sản phẩm tài chính có minor-unit/precision requirements khác nhau. Currency và amount phải đi cùng nhau trong domain.

## 16. Biểu diễn tiền: decimal major units hay integer minor units?

Hai contract phổ biến:

```json
{
  "currency": "USD",
  "amount": "19.99"
}
```

và:

```json
{
  "currency": "USD",
  "amountMinor": 1999
}
```

**Không có lựa chọn đúng chung:**

- Decimal string tránh mất precision qua JS Number, nhưng client phải parse theo định dạng bất biến, không theo locale.
- Integer minor units dễ kiểm đúng tổng số cents cho currency có minor unit rõ, nhưng cần biết scale theo currency/contract và integer range.
- JSON number decimal có thể được typed `BigDecimal` đọc chính xác trong Java nhưng intermediary dùng binary floating point vẫn có rủi ro.
- Có currency/product dùng fractional minor units, rounding đặc biệt hoặc không trùng mặc định `Currency.getDefaultFractionDigits()`.

Một contract cần nêu amount có bao gồm tax hay không, currency code nào hợp lệ, thang đo, min/max, rounding và đơn vị chuyển đổi. Không dùng `float`/`double` để làm nguồn sự thật cho ledger/payment settlement.

### 16.1. Convert số tiền với exact validation

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal usd = new BigDecimal("19.99");
BigDecimal cents = usd.movePointRight(2);

// Ném ArithmeticException nếu giá trị không có số cents nguyên.
long minor = cents.longValueExact();
assert minor == 1999L;
```

`longValueExact` giúp phát hiện fractional loss hoặc overflow, không silently truncate như `longValue`. Chỉ nhân `10^2` khi currency/contract thật sự quy định **2 decimal places**.

## 17. Enum trong JSON: server có thể tiến hóa nhanh hơn client

Một API response ban đầu:

```json
{
  "orderId": "ord-42",
  "status": "PENDING"
}
```

Client Java có enum:

```java
public enum RemoteOrderStatus {
    PENDING,
    CONFIRMED,
    CANCELLED
}
```

Sau một rollout độc lập, upstream bổ sung `ON_HOLD_FOR_REVIEW`. JSON vẫn hoàn toàn hợp lệ và HTTP status là 200, nhưng Jackson mặc định khi đọc enum không có hằng tương ứng thường ném `InvalidFormatException`/mapping exception.

### 17.1. Unknown enum khác missing enum

| JSON | Ngữ nghĩa | Hành vi cần xác định |
| --- | --- | --- |
| `"status": "PENDING"` | Known value | Map theo contract |
| `"status": "ON_HOLD_FOR_REVIEW"` | New/unknown value | Preserve/unknown/fail theo loại field |
| `"status": null` | Explicit null | Không được lẫn unknown |
| Không có `status` | Field missing | Có thể là breaking contract |
| `"status": ""` | Empty string | Có thể invalid |
| `"status": 3` | Wrong JSON type | Không tự coi là ordinal |
| `"status": "pending"` | Case khác | Không tự uppercase nếu contract case-sensitive |

**Tolerant với giá trị mới không đồng nghĩa tolerant với mọi malformed value.** Một client có thể giữ raw string unknown nhưng vẫn từ chối null, empty, numeric hoặc ký tự không hợp lệ.

## 18. Ba chiến lược xử lý enum không nhận diện

| Chiến lược | Khi phù hợp | Mặt trái |
| --- | --- | --- |
| **Fail fast** | Payment, authorization, state machine quan trọng | Upstream thêm status hợp lệ có thể làm client cũ không dùng được |
| **Map sang `UNKNOWN`** | Display, analytics không quyết định business action | Mất raw value, khó phân biệt nhiều trạng thái |
| **Preserve raw unknown string** | Integration boundary cần forward compatibility + diagnostics | Domain phải buộc xử lý nhánh unknown đúng cách |

**Không có một fallback chuẩn cho mọi enum.** Chọn policy dựa trên ý nghĩa của field, đặc biệt nếu status điều khiển xuất hàng, hoàn tiền, xác thực hay cấp quyền.

### 18.1. Enum chỉ dùng để hiển thị

Với `deliveryBadge` mang ý nghĩa trình bày, unknown có thể hiển thị “Trạng thái khác” và lưu raw code ở wire DTO để chẩn đoán theo policy.

### 18.2. Enum điều khiển side effect

Với `paymentState`, unknown phải **dừng hành động đòi hỏi hiểu đầy đủ trạng thái**: không coi unknown là `PAID`, `REFUNDED` hoặc `FAILED`. Có thể trả trạng thái “cần đối soát” và chủ động hỏi upstream bằng endpoint hỗ trợ, thay vì đoán.

### 18.3. Enum liên quan đến phân quyền

Với `permission`/`riskDecision`/`entitlement`, unknown phải **fail closed** và audit theo security policy. Không map unknown thành quyền mặc định cao, cũng không chuyển sang identity/scope khác để “làm cho request chạy”.

## 19. Jackson @JsonEnumDefaultValue: dùng khi fallback thật sự hợp lý

Jackson 2.x có annotation `@JsonEnumDefaultValue` và deserialization feature `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE`:

```java
import com.fasterxml.jackson.annotation.JsonEnumDefaultValue;

public enum DisplayShipmentBadge {
    NORMAL,
    DELAYED,
    DELIVERED,

    @JsonEnumDefaultValue
    UNKNOWN
}
```

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.json.JsonMapper;

JsonMapper badgeMapper = JsonMapper.builder()
        .enable(
                DeserializationFeature
                        .READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE)
        .build();

record BadgeWireDto(DisplayShipmentBadge badge) {}

BadgeWireDto dto = badgeMapper.readValue(
        "{\"badge\":\"CUSTOMS_HOLD\"}",
        BadgeWireDto.class);

assert dto.badge() == DisplayShipmentBadge.UNKNOWN;
```

**Giới hạn:**

1. Annotation cần kết hợp feature mới có tác dụng như mong muốn; không chỉ gắn `@JsonEnumDefaultValue`.
2. Fallback `UNKNOWN` làm mất giá trị raw `CUSTOMS_HOLD`.
3. Nếu feature bật trên một ObjectMapper dùng chung, **mọi enum có default value phù hợp** có thể đổi hành vi, kể cả nơi bạn muốn strict.
4. Unknown không phải null/missing; cần validation riêng.
5. Không dùng `UNKNOWN` như một trạng thái **được phép** thực hiện side effect.
6. Nếu không có đúng một enum default marker phù hợp, không giả Jackson luôn fallback theo ý.

### 19.1. READ_UNKNOWN_ENUM_VALUES_AS_NULL có thể nguy hiểm

Một feature khác `READ_UNKNOWN_ENUM_VALUES_AS_NULL` có thể biến unknown thành `null`, dễ làm mất phân biệt giữa:

```text
Server gửi trạng thái mới -> null
Server gửi null thật      -> null
Server bỏ thiếu field     -> null
```

Với field required hoặc security-sensitive, đây là một nguồn bug nghiêm trọng. Không bật global feature chỉ để tránh một parsing exception mà không kiểm business consequences.

### 19.2. Case-insensitive enums không phải “tolerant future values”

Cho phép `pending` map thành `PENDING` chỉ hợp lý nếu provider cam kết case-insensitive contract. Tự uppercase có thể che lỗi breaking change và làm hai mã khác nhau thành một. Giá trị mới `ON_HOLD` vẫn không được giải quyết bằng uppercase.

## 20. Preserve raw unknown bằng wire DTO và domain sealed type

Khi cần giữ tương thích với enum mới mà vẫn kiểm soát domain, hãy **đọc wire field dưới dạng String** sau khi xác nhận JSON type đúng, rồi map thành kiểu biểu diễn rõ known/unknown.

```java
public record OrderWireDto(
        String orderId,
        String status) {}

public enum KnownOrderState {
    PENDING,
    CONFIRMED,
    CANCELLED
}

public sealed interface RemoteState
        permits RemoteState.Known, RemoteState.Unrecognized {

    record Known(KnownOrderState value)
            implements RemoteState {}

    record Unrecognized(String raw)
            implements RemoteState {}
}
```

Hàm mapping minh họa:

```java
public final class RemoteStateMapper {
    private RemoteStateMapper() {}

    public static RemoteState parse(String raw) {
        if (raw == null
                || !raw.matches("[A-Z][A-Z0-9_]{0,63}")) {
            throw new IllegalArgumentException(
                    "Invalid status format");
        }

        return switch (raw) {
            case "PENDING" -> new RemoteState.Known(
                    KnownOrderState.PENDING);
            case "CONFIRMED" -> new RemoteState.Known(
                    KnownOrderState.CONFIRMED);
            case "CANCELLED" -> new RemoteState.Known(
                    KnownOrderState.CANCELLED);
            default -> new RemoteState.Unrecognized(raw);
        };
    }
}
```

**Lợi ích:**

- Không làm hỏng toàn bộ HTTP response khi provider thêm status mới có syntax phù hợp.
- Preserve raw code ở integration boundary để theo dõi phiên bản contract (không ghi raw value lên metrics labels).
- Dễ buộc người viết domain logic phân nhánh known/unknown.
- Có thể quyết định strict ở những command nhạy cảm mà vẫn render được màn hình đọc-only.

**Chú ý:** Jackson có thể có coercion từ JSON number sang `String` tùy cấu hình. Nếu contract chỉ nhận JSON string, validate `JsonNode.isTextual()` hoặc cấu hình Jackson coercion nghiêm ngặt; không dựa riêng vào Java field `String` để khẳng định JSON type đã đúng.

### 20.1. Cách dùng sealed type trong quyết định nghiệp vụ

```java
public boolean mayShip(RemoteState remoteState) {
    if (remoteState instanceof RemoteState.Known known) {
        return known.value() == KnownOrderState.CONFIRMED;
    }

    // Không hiểu upstream status => không giao hàng.
    return false;
}
```

Không chuyển `Unrecognized("PAID_BY_NEW_PROCESS")` thành `CONFIRMED` chỉ vì string chứa từ tương tự. Một state mới có thể biểu thị review, fraud, reversal hoặc điều kiện pháp lý.

### 20.2. Nếu cần lưu Unknown raw để đối soát

Raw value phải có giới hạn length/charset; không lưu vô hạn hoặc dùng làm dynamic metric label. Trong logs, ưu tiên `status_category=UNKNOWN` và `upstream_alias`; giá trị raw chỉ giữ trong dữ liệu nghiệp vụ/diagnostics có kiểm soát nếu contract và privacy policy cho phép.

## 21. Kiểm JSON type trước khi map enum

Với Jackson `JsonNode` có thể phân biệt missing/null/non-string:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class StrictStatusReader {
    private final ObjectMapper mapper;

    public StrictStatusReader(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public RemoteState readStatus(String responseBody)
            throws Exception {
        JsonNode root = mapper.readTree(responseBody);
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException(
                    "Response must be an object");
        }
        JsonNode field = root.get("status");
        if (field == null || !field.isTextual()) {
            throw new IllegalArgumentException(
                    "status must be a required JSON string");
        }
        return RemoteStateMapper.parse(field.textValue());
    }
}
```

Code dành cho response **nhỏ, đã giới hạn body size**; trong production thêm limits cho JSON nesting/string length, object field counts và budget deserialization. Không log raw body khi parse lỗi, vì payload có thể chứa secret/PII.

### 21.1. Null và missing là hai lỗi hợp đồng có thể khác nhau

`root.get("status")==null` nghĩa field missing; `root.get("status").isNull()` nghĩa JSON `null`. Nếu cả hai đều invalid cho required field, cùng fail cũng được nhưng error category phải rõ để chẩn đoán. Không map missing thành `PENDING` hoặc `CONFIRMED` ngầm.

### 21.2. Unknown enum bên trong collection/map

Nếu field là `List<RemoteOrderStatus>` hoặc enum map keys, bật `READ_UNKNOWN_ENUM_VALUES_AS_NULL` có thể làm mất phần tử hoặc khiến map behavior khác mong muốn. Mặc định preserve raw string codes ở wire DTO và validate tất cả elements/keys, có test thứ tự/duplicate và limits. Không để một unknown permission trong list biến mất rồi mặc nhiên coi tập quyền còn lại là đầy đủ.

## 22. Compatibility matrix khi upstream thêm enum value

| Thay đổi upstream | Consumer strict enum | Consumer dùng UNKNOWN | Consumer preserve raw |
| --- | --- | --- | --- |
| Thêm một known business state mới | Có thể deserialize fail | Deserialize được nhưng mất raw | Đọc được, có raw mới |
| Đổi tên value cũ | Breaking | Có thể che lỗi thành UNKNOWN | Đọc được nhưng semantic mapping chưa biết |
| Đổi case | Có thể fail | Có thể thành UNKNOWN | Giữ exact string |
| Đổi JSON type string→number | Nên fail | Không được giả an toàn | Nên fail type validation |
| Xóa field required | Nên fail | Có nguy cơ default/null | Nên fail required validation |
| Thêm value cho security decision | Fail closed | **Phải fail closed trong domain** | Preserve nhưng không authorize |
| Thêm display-only badge | Fail response không cần thiết | Có thể hiển thị “Khác” | Có thể hiển thị “Khác”, hỗ trợ phân tích |

**Tương thích kỹ thuật và tương thích nghiệp vụ khác nhau.** Deserialize được không có nghĩa client hiểu các transitions, monetary outcomes hay permission của một enum mới. Hợp đồng cần công bố “enum extensible” hay “closed” **theo từng field**, không áp đồng loạt.

### 22.1. Không tự retry khi gặp unknown enum

Unknown value thường là **schema/contract evolution issue**, không phải network transient. Retry cùng request ba lần hiếm khi giúp, lại tăng tải. Phân loại lỗi là `CONTRACT_UNKNOWN_ENUM` hoặc domain fallback phù hợp; chỉ retry nếu có căn cứ rằng provider sẽ cập nhật dữ liệu/trạng thái trong thời gian hữu ích và operation an toàn.

### 22.2. Khi nào cần nâng version API?

Thêm enum value có thể **không breaking ở wire format** nhưng là breaking đối với business semantics của consumer strict. Với critical commands, provider phải có lịch thông báo, compatibility window, feature negotiation hoặc versioning khi thay state machine; “chỉ thêm string value” không đủ chứng minh backward compatible.

## 23. OpenAPI/JSON Schema: document đủ precision và semantics

Ví dụ OpenAPI 3.1-style schema có các field khác nhau:

```yaml
type: object
required:
  - orderId
  - occurredAt
  - deliveryDate
  - amount
  - currency
  - status
properties:
  orderId:
    type: string
    description: Opaque identifier; do not parse as integer.
  occurredAt:
    type: string
    format: date-time
    description: RFC 3339 with explicit offset; normalized to UTC on output.
  deliveryDate:
    type: string
    format: date
    description: Calendar date in business zone Asia/Ho_Chi_Minh.
  amount:
    type: string
    pattern: '^-?[0-9]+(\.[0-9]{1,2})?$'
    description: Decimal major units; no exponent; scale <= 2 for this API.
  currency:
    type: string
    pattern: '^[A-Z]{3}$'
    description: Validate supported currencies separately.
  status:
    type: string
    description: |
      Known values: PENDING, CONFIRMED, CANCELLED.
      This field may gain new values. Unknown values must not
      authorize shipping or payment actions.
```

**Đây là schema minh họa**: `format: date-time` không tự ràng buộc precision/range/UTC normalization trong mọi code generator; `pattern` chỉ áp dụng đến string syntax, không thực hiện monetary rounding hay currency policy. `amount` ở đây là **decimal string**, khác JSON number; client phải parse theo contract. Trong OpenAPI 3.0/3.1, keyword support và cách codegen map `format` phụ thuộc công cụ/version.

### 23.1. Closed enum và extensible enum

Nếu định nghĩa:

```yaml
status:
  type: string
  enum: [PENDING, CONFIRMED, CANCELLED]
```

Nhiều code generators sẽ tạo **Java enum đóng**, khiến giá trị mới làm consumer fail. Nếu server hứa bổ sung values, schema/documentation/codegen strategy cần phản ánh open/extensible semantics; vendor extensions như `x-extensible-enum` có thể tồn tại nhưng **không phải keyword chuẩn hỗ trợ đồng nhất**. Kiểm thử generated client, không chỉ đọc YAML.

### 23.2. Khai báo scale/precision không chỉ dùng format: double

`format: float`/`double` có thể khiến SDK Java dùng binary floating point, không phù hợp amount tiền. Chọn decimal string/integer minor units/typed BigDecimal convention theo stack, và thêm examples, bounds, units/rounding trong description cũng như tests.

### 23.3. Khai báo timezone của lịch dân sự

`format: date` không mang timezone. Contract nên mô tả **business zone** áp dụng cho due date/cutoff, đặc biệt nếu expiry xảy ra theo giờ local. Nếu cần lịch hẹn tại nhiều địa điểm, có thể thêm `timeZone: "Europe/Paris"` (IANA ID) riêng và wall time, không chỉ offset.

## 24. Missing, null, 0 và default values: tránh silent corruption

Không được coi bốn tình huống này giống nhau:

```json
{}
```

```json
{"amount": null}
```

```json
{"amount": 0}
```

```json
{"amount": "0.00"}
```

Tùy contract:

- **Missing:** Server không phát field; có thể breaking schema hoặc optional.
- **Null:** Server chủ động biểu diễn “không có giá trị”; có thể không hợp lệ cho money/state.
- **Numeric zero:** Giá trị số bằng 0, không đồng nghĩa chưa biết.
- **Decimal string zero:** Cùng số học nhưng khác wire type/scale.

### 24.1. Java primitive có thể che mất thông tin

Wire DTO:

```java
public record StockWireDto(int available) {}
```

Trong một số cấu hình deserialization, missing/null của primitive có thể dẫn tới mặc định `0` thay vì lỗi rõ, khiến “upstream quên gửi số tồn” biến thành “hết hàng”. Với field required:

```java
public record StockWireDtoStrict(Integer available) {
    public StockWireDtoStrict {
        if (available == null || available < 0) {
            throw new IllegalArgumentException(
                    "available is required and non-negative");
        }
    }
}
```

Ngoài validation trong constructor, có thể cấu hình Jackson `FAIL_ON_NULL_FOR_PRIMITIVES`, `FAIL_ON_MISSING_CREATOR_PROPERTIES`, `FAIL_ON_NULL_CREATOR_PROPERTIES` tùy DTO/version. **Test behavior thực tế** thay vì tin rằng annotation `required` sẽ luôn được enforce.

### 24.2. Default only when contract says default

Nếu `timezone` optional và contract quy định default `UTC`, default phải được diễn đạt tường minh và có test. Nếu không có quy định ấy, không dùng system-default timezone; nếu `status` missing, không tự đặt trạng thái `APPROVED`/`PAID`.

## 25. Thiết kế một integration adapter hoàn chỉnh

Giả sử Order API đọc từ Billing Service một response JSON:

```json
{
  "orderId": "ord-42",
  "occurredAt": "2026-12-11T08:45:31.125+07:00",
  "deliveryDate": "2026-12-15",
  "amount": "19.99",
  "currency": "USD",
  "status": "ON_HOLD_FOR_REVIEW"
}
```

Hợp đồng minh họa quy định:

- `occurredAt` bắt buộc có offset, chuyển về `Instant`, precision tối đa millisecond.
- `deliveryDate` là `LocalDate` theo lịch kinh doanh cố định của dịch vụ, không tự chuyển thành UTC midnight.
- `amount` là **decimal string**, không exponent, tối đa 2 chữ số sau dấu chấm và precision/range giới hạn.
- `currency` nằm trong danh sách được hỗ trợ; **không tự động đổi USD thành VND**.
- `status` bắt buộc là chuỗi định dạng uppercase code; giá trị mới được preserve, nhưng không được tự cho phép command.

### 25.1. Wire DTO

```java
public record OrderDetailsWireDto(
        String orderId,
        String occurredAt,
        String deliveryDate,
        String amount,
        String currency,
        String status) {}
```

Các field để dạng `String` cho thấy boundary đang đọc **wire profile do provider định nghĩa**, không trông chờ global Jackson coercions/default timezone làm thay đổi semantics. Nhưng Java `String` field **không đủ** để chứng minh JSON token là string: có thể cần strict JSON type validation trước hoặc Jackson coercion configuration. Ví dụ giả định response đã qua bước kiểm cấu trúc/type theo contract.

### 25.2. Domain models

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;

public record Money(String currency, BigDecimal amount) {
    public Money {
        if (!"USD".equals(currency) || amount == null
                || amount.signum() < 0
                || amount.scale() > 2
                || amount.precision() > 18) {
            throw new IllegalArgumentException(
                    "Invalid USD monetary amount");
        }
    }
}

public record OrderReadModel(
        String orderId,
        Instant occurredAt,
        LocalDate deliveryDate,
        Money amount,
        RemoteState status) {}
```

**`Money` ở đây cố ý chỉ nhận USD và tối đa 2 decimal places** cho một API ví dụ. Không tái sử dụng nguyên mẫu cho VND/JPY/KWD, cryptocurrencies, tax fractions hoặc negative refund amounts mà không đổi contract.

### 25.3. Mapping và semantic validation

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;

public final class OrderContractMapper {
    private OrderContractMapper() {}

    public static OrderReadModel map(OrderDetailsWireDto wire) {
        if (wire == null) {
            throw new IllegalArgumentException(
                    "Missing order response");
        }
        if (wire.orderId() == null
                || !wire.orderId().matches("ord-[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid orderId");
        }

        Instant occurred;
        LocalDate delivery;
        try {
            occurred = OffsetDateTime.parse(
                    wire.occurredAt()).toInstant();
            delivery = LocalDate.parse(wire.deliveryDate());
        } catch (DateTimeParseException | NullPointerException error) {
            throw new IllegalArgumentException(
                    "Invalid date fields", error);
        }
        // Precision tối đa millisecond:
        if (occurred.getNano() % 1_000_000 != 0) {
            throw new IllegalArgumentException(
                    "Timestamp precision exceeds milliseconds");
        }

        String rawAmount = wire.amount();
        if (rawAmount == null
                || !rawAmount.matches("-?[0-9]+(\\.[0-9]{1,2})?")) {
            throw new IllegalArgumentException(
                    "Invalid amount syntax");
        }
        BigDecimal decimal = new BigDecimal(rawAmount);
        Money amount = new Money(wire.currency(), decimal);

        return new OrderReadModel(
                wire.orderId(),
                occurred,
                delivery,
                amount,
                RemoteStateMapper.parse(wire.status()));
    }
}
```

**Mẫu này cần bổ sung trong production:** validate `occurredAt` wire string length/allowed format và range, `deliveryDate` business range, strict JSON token types trước khi convert vào String DTO, limits parser/body, overflow handling và error categorization. `LocalDate.parse` dùng ISO date mặc định; format provider khác phải có parser riêng. `Money` có domain rule USD-only chỉ vì fixture. Không log raw wire payload/cause message khi validation fail.

### 25.4. Unknown value nhưng vẫn đọc được

`status=ON_HOLD_FOR_REVIEW` được map thành `RemoteState.Unrecognized`. Màn hình chỉ đọc có thể hiển thị “Đang xử lý — liên hệ hỗ trợ”; nhưng action như ship/refund phải fail closed, không tự suy là confirmed.

## 26. RestClient và WebClient: parse HTTP status trước, map domain sau

HTTP client adapter phải tách:

1. **Transport:** DNS/TLS/timeout/connection/pool.
2. **HTTP protocol:** status, headers, content type và body limits.
3. **JSON contract:** field/type/precision/enum rules.
4. **Domain:** hành động nào được phép với model đã map.

```mermaid
flowchart LR
    A["HTTP 200 + JSON response"] --> B["Status/content-type checks"]
    B --> C["Wire DTO deserialization"]
    C --> D["Semantic validation"]
    D --> E["Domain model"]
    E --> F["Read-only or command decision"]
    C --> X["Contract mismatch: typed error"]
    D --> X
```

### 26.1. Spring RestClient

```java
import org.springframework.web.client.RestClient;

public final class BillingRestAdapter {
    private final RestClient client;

    public BillingRestAdapter(RestClient client) {
        this.client = client;
    }

    public OrderReadModel getOrder(String orderId) {
        if (orderId == null
                || !orderId.matches("ord-[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid order identifier");
        }

        OrderDetailsWireDto wire = client.get()
                .uri("/v1/orders/{orderId}", orderId)
                .retrieve()
                .body(OrderDetailsWireDto.class);

        return OrderContractMapper.map(wire);
    }
}
```

Khi dùng `retrieve()`, RestClient thường biến HTTP 4xx/5xx thành exception theo status handler; nhưng **HTTP 200 với payload sai vẫn có thể vượt qua bước retrieve** rồi fail ở JSON decode/mapping. Đừng catch mọi exception rồi đổi thành `InventoryUnavailable`; phân loại `UPSTREAM_CONTRACT_VIOLATION`/`JSON_DECODE_ERROR` riêng với network timeout/5xx.

Trong production, `RestClient` cần request factory/connection pool, timeout, authentication, headers và một `ObjectMapper`/message converter đã cấu hình đúng contract. Với wire DTO gồm string, kiểm tra type coercions theo version. Không tạo một client mới trên mỗi request.

### 26.2. Spring WebClient

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class BillingReactiveAdapter {
    private final WebClient client;

    public BillingReactiveAdapter(WebClient client) {
        this.client = client;
    }

    public Mono<OrderReadModel> getOrder(String orderId) {
        if (orderId == null
                || !orderId.matches("ord-[A-Za-z0-9_-]{1,64}")) {
            return Mono.error(new IllegalArgumentException(
                    "Invalid order identifier"));
        }

        return client.get()
                .uri("/v1/orders/{orderId}", orderId)
                .retrieve()
                .bodyToMono(OrderDetailsWireDto.class)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException(
                                "Empty order response")))
                .map(OrderContractMapper::map);
    }
}
```

Không `block()` trong reactive event loop để gọi `LocalDate.parse`/`BigDecimal`; các phép mapping nhỏ này thường xử lý nhanh trong `map`, nhưng payload lớn hoặc CPU-heavy validation có thể cần scheduling/limits đúng cách. Overall deadline, cancellation, max in-memory size và error mapping cần được cấu hình ở connector/adapter.

### 26.3. Retry không giải quyết schema mismatch

Nếu JSON sai datetime format, amount sai scale hoặc unknown security enum, retry liên tục cùng URL thường chỉ lặp lại cùng lỗi. **Không gộp `InvalidFormatException`/`DateTimeParseException` vào transient retry filter**. Cần ghi contract error category/route template và điều tra provider/schema rollout, không dump raw body.

## 27. JDK HttpClient và Jackson: adapter chủ động kiểm status và JSON

JDK `java.net.http.HttpClient` không tự decode JSON DTO. Mẫu với response nhỏ:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class BillingJdkAdapter {
    private final HttpClient http;
    private final ObjectMapper mapper;

    public BillingJdkAdapter(
            HttpClient http, ObjectMapper mapper) {
        this.http = http;
        this.mapper = mapper;
    }

    public OrderReadModel getOrder(String id) throws Exception {
        if (id == null || !id.matches("ord-[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid orderId");
        }

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                    "https://billing.example.com/v1/orders/" + id))
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();
        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "Billing status " + response.statusCode());
        }
        OrderDetailsWireDto wire = mapper.readValue(
                response.body(), OrderDetailsWireDto.class);
        return OrderContractMapper.map(wire);
    }
}
```

**Giới hạn:** `BodyHandlers.ofString()` có thể tải toàn bộ body vào bộ nhớ. Chỉ dùng trực tiếp khi response được tin cậy là nhỏ; production cần giới hạn bytes, content type, decoder và deadline toàn operation. `HttpRequest.timeout` không tự giới hạn mọi bước token acquisition/queue/retries ngoài request. Mẫu cũng chưa gồm auth/retry/proxy/observation. Nếu `response.statusCode()==200` nhưng JSON invalid, phân loại **contract error**, không coi là HTTP success ở tầng nghiệp vụ.

### 27.1. UTF-8 và Content-Type

JSON qua HTTP nên có media type hợp đồng, thường `application/json`, và encoding hợp lệ. Với Unicode ID/text, không dùng default platform charset tùy tiện; `ofString` xử lý charset theo response/handler, nhưng một contract strict có thể cần kiểm Content-Type, charset policy và byte-length trước decode. Không log raw body nếu charset/JSON decode lỗi.

## 28. Phân loại lỗi contract để observability và fallback đúng

Một application adapter có thể phân biệt:

| Error category | Ví dụ | Có nên retry mạng? | Hành vi nghiệp vụ |
| --- | --- | --- | --- |
| `DATE_FORMAT_INVALID` | Timestamp thiếu offset | Không mặc định | Báo upstream contract violation |
| `TIME_ZONE_UNKNOWN` | IANA zone ID không hợp lệ | Không | Dừng conversion, không đoán timezone |
| `DST_TIME_AMBIGUOUS` | Lịch 01:30 lặp, thiếu offset policy | Không | Yêu cầu rule hoặc dữ liệu rõ |
| `TIMESTAMP_PRECISION` | Nanos vượt giới hạn micro | Không | Reject/round chỉ theo contract |
| `NUMBER_OUT_OF_RANGE` | Amount/quantity vượt bounds | Không | Không truncate |
| `NUMBER_PRECISION_LOSS` | Integer vượt safe range ở intermediary | Không | Sửa contract/transport |
| `CURRENCY_UNSUPPORTED` | Currency code chưa hỗ trợ | Không | Không quy đổi mù |
| `UNKNOWN_DISPLAY_ENUM` | Trạng thái hiển thị mới | Không | Render “Khác” nếu policy cho phép |
| `UNKNOWN_CRITICAL_ENUM` | Payment state mới | Không | Fail closed/reconcile |
| `REQUIRED_FIELD_MISSING` | Amount absent | Không | Không thay bằng 0 |
| `HTTP_429` | Rate limit | Có thể theo retry policy | Backoff/deadline |
| `HTTP_503` | Upstream unavailable | Có thể theo method/idempotency | Degraded/timeout |
| `CONNECT_TIMEOUT` | Không mở được socket | Có thể có giới hạn | Transport retry policy |

**Đừng log raw payload/enum raw value dưới dạng metric label.** Ghi upstream alias, route template, error category, schema version và correlation ID đã validate trong logs/traces. Metric labels chỉ dùng tập giá trị hữu hạn.

## 29. Unit tests cho ngày giờ và DST

Những lỗi thời gian hiếm khi xuất hiện nếu test chỉ dùng UTC midnight hoặc ngày không chuyển DST. Hãy tạo **golden examples** có offset khác nhau, fractional seconds và ngày hợp lệ/không hợp lệ.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class TemporalContractTest {

    @Test
    void twoOffsetsCanRepresentTheSameInstant() {
        Instant utc = TemporalContract.parseOccurredAt(
                "2026-12-11T01:45:31Z");
        Instant vn = TemporalContract.parseOccurredAt(
                "2026-12-11T08:45:31+07:00");

        assertEquals(utc, vn);
    }

    @Test
    void rejectTimestampWithoutOffset() {
        assertThrows(IllegalArgumentException.class,
                () -> TemporalContract.parseOccurredAt(
                        "2026-12-11T08:45:31"));
    }

    @Test
    void newYorkDstGapAndOverlapAreDistinct() {
        var rules = ZoneId.of("America/New_York")
                .getRules();

        assertTrue(rules.getValidOffsets(
                LocalDateTime.of(2026, 3, 8, 2, 30))
                .isEmpty());

        assertEquals(2, rules.getValidOffsets(
                LocalDateTime.of(2026, 11, 1, 1, 30))
                .size());
    }

    @Test
    void offsetIsNotARegionTimezone() {
        assertNotEquals(
                ZoneOffset.ofHours(-5).getId(),
                ZoneId.of("America/New_York").getId());
    }
}
```

Test chạy theo phiên bản tzdb của JVM đang dùng; nên khóa/ghi JDK/tzdb version trong CI khi kiểm lịch DST quan trọng và cập nhật fixtures có kiểm soát khi quy tắc pháp lý thay đổi.

### 29.1. Test precision và epoch units

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class EpochPrecisionTest {
    @Test
    void secondsAndMillisecondsDoNotMeanTheSameNumber() {
        assertEquals(
                Instant.ofEpochSecond(1_700_000_000L),
                Instant.ofEpochMilli(1_700_000_000_000L));

        assertNotEquals(
                Instant.ofEpochSecond(1_700_000_000L),
                Instant.ofEpochMilli(1_700_000_000L));
    }

    @Test
    void preserveFractionalPrecision() {
        Instant instant =
                Instant.parse("2026-12-11T01:45:31.123456Z");
        assertEquals(123_456_000, instant.getNano());
    }
}
```

Ngoài ra test timestamps trước 1970, nanosecond/microsecond precision, leap-day hợp lệ và ngày không tồn tại. Nếu API không nhận leap seconds, test phải chứng minh parser từ chối đúng dạng; không tự chuyển thành giây kế tiếp.

## 30. Unit tests cho BigDecimal, range và wire precision

Một số test quan trọng:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.math.RoundingMode;
import org.junit.jupiter.api.Test;

class DecimalContractTest {
    @Test
    void binaryDoubleIsNotExactDecimal() {
        assertFalse(0.1 + 0.2 == 0.3);

        BigDecimal actual = new BigDecimal("0.1")
                .add(new BigDecimal("0.2"));
        assertEquals(0,
                actual.compareTo(new BigDecimal("0.3")));
    }

    @Test
    void roundingIsExplicit() {
        BigDecimal amount = new BigDecimal("19.995")
                .multiply(new BigDecimal("3"))
                .setScale(2, RoundingMode.HALF_UP);

        assertEquals(new BigDecimal("59.99"), amount);
    }

    @Test
    void doNotTruncateFractionalMinorUnits() {
        BigDecimal cents = new BigDecimal("19.999")
                .movePointRight(2);
        assertThrows(ArithmeticException.class,
                cents::longValueExact);
    }

    @Test
    void largeIntegerLosesPrecisionAsDouble() {
        long original = 9_007_199_254_740_993L;
        double viaDouble = original;

        assertNotEquals(original, (long) viaDouble);
    }
}
```

### 30.1. Test JSON lexical representation

Cần kiểm:

- `"amount": "19.99"` được parse thành `BigDecimal("19.99")`.
- `"amount": 19.99` bị từ chối nếu wire contract bắt buộc **string**, dù toán học bằng nhau.
- `"amount": "1e2"` bị từ chối nếu contract cấm exponent.
- `"amount": "19.999"` bị từ chối nếu tối đa 2 decimal digits.
- `"amount": ""`, `null` và missing bị từ chối nếu amount required.
- Giá trị vượt `long`/precision maximum không bị silently truncate.
- Negative amount chỉ chấp nhận ở endpoint/contract cho phép refund/adjustment.
- Currency và amount phải tương thích; không giả VND có cùng scale như USD.

**Bắt buộc test đúng lớp JSON token type**, không chỉ Java DTO đã bị Jackson coercion thành String/Number. Dùng `JsonNode.isTextual`/`isNumber` hoặc cấu hình strict coercion đã kiểm chứng.

### 30.2. Property-based tests

Với decimal, có thể sinh các amount hợp lệ theo range/scale và kiểm round-trip parse→serialize→parse giữ giá trị toán học. Với thời gian, sinh offsets và instants hợp lệ, kiểm `toInstant()` bất biến. Nhưng với currency scale và DST, **property test cần rules rõ**, không phát sinh số ngẫu nhiên rồi coi mọi giá trị là hợp lệ.

## 31. Unit tests cho unknown enum và fail-closed business logic

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class UnknownEnumContractTest {
    @Test
    void knownValueIsRecognized() {
        RemoteState parsed =
                RemoteStateMapper.parse("CONFIRMED");

        assertEquals(
                new RemoteState.Known(
                        KnownOrderState.CONFIRMED),
                parsed);
    }

    @Test
    void newValueIsPreservedButNeverAuthorized() {
        RemoteState parsed =
                RemoteStateMapper.parse("ON_HOLD_FOR_REVIEW");

        assertEquals(
                new RemoteState.Unrecognized(
                        "ON_HOLD_FOR_REVIEW"),
                parsed);

        assertFalse(new ShippingPolicy().mayShip(parsed));
    }

    @Test
    void nullAndMalformedValuesFail() {
        assertThrows(IllegalArgumentException.class,
                () -> RemoteStateMapper.parse(null));
        assertThrows(IllegalArgumentException.class,
                () -> RemoteStateMapper.parse(""));
        assertThrows(IllegalArgumentException.class,
                () -> RemoteStateMapper.parse("pending"));
    }
}

final class ShippingPolicy {
    boolean mayShip(RemoteState remoteState) {
        return remoteState instanceof RemoteState.Known known
                && known.value() == KnownOrderState.CONFIRMED;
    }
}
```

**Mục tiêu của test:** một status mới có thể vẫn được đọc để hiển thị/truy vết, nhưng không cho phép shipping/refund/cấp quyền nếu client chưa hiểu semantics. Không chỉ assert `enum != null` — fallback sai có thể tạo bug nguy hiểm hơn exception parse.

### 31.1. Test strict JSON type

```json
{"status": 1}
```

Kiểm `StrictStatusReader` từ mục 21 từ chối numeric token, thay vì để Jackson tự ép sang `"1"`. Test thêm `null`/missing, array/object, chuỗi quá dài, ký tự control và giá trị unknown uppercase hợp lệ.

### 31.2. Test READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE

Với display enum dùng `@JsonEnumDefaultValue`, assert JSON string mới trở thành `UNKNOWN`. Với critical enum không có default, assert parse failure và business action **không thực hiện**. Bảo đảm không có một ObjectMapper global mới được config khiến mọi enum critical cũng fallback ngoài ý muốn.

## 32. HTTP integration test cho response 200 nhưng contract thay đổi

Sử dụng HTTP test server kiểm soát được, ví dụ MockWebServer 4.x:

```java
import static org.junit.jupiter.api.Assertions.*;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class BillingContractHttpTest {

    @Test
    void http200WithNewEnumStillMapsSafely()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("""
                        {
                          "orderId": "ord-42",
                          "occurredAt":
                              "2026-12-11T08:45:31.125+07:00",
                          "deliveryDate": "2026-12-15",
                          "amount": "19.99",
                          "currency": "USD",
                          "status": "ON_HOLD_FOR_REVIEW"
                        }
                        """));

            RestClient client = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();
            BillingRestAdapter adapter =
                    new BillingRestAdapter(client);

            OrderReadModel result =
                    adapter.getOrder("ord-42");

            assertEquals(
                    java.time.Instant.parse(
                            "2026-12-11T01:45:31.125Z"),
                    result.occurredAt());
            assertEquals(
                    new java.math.BigDecimal("19.99"),
                    result.amount().amount());
            assertInstanceOf(
                    RemoteState.Unrecognized.class,
                    result.status());
            assertEquals(1, server.getRequestCount());
        }
    }
}
```

Ví dụ kiểm boundary ngày/giờ và enum mới; test chỉ chạy khi project có dependency/DTO classes phù hợp, request factory có timeout, body size được giới hạn nếu cần và Jackson message converter đang có mặt. **Không suy từ `MockWebServer` rằng đã kiểm DNS/TLS/timeout/pool thực tế**.

### 32.1. Biến thể test phải có

Cho server lần lượt trả payload:

| HTTP status + payload | Kỳ vọng adapter |
| --- | --- |
| 200, ISO offset + USD decimal hợp lệ + known enum | Thành công |
| 200, ISO offset + unknown display enum | Thành công có Unknown |
| 200, unknown critical status | Model đọc được nhưng critical command fail closed |
| 200, timestamp thiếu offset | Contract error |
| 200, date 2026-02-30 | Contract error |
| 200, amount string 19.999 | Contract precision error |
| 200, amount numeric token thay string | Reject nếu strict schema |
| 200, enum numeric/array/null | Contract error |
| 200, required amount thiếu | Contract error, không default 0 |
| 200, response body quá lớn | Bounded decode/reject/cleanup |
| 204 khi contract yêu cầu object | Empty response contract error |
| 429/503 | HTTP error/transport retry policy riêng |
| Connection reset giữa body | Transport/partial response error, không dùng DTO nửa chừng |

### 32.2. Không lặp HTTP request chỉ vì mapping fail

Assert **số requests thực tế bằng một** khi payload 200 không hợp lệ, trừ khi contract/endpoint có rule retry riêng được phê duyệt. Một retry interceptor quá rộng có thể biến một payload không hiểu thành nhiều calls, tăng tải và che nguyên nhân rollout.

## 33. Provider-driven consumer contract và versioning

Unit tests chỉ kiểm client của bạn. Để phòng ngừa provider thay schema, có thể dùng **consumer-driven contracts** hoặc provider-driven fixtures:

1. Consumer định nghĩa JSON fixtures cho các kiểu thời gian, scale số và enum values.
2. Provider build/CI xác minh response tuân theo contract hiện hành.
3. Provider muốn bổ sung enum mới thì thông báo, kiểm compatibility và rollout theo quy trình.
4. Consumer thử unknown enum trước khi provider bật feature.
5. Các SDK/generated clients được build và test cùng schema version cụ thể.
6. Canary deployment theo dõi contract decode errors, không chỉ HTTP 4xx/5xx.
7. Trước khi thay number→string, seconds→milliseconds hoặc bỏ timezone, phải dùng API version/migration plan rõ ràng.

### 33.1. Những thay đổi “tưởng chỉ thay format” nhưng có thể breaking

| Thay đổi | Nguy cơ |
| --- | --- |
| `2026-12-11T01:45:31Z` → `2026-12-11T08:45:31` | Mất offset/instant semantics |
| Epoch seconds → epoch milliseconds | Sai lệch thời gian theo bậc 1000 |
| Fractional 3 digits → 9 digits | Client/database truncate hoặc từ chối |
| Decimal string → JSON number | Precision/coercion khác nhau |
| `long` ID → JSON number quá 2^53 | Browser/intermediary mất precision |
| USD major units → integer cents | Giá lệch 100 lần |
| Enum thêm `ON_HOLD` | Client strict fail hoặc business logic không hiểu |
| Enum case `PENDING` → `pending` | Breaking đối với case-sensitive contract |
| Field required → optional | Domain có thể dùng default nguy hiểm |
| Time zone ID → offset cố định | Mất lịch DST trong tương lai |

### 33.2. Hợp đồng semantic phải có ownership

Provider và consumer cần owner chịu trách nhiệm cho:

- Version của API/schema, sample payloads và compatibility window.
- Timezone reference, timestamp unit/precision và DST policy.
- Currency/precision/rounding; nguồn sự thật cho totals.
- “Open” hay “closed” enum theo từng field, và hành vi unknown.
- Quy tắc null/missing/default.
- Error status/schema và hướng dẫn retry.

Không chỉ đưa danh sách JSON fields vào wiki rồi kỳ vọng mỗi client tự đoán.

## 34. Bảo vệ đầu vào JSON: type coercion, duplicate keys và resource limits

HTTP response đến từ một bên ngoài **trust boundary**, kể cả khi đã qua TLS/authentication. Không nên tin mọi value chỉ vì status là 200 và JSON parse được.

### 34.1. Type coercion có thể che breaking change

Một số JSON mappers có thể convert:

```text
JSON 123       -> Java String "123"
JSON "19.99"   -> Java numeric type
JSON true      -> Java String "true"
JSON null      -> Java primitive default
```

Hành vi cụ thể phụ thuộc type/coercion features/version. Nếu schema yêu cầu `status` là JSON string hoặc `amount` là decimal string, cần **validate token type** và test. Khi dùng Jackson, xem `CoercionConfig`, `MapperFeature.ALLOW_COERCION_OF_SCALARS` hoặc `JsonNode` validation theo version, thay vì dựa vào default toàn ứng dụng.

### 34.2. Duplicate JSON keys

```json
{
  "amount": "19.99",
  "amount": "1999.00",
  "status": "PENDING",
  "status": "CONFIRMED"
}
```

Một parser có thể lấy **field đầu**, parser khác lấy **field cuối** hoặc từ chối. Khi payload là thanh toán/quyền, sự không nhất quán này có thể gây lỗi nghiêm trọng. Chọn policy reject duplicate object keys tại JSON decoder và kiểm thử trên runtime/parser đang sử dụng; Jackson có các cấu hình strict duplicate detection theo phiên bản.

### 34.3. Number và string quá lớn

JSON có thể chứa decimal với nhiều nghìn digits hoặc exponent rất lớn. Đừng để attacker/upstream bug ép HTTP client:

- Tạo `BigDecimal`/`BigInteger` quá lớn trước khi validate.
- Giữ toàn bộ response body trong bộ nhớ.
- Parse JSON nested sâu hoặc string hàng trăm MB.
- Làm CPU spike/GC khi format số hoặc ghi log lỗi.

Giới hạn **HTTP response bytes**, JSON nesting depth, string length, number length, collection sizes và thời gian xử lý trước/sát khi deserialize. Jackson 2.15+ có cơ chế `StreamReadConstraints` cho một số limits; cấu hình/APIs phụ thuộc version. Validation nghiệp vụ sau parse vẫn cần bounds cho timestamp, amount, precision, enum raw code.

### 34.4. NaN và Infinity

JSON chuẩn không có giá trị số `NaN` hoặc `Infinity`. Không cho nonstandard permissive parser đưa các giá trị này vào domain amount/rate. Nếu dữ liệu nhập qua `double`, `Double.isFinite(value)` có thể phát hiện `NaN`/infinities; với money, ưu tiên decimal type và validate trước.

## 35. Timestamp với cả offset và zone ID: kiểm tra tính nhất quán

Một API lịch có thể gửi:

```json
{
  "appointmentLocal": "2026-11-01T01:30:00",
  "timeZone": "America/New_York",
  "offset": "-04:00"
}
```

Đây là đủ thông tin để phân biệt một nhánh trong giờ DST overlap, **nếu offset hợp lệ cho zone tại local time**:

```java
import java.time.*;

LocalDateTime local = LocalDateTime.parse(
        "2026-11-01T01:30:00");
ZoneId zone = ZoneId.of("America/New_York");
ZoneOffset offset = ZoneOffset.of("-04:00");

if (!zone.getRules().isValidOffset(local, offset)) {
    throw new IllegalArgumentException(
            "Zone and offset are inconsistent");
}

Instant resolved = local.toInstant(offset);
```

Không tự coi một offset tùy ý là đúng chỉ vì parse được. Khi provider gửi `ZoneId` + `OffsetDateTime`, kiểm `ZoneRules` tại wall time/instant; sai khác có thể do contract bug, tzdb version hoặc dữ liệu giả mạo.

### 35.1. Lưu lịch hẹn khác lưu một event đã xảy ra

Với lịch hẹn cố định ngày/giờ địa phương, lưu `LocalDateTime + ZoneId + offset resolution policy` có thể cần thiết khi lịch có khả năng đổi trước ngày diễn ra. Với event đã xảy ra, `Instant` là nguồn sự thật chính; original offset/zone chỉ là metadata cần lưu nếu business/audit contract yêu cầu.

### 35.2. Không tự chuyển lịch sinh nhật qua UTC

Ngày sinh là `LocalDate`, không phải instant. `1990-05-20` phải giữ nguyên ngày đó theo lịch; đặt giờ 00:00 UTC rồi hiển thị tại UTC-07 có thể thành 19/05. Đây là lỗi hợp đồng dữ liệu, không phải “timezone của UI”.

## 36. Quan sát contract errors mà không làm lộ dữ liệu

Các lỗi ngày giờ/số/enum cần được nhìn thấy trên dashboard, nhưng không dump raw body:

```json
{
  "event": "outbound_contract_validation",
  "upstream": "billing",
  "route": "/v1/orders/{orderId}",
  "http_status": 200,
  "contract_version": "v2",
  "error_category": "UNKNOWN_CRITICAL_ENUM",
  "field_category": "order_status",
  "attempt": 1,
  "outcome": "REJECTED",
  "duration_ms": 73
}
```

Không log:

- Raw enum value nếu nó có thể chứa dữ liệu tùy ý từ upstream hoặc làm metric cardinality tăng không kiểm soát.
- Raw timestamp/amount khi có thể chứa business/financial/PII metadata.
- Toàn response JSON, request URL có query, token/header.
- Exception message chứa payload hoặc URI.

### 36.1. Các metric hữu ích

| Metric concept | Tác dụng |
| --- | --- |
| Contract violations theo upstream/route/schema version | Phát hiện schema rollout bất thường |
| Timestamp parse error by category | Phát hiện format/offset/precision change |
| Decimal range/scale violations | Phát hiện giá trị ngoài contract |
| Unknown enum rate theo field category | Phát hiện giá trị mới không gây crash nếu tolerant |
| Validation latency | Tìm CPU/GC spike vì JSON quá lớn |
| Raw HTTP 2xx nhưng domain reject | Tránh dashboard chỉ nhìn HTTP success |
| Adapter retries/attempts | Bảo đảm không retry schema mismatch mù |
| Consumer version và provider deployment marker | Khoanh vùng thời điểm change |

Metric label nên là **route template, upstream alias, bounded error category và schema version**, không phải raw order ID/customer ID/timestamp/amount/unknown value. Correlation ID phù hợp logs/traces được bảo vệ hơn là metric label.

### 36.2. SLO của hợp đồng dữ liệu

HTTP success rate và contract validation success rate là hai tín hiệu khác nhau:

```text
Transport/HTTP success:
  1000 responses, 990 status 2xx => 99.0%

Semantic contract success:
  990 responses 2xx, 30 mapping failures
  => 960 accepted domain results / 1000 calls = 96.0%
```

Nếu chỉ đo HTTP 2xx, đội vận hành có thể không nhìn thấy 30 đơn hàng bị bỏ do thời gian/precision/enum. Theo dõi outcome thực tế, có alert theo critical field và strategy được phê duyệt.

## 37. Chẩn đoán production: 200 OK nhưng số tiền hoặc trạng thái sai

**Tình huống:** Sau một deployment provider, Billing API vẫn trả 200 nhưng Order Service thấy tăng `InvalidFormatException`, tổng tiền bị lệch và một số orders có status mới.

Thứ tự điều tra:

1. **Xác định route và provider build/version:** lỗi tập trung ở endpoint nào, từ thời điểm nào?
2. **Không bật raw body logging:** dùng redacted fixtures/correlation IDs và dữ liệu được kiểm soát để tái hiện.
3. **Kiểm schema change:** Date-time offset có bị bỏ, epoch seconds có đổi thành millis, amount string có đổi thành number?
4. **Kiểm precision:** Giá/thuế đã bị convert qua double hoặc JS intermediary trước khi tới Java?
5. **Kiểm currency:** Có thay major/minor unit hoặc currency-specific scale không?
6. **Kiểm enum:** Provider thêm trạng thái nào, nó là display-only hay state điều khiển payment/shipping?
7. **Kiểm JSON coercion:** Mapper có auto convert numeric tokens sang String/number không?
8. **Kiểm required fields:** Null/missing có đang bị default thành 0 hoặc known enum không?
9. **Kiểm retries:** Mapping errors có bị coi là transient và retry liên tục không?
10. **Giảm ảnh hưởng:** Fail closed critical commands, dùng read-only fallback nếu contract cho phép, không làm giả “thành công”.
11. **Sửa có kiểm soát:** Cập nhật provider/consumer schema, version, adapter mapping, tests và rollout; không dùng heuristic “đoán đơn vị” cho mọi response.
12. **Theo dõi sau fix:** Contract validation success rate, unknown enum rate, decimal mismatch, reconciliation của các operations bị ảnh hưởng.

### 37.1. Không sửa bằng cách đổi timezone máy chủ

Nếu lỗi nằm ở field thiếu offset, thay `TZ` của container từ UTC sang Asia/Ho_Chi_Minh có thể làm một case trông đúng nhưng phá các endpoints khác. Sửa **wire contract và parser** bằng timezone tường minh; test nhiều zones và DST.

### 37.2. Không sửa bằng cách round tất cả giá về hai số thập phân

Nếu vendor gửi `19.999` nhưng contract chỉ cho hai decimal digits, auto-round sang `20.00` có thể che breaking change và đổi nghĩa tiền/thuế. Chỉ round khi hợp đồng nói rõ đây là bước được phép; nếu không thì reject/quarantine và đối soát.

### 37.3. Không sửa bằng cách map mọi enum lạ thành CONFIRMED

Một value mới có thể là `PENDING_MANUAL_APPROVAL`, `FRAUD_REVIEW` hoặc `CHARGEBACK`. Map unknown sang `CONFIRMED` tạo rủi ro giao hàng/hoàn tiền không được phép. Fail closed và thông báo provider về state machine change.

## 38. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “HTTP 200 nghĩa dữ liệu domain thành công.” | JSON có thể sai contract/semantic dù response 200. |
| “Mọi datetime đều dùng LocalDateTime được.” | Event instant cần offset/UTC, lịch dân sự có rules khác. |
| “2026-12-11T08:00:00 không offset thì là UTC.” | Không thể suy từ string nếu contract không nói rõ. |
| “+07:00 đồng nghĩa Asia/Ho_Chi_Minh.” | Offset là số cố định, ZoneId chứa quy tắc lịch sử/tương lai. |
| “UTC là timezone phù hợp cho mọi LocalDate.” | Ngày sinh/hạn theo lịch không nên ép UTC midnight. |
| “Một ngày luôn là 24 giờ.” | Ngày lịch theo DST zone có thể 23/25 giờ. |
| “atZone tự giải quyết gap/overlap đúng nghiệp vụ.” | Nó có default behavior, không thay business decision. |
| “Lưu offset đủ cho lịch lặp hàng năm.” | DST/timezone rule có thể đổi; cần ZoneId. |
| “Epoch 1700000000 chắc là giây do có 10 chữ số.” | Unit phải được quy định, không đoán bằng độ dài. |
| “Instant nano precision bảo đảm database giữ nano.” | Storage/transport có thể truncate; contract precision cần test. |
| “Chỉ dùng ISO 8601 là mọi parser đều hiểu giống nhau.” | ISO/profile/offset/precision/leap second support khác nhau. |
| “UTC timestamp chỉ cần so sánh raw string.” | Offsets khác nhau có thể cùng instant; compare trên timeline. |
| “double đủ cho tiền vì số nhỏ.” | Binary floating-point vẫn có sai số decimal. |
| “new BigDecimal(0.1) là chính xác 0.1.” | Constructor phản ánh chính xác giá trị binary double. |
| “BigDecimal.equals và compareTo tương đương.” | equals xét scale, compareTo xét số học. |
| “BigDecimal tự kiểm currency/rounding.” | Cần domain rules, unit, range, scale và currency. |
| “Số tiền lúc nào cũng có hai chữ số thập phân.” | Minor units/financial contract khác nhau theo currency/product. |
| “JSON number lớn luôn an toàn qua mọi SDK.” | JavaScript Number chỉ bảo toàn mọi integer trong safe range ±(2^53−1). |
| “Số ID chỉ gồm digits thì nên parse long.” | ID có thể opaque và vượt long/JS safe range. |
| “Phép chia BigDecimal không cần rounding.” | Non-terminating decimal division có thể ném ArithmeticException. |
| “Đã dùng BigDecimal ở Java thì không thể mất precision.” | Intermediary có thể đã parse/serialize qua double trước. |
| “Enum mới luôn là breaking change.” | Display-only enum có thể xử lý tolerant; business semantics vẫn cần đánh giá. |
| “Unknown enum nên map thành success/default.” | Với critical state phải fail closed, không cấp quyền/side effect. |
| “@JsonEnumDefaultValue tự có hiệu lực.” | Cần feature cấu hình thích hợp và tests. |
| “READ_UNKNOWN_ENUM_VALUES_AS_NULL an toàn.” | Có thể làm mất khác biệt unknown/null/missing. |
| “Có String field tức JSON token chắc chắn là string.” | Jackson có thể coercion; cần strict JSON type validation. |
| “Thêm enum rồi retry nhiều lần sẽ hết lỗi.” | Unknown enum thường là contract evolution, không phải transient network lỗi. |
| “Có OpenAPI format: date-time là mọi nghĩa thời gian rõ.” | Cần profile, offset, precision, range, timezone semantics. |
| “OpenAPI enum list được thêm value không ảnh hưởng SDK.” | Generated Java closed enum có thể fail deserialize. |
| “Không gửi amount thì Java int/long mặc định 0 là ổn.” | Missing/null cần phân biệt số 0 hợp lệ. |
| “Regex redact JSON body đủ an toàn.” | Nested/encoded schema và unknown fields có thể làm lộ thông tin. |
| “Parser có thể chấp nhận JSON number vô hạn mà không tốn tài nguyên.” | Cần body/parser constraints chống DoS. |

## 39. Checklist triển khai contract dữ liệu production

1. **Field semantics:** Mỗi field datetime/amount/status có ý nghĩa được ghi trong contract?
2. **Temporal types:** Event instant, local date, wall time, zone-aware schedule được phân biệt?
3. **Timezone:** Không dùng `ZoneId.systemDefault()` làm default ngầm cho dữ liệu tích hợp?
4. **Wire format:** Ngày giờ có profile rõ, offset/`Z` bắt buộc khi cần instant?
5. **Precision:** Fractional digits/milli/micro/nano và truncation/rounding đã thống nhất?
6. **Epoch:** Các numeric timestamps có unit và range rõ, không đoán bằng số chữ số?
7. **DST:** Có xử lý gap/overlap cho lịch dân sự ở vùng đổi giờ?
8. **Zone rules:** IANA `ZoneId`/tzdb update/offset consistency được kiểm thử?
9. **Intervals:** Inclusive/exclusive và end-of-day semantics nhất quán?
10. **Clock skew:** Expiry/deadline có safety policy phù hợp, không sửa timestamp tùy tiện?
11. **Decimal:** Amount/rate cần chính xác dùng `BigDecimal`/decimal contract, không qua `double`?
12. **Currency:** Amount đi với currency/units/minor units và supported codes?
13. **Rounding:** Có quy định mode, bước làm tròn, precision trung gian và golden fixtures?
14. **Ranges:** Validate min/max, integer overflow, decimal scale/precision?
15. **Large IDs:** Opaque IDs không parse thành số khi không cần; an toàn qua JS/intermediary?
16. **JSON numeric type:** Decimal string/number/integer type đúng contract, không coercion mù?
17. **Unknown enum:** Policy theo từng field: fail, UNKNOWN hoặc preserve raw?
18. **Critical states:** Unknown payment/authorization/risk status có fail closed và không side effect?
19. **Malformed enum:** Numeric/null/empty/case mismatch bị xử lý riêng, không lẫn future value?
20. **Jackson:** `JavaTimeModule`/date serialization/unknown enum features đặt theo adapter/version?
21. **Required fields:** Missing/null/default được validate, không tự biến thành 0/confirmed?
22. **Duplicate JSON fields:** Parser có strict duplicate policy cho critical data?
23. **Resource limits:** HTTP body/parser depth/number length/string length/collections có bounds?
24. **DTO mapping:** Wire DTO tách domain model, semantic validation xảy ra trước business action?
25. **HTTP errors:** Contract decode errors tách transport/HTTP status/retry policy?
26. **Logging:** Không dump raw response, personal data, amount hoặc dynamic enum vào metric labels?
27. **Generated SDK:** Đã test date-time/BigDecimal/enum mapping với code generator/version thật?
28. **Provider fixtures:** Golden tests cho timestamp offset/DST, decimal boundary và unknown enum?
29. **Integration tests:** HTTP 200 nhưng contract sai có bị reject an toàn và không retry mù?
30. **Versioning:** Provider đổi unit/type/enum semantics có compatibility plan và cảnh báo?
31. **Rollout:** Có canary monitoring contract validation success, không chỉ HTTP 2xx?
32. **Ownership:** Có domain/API owner phê duyệt currency/timezone/rounding/enum policies?

## 40. Bài tập tình huống tổng hợp

**Bối cảnh:** Order Service dùng Spring RestClient/WebClient và JDK HttpClient để tích hợp Order History và Payment. Hợp đồng cũ trả:

```json
{
  "id": "9007199254740993",
  "paidAt": "2026-11-01T01:30:00-04:00",
  "deliveryDate": "2026-11-03",
  "amount": "19.99",
  "currency": "USD",
  "state": "PAID"
}
```

Trong một lần rollout, provider:

- Đổi `paidAt` sang `2026-11-01T01:30:00` (không offset).
- Đổi `amount` thành JSON number `19.99`.
- Thêm state `PAID_PENDING_REVIEW`.
- Một intermediary chuyển `id` thành JavaScript `Number` trước khi trả response.
- Một số client chạy ở UTC, một số ở `America/New_York`.

**Câu hỏi:**

1. Vì sao timestamp mới không đủ thông tin để xác định một `Instant`?
2. Tại `America/New_York` ngày 01/11/2026, `01:30` có thể tương ứng bao nhiêu instants?
3. Nếu provider vẫn muốn gửi wall time, cần thêm field nào để phân biệt gap/overlap?
4. Vì sao client chạy ở UTC và New York có thể tạo output khác nhau nếu dùng system-default timezone?
5. Có thể chấp nhận JSON number `19.99` khi hợp đồng cũ nói amount là decimal string không?
6. Dữ liệu nào có nguy cơ mất precision khi intermediary dùng JavaScript Number?
7. Nên dùng Java type nào cho `id` và cho `amount`?
8. Có được map `PAID_PENDING_REVIEW` thành `PAID` để giữ tính tương thích không?
9. Nếu client dùng `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE`, cần kiểm thêm điều gì về business action?
10. Lỗi parse/semantic contract này có nên đưa vào `retryWhen(max(3))` không?
11. Những golden tests nào cần bổ sung vào CI provider và consumer?
12. Dashboard nào giúp phát hiện rollout gây lỗi dù tỷ lệ HTTP 2xx không đổi?

**Gợi ý lời giải:**

- `LocalDateTime` thiếu offset/zone nên không xác định instant. Ở DST overlap New York, `2026-11-01T01:30` có **hai offsets hợp lệ** (−04:00 và −05:00); cần giữ offset hoặc một disambiguation policy rõ cùng IANA ZoneId.
- Không dùng system-default zone để tự đoán; ưu tiên yêu cầu provider giữ offset-aware timestamp cho event.
- JSON number không tự tương thích khi contract yêu cầu string; cần migration/version và tests. Số `id` lớn hơn safe integer của JavaScript nên có thể mất precision; giữ opaque ID dưới dạng string end-to-end.
- Với tiền, dùng decimal wire representation có policy và `BigDecimal` ở domain. Dữ liệu đã qua Number không chắc giữ được decimal/large integers ban đầu.
- `PAID_PENDING_REVIEW` không phải `PAID`; preserve raw hoặc fail, **không cho shipping/refund** cho đến khi state được hiểu.
- Contract violations không phải transient network errors; phân loại riêng, cảnh báo upstream và không retry mù.
- Golden tests nên bao gồm DST gap/overlap, offset, amount type/scale, integer > 2^53, unknown enum, missing/null, malformed JSON và critical command fail-closed.
- Theo dõi **semantic validation failure rate** theo route/schema version/consumer build, không chỉ HTTP success rate.

## 41. Tổng kết

Một HTTP client đáng tin cậy không chỉ cần biết khi nào **gửi lại request**; nó còn phải bảo đảm **dữ liệu đọc được có đúng ý nghĩa mà nghiệp vụ mong đợi hay không**.

- **Ngày giờ:** `Instant`, `OffsetDateTime`, `ZonedDateTime`, `LocalDate` và `LocalDateTime` mô tả những ngữ nghĩa khác nhau. UTC, offset và IANA zone ID không được tráo đổi. DST có gap/overlap; epoch timestamps cần unit/precision tường minh.
- **Độ chính xác số:** JSON number không bảo đảm mọi intermediary giữ chính xác decimal/large integers. Với tiền và phép tính decimal, dùng `BigDecimal` cùng currency, bounds, scale và rounding policy; với opaque IDs lớn, string thường an toàn hơn number.
- **Enum không nhận diện:** Có thể fail, dùng `UNKNOWN` hoặc preserve raw theo ý nghĩa field. Unknown display value có thể render an toàn; unknown payment/authorization state **phải fail closed**, không tự biến thành quyền hoặc thành công.
- **Hợp đồng JSON:** Missing, null, numeric zero, empty, type coercion và duplicate keys cần xử lý riêng. Wire DTO và domain model nên có lớp validation rõ.
- **HTTP adapter:** Status `200` chỉ là thành công giao thức; JSON decode, semantic validation và domain authorization vẫn có thể thất bại. Không retry contract errors như lỗi mạng transient.
- **Kiểm thử:** Golden fixtures cho offset/DST, epoch units, decimal/rounding, JS safe integers, enum mới, null/missing và HTTP 200 với payload sai. Đo semantic contract outcomes và kiểm soát thay đổi schema qua versioning.

Trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, nguyên tắc cuối cùng là: **không đoán múi giờ, không âm thầm làm tròn giá trị cần chính xác và không biến giá trị enum chưa biết thành quyết định nghiệp vụ đã biết**. Các ranh giới rõ ràng giữa wire contract, validation và domain logic chính là nền tảng cho tích hợp HTTP tin cậy.

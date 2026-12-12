# Quản lý timezone, locale và cách biểu diễn timestamp

## 1. Vì sao một integration test có thể xanh ở máy này nhưng đỏ ở CI?

Một API nhận lịch giao hàng `2026-11-01 01:30`, lưu sự kiện vào PostgreSQL, phát message qua Kafka và hiển thị cho người dùng ở New York. Cùng chuỗi ký tự ấy có thể biểu thị **hai thời điểm khác nhau** vì hôm đó New York chuyển từ giờ mùa hè sang giờ chuẩn. Nếu API không nhận timezone hoặc offset, không thể biết người dùng muốn lần `01:30` nào.

Một trường hợp khác: code dùng `LocalDateTime.now()`, PostgreSQL dùng `CURRENT_TIMESTAMP`, JSON serializer tự chọn timezone của JVM còn CI chạy ở UTC. Test so hai chuỗi timestamp có thể pass trên laptop ở `Asia/Ho_Chi_Minh` nhưng fail trên runner dùng `UTC`. Một test khác parse số tiền `1.234,50` theo locale `en-US` rồi nhận giá trị sai.

Trong chương **Thời gian và tính xác định** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, mục tiêu là học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa **API, service, database, messaging và phụ thuộc ngoài**, thực hành **JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu** để tạo bộ test ổn định trong CI. Với thời gian, tính xác định đòi hỏi biết **thành phần nào sở hữu đồng hồ, timezone, locale và kiểu dữ liệu**, không chỉ đặt một property `UTC`.

Một integration test đúng phải chứng minh chuỗi:

```text
Client input (timestamp + offset/zone + locale context)
    -> HTTP parser / validation
    -> application domain representation
    -> PostgreSQL transaction and JDBC/ORM mapping
    -> event JSON / Kafka producer / consumer
    -> read model / API response
    -> user-visible presentation
```

**Thông điệp cốt lõi:** thời điểm tuyệt đối (*instant*), giờ trên đồng hồ địa phương (*local date-time*), quy tắc vùng thời gian (*timezone*) và quy ước hiển thị (*locale*) là **bốn khái niệm khác nhau**. Test chỉ đáng tin khi chúng được phân biệt xuyên suốt các boundary.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `Instant`, `LocalDate`, `LocalDateTime`, `OffsetDateTime`, `ZonedDateTime` và `Duration`.
2. Chọn chuẩn truyền timestamp qua REST, JSON, Kafka và PostgreSQL mà không làm mất ý nghĩa.
3. Xác định vai trò khác nhau của `ZoneId`, UTC offset, DST và IANA timezone database.
4. Kiểm thử giờ **không tồn tại** (DST gap), giờ **xuất hiện hai lần** (DST overlap), ranh giới ngày/tháng và lịch định kỳ.
5. Phân biệt `Locale` (ngôn ngữ/format) với `ZoneId` (quy tắc vùng giờ).
6. Thiết kế API chấp nhận timestamp hợp lệ, từ chối dữ liệu mơ hồ và không tự suy timezone của server.
7. Xác minh `TIMESTAMP WITH TIME ZONE` và `TIMESTAMP WITHOUT TIME ZONE` của PostgreSQL qua JDBC thật.
8. Dùng `Clock` được inject, `Clock.fixed` và JUnit để kiểm tra thời gian mà không phụ thuộc máy chạy.
9. Kiểm chứng JSON Jackson, date filtering, timezone người dùng, Kafka event-time và timestamp precision.
10. Thiết lập CI với timezone/locale cố định hoặc chạy ma trận timezone để phát hiện hidden defaults.

## 2. Bốn khái niệm phải tách rõ

| Khái niệm | Ví dụ | Câu hỏi được trả lời |
|---|---|---|
| **Instant** | `2026-11-01T05:30:00Z` | Sự kiện xảy ra ở thời điểm tuyệt đối nào trên timeline? |
| **Local date-time** | `2026-11-01 01:30` | Đồng hồ tại một nơi hiển thị số nào, **chưa** gắn nơi/offset? |
| **UTC offset** | `-04:00`, `+07:00` | Thời gian địa phương lệch UTC bao nhiêu **ở một thời điểm**? |
| **Time zone (ZoneId)** | `America/New_York`, `Asia/Ho_Chi_Minh` | Theo quy tắc lịch sử/tương lai, offset tại thời điểm đó là bao nhiêu? |
| **Locale** | `vi-VN`, `en-US`, `de-DE` | Chuỗi ngày, tên tháng, số và ngôn ngữ nên hiển thị/parse thế nào? |

Ví dụ: cùng một instant `2026-11-01T05:30:00Z` được biểu diễn thành:

```text
UTC instant:       2026-11-01T05:30:00Z
New York:          2026-11-01 01:30 at -04:00
Ho Chi Minh City:  2026-11-01 12:30 at +07:00
```

Ba cách biểu diễn cùng nói về **một** thời điểm. Không phải ba event.

### 2.1. Offset không bằng timezone

`-04:00` chỉ là độ lệch cố định. `America/New_York` là tập quy tắc có thể đổi giữa `-05:00` và `-04:00` theo ngày, và từng đổi trong lịch sử. Không nên lưu `-05:00` để biểu diễn “toàn bộ lịch làm việc ở New York” vì nhiều ngày khác có offset khác.

`Asia/Ho_Chi_Minh` hiện dùng offset `+07:00` không thay đổi theo mùa, nhưng vẫn nên lưu tên IANA zone khi yêu cầu là “lịch hằng ngày ở thành phố này”, vì offset không mang đầy đủ danh tính/quy tắc của vùng.

### 2.2. Locale không có nghĩa timezone

Locale `vi-VN` không bảo đảm người dùng ở Việt Nam; có người dùng nói tiếng Việt đang ở New York. `en-US` không đồng nghĩa `America/New_York`. Một khách hàng có thể đặt:

```text
display locale = vi-VN
preferred zone = America/Los_Angeles
business currency = USD
```

Ba thuộc tính độc lập và cần test riêng nếu sản phẩm hỗ trợ.

## 3. Chọn kiểu trong Java `java.time` theo ý nghĩa dữ liệu

| Kiểu | Mang thông tin gì? | Trường hợp phù hợp | Nguy cơ khi dùng sai |
|---|---|---|---|
| `Instant` | Điểm tuyệt đối trên timeline | createdAt, processedAt, audit, event occurrence | Không tự mô tả giờ hiển thị theo user |
| `OffsetDateTime` | Local datetime + offset tại thời điểm đó | API timestamp yêu cầu offset | Không ghi được toàn bộ quy tắc zone tương lai |
| `ZonedDateTime` | Local datetime + IANA ZoneId + resolved offset | Lịch theo địa phương, hiển thị ở zone cụ thể | Phụ thuộc quy tắc tzdb khi chuyển thời điểm |
| `LocalDateTime` | Date + time, **không offset/zone** | Giờ nhập trên lịch trước khi resolve; SQL TIMESTAMP local | Mơ hồ quanh DST; không nên đại diện event occurrence |
| `LocalDate` | Ngày trên lịch | Ngày sinh, business date, ngày đặt lịch | Không là instant; phụ thuộc zone khi lấy phạm vi ngày |
| `LocalTime` | Giờ trong ngày | Giờ mở cửa/lịch hằng ngày | Có thể không tồn tại hoặc trùng ở ngày DST |
| `Duration` | Khoảng thời gian chính xác theo giây/nano | Timeout, TTL, elapsed time | 24 giờ không luôn bằng một ngày lịch địa phương |
| `Period` | Khoảng năm/tháng/ngày theo lịch | Gia hạn theo tháng, ngày tháng | Không tương đương số giây cố định |
| `ZoneId` | Rule set của vùng thời gian | Lịch theo vùng, chuyển instant để hiển thị | tzdb có thể cập nhật |
| `ZoneOffset` | Offset cố định | Timestamp dạng `+07:00` | Không là định nghĩa timezone đầy đủ |
| `Clock` | Nguồn thời gian + zone | Inject để test deterministic | Không thay đồng hồ ở DB, broker hoặc provider ngoài |

### Ví dụ chuyển đổi rõ ràng

```java
import java.time.*;

Instant occurred = Instant.parse("2026-11-01T05:30:00Z");
ZoneId newYork = ZoneId.of("America/New_York");
ZoneId hcm = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime nyTime = occurred.atZone(newYork);
ZonedDateTime hcmTime = occurred.atZone(hcm);

System.out.println(nyTime);
// 2026-11-01T01:30-04:00[America/New_York]

System.out.println(hcmTime);
// 2026-11-01T12:30+07:00[Asia/Ho_Chi_Minh]

assert occurred.equals(nyTime.toInstant());
assert occurred.equals(hcmTime.toInstant());
```

Các dòng `assert` Java chỉ chạy nếu enable JVM assertions (`-ea`); trong JUnit thực nên dùng AssertJ/JUnit assertions. Ví dụ chỉ minh họa phép chuyển.

## 4. Timestamp trên wire: phải ghi rõ offset hoặc UTC

### 4.1. Các biểu diễn nên phân biệt

```text
2026-06-01T09:30:00Z               # rõ UTC
2026-06-01T16:30:00+07:00          # rõ offset; cùng instant
2026-06-01T09:30:00                 # KHÔNG có zone/offset
2026-06-01 09:30:00                 # không theo RFC3339 profile thường dùng
2026-06-01                        # chỉ là date
1780306200                        # số epoch: đơn vị? seconds hay millis?
```

Với API event timestamp là **một instant**, hợp đồng tốt thường chọn ISO 8601/RFC 3339 có offset, ưu tiên UTC `Z` để đơn giản. Ví dụ:

```json
{
  "orderId": "f6b39be8-0e7a-4fa2-a2a1-a21da7a0c8bd",
  "createdAt": "2026-06-01T09:30:00Z"
}
```

Nếu API chấp nhận offset khác UTC, server cần normalize về `Instant`:

```java
Instant a = OffsetDateTime
    .parse("2026-06-01T09:30:00Z")
    .toInstant();

Instant b = OffsetDateTime
    .parse("2026-06-01T16:30:00+07:00")
    .toInstant();

assert a.equals(b);
```

**Không dùng** `LocalDateTime.parse("...")` rồi gắn `ZoneId.systemDefault()` để “đoán” timestamp của khách. Điều đó khiến behavior phụ thuộc server/JVM/CI, không phụ thuộc ý định người dùng.

### 4.2. Các định dạng gây mất thông tin

| Dạng | Điều bị mất | Giải pháp |
|---|---|---|
| `2026-06-01T16:30:00` | Không biết vùng/offset | Nhận thêm `zoneId` và policy resolve hoặc yêu cầu offset |
| `06/01/2026` | Mơ hồ ngày/tháng theo locale | Chuẩn contract `yyyy-MM-dd` trên wire |
| `01/06/26 16:30` | Mơ hồ năm, format, zone | Không dùng làm machine-to-machine timestamp |
| Epoch number không ghi units | Seconds/millis/micros/nanos lẫn nhau | Đặt tên `epochMillis` và validate range |
| Local timestamp từ server | Giấu default zone | Normalize `Instant` và test dưới nhiều JVM timezone |

### 4.3. Độ chính xác trên wire

`2026-06-01T09:30:00Z` và `2026-06-01T09:30:00.000Z` cùng instant. `Instant.parse`/`Instant.equals` có thể chứng minh điều đó; so chuỗi literal sẽ fail không cần thiết nếu contract không bắt buộc số chữ số fractional.

Nếu schema quy định cố định microseconds hoặc milliseconds, hãy test formatter theo rule rõ. Nếu không, assert semantic equality của thời điểm và chỉ test chuỗi canonical tại **một** serialization boundary.

## 5. DST: “giờ địa phương không tồn tại” (gap)

Ở `America/New_York`, ngày **08/03/2026** đồng hồ đổi từ `01:59:59` sang `03:00:00`. Vì vậy `2026-03-08 02:30` **không tồn tại** tại địa phương.

```text
Local wall clock (New York, 2026-03-08)
01:59:59 -05:00
03:00:00 -04:00
          ^ 02:00–02:59 skipped
```

### 5.1. Java resolve gap mặc định có thể tự đẩy giờ

```java
import java.time.*;

ZoneId zone = ZoneId.of("America/New_York");
LocalDateTime requested = LocalDateTime.of(
    2026, 3, 8, 2, 30
);

ZonedDateTime lenient = requested.atZone(zone);

System.out.println(lenient);
// 2026-03-08T03:30-04:00[America/New_York]
```

`LocalDateTime.atZone` có chính sách resolve gap bằng cách chuyển tới giờ hợp lệ sau gap. Đây có thể là behavior đúng cho một sản phẩm, nhưng **không tự mặc định đúng cho đặt lịch**: người dùng nhập 02:30 có thể muốn API trả 422 vì giờ không tồn tại.

### 5.2. Kiểm tra gap bằng ZoneRules

```java
import java.time.*;
import java.time.zone.ZoneRules;
import java.util.List;

ZoneId zone = ZoneId.of("America/New_York");
LocalDateTime local = LocalDateTime.of(2026, 3, 8, 2, 30);

ZoneRules rules = zone.getRules();
List<ZoneOffset> offsets = rules.getValidOffsets(local);

// 0 offsets => local time nằm trong gap.
if (offsets.isEmpty()) {
    throw new IllegalArgumentException(
        "Local date-time does not exist in this zone"
    );
}
```

Tùy nghiệp vụ, có thể:

1. **Reject gap** (phù hợp với lịch hẹn cần đúng giờ người dùng chọn).
2. **Shift forward** theo quy tắc công bố (ví dụ job chạy lúc 03:30).
3. **Skip occurrence** trong schedule daily (job 02:30 không chạy ngày ấy).

Mỗi policy cần test ở ranh giới ứng dụng và lịch, thay vì tin tưởng mặc định của thư viện.

## 6. DST: “giờ xuất hiện hai lần” (overlap)

Ở `America/New_York` ngày **01/11/2026**, đồng hồ lùi từ `02:00` theo offset `-04:00` về `01:00` theo offset `-05:00`. Vì thế `2026-11-01 01:30` có **hai** thời điểm hợp lệ.

```text
First  01:30 -04:00 = 2026-11-01T05:30:00Z
Second 01:30 -05:00 = 2026-11-01T06:30:00Z
Difference = 1 hour
```

### 6.1. Không chọn ngẫu nhiên lần 01:30 nào

```java
ZoneId zone = ZoneId.of("America/New_York");
LocalDateTime local = LocalDateTime.of(2026, 11, 1, 1, 30);

List<ZoneOffset> possible =
    zone.getRules().getValidOffsets(local);

assert possible.size() == 2;

Instant first = local.atOffset(possible.get(0)).toInstant();
Instant second = local.atOffset(possible.get(1)).toInstant();

assert Duration.between(first, second)
    .equals(Duration.ofHours(1));
```

Ứng dụng nên yêu cầu người dùng chọn offset/lần occurrence, hoặc công bố policy **earlier/later offset**. Đừng để order của danh sách offsets vô tình trở thành business policy mà không có test/contract.

### 6.2. ISO timestamp đã có offset giải quyết overlap

Hai chuỗi sau là unambiguous:

```text
2026-11-01T01:30:00-04:00  -> 05:30Z
2026-11-01T01:30:00-05:00  -> 06:30Z
```

Nếu client còn gửi `zoneId=America/New_York`, có thể kiểm tra **offset có hợp lệ theo zone tại local time không**. Một offset giả như `+07:00` đi cùng New York phải bị reject nếu contract yêu cầu consistency giữa hai trường.

## 7. Khi cần timestamp và khi cần business local date-time

### Event occurrence

`createdAt`, `paidAt`, `processedAt`, `messageReceivedAt` đại diện **thời điểm đã xảy ra** → ưu tiên `Instant` (hoặc `OffsetDateTime` có offset explicit trên API).

### Lịch hẹn tương lai

`appointment = 09:00 mỗi thứ Hai tại Europe/Berlin` không thể lưu chỉ là một `Instant` cho mọi tương lai. Cần:

```json
{
  "localTime": "09:00:00",
  "daysOfWeek": ["MONDAY"],
  "zoneId": "Europe/Berlin",
  "dstPolicy": "STRICT_OR_SKIP"
}
```

Khi tính occurrence cụ thể, resolve `LocalDate` + `LocalTime` theo `ZoneId`, dùng tzdb rules, sau đó mới chuyển `Instant` để enqueue/send.

### Date-only

Ngày sinh, hạn hợp đồng theo lịch, business settlement date thường nên dùng `LocalDate` (có thể kèm business zone). Nếu ép `LocalDate` thành midnight UTC rồi hiển thị ở vùng âm offset, ngày có thể bị chuyển thành ngày trước đó.

### 7.1. Tại sao `Instant` và `LocalDateTime` không thay thế nhau?

`Instant` không cho biết “9 giờ sáng New York” đối với một sự kiện chưa có ngày. `LocalDateTime` không cho biết thời điểm tuyệt đối của một giao dịch đã hoàn tất. Lỗi thường phát sinh khi dùng một kiểu duy nhất cho cả **lịch** và **audit**.

## 8. Lọc dữ liệu theo “ngày của người dùng” phải tính ranh giới bằng zone

Giả sử API `GET /orders?date=2026-11-01` phải trả đơn được tạo trong **ngày 01/11/2026 theo New York**. Ngày đó dài **25 giờ** vì DST overlap.

### Cách đúng: nửa mở [start, end)

```java
LocalDate date = LocalDate.of(2026, 11, 1);
ZoneId zone = ZoneId.of("America/New_York");

Instant start = date.atStartOfDay(zone).toInstant();
Instant end = date.plusDays(1)
    .atStartOfDay(zone)
    .toInstant();

long hours = Duration.between(start, end).toHours();
assert hours == 25;
```

Query PostgreSQL:

```sql
SELECT order_id, created_at
FROM orders
WHERE created_at >= :startInstant
  AND created_at <  :endInstant
ORDER BY created_at;
```

Dùng `created_at >= start AND created_at < end` (half-open interval) thay vì `BETWEEN` inclusive ở cả hai đầu. Record đúng `end` phải thuộc ngày tiếp theo, không xuất hiện ở cả hai ngày.

### 8.1. Vì sao cộng 24 giờ sai?

```java
Instant wrongEnd = start.plus(Duration.ofHours(24));
```

Ngày DST spring-forward có thể dài **23 giờ**, fall-back **25 giờ**; `start + 24h` bỏ sót hoặc lấy dư dữ liệu.

| Ngày tại New York | Độ dài theo instant |
|---|---|
| 2026-03-08 (bắt đầu daylight saving) | 23 giờ |
| 2026-11-01 (kết thúc daylight saving) | 25 giờ |
| Ngày bình thường | 24 giờ |

Một bài test lọc theo ngày nên có record ở **ngay trước start**, **đúng start**, **ngay trước end**, **đúng end** để xác minh boundary. Tùy precision DB, chọn thời điểm gần biên ở đơn vị hỗ trợ (ví dụ 1 microsecond trước end đối với PostgreSQL).

## 9. `Duration` khác `Period` và lịch định kỳ

Trong Java:

```java
ZonedDateTime beforeDst = ZonedDateTime.of(
    2026, 3, 7, 12, 0, 0, 0,
    ZoneId.of("America/New_York")
);

ZonedDateTime nextCalendarDay =
    beforeDst.plusDays(1);

ZonedDateTime after24Hours =
    beforeDst.plus(Duration.ofHours(24));
```

Trong ngày chuyển DST, hai kết quả có thể khác **giờ trên đồng hồ**:

- `plusDays(1)` giữ semantics ngày lịch, thường vẫn 12:00 local.
- `plus(Duration.ofHours(24))` giữ 24 giờ elapsed time, có thể thành 13:00 local.

**Timeout** thường là `Duration` dựa trên elapsed time. **Ngày đến hạn theo lịch** cần `LocalDate`/`Period` và business ZoneId. **Job lúc 08:00 mỗi ngày** cần chính sách timezone+DST, không đơn giản schedule mỗi 86.400 giây.

### 9.1. Cron và scheduler

Một job chạy lúc `02:30` tại New York có ngày không có 02:30. Một job lúc `01:30` có ngày 01:30 xuất hiện hai lần. Scheduler có thể skip, shift, run once hoặc run twice tùy engine/version/config.

Đừng giả định cron “đúng giờ mỗi ngày” là đúng mà không test transition. Test nên inject scheduler clock hoặc cung cấp schedule evaluation component độc lập để kiểm tra **expected next execution instants** qua ngày DST. Nếu dùng Spring `@Scheduled`, kiểm tra timezone property và version của cron implementation cụ thể.

## 10. Locale là quy tắc hiển thị/parse, không là storage schema

Cùng ngày có thể hiển thị:

```text
vi-VN:  01/06/2026 (theo pattern ứng dụng)
en-US:  06/01/2026 (nếu dùng MM/dd/yyyy)
de-DE:  01.06.2026 (nếu dùng dd.MM.yyyy)
Wire:   2026-06-01
```

**Đừng lấy các chuỗi trên làm kết quả mặc định bảo đảm từ JDK**: localized patterns phụ thuộc `DateTimeFormatter`/CLDR data/JDK version và cấu hình ứng dụng. Nếu sản phẩm yêu cầu format chính xác, dùng formatter pattern/locale explicit rồi test exact. Nếu chỉ yêu cầu diễn giải semantic, test roundtrip date.

### 10.1. Locale Java

```java
Locale vi = Locale.forLanguageTag("vi-VN");
Locale en = Locale.forLanguageTag("en-US");

LocalDate date = LocalDate.of(2026, 6, 1);

DateTimeFormatter uiFormatter =
    DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG)
        .withLocale(vi);

String display = uiFormatter.format(date);

assert date.equals(LocalDate.parse(
    date.toString(), DateTimeFormatter.ISO_LOCAL_DATE
));
```

`Locale.forLanguageTag("vi-VN")` là BCP 47. Java `Locale` không tự chứa ZoneId. Khi cần cả hai, nhận cấu hình riêng:

```java
record UserPresentationSettings(
    Locale locale,
    ZoneId zoneId
) {}
```

### 10.2. Decimal separator và số tiền

`1,234.50` có thể là một nghìn hai trăm ba mươi tư phẩy năm mươi theo locale `en-US`; `1.234,50` thường theo `de-DE`. Không parse số tiền trên wire bằng `Double.parseDouble` sau khi thay dấu thủ công.

```java
Locale german = Locale.forLanguageTag("de-DE");

NumberFormat format = NumberFormat.getNumberInstance(german);
Number parsed = format.parse("1.234,50");

BigDecimal amount = new BigDecimal(parsed.toString());
```

**Lưu ý:** một số `NumberFormat` implementations trả `Double` và có thể mất precision. Với tiền, nên parse theo contract/`DecimalFormat#setParseBigDecimal(true)` hoặc nhận JSON numeric/string decimal chuẩn rõ:

```java
DecimalFormat df = (DecimalFormat)
    NumberFormat.getNumberInstance(german);
df.setParseBigDecimal(true);

BigDecimal amount =
    (BigDecimal) df.parse("1.234,50");
```

Trong service/API, giữ numeric schema và `BigDecimal`; locale là bước presentation/ingress có contract. Test tránh assert formatted grouping whitespace nếu CLDR/JDK không được pin; một số locales dùng non-breaking space hoặc narrow no-break space.

## 11. Locale trong HTTP: Accept-Language không chọn timezone

Header:

```http
GET /api/orders/42 HTTP/1.1
Accept-Language: vi-VN,vi;q=0.9,en;q=0.5
```

Có thể chọn ngôn ngữ và cách format message; **không nên lấy header này làm time zone**. Người dùng có thể đăng nhập ở nhiều quốc gia và trình duyệt thay đổi language mà business deadline vẫn dựa vào billing zone.

### Chính sách nên rõ

- `Accept-Language` chọn locale hiển thị nếu user profile chưa có preference.
- `zoneId` lấy từ account/user settings hoặc input đã validate.
- API machine-readable dùng ISO date/timestamp trên wire, không phụ thuộc Accept-Language.
- Thông báo lỗi có thể dịch; **error code** vẫn là machine-stable (`INVALID_TIME_ZONE`, `AMBIGUOUS_LOCAL_TIME`).
- Không dùng `Locale.getDefault()` để parse client input mà không có contract.
- Locale fallback theo supported locales, không tin mọi language tag đều được hỗ trợ.

### Case kiểm thử

Gọi cùng endpoint với `Accept-Language: vi-VN` và `en-US`; assert `createdAt` ISO timestamp hoặc `eventId` giữ nguyên, chỉ label/user-visible formatted field thay đổi theo formatter đã định nghĩa.

## 12. Case conversion và Locale.ROOT

Trong các hệ thống có payload, enum, headers và identifiers, biến đổi chữ hoa/thường theo locale mặc định có thể tạo lỗi khó tái hiện. Một ví dụ nổi tiếng là Turkish locale với chữ `I/i`.

```java
Locale tr = Locale.forLanguageTag("tr-TR");

String raw = "IDENTIFIER";
String userText = raw.toLowerCase(tr);
String machineValue = raw.toLowerCase(Locale.ROOT);
```

Không dùng `String.toLowerCase()` không tham số để normalize enum, currency code, SQL identifier hoặc protocol token nếu điều đó phụ thuộc locale mặc định. Dùng `Locale.ROOT` cho case normalization **không mang ý nghĩa ngôn ngữ người dùng**. Với security-sensitive canonicalization, việc lowercase có thể không đủ: sử dụng validation và normalization đúng tiêu chuẩn của identifier.

Test dưới `tr-TR` rất hiệu quả để phát hiện hidden locale assumptions.

## 13. Jackson và Spring Boot: serialize thời điểm theo contract

Một DTO event nên thể hiện timestamp là instant:

```java
import java.time.Instant;
import java.util.UUID;

public record OrderCreatedResponse(
    UUID orderId,
    Instant createdAt
) {}
```

JSON mong đợi:

```json
{
  "orderId": "f6b39be8-0e7a-4fa2-a2a1-a21da7a0c8bd",
  "createdAt": "2026-06-01T09:30:00Z"
}
```

Spring Boot thường cấu hình Jackson hỗ trợ Java Time khi dependency thích hợp hiện diện, nhưng **không nên tin vào version defaults** cho một hợp đồng public API. Kiểm thử output thực.

### 13.1. Jackson standalone minh họa

```java
ObjectMapper mapper = new ObjectMapper()
    .registerModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

OrderCreatedResponse dto = new OrderCreatedResponse(
    UUID.fromString("f6b39be8-0e7a-4fa2-a2a1-a21da7a0c8bd"),
    Instant.parse("2026-06-01T09:30:00Z")
);

String json = mapper.writeValueAsString(dto);
JsonNode root = mapper.readTree(json);

assert root.get("createdAt").asText()
    .equals("2026-06-01T09:30:00Z");
```

Khi dùng Spring Boot, hãy test chính `ObjectMapper` được Spring inject, vì custom modules, mixins, property naming và profiles có thể khác mapper standalone.

### 13.2. Property cấu hình tham khảo

```yaml
spring:
  jackson:
    serialization:
      write-dates-as-timestamps: false
```

Cấu hình này không tự ép một trường `LocalDateTime` thành instant. Nó chủ yếu điều khiển cách serializer ghi ngày giờ; **kiểu DTO vẫn quyết định semantics**. Với `OffsetDateTime`, test offset preservation hoặc normalization theo contract. Với `ZonedDateTime`, zone ID và offset có được serialize đủ hay không phụ thuộc serializer configuration; đừng giả định một ISO string có offset sẽ tự khôi phục zone ID khi deserialize.

### 13.3. Kiểm thử HTTP response thay vì chỉ ObjectMapper

Một `@JsonTest` có thể kiểm tra JSON mapping nhanh, nhưng nếu contract thực qua HTTP, `@SpringBootTest(RANDOM_PORT)` hoặc `MockMvc` qua Spring MVC giúp xác minh controller, content negotiation, authentication và Jackson config như ứng dụng. Khi cần server thật/HTTP sockets, chọn RANDOM_PORT.

## 14. Timestamp đầu vào không có offset: fail rõ ràng hơn là đoán

Nếu endpoint tạo appointment chấp nhận:

```json
{
  "localDateTime": "2026-11-01T01:30:00",
  "zoneId": "America/New_York"
}
```

đây **chưa đủ** để xác định instant vào ngày DST overlap. Nên yêu cầu thêm `preferredOffset`/`occurrence` hoặc định nghĩa policy.

### 14.1. Một resolver strict minh họa

```java
import java.time.*;
import java.util.List;

public final class StrictScheduleResolver {

    private StrictScheduleResolver() {}

    public static Instant resolve(
            LocalDateTime local,
            ZoneId zone,
            ZoneOffset selectedOffset) {

        List<ZoneOffset> valid =
            zone.getRules().getValidOffsets(local);

        if (valid.isEmpty()) {
            throw new IllegalArgumentException("DST_GAP");
        }
        if (valid.size() > 1 && selectedOffset == null) {
            throw new IllegalArgumentException("DST_AMBIGUOUS");
        }

        ZoneOffset chosen =
            selectedOffset != null ? selectedOffset : valid.get(0);

        if (!valid.contains(chosen)) {
            throw new IllegalArgumentException("OFFSET_ZONE_MISMATCH");
        }

        return local.atOffset(chosen).toInstant();
    }
}
```

Điều này làm ba trường hợp kiểm thử trở nên rõ:

1. Normal local time → đúng một offset hợp lệ.
2. Gap → từ chối `DST_GAP`.
3. Overlap → yêu cầu explicit offset và xác minh offset thuộc ZoneRules.

Nếu nghiệp vụ chọn shift/earlier/later tự động, thay resolver cho phù hợp và viết assertion cho policy ấy. Không có một đáp án chung cho mọi use case.

### 14.2. Zone ID không hợp lệ

`ZoneId.of("Not/A_Zone")` ném `DateTimeException`/`ZoneRulesException`. API nên trả 400/422 theo contract với error code ổn định, không trả stack trace. Zone ID theo IANA có thể thay đổi theo database updates; hỗ trợ list zone thông qua server API nếu sản phẩm cần.

## 15. PostgreSQL: `TIMESTAMP WITH TIME ZONE` và `WITHOUT TIME ZONE`

Tên SQL có thể gây hiểu nhầm:

| PostgreSQL type | Lưu/diễn giải | Tương ứng Java thường dùng |
|---|---|---|
| `TIMESTAMPTZ` / `TIMESTAMP WITH TIME ZONE` | Lưu một instant, normalize theo UTC nội bộ; không lưu zone ID gốc | `OffsetDateTime` qua JDBC, có thể convert sang `Instant` |
| `TIMESTAMP WITHOUT TIME ZONE` | Lưu date/time fields không gắn zone | `LocalDateTime` |
| `DATE` | Ngày lịch | `LocalDate` |
| `TIME WITHOUT TIME ZONE` | Giờ trong ngày không zone | `LocalTime` |

**PostgreSQL `timestamptz` không lưu tên `America/New_York` của input.** Khi query textual representation, PostgreSQL hiển thị theo session `TimeZone`, dù instant không đổi. Nếu cần giữ user-chosen timezone, phải lưu riêng cột `zone_id VARCHAR(...)` hoặc model tương đương.

### 15.1. Schema phù hợp cho hai loại ý nghĩa

```sql
CREATE TABLE delivery_schedule (
    schedule_id UUID PRIMARY KEY,
    requested_local_time TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    requested_zone_id VARCHAR(100) NOT NULL,
    resolved_instant TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE order_event (
    event_id UUID PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL,
    business_date DATE NOT NULL,
    business_zone_id VARCHAR(100) NOT NULL
);
```

- `requested_local_time` giữ “người dùng muốn 09:00 ngày X”.
- `requested_zone_id` giữ quy tắc vùng.
- `resolved_instant` ghi occurrence cụ thể đã được resolve.
- `created_at` ghi audit instant, không lấy local zone người dùng.
- `business_date` là ngày nghiệp vụ, không phải instant.

Migrations thực phải thêm indexes, unique/FK và constraints theo use case.

### 15.2. Không dùng `TIMESTAMP` local cho audit occurrence rồi gắn UTC tùy ý

Nếu một legacy column ghi `2026-06-01 09:30:00` mà không lưu zone/offset, migration không thể biết chắc đó là 09:30 UTC hay 09:30 +07. Đừng chuyển hàng loạt bằng giả định ẩn. Cần tài liệu provenance của dữ liệu, timezone lịch sử, migration policy và đối chiếu records trước/sau.

## 16. PostgreSQL session timezone: dạng text thay đổi, instant không đổi

Giả sử insert:

```sql
INSERT INTO order_event (
    event_id, occurred_at, business_date, business_zone_id
)
VALUES (
    'f6b39be8-0e7a-4fa2-a2a1-a21da7a0c8bd',
    TIMESTAMPTZ '2026-06-01 16:30:00+07',
    DATE '2026-06-01',
    'Asia/Ho_Chi_Minh'
);
```

Cùng row, thay session timezone:

```sql
SET TIME ZONE 'UTC';
SELECT occurred_at FROM order_event;
-- 2026-06-01 09:30:00+00

SET TIME ZONE 'Asia/Ho_Chi_Minh';
SELECT occurred_at FROM order_event;
-- 2026-06-01 16:30:00+07
```

Các dòng kết quả là minh họa với timezone/format session phù hợp; cùng một instant được biểu diễn khác. Vì vậy test không nên so chuỗi text từ `SELECT occurred_at` mà không kiểm soát session zone. Nên đọc giá trị typed JDBC và so instant.

### 16.1. `TIMESTAMP WITHOUT TIME ZONE` khác

```sql
SELECT TIMESTAMP '2026-06-01 16:30:00';
```

Giá trị này **không tự biết `+07:00`**. Đổi session timezone không tạo instant từ nó. Khi ép cast sang `timestamptz`, PostgreSQL cần một timezone để diễn giải. Vì vậy casts và comparisons giữa hai loại cột cần được viết tường minh, tránh phụ thuộc default session.

### 16.2. JDBC mapping

Với PostgreSQL JDBC, `OffsetDateTime` là mapping tiêu chuẩn cho `TIMESTAMPTZ` và `LocalDateTime` cho `TIMESTAMP`. Driver có thể trả `OffsetDateTime` với offset UTC thay vì offset đầu vào: không được dùng `equals` nếu mục tiêu là cùng instant nhưng offset thay đổi; so `toInstant()`.

`Instant` có thể được hỗ trợ khác nhau tùy ORM/driver/version. Với `JdbcTemplate` và PostgreSQL, mapping `OffsetDateTime` rõ ràng giúp giảm sự mơ hồ của `setTimestamp` và default timezone. Cần test mapping được ứng dụng thực sử dụng.

## 17. Testcontainers PostgreSQL: readback timestamp qua JDBC

Đây là một integration test minh họa. Yêu cầu ứng dụng có Flyway/Liquibase tạo bảng `order_event` theo schema mục 15.

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest
class TimestampPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("time_it");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;

    @Test
    void sameInstantSurvivesTimestampWithTimeZoneRoundTrip() {
        UUID eventId = UUID.randomUUID();
        OffsetDateTime input =
            OffsetDateTime.parse("2026-06-01T16:30:00+07:00");

        jdbc.update(
            """
            INSERT INTO order_event (
                event_id, occurred_at,
                business_date, business_zone_id
            ) VALUES (?, ?, DATE '2026-06-01',
                      'Asia/Ho_Chi_Minh')
            """,
            eventId, input
        );

        OffsetDateTime actual = jdbc.queryForObject(
            """
            SELECT occurred_at FROM order_event
            WHERE event_id = ?
            """,
            (rs, rowNum) -> rs.getObject(
                "occurred_at", OffsetDateTime.class
            ),
            eventId
        );

        assertThat(actual).isNotNull();
        assertThat(actual.toInstant())
            .isEqualTo(
                Instant.parse("2026-06-01T09:30:00Z")
            );
    }
}
```

**Test chứng minh:** insert PostgreSQL thật qua Spring datasource, đọc lại typed `TIMESTAMPTZ`, so **instant** chứ không phụ thuộc JVM default timezone hoặc offset hiển thị.

**Test chưa chứng minh:** Web/API JSON mapping, scheduling DST, Kafka serializer, DB commit sau request HTTP trên thread khác, hoặc precision nanoseconds ngoài giá trị ví dụ.

### 17.1. Kiểm tra session timezone có điều kiện

Có thể sử dụng `SET LOCAL TIME ZONE` **trong cùng transaction/connection** khi muốn test SQL representation khác, rồi query typed instant. Không chạy `SET TIME ZONE` trên pooled connection tùy ý và để state rò sang test khác; quản lý connection/transaction lifecycle. Với Testcontainers, `withEnv("TZ",...)` chỉ thay một số môi trường container, không đồng nghĩa mọi PostgreSQL session đều dùng zone đó.

## 18. Precision: nano, micro, milli và rounding

Java `Instant` hỗ trợ nanoseconds. PostgreSQL timestamps thường có precision đến **microseconds**. JSON serializers có thể giữ fractional seconds khác nhau; Kafka record timestamp API thường ở **milliseconds**.

| Boundary | Precision thường gặp | Bẫy |
|---|---|---|
| Java `Instant` | Nanoseconds | Test so exact với DB đã làm tròn/giảm precision |
| PostgreSQL timestamp | Microseconds (tùy column typmod) | Input nano bị làm tròn/điều chỉnh |
| Unix epoch millis | Milliseconds | Truncation 6 chữ số cuối dưới millisecond |
| Kafka record timestamp | Milliseconds | Không đại diện nano precision của payload |
| External JSON API | Tùy contract, có thể seconds/millis/micros | String equality không ổn định nếu fractional formatting khác |

### Ví dụ dễ bị fail

```java
Instant expected = Instant.parse(
    "2026-06-01T09:30:00.123456789Z"
);

// PostgreSQL roundtrip có thể trả instant ở microsecond precision,
// không bằng expected nano nguyên bản.
```

Nếu hợp đồng lưu microseconds, test nên dùng input có microsecond precision hoặc so theo quy tắc làm tròn/precision thực tế. Không tự `truncatedTo(MICROS)` trong test nếu production DB đang **round** thay vì truncate; hãy xác định strategy và assert đúng.

### 18.1. Epoch unit mismatch nguy hiểm

```java
Instant fromSeconds = Instant.ofEpochSecond(1_780_306_200L);
Instant fromMillis = Instant.ofEpochMilli(1_780_306_200L);
```

Cùng số nhưng một giá trị thuộc thang **seconds**, một thuộc **milliseconds**, khác nhau rất lớn. Nếu schema JSON dùng numeric epochs, đặt tên `epochMillis`/`epochSeconds`, validate range, và test roundtrip với timestamp xác định. Tránh auto-guess theo số chữ số vì dữ liệu lịch sử và tương lai có thể khiến heuristics sai.

### 18.2. Timezone không giải quyết precision

Đặt `UTC` cho JVM không khiến milliseconds bằng nanoseconds. Khi test thất bại, phân loại **timezone conversion** và **precision loss** là hai bug khác nhau.

## 19. Inject `Clock` để test không phụ thuộc giờ chạy

Code khó kiểm thử:

```java
@Service
class BadOrderService {
    Order create(CreateOrderRequest request) {
        return new Order(
            UUID.randomUUID(),
            Instant.now()
        );
    }
}
```

Nếu test đo `before = Instant.now()`, gọi service, rồi `after = Instant.now()`, assertion `before <= createdAt <= after` dễ bị flake do clock skew nếu application chạy process khác, và không đủ kiểm tra boundary vào đúng ngày.

### Thiết kế dễ kiểm thử

```java
@Configuration(proxyBeanMethods = false)
class ClockConfiguration {

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}

@Service
class OrderTimestampService {

    private final Clock clock;

    OrderTimestampService(Clock clock) {
        this.clock = clock;
    }

    Instant timestampNow() {
        return clock.instant();
    }
}
```

**Quy tắc:** ứng dụng dùng một abstraction `Clock` cho thời gian ở domain layer. Default runtime dùng `Clock.systemUTC()`; test thay bằng `Clock.fixed(...)` hoặc controllable clock tùy yêu cầu.

### 19.1. `Clock.fixed` trong Spring TestContext

```java
@SpringBootTest
@Import(FixedClockTestConfig.class)
class OrderTimestampIT {

    @TestConfiguration
    static class FixedClockTestConfig {

        @Bean
        @Primary
        Clock fixedClock() {
            return Clock.fixed(
                Instant.parse("2026-06-01T23:59:59Z"),
                ZoneOffset.UTC
            );
        }
    }

    @Autowired OrderTimestampService service;

    @Test
    void usesInjectedClockInsteadOfHostTime() {
        assertThat(service.timestampNow()).isEqualTo(
            Instant.parse("2026-06-01T23:59:59Z")
        );
    }
}
```

Giả sử production `Clock` bean vẫn được tạo, `@Primary` khiến injection chọn bean test. Nếu ứng dụng có `@Qualifier`, cần override theo đúng qualifier. Một context có fixed clock khác là **test configuration khác**; đừng chia cache giữa các classes rồi thay mutable static global clock không kiểm soát.

### 19.2. Clock cố định không thay DB clock

`Clock.fixed` chỉ điều khiển code **đọc bean Clock**. Nó không đóng băng:

- `CURRENT_TIMESTAMP`, `now()` của PostgreSQL.
- Kafka broker append time.
- Clock của WireMock hoặc provider service khác.
- HTTP server/library code gọi `Instant.now()` trực tiếp.
- Scheduler không được inject Clock ấy.
- TTL do Redis quản lý theo server clock.

Khi test domain createdAt phải do app clock tạo, hãy truyền timestamp như SQL parameter thay vì cho DB tự `DEFAULT now()`. Nếu business yêu cầu **DB-generated timestamps**, test phải xác định rõ source và có cách làm test khác, không giả rằng Clock.fixed điều khiển DB.

## 20. Clock time và elapsed time là hai đồng hồ khác nhau

`Instant.now()` hoặc `System.currentTimeMillis()` dựa vào wall clock; NTP adjustments có thể nhảy tiến/lùi. Để đo **thời gian trôi qua** trong một process, Java có `System.nanoTime()` monotonic-relative theo contract của JVM; giá trị gốc tuyệt đối không quan trọng.

| Mục đích | API phù hợp | Không nên dùng |
|---|---|---|
| Audit event occurrence | `Clock.instant()`/`Instant` | `System.nanoTime()` làm timestamp |
| Request elapsed latency | `System.nanoTime()` hoặc metrics timer | Hai lần `LocalDateTime.now()` rồi trừ |
| Business schedule | `LocalDate` + `ZoneId` + rule | Cộng 86.400 seconds cho mỗi ngày |
| TTL deadline trong service | `Duration` + monotonic timer/clock abstraction | Locale formatted timestamp |
| Cross-service ordering | Logical sequence/version hoặc broker ordering theo contract | Chỉ so wall clocks không đồng bộ |

Một server và DB có thể lệch vài milliseconds/seconds. Không dùng `serviceOccurredAt <= dbOccurredAt` như invariant tuyệt đối trừ khi có giả định clock sync hoặc cùng source. Trong hệ thống phân tán, timestamp chỉ là một loại bằng chứng; với ordering quan trọng, dùng version/sequence/causation ID.

## 21. Spring MVC: kiểm thử ngày và timezone qua HTTP

Giả sử có endpoint nhận ngày giao hàng theo giờ khách:

```json
{
  "localDateTime": "2026-11-01T01:30:00",
  "zoneId": "America/New_York",
  "offset": "-05:00"
}
```

Application dùng `StrictScheduleResolver`, lưu:

- `requested_local_time` = 01:30.
- `requested_zone_id` = America/New_York.
- `resolved_instant` = `2026-11-01T06:30:00Z`.
- Trả `resolvedAt` ISO UTC và business identifiers.

### Một test HTTP integration hợp lý

```java
@Test
void overlapRequiresSelectedOffsetAndStoresCorrectInstant() {
    String body = """
        {
          "localDateTime":"2026-11-01T01:30:00",
          "zoneId":"America/New_York",
          "offset":"-05:00"
        }
        """;

    ResponseEntity<ScheduleResponse> response =
        http.postForEntity(
            "/api/delivery-schedules",
            new HttpEntity<>(body, jsonHeaders()),
            ScheduleResponse.class
        );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.CREATED);

    assertThat(response.getBody()).isNotNull();
    assertThat(response.getBody().resolvedAt())
        .isEqualTo(
            Instant.parse("2026-11-01T06:30:00Z")
        );

    // Sau đó đọc PostgreSQL theo scheduleId để kiểm tra commit.
}
```

Đây là **pseudocode JUnit** giả định `http` là `TestRestTemplate` từ `@SpringBootTest(RANDOM_PORT)`, `ScheduleResponse`, `jsonHeaders()`, controller, datasource và migration đã được ứng dụng khai báo. Đoạn code không phải một project hoàn chỉnh. Điểm quan trọng là đi qua HTTP parser + domain resolver rồi JDBC readback trên DB thật, thay vì gọi `StrictScheduleResolver` trực tiếp mà vẫn kết luận integration toàn bộ.

### Negative tests phải có

- Không có offset trong giờ overlap → 422 `DST_AMBIGUOUS`.
- Giờ nằm trong gap → 422 `DST_GAP`.
- Offset không thuộc zone → 422 `OFFSET_ZONE_MISMATCH`.
- ZoneId sai → 400 `INVALID_TIME_ZONE`.
- Date/time không theo ISO contract → 400 `INVALID_TIMESTAMP_FORMAT`.
- Timestamp có offset trên wire biểu thị cùng instant → cùng resolvedAt semantic.
- Không được thay lỗi bằng việc âm thầm gán `ZoneId.systemDefault()`.

## 22. Jackson parse và serialize: roundtrip khác string snapshot

Một test hữu ích:

```java
@Test
void jsonTimestampRoundTripPreservesInstant() throws Exception {
    Instant expected = Instant.parse(
        "2026-06-01T09:30:00.123Z"
    );

    OrderCreatedResponse payload =
        new OrderCreatedResponse(UUID.randomUUID(), expected);

    String json = objectMapper.writeValueAsString(payload);

    OrderCreatedResponse decoded = objectMapper.readValue(
        json, OrderCreatedResponse.class
    );

    assertThat(decoded.createdAt()).isEqualTo(expected);
}
```

Ở đây `objectMapper` phải là bean thực được Spring inject hoặc mapper có `JavaTimeModule`. Nếu chỉ so `json.contains("2026-06-01")`, test có thể xanh dù offset đã bị đổi hoặc timezone bị loại bỏ sai.

### So snapshot thế nào?

- Contract yêu cầu canonical UTC `Z`: test exact chuỗi tại một serialization boundary.
- Contract cho phép mọi ISO offset: parse thành `OffsetDateTime`/`Instant` và so semantic.
- Contract bảo tồn original ZoneId: lưu/verify `zoneId` riêng.
- Contract locale UI: formatter có locale/pattern explicit thì test exact theo pinned rules; có thể sử dụng tolerant assertions với CLDR/JDK version nếu cho phép.

## 23. Date/time ở Kafka và event-driven integration

Một message `OrderCreated` có thể mang ít nhất ba khái niệm:

```json
{
  "eventId": "89cd1991-82ad-4e13-8d8a-cfa03c2a2f11",
  "orderId": "d4e8570f-f3ce-4b6b-a389-67eadc2cb1b5",
  "occurredAt": "2026-06-01T09:30:00Z",
  "businessDate": "2026-06-01",
  "businessZoneId": "Asia/Ho_Chi_Minh"
}
```

- `occurredAt`: event time do domain phát hành.
- `businessDate`: ngày nghiệp vụ được tính bằng zone của domain, không nhất thiết là UTC date của occurredAt.
- `businessZoneId`: vùng dùng để giải thích businessDate và quy tắc lịch.

Kafka record metadata còn có timestamp riêng, phụ thuộc topic/broker configuration (`CreateTime` hay `LogAppendTime`). **Không mặc định Kafka metadata timestamp bằng JSON field `occurredAt`**, cũng không lấy Kafka broker clock thay cho event time khi nghiệp vụ cần nguồn thời gian cụ thể.

### 23.1. Event time, ingestion time, processing time

| Khái niệm | Nguồn | Vì sao khác nhau? |
|---|---|---|
| Event time | Domain occurrence timestamp | Event xảy ra trước khi được publish |
| Ingestion time | Broker/stream processor nhận record | Có network retry, batching, delay |
| Processing time | Consumer xử lý record | Backlog/rebalance/DLT có thể khiến lệch lớn |

Nếu một event tạo lúc 23:59 ở HCM nhưng được xử lý sau midnight UTC, báo cáo theo `businessDate` có thể khác grouping theo `consumerProcessedAt`. Test nên phát event với fixed `occurredAt`, làm trễ consumer có kiểm soát và xác nhận projection dùng **đúng loại thời gian** được contract yêu cầu.

### 23.2. Consumer dedup và ordering

Không dedupe bằng timestamp: hai events khác nhau có thể cùng millisecond; một event replay có thể được republish với Kafka metadata timestamp mới. Dùng `eventId`, version/sequence hoặc key domain tương ứng.

### 23.3. Testcontainers Kafka cần test boundary đúng

Một test Kafka thật có thể:

1. Khởi tạo broker Testcontainers, topic/group ID riêng.
2. Chờ listener partition assignment, không chỉ listener container “running”.
3. Publish JSON với `occurredAt` cố định.
4. Chờ consumer ghi PostgreSQL projection bằng Awaitility.
5. Query `occurred_at` typed instant và `business_date` local.
6. Kiểm tra group offset theo contract nếu mục tiêu gồm commit semantics.
7. Test duplicate/replay không làm thời gian audit bị ghi lại sai.

Nếu chỉ unit-test Kafka serializer, chưa chứng minh network, listener, DB và transaction. Nếu chỉ assert broker ACK, chưa chứng minh consumer áp đúng timezone.

## 24. Database-generated time, application time và boundary của transaction

Trong Spring/JPA có thể gặp:

- `@CreationTimestamp` do Hibernate quản lý tùy version/source configuration.
- `@ColumnDefault("CURRENT_TIMESTAMP")` hoặc DB default.
- `@PrePersist` gọi `Instant.now()`.
- Domain service dùng `Clock.instant()`.
- Event producer dùng Kafka timestamp.

Các nguồn này có thể khác nhau. Một integration test phải biết **source of truth** cho từng field.

### Mẫu tránh phụ thuộc clock ngầm

```java
@Transactional
public Order create(CreateOrderCommand command) {
    Instant now = clock.instant();

    Order order = new Order(
        UUID.randomUUID(),
        command.customerId(),
        now
    );

    orderRepository.save(order);
    outboxRepository.save(
        OrderCreatedEvent.from(order, now)
    );
    return order;
}
```

Nếu `created_at` và `event.occurredAt` theo cùng domain instant, dùng một biến `now` giúp tránh vài microseconds khác nhau gây assertion fail. Nhưng nếu business yêu cầu event time = **commit time**, `now` lấy trước commit không phải commit time. Hãy ghi định nghĩa rõ thay vì giả định hai thuật ngữ đồng nghĩa.

### DB transaction test với `Clock.fixed`

Test kiểm tra cùng DB transaction commit và outbox row chứa timestamp cố định. Sau commit, JDBC readback so typed instant; nếu event async được publish sau, verify event payload. Không assert source-local string representation của timestamp.

## 25. Kiểm thử dưới hai JVM default timezones

Một codebase có thể trông đúng khi chạy với `-Duser.timezone=UTC`, nhưng giấu một `LocalDateTime.now()` hay `DateTimeFormatter` không chỉ định zone.

### Chiến lược matrix

Chạy cùng một nhóm tests trong **hai JVM processes riêng**:

```text
JVM A: -Duser.timezone=UTC
JVM B: -Duser.timezone=America/New_York

Optional locale matrix:
JVM A: -Duser.language=en -Duser.country=US
JVM B: -Duser.language=tr -Duser.country=TR
```

Mục tiêu:

- API `createdAt` instant không đổi.
- PostgreSQL roundtrip không đổi.
- Query theo business zone cho kết quả đúng.
- Machine identifiers không đổi khi locale khác.
- Localized UI output thay đổi **chỉ theo locale được yêu cầu**.
- Test không phụ thuộc timezone hay locale của runner.

### 25.1. Vì sao không đổi global defaults trong parallel JUnit tests?

`TimeZone.setDefault(...)` và `Locale.setDefault(...)` thay trạng thái **toàn JVM**. Hai tests chạy song song có thể ghi đè nhau, khiến test khác đột nhiên thay zone/locale. Thư viện có thể cache formatter hoặc timezone default, làm việc restore giá trị sau test không hoàn toàn dễ chứng minh.

**Ưu tiên** explicit `Clock`, `ZoneId`, `Locale` trong code và dùng **forked JVM** để test hidden defaults. Nếu buộc thay global state trong một test, phải cô lập fork/process, disable parallelism cho nhóm đó và cleanup trong `finally`; vẫn không thay thế explicit boundary design.

### 25.2. Đặt JVM timezone không đồng nghĩa timezone các containers

PostgreSQL, Kafka broker, browser, WireMock hoặc external API có configuration/clock riêng. Kiểm tra mỗi boundary qua dữ liệu thực. Việc đặt `TZ=UTC` ở CI runner không đảm bảo một Docker container dùng UTC hoặc mọi DB session có `SET TIME ZONE UTC`.

## 26. tzdb và CLDR: vì sao “deterministic” còn cần pin môi trường

IANA timezone database (tzdb) chứa quy tắc chuyển offset và có thể được cập nhật theo thay đổi pháp luật. Java runtime/JDK nhận các timezone rules từ phiên bản tzdb đi kèm. CLDR/localization data cũng có thể thay đổi tên tháng, format, chữ viết/tách nhóm số qua JDK versions.

### Hệ quả với test

| Loại assertion | Rủi ro thay phiên bản | Khuyến nghị |
|---|---|---|
| `Instant.parse(...)` UTC rõ ràng | Thấp | Test semantic equality |
| DST transition của zone cụ thể trong tương lai | Tzdb có thể đổi theo luật | Pin JDK/tzdb cho regression; cập nhật test khi quy tắc chính thức thay |
| Text tháng theo `FormatStyle.LONG` | CLDR có thể đổi | Exact snapshot chỉ khi version data pin |
| `NumberFormat` grouping separator | Có thể khác whitespace | Test parse/format policy, normalize theo contract |
| `ZoneId.getAvailableZoneIds()` toàn bộ | Danh sách có thể mở rộng | Không snapshot toàn danh sách như hard-coded invariant |

Khi test DST, chọn mốc cụ thể có ý nghĩa nghiệp vụ và giải thích nó gắn với phiên bản quy tắc timezone được dùng. Nếu sản phẩm có lịch nhiều năm, cần khả năng reschedule/reconcile khi tzdb cập nhật, không cam kết rằng future instant đã resolve hôm nay sẽ luôn đúng với luật tương lai.

### 26.1. Lưu lịch tương lai an toàn

Lưu **original local date/time + IANA ZoneId + DST policy**, và có thể lưu `resolvedInstant`/`tzdbRuleVersion` hoặc dữ liệu audit theo yêu cầu. Khi luật đổi, có thể tính lại occurrences tương lai theo chính sách. Nếu chỉ lưu instant, có thể mất ý định “9 giờ địa phương”.

## 27. Fixture và thời gian trong Testcontainers/JUnit

Một test deterministic tránh dùng `LocalDate.now()` tùy runner để tạo fixture:

**Kém ổn định:**

```java
LocalDate startDate = LocalDate.now();
Instant createdAt = Instant.now();
assertThat(saved.getCreatedAt())
    .isBefore(Instant.now());
```

**Ổn định hơn:**

```java
Instant fixed = Instant.parse(
    "2026-06-01T09:30:00Z"
);
LocalDate businessDay = LocalDate.of(2026, 6, 1);

String eventId = UUID.randomUUID().toString();
// Inject fixed Clock into app; insert/check exact businessDay.
```

### 27.1. Fixture cần tách thời gian và định danh

- Dùng `Instant` cố định cho temporal assertions.
- Dùng `eventId`/`requestId`/`orderId` duy nhất để cô lập rows giữa tests.
- Không dựa vào thứ tự tuyệt đối của auto-generated DB IDs hoặc Kafka offsets.
- Không truncate DB khi consumer còn xử lý async.
- Tránh so current DB timestamp với fixed app clock nếu hai nguồn không cùng time semantics.
- Chủ động seed records ngay trước/sau DST/day boundary theo business zone.
- Dùng migrations thật thay H2 khi cần xác minh PostgreSQL timestamp behavior.
- Cleanup bằng test IDs/namespace hoặc ephemeral database; không rely vào `@Transactional` rollback của JUnit cho HTTP/Kafka worker threads.

### 27.2. Freeze không đồng nghĩa pause mọi event loop

Một fixed Clock làm `clock.instant()` luôn trả một thời điểm, nhưng `ScheduledExecutorService`, Reactor scheduling, Kafka retries hoặc Awaitility vẫn chạy theo thời gian thực riêng. Nếu test cần điều khiển thời gian scheduler, sử dụng scheduler/clock abstraction phù hợp từng framework (ví dụ virtual time của Reactor cho pipeline được thiết kế cho nó), không mặc định Clock.fixed điều khiển thread timers.

## 28. Ma trận kiểm thử integration tối thiểu

| Scenario | Input/điều kiện | Ranh giới được kiểm tra | Bằng chứng |
|---|---|---|---|
| UTC vs offset tương đương | `09:30Z` và `16:30+07:00` | HTTP parser/domain | Cùng Instant |
| Timestamp thiếu offset | `2026-06-01T09:30:00` | API validation | Reject hoặc policy rõ |
| DST gap | NY `2026-03-08 02:30` | ZoneRules/domain | Reject/shift/skip đúng policy |
| DST overlap | NY `2026-11-01 01:30` | API + domain | Earlier/later offset rõ ràng |
| Offset-zone mismatch | NY local time với `+07:00` | Validation | Error ổn định, không ghi DB |
| Date filter 23h | NY `2026-03-08` | Service + PostgreSQL | Nửa mở đúng 23h |
| Date filter 25h | NY `2026-11-01` | Service + PostgreSQL | Không mất second occurrence |
| PostgreSQL TIMESTAMPTZ | `16:30+07:00` | JDBC/Testcontainers | Đọc lại `09:30Z` |
| PostgreSQL TIMESTAMP local | `09:00` + ZoneId | DB/domain | Không tự gán UTC |
| Nano→micro precision | `.123456789` | DB/JDBC | Quy tắc precision explicit |
| Jackson ISO | Instant fixed | Spring JSON mapper | Timestamp ISO đúng contract |
| Locale vi-VN/en-US | Cùng Instant | Presentation layer | Machine field không đổi |
| Turkish locale | Case normalize ID | Java service | `Locale.ROOT` cho machine token |
| JVM timezone matrix | UTC vs New York | Full test run | Kết quả nghiệp vụ không đổi |
| Fixed Clock | Input clock cố định | Spring service | CreatedAt chính xác |
| Kafka event timestamp | EventAt cố định | Broker + consumer + DB | Projection không lấy processing time sai |
| Future recurring schedule | Local 09:00 + ZoneId | Scheduler | Next occurrence theo DST rule |
| Invalid ZoneId | Không tồn tại | API validation | 400/422 theo contract |
| Timestamp malformed | Chuỗi không hợp lệ | HTTP converter/advice | Lỗi rõ, không side effect |

Test selection phụ thuộc requirement; không nhất thiết mỗi application phải hỗ trợ appointment DST, locale decimal input và Kafka cùng lúc. Nhưng nếu application phát sinh tác vụ ở một boundary nào thì phải biết test đang chứng minh boundary đó hay chưa.

## 29. Một bài thực hành tích hợp: API → PostgreSQL → Kafka → read model

### Bối cảnh

Hệ thống đặt hàng có:

- Endpoint `POST /api/orders` gửi `requestedAt` là ISO timestamp có offset.
- Domain service normalize về `Instant` và tính `businessDate` theo account `ZoneId`.
- PostgreSQL table `orders` với `created_at TIMESTAMPTZ`, `business_date DATE` và `business_zone_id`.
- Transactional outbox phát `OrderCreated` chứa `occurredAt` UTC và `businessDate`.
- Kafka consumer cập nhật read model, không dùng `LocalDateTime.now()` để ghi đè event time.
- JUnit `@SpringBootTest(RANDOM_PORT)` + PostgreSQL/Kafka Testcontainers; các consumer dùng group IDs riêng.

### Bài A — Offset normalization

**Given:** account timezone `Asia/Ho_Chi_Minh` và fixed clock `2026-06-01T09:30:00Z`.

**When:** client gửi `requestedAt="2026-06-01T16:30:00+07:00"`.

**Then:** API lưu equivalent instant `09:30Z`; response JSON canonical; PostgreSQL JDBC readback thấy cùng instant; không phụ thuộc timezone runner.

### Bài B — Lọc ngày DST dài 25 giờ

**Given:** customer timezone New York, business date `2026-11-01`.

**When:** seed events tại `2026-11-01T05:30:00Z` và `2026-11-01T06:30:00Z` (hai lần 01:30).

**Then:** cả hai thuộc cùng local date 01/11; event đúng instant của ngày kế tiếp không được bao gồm; query dùng `[start, end)`.

### Bài C — Appointment DST overlap

**Given:** `local=2026-11-01T01:30`, `zoneId=America/New_York`.

**When:** thiếu offset.

**Then:** API trả lỗi `DST_AMBIGUOUS`, không ghi schedule. Nếu offset `-05:00` được chọn, resolved instant phải `2026-11-01T06:30Z`.

### Bài D — Locale negotiation

**Given:** cùng order có createdAt cố định.

**When:** gọi GET với `Accept-Language=vi-VN` rồi `en-US`.

**Then:** `createdAt` field JSON machine-readable không đổi; localized label/format đổi theo formatter đã công bố; timezone vẫn lấy từ user settings, không tự đổi theo locale.

### Bài E — PostgreSQL precision

**Given:** timestamp có nanoseconds.

**When:** insert `TIMESTAMPTZ`, query qua JDBC.

**Then:** so theo precision đã định nghĩa; nếu DB lưu microseconds, test không assert nanoseconds phải giữ nguyên.

### Bài F — Kafka event-time và processing delay

**Given:** event `OrderCreated` có occurredAt ở thời điểm fixed, nhưng consumer được pause rồi xử lý muộn.

**When:** consumer resume.

**Then:** projection `occurredAt` theo payload event chứ không theo `Instant.now()` của consumer; `processedAt` là trường riêng nếu cần. Business date được tính theo zone contract.

### Phiếu bằng chứng cần nộp

| Boundary | Input | Assertion |
|---|---|---|
| HTTP | ISO timestamp + offset | Validated, normalized Instant |
| Authentication/account | Business zone | ZoneId đúng user/account, không lấy từ locale |
| Domain Clock | Fixed Instant | Audit createdAt đúng source đã chọn |
| PostgreSQL | TIMESTAMPTZ, DATE, zone_id | JDBC readback đúng instant/date |
| Jackson | Instant/LocalDate DTO | ISO JSON đúng contract |
| Kafka payload | occurredAt, businessDate | Event schema không làm mất timezone semantics |
| Consumer DB | Projection readback | Event-time giữ nguyên, không đổi thành process-time |
| DST boundaries | Gap/overlap fixtures | Policy strict/shift/earlier/later rõ ràng |
| Locale | vi-VN/en-US | Machine fields ổn định, presentation đúng |
| CI | Different JVM TZ/locale | Không flake hoặc đổi business result |

**Tiêu chí đạt:** ít nhất một integration test đi qua HTTP và PostgreSQL thật, một test DST gap/overlap, một test locale hoặc JVM timezone matrix; nếu service publish Kafka thì phải có test event-time qua consumer và projection. Mọi assertion phải dựa trên **đúng ý nghĩa kiểu thời gian** đã công bố, không so chuỗi local timestamp tùy host.

## 30. Các sai lầm phổ biến và cách sửa

### Sai lầm 1 — Lưu timestamp occurrence bằng `LocalDateTime`

Không có offset/zone, không thể xác định instant khi đọc ở môi trường khác. **Sửa:** `Instant`/`OffsetDateTime` với TIMESTAMPTZ và zone ID riêng nếu cần.

### Sai lầm 2 — Coi `+07:00` là tên timezone

Offset cố định không chứa quy tắc lịch sử/tương lai. **Sửa:** `Asia/Ho_Chi_Minh` hoặc IANA ZoneId phù hợp cho lịch theo vùng.

### Sai lầm 3 — Lấy `Locale` để suy timezone

Ngôn ngữ người dùng không xác định địa lý. **Sửa:** user/account ZoneId explicit.

### Sai lầm 4 — Parse timestamp thiếu offset bằng server default zone

Một request cho kết quả khác nhau ở laptop và CI. **Sửa:** reject hoặc yêu cầu zone/offset rõ ràng, dùng resolver theo policy.

### Sai lầm 5 — Cộng 24 giờ để lọc một ngày lịch

Ngày DST có thể dài 23/25 giờ. **Sửa:** start/end được tính bằng `LocalDate.atStartOfDay(ZoneId)` và khoảng `[start,end)`.

### Sai lầm 6 — So chuỗi PostgreSQL TIMESTAMPTZ

Session timezone làm display khác dù instant cùng. **Sửa:** JDBC typed value và `toInstant()`.

### Sai lầm 7 — Coi `TIMESTAMPTZ` lưu IANA zone ID

PostgreSQL giữ instant, không giữ original zone name. **Sửa:** cột `zone_id` riêng khi cần.

### Sai lầm 8 — So nanos sau PostgreSQL micro precision

Precision khác dẫn tới false failures. **Sửa:** test theo precision contract, không tự cắt tùy tiện.

### Sai lầm 9 — Dùng `Instant.now()` trực tiếp trong mọi service

Không freeze deterministic; createdAt khác nhau giữa hai calls. **Sửa:** inject `Clock`, lấy một `Instant now` tại business boundary.

### Sai lầm 10 — Nghĩ `Clock.fixed` đóng băng DB/Kafka clocks

DB/broker có nguồn thời gian riêng. **Sửa:** explicit source, truyền timestamp vào DB/event hoặc test từng source độc lập.

### Sai lầm 11 — Đổi `TimeZone.setDefault` giữa JUnit tests song song

Global state gây race và context pollution. **Sửa:** explicit ZoneId hoặc forked JVM test matrix.

### Sai lầm 12 — Coi `DateTimeFormatter.ofLocalizedDate` cho snapshot bất biến

JDK/CLDR có thể đổi quy tắc format. **Sửa:** pin version/pattern hoặc test semantic.

### Sai lầm 13 — Dùng `String.toLowerCase()` cho machine identifiers

Locale Thổ Nhĩ Kỳ có behavior khác. **Sửa:** `Locale.ROOT`/identifier canonicalization phù hợp.

### Sai lầm 14 — Dùng Kafka record metadata timestamp làm event time

Broker/ingestion time khác domain event occurrence. **Sửa:** `occurredAt` trong payload và separate processedAt.

### Sai lầm 15 — Dùng `@Transactional` trên JUnit để rollback HTTP/Kafka

Server/listener hoạt động ở transaction/thread khác. **Sửa:** fixture IDs riêng và cleanup có trật tự sau async terminal state.

## 31. Checklist review trước khi merge

- [ ] Đã phân biệt event instant, local datetime, ZoneId, offset và locale?
- [ ] API timestamp có offset/UTC hoặc chính sách xử lý thiếu offset rõ?
- [ ] `Instant` được dùng cho audit/event occurrence, `LocalDate` cho business calendar khi phù hợp?
- [ ] Lịch tương lai lưu IANA ZoneId và DST policy, không chỉ offset hiện tại?
- [ ] DST gap được reject/shift/skip theo contract có test?
- [ ] DST overlap có lựa chọn earlier/later offset rõ ràng?
- [ ] API từ chối offset-zone mismatch/ZoneId không hợp lệ?
- [ ] Query theo local date dùng `[start,end)` với zone, không cộng 24h?
- [ ] `Duration` và `Period` được dùng đúng loại thời gian?
- [ ] Locale không được dùng để chọn timezone của account?
- [ ] Locale parsing/formatting chỉ ở boundary đã được quy định?
- [ ] Machine identifiers dùng `Locale.ROOT` hoặc canonicalization an toàn?
- [ ] Jackson ISO timestamp semantics có assertion trên mapper/controller thực?
- [ ] PostgreSQL `TIMESTAMPTZ`/`TIMESTAMP` đúng kiểu domain?
- [ ] JDBC readback so `Instant` thay vì timestamp text phụ thuộc session timezone?
- [ ] IANA zone ID được lưu riêng nếu cần dựng lại lịch tương lai?
- [ ] Timestamp precision của DB/API/Kafka đã có contract và test?
- [ ] Unix epochs ghi rõ seconds/millis, không đoán units?
- [ ] Clock được inject, test có fixed Clock cho business timestamp?
- [ ] DB-generated và app-generated timestamps không bị hiểu là cùng nguồn?
- [ ] Event time, processing time và broker timestamp được phân biệt?
- [ ] Test dưới UTC và ít nhất một timezone khác nếu muốn phát hiện hidden defaults?
- [ ] Không thay global locale/timezone trong parallel JUnit tests?
- [ ] JDK/tzdb/CLDR version được pin hoặc policy cập nhật tests rõ?
- [ ] Postgres/Kafka Testcontainers và migration/consumer assignment thực khi cần?
- [ ] Test fixture độc lập, không cleanup khi listener còn xử lý?
- [ ] Không coi build xanh khi required IT không được discovery/chạy?
- [ ] CI logs giữ eventId/zone info cần thiết nhưng không lộ dữ liệu nhạy cảm?

## 32. Câu hỏi tự kiểm tra

**1. `2026-06-01T16:30:00+07:00` và `2026-06-01T09:30:00Z` có là hai thời điểm khác nhau?** Không. Chúng biểu diễn cùng một instant.

**2. `LocalDateTime` có xác định được thời điểm tuyệt đối chưa?** Chưa. Cần offset hoặc zone và chính sách resolve nếu có DST.

**3. `ZoneOffset` và `ZoneId` khác nhau thế nào?** Offset là độ lệch UTC cố định; ZoneId chứa quy tắc vùng có thể thay đổi theo lịch sử/ngày.

**4. `Locale.forLanguageTag("vi-VN")` có xác định user ở múi giờ +07 không?** Không. Locale không xác định timezone.

**5. Giờ New York `2026-03-08 02:30` có tồn tại không?** Không theo quy tắc DST hiện hành trong ví dụ; đó là gap.

**6. Giờ New York `2026-11-01 01:30` có duy nhất không?** Không. Nó xảy ra hai lần, tại offset -04:00 và -05:00.

**7. Vì sao query ngày 01/11 ở New York không được cộng đúng 24h?** Ngày đó dài 25 giờ theo timeline do DST overlap.

**8. PostgreSQL `TIMESTAMPTZ` có lưu `America/New_York` không?** Không. Nó lưu instant; zone name cần cột riêng.

**9. Vì sao query TIMESTAMPTZ ra chuỗi khác sau `SET TIME ZONE`?** Session timezone đổi representation, không đổi instant.

**10. `TIMESTAMP WITHOUT TIME ZONE` phù hợp với dữ liệu nào?** Local wall-clock date-time khi zone chưa resolve hoặc được lưu ở nơi khác, không nên tự dùng làm audit instant.

**11. Vì sao `Clock.fixed` không điều khiển `CURRENT_TIMESTAMP` của PostgreSQL?** Vì DB dùng nguồn thời gian riêng.

**12. Java `Instant` và PostgreSQL timestamp có cùng nanosecond precision?** Không mặc định; PostgreSQL thường giới hạn microseconds.

**13. `Duration.ofHours(24)` và `plusDays(1)` có luôn tương đương?** Không trong zone có DST.

**14. Dùng `Locale.getDefault()` parse số tiền có ổn định trên CI không?** Không khi locale runner có thể khác; dùng locale/schema explicit.

**15. Vì sao cần `Locale.ROOT` cho một số machine identifiers?** Để tránh quy tắc chữ hoa/thường tùy ngôn ngữ, ví dụ Turkish I.

**16. Kafka record timestamp có giống `occurredAt` trong event payload không?** Không nhất thiết. Một là broker/producer record metadata, một là domain event time.

**17. Nếu JUnit đổi global default timezone để test rồi restore, có hết rủi ro không?** Chưa hẳn khi parallel tests hoặc thư viện cache defaults; cô lập JVM test tốt hơn.

**18. Tại sao snapshot localized long-date string có thể thay giữa JDK versions?** Localization data như CLDR có thể được cập nhật.

**19. Khi người dùng đổi timezone, có nên đổi stored event instant không?** Không. Instant xảy ra trong quá khứ không đổi; chỉ cách trình bày/ngày nhóm theo zone có thể đổi. Với lịch tương lai, phải áp policy riêng.

**20. Câu hỏi quan trọng nhất khi một temporal integration test fail là gì?** **Giá trị đang biểu diễn instant, local date-time hay date-only; zone/locale/precision do thành phần nào quyết định; và boundary nào đã đổi hoặc làm mất semantics?**

**Kết luận:** Timestamp không chỉ là một chuỗi ngày giờ. `Instant` dùng cho sự kiện đã xảy ra; `LocalDate`/`LocalDateTime` và `ZoneId` mô tả lịch địa phương; UTC offset giải quyết một occurrence cụ thể; `Locale` quyết định cách hiển thị và parse dữ liệu cho con người. Tính xác định đến từ hợp đồng rõ, `Clock` được inject, JSON có offset, PostgreSQL typed timestamp/readback, DST gap/overlap policy, kiểm tra precision và fixture ổn định, không phải chỉ đặt toàn bộ máy chạy ở UTC. Với JUnit, Spring TestContext, PostgreSQL/Kafka Testcontainers và test matrix timezone/locale, chúng ta có thể xác minh dữ liệu thời gian giữ nguyên ý nghĩa trên API, service, database, messaging và CI kể cả khi các thành phần dùng timezone hoặc locale khác nhau.

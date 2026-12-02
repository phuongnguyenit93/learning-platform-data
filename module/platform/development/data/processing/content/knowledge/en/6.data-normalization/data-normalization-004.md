# Chuẩn hóa ngày giờ và múi giờ

Trong một pipeline dữ liệu, hai chuỗi `2026-11-28T17:05:00Z` và `2026-11-29T00:05:00+07:00` biểu diễn **cùng một thời điểm**, dù ngày và giờ hiển thị khác nhau. Nếu một hệ thống gom nhóm theo phần ngày của chuỗi gốc, giao dịch có thể bị đưa vào hai ngày báo cáo khác nhau. Nếu một hệ thống xem thời điểm nhận dữ liệu là thời điểm sự kiện xảy ra, việc retry hoặc xử lý chậm có thể làm thay đổi số liệu lịch sử.

Vì vậy, **chuẩn hóa ngày giờ** không chỉ là đổi định dạng chuỗi. Nó là quá trình xác định ý nghĩa thời gian, kiểm tra dữ liệu đầu vào, quy đổi về biểu diễn nhất quán và áp dụng đúng múi giờ cho từng phép lọc, join, gom nhóm và tổng hợp.

Bài thuộc chương **Chuẩn hóa dữ liệu** của module **DATA_PROCESSING**. Ta sử dụng Java 17, Java Collections và Stream API để minh họa quy trình trong một lô hữu hạn; đồng thời xem xét yêu cầu về event time, cửa sổ, trạng thái, dữ liệu đến muộn, điều tiết tải và khả năng kiểm chứng khi pipeline chuyển sang streaming hoặc xử lý phân tán.

## 1. Cần phân biệt thời điểm, ngày giờ địa phương và múi giờ

Một giá trị thời gian có thể mang những ý nghĩa rất khác nhau:

| Khái niệm | Câu hỏi trả lời | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| **Thời điểm tuyệt đối** (*instant*) | Sự kiện xảy ra lúc nào trên trục thời gian? | `2026-11-28T17:05:00Z` | So sánh, sắp thứ tự và tính độ trễ theo thời điểm |
| **Ngày giờ địa phương** (*local date-time*) | Đồng hồ và lịch ở một nơi chỉ gì? | `2026-11-29T00:05:00` | **Chưa xác định duy nhất thời điểm** nếu không có offset hoặc zone đủ rõ |
| **Offset so với UTC** | Giờ địa phương lệch UTC bao nhiêu ở thời điểm đó? | `+07:00`, `-05:00`, `Z` | Offset là độ lệch, không mô tả toàn bộ quy tắc lịch sử của một khu vực |
| **Múi giờ khu vực** (*time zone*) | Khu vực áp dụng quy tắc giờ nào qua thời gian? | `Asia/Ho_Chi_Minh`, `America/New_York` | Có thể có thay đổi quy tắc và giờ mùa hè (DST) tùy nơi, tùy thời kỳ |
| **Ngày nghiệp vụ** (*business date*) | Sự kiện thuộc ngày báo cáo nào? | `2026-11-29` theo `Asia/Ho_Chi_Minh` | Phụ thuộc múi giờ và quy tắc chốt ngày của nghiệp vụ |
| **Khoảng thời gian** (*duration/period*) | Khoảng cách hoặc chu kỳ lịch được tính ra sao? | 5 phút; 1 tháng lịch | `Duration` và `Period` không thay thế cho nhau |

`Z` nghĩa là offset UTC bằng `+00:00`. Trong ISO-8601, một chuỗi như `2026-11-28T17:05:00Z` đã xác định thời điểm; `2026-11-29T00:05:00+07:00` cũng vậy. Hai biểu diễn bằng nhau trên trục thời gian:

```text
2026-11-28T17:05:00Z
           + 07:00
= 2026-11-29T00:05:00+07:00
```

Ngược lại, `2026-11-29 00:05:00` **không đủ thông tin** để biết đó là thời điểm nào: người gửi có thể đang ở Việt Nam, Nhật Bản, UTC hoặc một nơi khác. Cần biết hợp đồng nguồn quy định múi giờ nào và có hợp lệ để suy từ nguồn hay không.

### 1.1. Múi giờ khu vực khác offset cố định

`Asia/Ho_Chi_Minh` thường có offset `+07:00` trong dữ liệu hiện đại, nhưng **không nên đồng nhất mọi múi giờ khu vực với một offset cố định**. Chẳng hạn `America/New_York` có thể dùng `-05:00` hoặc `-04:00` tùy thời gian trong năm. Quy tắc còn có thể thay đổi theo quyết định của cơ quan quản lý và được cập nhật trong cơ sở dữ liệu múi giờ (tzdb).

Nếu cần xác định “9 giờ sáng giờ New York vào ngày bất kỳ”, phải dùng **zone ID** và quy tắc của ngày đó. Nếu chỉ có `-05:00`, ta biết độ lệch cho một biểu diễn cụ thể nhưng không tự biết quy tắc DST của New York vào các tháng khác.

### 1.2. Ngày báo cáo không nhất thiết là ngày UTC

Giả sử một đơn hàng thanh toán lúc `2026-11-28T17:05:00Z`. Tại Việt Nam, đó là **00:05 ngày 29/11/2026**. Báo cáo “doanh thu ngày 29/11 tại Việt Nam” phải đặt đơn này vào ngày 29/11 dù chuỗi UTC chứa `2026-11-28`.

Định nghĩa đúng là:

```text
businessDay = eventInstant.atZone(businessZone).toLocalDate()
```

Nếu báo cáo tính theo ngày của cửa hàng thay vì ngày Việt Nam chung, `businessZone` có thể khác nhau theo từng cửa hàng. Khi đó zone ID là dữ liệu tham chiếu cần join, phải có quy tắc chọn phiên bản và tính đúng tại thời điểm giao dịch.

## 2. Java Time API: chọn đúng kiểu dữ liệu

Java hiện đại cung cấp các kiểu trong `java.time`, tránh dùng một kiểu duy nhất để thể hiện mọi ý nghĩa thời gian.

| Kiểu Java | Biểu diễn | Dùng khi nào? | Không phù hợp khi nào? |
| --- | --- | --- | --- |
| `Instant` | Thời điểm tuyệt đối trên trục UTC | Lưu và so sánh thời điểm sự kiện, timestamp chuẩn | Khi cần tự mang ngày giờ hiển thị theo khu vực |
| `OffsetDateTime` | Ngày giờ địa phương cùng offset cụ thể | Parse sự kiện ISO-8601 có `Z` hoặc `+07:00` | Khi cần quy tắc múi giờ lịch sử/tương lai |
| `ZonedDateTime` | Ngày giờ với `ZoneId` và offset có hiệu lực | Hiển thị lịch theo khu vực, tính ngày và ranh giới lịch | Khi chỉ cần biểu diễn thời điểm chuẩn để nhóm/so sánh |
| `LocalDateTime` | Ngày và giờ **không có zone/offset** | Giờ hẹn theo lịch địa phương khi đã có quy tắc zone đi kèm | Ghi sự kiện toàn cục nếu thiếu ngữ cảnh zone |
| `LocalDate` | Ngày lịch | Ngày nghiệp vụ, khóa nhóm báo cáo theo ngày | Thay thế một thời điểm có giờ/phút/giây |
| `ZoneId` | Vùng quy tắc múi giờ | `Asia/Ho_Chi_Minh`, `America/New_York` | Dùng như thể nó luôn là một offset bất biến |
| `ZoneOffset` | Độ lệch UTC cụ thể | `+07:00` trong bản ghi đầu vào | Thay thế zone khu vực cho lịch nhiều năm |
| `Duration` | Độ dài thời gian | Khoảng 5 phút, độ trễ giữa hai `Instant` | Đại diện chính xác cho “một ngày lịch” ở mọi zone DST |
| `Period` | Khoảng theo lịch | Thêm 1 tháng, 1 ngày theo lịch | Đo chính xác số giây giữa hai thời điểm |

Ví dụ quy đổi trong Java 17:

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.LocalDate;

OffsetDateTime fromSource = OffsetDateTime.parse(
    "2026-11-28T17:05:00Z");
Instant canonical = fromSource.toInstant();
ZoneId reportZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate businessDay = canonical.atZone(reportZone).toLocalDate();
System.out.println(businessDay); // 2026-11-29
```

**Nguyên tắc thực hành:** lưu một biểu diễn thời điểm có nghĩa rõ ràng, thường là `Instant` hoặc timestamp có zone/UTC do database hỗ trợ theo hợp đồng; tính `LocalDate` và định dạng hiển thị bằng zone của nghiệp vụ. Nếu cần kiểm toán, lưu thêm chuỗi gốc, offset/zone của nguồn, phiên bản schema và thông tin đã dùng để quy đổi. Không xóa mất ngữ cảnh mà nguồn cung cấp.

## 3. Hợp đồng chuẩn hóa đầu vào phải được viết trước khi parse

Hai nguồn cùng có cột tên `timestamp` nhưng có thể khác định dạng, độ chính xác và ý nghĩa. Một hợp đồng dữ liệu cần xác định:

| Thành phần | Ví dụ hợp đồng | Nếu thiếu sẽ xảy ra gì? |
| --- | --- | --- |
| **Ý nghĩa** | `eventTime` là lúc giao dịch thành công theo nguồn nghiệp vụ | Dễ nhầm với thời điểm nhận hoặc thời điểm cập nhật bản ghi |
| **Định dạng** | ISO-8601 có offset: `2026-11-29T00:05:00+07:00` | Dễ phải đoán giữa `dd/MM` và `MM/dd` hoặc tự chấp nhận chuỗi thiếu zone |
| **Độ chính xác** | Đến mili giây hoặc nano giây theo nguồn | Làm tròn/truncate có thể đưa bản ghi qua ranh giới cửa sổ |
| **Đơn vị timestamp số** | Unix epoch **milli giây** (`epochMillis`) | Nhầm giây với milli giây sẽ dịch thời điểm lên hàng chục nghìn năm |
| **Múi giờ/offset** | Bắt buộc có offset, hoặc nguồn cam kết zone ID cụ thể | Ngày giờ địa phương có thể mơ hồ hoặc không tồn tại |
| **Chính sách lỗi** | Cách ly timestamp không parse được, ghi nguyên nhân | Thay bằng thời điểm hiện tại sẽ làm sai dữ liệu mà khó phát hiện |
| **Múi giờ báo cáo** | `Asia/Ho_Chi_Minh` theo sự kiện | Một bản ghi có thể bị đưa vào ngày/nhóm không đúng |
| **Ràng buộc miền** | Không chấp nhận ngày quá xa dự kiến, theo quy tắc nghiệp vụ | Giá trị parse được vẫn có thể là dữ liệu nguồn sai |

Không có một “định dạng tự động đúng” cho mọi hệ thống. Ví dụ `01/02/2026` có thể là ngày 1 tháng 2 hoặc ngày 2 tháng 1. Khi hợp đồng chưa rõ, cách xử lý an toàn là **cách ly và yêu cầu xác nhận định dạng**, thay vì suy đoán theo locale của máy chủ.

### 3.1. Đừng trộn giây và mili giây của Unix epoch

```java
import java.time.Instant;

Instant bySeconds = Instant.ofEpochSecond(1_700_000_000L);
Instant byMillis  = Instant.ofEpochMilli(1_700_000_000_000L);
System.out.println(bySeconds.equals(byMillis)); // true
```

Hai giá trị số khác nhau theo **đơn vị**, nhưng chỉ cùng một `Instant`. Tên field nên mang đơn vị (`createdAtEpochSeconds`, `createdAtEpochMillis`) và schema nên công bố rõ. Với timestamp số nguyên, cần kiểm tra miền giá trị trước khi chuyển; không đoán đơn vị bằng số chữ số vì dữ liệu lịch sử và tương lai có thể làm cách đoán sai.

### 3.2. Parse nghiêm ngặt và chuẩn hóa nhất quán

Với hợp đồng yêu cầu ISO-8601 có offset, có thể dùng:

```java
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;

String raw = "2026-11-29T00:05:00+07:00";
var parsed = OffsetDateTime.parse(raw, DateTimeFormatter.ISO_OFFSET_DATE_TIME);
var normalized = parsed.toInstant();
System.out.println(normalized); // 2026-11-28T17:05:00Z
```

Chuỗi `2026-11-29T00:05:00` **thiếu offset** sẽ không qua bước parse này. Khi việc thiếu offset là lỗi theo hợp đồng, đừng thêm `ZoneId.systemDefault()` hoặc `+07:00` chỉ để tránh exception. Múi giờ máy đang chạy có thể thay đổi khi triển khai sang máy khác hoặc container khác.

Trường hợp nguồn có hợp đồng **ngày giờ địa phương + zone ID** thì cách xử lý khác: parse `LocalDateTime`, kiểm tra quy tắc của `ZoneId` tại thời điểm đó, rồi giải quyết giờ mơ hồ/không tồn tại theo chính sách nghiệp vụ ở mục tiếp theo.

## 4. DST: có giờ địa phương không tồn tại hoặc xuất hiện hai lần

Một số khu vực thay đổi đồng hồ theo giờ mùa hè (*daylight saving time*, DST). Khi đồng hồ tiến lên, có thể có khoảng giờ địa phương bị bỏ qua (**gap**). Khi đồng hồ lùi, một khoảng giờ địa phương có thể lặp lại hai lần (**overlap**).

Ví dụ với `America/New_York` trong năm 2026:

- **Gap:** ngày **08/03/2026**, đồng hồ chuyển từ khoảng 01:59 sang 03:00. `2026-03-08T02:30:00` không tồn tại dưới dạng giờ địa phương hợp lệ tại khu vực này.
- **Overlap:** ngày **01/11/2026**, đồng hồ chuyển từ khoảng 01:59 về 01:00. `2026-11-01T01:30:00` có thể tương ứng **hai thời điểm** (`-04:00` hoặc `-05:00`).

`LocalDateTime` không thể tự phân biệt hai trường hợp. Một số API khi tạo `ZonedDateTime` có thể tự điều chỉnh gap hoặc chọn offset mặc định trong overlap; điều đó không luôn đúng theo hợp đồng nghiệp vụ. Đối với sự kiện cần truy vết chính xác, hãy **phát hiện và xử lý công khai**.

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.List;

static Instant parseStrictLocal(String text, String zoneName) {
    LocalDateTime local = LocalDateTime.parse(text);
    ZoneId zone = ZoneId.of(zoneName);
    List<ZoneOffset> possible = zone.getRules().getValidOffsets(local);

    if (possible.isEmpty()) {
        throw new IllegalArgumentException("NON_EXISTENT_LOCAL_TIME");
    }
    if (possible.size() > 1) {
        throw new IllegalArgumentException("AMBIGUOUS_LOCAL_TIME");
    }
    return ZonedDateTime.ofStrict(local, possible.get(0), zone).toInstant();
}
```

Đoạn này là phương thức minh họa để đặt **bên trong một class Java**, từ chối cả gap và overlap. Nếu nghiệp vụ cho phép overlap, cần quy tắc chọn offset hoặc yêu cầu nguồn gửi thêm offset. Khi chuỗi có cả zone ID và offset, có thể xác nhận offset đó có hiệu lực theo quy tắc zone tại ngày giờ được gửi.

**Chú ý:** một “ngày theo lịch” trong khu vực có DST đôi khi dài **23 hoặc 25 giờ thực**. Vì vậy, cửa sổ báo cáo “ngày địa phương” không nên luôn tính bằng `startInstant.plus(Duration.ofHours(24))`.

Ví dụ xác định một ngày theo lịch:

```java
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.Instant;

ZoneId zone = ZoneId.of("America/New_York");
LocalDate day = LocalDate.of(2026, 3, 8);
Instant start = day.atStartOfDay(zone).toInstant();
Instant end = day.plusDays(1).atStartOfDay(zone).toInstant();
// Cửa sổ ngày địa phương là [start, end); độ dài không nhất thiết 24 giờ.
```

## 5. Pipeline chuẩn hóa nên trả về cả kết quả và dữ liệu lỗi

Một pipeline điển hình cho sự kiện thanh toán:

```mermaid
flowchart LR
    A["Nguồn: timestamp, amount, status"] --> B["Kiểm tra schema và định dạng"]
    B -->|"Hợp lệ"| C["Parse thành Instant"]
    B -->|"Sai"| X["Cách ly + mã lỗi"]
    C --> D["Chuyển sang ngày/khóa cửa sổ nghiệp vụ"]
    D --> E["Chuẩn hóa, lọc, join, group, sum"]
    E --> F["Lưu kết quả + đối soát"]
```

Trách nhiệm của từng bước:

1. **Thu thập** nguyên giá trị từ nguồn, giữ `eventId`, source/offset và `ingestedAt` để có thể truy vết.
2. **Kiểm tra và parse** theo hợp đồng; bản ghi sai định dạng hoặc thiếu ngữ cảnh múi giờ vào luồng cách ly, giữ lý do.
3. **Chuẩn hóa thời điểm** về `Instant` và chỉ sau đó tạo `businessDay`, `windowStart` hoặc các chiều thời gian theo `ZoneId` nghiệp vụ.
4. **Lọc, join, gom nhóm và tổng hợp** theo khóa đã chuẩn hóa; giữ quy tắc chống trùng, loại bản ghi hợp lệ nhưng không thuộc chỉ số.
5. **Ghi và kiểm chứng** tổng số nhận/hợp lệ/cách ly, đối soát kết quả nhóm, kiểm tra version cấu hình zone và khả năng chạy lại với cùng dữ liệu.

Nếu có nhiều cửa hàng ở các múi giờ khác nhau, việc join `storeId -> ZoneId` phải xác định bảng tham chiếu tại thời điểm nào; một cửa hàng chuyển múi giờ báo cáo có thể làm thay đổi khóa ngày của dữ liệu cũ khi tái xử lý. Cần giữ **phiên bản quy tắc tính ngày** cho phép đối soát.

## 6. Ví dụ Java 17: chuẩn hóa, cách ly, lọc và tổng hợp theo ngày Việt Nam

Ví dụ sau xử lý một lô nhận sự kiện. Mỗi `eventId` định danh một sự kiện; nguồn có thể gửi lại cùng bản ghi. Quy tắc minh họa: `eventTime` bắt buộc là ISO-8601 có offset; tiền VND là số nguyên không âm; chỉ trạng thái `PAID` được cộng doanh thu; ngày báo cáo tính theo `Asia/Ho_Chi_Minh`. Một sự kiện cùng ID và cùng nội dung chuẩn hóa chỉ tính một lần; cùng ID mà khác nội dung phải cách ly để điều tra.

```java
import java.math.BigDecimal;
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class DateTimeNormalizationDemo {
    record RawEvent(String eventId, String eventTime,
                    String amountVnd, String status) {}

    record NormalizedEvent(String eventId, Instant eventTime,
                           LocalDate businessDay, BigDecimal amountVnd,
                           String status) {}

    static final ZoneId BUSINESS_ZONE = ZoneId.of("Asia/Ho_Chi_Minh");

    static String required(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("MISSING_FIELD");
        }
        return value.trim();
    }

    static NormalizedEvent normalize(RawEvent raw) {
        String id = required(raw.eventId());
        String timeText = required(raw.eventTime());

        // ISO_OFFSET_DATE_TIME yêu cầu offset: Z, +07:00, -04:00 ...
        Instant eventInstant = OffsetDateTime.parse(
            timeText, DateTimeFormatter.ISO_OFFSET_DATE_TIME).toInstant();

        String amountText = required(raw.amountVnd());
        if (!amountText.matches("[0-9]+")) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(amountText);

        String status = required(raw.status()).toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new IllegalArgumentException("INVALID_STATUS");
        }

        LocalDate businessDay = eventInstant.atZone(BUSINESS_ZONE)
                                            .toLocalDate();
        return new NormalizedEvent(id, eventInstant, businessDay,
                                   amount, status);
    }

    public static void main(String[] args) {
        List<RawEvent> received = List.of(
            new RawEvent("E1", "2026-11-28T23:55:00+07:00", "100000", "paid"),
            new RawEvent("E2", "2026-11-28T17:05:00Z", "250000", "PAID"),
            new RawEvent("E3", "2026-11-29T00:05:00+07:00", "50000", "PAID"),
            new RawEvent("E4", "2026-11-28T16:58:00Z", "90000", "CANCELLED"),
            new RawEvent("E1", "2026-11-28T23:55:00+07:00", "100000", "paid"),
            new RawEvent("E5", "2026-11-29T00:10:00", "80000", "PAID"),
            new RawEvent("E6", "2026-11-29T01:20:00+07:00", "-2000", "PAID")
        );

        Map<String, NormalizedEvent> uniqueById = new LinkedHashMap<>();
        List<String> rejected = new ArrayList<>();
        int duplicateDeliveries = 0;

        for (RawEvent raw : received) {
            try {
                NormalizedEvent event = normalize(raw);
                NormalizedEvent old = uniqueById.putIfAbsent(
                    event.eventId(), event);
                if (old != null) {
                    if (old.equals(event)) {
                        duplicateDeliveries++;
                    } else {
                        rejected.add(event.eventId() + ": CONFLICTING_EVENT_ID");
                    }
                }
            } catch (DateTimeException | IllegalArgumentException ex) {
                rejected.add(raw.eventId() + ": " + ex.getMessage());
            }
        }

        long excluded = uniqueById.values().stream()
            .filter(e -> !e.status().equals("PAID")).count();

        Map<LocalDate, BigDecimal> revenueByDay = uniqueById.values().stream()
            .filter(e -> e.status().equals("PAID"))
            .collect(Collectors.groupingBy(
                NormalizedEvent::businessDay,
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO, NormalizedEvent::amountVnd, BigDecimal::add
                )
            ));

        long paidCount = uniqueById.size() - excluded;
        BigDecimal total = revenueByDay.values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal expected = uniqueById.values().stream()
            .filter(e -> e.status().equals("PAID"))
            .map(NormalizedEvent::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        // Bất biến áp dụng tại cùng ranh giới batch đã nhận.
        if (received.size() != uniqueById.size()
                               + duplicateDeliveries + rejected.size()) {
            throw new IllegalStateException("COUNT_MISMATCH");
        }
        if (total.compareTo(expected) != 0) {
            throw new IllegalStateException("TOTAL_MISMATCH");
        }

        revenueByDay.forEach((day, amount) ->
            System.out.printf("%s | %s VND%n", day, amount.toPlainString()));
        System.out.printf("received=%d acceptedUnique=%d duplicate=%d "
                + "rejected=%d paid=%d excluded=%d total=%s VND%n",
            received.size(), uniqueById.size(), duplicateDeliveries,
            rejected.size(), paidCount, excluded, total.toPlainString());
    }
}
```

Kết quả dự kiến:

```text
2026-11-28 | 100000 VND
2026-11-29 | 300000 VND
received=7 acceptedUnique=4 duplicate=1 rejected=2 paid=3 excluded=1 total=400000 VND
```

Đọc kết quả:

- `E2` dùng `Z` và `E3` dùng `+07:00`, nhưng cùng biểu diễn thời điểm `2026-11-28T17:05:00Z`. Vì có **hai `eventId` khác nhau**, đây vẫn là **hai sự kiện khác nhau** theo hợp đồng, mỗi sự kiện được tính một lần cho ngày 29/11.
- `E1` được nhận lại đúng cùng nội dung; lần nhận trùng không làm tăng doanh thu ngày 28/11.
- `E4` hợp lệ nhưng `CANCELLED` nên không góp doanh thu. `E5` thiếu offset và `E6` có số tiền âm bị cách ly.
- Đối soát số lượng: `7 lần nhận = 4 sự kiện duy nhất + 1 lần nhận trùng + 2 bản ghi lỗi`; `4 sự kiện duy nhất = 3 PAID + 1 CANCELLED`. Tổng nhóm `100000 + 300000 = 400000 VND` khớp tổng các sự kiện đủ điều kiện.

Đoạn code minh họa xử lý trên **tập hữu hạn trong RAM**, không phải pipeline production. Trong hệ thống thật, trạng thái chống trùng phải có thời hạn và cơ chế lưu bền vững, bản ghi cách ly cần mã lý do ổn định và nguồn/offset; dữ liệu tham chiếu cần phiên bản; kết quả ghi cần idempotency. Việc so `NormalizedEvent.equals` còn phụ thuộc toàn bộ trường chuẩn hóa: nếu cùng ID được gửi lại với nội dung khác không ảnh hưởng nghiệp vụ nhưng khác metadata, hợp đồng phải xác định rõ các trường dùng để so sánh thay vì tùy tiện coi là trùng hoặc xung đột.

## 7. Event time, ingestion time và processing time trong streaming

Dữ liệu đến liên tục không có điểm kết thúc tự nhiên. Đối với mỗi sự kiện, ít nhất ba thời điểm có thể liên quan:

| Thời điểm | Ai quyết định? | Công dụng chính |
| --- | --- | --- |
| **Event time** | Nguồn nghiệp vụ ghi khi sự kiện xảy ra | Chia ngày/cửa sổ theo nghiệp vụ; tái tính nhất quán |
| **Ingestion time** | Hệ thống thu thập ghi khi nhận sự kiện | Đo độ trễ, phát hiện nguồn gửi chậm |
| **Processing time** | Worker ghi khi thực thi xử lý | Đo độ trễ xử lý, hoạt động hạ tầng |

Ví dụ một giao dịch xảy ra **10:03**, bị mất kết nối, đến broker lúc **10:08** và được worker xử lý lúc **10:11**. Nếu chỉ số là “giao dịch theo thời điểm thanh toán”, nó thuộc cửa sổ **10:00–10:05** khi nhóm theo event time. Việc xử lý lúc 10:11 không được tự ý chuyển giao dịch sang cửa sổ **10:10–10:15**.

### 7.1. Cửa sổ thời gian và ranh giới nhóm

Một cửa sổ tumbling 5 phút có thể dùng `Instant` làm khóa thời gian:

```java
import java.time.Duration;
import java.time.Instant;

static Instant fiveMinuteWindowStart(Instant eventTime) {
    long widthMs = Duration.ofMinutes(5).toMillis();
    long startMs = Math.floorDiv(eventTime.toEpochMilli(), widthMs) * widthMs;
    return Instant.ofEpochMilli(startMs);
}
```

Với cách chia theo UTC như trên, mỗi cửa sổ là `[windowStart, windowStart + 5 phút)`; phần tử đúng mốc cuối được tính vào cửa sổ tiếp theo. Đây là cách phù hợp cho cửa sổ độ dài cố định **5 phút**. Với cửa sổ theo **ngày địa phương** hoặc tháng lịch, nên tạo biên bằng `LocalDate`/`ZonedDateTime` theo zone nghiệp vụ; ngày có DST có thể không dài đúng 24 giờ.

**Chú ý độ chính xác:** phép `toEpochMilli()` chuyển từ `Instant` sang mili giây và có thể làm mất phần nano giây. Điều này phù hợp khi hợp đồng chỉ cần mili giây; nếu cần độ chính xác nano giây, hãy tính ranh giới trên đơn vị có khả năng giữ độ chính xác phù hợp và kiểm tra miền của `Instant`.

### 7.2. Watermark và dữ liệu đến muộn

Trong dòng liên tục, sự kiện có thể đến **sai thứ tự** hoặc đến sau khi một cửa sổ đã phát kết quả. Watermark là cơ chế biểu diễn tiến độ thời gian sự kiện theo giả định của engine, giúp xác định khi nào có thể chốt hoặc dọn trạng thái cửa sổ. Watermark **không phải chứng nhận tuyệt đối** rằng không còn sự kiện cũ.

Ví dụ engine đã thấy event time 10:09 rồi mới nhận sự kiện mang event time 10:03. Nếu hệ thống đã công bố tổng 10:00–10:05, hợp đồng phải chọn cách xử lý bản ghi muộn: tiếp nhận và **upsert kết quả cập nhật**, giữ cửa sổ mở thêm thời hạn, cách ly khi vượt quá giới hạn, hoặc đối soát bù bằng batch. Không nên âm thầm bỏ khi chỉ số tài chính yêu cầu độ chính xác cao.

Với **sliding window** chồng nhau, một sự kiện có thể đóng góp vào nhiều cửa sổ theo định nghĩa, nên công thức đối soát “mỗi sự kiện đúng một nhóm” của tumbling window không còn đúng. Cần ghi rõ loại window, độ dài, bước trượt, múi giờ/căn chỉnh, allowed lateness và cơ chế phát bản cập nhật.

## 8. Chuẩn hóa thời gian trong batch, stream và hệ phân tán

| Tình huống | Điều kiện cần bảo toàn | Nguy cơ |
| --- | --- | --- |
| **Batch** đọc file chốt ngày | Cùng đầu vào và quy tắc zone cho cùng `businessDay` | Đổi múi giờ máy chủ làm thay đổi khóa ngày |
| **Micro-batch** đọc từng đoạn của nguồn liên tục | Không lệch cửa sổ khi một sự kiện nằm đúng biên hai lô | Dùng thời điểm chạy job thay event time |
| **Streaming** cập nhật state theo window | Sự kiện đến muộn được xử lý đúng chính sách | Công bố kết quả cuối quá sớm, dọn state quá nhanh |
| **Phân tán** qua nhiều worker | Tất cả worker dùng cùng schema, zone ID, chính sách parse và phiên bản quy tắc | Máy khác tzdb hoặc cấu hình locale dẫn đến nhóm khác nhau |
| **Join** hai dòng sự kiện theo thời gian | Cùng loại thời gian và biểu diễn `Instant`, có điều kiện thời gian rõ | Join một phía theo UTC, phía khác theo local string |

Nếu nhiều worker trong cluster có **phiên bản tzdb không đồng nhất**, cách quy đổi ngày giờ ở những nơi có thay đổi quy tắc DST có thể cho kết quả khác nhau. Nên đồng bộ runtime/tzdb, ghi phiên bản quy tắc cần kiểm toán, có bộ kiểm thử các thời điểm biên và tái xử lý khi quy tắc thay đổi nếu nghiệp vụ yêu cầu.

**Trạng thái** của tổng hợp theo cửa sổ phải được checkpoint cùng tiến độ đọc; nếu worker lỗi sau khi ghi kết quả nhưng trước commit offset, nguồn có thể gửi lại sự kiện. Cần kết hợp `eventId`, idempotency/upsert và cơ chế state/checkpoint để kết quả không bị cộng hai lần. Không suy ra bảo đảm *exactly-once* chỉ từ việc parse timestamp thành công.

**Điều tiết tải** cũng ảnh hưởng độ trễ: khi đầu vào nhanh hơn tốc độ xử lý, backlog tăng làm `processingTime - eventTime` lớn hơn. Backpressure, giới hạn hàng đợi, buffer có kiểm soát và mở rộng worker là công cụ vận hành; chúng không thay đổi `eventTime` của dữ liệu. Vì vậy, không được “sửa” event time thành thời điểm worker nhận để che độ trễ.

## 9. Các bất biến kiểm chứng được

Hãy viết điều kiện trước khi triển khai, sau đó kiểm tra bằng bộ dữ liệu có đáp án xác định:

| Bất biến | Cách kiểm tra |
| --- | --- |
| **Giữ nguyên thời điểm** | Parse cùng sự kiện với `Z` và `+07:00` tạo `Instant` bằng nhau |
| **Không phụ thuộc zone máy chủ** | Kết quả chuẩn hóa giống nhau dù runtime chạy ở các múi giờ mặc định khác nhau |
| **Đúng ngày nghiệp vụ** | `2026-11-28T17:05:00Z` thuộc ngày `2026-11-29` tại `Asia/Ho_Chi_Minh` |
| **Không chấp nhận giờ mơ hồ khi chưa có chính sách** | Chuỗi thiếu offset, DST gap và DST overlap được phát hiện, xử lý công khai |
| **Đối soát số lượng** | `received = acceptedUnique + duplicateDeliveries + rejected` trong phạm vi đã chốt và các nhánh loại trừ nhau |
| **Bảo toàn số tiền** | Tổng các ngày bằng tổng tiền từ các sự kiện `PAID` hợp lệ, duy nhất và được tính |
| **Đúng cửa sổ** | Sự kiện nằm đúng `windowEnd` đi vào cửa sổ kế tiếp với tumbling window |
| **Phát lại không làm thay đổi tổng** | Ghi lại sự kiện có cùng ID không nhân đôi kết quả sau checkpoint/restart |
| **Cập nhật dữ liệu đến muộn** | Hệ thống sửa hoặc cách ly theo chính sách và giữ dấu vết phiên bản kết quả |

Với `BigDecimal`, để so giá trị tiền khi scale khác nhau, có thể dùng `a.compareTo(b) == 0`. Với thời gian, so `Instant.equals(...)` hoặc `compareTo(...)` để so cùng thời điểm; **đừng so sánh chuỗi hiển thị** vì các offset khác nhau có thể cùng một thời điểm.

### Các tình huống biên nên kiểm thử

1. Hai chuỗi thời gian có offset khác nhau nhưng biểu diễn cùng một `Instant`.
2. Thời điểm **23:59:59** và **00:00:00** ở múi giờ nghiệp vụ; một bản ghi sát biên ngày.
3. ISO-8601 có phần mili giây/nano giây và trường hợp độ chính xác nguồn không như dự kiến.
4. Timestamp Unix trong đơn vị giây và milli giây; giá trị âm tương ứng thời điểm trước 1970 nếu hợp đồng cho phép.
5. Ngày không hợp lệ như `2026-02-30`, chuỗi mơ hồ kiểu `01/02/2026`, timestamp thiếu offset.
6. DST gap/overlap, ngày 23/25 giờ tại vùng có DST, và lịch sử với quy tắc zone thay đổi.
7. Sự kiện đến sai thứ tự, gửi lại, đến muộn hoặc bản ghi có `eventTime` vượt xa tương lai.
8. Nhiều worker cùng xử lý dữ liệu với cùng cấu hình zone và cùng phiên bản quy tắc.

## 10. Những lỗi thường gặp và cách phòng tránh

| Lỗi | Hậu quả | Cách giải quyết |
| --- | --- | --- |
| Dùng `LocalDateTime` cho một sự kiện đã xảy ra mà không có zone | Không thể biết duy nhất thời điểm | Yêu cầu offset/zone hoặc hợp đồng nguồn đủ rõ |
| Dùng `ZoneId.systemDefault()` | Chạy trên máy khác cho ngày nhóm khác nhau | Dùng `ZoneId` từ cấu hình nghiệp vụ có kiểm soát |
| Cắt `substring(0, 10)` từ UTC timestamp làm ngày báo cáo | Sai ngày gần nửa đêm ở khu vực khác UTC | Chuyển `Instant` sang zone báo cáo rồi lấy `LocalDate` |
| Nhầm Unix epoch seconds với milliseconds | Thời gian sai rất xa | Tách kiểu/field theo đơn vị; kiểm tra miền giá trị |
| Dùng offset cố định cho vùng có DST | Sai trong một phần năm và lịch sử | Dùng zone ID với quy tắc tzdb phù hợp |
| Tự sửa DST gap hoặc chọn overlap mà không công bố | Có thể đổi ý nghĩa lịch hẹn hoặc sự kiện | Kiểm tra `getValidOffsets`, áp chính sách minh bạch |
| So sánh timestamp dưới dạng chuỗi | Hai offset biểu diễn cùng thời điểm vẫn bị coi khác | So `Instant`, giữ định dạng hiển thị riêng |
| Thay `eventTime` lỗi bằng thời điểm nhận | Dữ liệu sai được hợp thức hóa, nhóm sai | Cách ly, giữ nguồn và mã lỗi |
| Dùng `processingTime` làm khóa cửa sổ nghiệp vụ | Retry/quá tải làm biến động số liệu lịch sử | Chia nhóm theo event time theo hợp đồng |
| Tính ngày địa phương bằng đúng 24 giờ | Sai ngày có DST | Dùng hai mốc `atStartOfDay(zone)` liên tiếp |

## 11. Bài tập vận dụng

**Bài 1 — Cùng thời điểm, khác chuỗi.** Hai sự kiện có timestamp `2026-11-29T00:15:00+07:00` và `2026-11-28T17:15:00Z`. Hãy quy đổi sang `Instant` và ngày báo cáo theo `Asia/Ho_Chi_Minh`. Nếu có hai `eventId` khác nhau, hai sự kiện có bị coi là trùng chỉ vì timestamp giống nhau không?

**Bài 2 — Sai ngày do cắt chuỗi.** Dữ liệu ghi `2026-11-30T18:30:00Z`, một pipeline lấy 10 ký tự đầu làm ngày, pipeline khác quy đổi theo Việt Nam trước khi nhóm. Hai pipeline tính ngày nào? Hãy giải thích tại sao kết quả khác.

**Bài 3 — Giờ không tồn tại.** Một nguồn gửi `2026-03-08T02:30:00` cùng `America/New_York`, nhưng không gửi offset. Hãy mô tả `getValidOffsets()` trả về gì và phương án xử lý nếu hợp đồng yêu cầu timestamp phải chỉ một thời điểm duy nhất.

**Bài 4 — Cửa sổ và độ trễ.** Sự kiện xảy ra lúc 10:03, đến broker 10:09, xử lý lúc 10:11. Pipeline tính cửa sổ 5 phút theo event time, sau đó một worker khác xử lý lại vì lỗi checkpoint. Hãy xác định cửa sổ, cơ chế chống trùng và cách cập nhật nếu tổng đã công bố trước khi sự kiện đến.

**Gợi ý đối chiếu:** Bài 1 cùng `Instant` và ngày 29/11 nhưng hai `eventId` khác nhau không tự động là trùng; Bài 2 cắt chuỗi cho 30/11 trong khi giờ Việt Nam là **01:30 ngày 01/12**; Bài 3 là DST gap nên không có offset hợp lệ, cần từ chối hoặc áp quy tắc sửa được công bố; Bài 4 thuộc `[10:00, 10:05)`, cần định danh sự kiện, checkpoint và quy tắc late event/upsert.

### Ghi nhớ

- **Chuẩn hóa thời gian** phải bảo toàn đúng `Instant` và ngữ nghĩa sự kiện; đổi định dạng chuỗi đơn thuần không đủ.
- **Offset** xác định chênh lệch UTC cho một lần biểu diễn; **ZoneId** mô tả quy tắc theo khu vực. `LocalDateTime` thiếu ngữ cảnh zone có thể mơ hồ.
- Trong Java, dùng `OffsetDateTime` để parse chuỗi có offset, `Instant` để lưu/so thời điểm, `ZonedDateTime` và `LocalDate` để tính ngày nghiệp vụ.
- **Ngày báo cáo và cửa sổ thời gian** phải dùng múi giờ và ranh giới đã được định nghĩa; một ngày theo lịch không luôn dài 24 giờ ở nơi có DST.
- Trong batch, streaming và phân tán, cần thống nhất quy tắc parse, phiên bản zone/tzdb, event time, watermark, state và checkpoint; theo dõi độ trễ và đối soát để phát hiện sai nhóm, thiếu hoặc đếm trùng sự kiện.

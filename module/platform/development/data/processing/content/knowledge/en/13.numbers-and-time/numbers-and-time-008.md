# Tính khoảng thời gian với ranh giới ngày và thay đổi giờ địa phương

> **Chương:** Số và thời gian  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp với Java Collections và Stream API; phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Một hệ thống cần tính số giờ hoạt động của cửa hàng trong ngày, thời gian thực hiện giao dịch và doanh thu theo **ngày địa phương**. Nếu cứ coi “một ngày” là 24 giờ, kết quả sẽ sai ở những nơi có thay đổi giờ mùa hè (*daylight saving time*, DST): có ngày chỉ gồm **23 giờ thực tế**, có ngày gồm **25 giờ thực tế**. Một ca làm việc bắt đầu lúc 23:30 và kết thúc lúc 00:15 ngày hôm sau cũng không thể tính chính xác bằng cách chỉ trừ hai giá trị `LocalTime` mà bỏ qua ngày.

Trong DATA_PROCESSING, lỗi thời gian không chỉ làm sai thời lượng: nó còn làm sự kiện rơi vào sai cửa sổ, tạo số liệu nhóm theo ngày sai, phá vỡ đối soát batch, gây kết quả khác khi replay streaming và khiến phép join theo thời điểm hiệu lực chọn nhầm bản tham chiếu.

**Quy tắc trung tâm:** trước khi tính hiệu hai mốc hoặc phân nhóm theo ngày, phải xác định rõ câu hỏi thuộc loại nào:

- **Bao nhiêu thời gian thực sự trôi qua?** Tính trên trục thời gian tuyệt đối, thường bằng `Instant` và `Duration`.
- **Cách nhau bao nhiêu ngày/tuần/tháng theo lịch?** Tính bằng `LocalDate`, `Period` hoặc quy tắc lịch theo vùng.
- **Giờ/ngày tại địa phương nào?** Phải có `ZoneId` và chính sách xử lý thay đổi offset.
- **Cửa sổ nào chứa sự kiện?** Phải xác định event time, vùng tính ngày, ranh giới bao gồm/không bao gồm và chính sách sự kiện đến muộn.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt `Instant`, `LocalDate`, `LocalDateTime`, `ZonedDateTime`, `ZoneOffset`, `Duration` và `Period`.
2. Tính thời gian trôi qua chính xác khi đi qua nửa đêm, nhiều ngày hoặc lúc offset địa phương thay đổi.
3. Hiểu vì sao `plusDays(1)` và `plusHours(24)` không luôn cho cùng mốc kết thúc.
4. Phát hiện khoảng trống (*gap*) và khoảng trùng (*overlap*) của đồng hồ địa phương khi DST thay đổi; lựa chọn chính sách hợp lệ.
5. Định nghĩa cửa sổ ngày địa phương dạng `[startInclusive, endExclusive)` rồi dùng để lọc, nhóm, tổng hợp dữ liệu bằng Java Collections và Stream API.
6. Phân biệt cửa sổ lịch theo vùng với cửa sổ 24 giờ cố định, event time với processing time trong streaming.
7. Kiểm chứng tính nhất quán về vùng giờ, ranh giới, tỷ lệ bản ghi bị lỗi và khả năng tái lập trong batch/phân tán.

## 2. Một “thời điểm” có thể được biểu diễn theo nhiều cách

Java `java.time` cung cấp các kiểu giải quyết những câu hỏi khác nhau. Không nên thay chúng cho nhau theo cảm tính.

| Kiểu | Mô tả | Thường dùng khi | Không nên ngầm hiểu |
| --- | --- | --- | --- |
| `Instant` | Một thời điểm duy nhất trên trục UTC, không mang tên vùng giờ | Timestamp sự kiện, audit, tính độ trễ, so sánh tuyệt đối | Không thể từ một `Instant` suy ra “ngày kinh doanh địa phương” nếu thiếu `ZoneId` |
| `LocalDate` | Ngày theo lịch, không có giờ hoặc vùng | Ngày báo cáo, ngày sinh, ngày hóa đơn theo vùng đã biết | Không biểu diễn một mốc tuyệt đối; một ngày không bắt buộc dài 24 giờ |
| `LocalTime` | Giờ-phút-giây trong một ngày, không có ngày/vùng | Giờ mở cửa dạng lịch biểu | Không đủ để tính một ca đi qua nửa đêm |
| `LocalDateTime` | Ngày và giờ địa phương nhưng **không có offset hoặc vùng** | Lịch hẹn trước khi gắn vùng; raw input có timezone đi kèm ở metadata | Không nhất thiết ánh xạ duy nhất đến một `Instant` |
| `ZoneOffset` | Độ lệch cố định với UTC, ví dụ `+07:00` hoặc `+02:00` | Tái tạo một mốc thời gian khi offset đã được nguồn khai báo | Không chứa các quy tắc DST lịch sử/tương lai của một khu vực |
| `ZoneId` | Tên vùng và bộ quy tắc offset, ví dụ `Europe/Berlin` | Quy tắc theo lịch địa phương, lịch sử chuyển giờ | Không tương đương một offset cố định |
| `ZonedDateTime` | Ngày-giờ địa phương cùng `ZoneId` và offset được chọn | Hiển thị/lập lịch theo vùng; cộng ngày lịch qua DST | Không phải mọi local date-time đều tồn tại hoặc duy nhất |
| `OffsetDateTime` | Ngày-giờ cùng offset được khai báo | Parse thông điệp có `+02:00` hoặc `Z` | Offset riêng không mô tả mọi quy tắc của một vùng như Berlin |
| `Duration` | Độ dài thời gian theo giây/nanosecond trên trục thời gian | SLA trôi qua, xử lý, độ trễ, khoảng cách giữa hai `Instant` | `Duration.ofDays(1)` là **24 giờ**, không phải “ngày lịch tiếp theo” |
| `Period` | Số năm, tháng, ngày theo lịch ISO | Tuổi, kỳ thanh toán, tăng một tháng lịch | Tháng không có số giây cố định; có thể phụ thuộc ngày khởi đầu |

Một giao dịch xảy ra tại `2026-03-29T01:30:00Z` là một `Instant` duy nhất. Ở vùng `Europe/Berlin` vào thời điểm đó, đồng hồ hiển thị `03:30` (sau khi DST bắt đầu); ở `Asia/Ho_Chi_Minh` đồng hồ hiển thị `08:30`. **Cùng một thời điểm có thể thuộc những ngày địa phương khác nhau** khi xét nhiều múi giờ.

### Không đánh đồng offset với zone

Ví dụ `+01:00` là offset mà Berlin có thể sử dụng vào mùa đông; `+02:00` có thể xuất hiện vào mùa hè. Lưu duy nhất `+01:00` sẽ không đủ để biết cách chuyển ngày theo quy tắc Berlin sau nhiều tháng. Để tính ngày báo cáo của chi nhánh Berlin, lưu hoặc có quyền truy xuất `ZoneId.of("Europe/Berlin")`. Nếu yêu cầu tái lập đúng theo phiên bản lịch sử, nên lưu cả ID vùng và phiên bản quy tắc time zone đã dùng.

## 3. Ba câu hỏi khác nhau về một khoảng thời gian

Giả sử lịch hoạt động của một chi nhánh bắt đầu lúc 00:00 ngày 29/03/2026 tại Berlin và kết thúc lúc 00:00 ngày 30/03/2026 tại Berlin. Trong khoảng này, đồng hồ chuyển từ `02:00` thẳng tới `03:00` do DST bắt đầu.

| Câu hỏi | Cách biểu diễn | Đáp án |
| --- | --- | --- |
| Hai mốc cách nhau bao nhiêu **ngày lịch**? | `LocalDate` 29/03 → 30/03 | 1 ngày lịch |
| Giữa hai mốc có bao nhiêu **giờ thực sự trôi qua**? | `Instant` đầu → `Instant` cuối | 23 giờ |
| “Sau đúng 24 giờ” kể từ 00:00 ngày 29/03 là lúc nào ở Berlin? | Cộng `Duration.ofHours(24)` | 01:00 ngày 30/03 (giờ địa phương) |

Ngược lại, Berlin kết thúc DST ngày **25/10/2026**: đồng hồ chạy lại một giờ trong buổi sáng. Khoảng từ 00:00 ngày 25/10 đến 00:00 ngày 26/10 là **1 ngày lịch nhưng 25 giờ thực tế**.

Đây không phải lỗi của Java. Các kết quả khác nhau vì chúng trả lời **những câu hỏi khác nhau**.

### “Qua nửa đêm” không tự đồng nghĩa “qua 24 giờ”

Một ca trực bắt đầu `23:30` hôm trước và kết thúc `00:15` hôm sau có thời gian 45 phút **nếu** hai mốc thực tế cách nhau như vậy. Nhưng nếu đầu vào chỉ có `LocalTime.of(23,30)` và `LocalTime.of(0,15)`, không có ngày/vùng, không thể biết ca dài 45 phút, nhiều ngày hay có đi qua đợt đổi giờ hay không.

Cần gắn **ngày bắt đầu**, **ngày kết thúc** và **vùng giờ/offset** theo hợp đồng nguồn, hoặc nhận hai `Instant`. Không nên sửa số phút âm thành số dương bằng phép `+ 24*60` trong mọi trường hợp: cách đó giả định ca kết thúc vào **ngày kế tiếp duy nhất**, không kiểm chứng DST và các ca kéo dài nhiều ngày.

## 4. Tính độ dài thực tế bằng `Instant` và `Duration`

Để tính khoảng thời gian thực sự trôi qua, biến hai mốc có timezone xác thực thành `Instant` rồi trừ:

```java
import java.time.Duration;
import java.time.Instant;

Instant started = Instant.parse("2026-03-28T23:30:00Z");
Instant ended   = Instant.parse("2026-03-29T00:15:00Z");

Duration elapsed = Duration.between(started, ended);
System.out.println(elapsed.toMinutes()); // 45
```

`Instant` có cùng ý nghĩa dù nguồn gửi thông tin ở múi giờ nào, miễn việc parse đã xác định chính xác thời điểm. `Duration.between(start, end)` trả độ dài có dấu: nếu end sớm hơn start trên trục thời gian, kết quả âm. Đừng tự dùng `abs()` che dữ liệu đảo mốc; trường hợp đó thường cần validate hoặc chính sách xử lý cụ thể.

**Độ chính xác:** `Duration.toHours()` và `toMinutes()` trả **số đơn vị nguyên** bằng cách lấy phần nguyên theo quy tắc của API. Nếu cần thời gian đến giây hoặc nanosecond, giữ `Duration`/`Instant` cho đến bước biểu diễn, không làm tròn sớm.

Ví dụ một khoảng dài 59 phút 59 giây sẽ có `toMinutes() == 59`, không phải 60. Với tính phí theo giờ hoặc SLA, cần quy tắc làm tròn riêng (làm tròn lên, xuống, theo block 15 phút...) trước khi biểu diễn đơn vị nghiệp vụ.

### Khi nào dùng `Period` và `ChronoUnit.DAYS`?

Với số **ngày lịch**:

```java
import java.time.LocalDate;
import java.time.Period;
import java.time.temporal.ChronoUnit;

LocalDate from = LocalDate.of(2026, 3, 29);
LocalDate to   = LocalDate.of(2026, 3, 30);

Period calendar = Period.between(from, to);
long calendarDays = ChronoUnit.DAYS.between(from, to);

System.out.println(calendar);    // P1D
System.out.println(calendarDays); // 1
```

Đây là 1 ngày theo lịch, không phải kết luận “đúng 24 giờ”. Với tháng, `LocalDate.plusMonths(1)` là phép toán lịch, không phải một số giây cố định. Ví dụ ngày 31/01 có thể chuyển tới ngày cuối tháng 2 khi cộng một tháng; chính sách cho kỳ thanh toán và cuối tháng cần được quyết định rõ.

## 5. Cửa sổ ngày địa phương phải có `ZoneId`

Để tính doanh thu của **ngày 29/03/2026 ở Berlin**, không dùng `[2026-03-29T00:00Z, 2026-03-30T00:00Z)`. Đó là một **ngày UTC**, không trùng với ngày địa phương Berlin.

Thay vào đó, xác định:

\[
\text{start}(d,z)=d.\operatorname{atStartOfDay}(z).\operatorname{toInstant}()
\]

\[
\text{end}(d,z)=(d+1\ \text{ngày lịch}).\operatorname{atStartOfDay}(z).\operatorname{toInstant}()
\]

và dùng khoảng **nửa kín** `[start, end)`: bao gồm điểm đầu, không bao gồm điểm cuối.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId zone = ZoneId.of("Europe/Berlin");
LocalDate day = LocalDate.of(2026, 3, 29);

Instant startInclusive = day.atStartOfDay(zone).toInstant();
Instant endExclusive = day.plusDays(1)
    .atStartOfDay(zone).toInstant();

// Berlin ngày 29/03/2026:
System.out.println(startInclusive); // 2026-03-28T23:00:00Z
System.out.println(endExclusive);   // 2026-03-29T22:00:00Z
```

Khoảng có độ dài **23 giờ** trong thời gian tuyệt đối. Một event `2026-03-29T21:59:59.999Z` thuộc ngày 29/03 ở Berlin; event `2026-03-29T22:00:00Z` thuộc ngày 30/03.

### Vì sao dùng khoảng `[start, end)`?

Nếu cả hai ngày liên tiếp đều lấy điểm cuối bằng `<= end`, event đúng nửa đêm sẽ bị tính **hai lần**. Với khoảng nửa kín:

```text
Ngày D:     [start(D),   start(D+1))
Ngày D+1:   [start(D+1), start(D+2))
                           ^
Một event đúng start(D+1) chỉ thuộc ngày D+1.
```

Điều này cũng hữu ích khi chia cửa sổ 5 phút, cửa sổ giờ, tháng, quý và partition theo thời gian. Không dùng “23:59:59” làm điểm cuối thay cho “00:00 ngày sau”, vì event có phần nano giây cuối ngày có thể bị bỏ sót.

### Không phải vùng nào cũng có nửa đêm hợp lệ

`LocalDate.atStartOfDay(ZoneId)` trả **thời điểm sớm nhất hợp lệ của ngày đó theo vùng**. Ở một số vùng/lịch sử, thay đổi offset xảy ra ngay vào nửa đêm; ranh giới có thể không hiển thị là `00:00`. Thậm chí có những lịch sử thay đổi vùng khiến **một ngày địa phương bị bỏ qua hoàn toàn**. Vì vậy xây ranh giới từ quy tắc vùng tốt hơn gắn offset cố định hoặc tự tạo `LocalDateTime 00:00` rồi giả định luôn hợp lệ.

Với kỳ báo cáo rất dài, lưu `ZoneId` và quyết định nghiệp vụ về những ngày địa phương đặc biệt. Một ngày có độ dài thời gian thực là 0 trong một trường hợp hiếm không nên bị biến thành “24 giờ” chỉ vì công thức mặc định.

## 6. Thay đổi giờ địa phương: khoảng trống và khoảng trùng

Ở những vùng chuyển DST, một `LocalDateTime` có thể có:

- **Đúng một offset hợp lệ:** thời điểm địa phương rõ ràng.
- **Không có offset hợp lệ (gap):** đồng hồ nhảy qua thời điểm đó; thời gian địa phương ấy **không xảy ra**.
- **Hai offset hợp lệ (overlap):** đồng hồ lùi lại; cùng giờ địa phương **xảy ra hai lần**.

Ví dụ dùng `Europe/Berlin` trong năm 2026:

| Thời điểm địa phương | Offset hợp lệ | Ý nghĩa |
| --- | --- | --- |
| 29/03/2026 01:30 | `+01:00` | Trước khi DST bắt đầu |
| 29/03/2026 02:30 | Không có | Đồng hồ nhảy từ 02:00 lên 03:00 |
| 29/03/2026 03:30 | `+02:00` | Sau khi DST bắt đầu |
| 25/10/2026 02:30 | `+02:00` **hoặc** `+01:00` | 02:30 xuất hiện hai lần khi đồng hồ lùi |

### Gap: giờ địa phương không tồn tại

Nếu thiết bị gửi “29/03/2026 02:30 Europe/Berlin” không kèm offset, một pipeline không thể khẳng định đây là mốc tuyệt đối hợp lệ. Có thể:

1. **Reject/quarantine** và yêu cầu nguồn sửa hoặc bổ sung offset — an toàn khi cần độ chính xác.
2. **Dịch về thời điểm hợp lệ kế tiếp** nếu đây là chính sách lịch hẹn đã được phê duyệt (không dùng như “sửa lỗi chắc chắn” của log thực tế).
3. **Tra lại thiết bị/nguồn có offset** nếu có dữ liệu gốc tin cậy.

`LocalDateTime.atZone(zone)` có chính sách mặc định xử lý gap bằng cách đẩy giờ địa phương tới mốc hợp lệ. Điều này thuận tiện cho **lập lịch**, nhưng khi parse log/audit nên chủ động kiểm tra để không âm thầm “sửa” một sự kiện sai.

### Overlap: một giờ địa phương có hai thời điểm thực

`25/10/2026 02:30 Europe/Berlin` có thể là:

- `02:30+02:00` — lần xuất hiện đầu.
- `02:30+01:00` — lần xuất hiện thứ hai, **muộn hơn 1 giờ thực tế**.

Nếu chỉ lưu `LocalDateTime`, không thể biết đó là lần nào. Nên yêu cầu nguồn gửi offset hoặc `Instant`/sequence để phân biệt. Khi nhập lịch hẹn và cần chọn một trong hai, phải đưa quy tắc chọn vào hợp đồng và metadata, không phụ thuộc ngẫu nhiên thứ tự xử lý.

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.List;

ZoneId berlin = ZoneId.of("Europe/Berlin");
LocalDateTime repeated = LocalDateTime.of(2026, 10, 25, 2, 30);

List<ZoneOffset> validOffsets =
    berlin.getRules().getValidOffsets(repeated);
// validOffsets chứa +02:00 và +01:00.

ZonedDateTime first = ZonedDateTime.ofLocal(
    repeated, berlin, ZoneOffset.ofHours(2));
ZonedDateTime second = ZonedDateTime.ofLocal(
    repeated, berlin, ZoneOffset.ofHours(1));

// Hai hiển thị cùng 02:30, nhưng khác Instant đúng 1 giờ.
```

**Lưu ý:** `ZonedDateTime.ofLocal` ưu tiên offset nếu offset nằm trong tập hợp hợp lệ. Nếu offset không hợp lệ, API có cơ chế mặc định để resolve theo zone; với dữ liệu cần chính xác, phải kiểm tra offset trước hoặc dùng một phương thức strict.

## 7. Java 17: tính theo ngày địa phương và xử lý DST một cách tường minh

Ví dụ tổng hợp này sử dụng `Europe/Berlin` **để minh họa**, không giả định mọi địa điểm đều có DST. Đoạn mã có thể đặt vào `CivilDayIntervalDemo.java` và chạy với Java 17+.

Hợp đồng:

- `Sale.eventTime` luôn là `Instant`; không có timestamp thiếu offset bị parse ngầm.
- Mỗi ngày báo cáo là khoảng nửa kín từ đầu ngày địa phương đến đầu ngày địa phương kế tiếp.
- `localToZonedStrict` từ chối giờ địa phương không tồn tại và yêu cầu offset khi một giờ xuất hiện hai lần.
- Tổng doanh thu theo ngày dựa trên `eventTime` và `ZoneId` của báo cáo, không dựa vào thời gian nhận.
- Các phép tính dùng `BigDecimal`, tránh sai số dấu phẩy động khi cộng tiền.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.Period;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class CivilDayIntervalDemo {
    record Sale(String id, Instant eventTime, BigDecimal amount) {
        Sale {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(eventTime, "eventTime");
            Objects.requireNonNull(amount, "amount");
            if (id.isBlank() || amount.signum() < 0) {
                throw new IllegalArgumentException("Invalid sale");
            }
        }
    }

    record DayRange(
        LocalDate day, ZoneId zone,
        Instant startInclusive, Instant endExclusive
    ) {
        DayRange {
            Objects.requireNonNull(day, "day");
            Objects.requireNonNull(zone, "zone");
            Objects.requireNonNull(startInclusive, "start");
            Objects.requireNonNull(endExclusive, "end");
            if (endExclusive.isBefore(startInclusive)) {
                throw new IllegalArgumentException("Reverse interval");
            }
        }

        boolean contains(Instant eventTime) {
            Objects.requireNonNull(eventTime, "eventTime");
            return !eventTime.isBefore(startInclusive)
                && eventTime.isBefore(endExclusive);
        }

        Duration elapsed() {
            return Duration.between(startInclusive, endExclusive);
        }
    }

    static DayRange dayRange(LocalDate day, ZoneId zone) {
        Objects.requireNonNull(day, "day");
        Objects.requireNonNull(zone, "zone");

        Instant start = day.atStartOfDay(zone).toInstant();
        Instant end = day.plusDays(1)
            .atStartOfDay(zone).toInstant();
        return new DayRange(day, zone, start, end);
    }

    // Không nhận ngầm giờ nằm trong DST gap/overlap.
    static ZonedDateTime localToZonedStrict(
        LocalDateTime local, ZoneId zone,
        ZoneOffset preferredOffset
    ) {
        Objects.requireNonNull(local, "local");
        Objects.requireNonNull(zone, "zone");

        List<ZoneOffset> valid =
            zone.getRules().getValidOffsets(local);

        if (valid.isEmpty()) {
            throw new IllegalArgumentException(
                "Nonexistent local time: " + local);
        }

        if (valid.size() == 2
                && (preferredOffset == null
                    || !valid.contains(preferredOffset))) {
            throw new IllegalArgumentException(
                "Ambiguous local time: require a valid offset");
        }

        ZoneOffset chosen = preferredOffset;
        if (chosen == null) {
            chosen = valid.get(0);
        }
        if (!valid.contains(chosen)) {
            throw new IllegalArgumentException(
                "Offset not valid for this local time");
        }

        return ZonedDateTime.ofLocal(local, zone, chosen);
    }

    static Map<LocalDate, BigDecimal> totalsByLocalDay(
        List<Sale> sales, ZoneId zone
    ) {
        Objects.requireNonNull(sales, "sales");
        Objects.requireNonNull(zone, "zone");

        Map<LocalDate, BigDecimal> totals = sales.stream()
            .collect(Collectors.toMap(
                sale -> sale.eventTime()
                    .atZone(zone)
                    .toLocalDate(),
                Sale::amount,
                BigDecimal::add
            ));
        return Map.copyOf(totals);
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        ZoneId berlin = ZoneId.of("Europe/Berlin");
        LocalDate spring = LocalDate.of(2026, 3, 29);
        LocalDate autumn = LocalDate.of(2026, 10, 25);

        DayRange springDay = dayRange(spring, berlin);
        DayRange autumnDay = dayRange(autumn, berlin);

        check(springDay.elapsed().equals(Duration.ofHours(23)),
            "Spring day must have 23 elapsed hours");
        check(autumnDay.elapsed().equals(Duration.ofHours(25)),
            "Autumn day must have 25 elapsed hours");
        check(Period.between(spring, spring.plusDays(1))
                .equals(Period.ofDays(1)),
            "Exactly one calendar day");
        check(ChronoUnit.DAYS.between(
                spring, spring.plusDays(1)) == 1,
            "Calendar day count mismatch");

        ZonedDateTime springStart = spring.atStartOfDay(berlin);
        check(springStart.plusDays(1).toLocalTime()
                .equals(LocalTime.MIDNIGHT),
            "plusDays must land on next local midnight");
        check(springStart.plusHours(24).toLocalTime()
                .equals(LocalTime.of(1, 0)),
            "plusHours(24) must land at 01:00 local time");

        LocalDateTime gap = LocalDateTime.of(2026, 3, 29, 2, 30);
        check(berlin.getRules().getValidOffsets(gap).isEmpty(),
            "DST spring gap was not detected");

        LocalDateTime overlap =
            LocalDateTime.of(2026, 10, 25, 2, 30);
        check(berlin.getRules()
                .getValidOffsets(overlap).size() == 2,
            "DST autumn overlap was not detected");

        ZonedDateTime first0230 = localToZonedStrict(
            overlap, berlin, ZoneOffset.ofHours(2));
        ZonedDateTime second0230 = localToZonedStrict(
            overlap, berlin, ZoneOffset.ofHours(1));
        check(Duration.between(
                first0230.toInstant(),
                second0230.toInstant()
            ).equals(Duration.ofHours(1)),
            "Same 02:30 wall time must be one hour apart");

        // Local wall clock chênh 2 giờ, thực tế chỉ chênh 1 giờ.
        ZonedDateTime beforeGap = localToZonedStrict(
            LocalDateTime.of(2026, 3, 29, 1, 30),
            berlin, null);
        ZonedDateTime afterGap = localToZonedStrict(
            LocalDateTime.of(2026, 3, 29, 3, 30),
            berlin, null);
        check(Duration.between(
                beforeGap.toInstant(), afterGap.toInstant()
            ).equals(Duration.ofHours(1)),
            "Elapsed time across DST gap must be 1 hour");

        List<Sale> sales = List.of(
            new Sale("s1",
                Instant.parse("2026-03-28T23:30:00Z"),
                new BigDecimal("10.00")),
            new Sale("s2",
                Instant.parse("2026-03-29T21:30:00Z"),
                new BigDecimal("20.00")),
            new Sale("s3",
                Instant.parse("2026-03-29T22:00:00Z"),
                new BigDecimal("30.00"))
        );

        check(springDay.contains(sales.get(0).eventTime()),
            "First sale must belong to Berlin March 29");
        check(springDay.contains(sales.get(1).eventTime()),
            "Second sale must belong to Berlin March 29");
        check(!springDay.contains(sales.get(2).eventTime()),
            "Sale at endExclusive must belong to next day");

        Map<LocalDate, BigDecimal> totals =
            totalsByLocalDay(sales, berlin);
        check(totals.get(spring)
                .compareTo(new BigDecimal("30.00")) == 0,
            "Wrong Berlin March 29 total");
        check(totals.get(spring.plusDays(1))
                .compareTo(new BigDecimal("30.00")) == 0,
            "Wrong Berlin March 30 total");

        System.out.println(
            "Spring elapsed hours: " + springDay.elapsed().toHours());
        System.out.println(
            "Autumn elapsed hours: " + autumnDay.elapsed().toHours());
        System.out.println(
            "March 29 total: " + totals.get(spring));
        System.out.println(
            "March 30 total: " + totals.get(spring.plusDays(1)));
    }
}
```

Kết quả dự kiến:

```text
Spring elapsed hours: 23
Autumn elapsed hours: 25
March 29 total: 30.00
March 30 total: 30.00
```

### Giải thích từng phần

1. `dayRange` tạo đầu và cuối bằng **hai ngày lịch riêng biệt**, rồi mới đổi sang `Instant`. Phép tính độ dài bằng `Duration` cho 23 giờ vào ngày bắt đầu DST và 25 giờ vào ngày kết thúc DST.
2. `springStart.plusDays(1)` di chuyển sang cùng giờ địa phương của ngày kế tiếp; `springStart.plusHours(24)` di chuyển theo số giờ thực tế. Kết quả khác nhau ở ngày thay offset.
3. `localToZonedStrict` hỏi `ZoneRules` về các offset hợp lệ. Nếu gap thì từ chối; nếu overlap thì yêu cầu người gọi cung cấp offset thuộc tập hợp hợp lệ. Như vậy code không âm thầm biến dữ liệu mơ hồ thành một mốc tuyệt đối.
4. `totalsByLocalDay` chuyển `Instant` của mỗi sale sang `LocalDate` tại Berlin. Điều đó làm dữ liệu nhóm theo **ngày tại địa phương có ý nghĩa với báo cáo**, không theo ngày UTC.
5. `Map.copyOf` công bố kết quả không sửa được; `BigDecimal` giữ độ chính xác thập phân của tiền. Không suy ra thứ tự ngày trong map từ thứ tự các dòng đầu vào: khi cần hiển thị có thứ tự, sort danh sách các `Map.Entry` theo `LocalDate`.
6. Các kiểm tra dùng `check` thay vì từ khóa `assert`, vì Java `assert` có thể bị vô hiệu nếu không bật `-ea`. Chúng xác minh cả ranh giới đúng nửa đêm và độ dài 23/25 giờ.

**Phạm vi giả định:** phiên bản quy tắc múi giờ được JVM sử dụng phải phản ánh lịch chuyển giờ ở Berlin năm 2026. Trong hệ thống vận hành, cập nhật timezone database (tzdb) có thể thay đổi cách diễn giải lịch sử hoặc tương lai do thay đổi luật; hãy lưu/tái tạo phiên bản quy tắc khi yêu cầu audit chặt chẽ.

## 8. Cộng ngày lịch khác với cộng 24 giờ

Hai yêu cầu tưởng giống nhau:

- “Báo cáo **ngày mai lúc 00:00 theo Berlin**”: tính bằng ngày địa phương rồi `atStartOfDay(zone)`.
- “Gửi cảnh báo **sau 24 giờ kể từ thời điểm hiện tại**”: tính bằng `Instant.plus(Duration.ofHours(24))`.

Với ngày đổi giờ mùa xuân ở Berlin:

```java
ZoneId berlin = ZoneId.of("Europe/Berlin");
ZonedDateTime start =
    LocalDate.of(2026, 3, 29).atStartOfDay(berlin);

ZonedDateTime nextCalendarDay = start.plusDays(1);
ZonedDateTime after24Hours = start.plusHours(24);

// nextCalendarDay: 2026-03-30T00:00+02:00[Europe/Berlin]
// after24Hours:    2026-03-30T01:00+02:00[Europe/Berlin]
```

Đừng thay `plusDays` bằng `plusHours(24)` chỉ vì nghĩ ngày luôn 24 giờ; cũng đừng dùng `plusDays` nếu yêu cầu là TTL 86.400 giây thực tế.

Một sự khác biệt tương tự xuất hiện với **tháng** và **năm**: kỳ “một tháng từ ngày 31/01” không phải số giây cố định. Đối với lịch kinh doanh, còn có ngày nghỉ, ngày làm việc và giờ mở cửa. Các khái niệm ấy phải được mô hình hóa bằng **lịch nghiệp vụ** được version hóa, không dùng một `Duration` thuần túy.

## 9. Phân nhóm theo ngày so với cửa sổ 24 giờ cố định

Một pipeline có hai loại cửa sổ thường bị nhầm:

| Loại cửa sổ | Ranh giới | Mục đích | Lưu ý |
| --- | --- | --- | --- |
| Ngày lịch địa phương | Từ đầu ngày ở một `ZoneId` tới đầu ngày kế tiếp | Doanh thu ngày của chi nhánh, số đơn theo ngày địa phương | Có thể dài 23, 24 hoặc 25 giờ thực tế, thậm chí đặc biệt hơn trong lịch sử |
| Ngày UTC | `[00:00Z, 00:00Z hôm sau)` | Báo cáo chuẩn UTC, logs hệ thống | Không nhất thiết trùng ngày chi nhánh |
| Cửa sổ trôi 24 giờ | `[t, t + Duration.ofHours(24))` | SLA, last 24 hours, rolling metric | Không cố định vào nửa đêm địa phương |
| Tumbling window 5 phút theo event time | Các khoảng thời gian tuyệt đối liên tiếp 300 giây | Thống kê realtime mỗi 5 phút | Cần biết timezone/offset khi hiển thị nhãn địa phương |
| Cửa sổ theo “giờ đồng hồ địa phương” | Mỗi nhãn giờ địa phương theo vùng | Báo cáo bán hàng theo giờ mở cửa | Giờ địa phương bị lặp hoặc bỏ qua khi DST đổi |

### Cửa sổ 5 phút theo trục thời gian tuyệt đối

Nếu mục tiêu là mỗi cửa sổ dài **chính xác 300 giây**, thường dùng timestamp trên trục thời gian:

```java
import java.time.Instant;

static Instant startOfFiveMinuteWindow(Instant t) {
    long seconds = t.getEpochSecond();
    long startSeconds = Math.floorDiv(seconds, 300L) * 300L;
    return Instant.ofEpochSecond(startSeconds);
}
```

`Math.floorDiv` giúp tính đúng cả timestamp trước epoch, nơi phép chia nguyên thông thường làm tròn về 0 có thể cho cửa sổ sai. `Instant` còn giữ độ chính xác nano giây; hai event đúng ranh giới 5 phút sẽ thuộc hai cửa sổ liền nhau theo hợp đồng nửa kín.

Nếu báo cáo cần cửa sổ **mỗi 5 phút theo giờ địa phương**, vẫn phải định nghĩa rõ cách xử lý giờ bị bỏ hoặc lặp trong DST. Không thể chỉ nhóm theo chuỗi `"2026-10-25 02:30"`, vì vào ngày overlap có thể có **hai cửa sổ khác nhau cùng hiển thị nhãn 02:30**. Nhãn có thể bao gồm offset (`02:30+02` và `02:30+01`) hoặc khóa bằng `Instant` của đầu cửa sổ.

### Nhóm “ngày địa phương” phụ thuộc vùng

Sự kiện `2026-03-29T22:30:00Z` thuộc **ngày 30/03 tại Berlin**, nhưng vẫn là **ngày 29/03 UTC**. Nếu hệ thống có nhiều chi nhánh, mỗi giao dịch cần ghép với vùng của đúng chi nhánh **tại thời điểm sự kiện** trước khi nhóm ngày. Một báo cáo tổng toàn cầu có thể dùng UTC, còn báo cáo theo chi nhánh dùng ngày địa phương. Cả hai đều hợp lệ nếu hợp đồng được ghi rõ.

## 10. Ranh giới ngày trong dữ liệu lưu trữ và truy vấn

### 10.1. Truy vấn SQL/DB theo thời điểm tuyệt đối

Một mẫu truy vấn đúng với sự kiện được lưu dưới dạng timestamp tuyệt đối:

```sql
-- start_utc, end_utc được tính từ ngày địa phương
-- theo ZoneId và quy tắc tzdb đã định.
SELECT COUNT(*), SUM(amount)
FROM sales
WHERE occurred_at >= :start_utc
  AND occurred_at <  :end_utc;
```

Tránh kiểu `WHERE DATE(occurred_at) = '2026-03-29'` khi chưa xác định cách DB diễn giải timezone; đồng thời việc bọc cột trong hàm có thể khiến chỉ mục khó được dùng hiệu quả. Việc tính đầu/cuối thành `Instant` bên ngoài truy vấn thường dễ kiểm soát ranh giới hơn.

**Không quy đổi ngày địa phương sang UTC bằng offset hôm nay.** Offset của ngày yêu cầu có thể khác offset hiện tại hoặc thay đổi giữa hai đầu của cùng ngày.

### 10.2. Lưu cả timestamp và vùng có ngữ nghĩa

Một hợp đồng dữ liệu điển hình:

| Trường | Ví dụ | Vai trò |
| --- | --- | --- |
| `eventId` | `evt-0001` | Dedup, replay, audit |
| `occurredAt` (Instant) | `2026-03-29T21:30:00Z` | Thời điểm tuyệt đối |
| `businessZoneId` | `Europe/Berlin` | Xác định ngày/giờ theo chi nhánh |
| `businessLocalDate` (dẫn xuất) | `2026-03-29` | Partition/báo cáo, chỉ có nghĩa khi ghi kèm zone/rule version |
| `receivedAt` (Instant) | Thời điểm nhận | Đo trễ; không thay event time |
| `timeRuleVersion` | Phiên bản tzdb hoặc cấu hình lịch | Tái lập số liệu khi quy tắc vùng đổi |
| `qualityStatus` | `VALID` / `AMBIGUOUS` / `INVALID` | Kiểm soát dữ liệu giờ địa phương chưa xác thực |

Nếu hệ thống chỉ lưu `LocalDateTime` mà không có zone/offset, việc convert sau này sang `Instant` có thể **không xác định được**. Không suy đoán vùng giờ dựa trên vị trí hiện tại của máy chủ; cần lấy từ nguồn hoặc hợp đồng đã xác nhận.

## 11. Chênh lệch thời gian trong xử lý batch và streaming

### Batch: một tập dữ liệu, nhiều cách đọc “ngày”

Trong batch, thường cần tổng hợp theo ngày. Trình tự nên là:

```text
read → validate timestamp & timezone
  → parse thành Instant (hoặc ResolveResult rõ lỗi)
  → gắn ZoneId nghiệp vụ
  → xác định LocalDate / [dayStart, dayEnd)
  → filter, deduplicate, join tham chiếu đúng event time
  → group theo local day, aggregate
  → ghi report với zoneId, version, coverage
```

Một batch có thể chạy sau khi ngày kết thúc, nhưng **ngày nhóm phải dựa trên thời điểm được yêu cầu**, không dựa trên giờ chạy job. Nếu dữ liệu nguồn được chỉnh sửa sau đó, cần xác định đó là replay theo phiên bản cũ hay backfill theo dữ liệu mới.

Đối soát: mỗi sự kiện hợp lệ thuộc **đúng một ngày địa phương** theo một `ZoneId` cố định. Trong những điều kiện này:

\[
N_{\mathrm{valid}}=\sum_{d}N_{\mathrm{localDate}=d}.
\]

Nếu có các sự kiện lỗi timezone, sự kiện bị loại, hoặc join một-nhiều làm tăng số dòng, phải điều chỉnh công thức tại đúng ranh giới.

### Streaming: event time và processing time

Trong luồng sự kiện, cần phân biệt:

- **Event time:** mốc nguồn mô tả lúc sự kiện xảy ra. Nên xác thực offset/zone để tạo `Instant`.
- **Processing time:** mốc operator xử lý, có thể trễ do mạng, retry hoặc backpressure.
- **Ingestion time:** khi hệ thống nhận event, có ích để đo độ trễ nhưng thường không thay thế event time của giao dịch.

Giả sử một giao dịch có event time `2026-03-29T21:50:00Z`, thuộc ngày **29/03 Berlin**, nhưng mạng trì hoãn đến sau nửa đêm địa phương ngày 30/03. Nếu nhóm bằng processing time, giao dịch sẽ rơi vào **ngày 30/03**. Nếu hợp đồng báo cáo là ngày phát sinh, phải nhóm bằng event time.

#### Watermark và sự kiện đến muộn

Watermark là mốc điều phối/ước lượng tiến độ event time, không đảm bảo tuyệt đối rằng không còn sự kiện cũ. Khi cửa sổ ngày địa phương đã được công bố, một event hợp lệ đến muộn có thể cần:

1. **Drop/quarantine** nếu quá giới hạn lateness, có metric rõ ràng.
2. **Upsert** kết quả ngày với version mới khi sink hỗ trợ.
3. **Retraction/delta** để consumer trừ số liệu cũ và cộng lại chính xác.

Ranh giới cửa sổ ngày phải được tính theo `ZoneId` và hai `Instant` đầu/cuối, **không cố định 86.400 giây**. Đừng dùng watermark timestamp UTC rồi suy đoán rằng một ngày địa phương kết thúc vào 00:00Z.

#### State TTL và backpressure

Trạng thái theo ngày và key có thể phải tồn tại tới hết hạn cập nhật muộn. TTL tính theo thời gian thực hoặc processing time không tự tương đương “một ngày lịch địa phương”. Trong ngày 25 giờ, nếu dùng TTL đúng 24 giờ kể từ đầu ngày, state có thể hết hạn **trước khi ngày địa phương kết thúc**.

Backpressure khiến processing time chậm hơn event time; nếu logic phân ngày phụ thuộc đồng hồ xử lý, cùng sự kiện có thể đi vào ngày khác khi retry. Ưu tiên mốc event đã được xác nhận, ranh giới ngày theo vùng và phiên bản quy tắc ổn định.

## 12. Xử lý phân tán và join theo thời gian hiệu lực

Khi nhiều worker hoặc partition cùng xử lý, hai lỗi thường gặp:

1. **Không dùng cùng quy tắc timezone:** worker A dùng `Europe/Berlin`, worker B dùng offset `+01:00` cố định. Giao dịch mùa hè có thể bị xếp sai ngày ở worker B.
2. **Khác phiên bản tzdb:** nếu quy định đổi lịch chuyển giờ và các node chưa cập nhật đồng bộ, cùng `Instant` có thể được diễn giải thành ngày/giờ địa phương khác nhau trong các trường hợp biên.

Cần đưa `ZoneId` và logic xác định ngày nhóm thành một hợp đồng thống nhất, phân phối rule/configuration có version, và lưu version khi yêu cầu replay chính xác. Không nhất thiết truyền `ZonedDateTime` giữa mọi node; lưu `Instant` (hoặc timestamp UTC rõ loại) và `ZoneId` thường dễ kiểm soát hơn.

### Join với bảng tham chiếu thay đổi theo thời gian

Một sự kiện `orderId` có `eventTime` 01:55 và bảng tỷ giá/thuế suất/bảng phân loại có hiệu lực từ 02:00. Join theo `processingTime` lúc 02:10 có thể lấy **bản mới** dù sự kiện thuộc **bản cũ**. Với yêu cầu lịch sử, dùng *as-of join* theo `Instant` của sự kiện và khoảng hiệu lực nửa kín `[validFrom, validTo)`.

Nếu bảng tham chiếu lưu hiệu lực bằng **giờ địa phương**, phải chuyển các mốc hiệu lực sang `Instant` bằng zone/offset chính xác, kiểm tra gap/overlap trước khi xây index. Khoảng hiệu lực không được chồng lấp cùng key trừ khi chính sách đã định rõ.

### Tính kết hợp khi aggregate

Tổng doanh thu bằng `BigDecimal::add` thường có thể gộp giữa partition khi cùng đơn vị và chính sách scale. Nhưng việc “đếm số ngày” dựa trên cách diễn giải timezone phải được thống nhất **trước khi** aggregate. Tránh việc mỗi node tự nhóm theo timezone mặc định của hệ điều hành.

Trong hệ thống đa khu vực, nhóm theo khóa tổng hợp như `(businessId, ZoneId, LocalDate)` hoặc `(businessId, LocalDate)` khi ZoneId đã được quyết định cố định theo businessId và thời gian hiệu lực. Nếu vùng của chi nhánh thay đổi do sửa metadata, việc chạy lại có thể chuyển sự kiện sang ngày khác; cần quy tắc snapshot/backfill rõ ràng.

## 13. Quy tắc lỗi, dữ liệu thiếu và sự mơ hồ

Không phải thời điểm nào người dùng nhập cũng có thể chuyển ngay thành mốc tuyệt đối:

| Input | Vấn đề | Quyết định phù hợp |
| --- | --- | --- |
| `2026-03-29T01:30:00Z` | Có offset UTC rõ | Parse thành `Instant` |
| `2026-03-29 08:30`, không có vùng | Thiếu metadata offset/zone | Yêu cầu bổ sung hoặc quarantine; không dùng default zone của server |
| `2026-03-29 02:30 Europe/Berlin` | Giờ không tồn tại | Reject hoặc áp chính sách lịch hẹn rõ ràng |
| `2026-10-25 02:30 Europe/Berlin` | Hai offset hợp lệ | Yêu cầu offset/source sequence hoặc chính sách chọn rõ |
| Timestamp nguồn âm/đảo thứ tự start-end | Hai mốc không khớp kỳ vọng | Giữ dấu để kiểm tra, không tự `abs()` |
| `LocalDate` không khớp `Instant + ZoneId` | Ngày phụ trợ bị sai hoặc dùng vùng khác | Ghi nhận mismatch, tính lại theo nguồn ưu tiên đã định |
| Một cửa sổ báo cáo giao nhau DST | Ngày thực tế 23/25 giờ | Dùng ranh giới theo lịch địa phương, không fix 24 giờ |
| Thiếu sự kiện trong một giờ bị bỏ qua | Có thể là DST gap hợp lệ, không phải luôn lỗi cảm biến | So sánh kỳ vọng theo trục `Instant` và lịch vùng |

Các giá trị `LocalDateTime` sai/mơ hồ không nên được tự động đổi thành `Instant.now()`, vì điều đó tạo dữ liệu giả và khiến event bị nhóm vào ngày xử lý. Nếu dữ liệu là lịch hẹn và nghiệp vụ muốn tự điều chỉnh gap, giữ nguyên input thô, rule ID, phiên bản và kết quả sau điều chỉnh để người dùng có thể giải thích.

### Thời gian làm việc và lịch nghỉ lễ

“Khoảng thời gian hai ngày” không phải lúc nào cũng bằng “số giờ làm việc”. Một SLA chỉ đếm 09:00–17:00 từ thứ Hai đến thứ Sáu cần lịch làm việc cụ thể, vùng giờ, quy tắc ngày nghỉ và những phiên làm việc đi qua DST. Phải tính giao của `[start, end)` với các khoảng làm việc hợp lệ đã được đổi thành `Instant`, không dùng `Duration` nhân số ngày.

Với lịch quan trọng, sử dụng danh sách ca có khoảng hiệu lực và calendar version, đảm bảo không tự “làm tròn” giờ không tồn tại hoặc gán nhầm giờ trùng.

## 14. Kiểm thử các ranh giới quan trọng

Một suite kiểm thử tốt không chỉ thử ngày bình thường; phải có DST spring/fall, ranh giới chính xác, vùng cố định và trường hợp nguồn thiếu thông tin.

| Tình huống | Dữ liệu mẫu | Kết quả kỳ vọng |
| --- | --- | --- |
| Ngày bình thường tại Berlin | Ngày không có DST transition | Độ dài 24 giờ |
| Bắt đầu DST ở Berlin | 29/03/2026 | 1 ngày lịch, 23 giờ thực |
| Kết thúc DST ở Berlin | 25/10/2026 | 1 ngày lịch, 25 giờ thực |
| Gap | 29/03/2026 02:30 Berlin | Không có offset hợp lệ |
| Overlap | 25/10/2026 02:30 Berlin | Hai offset hợp lệ `+02` và `+01` |
| Hai lần 02:30 | Overlap, hai offset khác nhau | Hai `Instant` cách 1 giờ |
| Qua nửa đêm | 23:30 → 00:15 hôm sau | 45 phút nếu hai mốc đầy đủ |
| Phép cộng ngày/giờ | Đầu 29/03 Berlin +1 ngày vs +24 giờ | 00:00 vs 01:00 hôm sau |
| End exclusive | Event đúng start ngày tiếp theo | Không thuộc ngày trước |
| Nanosecond cuối ngày | Ngay trước endExclusive | Thuộc ngày trước |
| Event time khác processing time | Event đến sau nửa đêm | Nhóm theo ngày event time |
| Zone cố định `Asia/Ho_Chi_Minh` | Một ngày hiện không đổi offset | Ngày thông thường 24 giờ, không suy rằng mọi zone đều giống vậy |
| Thay rule version | Replay theo tzdb khác | Có version, kiểm soát chênh lệch |
| Sai dữ liệu | Timestamp thiếu offset hoặc local time mơ hồ | Dừng/quarantine hoặc resolution policy tường minh |

### Bất biến giúp phát hiện lỗi trong pipeline

1. **Phân hoạch ngày:** với một zone cố định, mỗi `Instant` thuộc đúng một ngày địa phương; nếu nhóm theo `toLocalDate()`, không có bản ghi hợp lệ bị gán hai ngày.
2. **Không chồng lấp khoảng nửa kín:** một event đúng `endExclusive(d)` thuộc ngày `d+1` (trừ các lịch đặc biệt cần quy tắc rõ), không thuộc `d`.
3. **Tính liên tục của ranh giới:** `endExclusive(d) == startInclusive(d+1)` theo cùng `ZoneId`.
4. **Thời lượng tuyệt đối:** `Duration.between(startInstant, endInstant)` có dấu và không phụ thuộc định dạng hiển thị.
5. **Khả năng replay:** cùng input `Instant`, zone, rule version và calendar version tạo kết quả nhóm ngày giống nhau.
6. **Không dùng phép lọc trên chuỗi local time để thay thế so sánh tuyệt đối** khi có overlap, vì cùng nhãn giờ có thể xuất hiện hai lần.

### Property-based testing

Với hàng nghìn `Instant` sinh ngẫu nhiên trong các vùng có/không có DST:

- Đổi `Instant → ZonedDateTime(zone) → Instant` phải trả lại đúng `Instant` ban đầu.
- `dayRange(date, zone).contains(instant)` tương đương `instant.atZone(zone).toLocalDate().equals(date)` với những ngày được mô hình hóa theo quy tắc vùng hợp lệ.
- Các cửa sổ ngày liên tiếp không chồng lấp tại ranh giới.
- Không có giả định mọi `Duration.between(startOfDay, nextStartOfDay)` bằng 24 giờ.
- Kết quả tổng nhóm theo ngày và tổng theo tất cả sale phải bằng nhau khi không có filter/duplicate, cùng loại tiền và cộng chính xác.

Không cần chạy một loạt kiểm thử học thuật ngay trong bước soạn tài liệu; những điều kiện này là cơ sở để thiết kế test tự động khi triển khai pipeline thật.

## 15. Sai lầm thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Coi một ngày luôn bằng `Duration.ofHours(24)` | Sai cửa sổ ngày khi DST | Dùng `LocalDate.plusDays(1).atStartOfDay(zone)` |
| Trừ hai `LocalTime` không có ngày | Kết quả âm hoặc sai ca qua đêm | Dùng hai mốc có ngày/vùng hoặc `Instant` |
| Gọi `atZone` trên giờ bị gap mà không kiểm tra | Tự dịch thời gian không có thật | Kiểm tra `ZoneRules.getValidOffsets`, policy rõ |
| Coi `LocalDateTime` đủ để xác định thời điểm ở overlap | Nhầm hai event cùng giờ hiển thị | Lưu offset hoặc `Instant` và nguồn |
| Dùng offset `+01` cả năm cho Berlin | Gán sai ngày/giờ mùa hè | Dùng `ZoneId("Europe/Berlin")` |
| Group theo ngày UTC thay cho ngày chi nhánh | Sai báo cáo địa phương | `eventTime.atZone(businessZone).toLocalDate()` |
| Cộng 24 giờ để tìm đầu ngày tiếp theo | Sai qua DST | Xác định từ ngày lịch kế tiếp tại zone |
| Dùng điểm cuối bao gồm | Double count sự kiện đúng nửa đêm | Khoảng `[start, end)` |
| Cắt ngày bằng “23:59:59” | Mất event có nano giây cuối ngày | Dùng `startInclusive/endExclusive` |
| Gán giờ xử lý khi event time thiếu | Sai nhóm, replay thay đổi | Giữ lỗi/quality status, không impute ngầm |
| Dùng timezone mặc định của JVM | Kết quả phụ thuộc máy chạy | Truyền `ZoneId` tường minh |
| Dùng TTL 24 giờ cho một ngày lịch 25 giờ | State hết hạn sớm | Định nghĩa TTL/retention theo end window thực và lateness |
| Lấy tỷ giá/current reference theo processing time | Sai join lịch sử | As-of join theo event time với source/version rõ |
| Bỏ qua tzdb version khi audit dài hạn | Replay khác số liệu khi quy tắc thay đổi | Lưu và đồng bộ rule version |

## 16. Bài tập vận dụng

Một nền tảng thương mại điện tử có chi nhánh tại `Europe/Berlin` và `Asia/Ho_Chi_Minh`. Mỗi sự kiện có `eventId`, `branchId`, `amount`, `eventTime` dưới dạng UTC và `ingestedAt`. Doanh nghiệp cần:

- Báo cáo doanh thu **theo ngày địa phương của từng chi nhánh**.
- Cửa sổ xử lý realtime mỗi 5 phút theo thời gian sự kiện.
- Một SLA giao hàng “hoàn tất trong 24 giờ thực tế”.
- Một lịch hẹn “đầu ngày địa phương tiếp theo”.
- Cho phép cập nhật số liệu khi event đến muộn trong giới hạn chính sách.
- Tái lập báo cáo batch dù dữ liệu được replay sau khi cấu hình vùng/lịch thay đổi.

Hãy thực hiện:

1. Thiết kế `record` dữ liệu gốc và DTO đã chuẩn hóa, ghi rõ trường nào là `Instant`, trường nào là `ZoneId` và trường nào có thể là `LocalDate` dẫn xuất.
2. Viết hàm nhận `(LocalDate, ZoneId)` và trả khoảng `[startInclusive, endExclusive)` bằng `Instant`; nêu lý do không cộng 86.400 giây.
3. Tính ngày địa phương và độ dài thực tế cho ngày 29/03/2026 và 25/10/2026 ở Berlin; so với một ngày bình thường ở TP.HCM.
4. Giải thích cách xử lý đầu vào `2026-10-25 02:30 Europe/Berlin` khi không có offset; đưa ra chính sách cho sự kiện thực đo và lịch hẹn.
5. Viết pipeline Stream API nhóm doanh thu theo `(branchId, localDate)`, bảo đảm mỗi sale chỉ đóng góp một lần sau dedup.
6. Tính cửa sổ 5 phút từ `Instant` và chứng minh hai event đúng ranh giới không bị đếm đôi.
7. Đề xuất cách phát `upsert/retraction` cho sự kiện đến muộn sau khi đã công bố một ngày/cửa sổ.
8. Liệt kê tối thiểu tám test cho DST gap/overlap, đầu/cuối ngày, thời gian qua đêm, nanosecond, timezone khác nhau, replay và lỗi timestamp thiếu offset.

**Tiêu chí hoàn thành:** với bất kỳ kết quả tổng hợp nào, người kiểm tra xác định được ngày ở **vùng giờ nào**, khoảng `Instant` nào đã dùng, tại sao ngày đó có thể dài 23/25 giờ, và sự kiện đến muộn được xử lý ra sao.

## Ghi nhớ

**Ngày lịch, số giờ trôi qua và giờ hiển thị địa phương là ba khái niệm khác nhau.** Trong Java, dùng `Instant` và `Duration` cho thời gian thực tế; dùng `LocalDate`/`Period` cho thời gian theo lịch; dùng `ZoneId` và `ZonedDateTime` để hiểu lịch địa phương, kể cả DST gap/overlap. Muốn tính đúng một ngày nghiệp vụ, tạo hai ranh giới từ **đầu ngày địa phương liên tiếp**, chuyển chúng sang `Instant` và dùng khoảng `[start, end)`.

Trong DATA_PROCESSING, quyết định này ảnh hưởng trực tiếp đến lọc, nhóm, join theo thời gian hiệu lực, tổng hợp, watermark, TTL, backpressure và replay. Khi các phép tính phụ thuộc vào vùng giờ, hãy làm rõ **event time, ZoneId, rule version, ranh giới và chính sách lỗi** để kết quả có thể giải thích, kiểm chứng và tái lập.


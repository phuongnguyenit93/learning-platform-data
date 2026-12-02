# Cửa sổ trượt có chồng lấn (sliding window)

Một hệ thống thanh toán cần hiển thị **doanh thu của 10 phút gần nhất, cập nhật mỗi 5 phút**. Sự kiện lúc 10:07 phải đóng góp vào báo cáo `[10:00,10:10)` và cả `[10:05,10:15)`. Đây không phải hai giao dịch: **một giao dịch hợp lệ được đưa vào hai cửa sổ theo đúng hợp đồng thống kê**.

Đó là bản chất của **cửa sổ trượt có chồng lấn** (*overlapping sliding window*): cửa sổ dài hơn bước trượt, nên nhiều cửa sổ chứa cùng một thời điểm. Điều này giúp quan sát xu hướng theo khoảng thời gian gần nhất nhưng dễ dẫn đến nhầm lẫn về **số bản ghi, tổng tiền, độ trễ, trạng thái cần giữ và phép đối soát**.

Bài thuộc chương **Thời gian và cửa sổ** của module **DATA_PROCESSING**. Nội dung áp dụng cho pipeline **chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp** với Java Collections và Stream API; đồng thời trình bày các ràng buộc của **batch, streaming và xử lý phân tán**, gồm event time, watermark, dữ liệu đến muộn, backpressure, lỗi, checkpoint và tính đúng sau phát lại.

## 1. Định nghĩa: độ rộng cửa sổ và bước trượt

Một sliding window theo thời gian thường được định nghĩa bởi:

- **Window size `W`:** độ dài một cửa sổ, ví dụ **10 phút**.
- **Slide `S`:** khoảng thời gian giữa hai điểm bắt đầu cửa sổ liên tiếp, ví dụ **5 phút**.
- **Alignment/anchor:** mốc căn chỉnh cửa sổ, ví dụ các phút chia hết cho 5 trên trục thời gian UTC.
- **Time domain:** dùng **event time**, ingestion time hay processing time.
- **Boundary convention:** cách quyết định một sự kiện nằm đúng trên ranh giới có được tính hay không.
- **Key dimensions:** ví dụ `(tenantId, windowStart)` hoặc `(tenantId, segment, windowStart)`.

Trong bài dùng khoảng **nửa mở** `[start, end)`: nhận sự kiện có thời điểm `t` nếu `start <= t < end`. Cửa sổ **bao gồm** biên trái và **loại trừ** biên phải; điều này loại bỏ sự mơ hồ ở mốc giờ đúng biên.

Với `W=10 phút` và `S=5 phút`, một số cửa sổ liên tiếp theo giờ Việt Nam:

| Mã cửa sổ | Bắt đầu | Kết thúc (không gồm) | Độ rộng |
| --- | --- | --- | --- |
| A | 09:55 | 10:05 | 10 phút |
| B | 10:00 | 10:10 | 10 phút |
| C | 10:05 | 10:15 | 10 phút |
| D | 10:10 | 10:20 | 10 phút |

```text
Trục thời gian:   09:55    10:00    10:05    10:10    10:15    10:20
                  |--------|--------|--------|--------|--------|
Window A:         [-----------------)
Window B:                  [-----------------)
Window C:                           [-----------------)
Window D:                                    [-----------------)
                                    ^
                         E ở 10:07 nằm trong B và C
```

**Hai cửa sổ liền kề chồng nhau 5 phút.** Điều đó khác **tumbling window** (cửa sổ không chồng nhau) khi `W=S`:

| Điều kiện | Hành vi điển hình |
| --- | --- |
| `W > S` | Các cửa sổ chồng lấn; một sự kiện có thể thuộc nhiều cửa sổ |
| `W = S` | Các cửa sổ nối tiếp không chồng lấn (*tumbling*) |
| `W < S` | Có khoảng thời gian không thuộc cửa sổ nào nếu định nghĩa các start theo bước S |

Một hệ thống có thể dùng **sliding window theo số bản ghi** thay vì theo thời gian, ví dụ “100 bản ghi gần nhất, cập nhật sau mỗi 20 bản ghi”; đó là một hợp đồng khác. Trong bài này, **sliding window là theo thời gian sự kiện**.

### 1.1. Chồng lấn không đồng nghĩa dữ liệu bị gửi trùng

Sự kiện logic `(T1, E4)` lúc 10:07:

```text
E4 -> window B: đóng góp 1 giao dịch, 50 VND
E4 -> window C: đóng góp 1 giao dịch, 50 VND
```

Đây là **hai đóng góp hợp lệ** vào **hai chỉ số cửa sổ**. Ngược lại, một lần phát lại **cùng `eventId=E4`** không được làm số liệu của B và C cùng tăng thêm lần thứ hai.

Do đó, phải phân biệt:

1. **Logical event:** một sự kiện nghiệp vụ duy nhất, có khóa định danh ổn định.
2. **Delivery:** một lần sự kiện được chuyển đến worker, có thể bị retry.
3. **Window membership:** các cửa sổ chứa event time của cùng một logical event.
4. **Contribution:** một lần cộng vào một cặp `(windowKey, logicalEvent)` theo hợp đồng.

Nếu tập sự kiện là `E` và tập cửa sổ chứa sự kiện `e` là `M(e)` thì tổng số đóng góp cửa sổ là **`sum(|M(e)|)`**, không nhất thiết bằng số sự kiện duy nhất.

## 2. Cách xác định một sự kiện thuộc những cửa sổ nào

Để rõ ràng, ta dùng độ rộng `W`, bước `S` và các điểm bắt đầu nằm trên lưới:

```text
windowStart(k) = anchor + k * S
window(k)      = [windowStart(k), windowStart(k) + W)

event t thuộc window(k)
     khi windowStart(k) <= t < windowStart(k) + W
```

Với anchor tại một mốc UTC chia hết cho 5 phút, `W=10 phút`, `S=5 phút`, một sự kiện:

| Event time (giờ Việt Nam) | Các cửa sổ chứa sự kiện |
| --- | --- |
| 10:02:00 | A `[09:55,10:05)` và B `[10:00,10:10)` |
| 10:04:59 | A và B |
| **10:05:00** | **B và C**, **không** thuộc A vì A kết thúc tại 10:05 |
| 10:07:00 | B và C |
| 10:09:59 | B và C |
| **10:10:00** | **C và D**, **không** thuộc B |
| 10:14:59 | C và D |

### 2.1. Công thức tìm cửa sổ từ event time

Với timestamp `t` và slide `S`, start lớn nhất không vượt `t` có thể tìm bằng **phép floor trên lưới**:

```text
latestStart = anchor + floor((t - anchor) / S) * S
```

Sau đó duyệt ngược:

```text
start = latestStart
while t < start + W:
    emit window [start, start+W)
    start = start - S
```

Đây là **thuật toán xác định membership**, không phải hàm trượt thêm một cửa sổ mỗi khi có dữ liệu. Nếu hệ thống chỉ cần cửa sổ cập nhật tại các mốc 5 phút, việc tạo các cửa sổ từ các điểm bắt đầu trên lưới là nhất quán dù sự kiện đến không theo thứ tự thời gian.

**Không dùng `round-to-nearest` cho start.** Với một sự kiện lúc 10:04:59, “làm tròn timestamp lên 10:05” sẽ làm mất đóng góp vào cửa sổ A nếu code chỉ xét cửa sổ từ thời gian đã round. Tạo khóa window trực tiếp từ `Instant` gốc và điều kiện nửa mở.

### 2.2. Một sự kiện có thể thuộc bao nhiêu cửa sổ?

Với `W=10 phút`, `S=5 phút` và các start liên tiếp cách đều, mỗi thời điểm thuộc **đúng 2 cửa sổ**:

```text
membershipPerEvent = W / S = 10 / 5 = 2
```

Nhưng **không được tổng quát hóa phép chia này cho mọi tỷ lệ**. Với `W=7 phút`, `S=5 phút`:

- Sự kiện lúc **10:06** thuộc `[10:00,10:07)` và `[10:05,10:12)`: **2 cửa sổ**.
- Sự kiện lúc **10:08** chỉ thuộc `[10:05,10:12)`: **1 cửa sổ**.

Với các cửa sổ thời gian định kỳ có `W>S>0`, số cửa sổ chứa một thời điểm không vượt **`ceil(W/S)`**; tại những vị trí khác nhau có thể nhỏ hơn. Nếu `W` là bội nguyên của `S`, mọi thời điểm (kể cả đúng biên theo quy tắc nửa mở) thuộc cùng một số cửa sổ bằng `W/S`.

**Hệ quả tài nguyên:** số đóng góp tính toán và số nhóm/window đang mở thường tăng khi giảm `S` hoặc tăng `W`. Cấu hình cửa sổ 60 phút trượt 1 phút có thể khiến **mỗi sự kiện góp vào tới 60 cửa sổ**. Hãy dự toán CPU, network, state và số lần cập nhật sink trước khi chọn kích thước.

## 3. Khóa nhóm phải gồm cả cửa sổ

Tổng hợp không chỉ theo `tenantId`. Trong sliding window, cùng tenant có **nhiều nhóm đang tồn tại cùng lúc**:

```text
WindowKey = (windowStart, tenantId)
Metric    = (count, sumAmountVnd)
```

Đối với doanh thu theo phân khúc:

```text
WindowKey = (windowStart, tenantId, segment)
```

Khóa `windowStart` phải được tạo theo cùng anchor, slide và múi giờ/quy ước thời gian ở mọi worker. Nếu một worker dùng lưới chia hết cho 5 phút còn worker khác trượt từ “thời điểm khởi động job”, chúng có thể tạo các nhóm **không thể merge** dù cùng thông số 10/5 phút.

Một quy ước hữu ích:

```text
windowId = (metricVersion, windowStartInstant, windowSize, slide, tenantId)
windowEndInstant = windowStartInstant + windowSize
```

Có thể lưu `windowEnd` để tiện truy vấn nhưng cần kiểm tra giá trị đó nhất quán với `start+size`. Khi đổi độ rộng hoặc bước trượt, phải **version hóa chỉ số**; không tự dùng cùng khóa output cho hai cấu hình khác nhau.

### 3.1. UTC, múi giờ và căn chỉnh cửa sổ

`Instant` mô tả một thời điểm tuyệt đối. `2026-11-29T03:07:00Z` và `2026-11-29T10:07:00+07:00` là cùng thời điểm và phải vào cùng tập cửa sổ.

Trong ví dụ, cửa sổ là **phút thực trên trục Instant**, khởi tạo từ epoch UTC. Khi hiển thị, đổi start/end sang `Asia/Ho_Chi_Minh`; vì Việt Nam có offset +07:00 ở thời điểm ví dụ, mốc 5 phút vẫn trùng các phút 00, 05, 10, ...

Nếu yêu cầu **cửa sổ ngày lịch địa phương**, không được thay thế máy móc “một ngày = 24 giờ” trong mọi múi giờ: một số khu vực có DST và ngày có thể dài 23 hoặc 25 giờ. Cần phân biệt:

- **Duration:** khoảng cách thời gian thực trên `Instant`.
- **Calendar period:** ngày/tuần/tháng theo `ZoneId` và quy tắc lịch.

Tài liệu này dùng cửa sổ `Duration` cố định 10 phút; không áp dụng trực tiếp công thức epoch-millisecond để mô phỏng mọi lịch tháng/ngày kinh doanh.

## 4. Ví dụ tính tay: tổng doanh thu với cửa sổ chồng lấn

Giả sử đã chuẩn hóa, chống trùng và lọc `PAID`. Tám giao dịch được tính:

| ID | Tenant | Event time 29/11/2026 (giờ Việt Nam) | Số tiền VND |
| --- | --- | --- | ---: |
| E1 | T1 | 10:02:00 | 100 |
| E2 | T1 | 10:04:59 | 200 |
| E3 | T1 | **10:05:00** | 300 |
| E4 | T1 | 10:07:00 | 50 |
| E5 | T1 | 10:09:59 | 100 |
| E6 | T1 | **10:10:00** | 400 |
| E7 | T2 | 10:07:30 | 80 |
| E10 | T1 | 10:14:59 | 75 |

Tổng của **8 logical events** là:

```text
T1: 100 + 200 + 300 + 50 + 100 + 400 + 75 = 1225 VND
T2: 80 VND
Tổng nguồn hợp lệ PAID = 1305 VND
```

Mỗi event thuộc **đúng 2 cửa sổ**, nên ta có **16 contributions**. Sau khi nhóm theo `(windowStart,tenantId)`:

| Window (giờ Việt Nam) | Tenant | Các event đóng góp | Count | Sum VND |
| --- | --- | --- | ---: | ---: |
| `[09:55,10:05)` | T1 | E1, E2 | 2 | 300 |
| `[10:00,10:10)` | T1 | E1, E2, E3, E4, E5 | 5 | 750 |
| `[10:00,10:10)` | T2 | E7 | 1 | 80 |
| `[10:05,10:15)` | T1 | E3, E4, E5, E6, E10 | 5 | 925 |
| `[10:05,10:15)` | T2 | E7 | 1 | 80 |
| `[10:10,10:20)` | T1 | E6, E10 | 2 | 475 |
| **Tổng các ô kết quả** | | | **16** | **2.610** |

**2.610 VND không phải doanh thu thực 2.610 VND.** Đó là **tổng của tất cả giá trị cửa sổ**, trong đó mỗi giao dịch được biểu diễn hai lần vì các cửa sổ chồng lấn. Nếu dashboard muốn “doanh thu nguồn 10:00–10:15”, phải dùng **bộ lọc khoảng thời gian gốc** hoặc một phép tổng hợp có định nghĩa riêng; không cộng đơn giản tất cả ô sliding-window.

### 4.1. Cách đối soát đúng cho ví dụ

```text
includedUnique = 8
sumIncludedAmount = 1305 VND
windowMembershipCount = 16 = 8 × 2
sum(window.count) = 16
sum(window.sum) = 2610 VND = 1305 × 2
```

Những đẳng thức nhân 2 chỉ đúng vì **`W=10`, `S=5`**, anchor đều, mọi sự kiện đều nằm trong khoảng xử lý được tạo cửa sổ và **mỗi event đúng 2 membership**. Với tỷ lệ `W/S` không nguyên, sliding windows theo phiên khác hoặc chỉ xét một tập cửa sổ đã cắt biên, phải tính **số membership thực** cho từng event.

## 5. Java 17: gán membership và tổng hợp theo sliding window

Ví dụ tự chứa dưới đây mô phỏng một **batch hữu hạn gồm 12 lần nhận**:

1. Parse timestamp có offset sang `Instant`, tiền VND nguyên không âm, status và khóa `(tenantId,eventId)`.
2. Dùng `LinkedHashMap` chống trùng: cùng ID/nội dung sau chuẩn hóa là `DUPLICATE`; cùng ID/khác nội dung là `REJECTED`.
3. Lọc `PAID`, giữ `CANCELLED` hợp lệ ở nhánh `EXCLUDED`.
4. Dùng `windowsFor` xác định **hai cửa sổ** chứa mỗi event time ở `W=10 phút`, `S=5 phút`.
5. Dùng `flatMap` nhân các **membership hợp lệ** và `Collectors.groupingBy` tính `count/sum` theo `WindowKey`.
6. Đối soát: 12 lượt nhận, 9 sự kiện hợp lệ duy nhất, 8 `PAID`, 16 contributions, 6 nhóm, tổng nguồn 1.305 VND và tổng các nhóm 2.610 VND.

Đây là ví dụ minh họa trên tập hữu hạn **vừa RAM**, **không** phải một streaming engine hay cơ chế exactly-once trên broker. Các yêu cầu về checkpoint, lateness, state backend và retry bền vững được phân tích ở phần sau.

### 5.1. Chương trình hoàn chỉnh

Lưu thành `OverlappingSlidingWindowDemo.java` khi thực hành với Java 17:

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class OverlappingSlidingWindowDemo {
    static final Duration SIZE = Duration.ofMinutes(10);
    static final Duration SLIDE = Duration.ofMinutes(5);
    static final ZoneId REPORT_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    record Raw(String sourceRef, String tenantId, String eventId,
               String status, String amountVnd, String eventTime) {}

    record EventKey(String tenantId, String eventId) {}

    record Event(EventKey key, String status,
                 BigDecimal amountVnd, Instant eventTime) {}

    record WindowKey(Instant start, String tenantId)
            implements Comparable<WindowKey> {
        @Override
        public int compareTo(WindowKey other) {
            int byStart = start.compareTo(other.start);
            return byStart != 0
                ? byStart : tenantId.compareTo(other.tenantId);
        }
    }

    record Contribution(WindowKey window, EventKey eventKey,
                        BigDecimal amountVnd) {}

    record Audit(String sourceRef, String decision, String reason) {}

    static final class DataProblem extends RuntimeException {
        DataProblem(String reason) { super(reason); }
    }

    static final class Stats {
        long count;
        BigDecimal sum = BigDecimal.ZERO;

        void add(Contribution contribution) {
            count++;
            sum = sum.add(contribution.amountVnd());
        }

        Stats merge(Stats other) {
            count += other.count;
            sum = sum.add(other.sum);
            return this;
        }
    }

    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(code);
        }
        return value.trim();
    }

    static Event normalize(Raw raw) {
        String tenant = required(raw.tenantId(), "MISSING_TENANT");
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        // Hợp đồng minh họa: VND nguyên không âm.
        String money = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);

        Instant time;
        try {
            time = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }
        return new Event(
            new EventKey(tenant, id), status, amount, time
        );
    }

    // Cửa sổ theo Instant, anchor tại epoch UTC, nửa mở [start,end).
    // Phiên bản demo dùng Duration cố định theo mili giây.
    static List<WindowKey> windowsFor(
            Instant eventTime, String tenantId) {
        long stepMs = SLIDE.toMillis();
        if (stepMs <= 0 || SIZE.toMillis() <= 0) {
            throw new IllegalStateException("INVALID_WINDOW_CONFIGURATION");
        }

        // floorDiv quan trọng cho timestamp trước Unix epoch.
        long latestStartMs =
            Math.floorDiv(eventTime.toEpochMilli(), stepMs) * stepMs;

        List<WindowKey> result = new ArrayList<>();
        for (long startMs = latestStartMs;
             ; startMs -= stepMs) {
            Instant start = Instant.ofEpochMilli(startMs);
            Instant end = start.plus(SIZE);

            if (!eventTime.isBefore(end)) {
                break; // Biên phải là exclusive.
            }
            // Vì startMs <= eventTime, biên trái là inclusive.
            result.add(new WindowKey(start, tenantId));
        }
        return result;
    }

    static BigDecimal sumAmounts(List<Event> events) {
        return events.stream()
            .map(Event::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    static BigDecimal sumGroups(Map<WindowKey, Stats> groups) {
        return groups.values().stream()
            .map(s -> s.sum)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    static long countGroups(Map<WindowKey, Stats> groups) {
        return groups.values().stream()
            .mapToLong(s -> s.count).sum();
    }

    static void expectGroup(
            Map<WindowKey, Stats> groups,
            String startUtc, String tenant,
            long expectedCount, String expectedSum) {
        WindowKey key = new WindowKey(
            Instant.parse(startUtc), tenant);
        Stats value = groups.get(key);
        if (value == null
                || value.count != expectedCount
                || value.sum.compareTo(
                    new BigDecimal(expectedSum)) != 0) {
            throw new IllegalStateException(
                "WRONG_WINDOW_GROUP: " + key);
        }
    }

    public static void main(String[] args) {
        List<Raw> received = List.of(
            new Raw("events#1", "T1", "E1", "PAID", "100",
                "2026-11-29T03:02:00Z"),
            new Raw("events#2", "T1", "E2", "PAID", "200",
                "2026-11-29T03:04:59Z"),
            new Raw("events#3", "T1", "E3", "PAID", "300",
                "2026-11-29T03:05:00Z"),
            new Raw("events#4", "T1", "E4", "PAID", "50",
                "2026-11-29T03:07:00Z"),
            new Raw("events#5", "T1", "E5", "PAID", "100",
                "2026-11-29T03:09:59Z"),
            new Raw("events#6", "T1", "E6", "PAID", "400",
                "2026-11-29T03:10:00Z"),
            new Raw("events#7", "T2", "E7", "PAID", "80",
                "2026-11-29T03:07:30Z"),
            new Raw("events#8", "T1", "E8", "CANCELLED", "900",
                "2026-11-29T03:07:30Z"),
            new Raw("events#9", "T1", "E9", "PAID", "-5",
                "2026-11-29T03:11:00Z"),
            new Raw("events#10", "T1", "E10", "PAID", "75",
                "2026-11-29T03:14:59Z"),
            // Cùng E4, cùng Instant, khác biểu diễn offset.
            new Raw("events#11", "T1", "E4", " paid ", "50",
                "2026-11-29T10:07:00+07:00"),
            // Cùng event key E1 nhưng amount mâu thuẫn.
            new Raw("events#12", "T1", "E1", "PAID", "777",
                "2026-11-29T03:02:00Z")
        );

        Map<EventKey, Event> uniqueByKey = new LinkedHashMap<>();
        List<Audit> audit = new ArrayList<>();
        for (Raw raw : received) {
            Event event;
            try {
                event = normalize(raw);
            } catch (DataProblem ex) {
                audit.add(new Audit(
                    raw.sourceRef(), "REJECTED", ex.getMessage()));
                continue;
            }

            Event previous = uniqueByKey.putIfAbsent(
                event.key(), event);
            if (previous == null) {
                audit.add(new Audit(
                    raw.sourceRef(), "ACCEPTED", "VALID_UNIQUE"));
            } else if (previous.equals(event)) {
                audit.add(new Audit(
                    raw.sourceRef(), "DUPLICATE", "SAME_EVENT"));
            } else {
                audit.add(new Audit(
                    raw.sourceRef(), "REJECTED",
                    "CONFLICTING_EVENT_ID"));
            }
        }

        List<Event> included = uniqueByKey.values().stream()
            .filter(e -> e.status().equals("PAID"))
            .toList();

        List<Contribution> memberships = included.stream()
            .flatMap(e -> windowsFor(
                e.eventTime(), e.key().tenantId()
            ).stream().map(window ->
                new Contribution(
                    window, e.key(), e.amountVnd())))
            .toList();

        Map<WindowKey, Stats> groups = memberships.stream()
            .collect(Collectors.groupingBy(
                Contribution::window,
                TreeMap::new,
                Collector.of(Stats::new, Stats::add, Stats::merge)
            ));

        long accepted = audit.stream()
            .filter(a -> a.decision().equals("ACCEPTED")).count();
        long duplicate = audit.stream()
            .filter(a -> a.decision().equals("DUPLICATE")).count();
        long rejected = audit.stream()
            .filter(a -> a.decision().equals("REJECTED")).count();
        long excluded = uniqueByKey.size() - included.size();

        BigDecimal sourceSum = sumAmounts(included);
        BigDecimal membershipSum = memberships.stream()
            .map(Contribution::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        if (received.size() != audit.size()
                || received.size() != accepted + duplicate + rejected
                || accepted != uniqueByKey.size()
                || accepted != included.size() + excluded
                || received.size() != 12 || accepted != 9
                || duplicate != 1 || rejected != 2
                || included.size() != 8 || excluded != 1
                || sourceSum.compareTo(new BigDecimal("1305")) != 0
                || memberships.size() != 16
                || groups.size() != 6
                || countGroups(groups) != memberships.size()
                || sumGroups(groups).compareTo(membershipSum) != 0
                || membershipSum.compareTo(
                    sourceSum.multiply(BigDecimal.valueOf(2))) != 0) {
            throw new IllegalStateException(
                "SLIDING_WINDOW_RECONCILIATION_FAILED");
        }

        // Golden dataset: kiểm tra chính xác từng khóa, không chỉ total.
        expectGroup(groups,
            "2026-11-29T02:55:00Z", "T1", 2, "300");
        expectGroup(groups,
            "2026-11-29T03:00:00Z", "T1", 5, "750");
        expectGroup(groups,
            "2026-11-29T03:00:00Z", "T2", 1, "80");
        expectGroup(groups,
            "2026-11-29T03:05:00Z", "T1", 5, "925");
        expectGroup(groups,
            "2026-11-29T03:05:00Z", "T2", 1, "80");
        expectGroup(groups,
            "2026-11-29T03:10:00Z", "T1", 2, "475");

        System.out.printf(
            "received=%d accepted=%d duplicate=%d rejected=%d "
            + "included=%d excluded=%d sourceSum=%s%n",
            received.size(), accepted, duplicate, rejected,
            included.size(), excluded, sourceSum.toPlainString());

        groups.forEach((key, value) -> {
            ZonedDateTime local = key.start().atZone(REPORT_ZONE);
            System.out.printf(
                "%s | %s | %s | count=%d sum=%s VND%n",
                local.toLocalDate(), local.toLocalTime(),
                key.tenantId(), value.count,
                value.sum.toPlainString());
        });

        System.out.printf(
            "memberships=%d groupedCount=%d groupedSum=%s groups=%d%n",
            memberships.size(), countGroups(groups),
            sumGroups(groups).toPlainString(), groups.size());
        System.out.println("RECONCILIATION=PASS");
    }
}
```

Biên dịch/chạy khi thực hành Java 17:

```text
javac OverlappingSlidingWindowDemo.java
java OverlappingSlidingWindowDemo
```

**Kết quả dự kiến** (cửa sổ in theo giờ Việt Nam, `TreeMap` sắp theo start rồi tenant):

```text
received=12 accepted=9 duplicate=1 rejected=2 included=8 excluded=1 sourceSum=1305
2026-11-29 | 09:55 | T1 | count=2 sum=300 VND
2026-11-29 | 10:00 | T1 | count=5 sum=750 VND
2026-11-29 | 10:00 | T2 | count=1 sum=80 VND
2026-11-29 | 10:05 | T1 | count=5 sum=925 VND
2026-11-29 | 10:05 | T2 | count=1 sum=80 VND
2026-11-29 | 10:10 | T1 | count=2 sum=475 VND
memberships=16 groupedCount=16 groupedSum=2610 groups=6
RECONCILIATION=PASS
```

**Giải thích kết quả:**

- Hai delivery của `T1/E4` có cùng khóa, cùng tiền và cùng `Instant` sau chuẩn hóa: **DUPLICATE**, không tạo thêm membership.
- `T1/E1` được gửi thêm với tiền `777` thay vì `100`: **REJECTED/CONFLICTING_EVENT_ID**, không tự thay sự kiện cũ.
- `T1/E9` có tiền âm, trái hợp đồng VND không âm: **REJECTED/INVALID_AMOUNT**.
- `T1/E8` có trạng thái `CANCELLED`: hợp lệ và thuộc `accepted`, nhưng không vào cửa sổ doanh thu.
- `E3` và `E6` ở **đúng biên 10:05, 10:10**: thuộc cửa sổ bắt đầu tại biên mới và những cửa sổ trước vẫn chưa kết thúc, nhưng không thuộc cửa sổ vừa đóng tại chính mốc đó.
- Hai bản ghi của T1 ở 10:02 và 10:04:59 vẫn có mặt trong cửa sổ bắt đầu từ **09:55**, dù bảng input chỉ cho các event từ 10:02 trở đi. Đó là đặc tính cửa sổ có bắt đầu trước event đầu tiên trong nguồn.

### 5.2. Vì sao `flatMap` và `groupingBy` phù hợp?

`windowsFor` tạo ra **nhiều khóa** cho một event; `flatMap` biến `Stream<Event>` thành `Stream<Contribution>`. Sau đó, `groupingBy` gom mọi đóng góp thuộc cùng `WindowKey`, còn `Collector.of` cập nhật `count/sum` bằng `BigDecimal`:

```java
var byWindow = included.stream()
    .flatMap(event -> windowsFor(
        event.eventTime(), event.key().tenantId()
    ).stream().map(window ->
        new Contribution(window, event.key(), event.amountVnd())))
    .collect(Collectors.groupingBy(
        Contribution::window,
        TreeMap::new,
        Collector.of(Stats::new, Stats::add, Stats::merge)
    ));
```

Bộ `Stats.merge` giúp kết hợp các phần của cùng nhóm (ví dụ sau chia batch), nhưng **không giải quyết** việc một event được phát lại hoặc một partial bị ghi hai lần. Dedup/commit phải được thực hiện ở tầng phù hợp trước khi cho đóng góp có hiệu lực.

### 5.3. Giới hạn rõ ràng của ví dụ

`windowsFor` dùng trục epoch **mili giây** và `Duration` cố định với `W=10 phút`, `S=5 phút`. Code kiểm tra membership bằng `Instant.isBefore(end)`, nhưng chỉ phù hợp trực tiếp với cấu hình thời lượng không có overflow và vùng timestamp hỗ trợ bởi `Instant.toEpochMilli()`; ứng dụng nhận nanosecond, lịch ngày/tháng hoặc mốc quá xa cần hàm xác định cửa sổ tương ứng, kiểm tra biên và bảo vệ số học.

`List` nguồn, `List<Contribution>` và `TreeMap` đều nằm trong RAM; chi phí bộ nhớ là **theo số sự kiện/membership/nhóm đang giữ**, không phải bounded streaming. Production cần xử lý tăng dần, state backend, phân vùng theo khóa, giới hạn cửa sổ hoạt động và watermark thay vì `collect` một luồng vô hạn rồi đợi kết thúc.

Code ví dụ cũng chưa triển khai **transaction, checkpoint, sink và quarantine bền vững**. `RECONCILIATION=PASS` chứng minh logic trên tập demo, **không phải** bảo đảm exactly-once qua crash/restart.

## 6. Streaming: trạng thái của nhiều cửa sổ đang mở

Trong batch, ta có thể tạo mọi `Contribution` rồi dùng `groupingBy` để ra kết quả. Trong streaming, nguồn có thể không có điểm kết thúc; vì vậy cần **stateful window aggregation**:

```mermaid
flowchart TD
    A["Nguồn log / event stream"] --> B["Validate, normalize, deduplicate"]
    B --> C["Xác định event time, thuộc tính nhóm"]
    C --> D["Tạo membership cho các sliding windows"]
    D --> E["State theo (windowStart, tenant, ...)"]
    E --> F["Timer / trigger theo watermark"]
    F --> G["Output upsert có version"]
    E <--> H["Checkpoint / durable state backend"]
    B --> I["Quarantine có sourceRef"]
    D --> J["Late-event policy / backfill"]
```

Mỗi logical event hợp lệ được áp vào những `WindowKey` chứa `eventTime`. Với mỗi khóa, worker giữ `count`, `sum` và các thống kê khác cần thiết. Khi tới mốc xuất báo cáo, engine phát **snapshot của nhóm** hoặc **changelog thay đổi** theo hợp đồng.

### 6.1. Cửa sổ cùng mở và kích thước state

Với độ rộng 10 phút, slide 5 phút, tại một thời điểm thường có **hai cửa sổ phủ lên thời điểm hiện tại**; khi tính thêm allowed lateness, các cửa sổ đã kết thúc có thể vẫn phải giữ state để nhận bản cập nhật muộn. Vì thế số **cửa sổ được lưu trong backend** có thể nhiều hơn hai.

Nếu có 100.000 khóa tenant/segment và giữ 6 phiên bản window start đồng thời, về mặt lý thuyết có thể tồn tại tới **600.000 state entry**. Thực tế phụ thuộc khóa nào có sự kiện và chính sách backend. Nếu dùng `(customerId, windowStart)`, cardinality có thể lớn hơn nhiều so với nhóm theo segment.

Hai giới hạn phải kiểm soát:

1. **Số cửa sổ/membership được sinh cho một event:** phụ thuộc `W/S`, và cấu hình bất thường có thể tạo mức fan-out rất cao.
2. **Số khóa cửa sổ tồn tại trong backend:** phụ thuộc cardinality nhóm, số cửa sổ còn mở, retention, lateness và tốc độ dọn state.

Không được chỉ tăng heap khi số khóa cứ tăng: cần **state backend có spill, TTL hợp đồng, partitioning, bounded queue** và giám sát state bytes.

### 6.2. Event time và processing time

Giả sử E4 xảy ra lúc **10:07**, nhưng nguồn hoặc worker bị tắc và chỉ xử lý lúc **10:18**. Nếu chỉ số định nghĩa theo **event time**, E4 vẫn vào B và C:

```text
E4.eventTime      = 10:07
E4.processingTime = 10:18

Membership đúng:
  B [10:00,10:10)
  C [10:05,10:15)
```

**Không** đưa E4 sang `[10:10,10:20)` hoặc `[10:15,10:25)` chỉ vì xử lý lúc 10:18. Tính theo **processing time** có thể hợp lệ cho một chỉ số vận hành khác, nhưng đó là một **định nghĩa metric khác**, không phải cách sửa độ trễ của dữ liệu event-time.

### 6.3. Trigger sớm, kết quả tạm và kết quả cuối

Một engine có thể hỗ trợ:

- **Early trigger:** phát số liệu tạm khi cửa sổ chưa được xem là đầy đủ, để dashboard cập nhật nhanh.
- **On-time trigger:** phát khi watermark vượt ngưỡng cuối cửa sổ theo ngữ nghĩa engine.
- **Late trigger:** cập nhật số liệu khi có event muộn vẫn nằm trong phạm vi cho phép.
- **Finalization/cleanup:** đánh dấu chốt/dọn state theo watermark, allowed lateness và quy tắc của hệ thống.

Đừng giả định mọi engine tự động phát cả ba loại kết quả. API, ngữ nghĩa trigger, việc có phát lại giá trị snapshot hay delta và thời điểm cleanup **phụ thuộc nền tảng**; phải cấu hình/kiểm chứng cụ thể.

## 7. Watermark và sự kiện đến muộn trong cửa sổ chồng lấn

**Watermark** là tín hiệu tiến độ của **event time** theo một giả định về thứ tự/độ trễ dữ liệu. Nó giúp hệ thống quyết định khi nào có thể xử lý timer và dọn trạng thái. Watermark **không phải cam kết tuyệt đối rằng không còn event cũ**.

Ví dụ, xét hai cửa sổ của E4 lúc 10:07:

| Cửa sổ | Kết thúc | Khi nào E4 vẫn có ý nghĩa? |
| --- | --- | --- |
| B `[10:00,10:10)` | 10:10 | E4 thuộc B dù đến lúc 10:12; xử lý được hay không phụ thuộc retention/lateness |
| C `[10:05,10:15)` | 10:15 | E4 thuộc C; có thể còn mở khi B đã chốt |

**Một event có thể được chấp nhận vào cửa sổ C nhưng đã quá hạn đối với cửa sổ B**, tùy lúc đến, watermark và cấu hình lateness từng cửa sổ. Không nên coi “late hay không” chỉ là một boolean gắn vĩnh viễn với event mà không xét **cửa sổ đích**.

### 7.1. Mốc dọn state phải có định nghĩa rõ

Giả sử allowed lateness là **5 phút**:

```text
B: [10:00, 10:10)
windowEnd = 10:10
allowedLateness = 5 phút
cleanup threshold (khái niệm) ≈ 10:15 theo event time

C: [10:05, 10:15)
windowEnd = 10:15
cleanup threshold (khái niệm) ≈ 10:20
```

Đây là mốc **giải thích chính sách**; điều kiện kích hoạt thực tế (ví dụ watermark lớn hơn hay lớn hơn hoặc bằng thời điểm, timer timestamp, cách tính allowed lateness) phụ thuộc engine. Tránh tự triển khai dựa trên đồng hồ máy: lúc processing time là 10:20 không chứng minh watermark đã qua 10:20.

Nếu E4 đến sau thời hạn của B nhưng vẫn trong thời hạn C, các lựa chọn phải được định nghĩa:

1. Bỏ đóng góp vào B theo chính sách late, **ghi audit/metric** và vẫn áp E4 cho C nếu hợp lệ.
2. Duy trì đường **late-event side output** để batch tính bù cửa sổ B đã đóng.
3. Giữ state dài hơn hoặc thay chính sách nếu nghiệp vụ yêu cầu chính xác về lâu dài.

Nếu metric là doanh thu bắt buộc đối soát đầy đủ, việc loại E4 khỏi B phải có **cơ chế sửa/bù**; không thể vừa hứa “đầy đủ mọi giao dịch” vừa im lặng bỏ những event muộn khỏi một cửa sổ.

### 7.2. Watermark nhiều partition

Trong xử lý phân tán, một partition nhanh có watermark 10:25 trong khi partition chậm mới tới 10:08. Nếu hệ thống vẫn nhận sự kiện từ partition chậm, không thể tự kết luận mọi cửa sổ kết thúc 10:10 đã hoàn tất chỉ dựa trên partition nhanh.

Engine thường có quy tắc phối hợp watermark đầu vào và có thể hỗ trợ phát hiện **partition idle**. Cách phối hợp/idle timeout phải được kiểm chứng, bởi mark nhầm partition đang chậm thành idle có thể khiến cửa sổ bị chốt trước khi dữ liệu hợp lệ đến.

## 8. Cập nhật và rút đóng góp khi có correction

Ví dụ Java ở mục 5 dùng dữ liệu **append-only theo logical event**. Trong thực tế, sự kiện có thể mang **revision**, đơn hàng được hoàn tiền hoặc timestamp bị sửa. Khi đó, lưu `sum/count` là chưa đủ nếu không biết **đóng góp cũ nào phải rút**.

Giả sử `E4` từng là giao dịch T1 lúc **10:07**, số tiền **50 VND**. Sau đó nhận một sửa đổi hợp lệ:

### 8.1. Sửa tiền nhưng không đổi thời điểm

```text
old(E4): time=10:07, amount=50, memberships={B,C}
new(E4): time=10:07, amount=70, memberships={B,C}

B.sum: -50 + 70 = +20
C.sum: -50 + 70 = +20
B.count, C.count: không đổi
```

Tổng doanh thu logical event tăng **20 VND**, nhưng **tổng của tất cả ô cửa sổ** tăng **40 VND** vì E4 nằm trong hai cửa sổ. Đây là điều đúng theo metric chồng lấn, không phải lỗi nhân bản.

### 8.2. Sửa event time, đổi tập cửa sổ

Nếu E4 đổi từ **10:07** sang **10:16**, membership đổi:

```text
old = { B [10:00,10:10), C [10:05,10:15) }
new = { D [10:10,10:20), E [10:15,10:25) }

Rút E4 khỏi B và C.
Thêm E4 vào D và E.
```

Chỉ cộng E4 vào D/E mà không rút B/C sẽ khiến doanh thu bị tính **bốn lần qua các cửa sổ**. Chỉ thay `eventTime` trong state mà không đổi khóa nhóm cũng sai.

Một thiết kế incremental cho phép sửa có dạng:

```text
entityKey = (tenantId, orderId)
oldState  = latestKnownState(entityKey)
newState  = validateRevision(change)

for (window in memberships(oldState)):
    retract old contribution from window

for (window in memberships(newState)):
    apply new contribution to window

persist latestState + updatedWindows + sourceProgress atomically
hoặc dùng giao thức idempotent/transaction tương đương
```

**Chỉ áp correction đúng một lần.** Cần phân xử revision (mới, cũ, trùng hoặc xung đột) trước khi thay state. Nếu B đã bị dọn theo lateness policy, việc rút ở B có thể cần **batch backfill** hoặc phát correction theo cơ chế khác; không thể làm như thể state vẫn đang ở RAM.

### 8.3. Thống kê nào rút được dễ?

| Phép đo | Thêm một đóng góp | Rút một đóng góp |
| --- | --- | --- |
| `count` | `+1` | `-1` nếu đã tồn tại đóng góp |
| `sum` | Cộng tiền | Trừ đúng giá trị cũ |
| `average` | Tính lại từ `(sum,count)` | Tính lại từ `(sum,count)` |
| `min/max` | So với cực trị | Nếu rút cực trị, cần multiset/state khác hoặc tính lại |
| `countDistinct` chính xác | Thêm khóa vào set | Cần đếm tần suất để biết còn bản ghi của khóa đó không |
| `median/percentile` | Thêm vào cấu trúc thống kê | Cần cấu trúc hỗ trợ deletion hoặc rebuild; xấp xỉ phải có hợp đồng |

Khi sliding window fan-out cao, một correction có thể phải sửa rất nhiều khóa cửa sổ. Cần đo `correctionWindowUpdates`, chi phí I/O và latency, không chỉ đo tốc độ xử lý sự kiện mới.

## 9. Tối ưu sliding window bằng các pane không chồng lấn

Cách trực tiếp tạo `ceil(W/S)` membership cho mỗi event có thể tốn CPU và network nếu `W/S` lớn. Một kỹ thuật tối ưu là **pane-based aggregation**: chia thời gian thành những đoạn nhỏ **không chồng lấn**, tính partial theo pane, rồi ghép các pane thành window cần công bố.

Với `W=10 phút`, `S=5 phút`:

```text
Pane P0: [09:55,10:00)
Pane P1: [10:00,10:05)
Pane P2: [10:05,10:10)
Pane P3: [10:10,10:15)
Pane P4: [10:15,10:20)

Window A [09:55,10:05) = P0 + P1
Window B [10:00,10:10) = P1 + P2
Window C [10:05,10:15) = P2 + P3
Window D [10:10,10:20) = P3 + P4
```

Một event lúc 10:07 được cộng **một lần vào pane P2**. Khi cần xuất window B hoặc C, engine merge các pane tương ứng. Với `count/sum`, phép merge rất đơn giản; với `average`, merge `(sum,count)` rồi mới chia.

**Giới hạn quan trọng:**

- Chỉ cộng các **count distinct đã tính trên pane** là sai nếu cùng khách xuất hiện ở nhiều pane; phải hợp tập khách hoặc dùng cấu trúc merge phù hợp.
- Với `min/max`, có thể merge cực trị của pane khi **chỉ thêm** dữ liệu. Khi correction xóa một bản ghi từng là min/max, pane cần state để tính lại cực trị.
- Event đến muộn thay đổi pane đã được dùng bởi **nhiều window**: phải cập nhật/tái phát các window liên quan theo output semantics.
- Chọn kích thước pane dựa trên alignment của window size và slide (với duration theo đơn vị nhất quán, `gcd(W,S)` có thể hữu ích), nhưng không tự áp quy tắc số học duration cho cửa sổ **tháng lịch/DST**.
- Pane cũng có vòng đời/retention; không phải “tính một lần rồi xóa ngay” khi còn window phía sau cần dùng nó.

Pane là **tối ưu hóa thực thi**, không thay đổi định nghĩa các cửa sổ. Kết quả sau pane merge phải đối soát với cách gán membership trực tiếp trên một bộ dữ liệu chuẩn.

## 10. Batch và streaming: cách triển khai không giống nhau

### 10.1. Batch hữu hạn

Trong batch:

1. Chốt phạm vi file/snapshot/offset, parser và rule version.
2. Chuẩn hóa, chống trùng, kiểm tra join dimension và lọc chỉ số.
3. Gán các sliding window cho từng event và aggregate theo khóa.
4. Đối soát **số membership**, **count/sum theo window**, và kết quả nghiệp vụ.
5. Ghi bảng kết quả cuối vào sink theo `(metricVersion, windowStart, groupDimensions)`.

Với đầu vào vài triệu event và `W/S` lớn, `flatMap(...).collect(groupingBy(...))` trong một JVM có thể vượt RAM. Thay bằng:

- Đọc nguồn theo chunk, aggregate partial có version rồi merge;
- External sort theo `(windowKey,eventKey)` hoặc sort/group ở storage;
- Partitioned aggregation và chỉ ghi output sau khi toàn bộ partial cần thiết đã commit;
- Pane-based aggregation hoặc engine có khả năng spill.

Nếu batch chỉ chứa event trong `[10:00,10:15)` nhưng tính cả cửa sổ bắt đầu từ 09:55, phải xác định **dữ liệu trước 10:00 có thuộc phạm vi đầu vào cần để hoàn thành window hay không**. Không được công bố window A như kết quả đầy đủ nếu batch đã cắt mất phần 09:55–10:00 của nguồn thực tế.

### 10.2. Streaming liên tục

Trong streaming:

- Duy trì keyed state/window state và metadata chống trùng đủ cho replay.
- Nhận event không theo thứ tự, tính membership theo **eventTime**, không theo thời điểm poll/ingress.
- Ghi cửa sổ có thể ở trạng thái `PRELIMINARY`, `ON_TIME`, `FINAL` hoặc `CORRECTED` theo hợp đồng.
- Dùng watermark/lateness để điều khiển trigger và retention; có cơ chế xử lý late sau cleanup.
- Upsert snapshot hoặc phát delta rõ nghĩa; downstream không được cộng mọi phiên bản snapshot như event mới.
- Phối hợp checkpoint và sink commit để xử lý lại mà không nhân đôi.

Một luồng vô hạn không thể `collect` mọi nhóm rồi mới hoàn tất như batch. Ngay cả khi window hữu hạn, số window/khóa đang giữ và dữ liệu chờ vẫn cần **giới hạn tài nguyên**.

### 10.3. Trạng thái có thể đã tồn tại từ trước batch hiện tại

Micro-batch từ 10:05 đến 10:10 có thể cập nhật các window bắt đầu 10:00 và 10:05. Nếu chỉ aggregate riêng micro-batch đó rồi ghi đè toàn bộ hai window mà không merge với trạng thái từ batch trước, ta sẽ xóa các sự kiện ở 10:00–10:05 vốn cũng thuộc window B.

**Micro-batch boundaries không phải window boundaries.** Trạng thái cần được merge theo **khóa window nghiệp vụ**, và việc phát kết quả phải biết đó là **partial, delta hay snapshot hoàn chỉnh**.

## 11. Xử lý phân tán, checkpoint và backpressure

### 11.1. Phân vùng khóa

Nếu nguồn phân tán theo `eventId`, hai sự kiện của cùng `(windowStart,tenantId)` có thể đến những worker khác nhau. Engine cần **shuffle theo WindowKey** hoặc dùng partial/pane có thể merge để tất cả đóng góp hợp lệ được kết hợp.

```mermaid
flowchart LR
    A["Partition 0: E1, E4"] --> B["Membership / pane partial"]
    C["Partition 1: E2, E7"] --> D["Membership / pane partial"]
    B --> E["Shuffle theo WindowKey"]
    D --> E
    E --> F["Merge count/sum"]
    F --> G["Upsert kết quả window + version"]
```

Nếu tenant T1 có 80% sự kiện, những cửa sổ của T1 có thể tạo **hot key** và khiến một partition nghẽn. Với `sum/count` có thể dùng **partial aggregation hoặc salting kỹ thuật** rồi merge trở lại khóa nghiệp vụ. Nếu có `countDistinct`, không được cộng các distinct count của shard một cách đơn giản.

### 11.2. Checkpoint và phát lại

Tình huống lỗi:

```text
1. E4 được cộng vào B và C.
2. Worker ghi kết quả B ra sink.
3. Worker crash trước khi ghi C và trước commit offset.
4. Nguồn phát lại E4.
```

Nếu không có cơ chế bảo toàn **cả các membership của E4** cùng tiến độ nguồn, pipeline có thể đếm E4 hai lần ở B nhưng một lần ở C hoặc ngược lại. Một khóa dedup chỉ ở RAM không giải quyết được lỗi này qua restart.

Cần kết hợp:

- **Checkpoint nhất quán** giữa nguồn/offset, trạng thái cửa sổ và dedup.
- **Sink idempotent/transactional** hoặc cơ chế ghi theo khóa output có version.
- **Quy tắc retry và correction** để một lần phát lại không tăng tổng, nhưng thay đổi hợp lệ vẫn được xử lý.
- **Snapshot/reference rebuild** phục vụ đối soát khi checkpoint hoặc output sai lệch.

Không khẳng định exactly-once chỉ vì code gọi `groupingBy` hoặc broker hỗ trợ commit offset: bảo đảm hiệu ứng cuối phụ thuộc phối hợp **source–state–sink**.

### 11.3. Backpressure và bộ nhớ

Với `W=60 phút`, `S=1 phút`, mỗi event có thể tạo **60 đóng góp**. Nếu đầu nhận có 10.000 event/giây, một phép triển khai gán membership trực tiếp có thể tạo đến **600.000 cập nhật cửa sổ/giây**, trước khi xét join, dedup, serialization và sink.

Các cơ chế cần xem xét:

| Nút nghẽn | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| Quá nhiều membership | CPU, allocations, shuffle tăng theo `W/S` | Pane aggregation, partial kết hợp |
| Nhiều khóa/window active | State bytes, checkpoint time tăng | State store có spill, retention đúng policy |
| Hot key một tenant | Một partition lag cao | Partial/salting và merge chuẩn |
| Sink chậm | Queue/backlog và in-flight tăng | Bounded queue, backpressure, batch upsert |
| Window đóng muộn vì watermark | State cũ không dọn | Kiểm tra lag, idle partition và allowed lateness |
| Late corrections dày | Nhiều retraction và output versions | Thiết kế update policy, backfill/reconcile |

**Không bỏ sự kiện tài chính chỉ để giảm tải** trừ khi hợp đồng cho phép một loại số liệu có mất mát và công bố rõ độ đầy đủ. Nếu backlog chuyển sang broker do backpressure, vẫn phải theo dõi retention và khả năng bắt kịp.

## 12. Đối soát dữ liệu khi một sự kiện được tính nhiều lần có chủ đích

Sliding window là ví dụ rõ ràng cho việc **tổng output lớn hơn tổng source** mà thuật toán vẫn đúng. Phép kiểm chứng cần hiểu **số membership**, không áp bất biến của tumbling window một cách máy móc.

### 12.1. Hai tầng bất biến

**Tầng logical events** (như ví dụ Java):

```text
received = acceptedUnique + duplicateDelivery + rejected
acceptedUnique = includedByRule + excludedByRule

12 = 9 + 1 + 2
 9 = 8 + 1
```

**Tầng window contributions**:

```text
contributionCount
    = sum(over included events e: membershipCount(e))

sum(window.count) = contributionCount
sum(window.sum)
    = sum(over included events e: e.amount × membershipCount(e))

Ví dụ 10/5:
contributionCount = 8 × 2 = 16
sum(window.sum) = 1305 × 2 = 2610 VND
```

Khi chỉ xét một phần cửa sổ được xuất, hoặc khi lateness policy bỏ một số đóng góp, số membership được tính thực tế khác với membership lý thuyết. Phải đối soát **cùng cutoff và cùng trạng thái cửa sổ**, có danh sách hoặc dấu vết các đóng góp bị loại/cách ly/bù.

### 12.2. Đối soát theo từng khóa và phiên bản

Hai tổng `2610` có thể bằng nhau ngay cả khi một cửa sổ bị cộng thừa 100 và cửa sổ khác thiếu 100. Vì vậy:

1. So **hợp các khóa window** giữa incremental result và full recompute.
2. So `count`, `sum`, trạng thái phát hành (`PRELIMINARY/FINAL`), `outputVersion` và snapshot nguồn.
3. Với correction, so **latest logical state** hoặc changelog đã chốt, không chỉ count nhận mới nhất.
4. Kiểm tra join cardinality/định danh để tránh lỗi nhân bản **ngoài** membership do chồng lấn.
5. Nếu dùng pane, so **pane partial + phép merge** với một phép gán membership trực tiếp trên golden dataset.

### 12.3. Metric vận hành hữu ích

| Metric | Câu hỏi kiểm tra |
| --- | --- |
| `accepted_unique`, `duplicate_delivery`, `rejected_by_reason` | Dữ liệu đầu vào được phân loại đầy đủ chưa? |
| `window_memberships_emitted` | Có sinh đúng số membership theo cấu hình không? |
| `active_window_keys`, `window_state_bytes` | State tăng theo cardinality/retention đến mức nào? |
| `watermark_lag`, `late_event_count` | Có nhiều sự kiện bị trễ và cửa sổ không chốt không? |
| `late_by_window_count` | Một event có bị chấp nhận ở window này nhưng quá hạn window khác không? |
| `window_upsert_count`, `retraction_count` | Đầu ra có bị sửa nhiều lần không? |
| `checkpoint_duration`, `checkpoint_failures` | State và tiến độ nguồn có thể phục hồi nhất quán không? |
| `hot_window_key_share` | Có một tenant/window gây nghẽn không? |
| `reconciliation_mismatch_count` | So với recompute còn nhóm lệch không? |
| `source_lag`, `backpressure_wait` | Vấn đề nằm ở nguồn, worker hay sink? |

## 13. Những lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Coi mỗi event chỉ thuộc cửa sổ start gần nhất | Mất các cửa sổ trước vẫn còn chứa event | Gán toàn bộ membership theo `start <= t < start+W` |
| Dùng khoảng đóng cả hai đầu `[start,end]` | Event đúng biên có thể được tính sai | Dùng nửa mở `[start,end)` |
| Round event time lên mốc slide gần nhất | Sai nhóm cho event sát biên | Tính từ `Instant` gốc, floor theo anchor |
| Đếm một event ở 2 window là duplicate | Bỏ mất đóng góp hợp lệ | Phân biệt **delivery dedup** và **window membership** |
| Cộng tất cả tổng cửa sổ làm doanh thu thực | Nhân số tiền theo overlap | Tính nguồn logical độc lập hoặc chọn đúng phạm vi |
| Giả sử membership luôn bằng `W/S` | Sai khi tỷ lệ không nguyên hoặc chỉ xét vài window | Đếm membership thực, dùng giới hạn `ceil(W/S)` |
| Chỉ dùng processing time vì dễ triển khai | Backpressure/late làm đổi nghĩa chỉ số | Chọn event time nếu metric nghiệp vụ yêu cầu |
| Dọn state ngay sau khi window end | Không nhận được late event hợp lệ | Watermark, allowed lateness, backfill |
| Cộng bản upsert như sự kiện mới | Dashboard nhân đôi số liệu | Upsert theo khóa/version hoặc delta có định nghĩa |
| Chỉ trừ tiền khi event đổi timestamp | Count vẫn ở nhóm cũ | Rút cả count và sum khỏi tập window cũ |
| Dùng `HashMap` vô hạn cho mọi window | OOM khi tăng khóa hoặc retention | Giới hạn, spill/state backend, pane hoặc partition |
| Giữ distinct count số học theo pane | Một khách xuất hiện nhiều pane bị đếm nhiều lần | Hợp tập ID / sketch có bảo đảm thích hợp |
| Retry sau crash nhưng không bảo vệ output | Một event tăng lại các window | Checkpoint source–state–sink và idempotency |
| Benchmark bằng ít event/khóa cố định | Không thấy hot keys, late và fan-out | Thử workload skew, late, nhiều nhóm và failure |

## 14. Bài tập vận dụng

**Bài 1 — Xác định cửa sổ.** Với `W=15 phút`, `S=5 phút`, các cửa sổ căn mốc 00, 05, 10,... Hãy liệt kê mọi cửa sổ chứa sự kiện lúc **10:07**, rồi kiểm tra sự kiện **đúng 10:10** có thuộc cửa sổ `[09:55,10:10)` không.

**Bài 2 — Tỷ lệ không nguyên.** Với `W=7 phút`, `S=5 phút`, hãy đếm số cửa sổ chứa sự kiện 10:06 và 10:08. Vì sao không thể nói “mỗi event đóng góp đúng 1,4 cửa sổ”?

**Bài 3 — Đối soát số tiền.** Có 8 giao dịch PAID duy nhất, tổng 1.305 VND trong ví dụ `W=10`/`S=5`. Nếu xuất đủ các cửa sổ liên quan, tổng `window.count` và tổng `window.sum` bằng bao nhiêu? Có được công bố `sum(window.sum)` là doanh thu nguồn không?

**Bài 4 — Sửa số tiền.** E4 đang ở 10:07, số tiền 50 VND. Revision mới đổi thành 70 VND nhưng event time giữ nguyên. Những cửa sổ nào đổi, count và sum đổi thế nào? Vì sao tổng các cửa sổ tăng 40 VND nhưng tổng logical source chỉ tăng 20 VND?

**Bài 5 — Sửa event time.** E4 giữ tiền 50 nhưng được hiệu chỉnh timestamp từ 10:07 thành 10:16. Hãy liệt kê các cửa sổ phải rút E4 và các cửa sổ phải thêm E4. Nếu các cửa sổ cũ đã chốt, hệ thống cần thêm điều kiện nào?

**Bài 6 — Late event.** Một event có event time 10:07 nhưng xử lý lúc 10:18. Window B kết thúc 10:10, C kết thúc 10:15. Vì sao không thể kết luận event tự động quá hạn đối với cả hai chỉ từ processing time? Hãy nêu vai trò watermark và allowed lateness.

**Bài 7 — Ngân sách state.** Với cửa sổ **60 phút trượt 1 phút**, mỗi event có bao nhiêu membership nếu cửa sổ đều và không cắt biên? Nếu mỗi phút có 10.000 sự kiện, số lần cập nhật window/giây theo thuật toán trực tiếp khoảng bao nhiêu khi input rate là 10.000 event/giây? Nêu một tối ưu hợp lệ cho `sum/count`.

**Bài 8 — Micro-batch và cửa sổ.** Micro-batch A xử lý các event `[10:00,10:05)`; micro-batch B xử lý `[10:05,10:10)`. Nếu cửa sổ cần xuất là `[10:00,10:10)`, vì sao chỉ dùng kết quả batch B rồi ghi đè sẽ sai? Đề xuất cách giữ state hoặc merge partial.

**Bài 9 — Kết quả pane.** Với `W=10`, `S=5`, hãy viết các pane tạo window `[10:00,10:10)`. Nếu cùng khách C1 có giao dịch trong cả hai pane, tại sao cộng hai `distinctCustomers` của pane cho ra số khách không chính xác?

**Bài 10 — Lỗi sau ghi sink.** Worker đã tăng tổng B và C, sink chỉ nhận được B rồi worker crash. Sau restart, E4 được phát lại. Hãy mô tả yêu cầu với dedup state, checkpoint, sink và output version để tránh đếm E4 thừa ở một cửa sổ.

**Gợi ý đối chiếu:** Bài 1 sự kiện 10:07 thuộc `[09:55,10:10)`, `[10:00,10:15)`, `[10:05,10:20)`; sự kiện 10:10 không thuộc cửa sổ kết thúc tại đúng 10:10. Bài 2 lần lượt **2** và **1** membership. Bài 3 **16** đóng góp, tổng các ô **2.610 VND**, doanh thu nguồn vẫn **1.305 VND**. Bài 4 cửa sổ B/C tăng **20 VND mỗi cửa sổ**, count không đổi. Bài 5 rút B/C, thêm `[10:10,10:20)` và `[10:15,10:25)`, cần correction/backfill nếu đã cleanup. Bài 6 late phụ thuộc watermark và policy mỗi cửa sổ. Bài 7 một event có **60 membership**, 10.000 event/giây có thể thành **600.000 cập nhật cửa sổ/giây**, có thể tối ưu bằng pane. Bài 8 cần merge phần đóng góp ở cả hai batch. Bài 9 window B gồm pane `[10:00,10:05)` và `[10:05,10:10)`; phải hợp ID khách để dedup. Bài 10 cần source progress, state và sink commit/idempotency nhất quán.

### Ghi nhớ

- **Cửa sổ trượt có chồng lấn** khi `W>S`; cùng một sự kiện có thể thuộc **nhiều cửa sổ** theo điều kiện nửa mở `[start,end)`. Đây là ngữ nghĩa chỉ số, **không phải duplicate delivery**.
- **Window membership** phải được tính từ `eventTime` với anchor, `W`, `S` và múi giờ/quy ước thống nhất. Không làm tròn timestamp tùy tiện trước khi chọn window.
- Tổng `count/sum` của mọi sliding window có thể **lớn hơn** số event và tiền nguồn. Đối soát cần tính **số membership thực**, cộng theo từng khóa và so toàn bộ kết quả với cùng tập dữ liệu.
- **Streaming** cần state theo khóa cửa sổ, watermark, allowed lateness, trigger, retention và cơ chế upsert/retraction. Khi sửa tiền hoặc thời điểm, phải rút đóng góp cũ và thêm đóng góp mới đúng những cửa sổ liên quan.
- Với workload lớn, **pane, partial aggregation, state backend, checkpoint, idempotency, backpressure và phân vùng theo khóa** giúp hạn chế chi phí chồng lấn mà vẫn giữ kết quả đúng trong batch, streaming và xử lý phân tán.

# Đếm, tính tổng, cực trị và thống kê theo nhóm

Một hệ thống bán hàng có thể hỏi: “Hôm qua có **bao nhiêu giao dịch thanh toán**, **tổng tiền** bao nhiêu, **giao dịch nhỏ nhất và lớn nhất** là bao nhiêu, **mỗi giao dịch trung bình** bao nhiêu, và **bao nhiêu khách hàng khác nhau** đã giao dịch trong từng phân khúc?”. Những câu hỏi này cùng dùng một nguyên lý: **xác định khóa nhóm, chọn bản ghi hợp lệ được phép tính, rồi duy trì các đại lượng thống kê cho từng nhóm**.

Tuy nhiên, các phép đo không có cùng ý nghĩa: `count` đếm phần tử, `sum` cộng giá trị, `min/max` chọn cực trị, `avg` lấy tổng chia cho số quan sát, còn `countDistinct` đòi hỏi nhận diện các giá trị duy nhất. Kết quả có thể sai nếu nhóm theo sai ngày/múi giờ, join làm nhân đôi bản ghi, hoặc sự kiện được gửi lại mà không chống trùng.

Bài thuộc chương **Nhóm và tổng hợp** của module **DATA_PROCESSING**. Nội dung áp dụng **Java Collections và Stream API** cho các bước chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp; đồng thời phân biệt cách thực thi trên tập hữu hạn (batch), dữ liệu đến liên tục (streaming) và xử lý phân tán, có xét **trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả**.

## 1. Khóa nhóm quyết định ý nghĩa của mọi thống kê

Trước khi viết công thức, phải xác định **một nhóm là gì**. Ví dụ có thể tính doanh thu:

| Chỉ số | Khóa nhóm | Câu hỏi trả lời |
| --- | --- | --- |
| Tổng doanh thu | Không có chiều nhóm, xét trong một phạm vi đầu vào cụ thể | Toàn tập giao dịch đủ điều kiện có tổng bao nhiêu? |
| Doanh thu theo ngày | `businessDay` | Mỗi ngày theo múi giờ nghiệp vụ có bao nhiêu tiền? |
| Doanh thu theo ngày và phân khúc | `(businessDay, segment)` | Trong mỗi ngày, từng phân khúc góp bao nhiêu? |
| Doanh thu theo khách | `(tenantId, customerId)` | Mỗi khách trong từng tenant góp bao nhiêu? |
| Số giao dịch trong cửa sổ | `(windowStart, paymentMethod)` | Trong từng khoảng 5 phút, phương thức thanh toán nào phổ biến? |

Hai giao dịch có cùng `businessDay` và `segment` thuộc cùng nhóm ngay cả khi `eventId` và `orderId` khác nhau. Ngược lại, cùng `customerId` có thể thuộc các nhóm ngày khác nhau.

```mermaid
flowchart LR
    A["Nguồn sự kiện thanh toán"] --> B["Chuẩn hóa và xác thực"]
    B --> C["Chống trùng, lọc nghiệp vụ"]
    C --> D["Join phân khúc, xác định businessDay"]
    D --> E["groupBy(businessDay, segment)"]
    E --> F["count, sum, min, max, avg, distinct"]
    F --> G["Kiểm chứng và ghi kết quả"]
    B -->|Sai hợp đồng| X["Quarantine / audit"]
    C -->|Hợp lệ nhưng không thuộc chỉ số| Y["Excluded / metric"]
```

**Khóa nhóm không phải khóa định danh bản ghi.** Một `eventId` dùng để nhận ra sự kiện gửi trùng; một `orderId` có thể xác định đơn hàng; một `GroupKey` gom nhiều sự kiện/đơn lại thành chỉ số. Nếu cần đếm **đơn hàng** chứ không phải **sự kiện**, phải có quy tắc xác định một đơn có thể sinh mấy sự kiện thanh toán.

### Chuẩn hóa trước khi tạo khóa

- Parse `eventTime` có offset thành `Instant`, rồi chuyển sang `LocalDate` ở `Asia/Ho_Chi_Minh` nếu báo cáo theo ngày Việt Nam.
- Chuẩn hóa mã enum/phân khúc theo hợp đồng, không tự coi mọi mã định danh là không phân biệt hoa thường.
- Khi join `customerId -> segment`, chọn **snapshot hoặc phiên bản có hiệu lực** phù hợp với chỉ số; kiểm tra bảng tham chiếu duy nhất theo khóa.
- Lọc đúng phạm vi thời gian và `status`, chống nhận trùng trước khi cộng doanh thu; nếu nguồn có điều chỉnh/revision, chọn mô hình trạng thái hoặc bút toán nhất quán.

Ví dụ `2026-11-28T17:05:00Z` là **00:05 ngày 29/11 giờ Việt Nam**; nếu dùng phần ngày của chuỗi UTC làm `businessDay`, một nhóm sẽ sai mặc dù phép `sum` chạy đúng.

## 2. Những phép đo cơ bản trên một nhóm

Giả sử nhóm `g` gồm các bản ghi hợp lệ duy nhất và đủ điều kiện, với giá trị tiền `x1, x2, ..., xn`. Ta định nghĩa:

| Phép đo | Công thức/ý nghĩa | Chú ý khi thực hiện |
| --- | --- | --- |
| **Count** | `n` = số bản ghi trong nhóm | Đếm **đơn vị đang xét**: sự kiện, giao dịch hay đơn hàng |
| **Sum** | `S = x1 + x2 + ... + xn` | Giữ đơn vị và độ chính xác; với tiền dùng `BigDecimal` |
| **Min** | Giá trị nhỏ nhất của tập không rỗng | Không có `min` hợp lệ khi nhóm rỗng |
| **Max** | Giá trị lớn nhất của tập không rỗng | Nếu cần biết bản ghi đạt cực trị, giữ thêm khóa và quy tắc hòa |
| **Average** | `mean = S / n` khi `n > 0` | Chia theo chính xác tập được cộng, xác định scale/làm tròn |
| **Count distinct** | Số giá trị duy nhất của một trường | Không bằng `count` khi một khách có nhiều giao dịch |

Trong bảng ví dụ, các đại lượng được tính trên một **multiset** (tập cho phép lặp): hai sự kiện hợp lệ khác nhau có cùng số tiền vẫn được tính cả hai vào `count` và `sum`.

Ví dụ nhóm có ba giao dịch:

```text
amountVnd = [50_000, 50_000, 150_000]
count = 3
sum = 250_000 VND
min = 50_000 VND
max = 150_000 VND
avg = 83_333,33 VND / giao dịch (làm tròn 2 chữ số)
```

Nếu hai giao dịch đầu thuộc cùng khách `C1` và giao dịch thứ ba thuộc `C2`, thì `distinctCustomers = 2` chứ không phải 3. Còn **số lượng các mức tiền khác nhau** cũng là 2, nhưng đó là một chỉ số khác vì chọn trường để đếm distinct khác.

### 2.1. Count khác gì count distinct?

Trong Java:

```java
long paymentEventCount = events.stream().count();
long uniqueCustomerCount = events.stream()
    .map(Event::customerId)
    .distinct()
    .count();
```

Chỉ dùng `distinct()` khi định nghĩa **bằng nhau** của các giá trị phù hợp với nghiệp vụ. Nếu có nhiều tenant, `customerId=C1` ở `T1` có thể khác `C1` ở `T2`; khóa distinct khi đó phải là `(tenantId, customerId)`.

**Không đếm số khách hàng bằng cách `distinct()` trên toàn bộ đối tượng sự kiện**: hai sự kiện khác nhau của cùng khách vẫn có `eventId` khác nhau nên cả hai có thể còn tồn tại.

### 2.2. Sum khác gì average?

Trung bình phải dùng đúng mẫu số. Nếu có nhóm A với 2 giao dịch tổng 100.000 VND và nhóm B với 8 giao dịch tổng 800.000 VND:

```text
avg(A) = 50_000
avg(B) = 100_000
avg chung = (100_000 + 800_000) / (2 + 8) = 90_000 VND
```

**Trung bình của hai trung bình nhóm** là `(50_000 + 100_000)/2 = 75_000`, **không phải** trung bình chung, vì số giao dịch của hai nhóm khác nhau. Khi tổng hợp nhiều nhóm hoặc worker, phải kết hợp **`(sum, count)`**, rồi mới chia ở bước cuối.

### 2.3. Min/max có thể cần thêm bản ghi và chính sách hòa

Nếu muốn tìm “giao dịch lớn nhất trong mỗi nhóm”, chỉ trả `maxAmount` chưa đủ để biết `eventId` nào tạo ra giá trị đó. Cần dùng khóa phụ để xử lý trường hợp **nhiều giao dịch cùng cực trị**:

```java
var biggest = groupEvents.stream()
    .max(Comparator.comparing(Event::amountVnd)
        .thenComparing(Event::eventId));
```

Với cách so sánh này, nếu tiền bằng nhau, `max` chọn `eventId` lớn hơn theo so sánh chuỗi, **không tự động chọn sự kiện sớm nhất**. Nếu muốn chọn sự kiện sớm nhất, hãy viết comparator phù hợp và mô tả trong hợp đồng.

## 3. Giá trị rỗng, số âm, độ chính xác và đơn vị

Các phép tổng hợp chỉ có ý nghĩa khi đầu vào đã được định nghĩa.

| Tình huống | Điều nên quyết định rõ | Vì sao quan trọng |
| --- | --- | --- |
| Không có bản ghi trong nhóm | `count=0`, `sum=0` có thể là quy ước; `min/max/avg` không xác định | Không thay `min/max` rỗng bằng 0 vì sẽ làm sai cực trị |
| `null` tiền | Cách ly, bỏ qua trong chỉ số hay phép tính riêng theo hợp đồng | `null` không mặc nhiên đồng nghĩa 0 |
| Giá trị tiền âm | Có thể là lỗi hoặc hoàn tiền hợp lệ tùy mô hình | Ví dụ tiền không âm thì phải cách ly thay vì âm thầm trừ |
| Giá trị `double` | Có sai số biểu diễn nhị phân, thứ tự cộng ảnh hưởng kết quả | Doanh thu thường dùng `BigDecimal`/số nguyên theo đơn vị nhỏ nhất |
| Tiền nhiều loại ngoại tệ | Phải nhóm theo currency hoặc quy đổi có version/tỷ giá | Cộng VND và USD trực tiếp không có ý nghĩa |
| Thời điểm chưa có múi giờ | Không tạo được ngày nghiệp vụ đáng tin | Cần parse có offset hoặc quy tắc nguồn minh bạch |
| Nhóm cực lớn | State `Map` có thể tăng vượt RAM | Cần phân đoạn, ghi spill hoặc xử lý phân tán |

Ở SQL, `COUNT(*)` đếm mọi hàng; `COUNT(amount)` thường chỉ đếm các giá trị khác `NULL`. Java Stream API không tự có ngữ nghĩa SQL này: `stream.count()` đếm phần tử, còn muốn chỉ đếm số tiền có giá trị phải lọc có chủ đích. Đừng so hai chỉ số có **mẫu số khác nhau** rồi kết luận lệch.

Với `BigDecimal`, trung bình có thể không chia hết:

```java
BigDecimal average = sum.divide(
    BigDecimal.valueOf(count), 2, RoundingMode.HALF_UP
);
```

Code trên chỉ dùng khi `count > 0`. Quy tắc làm tròn `HALF_UP` và hai chữ số thập phân là **chính sách minh họa**, không phải chuẩn mặc định cho mọi báo cáo. Nếu nghiệp vụ cần độ chính xác khác, chỉ làm tròn ở tầng được thống nhất.

## 4. Java 17: tích lũy nhiều thống kê trong một lần grouping

Ví dụ tự chứa dưới đây xử lý một batch đơn giản. Các bước:

1. Chuẩn hóa `status`, tiền VND và `eventTime`; join `customerId` với snapshot phân khúc đã cho.
2. Ghi nhận bản ghi lỗi, bản nhận trùng và bản hợp lệ duy nhất theo `eventId`.
3. Lọc bản hợp lệ có `status=PAID`.
4. Gom nhóm theo **`(businessDay, segment)`** dùng `Collectors.groupingBy`.
5. Một **`Collector` tùy biến** tích lũy `count`, `sum`, `min`, `max`, tập khách khác nhau và hỗ trợ hợp nhất thống kê cục bộ.
6. Đối soát cả **số bản ghi và số tiền** sau tổng hợp.

Hợp đồng minh họa: mỗi `eventId` định danh một sự kiện ở một nguồn; cùng ID và cùng nội dung sau chuẩn hóa là lượt nhận trùng, cùng ID khác nội dung bị cách ly. `CANCELLED` hợp lệ nhưng không đóng góp doanh thu. Snapshot phân khúc có khóa duy nhất và đầy đủ cho các khách được phép tính; nếu thiếu thì cách ly. Số tiền là số nguyên không âm tính bằng VND.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class GroupingStatisticsDemo {
    record RawEvent(String sourceRef, String eventId,
                    String customerId, String status,
                    String amountVnd, String eventTime) {}

    record Event(String eventId, String customerId, String status,
                 BigDecimal amountVnd, Instant eventTime,
                 LocalDate businessDay, String segment) {}

    record GroupKey(LocalDate day, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            return byDay != 0 ? byDay : segment.compareTo(other.segment);
        }
    }

    record Decision(String sourceRef, String kind, String reason) {}

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) { super(code); }
    }

    static final ZoneId REPORT_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    static String required(String text, String code) {
        if (text == null || text.isBlank()) {
            throw new DataProblem(code);
        }
        return text.trim();
    }

    static Event normalize(RawEvent raw, Map<String, String> segments) {
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String customer = required(raw.customerId(), "MISSING_CUSTOMER");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        String money = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);

        String time = required(raw.eventTime(), "MISSING_TIMESTAMP");
        Instant instant;
        try {
            instant = OffsetDateTime.parse(time).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_TIMESTAMP");
        }

        String segment = segments.get(customer);
        if (segment == null) {
            throw new DataProblem("UNKNOWN_CUSTOMER");
        }
        LocalDate day = instant.atZone(REPORT_ZONE).toLocalDate();
        return new Event(id, customer, status, amount,
                         instant, day, segment);
    }

    static final class Statistics {
        long count;
        BigDecimal sum = BigDecimal.ZERO;
        BigDecimal min;
        BigDecimal max;
        final Set<String> customers = new HashSet<>();

        void add(Event event) {
            BigDecimal amount = event.amountVnd();
            count++;
            sum = sum.add(amount);
            if (min == null || amount.compareTo(min) < 0) min = amount;
            if (max == null || amount.compareTo(max) > 0) max = amount;
            customers.add(event.customerId());
        }

        // Combiner cho phép hợp nhất trạng thái của hai nhóm cục bộ.
        Statistics merge(Statistics other) {
            count += other.count;
            sum = sum.add(other.sum);
            if (other.min != null
                    && (min == null || other.min.compareTo(min) < 0)) {
                min = other.min;
            }
            if (other.max != null
                    && (max == null || other.max.compareTo(max) > 0)) {
                max = other.max;
            }
            customers.addAll(other.customers);
            return this;
        }

        BigDecimal average() {
            if (count == 0) {
                throw new IllegalStateException("EMPTY_GROUP");
            }
            return sum.divide(
                BigDecimal.valueOf(count), 2, RoundingMode.HALF_UP);
        }

        int distinctCustomers() { return customers.size(); }
    }

    public static void main(String[] args) {
        // Một snapshot tham chiếu, mỗi customerId có một segment.
        Map<String, String> segments =
            Map.of("C1", "VIP", "C2", "NEW");
        List<RawEvent> received = List.of(
            new RawEvent("orders#1", "E1", "C1", "PAID", "100000",
                         "2026-11-28T16:50:00Z"),
            new RawEvent("orders#2", "E2", "C2", "PAID", "50000",
                         "2026-11-28T17:05:00Z"),
            new RawEvent("orders#3", "E3", "C1", "PAID", "150000",
                         "2026-11-29T01:00:00+07:00"),
            new RawEvent("orders#4", "E4", "C2", "CANCELLED", "70000",
                         "2026-11-29T02:00:00+07:00"),
            new RawEvent("orders#5", "E5", "C1", "PAID", "250000",
                         "2026-11-29T03:00:00+07:00"),
            new RawEvent("orders#6", "E6", "C2", "PAID", "50000",
                         "2026-11-29T03:05:00+07:00"),
            new RawEvent("orders#7", "E2", "C2", " paid ", "50000",
                         "2026-11-29T00:05:00+07:00"),
            new RawEvent("orders#8", "E7", "C9", "PAID", "10000",
                         "2026-11-29T09:00:00+07:00"),
            new RawEvent("orders#9", "E8", "C2", "PAID", "-900",
                         "2026-11-29T10:00:00+07:00"),
            new RawEvent("orders#10", "E9", "C2", "PAID", "90000",
                         "2026-11-28T12:00:00+07:00")
        );

        Map<String, Event> acceptedById = new LinkedHashMap<>();
        List<Decision> audit = new ArrayList<>();
        for (RawEvent raw : received) {
            Event event;
            try {
                event = normalize(raw, segments);
            } catch (DataProblem ex) {
                audit.add(new Decision(
                    raw.sourceRef(), "REJECTED", ex.getMessage()));
                continue;
            }

            Event previous = acceptedById.putIfAbsent(
                event.eventId(), event);
            if (previous == null) {
                audit.add(new Decision(
                    raw.sourceRef(), "ACCEPTED", "VALID_UNIQUE"));
            } else if (previous.equals(event)) {
                audit.add(new Decision(
                    raw.sourceRef(), "DUPLICATE", "SAME_EVENT"));
            } else {
                audit.add(new Decision(
                    raw.sourceRef(), "REJECTED", "CONFLICTING_EVENT_ID"));
            }
        }

        List<Event> included = acceptedById.values().stream()
            .filter(event -> event.status().equals("PAID"))
            .toList();
        long excludedCount = acceptedById.size() - included.size();

        Map<GroupKey, Statistics> statsByGroup = included.stream()
            .collect(Collectors.groupingBy(
                event -> new GroupKey(event.businessDay(), event.segment()),
                TreeMap::new,
                Collector.of(
                    Statistics::new, Statistics::add, Statistics::merge
                )
            ));

        long acceptedCount = audit.stream()
            .filter(d -> d.kind().equals("ACCEPTED")).count();
        long duplicateCount = audit.stream()
            .filter(d -> d.kind().equals("DUPLICATE")).count();
        long rejectedCount = audit.stream()
            .filter(d -> d.kind().equals("REJECTED")).count();
        long groupedCount = statsByGroup.values().stream()
            .mapToLong(stat -> stat.count).sum();

        BigDecimal inputSum = included.stream()
            .map(Event::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal outputSum = statsByGroup.values().stream()
            .map(stat -> stat.sum)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        if (audit.size() != received.size()
                || received.size() != acceptedCount + duplicateCount
                                      + rejectedCount
                || acceptedCount != acceptedById.size()
                || acceptedCount != included.size() + excludedCount
                || groupedCount != included.size()
                || inputSum.compareTo(outputSum) != 0) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        statsByGroup.forEach((key, stat) ->
            System.out.printf(
                "%s | %s | count=%d sum=%s min=%s max=%s "
                + "avg=%s distinctCustomers=%d%n",
                key.day(), key.segment(), stat.count,
                stat.sum.toPlainString(), stat.min.toPlainString(),
                stat.max.toPlainString(), stat.average().toPlainString(),
                stat.distinctCustomers()
            ));
        System.out.printf(
            "received=%d accepted=%d duplicate=%d rejected=%d "
            + "included=%d excluded=%d total=%s VND%n",
            received.size(), acceptedCount, duplicateCount, rejectedCount,
            included.size(), excludedCount, outputSum.toPlainString());
    }
}
```

Kết quả dự kiến (nhờ `TreeMap`, khóa được sắp theo ngày rồi phân khúc):

```text
2026-11-28 | NEW | count=1 sum=90000 min=90000 max=90000 avg=90000.00 distinctCustomers=1
2026-11-28 | VIP | count=1 sum=100000 min=100000 max=100000 avg=100000.00 distinctCustomers=1
2026-11-29 | NEW | count=2 sum=100000 min=50000 max=50000 avg=50000.00 distinctCustomers=1
2026-11-29 | VIP | count=2 sum=400000 min=150000 max=250000 avg=200000.00 distinctCustomers=1
received=10 accepted=7 duplicate=1 rejected=2 included=6 excluded=1 total=690000 VND
```

**Giải thích:** Trong **10 lượt nhận**, có 7 sự kiện hợp lệ duy nhất; một lượt `E2` trùng theo giá trị chuẩn hóa nên không tính lại; `E7` thiếu khách tham chiếu và `E8` có tiền âm bị cách ly. `E4` hợp lệ nhưng `CANCELLED` nên là **excluded**, không phải **rejected**. Sáu sự kiện `PAID` tạo bốn nhóm. Trong ngày 29/11, nhóm `VIP` gồm 150.000 và 250.000 VND nên `count=2`, `sum=400000`, `avg=200000.00`.

Các nhóm `NEW` ngày 29/11 có **hai giao dịch nhưng chỉ một khách** (`C2`), vì vậy `distinctCustomers=1` trong khi `count=2`. Bốn tổng nhóm là **90.000 + 100.000 + 100.000 + 400.000 = 690.000 VND**.

### 4.1. Vì sao cần `Statistics.merge`?

`Collectors.groupingBy` có thể dùng một collector tùy biến giữ trạng thái cho nhóm. Bộ tích lũy `Statistics` là đối tượng **có thể thay đổi** trong lúc thu thập. Phương thức `add` cập nhật kết quả từ một bản ghi; `merge` kết hợp hai kết quả bộ phận, điều cần thiết khi collector thực thi kết hợp từng phần hoặc song song.

```text
Phần A: count=2, sum=150_000, min=50_000, max=100_000
Phần B: count=1, sum=200_000, min=200_000, max=200_000

Merge:
count = 2 + 1 = 3
sum   = 150_000 + 200_000 = 350_000
min   = min(50_000, 200_000) = 50_000
max   = max(100_000, 200_000) = 200_000
avg   = 350_000 / 3, tính sau khi merge
```

**Không nên cộng hai giá trị trung bình trực tiếp.** Đồng thời, để tính số khách distinct chính xác sau merge, hai tập khách phải được **hợp nhất bằng phép hợp tập** (`addAll`) rồi mới đếm; cộng hai số `distinctCustomers` của các phần có thể đếm một khách nhiều lần.

Ví dụ đang dùng `HashSet` cho số khách khác nhau; cách này **tốn bộ nhớ tăng theo số khách riêng biệt**. Nếu nhóm có hàng chục triệu khách, cần cân nhắc external aggregation, bảng distinct trên storage hoặc cấu trúc xấp xỉ với sai số được định nghĩa.

### 4.2. Java Stream API và khả năng tái lập

Ví dụ dùng `TreeMap` để in theo thứ tự, không có nghĩa mọi `groupingBy` sẽ trả thứ tự mặc định: `groupingBy(keyMapper)` thường trả một kiểu `Map` không cam kết thứ tự lặp. Với output dùng làm báo cáo, chọn thứ tự rõ ràng hoặc sắp xếp các khóa khi ghi.

Không đưa thao tác ghi database, cập nhật số dư thật hoặc tạo tác dụng phụ không idempotent vào `map`, `peek` hay `Collector.accumulator`. Khi chạy song song hoặc retry, một số thao tác có thể được thực thi lại; bộ tích lũy cần kết hợp đúng và tầng ghi phải chịu trách nhiệm commit.

## 5. Từ các phép cơ bản đến phương sai, độ lệch chuẩn và phân vị

Thống kê theo nhóm không dừng ở `count/sum/min/max/avg`. Cần phân biệt các thước đo nâng cao:

| Đại lượng | Trả lời câu hỏi gì? | Có thể tổng hợp trực tiếp từ thống kê con? |
| --- | --- | --- |
| **Variance** (phương sai) | Các giá trị phân tán quanh trung bình đến mức nào? | Có, nếu lưu đủ trạng thái như `count`, `mean`, `M2` và dùng công thức merge thích hợp |
| **Standard deviation** (độ lệch chuẩn) | Mức dao động cùng đơn vị với dữ liệu | Căn bậc hai phương sai sau khi tính xong |
| **Median** (trung vị) | Giá trị ở giữa sau khi sắp xếp | Không xác định chính xác chỉ từ `count/sum/min/max` |
| **Percentile** | Ví dụ `p95`: phần lớn quan sát không vượt ngưỡng nào? | Cần thứ tự/histogram/summary; định nghĩa percentile phải rõ |
| **Top-K** | K giá trị hoặc bản ghi lớn nhất | Có thể giữ heap kích thước K với chính sách hòa phù hợp |
| **Distinct count xấp xỉ** | Ước lượng số giá trị riêng biệt với ít RAM | Dùng cấu trúc có thể merge và chấp nhận sai số được công bố |

### 5.1. Phương sai: hai định nghĩa cần phân biệt

Với `n` quan sát và giá trị trung bình `mean`:

```text
Population variance = sum((x_i - mean)^2) / n       (n > 0)
Sample variance     = sum((x_i - mean)^2) / (n - 1) (n > 1)
Standard deviation  = sqrt(variance)
```

Phương sai tổng thể và phương sai mẫu **không cùng mẫu số**. Phải định nghĩa rõ nhóm là toàn bộ tổng thể cần mô tả hay một mẫu thống kê. Nhóm chỉ có một quan sát có phương sai tổng thể bằng 0, nhưng **phương sai mẫu không xác định**.

Cách tính hai lượt (trước tính mean, sau tính tổng bình phương độ lệch) dễ hiểu nhưng có thể cần giữ lại hoặc đọc lại dữ liệu. Đối với stream và phân tán, thường dùng thuật toán cập nhật trực tuyến như **Welford** với trạng thái `count`, `mean`, `M2` để có thể cập nhật từng bản ghi. Để merge hai phần có số quan sát `nA`, `nB`, trung bình `meanA`, `meanB` và tổng bình phương lệch `M2A`, `M2B`, công thức cơ bản là:

```text
delta = meanB - meanA
n     = nA + nB
mean  = meanA + delta * nB / n
M2    = M2A + M2B + delta^2 * nA * nB / n
```

Trường hợp một bên rỗng phải được xử lý riêng. Công thức này thường dùng số dấu phẩy động cho thống kê; cần đánh giá độ chính xác số và trường hợp dữ liệu quá lớn/không hữu hạn trước khi triển khai. **Đừng suy ra** rằng mọi loại thống kê đều kết hợp được chỉ bằng phép cộng như `sum`.

### 5.2. Median và percentile cần chính sách

Với dữ liệu `[10, 20, 30, 40]`, trung vị thường là **25** theo định nghĩa lấy trung bình hai giá trị giữa. Với `[10, 20, 30]`, trung vị là **20**. Các thư viện có thể dùng cách nội suy khác nhau cho percentile, nên hai hệ thống có thể cho `p95` hơi khác nhau dù dùng cùng dữ liệu.

Nếu cần **median chính xác**, phải có cách lưu/sắp xếp đủ thông tin của nhóm, chẳng hạn external sort, cấu trúc chọn thứ tự hoặc công cụ phân tích phù hợp. Với streaming có nhiều khóa và lượng dữ liệu lớn, có thể dùng tóm tắt xấp xỉ như **t-digest** hoặc cấu trúc lượng tử hóa phân vị, nhưng phải ghi sai số, khả năng merge và hành vi khi cập nhật/rút bản ghi theo giải pháp được chọn.

## 6. Batch: kích thước nhóm và ngân sách bộ nhớ

Trên tập hữu hạn đủ nhỏ, `Map<GroupKey, Statistics>` thường dễ đọc và hiệu quả. Nhưng kích thước bộ nhớ phụ thuộc **số nhóm khác nhau**, không chỉ tổng số sự kiện.

Ví dụ:

- Một triệu sự kiện nhưng chỉ 10 nhóm: bộ tích lũy `count/sum/min/max` có thể rất nhỏ.
- Một triệu sự kiện với gần một triệu khóa riêng biệt: `HashMap` chứa gần một triệu `Statistics` có thể vượt RAM.
- Với `countDistinct` bằng `HashSet` trong mỗi nhóm, tổng số khóa khách cần lưu có thể lớn dù số nhóm không nhiều.

Các phương án:

1. **Lọc và project sớm:** bỏ những trường không cần và chỉ đưa bản ghi đủ điều kiện vào aggregation, nhưng vẫn giữ tuyến lỗi và đối soát.
2. **Chunk/partial aggregation:** tính thống kê trên từng phần rồi merge; cách này giảm I/O/truyền dữ liệu khi số khóa lặp lại nhiều, nhưng nếu mọi khóa duy nhất thì state cuối vẫn lớn.
3. **External grouping:** ghi dữ liệu đã sort theo khóa nhóm ra đĩa, duyệt từng nhóm tuần tự hoặc dùng engine có khả năng spill.
4. **Phân vùng theo khóa:** phân phối dữ liệu thành nhiều phần độc lập, mỗi phần có ngân sách tài nguyên.
5. **Giảm dung lượng distinct:** nếu chỉ số cho phép xấp xỉ, dùng cấu trúc thống kê xấp xỉ được kiểm chứng; không tự đổi kết quả chính xác thành xấp xỉ mà không thay đổi hợp đồng.

Hãy cân nhắc **kích thước nhóm**, độ lớn state/khóa, dung lượng đĩa tạm, độ trễ và số worker trước khi chọn chiến lược.

## 7. Streaming: thống kê cập nhật dần theo khóa và cửa sổ

Dòng sự kiện không có điểm kết thúc tự nhiên. Không thể gọi `collect(groupingBy(...))` trên **một luồng vô hạn không giới hạn** rồi mong chờ terminal operation kết thúc như batch. Hệ thống streaming cần trạng thái theo khóa, cách cập nhật và thời điểm phát kết quả.

### 7.1. Khóa nhóm theo cửa sổ

Với doanh thu theo từng 5 phút, khóa có thể là:

```text
GroupKey = (tenantId, windowStart, customerSegment)
windowStart = floor(eventTime / 5 minutes) * 5 minutes
window = [windowStart, windowStart + 5 minutes)
```

Khi sự kiện đến, engine dùng `eventTime` để xác định khóa nhóm, rồi tăng `count`, cộng `sum`, cập nhật `min/max` và có thể cập nhật trạng thái distinct. Với tumbling window, mỗi sự kiện thuộc đúng một cửa sổ theo trục thời gian đã chọn. Với sliding window chồng nhau, một sự kiện có thể góp vào **nhiều cửa sổ**, nên quy tắc đối soát cần thay đổi.

**Event time** là lúc sự kiện xảy ra; **ingestion time** là lúc nhận; **processing time** là lúc worker xử lý. Một giao dịch xảy ra 10:03 nhưng đến 10:12 vẫn thuộc cửa sổ `[10:00, 10:05)` nếu chỉ số dùng event time. Không đổi khóa cửa sổ sang 10:10 chỉ để việc xử lý dễ dàng hơn.

### 7.2. Watermark, late event và kết quả tạm

Watermark là biểu diễn tiến độ thời gian sự kiện theo giả định của engine, hỗ trợ chốt/dọn trạng thái cửa sổ; **không chứng minh tuyệt đối rằng không còn sự kiện cũ**. Hợp đồng phải xác định:

- Cho phép đến muộn bao lâu, xử lý sự kiện sau ngưỡng thế nào?
- Kết quả được **phát tạm**, **cập nhật** hay **chốt cuối** ở những mốc nào?
- Bảng kết quả có khóa `(windowStart, segment, metricVersion)` để **upsert** khi có dữ liệu đến muộn không?
- Sau khi dọn state, liệu có cơ chế batch đối soát/tính bù từ dữ liệu gốc hay không?

Nếu sự kiện đến muộn làm thay đổi `sum` và `count`, `avg` cũng phải **tính lại từ `sum/count`**. Nếu một kết quả window đã phát ra trước đó rồi được cập nhật, consumer không được cộng cả giá trị cũ lẫn giá trị mới như hai nhóm độc lập.

### 7.3. Khi bản ghi bị sửa hoặc rút đóng góp

Đối với pipeline chỉ nhận **sự kiện mới không sửa lịch sử**, `count/sum/min/max` có thể cập nhật bằng phép tích lũy. Nhưng khi nguồn gửi **revision**, `CANCELLED`, `REFUNDED` hoặc yêu cầu sửa kết quả đã tính, hệ thống có thể cần *retraction* (rút đóng góp cũ):

| Thống kê | Thêm giao dịch mới | Xóa/rút một giao dịch cũ |
| --- | --- | --- |
| `count` | Tăng 1 | Giảm 1 nếu giao dịch đã được tính |
| `sum` | Cộng tiền mới | Trừ tiền cũ đúng một lần |
| `avg` | Tính lại từ `sum/count` | Tính lại từ `sum/count` |
| `min/max` | So với cực trị hiện tại | Nếu xóa phần tử đang là cực trị, **không suy được cực trị mới** chỉ từ `min/max` cũ |
| `distinctCount` | Thêm khóa vào set | Chỉ bỏ khóa khi không còn bản ghi nào khác của cùng khóa (cần đếm tần suất hoặc cấu trúc thích hợp) |
| `variance/percentile` | Cập nhật bằng thuật toán phù hợp | Cần thuật toán hỗ trợ xóa hoặc tính lại từ dữ liệu lưu giữ |

Ví dụ nhóm có tiền `[50, 100, 200]`, `min=50`; khi rút giao dịch 50, không thể suy ra `min=100` nếu state chỉ lưu `min=50`. Có thể giữ multiset có đếm tần suất, cấu trúc sắp thứ tự, dữ liệu nguồn để tái tính, hoặc thiết kế cơ chế điều chỉnh theo đặc tính nghiệp vụ.

### 7.4. Checkpoint, deduplication và backpressure

Nếu worker ghi tổng rồi crash trước khi commit offset, cùng `eventId` có thể được phát lại. Để không cộng hai lần, hệ thống cần phối hợp định danh sự kiện ổn định, trạng thái chống trùng, checkpoint và cơ chế ghi idempotent/transaction của sink. Một `HashSet` trong Java chỉ dùng trong RAM **không đủ** để bảo đảm hiệu ứng đúng một lần qua restart.

State của `countDistinct` hoặc cửa sổ có thể tăng theo tốc độ dữ liệu đến. Khi worker xử lý chậm hơn nguồn, cần **backpressure**, buffer có giới hạn, lưu bền vững và/hoặc mở rộng năng lực; không được âm thầm loại sự kiện tài chính để giữ dashboard “cập nhật nhanh”. TTL giữ state phải cân bằng replay, allowed lateness, chi phí và độ đúng.

## 8. Phân tán: hợp nhất thống kê cục bộ thế nào?

Một pipeline phân tán có thể phân phối bản ghi theo khóa nhóm hoặc tạo **partial aggregation** trước khi chuyển dữ liệu giữa worker.

```mermaid
flowchart LR
    S["Sự kiện hợp lệ đã chống trùng"] --> A["Worker A: partial stats"]
    S --> B["Worker B: partial stats"]
    S --> C["Worker C: partial stats"]
    A --> M["Merge cùng GroupKey"]
    B --> M
    C --> M
    M --> V["Kiểm chứng count/sum/min/max/avg/distinct"]
    V --> O["Ghi kết quả có phiên bản"]
```

| Thống kê | Trạng thái cục bộ đủ để merge | Phép hợp nhất |
| --- | --- | --- |
| Count | `count` | Cộng các count |
| Sum | `sum` cùng đơn vị | Cộng các sum |
| Min/max | `min`/`max` (có trạng thái rỗng) | Lấy min/max giữa các phần |
| Average | `(sum, count)` | Cộng sum/count rồi chia ở cuối |
| Variance | `(count, mean, M2)` | Công thức merge có xét chênh lệch mean |
| Distinct exact | Tập các khóa duy nhất | Hợp các tập, không cộng kích thước tập |
| Top-K | K ứng viên tốt nhất theo comparator nhất quán | Merge các ứng viên rồi chọn K tốt nhất |

Các phép merge chỉ đúng khi **mọi đóng góp được phân bổ và xử lý theo hợp đồng**. Nếu cùng sự kiện có mặt ở hai worker, cộng `sum` và `count` sẽ nhân đôi. Nếu join với dimension có khóa trùng và tạo hai bản ghi từ một giao dịch, phép aggregation phía sau vẫn chạy “đúng thuật toán” nhưng sai ngữ nghĩa.

Ngoài ra, các phép `double` có thể cho kết quả hơi khác khi thứ tự hợp nhất thay đổi; không nên hứa **kết quả bit-for-bit giống nhau** với mọi lịch thực thi phân tán nếu phép tính không bảo đảm điều đó. Với doanh thu dùng `BigDecimal` và cùng chính sách scale/làm tròn, việc cộng các phần dễ đối soát hơn.

### Nút nghẽn do khóa nóng

Partition theo `GroupKey` đưa tất cả bản ghi cùng nhóm về một worker, có thể tạo **hot key** khi một nhóm chiếm phần lớn dữ liệu. Partial aggregation giúp giảm lượng dữ liệu phải shuffle, nhưng với phép distinct chính xác và nhóm cực lớn, chi phí state vẫn đáng kể. Cần quan sát throughput, kích thước state, skew, thời gian checkpoint và giới hạn bộ nhớ/đĩa.

## 9. Kiểm chứng kết quả với các bất biến rõ ràng

Một pipeline tổng hợp phải có khả năng chứng minh **không mất bản ghi, không cộng trùng và không đưa vào sai nhóm**. Với một tập đã chốt và các nhánh loại trừ nhau như ví dụ:

```text
received = acceptedUnique + duplicateDeliveries + rejected
acceptedUnique = includedByRule + excludedByRule

sum(group.count) = includedByRule
sum(group.sum) = sum(amountVnd của các event được tính)
for each nonempty group:
    group.min <= group.max
    group.min <= group.avg <= group.max
    group.distinctCustomers <= group.count
```

Điều kiện `min <= avg <= max` đúng nếu `avg` được định nghĩa trên **cùng tập giá trị số** và thao tác tính toán hợp lệ, không bị sai do quy đổi/overflow; khi dùng giá trị làm tròn, cần kiểm tra với dung sai hoặc quy tắc phù hợp. `distinctCustomers <= count` cũng giả định mỗi bản ghi có đúng một khách hợp lệ và các khóa distinct được so nhất quán.

Với streaming, phải ghi rõ **mốc checkpoint/offset, cửa sổ, kết quả tạm/chốt và phiên bản metric**. Không đối soát `received` mới nhất với tổng của một cửa sổ đã chốt từ trước. Nếu có `PENDING`, `RETRYING` hoặc xung đột revision, công thức số lượng cần bổ sung các nhánh phù hợp.

| Trường hợp kiểm thử | Kết quả mong đợi |
| --- | --- |
| Không có bản ghi đủ điều kiện | Không có nhóm, hoặc nhóm count=0 theo hợp đồng; avg/min/max không bịa giá trị |
| Hai bản ghi khác event ID nhưng cùng số tiền | Cùng được đếm và cộng đúng số lần |
| Cùng event ID phát lại với cùng nội dung chuẩn | Một đóng góp; metric duplicate tăng |
| Cùng event ID nhưng nội dung xung đột | Cách ly/cảnh báo theo hợp đồng; không âm thầm thay tổng |
| Nhóm có 1 quan sát | Min=max=avg bằng giá trị đó, variance tổng thể bằng 0 |
| Nhóm có 2 số tiền nhưng 1 khách | Count=2, distinctCustomers=1 |
| Sự kiện sát nửa đêm với offset khác UTC | Vào đúng nhóm ngày nghiệp vụ |
| Join tham chiếu có nhiều hàng cùng khóa | Phát hiện nhân bản hoặc phân xử phiên bản trước khi aggregate |
| Merge partial group với input không giao nhau | Tổng, count, min/max, distinct khớp phép tính trên toàn tập |
| Rút sự kiện đang giữ min | Cập nhật lại min đúng, không dùng cực trị cũ |
| Crash/retry sau ghi sink | Kết quả cuối không cộng hai lần; dấu vết và checkpoint phù hợp |
| Sự kiện đến muộn sau kết quả tạm | Cập nhật hoặc cách ly theo lateness và version công bố |

## 10. Bài tập tự luyện

**Bài 1 — Thống kê cơ bản.** Một nhóm có `amountVnd = [20_000, 50_000, 50_000, 80_000]`, với khách tương ứng `[C1, C1, C2, C2]`. Hãy tính `count`, `sum`, `min`, `max`, `avg`, `distinctCustomers` và số mức tiền khác nhau.

**Bài 2 — Trung bình nhiều nhóm.** Nhóm A có `count=2, sum=200_000`, nhóm B có `count=8, sum=480_000`. Hãy tính trung bình chung. Giải thích vì sao lấy trung bình của `avg(A)` và `avg(B)` là sai.

**Bài 3 — Dữ liệu lỗi và chống trùng.** Một file có 1.000 lượt nhận: 900 sự kiện hợp lệ duy nhất, 30 lần gửi trùng, 50 bản ghi sai tiền và 20 bản ghi thiếu tham chiếu. Trong 900 sự kiện hợp lệ có 100 bản ghi `CANCELLED`. Hãy viết hai phép đối soát, và chỉ rõ bao nhiêu bản ghi đi vào thống kê doanh thu.

**Bài 4 — Merge phân tán.** Worker A tính `count=2, sum=90_000, min=30_000, max=60_000`, worker B có `count=3, sum=210_000, min=40_000, max=100_000`. Hãy hợp nhất các đại lượng và tính trung bình chung. Nếu cả hai worker đều thấy `customerId=C1`, có được cộng hai giá trị distinct khách của hai worker không?

**Bài 5 — Cập nhật và rút đóng góp.** Nhóm doanh thu đang có `[100, 200, 300]`. Một bản ghi 100 bị hủy và phải rút đóng góp. Hãy cập nhật count, sum, avg, min/max; giải thích vì sao một state chỉ lưu `(count,sum,min,max)` không đủ để tính đúng min mới cho mọi trường hợp.

**Bài 6 — Dòng liên tục.** Dashboard cập nhật doanh thu theo cửa sổ event-time 5 phút. Giao dịch xảy ra lúc 10:03 nhưng đến lúc 10:12, trong khi window 10:00–10:05 đã phát số liệu. Hãy mô tả cách cập nhật `count/sum/avg`, thời điểm cleanup state, khóa upsert và điều kiện coi kết quả cuối cùng.

**Gợi ý đối chiếu:** Bài 1 `count=4`, `sum=200_000`, `min=20_000`, `max=80_000`, `avg=50_000`, `distinctCustomers=2` và **3 mức tiền khác nhau** (20.000, 50.000, 80.000). Bài 2 trung bình chung `680_000/10=68_000`, không phải trung bình của `100_000` và `60_000`. Bài 3 `1000=900+30+70`, `900=800+100`, nên 800 sự kiện vào doanh thu. Bài 4 `count=5`, `sum=300_000`, `min=30_000`, `max=100_000`, `avg=60_000`. Bài 5 sau rút có `[200,300]`, `count=2`, `sum=500`, `avg=250`, `min=200`, `max=300`.

### Ghi nhớ

- **Khóa nhóm** xác định ý nghĩa của chỉ số; phải được tạo sau khi chuẩn hóa, lọc, chống trùng và join tham chiếu theo đúng hợp đồng.
- **Count, sum, min, max và average** đo những tính chất khác nhau. Trung bình tổng thể phải tính từ **tổng sum và count**, không phải lấy trung bình đơn giản của các giá trị average nhóm.
- **Count distinct** đòi hỏi tập khóa duy nhất hoặc cấu trúc xấp xỉ được công bố sai số; không đồng nghĩa với số giao dịch và không thể luôn merge bằng cộng số lượng.
- **Partial aggregation** có thể kết hợp `count/sum/min/max` hiệu quả, nhưng thống kê như variance/percentile cần state và thuật toán phù hợp; cập nhật/rút bản ghi có thể đòi hỏi tái tính cực trị.
- Trong batch, streaming và phân tán, cần kiểm soát **trạng thái, cửa sổ, watermark, checkpoint, backpressure, lỗi, dữ liệu đến muộn và idempotency**. Kết quả chỉ đáng tin khi số lượng, tổng và quan hệ giữa các thống kê được đối soát với cùng tập dữ liệu và phiên bản quy tắc.

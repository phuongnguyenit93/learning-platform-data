# Cửa sổ cố định không chồng lấn (tumbling window)

> **Chương:** Thời gian và cửa sổ  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming và xử lý phân tán, đồng thời quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **tumbling window** là các khoảng thời gian liên tiếp, cùng độ dài, không chồng lấn; phân biệt với sliding window và session window.
2. Gán một sự kiện vào đúng một cửa sổ dựa trên **event time**, ranh giới `[start, end)`, độ dài và mốc căn chỉnh (*alignment origin*).
3. Phân biệt event time, ingestion time và processing time, hiểu tại sao thứ tự sự kiện đến có thể khác thứ tự thời gian nghiệp vụ.
4. Viết Java 17 dùng `Instant`, `Math.floorDiv`, `BigDecimal` và Java Collections để nhóm, cộng tiền và đếm các giao dịch trong cửa sổ 5 phút.
5. Phân biệt **kết quả tính trên một batch đã đầy đủ** với kết quả streaming có **watermark**, late events, thời hạn giữ state và chính sách phát lại/cập nhật.
6. Thiết kế partial aggregation và merge qua nhiều chunk/partition, kiểm soát dedup, thay đổi bản ghi, thời gian hiệu lực, bộ nhớ và backpressure.
7. Kiểm chứng dữ liệu ở ranh giới cửa sổ, độ đầy đủ, số bản ghi, kết quả tổng hợp và tính xác định khi chạy lại.

## 2. Vì sao cần nhóm dữ liệu theo cửa sổ thời gian?

Giả sử hệ thống nhận liên tục giao dịch thanh toán và cần thống kê **tổng tiền giao dịch đã thanh toán của từng khách hàng trong mỗi 5 phút**. Nếu chỉ nhóm theo `customerId`, dữ liệu của cả ngày hoặc toàn bộ lịch sử bị cộng chung. Nếu chỉ nhóm theo một ngày, ta không quan sát được biến động ở quy mô vài phút.

**Cửa sổ thời gian** biến một dòng sự kiện dài thành những tập con có phạm vi thời gian xác định. Với tumbling window 5 phút căn chỉnh theo mốc 10:00:

```text
Thời gian UTC →
10:00             10:05             10:10             10:15
  |-----------------|-----------------|-----------------|
  [10:00, 10:05)   [10:05, 10:10)   [10:10, 10:15)
         W0                W1                W2
```

Mỗi sự kiện hợp lệ được gán vào **đúng một** cửa sổ theo timestamp dùng để phân cửa sổ. Không có hai cửa sổ cùng chứa một timestamp và cũng không có khoảng trống giữa các cửa sổ liên tiếp.

Một bản ghi có thời gian **10:04:59.999** thuộc `W0`; bản ghi đúng **10:05:00.000** thuộc `W1`. Ranh giới ở 10:05 được tính vào cửa sổ mới.

Đối với bài toán doanh thu, kết quả thường là:

```text
(windowStart, windowEnd, customerId)
    → (sumAmount, transactionCount)
```

Tumbling window chỉ định **phạm vi thời gian**. Phép tổng hợp (`SUM`, `COUNT`, `MIN`, top K...), khóa nhóm (`customerId`, vùng...), điều kiện lọc (`PAID`) và cách công bố kết quả vẫn phải được định nghĩa riêng.

## 3. Ba loại thời gian không được đánh đồng

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Event time** | Thời điểm hành động nghiệp vụ thực sự diễn ra, ghi trong event | Khoản thanh toán xảy ra lúc 10:03 |
| **Ingestion time** | Thời điểm hệ thống nhận hoặc đưa event vào nguồn xử lý | Broker nhận event lúc 10:06 |
| **Processing time** | Thời điểm worker đang xử lý event | Task xử lý event lúc 10:08 |

Một sự kiện có thể xảy ra lúc 10:03, đến broker lúc 10:06 và được xử lý lúc 10:08. Nếu báo cáo cần **doanh thu theo lúc thanh toán**, hãy nhóm theo event time; nếu cần **số message hệ thống xử lý theo phút**, processing-time window có thể phù hợp hơn.

**Không có quy tắc tự nhiên rằng “event đến sau sẽ thuộc cửa sổ sau”.** Điều đó chỉ đúng nếu hợp đồng chủ động chọn thời gian nhận/xử lý làm timestamp. Với event-time window, event đến lúc 10:08 nhưng có `eventTime=10:03` vẫn thuộc `[10:00,10:05)`; hệ thống phải giải quyết việc nó đến muộn.

### Chọn timestamp như một phần hợp đồng

- Event timestamp có tồn tại không, có offset/zone rõ ràng không?
- Đồng hồ nguồn có đáng tin không? Nếu thiết bị đặt thời gian tương lai, cần chính sách validation.
- Độ chính xác là giây, mili giây hay nano giây?
- Event time có thể bị sửa ở revision mới không?
- Báo cáo có cần lặp lại chính xác khi replay hoặc thay đổi tốc độ xử lý không?

**Ví dụ:** hai lần chạy cùng dữ liệu nhưng dùng `Instant.now()` tại lúc xử lý để gán cửa sổ có thể cho kết quả khác. Nếu mục tiêu là báo cáo nghiệp vụ tái lập được, hãy lấy event time từ dữ liệu nguồn đã kiểm chứng và dùng cùng một quy tắc gán cửa sổ.

## 4. Định nghĩa toán học của tumbling window

Gọi:

- `D`: độ dài cửa sổ cố định, ví dụ `D=5 phút=300 giây`.
- `O`: mốc căn chỉnh (*origin*), ví dụ `1970-01-01T00:00:00Z`.
- `t`: timestamp của sự kiện trên cùng trục thời gian.

Chỉ số cửa sổ:

\[
k=\left\lfloor\frac{t-O}{D}\right\rfloor.
\]

Ranh giới:

\[
\mathrm{start}(t)=O+kD,\qquad
\mathrm{end}(t)=\mathrm{start}(t)+D.
\]

Sự kiện thuộc khoảng **nửa mở**:

\[
t\in[\mathrm{start}(t),\,\mathrm{end}(t)).
\]

Dùng phép **floor** chứ không phải làm tròn tới gần nhất. Nếu lập chỉ số bằng phép chia số nguyên cắt về 0 với thời điểm **trước epoch**, các timestamp âm có thể bị gán sang cửa sổ sai; Java có `Math.floorDiv` để xử lý đúng trường hợp này.

Ví dụ mốc căn chỉnh UTC và `D=300 giây`:

| Event time (UTC) | Cửa sổ được gán |
|---|---|
| `2026-11-29T09:59:59.999Z` | `[09:55,10:00)` |
| `2026-11-29T10:00:00Z` | `[10:00,10:05)` |
| `2026-11-29T10:04:59.999Z` | `[10:00,10:05)` |
| `2026-11-29T10:05:00Z` | `[10:05,10:10)` |
| `2026-11-29T10:09:59.999Z` | `[10:05,10:10)` |
| `2026-11-29T10:10:00Z` | `[10:10,10:15)` |

### Độ dài và mốc căn chỉnh đều quan trọng

Hai hệ thống cùng dùng cửa sổ “5 phút” nhưng có origin khác nhau có thể cho kết quả khác:

```text
Origin 10:00: [10:00,10:05), [10:05,10:10), ...
Origin 10:02: [10:02,10:07), [10:07,10:12), ...
```

Để đối soát, cần thống nhất **độ dài, origin, timezone/kiểu thời gian và độ chính xác timestamp**. Không chỉ ghi `windowSize=5m` rồi mặc định mọi engine sẽ tự căn cửa sổ giống nhau.

## 5. Phân biệt tumbling, sliding và session window

| Loại | Quy tắc | Một event thuộc bao nhiêu cửa sổ? | Tình huống thường gặp |
|---|---|---|---|
| **Tumbling** | Các khoảng cố định liên tiếp, không chồng | **Một** theo timestamp hợp lệ | Doanh thu từng 5 phút, lượng event từng giờ |
| **Sliding/Hopping** | Cửa sổ dài `D`, nhảy mỗi `H`, thường `H < D` | Có thể **nhiều** | Tổng 1 giờ cập nhật mỗi 5 phút |
| **Session** | Gom theo hoạt động, tách khi khoảng im lặng quá ngưỡng | Phụ thuộc session và khóa | Phiên truy cập, chuỗi thao tác người dùng |

Ví dụ `D=10 phút` và bước nhảy `H=5 phút` tạo cửa sổ chồng lấn. Một giao dịch lúc 10:07 có thể thuộc cả `[10:00,10:10)` và `[10:05,10:15)`. Với **tumbling 5 phút**, cùng giao dịch chỉ được gán vào một khoảng 5 phút.

**Không nhầm “không chồng lấn cửa sổ” với “không có bản ghi trùng”.** Nếu cùng `eventId` được nguồn phát hai lần, cả hai lần vẫn có thể cùng đi vào một cửa sổ và làm `COUNT/SUM` tăng gấp đôi nếu pipeline không có dedup phù hợp.

## 6. Bài toán doanh thu mẫu có sự kiện đến sai thứ tự

Hợp đồng minh họa:

- Nguồn có bảy **event** và `eventId` duy nhất trên toàn tập.
- Mỗi event có `customerId`, `status`, `amountUsd` và `eventTime`.
- Chỉ tính giao dịch trạng thái `PAID`, sau khi kiểm tra dữ liệu.
- Số tiền là `BigDecimal` USD, không âm và có **đúng hai chữ số thập phân**.
- Cửa sổ 5 phút, căn theo epoch UTC; khóa nhóm `(windowStart, customerId)`.
- `COUNT` đếm số **payment event PAID hợp lệ**, không đếm số bản ghi chưa được xác thực hay số lần retry.
- Một bản ghi đến muộn trong **batch hữu hạn đã đầy đủ** vẫn được phân cửa sổ theo event time, không theo vị trí nguồn.

Input theo **thứ tự nhận vào** (cố tình không sắp theo thời gian):

| Thứ tự nhận | eventId | customerId | status | USD | Event time UTC |
|---:|---|---|---|---:|---|
| 1 | `e-04` | `c-01` | PAID | 40.00 | 10:05:00 |
| 2 | `e-01` | `c-01` | PAID | 10.00 | 09:59:59.999 |
| 3 | `e-05` | `c-02` | PAID | 15.00 | 10:03:00 |
| 4 | `e-03` | `c-01` | PAID | 30.00 | 10:04:59.999 |
| 5 | `e-06` | `c-01` | PENDING | 100.00 | 10:04:00 |
| 6 | `e-02` | `c-01` | PAID | 20.00 | 10:00:00 |
| 7 | `e-07` | `c-01` | PAID | 5.00 | 10:09:59 |

Tất cả timestamp trên cùng ngày **2026-11-29 UTC**. Sự kiện `e-04` đến trước `e-03` dù event time muộn hơn. Sự kiện `e-06` thuộc khoảng 10:00–10:05 về thời gian, nhưng **không góp doanh thu** vì `PENDING`.

Kết quả đúng:

| windowStart UTC | windowEnd UTC | customerId | sumUsd | count |
|---|---|---|---:|---:|
| 09:55 | 10:00 | `c-01` | 10.00 | 1 |
| 10:00 | 10:05 | `c-01` | 50.00 | 2 |
| 10:00 | 10:05 | `c-02` | 15.00 | 1 |
| 10:05 | 10:10 | `c-01` | 45.00 | 2 |

Đối soát: `7 bản ghi đọc = 6 PAID + 1 PENDING`; tổng số bản ghi qua các nhóm `1+2+1+2=6`; tổng USD `10+50+15+45=120.00`.

## 7. Java 17 hoàn chỉnh: gán cửa sổ và tổng hợp

Chương trình dưới đây tính kết quả bằng một lượt trên toàn tập, rồi chia đầu vào thành hai chunk để tính **partial aggregate** và merge. Hai cách phải trả ra đúng cùng bảng. Tạo file `TumblingWindowExample.java` và chạy bằng Java 17.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

public class TumblingWindowExample {
    private static final long WINDOW_SECONDS = 300L;

    enum Status { PAID, PENDING, FAILED }

    record Payment(
        String eventId,
        String customerId,
        Status status,
        BigDecimal amountUsd,
        Instant eventTime
    ) {}

    record WindowKey(Instant start, String customerId)
            implements Comparable<WindowKey> {
        @Override
        public int compareTo(WindowKey other) {
            int byStart = start.compareTo(other.start());
            return byStart != 0
                ? byStart
                : customerId.compareTo(other.customerId());
        }
    }

    record Stats(BigDecimal sum, long count) {
        Stats merge(Stats other) {
            return new Stats(
                sum.add(other.sum),
                Math.addExact(count, other.count)
            );
        }
    }

    static Payment payment(
            String id, String customerId, Status status,
            String amount, String isoTime) {
        return new Payment(
            id, customerId, status,
            new BigDecimal(amount), Instant.parse(isoTime)
        );
    }

    static void validate(Payment p) {
        Objects.requireNonNull(p, "payment");
        if (p.eventId() == null || p.eventId().isBlank()
                || p.customerId() == null || p.customerId().isBlank()
                || p.status() == null || p.eventTime() == null
                || p.amountUsd() == null
                || p.amountUsd().signum() < 0
                || p.amountUsd().scale() != 2) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
    }

    static Instant windowStart(Instant eventTime) {
        // Lấy floor theo giây UTC, đúng cả khi t trước epoch.
        long epochSeconds = eventTime.getEpochSecond();
        long startSeconds =
            Math.floorDiv(epochSeconds, WINDOW_SECONDS) * WINDOW_SECONDS;
        return Instant.ofEpochSecond(startSeconds);
    }

    static Map<WindowKey, Stats> aggregate(
            Iterable<Payment> source) {
        Map<WindowKey, Stats> result = new HashMap<>();
        for (Payment p : source) {
            validate(p); // Kiểm tra mọi bản ghi trước khi lọc.
            if (p.status() != Status.PAID) {
                continue;
            }
            WindowKey key = new WindowKey(
                windowStart(p.eventTime()), p.customerId());
            result.merge(
                key, new Stats(p.amountUsd(), 1L), Stats::merge
            );
        }
        return result;
    }

    static Map<WindowKey, Stats> merge(
            Map<WindowKey, Stats> left,
            Map<WindowKey, Stats> right) {
        Map<WindowKey, Stats> merged = new HashMap<>(left);
        right.forEach((key, value) ->
            merged.merge(key, value, Stats::merge)
        );
        return merged;
    }

    static String canonical(Map<WindowKey, Stats> result) {
        StringBuilder output = new StringBuilder();
        new TreeMap<>(result).forEach((key, stats) ->
            output.append(key.start()).append("|")
                .append(key.start().plusSeconds(WINDOW_SECONDS))
                .append("|").append(key.customerId())
                .append("|").append(stats.sum().toPlainString())
                .append("|").append(stats.count()).append("\n")
        );
        return output.toString();
    }

    public static void main(String[] args) {
        // Thứ tự nhận không phải thứ tự eventTime.
        List<Payment> input = List.of(
            payment("e-04", "c-01", Status.PAID, "40.00",
                "2026-11-29T10:05:00Z"),
            payment("e-01", "c-01", Status.PAID, "10.00",
                "2026-11-29T09:59:59.999Z"),
            payment("e-05", "c-02", Status.PAID, "15.00",
                "2026-11-29T10:03:00Z"),
            payment("e-03", "c-01", Status.PAID, "30.00",
                "2026-11-29T10:04:59.999Z"),
            payment("e-06", "c-01", Status.PENDING, "100.00",
                "2026-11-29T10:04:00Z"),
            payment("e-02", "c-01", Status.PAID, "20.00",
                "2026-11-29T10:00:00Z"),
            payment("e-07", "c-01", Status.PAID, "5.00",
                "2026-11-29T10:09:59Z")
        );

        Map<WindowKey, Stats> direct = aggregate(input);
        Map<WindowKey, Stats> byPartitions = merge(
            aggregate(input.subList(0, 3)),
            aggregate(input.subList(3, input.size()))
        );

        String actual = canonical(byPartitions);
        String expected = String.join("\n",
            "2026-11-29T09:55:00Z|2026-11-29T10:00:00Z|c-01|10.00|1",
            "2026-11-29T10:00:00Z|2026-11-29T10:05:00Z|c-01|50.00|2",
            "2026-11-29T10:00:00Z|2026-11-29T10:05:00Z|c-02|15.00|1",
            "2026-11-29T10:05:00Z|2026-11-29T10:10:00Z|c-01|45.00|2"
        ) + "\n";

        long paidEvents = input.stream()
            .filter(p -> p.status() == Status.PAID).count();
        long groupedEvents = direct.values().stream()
            .mapToLong(Stats::count).sum();

        if (!direct.equals(byPartitions)
                || !actual.equals(expected)
                || paidEvents != 6 || groupedEvents != paidEvents) {
            throw new AssertionError("WINDOW_RECONCILIATION_FAILED");
        }

        System.out.print(actual);
        System.out.println("Reconciled=true");
    }
}
```

Đầu ra dự kiến:

```text
2026-11-29T09:55:00Z|2026-11-29T10:00:00Z|c-01|10.00|1
2026-11-29T10:00:00Z|2026-11-29T10:05:00Z|c-01|50.00|2
2026-11-29T10:00:00Z|2026-11-29T10:05:00Z|c-02|15.00|1
2026-11-29T10:05:00Z|2026-11-29T10:10:00Z|c-01|45.00|2
Reconciled=true
```

### Điểm quan trọng trong chương trình

1. `Instant` biểu diễn thời điểm tuyệt đối; `getEpochSecond()` và `Math.floorDiv` tạo bucket căn theo epoch UTC. Với cửa sổ 300 giây, việc dùng phần giây đã lấy floor vẫn giữ đúng bucket cho timestamp có nano giây.
2. `WindowKey(start, customerId)` xác định đủ **cửa sổ** và **khách hàng**. Nếu bỏ `start`, dữ liệu nhiều cửa sổ bị cộng chung; nếu bỏ `customerId`, các khách bị gộp sai.
3. `validate` chạy trước `filter(PAID)`. Bản ghi `PENDING` sai schema vẫn là bản ghi lỗi, không được âm thầm bỏ qua nếu hợp đồng yêu cầu kiểm tra toàn bộ input.
4. `Map.merge` cập nhật `Stats(sum,count)` của từng khóa. `BigDecimal` cộng số tiền thập phân chính xác; `Math.addExact` giúp phát hiện count tràn `long`.
5. `TreeMap` chỉ dùng khi xuất để có thứ tự hàng ổn định. `HashMap` không bảo đảm thứ tự duyệt, nhưng thứ tự duyệt không là phần ngữ nghĩa của `SUM/COUNT`.
6. Hai partition không chia theo thời gian: cùng một `WindowKey` có thể xuất hiện trong cả hai. Bước `merge` cộng partial theo **cùng** khóa để có kết quả toàn cục.
7. Phép đối chiếu so cả hai cách tính với **đáp án độc lập** và kiểm tra số event `PAID`. Hai cách tính dùng cùng hàm sai vẫn có thể trùng nhau; đáp án tính tay là kiểm tra bổ sung.

**Giới hạn của ví dụ:** đây là một batch hữu hạn đã có đủ dữ liệu, chưa có watermark, state TTL, dedup, correction, checkpoint hoặc side output sự kiện đến muộn. Nó mô phỏng **phép gán cửa sổ và tổng hợp theo event time**, không giả vờ là một streaming engine hoàn chỉnh.

## 8. Stream API: stateful aggregation và lựa chọn collector

Trong Java Stream API, dữ liệu hữu hạn có thể được nhóm trực tiếp theo khóa cửa sổ:

```java
// Đặt trong cùng class với WindowKey, Stats, Payment,
// windowStart() và validate() ở ví dụ trên.
Map<WindowKey, Stats> grouped = input.stream()
    .map(p -> {
        validate(p);
        return p;
    })
    .filter(p -> p.status() == Status.PAID)
    .collect(java.util.stream.Collectors.toMap(
        p -> new WindowKey(
            windowStart(p.eventTime()), p.customerId()),
        p -> new Stats(p.amountUsd(), 1L),
        Stats::merge
    ));
```

Đoạn này gọi `validate` trong bước `map` vì việc xử lý yêu cầu kiểm tra từng hàng; có thể tách validation thành một stage rõ hơn trong ứng dụng thực, đặc biệt khi cần route bản ghi sai sang quarantine thay vì fail cả batch.

### `groupingBy` và `toMap`

- `Collectors.groupingBy` tạo các nhóm theo khóa; nếu downstream collector chứa `List` của toàn bộ event, bộ nhớ có thể lớn.
- `Collectors.toMap` với hàm merge `Stats::merge` trực tiếp duy trì trạng thái `(sum,count)` theo khóa, thường phù hợp hơn khi chỉ cần các số liệu tổng hợp.
- `Stream.sorted` theo event time **không bắt buộc** cho SUM/COUNT trên batch nếu mỗi bản ghi đã có timestamp và phép tổng hợp không phụ thuộc thứ tự; sắp xếp toàn bộ có thể gây chi phí bộ nhớ lớn.
- `parallelStream()` có thể thực hiện reduction trên nhiều phần nhưng **không tự cung cấp** watermark, event-time timers, retry hay checkpoint. Tránh dùng `forEach` sửa một `HashMap` dùng chung.

Ngay cả khi chỉ tạo `Stats` theo từng event, map kết quả vẫn giữ trạng thái theo số khóa `(windowStart,customerId)` phân biệt. Với nguồn vô hạn, phải dùng chiến lược quản lý state và thời gian đóng cửa sổ; `collect(toMap)` trên stream không kết thúc không thể trả kết quả cuối.

## 9. Tumbling window trong batch hữu hạn

Một batch đã cố định phạm vi và đọc đủ mọi event cần tính có thể:

1. Parse timestamp cùng schema đã công bố.
2. Chuẩn hóa khóa, kiểm tra số tiền và dedup nếu được yêu cầu.
3. Lọc tập ứng viên, gán `windowStart` theo công thức cố định.
4. Tính `SUM/COUNT` theo `(windowStart,customerId)`.
5. Xuất tất cả nhóm sau khi xử lý xong, đối soát theo input và số liệu kỳ.

Nếu nguồn rất lớn, không cần nạp toàn bộ `List` vào RAM. Có thể đọc theo dòng/lô, cập nhật map theo khóa; nếu số khóa quá lớn, dùng partial aggregation, hash partition/spill hoặc cơ sở dữ liệu. Tính theo dòng giúp giảm bộ nhớ **đọc**, nhưng map nhóm vẫn có thể tăng theo số cửa sổ/khóa.

### Batch nhận bản ghi đến sai thứ tự

Giả sử trong file event lúc 10:05 đứng trước event lúc 10:04. Phép nhóm event time vẫn đúng vì gán bucket theo timestamp của **từng** record. Tuy nhiên nếu job chỉ đọc một phần nguồn (ví dụ thiếu file đến trễ), không thể nói báo cáo đầy đủ chỉ vì từng record được gán đúng bucket.

Với job chạy lại theo ngày, cần định nghĩa **snapshot/range dữ liệu**, quy tắc late/backfill và version báo cáo để kỳ cũ được điều chỉnh có kiểm soát.

## 10. Streaming: cửa sổ chưa kết thúc chỉ có kết quả tạm

Một stream vô hạn không có trạng thái “đọc hết mọi sự kiện” ở quy mô toàn hệ thống. Tại mỗi thời điểm xử lý, state có thể chứa tổng **tạm thời** cho một cửa sổ:

```text
Keyed state:
  (windowStart, customerId) -> (sumUsd, count)

On valid PAID event:
  start = windowStart(event.eventTime)
  state[(start, customerId)] += (amountUsd, 1)
```

Nhưng cần thêm các quyết định:

- **Khi nào phát số liệu?** Có thể phát mỗi event, mỗi vài giây, khi watermark đi qua end, hoặc chỉ khi cửa sổ được coi là hoàn tất.
- **Đầu ra là snapshot hay delta?** Cùng một cửa sổ phát nhiều lần có thể cần `UPSERT`, `UPDATE_BEFORE/AFTER` hoặc retraction, không phải append các tổng rồi cộng lại.
- **Nếu event đến muộn?** Cập nhật cửa sổ đã phát hay chuyển event vào side output?
- **Khi nào xóa state?** Phải cân bằng khả năng sửa cửa sổ cũ với bộ nhớ và thời gian lưu.

```mermaid
flowchart TD
    A[(Event stream)] --> B["Parse + validate + dedup nếu cần"]
    B --> C["Gán tumbling window theo eventTime"]
    C --> D{"Window còn được cập nhật?"}
    D -->|Có| E["Cập nhật keyed state: sum, count"]
    D -->|Đã đóng| L[(Late / reconciliation sink)]
    E --> F{"Trigger/Watermark"}
    F -->|Chưa đến| G["Giữ state"]
    F -->|Đến mốc phát| H["Emit snapshot/version"]
    H --> I[(Upsert/Changelog sink)]
    F -->|Đủ điều kiện dọn| J["Cleanup theo policy"]
```

Streaming engine thường quản lý keyed state, timer, watermark và checkpoint; code Java Collections ở mục 7 **không thay thế** các thành phần đó.

## 11. Watermark và thời điểm đóng cửa sổ

**Watermark** là thông tin thể hiện tiến độ của **event time** mà hệ thống đang quan sát; nó giúp suy luận khi nào ít khả năng còn event có timestamp cũ. Nó **không phải** processing-time clock và cũng không phải bằng chứng tuyệt đối rằng mọi event cũ đã đến.

Xét cửa sổ `[10:00,10:05)`, độ trễ chấp nhận sau mốc kết thúc là **2 phút** trong một chính sách minh họa:

| Watermark hiện tại | Cách hiểu theo chính sách minh họa |
|---|---|
| `10:04:30` | Chưa qua window end 10:05; tiếp tục tích lũy |
| `10:05:00` | Có thể phát kết quả on-time cho cửa sổ đã kết thúc |
| `10:06:00` | Có thể nhận event trễ thuộc cửa sổ nếu policy vẫn cho phép; phát bản cập nhật |
| `10:07:00` | Đến ngưỡng `end + allowedLateness`; cửa sổ có thể được dọn/chốt |
| `10:08:00` | Event thuộc cửa sổ cũ đến lúc này phải đi theo chính sách quá hạn |

Mô hình đơn giản:

```text
windowEnd = 10:05:00
allowedLateness = 2 minutes
emit on-time when watermark >= windowEnd
close/cleanup when watermark >= windowEnd + allowedLateness
```

**Đây là một chính sách mẫu**, không phải hợp đồng mặc định giống nhau của mọi framework. Một số engine có trigger lặp, ngữ nghĩa lateness hoặc chính sách cleanup khác; khi triển khai phải kiểm tra API/version của engine đang dùng.

### Arrival time khác watermark

Một event đến lúc đồng hồ hệ thống 10:08 **chưa đủ để kết luận** nó quá hạn. Cần xem watermark của luồng, cửa sổ áp dụng và chính sách lateness. Ngược lại, watermark có thể tiến nhanh hơn thời gian sự kiện của một số nguồn; cần cấu hình trễ phù hợp và quan sát late-event rate thực tế.

Watermark nên **không đi lùi** khi nhìn theo tiến độ do engine quản lý. Trong luồng nhiều partition, nếu một partition chậm hoặc im lặng, chính sách hợp nhất watermark/idle partition ảnh hưởng lúc cửa sổ được phát. Không tự lấy timestamp lớn nhất của một worker làm watermark toàn cụm nếu chưa có giao thức và chính sách phù hợp.

## 12. Dữ liệu đến muộn: bỏ, cập nhật hay đối soát?

Giả sử cửa sổ `[10:00,10:05)` của `c-01` đã được phát thành `sum=50.00,count=2`. Sau đó một payment hợp lệ `20.00` có event time 10:04 đến muộn nhưng vẫn trong độ trễ được chấp nhận.

**Nếu nghiệp vụ cho phép cập nhật:** tổng mới phải là `70.00,count=3`. Sink có thể nhận:

```text
UPSERT key=(windowStart=10:00, customerId=c-01)
       value=(sum=70.00, count=3, resultVersion=2)
```

Nếu consumer đọc hai snapshot `50` và `70` rồi **cộng cả hai**, nó sẽ tạo doanh thu sai `120`. Vì thế phải xác định rõ output là **bảng trạng thái hiện hành**, **changelog** hay **delta**.

Các chính sách hợp lệ tùy mục tiêu:

| Chính sách late event | Ý nghĩa | Đánh đổi |
|---|---|---|
| **Drop có đo đếm** | Không cập nhật kỳ cũ sau một ngưỡng | Đơn giản, nhưng báo cáo có thể thiếu |
| **Side output / quarantine** | Lưu event quá hạn để đối soát hoặc backfill | Cần quy trình bù và phát hành phiên bản mới |
| **Update/retraction** | Sửa kết quả cửa sổ đã phát theo version | Sink/consumer phải chấp nhận thay đổi |
| **Chờ lâu hơn mới chốt** | Tăng độ đầy đủ trước khi phát cuối | Tăng latency và dung lượng state |
| **Reopen kỳ đã khóa** | Tính lại và công bố correction | Phức tạp vận hành, audit và phân phối lại |

Không dùng một con số `allowedLateness` tùy tiện chỉ để giảm RAM nếu hệ thống cần đảm bảo nhận đủ giao dịch; nó là một cam kết **độ đầy đủ so với độ trễ**, có ảnh hưởng trực tiếp số liệu.

## 13. Dữ liệu trùng và nguồn có cập nhật

Tumbling window không phải bộ khử trùng lặp. Nếu `eventId=e-02` bị phát hai lần với cùng amount/time, phép cộng naive sẽ tính hai lần trong cùng cửa sổ. Cần quyết định **đơn vị duy nhất**: message ID, payment ID, transaction version hay một khóa kết hợp.

### Dedup ở phạm vi nào?

- **Trong một cửa sổ:** `(windowStart,eventId)` có thể đủ khi nguồn bảo đảm cùng event ID không bao giờ đổi event time.
- **Toàn phạm vi giao dịch:** theo `paymentId` nếu bản ghi có thể chuyển cửa sổ do correction; chỉ dedup riêng từng cửa sổ có thể không chặn được cùng payment ở hai cửa sổ.
- **Trong thời hạn nhớ có giới hạn:** TTL phải bao trùm replay horizon theo hợp đồng; hết TTL có thể làm bản sao cũ được chấp nhận lại.

### Sửa timestamp hoặc số tiền

Nếu một payment đã đóng góp `(100.00,1)` vào `[10:00,10:05)` rồi revision mới xác định payment đó thực ra thuộc `[10:05,10:10)` với `amount=90.00`, cần:

```text
Old window [10:00,10:05): -(100.00, 1)
New window [10:05,10:10): +(90.00, 1)
```

Chỉ thêm bản mới vào cửa sổ mới sẽ **nhân đôi** giao dịch. Để làm đúng, cần current-row state theo ID, before/after image hoặc cơ chế recompute/backfill. Nếu cửa sổ cũ đã bị dọn vì TTL, phải áp chính sách điều chỉnh kỳ cũ thay vì tự sửa một phía.

Trong hệ thống chỉ xử lý **append-only events bất biến**, có thể không cần retraction cho mỗi event; nhưng với CDC/UPSERT/DELETE, việc giữ state bản ghi hiện hành và version là bắt buộc nếu báo cáo phải phản ánh trạng thái mới nhất.

## 14. Tổng hợp theo khóa cùng cửa sổ: groupBy, join và filter

Một tumbling window có thể chứa nhiều nhóm theo khóa. Chẳng hạn thống kê `SUM(amount)` theo `(windowStart,region)` cần biết `region` từ đơn hàng hoặc từ bảng khách hàng đã join.

Pipeline điển hình:

```text
Source → Parse/Validate → Chuẩn hóa khóa + timestamp
       → Dedup (nếu cần) → Filter PAID
       → Join/enrich region theo snapshot hoặc as-of (nếu cần)
       → Gán tumbling window
       → groupBy(windowStart, region)
       → sum/count → finalize → sink
```

**Không được tự đổi thứ tự stage nếu làm sai tập bản ghi hoặc khóa nhóm.** Một bộ lọc `status=PAID` độc lập region có thể áp trước enrich nếu vẫn bảo toàn các sink/audit khác. Nhưng nếu filter dựa vào `customerTier` lấy từ join, nó cần dữ liệu tham chiếu trước.

### Khi join thay đổi theo thời gian

Khách `c-01` chuyển từ `SILVER` sang `GOLD` lúc 10:05. Báo cáo “tier tại thời điểm giao dịch” và “tier hiện tại” là hai hợp đồng khác nhau. Tra cứu duy nhất current profile khi tính lại cửa sổ 10:00 có thể di chuyển doanh thu lịch sử từ SILVER sang GOLD một cách sai lệch. Cần version/snapshot hoặc temporal/as-of join khi hợp đồng yêu cầu lịch sử.

### Cardinality của join

Một payment join với hai hồ sơ thỏa điều kiện có thể tạo **hai hàng**. Nếu cộng trực tiếp, tiền bị nhân đôi. Cần xác định quy tắc chọn đúng một hồ sơ hiệu lực, hoặc công nhận join một-nhiều và thiết kế phép tổng hợp tương ứng; tumbling window không khắc phục lỗi cardinality.

### Empty windows

`groupBy` chỉ tạo nhóm có ít nhất một bản ghi đóng góp. Nếu cần hiển thị các khung thời gian **không có giao dịch** với `sum=0,count=0`, phải tạo một tập cửa sổ theo lịch báo cáo rồi **left join** số liệu lên đó. Không được coi “không thấy nhóm” là một lỗi đọc source nếu hợp đồng chỉ xuất nhóm có dữ liệu.

## 15. Partial aggregation và xử lý phân tán

Một nguồn được chia thành nhiều chunk/partition có thể tổng hợp cục bộ rồi hợp nhất:

```mermaid
flowchart LR
    P1[(Partition A)] --> A["Local aggregate theo window + customer"]
    P2[(Partition B)] --> B["Local aggregate theo window + customer"]
    P3[(Partition C)] --> C["Local aggregate theo window + customer"]
    A --> M["Merge partial cùng WindowKey"]
    B --> M
    C --> M
    M --> F["Finalize + version"]
    F --> S[(Sink)]
```

Với `Stats(sum,count)`, phép merge:

\[
(s_1,c_1)\oplus(s_2,c_2)=(s_1+s_2,c_1+c_2)
\]

có tính kết hợp/giao hoán đối với số học chính xác khi các đóng góp không chồng lặp và không tràn count. Vì vậy **hai partition có cùng khóa cửa sổ** vẫn có thể tính song song; không cần bắt buộc đưa cả cửa sổ về một worker từ đầu nếu đã có bước merge đúng.

### Ba điều kiện thường bị quên

1. **Cùng window definition:** mọi worker cùng `D`, origin, event-time interpretation và timezone/normalization. Nếu worker A căn 10:00 còn B căn 10:02, cùng giao dịch bị phân về nhóm không tương thích.
2. **Cùng eligibility:** các worker đều validate, dedup và lọc `PAID` theo cùng quy tắc. Một worker khác schema hoặc trạng thái lỗi sẽ tạo tổng sai.
3. **Không merge lặp:** task retry có thể gửi lại partial cũ. `SUM` không idempotent; phải chọn một partial có hiệu lực cho mỗi `(jobId,partitionId,batchId,attempt)` hoặc dùng transaction/checkpoint/idempotency rõ.

Đối với `AVG`, partial phải giữ `(sum,count)` rồi mới chia; không cộng các average đã làm tròn. `COUNT(DISTINCT id)` không thể cộng số distinct mỗi partition nếu ID xuất hiện ở nhiều nơi. Với cửa sổ có update/retraction, state và giao thức merge cần hỗ trợ điều chỉnh âm hoặc rebuild nhóm.

## 16. SQL: nhóm theo cửa sổ 5 phút

Trong PostgreSQL 14 trở lên, hàm `date_bin` có thể gán timestamp vào cửa sổ đều theo origin. Ví dụ một bảng `payments` có `event_time` kiểu `timestamptz` và `amount_usd` kiểu `numeric`:

```sql
WITH bucketed AS (
    SELECT
        customer_id,
        amount_usd,
        date_bin(
            INTERVAL '5 minutes',
            event_time,
            TIMESTAMPTZ '1970-01-01 00:00:00+00'
        ) AS window_start
    FROM payments
    WHERE status = 'PAID'
)
SELECT
    window_start,
    window_start + INTERVAL '5 minutes' AS window_end,
    customer_id,
    SUM(amount_usd) AS sum_usd,
    COUNT(*) AS payment_count
FROM bucketed
GROUP BY window_start, customer_id
ORDER BY window_start, customer_id;
```

Điều kiện:

- `status` và `amount_usd` đã được validate theo hợp đồng, `event_time` chứa thời điểm có timezone.
- Bảng đầu vào đại diện đúng các payment/event có hiệu lực, không chứa bản sao retry chưa khử trùng.
- Dùng **cùng origin UTC** như Java; timezone của client chỉ ảnh hưởng cách hiển thị `timestamptz`, không nên đổi instant.
- `COUNT(*)` đếm mọi hàng trong tập sau lọc. Nếu `amount_usd` có `NULL`, `SUM` và `COUNT(*)` có cách xử lý khác nhau; cần quyết định có reject hay dùng `COUNT(amount_usd)`.

Đây là **truy vấn batch trên snapshot dữ liệu**, không tự giải quyết watermark, late-event cleanup hoặc changelog. Hệ quản trị khác có cú pháp bucket khác; tránh sao chép hàm `date_bin` mà không xác nhận phiên bản và kiểu dữ liệu của DB.

## 17. Timezone, ngày lịch và ranh giới DST

Tumbling 5 phút trong ví dụ là khoảng thời gian có **độ dài tuyệt đối 300 giây**, căn theo epoch UTC. Để hiển thị bằng giờ Việt Nam:

```java
import java.time.ZoneId;
import java.time.Instant;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant start = Instant.parse("2026-11-29T10:00:00Z");
System.out.println(start.atZone(zone));
// 2026-11-29T17:00+07:00[Asia/Ho_Chi_Minh]
```

**Chuyển timezone để hiển thị** khác **thay mốc căn chỉnh cửa sổ**. Khi tính lịch báo cáo theo giờ địa phương, origin/offset cần được thiết kế nhất quán với mục tiêu.

### Cửa sổ “một ngày địa phương” không phải lúc nào cũng 86.400 giây

Nếu yêu cầu mỗi cửa sổ là **một ngày lịch trong một ZoneId có daylight saving time (DST)**, ngày chuyển giờ có thể dài 23 hoặc 25 giờ. Không chia epoch thành các khoảng cố định 86.400 giây rồi gọi đó là “một ngày địa phương” ở mọi khu vực.

Đối với **calendar tumbling windows** theo ngày:

```text
windowStart = LocalDate.atStartOfDay(zone).toInstant()
windowEnd   = LocalDate.plusDays(1).atStartOfDay(zone).toInstant()
```

Cần xác định ngày từ `eventTime.atZone(zone).toLocalDate()`, và quy tắc timezone lịch sử của hệ thống. `Asia/Ho_Chi_Minh` không phải ví dụ về DST hiện tại, nhưng bài toán thiết kế phải đúng khi mở rộng sang các zone có DST.

### Timezone mặc định của máy không được làm đổi dữ liệu

Không dùng `ZoneId.systemDefault()` nếu báo cáo đã chốt zone nghiệp vụ. Hai worker ở hai máy có timezone mặc định khác nhau có thể gán cùng event sang hai ngày khác nhau, nhất là khi dùng cửa sổ theo ngày/giờ địa phương.

## 18. Trạng thái, giới hạn bộ nhớ và backpressure

Một cửa sổ 5 phút không có nghĩa hệ thống luôn chỉ giữ đúng một cửa sổ. Với event-time và lateness, đồng thời có thể cần giữ:

- Các cửa sổ đang nhận event mới.
- Các cửa sổ đã phát kết quả on-time nhưng còn chấp nhận late events.
- State theo **mỗi khóa** `customerId`, không chỉ một tổng chung.
- Metadata dedup/version và các bảng lookup nếu có.

Về mức độ tăng trưởng, state cơ bản cho aggregate khoảng:

\[
O(\text{số cặp }(\text{windowStart},\text{customerId})\text{ còn hoạt động}).
\]

Nếu có một triệu khách hàng phân biệt và cần giữ 12 cửa sổ, số entry có thể rất lớn dù mỗi entry chỉ chứa `(sum,count)`. TTL, hạn mức state, disk-backed state/spill và backpressure cần được thiết kế theo dữ liệu thực.

### Mẹo kiểm soát tài nguyên

| Tài nguyên | Biện pháp |
|---|---|
| Số window active | Watermark, allowed lateness, cleanup timer và chính sách khóa sổ |
| Số khóa trong window | Đo cardinality, chọn aggregation state tối thiểu, cân nhắc state store |
| Memory/heap | Không `collect(toList())` vô hạn; giới hạn buffer và queue |
| CPU | Partial aggregation, phép cập nhật `O(1)` trung bình theo key, tránh sort toàn bộ |
| Sink writes | Batch/upsert/changelog có giới hạn, không phát snapshot mỗi event nếu không cần |
| Backpressure | Giảm tốc upstream khi state/sink/queue bão hòa, không tạo pending vô hạn |
| Partition skew | Theo dõi khóa nóng, partition strategy và khả năng merge nhiều cấp |
| Checkpoint | Đo thời gian/số byte state; không giữ metadata hết hạn nếu không cần |

**Lọc dữ liệu sai hoặc xóa state quá sớm không phải tối ưu hiệu năng hợp lệ** nếu làm thay đổi cam kết về độ đầy đủ của báo cáo.

## 19. Chất lượng dữ liệu, lỗi và khôi phục

Những lỗi thường gặp:

| Tình huống | Sai lệch có thể xảy ra | Quy tắc xử lý |
|---|---|---|
| Timestamp thiếu `Z` hoặc offset | Gán sai cửa sổ do timezone ngầm định | Parse theo schema rõ; reject/quarantine khi không xác định |
| Timestamp ngoài miền cho phép | Tạo window quá xa quá khứ/tương lai, giữ state vô hạn | Quy định khoảng giá trị hợp lệ và side output |
| Dòng sai amount/status | Làm tổng hoặc count không đúng | Validate trước filter và aggregate |
| Bản sao `eventId` | `COUNT/SUM` bị nhân đôi | Dedup theo ID/version, phạm vi và TTL đúng |
| Cửa sổ bị định nghĩa `[start,end]` | Event tại ranh giới bị đếm hai lần | Dùng khoảng `[start,end)` |
| Hai worker dùng origin khác | Một event thuộc hai khóa window khác nhau | Cố định window spec/version toàn job |
| Watermark tiến quá sớm | Event hợp lệ bị coi late và loại | Đo late-rate, cấu hình độ trễ, side output |
| Bản sửa đổi eventTime | Giữ đóng góp ở cửa sổ cũ | Retract old key, add new key |
| Sink append nhiều snapshot | Consumer cộng trùng snapshot | Upsert/changelog có version |
| Task retry sau checkpoint lỗi | Partial bị cộng nhiều lần | Idempotent merge/commit, attempt ID |
| State bị xóa trước khi sửa đến | Không thể rút đóng góp cũ | TTL/replay horizon hoặc backfill |
| Không có input event trong window | Không xuất hàng 0 dù consumer mong đợi | Tạo lịch window rồi left join theo contract |

### Khôi phục không chỉ là khôi phục `Map`

Đối với streaming, cần trạng thái nhóm, dedup/version, watermark/timers, tiến độ đọc và trạng thái sink nhất quán. Nếu sink đã nhận tổng `50` nhưng worker lỗi trước checkpoint, replay có thể cập nhật lại. Một output snapshot theo `(windowStart,customerId)` với version/idempotency thường an toàn hơn việc cộng delta không có khóa giao dịch.

Với batch, khi viết kết quả theo kỳ, có thể ghi staging theo `jobId` và chỉ publish khi mọi partition hoàn tất, các số liệu đối soát khớp. Không coi một phần kết quả của cửa sổ là **final** chỉ vì worker đã kết thúc một chunk.

## 20. Kiểm chứng tính đúng của tumbling window

### Bất biến cốt lõi

1. Với timestamp hợp lệ `t`, luôn có đúng một cửa sổ `W` sao cho `W.start <= t < W.end`.
2. `W.end - W.start = D` đối với tumbling window **theo thời lượng cố định**.
3. Hai cửa sổ liên tiếp có `end(W_i) = start(W_{i+1})`, không chồng lấn và không có khoảng trống.
4. Mọi record hợp lệ và đủ điều kiện được gán vào đúng một nhóm `(windowStart,key)` khi không có dedup/update phức tạp.
5. Tổng `group.count` bằng số event đủ điều kiện trong input sau validation/dedup.
6. Tổng `group.sum` bằng tổng amount của tất cả event đóng góp, không nhân đôi và không bỏ sót.
7. Cùng snapshot, cùng origin/zone/filter, kết quả phải như nhau khi đổi thứ tự input hoặc chia partition, với phép tổng hợp giao hoán như `SUM/COUNT` chính xác.
8. Nếu có update/retract, state hiện hành phải bằng phép **rebuild từ các bản ghi hiện hành**, không chỉ bằng tổng mọi message CDC từng đến.

### Các trường hợp kiểm thử nên có

| Ca | Dữ liệu | Kỳ vọng |
|---|---|---|
| Đúng `start` | `10:00:00.000` | Thuộc `[10:00,10:05)` |
| Ngay trước `end` | `10:04:59.999` | Vẫn thuộc cửa sổ đầu |
| Đúng `end` | `10:05:00.000` | Thuộc cửa sổ tiếp theo |
| Trước epoch | `1969-12-31T23:59:59Z` | `Math.floorDiv` gán `[23:55,00:00)` |
| Input rỗng | `[]` | Map rỗng; không có nhóm giả |
| Một khách có event ở nhiều window | `10:04` và `10:05` | Hai nhóm theo thời gian, không cộng chung |
| Hai khách cùng window | `c-01`, `c-02` | Hai nhóm, không gộp sai khóa |
| Event arrival không theo event time | `10:05` đến trước `10:03` | Kết quả batch vẫn theo event time |
| Event `PENDING` | Timestamp hợp lệ, amount lớn | Không góp `SUM/COUNT PAID` |
| Status hoặc amount sai | `null`, precision/scale sai | Theo hợp đồng: reject/quarantine |
| Cùng event ID phát lại | Cùng timestamp/payload | Chỉ đếm một lần khi yêu cầu dedup |
| Event trễ trước khi cleanup | Window đã phát on-time | Update/retraction theo policy |
| Event trễ sau cleanup | Window đã khóa | Side output/backfill/drop có metric |
| Revision đổi eventTime | Chuyển từ 10:04 sang 10:06 | Trừ old window, cộng new window |
| Đổi chunk/partition | Cùng dataset, nhiều cách chia | Partial + merge bằng direct |
| Đổi timezone mặc định worker | Máy UTC/VN | Kết quả không đổi nếu rule cố định |
| Replay sau lỗi sink/checkpoint | Cùng window snapshot phát lại | Không cộng trùng kết quả |

### Kiểm thử nhiều cấu hình thay vì một ví dụ

Tạo bộ event có timestamp quanh nhiều ranh giới, kể cả trước epoch. Với cùng `D` và origin, thử:

```text
direct(allEvents)
    ==
merge(partial(chunk1), partial(chunk2), ..., partial(chunkN))
```

trên nhiều cách chia chunk và thứ tự hoàn thành khác nhau. Khi tất cả event là append-only và amount kiểu `BigDecimal` chính xác, bất biến nên đúng. Nếu thuật toán dùng “giữ event đến đầu tiên” hoặc tính theo processing time, phải điều chỉnh tính chất kiểm thử vì thứ tự xử lý có thể có ý nghĩa.

**Không chỉ so tổng USD toàn cục.** Hai cửa sổ có thể cùng sai ngược chiều khiến tổng chung vẫn đúng. Phải so theo **windowStart, windowEnd, customerId, SUM, COUNT**, cộng với số event rejected/late/duplicate.

## 21. Quy trình thiết kế một pipeline tumbling window

1. **Xác định mục tiêu:** thống kê theo thời điểm nghiệp vụ, theo thời điểm nhận hay thời điểm xử lý?
2. **Chốt window spec:** độ dài `D`, origin/alignment, timezone hoặc calendar semantics, khoảng nửa mở và version của quy tắc.
3. **Chốt khóa và tập ứng viên:** loại sự kiện, khóa ID/dedup, status filter, dữ liệu tham chiếu và cardinality join.
4. **Chọn state:** `(sum,count)` hoặc cấu trúc khác; xác định khi nào cần danh sách event/version để xử lý correction.
5. **Chọn chiến lược công bố:** phát on-time, late updates, final-only, output snapshot/changelog và khóa/phiên bản sink.
6. **Thiết kế watermark:** điều kiện tiến độ, idle partition, allowed lateness, cleanup/TTL, side output/backfill.
7. **Chọn mức song song:** partial theo `(window,key)`, merge toàn cục, keyed owner khi state cần cập nhật và checkpoint.
8. **Đặt tài nguyên:** giới hạn memory/state/queue, backpressure, rate limit, spill khi cần và thời gian lưu.
9. **Xác lập đối soát:** số event đã đọc, hợp lệ, bị loại, trùng, quá hạn, nhóm và số liệu; thử ranh giới cửa sổ.
10. **Thử replay và sửa dữ liệu:** cập nhật event time/amount, retry/duplicate, checkpoint và công bố lại phiên bản kết quả.

Kết quả thiết kế nên có một **window specification**, sơ đồ pipeline, schema state/sink, bảng chính sách late events và một bộ test ranh giới đủ để các worker và các lần chạy dùng đúng cùng một định nghĩa cửa sổ.

## 22. Bài tập vận dụng

**Bài 1 — Gán cửa sổ.** Cửa sổ 5 phút căn theo 10:00 UTC. Hãy phân bucket cho các timestamp `09:59:59.999`, `10:00:00`, `10:04:59.999`, `10:05:00`, `10:09:59` và `10:10:00`. Giải thích vì sao không dùng khoảng đóng `[start,end]` cho cả hai phía.

**Bài 2 — Java 17.** Thay `WINDOW_SECONDS=300` bằng 900 giây, tính lại đáp án của `TumblingWindowExample`. Tạo thêm event `2026-11-29T09:45:00Z` và kiểm tra cách gán bucket. So giữa direct aggregate và merge từ ba chunk.

**Bài 3 — Lọc và dedup.** Có ba message cùng `eventId=e-01` được phát lại trong các lần retry nhưng chỉ một payment thật, đồng thời một message `PENDING` có amount không hợp lệ. Thiết kế thứ tự validation, dedup và filter để vừa không đếm tiền trùng vừa không che lỗi nguồn.

**Bài 4 — Watermark.** Với cửa sổ `[10:00,10:05)` và `allowedLateness=2 phút`, hãy mô tả phản ứng khi watermark lần lượt là 10:04, 10:05:30, 10:06:59 và 10:07:00. Nếu event time 10:04 đến sau mốc cuối, sink cần xử lý thế nào theo một trong các policy đã chọn?

**Bài 5 — Cập nhật event time.** Payment `p-01` đã được tính ở 10:04 với amount 100.00; revision mới xác định event time 10:05:01 và amount 90.00. Hãy nêu mọi delta theo `(windowStart,customerId)`, yêu cầu before image/version và cách xử lý nếu cửa sổ cũ đã bị dọn.

**Bài 6 — Phân tán và tài nguyên.** Ba worker nhận các sự kiện của cùng một khách nhưng ở nhiều partition. Hãy thiết kế local aggregation, merge theo window key, chống partial retry và watermark toàn cụm. Tính số state key tối đa có thể gặp nếu có 100.000 khách và giữ đồng thời 10 cửa sổ.

**Bài 7 — SQL và timezone.** Viết truy vấn cho cửa sổ 15 phút theo `event_time` kiểu `timestamptz`, rồi xuất nhãn thời gian `Asia/Ho_Chi_Minh`. Giải thích vì sao một ngày lịch trong một vùng có DST không nên mặc nhiên được tính bằng 86.400 giây.

**Bài 8 — Kiểm chứng cuối kỳ.** Một batch đọc 1.000 dòng, gồm 900 `PAID`, 80 `PENDING` và 20 bản lỗi validation. Sau dedup, còn 890 sự kiện `PAID` duy nhất. Hãy viết phương trình đối soát qua validation/dedup/filter và phân biệt số event đọc, số payment được đếm và số nhóm/window xuất ra.

### Ghi nhớ

**Tumbling window chia trục thời gian thành các khoảng cố định, không chồng lấn và gán mỗi event vào đúng một cửa sổ theo timestamp đã chọn.** Muốn có kết quả đúng, phải thống nhất `[start,end)`, độ dài, origin, event time/processing time, khóa nhóm và quy tắc dedup. Trong batch có thể đối soát với phép tính toàn nguồn; trong streaming còn cần watermark, chính sách dữ liệu đến muộn, state TTL, retraction, checkpoint và sink có version. Khi chạy song song hoặc phân tán, chỉ merge các partial có cùng định nghĩa cửa sổ và cùng khóa, đồng thời bảo vệ kết quả khỏi replay và đếm trùng.

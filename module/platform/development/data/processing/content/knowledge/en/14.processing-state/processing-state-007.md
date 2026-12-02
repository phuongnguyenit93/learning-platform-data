# Giới hạn bộ nhớ khi số khóa hoặc dữ liệu chờ tăng

Một pipeline xử lý sự kiện có thể chạy ổn khi thử với 1.000 bản ghi nhưng hết bộ nhớ sau vài ngày vận hành, dù mỗi sự kiện rất nhỏ. Nguyên nhân không nhất thiết là đoạn mã bị “rò rỉ” theo nghĩa quên giải phóng đối tượng: hệ thống có thể **cố ý giữ ngày càng nhiều khóa nhóm, ID chống trùng, bản ghi đang đợi join hoặc hàng đợi chưa được xử lý**. Nếu không có giới hạn và chính sách vòng đời, những cấu trúc trạng thái hợp lệ về mặt chức năng vẫn có thể tăng đến khi JVM gặp `OutOfMemoryError`.

Ví dụ, `Map<GroupKey, Statistics>` phục vụ tổng hợp doanh thu cần một mục cho mỗi nhóm đang hoạt động. Nếu ngày báo cáo và phân khúc cố định, số nhóm có thể nhỏ; nhưng nếu khóa nhóm chứa `eventId` gần như duy nhất, số mục có thể tăng theo số sự kiện. Tương tự, khi nguồn gửi 20.000 sự kiện/giây và bước xử lý tiếp theo chỉ làm được 15.000 sự kiện/giây, hàng đợi có thể tăng thêm khoảng **5.000 sự kiện mỗi giây** nếu không điều tiết tải.

Bài thuộc chương **Trạng thái xử lý** của module **DATA_PROCESSING**. Ta sẽ thiết kế **ngân sách bộ nhớ**, giới hạn số khóa và dữ liệu chờ, áp dụng backpressure, TTL, watermark, spill, checkpoint, phục hồi và kiểm chứng trong các pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng **Java Collections và Stream API**. Phạm vi bao gồm batch, streaming và xử lý phân tán.

## 1. Phân biệt các loại bộ nhớ đang tiêu thụ

Không phải mọi đối tượng còn sống trên heap đều thuộc cùng một loại trạng thái.

| Loại dữ liệu giữ lại | Ví dụ | Vì sao tăng? | Vòng đời hợp lý |
| --- | --- | --- | --- |
| **Trạng thái theo khóa** (*keyed state*) | `Map<(tenant, window, segment), SumCount>` | Nhiều khóa duy nhất, nhiều cửa sổ hoạt động | Kết thúc cửa sổ, checkpoint, spill/partition, giải phóng theo điều kiện |
| **Trạng thái chống trùng** | `Set<eventId>` hoặc key-store | ID mới liên tục xuất hiện | Giữ theo phạm vi phát lại/retention được công bố, sau đó dọn đúng chính sách |
| **Dữ liệu chờ join** | Thanh toán đợi bản ghi khách hàng; bản ghi R đợi L | Hai nguồn đến lệch, bên tham chiếu chậm | Khớp thành công, timeout, watermark, bù từ raw hoặc cách ly |
| **Hàng đợi chờ xử lý** | `ArrayDeque<Event>`, `BlockingQueue<Event>` | Nguồn nhanh hơn consumer hoặc sink chậm | Có sức chứa hữu hạn và backpressure |
| **Buffer đọc/ghi** | Batch input, serialization, network buffer | Đọc trước quá nhiều, ghi sink không kịp | Kích thước hữu hạn, trả quyền khi đã ghi/ack |
| **Dữ liệu trung gian** | `groupingBy`, `sorted`, `distinct`, `collect(toList())` | Phép toán cần lưu phần tử/khóa | Chỉ dùng khi tập hữu hạn vừa RAM hoặc chuyển sang external/distributed processing |
| **Retry và dead-letter pending** | Hàng đợi sự kiện chờ thử lại | Lỗi hạ tầng kéo dài, timeout liên tục | Giới hạn, bền vững hóa, theo dõi số lần/thời hạn |
| **Metadata/checkpoint** | Offset, snapshot version, file manifest | Nhiều partition/task/window | Bảo trì theo phiên bản và thời hạn phục hồi |

Sơ đồ luồng dữ liệu minh họa:

```mermaid
flowchart LR
    A["Nguồn liên tục"] --> B["Hàng đợi có giới hạn"]
    B --> C["Chuẩn hóa, lọc, chống trùng"]
    C --> D["Join / chờ tham chiếu"]
    D --> E["State theo khóa và cửa sổ"]
    E --> F["Ghi kết quả idempotent"]
    E -. "Spill hoặc state store" .-> S["Đĩa / durable state"]
    B -. "Backpressure" .-> A
    D -. "Chờ có thời hạn" .-> T["Pending store / timeout"]
    F -. "Checkpoint / commit" .-> K["Tiến độ nguồn"]
```

Một `HashMap` lớn có thể vừa là thuật toán tổng hợp đúng, vừa là lựa chọn vận hành nguy hiểm. **Bài toán giới hạn bộ nhớ** không thể giải chỉ bằng `System.gc()`: phải giới hạn **số phần tử còn phải giữ** hoặc chuyển chúng sang nơi lưu có vòng đời rõ ràng.

### 1.1. Ba câu hỏi trước khi giữ một trạng thái

1. **Giữ để làm gì?** Chống trùng, tính tổng, đợi join, phục hồi, hay chỉ tối ưu hiệu năng?
2. **Khi nào có thể bỏ hoặc thu gọn mà vẫn đúng?** Theo kết thúc snapshot, watermark, TTL nghiệp vụ, commit output, hoặc chuyển sang lưu bền vững?
3. **Nếu không thể giữ hết trong RAM thì sao?** Dừng nhận và backpressure, spill ra đĩa, phân vùng, lưu state ngoài heap, hoặc thay đổi hợp đồng tính toán có kiểm soát?

Đừng đặt `Map.clear()` theo chu kỳ chỉ vì memory tăng; việc xóa không kèm quy tắc có thể biến một phép tổng đúng thành kết quả mất dữ liệu hoặc đếm trùng.

## 2. Ước lượng ngân sách bộ nhớ trước khi triển khai

Một giới hạn chỉ có ý nghĩa khi gắn với **số khóa**, **kích thước mỗi mục** và **dữ liệu chờ**. Ước lượng ban đầu:

```text
M_state   ≈ activeKeys × avgBytesPerKeyAndState
M_queue   ≈ queuedRecords × avgBytesPerQueuedRecord
M_pending ≈ pendingJoins × avgBytesPerPendingJoin

M_heap ≈ M_state + M_queue + M_pending
         + buffers + serialization + runtime + headroom
```

Đây là mô hình **định hướng**, không phải phép đo chính xác của JVM. Mỗi `HashMap.Entry`, đối tượng, `String`, `BigDecimal`, `HashSet` và buffer có overhead; `avgBytes` chịu ảnh hưởng của JDK, layout object, nén tham chiếu, allocator, GC, phân bố độ dài chuỗi, cách serialize và số lượng trường.

Ví dụ giả định, nếu có **2 triệu khóa đang hoạt động**, trung bình **300 byte/khóa** thì riêng state là khoảng **600 MB** (đơn vị thập phân) trước khi tính hàng đợi, buffer, object tạm và khoảng trống cho GC. Nếu mỗi hàng đợi giữ **100.000 bản ghi**, trung bình 1 KB/bản ghi, cần thêm khoảng **100 MB**. Các con số chỉ để lập ngân sách; phải đo bằng profiler, heap histogram, metric thực tế và kiểm thử tải với phân bố dữ liệu gần sản xuất.

### 2.1. Tốc độ tăng của hàng đợi

Nếu nguồn tạo ra `λ` sự kiện/giây và consumer xử lý được `μ` sự kiện/giây, trong khoảng ổn định mà `λ > μ`:

```text
backlogGrowthPerSecond ≈ λ - μ
backlogAfterT ≈ initialBacklog + (λ - μ) × T
```

Ví dụ `λ=20.000`, `μ=15.000`, sau 60 giây hàng đợi tăng thêm khoảng **300.000 bản ghi** nếu nguồn tiếp tục cấp dữ liệu và không có backpressure. Với 500 byte/bản ghi, phần payload và object đại diện đã có thể tốn khoảng **150 MB** theo ước lượng thô.

**Backpressure** giúp giới hạn lượng dữ liệu *đang nằm trong bộ nhớ của đoạn pipeline*, nhưng bản ghi có thể chuyển sang **backlog ở broker hoặc storage**. Nó **không làm cho nhu cầu xử lý biến mất**, và không tự giải quyết bài toán công suất `μ < λ` kéo dài. Hệ thống vẫn phải theo dõi độ trễ, tăng năng lực hoặc giảm tốc nguồn theo cơ chế đã cam kết.

### 2.2. Mật độ khóa (*key cardinality*) quan trọng hơn số bản ghi ở một số phép toán

| Khóa nhóm | 1 triệu sự kiện giả định | Số nhóm tiềm năng | Nguy cơ |
| --- | ---: | ---: | --- |
| `segment` có 5 loại | 1.000.000 | Tối đa 5 | Nhỏ nếu mỗi accumulator cố định |
| `(businessDay, segment)` | 1.000.000 | Phụ thuộc số ngày đang mở | Tăng theo retention/window |
| `customerId` | 1.000.000 | Tối đa 1 triệu | Map theo khách có thể rất lớn |
| `eventId` gần như duy nhất | 1.000.000 | Gần 1 triệu | Gom nhóm không giảm dữ liệu |
| `(customerId, windowStart)` | 1.000.000 | Phụ thuộc khách × số cửa sổ | Bùng nổ state khi cửa sổ chồng nhau |

Không nên đưa một thuộc tính có độ biến thiên gần như không giới hạn vào `GroupKey` nếu chỉ số không thực sự cần phân biệt theo thuộc tính đó. Ngược lại, **không được xóa bớt thành phần khóa cần thiết** (như `tenantId`) để giảm RAM, vì điều đó có thể gộp nhầm dữ liệu hai tenant.

## 3. Giới hạn queue: backpressure khác bỏ bản ghi

Một `ArrayDeque` không tự giới hạn số phần tử khi ta liên tục `add`. `ArrayBlockingQueue` có sức chứa cố định và phân biệt được các tình huống:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

BlockingQueue<String> queue = new ArrayBlockingQueue<>(100);

// Trả false nếu queue đã đầy: người gọi phải xử lý trường hợp đó.
boolean accepted = queue.offer("event-001");

// Chờ có thời hạn khi queue đầy; không tự làm mất dữ liệu.
boolean acceptedWithTimeout =
    queue.offer("event-002", 500, TimeUnit.MILLISECONDS);
```

**`offer` trả `false` không có nghĩa dữ liệu nguồn đã được lưu ở nơi an toàn.** Khi queue đầy, tầng thu thập phải thực hiện một trong những cách có hợp đồng:

- **Tạm dừng hoặc làm chậm đọc** từ nguồn có khả năng giữ backlog, ví dụ chỉ xác nhận offset sau khi xử lý/ghi bền vững thành công.
- **Chờ có giới hạn**, kèm timeout và giám sát độ trễ; sau timeout báo tình trạng quá tải hoặc chuyển sang cơ chế bền vững.
- **Ghi bền vững vào hàng đợi hoặc log** trước khi trả lời nguồn đã nhận thành công.
- **Từ chối có thông báo để nguồn retry**, nếu giao thức và thỏa thuận cho phép.
- **Loại có chủ đích** chỉ với dữ liệu *thật sự được phép mất*, có metric và lý do; không âm thầm bỏ sự kiện tài chính quan trọng.

Một lỗi phổ biến:

```java
// Sai: queue đầy thì bản ghi biến mất mà caller không biết.
queue.offer(event);
```

Khi không kiểm tra kết quả của `offer`, một hệ thống có thể báo “nhận đủ 100% sự kiện” dù queue đã từ chối nhiều bản ghi. Cũng cần nhớ `put` chặn vô hạn khi queue đầy nếu không có cơ chế timeout/hủy luồng; điều này có thể gây deadlock hoặc shutdown khó kiểm soát nếu thiết kế luồng sai.

## 4. State theo khóa: tại sao không được chỉ “xóa khóa cũ”

Một ứng dụng tổng hợp có thể dùng:

```java
Map<GroupKey, Stats> states = new HashMap<>();
for (Event event : events) {
    states.computeIfAbsent(event.groupKey(), ignored -> new Stats())
          .add(event);
}
```

Nếu input là một `List` hữu hạn và số khóa vừa RAM, đây là cách đơn giản. Nhưng với stream liên tục, hàng triệu khách hoặc số cửa sổ không giới hạn, map có thể tăng mãi. Cách `states.clear()` sau mỗi 10.000 sự kiện là **sai** nếu kết quả của cùng khóa có thể xuất hiện ở các đoạn sau: tổng cho khóa đó sẽ bị reset.

Các chiến lược có tính đúng khác nhau:

| Cơ chế | Tiết kiệm RAM theo cách nào? | Điều kiện để không sai |
| --- | --- | --- |
| **Partial aggregation + merge** | Ghi tổng từng đoạn ra file/state store, giải phóng map của đoạn | Mọi partial được hợp nhất đúng một lần theo khóa |
| **External sort/group** | Sort theo khóa ngoài RAM, duyệt một nhóm/lần | Đầu vào hữu hạn hoặc partition/cửa sổ được chốt |
| **Partitioned state** | Chia khóa sang nhiều worker/partition | Cùng khóa được phối hợp đúng, có giới hạn/skew handling |
| **Spill sang disk** | Di chuyển bớt trạng thái RAM sang file hoặc state backend | Khi khóa trở lại phải đọc/merge đúng state đã spill |
| **TTL / eviction có chủ đích** | Dọn khóa không còn cần theo thời hạn | Dữ liệu muộn/retry có chính sách, output đã chốt và checkpoint nhất quán |
| **State store ngoài heap** | Đặt phần lớn khóa/value trên disk, cache RAM giới hạn | Backend chịu được I/O, snapshot/recovery được kiểm chứng |
| **Approximate data structures** | Giảm RAM cho distinct/quantile | Nghiệp vụ chấp nhận sai số và công bố ước lượng |

**Eviction bằng LRU hoặc số phần tử tối đa chỉ là chính sách bộ nhớ, không phải bằng chứng nhóm đã hoàn tất.** Nếu loại một `GroupKey` khỏi RAM, phải có bản partial bền vững hoặc trạng thái khác đủ để tiếp tục tính đúng, trừ khi hợp đồng cho phép loại đóng góp đó.

### 4.1. Partial aggregation: gộp các bản ghi cục bộ nhưng không mất dữ liệu

Giả sử hai lô có cùng khóa `(2026-11-29, VIP)`:

```text
Lô 1: count=2, sum=300.000 VND
Lô 2: count=3, sum=175.000 VND

Tổng cuối: count=2+3=5
           sum=300.000+175.000=475.000 VND
```

Với `count/sum/min/max`, có thể kết hợp trạng thái từng phần. Với `average`, phải giữ **`(sum,count)`** rồi mới chia; không cộng hoặc lấy trung bình đơn giản của các `average` đã làm tròn. Với `countDistinct` chính xác, phải hợp nhất **tập ID khách**, không được cộng hai số distinct nếu cùng khách xuất hiện ở hai phần. Với `median/percentile`, cần thuật toán/state tương ứng.

Nếu partial bị ghi lại sau retry, **cộng cả hai bản sao** vẫn làm sai kết quả. Mỗi partial nên có khóa định danh/version/attempt và cơ chế commit hoặc idempotency theo thiết kế.

### 4.2. TTL và thời gian không hoạt động

TTL thường được hiểu là thời gian tồn tại của một trạng thái. Nhưng “đủ lâu” phụ thuộc loại state:

- Với **khóa chống trùng**, TTL phải xét khoảng thời gian nguồn có thể phát lại cùng `eventId`. Nếu xóa trước khi replay kết thúc, sự kiện có thể được tính lại.
- Với **cửa sổ event time**, dọn state phải xét watermark, allowed lateness, đường xử lý dữ liệu đến sau và chính sách chốt kết quả.
- Với **join chờ tham chiếu**, TTL phải xét độ trễ của nguồn còn lại và điều kiện phát `LEFT_ONLY`/quarantine.
- Với **thống kê theo khách không giới hạn thời gian**, TTL theo một giờ có thể **làm mất lịch sử**; phải persist state hoặc định nghĩa lại phép đo theo cửa sổ.

**TTL không tự đảm bảo tính đúng.** Một số engine dùng TTL dựa trên **processing time**, một số cơ chế chốt cửa sổ dùng **event time/watermark**. Không được nhầm hai loại đồng hồ khi diễn giải bản ghi bị dọn.

## 5. Ví dụ Java 17: giới hạn hàng đợi và số khóa hoạt động bằng spill

Ví dụ sau minh họa một pipeline **batch hữu hạn** để dễ thấy dòng dữ liệu; cùng ý tưởng bounding có thể áp dụng cho một đoạn đã chốt của stream. Chương trình:

1. Đọc một file TSV mẫu **theo dòng**, không nạp toàn bộ file vào một `List` để xử lý.
2. Giữ tối đa **3 bản ghi chờ** trong `ArrayDeque`.
3. Chuẩn hóa `status`, `amountVnd`, `eventTime`; tạo khóa nhóm `(businessDay, tenantId, segment)`.
4. Tính `count/sum` cho tối đa **2 khóa đang hoạt động**. Khi khóa thứ ba xuất hiện, ghi một partial của khóa cũ ra **file spill**, rồi mới bỏ khỏi RAM.
5. Ghi bản ghi lỗi vào một file cách ly riêng, đếm bản ghi `CANCELLED` như **hợp lệ nhưng không thuộc doanh thu**.
6. Sau khi xử lý xong, đọc lại các partial và **hợp nhất theo khóa**, kiểm chứng số lượng và tổng tiền.

Đây là ví dụ cho **nguyên tắc bounded hot state và durable spill**, không phải triển khai checkpoint/exactly-once hoàn chỉnh. Phần hợp nhất cuối dùng một `TreeMap` trong RAM vì demo chỉ có ba nhóm; nếu số nhóm cuối rất lớn, phải thay bằng **external merge/grouping theo khóa hoặc backend có spill**, nếu không vấn đề bộ nhớ chỉ chuyển từ giai đoạn đầu sang giai đoạn cuối.

### Dữ liệu mẫu

Các bản ghi đều thuộc tenant `T1`. Tổng cộng **12 lượt nhận** gồm **10 giao dịch PAID hợp lệ**, **1 giao dịch CANCELLED hợp lệ** và **1 bản ghi sai số tiền**. Ví dụ giả định `eventId` đã được kiểm tra duy nhất ở tầng trước; **chương trình này không có state chống trùng**. Nếu đưa bản ghi gửi lại vào ví dụ, nó sẽ được tính như bản ghi độc lập; trong production phải thêm bước dedup bền vững theo hợp đồng.

Ba nhóm doanh thu dự kiến:

| `businessDay` | `tenantId` | `segment` | Giao dịch được tính | Count | Sum (VND) |
| --- | --- | --- | --- | ---: | ---: |
| 2026-11-28 | T1 | NEW | A2, A7, A11 | 3 | 225 |
| 2026-11-29 | T1 | NEW | A5, A10 | 2 | 225 |
| 2026-11-29 | T1 | VIP | A1, A3, A6, A8, A12 | 5 | 400 |

**Tổng: 10 giao dịch, 850 VND**. Các bản ghi của cùng một nhóm xuất hiện ở nhiều vị trí khác nhau, buộc chương trình phải **spill rồi merge** chứ không thể coi nhóm là đã kết thúc khi một khóa khác xuất hiện.

### Mã nguồn minh họa Java 17

Lưu ví dụ sau thành `BoundedProcessingStateDemo.java` khi thực hành:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayDeque;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Stream;

public class BoundedProcessingStateDemo {
    static final int MAX_PENDING = 3;
    static final int MAX_ACTIVE_GROUPS = 2;
    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    record Raw(long lineNumber, String text) {
        String sourceRef() { return "input.tsv#" + lineNumber; }
    }

    record GroupKey(LocalDate day, String tenant, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int c = day.compareTo(other.day);
            if (c != 0) return c;
            c = tenant.compareTo(other.tenant);
            return c != 0 ? c : segment.compareTo(other.segment);
        }
    }

    record Event(String eventId, String status,
                 GroupKey group, BigDecimal amountVnd) {}

    static final class Partial {
        long count;
        BigDecimal sum = BigDecimal.ZERO;

        void add(BigDecimal amount) {
            count++;
            sum = sum.add(amount);
        }
        void merge(Partial other) {
            count += other.count;
            sum = sum.add(other.sum);
        }
    }

    static final class Metrics {
        long received;
        long accepted;
        long included;
        long excluded;
        long rejected;
        long partialRows;
        long evictions;
        int peakPending;
        int peakActiveGroups;
        BigDecimal inputIncludedAmount = BigDecimal.ZERO;
    }

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) { super(code); }
    }

    static String required(String value, String reasonCode) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(reasonCode);
        }
        return value.trim();
    }

    // Input TSV: eventId, tenant, segment, status, amountVnd, eventTime.
    static Event normalize(Raw raw) {
        String[] f = raw.text().split("\t", -1);
        if (f.length != 6) {
            throw new DataProblem("INVALID_COLUMN_COUNT");
        }
        String id = required(f[0], "MISSING_EVENT_ID");
        String tenant = required(f[1], "MISSING_TENANT");
        String segment = required(f[2], "MISSING_SEGMENT")
            .toUpperCase(Locale.ROOT);
        if (!segment.equals("NEW") && !segment.equals("VIP")) {
            throw new DataProblem("INVALID_SEGMENT");
        }
        String status = required(f[3], "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }
        String amountText = required(f[4], "MISSING_AMOUNT");
        if (!amountText.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(amountText);

        Instant eventTime;
        try {
            eventTime = OffsetDateTime.parse(
                required(f[5], "MISSING_EVENT_TIME")).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }

        GroupKey key = new GroupKey(
            eventTime.atZone(BUSINESS_ZONE).toLocalDate(),
            tenant, segment);
        return new Event(id, status, key, amount);
    }

    static void writePartial(
            GroupKey key, Partial state,
            BufferedWriter spill, Metrics m) throws IOException {
        spill.write(key.day() + "\t" + key.tenant() + "\t"
            + key.segment() + "\t" + state.count + "\t"
            + state.sum.toPlainString());
        spill.newLine();
        m.partialRows++;
    }

    static void processOne(
            Raw raw,
            LinkedHashMap<GroupKey, Partial> active,
            BufferedWriter spill,
            BufferedWriter quarantine,
            Metrics m) throws IOException {
        m.received++;
        Event event;
        try {
            event = normalize(raw);
        } catch (DataProblem ex) {
            m.rejected++;
            // Raw được giữ trong input snapshot; log lỗi chỉ lưu vị trí và mã.
            quarantine.write(raw.sourceRef() + "\t" + ex.getMessage());
            quarantine.newLine();
            return;
        }
        m.accepted++;
        if (!event.status().equals("PAID")) {
            m.excluded++;
            return;
        }
        m.included++;
        m.inputIncludedAmount =
            m.inputIncludedAmount.add(event.amountVnd());

        Partial accumulator = active.get(event.group());
        if (accumulator == null) {
            if (active.size() == MAX_ACTIVE_GROUPS) {
                Iterator<Map.Entry<GroupKey, Partial>> iterator =
                    active.entrySet().iterator();
                Map.Entry<GroupKey, Partial> oldest = iterator.next();
                // Ghi partial trước khi loại state khỏi bộ nhớ.
                writePartial(oldest.getKey(), oldest.getValue(), spill, m);
                iterator.remove();
                m.evictions++;
            }
            accumulator = new Partial();
            active.put(event.group(), accumulator);
        }
        accumulator.add(event.amountVnd());
        m.peakActiveGroups = Math.max(m.peakActiveGroups, active.size());
    }

    static void drainOne(
            ArrayDeque<Raw> pending,
            LinkedHashMap<GroupKey, Partial> active,
            BufferedWriter spill,
            BufferedWriter quarantine,
            Metrics m) throws IOException {
        processOne(pending.removeFirst(), active, spill, quarantine, m);
    }

    static Map<GroupKey, Partial> mergePartials(Path partialFile)
            throws IOException {
        // Demo chỉ có ít nhóm cuối. Production cần external merge/state store
        // khi số nhóm cuối cũng vượt bộ nhớ.
        Map<GroupKey, Partial> result = new TreeMap<>();
        try (BufferedReader in =
                Files.newBufferedReader(partialFile, StandardCharsets.UTF_8)) {
            String line;
            while ((line = in.readLine()) != null) {
                String[] f = line.split("\t", -1);
                if (f.length != 5) {
                    throw new IOException("CORRUPT_PARTIAL_ROW");
                }
                GroupKey key = new GroupKey(
                    LocalDate.parse(f[0]), f[1], f[2]);
                Partial p = new Partial();
                p.count = Long.parseLong(f[3]);
                p.sum = new BigDecimal(f[4]);
                result.computeIfAbsent(key, ignored -> new Partial())
                      .merge(p);
            }
        }
        return result;
    }

    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("bounded-state-demo-");
        try {
            Path input = dir.resolve("input.tsv");
            Path partialFile = dir.resolve("partials.tsv");
            Path quarantineFile = dir.resolve("rejected.tsv");

            // Tập nhỏ cho demo; luồng xử lý phía dưới đọc theo dòng.
            Files.write(input, List.of(
                "A1\tT1\tVIP\tPAID\t100\t2026-11-28T17:05:00Z",
                "A2\tT1\tNEW\tPAID\t50\t2026-11-28T16:40:00Z",
                "A3\tT1\tVIP\tPAID\t200\t2026-11-29T00:07:00+07:00",
                "A4\tT1\tVIP\tCANCELLED\t100\t2026-11-29T00:08:00+07:00",
                "A5\tT1\tNEW\tPAID\t75\t2026-11-29T00:09:00+07:00",
                "A6\tT1\tVIP\tPAID\t25\t2026-11-29T00:15:00+07:00",
                "A7\tT1\tNEW\tPAID\t125\t2026-11-28T23:55:00+07:00",
                "A8\tT1\tVIP\tPAID\t25\t2026-11-28T17:16:00Z",
                "A9\tT1\tVIP\tPAID\tbad\t2026-11-29T00:18:00+07:00",
                "A10\tT1\tNEW\tPAID\t150\t2026-11-29T00:20:00+07:00",
                "A11\tT1\tNEW\tPAID\t50\t2026-11-28T22:00:00+07:00",
                "A12\tT1\tVIP\tPAID\t50\t2026-11-29T00:30:00+07:00"
            ), StandardCharsets.UTF_8);

            ArrayDeque<Raw> pending = new ArrayDeque<>(MAX_PENDING);
            LinkedHashMap<GroupKey, Partial> active =
                new LinkedHashMap<>();
            Metrics m = new Metrics();

            try (BufferedReader in = Files.newBufferedReader(
                         input, StandardCharsets.UTF_8);
                 BufferedWriter spill = Files.newBufferedWriter(
                         partialFile, StandardCharsets.UTF_8);
                 BufferedWriter quarantine = Files.newBufferedWriter(
                         quarantineFile, StandardCharsets.UTF_8)) {

                String line;
                long lineNumber = 0;
                while ((line = in.readLine()) != null) {
                    lineNumber++;
                    // Đây là mô phỏng một consumer có tiến độ;
                    // không cho pending vượt MAX_PENDING.
                    if (pending.size() == MAX_PENDING) {
                        drainOne(pending, active, spill, quarantine, m);
                    }
                    pending.addLast(new Raw(lineNumber, line));
                    m.peakPending = Math.max(m.peakPending, pending.size());
                }
                while (!pending.isEmpty()) {
                    drainOne(pending, active, spill, quarantine, m);
                }

                // Đừng quên ghi cả các khóa vẫn hoạt động ở cuối batch.
                for (Map.Entry<GroupKey, Partial> entry
                        : active.entrySet()) {
                    writePartial(entry.getKey(), entry.getValue(), spill, m);
                }
                active.clear();
            }

            Map<GroupKey, Partial> merged =
                mergePartials(partialFile);
            long groupedCount = merged.values().stream()
                .mapToLong(p -> p.count).sum();
            BigDecimal groupedAmount = merged.values().stream()
                .map(p -> p.sum)
                .reduce(BigDecimal.ZERO, BigDecimal::add);

            if (m.received != m.accepted + m.rejected
                    || m.accepted != m.included + m.excluded
                    || m.included != groupedCount
                    || groupedAmount.compareTo(m.inputIncludedAmount) != 0
                    || m.peakPending > MAX_PENDING
                    || m.peakActiveGroups > MAX_ACTIVE_GROUPS) {
                throw new IllegalStateException("RECONCILIATION_FAILED");
            }

            merged.forEach((key, p) -> System.out.printf(
                "%s | %s | %s | count=%d sum=%s VND%n",
                key.day(), key.tenant(), key.segment(),
                p.count, p.sum.toPlainString()));
            System.out.printf(
                "received=%d accepted=%d included=%d excluded=%d "
                  + "rejected=%d total=%s VND%n",
                m.received, m.accepted, m.included, m.excluded,
                m.rejected, groupedAmount.toPlainString());
            System.out.printf(
                "peakPending=%d peakActiveGroups=%d "
                  + "evictions=%d partialRows=%d%n",
                m.peakPending, m.peakActiveGroups,
                m.evictions, m.partialRows);
        } finally {
            // Chỉ xóa các file tạm thuộc thư mục riêng của demo.
            try (Stream<Path> files = Files.list(dir)) {
                for (Path file : files.toList()) {
                    Files.deleteIfExists(file);
                }
            }
            Files.deleteIfExists(dir);
        }
    }
}
```

Biên dịch và chạy ở môi trường Java 17 khi thực hành:

```text
javac BoundedProcessingStateDemo.java
java BoundedProcessingStateDemo
```

**Kết quả dự kiến:**

```text
2026-11-28 | T1 | NEW | count=3 sum=225 VND
2026-11-29 | T1 | NEW | count=2 sum=225 VND
2026-11-29 | T1 | VIP | count=5 sum=400 VND
received=12 accepted=11 included=10 excluded=1 rejected=1 total=850 VND
peakPending=3 peakActiveGroups=2 evictions=5 partialRows=7
```

**Cách kiểm chứng bằng tay:**

- `A4` là `CANCELLED`: hợp lệ, được tính vào `accepted` nhưng không vào doanh thu, nên `excluded=1`.
- `A9` có `amountVnd=bad`: sai hợp đồng số nguyên VND, đi vào file cách ly và `rejected=1`.
- Còn **10 PAID** hợp lệ: `A2+A7+A11=225` ở nhóm 28/11 NEW; `A5+A10=225` ở nhóm 29/11 NEW; `A1+A3+A6+A8+A12=400` ở nhóm 29/11 VIP. Tổng **850 VND**.
- Do chỉ có thể giữ **2 khóa hoạt động**, nhiều nhóm bị đưa ra file partial rồi xuất hiện lại. Số lần *evict* khỏi map là **5**, cuối lô còn **2 partial** được ghi thêm, tổng **7 dòng partial**. Hợp nhất các dòng theo khóa phục hồi đầy đủ kết quả.
- Queue có tối đa 3 bản ghi; khi đầy, demo **xử lý một bản ghi cũ trước khi nhận bản mới**, nên không bỏ dữ liệu.

### 5.1. Giới hạn của ví dụ và cách mở rộng thực tế

Chương trình chủ ý đơn giản để tập trung vào **bounded state**. Những giới hạn cần hiểu rõ:

- **File mẫu:** `Files.write(List.of(...))` tạo 12 dòng thử; vòng xử lý thực tế của ví dụ đọc input bằng `BufferedReader`. Với nguồn hàng trăm GB, không được thay bằng `Files.readAllLines` hoặc `stream.collect(toList())`.
- **Bộ nhớ chặng cuối:** `mergePartials` giữ mọi nhóm cuối trong `TreeMap`. Nếu có nhiều triệu nhóm, vẫn có thể hết RAM. Production cần **external sort + stream merge**, phân vùng file theo hash/range hoặc một state store có giới hạn cache, kèm cơ chế xử lý skew và đĩa.
- **Giới hạn theo số phần tử:** `MAX_PENDING=3` và `MAX_ACTIVE_GROUPS=2` không phải ngân sách byte. Một bản ghi TSV có thể dài bất thường và một khóa chứa `String` rất dài. Cần thêm giới hạn kích thước dòng/bản ghi/khóa, buffer và bộ nhớ JVM.
- **Spill không phải transaction:** `BufferedWriter` có thể buffer dữ liệu và việc gọi `writePartial` xong không chứng minh file đã bền vững sau crash. Production cần staging, manifest/commit, checksum, checkpoint và phục hồi để tránh mất hoặc ghi đôi partial.
- **Không chống trùng:** chương trình giả định dữ liệu đã được xác nhận duy nhất theo `eventId` ở tầng trước; nếu không, tổng bị tăng khi nhận lại. Giải pháp thật cần key-store bền vững, TTL theo hợp đồng replay và idempotency.
- **Không có worker song song thật:** queue ở đây mô phỏng một pipeline đọc và xử lý tuần tự. Với thread pool, Kafka, gRPC hoặc reactive streams, phải quản lý timeout, cancellation, tín hiệu backpressure, thứ tự commit và khả năng phục hồi.
- **Bản ghi lỗi:** demo ghi `sourceRef + reason` và giữ bản raw trong file nguồn. Production cần snapshot input/offset có định danh bền, quyền truy cập, lưu data lỗi, chính sách retention và quy trình replay.

**Không có chiến lược an toàn nào vừa giữ mọi nhóm vô hạn trong một `HashMap` RAM hữu hạn, vừa trả kết quả toàn cục chính xác tức thì mà không dùng thêm lưu trữ, giới hạn thời gian/khóa hoặc giả định nghiệp vụ khác.**

## 6. Đợi dữ liệu join: giới hạn chờ nhưng không suy đoán “không khớp”

Một sự kiện thanh toán L đến lúc 10:03, nhưng bản ghi khách hàng R tương ứng đến lúc 10:08. Trong luồng liên tục, việc L chưa khớp ở 10:04 **chưa chứng minh** L là dữ liệu lỗi; nó có thể chỉ là **thiếu tham chiếu tạm thời**.

Với một outer join/temporal join, có thể cần trạng thái:

```text
PendingJoin = (sourceRef, eventId, joinKey,
               eventTime, deadline, leftPayloadRef, status)
```

Nếu dùng `Map<JoinKey, List<PendingJoin>>` và không giới hạn:

- Một khóa nóng có thể chứa hàng triệu sự kiện chờ.
- Một nguồn tham chiếu bị ngừng dài hạn làm `pendingCount` và tuổi chờ tăng liên tục.
- Kết quả `LEFT_ONLY` có thể bị phát quá sớm; R đến sau cần sửa hoặc rút kết quả cũ.

**Chính sách đáng tin cậy** gồm:

1. Giới hạn **số bản ghi chờ trên từng khóa**, trên mỗi partition và toàn pipeline, cộng giới hạn tổng byte.
2. Khi đạt giới hạn, **dừng/giảm nhận hoặc chuyển bản chờ sang durable pending store**; không xóa âm thầm để map vừa bộ nhớ.
3. Xác định **deadline theo loại thời gian**: processing time để quản trị vận hành, hay event time/window/watermark để quyết định kết quả join cuối.
4. Với bản chờ quá hạn, áp chính sách **LEFT_ONLY có phiên bản**, quarantine hoặc batch backfill; luôn phân biệt **tham chiếu chưa đến** với **bản ghi sai**.
5. Sau khi R đến, giải quyết tất cả bản L liên quan **đúng một lần**, tránh nhân đôi kết quả khi worker retry.

**Không khớp cục bộ không có nghĩa không khớp toàn cục.** Trong hệ nhiều worker, phải đảm bảo các khóa liên quan được repartition/broadcast đúng trước khi kết luận thiếu bản ghi đối tác.

## 7. Cửa sổ thời gian, watermark và số khóa đang mở

Giả sử pipeline tổng hợp `(customerId, windowStart)` theo cửa sổ 5 phút. Nếu có 100.000 khách và đồng thời phải giữ 12 cửa sổ đang mở, số mục state tối đa theo tích đơn giản có thể tới **1,2 triệu khóa** (trong thực tế phụ thuộc số khách hoạt động mỗi cửa sổ và phân bố sự kiện). Với sliding window chồng nhau, một sự kiện có thể thuộc nhiều cửa sổ, khiến lượng state/đóng góp còn tăng.

Các loại cửa sổ có đặc tính khác nhau:

| Loại | Ví dụ | Tác động đến state |
| --- | --- | --- |
| **Tumbling** | `[10:00,10:05)`, `[10:05,10:10)` | Mỗi event thuộc một cửa sổ theo trục được chọn |
| **Sliding** | 10 phút, trượt mỗi 1 phút | Mỗi event có thể thuộc nhiều cửa sổ; số state hoạt động tăng |
| **Session** | Kết thúc sau 15 phút không có event | Phải giữ/merge session theo key; event đến muộn có thể nối lại session |
| **Global/unbounded** | Tổng doanh thu từ đầu hệ thống theo mọi khách | Trạng thái theo khách có thể tồn tại vô hạn nếu không có storage/vòng đời |

### 7.1. Dọn state phải gắn với chính sách lateness

**Watermark** là tín hiệu tiến độ thời gian sự kiện theo giả định của hệ streaming; nó không bảo đảm tuyệt đối rằng không có sự kiện cũ đến sau. Khi cửa sổ được xem là đủ theo watermark, engine có thể phát kết quả, nhưng việc dọn state còn phụ thuộc **allowed lateness** và chính sách cập nhật muộn.

Ví dụ:

```text
Cửa sổ event time:       [10:00, 10:05)
Watermark tiến qua:      10:05
Chính sách lateness:     cho phép cập nhật thêm 5 phút
Sự kiện eventTime=10:03 đến sau:
    - trong ngưỡng hợp đồng: cập nhật window và upsert output
    - sau ngưỡng hợp đồng: cách ly hoặc tính bù bằng batch
```

Mốc dọn trạng thái cuối cùng phải được **định nghĩa theo engine và hợp đồng**, không suy ra đơn giản rằng “clock hệ thống là 10:10 thì xóa mọi state trước đó”. Backpressure có thể khiến processing time cách xa event time.

### 7.2. Không dùng TTL sai để giải quyết OOM

Nếu state chứa `eventId` chống trùng để bảo đảm một sự kiện không được cộng lại khi replay trong 7 ngày, đổi TTL xuống 10 phút chỉ để giảm RAM sẽ khiến sự kiện gửi lại sau 1 giờ **được tính hai lần**. Tương tự, dọn cửa sổ sớm có thể khiến một event hợp lệ đến muộn không còn nhóm để cập nhật.

Khi budget không đủ cho TTL nghiệp vụ, cần **state store ngoài RAM, phân vùng, compaction hoặc cách đối soát/bù**. Nếu buộc phải rút ngắn retention, phải trình bày rõ thay đổi bảo đảm và đường xử lý replay ngoài TTL, không âm thầm giảm chất lượng dữ liệu.

## 8. Batch, streaming và phân tán: cùng một giới hạn nhưng cách áp dụng khác nhau

### 8.1. Batch hữu hạn

Batch có một snapshot input đã chốt. Ta có thể:

- Đọc theo chunk hữu hạn và **partial aggregation**;
- Ghi partial ra file/staging, dùng **external sort/group** để giảm bộ nhớ ở bước merge cuối;
- Tính checksum, count, sum trước/sau mỗi lượt spill/merge;
- Ghi kết quả chính thức chỉ sau khi xác nhận đủ dữ liệu, có version và nguyên tắc retry.

Với input đã **sorted theo GroupKey**, có thể hoàn tất một nhóm khi khóa thay đổi và ghi ngay, chỉ giữ state cho một nhóm tại một thời điểm. Nhưng nếu nguồn không sorted, không được giả định nhóm sẽ không xuất hiện lại; cần sort hoặc partial merge.

### 8.2. Streaming liên tục

Trong streaming, đầu vào không có điểm kết thúc tự nhiên, nên việc gọi `stream.collect(Collectors.groupingBy(...))` trên luồng không giới hạn **không thể tạo kết quả cuối rồi kết thúc như batch**. Cần:

- Trạng thái theo khóa/window có quản lý vòng đời;
- Checkpoint và state backend để khôi phục khi crash;
- Backpressure từ consumer về source có khả năng giữ backlog;
- TTL/retention có ràng buộc lateness, replay, nhu cầu correction/retraction;
- Chính sách upsert/delta của kết quả khi một window được cập nhật.

Ví dụ nếu giao dịch có `eventTime=10:03`, xử lý lúc 10:12, nó vẫn thuộc cửa sổ event time `[10:00,10:05)`. Không chuyển giao dịch sang cửa sổ 10:10 chỉ vì backlog cao. Nếu cửa sổ đã công bố, phải sửa/upsert hoặc chuyển đường late-event theo hợp đồng.

### 8.3. Xử lý phân tán

Phân chia khóa cho nhiều worker giúp giảm state trên mỗi worker **khi các khóa được phân bố tương đối đều**. Nhưng:

- **Hot key:** một khóa nhận phần lớn sự kiện; thêm worker không giúp nếu toàn bộ khóa vẫn buộc về một partition.
- **Key skew:** một số tenant/segment lớn áp đảo; memory và checkpoint chậm tập trung trên vài worker.
- **Shuffle và join:** số buffer/khóa có thể tăng cả ở sender lẫn receiver; cần giới hạn in-flight, byte và partition.
- **Retry task:** không được tính cả partial output của attempt lỗi và attempt được commit.
- **Repartition/rescale:** trạng thái phải được chuyển có kiểm soát, cùng khóa không được xuất hiện thành hai state “chính thức” độc lập.

Các lựa chọn giảm skew có thể gồm **partial aggregation phía nguồn**, tách một khóa nóng thành các subkey kỹ thuật rồi **merge trở lại**, range/hash partition phù hợp hoặc dùng kỹ thuật salting được engine hỗ trợ. Tách khóa mà không có bước merge đúng sẽ làm thay đổi ngữ nghĩa của chỉ số.

## 9. Độ đúng khi spill, checkpoint và retry

Khi bộ nhớ chạm giới hạn, **ghi partial ra đĩa không đủ** nếu job có thể crash bất kỳ lúc nào. Ví dụ:

```text
1. Worker cập nhật state của 100 sự kiện.
2. Worker ghi partial P1 xuống storage.
3. Worker crash trước khi commit offset.
4. Sau restart, 100 sự kiện được phát lại.
5. Nếu P1 đã có hiệu lực và worker ghi thêm P2 cho 100 event đó,
   tổng kết hợp P1+P2 sẽ bị nhân đôi.
```

Cần có giao thức bảo toàn:

| Thành phần | Cần ghi nhận |
| --- | --- |
| **Nguồn** | Snapshot hoặc topic/partition/offset đã xử lý |
| **Partial spill** | `runId`, partition, attempt/sequence, key phạm vi, count, checksum, commit status |
| **State checkpoint** | Trạng thái đã chốt đi kèm tiến độ nguồn |
| **Sink** | Khóa kết quả `(groupKey, outputVersion)`, idempotent upsert/transaction |
| **Phục hồi** | Chỉ dùng partial đã commit, hoặc phục hồi cùng state/source offset nhất quán |
| **Đối soát** | Số event đóng góp và tổng trước/sau spill/merge không đổi |

Không thể suy ra bảo đảm **exactly-once effect** chỉ từ việc dùng `HashMap`, `ArrayDeque`, file spill hay checkpoint riêng lẻ. Tính đúng phụ thuộc sự phối hợp của nguồn, state, việc ghi partial và sink.

**Spill cũng có thể thất bại:** hết dung lượng disk, lỗi permission, file hỏng, partial bị cắt cụt, storage không sẵn sàng. Khi write thất bại, không được xóa state trong RAM rồi báo thành công. Trong demo, `IOException` đi lên tầng gọi để báo lỗi; production phải phục hồi từ snapshot/offset phù hợp, không chỉ retry một lời gọi ghi ở vị trí không rõ đã ghi một phần hay chưa.

## 10. Quan sát và kiểm chứng giới hạn bộ nhớ

Một giới hạn đáng tin phải được **đo và cảnh báo**, không chỉ đặt hằng số trong code.

| Metric | Câu hỏi trả lời | Dấu hiệu cần điều tra |
| --- | --- | --- |
| `active_state_keys` | Bao nhiêu khóa đang ở RAM/state backend? | Tăng theo thời gian dù cửa sổ cũ đã đóng |
| `state_bytes` | State chiếm bao nhiêu byte? | Vượt budget, phân bố value quá lớn |
| `pending_records`, `pending_bytes` | Bao nhiêu bản ghi đang chờ? | Gần sức chứa, p99 chờ tăng |
| `pending_age_p95/p99` | Bản ghi chờ lâu đến đâu? | Tham chiếu hoặc consumer bị chậm |
| `input_rate`, `output_rate` | Năng lực xử lý có theo kịp nguồn? | `λ > μ` kéo dài |
| `source_lag`, `watermark_lag` | Backlog và tiến độ event time ra sao? | Cửa sổ không thể hoàn tất |
| `spill_count`, `spill_bytes` | Có đang phải đẩy state ra đĩa nhiều không? | I/O tăng, merge chậm |
| `spill_errors`, `free_disk_bytes` | Storage tạm có đủ tin cậy? | Không thể ghi partial, nguy cơ job lỗi |
| `checkpoint_duration`, `checkpoint_failures` | Phục hồi được state đúng không? | Checkpoint kéo dài vượt khoảng mong muốn |
| `hot_key_share`, `skew_ratio` | Có partition/khóa nóng không? | Một worker quá tải trong khi nơi khác rảnh |
| `duplicate_count`, `late_count`, `rejected_count` | Có đang mất tính đúng do replay/lateness/lỗi? | Tăng sau thay đổi TTL/partition |

Ngoài `heapUsed`, nên quan sát **GC pause, allocation rate, off-heap/direct buffer, cache của state backend, RSS của process và disk I/O**. Giảm `HashMap` trên heap có thể chuyển áp lực sang RocksDB, bộ nhớ native hoặc đĩa; không có nghĩa tổng tài nguyên đã trở nên vô hạn.

### 10.1. Bất biến chức năng và giới hạn tài nguyên

Với batch ví dụ đã chốt và **đầu vào không trùng theo hợp đồng**:

```text
received = accepted + rejected
accepted = included + excluded
sum(partial.count) = included
sum(partial.sum) = sum(amountVnd của event included)

pendingQueueSize <= MAX_PENDING
activeGroupCount <= MAX_ACTIVE_GROUPS
```

Sau merge:

```text
sum(finalGroup.count) = sum(partial.count)
sum(finalGroup.sum)   = sum(partial.sum)
```

Nếu pipeline có **duplicate delivery, pending reference, retry hoặc nhiều cửa sổ chồng nhau**, phải đổi phương trình tương ứng. Chẳng hạn, với nhánh trùng loại trừ nhau:

```text
received = acceptedUnique + duplicates + rejected + pending
```

Đối với streaming, đối soát phải dùng **cùng ranh giới checkpoint/offset và phiên bản kết quả**, không so số lượt nhận mới nhất với tổng cửa sổ đã chốt trước đó.

Một phép đối soát chỉ số lượng là chưa đủ: job có thể bỏ một partial và nhân đôi partial khác để số lượng vẫn khớp. Cần kiểm tra **định danh/nguồn, tổng tiền, checksum/manifest và khóa nhóm** theo yêu cầu; checksum không tự thay thế cơ chế lưu trữ/chữ ký tin cậy.

### 10.2. Kiểm thử biên

| Kịch bản | Kết quả bắt buộc |
| --- | --- |
| Input rỗng | Không sinh số liệu giả, không đợi vô hạn |
| Chỉ một nhóm nhưng 1 triệu sự kiện | State theo nhóm nhỏ; queue vẫn được giới hạn |
| Mỗi event tạo một khóa mới | Số khóa active không vượt trần; partial được ghi và merge hoặc pipeline dừng an toàn |
| Nhóm cũ xuất hiện lại sau khi bị spill | Kết quả merge bằng tính trực tiếp trên toàn tập |
| Queue đạt capacity | Producer bị điều tiết, chờ có giới hạn hoặc chuyển durable queue; không drop im lặng |
| Dòng dữ liệu có payload cực lớn | Có giới hạn byte/line, không chỉ giới hạn số record |
| Nguồn tham chiếu dừng 1 giờ | Pending tăng có giới hạn; xử lý timeout đúng hợp đồng |
| TTL dedup ngắn hơn cửa sổ replay | Phát hiện nguy cơ tính lại, không công bố exactly-once |
| Sliding window / late event | Kết quả theo đúng membership/lateness; dọn state đúng lúc |
| Crash sau spill trước commit offset | Không nhân đôi partial hiệu lực sau phục hồi |
| Hết đĩa tạm | Không công bố output thiếu; có lỗi/điều tiết hoặc rollback an toàn |
| Skew một khóa chiếm 90% input | Không một worker vượt ngân sách mà không được cảnh báo |

## 11. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách thiết kế tốt hơn |
| --- | --- | --- |
| Dùng `collect(toList())` trên dữ liệu quá lớn | Giữ toàn bộ input trong RAM | Đọc theo dòng/chunk, pipeline bounded |
| Dùng `groupingBy` trên stream vô hạn | State không có điểm kết thúc | Keyed state/window và backend có vòng đời |
| Tăng `-Xmx` mà không giới hạn số khóa | Chỉ trì hoãn lần đầy bộ nhớ tiếp theo | Kiểm soát cardinality, TTL và spill |
| Dùng `HashMap.clear()` khi gần OOM | Mất tổng đã tích lũy | Persist partial/merge hoặc chốt window theo hợp đồng |
| Bỏ qua kết quả `queue.offer` | Mất bản ghi khi queue đầy | Kiểm tra kết quả và backpressure/retry |
| TTL dedup quá ngắn | Sự kiện replay bị đếm lần nữa | TTL theo replay horizon hoặc idempotency bền vững |
| Xóa pending join ngay khi chưa thấy R | Đánh dấu `LEFT_ONLY` quá sớm | Chờ theo watermark/timeout, có cập nhật và audit |
| Chỉ giới hạn số record, không giới hạn byte | Bản ghi lớn vẫn gây OOM | Bound byte, size/field length và buffer |
| Merge partial bằng map vô hạn | Đẩy OOM sang giai đoạn merge | External sort/group, partition hoặc state store |
| Retry spill mà không định danh attempt | Partial có thể bị cộng hai lần | Manifest, transaction/checkpoint, idempotent publish |
| Thêm worker nhưng không xử lý hot key | Một partition vẫn nghẽn | Partial combiner, salting có merge, repartition |
| Đếm `processingTime` thay event time | Backpressure làm sai cửa sổ | Giữ event time và policy lateness minh bạch |

## 12. Bài tập vận dụng

**Bài 1 — Ước lượng bộ nhớ.** Một pipeline giữ 800.000 khóa hoạt động, mỗi mục 250 byte theo ước lượng, và hàng đợi 50.000 sự kiện trung bình 600 byte. Hãy ước lượng tổng RAM cho hai phần này trước khi tính runtime và buffer. Vì sao một máy có 256 MB heap sẽ không đủ an toàn?

**Bài 2 — Tốc độ backlog.** Nguồn gửi 12.000 sự kiện/giây, consumer xử lý 9.500 sự kiện/giây. Nếu không backpressure, sau 2 phút backlog tăng thêm bao nhiêu sự kiện? Điều gì xảy ra nếu giới hạn queue 30.000 sự kiện và nguồn là broker giữ được message?

**Bài 3 — Partial aggregation.** Có hai partial cùng khóa `(2026-11-29, VIP)`: A có `count=2, sum=300`, B có `count=3, sum=175`. Tính tổng cuối. Nếu A được ghi hai lần do retry, làm sao tránh đếm trùng?

**Bài 4 — TTL và replay.** State chống trùng giữ ID chỉ 30 phút, nhưng broker có thể phát lại sau 2 ngày. Hãy giải thích lỗi có thể xảy ra và đề xuất hai hướng sửa có đánh đổi khác nhau.

**Bài 5 — Pending join.** Một sự kiện thanh toán L đến 10:03, khách R đến 10:08. Nếu bộ nhớ chỉ cho phép 1.000 bản ghi chờ nhưng thực tế có 50.000 L chưa khớp, hãy đề xuất cơ chế tránh OOM mà không kết luận 49.000 bản ghi là lỗi.

**Bài 6 — Window và giới hạn.** Có 100.000 khách, 12 cửa sổ event time cùng mở, mỗi khách có thể xuất hiện trong mọi cửa sổ. Ước lượng số state key tối đa trong mô hình này. Đề xuất một cách giảm số cửa sổ hoặc chuyển state khỏi RAM mà không đổi sai event time.

**Bài 7 — Kiểm thử chương trình.** Với dữ liệu của ví dụ Java, giải thích vì sao `peakPending=3`, `peakActiveGroups=2`, `evictions=5`, `partialRows=7`. Vì sao chương trình vẫn có giới hạn bộ nhớ ở bước merge cuối nếu input thực có 10 triệu nhóm?

**Gợi ý tự đối chiếu:** Bài 1 state khoảng **200 MB**, queue khoảng **30 MB**, tổng **230 MB** chưa tính overhead và headroom; Bài 2 `(12.000−9.500)×120=300.000` sự kiện, queue sẽ đầy nhanh và consumer phải điều tiết/để broker giữ backlog; Bài 3 `count=5, sum=475`, mỗi partial chỉ có hiệu lực một lần; Bài 4 tăng retention hoặc dùng durable idempotency/replay reconciliation; Bài 5 backpressure và durable pending store; Bài 6 tối đa khoảng **1,2 triệu khóa**; Bài 7 số partial bằng 5 lượt evict cộng 2 nhóm còn lại, còn `TreeMap` cuối vẫn tăng theo số nhóm duy nhất nên cần external merge hoặc backend phù hợp.

### Ghi nhớ

- Bộ nhớ có thể tăng vì **số khóa hoạt động, hàng đợi, bản ghi chờ join, trạng thái chống trùng và dữ liệu trung gian**, không chỉ vì “rò rỉ” object.
- **Giới hạn số phần tử và byte**, ngân sách RAM, chỉ số throughput/lag và backpressure phải được thiết kế trước; queue đầy **không được âm thầm làm mất dữ liệu**.
- **Spill và partial aggregation** có thể giữ số nhóm đang hoạt động trong RAM hữu hạn, nhưng cần merge đúng, lưu bền vững và bảo đảm không nhân đôi sau retry. Chặng hợp nhất cuối cũng phải kiểm soát memory.
- **TTL, watermark và dọn state** là quyết định về tính đúng: dữ liệu đến muộn, replay và pending join đòi hỏi chính sách rõ ràng, không được xóa chỉ vì bộ nhớ gần đầy.
- Trong batch, streaming và phân tán, phối hợp **state backend, partitioning, checkpoint, idempotency, backpressure, cơ chế lỗi và bất biến đối soát** mới giúp pipeline vừa giới hạn tài nguyên vừa giữ đúng kết quả.

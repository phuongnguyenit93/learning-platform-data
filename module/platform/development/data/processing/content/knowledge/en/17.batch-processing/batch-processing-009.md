# Chạy song song các phần dữ liệu độc lập

> **Chương:** Xử lý theo lô  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API; phân biệt batch, streaming, xử lý phân tán, đồng thời quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **chia dữ liệu thành nhiều phần**, **xử lý song song** và **hợp nhất kết quả**; xác định điều kiện để các phần thực sự độc lập.
2. Chọn cách phân vùng theo chunk, file, khóa hoặc thời gian phù hợp với `filter`, `map`, `groupBy`, `join` và phép tổng hợp.
3. Viết chương trình Java 17 dùng `ExecutorService` và `ExecutorCompletionService` để xử lý các chunk đồng thời nhưng giới hạn số công việc đang chờ.
4. Giữ trạng thái riêng trong từng worker, hợp nhất partial result có kiểm soát, đối soát kết quả với phiên bản tuần tự.
5. Nhận diện các rủi ro race condition, trùng/lọt dữ liệu ở ranh giới phân vùng, sai thứ tự, retry, output ghi dở và quá tải tài nguyên.
6. Đo mức tăng tốc, cân bằng tải, chi phí đọc/ghi và chọn số worker, kích thước chunk, giới hạn bộ nhớ thích hợp.
7. Hiểu mối quan hệ giữa parallel batch trên một JVM, streaming theo cửa sổ và xử lý phân tán trên nhiều máy.

## 2. “Các phần dữ liệu độc lập” nghĩa là gì?

Giả sử một job đọc 12 triệu giao dịch đã được chuẩn hóa, chỉ tính tổng tiền và số lượng giao dịch `PAID` theo khách hàng. Thay vì một worker đi qua cả nguồn, có thể chia nguồn thành nhiều đoạn, để nhiều worker xử lý đồng thời:

```mermaid
flowchart TD
    S[(Nguồn batch hữu hạn)] --> P["Chia chunk / partition không chồng lặp"]
    P --> A["Worker 1: validate, filter, partial aggregate"]
    P --> B["Worker 2: validate, filter, partial aggregate"]
    P --> C["Worker 3: validate, filter, partial aggregate"]
    A --> M["Merge (sum, count) theo khóa"]
    B --> M
    C --> M
    M --> V["Kiểm chứng và finalize"]
    V --> O[(Sink báo cáo đã commit)]
    A -->|Bản ghi sai| E[(Sink lỗi/quarantine)]
    B -->|Bản ghi sai| E
    C -->|Bản ghi sai| E
```

Trong mô hình này, **độc lập** có nghĩa là một worker có thể xử lý phần dữ liệu được giao mà không cần sửa trạng thái tạm của worker khác để hoàn thành **công đoạn cục bộ**. Các kết quả cục bộ vẫn có thể cùng chứa một `customerId`; chúng sẽ được hợp nhất có chủ đích ở bước `merge`.

Vì vậy cần phân biệt hai điều:

- **Độc lập khi thực thi cục bộ:** mỗi worker nhận dữ liệu rõ ràng, chỉ dùng state riêng, không ghi đè output của worker khác.
- **Độc lập về kết quả nghiệp vụ:** sau khi ghép các phần đúng quy tắc, kết quả phải tương đương với xử lý toàn bộ tập dữ liệu một lần.

Một nguồn đã chia thành nhiều file **chưa chắc** độc lập: hai file có thể chứa cùng `paymentId` do retry; một khách hàng có thể xuất hiện ở nhiều file; hoặc một phép join cần dữ liệu từ cả hai phía. Muốn chạy song song **đúng**, phải có hợp đồng về ranh giới và cách hợp nhất.

### Ví dụ ngắn

```text
Chunk A: (c-01, 100), (c-02, 50)
Chunk B: (c-01, 40),  (c-03, 20)
```

Worker A trả `{c-01:(100,1), c-02:(50,1)}` và worker B trả `{c-01:(40,1), c-03:(20,1)}`. Bước merge cộng từng cặp `(sum,count)` theo khóa:

```text
c-01: (100,1) + (40,1) = (140,2)
c-02: (50,1)
c-03: (20,1)
```

Nếu mỗi worker **ghi đè** hàng tổng `c-01` trong database bằng giá trị partial của mình, kết quả có thể là 100 hoặc 40 tùy worker nào ghi sau; đây không phải merge đúng.

## 3. Điều kiện cơ bản để song song hóa đúng

Với nguồn `R` được chia thành `P` phần `R_1, R_2, ..., R_P`, điều kiện đầu tiên:

\[
R=R_1\uplus R_2\uplus\cdots\uplus R_P
\]

Ở đây `\uplus` là phép hợp **giữ số lần xuất hiện** (*multiset union*), vì trong giao dịch hai bản ghi giống trường tiền chưa chắc là một bản sao. Nếu nghiệp vụ yêu cầu mỗi `paymentId` chỉ được tính một lần, cần kiểm tra tính duy nhất hoặc dedup theo đúng khóa ở phạm vi toàn nguồn.

Để một pipeline `F` được tính tăng tốc bằng kết quả từng phần, phải có phép merge `⊕` và trạng thái partial `S` thỏa:

\[
S(R)=S(R_1)\oplus S(R_2)\oplus\cdots\oplus S(R_P).
\]

**Các điều kiện cần kiểm tra trong thiết kế:**

1. **Bao phủ và không đè ranh giới:** mỗi bản ghi nguồn được giao **đúng một lần** cho một phần tại thời điểm đọc snapshot, trừ khi hợp đồng có bước khử trùng.
2. **Không chia sẻ state mutable ngoài dự kiến:** một worker không làm thay đổi bộ tích lũy riêng của worker khác, không ghi cùng một file/khóa sink mà không có giao thức.
3. **Thuật toán có thể phân rã:** `map`, `filter` thuần túy thường dễ; `groupBy + sum/count` cần bước merge; `distinct`, `sort`, `limit`, top K, join và window cần xét ranh giới.
4. **Đầu vào giống nhau về logic:** cùng schema, snapshot dữ liệu, quy tắc parse, timezone, version tham chiếu và chính sách lỗi.
5. **Merge có tính chất phù hợp:** với tổng/đếm chính xác, phép merge kết hợp và giao hoán; với các phép phụ thuộc thứ tự, phải phục hồi thứ tự đã cam kết.
6. **Hoàn thành toàn bộ hoặc phát hành có kiểm soát:** job không được coi là thành công nếu một phần lỗi nhưng sink đã công bố một bản tổng thiếu phần đó.

**Tốc độ nhanh hơn không phải lý do để bỏ kiểm chứng.** Nếu công đoạn tuần tự cho kết quả đúng còn phiên bản song song làm mất một chunk hoặc cộng hai lần, cả hai có thể chạy không ném lỗi nhưng đầu ra song song vẫn sai.

## 4. Các cách chia dữ liệu thường gặp

| Cách chia | Ví dụ | Điểm mạnh | Rủi ro cần quản lý |
|---|---|---|---|
| **Chunk theo số bản ghi** | Mỗi 10.000 dòng là một chunk | Dễ triển khai, cân bằng khá tốt khi chi phí mỗi dòng tương tự | Trùng ID qua chunk; đọc lô có giới hạn byte |
| Theo file | Mỗi tệp log là một task | Tận dụng file có sẵn, retry theo file | Kích thước file lệch; có thể chứa dữ liệu chồng lặp |
| Theo khoảng offset | File seekable hoặc range đọc từ object storage | Dễ phân công và resume | Không cắt giữa dòng/record; ranh giới mở/đóng rõ |
| Theo khóa | `hash(customerId) mod P` | Cùng khóa về một nơi, thuận lợi cho dedup/aggregate/join | Skew vì khóa nóng; rescale cần đổi routing/state |
| Theo ngày/cửa sổ | Tập event theo `businessDate` | Hữu ích cho báo cáo theo ngày | Event time, timezone, late data, cửa sổ chồng lặp |
| Theo partition của source | Partition Kafka, database shard | Tận dụng cách dữ liệu được lưu | Partition source không đồng nghĩa toàn cục độc lập |
| Theo chi phí ước tính | Chia nhỏ file lớn, gộp file rất nhỏ | Cân bằng thời gian xử lý | Cần thống kê, scheduling và theo dõi tiến độ |

Với phép tổng hợp theo khách hàng, **chunk theo dòng** vẫn hợp lệ nếu mỗi chunk trả partial `(sum,count)` và bước merge ghép cùng khóa. Nhưng nếu cần “chỉ giữ phiên bản mới nhất của mỗi `paymentId`”, chia theo dòng rồi dedup **riêng từng chunk** có thể để lọt bản sao giữa các chunk.

### Ranh giới của khoảng dữ liệu

Khi chia theo offset hay thời gian, dùng khoảng **nửa mở** `[start,end)` sẽ dễ chứng minh không chồng lặp. Chẳng hạn:

```text
Chunk 1: [0, 10000)
Chunk 2: [10000, 20000)
Chunk 3: [20000, 30000)
```

Nếu phân chia một **tệp văn bản**, offset byte có thể cắt giữa mã UTF-8 đa byte hoặc giữa hai ký tự trong cùng một dòng. Worker đọc range phải tìm ranh giới record phù hợp, xử lý ký tự encoding và bảo đảm không có dòng bị đọc đôi hoặc bỏ qua. Không coi mỗi đoạn 10 MB bất kỳ là một tập dòng hoàn chỉnh.

## 5. Phân biệt task, chunk, partition và worker

- **Chunk:** phần dữ liệu hữu hạn được giao trong một lần, thường giới hạn theo số hàng/byte hoặc ranh giới khác.
- **Task:** công việc cụ thể trên chunk, gồm đọc, chuẩn hóa, lọc, biến đổi, partial aggregation và ghi kết quả tạm.
- **Worker:** luồng hoặc tiến trình thực thi task; một worker có thể xử lý **nhiều chunk liên tiếp**.
- **Partition:** phạm vi dữ liệu phân chia theo một quy tắc bền vững hơn, như hash key hoặc ngày. Một partition có thể chứa nhiều chunk.
- **Coordinator/merger:** thành phần theo dõi task, hợp nhất các partial và quyết định khi nào kết quả đủ điều kiện công bố.

Không cần tạo 10.000 thread cho 10.000 chunk. Một nhóm, chẳng hạn **4 worker**, có thể lần lượt xử lý 10.000 chunk. Tạo số thread tăng theo số record không làm hệ thống xử lý tốt hơn; ngược lại, nó làm tăng chi phí chuyển ngữ cảnh, bộ nhớ stack và áp lực lên đĩa/dịch vụ ngoài.

```mermaid
flowchart LR
    Q["Hàng đợi chunk có giới hạn"] --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> W3["Worker 3"]
    Q --> W4["Worker 4"]
    W1 --> M["Merger"]
    W2 --> M
    W3 --> M
    W4 --> M
    M --> S[(Sink)]
```

Số chunk và số worker phải được lựa chọn **độc lập**: chunk quá lớn làm ít cơ hội song song và khó retry; chunk quá nhỏ làm overhead scheduling, serialize, merge và checkpoint tăng.

## 6. Khi nào phép biến đổi có thể chạy độc lập?

| Stage | Có thể xử lý từng chunk? | Điều kiện để kết quả cuối đúng |
|---|---|---|
| `map`/chuẩn hóa một bản ghi | Thường có | Hàm xác định, cùng quy tắc, không có side effect cần bảo toàn thứ tự |
| `filter` một bản ghi | Thường có | Predicate không phụ thuộc toàn bộ nguồn, same schema và snapshot |
| `groupBy + SUM/COUNT` | Có, với partial | Gộp theo cùng khóa, cộng `sum/count` chính xác, không đếm trùng |
| `AVG` | Có, với trạng thái đủ | Partial giữ `(sum,count)`, không chỉ một average đã làm tròn |
| `MIN/MAX` | Có với dữ liệu chỉ thêm | Merge min/max; xử lý bản ghi null/miền giá trị đúng |
| `COUNT(DISTINCT id)` | Có nhưng không cộng count cục bộ | Hợp tập ID, phân vùng theo ID hoặc cấu trúc có chứng minh |
| `dedup` theo `paymentId` | Cần quy tắc toàn cục | Cùng ID có thể ở nhiều chunk; cần merge/dedup hoặc phân vùng theo ID |
| `sorted` toàn cục | Cần merge run | Sort từng chunk chưa làm toàn bộ nguồn có thứ tự |
| `limit(K)`, `skip(K)` | Thường không độc lập | Limit trên mỗi chunk khác limit toàn nguồn; phải định nghĩa encounter order |
| Top K toàn cục | Có thể local top K rồi merge | Cùng comparator/tie-break, điểm cuối đã xác định, không có aggregate chưa gộp |
| `join` | Tùy chiến lược | Phân vùng đồng bộ theo khóa, broadcast bảng nhỏ hoặc merge đúng cardinality |
| Window theo thời gian | Tùy loại cửa sổ | Event time, watermark, state và late data; cửa sổ chồng lặp cần điều chỉnh |

**Ví dụ sai với `limit`:** input `[PENDING, PAID]` và yêu cầu lấy bản ghi `PAID` đầu tiên. Nếu mỗi chunk chỉ giữ một hàng rồi merge tùy thứ tự hoàn thành, kết quả có thể trống hoặc sai bản ghi. Phải giữ thứ tự nguồn hoặc thiết kế bộ chọn toàn cục theo tiêu chí được công bố.

## 7. Mô hình tổng hợp cục bộ rồi hợp nhất

Với báo cáo chỉ tính các payment `PAID`, một worker trả về:

```text
ChunkResult {
  chunkIndex
  recordsScanned
  recordsPaid
  recordsNotPaid
  statsByCustomer: Map<customerId, (sumUsd, count)>
}
```

Tính toán này có các ưu điểm:

1. Một worker chỉ sửa `HashMap` của riêng mình; không cần khóa đồng bộ trên mỗi payment.
2. Coordinator nhận kết quả partial rồi merge theo một quy tắc tường minh.
3. Mỗi chunk có chỉ số và số liệu đối soát, thuận tiện phát hiện thiếu/đúp chunk.
4. Nếu worker lỗi, có thể retry **cùng chunk** mà không tác động ngay đến sink đã commit, khi thiết kế commit đúng.

Với số học chính xác và cùng khóa:

\[
(\mathrm{sum}_1,\mathrm{count}_1)\oplus
(\mathrm{sum}_2,\mathrm{count}_2)
=
(\mathrm{sum}_1+\mathrm{sum}_2,\mathrm{count}_1+\mathrm{count}_2).
\]

Phép merge có tính **kết hợp** và **giao hoán** trên miền giá trị hợp lệ khi không có tràn số. Vì vậy các partial có thể hoàn thành theo thứ tự khác nhau, nhưng giá trị tổng cuối vẫn như nhau. Nếu dùng `double`, thứ tự cộng có thể làm sai khác chữ số cuối; khi cần đối soát tiền tệ, dùng `BigDecimal` và quy tắc scale đã chốt.

## 8. Java 17 hoàn chỉnh: worker cố định, giới hạn in-flight và merge an toàn

Chương trình sau dùng **4 chunk**, mỗi chunk có ba payment, xử lý bởi tối đa **3 worker**. Mỗi task chỉ đọc dữ liệu chunk và tạo một `Map` cục bộ. Luồng điều phối là nơi duy nhất cập nhật kết quả chung.

Hợp đồng của ví dụ:

- Nguồn là một `List` bất biến về mặt logic, dùng để mô phỏng snapshot batch hữu hạn.
- Mỗi `paymentId` là duy nhất trong nguồn; ví dụ không triển khai dedup xuyên chunk.
- Chỉ `PAID` được tính doanh thu. Bản ghi `PENDING` được kiểm tra hợp lệ nhưng không đóng góp.
- Tiền dùng `BigDecimal` có scale **2**, đơn vị **USD**, không âm.
- Kết quả là `sumUsd` và `count` theo `customerId`, không phụ thuộc encounter order.
- Nếu một task thất bại, **không có bước ghi sink**; job báo lỗi, không công bố tổng một phần.

Lưu chương trình thành `ParallelBatchExample.java` và chạy bằng Java 17:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ParallelBatchExample {
    enum Status { PAID, PENDING, FAILED }

    record Payment(
        String paymentId,
        String customerId,
        Status status,
        BigDecimal amountUsd
    ) {}

    record Stats(BigDecimal sum, long count) {
        Stats merge(Stats other) {
            return new Stats(
                sum.add(other.sum),
                Math.addExact(count, other.count)
            );
        }
    }

    record ChunkResult(
        int chunkIndex,
        int scanned,
        int paid,
        int notPaid,
        Map<String, Stats> perCustomer
    ) {}

    record Summary(
        int scanned,
        int paid,
        int notPaid,
        Map<String, Stats> perCustomer
    ) {}

    static void validate(Payment payment) {
        Objects.requireNonNull(payment, "payment");
        if (payment.paymentId() == null
                || payment.paymentId().isBlank()
                || payment.customerId() == null
                || payment.customerId().isBlank()
                || payment.status() == null
                || payment.amountUsd() == null
                || payment.amountUsd().signum() < 0
                || payment.amountUsd().scale() != 2) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
    }

    // Task thuần cục bộ: không cập nhật biến trạng thái dùng chung.
    static ChunkResult processChunk(
            int chunkIndex, List<Payment> rows) {
        Map<String, Stats> local = new HashMap<>();
        int paid = 0;
        int notPaid = 0;
        for (Payment payment : rows) {
            if (Thread.currentThread().isInterrupted()) {
                throw new IllegalStateException("CHUNK_INTERRUPTED");
            }
            validate(payment);
            if (payment.status() == Status.PAID) {
                paid = Math.addExact(paid, 1);
                local.merge(
                    payment.customerId(),
                    new Stats(payment.amountUsd(), 1),
                    Stats::merge
                );
            } else {
                notPaid = Math.addExact(notPaid, 1);
            }
        }
        return new ChunkResult(
            chunkIndex,
            rows.size(),
            paid,
            notPaid,
            Map.copyOf(local)
        );
    }

    // Chỉ luồng điều phối dùng bộ tích lũy chung này.
    static final class Accumulator {
        private final Map<String, Stats> merged = new HashMap<>();
        private int scanned;
        private int paid;
        private int notPaid;

        void accept(ChunkResult chunk) {
            scanned = Math.addExact(scanned, chunk.scanned());
            paid = Math.addExact(paid, chunk.paid());
            notPaid = Math.addExact(notPaid, chunk.notPaid());
            chunk.perCustomer().forEach((customerId, stats) ->
                merged.merge(customerId, stats, Stats::merge)
            );
        }

        Summary snapshot() {
            return new Summary(
                scanned, paid, notPaid, Map.copyOf(merged)
            );
        }
    }

    static Summary parallelBatch(
            List<Payment> input,
            int rowsPerChunk,
            int workerCount,
            int maxInFlight
    ) throws Exception {
        Objects.requireNonNull(input, "input");
        if (rowsPerChunk <= 0 || workerCount <= 0
                || maxInFlight <= 0) {
            throw new IllegalArgumentException("INVALID_LIMIT");
        }

        ExecutorService pool =
            Executors.newFixedThreadPool(workerCount);
        ExecutorCompletionService<ChunkResult> completed =
            new ExecutorCompletionService<>(pool);
        Accumulator accumulator = new Accumulator();
        int inFlight = 0;
        int chunkIndex = 0;

        try {
            for (int from = 0; from < input.size();) {
                // Không đẩy vô hạn task vào queue của thread pool.
                if (inFlight == maxInFlight) {
                    accumulator.accept(completed.take().get());
                    inFlight--;
                }

                int to = from + Math.min(
                    rowsPerChunk, input.size() - from);
                List<Payment> chunk = List.copyOf(
                    input.subList(from, to)
                );
                int id = chunkIndex++;

                completed.submit(() -> processChunk(id, chunk));
                inFlight++;
                from = to;
            }

            while (inFlight > 0) {
                accumulator.accept(completed.take().get());
                inFlight--;
            }
            return accumulator.snapshot();
        } finally {
            // Khi có lỗi, yêu cầu hủy các task còn lại.
            // Hệ thống thực cần thêm deadline và awaitTermination.
            pool.shutdownNow();
        }
    }

    static Summary sequential(List<Payment> input) {
        Accumulator accumulator = new Accumulator();
        accumulator.accept(processChunk(0, input));
        return accumulator.snapshot();
    }

    public static void main(String[] args) throws Exception {
        List<Payment> input = List.of(
            new Payment("p-01", "c-01", Status.PAID,
                new BigDecimal("100.00")),
            new Payment("p-02", "c-02", Status.PAID,
                new BigDecimal("50.00")),
            new Payment("p-03", "c-01", Status.PENDING,
                new BigDecimal("999.00")),
            new Payment("p-04", "c-01", Status.PAID,
                new BigDecimal("40.00")),
            new Payment("p-05", "c-02", Status.PAID,
                new BigDecimal("15.00")),
            new Payment("p-06", "c-03", Status.PAID,
                new BigDecimal("20.00")),
            new Payment("p-07", "c-01", Status.PAID,
                new BigDecimal("10.00")),
            new Payment("p-08", "c-03", Status.PENDING,
                new BigDecimal("100.00")),
            new Payment("p-09", "c-02", Status.PAID,
                new BigDecimal("35.00")),
            new Payment("p-10", "c-03", Status.PAID,
                new BigDecimal("60.00")),
            new Payment("p-11", "c-01", Status.PAID,
                new BigDecimal("30.00")),
            new Payment("p-12", "c-03", Status.PAID,
                new BigDecimal("20.00"))
        );

        Summary parallel = parallelBatch(input, 3, 3, 3);
        Summary baseline = sequential(input);
        if (!parallel.equals(baseline)) {
            throw new AssertionError("PARALLEL_RESULT_MISMATCH");
        }
        if (parallel.scanned() != 12 || parallel.paid() != 10
                || parallel.notPaid() != 2) {
            throw new AssertionError("COUNTS_MISMATCH");
        }

        System.out.println(
            "Scanned=" + parallel.scanned()
            + " Paid=" + parallel.paid()
            + " NotPaid=" + parallel.notPaid()
        );
        new TreeMap<>(parallel.perCustomer())
            .forEach((customerId, stats) ->
                System.out.println(
                    customerId
                    + " sum=" + stats.sum().toPlainString()
                    + " count=" + stats.count()
                )
            );
        System.out.println("Matches sequential: true");
    }
}
```

Đầu ra kỳ vọng:

```text
Scanned=12 Paid=10 NotPaid=2
c-01 sum=180.00 count=4
c-02 sum=100.00 count=3
c-03 sum=100.00 count=3
Matches sequential: true
```

### Giải thích thiết kế

1. `Executors.newFixedThreadPool(workerCount)` giới hạn số thread làm việc, nhưng **không tự giới hạn số task được submit** nếu gọi `submit` vô hạn. Vòng lặp chủ động giữ `inFlight <= maxInFlight`, nên backlog task/chunk được kiểm soát.
2. `List.copyOf(subList(...))` tạo bản snapshot chunk riêng cho ví dụ. Nó tránh một worker thấy danh sách nguồn bị sửa trong lúc làm việc; đồng thời tốn bộ nhớ cho các tham chiếu chunk, nên cần tính vào budget.
3. `processChunk` chỉ tạo `Map` local. `HashMap` không phải cấu trúc thread-safe, nhưng ở đây mỗi map được một task tạo và sở hữu, nên không có hai worker đồng thời sửa cùng map.
4. `ChunkResult` được trả sau khi task hoàn tất và chứa `Map.copyOf(local)`; coordinator chỉ hợp nhất giá trị này, không chỉnh map của worker.
5. `ExecutorCompletionService` trả task theo **thứ tự hoàn thành**, không phải thứ tự chunk. Điều này chấp nhận được vì phép merge `(sum,count)` chính xác, không phụ thuộc thứ tự.
6. `Accumulator` chỉ được gọi từ **luồng điều phối** sau `take().get()`, nên không cần `ConcurrentHashMap` để cập nhật tổng. `Stats` là immutable `record`.
7. Nếu task ném ngoại lệ, `Future.get()` báo `ExecutionException`, hàm không trả `Summary` và `finally` yêu cầu dừng các task còn lại. Đây là chính sách **fail toàn job**.
8. `TreeMap` chỉ dùng khi **xuất** để thứ tự hàng theo `customerId` nhất quán, không phụ thuộc thứ tự hoàn thành worker hay duyệt `HashMap`.
9. `sequential` dùng cùng thuật toán partial trên toàn bộ nguồn, là mốc đối chiếu quan trọng. Khi kiểm thử thực tế, nên thêm oracle độc lập hoặc đáp án tính tay để phát hiện lỗi chung của hai biến thể.

### Giới hạn của ví dụ

Ví dụ dùng `List` chứa sẵn toàn bộ nguồn nhỏ. Với file thực lớn, cần **đọc theo từng chunk từ `BufferedReader` hoặc cursor rồi submit**, không gọi `collect(toList())` trên hàng triệu bản ghi trước khi chia. Cần thêm timeout, cơ chế hủy, `awaitTermination`, xử lý `InterruptedException` phù hợp và giao thức checkpoint/commit của sink. `shutdownNow()` chỉ yêu cầu ngắt, **không bảo đảm mọi task dừng ngay**.

Ngoài ra, `Accumulator` vẫn giữ một `Map` toàn bộ khóa khách hàng, nên bộ nhớ có thể tăng theo số khóa `U`. Nếu `U` rất lớn, cần spill/partitioned aggregation hoặc state store; giới hạn số worker không tự giới hạn kích thước map kết quả.

## 9. Vì sao không dùng chung một `HashMap` mutable giữa nhiều worker?

Một cách triển khai dễ mắc lỗi:

```java
// KHÔNG AN TOÀN: nhiều worker sửa cùng HashMap.
Map<String, BigDecimal> totals = new HashMap<>();
payments.parallelStream().forEach(payment -> {
    totals.merge(
        payment.customerId(),
        payment.amountUsd(),
        BigDecimal::add
    );
});
```

`HashMap` không được thiết kế cho nhiều cập nhật đồng thời không có đồng bộ. Có thể mất cập nhật, trạng thái không nhất quán hoặc hành vi không xác định theo lịch thực thi. Thay `HashMap` bằng `ConcurrentHashMap` xử lý một phần vấn đề đồng bộ, nhưng **chưa bảo đảm** tổng thể nghiệp vụ đúng nếu có nhiều giá trị phải cập nhật cùng lúc, hoặc nếu phép làm giàu/ghi sink gây tác dụng phụ.

### Ba hướng thiết kế an toàn

| Hướng | Cách làm | Khi nào phù hợp |
|---|---|---|
| **Thread confinement + merge** | Mỗi task dùng map riêng, trả partial; coordinator merge | Rõ ràng, dễ kiểm chứng, phù hợp aggregate có thể hợp nhất |
| Keyed partition | Cùng một khóa đi về cùng worker/state owner | Dedup/update theo khóa, cần giữ thứ tự trong mỗi khóa |
| Shared concurrent structure | Dùng collector/concurrent data structure đúng hợp đồng | Khi phép cập nhật thực sự thread-safe, có đánh giá contention và trạng thái liên quan |

Với Java Stream, `parallelStream()` không đồng nghĩa “có thể đặt side effect vào `forEach`”. Các operation như `map`, `filter` nên được dùng với hàm không sửa state chung, và collector được lựa chọn theo hợp đồng thread-safety. `Collectors.groupingByConcurrent` có ngữ nghĩa và hạn chế riêng; không mặc định bảo toàn encounter order hay thay thế mọi thuật toán có trạng thái.

**Không biến thứ tự thành một sự thật ngẫu nhiên:** nếu nghiệp vụ chọn bản ghi đầu theo `paymentId` hoặc lấy bản ghi đầu tiên trong file, phải bảo toàn sequence/ordinal theo nguồn. Không chọn “worker nào hoàn thành trước” làm first-wins nếu không có chủ đích.

## 10. Hợp nhất kết quả khi có phụ thuộc xuyên chunk

### `SUM` và `COUNT`

Partial theo `customerId` có thể cộng theo khóa như ví dụ. `AVG` nên truyền `(sum,count)` rồi chia **sau khi merge**:

```java
BigDecimal average = stats.sum().divide(
    BigDecimal.valueOf(stats.count()),
    2,
    RoundingMode.HALF_UP
);
```

Chỉ tính khi `count > 0`; `RoundingMode` được chọn theo hợp đồng. Không lấy trung bình các average của từng worker nếu số lượng bản ghi khác nhau.

### `COUNT(DISTINCT)`

Giả sử chunk A có các `paymentId={p-01,p-02}` và chunk B có `{p-02,p-03}`. Hai partial distinct count đều bằng 2 nhưng số ID duy nhất toàn cục là 3, không phải 4. Phải hợp `Set` theo ID, phân vùng đồng nhất theo ID hoặc dùng thuật toán exact phù hợp. Nếu dùng sketch xấp xỉ, phải công bố độ lệch cho phép.

### `MIN/MAX`

Với nguồn append-only, có thể lấy min/max các partial. Nếu bản ghi nguồn còn được sửa/xóa sau khi đã công bố aggregate, chỉ giữ một cực trị sẽ không đủ để tìm cực trị kế tiếp; cần index, state bổ sung hoặc rebuild.

### Top K

Nếu điểm cuối của từng bản ghi đã xác định và có comparator toàn phần, mỗi chunk có thể chọn **local top K**, rồi coordinator chọn **global top K** trong các ứng viên local. Ngược lại, muốn chọn top K **khách hàng theo tổng doanh thu**, cần merge tổng theo khách **trước** khi chọn top K; top K giao dịch riêng từng chunk không giải được yêu cầu đó.

### Sort và limit

`sorted` toàn cục không tương đương với việc ghép nối tùy ý những chunk đã sort; cần **merge theo comparator** để tạo thứ tự toàn cục. `limit(K)` trên từng chunk rồi nối lại cũng không tương đương `limit(K)` của toàn nguồn trong trường hợp encounter order có ý nghĩa.

### Join

Nếu cùng `customerId` phải join với bảng khách hàng, có thể dùng một snapshot tham chiếu bất biến chung (khi đủ nhỏ) hoặc phân vùng **cả hai phía** theo cùng khóa. Nếu một worker chỉ có đơn hàng còn thiếu dữ liệu khách hàng tương ứng, không thể coi phép join đã độc lập. Với outer join hoặc join một-nhiều, cần giữ đúng `NULL` và cardinality, tránh làm mất/nhân bản hàng.

## 11. Bounded concurrency và backpressure

Giả sử một worker xử lý một chunk mất 200 ms và có 4 worker. Nếu coordinator nạp 100.000 chunk vào một queue không giới hạn trong vài giây, số lượng chunk chờ có thể chiếm lượng lớn RAM trước khi worker xử lý xong.

Phân biệt:

- **Worker count:** số task thực sự có thể chạy đồng thời.
- **Max in-flight:** tổng số task đã submit nhưng chưa được coordinator nhận kết quả; gồm cả đang chạy và đang chờ.
- **Chunk size:** số hàng/byte mỗi task giữ.
- **Input read rate:** tốc độ tạo chunk.
- **Sink/merge rate:** tốc độ xử lý kết quả từ worker và lưu ra ngoài.

Một giới hạn sơ bộ khi mỗi chunk giữ tối đa `B` byte dữ liệu và có `Q` chunk in-flight:

\[
\text{chunkMemory}\lesssim Q\times B
\]

đây chỉ là phần dữ liệu chunk, chưa tính map partial, kết quả merge, buffer I/O, đối tượng Java và queue khác. Nếu chỉ giới hạn **số hàng** nhưng mỗi hàng có chuỗi khổng lồ, phép ước lượng này không có ý nghĩa; cần giới hạn byte và kích thước record.

### Backpressure đúng nghĩa

Khi `inFlight == maxInFlight`, coordinator **không đọc/submit thêm chunk** cho đến khi có một kết quả hoàn tất được nhận. Đó là một dạng backpressure: nguồn phải chậm lại theo khả năng xử lý của downstream.

Một hệ thống thực có thể dùng `ThreadPoolExecutor` với queue **có giới hạn**, `Semaphore` trước khi submit, hoặc luồng xử lý đã có backpressure. Chỉ dùng `Executors.newFixedThreadPool` rồi liên tục gọi `submit` là chưa đủ vì hàng chờ mặc định có thể tăng lớn.

Khi dùng I/O song song, còn phải giới hạn **kết nối**, số tệp mở, rate limit của API, số byte request, số lần retry và lượng dữ liệu đang đợi ghi sink. Bốn worker x 100 request/giây có thể vượt quota dịch vụ ngoài mặc dù chỉ có bốn thread.

## 12. Chọn số worker: CPU-bound khác I/O-bound

Không có một số worker “đúng” cho mọi pipeline.

| Tính chất công đoạn | Triệu chứng | Hướng chọn |
|---|---|---|
| CPU-bound: parse nặng, hash, transform, compress | CPU gần bão hòa, ít chờ I/O | Bắt đầu quanh số lõi CPU có sẵn, đo contention/GC |
| I/O-bound: đọc file, query hoặc remote lookup | Thread dành nhiều thời gian chờ I/O | Có thể cần concurrency cao hơn số lõi nhưng phải giữ quota |
| Memory-bound: map nhóm lớn, object allocation | GC/paging cao, heap tăng mạnh | Giảm chunk/in-flight, partial aggregate, spill; thêm thread thường không giúp |
| Disk-bound: đọc/ghi nhiều file lớn | Disk throughput/latency bão hòa | Giới hạn I/O đồng thời; xem merge/spill và locality |
| Skew: vài chunk/khóa rất nóng | Một worker chạy lâu sau khi các worker khác xong | Chia task hợp lý, tách khóa nóng khi phép gộp cho phép |
| Sink-bound: ghi database/API chậm | Queue sau worker tích lũy | Backpressure, batch write, giới hạn kết nối và commit |

Với một job CPU-bound sử dụng phần lớn lõi CPU, thêm worker có thể **giảm** hiệu năng vì context switching và cấp phát bộ nhớ. Với I/O-bound, thêm concurrency có thể tăng throughput cho đến khi gặp giới hạn của source/sink.

### Giới hạn tăng tốc

Nếu một tỷ lệ `f` của công việc bắt buộc tuần tự, tốc độ tăng tối đa theo mô hình Amdahl với `P` worker:

\[
\operatorname{Speedup}(P)
\le
\frac{1}{f+\frac{1-f}{P}}.
\]

Ví dụ 20% thời gian là đọc/merge/commit tuần tự (`f=0.2`) và 80% xử lý có thể song song. Với 4 worker:

\[
\frac{1}{0.2+0.8/4}=2.5.
\]

Ngay cả trong mô hình lý tưởng không có overhead, 4 worker chỉ cho tối đa khoảng **2,5 lần**, không tự động 4 lần. Trên thực tế còn scheduling, serialization, GC, shuffle, retry và tranh chấp tài nguyên.

### Kích thước chunk là bài toán đánh đổi

- Chunk nhỏ: dễ cân bằng và retry, nhưng tăng overhead task/merge và số lượng partial.
- Chunk lớn: giảm overhead, nhưng ít cơ hội chia tải, tốn RAM và retry mất nhiều công.
- Chunk quá lệch về chi phí: số hàng bằng nhau vẫn có thể xử lý khác thời gian nếu có bản ghi rất lớn, khóa nóng hoặc lookup chậm.

Nên thử nhiều cặp `(chunkSize, workerCount)` trên cùng snapshot và cùng hợp đồng kết quả, thay vì chọn tham số chỉ từ `Runtime.availableProcessors()`.

## 13. Khóa nóng, dữ liệu lệch và cân bằng tải

Giả sử 40% payment thuộc cùng `customerId=c-01`. Nếu chia trực tiếp theo `hash(customerId) mod P`, một worker có thể nhận phần lớn công việc trong khi các worker khác gần như rảnh.

### Các chiến lược thường dùng

1. **Chunk theo dòng** khi phép tính cục bộ độc lập và có thể partial aggregate. Khóa `c-01` có thể xuất hiện ở nhiều chunk, sau đó merge `(sum,count)`.
2. **Salting có kiểm soát:** chia đóng góp của khóa nóng thành nhiều `(customerId, shardId)` rồi merge về `customerId`. Chỉ áp dụng khi phép tổng hợp hỗ trợ và không làm sai thứ tự/idempotency.
3. **Work stealing / dynamic scheduling:** worker lấy task mới khi xong; tránh gán cố định nhiều chunk nhỏ vào một worker.
4. **Chia file lớn thành range hợp lệ:** giảm thời gian worker phải gánh một file lớn, nhưng vẫn giữ ranh giới bản ghi và snapshot.
5. **Đo skew và thời gian task:** điều chỉnh từ dữ liệu thực, không chỉ tính tổng số byte.

Đặc biệt, với một thuật toán cần **chỉ một owner cho mỗi key** để giữ trạng thái cập nhật, việc tùy tiện cho cùng key đi vào nhiều worker có thể gây race. Trong trường hợp đó, phải chọn giữa phân vùng theo key có thể bị skew và một kiến trúc nhiều lớp partial/merge có giao thức rõ.

## 14. Bảo toàn thứ tự và tính xác định khi chạy song song

`ExecutorCompletionService` trả các kết quả đã hoàn tất theo thứ tự hoàn thành. Nếu chunk 3 chạy nhanh hơn chunk 1, coordinator có thể nhận chunk 3 trước.

Đối với tổng `BigDecimal` theo khóa, điều đó không làm đổi giá trị số cuối khi các phép cộng đúng hợp đồng. Nhưng đối với **ghi file theo thứ tự nguồn**, **giữ bản ghi đầu**, **limit**, hoặc **phát notification theo thứ tự**, lịch hoàn thành task có thể làm đổi kết quả.

### Khi output có thứ tự

Gắn metadata `chunkIndex`, `sourceOrdinal` hoặc offset nguồn cho từng record/partial, rồi:

1. Worker tính xong và trả kết quả kèm chỉ số.
2. Coordinator lưu **có giới hạn** các chunk hoàn thành sớm.
3. Chỉ phát chunk theo thứ tự tiếp theo được yêu cầu; chờ chunk còn thiếu hoặc xử lý timeout.
4. Giải phóng buffer sau khi chunk đã phát/commit.

**Không được giả định** một bộ nhớ reorder có thể giữ vô hạn nếu một chunk rất chậm trong khi hàng nghìn chunk sau đã hoàn tất. Cần giới hạn in-flight, kích thước kết quả và chính sách khi task treo.

### So sánh kết quả và thứ tự

| Hợp đồng đầu ra | Cách so phù hợp |
|---|---|
| Bảng tổng theo khóa, không yêu cầu thứ tự hàng | So `Map<Key,Stats>` theo khóa và giá trị |
| File báo cáo chuẩn để tính checksum | Sort khóa, chuẩn hóa định dạng số/time và newline trước khi so |
| Stream event đúng thứ tự nguồn | So `sourceOrdinal`/offset, không dựa vào thứ tự completion |
| Top K có điểm đồng hạng | Có comparator kèm tie-break ID ổn định |
| Join nhiều-một | So số hàng, khóa và giá trị sau join; chú ý thứ tự nếu được cam kết |

Với floating point `double`, các phép cộng song song có thể được nhóm khác nhau nên khác ở vài bit; nếu báo cáo tiền phải khớp chính xác, nên dùng `BigDecimal` hoặc số nguyên theo minor unit, không đặt một tolerance lớn tùy tiện.

## 15. Lỗi một chunk và nguyên tắc không công bố kết quả dở dang

Trong chương trình ví dụ, một task thất bại khiến `Future.get()` ném lỗi, coordinator không trả kết quả tổng và không có bước publish sink. Đây là chính sách an toàn cho báo cáo batch **all-or-nothing**.

Trong hệ thống thực, cần phân biệt:

| Loại lỗi | Ví dụ | Chính sách |
|---|---|---|
| Dữ liệu không hợp lệ | Amount sai format, ID thiếu, timestamp sai | Reject/quarantine có mã lỗi; phạm vi reject theo hợp đồng |
| Lỗi tạm thời | Mạng chập chờn, dịch vụ `503`, I/O timeout | Retry có giới hạn/backoff, không lặp vô hạn |
| Lỗi tài nguyên | OOM, disk full, queue quá tải | Giảm tải/fail an toàn, không tiếp tục publish kết quả thiếu |
| Lỗi code | `NullPointerException`, merge sai | Fail job, điều tra, đối chiếu trước chạy lại |
| Task chạy treo | Remote lookup không timeout | Deadline, hủy, khôi phục hoặc đưa vào retry queue |
| Sink ghi một phần | Một số chunk đã ghi, chunk khác lỗi | Staging/transaction/versioned publish và idempotency |

### Mẫu publish hai giai đoạn

```mermaid
flowchart TD
    S[(Input snapshot)] --> T["Task chạy song song"]
    T --> P[(Staging theo jobId/chunkId)]
    P --> V{"Đủ task, đủ checksum và đối soát?"}
    V -->|Không| F["Fail/Retry hoặc giữ staging để điều tra"]
    V -->|Có| C["Commit / publish version mới"]
    C --> O[(Báo cáo đang có hiệu lực)]
```

Một chiến lược là mỗi task ghi partial vào staging có `(jobId,chunkId,attemptId)`, coordinator chỉ dùng **một attempt đã được chọn** của mỗi chunk và công bố output cuối khi tất cả chunk thành công. Không ghép cả partial attempt cũ và attempt mới nếu cùng mô tả một phần dữ liệu.

Nếu sink dùng `UPDATE total = total + partialSum` và retry lại chunk, tổng có thể bị cộng hai lần. Thay bằng idempotent upsert hoặc transaction có danh tính đóng góp đã được áp dụng, tùy yêu cầu hệ thống.

## 16. Retry, checkpoint và idempotency khi batch song song

### Mỗi chunk cần danh tính ổn định

Một `chunkId` có thể được tạo từ `jobId`, `sourceSnapshotId` và khoảng record/file/partition đã xác định. Khi retry, chunk đó vẫn đại diện cho **cùng tập dữ liệu**, không phải một chunk mới làm tăng tổng số bản ghi.

Một hệ thống checkpoint thường phải lưu:

- Snapshot hoặc ranh giới source được xác định.
- Danh sách chunk và trạng thái `PENDING/RUNNING/SUCCEEDED/FAILED`.
- Attempt/version đã được công nhận cho từng chunk.
- Định danh/checksum partial và số bản ghi đọc, hợp lệ, bị từ chối.
- Phiên bản merge/output đã được commit.

### Không kiểm tra thành công chỉ bằng “đã chạy hết vòng lặp”

Có thể job đã dispatch mọi chunk nhưng còn một `Future` chưa hoàn tất hoặc đã thất bại. Chỉ công bố kết quả khi tất cả chunk dự kiến có trạng thái thành công hợp lệ, đã được merge đúng một lần và số liệu đối soát khớp.

### Tách exactly-once thành các phần có thể chứng minh

1. **Exactly-once ownership:** mỗi record nguồn thuộc đúng một chunk theo snapshot.
2. **Idempotent task result:** retry cùng chunk không sinh đóng góp có hiệu lực gấp đôi.
3. **Exactly-once merge/commit:** coordinator chỉ nhận một partial hợp lệ/chunk và output cuối có cơ chế commit nhất quán.
4. **Consumer semantics:** downstream không coi nhiều bản snapshot của cùng kỳ là nhiều giao dịch mới.

Một pipeline có thể xử lý task **at least once** nhưng cho output nghiệp vụ không bị đếm trùng nhờ idempotency. Không tuyên bố “exactly-once end-to-end” nếu chưa xác minh source, state, sink và giao thức commit.

## 17. Batch song song, streaming và xử lý phân tán

| Tiêu chí | Batch song song trong một JVM | Streaming | Xử lý phân tán |
|---|---|---|---|
| Đầu vào | Tập hữu hạn, file/snapshot/chunk | Dòng liên tục, offset và window | Nhiều shard/file và worker trên nhiều node |
| Đơn vị xử lý | Task chunk có điểm kết thúc | Event, micro-batch hoặc cửa sổ | Task phân vùng, shuffle, stages |
| State | Local map, coordinator merge | Keyed/window state, TTL, watermark | State/store phân tán, network shuffle |
| Thứ tự | Gắn `chunkIndex`/ordinal nếu cần | Thứ tự theo partition/key/event time | Không mặc nhiên có thứ tự toàn cục |
| Thất bại | Retry chunk/process | Replay event, checkpoint | Retry task/node, duplicate attempts |
| Bottleneck | CPU, heap, disk và sink một máy | Backpressure, state, lateness | Network, skew, shuffle, disk, quota cụm |

Chạy `parallelStream()` trên một máy **không biến** chương trình thành một hệ xử lý phân tán. Nó không tự cung cấp shuffle giữa máy, lưu state bền vững, checkpoint hay xử lý node chết.

Streaming dùng micro-batch cũng có thể chia dữ liệu thành nhiều phần, nhưng khác batch hữu hạn ở việc **không có kết thúc tự nhiên** và phải xác định cửa sổ/event time, watermark, dữ liệu đến muộn, cập nhật hoặc rút kết quả. Một bản ghi đến trễ có thể làm thay đổi kết quả cửa sổ đã phát, không chỉ tăng thêm một chunk trong batch.

Trong phân tán, cùng khóa `customerId` có thể xuất hiện trên nhiều node; để tổng hợp đúng phải gửi partial đến điểm merge theo cùng khóa hoặc dùng chiến lược tương đương. Quota và concurrency phải được tính **toàn cụm**, không chỉ theo một worker. Ví dụ 20 node, mỗi node 8 lookup đồng thời, có thể tạo 160 request in-flight vào cùng dịch vụ.

## 18. Đo hiệu năng và lập kế hoạch tài nguyên

### Chỉ số quan sát đề xuất

| Metric | Câu hỏi cần trả lời |
|---|---|
| `recordsRead`, `recordsValid`, `recordsRejected` | Mỗi record có được phân loại đúng một lần? |
| `chunkCount`, `chunkSizeBytes` | Có chunk quá lớn/nhỏ hay lệch không? |
| `activeWorkers`, `inFlightTasks`, `queueDepth` | Có giữ đúng giới hạn song song và backpressure? |
| `taskLatencyP50/P95/P99`, `longestTaskLatency` | Có skew hoặc task treo gây kéo dài job? |
| `partialRows`, `mergeOperations`, `mergeLatency` | Bước merge có trở thành điểm nghẽn? |
| `heapUsed`, `GC pause`, `spillBytes` | Bộ nhớ/chunk/state có quá tải? |
| `sourceReadBytes/s`, `sinkWriteBytes/s` | Nguồn/sink có bão hòa? |
| `retries`, `failedChunks`, `duplicateAttempts` | Lỗi/replay có làm tăng công việc? |
| `recordsAfterFilter` và `sumGroupCounts` | Kết quả tổng hợp có đủ số bản ghi hợp lệ? |
| `outputChecksum` và `groupMismatchCount` | Kết quả song song có khớp oracle/phiên bản trước? |

Đo trên **cùng snapshot, cùng quy tắc parse/filter, cùng môi trường đủ ổn định**. Sau đó thử `workerCount=1,2,4,...` và các giá trị `rowsPerChunk` khác nhau. Đo **thời gian từ đầu đến output đã commit**, không chỉ thời gian worker hoàn tất mà bỏ qua merge và ghi sink.

### Hiệu năng không tăng tuyến tính mãi

Nếu nguồn là một ổ đĩa chậm, nhiều worker có thể tranh chấp I/O và khiến job chậm hơn. Nếu mỗi chunk chỉ gồm ba dòng, chi phí scheduling có thể lớn hơn thời gian xử lý dữ liệu. Nếu merge cần giữ `Map` quá lớn, tăng worker làm nhiều partial đồng thời và GC nặng hơn.

Một cấu hình tốt là kết quả của **đo và đối soát**, không phải công thức cố định “số thread bằng hai lần số lõi”.

## 19. Bộ kiểm thử tính đúng và tính chịu lỗi

| Ca thử | Dữ liệu / điều kiện | Kỳ vọng |
|---|---|---|
| Input rỗng | `[]` | Không task, kết quả rỗng và count 0 |
| Nhỏ hơn chunk | 2 record, chunk size 10 | Một task, không mất record |
| Không chia hết chunk | 10 record, chunk size 3 | Chunk cuối 1 record vẫn được xử lý |
| Chia đúng bội | 12 record, chunk size 3 | Bốn chunk, không có chunk rỗng thừa |
| Một khách ở nhiều chunk | `c-01` lặp lại ở 4 chunk | Merge cùng khóa đúng `sum/count` |
| Worker hoàn thành khác thứ tự | Giả lập một task ngủ lâu hơn | Tổng cuối như tuần tự; output thứ tự theo hợp đồng |
| `workerCount=1` vs 2/3/4 | Cùng snapshot | `Summary` giống nhau |
| `maxInFlight=1` vs 3 | Cùng snapshot | Không đổi kết quả; queue không vượt hạn |
| Một bản ghi `PENDING` | Hợp lệ nhưng không đóng góp | Đếm `notPaid`, không cộng doanh thu |
| Bản ghi amount sai scale/null | Task ném lỗi | Không công bố output như thành công |
| Cùng `paymentId` ở hai chunk | Replay nguồn | Bị phát hiện hoặc xử lý theo dedup toàn cục |
| Khóa nóng và chunk rất lệch | Một worker làm lâu | Có metric skew, job không OOM |
| Một task lỗi giữa chừng | Exception tại chunk 2 | Coordinator không trả tổng thành công |
| Retry cùng chunk | Một partial gửi hai lần | Chỉ một attempt được merge/commit |
| Sink ghi xong rồi timeout | Retry publish | Không ghi trùng theo quy tắc idempotency |
| `COUNT(DISTINCT)` xuyên chunk | ID nằm ở hai chunk | Không cộng distinct-count cục bộ sai |
| Join cùng khóa nhiều hàng | Quan hệ một-nhiều | Bảo toàn cardinality đúng hợp đồng |
| Nhiều kiểu vùng thời gian | Ngày nghiệp vụ ở hai worker | Dùng cùng `ZoneId` và event time |
| Nhiều file kết quả | Output từ các task độc lập | Chỉ publish khi đầy đủ, có manifest và checksum |

### Các bất biến đối soát

Trong ví dụ không có reject/dedup:

\[
\mathrm{recordsScanned}=\mathrm{recordsPaid}+\mathrm{recordsNotPaid}.
\]

Và với mỗi payment `PAID` thuộc đúng một khách hàng:

\[
\sum_{k}\mathrm{groupCount}[k]=\mathrm{recordsPaid}.
\]

Với 12 payment mẫu: `12 = 10 + 2`, số nhóm là 3 và `4 + 3 + 3 = 10`. Tổng số tiền của các nhóm là `180.00+100.00+100.00=380.00 USD`.

Nếu có bản ghi lỗi validation, công thức cần thêm `recordsRejected` ở ranh giới đã công bố. Nếu có dedup, cần phân biệt số dòng nguồn và số payment duy nhất. Không tùy tiện so `recordsRead` với `sum(groupCount)` khi pipeline còn loại trùng/lọc.

### Property-based/metamorphic testing

Với một nguồn hợp lệ `R` và phép aggregate `F`, thử nhiều cách chia `R` thành chunk không chồng lặp:

\[
F(R)=\operatorname{merge}\big(F(R_1),F(R_2),\ldots,F(R_P)\big).
\]

Đổi kích thước chunk, số worker, thứ tự hoàn thành và cách nhóm merge phải cho cùng giá trị nghiệp vụ **khi phép merge thực sự kết hợp/giao hoán**. Test không chỉ hai phiên bản dùng chung helper — nên có bộ dữ liệu nhỏ có đáp án tính tay và kiểm tra từng khóa.

## 20. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Submit hàng triệu task vào pool không giới hạn queue | Heap tăng, GC/OOM | Max in-flight và bounded queue |
| Dùng `parallelStream().forEach` sửa `HashMap` chung | Race/lost updates | Partial state riêng và merge |
| Chia chunk theo dòng nhưng dedup riêng từng chunk | Trùng ID xuyên chunk lọt qua | Global dedup hoặc phân vùng theo ID |
| Worker tự ghi đè tổng theo `customerId` | Last writer wins, mất đóng góp | Merge `sum/count` bằng coordinator/transaction |
| Chỉ ghi kết quả của chunk hoàn thành nhanh | Bỏ dữ liệu của chunk chậm | Chờ đủ task và publish có kiểm soát |
| `limit` hoặc `sorted` độc lập mỗi chunk rồi nối | Không đúng ngữ nghĩa toàn cục | Global merge/selection với comparator và order |
| Cộng average của các chunk rồi chia số chunk | Sai khi mỗi chunk có count khác nhau | Giữ `sum` và `count` |
| Dùng `double` để đối soát tiền chính xác | Sai khác do thứ tự cộng | `BigDecimal` và rounding quy ước |
| Thêm worker khi disk/source/sink đã nghẽn | Cạnh tranh và tăng latency | Đo bottleneck rồi cân chỉnh |
| Retry chunk thành partial mới được cộng thêm | Double-count | Chunk ID + attempt/version + idempotent commit |
| Hủy pool nhưng tưởng mọi task đã dừng ngay | Task có thể còn chạy | Timeout, interrupt handling, awaitTermination |
| Kết quả theo completion order thay vì input order | Thứ tự xuất thay đổi | `chunkIndex`/ordinal và reorder có giới hạn |
| Source đang bị sửa trong lúc chia | Mỗi task thấy snapshot khác | Snapshot isolation/phiên bản nguồn |
| Không đo reject/quarantine | Bản ghi lỗi bị mất âm thầm | Tách đường lỗi và đối soát theo stage |

## 21. Quy trình triển khai an toàn

1. **Chốt hợp đồng dữ liệu:** nguồn snapshot, record identity, khóa nhóm, điều kiện lọc, xử lý lỗi và yêu cầu thứ tự.
2. **Chứng minh phép chia:** chunk/partition phải bao phủ nguồn và có ranh giới không chồng lặp; giải thích phụ thuộc xuyên chunk.
3. **Chọn partial state:** chỉ giữ dữ liệu cần merge, ví dụ `(sum,count)`; với distinct/join/top K phải thiết kế thêm.
4. **Cài đặt phiên bản tuần tự chuẩn:** có test và dữ liệu nhỏ tính tay để làm oracle.
5. **Tách worker-state khỏi coordinator-state:** task chỉ sửa state cục bộ hoặc keyed state có owner rõ.
6. **Đặt hạn mức:** số worker, byte/rows mỗi chunk, in-flight, queue, RAM, I/O, kết nối và thời gian chờ.
7. **Định nghĩa failure và retry:** chunk ID, snapshot, attempt, timeout, checkpoint, partial staging và publish/commit.
8. **Đối chiếu tính đúng:** thử nhiều cách chia và lịch chạy, so theo khóa/số lượng/thứ tự; thử duplicate và lỗi.
9. **Đo trên tải thật:** CPU, GC, disk, skew, queue, merge và throughput end-to-end.
10. **Chỉ tăng concurrency khi có lợi:** tối ưu dựa trên số liệu nhưng không thay đổi hợp đồng nghiệp vụ.

Kết quả thiết kế nên trả lời: **“một bản ghi thuộc task nào, worker nào sở hữu state, partial nào được merge, khi lỗi có thể retry ra sao, và điều gì chứng minh kết quả đầy đủ?”**

## 22. Bài tập vận dụng

**Bài 1 — Mô phỏng phân vùng.** Cho 13 payment, chia chunk size 5. Hãy liệt kê ba khoảng `[start,end)`, số bản ghi từng chunk và chứng minh mỗi bản ghi được giao đúng một lần. Thử chia cùng nguồn thành chunk size 3 và kiểm tra tổng cuối.

**Bài 2 — Tăng tốc Java 17.** Mở rộng `ParallelBatchExample` để tạo 100.000 payment hợp lệ với 1.000 khách hàng. Chạy `workerCount=1,2,4` và `rowsPerChunk=100,1000,10000`, kiểm tra kết quả bằng baseline và đo thời gian toàn bộ `parallelBatch`.

**Bài 3 — Dedup xuyên chunk.** Một `paymentId=p-10` xuất hiện ở cuối chunk A và đầu chunk B do retry. Hãy thiết kế bước dedup toàn cục hoặc phân vùng theo ID để không cộng tiền hai lần. Giải thích vì sao chỉ gọi `distinct()` bên trong từng worker không đủ.

**Bài 4 — Phụ thuộc thứ tự.** Một pipeline cần giữ **sự kiện đầu tiên theo encounter order** của mỗi `orderId`. Khi các chunk hoàn thành sai thứ tự, điều kiện gì phải có để chọn đúng bản ghi đầu? Thiết kế metadata `sourceOrdinal` và bước merge theo key.

**Bài 5 — Retry và sink.** Chunk 7 ghi partial vào database rồi worker chết trước checkpoint. Điều phối viên chạy lại chunk 7 và nhận thêm một partial. Hãy thiết kế `jobId/chunkId/attemptId` và bước commit sao cho chỉ một partial được hợp nhất. Đối chiếu ưu/nhược của upsert absolute total và cộng delta idempotent.

**Bài 6 — Skew.** 60% giao dịch thuộc một khách hàng; nếu `hash(customerId) mod 4`, worker nào có thể trở thành nút thắt? Đề xuất cách dùng local partial aggregate, salting rồi merge hai cấp hoặc chia task động, nêu giả định để không làm sai kết quả.

**Bài 7 — CPU-bound vs I/O-bound.** Một job đọc 8 file lớn, cần parse/normalize và enrich qua một dịch vụ giới hạn 50 request/giây. Chọn riêng hạn mức worker, `maxInFlight`, batch size và rate limiter; nêu vì sao tăng thread không bảo đảm tăng throughput khi API đã chạm quota.

**Bài 8 — Đối soát có lỗi.** Một nguồn 1.000 dòng gồm 950 hợp lệ, 30 sai định dạng và 20 duplicate theo ID; trong 950 dòng hợp lệ có 600 `PAID`. Định nghĩa ranh giới các bước validation/dedup/filter để viết phương trình đối soát chính xác, tránh cộng hoặc trừ cùng một nhóm hai lần.

### Ghi nhớ

**Chạy song song các phần dữ liệu độc lập chỉ an toàn khi phạm vi mỗi phần rõ ràng, worker không tranh chấp trạng thái và bước hợp nhất bảo toàn ngữ nghĩa toàn nguồn.** Với Java, có thể giới hạn worker và task in-flight, tính partial `(sum,count)` riêng rồi merge có kiểm chứng. Số worker nhiều không tự bảo đảm chạy nhanh hoặc đúng: phải kiểm soát bộ nhớ, I/O, skew, thứ tự, retry, checkpoint và publish kết quả. Hãy so từng nhóm và số lượng với bản tuần tự trước khi tối ưu hiệu năng.

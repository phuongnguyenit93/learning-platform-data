# Kiểm thử tải với kích thước và phân bố dữ liệu đại diện

## 1. Bài toán: nhiều bản ghi chưa chắc là tải thật

Trong **DATA_PROCESSING**, một pipeline thường đọc dữ liệu, chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections, Stream API hoặc hệ thống batch, streaming, xử lý phân tán. Kiểm thử với vài bản ghi nhỏ và đáp án tính tay giúp chứng minh logic đúng; **kiểm thử tải** giúp trả lời logic ấy còn đúng, kịp thời và ổn định khi số lượng, tốc độ đến và **phân bố dữ liệu** giống môi trường sử dụng thực tế hay không.

Giả sử hai tập đều có **10 triệu sự kiện**:

- **Tập A:** 10 triệu sự kiện được phân đều cho 100.000 khách hàng, kích thước mỗi sự kiện gần như nhau.
- **Tập B:** 80% sự kiện thuộc 1% khách hàng, một số sự kiện rất lớn, sự kiện đến dồn thành đợt và có cập nhật muộn.

Hai tập có cùng số lượng nhưng rất khác nhau khi thực thi: với phép `groupingBy`, tập B có thể tạo khóa nóng (hot key), lệch tải giữa các worker, tăng hàng đợi và độ trễ đuôi. Với join, tỷ lệ trùng khóa cao có thể làm số hàng sau join tăng đột biến. Với cửa sổ thời gian, sự kiện đến muộn có thể buộc pipeline cập nhật trạng thái cũ.

**Ý chính:** Tập kiểm thử đại diện cần mô tả **độ lớn, phân bố, thứ tự, nhịp đến, khóa, lỗi và trạng thái**, thay vì chỉ tăng `N` từ 1.000 lên 1.000.000.

### Sau bài học, người học có thể

- Lập hồ sơ workload (workload profile) cho pipeline dữ liệu thực tế.
- Thiết kế bộ dữ liệu kiểm thử theo kích thước, cardinality, skew, độ rộng record và biến động theo thời gian.
- Đo throughput, latency, tài nguyên, backlog và tính đúng khi tải tăng.
- Tổ chức kịch bản batch, streaming và xử lý phân tán, phân biệt lỗi tính toán với giới hạn tài nguyên.
- Sinh tải có seed cố định bằng Java, ghi lại kết quả và tìm nguyên nhân nghẽn.
- Đưa ra ngưỡng chấp nhận phù hợp với mục tiêu nghiệp vụ, thay vì chỉ báo “chạy được”.

## 2. Xác định mục tiêu và ranh giới hệ thống

Trước khi phát tải, viết ra câu trả lời cho bốn câu hỏi:

1. **Đơn vị công việc là gì?** Một bản ghi nguồn, một sự kiện sau khi parse, một dòng sau join hay một nhóm được cập nhật? Nếu đếm khác cấp, các con số throughput không so sánh được.
2. **Đường đi nào được đo?** Chỉ hàm Java trong bộ nhớ, toàn bộ pipeline từ nguồn đến đích, hay cả mạng, kho lưu trữ, checkpoint và hệ thống nhận sự kiện?
3. **Mức tải mong muốn là gì?** Tổng số bản ghi cần xử lý (batch), tốc độ trung bình/đỉnh (streaming), số partition/worker, số khóa và lưu lượng byte.
4. **Tiêu chí đạt là gì?** Deadline xử lý, độ trễ phần trăm vị, bộ nhớ, sự kiện lỗi, tính chính xác, khả năng phục hồi và độ trễ tồn đọng (lag).

Ví dụ minh họa **mục tiêu giả định** cho một pipeline cập nhật doanh thu theo khách hàng:

| Mục tiêu | Ngưỡng giả định để xây test | Cách kiểm chứng |
|---|---:|---|
| Batch hoàn thành | 10 triệu dòng trong tối đa 5 phút | Đồng hồ wall-clock, bao gồm đọc và ghi |
| Streaming input ổn định | 20.000 sự kiện/giây trong 30 phút | Đếm event do nguồn thực sự phát |
| Streaming peak | 50.000 sự kiện/giây trong 60 giây | Đếm event đến, đo lag và thời gian hồi phục |
| Độ trễ đầu-cuối ở tải ổn định | p95 ≤ 500 ms, p99 ≤ 2 giây | Timestamp từ lúc nhận/ingest đến lúc output có hiệu lực |
| Độ chính xác | Không thiếu, nhân đôi hoặc sai tổng ngoài chính sách đã công bố | Đối soát `count`, `sum`, khóa nhóm và ID |
| An toàn tài nguyên | Không OOM, không tăng state vô hạn sau khi tải giảm | Heap, GC, state store, queue và spill |

**Đây chỉ là ví dụ thiết lập SLO**, không phải ngưỡng chung cho mọi hệ thống. Với batch không có yêu cầu phản hồi tức thời, ưu tiên deadline và throughput; với streaming tương tác, độ trễ và lag thường quan trọng hơn. Ngưỡng phải dựa trên nghiệp vụ, tài nguyên và cam kết vận hành thật.

Khi dùng p95/p99, cần nói rõ **độ trễ của cái gì**. p99 của thời gian chạy hàm `map` khác p99 từ thời điểm sự kiện được nhận đến khi kết quả có thể truy vấn ở đích. Tránh báo một con số “latency” không định nghĩa điểm bắt đầu/kết thúc.

## 3. Lập hồ sơ dữ liệu đại diện

### 3.1. Những chiều cần mô tả

| Chiều dữ liệu/tải | Điều cần quan sát ở nguồn | Tác động đến pipeline |
|---|---|---|
| Kích thước `N` | Số record mỗi file, lô, giờ/ngày | Thời gian đọc, CPU, tổng lượng dữ liệu |
| Kích thước byte | Trung bình, p95/p99, record lớn nhất | Băng thông, serialization, heap, GC |
| Cardinality khóa | Số `customer_id`, `sku`, khóa join/nhóm duy nhất | Kích thước hash map, state, index |
| Phân bố tần suất | Khóa phổ biến nhất, top 1%/5%, đuôi dài | Hot key, mất cân bằng partition/worker |
| Phân bố giá trị | Giá trị 0, âm, lớn, ngoại lệ, độ chính xác | Tính đúng sum/average, overflow |
| Thiếu/sai dữ liệu | `null`, đơn vị sai, record không hợp lệ | Nhánh filter, vùng cách ly, chi phí validation |
| Khóa join | Tỷ lệ tìm thấy, khóa trùng, fan-out | Số hàng trung gian, bộ nhớ và độ trễ |
| Thời gian sự kiện | Phân bố event time, trễ đến, out-of-order | State cửa sổ, watermark, cập nhật lại |
| Nhịp đến | Ổn định, theo giờ, burst, đồng thời | Backpressure, backlog, hàng đợi |
| Trùng lặp và sửa đổi | Event retry, replay, update/retraction | Deduplication, idempotency, tổng hợp chính xác |
| Cấu hình thực thi | Số worker, thread, partition, heap, sink | Độ song song và điểm nghẽn |

**Cardinality khác phân bố tần suất.** Hai tập đều có 50.000 khóa có thể tiêu thụ bộ nhớ trạng thái tương đương nhau trong một phép `groupBy`, nhưng tập mà một khóa nhận 60% sự kiện có thể làm một partition nghẽn dù các partition khác nhàn rỗi.

**Kích thước logic khác kích thước bộ nhớ.** Một triệu JSON record trung bình 300 byte tương đương khoảng 300 MB dữ liệu thô (hệ thập phân), nhưng biểu diễn thành object Java, `String`, boxed key, hash table và các bản sao trung gian có thể cần nhiều bộ nhớ hơn. Không ước lượng heap bằng kích thước file nhân một hệ số cố định mà thiếu đo đạc.

### 3.2. Tìm phân bố thực tế từ dữ liệu đã được phép dùng

Trước khi tạo fixture, thống kê trên dữ liệu nguồn hoặc mẫu đã được xử lý an toàn:

- `count(*)`, số byte, p50/p95/p99 kích thước dòng, số lượng khóa duy nhất.
- Top khóa và tỷ trọng event của nhóm top 1%, top 5%; số record/khóa ở phần đuôi.
- `null_rate`, `invalid_rate`, `duplicate_rate`, số record không tìm được khóa join.
- Số event mỗi giây/phút, các đỉnh theo lịch và độ dài từng đợt tăng tải.
- Phân bố độ trễ `ingest_time − event_time` để chọn tập dữ liệu đến muộn.
- Phân bố theo tenant, loại sự kiện, phiên bản schema, miền giá trị và quy tắc nghiệp vụ.

Nếu không thể dùng dữ liệu thật, tạo **dữ liệu tổng hợp (synthetic)** từ các thống kê đã được phép chia sẻ; giữ đúng tỷ trọng và tương quan cần thiết. Không lấy giá trị nhận dạng nhạy cảm của người dùng rồi đưa nguyên xi vào bộ kiểm thử.

Ví dụ, khách hàng có nhiều sự kiện cũng có thể tạo giỏ hàng lớn, hoặc một loại sự kiện thường phát sinh muộn. Nếu sinh ngẫu nhiên độc lập tất cả trường, các mối liên hệ ấy sẽ biến mất, khiến kết quả kiểm thử lạc quan.

### 3.3. Các phân bố nên kiểm thử

| Mẫu | Đặc trưng | Lỗi/nút thắt thường phát lộ |
|---|---|---|
| Đồng đều (uniform) | Sự kiện phân đều giữa các khóa | Baseline CPU và cấu trúc nhóm |
| Lệch (skewed) | 80% sự kiện tập trung ở 1% khóa | Partition nóng, worker chậm |
| Khóa mới liên tục | Cardinality tăng theo thời gian | State/hash map phình, áp lực GC |
| Giá trị đuôi dài | Một số record rất lớn hoặc số đo cực lớn | Serialization, buffer, overflow |
| Dữ liệu bẩn | Có null, sai đơn vị, thiếu khóa join | Nhánh lỗi, dead-letter queue/quarantine |
| Nhiều-nhiều khi join | Một khóa bên trái khớp nhiều hàng bên phải | Phình số hàng trung gian |
| Out-of-order | Event time và thời gian nhận khác nhau | Watermark, cửa sổ, retention |
| Burst | Đến dồn 5–10 lần tốc độ nền trong thời gian ngắn | Queue, backpressure, thời gian phục hồi |

Không có một “phân bố đại diện” duy nhất cho mọi ngày. Nên có baseline cho tải thường thấy, tải đỉnh có thể xảy ra và một số trường hợp đối nghịch để biết biên an toàn.

## 4. Lập ma trận kích thước và phân bố

Thay vì chạy một phép benchmark với tham số `N`, xây ma trận có **giả thuyết riêng cho từng kịch bản**.

Bảng sau là **số liệu minh họa để thiết kế bài thực hành**, cần thay bằng profile thực tế khi triển khai:

| Kịch bản | Số sự kiện | Khóa nhóm | Phân bố | Mục tiêu quan sát |
|---|---:|---:|---|---|
| S0 – sanity | 20 | 4 | Có dữ liệu sai, trùng và đúng | Đối soát bằng tay |
| S1 – baseline | 100.000 | 1.000 | Uniform, record nhỏ | Kết quả và throughput cơ sở |
| S2 – representative | 1.000.000 | 50.000 | 80% event vào 1% khóa | Hot key, heap, GC |
| S3 – high cardinality | 1.000.000 | 800.000 | Nhiều khóa gần duy nhất | State và chi phí hash |
| S4 – wide records | 1.000.000 | 50.000 | p99 record lớn, payload biến độ dài | Byte throughput, parse/GC |
| S5 – burst | 5.000.000 | 50.000 | Đầu vào tăng đột ngột | Backlog, thời gian hồi phục |
| S6 – dirty and late | 1.000.000 | 50.000 | 2% invalid; 3% late; có duplicate | Lỗi, dedup, cập nhật cửa sổ |
| S7 – join fan-out | 100.000 khóa join | Theo hợp đồng | Một số khóa khớp nhiều dòng | Số hàng sau join, peak memory |

**Không nhất thiết thử toàn bộ tổ hợp** của các chiều; số trường hợp sẽ tăng rất nhanh. Trước tiên thay đổi một chiều để tìm quan hệ nguyên nhân – kết quả, sau đó kết hợp những chiều thực tế có tương quan như skew + burst, high cardinality + late events, wide rows + join fan-out.

Số lượng **khóa có thể xuất hiện** (key space) khác số khóa **thật sự đã xuất hiện** trong một lần chạy. Cần ghi cả hai, vì state của phép nhóm dựa trên khóa được nhìn thấy, không chỉ tham số cấu hình của bộ sinh.

## 5. Tạo oracle nhỏ trước khi mở rộng dữ liệu

Dù đang kiểm thử tải, **đúng dữ liệu** là một điều kiện bắt buộc. Dùng một fixture đủ nhỏ để tính tay các phép transform, filter, join và aggregate, sau đó mới mở rộng lên hàng triệu event.

Giả sử mỗi event có `event_id`, `customer_id`, `amount_cents` và `status`; nghiệp vụ chỉ tổng hợp các event `VALID` và đếm `event_id` duy nhất. Một event replay giống hệt được coi là bản phát lại.

| Thứ tự nhận | Event ID | Khách hàng | Amount (cent) | Status | Quyết định |
|---|---|---|---:|---|---|
| 1 | E1 | C1 | 1.000 | VALID | Nhận |
| 2 | E2 | C1 | 500 | VALID | Nhận |
| 3 | E3 | C2 | 700 | VALID | Nhận |
| 4 | E4 | C1 | 900 | CANCELLED | Loại |
| 5 | E5 | C2 | 300 | VALID | Nhận |
| 6 | E3 | C2 | 700 | VALID | Replay: không tính thêm |

Đáp án tính tay sau lọc và deduplicate:

| Nhóm | `countDistinct(event_id)` | `sum(amount_cents)` |
|---|---:|---:|
| C1 | 2 | 1.500 |
| C2 | 2 | 1.000 |
| **Tổng** | **4** | **2.500** |

Có 6 lần nhận, 5 ID khác nhau và 4 event hợp lệ duy nhất; 1 event bị loại theo status, 1 event hợp lệ là bản phát lại. Khi chạy với tải lớn, phép kiểm tra cũng phải phân biệt **lần nhận**, **event duy nhất**, **event hợp lệ** và **output đã được ghi thành công**.

Cần biết trước chính sách với các event cùng ID nhưng payload khác nhau: chọn phiên bản mới nhất, cập nhật bằng hiệu số/retraction, hay từ chối xung đột. Không âm thầm lấy hàng đầu tiên nếu hợp đồng không nói rõ.

## 6. Ví dụ Java 17: sinh workload tái lập được và đo aggregation

Ví dụ dưới đây tạo event theo seed cố định bằng `SplittableRandom`, cho phép đổi số bản ghi, số khóa và dạng phân bố. Nó thực hiện nhánh lọc đơn giản rồi cập nhật `HashMap` theo khách hàng. Dùng kiểu `long` lưu số tiền theo cent để tránh sai số `double` trong ví dụ; `Math.addExact` giúp phát hiện overflow.

Ví dụ cố tình giữ trong một tiến trình và một thread để tập trung vào **ảnh hưởng của cardinality và skew đối với một phép groupBy trong bộ nhớ**. Nó là thí nghiệm học tập, chưa phải phép đo đầu-cuối của Kafka, database, network, join hay cluster. Để đo hệ thống thật, cần phát nguồn bên ngoài và quan sát sink, state store, queue và worker.

```java
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.SplittableRandom;

public class RepresentativeLoadProbe {
    record Event(long eventId, int customerId, long amountCents, boolean valid) {}

    static final class Aggregate {
        long count;
        long sumCents;

        void add(long amountCents) {
            count = Math.addExact(count, 1);
            sumCents = Math.addExact(sumCents, amountCents);
        }
    }

    record Result(
            long generated, long accepted, long sumCents,
            int distinctGroups, double elapsedSeconds) {}

    static Result run(long n, int keySpace, boolean skewed, long seed) {
        if (n <= 0 || keySpace < 100) {
            throw new IllegalArgumentException("n > 0 and keySpace >= 100 required");
        }

        SplittableRandom random = new SplittableRandom(seed);
        Map<Integer, Aggregate> byCustomer = new HashMap<>();
        int hotKeys = Math.max(1, keySpace / 100); // 1% key space
        long accepted = 0;
        long expectedSum = 0;

        long startNanos = System.nanoTime();

        for (long id = 0; id < n; id++) {
            int customerId;
            if (!skewed) {
                customerId = random.nextInt(keySpace);
            } else if (random.nextInt(100) < 80) {
                customerId = random.nextInt(hotKeys); // 80% events: hot keys
            } else {
                customerId = random.nextInt(hotKeys, keySpace);
            }

            long amount = random.nextLong(100, 10_001);
            boolean valid = random.nextInt(100) >= 2; // ~2% invalid
            Event event = new Event(id, customerId, amount, valid);

            if (!event.valid()) {
                continue;
            }

            accepted = Math.addExact(accepted, 1);
            expectedSum = Math.addExact(expectedSum, event.amountCents());
            byCustomer.computeIfAbsent(
                    event.customerId(), unused -> new Aggregate()
            ).add(event.amountCents());
        }

        double elapsedSeconds =
                (System.nanoTime() - startNanos) / 1_000_000_000.0;

        // Kiểm tra không làm rơi/nhân đôi số đo qua quá trình group.
        long actualCount = 0;
        long actualSum = 0;
        for (Aggregate agg : byCustomer.values()) {
            actualCount = Math.addExact(actualCount, agg.count);
            actualSum = Math.addExact(actualSum, agg.sumCents);
        }
        if (actualCount != accepted || actualSum != expectedSum) {
            throw new AssertionError(
                    "Aggregation mismatch: expected count=" + accepted
                    + ", sum=" + expectedSum
                    + "; actual count=" + actualCount
                    + ", sum=" + actualSum);
        }

        return new Result(n, accepted, actualSum,
                byCustomer.size(), elapsedSeconds);
    }

    public static void main(String[] args) {
        long n = args.length > 0 ? Long.parseLong(args[0]) : 1_000_000;
        int keys = args.length > 1 ? Integer.parseInt(args[1]) : 50_000;
        boolean skew = args.length > 2
                ? Boolean.parseBoolean(args[2]) : true;

        // Warm-up nhỏ: làm nóng các đường chạy phổ biến của JVM.
        run(30_000, 1_000, false, 7);
        Result result = run(n, keys, skew, 42);

        System.out.printf(Locale.ROOT,
                "input=%d accepted=%d groups=%d sumCents=%d%n",
                result.generated(), result.accepted(),
                result.distinctGroups(), result.sumCents());
        System.out.printf(Locale.ROOT,
                "elapsed=%.3f s; generatedThroughput=%.0f events/s%n",
                result.elapsedSeconds(),
                result.generated() / result.elapsedSeconds());
    }
}
```

Thử ba cấu hình tham khảo (các số sau là **tham số chạy**, không phải kết quả benchmark):

```text
java RepresentativeLoadProbe 100000 1000 false
java RepresentativeLoadProbe 1000000 50000 true
java RepresentativeLoadProbe 1000000 800000 false
```

Trong các lần chạy, giữ cùng môi trường/JDK/heap và ghi lại `input`, `accepted`, `groups`, `elapsed`, throughput, CPU, heap và GC. Nếu muốn khảo sát chỉ ảnh hưởng của phân bố, giữ nguyên `N` và `keySpace` rồi đổi `skew=false/true`; so sánh các lần chạy lặp lại, không kết luận từ một số đơn lẻ.

### Điểm cần hiểu khi diễn giải ví dụ

1. **Tỷ trọng hot key**: với `skew=true`, về mặt bộ sinh khoảng 80% event hướng đến 1% khóa; tỷ trọng từng lần chạy dao động nhẹ do ngẫu nhiên. Chế độ `false` chọn khóa đồng đều.
2. **Phép kiểm tra tổng sau khi group** xác minh phép gom nhóm không làm mất số lượng và tổng so với các bộ đếm được cập nhật trong cùng vòng lặp. Nó **không thay thế oracle tính tay độc lập** và không thể tự phát hiện một quy tắc lọc bị hiểu sai.
3. **`distinctGroups`** phản ánh số khóa thực tế được nhìn thấy sau lọc; nó thường nhỏ hơn tham số `keySpace`.
4. **`generatedThroughput`** bao gồm cả chi phí sinh event, lọc và tổng hợp trong cùng JVM. Kết quả này **không phải throughput của một pipeline sản xuất**, và không đo latency của từng event, mạng hay khả năng chịu burst.
5. **`HashMap` và `Aggregate` ở đây không an toàn cho ghi đồng thời**. Nếu kiểm thử nhiều thread, cần thiết kế phân vùng khóa, aggregator riêng cho mỗi partition hoặc cơ chế đồng bộ đúng; không chia sẻ map này để đo rồi diễn giải lỗi race là kết quả nghiệp vụ.
6. **Một lần warm-up nhỏ chưa đủ cho đánh giá chính thức.** JVM có JIT, GC và trạng thái heap; khi benchmark nghiêm túc, cần nhiều lần chạy, giai đoạn làm nóng phù hợp, profiler và cấu hình ổn định.

Đối với phép toán mức hàm (microbenchmark), có thể dùng JMH để giảm sai lệch từ warm-up, dead-code elimination và cách đo JVM. Với **kiểm thử tải đầu-cuối**, dùng load generator bên ngoài và đo cả input, output, lag, CPU/GC và sink; không lấy số JMH làm cam kết throughput toàn hệ thống.

## 7. Đo đúng thứ cần đo

### 7.1. Throughput, latency, lỗi và tài nguyên

| Metric | Định nghĩa | Lưu ý |
|---|---|---|
| `input_rate` | Số sự kiện nguồn phát/giây | Phân biệt tốc độ dự định và thực sự phát |
| `accepted_rate` | Số sự kiện hợp lệ hệ thống tiếp nhận/giây | Có thể thấp hơn input vì lọc |
| `output_rate` | Số output hoặc update được commit/giây | Một output có thể đại diện nhiều event |
| `processing_latency` | Thời gian chạy phần xử lý đã định nghĩa | Không tính thời gian xếp hàng nếu đo trong hàm |
| `end_to_end_latency` | Từ mốc đầu vào quy định đến output có hiệu lực | Có queue, I/O, checkpoint tùy hệ thống |
| `backlog/consumer_lag` | Công việc chưa xử lý theo đơn vị cụ thể | Cần biết backlog đang tăng hay giảm |
| `error_rate` | Số lỗi / mẫu số được định nghĩa | Phân biệt lỗi dữ liệu bị từ chối hợp lệ với lỗi hệ thống |
| `heap/GC` | Heap used, allocation rate, pause time, GC count | Đo peak và xu hướng, không chỉ heap sau chạy |
| `state_size` | Số khóa, byte hoặc bản ghi state | Rất quan trọng với group/window/join |
| `CPU, disk, network` | Sử dụng tài nguyên theo worker | Tìm worker nóng hoặc sink nghẽn |

Nên quan sát **p50, p95, p99** (và giá trị tối đa khi phù hợp) thay vì chỉ average latency. Một pipeline trung bình rất nhanh vẫn có thể làm một phần người dùng/sự kiện chờ lâu vì pause GC hoặc partition nóng. p99 nghĩa là khoảng 99% mẫu đo có độ trễ không vượt mức percentile ước lượng; cần đủ mẫu và cùng định nghĩa phép đo để so sánh.

Trong kiểm thử tải **closed-loop**, client thường chờ xong mới phát việc tiếp theo. Khi hệ thống chậm, tải thực tế tự giảm và độ trễ xấu có thể bị che khuất. Nếu yêu cầu là “20.000 event/s bất kể response”, cần kiểm thử theo **open-loop/arrival-rate** và quan sát chênh lệch giữa tốc độ yêu cầu với tốc độ thực sự phát. Đo đúng **thời gian ở queue** để tránh tình trạng *coordinated omission* (chỉ đo những request/event đã có cơ hội chạy, bỏ qua thời gian chờ của phần còn lại).

### 7.2. Đọc backlog bằng tính toán đơn giản

Nếu nguồn phát `20.000 event/s` nhưng pipeline chỉ xử lý được `15.000 event/s`, backlog tăng xấp xỉ:

\[
20{,}000 - 15{,}000 = 5{,}000 \text{ event/s}
\]

Sau 5 phút (300 giây), nếu không có thay đổi đáng kể khác, backlog tăng khoảng:

\[
5{,}000 \times 300 = 1{,}500{,}000 \text{ event}
\]

Việc pipeline “không crash” sau 5 phút không có nghĩa nó chịu tải thành công: nếu backlog tăng liên tục, hệ thống không theo kịp đầu vào và độ trễ có thể ngày càng lớn.

Đo thêm **recovery time**: sau khi peak kết thúc và tải trở về mức nền, mất bao lâu để backlog quay lại ngưỡng bình thường? Với yêu cầu thời gian thực, đây thường là tiêu chí quan trọng ngang throughput đỉnh.

### 7.3. Nhìn tài nguyên theo các cấu phần

- **CPU cao, heap ổn:** có thể nghẽn parse, encode, hash, phép chuyển đổi nặng hoặc cạnh tranh CPU.
- **GC nhiều, heap dao động mạnh:** có thể tạo quá nhiều object trung gian, boxing, copy, `String`, `collect(toList())`.
- **Heap/state tăng theo số khóa:** xét cardinality, TTL, cửa sổ chưa đóng, join state và dedup state; tránh để state giữ vô hạn.
- **Một worker 100% CPU, worker khác rảnh:** xem lại phân vùng và hot key.
- **Input nhanh, output chậm:** đo sink throughput, transaction, checkpoint, retry, lưu đĩa và mạng.
- **Đầu ra bất thường sau join:** kiểm tra số hàng trung gian và cardinality trước khi tăng phần cứng.

Các dấu hiệu trên là **giả thuyết điều tra**, chưa phải chẩn đoán. Cần kết hợp profiler, metrics và dữ liệu trace đúng chỗ.

## 8. Tổ chức một đợt kiểm thử tải đáng tin

Một đợt thực nghiệm nên đi theo vòng lặp sau:

1. **Cố định hợp đồng:** đầu vào hợp lệ, kiểu dữ liệu, định nghĩa filter, khóa join, group, điều kiện window, ngữ nghĩa event replay.
2. **Chuẩn bị môi trường:** phiên bản Java, số core, heap, số worker, partition, phiên bản code, cấu hình GC, storage, network và sink.
3. **Chuẩn bị workload:** số lượng, tốc độ, seed, phân bố khóa, độ rộng payload, tỷ lệ dữ liệu sai, thứ tự event, tỷ lệ late/replay. Cố định cả snapshot dữ liệu tham chiếu của join.
4. **Khởi động và làm nóng:** nạp schema/cache/index, làm nóng JVM và đường xử lý; tách kết quả khởi động lạnh nếu đó là một kịch bản cần đo.
5. **Chạy baseline:** dùng dữ liệu nhỏ để đối soát và tải bình thường để xác định điểm tham chiếu.
6. **Chạy tăng tải có kiểm soát:** tăng theo bước hoặc phát tải giữ ở mức mục tiêu, ghi đủ metrics đầu vào và đầu ra.
7. **Chạy skew/cardinality/burst riêng:** thay một chiều một lần, sau đó kết hợp các chiều nguy cơ.
8. **Thử tải duy trì (soak):** đủ dài để nhận thấy tích lũy state, rò rỉ bộ nhớ, checkpoint lớn, log tăng và thay đổi hiệu năng.
9. **Đối soát dữ liệu:** kiểm tra số ID, tổng tiền, số nhóm, window, bản ghi lỗi và các hiệu ứng replay/late.
10. **Lặp lại và báo cáo:** ít nhất vài lượt trong điều kiện tương đương; so sánh cả giá trị trung tâm và biến thiên, nêu giới hạn đo.

### 8.1. Phân biệt các loại test

| Kiểu test | Câu hỏi |
|---|---|
| Baseline | Hệ thống xử lý workload bình thường với mức tài nguyên nào? |
| Load | Ở tốc độ/số lượng dự kiến, SLO có đạt không? |
| Stress | Khi tăng quá tải dự kiến, điểm gãy và cách thất bại là gì? |
| Spike/burst | Hệ thống phản ứng và phục hồi ra sao trước tải tăng nhanh? |
| Soak | Chạy lâu có làm state, heap, lag hoặc lỗi tích tụ không? |
| Scalability | Tăng partition/worker có tăng năng lực tương xứng không, và vì sao không? |

Thử nghiệm **scalability** phải giữ rõ cái gì được cố định: *strong scaling* giữ tổng workload rồi tăng tài nguyên; *weak scaling* tăng workload cùng tài nguyên để xem hiệu năng trên một đơn vị có giữ được không. Không so sánh hai thí nghiệm này như thể chúng cùng mục tiêu.

### 8.2. Tránh sai lệch trong lần chạy

- Không vừa chạy benchmark vừa có job khác tranh CPU/disk trên cùng môi trường nếu mục tiêu là đo năng lực ổn định.
- Để bộ sinh tải nằm ngoài hệ thống được đo nếu muốn biết năng lực xử lý độc lập; kiểm tra load generator có đủ sức thực sự phát đúng tốc độ.
- Không đo toàn bộ thời gian đọc file từ đĩa rồi gọi đó là “CPU transform throughput” nếu ý định chỉ đo phép biến đổi.
- Không so sánh một lần chạy cache lạnh với một lần cache nóng mà bỏ qua khác biệt.
- Không chỉ nhìn throughput khi có retry: một event bị xử lý ba lần có thể làm số thao tác tăng mà số kết quả hợp lệ không tăng.
- Không dùng `System.currentTimeMillis()` để đo thời lượng ngắn trong Java; `System.nanoTime()` phù hợp cho elapsed time. Timestamp sự kiện dùng API thời gian phù hợp như `Instant`.
- Nếu cần so sánh thay đổi code, dùng cùng seed/dataset, môi trường, số lần lặp và điều kiện bắt đầu; công bố thay đổi cấu hình khi có.

## 9. Tính đúng trong batch, streaming và phân tán khi chịu tải

### 9.1. Batch: áp lực bộ nhớ và deadline

Với batch, kiểm tra cả `N`, **kích thước byte**, số hàng sau join và kích thước các nhóm. Một pipeline dùng:

```java
List<Row> rows = source.stream()
        .map(this::normalize)
        .filter(this::isValid)
        .toList();
```

có thể giữ toàn bộ kết quả trung gian trong bộ nhớ; khả năng chịu tải phụ thuộc cả độ rộng và số lượng hàng. Trong ví dụ chỉ là mã minh họa cấu trúc: phương thức `normalize` và `isValid` do ứng dụng định nghĩa.

Tùy kiến trúc, có thể cân nhắc xử lý từng phần (chunk), streaming iterator, spill ra đĩa hoặc aggregate sớm khi phép toán cho phép. Nhưng thay đổi chiến lược thực thi phải được xác minh bằng **oracle kết quả**: tối ưu để nhanh hơn mà đổi grouping/filter là lỗi.

Ví dụ, một join một-nhiều làm 1 triệu dòng nguồn trở thành 5 triệu dòng sau join sẽ tạo workload khác hẳn chỉ vì số dòng input ban đầu giống nhau. Đo `input_rows`, `matched_rows`, `joined_rows` và `output_groups`.

### 9.2. Streaming: tốc độ, watermark và state

Trong streaming, ghi lại:

- Event được phát theo **event time** hay theo thời gian tạo của load generator?
- Bao nhiêu event đến muộn so với watermark và chính sách giữ state?
- Khi cửa sổ đóng, có nhận **late update** hay bị drop theo hợp đồng?
- Có bao nhiêu ID trùng do retry và hệ thống dedup theo khóa nào?
- State tích lũy thế nào khi cardinality tăng hoặc các cửa sổ chồng nhau?

Một workload “1 triệu event đến đúng thứ tự” không thay thế được trường hợp 1 triệu event nhưng 3% đến muộn và hàng nghìn khóa không còn xuất hiện. Khi load test thay đổi tốc độ, watermark hoặc logic kết thúc cửa sổ có thể tác động đến đầu ra; không được so sánh bản kết quả tạm với bảng tổng cuối như thể chúng cùng trạng thái hoàn thành.

**Backpressure** là cơ chế điều tiết để hệ thống không bị nguồn làm ngập. Một hệ thống có backpressure hiệu quả vẫn có thể có lag dưới tải vượt công suất; đánh giá thêm trễ đầu-cuối và tốc độ phục hồi, không lấy “không OOM” làm tiêu chí duy nhất.

### 9.3. Phân tán: skew và merge

Giả sử `80%` của một triệu event thuộc `1%` khóa. Nếu partition theo hash của `customer_id`, số event đến một số partition có thể lớn hơn đáng kể những partition khác; tăng số worker không tự động loại bỏ điểm nghẽn của một khóa rất nóng.

Các cách tối ưu có thể gồm:

- Gộp cục bộ (local pre-aggregation) trước khi shuffle nếu phép tổng hợp hỗ trợ.
- Phân tách khóa nóng bằng salt rồi merge cuối đối với các phép toán có thể kết hợp.
- Cân bằng lại partition và kiểm tra độ lệch theo worker.
- Tăng tài nguyên hoặc thiết kế lại state khi mỗi khóa mang state lớn.

**Không phải phép tổng hợp nào cũng merge bằng cách cộng scalar.** `sum` và `count` có thể merge từ các subtotal không trùng; `average` cần merge `(sum, count)` rồi chia. `countDistinct` cần tập ID/giải pháp distinct phù hợp; cộng distinct count của từng partition sẽ sai nếu cùng khóa xuất hiện ở nhiều nơi. Với tiền hoặc số liệu cần chính xác, phải công bố precision và quy tắc rounding; đừng che sai lệch số học dưới lớp tối ưu phân tán.

## 10. Phát hiện vấn đề từ kết quả thử tải

| Quan sát | Giả thuyết cần kiểm tra | Phép đo/thử tiếp theo |
|---|---|---|
| Tăng `N` thì thời gian tăng nhanh hơn tuyến tính | Cardinality, sort, join fan-out, spill | Giữ key space cố định rồi thay `N`; xem profile |
| Với cùng `N`, high-cardinality chậm và tốn heap | Nhiều entry/state, hash resize, GC | Đo `distinctGroups`, heap peak, allocation |
| Uniform đạt nhưng skew không đạt | Hot partition/lock/contention | Vẽ throughput và lag **theo partition** |
| Throughput cao nhưng p99 rất lớn | Queue, pause GC, batch/sink chờ lâu | Đo queue time, GC pause, sink latency |
| Đầu vào tăng, đầu ra không tăng | Sink/worker hết công suất, retry | So sánh input/accepted/output, retry, lag |
| Kết quả sum tăng sai khi replay | Trùng event, thiếu idempotency | Re-run với event ID trùng và oracle |
| Join làm số hàng tăng bất thường | Fan-out do dữ liệu lookup không unique | Đếm cardinality hai phía và joined rows |
| Khi burst kết thúc lag không giảm | Tốc độ nền ≥ công suất thực | Đo service rate khi source giảm |
| Chạy dài mới OOM | State/TTL/checkpoint/log tích lũy | Soak test, state key count, heap profile |

Cần giữ **tính đúng** như một trục độc lập: bài kiểm thử tải thất bại nếu kết quả lệch hợp đồng, kể cả thông số thời gian và CPU đều đạt.

## 11. Mẫu báo cáo có thể đối chiếu

Sau mỗi thí nghiệm, nên ghi cấu hình và kết quả trong cùng một mẫu:

```text
Run ID / thời điểm:
Phiên bản code / Java / cấu hình JVM:
Nguồn, sink, số worker/partition, CPU, memory:
Scenario: baseline | representative | high-cardinality | skew | burst | soak
Seed / dataset version:
N sự kiện, tổng byte, kích thước record (avg/p95/p99):
Số khóa có thể có / số khóa thực tế, tỷ lệ hot keys:
Invalid/duplicate/late rate, join fan-out:
Input rate thực tế (avg/peak), thời gian test:
Output rate, p50/p95/p99 E2E latency, queue lag, recovery time:
CPU/GC/heap peak/state size/disk/network (theo worker nếu có):
Count, sum, group keys và checksum đối soát với oracle:
SLO đạt/chưa đạt:
Quan sát chính, giả thuyết nguyên nhân, lần kiểm thử kế tiếp:
```

Không nên chỉ ghi “đạt 100.000 event/s” mà thiếu số byte, phân bố và latency. Một pipeline xử lý 100.000 record nhỏ đồng đều mỗi giây chưa chắc chịu nổi 100.000 record lớn và lệch khóa mỗi giây.

## 12. Bài tập thực hành có đáp án

Một pipeline streaming nhận event với nhịp cố định:

- **Tải nguồn:** 20.000 event/s trong 10 phút.
- **Năng lực xử lý:** tối đa 16.000 event/s trong giai đoạn trên.
- Sau đó nguồn giảm xuống **8.000 event/s**, năng lực vẫn **16.000 event/s**.
- Giả sử queue không giới hạn trong thời gian xem xét, không có lỗi, retry, lọc hoặc biến động tốc độ khác.

**Câu hỏi:**

1. Sau 10 phút, backlog tăng bao nhiêu?
2. Sau khi nguồn giảm, cần bao lâu để xử lý hết backlog này?
3. Nếu hệ thống có giới hạn backlog 2 triệu event và không điều tiết nguồn, test dự báo điều gì?
4. Có thể kết luận hệ thống đạt SLO chỉ vì không bị crash trong 10 phút không?

**Tính tay:**

1. Mỗi giây backlog tăng `20.000 − 16.000 = 4.000 event`. Sau 600 giây: `4.000 × 600 = 2.400.000 event`.
2. Khi nguồn giảm, tốc độ rút backlog thuần là `16.000 − 8.000 = 8.000 event/s`. Thời gian xử lý hết là `2.400.000 / 8.000 = 300 giây = 5 phút`, nếu giả định vẫn giữ năng lực và nguồn liên tục như đề bài.
3. Backlog vượt ngưỡng 2 triệu sau `2.000.000 / 4.000 = 500 giây` (8 phút 20 giây). Tùy kiến trúc, queue có thể đầy, chặn nguồn, từ chối đầu vào hoặc mất dữ liệu nếu không có cơ chế phù hợp.
4. **Không.** Hệ thống chậm hơn nguồn, backlog tăng liên tục và có thể vi phạm mục tiêu latency/lag trước khi kết thúc thí nghiệm.

Mở rộng bài tập: giữ nguyên 20.000 event/s và cùng `N` nhưng đổi phân bố từ uniform sang 80% sự kiện dồn vào 1% khóa. Đo lại tốc độ xử lý, lag từng worker và p99; giải thích vì sao thông số `N` giống nhau mà hiệu năng có thể khác.

## 13. Checklist trước khi kết luận kiểm thử tải

- [ ] Đã nêu workload và SLO dựa trên nghiệp vụ, định nghĩa chính xác đơn vị đo.
- [ ] Có dữ liệu nhỏ đối soát bằng tay và bài test kết quả đúng dưới tải.
- [ ] Đã đo cả số lượng bản ghi **và** byte/payload width.
- [ ] Có profile cardinality, hot keys, phần đuôi, tỷ lệ null/sai/trùng.
- [ ] Với join đã kiểm tra khóa lookup, cardinality và fan-out.
- [ ] Với streaming có nhịp đến, burst, late/replay, watermark, backlog và recovery.
- [ ] Với phân tán có metrics theo worker/partition và phép merge đúng semantics.
- [ ] Đã kiểm soát seed, phiên bản code, JDK, môi trường và nguồn tải.
- [ ] Đã ghi throughput, latency percentile, lỗi, bộ nhớ, GC, state và số liệu đối soát.
- [ ] Đã lặp lại đủ lần để tránh kết luận từ dao động nhất thời, ghi nhận giới hạn thử nghiệm.

**Ghi nhớ:** Một bộ kiểm thử tải **đại diện** không phải bộ dữ liệu có nhiều dòng nhất; đó là bộ dữ liệu phản ánh những đặc điểm gây ảnh hưởng thật đến pipeline: **kích thước, độ rộng, cardinality, skew, join fan-out, nhịp đến, trễ sự kiện và trạng thái**. Chỉ khi đo cả năng lực xử lý **và tính đúng của kết quả**, ta mới có cơ sở để quyết định pipeline DATA_PROCESSING sẵn sàng vận hành ở quy mô mục tiêu.


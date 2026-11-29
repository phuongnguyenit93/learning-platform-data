# Chọn kích thước lô và mức song song qua phép đo

## 1. Bài toán tối ưu hiệu năng trong pipeline dữ liệu

Trong chương **Hiệu năng** của module **DATA_PROCESSING**, pipeline có thể đọc, chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp dữ liệu bằng Java Collections và Stream API. Khi tải tăng, hai tham số thường được điều chỉnh đầu tiên là **kích thước lô** (*batch size*) và **mức song song** (*parallelism/concurrency*).

Ví dụ hệ thống nhận 200.000 giao dịch, chuẩn hóa danh mục, lọc bản ghi không hợp lệ, join dữ liệu khách hàng rồi ghi kết quả. Có nhiều cấu hình:

- Đọc và xử lý từng bản ghi, một worker.
- Gom 500 bản ghi thành một lô, dùng bốn worker.
- Gom 10.000 bản ghi thành một lô, dùng tám worker.
- Đọc theo lô lớn nhưng giới hạn riêng số truy vấn join và số lần ghi đang thực hiện.

Cấu hình nào tốt nhất? **Không thể kết luận chỉ từ số luồng hoặc kích thước lô.** Lô quá nhỏ có thể làm overhead lịch trình, transaction và network tăng. Lô quá lớn có thể làm tăng thời gian chờ, bộ nhớ đệm và thời gian retry. Tăng worker có thể tận dụng CPU/I/O, nhưng đến một ngưỡng sẽ gây contention, bão hòa connection hoặc tăng lỗi.

Bài học này hướng dẫn **chọn thông số bằng phép đo có kiểm soát**, sau đó xác nhận cấu hình mới vẫn đúng về dữ liệu, chịu được tải và ổn định khi vận hành batch, streaming hoặc xử lý phân tán.

## 2. Định nghĩa đúng hai tham số đang đo

### 2.1. Kích thước lô `B`

`B` là số **đơn vị đầu vào** tối đa được gom trong một lần xử lý theo hợp đồng của một công đoạn. Đơn vị có thể là bản ghi, message, hàng cập nhật DB hoặc nhóm payload, nhưng cần ghi rõ.

Ví dụ `B=1.000` nghĩa là xử lý tối đa 1.000 sự kiện trong một task chuẩn hóa. Điều đó **không tự động** có nghĩa một transaction DB chứa 1.000 dòng: kích thước lô xử lý, lô ghi và fetch size của database có thể là những tham số khác nhau.

Với `N` bản ghi, số lô xấp xỉ:

```text
số lô = ceil(N / B)
```

Đây là số lô logic, chưa tính các lần thử lại. Nếu `N=10.500` và `B=1.000`, sẽ có 11 lô, trong đó lô cuối có 500 bản ghi.

Khi tăng `B`, chi phí cố định cho mỗi lô có thể được chia cho nhiều bản ghi hơn. Nhưng chi phí chờ **lô đủ dữ liệu** có thể tăng ở nguồn thưa; một lô lớn cũng có thể chiếm nhiều bộ nhớ và tăng phạm vi phải retry khi gặp lỗi.

### 2.2. Mức song song `C`

`C` ở bài này là số **lô/tác vụ đang thực thi đồng thời tối đa** tại một công đoạn. Với CPU-bound, mức song song thực tế bị chi phối bởi số lõi khả dụng và contention. Với I/O-bound, nhiều tác vụ có thể ở trạng thái chờ cùng lúc; giới hạn thường là connection, rate limit, queue hoặc downstream capacity.

`C=8` không có nghĩa chắc chắn có tám tác vụ chạy trên tám lõi vật lý. Nếu chỉ có hai lô đang chờ, mức đồng thời thực tế không vượt quá hai. Nếu có tám tác vụ đang chờ JDBC, điều đó cũng không đồng nghĩa có tám lõi đang tính toán.

**Phân biệt ba tham số** thường gặp:

| Tham số | Kiểm soát điều gì? | Ví dụ |
| --- | --- | --- |
| `batchSize` | Số phần tử trong một task/lô | 512 bản ghi/lô |
| `workerCount` | Số worker xử lý đồng thời | Bốn worker CPU |
| `maxInFlight` | Số công việc đã nhận nhưng chưa hoàn tất, gồm chạy và chờ | Tối đa 16 lô đang ở hệ thống |

Một `ExecutorService` cố định có thể giới hạn số luồng nhưng vẫn có hàng đợi **không giới hạn**. Chỉ cấu hình `newFixedThreadPool(4)` không bảo đảm backlog hay bộ nhớ được điều tiết. Trong production cần chính sách queue/backpressure, giới hạn số tác vụ đã phát ra và cách phản ứng khi quá tải.

## 3. Quan hệ giữa kích thước lô, số worker và tài nguyên

```mermaid
flowchart LR
    A["Nguồn đầu vào"] --> B["Gom lô: B bản ghi"]
    B --> C["Hàng đợi có giới hạn"]
    C --> D1["Worker 1"]
    C --> D2["Worker 2"]
    C --> D3["Worker ... C"]
    D1 --> E["Sink / downstream"]
    D2 --> E
    D3 --> E
    E --> F["Ack, số đếm, kết quả"]
    G["Metric: queue, CPU, heap, p95, lỗi"] -.-> C
    G -.-> E
```

Nếu mỗi phần tử trung bình dùng `S` byte dữ liệu đệm và có tối đa `K` lô cùng nằm trong bộ nhớ, riêng payload có thể chiếm khoảng `B × S × K` byte, **chưa tính** object overhead, đối tượng trung gian, kết quả join và GC. Đây chỉ là ước tính gần đúng: việc dùng `subList` tham chiếu bộ nhớ gốc khác với việc sao chép payload vào từng batch.

Hiệu năng không tăng tuyến tính theo worker vì phải trả các chi phí phân chia, điều phối, truyền dữ liệu, cạnh tranh tài nguyên và gộp kết quả. Với tác vụ CPU có phần bắt buộc tuần tự, định luật Amdahl cho thấy tốc độ tối đa bị giới hạn bởi phần tuần tự:

\[
S(C) \leq \frac{1}{s + \frac{1-s}{C}}
\]

Trong đó `s` là tỷ lệ công việc buộc phải tuần tự, `C` là số đơn vị thực thi song song lý tưởng. Công thức không dự đoán chính xác hệ thống có I/O, queue, GC và contention; nó chỉ giải thích vì sao tăng `C` không thể mãi nhân đôi tốc độ.

Trong hệ thống ổn định, định luật Little liên hệ số đơn vị đang tồn tại trong hệ thống, tốc độ hoàn tất và thời gian lưu lại:

\[
L = \lambda W
\]

Với `L` là số công việc trung bình đang trong hệ thống, `\lambda` là tốc độ hoàn tất trung bình và `W` là thời gian trung bình từ lúc vào đến lúc ra. Đây không phải công thức chọn `C` một cách máy móc: phải cùng đơn vị công việc, cùng ranh giới đo và hệ thống có trạng thái ổn định. Khi queue tăng không ngừng, không nên dùng số đo ngắn hạn để suy ra mức đồng thời tối ưu.

## 4. Đo gì để chọn cấu hình?

Một cấu hình không chỉ được đánh giá bằng `records/second`. Cần nhiều chỉ số cùng một lúc:

| Chỉ số | Cách hiểu | Khi nào cần chú ý? |
| --- | --- | --- |
| **Throughput thành công** | Bản ghi hoặc lô **hoàn tất thành công** mỗi giây; phân biệt input và output sau grouping/join | Mức xử lý thực sự, tránh đếm attempt retry như kết quả mới |
| **End-to-end latency** | Thời gian từ lúc tiếp nhận đến lúc sink xác nhận, tính cả chờ gom lô và queue | Trải nghiệm downstream và tính kịp thời dữ liệu |
| **p50 / p95 / p99 latency** | Phân vị độ trễ, phản ánh phần đuôi chậm | Cấu hình throughput cao nhưng gây trễ dữ liệu ở đuôi |
| **Queue wait / backlog** | Thời gian chờ trước worker, số việc tồn đọng | Nhận biết bão hòa hoặc cấp việc quá nhanh |
| **Batch execution time** | Thời gian thực thi một lô, tách khỏi queue wait | Tìm kích thước lô có chi phí thao tác tốt |
| **CPU usage, GC, heap peak** | Lượng CPU, cấp phát, bộ nhớ và thời gian GC | Nhận biết giảm hiệu quả do contention/bộ nhớ |
| **I/O saturation** | Connection đang dùng, pool wait, số request đang hoạt động, rate limit | Bottleneck ở DB, HTTP, broker hoặc sink |
| **Error/timeout/retry rate** | Tỷ lệ lỗi theo số công việc và lần thử | Cấu hình trông nhanh vì bỏ sót hoặc thất bại công việc |
| **Cost / resource** | CPU core-second, memory, connection, phí hạ tầng theo output thành công | Chọn cấu hình bền vững, không chỉ nhanh nhất |

Đối với một batch hữu hạn, tính throughput theo **số bản ghi đầu vào xử lý xong** chia cho thời gian đo, nhưng cần báo thêm số bản ghi loại bỏ, cách ly và đầu ra công bố. Sau phép `groupingBy` hoặc `join`, `outputCount` có thể khác `inputCount`. Chỉ so throughput giữa các lần chạy khi cùng điều kiện và quy tắc nghiệp vụ.

Ví dụ công thức:

```text
throughput = successfulInputRecords / elapsedSeconds
errorRate = failedAttempts / totalAttempts
p95 = phân vị 95% của latency trên từng đơn vị được đo
```

Nếu báo `p95` theo lô, phải ghi đó là **p95 thời gian lô**, không gọi là p95 độ trễ bản ghi. Đối với streaming, thời gian chờ gom lô có thể chiếm phần đáng kể của latency bản ghi; phép đo chỉ bắt đầu khi worker chạy sẽ bỏ sót khoản chờ này.

## 5. Thiết kế một thí nghiệm hai chiều

Đừng thay một tham số rồi mặc định tham số kia luôn tối ưu. Hãy thử ma trận `batchSize × workerCount` trong phạm vi tài nguyên cho phép.

Ví dụ một ma trận khởi đầu **mang tính minh họa**:

| Batch size `B` | Worker `C` cần thử | Mục đích |
| ---: | --- | --- |
| 64 | 1, 2, 4, 8 | Phơi bày chi phí chia/schedule lô nhỏ |
| 512 | 1, 2, 4, 8 | So sánh lô vừa với nhiều mức đồng thời |
| 4.096 | 1, 2, 4, 8 | Đo tác động giảm số task, tăng xử lý mỗi task |
| 16.384 | 1, 2, 4, 8 | Kiểm tra lô lớn, bộ nhớ và số lô còn đủ cho worker |

Các số trên là **điểm thử**, không phải giá trị khuyên dùng cho mọi pipeline. Nếu nguồn chỉ có 1.000 bản ghi, `B=16.384` tạo một lô, nên tăng `C` không giúp tạo thêm song song. Nếu sink chỉ cho phép bốn connection, thử `C=8` có thể giúp thấy tác động contention, nhưng không nên xem kết quả này là cấu hình vận hành tốt.

Trình tự thực nghiệm:

1. **Chốt workload:** cùng dữ liệu, số bản ghi, phân bố kích thước, khóa nóng (*hot key*), tỷ lệ invalid, tần suất join và tốc độ nguồn. Với DB/HTTP, chốt dataset và trạng thái cache hoặc ghi rõ chênh lệch.
2. **Chốt môi trường:** phiên bản JDK, giới hạn CPU/memory của container, heap, GC, số connection, mạng, mức tải downstream và chính sách retry.
3. **Đo baseline:** cách chạy tuần tự hoặc cấu hình đang vận hành; lưu throughput, p95/p99, CPU, memory và số liệu đúng/sai.
4. **Khởi động JVM và hệ thống:** chạy warm-up để JIT, class loading, connection pool và cache đạt trạng thái phù hợp với mục tiêu đo. Không tính lần warm-up vào kết luận.
5. **Thử các cặp `(B,C)`:** chạy nhiều lần, thay đổi thứ tự cấu hình giữa các vòng nếu có thể; kiểm tra kết quả đúng trước khi ghi nhận hiệu năng.
6. **Tổng hợp phân bố:** báo median/thay đổi giữa lần chạy, p95/p99 khi đủ dữ liệu, confidence interval nếu cần; không dựa vào một lần chạy nhanh nhất.
7. **Tìm điểm bão hòa và cấu hình đạt SLO:** loại cấu hình lỗi, backlog tăng không bền hoặc vượt ngân sách tài nguyên; ưu tiên cấu hình ổn định và có dư địa vận hành.
8. **Xác nhận lại:** thử trên workload biến thiên, lỗi downstream và tải đồng thời; theo dõi sau khi đưa vào môi trường gần sản xuất.

Ví dụ một SLO **giả định để thực hành**: cần xử lý ít nhất 5.000 bản ghi thành công/giây, p95 độ trễ bản ghi dưới 300 ms, retry rate dưới 0,5% và heap peak dưới 1 GiB. Chọn cấu hình thỏa **tất cả** ràng buộc, rồi xét tài nguyên sử dụng và độ ổn định. Không tự suy ra rằng `B=4.096,C=8` đạt SLO chỉ vì các thông số đó trông lớn.

## 6. Ví dụ Java 17: thử nhiều cấu hình với kết quả được đối chiếu

Ví dụ dưới đây xử lý dữ liệu bán hàng trong bộ nhớ. Mỗi bản ghi có danh mục và số tiền tính bằng **cent nguyên**; pipeline lọc số tiền không dương, chuẩn hóa danh mục, sau đó tổng hợp `count` và `totalCents` theo khóa. Chương trình:

- Tạo baseline bằng vòng `for` tuần tự.
- Chia input thành những phần tối đa `B` bản ghi.
- Dùng `ExecutorService` với tối đa `C` worker thực thi các phần.
- Giới hạn số task chưa hoàn tất bằng **cửa sổ `2 × C`** để không xếp hàng toàn bộ dữ liệu cùng lúc.
- Gộp các kết quả cục bộ; so bằng `Map.equals` với baseline trước khi dùng thời gian đo.
- Warm-up và đo nhiều vòng; in median thời gian/throughput của từng cấu hình.

Đây là **harness trình diễn**, không phải benchmark JMH chuẩn mực hay phép đo I/O thật. Kết quả máy chạy sẽ khác nhau. Chỉ dùng số in ra để tập phân tích kết quả trong phạm vi mô hình xử lý CPU và scheduling này.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class BatchParallelExperiment {
    record Event(String category, long amountCents) {}

    record Stats(long count, long totalCents) {
        Stats merge(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                Math.addExact(totalCents, other.totalCents)
            );
        }
    }

    record Config(int batchSize, int workers) {}

    static String category(Event event) {
        return event.category().strip().toUpperCase(Locale.ROOT);
    }

    // Oracle tuần tự dùng hai Map, tách với reducer của lô.
    static Map<String, Stats> baseline(List<Event> input) {
        Map<String, Long> counts = new HashMap<>();
        Map<String, Long> totals = new HashMap<>();

        for (Event event : input) {
            if (event.amountCents() <= 0) continue;
            String key = category(event);
            counts.merge(key, 1L, Math::addExact);
            totals.merge(key, event.amountCents(), Math::addExact);
        }

        Map<String, Stats> result = new HashMap<>();
        counts.forEach((key, count) ->
            result.put(key, new Stats(count, totals.get(key))));
        return result;
    }

    // Trạng thái riêng của từng lô: không sửa Map dùng chung.
    static Map<String, Stats> summarize(List<Event> batch) {
        Map<String, Stats> local = new HashMap<>();
        for (Event event : batch) {
            if (event.amountCents() <= 0) continue;
            local.merge(
                category(event),
                new Stats(1L, event.amountCents()),
                Stats::merge
            );
        }
        return local;
    }

    static void mergeInto(
            Map<String, Stats> target, Map<String, Stats> partial) {
        partial.forEach((key, stats) ->
            target.merge(key, stats, Stats::merge));
    }

    static Map<String, Stats> process(
            List<Event> input, int batchSize, int workers,
            ExecutorService pool) throws Exception {
        Map<String, Stats> merged = new HashMap<>();
        int next = 0;

        while (next < input.size()) {
            List<Future<Map<String, Stats>>> pending =
                new ArrayList<>();

            // Giới hạn task đã gửi nhưng chưa thu kết quả.
            for (int i = 0;
                    i < 2 * workers && next < input.size(); i++) {
                int from = next;
                int to = Math.min(next + batchSize, input.size());
                next = to;

                pending.add(pool.submit(
                    () -> summarize(input.subList(from, to))));
            }

            // Thu và gộp trên luồng gọi: không có shared mutable Map.
            for (Future<Map<String, Stats>> task : pending) {
                mergeInto(merged, task.get());
            }
        }
        return merged;
    }

    static List<Event> generate(int size) {
        List<Event> events = new ArrayList<>(size);
        String[] categories = {
            " food ", "BOOKS", "books", "tech", "FOOD"
        };
        for (int i = 0; i < size; i++) {
            long amount = (i % 17 == 0)
                ? -200L : (i * 31L % 10_000L) + 1L;
            events.add(new Event(
                categories[i % categories.length], amount));
        }
        return List.copyOf(events);
    }

    static long median(long[] samples) {
        Arrays.sort(samples);
        return samples[samples.length / 2]; // 5 mẫu: vị trí giữa.
    }

    public static void main(String[] args) throws Exception {
        // Oracle cố định để tránh hai cách tính cùng sai.
        List<Event> fixture = List.of(
            new Event(" food ", 1_000),
            new Event("FOOD", 250),
            new Event(" books ", 325),
            new Event("BOOKS", 125),
            new Event("tech", -20)
        );
        Map<String, Stats> expectedFixture = Map.of(
            "FOOD", new Stats(2, 1_250),
            "BOOKS", new Stats(2, 450)
        );
        if (!baseline(fixture).equals(expectedFixture)) {
            throw new AssertionError("Incorrect baseline fixture");
        }

        List<Event> input = generate(120_000);
        Map<String, Stats> expected = baseline(input);
        int[] sizes = {64, 512, 4096, 16384};
        int[] workerOptions = {1, 2, 4, 8};
        List<Config> configs = new ArrayList<>();

        for (int batchSize : sizes) {
            for (int workers : workerOptions) {
                configs.add(new Config(batchSize, workers));
            }
        }
        // Tránh luôn thử B nhỏ/C nhỏ ở đầu; seed tái hiện được.
        Collections.shuffle(configs, new Random(20261129L));

        System.out.println("B,C,median_ms,throughput_records_per_sec");
        for (Config cfg : configs) {
            ExecutorService pool =
                Executors.newFixedThreadPool(cfg.workers());
            try {
                // Warm-up, không đưa thời gian vào bảng.
                for (int i = 0; i < 2; i++) {
                    if (!process(input, cfg.batchSize(),
                            cfg.workers(), pool).equals(expected)) {
                        throw new AssertionError("Warm-up mismatch");
                    }
                }

                long[] samples = new long[5];
                for (int i = 0; i < samples.length; i++) {
                    long started = System.nanoTime();
                    Map<String, Stats> result = process(
                        input, cfg.batchSize(), cfg.workers(), pool);
                    long elapsed = System.nanoTime() - started;

                    if (!result.equals(expected)) {
                        throw new AssertionError(
                            "Mismatch at " + cfg);
                    }
                    samples[i] = elapsed;
                }

                long mid = median(samples);
                double seconds = mid / 1_000_000_000.0;
                double throughput = input.size() / seconds;
                System.out.printf(Locale.ROOT,
                    "%d,%d,%.3f,%.0f%n",
                    cfg.batchSize(), cfg.workers(),
                    mid / 1_000_000.0, throughput);
            } finally {
                pool.shutdown();
                if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
                    pool.shutdownNow();
                }
            }
        }
        System.out.println("PASS: all measured results match baseline");
    }
}
```

Để chạy, lưu lớp thành `BatchParallelExperiment.java` trong môi trường thực hành Java 17+ rồi biên dịch và chạy bằng `javac BatchParallelExperiment.java` và `java BatchParallelExperiment`. Đầu ra gồm 16 dòng số đo, mỗi dòng là một cặp `(B,C)`. **Không có bảng số đo cố định** vì CPU, JDK, hệ điều hành, nhiệt độ máy, JIT và tải nền ảnh hưởng thời gian. Nếu dữ liệu được đối chiếu đúng, dòng cuối là:

```text
PASS: all measured results match baseline
```

### 6.1. Cách đọc kết quả

Nếu tăng `B` từ 64 lên 512 làm throughput cao hơn, một giả thuyết là overhead tạo và lập lịch task đã giảm. Nếu tiếp tục tăng lên 16.384 nhưng tốc độ giảm, có thể số lô không đủ để tận dụng worker, thời gian xử lý từng lô dài hơn hoặc bộ nhớ/cache bị ảnh hưởng. **Cần profile và phép đo bổ sung để phân biệt các nguyên nhân.**

Tương tự, nếu `C=4` nhanh hơn `C=1` nhưng `C=8` chậm hơn, không vội kết luận Java Stream hoặc executor có lỗi: workload có thể bị giới hạn CPU, memory bandwidth, GC, chi phí merge hoặc tài nguyên được cấp ít lõi hơn số worker.

Trong code, `2*C` giới hạn các task đang chờ gộp trong mỗi cửa sổ. Điều này chỉ minh họa **bounded in-flight** và có thể gây chờ khi một task hoàn tất chậm hơn task đứng trước; dùng `CompletionService` hoặc thiết kế nhận kết quả theo thời điểm hoàn tất có thể giảm nghẽn đầu hàng tùy nghiệp vụ. Không sao chép nguyên harness vào production như một hàng đợi streaming hoàn chỉnh.

### 6.2. Những giới hạn của ví dụ

- `System.nanoTime()` bao quanh quá trình gửi task, xử lý và merge **trong bộ nhớ**; không đo thời gian nhận sự kiện, chờ gom batch, queue ngoài, ghi DB, broker ack hoặc latency của từng bản ghi.
- Chỉ có năm lần lấy mẫu và một lần xáo trộn thứ tự cấu hình. Con số này phục vụ minh họa, **chưa đủ để khẳng định khác biệt nhỏ có ý nghĩa thống kê**.
- `List.copyOf` giữ input không đổi; `subList` chỉ tạo view lên list gốc, khác với batching thực sự copy payload qua mạng hoặc chuẩn bị JDBC batch.
- Pool được tạo trước các vòng warm-up, nên thời gian tạo pool không nằm trong phép đo. Trong dịch vụ thật, vòng đời pool dài hơn nhiều request.
- Hai phương án dùng cùng chính sách chuẩn hóa và lọc, nhưng vẫn cần fixture/oracle nghiệp vụ để không bỏ sót lỗi chung. Chương trình có kiểm tra một fixture cố định; thực tế cần thêm dữ liệu lỗi, null, số biên và bản ghi trùng.

Nếu muốn đo chính xác một đoạn CPU rất nhỏ, dùng **JMH** với warm-up, fork, chế độ tiêu thụ kết quả và thống kê phù hợp. Nếu muốn chọn `batchSize`/`concurrency` cho một dịch vụ hoàn chỉnh, nên dùng **load test đầu cuối** trên workload và downstream giống thực tế, kết hợp JFR, profiler và metric của DB/HTTP/broker.

## 7. Mở rộng thí nghiệm sang I/O và streaming

Trong pipeline có JDBC, HTTP hoặc broker, batch size có thể chi phối số round-trip, độ lớn payload và phạm vi transaction. Số worker lại tác động lên **số yêu cầu đang mở** và tài nguyên downstream.

Ví dụ một sink DB:

```text
input -> buffer B rows -> executeBatch()
      -> wait for commit/ack -> update published counter
```

Phải đo **từ lúc bản ghi được nhận cho đến lúc commit được xác nhận**, đồng thời tách thời gian chờ buffer đủ lô, queue, chuẩn bị statement, thực thi DB và commit. Nếu chỉ đo riêng `executeBatch()`, có thể chọn lô lớn nhưng khiến bản ghi đến đầu lô chờ quá lâu.

Một số điểm cần kiểm tra:

- Batch JDBC tối ưu không nhất thiết trùng kích thước chunk xử lý CPU. Một công đoạn lọc còn có thể làm giảm số dòng thực sự đưa tới sink.
- Nếu `C` vượt số connection hữu dụng, thêm worker có thể chỉ làm tăng `pool.acquireWait`. Theo dõi connection pool wait, timeout và số giao dịch hoạt động.
- Với REST/HTTP, cần giới hạn số request đang thực hiện và xem HTTP client là blocking hay non-blocking. `CompletableFuture.supplyAsync` chạy blocking I/O trên worker vẫn chiếm luồng trong thời gian chờ.
- Với streaming, một **max batch size** thường đi cùng **max wait time** để không giữ bản ghi mãi khi nguồn thưa. Ví dụ flush khi đủ 500 bản ghi **hoặc** sau 100 ms; đây chỉ là hai giá trị minh họa cần đo.
- Với Kafka hoặc broker tương tự, fetch size, poll size, producer batching và số consumer có hợp đồng khác với batch của application; không gộp các khái niệm thành một tham số duy nhất.
- Với xử lý phân tán, partition count, skew của khóa, chi phí shuffle và tốc độ mạng ảnh hưởng hiệu quả song song. Tăng worker sẽ ít ích nếu một hot key chiếm phần lớn công việc.

Một pipeline có backpressure cần đo ở **điểm bắt đầu chặn hoặc từ chối đầu vào**, không chỉ tại worker. Nếu arrival rate lâu dài vượt processing rate, backlog sẽ tăng dù lúc đầu throughput trông đẹp. Khi đó cần giảm tốc độ nhận, giới hạn in-flight, thay đổi tài nguyên hoặc tối ưu nút thắt; tăng buffer vô hạn chỉ trì hoãn sự cố.

## 8. Chọn cấu hình theo mục tiêu và ngưỡng ràng buộc

Đôi khi hai cấu hình không thể so bằng một chỉ số duy nhất:

| Cấu hình giả định | Throughput | p95 end-to-end | CPU | Nhận xét |
| --- | --- | --- | --- | --- |
| A | Đủ SLO | Thấp | Vừa | Ứng viên cân bằng |
| B | Cao hơn A | Vượt SLO | Cao | Không phù hợp nếu độ trễ là ràng buộc cứng |
| C | Gần A | Thấp hơn A | Thấp hơn A | Cần thử lại dưới tải biến thiên |

Bảng là **tình huống định tính giả định**, không phải số liệu thực nghiệm. Trước khi chọn, loại các cấu hình không đạt tiêu chí đúng dữ liệu, p95/p99, error rate hoặc giới hạn bộ nhớ/connection. Trong các cấu hình còn lại, có thể so mức tài nguyên cho mỗi bản ghi thành công, độ biến thiên giữa các lần chạy và khoảng dư với SLO. Đây là một cách tiếp cận theo **tập phương án không bị phương án khác vượt trội trên mọi tiêu chí** (*Pareto frontier*).

Không chỉ thử tại tải trung bình. Kiểm tra ít nhất tải tăng đột ngột, đầu vào có nhiều khóa nóng, tỷ lệ bản ghi không hợp lệ thay đổi, downstream chậm, timeout và restart worker. Cấu hình xử lý êm ở 50% tải có thể tạo hàng đợi không ổn định khi chạm 90% khả năng của sink.

## 9. Các sai lầm đo lường thường gặp

| Sai lầm | Vì sao làm kết luận sai | Cách xử lý |
| --- | --- | --- |
| So một lần chạy duy nhất | JIT, cache, GC, tải nền làm nhiễu | Warm-up, lặp lại và báo phân bố |
| Chỉ tính số bản ghi đã nhận | Retry hoặc thất bại vẫn làm số đếm cao | Tách accepted, processed, published, attempts |
| Chỉ đo thời gian tác vụ, bỏ qua queue | Không thấy p95 end-to-end tăng | Đo cả điểm vào, gom batch, queue, xử lý và ack |
| Đổi `B` và `C` cùng lúc rồi đoán nguyên nhân | Không phân biệt hiệu ứng từng tham số | Dùng ma trận/thiết kế thí nghiệm và profiling |
| Bỏ qua kết quả đầu ra | Cấu hình nhanh hơn vì lọc sai hoặc mất dữ liệu | So checksum, số đếm, multiset, kết quả nghiệp vụ |
| Chỉ chạy tập dữ liệu nhỏ đã nóng cache | Khác phân bố production | Dùng tập dữ liệu và nguồn tải đại diện |
| Tăng worker nhưng không theo dõi downstream | Connection bão hòa, timeout | Giám sát pool, rate limit, queue và sink latency |
| Trộn batch size với fetch size/transaction size | Khó giải thích kết quả | Đặt tên riêng cho từng tầng và ghi cấu hình |
| Chọn cấu hình sát ngưỡng khả năng cực đại | Thiếu khoảng dư khi tải biến thiên | Chọn mức ổn định với giới hạn lỗi/tài nguyên |
| Kết luận từ throughput cao nhưng p99 rất xấu | Một nhóm bản ghi bị chờ lâu | Dùng cả latency distribution và fairness |

Với dữ liệu có trạng thái theo khóa, việc tăng parallelism có thể làm thay đổi thứ tự sự kiện. Kiểm thử phải chứng minh kết quả hợp nhất vẫn đúng, hoặc giới hạn song song theo khóa phù hợp. Tối ưu hiệu năng **không được** đổi semantics của filter/join/window, làm mất bản ghi hoặc vi phạm idempotency.

## 10. Bài thực hành

**Bài tập A — Khảo sát hai tham số:** chạy `BatchParallelExperiment` với nhiều kích thước đầu vào. Lưu `B`, `C`, median time và throughput vào bảng riêng. Tìm cấu hình nhanh nhất trong môi trường thử, nhưng kèm nhận xét về độ biến thiên và hạn chế phép đo.

**Bài tập B — Đúng dữ liệu trước tốc độ:** bổ sung một trường `eventId` và tăng số trường hợp trùng, lỗi và null theo hợp đồng. Viết oracle cho tổng, số bản ghi được nhận, số loại bỏ và sự kiện đã công bố. Chứng minh thay đổi `B,C` không làm thay đổi kết quả logic hoặc làm đếm trùng retry.

**Bài tập C — Batch có timeout:** mô phỏng nguồn đến 20 bản ghi/giây; so `B=100` không có deadline và `B=100` flush sau 200 ms. Đo **độ trễ từng bản ghi** từ thời điểm nhận đến thời điểm được xử lý, không chỉ thời gian xử lý lô.

**Bài tập D — Downstream bão hòa:** mô phỏng sink giới hạn bốn lời gọi đồng thời. Tăng worker từ 1, 2, 4, 8, 16 và đo throughput, queue wait, timeout. Giải thích vì sao `C=16` có thể không cải thiện dù số worker tăng.

**Bài tập E — Streaming và hot key:** tạo phân bố sự kiện lệch mạnh về một `customerId`, so hiệu năng khi chia theo khóa với chia ngẫu nhiên. Giữ đúng semantics trạng thái/window; đề xuất cách theo dõi backlog theo partition và cách phát hiện hot key.

**Tiêu chí đạt:** nêu được đơn vị của `B` và `C`, xây dựng ma trận thử nghiệm có baseline, đo throughput cùng latency và tài nguyên, xác minh kết quả nghiệp vụ không đổi, giải thích được các điểm bão hòa và chọn cấu hình đáp ứng các ràng buộc vận hành. Hiệu năng tốt của DATA_PROCESSING là **khối lượng dữ liệu đúng được xử lý ổn định trong ngân sách tài nguyên và thời gian yêu cầu**, được chứng minh bằng phép đo có thể tái hiện.


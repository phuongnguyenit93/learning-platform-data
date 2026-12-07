# So sánh nhiều cách phân vùng trên tập dữ liệu lệch tải

Trong một dataflow phân tán, partitioning quyết định record nào được gửi tới task nào. Chọn partitioner theo key thường bảo đảm các record cùng key đến cùng nơi để join, aggregate hoặc cập nhật state. Tuy nhiên, nếu một vài key xuất hiện áp đảo, partition tương ứng có thể nhận phần lớn dữ liệu trong khi các partition khác gần như rảnh. Đây là data skew, một nguyên nhân phổ biến làm stage chậm dù cluster còn tài nguyên.

Dự án này xây một workload đơn hàng có một hot key chiếm phần lớn record, sau đó so sánh hash partitioning, range partitioning, round-robin và salted hash. Ta đo số record mỗi partition, số partial aggregate, độ lệch tải và tính đúng đắn của kết quả. Dự án cũng chỉ ra vì sao local combine, two-stage aggregation và salting giải quyết những phần khác nhau của bài toán.

Bài thuộc chương **Dự án thực hành** của module DATAFLOW_PROGRAMMING. Sau khi hoàn thành, người học có thể nhận diện skew, chọn partition strategy theo semantics của operator, định lượng mức mất cân bằng và giải thích trade-off giữa tải xử lý, shuffle, state và độ phức tạp.

## 1. Mục tiêu dự án

Xây một mô phỏng pipeline tổng hợp doanh thu theo customerId với các yêu cầu:
- Sinh dữ liệu lớn có phân phối lệch: một customer chiếm 60% record.
- Chia dữ liệu thành 16 partition theo nhiều strategy.
- Đo input records trên từng partition.
- Thực hiện local aggregation để giảm số record phải shuffle.
- Phân vùng partial result cho bước final aggregation.
- So sánh hash-by-key, range-by-key, round-robin và salted hash.
- Xác minh mọi strategy đều cho cùng kết quả tổng hợp.
- Phân tích skew ratio, coefficient of variation, partial record count và chi phí cần cân nhắc.

Đây là mô phỏng deterministic ở mức partition và aggregation. Nó không giả lập network latency, executor scheduling hay disk spill; các yếu tố đó sẽ được bổ sung trong phần mở rộng benchmark.

## 2. Bài toán và dữ liệu đầu vào

Mỗi record là một đơn hàng có cấu trúc:

| Field | Kiểu | Ý nghĩa |
|---|---|---|
| eventId | long | ID duy nhất của event |
| customerId | string | Key dùng để tổng hợp doanh thu |
| amountCents | long | Giá trị đơn hàng tính bằng cent |

Dataset mặc định có 1.000.000 record, 10.000 customer thông thường và một customer đặc biệt `customer-00000`.

| Nhóm record | Tỷ lệ | Số lượng kỳ vọng |
|---|---:|---:|
| Hot customer `customer-00000` | 60% | 600.000 |
| 10.000 customer còn lại | 40% | 400.000 |

Trong nhóm thông thường, customer được chọn gần đều. Seed cố định giúp lần chạy có thể tái lập. Mỗi event có amount dương được sinh độc lập với customer key để ta kiểm tra cả tổng tiền và số lượng record.

~~~mermaid
flowchart LR
    G["Deterministic generator"] --> D["1,000,000 OrderEvent"]
    D --> P["Partition strategy"]
    P --> L["Local aggregation"]
    L --> X["Partial results / shuffle"]
    X --> F["Final aggregation by customerId"]
    F --> V["Correctness + skew metrics"]
~~~

## 3. Vì sao data skew làm chậm pipeline?

Giả sử 16 task xử lý cùng một lượng dữ liệu. Nếu dữ liệu được chia đều, mỗi task nhận khoảng 62.500 record. Nhưng khi partition theo `hash(customerId)`, toàn bộ 600.000 record của hot customer đi vào cùng một partition.

Task nóng phải xử lý phần lớn workload; các task khác có thể hoàn tất sớm rồi chờ stage barrier hoặc kết quả từ task cuối. Thời gian stage thường bị chi phối bởi task chậm nhất.

~~~mermaid
flowchart LR
    S["Order events"] --> H["Hash by customerId"]
    H --> P0["Partition 0: hot key + normal keys"]
    H --> P1["Partition 1: normal keys"]
    H --> P2["Partition 2: normal keys"]
    H --> PN["... other partitions"]
    P0 --> W["Stage waits for slowest task"]
    P1 --> W
    P2 --> W
    PN --> W
~~~

Skew có thể làm tăng:
- Task duration và tail latency.
- Memory/state size của một vài task.
- Spill-to-disk và garbage collection.
- Queue wait ở downstream.
- Network hot spot nếu một partition nhận nhiều shuffle data.
- Thời gian checkpoint hoặc recovery của partition lớn.

Thêm worker không tự giải quyết skew nếu cùng một key vẫn được gửi về cùng partition. Cần thay đổi cách phân phối hoặc chia nhỏ công việc của hot key.

## 4. Phân biệt partitioning với parallelism

Parallelism cho biết có bao nhiêu task có thể chạy đồng thời. Partitioning quyết định record được gán cho task nào. Tăng parallelism từ 16 lên 64 nhưng vẫn hash theo customerId không chia một hot key thành 4 phần; tất cả record của key đó vẫn đi cùng một partition trong keyed operator.

Partitioning phải giữ semantics của computation. Với keyed state hoặc keyed aggregation, các record cùng key thường phải được gom về cùng logical owner. Nếu chia key tùy tiện, cần thêm bước merge để khôi phục kết quả theo key gốc.

## 5. Các strategy sẽ so sánh

| Strategy | Cách gán partition | Điểm mạnh | Hạn chế với hot key |
|---|---|---|---|
| Hash by key | `hash(customerId) mod P` | Cùng key luôn cùng partition; phù hợp keyed state | Một hot key dồn vào một partition |
| Range by key | Chia miền key thành các khoảng | Hữu ích cho range scan và giữ thứ tự theo key | Một key không thể tự chia qua nhiều range; khoảng có phân phối lệch vẫn nóng |
| Round-robin | Luân phiên record qua partition | Cân bằng số record đầu vào | Phá co-location theo key; cần shuffle/merge trước keyed result |
| Salted hash | `hash(key, salt) mod P` cho hot key | Chia tải của hot key qua nhiều partition | Cần final merge theo key gốc; salt phải ổn định trong một lần xử lý |

Ta cũng xem local combiner và two-stage aggregation. Đây là kỹ thuật giảm lượng dữ liệu trung gian; nó có thể kết hợp với nhiều partition strategy nhưng không thay thế việc chọn partitioner.

## 6. Hash partitioning theo key

Hash partitioning tính một hàm băm từ key rồi ánh xạ vào số partition:

\[partition = floorMod(hash(key), P)\]

Ưu điểm là record cùng key được gửi tới cùng partition, giúp aggregate hoặc join theo key không cần bước merge toàn cục sau mỗi record. Nhược điểm là phân phối record phụ thuộc phân phối key. Nếu một key chiếm 60% dữ liệu, partition chứa key đó cũng nhận gần 60% input.

Hash partitioning thường phù hợp khi key có cardinality và phân phối tương đối đều. Khi key skew, hãy kiểm tra heavy hitters trước khi tăng parallelism.

## 7. Range partitioning theo key

Range partitioning chia miền key thành các khoảng. Ví dụ customer number 0–10.000 có thể được chia thành 16 khoảng liên tiếp. Cách này hữu ích khi downstream cần range scan hoặc thứ tự theo key.

Nhưng range partitioning không tự chia một giá trị key thành nhiều phần. Nếu `customer-00000` có 600.000 record, tất cả vẫn nằm trong range chứa key đó. Range boundary dựa trên quantile có thể cân bằng số key hoặc số record ở mức tổng thể, nhưng không thể tách một key duy nhất nếu semantics yêu cầu cùng key ở một partition.

Range partitioning còn phụ thuộc chất lượng sampling và boundary. Boundary cũ có thể mất cân bằng khi phân phối dữ liệu thay đổi.

## 8. Round-robin partitioning

Round-robin gán record theo vòng lặp:

\[partition = eventId \bmod P\]

Nếu eventId tăng đều và mỗi record có chi phí tương tự, số record ở các partition gần như bằng nhau. Tuy nhiên, các record cùng customerId có thể nằm ở nhiều partition.

Vì vậy round-robin phù hợp để cân bằng một stage stateless hoặc làm first-stage distribution. Nếu cần aggregate theo customerId, mỗi partition có thể tính partial aggregate cục bộ, sau đó shuffle các partial result theo customerId để final aggregate. Không được coi kết quả local của từng partition là kết quả cuối cùng theo key.

## 9. Local combine và two-stage aggregation

Local combine gom các record cùng key ngay trong partition trước khi shuffle. Ví dụ 100.000 event của một customer trong partition có thể được rút thành một partial row gồm sumAmount và count.

Two-stage aggregation gồm:
1. **Local/partial aggregate:** mỗi source partition tính kết quả tạm theo key.
2. **Final aggregate:** shuffle các partial row theo key gốc rồi merge.

Với phép cộng, partial state là (sum, count) và merge bằng cách cộng từng thành phần. Với average, không được lấy trung bình các average một cách trực tiếp nếu số record mỗi partial khác nhau; phải merge (sum, count) rồi tính sum / count ở cuối.

Local combine giảm số record truyền qua network, nhưng nếu hash-by-key đặt toàn bộ hot key vào một source partition, task đó vẫn phải đọc và xử lý tất cả record của key. Nó giảm shuffle nhưng không nhất thiết giảm compute skew ở stage đầu.

## 10. Salted hash partitioning

Salting tạo thêm một thành phần phân biệt cho hot key. Thay vì phân vùng trực tiếp theo customerId, ta dùng cặp (customerId, salt):

\[partition = floorMod(hash(customerId, salt), P)\]

Với hot key, salt có thể được tạo từ event ID hoặc một phép băm ổn định. Ví dụ 16 salt bucket cho 16 partition giúp record hot key được chia thành nhiều nhóm. Với key bình thường, có thể đặt salt bằng 0 để tránh tăng cardinality không cần thiết.

Ở bước cuối, bỏ salt và merge theo customerId gốc. Vì thế salted hash thường cần two-stage aggregation.

Điều kiện quan trọng: phép tổng hợp phải có partial state và merge operation đúng. Sum/count/min/max dễ kết hợp; average cần giữ sum và count; distinct count chính xác hoặc một số phép toán không associative có thể cần state lớn hơn hoặc thuật toán riêng.

## 11. Chọn salt factor

Salt factor S là số nhóm mà hot key được chia ra. Nếu S quá nhỏ, skew còn lại; nếu quá lớn, số partial result, state và chi phí merge tăng.

| Salt factor | Tác động |
|---:|---|
| 1 | Không chia hot key; tương đương hash key |
| 4 | Chia hot key thành tối đa 4 nhóm |
| 8 | Chia hot key thành tối đa 8 nhóm |
| 16 | Có thể phân tán hot key qua cả 16 partition trong mô hình dự án |
| Lớn hơn P | Nhiều salt có thể ánh xạ về cùng partition; thêm overhead mà không tăng số task |

Trong dự án, dùng P = 16 và S = 16. Trong hệ thống thực, chọn S từ số partition, phân phối hot key, throughput từng task và chi phí final merge. Có thể chỉ salting top-K hot key thay vì áp dụng cho mọi key.

## 12. Định nghĩa metric để so sánh

Đo ít nhất các metric sau cho mỗi stage:

| Metric | Công thức/ý nghĩa | Cách đọc |
|---|---|---|
| Min load | Số record ít nhất ở một partition | Cho biết partition ít việc |
| Mean load | Tổng record chia số partition | Baseline để so sánh |
| Max load | Số record lớn nhất ở một partition | Thường quyết định stage tail |
| Max/mean ratio | maxLoad / meanLoad | Càng gần 1 càng cân bằng |
| Coefficient of variation (CV) | stddev(load) / mean(load) | Độ phân tán tương đối giữa partition |
| Partial count | Số partial aggregate phát ra | Đại diện một phần shuffle volume |
| Final load | Số partial row mỗi final partition nhận | Kiểm tra skew ở merge stage |
| Correctness | Final aggregate có bằng kết quả tham chiếu không | Bắt lỗi do partition/merge sai |

Không chỉ đo số record. Record có kích thước hoặc chi phí xử lý khác nhau thì cần đo bytes, CPU time, state bytes và task duration. Một partition có ít record nhưng payload rất lớn vẫn có thể là bottleneck.

## 13. Dataset kỳ vọng và phân phối tải

Với 1.000.000 event, 60% thuộc hot key và 16 partition:
- Hash by key: một partition nhận khoảng 600.000 hot event cộng phần key thường được hash vào đó; 15 partition còn lại chỉ nhận phần key thường.
- Range by key: range chứa key 0 nhận toàn bộ hot event và một phần key thường; các range khác nhận phần còn lại.
- Round-robin: mỗi partition nhận chính xác hoặc gần 62.500 event vì event ID được phân phối vòng đều.
- Salted hash với 16 salt: hot event được chia gần đều, khoảng 37.500 record cho mỗi salt trước khi cộng record key thường.

Đây là kỳ vọng của generator và partitioner đã định nghĩa. Hash distribution của key thường vẫn có sai số nhỏ do số key hữu hạn.

## 14. Kiến trúc pipeline cần triển khai

~~~mermaid
flowchart TD
    A["Generate events + reference aggregate"] --> B["Choose partition strategy"]
    B --> C["Assign each event to source partition"]
    C --> D["Local aggregate by key or key+salt"]
    D --> E["Emit partial aggregates"]
    E --> F["Hash partials by original customerId"]
    F --> G["Final aggregate"]
    G --> H["Compare with reference"]
    C --> M["Input load metrics"]
    D --> N["Partial count metrics"]
    F --> O["Final partition metrics"]
~~~

Pipeline có hai loại key:
- LocalKey(customerId, salt): key dùng trong partial aggregation; với strategy không salting, salt luôn bằng 0.
- customerId: key dùng ở final aggregation để trả kết quả theo nghiệp vụ.

Giữ riêng hai khái niệm này giúp tránh lỗi phổ biến: merge theo (customerId, salt) ở bước cuối khiến một customer có nhiều kết quả riêng, không còn là tổng hợp theo customer.

## 15. Chuẩn bị môi trường

Yêu cầu:
- JDK 17 trở lên.
- Một thư mục làm việc riêng cho project.
- Không cần broker, database hoặc cluster; mô phỏng chạy trên một JVM.

Tạo file SkewPartitioningLab.java. Chương trình dùng record, enum, SplittableRandom, HashMap và các phép tính thống kê của Java chuẩn.

Chọn cấu hình ban đầu:

~~~text
EVENT_COUNT = 1_000_000
PARTITIONS = 16
CUSTOMER_COUNT = 10_000
HOT_RATIO = 0.60
SALT_BUCKETS = 16
RANDOM_SEED = 2026
~~~

Không thay đổi nhiều tham số cùng lúc ở lần chạy đầu. Giữ nguyên dataset và seed để so sánh công bằng giữa các strategy.

## 16. Mô hình dữ liệu và accumulator

Aggregate cần lưu cả tổng tiền và số record để hỗ trợ sum và average chính xác:

~~~java
record Event(long id, String customerId, long amountCents) {}

record LocalKey(String customerId, int salt) {}

record Aggregate(long sumCents, long count) {
    Aggregate merge(Aggregate other) {
        return new Aggregate(
                Math.addExact(sumCents, other.sumCents),
                Math.addExact(count, other.count));
    }
}

~~~

Math.addExact giúp phát hiện overflow thay vì âm thầm wrap-around. Trong workload thực tế, cần xác định giới hạn tổng tiền và chọn kiểu số phù hợp. Không dùng double cho số tiền nếu yêu cầu độ chính xác thập phân.

Đây là snippet mô tả data shape. File hoàn chỉnh ở phần tiếp theo khai báo các record này bên trong class `SkewPartitioningLab`; hãy dùng nguyên file hoàn chỉnh ở phần 17 thay vì ghép hai đoạn code thành một file.

Ở local stage, accumulator được lưu theo LocalKey. Khi emit partial, chỉ giữ customerId gốc, sum và count. Salt không còn cần thiết sau khi đã phân tán tải và tính xong partial aggregate.

## 17. Cài đặt chương trình mô phỏng

Đặt toàn bộ code sau vào `SkewPartitioningLab.java`. Mỗi strategy nhận cùng một danh sách event và cùng số partition. Local aggregate tạo partial theo `(customerId, salt)`; final aggregate luôn merge theo `customerId` gốc.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.SplittableRandom;

public class SkewPartitioningLab {
    static final int EVENT_COUNT = 1_000_000;
    static final int PARTITIONS = 16;
    static final int CUSTOMER_COUNT = 10_000;
    static final int SALT_BUCKETS = 16;
    static final double HOT_RATIO = 0.60;
    static final String HOT_KEY = "customer-00000";
    static final long RANDOM_SEED = 2026L;

    enum Strategy { HASH_BY_KEY, RANGE_BY_KEY, ROUND_ROBIN, SALTED_HASH }

    record Event(long id, String customerId, long amountCents) {}
    record LocalKey(String customerId, int salt) {}

    record Aggregate(long sumCents, long count) {
        Aggregate merge(Aggregate other) {
            return new Aggregate(
                    Math.addExact(sumCents, other.sumCents),
                    Math.addExact(count, other.count));
        }
    }

    record Result(long[] inputLoads, long[] finalLoads,
                  long partialCount, Map<String, Aggregate> aggregates) {}

    public static void main(String[] args) {
        List<Event> events = new ArrayList<>(EVENT_COUNT);
        Map<String, Aggregate> reference = new HashMap<>();
        generate(events, reference);

        System.out.printf(Locale.ROOT,
                "events=%d customers=%d partitions=%d hotRatio=%.2f seed=%d%n",
                events.size(), CUSTOMER_COUNT, PARTITIONS, HOT_RATIO, RANDOM_SEED);

        for (Strategy strategy : Strategy.values()) {
            long started = System.nanoTime();
            Result result = run(strategy, events);
            double elapsedMs = (System.nanoTime() - started) / 1_000_000.0;
            boolean correct = reference.equals(result.aggregates());
            if (!correct) {
                throw new IllegalStateException("Incorrect result for " + strategy);
            }
            System.out.printf(Locale.ROOT,
                    "%-14s elapsedMs=%.2f input{%s} partials=%d final{%s} correct=%s%n",
                    strategy, elapsedMs, describe(result.inputLoads()),
                    result.partialCount(), describe(result.finalLoads()), correct);
        }
    }

    static void generate(List<Event> events, Map<String, Aggregate> reference) {
        SplittableRandom random = new SplittableRandom(RANDOM_SEED);
        for (int i = 0; i < EVENT_COUNT; i++) {
            String customerId;
            if (random.nextDouble() < HOT_RATIO) {
                customerId = HOT_KEY;
            } else {
                int number = 1 + random.nextInt(CUSTOMER_COUNT);
                customerId = String.format(Locale.ROOT, "customer-%05d", number);
            }

            long amount = 100L + random.nextLong(500_000L);
            Event event = new Event(i, customerId, amount);
            events.add(event);
            reference.merge(customerId, new Aggregate(amount, 1L), Aggregate::merge);
        }
    }

    static Result run(Strategy strategy, List<Event> events) {
        List<Map<LocalKey, Aggregate>> local = new ArrayList<>(PARTITIONS);
        for (int p = 0; p < PARTITIONS; p++) {
            local.add(new HashMap<>());
        }

        long[] inputLoads = new long[PARTITIONS];
        for (Event event : events) {
            int partition = partition(strategy, event);
            int salt = salt(strategy, event);
            inputLoads[partition]++;
            LocalKey key = new LocalKey(event.customerId(), salt);
            local.get(partition).merge(
                    key, new Aggregate(event.amountCents(), 1L), Aggregate::merge);
        }

        long[] finalLoads = new long[PARTITIONS];
        long partialCount = 0L;
        Map<String, Aggregate> finalAggregates = new HashMap<>();
        for (int p = 0; p < PARTITIONS; p++) {
            for (Map.Entry<LocalKey, Aggregate> entry : local.get(p).entrySet()) {
                LocalKey localKey = entry.getKey();
                Aggregate partial = entry.getValue();
                int finalPartition = Math.floorMod(
                        localKey.customerId().hashCode(), PARTITIONS);
                finalLoads[finalPartition]++;
                partialCount++;
                finalAggregates.merge(localKey.customerId(), partial, Aggregate::merge);
            }
        }

        return new Result(inputLoads, finalLoads, partialCount, finalAggregates);
    }

    static int partition(Strategy strategy, Event event) {
        return switch (strategy) {
            case HASH_BY_KEY -> Math.floorMod(
                    event.customerId().hashCode(), PARTITIONS);
            case ROUND_ROBIN -> (int) (event.id() % PARTITIONS);
            case RANGE_BY_KEY -> {
                int keyNumber = customerNumber(event.customerId());
                yield Math.min(PARTITIONS - 1,
                        keyNumber * PARTITIONS / (CUSTOMER_COUNT + 1));
            }
            case SALTED_HASH -> Math.floorMod(
                    31 * event.customerId().hashCode() + salt(strategy, event),
                    PARTITIONS);
        };
    }

    static int salt(Strategy strategy, Event event) {
        if (strategy == Strategy.SALTED_HASH
                && HOT_KEY.equals(event.customerId())) {
            return (int) (event.id() % SALT_BUCKETS);
        }
        return 0;
    }

    static int customerNumber(String customerId) {
        return Integer.parseInt(customerId.substring("customer-".length()));
    }

    static String describe(long[] loads) {
        long min = Arrays.stream(loads).min().orElse(0L);
        long max = Arrays.stream(loads).max().orElse(0L);
        double mean = Arrays.stream(loads).average().orElse(0.0);
        double variance = 0.0;
        for (long load : loads) {
            double difference = load - mean;
            variance += difference * difference;
        }
        variance /= loads.length;
        double cv = mean == 0.0 ? 0.0 : Math.sqrt(variance) / mean;
        double maxMean = mean == 0.0 ? 0.0 : max / mean;
        return String.format(Locale.ROOT,
                "min=%d mean=%.1f max=%d max/mean=%.2f CV=%.3f",
                min, mean, max, maxMean, cv);
    }
}
~~~

Chương trình cố ý dùng một JVM để người học tập trung vào logic partitioning. `inputLoads` đo tải record của source stage; `partialCount` đo số aggregate row được phát ra sau local combine; `finalLoads` đo số partial row tới từng partition ở final stage. So sánh `reference` với `finalAggregates` kiểm tra cả sum và count cho từng customer.

## 18. Biên dịch và chạy

Trong terminal tại thư mục chứa file:

~~~bash
javac --release 17 SkewPartitioningLab.java
java SkewPartitioningLab
~~~

Nếu máy có giới hạn heap thấp, giảm EVENT_COUNT xuống 200.000 trước, sau đó tăng dần. Chương trình giữ dataset trong memory để chạy nhiều strategy trên cùng input; khi benchmark cluster thực, nên dùng source replay hoặc dataset snapshot thay vì giữ toàn bộ record trong một process.

Chạy nhiều lần với cùng seed để xác nhận tính tái lập. Để thử ảnh hưởng của phân phối, thay HOT_RATIO hoặc generator nhưng phải dùng cùng dataset cho mọi strategy trong một lượt so sánh.

## 19. Đọc output

Chương trình in một dòng cho mỗi strategy, gồm input load, partial count, final load và cờ correctness.

~~~text
HASH_BY_KEY    elapsedMs=... input{min=... mean=... max=... max/mean=... CV=...} partials=... final{...} correct=true
RANGE_BY_KEY   elapsedMs=... input{...} partials=... final{...} correct=true
ROUND_ROBIN    elapsedMs=... input{...} partials=... final{...} correct=true
SALTED_HASH    elapsedMs=... input{...} partials=... final{...} correct=true
~~~

Không dùng số liệu minh họa ở đây như benchmark tuyệt đối. Kết quả thực tế phụ thuộc JDK, CPU, memory, số event, seed và cách triển khai. Hãy tập trung vào xu hướng:
- Hash và range có một partition nhận phần lớn hot key.
- Round-robin cân bằng input records gần như tuyệt đối.
- Salted hash chia hot key qua các salt bucket và thường làm input load cân bằng hơn hash/range.
- Round-robin thường phát nhiều partial row hơn vì cùng một normal key có thể xuất hiện ở nhiều source partition.
- Salted hash chỉ chia hot key; các key thường vẫn được hash trực tiếp nên số partial row thường thấp hơn round-robin.
- Final aggregate vẫn phải cho kết quả giống reference ở cả bốn strategy.

## 20. Vì sao round-robin tạo nhiều partial row?

Giả sử có 10.000 customer thông thường. Với hash-by-key, mỗi customer thường được gán vào một partition; local combiner phát tối đa một partial row cho key đó. Hot key cũng chỉ phát một partial row vì nó nằm ở một partition.

Với round-robin, cùng một customer có thể xuất hiện ở cả 16 partition. Mỗi partition tạo một partial row cho key đó nếu partition có ít nhất một event của customer. Vì vậy partial count có thể tiến gần số customer nhân số partition, dù input load rất cân bằng.

Điều này thể hiện trade-off: round-robin cân bằng compute ở first stage nhưng có thể tăng shuffle volume và số state entry của local combiner. Với cardinality rất cao, local map trên mỗi partition có thể lớn.

## 21. Vì sao salted hash giảm skew mà vẫn giữ shuffle hợp lý?

Salted hash chỉ thêm salt cho hot key. Với 16 salt bucket, hot customer được chia thành tối đa 16 nhóm. Các customer bình thường giữ salt 0 nên vẫn co-locate theo customerId.

Local combiner phát tối đa 16 partial row cho hot customer, một row cho mỗi salt xuất hiện trong partition tương ứng. Customer thông thường thường chỉ tạo một partial row. Final stage merge các partial theo customerId gốc.

Nhờ vậy strategy kết hợp hai mục tiêu:
- Phân tán compute của hot key ở first stage.
- Giữ các key bình thường co-locate để hạn chế partial row.

Đây là lý do salted hash thường phù hợp khi chỉ một tỷ lệ nhỏ key gây skew. Nếu hầu hết key đều skew hoặc phân phối thay đổi liên tục, có thể cần adaptive partitioning, heavy-hitter detection hoặc repartition dựa trên sampling.

## 22. Đo thời gian và so sánh công bằng

Code ghi elapsedMs quanh hàm run, không tính thời gian generate dataset. Đây là thời gian mô phỏng gồm phân vùng, local aggregation và final merge trên một JVM.

Một lần đo không đủ để kết luận strategy nào nhanh hơn. JVM cần warm-up; thứ tự chạy có thể ảnh hưởng cache và GC; strategy có thể cấp phát memory khác nhau. Để benchmark nghiêm túc:
1. Chạy warm-up một hoặc vài lượt trước khi ghi số liệu.
2. Chạy mỗi strategy nhiều lần trên cùng dataset.
3. Luân phiên hoặc xáo trộn thứ tự strategy giữa các lượt.
4. Ghi median và p95 elapsed time thay vì chỉ lấy một lần.
5. Ghi GC time, peak heap và allocation nếu có profiler.
6. Giữ cùng JDK, heap limit, CPU quota và cấu hình máy.
7. Tách thời gian generate data khỏi thời gian partition/aggregate.

Đối với distributed engine, đo thêm shuffle bytes, network time, task duration distribution, spill bytes, state size, queue wait và stage critical path. Thời gian trên một JVM chỉ giúp so sánh chi phí thuật toán trong mô phỏng; không đại diện đầy đủ cho cluster.

## 23. Phân tích phân phối tải dự kiến

Với 1.000.000 record và 16 partition, mean input load luôn là 62.500 record/partition.

| Strategy | Input load dự kiến | Max/mean dự kiến | Nhận xét |
|---|---|---:|---|
| Hash by key | Một partition khoảng 600.000 hot record cộng normal records; phần còn lại khoảng 25.000 mỗi partition | Gần 10 | Một task nóng rõ rệt |
| Range by key | Range đầu chứa hot key và khoảng 1/16 số normal keys | Gần 10 | Range boundary không chia được cùng một key |
| Round-robin | Mỗi partition 62.500 record | 1 | Cân bằng input count trong generator này |
| Salted hash | Hot key chia thành 16 bucket, khoảng 37.500 hot record mỗi bucket cộng normal records | Gần 1 | Cân bằng tốt nếu salt phân tán đều |

Các con số là ước lượng theo cấu hình generator. Hash và salted hash của normal keys có dao động ngẫu nhiên; số đo thực tế sẽ khác đôi chút. Range partition được chia theo số customer ID nên hot key vẫn tập trung ở range đầu.

## 24. Trade-off cần ghi nhận

Không chọn strategy chỉ dựa trên max/mean. Ghi nhận ít nhất bốn mặt:

| Mặt đánh giá | Câu hỏi |
|---|---|
| Compute balance | Task nặng nhất có giảm không? Input count có phản ánh CPU cost không? |
| Shuffle cost | Có bao nhiêu partial row/byte phải truyền? Số lần exchange có tăng không? |
| State/memory | Local combiner giữ bao nhiêu key? Final merge giữ bao nhiêu state? Có spill không? |
| Correctness/semantics | Có giữ đúng aggregate, ordering, window, join và dedup semantics không? |

Round-robin có thể tạo nhiều partial row khi cardinality cao. Salted hash tăng độ phức tạp vì cần phát hiện hot key, tạo salt và merge. Hash-by-key đơn giản, có semantics tự nhiên cho keyed state, nhưng không xử lý hot key đơn lẻ. Range partition phù hợp workload cần range locality nhưng cần boundary tốt.

## 25. Khi nào salting không phù hợp?

Salting không phải giải pháp chung cho mọi operator:
- Với phép tính không có associative merge, không thể tùy tiện tính partial rồi hợp nhất.
- Với keyed state cần thứ tự tuyệt đối cho cùng key, chia key có thể làm mất ordering nếu không có sequence/merge protocol.
- Với join, salting một phía mà không điều chỉnh phía còn lại có thể làm mất match. Có thể cần replicate/broadcast hoặc gắn salt tương ứng cho cả hai phía.
- Nếu nhiều key đều nặng, hard-code một hot key không đủ; cần heavy-hitter detection hoặc adaptive repartitioning.
- Nếu bottleneck là sink, network hoặc source, phân vùng lại aggregate không giải quyết được nút thắt.

Với average, dùng partial (sum, count). Với variance, cần một mergeable statistical state phù hợp. Với exact distinct count, partial set có thể rất lớn; cân nhắc thuật toán/structure khác theo yêu cầu chính xác.

## 26. Tiêu chí nghiệm thu

Dự án đạt yêu cầu khi:
- Dataset có seed cố định và đúng tỷ lệ hot key đã cấu hình.
- Cả bốn strategy tạo đủ 16 partition.
- Input load được thống kê bằng min, mean, max, max/mean và CV.
- Local combine phát partial result và final stage merge theo customerId gốc.
- reference và final aggregate bằng nhau cho mọi customer ở mọi strategy.
- Round-robin cho input count gần như đều trong cấu hình hiện tại.
- Hash/range cho thấy hot key tập trung ở một partition.
- Salted hash chia tải hot key qua salt bucket và giảm max/mean.
- Partial count và final load được báo cáo để đánh giá shuffle.
- Báo cáo có phân tích trade-off và không kết luận chỉ dựa trên một lần đo elapsed time.

## 27. Bài tập mở rộng

1. Thay đổi HOT_RATIO và vẽ biểu đồ max/mean theo tỷ lệ hot key.
2. Tăng số partition trong khi giữ salt factor cố định; quan sát điểm skew bắt đầu tăng lại.
3. So sánh salt factor 4, 8, 16, 32 và tính chi phí final merge.
4. Tạo 10 hot key với tần suất khác nhau và chỉ salt top-K.
5. Dùng sampling để tự phát hiện heavy hitters trước khi chọn partitioner.
6. Chia workload thành stage stateless, keyed aggregate và final merge; chọn partition strategy riêng cho từng stage.
7. Thêm byteSize cho Event và so sánh record load với byte load.
8. Thay aggregate sum bằng average, đảm bảo merge (sum, count) chính xác.
9. Mô phỏng join hai bảng có skew và thiết kế salting nhất quán hai phía.
10. Đề xuất adaptive partitioning khi phân phối key thay đổi theo thời gian.

## 28. Tổng kết

Hash partitioning bảo đảm co-location theo key nhưng một hot key có thể làm một task nhận phần lớn dữ liệu. Range partitioning hỗ trợ locality theo miền key nhưng không thể tự chia cùng một key qua nhiều range. Round-robin cân bằng số record ở stage đầu nhưng làm một key xuất hiện trên nhiều partition, vì vậy cần local combine và final merge. Salted hash chia hot key thành nhiều nhóm, giữ key thường co-locate và hợp nhất partial result theo key gốc.

**Kết quả quan trọng của dự án là chọn partitioning theo semantics và phân phối dữ liệu, sau đó đo cả compute load, shuffle và correctness.** Không có một partitioner tốt nhất cho mọi graph; chiến lược phù hợp có thể khác nhau giữa source, stateless transform, keyed state, aggregate và sink.

# Chuyển dữ liệu giữa các nút (shuffle) và chi phí mạng

Một hệ thống phân tích bán hàng đọc hàng triệu giao dịch từ nhiều máy. Mỗi máy có thể chuẩn hóa dữ liệu, lọc bản ghi lỗi và tính toán một số thống kê tại chỗ. Nhưng để tính tổng doanh thu theo `categoryCode`, mọi đóng góp thuộc cùng một danh mục cần được kết hợp đúng cách, dù ban đầu chúng nằm trên các máy khác nhau. Bước đưa dữ liệu đến những nút có trách nhiệm tổng hợp thường được gọi là **shuffle**.

Shuffle cho phép mở rộng các phép `groupBy`, `join`, `dedup` và sắp xếp trên nhiều nút. Đổi lại, nó có thể tạo ra lượng **network traffic**, serialization, disk spill, chờ truyền dữ liệu, cấp phát bộ nhớ và mất cân bằng tải lớn. Một pipeline có thêm 100 worker chưa chắc nhanh hơn khi mọi worker đều gửi dữ liệu qua mạng tới vài reducer quá tải.

Trong chương **Xử lý phân tán** của module **DATA_PROCESSING**, bài học này hướng dẫn nhận biết shuffle, tính chi phí, chọn partitioning, giảm lượng dữ liệu phải chuyển và kiểm chứng kết quả. Các ví dụ liên hệ với chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API, đồng thời giải quyết batch, streaming, state, cửa sổ thời gian, backpressure, lỗi và khôi phục.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích shuffle là gì, vì sao nó thường xuất hiện ở các phép biến đổi **wide dependency** như repartition, groupByKey, distributed join và global sort.
2. Phân biệt **phân vùng logic**, **truyền dữ liệu giữa các tiến trình** và **byte thực sự đi qua mạng**.
3. Ước lượng số record, số byte, thông điệp và độ trễ shuffle từ kích thước dữ liệu, số khóa và số partition.
4. Chọn hash partitioning/range partitioning và nhận diện **hot key**, partition lệch và skew.
5. Dùng **map-side combine** hoặc partial aggregation để giảm shuffle cho những phép toán có thể gộp đúng.
6. So sánh **repartition join**, **broadcast hash join**, **sort-merge join** và co-partitioned join theo chi phí mạng/bộ nhớ.
7. Viết Java 17 mô phỏng hash shuffle và tính byte truyền giữa các nút, kiểm tra kết quả với/không local combine.
8. Thiết kế backpressure, spill, checkpoint, retry và theo dõi performance khi shuffle lớn trong batch/streaming/phân tán.
9. Kiểm chứng một tối ưu shuffle **không làm đổi kết quả nghiệp vụ**, kể cả với bản ghi trùng, tiền nhiều đơn vị, late event và phép tính không dễ hợp nhất.

## 2. Shuffle là gì?

Giả sử có ba nút nguồn chứa các sự kiện:

```text
Node A: PHONE=1200, PHONE=300, BOOK=500, LAPTOP=2000
Node B: PHONE=700, BOOK=400, PHONE=-100, LAPTOP=300
Node C: PHONE=1500, BOOK=100, LAPTOP=800, PHONE=200
```

Hợp đồng là cộng `amountCents` theo **currency và category** sau khi đầu vào đã chuẩn hóa. Kết quả cuối phải là:

| Nhóm | Số bản ghi | Tổng (cent) |
|---|---:|---:|
| `(USD, PHONE)` | 6 | 3.800 |
| `(USD, BOOK)` | 3 | 1.000 |
| `(USD, LAPTOP)` | 3 | 3.100 |
| **Tổng** | **12** | **7.900** |

Không thể chỉ giữ ba báo cáo riêng của ba nút nếu người dùng cần một kết quả thống nhất theo nhóm. Phải có cơ chế đưa những bản ghi hoặc **kết quả cục bộ có thể gộp** về nơi chịu trách nhiệm cho từng khóa.

### 2.1. Luồng logic của shuffle

```mermaid
flowchart LR
    subgraph INPUT["Các nút nguồn"]
      A[Node A: sự kiện nhiều nhóm]
      B[Node B: sự kiện nhiều nhóm]
      C[Node C: sự kiện nhiều nhóm]
    end
    subgraph PART["Map / chuẩn hóa / chia partition"]
      PA[Partition by group key]
      PB[Partition by group key]
      PC[Partition by group key]
    end
    subgraph REDUCE["Các reducer chịu trách nhiệm theo khóa"]
      R0[Reducer 0]
      R1[Reducer 1]
      R2[Reducer 2]
    end
    A --> PA
    B --> PB
    C --> PC
    PA --> R0
    PA --> R1
    PA --> R2
    PB --> R0
    PB --> R1
    PB --> R2
    PC --> R0
    PC --> R1
    PC --> R2
```

Các mũi tên trong hình biểu diễn **khả năng định tuyến theo khóa**, không có nghĩa mỗi nút gửi mọi record đến mọi reducer. Với **hash partitioning**, mỗi record có đúng một reducer đích theo hàm phân vùng đã chọn; những record cùng khóa phải tới **cùng reducer** để tổng hợp đúng.

### 2.2. Shuffle không đồng nghĩa mọi byte đều qua mạng

Nếu mapper và reducer đích chạy trên cùng một máy hoặc dữ liệu đã được phân vùng đúng, một phần dữ liệu có thể được xử lý **cục bộ**. Có hai chỉ số cần tách:

- **Shuffle logical bytes:** tổng byte của các record/partial record đi qua ranh giới repartition, bất kể đích gần hay xa.
- **Cross-node network bytes:** phần byte thực sự cần đi qua mạng giữa các nút.

Trên hệ thống thực tế, số byte mạng còn bao gồm framing, protocol, checksum, metadata, retry, compression, TLS, truyền lại gói và các bản sao do storage/shuffle service tạo ra. Không đồng nhất kích thước object Java với số byte Ethernet.

## 3. Narrow dependency và wide dependency

Một số phép biến đổi có thể chạy trên từng partition mà **không cần chuyển dữ liệu giữa các partition**:

| Phép toán | Phụ thuộc thường gặp | Có thể tránh shuffle? |
|---|---|---|
| `map` chuẩn hóa mã, đổi kiểu | Narrow: mỗi record biến đổi độc lập | Thường có |
| `filter` dữ liệu hợp lệ | Narrow | Thường có |
| `flatMap` tách record | Thường narrow ở bước tạo record | Có, nếu không cần đổi partition |
| Tổng hợp cục bộ trong một partition | Narrow | Có |
| `groupBy(key)` toàn cụm | Wide nếu cùng key nằm nhiều partition | Chỉ tránh nếu dữ liệu đã co-partitioned phù hợp |
| `distinct` toàn cụm | Thường wide | Có thể giảm bằng dedup cục bộ, nhưng vẫn cần xét trùng xuyên partition |
| `join` hai bảng phân bố khác key | Wide | Có thể dùng broadcast hoặc co-partitioning |
| Global sort | Wide/range partition + merge | Thường cần trao đổi dữ liệu |
| Window aggregate theo key | Cần đưa cùng keyed state về owner | Có thể tránh shuffle mới nếu key partition đã phù hợp |

Tên API không tự cho biết sẽ có bao nhiêu shuffle. Một engine có thể hợp nhất nhiều operator, sử dụng partitioning đã biết hoặc chèn thêm exchange để đúng semantics. **Cần xem execution plan/physical plan và metric**, không suy luận chỉ từ tên hàm.

### Vì sao `Stream.groupingBy` trong Java không phải shuffle phân tán?

`sales.stream().collect(Collectors.groupingBy(...))` tạo nhóm **trong một JVM**. Ngay cả `parallelStream()` cũng không tự biến thành hệ nhiều máy: nó phân chia công việc trong một tiến trình, rồi combine kết quả trong bộ nhớ.

Trong hệ phân tán, việc gom nhóm đòi hỏi **định tuyến những partial kết quả từ nhiều tiến trình tới reducer thích hợp**, có serialization, communication, retry và commit. Java Collections giúp mô tả thuật toán nhóm/cục bộ, nhưng không thay thế tầng transport và điều phối phân tán.

## 4. Chi phí shuffle gồm những gì?

Nhìn từ một stage:

```text
T_shuffle ≈ T_serialize
          + T_buffer_or_spill
          + T_network_transfer
          + T_shuffle_fetch
          + T_deserialize
          + T_sort_or_merge
          + T_queue_and_backpressure
```

Các thành phần có thể **chồng lấn** khi engine pipeline nhiều bước, nên biểu thức trên là **bản đồ chi phí**, không phải phép cộng chính xác cho wall-clock latency. Thời gian hoàn thành một stage thường bị chi phối bởi reducer/chunk chậm nhất, không chỉ trung bình các nút.

| Loại chi phí | Biểu hiện | Điều nên đo |
|---|---|---|
| Network bandwidth | Truyền quá nhiều bytes | Network receive/send bytes/s, cross-node shuffle bytes |
| Network latency | Nhiều message nhỏ | Số request/fetch, RTT, connection reuse |
| Serialization | Đóng gói từng record, encode string | CPU/record, bytes encoded, GC allocation |
| Deserialization | Giải mã trên reducer | CPU, allocation, schema mismatch |
| Sort / merge | Chuẩn bị reduce hoặc sort-merge join | Sort time, number of runs, reducer CPU |
| RAM / buffer | Chứa output của mapper và input của reducer | Buffer bytes, queue depth, heap, RSS |
| Spill disk | Bộ nhớ không đủ để sort/hash | Spill bytes, disk I/O, compaction |
| Skew | Một reducer chứa phần lớn record | Max/median partition bytes, p99 task duration |
| Retry/failure | Task mất kết quả shuffle và gửi lại | Retry count, duplicate fetch, failed blocks |
| Checkpoint/state | Di chuyển state và snapshot | State bytes, checkpoint duration, restore time |

Một tối ưu **giảm network bytes** nhưng tăng quá nhiều CPU nén hoặc contention ở reducer chưa chắc giảm wall time. Phải xem cả **chi phí end-to-end**.

## 5. Ước lượng lưu lượng trước khi shuffle

Ký hiệu:

- `N`: số record cần chuyển sau lọc/chiếu cột.
- `b_raw`: số byte trung bình của một record trong định dạng truyền.
- `P`: số nút mapper hoặc partition nguồn.
- `U_p`: số khóa khác nhau tại mapper `p`.
- `b_partial`: byte một partial aggregate truyền đi.
- `r_remote`: tỷ lệ dữ liệu được chuyển **qua mạng** thay vì tới reducer cục bộ.

Nếu không có combine:

```text
B_raw_shuffle ≈ N × b_raw
B_raw_network ≈ B_raw_shuffle × r_remote
```

Nếu thực hiện **map-side combine** có thể gộp:

```text
B_combined_shuffle ≈ (SUM theo p của U_p) × b_partial
```

Hai công thức giả định kích thước mã hóa tương đối ổn định và bỏ qua network framing/retry/compression. Nếu mỗi record có khóa khác nhau thì `SUM(U_p) ≈ N`; vì partial record thường lớn hơn raw record, combine **có thể tăng** lượng byte. Nếu mỗi mapper có nhiều triệu record nhưng chỉ vài chục khóa, combine có thể làm giảm shuffle rất mạnh.

### 5.1. Ví dụ quy mô lớn

Giả sử:

```text
100.000.000 raw records
Mỗi record truyền khoảng 100 byte
100 mapper, mỗi mapper có 1.000 khóa nhóm
Partial SUM/COUNT mỗi khóa khoảng 32 byte
```

Khi đó, ước lượng rất thô:

```text
Không combine:
  100.000.000 × 100 B ≈ 10 GB logical shuffle

Có combine:
  100 × 1.000 × 32 B ≈ 3,2 MB logical shuffle
```

Chênh lệch lý thuyết rất lớn vì mỗi mapper đã biến nhiều record cùng khóa thành một bản `(sum,count)`. Nhưng nếu mapper có gần 1 triệu khóa riêng biệt, lợi ích giảm nhanh. Ngoài ra, combiner cần **state cục bộ**, CPU và RAM/spill của chính nó.

### 5.2. Không quên data locality

Một luồng repartition được định tuyến theo key tới ba reducer đặt trên ba máy. Trong trường hợp cân bằng và vị trí ngẫu nhiên, một phần thông điệp có thể đã ở đúng máy; **cross-node bytes nhỏ hơn logical shuffle bytes**. Khi tự triển khai thuật toán, nên tính riêng:

```text
logicalShuffleBytes = sum(bytes của mọi thông điệp repartition)
networkShuffleBytes = sum(bytes khi sourceNode != destinationNode)
```

Thực tế có thể còn shuffle service bên ngoài máy, network copy cho spill hoặc tiered storage. Data locality phải được đo theo topology của engine và deployment.

## 6. Hash partitioning và range partitioning

### 6.1. Hash partitioning

Một cách phổ biến:

```text
destinationPartition = floorMod(stableHash(groupKey), partitionCount)
```

Với cùng `groupKey`, cùng hàm băm, cùng seed và cùng số partition, mọi bản ghi đến cùng partition. Đây là điều kiện tiện lợi để tính `SUM/COUNT` theo khóa, nhưng chưa chứng minh reducer cân bằng: nếu một khóa có 70% bản ghi, toàn bộ 70% có thể dồn vào một reducer.

**Chuẩn hóa khóa trước khi partition:** `"Phone"`, `"PHONE"` và `" PHONE "` cần được coi là một nhóm nếu hợp đồng nghiệp vụ quy định. Nếu node A hash chuỗi thô còn node B hash chuỗi đã trim, các record cùng danh mục có thể đến những reducer khác nhau.

### 6.2. Range partitioning

Với sắp xếp theo `eventTime` hoặc `amount`, có thể chia partition theo khoảng giá trị:

```text
P0: timestamp < 10:00
P1: 10:00 <= timestamp < 11:00
P2: timestamp >= 11:00
```

Range partitioning hữu ích cho sort, range query và pruning, nhưng phân bố dữ liệu có thể lệch nặng nếu phần lớn event tập trung trong một giờ. Thường cần sampling/histogram hoặc lựa chọn ranh giới theo thực tế để cân bằng.

### 6.3. Đổi số partition không miễn phí

Nếu thay `partitionCount = 8` thành `16`, phần lớn khóa có thể chuyển owner. Trong batch, đó là một lần repartition lại. Trong streaming có keyed state, việc đổi số worker/partition cần **state migration/checkpoint/restore** và bảo toàn thứ tự/offset. Không được tự đổi modulus khi đang chạy rồi bỏ state của owner cũ.

Hàm băm Java `String.hashCode()` ổn định theo hợp đồng của Java nhưng không phải định dạng partitioner xuyên ngôn ngữ/phiên bản hệ thống. Production cần định nghĩa rõ **byte encoding, hash algorithm, seed, null handling, key normalization, version** và kiểm chứng khả năng tương thích khi restore hoặc đọc lại output cũ.

## 7. Map-side combine và partial aggregation

Giả sử dữ liệu tại một mapper:

```text
PHONE +1200
PHONE +300
PHONE -100
BOOK  +500
```

Nếu shuffle raw record, mapper gửi bốn thông điệp. Nếu tổng hợp cục bộ theo `(currency,category)`, có thể gửi:

```text
PHONE -> (count=3, sum=1400)
BOOK  -> (count=1, sum=500)
```

Reducer nhận các partial từ nhiều mapper rồi gộp thành kết quả cuối.

### 7.1. Khi nào phép gộp là hợp lệ?

| Phép tổng hợp | State cục bộ đúng để merge | Cảnh báo |
|---|---|---|
| `COUNT` | Số lượng | Cần chống trùng theo hợp đồng trước khi đếm |
| `SUM` | Tổng cùng đơn vị/currency | Kiểm tra overflow, tiền không cộng khác currency |
| `AVG` | Cặp `(sum,count)` | Không lấy trung bình các AVG từng mapper |
| `MIN/MAX` | Giá trị min/max cùng comparator | Quy tắc null/tie cần rõ |
| `COUNT(DISTINCT)` chính xác | Set ID hoặc phân vùng dedup theo khóa | Cộng distinct count cục bộ sẽ đếm trùng |
| `COUNT(DISTINCT)` xấp xỉ | Sketch có phép union phù hợp, ví dụ HLL | Chỉ khi nghiệp vụ chấp nhận sai số |
| Median/p99 | Trạng thái quantile sketch có phép merge hoặc external sort | Không lấy trung bình các median |
| Top-k | Candidate/top-k có chứng minh đủ để merge | Phải giữ tie-break và đúng yêu cầu top-k |
| Chuỗi sự kiện/CEP | Partial match + thứ tự/timeout phù hợp | Không thể gộp bằng một SUM đơn giản |

**Điều kiện nền tảng:** phép gộp phải có **state và phép combine đúng ngữ nghĩa**, thường mang tính kết hợp (*associative*). Với `long` không overflow, cộng số nguyên có tính kết hợp; với `double`, đổi thứ tự cộng có thể làm kết quả sai khác do floating-point rounding. Với `BigDecimal` có chính sách làm tròn từng partial, phải bảo đảm kết quả tương đương làm tròn cuối.

### 7.2. Lọc và chiếu cột sớm

Các bước trước shuffle nên loại những thông tin không cần cho reducer:

- `filter` bản ghi sai hoặc không thuộc phạm vi yêu cầu **trước** khi truyền.
- `map` chuyển payload lớn thành các trường dùng thật sự: `currency`, `category`, `amount`.
- Dedup theo ID trong phạm vi an toàn; nếu ID trùng nằm nhiều partition vẫn cần giải quyết trùng toàn cục.
- Partial combine cho `SUM/COUNT` khi số bản ghi cùng khóa đủ nhiều.

Chỉ được loại cột nếu downstream không còn cần chúng: nếu cần chứng minh tính duy nhất theo `eventId`, đừng vứt ID trước khi hoàn thành dedup. Nếu một bản ghi bị correction/đổi nhóm, việc chỉ giữ tổng có thể khiến không thể rút đóng góp cũ khi xử lý streaming.

### 7.3. `groupByKey` và `reduceByKey` khác về traffic

Trong các hệ hỗ trợ chúng, `groupByKey` có xu hướng cần đưa **toàn bộ giá trị của khóa** về reducer; `reduceByKey` hoặc phép aggregate có combiner có thể giảm số record trước mạng. Tuy nhiên, engine có thể tự tối ưu một số trường hợp hoặc có lý do cần group toàn bộ giá trị.

**Không mặc định mọi phép `groupingBy` được local combine đúng.** Muốn giữ tất cả giá trị để xuất danh sách, tính một thuật toán không merge được hoặc preserve ordering, việc nén về `sum` sẽ phá hợp đồng.

## 8. Java 17: mô phỏng shuffle raw so với local combine

Đoạn mã sau dùng **ba mapper trên ba nút logic**, mỗi nút có danh sách bán hàng. Mỗi record được chuẩn hóa sẵn và tính theo cent cùng `currency=USD`. `GroupKey` gồm currency và category; hàm `Math.floorMod(key.hashCode(), reducerCount)` dùng để chọn reducer đích.

Mô phỏng đo hai lựa chọn:

1. **Raw shuffle:** gửi mỗi `Sale` làm một thông điệp theo khóa.
2. **Local combine:** trước khi gửi, mỗi mapper dùng `HashMap<GroupKey, Stats>` cộng `SUM` và `COUNT`, rồi gửi một partial cho mỗi khóa cục bộ.

Để so sánh đơn giản, kích thước truyền được tính theo **wire format giả định**: 4 byte framing + UTF-8 key + 8 byte amount; với partial có thêm 8 byte count. Byte ở đây là **kích thước mô phỏng**, không phải byte network được đo. Mã cũng đo phần có `sourceNode != destinationNode` để phân biệt logical shuffle và cross-node traffic.

```java
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

public class ShuffleAndCombineDemo {
    record Sale(String currency, String category, long amountCents) {}
    record GroupKey(String currency, String category) {}

    record Stats(long count, long amountCents) {
        Stats plus(Stats other) {
            return new Stats(
                    Math.addExact(count, other.count()),
                    Math.addExact(amountCents, other.amountCents())
            );
        }
    }

    record Traffic(
            long messages, long logicalBytes, long remoteBytes
    ) {}

    record RunResult(
            Map<GroupKey, Stats> totals, Traffic traffic
    ) {
        RunResult {
            totals = Map.copyOf(totals);
        }
    }

    static final class Counters {
        long messages;
        long bytes;
        long remoteBytes;
    }

    static GroupKey keyOf(Sale sale) {
        Objects.requireNonNull(sale);
        if (sale.currency() == null || sale.currency().isBlank()
                || sale.category() == null
                || sale.category().isBlank()) {
            throw new IllegalArgumentException(
                    "Currency/category chưa chuẩn hóa");
        }
        return new GroupKey(sale.currency(), sale.category());
    }

    static int reducerFor(GroupKey key, int reducerCount) {
        if (reducerCount <= 0) {
            throw new IllegalArgumentException("Số reducer phải dương");
        }
        return Math.floorMod(key.hashCode(), reducerCount);
    }

    static int encodedBytes(GroupKey key, boolean partial) {
        // Mô hình wire format tự định nghĩa để so sánh.
        String serializedKey = key.currency() + "|" + key.category();
        int keyBytes = serializedKey.getBytes(
                StandardCharsets.UTF_8).length;
        int framing = 4;
        int sumBytes = Long.BYTES;
        int countBytes = partial ? Long.BYTES : 0;
        return Math.addExact(
                Math.addExact(framing, keyBytes),
                Math.addExact(sumBytes, countBytes));
    }

    static void send(
            int sourceNode,
            GroupKey key,
            Stats stats,
            boolean partial,
            Map<Integer, Map<GroupKey, Stats>> destinations,
            Counters counters,
            int reducerCount
    ) {
        int dest = reducerFor(key, reducerCount);
        int bytes = encodedBytes(key, partial);
        counters.messages = Math.addExact(counters.messages, 1L);
        counters.bytes = Math.addExact(counters.bytes, bytes);
        if (sourceNode != dest) {
            counters.remoteBytes =
                    Math.addExact(counters.remoteBytes, bytes);
        }

        // Tượng trưng cho việc gửi message tới reducer.
        destinations.computeIfAbsent(dest, ignored -> new HashMap<>())
                .merge(key, stats, Stats::plus);
    }

    static RunResult run(
            List<List<Sale>> nodes, boolean localCombine
    ) {
        int reducerCount = nodes.size(); // Một reducer/nút trong demo.
        if (reducerCount == 0) {
            throw new IllegalArgumentException("Thiếu nút nguồn");
        }

        Map<Integer, Map<GroupKey, Stats>> reducers =
                new TreeMap<>();
        Counters counters = new Counters();

        for (int nodeId = 0; nodeId < nodes.size(); nodeId++) {
            List<Sale> sales = nodes.get(nodeId);
            if (localCombine) {
                Map<GroupKey, Stats> partial = new HashMap<>();
                for (Sale sale : sales) {
                    partial.merge(
                            keyOf(sale),
                            new Stats(1L, sale.amountCents()),
                            Stats::plus
                    );
                }
                for (var entry : partial.entrySet()) {
                    send(nodeId, entry.getKey(), entry.getValue(),
                            true, reducers, counters, reducerCount);
                }
            } else {
                for (Sale sale : sales) {
                    send(nodeId, keyOf(sale),
                            new Stats(1L, sale.amountCents()),
                            false, reducers, counters, reducerCount);
                }
            }
        }

        // Mỗi key thuộc đúng một reducer. Gộp các bản kết quả
        // của reducer chỉ để hiển thị ở một tiến trình demo.
        Map<GroupKey, Stats> result = new HashMap<>();
        for (Map<GroupKey, Stats> reducer : reducers.values()) {
            reducer.forEach((key, stats) ->
                    result.merge(key, stats, Stats::plus));
        }

        return new RunResult(result, new Traffic(
                counters.messages, counters.bytes, counters.remoteBytes));
    }

    static List<List<Sale>> exampleNodes() {
        return List.of(
                List.of(
                        new Sale("USD", "PHONE", 1200),
                        new Sale("USD", "PHONE", 300),
                        new Sale("USD", "BOOK", 500),
                        new Sale("USD", "LAPTOP", 2000)
                ),
                List.of(
                        new Sale("USD", "PHONE", 700),
                        new Sale("USD", "BOOK", 400),
                        new Sale("USD", "PHONE", -100),
                        new Sale("USD", "LAPTOP", 300)
                ),
                List.of(
                        new Sale("USD", "PHONE", 1500),
                        new Sale("USD", "BOOK", 100),
                        new Sale("USD", "LAPTOP", 800),
                        new Sale("USD", "PHONE", 200)
                )
        );
    }

    static List<List<Sale>> repeatEachNode(
            List<List<Sale>> nodes, int times
    ) {
        if (times <= 0) {
            throw new IllegalArgumentException("times phải dương");
        }
        List<List<Sale>> copies = new ArrayList<>();
        for (List<Sale> node : nodes) {
            List<Sale> repeated = new ArrayList<>();
            for (int n = 0; n < times; n++) {
                repeated.addAll(node);
            }
            copies.add(List.copyOf(repeated));
        }
        return List.copyOf(copies);
    }

    static void assertEquivalent(
            RunResult raw, RunResult combined
    ) {
        if (!raw.totals().equals(combined.totals())) {
            throw new AssertionError(
                    "Shuffle và combine cho tổng khác nhau");
        }
    }

    public static void main(String[] args) {
        List<List<Sale>> nodes = exampleNodes();
        RunResult raw = run(nodes, false);
        RunResult combined = run(nodes, true);
        assertEquivalent(raw, combined);

        GroupKey phone = new GroupKey("USD", "PHONE");
        GroupKey book = new GroupKey("USD", "BOOK");
        GroupKey laptop = new GroupKey("USD", "LAPTOP");
        if (!raw.totals().get(phone).equals(new Stats(6, 3800))
                || !raw.totals().get(book).equals(new Stats(3, 1000))
                || !raw.totals().get(laptop).equals(new Stats(3, 3100))) {
            throw new AssertionError("Sai thống kê kỳ vọng");
        }

        System.out.println("rawMessages="
                + raw.traffic().messages());
        System.out.println("combinedMessages="
                + combined.traffic().messages());
        System.out.println("rawBytes="
                + raw.traffic().logicalBytes());
        System.out.println("combinedBytes="
                + combined.traffic().logicalBytes());

        List<List<Sale>> large = repeatEachNode(nodes, 1000);
        RunResult bigRaw = run(large, false);
        RunResult bigCombined = run(large, true);
        assertEquivalent(bigRaw, bigCombined);

        System.out.println("bigRawMessages="
                + bigRaw.traffic().messages());
        System.out.println("bigCombinedMessages="
                + bigCombined.traffic().messages());
        System.out.println("bigRawBytes="
                + bigRaw.traffic().logicalBytes());
        System.out.println("bigCombinedBytes="
                + bigCombined.traffic().logicalBytes());

        Comparator<GroupKey> order =
                Comparator.comparing(GroupKey::currency)
                        .thenComparing(GroupKey::category);
        Map<GroupKey, Stats> sorted = new TreeMap<>(order);
        sorted.putAll(raw.totals());
        sorted.forEach((key, stats) ->
                System.out.println(key + " -> " + stats));
    }
}
```

Kết quả tóm tắt với kích thước mã hóa đã định nghĩa:

```text
rawMessages=12
combinedMessages=9
rawBytes=252
combinedBytes=261

bigRawMessages=12000
bigCombinedMessages=9
bigRawBytes=252000
bigCombinedBytes=261
```

Ở tập nhỏ, **combine gửi ít message hơn nhưng lại gửi nhiều byte hơn**: mỗi partial phải chứa cả `count` nên 9 thông điệp partial vẫn lớn hơn 12 thông điệp raw. Khi lặp lại tập dữ liệu theo cùng nhóm 1.000 lần, 12.000 record được gom thành đúng chín partial trên ba mapper, giảm từ 252.000 xuống 261 byte **theo mô hình wire format giả định**.

Tổng của mỗi nhóm và số bản ghi sau combine **giữ nguyên**. Code còn tính `remoteBytes` khi source/destination khác nhau, nhưng không in sẵn giá trị vì điều này phụ thuộc hàm hash và topology đã chọn. Để nghiên cứu, có thể in thêm `raw.traffic().remoteBytes()` và `combined.traffic().remoteBytes()`.

### 8.1. Những giới hạn quan trọng của demo

- Đây là mô phỏng **trong một JVM**, không tạo socket hay chạy MapReduce/Spark/Flink. Byte là kích thước **wire format minh họa**, không phải kết quả đo throughput/CPU/network thực.
- Mỗi record được xem là một đóng góp hợp lệ; không có `eventId`, nguồn không trùng và đã hoàn tất chuẩn hóa. Lặp lại record 1.000 lần trong ví dụ có nghĩa **1.000 sự kiện hợp lệ khác nhau về occurrence**, không phải replay trùng ID. Production phải dedup riêng nếu hợp đồng yêu cầu.
- Java `record GroupKey` cung cấp `equals/hashCode` theo thành phần, nhưng định dạng partitioner xuyên máy cần đặc tả ổn định. Demo dùng `hashCode()` chỉ vì dễ tái lập **trong cùng mã Java**.
- `Map.merge` với `Stats::plus` phù hợp với `COUNT` và `SUM` bằng số nguyên có `Math.addExact`. Không áp y nguyên cho `AVG`, median, top-k, distinct hoặc correction có thứ tự.
- Map-side combine trong demo giữ tất cả khóa cục bộ trong `HashMap`; với số khóa rất lớn, phải tính memory/spill và giới hạn kích thước partial.
- Dữ liệu minh họa cùng `USD` và đơn vị cent. Không cộng `USD` với `VND` nếu không có quy tắc chuyển đổi; `currency` phải nằm trong group key khi cần.
- Phần `repeatEachNode` chỉ dùng để cho thấy mật độ lặp khóa ảnh hưởng đến lượng dữ liệu; không đo hiệu năng và không phản ánh mọi phân bố thật.
- Cấu trúc `reducers` gom mọi state ở một tiến trình mô phỏng; hệ phân tán thật có dữ liệu trên nhiều máy, nhiều concurrent attempts và lỗi mạng.
- Một hệ thống có thể dùng nén/chunk/frame khác, nên **lượng network bytes thực phải đo** và đối chiếu với traffic giả định trong bài.

## 9. Repartition join: khi nào hai phía phải shuffle?

Giả sử bảng `Orders(orderId, productId, amount)` nằm trên các worker theo ngày, còn bảng `Products(productId, category)` nằm trên các worker theo vùng lưu trữ.

Để join theo `productId`, nếu hai phía chưa cùng partitioning theo `productId`, một lựa chọn là:

```text
Orders  -- hash(productId) --> Join partition 0..P-1
Products -- hash(productId) --> Join partition 0..P-1
```

Với cách này, cả hai phía có thể phải chuyển dữ liệu. Chi phí truyền sơ bộ tỷ lệ với **kích thước dữ liệu cần join sau khi filter/project**, không nhất thiết là toàn bộ file gốc.

### 9.1. Co-partitioned join

Nếu hai đầu vào đã được phân vùng cùng khóa, cùng hàm băm, cùng số partition và state/sort requirements phù hợp, engine **có thể** join cục bộ mà không cần full shuffle mới.

Nhưng co-partitioning chỉ giúp tránh **chuyển dữ liệu**: vẫn có chi phí đọc, build hash table, sort, xử lý dữ liệu lệch và fanout. Cũng phải kiểm tra các giả định về partition metadata, schema, null/collation và phiên bản partitioner.

### 9.2. Broadcast hash join

Nếu bảng `Products` rất nhỏ và được chuẩn hóa, có thể **phát bản sao** tới mỗi worker xử lý Orders:

```mermaid
flowchart LR
    D[Products nhỏ] --> B1[Broadcast tới Worker 1]
    D --> B2[Broadcast tới Worker 2]
    D --> B3[Broadcast tới Worker 3]
    A1[Orders shard 1] --> B1
    A2[Orders shard 2] --> B2
    A3[Orders shard 3] --> B3
    B1 --> R1[Join output 1]
    B2 --> R2[Join output 2]
    B3 --> R3[Join output 3]
```

Ưu điểm: tránh di chuyển bảng Orders lớn. Chi phí: gửi **bảng nhỏ tới nhiều worker**, giữ memory bản sao và làm mới khi bảng thay đổi.

Nếu bảng tham chiếu có kích thước `D` byte và có `W` worker, ngân sách payload bản sao ở worker xấp xỉ `W × D` byte nếu mỗi worker giữ một bản đầy đủ, chưa tính overhead/cache/serialization. Network broadcast có thể được tối ưu theo cây, dùng caching hoặc locality; không mặc định mọi byte đến từ một máy theo một đường.

Broadcast chỉ phù hợp khi **bảng nhỏ thật sự** so với bộ nhớ và được version nhất quán. Một bảng “chỉ 1 GB” có thể không nhỏ nếu có hàng trăm worker, mỗi worker có ít RAM hoặc đang giữ keyed state lớn.

### 9.3. Sort-merge join và hash join

| Phương án | Điều kiện/chi phí nổi bật | Thường dùng khi |
|---|---|---|
| Repartition hash join | Có thể shuffle cả hai phía, build/probe hash table | Nhiều dữ liệu, key distribution tương đối phù hợp |
| Broadcast hash join | Chuyển bảng nhỏ, tốn RAM nhân theo worker | Một phía đủ nhỏ, phía lớn nên giữ tại chỗ |
| Sort-merge join | Shuffle/range or hash repartition, sort rồi merge | Đầu vào lớn, sort/spill có lợi hoặc đã được sắp |
| Co-partitioned join | Hạn chế shuffle mới, nhưng cần matching partition metadata | Cả hai phía cùng key/partitioning từ trước |

**Chọn join strategy sau khi hiểu cardinality.** Nếu Products có hai dòng cho cùng productId ngoài hợp đồng, mỗi order có thể nhân đôi sau join dù không có shuffle sai. Giảm network bytes không sửa lỗi dữ liệu nhiều-nhiều.

## 10. Data skew và hot key: nguyên nhân reducer chậm nhất

Hash partitioning đưa **mọi record của cùng một khóa** về cùng reducer. Nếu một danh mục chiếm 60% tổng event, reducer giữ khóa đó phải xử lý phần lớn dữ liệu. Những reducer khác có thể hoàn thành sớm, nhưng stage vẫn chờ reducer chậm nhất.

```text
Reducer 0: 70.000.000 records   <-- hot partition
Reducer 1:  8.000.000 records
Reducer 2: 12.000.000 records
Reducer 3: 10.000.000 records
```

**Tăng từ 4 lên 40 reducer không tự chia nhỏ một khóa nóng** nếu partitioner vẫn gán toàn bộ một khóa cho đúng một reducer. Nó có thể chỉ tạo thêm nhiều partition gần rỗng.

### 10.1. Nhận biết skew

Đo theo từng partition/task:

- Record count và bytes gửi/nhận.
- Thời gian chờ shuffle fetch, CPU time và wall time.
- Số khóa riêng biệt và kích thước state lớn nhất mỗi khóa.
- Disk spill bytes, GC và peak memory.
- Tỷ lệ `maxPartitionBytes / medianPartitionBytes`.
- Top khóa nóng theo sampling/sketch hoặc metric an toàn cardinality.

Không dùng mỗi giá trị **trung bình toàn cụm**: một reducer 70 triệu record có thể bị che bởi 39 reducer nhàn rỗi.

### 10.2. Salting khóa nóng cho phép SUM/COUNT

Đối với phép aggregate có thể gộp, có thể thêm một **salt/shard** cho khóa nóng ở stage cục bộ:

```text
PHONE, shard=0 -> partial 1
PHONE, shard=1 -> partial 2
PHONE, shard=2 -> partial 3
PHONE, shard=3 -> partial 4

Final reduce theo PHONE:
  SUM(partial sums), SUM(partial counts)
```

Nhờ vậy, một key nóng được phân bố qua nhiều partial worker, sau đó final reducer chỉ gộp vài partial thay vì đọc hàng chục triệu raw record. Nhưng:

- Phải có **hai cấp tổng hợp**, không bỏ bước final combine.
- Cần đảm bảo mỗi record góp vào đúng một shard ở giai đoạn đầu.
- Thêm salt làm tăng số khóa trung gian và state; giá trị salt phải có hợp đồng ổn định.
- Với `distinct`, median hay phép không merge được, phải chọn state/thuật toán khác.
- Nếu shard dựa vào ID nhưng nguồn replay có duplicate, vẫn phải dedup theo hợp đồng.

### 10.3. Salting join không giống salting aggregate

Nếu hai phía join cùng được gán salt **độc lập**, một cặp cần ghép có thể nhận salt khác và **bị mất match**. Với một khóa hot trong join một-nhiều, chiến lược có thể là chia phía lớn thành nhiều shard và **nhân bản có kiểm soát phía nhỏ** đến các shard cần thiết, rồi dedup output đúng. Nhân bản dữ liệu giúp phân tải nhưng **tăng network và RAM**; nếu join thực sự nhiều-nhiều có fanout `m × n`, không thuật toán repartition nào có thể giảm số kết quả bắt buộc nếu vẫn giữ đầy đủ semantics.

## 11. Chọn số reducer và kích thước partition

Số reducer quá ít:

- Mỗi reducer nhận nhiều byte, tăng RAM/spill và chậm straggler.
- Hot key càng nổi bật.
- Khó khai thác CPU/network của nhiều node.

Số reducer quá nhiều:

- Nhiều task rỗng hoặc rất nhỏ, scheduler/metadata overhead tăng.
- Nhiều shuffle blocks và request fetch nhỏ.
- Tăng file nhỏ, checkpoint metadata và chi phí điều phối.
- Các kết quả partial cần merge thêm nhiều lần, có thể tăng state/CPU.

### Heuristic mở đầu

Một cách chọn số reducer theo **byte mục tiêu mỗi partition**:

```text
P_candidate ≈ ceil(totalShuffleBytes / targetBytesPerPartition)
```

Ví dụ sau khi filter và project còn `40 GiB` logical shuffle, mục tiêu `256 MiB`/partition:

```text
40 GiB / 256 MiB = 160 partitions
```

**160 chỉ là ứng viên để benchmark**, không phải cấu hình tối ưu. Cần xét số slot thực, memory/reducer, phân bố khóa, mức spill, shuffle fetch overhead và năng lực sink. Nếu một khóa đã chiếm 20 GiB, `160` partition hash vẫn có thể tồn tại một reducer giữ gần 20 GiB vì key đó.

### Chọn theo độ lệch chứ không chỉ số lượng

Nên quan sát **p50/p95/p99/max partition bytes**. Một tập dữ liệu 40 GiB phân bố đều khác hoàn toàn 40 GiB trong đó một key chiếm 60%. Có thể dùng adaptive partition coalescing, skew splitting hoặc salting **nếu framework và ngữ nghĩa phép tính hỗ trợ**.

## 12. Compression, batching, serialization và spill

### 12.1. Compression là đổi CPU lấy network/disk

Nén các khối shuffle có thể giảm byte truyền mạng nhưng tiêu tốn CPU nén/giải nén và đôi khi RAM buffer. Khi network là bottleneck, lợi ích có thể lớn; khi CPU đã bão hòa, thêm nén có thể làm stage chậm hơn.

Đo:

```text
compressionRatio = uncompressedBytes / compressedBytes
CPU cost per compressed MB
Network transfer time saved
Decompression throughput
```

Không kết luận dựa vào tỉ lệ nén của một mẫu nhỏ nếu dữ liệu thật có payload đã nén, chuỗi ngắn, phân bố entropy khác nhau hoặc batch thay đổi.

### 12.2. Nhiều message nhỏ

Truyền 10 triệu record qua 10 triệu request riêng lẻ thường tốn framing/connection/latency hơn truyền qua block được batch hợp lý. Nhưng block quá lớn lại cần buffer RAM, tăng latency đến bản ghi cuối và làm retry tốn kém.

Vì vậy, cần chọn:

- Kích thước block/batch theo **byte và số record**.
- Giới hạn **max wait** để lưu lượng thấp không đợi đủ block.
- Giới hạn số block/request **in flight**.
- Hạn mức byte outstanding giữa mapper, shuffle service và reducer.

### 12.3. Spill khi không đủ RAM

Một reducer cần sort/hợp nhất dữ liệu nhiều hơn ngân sách RAM có thể ghi các run/bucket ra đĩa rồi merge lại. Spill giúp tránh OOM nhưng tạo I/O bổ sung, file tạm và chi phí khôi phục.

**Không cấm spill bằng cách tăng heap vô hạn.** Đo spill bytes, số lần spill, read/write bandwidth và thời gian sort; đặt giới hạn heap/state để bảo vệ workload khác. Với object storage hoặc remote shuffle, spill cũng có thể tạo thêm traffic mạng.

## 13. Batch, streaming và xử lý phân tán khác nhau

### 13.1. Batch hữu hạn

Với batch, input có thể được chia thành file/partition bất biến. Một flow điển hình:

```text
Read -> filter/project -> local combine
     -> shuffle theo groupKey
     -> final reduce
     -> commit các partition output
```

Điểm cần thiết kế:

- Có thể đọc file một lượt, tạo partial theo partition rồi shuffle.
- Nếu thất bại, retry một task có thể phát lại shuffle block; reducer/output phải giữ đúng semantics.
- Kết quả final chỉ công bố từ tập partition/unit đã commit nhất quán.
- Sort/shuffle có thể spill ra disk, cần kiểm soát file tạm và nguồn để replay.
- Phải xác minh các bản ghi không bị drop khi filter và không bị tính trùng khi retry.

### 13.2. Streaming có trạng thái

Với streaming, việc repartition theo key đưa các event cùng khóa đến keyed state owner. Các stream cần join thường phải **keyBy cùng khóa**, nhưng:

- Các source partition có thể giao event không đúng thứ tự event time.
- Watermark và allowed lateness quyết định khi dọn state cửa sổ/join.
- Hot key có thể làm một task quá tải và giữ watermark của toàn stage.
- Backpressure tại shuffle receiver có thể khiến upstream chậm lại và backlog tăng trong broker.
- Checkpoint cần lưu keyed state cùng source positions/timer; khi rescale cần di chuyển state.

**Shuffle không tự sửa dữ liệu đến muộn hoặc replay.** Một event nhận sau watermark final cần theo late-data policy; một event trùng ID cần dedup/idempotency. Số byte truyền mạng ít hơn không chứng minh trạng thái xử lý đúng.

### 13.3. Distributed execution và remote shuffle

Trong cụm nhiều máy, cần xét:

- Tốc độ network tổng và băng thông giữa rack/zone.
- Số connection và request fetch của các reducer.
- Shuffle service dùng local disk, shared storage hay remote object store.
- Vị trí dữ liệu và topology: cross-node/cross-rack/cross-zone transfer có chi phí khác nhau.
- Network retry sau task failure; task speculative có thể tạo duplicate work.
- Chính sách autoscaling: thêm worker có thể kéo thêm broadcast copies và state transfer.

**Đừng đặt toàn bộ shuffle traffic vào một công thức “N × record bytes” rồi tuyên bố đó là network bill.** Phải kiểm tra số byte thực trên transport/cloud, replication, compression, storage tier và retry theo triển khai.

## 14. Backpressure và ngân sách tài nguyên cho shuffle

Giả sử mỗi mapper có thể tạo `10.000 record/s` nhưng tổng receiver chỉ xử lý `6.000 record/s`. Queue giữa chúng sẽ tăng nếu nguồn tiếp tục phát hết tốc lực.

```text
backlogGrowth ≈ inputRate - outputRate
              = 4.000 record/s
```

Nếu buffer còn `20.000 record`, thời gian đầy lý tưởng khoảng `5 giây` nếu không giảm nguồn. Tăng buffer lên 200.000 chỉ đẩy mốc đầy ra khoảng 50 giây; nó không tạo thêm công suất reducer.

Một hệ shuffle an toàn cần:

1. Giới hạn **số block/record outstanding** và **byte outstanding** ở mapper.
2. Giới hạn số fetch/request đang chạy ở reducer.
3. Backpressure khi reducer không đủ năng lực, không queue vô hạn trong JVM.
4. Spill hoặc durable queue khi cần hấp thụ burst dài; có quota và kế hoạch dọn.
5. Theo dõi queue wait, network lag, spill, GC và watermark lag (nếu streaming).
6. Chống retry storm khi mạng hoặc shuffle service lỗi, có backoff và giới hạn attempt.

Trong pipeline có nhiều stage, cần bảo đảm **backpressure lan qua toàn tuyến**. Giới hạn một queue không đủ nếu một stage trước còn giữ hàng trăm nghìn task `Future` hoặc bản sao payload chưa được tính vào ngân sách.

### Chi phí kết quả cũng có thể là nút nghẽn

Shuffle nhanh nhưng reducer tạo 100 triệu dòng output để ghi database chỉ cho 10.000 dòng/s thì toàn pipeline vẫn chậm. Phải đo **tốc độ commit thực** của sink và dùng cơ chế idempotent/transaction. Đừng ack nguồn trước khi dữ liệu đã được lưu bền vững theo bảo đảm đã chọn.

## 15. Đúng kết quả trước và sau tối ưu

Một tối ưu tốt phải bảo toàn **ngữ nghĩa**, không chỉ giảm traffic.

### 15.1. Bất biến cho SUM/COUNT

Nếu mọi event hợp lệ được tính đúng một lần:

```text
finalSum(group)
  = SUM(amountCents của các event có groupKey đó)

finalCount(group)
  = COUNT(event hợp lệ có groupKey đó)

SUM theo group của finalCount = số event hợp lệ
SUM theo group của finalSum = tổng tiền hợp lệ
```

So:

```text
Sequential exact baseline
       ==
Raw shuffle
       ==
Local combine + shuffle + final combine
```

Khi có nhiều currency, **đối chiếu theo currency**, không cộng một tổng vô nghĩa giữa USD và VND. Với `double` hoặc phép làm tròn, phải xác định tiêu chí tương đương phù hợp trước khi kiểm thử.

### 15.2. Một số phép toán không giữ bất biến đơn giản

| Trường hợp | Vì sao khó |
|---|---|
| `COUNT(DISTINCT)` | Một ID xuất hiện nhiều mapper; cộng count cục bộ sẽ đếm trùng |
| Sửa/xóa record | Phải rút đóng góp cũ hoặc rebuild đúng nhóm |
| Join một-nhiều | Fanout có thể hợp lệ hoặc là lỗi cardinality |
| `FIRST/LAST` | Cần thứ tự nghiệp vụ và tie-break, không theo thứ tự nhận qua mạng |
| Sliding window | Một event có thể góp vào nhiều cửa sổ theo hợp đồng |
| Session window | Event đến muộn có thể merge các session đã phát |
| CEP | Cần state mẫu và đúng thứ tự event time, không chỉ cùng khóa |
| Approximate sketch | Phải dùng phép merge tương thích và chấp nhận sai số |

### 15.3. Dedup phải đúng phạm vi

Giả sử event E-7 xuất hiện ở hai node do retry. Nếu mỗi mapper dedup trong node của mình, cả hai node vẫn có thể gửi E-7 tới reducer. Phải **dedup theo ID trong phạm vi toàn job** hoặc dựa vào nguồn/sink có bảo đảm idempotency thích hợp, rồi mới khẳng định mỗi event góp một lần.

Ngược lại, nếu hai event khác nhau chỉ có cùng `orderId` nhưng là hai lần thay đổi hợp lệ, không được xóa một sự kiện chỉ vì key join/aggregate trùng. Cần phân biệt khóa nhóm, khóa nghiệp vụ, ID event và source revision.

## 16. Retry, checkpoint và rescaling: shuffle dưới sự cố

### 16.1. Mapper chết sau khi đã gửi một phần

Một mapper có thể gửi các block shuffle, sau đó crash trước khi coordinator ghi nhận hoàn thành. Khi retry, block có thể được phát lại. Tùy engine, shuffle framework dùng attempt ID và commit protocol để chỉ nhận block hợp lệ; ứng dụng tự triển khai phải có cơ chế tương đương.

**Không giả định mạng chỉ gửi mỗi thông điệp một lần.** Nếu reducer cộng partial trước khi nhận biết duplicate, một event có thể bị tính nhiều lần.

### 16.2. Reducer chết sau khi ghi sink

Reducer có thể đã ghi tổng theo nhóm nhưng mất kết nối trước khi commit checkpoint/marker. Khi retry, nếu sink áp `total = total + partial` không có idempotency, tổng sẽ tăng trùng.

Giải pháp tùy hệ đích:

- Upsert **theo khóa kết quả + version/attempt** có điều kiện.
- Commit output/marker cùng transaction.
- Staging theo attempt, xác minh rồi publish nguyên tử.
- Keyed idempotency và snapshot nguồn nhất quán.

Một checkpoint state tự thân không tạo transaction giữa source và database đích.

### 16.3. Rescaling keyed state

Khi đổi số worker, owner của một key có thể đổi, đòi hỏi **di chuyển state**:

```text
checkpoint keyed state + source positions
    -> redistribute state theo mapping mới
    -> restore tại worker mới
    -> tiếp tục nhận sự kiện đúng key/offset
```

Không được chỉ cập nhật `hash(key) mod newWorkerCount` rồi bắt đầu state rỗng; điều này có thể làm mất dedup history, join pending events hoặc window accumulator. Chi phí state transfer cũng là một dạng lưu lượng có thể rất lớn dù luồng sự kiện đang nhẹ.

### 16.4. Watermark và backpressure

Một reducer hot key chậm có thể giữ event-time watermark và làm state window/join tồn tại lâu. Nếu giải pháp “giảm RAM” bằng cách đẩy watermark nhanh hơn thực tế, event hợp lệ từ partition chậm có thể bị coi là quá muộn. Cần sửa bottleneck, chia tải có chứng minh tính đúng hoặc điều tiết nguồn, **không phá hợp đồng thời gian**.

## 17. Kế hoạch benchmark và quan sát vận hành

### 17.1. Chạy thử có đối chứng

Có thể thử các chiến lược trên cùng snapshot nguồn:

1. **Baseline:** repartition raw record theo khóa.
2. **Early filter/project:** loại dữ liệu không cần, giảm width trước shuffle.
3. **Local combine:** tính partial `SUM/COUNT` trên mapper.
4. **Điều chỉnh reducer count:** thay số partition có kiểm soát.
5. **Xử lý skew:** salting/two-stage reduce ở khóa nóng.
6. **Thay join strategy:** broadcast bảng nhỏ hoặc co-partition nếu đủ điều kiện.

Với mỗi bước, giữ **cùng input hợp lệ, cùng logic version** và so kết quả cuối theo khóa. Nếu source/live thay đổi giữa các lần benchmark, kết quả/chi phí không còn so sánh công bằng.

### 17.2. Metric cần đo

| Metric | Ý nghĩa |
|---|---|
| `shuffle_records_written/read` | Số bản ghi được định tuyến/fetch |
| `shuffle_logical_bytes` | Dữ liệu qua ranh giới shuffle |
| `shuffle_remote_bytes` | Byte qua các máy/zone thực sự |
| `shuffle_compressed_bytes` | Mức hiệu quả của nén |
| `shuffle_fetch_wait_p95/p99` | Reducer chờ block bao lâu |
| `shuffle_spill_bytes` | Áp lực bộ nhớ/sort |
| `shuffle_blocks` / `fetch_requests` | Overhead do nhiều mẩu nhỏ |
| `partition_bytes_max/median` | Mức skew giữa reducer |
| `hot_key_frequency` | Có khóa thống trị dữ liệu không |
| `mapper_combine_ratio` | Raw records / partial records phát ra |
| `task_wall_time_p95/p99` | Straggler ảnh hưởng stage |
| `cpu_usage` / `gc_pause` | Chi phí serialization/merge/combiner |
| `network_utilization` | Có đạt giới hạn đường truyền không |
| `state_bytes` / `checkpoint_duration` | Chi phí streaming/state |
| `backpressure_time` / `queue_depth` | Tải vượt công suất downstream |
| `retry_count` / `failed_shuffle_blocks` | Sự cố gây công việc lặp |
| `sink_commit_latency` | Tài nguyên đích có thực sự xử lý nhanh |
| `reconciliation_diff` | Sai lệch kết quả sau tối ưu |

Không dùng mỗi `customerId` hoặc `orderId` làm nhãn metric vì cardinality quá cao. Lấy mẫu top hot keys có kiểm soát và dùng audit log để điều tra record cụ thể.

### 17.3. Đọc chỉ số theo toàn cụm và theo partition

Một stage có thể truyền tổng 10 GB khá nhanh nhưng một reducer bị kẹt 30 phút. Khi chẩn đoán, cần:

- Tổng network bytes để biết chi phí truyền toàn cụm.
- Max/median bytes của reducer để biết skew.
- Thời gian fetch, sort, spill, merge và sink theo task.
- Số worker đang rảnh khi stage chờ một straggler.
- Tỷ lệ local/remote bytes để biết data locality.

Đừng kết luận “network là bottleneck” chỉ vì shuffle bytes lớn; có thể CPU deserialization hoặc disk spill mới là nút nghẽn thật.

## 18. Những sai lầm thường gặp

1. **Coi shuffle là phép sao chép toàn bộ dữ liệu tới mọi reducer.** Hash repartition thường chọn một đích cho mỗi record; broadcast mới có kiểu nhân bản rộng.
2. **Đồng nhất logical shuffle bytes với network bytes.** Một phần có thể cục bộ, thêm framing/retry và compression làm số đo thực khác.
3. **Shuffle trước khi filter/project.** Chuyển cả payload lớn không cần dùng.
4. **Dùng `groupByKey` giữ mọi raw value trong khi chỉ cần `SUM/COUNT`.** Có thể bỏ lỡ cơ hội local combine.
5. **Bật combiner cho mọi phép toán.** AVG, distinct, median, top-k và sửa/xóa dữ liệu cần state/merge đúng riêng.
6. **Tin rằng local combine luôn giảm bytes.** Với khóa gần như duy nhất, partial metadata có thể làm traffic tăng.
7. **Không chuẩn hóa khóa trước hash.** Những alias cùng nghĩa bị đưa vào nhóm/reducer khác nhau.
8. **Tăng reducer count để sửa một hot key.** Key đó vẫn chỉ có một owner khi hash theo key nguyên bản.
9. **Salting hai phía join độc lập.** Có thể làm mất các cặp ghép hợp lệ.
10. **Broadcast bảng tham chiếu “nhỏ” mà không nhân với số worker.** Memory copies và chi phí cập nhật có thể rất lớn.
11. **Chỉ xem throughput trung bình, không xem task chậm nhất.** Một straggler quyết định thời gian stage.
12. **Không giới hạn in-flight bytes và shuffle fetch queue.** RAM, disk spill và GC tăng không kiểm soát.
13. **Coi network retry như không thể lặp thông điệp.** Partial output có thể bị cộng nhiều lần.
14. **Đổi partition count mà không migrate keyed state.** Dedup/join/window có thể mất trạng thái.
15. **Đo tổng tiền bằng double và kỳ vọng mọi thứ tự reduce cho cùng bit.** Floating-point rounding phụ thuộc thứ tự.
16. **Cộng các currency khác nhau hoặc các partial count distinct.** Kết quả sai nghiệp vụ dù shuffle đúng kỹ thuật.
17. **Dựa vào `parallelStream()` trong một JVM để kết luận chi phí mạng của cụm.** Không có transport phân tán trong API đó.
18. **Giảm bytes bằng cách drop event khi receiver đầy.** Biến lỗi điều tiết tải thành mất dữ liệu.
19. **Đổi join partitioning nhưng quên source/sink versions.** Replay và rescale có thể cho kết quả không tái lập.
20. **Tối ưu tốc độ mà không đối soát.** Kết quả sai vì duplicate, join fanout hoặc late event dù network đã giảm.

## 19. Bài tập vận dụng

**Bài 1 — Phân loại phép toán.** Trong pipeline parse → normalize → filter → groupBy → join → sort, bước nào thường là narrow dependency và bước nào thường cần wide dependency/shuffle? Nêu trường hợp có thể tránh shuffle nhờ partitioning có sẵn.

**Bài 2 — Tính traffic raw.** Một job có 50 triệu record, mỗi record 120 byte sau projection. Tính logical shuffle bytes gần đúng nếu gửi raw; phân biệt nó với cross-node bytes thực.

**Bài 3 — Map-side combine.** Có 80 mapper, mỗi mapper thấy 500 khóa; partial SUM/COUNT truyền 40 byte, raw record 100 byte, tổng 100 triệu record. Ước lượng traffic hai phương án và nêu giả định.

**Bài 4 — Combine không có lợi.** Mỗi mapper có 100.000 record và 99.000 khóa khác nhau. Nếu partial thêm 8 byte count nhưng raw record chỉ cần amount, tại sao combine có thể tốn mạng hơn? Nên đo thêm chi phí nào?

**Bài 5 — Java.** Trong `ShuffleAndCombineDemo`, in `remoteBytes` cho hai phương án. Kiểm tra bất biến kết quả khi lặp lại tập dữ liệu và thay số reducer/khóa nhóm theo cách có kiểm soát.

**Bài 6 — Hash partition.** Vì sao `hash("Phone")` và `hash("PHONE")` có thể tới reducer khác nhau? Thiết kế quy tắc normalize/canonical key áp dụng ở mọi node.

**Bài 7 — Reducer count.** Có 40 GiB logical shuffle và muốn thử 256 MiB/partition. Tính số partition ban đầu. Nếu một khóa chiếm 20 GiB, tại sao tăng gấp đôi số reducer có thể vẫn không giảm straggler?

**Bài 8 — Hot key.** PHONE chiếm 60% event, phép toán là `SUM/COUNT`. Thiết kế two-stage aggregation với salt và kiểm tra tổng partial cuối; những trường hợp nào không thể gộp đơn giản như vậy?

**Bài 9 — Join.** Orders 1 TiB, Products 20 MiB và có 200 worker. So sánh repartition cả hai bảng với broadcast Products, ước lượng RAM bản sao chỉ theo payload (chưa tính overhead), nêu giới hạn của mỗi hướng.

**Bài 10 — Join nhiều-nhiều.** Một khóa có 50.000 dòng phía trái và 30.000 dòng phía phải, tất cả đều khớp. Tính số cặp output theo inner join đầy đủ và giải thích vì sao chỉ tăng network bandwidth không xóa được chi phí kết quả.

**Bài 11 — Average.** Mapper A có `(sum=100,count=2)`, mapper B có `(sum=900,count=9)`. Tính AVG đúng và giải thích vì sao không lấy trung bình của hai AVG cục bộ.

**Bài 12 — Distinct.** Một khách xuất hiện ở hai mapper. Vì sao cộng `COUNT(DISTINCT customerId)` cục bộ sẽ đếm sai? Đề xuất phép union exact hoặc sketch có phép merge được chấp nhận.

**Bài 13 — Shuffle và backpressure.** Mapper tạo 10.000 record/s, reducer xử lý 6.000 record/s, buffer còn 20.000 slot. Tính thời gian lấp đầy lý tưởng nếu không giảm nguồn; thiết kế tín hiệu backpressure và spill.

**Bài 14 — Checkpoint.** Một keyed stream đổi từ 8 lên 16 worker. Cần snapshot, migrate và restore những thành phần state/offset/timer nào để các phép join/dedup/window tiếp tục đúng?

**Bài 15 — Retry.** Reducer đã ghi kết quả nhưng client timeout trước khi nhận ACK. Mapper/task gửi lại partial. Phân biệt idempotent upsert với phép cộng delta không có khóa; thiết kế cách tránh đếm trùng.

**Bài 16 — Compression.** Shuffle không nén 100 GiB; nén còn 25 GiB nhưng CPU nén/giải nén tăng. Hãy đề xuất phép đo để kết luận có nên bật nén khi CPU ở mức 95%.

**Bài 17 — Kết quả theo tiền.** Hai nút gửi sự kiện USD và VND cùng category. Nếu reducer groupBy chỉ theo category thì điều gì sai? Thiết kế `GroupKey(currency, category)` và đối soát với nguồn.

**Bài 18 — Phân tán/CEP.** Luồng login theo user được repartition sang nhiều worker. Vì sao chia một user nóng theo salt tùy ý có thể làm sai mẫu FAILED → SUCCESS? Nêu cách giữ thứ tự và state.

**Bài 19 — Benchmark.** Chuẩn bị ma trận so raw shuffle, early filter/project, combine, broadcast và salting trên cùng snapshot; chọn metric performance và bất biến nghiệp vụ cần so sánh.

**Bài 20 — Kiểm thử sự cố.** Cố ý làm chết một mapper trước khi shuffle hoàn tất và một reducer sau khi ghi sink. Nêu cách xác nhận cuối cùng không mất/nhân đôi record dù block được truyền lại.

### Gợi ý bài 3 và bài 7

Với bài 3, theo mô hình lý thuyết:

```text
Raw: 100.000.000 × 100 B = 10.000.000.000 B
Combine: 80 × 500 × 40 B = 1.600.000 B
```

Lợi ích phụ thuộc vào 500 khóa/mapper và phép tổng hợp `SUM/COUNT` gộp được, chưa gồm overhead, compression hoặc tỷ lệ cross-node transfer.

Với bài 7:

```text
40 GiB = 40 × 1024 MiB
P ≈ ceil(40 × 1024 / 256) = 160
```

Nếu một khóa chiếm 20 GiB, hash partition theo khóa vẫn đưa cả 20 GiB vào một reducer; cần phân tích skew và thay đổi cách tổng hợp/join, không chỉ tăng `P`.

## 20. Ghi nhớ

**Shuffle là cái giá của việc đưa dữ liệu có liên quan về cùng nơi để tính toán đúng**, nhưng mức giá ấy thay đổi rất nhiều theo partitioning, số khóa, phép toán và topology. Đừng chỉ nhìn số node hoặc số record: hãy đo logical shuffle bytes, cross-node bytes, số block, serialization, network, spill, skew, straggler và chi phí sink.

Trong **DATA_PROCESSING**, hãy **filter và project sớm**, dùng **map-side combine** cho những phép tính có state merge đúng, cân nhắc broadcast bảng nhỏ và co-partitioned join khi đủ điều kiện, đồng thời xử lý hot key bằng các kỹ thuật giữ nguyên ngữ nghĩa. Khi tối ưu ở batch hoặc streaming, cần kiểm soát in-flight bytes, backpressure, retry, checkpoint và migration keyed state. **Mọi tối ưu mạng phải được đối soát với kết quả chính xác theo khóa, currency, thời gian và phiên bản dữ liệu**, bởi shuffle nhanh hơn nhưng đếm trùng hoặc bỏ sót sự kiện không phải là một pipeline tốt hơn.

# Gom nhóm theo khóa và chia dữ liệu thành phân vùng

## 1. Vai trò của khóa trong đồ thị Dataflow

Trong **Dataflow Programming**, mỗi tác vụ tiêu thụ dữ liệu từ những cạnh đầu vào và phát kết quả sang các nút khác theo quan hệ phụ thuộc. Các phép biến đổi như `map` và `filter` thường có thể xử lý từng phần tử độc lập. Tuy nhiên, nhiều bài toán yêu cầu **gom các phần tử có quan hệ với nhau**: tính tổng doanh thu theo khách hàng, đếm lỗi theo dịch vụ, theo dõi trạng thái từng thiết bị hoặc kết hợp hai nguồn sự kiện theo mã đơn hàng.

Khi đó, **khóa (key)** giúp định danh nhóm dữ liệu cần được xử lý cùng nhau. **Phân vùng (partition)** quyết định phần dữ liệu sẽ được chuyển tới đơn vị xử lý hoặc vùng lưu trạng thái nào. Hai thao tác liên quan chặt chẽ nhưng mang ý nghĩa khác nhau:

- **Gom nhóm theo khóa (grouping by key):** xác định những bản ghi nào thuộc cùng một nhóm logic để tính toán chung.
- **Chia dữ liệu thành phân vùng (partitioning):** phân phối các bản ghi thành các phần để lưu trữ, vận chuyển hoặc xử lý song song.

Ví dụ, một luồng sự kiện bán hàng có dạng:

```text
{orderId: "O-1", customerId: "A", amount: 120}
{orderId: "O-2", customerId: "B", amount: 200}
{orderId: "O-3", customerId: "A", amount:  80}
{orderId: "O-4", customerId: "C", amount: 300}
```

Nếu mục tiêu là tổng tiền theo khách hàng, khóa phù hợp là `customerId`. Sau khi gom nhóm, ta được `A → 200`, `B → 200`, `C → 300`. Nếu đưa mọi bản ghi có `customerId = A` đến cùng một partition, một worker có thể giữ trạng thái tổng của A mà không phải đồng bộ với nhiều worker khác trong quá trình cập nhật.

```mermaid
flowchart LR
    I["Luồng OrderEvent"] --> K["Trích xuất khóa customerId"]
    K --> P{"Phân vùng theo khóa"}
    P -->|"partition 0"| W0["Worker 0: state theo key"]
    P -->|"partition 1"| W1["Worker 1: state theo key"]
    P -->|"partition 2"| W2["Worker 2: state theo key"]
    W0 --> O["Các bản tổng hợp"]
    W1 --> O
    W2 --> O
```

Điều kiện quan trọng là **cùng một khóa được định tuyến nhất quán đến một chủ sở hữu trạng thái tại cùng thời điểm**. Điều đó giúp nhiều khóa có thể được xử lý song song, đồng thời bảo vệ những phép cập nhật phải giữ thứ tự cho từng khóa.

## 2. Phân biệt `groupBy`, `keyBy` và `partitionBy`

Tên toán tử khác nhau giữa các thư viện, nhưng có thể phân biệt bằng **hợp đồng dữ liệu** và **kết quả**.

| Khái niệm | Mục đích | Kết quả điển hình | Cần lưu ý |
| --- | --- | --- | --- |
| **`groupBy(key)` trên tập hữu hạn** | Tập hợp các phần tử cùng khóa thành nhóm. | `Map<Key, List<Value>>` hoặc các nhóm logic. | Có thể cần giữ toàn bộ dữ liệu trong bộ nhớ nếu materialize hết. |
| **`keyBy(key)` trên stream** | Đánh dấu và định tuyến các sự kiện theo khóa để áp dụng xử lý có trạng thái. | Một keyed stream, chưa nhất thiết là bảng tổng hợp. | Các event liên tục tới, không có thời điểm tự nhiên để kết thúc nhóm. |
| **`partitionBy(key)` / repartition** | Xác định đích xử lý hoặc nơi lưu dữ liệu. | `P` phân vùng vật lý hoặc logic. | Số partition không nhất thiết bằng số khóa hay số worker. |
| **`groupByKey` trong batch/shuffle** | Đưa dữ liệu cùng khóa đến nơi có thể tổng hợp/join. | `Key → các Value cùng khóa`. | Có thể phát sinh shuffle qua mạng và giữ nhiều giá trị. |
| **`reduceByKey` / keyed aggregate** | Gộp giá trị cùng khóa bằng phép tích lũy. | `Key → Aggregate`. | Cần kiểm tra tính kết hợp/giao hoán khi muốn tổng hợp phân tán. |

Một chuỗi triển khai hợp lý có thể là:

```text
events
  -> map(event -> (customerId, amount))
  -> partitionBy(customerId)
  -> aggregatePerKey(sum)
  -> output(customerId, total)
```

**Gom nhóm** nói về **ý nghĩa** của các phần tử có cùng khóa. **Phân vùng** nói về **nơi** các phần tử được xử lý. Một partition thường chứa **nhiều khóa**. Ngược lại, một khóa trong giai đoạn keyed state thông thường chỉ có **một partition sở hữu** tại một thời điểm.

### 2.1. Không nên hiểu `groupBy` của batch giống nhóm vô hạn trong streaming

Với một `List<OrderEvent>` hữu hạn, `groupingBy(customerId)` có thể chờ đến khi duyệt hết danh sách rồi trả các nhóm. Với luồng cảm biến không bao giờ kết thúc, “thu thập toàn bộ phần tử của một khóa” có thể dùng bộ nhớ vô hạn. Một keyed stream thường duy trì **state tăng dần** và phát kết quả theo sự kiện, theo chu kỳ hoặc theo **cửa sổ thời gian**.

Ví dụ, yêu cầu “đếm sự kiện của thiết bị X mỗi phút” đòi định nghĩa rõ cửa sổ nào, thời gian sự kiện hay thời gian xử lý, và khi nào xem cửa sổ đã hoàn tất. Khóa `deviceId` tự nó không giải quyết được các câu hỏi này.

### 2.2. Phân vùng không đồng nghĩa mức song song thực tế

Nếu có `P = 16` partitions và chỉ `W = 4` worker, thông thường mỗi worker xử lý nhiều partition. Nếu có `W = 32` worker nhưng chỉ 4 partition có dữ liệu độc lập, số worker thực sự có việc có thể thấp hơn 32. Hơn nữa, một **khóa nóng** phải được cập nhật có thứ tự thường giới hạn mức song song của chính khóa đó, dù cụm còn nhiều CPU trống.

## 3. Cách chọn khóa để giữ đúng ngữ nghĩa

**Khóa tốt** phải phản ánh đúng các bản ghi cần có quan hệ phụ thuộc. Trước khi viết một hàm `keySelector`, hãy trả lời “hai phần tử nào cần dùng chung một bản trạng thái, một phép join hoặc một thứ tự xử lý?”.

| Bài toán | Khóa gợi ý | Vì sao |
| --- | --- | --- |
| Tổng doanh thu theo khách hàng | `customerId` | Mọi đơn hàng của một khách hàng đóng góp vào cùng tổng. |
| Theo dõi số dư tài khoản | `accountId` | Các thay đổi một tài khoản phải phối hợp theo cùng state. |
| Cửa sổ metric theo thiết bị | `deviceId`, thêm cửa sổ trong state | Mỗi thiết bị có chuỗi dữ liệu và cửa sổ độc lập. |
| Tính số lỗi theo dịch vụ và khu vực | `(serviceId, region)` | Cần phân biệt cùng dịch vụ ở các khu vực khác nhau. |
| Join đơn hàng với thanh toán | `orderId` | Hai dòng sự kiện chỉ nên ghép khi cùng đơn. |
| Phát hiện trùng sự kiện | `eventId` hoặc khóa định danh chuẩn hóa | Cần xác định thế nào là “cùng sự kiện”. |

### 3.1. Khóa phải có ý nghĩa ổn định

- **Định danh:** một khóa rỗng/null có được phép không? Nếu có, nó là một nhóm riêng hay phải chuyển sang luồng lỗi?
- **Chuẩn hóa:** `"ACME"` và `"acme"` có là cùng khách hàng? Quy tắc chữ hoa, dấu cách, Unicode phải được thống nhất giữa các nguồn.
- **Phiên bản:** nếu quy tắc tạo khóa thay đổi, các bản ghi cũ và mới có còn được định tuyến về cùng state không?
- **Cardinality:** số khóa phân biệt nhiều hay ít? Một khóa duy nhất chứa 80% lưu lượng có thể làm tắc một partition.
- **Bảo mật và phạm vi:** khóa `customerId` có thể trùng giữa tenant; khi đó khóa ghép `(tenantId, customerId)` thường phù hợp hơn.

Một sai lầm thường gặp là chia dữ liệu theo `orderId` nhưng sau đó muốn cập nhật **state theo `customerId`** mà không repartition: các đơn của cùng một khách hàng khi đó có thể chạy trên nhiều worker và ghi vào nhiều bản tổng cục bộ không được hợp nhất.

### 3.2. Phân biệt khóa nhóm và khóa duy nhất của sự kiện

`customerId` cho biết **nơi cập nhật tổng doanh thu**; `eventId` cho biết **đây có phải bản ghi bị gửi lại hay không**. Hai khóa phục vụ hai mục tiêu khác nhau. Một record được broker gửi lặp lại vẫn có cùng customerId, nên gom theo customerId **không tự khử trùng lặp**.

## 4. Những chiến lược phân vùng thường gặp

### 4.1. Hash partitioning

Chọn một số lượng partition `P > 0` và ánh xạ khóa `k`:

\[
\operatorname{partition}(k)=\operatorname{floorMod}(\operatorname{hash}(k), P).
\]

Với cùng hàm hash, quy tắc chuẩn hóa, phiên bản và `P`, các sự kiện cùng khóa được đưa tới cùng partition.

```java
static int partitionFor(String key, int partitionCount) {
    if (key == null || partitionCount <= 0) {
        throw new IllegalArgumentException("Invalid key or partition count");
    }
    return Math.floorMod(key.hashCode(), partitionCount);
}
```

`Math.floorMod` tránh vấn đề hash âm dẫn tới chỉ số âm. Đây là ví dụ **trong một chương trình Java**, không phải hợp đồng định tuyến chung cho mọi hệ thống: Java, broker, database và các ngôn ngữ khác có thể dùng thuật toán hash hoặc serialization khác nhau. Nếu phải routing cùng khóa giữa nhiều thành phần, **định nghĩa và kiểm thử chung thuật toán partitioning**.

### 4.2. Range partitioning

Phân chia theo khoảng giá trị, ví dụ:

```text
partition 0: eventTime < 10:00
partition 1: 10:00 <= eventTime < 11:00
partition 2: eventTime >= 11:00
```

Range partitioning hữu ích khi cần truy vấn khoảng liên tiếp hoặc lưu dữ liệu theo thời gian, nhưng có nguy cơ **hot partition** nếu phần lớn dữ liệu mới chỉ rơi vào khoảng cuối. Phân vùng theo ngày mà không phân vùng tiếp theo thiết bị có thể làm dữ liệu của ngày hiện tại dồn vào một điểm.

### 4.3. Round-robin và random

Các chiến lược này phân phối đều tải ở mức tổng thể khi mỗi record độc lập, nhưng **không giữ cùng key về cùng partition**. Chúng hợp với các phép `map`, `filter` stateless hoặc giai đoạn cần rebalance trước khi tạo keyed state. Nếu muốn aggregate theo khóa phía sau, phải bổ sung một lần repartition.

### 4.4. Custom partitioner, consistent hashing và virtual shards

Khi cần mở rộng cụm, có thể dùng tập **shard logic** có số lượng ổn định hơn số worker vật lý, sau đó gán shard lên worker. Cách này giúp tách **định danh nơi lưu state** khỏi **vị trí worker hiện tại**.

Consistent hashing thường làm giảm số khóa phải chuyển khi thêm/bớt node so với cách `hash(key) % số node` trực tiếp, nhưng **không bảo đảm hoàn toàn không di chuyển state**. Cần kiểm tra khả năng cân bằng tải, tính tương thích giữa phiên bản và chính sách gán shard cụ thể.

## 5. Gom nhóm và tổng hợp: đừng giữ cả nhóm nếu chỉ cần một số liệu

Giả sử cần tính tổng số tiền từ một triệu đơn hàng. Tạo `Map<String, List<Order>>` và lưu đủ mọi đơn theo khách hàng có thể chiếm rất nhiều bộ nhớ, trong khi kết quả chỉ cần `count` và `sum`.

Thay vào đó, **keyed aggregation** giữ cho mỗi khóa một giá trị tích lũy nhỏ:

```text
state[customerId] = {count, totalCents}

on OrderEvent e:
  s = state.getOrDefault(e.customerId, {0, 0})
  state[e.customerId] = {
    count: s.count + 1,
    totalCents: s.totalCents + e.amountCents
  }
```

Với tổng và đếm, có thể tính **partial aggregates** tại nguồn rồi ghép các kết quả:

\[
(\text{count}_1,\text{sum}_1)\ \oplus\
(\text{count}_2,\text{sum}_2)
=
(\text{count}_1+\text{count}_2,\text{sum}_1+\text{sum}_2).
\]

Phép `\oplus` này kết hợp được (*associative*), thuận tiện cho xử lý song song và phân tán. Khi biểu diễn bằng số nguyên chính xác không tràn, kết quả cũng không phụ thuộc thứ tự nhóm; với số thực dấu phẩy động, **thứ tự cộng có thể dẫn tới sai khác làm tròn**. Các phép như tính trung bình cần lưu **(sum, count)** rồi chia sau khi ghép; không nên lấy trung bình đơn giản của các trung bình từng partition nếu số phần tử khác nhau.

Các phép tổng hợp khác có thể đòi hỏi cấu trúc state riêng: min/max, distinct-count, top-K, phân vị hoặc danh sách giá trị. Không phải tất cả đều có phép gộp bảo toàn chính xác với lượng state nhỏ.

## 6. Khi nào phải shuffle dữ liệu?

Trong một đồ thị chạy phân tán, **shuffle** là quá trình chuyển dữ liệu qua các worker/partition để đưa những record cần xử lý chung tới đúng nơi. Ví dụ:

```mermaid
flowchart LR
    subgraph input["Phân vùng đầu vào theo file"]
      S0["Input partition 0: A, B, A"]
      S1["Input partition 1: C, A, B"]
    end
    subgraph exchange["Shuffle theo customerId"]
      R["Hash routing / network exchange"]
    end
    S0 --> R
    S1 --> R
    R --> T0["State owner: các key được gán partition 0"]
    R --> T1["State owner: các key được gán partition 1"]
    R --> T2["State owner: các key được gán partition 2"]
```

Trước shuffle, mỗi file/partition có thể chứa nhiều khách hàng; sau shuffle, mọi record cùng `customerId` phải được đưa về cùng owner trong giai đoạn đó.

Shuffle có chi phí:

1. Đọc và serialize dữ liệu trung gian; có thể cần copy hoặc spill ra đĩa.
2. Truyền dữ liệu qua mạng tới partition đích.
3. Bộ đệm gửi/nhận, kiểm soát tốc độ và kết nối.
4. Sắp xếp, nhóm, tái phân vùng hoặc phục hồi sau lỗi nếu engine yêu cầu.

Vì vậy, không nên đặt `repartition` giữa mọi toán tử. Nếu giai đoạn tiếp theo dùng **cùng khóa và cùng partitioner** tương thích, có thể giữ partition hiện tại. Nhưng phải chứng minh dữ liệu thực sự được **co-partitioned**: chỉ vì hai luồng cùng có trường `customerId` chưa đủ để kết luận chúng đang có cùng phân bố partition.

### 6.1. Combiner và pre-aggregation

Đối với phép tổng hợp có thể gộp, ta có thể **tính trước một phần ở nguồn**:

```text
worker 0: A -> (count=2, sum=200)
worker 1: A -> (count=1, sum=150)

shuffle hai aggregate nhỏ
          |
          v
owner A: A -> (count=3, sum=350)
```

Điều này giảm số bản ghi phải truyền, đặc biệt khi có nhiều record cùng khóa trên mỗi worker. Tuy nhiên, combiner chỉ hợp lệ nếu phép gộp có các thuộc tính đại số phù hợp với ngữ nghĩa mong muốn và không có side effect phụ thuộc thứ tự.

## 7. Ví dụ Java 17: partition theo khóa rồi tổng hợp bất đồng bộ

Ví dụ dưới đây dùng **CompletableFuture** để minh họa cách tạo các task song song trên các partition của một tập dữ liệu **hữu hạn**. Nó không giả lập toàn bộ chức năng của một stream processor phân tán.

Mục tiêu: mỗi `OrderEvent` có `customerId` và tiền tính bằng cent. Cùng một khóa phải ở cùng partition; mỗi partition cập nhật một `Map` riêng; sau khi tất cả task hoàn tất, đồ thị hợp nhất các bản tổng hợp.

```mermaid
flowchart LR
    E["List OrderEvent"] --> P["partitionBy(customerId)"]
    P --> B0["Task partition 0"]
    P --> B1["Task partition 1"]
    P --> B2["Task partition 2"]
    B0 --> A["CompletableFuture.allOf"]
    B1 --> A
    B2 --> A
    A --> M["Hợp nhất các aggregate"]
    M --> O["Map customerId → Aggregate"]
```

Mã **Java 17+**, lưu thành `KeyedPartitionDemo.java`:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class KeyedPartitionDemo {
    record OrderEvent(String eventId, String customerId, long amountCents) {
        OrderEvent {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(customerId, "customerId");
            if (eventId.isBlank() || customerId.isBlank()
                    || amountCents < 0) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    record Aggregate(String customerId, long count, long totalCents) {}

    static int partitionFor(String key, int count) {
        if (count <= 0) {
            throw new IllegalArgumentException("count must be positive");
        }
        return Math.floorMod(key.hashCode(), count);
    }

    static List<List<OrderEvent>> partitionByCustomer(
            List<OrderEvent> events, int partitionCount) {
        if (partitionCount <= 0) {
            throw new IllegalArgumentException("partitionCount <= 0");
        }
        List<List<OrderEvent>> buckets = new ArrayList<>();
        for (int i = 0; i < partitionCount; i++) {
            buckets.add(new ArrayList<>());
        }
        for (OrderEvent event : events) {
            Objects.requireNonNull(event, "event");
            buckets.get(partitionFor(event.customerId(), partitionCount))
                    .add(event);
        }
        // Snapshot giúp task không đọc cùng List đang bị caller sửa.
        return buckets.stream().map(List::copyOf).toList();
    }

    static Map<String, Aggregate> aggregateOnePartition(
            List<OrderEvent> events) {
        // Một task sở hữu Map này. Không có shared mutable state.
        Map<String, Aggregate> result = new HashMap<>();
        for (OrderEvent event : events) {
            result.compute(event.customerId(), (key, old) ->
                    old == null
                    ? new Aggregate(key, 1, event.amountCents())
                    : new Aggregate(key,
                            Math.addExact(old.count(), 1),
                            Math.addExact(old.totalCents(),
                                    event.amountCents())));
        }
        return Map.copyOf(result);
    }

    static CompletableFuture<Map<String, Aggregate>> aggregateAsync(
            List<OrderEvent> events, int partitionCount, Executor executor) {
        List<CompletableFuture<Map<String, Aggregate>>> tasks =
                new ArrayList<>();
        for (List<OrderEvent> bucket :
                partitionByCustomer(events, partitionCount)) {
            tasks.add(CompletableFuture.supplyAsync(
                    () -> aggregateOnePartition(bucket), executor));
        }

        CompletableFuture<?>[] futures =
                tasks.toArray(new CompletableFuture<?>[0]);

        return CompletableFuture.allOf(futures).thenApply(ignored -> {
            Map<String, Aggregate> merged = new HashMap<>();
            for (CompletableFuture<Map<String, Aggregate>> task : tasks) {
                // allOf đã xong: join ở đây không đợi task chưa hoàn tất.
                for (Map.Entry<String, Aggregate> entry
                        : task.join().entrySet()) {
                    // Mỗi key phải có đúng một partition sở hữu.
                    if (merged.putIfAbsent(
                            entry.getKey(), entry.getValue()) != null) {
                        throw new IllegalStateException(
                                "Key appeared in multiple partitions");
                    }
                }
            }
            return Map.copyOf(merged);
        });
    }

    public static void main(String[] args) throws Exception {
        List<OrderEvent> events = List.of(
                new OrderEvent("e1", "A", 500),
                new OrderEvent("e2", "B", 300),
                new OrderEvent("e3", "A", 800),
                new OrderEvent("e4", "C", 700),
                new OrderEvent("e5", "B", 200));

        ExecutorService pool = Executors.newFixedThreadPool(3);
        try {
            Map<String, Aggregate> totals =
                    aggregateAsync(events, 3, pool)
                            .get(2, TimeUnit.SECONDS);
            totals.values().stream()
                    .sorted(Comparator.comparing(Aggregate::customerId))
                    .forEach(System.out::println);
        } finally {
            pool.shutdown();
        }
    }
}
```

Kết quả dự kiến:

```text
Aggregate[customerId=A, count=2, totalCents=1300]
Aggregate[customerId=B, count=2, totalCents=500]
Aggregate[customerId=C, count=1, totalCents=700]
```

### 7.1. Giải thích đồ thị tác vụ trong ví dụ

1. `partitionByCustomer` duyệt đầu vào **một lần**, đặt mỗi sự kiện vào bucket tương ứng với hash của `customerId`. `List.copyOf` đóng băng các danh sách bucket; các `OrderEvent` là record với trường bất biến.
2. Mỗi `supplyAsync` xử lý **một partition** trên executor; `Map` mutable của task chỉ được task đó dùng. Các partition độc lập có thể chạy đồng thời.
3. `aggregateOnePartition` tính kết quả cho từng khóa thuộc partition đó; `Math.addExact` phát hiện tràn số nguyên thay vì âm thầm trả một tổng sai.
4. `allOf` là điểm **fan-in** đợi mọi task. Khi hoàn tất thành công, việc đọc từng future trong callback không phải một vòng đợi chặn các task còn chạy.
5. Bước ghép yêu cầu mỗi khóa chỉ xuất hiện ở **một** partition. Nếu cùng khóa có trong nhiều partition, đó là lỗi định tuyến hoặc thay đổi hợp đồng partitioning.

Với dữ liệu đã partition đúng, không cần khóa đồng bộ quanh `Map` dùng riêng từng task. Điều này **không có nghĩa** bản thân `HashMap` là thread-safe nếu sau này nhiều task cùng sửa nó.

**Giới hạn của demo:** chương trình nạp cả tập vào RAM, có một task cho mỗi partition và không có giao thức backpressure khi số record tăng liên tục. `CompletableFuture` không tự giải quyết checkpoint, di chuyển state, retry/idempotency, lưu dữ liệu bền vững hay cân bằng tải theo khóa nóng. `get(timeout)` giới hạn **thời gian chờ** của caller, không mặc nhiên hủy tính toán nền.

### 7.2. Một task cho partition khác gì một task cho mỗi record?

Tạo một future mới cho từng sự kiện có thể tốn chi phí scheduler lớn, và nếu đồng thời cập nhật `Map` dùng chung sẽ cần đồng bộ thêm. Batching sự kiện trong từng partition giảm số task và giữ ownership của state rõ hơn. Với hệ thống streaming thực, engine thường quản lý các worker sống lâu, các hàng đợi giới hạn và vòng nhận sự kiện; không cần tạo future mới cho từng message.

## 8. Keyed state và thứ tự xử lý

Một toán tử có trạng thái thường lưu:

```text
state[key] = lastValue | sum | counter | windowState | sessionState
```

Để cập nhật cùng một khóa đúng đắn, cần bảo đảm **không có hai tác vụ ghi cạnh tranh** vào state của khóa trong cùng một thời điểm, hoặc dùng giao thức đồng bộ/transaction thay thế. Gán cùng khóa vào một partition là **điều kiện định tuyến**, nhưng chưa tự bảo đảm xử lý tuần tự nếu runtime cho nhiều thread cập nhật state của một partition cùng lúc.

Một luồng xử lý an toàn thường gồm:

```mermaid
flowchart TB
    E["Event immutable"] --> K["keyBy(deviceId)"]
    K --> O["Mailbox/queue của key owner"]
    O --> S["Actor cập nhật state tuần tự"]
    S --> V["Snapshot kết quả"]
    V --> D["Downstream"]
```

Nếu event của cùng `deviceId` phải được xử lý đúng thứ tự sinh ra, hệ thống phải xác định **thứ tự nào** là đúng: thứ tự ghi vào broker, thứ tự theo sequence number, hay event time. Partitioning theo khóa có thể giữ thứ tự trong một partition dưới những giả định cụ thể của broker và runtime; nó không tự tạo lại thứ tự toàn cục giữa nhiều producer hoặc giải quyết bản ghi đến trễ.

### 8.1. Windowed grouping và thời gian sự kiện

Giả sử cần đếm thông báo lỗi **mỗi thiết bị, mỗi phút**, khóa logic trong state có thể là:

```text
(deviceId, windowStart)

("device-7", 10:05:00) -> count = 12
("device-7", 10:06:00) -> count =  8
```

Đồ thị có thể `keyBy(deviceId)` trước, sau đó toán tử window duy trì các cửa sổ của cùng thiết bị. Nếu dùng **event time**, phải định nghĩa watermark, late events, thời hạn giữ state và có cho phép cập nhật lại kết quả cửa sổ đã phát hay không.

Một cửa sổ giữ state vô hạn sẽ gây tăng bộ nhớ dù mỗi khóa có rất ít sự kiện. Vì vậy, kế hoạch lưu trữ trạng thái cần **TTL hoặc chính sách dọn dẹp** phù hợp với nghiệp vụ và độ trễ chấp nhận được.

### 8.2. Join theo khóa

Để ghép `OrderCreated` và `PaymentCompleted` theo `orderId`, hai nguồn thường phải:

- Sử dụng cùng cách biểu diễn và chuẩn hóa khóa.
- Được đưa tới cùng owner hoặc co-partitioned theo một quy tắc tương thích.
- Có chiến lược giữ state trong lúc chờ sự kiện tương ứng.
- Có timeout/window và chính sách cho bản ghi không tìm được đối tác.
- Làm rõ một đơn có một hay nhiều thanh toán, tránh vô ý tạo kết quả **N × M** khi có bản ghi trùng.

Đồ thị hai nhánh có cùng `orderId` nhưng nằm ở hai worker khác nhau chưa thể keyed join cục bộ nếu không có bước exchange hoặc giao tiếp tương ứng.

## 9. Data skew: vì sao nhiều partition vẫn có thể nghẽn?

**Data skew** xảy ra khi dữ liệu hoặc lượng công việc phân bố không đều giữa các khóa/partition. Hash partitioning thường làm khá tốt với nhiều khóa có tần suất tương đối đồng đều, nhưng không thể biến một **khóa nóng đơn lẻ** thành nhiều khóa độc lập chỉ bằng cách tăng số partition.

Ví dụ: 10.000 sự kiện/giây đến hệ thống bốn worker, mỗi worker xử lý ổn định khoảng 3.000 sự kiện/giây. Trên lý thuyết năng lực tổng là 12.000 sự kiện/giây. Tuy nhiên, nếu **60% sự kiện** thuộc cùng `customerId = VIP`, owner của VIP nhận riêng khoảng **6.000 sự kiện/giây**, vượt năng lực 3.000 của nó.

Nếu giả sử worker đó chỉ xử lý dòng VIP với năng lực 3.000 sự kiện/giây, backlog của dòng VIP tăng xấp xỉ:

\[
(6000-3000)\times 60 = 180\,000
\]

**sự kiện sau một phút**. Đây là ước tính tối thiểu trong kịch bản đã giả định; nếu worker còn phải xử lý các khóa khác, áp lực có thể lớn hơn.

Các dấu hiệu cần theo dõi: throughput và p95/p99 latency theo partition, queue depth, thời gian xử lý, CPU, dung lượng state, tỷ lệ task chậm, tỷ lệ key nóng và chênh lệch số record giữa các partition.

### 9.1. Các chiến lược giảm skew

| Chiến lược | Khi hữu ích | Đánh đổi |
| --- | --- | --- |
| **Tăng số partition** | Có nhiều khóa độc lập nhưng phân phối tình cờ lệch. | Không chia nhỏ được một khóa nóng phải cập nhật tuần tự. |
| **Thêm worker, cân bằng partition** | Worker hiện tại sở hữu quá nhiều partition nóng khác nhau. | Không giúp nếu một key đơn lẻ đã vượt năng lực worker. |
| **Partial aggregation / combiner** | Tổng hợp có tính kết hợp, như count và sum. | Phải ghép kết quả lần hai; cần kiểm tra ngữ nghĩa lỗi/replay. |
| **Salting key** (`key, shardId`) | Có thể chia một khóa nóng thành nhiều khóa phụ xử lý độc lập. | Sau đó phải merge theo khóa gốc; không thích hợp cho mọi bài toán có thứ tự. |
| **Batching** | Nhiều sự kiện nhỏ cập nhật cùng state liên tục. | Có thể tăng latency và yêu cầu bộ đệm. |
| **Tối ưu state hoặc truy vấn ngoài** | Nút chậm do database, serializer hay lock. | Phải xác định đúng bottleneck. |

**Salting** có thể chia phép đếm theo `VIP` thành `(VIP, 0)`, `(VIP, 1)`, ... rồi cộng các kết quả. Nhưng nó **không an toàn** để thay thế trực tiếp cập nhật tuần tự một số dư ngân hàng, kiểm tra hạn mức tức thời hay các tác vụ đòi hỏi thứ tự toàn bộ theo key.

## 10. Backpressure và quản lý bộ nhớ tại ranh giới phân vùng

Routing không làm biến mất tải: nó chỉ chuyển event đến các đích khác nhau. Nếu một partition tiêu thụ chậm hơn tốc độ đến, buffer của nó có thể tăng dù những partition khác vẫn rảnh.

Trong thực tế, cần xác định:

1. **Bounded queue:** số token tối đa trong queue nhận của mỗi partition là bao nhiêu?
2. **Demand:** upstream có thể giảm tốc theo tín hiệu downstream không?
3. **Overflow policy:** khi queue đầy, chặn producer, ghi broker, lỗi hay chủ động bỏ sự kiện?
4. **Key fairness:** một khóa nóng có chiếm hết thời gian xử lý của các khóa còn lại trên cùng partition không?
5. **State limit:** khóa cũ, cửa sổ hoàn tất và bản ghi chờ join được thu hồi khi nào?
6. **Failure handling:** partition thất bại thì retry từ đâu, có tạo lại event không, có ghi trùng side effect không?

**Reactive Streams** cung cấp cơ chế trao đổi demand `request(n)` giữa publisher và subscriber. Tuy nhiên, giao thức này không tự định nghĩa **phân vùng theo khóa**, giới hạn state, checkpoint hay công bằng giữa các partition. Một thư viện có thể triển khai được cả hai, nhưng phải kiểm tra semantics cụ thể của operator.

Với **CompletableFuture**, việc khởi tạo một lượng future không giới hạn không tự áp dụng backpressure. Trong Java, thường cần giới hạn số việc đang chờ (semaphore, queue có giới hạn, worker pool kèm admission control) hoặc chọn một stream framework đã triển khai các cơ chế đó.

## 11. Rescale, di chuyển state và tính nhất quán

Một quy tắc đơn giản `hash(key) % P` sẽ **đổi ánh xạ của nhiều khóa khi thay `P`**. Nếu hệ thống đang giữ `state[key]` trên partition cũ, việc đổi `P` mà không chuyển state có thể làm khóa xuất hiện tại nơi mới với state rỗng và cho kết quả sai.

Một quy trình rescale có thể gồm:

```mermaid
flowchart LR
    A["Snapshot/checkpoint state"] --> B["Tính mapping partition mới"]
    B --> C["Chuyển state theo key/shard"]
    C --> D["Chuyển đổi routing có kiểm soát"]
    D --> E["Khôi phục tiêu thụ và xử lý"]
```

Thứ tự, điểm cắt dữ liệu và đảm bảo an toàn phụ thuộc engine. Với hệ thống yêu cầu chính xác cao, cần tránh giai đoạn mà **hai worker đồng thời coi mình là owner của cùng key** hoặc một số sự kiện bị xử lý cả trước và sau khi đổi mapping.

Phần cần thiết kế cùng nhau:

- **State migration:** chuyển đủ state và metadata liên quan, bao gồm các cửa sổ chưa kết thúc.
- **Input offsets / checkpoint:** biết bản ghi nào đã áp dụng vào state.
- **Output semantics:** việc ghi kết quả vào database có idempotent hoặc transactional không?
- **Ordering và replay:** khi event được phát lại, có giữ quy tắc theo key không?
- **Routing version:** producer và consumer có đang thống nhất phiên bản thuật toán hash/partition không?

**Exactly-once** của một engine chỉ có ý nghĩa trong phạm vi những nguồn, state và sink được nó hỗ trợ theo hợp đồng. Một yêu cầu HTTP hoặc thao tác gửi email từ bên trong actor không tự được bảo đảm chạy đúng một lần chỉ vì phép tính `groupByKey` có checkpoint.

## 12. Quy trình chọn group key và partition strategy

### Bước 1 — Xác định phép tính theo khóa

Phác thảo đầu vào, đầu ra và trạng thái: đang đếm, tính tổng, join, xếp hạng hay cập nhật thông tin thiết bị? Cần nhóm theo thực thể, khu vực, phiên, cửa sổ hay khóa ghép?

### Bước 2 — Đặt hợp đồng khóa

Viết một hàm trích xuất khóa xác định, kiểm thử với null, khác biệt chuẩn hóa, tenant, giá trị đặc biệt và phiên bản schema. Nếu dữ liệu từ nhiều nguồn phải join, dùng cùng hợp đồng khóa.

### Bước 3 — Chọn partitioning theo ngữ nghĩa

Phép biến đổi stateless có thể dùng round-robin; keyed state cần key affinity; scan theo thời gian có thể dùng range; thay đổi cụm thường cần virtual shards hoặc cách migration tương ứng. Đừng phân vùng theo một trường dễ triển khai nhưng không trùng với khóa phụ thuộc.

### Bước 4 — Ước lượng tải và skew

Đo số key phân biệt, top keys theo tần suất, tốc độ đến theo partition và dung lượng state. Tính năng lực của worker dưới tải thực thay vì chia đều tổng lưu lượng cho số partition.

### Bước 5 — Chọn loại aggregate và thời gian giữ dữ liệu

Nếu chỉ cần sum/count, dùng state tích lũy. Nếu có cửa sổ, xác định event time, watermark, TTL và bản ghi đến trễ. Nếu cần join, tính cả bộ nhớ chờ các bản ghi chưa khớp.

### Bước 6 — Bảo vệ ranh giới thực thi

Quy định giới hạn queue, backpressure, retry, checkpoint, idempotency và cách kiểm soát quyền sở hữu state khi scale. Giám sát queue depth và throughput theo từng partition để phát hiện điểm nghẽn ẩn.

## 13. Bài tập tự đánh giá

**Bài toán A — Chọn khóa.** Một hệ thống SaaS tính tổng lưu lượng mỗi dịch vụ trong từng tổ chức. Hai tổ chức có thể dùng trùng `serviceId`. Nên dùng `serviceId` hay `(organizationId, serviceId)` làm khóa? Giải thích kết quả nếu khóa được chọn không đủ phân biệt.

**Đáp án gợi ý:** dùng khóa ghép `(organizationId, serviceId)`. Chỉ dùng `serviceId` có thể cộng nhầm dữ liệu của hai tổ chức và làm sai ranh giới dữ liệu.

**Bài toán B — Tính toán partition.** Giả sử có 3 partition và dùng `Math.floorMod(key.hashCode(), 3)` cho key là các chuỗi Java đơn ký tự. Với `"A"`, `"B"`, `"C"`, các mã `String.hashCode()` lần lượt là 65, 66, 67. Mỗi key vào partition nào?

**Đáp án gợi ý:** `A → 2`, `B → 0`, `C → 1`. Đây là ví dụ toán học với thuật toán Java đã định nghĩa; engine khác có thể cho mapping khác.

**Bài toán C — Tính tổng theo partition.** Hai worker xử lý dữ liệu trước shuffle: worker thứ nhất có `(A, 3)`, `(B, 5)`, `(A, 7)`; worker thứ hai có `(A, 4)`, `(C, 6)`. Hãy cho biết các partial sums và tổng cuối.

**Đáp án gợi ý:** worker 1: `A=10, B=5`; worker 2: `A=4, C=6`. Sau shuffle/merge: `A=14, B=5, C=6`. Vì tổng có tính kết hợp, pre-aggregation giảm số record cần truyền nếu nguồn chứa nhiều key lặp.

**Bài toán D — Hot key.** Cụm có 8 partition, mỗi partition xử lý tối đa 1.000 events/giây. Một thiết bị duy nhất phát 2.500 events/giây. Tăng lên 64 partition có chắc giải quyết hết backlog không?

**Đáp án gợi ý:** **không** nếu một key vẫn phải thuộc một owner và được xử lý tuần tự; key đó vượt năng lực của partition độc lập. Cần tối ưu phép xử lý, thay đổi chiến lược tổng hợp khi có thể chia nhỏ, hoặc xem lại yêu cầu thứ tự/ownership.

**Bài toán E — Window.** Luồng dữ liệu sự kiện đến trễ tối đa vài phút; bạn cần đếm theo `deviceId` và cửa sổ 1 phút. Hãy xác định ít nhất bốn yếu tố phải có trong hợp đồng.

**Đáp án gợi ý:** khóa thiết bị, cách chọn event-time window, watermark/allowed lateness, TTL của state, quy tắc cập nhật lại kết quả, deduplication và delivery semantics.

## 14. Ghi nhớ

**Gom nhóm theo khóa** xác định dữ liệu nào cần cùng state hoặc phép tính; **chia phân vùng** quyết định nơi chạy phép tính đó. Keyed routing giúp nhiều khóa được xử lý song song, nhưng cần duy trì **key affinity**, quyền sở hữu state và thứ tự theo khóa khi nghiệp vụ yêu cầu. Chọn khóa sai có thể làm sai kết quả; phân vùng thiếu cân bằng có thể làm giảm thông lượng dù cụm còn CPU dư.

Trong pipeline thực tế, điều cần bảo đảm không chỉ là công thức `hash(key) % P`, mà còn là **hợp đồng khóa giữa các nguồn**, chi phí **shuffle**, lượng state theo nhóm, xử lý **window/join**, khả năng chống **hot key**, **backpressure** khi một partition chậm và **state migration** khi rescale. `CompletableFuture` có thể minh họa fan-out/fan-in của batch; triển khai liên tục bằng Reactive Streams hoặc engine phân tán còn cần cơ chế vận hành tương ứng để giữ đúng kết quả khi có lỗi và khi lưu lượng thay đổi.

# Giữ các bước phụ thuộc chạy đúng thứ tự

Trong một pipeline **DATA_PROCESSING**, nhiều tác vụ có thể chạy **đồng thời** để tận dụng CPU, I/O và nhiều worker. Tuy nhiên, việc một tác vụ *được phép bắt đầu* không có nghĩa nó *đã có đủ dữ liệu và trạng thái* để cho ra kết quả đúng. Chẳng hạn, bước tính doanh thu phải đợi bước kiểm tra bản ghi và lấy đơn giá; bước công bố báo cáo phải đợi **tất cả** phần tổng hợp cần thiết và sink đã commit; một sự kiện hoàn tiền có thể cần được áp dụng theo thứ tự phiên bản của cùng thanh toán.

Bài trong chương **Đồng thời và song song** này trình bày cách biểu diễn **phụ thuộc dữ liệu, phụ thuộc điều khiển và phụ thuộc commit** thành một đồ thị công việc; cách duy trì thứ tự đúng mà vẫn cho những bước độc lập chạy song song; và cách xử lý bằng **Java 17, Collections, Stream API, CompletableFuture và ExecutorService**. Các nguyên tắc cũng được áp dụng cho batch, micro-batch, streaming, cửa sổ thời gian, trạng thái phân tán, backpressure, retry và kiểm chứng kết quả.

**Thông điệp trung tâm:** cần bảo đảm **thứ tự của những quan hệ bắt buộc**, không phải ép **mọi** tác vụ chạy tuần tự. Quá ít ràng buộc tạo race condition và kết quả sai; quá nhiều ràng buộc tạo nghẽn, deadlock hoặc mất lợi ích song song.

## 1. Phân biệt thứ tự nghiệp vụ với thứ tự chạy

Xét một lô đơn hàng. Pipeline có những bước:

1. Đọc dữ liệu nguồn.
2. Chuẩn hóa và validate.
3. Nạp dữ liệu giá tham chiếu.
4. Join đơn hàng với giá.
5. Tổng hợp doanh thu.
6. Ghi sink và chỉ sau khi ghi an toàn mới lưu checkpoint/đánh dấu run hoàn tất.

Không nhất thiết phải chờ **nạp giá xong** mới bắt đầu **đọc và validate đơn hàng**, vì hai việc này có thể độc lập. Tuy nhiên, **join** phải đợi **cả** dữ liệu đơn đã validate **và** bảng giá sẵn sàng.

~~~mermaid
flowchart TD
    A[Đọc đơn hàng] --> B[Validate và chuẩn hóa]
    R[Nạp snapshot giá] --> J[Join và làm giàu]
    B --> J
    J --> G[Gom nhóm và tổng hợp]
    G --> V[Kiểm tra kết quả]
    V --> S[Ghi và commit sink]
    S --> C[Lưu checkpoint / công bố COMPLETED]
~~~

Đây là một **DAG** (*directed acyclic graph*: đồ thị có hướng không chu trình). Mỗi mũi tên có nghĩa **bước đích cần kết quả hoặc trạng thái đã đạt yêu cầu từ bước nguồn**; nó không có nghĩa phải tạo thêm một thread hay một file trung gian cho từng bước.

**Đúng thứ tự** không nhất thiết là `A,B,R,J,G,V,S,C`. Thứ tự `R,A,B,J,G,V,S,C` cũng có thể đúng. Thậm chí `R` và `A/B` chạy đồng thời vẫn đúng nếu `J` chỉ bắt đầu khi hai nhánh đạt điều kiện.

### Tại sao không nên chạy tất cả tuần tự?

Nếu đọc nguồn và nạp giá mỗi thao tác mất khoảng 2 giây, thực hiện lần lượt có thể tốn gần 4 giây trước khi join. Nếu chúng thực sự độc lập, có thể chạy cùng lúc để thời gian chờ gần thời gian của nhánh chậm hơn. Đây chỉ là minh họa; lợi ích thực tế còn phụ thuộc giới hạn kết nối, CPU, băng thông và tranh chấp tài nguyên.

### Tại sao không nên chạy tất cả song song?

Nếu tổng hợp bắt đầu trước khi join tạo xong dữ liệu, nó có thể nhận một phần records và công bố tổng thiếu. Nếu checkpoint tiến trước sink commit, lỗi ngay sau đó có thể làm mất output vĩnh viễn. Việc “các thread đều chạy nhanh” không chứng minh rằng kết quả được **công bố theo thứ tự hợp lệ**.

## 2. Bốn loại phụ thuộc cần nhận diện

| Loại phụ thuộc | Bản chất | Ví dụ | Cơ chế thường dùng |
|---|---|---|---|
| **Data dependency** | Bước sau dùng output của bước trước | Join cần fact hợp lệ và reference | `thenApply`, `thenCombine`, pipeline stage |
| **Control dependency** | Bước sau chỉ được phép chạy sau điều kiện | Chỉ publish khi validate PASS | Conditional stage, barrier |
| **Ordering/state dependency** | Các cập nhật cùng state cần thứ tự | `accountVersion 11` sau 10 | Keyed queue, sequence, state owner |
| **Durability/commit dependency** | Tiến độ không được vượt dữ liệu đã commit | Checkpoint sau sink commit | Transaction/idempotency và commit protocol |

Ngoài ra còn có **resource dependency** (phải đợi slot, connection, memory) và **temporal dependency** (cần chờ event đến muộn, watermark hoặc timeout). Resource dependency không phải thứ tự nghiệp vụ; temporal dependency không thể suy chỉ từ thứ tự các thread.

### Phụ thuộc trực tiếp và bắc cầu

Nếu `A -> B` và `B -> C`, thì `C` cũng phụ thuộc **gián tiếp** vào `A`. Không phải luôn cần thêm cạnh `A -> C`, nhưng trong hệ thực thi phải chắc rằng `B` chỉ đánh dấu **hoàn tất** khi hậu điều kiện của nó đạt, không chỉ khi đã **khởi chạy** thao tác bất đồng bộ.

Một lỗi phổ biến:

~~~java
// Minh họa SAI: beginWrite() chỉ khởi chạy ghi bất đồng bộ.
void stageB() {
    beginWrite();
    return; // Ghi chưa commit nhưng scheduler tưởng B đã xong.
}
~~~

Bước C phụ thuộc “B hoàn tất” sẽ chạy quá sớm. Nếu `beginWrite()` trả `CompletionStage`/future, B phải **trả future đại diện cho cả lần ghi** hoặc đợi kết quả theo giao thức thích hợp.

## 3. Hình thức hóa một đồ thị công việc hợp lệ

Mô hình hóa pipeline bằng đồ thị `G=(V,E)`:

- `V`: tập stage/task cụ thể.
- `E`: cạnh `u -> v` nghĩa là `u` phải đạt điều kiện hoàn thành để `v` có thể bắt đầu hoặc commit.
- `indegree(v)`: số phụ thuộc trực tiếp của `v` chưa thỏa.

Một scheduler DAG có thể:

1. Khởi chạy mọi node không có phụ thuộc chưa thỏa.
2. Khi node `u` hoàn thành **thành công và tạo output hợp lệ**, đánh dấu kết quả của nó.
3. Với mỗi node `v` phụ thuộc `u`, giảm số điều kiện còn thiếu.
4. Chỉ khởi chạy `v` khi **mọi** tiền điều kiện của `v` đã đủ.
5. Nếu một node lỗi, áp chính sách retry/fail/compensate, không tự đánh dấu thành công.
6. Kiểm tra không có chu trình trước khi chạy.

Đây là ý tưởng của **topological scheduling**; một thứ tự topo chỉ cho biết thứ tự hợp lệ, **không** buộc mọi node chạy nối tiếp.

### Ví dụ chu trình không thể thỏa

~~~text
A chờ B
B chờ C
C chờ A
~~~

Nếu cả ba chỉ hoàn tất sau khi node kia hoàn tất, không có node nào có thể tiến. Một DAG scheduler phải phát hiện **cycle** và từ chối cấu hình, không chờ vô hạn rồi coi là “xử lý nguồn chậm”.

### Ràng buộc thường không nên tạo cạnh

Nếu hai bước chỉ đọc một snapshot bất biến, không sửa shared state và không cần đầu ra nhau, thêm cạnh giả sẽ làm tăng critical path. Ví dụ phân tích thống kê kiểm tra chất lượng và nạp bảng dimension có thể chạy độc lập; chỉ stage publish cần kết quả cả hai nếu cả hai là điều kiện phát hành.

## 4. Thứ tự của event, record, chunk và stage là những phạm vi khác nhau

| Phạm vi | Một ràng buộc ví dụ | Có phải giữ thứ tự toàn hệ thống? |
|---|---|---|
| **Trong một record** | Parse trước validate kiểu số; validate trước tính tổng | Cần thứ tự nhân quả của record đó |
| **Trong cùng entity key** | Áp `orderVersion 12` sau 11 khi event mang delta | Cần quy tắc order theo key |
| **Giữa các khóa khác nhau** | Đơn A và đơn B không chia sẻ state | Thường có thể song song |
| **Trong một chunk** | Validate xong mới chốt partial aggregate của chunk | Cần đúng dependency nội bộ |
| **Giữa các chunk** | Global merge chờ partial của tất cả chunk thuộc snapshot | Cần barrier theo run/snapshot |
| **Giữa các stage** | Join sau khi hai input đủ điều kiện | Cần DAG dependency |
| **Với sink/checkpoint** | Không commit tiến độ trước output an toàn | Cần durability protocol |

Ép toàn bộ event ở mọi partition vào **một hàng đợi duy nhất** có thể đúng nhưng làm mất khả năng mở rộng. Ngược lại, cho nhiều worker cùng cập nhật một `HashMap` hoặc một tổng tiền mutable không có giao thức có thể sinh race condition, kể cả khi từng record được xử lý đúng.

**Hỏi đúng câu:** *những tác vụ nào chia sẻ dữ liệu hay trạng thái mà thứ tự ảnh hưởng tới kết quả?* Chính các tác vụ đó cần quan hệ ordering hoặc một phép toán được chứng minh an toàn khi giao hoán/kết hợp.

## 5. Trình tự “đọc -> validate -> biến đổi -> tổng hợp” không phải luôn một thứ tự tuyến tính

Một pipeline DATA_PROCESSING điển hình có thể có:

~~~mermaid
flowchart LR
    R[Read fact] --> P[Parse]
    P --> V[Validate]
    V -->|Hợp lệ| D[Dedup]
    V -->|Không hợp lệ| Q[Quarantine]
    D --> J[Join]
    X[Reference snapshot] --> J
    J --> A[Aggregate]
    A --> W[Write sink]
    Q --> K[Write quarantine]
    W --> C[Commit run]
    K --> C
~~~

Đây là **hai nhánh kết quả** có điều kiện commit: nhánh hợp lệ và nhánh quarantine. Nếu hệ thống yêu cầu mọi record bị lỗi đều có dấu vết bền vững, run không thể `COMPLETED` trước khi **cả** sink chính và quarantine sink đạt yêu cầu.

Nếu phép parse trả nhiều dòng con bằng `flatMap`, cardinality sau stage có thể lớn hơn số input; phụ thuộc của publish phải căn cứ vào **điều kiện hoàn tất và kiểm chứng**, không chỉ so các count bằng nhau mà không hiểu ý nghĩa.

Một số bước có thể được gộp trên cùng traversal của Java Stream. Ví dụ `filter -> map -> reduce` không cần biến thành ba job vật lý; dependency vẫn được bảo đảm qua dòng dữ liệu và terminal operation trong cùng pipeline, miễn không có side effect thiếu kiểm soát.

## 6. Java Memory Model: đúng thứ tự gọi chưa đủ nếu chia sẻ mutable state

Giả sử hai thread:

~~~java
// Minh họa vấn đề chia sẻ state, không phải mã hoàn chỉnh.
boolean ready = false;
Map<String, BigDecimal> prices = new HashMap<>();

// Thread A:
prices.put("P1", new BigDecimal("120"));
ready = true;

// Thread B:
if (ready) {
    BigDecimal value = prices.get("P1");
    // Không được mặc định luôn thấy trạng thái đầy đủ.
}
~~~

Ở đây có hai vấn đề:

1. Đọc/ghi `ready` giữa thread không có cơ chế đồng bộ.
2. `HashMap` không được thiết kế để đọc/ghi cạnh tranh không đồng bộ.

Trong Java Memory Model, **happens-before** giúp xác định khi nào các ghi trước được bảo đảm nhìn thấy ở thread khác. Chỉ dựa vào thời gian đồng hồ “Thread A đã chạy trước Thread B” không đủ.

Một số công cụ thiết lập quan hệ thứ tự và tính hiển thị phù hợp:

- Hoàn thành và quan sát kết quả của một `Future` qua `get()`; sử dụng chuỗi `CompletableFuture` để mô tả dependency bất đồng bộ.
- `synchronized`/monitor đúng cách khi cùng lock bảo vệ dữ liệu.
- `volatile` cho một số tín hiệu/thuộc tính đơn giản, **không** biến nhiều thao tác trên Map thành một transaction.
- `Lock` và các collection concurrent khi hợp đồng phù hợp.
- Dữ liệu **bất biến** được công bố an toàn rồi chia sẻ cho nhiều reader.

### Không coi `volatile ready` là phép màu

Nếu đổi `ready` thành `volatile`, các ghi trước khi A gán `ready=true` có thể được công bố tới reader kiểm tra `ready` phù hợp. Nhưng nếu A tiếp tục thay đổi `prices` đồng thời với B, một `HashMap` thường vẫn không an toàn. Hơn nữa, `volatile` **không** bảo đảm snapshot nhất quán của nhiều field thay đổi độc lập.

Khi cần làm mới reference cache, một cách dễ hiểu là **xây dựng một Map bất biến hoàn chỉnh rồi thay thế tham chiếu theo cơ chế công bố an toàn**; nếu cần snapshot version đi cùng Map, đặt cả hai vào cùng một đối tượng bất biến và công bố nguyên đối tượng.

~~~java
// Ví dụ pattern, cần đặt trong một class có imports tương ứng.
record ReferenceSnapshot(long version, Map<String, BigDecimal> prices) {
    ReferenceSnapshot {
        prices = Map.copyOf(prices);
    }
}

private volatile ReferenceSnapshot activeSnapshot =
        new ReferenceSnapshot(0, Map.of());

// Worker refresh: xây xong snapshot mới rồi publish một lần.
// activeSnapshot = new ReferenceSnapshot(42, newlyLoadedPrices);

// Reader: lấy MỘT tham chiếu snapshot rồi chỉ tra trên bản đó.
// ReferenceSnapshot chosen = activeSnapshot;
// chosen.prices().get("P1");
~~~

Đoạn này chỉ minh họa logic công bố một snapshot nội bộ JVM; không thiết lập transaction xuyên DB, broker hoặc nhiều process. Nếu source yêu cầu **không được hạ version**, cần kiểm tra version/compare-and-set ở tầng quản lý snapshot; `volatile` đơn thuần không ngăn một refresh cũ ghi đè refresh mới.

## 7. CompletableFuture: mô tả quan hệ phụ thuộc thay vì sleep đoán thời gian

Trong Java, `CompletableFuture` biểu diễn kết quả có thể đến sau và cho phép nối các stage phụ thuộc:

| API | Ý nghĩa |
|---|---|
| `thenApply(fn)` | Biến đổi **kết quả** của bước trước khi thành công; trả một giá trị |
| `thenCompose(fn)` | Bước sau **trả future**, nối/flatten kết quả bất đồng bộ |
| `thenCombine(other,fn)` | Chỉ chạy khi **cả hai future** hoàn thành thành công |
| `allOf(f1,f2,...)` | Future đại diện cho khi **tất cả future** đã hoàn tất; nếu có future lỗi, kết quả tổng cũng lỗi |
| `thenRun(...)` / `thenAccept(...)` | Chạy bước phụ thuộc chỉ sau thành công, không tạo kết quả trả về |
| `exceptionally(...)` / `handle(...)` | Xử lý lỗi; cần tránh chuyển lỗi nghiệp vụ thành “thành công giả” |
| `join()` / `get()` | Chờ kết quả; có thể block thread gọi và ném lỗi theo API |

**Không** nên dùng:

~~~java
startLoadReference();
Thread.sleep(500); // Giả sử sau 500ms ref đã sẵn sàng.
startEnrichment();
~~~

Delay không phải dependency. Source có thể chậm hơn do mạng, GC, retry hoặc backpressure. Cũng không nên dùng vòng lặp kiểm tra cờ non-volatile hoặc busy-wait vì tạo race và lãng phí CPU.

### `thenApply` và `thenCompose` khác nhau ra sao?

Nếu `lookupAsync` trả `CompletableFuture<Price>`:

~~~java
// thenApply ở đây tạo nested future, thường không phải mục tiêu:
CompletableFuture<CompletableFuture<Price>> nested =
        orderFuture.thenApply(order -> lookupAsync(order.productId()));

// thenCompose nối dependency và trả Future<Price>:
CompletableFuture<Price> composed =
        orderFuture.thenCompose(order -> lookupAsync(order.productId()));
~~~

Đoạn code là **mã minh họa**; `orderFuture` và `lookupAsync` phải do chương trình cung cấp. Dùng `thenCompose` khi việc tiếp theo đã là bất đồng bộ để **future ngoài đại diện cho cả công việc con**, thay vì đánh dấu hoàn tất sớm.

## 8. Java 17: pipeline DAG có hai nhánh độc lập, join và checkpoint đúng thứ tự

Ví dụ sau **chạy độc lập** bằng Java 17, không cần framework ngoài. Pipeline gồm:

- Nhánh A: đọc và validate fact.
- Nhánh B: nạp bảng giá immutable.
- Join **chỉ khi hai nhánh thành công**.
- Tổng hợp sau join.
- Ghi một sink mô phỏng rồi mới ghi checkpoint mô phỏng.

Đặt trong file `DependencyDagDemo.java`:

~~~java
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class DependencyDagDemo {

    record RawOrder(
            String eventId, String sku, String region, int quantity) {}

    record ValidOrder(
            String eventId, String sku, String region, int quantity) {}

    record EnrichedOrder(String eventId, String region, BigDecimal total) {}

    static List<ValidOrder> readAndValidateFacts() {
        List<RawOrder> source = List.of(
                new RawOrder("E1", "PEN", "VN", 2),
                new RawOrder("E2", "NOTE", "SG", 3),
                new RawOrder("E3", "PEN", "VN", 1));

        return source.stream()
                .map(raw -> {
                    if (raw.eventId() == null || raw.eventId().isBlank()
                            || raw.sku() == null || raw.sku().isBlank()
                            || raw.region() == null || raw.region().isBlank()
                            || raw.quantity() <= 0) {
                        throw new IllegalArgumentException(
                                "Invalid order: " + raw.eventId());
                    }
                    return new ValidOrder(
                            raw.eventId(), raw.sku(),
                            raw.region(), raw.quantity());
                })
                .toList();
    }

    static Map<String, BigDecimal> loadReferenceSnapshot() {
        return Map.of(
                "PEN", new BigDecimal("20.00"),
                "NOTE", new BigDecimal("10.50"));
    }

    static List<EnrichedOrder> enrich(
            List<ValidOrder> orders,
            Map<String, BigDecimal> prices) {

        return orders.stream().map(order -> {
            BigDecimal unitPrice = prices.get(order.sku());
            if (unitPrice == null) {
                throw new IllegalStateException(
                        "Reference missing: " + order.sku());
            }
            BigDecimal amount = unitPrice.multiply(
                    BigDecimal.valueOf(order.quantity()));
            return new EnrichedOrder(
                    order.eventId(), order.region(), amount);
        }).toList();
    }

    static Map<String, BigDecimal> aggregate(
            List<EnrichedOrder> records) {
        Map<String, BigDecimal> sums = new TreeMap<>();
        for (EnrichedOrder row : records) {
            sums.merge(row.region(), row.total(), BigDecimal::add);
        }
        return Map.copyOf(sums);
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);

        // HashMap là sink mô phỏng một tiến trình, không phải database.
        Map<String, BigDecimal> inMemorySink = new HashMap<>();

        try {
            CompletableFuture<List<ValidOrder>> facts =
                    CompletableFuture.supplyAsync(
                            DependencyDagDemo::readAndValidateFacts,
                            executor);

            CompletableFuture<Map<String, BigDecimal>> reference =
                    CompletableFuture.supplyAsync(
                            DependencyDagDemo::loadReferenceSnapshot,
                            executor);

            // Chạy sau khi CẢ facts và reference đều thành công.
            CompletableFuture<List<EnrichedOrder>> joined =
                    facts.thenCombineAsync(
                            reference,
                            DependencyDagDemo::enrich,
                            executor);

            CompletableFuture<Map<String, BigDecimal>> totals =
                    joined.thenApplyAsync(
                            DependencyDagDemo::aggregate,
                            executor);

            // Chỉ bắt đầu sau khi aggregate đã hoàn tất.
            CompletableFuture<Void> sinkCommit =
                    totals.thenAcceptAsync(result -> {
                        inMemorySink.clear();
                        inMemorySink.putAll(result);
                        System.out.println(
                                "SINK_COMMITTED=" + new TreeMap<>(result));
                    }, executor);

            // Phụ thuộc vào việc sinkCommit thành công.
            CompletableFuture<Void> checkpoint =
                    sinkCommit.thenRunAsync(() ->
                            System.out.println("CHECKPOINT_COMMITTED"),
                            executor);

            // Chờ DAG kết thúc, exception sẽ lan ra nếu một stage lỗi.
            checkpoint.join();
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Kết quả logic:

~~~text
SINK_COMMITTED={SG=31.50, VN=60.00}
CHECKPOINT_COMMITTED
~~~

Hai nhánh nạp facts và reference **có thể hoàn tất theo bất kỳ thứ tự nào**, nhưng `thenCombineAsync` không làm giàu trước khi chúng đều thành công. `sinkCommit` chỉ bắt đầu sau khi có tổng; `checkpoint` chỉ chạy sau `sinkCommit`. Đây là thứ tự **theo dependency**, không phải dựa vào `Thread.sleep`.

### Giới hạn của ví dụ rất quan trọng

- `HashMap` và `println` **không** phải sink bền vững hay checkpoint thật. Nếu ứng dụng crash, dữ liệu Map mất; không thể suy ra exactly-once end-to-end.
- Ví dụ không có transaction phân tán. Với DB/broker, cần commit protocol hoặc result key/version idempotent để replay an toàn.
- Dữ liệu mẫu hợp lệ; production nên có nhánh quarantine, schema version, dedup và metric cho record lỗi.
- Nếu nạp reference thất bại, `joined` và các stage sau không hoàn thành thành công; `checkpoint.join()` ném `CompletionException`. Không được tự chặn exception rồi đánh dấu run thành công.
- Dùng `ExecutorService` có giới hạn số worker giúp tránh tạo thread vô hạn. Executor shutdown sau khi pipeline hoàn tất/lỗi, nhưng cleanup tài nguyên ngoài còn cần được xử lý riêng.
- `Map.copyOf(sums)` tạo Map bất biến; thứ tự iteration của nó không được đảm bảo như `TreeMap`, vì vậy output log dùng `new TreeMap<>(result)` để in ổn định.
- Nếu có nhiều input partitions hoặc nhiều batches, **một future cho toàn bộ batch** không nhất thiết là cách điều phối hiệu quả nhất; nên thiết kế nhiều task theo chunk rồi barrier/merge có kiểm soát.
- Nếu một stage trả `CompletableFuture<Void>` đại diện cho ghi DB bất đồng bộ, phải nối bằng `thenCompose` để **future của stage hoàn tất khi ghi thật đã commit**, không chỉ khi lệnh gửi đi.

## 9. Khi hai nhánh phải hội tụ: allOf, thenCombine và kết quả từng nhánh

Giả sử 4 chunks độc lập cùng thực hiện validate:

~~~java
// Ví dụ cấu trúc, giả định các future được tạo và quản lý ở ngoài.
CompletableFuture<Void> barrier =
        CompletableFuture.allOf(chunk0, chunk1, chunk2, chunk3);

CompletableFuture<Void> publish =
        barrier.thenRun(() -> publishAfterAllChunks());
~~~

`allOf` chỉ đại diện cho **những future được truyền vào**, không tự đếm đủ tổng số chunk được dự kiến trong manifest. Nếu quên `chunk3`, barrier vẫn có thể kết thúc “đúng” theo tập future nó biết nhưng **sai với run thực tế**.

Để publish batch, cần kiểm tra:

- Manifest khai báo đúng **tập chunk** của snapshot/run.
- Mỗi chunk có status và output version được commit theo policy.
- Mọi required branch, kể cả quarantine nếu bắt buộc, đã hoàn thành.
- Aggregate/merge đã xử lý đúng partial từ mỗi chunk **một lần theo logic**.
- Không có chunk được gắn success chỉ vì task đã gửi write async.
- Kết quả đã đối soát và sink publish an toàn.

**Đừng nhầm “đã chờ tất cả future” với “đã chờ đủ tất cả dữ liệu nghiệp vụ”.** Cần cả dependency graph **và** manifest/contract đầy đủ.

### `allOf` không tự giải quyết lỗi toàn run

Nếu một future lỗi, future tổng hoàn thành exceptional theo API. Điều đó **không có nghĩa** những task còn lại đã bị hủy ngay hoặc side effect đã được rollback. Muốn fail-fast, cancel, retry, quarantine hoặc rollback cần chính sách rõ và cancellation cooperation.

Ví dụ, một chunk vừa ghi object staging thành công trong khi chunk khác lỗi; run chưa publish nhưng staging vẫn tồn tại. Cần dọn hoặc tái sử dụng an toàn khi retry, không giả định `allOf` đảo ngược I/O.

## 10. Thứ tự side effect: tính toán thuần có thể song song hơn ghi kết quả

Các phép toán **thuần** (*pure functions*) không đọc/ghi state thay đổi bên ngoài thường dễ chạy song song:

~~~java
var normalized = records.parallelStream()
        .map(RecordTransformer::normalize)
        .filter(RecordValidator::isValid)
        .toList();
~~~

Đoạn trên là ví dụ khái niệm: `records` và các class chức năng được giả định đã tồn tại. Nó an toàn theo ngữ nghĩa khi mapper/predicate độc lập, thread-safe và không dựa vào encounter order của side effect; vẫn phải xem xét memory/cost và đặc tính nguồn.

Ngược lại:

~~~java
// Ví dụ SAI nếu HashMap bị nhiều thread cập nhật.
Map<String, Long> totals = new HashMap<>();
records.parallelStream().forEach(record -> {
    totals.merge(record.region(), record.amount(), Long::sum);
});
~~~

Cùng `HashMap` mutable không đồng bộ bị ghi cạnh tranh. Ngay cả khi thay bằng `ConcurrentHashMap` để tránh race trên cấu trúc, còn cần xét:

- Phép cộng có overflow không?
- Đếm duplicate event có chính xác không?
- Thứ tự thao tác có tác động business không?
- Aggregate cần retract nếu event là UPSERT hay DELETE không?
- Có yêu cầu ghi sink đúng một lần sau checkpoint không?

### Dùng collector cho partial/group aggregate

~~~java
import java.math.BigDecimal;
import java.util.Map;
import java.util.stream.Collectors;

record AmountRow(String region, BigDecimal amount) {}

Map<String, BigDecimal> totals = rows.parallelStream()
        .collect(Collectors.groupingBy(
                AmountRow::region,
                Collectors.reducing(
                        BigDecimal.ZERO,
                        AmountRow::amount,
                        BigDecimal::add)));
~~~

Đoạn mã là **ví dụ để đặt trong một class có `rows` hợp lệ**. `groupingBy` và `reducing` giúp framework quản lý các partial accumulator, tránh tự chia sẻ một `HashMap` mutable giữa threads. Nhưng vẫn phải validate `region`/`amount` không null, dedup đúng và dùng arithmetic phù hợp. Với `double`, đổi thứ tự cộng có thể thay các chữ số cuối do sai số dấu phẩy động.

## 11. Stream API: encounter order, forEach, forEachOrdered và trạng thái

**Encounter order** là thứ tự logic của stream nếu nguồn có định nghĩa; chẳng hạn `List` thường có thứ tự, còn một `HashSet` thường không bảo đảm một thứ tự ổn định.

| API/tình huống | Ý nghĩa về thứ tự |
|---|---|
| `list.stream()` | Có encounter order từ List |
| `list.parallelStream().map(...).toList()` | Với stream ordered, kết quả List giữ encounter order theo hợp đồng của `toList()` |
| `parallelStream().forEach(...)` | **Không bảo đảm** thứ tự side effect |
| `parallelStream().forEachOrdered(...)` | Tôn trọng encounter order nếu có, có thể giảm hiệu quả song song |
| `unordered()` | Cho phép bỏ ràng buộc encounter order, chỉ khi nghiệp vụ cho phép |
| `sorted(comparator)` | Thiết lập thứ tự phần tử theo comparator, có chi phí state/sort |
| `distinct()` | Khử phần tử trùng theo `equals`; không tự đồng nghĩa dedup event nghiệp vụ |

Ví dụ:

~~~java
import java.util.List;

List<Integer> ids = List.of(1, 2, 3, 4);

// Thứ tự hiển thị không bảo đảm:
ids.parallelStream().forEach(System.out::println);

// Nếu nguồn ordered, thứ tự gọi action tương ứng encounter order:
ids.parallelStream().forEachOrdered(System.out::println);
~~~

**Nhưng `forEachOrdered` không phải commit protocol.** Nó không bảo đảm một lệnh ghi bất đồng bộ bên trong action đã commit trước khi action sau bắt đầu gửi; không tự ngăn các writer bên ngoài, không ghi checkpoint, không giải quyết retry.

Ví dụ action gọi `asyncWrite(event)` rồi return ngay: `forEachOrdered` chỉ kiểm soát thứ tự **gọi action**, không chờ các future của `asyncWrite` hoàn thành. Cần nối future hoặc một queue/transaction có ordering thật.

### `sorted()` không thay cho thứ tự event theo entity

Nếu consumer nhận các event theo timestamp nhưng đồng hồ nguồn lệch, `sorted(comparing(Event::occurredAt))` không bảo đảm thứ tự **phiên bản nghiệp vụ**. Nếu sự kiện là delta cần tuần tự, nên dùng `entitySequence/version` đáng tin; timestamp chỉ là một thuộc tính và có thể trùng hoặc đến muộn.

## 12. Đồng thời không đồng nghĩa song song

- **Concurrency (đồng thời):** quản lý nhiều công việc cùng khoảng thời gian, có thể xen kẽ tiến độ.
- **Parallelism (song song):** thực thi nhiều công việc thực sự cùng lúc trên nhiều lõi/worker.

Một chương trình có nhiều future chưa chắc sử dụng nhiều CPU đồng thời nếu executor chỉ có một thread. Ngược lại, một phép tính song song có thể vẫn cần các **barrier** khi kết hợp partial result.

| Yêu cầu | Thường có thể song song? | Điều kiện |
|---|---|---|
| Parse/validate 1.000 file độc lập | Có | Snapshot/file độc lập, nhánh lỗi và đối soát |
| Join fact với reference snapshot bất biến | Có | Ref đã sẵn sàng, bản ghi/khóa độc lập |
| Sum theo nhiều partition | Có | Kết hợp partial đúng, overflow/precision rõ |
| Áp delta version 11 trước version 10 của cùng entity | Không, nếu delta phụ thuộc nhau | Phải buffer/sắp thứ tự/đợi version thiếu |
| Ghi output và lưu checkpoint | Có thể chuẩn bị song song, nhưng commit phải có protocol | Không công bố checkpoint vượt output an toàn |
| Các event cùng khóa nhưng phép toán giao hoán | Có thể với điều kiện cụ thể | Phải chứng minh tính kết hợp/giao hoán và trạng thái commit |

**Không nên gắn nhãn “cần đúng thứ tự” cho mọi phép tính trên cùng khóa.** Ví dụ hai phép cộng số nguyên an toàn, không tràn, không có side effect quan sát thứ tự có thể được ghép song song. Nhưng hai lệnh “đặt trạng thái = ACTIVE” và “đặt trạng thái = CLOSED” rõ ràng không giao hoán.

## 13. Giữ thứ tự theo khóa thay vì khóa cả pipeline

Giả sử một stream có các event:

| Event | orderId | entityVersion | Thao tác |
|---|---|---:|---|
| E1 | O-10 | 1 | Tạo đơn |
| E2 | O-11 | 1 | Tạo đơn |
| E3 | O-10 | 2 | Thanh toán |
| E4 | O-11 | 2 | Đóng đơn |
| E5 | O-10 | 3 | Hoàn tiền |

Nếu việc áp dụng trạng thái cần version liên tục, E3 phải được áp dụng sau E1 đối với `O-10`. Nhưng E2 và E1 thuộc **hai đơn khác nhau**, nên có thể xử lý cùng lúc.

~~~text
Per-key order:

O-10: E1(v1) --> E3(v2) --> E5(v3)
O-11: E2(v1) --> E4(v2)

Hai hàng đợi key có thể chạy song song.
Trong một hàng đợi, các thao tác phụ thuộc nhau đi đúng thứ tự.
~~~

Điều này thường được gọi là **serial execution per key** hoặc **keyed state processing**.

### Các cách triển khai

| Cách | Ý tưởng | Phạm vi và rủi ro |
|---|---|---|
| Một hàng đợi theo key | Tác vụ cùng key lần lượt chạy | Số key lớn, bộ nhớ cho queue/tail |
| Partition theo entity key | Các event cùng key được đưa về một owner | Thứ tự chỉ theo partition và chính sách producer |
| Keyed actor/state owner | Một logical owner cập nhật state của key | Chuyển ownership/rebalance cần checkpoint |
| Lock theo key | Chỉ một thread sửa state của key | Dễ deadlock nếu giữ lock qua I/O/đa key |
| Optimistic version check | Dùng CAS/version tại state store hoặc DB | Xung đột cần retry; không thay thế yêu cầu delta đúng thứ tự |
| Giao hoán/CRDT hoặc phép kết hợp | Giảm yêu cầu thứ tự cho phép toán thích hợp | Phải chứng minh hợp đồng và merge semantics |

**Không dùng một lock toàn cục** nếu chỉ cần tuần tự cho từng `orderId`. Global lock làm mọi đơn xếp hàng, còn đúng thứ tự theo khóa có thể đạt được với nhiều task độc lập.

## 14. Java 17: sequencer theo khóa cho tác vụ bất đồng bộ

Ví dụ độc lập sau minh họa một **keyed task sequencer** trong **một tiến trình Java 17**. Các task cùng key được nối bởi `CompletableFuture.thenRunAsync`; task ở các key khác nhau có thể chạy trên executor khác thread.

Đặt vào file `PerKeySequencerDemo.java`:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class PerKeySequencerDemo {

    static final class KeySequencer {
        private final Executor executor;
        private final Map<String, CompletableFuture<Void>> tails =
                new HashMap<>();

        KeySequencer(Executor executor) {
            this.executor = Objects.requireNonNull(executor);
        }

        synchronized CompletableFuture<Void> submit(
                String key, Runnable operation) {

            Objects.requireNonNull(key, "key");
            Objects.requireNonNull(operation, "operation");

            if (key.isBlank()) {
                throw new IllegalArgumentException("Missing key");
            }

            CompletableFuture<Void> previous =
                    tails.getOrDefault(
                            key, CompletableFuture.completedFuture(null));

            CompletableFuture<Void> current =
                    previous.thenRunAsync(operation, executor);

            tails.put(key, current);

            current.whenComplete((ignored, error) -> {
                // Chỉ dọn tail khi hoàn tất thành công.
                // Failure giữ key ở trạng thái fail-stop cho tới
                // khi coordinator thực hiện recovery có kiểm soát.
                if (error == null) {
                    synchronized (this) {
                        if (tails.get(key) == current) {
                            tails.remove(key);
                        }
                    }
                }
            });

            return current;
        }
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(3);

        try {
            KeySequencer seq = new KeySequencer(pool);

            CompletableFuture<Void> a1 = seq.submit(
                    "O-10",
                    () -> System.out.println("O-10 version=1"));

            CompletableFuture<Void> b1 = seq.submit(
                    "O-11",
                    () -> System.out.println("O-11 version=1"));

            CompletableFuture<Void> a2 = seq.submit(
                    "O-10",
                    () -> System.out.println("O-10 version=2"));

            CompletableFuture<Void> a3 = seq.submit(
                    "O-10",
                    () -> System.out.println("O-10 version=3"));

            CompletableFuture<Void> b2 = seq.submit(
                    "O-11",
                    () -> System.out.println("O-11 version=2"));

            CompletableFuture.allOf(a1, b1, a2, a3, b2).join();
            System.out.println("ALL_KEYS_FINISHED");
        } finally {
            pool.shutdown();
        }
    }
}
~~~

Một lần chạy có thể in các dòng của O-10 và O-11 **xen kẽ**, nhưng phải giữ:

~~~text
O-10 version=1
... (có thể xen dòng O-11)
O-10 version=2
O-10 version=3

Trong riêng O-11:
O-11 version=1 đứng trước O-11 version=2.

ALL_KEYS_FINISHED xuất hiện sau mọi tác vụ thành công.
~~~

### Vì sao nối future giữ thứ tự?

Mỗi lần `submit(key,operation)` đọc **tail future hiện hành của key**, rồi tạo `current` phụ thuộc tail đó. Nếu task mới được xếp khi tail cũ chưa xong, nó không được gọi trước khi tail cũ thành công. `synchronized` bảo vệ thao tác lấy/thay tail khi nhiều thread cùng submit.

Nếu task cũ lỗi, `thenRunAsync` phụ thuộc lỗi sẽ không chạy action tiếp theo. Ví dụ chọn chính sách **fail-stop theo key**, tránh âm thầm bỏ qua một event cập nhật bắt buộc. Để phục hồi, hệ thống thật phải **đánh dấu key bị lỗi, retry event/state từ checkpoint, hoặc chuyển vào quarantine** theo hợp đồng; ví dụ không triển khai recovery/reset.

### Giới hạn quan trọng của sequencer

1. Thứ tự được giữ là **thứ tự lời gọi `submit` nhận lock**, không tự phải là event time hay entityVersion. Nếu producer gửi v3 trước v2, sequencer sẽ giữ thứ tự **sai nghiệp vụ** nếu chưa có bước phát hiện/reorder theo version.
2. Mỗi instance chỉ biết các key trong **một JVM**. Hai process dùng hai `KeySequencer` độc lập không cùng nhau bảo vệ trạng thái phân tán.
3. Task không được khởi chạy một I/O async rồi **return trước khi I/O commit**: `Runnable` hoàn thành không đồng nghĩa side effect ngoài hoàn thành. Với task async, cần thiết kế tail dưới dạng `thenCompose` trên future đại diện cho toàn bộ I/O.
4. Khi một task ném exception, các future phụ thuộc của key không chạy. Nếu không có giám sát/khôi phục, key có thể bị kẹt.
5. Mã không có queue size limit; nếu producer gửi nhanh hơn worker, số future chờ có thể tăng và gây thiếu bộ nhớ.
6. Mã không lưu state/checkpoint bền vững, không hỗ trợ rebalance, event dedup hay transaction sink. Đây là **mẫu điều phối nội bộ**, không phải một broker consumer đầy đủ.
7. Nếu nhiều key **chia sẻ cùng một trạng thái** (ví dụ cùng account balance), khóa `orderId` có thể không phải khóa đúng. Phải chọn **key của invariant cần bảo vệ**.

## 15. Thứ tự lời gọi không đồng nghĩa thứ tự phiên bản nghiệp vụ

Giả sử dữ liệu đến theo thứ tự:

~~~text
order O-10:
   v10  -> được nhận
   v12  -> được nhận
   v11  -> được nhận muộn
~~~

Nếu `v12` và `v11` là các **delta phụ thuộc version trước**, áp dụng `v12` ngay rồi áp `v11` là sai, dù đã giữ FIFO theo thứ tự nhận. Cần một state machine dựa trên **expected version**.

Một policy có thể là:

~~~text
State currentVersion = 9
Khi nhận incomingVersion:

  incomingVersion <= currentVersion
      -> duplicate/stale; xác minh key và payload theo policy

  incomingVersion == currentVersion + 1
      -> áp dụng, tăng currentVersion;
         kiểm tra buffer và áp dụng liên tiếp các phiên bản đã chờ

  incomingVersion > currentVersion + 1
      -> thiếu version trung gian;
         buffer / yêu cầu replay / timeout theo policy
~~~

Nếu sự kiện là **full-state snapshot** và version từ nguồn có thứ tự đáng tin, có thể chỉ giữ snapshot có version lớn nhất, chứ không nhất thiết chờ mọi version trung gian. Nếu là **delta** (“trừ 100 đồng”, “cộng 1 sản phẩm”), thường không được bỏ phiên bản trung gian.

### Vấn đề duplicate và version conflict

Hai message cùng `eventId` nhưng khác payload có thể phản ánh lỗi producer. Hai message cùng `entityVersion` nhưng khác nội dung có thể phản ánh transaction conflict hoặc hiểu sai namespace. Đừng tự chọn “đến sau thắng” nếu không có quy tắc nguồn.

Dedupe theo `eventId` là một trách nhiệm; kiểm tra thứ tự `entityVersion` là trách nhiệm khác; commit offset là trách nhiệm thứ ba. Ba cơ chế phải phối hợp, không thay thế cho nhau.

### Event time có thể khác thứ tự nghiệp vụ

Một thiết bị gửi event lúc 10:00 nhưng mạng đứt và gửi lúc 10:20; event lúc 10:05 có thể đến consumer trước. Sắp thứ tự theo `occurredAt` có thể là mong muốn cho một phép phân tích thời gian, nhưng không bảo đảm thứ tự transaction nếu đồng hồ nhiều thiết bị lệch hoặc nhiều event có cùng timestamp.

Khi xử lý state phụ thuộc thứ tự, ưu tiên một **sequence/revision có hợp đồng**; khi xử lý cửa sổ thời gian, dùng event-time + watermark/lateness; không trộn hai mục tiêu.

## 16. Barrier trong batch: mọi chunk cần thiết phải xong trước global merge

Một snapshot chứa 4 chunk và có hai stage:

~~~text
          VALIDATE                  AGGREGATE
Chunk 0:     V0 -----> local partial A0 --\
Chunk 1:     V1 -----> local partial A1 ---+
Chunk 2:     V2 -----> local partial A2 ---+--> global merge --> publish
Chunk 3:     V3 -----> local partial A3 --/
~~~

Nếu một chunk còn RUNNING hoặc FAILED, công bố một tổng “toàn bộ snapshot” từ ba chunk khác là sai, trừ khi hợp đồng cố ý công bố **PARTIAL** có nhãn và mức thiếu dữ liệu.

### Bất biến của một run hoàn chỉnh

Cho `ExpectedChunks` là tập chunk đã chốt từ manifest:

~~~text
CommittedChunks == ExpectedChunks
NoChunkCommittedMoreThanOnceLogically
EveryCommittedChunkHasValidOutputAndSchema
AllRequiredSideOutputsCommitted
GlobalAggregate == Merge(CommittedPartialAggregates)
SinkPublished == true
OnlyThen: RunStatus = COMPLETED
~~~

Không dùng `size(committed) == expectedCount` nếu cùng chunk có thể ghi hai lần hoặc tập ID sai; cần so **tập định danh** và version của từng chunk.

### Global aggregation và tính kết hợp

Các phép `sum/count/min/max` có thể được tính cục bộ rồi ghép nếu hợp đồng số học phù hợp. Average phải ghép **sum và count**, không lấy trung bình những average. Exact distinct count không phải tổng distinct count của các chunk, vì cùng key có thể nằm ở nhiều chunk.

Một số phép như global sort, sessionization hay join theo khóa có thể cần shuffle, merge hoặc trao đổi state ở biên chunk. Thứ tự **hoàn tất task** (V2 trước V0) không nên ảnh hưởng kết quả nếu phép toán được thiết kế theo dữ liệu và comparator ổn định.

### “Đã nhận đủ file” khác “đã xác minh hoàn tất nguồn”

Một object storage listing đang thay đổi có thể trả thiếu file mới; một source tạm ngắt có thể khiến job tưởng đã tới EOF. Barrier chỉ kiểm soát các chunk **đã được biết**. Cần snapshot/manifest, expected source version, count/checksum hoặc một điều kiện hoàn tất nguồn đáng tin.

## 17. Streaming: không thể đợi “mọi event của toàn bộ nguồn”

Một luồng liên tục không có điểm kết thúc tổng quát. Do đó, thay vì barrier “xử lý hết tất cả event”, thiết kế thường dùng:

- **Barrier theo key/partition:** đảm bảo trạng thái của một nhóm thực thể đến vị trí đã commit.
- **Barrier theo micro-batch/offset range:** đợt `[startOffset,endOffset)` được đọc, xử lý và commit.
- **Window completion:** cửa sổ event time được công bố theo watermark/allowed lateness.
- **Reference readiness barrier:** chỉ enrich sau khi bảng tham chiếu/bootstrap đạt phiên bản yêu cầu.
- **Checkpoint barrier:** ảnh trạng thái ở một mốc phối hợp để phục hồi nhất quán.
- **External transaction barrier:** chỉ thông báo thành công sau khi sink đạt điều kiện commit.

### Ví dụ tumbling window

~~~text
Window W1: [10:00, 10:05)
Window W2: [10:05, 10:10)

E1 event time 10:04:59  -> W1
E2 event time 10:05:00  -> W2 (biên phải mở)
E3 event time 10:04:58, đến consumer lúc 10:10 -> W1 nếu policy cho phép
~~~

Không được dùng `processingTime=10:10` để tự chuyển E3 sang W2. E3 có thể đến sau khi W1 đã phát kết quả tạm; pipeline cần chính sách **late update/retraction** hoặc side output/backfill.

**Watermark không phải checkpoint nguồn.** Nó là tín hiệu đánh giá tiến độ event time; nó không chứng minh sink đã commit mọi output hoặc một bản reference CDC đã được áp dụng an toàn.

### Hai nguồn join cùng tiến độ khác nhau

Một temporal join giữa fact và reference có thể nhận fact event time đến 10:10 trong khi stream reference chỉ mới áp dụng giá có hiệu lực tới 10:04. Nếu join chạy theo latest ref quá sớm, kết quả có thể sai.

Cần một điều kiện rõ:

- Chờ snapshot reference READY hoặc log position phù hợp.
- Dùng valid-time history và xử lý fact PENDING khi chưa đủ thông tin.
- Định nghĩa correction khi reference tới muộn.
- Không gọi kết quả FINAL chỉ vì nhánh fact đã phát xong cửa sổ.

**Barriers của nhiều nguồn phải gắn với đúng điều kiện nghiệp vụ**, không chỉ là “hai future đã resolve” với dữ liệu chưa đầy đủ hoặc state chưa commit.

## 18. Phân tán: partition order, rebalance và checkpoint frontier

Một broker có nhiều partition có thể cung cấp thứ tự trong **mỗi partition**. Không thể so `P0/offset=100` với `P1/offset=200` để suy ra event nào diễn ra trước trên toàn hệ thống.

~~~text
Partition P0:  (100,E1) -> (101,E2) -> (102,E3)
Partition P1:  (200,F1) -> (201,F2)

Worker A xử lý P0
Worker B xử lý P1
~~~

Nếu cần state theo `orderId`, producer và consumer phải chọn partition key/owner phù hợp, cộng với quy tắc version nếu nhiều producer có thể phát theo thứ tự khác nghiệp vụ. Nếu partition count/partitioner thay đổi, cùng key có thể tới owner khác và state phải được chuyển/khôi phục.

### Contiguous committed frontier

Giả sử trong P0, các offset:

~~~text
offset 10: hoàn tất và ghi sink an toàn
offset 11: vẫn đang xử lý
offset 12: hoàn tất trước offset 11
~~~

Nếu checkpoint lưu **nextOffset=13** lúc offset 11 chưa an toàn, restart có thể bỏ qua offset 11. Theo giả định log tuần tự và checkpoint dạng next offset, mốc an toàn tối đa lúc này là **11**. Chỉ khi 11 hoàn tất thì mới có thể tiến mốc qua 12 và commit **13**.

Cần một trong các cách:

- xử lý tuần tự trong từng partition;
- cho chạy async nhưng theo dõi những offset đang chờ và **frontier không có lỗ**;
- hoặc dùng transaction/checkpoint framework có bảo đảm tương ứng.

**Đọc đến offset 13** không đồng nghĩa **xử lý an toàn đến 13**. Phân biệt fetched, processed, sink committed và checkpointed.

### Rebalance và zombie worker

Khi P0 chuyển từ worker A sang B:

1. B cần biết checkpoint position **đã commit**, không lấy vị trí fetch riêng của A.
2. B cần khôi phục keyed state, dedup/window state và timer thích hợp.
3. A không được tiếp tục commit state/output khi đã mất quyền sở hữu.
4. Retry hoặc replay phải an toàn với idempotent sink.
5. Nếu state chứa nhiều nguồn reference/fact, khôi phục từ mốc nhất quán.

**Fencing** bằng generation/epoch/lease hoặc conditional write giúp ngăn worker cũ (“zombie”) vẫn ghi sau khi partition chuyển owner. Chỉ có mutex trong Java JVM không bảo vệ hai tiến trình trên hai máy.

## 19. Checkpoint và sink: quan hệ thứ tự không thay thế transaction

Một pipeline có thể áp dụng đúng thứ tự xử lý nhưng vẫn mất hoặc nhân dữ liệu nếu lưu tiến độ không an toàn.

### Crash sau sink commit, trước checkpoint

~~~text
Đọc E100
  -> aggregate
  -> sink commit thành công
  -> CRASH trước checkpoint

Restart từ checkpoint cũ
  -> đọc E100 lại
~~~

Nếu sink dùng `total = total + amount` thiếu event-level idempotency, E100 có thể bị cộng **hai lần**.

### Crash sau checkpoint, trước sink commit

~~~text
Đọc E100
  -> checkpoint tiến qua E100
  -> CRASH trước sink commit

Restart bỏ E100
  -> output bị thiếu
~~~

Một giải pháp production cần **phối hợp durable checkpoint và sink** theo một giao thức:

| Cách | Mục đích | Giới hạn |
|---|---|---|
| Transaction chung | Ghi output và tiến độ cùng commit | Chỉ dùng được nếu hệ thống hỗ trợ cùng phạm vi transaction |
| Sink upsert theo event/result ID + revision | Replay cùng event không tạo output mới | Aggregate update phải có semantics tương thích |
| Staging + atomic publish | Chỉ công bố khi toàn bộ output đã chuẩn bị/kiểm tra | Cần manifest, ownership và cleanup |
| Outbox / change log | Đảm bảo thay đổi nghiệp vụ và event xuất phát cùng transaction nguồn | Relay/consumer vẫn có thể replay, cần idempotency |
| Checkpoint có state + position nhất quán | Khôi phục DAG xử lý ở một mốc | Sink ngoài vẫn cần commit protocol |

**Happens-before trong JVM chỉ giải quyết thứ tự và visibility của bộ nhớ theo mô hình Java; nó không biến hai API ghi vào hai hệ thống bên ngoài thành một transaction atomic.**

### Checkpoint sau branch lỗi

Nếu nhánh quarantine bắt buộc bền vững, một record không hợp lệ chỉ được xem là đã xử lý xong khi lỗi đã được ghi an toàn vào side output theo chính sách. Không được bỏ qua record sai rồi commit offset mà không giữ lý do khi hợp đồng yêu cầu audit.

## 20. Phục hồi lỗi trong DAG: retry, fail-fast, cancel và partial result

Lỗi của một stage không nhất thiết chỉ ảnh hưởng một thread. Nó có thể làm mọi bước downstream phụ thuộc kết quả đó trở nên **không hợp lệ**.

| Lỗi | Rủi ro | Hướng xử lý |
|---|---|---|
| Parse fail vì một record lỗi | Bước sau thiếu dữ liệu không có dấu vết | Quarantine và đối soát, hoặc fail run |
| Nạp reference timeout | Join không có dữ liệu đáng tin | Retry/backoff hoặc fail/PENDING |
| Một chunk aggregate lỗi | Global merge thiếu một partial | Không publish FULL; retry chunk |
| Sink timeout không rõ đã commit chưa | Retry có thể ghi trùng | Idempotency key và kiểm tra commit |
| Checkpoint store không sẵn sàng | Không có mốc phục hồi an toàn | Không báo COMPLETED; giữ output staging |
| Worker chết trong lúc async lookup | In-flight future mất | Replay từ checkpoint bền vững |
| Một event version thiếu | Chuỗi delta không liên tục | Buffer/replay/timeout, không tự áp vượt |
| Cancel task giữa write | Có thể đã tạo side effect ngoài | Cancellation không tự rollback; reconciliation |

### Lỗi không nên được nuốt bằng giá trị mặc định

~~~java
// RỦI RO: biến lỗi đọc giá thành "giá 0" rồi downstream thành công.
CompletableFuture<BigDecimal> price = loadPriceAsync()
        .exceptionally(error -> BigDecimal.ZERO);
~~~

Đoạn này chỉ là minh họa API. Nếu giá 0 không phải fallback hợp đồng cho phép, nó làm sai số liệu mà hệ thống vẫn báo success. Cần phân biệt **thất bại vì nguồn chưa sẵn sàng** với **giá thực sự bằng 0**, và định tuyến lỗi theo policy.

### Cancellation không tự làm sạch side effect

Gọi `future.cancel(true)` hoặc một timeout handler không có nghĩa database write đang chạy đã bị rollback. Có thể task không bị ngắt hoặc external request vẫn hoàn tất. Cần idempotency, attempt ID, lease/fencing hoặc transaction để phân biệt output hợp lệ sau retry.

### `allOf` không cung cấp rollback

Nếu ba trong bốn chunk đã ghi staging và chunk cuối thất bại, `allOf` có thể trả lỗi nhưng những file staging đã ghi vẫn tồn tại. Việc dọn/reuse/commit ở run tiếp theo phải dựa vào manifest/attempt, không dựa vào kỳ vọng “exception khiến mọi thứ biến mất”.

## 21. Deadlock, thread starvation và thread pool

Dùng future không làm mã tự động thoát deadlock. Một lỗi thiết kế là **block đợi task con trên cùng executor đã hết slot**:

~~~java
// Ý tưởng nguy hiểm: executor chỉ có 1 thread.
ExecutorService oneThread = Executors.newFixedThreadPool(1);

// Task A chiếm slot và chờ task B.
Future<?> a = oneThread.submit(() -> {
    Future<?> b = oneThread.submit(() -> {
        // Công việc thực sự của B.
    });
    b.get(); // B không thể chạy vì slot đang bị A chiếm.
});
~~~

Đoạn trên là ví dụ khái niệm; mã hoàn chỉnh cần xử lý checked exception và shutdown executor. Nguy cơ là **thread starvation deadlock**: task đang chạy giữ thread duy nhất, trong khi task mà nó chờ không có thread để chạy.

Cách giảm:

- Biểu diễn dependency **bất đồng bộ bằng `thenCompose`/`thenCombine`** thay vì block trong một pool nhỏ.
- Không gọi `join()` bên trong những task của cùng pool nếu các task cần chờ còn chưa có slot.
- Chia pool/giới hạn riêng cho blocking I/O và CPU khi kiến trúc cần.
- Dùng timeout/metrics để phát hiện không tiến, nhưng timeout chỉ báo lỗi; không tự làm công việc hoàn tất.
- Đảm bảo graph không có chu trình và lock order được xác định.

### Lock inversion

Nếu task A giữ lock của account X rồi đợi lock Y, trong khi B giữ lock Y rồi đợi X, hai task có thể deadlock. Khi cần transaction nhiều key, dùng một **thứ tự khóa chuẩn hóa** hoặc cơ chế transaction/actor phù hợp; không lấy lock theo thứ tự input ngẫu nhiên.

### Không giữ lock lâu qua I/O ngoài

Một lock per key bảo vệ cập nhật state trong RAM có thể hữu ích, nhưng nếu giữ nó trong suốt lời gọi mạng không có timeout, một hot key có thể bị chặn lâu và tăng backlog. Có thể tách chuẩn bị dữ liệu, I/O và commit thành state machine; chỉ giữ lock khi thực sự cần bảo vệ invariant.

## 22. Backpressure: đúng thứ tự phải đi kèm giới hạn tài nguyên

Một pipeline có thể chạy đúng thứ tự nhưng không vận hành được nếu source sinh 50.000 event/giây còn stage downstream xử lý 10.000 event/giây:

~~~text
Source (50k/s)
       |
       v
Unbounded queue (+40k/s) -> RAM tăng vô hạn
       |
       v
Sink (10k/s)
~~~

Hàng đợi vô hạn không làm pipeline tự cân bằng. Muốn giữ correctness và ổn định:

1. Giới hạn **số item chờ** và **số tác vụ đang chạy**.
2. Cho upstream biết downstream hết capacity để giảm tốc hoặc tạm dừng đọc.
3. Chia tải theo key/partition; đo hot key và số lượng key đang tồn tại.
4. Giới hạn song song của lookup DB/API và số connection.
5. Đặt timeout, retry có backoff và ngân sách retry.
6. Khi cần buffer event đợi version/reference, lưu vào state store bền vững hoặc spill theo hợp đồng.
7. Tính retention của broker và khả năng consumer đuổi kịp trước khi log hết hạn.

### Bounded queue trong Java

Một `ArrayBlockingQueue` có dung lượng cố định có thể tạo cơ chế chặn producer khi queue đầy:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

BlockingQueue<String> queue = new ArrayBlockingQueue<>(100);

// put(...) có thể block nếu queue đang đầy.
// take() có thể block nếu queue đang rỗng.
// Cần timeout, shutdown và interrupt policy khi vận hành thật.
~~~

Đây là mẫu thành phần, không phải pipeline hoàn chỉnh. **Queue FIFO** chỉ giữ thứ tự **enqueue** theo quy tắc queue; nhiều consumer xử lý song song có thể hoàn tất/commit lệch thứ tự. Nếu state yêu cầu thứ tự theo key, còn cần keyed sequencer hoặc cơ chế owner/partition phù hợp.

### Tối ưu throughput mà không phá dependency

- Những stage **thuần** và độc lập có thể chạy song song.
- Những stage phụ thuộc chỉ đợi đủ đầu vào **trực tiếp**, không chờ toàn hệ thống.
- Một khóa nóng nên có phép tối ưu riêng thay vì tăng global thread count vô hạn.
- Cân nhắc local pre-aggregation trước shuffle khi phép toán kết hợp được.
- Tách giới hạn CPU, I/O và sink; đo nút thắt thực.
- Không giảm TTL/window hoặc bỏ checkpoint chỉ để tránh backpressure nếu làm sai semantics.

## 23. Kiểm chứng thứ tự bằng bất biến thay vì tin vào log

Một số bất biến thiết yếu:

### Stage dependency

~~~text
For each publishedResult:
    validatedInputExists == true
    referenceVersionIsReady == true
    aggregateStageSucceeded == true
    requiredSideOutputsCommitted == true
    sinkCommitSucceeded == true
    checkpointNotAheadOfSafeOutput == true
~~~

### Per-key versioned state

Với nguồn có version liên tục và delta cần đủ mọi event:

~~~text
appliedVersions(key) = v_start, v_start+1, ..., v_current
NoMissingRequiredVersion(key)
NoDuplicateLogicalEventApplied(key)
~~~

Nếu nguồn cho phép full-state replacement, invariant có thể khác: currentVersion không giảm và payload của latest version hợp lệ, nhưng không tuyên bố đã tái tạo đủ lịch sử.

### Barrier của batch

~~~text
CommittedChunkIds = ExpectedChunkIds
AggregateFinal = merge(exactly_one_committed_partial_per_chunk)
RunStatus=COMPLETED only after sink and required metadata commit
~~~

### Checkpoint theo partition

Nếu các offset đã xử lý an toàn là 10 và 12 nhưng chưa an toàn 11, không được commit next offset 13 nếu restore từ đó làm mất offset 11. Dùng **frontier không có lỗ** phù hợp với protocol nguồn.

### Correctness khác determinism

Một phép toán giao hoán có thể cho cùng kết quả dù thứ tự task thay đổi. Nhưng một `double sum` có thể lệch vài chữ số cuối do cộng khác thứ tự; cần quy tắc tolerance hoặc số học chính xác nếu nghiệp vụ đòi. Một thuật toán có thể đúng theo ngữ nghĩa dù log task xuất hiện theo thứ tự khác nhau.

Ngược lại, một pipeline có output **trông ổn định** trong thử nghiệm nhỏ vẫn có thể sai dưới race mà test chưa kích hoạt.

## 24. Ma trận kiểm thử đồng thời, dependency và phục hồi

| Ca thử | Tình huống | Kỳ vọng |
|---|---|---|
| Hai nhánh độc lập | Reference load chậm, fact validate nhanh | Join chỉ chạy khi **cả hai** sẵn sàng |
| Đảo thứ tự hoàn tất | Reference xong trước fact | Kết quả giống trường hợp fact xong trước |
| Failure ở nhánh reference | Future ném exception | Không join/publish giả, checkpoint không thành công |
| Failure ở nhánh fact | Validation fatal | Không aggregate như dữ liệu đầy đủ |
| Async write chưa commit | Hàm chỉ trả sau khi gửi request | Downstream không coi là sink committed |
| Quarantine branch chậm | Sink chính xong, side output chưa commit | Không đánh dấu hoàn tất nếu quarantine là required |
| Một chunk bị thiếu | Manifest 4, chỉ tạo 3 futures | Barrier không được coi run đủ dữ liệu |
| Duplicate attempt | Chunk 2 retry, có hai outputs staging | Chỉ một attempt chính thức được commit |
| `allOf` một nhánh lỗi | Các nhánh khác có side effects | Run fail/partial đúng policy, staging xử lý an toàn |
| Cùng key 3 update | v1,v2,v3 được submit đúng thứ tự | Per-key action chạy v1→v2→v3 |
| Hai key | O-10 và O-11 | Có thể xen kẽ/sóng song; từng key giữ order |
| Version đến lệch | v1,v3,v2 | Buffer/replay hoặc chính sách full-state, không áp delta sai |
| Duplicate event ID | Cùng event hai offset | Chỉ áp một lần về logic |
| Same version khác payload | v3 xung đột | Quarantine/fail, không “last arrival wins” |
| Parallel `forEach` | List 1,2,3,4 | Không dựa vào print order |
| `forEachOrdered` + async write | Gọi I/O theo thứ tự nhưng commit lệch | Không ngộ nhận đã bảo đảm sink order |
| Shared `HashMap` mutable | Nhiều worker ghi đồng thời | Test phát hiện lỗi; chuyển collector/state owner |
| Cache refresh khi đọc | Reference v1→v2 | Reader dùng snapshot theo policy, không trộn field/version |
| Single-thread future deadlock | Task A chờ B trong cùng pool | Thiết kế không block pool, có cảnh báo |
| Queue tăng không giới hạn | Source nhanh hơn sink | Backpressure và giới hạn RAM |
| Hot key | Một key chiếm phần lớn event | Không phá order, đo và giới hạn backlog |
| Offset xử lý lệch | P0: 10 done, 11 pending, 12 done | Checkpoint không vượt offset 11 |
| Hai partition | P0/P1 có offset khác nhau | Checkpoint theo từng partition |
| Sink commit, checkpoint crash | Replay bản cũ | Sink không nhân kết quả |
| Checkpoint trước sink | Crash ngay trước ghi | Không bỏ mất event/partial |
| Rebalance | Partition chuyển worker | Restore state/frontier đúng |
| Zombie worker | Owner cũ vẫn ghi | Fencing/conditional write ngăn ghi sai |
| Tumbling window boundary | Event đúng 10:05 | Thuộc `[10:05,10:10)`, không W trước |
| Late event | Event 10:04 đến lúc 10:10 | Lateness/retraction theo policy |
| Fact sớm, reference chậm | Đơn 10:08, giá mới chưa tới | Chờ/provisional/correction, không final sai |
| Retry thất bại vĩnh viễn | Stage sau phụ thuộc task lỗi | Không đánh dấu completed bằng default |
| Empty input đã xác minh | Không có record nhưng snapshot đã final | Run có thể hoàn tất rỗng theo policy |
| Source tạm idle | Chưa có record mới, nguồn chưa final | Không coi idle là EOF/toàn bộ hoàn tất |
| Nondeterministic scheduling | Chạy test lặp nhiều interleavings | Cùng business result, dù log khác thứ tự |

### Cách thử race có chủ đích

Nên thiết kế test harness có:

- `CountDownLatch` hoặc barrier thử nghiệm để ép task hoàn thành theo hai thứ tự khác nhau;
- fake reference store có thể trì hoãn kết quả;
- fake sink có chế độ “ghi xong nhưng ACK thất lạc” và “checkpoint xong nhưng process crash”;
- snapshot cố định, event IDs và expected versions rõ;
- phép đếm tất cả missing/duplicate/conflict, đối soát output với single-thread reference implementation;
- stress test với nhiều key, một hot key, queue sát capacity và executor rất nhỏ.

**Không** coi việc thêm `Thread.sleep` vào production là cơ chế đồng bộ; trong test có thể dùng độ trễ để kích hoạt race, nhưng nên dùng latch/barrier để test có thể điều khiển và tái lập tốt hơn.

## 25. Quan sát tiến độ và cảnh báo tắc nghẽn

| Metric | Mục đích |
|---|---|
| `pipeline_stage_started_total{stage}` | Stage đã được lên lịch bao nhiêu lần |
| `pipeline_stage_succeeded_total{stage}` | Stage thật sự hoàn thành thành công |
| `pipeline_stage_failed_total{stage,reason}` | Lỗi ở ranh giới nào |
| `pipeline_dependency_wait_seconds{stage}` | Thời gian stage đợi các tiền điều kiện |
| `pipeline_running_tasks` | Số task đang chạy |
| `pipeline_queued_tasks` | Số task đang chờ |
| `pipeline_executor_active_threads` | Độ bão hòa của executor |
| `pipeline_backpressure_seconds_total` | Thời gian upstream bị điều tiết |
| `pipeline_key_queue_depth` | Backlog theo phân bố key/hot-key, tránh label cardinality cao |
| `pipeline_ordering_gaps_total` | Phiên bản/offset thiếu hoặc tới lệch |
| `pipeline_duplicate_events_total` | Event replay đã được xử lý no-op |
| `pipeline_stale_version_rejected_total` | Phiên bản cũ bị chặn |
| `pipeline_dependency_cycles_total` | Cấu hình DAG có chu trình |
| `pipeline_barrier_wait_seconds` | Độ trễ chờ chunk/branch còn thiếu |
| `pipeline_checkpoint_lag_records` | Tiến độ fetch vượt tiến độ commit an toàn |
| `pipeline_checkpoint_failures_total` | Lỗi checkpoint |
| `pipeline_sink_commit_failures_total` | Lỗi commit output |
| `pipeline_rebalances_total` | Số lần partition chuyển owner |
| `pipeline_late_events_total` | Sự kiện event time tới muộn |
| `pipeline_result_reconciliation_failures_total` | Kết quả khác bất biến tham chiếu |

Không đưa `eventId`, `orderId` hoặc mã khách hàng cụ thể vào metric labels vì cardinality cao. Có thể ghi chúng trong log/trace/audit hạn chế truy cập để truy ra task, attempt, key, version, partition, offset và dependency stage.

### Một số cảnh báo đáng ưu tiên

- Stage đang RUNNING nhưng **không có progress** và executor bão hòa.
- Queued tasks tăng liên tục, thời gian đợi dependency vượt SLA.
- Checkpoint không tiến nhưng fetched offset vẫn tăng.
- Keyed queue của một entity bị fail-stop hoặc có gap version kéo dài.
- Reference READY=false trong khi stage enrichment đang ghi FINAL.
- Có run thiếu chunk nhưng output bị gắn COMPLETED.
- Sink commit thất bại sau khi coordinator đã đánh dấu stage thành công.

Bộ metric cần giúp trả lời: **tắc ở điều kiện nghiệp vụ, tắc ở tài nguyên, hay đang chờ lỗi phục hồi?** Không nên chữa cả ba loại bằng cách tăng số thread.

## 26. Các sai lầm thường gặp

1. **Cho tất cả stage chạy song song rồi dùng sleep để chờ.** Sleep không chứng minh dependency được thỏa.
2. **Ép mọi stage chạy tuần tự dù độc lập.** Làm tăng critical path và giảm throughput.
3. **Coi future “đã được tạo” là dữ liệu đã sẵn sàng.** Phải chờ future hoàn tất thành công.
4. **Dùng `thenApply` với một tác vụ trả future và không flatten.** Future ngoài có thể kết thúc sớm.
5. **Coi `allOf` là đủ input mà không có manifest.** Quên một chunk vẫn có thể “đợi xong tất cả future đã biết”.
6. **Nuốt exception bằng giá trị mặc định không hợp đồng.** Join sai nhưng checkpoint vẫn báo thành công.
7. **Dùng shared mutable `HashMap` trong `parallelStream().forEach`.** Race và cấu trúc dữ liệu không thread-safe.
8. **Cho rằng `volatile` làm nhiều thao tác thành transaction.** Chỉ hỗ trợ quy tắc visibility cụ thể.
9. **Cho rằng `forEachOrdered` đồng bộ commit I/O bất đồng bộ.** Nó chỉ ràng buộc việc thực thi action theo encounter order.
10. **Coi arrival order của broker là business version order.** Event có thể bị trễ/đổi partition.
11. **Dùng một global lock thay cho per-key sequencing.** Tạo nghẽn không cần thiết.
12. **Dùng per-key sequencer trong một JVM để suy ra thứ tự trên nhiều worker.** Không có owner/partition coordination.
13. **Bỏ qua version gap đối với delta updates.** Áp state sai dù đã FIFO.
14. **Để một task block chờ task con trong executor cạn thread.** Thread starvation deadlock.
15. **Không giới hạn queue/futures chờ.** Bộ nhớ tăng theo backlog.
16. **Đếm chunk attempt như chunk hoàn tất.** Replay có thể nhân kết quả.
17. **Đánh dấu stage thành công khi mới bắt đầu ghi async.** Bước sau chạy quá sớm.
18. **Checkpoint fetched position thay vì committed frontier.** Có thể bỏ record chưa hoàn tất.
19. **Dùng watermark làm checkpoint nguồn hoặc sink.** Hai khái niệm khác nhau.
20. **Cho rằng Java happens-before đồng nghĩa commit phân tán atomic.** Không bảo vệ hai hệ thống lưu trữ độc lập.
21. **Hủy future rồi nghĩ mọi side effect đã rollback.** I/O ngoài có thể đã ghi.
22. **Không fencing worker sau rebalance.** Owner cũ và mới cùng commit.
23. **Dùng nguyên nhân lỗi dữ liệu để retry vô hạn.** Làm nghẽn cả partition/key.
24. **Chỉ xem log theo thời gian để xác minh order.** Log khác thread có thể xen kẽ nhưng business invariant vẫn đúng hoặc ngược lại.
25. **Chỉ kiểm tra tổng cuối mà bỏ qua bản ghi thiếu/duplicate.** Các lỗi có thể bù trừ số học và che nhau.

## 27. Checklist thiết kế các bước phụ thuộc

- [ ] Đã liệt kê stage/task và vẽ **DAG không có chu trình**.
- [ ] Mỗi cạnh có nghĩa rõ: cần output, điều kiện, state order, reference readiness hay sink commit.
- [ ] Những bước **độc lập** không bị ép chờ nhau không cần thiết.
- [ ] Bước phụ thuộc **future đại diện cho công việc hoàn tất thực sự**, không chỉ gửi I/O.
- [ ] Có phân biệt **per-record, per-key, per-partition, per-chunk, per-stage và per-run ordering**.
- [ ] Nếu state theo key có version, đã định nghĩa xử lý duplicate, stale, gap, replay và conflict.
- [ ] Dùng dữ liệu bất biến, collector an toàn hoặc đồng bộ khi chia sẻ mutable state giữa thread.
- [ ] Với Java Stream API, đã xác định encounter order và tránh side effect sai trong parallelStream.
- [ ] Với CompletableFuture, dùng đúng `thenCompose`/`thenCombine`/`allOf` và xử lý exception.
- [ ] Không block chờ task con trên executor có nguy cơ thiếu thread; có timeout và deadlock diagnostics.
- [ ] Có bounded queue, giới hạn số task/in-flight và backpressure.
- [ ] Batch có manifest xác định đủ chunk và required branches trước merge/publish.
- [ ] Streaming có chính sách event-time/window, watermark, late data và reference readiness.
- [ ] Partitioned log có checkpoint **theo từng partition**, không tiến qua offset chưa xử lý an toàn.
- [ ] Đã thiết kế state restore, rebalance, fencing và phân phối key ổn định.
- [ ] Output, quarantine bắt buộc và checkpoint được phối hợp commit; retry idempotent.
- [ ] Có kiểm thử cố tình đảo thứ tự hoàn tất, missing version, crash/retry, hot key và nguồn idle.
- [ ] Có đối soát dữ liệu và metric dependency wait, queue, checkpoint, lag, fail/retry và sink commit.
- [ ] Không gắn nhãn COMPLETED/FINAL khi một dependency bắt buộc còn thiếu hoặc chưa commit.

**Ghi nhớ:** **Giữ các bước phụ thuộc chạy đúng thứ tự** không có nghĩa biến pipeline thành một vòng lặp tuần tự khổng lồ. Hãy để những công việc độc lập chạy đồng thời, còn những công việc chia sẻ dữ liệu/trạng thái hoặc yêu cầu commit thì được nối bằng **DAG, future, keyed sequencing, barrier và giao thức checkpoint/sink** tương ứng. Trong **DATA_PROCESSING**, tính đúng đắn phải được chứng minh từ hợp đồng dữ liệu, thứ tự version, trạng thái đã commit và bất biến đối soát — không từ `Thread.sleep`, thời gian ghi log hoặc số thread đang chạy.


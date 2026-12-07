# Điều phối khi chưa biết trước số lượng đầu ra

Trong **dataflow programming**, một actor hoặc toán tử nhận dữ liệu, thực hiện tính toán rồi phát kết quả đến các nút tiếp theo. Với pipeline đơn giản, số lượng đầu ra của mỗi lần chạy có thể biết trước: một đầu vào luôn tạo một đầu ra, hoặc một firing luôn tiêu thụ và phát số token cố định. Nhưng nhiều bài toán chỉ xác định được số lượng kết quả **khi dữ liệu thực tế đã đến**.

Ví dụ, một đơn hàng có số dòng hàng khác nhau; một file có số bản ghi chưa biết cho đến khi đọc; một sự kiện có thể sinh ra 0, 1 hoặc hàng trăm tác vụ con; một truy vấn có thể trả về số trang thay đổi theo dữ liệu. Scheduler không thể lập toàn bộ lịch tĩnh từ trước. Nó phải **mở rộng đồ thị khi chạy**, theo dõi các tác vụ được sinh thêm, giới hạn tài nguyên và xác định đúng thời điểm nhánh hoặc toàn bộ lần chạy hoàn tất.

Bài này giải thích cách điều phối khi **output cardinality** chưa biết trước, cách fan-out/fan-in động, quản lý trạng thái và phát hiện kết thúc, đồng thời trình bày backpressure, lỗi, retry và ví dụ Java `CompletableFuture`.

## 1. Số lượng đầu ra chưa biết trước là gì?

Cho một toán tử nhận phần tử \(x\). Trong mô hình một-một, toán tử luôn tạo đúng một kết quả:

\[
x \longrightarrow y
\]

Trong mô hình có số lượng đầu ra động, một đầu vào có thể tạo ra:

\[
x \longrightarrow [y_1,y_2,\ldots,y_k],\qquad k\geq 0
\]

Giá trị \(k\) phụ thuộc dữ liệu hoặc kết quả của một phép tính tại runtime. Nó có thể bằng 0, 1 hoặc một số lượng lớn; trước khi xử lý \(x\), hệ thống chưa nhất thiết biết \(k\).

Ví dụ:

| Đầu vào | Quy tắc xử lý | Số đầu ra |
| --- | --- | ---: |
| Đơn hàng không có dòng hàng | Tạo các tác vụ kiểm tra tồn kho cho từng dòng | 0 |
| Đơn hàng có một dòng hàng | Tạo một tác vụ kiểm tra | 1 |
| Đơn hàng có 20 dòng hàng | Tạo 20 tác vụ kiểm tra độc lập | 20 |
| File có kích thước thay đổi | Tạo một tác vụ cho mỗi chunk đọc được | Chưa biết trước |
| Sự kiện điều khiển | Chọn nhánh xử lý theo nội dung | 0 hoặc nhiều nhánh |

Điểm quan trọng là **đồ thị logic có thể được mô tả trước, nhưng số lượng instance tác vụ của đồ thị vật lý chỉ hình thành trong lúc chạy**.

## 2. Vì sao lịch tĩnh không đủ?

Trong Synchronous Dataflow (SDF), mỗi actor có production/consumption rate cố định. Từ các rate đó, ta có thể tính repetition vector và lập lịch lặp trước khi chạy. Giả thiết này không còn đúng nếu một actor phát số token tùy thuộc nội dung dữ liệu.

Ví dụ actor `ExpandOrder` nhận một đơn hàng và phát một tác vụ cho mỗi dòng hàng:

```text
Order A: 2 dòng  -> ExpandOrder phát 2 task
Order B: 0 dòng  -> ExpandOrder phát 0 task
Order C: 7 dòng  -> ExpandOrder phát 7 task
```

Không thể gán một production rate cố định cho mọi lần firing của actor này. Nếu dùng trung bình 3 task/đơn hàng để lập lịch, một đơn có 7 dòng vẫn cần 7 task, còn đơn rỗng không cần task nào.

```mermaid
flowchart TD
    I["Nhận Order"] --> X["ExpandOrder"]
    X --> T{"Số dòng hàng tại runtime"}
    T -->|"0"| Z["Không tạo child task"]
    T -->|"1"| A["Child task 1"]
    T -->|"N"| B["Child task 1..N"]
    A --> J["Join kết quả"]
    B --> J
    Z --> J
    J --> O["Tạo kết quả đơn hàng"]
```

Scheduler cần tạo task mới khi biết số lượng đầu ra, đưa chúng vào hàng đợi, theo dõi trạng thái từng task và chỉ kích hoạt điểm hợp lưu khi điều kiện hoàn thành được thỏa mãn.

## 3. Fan-out và fan-in động

**Fan-out** là một tác vụ tạo nhiều tác vụ hoặc nhánh con. **Fan-in** là điểm hợp lưu kết quả của các nhánh đó. Trong trường hợp số nhánh không biết trước, cả hai thao tác đều phải xử lý số lượng động.

Quy trình phổ biến:

1. Nhận một phần tử đầu vào.
2. Phân tích dữ liệu để xác định số tác vụ con cần tạo.
3. Đăng ký các tác vụ con vào scheduler.
4. Thực thi các tác vụ theo giới hạn tài nguyên.
5. Thu kết quả, lỗi hoặc trạng thái hủy của từng tác vụ.
6. Khi tất cả tác vụ bắt buộc đã hoàn tất, hợp nhất kết quả và phát đầu ra.

Ví dụ xử lý đơn hàng:

```mermaid
flowchart TD
    O["Order"] --> E["Expand thành N line tasks"]
    E --> A["Kiểm tra tồn kho"]
    E --> B["Tính thuế"]
    E --> C["Tính khuyến mãi"]
    A --> J["Join theo lineId"]
    B --> J
    C --> J
    J --> R["Tổng hợp OrderResult"]
```

Sơ đồ chỉ minh họa fan-out/fan-in. Trong hệ thống thật, mỗi dòng hàng có thể tạo một nhóm tác vụ con khác nhau; scheduler cần biết chính xác nhóm nào thuộc đơn hàng nào để không ghép nhầm kết quả giữa các đơn.

### Điều kiện của điểm hợp lưu

Nếu một lần mở rộng sinh ra \(N\) tác vụ bắt buộc, điểm hợp lưu thường có thể phát kết quả khi:

- Đã đăng ký đầy đủ tập tác vụ con của lần mở rộng đó.
- Mọi tác vụ bắt buộc đã có kết quả thành công, hoặc đã được xử lý theo chính sách lỗi cho phép.
- Không còn tác vụ con hoặc thông điệp liên quan đang in-flight mà kết quả của chúng thuộc lần hợp lưu đó.

Nếu \(N=0\), điều kiện "tất cả tác vụ con đã xong" đúng ngay sau khi quá trình mở rộng được xác nhận hoàn tất. Đây là trường hợp dễ bị xử lý sai nếu scheduler chỉ chờ một callback từ task con mà không có task nào được tạo.

## 4. Scheduler theo dõi công việc động như thế nào?

Một cách triển khai thường dùng là mỗi lần mở rộng có một **task group** hoặc **scope**. Scope quản lý tập công việc con, kết quả, lỗi và việc hủy. Task mới phải được đăng ký vào scope trước khi scope được xem là hoàn tất.

Trạng thái khái niệm của một task:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `CREATED` | Task đã được tạo nhưng chưa xếp lịch |
| `READY` | Đã đủ đầu vào và có thể chạy |
| `RUNNING` | Worker đang thực thi |
| `WAITING_CHILDREN` | Task cha đã tạo nhánh con và chờ chúng |
| `SUCCEEDED` | Hoàn tất thành công |
| `FAILED` | Hoàn tất với lỗi chưa được xử lý |
| `CANCELLED` | Bị hủy theo chính sách |

Trạng thái `WAITING_CHILDREN` rất quan trọng. Một task cha có thể đã hoàn tất phần tính toán của nó nhưng vẫn còn trách nhiệm chờ các task con và hợp nhất kết quả. Nếu đánh dấu cha hoàn tất ngay sau khi phát task con, scheduler có thể kết thúc pipeline quá sớm.

### Bộ đếm công việc đang hoạt động

Một kỹ thuật đơn giản là duy trì bộ đếm `outstanding` cho mỗi scope:

- Tăng khi đăng ký một task mới.
- Giảm khi task hoàn tất (thành công, lỗi hoặc hủy theo quy tắc thống nhất).
- Scope chỉ có thể hoàn tất khi nguồn tạo task đã đóng và `outstanding = 0`.

Điều kiện "nguồn tạo task đã đóng" là bắt buộc. Nếu task cha vẫn có thể tạo thêm con, bộ đếm tạm thời về 0 không có nghĩa scope đã kết thúc.

```text
scope:
  expansionClosed = false
  outstanding = 0

register(child):
  outstanding += 1
  schedule(child)

childCompleted(child):
  outstanding -= 1

closeExpansion():
  expansionClosed = true

scopeCompleted:
  expansionClosed == true AND outstanding == 0
```

Đây là mô hình khái niệm. Trong hệ phân tán, bộ đếm phải được cập nhật an toàn khi nhiều worker cùng đăng ký và hoàn tất task; nếu cập nhật không nguyên tử, có thể kết thúc sớm hoặc chờ mãi.

## 5. Phát hiện hoàn thành không chỉ là kiểm tra queue rỗng

Với đồ thị động, queue có thể rỗng trong khi một task đang chạy và sẽ tạo thêm task con sau đó. Ngược lại, queue có thể còn task không liên quan đến một scope cụ thể. Vì vậy, **queue rỗng tại một thời điểm không đủ chứng minh toàn bộ pipeline đã hoàn tất**.

Để kết luận một lần chạy hữu hạn đã hoàn thành, runtime cần biết:

1. Mọi nguồn hữu hạn đã báo kết thúc hoặc không còn tạo đầu vào mới.
2. Mọi task mở rộng đã đóng khả năng sinh thêm con.
3. Không còn task bắt buộc đang chờ, đang chạy hoặc đang truyền kết quả.
4. Các điểm hợp lưu đã nhận đủ kết quả hoặc đã áp dụng chính sách lỗi.
5. Sink bắt buộc đã ghi/commit thành công theo hợp đồng.

Trong một pipeline streaming không kết thúc, điều kiện hoàn tất toàn cục có thể không bao giờ xảy ra. Thay vào đó, runtime theo dõi completion theo từng event, task group, window hoặc checkpoint.

### Task con tạo thêm task con

Một task có thể tiếp tục mở rộng:

```mermaid
flowchart TD
    P["Parent task"] --> A["Child A"]
    P --> B["Child B"]
    A --> C["Grandchild C"]
    A --> D["Grandchild D"]
    B --> E["Grandchild E"]
    C --> J["Join toàn scope"]
    D --> J
    E --> J
```

Scope phải theo dõi cả hậu duệ. Không thể chỉ đếm số con trực tiếp của task cha nếu các task con có thể tiếp tục tạo công việc mới.

## 6. Ví dụ Java: số dòng hàng chỉ biết sau khi tải đơn

Ví dụ dưới đây dùng Java 17+ và `CompletableFuture`. Hàm tải đơn hàng trả về danh sách dòng hàng; số phần tử chỉ biết khi kết quả tải hoàn tất. Mỗi dòng hàng tạo một tác vụ kiểm tra tồn kho. Các tác vụ được xử lý theo từng batch để giới hạn số lượng công việc in-flight.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.stream.IntStream;

public class DynamicFanOutDemo {
    record Line(String lineId, String sku, int quantity) {}
    record Order(String orderId, List<Line> lines) {}
    record LineCheck(String lineId, boolean available) {}

    static Order loadOrder(String orderId) {
        // Số dòng hàng chỉ được biết sau khi tải dữ liệu.
        return new Order(orderId, List.of(
                new Line("L1", "SKU-A", 2),
                new Line("L2", "SKU-B", 1),
                new Line("L3", "SKU-C", 4),
                new Line("L4", "SKU-D", 1)
        ));
    }

    static LineCheck checkInventory(Line line) {
        // Mô phỏng lời gọi I/O; ứng dụng thật sẽ gọi inventory service.
        boolean available = !line.sku().equals("SKU-C");
        return new LineCheck(line.lineId(), available);
    }

    static CompletableFuture<List<LineCheck>> checkAllLines(
            Order order, ExecutorService ioPool) {
        final int batchSize = 2;
        List<Line> lines = order.lines();
        CompletableFuture<List<LineCheck>> chain =
                CompletableFuture.completedFuture(new ArrayList<>());

        for (int start = 0; start < lines.size(); start += batchSize) {
            final int from = start;
            final int to = Math.min(start + batchSize, lines.size());

            chain = chain.thenCompose(results -> {
                List<CompletableFuture<LineCheck>> batch =
                        IntStream.range(from, to)
                                .mapToObj(i -> CompletableFuture.supplyAsync(
                                        () -> checkInventory(lines.get(i)),
                                        ioPool))
                                .toList();

                CompletableFuture<Void> all = CompletableFuture.allOf(
                        batch.toArray(CompletableFuture[]::new));

                return all.thenApply(ignored -> {
                    batch.stream()
                            .map(CompletableFuture::join)
                            .forEach(results::add);
                    return results;
                });
            });
        }

        return chain.thenApply(List::copyOf);
    }

    public static void main(String[] args) {
        ExecutorService ioPool = Executors.newFixedThreadPool(4);
        try {
            CompletableFuture<List<LineCheck>> result =
                    CompletableFuture.supplyAsync(
                            () -> loadOrder("ORD-100"), ioPool)
                    .thenCompose(order -> checkAllLines(order, ioPool));

            result.thenAccept(checks -> {
                long available = checks.stream()
                        .filter(LineCheck::available)
                        .count();
                System.out.println("checked=" + checks.size());
                System.out.println("available=" + available);
                System.out.println("results=" + checks);
            }).join();
        } finally {
            ioPool.shutdown();
        }
    }
}
```

Lưu thành `DynamicFanOutDemo.java`, biên dịch và chạy trên JDK 17 trở lên:

```text
javac DynamicFanOutDemo.java
java DynamicFanOutDemo
```

Kết quả:

```text
checked=4
available=3
results=[LineCheck[lineId=L1, available=true], LineCheck[lineId=L2, available=true], LineCheck[lineId=L3, available=false], LineCheck[lineId=L4, available=true]]
```

### Điều gì đang được điều phối?

- Future tải đơn hoàn tất trước khi `thenCompose` gọi `checkAllLines`; số tác vụ con được xác định từ danh sách thực tế.
- Mỗi dòng hàng tạo một future kiểm tra độc lập. Các task trong cùng batch có thể chạy song song trên `ioPool`.
- `allOf` tạo điểm hợp lưu của batch; kết quả batch chỉ được gom sau khi mọi future trong batch hoàn tất thành công.
- Chuỗi `chain` chuyển sang batch kế tiếp sau khi batch trước hoàn tất. Vì `batchSize=2`, số kiểm tra in-flight do ví dụ tạo ra không vượt quá hai.
- Danh sách rỗng cũng được xử lý: vòng `for` không tạo task nào và future hoàn tất với danh sách rỗng.

Ví dụ này giữ thứ tự kết quả theo thứ tự dòng hàng ban đầu vì các future được lưu theo thứ tự index và gom theo thứ tự danh sách, dù thời điểm hoàn tất có thể khác nhau.

**Giới hạn:** đây là fan-out hữu hạn từ một danh sách đã tải. Nếu danh sách có hàng triệu dòng, tải toàn bộ vào RAM vẫn tốn bộ nhớ; nên đọc theo trang/chunk hoặc stream. Nếu một future con lỗi, batch `allOf` hoàn tất bất thường và các batch sau không được lên lịch qua chuỗi `thenCompose`. Retry, timeout và xử lý từng lỗi cần được thiết kế thêm theo nghiệp vụ.

## 7. Khi nguồn dữ liệu liên tục và số đầu ra vẫn chưa biết

Trong streaming, một sự kiện có thể tạo ra số lượng đầu ra động:

```text
Event A -> 0 child
Event B -> 3 child
Event C -> 120 child
Event D -> 1 child
...
```

Không nên tạo vô hạn future hoặc task ngay khi nhận từng sự kiện mà không có giới hạn. Nếu mỗi sự kiện tạo nhiều con, tốc độ tăng công việc có thể vượt xa tốc độ xử lý downstream.

Reactive Streams cung cấp giao thức demand:

- Subscriber gọi `request(n)` để báo nhu cầu.
- Publisher không được phát vượt quá demand còn lại.
- Toán tử mở rộng cần cân nhắc số phần tử con tạo ra từ mỗi phần tử cha.
- Hàng đợi và số child task đang chạy vẫn cần giới hạn riêng.

Nếu một parent tạo 100 child, một yêu cầu đầu vào không có nghĩa downstream chỉ nhận một phần tử. Adapter/processor phải quản lý số đầu ra, demand còn lại và buffer để không phát vượt hợp đồng.

### Giới hạn fan-out

Một số chiến lược:

| Chiến lược | Cách hoạt động | Khi phù hợp |
| --- | --- | --- |
| Batch theo kích thước | Chỉ tạo tối đa N child mỗi lượt | Nguồn hữu hạn hoặc có thể chia thành chunk |
| Semaphore / concurrency limit | Giới hạn số tác vụ đang chạy | Gọi API, DB hoặc dịch vụ ngoài |
| Bounded queue | Giới hạn số công việc đang chờ | Pipeline bất đồng bộ |
| Demand propagation | Chỉ lấy thêm parent khi downstream còn khả năng | Reactive stream hỗ trợ backpressure |
| Per-key quota | Giới hạn fan-out theo khách hàng hoặc tenant | Tránh một khóa chiếm hết tài nguyên |
| Durable work queue | Lưu công việc chờ vào broker/storage | Tải đột biến và xử lý dài hạn |

**Backpressure và giới hạn concurrency giải quyết hai vấn đề liên quan nhưng khác nhau.** Demand kiểm soát số phần tử được phép truyền; concurrency limit kiểm soát số tác vụ thực sự đang chạy. Một hệ thống có thể cần cả hai.

## 8. Fan-in động: biết khi nào đã đủ kết quả

Một điểm hợp lưu phải biết số kết quả mong đợi hoặc có một quy tắc khác xác định lúc không còn kết quả nào có thể đến.

Các trường hợp:

| Trường hợp | Điều kiện hợp lưu |
| --- | --- |
| Danh sách hữu hạn đã có | Tất cả future tương ứng hoàn tất |
| Task cha mở rộng thành N child | Đã đóng mở rộng và mọi child/hậu duệ bắt buộc đã kết thúc |
| Nguồn phân trang | Không còn trang tiếp theo và mọi trang đã xử lý |
| Stream có window | Watermark/trigger đạt điều kiện đóng window theo hợp đồng |
| Stream không kết thúc | Không có completion toàn cục; chỉ hoàn tất theo event/window/scope |

Đối với phân trang, không thể kết luận hoàn tất chỉ vì trang hiện tại trả về ít bản ghi hơn kích thước trang. Cần dựa vào cursor, token tiếp theo hoặc tín hiệu end-of-input mà API quy định.

Đối với một truy vấn có số trang động, mỗi trang có thể phát hiện cursor tiếp theo và tạo tác vụ đọc trang mới. Scope chỉ đóng khi trang cuối được xác nhận và mọi trang đã tạo đều hoàn tất. Đây là ví dụ điển hình cho việc **task sinh task**.

### Tránh race condition khi đóng scope

Trong runtime đa luồng, có thể xảy ra tình huống:

1. Bộ đếm outstanding đang bằng 1 vì parent là task duy nhất.
2. Parent hoàn tất phần việc và giảm bộ đếm về 0.
3. Scheduler đánh dấu scope hoàn tất.
4. Callback của parent mới đăng ký child task.

Đây là lỗi kết thúc sớm. Cần bảo đảm việc **đăng ký child và đóng khả năng mở rộng** được đồng bộ trong cùng giao thức. Một cách là parent giữ quyền sở hữu scope cho đến khi mọi child đã được đăng ký; sau đó mới đóng expansion và giải phóng lượt đếm của parent. Trong hệ phân tán, cần cơ chế đăng ký/commit trạng thái có tính nhất quán, không dựa vào bộ đếm cục bộ riêng lẻ.

## 9. Lỗi, retry và hủy trong đồ thị động

Khi số lượng task con chưa biết trước, lỗi ở một nhánh có thể xảy ra trong khi nhiều nhánh khác vẫn đang chạy. Runtime cần chính sách rõ:

- **Fail-fast:** lỗi một child làm hủy các child còn lại và đánh dấu scope thất bại.
- **Collect-all:** chờ mọi child kết thúc rồi tổng hợp thành công/thất bại từng phần.
- **Retry:** chạy lại child lỗi theo giới hạn và backoff; phải chống tác dụng phụ trùng.
- **Partial result:** cho phép kết quả một phần nếu nghiệp vụ chấp nhận.
- **Cancel:** truyền tín hiệu hủy đến các task con và tài nguyên đang dùng; không mặc định mọi I/O dừng ngay.

| Vấn đề | Câu hỏi cần trả lời |
| --- | --- |
| Child thất bại | Toàn scope thất bại hay tiếp tục các child khác? |
| Child retry | ID task có ổn định để tránh ghi trùng không? |
| Parent bị hủy | Các child đã tạo có tiếp tục không? |
| Timeout | Hết hạn một child hay toàn bộ scope? |
| Kết quả một phần | Sink có được phép ghi nếu thiếu một số child? |
| Worker chết | Task đang chạy được phục hồi hoặc phát lại từ đâu? |

Nếu child gọi API thanh toán, gửi email hoặc ghi dữ liệu ngoài, retry có thể lặp tác dụng phụ. Cần idempotency key, transaction hoặc đối soát theo hợp đồng của dịch vụ đích.

## 10. Quan sát và chẩn đoán

Khi output cardinality động, chỉ đo thời gian chạy trung bình là chưa đủ. Những chỉ số hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| `children_created_total` | Tổng số task con được sinh |
| `fanout_per_parent` | Phân bố số child trên mỗi parent |
| `outstanding_tasks` | Số task đang chờ hoặc chạy |
| `ready_queue_depth` | Số task đủ điều kiện nhưng chưa được cấp worker |
| `in_flight_tasks` | Số task đang thực thi |
| `scope_completion_time` | Thời gian từ khi mở rộng đến khi scope kết thúc |
| `child_failure_total` | Số task con thất bại |
| `retry_total` | Số lần chạy lại |
| `backpressure_time` | Thời gian upstream bị điều tiết |
| `fan_in_wait_time` | Thời gian điểm hợp lưu chờ child còn lại |

Ví dụ: nếu `fanout_per_parent` tăng đột biến, `ready_queue_depth` và `outstanding_tasks` tăng theo, vấn đề có thể đến từ một loại input sinh quá nhiều công việc. Nếu task con đã hoàn tất nhưng `fan_in_wait_time` vẫn cao, cần kiểm tra child chưa được đăng ký/đánh dấu hoàn tất, callback bị kẹt hoặc scope chưa đóng expansion.

Không nên dùng ID đơn hàng, event ID hoặc task ID làm label metric có cardinality cao. Dùng log/trace để tra cứu từng scope; metric nên dùng nhóm hữu hạn như loại tác vụ, nguồn, tenant tier hoặc trạng thái.

## 11. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Giả định mỗi input tạo một output | Bỏ sót 0 hoặc nhiều nhánh | Xác định cardinality động từ dữ liệu runtime |
| Tạo toàn bộ child cùng lúc | Bùng nổ memory và queue | Batch, concurrency limit, bounded queue |
| Chỉ đợi queue rỗng | Scope có thể vẫn sinh thêm child | Theo dõi expansion closure và outstanding tasks |
| Đánh dấu parent hoàn tất quá sớm | Pipeline kết thúc trước hậu duệ | Dùng task group/scope và quy tắc đăng ký child |
| Không xử lý trường hợp 0 child | Fan-in chờ mãi | Hoàn tất scope ngay khi expansion đóng và outstanding bằng 0 |
| Dùng `allOf` cho danh sách không giới hạn | Không thể biết toàn bộ future và có thể tốn bộ nhớ | Xử lý theo batch hoặc stream |
| Retry không idempotent | Tác dụng phụ trùng | Idempotency key/transaction/đối soát |
| Không phân biệt lỗi với filter-out | Mất thông tin sự cố | Phân loại rejected, failed và cancelled riêng |

## 12. Bài tập áp dụng

### Bài 1 — Mở rộng theo dữ liệu

Một file có số dòng chưa biết. Mỗi dòng hợp lệ tạo một tác vụ kiểm tra. Có thể xác định số task trước khi đọc file không?

**Gợi ý:** Không, trừ khi có metadata đáng tin cậy cung cấp số dòng. Scheduler tạo task theo dữ liệu đọc được và cần giới hạn số tác vụ đang chờ/chạy.

### Bài 2 — Fan-out bằng 0

Một task cha kiểm tra đơn hàng và phát hiện không có dòng hàng. Điều kiện nào cho phép scope hoàn tất?

**Gợi ý:** Parent đã đóng expansion và không có child/hậu duệ outstanding. Khi đó fan-in có thể trả danh sách kết quả rỗng hoặc kết quả mặc định theo hợp đồng.

### Bài 3 — Queue rỗng

Queue READY hiện tại rỗng nhưng một task RUNNING có thể phát hiện 5 trang tiếp theo. Pipeline đã hoàn tất chưa?

**Gợi ý:** Chưa. Task RUNNING vẫn có thể tạo công việc mới; cần chờ task hoàn tất và đóng scope.

### Bài 4 — Giới hạn đồng thời

Một đơn có 10.000 dòng hàng; hệ thống chỉ cho phép tối đa 40 lời gọi tồn kho đồng thời. Nên điều phối thế nào?

**Gợi ý:** Chia theo batch tối đa 40 hoặc dùng semaphore/worker pool có giới hạn; chỉ cấp batch tiếp theo khi có slot. Không tạo 10.000 tác vụ I/O đang chờ nếu không cần.

### Bài 5 — Một child lỗi

Trong 20 child, 19 child thành công và 1 child timeout. Có nên ghi kết quả đơn hàng không?

**Gợi ý:** Phụ thuộc hợp đồng nghiệp vụ. Nếu mọi dòng đều bắt buộc phải kiểm tra, scope phải retry hoặc thất bại. Nếu cho phép kết quả một phần, phải ghi rõ trạng thái thiếu và không đánh dấu toàn bộ thành công.

## 13. Checklist thiết kế điều phối động

Trước khi triển khai, hãy xác định:

1. **Cardinality:** mỗi input có thể tạo 0, 1 hay N output? N biết được ở bước nào?
2. **Expansion boundary:** khi nào task cha chắc chắn không tạo thêm child?
3. **Task scope:** child và hậu duệ được nhóm theo event, request, batch hay workflow?
4. **Fan-in rule:** cần tất cả kết quả, một kết quả đầu tiên, quorum hay kết quả một phần?
5. **Resource limit:** giới hạn child đang chạy, hàng đợi và số lần gọi dịch vụ ngoài là bao nhiêu?
6. **Backpressure:** upstream được yêu cầu giảm tốc hoặc dừng nhận thêm dữ liệu thế nào?
7. **Completion:** điều kiện hoàn tất scope có tính cả task đang chạy, callback và thông điệp in-flight không?
8. **Failure:** retry, timeout, cancellation và idempotency được xử lý ra sao?
9. **Recovery:** nếu worker chết, task và trạng thái mở rộng được khôi phục thế nào?
10. **Observability:** có thể thấy fan-out size, outstanding tasks, queue depth và thời gian chờ fan-in không?

## 14. Tổng kết

Khi chưa biết trước số lượng đầu ra, scheduler không thể chỉ dựa vào một repetition vector hoặc lịch tĩnh. Nó phải **mở rộng đồ thị trong lúc chạy**, tạo và đăng ký task con, giới hạn fan-out, theo dõi hậu duệ và hợp nhất kết quả theo điều kiện đã định nghĩa.

Hai điểm đặc biệt quan trọng là **đóng khả năng mở rộng** và **đếm toàn bộ công việc còn outstanding**. Queue rỗng hoặc parent task hoàn tất chưa đủ để kết luận scope đã kết thúc. Với luồng dài hạn, completion cần được xác định theo event, window hoặc scope; với nguồn hữu hạn, chỉ hoàn tất khi mọi đầu vào, task con và đầu ra bắt buộc đã kết thúc theo hợp đồng.

Kết hợp điều phối động với backpressure, giới hạn concurrency, retry an toàn và quan sát tốt giúp pipeline xử lý được dữ liệu có cấu trúc thay đổi mà vẫn kiểm soát tài nguyên và giữ tính đúng đắn.

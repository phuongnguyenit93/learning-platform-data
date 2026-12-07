# Đồng bộ các nhánh có tốc độ hoặc tiến độ khác nhau

Trong một đồ thị dataflow, một nguồn thường được chia thành nhiều nhánh để xử lý song song. Mỗi nhánh có thể gọi dịch vụ khác nhau, đọc partition riêng, thực hiện phép biến đổi riêng hoặc duy trì state riêng. Khi các nhánh gặp nhau tại một operator fan-in, tốc độ và tiến độ của chúng có thể khác nhau đáng kể. Nhánh A có thể xử lý hàng nghìn event mỗi giây trong khi nhánh B chờ I/O; một partition có thể đã tiến tới event time 10:10 trong khi partition khác mới tới 10:04.

**Đồng bộ các nhánh** là xác định khi nào và theo quy tắc nào kết quả từ nhiều input được phép kết hợp, phát ra hoặc checkpoint. Có bài toán cần đợi tất cả nhánh tới cùng một ranh giới; có bài toán chỉ cần ghép các event cùng key/window; có bài toán chấp nhận giá trị mới nhất của từng nhánh. Việc chọn sai semantics có thể làm mất dữ liệu, ghép nhầm phiên bản, giữ buffer vô hạn hoặc khiến toàn pipeline bị chậm theo nhánh chậm nhất.

Bài thuộc chương **Thực thi phân tán** của module DATAFLOW_PROGRAMMING. Nội dung trình bày fan-in, barrier, checkpoint alignment, watermark alignment, backpressure, buffering, progress tracking, nhánh chậm hoặc idle, timeout và cách minh họa bằng Java 17, CompletableFuture cùng Reactor.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao các nhánh trong cùng một graph có thể tiến triển với tốc độ khác nhau.
2. Phân biệt đồng bộ theo barrier, theo key/window, theo phiên bản mới nhất và theo quorum.
3. Chọn semantics fan-in phù hợp với yêu cầu nghiệp vụ.
4. Giải thích cách nhánh nhanh bị buffer khi phải chờ nhánh chậm.
5. Phân biệt checkpoint barrier với event-time watermark.
6. Mô tả checkpoint alignment và tác động của unaligned checkpoint.
7. Sử dụng backpressure, bounded buffer và giới hạn concurrency để kiểm soát skew.
8. Theo dõi progress của từng input bằng offset, sequence, watermark hoặc epoch.
9. Xử lý nhánh idle, timeout, failure, retry và late data.
10. Viết ví dụ Java 17 và Reactor để minh họa các kiểu fan-in khác nhau.

## 2. Vì sao các nhánh có tiến độ khác nhau?

Sau một thao tác fan-out, các nhánh có thể khác nhau về:

- **Tốc độ xử lý:** số event mỗi giây, CPU hoặc throughput của operator.
- **Độ trễ I/O:** một nhánh gọi database/API hoặc chờ broker lâu hơn.
- **Khối lượng:** số event phân bổ cho mỗi partition không đồng đều.
- **Skew theo key:** một key nóng chiếm nhiều tài nguyên hơn các key khác.
- **Backpressure:** downstream yêu cầu ít dữ liệu hơn khiến upstream giảm tốc.
- **Lỗi và retry:** một nhánh có thể phải thử lại, trong khi nhánh khác tiếp tục.
- **Watermark:** timestamp của event hoặc tiến độ event-time giữa các input khác nhau.
- **Tài nguyên:** worker, network, disk và state store có tải khác nhau.

~~~mermaid
flowchart LR
    S["Source"] --> F["Fan-out"]
    F --> A["Branch A<br/>fast"]
    F --> B["Branch B<br/>slow I/O"]
    F --> C["Branch C<br/>skewed keys"]
    A --> J["Fan-in"]
    B --> J
    C --> J
    J --> O["Combined output"]
~~~

Giả sử A xử lý 1.000 event/giây, B xử lý 100 event/giây và C xử lý 500 event/giây. Nếu fan-in yêu cầu một kết quả từ cả ba nhánh cho cùng một batch, B quyết định tốc độ phát kết quả. Trong lúc chờ B, dữ liệu từ A và C có thể tích lũy trong buffer.

Đây không nhất thiết là lỗi. Nó là hệ quả của semantics đồng bộ đã chọn. Vấn đề xuất hiện khi buffer không có giới hạn, không có chính sách timeout hoặc pipeline không quan sát được nhánh nào đang chậm.

## 3. Chọn semantics fan-in trước khi chọn cơ chế đồng bộ

Không phải mọi fan-in đều cần đợi mọi nhánh. Hãy xác định output có ý nghĩa gì.

| Kiểu fan-in | Quy tắc | Ví dụ |
| --- | --- | --- |
| **Strict barrier / all-of** | Chờ mọi input bắt buộc tới cùng ranh giới | Chốt batch sau khi đủ ba nguồn |
| **Keyed join** | Ghép record cùng key và điều kiện tương quan | Ghép order với payment theo orderId |
| **Window join** | Ghép event thuộc cùng window hoặc khoảng thời gian | Ghép click và impression trong 5 phút |
| **Latest-value** | Phát snapshot từ giá trị mới nhất của từng nhánh | Dashboard trạng thái nhiều dịch vụ |
| **Quorum** | Chờ số lượng input tối thiểu | Đọc từ 3 replica, chờ 2 phản hồi |
| **Merge / interleave** | Phát từng event khi nhánh nào có dữ liệu | Hợp nhất log từ nhiều nguồn |

### 3.1. Strict barrier

Một barrier tạo ranh giới chung. Kết quả của epoch hoặc batch chỉ được phát khi mọi nhánh bắt buộc đã tới barrier đó.

Phù hợp khi các nhánh tạo ra các phần của cùng một kết quả nhất quán. Ví dụ báo cáo ngày cần cả dữ liệu đơn hàng, thanh toán và hoàn tiền của cùng snapshot.

Nhược điểm là nhánh nhanh phải chờ nhánh chậm. Nếu một nhánh không bao giờ tới barrier, pipeline không thể hoàn tất epoch.

### 3.2. Keyed join và window join

Keyed join không nhất thiết đợi toàn bộ nhánh kết thúc. Nó đợi các record có cùng key hoặc cùng điều kiện ghép xuất hiện.

Ví dụ, OrderCreated với orderId O-7 có thể được ghép với PaymentConfirmed có orderId O-7. Nếu payment đến chậm, state của order phải được giữ cho đến khi ghép được hoặc hết timeout.

Window join ghép các event theo khoảng thời gian. Cần quy định event time, watermark, allowed lateness và cleanup state.

### 3.3. Latest-value

Với dashboard, có thể không cần mọi nhánh đại diện cho cùng một thời điểm chính xác. Hệ thống chỉ cần trạng thái mới nhất đã biết của mỗi dịch vụ.

Semantics này có thể phát snapshot khi bất kỳ nhánh nào cập nhật, nhưng kết quả có thể chứa giá trị ở các thời điểm khác nhau. Output nên kèm timestamp/version của từng nhánh để người dùng hiểu độ mới của dữ liệu.

### 3.4. Quorum

Quorum cho phép tiếp tục khi đủ số phản hồi tối thiểu, ví dụ 2 trong 3 replica. Các nhánh còn lại có thể bị bỏ qua hoặc được thu nhận muộn để cập nhật kết quả.

Quorum phù hợp với dữ liệu có bản sao hoặc nguồn dự phòng. Không nên dùng cho nhánh bắt buộc theo nghiệp vụ, chẳng hạn audit bắt buộc hoặc xác nhận thanh toán.

## 4. Theo dõi tiến độ riêng của từng input

Để đồng bộ chính xác, coordinator cần biết mỗi nhánh đã tới đâu. Một progress record có thể chứa:

- inputId: định danh nhánh hoặc partition.
- epoch: batch/checkpoint epoch hiện tại.
- offset: vị trí đã đọc hoặc xác nhận.
- sequence: số thứ tự cuối đã áp dụng.
- watermark: tiến độ event time.
- lastActivity: lần cuối nhánh phát tín hiệu tiến độ.
- status: active, idle, failed hoặc completed.

~~~mermaid
flowchart TD
    A["Input A progress"] --> C["Coordinator"]
    B["Input B progress"] --> C
    D["Input C progress"] --> C
    C --> E{"All required inputs<br/>reached target epoch?"}
    E -->|"No"| W["Wait / buffer / apply policy"]
    W --> C
    E -->|"Yes"| F["Release barrier"]
~~~

Một progress vector có thể được biểu diễn như:

~~~text
epoch = 12
A: offset=8400, watermark=10:10:00, status=ACTIVE
B: offset=2100, watermark=10:07:00, status=ACTIVE
C: offset=3900, watermark=10:10:00, status=ACTIVE
~~~

Nếu cần watermark alignment, tiến độ tổng thể thường bị giới hạn bởi input active có watermark thấp nhất. Nếu cần checkpoint barrier, coordinator theo dõi barrier của từng input thay vì chỉ so sánh timestamp.

Không nên dùng một trường lastUpdated duy nhất để đại diện mọi loại tiến độ. Offset, sequence, watermark và checkpoint epoch có ý nghĩa khác nhau.

## 5. Barrier và checkpoint alignment

Checkpoint barrier đánh dấu ranh giới snapshot trong luồng dữ liệu. Với operator có nhiều input, barrier từ các input phải được phối hợp để snapshot state nhất quán.

### 5.1. Aligned checkpoint

Trong mô hình aligned checkpoint phổ biến:

1. Operator nhận barrier epoch N từ một input.
2. Operator chụp hoặc đánh dấu input đó đã tới barrier N.
3. Input đã tới barrier có thể bị tạm chặn tại operator.
4. Các input còn lại tiếp tục chạy cho tới khi barrier N của chúng tới.
5. Khi tất cả input đã tới cùng barrier, operator snapshot state.
6. Operator phát barrier xuống downstream và tiếp tục xử lý.

~~~mermaid
sequenceDiagram
    participant A as Fast input A
    participant B as Slow input B
    participant J as Two-input operator
    participant S as Snapshot store
    A->>J: Records before barrier N
    A->>J: Barrier N
    Note over J: Hold input A after barrier
    B->>J: More records before barrier N
    B->>J: Barrier N
    J->>S: Snapshot operator state
    J->>A: Release input A
    J->>B: Release input B
    J->>J: Forward barrier N
~~~

Trong thời gian chờ input chậm, dữ liệu từ input nhanh có thể phải chờ ở channel hoặc buffer. Thời gian chờ này được gọi là alignment delay.

### 5.2. Unaligned checkpoint

Một số runtime hỗ trợ unaligned checkpoint để giảm thời gian chờ alignment khi có backpressure hoặc input lệch nhiều. Thay vì đợi mọi channel tới cùng barrier trước khi snapshot, runtime ghi nhận cả dữ liệu đang in-flight trong channel/buffer cùng state cần thiết.

Ưu điểm:
- Có thể giảm thời gian checkpoint bị kéo dài bởi nhánh chậm.
- Hữu ích khi channel có nhiều dữ liệu đang chờ.

Đổi lại:
- Checkpoint có thể lớn hơn vì phải lưu cả in-flight data.
- Restore phức tạp hơn và phụ thuộc semantics của runtime.
- Không phải mọi engine hoặc operator đều hỗ trợ cùng cách thức.

Aligned và unaligned là hai chiến lược checkpoint nhất quán; lựa chọn phụ thuộc runtime, tải và chi phí lưu trữ.

### 5.3. Checkpoint barrier không phải watermark

- **Checkpoint barrier** đánh dấu ranh giới nhất quán của trạng thái và vị trí xử lý.
- **Watermark** biểu diễn tiến độ event time và giúp quyết định khi nào window đủ điều kiện phát kết quả hoặc cleanup.

Một input có thể đã nhận checkpoint barrier N nhưng watermark của nó vẫn thấp. Ngược lại, watermark có thể tiến cao trong khi checkpoint barrier chưa tới. Không dùng một loại tín hiệu thay cho loại còn lại.

## 6. Watermark alignment giữa các nhánh

Với operator xử lý event time từ nhiều input, mỗi input có thể phát watermark khác nhau. Nếu một nhánh đã tới 10:10 nhưng nhánh khác mới tới 10:04, operator thường không thể khẳng định dữ liệu trước 10:10 đã đầy đủ trên tất cả input.

Với nhiều input active, watermark downstream thường được tính từ watermark nhỏ nhất:

\[
W_{out} = \min(W_1, W_2, \ldots, W_n)
\]

Đây là quy tắc phổ biến của multi-input event-time operator; chi tiết xử lý idle input, alignment và watermark status phụ thuộc framework.

~~~mermaid
flowchart LR
    A["Input A<br/>W=10:10"] --> M["Multi-input operator"]
    B["Input B<br/>W=10:04"] --> M
    C["Input C<br/>W=10:08"] --> M
    M --> O["Output watermark<br/>10:04"]
~~~

### 6.1. Tác động của nhánh chậm

Nếu input B watermark đứng ở 10:04:
- Window kết thúc 10:05 có thể chưa được on-time firing.
- Cleanup event-time có thể chưa chạy.
- State window tiếp tục được giữ.
- Buffer hoặc state có thể tăng nếu các nhánh khác tiếp tục phát dữ liệu.

Đây là hệ quả bảo vệ tính đầy đủ theo event time. Đẩy watermark downstream vượt qua nhánh chậm có thể khiến event hợp lệ đến sau bị xem là late hoặc bị bỏ.

### 6.2. Idle input

Một input không có event trong một khoảng thời gian có thể là:
- Thực sự không có dữ liệu.
- Tạm thời idle.
- Bị lỗi hoặc mất kết nối.
- Bị kẹt do backlog hoặc partition không tiến triển.

Nếu runtime cho phép đánh dấu input/partition idle, watermark tổng hợp có thể bỏ qua input đó cho tới khi nó hoạt động lại. Cần dùng idle timeout và cơ chế khôi phục phù hợp; đánh dấu nhầm input còn dữ liệu là idle có thể làm watermark tiến quá sớm.

### 6.3. Watermark alignment và giới hạn tốc độ nhánh nhanh

Một số stream runtime hỗ trợ watermark alignment: điều tiết input nhanh để watermark của các input không cách nhau quá xa. Điều này giúp hạn chế lượng dữ liệu phải buffer ở nhánh nhanh.

Cần phân biệt:
- **Watermark alignment:** điều tiết tiến độ event time giữa các source/input.
- **Backpressure:** điều tiết demand hoặc tốc độ truyền dữ liệu nói chung.
- **Checkpoint alignment:** phối hợp barrier để snapshot nhất quán.

Chúng có liên quan nhưng phục vụ ba mục tiêu khác nhau.

## 7. Backpressure và buffer khi chờ nhánh chậm

Khi fan-in cần chờ nhánh chậm, nhánh nhanh có thể tiếp tục phát dữ liệu. Nếu không giới hạn, buffer tăng theo thời gian và có thể gây cạn bộ nhớ.

### 7.1. Các chiến lược điều tiết

| Chiến lược | Hành vi | Khi phù hợp |
| --- | --- | --- |
| Backpressure upstream | Yêu cầu nhánh nhanh giảm tốc | Nguồn có thể tôn trọng demand |
| Bounded buffer | Giới hạn số record/byte được giữ | Cần kiểm soát RAM |
| Spill to disk | Ghi phần dữ liệu chờ ra storage | Cần giữ dữ liệu nhưng RAM hạn chế |
| Drop/coalesce | Bỏ hoặc gộp dữ liệu theo policy | Telemetry/snapshot cho phép mất trung gian |
| Pause/resume source | Tạm dừng poll hoặc subscription | Broker/API hỗ trợ điều khiển |
| Scale slow branch | Tăng worker/concurrency trong giới hạn | Nhánh chậm do thiếu tài nguyên |

Không phải nguồn nào cũng hỗ trợ backpressure. Một thiết bị hoặc webhook có thể tiếp tục gửi dữ liệu dù downstream đã yêu cầu dừng. Khi đó cần durable queue, admission control, rate limit hoặc chính sách overflow.

### 7.2. Giới hạn buffer theo byte và thời gian

Chỉ giới hạn số record có thể không đủ nếu kích thước record biến động. Cần cân nhắc:
- Maximum record count.
- Maximum buffered bytes.
- Maximum age của record đang chờ.
- Maximum skew giữa tiến độ các input.
- Timeout của barrier hoặc join state.

Nếu buffer đầy, phải có hành vi rõ ràng: pause upstream, spill, reject, drop hoặc fail pipeline. Không nên để mặc định cấp phát bộ nhớ cho tới khi process OOM.

### 7.3. Backpressure có thể truyền ngược toàn graph

Nếu sink chậm, demand giảm tại fan-in, rồi lan ngược tới operator upstream. Một nhánh có thể làm chậm các nhánh khác nếu chúng dùng chung source hoặc scheduler.

Cần quan sát vị trí đầu tiên bắt đầu tăng queue. Chỉ scale nhánh cuối không giải quyết được nếu bottleneck nằm ở nguồn, network, partition skew hoặc state store.

## 8. Xử lý nhánh chậm, idle, lỗi và timeout

Một coordinator cần chính sách riêng cho từng trạng thái nhánh.

| Trạng thái | Dấu hiệu | Chính sách có thể dùng |
| --- | --- | --- |
| Slow | Vẫn tiến triển nhưng chậm | Backpressure, scale, tăng timeout có kiểm soát |
| Idle | Không có event nhưng vẫn khỏe | Mark idle nếu semantics cho phép |
| Stalled | Không tiến độ dù có dữ liệu | Alert, restart, replay hoặc fail epoch |
| Failed | Báo lỗi terminal | Fail-fast, retry, fallback hoặc branch isolation |
| Completed | Nguồn hữu hạn đã kết thúc | Đóng input và xử lý phần dữ liệu còn lại |
| Timed out | Không đạt barrier/join deadline | Abort epoch, partial result hoặc chuyển trạng thái lỗi |

### 8.1. Timeout không đồng nghĩa với hoàn tất

Nếu barrier chờ B quá 30 giây, coordinator có thể:
- Hủy epoch và thử lại.
- Khởi động lại nhánh B từ checkpoint.
- Phát partial result nếu nghiệp vụ cho phép.
- Đánh dấu graph failed và thực hiện cleanup.

Không nên tự động bỏ nhánh B rồi tuyên bố kết quả đầy đủ nếu hợp đồng yêu cầu tất cả input.

### 8.2. Retry cần giữ đúng epoch và idempotency

Khi retry nhánh chậm, phải xác định:
- Nhánh tiếp tục từ offset nào?
- Event đã commit ở sink chưa?
- Barrier/checkpoint epoch nào đang được khôi phục?
- Có thể phát lại record đã xử lý không?
- Join state đã lưu record từ nhánh nhanh chưa?

Dùng event ID, idempotency key, transaction hoặc sink có version để tránh side effect trùng. Không trộn record của epoch cũ và epoch mới nếu chưa có quy tắc commit rõ ràng.

## 9. Ghép các nhánh theo key và window

Với join theo key, state cần lưu record đã đến từ mỗi input. Khi đủ thành phần, operator phát kết quả và xóa join state theo lifecycle.

Ví dụ:

~~~text
order branch:   O-17 created
payment branch: O-17 confirmed
shipping branch: O-17 dispatched
                         |
                         v
                complete order view
~~~

Nếu payment đến chậm, order record phải được giữ. Nếu shipping không đến, join state cần timeout hoặc allowed lateness. Nếu cùng event đến lại, dedup theo event ID trước khi cập nhật join state.

### 9.1. Join state và cleanup

Join state có thể được quản lý theo:
- Key và window.
- Deadline chờ thành phần còn thiếu.
- Số input đã nhận.
- Version của từng input.
- Event ID đã thấy để dedup.

Khi join hoàn tất, không phải lúc nào cũng xóa ngay: có thể cần giữ state để nhận correction hoặc chống duplicate trong replay window. Cleanup phải theo hợp đồng nghiệp vụ và retention.

### 9.2. Partial result

Nếu output có thể thiếu một nhánh, cần biểu diễn rõ trạng thái:
- COMPLETE: đủ input bắt buộc.
- PARTIAL: thiếu input tùy chọn hoặc hết deadline.
- FAILED: không thể tạo kết quả theo policy.
- PENDING: vẫn chờ input.

Đừng biểu diễn giá trị thiếu bằng 0 hoặc chuỗi rỗng nếu điều đó có thể bị hiểu nhầm là một kết quả thực tế.

## 10. Java 17: chờ tất cả nhánh bằng CompletableFuture

Với một batch hữu hạn, CompletableFuture.allOf có thể làm barrier đơn giản: chỉ tạo kết quả tổng hợp sau khi tất cả future bắt buộc hoàn tất.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class BranchBarrierExample {
    record BranchResult(String branch, long count) {}
    record CombinedResult(long orders, long payments, long refunds) {}

    static BranchResult process(
            String branch,
            long count,
            long delayMillis) {
        try {
            Thread.sleep(delayMillis);
            return new BranchResult(branch, count);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new CompletionException(ex);
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(3);

        CompletableFuture<BranchResult> orders =
            CompletableFuture.supplyAsync(
                () -> process("orders", 120, 100), executor);

        CompletableFuture<BranchResult> payments =
            CompletableFuture.supplyAsync(
                () -> process("payments", 115, 700), executor);

        CompletableFuture<BranchResult> refunds =
            CompletableFuture.supplyAsync(
                () -> process("refunds", 5, 250), executor);

        CompletableFuture<Void> barrier =
            CompletableFuture.allOf(orders, payments, refunds);

        CompletableFuture<CombinedResult> combined = barrier.thenApply(ignored ->
            new CombinedResult(
                orders.join().count(),
                payments.join().count(),
                refunds.join().count()
            )
        );

        try {
            CombinedResult result = combined.get(2, TimeUnit.SECONDS);
            System.out.println(result);
        } catch (TimeoutException timeout) {
            orders.cancel(true);
            payments.cancel(true);
            refunds.cancel(true);
            throw timeout;
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(2, TimeUnit.SECONDS);
        }
    }
}
~~~

Trong ví dụ, nhánh payments chậm hơn. Barrier chỉ hoàn tất khi cả ba future hoàn tất; sau đó mới tạo CombinedResult.

### 10.1. Giới hạn của allOf

- allOf không đồng bộ record liên tục; nó chờ các future đại diện cho công việc hữu hạn.
- Một future lỗi khiến barrier hoàn tất exceptional; cần định nghĩa fail-fast hoặc xử lý lỗi từng nhánh.
- allOf không tự hủy các future còn lại khi một nhánh lỗi.
- cancel(true) của CompletableFuture không bảo đảm interrupt computation đang chạy. Tác vụ cần hợp tác với interruption hoặc cancellation token.
- Timeout của get chỉ giới hạn thời gian chờ caller; nó không tự dừng toàn bộ công việc nền.

Với stream liên tục, cần operator fan-in, watermark hoặc barrier protocol của runtime thay vì giữ một future cho mỗi event mãi mãi.

## 11. Reactor: merge, zip và combineLatest có semantics khác nhau

Reactor cung cấp nhiều cách ghép publisher. Chúng không thể thay thế nhau tùy ý.

~~~java
import reactor.core.publisher.Flux;
import java.time.Duration;

public class ReactorFanInExample {
    public static void main(String[] args) {
        Flux<Long> fast = Flux.interval(Duration.ofMillis(100)).take(5);
        Flux<Long> slow = Flux.interval(Duration.ofMillis(300)).take(3);

        System.out.println("MERGE");
        Flux.merge(
            fast.map(value -> "fast:" + value),
            slow.map(value -> "slow:" + value)
        ).doOnNext(System.out::println).blockLast();

        Flux<Long> fastForZip =
            Flux.interval(Duration.ofMillis(100)).take(5);
        Flux<Long> slowForZip =
            Flux.interval(Duration.ofMillis(300)).take(3);

        System.out.println("ZIP");
        Flux.zip(fastForZip, slowForZip,
            (left, right) -> "pair=" + left + "," + right
        ).doOnNext(System.out::println).blockLast();
    }
}
~~~

- merge phát các phần tử khi chúng đến từ bất kỳ nhánh nào; không ghép theo cặp tương ứng.
- zip đợi một phần tử từ mỗi input để tạo một tuple theo vị trí. Nhánh nhanh có thể phải chờ phần tử tương ứng từ nhánh chậm. zip không ghép theo business key; nếu một input bị filter hoặc thiếu record, các phần tử cùng vị trí có thể không còn tương ứng. Khi một input hoàn tất, zip cũng hoàn tất và các phần tử chưa ghép của input còn lại không tạo thêm tuple.
- combineLatest đợi mỗi input phát ít nhất một phần tử, sau đó phát kết hợp các giá trị mới nhất mỗi khi một input thay đổi.

zip phù hợp khi phần tử thứ n của các nhánh có quan hệ với nhau. Nếu cần ghép theo orderId hoặc customerId, hãy dùng keyed join. merge phù hợp khi chỉ cần hợp nhất event độc lập. combineLatest phù hợp với snapshot trạng thái mới nhất, nhưng output có thể kết hợp các giá trị được tạo ở những thời điểm khác nhau.

### 11.1. Buffer và demand

Các operator fan-in phải quản lý demand và dữ liệu chờ. Khi một nhánh chậm, các nhánh nhanh có thể có phần tử đang được prefetch/buffer. Reactive Streams hỗ trợ backpressure, nhưng adapter tới nguồn ngoài vẫn cần cấu hình pause/resume, poll limit hoặc queue bền vững.

Không nên gọi collectList trên một stream không giới hạn chỉ để đợi mọi nhánh hoàn tất. Một nguồn không kết thúc sẽ khiến list tiếp tục tăng và không bao giờ phát kết quả cuối.

## 12. Tính nhất quán của kết quả khi các nhánh ở thời điểm khác nhau

Một output fan-in nên xác định rõ nó đại diện cho:
- Cùng một checkpoint epoch.
- Cùng một event-time window.
- Cùng một business version.
- Giá trị mới nhất hiện có của từng input.
- Một tập phản hồi đạt quorum.

Nếu không xác định ranh giới, output có thể ghép dữ liệu trước và sau một thay đổi quan trọng.

Ví dụ, nhánh inventory báo 5 sản phẩm còn hàng ở version 12; nhánh pricing báo giá mới ở version 13. Nếu kết quả cần cùng snapshot version, phải chờ hoặc đọc lại một nhánh để hai phần cùng version. Nếu chỉ cần dashboard gần nhất, có thể chấp nhận lệch version nhưng phải đính kèm metadata.

### 12.1. Snapshot consistency và barrier

Barrier checkpoint cung cấp ranh giới nhất quán theo cơ chế snapshot của runtime. Nó không tự đảm bảo các hệ thống ngoài tham gia giao dịch đã commit đồng bộ. Nếu một nhánh gọi API bên ngoài, cần transaction, outbox, idempotency hoặc giao thức commit tương ứng để đảm bảo kết quả phục hồi đúng.

### 12.2. Không dùng timestamp đơn lẻ làm version toàn cục

Đồng hồ các máy có thể lệch. Timestamp có thể trùng hoặc đến muộn. Nếu cần xác định cùng một epoch, hãy dùng checkpoint ID, source offset, sequence hoặc version do hệ thống có thẩm quyền cấp. Event time vẫn cần cho windowing nhưng không thay thế version của snapshot.

## 13. Đo lường skew và bottleneck

Nên theo dõi riêng từng input và fan-in operator.

| Metric | Ý nghĩa |
| --- | --- |
| Per-input throughput | Tốc độ record/byte của từng nhánh |
| Per-input lag | Độ trễ hoặc offset lag của từng nhánh |
| Watermark per input | Tiến độ event time của mỗi nhánh |
| Checkpoint alignment duration | Thời gian chờ barrier của input chậm |
| In-flight records/bytes | Dữ liệu đang chờ tại fan-in |
| Buffer utilization | Tỷ lệ sử dụng buffer |
| Backpressure time | Thời gian operator bị hạn chế bởi downstream |
| Join state size | State đang chờ record từ nhánh khác |
| Idle/stalled duration | Thời gian nhánh không tiến triển |
| Timeout/failure count | Số lần barrier/join không hoàn tất |

### 13.1. Phân biệt slow với stalled

Một nhánh có throughput thấp nhưng ổn định có thể chỉ là slow. Một nhánh có backlog tăng và progress không đổi có thể bị stalled. Hãy quan sát cả tốc độ, lag, watermark, offset và thời gian hoạt động; một metric đơn lẻ không đủ kết luận.

### 13.2. Xác định bottleneck đầu tiên

Khi output chậm:
1. So sánh throughput và progress của từng input.
2. Xem buffer có tăng ở fan-in hay đã tăng từ upstream.
3. Kiểm tra CPU, I/O, network và state store của nhánh chậm.
4. Kiểm tra key skew và phân phối partition.
5. Xác định backpressure bắt đầu tại operator nào.
6. Chọn scale, rebalance, rate limit hoặc policy partial output dựa trên nguyên nhân.

## 14. Lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Fan-in chờ mãi | Một input không tới barrier hoặc không kết thúc | Timeout, health check, retry hoặc fail epoch |
| Buffer tăng liên tục | Nhánh nhanh chạy tiếp trong khi nhánh chậm bị kẹt | Backpressure, bounded buffer, spill hoặc pause source |
| Window không phát kết quả | Watermark input chậm giữ watermark đầu ra | Điều tra idle partition và watermark lag |
| Checkpoint kéo dài | Barrier alignment chờ input chậm | Tối ưu bottleneck hoặc cân nhắc unaligned checkpoint |
| Ghép sai record | Dùng merge khi cần keyed join/zip | Chọn semantics fan-in đúng |
| Snapshot trộn version | Các nhánh không cùng epoch | Barrier, version guard hoặc reread |
| Quorum bỏ nhánh bắt buộc | Dùng quorum sai với hợp đồng nghiệp vụ | Phân loại required/optional input |
| Retry gây kết quả trùng | Sink không idempotent | Event ID, transaction hoặc idempotency key |
| Mark idle quá sớm | Nhánh im lặng bị loại khỏi watermark calculation | Idle timeout và resume policy phù hợp |
| Bộ nhớ tăng do collectList | Thu thập stream không giới hạn | Window, bounded buffer hoặc aggregate gia tăng |

## 15. Bài tập thực hành

Một pipeline đối soát đơn hàng có ba nhánh:

- orders: phát event đơn hàng.
- payments: xác nhận thanh toán.
- inventory: xác nhận giữ hàng.

Ba nhánh được ghép theo orderId. Nhánh orders xử lý nhanh nhất, payments chậm hơn do gọi dịch vụ ngoài; inventory thỉnh thoảng idle.

Yêu cầu:

1. Xác định vì sao merge không đủ để tạo một trạng thái đơn hàng hoàn chỉnh.
2. Chọn semantics fan-in để ghép đúng ba event cùng orderId.
3. Thiết kế timeout nếu payment không tới trong 30 giây.
4. Nêu cách biểu diễn trạng thái PENDING, COMPLETE, PARTIAL và FAILED.
5. Nếu inventory idle, giải thích vì sao không thể tự động coi nhánh đó đã xác nhận giữ hàng.
6. Mô tả cách bounded buffer/backpressure ngăn orders tiếp tục tích lũy vô hạn.
7. Nếu checkpoint barrier từ orders tới trước payments, mô tả aligned checkpoint chờ ra sao.
8. Nếu watermark payments chậm hơn hai nhánh còn lại, watermark downstream thay đổi thế nào?
9. Đề xuất metric để phân biệt payments chậm với payments bị stalled.
10. Viết một ví dụ dùng CompletableFuture để chờ ba nhánh và một ví dụ Reactor để phân biệt merge với zip.

### Gợi ý đối chiếu

- Dùng keyed join theo orderId; merge chỉ interleave event và không ghép record cùng đơn.
- Giữ join state cho tới khi đủ ba event hoặc deadline 30 giây.
- Khi timeout, phát trạng thái partial/pending theo policy hoặc fail đơn; không tự coi payment/inventory là thành công.
- Input idle không đồng nghĩa input đã hoàn tất hoặc xác nhận nghiệp vụ.
- Giới hạn queue theo record/byte và truyền backpressure nếu source hỗ trợ; nếu không, dùng durable queue/admission control.
- Aligned checkpoint giữ input đã nhận barrier tại ranh giới và chờ input còn lại.
- Với input active, watermark output thường bị giới hạn bởi watermark nhỏ nhất; nhánh idle chỉ được bỏ qua nếu runtime xác nhận idle theo policy.
- Theo dõi throughput, lag, watermark, offset progress, idle duration và buffer utilization.
- CompletableFuture allOf phù hợp batch hữu hạn; Reactor merge/zip/combineLatest có semantics khác nhau.

## 16. Ghi nhớ

- Fan-in cần semantics rõ ràng: all-of, keyed/window join, latest-value, quorum hay merge.
- Nhánh nhanh có thể phải buffer trong khi chờ nhánh chậm; buffer cần giới hạn và chính sách overflow.
- Checkpoint barrier phối hợp snapshot nhất quán; watermark theo dõi tiến độ event time.
- Aligned checkpoint chờ barrier từ mọi input; unaligned checkpoint có thể lưu cả dữ liệu in-flight.
- Watermark đầu ra của multi-input operator thường bị giới hạn bởi input active chậm nhất.
- Idle, slow, stalled, failed và completed là các trạng thái khác nhau.
- Backpressure, watermark alignment và checkpoint alignment giải quyết các vấn đề liên quan nhưng không giống nhau.
- Timeout không chứng minh nhánh đã hoàn tất; partial output phải được đánh dấu rõ.
- Retry và restore cần epoch, offset, version và idempotency để tránh ghép hoặc commit dữ liệu trùng.
- Đo progress theo từng input giúp tìm bottleneck và giải thích vì sao fan-in đang chờ.

Khi thiết kế graph có nhiều nhánh, hãy xác định **đầu ra cần chờ điều gì, từng nhánh báo tiến độ bằng tín hiệu nào, dữ liệu nhánh nhanh được giữ ở đâu và điều gì xảy ra khi một nhánh chậm hoặc không bao giờ tới**. Các quyết định đó giúp pipeline đồng bộ đúng semantics mà vẫn kiểm soát được độ trễ và tài nguyên.

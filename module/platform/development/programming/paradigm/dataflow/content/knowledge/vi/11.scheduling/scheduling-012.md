# Điều phối hủy và kết thúc toàn bộ đồ thị

Một đồ thị dataflow thường gồm nhiều nguồn, toán tử, hàng đợi và sink chạy đồng thời. Khi công việc hoàn tất, khi người dùng yêu cầu dừng, hoặc khi một nhánh gặp lỗi, scheduler phải điều phối toàn bộ đồ thị để tránh tạo thêm công việc, bỏ sót dữ liệu đã nhận, giữ tài nguyên vô thời hạn hoặc để một tiến trình chờ mãi trên queue.

**Kết thúc bình thường, hủy và thất bại là ba trạng thái khác nhau.** Kết thúc bình thường cho biết nguồn đã ngừng phát và dữ liệu đang xử lý đã được hoàn tất theo hợp đồng. Hủy thể hiện yêu cầu ngừng công việc đang chạy hoặc đang chờ. Thất bại cho biết một phần công việc không thể hoàn thành theo cách dự kiến. Mỗi trường hợp cần một chính sách truyền tín hiệu, xử lý dữ liệu đang chờ, giải phóng tài nguyên và báo kết quả riêng.

Bài thuộc chương **Lập lịch** của module `DATAFLOW_PROGRAMMING`, tập trung vào cách điều phối vòng đời của toàn bộ đồ thị, từ dừng nhận dữ liệu, truyền yêu cầu hủy, drain buffer, chờ task kết thúc đến xác nhận trạng thái terminal.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt completion, cancellation, failure, timeout và trạng thái idle của một đồ thị dataflow.
2. Mô tả vòng đời graph, node, task và channel; xác định điều kiện để tuyên bố toàn đồ thị đã kết thúc.
3. Thiết kế quy trình graceful shutdown để ngừng nhận đầu vào nhưng hoàn tất dữ liệu đã chấp nhận.
4. Thiết kế cancellation propagation qua fan-out, fan-in và các vòng phản hồi.
5. Giải thích vì sao hủy một `CompletableFuture` không tự động dừng mọi công việc upstream hoặc interrupt tác vụ đang chạy.
6. Sử dụng cancellation token, interruption, timeout và cơ chế cleanup để xây dựng tác vụ có thể dừng hợp tác.
7. Phân biệt cancellation với backpressure, end-of-stream và poison pill.
8. Kiểm thử race condition, task đang chạy, queue còn dữ liệu, side effect và việc giải phóng tài nguyên.

## 2. Vòng đời của một đồ thị dataflow

### 2.1. Các trạng thái cần phân biệt

Một scheduler nên theo dõi trạng thái ở cấp graph và node. Một vòng đời đơn giản có thể gồm:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `CREATED` | Đồ thị đã được cấu hình, chưa nhận công việc |
| `RUNNING` | Nguồn được phép phát và các node đang xử lý |
| `DRAINING` | Không nhận thêm đầu vào mới; dữ liệu đã nhận được tiếp tục đi tới sink |
| `CANCELLING` | Đã phát yêu cầu hủy; node đang dừng và giải phóng tài nguyên |
| `COMPLETED` | Các nguồn hoàn tất, công việc đang bay đã xử lý xong và các sink kết thúc bình thường |
| `CANCELLED` | Đồ thị đã dừng theo yêu cầu hủy |
| `FAILED` | Đồ thị kết thúc do lỗi không được xử lý hoặc chính sách fail-fast |

Không phải runtime nào cũng dùng đúng tên trạng thái trên. Điều quan trọng là phân biệt **đang ngừng nhận dữ liệu**, **đang chờ drain**, **đang hủy** và **đã dừng hoàn toàn**.

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RUNNING: start
    RUNNING --> DRAINING: graceful stop
    RUNNING --> CANCELLING: cancel request
    RUNNING --> FAILED: unhandled error
    DRAINING --> COMPLETED: all accepted work drained
    DRAINING --> CANCELLING: deadline exceeded
    DRAINING --> FAILED: drain error
    CANCELLING --> CANCELLED: tasks stopped and cleanup done
    FAILED --> CANCELLING: cleanup
    COMPLETED --> [*]
    CANCELLED --> [*]
    FAILED --> [*]
~~~

Một node có thể hoàn tất trước graph; graph chỉ hoàn tất khi các node, channel và công việc liên quan đã đạt điều kiện kết thúc của toàn pipeline.

### 2.2. Completion khác cancellation

**Completion bình thường** thường bắt đầu từ nguồn: source tuyên bố không còn phần tử mới. Các operator nhận hết dữ liệu đã phát, xử lý phần tử còn trong buffer, chuyển tín hiệu hoàn tất downstream và cuối cùng sink hoàn tất.

**Cancellation** thường bắt đầu từ phía không còn muốn nhận dữ liệu, ví dụ subscriber, người gọi API hoặc scheduler. Yêu cầu hủy được truyền tới upstream và các công việc liên quan để dừng tạo thêm dữ liệu. Tùy chính sách, dữ liệu đang chờ có thể bị bỏ, đưa lại vào queue bền vững hoặc được xử lý nốt.

Một subscriber đã hủy không nên chờ `onComplete` như thể stream kết thúc bình thường. Trong Reactive Streams, cancellation là tín hiệu điều khiển riêng; nó không đồng nghĩa với terminal completion.

### 2.3. Failure là một đường kết thúc khác

Một node có thể ném exception, mất kết nối hoặc vượt quá deadline. Scheduler phải quyết định:

- **Fail-fast:** đánh dấu graph thất bại, dừng nguồn và hủy các nhánh còn lại.
- **Branch isolation:** chỉ đánh dấu một nhánh lỗi, các nhánh độc lập tiếp tục.
- **Retry:** thử lại node hoặc record theo giới hạn và chính sách backoff.
- **Error-as-data:** chuyển lỗi thành record để downstream phân loại, ghi nhận hoặc đưa vào DLQ.

Chính sách này phải được định nghĩa trước. Nếu không, một lỗi nhỏ ở nhánh phụ có thể làm dừng cả pipeline, hoặc ngược lại, graph có thể báo hoàn tất dù một nhánh bắt buộc đã thất bại.

## 3. Điều kiện để toàn đồ thị được xem là hoàn tất

Một future cuối cùng hoàn tất chưa chắc đồng nghĩa mọi tài nguyên trong graph đã được giải phóng. Scheduler cần định nghĩa điều kiện terminal theo cấu trúc pipeline.

Với một DAG hữu hạn thông thường, các điều kiện hay gặp là:

1. Tất cả source đã báo hoàn tất, hoặc đã bị dừng theo chính sách.
2. Không còn task được phép phát sinh thêm công việc.
3. Không còn message đang được xử lý hoặc đang truyền giữa các node.
4. Các buffer cần drain đã được xử lý hết hoặc được kết thúc theo chính sách đã chọn.
5. Tất cả sink bắt buộc đã commit/flush và báo terminal.
6. Tài nguyên như executor, subscription, socket, file, timer và connection đã được đóng hoặc chuyển giao.

~~~mermaid
flowchart TD
    S["Sources completed"] --> A{"No new work can be created?"}
    A -->|"No"| W["Wait for producers / in-flight work"]
    W --> A
    A -->|"Yes"| B{"Queues and in-flight tasks drained?"}
    B -->|"No"| D["Continue processing accepted data"]
    D --> B
    B -->|"Yes"| C["Flush / commit sinks"]
    C --> R["Close resources"]
    R --> F["Graph COMPLETED"]
~~~

Điều kiện cụ thể tùy semantics của runtime. Ví dụ, một sink có thể được phép bỏ record không quan trọng khi dừng; sink khác bắt buộc phải commit toàn bộ batch đã nhận. Scheduler cần biết loại công việc nào được chấp nhận và kết quả nào phải được bảo đảm trước khi báo hoàn tất.

### 3.1. `allOf` không tự chứng minh graph đã cleanup

Trong Java, `CompletableFuture.allOf(...)` tạo một future hoàn tất khi tất cả future được truyền vào đã hoàn tất. Nó hữu ích để đợi một nhóm stage, nhưng:

- Nó không tự theo dõi task hoặc queue chưa được đưa vào danh sách.
- Nó không tự hủy các future còn lại khi một future lỗi.
- Nó không tự shutdown executor.
- Nó không đảm bảo một tác động bên ngoài đã được commit nếu future chỉ đại diện cho bước trước commit.

Do đó, scheduler cần quản lý danh sách công việc và tài nguyên của graph bên cạnh việc kết hợp các future.

## 4. Graceful shutdown: dừng nhận mới và drain dữ liệu đã nhận

Graceful shutdown phù hợp khi pipeline cần hoàn tất công việc đã chấp nhận trước khi dừng, ví dụ khi triển khai phiên bản mới hoặc kết thúc một batch.

Một quy trình phổ biến:

1. **Ngừng nhận đầu vào mới:** source ngừng poll, listener ngừng nhận hoặc cổng ingress từ chối request mới.
2. **Chốt ranh giới công việc:** xác định record/batch nào đã được chấp nhận và thuộc phiên xử lý hiện tại.
3. **Cho phép pipeline drain:** các node tiếp tục xử lý dữ liệu đã nhận; queue được tiêu thụ theo thứ tự và backpressure vẫn hoạt động.
4. **Flush và commit sink:** ghi phần buffer còn lại, commit transaction hoặc checkpoint theo yêu cầu.
5. **Đóng tài nguyên:** hủy timer, đóng client, subscription, file, connection và executor.
6. **Báo hoàn tất:** chỉ sau khi các bước bắt buộc đã xong.

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant S as Source
    participant P as Processing nodes
    participant K as Sink
    C->>S: Stop accepting new input
    S-->>C: Source completed
    S->>P: Deliver accepted records
    P->>K: Drain remaining records
    K-->>C: Flush / commit complete
    C->>P: Close node resources
    C->>S: Close source resources
    C-->>C: Mark graph COMPLETED
~~~

### 4.1. Deadline cho drain

Không nên đợi vô hạn nếu một node bị kẹt hoặc sink không phản hồi. Có thể đặt deadline cho toàn graph hoặc cho từng giai đoạn:

- Trước deadline: tiếp tục drain.
- Hết deadline: chuyển sang cancellation hoặc failure theo chính sách.
- Sau khi yêu cầu hủy: vẫn chờ một khoảng grace period để task dừng và cleanup.
- Nếu task không thể dừng: báo trạng thái shutdown chưa hoàn tất, ghi nhận resource/task còn sống và xử lý theo vận hành.

Deadline của graph và timeout của từng request khác nhau. Một request timeout không nhất thiết phải hủy toàn bộ graph nếu nhánh đó có thể phục hồi độc lập.

### 4.2. Drain không có nghĩa nhận dữ liệu mãi mãi

Nếu source không được yêu cầu ngừng phát, queue có thể liên tục nhận dữ liệu mới và không bao giờ rỗng. Graceful shutdown phải **đóng cổng nhận mới trước**, hoặc tạo một ranh giới hữu hạn như offset, watermark, batch ID hay epoch. Nếu không có ranh giới, scheduler không thể xác định tập dữ liệu cần drain đã hoàn tất.

## 5. Cancellation: truyền yêu cầu hủy qua đồ thị

### 5.1. Cancellation là tín hiệu điều khiển

Hủy thường bắt đầu khi:

- Người dùng đóng request hoặc chủ động dừng tác vụ.
- Downstream không còn cần dữ liệu.
- Một stage vượt deadline.
- Một node gặp lỗi và chính sách fail-fast yêu cầu dừng toàn graph.
- Hệ thống cần giải phóng tài nguyên hoặc thay thế graph.

Cancellation nên được xử lý **idempotent**: gọi nhiều lần vẫn chỉ tạo một quá trình dừng hợp lệ. Các callback cleanup cũng cần tránh đóng cùng một tài nguyên theo cách gây lỗi.

### 5.2. Hướng truyền hủy

Trong pipeline tuyến tính, downstream hủy thường yêu cầu upstream ngừng phát dữ liệu. Nhưng ở graph có fan-out/fan-in, chính sách phức tạp hơn.

~~~mermaid
flowchart LR
    S["Shared source"] --> R["Router"]
    R --> A["Branch A"]
    R --> B["Branch B"]
    A --> J["Join"]
    B --> J
    J --> K["Sink"]
    K -. "cancel" .-> J
    J -. "cancel" .-> A
    J -. "cancel" .-> B
    A -. "stop demand" .-> R
    B -. "stop demand" .-> R
    R -. "stop source" .-> S
~~~

Các câu hỏi cần trả lời:

- Nếu sink hủy, có dừng toàn bộ upstream không?
- Nếu chỉ branch A không còn cần dữ liệu, branch B có tiếp tục không?
- Source dùng chung có được dừng khi một nhánh hủy hay chỉ khi không còn nhánh nào cần nó?
- Với fan-in, một input lỗi có làm hủy các input khác không?
- Các message đã được gửi tới nhánh nhưng chưa xử lý sẽ bị bỏ, drain hay đưa lại vào hàng đợi?

Một source dùng chung có thể cần **reference counting** hoặc đăng ký subscriber để chỉ dừng khi không còn consumer nào cần dữ liệu. Hủy một nhánh không nên vô tình dừng các nhánh còn lại nếu graph được thiết kế để cô lập lỗi.

### 5.3. Hủy task chưa đồng nghĩa task đã dừng

Lệnh hủy có thể chỉ đặt cờ hoặc gửi tín hiệu. Một task đang chạy phải có cách nhận biết và thoát:

- Kiểm tra cancellation token tại các ranh giới công việc.
- Tôn trọng thread interruption nếu runtime dùng cơ chế interrupt.
- Dùng timeout cho I/O.
- Gọi API cancel của client hoặc subscription bên ngoài.
- Đóng tài nguyên để đánh thức thao tác đang block nếu API hỗ trợ.

Không nên báo graph `CANCELLED` ngay khi vừa gửi yêu cầu hủy. Cần đợi các task dừng, queue được xử lý theo chính sách và cleanup hoàn tất.

## 6. Fan-out, fan-in và chính sách hủy

### 6.1. Fan-out: một nguồn, nhiều nhánh

Khi một event được phát tới A, B và C, việc một nhánh hủy có thể được xử lý theo nhiều chính sách:

| Chính sách | Hành vi |
| --- | --- |
| **Cancel-all** | Một nhánh bắt buộc hủy thì dừng toàn graph |
| **Cancel-branch** | Chỉ dừng nhánh được yêu cầu; các nhánh khác tiếp tục |
| **Required/optional branches** | Nhánh bắt buộc ảnh hưởng kết quả graph; nhánh phụ có thể bị bỏ |
| **Wait-all** | Chờ mọi nhánh kết thúc trước khi sink tổng hợp |
| **Quorum** | Chỉ cần một số lượng/kết quả tối thiểu, các nhánh còn lại có thể được hủy |

Chọn chính sách dựa trên hợp đồng nghiệp vụ. Ví dụ, báo cáo cần đủ ba nguồn có thể dùng wait-all; giao diện tổng hợp có thể chấp nhận quorum; audit bắt buộc không nên bị xem là nhánh phụ nếu yêu cầu kiểm toán quy định phải ghi nhận.

### 6.2. Fan-in: một đầu vào kết thúc sớm

Với operator kết hợp nhiều upstream, cần phân biệt:

- Một upstream hoàn tất bình thường: operator có thể tiếp tục tùy semantics, ví dụ zip thường không tạo thêm tuple nếu thiếu phần tử từ nguồn đã kết thúc.
- Một upstream bị hủy: downstream có thể hủy theo hoặc chuyển sang chế độ kết quả thiếu nếu API hỗ trợ.
- Một upstream lỗi: fail-fast, fallback hoặc error-as-data tùy chính sách.

Không được suy ra rằng mọi operator fan-in đều xử lý một upstream hoàn tất giống nhau. `zip`, `combineLatest`, `merge` và `join` có quy tắc kết thúc khác nhau.

## 7. Vòng phản hồi và phát hiện kết thúc toàn cục

Trong đồ thị có chu trình, việc không thấy dữ liệu trong queue tại một thời điểm **không chứng minh đồ thị đã hoàn tất**. Một message có thể đang truyền, một actor có thể đang tính toán, hoặc một nguồn vẫn có thể tạo dữ liệu mới.

Các cách xác định kết thúc phụ thuộc mô hình:

- **End-of-stream/token kết thúc:** nguồn hữu hạn phát tín hiệu kết thúc theo giao thức của pipeline.
- **Iteration boundary:** mỗi lượt có số bước hữu hạn; kết thúc lượt khi mọi worker báo xong và không còn delta.
- **Convergence:** dừng khi kết quả đạt điểm bất động hoặc sai số dưới ngưỡng được định nghĩa.
- **Quiescence detection:** xác định không còn công việc đang chạy, không còn message in-flight và không nguồn nào có thể tạo thêm công việc.
- **External cancellation:** người điều phối yêu cầu dừng; đây là quyết định điều khiển, không phải bằng chứng thuật toán đã hội tụ.

~~~mermaid
flowchart TD
    Q["Một thời điểm queue rỗng"] --> I{"Có task đang chạy?"}
    I -->|"Có"| N["Chưa kết thúc"]
    I -->|"Không"| M{"Có message đang truyền hoặc nguồn còn phát?"}
    M -->|"Có"| N
    M -->|"Không"| E{"Đã đạt điều kiện kết thúc của mô hình?"}
    E -->|"Chưa"| N
    E -->|"Rồi"| F["Có thể tuyên bố quiescent / complete"]
~~~

Trong KPN, actor có thể đang block chờ token hợp lệ; trong SDF, actor có thể chưa đủ token để firing; trong dynamic dataflow, nguồn hoặc rule có thể tạo thêm nhánh. Cần dùng semantics riêng của mô hình để phân biệt idle, deadlock, convergence và completion.

### 7.1. Token kết thúc không phải cancellation

Một token kết thúc (EOS) thường đi theo data channel và có ý nghĩa với consumer: không còn dữ liệu bình thường phía sau trên luồng đó. Cancellation là tín hiệu điều khiển yêu cầu dừng. Hai loại tín hiệu này không nên dùng thay nhau.

Nếu dùng poison pill trong queue Java, phải bảo đảm:
- Sentinel không thể nhầm với dữ liệu hợp lệ.
- Mỗi consumer nhận đủ tín hiệu kết thúc theo thiết kế.
- Producer không ghi thêm dữ liệu sau EOS.
- Lỗi producer cũng có cách đánh thức consumer đang chờ.
- Cancellation có thể wake up task đang block mà không phụ thuộc việc queue còn chỗ để ghi sentinel.

## 8. Backpressure, queue và dữ liệu chưa xử lý

Cancellation và backpressure có quan hệ nhưng khác mục tiêu:

- **Backpressure** điều tiết tốc độ hoặc lượng công việc được phép đưa vào.
- **Cancellation** yêu cầu ngừng công việc hoặc ngừng nhận dữ liệu.
- **Graceful drain** hoàn tất công việc đã nhận trước khi đóng.
- **Drop/requeue** quyết định số phận dữ liệu còn nằm trong buffer khi dừng.

Khi dừng graph, scheduler phải chọn cách xử lý queue:

| Chính sách | Ý nghĩa | Rủi ro/điều kiện |
| --- | --- | --- |
| Drain | Xử lý hết phần tử đã nhận | Có thể kéo dài nếu consumer chậm |
| Discard | Bỏ phần tử chưa xử lý | Chỉ phù hợp khi nghiệp vụ cho phép |
| Requeue | Đưa phần tử trở lại nguồn/queue bền vững | Cần offset/ack và idempotency |
| Persist checkpoint | Lưu trạng thái và vị trí để tiếp tục sau | Cần snapshot nhất quán |
| Dead-letter | Chuyển phần tử lỗi/không xử lý được sang nơi riêng | Cần theo dõi và quy trình replay |

Không nên dùng `clear()` trên queue như một cách shutdown mặc định. Việc đó có thể âm thầm làm mất dữ liệu đã được xác nhận nhận vào.

## 9. Java 17: điều phối hủy một đồ thị CompletableFuture

`CompletableFuture` hữu ích để biểu diễn quan hệ phụ thuộc giữa các stage. Tuy nhiên, **hủy một future không tự động hủy toàn bộ đồ thị**.

Một số điểm quan trọng của Java:

- `CompletableFuture.cancel(boolean)` hoàn tất future với trạng thái cancellation.
- Tham số `mayInterruptIfRunning` **không được dùng để điều khiển interrupt trong implementation CompletableFuture**.
- Hủy một dependent future không mặc nhiên hủy upstream hoặc các sibling.
- `allOf` kết hợp kết quả hoàn tất, không tự truyền cancellation hay shutdown executor.
- Tác vụ đang chạy cần hợp tác qua cancellation token, kiểm tra interruption hoặc API I/O có hỗ trợ hủy.

Ví dụ sau minh họa một coordinator giữ danh sách stage, cancellation token và executor. Khi hủy, coordinator đánh dấu token, hủy các future đã đăng ký và yêu cầu executor dừng. Khi kết thúc bình thường, executor được shutdown và chờ các tác vụ hoàn tất.

~~~java
import java.util.List;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Function;
import java.util.function.Supplier;

public class GraphLifecycleDemo {
    static final class GraphRun {
        private final ExecutorService executor =
            Executors.newFixedThreadPool(3);
        private final AtomicBoolean cancelled = new AtomicBoolean(false);
        private final List<CompletableFuture<?>> stages =
            new CopyOnWriteArrayList<>();

        void checkActive() {
            if (cancelled.get() || Thread.currentThread().isInterrupted()) {
                throw new CancellationException("Graph is stopping");
            }
        }

        <T> CompletableFuture<T> submit(Supplier<T> work) {
            checkActive();
            CompletableFuture<T> future = CompletableFuture.supplyAsync(() -> {
                checkActive();
                T result = work.get();
                checkActive();
                return result;
            }, executor);
            stages.add(future);
            return future;
        }

        <T, R> CompletableFuture<R> map(
                CompletableFuture<T> upstream,
                Function<T, R> mapper) {
            checkActive();
            CompletableFuture<R> future = upstream.thenApplyAsync(value -> {
                checkActive();
                R result = mapper.apply(value);
                checkActive();
                return result;
            }, executor);
            stages.add(future);
            return future;
        }

        void cancel() {
            if (cancelled.compareAndSet(false, true)) {
                stages.forEach(stage -> stage.cancel(true));
                // shutdownNow cố gắng interrupt các task đang chạy.
                executor.shutdownNow();
            }
        }

        boolean isShutdown() {
            return executor.isShutdown();
        }

        void shutdownGracefully() throws InterruptedException {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                cancel();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Graph tasks did not stop before deadline"
                    );
                }
            }
        }

        void awaitAfterCancellation() throws InterruptedException {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Cancelled graph still has running tasks"
                );
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        GraphRun run = new GraphRun();

        try {
            CompletableFuture<Integer> source =
                run.submit(() -> 21);

            CompletableFuture<Integer> transformed =
                run.map(source, value -> value * 2);

            CompletableFuture<String> sink =
                run.map(transformed, value -> "result=" + value);

            System.out.println(sink.join()); // result=42
        } catch (CompletionException | CancellationException ex) {
            run.cancel();
            throw ex;
        } finally {
            if (run.isShutdown()) {
                run.awaitAfterCancellation();
            } else {
                run.shutdownGracefully();
            }
        }
    }
}
~~~

### 9.1. Điều phối hủy từ bên ngoài

Trong ứng dụng thật, một request stop, timeout hoặc lỗi ở nhánh bắt buộc có thể gọi `run.cancel()`. Coordinator thực hiện các việc:

1. Đặt cancellation token để các stage chưa bắt đầu hoặc còn đang chạy nhận biết yêu cầu dừng.
2. Hủy các future đã đăng ký để đánh dấu kết quả không còn được chờ.
3. Gọi `shutdownNow()` để yêu cầu executor interrupt các worker đang chạy.
4. Chờ executor kết thúc trong một khoảng grace period.
5. Báo lỗi vận hành nếu task không dừng đúng hạn.

**Giới hạn quan trọng của ví dụ:** `CompletableFuture.cancel(true)` không interrupt computation đang chạy. `shutdownNow()` chỉ gửi interrupt tới worker thread; tác vụ phải tôn trọng interrupt hoặc kiểm tra token. Với vòng tính toán dài, hãy gọi `checkActive()` định kỳ bên trong vòng lặp. Với HTTP/database, cần cấu hình timeout và gọi API cancellation/close tương ứng; không thể giả định đặt cờ là đủ.

Ngoài ra, ví dụ dùng `shutdownNow()` cho cancellation tức thời. Nếu muốn dừng mềm, trước tiên ngừng nhận việc mới, để stage đã nhận hoàn tất, sau đó gọi `shutdown()` và đợi executor kết thúc.

### 9.2. Không nhầm graph future với graph resource lifecycle

Một `CompletableFuture` có thể báo cancellation trong khi tác vụ nền vẫn còn chạy. Vì vậy, future terminal và executor termination là hai điều kiện khác nhau. Scheduler nên chờ cả **kết quả stage** lẫn **vòng đời worker/resource** trước khi tuyên bố graph đã dừng hoàn toàn.

## 10. Reactive Streams và cancellation

Trong Reactive Streams, subscriber nhận `Subscription` và gọi `request(n)` để yêu cầu dữ liệu. Khi không còn cần dữ liệu, subscriber gọi `cancel()`.

~~~java
subscription.cancel();
~~~

Cancellation là yêu cầu publisher ngừng phát tới subscriber đó. Subscriber không nên chờ một `onComplete()` như kết thúc bình thường. Publisher và operator cần giải phóng tài nguyên, ngừng tạo công việc và tôn trọng cancellation theo hợp đồng.

Trong Java SE `Flow`, các interface tương ứng nằm trong `java.util.concurrent.Flow`. Trong Reactor, `Disposable.dispose()` hủy subscription/disposable:

~~~java
Disposable disposable = flux.subscribe(this::handle);
disposable.dispose();
~~~

Một số điểm cần nhớ:

- `request(0)` hoặc request số âm không phải cách hủy; giao thức yêu cầu giá trị demand dương.
- `cancel()` không tự hoàn tác side effect đã xảy ra.
- Một I/O đã gửi tới hệ thống ngoài có thể không thể thu hồi.
- Operator có thể có buffer/prefetch; cancellation cần dọn hoặc giải phóng dữ liệu đang giữ theo chính sách thư viện.
- Nếu một graph có nhiều subscriber dùng chung source, hủy một subscription không nhất thiết dừng source dùng chung cho các subscriber khác.

### 10.1. Graceful completion trong Reactive Streams

Khi source phát `onComplete()`, các operator có thể hoàn tất việc xử lý dữ liệu đã nhận trước khi chuyển terminal signal xuống downstream. Đây là đường kết thúc bình thường.

Khi subscriber gọi `cancel()`, publisher được yêu cầu dừng phát tới subscriber đó. Đây là đường hủy. Nếu ứng dụng cần drain một số record trước khi hủy, phải thiết kế ranh giới dữ liệu và quy trình shutdown trước khi gọi cancel.

## 11. Retry, side effect và ranh giới giao dịch

Cancellation có thể xảy ra ở bất kỳ thời điểm nào, kể cả sau khi một side effect đã thành công nhưng trước khi ứng dụng ghi nhận/ack kết quả.

Ví dụ:

1. Consumer nhận event `PAY-42`.
2. Handler gọi API thanh toán và hệ thống ngoài đã ghi nhận giao dịch.
3. Worker bị hủy trước khi ghi checkpoint hoặc ack message.
4. Event được giao lại khi graph chạy lại.
5. Handler có thể gọi API thanh toán lần nữa.

Vì vậy, **hủy không có nghĩa tác động chưa xảy ra**. Với side effect quan trọng, cần:

- Idempotency key ổn định theo event/operation.
- Transaction hoặc outbox/inbox phù hợp.
- Checkpoint và offset nhất quán.
- Retry có giới hạn, backoff và phân loại lỗi.
- Ghi nhận trạng thái xử lý để phân biệt đã commit với chưa commit.

Đối với sink, hãy xác định thời điểm nào được xem là “đã xử lý”: sau khi ghi vào buffer, sau khi commit database, sau khi broker ack hay sau khi API bên ngoài xác nhận. Các mốc đó không tương đương.

## 12. Kiểm thử, quan sát và xử lý sự cố

### 12.1. Ma trận kiểm thử vòng đời

| Kịch bản | Kết quả cần xác minh |
| --- | --- |
| Source hoàn tất bình thường | Dữ liệu đã nhận được drain tới sink, graph `COMPLETED` |
| Hủy khi chưa có task chạy | Không nhận thêm công việc; graph đạt `CANCELLED` |
| Hủy khi task đang tính CPU | Token/interruption được nhận biết, task thoát trong deadline |
| Hủy khi task đang block queue | Task được đánh thức hoặc có timeout; không treo executor |
| Hủy khi I/O đang chạy | Client timeout/cancel/close theo khả năng API |
| Một nhánh fan-out hủy | Các nhánh còn lại theo đúng chính sách required/optional |
| Một nhánh bắt buộc lỗi | Graph fail-fast hoặc chuyển trạng thái theo policy |
| Drain vượt deadline | Chuyển sang cancellation/failure và báo phần việc chưa xong |
| Hủy lặp nhiều lần | Cleanup không chạy theo cách gây lỗi; trạng thái không quay lại RUNNING |
| Hủy sau side effect nhưng trước ack | Replay không tạo tác động nghiệp vụ trùng |
| Chu trình không còn dữ liệu | Phân biệt idle, deadlock, convergence và completion |

### 12.2. Chỉ số vận hành

Nên theo dõi:

- Số graph theo trạng thái `RUNNING`, `DRAINING`, `CANCELLING`, `COMPLETED`, `CANCELLED`, `FAILED`.
- Thời gian từ yêu cầu stop tới lúc graph thực sự terminal.
- Số task còn chạy sau cancellation và số task vượt grace period.
- Queue depth, số message in-flight, số message đã drain/discard/requeue.
- Số lỗi cleanup, timeout và interruption không được xử lý.
- Số event retry sau cancellation và duplicate bị dedup.
- Thời gian flush/commit sink.

Log/trace nên mang `graphId`, `nodeId`, `taskId`, `cancelReason` và `deadline` để điều tra. Với metric, tránh dùng từng ID duy nhất làm label có cardinality cao; hãy dùng nhãn hữu hạn như node type, terminal status và cancel reason.

### 12.3. Khi graph không dừng

Nếu graph đã nhận cancellation nhưng không terminal:

1. Xác định node/task còn sống và thread đang ở trạng thái nào.
2. Kiểm tra task có bỏ qua token/interruption hay đang chờ I/O không có timeout.
3. Kiểm tra queue có consumer bị block mà không nhận được tín hiệu wake-up không.
4. Kiểm tra callback cleanup có bị treo hoặc deadlock không.
5. Xác định side effect/transaction nào đang mở và cách rollback/commit an toàn.
6. Ghi nhận trạng thái shutdown chưa hoàn tất; không báo `CANCELLED` chỉ vì đã gửi lệnh cancel.

## 13. Bài tập thực hành

Một pipeline xử lý đơn hàng có đồ thị:

~~~mermaid
flowchart LR
    S["Order source"] --> V["Validate"]
    V --> R["Route"]
    R --> P["Payment branch"]
    R --> A["Audit branch"]
    P --> J["Join result"]
    A --> J
    J --> K["Order sink"]
~~~

Yêu cầu:

1. Mô tả điều kiện để graph được đánh dấu `COMPLETED` khi source phát xong 100 đơn.
2. Nếu operator Payment lỗi ở đơn thứ 40, nêu hai chính sách khác nhau: fail-fast toàn graph và cô lập nhánh.
3. Nếu người dùng yêu cầu cancel khi đang xử lý đơn thứ 60, xác định các bước ngừng nhận input, truyền cancellation, xử lý queue và cleanup.
4. Nếu Audit là nhánh bắt buộc, graph có được báo hoàn tất khi Payment thành công nhưng Audit chưa commit không?
5. Nếu API thanh toán đã thành công nhưng cancellation xảy ra trước ack, thiết kế nào ngăn thu tiền hai lần khi replay?
6. Giải thích vì sao `CompletableFuture.cancel(true)` không đủ để dừng mọi stage và vì sao `allOf` không tự hủy sibling.
7. Với một vòng phản hồi không có EOS, đề xuất điều kiện convergence hoặc quiescence để xác định kết thúc bình thường.

### Gợi ý đối chiếu

- Graph chỉ `COMPLETED` khi source ngừng phát, mọi đơn đã được xử lý theo hợp đồng, cả Payment và Audit bắt buộc đã commit, không còn task/message in-flight và tài nguyên đã đóng.
- Fail-fast dừng toàn graph và xử lý phần việc chưa xong theo retry/requeue; branch isolation có thể giữ Audit hoặc các nhánh độc lập tiếp tục theo policy.
- Cancel cần đóng ingress, phát cancellation, đánh thức task đang block, chọn drain/discard/requeue cho queue, chờ task và đóng resource.
- Nếu Audit bắt buộc, chưa được báo complete trước khi Audit commit.
- Dùng idempotency key theo payment/event ID và transaction/checkpoint phù hợp.
- `CompletableFuture.cancel(true)` không interrupt computation đang chạy; dependent future không tự hủy upstream. `allOf` chỉ đợi kết quả các future đã truyền vào.
- Với vòng lặp, dùng điều kiện hội tụ/điểm bất động hoặc giao thức phát hiện không còn task và message in-flight; queue rỗng tại một thời điểm chưa đủ.

## 14. Ghi nhớ

- **Completion** là kết thúc bình thường sau khi dữ liệu đã nhận được xử lý theo hợp đồng.
- **Cancellation** là yêu cầu dừng; cần truyền tín hiệu, chờ task thoát và cleanup.
- **Failure** là kết thúc do lỗi; fail-fast, branch isolation, retry và error-as-data là các chính sách khác nhau.
- **Graceful shutdown** dừng nhận mới, drain dữ liệu đã chấp nhận, flush/commit sink rồi đóng tài nguyên.
- **Hủy** phải xét fan-out, fan-in, source dùng chung, queue, task đang chạy và I/O bên ngoài.
- `CompletableFuture.cancel(true)` không tự interrupt computation; cần cancellation token, interruption và API cancellation phù hợp.
- Backpressure điều tiết tải; EOS báo hết dữ liệu; cancellation yêu cầu dừng. Ba cơ chế này không thay thế nhau.
- Chỉ báo graph terminal sau khi điều kiện kết thúc, tác vụ và tài nguyên đã được xác nhận.

Khi xây dựng scheduler, hãy định nghĩa rõ **ai có quyền yêu cầu dừng, tín hiệu đi qua những node nào, dữ liệu đang chờ được xử lý ra sao, và điều kiện nào chứng minh toàn graph đã thật sự kết thúc**. Đây là phần thiết yếu để pipeline có thể dừng an toàn khi triển khai, gặp lỗi hoặc nhận yêu cầu hủy.

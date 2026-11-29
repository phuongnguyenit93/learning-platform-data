# Thiết kế graceful shutdown và xử lý kết nối đang hoạt động

## 1. Bối cảnh: dừng ứng dụng không đồng nghĩa dừng công việc

Trong module **SPRING_AI_MCP**, Spring AI kết nối ứng dụng AI với **Model Context Protocol (MCP)** để sử dụng **tools, resources và prompts** qua một hợp đồng thống nhất. Một Host thường dùng `ChatClient` cho model lựa chọn công cụ, triển khai MCP Client tới nhiều Server, và có thể tự chạy một MCP Server dùng **STDIO** hoặc **Streamable HTTP**.

Trong vận hành thực tế, application không chạy mãi trên một tiến trình: nó được nâng cấp, scale-down, rolling restart, đổi cấu hình, thu hồi chứng chỉ hoặc bị nền tảng yêu cầu dừng. Vào chính thời điểm đó, các kết nối MCP và yêu cầu nghiệp vụ có thể vẫn hoạt động.

Ví dụ, lúc pod chuẩn bị bị thay thế:

1. Người dùng A đang hỏi về tình trạng đơn; model vừa đề xuất `orders.lookup`.
2. Người dùng B vừa xác nhận hủy đơn, Host đã gửi `tools/call orders.cancel`.
3. Một MCP Client khác đang đọc trang thứ hai của `tools/list`.
4. MCP Server đang gọi Payments API và chờ response.
5. Một Streamable HTTP session còn mở để trao đổi message hoặc streaming.
6. Một MCP Server STDIO vẫn là tiến trình con của ứng dụng.

Nếu Host đóng ngay HTTP client và kill tiến trình, người dùng có thể nhận timeout dù backend **đã commit** lệnh hủy. Nếu Server ngừng tiếp nhận request nhưng Client vẫn chuyển callback mới tới kết nối cũ, hàng loạt lỗi xuất hiện. Nếu chỉ bật graceful shutdown của webserver mà không dừng các `ToolCallback` và các luồng nền, tiến trình có thể tiếp tục giữ tài nguyên sau khi HTTP request đầu vào đã ngừng.

Bài thuộc chương **Triển khai, vận hành và nâng cấp**, đào sâu **graceful shutdown**, tức một quy trình phối hợp dừng có giới hạn thời gian để bảo vệ công việc đang chạy và giải phóng tài nguyên mà không tạo tác dụng phụ ngoài ý muốn.

Sau bài học, bạn cần:

- Xác định ai sở hữu Host, MCP Client, MCP Server, STDIO process, HTTP session và backend request.
- Thiết kế chuỗi **quiesce → drain → cancel/reconcile → close → verify**.
- Chặn tool calls mới bằng một **execution gate** đồng bộ với trạng thái đang đóng.
- Xử lý các `tools/call` đọc và ghi có chính sách khác nhau, kể cả request mất response.
- Cấu hình Spring Boot và môi trường triển khai phù hợp mà không nhầm webserver graceful shutdown với MCP shutdown.
- Phân biệt **Streamable HTTP session termination** với HTTP transport close, và **STDIO process termination**.
- Thiết kế Kubernetes rolling update, readiness, termination grace và test lỗi khi đang đóng.
- Kiểm thử các race condition, phản hồi tới muộn, reconnect và việc không rò tài nguyên.

**Nguyên tắc xuyên suốt:** **Client hết chờ hoặc kết nối bị đóng không chứng minh công việc phía Server chưa xảy ra; graceful shutdown cần kiểm soát cả quyền nhận việc mới, công việc đang xử lý và trạng thái nghiệp vụ.**

## 2. Các đối tượng vòng đời khác nhau trong Spring AI + MCP

Không thể viết một method `shutdownEverything()` rồi coi mọi thành phần có cùng ý nghĩa đóng.

| Đối tượng | Ai thường sở hữu? | Bản chất | Khi đóng cần lưu ý |
| --- | --- | --- | --- |
| **HTTP request của người dùng** | Spring Boot Host/web server. | Một yêu cầu sản phẩm, có deadline riêng. | Có thể đang ở model call hoặc tool call lúc server nhận SIGTERM. |
| **Spring AI `ChatClient` / model workflow** | Host/ứng dụng. | Điều phối hội thoại, nhiều lượt model và tools. | Không bắt đầu vòng tool mới sau khi Host quiesce; kết thúc hoặc báo trạng thái an toàn. |
| **MCP Client connection** | Host hoặc MCP client manager. | Kết nối tới một Server; giữ negotiated version/capabilities. | Đóng theo SDK sau khi các callback sử dụng nó ngừng hoạt động. |
| **MCP Client catalog** | Host/registry. | Snapshot tools/resources/prompts được khám phá. | Ngừng refresh và chặn callback cũ khi connection epoch không còn hợp lệ. |
| **STDIO Server process** | Có thể Host spawn hoặc hệ thống ngoài quản lý. | Một tiến trình và các luồng stdin/stdout/stderr. | Chỉ dừng/kill process do ứng dụng thực sự sở hữu. |
| **Streamable HTTP connection** | HTTP transport/client, có thể đi qua proxy/pool. | Kết nối vật lý hoặc stream. | Đóng TCP connection không nhất thiết kết thúc MCP session. |
| **MCP session** | MCP Server trong chế độ stateful hỗ trợ session. | Trạng thái phiên có thể được định danh bằng `Mcp-Session-Id`. | Termination theo giao thức/SDK và hỗ trợ của Server; không tự giả định DELETE luôn thành công. |
| **MCP Server handler** | MCP Server. | Xử lý một JSON-RPC `tools/call`. | Có thể vẫn chạy sau khi Client bỏ chờ; cần deadline, cancellation và cleanup. |
| **Downstream transaction** | Orders/Payments/Database service. | Hành động nghiệp vụ, có thể có tác dụng phụ. | Không tự rollback khi MCP transport đóng; cần idempotency/reconciliation. |

### 2.1. Quyền sở hữu tài nguyên quyết định ai được dừng cái gì

Một Host có thể kết nối tới MCP Server nội bộ dùng chung cho nhiều ứng dụng. **Đóng MCP Client của Host A không có nghĩa được stop toàn bộ Server**, vì Host B vẫn đang dùng.

Ngược lại, nếu Host spawn riêng một STDIO process và sở hữu toàn bộ vòng đời của nó, việc đóng Client có thể kéo theo yêu cầu dừng process, chờ thoát có giới hạn rồi cưỡng bức kết thúc **đúng process con đó** nếu cần.

Cần ghi rõ **ownership map** trước khi triển khai:

```text
Host A
  ├── MCP Client: orders-http       -> Server chạy độc lập; không sở hữu process
  ├── MCP Client: knowledge-http    -> Server dùng chung; không sở hữu process
  └── MCP Client: local-file-stdio  -> process do Host A spawn và sở hữu

Host B
  └── MCP Client: orders-http       -> cùng Server với Host A
```

Khi Host A shutdown, chỉ các Client/session/process thuộc Host A phải được cleanup theo phạm vi. Server dùng chung phải tiếp tục phục vụ Host B.

## 3. Mục tiêu của graceful shutdown và những điều nó không hứa

**Graceful shutdown** không đồng nghĩa mọi công việc chắc chắn hoàn tất. Nó là cách **thử kết thúc có trật tự trong một khoảng thời gian hữu hạn**, báo kết quả đúng sự thật và giải phóng tài nguyên.

| Mục tiêu | Có thể bảo đảm ở Host? | Cần thêm lớp nào? |
| --- | --- | --- |
| Không nhận tool invocation mới sau khi chuyển DRAINING. | Có, nếu gate đồng bộ và được áp ở mọi đường gọi. | Callback wrappers, scheduler/background jobs phải dùng cùng gate. |
| Chờ tool đọc ngắn kết thúc trước deadline. | Có thể, khi Client/Server đáp ứng. | Timeout và active request tracking. |
| Gửi tín hiệu hủy những request không thể chờ nữa. | Có thể khi SDK/phiên bản hỗ trợ. | Server/downstream có hỗ trợ cancellation. |
| Chắc chắn không còn side effect khi Client timeout. | **Không.** | Backend transaction status, idempotency và reconciliation. |
| Đóng HTTP session hợp lệ. | Tùy Server/transport. | Session termination được hỗ trợ và xác minh. |
| Dừng đúng tiến trình STDIO do Host spawn. | Thường có thể thực hiện với timeout. | Process ownership, OS process API và cleanup. |
| Không có response muộn bị ghép vào request mới. | Cần thiết kế. | Connection epoch, request correlation và registry lifecycle. |
| Không gián đoạn request nào khi pod bị kill ngay lập tức. | **Không thể bảo đảm.** | Readiness, grace period, replicas, durable workflows và kiến trúc phục hồi. |

### 3.1. So sánh graceful shutdown với abrupt termination

- **Graceful:** còn thời gian để từ chối việc mới, chờ công việc đang chạy, đóng kết nối, reconcile outcome và flush telemetry.
- **Abrupt:** process crash, OOM, node mất điện hoặc bị kill ngay; không có cơ hội chạy hook cleanup.
- **Phục hồi sau crash:** không thể dựa vào memory counter hoặc `@PreDestroy`. Muốn bảo đảm trạng thái giao dịch, cần dữ liệu bền vững, idempotency và backend reconciliation.

Một thiết kế tốt phải hoạt động bình thường với graceful shutdown **và** có hành vi an toàn khi abrupt termination xảy ra.

## 4. Kiến trúc bốn giai đoạn: quiesce, drain, terminate, verify

```mermaid
flowchart TD
    A[RUNNING / READY] -->|SIGTERM / admin stop / rolling update| B[QUIESCE]
    B --> C[Đánh readiness NOT_READY, ngừng nhận tác vụ mới]
    C --> D[DRAIN các request đang chạy trong deadline]
    D --> E{Còn in-flight khi hết hạn?}
    E -->|Không| F[CLOSE transport/session/process]
    E -->|Có| G[Best-effort cancel + ghi UNKNOWN/reconcile]
    G --> F
    F --> H[VERIFY cleanup, metrics và trạng thái]
    H --> I[CLOSED]
```

**Giai đoạn 1 — Quiesce:** chuyển trạng thái nội bộ từ `ACCEPTING` sang `DRAINING` một cách nguyên tử; không nhận thêm tool calls, scheduled refresh hoặc phiên chat mới khi chúng cần MCP connection sắp đóng. Readiness chuyển sang không sẵn sàng để hạ tầng ngừng định tuyến việc mới, nhưng vẫn có **khoảng trễ propagation**.

**Giai đoạn 2 — Drain:** chờ các request đã được chấp nhận kết thúc trong một **deadline tổng**. Phải tính cả queue, tool callback, MCP Client, Server handler và những model requests cần thiết để hoàn thiện câu trả lời. Không cấp lại toàn bộ timeout cho mỗi bước.

**Giai đoạn 3 — Terminate:** nếu còn việc chưa xong, hủy best effort theo SDK và phân loại outcome; sau đó đóng HTTP session/transport hoặc STDIO process theo ownership. Với tool ghi, không tuyên bố rollback hay retry mù.

**Giai đoạn 4 — Verify:** kiểm tra số request còn pending, listeners/futures, process handles, connection pools, callback registry và dấu hiệu rò dữ liệu. Ghi log/metrics tối thiểu phục vụ điều tra.

### 4.1. Thứ tự đóng quan trọng hơn số timeout

Một thứ tự sai:

```text
close MCP Client
  -> ChatClient/ToolCallback vẫn nhận tool calls mới
  -> requests mới ném connection closed
  -> model đề xuất retry
  -> shutdown kéo dài và có thể gây side effect trùng
```

Một thứ tự tốt hơn:

```text
stop new Host workflows and tool callback executions
  -> stop scheduled discovery/refresh and background MCP calls
  -> drain in-flight requests within remaining budget
  -> record unknown outcome / issue cancellation if needed
  -> close MCP client sessions and transports
  -> stop owned STDIO processes
  -> release bean resources and finish shutdown
```

Nếu ứng dụng vừa là Host vừa là MCP Server, cần xử lý cả **chiều inbound** (Client bên ngoài gọi Server của ta) lẫn **chiều outbound** (Host của ta gọi Server khác). Không dừng các dependency outbound trước khi inbound handlers còn cần chúng để hoàn thành request đã chấp nhận.

## 5. State machine để chống race condition khi đang đóng

Một thiết kế đơn giản gồm:

- `ACCEPTING`: có thể nhận lời gọi mới, nếu auth/policy và connection READY.
- `DRAINING`: từ chối lời gọi mới; giữ các request đã được chấp nhận để drain/hủy.
- `CLOSING`: đang đóng session/transport/process, không có execution mới.
- `CLOSED`: tài nguyên đã được giải phóng theo kết quả được xác minh.
- `FAILED` hoặc `DEGRADED`: trạng thái lỗi mà ứng dụng dùng để chẩn đoán, không tự cho phép gọi mới.

```mermaid
stateDiagram-v2
    [*] --> ACCEPTING
    ACCEPTING --> DRAINING: Shutdown requested
    ACCEPTING --> FAILED: Connection broken
    DRAINING --> CLOSING: In-flight drained hoặc grace hết
    FAILED --> CLOSING: Cleanup
    CLOSING --> CLOSED: Transport/process cleanup
    CLOSED --> [*]
```

Các bất biến nên được test:

1. **Không có request mới đi vào sau mốc chuyển `ACCEPTING→DRAINING`**, kể cả request chạy từ background scheduler, callback cũ hoặc event listener.
2. Mỗi request đã nhận có **một permit/lease**, được release đúng một lần khi kết thúc.
3. `inFlight` không âm và không bị giữ dương vĩnh viễn vì exception/timeout.
4. Không phát `tools/call` sau khi transport đã CLOSED.
5. Không publish catalog mới khi connection đang DRAINING/CLOSING.
6. Response của epoch cũ không được gắn vào user/session/epoch mới.
7. Trong một ứng dụng nhiều Server, drain Server A không bắt buộc làm Server B bị CLOSED nếu không có phụ thuộc nghiệp vụ.

### 5.1. Điểm tuyến tính hóa (linearization point)

Nếu thread A đang chuẩn bị gọi `tools/call` và thread B bắt đầu shutdown, hai thread có thể race:

```text
A: đọc state == ACCEPTING
B: chuyển state = DRAINING
A: tăng inFlight và gửi request mới   <-- LỖI
```

Kiểm tra `state` và tăng `inFlight` phải là **một thao tác được bảo vệ chung** (ví dụ dưới cùng lock), không phải hai bước không đồng bộ. Khi đó một invocation hoặc đã được chấp nhận **trước** thời điểm drain, hoặc bị từ chối **sau** thời điểm drain.

### 5.2. Phạm vi permit

Permit cần bao trùm toàn bộ công việc Host muốn chờ: request đã được chấp nhận, policy, MCP I/O, xử lý kết quả và thao tác nghiệp vụ kết thúc.

Nếu một async callback trả `CompletableFuture` ngay lập tức và try-with-resources đóng permit ngay sau khi future được tạo, `inFlight` về 0 **trước khi I/O thật kết thúc**. Với async/reactive, permit phải release tại **terminal completion** của future/publisher, không phải khi nhận object đại diện.

## 6. Java 17: gate đếm in-flight requests an toàn với shutdown

Ví dụ sau là **utility do ứng dụng tự định nghĩa** để minh họa tính nguyên tử của việc nhận request và bắt đầu drain. Nó **không phải class thuộc Spring AI hay MCP Java SDK**.

```java
import java.time.Duration;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

public final class ToolDrainGate {

    public enum State { ACCEPTING, DRAINING, CLOSED }

    private final ReentrantLock lock = new ReentrantLock();
    private final Condition empty = lock.newCondition();
    private State state = State.ACCEPTING;
    private int inFlight;

    public Permit enter() {
        lock.lock();
        try {
            if (state != State.ACCEPTING) {
                throw new RejectedExecutionException(
                        "MCP tool gateway đang drain/closed");
            }
            inFlight++;
            return new Permit(this);
        } finally {
            lock.unlock();
        }
    }

    public void beginDrain() {
        lock.lock();
        try {
            if (state == State.ACCEPTING) {
                state = State.DRAINING;
            }
        } finally {
            lock.unlock();
        }
    }

    public boolean awaitEmpty(Duration maxWait)
            throws InterruptedException {
        if (maxWait.isNegative()) {
            throw new IllegalArgumentException("maxWait không âm");
        }

        long nanos = maxWait.toNanos();
        lock.lockInterruptibly();
        try {
            while (inFlight > 0) {
                if (nanos <= 0L) {
                    return false;
                }
                nanos = empty.awaitNanos(nanos);
            }
            return true;
        } finally {
            lock.unlock();
        }
    }

    // Chỉ gọi SAU bước đóng transport/Server resources.
    public void markClosed() {
        lock.lock();
        try {
            if (state != State.DRAINING) {
                throw new IllegalStateException(
                        "Phải beginDrain trước khi markClosed");
            }
            state = State.CLOSED;
        } finally {
            lock.unlock();
        }
    }

    public int inFlight() {
        lock.lock();
        try {
            return inFlight;
        } finally {
            lock.unlock();
        }
    }

    public State state() {
        lock.lock();
        try {
            return state;
        } finally {
            lock.unlock();
        }
    }

    private void leave() {
        lock.lock();
        try {
            if (inFlight <= 0) {
                throw new IllegalStateException("Permit không hợp lệ");
            }
            inFlight--;
            if (inFlight == 0) {
                empty.signalAll();
            }
        } finally {
            lock.unlock();
        }
    }

    public static final class Permit implements AutoCloseable {
        private final ToolDrainGate owner;
        private final AtomicBoolean released = new AtomicBoolean();

        private Permit(ToolDrainGate owner) {
            this.owner = owner;
        }

        @Override
        public void close() {
            if (released.compareAndSet(false, true)) {
                owner.leave();
            }
        }
    }
}
```

Dùng với **đường gọi đồng bộ**:

```java
final class AuthorizedToolExecutor {

    private final ToolDrainGate gate;
    private final BusinessToolGateway mcpGateway;

    AuthorizedToolExecutor(
            ToolDrainGate gate,
            BusinessToolGateway mcpGateway) {
        this.gate = gate;
        this.mcpGateway = mcpGateway;
    }

    ToolResult execute(TrustedActor caller, ToolCommand command)
            throws Exception {

        // Permit bao trùm I/O thực của lời gọi sync.
        try (ToolDrainGate.Permit permit = gate.enter()) {
            // Policy/tenant/confirmation cần kiểm tra trước execution.
            return mcpGateway.callAuthorizedTool(caller, command);
        }
    }
}

// Các kiểu dưới đây là interface/domain types của ứng dụng.
interface BusinessToolGateway {
    ToolResult callAuthorizedTool(TrustedActor caller, ToolCommand command)
            throws Exception;
}
record TrustedActor(String principalId, String tenantId) {}
record ToolCommand(String toolName, java.util.Map<String, Object> args) {}
record ToolResult(String safeSummary, boolean isError) {}
```

**Giới hạn thiết kế:**

- Gate chỉ đảm bảo **không chấp nhận công việc mới** và **đếm những công việc qua nó**; không tự giới hạn runtime, không hủy request và không thay authorization.
- `awaitEmpty` chờ **có giới hạn**. Nếu còn request, shutdown coordinator phải chọn cancellation/close theo policy.
- `markClosed` không chứng minh Server đã dừng, chỉ phản ánh Host đã thực hiện bước đóng tương ứng.
- Java `Duration.toNanos()` có thể overflow với duration quá lớn; giới hạn `maxWait` ở cấu hình thực tế.
- Một callback async không được release permit khi future vừa được tạo. Cần dùng `whenComplete` hoặc callback terminal tương đương, với tracking cancellation chính xác.
- Tool ghi đã vào gateway trước drain có thể commit **sau khi Client timeout**; gate không rollback tác dụng phụ.

### 6.1. Async callback: giữ permit đến terminal completion

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.function.Supplier;

final class AsyncGateAdapter {

    private final ToolDrainGate gate;

    AsyncGateAdapter(ToolDrainGate gate) {
        this.gate = gate;
    }

    <T> CompletionStage<T> run(
            Supplier<? extends CompletionStage<T>> start) {

        ToolDrainGate.Permit permit = gate.enter();
        try {
            CompletionStage<T> stage = start.get();
            if (stage == null) {
                throw new IllegalStateException("Async stage null");
            }
            return stage.whenComplete((result, failure) ->
                    permit.close());
        } catch (RuntimeException | Error ex) {
            permit.close();
            throw ex;
        }
    }
}
```

**Cảnh báo về cancellation:** `CompletionStage` có thể hoàn tất theo cancellation ở phía Host dù transport hoặc Server vẫn chạy. Permit ở đây theo dõi **thời gian chờ Host**, không đảm bảo Server request đã kết thúc. Muốn đếm request thực tế bên Server, phải có metric/tracking **ở Server** và chính sách reconciliation.

## 7. Chia deadline shutdown và deadline của request

Đặt `shutdownGracePeriod=30s` **không có nghĩa** mỗi tool còn 30 giây. Nếu shutdown bắt đầu khi một request đã mất 18 giây và budget ban đầu của nó là 20 giây, thời gian còn lại của request chỉ khoảng 2 giây, dù grace period còn 30 giây.

Một công thức:

```text
effectiveWorkBudget =
    min(remainingRequestDeadline,
        remainingShutdownGraceDeadline,
        configuredToolMaximum)
```

Với công việc đọc không thể hoàn tất trong budget còn lại, Host có thể trả thông báo thiếu dữ liệu và thử hủy. Với công việc ghi có outcome chưa rõ, không tự retry trong khoảng grace chỉ để có response cho người dùng.

### 7.1. Ví dụ ngân sách 40 giây ở cấp process

| Giai đoạn | Ngân sách tối đa minh họa | Hành động |
| --- | ---: | --- |
| Quiesce/readiness | 3 giây | Chặn new calls, ngừng nhận thêm traffic. |
| Drain ongoing work | 25 giây | Chờ các invocation đã nhận; ưu tiên hoàn thành an toàn. |
| Cancel/reconcile preparation | 5 giây | Gửi cancel best effort, ghi durable status UNKNOWN khi cần. |
| Close/cleanup | 5 giây | Đóng sessions/transports/process owned. |
| Dự phòng | 2 giây | Flush telemetry và overhead. |
| **Tổng** | **40 giây** | Chính sách ứng dụng minh họa, không phải mặc định Spring Boot/MCP. |

Các giai đoạn có thể dùng ít hơn quota; phần còn lại có thể được phân phối hợp lý. **Không cho mỗi giai đoạn toàn bộ 40 giây**, vì tổng sẽ vượt `terminationGracePeriodSeconds` của nền tảng.

### 7.2. Đồng hồ đơn điệu và giới hạn tuyệt đối

Dùng clock đơn điệu trong process để tính thời gian còn lại. Nếu cần truyền deadline đến service khác, dùng cơ chế application/transport hỗ trợ và xử lý clock skew; **không giả định `tools/call` có trường JSON-RPC chuẩn `shutdownDeadlineMs`**.

Một tính toán đáng tin:

```text
shutdownStartedAt = monotonicNow()
shutdownDeadline = shutdownStartedAt + configuredGrace

beforeEachDrainWait:
    remaining = max(0, shutdownDeadline - monotonicNow())
    if remaining == 0:
        escalateToCancelAndCleanup()
```

Nếu terminate signal từ nền tảng đến muộn hoặc preStop hook đã tiêu thời gian, ứng dụng phải coi **grace thực tế có thể ngắn hơn cấu hình**.

## 8. Phân loại in-flight MCP requests theo tính chất và kết quả

Không nên áp chung một chính sách “hủy mọi request” cho tất cả tools.

| Loại yêu cầu | Ví dụ | Khi nhận shutdown | Khi hết grace |
| --- | --- | --- | --- |
| **Discovery/đọc catalog** | `tools/list`, `resources/list`, `prompts/list`. | Ngừng khởi động refresh mới; cho việc gần xong hoàn tất nếu hữu ích. | Hủy, bỏ snapshot chưa hoàn chỉnh, không publish partial. |
| **Đọc resource** | `resources/read`. | Có thể drain ngắn nếu user còn chờ và được quyền. | Hủy/đóng; không gửi dữ liệu stale cho request khác. |
| **Tool chỉ đọc** | `orders.lookup`, `catalog.search`. | Có thể chờ trong budget. | Cancel best effort; fallback an toàn nếu policy cho phép. |
| **Tool ghi có idempotency** | `orders.cancel` với operation ID. | Ưu tiên xác minh outcome; không tạo attempt khác. | Ghi `UNKNOWN`/reconcile; dùng khóa giao dịch bền vững. |
| **Tool ghi không idempotency** | `email.send` legacy. | Không retry mù; giảm khả năng tác dụng phụ lặp. | Cần kiểm tra backend hoặc can thiệp nghiệp vụ. |
| **Tool tương tác ngược** | Elicitation/sampling khi phiên bản hỗ trợ. | Ngăn mở tương tác mới; xử lý yêu cầu đang chờ theo policy. | Hủy best effort; không tự xác nhận thay người dùng. |
| **Streaming/SSE** | Streamable HTTP response. | Ngừng bắt đầu stream mới; kết thúc luồng hiện tại có giới hạn. | Close stream đúng cách, không coi transport close là rollback. |

### 8.1. Cách xử lý khi tool ghi hết thời gian chờ

Giả sử Host đã gửi:

```json
{
  "jsonrpc": "2.0",
  "id": 71,
  "method": "tools/call",
  "params": {
    "name": "orders.cancel",
    "arguments": {"orderId": "DH-2048"}
  }
}
```

Nếu Client timeout hoặc disconnect trước response, Server/backend **có thể vẫn hoàn tất hủy**. JSON-RPC `id=71` chỉ ghép request/response, không phải idempotency key. Một operation ID do ứng dụng/backend quản lý phải được ràng buộc với caller/action/order và được lưu bền vững nếu chính sách đòi exactly-once-like behavior.

Luồng an toàn:

```text
before execution:
    generate/persist trusted operationId and intent
    authorize caller + target + state
    call backend using idempotency contract where supported

on shutdown/transport failure:
    if confirmed completed -> record SUCCESS
    else if confirmed rejected before effect -> record FAILED
    else -> record UNKNOWN; schedule reconciliation via durable mechanism

after restart:
    query backend by trusted operationId/transaction status
    do NOT blindly replay a write based only on MCP timeout
```

**Cần nói chính xác:** idempotency không tự tạo **exactly-once delivery** trên mạng. Nó là biện pháp để xử lý yêu cầu lặp an toàn theo hợp đồng backend; cần kiểm tra việc lưu trạng thái, TTL của key, phạm vi và atomicity của transaction.

### 8.2. Khi model cuối còn đang tổng hợp

Có thể tool đã thành công nhưng `ChatClient` chưa tạo câu trả lời cuối. Shutdown không nên replay tool ghi chỉ vì model cuối bị cắt. Host có thể lưu kết quả tool có cấu trúc đã xác minh và hiển thị trạng thái “đã thực hiện” hoặc “chưa xác nhận” theo bằng chứng nghiệp vụ, không để câu chữ do model quyết định trạng thái giao dịch.

## 9. Cancellation trong MCP: best effort và khả năng phản hồi tới muộn

Một số phiên bản MCP hỗ trợ thông báo hủy request đang xử lý:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/cancelled",
  "params": {
    "requestId": 71,
    "reason": "Host shutting down"
  }
}
```

Đây là **notification**, không phải JSON-RPC request cần `result`. `requestId` chỉ tới request MCP cần hủy; không tự hủy transaction nghiệp vụ bên thứ ba.

### 9.1. Các khả năng thực tế

- Client có thể gửi notification khi transport còn hoạt động và SDK hỗ trợ.
- Server có thể nhận rồi dừng handler nếu handler/SDK có cơ chế cancellation.
- Server có thể đã commit trước khi notification tới.
- Kết nối có thể đã đóng nên Server **không nhận được** tín hiệu.
- Client có thể hủy future cục bộ, nhưng backend vẫn chạy.
- Server có thể gửi response muộn mà Client không còn pending request để nhận.

**Vì vậy shutdown coordinator phải quan sát và ghi kết quả theo mức độ chắc chắn**; không kết luận “đã hủy tool” khi chỉ biết “đã gửi yêu cầu cancellation”.

### 9.2. Các outcome cần phân biệt

| Outcome nội bộ | Ý nghĩa | Hành động hậu shutdown |
| --- | --- | --- |
| `SUCCESS_CONFIRMED` | Backend/tool trả bằng chứng thành công và hợp đồng hợp lệ. | Không retry; dùng kết quả đã xác minh. |
| `FAILED_CONFIRMED` | Biết chắc lỗi xảy ra trước side effect hoặc backend đã xác minh không commit. | Có thể thông báo thất bại, retry theo policy nếu thật sự an toàn. |
| `CANCEL_REQUESTED` | Đã phát tín hiệu hủy. | Chưa kết luận nghiệp vụ; chờ xác minh thêm nếu cần. |
| `UNKNOWN` | Không có bằng chứng chắc đã commit hay chưa. | Reconcile qua backend; không replay mù. |
| `DENIED_BEFORE_EXECUTION` | Host/Server từ chối trước khi phát tool call/side effect. | Không có giao dịch từ request này; log policy event. |

Đây là **các trạng thái của ứng dụng**, không phải enum chuẩn MCP.

## 10. Spring Boot webserver graceful shutdown: phạm vi thật sự

Spring Boot hỗ trợ graceful shutdown cho embedded web server trong các phiên bản phù hợp. Một cấu hình minh họa:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

**Điểm phải hiểu:**

1. Cấu hình này chủ yếu điều khiển **web server lifecycle và các phase của Spring application context** theo phiên bản Spring Boot đang dùng.
2. Nó **không tự thay thế** một gate theo dõi `ToolCallback`, `McpClient` hoặc STDIO process.
3. Nó **không bảo đảm** mọi outbound MCP request, model call hay background scheduler ngừng đúng hạn.
4. Một ứng dụng không dùng embedded web server (ví dụ MCP STDIO Server) vẫn cần vòng đời và cleanup của chính transport/process.
5. Nếu nhiều beans có thứ tự phụ thuộc, cần thiết kế phase/lifecycle sao cho **ngừng nhận việc mới trước khi dừng những dependency đang phục vụ việc cũ**.

### 10.1. Readiness và liveness không phải một khái niệm

- **Readiness:** instance có nên nhận **công việc mới** hay không? Khi bắt đầu drain, thường chuyển về không sẵn sàng.
- **Liveness:** process có còn hoạt động và có khả năng phục hồi hay không? Trong giai đoạn drain, process vẫn sống để hoàn thành request.
- **Shutdown status:** biểu diễn state nội bộ như `DRAINING`, `CLOSING`, `CLOSED`.

Không làm liveness fail ngay khi bắt đầu drain nếu hạ tầng sẽ kill process sớm và phá giai đoạn chờ. Nên dùng readiness/endpoint routing để giảm request mới, kết hợp execution gate vì propagation không tức thì.

Spring Boot Actuator có health probes tùy phiên bản và cấu hình. **Không tự giả định cứ bật Actuator thì readiness đã phản ánh `ToolDrainGate` custom**; cần khai báo/đấu nối chính sách trạng thái và test endpoint thực tế.

### 10.2. Vì sao chỉ dùng `@PreDestroy` có thể chưa đủ?

`@PreDestroy` có thể hữu ích cho cleanup, nhưng nếu tất cả logic drain đến lúc bean bị destroy mới chạy, những thành phần khác có thể đã bị đóng theo thứ tự phụ thuộc hoặc background callback vẫn đang nhận việc.

Cần tổ chức việc dừng nhận request, chờ request đang chạy và đóng dependencies theo thứ tự. Spring có cơ chế lifecycle như `SmartLifecycle` và shutdown phases; phải đối chiếu contract `stop()`/`stop(Runnable)` và dependency order theo release, tránh thực hiện một blocking wait dài trong callback không thích hợp.

### 10.3. Mapping tới lifecycle Spring (pseudocode)

```text
onApplicationShutdownRequested:
    readiness = NOT_READY
    hostMcpGateway.beginDrain()
    inboundMcpServerGate.beginDrain()
    backgroundCatalogRefresh.stopAcceptingWork()

    awaitInFlightWithinDeadline()
    bestEffortCancelAndPersistUnknownOutcomes()
    closeMcpClientConnections()
    closeOwnedStdioProcesses()
    closeMcpServerTransportsAndSessions()
    releaseMetricsAndExecutors()
    lifecycleCallbackComplete()
```

Đây là **trình tự ứng dụng**, không phải chữ ký API của Spring AI/MCP SDK. Đặc biệt, nếu một MCP Server đang cần outbound MCP Client để hoàn thành inbound handler đã chấp nhận, **đừng đóng outbound Client trước khi handler đó kết thúc**.

## 11. Spring `SmartLifecycle`: điều phối theo phase có kiểm soát

`SmartLifecycle` là một điểm mở rộng vòng đời của Spring Framework; các bean có thể cung cấp `start()`, `stop()`, `stop(Runnable callback)`, `isRunning()` và `getPhase()`. Khi Spring context dừng, thứ tự dừng thường liên quan phase và phụ thuộc giữa các bean. Cần test trên đúng Boot/Framework release.

Một adapter ứng dụng có thể:

- nhận tín hiệu stop;
- chuyển `ToolDrainGate` sang `DRAINING` ngay;
- kích hoạt một tác vụ cleanup có thời hạn;
- **gọi callback đúng một lần khi stop hoàn tất**.

**Không làm callback được gọi ngay trước khi drain thật kết thúc**, vì Spring có thể tiếp tục destroy dependencies sớm. Ngược lại, nếu callback không được gọi trong giới hạn của framework, context shutdown có thể kẹt hoặc bị timeout.

Pseudocode:

```java
// Khung minh họa, không phải chương trình Spring đầy đủ.
class HostMcpLifecycle /* implements SmartLifecycle */ {
    // Fields: ToolDrainGate, coordinator, running state, etc.

    void stopWithCallback(Runnable callback) {
        gate.beginDrain();  // phải xảy ra trước khi scheduling cleanup

        // Executor còn sống và được quản lý bởi ứng dụng.
        shutdownExecutor.execute(() -> {
            try {
                coordinator.drainCancelCloseWithinDeadline();
            } finally {
                callback.run(); // đúng một lần trong lifecycle adapter
            }
        });
    }
}
```

**Điểm chưa giải quyết trong pseudocode:** cần xử lý executor từ chối task lúc shutdown, exception, đồng bộ stop lặp, giới hạn thời gian và bảo đảm callback không được gọi nhiều lần. Đồng thời Spring `SmartLifecycle` chạy trên môi trường chịu timeout phase của context: operation drain phải có deadline **ngắn hơn** thời gian tổng mà framework/nền tảng cho phép.

## 12. STDIO MCP Server: kết thúc tiến trình con đúng ownership

STDIO thường được dùng để chạy MCP Server nội bộ bằng một command có `arguments`, `environment` và `working directory`. Client truyền JSON-RPC qua stdin/stdout; Server phải dành stdout cho thông điệp giao thức, còn log thông thường nên đưa tới stderr.

```text
Spring AI Host
  ├── MCP Client (STDIO transport)
  │     ├── stdin  -> JSON-RPC yêu cầu
  │     ├── stdout <- JSON-RPC response/notification
  │     └── stderr <- diagnostics của process con
  └── owned MCP Server child process
```

### 12.1. Quy trình STDIO close có kiểm soát

1. **Quiesce Host callback:** đừng để model/scheduler tạo `tools/call` mới tới Client này.
2. **Ngừng hoạt động khám phá:** dừng refresh `tools/list`/`resources/list`/`prompts/list` đang chạy, không publish metadata dở dang.
3. **Drain những call đã chấp nhận:** đợi trong giới hạn, hoặc hủy nếu chính sách cho phép.
4. **Đóng MCP Client/STDIO transport bằng lifecycle API của SDK**: để SDK cleanup pending futures và I/O.
5. **Đóng stdin/luồng liên quan theo ownership và SDK**: EOF có thể báo Server rằng đầu đọc đã kết thúc.
6. **Đợi tiến trình con thoát với timeout hữu hạn**.
7. Nếu process thuộc quyền quản lý của Host và không thoát, **escalate termination** đúng PID/process handle, có giới hạn, rồi xác nhận exit.
8. Dọn stderr reader, log collector, streams và OS handles; không để process zombie hoặc orphan.

**Không tự tạo một JSON-RPC `shutdown`** rồi gửi cho Server vì không có một phương thức shutdown phổ quát trong mọi phiên bản MCP. Cơ chế đóng nằm ở transport/SDK và ownership của tiến trình.

### 12.2. EOF, crash và close có chủ đích khác nhau

| Sự kiện STDIO | Cần ghi nhận |
| --- | --- |
| Client chủ động đóng transport sau drain. | Shutdown expected; không xếp thành lỗi production nếu đúng lịch. |
| Process Server thoát bất ngờ khi READY. | Transport failure; in-flight requests có outcome chưa rõ. |
| Process thoát giữa `initialize`. | Handshake failed; không phát callback mới. |
| Process thoát giữa `tools/call` đọc. | Lỗi không có response; có thể retry có điều kiện nếu policy cho phép. |
| Process thoát giữa `tools/call` ghi. | UNKNOWN tới khi backend xác minh; không retry mù. |
| Process không thoát sau close. | Resource leak/timeout shutdown; terminate đúng process owned. |
| Server ghi log thường lên stdout. | Có thể phá JSON-RPC framing, không đơn thuần là timeout. |

Không có quy tắc hệ điều hành duy nhất cho việc terminate process: Windows và các hệ Unix xử lý signals, children và process groups khác nhau. Integration test cần dựa trên kết quả: process đã thoát, handles được giải phóng và không kill tiến trình ngoài quyền sở hữu.

### 12.3. Trường hợp MCP Server STDIO là công cụ riêng của user

Một IDE/desktop Host có thể spawn một Server STDIO theo phiên làm việc. Nếu user đóng một tab nhưng cùng Server còn phục vụ phiên khác của ứng dụng, **không được dừng process ngay** nếu lifecycle thực tế là shared. Nên quản lý reference count/owner ở lớp process manager đáng tin, không suy quyền sở hữu chỉ từ việc Client có transport tới process.

## 13. Streamable HTTP: đóng stream, connection và MCP session là ba việc khác

Với **Streamable HTTP** trong các phiên bản MCP hỗ trợ, JSON-RPC được truyền qua HTTP. Phản hồi có thể sử dụng những cơ chế đáp ứng được đặc tả/SDK (gồm stream khi phù hợp). Một số Server hỗ trợ **stateful sessions**, số khác chạy **stateless**.

### 13.1. Ba tầng đóng ở HTTP

| Tầng | Đối tượng | Đóng có tác dụng gì? |
| --- | --- | --- |
| **HTTP request/stream** | Một POST/response stream. | Kết thúc một request/stream; Server handler có thể vẫn tiếp tục. |
| **HTTP transport/client** | Connection pool, network resources của MCP Client. | Ngừng gửi/nhận trên Client; **không mặc nhiên xóa session Server**. |
| **MCP session** | Trạng thái mà Server cấp, có thể có `Mcp-Session-Id`. | Termination theo đặc tả và hỗ trợ của Server; có thể cần HTTP DELETE. |

Nếu Server **stateless**, không có `Mcp-Session-Id` để xóa. Nếu Server **stateful**, Client cần giữ session ID theo quy tắc phiên bản và không tái dùng session đã bị terminated.

`Mcp-Session-Id` **không phải token xác thực** và không thay kiểm tra HTTP auth. Dù log session ID có thể gây khó kiểm soát, tuyệt đối không coi header này là bằng chứng caller có quyền.

### 13.2. Termination bằng HTTP DELETE có điều kiện

Trong chế độ và phiên bản có hỗ trợ session termination, một Client **có thể** gửi HTTP DELETE tới MCP endpoint, kèm session headers được yêu cầu. Tùy Server/SDK, request này có thể được hỗ trợ hoặc bị từ chối.

**Không suy ra** rằng mọi Streamable HTTP Server phải chấp nhận DELETE, hoặc một phản hồi lỗi HTTP của DELETE tự chứng minh Server vẫn đang xử lý business requests.

Ứng dụng nên:

- Kiểm tra transport/version đang dùng và session thực tế có tồn tại.
- Dùng SDK/API session termination phù hợp nếu có.
- Xử lý Server không hỗ trợ một cách hữu hạn, không retry vô hạn.
- Dọn client-side resources ngay cả khi remote session termination không xác minh được.
- Để Server có session expiry và cleanup phù hợp khi Client mất kết nối đột ngột.

### 13.3. Shutdown khi còn stream dài

Một stream vẫn gửi dữ liệu có thể **không vi phạm idle timeout**, nhưng vẫn cần hard deadline của workflow/shutdown.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant H as Spring AI Host
    participant C as MCP Client HTTP
    participant S as MCP Server HTTP
    participant D as Backend
    U->>H: Yêu cầu cần tool
    H->>C: tools/call
    C->>S: POST MCP request
    S->>D: Downstream operation
    Note over H,S: Host bắt đầu DRAINING
    H->>H: Chặn tool mới
    H->>C: Chờ/cancel trong grace
    alt Backend trả kết quả kịp hạn
        D-->>S: Result
        S-->>C: MCP response
        C-->>H: Kết quả đã xác minh
    else Hết grace/mất kết nối
        H-->>C: Cancel best effort
        C-->>S: Cancellation nếu transport/SDK hỗ trợ
        Note over S,D: Backend có thể vẫn commit
    end
    H->>C: Close session/transport phù hợp
    H-->>U: Kết quả có chứng cứ hoặc trạng thái chưa rõ
```

### 13.4. HTTP keepalive và proxy

Khi rolling restart, load balancer có thể vẫn định tuyến các request mới tới pod đang drain trong khoảng trễ cập nhật endpoint. Cần **execution gate** tại Server để xử lý chứ không dựa hoàn toàn vào readiness hoặc việc đóng keepalive.

Proxy idle timeout, ingress request timeout, MCP Client request timeout và termination grace **là các đồng hồ khác nhau**. Một session HTTP có thể sống lâu qua nhiều requests, nhưng mỗi lời gọi tool vẫn cần deadline và permission riêng.

## 14. Shutdown của MCP Server: inbound requests và downstream dependencies

Khi ứng dụng **tự cung cấp MCP Server** cho các MCP Clients khác, phải bảo vệ chiều inbound.

### 14.1. Năm vấn đề cần giải quyết

1. **Ngừng nhận new calls:** readiness + Server-side gate, tùy transport handler.
2. **Chờ handlers đã bắt đầu:** theo dõi Server in-flight requests riêng với Client in-flight attempts.
3. **Hoàn thành hoặc hủy tác vụ có deadline:** ngừng đọc queue khi không còn đủ ngân sách.
4. **Không đóng downstream pool quá sớm:** handler đang thực thi có thể còn cần Orders/Payments API.
5. **Đóng Server transport/session sau drain:** không kill HTTP service dùng chung khi chỉ một Client rời đi.

Một handler có thể có:

```text
MCP Server receives tools/call
  -> Server gate.enter()
  -> authenticate caller
  -> validate arguments and business authorization
  -> invoke backend with deadline
  -> serialize CallToolResult or error
  -> Server gate.leave()
```

Nếu callback trả kết quả async, release permit khi **I/O/handler hoàn tất thực sự**, không phải ngay khi trả một publisher hoặc future.

### 14.2. Khi Server từ chối request mới lúc draining

Cách biểu diễn lỗi phụ thuộc transport và lớp từ chối:

- HTTP gateway có thể từ chối request mới bằng phản hồi HTTP phù hợp (`503 Service Unavailable` và `Retry-After` nếu chính sách/hạ tầng hỗ trợ); đây là **transport-level admission control**.
- MCP request đã tới handler có thể nhận lỗi JSON-RPC hoặc kết quả tool lỗi theo API/SDK và quy tắc ứng dụng.
- Nếu connection đã đóng, Client có thể nhận transport exception/EOF thay vì JSON-RPC response.

**Không giả định một error code JSON-RPC “SHUTTING_DOWN” chuẩn bắt buộc** cho mọi Server. Điều quan trọng là có hợp đồng lỗi rõ, không tạo kết quả `isError=false` giả và không nhận thêm side effect khi DRAINING.

### 14.3. Không làm mất dấu request sau khi trả response

Server handler có thể spawn một job bất đồng bộ rồi trả “accepted”. Nếu business job tiếp tục chạy sau khi HTTP/MCP handler kết thúc, counter `inFlight` của handler có thể về 0 nhưng **công việc nghiệp vụ vẫn còn**.

Với workflow nền dài, cần **job manager bền vững**, trạng thái `ACCEPTED/RUNNING/SUCCEEDED/FAILED` và cơ chế chuyển giao trên restart. Không lấy `handler.inFlight=0` làm bằng chứng toàn bộ tác vụ nền đã kết thúc.

## 15. Spring AI ChatClient và ToolCallback: chặn thực thi tại request time

Spring AI có thể tự thực thi `ToolCallback` khi model trả tool call. Khi shutdown, điều quan trọng không phải model có “biết” ứng dụng đang dừng, mà là **có gate bằng code trước khi callback bắt đầu I/O**.

### 15.1. Điểm chặn trước model, trước callback và trước backend

| Điểm | Hành động | Điều nó không thay thế |
| --- | --- | --- |
| **Trước vòng model mới** | Khi DRAINING, không mở thêm workflow có thể cần tool. | Không thay chặn một callback được tạo từ model call trước đó. |
| **Tạo danh sách tools cho model** | Chỉ cấp callback tới Server READY, theo caller và scope. | Không thay kiểm tra quyền trước thực thi. |
| **Ngay trước `ToolCallback` execution** | Gate state + permission + deadline + connection epoch. | Không thay Server-side authorization. |
| **MCP Server handler** | Recheck caller, tenant, operation state và deadline. | Không tự giải quyết Host reconnect/late responses. |
| **Backend transaction commit** | Kiểm tra trạng thái nghiệp vụ, idempotency và quyền còn hiệu lực. | Không được bỏ qua vì tool metadata “read-only”. |

Nếu model đề xuất `orders.cancel` sau thời điểm `DRAINING`, Host phải từ chối **trước khi gửi `tools/call`**, dù model đã thấy tool definition lúc phiên còn READY.

### 15.2. Callback cũ và connection epoch

Một Host có thể refresh danh mục khi Server gửi `notifications/tools/list_changed`, hoặc sau reconnect. Lúc shutdown/restart, callback đã tạo trước đó có thể vẫn nằm trong một `ChatClient` hoặc workflow dài.

Khóa an toàn:

```text
ConnectionRef = (configuredServerId, connectionEpoch)
ToolRef = (configuredServerId, originalMcpToolName, catalogGeneration)
```

`connectionEpoch` và `catalogGeneration` ở đây là **thông tin Host tự quản lý**, không phải trường chuẩn của MCP. Callback nên xác minh connection epoch hiện hành **ngay trước execution**, không chỉ tại thời điểm tạo callback.

Một Server bên ngoài có `serverInfo.name="orders-prod"` không được làm Host nhầm nó thành Server nội bộ cấu hình. Nếu Server A đã CLOSED mà Server B còn READY, chỉ ngăn calls thuộc Server A; không vô hiệu hóa cả registry vì một tool name bị trùng.

### 15.3. Dừng refresh và watchers

Trong giai đoạn drain:

- Ngừng tự động `tools/list`, `resources/list`, `prompts/list` refresh.
- Nếu Server gửi `list_changed`, không bắt đầu refresh mới trên Client sắp đóng.
- Không publish snapshot dở dang hoặc response từ epoch cũ.
- Dọn listeners/subscriptions và executors theo ownership.
- Đảm bảo việc cập nhật callback registry nguyên tử theo yêu cầu mới.

Không lấy việc dừng event listener làm bằng chứng request đang chạy đã hoàn tất.

## 16. Kubernetes rolling update: readiness, SIGTERM và thời gian kết thúc

Một deployment dùng Kubernetes thường cập nhật pod bằng rolling update. Tuy nhiên, cơ chế này **không hiểu nội dung MCP tools/call**, không tự biết request nào là hoàn tiền hay hủy đơn. Ứng dụng phải cung cấp cơ chế quiesce/drain riêng.

### 16.1. Thứ tự cần xét

Một luồng thường gặp khi một pod bị terminate:

1. Pod được đánh dấu terminating và endpoint/routing có thể được cập nhật **bất đồng bộ**.
2. Nếu có `preStop` hook, hook chạy trong termination grace period.
3. Container runtime gửi tín hiệu dừng chính, thường là SIGTERM.
4. Spring context/web server bắt đầu quy trình shutdown, nếu process nhận tín hiệu và xử lý đúng.
5. Khi hết grace, nền tảng có thể buộc dừng container; không bảo đảm callback cleanup hoàn tất.

**Kubernetes termination grace bắt đầu trong quy trình termination và bao gồm thời gian preStop**; không cộng thêm toàn bộ preStop time vào deadline như một khoảng miễn phí. Trên thực tế cần dành **dự phòng** cho endpoint propagation, hook, app drain và resource cleanup.

### 16.2. Ví dụ cấu hình triển khai (minh họa)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: spring-ai-mcp-host
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: spring-ai-mcp-host
  template:
    metadata:
      labels:
        app: spring-ai-mcp-host
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: host
          image: registry.example.internal/spring-ai-mcp-host:1.2.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
```

Đây chỉ là **ví dụ deployment**, không phải cấu hình sẵn sàng dùng nguyên trong sản xuất. Cần xác minh endpoint Actuator có bật/được bảo vệ, probe chính xác, resources, startup thời gian, TLS/ingress, network và app-specific drain.

Với thời gian nền tảng 60 giây, một ứng dụng có thể đặt budget tự drain **ngắn hơn**, chẳng hạn 40 giây, để còn thời gian cho SIGTERM propagation, transport cleanup và telemetry. **Không đặt shutdown của Spring Boot, gate, MCP Client và backend mỗi bên 60 giây nối tiếp**, vì tổng vượt termination grace.

### 16.3. Readiness false không thể thay execution gate

Khi readiness chuyển false, hệ thống routing có thể cần thời gian để ngừng gửi requests tới pod. Các kết nối đã thiết lập hoặc request đang trên đường đi vẫn có thể tới. Do đó:

- Stop accepting new MCP calls bằng gate tại Host/Server.
- Trả lỗi có kiểm soát nếu request đến sau quiesce.
- Giữ grace period cho công việc đã nhận trước mốc drain.
- Không mở thêm process/connection mới khi đang shutdown.

Một `preStop sleep` cố định đôi khi được dùng để tạo độ trễ cho endpoint propagation, nhưng **không nên là biện pháp duy nhất**: nó tiêu hao termination grace và không bảo đảm load balancer đã ngừng định tuyến. Cần đo và test theo môi trường triển khai thật.

### 16.4. Liveness trong lúc draining

Liveness không đồng nghĩa readiness. Một instance đang drain có thể vẫn **healthy enough to finish existing work**. Nếu liveness probe bị làm fail ngay khi drain, runtime có thể kill sớm và phá quy trình. Cần thiết kế readiness phản ánh ngừng nhận new traffic, còn liveness phản ánh tiến trình thực sự bị kẹt/không phục hồi, theo chính sách orchestration.

## 17. Stateful session và rolling upgrade của MCP Server HTTP

Một MCP Server **stateful** có thể gắn phiên với một instance cụ thể hoặc một kho session có thể chia sẻ. Khi rolling update:

- Client có thể tiếp tục gửi session ID tới endpoint nhưng load balancer chuyển request sang pod mới **không biết session đó**.
- Pod cũ có thể dừng trong khi client còn pending `tools/call`.
- Session termination có thể xảy ra trước khi Client nhận response cuối.
- Một Server mới có thể công bố capabilities/tool schemas khác Server cũ.

### 17.1. Ba chiến lược session

| Chiến lược | Điều kiện | Rủi ro và test |
| --- | --- | --- |
| **Session affinity/sticky routing** | Hạ tầng giữ request của session tới đúng instance còn sống. | Pod terminating vẫn có thể làm session mất; cần reconnect và grace. |
| **External/shared session state** | Server/SDK thực sự hỗ trợ chia sẻ/migrate state phù hợp. | Không chỉ sao chép session ID; cần đồng bộ state, ownership và concurrency. |
| **Stateless Server** | Workflow không cần server-side session state hoặc SDK hỗ trợ mode này. | Dễ scale hơn nhưng request vẫn cần auth/timeout và có thể mất response ghi. |

**Không giả định MCP Java SDK cung cấp session migration tự động** khi thay pod. Chỉ dùng shared session khi implementation và deployment đã kiểm chứng; nếu không, thiết kế Client reconnect/reinitialize rõ ràng.

### 17.2. Reconnect không có nghĩa replay nguyên workflow

Sau khi session cũ bị mất:

1. Tạo transport/session mới theo SDK.
2. Thực hiện `initialize`, kiểm tra `protocolVersion` và capabilities.
3. Gọi lại `tools/list`, `resources/list`, `prompts/list` khi cần và khi phiên hỗ trợ.
4. Cập nhật catalog/callbacks gắn connection epoch mới.
5. Recheck quyền caller và nội dung tool schema.
6. Với tool ghi của phiên cũ đang `UNKNOWN`, **reconcile ở backend trước**; không tự gửi lại `tools/call` chỉ vì reconnect thành công.

`notifications/tools/list_changed` chỉ báo thay đổi catalog tools trong một phiên có hỗ trợ; **không phải thông báo thương lượng lại capabilities**. Khi Software Server thay đổi các tính năng hỗ trợ, cần quan sát `InitializeResult` của phiên mới.

### 17.3. Protocol version và triển khai hỗn hợp

Trong rolling update, Clients cũ và Server mới có thể hoạt động cùng lúc. Cần chạy compatibility matrix theo **MCP protocol version**, **Spring AI BOM**, **MCP Java SDK**, **Server release** và **STDIO/Streamable HTTP** mode.

`serverInfo.version` là version phần mềm do Server tự khai báo, không thay `protocolVersion`. Một Server mới vẫn có thể đổi schema/capabilities mà giữ cùng tên tool; việc Host dùng metadata cache cũ là rủi ro vận hành và bảo mật.

## 18. Điều phối nhiều MCP Servers và các dependency đang hoạt động

Một Host có thể phụ thuộc nhiều Server:

```text
ChatClient
  ├── orders-prod (Streamable HTTP)
  ├── knowledge-prod (Streamable HTTP)
  └── local-files (STDIO process)
```

Có hai tình huống:

**Shutdown toàn Host:** chặn mọi tool invocations mới, drain những lời gọi đã nhận theo từng Server, đóng các Clients theo dependency order/ownership.

**Server A lỗi hoặc cần reconnect:** chỉ quiesce calls tới A; giữ hoạt động Server B/C nếu workflow và policy cho phép.

### 18.1. Dependency ordering

Nếu Server A cần dùng Server B để hoàn tất một request đã được chấp nhận, thứ tự đóng nên:

```text
stop new requests into A
drain active A handlers that depend on B
close A -> B dependencies only when no longer needed
close transports and resources with ownership checks
```

Không đóng B trước khi A có cơ hội drain những công việc hợp lệ đang cần B. Khi có vòng phụ thuộc, cần **deadline tổng**, chống deadlock và giới hạn fallback; không đợi vô hạn để mọi bên đồng ý đóng.

### 18.2. Tách availability khỏi dữ liệu nghiệp vụ

Khi Server A đang DRAINING:

- Tool A không còn đủ điều kiện cho request mới.
- Một resource từ A đã được cache có thể được dùng **chỉ nếu** còn quyền, TTL và hợp đồng nghiệp vụ cho phép.
- Không tự lấy kết quả Server B thay cho A nếu hai nguồn có semantics khác nhau.
- Không coi việc Server B còn READY là bằng chứng mọi yêu cầu ChatClient có thể hoàn tất.

Đây là lý do nên quản lý state **theo configuredServerId**, không chỉ một flag toàn cục nếu sản phẩm có khả năng suy giảm từng phần.

## 19. Observability và vận hành shutdown

Cần quan sát **quá trình** shutdown, không chỉ một dòng log “Application stopped”.

| Metric/event của ứng dụng | Cần trả lời câu hỏi |
| --- | --- |
| `app.mcp.lifecycle.state` | Instance/connection đang ACCEPTING, DRAINING, CLOSING hay CLOSED? |
| `app.mcp.shutdown.started` | Đợt shutdown nào được yêu cầu, có thuộc rolling update không? |
| `app.mcp.shutdown.duration` | Tổng thời gian từ quiesce đến cleanup, có vượt budget không? |
| `app.mcp.tool.inflight` | Có bao nhiêu tool calls đang chạy tại Client/Server? |
| `app.mcp.tool.started/completed` | Có lời gọi mới lọt qua sau mốc drain không? |
| `app.mcp.tool.cancel_requested` | Đã thử gửi cancellation bao nhiêu lần? |
| `app.mcp.tool.outcome_unknown` | Có bao nhiêu tác vụ ghi chưa xác minh được? |
| `app.mcp.tool.late_responses` | Có response muộn bị phát hiện sau deadline/close không? |
| `app.mcp.client.connection_closes` | Bao nhiêu MCP Clients kết thúc? |
| `app.mcp.server.owned_processes` | Còn process STDIO do Host sở hữu không? |
| `app.mcp.session.termination_errors` | Remote HTTP session termination bị lỗi/hết hạn bao nhiêu lần? |
| `app.mcp.reconciliation.pending` | Số operation nghiệp vụ chờ backend kiểm tra sau shutdown. |

Tên metrics trên là **quy ước ứng dụng**, không phải những tên Spring AI/MCP tự tạo.

### 19.1. Tracing minh họa

```text
host.shutdown (grace=40s)
  ├── mark_not_ready
  ├── gateway.begin_drain (inflight_start=12)
  ├── wait_for_inflight (remaining=10)
  ├── cancel_outstanding (requested=2)
  ├── persist_unknown_outcomes (pending=1)
  ├── close_mcp_client.orders_prod
  ├── close_mcp_client.local_files
  ├── terminate_owned_stdio_process.local_files
  └── verify_cleanup
```

Các span/attributes là minh họa. Không giả định traces tự propagate qua STDIO; không đưa raw order ID, API keys, user prompt, tool arguments, `Mcp-Session-Id` hoặc customer data thành metric labels.

### 19.2. Shutdown metrics có thể chưa được flush

Nếu exporter/agent bị đóng trước khi shutdown spans/metrics được xuất, bạn có thể **không nhìn thấy kết quả** dù log trong process ghi “done”. Hãy dành một khoảng cleanup hữu hạn cho telemetry và dùng **backend/audit bền vững** đối với các giao dịch quan trọng; đừng dựa vào việc metric đã scrape để chứng minh transaction thành công.

### 19.3. Phân biệt graceful stop với crash

Nếu process mất điện hoặc OOM, `@PreDestroy` và `SmartLifecycle.stop` có thể không chạy; không có metric `shutdown.started` không có nghĩa ứng dụng không bị terminate. Dùng thêm container termination status, platform events, liveness/restarts và transactional reconciliation để điều tra.

## 20. Java/JUnit 5: kiểm tra gate chống nhận việc mới trong lúc drain

Đoạn test minh họa dùng `ToolDrainGate` ở mục 6. Nó kiểm tra:

- request đã vào trước shutdown được giữ trong counter;
- sau `beginDrain()`, request mới bị chặn;
- `awaitEmpty()` timeout khi còn permit;
- khi permit release, drain hoàn tất;
- gọi `markClosed()` chỉ sau drain.

```java
import org.junit.jupiter.api.Test;

import java.time.Duration;
import java.util.concurrent.*;

import static org.junit.jupiter.api.Assertions.*;

final class ToolDrainGateTest {

    @Test
    void stopsNewCallsAndWaitsForExistingCall() throws Exception {
        ToolDrainGate gate = new ToolDrainGate();
        ExecutorService executor = Executors.newSingleThreadExecutor();

        CountDownLatch admitted = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            Future<?> ongoing = executor.submit(() -> {
                try (ToolDrainGate.Permit ignored = gate.enter()) {
                    admitted.countDown();
                    release.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            });

            assertTrue(admitted.await(2, TimeUnit.SECONDS));
            assertEquals(1, gate.inFlight());

            gate.beginDrain();
            assertEquals(ToolDrainGate.State.DRAINING, gate.state());

            assertThrows(RejectedExecutionException.class, gate::enter);

            // Permit cũ còn giữ, không được kết luận drained.
            assertFalse(gate.awaitEmpty(Duration.ofMillis(10)));

            release.countDown();
            ongoing.get(2, TimeUnit.SECONDS);

            assertTrue(gate.awaitEmpty(Duration.ofSeconds(1)));
            assertEquals(0, gate.inFlight());

            // Trong hệ thống thật, close MCP transport trước markClosed.
            gate.markClosed();
            assertEquals(ToolDrainGate.State.CLOSED, gate.state());

        } finally {
            release.countDown();
            executor.shutdownNow();
        }
    }

    @Test
    void releasingPermitTwiceDoesNotMakeCounterNegative()
            throws Exception {
        ToolDrainGate gate = new ToolDrainGate();

        ToolDrainGate.Permit permit = gate.enter();
        assertEquals(1, gate.inFlight());

        permit.close();
        permit.close(); // permit được thiết kế idempotent

        assertEquals(0, gate.inFlight());
        gate.beginDrain();
        assertTrue(gate.awaitEmpty(Duration.ZERO));
    }
}
```

Đây là **unit test của gate**; nó không chứng minh MCP Client thật dừng được network I/O hoặc HTTP session đã bị xóa. Bài test tích hợp cần sử dụng Server/Client thử nghiệm, kiểm tra `tools/call` trên wire và trạng thái tài nguyên sau close.

### 20.1. Test race tại ranh giới drain

Một tình huống concurrency cần test bằng barrier:

```text
given Thread A chuẩn bị gọi gate.enter()
and Thread B chuẩn bị gate.beginDrain()

when hai thread được thả đồng thời

then mỗi invocation:
    either được nhận trước linearization point và được tính inFlight
    or bị từ chối sau khi gate đã DRAINING
and không có request vừa vượt gate vừa không được đếm
```

Không chỉ chạy test một lần rồi coi race đã được chứng minh. Có thể dùng concurrency stress tests lặp lại nhiều lần, nhưng **không dùng sleep làm công cụ đồng bộ chính**.

### 20.2. Test async permits

Với callback trả `CompletionStage` hoặc reactive publisher, test riêng:

- Permit vẫn được giữ khi future/publisher chưa terminal.
- Thành công, exception và cancellation đều đi qua cleanup đúng một lần.
- Future completion sớm **không được hiểu** như Server đã rollback/hoàn thành nếu transport chưa xác minh.
- Nếu `whenComplete` phát exception trong callback cleanup, log rõ; không làm mất outcome chính của request.
- Shutdown không bị kẹt vô hạn nếu một async stage không bao giờ terminal; phải có deadline/cancellation.

## 21. Ma trận integration test và fault injection khi shutdown

Tốt nhất dùng **MCP Client + Server test thực**, fake backend, scripted delays/transport failures và spy quan sát số lần `tools/call`. Các ca trạng thái nghiệp vụ nên có data store giả hoặc backend test cung cấp operation ID/idempotency.

| ID | Tình huống | Assertion bắt buộc |
| --- | --- | --- |
| SH-01 | Shutdown khi không có calls. | Quiesce, close và verify hoàn tất trong deadline. |
| SH-02 | Một tool đọc đang chạy. | Chờ hoàn tất nếu còn grace; không gửi call mới. |
| SH-03 | Một tool đọc quá lâu. | Grace hết, cancellation best effort, không treo vô hạn. |
| SH-04 | Một tool ghi đã commit nhưng response mất. | Outcome UNKNOWN/reconcile, không retry mù. |
| SH-05 | Model cuối timeout sau tool ghi thành công. | Không replay tool, hiển thị trạng thái dựa trên bằng chứng. |
| SH-06 | Model đề xuất tool sau quiesce. | Execution gate từ chối trước khi gửi `tools/call`. |
| SH-07 | Callback cũ còn trong `ChatClient`. | Không dùng connection epoch CLOSED. |
| SH-08 | `tools/list` trang 2 đang chờ. | Không publish snapshot partial sau drain. |
| SH-09 | Server phát `tools/list_changed` khi CLOSING. | Không bắt đầu refresh mới. |
| SH-10 | Hai threads enter/drain đồng thời. | Linearization đúng, counter không thiếu. |
| SH-11 | Async callback còn pending. | Permit không release sớm; deadline có giới hạn. |
| SH-12 | Exception trong callback. | Permit release đúng một lần. |
| SH-13 | Callback timeout. | Không leak counter/threads; business side effect không bị giả thất bại. |
| SH-14 | Gửi `notifications/cancelled`. | Chỉ khi hỗ trợ, không tự khẳng định rollback. |
| SH-15 | Cancel không tới Server. | Server vẫn có thể chạy; Host ghi UNKNOWN nếu cần. |
| SH-16 | Response tới muộn sau close. | Không gắn vào user/epoch khác. |
| SH-17 | STDIO Server thoát bình thường. | Owned process và handles được giải phóng. |
| SH-18 | STDIO Server không chịu thoát. | Bounded termination đúng process owned. |
| SH-19 | STDIO Server crash giữa tool ghi. | Không replay, cần backend status check. |
| SH-20 | STDIO Server ngoài quản lý, Client tự close. | Không kill process không thuộc sở hữu. |
| SH-21 | HTTP Server stateless. | Không tự bịa session ID/DELETE session. |
| SH-22 | HTTP session termination được hỗ trợ. | Kết thúc session đúng headers/version. |
| SH-23 | HTTP DELETE session không hỗ trợ. | Cleanup local, không retry DELETE vô hạn. |
| SH-24 | HTTP session hết hạn trước close. | Không tái dùng session; cleanup và reconnect đúng. |
| SH-25 | HTTP stream còn hoạt động. | Drain/cancel/close trong budget, không giữ stream vô hạn. |
| SH-26 | Proxy vẫn gửi request tới pod DRAINING. | Server-side gate từ chối new calls có kiểm soát. |
| SH-27 | Rolling update với 3 replicas. | Pod mới READY trước khi pod cũ cuối cùng rời traffic theo policy. |
| SH-28 | Liveness bị fail khi drain. | Test phát hiện pod bị kill sớm và sửa probe policy. |
| SH-29 | PreStop tiêu gần hết grace. | Test deadline thực tế, cleanup không giả hoàn tất. |
| SH-30 | K8s gửi SIGKILL khi hết grace. | Durable workflow/reconciliation xử lý sau restart. |
| SH-31 | Hai HTTP Clients dùng chung Server. | Close Client A không phá Client B. |
| SH-32 | Server A drain, Server B READY. | Host vẫn chạy B nếu workflow cho phép. |
| SH-33 | Dependency A cần B khi drain. | B chưa đóng trước khi in-flight A kết thúc. |
| SH-34 | Reconnect sau pod thay thế. | Initialize mới, protocol/capability/catalog mới. |
| SH-35 | Session stateful bị chuyển sang pod khác. | Không tự dùng session cũ nếu Server mới không biết; xử lý reconnect. |
| SH-36 | Caller bị thu hồi quyền khi chờ. | Recheck auth trước commit, không vì shutdown mà bỏ quyền. |
| SH-37 | Dữ liệu resource được cache qua restart. | Chỉ dùng khi quyền, TTL, nguồn còn hợp lệ. |
| SH-38 | Shutdown logger lộ bearer/session IDs. | Redaction hoạt động, metrics không có PII labels. |
| SH-39 | Telemetry exporter đóng quá sớm. | Test phát hiện spans mất; không coi metric là durable business audit. |
| SH-40 | Close được yêu cầu hai lần. | Không double close permit/counter hoặc làm leak. |
| SH-41 | Startup mới trong lúc instance cũ DRAINING. | Không trộn connection epochs, callback registry. |
| SH-42 | HTTP auth lỗi sau reconnect. | Không retry để vượt quyền, không chấp nhận session không xác thực. |
| SH-43 | Backend queue job tiếp tục sau handler. | Handler count=0 không bị dùng làm bằng chứng job đã xong. |
| SH-44 | Shutdown không có outbound MCP readiness. | Không công bố READY trước khi các dependencies cần thiết đã sẵn sàng. |

### 21.1. Test có bằng chứng về trạng thái backend

```text
given orderId = "DH-2048"
and trusted operationId = "op-42"
and backend commits cancellation before MCP response is lost

when Host begins shutdown and closes transport

then no second orders.cancel is sent automatically
and operation "op-42" is tracked as UNKNOWN until verified
and backend stores only one cancellation effect
and after restart reconciliation confirms the final status
```

Đây là assertion quan trọng hơn việc chỉ nhìn vào `Client.close()` đã được gọi.

### 21.2. Kiểm thử endpoint readiness và process trong môi trường thật

Một integration test triển khai có thể:

1. Gửi request tạo một tool chỉ đọc chạy chậm có latch.
2. Đánh dấu instance cần drain (qua cơ chế quản trị/test).
3. Xác minh readiness chuyển không sẵn sàng và **gate chặn request mới**.
4. Thả latch, xác minh request cũ hoàn tất.
5. Xác minh transport/process/session cleanup trong budget.
6. Khởi chạy instance mới, kiểm tra initialize/capabilities/catalog và tool call.
7. Quan sát metrics/trace/counter của giai đoạn shutdown.

Không dùng các API/phương thức ứng dụng giả làm chuẩn Spring AI; test phải dùng **cơ chế shutdown thật của phiên bản và deployment**.

## 22. Các lỗi vận hành thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Điểm kiểm tra |
| --- | --- | --- |
| Request mới vẫn lọt vào khi pod terminating. | Readiness propagation chậm, gate thiếu tại callback/Server. | Timestamp drain vs `tools/call` started, admission logs. |
| Spring Boot tắt nhưng STDIO process còn sống. | Process ownership/cleanup không đúng hoặc reader giữ handle. | Process tree, stderr/stdout handles, SDK transport close. |
| Host shutdown rất lâu dù inFlight=0. | Background jobs, HTTP pool, streaming subscription hoặc executor còn sống. | Thread/connection/active job metrics. |
| Tool ghi được thực thi hai lần sau restart. | Retry mù sau timeout, thiếu idempotency. | Operation ID, backend transaction log, retry policy. |
| Client báo session invalid sau rollout. | Stateful session gắn vào pod cũ, session không migrate. | `Mcp-Session-Id` handling, routing, reconnect logic. |
| Tool cũ vẫn xuất hiện sau Server reconnect. | Catalog snapshot/`ToolCallback` cache không refresh theo epoch. | InitializeResult, listChanged, registry generation. |
| Response muộn làm sai câu trả lời của user khác. | Pending request correlation và epoch/session isolation lỗi. | Request ID lifecycle, per-caller context. |
| Tool callback bắt đầu sau `beginDrain`. | Kiểm tra state và tăng counter không nguyên tử; đường gọi khác bypass gate. | Concurrency test, callback invocation path. |
| Graceful shutdown webserver hoạt động nhưng model còn chạy. | Webserver graceful không dừng outbound model/tool workflow. | Host workflow manager, model client cancellation. |
| Shutdown timeout ngay dù grace cấu hình dài. | PreStop/sidecar/phase timeout tiêu thời gian; deadline không phối hợp. | Kubernetes events, lifecycle phase durations. |
| HTTP DELETE session trả lỗi. | Session đã hết hạn hoặc Server không hỗ trợ mode termination. | Transport version, session policy, HTTP response. |
| Metrics báo không có in-flight nhưng backend còn job. | Chỉ đếm handler, không đếm job bền vững. | Job store/queue state, downstream tracing. |
| Pod mới READY nhưng tools vẫn chưa khả dụng. | Readiness không phụ thuộc bắt buộc vào MCP initialize/catalog. | Startup probes, configuredServer state. |
| Log không có shutdown event. | Process crash/OOM/SIGKILL, hook không chạy, telemetry không flush. | Container exit reason, node events, durable audit. |

### 22.1. Một timeline chẩn đoán

```text
22:10:00.000 Host state=ACCEPTING, inFlight=8
22:10:00.010 SIGTERM / shutdown requested
22:10:00.012 Host state=DRAINING, readiness=false
22:10:01.000 inFlight=6 (new tool attempts rejected)
22:10:10.000 inFlight=2 (one write needs reconciliation)
22:10:25.000 grace drain reached; cancel requested=1
22:10:27.000 MCP clients closing; STDIO process exiting
22:10:30.000 transports closed, remaining UNKNOWN operations=1
22:10:31.000 Host state=CLOSED, reconciliation queued durably
```

Những giá trị là **minh họa**, không phải sự kiện thực tế. Điều cần chứng minh trong test là không có attempt mới sau mốc drain, những thao tác ghi chưa rõ được lưu bền vững và tài nguyên đã được đóng đúng ownership.

## 23. Bài tập tình huống và thảo luận

### Bài 1. Spring Boot graceful chưa đủ

Ứng dụng bật `server.shutdown=graceful`, nhưng `ChatClient` vẫn cho model gọi `orders.lookup` sau khi webserver bắt đầu đóng. Vì sao? Thiết kế execution gate và thứ tự đóng callback, Client và downstream.

### Bài 2. Race giữa enter và drain

Thread A đọc state `ACCEPTING`, thread B chuyển sang `DRAINING`, rồi A tăng counter và gửi `tools/call`. Hãy chỉ ra lỗi, giải thích linearization point và viết test concurrency.

### Bài 3. Request async được đếm xong quá sớm

Một callback tạo `CompletableFuture` rồi đóng permit ngay khi trả future. Shutdown thấy inFlight=0 và đóng HTTP client, khiến response bị mất. Sửa cách quản lý permit và test ba nhánh success, error, cancellation.

### Bài 4. Tool ghi mất phản hồi khi shutdown

`payments.refund` đã được backend thực thi nhưng response không tới Host trước close. Một developer retry ngay sau restart. Phân tích rủi ro và thiết kế operation ID/idempotency, trạng thái UNKNOWN, reconciliation.

### Bài 5. Đóng Client A làm Server dùng chung ngừng chạy

Hai Hosts dùng cùng HTTP MCP Server. Host A shutdown rồi chủ động kill process Server từ xa. Vì sao sai ownership? Hãy tách close Client/session và terminate Server service.

### Bài 6. STDIO process không thoát

Host đã đóng `McpClient` nhưng process con còn chạy và giữ stderr reader. Đề xuất cơ chế wait deadline, chỉ terminate owned process, kiểm tra handles và test trên Windows/Unix.

### Bài 7. Session stateful mất sau rolling update

Một Client giữ `Mcp-Session-Id`; pod Server cũ bị thay và pod mới không biết session. Client nên xử lý thế nào? Khi nào có thể áp sticky routing hay shared session store? Vì sao không tự resend tool ghi?

### Bài 8. Shutdown grace 60 giây

Kubernetes đặt `terminationGracePeriodSeconds=60`; preStop mất 15 giây, App drain đặt 50 giây, cleanup 10 giây. Điều gì có thể xảy ra? Hãy phân bổ lại grace có dự phòng và đo thời gian thực tế.

### Bài 9. Readiness false nhưng vẫn còn request

Ingress mất vài giây để cập nhật endpoints sau readiness false. Một yêu cầu mới vẫn tới MCP Server đang DRAINING. Server nên từ chối bằng cơ chế nào và không được làm điều gì với tool ghi?

### Bài 10. Hai Server có phụ thuộc vòng tròn

Server A cần B để hoàn tất tool, B lại chờ một reverse request qua A. Khi shutdown đồng thời, cả hai đợi nhau đến vô hạn. Thiết kế deadline, cancellation và tránh deadlock theo dependency graph.

### Bài 11. Danh mục bị thay giữa close/reconnect

Một `tools/list` trang hai của epoch 7 tới muộn sau khi Host tạo epoch 8. Nếu publish, nó có thể ghi đè catalog mới. Hãy nêu cách dùng epoch, atomic snapshot và policy callback stale.

### Bài 12. Process crash không chạy `@PreDestroy`

Một node mất điện đúng lúc Server ghi đơn hàng. Không có shutdown log và không có callback cleanup. Vì sao graceful shutdown không đủ? Cần durable operation state, idempotency và recovery nào?

### Bài 13. Metrics cho shutdown

Thiết kế dashboard có readiness, in-flight, shutdown duration, number of cancelled requests, UNKNOWN outcomes và process/session leaks. Những field nào không nên dùng làm metric labels? Làm sao phát hiện request mới sau DRAINING?

### Bài 14. Model cuối timeout

Tool `orders.cancel` đã trả kết quả thành công; model vẫn đang tóm tắt khi Host nhận SIGTERM. Có thể kết thúc response dựa trên structured result đã xác minh không? Phân biệt một câu trả lời chưa xong với giao dịch đã commit.

### Bài 15. Nâng cấp Server thay capabilities

Server phiên mới bổ sung resource catalog và đổi tool schema. Client đã reconnect nhưng còn dùng callback cũ. Hãy thiết kế initialize/capability discovery, contract validation và rollout compatibility matrix.

## 24. Checklist trước khi triển khai

- [ ] Xác định Host/Server nào sở hữu STDIO process, HTTP session, connection pool và executors.
- [ ] Phân biệt inbound MCP Server với outbound MCP Clients của Host.
- [ ] Có trạng thái `ACCEPTING→DRAINING→CLOSING→CLOSED` được quản lý rõ.
- [ ] State check và in-flight increment diễn ra nguyên tử trước mọi tool execution.
- [ ] Mọi đường gọi tool, scheduler và catalog refresh đều tôn trọng trạng thái drain.
- [ ] Permit sync/async được release đúng một lần ở terminal completion phù hợp.
- [ ] Khi drain, callback cũ không được gọi vào connection epoch đã đóng.
- [ ] Host và Server có deadline shutdown tổng, không cấp lại full timeout mỗi chặng.
- [ ] Graceful drain có chính sách riêng cho tool đọc, tool ghi và background jobs.
- [ ] Với tool ghi, timeout/cancellation không bị coi là rollback hoặc xác nhận thất bại.
- [ ] Có operation ID/idempotency/reconciliation bền vững cho tác vụ ghi quan trọng.
- [ ] Có thể gửi `notifications/cancelled` khi SDK hỗ trợ, hiểu rõ best-effort semantics.
- [ ] STDIO process chỉ bị terminate khi thực sự thuộc quyền sở hữu của ứng dụng.
- [ ] STDIO startup/exit/EOF và stdout/stderr cleanup có integration tests.
- [ ] Streamable HTTP được test riêng cho stateless/stateful session và long-lived streams.
- [ ] Chỉ dùng session termination/HTTP DELETE khi giao thức/Server hỗ trợ.
- [ ] Không tự gửi phương thức JSON-RPC `shutdown` giả định là chuẩn toàn MCP.
- [ ] Readiness chuyển NOT_READY khi dừng nhận việc; liveness không kill sớm khi drain.
- [ ] Spring Boot `server.shutdown` và `SmartLifecycle`/bean phase phối hợp đúng.
- [ ] `terminationGracePeriodSeconds` lớn hơn ứng dụng drain+cleanup và có dự phòng.
- [ ] Không phụ thuộc duy nhất vào `preStop sleep` để bảo vệ request mới.
- [ ] Rolling update có readiness, đủ replicas/capacity và hạn mức surge/unavailable thích hợp.
- [ ] Không giả định MCP session state tự migrate giữa các HTTP Server replicas.
- [ ] Sau reconnect, Client initialize lại và kiểm tra protocolVersion/capabilities/catalog.
- [ ] Không replay tool ghi chưa biết outcome chỉ vì Server mới đã READY.
- [ ] Multiple Servers dùng `configuredServerId` và connection epoch, tránh callback/catalog bị lẫn.
- [ ] Traces, metrics, logs có phân biệt shutdown có kế hoạch với crash/transport failure.
- [ ] Logs không chứa secrets, raw tool arguments, user data hoặc session IDs.
- [ ] Tests bao phủ race, async, long-running calls, SIGTERM/kill, rollback assumptions và leak.
- [ ] Sau shutdown, không còn pending futures, listeners/owned processes/streams ngoài policy.
- [ ] Sau restart, vẫn có đường khôi phục durable operation outcomes và bảo vệ tenant.

## 25. Tổng kết

**Thiết kế graceful shutdown cho Spring AI + MCP là một bài toán điều phối công việc và quyền sở hữu tài nguyên, không chỉ gọi `close()`.** Host phải ngừng nhận công việc mới **trước** khi đóng MCP Clients và Server transports; các tool callbacks đã được model lựa chọn vẫn phải đi qua gate trước khi thực thi. Với công việc đang chạy, cần drain có giới hạn theo deadline tổng, thử cancellation khi được hỗ trợ và phân loại kết quả nghiệp vụ theo bằng chứng.

**STDIO** đòi hỏi quản lý process/luồng I/O do Host sở hữu. **Streamable HTTP** đòi hỏi phân biệt stream, client transport và MCP session; HTTP DELETE/session termination không mặc nhiên được mọi Server hỗ trợ. Spring Boot graceful shutdown cho webserver hữu ích, nhưng **không tự dừng mọi outbound model/MCP requests hay background tasks**. Kubernetes readiness và termination grace giúp triển khai rolling, nhưng endpoint propagation không tức thì và process có thể bị kill trước khi cleanup xong.

Với tool có tác dụng phụ, **kết nối đóng không đồng nghĩa giao dịch rollback**: nếu response bị mất, trạng thái có thể là `UNKNOWN` và cần idempotency/reconciliation thay vì retry mù. Khi Server được thay phiên hoặc nâng cấp, Client phải handshake lại, xác minh negotiated protocol/capabilities và rebuild catalog/callbacks theo connection epoch, đồng thời chặn late responses không thuộc phiên hiện tại.

Một triển khai đáng tin kết hợp **state machine rõ ràng, admission gate đồng bộ, deadline thống nhất, ownership-aware cleanup, durable business recovery và kiểm thử fault injection**. Nhờ vậy ứng dụng không chỉ khởi động tốt, mà còn **ngừng nhận việc mới đúng lúc, bảo toàn kết quả đã xác minh, xử lý trung thực những công việc chưa rõ trạng thái và giải phóng tài nguyên an toàn khi nâng cấp hoặc dừng hệ thống**.

# Đóng tiến trình server và giải phóng tài nguyên an toàn

Một **MCP Server chạy qua STDIO** thường là tiến trình Java do ứng dụng host hoặc MCP Client khởi chạy. Trong lúc hoạt động, tiến trình trao đổi thông điệp Model Context Protocol (MCP) trên hai luồng chuẩn, thực thi công cụ nghiệp vụ, có thể đọc tài nguyên và cung cấp prompt. Khi phiên làm việc kết thúc, việc đóng cửa sổ chat hoặc ngắt kết nối Client **không tự động chứng minh** tất cả luồng Java, kết nối cơ sở dữ liệu, tác vụ nền và thao tác ghi đã kết thúc an toàn.

Bài học thuộc chương **Xây dựng MCP Server đầu tiên qua STDIO** của module **SPRING_AI_MCP**. Mục tiêu là tổ chức vòng đời của MCP Server trong Spring Boot, phân biệt kết thúc kết nối với kết thúc tiến trình, dọn tài nguyên có chủ sở hữu rõ ràng và kiểm chứng lỗi khi Client ngắt đột ngột. Những nguyên tắc này cũng chuẩn bị cho việc tích hợp Spring AI `ChatClient`, kiểm soát quyền truy cập và xử lý thất bại của `tools/call`.

## 1. Một MCP Server STDIO sở hữu những gì?

Giả sử bạn xây dựng Server cung cấp hai tool:

- `lookup_order_status(orderId)`: đọc dữ liệu đơn hàng, có thể gọi API hoặc database.
- `create_support_ticket(orderId, requestId)`: tạo phiếu hỗ trợ và cần idempotency.

Ứng dụng còn có thể cung cấp resource chính sách vận chuyển và prompt trả lời khách hàng. Tùy cách triển khai, Server cần giữ các tài nguyên sau:

| Tài nguyên | Ai có thể sở hữu? | Rủi ro khi đóng sai cách |
| --- | --- | --- |
| Luồng STDIO và transport MCP | MCP Java SDK / lớp tự cấu hình của Spring AI | Request đang truyền bị cắt, response thiếu, Client treo |
| MCP Server session/handler | SDK, Starter và Spring container | Callback chạy khi đối tượng đã bị giải phóng |
| Executor, scheduler, luồng tự tạo | Code ứng dụng hoặc bean do Spring quản lý | JVM không thoát, task bị hủy giữa chừng |
| HTTP client, socket, connection pool | Bean ứng dụng hoặc thư viện dùng chung | Rò socket, task hậu kỳ không kết thúc |
| `DataSource`, transaction, cache | Thường do Spring Boot và bean quản lý | Dừng kết nối khi giao dịch vẫn ghi dữ liệu |
| File stream, watcher, temporary file | Tool handler/resource provider | File handle còn mở hoặc mất dữ liệu chưa flush |
| Tracing, log appender, metrics exporter | Hệ thống quan sát | Mất log/traces cuối cùng hoặc chặn shutdown |
| Tiến trình con khác do tool tạo ra | Chính tool/service sở hữu | Process mồ côi chạy sau khi MCP Server chết |

**Nguyên tắc sở hữu:** thành phần nào tạo tài nguyên thì phải chỉ ra thành phần nào đóng nó. Nếu Spring đã quản lý vòng đời một `DataSource` hoặc `MCP Server` bean, không tự ý đóng thêm ở nhiều nơi. Nếu tool tự tạo `ExecutorService` bằng `Executors.newFixedThreadPool` mà không đăng ký như bean có lifecycle, nó cần phương thức cleanup rõ ràng.

Hai quy tắc thực hành:

1. Mọi tài nguyên cấp phát dài hạn phải có **điểm tạo, điểm đóng và giới hạn chờ** xác định.
2. Cleanup phải **có thể gọi lặp an toàn** hoặc có cơ chế chặn gọi lặp, bởi nhiều nguồn shutdown có thể cùng xảy ra.

## 2. Vòng đời mong muốn: ngừng nhận việc, xử lý công việc, rồi đóng

Không nên gom shutdown thành duy nhất câu lệnh `System.exit(0)`. Một thiết kế an toàn có các trạng thái:

```mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> RUNNING: Transport và handlers đã sẵn sàng
    RUNNING --> QUIESCING: Nhận tín hiệu shutdown
    QUIESCING --> DRAINING: Ngừng nhận công việc mới
    DRAINING --> CLOSING: Hoàn thành hoặc hủy theo policy
    CLOSING --> EXITED: Đóng transport, bean và tài nguyên
    EXITED --> [*]
    STARTING --> CLOSING: Khởi động thất bại
```

**STARTING:** Spring tạo application context, thiết lập transport, đăng ký tools/resources/prompts và nạp tài nguyên cần thiết. Khi bước này lỗi, phải đóng những tài nguyên đã được tạo một phần.

**RUNNING:** Client có thể `initialize`, khám phá capability và gọi các tool mà Server cho phép. Các request nên được theo dõi bằng ID và deadline để xác định số lượng yêu cầu đang thực thi.

**QUIESCING:** nhận yêu cầu dừng từ host, đóng kênh hoặc cơ chế điều khiển vận hành. Server chuyển sang trạng thái không nhận công việc mới. Những request đến muộn cần được từ chối hoặc xử lý theo chính sách của transport/SDK.

**DRAINING:** chờ yêu cầu đang chạy kết thúc trong một khoảng thời gian có giới hạn. Với thao tác chỉ đọc, có thể hủy khi hết hạn. Với thao tác ghi, cần tôn trọng ranh giới giao dịch và idempotency; không khẳng định một thao tác chưa xảy ra chỉ vì Client không nhận response.

**CLOSING:** dừng scheduler/executor, flush dữ liệu và đóng tài nguyên ứng dụng, rồi kết thúc các thành phần transport/SDK và Spring context theo thứ tự sở hữu phù hợp. Thứ tự thực tế có thể do lifecycle của bean/SDK quyết định; phải kiểm tra phiên bản đang dùng.

**EXITED:** tiến trình đã thoát, host thu được exit code và không còn subprocess hoặc file handle thuộc ứng dụng. Nếu hết thời hạn chờ, host có thể phải dừng cưỡng bức, nhưng nhánh này **không có bảo đảm cleanup hoàn chỉnh**.

Mô hình trạng thái này là **thiết kế ở cấp ứng dụng**; không phải enum mặc định do Spring AI hoặc MCP Java SDK cung cấp.

## 3. Hiểu đúng EOF, đóng stream và tín hiệu hệ điều hành

Một MCP Server STDIO trao đổi JSON-RPC messages qua `stdin` và `stdout`; `stderr` dùng cho log chẩn đoán. Trong Java, phía Server thường nhận các luồng này thông qua transport do SDK khởi tạo.

### 3.1. EOF trên stdin nghĩa là gì?

Khi host đóng đầu ghi nối với `stdin` của Server, phía Server có thể quan sát **EOF**: không còn byte đầu vào. EOF có nghĩa kênh truyền yêu cầu đã kết thúc; **nó không phải một method MCP chuẩn mang tên `shutdown`**, cũng không bảo đảm mọi Server implementation sẽ tự đóng Spring context.

Vì vậy, kiến trúc thực hành cần xác định rõ: khi transport nhận EOF hoặc bị đóng, sự kiện đó sẽ dẫn đến **kết thúc phiên và tiến trình** bằng cơ chế nào? Nên dùng callback/lifecycle do SDK và Spring Boot hỗ trợ tại phiên bản dự án, và kiểm tra thực tế quá trình thoát.

Không nên tự tạo thêm một thread cùng đọc `System.in` để “bắt EOF” khi transport MCP đã đọc luồng đó: hai đầu đọc có thể tranh nhau byte và làm hỏng JSON-RPC. Nếu cần quan sát transport disconnect, hãy sử dụng sự kiện/lifecycle phù hợp ở đúng tầng sở hữu stream.

### 3.2. Đóng stdout trước khi trả response gây hậu quả gì?

Một response `tools/call` có thể đang được encode và ghi ra `stdout`. Nếu Server đóng `stdout` ngay khi nhận tín hiệu dừng, Client có thể nhận thông điệp bị cắt hoặc EOF trước khi response hoàn tất. Do đó:

- Ngừng tạo hoặc nhận request mới trước khi kết thúc transport.
- Đặt thời hạn chờ cho những response đang ghi.
- Tránh để tác vụ nền ghi text/log thường vào `stdout`.
- Để lớp transport hoặc SDK sở hữu việc đóng stream theo hợp đồng; không gọi `System.out.close()` từ tool handler.

### 3.3. SIGTERM, Ctrl+C, force kill và trường hợp không thể cleanup

| Sự kiện | Thường quan sát được | Có thể kỳ vọng cleanup? |
| --- | --- | --- |
| Host đóng đúng MCP Client/transport | Kênh được đóng theo lifecycle của SDK | Có, **nếu Server được thiết kế để đóng context khi phiên kết thúc** |
| Host đóng stdin của subprocess | Server thấy EOF hoặc lỗi kênh | Chỉ khi transport/ứng dụng xử lý EOF thành shutdown |
| JVM nhận tín hiệu dừng thông thường do môi trường hỗ trợ | JVM có thể thực thi shutdown hook; Spring thường đóng context khi shutdown bình thường | Có cơ hội cleanup, nhưng cần giới hạn thời gian và kiểm thử |
| Ctrl+C trong terminal | Tùy hệ điều hành/terminal, có thể yêu cầu dừng tiến trình | Không dựa tuyệt đối vào hành vi giống nhau trên mọi hệ |
| Hết hạn và bị force kill / `SIGKILL` | Process bị chấm dứt không có cơ hội hoàn tất code | **Không** bảo đảm `@PreDestroy` hoặc flush được gọi |
| Máy mất nguồn, JVM crash, OOM nghiêm trọng | Kết thúc bất thường | Không bảo đảm bất kỳ shutdown hook nào chạy |

Trên Windows, cơ chế kết thúc tiến trình và tín hiệu khác Unix; `Process.destroy()` hay việc tắt cửa sổ terminal không nhất thiết tương đương một shutdown graceful trên JVM. Không viết logic phụ thuộc hoàn toàn vào giả định rằng mọi lệnh dừng đều kích hoạt `@PreDestroy`.

## 4. Ai chịu trách nhiệm đóng trong Spring AI MCP?

Khi dùng Spring Boot Starter cho MCP Server STDIO, nhiều đối tượng được tạo và quản lý bởi **Spring ApplicationContext** và **MCP Java SDK**. Ở cấp ứng dụng cần tránh đóng nhầm tài nguyên do framework quản lý.

```mermaid
flowchart TB
    H["MCP Host / Client<br/>Quản lý subprocess"] --> T["STDIO transport<br/>SDK sở hữu stream"]
    T --> M["MCP Server / session<br/>SDK & Spring integration"]
    M --> O["OrderTools / TicketTools"]
    O --> R["OrderService / TicketService"]
    R --> E["Managed resources<br/>Executor / HTTP client / DataSource"]
    C["Spring ApplicationContext<br/>Đóng beans theo lifecycle"] -.-> M
    C -.-> O
    C -.-> R
    C -.-> E
```

Ở tầng **host**, khi hết phiên thì dừng phát request mới, đóng MCP Client bằng API vòng đời của phiên bản SDK, rồi bảo đảm subprocess kết thúc trong deadline. Nếu host tự tạo tiến trình, host còn có trách nhiệm thu hồi handle và theo dõi exit code.

Ở tầng **MCP Server**, SDK/transport quản lý việc đọc/ghi JSON-RPC và handler. Phía Spring Boot quản lý các bean mà nó tạo, có thể gọi destroy callback khi context đóng. Code nghiệp vụ cần chủ động dừng những executor, timer hoặc tài nguyên **mà nó tự sở hữu**.

### Các cơ chế Spring thường sử dụng

| Cơ chế | Phù hợp khi nào | Lưu ý |
| --- | --- | --- |
| `@PreDestroy` trên Spring bean | Dọn tài nguyên tự tạo khi context đóng | Phải để bean do Spring quản lý; cleanup có deadline |
| `@Bean(destroyMethod = "close")` | Bean expose tài nguyên `AutoCloseable` / client có `close()` | Chỉ dùng cho đối tượng mà bean đó sở hữu |
| `DisposableBean` / destroy callback | Cần tích hợp trực tiếp lifecycle của Spring | Tránh duplicate cleanup với cơ chế khác |
| `SmartLifecycle` | Cần phối hợp start/stop có thứ tự hoặc callback hoàn tất | Cấu hình phase theo dependency, không giả định mặc định đúng |
| SDK close/dispose APIs | Cần kết thúc MCP Client/Server transport và session | Tên API và hành vi phụ thuộc version; để đúng chủ sở hữu gọi |

**Tín hiệu dừng chưa đủ để chạy `@PreDestroy`:** cleanup này chạy khi **Spring context thực sự đóng**, không chỉ khi một byte stream xuất hiện EOF. Muốn shutdown do disconnect phải có đường nối sự kiện disconnect → đóng context ở tầng đúng.

### Những việc nên tránh

- Đăng ký nhiều shutdown hook cùng đóng một pool/transport mà không có cơ chế idempotent.
- Gọi `System.exit` hoặc `Runtime.halt` bên trong handler `tools/call`, làm response chưa kịp gửi.
- Đóng `System.in` hoặc `System.out` từ `@PreDestroy` nếu SDK đang sở hữu chúng.
- Dựa vào `Thread.sleep(5000)` để “chờ task” thay vì đếm in-flight requests hoặc đợi `ExecutorService`.
- Để một bean khác tiếp tục nộp công việc sau khi executor đã bắt đầu shutdown.

## 5. Ví dụ thực hành: dọn ExecutorService do ứng dụng sở hữu

Giả sử Server tạo một pool riêng cho những tác vụ I/O. Một bean đơn giản dưới đây minh họa quy tắc **không nhận task mới, đợi trong thời hạn, rồi yêu cầu hủy phần còn lại**.

```java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

@Component
public final class OrderIoTasks {

    private final ExecutorService executor =
            Executors.newFixedThreadPool(4);

    private final AtomicBoolean closing = new AtomicBoolean(false);

    public void submit(Runnable task) {
        if (closing.get()) {
            throw new RejectedExecutionException("Order service is stopping");
        }
        // Nếu shutdown xảy ra giữa check và execute, ExecutorService
        // vẫn có thể từ chối task; caller phải xử lý ngoại lệ đó.
        executor.execute(task);
    }

    @PreDestroy
    public void stop() {
        if (!closing.compareAndSet(false, true)) {
            return; // Cleanup đã được bắt đầu.
        }

        executor.shutdown();  // Không nhận task mới.
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow(); // Yêu cầu interrupt task còn chạy.
                if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                    System.err.println(
                            "Order I/O tasks did not stop within the deadline");
                }
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Ý nghĩa từng thao tác:

1. `closing` được bật một lần, làm bước cleanup **idempotent** ở mức bean.
2. `shutdown()` cho phép task đã nhận chạy tiếp và từ chối task mới.
3. `awaitTermination(...)` chờ có thời hạn. Giá trị 5 giây và 2 giây chỉ là **ví dụ**, phải điều chỉnh theo latency và chính sách vận hành.
4. `shutdownNow()` yêu cầu interrupt những task còn chạy; nó **không bảo đảm** task dừng ngay lập tức, đặc biệt khi I/O hoặc code không phản ứng với interrupt.
5. `InterruptedException` được xử lý bằng cách yêu cầu shutdown và khôi phục interrupt flag.
6. Thông báo chẩn đoán đi đến `stderr`; không gây nhiễu luồng protocol `stdout`.

Đoạn mã xử lý vòng đời **executor của ứng dụng**, chưa phải toàn bộ lifecycle của MCP Java SDK. Khi chương trình thật có HTTP client, file watcher hay resource khác, cần đăng ký cleanup tương ứng. Spring-managed `DataSource` thường có cơ chế đóng riêng; không tự đóng trong bean `OrderIoTasks`.

**Ranh giới đồng thời:** việc kiểm tra `closing.get()` trước `execute` không tạo ra một giao dịch nguyên tử với shutdown. Ở mẫu code trên, race được xử lý bằng việc executor có thể trả `RejectedExecutionException`. Nếu yêu cầu “mọi lời gọi đã chấp nhận đều phải được drain” là bắt buộc, cần cơ chế đồng bộ giữa bước nhận request, tăng bộ đếm in-flight và chuyển sang trạng thái quiescing.

## 6. Theo dõi lời gọi đang thực hiện và giới hạn thời gian thoát

Một tool có thể cần vài giây để gọi API nghiệp vụ. Nếu host tắt Server trong lúc lời gọi đang chạy, cần biết **lời gọi đã được nhận, còn đang chạy, đã commit hay chưa**. Với ứng dụng học tập, có thể thiết kế một bộ điều phối trạng thái như sau:

```text
onToolCallReceived(request):
    if lifecycle != RUNNING:
        reject_new_request("SERVER_STOPPING")
    else:
        register_in_flight(request.id)
        try:
            validate_identity_and_arguments(request)
            result = execute_business_operation(request)
            send_result_if_transport_alive(result)
        finally:
            unregister_in_flight(request.id)

onShutdown():
    transition RUNNING -> QUIESCING
    stop_accepting_new_work()
    await_in_flight_until(deadline)
    cancel_or_mark_pending_according_to_operation_type()
    close_owned_resources()
    close_context_and_transport_via_owner()
```

Đây là **pseudocode định hướng thiết kế**, không phải API của Spring AI/MCP Java SDK. Để không mất lời gọi được nhận đúng thời điểm shutdown, thao tác kiểm tra trạng thái và đăng ký in-flight phải được phối hợp bằng lock, semaphore hoặc cơ chế điều phối thích hợp.

### Hai loại công việc cần chính sách khác nhau

**Tool chỉ đọc:** khi deadline đến, có thể hủy tác vụ nếu hệ thống phía dưới hỗ trợ cancellation. Client cần nhận thông báo thất bại an toàn hoặc tự nhận thấy mất kết nối; không giữ JVM sống vô hạn để phục vụ một request bị kẹt.

**Tool ghi dữ liệu:** ví dụ `create_support_ticket`. Nếu ghi thành công nhưng transport đóng trước khi trả kết quả, Client **không được suy ra tool chưa chạy**. Cần:

- Dùng `requestId`/idempotency key ổn định cho cùng một thao tác.
- Thiết kế giao dịch hoặc logic xử lý lặp phía Server.
- Kiểm tra trạng thái bằng một lời gọi chỉ đọc trước khi thử lại khi có thể.
- Khi timeout mà không xác định được trạng thái, báo **chưa xác minh** thay vì khẳng định thất bại.

Không nên đặt chính sách “retry mọi lỗi khi shutdown” vào prompt cho mô hình. Host giữ quyền quyết định retry, deadline và các hành động có tác động phụ.

### Cancellation không phải shutdown của tiến trình

MCP có các cơ chế hủy/notification trong những phiên bản giao thức phù hợp. Một notification hủy **một request** là yêu cầu cố gắng dừng công việc liên quan; nó không phải lệnh chuẩn để đóng toàn bộ MCP Server hay hủy mọi tài nguyên của Spring Boot. Không dùng mã xử lý `notifications/cancelled` làm điểm shutdown cho cả ứng dụng.

## 7. Khởi chạy Server STDIO sao cho dễ shutdown

Để minh họa, xem một ứng dụng Spring Boot đóng gói thành JAR và sử dụng **MCP Server STDIO Starter** phù hợp phiên bản Spring AI đang dùng. Cấu hình dưới đây chỉ điều khiển hành vi Boot, không tự khởi tạo transport:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: "off"
```

Hai mục đích chính:

- `web-application-type: none` tránh chạy HTTP server không cần thiết trong bài học Server STDIO.
- `banner-mode: "off"` tránh banner Spring Boot ghi vào kênh output. **Log console mặc định và lệnh `System.out.println` vẫn có thể ghi stdout** nếu chưa cấu hình riêng.

Để có STDIO MCP Server hoạt động, phải thêm đúng Starter/dependency và cấu hình transport theo **phiên bản Spring AI/MCP Java SDK của dự án**. Không suy luận rằng chỉ đặt hai thuộc tính trên là Server đã chấp nhận kết nối MCP.

### Quy tắc stdout/stderr khi chạy Server

| Luồng | Nội dung nên chứa | Nội dung cần tránh |
| --- | --- | --- |
| `stdin` | JSON-RPC input được transport MCP đọc | Thread/debug code khác cùng đọc stdin |
| `stdout` | **Chỉ** MCP protocol output do transport ghi | Banner, `System.out.println`, debug, JSON tự tạo, stack trace |
| `stderr` | Log, cảnh báo, lỗi shutdown và thông tin vận hành | Token/secret, toàn bộ dữ liệu người dùng, thông điệp nhạy cảm |

Ví dụ, một cấu hình log phù hợp có thể hướng console appender của Logback sang `System.err`. Không cần tự gọi `System.setOut` để đổi luồng toàn JVM khi transport SDK đang dùng `System.out`. Nếu định cấu hình qua Logback, cần kiểm chứng rằng **tất cả** logger của ứng dụng, framework và thư viện đều không ghi vào stdout. Ngoài banner, framework khởi tạo, startup script hoặc thư viện native cũng có thể tạo text ngoài ý muốn.

### Host và Server có trách nhiệm riêng

```mermaid
sequenceDiagram
    participant H as Host / MCP Client
    participant S as MCP Server STDIO
    participant B as Business Tool
    H->>S: Khởi chạy tiến trình + initialize
    H->>S: tools/call
    S->>B: Thực thi
    B-->>S: Kết quả
    S-->>H: JSON-RPC result
    Note over H: Người dùng kết thúc phiên
    H->>H: Không gửi request mới
    H->>S: Đóng MCP Client / transport
    Note over S: EOF hoặc sự kiện đóng kênh
    S->>S: Quiesce, drain, cleanup theo lifecycle
    S-->>H: Kết thúc tiến trình nếu được cấu hình
    H->>H: Thu exit code, giải phóng process handle
```

**Sơ đồ thể hiện chuỗi mong muốn, không phải bảo đảm mặc định của mọi phiên bản SDK.** Cần kiểm tra hành vi thực tế sau `client.close()`: subprocess có tự thoát hay không, transport có đóng Spring context hay không, và những thread ứng dụng có còn chạy không.

## 8. Đóng từ phía Client/host đúng cách

Nếu MCP Client được cấu hình để **SDK quản lý subprocess**, hãy gọi API đóng Client/transport của phiên bản SDK đang dùng và để SDK quản lý các stream của mình. Không đóng luồng trực tiếp sau lưng SDK khi một thread khác của nó đang sử dụng. Theo dõi xem SDK có tự kết thúc subprocess không; nếu không, host cần cơ chế quản lý tiến trình bổ sung theo hợp đồng của thư viện.

Nếu host **tự khởi chạy** một subprocess bằng Java `ProcessBuilder`, đây là logic vòng đời tối giản ở cấp hệ điều hành:

```java
import java.io.IOException;
import java.util.concurrent.TimeUnit;

public final class SubprocessShutdown {

    public static boolean awaitExitAfterClosingInput(
            Process process) throws IOException, InterruptedException {

        // Chỉ dùng khi host trực tiếp sở hữu stdin của process.
        // Trước bước này, cần hoàn tất các request và ngừng writer.
        process.getOutputStream().close(); // Gửi EOF tới stdin của child.

        if (process.waitFor(5, TimeUnit.SECONDS)) {
            return true;
        }

        // Chuyển sang nhánh kết thúc tiến trình có deadline.
        // destroy() không được xem là bảo đảm chạy @PreDestroy.
        process.destroy();

        if (process.waitFor(2, TimeUnit.SECONDS)) {
            return true;
        }

        process.destroyForcibly();
        return process.waitFor(2, TimeUnit.SECONDS);
    }
}
```

**Giới hạn của ví dụ:**

- Đoạn mã nhận một `Process` **đã tồn tại** và **chỉ** minh họa bước chờ/kết thúc. Host phải vận hành MCP Client và tiêu thụ `stdout`/`stderr` thích hợp khi process còn hoạt động; bỏ đọc các pipe có thể khiến child bị chặn do bộ đệm đầy.
- Nếu SDK là bên tạo và quản lý subprocess, **không dùng đoạn trên** để tự đóng `getOutputStream()`; thay vào đó dùng API lifecycle của SDK.
- `process.destroy()` có hành vi phụ thuộc hệ điều hành. Trên một số hệ, nó có thể kết thúc ứng dụng nhanh hơn code Java kịp dọn tài nguyên; hành vi graceful phải được **kiểm thử**, không được mặc định.
- `destroyForcibly()` là nhánh cuối cùng để tránh tiến trình treo; không có bảo đảm cleanup.
- Khi `waitFor` bị interrupt, tầng gọi phải khôi phục trạng thái interrupt hoặc áp dụng policy tương ứng, đồng thời đảm bảo không bỏ rơi subprocess.

Để tránh tiến trình con còn tồn tại sau khi host đóng, có thể thiết lập giám sát PID/process handle, timeout và shutdown khi ứng dụng host thoát. Nếu tool tự khởi chạy process con cấp hai, cần giải quyết riêng vòng đời của các process đó.

## 9. Khi Server cần chủ động đóng Spring context

Đôi khi ứng dụng có một **sự kiện shutdown rõ ràng của chính mình**: người vận hành yêu cầu tắt, hoặc tầng transport của phiên bản SDK đang dùng có callback cho disconnect và ứng dụng quy định disconnect là kết thúc process. Khi đó, ứng dụng có thể phối hợp với `ConfigurableApplicationContext`.

```java
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.stereotype.Component;

import java.util.concurrent.atomic.AtomicBoolean;

@Component
public final class ServerShutdownCoordinator {

    private final ConfigurableApplicationContext context;
    private final AtomicBoolean stopping = new AtomicBoolean();

    public ServerShutdownCoordinator(ConfigurableApplicationContext context) {
        this.context = context;
    }

    public void requestShutdown() {
        if (!stopping.compareAndSet(false, true)) {
            return;
        }

        // Chỉ gọi sau khi đã quiesce/drain theo policy,
        // từ luồng điều phối phù hợp, không chặn thread handler.
        context.close();
    }
}
```

Đây là **điểm phối hợp tự định nghĩa**, không phải callback STDIO có sẵn của SDK. Đoạn code cố ý không tự đăng ký đọc `stdin` hoặc gọi `requestShutdown()` từ một method MCP tùy ý: sự kiện phải đến từ cơ chế lifecycle mà phiên bản transport hỗ trợ hoặc tín hiệu vận hành đã được xác thực.

Khi đóng `ApplicationContext`, Spring chạy destroy callbacks của các bean liên quan; sau đó JVM sẽ thoát nếu không còn các thread không phải daemon đang giữ tiến trình sống. Nếu tự tạo thread/pool không được dọn đúng cách, gọi `context.close()` **không nhất thiết** khiến tiến trình kết thúc.

### Lưu ý thứ tự và deadlock

Không gọi `context.close()` đồng bộ ngay bên trong một callback mà chính framework đang chờ hoàn tất rồi mới đóng transport, nếu điều đó có thể tạo vòng chờ. Ví dụ: handler đang xử lý tool lại yêu cầu shutdown context trong cùng call stack; Spring cố dừng handler trước khi handler trả về; hai phía chờ nhau.

Giải pháp là có **điểm điều phối ngoài luồng xử lý request**, chuyển sang quiescing, chờ in-flight theo deadline rồi đóng context. Với hệ thống có lifecycle phức tạp, dùng cơ chế như `SmartLifecycle` và phase/stop callback để điều phối rõ ràng; thứ tự stop cần được thử thực tế.

## 10. Ngăn rò rỉ tài nguyên và sự cố khi shutdown

### 10.1. Không để luồng nền giữ JVM sống

Dấu hiệu thường thấy: Client đã đóng, transport không còn trao đổi, nhưng PID Java vẫn tồn tại. Các nguyên nhân có thể là scheduler tự tạo, executor không đóng, worker thread treo hoặc sự kiện EOF chưa được nối với việc đóng context.

Cách xử lý:

- Liệt kê tài nguyên ứng dụng tự tạo trong code và bean lifecycle.
- Ghi nhận số task in-flight lúc bắt đầu shutdown, lúc hết deadline.
- Bảo đảm executor có `shutdown/awaitTermination` hoặc cơ chế dừng phù hợp.
- Kiểm tra thread dump khi tiến trình không thoát. Thread dump có thể cho thấy socket read, lock, thread pool hay callback chờ lẫn nhau.
- Nếu STDIO process không nhận EOF, kiểm tra xem host còn giữ đầu ghi `stdin` đang mở hoặc Client SDK chưa được đóng.

### 10.2. Không đóng bean dùng chung nhiều lần

Nếu HTTP client, `DataSource` hoặc scheduler là Spring bean và đã được container quản lý, việc một tool gọi `close()` ngay sau request có thể phá hỏng các request kế tiếp. Chỉ **lớp sở hữu vòng đời** mới đóng tài nguyên dùng chung.

Các handler nên nhận resource qua dependency injection, còn cleanup thực hiện khi bean dừng. `@PreDestroy` của một service không nên đóng bean phụ thuộc nếu bean phụ thuộc có chính lifecycle của nó, trừ khi quyền sở hữu được thiết kế rõ ràng.

### 10.3. Đặt deadline ở hai phía

- **Client/host:** thời hạn chờ response, thời hạn chờ subprocess tự thoát, thời hạn force kill.
- **Server:** thời hạn quiesce/drain, timeout của HTTP/DB call, thời hạn cleanup executor và flush.

Một call backend không giới hạn timeout có thể khiến `@PreDestroy` kẹt. Một host không giới hạn `waitFor()` có thể giữ UI hoặc quá trình deploy treo. Hai phía cần ngân sách thời gian **có giới hạn**, đủ cho nghiệp vụ nhưng không vô hạn.

### 10.4. Không mất tính nhất quán khi ghi dữ liệu

Với tool tạo ticket/ghi database:

- Dùng transaction rõ ràng.
- Ghi idempotency key cùng ranh giới nghiệp vụ phù hợp.
- Đảm bảo shutdown không đóng kết nối DB khi transaction đang ở giai đoạn cần commit/rollback.
- Khi nhận timeout sau khi ghi, dùng tool tra cứu trạng thái để xác minh.
- Không xem `notifications/cancelled` hoặc mất kết nối tương đương rollback giao dịch.

Một hệ thống có trách nhiệm không được báo “chưa tạo ticket” chỉ vì response chưa gửi tới Client.

## 11. Phân biệt lỗi shutdown với lỗi giao thức và lỗi công cụ

| Triệu chứng | Lớp cần kiểm tra | Cách phân loại |
| --- | --- | --- |
| `tools/call` trả JSON-RPC `result` chứa `isError=true` | Handler nghiệp vụ | **Tool execution error**; transport vẫn gửi được kết quả |
| Response có `error.code=-32602` | Contract/schema hoặc validation ở tầng protocol | **JSON-RPC/protocol error** |
| Client nhận EOF hoặc `broken pipe` | STDIO / process lifecycle | **Transport/process failure**, chưa biết tool đã chạy hay chưa |
| Server thoát exit code khác 0 ngay khi khởi động | Process/JVM/configuration | Kiểm tra `stderr`, classpath, biến môi trường và startup error |
| SDK báo “connection closed” khi host đang shutdown | Lifecycle của Client/Server | Có thể là tình trạng dự kiến; đối chiếu thời điểm dừng |
| Process vẫn sống sau khi Client đóng | Thread, resource lifecycle, thiếu handler EOF | Kiểm tra bean cleanup, thread dump và callback transport |
| Tool ghi trả timeout sát lúc Server dừng | Transport + nghiệp vụ | **Kết quả chưa xác định**; cần truy vấn trạng thái/idempotency |
| Thấy text log chen giữa JSON-RPC frames | Kênh `stdout` bị nhiễu | Sửa cấu hình logger/banner/startup output |

Nên log theo định dạng phân biệt `shutdown_requested`, `quiesce_started`, `in_flight_count`, `cleanup_completed`, `transport_closed` và `process_exit`. Các sự kiện đó giúp phân biệt một lỗi do chặn nhận request ở giai đoạn dừng với một lỗi xảy ra trong lúc Server đang hoạt động bình thường.

## 12. Bài thực hành: kiểm tra shutdown an toàn qua STDIO

Dùng dữ liệu giả lập, một Server STDIO có `lookup_order_status` và `create_support_ticket`, cùng một Client có thể khởi tạo và gửi lời gọi. Không cần dùng LLM cho phần kiểm thử transport; chỉ sau khi các test trực tiếp đạt mới đưa `ToolCallback` vào `ChatClient`.

### Chuẩn bị

1. Chọn một bộ phiên bản tương thích cho Spring Boot, Spring AI Starter và MCP Java SDK; ghi rõ version trong biên bản.
2. Cấu hình **Server STDIO thực sự**, không dùng một Server chỉ mở HTTP endpoint.
3. Tắt banner và chuyển toàn bộ log thường sang `stderr`; kiểm tra `stdout` chỉ chứa MCP messages.
4. Khởi động Server dưới quyền tiến trình thử nghiệm có giới hạn, tránh dùng dữ liệu và tài khoản sản xuất.
5. Cài một backend giả lập có thể trì hoãn lời gọi và hỗ trợ request idempotent để test shutdown.

### Ma trận kiểm thử

| ID | Tình huống | Kết quả cần quan sát |
| --- | --- | --- |
| `SD-01` | Khởi động Client và Server, gọi tool chỉ đọc | Initialize và `tools/call` thành công; process đang chạy |
| `SD-02` | Đóng Client khi không có request | Server nhận kết thúc kết nối; process thoát trong deadline thiết kế |
| `SD-03` | Lặp lại khởi động/đóng 10 lần | Không còn process mồ côi, không lỗi bind/resource và không lộ log stdout |
| `SD-04` | Gọi tool chỉ đọc có độ trễ, yêu cầu shutdown | Server ngừng nhận việc mới; in-flight hoàn tất hoặc được hủy theo deadline |
| `SD-05` | Gọi tool tạo ticket rồi đóng kết nối trước response | Trạng thái ticket được xác minh, retry cùng requestId không tạo bản ghi trùng |
| `SD-06` | Giữ một task không phản ứng với interrupt | Shutdown không chờ vô hạn; log cảnh báo và host áp dụng deadline |
| `SD-07` | Đặt banner hoặc log vô tình ghi stdout | Test phát hiện thông điệp không thuộc MCP; sửa logger và chạy lại |
| `SD-08` | Gửi request sai schema trước shutdown | Phân biệt JSON-RPC error/tool error với EOF do đóng process |
| `SD-09` | Dừng tiến trình cưỡng bức | Không dựa vào `@PreDestroy`; khởi động lại an toàn và kiểm tra dữ liệu |
| `SD-10` | Tái kết nối/khởi chạy lại Server | Phiên mới initialize thành công; tài nguyên cũ được thu hồi |
| `SD-11` | Gọi dọn tài nguyên hai lần qua hai nguồn shutdown | Không đóng lặp gây lỗi hoặc trừ bộ đếm in-flight sai |
| `SD-12` | Dùng `ChatClient` gọi tool rồi kết thúc phiên host | Có bằng chứng callback MCP được dùng, Client và process được đóng |

Đối với `SD-02`, kết quả PASS phụ thuộc **chủ ý kiến trúc**: nếu thiết kế yêu cầu Server sống qua nhiều kết nối, cần ghi rõ điều kiện giữ process. Trong bài **Server STDIO do một host khởi chạy để phục vụ một phiên**, mục tiêu thực hành là kết thúc subprocess khi host không còn sử dụng nó.

### Trình tự quan sát một lần chạy

```text
[host] start child process
[server stderr] boot_completed
[host] MCP initialize → success
[host] tools/call lookup_order_status → success
[host] begin client shutdown; stop new requests
[server stderr] shutdown_requested; in_flight=0
[server stderr] resources_closed
[host] child process exited within deadline
[host] exit code recorded; no child process remains
```

Đây là **transcript kỳ vọng để đối chiếu**, không phải output thực tế đã chạy. Không đặt những dòng `[server stderr]` này vào `stdout` của MCP Server. Khi thời hạn chờ bị vượt, ghi lại PID, thread dump (nếu còn khả thi), tài nguyên chưa đóng và nhánh force kill để điều tra.

### Phiếu nghiệm thu

```markdown
# STDIO MCP Server — Shutdown Verification

Environment:
- OS / JDK:
- Spring Boot version:
- Spring AI version:
- MCP Java SDK version:
- Negotiated MCP protocol version:
- Server process command:
- Client/host type:
- Graceful timeout:
- Force-stop timeout:

Resources owned by application:
- Executor/scheduler:
- Files/watchers:
- Database/client pools:
- Background subprocesses:

| Test | PASS/FAIL | Evidence |
| --- | --- | --- |
| SD-01 | | |
| SD-02 | | |
| SD-03 | | |
| SD-04 | | |
| SD-05 | | |
| SD-06 | | |
| SD-07 | | |
| SD-08 | | |
| SD-09 | | |
| SD-10 | | |
| SD-11 | | |
| SD-12 | | |

Observations:
- Did Spring context close?
- Did owned resources close?
- Any in-flight call at deadline?
- Any orphan Java child process?
- Is stdout protocol-only?
- Was ticket idempotency preserved?

Final result: PASS / NEEDS_WORK
```

**Tiêu chí hoàn thành:** Server và Client hoạt động bình thường trước shutdown; khi host dừng, Server kết thúc theo thiết kế trong thời hạn; không còn subprocess hoặc tài nguyên ứng dụng bị rò; dữ liệu ghi nhất quán; kết quả tool lỗi khác biệt với lỗi transport; sau restart vẫn hoạt động. Chỉ đánh dấu PASS khi có log, exit code và kết quả kiểm thử tương ứng.

## 13. Các lỗi thiết kế phổ biến và cách sửa

**Lỗi 1 — Tự đọc stdin để phát hiện từ khóa “exit”.** STDIO được giao cho MCP transport; dùng một thread khác đọc stdin sẽ tranh chấp với parser JSON-RPC. Sửa bằng việc sử dụng lifecycle/disconnect callback của SDK hoặc một kênh điều khiển riêng không làm nhiễu protocol.

**Lỗi 2 — Gọi `System.out.println("Stopping")` trong `@PreDestroy`.** Lệnh này có thể phát ra dữ liệu không hợp lệ trên MCP stream. Sửa bằng cấu hình logger sang `stderr` và kiểm tra không còn output khác từ JVM.

**Lỗi 3 — Đóng Spring context bên trong tool `shutdown`.** Có nguy cơ đóng transport khi callback chưa gửi xong response hoặc tự deadlock. Nếu thật sự cần thao tác shutdown nghiệp vụ, phải có xác thực/ủy quyền và cơ chế điều phối ngoài thread xử lý request, đồng thời không coi đó là API MCP chuẩn.

**Lỗi 4 — `executor.shutdownNow()` rồi giả định giao dịch đã rollback.** Interrupt chỉ là tín hiệu hợp tác; giao dịch có thể đã commit. Sửa bằng transaction, timeout và idempotency theo cấp nghiệp vụ.

**Lỗi 5 — Client đóng phiên nhưng process vẫn sống.** Có thể thiếu cầu nối EOF → context close hoặc có non-daemon thread chưa dừng. Sửa bằng việc kiểm tra ownership, lifecycle của SDK, xác minh context close và thread dump.

**Lỗi 6 — Thử lại thao tác ghi ngay sau EOF.** Client không biết tác động phụ đã thành công hay chưa. Sửa bằng việc kiểm tra trạng thái nghiệp vụ và gửi lại với idempotency key ban đầu khi hệ thống cho phép.

**Lỗi 7 — Force kill là đường shutdown chính.** Cách này làm cleanup không được bảo đảm. Sửa bằng đường dừng graceful có deadline và chỉ dùng force kill như biện pháp cuối cùng.

## 14. Câu hỏi tự kiểm tra

1. EOF trên stdin chứng minh điều gì? Vì sao nó không đồng nghĩa Spring context đã đóng?
2. Khi nào nên dùng `@PreDestroy`, khi nào phải gọi API `close/dispose` của MCP Java SDK?
3. Vì sao cần dừng nhận request trước khi đóng executor và transport?
4. Nếu một tool đọc tài liệu vẫn chạy sau khi Client đóng, bạn sẽ kiểm tra thread và bộ đếm in-flight ở đâu?
5. Tại sao không thể bảo đảm mọi `@PreDestroy` được gọi khi tiến trình bị `SIGKILL` hoặc `destroyForcibly()`?
6. Một tool tạo ticket đã commit nhưng response không tới Client. Cách xác minh và retry an toàn là gì?
7. Bạn có thể cấu hình log ra `stderr` nhưng vẫn vô tình làm hỏng `stdout` bằng cách nào?
8. Trong một host sử dụng SDK quản lý subprocess, ai phải đóng stream và process handle?
9. Vì sao shutdown hook không nên phụ thuộc vào một network request mới đến dịch vụ có thể đang ngừng hoạt động?
10. Một lần shutdown PASS cần có những bằng chứng nào ngoài dòng log “Stopping”?

**Ghi nhớ:** với Spring AI MCP chạy **STDIO**, đóng kênh, đóng phiên MCP, đóng Spring ApplicationContext và kết thúc JVM là **những sự kiện khác nhau**. Một thiết kế đúng phải nối chúng thành quy trình kiểm soát được: ngừng nhận việc, xử lý in-flight có deadline, dọn tài nguyên đúng chủ sở hữu, bảo vệ giao dịch ghi và quan sát exit code. Giữ `stdout` thuần protocol, sử dụng `stderr` cho log và kiểm thử cả tình huống graceful lẫn mất kết nối đột ngột sẽ giúp MCP Server không để lại tài nguyên hoặc hành vi nghiệp vụ khó xác định.

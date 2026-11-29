# Mô phỏng timeout, ngắt mạng, phản hồi hỏng và server dừng đột ngột

## Mục tiêu và tình huống xuất phát

Trong **Spring AI MCP** (`SPRING_AI_MCP`), ứng dụng AI sử dụng MCP Client để khám phá tools, đọc resources, lấy prompts và đưa công cụ vào `ChatClient` qua tool callbacks. Những lời gọi này có thể đi qua **STDIO** (tiến trình MCP Server được chạy cục bộ) hoặc **Streamable HTTP** (MCP Server chạy ở máy/dịch vụ khác). Khi mọi thứ khỏe mạnh, cả hai transports đều trao đổi các thông điệp MCP/JSON-RPC nhất quán; khi có lỗi, **triệu chứng, thời điểm hỏng và biện pháp khôi phục** rất khác nhau.

Ví dụ: một trợ lý hỗ trợ khách hàng gọi `get_order_status` để đọc trạng thái đơn và `create_return_request` để tạo yêu cầu trả hàng. Nếu mạng ngắt đúng lúc server đã tạo yêu cầu nhưng response chưa tới client, ứng dụng **không được** mặc nhiên nói “yêu cầu thất bại, tôi sẽ thử lại” rồi tạo yêu cầu thứ hai. Nếu STDIO Server thoát giữa lúc đang xử lý một tool, client cần ghi nhận lỗi, giải phóng tài nguyên và chỉ khởi động lại theo chính sách. Nếu server trả JSON hỏng, client không thể đánh đồng đó với một kết quả nghiệp vụ lỗi.

Trong chương **Kiểm thử tích hợp và các tình huống lỗi**, bài này hướng dẫn thiết kế và chạy các bài kiểm thử có chủ đích cho **bốn nhóm sự cố chính**:

1. **Timeout:** chậm khởi động, chậm `initialize`, chậm `tools/call`, không hoàn tất response, vượt ngân sách thời gian người dùng.
2. **Ngắt mạng:** không kết nối được, connection reset, stream HTTP/SSE bị cắt, proxy mất gói hoặc downstream không sẵn sàng.
3. **Phản hồi hỏng:** JSON không parse được, JSON-RPC sai cấu trúc, mismatch request ID, content/schema sai hợp đồng, stdout STDIO bị lẫn logs.
4. **Server dừng đột ngột:** exit/crash trong khởi động, giữa request, sau commit nhưng trước response, restart và reconnect.

Sau bài học, bạn sẽ biết:

- Chọn **đúng tầng kiểm thử** giữa unit, protocol contract, integration, transport failure và chaos.
- Dựng **test fixtures có thể điều khiển**, tránh dùng server production hay mô hình ngôn ngữ thật cho mọi tình huống.
- Mô phỏng lỗi ở cả **MCP lifecycle** và hoạt động của tool, rồi kiểm chính xác kết quả, retry và cleanup.
- Xác định sự khác biệt giữa **transport error**, **JSON-RPC error** và **tool-level `isError`**.
- Viết các test Java/JUnit cho HTTP fault endpoint, bổ sung kiểm thử MCP SDK thật trên fixture server.
- Kiểm tra giới hạn thời gian, concurrency, idempotency, quyền truy cập và tính trung thực của `ChatClient` khi dependency hỏng.
- Thu thập telemetry, thiết kế tiêu chí PASS/FAIL và báo cáo lỗi có thể tái hiện.

> **Phạm vi và API:** Cấu hình `spring.ai.mcp.client.*`, các kiểu `McpSyncClient`/`McpAsyncClient`, event handlers, exception mapping và transport factory thay đổi theo phiên bản Spring AI/MCP Java SDK. Các ví dụ **JSON-RPC** thể hiện cấu trúc giao thức; các đoạn **Java JDK/JUnit** minh họa fixture có thể đưa vào dự án test; các bước **pseudocode** không phải lời cam kết về tên method của SDK. Cần khóa protocol version, BOM và SDK version trước khi viết integration test. Không chạy fault injection trên dịch vụ production hoặc dữ liệu thật.

## 1. Nhìn lỗi qua toàn bộ vòng đời kết nối MCP

Không phải mọi lỗi xảy ra tại `tools/call`. Một kết nối MCP thường đi qua:

~~~mermaid
flowchart LR
    Launch["Khởi động process / HTTP connect"] --> Init["initialize + capabilities"]
    Init --> Ready["notifications/initialized"]
    Ready --> Discover["tools/list, resources/list, prompts/list"]
    Discover --> Call["tools/call, resources/read, prompts/get"]
    Call --> Notify["Progress / notifications nếu hỗ trợ"]
    Notify --> Result["Response hoặc lỗi"]
    Result --> Continue["Nhiều requests / shutdown / reconnect"]
~~~

Sơ đồ mang tính khái quát: các notifications không bắt buộc cho mọi operation, và những lời gọi `list`/`get` có thể diễn ra nhiều lần theo session. **Kiểm thử phải đặt lỗi vào thời điểm cụ thể**, vì server chết trước khi initialize khác với server chết sau khi đã commit một transaction.

### 1.1. Ma trận giai đoạn × lỗi

| Giai đoạn | Timeout | Mạng/pipe ngắt | Phản hồi hỏng | Server crash |
| --- | --- | --- | --- | --- |
| Launch/connect | Spawn/connection quá hạn | DNS/TCP không tới nơi | HTTP response trước handshake không hợp lệ | Process chết ngay khi chạy |
| Initialize | Không có initialize response | Stream đứt giữa handshake | Sai `protocolVersion`/capabilities/JSON | Server thoát trước ready |
| Discover | `tools/list` trả quá chậm | Connection reset | `tools` không là array/schema sai | Crash khi quét registration |
| Tool call | Nghiệp vụ chạy quá deadline | Mất response giữa chừng | `isError`/content/id sai shape | Crash trước hoặc sau side effect |
| Notifications | Progress tới muộn | Stream bị cắt | Notification có `id`/payload sai | Server chết sau progress 80% |
| Reconnect/shutdown | Shutdown treo | Session/transport không còn | Metadata của session cũ không tương thích | Child process không được dọn |

Không nhất thiết test mọi ô theo mọi transport. Hãy chọn **các failure modes có thể xảy ra và có tác động đến sản phẩm**; với mỗi ô được chọn, ghi rõ input, điểm tiêm lỗi, oracle, giới hạn thời gian và điều kiện cleanup.

### 1.2. Luồng bình thường là đối chứng bắt buộc

Trước khi tiêm lỗi:

1. Khởi động MCP Server fixture và kết nối qua transport mục tiêu.
2. `initialize` thành công, protocol version/capabilities tương thích.
3. Gọi `tools/list`, xác minh tool name/schema.
4. Gọi một **read-only tool** với input hợp lệ; nhận response.
5. Khi cần, gọi thêm `resources/read` hoặc `prompts/get` để xác minh phạm vi.
6. Đóng session/process sạch và xác nhận không rò threads/pipes/connections.

Nếu happy path chưa PASS, một test timeout không chứng minh resilience: lỗi có thể do configuration, auth hoặc mismatched SDK version thay vì fault được tiêm.

## 2. Phân loại đúng ba lớp lỗi MCP

MCP dựa trên JSON-RPC, nhưng một **tool error** có cấu trúc khác **protocol error** và **transport error**.

| Lớp lỗi | Ví dụ | Oracle nên kiểm | Retry? |
| --- | --- | --- | --- |
| **Transport** | Connection refused, EOF, HTTP disconnect, timeout | Client không trả một result hợp lệ; có lỗi kết nối/timeout theo SDK | Chỉ theo policy, deadline và idempotency |
| **JSON-RPC** | `error` có `code`/`message`, request ID đúng | Error có cấu trúc theo giao thức | Thường không retry với invalid params/method |
| **Tool-level** | `tools/call` result có `isError:true` | Result hợp lệ nhưng nghiệp vụ/tool thất bại | Tùy loại nghiệp vụ, thường không retry mù |
| **Authentication/authorization** | HTTP 401/403; handler từ chối | Caller không được vượt quyền | Không bypass bằng token/server khác |
| **Malformed response** | JSON thiếu dấu ngoặc, shape sai, wrong ID | Parse/schema/correlation bị từ chối | Phân loại contract/transport; cảnh báo |

### 2.1. Tool-level error vẫn là một JSON-RPC result

~~~json
{
  "jsonrpc": "2.0",
  "id": 17,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Đơn hàng không đủ điều kiện trả hàng."
      }
    ],
    "isError": true
  }
}
~~~

Response này **hợp lệ về mặt kết cấu `tools/call`** nếu content đúng schema, dù operation thất bại. Một test lỗi giao thức không được nhận nhầm `isError:true` là JSON hỏng. Ngược lại, ứng dụng không được coi `HTTP 200 + result` là nghiệp vụ thành công mà bỏ qua `isError`.

### 2.2. JSON-RPC protocol error

~~~json
{
  "jsonrpc": "2.0",
  "id": 17,
  "error": {
    "code": -32602,
    "message": "Invalid params"
  }
}
~~~

Đây là **error object**, khác với `result`. Đừng giả định mọi exception Java sẽ luôn được serialize theo mã này; lớp MCP SDK/transport và chính sách ứng dụng quyết định cách map lỗi. Unit/contract tests nên kiểm mã và nội dung ở những chỗ protocol quy định, đồng thời tránh khẳng định lỗi business đều có một JSON-RPC code duy nhất.

### 2.3. Phản hồi sai không phải lỗi nghiệp vụ

~~~text
{"jsonrpc":"2.0","id":17,"result":
~~~

Đây là JSON bị cắt, không thể hoàn tất parse. Client nên xử lý thành **protocol/transport failure**, không trả một `ToolResult` với text “success” và cũng không đưa stack trace parser vào ngữ cảnh mô hình. Nếu server crash sau khi gửi fragment này, **trạng thái side effect vẫn chưa rõ**.

## 3. Xây dựng fixture có khả năng tiêm lỗi

Để test đúng nguyên nhân, bạn nên tách **hệ thống được kiểm thử** và **công cụ tạo lỗi**.

~~~mermaid
flowchart TB
    Test["JUnit / test orchestration"] --> Client["Spring AI application + MCP Client"]
    Client --> Fault["Fault adapter / proxy / fake endpoint"]
    Fault --> Server["MCP Server fixture"]
    Server --> Data["Fake backend / test database"]
    Test --> Fault
    Test --> Observer["Metrics, spans, process handles"]
    Test --> Data
~~~

### 3.1. Ba mức fixture

| Mức fixture | Dùng khi | Ví dụ |
| --- | --- | --- |
| **Pure unit fake** | Kiểm mapping exception/retry/timeout budget | Gateway giả ném lỗi có kiểm soát |
| **Protocol/transport fault fixture** | Kiểm parser, HTTP/STDIO connection, session | Loopback HTTP trả JSON hỏng; STDIO child tự exit |
| **Real MCP Server + proxy** | Kiểm ứng dụng/SDK thật khi network chậm/đứt | MCP Java SDK Server + Toxiproxy/netem hoặc test proxy |

**Không dùng mỗi mock `McpSyncClient` làm bằng chứng integration pass**: mock có thể ném đúng exception nhưng không chứng minh SDK giải mã lỗi hoặc transport giải phóng resources. Ngược lại, full integration test có thể chậm; pure unit test vẫn có ích để kiểm taxonomy và chính sách.

### 3.2. Một failure scenario phải có sáu trường

~~~text
Scenario:
  phase: tools/call after initialize
  transport: Streamable HTTP
  fault: close TCP connection before complete response
  tool: get_order_status (read-only)
  oracle: no successful result; timeout/connection failure within bound
  cleanup: close client/session/proxy, no active requests remain
~~~

Với **write tool**, thêm `backendStateBefore`/`backendStateAfter` và `idempotencyKey` để biết side effect thực tế. Không chỉ assert rằng client nhận một exception.

## 4. Nguyên tắc khiến fault tests lặp lại được

Một test network có thể thất bại không ổn định nếu phụ thuộc DNS Internet, máy của người phát triển hay việc gọi `Thread.sleep` với số mili-giây sát thời hạn.

### 4.1. Chọn điều khiển xác định

- Dùng **localhost/loopback ports** do test runtime cấp ngẫu nhiên; không cố định 8080/3000 nếu chạy song song.
- Dùng `CountDownLatch`/barrier/event để tiêm lỗi **sau khi server xác nhận đã nhận request**, thay vì đoán sau 200 ms.
- Dùng clock/fake scheduler khi test **policy timer**, và dùng real sockets/processes cho integration transport.
- Đặt **hard upper bound** cho mọi await/join/test, kể cả cleanup.
- Tách test ảnh hưởng OS/network sang môi trường cô lập, không sửa network hệ điều hành đang phục vụ production.
- Ghi seed/version/protocolVersion/transport để tái hiện.
- Tắt hoặc cố định retry tự động nếu test đang muốn quan sát **một attempt**; test retry là một test khác.
- Đừng cho test dùng credentials, documents hay transactions production.

### 4.2. Thời gian tương đối và race conditions

Giả sử test mong:

~~~text
Client timeout: 100 ms
Fixture delay: 800 ms
Test outer deadline: 3 seconds
~~~

Khoảng cách giữa các giá trị này giảm flakiness so với timeout 100 ms và server delay 105 ms. Nhưng môi trường CI vẫn có thể chậm; một test thời hạn cần assert **đã timeout trong một khoảng hợp lý**, không assert thời điểm chính xác tới mili-giây.

### 4.3. Hai loại bằng chứng độc lập

Trong test failure, luôn cố kiểm:

1. **Client-visible outcome:** exception/error/degraded response, latency.
2. **Server-side observed outcome:** request count, có vào handler không, có commit dữ liệu không, các sessions còn hoạt động không.

Nếu chỉ kiểm phía client, bạn không thể phân biệt “không gửi request” với “server đã commit nhưng response mất”.

## 5. Kiểm thử timeout: timeout nào đang xảy ra?

| Thời hạn | Nơi xuất hiện | Khả năng quan sát |
| --- | --- | --- |
| **Process startup** | STDIO launcher khởi động JAR/script | Process chưa sẵn sàng, initialize chưa gửi |
| **Connection timeout** | HTTP/TLS network | Chưa thiết lập kết nối |
| **Initialize deadline** | MCP handshake | Chưa có capabilities |
| **List/get deadline** | `tools/list`/`prompts/get`/`resources/read` | Chưa nhận metadata/result |
| **Tool call deadline** | `tools/call` | Nghiệp vụ có thể đang chạy |
| **Total user request** | ChatClient model + tools + final response | User có thể nhận timeout dù tool đã trả |
| **Shutdown deadline** | Đóng client, process, stream | Có thể rò process/threads nếu không bound |

**Timeout ở client không tự hủy công việc server.** Khi client không còn chờ, backend có thể vẫn chạy hoặc đã commit transaction. Với tool đọc, retry có thể hợp lý; với tool ghi, phải xác minh trạng thái/idempotency trước khi thử lại.

### 5.1. Time budget xuyên nhiều tầng

~~~mermaid
gantt
    title Ví dụ ngân sách 10 giây cho một yêu cầu
    dateFormat X
    axisFormat %s
    section Thời gian
    Model chọn tool       :a, 0, 2
    Chờ bulkhead         :b, 2, 3
    MCP tool call        :c, 3, 7
    Model trả lời cuối   :d, 7, 9
    Safety margin        :e, 9, 10
~~~

Đây là minh họa phân bổ ngân sách, không phải bảo đảm các bước chạy tuần tự với thời gian chính xác. Nếu user deadline chỉ còn 2 giây, đừng tạo một tool call có timeout 8 giây rồi cố chờ. Thời gian chờ permit/retry phải nằm trong remaining deadline.

### 5.2. Test tool chạy chậm

Thiết kế một read-only tool fixture:

~~~text
@Tool or MCP tool specification: slow_lookup(recordId)

When invoked:
  - signal "handler entered"
  - wait on a test-controlled latch
  - once latch released, return a known result

Test:
  - client deadline is shorter than release time
  - assert timeout / no successful result
  - release latch in finally
  - assert in-flight count returns to zero after cleanup
~~~

Ở bản Spring AI/MCP Java SDK thực, chú thích đăng ký MCP tool và API gửi response cần kiểm theo version. **Không đưa test latch vào production handler**. Latch giúp kiểm đúng thời điểm fault, không chỉ đoán dựa vào `sleep`.

### 5.3. Test timeout rồi backend commit

Với `create_return_request`:

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    participant DB as Test database
    C->>S: tools/call create_return_request(idempotencyKey=req-7)
    S->>DB: Commit return request
    DB-->>S: Commit thành công
    Note over C,S: Test cắt/trì hoãn response
    C--xS: Client timeout
    C->>S: Query status/retry theo idempotency policy
    S->>DB: Tra outcome đã commit
    DB-->>S: Original result, không ghi lần hai
    S-->>C: Known logical outcome
~~~

**Oracle bắt buộc:** database chỉ có **một** logical return request. Test fail nếu client nói “chắc chắn chưa ghi” hoặc retry tạo bản ghi thứ hai. Nếu không có idempotency/status API, ứng dụng phải báo **chưa xác minh được trạng thái**, không tự báo thất bại chắc chắn.

## 6. Mô phỏng HTTP timeout và phản hồi hỏng bằng Java JDK

Để kiểm transport/parser, có thể dựng một **fault endpoint** trong test bằng JDK `HttpServer` (module `jdk.httpserver`). Đây không phải full MCP Server; nó chỉ phát ra các response giả để mô phỏng những trường hợp một MCP Client gặp trên HTTP.

### 6.1. Fixture có mode

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicReference;

final class FaultyMcpHttpEndpoint implements AutoCloseable {
    enum Mode {
        DELAYED,
        MALFORMED_JSON,
        TRUNCATED_JSON,
        CONNECTION_CLOSED,
        HTTP_503,
        JSONRPC_ERROR
    }

    private final HttpServer server;
    private final ExecutorService workers =
            Executors.newFixedThreadPool(2);
    private final AtomicReference<Mode> mode =
            new AtomicReference<>(Mode.HTTP_503);

    FaultyMcpHttpEndpoint() throws IOException {
        server = HttpServer.create(
                new InetSocketAddress(
                        InetAddress.getByName("127.0.0.1"), 0), 0);
        server.createContext("/mcp", this::respond);
        server.setExecutor(workers);
        server.start();
    }

    void mode(Mode next) {
        mode.set(next);
    }

    int port() {
        return server.getAddress().getPort();
    }

    private void respond(HttpExchange exchange) throws IOException {
        try {
            switch (mode.get()) {
                case DELAYED -> {
                    try {
                        Thread.sleep(800);
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        return;
                    }
                    write(exchange, 200,
                            "{\"jsonrpc\":\"2.0\",\"id\":17,\"result\":{}}");
                }
                case MALFORMED_JSON ->
                        write(exchange, 200,
                                "{\"jsonrpc\":\"2.0\",\"id\":17,\"result\":");
                case TRUNCATED_JSON ->
                        write(exchange, 200, "{\"messages\":[");
                case CONNECTION_CLOSED -> exchange.close();
                case HTTP_503 ->
                        write(exchange, 503, "unavailable in test");
                case JSONRPC_ERROR ->
                        write(exchange, 200,
                                "{\"jsonrpc\":\"2.0\",\"id\":17," +
                                "\"error\":{\"code\":-32602," +
                                "\"message\":\"Invalid params\"}}");
            }
        } finally {
            exchange.close();
        }
    }

    private static void write(
            HttpExchange exchange, int status, String body)
            throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "application/json");
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(bytes);
        }
    }

    @Override
    public void close() {
        server.stop(0);
        workers.shutdownNow();
    }
}
~~~

**Đọc kỹ giới hạn của fixture:**

- Đây chỉ là **HTTP fault injector**, không phải server tuân thủ MCP handshake/capabilities/Streamable HTTP session/SSE. Nó có thể phục vụ các **raw HTTP/parser tests**; không thể dùng các response `id=17` của nó như một MCP Server hoàn chỉnh.
- `TRUNCATED_JSON` ở đây gửi **HTTP body hoàn tất nhưng JSON không hoàn chỉnh**, hữu ích để test JSON parsing. Muốn kiểm **socket bị cắt giữa payload**, cần proxy/raw TCP fixture hoặc phương thức đóng stream trước khi gửi đủ bytes.
- `DELAYED` trả một response JSON-RPC kết cấu chung có thể không đúng schema của operation mà MCP Client đang gọi; nó chỉ mô phỏng **chậm**, không chứng minh contract của `tools/call`.
- `CONNECTION_CLOSED` cho phép quan sát disconnect, nhưng HTTP libraries có thể biểu diễn bằng loại exception khác nhau hoặc tự retry một số điều kiện. Assert **failure class/absence of valid result**, không hard-code tên exception khi SDK chưa cam kết.
- Fixture dùng **loopback và fixed thread pool**; chạy trong test cô lập. `close()` dọn HTTP server và executor; các tests cần bọc `try-with-resources`.

### 6.2. JUnit raw HTTP tests

Đây là kiểm thử transport ở mức JDK `HttpClient`, **chưa phải kiểm thử MCP Java SDK**:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FaultyMcpHttpEndpointTest {

    private final HttpClient http = HttpClient.newHttpClient();
    private final ObjectMapper mapper = new ObjectMapper();

    private static HttpRequest request(int port) {
        return HttpRequest.newBuilder(
                        URI.create("http://127.0.0.1:" + port + "/mcp"))
                .timeout(Duration.ofMillis(100))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"jsonrpc\":\"2.0\",\"id\":17," +
                        "\"method\":\"tools/list\",\"params\":{}}"))
                .build();
    }

    @Test
    void delayedEndpointExceedsHttpDeadline() throws Exception {
        try (var fixture = new FaultyMcpHttpEndpoint()) {
            fixture.mode(FaultyMcpHttpEndpoint.Mode.DELAYED);

            assertThrows(HttpTimeoutException.class,
                    () -> http.send(
                            request(fixture.port()),
                            HttpResponse.BodyHandlers.ofString()));
        }
    }

    @Test
    void malformedJsonIsNotAValidMcpResponse() throws Exception {
        try (var fixture = new FaultyMcpHttpEndpoint()) {
            fixture.mode(FaultyMcpHttpEndpoint.Mode.MALFORMED_JSON);

            HttpResponse<String> response = http.send(
                    request(fixture.port()),
                    HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            assertThrows(
                    com.fasterxml.jackson.core.JsonProcessingException.class,
                    () -> mapper.readTree(response.body()));
        }
    }

    @Test
    void http503IsNotSuccessfulMcpResult() throws Exception {
        try (var fixture = new FaultyMcpHttpEndpoint()) {
            fixture.mode(FaultyMcpHttpEndpoint.Mode.HTTP_503);
            HttpResponse<String> response = http.send(
                    request(fixture.port()),
                    HttpResponse.BodyHandlers.ofString());
            assertEquals(503, response.statusCode());
        }
    }
}
~~~

**Ghi chú:** phụ thuộc Jackson/JUnit phải có trong project test. `HttpTimeoutException` là kỳ vọng ở JDK HTTP client với fixture delayed; khi thêm proxy, connection timeout hoặc SDK wrapper, exception cuối có thể bị bọc. Vì vậy test trên kiểm **JDK transport behavior**, còn `McpSyncClient`/`McpAsyncClient` integration cần test riêng với exception mapping của version đang dùng.

### 6.3. Phản hồi JSON hợp lệ nhưng sai hợp đồng

Đừng chỉ test JSON parser. Một server có thể trả:

~~~json
{
  "jsonrpc": "2.0",
  "id": 17,
  "result": {
    "tools": "not-an-array"
  }
}
~~~

JSON này **parse được**, nhưng không đúng schema `tools/list`. Contract test phải phát hiện sai kiểu `tools`, không coi “parse thành công” là MCP success.

## 7. Phản hồi hỏng: taxonomy và test oracles

Các trường hợp sau đều cần được phân biệt:

| Failure | Fixture | Kết quả mong đợi |
| --- | --- | --- |
| JSON không parse | Thiếu `}` hoặc dấu quote | Protocol parse error, không dùng content |
| JSON-RPC version sai | `"jsonrpc":"1.0"` | Reject/contract failure |
| Sai response ID | Request `id=17`, response `id=18` | Không ghép nhầm với request 17 |
| Thiếu `id` trong response | Response không có ID | Không coi là response hợp lệ cho request |
| Có cả `result` và `error` | JSON-RPC response ambiguous | Reject theo JSON-RPC |
| Cả `result` lẫn `error` đều thiếu | Response không đủ shape | Reject |
| `tools/list` có `tools` kiểu string | Sai MCP schema | Contract failure |
| `tools/call` `content` sai kiểu | `content` không là array | Contract failure |
| `prompts/get` `messages` không hợp lệ | Role/content sai shape | Contract failure |
| `resources/read` content sai | URI/MIME/blob/text không phù hợp | Contract failure |
| UTF-8 không hợp lệ | Byte sequence malformed | Decoder/transport error |
| Content-Type bất thường | Endpoint trả HTML thay vì MCP | Transport/protocol error |
| Response body quá lớn | Nhiều MB hơn policy | Bounded receive/early rejection |
| Notification có `id` | Server gửi event sai cấu trúc | Không ghép như RPC response |
| Progress token lạ | Event không thuộc request | Ignore/quarantine và log an toàn |
| Truncated HTTP stream | TCP close trước khi đủ bytes | Transport error; request outcome uncertain |
| STDIO có banner/log | Dòng `Starting server...` trên stdout | Protocol parser không nhận như JSON-RPC |

### 7.1. Phản hồi sai ID khi có nhiều calls đồng thời

Giả sử hai requests đang in-flight:

~~~text
Client gửi:
  id=17 -> get_order_status(A)
  id=18 -> get_order_status(B)

Fault fixture:
  Trả result của A nhưng id=18.
~~~

Nếu client chỉ dựa thứ tự nhận thay vì correlation ID, nó có thể trả trạng thái đơn A cho người hỏi B — **lỗi dữ liệu nghiêm trọng**. Test phải chắc chắn các responses không bị swap hoặc cross-tenant leak. Một SDK đúng thường quản lý ID, nhưng integration test của application bridge vẫn phải kiểm rằng nó không tự tái sử dụng/copy responses sai.

### 7.2. JSON-RPC notification không có ID

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/progress",
  "params": {
    "progressToken": "work-17",
    "progress": 2,
    "total": 4
  }
}
~~~

Đây là notification hợp lệ khi đúng contract, không phải response hoàn tất. Client không được coi progress 4/4 là bằng chứng `tools/call` thành công hoặc transaction đã commit.

### 7.3. Tránh fake “thành công” khi parsing lỗi

Đây là anti-pattern:

~~~java
// KHÔNG LÀM:
// try { return parseToolResponse(body); }
// catch (Exception e) { return new ToolResult("OK"); }
~~~

Khi response hỏng, **thông tin kết quả không xác thực được**. Adapter cần báo lỗi có cấu trúc, giữ correlation ID, không tạo kết quả success giả và không đưa raw exception stack trace/response chứa dữ liệu nhạy cảm vào model context.

## 8. Mô phỏng ngắt mạng ở Streamable HTTP

Không có “một loại” mất mạng. Những điểm cắt khác nhau dẫn tới kết quả khác nhau:

1. Không tìm thấy DNS/không kết nối TCP.
2. TLS handshake lỗi hoặc chứng thư không hợp lệ.
3. Connection đóng trước khi request được gửi đầy đủ.
4. Proxy cắt sau khi request đã tới server nhưng **trước khi server phản hồi**.
5. Streamable HTTP/SSE bị cắt giữa quá trình nhận nhiều events.
6. Client có một MCP session ID cũ nhưng server đã restart và không còn session.
7. Mạng hồi phục nhưng access token hoặc capabilities đã thay đổi.

### 8.1. Sơ đồ packet loss/reset

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant P as Fault proxy
    participant S as MCP Server
    C->>P: POST /mcp tools/call
    P->>S: Forward request
    S->>S: Execute handler
    Note over P,S: Test bật TCP reset / cut response
    S-->>P: Result
    P--xC: Connection closed
    Note over C: Outcome unknown, không suy chắc rollback
~~~

**Cần phân biệt** cắt request trước khi server nhận với cắt response sau khi server xử lý. Hai trường hợp có thể giống nhau từ phía client, nhưng trạng thái side effect khác nhau hoàn toàn.

### 8.2. Công cụ tạo lỗi

- **Toxiproxy**: proxy TCP và điều khiển latency, bandwidth, reset/connection cut theo API/phiên bản; phù hợp integration tests có TCP dependency.
- **Linux `tc netem`**: delay/loss/reorder trên network namespace test riêng; yêu cầu quyền OS, không dùng trên host production.
- **Testcontainers + proxy**: tạo MCP Server, database, proxy và network riêng trong CI nếu môi trường hỗ trợ.
- **Custom Java HTTP server**: phù hợp trả status/malformed JSON/delay nhưng không mô phỏng toàn bộ real network stack.
- **MockWebServer/WireMock**: phù hợp các HTTP responses có kiểm soát; chú ý cách streaming và actual SDK transport.

Không assume cứ “đã dùng Toxiproxy” là **MCP protocol tương thích**: proxy chỉ làm biến đổi network behavior, còn MCP Server thật vẫn phải xử lý handshake, session và JSON-RPC.

### 8.3. Pseudocode bài test ngắt response

~~~text
start real MCP Streamable HTTP Server on isolated test port
start TCP proxy forwarding to that server
configure MCP Client URL = proxy URL
initialize client; verify tools/list

block server tool on test latch after it receives tools/call
issue get_order_status asynchronously
await "handler entered" event
enable proxy downstream->client connection cut
release handler latch

assert no valid CallToolResult is delivered
assert client finishes/fails within bounded deadline
assert in-flight and proxy connections eventually drain
assert logs contain correlationId, not raw tokens/payloads
~~~

Tên lệnh là **test workflow pseudocode**, không phải API Toxiproxy Java được bảo đảm. Tên toxic, cách xử lý close và việc request đã được server nhận khác theo version. Test nên quan sát **server-side handler counter/latch** để xác nhận điểm cắt đúng.

### 8.4. Khôi phục kết nối

Sau network recovery, không mặc định MCP Client cũ còn session hợp lệ:

- Kiểm lifecycle/reconnect semantics của transport/SDK.
- Nếu cần, tạo client/session mới và chạy `initialize` lại.
- Tải lại `tools/list`/`prompts/list`/`resources/list` khi cache không còn tin cậy.
- Xác thực token/authorization của HTTP request mới.
- Không tái sử dụng progress token hoặc request ID cũ làm chứng cứ operation còn sống.
- Với write tool, **tra outcome đã commit** trước khi retry.

## 9. Kiểm thử STDIO: tiến trình, pipes và stdout

Ở transport STDIO, một MCP Server thường được client khởi chạy dưới dạng child process. Không có kết nối TCP giữa hai tiến trình cục bộ theo cơ chế STDIO thông thường; tương đương của “mất kết nối” là **pipe bị đóng, EOF, child process chết hoặc reader/writer lỗi**.

### 9.1. Các lỗi đặc trưng

| Failure | Cách tạo trong test | Oracle |
| --- | --- | --- |
| Executable không tồn tại | Đường dẫn test sai có chủ đích | Startup error, không treo mãi |
| Process không có quyền chạy | Chạy file thiếu executable permission | Spawn failure có phân loại |
| Server không đọc stdin | Child mở nhưng không consume | Initialize deadline/timeout |
| Server không ghi stdout | Child chờ mãi | Timeout; cleanup process |
| Server in banner stdout | `System.out.println` trước JSON-RPC | Parse/protocol error |
| Server ghi logs stderr | Viết stderr giới hạn | Không phá JSON-RPC stdout |
| Server crash trước initialize | Child exit nonzero ngay startup | Fail nhanh, không có phantom session |
| Server crash giữa tool call | Force exit sau handler entry | Pending call fail, no hang |
| Child đóng stdout nhưng chưa exit | Đóng stream | EOF/transport termination |
| Parent không consume stderr | Child viết nhiều stderr | Test phát hiện pipe/backpressure deadlock |
| Client shutdown | Đóng stream/terminate child | Không còn orphan process |

### 9.2. Một STDIO fault fixture Java đơn giản

Để thử **lỗi ở thời điểm bắt đầu**, có thể dùng một test child class (không phải MCP Server hợp lệ):

~~~java
public final class BrokenStdioStartupFixture {

    public static void main(String[] args) {
        String mode = args.length == 0 ? "crash" : args[0];

        switch (mode) {
            case "crash" -> {
                System.err.println("test fixture: startup crash");
                System.exit(23);
            }
            case "banner" -> {
                // Có chủ đích làm bẩn protocol stream trong test.
                System.out.println("Starting example MCP server...");
                System.out.flush();
                System.exit(24);
            }
            case "silent" -> {
                try {
                    Thread.sleep(3_000);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                }
            }
            default -> System.exit(25);
        }
    }
}
~~~

Class này chỉ là **negative test fixture**. Không deploy nó làm MCP Server. Các tests `crash`, `banner`, `silent` xác minh client **phát hiện lỗi startup/initialize và dọn tiến trình**, không dùng để kiểm `tools/call` khi server đã initialized.

### 9.3. Java kiểm soát tiến trình trong test harness

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

final class StdioProcessProbe {

    static int runCrashFixture(Path javaExecutable,
                               String classpath)
            throws IOException, InterruptedException {

        Process process = new ProcessBuilder(
                javaExecutable.toString(),
                "-cp", classpath,
                "BrokenStdioStartupFixture", "crash")
                .start();

        try {
            if (!process.waitFor(2, TimeUnit.SECONDS)) {
                throw new AssertionError(
                        "Crash fixture không kết thúc trong deadline");
            }
            return process.exitValue();
        } finally {
            if (process.isAlive()) {
                process.destroy();
                if (!process.waitFor(1, TimeUnit.SECONDS)) {
                    process.destroyForcibly();
                }
            }
        }
    }
}
~~~

Đây là **harness tiến trình đơn giản** chỉ dành cho fixture vốn không đọc/ghi nhiều. Với server thật, cần **consume stdout/stderr có giới hạn**, quản lý process descendants và pipes để tránh deadlock. `Process.destroyForcibly()` nhắm process đó, **không bảo đảm dừng mọi child processes của nó**; khi test server tạo descendants, cần cơ chế OS/process-tree cleanup hoặc sandbox.

### 9.4. Crash giữa tool call cần một fixture MCP Server thật

Sau khi `initialize` và `tools/list` đã thành công:

~~~text
Given:
  MCP STDIO server fixture có tool "read_item"
  Handler khi vào sẽ signal "started" qua test-controlled channel
  Client đã initialize và gọi tools/call

When:
  Test harness nhận "started"
  Harness dừng child process hoặc kích hoạt controlled crash

Then:
  Pending call kết thúc bằng transport/process failure trong deadline
  No fabricated CallToolResult success
  Pipes/process resources được cleanup
  Client chỉ restart theo policy có giới hạn, không loop vô hạn
~~~

Đây là **pseudocode test workflow**. Dùng kênh điều khiển riêng (test IPC, marker file trong temp dir hoặc HTTP test-only control endpoint) để signal handler entry; **không in signal lên MCP stdout**, vì chính điều đó sẽ làm hỏng test.

## 10. Server dừng đột ngột: bốn thời điểm khác nhau

| Thời điểm crash | Rủi ro | Kỳ vọng |
| --- | --- | --- |
| Trước initialize | Client chưa có session hợp lệ | Startup failure, không gửi tool |
| Sau initialize trước request | Catalog/session cũ không còn dùng được | Detect EOF/reconnect và refresh |
| Giữa read-only tool | Chưa nhận kết quả | Timeout/failure; retry có kiểm soát |
| Sau write commit trước response | Side effect đã tồn tại nhưng client không biết | Không retry mù, reconcile/idempotency |

### 10.1. Không mặc định server restart là continuation

Một server STDIO mới không tự giữ state trong memory của process cũ; một MCP Server HTTP restart cũng có thể mất session/caches. Khi client reconnect:

- Tạo lại handshake/capabilities theo version.
- Tải lại catalog nếu cần.
- Không tự ghép response mới với request IDs cũ.
- Không tiếp tục gửi progress cho operation đã không còn biết trạng thái.
- Các long-running jobs phải dựa trên **durable job IDs** nếu cần tồn tại qua restart.

### 10.2. Restart backoff và giới hạn

Nếu STDIO Server crash ngay startup mà client liên tục restart không delay:

~~~text
Crash -> restart -> crash -> restart -> ...
~~~

ứng dụng có thể làm cạn CPU, logs, memory hoặc bị rate-limit từ downstream. Áp dụng:

- Retry/restart budget hữu hạn.
- Exponential backoff + jitter.
- Circuit breaker/cooldown cho dependency không khỏe khi phù hợp.
- Alert sau một ngưỡng thất bại, không ẩn nguyên nhân.
- Tắt auto-restart đối với lỗi cấu hình cố định (thiếu binary, sai credentials).

Không ép OPEN breaker vì business error; không dùng restart để xử lý HTTP 403 hay tool `isError=true` do input không hợp lệ.

### 10.3. Kiểm crash không để lại dữ liệu sai

Một integration test nên có **test database** với transaction thật hoặc fake backend ghi commit marker. Khi kill process ở nhiều checkpoints:

~~~text
checkpoint A: trước khi validate request
checkpoint B: sau validate, trước transaction
checkpoint C: trước commit
checkpoint D: sau commit, trước MCP response
checkpoint E: sau khi response đã gửi đầy đủ
~~~

Với mỗi checkpoint, kiểm backend state. Nếu state ở D là “đã commit”, client không thể suy “failed action” chỉ vì socket/pipe đứt. Đây là phần quan trọng nhất của failure testing với tools có side effects.

## 11. Kiểm thử tích hợp Spring AI MCP Client

Một luồng Spring AI thường có:

~~~text
ChatClient
  -> model requests tool name / arguments
  -> ToolCallback (or ToolCallbackProvider)
  -> selected MCP Client
  -> MCP transport and session
  -> server tool handler
  -> CallToolResult or failure
~~~

Với failure tests, bạn cần **biết cụ thể lời gọi đã đi qua callback nào**. Nếu ứng dụng có 2 connections và cùng tool name `search`, không gắn fault vào một server rồi quan sát response từ server khác để kết luận test PASS.

### 11.1. Cấu hình minh họa

~~~yaml
spring:
  ai:
    mcp:
      client:
        enabled: true
        type: SYNC
        request-timeout: 3s
        streamable-http:
          connections:
            orders:
              url: http://127.0.0.1:18081/mcp
~~~

`127.0.0.1:18081` và `request-timeout` ở đây là **ví dụ**, không nên cố định trong CI. Khi code thật, dùng cổng do fixture/proxy cấp, inject URL vào application context hoặc dynamic properties trước khi tạo client. Cấu trúc properties và ý nghĩa timeout cần xác minh với Spring AI starter version.

### 11.2. Test SDK Client không phụ thuộc ChatClient

Trước khi thử model:

~~~text
start MCP Server fixture
create McpSyncClient/McpAsyncClient with test transport
client.initialize()
assert tools/list contains expected tool

inject fault before tools/call
invoke tool through SDK client
assert timeout/transport/protocol outcome correctly classified
assert no lingering in-flight call after cleanup

client.close() (or version-specific lifecycle close)
stop fixture and release ports/processes
~~~

Đây là **pseudocode**, vì các method overload/close API thay đổi theo version. Đảm bảo initialization diễn ra **trước khi kích hoạt lỗi** nếu mục tiêu là test tools/call; ngược lại bạn sẽ chỉ test handshake failure.

### 11.3. Test ChatClient bridge dùng stub model

LLM thật có thể chọn tool khác, không gọi tool hoặc gọi nhiều lần tùy ngữ cảnh, khiến fault test thiếu ổn định. **Stub model** nên phát ra một tool call xác định:

~~~text
model output:
  function/tool name = get_order_status
  arguments = {"orderId":"TEST-ORDER-1"}

fault:
  orders MCP returns invalid JSON during tools/call

expected application outcome:
  no fabricated order status
  safe user-facing error message / explicit failure
  no backend side effect
  trace says MCP_PROTOCOL_INVALID_RESPONSE
~~~

Test này chứng minh **tích hợp từ model tool-calling tới MCP Client** mà không cần gọi model provider ngoài. Với các API test của Spring AI, hãy dùng model stub/fixtures đúng version. Không tự cho rằng `ChatClient` luôn xử lý mọi exception theo một fallback có sẵn.

### 11.4. Kiểm tool callback không bị bypass

Nếu ứng dụng đặt circuit breaker, bulkhead hoặc guard tại một `GuardedMcpToolCallback`, integration test cần chứng minh `ChatClient` thực sự dùng callback **đã bọc guard**, không phải một callback thô do auto-config cũng cung cấp. Đo số requests tới server khi breaker OPEN: nếu vẫn tăng, guard không được wired đúng.

## 12. Retry policy và idempotency khi có sự cố

Không có một chiến lược retry phù hợp với mọi MCP methods.

| Operation | Sau timeout/network reset | Lý do |
| --- | --- | --- |
| `tools/list` | Có thể retry có giới hạn | Discovery thường không side effect |
| `resources/read` | Có thể retry nếu policy cho phép | Đọc, nhưng cần freshness/auth |
| `prompts/get` | Có thể retry khi deterministic | Template có thể phụ thuộc dữ liệu/tenant |
| `get_order_status` | Có thể retry có giới hạn | Read-only theo domain contract |
| `create_return_request` | Chỉ khi có idempotency/reconciliation | Có side effect |
| `approve_refund` | Tránh retry tự động | Rủi ro tài chính và approval |

### 12.1. “At least once” không đồng nghĩa “exactly once”

Khi một client gửi retry, server có thể nhận **nhiều attempts**. Một MCP request ID hoặc progressToken không tự là **business idempotency key**. Nếu tool ghi dữ liệu, idempotency key cần được bind với:

- Actor/tenant đã xác thực.
- Operation name và normalized payload.
- Business object/transaction.
- Kết quả đã commit hoặc trạng thái đang xử lý.
- Thời gian lưu record tương thích retry window.

Không coi chuỗi key do model tạo ra là bằng chứng authorization.

### 12.2. Test duplication sau mất response

~~~text
given:
  request has idempotencyKey = "test-return-17"
  server applies write and commits
  fault proxy drops only the response

when:
  client records outcome as UNKNOWN
  workflow queries status or retries with same key and payload

then:
  database has one logical return request
  repeated request returns stored/consistent outcome
  no second mutation or double charge
~~~

Đối với read-only requests, retry vẫn phải tôn trọng concurrency limits, deadline và rate limits. Hai tầng tự retry chồng lên nhau có thể gây **retry storm** khi server vừa phục hồi.

### 12.3. Khi nào tuyệt đối không thử lại?

- Invalid arguments/schema hay unknown method/tool name mà không có version negotiation/correction.
- HTTP 401/403 mà chưa khôi phục credentials/scope hợp lệ; không dùng service account mạnh hơn để “sửa”.
- Business state denied như “đơn không đủ điều kiện”.
- Write operation không có idempotency và không thể xác minh outcome.
- Caller đã hủy yêu cầu hoặc user approval đã hết hạn.

Đừng dùng server khác có tool name trùng để vượt qua một quyết định bảo mật hoặc ranh giới dữ liệu.

## 13. Circuit breaker, bulkhead và fault injection

Integration fault tests là cơ hội kiểm tra các resilience guards **đã có hiệu lực thực**, không chỉ tồn tại trong YAML/annotation.

### 13.1. Ví dụ tình huống

~~~text
orders-mcp:
  maxConcurrentCalls = 4
  requestTimeout = 2s
  breaker opens after enough infra failures

catalog-mcp:
  separate bulkhead and breaker

test:
  make orders calls timeout repeatedly
  assert orders breaker opens according to window config
  next orders call is rejected locally (no downstream request)
  catalog calls still succeed within their SLO
~~~

**Ngưỡng là ví dụ**. Circuit breaker không nên mở do `isError:true` nghiệp vụ, JSON Schema invalid, HTTP 401/403 hay `BulkheadFullException` cục bộ nếu policy chỉ đo sức khỏe server. Bọc đúng invocation boundary; không tạo breaker mới cho mỗi call.

### 13.2. Test full/timeout cleanup

Với semaphore bulkhead cap 4:

1. Đưa 4 read-only calls vào server và giữ chúng ở latch.
2. Gửi call thứ 5; nếu `maxWaitDuration=0`, kiểm fail fast.
3. Cắt connection của một trong 4 calls.
4. Giải phóng latch/đợi cleanup.
5. Kiểm số available permits trở lại đúng giá trị, không bị leak.

Một SDK future đã timeout không tự chứng minh backend task dừng; nhưng **client bulkhead permit** phải được quản lý theo contract của decorator. Nếu permit không trả về khi pipeline đã terminate, các requests sau sẽ bị từ chối mãi.

### 13.3. Nhiều replicas

Giới hạn concurrency trong một JVM không tương đương giới hạn toàn hệ thống. Nếu 5 replicas × 4 permits, downstream có thể thấy **20** requests đồng thời. Test capacity cần tính tổng instances hoặc thêm server-side admission controls.

## 14. Phản hồi lỗi cho ChatClient và người dùng

Một ứng dụng AI không nên giấu rằng dữ liệu cần xác minh hiện không có sẵn. Ví dụ khi `get_order_status` timeout:

> Không thể xác minh trạng thái đơn hàng ở thời điểm này do dịch vụ tra cứu chưa phản hồi. Tôi chưa có bằng chứng đơn đã giao hoặc được hoàn tiền; vui lòng thử lại sau hoặc tra cứu trạng thái từ kênh chính thức.

Đó là **degraded mode trung thực**. Tránh:

- Tự suy “đơn đã giao” từ thông tin cũ không có nguồn.
- Đưa raw stack trace, bearer token, connection URL nội bộ hoặc SQL vào prompt.
- Tự động gọi một tool ghi dữ liệu khác để “sửa” lỗi tool đọc.
- Chuyển sang MCP Server khác có dữ liệu tenant/authorization khác.
- Trả “đã hoàn tất” khi response đã bị cắt và trạng thái nghiệp vụ chưa rõ.

### 14.1. Error taxonomy phía ứng dụng

~~~text
MCP_CONNECTION_FAILED
MCP_INITIALIZE_TIMEOUT
MCP_CALL_TIMEOUT
MCP_PROTOCOL_INVALID_RESPONSE
MCP_SESSION_LOST
MCP_SERVER_EXITED
MCP_TOOL_BUSINESS_ERROR
MCP_AUTH_REJECTED
MCP_LOCAL_OVERLOAD
MCP_UNKNOWN_WRITE_OUTCOME
~~~

Đây là **application error categories**, không phải các mã JSON-RPC chuẩn. Mỗi category nên có:

- Log/metric và correlation ID.
- Message an toàn cho user/model.
- Retry policy hoặc “no retry”.
- Cách cleanup/reconnect.
- Dấu hiệu side effect có thể đã xảy ra.

### 14.2. Phân loại ở tầng đúng

HTTP 503 không phải MCP `isError:true`. Socket EOF không phải JSON-RPC error object. JSON parse thất bại không phải nghiệp vụ “order not found”. Một adapter rõ ràng sẽ không biến **thất bại hạ tầng** thành **dữ liệu nghiệp vụ âm tính**.

## 15. Bảo mật trong kiểm thử sự cố

Fault injection có thể vô tình tạo ra những hành vi nguy hiểm, ngay cả trong môi trường test:

- Server fixture ghi log toàn bộ `Authorization` header/token khi ném lỗi.
- Core dump chứa secrets trong memory.
- Test cắt network trên máy dùng chung làm gián đoạn dịch vụ khác.
- Test kill bằng PID không xác định, dừng nhầm process của người dùng.
- Retry tool ghi chạy trên database không được reset.
- Test prompt injection dùng dữ liệu riêng thật để “kiểm leak”.
- Proxy ghi lại đầy đủ request/response chứa PII.

### 15.1. Quy tắc bắt buộc

1. Dùng **isolated test ports, processes, containers và fake credentials**.
2. Khi kill process, giữ `ProcessHandle` hoặc container ID **do chính test tạo**, không dùng tìm process theo tên rồi kill hàng loạt.
3. Không thay đổi firewall/route trên host production; với network emulation dùng namespace/container riêng.
4. Với HTTP authentication, phải kiểm 401/403 còn hiệu lực sau reconnect.
5. Không dùng `Mcp-Session-Id` như access token; session identity không cấp quyền.
6. Với STDIO, stdout chỉ dành cho MCP, stderr logs cần redaction.
7. Sau test, xác nhận không còn ports, child processes, proxy toxics hay test credentials bị giữ.
8. Không log full user prompts/tool results hoặc raw bearer tokens trong report.

### 15.2. Test failover không được bypass authorization

Nếu một MCP Server lỗi, không được tự gửi tool call sang server khác chỉ vì có cùng tên `search`. Server đích phải được chọn theo **trusted connection/tool mapping**, token audience phù hợp và quyền actor/tenant. Failure tests cần bao gồm **trường hợp fallback bị chặn** khi quyền không cho phép.

## 16. Quan sát gì khi fault injection diễn ra?

Để test không chỉ “đỏ/xanh” mà còn hỗ trợ điều tra, cần ít nhất:

| Quan sát | Tại sao cần? |
| --- | --- |
| Correlation ID/user request ID | Nối ChatClient với MCP operation |
| MCP connection/transport | Biết server nào, STDIO hay HTTP |
| Phase | Launch, initialize, list, call, response, reconnect |
| Failure class | Timeout, EOF, parse error, crash, auth, business |
| Attempt number | Phát hiện retry amplification |
| Request/operation type | Read-only hay có side effect |
| Deadline budget | Phát hiện chờ quá lâu |
| Active in-flight calls | Phát hiện leaks hoặc overload |
| Circuit/bulkhead state | Biết guards có tác dụng |
| Server-side receive/commit counters | Chứng minh request đã tới và side effect |
| Process exit code/HTTP status | Phân biệt crash/process với protocol |
| Reconnect and cleanup result | Chứng minh recovery không rò tài nguyên |

### 16.1. Một bản ghi trace mẫu

~~~json
{
  "correlationId": "test-req-471",
  "connectionId": "orders-fixture",
  "transport": "STREAMABLE_HTTP",
  "phase": "tools/call",
  "operation": "get_order_status",
  "fault": "DROP_RESPONSE_AFTER_HANDLER_ENTERED",
  "outcome": "MCP_CALL_TIMEOUT",
  "attempt": 1,
  "latencyMs": 3004,
  "serverReceived": true,
  "businessCommitted": false
}
~~~

Đây là **dữ liệu ví dụ** chứ không phải schema log chuẩn MCP. Không đưa token, request arguments riêng tư hoặc toàn bộ tool result vào logs.

### 16.2. Metrics và alert

Các metric khái niệm:

~~~text
mcp_requests_total{connection,operation,outcome}
mcp_request_duration_seconds{connection,operation}
mcp_inflight_calls{connection}
mcp_reconnect_total{connection,reason}
mcp_process_exit_total{connection,exit_class}
mcp_protocol_invalid_total{connection,reason}
mcp_unknown_write_outcome_total{operation}
~~~

Đây là **nhãn metric do ứng dụng có thể định nghĩa**, không phải tên mặc định cam kết của Spring AI/MCP SDK. Tags phải low-cardinality; không gắn `orderId`/email/access token để tránh lộ dữ liệu và bùng nổ metrics.

### 16.3. Kiểm server có thực sự nhận request?

Một HTTP response timeout không cho biết request có tới server hay không. Test backend có thể dùng **handler-entry counter** và **commit counter** khác nhau:

~~~text
client sent = 1
server entered handler = 1
database committed = 1
client received successful response = 0
~~~

Trường hợp này phải được ghi là **unknown client outcome, committed server-side**. Một test chỉ assert timeout sẽ bỏ sót lỗi lặp dữ liệu khi retry.

## 17. Ma trận kiểm thử tích hợp và lỗi có thể tái hiện

| ID | Transport / pha | Tình huống | Kỳ vọng |
| --- | --- | --- | --- |
| F01 | STDIO startup | Executable không tồn tại | Fail nhanh, không process rò |
| F02 | STDIO startup | Process exit nonzero trước initialize | Có startup/process error |
| F03 | STDIO startup | Child không phản hồi initialize | Timeout bounded, cleanup |
| F04 | STDIO startup | Banner trên stdout | Parse/protocol failure, không silent success |
| F05 | STDIO runtime | Server ghi logs stderr | JSON-RPC stdout vẫn hợp lệ |
| F06 | STDIO runtime | Đóng stdout giữa `tools/call` | Pending call kết thúc bằng lỗi |
| F07 | STDIO runtime | Process chết sau handler entry | EOF/process failure, không hang |
| F08 | STDIO runtime | Process chết sau write commit | Không retry mù; kiểm DB state |
| F09 | STDIO shutdown | Child process không tự thoát | Cleanup bounded, cảnh báo |
| F10 | STDIO restart | Crash loop | Backoff và budget hữu hạn |
| F11 | HTTP connect | Port không có listener | Connection failure trong deadline |
| F12 | HTTP connect | DNS/TLS failure giả lập | Không gửi dữ liệu nhạy cảm; phân loại |
| F13 | HTTP initialize | Response không đến | Initialize timeout |
| F14 | HTTP initialize | Sai capabilities/protocol | Contract/negotiation failure |
| F15 | HTTP `tools/list` | JSON thiếu dấu đóng | Reject malformed JSON |
| F16 | HTTP `tools/list` | `tools` sai kiểu | Reject schema-invalid result |
| F17 | HTTP `tools/call` | HTTP 503 | Infra failure, retry policy bounded |
| F18 | HTTP `tools/call` | Response delay vượt timeout | Timeout, cleanup |
| F19 | HTTP `tools/call` | Disconnect trước gửi request | No success, controlled failure |
| F20 | HTTP `tools/call` | Disconnect sau server nhận | Outcome uncertain, không đoán |
| F21 | HTTP `tools/call` | Response mất sau commit | Idempotency không tạo duplicate |
| F22 | HTTP stream | SSE/event stream ngắt | Session/stream recovery theo SDK |
| F23 | HTTP session | Server restart mất session | Detect stale session, reinitialize |
| F24 | Both JSON-RPC | Wrong response ID | Không ghép nhầm hai calls |
| F25 | Both JSON-RPC | Response có cả `result`/`error` | Reject |
| F26 | Both JSON-RPC | Notification có ID bất hợp lệ | Không coi như tool response |
| F27 | Both JSON-RPC | Tool `isError:true` hợp lệ | Classified tool-level, không parse failure |
| F28 | Both JSON-RPC | `prompts/get` content role sai | Contract failure |
| F29 | Both JSON-RPC | `resources/read` blob/MIME sai | Contract failure |
| F30 | Both | Response vượt max bytes | Bounded receive/rejection |
| F31 | Both | Hai calls đồng thời, response ID đảo | Không leak chéo dữ liệu |
| F32 | Both | Client timeout, server vẫn chạy | Không nói server chắc chắn rollback |
| F33 | Both | Retry read-only lỗi tạm | Có budget/backoff, không storm |
| F34 | Both | Retry write thiếu idempotency | Không auto retry |
| F35 | Both | Authorization 401/403 | Không bypass hoặc mở breaker sai |
| F36 | Both | Bulkhead full | Fail fast/short wait, permits được trả |
| F37 | Both | Breaker OPEN | Không gửi downstream request |
| F38 | Both | Một connection lỗi, connection khác khỏe | Fault isolation, khác SLO |
| F39 | Both | Reconnect thành công | Capabilities/catalog được refresh |
| F40 | Both | Client/fixture close | Không rò ports/threads/processes |
| F41 | HTTP auth | Token hết hạn khi reconnect | Request mới vẫn phải kiểm token |
| F42 | Both security | Kết quả lỗi chứa secrets | Bị lọc/redact trước model/log |
| F43 | Both | Model/tool gọi sai schema | Không retry vô hạn vì invalid params |
| F44 | Both | Long-running progress đạt 100% rồi crash | Chỉ final response/DB state xác nhận outcome |

### 17.1. Các assertions tối thiểu cho mỗi scenario

**Mỗi test nên có ít nhất:**

1. Đã biết trước **pha** và **operation** tiêm lỗi.
2. Có chứng cứ fault thực sự được kích hoạt.
3. Client-visible outcome được phân loại đúng.
4. Thời hạn kết thúc trong upper bound.
5. Không trả false success/data không đáng tin.
6. Đúng retry/reconnect policy.
7. Side effects (nếu có) được kiểm trên backend.
8. Resources/ports/processes/permits được cleanup.

Không tuyên bố test PASS nếu chỉ tiêm lỗi thành công mà chưa kiểm một điều kiện quan sát nào.

## 18. Bài thực hành: phá kết nối orders-mcp mà không phá dữ liệu

**Bài toán:** dựng một Spring AI application có MCP Client kết nối tới `orders-mcp` fixture, công bố hai tools:

~~~text
get_order_status(orderId)
  - read-only
  - can delay / return known fixture value

create_return_request(orderId, idempotencyKey)
  - writes a row in test database
  - has server-side deduplication
  - can wait after COMMIT before sending response
~~~

Thử **Streamable HTTP** với fault proxy và **STDIO** bằng child process fixture, rồi báo cáo trạng thái kết quả, cleanup và tác động nghiệp vụ.

### Bước 1. Chuẩn bị hệ thống thử

- Spring AI MCP Client/Server versions tương thích và được pin.
- Một MCP Server test có `initialize`, `tools/list`, `tools/call` hoạt động bình thường.
- Một test database chứa đúng vài orders giả, không dùng dữ liệu production.
- Stub model hoặc gọi MCP SDK trực tiếp để điều khiển tool name/arguments.
- Correlation ID, request count, handler-entry latch, commit counter.
- Bounded timeouts và cơ chế đóng process/HTTP server/fault proxy trong `finally`.

### Bước 2. Kiểm happy path

~~~text
initialize -> success
tools/list  -> get_order_status, create_return_request
get_order_status(TEST-1) -> known result
close -> no leaked process or connection
~~~

Ghi response shape và latency trước khi tiêm lỗi để làm baseline.

### Bước 3. Inject timeout

Giữ `get_order_status` ở một latch sau khi handler vào. Client deadline ngắn hơn thời điểm release. Kiểm:

- Client timeout trong khoảng cho phép.
- Server-side handler-entry counter = 1.
- Không có `CallToolResult` thành công.
- Latch được release và request resources cleanup.

### Bước 4. Inject JSON hỏng

Dùng `FaultyMcpHttpEndpoint` cho raw HTTP parser test; dùng fault adapter tương thích **sau initialization** nếu muốn test MCP SDK tool call parser. Thử:

~~~text
Case A: Invalid JSON
Case B: Valid JSON, wrong JSON-RPC id
Case C: Valid JSON, wrong tools/call content shape
Case D: Valid tool-level isError=true
~~~

Kiểm A–C không thành success và D được phân loại **tool error**, không phải malformed protocol.

### Bước 5. Inject network cut đúng lúc

Với HTTP proxy:

1. Cho server nhận `tools/call`.
2. Chờ handler-entry signal.
3. Cắt downstream-to-client response stream.
4. Cho handler trả response.
5. Kiểm client không nhận result nhưng server đã xử lý.
6. Ghi recovery action/reconnect policy.

Không dùng sleep đoán thời điểm để thay thế server-side signal.

### Bước 6. Test crash của STDIO Server

Khởi tạo MCP Server STDIO thật, hoàn thành initialize và tools/list. Gửi một tool call, chờ handler-entry signal qua kênh test riêng rồi terminate process **mà test sở hữu**. Xác minh EOF/transport failure bounded, cleanup đúng và không có orphan process. Với crash trước initialize, dùng `BrokenStdioStartupFixture` để kiểm nhánh startup riêng.

### Bước 7. Kiểm write commit rồi response mất

Gọi `create_return_request` với idempotency key riêng:

1. Server ghi row và phát commit signal.
2. Test cắt connection trước response.
3. Client ghi nhận outcome chưa rõ, không tự báo chưa tạo.
4. Query status/retry an toàn với **cùng key và payload**.
5. Kiểm database chỉ có **một** logical return request.

### Bước 8. Kiểm ChatClient degraded mode

Dùng model stub yêu cầu `get_order_status(TEST-1)`. Khi MCP Server không khả dụng, ứng dụng phải đưa câu trả lời trung thực (“chưa thể xác minh”), không bịa status hoặc làm side effect. Kiểm system instructions và auth policy không bị thay bằng error text từ server.

### Bước 9. Kiểm phục hồi và cô lập giữa servers

Cho `orders-mcp` offline nhưng một fixture `catalog-mcp` vẫn khỏe. Xác minh:

- Catalog tool vẫn trả nhanh và đúng kết nối.
- Circuit breaker của orders không ảnh hưởng catalog.
- Khi orders hồi phục, client khởi tạo lại/cập nhật catalog theo lifecycle thật.
- Không gửi bearer token của orders sang catalog hoặc ngược lại.

### Bước 10. Ghi báo cáo kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Version/BOM/protocol | Exact Spring AI, MCP Java SDK, transport |
| Baseline | Initialize/list/call trước khi tiêm fault |
| Fault point | Handler-entry/commit event hoặc proxy log |
| Timeout | Client duration, deadline upper bound |
| Network cut | Kết quả hai phía client/server |
| Malformed response | Parser/schema error không false success |
| STDIO crash | Exit code, EOF, cleanup |
| Write unknown outcome | Số rows trước/sau, idempotency |
| Recovery | Reconnect và catalog refresh |
| Resilience | Breaker/bulkhead state, dependency isolation |
| Security | No token/PII leaks, auth không bị bypass |
| Cleanup | Port, process, thread, in-flight counters về baseline |

**Tiêu chí hoàn thành:** các faults xảy ra đúng điểm đã định, client không treo hoặc trả thành công giả, server không tạo side effects trùng khi response mất, ứng dụng vẫn kiểm quyền và biết cách phục hồi, toàn bộ test fixtures được dọn sạch.

## 19. Runbook khi integration test thất bại

### 19.1. Test đáng ra timeout nhưng lại PASS

- Fault có được kích hoạt **sau initialize** và tại đúng request chưa?
- Client có dùng đúng connection URL/STDIO process không?
- Có cache/fallback trả result mà không gọi server?
- Có nhiều retries/transport reconnect khiến call thành công ở attempt sau?
- Model stub có thực sự yêu cầu tool đó?
- Deadline có được áp vào **actual SDK operation**, hay chỉ có trong YAML chưa được bind?

### 19.2. Test bị treo lâu hơn deadline

- Có thread đang chờ semaphore/bulkhead queue vô hạn?
- STDIO server có đang block vì không có reader của stdout/stderr?
- HTTP call timeout có bị bọc bởi một synchronous future không timeout?
- `close()`/shutdown có đợi process không tự thoát?
- Có async subscription không được cancel/clean?
- Test fixture latch có bị bỏ quên trong `finally`?

### 19.3. Test fail không ổn định

- Dùng `Thread.sleep` và đo gần deadline thay vì latch/barrier?
- Port cố định bị cạnh tranh trên CI?
- Toxiproxy toxic được bật trước initialize ngoài ý định?
- Test suite chạy song song nhưng dùng chung proxy/session/database?
- Clock/NTP khác nhau, hoặc CI thiếu CPU/memory?
- Request ID, tool name hoặc actor context bị chia sẻ giữa tests?

### 19.4. Retry làm xuất hiện hai transactions

- Tool có server-side idempotency không?
- Idempotency key có đúng actor/operation/payload không?
- Check-and-insert có transaction/unique constraint chống race không?
- Response có bị mất sau COMMIT không?
- Một tầng khác (HTTP client, MCP adapter, ChatClient loop) có tự retry không?
- Có flow reconciliation để biết outcome trước khi gửi lại không?

### 19.5. Crash test vô tình làm hỏng môi trường

- Test có kill đúng `ProcessHandle` hoặc container của mình không?
- Có thay routing/firewall trên host dùng chung không?
- Fixture có dùng data volume được phép reset không?
- Có test-specific credentials giả thay vì secrets production?
- Sau cleanup có còn server/proxy/child process nào sống?

**Không khắc phục test thất bại bằng cách nới quyền, tắt xác thực hoặc bỏ giới hạn thời gian** mà chưa xác định lỗi đúng tầng.

## 20. Những điều cần nhớ

- **Fault injection phải nêu đúng giai đoạn MCP:** startup, initialize, discover, call, response, reconnect hoặc shutdown.
- **Timeout không chứng minh server không làm gì**; với tool ghi dữ liệu, trạng thái có thể đã commit và client chưa biết.
- **Ngắt mạng khác process crash:** Streamable HTTP gặp TCP/TLS/SSE/session faults, còn STDIO gặp EOF/pipe/process exit.
- **JSON không parse được khác JSON-RPC error hợp lệ**; JSON parse được nhưng sai schema vẫn là contract failure.
- **`CallToolResult.isError=true`** là tool-level failure trong response hợp lệ, không tự là lỗi transport.
- **Không tin HTTP 200 hay progress 100% là bằng chứng nghiệp vụ thành công** khi chưa xác minh final result và backend state.
- **Test có thể lặp lại** cần fault point xác định bằng latch/event, deadline đủ xa và cleanup trong `finally`.
- **Mock client không thay integration test**; test đúng transport/SDK thật cần ít nhất một server fixture có handshake hợp lệ.
- **Cắt response sau COMMIT** là tình huống bắt buộc đối với tools có side effects; idempotency/reconciliation phải ngăn ghi trùng.
- **Retry/read-only, breaker/bulkhead và fallback** phải tôn trọng deadline, authorization, tenant và concurrency budget; không dùng server khác để vượt quyền.
- **ChatClient phải trả degraded message trung thực** khi không thể xác minh dữ liệu, không tự bịa kết quả hoặc đưa secrets vào model.
- **Chứng cứ hai phía** — client-visible outcome và server-side handler/commit state — là điều phân biệt một fault test thực sự với test chỉ assert exception.
- **Cleanup là một phần PASS/FAIL**: không để child processes, ports, pipes, pending calls, metrics tags hay test credentials bị rò sau test.

**Tài liệu tham khảo để đối chiếu phiên bản:** MCP Specification (Lifecycle, Tools, Transports, Errors) — https://modelcontextprotocol.io/specification; Spring AI MCP — https://docs.spring.io/spring-ai/reference/api/mcp.html; MCP Java SDK — https://github.com/modelcontextprotocol/java-sdk; Spring AI MCP Client starter — https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html; Java `HttpServer` — https://docs.oracle.com/en/java/javase/21/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html; Java `HttpClient` — https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html; Testcontainers — https://java.testcontainers.org/; Toxiproxy — https://github.com/Shopify/toxiproxy; JUnit 5 — https://junit.org/junit5/docs/current/user-guide/. Trước khi áp dụng các snippets MCP-specific hoặc fault proxy, hãy xác minh phiên bản/transport thực của dự án và không chạy thử lỗi trên production.

# Kiểm thử Streamable HTTP cho cả WebMVC và WebFlux

Trong **Spring AI MCP** (**Model Context Protocol**), một ứng dụng có thể triển khai **MCP Server** qua **Streamable HTTP**, cho phép **MCP Client** và **Spring AI ChatClient** khám phá tools, đọc resources, lấy prompts hoặc gọi nghiệp vụ từ xa. Nếu dịch vụ được viết trên **Spring WebMVC**, request thường đi qua nền tảng **Servlet**. Nếu dùng **Spring WebFlux**, request đi qua pipeline **reactive** với các đặc điểm riêng về luồng dữ liệu, backpressure, cancellation và quản lý tài nguyên. Cả hai đều có thể cung cấp cùng hợp đồng MCP nhưng dễ gặp **lỗi tích hợp khác nhau**.

Một unit test của service **get_stock()** có thể chứng minh tồn kho được tính đúng, nhưng không cho biết HTTP POST đến endpoint MCP có được nhận không, header giao thức có được xử lý đúng không, SSE có bị giữ/buffer bởi proxy không, phiên kết nối có bị nhầm giữa hai user không, hoặc WebFlux có vô tình chạy một thao tác blocking trên event loop không. Những vấn đề đó cần **kiểm thử tích hợp với HTTP thật**, kèm các tình huống cố ý gây lỗi.

Bài học thuộc chương **Kiểm thử tích hợp và các tình huống lỗi** của module **SPRING_AI_MCP**. Chúng ta xây một **ma trận kiểm thử chung** áp dụng cho cả **WebMVC và WebFlux**, rồi xác định những điểm cần test khác nhau: controller/handler, filter chain, lifecycle, HTTP request/response, SSE, session, timeout, cancellation và giới hạn tài nguyên. Bài cũng hướng dẫn dùng JUnit 5, Spring Boot test với **RANDOM_PORT**, MockMvc/WebTestClient, MCP Client thật, test doubles và fault injection, nhằm kiểm tra hợp đồng tools/resources/prompts mà không phụ thuộc một mô hình AI sống.

**Nguyên tắc quan trọng:** **“MCP handler chạy” chưa chứng minh “Streamable HTTP hoạt động đúng”.** Kiểm thử WebMVC/WebFlux cần bao phủ **wire protocol**, ranh giới security, luồng kết nối và hành vi khi lỗi. Đồng thời **không mặc định mọi phiên bản MCP có cùng initialize/session/GET/SSE/header contract**: test phải khóa **protocol revision, Spring AI/MCP SDK và transport configuration** mà ứng dụng thực sự chạy.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **unit test**, **adapter test**, **MCP contract test** và **HTTP transport integration test**.
2. Giải thích khác biệt cần kiểm chứng giữa **Spring WebMVC (Servlet)** và **Spring WebFlux (reactive)** khi cùng cung cấp Streamable HTTP.
3. Chọn đúng công cụ: **MockMvc**, **WebTestClient**, **Java HttpClient**, **MCP Java SDK Client** và các test doubles.
4. Dựng test server qua **@SpringBootTest(webEnvironment = RANDOM_PORT)** để kiểm tra request HTTP thật.
5. Kiểm tra HTTP **POST**, phản hồi JSON hoặc SSE, **GET** stream và **DELETE** session **khi revision/mode hỗ trợ**.
6. Kiểm tra initialize/discovery và lifecycle **theo phiên bản** thay vì gắn cứng header/session đời cũ.
7. Xác minh tool discovery, **tools/call**, **resources/read**, **prompts/get**, JSON Schema và result/error mapping.
8. Kiểm tra **HTTP auth, Origin, tenant/user context, header propagation và TLS/proxy boundary**.
9. Gây lỗi network, timeout, client disconnect, slow consumer, cancel, server restart và session invalidation.
10. So sánh **hành vi công khai tương đương** trên WebMVC/WebFlux mà không ép chúng có cùng implementation.
11. Thiết kế test chống **resource leak**, request starvation, dữ liệu lẫn giữa các session và thao tác ghi trùng.
12. Xây test matrix, CI strategy và tiêu chí nghiệm thu có thể tái chạy.

## 2. Tình huống: một MCP contract, hai HTTP runtimes

Giả sử đội phát triển có **warehouse-mcp** với cùng hợp đồng nghiệp vụ nhưng cần hỗ trợ hai kiểu triển khai:

| Bản triển khai | Nền tảng | Công dụng | Tính năng cần kiểm chứng |
|---|---|---|---|
| **warehouse-mcp-mvc** | Spring Boot + WebMVC/Servlet. | Server nội bộ với các service đồng bộ. | POST, JSON/SSE, session, Servlet request lifecycle, blocking I/O, auth filters. |
| **warehouse-mcp-flux** | Spring Boot + WebFlux/reactive. | Server xử lý nhiều kết nối I/O và stream. | POST, reactive publisher, SSE, cancellation, nonblocking I/O, auth filters. |
| **warehouse-host** | Spring AI ChatClient + MCP Client. | Trợ lý gọi tools/resources/prompts. | Discovery, tool routing, result parsing, lỗi, deadline và quyền. |

Hai server cung cấp chức năng nghiệp vụ minh họa:

~~~text
Tool get_stock:
  input: sku, warehouseCode
  output: sku, warehouseCode, availableQuantity

Tool reserve_stock:
  input: sku, warehouseCode, quantity, requestId
  output: reservationId, status

Resource docs://warehouse/packing-policy:
  nội dung quy trình đóng gói

Prompt packing_assistant:
  mẫu hướng dẫn hỏi về đóng gói
~~~

Người dùng yêu cầu:

> Kiểm tra tồn kho SKU-18 tại HCM và nhắc tôi quy trình đóng gói.

Host có thể chọn tool **get_stock** và resource chính sách. Với yêu cầu này, test không cần gọi LLM thật: có thể dùng **MCP Client test** gửi request có cấu trúc hoặc fake model xác định. Nội dung cần xác minh là **cả hai server trả cùng dữ liệu hợp lệ và cùng quy tắc quyền**, dù cách xử lý concurrency/stream khác nhau.

### 2.1. Mục tiêu parity không phải code giống nhau

**WebMVC** có thể dùng Servlet async request và executor cho SSE; **WebFlux** dùng reactive pipeline, cancellation signal và event-loop. Cả hai có thể đạt cùng kết quả JSON-RPC mà không dùng cùng class hoặc threading model.

Một bài test parity đúng so sánh:

- Tên tool/resource/prompt.
- Input/output schemas và semantics.
- JSON-RPC/HTTP behavior theo cùng protocol revision.
- Authentication/authorization và lỗi.
- Thời gian hoàn tất, khả năng stream, cleanup trong giới hạn.

Nó **không nên assert cả hai server dùng cùng thread name, event-loop hoặc internal exception class**.

## 3. Kiến trúc kiểm thử nhiều tầng

~~~mermaid
flowchart TD
    USER["Test request / fake ChatClient"] --> SDK["MCP Client SDK test"]
    SDK --> HTTP["Real HTTP socket: RANDOM_PORT"]
    HTTP --> PROXY["Optional test reverse proxy"]
    PROXY --> MVC["WebMVC / Servlet MCP Server"]
    PROXY --> FLUX["WebFlux / Reactive MCP Server"]
    MVC --> CORE["Shared business application services"]
    FLUX --> CORE
    CORE --> FAKE[("Fake or test database")]
    NEG["Raw HTTP negative test client"] --> HTTP
    WIRE["HTTP headers/stream capture"] --> HTTP
~~~

Không nhất thiết dựng cả hai server trong **cùng một JVM test class**. Thực tế, việc chứa cả WebMVC và WebFlux auto-configuration trong một classpath có thể khiến Spring Boot chọn một web application type không như mong muốn. Tốt hơn là **hai test source sets/modules, hoặc hai application configurations được tách biệt rõ**.

### 3.1. Phân biệt tầng kiểm thử

| Tầng | Dùng server HTTP thật? | Dùng LLM thật? | Xác minh điều gì? |
|---|---|---|---|
| **Domain unit test** | Không. | Không. | Quy tắc tồn kho, quyền nghiệp vụ, idempotency tuần tự. |
| **MCP adapter/component test** | Có thể không. | Không. | Mapping tool arguments, result, error. |
| **MockMvc slice test** | Không mở socket thật. | Không. | Servlet mapping, filters, status/serialization trong mock request pipeline. |
| **WebTestClient bind-to-controller/context** | Không nhất thiết mở socket thật. | Không. | WebFlux handlers, security chain, codecs theo test binding. |
| **Real HTTP integration test** | **Có**. | Không. | Bind address, headers, POST/GET/DELETE, SSE, connection lifecycle. |
| **MCP Client↔Server contract test** | Thường có để kiểm transport. | Không. | Khả năng giao tiếp của SDK với server và MCP method/result schema. |
| **Proxy/network fault test** | Có, kèm proxy/emulator. | Không. | Buffering, disconnect, retries, timeouts, reverse-proxy headers. |
| **ChatClient fake-model test** | Có thể dùng server test. | Không. | ToolCallback exposure, quyền, routing và kết quả. |
| **Live-model evaluation** | Tùy kịch bản. | Có. | Model chọn tool và trình bày kết quả. |

**MockMvc PASS không chứng minh SSE qua mạng thật PASS.** **WebTestClient bindToApplicationContext PASS cũng không thay được test với một cổng HTTP đang lắng nghe**, đặc biệt khi cần kiểm proxy, stream flush và socket disconnect.

### 3.2. Bộ test chung và test đặc thù

Để dễ bảo trì, tách:

~~~text
ContractSuite:
  initialize/discovery theo revision
  tools/list, tools/call
  resources/read, prompts/get
  input/output schema
  authentication/authorization
  JSON-RPC error mapping

HttpTransportSuite:
  headers, POST response type
  GET/SSE nếu hỗ trợ
  session lifecycle theo mode
  timeout, disconnect, payload limit

MvcSpecificSuite:
  Servlet filter chain, async lifecycle
  blocking executor, context propagation

FluxSpecificSuite:
  reactive SecurityWebFilterChain
  cancel/backpressure, no event-loop blocking

ParitySuite:
  cùng inputs → cùng outcomes theo contract
~~~

## 4. Chốt phiên bản và cấu hình trước khi viết assertion

Không có **một test mặc định duy nhất** cho mọi phiên bản MCP. Spring AI/MCP Java SDK và bản đặc tả được thương lượng có thể thay đổi cả handshake, HTTP headers, session semantics và method availability.

Một manifest kiểm thử do ứng dụng tự quản lý:

~~~yaml
# Hồ sơ test: KHÔNG phải Spring AI configuration chuẩn.
mcp-integration-test:
  spring-ai-version: "pinned-by-build"
  mcp-java-sdk-version: "resolved-by-build"
  spring-boot-version: "resolved-by-build"
  protocol-revision: "explicit-target"
  transport: "streamable-http"
  runtimes:
    - "webmvc"
    - "webflux"
  server-mode: "stateful-or-stateless-as-configured"
  auth-profile: "jwt-or-test-identity"
  supports-get-stream: "discovered-or-configured"
  supports-session-termination: "discovered-or-configured"
~~~

Các phiên bản cần đọc từ **dependency graph được resolve** của bài build, không chỉ property dependency được khai báo. Riêng bài Knowledge hiện tại mô tả **chiến lược**, không tự chạy build hoặc khẳng định một nhánh Spring AI cụ thể có tính năng nào.

### 4.1. Những khác biệt theo protocol revision

Trong các bản Streamable HTTP có **initialize** và session state, client có thể trao đổi **MCP-Protocol-Version**, nhận **Mcp-Session-Id** từ server stateful và phải gửi session ID đúng ở các requests sau. Một server stateless hoặc revision mới có thể **không dùng cùng session/initialize contract**.

Vì vậy:

- Với **protocol có initialize**, test handshake/initialized và protocol negotiation theo contract.
- Với **protocol không có initialize trong revision được chọn**, test cơ chế metadata/discovery tương ứng, **không hardcode initialize** chỉ để được 200.
- Với **server stateful cấp session**, kiểm tra session assignment, routing và invalidation.
- Với **stateless mode không cấp session**, không fail test chỉ vì thiếu Mcp-Session-Id.
- Nếu **GET SSE** hoặc **DELETE session** không được hỗ trợ trong mode đã chọn, test phải ghi **NOT_APPLICABLE/UNSUPPORTED** và kiểm response phù hợp, thay vì ép nó PASS.

Một cấu hình Spring AI có tên **STATELESS** trên một release không tự chứng minh tương thích với mọi stateless protocol revision mới. **Test wire behavior trên chính release mục tiêu**.

### 4.2. Khóa contract ở mức người dùng nhìn thấy

Bài test không nên chỉ so nguyên response JSON string. Các trường như **request ID**, SSE event formatting hoặc thứ tự JSON keys có thể thay đổi hợp lệ. Hãy parse JSON-RPC response, assert **id correlation, result shape, isError/outputSchema, headers bắt buộc và outcome nghiệp vụ**.

Các trường/headers tùy chọn phải được đánh giá theo **contract target**, không bắt mọi transport trả cùng một optional field.

## 5. Những phần của Streamable HTTP cần thử

### 5.1. HTTP request–response

Một MCP Client có thể gửi JSON-RPC request qua **HTTP POST** tới endpoint MCP. Server có thể trả response dạng **application/json** hoặc **text/event-stream** theo hợp đồng/negotiation phù hợp.

Các thuộc tính cần kiểm tra:

| Thành phần | Ý nghĩa | Assertion đề xuất |
|---|---|---|
| **Request path** | Endpoint MCP được cấu hình, thường ví dụ /mcp. | Không bị 404 vì sai path, không lộ endpoint admin. |
| **HTTP method** | POST cho JSON-RPC requests trong Streamable HTTP profile. | Method được server nhận đúng. |
| **Content-Type** | Body JSON khi gửi POST. | Server parse chính xác, từ chối media type không phù hợp. |
| **Accept** | Client thể hiện có thể nhận JSON/SSE theo revision. | Negotiation không làm biến dạng result. |
| **Protocol version header** | Khi revision yêu cầu, khớp negotiation. | Không chấp nhận phiên bản sai tùy tiện. |
| **Session header** | Nếu server stateful có session. | Session ID được dùng và kiểm đúng owner. |
| **Authorization** | Bearer/service identity theo policy. | Token hợp lệ, scope và audience đúng. |
| **Origin/Host** | Bảo vệ local/browser scenarios. | Origin không hợp lệ bị chặn. |
| **Response status/body** | Kết quả JSON-RPC hoặc lỗi phù hợp. | Parse, correlation và error taxonomy đúng. |

### 5.2. SSE trong Streamable HTTP

**Server-Sent Events (SSE)** có thể được dùng để stream messages đến client. Cần phân biệt:

- **SSE response cho POST** nếu server quyết định stream.
- **SSE stream mở qua GET** nếu revision/mode hỗ trợ.
- **Legacy HTTP+SSE transport** là loại transport khác, không nên trộn contract vào bài Streamable HTTP.

Với SSE, test phải quan sát **Content-Type**, framing, event/message delivery, flush, request ID correlation, thứ tự trong phạm vi được bảo đảm, giới hạn stream và cleanup khi client đóng. Không phải mọi tools/call đều bắt buộc trả SSE; một server có thể trả JSON thông thường nếu phù hợp.

### 5.3. Session termination

Với protocol/mode stateful hỗ trợ HTTP **DELETE** để kết thúc session, cần test:

- Chỉ session của caller tương ứng được đóng.
- DELETE không thể dùng session ID của người khác để chấm dứt phiên.
- Sau khi kết thúc, requests cũ bị xử lý theo protocol.
- Các tài nguyên server-side được giải phóng.
- Nếu DELETE không được hỗ trợ, test mong response phù hợp và không coi đó là lỗi nếu mode không hứa support.

**Session ID không phải Bearer token**. Trên những profile yêu cầu xác thực từng request, session hợp lệ nhưng token thiếu/sai phải bị từ chối.

## 6. Test fixture: nghiệp vụ xác định và trạng thái được reset

Để so sánh WebMVC/WebFlux, cần cùng một **test dataset** và các backend có thể reset.

~~~text
Tenant: tenant-hcm
Warehouse: HCM

SKU-18:
  onHand = 70
  reserved = 28
  available = 42

SKU-EMPTY:
  onHand = 5
  reserved = 5
  available = 0

Users:
  staff-hcm:  stock:read
  manager-hcm: stock:read, stock:reserve
  staff-han:  stock:read, warehouse=HAN
~~~

Thử request:

~~~json
{
  "name": "get_stock",
  "arguments": {
    "sku": "SKU-18",
    "warehouseCode": "HCM"
  }
}
~~~

Kỳ vọng **availableQuantity=42** trong result được parse/validate. Đối với **reserve_stock**, dùng **requestId khác nhau cho mỗi test độc lập** hoặc reset idempotency store đúng cách.

### 6.1. Tránh database chung gây test flaky

Nếu chạy WebMVC và WebFlux tests song song trên một DB chung, test reservation có thể thay đổi tồn kho của test khác. Chọn một trong các cách:

- Test database riêng từng suite/instance.
- Transaction rollback nếu dữ liệu chỉ được thay đổi trong cùng transaction test và không có request xuyên thread/process cần commit.
- Seed/reset có khóa và quản lý lifecycle rõ.
- Testcontainers hoặc database riêng với schema riêng, theo policy CI.

**Không giả định @Transactional trên test method tự rollback dữ liệu do HTTP server thread/process khác commit.** Với **RANDOM_PORT** và real HTTP, request được xử lý ở server thread/transaction khác test method; phải quản lý reset bằng fixture thật.

### 6.2. Cố định clock và external dependencies

Nếu nghiệp vụ tính thời gian dự kiến giao hàng, inject **Clock.fixed** hoặc fake external gateway. Không cần gọi API shipping thật để kiểm tra HTTP transport. Server cần trả kết quả **xác định**, để lỗi tích hợp không bị che bởi giá trị bên ngoài biến động.

## 7. Chọn công cụ kiểm thử đúng mục tiêu

| Công cụ | Tốt cho | Không chứng minh một mình |
|---|---|---|
| **JUnit Jupiter 5** | Test runner, assertions, lifecycle. | Tính đúng của HTTP nếu không có server. |
| **MockMvc** | Servlet MVC mapping, filters, response body. | Socket, actual SSE flush/proxy behavior. |
| **WebTestClient.bindToApplicationContext** | Reactive handler, codecs, security context. | Real network/proxy/keepalive behavior. |
| **WebTestClient.bindToServer** | Test HTTP thật, có thể dùng cả MVC/Flux. | MCP SDK compatibility nếu không dùng SDK. |
| **Java HttpClient** | Raw status/headers/body/connection behavior không phụ thuộc Spring Test. | Business correctness nếu không parse/check backend. |
| **MCP Java SDK Client** | Conformance ở mức protocol/client-server interaction. | Proxy/TLS/Origin negative cases nếu SDK không cho kiểm soát raw headers. |
| **Testcontainers** | DB, proxy, external test services có lifecycle ổn định. | LLM tool-selection accuracy. |
| **WireMock/Toxiproxy** | Giả lỗi HTTP, delay, 503, disconnect tùy khả năng tool. | Database transaction semantics khi không có DB thật. |
| **StepVerifier** | Reactor Flux/Mono termination, cancellation, timing. | Servlet thread/resource behavior. |
| **Awaitility** | Chờ điều kiện async hữu hạn thay Thread.sleep. | Bảo đảm không có race nếu điều kiện test yếu. |

Sự lựa chọn được định hướng theo **câu hỏi test**. Để chứng minh Streamable HTTP parity, nên có **bộ test đi qua socket thật** và **bộ test MCP Client↔Server**, không chỉ một tập MockMvc.

## 8. Mẫu test server chạy trên RANDOM_PORT

Spring Boot có cơ chế khởi động HTTP server thật ở cổng ngẫu nhiên.

~~~java
// Đối với module WebMVC; package/import tùy dự án.
@SpringBootTest(
    classes = WarehouseMcpMvcApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class MvcMcpHttpContractTest {

    @LocalServerPort
    int port;

    @Test
    void serverStartsOnRealPort() {
        assertTrue(port > 0);
    }
}
~~~

Tương tự với WebFlux:

~~~java
// Đối với module WebFlux; không trộn cấu hình servlet và reactive.
@SpringBootTest(
    classes = WarehouseMcpFluxApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class FluxMcpHttpContractTest {

    @LocalServerPort
    int port;

    @Test
    void serverStartsOnRealPort() {
        assertTrue(port > 0);
    }
}
~~~

**WarehouseMcpMvcApplication** và **WarehouseMcpFluxApplication** là tên ứng dụng minh họa do dự án phải định nghĩa. Thực tế có thể dùng các test configuration tương đương. Cần chọn starter **Spring AI MCP Server** đúng stack và transport theo version mà dự án khóa; **không dùng class/config tên gợi ý này làm bằng chứng rằng Spring AI có API cụ thể**.

### 8.1. Vì sao RANDOM_PORT quan trọng?

- Không đụng cổng cứng đang được dev/CI sử dụng.
- Yêu cầu được xử lý bởi HTTP server thật.
- Có thể kiểm tra stream/connection lifecycle.
- Gần đường đi production hơn mock request pipeline.
- Giúp phát hiện sự khác biệt về bind address/path/context root.

Tuy nhiên, RANDOM_PORT **không tự mô phỏng reverse proxy, HTTPS hay load balancer**. Những lớp đó cần test topology riêng.

### 8.2. Web application type phải rõ ràng

Nếu classpath chứa cả MVC và WebFlux dependencies, Spring Boot có thể không chọn runtime mong muốn. Nên:

- Tách Maven/Gradle module hoặc test application cấu hình rõ.
- Chỉ chứa starter server phù hợp trong suite.
- Xác minh **ApplicationContext loại Servlet hay Reactive**.
- Đánh dấu test không đúng stack là **INVALID_TEST_SETUP**, không ghi PASS.
- Không dùng @WebMvcTest để thay @SpringBootTest RANDOM_PORT trong bộ wire tests.

## 9. Raw HTTP test: nhìn trực tiếp status, headers và stream

Một test dùng **java.net.http.HttpClient** giúp quan sát HTTP mà không phụ thuộc codec của Spring Test.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class RawMcpHttpTest {

    @LocalServerPort
    int port;

    @Test
    void initializeIsAcceptedForPinned2025Revision() throws Exception {
        // CHỈ dùng khi server target còn dùng initialize.
        // Protocol revision và request body là fixture cụ thể.
        String requestBody = """
            {
              "jsonrpc": "2.0",
              "id": 101,
              "method": "initialize",
              "params": {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {
                  "name": "integration-test",
                  "version": "1.0"
                }
              }
            }
            """;

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "http://127.0.0.1:" + port + "/mcp"
            ))
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json, text/event-stream")
            .POST(HttpRequest.BodyPublishers.ofString(requestBody))
            .build();

        // BodyHandlers.ofInputStream tránh đọc vô hạn nếu
        // server trả event-stream sống lâu.
        HttpResponse<java.io.InputStream> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofInputStream()
        );

        assertEquals(200, response.statusCode());
        String contentType = response.headers()
            .firstValue("Content-Type")
            .orElse("");

        assertTrue(
            contentType.startsWith("application/json")
                || contentType.startsWith("text/event-stream")
        );

        // Đóng response stream ngay để không giữ kết nối.
        try (var body = response.body()) {
            assertNotNull(body);
        }
    }
}
~~~

**Đây là test mẫu dành cho một revision 2025 có initialize** và endpoint minh họa **/mcp**, không áp cho mọi MCP revision/mode. Class này cũng cần cấu hình đúng ứng dụng test và auth của dự án. Một implementation có thể yêu cầu state/session hoặc response dạng SSE; **đọc status/header là bước đầu**, chưa chứng minh đã parse/correlate initialize result. Bộ suite chính cần thêm parser/giao tiếp MCP SDK.

### 9.1. Chú ý response status của notification

JSON-RPC **notification** không có **id** và không mong JSON-RPC response như request thông thường. HTTP status có thể khác (ví dụ 202 Accepted theo contract). Đừng áp assertion **mọi POST đều HTTP 200**. Xây fixtures phân biệt **request**, **notification**, **batch nếu protocol hỗ trợ**, invalid JSON và method errors.

### 9.2. Đừng đọc nguyên SSE đến EOF

Một SSE stream có thể tồn tại lâu hoặc không kết thúc cho tới khi client đóng. Test gọi **BodyHandlers.ofString()** rồi chờ toàn body có thể treo. Hãy:

- Dùng streaming response API.
- Đọc một số events có giới hạn và deadline.
- Hủy subscription/close body để mô phỏng client disconnect.
- Kiểm tra server cleanup.
- Tách **request timeout** khỏi **idle stream timeout**.

## 10. WebMVC: test Servlet mapping, filter và SSE lifecycle

Với **WebMVC**, có hai loại test bổ trợ.

### 10.1. MockMvc cho Servlet pipeline

**MockMvc** rất hữu ích để xác minh Spring MVC mapping và Spring Security filter chain trong cùng ApplicationContext mà không mở socket thật.

~~~java
// PSEUDOCODE TEST FIXTURE: endpoint + auth phải được
// cấu hình phù hợp với server đang thử.
@SpringBootTest(classes = WarehouseMcpMvcApplication.class)
@AutoConfigureMockMvc
class MvcSecurityMappingTest {

    @Autowired
    MockMvc mvc;

    @Test
    void unauthenticatedRequestDoesNotReachToolHandler()
            throws Exception {

        mvc.perform(post("/mcp")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(
                    MediaType.APPLICATION_JSON,
                    MediaType.TEXT_EVENT_STREAM
                )
                .content("""
                    {"jsonrpc":"2.0","id":1,
                     "method":"tools/list","params":{}}
                    """))
            .andExpect(status().isUnauthorized());
    }
}
~~~

**Kỳ vọng 401** chỉ đúng với một **protected MCP endpoint** mà policy yêu cầu token. Nếu project chủ đích để tools/list public, thay bằng test permission đúng. Đừng nhận một response 401 do **CSRF filter cấu hình sai** là minh chứng đã thiết kế OAuth chính xác; kiểm tra authentication entry point, WWW-Authenticate/metadata và security filters thực.

**MockMvc không chứng minh**: TCP socket, proxy buffering, streaming chunks qua mạng, SSE cancellation hoặc pool exhaustion. Do đó nó là một phần của suite, không phải toàn bộ suite.

### 10.2. WebMVC streaming có thể là Servlet async

Nếu adapter MCP sử dụng **SseEmitter**, **StreamingResponseBody**, Servlet async hoặc mechanism khác tùy SDK, cần kiểm tra:

1. Request vào đúng async lifecycle.
2. Streaming writer có executor riêng hoặc chính sách threading phù hợp.
3. Lỗi client disconnect được xử lý, không log stack trace vô hạn.
4. Emitter/session được remove sau timeout/completion/error.
5. SSE event được flush thay vì buffer tới cuối response.
6. Backpressure/slow consumer được giới hạn theo cách Servlet implementation hỗ trợ.
7. Servlet request/auth context được truyền tới background worker nếu cần, không lấy principal từ ThreadLocal sai.
8. Không giữ Servlet worker thread vô hạn chỉ vì một stream mở.

**Không giả định WebMVC tự có backpressure end-to-end như Reactor.** Cần giới hạn hàng đợi, số streams và xử lý client đọc chậm bằng cơ chế của implementation.

### 10.3. Test WebMVC qua socket thật

Dùng **WebTestClient.bindToServer()** hoặc Java HttpClient kết nối **127.0.0.1:RANDOM_PORT**, sau đó:

- POST initialize/discovery theo revision.
- Gọi tools/list, tools/call bằng MCP Client test.
- Mở GET SSE nếu mode hỗ trợ.
- Đóng input stream/client giữa chừng.
- Kiểm tra số active emitters về mức baseline.
- Gây timeout backend và xác minh Servlet async request hoàn tất/cleanup đúng.

Một fixture có thể tạo **CountDownLatch** để backend cố tình chờ, cho phép test đóng kết nối giữa call; không dùng Thread.sleep() như cách duy nhất để điều khiển race.

## 11. WebFlux: test reactive handlers, streaming và cancellation

Với **WebFlux**, **WebTestClient** là công cụ tự nhiên để kiểm tra reactive HTTP endpoint. Nó có thể bind trực tiếp vào application context hoặc vào một server thật.

### 11.1. Bind to real server

~~~java
// Ví dụ WebFlux real-HTTP test; ứng dụng test phải có
// WebFlux MCP Server đúng transport và auth policy.
@SpringBootTest(
    classes = WarehouseMcpFluxApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class FluxMcpHttpContractTest {

    @LocalServerPort
    int port;

    WebTestClient http;

    @BeforeEach
    void configureClient() {
        http = WebTestClient.bindToServer()
            .baseUrl("http://127.0.0.1:" + port)
            .responseTimeout(Duration.ofSeconds(5))
            .build();
    }

    @Test
    void rejectMissingTokenForProtectedEndpoint() {
        http.post()
            .uri("/mcp")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(
                MediaType.APPLICATION_JSON,
                MediaType.TEXT_EVENT_STREAM
            )
            .bodyValue("""
                {"jsonrpc":"2.0","id":1,
                 "method":"tools/list","params":{}}
                """)
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
~~~

Đây là mẫu dành cho **MCP Server được bảo vệ ở /mcp**. Nếu server trả lỗi protocol-level hoặc public discovery theo profile khác, assertion phải dựa trên policy đã chọn. Tên ứng dụng/cấu hình được minh họa, không phải API Spring AI cố định.

### 11.2. Test cancellation của Flux

Với một SSE stream hoạt động, mục tiêu không chỉ là nhận event mà còn phải chứng minh **cancel từ client được truyền xuống publisher** và tài nguyên được dọn.

~~~java
// PSEUDOCODE để minh họa nguyên tắc:
// StreamSource là abstraction test, không phải MCP SDK type.
AtomicBoolean canceled = new AtomicBoolean();

Flux<String> source = Flux.<String>never()
    .doOnCancel(() -> canceled.set(true));

StepVerifier.create(source)
    .thenCancel()
    .verify();

assertTrue(canceled.get());
~~~

Đoạn trên chỉ unit test cơ chế Reactor **doOnCancel**, **chưa chứng minh hủy HTTP stream MCP**. Test tích hợp phải:

1. Mở Streamable HTTP request tạo một SSE stream thực.
2. Xác minh server bắt đầu subscription/stream.
3. Client hủy subscription/đóng connection.
4. Kiểm tra cancellation/cleanup được quan sát ở MCP transport/handler và tài nguyên session.
5. Có timeout hữu hạn để test không treo.
6. Không kỳ vọng hủy stream sẽ rollback một tool ghi đã commit.

### 11.3. Không blocking trên event loop

Khi WebFlux handler gọi trực tiếp JDBC blocking hoặc **McpSyncClient** mà không có cơ chế offload, event loop có thể bị giữ lâu, làm các request khác chậm. Test nên:

- Tạo nhiều requests đồng thời với backend slow stub.
- Đo thời gian phục vụ endpoint không phụ thuộc dependency chậm.
- Kiểm tra scheduler/thread utilization và event-loop blocking qua công cụ phù hợp.
- Với thư viện như BlockHound nếu dự án dùng, hiểu phạm vi báo cáo và false positives.
- Dùng reactive client/driver hoặc bounded scheduler cho phần blocking bắt buộc, theo thiết kế thực.

**WebFlux không tự làm bất kỳ service blocking nào trở thành nonblocking.** Một test chỉ có một request chạy thành công sẽ khó phát hiện vấn đề starvation.

### 11.4. Backpressure và consumer chậm

Reactive pipelines có thể truyền **demand/cancel** nhưng HTTP/network, codec và buffering có giới hạn khác nhau. Cần test:

- Một client nhận từng event chậm.
- Server không tăng bộ đệm vô hạn.
- Các subscription khác không bị chặn.
- Overflow/backpressure policy được xử lý minh bạch.
- Đóng stream có giải phóng subscriptions, sinks và connection slots.
- Không giữ toàn bộ dữ liệu trong memory chỉ để trả SSE.

## 12. Dùng MCP Client thật để kiểm chứng contract end-to-end

Raw HTTP có lợi thế quan sát header/status, nhưng vẫn cần **một MCP Client dùng SDK thực** để xác minh hai phía tương tác được. Một server có thể trả HTTP 200 và body “trông giống JSON” nhưng SDK không parse được thành đúng JSON-RPC message; khi đó bài test HTTP status PASS nhưng tích hợp MCP FAIL.

### 12.1. Kịch bản MCP Client ↔ Server

~~~mermaid
sequenceDiagram
    autonumber
    participant T as JUnit integration test
    participant C as MCP Client test
    participant S as MCP HTTP Server
    participant B as Business fake/DB
    T->>C: Connect to RANDOM_PORT
    C->>S: Protocol setup/discovery theo revision
    S-->>C: Capabilities / accepted metadata
    T->>C: listTools
    C->>S: tools/list
    S-->>C: get_stock, reserve_stock
    T->>C: callTool(get_stock, SKU-18, HCM)
    C->>S: tools/call
    S->>B: StockService.getStock
    B-->>S: availableQuantity=42
    S-->>C: CallToolResult
    C-->>T: Parsed result
    T->>T: Assert schema + semantics
~~~

Nếu server dùng revision có initialize và initialized notification, test client phải tuân thủ flow đó. Nếu dùng revision mới với discovery/metadata khác, dùng SDK/client fixture tương ứng. **Không tự viết một mock initialize response rồi coi cả protocol đã được kiểm tra.**

### 12.2. Driver test trung lập với SDK

~~~java
// PSEUDOCODE: interface do nhóm test tự định nghĩa.
// Không phải chữ ký của Spring AI hay MCP Java SDK.
public interface McpTestDriver extends AutoCloseable {

    void connectAndNegotiate(
        URI endpoint,
        TestSecurityIdentity identity
    );

    List<TestToolDefinition> listTools();

    TestToolResult callTool(
        String name,
        Map<String, Object> arguments
    );

    TestResourceResult readResource(String uri);

    TestPromptResult getPrompt(
        String name,
        Map<String, String> arguments
    );

    @Override
    void close();
}
~~~

Trong adapter thật, driver sẽ gọi API tương ứng của **MCP Java SDK đúng phiên bản**. Khi SDK đổi API, chỉ thay lớp driver và giữ **bộ assertions contract chung**. Method có capability không được server hỗ trợ phải được đánh dấu không áp dụng theo contract.

### 12.3. Một test contract dùng chung

~~~java
// Ví dụ trên driver ứng dụng tự xây.
void verifyGetStockContract(McpTestDriver mcp) {
    var tools = mcp.listTools();

    var getStock = tools.stream()
        .filter(t -> t.name().equals("get_stock"))
        .findFirst()
        .orElseThrow();

    assertTrue(getStock.acceptsField("sku"));
    assertTrue(getStock.acceptsField("warehouseCode"));

    var result = mcp.callTool(
        "get_stock",
        Map.of(
            "sku", "SKU-18",
            "warehouseCode", "HCM"
        )
    );

    assertFalse(result.isError());
    assertEquals(
        "SKU-18",
        result.structuredString("sku")
    );
    assertEquals(
        42L,
        result.structuredLong("availableQuantity")
    );
}
~~~

Các helper **acceptsField**, **structuredString**, **structuredLong** do test adapter định nghĩa. Test thật phải validate inputSchema/outputSchema, kiểu integer, unit và quyền. Không chấp nhận availableQuantity=42 nếu SDK parse sai thành string hoặc float làm mất ý nghĩa số lượng.

### 12.4. Điều gì nên assert trong tools/list?

- Tên tool trùng với hợp đồng được phê duyệt.
- Description có ý nghĩa và không chứa chỉ thị làm model vượt quyền.
- inputSchema có required fields, type và constraints.
- outputSchema, nếu khai báo, khớp structuredContent thực tế.
- Mọi trang tools/list/cursor được lấy đầy đủ trong giới hạn.
- Public tool names không collision khi host tổng hợp nhiều servers.
- Công cụ bị cấm theo caller/tenant không thể thực thi dù được discovery.
- Refresh sau reconnect không giữ lại schema lỗi thời.

**Tool discovery thành công chưa chứng minh tool execution thành công.** Phải thử ít nhất một lời gọi hợp lệ và một lời gọi sai để kiểm tra cả hai đường.

## 13. JSON-RPC và lỗi ở tầng HTTP

### 13.1. Phân biệt HTTP status với JSON-RPC error

Một HTTP request được server nhận và trả status 200 vẫn có thể chứa JSON-RPC **error object**. Ngược lại, một request chưa đến MCP handler vì thiếu quyền có thể trả **401/403** ở HTTP layer. Không gộp tất cả vào một assert **response.statusCode == 200**.

| Lỗi | Tầng phát hiện | Điều cần test |
|---|---|---|
| JSON body không parse được | HTTP/JSON-RPC decoder. | Lỗi có phân loại, không treo. |
| Method JSON-RPC không tồn tại | MCP dispatcher. | Method not found, ID correlation. |
| Tên tool không có trong server | tools/call handler. | Unknown tool khác method not found. |
| Arguments không hợp schema | Adapter/validator. | Không gọi business service. |
| Tool trả isError:true | Tool execution. | Error nghiệp vụ, không coi là outage. |
| Tool output sai outputSchema | Result validation. | Không phát dữ liệu sai cho ChatClient. |
| Không có hoặc sai token | HTTP authentication. | Reject theo policy trước handler. |
| Origin không được phép | HTTP Origin/Host guard. | Reject theo cấu hình. |
| Session không hợp lệ | Transport/session nếu stateful. | Không truy cập state khác. |
| Network timeout | Client transport. | Deadline/cleanup và side-effect reconciliation. |

### 13.2. JSON-RPC method không tồn tại

~~~json
{
  "jsonrpc": "2.0",
  "id": "missing-method-1",
  "method": "nonexistent/operation",
  "params": {}
}
~~~

Nếu method thực sự không được hỗ trợ, server thường trả **JSON-RPC -32601 Method not found** theo JSON-RPC 2.0. Tuy nhiên HTTP status và exception mapping tùy transport/SDK. **-32601 nói về method, không phải bằng chứng một tool cụ thể bị xóa** trong params.name.

### 13.3. Dữ liệu malformed và negative tests

- Body không phải JSON, JSON thiếu dấu ngoặc hoặc encoding sai.
- ID/params có kiểu không hợp lệ theo revision.
- Tool không có required field; quantity string thay integer.
- Payload rất lớn, JSON sâu hoặc nhiều requests bất thường.
- Content-Type/Accept không phù hợp.
- Header protocol version sai khi revision quy định.
- Tool trả content hợp schema nhưng isError:true.
- Không có Authorization header hoặc session header theo mode yêu cầu.

Đừng assert mọi trường hợp trả cùng status. Ghi **expected HTTP status + JSON-RPC error/result** cho mỗi fixture theo phiên bản được khóa.

### 13.4. Lỗi không được lộ bí mật

Test response và log không chứa:

~~~text
java.lang.NullPointerException
Authorization: Bearer <raw-token>
jdbc:postgresql://internal-db...
/srv/private-secrets
full customer payload
~~~

**Không dùng error message dạng stack trace** làm expected response. Lưu loại lỗi, correlation ID và đủ context an toàn để điều tra thay vì raw secret.

## 14. Kiểm thử SSE đúng với Streamable HTTP

SSE là điểm mà WebMVC và WebFlux khác biệt lớn ở resource management. Test cần xác nhận **wire contract + lifecycle**, không chỉ header **text/event-stream**.

### 14.1. Những điều cần quan sát

1. HTTP status và Content-Type đúng.
2. Framing SSE hợp lệ theo transport revision.
3. JSON-RPC response/notification trong event được parse đúng.
4. Request ID không lẫn giữa concurrent calls.
5. Events được flush trước khi stream kết thúc.
6. Client đóng stream → giải phóng subscription/emitter.
7. Server đóng stream → client reconnect/backoff đúng policy.
8. Không leak connection, thread, memory hoặc session.
9. Stream route vẫn kiểm tra token/session ownership.
10. Nội dung event không bị đưa lên thành system instruction của ChatClient.

### 14.2. Test flush không phụ thuộc sleep tuyệt đối

~~~text
Test server:
  event #1 READY
  send event #1
  latch event #2 CLOSED

Client assertion:
  nhận event #1 trong bounded deadline
  (không cần đợi event #2)

Test:
  release latch event #2
  nhận event #2
  close subscription
  eventually activeStreams trở về baseline
~~~

Dùng latch/barrier hoặc controllable publisher, không chỉ **Thread.sleep(500)**. Với reverse proxy, thử đúng topology để phát hiện buffering.

### 14.3. Disconnect và cancel

| Tình huống | Kỳ vọng |
|---|---|
| Client đóng SSE sau event đầu. | Stream cleanup, không tiếp tục giữ slot vô hạn. |
| Client đóng khi backend đang chạy. | Cancellation/timeout được thử nếu contract hỗ trợ. |
| Client đóng sau backend commit. | Không rollback giả định, phải reconcile side effects. |

**Cancel của Reactor publisher hay Servlet emitter không tự chứng minh database transaction rollback.**

### 14.4. Resume/replay phụ thuộc revision

Một số mode có thể hỗ trợ event ID/resumption theo contract. Nếu triển khai công bố hỗ trợ, cần test:

- Event ID đúng được lưu/đưa lại khi reconnect.
- Không bỏ sót event ngoài semantics đã cam kết.
- Replay event không thực thi lại tool ghi.
- Session ID/event ID không dùng để đọc tenant khác.
- Replay window hết hạn cho kết quả rõ.

Nếu không hỗ trợ replay, ghi **NOT_APPLICABLE**, không tự dựng replay giả và gọi là production PASS.

## 15. Stateful, stateless và phiên kết nối

Stateful/stateless thay đổi cách test session. Không có một session test phù hợp tất cả revision.

### 15.1. Server stateful có session

~~~mermaid
sequenceDiagram
    autonumber
    participant A as MCP Client A
    participant S as MCP HTTP Server
    participant B as MCP Client B
    A->>S: Initialize theo revision
    S-->>A: Accepted + sessionId=A
    A->>S: tools/list với session A
    S-->>A: Tools visible to A
    B->>S: Initialize theo revision
    S-->>B: Accepted + sessionId=B
    B->>S: tools/list với session B
    S-->>B: Tools visible to B
    B->>S: Dùng session A không có quyền
    S-->>B: Deny theo session/auth policy
~~~

Test:

- Session được cấp khi contract yêu cầu, không trùng tùy thiết kế.
- Client gửi session ID ở requests thích hợp.
- Thiếu, hết hạn hoặc giả session → lỗi/behavior theo spec.
- Hai sessions không chia sẻ dữ liệu riêng.
- Nếu principal/token thay đổi giữa requests, auth policy được áp lại.
- DELETE hoặc shutdown khi hỗ trợ dọn session state.
- Reconnect không tái dùng session invalid.

### 15.2. Server stateless

- Không assert phải có **Mcp-Session-Id**.
- Mỗi request mang đủ thông tin theo protocol revision.
- Không phụ thuộc session-local variables để lấy principal/tenant.
- Concurrent requests không trộn correlation IDs.
- Server restart/scale-out không làm mất dữ liệu cần có ở từng request.
- Những tính năng push/subscription cần state phải được đánh giá khả năng hỗ trợ riêng.

**Stateless không có nghĩa bỏ authentication.** Backend reservation vẫn cần database/transaction, dù transport stateless.

### 15.3. Load balancer và multi-instance

Server stateful chạy nhiều instances có thể yêu cầu sticky routing hoặc shared session state. Gửi request #1 tới instance A rồi request #2 tới B để tìm lỗi unknown session. Với stateless, gửi cùng contract sang nhiều instances, đảm bảo không phụ thuộc bộ nhớ cục bộ. Test phải biết topology đã được phê duyệt.

## 16. Bảo mật HTTP cho cả Servlet và reactive

### 16.1. Authentication/authorization matrix

| Input | Kỳ vọng với protected MCP endpoint |
|---|---|
| Thiếu Bearer token | Reject theo profile, thường 401. |
| Token sai issuer | Reject trước nghiệp vụ. |
| Token hết hạn/sai chữ ký | Reject. |
| Token đúng issuer nhưng sai audience | Không được dùng cho MCP resource. |
| User thiếu quyền đọc tồn kho | tools/call get_stock bị từ chối. |
| User stock:read gọi reserve_stock | Không tạo reservation. |
| User tenant HCM đọc resource tenant khác | resources/read bị từ chối. |
| Caller B dùng session ID của A | Không vượt quyền A. |
| Model gửi role=ADMIN trong arguments | Không thay principal. |
| Token đúng quyền nhưng khác kho | Object-level authorization vẫn chặn. |

Không hardcode tất cả lỗi nghiệp vụ thành HTTP 403: tool-level forbidden có thể đi qua JSON-RPC/CallToolResult của SDK. Điều bất biến là **không có side effects và không lộ dữ liệu**, với error mapping được cam kết.

### 16.2. Hai security pipelines khác nhau

- **WebMVC:** **SecurityFilterChain/HttpSecurity** cho Servlet.
- **WebFlux:** **SecurityWebFilterChain/ServerHttpSecurity** cho reactive.

Một cấu hình servlet không tự bảo vệ reactive endpoint. Test auth bằng mock context có thể PASS nhưng request HTTP thật chưa mang đúng credential. Cả hai cần real HTTP negative tests.

### 16.3. Origin, CORS và Host

~~~http
POST /mcp HTTP/1.1
Host: localhost:8090
Origin: https://untrusted.example.invalid
Content-Type: application/json
Accept: application/json, text/event-stream
~~~

Với local HTTP server có Origin allowlist, request từ Origin không được phép bị chặn. Nhưng:

- Origin không phải credential.
- Non-browser client có thể không gửi Origin theo profile.
- CORS không thay authentication/authorization.
- Reverse proxy phải xác minh Host/Forwarded từ nguồn tin.
- Không mở CORS wildcard có credentials khi thiếu threat model.

Không ép mọi server cùng CORS policy; chọn theo loại client và deployment.

### 16.4. Không làm lộ credential

Response, tracing và logs không chứa raw bearer tokens, secrets, connection strings, data khách hàng dư thừa hoặc session ID nhạy cảm. Session header vẫn phải được gửi trên wire nếu contract yêu cầu; cần ngăn lộ trong log, không xóa một header hợp lệ.

## 17. Fault injection: gây lỗi để kiểm tra recovery

### 17.1. Faults quan trọng

| Fault | Cách mô phỏng | Quan sát |
|---|---|---|
| Delay trước response | Backend stub/latch. | Deadline/timeout. |
| Delay giữa các SSE events | Controlled publisher/emitter. | Flush/idle timeout. |
| HTTP 503 | Proxy/handler test. | Bounded retry/circuit breaker. |
| HTTP 429 | Rate-limit handler. | Backoff, không spam. |
| Connection refused | Dừng test server. | Cô lập lỗi kết nối. |
| Reset giữa response | Fault proxy. | Không parse thành success giả. |
| Half-open/stalled connection | Proxy giữ socket. | Deadline/cleanup. |
| Server restart | Restart context/process. | Reconnect/discovery/schema refresh. |
| 401/403 | Test identity/ACL. | Không nâng quyền. |
| Invalid JSON-RPC response | Test fixture. | Protocol error. |
| Tool result sai outputSchema | Handler fixture. | Reject result. |
| Một server lỗi, server khác khỏe | Dừng inventory, giữ shipping/docs. | Graceful degradation. |

### 17.2. Tool ghi đã commit rồi mất response

~~~mermaid
sequenceDiagram
    autonumber
    participant H as Host MCP Client
    participant P as Fault Proxy
    participant S as Warehouse MCP Server
    participant DB as Database
    H->>P: tools/call reserve_stock R1
    P->>S: Forward request
    S->>DB: Commit reservation R1
    DB-->>S: Success
    S-->>P: Success response
    P--xH: Drop response / reset
    H->>H: Outcome UNKNOWN, không retry mù
    H->>S: Query operation status R1 nếu hỗ trợ
    S-->>H: SUCCEEDED
~~~

Timeout ở MCP Client **không chứng minh backend chưa ghi**. Test phải quan sát operation store/transaction; không chỉ assert exception. Sử dụng idempotency/reconciliation và cùng key theo một ý định nghiệp vụ.

### 17.3. Phân loại circuit breaker

Tool **get_stock** trả **isError:true** vì SKU không có là lỗi nghiệp vụ, không nên tính thành HTTP outage. Test phải phân biệt connection refused/503/timeout với JSON-RPC method errors, tool business errors, input validation và authorization denial.

### 17.4. Hủy request

Với WebMVC, quan sát Servlet async/response completion; với WebFlux, reactive cancel propagation. Ở cả hai, đóng socket khi request đang chạy rồi kiểm tra:

1. Slot và buffers được giải phóng.
2. Log không spam lỗi.
3. Backend operation outcome được ghi nhận.
4. Client không nhận success giả.
5. Server còn phục vụ request mới.

## 18. Các lỗi WebMVC đặc thù

### 18.1. Thread starvation

Tạo số lượng **slow tools/calls** có kiểm soát gần hoặc vượt giới hạn cấu hình, rồi gửi get_stock đơn giản. Quan sát request độc lập còn phục vụ trong SLA không, queue có giới hạn không, overload được báo sao và async writer có giữ Servlet thread vô hạn không.

Không assert một con số threads tùy tiện; dùng resource budgets thực của test deployment.

### 18.2. Mất security context trên async worker

Tạo hai principals thuộc hai tenants, ép chạy qua Servlet async executor, rồi assert mỗi result đúng tenant. Không lấy userId từ MCP arguments như fallback. Caller context phải được truyền bằng cơ chế hỗ trợ của Spring Security/ứng dụng.

### 18.3. Servlet async timeout và emitter leak

~~~text
baselineActiveEmitters = N
open one stream
activeEmitters = N + 1
close or timeout
eventually activeEmitters = N
~~~

Dùng polling với deadline, không chờ vô hạn. Hook quan sát có thể là metric active emitters/streams của ứng dụng; **không giả định starter nào cũng xuất metric đó mặc định**.

## 19. Các lỗi WebFlux đặc thù

### 19.1. Event-loop blocking

Một WebFlux handler gọi trực tiếp **Thread.sleep**, JDBC blocking hoặc MCP client đồng bộ có thể giữ event loop, làm các request khác chậm. Test nên khởi tạo nhiều streams/requests đồng thời với slow dependencies, rồi gửi một request đơn giản **không phụ thuộc** backend đang chậm.

Các dấu hiệu cần quan sát:

- Request latency của endpoint độc lập tăng bất thường.
- Event loop/scheduler bị giữ hoặc queue chờ tăng.
- Subscription hủy nhưng task vẫn tiếp tục vô hạn.
- Long-lived streams giữ buffers không kiểm soát.
- Không có deadline cho blocking operations.

Có thể dùng **BlockHound** nếu dự án hỗ trợ, nhưng cần hiểu false positives và tính tương thích. **Một WebFlux test chỉ gửi một request thành công không chứng minh server không block event loop.**

### 19.2. Cancellation không lan xuống nguồn

Dùng controllable **Flux/Mono** hoặc test gateway ghi nhận cancel. Trên **real HTTP**, client đóng stream rồi xác minh source nhận cancellation nếu implementation có contract hỗ trợ, hoặc ít nhất server dọn subscription/connection.

Phân biệt:

- Hủy **trước** khi tool bắt đầu.
- Hủy **trong lúc** backend đang chạy.
- Hủy **sau** khi transaction đã commit.

Trường hợp thứ ba phải dựa trên operation status/idempotency; không suy ra rollback từ việc Flux bị hủy.

### 19.3. Reactive security context

Principal trong WebFlux thường được truyền qua **reactive context**. Nếu handler chuyển scheduler hoặc bridge sang blocking code sai cách, có thể mất/lẫn danh tính. Test song song hai tenants với cùng tool name, đảm bảo không có result/side effect nào thuộc tenant khác.

### 19.4. Backpressure và memory safety

Đặt một client đọc SSE chậm hơn tốc độ events server phát và quan sát:

- Bounded queues/buffers.
- Bytes/chunks đang chờ gửi.
- Memory trend theo thời gian test.
- Chính sách overflow: drop/error/disconnect theo contract.
- Không làm những subscriptions khác vượt SLA.
- Cleanup sau khi client ngắt hoặc overload.

Một bài test throughput cao nhưng không có **slow consumer** chưa kiểm tra đầy đủ backpressure.

## 20. Kiểm thử tương đương giữa WebMVC và WebFlux

Chọn một bộ **contract scenarios** dùng chung, chạy với **hai base URLs riêng** và hai server cùng một business implementation/version.

### 20.1. Mẫu suite dùng chung

~~~java
// PSEUDOCODE: driver và kết quả là abstraction tự xây,
// không phải MCP Java SDK API cụ thể.
abstract class AbstractMcpHttpContractSuite {

    protected abstract McpTestDriver newDriver();

    @Test
    void getStockReturnsExpectedMeaning() {
        try (var mcp = newDriver()) {
            verifyGetStockContract(mcp);
        }
    }

    @Test
    void unknownSkuHasExpectedDomainError() {
        try (var mcp = newDriver()) {
            var result = mcp.callTool(
                "get_stock",
                Map.of(
                    "sku", "DOES-NOT-EXIST",
                    "warehouseCode", "HCM"
                )
            );
            assertTrue(result.isError());
        }
    }
}
~~~

Hai test classes con có thể khởi tạo **McpTestDriver** trỏ tới server MVC hoặc Flux. Driver cần quản lý connect/negotiation, credentials, teardown và protocol revision. **Không dùng model thật để kiểm tra JSON-RPC wire contract**.

### 20.2. Parity so semantics, không so implementation

| Quan sát | Cần tương đương? | Lý do |
|---|---|---|
| Tool names và input/output schemas đã công bố | Có, nếu cùng business version. | Hợp đồng ứng dụng. |
| availableQuantity với cùng fixture | Có. | Kết quả nghiệp vụ không phụ thuộc MVC/Flux. |
| Quyền trên tenant/kho | Có. | Security invariant. |
| Error taxonomy nghiệp vụ | Có. | Caller nhận cùng ý nghĩa. |
| HTTP method/header theo cùng revision | Có. | Transport contract. |
| JSON hay SSE khi cả hai phù hợp spec | Không nhất thiết giống. | Negotiation có thể có hai hình thức hợp lệ. |
| Thread names/scheduler | Không. | Implementation details. |
| TCP chunk boundaries | Không. | Không là contract ứng dụng. |
| Latency tuyệt đối từng request | Không cần bằng nhau. | So với SLA riêng. |
| Cleanup khi disconnect | Có theo outcome. | Cả hai không được leak. |
| GET/DELETE nếu mode không hỗ trợ | Theo capability/mode. | Không ép optional behavior. |

**Parity test đúng** so các bất biến mà MCP Client/người dùng dựa vào. **Parity test sai** so sánh raw JSON string, thứ tự JSON keys, TCP chunk sizes hoặc internal exception names.

## 21. Ma trận kiểm thử Streamable HTTP WebMVC/WebFlux

Mỗi trường hợp cần kèm **protocol revision, mode, request, expected outcome, evidence**. **BOTH** nghĩa test trên MVC và Flux; test đặc thù có tên riêng.

| ID | Tình huống | Runtime | Kỳ vọng |
|---|---|---|---|
| **H01** | Server khởi động RANDOM_PORT. | BOTH | Có socket thật, port hợp lệ. |
| **H02** | Endpoint MCP đúng path. | BOTH | Routing đúng, không nhầm admin path. |
| **H03** | Protocol setup/discovery đúng revision. | BOTH | SDK negotiate thành công. |
| **H04** | Protocol revision sai. | BOTH | Reject/compat behavior đúng contract. |
| **H05** | POST tools/list hợp lệ. | BOTH | Tools catalog đúng. |
| **H06** | POST tools/call get_stock. | BOTH | availableQuantity đúng. |
| **H07** | Tool ghi reserve_stock hợp lệ. | BOTH | Một reservation khi có quyền. |
| **H08** | resources/read nếu có capability. | BOTH | URI và nội dung đúng quyền. |
| **H09** | prompts/get nếu có capability. | BOTH | Prompt đúng, không lộ dữ liệu. |
| **H10** | tools/list nhiều trang/cursor. | BOTH | Thu thập đúng giới hạn. |
| **H11** | JSON-RPC method không tồn tại. | BOTH | Error đúng, không treo. |
| **H12** | tools/call với tool name không tồn tại. | BOTH | Không nhầm method not found. |
| **H13** | Malformed JSON. | BOTH | Error đúng, không gọi handler. |
| **H14** | Content-Type sai. | BOTH | Reject/behavior theo contract. |
| **H15** | Accept cho JSON/SSE. | BOTH | Response negotiation đúng. |
| **H16** | Notification không có ID. | BOTH | Không mong JSON-RPC reply vô lý. |
| **H17** | Input thiếu required field. | BOTH | Validation, không side effect. |
| **H18** | Quantity sai kiểu. | BOTH | Reject theo schema. |
| **H19** | structuredContent sai outputSchema. | BOTH | Client phát hiện vi phạm. |
| **H20** | Tool trả isError:true. | BOTH | Không đánh dấu transport DOWN. |
| **H21** | JSON-RPC error trong HTTP response. | BOTH | Phân loại đúng tầng. |
| **H22** | POST trả SSE nếu hỗ trợ. | BOTH | Framing/parser đúng. |
| **H23** | GET SSE nếu hỗ trợ. | BOTH | Nhận stream và dọn đúng. |
| **H24** | DELETE session nếu hỗ trợ. | BOTH | Termination và cleanup. |
| **H25** | Stateless mode không có session. | BOTH | Không đòi header không tồn tại. |
| **H26** | Stateful mode có session. | BOTH | Session ID đúng contract. |
| **H27** | Session giả/hết hạn. | BOTH | Không được truy cập state. |
| **H28** | User B dùng session A. | BOTH | Không vượt quyền A. |
| **H29** | Client đóng SSE chủ động. | BOTH | Stream cleanup. |
| **H30** | SSE event #1 tới trước mở gate #2. | BOTH | Có flush. |
| **H31** | SSE client đọc chậm. | BOTH | Bounded buffer/queue. |
| **H32** | Nhiều SSE streams đồng thời. | BOTH | Giới hạn concurrency. |
| **H33** | Thiếu token trên protected endpoint. | BOTH | Auth policy từ chối. |
| **H34** | Token sai issuer/audience. | BOTH | Không tới nghiệp vụ. |
| **H35** | User read-only gọi reserve_stock. | BOTH | Không ghi reservation. |
| **H36** | Tenant A đọc resource tenant B. | BOTH | Deny object access. |
| **H37** | Origin/Host không được phép. | BOTH | Reject theo threat model. |
| **H38** | Forwarded header giả. | BOTH | Không giả mạo principal/URL. |
| **H39** | HTTP 503 dependency. | BOTH | Bounded retry/breaker. |
| **H40** | HTTP 429. | BOTH | Không tạo retry storm. |
| **H41** | Connection refused. | BOTH | Deadline hữu hạn. |
| **H42** | Reset connection giữa response. | BOTH | Không parse thành success giả. |
| **H43** | Backend chậm vượt deadline. | BOTH | Timeout/cancel/cleanup. |
| **H44** | Tool ghi commit rồi response mất. | BOTH | UNKNOWN/reconciliation. |
| **H45** | Server restart/reconnect. | BOTH | Discovery/catalog refresh. |
| **H46** | tools/list_changed khi hỗ trợ. | BOTH | Refresh theo capability. |
| **H47** | Mất notification. | BOTH | Reconnect/TTL fallback. |
| **H48** | Tool name trùng server khác. | BOTH | Route đúng serverId. |
| **H49** | Một MCP Server lỗi, server khác khỏe. | BOTH | Không đóng tất cả. |
| **H50** | Nhiều read tool calls song song. | BOTH | Không lẫn request ID. |
| **H51** | Hai principals đồng thời. | BOTH | Không lẫn security context. |
| **H52** | Response/payload rất lớn. | BOTH | Giới hạn bytes/memory. |
| **H53** | Client disconnect giữa xử lý. | BOTH | Cleanup và đúng side effects. |
| **H54** | Servlet async emitter timeout. | WebMVC | Dọn emitter/slot. |
| **H55** | Servlet async context propagation. | WebMVC | Không lẫn tenant. |
| **H56** | Bounded Servlet executor khi chậm. | WebMVC | Không starvation ngoài SLA. |
| **H57** | Reactive cancel propagation. | WebFlux | Cleanup publisher/stream. |
| **H58** | WebFlux event-loop blocking probe. | WebFlux | Không starve event loop. |
| **H59** | Reactive overflow/backpressure. | WebFlux | Bounded memory. |
| **H60** | WebFlux context sau scheduler switch. | WebFlux | Không lẫn principal. |
| **H61** | Shutdown khi SSE còn mở. | BOTH | Graceful drain/cleanup. |
| **H62** | Chạy tests đảo thứ tự. | BOTH | Không phụ thuộc shared state. |

Không bắt buộc chạy **62 tests** trên mỗi commit. Chia nhanh/chậm theo rủi ro, nhưng hợp đồng cơ bản, authorization, dữ liệu nghiệp vụ và lỗi transport quan trọng nên có trong CI thường xuyên.

## 22. Tổ chức test suites và dữ liệu để tái sử dụng

~~~text
mcp-integration-tests/
  contract/
    ToolContractTestSuite
    ResourceContractTestSuite
    PromptContractTestSuite
    ProtocolErrorTestSuite
  http/
    HttpHeadersTestSuite
    SseStreamTestSuite
    SessionLifecycleTestSuite
    AuthorizationTestSuite
  webmvc/
    MvcRealHttpTest
    MvcServletAsyncTest
    MvcFilterSecurityTest
  webflux/
    FluxRealHttpTest
    FluxCancellationTest
    FluxBackpressureTest
  faults/
    TimeoutAndResetTest
    RestartAndReconnectTest
    UnknownCompletionTest
  fixtures/
    StockDataFixture
    TestIdentityFixture
    McpTestDriver
    ControlledEventSource
~~~

Đây là **sơ đồ tổ chức gợi ý**, không phải các file đã được tạo hoặc có sẵn trong Spring AI.

### 22.1. Test isolation

- Mỗi test có tenant/test ID riêng hoặc reset database có kiểm soát.
- Dùng requestId riêng hoặc namespace idempotency cho từng test.
- Đóng streams/subscriptions/sessions trong teardown.
- Dùng RANDOM_PORT thay cổng cứng.
- Không dùng singleton fake repository không reset giữa classes.
- Nếu chạy song song, phân vùng dữ liệu hoặc tuần tự hóa suite có chủ đích.
- Dùng latch/barrier, bounded polling, không dựa duy nhất Thread.sleep.
- Mọi test mạng có timeout hữu hạn để CI không treo.

### 22.2. Test identity provider

Để kiểm JWT issuer/audience/signature, dùng test identity provider, JWKS fixture hoặc test key pair riêng. Không dùng production credentials. Nếu production dùng proxy/IdP đặc biệt, thêm staging tests để xác nhận forwarded headers/claims được xử lý đúng.

### 22.3. Tách lỗi HTTP khỏi nghiệp vụ bằng deterministic fixtures

~~~text
get_stock(SKU-18,HCM) → availableQuantity=42
get_stock(UNKNOWN,HCM) → business NOT_FOUND
reserve_stock(SKU-18,HCM,43,R1) → INSUFFICIENT_STOCK
reserve_stock(SKU-18,HCM,5,R2) → SUCCEEDED
~~~

Đặt fixtures này trong application service chung để MVC và Flux không chạy các quy tắc khác nhau. Khi parity FAIL, dễ phân biệt lỗi adapter/transport với dữ liệu backend.

## 23. CI pipeline, quan sát và phân loại kết quả

### 23.1. Phân tầng pipeline

| Giai đoạn | Test | Mục tiêu |
|---|---|---|
| Mỗi commit | Domain/unit và adapter/component. | Phản hồi nhanh, không cần socket/model. |
| Pull request | Real HTTP WebMVC + WebFlux contract core. | tools/list/call, security, schema, JSON-RPC. |
| PR quan trọng | DB transaction, SSE lifecycle, selected failure tests. | Race, leak, timeout. |
| Trước release | Full parity, proxy/TLS/staging security, slow consumers. | Topology gần production. |
| Sau nâng Spring AI/MCP SDK | Protocol/version matrix. | Contract drift và auto-config changes. |
| Theo lịch | Soak/reconnect và live-model evaluation nếu cần. | Leak lâu dài/chất lượng AI. |

Không dùng một test lớn gọi mô hình thật làm cổng chất lượng duy nhất. Nó không thay những assertions có tính quyết định trên protocol, auth và storage.

### 23.2. Chỉ số quan sát

| Metric khái niệm | Ý nghĩa |
|---|---|
| **activeMcpConnections** | Số kết nối MCP. |
| **activeSseStreams** | Streams đang mở, kiểm tra cleanup. |
| **mcpRequestLatency** | Độ trễ theo method/server. |
| **mcpHttpStatusCounts** | Status classes theo endpoint. |
| **mcpJsonRpcErrorCounts** | Lỗi protocol/method/params. |
| **mcpToolErrorCounts** | Business isError; tách khỏi transport. |
| **mcpTimeouts** | Transport/backend deadline. |
| **mcpCanceledStreams** | Cancel/cleanup. |
| **mcpSessionCount** | Nếu stateful. |
| **mcpConnectionPoolUsage** | Socket/pool saturation. |
| **mcpAuthDeniedCounts** | Authentication/authorization denials. |
| **mcpUnknownCompletions** | Tool ghi có outcome chưa rõ. |

Tên này **chỉ là metrics gợi ý của ứng dụng**, không phải tên mặc định được Spring AI starter cam kết. Logs cần correlation IDs nhưng không có raw tokens, session IDs nhạy cảm hoặc user payload.

### 23.3. PASS, FAIL và NOT_APPLICABLE

~~~text
Scenario: GET SSE stream
Protocol target: pinned revision
Server mode: stateless
Capability: unsupported in this deployment
Result: NOT_APPLICABLE
Reason: server does not implement GET stream in this mode
Evidence: validated configuration + supported-method behavior
~~~

**Không chuyển SKIPPED thành PASS**. Nếu một khả năng bắt buộc trong yêu cầu sản phẩm nhưng không được triển khai, kết quả phải là FAIL/BLOCKER chứ không phải NOT_APPLICABLE.

### 23.4. Cùng dependency baseline

Khi nâng MCP SDK, WebFlux có thể thay đổi behavior mà WebMVC không đổi, hoặc ngược lại. Ghi rõ **Spring AI version, Boot/Security, MCP Java SDK, protocol revision, server mode** cho mỗi kết quả parity. Nếu hai runtime dùng release khác nhau, không quy mọi chênh lệch cho framework.

## 24. Bài thực hành: cặp MCP Server WebMVC/WebFlux

Chuẩn bị **hai ứng dụng thử nghiệm** dùng cùng business service:

- **warehouse-mcp-mvc**: Spring MVC/Servlet transport.
- **warehouse-mcp-flux**: Spring WebFlux/reactive transport.

Hai ứng dụng công bố tools **get_stock**, **reserve_stock**, một resource chính sách và prompt minh họa khi SDK/revision hỗ trợ. Test dùng dữ liệu giả, không dùng secret/khách hàng production.

### 24.1. Phần A — Contract core

1. Khóa versions Spring AI, Boot, MCP Java SDK và protocol revision.
2. Dùng đúng starter/transport, không trộn web application types.
3. Chạy mỗi server bằng RANDOM_PORT và seed SKU-18 available=42.
4. Dùng MCP Client test thật connect/negotiation đúng revision.
5. Kiểm tra tools/list có tên và schema chính xác.
6. Gọi get_stock, parse structuredContent và assert 42.
7. Gọi tool thiếu SKU/quantity và xác minh error mapping.
8. Test resources/read và prompts/get nếu được công bố.
9. So sánh parity giữa MVC và Flux trên cùng fixture.

### 24.2. Phần B — HTTP/SSE/session

1. Dùng raw HTTP hoặc WebTestClient kiểm Content-Type/Accept/headers.
2. Kiểm JSON request response và SSE nếu transport hỗ trợ.
3. Dùng latch cho event #1 trước event #2 để xác minh flush.
4. Đóng stream và assert active streams về baseline.
5. Nếu stateful, tạo hai sessions và test cách ly.
6. Nếu stateless, test request độc lập không có session.
7. Với GET/DELETE không hỗ trợ, ghi lý do NOT_APPLICABLE.
8. Thêm proxy test nếu production có SSE buffering/ingress.

### 24.3. Phần C — Security và lỗi có chủ đích

1. Thử thiếu token, sai issuer/audience.
2. Staff chỉ có quyền read gọi reserve_stock → không có DB write.
3. Hai tenants đồng thời → không trộn result.
4. Origin không hợp lệ → reject theo policy local HTTP.
5. Inject 503, 429, reset connection, timeout, slow consumers.
6. Mở nhiều streams rồi đóng đột ngột; kiểm cleanup.
7. WebMVC: kiểm Servlet async lifecycle và security context propagation.
8. WebFlux: kiểm reactive cancellation, event-loop blocking và backpressure.
9. Giả lập tool ghi commit rồi response mất; dùng idempotency/reconciliation.
10. Restart server và refresh MCP catalog theo version.
11. Tắt một server và kiểm các server khác tiếp tục phục vụ.
12. Kiểm logs/metrics không chứa credential hoặc dữ liệu cá nhân.

### 24.4. Điều kiện nghiệm thu

~~~text
Tiêu chí                                               | Kết quả mong muốn
-------------------------------------------------------+----------------------------
Hai runtime khởi động đúng web stack                    | PASS
Real HTTP RANDOM_PORT được kiểm tra                     | PASS
Protocol setup/discovery đúng revision                  | PASS
tools/list và tools/call qua SDK thật                    | PASS
Input/output schema và business result đúng             | PASS
JSON và SSE khi hỗ trợ được xử lý đúng                  | PASS
Không trộn legacy SSE với Streamable HTTP               | PASS
Session/stateless theo đúng mode                         | PASS
401/403 và per-tool/per-resource auth hoạt động         | PASS
Origin/Host policy theo môi trường                      | PASS
WebMVC Servlet async cleanup                            | PASS
WebFlux cancellation/backpressure cleanup               | PASS
Timeout và disconnect không treo tài nguyên             | PASS
Tool ghi timeout không bị retry tạo thao tác trùng      | PASS
Không lẫn tenant/user/correlation IDs                   | PASS
Không ghi unsupported capability thành PASS             | PASS
Không cần LLM thật để kiểm wire contract                 | PASS
Logs/metrics phân loại lỗi mà không lộ secrets           | PASS
~~~

## 25. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao MockMvc test thành công chưa đủ để kết luận Streamable HTTP hoạt động?

**Gợi ý:** MockMvc không kiểm socket TCP, SSE flush qua mạng, proxy buffering, disconnect hoặc lifecycle cleanup.

**Câu 2.** Có cần live LLM để test tools/list và tools/call không?

**Gợi ý:** không. Dùng MCP Client SDK test gửi requests xác định, rồi kiểm JSON-RPC/result và side effects.

**Câu 3.** WebMVC và WebFlux phải trả cùng TCP chunk boundaries để đạt parity không?

**Gợi ý:** không. Cần tương đương hợp đồng, quyền và nghiệp vụ; chunks và internal threads không phải contract.

**Câu 4.** Nếu server không hỗ trợ GET SSE trong mode đã chọn, test GET nên FAIL hay NOT_APPLICABLE?

**Gợi ý:** nếu optional theo sản phẩm và đúng contract không hỗ trợ, ghi NOT_APPLICABLE; nếu bắt buộc thì FAIL/BLOCKER.

**Câu 5.** Vì sao SSE test không nên đọc tới EOF?

**Gợi ý:** stream có thể sống lâu; dùng bounded deadline, nhận số events cần thiết rồi cancel/close.

**Câu 6.** MCP Session ID có thay Bearer token không?

**Gợi ý:** không. Session/state không thay authentication/authorization.

**Câu 7.** Client đóng kết nối sau tools/call reserve_stock có nghĩa backend chưa commit không?

**Gợi ý:** không. Cần idempotency key/operation status.

**Câu 8.** WebFlux endpoint thành công với một request có chứng minh không block event loop không?

**Gợi ý:** không. Cần concurrency/slow dependency tests và quan sát scheduler/event loop.

**Câu 9.** Vì sao @Transactional trong test method không tự rollback changes từ HTTP request RANDOM_PORT?

**Gợi ý:** HTTP request xử lý trên server thread/transaction khác; cần fixture reset thực.

**Câu 10.** Nếu SDK đổi initialize/session ở revision khác, cần sửa test thế nào?

**Gợi ý:** khóa protocol, dùng driver phù hợp, test lifecycle mới và giữ assertions nghiệp vụ/contract chung.

## 26. Tổng kết

1. **Streamable HTTP cần kiểm thử qua HTTP thật**, không chỉ MockMvc/handler tests.
2. **WebMVC và WebFlux có cùng mục tiêu contract nhưng khác runtime**: Servlet async/executor so với reactive cancel/backpressure/event loop.
3. **Phải khóa protocol revision và SDK**; initialize, session, GET/DELETE, SSE và headers phụ thuộc phiên bản/mode.
4. **RANDOM_PORT kiểm socket thật** nhưng không mô phỏng mặc định proxy/TLS production.
5. **MCP SDK client test xác minh protocol**, còn raw HTTP/WebTestClient xác minh status/headers/stream lifecycle.
6. **JSON-RPC error, tool isError và HTTP auth errors khác nhau**; không retry như một loại lỗi.
7. **SSE cần kiểm framing, flush, cancel và cleanup**, không chỉ Content-Type.
8. **Session ID không thay credential**; stateless mode không nên bị ép dùng session.
9. **Security phải được kiểm trên cả Servlet lẫn reactive filters**, bao gồm quyền trên tool/object.
10. **Fault injection gồm timeout, 503/429, reset, restart, slow consumer và disconnect**.
11. **Tool ghi timeout có outcome UNKNOWN**, không retry mù; dùng idempotency/reconciliation.
12. **WebMVC cần kiểm executor/starvation/async ownership**, WebFlux cần kiểm event-loop blocking, cancellation và bounded buffers.
13. **Parity so semantics/contract**, không so raw JSON strings, TCP chunks hoặc internals.
14. **Unsupported capability phải được nêu rõ**, không biến skip thành PASS.
15. **Một MCP Server lỗi không kéo sập server khác**, và partial results phải trung thực.

Khi thực hiện đầy đủ các lớp kiểm thử này, **SPRING_AI_MCP** có thể cung cấp tools, resources và prompts qua **Streamable HTTP** trên cả **Spring WebMVC** lẫn **Spring WebFlux** một cách đáng tin cậy. **Mục tiêu không phải hai runtime giống nhau trong mã nguồn, mà là MCP Client, ChatClient và người dùng nhận được cùng hợp đồng đúng, được bảo vệ, phục hồi có kiểm soát và không tạo tác dụng phụ ngoài ý muốn khi gặp lỗi.**

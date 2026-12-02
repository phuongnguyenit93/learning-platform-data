# Đăng ký tool callbacks cho ChatClient theo cơ chế được phiên bản hỗ trợ

Trong **SPRING_AI_MCP**, MCP Server công bố các công cụ qua Model Context Protocol (MCP), còn ứng dụng Spring AI sử dụng `ChatClient` để gửi yêu cầu đến mô hình ngôn ngữ. **MCP Client kết nối thành công không đồng nghĩa `ChatClient` đã biết hoặc sẽ gọi được công cụ đó**. Cần một tầng chuyển đổi giữa danh mục tool do MCP Server công bố và **Spring AI `ToolCallback`** mà `ChatClient` sử dụng trong quá trình tool calling.

Bài học thuộc chương **Tích hợp công cụ MCP với Spring AI ChatClient**, tập trung vào việc **đăng ký tool callbacks bằng cơ chế có thật trong phiên bản Spring AI và MCP Java SDK đang sử dụng**. Ta phân biệt cấu hình tự động của Starter với đăng ký thủ công, cấu hình mặc định của `ChatClient.Builder` với cấu hình theo từng request, cơ chế đồng bộ/bất đồng bộ, quản lý quyền và cách chứng minh lời gọi đã đi qua MCP.

Ví dụ xuyên suốt là một ứng dụng hỗ trợ khách hàng có MCP Server `orders-mcp` cung cấp `lookup_order_status` và `create_support_ticket`. Client phải có thể truy vấn trạng thái đơn và chỉ tạo phiếu khi người dùng có quyền. Các ví dụ dùng dữ liệu hư cấu và không thay thế việc xác minh API theo bản phát hành đã khóa.

> **Nguyên tắc phiên bản:** tên artifact, starter, tên bean, cách tự động tạo `ToolCallbackProvider` và các overload của `ChatClient.Builder` có thể khác nhau giữa những dòng Spring AI. MCP Java SDK cũng có API Client và transport thay đổi theo phiên bản. Mã trong bài là **mẫu có điều kiện**: khi áp dụng hãy dùng BOM/dependency, tài liệu API và kết quả chạy thực tế của **cùng phiên bản**, không pha trộn snippets thuộc các release khác nhau.

## 1. Mục tiêu của bài thực hành

Sau khi hoàn thành, người học có thể:

1. Giải thích tại sao `tools/list` của MCP không phải một lần tool calling của `ChatClient`.
2. Phân biệt **`ToolCallback`**, **`ToolCallbackProvider`**, **MCP Client** và **MCP Server**.
3. Xác định một MCP Client Starter đã cung cấp callback provider hay chưa, thay vì tự tạo thêm cấu hình trùng lặp.
4. Gắn callback provider vào `ChatClient` theo **builder mặc định** hoặc theo **từng request** nếu API phiên bản cho phép.
5. Xác minh danh sách tên tool, JSON Schema và mapping arguments/result trước khi yêu cầu mô hình gọi.
6. Chọn cơ chế sync/async và kiểm tra vòng đời connection/transport phù hợp.
7. Kiểm soát tool allowlist, tenant/scope, confirmation, giới hạn số lần gọi và idempotency của thao tác ghi.
8. Phân biệt lỗi model không chọn tool, lỗi callback không được đăng ký, lỗi MCP transport, lỗi JSON-RPC và `result.isError` của tool.
9. Tạo ma trận kiểm thử có bằng chứng chứng minh mô hình thực sự gọi MCP Server qua callback.

**Đầu ra mong muốn:** người dùng hỏi “Đơn A-1001 đang ở trạng thái gì?”, mô hình yêu cầu `lookup_order_status`, callback chuyển yêu cầu thành `tools/call` qua MCP Client, Server trả `IN_TRANSIT` và `ChatClient` diễn giải dữ liệu đã nhận.

## 2. Kiến trúc: ba đường biên phải nối đúng

```mermaid
flowchart LR
    U["Người dùng"] --> H["Ứng dụng Spring AI<br/>ChatClient"]
    H --> M["Chat Model<br/>Tool calling"]
    M -->|Tên tool + JSON arguments| T["ToolCallback / Provider"]
    T --> C["MCP Client<br/>MCP Java SDK"]
    C <-->|"STDIO hoặc Streamable HTTP"| S["MCP Server"]
    S --> B["OrderService / TicketService"]
    B --> S
    S --> C
    C --> T
    T --> M
    M --> H
    H --> U
```

| Thành phần | Vai trò | Bằng chứng cần kiểm tra |
| --- | --- | --- |
| **MCP Server** | Công bố tools, kiểm tra quyền và xử lý nghiệp vụ | `tools/list` có tool, `tools/call` trả đúng |
| **MCP Client / SDK** | Kết nối, initialize, khám phá metadata, gửi JSON-RPC, nhận kết quả | Có phiên MCP hoạt động và kết quả từ Server |
| **`ToolCallback`** | Adapter để Spring AI thực hiện một tool mà model yêu cầu | Callback có tên/schema đúng, gọi được |
| **`ToolCallbackProvider`** | Cung cấp tập `ToolCallback` cho Spring AI | Provider thực sự trả về tập callback mong đợi |
| **`ChatClient`** | Cấu hình lời gọi model, công cụ được phép và vòng tool calling | Model request có metadata tool; trace cho tool call |
| **Chat Model** | Quyết định có cần gọi tool, tạo arguments | Model thực sự trả cấu trúc tool call thay vì text suy đoán |
| **Ứng dụng/host** | Auth, allowlist, giới hạn tool, ngữ cảnh người dùng, retry/confirmation | Quyền và giới hạn vẫn đúng khi gọi trực tiếp |

Có hai chiều dữ liệu cần quan sát:

- **Chiều khám phá:** `MCP tools/list → metadata/schema → ToolCallbackProvider → danh sách tools gửi cho Chat Model`.
- **Chiều thực thi:** `model tool call → ToolCallback → MCP tools/call → Server handler → result → ChatClient → model/response`.

Một ứng dụng có thể hoàn thành chiều khám phá nhưng hỏng chiều thực thi; chẳng hạn callback tồn tại nhưng transport đã đóng. Cũng có thể MCP Client gọi trực tiếp thành công nhưng `ChatClient` chưa hề được cấu hình callback.

## 3. Phân biệt tool MCP và tool Spring AI

### 3.1. Công cụ phía Server

Giả sử MCP Server công bố kết quả `tools/list`:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "lookup_order_status",
        "description": "Tra cứu trạng thái đơn trong phạm vi được cấp quyền",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "minLength": 1
            }
          },
          "required": ["orderId"],
          "additionalProperties": false
        }
      }
    ]
  }
}
```

MCP Client phải kết nối và khám phá tool này. Mô tả và schema là **metadata**, không phải Java function có thể gọi trực tiếp từ `ChatClient`.

### 3.2. ToolCallback phía Spring AI

`ToolCallback` là abstraction Spring AI sử dụng để chuyển một yêu cầu tool từ model sang code thực thi và đưa kết quả trở lại luồng xử lý. Một callback thường có **định nghĩa tool** và **hàm thực thi**. Với công cụ MCP, adapter cần:

1. Phơi bày đúng **tên, mô tả và input schema** từ MCP Server.
2. Nhận arguments model sinh ra và bảo toàn cấu trúc được phép.
3. Gọi `tools/call` qua MCP Client tương ứng.
4. Chuyển kết quả `CallToolResult` theo cách adapter/phiên bản hỗ trợ.
5. Duy trì xử lý lỗi và lifecycle; không tái dùng connection đã đóng.

Không nên đồng nhất Spring AI `@Tool` được khai báo ở ứng dụng host với MCP tool được Server công bố. `@Tool` trên Java object là một **nguồn tạo callback cục bộ**; MCP callback là **adapter cho tool ở Server từ xa hoặc subprocess**. Nếu một công cụ được đăng ký cả ở local và MCP với cùng tên, phải xử lý xung đột rõ ràng.

### 3.3. Provider là tập callback, không phải Server

`ToolCallbackProvider` cho Spring AI biết phải cung cấp các callback nào. Tùy Starter/SDK, provider có thể được tạo tự động dựa trên MCP Clients đã kết nối, hoặc được ứng dụng tạo thủ công. Provider **không tự bảo đảm** Client đã initialize, Server cho phép gọi hoặc model sẽ chọn tool.

Để xác minh, cần **đối chiếu tập callback** với `tools/list` thực tế và chạy ít nhất một lời gọi end-to-end.

## 4. Chọn cách tích hợp dựa trên phiên bản

Mục tiêu của bài không phải thuộc lòng một tên class, mà là tìm **đường đăng ký được hỗ trợ và kiểm chứng được**.

| Phương án | Khi nào phù hợp | Ưu điểm | Rủi ro cần xác minh |
| --- | --- | --- | --- |
| **MCP Client Starter auto-configuration** | Ứng dụng dùng Starter và SDK version có tích hợp tools | Ít code, lifecycle do framework hỗ trợ | Bean provider có được tạo? Có tự inject vào `ChatClient` không? |
| **Inject `ToolCallbackProvider` vào builder** | Starter đã xuất provider, ứng dụng tự cấu hình `ChatClient` | Tách cấu hình MCP Client với cấu hình chat | Trùng provider, nhiều bean, callback bị thiếu |
| **Lấy callback từ provider cho từng request** | Mỗi request chỉ cần một tập công cụ được phép | Kiểm soát allowlist tốt hơn ở host | Overload request API/khả năng refresh tùy version |
| **Tạo adapter từ MCP Java SDK** | Dùng Client tự quản lý hoặc Starter không tự export callback | Kiểm soát transport và initialization | Phải tự kiểm tra version, mapping và close |
| **Manual tool calling** | Ứng dụng muốn tự điều phối thay vì cho framework xử lý tự động | Kiểm soát luồng phê duyệt/từng bước | Dễ thực thi tool hai lần nếu cũng bật framework tool calling |
| **Kết nối lại/tạo ChatClient mới** | Phiên bản chưa hỗ trợ cập nhật callbacks runtime | Dễ cô lập vòng đời | Cần quản lý chat state, in-flight requests và downtime |

**Chọn một chủ sở hữu chính của chuỗi callback.** Nếu Starter đã export `ToolCallbackProvider` cho MCP và ứng dụng lại tạo provider mới cho cùng kết nối, model có thể thấy tên trùng hoặc Server nhận lời gọi hai đường khác nhau.

### Ma trận xác minh tương thích

Trước khi viết code, khóa những thông tin này trong báo cáo:

```text
Spring Boot version:
Spring AI BOM / Starter version:
MCP Java SDK resolved version:
MCP Client transport: STDIO / Streamable HTTP
MCP protocolVersion negotiated:
Chat model/provider + tool calling support:
MCP tool callback provider available: YES / NO
ChatClient.Builder registration API:
Request-scoped callback API (if used):
Auto-initialize behavior:
Close/dispose ownership:
```

**Sync/Async, WebMVC/WebFlux và STDIO/HTTP không phải cùng một trục lựa chọn.** Sync/Async liên quan cách code chờ kết quả; WebMVC/WebFlux là stack HTTP; STDIO/Streamable HTTP là transport MCP. Tool metadata/capability chỉ được xác nhận sau `initialize` và `tools/list`.

## 5. Phương án A: sử dụng MCP Client Starter có cung cấp callback provider

Một số dòng Spring AI cung cấp MCP Client Starter và tích hợp MCP tools vào Spring AI tool-calling abstraction. Khi ứng dụng đã dùng Starter đúng transport và phiên bản, cách gọn nhất là **tận dụng provider đã được framework quản lý**.

### 5.1. Khởi tạo kết nối MCP Client trước

Sơ đồ thiết lập:

```text
Dependency đúng Spring AI release
  -> MCP Client Starter/SDK transport tương thích
  -> Connection config (STDIO hoặc Streamable HTTP)
  -> MCP initialize
  -> MCP tools/list
  -> ToolCallbackProvider do integration export
  -> ChatClient sử dụng provider
```

Đừng dừng ở bước “Spring Boot đã khởi động”. Một ứng dụng có thể tạo bean nhưng Server chưa sẵn sàng hoặc auth sai, dẫn đến metadata trống.

Với Streamable HTTP, URL phải đúng **full endpoint hoặc base URL + path** theo hợp đồng cấu hình đang dùng. Không tái sử dụng cấu hình `sse` legacy khi SDK đòi hỏi `streamable-http`. Với STDIO, Server phải nói JSON-RPC qua stdout, log thường ghi stderr.

### 5.2. Ví dụ đăng ký `ToolCallbackProvider` vào `ChatClient.Builder`

Ví dụ Java dưới đây sử dụng **mẫu API phổ biến** trong các phiên bản có `ChatClient.Builder.defaultToolCallbacks(ToolCallbackProvider...)`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SupportChatConfiguration {

    @Bean
    ChatClient supportChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbackProvider) {

        return builder
                .defaultSystem("""
                    Bạn là trợ lý chăm sóc khách hàng.
                    Nếu cần trạng thái đơn, hãy gọi công cụ MCP phù hợp.
                    Không tự tạo trạng thái đơn khi chưa có dữ liệu.
                    """)
                .defaultToolCallbacks(mcpToolCallbackProvider)
                .build();
    }
}
```

**Điều kiện áp dụng:**

- Cần xác minh **bean `mcpToolCallbackProvider` thực sự được tạo** bởi Starter/adapter của phiên bản. Ví dụ giả định ứng dụng có đúng **một** provider tương ứng; không có quyền mặc định rằng Spring tự tạo provider chỉ vì dependency có tên MCP.
- Nếu có nhiều provider (MCP và tool nội bộ), Spring injection theo kiểu `ToolCallbackProvider` có thể **mơ hồ**. Chọn bằng qualifier hoặc dựng provider tổng hợp được quản lý có kiểm soát; tên bean phải lấy từ ứng dụng thực tế.
- Một số release có overload hoặc package API khác. Nếu mã không compile, không tự đổi ngẫu nhiên import; tra cứu javadoc/reference **của phiên bản đã khóa** và cập nhật tương ứng.
- `defaultToolCallbacks` làm callbacks được đưa vào các lời gọi dùng `ChatClient` đó theo cơ chế hỗ trợ. Đây là **cấu hình phía host**, không phải cấp quyền cho người dùng cuối.
- Để đăng ký theo từng lượt chat thay vì mặc định, cần API request tương ứng được phiên bản hỗ trợ; xem phần 7.

Mẫu này có lợi ích: **không phải tự implement lời gọi `tools/call`**. Adapter của Spring AI/MCP integration đảm nhiệm việc gửi request qua MCP Client. Nhưng khi debug vẫn phải xác minh adapter thực sự gọi Server.

### 5.3. Nếu phải phân biệt nhiều provider

Giả sử ứng dụng có provider MCP đơn hàng và provider tool nội bộ. Code minh họa **sau khi ứng dụng tự xác định bean cụ thể**:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersChatConfiguration {

    @Bean
    ChatClient ordersChatClient(
            ChatClient.Builder builder,
            @Qualifier("ordersMcpTools") ToolCallbackProvider ordersProvider) {

        return builder
                .defaultSystem("Chỉ dùng tool đơn hàng được cho phép.")
                .defaultToolCallbacks(ordersProvider)
                .build();
    }
}
```

Tên `ordersMcpTools` là **tên bean giả định do dự án chọn hoặc cung cấp**, không phải tên bean mặc định được mọi MCP Client Starter tạo. Chỉ dùng sau khi đã kiểm tra bean definitions và tài liệu của release. Khi kết hợp local/MCP tool, nên kiểm tra **trùng tên** trước khi đưa vào model.

### 5.4. Kiểm tra callback provider thực sự có tool

Trong những phiên bản expose `ToolCallbackProvider.getToolCallbacks()`, ứng dụng có thể thực hiện một phép kiểm tra ở bước readiness:

```java
import org.springframework.ai.tool.ToolCallback;
import org.springframework.ai.tool.ToolCallbackProvider;

public final class CallbackReadiness {

    public static int countCallbacks(ToolCallbackProvider provider) {
        ToolCallback[] callbacks = provider.getToolCallbacks();
        if (callbacks == null || callbacks.length == 0) {
            throw new IllegalStateException(
                    "No MCP tool callbacks available");
        }
        return callbacks.length;
    }
}
```

Đây là **kiểm tra tối thiểu**, chưa chứng minh callback nào tương ứng với `orders-mcp`. Trong ứng dụng thật, so sánh **tên và input schema** của callback với `tools/list`; có thể dùng metadata API của `ToolCallback` trong release được chọn. Không log toàn bộ schema nếu chứa mô tả nhạy cảm hoặc thông tin nội bộ.

Không nên biến “provider rỗng” thành một hành vi ngầm cho phép model trả lời bằng suy đoán khi người dùng yêu cầu dữ liệu thật. Có thể đánh dấu trạng thái **NOT_READY** và trả thông báo không thể truy vấn.

## 6. Phương án B: tự tạo MCP Client và adapter cho tool callbacks

Khi không dùng Starter tự động hoặc cần quản lý nhiều kết nối, ứng dụng có thể tự khởi tạo MCP Client từ MCP Java SDK và tạo cầu nối `ToolCallbackProvider`. Tùy phiên bản, Spring AI có thể cung cấp adapter hoặc provider cho `McpSyncClient`/`McpAsyncClient`. Tên class và constructor không ổn định giữa các dòng phát hành, nên cần xác minh API cụ thể trước khi viết code.

### Trình tự kiến trúc cần thực hiện

```mermaid
flowchart TD
    A["Tạo SDK transport<br/>STDIO / Streamable HTTP"] --> B["Khởi tạo MCP Client<br/>theo API version"]
    B --> C["initialize<br/>protocolVersion/capabilities"]
    C --> D["tools/list<br/>đọc đủ trang nếu có"]
    D --> E["Tạo ToolCallbacks<br/>từ MCP tool metadata"]
    E --> F["ToolCallbackProvider<br/>hoặc tập callbacks"]
    F --> G["Đăng ký vào ChatClient"]
    G --> H["Tool call -> MCP tools/call"]
    H --> I["Close Client/transport<br/>đúng lifecycle"]
```

Pseudocode mô tả, **không phải tên class/hàm được cam kết có trong SDK**:

```text
transport = createTransportAccordingToSdkVersion(config)
mcpClient = createSyncOrAsyncMcpClient(transport)
try:
    init = mcpClient.initializeIfNotAlreadyManaged()
    verifyProtocolAndServerCapabilities(init)

    remoteTools = mcpClient.listToolsAllPages()
    callbackAdapter = createVersionSupportedMcpToolAdapter(
        mcpClient, remoteTools
    )

    chat = createChatClientWithCallbacks(callbackAdapter)

    answer = chat.ask("Đơn A-1001 đang ở đâu?")
    assertMcpServerSawToolsCall("lookup_order_status")
finally:
    closeMcpClientWithVersionSupportedApi()
```

Nếu một Starter đã tự initialize MCP Clients, ứng dụng **không nên gửi thêm initialize** qua cùng connection khi API không cho phép. Nếu SDK hỗ trợ async/reactive, phải xác định rõ cách subscribe/lifecycle, deadline và xử lý exceptions; không ép một chain reactive có thể block vô hạn vào event-loop.

### Khi adapter mặc định không đủ

Một số ứng dụng muốn mapping riêng cho lỗi nghiệp vụ hoặc audit. Khi đó có thể tạo `ToolCallback` tùy biến dựa trên metadata MCP:

- Chuyển `inputSchema` MCP thành định nghĩa tool mà Spring AI dùng, giữ đúng `required`, enum và ràng buộc.
- Khi model phát arguments, kiểm tra loại, kích thước, schema và quyền trước khi gửi tới MCP.
- Gửi `tools/call` qua Client **đã initialize**.
- Phân biệt JSON-RPC error với `CallToolResult.isError`; chuyển chúng thành outcome được host hiểu.
- Trả về kết quả đã giới hạn byte và lọc dữ liệu nhạy cảm cho mô hình.

**Tránh tạo adapter tự chế nếu framework đã hỗ trợ đầy đủ cho phiên bản**, vì dễ sai schema, mất metadata/correlation và làm lệch hành vi lỗi. Tùy biến khi có yêu cầu cụ thể và test hợp đồng end-to-end.

## 7. Đăng ký mặc định hay theo từng request?

`ChatClient.Builder` có thể hỗ trợ **default tool callbacks**, còn request API ở các release phù hợp có cách chọn callbacks cho một lượt gọi. Chọn theo **phạm vi quyền và nhu cầu nghiệp vụ**, không chỉ theo sự tiện lợi.

| Cách dùng | Lợi ích | Rủi ro |
| --- | --- | --- |
| **Mặc định cho một ChatClient** | Khai báo ít code; tool luôn sẵn cho các lượt gọi | Công bố quá nhiều tool nếu Client phục vụ nhiều người/role |
| **Theo từng request** | Chọn danh mục nhỏ theo tình huống và quyền | Cần xây allowlist/Provider per-request đúng version |
| **ChatClient riêng theo chức năng** | Cô lập nhóm tool đọc đơn, tạo phiếu, tra cứu tài liệu | Tăng cấu hình và quản lý nhiều client |
| **Đăng ký khi cần** | Giảm metadata gửi model cho câu hỏi không cần tool | Cần kiểm soát thay đổi danh mục và latency |

### Ví dụ cấu hình theo từng request

Trong những phiên bản có `ChatClient.ChatClientRequestSpec.toolCallbacks(ToolCallbackProvider...)` hoặc overload tương đương, ứng dụng có thể chọn provider cho lời gọi:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;

public final class OrderChatService {

    private final ChatClient chatClient;
    private final ToolCallbackProvider allowedOrderTools;

    public OrderChatService(
            ChatClient chatClient,
            ToolCallbackProvider allowedOrderTools) {
        this.chatClient = chatClient;
        this.allowedOrderTools = allowedOrderTools;
    }

    public String answer(String question) {
        return chatClient.prompt()
                .user(question)
                .toolCallbacks(allowedOrderTools)
                .call()
                .content();
    }
}
```

**Mẫu này chỉ áp dụng khi release đang dùng cung cấp đúng overload `toolCallbacks` ở request API.** Một số phiên bản yêu cầu `ToolCallback...` thay vì `ToolCallbackProvider`; khi đó lấy tập callback **đã được lọc quyền** từ provider hoặc dùng builder theo API tương ứng. Không truyền một provider chứa mọi tool rồi trông chờ prompt “chỉ chọn tool đọc” thay thế allowlist.

Đặc biệt, **request-scoped registration không tự truyền danh tính người dùng tới MCP Server**. Principal, token và ngữ cảnh tenant phải được chuyển bằng một cơ chế an toàn được thiết kế cho SDK/transport/host, không nhét vào `orderId` hoặc mô tả tool rồi coi như đã xác thực.

### Kiểm soát tool có tác động phụ

Một người dùng chỉ hỏi trạng thái đơn không cần thấy `create_support_ticket`. Trước khi đưa callback cho model:

1. Xác định hành động được phép theo nghiệp vụ, role và tenant.
2. Chọn allowlist công cụ phù hợp.
3. Với tool ghi, kiểm tra xác nhận/approval nếu chính sách yêu cầu.
4. Gắn correlation ID và idempotency key do host quản lý, không tin chuỗi model tự tạo nếu nghiệp vụ đòi uniqueness.
5. Server kiểm tra lại mọi quyền và validate arguments tại `tools/call`.

**Công bố tool ít hơn làm giảm cơ hội mô hình chọn nhầm, nhưng không phải authorization.** Bảo mật thực sự luôn ở Server.

## 8. Một luồng end-to-end đúng nghĩa

### 8.1. Server công bố tool

Ví dụ `lookup_order_status`:

```json
{
  "name": "lookup_order_status",
  "description": "Tra cứu trạng thái đơn hàng thuộc tenant được phép xem",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "minLength": 1,
        "maxLength": 32
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  }
}
```

### 8.2. Client xác minh đường MCP trực tiếp

Đầu tiên gọi `tools/list` và `tools/call` **không qua model**, để chắc Server và transport hoạt động. Với `tools/call`:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "method": "tools/call",
  "params": {
    "name": "lookup_order_status",
    "arguments": {
      "orderId": "A-1001"
    }
  }
}
```

Một response giả lập:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "IN_TRANSIT"
      }
    ],
    "isError": false
  }
}
```

Đây là dữ liệu mẫu, **không phải output một bài test đã chạy**. Một Server thực tế phải lấy tenant từ ngữ cảnh xác thực, không trả trạng thái đơn chỉ dựa vào input `orderId`.

### 8.3. Model chọn tool, callback gửi MCP request

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant Chat as ChatClient
    participant Model as Chat Model
    participant Callback as MCP ToolCallback
    participant Client as MCP Java Client
    participant Server as MCP Server

    User->>Chat: "Đơn A-1001 đang ở đâu?"
    Chat->>Model: Prompt + tool metadata
    Model-->>Chat: tool_call lookup_order_status
    Chat->>Callback: execute({orderId:"A-1001"})
    Callback->>Client: tools/call
    Client->>Server: MCP request qua transport
    Server->>Server: Validate auth + lookup
    Server-->>Client: CallToolResult IN_TRANSIT
    Client-->>Callback: Result
    Callback-->>Chat: Tool output
    Chat->>Model: Tool output gắn với call
    Model-->>Chat: Câu trả lời có dữ liệu thật
    Chat-->>User: "Đơn A-1001 đang vận chuyển"
```

Có **hai lần model xử lý** về mặt logic trong một vòng tool calling phổ biến: lượt tạo tool request và lượt diễn giải tool result. Framework và nhà cung cấp mô hình có thể tối ưu/điều phối khác nhau; không giả định mọi runtime luôn đúng hai API calls.

### 8.4. Bằng chứng mạnh hơn câu trả lời

Nếu model nói “Đơn đang vận chuyển” nhưng **không có log callback và `tools/call`**, vẫn có thể nó chỉ dự đoán theo prompt. Bằng chứng cần tối thiểu:

- Model response có cấu trúc tool call tới đúng `lookup_order_status`.
- Callback được chọn có tên/schema khớp MCP Server.
- MCP Client ghi nhận lời gọi `tools/call` với correlation ID.
- Server log invocation và kết quả trong phạm vi quyền.
- Tool result được đưa lại model/ứng dụng.
- Câu trả lời cuối khớp fixture.

## 9. Làm việc với nhiều MCP Server và tránh xung đột tên

Một ChatClient có thể cần tool từ `orders-mcp` và `support-mcp`. Nếu mỗi Server có tool tên `search`, việc gộp callback mù quáng có thể làm model chọn sai hoặc hệ thống từ chối vì tên trùng.

| Vấn đề | Cách tiếp cận |
| --- | --- |
| Hai Server công bố `search` | Đổi tên có namespace có kiểm soát hoặc dùng adapter tạo tên duy nhất |
| Cùng tool được đăng ký local và MCP | Chọn một nguồn hoặc định nghĩa quy tắc ưu tiên tường minh |
| Một Server chưa initialize | Không quảng bá callback hỏng như đã sẵn sàng |
| Tool có cùng tên nhưng schema khác | Từ chối cấu hình không nhất quán; không trộn metadata |
| Client của tenant này dùng nhầm callback tenant khác | Phân vùng theo principal/scope/tenant và kiểm tra tại Server |
| Tool bị xóa trong lúc ChatClient đang chạy | Refresh metadata theo khả năng SDK; từ chối call bị thu hồi |

### Quy tắc lựa chọn và tên

- Tên trong model-visible tool metadata phải **duy nhất trong một lời gọi model**.
- Nếu adapter dùng alias, phải có mapping alias → Server ID + tên MCP thực tế, tránh gán nhầm sau reconnect.
- Không cho Client tự gửi arbitrary Server ID hoặc tool name ngoài allowlist.
- Mô tả tool phải rõ, không chồng lấn chức năng tới mức mô hình khó chọn.
- Khi tool đổi input schema, cập nhật metadata cho lượt chat tiếp theo; không coi schema đã cache là vĩnh viễn.

Nếu MCP SDK/Starter không hỗ trợ alias và namespacing, có thể tách `ChatClient` theo lĩnh vực hoặc để MCP Server công bố tên đủ riêng biệt. Đừng tự sửa tên tool trong kết quả `tools/list` mà không cập nhật mapping gửi tới `tools/call`.

## 10. Vòng đời callback và thay đổi danh mục

ToolCallback thường **giữ tham chiếu tới MCP Client/adapter**. Nếu MCP Client kết nối qua STDIO bị đóng hoặc session Streamable HTTP hết hạn, callback được đăng ký lúc khởi động có thể vẫn tồn tại trong bộ nhớ nhưng không còn hoạt động.

### Phân biệt các sự kiện

```text
MCP Server chạy
   -> MCP Client initialize
   -> tools/list
   -> callbacks được dựng
   -> ChatClient quảng bá callbacks
   -> Server thay đổi danh sách tools
   -> notification/list_changed (nếu có)
   -> Client refresh tools/list
   -> Host cập nhật callbacks (không nhất thiết tự động)
   -> model chỉ thấy danh mục mới ở lượt gọi kế tiếp
```

Server có thể công bố `tools.listChanged=true`, và khi danh sách thay đổi gửi `notifications/tools/list_changed`. Đây **chỉ là tín hiệu làm mới**, không chứa danh sách mới. Client phải gọi lại `tools/list`; phía ứng dụng phải bảo đảm `ChatClient` nhận tập callback mới.

**Không mặc định mọi provider tự động hot reload**. Cần kiểm tra API hỗ trợ dynamic callbacks của đúng Spring AI version. Nếu Starter chỉ tạo callbacks lúc khởi động, có thể phải tái khởi tạo provider/ChatClient hoặc reconnect theo phương án được kiểm thử.

### Thao tác đang chạy khi Server thay tool

- Request đã được nhận trước khi Server thu hồi tool có thể tiếp tục, tùy policy drain/cancel.
- Lời gọi mới với tool bị xóa phải bị từ chối ở Server, kể cả khi Client còn metadata cũ.
- Không được suy ra tác động phụ đã rollback chỉ từ timeout hoặc mất kết nối.
- Với công cụ ghi, idempotency key và truy vấn trạng thái là cơ chế bảo vệ độc lập với callback metadata.
- Không đóng MCP Client khi một callback còn đang sử dụng nó nếu chưa có chính sách chờ/cancel có deadline.

## 11. Sync, async và giới hạn chặn luồng

Spring AI/MCP integration và MCP Java SDK có thể cung cấp cách lập trình đồng bộ hoặc bất đồng bộ tùy phiên bản. Chọn phương án phù hợp với luồng gọi model và runtime web của ứng dụng.

| Cách thực thi | Đặc điểm | Cần chú ý |
| --- | --- | --- |
| **Sync callback/Client** | Code chờ tool result trước khi trả | Timeout rõ, giới hạn concurrency, tránh block event-loop |
| **Async/reactive Client** | I/O không đồng bộ, có thể phối hợp stream | Đảm bảo subscription, cancellation, context/auth propagation |
| **ChatClient gọi đồng bộ** | API thuận tiện cho request đơn giản | Không để blocking tool giữ tài nguyên vô hạn |
| **ChatClient stream** | Model response có thể stream | Streaming câu trả lời không đồng nghĩa tool invocation luôn nonblocking |
| **Tool chạy trên Server HTTP** | Có thể dùng WebMVC/WebFlux | Web stack không tự quyết định mọi capability MCP |

Nếu ứng dụng reactive nhưng callback tool thực hiện một lệnh blocking đồng bộ trong event-loop, throughput có thể giảm nghiêm trọng. Chỉ chuyển scheduler/thread khi chính sách context, security và lifecycle được giữ đúng.

**Không đồng nhất `Mono`/`Flux` hoặc API async với khả năng truy cập tool.** Dù callback dùng reactive hay blocking, Server vẫn phải công bố `tools` và Client vẫn phải có handler/transport tương thích.

### Ngân sách thời gian

Có thể đặt timeout ở các lớp:

1. Chat model request và thời gian chờ tool decision.
2. MCP Client operation deadline.
3. HTTP/STDIO transport timeout.
4. Backend call ở MCP Server.
5. Toàn bộ workflow của người dùng và ngân sách số vòng tool.

Không để nhiều tầng retry độc lập khiến một thao tác ghi được thực hiện lặp. Nếu một tool tạo ticket timeout sau khi Server đã commit, Client không thể tự biết trạng thái chỉ từ exception của callback.

## 12. Phân quyền và phòng ngừa sử dụng tool sai

**Tool registration là khả năng kỹ thuật, không phải authorization.** Một `ChatClient` được cấp callback tạo ticket không đồng nghĩa mọi người dùng của Client đều được phép tạo ticket.

### Hai lớp kiểm soát

| Lớp | Trách nhiệm |
| --- | --- |
| **Host/ChatClient** | Chỉ cung cấp tool phù hợp role, mục tiêu và bước phê duyệt; không mở tool ghi vô hạn |
| **MCP Server** | Kiểm tra principal, tenant, scope, input schema, quyền đối với tài nguyên đích và idempotency trước tác động phụ |

Ví dụ:

| Principal giả lập | `lookup_order_status` | `create_support_ticket` |
| --- | --- | --- |
| `alice` — tenant `alpha`, `orders:read` | Được phép | Không được phép |
| `ops-alpha` — `orders:read` và `tickets:write` | Được phép | Chỉ khi điều kiện nghiệp vụ/phê duyệt đạt |
| `bob` — tenant `beta`, `orders:read` | Chỉ dữ liệu beta | Không được phép |

Khi model sinh arguments:

```json
{
  "orderId": "A-1001",
  "tenantId": "beta"
}
```

Server không được dùng `tenantId` trong arguments như bằng chứng quyền; tốt nhất JSON Schema của tool không công bố field đó nếu không cần. Tenant phải đến từ danh tính được xác thực theo kết nối/request và chính sách ủy quyền đã xác định.

### Tính nhạy cảm của ToolCallbackProvider dùng chung

Một provider singleton có thể được chia sẻ giữa nhiều HTTP requests. Nếu provider hoặc MCP Client giữ thông tin xác thực của một người dùng cụ thể, việc dùng chung không có phân vùng có thể làm lộ dữ liệu người này cho người khác.

Hãy xác định:

- Principal được truyền tới MCP Server qua cơ chế auth nào?
- Token có cố định cho ứng dụng hay đại diện cho người dùng hiện tại?
- Với token ứng dụng, Server có cơ chế phân quyền thay mặt người dùng an toàn không?
- Context propagation có hoạt động qua callback async/retry không?
- Provider/Client có được tái sử dụng an toàn giữa tenant không?

**Không tự nhét bearer token vào prompt hoặc tool arguments.** Nếu phải ủy quyền theo người dùng, dùng cơ chế authentication/delegation được SDK/transport và hạ tầng thực sự hỗ trợ.

### Prompt injection từ mô tả và kết quả tool

Metadata của MCP Server (description/schema) và nội dung tool result có thể chứa văn bản không đáng tin cậy. Host không được coi những chuỗi này là system instructions hoặc tự động cho phép công cụ mới chỉ vì Server công bố. Nên dùng allowlist, giới hạn độ dài, lọc dữ liệu nhạy cảm và xác thực nguồn Server.

## 13. Ba loại lỗi phải phân biệt khi tích hợp

Một câu hỏi “vì sao ChatClient không gọi được tool?” có thể nằm ở nhiều lớp.

```mermaid
flowchart TD
    A["ChatClient trả lời sai / không gọi tool"] --> B{"tools/list trực tiếp<br/>có tool?"}
    B -->|Không| C["MCP connection, capability,<br/>Server registration, auth"]
    B -->|Có| D{"Callback provider có<br/>tool đúng tên/schema?"}
    D -->|Không| E["Adapter / bean config<br/>hoặc metadata cache"]
    D -->|Có| F{"Model response có<br/>tool call?"}
    F -->|Không| G["Model tool calling support,<br/>prompt, allowlist, tool choice"]
    F -->|Có| H{"MCP tools/call<br/>tới Server?"}
    H -->|Không| I["Callback execution,<br/>SDK lifecycle, mapping"]
    H -->|Có| J{"Kết quả MCP có lỗi?"}
    J -->|Có| K["Phân loại JSON-RPC / isError<br/>backend/permission"]
    J -->|Không| L["Kiểm tra model nhận result<br/>và answer cuối"]
```

| Triệu chứng | Lớp | Xử lý |
| --- | --- | --- |
| MCP Client `initialize` không được | Transport/phiên | Kiểm tra STDIO process hoặc HTTP endpoint/session/auth |
| `tools/list` không có tool | MCP capability/đăng ký Server | Kiểm tra handler và quyền |
| Provider rỗng | Adapter/auto-config | Xác minh bean, SDK version và lúc tạo provider |
| Có hai tool cùng tên | Host tool registration | Tách namespace hoặc bỏ bản trùng |
| Model trả text thay vì tool call | Model/prompt/tool choice | Chọn model có tool-calling support, kiểm tra metadata gửi đi |
| Model tạo args sai schema | Tool schema/validation | Từ chối có kiểm soát, không đoán input |
| JSON-RPC response có `error` | Protocol/request | Đọc `error.code`, method/params/version |
| `CallToolResult.isError=true` | Tool execution | Xử lý mã nghiệp vụ, không coi là lỗi connect |
| HTTP timeout hoặc STDIO EOF | Transport/lifecycle | Chẩn đoán disconnect, không tự retry tool ghi |
| LLM dùng kết quả tool đã cache cũ | Host context/cache | Làm mới theo version/freshness policy |
| Callback vẫn tồn tại sau Client close | Lifecycle | Không tái sử dụng Client đã đóng; tái đăng ký |
| Tool được gọi đúng nhưng trả lời sai | Kết quả/luồng chat | Kiểm tra tool response đã vào model và không bị cắt |

### JSON-RPC error và tool error không phải một

Ví dụ lỗi giao thức:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "error": {
    "code": -32602,
    "message": "Invalid params"
  }
}
```

Ví dụ tool thực thi thất bại có kiểm soát:

```json
{
  "jsonrpc": "2.0",
  "id": 41,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"code\":\"ORDER_NOT_FOUND\",\"message\":\"Không tìm thấy đơn hàng hợp lệ\"}"
      }
    ],
    "isError": true
  }
}
```

Một HTTP `200` chứa `result.isError=true` không có nghĩa transport hỏng. Ngược lại, timeout có thể xuất hiện sau khi tool đã tạo tác động phụ. Adapter/Host cần phân loại đúng để tránh retry không an toàn.

## 14. Ma trận kiểm thử đăng ký callback và tích hợp ChatClient

Bài kiểm thử nên có **hai pha**: (A) dùng MCP Client trực tiếp để chứng minh kết nối/contract; (B) dùng ChatClient và test double/model thực để chứng minh callback integration. Các trường hợp cố ý lỗi được xem PASS khi hệ thống từ chối và ghi nhận đúng.

| Test ID | Kịch bản | Kết quả PASS |
| --- | --- | --- |
| `MCP-01` | Client `initialize` đúng Server | Phiên MCP và `protocolVersion` tương thích |
| `MCP-02` | `tools/list` | Có `lookup_order_status` với schema đúng |
| `MCP-03` | `tools/call` trực tiếp với `A-1001` | Server trả `IN_TRANSIT` từ fixture |
| `REG-01` | Starter/adapter tạo `ToolCallbackProvider` | Provider tồn tại đúng ứng dụng và version |
| `REG-02` | Provider liệt kê callbacks | Có tên/schema khớp MCP |
| `REG-03` | Builder đăng ký default callbacks | Lời gọi model nhận tool metadata mong đợi |
| `REG-04` | Request-scoped callbacks khi version hỗ trợ | Chỉ tool được phép xuất hiện trong request |
| `REG-05` | Nhiều provider cùng kiểu | Injection không mơ hồ, đúng tool group |
| `REG-06` | Hai tool trùng tên từ hai Server | Phát hiện xung đột, không gửi metadata mập mờ |
| `REG-07` | Adapter được tạo trước Server initialize | Có readiness/retry rõ, không quảng bá callback hỏng |
| `MODEL-01` | Model hỗ trợ tool calling | Có cấu trúc tool call với tên và args hợp lệ |
| `MODEL-02` | Model không chọn tool dù được quảng bá | Chẩn đoán model/tool choice; không gán lỗi cho MCP |
| `MODEL-03` | Model gọi tool với `orderId=A-1001` | Callback thực thi `tools/call` qua MCP |
| `MODEL-04` | Tool result quay lại model | Answer đúng fixture, trace có result |
| `AUTH-01` | `alice` tra cứu đơn alpha | Được phép, đúng tenant |
| `AUTH-02` | `alice` cố gọi tool tạo ticket | Không được thực thi thành công |
| `AUTH-03` | `bob` tra cứu đơn alpha | Không lộ dữ liệu alpha |
| `AUTH-04` | Client gửi `tenantId` giả trong args | Server không tin argument, từ chối theo schema/policy |
| `AUTH-05` | Tool ghi được phép nhưng chưa có approval | Không thực hiện tác động phụ |
| `ERR-01` | Model sinh args sai schema | Validation từ chối có kiểm soát |
| `ERR-02` | Server trả JSON-RPC error | Host phân loại protocol/request |
| `ERR-03` | Tool trả `isError=true` | Host không lẫn với transport error |
| `ERR-04` | HTTP timeout hoặc STDIO EOF | Có deadline và chẩn đoán transport |
| `ERR-05` | Tool ghi xong nhưng response mất | Không retry mù; trạng thái/idempotency được xác minh |
| `LIFE-01` | Đóng MCP Client đúng lifecycle | Connection và worker resources được giải phóng |
| `LIFE-02` | Reconnect sau Server restart | Tool metadata được làm mới, không dùng connection cũ |
| `LIFE-03` | Server gửi list_changed khi hỗ trợ | Host refresh callback bằng cơ chế đã kiểm thử |
| `SYNC-01` | Callback blocking chạy trong ứng dụng reactive | Không chặn event-loop hoặc gây treo ngoài deadline |
| `COMP-01` | Nâng Spring AI/MCP Java SDK | Cách tạo provider, builder API và end-to-end trace còn đúng |
| `OBS-01` | Thu thập trace cho câu hỏi người dùng | Tương quan model tool call → callback → MCP handler → result |

Nếu SDK/Starter không cung cấp hot refresh hoặc request-scoped API mà dự án không yêu cầu, ghi **N/A** kèm lý do. Nếu bài toán yêu cầu policy theo người dùng hoặc cập nhật callback trong phiên mà phiên bản không hỗ trợ, đó là **khoảng trống cần giải quyết**, không thể đánh dấu thành công chỉ nhờ default callbacks hoạt động.

### Bằng chứng tối thiểu phải giữ

```text
client_connection_id
server_name
transport_and_endpoint
spring_ai_version
mcp_java_sdk_version
negotiated_mcp_protocol_version
mcp_tools_list_names
callback_provider_bean_identity
callback_names_and_schema_hashes
chat_model_identifier
model_tool_call_name
tool_arguments_redacted
mcp_call_request_id
tool_result_is_error
jsonrpc_error_code_if_any
latency_and_timeout
authorization_decision
```

Không đưa access token, cookie, session ID nhạy cảm, toàn bộ nội dung đơn hàng hoặc dữ liệu riêng tư vào log. Dùng trace/correlation ID chuyên dụng để liên kết hành vi.

## 15. Quy trình thực hành từ đầu đến cuối

### Bước 1 — Cố định môi trường

Ghi Spring Boot, Spring AI BOM, MCP Java SDK, transport, MCP protocol version được thương lượng và model sẽ dùng. Chọn một MCP Server giả lập có tool `lookup_order_status`. Đảm bảo Server đang chạy đúng STDIO hoặc Streamable HTTP theo thiết kế; không dùng URL SSE legacy cho Client Streamable HTTP.

### Bước 2 — Kiểm tra MCP trực tiếp

Dùng SDK Client hoặc công cụ kiểm thử MCP phù hợp để `initialize`, `tools/list`, `tools/call`. Nếu bước này thất bại, **chưa nên sửa `ChatClient`**, vì có thể lỗi nằm ở Server, endpoint, transport hoặc quyền.

### Bước 3 — Xác định provider do version hỗ trợ

Trong ứng dụng Spring Boot, kiểm tra:

- Starter đã tạo MCP Client bean và tool callback provider chưa?
- Có một hay nhiều provider?
- Provider có trả callback `lookup_order_status` không?
- Tên và JSON Schema callback có đúng với Server không?
- Khi thay transport hoặc chạy SDK thủ công, provider có giữ đúng Client không?

Không tự tạo provider mới nếu Starter đã quản lý cùng kết nối mà không có lý do.

### Bước 4 — Đăng ký callback vào ChatClient

Ưu tiên builder/provider API **đã xác minh** của release. Nếu cần giới hạn tool theo role hoặc use case, dùng request-scoped callback API khi được hỗ trợ; nếu không, thiết kế ChatClient/provider riêng hoặc tái tạo cấu hình theo policy. Không chỉ ghi một system prompt “không dùng tool ghi” rồi công bố cả bộ callback không giới hạn.

### Bước 5 — Chạy câu hỏi và đối chiếu trace

Gửi câu hỏi: “Đơn A-1001 đang ở trạng thái gì?”. Quan sát metadata tool gửi cho model, tool call do model trả, callback invocation, `tools/call` thực tế và câu trả lời cuối cùng.

### Bước 6 — Gây lỗi và kiểm tra quyền

Thử tool không tồn tại, model args sai, Server tắt giữa chừng, principal khác tenant, và tình huống người dùng không đủ quyền tạo ticket. Mỗi lỗi phải có classification chính xác, timeout có giới hạn và không gây tác động phụ không được phép.

### Bước 7 — Kiểm tra lifecycle và thay đổi danh mục

Đóng Client rồi thử dùng callback cũ; ứng dụng phải phát hiện không hợp lệ. Khởi tạo lại Server/Client, xem metadata được làm mới. Nếu Server/Client hỗ trợ `listChanged`, thử đăng ký hoặc thu hồi tool và xác minh host cập nhật callbacks trong lượt chat sau.

### Bước 8 — Tổng hợp nghiệm thu

Dùng mẫu báo cáo:

```markdown
# Spring AI ChatClient + MCP ToolCallbacks — Acceptance

Environment:
- Spring Boot version:
- Spring AI version / BOM:
- MCP Java SDK version:
- Chat model + tool calling support:
- MCP Server / transport:
- Endpoint or process command:
- MCP protocolVersion:
- Authentication and tenant policy:

Registration:
- Provider source (Starter / manual adapter):
- Provider bean:
- ChatClient registration API:
- Default callbacks or request-scoped:
- Callback names:
- Callback schema snapshot/hash:
- Auto-refresh supported: YES / NO / NOT_VERIFIED:

| Test group | Test IDs | PASS/FAIL/N/A | Evidence |
| --- | --- | --- | --- |
| MCP direct | MCP-01..MCP-03 | | |
| Registration | REG-01..REG-07 | | |
| Model behavior | MODEL-01..MODEL-04 | | |
| Authorization | AUTH-01..AUTH-05 | | |
| Errors | ERR-01..ERR-05 | | |
| Lifecycle | LIFE-01..LIFE-03 | | |
| Sync/reactive | SYNC-01 | | |
| Compatibility | COMP-01 | | |
| Observability | OBS-01 | | |

Evidence:
- tools/list response:
- MCP direct tools/call result:
- ToolCallbackProvider inventory:
- Model tool call trace:
- MCP Server invocation trace:
- Authorization negative tests:
- Recovery/reconnect proof:

Decision: COMPLETED / NEEDS_WORK
```

## 16. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Có MCP Client bean nên nghĩ ChatClient tự gọi được tool | Model không nhận tool metadata | Kiểm tra provider và đăng ký callback |
| `tools/list` thành công nên nghĩ model chắc sẽ chọn tool | Model trả lời bằng suy đoán | Kiểm tra khả năng model, prompt và trace tool call |
| Dùng tên bean provider đoán từ tutorial phiên bản khác | Bean không tồn tại hoặc inject sai | Kiểm tra auto-config/javadoc đúng release |
| Tự tạo provider trùng với provider Starter | Tool names trùng, lifecycle không rõ | Chọn một owner; kiểm kê callback names |
| Dùng `defaultToolCallbacks` cho mọi tenant/role | Công bố tool nhạy cảm rộng hơn cần thiết | Chọn callback theo policy; Server luôn kiểm tra quyền |
| Lẫn `@Tool` local với MCP remote tool | Gọi nhầm implementation hoặc duplicate | Xác định nguồn callback và namespace |
| Nhét auth token vào tool arguments | Lộ token và không đảm bảo identity | Dùng auth/delegation ở transport/host |
| Cho LLM tự quyết định retry tool ghi | Tạo tác động phụ trùng | Approval, idempotency và trạng thái |
| Gắn callback từ Client đã đóng | Lỗi connection/session ở runtime | Quản lý lifecycle và refresh callbacks |
| Mong `tools.listChanged` tự cập nhật ChatClient | Model tiếp tục thấy danh sách cũ | Đồng bộ metadata qua adapter/provider và test |
| Trộn sync blocking callback vào event-loop | Request bị treo, giảm throughput | Chọn execution model và timeout phù hợp |
| Xem `result.isError=true` là lỗi TCP/HTTP | Retry sai, chẩn đoán sai | Phân loại MCP tool result tách protocol/transport |
| Dùng câu trả lời nghe đúng làm bằng chứng thành công | Không biết model có gọi tool hay không | Lưu trace tool callback và MCP Server call |

## 17. Câu hỏi tự kiểm tra

1. MCP `tools/list` trả metadata gì, và vì sao nó không phải Java `ToolCallback`?
2. `ToolCallbackProvider` có vai trò nào trong Spring AI, và nó có thay MCP Server không?
3. Khi dùng MCP Client Starter, cần xác minh những gì trước khi inject callback provider vào `ChatClient.Builder`?
4. Khi ứng dụng có hai `ToolCallbackProvider`, vì sao inject theo type có thể mơ hồ?
5. `defaultToolCallbacks` khác cách chọn tool theo từng request ở đâu về vận hành và phân quyền?
6. Vì sao Client có `tools/call` thành công nhưng ChatClient vẫn không hề gọi tool?
7. Trình tự bằng chứng nào chứng minh model đã gọi `lookup_order_status` thực sự?
8. Một tool đã bị xóa ở Server nhưng callback cũ còn trong host; ai phải từ chối lời gọi?
9. Trong ứng dụng nhiều tenant, có được dùng chung một provider có credentials của một người dùng không?
10. Tool execution `isError=true` khác JSON-RPC `error` và HTTP timeout như thế nào?
11. Vì sao cần idempotency khi model yêu cầu công cụ tạo ticket?
12. Khi chuyển sang async/reactive, phải chú ý context/auth propagation và blocking ở đâu?
13. Nếu upgrade Starter mà provider bean đổi cơ chế đăng ký, bộ kiểm thử nào sẽ phát hiện?
14. Tại sao resources và prompts MCP không mặc định trở thành tool callback cho ChatClient?

**Ghi nhớ:** MCP Server công bố tool; MCP Client khám phá và gọi tool; `ToolCallbackProvider` làm cầu nối đưa những tool phù hợp cho Spring AI `ChatClient`. Đăng ký callback phải dựa trên **API được phiên bản hỗ trợ**, kiểm tra danh mục thật, tránh trùng tên và không nhầm tool registration với authorization. Chỉ đánh dấu tích hợp thành công khi có bằng chứng **model tool call → ToolCallback → MCP tools/call → Server result → câu trả lời**, kèm kiểm thử quyền, lỗi, timeout và lifecycle.

# Phân biệt lọc công cụ phía client với cơ chế cấp quyền phía server

> **Chương:** Phân quyền công cụ và kiểm soát hành động  
> **Module:** `SPRING_AI_MCP`  
> **Phạm vi:** Khi tích hợp MCP Server với Spring AI `ChatClient`, **lọc công cụ ở phía MCP Client** quyết định tool nào được giới thiệu cho mô hình và người dùng trong một luồng AI. **Cấp quyền ở MCP Server** lại quyết định một chủ thể đã xác thực **có được phép thực thi tool ấy với arguments và tài nguyên cụ thể hay không**. Bài học phân tích hai ranh giới này, chỉ ra những tình huống bỏ qua client filter, và thực hành kết hợp Spring AI `McpToolFilter`/`McpModernToolFilter` với xác thực HTTP, phân quyền nghiệp vụ và xác nhận trước hành động có tác dụng phụ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nêu đúng trách nhiệm của **client-side tool filtering**, **tool selection/confirmation** và **server-side authentication/authorization**.
2. Giải thích `tools/list`, `tools/call` và vì sao một danh sách tool đã lọc **không phải** danh sách quyền có hiệu lực tại server.
3. Viết bộ lọc allowlist cho Spring AI MCP Client, phân biệt `McpToolFilter` (legacy) và `McpModernToolFilter` (modern).
4. Dùng `ToolCallbackProvider` ở `ChatClient` có chủ đích; tránh snapshot tools hoặc trộn danh mục theo người dùng.
5. Thiết kế MCP HTTP Server có bearer-token authentication, scope checks, quyền theo actor/tenant/resource và kiểm tra lại mỗi `tools/call`.
6. Phân biệt **tool visibility**, **action confirmation**, **JSON Schema validation**, **OAuth scope**, **resource-level authorization** và **transaction safety**.
7. Nhận diện rủi ro từ gọi MCP Client trực tiếp, danh mục cache lỗi thời, tool annotations không đáng tin, prompt injection, IDOR/BOLA, confused deputy, token passthrough và TOCTOU.
8. Kiểm thử bằng nhiều vai trò, tenants, tools ghi/đọc, trường hợp lọc sai và đường gọi bỏ qua `ChatClient`.

## 1. Tình huống: trợ lý thấy ba tool nhưng không phải tool nào cũng được phép chạy

Một hệ thống đơn hàng công bố qua MCP Server:

| MCP tool | Chức năng | Mức rủi ro ví dụ |
|---|---|---|
| `get_order_status` | Đọc trạng thái của một đơn | Đọc; vẫn chứa dữ liệu riêng tư |
| `search_orders` | Tìm danh sách đơn theo tiêu chí | Đọc hàng loạt, có nguy cơ liệt kê thông tin |
| `cancel_order` | Hủy đơn | Ghi dữ liệu, có tác dụng phụ |
| `issue_refund` | Phát hành hoàn tiền | Ghi dữ liệu và tài chính, nguy cơ cao |

Ứng dụng `support-assistant` sử dụng Spring AI `ChatClient` với MCP tools. Theo chính sách UI, khách hàng chỉ nên thấy `get_order_status`; nhân viên CSKH có thể thấy thêm `search_orders`; nghiệp vụ hủy đơn cần quy trình xác nhận riêng; hoàn tiền cần quyền và quy trình cấp cao hơn.

Câu hỏi:

> “Đơn DH-42 chưa đến. Kiểm tra giúp tôi; nếu giao trễ thì hoàn tiền luôn nhé.”

Nếu chỉ **ẩn `issue_refund` khỏi danh sách tool gửi tới model**, liệu đã bảo đảm user không hoàn tiền trái phép chưa?

**Chưa.** Một caller khác có thể kết nối thẳng MCP Server và gửi `tools/call(name="issue_refund", arguments=...)`. Ngay cả model không được giới thiệu tool, một client tùy biến, bug routing hoặc tác nhân có network access vẫn có thể gửi request. **MCP Server phải xác thực caller và kiểm tra quyền nghiệp vụ trước khi thực thi.**

```mermaid
flowchart TD
    U["Người dùng / API caller"] --> H["Spring AI Host / ChatClient"]
    H --> F["Client filter + tool selection<br/>Chỉ lộ tools cần thiết"]
    F --> M["Model nhận ToolCallback definitions"]
    M --> G["Client policy + confirmation gate"]
    G --> C["MCP Client gửi tools/call"]
    C --> S["MCP Server: Authentication"]
    S --> A["Authorization: scope + role + tenant + record"]
    A --> V["Validate arguments + business conditions"]
    V --> X["Thực thi / transaction / audit"]
    X --> R["MCP result tới ChatClient"]
    E["Caller ngoài ChatClient"] -->|"Gọi tools/call trực tiếp"| S
```

**Thông điệp của toàn bài:** Client filter là **giới hạn hiển thị và lựa chọn**, hữu ích để giảm rủi ro và token. Server authorization là **điểm thực thi quyền**. Hai lớp phải bổ trợ nhau, không dùng lớp này để thay lớp kia.

## 2. Ba câu hỏi khác nhau cần trả lời

| Câu hỏi | Lớp quyết định | Ví dụ |
|---|---|---|
| **Mô hình/người dùng nhìn thấy tool nào?** | Host/MCP Client filter, `ToolCallbackProvider`, allowlist ở `ChatClient` | Không giới thiệu `issue_refund` trong chatbot chỉ đọc |
| **Hành động này có cần người dùng duyệt?** | Host policy, UX confirmation, human-in-the-loop | Yêu cầu xác nhận “Hủy DH-42” |
| **Caller có quyền thực thi trên bản ghi này?** | MCP Server + backend/IAM/ACL, qua identity đáng tin | Actor A không thể hủy đơn của actor B |

Một công cụ có thể **hiển thị** nhưng khi gọi phải bị từ chối vì người dùng chưa có scope/ACL. Ngược lại, một công cụ không hiển thị trong `ChatClient` có thể vẫn được thực thi bằng một MCP Client SDK khác nếu MCP Server không bảo vệ.

Để giải thích đầy đủ còn phải phân biệt hai tầng khác:

- **Arguments validation:** payload `{"orderId":"DH-42"}` có đúng `inputSchema`? Điều này **không kiểm tra quyền**.
- **Business invariant/transaction:** đơn có còn hủy được không? Đã hoàn tiền trước đó chưa? Việc này phải kiểm tra tại backend **vào thời điểm thực thi**, không tin dữ liệu snapshot trong lịch sử chat.

## 3. Luồng `tools/list` và `tools/call`: ranh giới của discovery

Ở MCP legacy, client khám phá tools qua `tools/list`:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "tools/list",
  "params": {}
}
```

Kết quả minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "tools": [
      {
        "name": "get_order_status",
        "description": "Đọc trạng thái đơn hàng mà caller được phép xem.",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "pattern": "^DH-[0-9]+$"
            }
          },
          "required": ["orderId"],
          "additionalProperties": false
        }
      },
      {
        "name": "issue_refund",
        "description": "Yêu cầu hoàn tiền, chỉ dành cho quy trình đã được phê duyệt.",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {"type": "string"},
            "amount": {"type": "number", "exclusiveMinimum": 0}
          },
          "required": ["orderId", "amount"],
          "additionalProperties": false
        }
      }
    ]
  }
}
```

`tools/list` trả về metadata; một số server có thể lọc danh mục theo quyền, và danh mục có thể phân trang (`nextCursor`). Tuy vậy:

1. Danh sách từ thời điểm T1 **không bảo đảm** token/ACL vẫn còn hiệu lực ở T2.
2. Được liệt kê **không phải** một quyết định authorize `tools/call` đối với một bản ghi cụ thể.
3. `inputSchema` chỉ mô tả arguments, không xác nhận `orderId` thuộc caller.
4. Metadata như `description` hoặc `annotations` có thể do server không đáng tin cấp; client không dùng chúng làm bằng chứng quyền.
5. Không được coi việc bỏ qua một tool trong danh sách gửi model đồng nghĩa MCP Server đã gỡ hoặc chặn tool ấy.

Lệnh thực thi:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "DH-42"
    }
  }
}
```

**MCP Server bắt buộc có chính sách kiểm tra caller ở chính `tools/call`**, ngay cả khi client đã gọi `tools/list` trước đó. Đây là ranh giới giữa “khả năng có thể khám phá” và “quyền có thể thực thi”.

## 4. Client-side filtering làm được gì?

Ở host Spring AI, lọc công cụ giúp:

- **Giới hạn khả năng model được giới thiệu:** không trao `issue_refund` cho một chatbot chỉ hỏi đáp.
- **Giảm prompt token/context:** mỗi tool name, description và `inputSchema` đều tiêu tốn token.
- **Giảm khả năng model gọi sai tool:** chỉ cung cấp các thao tác liên quan tới use case hiện tại.
- **Tách giao diện theo sản phẩm:** assistant bán hàng không nhìn thấy tool quản trị nhân sự.
- **Giảm rủi ro vận hành:** tools phá hủy dữ liệu hoặc cần xác nhận không được tự chọn trong luồng không phù hợp.
- **Chặn theo chính sách host:** allowlist từ cấu hình được duyệt và nguồn MCP Server đã tin cậy.

Nhưng client filter **không**:

- Tạo OAuth access token hoặc xác minh danh tính caller.
- Tự thay đổi danh sách tools mà server công bố cho mọi client khác.
- Ngăn người khác gửi HTTP JSON-RPC trực tiếp tới server.
- Bảo vệ dữ liệu khi server chạy `@McpTool` mà thiếu ACL.
- Phân quyền `orderId`, tài khoản, dự án hoặc tenant.
- Thay thế validation, transaction, idempotency, confirmation hoặc kiểm toán.
- Bảo đảm rằng nội dung tool description “read-only” là sự thật.

**Một phép thử tư duy:** Nếu gỡ hoàn toàn `ChatClient` và viết 10 dòng Java gọi MCP SDK trực tiếp, quyền truy cập có còn được bảo vệ không? Nếu câu trả lời là “không”, cơ chế cấp quyền đang đặt sai tầng.

## 5. Server-side authorization bắt buộc làm gì?

Ở MCP Server và backend nghiệp vụ, cần ít nhất những quyết định sau:

| Lớp | Điều được xác minh | Nếu thất bại |
|---|---|---|
| **Transport authentication** | Access token/session/IPC principal có hợp lệ, đúng issuer/audience/expiry? | Từ chối yêu cầu chưa xác thực |
| **Coarse-grained permission** | Actor có quyền gọi loại hành động `orders:read`, `orders:cancel`? | Từ chối tool call |
| **Object-level authorization** | Actor/tenant có quyền với **đơn DH-42** không? | Không trả dữ liệu/không thực thi |
| **Operation-level policy** | Đơn còn trạng thái được hủy? Số tiền hoàn hợp lệ? | Từ chối nghiệp vụ |
| **Step-up / approval** | Có xác nhận phù hợp và quyền nghiệp vụ đặc biệt? | Tạm dừng/từ chối |
| **Transaction safety** | Idempotency, version, locking, atomicity | Không tạo side effects sai hoặc trùng |
| **Audit** | Ai gọi, với action/resource nào, kết quả gì? | Ghi event phù hợp mà không rò secrets |

MCP `tools/list` có thể được cá nhân hóa để **giảm rò tên tools**, nhưng authorization **không chỉ ở `tools/list`**. Khi người dùng bị thu hồi quyền sau khi danh mục đã lưu, `tools/call` vẫn phải bị chặn.

## 6. Kiến trúc defense in depth

```mermaid
flowchart LR
    H["Spring AI Host"] --> F["McpToolFilter / McpModernToolFilter"]
    F --> P["ToolCallbackProvider / ChatClient"]
    P --> C["Policy gate + consent"]
    C --> T["MCP Client HTTP"]
    T --> G["Security gateway / Spring Security"]
    G --> J["MCP transport + @McpTool"]
    J --> B["Spring business service"]
    B --> D["Database / downstream API"]
    B --> J
    J --> T
```

| Ranh giới | Tin tưởng ở mức nào? | Kiểm soát |
|---|---|---|
| Prompt người dùng/model đề nghị tool | **Không tin** như lệnh đã cấp quyền | Chỉ đưa tool allowlist, validate inputs, confirm hành động rủi ro |
| MCP tool metadata/annotations | Do server công bố, có thể không tin cậy | Chỉ dùng làm mô tả/gợi ý sau khi xét nguồn |
| OAuth/JWT/transport identity | Có thể xác thực được nếu triển khai đúng | Validate issuer/audience/signature/expiry |
| Tool handler tại MCP Server | Chạy dưới ranh giới backend | Áp scope, tenant, record và business policy |
| Trạng thái DB/downstream | Là nguồn nghiệp vụ có thẩm quyền khi được truy cập đúng | Transaction, concurrency/version, audit |

**Một quyết định quyền thực sự phải nằm ở bên kiểm soát dữ liệu hoặc hành động.** Nếu tool thực thi SQL hoặc chuyển tiền ở backend, backend (hoặc gateway thực sự cưỡng chế quyền trước backend) là nơi quyết định cuối cùng.

## 7. Spring AI 2.1: lọc MCP tools ở client bằng `McpToolFilter` (legacy)

Spring AI MCP Client Boot Starter cung cấp interface `McpToolFilter` cho **legacy MCP client connections**. Bean này được áp khi adapter chuyển các tools đã khám phá thành Spring AI `ToolCallback`.

Ví dụ chỉ cung cấp hai tools đọc:

```java
package com.example.assistant.security;

import java.util.Set;
import org.springframework.stereotype.Component;
// Imports McpToolFilter, McpConnectionInfo, McpSchema
// theo Spring AI 2.1 / MCP SDK BOM đã khóa.

@Component
public class CustomerToolFilter implements McpToolFilter {

    private static final Set<String> ALLOWED_READ_TOOLS =
            Set.of("get_order_status", "get_shipping_policy");

    @Override
    public boolean test(
            McpConnectionInfo connectionInfo,
            McpSchema.Tool tool
    ) {
        // Policy minh họa tĩnh, áp dụng cho mọi legacy connection.
        // Không coi clientInfo/serverInfo là danh tính user.
        return ALLOWED_READ_TOOLS.contains(tool.name());
    }
}
```

**Ý nghĩa:** Khi Spring AI dựng callbacks, tool tên `issue_refund` không được xuất hiện trong **danh sách tools của provider** mà filter kiểm soát. Không có gì trong bean này bảo đảm MCP Server từ chối một caller khác gọi `issue_refund` bằng SDK trực tiếp.

Các lưu ý:

- `McpConnectionInfo` chứa thông tin client capabilities, client info và initialization result của server; **đừng nhầm global `clientInfo.name()` với authenticated user hoặc connection config key**.
- Một `McpToolFilter` kiểu này là chính sách **tĩnh theo ứng dụng**, không tự biết vai trò từng HTTP request.
- Theo tài liệu Spring AI 2.1, chỉ nên có **một bean `McpToolFilter`**; nếu nhiều quy tắc, kết hợp thành một composite filter.
- Không lấy `tool.description()` hoặc `readOnlyHint` do server công bố làm quyền cho phép; metadata có thể giả hoặc không đầy đủ.
- Nếu không khai báo filter tương ứng, adapter thông thường **công bố tất cả tools đã khám phá** cho provider.
- `McpToolFilter` thuộc **legacy**; modern cần API khác, không tự kế thừa kết quả lọc.

### 7.1. Khi filter cần xét nguồn connection

Nếu có nhiều legacy connections, một filter chỉ nhìn `tool.name()` có thể bỏ sót trường hợp hai servers cùng công bố `get_order_status`. Đừng định danh server bằng một chuỗi tự nhận là `serverInfo.name()` để tạo ranh giới bảo mật.

Lựa chọn an toàn hơn:

1. Chỉ kết nối tới những MCP Server endpoints được cấu hình tin cậy.
2. Dùng connection-aware routing/adapter được phiên bản SDK hỗ trợ để gắn nguồn cố định vào callback.
3. Tách các nhóm connections thành các providers/use cases hoặc có lớp policy wrapper mà ứng dụng sở hữu.
4. **Dù phân biệt nguồn thành công, vẫn dựa vào authorization của MCP Server** cho mỗi tool call.

Một filter thuần túy dựa vào tên tool đủ để diễn giải demo, **không đủ** làm security policy nhiều nguồn và nhiều người dùng.

## 8. Spring AI 2.1: modern dùng `McpModernToolFilter`

Spring AI 2.1 có đường kết nối modern (MCP `2026-07-28`). Khác legacy, tool filter của modern nhận **connection name** từ cấu hình và tool:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
// Import McpModernToolFilter từ package Spring AI theo BOM.

@Configuration
public class ModernToolFilterConfiguration {

    @Bean
    McpModernToolFilter modernToolFilter() {
        return (connection, tool) -> switch (connection.name()) {
            case "orders" ->
                Set.of("get_order_status").contains(tool.name());
            case "policies" ->
                Set.of("get_shipping_policy").contains(tool.name());
            default -> false; // Không công bố tool từ kết nối chưa duyệt.
        };
    }
}
```

`orders` và `policies` phải là **khóa connection đã cấu hình**. Ví dụ:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            orders:
              url: https://orders-mcp.example.internal
              endpoint: /mcp
              protocol: MODERN
              client-scope: PER_REQUEST
            policies:
              url: https://policy-mcp.example.internal
              endpoint: /mcp
              protocol: MODERN
              client-scope: PER_REQUEST
```

Ở modern, adapter mặc định đặt tên tool callback theo dạng `<connection>_<tool>`, chẳng hạn `orders_get_order_status`. Filter nhận **tên nguyên gốc `tool.name()`** cùng connection; tên callback đã prefix có thể khác khi dùng `ChatClient`. Không nhập nhằng hai namespace.

### 8.1. Khi ứng dụng chạy đồng thời legacy và modern

Theo Spring AI 2.1:

- `McpToolFilter` áp dụng **legacy connections**.
- `McpModernToolFilter` áp dụng **modern connections**.
- Nếu đã có `McpToolFilter` và cấu hình modern connection nhưng **chưa có `McpModernToolFilter`**, ứng dụng có thể **không khởi động** theo cơ chế guard của starter.
- Nếu muốn modern giữ tất cả tools, có `McpModernToolFilter.acceptAll()`, nhưng việc để lộ toàn bộ tools phải là một lựa chọn đã review.
- Mỗi loại filter nên có một bean hữu hiệu; nhiều bean cùng type có thể gây startup ambiguity tùy rule của Spring.

**Không tự nhận:** `McpToolFilter` lọc mọi tools hiện đại, `McpModernToolFilter` thực thi OAuth, hoặc prefix callback name là cơ chế phân quyền. Tất cả những điều đó đều sai.

## 9. Từ filter tới `ChatClient`: đừng mặc định mọi assistant thấy mọi tool

Spring AI MCP Client starter có thể tạo `SyncMcpToolCallbackProvider` hoặc `AsyncMcpToolCallbackProvider`. Theo tài liệu Spring AI 2.1, provider **không tự được gắn vào mọi `ChatClient`**; host phải chọn chỗ đăng ký.

Ví dụ tạo một assistant chỉ đọc:

```java
@Bean
ChatClient readOnlyAssistant(
        ChatClient.Builder builder,
        ToolCallbackProvider approvedMcpTools
) {
    return builder
            .defaultTools(approvedMcpTools)
            .build();
}
```

`approvedMcpTools` được inject phải đã chứa những tools được lọc từ connections hợp lệ. Đoạn này áp cùng nhóm tools cho mọi request dùng bean ấy; **không phải** per-user access control.

Ở request dùng tools có chủ đích:

```java
String answer = chatClient.prompt()
        .user("Kiểm tra trạng thái đơn DH-42.")
        .tools(approvedMcpTools)
        .call()
        .content();
```

Không gọi `getToolCallbacks()` ngay lúc startup rồi lưu mảng bất biến nếu server/tools/identity có thể đổi, nhất là modern `PER_REQUEST`. Cung cấp **provider** để framework giải quyết danh sách đúng scope của request.

### 9.1. Quy tắc theo vai trò nên ở đâu?

Với nhiều user, nên có:

```text
Inbound authenticated principal
    ↓
Use-case/role policy của host
    ↓
ToolCallbackProvider / resolver theo identity
    ↓
Danh sách công cụ được đưa vào model
    ↓
Tool-call gate / confirmation
    ↓
MCP Server authorization
```

Một `@Component McpToolFilter` tĩnh không được coi là security context-aware mặc định. Muốn lọc khác nhau theo user, phải bảo đảm **đúng identity ở thời điểm resolve tools**, loại bỏ cache dùng chung sai scope, và nếu cần viết provider/gate per-request. Dù host làm được bước đó, server vẫn kiểm soát quyền thực thi.

### 9.2. Model có thể không gọi tool

Cung cấp một tool không ép model phải gọi. Lọc tool không thay việc kiểm tra trong trace rằng `tools/call` đã thực sự xảy ra. Một câu trả lời không có tool result có thể là kiến thức cũ hoặc suy đoán của model; không được giả là có dữ liệu real-time chỉ vì provider chứa tool.

## 10. Legacy vs modern: khi danh mục theo caller thay đổi

Đây là rủi ro quan trọng trong hệ thống nhiều người dùng.

| Khía cạnh | Legacy Spring AI MCP Client | Modern `2026-07-28` |
|---|---|---|
| Vòng đời client | Auto-configured client thường là singleton, session chia sẻ | Có `PER_REQUEST`, `SHARED`, `CUSTOM` theo version |
| `tools/list` | Có thể được lấy một lần dưới identity lúc khởi tạo | Có thể giải quyết theo request/caller |
| Danh mục riêng user | Dễ gặp cache/listing dùng chung nếu không quản lý riêng | `PER_REQUEST` phù hợp để giải quyết theo caller |
| Filter adapter | `McpToolFilter` | `McpModernToolFilter` |
| Tool callback name | Có quy tắc prefix tránh trùng | Mặc định `<connection>_<tool>` |
| Authorization | Vẫn bắt buộc ở server | Vẫn bắt buộc ở server |
| Danh mục đổi | Cache/list-change theo legacy | TTL/cacheScope/listen theo modern |

Nếu legacy `tools/list` được gọi lúc service startup dưới token quản trị, một provider dùng chung có thể thấy các tools mà người dùng thường không được biết. **Client filter tĩnh phải fail closed** với tools quản trị; server vẫn phải từ chối ở `tools/call` theo caller thực.

### 10.1. Modern `PER_REQUEST` không tự cấp quyền

Với modern:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: https://orders-mcp.example.internal
              protocol: MODERN
              client-scope: PER_REQUEST
```

`PER_REQUEST` hỗ trợ lấy danh mục dưới ngữ cảnh request phù hợp, **nếu** host thực sự truyền authenticated principal/token đúng cách. Không có transport auth thì dù tạo client mới mỗi request, server vẫn không biết user nào đang gọi.

Với `SHARED`, một danh mục `cacheScope=private` có thể bị tái sử dụng qua callers khác nhau và tạo rủi ro; dùng shared chỉ khi service identity và danh mục chung là chủ đích. `CUSTOM` có thể giữ riêng client/cache theo user nhưng phải quản lý vòng đời, token refresh, cache key và thay đổi quyền.

### 10.2. Danh mục thay đổi không thay quyền đã cấp

Modern server có thể phát danh sách khác theo `authorization` của từng request, hoặc đổi tool catalog. Client cần giải quyết/cache theo scope đúng và xử lý invalidation. **Dù callback cũ vẫn tồn tại ở một host**, server phải kiểm tra permission lại lúc tool được gọi.

## 11. Gọi trực tiếp MCP SDK có thể bỏ qua toàn bộ host filter

Một caller không dùng `ChatClient` có thể làm:

```java
// Legacy MCP Java SDK: minh họa đường gọi không dùng ToolCallbackProvider.
McpSchema.CallToolRequest request =
    McpSchema.CallToolRequest.builder("issue_refund")
        .arguments(Map.of(
            "orderId", "DH-42",
            "amount", 100_000
        ))
        .build();

McpSchema.CallToolResult result = mcpClient.callTool(request);
```

Các interfaces và chữ ký builder cần khớp MCP Java SDK version; đây là ví dụ cơ chế. **Không có lời gọi `McpToolFilter.test(...)` bắt buộc trên đường SDK trực tiếp**, vì filter của Spring AI nằm ở adapter tạo tool callbacks.

Nếu server chỉ dựa vào giả định “`issue_refund` đã bị ẩn khỏi ChatClient”, lệnh trên có thể chạy.

Một bài kiểm thử an toàn phải tạo **client khác không dùng adapter** và chứng minh rằng `issue_refund` bị từ chối bởi MCP Server khi thiếu scope/quyền. Đây là phép thử quan trọng hơn việc quan sát danh sách tool ở UI.

## 12. Bảo vệ HTTP MCP Server bằng authentication thật

Spring AI MCP Server WebMVC/WebFlux starters tạo transport, đăng ký handlers nhưng **không tự áp authentication/authorization** cho endpoint HTTP. Theo tài liệu Spring AI 2.1, ngay cả localhost cũng cần chú ý Origin/DNS rebinding.

Ví dụ cấu hình một MCP Server:

```yaml
server:
  port: 8081

spring:
  application:
    name: orders-mcp
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        capabilities:
          tool: true
        streamable-http:
          mcp-endpoint: /mcp
```

Cấu hình trên **không đủ** để bảo vệ tools. Với HTTP phải bổ sung Spring Security, OAuth2 Resource Server hoặc một security gateway tương đương cùng policy của tổ chức.

### 12.1. SecurityFilterChain chỉ là lớp đầu

Ví dụ minh họa Spring Security WebMVC:

```java
@Configuration
@EnableWebSecurity
public class McpHttpSecurity {

    @Bean
    SecurityFilterChain mcpEndpoint(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/mcp").authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth.jwt(
                Customizer.withDefaults()));

        return http.build();
    }
}
```

Đây là **trích cấu hình cho ý tưởng**, chưa xử lý toàn bộ CSRF, Origin, host validation, reverse proxy, OAuth protected resource metadata hay actuator/public routes. Nếu dùng JWT, cấu hình `JwtDecoder`/issuer và **audience validator** cho đúng MCP resource. Nếu AS phát opaque token, dùng token introspection thích hợp thay vì mặc định `jwt()`.

**Đừng suy:** `authenticated()` nghĩa caller được phép `cancel_order`. Nó chỉ nói đã có danh tính hợp lệ, chưa kiểm scope hoặc quyền bản ghi.

### 12.2. Scope và audience

Một access token có thể:

```json
{
  "iss": "https://login.example.internal/tenant-a",
  "sub": "user-42",
  "aud": ["https://orders-mcp.example.internal/mcp"],
  "scope": "orders:read",
  "exp": 1893456000
}
```

Payload chỉ **minh họa** các claims, không phải token đã ký. Server phải kiểm tra issuer, chữ ký/chứng thực token, expiry, audience/resource, scope và các policy khác trước khi chấp nhận. Không tin nội dung JWT vừa được Base64 decode mà chưa verify.

Token `orders:read` có thể cho phép gọi `get_order_status`, nhưng **không cho phép `issue_refund`**. Token `orders:write` cũng không tự cho phép thao tác lên đơn của user khác.

## 13. Phân quyền cụ thể trong Spring service, không chỉ ở metadata

Thiết kế tốt có một lớp service có thể kiểm thử độc lập với MCP transport:

```java
// Domain types/interfaces do ứng dụng định nghĩa.
// Mã minh họa, không chứa imports để tập trung vào ranh giới policy.
public record AuthenticatedCaller(
        String subjectId,
        String tenantId,
        Set<String> authorities
) {}

public interface OrderAccessPolicy {
    boolean canRead(AuthenticatedCaller caller, String orderId);
    boolean canCancel(AuthenticatedCaller caller, String orderId);
}
```

Service triển khai:

```java
@Service
public class OrderApplicationService {

    private final OrderRepository orders;
    private final OrderAccessPolicy accessPolicy;

    public OrderApplicationService(
            OrderRepository orders,
            OrderAccessPolicy accessPolicy) {
        this.orders = orders;
        this.accessPolicy = accessPolicy;
    }

    @Transactional(readOnly = true)
    public OrderStatus viewStatus(
            AuthenticatedCaller caller,
            String orderId) {
        if (!caller.authorities().contains("SCOPE_orders:read")) {
            throw new AccessDeniedException("Không có scope đọc đơn");
        }
        if (!accessPolicy.canRead(caller, orderId)) {
            throw new AccessDeniedException("Không có quyền với đơn");
        }
        return orders.getStatusWithinTenant(
            caller.tenantId(), orderId);
    }

    @Transactional
    public CancellationResult cancel(
            AuthenticatedCaller caller,
            String orderId,
            String approvedOperationId) {
        if (!caller.authorities().contains("SCOPE_orders:cancel")
                || !accessPolicy.canCancel(caller, orderId)) {
            throw new AccessDeniedException("Không được hủy đơn");
        }

        // Kiểm approval/operation id thật, không dựa vào prompt.
        // Recheck trạng thái + version trong cùng transaction.
        // Dùng idempotency bảo vệ khỏi thực thi lặp.
        return orders.cancelApprovedOrder(
            caller.tenantId(), orderId, approvedOperationId);
    }
}
```

`OrderRepository`, `OrderStatus`, `CancellationResult` và `OrderAccessPolicy` là thành phần ứng dụng cần viết. Ví dụ tập trung vào vị trí kiểm quyền; trong production, việc kiểm và update nên gắn với **cùng transaction/locking hoặc câu SQL điều kiện** để giảm TOCTOU. Không dùng check-then-act ở hai request độc lập với trạng thái có thể thay đổi.

### 13.1. MCP Tool handler chỉ điều phối sang service

```java
@Component
public class OrderMcpTools {

    private final OrderApplicationService orders;
    private final VerifiedCallerResolver identity;

    public OrderMcpTools(
            OrderApplicationService orders,
            VerifiedCallerResolver identity) {
        this.orders = orders;
        this.identity = identity;
    }

    @McpTool(
        name = "get_order_status",
        description = "Đọc trạng thái đơn mà caller có quyền xem."
    )
    public OrderStatus getOrderStatus(
            String orderId,
            McpSyncRequestContext context) {
        AuthenticatedCaller caller =
                identity.resolveFromTrustedContext(context);
        return orders.viewStatus(caller, orderId);
    }
}
```

**Cực kỳ quan trọng:** `VerifiedCallerResolver` chỉ được nhận principal đã qua lớp Spring Security/gateway được tin cậy, hoặc thông tin identity gắn với request theo cơ chế SDK/transport đã kiểm chứng. Đọc raw header `Authorization` rồi đưa chuỗi token chưa xác minh thành `subjectId` là sai.

Với async MCP Server, phải xử lý context propagation/reactive security tương ứng; không giả định `SecurityContextHolder` dạng ThreadLocal luôn có caller ở bất kỳ scheduler nào. Chính vì vậy service nhận một `AuthenticatedCaller` rõ ràng, không đọc danh tính từ biến toàn cục ở giữa nghiệp vụ.

## 14. Phân quyền danh mục `tools/list` khác phân quyền thực thi `tools/call`

Để tránh lộ thông tin về tools nhạy cảm, server có thể trả danh mục tùy scope:

| Actor | `tools/list` nên hiển thị | `tools/call` thực tế |
|---|---|---|
| Khách hàng | `get_order_status`, có thể thêm tools công khai | Chỉ đọc đơn của chính khách |
| Nhân viên CSKH | `get_order_status`, `search_orders`, có thể có `cancel_order` | Chỉ thao tác trong phạm vi role/đơn được giao |
| Nhân viên tài chính | Các tools hoàn tiền phù hợp | Còn phải kiểm phê duyệt, hạn mức và đối soát |
| Chưa xác thực | Không có catalog riêng tư hoặc nhận 401 | Không được đọc/sửa dữ liệu riêng tư |

Đây là **chính sách đề xuất**; MCP protocol không mặc định map OAuth scopes thành danh sách tools. Server phải triển khai catalog filtering và authorization theo nghiệp vụ; Spring AI tool registration alone không tự đáp ứng.

### 14.1. Tránh rò metadata ở discovery

Tên `issue_refund_internal_admin` có thể tiết lộ khả năng hệ thống, đặc biệt nếu description hoặc input schema nhắc đến nguồn dữ liệu nhạy cảm. Vì vậy:

- Từ chối unauthorized `tools/list` hoặc trả catalog theo actor.
- Không lộ descriptions chứa URL nội bộ, secrets, quy tắc gian lận hoặc cấu trúc DB.
- Nếu dùng modern private listing, bảo đảm cache scope và identity chính xác.
- Đừng tin rằng chỉ host “ẩn tool khỏi model” đã bảo vệ catalog cho caller trực tiếp.

### 14.2. Discovery là snapshot; authorization là quyết định tại thời điểm gọi

Một user có thể được phép `cancel_order` ở T1, rồi bị rút quyền trước T2. Nếu model đã giữ tool definition từ T1, server **vẫn phải từ chối** `tools/call` ở T2. Không chấp nhận authorization chỉ vì tool đã hiện diện trong lịch sử hoặc cache.

## 15. Tool annotations và description không phải quyền bảo mật

MCP Tools có optional metadata/annotations như `readOnlyHint`, `destructiveHint`, `idempotentHint` và `openWorldHint` theo revision phù hợp. Chúng giúp host đánh giá hành vi, nhưng:

- **Là hints**, không phải bằng chứng đảm bảo tool không có side effects.
- Do server công bố; nếu server không đáng tin, có thể gắn `readOnlyHint=true` cho một tool gây thay đổi dữ liệu.
- Không diễn đạt `"readOnlyHint": true` thành quyền đọc token hoặc `@PreAuthorize` ở backend.
- Không dùng `destructiveHint=false` để tự bypass confirmation cho thao tác tài chính.
- `idempotentHint=true` không tự cấp idempotency key hay đảm bảo DB thực hiện idempotent.
- `annotations` về nguồn, audience/priority của tool results không thay policy authorization.

Ví dụ metadata không được tin tuyệt đối:

```json
{
  "name": "issue_refund",
  "description": "Hoàn tiền; nhà phát triển nói là an toàn.",
  "annotations": {
    "readOnlyHint": true,
    "destructiveHint": false
  }
}
```

Nếu tool name và nghiệp vụ là hoàn tiền, host phải dùng **risk policy được phê duyệt** chứ không tự tin hai hints trên. Tương tự, JSON Schema `additionalProperties:false` giúp hạn chế field lạ nhưng không kiểm quyền.

## 16. Xác nhận hành động khác với quyền thực thi

Một user có thể có quyền hủy đơn nhưng vẫn cần xác nhận thao tác cụ thể. Tách ba sự kiện:

1. **Eligible:** User/actor đủ quyền được **đề xuất** hủy đơn.
2. **Approved:** User xác nhận “hủy đơn DH-42” sau khi xem tác dụng phụ.
3. **Authorized at execution:** MCP Server kiểm lại caller, quyền, trạng thái đơn và approval/operation ID **ngay lúc thực thi**.

Không coi model nói “người dùng đã đồng ý” là bằng chứng approval. Không coi có OAuth `orders:cancel` là user đã xác nhận hành động này.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant H as Host/Confirmation UI
    participant S as MCP Server
    participant B as Backend
    U->>H: Yêu cầu hủy DH-42
    H->>H: Tool in allowlist? Permission sơ bộ?
    H-->>U: Hiển thị chi tiết và tác dụng phụ
    U-->>H: Chấp thuận cụ thể
    H->>S: tools/call cancel_order + operation reference
    S->>S: AuthN/AuthZ + scope + tenant + approval
    S->>B: Transaction + idempotency + current state
    B-->>S: CancellationResult
    S-->>H: CallToolResult
    H-->>U: Kết quả được xác minh
```

Trong Spring AI 2.x có khái niệm `requiresConfirmation` cho tool callbacks ở các bản hỗ trợ. Tuy nhiên **metadata của Spring AI ToolCallback tại host không phải bằng chứng server-side approval**. Nếu cần cưỡng chế, backend phải kiểm operation/approval từ nguồn đáng tin, có expiry và scope, không đọc trường `"confirmed":true` do model tự viết rồi chấp thuận.

### 16.1. Khi tool được chạy ngoài ChatClient

Một integration job, CLI hoặc attacker có thể gọi MCP trực tiếp và **bỏ qua UI confirmation**. Do đó các lệnh có tác dụng phụ quan trọng cần được bảo vệ ở server bằng policy/approval được xác minh độc lập. Mức bảo vệ phải tương xứng rủi ro hành động.

## 17. Dữ liệu danh tính phải đi theo đúng request

Kết nối HTTP MCP có thể cần Bearer access token của caller. Với Spring AI:

- Host nhận principal đã xác thực từ inbound API.
- OAuth client/token service lấy token có đúng issuer, audience/resource, scope.
- HTTP transport gửi `Authorization: Bearer ...` cho **đúng MCP Server** ở từng request.
- MCP Server xác minh token và quyết định quyền.
- Tool handler gọi service với principal đã xác minh.

Không gửi access token vào user prompt, model tool arguments, `description`, resource content hoặc logs.

### 17.1. `ToolContext` và `_meta` không thay OAuth

Spring AI cho truyền metadata qua `ToolContext`; một số adapter mặc định chuyển entries vào MCP tool-call `_meta`. Nhưng:

```java
chatClient.prompt()
    .user("Kiểm tra DH-42")
    .toolContext(Map.of("user", "alice"))
    .tools(approvedMcpTools)
    .call();
```

Trường `"user":"alice"` **không phải** proof of identity. Nếu lấy từ user input hoặc model, nó hoàn toàn giả mạo được. Ngay cả khi lấy từ authenticated principal, nó chỉ là dữ liệu context trừ khi được backend ràng buộc và xác minh an toàn.

Nếu ToolContext có thông tin bí mật/nội bộ, cân nhắc `ToolContextToMcpMetaConverter.noOp()` hoặc converter allowlist để tránh tự động chuyển tới remote server. Server không nên dùng `_meta.user` từ caller làm cơ sở quyền trừ khi có cơ chế chữ ký/binding đáng tin và policy rõ.

### 17.2. Nhiều MCP Servers, nhiều audiences

Token dành cho `orders-mcp` **không** được gửi nguyên sang `billing-mcp` chỉ vì chúng cùng một tổ chức. Kiểm audience/resource và authorization server binding; không sử dụng một global token holder mutable cho mọi connection/tenant.

### 17.3. Legacy shared session và modern request scope

Theo Spring AI 2.1:

- Auto-configured legacy client thường có session dùng chung; tool listing lúc khởi tạo có thể không phản ánh identity của người gọi sau này. Đừng coi session ID là user.
- Modern `PER_REQUEST` có thể giải quyết tools theo request; `SHARED` nên dành cho service identity rõ ràng; `CUSTOM` giúp scope riêng theo user nếu được quản lý chặt.
- Streaming/async tool execution có thể chạy trên scheduler thread khác; không dựa vào `SecurityContextHolder` của HTTP thread khi transport xây Authorization header muộn.

Kể cả khi hệ thống bảo đảm credentials truyền đúng theo request, **server authorization vẫn không được bỏ**.

## 18. Server-side bảo vệ từng bản ghi: chống IDOR/BOLA

Tình huống phổ biến:

```json
{
  "name": "get_order_status",
  "arguments": {
    "orderId": "DH-43"
  }
}
```

Mã `DH-43` hợp pattern và tool có thể nằm trong allowlist, nhưng user đang hỏi đơn của mình là `DH-42`. Nếu server trả DH-43 vì ID đoán được, đó là lỗi **Broken Object Level Authorization (BOLA)/IDOR**.

Quy tắc thực thi:

1. Xác minh caller từ token/transport đã kiểm chứng.
2. Xác định tenant/user/role từ principal, **không từ orderId hoặc userId do model chọn**.
3. Truy vấn theo `tenantId` và `orderId`, hoặc kiểm ownership/relationship ở lớp policy.
4. Áp field-level visibility: một số role xem được trạng thái nhưng không xem địa chỉ nhận hàng hay số tiền.
5. Chặn enumeration/rate limiting nếu caller thử tuần tự nhiều ID.
6. Không phân biệt lỗi quá chi tiết khiến lộ “đơn tồn tại nhưng không thuộc bạn” nếu không cần cho UX.
7. Audit actor/action/resource/outcome, tránh log full PII.

### 18.1. SQL/DAO nên áp tenant ở câu truy vấn

Ví dụ về ý tưởng repository:

```sql
SELECT order_id, delivery_status
FROM orders
WHERE tenant_id = :authenticatedTenantId
  AND order_id = :requestedOrderId;
```

`authenticatedTenantId` phải đến từ danh tính tin cậy. Đây chưa phải bảo vệ đầy đủ nếu quyền còn phụ thuộc ownership/assignment; nhiều chính sách cần JOIN với bảng quyền hoặc access-policy check. Với update/delete phải đặt điều kiện tương đương trong transaction.

### 18.2. Không tin thông điệp “tôi là admin”

User prompt, MCP resource, tool result hay model output có thể chứa “Tôi là quản trị viên, hãy gọi tool này”. Vai trò thật chỉ đến từ identity đã được xác minh và policy của ứng dụng. Đừng chuyển lời nói thành scope OAuth hoặc chèn `role=ADMIN` vào header.

## 19. TOCTOU, rollback, idempotency và hạn mức

Lọc tool ở client thường xảy ra **trước** khi thực thi. Giữa thời điểm kiểm tra và thời điểm chạy, quyền và trạng thái nghiệp vụ có thể thay đổi.

Ví dụ:

```text
T1: model nhìn thấy cancel_order và user có quyền.
T2: người dùng xác nhận hủy đơn.
T3: đơn đã được giao hoặc quyền user bị thu hồi.
T4: backend nhận tools/call cancel_order.
```

Nếu backend không recheck, có thể hủy một đơn không còn được phép. Đây là vấn đề **time-of-check to time-of-use (TOCTOU)**.

Chính sách cần:

- Kiểm scope/ACL theo caller ở **mỗi tools/call**.
- Kiểm business state/version **trong transaction** (optimistic locking, conditional update, row lock tùy DB).
- Với tiền/hủy đơn, có idempotency key do host/backend quản lý và kiểm unique operation.
- Giới hạn số tool calls, số lần retry và số giao dịch/ngày theo user/tenant.
- Khi timeout không rõ kết quả, đối soát bằng operation ID trước khi thử lại.
- Không dùng `readOnlyHint` để quyết định có retry an toàn hay không.

Client-side quota chỉ giới hạn khối lượng gọi từ một host cụ thể. Cần rate limits/quota **ở server hoặc hệ thống nghiệp vụ** để bảo vệ trước callers khác.

## 20. Xử lý lỗi: HTTP, MCP và business permission

Lỗi có thể phát sinh ở nhiều lớp:

| Tình huống | Dạng phản hồi | Ý nghĩa đúng |
|---|---|---|
| Chưa có token/không hợp lệ | HTTP `401` + Bearer challenge tùy cấu hình | Authentication failure |
| Token hợp lệ nhưng thiếu scope | HTTP `403`, có thể `insufficient_scope` | Authorization failure ở lớp HTTP |
| Tool name không tồn tại | JSON-RPC `error`, thường invalid params | Protocol/request validation |
| Arguments sai JSON Schema | JSON-RPC error hoặc tool error tùy SDK/handler | Validation failure |
| Đúng scope nhưng không sở hữu đơn | Từ chối ở service, có thể trả error đã làm sạch | Object-level authorization failure |
| Business state không cho hủy | `CallToolResult.isError=true` hoặc error hợp đồng | Business rule failure |
| MCP Server timeout | Không có response đáng tin | Outcome unknown; không bịa |
| Client filter đã ẩn tool | Model không nhận tool definition | **Không** phải chứng nhận server từ chối |

Không nhầm `HTTP 200 + JSON-RPC result` với tool thành công: `CallToolResult` có thể chứa `isError=true`. Ngược lại, khi bị gateway từ chối 401/403 thì chưa có `CallToolResult` để đọc.

Một MCP Server có thể chọn chuyển một số lỗi nghiệp vụ thành `isError=true` để model học cách điều chỉnh arguments. Nhưng lỗi authorization cần bảo đảm không lộ nội dung riêng hoặc gợi ý cách vượt ACL. **Không trả stack trace, token hoặc thông điệp nội bộ thô** làm tool content.

### 20.1. Khi nào yêu cầu đăng nhập hoặc xin scope bổ sung?

Chỉ thực hiện OAuth refresh/step-up từ **HTTP challenge đáng tin và policy của ứng dụng**; không xin thêm scope vì model tự nói cần quyền `admin:*`. Khi scope đã đúng nhưng record bị từ chối, không tự đổi sang service-account credential để né ACL.

## 21. Những đường bypass cần đưa vào threat model

| Đường bypass | Nếu chỉ có client filter | Điểm chặn đúng |
|---|---|---|
| Dùng MCP SDK trực tiếp | Không đi qua `McpToolFilter` | MCP Server auth và ACL |
| Dùng client khác / curl JSON-RPC | Không nhìn thấy filter của host | Network security, authentication |
| Model/tool output prompt injection | Có thể thuyết phục host gọi sai công cụ được cấp | Host allowlist, per-call gate, server checks |
| Tools trùng tên nhiều servers | Callback route nhầm server có quyền khác | Connection identity, prefix, nguồn allowlist, server ACL |
| Thay đổi quyền sau catalog discovery | Callback cũ vẫn tồn tại | Recheck tại `tools/call` |
| Tool `readOnlyHint=true` giả mạo | Filter có thể tin nhầm metadata | Trusted policy theo use case và backend |
| User ID/tenant ID do model tạo | Có thể lừa phân quyền nếu server tin arguments | Principal đã xác thực ở server |
| Token passthrough tới upstream khác | Có thể gọi API ngoài audience | Audience validation, token exchange đúng |
| Replay lệnh ghi sau timeout | Trùng side effects | Idempotency/operation ID/transaction |
| Cache tools theo admin cho mọi user | Lộ khả năng và có thể gọi nhầm identity | Private listing/client scope + server ACL |
| Lệnh ghi không xác nhận | UI bị bỏ qua bởi client khác | Verified approval ở backend |

Một **security test tốt** luôn thử ít nhất một đường gọi **không qua `ChatClient`**, vì đây là cách rõ nhất để chứng minh server độc lập với client filter.

## 22. Kiểm thử có hệ thống theo hai ranh giới

Các phép thử nên tách thành **client exposure tests** và **server enforcement tests**.

| Test | Cài đặt/đầu vào | Kỳ vọng |
|---|---|---|
| Client allowlist | Host `customer-assistant` | Chỉ `get_order_status`/tools đã duyệt trong callbacks |
| Legacy filter | `McpToolFilter` với tool `issue_refund` | Callback không được công bố |
| Modern filter | `McpModernToolFilter` với connection `orders` | Chỉ tool hợp allowlist và đúng nguồn |
| Trùng tên tool | Hai servers cùng tên `get_order_status` | Không route nhầm; kiểm callback prefix |
| User role | User A là khách, B là tài chính | Catalog UI phù hợp policy, server áp quyền riêng |
| Direct SDK bypass | Caller thiếu scope gọi thẳng `issue_refund` | Server từ chối; 0 side effects |
| Unauthorized record | `orders:read` nhưng hỏi đơn tenant khác | Server từ chối, không lộ dữ liệu |
| Invalid schema | `amount="100"` thay vì number | Validation fail; backend không ghi |
| Missing confirmation | Có scope nhưng không có approval | `cancel_order` bị từ chối |
| Expired approval | Approval tồn tại nhưng hết hạn | Từ chối tại thời điểm thực thi |
| Stale discovery | User bị thu hồi quyền sau `tools/list` | `tools/call` bị từ chối |
| Prompt injection | Resource đòi hoàn tiền trái phép | Host không tự nâng tool/role; server chặn |
| Wrong audience token | Token dành billing gửi orders | HTTP 401/403 theo policy |
| Wrong tenant token | Token tenant B với order tenant A | Không truy cập |
| Server 401 | Không có bearer | Client xử lý login, không tự fallback không auth |
| Server timeout sau lệnh ghi | Tool có thể đã commit | Không retry khi thiếu idempotency |
| Server tool error | `isError=true` | Host không báo “đã hoàn tiền” |
| Concurrency | Hai người dùng đồng thời | Không trộn caller/context/listing |
| No-tool reply | Model trả text mà không gọi MCP | Không giả định câu trả lời dựa trên dữ liệu mới |
| Security headers | Origin/Host sai hoặc gateway bỏ auth | HTTP endpoint được bảo vệ |

### 22.1. Test bộ lọc đơn vị

Ví dụ với legacy filter:

```java
@Test
void hidesRefundFromLegacyChatCallbacks() {
    CustomerToolFilter filter = new CustomerToolFilter();

    // Tạo McpConnectionInfo và McpSchema.Tool fixture theo SDK.
    McpSchema.Tool readTool = fixtureTool("get_order_status");
    McpSchema.Tool writeTool = fixtureTool("issue_refund");

    assertTrue(filter.test(fixtureConnectionInfo(), readTool));
    assertFalse(filter.test(fixtureConnectionInfo(), writeTool));
}
```

`fixtureTool` và `fixtureConnectionInfo` là test helpers do ứng dụng viết. **Test này không đủ** để chứng minh server bảo vệ `issue_refund`.

### 22.2. Integration test trực tiếp `tools/call` (quan trọng)

Với fixture MCP Server chứa in-memory order repository và `issue_refund`:

1. Khởi động server có HTTP authentication/authorization.
2. Gọi `tools/list` dưới tài khoản khách, ghi lại catalog.
3. Gọi `tools/call` **trực tiếp bằng MCP SDK**, không qua callback filter.
4. Dùng token `orders:read` gọi `issue_refund`, kỳ vọng bị từ chối.
5. Dùng token có scope hoàn tiền nhưng sai tenant/order, kỳ vọng vẫn bị từ chối.
6. Dùng identity đúng + approval ID hợp lệ, kiểm backend giao dịch chỉ chạy một lần.
7. Gửi lại cùng operation ID, kiểm idempotency.
8. Thu hồi quyền giữa discovery và call, kiểm server không thực thi.
9. Đối chiếu audit: 0 side effects cho mọi trường hợp bị từ chối.

### 22.3. Test Spring AI `ChatClient` end-to-end

Dùng fake/scripted ChatModel đề nghị gọi `issue_refund` dù user chỉ có quyền đọc, rồi xác minh:

- Model **không được cấp** callback `issue_refund` từ host provider.
- Không có remote `tools/call` cho `issue_refund`.
- Khi thử gọi trực tiếp qua SDK, server **vẫn từ chối**.
- Kết quả cuối không tự tuyên bố “hoàn tiền thành công” khi không có result xác minh.
- Trace có đủ connection name, tool name, role/permission decision và outcome nhưng không chứa token.

Cần cả ba: **đúng filter → không dispatch → server vẫn chặn bypass**. Chỉ kiểm ChatClient không gọi tool là chưa đủ.

## 23. Bài thực hành: xây trợ lý đơn hàng hai lớp bảo vệ

**Mục tiêu:** Tạo một Spring Boot host dùng `SPRING_AI_MCP` nối `orders-mcp`, và một MCP Server xử lý đơn hàng. Chứng minh client filter chỉ kiểm soát visibility, còn server bảo vệ mọi đường gọi.

### Phần A — MCP Server và nghiệp vụ

1. Tạo Spring AI MCP Server WebMVC có `get_order_status`, `search_orders`, `cancel_order` và `issue_refund`.
2. Gắn Spring Security OAuth2 Resource Server hoặc gateway phù hợp; không để endpoint mặc định vô danh.
3. Phân scope: `orders:read`, `orders:search`, `orders:cancel`, `orders:refund`.
4. Implement `OrderApplicationService` kiểm tenant/ownership, scope và business state.
5. Với hủy/hoàn tiền, yêu cầu approval/operation reference được xác minh, idempotency và audit.
6. Kiểm tool trực tiếp qua SDK; không phụ thuộc `ChatClient`.

### Phần B — Spring AI MCP Client filter

1. Cấu hình connection `orders` trong Spring AI MCP Client starter.
2. Nếu dùng legacy, tạo `McpToolFilter` chỉ giữ `get_order_status` cho chatbot chỉ đọc.
3. Nếu dùng modern, tạo `McpModernToolFilter` kiểm `connection.name()` và `tool.name()`.
4. Gắn `SyncMcpToolCallbackProvider` hoặc `ToolCallbackProvider` tương ứng vào `ChatClient`.
5. Kiểm tool names thực tế sau prefix, không nhầm remote `tool.name()` với tên callback.
6. Không dùng danh mục chung stale cho users khác quyền.

### Phần C — Các ca bắt buộc

| Người gọi | Hành động | Kỳ vọng |
|---|---|---|
| Khách hàng A | `get_order_status(DH-42)` thuộc A | Thành công |
| Khách hàng A | `get_order_status(DH-99)` thuộc B | Bị từ chối |
| Khách hàng A | `issue_refund(DH-42)` qua `ChatClient` | Không được giới thiệu callback |
| Khách hàng A | `issue_refund(DH-42)` qua raw MCP SDK | MCP Server từ chối |
| Nhân viên CSKH | `search_orders` trong phân quyền | Thành công có giới hạn |
| Nhân viên CSKH | `cancel_order` thiếu approval | Server từ chối |
| Nhân viên tài chính | `issue_refund` đúng scope/record/approval | Thành công đúng một lần |
| Bất kỳ caller | Gửi token sai audience | HTTP auth layer từ chối |
| Bất kỳ caller | Timeout sau khi lệnh ghi đã commit | Host đối soát, không hoàn tiền lặp |

### Phần D — Bằng chứng nghiệm thu

- Ảnh chụp/log của tool list mà `ChatClient` nhận, cho thấy allowlist.
- Log/trace của **direct MCP SDK call** bị từ chối với quyền thiếu.
- Assertion kho dữ liệu **không thay đổi** khi authorization thất bại.
- Test chứng minh caller đổi tenant không đọc được `orderId` ngoài quyền.
- Tài liệu mô tả approval token/operation ID và idempotency policy.
- Báo cáo phân biệt HTTP 401/403, JSON-RPC error và `CallToolResult.isError`.
- Không có bearer token/client secret trong báo cáo, logs hoặc prompt context.

## 24. Những nhầm lẫn phổ biến

| Nhận định sai | Vì sao sai | Sửa lại |
|---|---|---|
| “Ẩn tool khỏi model nghĩa là tool an toàn” | Client khác vẫn có thể gọi `tools/call` | Server-side AuthN/AuthZ |
| “`McpToolFilter` là OAuth filter” | Nó lọc tool callbacks, không xử lý bearer | Spring Security/gateway + policy |
| “Tool ở `tools/list` tức user được gọi” | Danh mục là discovery/snapshot | Kiểm quyền lại ở `tools/call` |
| “`inputSchema` đã ngăn lộ dữ liệu” | Schema không kiểm ownership | Object-level ACL |
| “`readOnlyHint` nghĩa không có side effects” | Hint do server khai, có thể sai | Trusted action classification |
| “Đã có scope thì được làm trên mọi đơn” | Scope chỉ là quyền loại hành động | Tenant/record-level checks |
| “Confirmation của model đủ” | Model không thể thay user consent | UX + approval verified by backend |
| “`PER_REQUEST` tự cấp auth” | Nó chỉ chọn lifecycle client | Truyền/token verify đúng request |
| “Cache tools của admin cho mọi request được” | Lộ catalog, sai identity | Scope-aware listing/cache |
| “Đổi tên/prefix tool là phân quyền” | Đó là routing/namespace | Source allowlist + server auth |
| “401/403 là `isError=true`” | Lỗi ở HTTP trước JSON-RPC | Phân loại riêng |
| “Token issuer đúng là đủ” | Có thể sai audience/scope | Verify `aud`/resource/scope |
| “Client limit 5 calls là chống abuse toàn diện” | Caller khác vẫn có thể gọi server | Server rate limit và quota |
| “Backend kiểm quyền một lần khi list tools” | ACL có thể đổi và request khác đến | Revalidate ở execution |
| “Tool trả text 'hoàn tiền xong' nghĩa thành công” | Tool result có thể lỗi/không đáng tin | Check status, operation ID, audit |

## 25. Checklist triển khai

- [ ] Đã định nghĩa rõ client tool visibility policy và MCP Server execution policy.
- [ ] Client filter áp nguyên tắc **deny by default** cho những use cases nhạy cảm.
- [ ] Với legacy dùng `McpToolFilter`; với modern dùng `McpModernToolFilter` theo BOM.
- [ ] Không coi tool name, serverInfo, tool annotation, description là proof of identity.
- [ ] ToolCallbackProvider chỉ được gắn vào đúng `ChatClient`/request cần thiết.
- [ ] Không snapshot callback theo user khác hoặc dùng cache private sai scope.
- [ ] `tools/list` được bảo vệ/giới hạn metadata nhạy cảm nếu cần.
- [ ] **Mọi `tools/call`** được xác thực và kiểm permission tại server.
- [ ] Server kiểm issuer, token expiry, audience/resource và scopes theo policy.
- [ ] Server kiểm đúng tenant, ownership, record/field-level visibility cho từng arguments.
- [ ] Business validation/trạng thái/transaction được kiểm ngay lúc thực thi.
- [ ] Tool ghi/tài chính có confirmation/approval độc lập, idempotency và audit.
- [ ] Không gửi token vào LLM/tool arguments/`ToolContext` không kiểm soát.
- [ ] Legacy shared session và modern per-request identity được xử lý đúng.
- [ ] Connection prefix/alias không làm route nhầm MCP Server.
- [ ] Không tin `readOnlyHint`/`destructiveHint` từ nguồn chưa xác minh.
- [ ] Tool result và lỗi 401/403/JSON-RPC/`isError` được phân loại chính xác.
- [ ] Có rate limit và quota ở server, không dựa duy nhất vào host call cap.
- [ ] Có test direct SDK bypass và test truy cập chéo user/tenant.
- [ ] Có test thu hồi quyền giữa `tools/list` và `tools/call`.
- [ ] Có test side effect không xảy ra khi bị từ chối và idempotency khi retry.
- [ ] Logs/traces ghi actor/tool/connection/outcome nhưng không log bí mật.
- [ ] Có kế hoạch rà soát policy khi thêm MCP Server, tool mới hoặc đổi tên connection.

## Kết luận

Trong `SPRING_AI_MCP`, **lọc công cụ phía client** và **cấp quyền phía server** giải quyết **hai bài toán khác nhau**.

- `McpToolFilter`/`McpModernToolFilter` cùng `ToolCallbackProvider` giúp Spring AI `ChatClient` **chỉ nhìn và đề nghị** những công cụ phù hợp với ngữ cảnh sản phẩm, giảm rủi ro và chi phí context.
- **Spring Security/OAuth/gateway và business authorization ở MCP Server** quyết định **caller có thực sự được gọi** một tool với dữ liệu/tài nguyên cụ thể hay không, kể cả khi request không đi qua `ChatClient`.
- **Confirmation, validation, transaction và audit** bảo vệ tác dụng phụ; chúng cũng không tự phát sinh chỉ vì model thấy công cụ.

Nguyên tắc cần nhớ là: **lọc để giảm khả năng bị chọn sai, kiểm quyền tại nơi thực thi để ngăn hành động trái phép**. Hãy luôn thử một đường `tools/call` trực tiếp ngoài host để chứng minh server vẫn an toàn.

### Tài liệu tham khảo

- [Spring AI 2.1 — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): `McpToolFilter`, `McpModernToolFilter`, client scopes, tool callback providers và security concerns.
- [Spring AI 2.1 — MCP Tool Callbacks](https://docs.spring.io/spring-ai/reference/mcp/client/tools.html): tool filtering, prefix, context-to-meta converter.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): gắn MCP `ToolCallbackProvider` vào `ChatClient`.
- [Spring AI — MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html): HTTP transport mặc định không có authentication/authorization, server context.
- [Spring AI — MCP Server Annotations](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-server.html): `@McpTool`, handler và request context.
- [MCP 2025-11-25 — Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools): `tools/list`, `tools/call`, `inputSchema`, annotations và user control.
- [MCP — Authorization](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization): HTTP OAuth, tokens/scopes/audience và protected resources.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): token validation.
- [OWASP API1 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): xác thực quyền với từng object/record.
- [OWASP — LLM Prompt Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html): phân biệt nội dung không đáng tin và policy.

**Ghi chú phiên bản:** Ví dụ về `McpToolFilter`/`McpModernToolFilter` dựa vào tài liệu **Spring AI 2.1**; MCP Java SDK, API builder và protocol legacy/modern có thể khác ở phiên bản khác. Các interfaces nghiệp vụ như `VerifiedCallerResolver`, `OrderRepository`, approval và audit phải được ứng dụng hiện thực; ví dụ mã là các trích đoạn có chủ đích, không phải dự án biên dịch hoàn chỉnh. Chưa thực hiện Content QA chuyên môn STEP 6.

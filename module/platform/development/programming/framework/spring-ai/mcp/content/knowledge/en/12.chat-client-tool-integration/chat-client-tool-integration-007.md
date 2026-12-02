# Cấp ToolContext và chuyển metadata bằng danh sách cho phép

Trong chương **Tích hợp công cụ MCP với Spring AI ChatClient** thuộc module **SPRING_AI_MCP**, chúng ta tìm hiểu cách cấp **`ToolContext` theo từng lượt gọi** và chỉ chuyển những metadata được phép qua ranh giới **Model Context Protocol (MCP)**. Đây là bài toán thực tế khi ứng dụng dùng `ChatClient` kết nối nhiều MCP Server, cần quan sát trace, định dạng ngôn ngữ hoặc điều phối nghiệp vụ, nhưng không được làm lộ token, thông tin người dùng và chính sách bảo mật.

Trong Spring AI, model có thể đề xuất gọi `lookup_order` thông qua tool callback. MCP Client dùng hợp đồng MCP để gọi tool ở server, còn `ToolContext` là ngữ cảnh ứng dụng đưa vào quá trình thực thi công cụ. **Hai nhóm dữ liệu khác nhau**: `arguments` do model/caller tạo theo `inputSchema`; còn metadata là thông tin phụ trợ do hệ thống kiểm soát. Một cơ chế **allowlist (danh sách cho phép)** chỉ chuyển các khóa đã được phê duyệt, có kiểu và giới hạn rõ ràng.

Mục tiêu cuối cùng là tích hợp tool qua MCP mà vẫn giữ quyền truy cập ở đúng vị trí: **server xác thực và phân quyền bằng nguồn tin cậy**, không trao đặc quyền vì một trường `isAdmin` hay `tenantId` do client/model tự khai. Cách làm này áp dụng cho MCP Client dùng `stdio` hoặc Streamable HTTP, và giúp phân biệt lỗi gọi công cụ, lỗi transport, lỗi metadata và lỗi nghiệp vụ.

> **Lưu ý phiên bản:** Ví dụ `ChatClient.prompt().toolContext(...)`, `ToolContext` và `ToolCallbackProvider` sử dụng phong cách API thường gặp trong Spring AI 1.x. Tên interface/package của bộ chuyển **ToolContext → MCP request metadata**, vị trí cấu hình và kiểu builder phụ thuộc phiên bản Spring AI/MCP Java SDK. Bài trình bày phần converter Java độc lập và **pseudocode nối adapter** riêng; không giả định có một setter/property thống nhất ở mọi bản. Phải kiểm tra JSON-RPC request thực tế sau khi gắn converter.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `ToolContext`, `ToolCallback`, MCP `tools/call`, `inputSchema` và metadata giao thức.
2. Cấp ngữ cảnh trong `ChatClient` **theo từng request**, không giữ principal vào singleton dùng chung.
3. Phân biệt `arguments` với metadata `params._meta` và credential ở HTTP transport.
4. Viết allowlist converter kiểm tra khóa, kiểu dữ liệu, chiều dài, enum và namespace.
5. Chặn việc vô tình chuyển API key, session token, user principal, raw conversation hoặc object Java sang MCP Server.
6. Tích hợp converter qua extension point được phiên bản MCP Client hỗ trợ, đồng thời xác minh payload thật.
7. Đảm bảo MCP Server sử dụng **authentication/authorization độc lập**, không tin giá trị metadata tự khai.
8. Kiểm tra lỗi schema, timeout, callback, ngữ cảnh async, mất session và tương thích SDK.
9. Tích hợp MCP tool callbacks với `ChatClient` trong ứng dụng nhiều người dùng, nhiều server.
10. Thiết kế unit test và integration test có trọng tâm vào **điều không được phép truyền**.

## 2. Kiến trúc và tình huống ví dụ

Một trợ lý chăm sóc khách hàng nhận yêu cầu: **“Kiểm tra đơn DH-1001 và trả lời bằng tiếng Việt.”** Ứng dụng có một `ChatClient` sử dụng model hỗ trợ tool calling và MCP Client kết nối đến MCP Server nghiệp vụ qua Streamable HTTP.

Để xử lý câu hỏi, hệ thống có thể cần:

- `orderId = "DH-1001"`: tham số nghiệp vụ theo `inputSchema` của tool `lookup_order`.
- `traceId = "req-8c2b4e1f"`: mã tương quan do host tạo, dùng để nối log các tầng.
- `locale = "vi-VN"`: ngôn ngữ đã được ứng dụng kiểm tra.
- Credential/identity đã xác thực: dùng riêng ở **security/transport layer**, không gắn như metadata thông thường.

```mermaid
flowchart LR
    U[Người dùng] --> H[Spring AI Host]
    H --> C[ChatClient]
    C <-->|Model API| L[ChatModel]
    H --> CT[ToolContext theo request]
    L -->|Tool call arguments| CB[MCP ToolCallback]
    CT -->|Allowlist converter| MD[Metadata được phép]
    CB --> MC[MCP Client]
    MD --> MC
    MC -->|tools/call| S[MCP Server]
    S --> AUTH[Xác thực và phân quyền]
    AUTH --> B[OrderService]
    B --> DB[(Orders DB)]
```

**Không phải mọi dữ liệu của host đều có mặt trong request đến MCP Server.** Tool context trước hết chỉ tồn tại ở phía ứng dụng Spring AI. Để đưa metadata đi qua mạng cần adapter hoặc converter thích hợp; nếu không có cơ chế đó, `.toolContext(...)` không tự bảo đảm `_meta` sẽ xuất hiện trong JSON-RPC.

### 2.1. Ba đường dữ liệu cần tách biệt

| Loại dữ liệu | Ví dụ | Vị trí | Chủ thể quyết định |
|---|---|---|---|
| Tool arguments | `orderId` | `tools/call.params.arguments` | Model đề xuất, host/server kiểm tra |
| Request metadata | `traceId`, `locale` | `params._meta` ở phiên bản giao thức hỗ trợ | Host/adapter theo allowlist |
| Identity và credential | Access token, mTLS, principal | HTTP transport/security hoặc cơ chế ủy quyền tin cậy | Hệ thống xác thực, không phải model |

Không dùng metadata để “bù” vào việc thiếu xác thực. Một `traceId` có thể giúp truy vết, nhưng không được dùng như bằng chứng quyền truy cập đơn hàng.

## 3. ToolContext trong Spring AI

`ToolContext` là đối tượng ngữ cảnh của quá trình thực thi tool, thường bao bọc một `Map<String, Object>` và cung cấp `getContext()`. Thông tin này có thể chứa dữ liệu kỹ thuật do ứng dụng đặt bên cạnh prompt người dùng.

### 3.1. Cấp theo từng lượt ChatClient

```java
String result = chatClient.prompt()
    .user("Kiểm tra trạng thái đơn DH-1001")
    .toolContext(Map.of(
        "traceId", "req-8c2b4e1f",
        "locale", "vi-VN"
    ))
    .call()
    .content();
```

Phân biệt:

- `user(...)` tạo nội dung hội thoại cho model.
- `toolContext(...)` cấp dữ liệu cho cơ chế thực thi tool của host.
- Nếu model gọi `lookup_order`, đối số `orderId` đến từ tool call do model đề xuất.
- Tool callback có thể đọc ngữ cảnh nhưng phải có **cơ chế chuyển metadata riêng** nếu muốn gửi qua MCP.
- Không tự suy luận rằng model có thể đọc mọi giá trị trong `ToolContext` hoặc chúng được gửi tới server.

**Không đặt một `ToolContext` chung cho mọi người dùng** trong bean singleton `ChatClient`. Hai request đồng thời phải giữ trace, locale và identity của chính chúng.

### 3.2. ToolContext không phải nguồn xác thực

Có thể tạo context từ yêu cầu sau khi ứng dụng kiểm tra một số giá trị:

```java
Map<String, Object> context = Map.of(
    "traceId", correlationIdFromTrustedMiddleware,
    "locale", validatedLocale
);
```

Không copy nguyên request headers, cookie, object `Principal`, OAuth token hay `SecurityContext` vào map này chỉ vì chúng có thể hữu ích trong tương lai. Một tool chạy cục bộ có thể nhận `ToolContext` qua tham số Java, nhưng **ngữ cảnh Java cục bộ không tự trở thành quyền của MCP Server từ xa**.

### 3.3. Ví dụ một tool nội bộ đọc ToolContext

```java
package example.assistant;

import org.springframework.ai.tool.ToolContext;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class DiagnosticsTools {

    @Tool(
        name = "request_diagnostics",
        description = "Trả mã trace phục vụ thử nghiệm; không truy cập bí mật"
    )
    public String diagnostics(
        @ToolParam(description = "Nhãn thử nghiệm")
        String label,
        ToolContext context
    ) {
        Object trace = context.getContext().get("traceId");
        return "label=" + label + "; trace="
            + (trace == null ? "none" : trace);
    }
}
```

Với tool Java **chạy cùng JVM**, Spring AI có thể truyền `ToolContext` vào method nếu resolver/phiên bản hỗ trợ tham số đặc biệt này. Với tool từ MCP Server khác:

```text
ChatClient -> MCP ToolCallback -> MCP Client -> JSON-RPC tools/call
                                      -> MCP Server -> Tool handler
```

Không thể gửi nguyên một `ToolContext` Java qua JSON-RPC; phải chuyển những phần được phép sang cấu trúc dữ liệu giao thức hỗ trợ.

## 4. Tool arguments và MCP metadata có vai trò khác nhau

### 4.1. Tool inputSchema xác định đối số

Định nghĩa tool giả lập trong `tools/list`:

```json
{
  "name": "lookup_order",
  "description": "Tra cứu trạng thái đơn hàng theo mã",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "description": "Mã đơn hàng dạng DH-1001"
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  }
}
```

Model có thể yêu cầu gọi:

```json
{
  "name": "lookup_order",
  "arguments": {
    "orderId": "DH-1001"
  }
}
```

`orderId` phải được server kiểm tra kiểu, định dạng và **quyền xem đúng đơn hàng**. Không thêm `accessToken`, `isAdmin` hay `tenantId` vào `inputSchema` chỉ để cho model tự điền thông tin phân quyền.

### 4.2. Vị trí _meta trong request

Một request JSON-RPC minh họa cho phiên bản MCP cho phép `params._meta`:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "method": "tools/call",
  "params": {
    "name": "lookup_order",
    "arguments": {
      "orderId": "DH-1001"
    },
    "_meta": {
      "example.com/trace-id": "req-8c2b4e1f",
      "example.com/locale": "vi-VN"
    }
  }
}
```

Chú ý:

1. `arguments` là đầu vào nghiệp vụ, còn `_meta` chứa metadata phụ trợ.
2. `example.com/trace-id` và `example.com/locale` là **khóa ví dụ do ứng dụng đặt**, không phải khóa bắt buộc của MCP.
3. Bộ SDK/phiên bản có thể dành riêng namespace hoặc key cho metadata giao thức, ví dụ progress/phiên. Converter **không ghi đè** key hệ thống.
4. JSON trên là **mục tiêu kiến trúc**; không có nghĩa `ChatClient.toolContext` tự tạo nó.
5. Với Streamable HTTP, credential được truyền qua kênh bảo mật/headers thích hợp, không đặt vào `_meta`.

### 4.3. Khác với ToolDefinition metadata

| Loại | Xuất hiện khi | Được dùng để |
|---|---|---|
| Tool `name`/`description` | Khám phá danh mục | Giúp host/model biết công cụ làm gì |
| `inputSchema` | Khám phá danh mục | Kiểm tra cấu trúc `arguments` |
| Tool annotations/hints | Khám phá, tùy version | Mô tả hành vi dự kiến, **không phải quyền** |
| `ToolContext` | Lúc host thực thi callback | Mang ngữ cảnh nội bộ của request |
| MCP `_meta` | Trong request MCP, nếu được hỗ trợ | Gửi metadata được phép |
| `Authorization` | Ở transport/security | Chứng thực danh tính/quyền truy cập |
| `Mcp-Session-Id` | Với HTTP server quản lý session | Nhận diện phiên, không mặc nhiên là quyền |

Nhầm các khái niệm này là nguồn gốc của nhiều lỗi bảo mật: metadata chỉ dành cho trace lại được dùng để quyết định user có quyền đọc một bản ghi hay không.

## 5. Tại sao cần allowlist thay vì chuyển toàn bộ map?

Một cách chuyển sai nhưng dễ viết:

```java
// KHÔNG DÙNG: sao chép toàn bộ ToolContext sang MCP metadata.
Map<String, Object> unsafeMetadata =
    toolContext.getContext();
```

Map có thể vô tình chứa:

```text
traceId = req-8c2b4e1f
locale = vi-VN
Authorization = Bearer <secret>
internalApiKey = <secret>
principal = <Java security object>
sessionCookie = <secret>
tenantId = tenant-A
isAdmin = true
fullConversation = <private history>
```

Các hệ quả:

- **Rò rỉ bí mật** tới server không có quyền xem.
- Đối tượng Java không có biểu diễn JSON, gây lỗi serialization.
- Dữ liệu cá nhân đi sang nơi không cần thiết hoặc trái chính sách.
- Metadata quá dài làm tăng kích thước request và nguy cơ từ chối dịch vụ.
- Phía server hiểu nhầm `isAdmin` hoặc `tenantId` thành dữ liệu đáng tin.
- Thêm một trường mới vào `ToolContext` trong tương lai vô tình làm thay đổi giao thức và quyền chia sẻ dữ liệu.

**Allowlist** nghĩa là chỉ những trường đã được duyệt trong thiết kế được chuyển; các trường khác bị loại **mặc định**, không cần liệt kê blacklist để đuổi theo các tên khóa mới.

### 5.1. Bảng allowlist minh họa

| Khóa trong ToolContext | Khóa xuất sang MCP | Kiểu | Ràng buộc | Ý nghĩa |
|---|---|---|---|---|
| `traceId` | `example.com/trace-id` | String | 8–64 ký tự, chỉ chữ/số/`._-` | Correlation ID |
| `locale` | `example.com/locale` | String | `vi-VN` hoặc `en-US` | Ngôn ngữ hiển thị |
| `requestKind` | `example.com/request-kind` | String | `support` hoặc `internal-demo` | Phân loại telemetry |

Mặc định không gửi `accessToken`, `Authorization`, `role`, `isAdmin`, `tenantId`, `Principal`, raw request, nội dung resource/prompt, full conversation hoặc dữ liệu nghiệp vụ nhạy cảm.

**Không nhất thiết phải có đủ ba trường.** Nếu ứng dụng chỉ cần trace, giới hạn allowlist còn một khóa sẽ an toàn và dễ bảo trì hơn.

## 6. Quyết định dữ liệu nào đáng chuyển

Trước khi thêm một trường vào allowlist, hãy trả lời:

- Nó có thực sự cần ở MCP Server không?
- Nguồn tạo giá trị là gì? Client có tự tạo/giả mạo được không?
- Giá trị có tiết lộ dữ liệu cá nhân hoặc thông tin vận hành nhạy cảm không?
- Server có thể hiểu nhầm nó thành quyền hay không?
- Có schema kiểu, độ dài, enum và ranh giới kích thước không?
- Có thể truyền qua hệ thống tracing, HTTP headers tin cậy hoặc xử lý cục bộ thay vì `_meta` không?
- Có kiểm thử đảm bảo giá trị không làm thay đổi quyền truy cập không?

| Giá trị | Mặc định đề xuất | Vì sao |
|---|---|---|
| Correlation ID ngắn | Có thể cho phép | Hỗ trợ điều tra lỗi |
| Locale đã chuẩn hóa | Có thể cho phép | Hỗ trợ trả kết quả đúng ngôn ngữ |
| Request kind phi nhạy cảm | Có thể cho phép | Phân loại log và quota không liên quan phân quyền |
| Raw user ID, email, số điện thoại | Không | Dữ liệu cá nhân và định danh có thể bị giả |
| Tenant ID | Không dùng làm quyền | Nếu phải định tuyến, server **đối chiếu với principal đã xác thực** |
| Access token, OAuth refresh token | Không | Có kênh transport/security riêng |
| System/developer prompt | Không | Chứa chỉ dẫn và thông tin nội bộ |
| Full tool result trước đó | Không | Có thể chứa dữ liệu nhạy cảm, rất lớn |

Đối với metadata định tuyến theo tenant, phải có hợp đồng riêng với hệ thống bảo mật; **không đưa vào allowlist cơ bản để giả định mặc nhiên đáng tin**.


## 7. Hiện thực converter chỉ chuyển metadata cho phép

Ví dụ dưới đây là **lớp Java do ứng dụng sở hữu**. Nó đọc `ToolContext` và trả về một map JSON-compatible gồm đúng các trường được duyệt. Lớp này chưa phụ thuộc tên interface converter của MCP SDK, nên dễ kiểm thử trước khi nối vào adapter.

### 7.1. Lớp AllowedMcpMetadata

```java
package example.assistant.mcp;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;
import org.springframework.ai.tool.ToolContext;
import org.springframework.stereotype.Component;

@Component
public final class AllowedMcpMetadata {

    private static final Pattern TRACE =
        Pattern.compile("^[A-Za-z0-9._-]{8,64}$");

    private static final Set<String> LOCALES =
        Set.of("vi-VN", "en-US");

    private static final Set<String> REQUEST_KINDS =
        Set.of("support", "internal-demo");

    public Map<String, Object> convert(ToolContext toolContext) {
        if (toolContext == null || toolContext.getContext() == null) {
            return Map.of();
        }

        Map<String, Object> context = toolContext.getContext();
        Map<String, Object> metadata = new LinkedHashMap<>();

        Object trace = context.get("traceId");
        if (trace instanceof String value
                && TRACE.matcher(value).matches()) {
            metadata.put("example.com/trace-id", value);
        }

        Object locale = context.get("locale");
        if (locale instanceof String value
                && LOCALES.contains(value)) {
            metadata.put("example.com/locale", value);
        }

        Object kind = context.get("requestKind");
        if (kind instanceof String value
                && REQUEST_KINDS.contains(value)) {
            metadata.put("example.com/request-kind", value);
        }

        return Map.copyOf(metadata);
    }
}
```

Giải thích từng lựa chọn:

1. **Không sao chép toàn bộ context:** phương thức chỉ đọc ba khóa nguồn được khai báo.
2. **Kiểm tra kiểu:** chỉ chấp nhận `String`; object Java, list, boolean hoặc số từ nguồn không được serialize ngẫu nhiên.
3. **Pattern và độ dài:** correlation ID phải nằm trong giới hạn, tránh request phình to.
4. **Enum:** `locale` và `requestKind` chỉ được chọn từ tập giá trị rõ ràng.
5. **Namespace:** dùng tên khóa ứng dụng để giảm nguy cơ va chạm metadata lõi của SDK.
6. **Tạo map mới:** không truyền trực tiếp tham chiếu đến context ban đầu.
7. **Bất biến:** `Map.copyOf` tránh việc bên gọi sửa metadata sau khi converter trả về.

Đoạn code không đưa `tenantId` hoặc `role` vào metadata. Nếu business cần một định danh tenant để chọn dữ liệu, server phải sử dụng principal đáng tin hoặc đối chiếu hint do client gửi với principal đã xác thực.

### 7.2. Trường sai: bỏ qua hay từ chối?

Có hai chiến lược:

- **Drop invalid optional metadata:** nếu locale sai, bỏ locale và server dùng mặc định; thích hợp khi trường không ảnh hưởng quyền.
- **Reject invalid required metadata:** nếu trace bắt buộc để tuân thủ/audit, host nên báo lỗi **trước khi gọi MCP**, không âm thầm thực hiện thiếu trace.

Việc quyết định thuộc hợp đồng ứng dụng. **Không được bỏ qua giá trị quyết định phân quyền** vì phân quyền phải được thực thi ở security/backend, không phải bằng metadata. Khi thay đổi quy tắc, hãy cập nhật unit tests và tài liệu hợp đồng.

### 7.3. Vì sao không dùng một blacklist?

Ví dụ một blacklist lọc `accessToken` và `password` vẫn có thể sót `apiKey`, `Authorization`, `sessionCookie` hoặc một trường mới như `dbCredential`. Với allowlist, một trường mới **không bao giờ tự được xuất** cho đến khi có review và kiểm thử.

Tương tự, một cách chuyển dùng reflection để tự serialize toàn bộ object `ToolContext` có thể làm rò rỉ thuộc tính mới sau nâng cấp Spring AI. Chỉ ánh xạ từng trường đã duyệt.

### 7.4. Không gán tính tin cậy cho metadata

Ngay cả `traceId` hợp lệ theo regex vẫn chỉ là **chuỗi định danh do một phía cung cấp**, không chứng minh request được gọi bởi ai. Server có thể dùng nó làm tương quan log, nhưng vẫn cần xác thực transport và phân quyền nghiệp vụ. `requestKind=support` cũng không thể được hiểu thành “người dùng là nhân viên hỗ trợ”.

## 8. Nối converter vào MCP tool callback

Để dữ liệu đi từ `ToolContext` tới MCP `_meta`, Spring AI/MCP bridge phải hỗ trợ một **điểm mở rộng**. Tên interface/package và cách đăng ký thay đổi theo phiên bản Spring AI và MCP Java SDK; do đó **không giả định chỉ cần tạo một bean tùy ý là converter tự hoạt động**.

### 8.1. Dòng xử lý mong muốn

```text
ChatClient nhận yêu cầu:
    user question + ToolContext đã được host xây dựng

Model chọn tool:
    toolName = lookup_order
    arguments = {"orderId":"DH-1001"}

MCP ToolCallback nhận:
    toolName, arguments, ToolContext

Bridge thực hiện:
    metadata = AllowedMcpMetadata.convert(ToolContext)

MCP Client gửi tools/call:
    params.name      = lookup_order
    params.arguments = {"orderId":"DH-1001"}
    params._meta     = metadata, nếu phiên bản MCP hỗ trợ

MCP Server:
    xác thực principal độc lập
    kiểm tra quyền xem DH-1001
    thực thi nghiệp vụ
    trả kết quả công cụ
```

Đây là **pseudocode thiết kế**, không phải API Java có sẵn để copy. Bộ chuyển thực tế cần được nối bằng phương thức do phiên bản Spring AI MCP Client đang dùng công bố.

### 8.2. Quy trình tích hợp được kiểm chứng

1. Xác định phiên bản Spring AI BOM, MCP Client starter và MCP Java SDK.
2. Xác định lớp/provider tạo **MCP tool callbacks** phía client.
3. Tìm extension point chính thức cho việc ánh xạ `ToolContext` thành MCP request metadata.
4. Cung cấp `AllowedMcpMetadata::convert` theo chữ ký API mà starter/SDK yêu cầu.
5. Xác định converter được áp dụng cho **tất cả server** hay **một connection cụ thể**; tránh gửi metadata không cần tới server khác.
6. Tạo MCP Server thử nghiệm để quan sát `tools/call` và kiểm tra `_meta` thực tế.
7. Kiểm tra logic authorization phía server hoàn toàn độc lập với các khóa `_meta`.
8. Bổ sung regression tests trước khi nâng SDK, đổi transport hoặc tái tạo client sau reconnect.

Nếu phiên bản đang dùng **không hỗ trợ** chuyển `ToolContext` qua MCP tool callback, có ba phương án hợp lý: (a) nâng cấp dependency tương thích; (b) tạo wrapper callback do ứng dụng sở hữu và gọi MCP SDK bằng request có metadata theo giao thức; hoặc (c) **không chuyển metadata** khi không có nhu cầu thực. Không nên can thiệp vào internal class không ổn định chỉ để lấy một trường tracing.

### 8.3. Không ghi đè metadata giao thức

Một SDK có thể sử dụng một số khóa `_meta` cho token tiến trình, phiên bản hoặc dữ liệu được dành riêng. Khi ghép metadata:

- Giữ nguyên metadata lõi mà SDK đã thiết lập.
- Chỉ thêm khóa ứng dụng thuộc namespace phù hợp.
- Nếu trùng khóa, bỏ qua hoặc từ chối theo chính sách, **không ghi đè im lặng**.
- Không nhận tên khóa tùy ý từ người dùng hoặc model.
- Kiểm tra khả năng tương thích với protocol version đã thỏa thuận.

Một client sử dụng stdio và một client sử dụng Streamable HTTP có thể dùng cùng converter Java, nhưng **chúng vẫn có transport security, session và lỗi kết nối khác nhau**.

## 9. Cấu hình Spring AI MCP Client và ChatClient

Ứng dụng host dùng model có tool calling và MCP Client kết nối MCP Server nghiệp vụ.

### 9.1. Dependency Maven

Trích đoạn dưới đây dùng tên artifact của một dòng Spring AI hỗ trợ các starter tương ứng:

```xml
<properties>
    <spring-ai.version>REPLACE_WITH_TESTED_VERSION</spring-ai.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-mcp-client</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

Đây là **phần dependency**, không phải toàn bộ POM. Với dự án dùng version khác, cần đối chiếu tên starter và API. MCP Server xử lý tool nghiệp vụ có thể chạy không cần model provider; model nằm ở ứng dụng `ChatClient` phía host.

### 9.2. application.yml

```yaml
spring:
  application:
    name: order-assistant
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${AI_CHAT_MODEL}
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            orders-remote:
              url: ${ORDERS_MCP_URL}
```

Giải thích:

- `OPENAI_API_KEY` thuộc kết nối model, **không phải credential MCP**.
- `AI_CHAT_MODEL` phải là model ID hỗ trợ tool calling.
- `ORDERS_MCP_URL` là endpoint MCP đầy đủ, ví dụ `https://orders-mcp.example.internal/mcp`.
- `orders-remote` là **tên connection logic**, không phải danh tính server đã được xác minh.

**Không đặt access token MCP trong URL hoặc trong `ToolContext`.** Với Streamable HTTP, dùng OAuth, credential provider hoặc cơ chế HTTP transport/security được phiên bản SDK hỗ trợ. Với `stdio`, bảo vệ executable, quyền OS và biến môi trường của child process.

### 9.3. Đăng ký tool callbacks cho ChatClient

```java
package example.assistant;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderAssistantConfiguration {

    @Bean
    ChatClient orderChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider approvedMcpTools) {
        return builder
            .defaultSystem(
                "Chỉ gọi công cụ đã được phép; "
                + "không tự suy đoán trạng thái đơn nếu tool lỗi."
            )
            .defaultToolCallbacks(approvedMcpTools)
            .build();
    }
}
```

Bean `approvedMcpTools` trong ví dụ giả định đã chứa **đúng các MCP tool callbacks được lựa chọn**; nếu có nhiều `ToolCallbackProvider`, cần qualifier/filter tương ứng. Không đưa toàn bộ công cụ từ mọi server vào model chỉ vì chúng có thể được khám phá.

`ToolCallbackProvider` giải quyết đường **tools**. MCP resources và prompts cần `resources/read`, `prompts/get` và quy trình đưa nội dung vào ngữ cảnh riêng khi ứng dụng thực sự cần.

### 9.4. Gửi ToolContext theo request

```java
package example.assistant;

import java.util.Map;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class OrderChatService {

    private final ChatClient chatClient;

    public OrderChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(
            String question,
            String trustedTraceId,
            String validatedLocale) {

        return chatClient.prompt()
            .user(question)
            .toolContext(Map.of(
                "traceId", trustedTraceId,
                "locale", validatedLocale,
                "requestKind", "support"
            ))
            .call()
            .content();
    }
}
```

Trước khi gọi method, controller/service phải **tạo hoặc kiểm tra** `trustedTraceId` và `validatedLocale`. `Map.of` không chấp nhận null; cần xử lý giá trị thiếu trước đó. Không cho request từ client tự quyết định toàn bộ `ToolContext`.

**Cấp context thành công chưa đồng nghĩa converter hoạt động.** Chỉ integration test trên bridge mới chứng minh các khóa được phép xuất hiện trong `tools/call.params._meta`.

## 10. Xác thực và phân quyền phải nằm ở server

Một người dùng A có thể hỏi mã đơn hàng của người dùng B. Schema tool hợp lệ và metadata an toàn **không tự bảo đảm** yêu cầu này được phép.

### 10.1. Thiết kế sai

Nếu MCP Server tin request:

```json
{
  "name": "lookup_order",
  "arguments": {
    "orderId": "DH-1002"
  },
  "_meta": {
    "tenantId": "tenant-A",
    "role": "admin"
  }
}
```

rồi trả đơn hàng vì thấy `role=admin`, thì client có thể giả mạo quyền bằng một chuỗi metadata. Đây là **lỗ hổng authorization**, không phải vấn đề JSON Schema hay timeout.

### 10.2. Thiết kế đúng

1. MCP Client dùng transport được xác thực, có TLS và credential phù hợp khi qua mạng.
2. MCP Server xác minh credential, principal, scope và tenant theo hệ thống identity đáng tin.
3. Tool handler kiểm tra principal đó có quyền xem `orderId` hay không.
4. `traceId` có thể được dùng cho log và tracing, **không phải quyền**.
5. Nếu host hành động thay mặt người dùng cuối, cần cơ chế **ủy quyền đại diện (on-behalf-of/delegation)** được xác minh với audience, scope và hạn dùng phù hợp.
6. Không nhận `isAdmin`, `role` hoặc `tenantId` do model điền để thay thế chính sách quyền.

```mermaid
sequenceDiagram
    actor User as User A
    participant Host as Spring AI Host
    participant Model as ChatModel
    participant Client as MCP Client
    participant Server as MCP Server
    participant Auth as AuthN / AuthZ
    participant Data as Orders DB

    User->>Host: Tra cứu DH-1002
    Host->>Model: Prompt + tool definition
    Model-->>Host: lookup_order(DH-1002)
    Host->>Client: Tool callback + ToolContext
    Client->>Server: tools/call + metadata đã lọc
    Server->>Auth: Xác minh principal và quyền xem
    Auth->>Data: Kiểm tra chủ sở hữu DH-1002
    Data-->>Auth: Không thuộc User A
    Auth-->>Server: DENIED
    Server-->>Client: Lỗi được kiểm soát
    Client-->>Host: Tool result failure
    Host-->>User: Không có quyền truy cập đơn này
```

**Allowlist bảo vệ đường truyền dữ liệu, authentication/authorization bảo vệ tài nguyên.** Thiếu bất kỳ lớp nào cũng có thể khiến hệ thống không an toàn.

### 10.3. Trường hợp cần tenant hint

Một số hệ thống cần tenant hint để định tuyến vào shard dữ liệu. Nếu cần truyền một hint như vậy, server vẫn phải **đối chiếu nó với principal đáng tin**, không dùng trực tiếp hint để quyết định quyền. Đây là thiết kế bổ sung có yêu cầu kiểm tra bảo mật riêng; không đưa vào allowlist cơ bản của bài học.

## 11. Giữ metadata nhỏ, bất biến và an toàn cho logging

### 11.1. Các trường tuyệt đối không chuyển tự động

| Dữ liệu trong host | Nguy cơ | Cách xử lý |
|---|---|---|
| `OPENAI_API_KEY`, secret của provider | Lộ credential | Giữ ở model provider client/secret store |
| `Authorization`, access token | Mất quyền truy cập | Dùng HTTP/transport auth chính thức |
| `sessionCookie` | Chiếm phiên người dùng | Không xuất sang metadata |
| `SecurityContext`, `Principal` | Lộ identity/context nhạy cảm | Ánh xạ identity qua cơ chế xác thực tin cậy |
| `password`, `privateKey` | Lộ bí mật | Không đặt trong ToolContext |
| `fullConversation` | Rò rỉ hội thoại riêng tư | Chỉ cung cấp phần dữ liệu được phép và cần thiết |
| `rawHttpRequest` | Lộ IP, cookies, headers | Tách các trường telemetry phi nhạy cảm |
| `isAdmin`, `role` | Có thể bị tin nhầm thành quyền | Tính quyền ở MCP Server/backend |
| Nội dung resource/prompt từ server khác | Prompt injection, dữ liệu thừa | Không tự sao chép sang metadata |

### 11.2. Quan sát đúng lớp

Nên ghi:

```text
connection=orders-remote
tool=lookup_order
traceId=req-8c2b4e1f
durationMs=146
result=DENIED
```

Tránh ghi:

```text
Authorization=Bearer <token>
apiKey=<secret>
fullToolContext={...}
rawOrderResponse={...dữ liệu nhạy cảm...}
```

Trace ID cũng không nên được tạo bằng email, số điện thoại, access token hoặc thông tin định danh cá nhân. Nên sử dụng ID vận hành do tracing/middleware tạo và giới hạn độ dài.

### 11.3. Bản sao dữ liệu đã lọc

Nếu converter trả về cùng map mutable với `ToolContext`, một luồng khác có thể thay đổi giá trị trong lúc request đang được gửi. `Map.copyOf` sau khi lọc trường và đảm bảo mọi value là primitive/string giúp tránh thay đổi ngoài ý muốn. Nếu business thật cần truyền một object JSON phức tạp, phải có schema rõ, kiểm tra kích thước và tạo bản sao bất biến có cấu trúc.


## 12. Lỗi thường gặp khi chuyển ToolContext qua MCP

Việc thêm một lớp chuyển metadata làm xuất hiện lỗi ở cả host, adapter, transport và server. Nên xác định **giai đoạn nào thất bại** trước khi sửa code.

| Giai đoạn | Triệu chứng | Nguyên nhân và hướng kiểm tra |
|---|---|---|
| Host tạo context | `Map.of` lỗi khi có null | Chuẩn hóa `traceId`/`locale` trước khi tạo map |
| Giá trị context | Locale sai, trace ID quá dài | Kiểm tra nguồn, enum và regex |
| Allowlist converter | Map kết quả rỗng | Có thể đúng chính sách vì giá trị không hợp lệ; đừng coi luôn là lỗi |
| Đăng ký adapter | `tools/call` không chứa metadata mong đợi | Converter chưa gắn vào bridge, hoặc version SDK không hỗ trợ |
| Serialization | Không chuyển được object Java thành JSON | Chỉ đưa primitive/string JSON-compatible đã validate |
| MCP client | Sai tool hoặc connection | Kiểm tra provider, mapping tên tool và endpoint |
| Transport HTTP | `401`, `403`, TLS lỗi, timeout | Kiểm tra credential/security, không sửa bằng cách thêm `isAdmin` vào metadata |
| Transport stdio | Tiến trình chết hoặc stdout nhiễu | Kiểm tra executable, quyền, stderr log và lifecycle |
| Protocol MCP | `tools/call` sai schema hoặc metadata reserved | Kiểm tra JSON-RPC body, version và quy tắc namespace |
| Server runtime | Không đọc được `_meta` | SDK nhận metadata ở đối tượng request/context nào? |
| Server nghiệp vụ | Không có quyền xem đơn | Dùng principal/tenant đã xác thực, không tin metadata |
| Model provider | Không gọi tool hoặc sinh sai arguments | Kiểm tra model tool calling, `inputSchema` và `ChatClient` |

### 12.1. Có ToolContext nhưng metadata không xuất hiện

Nếu tích hợp gọi được `lookup_order` nhưng server **không thấy `example.com/trace-id`**, đừng chỉ kiểm tra `ChatClient`. Hãy kiểm tra chuỗi:

```text
Host .toolContext(...)
  -> MCP ToolCallback nhận context?
  -> converter được gọi?
  -> converter trả khóa phù hợp?
  -> adapter gắn vào đúng request MCP?
  -> phiên bản protocol cho phép _meta ở vị trí đó?
  -> server SDK cung cấp _meta cho handler?
```

Có thể converter chạy và tạo map đúng, nhưng callback bridge không có extension point cần thiết. Khi đó cần sửa **đường tích hợp**, không phải mở rộng allowlist một cách vô ích.

### 12.2. Dữ liệu bị loại vì định dạng sai

Giả sử host tạo `traceId = "x"`, trong khi allowlist yêu cầu 8–64 ký tự. Converter sẽ loại trường này. Đó là **hành vi mong muốn** theo code. Nếu trace bắt buộc, đặt validation ngay khi middleware tạo trace và báo lỗi có kiểm soát. Không nới pattern để chấp nhận mọi chuỗi không rõ nguồn.

### 12.3. Mất ngữ cảnh trong ứng dụng async

Trong pipeline Reactor hoặc executor, ngữ cảnh của request có thể không tự đi qua mọi async boundary. Giữ ngữ cảnh per-request theo cơ chế được Spring AI/runtime hỗ trợ, thay vì lấy dữ liệu từ một `ThreadLocal` mà không truyền context.

Đặc biệt, khi có nhiều user chạy song song, một bean singleton chứa mutable field `currentTenant` hoặc `currentTraceId` sẽ gây **rò rỉ chéo request**. Không sử dụng biến dùng chung cho các giá trị này.

### 12.4. Timeout không đồng nghĩa thao tác chưa thực thi

Khi MCP Client timeout sau `tools/call`, server có thể đã thực hiện tool nhưng response bị mất. Với tool chỉ đọc, retry giới hạn có thể phù hợp; với tool hủy đơn, thanh toán hoặc tạo yêu cầu đổi trả, cần **idempotency key** và kiểm tra trạng thái backend trước khi retry.

Không mặc định `traceId` là idempotency key. Hai giá trị này có mục đích khác nhau, trừ khi business contract đã quy định chính xác.

## 13. Kiểm thử allowlist bằng JUnit

Đầu tiên cần kiểm tra riêng converter mà **không phụ thuộc LLM hoặc MCP Server**. Một unit test quan trọng phải xác minh không chỉ trường được truyền mà cả trường bị chặn.

### 13.1. Các test minh họa

```java
package example.assistant.mcp;

import static org.junit.jupiter.api.Assertions.*;

import java.util.HashMap;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.ai.tool.ToolContext;

class AllowedMcpMetadataTest {

    private final AllowedMcpMetadata converter =
        new AllowedMcpMetadata();

    @Test
    void forwardsOnlyApprovedFields() {
        Map<String, Object> source = new HashMap<>();
        source.put("traceId", "req-8c2b4e1f");
        source.put("locale", "vi-VN");
        source.put("requestKind", "support");
        source.put("accessToken", "should-not-leave-host");
        source.put("Authorization", "Bearer fake-secret");
        source.put("tenantId", "private-tenant");
        source.put("isAdmin", true);

        Map<String, Object> meta =
            converter.convert(new ToolContext(source));

        assertEquals(
            "req-8c2b4e1f",
            meta.get("example.com/trace-id")
        );
        assertEquals("vi-VN", meta.get("example.com/locale"));
        assertEquals(
            "support",
            meta.get("example.com/request-kind")
        );
        assertEquals(3, meta.size());

        assertFalse(meta.containsKey("accessToken"));
        assertFalse(meta.containsKey("Authorization"));
        assertFalse(meta.containsKey("tenantId"));
        assertFalse(meta.containsKey("isAdmin"));
    }

    @Test
    void dropsInvalidValues() {
        Map<String, Object> meta = converter.convert(
            new ToolContext(Map.of(
                "traceId", "x",
                "locale", "fr-FR",
                "requestKind", "admin"
            ))
        );

        assertEquals(Map.of(), meta);
    }

    @Test
    void allowsEmptyContext() {
        assertEquals(
            Map.of(),
            converter.convert(new ToolContext(Map.of()))
        );
    }
}
```

Các test trên là ví dụ cho dòng Spring AI có constructor `new ToolContext(Map<String, Object>)`. Nếu phiên bản đang dùng tạo ToolContext bằng API khác, thay phần khởi tạo bằng factory phù hợp; **không cần sửa quy tắc allowlist**.

### 13.2. Test kiểm tra snapshot

Sau khi converter trả map:

1. Sửa map nguồn `ToolContext` bằng cách thêm `anotherSecret`.
2. Kiểm tra map metadata đã trả **không xuất hiện trường mới**.
3. Thử sửa trực tiếp metadata đã trả và xác nhận thao tác bị từ chối nếu map là immutable.
4. Không chứa object Java hoặc cấu trúc lồng nhau chưa có schema.

Điều này giúp phát hiện lỗi tái sử dụng reference tới map mutable hoặc chuyển dữ liệu bằng reflection.

## 14. Integration test với MCP Server giả lập

**Unit test converter chưa chứng minh metadata đi qua MCP.** Integration test nên dùng một MCP Server thử nghiệm thu nhận `tools/call` và kiểm tra phần metadata, không ghi token hay PII thật vào logs.

### 14.1. Quy trình kiểm thử

1. Khởi động MCP Server local/HTTP với tool `lookup_order` và test identity riêng.
2. Khởi tạo MCP Client theo transport tương thích.
3. Gắn converter vào MCP callback bridge theo API của phiên bản Spring AI đang dùng.
4. Tạo `ChatClient` với các tool callbacks đã được phép.
5. Gửi một request có `.toolContext(...)` gồm trace, locale và một vài giá trị giả nhạy cảm.
6. Điều khiển model giả/fixture để tạo một lời gọi `lookup_order` ổn định, tránh phụ thuộc model production.
7. Server thu nhận request MCP, xác nhận `arguments.orderId` đúng.
8. Xác nhận `params._meta` chỉ chứa các khóa đã được phép.
9. Kiểm tra các trường `accessToken`, `isAdmin`, `tenantId` không xuất hiện trong metadata, arguments, URL hoặc logs.
10. Xác nhận server xử lý quyền theo credential thực, không theo metadata.
11. Tạo hai request song song với hai trace ID, kiểm tra không lẫn ngữ cảnh.
12. Ngắt kết nối giữa chừng, xác nhận không có retry vô hạn hoặc lộ secret.

**Tiêu chí quan trọng:** nếu adapter không hỗ trợ truyền metadata, bài test phải **báo FAIL hoặc SKIPPED có lý do rõ**, không PASS chỉ vì tool vẫn trả kết quả.

### 14.2. Ma trận kiểm thử tối thiểu

| Mã | Tình huống | Kỳ vọng |
|---|---|---|
| TC01 | `traceId` hợp lệ | Xuất đúng khóa namespaced |
| TC02 | `locale=vi-VN` | Xuất đúng kiểu chuỗi |
| TC03 | `requestKind=support` | Chỉ dùng làm telemetry |
| TC04 | Context có `accessToken` | Không truyền sang MCP |
| TC05 | Context có `Authorization` | Không truyền sang MCP |
| TC06 | Context có `isAdmin=true` | Không truyền và không cấp quyền |
| TC07 | Context có `tenantId` | Không dùng để quyết định quyền |
| TC08 | `traceId` quá ngắn/quá dài | Bỏ hoặc từ chối theo policy |
| TC09 | Locale ngoài enum | Bỏ hoặc từ chối theo policy |
| TC10 | Context chứa Java object/list | Không tự serialize thành metadata |
| TC11 | Context rỗng | Tool vẫn chạy nếu metadata không bắt buộc |
| TC12 | Hai user gọi tool đồng thời | Không lẫn ngữ cảnh |
| TC13 | Converter chưa được nối vào bridge | Integration test phát hiện mất metadata |
| TC14 | MCP Server nhận metadata giả mạo quyền | Backend vẫn từ chối |
| TC15 | `arguments.orderId` sai kiểu | Server áp dụng JSON Schema/validation |
| TC16 | HTTP 401/403 | Phân biệt lỗi xác thực/quyền với lỗi metadata |
| TC17 | Mất HTTP session hoặc stdio EOF | Lỗi có kiểm soát; không lộ context |
| TC18 | Hai MCP Server có tool cùng tên | Host chọn đúng callback/connection |
| TC19 | Nâng phiên bản Spring AI/MCP SDK | Payload metadata và schema được xác minh lại |
| TC20 | Tool có tác dụng phụ timeout | Backend bảo đảm không tạo thao tác trùng |

### 14.3. Phép thử âm tính quan trọng

Trong test, cố tình cấp context:

```json
{
  "traceId": "req-8c2b4e1f",
  "locale": "vi-VN",
  "apiKey": "should-not-leave-host",
  "Authorization": "Bearer fake-secret",
  "isAdmin": true,
  "fullConversation": "private-history"
}
```

MCP Server test phải quan sát **chỉ các khóa allowlist**, không nhìn thấy bất kỳ giá trị giả nhạy cảm nào. Kiểm tra thêm log và trace vì thông tin có thể không xuất hiện trong `_meta` nhưng vẫn bị leak qua bộ ghi log debug của host.

## 15. Phân quyền trong thực tế: user A không được xem đơn user B

Giả sử user A có token hợp lệ nhưng chỉ được đọc đơn `DH-1001`. Khi A hỏi `DH-1002`, dù MCP Client gửi:

```json
{
  "_meta": {
    "example.com/trace-id": "req-8c2b4e1f",
    "example.com/locale": "vi-VN"
  }
}
```

backend vẫn phải từ chối nếu A không có quyền.

**Một integration test đầy đủ cần xác nhận:**

- Principal được MCP Server xác định từ cơ chế xác thực tin cậy.
- Backend kiểm tra quyền xem đúng `orderId`, không chỉ định dạng.
- Không có dữ liệu riêng của `DH-1002` trong tool result hoặc câu trả lời mô hình.
- Thêm `isAdmin=true` hoặc đổi `tenantId` trong user input/metadata không thay đổi kết quả từ chối.
- Với principal được phép, tool trả dữ liệu đúng và có audit.
- Nếu host dùng một service token cho nhiều người dùng, hệ thống có cơ chế ủy quyền đại diện/kiểm soát phía backend; không mặc định server biết user cuối từ ToolContext.

**Một phép thử trả về đúng kết quả cho user được phép không đủ chứng minh phân quyền.** Phải kiểm tra cả request bị cấm.

## 16. Quan sát và hiệu năng theo từng giai đoạn

Để tìm lỗi, nên đo và ghi nhận **metadata đã được kiểm soát** ở các tầng:

| Tầng | Chỉ số/hành vi cần đo | Điều không nên log |
|---|---|---|
| Web/controller host | Tạo trace ID, locale đã chuẩn hóa | Raw request, cookie, token |
| `ChatClient` | Tool callback được chọn, lượt model | Full system prompt, PII |
| Converter | Số trường được giữ/loại, lỗi validation | Giá trị secret bị loại |
| MCP Client | Connection, latency, timeout, reconnect | Authorization, session token |
| MCP Server | Tool name, trace ID hợp lệ, authz outcome | Response nhạy cảm/credential |
| Backend | Thời gian truy vấn, mã lỗi nghiệp vụ | SQL chứa dữ liệu cá nhân |

Có thể ghi chuỗi tương quan:

```text
host_request trace=req-8c2b4e1f
model_tool_call tool=lookup_order
mcp_call connection=orders-remote trace=req-8c2b4e1f
server_authz result=DENIED
assistant_response result=NO_ACCESS
```

Một `traceId` là **nhãn quan sát**, không phải credential. Server không nên dựa vào nó để xác minh caller. Nếu cần tracing chuẩn qua hạ tầng HTTP, cân nhắc trace context do hệ thống observability hỗ trợ; không mặc định một trường `_meta` tự tạo distributed tracing hoàn chỉnh.

### 16.1. Độ trễ

Thời gian một câu trả lời có tool có thể bao gồm:

\[
T_{\mathrm{total}} \approx T_{\mathrm{model1}} + T_{\mathrm{MCP}} + T_{\mathrm{tool}} + T_{\mathrm{model2}} + T_{\mathrm{other}}
\]

Chi phí converter nhỏ không có nghĩa có thể gửi metadata vô hạn. Cần giới hạn bytes và số khóa. Đo p50/p95/p99 của tool và toàn bộ câu hỏi, phân biệt thời gian model với HTTP/stdio transport, backend và thời gian kiểm tra quyền.

### 16.2. Reconnect và lifecycle

Khi MCP Client tạo kết nối mới sau HTTP session expiry hoặc `stdio` process crash, phải xác nhận:

- Adapter/converter vẫn được gắn với callback của client mới.
- Metadata lõi của SDK không bị ghi đè.
- Tool catalog đã được làm mới nếu server thay đổi.
- Không dùng lại `ToolContext` của một request cũ.
- Timeout/retry có giới hạn và không áp lại yêu cầu có tác dụng phụ một cách mù quáng.
- Client/process được đóng đúng khi Spring context dừng.

## 17. Bài thực hành: ChatClient truyền context an toàn tới MCP Server

**Bối cảnh:** một ứng dụng Spring AI dùng `ChatClient` để tra cứu đơn hàng qua MCP Server `orders-remote`. Hệ thống cần trace ID và locale, nhưng backend phải kiểm soát quyền của từng user.

**Nhiệm vụ:**

1. Tạo ứng dụng Spring AI có MCP Client và model provider phù hợp; cấu hình URL/API key qua biến môi trường.
2. Đăng ký `ToolCallbackProvider` chứa `lookup_order` từ MCP Server đã được phép.
3. Cấp `traceId` và `locale` theo từng request bằng `.toolContext(Map.of(...))`.
4. Viết `AllowedMcpMetadata` với allowlist, pattern cho trace và enum cho locale.
5. Cố tình thêm `accessToken`, `Authorization`, `tenantId`, `isAdmin` và object Java vào context thử nghiệm.
6. Tìm và sử dụng extension point chuyển ToolContext → MCP metadata **của SDK đang chạy**; nếu không hỗ trợ, nêu rõ phương án nâng cấp/adapter/không truyền.
7. Dùng MCP Server test kiểm tra `tools/call.arguments` và `tools/call.params._meta` là hai nhóm dữ liệu riêng.
8. Chứng minh chỉ metadata được duyệt tới server; bí mật giả không xuất hiện trong payload/log.
9. Kiểm thử user A không thể đọc đơn của user B ngay cả khi giả mạo metadata.
10. Mô phỏng server timeout, reconnect, kết nối sai, model không gọi tool, và hai request đồng thời.
11. Kiểm tra có cần đọc MCP resources/prompts riêng hay không; `ToolCallbackProvider` không tự nạp chúng.
12. Tạo báo cáo kết quả bao gồm phiên bản Spring AI/MCP SDK, transport, dữ liệu test, kết quả phân quyền, retry và latency.

**Tiêu chí đạt:** context được cấp per-request, converter chỉ xuất các khóa được duyệt, tool arguments đúng schema, quyền được xác minh phía backend, không lộ credential, không có trộn ngữ cảnh giữa user và lỗi được báo đúng tầng.

## 18. Tổng kết và checklist

- **`ToolContext` là ngữ cảnh nội bộ của Spring AI**, không tự đồng nghĩa với MCP metadata.
- `.toolContext(...)` ở `ChatClient` nên được cấp **theo từng request**, không dùng chung object chứa principal của nhiều người dùng.
- **`arguments`** theo `inputSchema` khác **`params._meta`**; cả hai khác với credential của HTTP/transport.
- Converter phải có **allowlist tường minh**, kiểm tra kiểu, độ dài, enum và namespace. Không gửi toàn bộ map.
- Không chuyển token, API key, cookie, raw prompt, security principal, `isAdmin` hoặc `tenantId` như bằng chứng quyền.
- **Chỉ khẳng định metadata đã truyền khi có kiểm thử payload** hoặc kiểm tra SDK tương ứng; một số phiên bản bridge không hỗ trợ tự động.
- Server phải xác thực principal và phân quyền đối tượng nghiệp vụ độc lập với metadata tự khai.
- Chỉ cung cấp MCP tool callbacks phù hợp cho `ChatClient`; resources và prompts cần quy trình riêng.
- Kiểm thử các ca âm tính: dữ liệu bí mật, giá trị sai, quyền bị từ chối, hai request đồng thời và thay đổi SDK.
- Phục hồi kết nối, timeout, log an toàn và idempotency cần được thiết kế ở tầng tương ứng.

**Checklist trước production:** đã xác minh các khóa được chuyển; đã chứng minh khóa cấm không rời host; có test phân quyền chéo tenant; có timeout/retry hợp lý; có log không chứa bí mật; có cơ chế refresh client/tool catalog; có tài liệu về protocol version và converter extension point đang sử dụng.

**Câu hỏi tự kiểm tra:** `ToolContext` chứa `traceId`, `locale`, `accessToken` và `isAdmin`. MCP Server vẫn trả đúng trạng thái đơn, nhưng nhận cả `accessToken` và `isAdmin=true` trong metadata. Việc tích hợp có đạt yêu cầu không? **Không.** Mặc dù công cụ trả dữ liệu đúng, ranh giới bảo mật đã bị vi phạm. Phải sửa allowlist/adapter để chỉ chuyển trường được duyệt, đồng thời kiểm tra phân quyền tại server dựa trên principal đáng tin trước khi triển khai.

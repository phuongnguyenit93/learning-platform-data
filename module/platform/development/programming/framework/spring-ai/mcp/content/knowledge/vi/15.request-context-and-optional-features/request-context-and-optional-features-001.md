# Đọc request context và metadata mà không đưa vào arguments của mô hình

> **Chương:** Request context và tính năng MCP tùy chọn  
> **Module:** SPRING_AI_MCP  
> **Bối cảnh:** Spring AI triển khai Model Context Protocol (MCP) để ứng dụng AI truy cập tools, resources và prompts theo hợp đồng thống nhất. Khi phát triển MCP Server và MCP Client, ứng dụng thường cần biết người gọi, tenant, session, correlation ID hoặc thời hạn request. Những thông tin đó không đồng nghĩa với tham số nghiệp vụ mà mô hình cần quyết định. Bài này hướng dẫn **đọc và truyền request context ở đúng tầng**, tránh đưa danh tính/quyền vào JSON Schema của tool hoặc các arguments do mô hình tạo ra.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `tool arguments`, metadata của MCP/JSON-RPC, transport context và **ngữ cảnh xác thực của ứng dụng**.
2. Giải thích vì sao danh tính, role, quyền, tenant và bí mật xác thực **không nên là arguments mà mô hình tự sinh**.
3. Đọc hiểu `tools/call`, `params._meta`, `id` JSON-RPC và các nguồn context khi dùng STDIO/Streamable HTTP.
4. Phân biệt `ToolContext` của Spring AI với request/exchange context của MCP Java SDK; chọn API theo **phiên bản thực tế**.
5. Xây dựng một đối tượng ngữ cảnh ứng dụng bất biến để truyền principal đã xác minh, tenant, scope, correlation ID và deadline vào service.
6. Đảm bảo context được ràng buộc đúng với từng lời gọi khi chạy đồng bộ, bất đồng bộ hoặc reactive.
7. Hiểu giới hạn của metadata và các tính năng MCP tùy chọn (progress, logging, sampling, elicitation) đối với việc truyền quyền.
8. Kiểm thử spoofing, rò dữ liệu đa tenant, mất context, lỗi thời gian chờ và hành vi không hỗ trợ capability.

## 1. Vấn đề thực tế: model chỉ nên chọn dữ liệu nghiệp vụ

Giả sử ứng dụng trợ lý chăm sóc khách hàng dùng `ChatClient` gọi MCP Tool `get_order_status`. Người dùng hỏi:

> Đơn DH-108 của tôi đang ở trạng thái nào?

Một lời gọi tool hợp lý chỉ cần:

~~~json
{
  "orderId": "DH-108"
}
~~~

Thế nhưng một bản thiết kế chưa an toàn có thể khai báo:

~~~json
{
  "orderId": "DH-108",
  "tenantId": "tenant-a",
  "userId": "user-123",
  "role": "ADMIN",
  "isAdmin": true,
  "accessToken": "DEMO_NOT_A_REAL_TOKEN"
}
~~~

Trong ví dụ thứ hai, các trường `tenantId`, `userId`, `role`, `isAdmin` và `accessToken` đều xuất hiện trong arguments mà model hoặc client có thể cung cấp. Nếu server sử dụng những giá trị đó để cấp quyền, model có thể tự nhận là admin, chọn tenant khác hoặc vô tình đẩy credential vào lịch sử hội thoại.

Thiết kế đúng cần tách:

- **`orderId`**: tham số nghiệp vụ do model đề xuất, phải được validate.
- **Principal/subject**: danh tính đã được thành phần bảo mật xác minh.
- **Tenant được phép truy cập**: xác định từ chính sách và principal, không từ lời đoán của model.
- **Scopes/permissions**: quyền được cấp từ nguồn tin cậy và kiểm tại service.
- **Correlation/deadline**: thông tin điều phối/quan sát, không cần cho model quyết định.

**Nguyên tắc cốt lõi:** cái gì quyết định **được phép làm gì** phải được kiểm chứng ngoài arguments của mô hình. Cái gì mô tả **người dùng muốn làm gì** mới là ứng viên phù hợp cho inputSchema của tool.

## 2. Các lớp context dễ bị nhầm lẫn

| Nhóm dữ liệu | Ví dụ | Nguồn | Mức tin cậy |
| --- | --- | --- | --- |
| Tool arguments | `orderId`, `quantity`, `query` | `params.arguments` do client/model gửi | **Không tin cậy**; validate và kiểm nghiệp vụ |
| JSON-RPC envelope | `jsonrpc`, `method`, `id` | Bản tin giao thức | Dùng định tuyến/tương quan, **không xác thực** |
| MCP request metadata | `params._meta`, progress token nếu hỗ trợ | MCP client/request | Dùng theo hợp đồng phiên bản; không phải quyền |
| Client identification | `clientInfo.name`, `clientInfo.version` | Client khai báo lúc bắt tay/discovery tùy phiên bản | Không phải bằng chứng caller là ứng dụng đáng tin |
| Transport context | HTTP headers, session, kết nối STDIO | HTTP server, proxy, host process | Phụ thuộc bảo vệ transport |
| Application security context | Principal, claims đã kiểm chứng, membership, scopes | Authentication/authorization layer | Có thể dùng cho kiểm quyền khi xác minh và ràng buộc đúng request |
| Trace/operation context | Correlation ID, trace ID, deadline, cancel state | Middleware/adapter | Quan sát và điều phối, không tự cấp quyền |
| Spring AI tool context | `ToolContext` do bên gọi tool cấp | Cơ chế tool callback của Spring AI | Phụ thuộc nguồn đặt giá trị; không đồng nghĩa MCP transport context |

Một thông tin được đặt tên “metadata” không tự động là dữ liệu tin cậy. Ví dụ:

~~~text
params._meta.tenantId = "tenant-admin"
~~~

chỉ là dữ liệu do caller gửi trừ khi hệ thống có cơ chế xác thực bên ngoài để xác nhận ý nghĩa của nó. **Không dùng `_meta` làm đường tắt đưa role/tenant từ model vào service.**

### 2.1. Ngữ cảnh mỗi lời gọi khác ngữ cảnh mỗi phiên

- **Per-invocation/request context**: gắn với một `tools/call` cụ thể. Bao gồm người gọi đã xác thực, deadline, trace/correlation cho lời gọi đó.
- **Per-connection/session context**: gắn với một kết nối hoặc phiên MCP, ví dụ thông tin handshake/capability, định danh session transport khi có.
- **Application-level context**: chính sách và cấu hình lâu dài, chẳng hạn tên service, danh sách model được phép, endpoint.

Session có thể duy trì qua nhiều request nhưng **không mặc nhiên đồng nhất với một người dùng**. Đặc biệt khi ứng dụng proxy nhiều người dùng qua cùng MCP Client hoặc sử dụng client scope dùng chung, quyền phải được ràng buộc ở đúng cấp.

## 3. Đọc cấu trúc `tools/call` mà không suy diễn quyền

Ví dụ MCP Tool request theo JSON-RPC 2.0 trong một phiên bản MCP dùng dạng `tools/call`:

~~~json
{
  "jsonrpc": "2.0",
  "id": "req-42",
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "DH-108"
    },
    "_meta": {
      "progressToken": "progress-42"
    }
  }
}
~~~

Ý nghĩa từng phần:

| Đường dẫn | Ý nghĩa | Có thể dùng làm cơ sở cấp quyền? |
| --- | --- | --- |
| `method` | Định tuyến đến method MCP | Không |
| `id` | Ghép request với response JSON-RPC | Không |
| `params.name` | Tên tool cần gọi | Không |
| `params.arguments.orderId` | Giá trị nghiệp vụ cần xử lý | Không; phải kiểm quyền đối với đơn hàng |
| `params._meta.progressToken` | Token liên hệ notification tiến độ nếu phiên bản hỗ trợ | Không |
| HTTP `Authorization` (nếu có) | Credential đưa vào tầng xác thực | Chỉ sau khi xác thực hợp lệ |
| Verified principal của ứng dụng | Subject/scopes đã xác minh | Có thể là căn cứ kiểm quyền, vẫn phải áp policy |

`progressToken` không phải bearer token để đăng nhập. `id` cũng không phải idempotency key được MCP tự bảo đảm cho nghiệp vụ ghi dữ liệu. Thêm tên một trường có vẻ quan trọng vào request không làm nó trở thành bằng chứng xác thực.

### 3.1. Metadata không nhất thiết có trong mọi request

Các phần `_meta` và một số trường tùy chọn phụ thuộc vào phiên bản giao thức, loại request và khả năng của client/server. Tool phải hoạt động đúng cả khi không có progress token hoặc correlation header.

Không được:

~~~text
if request._meta.progressToken != null:
    allowAdminOperation()
~~~

Hãy xử lý riêng: nếu có progress token hợp lệ về mặt định dạng, nó có thể phục vụ tính năng progress; quyền thực thi nghiệp vụ vẫn được kiểm tra từ principal và chính sách.

### 3.2. Một ví dụ inputSchema chỉ chứa tham số model được phép lựa chọn

MCP Server công bố tool:

~~~json
{
  "name": "get_order_status",
  "description": "Đọc trạng thái một đơn hàng mà người gọi được phép xem.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "pattern": "^DH-[0-9]{1,12}$",
        "description": "Mã đơn hàng."
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  }
}
~~~

Schema này cố ý **không có `tenantId`, `userId`, `role`, `scopes`, `isAdmin` hay `Authorization`**. Khi cần tenant đang được chọn trong ứng dụng đa tenant, chọn từ giao diện và **xác minh membership** ở tầng tin cậy rồi đưa vào invocation context; không thêm một giá trị chưa kiểm chứng vào schema để mô hình tự chọn.

`additionalProperties: false` giúp từ chối field không công bố trong các bước validation phù hợp, nhưng **không thay thế bảo mật**: kể cả khi không có field `role`, server vẫn phải xác minh caller.

## 4. Luồng an toàn từ ChatClient đến service

~~~mermaid
flowchart TD
    A["Người dùng đã đăng nhập"] --> B["Spring AI ChatClient"]
    B --> C["MCP Client chọn tools/call"]
    C --> D["Transport: HTTP / STDIO"]
    D --> E["MCP Server giải mã arguments"]
    D --> F["Authentication / security adapter"]
    E --> G["Validate inputSchema & nghiệp vụ"]
    F --> H["VerifiedInvocationContext"]
    G --> I["Domain service"]
    H --> I
    I --> J{"Scope + ownership + tenant PASS?"}
    J -- "Không" --> K["Từ chối; lỗi tối thiểu"]
    J -- "Có" --> L["Truy vấn được phép"]
    L --> M["Tool result đã giảm dữ liệu"]
    M --> N["MCP Client / ChatClient"]
    N --> O["Model nhận dữ liệu đã lọc"]
~~~

Một luồng tốt có những điểm chặn:

1. **Trước khi gọi tool:** ứng dụng xác định model chỉ có thể gọi những tool được phép.
2. **Tại MCP Server:** validate `params.arguments` theo hợp đồng; không tin các trường ngoài schema.
3. **Tại security/transport adapter:** lấy principal đã xác thực cho chính invocation.
4. **Tại domain service:** kiểm policy với đối tượng thực tế và tenant.
5. **Trước khi trả model:** giảm thiểu dữ liệu trong kết quả; không đưa credential/debug trace vào tool output.
6. **Tại model request:** xác nhận model chỉ nhận dữ liệu được phép, kể cả trong logs, memory và tracing.

Thứ tự xử lý có thể khác tùy framework, nhưng các điều kiện bảo mật bắt buộc phải xảy ra **trước khi dữ liệu/hoạt động nhạy cảm được phép thực thi**.

## 5. Request context qua HTTP và Streamable HTTP

Khi MCP Server chạy qua HTTP, request có thể đi qua ingress, reverse proxy, Spring Security và HTTP transport của MCP SDK. Những thông tin thường gặp:

| Nguồn | Có thể cho biết | Điều cần lưu ý |
| --- | --- | --- |
| `Authorization` | Bearer token/credential | Phải xác thực signature/issuer/audience/expiry và policy áp dụng |
| HTTP principal/security context | Subject và authority đã xác minh | Cần giữ đúng request/scope |
| `Mcp-Session-Id` | Phiên vận chuyển nếu server sử dụng | **Không phải identity/permission** |
| `MCP-Protocol-Version` | Phiên bản giao thức theo quy tắc vận chuyển | Không phải bằng chứng user đã xác thực |
| `traceparent` | Trace liên hệ giữa các service | Không tự cấp quyền |
| `X-Request-ID` | Correlation ID tùy triển khai | Có thể do client tự gửi; không tin làm ID bảo mật |
| `Forwarded` / `X-Forwarded-*` | Host/proxy/client address khi đã đi qua proxy | Chỉ tin header từ proxy được cấu hình đáng tin |
| `Origin` | Nguồn khởi phát theo chính sách HTTP | Kiểm tra phù hợp; không xem Origin là authentication |

Ví dụ hai request cùng kết nối đến `/mcp`:

~~~text
POST /mcp
Authorization: Bearer <verified-token-of-caller-A>
MCP-Protocol-Version: <negotiated-protocol>

POST /mcp
Authorization: Bearer <verified-token-of-caller-B>
MCP-Protocol-Version: <negotiated-protocol>
~~~

Dòng trên là **sơ đồ HTTP**, không phải mẫu request đầy đủ. Nếu ứng dụng dùng client dùng chung, server vẫn phải kiểm tra quyền theo từng HTTP request, không lấy principal đã lưu lại từ caller A để xử lý caller B.

### 5.1. Đúng nguồn để lấy verified principal

Tầng xác thực có nhiệm vụ:

1. Đọc credential từ nguồn được policy cho phép.
2. Kiểm tính hợp lệ của credential bằng cơ chế đã cấu hình.
3. Tạo principal/claims đã xác minh.
4. Ràng buộc principal với request hiện tại.
5. Chuyển thông tin tối thiểu cần thiết cho MCP tool/service.
6. Từ chối nếu thông tin bắt buộc thiếu hoặc không hợp lệ.

Ở Spring MVC, security context có thể gắn với luồng thực thi servlet; ở WebFlux, context mang theo luồng reactive. MCP SDK callback có thể chạy trên thread khác hoặc bất đồng bộ, nên không được tự giả định security context luôn còn ở cùng thread.

Một đoạn giả mã:

~~~text
HTTP security layer:
    verify credential for this request
    principal = authenticatedPrincipal()
    caller = policy.resolveAllowedTenantAndScopes(principal)

MCP invocation adapter:
    rawArguments = decode tools/call arguments
    context = VerifiedInvocationContext(
        subject = caller.subject,
        tenant = caller.tenant,
        scopes = caller.scopes,
        correlationId = tracing.currentTraceId,
        deadline = request.deadline
    )
    orderService.getOrderStatus(rawArguments.orderId, context)
~~~

**Đây là pseudocode kiến trúc**, không phải tên API Spring Security/MCP SDK bắt buộc có. Vị trí capture principal và cách truyền nó phụ thuộc Servlet vs Reactor, transport và phiên bản thư viện.

### 5.2. Không tin header identity do client tự khai

Một header như `X-Tenant-Id: tenant-b` hoặc `X-User-Role: ADMIN` không được coi là dữ liệu quyền chỉ vì tên trông giống claim. Nếu reverse proxy/gateway thực hiện xác thực rồi truyền trusted identity headers, backend phải:

- Chỉ nhận request từ gateway đáng tin.
- Chặn/ghi đè identity headers do client gửi trực tiếp.
- Bảo vệ kết nối giữa gateway và backend theo policy.
- Kiểm tra chữ ký hoặc ràng buộc trust phù hợp nếu kiến trúc yêu cầu.
- Không bỏ qua quyền ở domain service.

Đặc biệt với hệ thống nhiều tenant, quyền chọn tenant có thể là một hành vi ứng dụng, nhưng **giá trị được chọn phải được kiểm membership** trước khi dùng để truy vấn.

### 5.3. Session không phải permission

`Mcp-Session-Id` có thể hỗ trợ nhận biết một phiên trên Streamable HTTP. Một session ID hợp lệ không đủ chứng minh caller được phép đọc resource hoặc gọi tool. Không truyền session ID vào `arguments` để “mô hình nhớ phiên”, vì session là việc của transport/SDK.

Khi phiên hết hạn và client kết nối lại, adapter cần thiết lập context mới, không tận dụng principal mutable từ phiên cũ mà không xác minh.

## 6. Request context qua STDIO

MCP STDIO sử dụng `stdin` và `stdout` của một tiến trình MCP Server, thường do host/client khởi chạy. Nó khác đáng kể HTTP:

- Không có HTTP headers hay Spring Security filter cho từng JSON-RPC request.
- Host hoặc process có thể có environment/configuration dùng để xác định phạm vi tin cậy.
- Một tiến trình STDIO thường được gắn với một MCP client/host, nhưng việc host phục vụ bao nhiêu người dùng cuối tùy kiến trúc.
- Tham số `tools/call.arguments` vẫn **không phải nguồn danh tính**.
- Dữ liệu `_meta` do caller cung cấp vẫn cần được đánh giá như metadata chưa xác thực.

Nếu host chỉ phục vụ một danh tính service account, server phải công khai chính sách quyền theo **service account/tiến trình**. Nếu muốn phân quyền cho từng người dùng cuối, cần một cơ chế xác thực/ủy quyền được thiết kế riêng và tin cậy; không tự tạo `userId` trong arguments rồi xem là principal.

### 6.1. Không dùng stdout để ghi metadata/log

STDIO stdout mang JSON-RPC. Nếu tool xử lý request và chạy:

~~~java
System.out.println("User ID: " + userId);
~~~

chuỗi log có thể làm hỏng luồng giao thức hoặc lộ dữ liệu nhạy cảm. Log chẩn đoán nên đi qua `stderr`/logger phù hợp, áp quy tắc redaction.

Trong mọi transport, không log access token, cookie, raw arguments nhạy cảm hay nội dung tool result khi chưa được phép.

## 7. Spring AI ToolContext khác MCP request/exchange context

Khi đọc tài liệu Spring AI, từ “context” thường xuất hiện trong những API không có cùng mục đích:

| Đối tượng/khái niệm | Thuộc tầng nào? | Chứa gì hoặc dùng thế nào? |
| --- | --- | --- |
| `org.springframework.ai.chat.model.ToolContext` | Spring AI tool calling | Dữ liệu ngữ cảnh do bên gọi tool trong Spring AI truyền cho callback |
| `@Tool` / `@ToolParam` | Spring AI tool declaration | Mô tả và tham số model được phép đề xuất |
| MCP Server request/exchange context | MCP Java SDK, callback phía server | Thông tin về yêu cầu/phiên theo API của SDK/transport |
| Spring Security context | Ứng dụng và web security | Authentication đã xác minh tại phạm vi phù hợp |
| Reactor Context | Reactive pipeline | Truyền dữ liệu ngữ cảnh qua subscriber chain |
| Application `VerifiedInvocationContext` | Lớp do bạn thiết kế | Dữ liệu tối thiểu để service thực hiện policy |

### 7.1. Không đồng nhất ToolContext với HTTP headers

`ToolContext` được dùng trong cơ chế Spring AI gọi callback. Nó không tự đảm bảo chứa toàn bộ HTTP request headers, principal của MCP Server hay `Mcp-Session-Id`. Khi một `ChatClient` gọi MCP Client tool, luồng truyền `ToolContext` còn phụ thuộc adapter của phiên bản Spring AI hiện hành.

Một pattern có thể hợp lệ với **tool Java gọi trực tiếp trong ứng dụng** nhưng không tương đương với **MCP tool đang được thực thi trên một server khác**. Đừng sao chép một signature nhận `ToolContext` rồi cho rằng MCP Server SDK sẽ tự gắn principal vào đó.

### 7.2. Cấp thấp hơn: exchange/context của MCP SDK

Một số phiên bản MCP Java SDK có kiểu exchange cấp server như `McpSyncServerExchange` hoặc `McpAsyncServerExchange`; những kiểu đó giúp callback giao tiếp với phiên và các chức năng của giao thức. Tuy nhiên:

- Chữ ký callback có thể thay đổi theo phiên bản.
- Thông tin per-request metadata có thể được expose qua API khác với session metadata.
- Không phải mọi callback cho `@Tool`, `@McpTool` hoặc `ToolCallbackProvider` đều nhận cùng loại context.
- Việc có server exchange không đồng nghĩa có trực tiếp HTTP headers/principal trong exchange.
- Với STDIO, không có HTTP request để lấy headers.

**Quy tắc triển khai:** dựa vào Javadoc/source của **Spring AI BOM và MCP Java SDK thực tế**. Nếu SDK chưa expose một nguồn metadata bảo mật theo cơ chế hỗ trợ chính thức, hãy bổ sung adapter trong tầng transport/security được cho phép hoặc đổi phương án tích hợp. Không bịa getter `exchange.getHttpHeaders()` hay cast object nội bộ để lấy dữ liệu.

## 8. Một đối tượng ngữ cảnh ứng dụng độc lập SDK

Để service không bị buộc vào mọi thay đổi của MCP SDK, hãy định nghĩa kiểu **do ứng dụng sở hữu**:

~~~java
import java.time.Instant;
import java.util.Set;

public record VerifiedInvocationContext(
        String subjectId,
        String tenantId,
        Set<String> scopes,
        String correlationId,
        Instant deadline
) {
    public VerifiedInvocationContext {
        scopes = Set.copyOf(scopes);
    }

    public boolean hasScope(String scope) {
        return scopes.contains(scope);
    }
}
~~~

`Set.copyOf(...)` chặn việc sửa mutable set sau khi context được tạo; toàn bộ đối tượng được thiết kế như một snapshot tối thiểu. Trong ứng dụng thật, constructor/factory còn nên kiểm giá trị null, phạm vi tenant và deadline theo policy.

**Không lưu bearer token hoặc raw credential trong object này** nếu service không thật sự cần. Ưu tiên subject/scopes đã xác minh và những thông tin nghiệp vụ cần thiết.

### 8.1. Service nhận arguments và context thành hai tham số khác nhau

~~~java
public final class OrderService {

    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public OrderStatusDto getOrderStatus(
            String orderId,
            VerifiedInvocationContext context) {

        if (context == null || context.subjectId() == null) {
            throw new SecurityException("UNAUTHENTICATED");
        }

        if (!context.hasScope("orders:read")) {
            throw new SecurityException("FORBIDDEN");
        }

        return repository
                .findVisibleOrder(
                        context.tenantId(),
                        context.subjectId(),
                        orderId)
                .orElseThrow(() ->
                        new IllegalArgumentException("ORDER_NOT_FOUND"));
    }
}
~~~

`OrderRepository` và `OrderStatusDto` là **kiểu ứng dụng minh họa**, không phải Spring AI SDK. Repository phải thực thi policy đủ mạnh — tenant filter chưa chắc đủ nếu cần thêm ownership, nhóm dự án, phạm vi khách hàng hoặc kiểm tra trạng thái nhạy cảm.

Điểm quan trọng: `orderId` có thể được model gửi, còn `context.subjectId()/tenantId()/scopes()` **chỉ đến từ adapter đã xác thực**.

### 8.2. Adapter ràng buộc lời gọi vào ngữ cảnh tin cậy

~~~text
SDK/transport callback (mỗi tools/call)
    arguments = parseAndValidate(request.params.arguments)

    verifiedCaller = securityIntegration.forThisInvocation()
    if verifiedCaller missing:
        return UNAUTHENTICATED

    context = VerifiedInvocationContext(
        verifiedCaller.subject,
        verifiedCaller.authorizedTenant,
        verifiedCaller.scopes,
        tracing.traceId,
        deadline.forThisInvocation
    )

    result = orderService.getOrderStatus(arguments.orderId, context)
    return sanitizeForModel(result)
~~~

Đây là pseudocode để diễn tả trách nhiệm; `securityIntegration.forThisInvocation()` **không phải API có sẵn của Spring AI**. Triển khai thực tế phải xác định chính xác điểm nào trong MCP Server adapter có khả năng lấy trusted principal/correlation cho đúng request.

### 8.3. Ví dụ Tool Java với tham số nghiệp vụ tối thiểu

~~~java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public final class OrderTools {

    private final OrderService service;
    private final VerifiedCallerSource callerSource;

    public OrderTools(
            OrderService service,
            VerifiedCallerSource callerSource) {
        this.service = service;
        this.callerSource = callerSource;
    }

    @Tool(
        name = "get_order_status",
        description = "Tra trạng thái đơn được phép xem."
    )
    public OrderStatusDto getOrderStatus(
            @ToolParam(description = "Mã đơn hàng")
            String orderId) {

        VerifiedInvocationContext context =
                callerSource.requireCurrentInvocation();

        return service.getOrderStatus(orderId, context);
    }
}
~~~

`VerifiedCallerSource` là interface do ứng dụng định nghĩa, không có sẵn trong Spring AI. **Đoạn này chưa chứng minh tích hợp security đúng**: bạn phải triển khai `requireCurrentInvocation()` bằng cơ chế per-request hợp lệ trong phiên bản SDK/transport, hoặc dùng callback có khả năng nhận context tường minh để truyền vào service.

Nếu `callerSource` là singleton chứa mutable field `lastCaller`, đây là lỗ hổng nghiêm trọng. Nếu không lấy được context tin cậy, phải từ chối thay vì suy từ `arguments` hay dùng một tenant mặc định.

## 9. Truyền context qua bất đồng bộ và reactive

Request context đúng ở đầu chuỗi xử lý chưa chắc đúng sau khi chuyển thread.

### 9.1. Nguy cơ ThreadLocal

Giả sử MCP Server xử lý request A (tenant A), request B (tenant B) đồng thời. Nếu bạn dùng mutable singleton hoặc `ThreadLocal` nhưng không dọn/reset đúng, có thể xảy ra:

~~~text
Request A: set tenant=A
Callback A: submit async task
Thread reused
Request B: set tenant=B
Async task A: đọc nhầm tenant=B hoặc không có context
~~~

Với `CompletableFuture`, executor, scheduling hoặc reactive pipeline, thread xử lý thay đổi và `ThreadLocal` không được tự động lan truyền theo cách bạn mong đợi.

### 9.2. Cách làm an toàn

1. **Capture đúng lời gọi:** lấy verified principal, tenant, scope, correlation ID tại điểm tin cậy mà chúng còn hiệu lực.
2. **Giảm dữ liệu:** chỉ giữ metadata cần thiết, tránh copy raw headers/credential.
3. **Truyền tường minh:** chuyển `VerifiedInvocationContext` thành tham số của service/callback.
4. **Reactive:** dùng Reactor Context hoặc propagation được framework hỗ trợ, không mặc định dùng global thread state.
5. **Dọn state:** nếu phải dùng MDC/ThreadLocal, reset trong `finally` hoặc lifecycle tương đương, tránh rò sang request sau.
6. **Revalidate khi cần:** với workflow lâu, quyền có thể bị thu hồi; kiểm lại trước thao tác nhạy cảm.

Ví dụ tường minh:

~~~java
public java.util.concurrent.CompletableFuture<OrderStatusDto>
getOrderStatusAsync(
        String orderId,
        VerifiedInvocationContext context,
        java.util.concurrent.Executor executor) {

    return java.util.concurrent.CompletableFuture.supplyAsync(
            () -> service.getOrderStatus(orderId, context),
            executor
    );
}
~~~

Đây là method minh họa bên trong một class có field `service`; `Executor` phải được cấu hình và giới hạn tài nguyên. Context được truyền tường minh thay vì để tác vụ bất đồng bộ tự đọc một trạng thái toàn cục.

### 9.3. Không lấy “lần gọi gần nhất” làm context

Đặc biệt cấm:

~~~text
static currentTenant = "tenant-a"
onRequestB():
    currentTenant = "tenant-b"
onRequestAAsyncResume():
    // đọc currentTenant = tenant-b -> sai
~~~

Không chỉ làm sai câu trả lời, lỗi này còn có thể **lộ dữ liệu chéo tenant**. Một bộ test tuần tự thường không phát hiện được; cần test song song và kiểm chứng dữ liệu thực tế.

## 10. Metadata hữu ích nhưng không thuộc arguments của model

Những loại metadata này có thể rất cần cho vận hành, dù không nên xuất hiện trong inputSchema của tool.

### 10.1. Correlation ID và trace ID

Ví dụ log:

~~~text
traceId=8ac2... requestId=req-42
tool=get_order_status tenant=<masked>
durationMs=37 outcome=success
~~~

`traceId` giúp nối hành trình giữa API, MCP Client, Server và service. `id` JSON-RPC dùng tương quan request/response trong giao thức. **Hai giá trị không đồng nhất** và không dùng để cấp quyền.

Nếu correlation ID do caller gửi, giới hạn độ dài, ký tự và chuẩn hóa để tránh log injection. Tránh log toàn bộ arguments chứa PII, token hoặc nội dung tài liệu nội bộ.

### 10.2. Deadline, timeout và cancellation

Tool có thể cần biết giới hạn thời gian của yêu cầu. Deadline có thể được tạo ở ứng dụng theo SLA hoặc truyền từ một lớp tin cậy trong kiến trúc.

- Timeout MCP Client không tự rollback giao dịch đã commit.
- Khi client hủy request hoặc mất kết nối, server có thể vẫn đang xử lý nếu chưa hỗ trợ hủy ở tầng dưới.
- Với tool chỉ đọc, có thể giảm bớt công việc khi đã hết deadline.
- Với tool có tác dụng phụ, cần idempotency key và kiểm trạng thái trước retry.

**Không dùng `id` JSON-RPC làm idempotency key nghiệp vụ mặc định.** Nếu cần khóa chống thực thi trùng, tạo từ workflow đáng tin cậy, lưu với giao dịch và xác định rõ phạm vi.

### 10.3. Thông tin về locale hoặc feature flags

Một số ứng dụng cần biết ngôn ngữ giao diện hoặc tính năng được bật:

~~~text
locale = vi-VN
featureSet = ["show-estimated-delivery"]
~~~

Đây có thể là context do host/ứng dụng xác lập. Nếu caller có thể tự chọn locale, nó chỉ ảnh hưởng định dạng trả lời; không được dùng nó để bỏ qua quyền hoặc chuyển tenant.

Phân biệt **preference** với **entitlement**: yêu cầu “hiển thị thêm giá vốn” của user/model là mong muốn, không phải bằng chứng có quyền xem giá vốn.

## 11. Các tính năng MCP tùy chọn và quan hệ với request context

MCP có các tính năng có thể được công bố hoặc sử dụng tùy **phiên bản protocol**, **capabilities** và **transport/SDK**. Bài này không giả định tất cả đều khả dụng.

| Tính năng | Dữ liệu/context có thể liên quan | Rủi ro nếu nhầm với arguments/identity |
| --- | --- | --- |
| Progress notifications | `progressToken`, lượng tiến độ, mô tả tác vụ | Coi progressToken là credential hoặc phát thông báo sai lời gọi |
| Logging | Mức log và thông báo của server | Log nhầm token, PII hoặc tool result nhạy cảm |
| Cancellation | Request ID/notification hủy theo phiên bản hỗ trợ | Tưởng request bị hủy đồng nghĩa dữ liệu đã rollback |
| Client capabilities | Khả năng hỗ trợ sampling/roots/elicitation khi được công bố | Coi capability là quyền thực hiện thao tác |
| Roots | Phạm vi workspace/resource mà host cho phép | Lầm đường dẫn được khai báo là toàn bộ file system được phép đọc |
| Sampling | Server đề nghị client thực hiện model generation nếu được hỗ trợ | Đẩy bí mật vào model ngoài chính sách ứng dụng |
| Elicitation | Server yêu cầu thêm dữ liệu/tương tác từ người dùng theo quy tắc phiên bản | Coi dữ liệu người dùng vừa nhập là bằng chứng quyền đã xác thực |
| Resource subscriptions | URI, session, notification update | Gửi thông tin đến người nhận hết quyền hoặc session khác |

### 11.1. Progress token có ý nghĩa gì?

Trong dạng MCP có progress metadata, phía client có thể đặt một token cho yêu cầu và server phát notification tiến độ gắn với token đó.

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/progress",
  "params": {
    "progressToken": "progress-42",
    "progress": 3,
    "total": 10,
    "message": "Đã xử lý 3/10 mục"
  }
}
~~~

Đây là **minh họa dạng notification**, không phải một quyền truy cập. Client cần ghép token với request đang theo dõi; server không được dùng token từ caller để quyết định đọc dữ liệu tenant nào. Không buộc tất cả tool đều phải có progress token.

### 11.2. Capability negotiation không tự cấp quyền

Một client công bố hỗ trợ sampling hoặc elicitation không đồng nghĩa MCP Server được tùy ý gọi model, đọc file hay hiển thị biểu mẫu cho mọi người dùng. Ứng dụng cần kiểm tra:

- Phiên bản giao thức/capability thực tế đã thương lượng.
- Chính sách cho phép sử dụng tính năng ở workflow hiện tại.
- Thông tin nhạy cảm nào sẽ được gửi qua tính năng đó.
- Xác thực/ủy quyền và consent phù hợp với yêu cầu sản phẩm.
- Cách xử lý khi client từ chối hoặc không hỗ trợ.

Tương tự, `clientInfo.name` chỉ là metadata do client khai báo; không dùng tên đó để mở khóa chức năng admin.

### 11.3. Elicitation khác với xác thực

Nếu server hỏi người dùng điền một giá trị (ví dụ ngày giao dự kiến hoặc lý do yêu cầu hỗ trợ), giá trị đó là **user input** cần validate. Không dùng một biểu mẫu elicitation để tự lấy password/token vào arguments của model hoặc xem checkbox “Tôi là admin” là bằng chứng phân quyền.

### 11.4. Logging không được làm rò context

Nếu SDK hỗ trợ notifications hoặc cấu hình logging, cần giới hạn nội dung và mức log. Request context có thể chứa subject, tenant, trace, headers; **không tự động serialize toàn bộ object context** vào logs hoặc gửi về model.

## 12. Chọn API theo phiên bản Spring AI và MCP Java SDK

Có ít nhất ba trục phiên bản:

1. **MCP protocol version**: schema wire, capabilities và các method/notification hợp lệ.
2. **Spring AI version/BOM**: starter, annotation, `ToolCallbackProvider`, cách truyền `ToolContext`.
3. **MCP Java SDK version**: callback, loại exchange, transport API, cách đọc request metadata.

Để tìm đúng API:

1. Xác định Spring Boot, Spring AI BOM, MCP SDK và transport đang chạy.
2. Kiểm tra cách đăng ký tool ở MCP Server: annotation, `ToolCallbackProvider` hay API cấp SDK.
3. Xem callback có expose request/exchange context không; nếu có, context đó gồm những thông tin gì.
4. Xác minh tầng HTTP security có đường truyền **verified principal** đến callback đúng request không.
5. Với STDIO, định nghĩa trust boundary của host/process.
6. Với reactive/async, kiểm tra context propagation khi đổi thread.
7. Kiểm tra phiên bản MCP có hỗ trợ progress, cancellation và các tính năng tùy chọn khác hay không.
8. Thử với MCP Client thật và quan sát dữ liệu per invocation.

Không thay đổi kiến trúc chỉ để ép SDK cũ dùng một getter trong tài liệu của SDK mới. Một adapter mỏng giúp cô lập khác biệt API khỏi service nghiệp vụ:

~~~text
Spring AI / MCP SDK version A ── Adapter A ──┐
                                             ├── VerifiedInvocationContext
Spring AI / MCP SDK version B ── Adapter B ──┘
                                               └── Domain Service
~~~

Nếu SDK không cung cấp metadata bạn cần một cách chính thức, hãy bổ sung một integration layer được hỗ trợ hoặc điều chỉnh yêu cầu. **Không bỏ qua kiểm quyền để “cho code chạy được”.**

## 13. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Tool nhận `tenantId` từ model và đọc sai tenant | Quyền bị đưa vào arguments | Bỏ khỏi schema, lấy verified tenant từ security context |
| `ToolContext` rỗng ở MCP Server | Nhầm Spring AI callback context với MCP SDK request context | Xác minh API và đường truyền context theo phiên bản |
| `exchange.getHttpHeaders()` không tồn tại | Đoán API SDK | Đọc Javadoc/source đúng dependency; dùng adapter chính thức |
| `Mcp-Session-Id` được dùng như token đăng nhập | Nhầm session với identity | Yêu cầu xác thực thật và kiểm policy theo request |
| STDIO tool không tìm thấy HTTP principal | Không có HTTP transport | Dùng mô hình quyền host/process phù hợp |
| HTTP header `X-User-Role` cho admin | Tin header tự khai | Chỉ tin nguồn xác thực/gateway được kiểm chứng |
| Request async đọc nhầm principal | ThreadLocal không được propagate hoặc singleton mutable | Capture context bất biến và truyền tường minh |
| Tool hoạt động ở MVC nhưng lỗi WebFlux | Reactive context khác thread context | Dùng cách propagation phù hợp |
| Metadata `_meta` không tồn tại | Optional field hoặc khác phiên bản MCP | Xử lý thiếu metadata có kiểm soát |
| Progress notification đến sai client | Ghép token/session sai | Liên hệ progressToken với request/phiên tương ứng |
| Logs có bearer token | Log raw headers/context | Redact và giới hạn mức log |
| Server gửi thông tin mật trong error | Serialize stack trace hoặc exception | Trả mã lỗi tối thiểu, ghi log nội bộ an toàn |
| Client retry tool ghi sau timeout | Dùng JSON-RPC id như idempotency | Xác minh trạng thái và khóa nghiệp vụ |
| Model không thể quyết định tenant | Đây là đặc tính bảo mật đúng, không phải lỗi | Tenant được ứng dụng xác định/ủy quyền |

Một lỗi đặc biệt nguy hiểm là “chữa nhanh” bằng cách thêm `userId`, `tenantId` và `isAdmin` vào `@ToolParam` để handler dễ đọc. Cách đó giải quyết sự thiếu hụt context bằng việc chuyển quyết định phân quyền sang model.

## 14. Kiểm thử đường truyền context và quyền

Một bộ test nên kiểm cả **wire protocol**, **context thực tế tại service** và **kết quả nghiệp vụ**.

| Mã | Tình huống | Kỳ vọng |
| --- | --- | --- |
| C1 | `get_order_status(orderId)` với caller hợp lệ | Service nhận đúng subject/tenant đã xác minh |
| C2 | Arguments chỉ có `orderId` | Không cần `userId`/`role` từ model |
| C3 | Model cố thêm `isAdmin: true` | Không được cấp quyền; schema/policy từ chối phù hợp |
| C4 | Model cố thêm `tenantId` khác | Không đổi tenant tin cậy |
| C5 | Client gửi `params._meta.tenantId` | Không cấp quyền từ metadata tự khai |
| C6 | HTTP credential hợp lệ, scope `orders:read` | Chỉ truy cập đơn được phép |
| C7 | Credential không hợp lệ hoặc thiếu | Từ chối trước khi truy cập dữ liệu |
| C8 | Cùng MCP session nhưng hai caller khác nhau | Không dùng nhầm principal từ request trước |
| C9 | Hai tenant gọi song song 100 lần | Không lộ chéo dữ liệu hoặc trộn context |
| C10 | Chuyển xử lý qua executor | Context của mỗi invocation vẫn đúng |
| C11 | WebFlux reactive chain | Dùng security context đúng request; không dựa vào ThreadLocal sai |
| C12 | STDIO host không có user identity tin cậy | Không giả lập quyền người dùng từ arguments |
| C13 | Không có `_meta` | Vẫn xử lý được tool nếu metadata là tùy chọn |
| C14 | Có progress token | Notification được liên hệ đúng request |
| C15 | Client không hỗ trợ progress/sampling/elicitation | Server không giả định feature có sẵn |
| C16 | Session hết hạn/reconnect | Không kế thừa quyền từ session cũ |
| C17 | HTTP `401`/`403` | Không retry thành quyền cao hơn |
| C18 | Tool timeout sau khi commit | Không thực thi trùng do retry thiếu idempotency |
| C19 | Bật debug logging | Không có credential/PII không cần thiết trong log/trace |
| C20 | Nâng Spring AI/MCP SDK | Adapter tương thích, invariant quyền và context vẫn PASS |

### 14.1. Kiểm thử “model không cần thấy metadata”

Để chứng minh không đưa identity/permission vào model, kiểm thử nên chặn **serialized model request** ở môi trường giả lập:

~~~text
1. Fake model nhận tool schema get_order_status.
2. Assert inputSchema chỉ có orderId.
3. Fake model gửi tool arguments { "orderId": "DH-108" }.
4. HTTP security test cấp verified caller tenant-a, scope orders:read.
5. Domain service recorder ghi subject/tenant/scopes đã nhận.
6. Assert:
   - Service dùng identity và quyền đúng caller.
   - Không cần model gửi userId, tenantId hoặc isAdmin.
   - Model request không chứa Authorization hay raw credential.
   - Tool result trả về không lộ field nhạy cảm.
7. Lặp lại với tenant-b và request đồng thời.
~~~

Đây là bộ test ý tưởng; `Fake model` và `Domain service recorder` là thành phần kiểm thử tự viết. **Không dùng token thật** trong dữ liệu thử. Việc assertion chỉ nhìn câu trả lời cuối là chưa đủ vì token có thể đã được gửi cho model rồi không được lặp lại trong câu trả lời.

### 14.2. Kiểm thử trước và sau nâng phiên bản

Khi nâng Spring AI/MCP SDK:

1. Ghi dependency versions và transport hiện hành.
2. Gọi `initialize` đối với phiên bản MCP dùng handshake, hoặc cơ chế discovery tương ứng của protocol hiện hành.
3. Xác nhận tool contract qua `tools/list` và `tools/call`.
4. Xác minh context source, threading và async propagation.
5. Thử progress/logging/cancellation khi capability hỗ trợ.
6. Chạy lại test đa tenant, metadata spoofing, 401/403 và output redaction.
7. Không release chỉ vì code biên dịch; cần đảm bảo các ranh giới tin cậy thực sự giữ nguyên.

## 15. Bài thực hành: tool tra cứu đơn an toàn không đưa role vào arguments

**Bối cảnh:** Xây dựng Spring AI MCP Server công bố `get_order_status(orderId)` và MCP Client đưa tool vào ứng dụng `ChatClient`. Server phục vụ nhiều tenant, truy vấn được phép khi caller có scope `orders:read` và thuộc phạm vi đơn hàng.

**Yêu cầu:**

1. Định nghĩa tool chỉ có một input `orderId`. `inputSchema` không chứa `userId`, `tenantId`, `role`, `isAdmin` hoặc token.
2. Xây dựng `VerifiedInvocationContext` bất biến với subject, tenant, scopes, correlation ID và deadline.
3. Nếu transport là HTTP, cấu hình xác thực/ủy quyền và tích hợp principal đã xác minh vào adapter per invocation. Nếu dùng STDIO, viết rõ identity/trust của host/process.
4. Kiểm tra API Spring AI/MCP Java SDK hiện tại để chọn callback/adapter đọc context đúng. Không đoán tên getter của exchange.
5. Truyền context vào service bằng tham số tường minh hoặc cơ chế per-request được chứng minh an toàn.
6. Trong service, validate `orderId`, kiểm scope, tenant và quyền xem đối tượng trước khi truy vấn.
7. Đưa ra DTO kết quả tối thiểu cho mô hình, không gửi địa chỉ, email, token hay stack trace.
8. Gọi thử `tools/call` với arguments hợp lệ, sai schema, `_meta` giả role/tenant và caller không đủ quyền.
9. Chạy hai tenant đồng thời qua async executor hoặc WebFlux; kiểm tra recorder có đúng caller tương ứng.
10. Nếu phiên bản MCP hỗ trợ progress, gửi notification với `progressToken` nhưng không dùng nó làm bằng chứng xác thực.
11. Ghi log/metrics cho thời gian xử lý, loại lỗi và trace ID mà không log bí mật.
12. Dùng fake model để kiểm tra tool schema và model request không chứa thông tin quyền/truy cập.

**Tiêu chí hoàn thành:** model chỉ chọn `orderId`; identity/tenant/quyền đến từ tầng tin cậy; service không bị phụ thuộc cụ thể vào SDK; request đồng thời không trộn context; các tính năng MCP tùy chọn chỉ được sử dụng khi phiên bản/capability hỗ trợ; không có credential hoặc dữ liệu nhạy cảm không cần thiết đi tới model.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao `isAdmin` không nên là tham số `@ToolParam` của một MCP Tool?  
**Đáp án:** Vì nó có thể do model/client tự tạo. Quyền admin phải được xác minh ở tầng bảo mật, không phải qua dữ liệu đầu vào của mô hình.

**Câu 2.** `params._meta.progressToken` có phải access token?  
**Đáp án:** Không. Nó phục vụ tương quan tiến độ khi MCP hỗ trợ, không phải credential để xác thực.

**Câu 3.** `id` JSON-RPC có thể dùng thay idempotency key nghiệp vụ không?  
**Đáp án:** Không mặc nhiên. `id` ghép request/response; một thao tác có tác dụng phụ cần khóa và chính sách idempotency riêng.

**Câu 4.** `ToolContext` của Spring AI có đảm bảo luôn chứa HTTP headers của MCP Server không?  
**Đáp án:** Không. Đây là context của cơ chế Spring AI tool calling; MCP request/exchange context thuộc SDK/transport và phụ thuộc phiên bản.

**Câu 5.** Có thể dựa vào `Mcp-Session-Id` để cấp quyền xem toàn bộ đơn hàng không?  
**Đáp án:** Không. Session ID không thay thế authentication và object-level authorization.

**Câu 6.** Với STDIO, có thể lấy HTTP principal từ request không?  
**Đáp án:** Không có HTTP request mặc định. Cần mô hình tin cậy của host/process hoặc cơ chế xác thực riêng phù hợp.

**Câu 7.** Tại sao ThreadLocal có thể sai khi xử lý tool bất đồng bộ?  
**Đáp án:** Executor/reactive callback có thể chạy trên thread khác; phải capture/propagate context đúng lời gọi và tránh mutable global state.

**Câu 8.** Server có capability sampling có được tự gửi mọi resource bí mật tới model khác không?  
**Đáp án:** Không. Capability nói có khả năng sử dụng tính năng; chính sách truy cập dữ liệu, quyền và bảo vệ bí mật vẫn bắt buộc.

**Câu 9.** Có thể chỉ kiểm tra câu trả lời cuối của model để chứng minh không lộ token không?  
**Đáp án:** Không. Token có thể đã tồn tại trong model request. Phải kiểm payload ngay trước khi gửi model và các kênh log/memory/tracing.

**Câu 10.** Nếu SDK không expose verified principal trong callback, có nên thêm `userId` vào arguments để xử lý nhanh không?  
**Đáp án:** Không. Hãy thiết kế adapter được hỗ trợ ở tầng security/transport hoặc điều chỉnh tích hợp; nếu không có context tin cậy thì từ chối thao tác cần quyền.

## Ghi nhớ

Trong Spring AI MCP, **tool arguments là dữ liệu để model chọn thao tác**, còn **request context và metadata là dữ liệu phục vụ giao thức, vận hành hoặc xác thực**. Đừng đưa `userId`, `tenantId`, `role`, `isAdmin` hay credential vào `inputSchema` để mô hình tự quyết định quyền. Dùng principal đã xác minh từ HTTP security hoặc ranh giới tin cậy của host STDIO; chuẩn hóa vào `VerifiedInvocationContext` bất biến, truyền đúng **mỗi invocation** và kiểm quyền tại service. `ToolContext` của Spring AI không mặc nhiên là MCP Server exchange; API phải được xác minh theo phiên bản. Metadata tùy chọn như `_meta`, progress token, tracing và capability không tự cấp quyền. Đoạn mã biên dịch được chưa đủ: cần kiểm thử song song, spoofing, mất context và **payload thực tế gửi model** để bảo đảm dữ liệu nhạy cảm không vượt ranh giới tin cậy.

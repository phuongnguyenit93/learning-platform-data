# Tiếp cận request context và metadata theo API của phiên bản

> **Chương:** Hiện thực và đăng ký công cụ phía server  
> **Module:** SPRING_AI_MCP  
> **Bối cảnh:** Spring AI triển khai Model Context Protocol (MCP) để ứng dụng AI truy cập công cụ, tài nguyên và prompt qua một hợp đồng thống nhất. Khi viết MCP Server, ngoài đối số của tool, người phát triển còn cần hiểu **ngữ cảnh lời gọi** và **metadata** để kiểm soát quyền truy cập, truy vết và xử lý lỗi. API tiếp cận ngữ cảnh có thể khác nhau giữa các phiên bản Spring AI và MCP Java SDK.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **arguments của tool**, **metadata giao thức**, **ngữ cảnh phiên/transport** và **ngữ cảnh tin cậy của ứng dụng**.
2. Xác định thông tin nào lấy từ `tools/call`, JSON-RPC, `initialize`, HTTP headers hoặc môi trường chạy STDIO.
3. Hiểu sự khác biệt giữa `ToolContext` của Spring AI và ngữ cảnh/exchange của MCP Server SDK; không nhầm API phía client với API phía server.
4. Thiết kế một lớp chuyển đổi metadata sang ngữ cảnh nghiệp vụ để giảm phụ thuộc phiên bản thư viện.
5. Truyền danh tính, tenant, correlation ID, thời hạn và trạng thái hủy đúng cách qua luồng xử lý đồng bộ hoặc bất đồng bộ.
6. Xây dựng kiểm thử xác minh việc truy cập ngữ cảnh và quyền thực thi tool trên các transport cũng như phiên bản thư viện được hỗ trợ.

## 1. Vì sao một tool cần request context?

Giả sử MCP Server công bố công cụ `get_order_status` cho ứng dụng chăm sóc khách hàng. Khi `ChatClient` quyết định gọi tool, đối số có thể chỉ gồm mã đơn:

~~~json
{
  "jsonrpc": "2.0",
  "id": "rpc-18",
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "DH-108"
    }
  }
}
~~~

Để trả kết quả đúng, server còn cần biết người gọi có quyền xem đơn hàng không, tenant nào đang được truy cập, yêu cầu thuộc phiên nào và cần liên kết log của request này với những thao tác nội bộ nào.

**`orderId` là dữ liệu nghiệp vụ do client cung cấp.** Danh tính, tenant và quyền phải đến từ nguồn xác thực hoặc ngữ cảnh chạy đáng tin cậy, không được suy từ `orderId` hoặc một trường `role` mà mô hình tự sinh.

Nếu tool không nhận được ngữ cảnh tin cậy, hai tình huống nguy hiểm có thể xảy ra:

- Tool trả thông tin đơn hàng mà không kiểm tra quyền đối với người gọi.
- Tool đọc một biến toàn cục hoặc `ThreadLocal` sai phạm vi, dẫn đến dùng nhầm tenant từ request trước khi server xử lý đồng thời.

Do đó, tiếp cận request context là bài toán thiết kế **ranh giới tin cậy**, **đời sống của lời gọi** và **khả năng tương thích API**, không chỉ là tìm một getter trong SDK.

## 2. Phân loại thông tin trước khi đọc metadata

| Nhóm | Ví dụ | Nguồn | Có dùng làm căn cứ phân quyền? |
| --- | --- | --- | --- |
| **Tool arguments** | `orderId`, `quantity` | `params.arguments` của `tools/call` | Không; phải kiểm tra nghiệp vụ và quyền |
| **JSON-RPC metadata** | `jsonrpc`, `id`, `method` | Bao thông điệp JSON-RPC | Không; `id` chỉ dùng ghép request/response |
| **MCP request metadata** | `_meta`, progress token nếu được hỗ trợ | Payload MCP theo phiên bản giao thức | Không mặc nhiên; có thể do client cung cấp |
| **Khả năng đã thương lượng** | `protocolVersion`, `capabilities`, `clientInfo` | Giai đoạn `initialize` | Không phải danh tính hoặc quyền |
| **HTTP transport context** | Header, session ID, remote address | Lớp web/proxy và MCP HTTP transport | Chỉ dùng dữ liệu đã được xác thực/kiểm chứng |
| **STDIO process context** | Tiến trình cha, cấu hình khởi chạy, environment | Môi trường chạy tiến trình | Chỉ theo ranh giới tin cậy của tiến trình |
| **Application security context** | Principal, tenant đã xác minh, scope/role | Bộ xác thực và chính sách của ứng dụng | Có, sau khi xác minh và ràng buộc đúng người gọi |
| **Tracing/operational context** | Correlation ID, trace ID, deadline | Tracing middleware, adapter ứng dụng | Phục vụ quan sát; không tự cấp quyền |

**Quy tắc:** metadata có mặt trong request chưa chắc **đáng tin cậy**. Một chuỗi `tenantId` được đưa trong `arguments`, `_meta` hoặc custom header không thể tự trở thành principal đã xác thực.

### 2.1. Những field thuộc bản tin nào?

Ví dụ request tool có metadata tùy chọn theo cấu trúc mà phiên bản MCP đang dùng hỗ trợ:

~~~json
{
  "jsonrpc": "2.0",
  "id": "rpc-19",
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "DH-108"
    },
    "_meta": {
      "progressToken": "progress-19"
    }
  }
}
~~~

`params.arguments` chứa tham số của công cụ; `params._meta` có thể chứa metadata theo hợp đồng MCP; `id` là khóa tương quan JSON-RPC. Ví dụ `progressToken` dành cho cơ chế theo dõi tiến độ trong các trường hợp được hỗ trợ, **không phải token xác thực**. Không giả định mọi phiên bản, SDK hay lời gọi đều có `_meta`.

Một số bản MCP định nghĩa quy tắc riêng cho key metadata. Đừng tự ý gán tên thuộc namespace dự trữ hoặc dựa vào field không được phiên bản giao thức hỗ trợ.

### 2.2. Phiên bản MCP và phiên bản API Java khác nhau

Cần tách ít nhất ba thông tin:

- **JSON-RPC 2.0:** định nghĩa request, response, notification và `id`.
- **MCP protocol version:** được trao đổi qua `initialize.protocolVersion`, ví dụ `2025-06-18` chỉ để minh họa.
- **Spring AI / MCP Java SDK version:** quyết định tên lớp, loại callback, phương thức truy cập context và hỗ trợ transport trên classpath.

Hai server cùng dùng phiên bản MCP có thể dùng các phiên bản thư viện Java khác nhau, vì thế callback và nơi đọc metadata trong code không nhất thiết giống nhau. Ngược lại, cùng bản Spring AI BOM không có nghĩa client được cấp cùng quyền hoặc cùng phiên MCP.

## 3. Luồng request context từ transport vào tool

~~~mermaid
flowchart TD
    A["Spring AI MCP Client / ChatClient"] --> B["MCP transport<br/>STDIO hoặc HTTP"]
    B --> C["JSON-RPC / MCP decoder"]
    C --> D["Xác định tool và arguments"]
    B --> E["Ngữ cảnh transport / xác thực"]
    E --> F["Adapter ngữ cảnh theo SDK"]
    D --> G["Điểm thực thi tool"]
    F --> G
    G --> H["Tool service nhận arguments + CallerContext"]
    H --> I["Kiểm quyền / truy vấn dữ liệu"]
    I --> H
    H --> J["Kết quả MCP / lỗi tool"]
    J --> B
~~~

Một luồng đúng cần bảo đảm:

1. **Giải mã:** request có đúng `method`, `params` và hình dạng JSON-RPC/MCP không?
2. **Khám phá/định tuyến:** `params.name` có khớp một tool đã công bố qua `tools/list` không?
3. **Kiểm tra đối số:** `arguments` có đúng `inputSchema` và quy tắc đầu vào ở server không?
4. **Xây dựng context:** identity, tenant và quyền có được lấy từ nguồn đáng tin cậy cho **chính lời gọi này** không?
5. **Thực thi:** service nhận cả arguments và context, kiểm quyền rồi mới đọc/ghi dữ liệu.
6. **Phản hồi:** kết quả hoặc lỗi được biểu diễn theo hợp đồng MCP, kèm log correlation nhưng không lộ dữ liệu nhạy cảm.

Điểm quan trọng là **lớp adapter tạo context**. Nếu bạn gắn kết trực tiếp nghiệp vụ với một getter của SDK, mỗi lần nâng thư viện có thể phải sửa hàng loạt tool. Nếu chuẩn hóa thông tin cần dùng thành một object ứng dụng, phần thay đổi chỉ tập trung ở adapter.

## 4. Phân biệt Spring AI `ToolContext` và MCP Server exchange

Trong hệ sinh thái Spring AI, từ **context** có thể chỉ các đối tượng khác nhau.

| Khái niệm | Dùng ở đâu | Bảo đảm/giới hạn |
| --- | --- | --- |
| `org.springframework.ai.chat.model.ToolContext` | Ngữ cảnh truyền qua cơ chế gọi tool của Spring AI | Chứa dữ liệu mà **bên gọi tool trong Spring AI** cấp; không mặc nhiên là HTTP request MCP |
| `@Tool`, `@ToolParam` | Mô tả phương thức Java được công bố như tool | Tạo metadata/đối số, không tự cấp identity cho MCP caller |
| MCP Server SDK exchange/context | Callback hoặc API cấp thấp xử lý yêu cầu từ MCP Client | Có thể cho biết thông tin của lời gọi/phiên; API cụ thể phụ thuộc SDK |
| Spring Security context | Ngữ cảnh xác thực trong web stack/chuỗi xử lý | Chỉ có thể dùng khi bảo đảm được truyền đúng tới điểm thực thi |
| Reactor Context / tracing context | Luồng xử lý bất đồng bộ/WebFlux | Không đồng nhất với `ThreadLocal` thông thường |

### 4.1. `ToolContext` không phải “mọi request metadata của MCP”

Trong Spring AI, `ToolContext` thường là object chứa dữ liệu ngữ cảnh được bên gọi tool truyền cho callback. Ví dụ một ứng dụng sử dụng tool trực tiếp trong `ChatClient` có thể cung cấp thông tin phụ trợ để callback truy cập.

Tuy nhiên, **không được suy rằng** MCP Server tự nhận toàn bộ HTTP headers, `Mcp-Session-Id` hoặc principal đã xác thực trong `ToolContext`. Đường tích hợp MCP Client → MCP Server có thể có cách ánh xạ khác, và API/khả năng lấy context thay đổi theo bản Spring AI hoặc MCP SDK.

Nếu một bài hướng dẫn phiên bản khác gợi ý thêm tham số `ToolContext` vào mọi phương thức `@Tool`, hãy kiểm tra trên **phiên bản của dự án** rằng đối số đặc biệt này thực sự được hỗ trợ ở **đường đăng ký MCP Server** và dữ liệu cần thiết có được cung cấp hay không.

### 4.2. MCP SDK exchange là điểm nối phụ thuộc phiên bản

Một số dòng MCP Java SDK có dạng API server đồng bộ/bất đồng bộ với tên lớp tương tự `McpSyncServerExchange` hoặc `McpAsyncServerExchange` và callback nhận ngữ cảnh lời gọi. Nhưng chữ ký, đối tượng metadata, vị trí lưu session, cách lấy client capabilities và cơ chế truyền thông tin đến handler **không phải hợp đồng bất biến giữa mọi bản**.

Vì vậy, ví dụ sau là **pseudocode mô tả kiến trúc**, không phải đoạn Java có thể dán và biên dịch ở tất cả phiên bản:

~~~text
onToolCall(sdkExchange, rawArguments):
    requestMetadata = sdkAdapter.readRequestMetadata(sdkExchange)
    trustedCaller = transportSecurity.resolveVerifiedCaller(sdkExchange)
    invocation = buildInvocationContext(
        trustedCaller,
        requestMetadata.correlationId,
        requestMetadata.deadline
    )
    input = validateToolArguments(rawArguments)
    return orderService.findStatus(input.orderId, invocation)
~~~

Trong ứng dụng thật, hãy thay `sdkAdapter.readRequestMetadata` và `transportSecurity.resolveVerifiedCaller` bằng cách tích hợp **được tài liệu và mã nguồn của phiên bản SDK đó xác nhận**. Đừng viết giả một getter như `exchange.getHttpHeaders()` nếu đối tượng exchange của bản đang dùng không công bố phương thức đó.

## 5. Thiết kế context trung lập với phiên bản thư viện

Một phương pháp là dùng loại dữ liệu **do ứng dụng sở hữu** để service không phụ thuộc vào MCP SDK:

~~~java
import java.time.Instant;
import java.util.Set;

public record CallerContext(
        String subjectId,
        String tenantId,
        Set<String> scopes,
        String correlationId,
        Instant deadline
) {
    public boolean hasScope(String expected) {
        return scopes != null && scopes.contains(expected);
    }
}
~~~

Giải thích:

- `subjectId` là định danh đã được xác thực, không lấy trực tiếp từ arguments.
- `tenantId` được xác định từ policy đáng tin cậy.
- `scopes` thể hiện quyền đã xác minh; service vẫn phải kiểm quyền trên đối tượng cụ thể.
- `correlationId` chỉ hỗ trợ truy vết, không là bằng chứng phân quyền.
- `deadline` cho phép service biết giới hạn thời gian đã áp dụng, nếu luồng triển khai hỗ trợ.

Một service nghiệp vụ có thể khai báo API độc lập với Spring AI:

~~~java
public final class OrderService {

    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public OrderStatus findStatus(String orderId, CallerContext caller) {
        if (caller == null || caller.subjectId() == null) {
            throw new SecurityException("UNAUTHENTICATED");
        }
        if (!caller.hasScope("orders:read")) {
            throw new SecurityException("FORBIDDEN");
        }

        // Truy vấn theo tenant đã xác thực, không theo tenant do AI tạo.
        return repository.findVisibleOrder(caller.tenantId(), orderId)
                .orElseThrow(() ->
                        new IllegalArgumentException("ORDER_NOT_FOUND"));
    }
}
~~~

`OrderRepository` và `OrderStatus` là **kiểu ứng dụng minh họa**. Việc service kiểm tra quyền theo tenant chỉ là ví dụ; chính sách thật còn có thể yêu cầu ownership, hạn chế trạng thái, scope đối với từng khách hàng và kiểm tra ở tầng dữ liệu.

### 5.1. Adapter là phần thay đổi khi nâng Spring AI/MCP SDK

~~~text
Spring AI / MCP SDK phiên bản A
          └── Adapter A ─┐
                        ├── CallerContext (do ứng dụng định nghĩa)
Spring AI / MCP SDK phiên bản B
          └── Adapter B ─┘
                                  └── OrderService
~~~

Cả hai adapter phải tạo **cùng một ngữ nghĩa context**. Nếu SDK mới không còn cung cấp một metadata nào đó, adapter không được tự suy ra giá trị giả. Hãy quyết định rõ metadata có bắt buộc hay không và xử lý lỗi có kiểm soát.

Thay đổi callback của SDK là việc riêng của lớp tích hợp; không nên đẩy `McpSyncServerExchange` hoặc `ToolContext` xuống sâu vào repository/domain chỉ để truy xuất tenant.

## 6. Ví dụ tool Spring AI và ranh giới dữ liệu tin cậy

Một phương thức `@Tool` có thể chỉ khai báo **đối số nghiệp vụ**; việc bổ sung context phải được giải quyết ở tầng tích hợp tương ứng với phiên bản đang chạy:

~~~java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class OrderTools {

    private final OrderLookupFacade facade;

    public OrderTools(OrderLookupFacade facade) {
        this.facade = facade;
    }

    @Tool(
        name = "get_order_status",
        description = "Xem trạng thái đơn hàng được phép truy cập."
    )
    public String getOrderStatus(
            @ToolParam(description = "Mã đơn hàng") String orderId) {

        // Facade cần được cấu hình để lấy context đáng tin cậy
        // từ tầng tích hợp của từng invocation, không từ arguments.
        return facade.lookupWithVerifiedContext(orderId);
    }
}
~~~

**Lưu ý:** `OrderLookupFacade` là lớp tự định nghĩa, không có sẵn trong Spring AI. Đoạn này chỉ minh họa cách giữ method `@Tool` gọn và tập trung vào nghiệp vụ; **chưa phải một server xác thực hoàn chỉnh**. Khi triển khai, cần tạo cơ chế truyền per-request context qua facade một cách an toàn và có kiểm thử, hoặc đăng ký tool bằng API callback cấp thấp có tham số context/exchange phù hợp.

Nếu context của lời gọi không được truyền an toàn đến `OrderLookupFacade`, phương thức trên **phải từ chối thao tác cần quyền**, thay vì chạy với một tenant mặc định hoặc identity của request trước.

### 6.1. Không để model quyết định danh tính

Ví dụ input thiếu tin cậy:

~~~json
{
  "orderId": "DH-108",
  "tenantId": "other-tenant",
  "isAdmin": true
}
~~~

Cả `tenantId` và `isAdmin` ở đây là dữ liệu do client/model có thể tùy ý tạo. Không dùng các trường này để cấp quyền. Một schema kín có thể từ chối thuộc tính không khai báo, nhưng **validator schema không thay thế việc xác thực danh tính**.

Khi MCP Server hỗ trợ nhiều tenant, phải kiểm quyền ngay tại thời điểm truy cập đơn hàng hoặc resource. Đừng chỉ dựa vào `description` của tool (“Chỉ nhân viên quản lý được gọi”) vì mô tả chỉ hướng dẫn client/model, không phải cơ chế bảo mật.

## 7. Request context khi dùng HTTP

Với Streamable HTTP, request đi qua Spring web stack, reverse proxy và MCP SDK. Thông tin có thể liên quan:

- `Authorization`: credential khi phương án triển khai sử dụng cơ chế này.
- `Mcp-Session-Id`: ID phiên nếu server sử dụng session theo transport.
- `MCP-Protocol-Version`: phiên bản giao thức trong request theo quy tắc phiên bản MCP áp dụng.
- `Origin`: header cần đánh giá theo yêu cầu bảo vệ transport và chống DNS rebinding.
- `traceparent` hoặc một correlation header: dùng để theo dõi request nếu hệ thống tracing hỗ trợ.
- `X-Forwarded-*` hoặc `Forwarded`: thông tin proxy cung cấp, **chỉ tin khi nhận từ proxy đáng tin cậy**.

### 7.1. Phân biệt transport session với identity

`Mcp-Session-Id` giúp server nhận biết phiên MCP khi transport yêu cầu. Nó **không phải token chứng minh quyền** và không đủ để truy cập đơn hàng. Một client có session hợp lệ vẫn phải được kiểm tra `subject`, `tenant` và quyền gọi tool.

`clientInfo.name` và `clientInfo.version` từ `initialize` có ích khi ghi log và phân tích tương thích, nhưng chúng do client khai báo. Không dùng tên client tự báo là bằng chứng “ứng dụng nội bộ” hay “quản trị viên”.

### 7.2. Nơi lấy principal

Trong một ứng dụng có Spring Security, danh tính tin cậy được xác minh ở **bộ lọc/cấu hình bảo mật** hoặc một lớp xác thực tương đương. Adapter chỉ nên dùng principal/claims đã được xác minh tại đúng thời điểm xử lý request.

Một đoạn giả mã minh họa luồng:

~~~text
HTTP request
  -> authenticate credential, validate issuer/audience/scope
  -> security context chứa verified principal
  -> MCP adapter lấy verified principal của lời gọi
  -> chuyển thành CallerContext(subject, tenant, scopes, traceId)
  -> service thực thi policy với orderId
~~~

Không nên đọc `Authorization` như chuỗi rồi tự tách ra để tin bất kỳ giá trị claim nào mà chưa xác thực chữ ký, issuer và các điều kiện của cơ chế bảo mật sử dụng.

Nếu phía trước là reverse proxy, cấu hình phải bảo đảm credential cần thiết được chuyển tiếp hoặc xác thực rõ ở gateway, và backend chỉ tin các header identity do gateway đáng tin cậy phát ra theo chính sách đã thống nhất.

### 7.3. WebMVC và WebFlux có khác biệt

Ở ứng dụng Servlet/MVC, một số ngữ cảnh request được gắn với thread xử lý. Khi chạy bất đồng bộ, chuyển sang executor hoặc callback khác, thread có thể thay đổi; `SecurityContextHolder` hay MDC không tự nhiên đi theo nếu không có cơ chế propagation đúng.

Trong WebFlux, Reactor Context có ngữ nghĩa khác `ThreadLocal`; không thể giả định đọc `SecurityContextHolder` tại bất cứ thread nào đều thấy người gọi ban đầu. Cần lấy identity trong đúng reactive chain hoặc cơ chế tương ứng, rồi truyền nó như một giá trị rõ ràng vào tầng thực thi tool.

**Không giữ principal của request trong singleton mutable field.** Điều đó có thể làm lộ dữ liệu giữa hai người dùng khi các request đồng thời chạy.

## 8. Request context khi dùng STDIO

MCP qua STDIO hoạt động với một tiến trình server được MCP Client khởi chạy. `stdin`/`stdout` mang thông điệp JSON-RPC; `stderr` dành cho log chẩn đoán.

Điểm khác HTTP:

- Thường không có HTTP request hoặc bộ lọc Spring Security cho từng lời gọi.
- Một tiến trình STDIO thường phục vụ một kết nối từ client khởi chạy nó; cách ánh xạ người dùng phụ thuộc kiến trúc host.
- Thông tin môi trường hoặc tham số khởi chạy có thể cấu hình tiến trình, nhưng không tự xác minh danh tính từng người dùng trong nhiều yêu cầu.
- Client có thể gửi metadata qua MCP, nhưng metadata tự báo không có giá trị xác thực nếu thiếu cơ chế tin cậy bên ngoài.

Nếu một MCP Server STDIO được dùng chung bởi nhiều người sử dụng thông qua một host ứng dụng, đừng mặc định mọi tool chạy bằng quyền của người dùng cuối. Cần xác định **ai là chủ thể thực thi**: tiến trình/host đã được ủy quyền, user đang đăng nhập hay service account.

Nếu không có cơ chế đưa danh tính đáng tin cậy vào từng invocation, các tool cần quyền theo người dùng phải **từ chối** hoặc được thiết kế theo mô hình quyền của host/tiến trình phù hợp. Không bịa `Authorization` từ `arguments`.

Và nhớ: khi ghi log metadata/request ID để chẩn đoán STDIO, dùng `stderr` hoặc logger cấu hình phù hợp; `System.out.println` sẽ làm nhiễu giao thức.

## 9. Truy vết, deadline và hủy lời gọi

Không phải mọi metadata đều phục vụ phân quyền. Một số chỉ hỗ trợ quan sát hoặc điều phối.

### 9.1. Correlation ID

Một request có thể có `id` JSON-RPC như `"rpc-19"`. ID này chỉ có ý nghĩa để ghép response với request trong phạm vi phiên tương ứng. Để truy vết một hành trình qua proxy, MCP Server và database, hệ thống có thể cần `traceId` hoặc `correlationId`.

Nên ghi:

~~~text
traceId=7ab1... method=tools/call tool=get_order_status
rpcId=rpc-19 subject=masked tenant=masked elapsedMs=43 outcome=success
~~~

Đây là ví dụ log đã rút gọn. Không log toàn bộ token, cookie, arguments chứa thông tin cá nhân hoặc nội dung resource nhạy cảm. Không xem traceId hay rpcId là khóa xác thực.

Nếu client gửi correlation ID tùy ý, hãy coi nó là dữ liệu chẩn đoán chưa tin cậy: giới hạn độ dài, chuẩn hóa và tránh log injection. Tracing middleware có thể cung cấp ID đã được kiểm soát riêng.

### 9.2. Deadline và timeout

MCP Client có thể hết thời gian chờ trong khi server vẫn xử lý tool. Việc có request ID hoặc progress token không tự bảo đảm tool được hủy.

Một service nên nhận deadline/cancellation signal **khi SDK và kiến trúc hỗ trợ**, sau đó kiểm tra tại các điểm phù hợp. Nếu hết thời hạn, nên dừng công việc không cần thiết khi an toàn, nhưng không được xóa bỏ bằng chứng của một giao dịch đã commit.

Đối với tool có tác dụng phụ (tạo đơn, chuyển tiền, giữ hàng), timeout không chứng minh thao tác chưa thực hiện. Cần idempotency key và API kiểm tra trạng thái; không retry mù quáng chỉ dựa vào JSON-RPC `id`.

### 9.3. Context khi chạy bất đồng bộ

Khi chuyển xử lý sang `CompletableFuture`, scheduler, task executor hoặc Reactor pipeline:

1. Lấy thông tin cần thiết từ ngữ cảnh **đúng request** khi còn hợp lệ.
2. Chuyển sang object bất biến hoặc cấu trúc giới hạn dữ liệu.
3. Truyền object đó rõ ràng qua callback/service hoặc dùng propagation chuẩn của framework đang chạy.
4. Bảo đảm log correlation và security context không rò sang lời gọi khác.
5. Dọn tài nguyên và trạng thái chờ khi hoàn tất, timeout hoặc cancel.

Không xây một cache toàn cục kiểu `lastCallerContext` để tiện truy cập trong callback. Một tool trả thông tin nhiều tenant sẽ có nguy cơ dùng nhầm dữ liệu.

## 10. Chọn đúng API theo phiên bản Spring AI và MCP Java SDK

Vì API thay đổi qua các phiên bản, một quy trình chọn đường tích hợp nên dựa trên **phiên bản thực tế được resolve**, không dựa vào đoạn code lấy từ bài blog ở dòng phát hành khác.

### Bước 1 — Xác định tập dependency đang chạy

Ghi lại:

- Spring Boot version.
- Spring AI BOM và các starter MCP Client/Server.
- MCP Java SDK được kéo vào classpath.
- Transport STDIO, Streamable HTTP/WebMVC/WebFlux đang sử dụng.
- Cách đăng ký tool: `@Tool`, `ToolCallbackProvider` hoặc callback/specification cấp SDK.

Lệnh Maven minh họa:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.ai
mvn dependency:tree -Dincludes=io.modelcontextprotocol.sdk
~~~

Lệnh Gradle minh họa:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency mcp --configuration runtimeClasspath
~~~

Tên group ID của MCP SDK và artifact thực tế cần kiểm tra từ dependency tree của bản đang dùng; nếu filter không thấy gì, chạy tree rộng hơn. **Không chạy upgrade chỉ để xuất hiện một API trong ví dụ khác.**

### Bước 2 — Tìm đúng điểm mở rộng được phiên bản hỗ trợ

Từ Javadoc/source của dependency hoặc IDE, xác minh:

- Callback đăng ký tool nhận những tham số nào?
- SDK có expose exchange, request metadata, session hoặc transport context không?
- Dữ liệu nào được giữ per invocation và dữ liệu nào thuộc session?
- `ToolContext` có được truyền qua đường tool callback bạn đã chọn không?
- Có thể gắn verified principal và correlation ID ở đâu?
- Có khác nhau giữa callback đồng bộ và bất đồng bộ không?

Đừng đoán tên getter hoặc cast object chưa được API cam kết. Nếu SDK không expose một thông tin bạn cần theo cách an toàn, hãy thiết kế adapter ở web/security layer được hỗ trợ, hoặc thay đổi tích hợp thay vì dựa vào field nội bộ.

### Bước 3 — Giữ API ứng dụng ổn định

Chỉ phần `McpRequestContextAdapter` (tên do ứng dụng tự đặt) phụ thuộc SDK:

~~~java
public interface VerifiedInvocationContextResolver {
    CallerContext resolveForCurrentInvocation();
}
~~~

Đây là một **interface do ứng dụng định nghĩa**, không phải Spring AI API. Nó phù hợp khi lời gọi và cách truyền context hiện hành thực sự đảm bảo đúng phạm vi; với bất đồng bộ, có thể cần thiết kế nhận context như tham số rõ ràng hoặc resolver dựa trên dữ liệu đã capture trong callback. Đừng triển khai nó bằng một singleton lưu mutable caller.

### Bước 4 — Kiểm tra trên wire và qua service

Sau khi tích hợp, gọi `initialize`, `tools/list` và `tools/call` bằng client tương thích; so sánh `id`, phiên bản protocol, metadata đã nhận, identity có xác minh và kết quả chính xác.

Khi nâng Spring AI SDK, giữ bộ test độc lập với callback mới để đảm bảo các bất biến nghiệp vụ không đổi.

## 11. Lỗi phổ biến và cách xử lý

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `ToolContext` rỗng dù HTTP có header | Context của Spring AI khác transport context của MCP SDK | Kiểm tra đường tích hợp thực tế và adapter per-request |
| Không tìm thấy `getRequestContext()` như bài hướng dẫn | API của phiên bản SDK khác | Tra Javadoc/source đúng dependency được resolve |
| MDC log mất traceId khi tool chạy async | Thread context không được truyền | Propagate dữ liệu theo executor/Reactor phù hợp |
| Tool đọc nhầm tenant từ request khác | Mutable singleton hoặc `ThreadLocal` sai phạm vi | Dùng context bất biến và truyền rõ theo lời gọi |
| `Mcp-Session-Id` hợp lệ nhưng truy cập bị từ chối | Session khác với identity/quyền | Xác minh principal và scope |
| `clientInfo.name` thay đổi tùy client | Client tự khai metadata | Chỉ dùng thông tin đó cho logging/tương thích |
| STDIO tool không có HTTP principal | STDIO không có request HTTP | Xác định ranh giới tin cậy của host/tiến trình |
| Client gửi `tenantId` trong arguments | Metadata tự khai không đáng tin cậy | Lấy tenant từ nguồn đã xác thực, không từ tool input |
| Log toàn bộ metadata chứa token | Rò rỉ bí mật qua log | Redact và áp chính sách lưu trữ |
| Tool bị timeout rồi thực thi trùng | Retry thiếu idempotency | Ghi khóa nghiệp vụ và kiểm tra trạng thái |
| Code hoạt động ở WebMVC nhưng lỗi WebFlux | Giả định security context trong thread | Dùng đúng reactive context và propagation |

Cần xem log của MCP Client, server và reverse proxy (nếu có), nhưng chỉ giữ dữ liệu cần chẩn đoán. Khi dùng STDIO, tách log khỏi stdout để không làm hỏng bản tin JSON-RPC.

## 12. Kịch bản kiểm thử request context

Một bộ kiểm thử đầy đủ cần cả luồng thành công và trường hợp mất/ngụy tạo metadata.

| Ca | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| C1 | HTTP caller có token hợp lệ và scope `orders:read` | Tool dùng principal/tenant được xác minh |
| C2 | Caller chỉ có scope khác | Bị từ chối trước khi đọc đơn hàng |
| C3 | Client tự thêm `isAdmin: true` vào arguments | Không được cấp quyền bởi trường này |
| C4 | Client thêm `tenantId` trong `_meta` | Không thay đổi tenant được xác thực |
| C5 | Session ID hợp lệ nhưng token không đủ quyền | Từ chối theo policy |
| C6 | Hai tenant gọi song song cùng tool | Không trả dữ liệu chéo tenant |
| C7 | Tool chạy qua executor/WebFlux async | Ngữ cảnh đúng lời gọi, không mất trace/identity |
| C8 | Tool sau timeout được retry | Không thực thi trùng nếu có tác dụng phụ |
| C9 | STDIO chạy trong host không có user context | Không giả lập quyền người dùng; dùng đúng mô hình trust |
| C10 | Upgrade MCP Java SDK | Adapter có thể đổi, kiểm thử nghiệp vụ vẫn PASS |
| C11 | Client gửi metadata quá dài hoặc ký tự điều khiển | Không làm hỏng log, không tạo lỗi không kiểm soát |
| C12 | Trả lỗi do thiếu principal | Không lộ stack trace, token hay thông tin đơn của tenant khác |

### 12.1. Kiểm thử cùng tool bằng hai người gọi

Ví dụ tool `get_order_status(orderId="DH-108")`:

- Người gọi A thuộc tenant A và có scope `orders:read`: chỉ nhận dữ liệu nếu đơn thuộc tenant A và policy cho phép.
- Người gọi B thuộc tenant B nhưng dùng cùng `orderId`: không được thấy dữ liệu tenant A.
- Caller C không có token/identity khi endpoint yêu cầu xác thực: bị từ chối.
- Client D tự gửi `{"isAdmin": true}`: không được tăng quyền.

Khi chạy đồng thời, xác minh cả **response** và **thao tác truy vấn database** đều dùng tenant đúng. Một bài test chỉ so sánh HTTP status có thể bỏ sót lỗi rò dữ liệu ở tầng service.

### 12.2. Kiểm thử phiên bản API

Trước và sau khi nâng dependency:

1. Xác nhận Spring AI/MCP SDK version được resolve.
2. Kiểm tra callback/adapter truy cập metadata vẫn tương ứng.
3. Gọi `initialize` để thương lượng phiên bản giao thức.
4. Lấy `tools/list` và gọi `tools/call` có đối số thật.
5. Kiểm thử principal, tenant, trace, deadline và lỗi đồng thời.
6. Kiểm thử riêng transport STDIO hoặc HTTP mà sản phẩm công bố hỗ trợ.
7. Chỉ triển khai nếu schema, quyền và kết quả nghiệp vụ vẫn giữ hợp đồng đã cam kết.

Một API Java biên dịch được chưa chứng minh luồng context đúng: phải kiểm tra **sự ràng buộc context với chính invocation** và hiệu quả của kiểm quyền trong service.

## 13. Bài thực hành

Bạn xây dựng Spring AI MCP Server cung cấp công cụ `get_order_status` và ứng dụng `ChatClient` gọi tool qua MCP Client. Hệ thống hỗ trợ nhiều tenant, cho phép đọc đơn hàng khi token chứa scope `orders:read` và tenant tương ứng.

**Yêu cầu:**

1. Công bố tool `get_order_status` với `orderId` là tham số nghiệp vụ; không cho model quyết định tenant hoặc scope.
2. Tạo `CallerContext` bất biến với subject, tenant, scopes và correlation ID.
3. Xác định cách tạo context từ **điểm tích hợp thật sự** của phiên bản MCP Server SDK và transport đã chọn.
4. Với HTTP, dùng danh tính đã xác thực trong security layer; với STDIO, xác định danh tính/ủy quyền của host/tiến trình theo thiết kế.
5. Đưa context vào service cùng `orderId`, kiểm scope và tenant trước khi tra cứu.
6. Kiểm thử hai tenant đồng thời, metadata giả, thiếu quyền và callback chạy bất đồng bộ.
7. Đọc lại `tools/list` và thử `tools/call` sau khi thay phiên bản thư viện trong môi trường thử nghiệm.

**Tiêu chí hoàn thành:** kết quả không lộ dữ liệu chéo tenant; context không bị trộn giữa request; tool không tin `arguments` hay `_meta` để cấp quyền; log liên kết được request nhưng không lộ bí mật; phiên bản API được xác minh theo dependency thực tế.

## 14. Tự kiểm tra

**Câu 1.** `params.arguments.tenantId` có thể dùng để xác thực tenant không?  
**Đáp án:** Không. Đây là input do caller/model kiểm soát. Tenant phải được xác minh từ ngữ cảnh bảo mật đáng tin cậy.

**Câu 2.** `Mcp-Session-Id` có đồng nghĩa người gọi được phép đọc mọi tool/resource không?  
**Đáp án:** Không. Nó hỗ trợ nhận biết phiên của transport; phải phân quyền riêng cho từng hành động.

**Câu 3.** `ToolContext` của Spring AI có luôn chứa HTTP headers của MCP Server không?  
**Đáp án:** Không. Nó thuộc cơ chế tool callback của Spring AI; cách truyền metadata phía MCP Server phụ thuộc SDK và đường tích hợp cụ thể.

**Câu 4.** Có thể dùng mã `id` JSON-RPC làm bằng chứng danh tính hoặc idempotency key mặc định không?  
**Đáp án:** Không. `id` chỉ dùng tương quan request/response; danh tính cần xác thực, chống thực thi trùng cần thiết kế theo nghiệp vụ.

**Câu 5.** Vì sao một tool chạy đúng ở MVC có thể đọc sai context trong WebFlux?  
**Đáp án:** WebFlux dùng ngữ cảnh reactive và có thể đổi thread; phải dùng cách propagation phù hợp thay vì mặc định mọi thread có cùng `ThreadLocal`.

**Câu 6.** Khi SDK đổi tên loại exchange, cần thay đổi mọi service nghiệp vụ không?  
**Đáp án:** Không nên. Đặt lớp adapter phụ thuộc SDK và truyền `CallerContext` trung lập vào service giúp khoanh vùng thay đổi.

**Câu 7.** Nếu server STDIO không có identity từng người dùng, tool được quyền riêng cho từng người có nên tự lấy một username từ arguments không?  
**Đáp án:** Không. Phải định nghĩa ranh giới tin cậy của host/tiến trình hoặc từ chối thao tác khi thiếu ngữ cảnh xác thực cần thiết.

## Ghi nhớ

Khi hiện thực tool phía Spring AI MCP Server, hãy phân biệt **đối số do client cung cấp**, **metadata của giao thức**, **session/transport context** và **identity đã xác thực**. `ToolContext` của Spring AI không đồng nghĩa exchange/context của MCP SDK; API cụ thể cần được đối chiếu với **phiên bản dependency đang chạy**. Một adapter per-invocation và `CallerContext` bất biến giúp truyền thông tin đúng tới service, kiểm tra quyền an toàn và giữ code nghiệp vụ ổn định khi nâng cấp. Kiểm chứng bằng client thật, nhiều tenant, các tác vụ đồng thời và các trường hợp thiếu/giả mạo metadata.

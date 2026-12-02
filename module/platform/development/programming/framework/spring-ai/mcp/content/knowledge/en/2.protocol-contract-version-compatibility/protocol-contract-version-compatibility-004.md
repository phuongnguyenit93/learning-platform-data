# Đối chiếu server/discover và capabilities theo request của đặc tả mới

## Bối cảnh và mục tiêu

Model Context Protocol (MCP) giúp một ứng dụng AI trao đổi với các server cung cấp **tools**, **resources** và **prompts** theo một hợp đồng chung. Khi tích hợp bằng Spring AI, một câu hỏi quan trọng xuất hiện ngay khi server hoặc client nâng phiên bản: **ứng dụng khám phá được server có gì, nhưng liệu lời gọi cụ thể của người dùng hiện tại có được sử dụng tính năng đó hay không?**

Bài này tập trung vào việc đối chiếu khái niệm **server/discover** với **capabilities theo từng request**, dựa trên vòng đời MCP và cách Spring AI tích hợp MCP Server, MCP Client, ChatClient. Sau bài học, bạn có thể:

1. Phân biệt khám phá endpoint/server, đàm phán giao thức, khai báo capabilities và liệt kê công cụ.
2. Đọc đúng các thông điệp khởi tạo và catalog, đồng thời nhận ra những phần cần kiểm tra theo phiên bản đặc tả.
3. Thiết kế capability/authorization theo *ngữ cảnh từng request* mà không nhầm lẫn với khả năng đã công bố ở cấp phiên.
4. Tích hợp Spring AI MCP Server và Client, lựa chọn transport, xử lý thay đổi danh sách công cụ và lỗi tương thích.
5. Kiểm chứng rằng một công cụ được nhìn thấy không tự động đồng nghĩa với quyền thực thi công cụ ấy.

> **Lưu ý về hợp đồng phiên bản:** Cụm từ **server/discover** có thể được dùng để chỉ việc tìm server trong một registry, cơ chế khám phá của một nền tảng, hoặc một method/extension được đề xuất cho một phiên bản đặc tả. Không được suy từ tên gọi rằng mọi MCP Server đều hỗ trợ method JSON-RPC tên **server/discover**. Các ví dụ hợp đồng cơ sở dưới đây sử dụng **initialize**, **tools/list**, **resources/list**, **prompts/list** và **tools/call**. Nếu hệ thống có định nghĩa **server/discover** hay cấu trúc **capabilities theo request** riêng, hãy đối chiếu đúng phiên bản/schema mà hai phía thực sự thỏa thuận trước khi sử dụng. Tài liệu này không tự gán một cấu trúc request chưa được xác minh thành chuẩn MCP.

## 1. Bốn tầng dễ bị nhầm là một

Giả sử ứng dụng trợ lý bán hàng cần tìm server quản lý đơn hàng rồi gọi công cụ xem trạng thái đơn. Có ít nhất bốn câu hỏi khác nhau:

| Tầng | Câu hỏi cần trả lời | Nơi có thông tin | Phạm vi |
| --- | --- | --- | --- |
| **Khám phá server** | Server nào có thể kết nối? Ở URL hay tiến trình nào? | Cấu hình ứng dụng, service registry, danh mục server hoặc extension khám phá | Trước khi kết nối hoặc khi cấu hình thay đổi |
| **Đàm phán phiên MCP** | Client và server nói cùng phiên bản, hỗ trợ những nhóm chức năng nào? | **initialize** và phản hồi chứa **protocolVersion**, **capabilities** | Phiên kết nối/khởi tạo |
| **Khám phá đối tượng** | Những tool, resource, prompt cụ thể nào đang được công bố? | **tools/list**, **resources/list**, **prompts/list**; có thể phân trang | Thời điểm truy vấn catalog; có thể thay đổi |
| **Đánh giá từng request** | Người dùng A có được gọi công cụ X với tham số Y, trên dữ liệu Z hay không? | Xác thực, phân quyền, chính sách nghiệp vụ và ngữ cảnh lời gọi | **Mỗi lần gọi**, kể cả khi cùng phiên |

Một server có thể khai báo hỗ trợ **tools** trong **initialize** nhưng trả catalog rỗng cho một vai trò nhất định. Ngay cả khi catalog có công cụ **approveRefund**, server vẫn cần xét quyền ở lúc xử lý **tools/call**. Đây là khác biệt cốt lõi giữa *khả năng được công bố* và *quyền được thực hiện*.

### 1.1. Vị trí của server/discover

Khi gặp tên **server/discover**, hãy đặt ba câu hỏi trước:

- Đây là tên **method MCP đã được định nghĩa trong đặc tả/phiên bản đang dùng**, hay là API khám phá server riêng của tổ chức?
- Nó trả về **địa chỉ và metadata của server**, **tập capabilities**, hay **danh sách tool/resource/prompt**? Ba loại dữ liệu có vòng đời và ý nghĩa khác nhau.
- Nó được kiểm soát bởi **một request xác thực cụ thể** hay chỉ cung cấp thông tin công khai? Nếu trả kết quả theo người dùng, cache phải tách theo ngữ cảnh quyền.

Ví dụ, hệ thống có thể có **catalog service** trả về các MCP endpoint phù hợp với tenant; sau đó client mới khởi tạo phiên MCP với endpoint đã chọn. Việc catalog service dùng đường dẫn hoặc tên hành động “server/discover” **không thay thế** quy trình **initialize** và các method liệt kê chính thức của server MCP đích.

### 1.2. Sơ đồ luồng

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Ứng dụng Spring AI
    participant R as Registry / Discovery
    participant S as MCP Server
    participant P as Policy và nghiệp vụ

    U->>A: Yêu cầu tra cứu đơn hàng
    A->>R: Tìm endpoint được phép dùng (nếu có registry)
    R-->>A: Endpoint + metadata
    A->>S: initialize (version, client capabilities)
    S-->>A: protocolVersion + server capabilities
    A->>S: notifications/initialized
    A->>S: tools/list
    S-->>A: Danh sách tools khả dụng tại thời điểm liệt kê
    A->>S: tools/call (tên tool, arguments)
    S->>P: Xác thực và kiểm quyền request + dữ liệu đích
    P-->>S: Cho phép hoặc từ chối
    S-->>A: Kết quả hoặc lỗi có kiểm soát
    A-->>U: Câu trả lời / yêu cầu quyền phù hợp
~~~

Discovery có thể bị bỏ qua nếu client được cấu hình endpoint trực tiếp. Việc gọi lại **initialize** cũng không diễn ra trước *mọi* lời gọi công cụ; còn kiểm quyền nghiệp vụ cần thực hiện với *mọi* lời gọi có tác động đến tài nguyên.

## 2. Đọc hợp đồng MCP ở cấp phiên

### 2.1. Khởi tạo và đàm phán phiên bản

Một client bắt đầu bằng yêu cầu JSON-RPC **initialize**. Ví dụ sau minh họa một *phiên bản cụ thể*; số phiên bản thực tế phải nằm trong tập mà client/server bạn triển khai hỗ trợ:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-11-25",
    "capabilities": {
      "roots": { "listChanged": true },
      "sampling": {}
    },
    "clientInfo": {
      "name": "sales-assistant",
      "version": "1.0.0"
    }
  }
}
~~~

Server trả về phiên bản nó chọn cùng các nhóm chức năng server thực sự hỗ trợ:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-11-25",
    "capabilities": {
      "tools": { "listChanged": true },
      "resources": { "subscribe": true, "listChanged": true },
      "prompts": { "listChanged": true }
    },
    "serverInfo": {
      "name": "orders-mcp",
      "version": "1.0.0"
    }
  }
}
~~~

Client hoàn tất bước khởi tạo bằng thông báo:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
~~~

Một vài nhận xét quan trọng:

- **protocolVersion** là phiên bản *hợp đồng giao thức*, không phải **serverInfo.version** (phiên bản bản phát hành ứng dụng server).
- **capabilities** của client và server có **hướng** riêng: ví dụ client có thể hỗ trợ **roots/sampling**, server có thể hỗ trợ **tools/resources/prompts**. Không hoán đổi hai phía.
- **tools: {}** ở phản hồi khởi tạo thể hiện hỗ trợ nhóm tính năng tools; nó không mô tả tên từng công cụ, quyền người dùng hoặc cấu trúc input.
- **listChanged: true** cho biết phía phát hỗ trợ cơ chế báo thay đổi catalog tương ứng; client cần xử lý notification và nạp lại danh sách thay vì coi dữ liệu cũ còn đúng mãi.
- Nếu phiên bản phản hồi không được client hỗ trợ, client phải dừng/đàm phán theo cơ chế đặc tả tương ứng, không tự gửi lời gọi của phiên bản mới và hy vọng server hiểu.

**Quy tắc tương thích:** Kiểm tra đồng thời **protocolVersion**, **nhóm capability** và **khả năng của SDK/transport**. Cùng tên property ở hai bản đặc tả không đảm bảo có cùng cú pháp hoặc ngữ nghĩa.

### 2.2. Khám phá tools, resources và prompts

Sau khởi tạo, client mới truy vấn catalog được server hỗ trợ. Ví dụ:

~~~json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
~~~

~~~json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "get_order_status",
        "description": "Xem trạng thái đơn hàng có quyền truy cập",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "description": "Mã đơn hàng"
            }
          },
          "required": ["orderId"]
        }
      }
    ]
  }
}
~~~

Các phương thức tương ứng khác thường gặp là **resources/list**, **resources/read**, **resources/templates/list**, **prompts/list**, **prompts/get** và **tools/call**, tùy nhóm capability đã công bố. Catalog có thể hỗ trợ **cursor/nextCursor**; client phải phân trang khi server trả dấu hiệu còn dữ liệu. Một kết quả liệt kê không được coi là chứng nhận quyền sử dụng trong tương lai.

Trong ứng dụng thực tế, danh sách công cụ có thể thay đổi do triển khai phiên bản mới, feature flag hoặc quyền người dùng. Khi nhận **notifications/tools/list_changed**, client nên làm mới **tools/list** và đối chiếu lại tool definition trước khi xây dựng lời gọi tiếp theo. Việc cập nhật catalog không làm mất trách nhiệm kiểm quyền ở phía server.

## 3. Đối chiếu server/discover với capabilities theo request

### 3.1. Bảng đối chiếu hợp đồng

| Tiêu chí | Server discovery / server/discover | Capabilities khai báo trong initialize | Capabilities và quyền áp dụng theo request |
| --- | --- | --- | --- |
| Đối tượng | Server/endpoint/metadata kết nối; có thể là một extension | Nhóm hành vi hai phía hỗ trợ | Phần chức năng và dữ liệu hợp lệ cho một principal và lời gọi |
| Thời điểm | Trước khi kết nối; có thể gọi lại khi registry thay đổi | Khởi tạo phiên MCP | Mỗi lời gọi nghiệp vụ hoặc yêu cầu liệt kê nhạy cảm |
| Kết quả điển hình | Endpoint, transport, định danh server, metadata | **protocolVersion**, **capabilities**, **serverInfo** | Cho phép/từ chối, lọc dữ liệu, điều kiện duyệt bổ sung |
| Bảo đảm | Tìm được một server ứng viên | Server nói rằng nó hỗ trợ một nhóm method | Server thực sự kiểm tra thao tác và đối tượng dữ liệu |
| Có thể cache? | Có, theo TTL và quyền khám phá | Theo vòng đời phiên | Rất thận trọng; phải xét actor, tenant, scope, resource, thời hạn và thay đổi quyền |
| Sai lầm thường gặp | Xem tên method của registry là method MCP chuẩn | Hiểu **tools** nghĩa là mọi user được gọi mọi tool | Chỉ lọc UI/catalog mà bỏ kiểm tra ở **tools/call** |

**Ví dụ:** Hệ thống khám phá thấy server **finance-mcp**. Server trả **tools** trong **initialize**. Người dùng Alice gọi **tools/list** và thấy **get_invoice**. Điều này chỉ có nghĩa ứng dụng đã tìm đúng server, server hỗ trợ tools và Alice được thấy công cụ tại thời điểm đó. Muốn đọc hóa đơn **INV-2001**, server vẫn phải xác minh Alice có quyền với *hóa đơn cụ thể ấy*.

### 3.2. Capabilities theo request không đồng nhất với object capabilities khi initialize

Hãy phân biệt hai lớp:

**Lớp hợp đồng giao thức:** Các property trong **initialize.capabilities** và phản hồi **initialize** được quy định bởi phiên bản MCP đã đàm phán. Chúng trả lời “phía này biết thực hiện loại hành vi nào?”.

**Lớp quyết định theo request:** Ứng dụng kiểm tra ngữ cảnh mỗi lần truy cập: danh tính, scope, tenant, vai trò, tài nguyên, tham số, chính sách và trạng thái nghiệp vụ. Lớp này trả lời “request cụ thể này được làm gì?”.

Một đặc tả hoặc extension mới có thể cung cấp cách **công bố/lọc capabilities theo request**. Chỉ dùng những trường trên wire khi phiên bản tương ứng thực sự định nghĩa chúng và SDK hai bên hỗ trợ. Trong mọi trường hợp, sự có mặt của thông tin quyền trong request **không thể thay thế** kiểm quyền phía server, vì client hoặc mô hình AI không phải nguồn tin cậy về quyền truy cập.

Mô hình quyết định ở phía ứng dụng có thể biểu diễn như sau (đây là cấu trúc nội bộ minh họa, **không phải schema MCP chuẩn**):

~~~text
RequestContext
  actorId      = alice
  tenantId     = shop-7
  scopes       = [orders:read]
  tool         = get_order_status
  arguments    = { orderId: ORD-1009 }
  resource     = order ORD-1009, tenant shop-7

Policy:
  authenticated(actor)
  AND hasScope(actor, orders:read)
  AND sameTenant(actor, resource)
  AND permittedByBusinessRules(actor, resource)

Result: ALLOW hoặc DENY
~~~

Nếu Alice đăng xuất, scope bị thu hồi hoặc đơn chuyển sang tenant khác giữa lúc liệt kê và lúc gọi, quyết định mới phải được áp dụng **ngay ở request hiện tại**.

### 3.3. Kiểm thử tính đúng đắn của method server/discover

Với một triển khai quảng bá method **server/discover**, đừng đoán schema. Làm theo thứ tự:

1. Xác định tài liệu đặc tả, phiên bản, trạng thái chuẩn/experimental và phạm vi hỗ trợ của server.
2. Kiểm tra method thuộc **giao thức MCP**, một **extension** hay **API registry riêng**; chọn đúng kênh gọi.
3. Đối chiếu tên field, kiểu dữ liệu, cách xác thực, lỗi và quyền cache theo hợp đồng **đã công bố**.
4. Thử với server **có** và **không có** hỗ trợ method. Phản hồi JSON-RPC **-32601 Method not found** cho một method không được hỗ trợ là tín hiệu để sử dụng đường tương thích đã thiết kế; không tự chế payload khác.
5. Sau khi tìm được endpoint, vẫn thực hiện **initialize** và các bước liệt kê của server đích. Không coi metadata từ registry là quyền gọi tool.

Nếu hệ thống chỉ triển khai MCP cơ sở không định nghĩa **server/discover** cho phiên đó, hãy dùng cấu hình endpoint hoặc registry ở tầng ứng dụng và khả năng khám phá công cụ của MCP hiện hữu. Cách làm này giữ rõ ranh giới, tránh phụ thuộc vào tên method chưa có hợp đồng tương thích.

## 4. Từ tools/list đến tools/call: nơi quyền được thực thi

Client gọi công cụ bằng JSON-RPC theo tên và tham số công cụ đã liệt kê:

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "ORD-1009"
    }
  }
}
~~~

Một kết quả thành công có thể là:

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Đơn ORD-1009 đang được vận chuyển."
      }
    ],
    "isError": false
  }
}
~~~

Khi xử lý **tools/call**, server cần:

1. **Xác thực nguồn yêu cầu** theo transport và cơ chế ủy quyền đang sử dụng; tránh dùng một token hệ thống chung để đại diện sai cho nhiều người dùng.
2. **Kiểm quyền thực thi công cụ**, sau đó **kiểm quyền trên tài nguyên đích** từ chính tham số request; kiểm tra tenant/scope/ràng buộc nghiệp vụ.
3. **Xác thực input** theo schema, giới hạn độ dài/số lượng, kiểm tra dữ liệu thực tế và chống gọi các hệ thống ngoài phạm vi cho phép.
4. **Thực thi, giới hạn thời gian, ghi audit** với correlation ID và lượng thông tin nhạy cảm tối thiểu.
5. **Trả lỗi có kiểm soát** khi từ chối, tránh tiết lộ dữ liệu về tài nguyên mà người dùng không được truy cập.

Ẩn công cụ trong **tools/list** giúp giảm nhầm lẫn cho mô hình và người dùng nhưng **không đủ bảo vệ**: một client có thể tự tạo **tools/call** với tên công cụ đã đoán được. Server phải tự từ chối request trái phép.

### Ví dụ hai người dùng cùng một server

| Tình huống | Người dùng có scope **orders:read** | Quản trị viên có scope **orders:read** và **refund:approve** |
| --- | --- | --- |
| Nhìn capability **tools** trong initialize | Có | Có |
| Liệt kê **get_order_status** | Có | Có |
| Liệt kê **approve_refund** | Có thể bị ẩn | Có thể hiển thị |
| Gọi **get_order_status** trên đơn cùng tenant | Cho phép nếu đúng quyền dữ liệu | Cho phép nếu đúng quyền dữ liệu |
| Gọi **approve_refund** bằng tên đoán được | **Từ chối ở server** | Kiểm tra thêm trạng thái hoàn tiền, ngưỡng giá trị, quy trình duyệt |
| Quyền bị thu hồi sau tools/list | Request mới bị từ chối | Request mới bị từ chối nếu không còn điều kiện |

Không gộp dữ liệu khám phá của nhiều người dùng vào một cache chỉ khóa theo URL server. Với kết nối HTTP có phiên lâu dài, luôn kiểm tra ranh giới principal/tenant tại request; đừng dựa vào quyền tại thời điểm phiên được tạo.

## 5. Thực hành với Spring AI

### 5.1. Kiến trúc mẫu

Ứng dụng **orders-mcp** công bố một công cụ đọc trạng thái đơn hàng. Ứng dụng trợ lý dùng Spring AI MCP Client lấy tool và cung cấp cho **ChatClient**. Việc phân quyền nằm trong service nghiệp vụ của server.

~~~mermaid
flowchart LR
    User["Người dùng"] --> Chat["Ứng dụng ChatClient"]
    Chat --> Client["Spring AI MCP Client"]
    Client --> Transport["STDIO hoặc Streamable HTTP"]
    Transport --> Server["Spring AI MCP Server"]
    Server --> Tool["get_order_status"]
    Tool --> Policy["Kiểm quyền theo request"]
    Policy --> DB[("Orders DB")]
~~~

Tùy bản Spring AI, starter, tên property và interface trong ví dụ có thể thay đổi. Khóa phiên bản bằng Spring AI BOM tương thích với Spring Boot và kiểm tra tài liệu của đúng bản đang chạy. Đoạn code dưới đây minh họa cấu trúc tích hợp; các service nghiệp vụ là thành phần bạn cần tự xây dựng.

### 5.2. Tạo MCP Server

Với ứng dụng Spring Boot hỗ trợ HTTP, dùng starter MCP Server phù hợp cho Spring WebMVC:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
~~~

Một cách khai báo công cụ thường gặp trong Spring AI là **@Tool** và **MethodToolCallbackProvider**:

~~~java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;

@Component
class OrderTools {

    private final OrderPolicy policy;
    private final OrderRepository orders;
    private final RequestActorProvider actors;

    OrderTools(OrderPolicy policy,
               OrderRepository orders,
               RequestActorProvider actors) {
        this.policy = policy;
        this.orders = orders;
        this.actors = actors;
    }

    @Tool(description = "Tra cứu trạng thái đơn hàng được phép xem")
    public String getOrderStatus(
            @ToolParam(description = "Mã đơn hàng") String orderId) {

        RequestActor actor = actors.currentRequired();
        policy.requireCanReadOrder(actor, orderId);
        return orders.findStatusForActor(orderId, actor);
    }
}

@Configuration
class McpToolConfiguration {

    @Bean
    ToolCallbackProvider orderToolCallbacks(OrderTools orderTools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(orderTools)
                .build();
    }
}
~~~

**OrderPolicy**, **OrderRepository**, **RequestActorProvider** và **RequestActor** là các abstraction minh họa, không phải lớp có sẵn của Spring AI. Bạn cần triển khai chúng với hệ thống bảo mật/nghiệp vụ thực tế. Đặc biệt, **RequestActorProvider** phải lấy đúng principal của *lời gọi đang xử lý* qua cơ chế xác thực/ủy quyền đáng tin cậy, không lấy từ một tham số do mô hình sinh ra. Với xử lý bất đồng bộ, phải truyền ngữ cảnh bảo mật an toàn qua đúng boundary thực thi.

Một cấu hình kiểu minh họa cho HTTP transport:

~~~yaml
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
~~~

Kiểm tra key cấu hình và endpoint thực tế theo phiên bản starter đang dùng. Khi triển khai ở môi trường production, kết hợp xác thực/ủy quyền HTTP, TLS, giới hạn request và logging phù hợp.

### 5.3. MCP Client tích hợp ChatClient

Ở phía trợ lý, dùng MCP Client starter của bản Spring AI tương ứng:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
~~~

Client có thể kết nối tới một hoặc nhiều MCP Server đã cấu hình; với Streamable HTTP, hình thức thường gặp là:

~~~yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: https://orders.example.com
~~~

Thêm cấu hình bảo mật, đường dẫn MCP và tùy chọn session theo chính bản starter/transport mà hệ thống chọn. URL trên chỉ là địa chỉ minh họa.

Spring AI có thể cung cấp tool callbacks lấy từ MCP Client cho **ChatClient**. Ý tưởng kết nối:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatConfiguration {

    @Bean
    ChatClient ordersChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbacks) {
        return builder
                .defaultToolCallbacks(mcpToolCallbacks)
                .build();
    }
}
~~~

Nếu ứng dụng có nhiều **ToolCallbackProvider**, hãy chọn chính provider lấy từ MCP thay vì tiêm mơ hồ. Khi có nhiều server, cần quy định server nào được cấp cho mỗi ngữ cảnh người dùng và cách refresh callback khi catalog thay đổi.

**ChatClient không phải cơ chế phân quyền.** Prompt có thể hướng dẫn model khi nào nên chọn công cụ, nhưng model vẫn có thể đề xuất lời gọi ngoài chính sách. Phía server hoặc tầng thực thi được tin cậy phải đưa ra quyết định cuối cùng.

### 5.4. Chọn transport đúng ngữ cảnh

| Transport | Phù hợp khi | Điều cần kiểm tra |
| --- | --- | --- |
| **STDIO** | Khởi chạy MCP Server như tiến trình con cục bộ | Quản lý vòng đời tiến trình, quyền của user hệ điều hành, luồng stdin/stdout; không in log tùy ý ra stdout giao thức |
| **Streamable HTTP** | MCP Server chạy từ xa, nhiều ứng dụng/client truy cập | TLS, xác thực token, header/session, timeout, khả năng scale và cách quản lý principal |
| **HTTP+SSE kiểu cũ** | Cần tương thích client/server cũ | Hỗ trợ thực tế của phiên bản SDK; có phương án chuyển đổi sang transport mới |

Không đánh đồng transport với capability. Một nhóm tool có thể được công bố trên nhiều transport, nhưng quản lý danh tính và session khác nhau. Cũng không sử dụng một bearer token có quyền toàn hệ thống cho mọi người dùng nếu quyền cần được kiểm theo request.

## 6. Cơ chế tương thích khi đặc tả thay đổi

### 6.1. Quy tắc feature detection

Mỗi nâng cấp MCP nên tách thành ba quyết định:

1. **Phiên bản giao thức:** đọc **protocolVersion** được thương lượng, xác nhận client và server cùng hiểu cú pháp và lifecycle.
2. **Capability đã quảng bá:** chỉ gọi nhóm method hợp lệ theo capabilities thực tế và điều kiện phụ của method đó.
3. **Quyền của request hiện tại:** trước khi thực thi tool hoặc đọc resource, xác thực lại principal và các chính sách; không dùng kết quả từ phiên khác.

Trường hợp một triển khai mới bổ sung **server/discover** hoặc metadata capability mới, xây một **adapter theo phiên bản**:

~~~text
if discoveryContractSupportedByBothSides:
    discoverWithDeclaredSchema()
else:
    discoverFromConfiguredRegistryOrEndpoints()

initializeWithNegotiatedProtocol()
catalog = listSupportedObjects()

for each requested tool invocation:
    authorizeCurrentRequest()
    validateArguments()
    executeOrDeny()
~~~

Đây là thuật toán diễn giải, không phải source code của thư viện MCP. Tuyệt đối không gửi một trường **capabilities** tùy ý kèm theo **tools/call** rồi kỳ vọng server hiểu; chỉ dùng phần mở rộng nếu hợp đồng wire của bản đặc tả đang chạy định nghĩa nó.

### 6.2. Những thay đổi cần quản lý khi nâng phiên bản

- **Tên method và schema:** method mới, field bắt buộc mới, ý nghĩa field thay đổi, nội dung kết quả và phân trang.
- **Lifecycle và transport:** vị trí thực hiện initialization, thông tin session, cách đóng kết nối, HTTP endpoint, khả năng resume.
- **Danh sách công cụ động:** hỗ trợ notification **list_changed**, cache danh sách và thời điểm client refresh.
- **Chính sách bảo mật:** cách chuyển danh tính từ client đến server, ranh giới tenant, phạm vi OAuth token, audit và giới hạn truy cập.
- **Phụ thuộc Spring AI:** bản BOM, MCP Java SDK bên dưới, starter và API callback có thể thay đổi độc lập với nội dung business tool.

Không suy luận rằng phiên bản có ngày lớn hơn đương nhiên tương thích ngược với phiên bản cũ. Nếu hai phía không có giao thức chung đã xác nhận, lỗi kết nối sớm tốt hơn việc gửi các lời gọi mang ý nghĩa khác nhau.

## 7. Tình huống lỗi và phương pháp kiểm thử

| Tình huống | Quan sát hoặc tín hiệu | Cách xử lý nên có |
| --- | --- | --- |
| Client và server không thống nhất phiên bản | Phiên bản trả về không hỗ trợ hoặc khởi tạo lỗi | Dừng phiên/đàm phán theo spec; báo rõ phiên bản của hai phía |
| Client tự gọi **server/discover** nhưng server không có method đó | JSON-RPC **-32601 Method not found** | Dùng đường khám phá đã cấu hình; đánh dấu extension không hỗ trợ |
| Server không quảng bá nhóm **tools** | Thiếu nhóm capability thích hợp | Không giả định **tools/list** hay **tools/call** khả dụng |
| Tool vừa bị xóa/đổi schema | Có **list_changed**, catalog cũ hoặc lỗi khi gọi | Tải lại catalog, đối chiếu schema; chỉ retry thao tác an toàn |
| Client đưa sai argument | Không khớp **inputSchema**; có thể gặp **-32602 Invalid params** ở lớp RPC tùy vị trí kiểm tra | Sửa đầu vào; phân biệt lỗi giao thức với lỗi thực thi tool |
| User thiếu xác thực trên HTTP | HTTP **401** khi cơ chế auth áp dụng | Yêu cầu đăng nhập/token hợp lệ; không cấp token hệ thống thay user |
| User có token nhưng không đủ quyền | HTTP **403** hoặc kết quả lỗi có kiểm soát, tùy tầng từ chối | Từ chối thực thi; không tiết lộ dữ liệu tài nguyên |
| Tool chạy lỗi nghiệp vụ | Kết quả tool có **isError: true** khi lỗi được biểu diễn ở mức tool | Không coi đó là phản hồi thành công; hiển thị lỗi phù hợp |
| Hai user chia sẻ cache catalog | User A nhìn thấy/có thể gọi tool dành cho B | Tách cache theo principal/tenant/policy hoặc không cache phần nhạy cảm |
| Token bị thu hồi sau lúc liệt kê | **tools/list** cũ vẫn hiện tool | **tools/call** hiện tại phải bị chặn; cập nhật lại catalog khi thích hợp |
| Server discovery trỏ URL không tin cậy | Server giả hoặc endpoint ngoài allowlist | Xác minh endpoint/nguồn registry; chặn SSRF và không phát tán token |
| Timeout hoặc đứt kết nối khi thực thi | Không chắc nghiệp vụ đã hoàn thành | Dùng request ID/idempotency khi phù hợp; không tự retry thao tác có tác dụng phụ |

Phân biệt **lỗi JSON-RPC**, **lỗi HTTP/transport** và **lỗi nghiệp vụ của tool** để xử lý và đo lường đúng. Chẳng hạn, **-32601** nói rằng *method* không tồn tại; nó không nhất thiết có nghĩa một *tool name* không tồn tại bên trong một method hợp lệ. Tương tự, một tool trả **isError: true** khác với việc kết nối HTTP bị từ chối ngay từ đầu.

### 7.1. Bộ kiểm thử tích hợp tối thiểu

Chuẩn bị hai tài khoản: **reader** chỉ có **orders:read** và **approver** có thêm **refund:approve**. Dữ liệu đơn hàng thuộc hai tenant khác nhau. Sau đó kiểm tra:

1. **Handshake:** client và server đồng ý **protocolVersion**; kiểm tra đúng nhóm **capabilities** trong phản hồi.
2. **Discovery:** client tìm đúng endpoint; nếu **server/discover** không được hỗ trợ thì fallback không làm hỏng khởi tạo MCP.
3. **Catalog:** **tools/list** trả schema đúng, không làm lộ tool nhạy cảm nếu hệ thống có chính sách lọc catalog.
4. **Request hợp lệ:** reader đọc đơn thuộc tenant mình và nhận kết quả chuẩn.
5. **Vượt quyền:** reader gọi thẳng **approve_refund** bằng raw **tools/call**, kể cả khi tool không hiện trong catalog; server phải từ chối.
6. **Truy cập chéo tenant:** reader sửa **orderId** trỏ đến tenant khác; server phải từ chối ngay cả khi tool và scope đúng.
7. **Thay đổi quyền:** thu hồi scope sau lần gọi **tools/list**, sau đó thử **tools/call** với cùng phiên; kết quả phải bị từ chối.
8. **Thay đổi catalog:** server phát **notifications/tools/list_changed** nếu hỗ trợ; client làm mới danh sách và không dùng schema cũ.
9. **Sai phiên bản/field:** thử client không hỗ trợ method mới, body sai hoặc tham số thiếu để xác nhận lỗi có thể chẩn đoán.
10. **Gián đoạn và retry:** thử timeout với thao tác có tác dụng phụ; bảo đảm không thực hiện hai lần chỉ vì client thử lại.

Ví dụ về hai kiểm tra có giá trị nhất ở tầng service (pseudocode, độc lập framework test):

~~~text
given actor = reader(tenant=A, scopes=[orders:read])
when  call("get_order_status", orderId thuộc tenant=B)
then  result = DENIED
and   repository không trả dữ liệu đơn của tenant=B

given actor = reader(tenant=A, scopes=[orders:read])
when  call("approve_refund", orderId thuộc tenant=A)
then  result = DENIED
and   không có bản ghi hoàn tiền nào được tạo
~~~

Việc chạy bộ kiểm thử này qua chính transport MCP đã chọn giúp phát hiện lỗi truyền principal, caching hoặc lifecycle mà unit test của một lớp nghiệp vụ đơn lẻ có thể bỏ sót.

## 8. Bài thực hành mở rộng

**Bài toán:** Một trợ lý chăm sóc khách hàng có hai MCP Server: **orders-mcp** cung cấp **get_order_status**, **refunds-mcp** cung cấp **approve_refund**. Ứng dụng Spring AI phải chọn endpoint phù hợp, cho model khám phá công cụ và kiểm quyền ở từng yêu cầu.

Hãy triển khai theo thứ tự:

1. Dùng cấu hình endpoint hoặc một registry nhỏ để tìm hai server. Nếu đang thử một extension **server/discover**, viết rõ contract và điều kiện hỗ trợ; kiểm tra trường hợp không hỗ trợ.
2. Khởi tạo MCP Client tới mỗi server. Ghi lại **protocolVersion** và các nhóm **capabilities** đã được thỏa thuận.
3. Lấy danh sách tools và truyền các callback phù hợp vào **ChatClient**. Tách catalog theo ngữ cảnh quyền nếu cần.
4. Trên server, yêu cầu **orders:read** và kiểm tra tenant khi đọc đơn; yêu cầu **refund:approve** và điều kiện nghiệp vụ khi duyệt hoàn tiền.
5. Chạy toàn bộ ma trận kiểm thử ở mục 7.1, đặc biệt trường hợp trực tiếp gọi một tool bị ẩn và trường hợp scope bị thu hồi.
6. Mô phỏng server nâng bản, thay đổi catalog hoặc thay đổi contract của extension; quan sát điểm client cần refresh hoặc dừng vì không tương thích.

**Tiêu chí hoàn thành:** Hai user có thể dùng cùng hệ thống MCP nhưng chỉ nhận dữ liệu và thực hiện hành động được cấp quyền tại **thời điểm request**; việc thêm hoặc rút capabilities không khiến client gọi nhầm method; khi gặp phiên bản hoặc **server/discover** không tương thích, ứng dụng có lỗi rõ ràng và đường fallback được thiết kế trước.

## 9. Ghi nhớ khi thiết kế hợp đồng

- **Server discovery** trả lời “kết nối vào đâu”; **initialize.capabilities** trả lời “hai phía biết làm gì”; **tools/list** trả lời “những công cụ nào đang công bố”; **authorization theo request** trả lời “lời gọi hiện tại có được làm không”.
- **server/discover** chỉ được xem là MCP method khi đúng đặc tả/extension và phiên bản triển khai định nghĩa nó; tên gọi discovery chung không đủ để xác nhận hợp đồng wire.
- **Có capability không đồng nghĩa có quyền**. Quyền phải kiểm ở server khi xử lý từng lời gọi và tài nguyên cụ thể.
- Spring AI giúp đưa công cụ MCP vào **ChatClient**, nhưng chính sách xác thực, phân quyền, transport, version negotiation và xử lý lỗi vẫn là trách nhiệm của hệ thống.
- Khi thay phiên bản, hãy kiểm tra hợp đồng thực tế, notification và các trường hợp thất bại, không dựa duy nhất vào tên method hoặc phiên bản thư viện.

**Nguồn tra cứu khi triển khai:** Đặc tả MCP chính thức tại https://modelcontextprotocol.io/specification (nhất là phần lifecycle, tools, resources, authorization và phần thay đổi giữa các phiên bản); tài liệu Spring AI MCP tại https://docs.spring.io/spring-ai/reference/api/mcp.html. Đối chiếu các đoạn cấu hình và API với đúng phiên bản dependency mà dự án đã khóa.

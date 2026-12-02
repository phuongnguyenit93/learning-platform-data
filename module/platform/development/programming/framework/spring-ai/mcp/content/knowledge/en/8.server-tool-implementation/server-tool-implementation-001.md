# Khai báo công cụ bằng @McpTool và tham số bằng @McpToolParam

## Bối cảnh và mục tiêu

Trong module **SPRING_AI_MCP**, một **MCP Server** cung cấp các năng lực để MCP Client và ứng dụng AI khám phá rồi gọi theo **Model Context Protocol**. Sau khi chọn ranh giới nghiệp vụ của công cụ, bước hiện thực quan trọng là biến một phương thức Java thành **tool có tên, mô tả và hợp đồng đầu vào rõ ràng**, sau đó đăng ký nó với MCP Server để xuất hiện trong `tools/list` và được gọi qua `tools/call`.

Chương **Hiện thực và đăng ký công cụ phía server** tập trung vào hai annotation có mục đích riêng:

- **`@McpTool`** khai báo một phương thức là công cụ MCP, mô tả năng lực và tên công cụ được công bố.
- **`@McpToolParam`** mô tả tham số mà client phải gửi trong `arguments`, giúp tạo hoặc làm rõ JSON Schema đầu vào.

Kết thúc bài học, bạn có thể giải thích cách annotation biến thành hợp đồng trên wire, viết tool Java dễ kiểm thử, đăng ký đúng với Spring AI/MCP Java SDK, kiểm tra tool bằng Inspector và xử lý các lỗi đầu vào/ủy quyền trong thực tế.

> **Lưu ý phiên bản và tên API:** `@McpTool`/`@McpToolParam` là cách khai báo theo **hỗ trợ annotation của MCP Java SDK** trong các phiên bản cung cấp tính năng này. Chúng **khác** `@Tool`/`@ToolParam` của hệ thống Spring AI Tool Calling. Cách import, annotation scanner/registrar, kiểu kết quả, hỗ trợ tham số đặc biệt và cách kết nối vào Spring Boot auto-configuration có thể khác giữa các phiên bản. Các ví dụ trong bài minh họa hợp đồng ở tầng phương thức; trước khi build, chọn **một bộ phiên bản Spring AI + MCP Java SDK tương thích** và thay import/registrar theo API thật của bộ đó. **Chỉ gắn annotation không bảo đảm Spring AI starter tự đăng ký tool**.

## 1. Từ method Java tới công cụ MCP

MCP Client không gọi trực tiếp `OrderService.getStatus()` bằng Java reflection. Client chỉ nhìn thấy một **hợp đồng MCP** do server công bố: `name`, `description`, `inputSchema`, có thể kèm metadata khác tùy phiên bản. Khi client yêu cầu `tools/call`, server định tuyến tên tool và arguments tới handler tương ứng.

~~~mermaid
sequenceDiagram
    participant Dev as Người lập trình
    participant Scan as Annotation scanner / registrar
    participant Server as MCP Server
    participant Client as MCP Client / Inspector
    participant Tool as Service nghiệp vụ

    Dev->>Scan: Khai báo @McpTool + @McpToolParam
    Scan->>Server: Đăng ký tool definition + invoker
    Client->>Server: initialize
    Server-->>Client: serverInfo + capabilities
    Client->>Server: tools/list
    Server-->>Client: name + description + inputSchema
    Client->>Server: tools/call(name, arguments)
    Server->>Tool: Kiểm tra đầu vào/quyền rồi thực thi
    Tool-->>Server: Kết quả hoặc lỗi
    Server-->>Client: MCP tool result
~~~

Quá trình gồm **ba giai đoạn độc lập**:

1. **Khai báo:** Annotation đặt metadata cạnh Java method và parameters.
2. **Đăng ký:** Annotation scanner hoặc explicit registrar chuyển method thành tool definition/handler gắn với một MCP Server.
3. **Thực thi:** MCP Server đọc `tools/call`, bind `arguments`, validate, kiểm quyền rồi thực thi method.

Một ứng dụng có thể có method được annotate nhưng không xuất hiện trong `tools/list` nếu scanner không chạy, bean không được phát hiện hoặc registrar chưa kết nối với server. Ngược lại, khai báo capability `tools` trong handshake không tự đăng ký bất kỳ method nào.

### 1.1. Phân biệt các annotation liên quan

| Khái niệm | Vai trò | Cần xác minh |
| --- | --- | --- |
| `@McpTool` | Đánh dấu method MCP và metadata tên/mô tả | Annotation thuộc đúng MCP Java SDK version |
| `@McpToolParam` | Mô tả đầu vào của tool trên method parameters | Tên/kiểu/required/default được scanner chuyển thế nào |
| `@Tool` | Annotation thuộc Spring AI Tool Calling | Được Spring AI ToolCallbackProvider xử lý như thế nào |
| `@ToolParam` | Mô tả tham số của Spring AI tool | Không mặc định hoán đổi với `@McpToolParam` |
| `ToolCallbackProvider` | Cách phổ biến đưa Spring AI tools vào cơ chế tool calling | Starter MCP có bridge tương ứng không |
| MCP annotation scanner/registrar | Đăng ký các method `@McpTool` với MCP Server | Có trong SDK/starter đã chọn, cần bật/khai báo ra sao |

**Không tự suy** rằng gắn cả `@Tool` và `@McpTool` lên cùng một method sẽ làm công cụ được công bố “hai lần đúng cách”. Hai đường đăng ký khác nhau có thể dẫn tới trùng tên, trùng handler hoặc kết quả schema khác nhau. Nên chọn một cơ chế cho mỗi nhóm tool và kiểm tra catalog sau khởi động.

## 2. Chọn đúng phạm vi của method trước khi annotate

Một tool tốt thực hiện **một năng lực nghiệp vụ dễ mô tả**, thay vì công bố trực tiếp một loạt repository methods. Ví dụ hệ thống đơn hàng có các method nội bộ:

~~~text
OrderRepository.findById(orderId)
ShipmentGateway.getDeliveryState(orderId)
OrderPolicy.canView(actor, order)
OrderAudit.logRead(actor, orderId)
~~~

Thay vì công bố bốn tools bắt model tự gọi theo thứ tự, ta đưa ra **`get_order_status`**. Phía server giữ trách nhiệm gọi repository, shipping gateway và kiểm quyền. Tool contract không buộc MCP Client biết kiến trúc nội bộ.

| Tiêu chí | Method nên làm | Method không nên làm |
| --- | --- | --- |
| Mục đích | Một việc nghiệp vụ rõ ràng | `execute(action, payload)` cho hàng chục thao tác |
| Đầu vào | Vài tham số có ý nghĩa và kiểu rõ | Object `Map<String, Object>` tùy ý |
| Quyền | Một policy có thể kiểm tại server | Vừa đọc đơn vừa phê duyệt hoàn tiền trong cùng tool |
| Kết quả | Trả dữ liệu đã giới hạn đúng nhu cầu | Trả nguyên entity JPA và thuộc tính nhạy cảm |
| Lỗi | Có nhóm lỗi mô tả được | Để lộ stack trace hoặc trạng thái nội bộ |

Điều này giúp `@McpTool` có description ngắn gọn và `@McpToolParam` có tham số mà model ít nhầm.

## 3. Khai báo một @McpTool thuần tính toán

Để kiểm tra đường đi annotation trước khi thêm bảo mật hay database, hãy bắt đầu bằng công cụ `calculate_boxes`: tính số thùng cần để chứa một số món hàng với sức chứa mỗi thùng.

Ví dụ Java sau tập trung vào annotation và code nghiệp vụ. **Import `McpTool`/`McpToolParam` phải lấy từ package MCP SDK của phiên bản thực tế**; các class Spring trong ví dụ chỉ phục vụ việc quản lý bean.

~~~java
import org.springframework.stereotype.Component;

// Thêm import cho McpTool và McpToolParam theo phiên bản MCP Java SDK.
@Component
public class PackingMcpTools {

    @McpTool(
        name = "calculate_boxes",
        description = "Tính số thùng tối thiểu để đóng gói hàng; không thay đổi dữ liệu")
    public String calculateBoxes(
            @McpToolParam(description = "Số món hàng phải đóng gói")
            int itemCount,
            @McpToolParam(description = "Số món tối đa trong mỗi thùng")
            int itemsPerBox) {

        if (itemCount < 1 || itemCount > 10_000) {
            throw new IllegalArgumentException(
                "itemCount phải nằm trong khoảng 1..10000");
        }
        if (itemsPerBox < 1 || itemsPerBox > 10_000) {
            throw new IllegalArgumentException(
                "itemsPerBox phải nằm trong khoảng 1..10000");
        }

        int boxCount = (itemCount + itemsPerBox - 1) / itemsPerBox;
        return "Cần " + boxCount + " thùng.";
    }
}
~~~

Với `itemCount=23` và `itemsPerBox=10`, đầu ra mong đợi là **`Cần 3 thùng.`** Phép tính `(itemCount + itemsPerBox - 1) / itemsPerBox` làm tròn lên khi hai số nguyên dương; ở đây giới hạn tối đa bảo đảm phép cộng không tràn `int`.

Trong một số phiên bản `@McpToolParam` có thuộc tính `required` hoặc các thuộc tính tương đương để ghi rõ tham số bắt buộc. **Không đoán giá trị mặc định**: kiểm tra Java annotation definition của bản SDK và `inputSchema` thật từ `tools/list`. Với ví dụ này, cả hai tham số phải được server xử lý như bắt buộc, bất kể cách metadata được sinh.

### 3.1. Ý nghĩa từng thành phần

**`@McpTool`** là metadata để lớp đăng ký tạo tool name `calculate_boxes` và description. **`@McpToolParam`** là metadata của arguments: người gọi cung cấp hai số, không gửi một đoạn Java code hay tên service.

**`@Component`** chỉ đưa class vào Spring context. Nó **không thay thế** bước scanner/registrar tạo MCP tool specification. Một Spring bean không trở thành công cụ MCP chỉ vì tồn tại trong ApplicationContext.

### 3.2. Chỉ công bố method có giới hạn rõ

Nếu class còn chứa method nội bộ như `validateLimits()` hoặc `roundUp()`, hãy để chúng là method Java thông thường. Không đánh dấu `@McpTool` lên những helper đó. Một tool xuất hiện trong catalog chính là năng lực mà client có thể cố gọi trực tiếp.

## 4. @McpToolParam và JSON Schema đầu vào

MCP Client khám phá schema qua `tools/list`. Đối với `calculate_boxes`, **hợp đồng mục tiêu** là:

~~~json
{
  "name": "calculate_boxes",
  "description": "Tính số thùng tối thiểu để đóng gói hàng; không thay đổi dữ liệu",
  "inputSchema": {
    "type": "object",
    "properties": {
      "itemCount": {
        "type": "integer",
        "description": "Số món hàng phải đóng gói",
        "minimum": 1,
        "maximum": 10000
      },
      "itemsPerBox": {
        "type": "integer",
        "description": "Số món tối đa trong mỗi thùng",
        "minimum": 1,
        "maximum": 10000
      }
    },
    "required": ["itemCount", "itemsPerBox"],
    "additionalProperties": false
  }
}
~~~

**Đây là schema mong muốn, không khẳng định scanner của mọi phiên bản tự sinh tất cả các trường.** Một implementation có thể chỉ sinh `type`/`description`/`required`. Các ràng buộc `minimum`, `maximum` và `additionalProperties` phải được kiểm tra trong response thực tế; nếu adapter chưa thể hiện được, hãy dùng cơ chế custom schema được phiên bản hỗ trợ và vẫn kiểm tra giá trị ở server.

### 4.1. Kiểu Java và kiểu JSON

| Java parameter | JSON type thường dùng | Lưu ý |
| --- | --- | --- |
| `String` | `string` | Thêm `pattern`, `minLength`, `maxLength` khi cần |
| `int`, `Integer`, `long` | `integer` | Đặt khoảng hợp lệ; primitive không thay thế kiểm tra thiếu field |
| `boolean`, `Boolean` | `boolean` | Phân biệt absent và `false` nếu nghiệp vụ cần |
| `double`, `BigDecimal` | `number` hoặc biểu diễn chuỗi theo hợp đồng | Tiền tệ nên dùng định dạng chính xác, tránh làm tròn tùy ý |
| `enum` | `string` với `enum` nếu scanner hỗ trợ | Kiểm tra giá trị unknown và khả năng mở rộng |
| `List<T>` | `array` | Giới hạn `minItems`, `maxItems`, kiểu phần tử |
| Record/DTO | `object` lồng | Quy định field bắt buộc, độ sâu, kích thước tối đa |
| `Optional<T>` | Tùy cách bind của adapter | Test kỹ việc missing field và null; đừng suy đoán |

Với tham số tùy chọn, cần phân biệt:

- **Không gửi property**: field vắng mặt trong object `arguments`.
- **Gửi null**: property tồn tại với giá trị `null`.
- **Giá trị mặc định**: do schema annotation hoặc code/server binder áp dụng theo hợp đồng.

Một JSON Schema có `default` chỉ thông báo metadata, không có nghĩa mọi MCP Client tự điền default. Thiết kế tool nên có cách xử lý omission rõ ràng và được kiểm thử.

### 4.2. Tên tham số Java có thể bị mất khi biên dịch

Một số cơ chế tạo tool schema dùng **reflection** đọc tên method parameter. Nếu bytecode không giữ tên tham số, bạn có thể thấy `arg0`/`arg1` thay vì `itemCount`/`itemsPerBox`, hoặc SDK yêu cầu cung cấp tên theo metadata riêng. Với Maven Compiler Plugin, kiểm tra tùy chọn biên dịch lưu parameter names theo yêu cầu framework:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <parameters>true</parameters>
    </configuration>
</plugin>
~~~

Đây là cấu hình có thể hữu ích cho framework dùng Java reflection, **không thay thế việc kiểm tra schema**. Nếu `@McpToolParam` của SDK hỗ trợ trường `name`, dùng nó theo tài liệu phiên bản; không tự cho rằng tên annotation luôn ghi đè tên Java.

### 4.3. Không đặt thông tin bảo mật do model quyết định

Ví dụ tool đọc đơn hàng cần `orderId`, nhưng thông thường **không cần tham số `actorId`, `tenantId`, `isAdmin`** do mô hình cung cấp để quyết định quyền. Những thông tin đó phải đến từ request context được hệ thống xác thực đáng tin cậy, gắn với kết nối/phiên hoặc identity của caller theo transport.

## 5. Ví dụ tool truy vấn nghiệp vụ có kiểm quyền

Sau khi `calculate_boxes` hoạt động, ta tạo tool `get_order_status`. Nó trả trạng thái đơn mà actor đang yêu cầu **được phép xem**.

~~~java
import org.springframework.stereotype.Component;
import java.time.Instant;

// Sử dụng import McpTool/McpToolParam của MCP SDK đã chọn.
@Component
public class OrderMcpTools {

    private final OrderQueryService orderQueries;

    public OrderMcpTools(OrderQueryService orderQueries) {
        this.orderQueries = orderQueries;
    }

    @McpTool(
        name = "get_order_status",
        description = "Tra cứu trạng thái đơn của người gọi; không thay đổi dữ liệu")
    public OrderStatusResult getOrderStatus(
            @McpToolParam(description = "Mã đơn hàng, ví dụ ORD-1024")
            String orderId) {

        if (orderId == null || !orderId.matches("ORD-[0-9]{4,12}")) {
            throw new IllegalArgumentException("Định dạng orderId không hợp lệ");
        }

        // Service phải lấy danh tính của request đáng tin cậy và kiểm quyền.
        return orderQueries.getVisibleStatusForCurrentRequest(orderId);
    }
}

record OrderStatusResult(
        String orderId,
        String status,
        Instant updatedAt) {
}
~~~

`OrderQueryService` và `getVisibleStatusForCurrentRequest` là **lớp và method nghiệp vụ phải tự hiện thực**, không phải API có sẵn của Spring AI. Chúng cần:

1. Lấy actor đã xác thực đúng với MCP request đang xử lý.
2. Kiểm tra quyền dùng công cụ và scope `orders:read` nếu hệ thống áp dụng.
3. Kiểm tra quyền trên **đơn hàng cụ thể** và tenant của đơn.
4. Đọc dữ liệu, chỉ trả các trường cần cho người dùng.
5. Trả lỗi có kiểm soát nếu không đủ quyền, không để lộ dữ liệu của tenant khác.

**Cảnh báo về security context:** Tùy transport và execution model của SDK, tool callback có thể chạy trên một executor hoặc thread khác với tầng xác thực HTTP. Không giả định `SecurityContextHolder` hoặc một `ThreadLocal` luôn chứa actor đúng. Khi hỗ trợ truyền request context/transport identity, hãy sử dụng cơ chế tin cậy của phiên bản SDK và kiểm tra bằng integration test qua transport thật.

Với **STDIO**, server con thường chạy bằng danh tính OS của caller; không mặc nhiên có principal riêng cho từng lần gọi tool. Với **Streamable HTTP**, cần cấu hình xác thực/ủy quyền tương ứng và truyền danh tính từng request đúng boundary.

### 5.1. Tránh trả nguyên entity dữ liệu

Thay vì trả `OrderEntity` chứa địa chỉ, phương thức thanh toán, ghi chú nội bộ và quan hệ JPA, ví dụ trả `OrderStatusResult` có ba field. Điều này giảm nguy cơ đưa dữ liệu nhạy cảm vào context của mô hình và giúp contract độc lập với cấu trúc database.

Kiểu trả về record/object được serializer/adapter xử lý theo hỗ trợ phiên bản. Một số API chỉ nhận chuỗi hoặc content block trực tiếp; nếu vậy, chuyển kết quả qua adapter đã công bố và kiểm `tools/call` thực tế. Không tự cam kết mọi MCP annotation scanner tự biến record thành `structuredContent` hoặc `outputSchema`.

## 6. Đăng ký annotated tool vào MCP Server

Khai báo method mới chỉ là nửa đầu công việc. Để client nhìn thấy `get_order_status` trong `tools/list`, **phải có một đường đăng ký tool thực sự**. Có hai cách thường gặp trong các hệ SDK:

| Cách | Ý tưởng | Cần xác minh |
| --- | --- | --- |
| Annotation scanner/registrar | Quét bean có `@McpTool`, đọc `@McpToolParam`, tạo tool definition và invoker | Starter Spring AI đã bật scanner hoặc có bean registrar chưa? |
| Đăng ký tool specification tường minh | Tạo tool schema và handler rồi đưa vào MCP Server theo API SDK | Có còn dùng annotations hay cần tự mô tả schema? Đồng bộ hay async? |

**Đừng gán một tên bean/flag cấu hình tùy đoán cho scanner.** Phiên bản MCP Java SDK quyết định lớp registrar, API scan và cơ chế liên kết với Spring Boot. Cách kiểm chứng chắc chắn nhất là xem:

~~~text
1. packingMcpTools và orderMcpTools là Spring beans?
2. MCP annotation registrar/scanner được kích hoạt đúng cách?
3. Danh sách tool specification của server có calculate_boxes và get_order_status?
4. initialize trả capability tools?
5. tools/list trả đúng tool names và schema?
6. tools/call thực sự gọi đúng method Java?
~~~

Sơ đồ nối component:

~~~mermaid
flowchart TD
    Beans["Spring beans PackingMcpTools / OrderMcpTools"] --> Scanner["MCP annotation registrar"]
    Scanner --> Definitions["Tool definitions: name, schema, invoker"]
    Definitions --> Server["MCP Server sync/async"]
    Server --> Stdio["STDIO transport"]
    Server --> Http["Streamable HTTP transport"]
    Client["Inspector hoặc MCP Client"] --> Stdio
    Client --> Http
~~~

### 6.1. Sử dụng Spring AI starter phù hợp

Tùy bản Spring AI, MCP Server starter cho STDIO hoặc HTTP có thể có tên:

~~~xml
<!-- Phương án STDIO trong các bản Spring AI hỗ trợ starter này -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server</artifactId>
</dependency>
~~~

Với HTTP MVC, artifact thường gặp là `spring-ai-starter-mcp-server-webmvc`; WebFlux tương ứng có `spring-ai-starter-mcp-server-webflux`. Chọn một bộ starter/BOM thực tế tương thích.

Một cấu hình ứng dụng STDIO thường được minh họa như sau, **cần kiểm tra tên property phiên bản**:

~~~yaml
spring:
  application:
    name: order-mcp-server
  main:
    web-application-type: none
    banner-mode: off
  ai:
    mcp:
      server:
        enabled: true
        name: order-tools
        version: 1.0.0
        type: SYNC
        stdio: true
~~~

Khi dùng **STDIO**, server giao tiếp MCP qua `stdin`/`stdout`. Không để Spring Boot banner hoặc log tự do ghi vào stdout làm hỏng JSON-RPC; chuyển log application sang stderr. Khi dùng **Streamable HTTP**, cần endpoint, TLS, xác thực, session, timeout theo stack.

### 6.2. Một lời nhắc về @Tool và @McpTool trong cùng dự án

Nếu phiên bản starter của bạn công bố tools bằng **Spring AI `@Tool` + `MethodToolCallbackProvider`**, đó là *một đường tích hợp khác*. Mục tiêu bài này là **annotation MCP-native `@McpTool`**. Không gắn `@McpTool` vào class rồi chỉ đăng ký `MethodToolCallbackProvider` của Spring AI mà mặc định scanner sẽ hiểu annotation MCP-native. Hãy xác nhận cơ chế adapter được tài liệu bản đang dùng hỗ trợ.

Khi buộc phải hỗ trợ cả hai kiểu trong một server, dùng tên tool rõ ràng, kiểm tra trùng tên và thống nhất một nguồn quản lý schema để không có hai hợp đồng mâu thuẫn cho cùng nghiệp vụ.

## 7. Kiểm tra hợp đồng bằng Inspector

MCP Inspector giúp thử server độc lập với model và ChatClient. Với STDIO, Inspector cần biết lệnh chạy Java JAR hoặc command tương ứng. Ví dụ cách khởi chạy phổ biến (kiểm tra CLI của bản Inspector):

~~~bash
npx @modelcontextprotocol/inspector java -jar ./target/order-mcp-server.jar
~~~

Tên JAR chỉ là minh họa; dùng đường dẫn build thực tế. Inspector UI có thể yêu cầu chọn STDIO, điền command/arguments hoặc sử dụng cấu hình CLI đã truyền. Với HTTP, phải chọn transport phù hợp, không nhập HTTP URL trong chế độ STDIO.

### 7.1. Bước kiểm tra 1: initialize

Một phản hồi `initialize` thành công có dạng:

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {}
    },
    "serverInfo": {
      "name": "order-tools",
      "version": "1.0.0"
    }
  }
}
~~~

Đây là **dạng minh họa**; `protocolVersion` thực tế phụ thuộc phiên bản hai bên hỗ trợ. `serverInfo.version` là phiên bản ứng dụng server, không phải phiên bản giao thức.

### 7.2. Bước kiểm tra 2: tools/list

Inspector gửi tương đương:

~~~json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
~~~

Bạn cần thấy ít nhất:

~~~json
{
  "tools": [
    {
      "name": "calculate_boxes",
      "description": "Tính số thùng tối thiểu để đóng gói hàng; không thay đổi dữ liệu",
      "inputSchema": {
        "type": "object",
        "properties": {
          "itemCount": {"type": "integer"},
          "itemsPerBox": {"type": "integer"}
        },
        "required": ["itemCount", "itemsPerBox"]
      }
    },
    {
      "name": "get_order_status",
      "description": "Tra cứu trạng thái đơn của người gọi; không thay đổi dữ liệu",
      "inputSchema": {
        "type": "object",
        "properties": {
          "orderId": {"type": "string"}
        },
        "required": ["orderId"]
      }
    }
  ]
}
~~~

Đoạn trên minh họa **phần `result` đã rút gọn**, không phải toàn bộ envelope JSON-RPC. Nếu Inspector không thấy hai tool, kiểm tra registrar/scanner và bean trước khi sửa phương thức Java.

### 7.3. Bước kiểm tra 3: tools/call

Gọi:

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "calculate_boxes",
    "arguments": {
      "itemCount": 23,
      "itemsPerBox": 10
    }
  }
}
~~~

Kết quả thành công có thể như sau:

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Cần 3 thùng."
      }
    ],
    "isError": false
  }
}
~~~

Adapter có thể trả metadata hoặc kiểu content khác, và trường `isError` có thể được lược nếu thành công. Nếu phương thức trả đúng 3 nhưng Inspector không đọc được response, kiểm tra lỗi serialization, stdout và tương thích transport.

## 8. Thiết kế xử lý lỗi ngay trong tool

Một tool chắc chắn cần định nghĩa lỗi đầu vào, lỗi quyền và lỗi downstream. **`@McpToolParam` giúp mô tả/validate phần cấu trúc, không tự giải quyết mọi quy tắc nghiệp vụ**.

| Lỗi | Ví dụ | Kết quả mong đợi |
| --- | --- | --- |
| Sai kiểu JSON | `itemCount="twenty"` | Schema/binding error; không chạy phép tính |
| Thiếu trường bắt buộc | Không có `itemsPerBox` | Từ chối input theo contract |
| Giá trị ngoài khoảng | `itemsPerBox=0` | Lỗi nghiệp vụ có kiểm soát |
| Sai định dạng | `orderId="abc"` | Validation error, không truy cập DB |
| Không đủ quyền | Actor tenant A truy cập order tenant B | Từ chối, không lộ thông tin B |
| Server downstream lỗi | DB timeout hoặc service mất kết nối | Lỗi tạm thời rõ, giới hạn retry |
| Tool không tồn tại | `tools/call` với name không có | Lỗi có kiểm soát, không chạy method khác |
| Method MCP không có | Client gọi một method JSON-RPC unsupported | `-32601 Method not found` theo tầng giao thức |

Một lỗi xử lý tool có thể được server biểu diễn qua `isError: true`:

~~~json
{
  "jsonrpc": "2.0",
  "id": 4,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "itemsPerBox phải nằm trong khoảng 1..10000"
      }
    ],
    "isError": true
  }
}
~~~

Đây là **response minh họa**, không bảo đảm `IllegalArgumentException` luôn tự được adapter chuyển thành đúng shape trên. Cơ chế mapper/exception handler tùy MCP Java SDK. Cần phân biệt:

- **Lỗi JSON-RPC/transport:** parser, method, kết nối hoặc protocolVersion.
- **Lỗi binding/input schema:** JSON arguments thiếu hoặc sai kiểu.
- **Lỗi thực thi tool:** method đã được gọi nhưng quy tắc nghiệp vụ báo lỗi.

Đặc biệt, `-32601` chỉ là lỗi **method JSON-RPC** không tồn tại, không có nghĩa mọi trường hợp name của tool không có đều trả mã đó.

### 8.1. Không để exception gây lộ dữ liệu

Không trả raw SQL, stack trace, path server, token hoặc dữ liệu của người khác trong `content`. Ghi lỗi nội bộ vào log bảo vệ và trả thông báo đủ để người dùng sửa request. Với lỗi “không tìm thấy đơn” và “không có quyền xem đơn”, cân nhắc thông điệp tương đương theo chính sách bảo mật nhằm tránh lộ sự tồn tại của tài nguyên.

## 9. Tác dụng phụ và giao dịch

Tool `calculate_boxes` và `get_order_status` là tool đọc hoặc tính toán. Nhưng `create_return_request`, `cancel_order` hay `approve_refund` gây thay đổi trạng thái và cần biện pháp mạnh hơn.

**Nếu khai báo một tool ghi**, hãy xác định trước:

1. Quyền bắt buộc, phạm vi tenant và điều kiện nghiệp vụ.
2. Khi nào cần người dùng xác nhận hành động.
3. Transaction boundary hoặc mẫu outbox/saga nếu gọi nhiều service.
4. Idempotency key khi client có khả năng retry sau timeout.
5. Audit actor/request ID, trạng thái trước/sau, không lộ bí mật.
6. Timeout, giới hạn concurrent calls và cơ chế xử lý tác vụ chưa chắc đã hoàn tất.

Chỉ thêm `@McpTool` vào phương thức `approveRefund()` không bảo đảm tính an toàn giao dịch. Model có thể chọn sai tool, client có thể gửi raw `tools/call`, hoặc request có thể lặp lại sau mất kết nối. Server phải kiểm quyền và chống lặp ngay trong nghiệp vụ.

### 9.1. Ví dụ tách hai năng lực

~~~text
@McpTool get_refund_eligibility(orderId)
  -> Chỉ đọc: đủ điều kiện hay không, nguyên nhân

@McpTool create_refund_request(orderId, idempotencyKey)
  -> Có side effect: chỉ chạy sau ủy quyền/xác nhận phù hợp
  -> Từ chối nếu đã tạo request cùng mục đích
~~~

Đoạn trên diễn giải thiết kế, không phải cú pháp Java có thể biên dịch. Việc tách tool giúp description và quyền rõ ràng; không dùng một tool `manage_refund(action, payload)` cho cả hỏi thông tin và tạo giao dịch nhạy cảm.

## 10. Đồng bộ, bất đồng bộ và transport

Annotation mô tả *hợp đồng công cụ*; transport chỉ là cách các MCP messages đi qua client/server. Một tool có thể phục vụ qua **STDIO** hoặc **Streamable HTTP** tùy starter và cấu hình server, nhưng **identity/security context, lifecycle và timeout** khác nhau.

| Lựa chọn | Khi phù hợp | Điều cần chú ý |
| --- | --- | --- |
| STDIO + tool đồng bộ | Chạy server con trong môi trường cục bộ, thử bằng Inspector | stdout sạch; quyền OS của tiến trình; child process lifecycle |
| Streamable HTTP + WebMVC | HTTP server cùng Spring MVC/JPA/JDBC | Servlet threads, HTTP auth, connection pools |
| Streamable HTTP + WebFlux | Service dùng API non-blocking xuyên suốt | Event loop, Reactor context, tránh blocking |
| MCP SDK async tool handler | Tool có thể trả kết quả bất đồng bộ theo API được hỗ trợ | Scanner/registrar cần hỗ trợ kiểu trả về và propagating context |

**Không suy ra** `@McpTool` tự chuyển một method blocking thành async khi server dùng WebFlux. Nếu handler dùng JDBC trên event loop, cần tách thực thi blocking theo cơ chế phù hợp hoặc chọn WebMVC. Tương tự, type async của starter không biến mọi return type Java thành publisher được MCP SDK chấp nhận.

Khi async tool có context của người dùng, cần bảo toàn principal đáng tin cậy qua thread/scheduler boundary; không lưu actor trong field mutable của singleton tool bean.

## 11. Kết nối tới Spring AI MCP Client và ChatClient

Sau khi tool hoạt động qua Inspector, có thể sử dụng MCP Client để truy cập server rồi gắn tool callbacks vào **Spring AI ChatClient**. Vai trò của các thành phần:

~~~mermaid
flowchart LR
    U["Người dùng"] --> Chat["ChatClient"]
    Chat --> Model["Model chọn tool"]
    Model --> MCPClient["Spring AI MCP Client"]
    MCPClient --> MCPServer["Spring AI MCP Server"]
    MCPServer --> Annot["Tool được đăng ký từ @McpTool"]
    Annot --> Policy["Service, validation, authorization"]
    Policy --> Data[("Dữ liệu nghiệp vụ")]
~~~

Model chọn một tool dựa vào tên, description và `inputSchema`. Tuy nhiên, **model không phải cơ chế phân quyền**. Một MCP Client tự viết có thể gửi lời gọi tool mà model chưa hề chọn; server vẫn phải xác minh.

Một ý tưởng cấu hình ChatClient phổ biến trong Spring AI (cách lấy provider từ MCP Client phụ thuộc bản starter):

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AssistantConfiguration {

    @Bean
    ChatClient assistantChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpCallbacks) {
        return builder
                .defaultToolCallbacks(mcpCallbacks)
                .build();
    }
}
~~~

Ví dụ giả định đã có **một MCP callback provider phù hợp** được tạo bởi Spring AI MCP Client. Nếu có nhiều providers, hãy chọn/tổng hợp bằng qualifier/adapter tương ứng. Đừng lấy `ToolCallbackProvider` phục vụ **server** rồi giả định đó chính là callback provider của **client**.

### 11.1. Hai mức kiểm thử

- **MCP conformance:** Inspector hoặc MCP Client trực tiếp gọi `initialize`, `tools/list`, `tools/call`; xác nhận tên, JSON schema, kết quả và lỗi.
- **Model/tool selection:** gửi câu hỏi tự nhiên qua ChatClient; kiểm tra model chọn đúng công cụ, truyền arguments hợp lệ và tôn trọng ý định người dùng.

Nếu Inspector gọi tool thành công nhưng ChatClient không gọi, kiểm tra cấu hình model tool calling, provider callbacks và description. Nếu cả Inspector lẫn ChatClient đều không thấy tool, quay lại annotation registration.

## 12. Ma trận kiểm thử @McpTool/@McpToolParam

| Test | Input / tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Khởi động server có scanner đúng | Hai tools xuất hiện trong `tools/list` |
| T02 | `tools/list` kiểm schema | Tên arguments `itemCount`, `itemsPerBox`, `orderId` đúng |
| T03 | `calculate_boxes(23,10)` | `Cần 3 thùng.` |
| T04 | `calculate_boxes(20,10)` | `Cần 2 thùng.` |
| T05 | `itemsPerBox=0` | Lỗi validation/logic, không chia cho 0 |
| T06 | Thiếu `itemCount` | Từ chối theo hợp đồng required |
| T07 | `itemCount="many"` | Binding/schema error |
| T08 | `get_order_status("abc")` | Từ chối định dạng trước khi truy vấn |
| T09 | Actor tenant A, order tenant B | Từ chối ở server; không lộ dữ liệu |
| T10 | Thu hồi scope sau `tools/list` | `tools/call` tiếp theo vẫn bị từ chối |
| T11 | Bean bị bỏ khỏi component scan | Tool không xuất hiện; có chỉ dẫn kiểm đăng ký |
| T12 | Scanner không chạy | Bean có nhưng `tools/list` không thấy tool |
| T13 | Trùng `@McpTool(name)` ở hai beans | Phát hiện hoặc xử lý xung đột rõ; không chọn handler tùy ý |
| T14 | STDIO bị log làm nhiễu | Inspector báo lỗi, sửa bằng cách đưa log sang stderr |
| T15 | Server nâng SDK/schema | Hợp đồng client cũ được kiểm thử; có chiến lược phiên bản |

Trong test, đừng chỉ gọi trực tiếp Java method `calculateBoxes(23,10)`. Unit test như vậy xác nhận công thức nhưng **không xác nhận annotation scanner, schema, JSON binding và serialization MCP**. Cần ít nhất một integration test hoặc bài thử Inspector qua transport thật.

### 12.1. Ba tầng cần ghi bằng chứng

1. **Khởi tạo:** `initialize` thành công, serverInfo đúng, protocolVersion có thể thỏa thuận.
2. **Catalog:** `tools/list` trả đúng tool definitions, không trùng tên, kiểu arguments đúng.
3. **Lời gọi:** `tools/call` cho kết quả đúng hoặc lỗi được phân loại chính xác, đồng thời thực thi quyền theo request.

Khi nâng phiên bản Spring AI/MCP SDK, hãy chạy lại bộ ba kiểm tra. `serverInfo.version` đổi không tự nói rằng `@McpTool`/`@McpToolParam` đã bảo toàn schema: phải đối chiếu nội dung catalog thực.

## 13. Gỡ lỗi theo nơi phát sinh

| Triệu chứng | Nơi cần kiểm | Cách xử lý |
| --- | --- | --- |
| Không khởi tạo được MCP Server | Starter, transport, runtime, stdout | Xác nhận đúng starter và giao thức |
| Có Spring bean nhưng tool không thấy | Annotation scanner/registrar | Kích hoạt scanner đúng API; kiểm bean/class scanning |
| Tool tên là Java method không như mong muốn | Metadata `@McpTool` hoặc cách override name | Kiểm `tools/list`, đặt tên rõ theo API SDK |
| Tham số hiện `arg0`, `arg1` | Parameter names/reflection/annotation metadata | Biên dịch với `-parameters` nếu cần, kiểm scanner |
| `inputSchema` thiếu required field | Cách suy ra `required`/nullable | Xác minh `@McpToolParam` của version, test schema |
| Schema có `minimum` nhưng server vẫn nhận giá trị sai | Adapter không thực thi đầy đủ JSON Schema | Validation tại server/service |
| `tools/call` báo tên tool không tồn tại | Registrar không đăng ký hoặc sai tên | So name đúng theo `tools/list` |
| Tool bị gọi hai lần | Trùng registrar hoặc client retry | Kiểm đăng ký một lần; thêm idempotency với tool ghi |
| Tool nhận thiếu principal | Thread/context không được truyền đúng | Dùng identity propagation đáng tin cậy, integration test |
| Kết quả record bị serialize sai | Serializer/return-type support | Dùng result adapter hợp phiên bản, kiểm response raw |
| Client không thấy tool sau khi server thay đổi | Catalog cache/notification không xử lý | Làm mới `tools/list` theo khả năng `listChanged` |
| Model chọn sai tool | Tên/description quá chung hoặc quá nhiều tools | Chỉnh hợp đồng và kiểm model selection |

Khi log lỗi, ghi tên tool, correlation ID, thời gian xử lý, loại lỗi; tránh ghi token, toàn bộ `arguments` nhạy cảm hoặc dữ liệu cá nhân. Với STDIO, giữ stdout dành riêng cho JSON-RPC.

## 14. Bài thực hành: đăng ký và gọi hai tools

**Bài toán:** Xây một Spring AI MCP Server có hai công cụ được khai báo bằng `@McpTool` và tham số bằng `@McpToolParam`:

- `calculate_boxes(itemCount, itemsPerBox)` — tool thuần tính toán.
- `get_order_status(orderId)` — tool đọc, có kiểm tra định dạng và quyền theo actor.

### Các bước thực hiện

1. Chọn Spring Boot/Spring AI BOM/MCP Java SDK tương thích có hỗ trợ `@McpTool` và `@McpToolParam`; xác nhận package import, annotation scanner/registrar.
2. Tạo `PackingMcpTools` và `OrderMcpTools`, viết method Java có tên, description và parameter descriptions rõ.
3. Tạo service nghiệp vụ `OrderQueryService` đọc dữ liệu thử và kiểm quyền trên từng `orderId`.
4. Đăng ký hai class theo cơ chế annotation registrar của **SDK đã chọn**; không dựa vào `@Component` một mình.
5. Chạy MCP Server qua STDIO hoặc Streamable HTTP; bảo đảm lựa chọn transport khớp với MCP Inspector/Client.
6. Kiểm `initialize` và `tools/list`; ghi lại schema thật, đối chiếu tên, kiểu, required fields, giới hạn.
7. Gọi `calculate_boxes(23,10)` và kiểm ra `Cần 3 thùng.`; thử các đầu vào sai.
8. Gọi `get_order_status` với đơn cùng tenant, khác tenant và user thiếu scope; server phải từ chối các yêu cầu không có quyền.
9. Thử tắt annotation registrar hoặc thay tên tool trong môi trường test, xác minh lỗi phát hiện được và có thể khôi phục.
10. Kết nối MCP Client/ChatClient nếu cần và quan sát model chọn đúng tool trên câu hỏi tự nhiên.

### Phiếu ghi kết quả

| Mục | Điều kiện đạt | Dữ liệu cần ghi lại |
| --- | --- | --- |
| Giao thức | `initialize` thành công | protocolVersion, serverInfo |
| Đăng ký | Có 2 tool đúng tên | `tools/list` và metadata |
| JSON Schema | Parameters có kiểu và required đúng | Schema thực trả |
| Gọi hợp lệ | 23,10 → 3 thùng | `tools/call` response |
| Gọi sai | 0, thiếu field, sai kiểu bị từ chối | Loại lỗi và response |
| Phân quyền | Không đọc được order trái tenant | Policy decision và audit |
| Tương thích | Client/Inspector gọi được trên bộ version đang dùng | Java, Spring AI, MCP SDK, Inspector |
| ChatClient | Model chọn đúng tool khi được cấp | Tool-calling trace đã che bí mật |

**Tiêu chí hoàn thành:** Các annotations được scanner/registrar thực sự công bố thành MCP tools; `tools/list` có schema rõ; `tools/call` trả kết quả đúng, lỗi hợp lý; phân quyền nghiệp vụ không dựa vào tên tool hay prompt; việc chuyển sang ChatClient không làm thay đổi hợp đồng phía server.

## 15. Ghi nhớ

- **`@McpTool` khai báo method là MCP tool; `@McpToolParam` mô tả arguments.** Cần có scanner hoặc registrar để biến annotation thành tool definition/handler có thật.
- **`@McpTool` khác `@Tool` của Spring AI.** Kiểm tra đường đăng ký và tránh công bố trùng tên từ hai cơ chế.
- `inputSchema` là hợp đồng để client biết cấu trúc arguments; các ràng buộc nghiệp vụ và authorization vẫn phải chạy trong server.
- Đặt tên/description rõ và giới hạn scope của tool để model chọn đúng; tránh công bố repository methods hay tool tổng quát nhận payload tự do.
- **`tools/list` kiểm tra registration/schema, `tools/call` kiểm tra execution.** Unit test Java không thay thế integration test MCP.
- Tool đọc cần kiểm quyền dữ liệu; tool ghi còn phải xử lý transaction, idempotency, retry và audit.
- Transport STDIO hay Streamable HTTP quyết định cách trao đổi và danh tính; annotation không tự giải quyết bảo mật hoặc blocking/async.
- Trước khi nâng phiên bản, đối chiếu package/registrar thực tế và chạy lại các test handshake, catalog và lời gọi.

**Tài liệu để đối chiếu phiên bản:** Đặc tả MCP — https://modelcontextprotocol.io/specification (phần tools và lifecycle); MCP Java SDK — https://github.com/modelcontextprotocol/java-sdk; Spring AI MCP — https://docs.spring.io/spring-ai/reference/api/mcp.html; Spring AI Tool Calling — https://docs.spring.io/spring-ai/reference/api/tools.html. Chọn tài liệu tương ứng với dependency đã khóa và xác minh method/annotation registration bằng `tools/list` thực tế.

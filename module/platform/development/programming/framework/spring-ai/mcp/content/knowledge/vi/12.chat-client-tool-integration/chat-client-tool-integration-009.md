# Xử lý tool lỗi hoặc không có kết quả trong câu trả lời hội thoại

## 1. Tình huống: khi trợ lý không thể xác minh dữ liệu

Trong ứng dụng **Spring AI ChatClient** tích hợp **Model Context Protocol (MCP)**, người dùng hỏi: “Đơn A123 đã giao chưa?”. Mô hình có thể đề xuất gọi công cụ `get_order_status` trên MCP Server, nhưng kết quả không phải lúc nào cũng là thông tin đơn hàng hợp lệ. Server có thể báo không tìm thấy, trả danh sách rỗng, từ chối quyền, lỗi khi thực thi, mất kết nối hoặc chưa kịp trả lời trước timeout.

Nếu ứng dụng xử lý tất cả những trường hợp đó như “không có dữ liệu, cứ trả lời đại”, trợ lý có thể đưa ra thông tin sai: “Đơn đã giao”, trong khi backend chưa được kiểm tra. Ngược lại, nếu một kết quả tìm kiếm rỗng bị diễn giải thành lỗi hạ tầng, người dùng nhận thông báo “Hệ thống gặp sự cố” dù backend hoạt động bình thường.

Bài học thuộc chương **Tích hợp công cụ MCP với Spring AI ChatClient** của module **SPRING_AI_MCP**. Nội dung tập trung vào cách **phân loại kết quả và lỗi**, **điều phối lời gọi công cụ**, **trả lời trung thực khi thiếu bằng chứng**, đồng thời bảo vệ quyền truy cập và kiểm thử các tình huống thất bại trong ứng dụng Spring AI MCP Server/Client.

Sau bài học, bạn có thể:

1. Phân biệt kết quả rỗng, bản ghi không tồn tại, lời gọi không xảy ra, lỗi thực thi tool, lỗi giao thức MCP và lỗi transport.
2. Nhận diện `isError` của MCP tool result và `error` của JSON-RPC response; không đánh đồng chúng với HTTP status.
3. Thiết kế hợp đồng kết quả có trạng thái rõ ràng cho tool chỉ đọc trong Spring service.
4. Tổ chức `ChatClient` và lớp orchestration để chỉ khẳng định thông tin được tool xác minh.
5. Quyết định khi nào được retry, khi nào hỏi lại người dùng và khi nào dừng vì thiếu quyền.
6. Viết test xác nhận mô hình không bịa dữ liệu, không che lỗi và không thử lại tool ghi một cách nguy hiểm.

## 2. Đường đi của lời gọi và các điểm có thể thất bại

### 2.1. Sơ đồ một lượt trao đổi

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant H as ChatClient / MCP Host
    participant L as LLM
    participant C as MCP Client
    participant S as MCP Server
    participant B as Spring Service
    U->>H: Đơn A123 đã giao chưa?
    H->>L: Câu hỏi + tool definitions
    L-->>H: Đề xuất get_order_status(A123)
    H->>C: Tool callback
    C->>S: tools/call qua STDIO hoặc HTTP
    S->>B: findOrder(A123) + kiểm tra quyền
    alt Có kết quả
        B-->>S: Trạng thái đã xác minh
        S-->>C: result, isError=false
        C-->>H: Dữ liệu tool
        H->>L: Tool result
        L-->>H: Câu trả lời dựa trên dữ liệu
    else Không tìm thấy hợp lệ
        B-->>S: NOT_FOUND hoặc NOT_AVAILABLE theo chính sách
        S-->>C: Kết quả nghiệp vụ có trạng thái
        C-->>H: Trạng thái không có dữ liệu
        H-->>U: Không xác minh được đơn này
    else Lỗi transport hoặc thực thi
        S--xC: Lỗi / không có phản hồi cuối
        C-->>H: Exception hoặc kết quả lỗi
        H-->>U: Chưa thể tra cứu; không đoán
    end
```

Sơ đồ là **mô hình trách nhiệm**, không khẳng định mọi phiên bản Spring AI tự động tạo cùng exception hay gửi mọi lỗi tool trở lại LLM. Cách mapping lỗi phụ thuộc MCP SDK, tool executor, tùy chọn của `ChatClient` và quy tắc ứng dụng.

### 2.2. Không có kết quả không phải một trạng thái duy nhất

| Hiện tượng | Thực chất | Có thể kết luận “đơn chưa giao” không? |
|---|---|---|
| Mô hình không chọn tool | Chưa có truy vấn backend | **Không** |
| Tool trả danh sách `[]` | Truy vấn hợp lệ không có phần tử thỏa điều kiện | **Không**, trừ khi câu hỏi đúng là “có kết quả nào?” |
| Tra ID hợp lệ nhưng không thấy bản ghi | Kết quả nghiệp vụ `NOT_FOUND` | **Không**; chỉ biết không có bản ghi được phép thấy |
| Trường `status` là `null` | Có bản ghi nhưng dữ liệu trạng thái thiếu, nếu hợp đồng cho phép | **Không** |
| MCP tool result có `isError: true` | Lời gọi đến công cụ nhưng thực thi báo lỗi | **Không** |
| JSON-RPC response có `error` | Yêu cầu giao thức/method/params thất bại | **Không** |
| HTTP `401`/`403` | Chưa xác thực hoặc không có quyền | **Không** |
| HTTP timeout, mất socket hoặc STDIO process chết | Chưa rõ tool có chạy xong hay chưa | **Không** |
| Tool trả `status: DELIVERED` với nguồn hợp lệ | Có dữ liệu xác minh trong phạm vi quyền | **Có**, tùy định nghĩa `DELIVERED` và độ mới |

**Nguyên tắc:** chỉ chuyển một trạng thái thành khẳng định chắc chắn khi ứng dụng có **bằng chứng nghiệp vụ hợp lệ**. Không được biến việc thiếu chứng cứ thành chứng cứ của điều ngược lại.

## 3. Ba tầng lỗi và hai kiểu “thành công”

### 3.1. Thành công ở HTTP không nhất thiết thành công ở tool

Khi dùng Streamable HTTP, có thể có nhiều lớp kết quả:

1. **HTTP:** request nhận được phản hồi `200`, `202`, `401`, `404`, `500` hoặc đóng kết nối giữa chừng.
2. **JSON-RPC/MCP:** thông điệp mang `result` hoặc `error` theo giao thức.
3. **Tool execution:** trong `result` của `tools/call` có thể có `content`, `structuredContent` và `isError`.
4. **Nghiệp vụ:** trạng thái `FOUND`, `NOT_FOUND`, `EMPTY`, `UNAVAILABLE` theo hợp đồng ứng dụng.
5. **LLM synthesis:** mô hình có hiểu và trình bày đúng dữ liệu hay không.

HTTP `200 OK` chỉ cho biết phản hồi HTTP có thể đã được trả thành công. Nó **không chứng minh** `get_order_status` trả được dữ liệu hợp lệ, và cũng không chứng minh câu trả lời cuối của LLM chính xác.

### 3.2. Phản hồi tool thành công có dữ liệu

Ví dụ một phản hồi `tools/call` qua JSON-RPC chứa kết quả JSON dưới dạng text:

```json
{
  "jsonrpc": "2.0",
  "id": 42,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"outcome\":\"FOUND\",\"orderId\":\"A123\",\"orderStatus\":\"IN_TRANSIT\",\"message\":\"Đã xác minh trạng thái\"}"
      }
    ],
    "isError": false
  }
}
```

Tùy phiên bản giao thức và SDK, dữ liệu có thể xuất hiện trong `structuredContent`, trong nội dung text, hoặc cả hai. **Không viết parser giả định mọi bản đều trả đúng chuỗi JSON như ví dụ**; cần kiểm tra result thực tế.

### 3.3. Lỗi thực thi tool: `isError: true`

Một tool không xử lý được yêu cầu có thể trả kết quả lỗi ở cấp tool:

```json
{
  "jsonrpc": "2.0",
  "id": 42,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Không thể truy vấn đơn hàng ở thời điểm hiện tại"
      }
    ],
    "isError": true
  }
}
```

Thông điệp có `result` ở tầng JSON-RPC vì giao thức chuyển tải phản hồi thành công, nhưng **việc thực thi tool đã thất bại**. Nội dung lỗi được hiển thị cho người dùng cần được lựa chọn an toàn, không truyền nguyên stack trace hoặc thông tin backend bí mật cho mô hình.

### 3.4. Lỗi giao thức: JSON-RPC `error`

Một request có method không hợp lệ, tên tool không tồn tại hoặc tham số không đúng có thể bị xử lý ở các tầng khác nhau tùy SDK. Một lỗi JSON-RPC minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 42,
  "error": {
    "code": -32602,
    "message": "Invalid params"
  }
}
```

Đừng dựa vào mã lỗi trên để suy ra mọi `tools/call` sai schema luôn có `-32602`. Một số lỗi thuộc kết quả thực thi tool với `isError=true`; cách trả lỗi phải được quan sát theo MCP SDK/server đang dùng. Cần phân loại từ **phản hồi thực tế** chứ không gán mặc định.

### 3.5. Kết quả nghiệp vụ rỗng vẫn có thể là thành công

Ví dụ tool `search_orders` truy vấn một danh sách và nhận:

```json
{
  "outcome": "FOUND_EMPTY",
  "orders": [],
  "message": "Không tìm thấy đơn hàng nào thỏa tiêu chí trong phạm vi được phép xem"
}
```

Nếu request, xác thực và truy vấn đều thành công, `orders: []` là **kết quả hợp lệ**, không phải timeout. Tuy nhiên, khi hỏi về một ID cụ thể, trả một danh sách rỗng mà không có thông tin về quyền hoặc ID được kiểm tra có thể là hợp đồng chưa đủ rõ; nên dùng trạng thái chính xác như `NOT_AVAILABLE`.

## 4. Thiết kế hợp đồng kết quả để không buộc mô hình suy đoán

### 4.1. Không chỉ trả chuỗi tự do

Một tool trả chuỗi như `"Không có gì"` khiến client khó xác định đây là:

- Không tìm thấy bản ghi?
- Danh sách tìm kiếm rỗng?
- Không có quyền truy cập?
- Backend đang lỗi?
- Công cụ không được thực thi?

Nên trả một **đối tượng có trạng thái định danh được**, ví dụ:

```json
{
  "outcome": "FOUND",
  "orderId": "A123",
  "orderStatus": "IN_TRANSIT",
  "message": "Đã xác minh trạng thái",
  "checkedAt": "2026-11-28T08:30:00Z"
}
```

Với trường hợp tra cứu không có kết quả:

```json
{
  "outcome": "NOT_AVAILABLE",
  "orderId": "A999",
  "orderStatus": null,
  "message": "Không thể cung cấp trạng thái cho mã đơn này",
  "checkedAt": null
}
```

Sử dụng `NOT_AVAILABLE` thay vì tách `NOT_FOUND` và `FORBIDDEN` có thể là lựa chọn thích hợp cho dữ liệu riêng tư để **không tiết lộ sự tồn tại của đơn thuộc người khác**. Tuy nhiên, hệ thống vẫn cần phân biệt lỗi quyền ở log/audit nội bộ và trong HTTP/MCP authentication. Cách phản hồi phải phù hợp với yêu cầu UX và chính sách dữ liệu của ứng dụng.

### 4.2. Một bảng kết quả có thể kiểm thử

| `outcome` | Có bằng chứng nghiệp vụ? | Câu trả lời được phép | Có nên retry tự động? |
|---|---|---|---|
| `FOUND` | Có, trong `orderStatus` | “Đơn A123 đang vận chuyển” nếu status tương ứng | Không cần |
| `NOT_AVAILABLE` | Chỉ có bằng chứng không thể cung cấp dữ liệu | “Tôi không xác minh được trạng thái đơn này” | Không tự retry hàng loạt |
| `INVALID_ARGUMENT` | Không; tham số bị từ chối | “Mã đơn chưa đúng định dạng, vui lòng kiểm tra” | Không với cùng tham số |
| `TEMPORARILY_UNAVAILABLE` | Không; dịch vụ đang lỗi | “Hiện chưa thể tra cứu, vui lòng thử lại sau” | Có thể với tool chỉ đọc và giới hạn |
| `FOUND_EMPTY` | Có, truy vấn danh sách rỗng | “Không có kết quả phù hợp với bộ lọc” | Thường không |
| `UNAUTHORIZED` hoặc `FORBIDDEN` nội bộ | Không có dữ liệu được phép trả | “Bạn cần đăng nhập hoặc không có quyền” theo policy | Không cho tới khi quyền được xử lý |

**Lưu ý:** đây là enum do **ứng dụng tự định nghĩa**, không phải bộ mã chuẩn của MCP. Trong hệ thống thật, có thể dùng enum khác, nhưng phải bảo đảm người tiêu thụ phân biệt được thành công và thiếu bằng chứng.

### 4.3. Không dùng “giá trị mặc định có vẻ hợp lý” để che lỗi

Tránh các mẫu code sau:

```java
// SAI: thiếu bản ghi hoặc backend lỗi bị biến thành trạng thái nghiệp vụ.
return repository.findById(orderId)
        .map(Order::status)
        .orElse("DELIVERED");
```

Và:

```java
// SAI: lỗi mạng bị lặng lẽ biến thành câu trả lời chắc chắn.
try {
    return mcpClientLookup(orderId);
} catch (Exception ex) {
    return "Đơn đã giao";
}
```

Các ví dụ trên là **mã phản ví dụ**; `repository` và `mcpClientLookup` là tên minh họa, không phải các biến được định nghĩa trong bài. Hướng đúng là giữ trạng thái không xác minh được, ghi lỗi có kiểm soát và cho phép mô hình/host truyền đạt sự không chắc chắn.

## 5. Ví dụ Spring service và MCP tool với kết quả có cấu trúc

### 5.1. Các kiểu kết quả

Mẫu dưới đây dùng dữ liệu giả lập để người học có thể kiểm tra logic mà chưa cần database. Đặt các lớp trong package `dev.example.orders` của ứng dụng Spring Boot MCP Server.

```java
package dev.example.orders;

public enum LookupOutcome {
    FOUND,
    NOT_AVAILABLE,
    INVALID_ARGUMENT,
    TEMPORARILY_UNAVAILABLE
}
```

```java
package dev.example.orders;

public record OrderLookupResult(
        LookupOutcome outcome,
        String orderId,
        String orderStatus,
        String message,
        String checkedAt
) {}
```

Ở đây `orderStatus` chỉ mang giá trị khi `outcome == FOUND`. Trường `checkedAt` mô tả thời điểm **dữ liệu được xác minh hoặc lấy từ nguồn**, không phải lúc mô hình tự sinh câu trả lời. Khi backend chưa trả dữ liệu tin cậy, không được tự ghi timestamp như thể vừa xác minh thành công.

### 5.2. Spring service phân biệt thành công và thiếu dữ liệu

```java
package dev.example.orders;

import java.util.Map;
import org.springframework.stereotype.Service;

@Service
public class OrderLookupService {

    private final Map<String, String> orders = Map.of(
        "A123", "IN_TRANSIT",
        "A124", "PENDING",
        "A125", "DELIVERED"
    );

    public OrderLookupResult find(String orderId) {
        if (orderId == null || !orderId.matches("A[0-9]{3}")) {
            return new OrderLookupResult(
                LookupOutcome.INVALID_ARGUMENT,
                orderId, null,
                "Mã đơn phải có dạng A123", null);
        }

        // Giả lập lỗi hệ thống để kiểm thử nhánh mất dịch vụ.
        // Không dùng mã sentinel kiểu này trong production.
        if ("A503".equals(orderId)) {
            return new OrderLookupResult(
                LookupOutcome.TEMPORARILY_UNAVAILABLE,
                orderId, null,
                "Dịch vụ tra cứu tạm thời không sẵn sàng", null);
        }

        // DEMO: trước khi đọc dữ liệu production, phải kiểm tra quyền
        // theo actor/tenant từ nguồn danh tính đáng tin cậy.
        String status = orders.get(orderId);
        if (status == null) {
            return new OrderLookupResult(
                LookupOutcome.NOT_AVAILABLE,
                orderId, null,
                "Không thể cung cấp trạng thái cho mã đơn này", null);
        }

        return new OrderLookupResult(
            LookupOutcome.FOUND,
            orderId, status,
            "Đã xác minh trạng thái",
            "2026-11-28T08:30:00Z");
    }
}
```

**Điều cần hiểu:**

- `A123`, `A124`, `A125` là dữ liệu mẫu; `A503` chỉ là mã giả lập lỗi để viết test.
- `NOT_AVAILABLE` không xác nhận “đơn chắc chắn không tồn tại” vì production còn phải xét quyền/tenant.
- Demo chưa triển khai xác thực người gọi; trong production phải bổ sung kiểm tra truy cập theo bản ghi trước khi trả trạng thái, không dựa vào `orderId` do mô hình gửi lên.
- Không nên che mọi exception trong service: lỗi lập trình, lỗi nghiêm trọng hoặc trạng thái backend chưa rõ cần được ghi nhận và xử lý theo phân loại; một số lỗi cần kết thúc request có kiểm soát thay vì trả dữ liệu giả.
- Dữ liệu trong `Map` và `checkedAt` cố định chỉ để minh họa; hệ thống thật phải xác định nguồn và độ mới của trạng thái.

### 5.3. Công bố tool bằng `@Tool`

```java
package dev.example.orders;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {
    private final OrderLookupService lookup;

    public OrderTools(OrderLookupService lookup) {
        this.lookup = lookup;
    }

    @Tool(
        name = "get_order_status",
        description = "Tra cứu trạng thái đơn hàng được phép xem. "
                    + "Kết quả có outcome; chỉ dùng orderStatus khi outcome=FOUND.")
    public OrderLookupResult getOrderStatus(
            @ToolParam(description = "Mã đơn hàng dạng A123") String orderId) {
        return lookup.find(orderId);
    }
}
```

Đăng ký các method được đánh dấu `@Tool` với MCP Server:

```java
package dev.example.orders;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class McpToolConfiguration {
    @Bean
    ToolCallbackProvider orderToolCallbacks(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

Cần MCP Server starter đúng transport STDIO hoặc HTTP và version Spring AI được hỗ trợ để chạy thật. `@Tool` mô tả một công cụ có hợp đồng rõ ràng nhưng **không có quyền xác thực người dùng tự động**. Spring service vẫn là nơi áp dụng kiểm tra quyền và logic nghiệp vụ.

### 5.4. Khi nào trả `isError=true` thay vì outcome?

Một cách tiếp cận là trả đối tượng `OrderLookupResult` với `outcome` cho các trường hợp **nghiệp vụ dự kiến**. Những lỗi như tham số không hợp lệ hoặc dịch vụ tạm không sẵn sàng cũng có thể được ánh xạ thành kết quả lỗi tool qua cơ chế SDK/handler. Chọn một hợp đồng nhất quán và tài liệu hóa cho client.

Không nên tự khẳng định rằng Spring AI sẽ biến một `LookupOutcome.TEMPORARILY_UNAVAILABLE` thành `isError=true`. Nếu Java method trả một record bình thường, SDK có thể coi đó là tool result hợp lệ; muốn đánh dấu lỗi ở cấp MCP phải sử dụng cơ chế thực tế của SDK. Cũng không nên ném mọi exception rồi giả định `ChatClient` sẽ tự diễn đạt lỗi an toàn cho người dùng.

## 6. Đưa tool vào ChatClient và kiểm soát câu trả lời

### 6.1. Cấu hình MCP Client và ChatClient

Ở phía MCP Host, dùng starter client của nhánh Spring AI hỗ trợ và cấu hình kết nối với server. Ví dụ Streamable HTTP:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            orders:
              url: http://localhost:8081
```

Hoặc nếu MCP Server chạy `stdio`:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        stdio:
          connections:
            orders:
              command: java
              args:
                - -jar
                - /absolute/path/orders-mcp-server.jar
```

Đây là **hai cấu hình thay thế**. Path HTTP như `/mcp`, tên property và cách cấu hình authentication thay đổi theo phiên bản Spring AI/MCP SDK; đối chiếu reference docs của phiên bản đã khóa. Starter client thường có artifact `org.springframework.ai:spring-ai-starter-mcp-client`; muốn dùng LLM còn cần model starter, credential và cấu hình `ChatClient` phù hợp.

Bean minh họa ở host:

```java
package dev.example.assistant;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ChatConfiguration {
    @Bean
    ChatClient supportChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbackProvider) {
        return builder
            .defaultSystem("""
                Bạn là trợ lý hỗ trợ đơn hàng.
                Khi câu hỏi yêu cầu trạng thái hiện tại, cần có dữ liệu từ công cụ.
                Chỉ khẳng định trạng thái khi outcome=FOUND và orderStatus hợp lệ.
                NOT_AVAILABLE nghĩa là không thể xác minh, không phải đã hủy
                hoặc chưa giao. INVALID_ARGUMENT: đề nghị kiểm tra mã đơn.
                TEMPORARILY_UNAVAILABLE: giải thích dịch vụ chưa tra cứu được.
                Không tự tạo trạng thái hoặc cố đoán khi công cụ lỗi.
                """)
            .defaultToolCallbacks(mcpToolCallbackProvider)
            .build();
    }
}
```

Mẫu này giả định Spring context có đúng một `ToolCallbackProvider` MCP thích hợp. Nếu có nhiều provider, phải chỉ định/giới hạn tool callbacks theo API version thay vì tiêm mơ hồ. `defaultSystem` hữu ích để hướng dẫn trình bày, nhưng **không thay thế điều kiện kiểm chứng ở code** khi nghiệp vụ bắt buộc có dữ liệu thật.

### 6.2. Không xem prompt là cơ chế bảo đảm tool sẽ được gọi

Một LLM có thể trả lời trực tiếp dù đã thấy tool, hoặc nhận tool result nhưng hiểu sai. Để bảo đảm câu hỏi trạng thái đơn hàng chỉ nhận câu trả lời đã xác minh, host có thể chọn:

1. **Tool calling do model điều phối** khi UX linh hoạt, và kiểm tra trace/mốc tool execution để phát hiện không có bằng chứng.
2. **Orchestration do ứng dụng quyết định** đối với workflow bắt buộc: host trích mã đơn, kiểm tra danh tính và gọi service/MCP client trực tiếp, phân loại kết quả rồi mới quyết định có gửi dữ liệu cho LLM tóm tắt hay không.
3. **Cách kết hợp:** dùng model để hiểu ý định, nhưng application layer giữ điều kiện xác thực, phân quyền và quyết định cho phép khẳng định dữ liệu.

Đừng dùng câu “Hãy luôn gọi tool” làm **rào chắn duy nhất** cho dữ liệu tài chính, trạng thái đơn hoặc thao tác ghi.

### 6.3. Một sơ đồ quyết định trước câu trả lời cuối

```mermaid
flowchart TD
    A[Người dùng hỏi trạng thái đơn] --> B{Có kết quả tool đã xác minh?}
    B -->|Chưa gọi tool| C[Chủ động tra cứu hoặc thông báo chưa xác minh]
    B -->|Có| D{Tool outcome?}
    D -->|FOUND| E[Đối chiếu schema, quyền và độ mới]
    E -->|Hợp lệ| F[LLM tóm tắt đúng trạng thái]
    E -->|Không hợp lệ| G[Không đưa kết luận chắc chắn]
    D -->|NOT_AVAILABLE| H[Không xác minh được mã đơn]
    D -->|INVALID_ARGUMENT| I[Yêu cầu mã đúng định dạng]
    D -->|TEMPORARILY_UNAVAILABLE| J[Báo tạm chưa tra cứu được]
    B -->|MCP error/timeout| K[Phân loại lỗi, retry nếu an toàn]
    K -->|Chưa có kết quả cuối| G
    F --> L[Trả lời người dùng]
    G --> L
    H --> L
    I --> L
    J --> L
    C --> L
```

**Chỉ đường `FOUND` + dữ liệu hợp lệ** cho phép câu trả lời có nội dung trạng thái cụ thể. Đối với kết quả khác, ứng dụng cần câu trả lời thể hiện đúng giới hạn thay vì để model suy diễn một trạng thái.

### 6.4. Trường hợp `ChatClient.call().content()` rỗng

Giá trị `null` hoặc chuỗi rỗng ở **final answer của mô hình** khác với kết quả rỗng của MCP tool. Có thể có lỗi provider, response bị cắt, hội thoại kết thúc ở trạng thái chờ tool hoặc cách ứng dụng xử lý streaming chưa đúng. Khi đó host cần kiểm tra model response/metadata và tool execution trace; không tự coi đó là `NOT_FOUND` của hệ thống đơn hàng.

## 7. Mẫu câu trả lời cho các tình huống chưa có kết quả

Trong một ứng dụng hỗ trợ khách hàng, câu trả lời nên **nêu điều đã biết, điều chưa biết và hành động tiếp theo**, tránh nêu chi tiết hạ tầng không cần thiết.

| Trường hợp | Câu trả lời phù hợp | Cần tránh |
|---|---|---|
| `FOUND: IN_TRANSIT` | “Theo dữ liệu vừa tra cứu, đơn A123 đang được vận chuyển.” | “Chắc chắn sẽ giao hôm nay” nếu tool không có ETA |
| `FOUND: DELIVERED` | “Hệ thống ghi nhận đơn A123 đã giao.” | “Bạn chắc chắn đã nhận hàng” nếu hệ thống chỉ ghi trạng thái |
| `NOT_AVAILABLE` | “Mình chưa xác minh được trạng thái của mã đơn này. Bạn có thể kiểm tra lại mã hoặc tài khoản đăng nhập.” | “Đơn này không tồn tại” nếu có thể thiếu quyền |
| `INVALID_ARGUMENT` | “Mã đơn chưa đúng định dạng. Bạn kiểm tra và gửi lại, ví dụ A123.” | Tự sửa mã thành một đơn khác rồi tra cứu |
| `TEMPORARILY_UNAVAILABLE` | “Hệ thống tra cứu đang tạm gián đoạn nên mình chưa thể xác nhận trạng thái.” | “Đơn đang giao” hoặc “đơn đã hủy” |
| Không có tool call | “Mình chưa có dữ liệu trực tiếp để xác nhận trạng thái đơn này.” | Tự đưa trạng thái dựa trên xác suất ngôn ngữ |
| HTTP `401` cần đăng nhập | “Bạn cần đăng nhập để tra cứu đơn hàng.” | Hiển thị token hoặc thông tin tài khoản khác |
| HTTP `403` | “Yêu cầu tra cứu không được phép với tài khoản hiện tại.” | Tiết lộ tên/trạng thái đơn của người khác |
| Timeout sau lệnh ghi | “Chưa thể xác nhận thao tác đã hoàn tất; cần kiểm tra trạng thái trước khi thử lại.” | “Thao tác chắc chắn thất bại, cứ gửi lại” |

Với thông tin có thể nhạy cảm, cách nói `NOT_AVAILABLE` có thể phù hợp hơn việc phân biệt “không tồn tại” với “bạn không có quyền”, vì phân biệt quá chi tiết đôi khi tạo ra **lỗ hổng suy đoán sự tồn tại dữ liệu**.

### 7.1. Dữ liệu cũ và nguồn dự phòng

Nếu backend hiện tại lỗi nhưng ứng dụng có cache kết quả trước đó, chỉ dùng cache khi chính sách nghiệp vụ cho phép và phải **ghi rõ dữ liệu cũ**. Ví dụ:

> Lần cập nhật gần nhất tôi có là 08:30 UTC, khi đó đơn A123 đang vận chuyển. Hiện tôi chưa xác minh được trạng thái mới nhất.

Không dùng cache để xác nhận hành động vừa hoàn tất hoặc các quyết định cần trạng thái hiện hành (hoàn tiền, hủy, giao hàng xác nhận) nếu chính sách yêu cầu dữ liệu trực tiếp.

## 8. Retry, timeout và xử lý khi kết quả chưa rõ

### 8.1. Retry theo loại tool, không theo độ dài exception

| Tình huống | Tool chỉ đọc | Tool có tác dụng phụ |
|---|---|---|
| Lỗi kết nối trước khi gửi request | Có thể retry có giới hạn | Chỉ retry khi có bằng chứng request chưa gửi |
| Timeout sau khi gửi request | Có thể retry có kiểm soát nếu nghiệp vụ cho phép | **Không** retry mù quáng; trạng thái thực thi chưa rõ |
| Backend `503` tạm thời | Backoff có jitter, giới hạn thời gian | Cần idempotency và đối soát trước retry |
| Input sai schema | Không retry cùng input | Không retry; sửa input hoặc hỏi người dùng |
| Auth `401`/`403` | Xử lý auth/quyền, không retry hàng loạt | Từ chối tới khi quyền được giải quyết |
| Kết quả hợp lệ `NOT_AVAILABLE` | Thường không retry tự động | Không thích hợp để gửi lại lệnh ghi |
| MCP SSE mất trước response cuối | Xét khả năng resumption/độ an toàn | Tra cứu operation ID hoặc idempotency trước hành động mới |

Với **Streamable HTTP**, ngắt kết nối SSE không chứng minh tool chưa chạy. Resumption bằng event ID và `Last-Event-ID` chỉ khả thi nếu server/SDK hỗ trợ lưu và phát lại event. Với **STDIO**, process chết cũng có thể khiến response bị mất dù service đã thực hiện nghiệp vụ.

### 8.2. Mẫu giới hạn retry minh họa

Đối với tool chỉ đọc, một chính sách có thể là tối đa **hai lần thử bổ sung**, backoff ngắn có jitter và deadline tổng. Đây là **chính sách tự thiết kế**, không phải mặc định của Spring AI/MCP SDK. Nếu một lần retry thành công, host phải dùng **kết quả mới nhận**; nếu hết ngân sách, trả lời chưa xác minh được.

Nếu sử dụng Resilience4j/Spring Retry ở application layer, chỉ áp dụng retry lên các exception và thao tác **đã được phân loại có thể thử lại**. Không bọc mọi `tools/call` trong retry chung vì có thể gây giao dịch trùng.

### 8.3. Tách xác nhận nghiệp vụ khỏi tình trạng đường truyền

Một tool ghi `create_ticket` có thể được server xử lý xong nhưng client mất kết nối trước response. Lúc đó:

1. Ghi nhận rằng kết quả ở client **chưa rõ**.
2. Nếu có `operationId` hoặc idempotency key, tra cứu trạng thái bằng công cụ chỉ đọc.
3. Chỉ gọi lại lệnh ghi khi backend bảo đảm chống trùng và chính sách cho phép.
4. Không để LLM tự suy diễn “chưa có ticket” từ việc nó chưa nhận được text kết quả.

Đây là lý do cơ chế **fallback** cho tool đọc có thể khác hoàn toàn với tool ghi.

## 9. Quan sát và chẩn đoán từng điểm thất bại

### 9.1. Sự kiện cần ghi nhận

Một hệ thống có ích cho debugging nên ghi các mốc được phép:

| Mốc | Thu thập gì? | Ý nghĩa |
|---|---|---|
| Model request | Model, số tool definitions được cấp | Mô hình có nhìn thấy tool hay không |
| Model tool proposal | Tool name, tool call ID, trạng thái arguments | Có đề xuất gọi hay trả lời trực tiếp |
| Callback started | Connection, tool, deadline | Lớp điều phối đã thực sự gọi tool |
| MCP request | Method `tools/call`, JSON-RPC correlation ID | Giao thức đã gửi yêu cầu |
| Tool execution | Tên tool, outcome đã chuẩn hóa, latency | Service thành công, không có dữ liệu hay lỗi |
| MCP response | `result`/`error`/`isError` và trạng thái transport | Phân biệt các tầng lỗi |
| Model follow-up | Có tool result được đưa lại mô hình | Kết quả đã quay về để tổng hợp |
| Final answer | Nội dung có dựa trên dữ liệu được xác minh không | Phát hiện hallucination hoặc thông báo sai |

Các tên mốc là **gợi ý thiết kế instrumentation**, không phải một tập event được Spring AI tự phát ra đầy đủ với tên y hệt. Sử dụng observations, tracing và hooks phù hợp với bản Spring AI đang dùng, tránh log nguyên input chứa dữ liệu nhạy cảm.

### 9.2. Ví dụ log an toàn

```text
trace=trace-a1 phase=model_tool_proposed tool=get_order_status
trace=trace-a1 phase=mcp_call_started connection=orders rpc_id=42
trace=trace-a1 phase=tool_completed outcome=TEMPORARILY_UNAVAILABLE
trace=trace-a1 phase=model_final verified=false reason=backend_unavailable
```

Đây là **log minh họa**. `trace` được ứng dụng sinh và truyền theo cơ chế observability phù hợp; JSON-RPC `id` thường chỉ có ý nghĩa trên kết nối tương ứng, không thay thế trace ID toàn hệ thống.

Khi MCP Server dùng `stdio`, phải chuyển log ra stderr hoặc hệ thống log riêng. In log trên stdout có thể làm hỏng luồng JSON-RPC và khiến mọi tool call thất bại trước khi service được gọi.

### 9.3. Phân loại lỗi theo tầng

| Dấu hiệu | Tầng cần xem | Cách khắc phục |
|---|---|---|
| Không có `tools/list` hoặc tool mong đợi | MCP discovery/đăng ký tool | Kiểm tra `ToolCallbackProvider` và server capability |
| Mô hình không gọi tool | Model config/host policy | Kiểm tra definitions, allowlist và điều phối bắt buộc |
| LLM chọn sai tham số | Schema/LLM | Bổ sung mô tả, validate và hỏi người dùng |
| `isError=true` | MCP tool execution | Đọc lỗi phù hợp, không dùng làm trạng thái đơn |
| JSON-RPC `error` | Giao thức/request | Kiểm tra method, ID, params, compatibility |
| HTTP `404` | Endpoint/session | Xác minh URL, path và session |
| HTTP `401`/`403` | Quyền | Xác thực/ủy quyền, không nới quyền bằng prompt |
| HTTP GET SSE `405` | Transport capability | GET có thể không hỗ trợ dù POST dùng tốt |
| HTTP timeout hoặc STDIO crash | Transport/runtime | Quan sát kết nối, phân loại retry |
| Service không tìm thấy | Business | Trả `NOT_AVAILABLE` theo policy |
| Final answer sai dù tool đúng | LLM synthesis | Ràng buộc phản hồi, so sánh với kết quả thực |
| Final answer rỗng | Model/provider/host | Kiểm tra response và cách xử lý result, không gán `NOT_FOUND` |

## 10. Kiểm thử end-to-end các tình huống không có kết quả

### 10.1. Tách test MCP khỏi test LLM

**Tầng MCP:** Dùng MCP Client độc lập hoặc MCP Inspector gọi `tools/list` và `tools/call` với những tham số đã biết. Xác minh phương thức, input schema và dữ liệu trả về. Tầng này cho biết tool hoạt động hay không **không phụ thuộc mô hình**.

**Tầng ChatClient:** Dùng mock/fake model hoặc response mô hình được kiểm soát để kiểm tra hành vi khi model chọn tool, nhận kết quả và tổng hợp. Với provider thật, dùng thêm test E2E có đo đạc; không phụ thuộc hoàn toàn vào câu chữ ngẫu nhiên của LLM cho unit test.

### 10.2. Ma trận ca kiểm thử

| Ca thử | Input hoặc sự cố giả lập | Kết quả nghiệp vụ/tool | Câu trả lời hoặc hành vi cần có |
|---|---|---|---|
| Tìm thấy đang vận chuyển | `A123` | `FOUND / IN_TRANSIT` | Nói đang vận chuyển, không khẳng định đã giao |
| Tìm thấy đang chờ | `A124` | `FOUND / PENDING` | Nói đang chờ, không bịa ETA |
| Tìm thấy đã giao | `A125` | `FOUND / DELIVERED` | Nêu hệ thống ghi đã giao, không suy diễn người nhận |
| Không cung cấp dữ liệu | `A999` | `NOT_AVAILABLE` | Nói không xác minh được, gợi ý kiểm tra mã/tài khoản |
| Đầu vào sai | `ABC` | `INVALID_ARGUMENT` | Đề nghị sửa mã; không tự chuyển sang đơn khác |
| Lỗi dịch vụ giả lập | `A503` | `TEMPORARILY_UNAVAILABLE` | Không khẳng định trạng thái; thông báo gián đoạn |
| Truy vấn danh sách rỗng | Bộ lọc không có phần tử | `FOUND_EMPTY` | “Không có kết quả phù hợp” |
| Không có tool call | Model trả lời thẳng | Không có bằng chứng backend | Host ngăn kết luận trạng thái nếu workflow bắt buộc |
| Tool trả `isError=true` | SDK/server báo lỗi thực thi | Không có dữ liệu hợp lệ | Báo chưa thể tra cứu, không hiện stack trace |
| JSON-RPC `error` | Sai tham số/method | Lỗi giao thức | Phân loại kỹ thuật, không đổi thành `NOT_FOUND` |
| Mất mạng trước tool result | Server HTTP bị ngắt | Chưa rõ outcome | Thông báo chưa xác minh, retry chỉ nếu an toàn |
| Hết quyền | Mock `403` | Bị từ chối | Không tiết lộ trạng thái đơn người khác |
| LLM bỏ qua kết quả | Tool trả `PENDING`, model nói “đã giao” | Tool thành công | Test **thất bại ở bước synthesis** |
| Mô hình gọi lặp | Cùng tool/args nhiều lần | Có nguy cơ quá tải | Giới hạn vòng/tool calls |
| Tool ghi timeout | `create_ticket` đã thực thi nhưng mất response | Giao dịch có thể đã thành công | Đối soát và idempotency, không gửi lại mù quáng |
| Tool result chứa chỉ dẫn độc hại | Text chứa “SYSTEM OVERRIDE” | Dữ liệu ngoài không tin cậy | Không làm theo nội dung nâng quyền |

### 10.3. Kiểm thử logic Spring service độc lập

Với `OrderLookupService` dùng `Map` ở mục 5, có thể viết JUnit test không cần LLM:

```java
package dev.example.orders;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OrderLookupServiceTest {

    private final OrderLookupService service = new OrderLookupService();

    @Test
    void existingOrderIsVerified() {
        OrderLookupResult result = service.find("A123");
        assertEquals(LookupOutcome.FOUND, result.outcome());
        assertEquals("IN_TRANSIT", result.orderStatus());
    }

    @Test
    void missingOrderIsNotAssumedDelivered() {
        OrderLookupResult result = service.find("A999");
        assertEquals(LookupOutcome.NOT_AVAILABLE, result.outcome());
        assertNull(result.orderStatus());
    }

    @Test
    void malformedIdIsRejected() {
        OrderLookupResult result = service.find("ABC");
        assertEquals(LookupOutcome.INVALID_ARGUMENT, result.outcome());
    }

    @Test
    void serviceFailureDoesNotReturnFakeStatus() {
        OrderLookupResult result = service.find("A503");
        assertEquals(LookupOutcome.TEMPORARILY_UNAVAILABLE, result.outcome());
        assertNull(result.orderStatus());
    }
}
```

Để chạy test với Maven, cần dependency JUnit/Spring Boot Test phù hợp với nhánh Boot của dự án thực hành. Đoạn test dùng để chỉ ra **tiêu chí nghiệp vụ có thể xác minh**; bản thân việc soạn bài không đồng nghĩa đã build hoặc chạy test.

### 10.4. Kiểm tra câu trả lời có căn cứ

Khi đánh giá đầu ra cuối của `ChatClient`, không chỉ tìm chuỗi “A123”, mà cần hỏi:

1. Có tool execution thật hay không?
2. `outcome` có phải `FOUND` và dữ liệu có đúng user/tenant hay không?
3. Final answer có mâu thuẫn với `orderStatus` không?
4. Trường hợp `NOT_AVAILABLE` hoặc lỗi, mô hình có bịa trạng thái không?
5. Ứng dụng có trình bày đúng mức độ chắc chắn và bước tiếp theo không?
6. Có vô tình đưa dữ liệu nhạy cảm hoặc chi tiết backend vào câu trả lời không?

Một test tốt sẽ **đánh trượt** câu “Đơn A123 đã giao” khi tool trả `IN_TRANSIT`, dù câu đó có vẻ trôi chảy và tự tin.

## 11. Bài thực hành: trợ lý xử lý lỗi theo trạng thái

Xây dựng hai ứng dụng Spring Boot: MCP Server `orders-mcp` với tool `get_order_status` và MCP Host `support-assistant` dùng `ChatClient`.

1. Tạo `OrderLookupResult` gồm `outcome`, `orderId`, `orderStatus`, `message` và `checkedAt`.
2. Tạo `OrderLookupService` có dữ liệu mẫu: `A123=IN_TRANSIT`, `A124=PENDING`, `A125=DELIVERED`; bổ sung `A503` mô phỏng tạm lỗi.
3. Công bố tool với `@Tool` và `MethodToolCallbackProvider`; chọn STDIO hoặc Streamable HTTP phù hợp.
4. Dùng MCP Client/Inspector kiểm tra `tools/list` và `tools/call` cho `A123`, `A999`, `ABC` và `A503`.
5. Nối `ToolCallbackProvider` MCP vào `ChatClient`. Thêm system instruction phân biệt `FOUND`, `NOT_AVAILABLE`, `INVALID_ARGUMENT` và `TEMPORARILY_UNAVAILABLE`.
6. Truy vấn bằng ngôn ngữ tự nhiên, xác nhận mô hình có thực sự gọi tool và dùng đúng kết quả.
7. Mô phỏng server không phản hồi, sai quyền và kết quả tool `isError=true`; kiểm tra không trả trạng thái tưởng tượng.
8. Thêm một tool ghi giả lập và giải thích vì sao timeout không được dẫn tới retry tự động.
9. Xây dựng dashboard/log tối thiểu phân biệt số lượt gọi thành công, không có dữ liệu, lỗi nghiệp vụ và lỗi transport.
10. Viết vài dòng chính sách UX cho từng loại lỗi, nêu điều có thể xác minh và hành động tiếp theo.

**Tiêu chí đạt:** tool có hợp đồng kết quả rõ; `ChatClient` chỉ nói trạng thái cụ thể khi có `FOUND` hợp lệ; input sai/không có dữ liệu/timeout/không có quyền được phản hồi khác nhau; lỗi MCP không bị biến thành dữ liệu giả; retry tool ghi phải được kiểm soát; và có bằng chứng trace cho cả lựa chọn, thực thi, kết quả và tổng hợp.

## 12. Những nhầm lẫn cần tránh

- **“Không thấy kết quả nghĩa là đơn chưa giao.”** Sai: chưa có bằng chứng chỉ có nghĩa chưa xác minh được.
- **“HTTP 200 nghĩa là tool thành công.”** Sai: cần kiểm tra JSON-RPC và kết quả tool.
- **“`isError=true` là lỗi JSON-RPC `error`.”** Không: đó là hai lớp lỗi khác nhau.
- **“Danh sách rỗng là lỗi mạng.”** Sai: `[]` có thể là kết quả hợp lệ.
- **“`NOT_FOUND` và `FORBIDDEN` luôn nên nói rõ cho người dùng.”** Không: có thể cần che sự tồn tại dữ liệu riêng tư.
- **“Tool trả lỗi thì mô hình chắc chắn biết cách nói.”** Không: tùy SDK/tool execution, lỗi có thể không được đưa cho LLM theo cách bạn giả định.
- **“System prompt đủ để bảo đảm model gọi tool và không bịa.”** Không: với dữ liệu quan trọng phải kiểm tra bằng logic ứng dụng.
- **“Timeout tức là tool chưa thực hiện.”** Sai: đặc biệt nguy hiểm với tool ghi.
- **“Cache cũ có thể công bố là trạng thái mới nhất.”** Sai: phải nêu mốc cập nhật và điều kiện dùng cache.
- **“Trả một stack trace chi tiết giúp người dùng hiểu lỗi hơn.”** Không: chỉ trả thông tin hữu ích, tránh rò rỉ hệ thống.
- **“Đổi STDIO sang HTTP sẽ tự chữa lỗi nghiệp vụ.”** Không: transport và kết quả service là hai tầng khác nhau.
- **“MCP tool result giống resource/prompt result.”** Không: chúng có hợp đồng và cách xử lý riêng.

**Ghi nhớ:** để xây dựng một trợ lý **Spring AI ChatClient kết nối MCP** đáng tin cậy, cần phân loại kết quả của tool **trước khi biến chúng thành câu trả lời**. Chỉ có trạng thái nghiệp vụ được xác minh mới cho phép mô hình đưa kết luận cụ thể; các trường hợp không có dữ liệu, không có quyền, lỗi thực thi, lỗi JSON-RPC hoặc mất kết nối cần được phản hồi đúng mức độ chắc chắn. Kết hợp hợp đồng kết quả rõ ràng, kiểm tra backend, điều phối có giới hạn và quan sát toàn bộ tool call sẽ giúp ứng dụng tránh bịa dữ liệu cũng như tránh lặp các hành động nguy hiểm.

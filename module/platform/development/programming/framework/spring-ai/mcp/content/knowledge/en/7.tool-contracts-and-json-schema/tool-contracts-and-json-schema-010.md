# Duy trì tương thích khi thay đổi tên, tham số và kết quả công cụ

## 1. Vì sao hợp đồng MCP tool cần được quản lý phiên bản?

Trong **Spring AI MCP**, một MCP Server có thể công bố các công cụ (tools) để nhiều MCP Client và ứng dụng AI sử dụng. Một trợ lý viết bằng `ChatClient` có thể khám phá `get_order_status`, dựa vào mô tả và JSON Schema của tool để tạo tham số, rồi gọi công cụ bằng giao thức MCP. Khi hệ thống nghiệp vụ thay đổi, việc sửa một method Java tưởng như nhỏ có thể làm hỏng các client cũ hoặc khiến mô hình chọn công cụ sai.

Ví dụ, công cụ ban đầu nhận `orderId` và trả `{ "status": "SHIPPED" }`. Đội phát triển muốn đổi tên thành `track_order`, đổi `orderId` thành `orderCode`, đồng thời thay kết quả bằng `{ "deliveryState": "IN_TRANSIT" }`. Dù cách đặt tên mới hợp lý, một client đang gửi tham số `orderId` đến tool cũ sẽ không còn gọi được, và mã đang đọc trường `status` có thể bị lỗi.

Bài học thuộc chương **Thiết kế hợp đồng công cụ và JSON Schema**. Mục tiêu là học cách duy trì tương thích khi thay đổi **tên tool, tham số đầu vào, JSON Schema và kết quả đầu ra**, từ góc nhìn MCP Server, MCP Client, Spring service và `ChatClient`.

Sau bài học, bạn có thể:

1. Xác định phần nào của tool là hợp đồng công khai mà các client có thể phụ thuộc.
2. Phân biệt thay đổi tương thích, thay đổi có điều kiện và thay đổi phá vỡ tương thích.
3. Sử dụng JSON Schema để mô tả đầu vào/đầu ra và kiểm tra sự khác biệt giữa các phiên bản.
4. Triển khai song song tool cũ và tool mới bằng Spring AI `@Tool` và `ToolCallbackProvider`.
5. Lập kế hoạch deprecation, chuyển đổi client và loại bỏ tool cũ có kiểm soát.
6. Viết kịch bản kiểm thử hợp đồng, quyền truy cập và lỗi gọi công cụ qua STDIO hoặc HTTP.

## 2. Hợp đồng tool gồm những gì?

### 2.1. Từ MCP discovery đến lời gọi thực tế

```mermaid
sequenceDiagram
    participant H as MCP Host / ChatClient
    participant C as MCP Client
    participant S as Spring AI MCP Server
    participant B as Spring Service
    H->>C: Chuẩn bị tool callbacks
    C->>S: tools/list
    S-->>C: name, description, inputSchema, outputSchema nếu có
    H->>C: Gọi get_order_status với orderId
    C->>S: tools/call(name, arguments)
    S->>B: Xác minh dữ liệu và quyền, thực thi
    B-->>S: Kết quả nghiệp vụ
    S-->>C: Tool result / JSON-RPC error
    C-->>H: Nội dung kết quả cho mô hình/ứng dụng
```

MCP tool được công bố qua `tools/list`. Một tool definition thường có các thành phần:

| Thành phần | Ví dụ | Ảnh hưởng đến tương thích |
|---|---|---|
| `name` | `get_order_status` | Khóa để client gọi qua `tools/call`; đổi tên làm client cũ không tìm thấy tool |
| `description` | “Tra cứu trạng thái hiện tại của đơn hàng được phép xem” | Ảnh hưởng đến cách LLM lựa chọn tool, ngay cả khi schema giữ nguyên |
| `inputSchema` | Object có `orderId: string`, `required: ["orderId"]` | Quy định cấu trúc tham số được chấp nhận |
| `outputSchema` (tùy chọn) | Object có `orderId`, `status` | Mô tả cấu trúc đầu ra cho client có hỗ trợ, không phải mọi tool đều công bố |
| Ý nghĩa nghiệp vụ | `SHIPPED` nghĩa là đã bàn giao vận chuyển | Có thể làm hỏng client dù JSON vẫn parse được |
| Lỗi và quyền truy cập | Mã đơn không tồn tại, không có quyền, timeout | Client cần hiểu khi nào kết quả đáng tin hoặc có thể thử lại |

Hợp đồng thực tế còn bao gồm những điều không biểu diễn hết bằng schema: đơn vị tiền, múi giờ, cách chuẩn hóa mã, giá trị trả khi không tìm thấy, dữ liệu nào được phép tiết lộ và tool có tác dụng phụ hay không.

### 2.2. Ví dụ một tool phiên bản đầu

Đây là ví dụ **một phần tử trong kết quả `tools/list`**, không phải toàn bộ JSON-RPC response:

```json
{
  "name": "get_order_status",
  "description": "Tra cứu trạng thái đơn hàng mà người gọi được phép xem",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "minLength": 1,
        "description": "Mã đơn hàng, ví dụ A123"
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  },
  "outputSchema": {
    "type": "object",
    "properties": {
      "orderId": { "type": "string" },
      "status": {
        "type": "string",
        "description": "Mã trạng thái nghiệp vụ"
      }
    },
    "required": ["orderId", "status"],
    "additionalProperties": false
  }
}
```

`outputSchema` là khả năng tùy chọn của MCP, và việc framework tạo/đăng ký schema đầu ra thế nào phụ thuộc phiên bản MCP SDK và Spring AI. Ví dụ trên thể hiện **hợp đồng mục tiêu** để phân tích tương thích, không khẳng định mọi `@Tool` tự động công bố schema giống hệt.

Một lời gọi của client có thể có body JSON-RPC:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": { "orderId": "A123" }
  }
}
```

Client có thể nhận kết quả tool ở `result.content` (ví dụ text) và, với những server hỗ trợ, có thể có `result.structuredContent` theo hợp đồng đầu ra. **Kết quả nghiệp vụ** `{ "orderId": "A123", "status": "SHIPPED" }` không đồng nhất với toàn bộ JSON-RPC response. Nếu client cũ chỉ đọc nội dung text, chuyển sang chỉ xuất `structuredContent` mà không giữ định dạng cũ có thể phá vỡ tương thích.

## 3. Ma trận thay đổi: an toàn, có điều kiện và breaking

Không có một phép kiểm tra cú pháp duy nhất kết luận mọi thay đổi tương thích: client có thể dùng validator nghiêm ngặt, cache tool definition hoặc phụ thuộc ý nghĩa nghiệp vụ ngoài schema.

| Thay đổi | Đánh giá ban đầu | Nguyên nhân / điều kiện |
|---|---|---|
| Sửa lỗi chính tả trong mô tả, giữ nguyên ý nghĩa | Thường tương thích với code | Cần kiểm tra mô hình còn chọn đúng tool; mô tả có tác dụng hướng dẫn LLM |
| Đổi `name` của tool | **Breaking** | Client gọi tên cũ sẽ không tìm thấy tool |
| Thêm tool khác, giữ nguyên tool cũ | Thường tương thích | LLM có thể đổi cách lựa chọn khi có thêm tool; cần thử prompt/tool routing |
| Thêm tham số **không bắt buộc**, giữ mặc định cũ | Thường tương thích | Request cũ vẫn hợp lệ và ngữ nghĩa cũ phải giữ nguyên |
| Thêm tham số **bắt buộc** | **Breaking** | Request cũ thiếu trường mới sẽ bị từ chối |
| Đổi tên, xóa hoặc đổi kiểu tham số | **Breaking** | JSON Schema và dữ liệu của client cũ không còn khớp |
| Thu hẹp `enum`, giới hạn độ dài hoặc `pattern` | Có khả năng breaking | Giá trị trước đây hợp lệ có thể bị từ chối |
| Nới đầu vào, ví dụ chấp nhận thêm một `enum` value | Thường tương thích cho client cũ | Vẫn phải kiểm tra xử lý nội bộ, bảo mật và cách LLM chọn giá trị mới |
| Thêm trường **không bắt buộc** vào kết quả | Có điều kiện | Client cho phép trường mới thì ổn; validator với `additionalProperties: false` có thể từ chối |
| Xóa, đổi tên hoặc đổi kiểu trường đầu ra đã dùng | **Breaking** | Parser và logic nghiệp vụ của client cũ có thể lỗi |
| Thay đổi tập mã trạng thái trả về | Có điều kiện hoặc breaking | Client xử lý `enum` đóng có thể không biết mã mới |
| Đổi từ text sang structured content mà bỏ text cũ | Có khả năng breaking | Client đang đọc `content` sẽ mất dữ liệu |
| Đổi hành vi của tool từ chỉ đọc sang ghi | **Breaking nghiêm trọng** | Thay đổi quyền, phê duyệt và tác dụng phụ; không nên dùng lại hợp đồng cũ |

**Ví dụ:** thêm `locale` tùy chọn vào `get_order_status` và mặc định `vi` khi không truyền là một thay đổi tương thích về **đầu vào** nếu yêu cầu cũ vẫn hợp lệ và kết quả theo ngữ nghĩa cũ giữ nguyên. Nhưng đổi đầu ra `status: "SHIPPED"` thành `status: "Đang giao"` trên cùng trường có thể làm hỏng logic phân nhánh đang so sánh mã `SHIPPED`.

### 3.1. Ba chiều tương thích cần phân biệt

1. **Request compatibility:** các request hợp lệ theo hợp đồng cũ vẫn được server mới chấp nhận hay không?
2. **Response compatibility:** client cũ còn phân tích và hiểu đúng kết quả do server mới trả về hay không?
3. **Behavior compatibility:** tool vẫn giữ ý nghĩa, tác dụng phụ, quyền, đơn vị và quy tắc lỗi như cam kết hay không?

Ví dụ một tool đã đổi từ đồng sang nghìn đồng sẽ vượt qua kiểm tra JSON Schema `number`, nhưng vẫn là lỗi hợp đồng nghiêm trọng vì nghĩa của giá trị thay đổi.

## 4. Dùng JSON Schema để xác định ranh giới thay đổi

### 4.1. `required`, `properties` và `additionalProperties`

Xét `inputSchema` bản cũ:

```json
{
  "type": "object",
  "properties": {
    "orderId": { "type": "string", "minLength": 1 }
  },
  "required": ["orderId"],
  "additionalProperties": false
}
```

Một bản mới muốn nhận thêm ngôn ngữ hiển thị có thể bổ sung trường **tùy chọn**:

```json
{
  "type": "object",
  "properties": {
    "orderId": { "type": "string", "minLength": 1 },
    "locale": {
      "type": "string",
      "enum": ["vi", "en"],
      "default": "vi",
      "description": "Ngôn ngữ của nhãn trạng thái; bỏ qua để dùng vi"
    }
  },
  "required": ["orderId"],
  "additionalProperties": false
}
```

Vì `locale` **không** nằm trong `required`, request cũ `{"orderId":"A123"}` vẫn phù hợp với schema mới. Tuy nhiên, `"default": "vi"` là một **chú giải** của JSON Schema; nó không buộc mọi validator hoặc MCP SDK tự thêm giá trị mặc định. Server cần tự xử lý trường vắng mặt và dùng `vi` để giữ hành vi cũ.

Nếu thay `required` thành `["orderId", "locale"]`, request cũ sẽ không còn hợp lệ. Nếu đổi `orderId` thành `orderCode` mà bỏ trường cũ, tất cả client còn gửi `orderId` sẽ thất bại, đặc biệt với `additionalProperties: false`.

### 4.2. Phân biệt thuộc tính vắng mặt, `null` và chuỗi rỗng

Các request dưới đây có thể mang ý nghĩa khác nhau:

```json
{ "orderId": "A123" }
```

```json
{ "orderId": "A123", "locale": null }
```

```json
{ "orderId": "A123", "locale": "" }
```

Schema `locale` có `type: "string"` và `enum: ["vi", "en"]` sẽ không chấp nhận `null` hoặc chuỗi rỗng. Nếu muốn cho phép `null`, phải mô tả rõ trong schema, chẳng hạn `"type": ["string", "null"]`, đồng thời điều chỉnh `enum`/quy tắc tương ứng và xử lý bên Java. **Tùy chọn không đồng nghĩa với nullable**.

### 4.3. Giới hạn JSON Schema không thay cho kiểm tra nghiệp vụ

JSON Schema có thể thể hiện kiểu, tập giá trị, độ dài hoặc pattern, nhưng không xác minh được rằng người gọi sở hữu đơn A123, còn quyền đọc trạng thái, hoặc chỉ có thể hủy đơn ở giai đoạn cho phép. Những yêu cầu đó nằm trong Spring service và lớp bảo mật.

Tương tự, thay đổi schema không đảm bảo các method Java thực thi đúng hợp đồng. Cần thử thực tế **cả JSON mà client gửi** lẫn **đối tượng Java/server trả về**. Không nên dựa hoàn toàn vào việc IDE biên dịch hoặc `@ToolParam` được khai báo thành công.

### 4.4. Thiết kế `outputSchema` cho người tiêu thụ

Một phiên bản đầu ra ổn định nên làm rõ:

| Quy tắc | Cách thể hiện đề xuất | Mục đích |
|---|---|---|
| Mã trạng thái dành cho máy | `statusCode: "SHIPPED"` | Tránh dùng văn bản đã dịch trong logic điều kiện |
| Nhãn hiển thị cho người dùng | `statusLabel: "Đã bàn giao vận chuyển"` | Cho phép thay đổi ngôn ngữ mà không đổi mã |
| Thời điểm cập nhật | `updatedAt: "2026-11-28T08:30:00Z"` | Thể hiện múi giờ và cách so sánh thời gian |
| Định danh | `orderId: "A123"` | Tương quan với yêu cầu gốc |
| Kết quả không tìm thấy | Hợp đồng lỗi rõ ràng hoặc trường trạng thái rõ nghĩa | Tránh dùng thiếu dữ liệu như một trạng thái hợp lệ |

Ví dụ `outputSchema` cho một tool phiên bản mới:

```json
{
  "type": "object",
  "properties": {
    "orderId": { "type": "string" },
    "statusCode": {
      "type": "string",
      "description": "Mã trạng thái ổn định cho logic ứng dụng"
    },
    "statusLabel": { "type": "string" },
    "updatedAt": { "type": "string", "format": "date-time" }
  },
  "required": ["orderId", "statusCode", "statusLabel", "updatedAt"],
  "additionalProperties": false
}
```

Ví dụ schema trên chỉ mô tả **hình dạng đầu ra mới**. Vì bản cũ đã trả `status`, việc bỏ trường đó là một thay đổi breaking. Nên công bố tool mới có tên/version khác hoặc tiếp tục trả trường cũ trong giai đoạn chuyển đổi nếu nhu cầu và khả năng tương thích của client cho phép.

## 5. Chiến lược duy trì tương thích khi đổi tên hoặc thay hợp đồng

### 5.1. Giữ tên cũ cho thay đổi mở rộng an toàn

Nếu chỉ thêm một trường đầu vào tùy chọn, giữ nguyên hành vi và đầu ra cũ, có thể duy trì tên `get_order_status` để các client hiện tại tiếp tục hoạt động. Tuy vậy, cần kiểm tra mô hình có bắt đầu chọn tham số `locale` sai hoặc định dạng kết quả đổi ngoài ý muốn sau khi cập nhật mô tả/schema không.

**Đừng xem “không thay tên tool” là bằng chứng không breaking.** Một method Java đổi nghĩa, hoặc một trường response bị đổi tên, vẫn có thể phá vỡ client dù `tools/list` còn trả cùng một `name`.

### 5.2. Phiên bản hóa tên tool khi thay đổi lớn

Với thay đổi không tương thích, một cách minh bạch là công bố đồng thời:

- `get_order_status_v1`: nhận `orderId`, trả `orderId` và `status` như cũ.
- `get_order_status_v2`: nhận `orderId`, tùy chọn `locale`, trả `statusCode`, `statusLabel` và `updatedAt`.

Client cũ tiếp tục gọi `_v1`; client mới chọn `_v2` sau khi cập nhật. MCP **không yêu cầu** mọi tool đều dùng hậu tố `_v1`/`_v2`; đây là quy ước do đội phát triển tự đặt để quản lý hợp đồng lớn. Với một API không có phiên bản từ đầu, có thể giữ tên cũ như alias của v1 trong giai đoạn chuyển tiếp.

### 5.3. Alias và adapter để tránh nhân đôi nghiệp vụ

```mermaid
flowchart LR
    C1[MCP Client cũ] -->|get_order_status| T1[Tool adapter v1]
    C2[MCP Client mới] -->|get_order_status_v2| T2[Tool adapter v2]
    T1 --> S[OrderCatalogService<br/>nghiệp vụ chung]
    T2 --> S
    S --> DB[(Dữ liệu đơn hàng)]
    T1 --> O1[Response v1]
    T2 --> O2[Response v2]
```

Các adapter khác nhau về tên, tham số hoặc DTO, nhưng dùng chung một Spring service để thực hiện kiểm tra quyền và quy tắc tra cứu. Cách này giảm nguy cơ mỗi phiên bản áp dụng logic nghiệp vụ khác nhau. **Không tạo alias chỉ ở metadata** khi server thực tế chưa đăng ký method có tên đó; `tools/call` bằng tên alias phải được server xử lý thật.

### 5.4. Deprecation và thời điểm gỡ bỏ

Không có một thuộc tính `deprecated` của `@Tool` được bảo đảm hoạt động giống nhau ở mọi bản Spring AI/MCP. Có thể dùng mô tả tool và tài liệu tích hợp để thông báo tool cũ không được khuyến khích dùng nữa, nhưng việc deprecation phải có **kế hoạch chuyển đổi**:

1. Công bố tool v2 và ví dụ chuyển đổi request/response.
2. Giữ tool v1 trong khoảng thời gian đã thống nhất với các chủ client.
3. Đo lưu lượng gọi v1 theo client hoặc danh tính được phép ghi nhận.
4. Hỗ trợ cập nhật MCP Client, cấu hình tool callback và prompt dẫn hướng LLM.
5. Kiểm tra không còn client cần v1, rồi mới gỡ bỏ v1 theo chính sách phát hành.

Nếu đã có nhiều host bên ngoài, phải tính cả client không thể nâng cấp ngay hoặc cache `tools/list` lâu. Gỡ tool đột ngột có thể làm hỏng workflow không được nhìn thấy trong hệ thống kiểm thử nội bộ.

## 6. Ví dụ Spring AI: triển khai song song hợp đồng cũ và mới

### 6.1. Service nghiệp vụ chung

Ví dụ sử dụng dữ liệu mẫu để tập trung vào **tương thích công cụ**. Các record và class bên dưới có thể đặt trong cùng package `dev.example.orders` của một ứng dụng Spring Boot sử dụng phiên bản Spring AI hỗ trợ `@Tool` và `MethodToolCallbackProvider`.

```java
package dev.example.orders;

import java.util.Locale;
import java.util.Map;
import java.util.NoSuchElementException;
import org.springframework.stereotype.Service;

record OrderRecord(String orderId, String statusCode, String updatedAt) {}

@Service
class OrderCatalogService {
    private final Map<String, OrderRecord> orders = Map.of(
            "A123", new OrderRecord("A123", "SHIPPED", "2026-11-28T08:30:00Z"),
            "A124", new OrderRecord("A124", "PENDING", "2026-11-28T09:00:00Z")
    );

    OrderRecord findAuthorized(String rawOrderId) {
        if (rawOrderId == null || !rawOrderId.matches("A[0-9]{3}")) {
            throw new IllegalArgumentException("orderId phải có dạng A123");
        }

        // Dữ liệu demo không có danh tính người dùng. Trong production,
        // phải xác thực và kiểm tra owner/tenant tại service.
        OrderRecord result = orders.get(rawOrderId);
        if (result == null) {
            throw new NoSuchElementException("Không tìm thấy đơn được phép xem");
        }
        return result;
    }

    String label(String status, String rawLocale) {
        String locale = rawLocale == null ? "vi"
                : rawLocale.toLowerCase(Locale.ROOT);
        if (!locale.equals("vi") && !locale.equals("en")) {
            throw new IllegalArgumentException("locale phải là vi hoặc en");
        }
        return switch (status) {
            case "SHIPPED" -> locale.equals("vi")
                    ? "Đã bàn giao vận chuyển" : "Shipped";
            case "PENDING" -> locale.equals("vi")
                    ? "Đang chờ xử lý" : "Pending";
            default -> "Unknown";
        };
    }
}
```

Các mã trạng thái và thời điểm trên là dữ liệu mẫu, không phải nội dung giao dịch thật. Việc kiểm tra quyền được ghi rõ như một yêu cầu còn phải triển khai khi dùng dữ liệu người dùng; **không lấy `orderId` do mô hình gửi lên làm bằng chứng sở hữu đơn hàng**.

### 6.2. Hai adapter MCP tool với output khác nhau

```java
package dev.example.orders;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

record OrderStatusV1(String orderId, String status) {}
record OrderStatusV2(
        String orderId, String statusCode, String statusLabel, String updatedAt) {}

@Component
class OrderToolAdapters {
    private final OrderCatalogService catalog;

    OrderToolAdapters(OrderCatalogService catalog) {
        this.catalog = catalog;
    }

    @Tool(
        name = "get_order_status",
        description = "Tra cứu trạng thái đơn hàng (hợp đồng cũ; "
                    + "ưu tiên get_order_status_v2 cho tích hợp mới)")
    public OrderStatusV1 getOrderStatusV1(
            @ToolParam(description = "Mã đơn hàng, ví dụ A123") String orderId) {
        OrderRecord order = catalog.findAuthorized(orderId);
        return new OrderStatusV1(order.orderId(), order.statusCode());
    }

    @Tool(
        name = "get_order_status_v2",
        description = "Tra cứu mã và nhãn trạng thái đơn hàng cùng thời điểm "
                    + "cập nhật; locale tùy chọn vi hoặc en")
    public OrderStatusV2 getOrderStatusV2(
            @ToolParam(description = "Mã đơn hàng, ví dụ A123") String orderId,
            @ToolParam(description = "Ngôn ngữ nhãn: vi hoặc en", required = false)
                    String locale) {
        OrderRecord order = catalog.findAuthorized(orderId);
        return new OrderStatusV2(
                order.orderId(),
                order.statusCode(),
                catalog.label(order.statusCode(), locale),
                order.updatedAt());
    }
}
```

Khi `locale` bị bỏ trống, Java nhận `null` nếu cơ chế binding của phiên bản đó biểu diễn tham số không có giá trị như vậy; service áp dụng mặc định `vi`. Cần kiểm tra JSON Schema **thực tế từ `tools/list`** để bảo đảm `locale` không nằm trong `required` và nhận đúng `vi`/`en`. Nếu bản Spring AI bạn dùng sinh schema khác mong muốn, phải điều chỉnh theo API/schema customization được phiên bản hỗ trợ.

Ở đây **tên tool v1 vẫn là `get_order_status`** để client cũ không cần đổi cấu hình. `get_order_status_v2` trả dữ liệu có cấu trúc rõ ràng hơn. Các method chỉ điều phối; cả hai dùng `OrderCatalogService` chung.

### 6.3. Đăng ký provider cho MCP Server

```java
package dev.example.orders;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderMcpToolConfiguration {
    @Bean
    ToolCallbackProvider orderCallbacks(OrderToolAdapters adapters) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(adapters)
                .build();
    }
}
```

Cần sử dụng starter MCP Server phù hợp với **STDIO, WebMVC HTTP hoặc WebFlux HTTP** và import một Spring AI BOM tương thích với Spring Boot/JDK của dự án. Ví dụ chỉ triển khai lớp tool/service, nên chưa bao gồm Maven, security configuration, cấu hình transport hoặc toàn bộ application class. Những lựa chọn đó không thay đổi nguyên tắc quản lý tên và hợp đồng tool.

### 6.4. Kiểm tra hợp đồng được công bố

Sau khi MCP Client initialize thành công và gọi `tools/list`, hãy xác minh có đủ **hai tên** sau:

```text
get_order_status
get_order_status_v2
```

Tiếp theo gọi từng tool bằng `tools/call`:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": { "orderId": "A123" }
  }
}
```

Kết quả nghiệp vụ v1 dự kiến:

```json
{ "orderId": "A123", "status": "SHIPPED" }
```

Tool v2:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "tools/call",
  "params": {
    "name": "get_order_status_v2",
    "arguments": { "orderId": "A123", "locale": "vi" }
  }
}
```

Kết quả nghiệp vụ v2 dự kiến:

```json
{
  "orderId": "A123",
  "statusCode": "SHIPPED",
  "statusLabel": "Đã bàn giao vận chuyển",
  "updatedAt": "2026-11-28T08:30:00Z"
}
```

Hai kết quả bên trên là **payload nghiệp vụ mong đợi**, không phải cam kết rằng SDK trả chính xác chúng ở top-level JSON-RPC. Khi thử, cần trích dữ liệu từ `result.content` hoặc `result.structuredContent` theo định dạng thực tế của phiên bản MCP SDK.

## 7. Tương thích với `ChatClient` và các loại MCP Client

### 7.1. LLM chọn tool bằng tên, mô tả và schema

Trong một ứng dụng Spring AI, `ChatClient` có thể được cấp các tool callback lấy từ MCP Client. Mô hình nhìn thấy tên, mô tả và tham số công cụ; nó có thể đề xuất gọi tool tương ứng. Vì vậy khi công bố đồng thời v1 và v2, cần quyết định **tool nào được phép xuất hiện trong tập công cụ của trợ lý**.

Ví dụ, trợ lý mới chỉ nên được cấp v2 nếu đã chuyển đổi hoàn toàn, để tránh mô hình có lúc chọn v1 và có lúc chọn v2. Còn trợ lý cũ vẫn dùng v1 đến khi được nâng cấp. Việc kiểm soát này có thể thực hiện ở tầng cấu hình host/MCP tool callbacks theo API phiên bản Spring AI đang dùng; không mặc định mọi callback đều phải đưa vào một `ChatClient` duy nhất.

### 7.2. Discovery cache và thay đổi danh sách tool

MCP Client có thể lưu danh sách tool đã khám phá trong một phiên. Nếu server bật capability thông báo thay đổi danh sách tool, nó có thể gửi `notifications/tools/list_changed`; client phù hợp sẽ làm mới discovery theo cơ chế của SDK. Tuy nhiên **không được giả định** mọi client hỗ trợ nhận thông báo này hoặc tự cập nhật callback ngay lập tức.

Do đó, khi triển khai tool v2 hoặc gỡ tool v1:

- Kiểm tra ứng dụng có tải lại `tools/list` sau reconnect/restart hoặc khi nhận notification được hỗ trợ hay không.
- Đánh giá thời gian sống của tool callback cache và version của server.
- Kiểm thử cả client đang chạy trước triển khai và client khởi động mới.
- Nếu cần giới hạn gián đoạn, giữ song song hai phiên bản trong giai đoạn các host chưa refresh discovery.

### 7.3. Cùng contract nhưng transport khác nhau

Đổi MCP Server từ **STDIO** sang **Streamable HTTP** có thể buộc client đổi cấu hình transport, endpoint và xác thực, nhưng **không nhất thiết phải đổi tên tool hoặc JSON Schema**. Ngược lại, giữ nguyên transport không bảo đảm API tool tương thích.

Các phép kiểm thử hợp đồng nên chạy ở tầng `tools/list`/`tools/call` trên transport thực tế. HTTP status, JSON-RPC error và kết quả tool mang `isError` là các tầng lỗi khác nhau; cần kiểm tra đầy đủ để client không hiểu nhầm “không tìm thấy đơn” thành “kết nối MCP hỏng”.

## 8. Quy trình thay đổi hợp đồng an toàn trong dự án

### 8.1. Quy trình đề xuất

```mermaid
flowchart TD
    A[Đề xuất thay đổi tool] --> B[Chụp snapshot tools/list và ví dụ gọi v1]
    B --> C[So sánh input/output schema và ngữ nghĩa]
    C --> D{Breaking với client hiện tại?}
    D -->|Không| E[Mở rộng tương thích, giữ tên]
    D -->|Có| F[Tạo v2, giữ adapter v1]
    E --> G[Contract tests + tool routing tests]
    F --> G
    G --> H[Triển khai thử với các client đại diện]
    H --> I[Giám sát lời gọi và lỗi theo tên tool]
    I --> J{Đủ điều kiện gỡ v1?}
    J -->|Chưa| I
    J -->|Có| K[Thông báo, gỡ v1 theo lịch đã công bố]
```

Một quy trình cụ thể gồm:

1. **Ghi lại hợp đồng hiện tại:** tên tool, mô tả, schema đầu vào, schema đầu ra nếu có, ví dụ request/response, mã lỗi và quyền truy cập.
2. **Phân loại thay đổi:** xem có client nào sử dụng trường định thay đổi hoặc kiểm tra kiểu/kết quả một cách nghiêm ngặt.
3. **Chọn chiến lược:** giữ tên và mở rộng tương thích, hoặc công bố tool v2/alias riêng.
4. **Đồng bộ Spring service:** adapter cũ và mới dùng cùng quy tắc kiểm tra dữ liệu, phân quyền và logic thực thi.
5. **Kiểm tra kết quả tool thực:** không chỉ so sánh JSON Schema, còn kiểm tra `content`, `structuredContent`, lỗi và ý nghĩa dữ liệu.
6. **Thử với `ChatClient`:** mô hình phải chọn đúng tool, tạo tham số hợp lệ và không tưởng tượng kết quả khi tool lỗi.
7. **Triển khai dần:** quan sát số client còn gọi v1, tỷ lệ lỗi schema và lỗi nghiệp vụ; xác nhận gỡ v1 không làm hỏng workflow.

### 8.2. Ví dụ kế hoạch chuyển từ v1 sang v2

| Giai đoạn | Phía server | Phía client | Điều kiện qua bước |
|---|---|---|---|
| Chuẩn bị | Ghi snapshot schema v1 và kết quả thực | Xác định những host đang gọi v1 | Đã có bộ phép thử v1 có thể chạy lại |
| Công bố | Thêm v2, vẫn giữ v1 | Host cũ tiếp tục dùng v1 | Cả hai tool cùng hoạt động và đúng quyền |
| Chuyển đổi | Theo dõi mức dùng v1/v2 | Host mới dùng v2; cập nhật parser/prompt | Test và log không còn lỗi hợp đồng v2 |
| Thông báo loại bỏ | Đánh dấu v1 là phiên bản cũ qua tài liệu/mô tả | Chủ client lên lịch cập nhật | Có lịch và xác nhận từ các nhóm liên quan |
| Gỡ bỏ | Gỡ v1 trong release phù hợp | Mọi host đã chuyển v2 | Không còn lời gọi v1 quan trọng trong cửa sổ quan sát |

## 9. Kiểm thử hợp đồng và xử lý lỗi khi đổi phiên bản

### 9.1. Bộ ca kiểm thử tối thiểu

| Ca kiểm thử | Input / sự kiện | Kết quả mong đợi |
|---|---|---|
| Discovery bản cũ | `tools/list` sau khi thêm v2 | Vẫn có `get_order_status` với input schema cũ |
| Gọi v1 từ client cũ | `get_order_status({"orderId":"A123"})` | Thành công; trả `status: "SHIPPED"` như cam kết |
| Gọi v2 thiếu optional | `get_order_status_v2({"orderId":"A123"})` | Hợp lệ; áp mặc định `locale=vi` ở service |
| Gọi v2 có optional | Truyền `locale: "en"` | Trả `statusCode` ổn định, nhãn tiếng Anh |
| Tham số bắt buộc bị thiếu | Không gửi `orderId` | Bị từ chối theo schema/validation, không chạy truy vấn sai |
| Tham số không được phép | Truyền `locale: "fr"` | Bị từ chối hoặc trả lỗi đầu vào rõ ràng |
| Sai tên tool | Gọi `track_order` khi chưa công bố | Lỗi tool không tồn tại, không tự chọn tool khác |
| Đầu ra v1 được kiểm tra nghiêm | Consumer v1 dùng parser/schema cũ | Không có thay đổi trường hoặc ngữ nghĩa ngoài hợp đồng |
| Lỗi dữ liệu | `orderId` hợp lệ nhưng không tồn tại | Lỗi/kết quả nghiệp vụ có thông điệp phù hợp; không bịa trạng thái |
| Lỗi quyền | User tenant A gọi đơn tenant B | Server từ chối truy cập, không rò rỉ dữ liệu |
| Tool discovery bị cache | Client đã chạy trước khi thêm v2 | Có cách refresh/reconnect để phát hiện v2 |
| Lỗi mạng giữa tool call | Đóng kết nối STDIO/HTTP | Phân loại lỗi transport, không mặc định nghiệp vụ chưa chạy |
| LLM chọn sai version | Hai tool cùng hiện trong `ChatClient` | Host có chiến lược giới hạn tool và bài kiểm tra routing phù hợp |

### 9.2. Snapshot hợp đồng thay vì chỉ kiểm tra mã Java

Trong bộ kiểm thử thực tế, có thể lưu **bản chụp đã chuẩn hóa** của `tools/list` làm dữ liệu kiểm thử (fixture) trong dự án. So sánh theo cấu trúc JSON sau khi bỏ những metadata biến động không liên quan. Khi có khác biệt trong `name`, `required`, `type`, `enum`, `additionalProperties` hay `outputSchema`, cần xét tác động trước khi chấp nhận.

Không nên so sánh nguyên văn mọi ký tự của JSON: thứ tự key object không có ý nghĩa trong JSON và một số SDK có thể xuất schema với thứ tự hoặc mô tả khác. Kiểm tra cấu trúc và hợp đồng nghiệp vụ có giá trị hơn so sánh text thuần.

### 9.3. Kiểm thử consumer-driven

Một bộ test phía server có thể chứng minh `tools/call` chạy đúng, nhưng chưa chứng minh các MCP Client đang hoạt động sẽ tương thích. Có thể yêu cầu chủ client cung cấp mẫu các request, cách họ phân tích kết quả và điều kiện xử lý lỗi để kiểm thử sau khi nâng cấp.

Đặc biệt với `ChatClient`, cần kiểm tra cả câu hỏi tự nhiên:

> “Đơn A123 đang ở trạng thái nào, giải thích ngắn gọn bằng tiếng Việt?”

Trợ lý mới nên dùng v2, dựa vào `statusCode` và `statusLabel` trả về. Khi service từ chối vì không có quyền hoặc trả lỗi, mô hình phải báo chưa tra cứu được thay vì tự suy đoán đơn đã giao. Với trợ lý cũ, test phải xác minh nó vẫn gọi v1 và đọc được `status`.

### 9.4. Lỗi hợp đồng khác với lỗi giao thức và lỗi nghiệp vụ

| Lỗi | Dấu hiệu thường gặp | Cách xử lý |
|---|---|---|
| Không có tool | `tools/call` tham chiếu `name` không được công bố | Làm mới discovery, dùng tên công khai đúng hoặc cập nhật client |
| Schema đầu vào không khớp | Thiếu `required`, sai `type`, sai `enum` | Sửa client/schema hoặc dùng adapter v1; không bỏ validation |
| Schema đầu ra không khớp | Client không tìm thấy `status` hoặc kiểu bị đổi | Giữ response v1/adapter; chuyển client sang v2 có kiểm thử |
| Lỗi nghiệp vụ | Đơn không tồn tại, không có quyền xem | Trả lỗi/kết quả nghiệp vụ phù hợp; tuyệt đối không lộ dữ liệu |
| Lỗi transport | HTTP timeout, STDIO process crash | Xem trạng thái kết nối/session; retry theo tính chất tool |
| Tool ghi bị gửi lặp | Client retry sau timeout nhưng request cũ đã chạy | Dùng idempotency key và đối soát trạng thái ở service |

Thêm tên phiên bản vào tool **không thay thế** chính sách idempotency, transaction hay phân quyền. Khi thay tool đọc thành tool ghi, nên tách hợp đồng mới và yêu cầu phê duyệt theo ranh giới nghiệp vụ.

## 10. Quy tắc vận hành và bài tập thực hành

### 10.1. Quy tắc thiết kế hợp đồng bền vững

- Đặt tên tool theo hành động nghiệp vụ rõ ràng; hạn chế đổi tên sau khi đã có client sử dụng.
- Mô tả cụ thể tham số, kết quả và tác dụng phụ; tránh một tool làm quá nhiều việc không liên quan.
- Dùng mã máy ổn định cho logic; đưa văn bản đã dịch vào trường riêng.
- Biểu diễn `required`, trường tùy chọn, nullability và giá trị mặc định đúng thực tế; không chỉ dựa vào annotation.
- Ghi rõ đơn vị, múi giờ, dạng ID, trường hợp không tìm thấy và quy tắc lỗi.
- Với thay đổi breaking, duy trì tool cũ qua adapter trong giai đoạn chuyển đổi có lịch rõ ràng.
- Đo lỗi theo tên tool và phiên bản; tránh ghi dữ liệu hoặc token nhạy cảm vào log.
- Coi mô hình LLM là bên đề xuất tham số; Spring service phải kiểm tra quyền trước khi trả dữ liệu hay thực hiện thao tác.

### 10.2. Bài tập: nâng cấp công cụ mà không phá client cũ

Giả sử `get_order_status` đang chạy trên một Spring AI MCP Server với kết quả v1. Thực hiện:

1. Tạo và ghi lại schema đầu vào/đầu ra mà client cũ đang dùng, cùng một ví dụ `tools/call` thực tế.
2. Thêm `get_order_status_v2` có trường `locale` tùy chọn và kết quả `statusCode`, `statusLabel`, `updatedAt` như ví dụ.
3. Giữ `get_order_status` hoạt động với đúng kết quả cũ; dùng chung `OrderCatalogService`.
4. Đăng ký hai method bằng `MethodToolCallbackProvider` rồi kiểm tra `tools/list`.
5. Thử hai phiên bản với `A123`, sai format, không tồn tại và `locale: "fr"`.
6. Thử trên MCP Client qua STDIO hoặc HTTP; nếu dùng `ChatClient`, cấu hình trợ lý cũ thấy v1 và trợ lý mới thấy v2 khi API phiên bản cho phép lọc tool.
7. Ghi số lời gọi v1/v2, xác nhận cơ chế refresh discovery và phác thảo điều kiện loại bỏ v1.

| Tiêu chí đạt | Bằng chứng |
|---|---|
| V1 không bị phá vỡ | Client v1 gọi cùng tên và nhận đúng trường `status` |
| V2 thực sự có hợp đồng mới | `tools/list` công bố tên và schema phù hợp; `tools/call` trả dữ liệu v2 |
| Trường tùy chọn dùng đúng | Bỏ `locale` vẫn hợp lệ và cho nhãn tiếng Việt |
| Dữ liệu và lỗi không bị biến dạng | Sai tham số bị từ chối; mã trạng thái không bị dịch thành mã khác |
| Nghiệp vụ tập trung | Hai adapter gọi cùng service và cùng chính sách phân quyền |
| Có chiến lược triển khai | Có lịch deprecation, thử với client cũ và quan sát mức dùng v1 |

Trong Spring AI MCP, **tương thích công cụ là cam kết giữa server và mọi client đang tiêu thụ nó**. JSON Schema giúp diễn đạt cấu trúc, nhưng tính tương thích còn phụ thuộc vào tên tool, nội dung kết quả, lỗi, quyền truy cập và cách `ChatClient` chọn công cụ. Duy trì adapter cho hợp đồng cũ, công bố phiên bản mới khi cần và kiểm thử cả hai phía là cách nâng cấp an toàn khi hệ thống AI ngày càng có nhiều người sử dụng.

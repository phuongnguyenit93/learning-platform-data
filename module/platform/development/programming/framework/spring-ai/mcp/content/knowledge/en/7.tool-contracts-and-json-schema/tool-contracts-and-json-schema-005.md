# Kiểm tra đầu vào ở lớp schema và lớp nghiệp vụ

> **Chương:** Thiết kế hợp đồng công cụ và JSON Schema  
> **Module:** SPRING_AI_MCP  
> **Bối cảnh:** Spring AI triển khai Model Context Protocol (MCP) để ứng dụng AI truy cập tools, resources và prompts theo hợp đồng thống nhất. Khi `ChatClient` hoặc MCP Client gọi tool, dữ liệu đầu vào có thể đến từ mô hình AI, người dùng hoặc hệ thống bên ngoài. MCP Server phải kiểm tra cả **cấu trúc dữ liệu** lẫn **quy tắc nghiệp vụ** trước khi thực hiện hành động.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt validation bằng JSON Schema với validation nghiệp vụ, xác thực và phân quyền.
2. Thiết kế `inputSchema` cho một tool MCP có ràng buộc kiểu, trường bắt buộc, giới hạn và định dạng.
3. Hiểu vì sao metadata schema được công bố qua `tools/list` không đồng nghĩa mọi đầu vào đã được kiểm tra ở server.
4. Áp dụng kiểm tra tại ranh giới tool và lớp service trong ứng dụng Spring AI.
5. Phân loại lỗi JSON-RPC, lỗi tham số tool và lỗi nghiệp vụ; trả thông tin đủ dùng mà không lộ dữ liệu nhạy cảm.
6. Kiểm thử các tình huống thiếu/sai tham số, hết tài nguyên, thiếu quyền, xử lý đồng thời và gọi trùng.

## 1. Hai lớp validation giải quyết hai câu hỏi khác nhau

Giả sử một MCP Server quản lý tồn kho có tool `reserve_stock` để giữ số lượng hàng trước khi tạo đơn. Client gửi các tham số:

- `sku`: mã sản phẩm như `SKU-001`.
- `warehouseId`: mã kho như `WH-A1`.
- `quantity`: số lượng cần giữ.
- `requestKey`: khóa chống xử lý trùng một yêu cầu có tác dụng phụ.

Một JSON Schema có thể từ chối `quantity: "4"` vì đây là chuỗi thay vì số nguyên, hoặc từ chối `quantity: -1` vì thấp hơn giới hạn. Nhưng schema không tự biết kho còn bao nhiêu hàng, SKU đó có tồn tại hay không, hoặc người gọi có quyền thao tác ở kho tương ứng không.

| Lớp | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Schema validation** | Đối số có đúng hình dạng và quy tắc tĩnh của hợp đồng không? | `quantity` là integer từ 1 đến 50 |
| **Business validation** | Đối số có hợp lệ đối với dữ liệu và trạng thái nghiệp vụ hiện tại không? | Kho còn đủ hàng để giữ 4 đơn vị |
| **Authentication/authorization** | Ai đang gọi và người đó có được phép làm thao tác không? | Nhân viên thuộc tenant được quản lý kho WH-A1 |
| **Transaction/idempotency** | Thao tác có an toàn khi chạy đồng thời hoặc được gửi lại không? | Hai lần retry không giữ hàng hai lần |

~~~mermaid
flowchart TD
    A["ChatClient / MCP Client"] --> B["MCP Server nhận tools/call"]
    B --> C{"Đầu vào đúng schema?"}
    C -- "Không" --> D["Từ chối: dữ liệu đầu vào sai"]
    C -- "Có" --> E["Lấy danh tính từ nguồn tin cậy"]
    E --> F{"Có quyền thao tác?"}
    F -- "Không" --> G["Từ chối theo chính sách"]
    F -- "Có" --> H{"Quy tắc nghiệp vụ hợp lệ?"}
    H -- "Không" --> I["Trả lỗi nghiệp vụ"]
    H -- "Có" --> J["Thực thi nguyên tử / chống trùng"]
    J --> K["Trả kết quả MCP có cấu trúc"]
~~~

**Điểm cốt lõi:** schema mô tả hợp đồng và có thể hỗ trợ kiểm tra hình dạng dữ liệu; lớp service phải bảo vệ tính đúng đắn của nghiệp vụ và quyền truy cập ở thời điểm thực thi. Không được thay thế một lớp bằng lớp còn lại.

## 2. JSON Schema trong công cụ MCP

MCP Server công bố metadata công cụ qua `tools/list`. Một tool có tên, mô tả và `inputSchema`; client có thể đọc schema để sinh đối số phù hợp.

Ví dụ tool `reserve_stock`:

~~~json
{
  "name": "reserve_stock",
  "description": "Giữ số lượng hàng tại một kho mà người gọi được phép quản lý.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "sku": {
        "type": "string",
        "description": "Mã hàng, ví dụ SKU-001.",
        "minLength": 3,
        "maxLength": 32,
        "pattern": "^[A-Z0-9-]+$"
      },
      "warehouseId": {
        "type": "string",
        "description": "Mã kho, ví dụ WH-A1.",
        "pattern": "^WH-[A-Z0-9]{2,12}$"
      },
      "quantity": {
        "type": "integer",
        "description": "Số lượng cần giữ.",
        "minimum": 1,
        "maximum": 50
      },
      "requestKey": {
        "type": "string",
        "description": "Khóa duy nhất cho yêu cầu nghiệp vụ.",
        "minLength": 8,
        "maxLength": 80
      }
    },
    "required": ["sku", "warehouseId", "quantity", "requestKey"],
    "additionalProperties": false
  }
}
~~~

Đây là **schema chủ đích** để dạy cách thiết kế hợp đồng; nó không phải lời khẳng định rằng Spring AI tự suy ra tất cả `pattern`, `minimum` và `additionalProperties` từ một phương thức Java. Khi dùng schema tự sinh, phải kiểm tra `inputSchema` thực tế mà MCP Server công bố.

### 2.1. Những từ khóa cần biết

| Từ khóa | Chức năng | Ví dụ |
| --- | --- | --- |
| `type` | Kiểu dữ liệu JSON | `object`, `string`, `integer`, `number`, `boolean`, `array` |
| `properties` | Các trường trong object | `sku`, `quantity` |
| `required` | Danh sách tên trường bắt buộc xuất hiện | `["sku", "quantity"]` |
| `additionalProperties` | Kiểm soát trường không khai báo | `false` để từ chối trường lạ |
| `enum` | Tập giá trị được phép | `["NORMAL", "PRIORITY"]` |
| `minimum` / `maximum` | Giới hạn số | 1 đến 50 |
| `minLength` / `maxLength` | Giới hạn độ dài chuỗi | 8 đến 80 |
| `pattern` | Ràng buộc mẫu chuỗi | `^[A-Z0-9-]+$` |
| `items` / `minItems` / `maxItems` | Schema và kích thước của mảng | Danh sách SKU |
| `description` | Giải thích ý nghĩa cho client và mô hình | “Mã kho mà bạn được phép quản lý” |
| `default` | Giá trị mặc định mang tính khai báo | `false` cho cờ tùy chọn |

**`description` không thực thi validation.** `default` cũng không bảo đảm validator hoặc MCP SDK tự điền giá trị bị thiếu. Nếu dùng giá trị mặc định, mã server cần áp dụng nó rõ ràng.

`format` như `date` hoặc `date-time` có thể mô tả định dạng, nhưng việc kiểm tra tự động phụ thuộc dialect, thư viện validator và cấu hình. Khi ngày giờ ảnh hưởng nghiệp vụ, hãy parse và kiểm tra ở server.

### 2.2. Phân biệt thiếu trường, null và sai kiểu

So sánh:

~~~json
{"sku": "SKU-001"}
~~~

~~~json
{"sku": "SKU-001", "quantity": null}
~~~

~~~json
{"sku": "SKU-001", "quantity": "4"}
~~~

~~~json
{"sku": "SKU-001", "quantity": 0}
~~~

Nếu `quantity` nằm trong `required`, object thứ nhất thiếu trường. Object thứ hai có trường nhưng `null` không thuộc kiểu `integer`. Object thứ ba gửi chuỗi. Object thứ tư gửi integer nhưng vi phạm `minimum: 1`. Một validator tuân thủ schema sẽ xem các trường hợp này là không hợp lệ theo ràng buộc tương ứng.

Đừng mặc định mapper Java sẽ từ chối hoặc tự ép kiểu chính xác theo ý bạn. Một số mapper có thể chuyển chuỗi số sang `Integer`; vì thế cần kiểm thử hành vi thực tế trên endpoint MCP và không dựa vào ép kiểu ngầm.

### 2.3. Thêm trường tùy chọn

Nếu `lookup_stock` có thêm `includeReserved`:

~~~json
{
  "type": "object",
  "properties": {
    "sku": { "type": "string", "minLength": 1 },
    "includeReserved": {
      "type": "boolean",
      "description": "Có tính hàng đã giữ hay không.",
      "default": false
    }
  },
  "required": ["sku"]
}
~~~

Client cũ vẫn có thể gửi chỉ `sku`. Server cần gán mặc định `false` trong logic, không giả định schema sẽ tự làm điều đó. Thêm trường mới vào `required` thường phá vỡ các request cũ chưa có trường đó.

## 3. Dữ liệu đi từ `tools/call` đến lớp nghiệp vụ

Một MCP Client có thể gửi:

~~~json
{
  "jsonrpc": "2.0",
  "id": "request-21",
  "method": "tools/call",
  "params": {
    "name": "reserve_stock",
    "arguments": {
      "sku": "SKU-001",
      "warehouseId": "WH-A1",
      "quantity": 4,
      "requestKey": "reserve-2026-001"
    }
  }
}
~~~

Ý nghĩa:

- `method: "tools/call"` thuộc giao thức MCP.
- `params.name` là tên công cụ nghiệp vụ.
- `params.arguments` chứa dữ liệu cần được đối chiếu với `inputSchema`.
- `id` là ID JSON-RPC để ghép request/response, **khác** `requestKey` của thao tác giữ hàng.

**Không dùng JSON-RPC request ID làm khóa chống xử lý trùng.** Client có thể retry với ID mới; ID cũng có phạm vi tương quan giao thức và không mang đủ ngữ nghĩa giao dịch.

### 3.1. Server có bắt buộc tự validate toàn bộ schema không?

MCP yêu cầu công bố hợp đồng phù hợp, nhưng **không được giả định** rằng mọi phiên bản MCP SDK hoặc Spring AI tự động thực thi tất cả từ khóa JSON Schema mà bạn công bố. Trong một số trường hợp framework kiểm tra kiểu/tham số cơ bản; các quy tắc bổ sung cần validator hoặc logic riêng.

| Vị trí | Công dụng | Điểm còn thiếu |
| --- | --- | --- |
| MCP Client/model | Hỗ trợ tạo tham số đúng | Caller khác có thể bỏ qua; mô hình vẫn có thể sai |
| Bộ giải mã JSON-RPC | Kiểm tra cú pháp và dạng bản tin | Không biết trạng thái nghiệp vụ |
| Validator schema tại server | Kiểm tra `arguments` theo schema đã công bố | Không tự kiểm tồn kho hoặc quyền |
| Tool adapter / service | Kiểm tra ranh giới nghiệp vụ | Phải được triển khai thực sự |
| Database/transaction | Bảo vệ dữ liệu khi đồng thời | Không thay thế validation đối số rõ ràng |

Vì server có thể nhận yêu cầu từ client khác hoặc một bản model mới, **kiểm tra phía server là bắt buộc về mặt thiết kế an toàn**, dù client đã đọc `tools/list`.

## 4. Validation nghiệp vụ khác schema ở đâu?

| Quy tắc | Lớp chính | Lý do |
| --- | --- | --- |
| `quantity` là integer | Schema | Quy tắc kiểu tĩnh |
| `quantity` từ 1 đến 50 | Schema + server | Giới hạn tĩnh |
| `sku` đúng mẫu mã | Schema | Cú pháp chuỗi |
| `warehouseId` phải có mặt | Schema | Trường bắt buộc |
| SKU tồn tại trong cơ sở dữ liệu | Nghiệp vụ | Trạng thái động |
| Kho đang bán SKU đó | Nghiệp vụ | Quan hệ giữa thực thể |
| Người gọi có quyền quản lý kho | Phân quyền | Phụ thuộc danh tính |
| Kho còn đủ hàng | Nghiệp vụ/database | Thay đổi theo thời gian |
| Một yêu cầu chưa được thực hiện với khóa cũ | Idempotency | Phụ thuộc lịch sử giao dịch |
| Hai lần giữ hàng đồng thời không vượt tồn kho | Transaction | Cần tính nguyên tử |

Một schema chỉ kiểm tra rằng `warehouseId` trông giống mã kho, không xác định kho thuộc tenant nào. Một `sku` khớp regex vẫn có thể là mã không tồn tại. Và `quantity: 4` đúng schema vẫn không thể thực thi nếu hiện chỉ còn 2 sản phẩm.

## 5. Ví dụ Spring AI: `@Tool` và lớp service

Với dòng Spring AI hỗ trợ `@Tool` và `@ToolParam`, có thể tổ chức tool như sau:

~~~java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class InventoryTools {

    private final InventoryService inventoryService;
    private final CallerContext callerContext;

    public InventoryTools(
            InventoryService inventoryService,
            CallerContext callerContext) {
        this.inventoryService = inventoryService;
        this.callerContext = callerContext;
    }

    @Tool(
        name = "reserve_stock",
        description = "Giữ hàng tại kho được phép quản lý."
    )
    public ReservationOutcome reserveStock(
            @ToolParam(description = "Mã SKU") String sku,
            @ToolParam(description = "Mã kho") String warehouseId,
            @ToolParam(description = "Số lượng") Integer quantity,
            @ToolParam(description = "Khóa chống xử lý trùng") String requestKey) {

        InputChecks.validate(sku, warehouseId, quantity, requestKey);

        // Lấy danh tính đáng tin cậy từ ứng dụng, không từ arguments.
        String tenantId = callerContext.requireTenantId();

        // Service phải kiểm quyền, tồn kho và giao dịch nguyên tử.
        return inventoryService.reserveAtomically(
                tenantId, sku, warehouseId, quantity, requestKey);
    }
}
~~~

`InventoryService`, `CallerContext`, `ReservationOutcome` và `InputChecks` trong ví dụ là **lớp ứng dụng cần tự định nghĩa**, không phải những lớp có sẵn của Spring AI. Tool phải được đăng ký vào MCP Server theo API của starter/bản SDK đang dùng.

Kiểm tra tĩnh ở server có thể viết:

~~~java
final class InputChecks {

    private InputChecks() {}

    static void validate(
            String sku, String warehouseId,
            Integer quantity, String requestKey) {

        if (sku == null || !sku.matches("[A-Z0-9-]{3,32}")) {
            throw new IllegalArgumentException("INVALID_SKU");
        }

        if (warehouseId == null
                || !warehouseId.matches("WH-[A-Z0-9]{2,12}")) {
            throw new IllegalArgumentException("INVALID_WAREHOUSE_ID");
        }

        if (quantity == null || quantity < 1 || quantity > 50) {
            throw new IllegalArgumentException("INVALID_QUANTITY");
        }

        if (requestKey == null || requestKey.length() < 8
                || requestKey.length() > 80) {
            throw new IllegalArgumentException("INVALID_REQUEST_KEY");
        }
    }
}
~~~

Trong production có thể dùng JSON Schema validator hoặc Jakarta Bean Validation. Tuy nhiên, **`@ToolParam` là metadata mô tả tham số**, không thể mặc định nó tự thực thi mọi giới hạn `minimum`, `pattern` hay `additionalProperties`. Tương tự, viết `@Min` hoặc `@NotNull` trên một đối tượng không bảo đảm validation được kích hoạt qua MCP nếu chưa cấu hình và kiểm tra nơi `Validator` thực sự được gọi.

Ví dụ trên minh họa vị trí và ý nghĩa validation; không phải ứng dụng Spring Boot độc lập có thể chạy mà không triển khai những lớp service còn thiếu.

### 5.1. Xác minh schema được công bố

Sau khi đăng ký tool:

1. Gọi `tools/list` từ MCP Client hoặc công cụ chẩn đoán.
2. Lưu `inputSchema` thực tế.
3. So sánh với giới hạn được thiết kế: `required`, `type`, `minimum`, `pattern` và `additionalProperties`.
4. Nếu schema tự sinh thiếu ràng buộc, dùng cơ chế cung cấp schema tùy chỉnh của **phiên bản SDK cụ thể** hoặc mô tả/validation rõ ràng ở phía ứng dụng.
5. Gọi `tools/call` với các tham số cố tình sai; xác minh server từ chối trước khi có tác dụng phụ.

Không tự suy rằng Java nhận `Integer quantity` thì mọi chuỗi `"4"` đều bị từ chối. Có thể cần kiểm tra raw arguments trước ánh xạ hoặc dùng validator được cấu hình đúng.

## 6. Kiểm tra quyền và trạng thái nghiệp vụ

### 6.1. Danh tính phải đến từ nguồn tin cậy

Không cho client tự khai rằng họ thuộc tenant khác:

~~~json
{
  "sku": "SKU-001",
  "warehouseId": "WH-A1",
  "quantity": 4,
  "tenantId": "another-tenant",
  "isAdmin": true
}
~~~

Các trường `tenantId` và `isAdmin` do caller đưa vào không chứng minh người đó có quyền. Với schema kín (`additionalProperties: false`), chúng cũng là thuộc tính không được khai báo.

Lớp nghiệp vụ nên lấy danh tính từ ngữ cảnh xác thực của ứng dụng hoặc security context tin cậy, sau đó kiểm:

~~~text
caller = securityContext.requireAuthenticatedCaller()
requirePermission(caller, "stock:reserve", warehouseId)
product = productRepository.findVisible(caller.tenantId, sku)
warehouse = warehouseRepository.findAccessible(caller, warehouseId)
require(product != null && warehouse != null)
require(product.allowedAt(warehouse))
~~~

Đây là **pseudocode**, không phải API Spring Security. Nếu công bố MCP Server qua HTTP, xác thực và scope phải được kiểm tra theo chính sách. Nếu qua STDIO, cần hiểu ranh giới tin cậy của tiến trình. Dù chọn transport nào, lớp service vẫn phải bảo vệ quyền thao tác.

Đôi khi cần trả lỗi chung cho đối tượng không có quyền, tránh tiết lộ rằng một SKU/kho của tenant khác tồn tại.

### 6.2. Tránh lỗi đồng thời khi kiểm tồn kho

Cách xử lý sau có race condition:

~~~text
available = readStock(sku, warehouseId)  // đọc được 5
if available >= 4:
    writeStock(available - 4)
~~~

Hai request cùng lúc có thể đều đọc 5 và cả hai cho rằng đủ 4 sản phẩm. Để tránh điều này, service phải dùng transaction/cập nhật có điều kiện/khóa phù hợp.

Ví dụ cập nhật nguyên tử:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND warehouse_id = :warehouse_id
  AND available_quantity >= :quantity;
~~~

Sau đó kiểm tra số hàng được cập nhật. Nếu 0, không giả định chắc chắn SKU không tồn tại; có thể hết hàng, không có quyền hoặc không khớp điều kiện khác. Thiết kế phản hồi theo chính sách và dữ liệu được phép nhìn thấy.

SQL trên là **một phần minh họa**, không bao gồm toàn bộ việc ghi reservation, audit hay bảo toàn giao dịch. Hệ thống thật cần transaction phù hợp với database và mô hình tồn kho.

### 6.3. Chống thực thi trùng

`reserve_stock` có tác dụng phụ. Nếu kết nối bị ngắt sau khi server ghi nhận giữ hàng, MCP Client có thể không nhận được kết quả và thử lại.

`requestKey` chỉ có tác dụng khi server bảo đảm:

- Khóa được ràng buộc với danh tính/tenant và loại thao tác.
- Cùng khóa, cùng payload thì trả lại trạng thái hoặc kết quả đã xử lý mà **không ghi lần hai**.
- Cùng khóa nhưng payload khác phải bị từ chối như xung đột.
- Việc kiểm và ghi khóa phải nguyên tử với giao dịch liên quan; không chỉ lưu trong RAM của một instance nếu có nhiều server.
- Ứng dụng quản lý khóa theo cách đáng tin cậy; không trông chờ mô hình AI luôn nhớ và tái sử dụng đúng khóa.

`id` JSON-RPC chỉ ghép request/response. Nó không thay thế `requestKey` ở tầng nghiệp vụ.

## 7. Biểu diễn lỗi input và lỗi nghiệp vụ

Có ba nhóm lỗi cần phân biệt:

| Nhóm lỗi | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Lỗi giao thức | JSON không hợp lệ, method JSON-RPC không tồn tại | Request không được xử lý đúng ở tầng giao thức |
| Lỗi tham số tool | `quantity` sai kiểu, thiếu `sku` | Đầu vào không đáp ứng contract |
| Lỗi nghiệp vụ/quyền | Hết hàng, chưa được phép quản lý kho | Hình dạng đúng nhưng thao tác không hợp lệ |

JSON-RPC có đối tượng `error` ở cấp giao thức, ví dụ:

~~~json
{
  "jsonrpc": "2.0",
  "id": "request-22",
  "error": {
    "code": -32602,
    "message": "Invalid params"
  }
}
~~~

Mã `-32602` là mã chuẩn JSON-RPC cho tham số không hợp lệ. **Không được mặc định** rằng mọi lần tool nhận input sai sẽ luôn trả `-32602`; một số MCP SDK hoặc adapter có thể chuyển lỗi sang kết quả của công cụ.

Nếu công cụ đã được gọi nhưng nghiệp vụ thất bại, MCP có thể biểu diễn lỗi thực thi bằng `CallToolResult` với `isError: true`:

~~~json
{
  "jsonrpc": "2.0",
  "id": "request-23",
  "result": {
    "content": [
      {
        "type": "text",
        "text": "INSUFFICIENT_STOCK: Không đủ hàng để giữ số lượng yêu cầu."
      }
    ],
    "isError": true
  }
}
~~~

Đây là ví dụ **thông điệp trên wire khi adapter tạo kết quả tool lỗi**. Nếu phương thức Java chỉ trả một DTO như `ReservationOutcome` thì SDK có thể chuyển nó thành kết quả tool bình thường; để có `isError: true` cần sử dụng API xử lý kết quả/lỗi của MCP SDK đang dùng. Tương tự, việc ném `IllegalArgumentException` không đảm bảo tự sinh đúng một cấu trúc JSON-RPC cụ thể.

### 7.1. Quy tắc thiết kế phản hồi lỗi

1. Trả mã lỗi rõ ràng, ổn định như `INVALID_QUANTITY`, `INSUFFICIENT_STOCK`, `REQUEST_CONFLICT`.
2. Chỉ hướng người gọi nên **sửa input**, **yêu cầu quyền**, **thử sau** hoặc **truy vấn trạng thái**.
3. Không trả stack trace, SQL, token, giá trị bí mật hoặc nội dung của tenant khác cho mô hình.
4. Không xem timeout là bằng chứng thao tác chưa được thực hiện.
5. Ghi log với tên tool, request ID, thời gian và mã lỗi; ẩn thông tin nhạy cảm trong arguments.
6. Phân biệt lỗi transport, lỗi JSON-RPC và lỗi nghiệp vụ trong metric/test.

Nếu một ứng dụng chủ động trả object `{"accepted":false,"code":"INSUFFICIENT_STOCK"}` trong kết quả tool thành công, client phải hiểu hợp đồng đó. Không suy rằng mọi client sẽ tự xem `accepted: false` là `isError: true`.

## 8. Giữ hợp đồng nhất quán khi nâng cấp

Khi thay đổi schema, cần đánh giá ảnh hưởng tới client cũ.

| Thay đổi | Đánh giá |
| --- | --- |
| Thêm trường tùy chọn có mặc định giữ nguyên hành vi | Thường tương thích |
| Bắt buộc thêm một trường mới | Phá vỡ request cũ |
| Đổi `quantity` từ integer sang string | Phá vỡ kiểu |
| Thu hẹp `maximum` từ 50 xuống 20 | Có thể phá vỡ các lời gọi cũ |
| Thêm `additionalProperties: false` | Có thể phá vỡ caller trước đây gửi trường phụ |
| Đổi ý nghĩa mã trạng thái kết quả | Có thể phá vỡ ngữ nghĩa dù JSON vẫn parse được |
| Đổi quyền truy cập | Cần chuyển đổi theo chính sách, không được bỏ kiểm quyền |
| Đổi transport hoặc capability MCP | Có thể khiến client cũ không kết nối được |

Nếu thay đổi lớn, có thể duy trì tool v1 và công bố `reserve_stock_v2`. Hai phiên bản vẫn dùng service nghiệp vụ có kiểm tra quyền/transaction đúng. Việc cần kiểm thử là **request cũ vẫn làm điều đã cam kết**, không chỉ việc JSON cũ còn parse được.

Spring AI BOM quản lý phiên bản module thư viện; nó không đảm bảo inputSchema và validation nghiệp vụ của các tool không đổi. Khi nâng cấp, phải đọc lại `tools/list` và thử `tools/call` trên MCP Client/Server phiên bản thật.

## 9. Kiểm thử validation theo từng lớp

Một bộ ca kiểm thử nên bao gồm:

| Ca | Input hoặc điều kiện | Kỳ vọng |
| --- | --- | --- |
| S1 | Thiếu `sku` | Từ chối input, không gọi nghiệp vụ ghi |
| S2 | `quantity: "4"` | Từ chối sai kiểu theo schema |
| S3 | `quantity: null` | Từ chối nếu hợp đồng đòi integer |
| S4 | `quantity: 0` | Từ chối dưới minimum |
| S5 | `quantity: 51` | Từ chối trên maximum |
| S6 | `sku: "sku 001"` | Từ chối sai pattern |
| S7 | Có `isAdmin` không khai báo | Từ chối nếu áp dụng `additionalProperties: false` |
| S8 | `requestKey` quá ngắn | Từ chối sai độ dài |
| B1 | Input đúng schema, SKU không tồn tại | Lỗi nghiệp vụ, không ghi giữ hàng |
| B2 | Input đúng schema, người gọi không có quyền | Từ chối theo chính sách |
| B3 | Input đúng schema, số lượng vượt tồn kho | `INSUFFICIENT_STOCK`, không ghi |
| B4 | Hai lời gọi cùng giữ vượt lượng còn | Không tạo tồn kho âm |
| B5 | Retry cùng khóa/cùng payload | Không thực thi trùng |
| B6 | Cùng khóa nhưng khác payload | Lỗi `REQUEST_CONFLICT` |
| B7 | Timeout sau khi ghi thành công | Truy vấn trạng thái/retry an toàn |
| B8 | Client cũ không gửi tham số tùy chọn mới | Vẫn có hành vi mặc định tương thích |

### 9.1. Kiểm thử JSON Schema độc lập

Lấy `inputSchema` thực tế từ `tools/list`, dùng validator thích hợp cho hai đối tượng:

~~~json
{"sku":"SKU-001","warehouseId":"WH-A1","quantity":4,"requestKey":"reserve-2026-001"}
~~~

~~~json
{"sku":"SKU-001","warehouseId":"WH-A1","quantity":"4","requestKey":"reserve-2026-001"}
~~~

Theo schema ví dụ, object đầu hợp lệ còn object sau sai kiểu. Nếu validator ở client nhận biết đúng mà server vẫn chấp nhận bản sai, cần kiểm tra mapper/validator ở ranh giới server.

### 9.2. Kiểm thử bằng MCP Client thật

1. Kết nối và gọi `initialize`, đối chiếu phiên bản MCP và capability.
2. Gọi `tools/list`, lấy `inputSchema` được công bố.
3. Gọi `tools/call` với dữ liệu đúng, xác nhận kết quả.
4. Gọi các trường hợp S1–S8, ghi nhận hình dạng lỗi thực tế theo SDK.
5. Gọi các trường hợp B1–B8, kiểm chứng database và quyền chứ không chỉ so sánh text.
6. Kiểm tra hai request đồng thời và timeout/retry với tool có tác dụng phụ.
7. Thử từ `ChatClient` với một số câu hỏi tự nhiên, quan sát tool được chọn và arguments do mô hình sinh.

Kiểm thử `ChatClient` có thể biến thiên theo model. Bộ kiểm thử contract bằng JSON-RPC trực tiếp phải giữ vai trò căn cứ chính xác cho schema validation.

### 9.3. Đối chiếu quy tắc công bố với thực thi

| Field | Schema công bố | Service cần kiểm tra |
| --- | --- | --- |
| `sku` | String, pattern, độ dài 3–32 | Đúng format, tồn tại, thuộc tenant |
| `warehouseId` | String theo pattern kho | Kho tồn tại và người gọi có quyền |
| `quantity` | Integer 1–50 | Còn đủ hàng, cập nhật nguyên tử |
| `requestKey` | String dài 8–80 | Khóa duy nhất phù hợp ngữ cảnh và payload |

Cả hai cột cần có kiểm thử. Đừng để schema tuyên bố một giới hạn trong khi service âm thầm áp dụng một quy tắc tĩnh khác mà client không thể biết.

## 10. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “LLM đã đọc schema nên không cần kiểm tra” | Đối số sai vẫn lọt server | Validation phía server |
| Chỉ viết `description` hoặc `@ToolParam` | Ràng buộc có thể chỉ là metadata | Kiểm tra schema công bố và enforcement |
| Tin `tenantId`/`isAdmin` từ arguments | Vượt quyền | Lấy danh tính từ ngữ cảnh xác thực |
| Kiểm tồn kho rồi cập nhật tách rời | Race condition | Transaction hoặc cập nhật nguyên tử |
| Retry theo JSON-RPC `id` | Có thể giữ hàng lần hai | Idempotency ở tầng nghiệp vụ |
| Trả exception stack trace cho model | Lộ cấu trúc hệ thống | Trả lỗi ổn định, log chi tiết có che dữ liệu |
| Đồng nhất lỗi nghiệp vụ với `-32602` | Client xử lý sai | Tách lớp lỗi và kiểm thử |
| Thay required/schema mà không thử client cũ | Phá vỡ tương thích | Regression test trên request thực |
| Không kiểm tra unknown fields | Có thể bỏ sót tham số không mong muốn | Whitelist/validator phía server |

## 11. Bài thực hành

Bạn xây dựng một **Spring AI MCP Server** công bố tool `reserve_stock` và một ứng dụng **MCP Client + `ChatClient`** gọi tool để hỗ trợ nhân viên bán hàng.

**Yêu cầu:** tool nhận `sku`, `warehouseId`, `quantity` và `requestKey`. Schema từ chối kiểu sai, thiếu trường, mã không đúng mẫu, số lượng ngoài 1–50 và trường lạ. Service chỉ cho phép kho thuộc quyền người gọi, SKU tồn tại, tồn kho đủ và thao tác nguyên tử. Retry cùng yêu cầu không ghi lần hai. Lỗi trả về rõ ràng, không lộ bí mật.

**Các bước thực hiện:**

1. Thiết kế `inputSchema` và một bộ request đúng/sai.
2. Đăng ký tool với Spring AI MCP Server đúng phiên bản SDK.
3. Gọi `tools/list` và đối chiếu schema trả về với thiết kế; cấu hình bổ sung nếu bộ sinh schema chưa công bố đầy đủ.
4. Thực thi validation tĩnh tại server; thêm service kiểm quyền, quan hệ SKU–kho và tồn kho.
5. Kiểm tra thao tác ghi nguyên tử và ràng buộc `requestKey` theo tenant/payload.
6. Chạy ca S1–S8, B1–B8, đặc biệt thử hai lời gọi song song và retry sau timeout.
7. Gọi qua `ChatClient` và quan sát arguments mô hình sinh ra; xử lý lỗi đúng ở phía client.
8. Ghi log chẩn đoán đã che dữ liệu nhạy cảm. Nếu dùng STDIO, giữ log trên stderr để không làm bẩn stdout.

**Tiêu chí hoàn thành:** `tools/list` có schema đúng; đầu vào sai không được thực thi; lớp service giữ được các bất biến khi có đồng thời và retry; người gọi trái quyền bị từ chối; MCP Client nhận thông tin lỗi có thể xử lý.

## 12. Tự kiểm tra

**1. `quantity: 4` hợp lệ theo schema, vì sao tool vẫn có thể từ chối?**  
Vì có thể không đủ tồn kho, kho không thuộc quyền, SKU không được bán tại kho đó hoặc request đã được xử lý. Đây là nghiệp vụ và phân quyền.

**2. `required` chứa `quantity` thì `quantity: null` đã hợp lệ chưa?**  
Chưa. Trường đã xuất hiện nhưng giá trị null không đáp ứng `type: "integer"`.

**3. `@ToolParam` có bảo đảm mọi quy tắc JSON Schema được thực thi?**  
Không. Cần xác minh schema mà server công bố và chạy validator ở server/service theo phiên bản SDK thực tế.

**4. Hết hàng có bắt buộc trả `-32602 Invalid params`?**  
Không. Input có thể đúng nhưng nghiệp vụ thất bại; adapter có thể biểu diễn bằng kết quả tool `isError: true` hoặc một hợp đồng lỗi nghiệp vụ nhất quán.

**5. Hai request đồng thời cùng đọc tồn kho còn 5 và đều giữ 4, cần sửa lớp nào?**  
Lớp service/database phải bảo đảm cập nhật nguyên tử hoặc transaction phù hợp.

**6. `id` JSON-RPC có thể dùng như idempotency key mặc định?**  
Không. `id` chỉ tương quan response; chống trùng cần khóa nghiệp vụ duy trì qua retry và ràng buộc danh tính/payload.

**7. Có thể tin `tenantId` hoặc `isAdmin` được gửi trong `arguments`?**  
Không. Quyền phải dựa trên ngữ cảnh xác thực tin cậy, không dựa vào dữ liệu do mô hình/client tự khai.

## Ghi nhớ

Trong Spring AI MCP, `inputSchema` mô tả **dữ liệu mà tool chấp nhận** để client và mô hình sinh đối số phù hợp. MCP Server phải thực thi validation ở ranh giới đầu vào, còn lớp nghiệp vụ tiếp tục kiểm tra **quyền, dữ liệu hiện tại, tính nguyên tử và chống xử lý trùng**. Kiểm tra schema được `tools/list` công bố, phân loại lỗi giao thức với lỗi công cụ và thử cả input sai lẫn tác vụ chạy đồng thời. Một tool đáng tin cậy vẫn bảo vệ dữ liệu ngay cả khi mô hình hoặc MCP Client gửi tham số không như mong đợi.

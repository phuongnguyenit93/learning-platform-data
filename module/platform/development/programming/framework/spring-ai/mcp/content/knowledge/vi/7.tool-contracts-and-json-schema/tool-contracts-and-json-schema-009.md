# Thiết kế giới hạn kích thước, phân trang và định dạng lỗi nghiệp vụ

Một MCP Server có thể công bố công cụ tra cứu đơn hàng, tìm kiếm khách hàng hoặc tạo phiếu hỗ trợ; Spring AI `ChatClient` có thể đưa các công cụ đó vào quá trình trả lời của mô hình. Tuy nhiên, nếu `list_orders` trả về hàng nghìn bản ghi, hoặc một đầu vào chứa chuỗi dài bất thường, ứng dụng có thể tốn nhiều bộ nhớ, làm đầy ngữ cảnh mô hình, chậm phản hồi, hoặc vô tình tiết lộ dữ liệu. Khi tool lỗi, câu trả lời “Tool failed” cũng không đủ cho Client quyết định sửa dữ liệu, thử lại hay chuyển cho nhân viên hỗ trợ.

Bài học thuộc chương **Thiết kế hợp đồng công cụ và JSON Schema** trong module **SPRING_AI_MCP**. Trọng tâm là thiết kế ba phần của một hợp đồng MCP tool có thể vận hành được: **giới hạn kích thước**, **phân trang**, và **định dạng lỗi nghiệp vụ nhất quán**. Ta sẽ xây dựng hợp đồng cho công cụ `list_orders`, minh họa cách kiểm soát ở MCP Server, cách Spring AI/MCP Java SDK tiêu thụ kết quả và cách kiểm thử đường thành công lẫn lỗi qua STDIO hoặc HTTP.

Các con số trong bài như 50 bản ghi/trang, 16 KiB đầu ra hay thời hạn cursor 15 phút là **giá trị mẫu do ứng dụng chọn**. Chúng **không phải** giới hạn mặc định được MCP, Spring AI hay MCP Java SDK áp đặt.

## 1. Đầu ra mong đợi của bài học

Sau bài học, bạn có thể:

1. Viết `inputSchema` cho một tool với ràng buộc kiểu dữ liệu, độ dài chuỗi, giá trị enum, số lượng tối đa và trường bắt buộc.
2. Phân biệt **giới hạn schema**, **giới hạn xử lý trong Server**, **giới hạn byte qua transport**, và **ngân sách token/ngữ cảnh mô hình**.
3. Thiết kế phân trang có `nextCursor` và thứ tự ổn định, không để Client vượt quyền tenant hay lặp/trôi dữ liệu một cách khó kiểm soát.
4. Công bố kết quả nghiệp vụ gọn, nhất quán; có cách xử lý khi một trang vượt ngưỡng dung lượng.
5. Phân biệt **JSON-RPC error**, **tool result với `isError: true`**, **trạng thái nghiệp vụ bình thường**, và **lỗi transport**.
6. Kiểm tra những trường hợp biên: `pageSize=0`, `pageSize=51`, cursor sai/chết hạn, dữ liệu chứa Unicode, backend timeout, response quá lớn và retry công cụ ghi.
7. Đánh giá khả năng tương thích giữa Client, Server, Spring AI Starter, MCP Java SDK và phiên bản giao thức đang sử dụng.

Ví dụ xuyên suốt là công cụ tra cứu đơn hàng thuộc hệ thống giả lập có hai tenant `alpha` và `beta`. Người dùng chỉ được xem đơn của tenant đã xác thực; Client không được tự khai báo tenant trong arguments để vượt kiểm tra quyền.

## 2. Nơi đặt giới hạn: nhiều tầng cùng tham gia

```mermaid
flowchart LR
    U["Người dùng"] --> H["Spring AI ChatClient<br/>giới hạn tool và ngữ cảnh"]
    H --> C["MCP Client<br/>deadline, quản lý response"]
    C <-->|"STDIO hoặc HTTP"| T["Transport<br/>kích thước, kết nối"]
    T --> S["MCP Server<br/>schema + validation + quota"]
    S --> D["OrderService<br/>tenant + truy vấn có limit"]
    D --> DB[("Kho dữ liệu")]
    S --> O["Serialize kết quả<br/>giới hạn byte"]
    O --> T
```

Một giải pháp đầy đủ cần ít nhất bốn lớp kiểm soát:

| Lớp | Ràng buộc nên đặt | Tác dụng |
| --- | --- | --- |
| **JSON Schema đầu vào** | `type`, `required`, `minLength`, `maxLength`, `minimum`, `maximum`, `enum`, `additionalProperties` | Diễn đạt hợp đồng để Client/model biết cách gọi |
| **MCP Server và nghiệp vụ** | Kiểm tra lại tham số, quyền tenant, số lượng bản ghi, deadline, quota, số byte đầu ra | Thực thi giới hạn thật, kể cả với Client gửi tay |
| **Transport** | Giới hạn request/response HTTP khi áp dụng, timeout, kết nối, stream, bộ đệm | Chống quá tải và lỗi chuyển thông điệp |
| **Ứng dụng AI/ChatClient** | Chỉ công bố tool cần thiết, lựa chọn số trang được đọc, giới hạn nội dung đưa vào LLM | Tránh tiêu thụ token quá mức, thao tác lặp và trả lời lan man |

**Không xem JSON Schema là tường lửa.** Schema là mô tả và căn cứ validation; mô hình có thể tạo arguments sai, Client ngoài hệ sinh thái Spring AI có thể cố tình bỏ qua mô tả, còn SDK có thể kiểm tra mức độ khác nhau theo version. Server phải **tự cưỡng chế giới hạn và quyền**.

Trong HTTP, reverse proxy có thể trả `413 Payload Too Large` trước khi JSON-RPC request tới Server. Trong STDIO không có HTTP status tương đương: ứng dụng và parser/transport phải tự phòng ngừa thông điệp quá lớn, tránh dồn dữ liệu không giới hạn vào bộ nhớ.

## 3. Hợp đồng nghiệp vụ cho công cụ phân trang

Ta định nghĩa hai tool:

| Tool | Nhiệm vụ | Input chính | Output chính |
| --- | --- | --- | --- |
| `list_orders` | Tìm các đơn hàng thuộc tenant hiện tại, trả một trang tóm tắt | `status`, `pageSize`, `cursor` | `items`, `nextCursor`, `hasMore` |
| `get_order_detail` | Lấy chi tiết **một** đơn theo mã và quyền được cấp | `orderId` | Đơn hàng hoặc trạng thái không tìm thấy |

Không dùng `list_orders` để trả toàn bộ dữ liệu đơn hàng hoặc nội dung tài liệu dài. Khi cần chi tiết, Client gọi `get_order_detail` cho đúng mã đã chọn. Đây là kiểu thiết kế **liệt kê tóm tắt rồi truy xuất chi tiết**, tiết kiệm dữ liệu trả qua MCP và token đưa cho mô hình.

Quy ước lab:

- `pageSize` mặc định **20**, cho phép từ **1 đến 50**; nếu vượt giới hạn thì **từ chối** bằng lỗi có cấu trúc, không tự âm thầm tăng/giảm.
- `status` là bộ lọc tùy chọn với các giá trị `PROCESSING`, `IN_TRANSIT`, `DELIVERED`, `DELAYED`.
- `cursor` là chuỗi opaque, có giới hạn độ dài **512 ký tự**.
- Tên và trường tóm tắt được cố định: `orderId`, `status`, `updatedAt`, `estimatedDeliveryAt`.
- Sắp xếp mặc định cố định: `updatedAt DESC, orderId DESC`. `orderId` là khóa phá hòa để thứ tự duy nhất.
- Một JSON result nghiệp vụ đã serialize không được vượt **16 KiB** trong ví dụ lab.
- Cùng một cursor chỉ dùng trong phạm vi tenant, filter và thứ tự đã thiết lập.

Không cho LLM truyền `tenantId` vào tool và tự quyết định phạm vi truy vấn; Server lấy tenant từ principal đã được xác thực. Nếu triển khai resource hoặc prompt có nội dung riêng theo tenant, cũng cần kiểm tra quyền khi đọc `resources/read` hoặc lấy `prompts/get`.

## 4. Mô tả input bằng JSON Schema

Dưới đây là mô tả một MCP tool trong kết quả `tools/list`. Bản minh họa dùng những keyword JSON Schema phổ biến:

```json
{
  "name": "list_orders",
  "description": "Liệt kê một trang đơn hàng được phép xem, không trả toàn bộ dữ liệu",
  "inputSchema": {
    "type": "object",
    "properties": {
      "status": {
        "type": "string",
        "enum": [
          "PROCESSING",
          "IN_TRANSIT",
          "DELIVERED",
          "DELAYED"
        ],
        "description": "Lọc theo một trạng thái; bỏ qua để xem tất cả"
      },
      "pageSize": {
        "type": "integer",
        "minimum": 1,
        "maximum": 50,
        "default": 20,
        "description": "Số bản ghi tối đa mỗi trang"
      },
      "cursor": {
        "type": "string",
        "minLength": 1,
        "maxLength": 512,
        "description": "Cursor opaque nhận từ trang trước; bỏ qua ở trang đầu"
      }
    },
    "additionalProperties": false
  }
}
```

Những điểm cần đọc chính xác:

- `type: object` đặt rõ rằng arguments là object; `additionalProperties: false` ngăn các trường ngoài hợp đồng như `tenantId` hoặc `admin`.
- `pageSize.minimum` và `pageSize.maximum` biểu đạt khoảng hợp lệ; `default` chủ yếu có ý nghĩa mô tả trong JSON Schema. **Ứng dụng vẫn phải tự áp dụng 20 khi trường vắng mặt**, không giả định mọi validator/SDK tự điền giá trị default.
- `cursor.maxLength` giới hạn độ dài chuỗi theo định nghĩa của JSON Schema; cần thêm giới hạn **byte** sau UTF-8 và kích thước request tổng khi có yêu cầu bảo vệ bộ nhớ.
- `status.enum` là danh sách giá trị được hỗ trợ. Khi mở rộng enum, phải xét hành vi của Client cũ và các câu hỏi mà mô hình có thể đưa ra.
- Không khai báo `required`, nghĩa là cả ba trường là tùy chọn. Nếu dùng `"required": []` thì ý nghĩa trong ví dụ này cũng là không có trường bắt buộc; nên giữ cách mô tả đơn giản và nhất quán.

### Schema không nên mập mờ

Ví dụ không nên dùng:

```json
{
  "type": "object",
  "properties": {
    "limit": {"type": "number"},
    "sort": {"type": "string"},
    "query": {"type": "string"}
  }
}
```

Vì sao?

- `number` cho phép số thập phân, không phù hợp với số lượng bản ghi khi kỳ vọng số nguyên.
- Không có `maximum` cho `limit`, Client có thể yêu cầu hàng triệu bản ghi.
- `sort` tự do có thể dẫn đến thứ tự không ổn định, câu truy vấn tốn kém hoặc lỗi injection nếu nối thẳng vào SQL.
- `query` không có giới hạn chiều dài hoặc chính sách tìm kiếm rõ ràng.

Nếu nghiệp vụ cần `query`, hãy đặt `minLength`/`maxLength`, validation và quota; chuẩn hóa Unicode theo chính sách đã chọn, kiểm tra từ khóa nhạy cảm và sử dụng truy vấn tham số hóa. **Không nối chuỗi input trực tiếp thành SQL**.

## 5. Thực thi giới hạn ở Server, không chỉ trên schema

Một MCP Server có thể dùng Spring AI `@Tool` và `ToolCallbackProvider` để công bố công cụ, hoặc đăng ký MCP Java SDK handler trực tiếp. Cách công bố không thay thế việc validate trong service.

Ví dụ Java minh họa validation tầng ứng dụng, tách khỏi API transport:

```java
import java.util.Set;

public final class OrderQueryPolicy {
    public static final int DEFAULT_PAGE_SIZE = 20;
    public static final int MAX_PAGE_SIZE = 50;
    public static final int MAX_CURSOR_CHARS = 512;

    private static final Set<String> ALLOWED_STATUS = Set.of(
            "PROCESSING", "IN_TRANSIT", "DELIVERED", "DELAYED");

    public static int requirePageSize(Integer requested) {
        int size = requested == null ? DEFAULT_PAGE_SIZE : requested;
        if (size < 1 || size > MAX_PAGE_SIZE) {
            throw new DomainValidationException(
                    "INVALID_PAGE_SIZE", "pageSize phải từ 1 đến 50");
        }
        return size;
    }

    public static String requireStatus(String status) {
        if (status != null && !ALLOWED_STATUS.contains(status)) {
            throw new DomainValidationException(
                    "INVALID_STATUS", "Trạng thái lọc không hợp lệ");
        }
        return status;
    }

    public static String requireCursor(String cursor) {
        if (cursor != null &&
                (cursor.isEmpty() || cursor.length() > MAX_CURSOR_CHARS)) {
            throw new DomainValidationException(
                    "INVALID_CURSOR", "Cursor không hợp lệ");
        }
        return cursor;
    }
}
```

`DomainValidationException` là **kiểu do ứng dụng tự định nghĩa**; đoạn code minh họa logic policy, chưa phải một chương trình Java hoàn chỉnh. Trong ứng dụng thực, kiểm tra Unicode, byte length và giải mã cursor cần được tách thành các bước rõ ràng.

Trong Java, `String.length()` đếm **UTF-16 code units**, trong khi JSON Schema `maxLength` được hiểu theo **Unicode code points**. Đối với dữ liệu chứa emoji hoặc ký tự ngoài BMP, hai phép đo có thể khác nhau. Để đối chiếu giới hạn kiểu schema tại Server, dùng ví dụ:

```java
int codePoints = cursor.codePointCount(0, cursor.length());
if (codePoints > 512) {
    throw new DomainValidationException(
            "INVALID_CURSOR", "Cursor vượt giới hạn ký tự");
}
```

Nếu giới hạn byte của protocol/message cũng quan trọng, đo riêng theo **UTF-8**:

```java
import java.nio.charset.StandardCharsets;

int bytes = serializedJson.getBytes(StandardCharsets.UTF_8).length;
if (bytes > 16 * 1024) {
    throw new DomainValidationException(
            "OUTPUT_TOO_LARGE", "Kết quả vượt ngân sách dung lượng");
}
```

`serializedJson` là **chuỗi JSON đã serialize** (biến giả định trong ví dụ); không thể dùng độ dài của object Java hoặc số ký tự của dữ liệu trước serialize để thay thế số byte thực trên wire.

### Các loại giới hạn thường bị nhầm

| Giới hạn | Đơn vị | Nơi kiểm tra | Ví dụ |
| --- | --- | --- | --- |
| Số bản ghi/trang | Số nguyên | Trước truy vấn và tại data access | `pageSize <= 50` |
| Độ dài tên/chuỗi | Unicode code points hoặc quy tắc nghiệp vụ định nghĩa | JSON Schema + Server | `cursor.maxLength=512` |
| Số byte request | Bytes sau encode | Proxy/transport/parser/Server | Bỏ request quá ngưỡng cấu hình |
| Số byte response | Bytes sau serialize | Server và transport | Tối đa 16 KiB cho result lab |
| Số token LLM | Token theo tokenizer của model | Ứng dụng AI | Không đưa mọi trang vào context |
| Thời hạn thực thi | Milliseconds/seconds | Client, Server, backend | Deadline cho mỗi `tools/call` |
| Tổng lần phân trang | Số request hoặc ngân sách người dùng | Host/ChatClient | Chỉ đọc thêm khi thực sự cần |

**Không có phép đổi chung cố định từ bytes sang tokens.** Dữ liệu tiếng Việt, JSON escape, khóa dài và tên trường lặp ảnh hưởng số token theo mô hình. Hãy đo token thực tế tại lớp model khi có API phù hợp và luôn để dự phòng cho prompt hệ thống, lịch sử hội thoại và câu trả lời.

## 6. Thiết kế phân trang: offset hay cursor?

Khi danh sách có thể thay đổi theo thời gian, lựa chọn phân trang ảnh hưởng tính nhất quán và hiệu năng.

| Tiêu chí | Offset / limit | Cursor / keyset |
| --- | --- | --- |
| Request | `offset=100, limit=20` | `cursor=...` và `pageSize=20` |
| Thứ tự truy vấn | Cần `ORDER BY` cố định | Cần thứ tự duy nhất và vị trí tiếp theo |
| Trang sâu | Offset lớn có thể tốn kém | Có thể hiệu quả hơn với chỉ mục phù hợp |
| Dữ liệu thêm/xóa giữa hai lần gọi | Có thể bị lặp hoặc bỏ sót do dịch vị trí | Ít bị ảnh hưởng bởi dịch vị trí; vẫn có giới hạn khi dữ liệu thay đổi |
| Nhảy ngay tới trang số 50 | Thuận tiện hơn | Không phải mục tiêu mặc định |
| Bảo vệ scope/filters | Mỗi request phải kiểm lại | Cursor phải gắn với tenant/filter và kiểm lại quyền |
| Phù hợp MCP tool gọi qua LLM | Dễ hiểu nhưng dễ yêu cầu offset rất lớn | Thích hợp truy xuất từng trang có kiểm soát |

Đối với `list_orders`, bài thực hành chọn **cursor dựa trên keyset**, không dùng số trang không giới hạn. Client có thể đọc tuần tự mà không cần tính lại offset. Tuy nhiên, cursor **không tự tạo snapshot nhất quán**: nếu bản ghi được sửa `updatedAt` giữa các lần gọi, vị trí trong thứ tự có thể thay đổi. Khi yêu cầu tuyệt đối không trùng hoặc mất dữ liệu, cần dùng snapshot/as-of hoặc chiến lược lưu phiên truy vấn phù hợp.

### Truy vấn keyset có thứ tự duy nhất

Dữ liệu đơn hàng được sắp xếp theo hai khóa:

```sql
SELECT order_id, status, updated_at, estimated_delivery_at
FROM orders
WHERE tenant_id = :tenantId
  AND (:status IS NULL OR status = :status)
  AND (
        :cursorUpdatedAt IS NULL
        OR updated_at < :cursorUpdatedAt
        OR (updated_at = :cursorUpdatedAt AND order_id < :cursorOrderId)
      )
ORDER BY updated_at DESC, order_id DESC
LIMIT :limitPlusOne;
```

SQL trên là **mô hình minh họa**; cách dùng parameter, so sánh timestamp, chỉ mục và cú pháp giới hạn bản ghi phụ thuộc database/dialect. `tenantId` được lấy từ security context phía Server. `limitPlusOne = pageSize + 1` cho phép phát hiện còn bản ghi kế tiếp mà không cần một truy vấn COUNT riêng.

Để không tạo cursor sai:

1. Lấy tối đa `pageSize + 1` bản ghi theo thứ tự **duy nhất và ổn định**.
2. Trả tối đa `pageSize` bản ghi trong `items`.
3. Nếu có bản ghi thứ `pageSize + 1`, đánh dấu `hasMore=true` và tạo `nextCursor` từ **bản ghi cuối thực sự trả về**, không phải từ bản ghi đọc dư.
4. Nếu không còn bản ghi, trả `hasMore=false` và `nextCursor=null`.
5. Với dataset lớn hay cập nhật liên tục, cân nhắc snapshot/as-of và chính sách TTL để tránh mất/lặp ngoài mong muốn.

Không dùng sự có mặt của record thứ `pageSize+1` để lộ tổng số bản ghi tenant khác; truy vấn phải được lọc quyền ngay từ đầu.

## 7. Hợp đồng một trang kết quả

Yêu cầu đầu tiên có thể dùng:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "method": "tools/call",
  "params": {
    "name": "list_orders",
    "arguments": {
      "status": "IN_TRANSIT",
      "pageSize": 2
    }
  }
}
```

Ví dụ **nội dung nghiệp vụ** trả từ Server:

```json
{
  "items": [
    {
      "orderId": "A-1008",
      "status": "IN_TRANSIT",
      "updatedAt": "2026-02-03T09:00:00Z",
      "estimatedDeliveryAt": "2026-02-05T17:00:00Z"
    },
    {
      "orderId": "A-1001",
      "status": "IN_TRANSIT",
      "updatedAt": "2026-02-03T08:30:00Z",
      "estimatedDeliveryAt": "2026-02-05T10:00:00Z"
    }
  ],
  "pageSize": 2,
  "hasMore": true,
  "nextCursor": "<opaque-cursor-issued-by-server>"
}
```

Giá trị `<opaque-cursor-issued-by-server>` đại diện cho token thật do Server phát hành, không phải chuỗi có thể gửi lại trong môi trường thực tế. Ví dụ giả định vẫn có nhiều bản ghi `IN_TRANSIT` thuộc `alpha` đứng sau `A-1001`.

Client muốn đọc tiếp sẽ truyền lại cursor, **không tự ghép timestamp vào chuỗi**:

```json
{
  "status": "IN_TRANSIT",
  "pageSize": 2,
  "cursor": "<opaque-cursor-issued-by-server>"
}
```

Kết quả trang cuối:

```json
{
  "items": [
    {
      "orderId": "A-1000",
      "status": "IN_TRANSIT",
      "updatedAt": "2026-02-02T15:00:00Z",
      "estimatedDeliveryAt": "2026-02-06T09:00:00Z"
    }
  ],
  "pageSize": 2,
  "hasMore": false,
  "nextCursor": null
}
```

Đây là **cấu trúc nội dung nghiệp vụ do ứng dụng chọn**. Một MCP `tools/call` theo version/SDK cụ thể có thể biểu diễn kết quả trong `content` (ví dụ text chứa JSON) hoặc trong `structuredContent` nếu giao thức/implementation hỗ trợ. Không coi các field `items` và `nextCursor` là trường bắt buộc ở mức JSON-RPC root.

### Ý nghĩa từng trường

- `items` luôn là mảng, có thể rỗng.
- `pageSize` là số lượng tối đa đã áp dụng; không phải tổng số item thực sự trả về.
- `hasMore` cho biết Server còn dữ liệu theo snapshot/điều kiện hiện tại.
- `nextCursor` có giá trị khi `hasMore=true`; **null khi hết trang**. Nên bảo đảm hai field thống nhất với nhau.
- `totalCount` là trường tùy chọn và có thể đắt tiền, thậm chí gây rò rỉ thông tin; không thêm nếu không có nhu cầu và chính sách quyền rõ ràng.

Tránh API trả `nextCursor` nhưng bỏ `hasMore` rồi yêu cầu LLM tự suy đoán. Một hợp đồng rõ ràng giúp Host quyết định liệu có cần gọi trang kế tiếp hay dừng.

## 8. Bảo vệ cursor: opaque, gắn quyền, có hạn dùng

Một cursor có thể chứa (hoặc tham chiếu) trạng thái phân trang: `lastUpdatedAt`, `lastOrderId`, bộ lọc, phiên bản schema và thời gian hết hạn. Nhưng Client phải xem nó như **opaque token**: lưu và gửi lại nguyên vẹn; không được sửa.

Một cách biểu diễn nội bộ trước khi ký:

```json
{
  "v": 1,
  "tenant": "alpha",
  "filterHash": "sha256-of-normalized-filter",
  "lastUpdatedAt": "2026-02-03T08:30:00Z",
  "lastOrderId": "A-1001",
  "issuedAt": "2026-02-03T10:00:00Z",
  "expiresAt": "2026-02-03T10:15:00Z"
}
```

**Không gửi object trên nguyên dạng cho Client như token tin cậy.** Nếu triển khai cursor dạng self-contained, Server cần encode và bảo vệ tính toàn vẹn bằng chữ ký/MAC phù hợp, quản lý khóa bí mật và giới hạn kích thước. Nếu chứa thông tin nhạy cảm, dùng mã hóa hoặc lưu trạng thái phía Server rồi chỉ phát token ngẫu nhiên. Base64URL **không phải mã hóa bảo mật**.

Khi nhận cursor, Server phải:

1. Kiểm tra độ dài/định dạng và chữ ký hoặc tra cứu token ở kho lưu trạng thái.
2. Kiểm tra phiên bản cursor và thời hạn.
3. Lấy principal hiện tại từ xác thực; so khớp tenant/scope, **không dùng tenant trong cursor để tự cấp quyền**.
4. So khớp hash của bộ lọc đã chuẩn hóa, thứ tự sắp xếp và các tham số ràng buộc.
5. Kiểm tra snapshot/as-of nếu hợp đồng sử dụng; tránh token đời cũ bị dùng với dữ liệu/ordering mới.
6. Nếu sai hoặc hết hạn, trả lỗi nghiệp vụ có mã ổn định, yêu cầu Client bắt đầu lại trang đầu nếu phù hợp.

Một cursor `alpha` được dùng dưới principal `bob` thuộc `beta` phải bị từ chối **trước khi truy vấn dữ liệu**. Ngay cả khi chữ ký hợp lệ, token không phải quyền truy cập thay thế cho authorization.

### Các lựa chọn về nhất quán

| Chiến lược | Cam kết có thể đưa ra | Đánh đổi |
| --- | --- | --- |
| Keyset trên dữ liệu hiện tại | Thứ tự rõ, hiệu quả cho nhiều trường hợp | Cập nhật khóa sắp xếp có thể khiến bản ghi xuất hiện lại hoặc bị bỏ qua |
| Keyset với `asOf` được thực thi đúng ở DB | Thu hẹp tập dữ liệu theo mốc | Cần cơ chế truy vấn lịch sử hoặc định nghĩa snapshot thật; chỉ thêm filter thời gian không bảo đảm snapshot tuyệt đối |
| Snapshot/materialized result phía Server | Có thể duyệt một tập bản ghi nhất quán | Tốn bộ nhớ/lưu trữ, cần TTL/cleanup và quota |
| Event/log sequence | Thích hợp đọc thay đổi có thứ tự | Cần mô hình dữ liệu và công cụ khác danh sách thông thường |

Không hứa rằng mọi cursor đều “không bao giờ trùng/mất bản ghi”. Hãy ghi rõ mức nhất quán trong tài liệu tool để Client biết khi nào cần refresh từ trang đầu.

## 9. Giới hạn kích thước kết quả và vòng lặp phân trang

`pageSize <= 50` chưa đủ bảo đảm response nhỏ. Một bản ghi có trường text dài bất thường vẫn có thể làm trang vượt 16 KiB. Với tool phục vụ LLM, nên **chỉ trả những trường thật sự cần cho câu hỏi**, không trả địa chỉ, ghi chú nội bộ hoặc toàn bộ lịch sử đơn hàng.

### Thiết kế giới hạn byte đầu ra

Quy trình hợp lý:

1. Lấy tối đa `pageSize+1` bản ghi đã qua tenant filter và projection.
2. Chuyển thành DTO có các trường được công bố; giới hạn độ dài từng text field.
3. Serialize **kết quả nghiệp vụ dự kiến** để đo UTF-8 byte, bao gồm `items`, `hasMore` và `nextCursor`.
4. Nếu vượt ngưỡng, giảm số item trả về theo quy tắc **có thể tiến lên**, tái tạo cursor đúng từ item cuối đã trả.
5. Nếu **một item** vẫn không thể đáp ứng ngân sách tối thiểu, trả lỗi rõ như `OUTPUT_TOO_LARGE`, hoặc trả summary có giới hạn nếu hợp đồng đã định nghĩa. **Không cắt chuỗi JSON tùy tiện**.
6. Kiểm soát thêm kích thước response tổng trên wire khi SDK/transport có envelope, metadata hoặc escaping phát sinh.

Ví dụ thuật toán dạng pseudocode:

```text
requestedSize = validatePageSize(arguments.pageSize)   # 1..50
page = queryAuthorizedRows(limit=requestedSize + 1)
candidateItems = projectSummary(page.first(requestedSize))

while candidateItems is not empty:
    cursor = cursorAfter(candidateItems.last) if moreRowsExist else null
    response = encodePage(candidateItems, cursor, hasMore)
    if utf8Bytes(response) <= MAX_BUSINESS_RESULT_BYTES:
        return response
    candidateItems.removeLast()
    hasMore = true

return TOOL_ERROR(
    code="OUTPUT_TOO_LARGE",
    message="Không thể tạo trang tóm tắt trong giới hạn dung lượng"
)
```

Đoạn trên là **mô hình thuật toán**, chưa xử lý mọi nhánh cursor/consistency và không phải API MCP. Khi giảm số item, `hasMore` phải phản ánh cả các item đã đọc nhưng chưa trả, kể cả trường hợp truy vấn gốc chưa có bản ghi thứ `pageSize+1`. Cursor phải trỏ vào **item cuối đã trả**, không được nhảy qua item bị bỏ. Nếu chỉ còn một item nhưng vẫn quá lớn, cần báo lỗi thay vì trả cursor cũ khiến Client lặp vô hạn.

### Lưu ý về giới hạn context của ChatClient

Ngay cả khi một trang 16 KiB hợp lệ ở Server, 20 trang nối lại có thể vượt ngân sách context của LLM. Ứng dụng host nên quản lý:

- Số lần gọi thêm `list_orders` tối đa trong một yêu cầu người dùng.
- Số trang/bản ghi thực sự được đưa vào prompt.
- Khả năng tổng hợp/trích lọc ở tầng ứng dụng trước khi đưa kết quả vào model.
- Điều kiện dừng khi `hasMore=false` hoặc không còn cần dữ liệu.
- Tránh lặp vô hạn nếu Server trả cursor cũ hoặc `items` rỗng nhưng `hasMore=true`.

**Transport streaming không thay thế phân trang.** SSE có thể chở phản hồi theo stream trong những trường hợp phù hợp, nhưng nếu toàn bộ dữ liệu vẫn được gửi không giới hạn, vấn đề bộ nhớ/token và quyền truy cập vẫn còn.

## 10. Dạng phản hồi chuẩn và output schema

Ở phía tool, **hợp đồng ứng dụng** nên quy định hai kiểu dữ liệu riêng:

1. **Kết quả thành công** của `list_orders` với `items`, `pageSize`, `hasMore` và `nextCursor`.
2. **Kết quả lỗi nghiệp vụ** với mã lỗi có cấu trúc và thông điệp an toàn.

Một số phiên bản MCP hỗ trợ công bố `outputSchema` và trả dữ liệu có cấu trúc qua `structuredContent`. Khi dùng khả năng đó, cần kiểm tra **MCP Java SDK, Spring AI Starter và Client thực tế** có hỗ trợ và xác thực schema hay không. Với Client chỉ đọc `content` dạng text, có thể trả thêm biểu diễn JSON text nhất quán nếu phù hợp version/hợp đồng.

Ví dụ hình dạng MCP `tools/call` thành công trong triển khai có `structuredContent`:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"items\":[],\"pageSize\":20,\"hasMore\":false,\"nextCursor\":null}"
      }
    ],
    "structuredContent": {
      "items": [],
      "pageSize": 20,
      "hasMore": false,
      "nextCursor": null
    },
    "isError": false
  }
}
```

Phản hồi này mô tả **một cách biểu diễn tùy khả năng/version**, không bắt buộc mọi Server cung cấp đồng thời `content` và `structuredContent`. Nếu cả hai cùng được phát ra, hãy giữ giá trị nhất quán để tránh Client khác nhau hiểu hai kết quả khác nhau.

### Ví dụ output schema cho thành công

```json
{
  "type": "object",
  "properties": {
    "items": {
      "type": "array",
      "maxItems": 50,
      "items": {
        "type": "object",
        "properties": {
          "orderId": {"type": "string", "maxLength": 32},
          "status": {
            "type": "string",
            "enum": [
              "PROCESSING",
              "IN_TRANSIT",
              "DELIVERED",
              "DELAYED"
            ]
          },
          "updatedAt": {"type": "string", "format": "date-time"},
          "estimatedDeliveryAt": {
            "type": ["string", "null"],
            "format": "date-time"
          }
        },
        "required": [
          "orderId",
          "status",
          "updatedAt",
          "estimatedDeliveryAt"
        ],
        "additionalProperties": false
      }
    },
    "pageSize": {"type": "integer", "minimum": 1, "maximum": 50},
    "hasMore": {"type": "boolean"},
    "nextCursor": {
      "type": ["string", "null"],
      "maxLength": 512
    }
  },
  "required": ["items", "pageSize", "hasMore", "nextCursor"],
  "additionalProperties": false
}
```

Đây là **schema của nội dung thành công**. Cú pháp `type: ["string", "null"]` và xử lý `format` phụ thuộc dialect JSON Schema và validator được chọn. Keyword `format` có thể chỉ là annotation trong một số cấu hình; Server vẫn cần kiểm tra timestamp parse được và phù hợp chính sách.

**Không** kỳ vọng mọi MCP Client tự kiểm tra output theo schema này. Phía Server cần tự bảo đảm serializer trả đúng schema và viết kiểm thử hợp đồng tương ứng.

## 11. Ba loại thất bại: transport, giao thức và tool

Trong luồng MCP, không phải mọi trường hợp “có lỗi” đều là một kiểu response.

```mermaid
flowchart TD
    A["Client gọi tools/call"] --> B{"Nhận JSON-RPC<br/>response hợp lệ?"}
    B -->|Không| T["Transport/connection failure<br/>EOF, timeout, 502, 413..."]
    B -->|Có| C{"Có trường error?"}
    C -->|Có| P["JSON-RPC error<br/>Lỗi request/protocol"]
    C -->|Không| D{"result.isError = true?"}
    D -->|Có| E["Tool execution error result<br/>Mã lỗi nghiệp vụ"]
    D -->|Không| S["Tool result bình thường<br/>Có thể found=false"]
```

| Loại | Dấu hiệu | Ví dụ | Cách phản ứng |
| --- | --- | --- | --- |
| **Lỗi transport** | Không nhận response MCP hợp lệ | Server STDIO thoát, HTTP timeout, gateway trả `413` không có JSON-RPC | Kiểm tra kênh, hạn mức và trạng thái tác động phụ |
| **JSON-RPC error** | Response chứa `error` | `-32602 Invalid params` theo xử lý request | Kiểm tra schema, version, method/params |
| **Tool error result** | `result` có `isError: true` | Backend không sẵn sàng; cursor hết hạn được handler chuẩn hóa | Dựa trên mã nghiệp vụ và retry policy |
| **Kết quả nghiệp vụ bình thường** | `result` không báo tool error | Danh sách rỗng, đơn không tìm thấy theo hợp đồng tra cứu | Trả lời “không có kết quả”, không tự báo lỗi hệ thống |

Trong JSON-RPC, `error` và `result` là hai dạng phản hồi khác nhau. Với tool gọi thành công ở cấp giao thức, một `CallToolResult` vẫn có thể mang `isError=true`. Đừng đặt mặc định “HTTP 200 nghĩa là tool thành công”.

Việc một lỗi input cụ thể được MCP SDK thể hiện thành JSON-RPC error hay tool result error phụ thuộc **nơi phát hiện** và cách Server đăng ký handler. Chẳng hạn, arguments sai cấu trúc trước dispatch có thể thành `-32602`; nhưng một cursor hết hạn sau khi tool đã được gọi có thể được thể hiện là **lỗi nghiệp vụ**. Phải định nghĩa, thực hiện và kiểm thử sự ánh xạ đó.

## 12. Thiết kế error envelope nghiệp vụ

Để mọi tool dùng cùng cách biểu diễn lỗi, ứng dụng có thể quy định một **error envelope tự định nghĩa**:

```json
{
  "success": false,
  "error": {
    "code": "CURSOR_EXPIRED",
    "message": "Phiên phân trang đã hết hạn. Hãy bắt đầu lại từ trang đầu.",
    "retryable": false,
    "details": {
      "restartFromFirstPage": true
    }
  },
  "requestId": "req-7f29"
}
```

Cấu trúc trên là **hợp đồng nghiệp vụ của ứng dụng**, không phải một đối tượng lỗi mặc định được MCP định nghĩa. MCP JSON-RPC có trường `error.code` dạng số trong phản hồi lỗi giao thức; ở đây `error.code` là **chuỗi** nằm trong dữ liệu mà tool trả về. Tránh nhầm hai lớp.

Một tool handler có thể thể hiện lỗi nghiệp vụ như sau (ví dụ text chứa JSON envelope):

```json
{
  "jsonrpc": "2.0",
  "id": 32,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"success\":false,\"error\":{\"code\":\"CURSOR_EXPIRED\",\"message\":\"Phiên phân trang đã hết hạn. Hãy bắt đầu lại từ trang đầu.\",\"retryable\":false,\"details\":{\"restartFromFirstPage\":true}},\"requestId\":\"req-7f29\"}"
      }
    ],
    "isError": true
  }
}
```

Khi có `structuredContent` ở phiên bản hỗ trợ, ứng dụng có thể biểu diễn payload dạng object có cấu trúc theo hợp đồng. Phải kiểm thử cách SDK/adapter chuyển kết quả lỗi vào Spring AI `ToolCallback`, vì không phải mọi runtime sẽ chuyển toàn bộ trường `isError` sang LLM giống nhau.

### Quy tắc thiết kế field

| Trường | Vai trò | Nguyên tắc |
| --- | --- | --- |
| `success` | Tách rõ shape thành công/lỗi khi ứng dụng cần | Thống nhất; không vừa trả `success=true` vừa có error |
| `error.code` | Mã ổn định cho máy xử lý | `UPPER_SNAKE_CASE` hoặc quy ước nhất quán; không đổi nghĩa tùy tiện |
| `error.message` | Thông báo an toàn cho người dùng hoặc model | Không chứa stack trace, SQL, token, thông tin tenant khác |
| `error.retryable` | Gợi ý ứng dụng có thể thử lại | **Không đủ** để tự retry khi tool có tác động phụ |
| `error.details` | Metadata có giới hạn giúp Client sửa request | Chỉ chứa các trường cần thiết, đã lọc |
| `requestId` | Correlation ID để truy vết nội bộ | Không thay thế authorization/idempotency key |

Hạn chế `details`: không đưa toàn bộ object đầu vào, danh sách ID thật của người khác, đường dẫn nội bộ hoặc credential. Một field `debugInfo` tùy ý thường khiến dữ liệu nhạy cảm bị đưa vào LLM và log.

### Bộ mã lỗi ổn định cho lab

| Mã | Điều kiện | Client nên làm |
| --- | --- | --- |
| `INVALID_PAGE_SIZE` | `pageSize` ngoài 1–50 | Sửa arguments, không retry nguyên request |
| `INVALID_FILTER` | `status` không hợp lệ | Chọn giá trị enum hoặc bỏ filter |
| `INVALID_CURSOR` | Token sai cấu trúc/chữ ký/filter | Bắt đầu từ trang đầu sau khi hiển thị thông báo phù hợp |
| `CURSOR_EXPIRED` | Token vượt TTL | Bắt đầu lại truy vấn |
| `FORBIDDEN` | Principal không có quyền truy vấn | Không retry dưới cùng quyền; hướng dẫn cấp quyền đúng quy trình |
| `OUTPUT_TOO_LARGE` | Một bản ghi không thể biểu diễn trong ngân sách | Dùng tool tóm tắt/chi tiết chuyên biệt hoặc báo hỗ trợ |
| `RATE_LIMITED` | Vượt quota theo principal/tenant | Tôn trọng thời gian chờ từ policy; giới hạn retry |
| `UPSTREAM_UNAVAILABLE` | Backend không truy cập được tạm thời | Có thể retry cho tool chỉ đọc, theo deadline/backoff |
| `IDEMPOTENCY_CONFLICT` | Cùng khóa yêu cầu nhưng payload thao tác ghi khác | Không retry tự động; yêu cầu đối chiếu trạng thái |

**Lưu ý quyền:** nhiều hệ thống chọn trả cùng thông báo `NOT_FOUND` cho mã không tồn tại và mã nằm ngoài tenant để tránh rò rỉ sự tồn tại của dữ liệu. Cách đó khác với việc thiếu quyền gọi cả chức năng, vốn có thể trả `FORBIDDEN`.

## 13. Nên xử lý “không tìm thấy” và kết quả rỗng thế nào?

Không phải dữ liệu ít hơn kỳ vọng là lỗi. Với công cụ `list_orders`:

```json
{
  "items": [],
  "pageSize": 20,
  "hasMore": false,
  "nextCursor": null
}
```

Đây là kết quả thành công khi không có đơn hàng nào phù hợp filter trong phạm vi được phép. Nếu Server đánh dấu `isError=true` cho mọi danh sách rỗng, ChatClient có thể hiểu thành sự cố và thử lại vô ích.

Với `get_order_detail(orderId)`, có hai hướng hợp lệ tùy hợp đồng:

- **Đơn không tồn tại được xem là trạng thái truy vấn:** trả `found=false` hoặc `code=NOT_FOUND` trong result bình thường.
- **Đơn không tồn tại được định nghĩa là lỗi nghiệp vụ:** trả error envelope `NOT_FOUND`, `isError=true`.

Hãy chọn **một** quy ước, mô tả trong tool, giữ ổn định khi nâng cấp và viết test. Không yêu cầu mọi ứng dụng MCP phải chọn cùng một cách.

Để không rò dữ liệu, khi principal `alpha` yêu cầu đơn `beta`, nội dung trả về cần tuân theo chính sách ẩn sự tồn tại của bản ghi, kể cả khi Client đã gửi mã chính xác.

## 14. Retry, rate limiting và thao tác ghi

Phân trang tạo nhiều request liên tiếp. Khi model có thể quyết định “gọi trang tiếp”, một lỗi nhỏ có thể dẫn đến hàng chục lần gọi nếu host không giới hạn vòng lặp. Hãy xác định hai ngân sách khác nhau:

1. **Ngân sách kỹ thuật:** số request tối đa, timeout tổng, số byte tổng, backoff và concurrency.
2. **Ngân sách nghiệp vụ:** principal được xem dữ liệu nào, được tìm bao nhiêu bản ghi, tool nào được phép có tác động phụ.

Ví dụ policy tự định nghĩa của một lần trả lời:

```yaml
# Minh họa cấu hình do ứng dụng quản lý, KHÔNG phải mặc định Spring AI
lab:
  tools:
    list-orders:
      default-page-size: 20
      max-page-size: 50
      max-business-result-bytes: 16384
      max-pages-per-user-request: 5
      cursor-ttl-seconds: 900
      timeout-millis: 3000
```

Những khóa dưới `lab.*` là **ví dụ cấu hình ứng dụng**; phải tự viết lớp đọc property và enforce policy. Không giả định Spring AI Starter sẽ hiểu những property này.

Khi Client bị timeout ở trang chỉ đọc, có thể retry trong giới hạn. Với tool tạo phiếu hỗ trợ hoặc thanh toán, timeout sau khi gửi request **không chứng minh chưa ghi**. Cần dùng một khóa idempotency và cách xác minh trạng thái trước retry. `error.retryable=true` chỉ là một tín hiệu đầu vào cho chính sách retry của host, không được phép bỏ qua quyền, xác nhận người dùng hoặc idempotency.

### Quản lý quota theo tenant

Một quota hợp lý có thể gồm số lần gọi/phút, số bản ghi tổng/phút, số byte tổng/phút và số request song song theo principal/tenant. Chỉ giới hạn `pageSize` mà không giới hạn số trang có thể khiến Client vẫn tải toàn bộ dataset bằng nhiều lời gọi.

Server phải áp dụng quota **trước hoặc ngay sát** bước truy vấn; nếu chỉ giới hạn sau khi truy vấn/serialize thì backend vẫn chịu tải. Trả mã `RATE_LIMITED` và thời gian gợi ý chờ một cách có giới hạn nếu chính sách cho phép; không làm lộ quota tenant khác.

## 15. Tích hợp Spring AI và MCP Java SDK

Khi xây MCP Server bằng Spring Boot Starter và Spring AI tool callback, một phương thức Java thường được công bố thông qua `@Tool`/`ToolCallbackProvider`. Có thể tách adapter và service để giới hạn được kiểm thử độc lập.

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

// Một adapter mang ý nghĩa minh họa.
// OrderSearchService và OrderPage là kiểu do ứng dụng tự định nghĩa.
public final class OrderToolAdapter {
    private final OrderSearchService search;

    public OrderToolAdapter(OrderSearchService search) {
        this.search = search;
    }

    @Tool(description = "Đọc một trang đơn hàng trong phạm vi được cấp quyền")
    public OrderPage listOrders(
            @ToolParam(description = "Trạng thái lọc, có thể bỏ qua")
            String status,
            @ToolParam(description = "Số bản ghi/trang, mặc định 20, tối đa 50")
            Integer pageSize,
            @ToolParam(description = "Cursor opaque từ trang trước, có thể bỏ qua")
            String cursor) {

        int size = OrderQueryPolicy.requirePageSize(pageSize);
        String validStatus = OrderQueryPolicy.requireStatus(status);
        String validCursor = OrderQueryPolicy.requireCursor(cursor);

        // Search service phải lấy tenant từ security context đáng tin cậy,
        // kiểm tra cursor và áp dụng max output bytes.
        return search.listAuthorizedOrders(validStatus, size, validCursor);
    }
}
```

Ở đây `OrderSearchService` và `OrderPage` là kiểu ứng dụng giả định. Các annotation minh họa mô tả công cụ; **schema cuối cùng do Spring AI sinh ra có thể thay đổi theo phiên bản và cách đăng ký**. Đừng suy ra chỉ từ Java parameter description rằng `maximum: 50` hoặc `additionalProperties: false` đã hiện trong `tools/list`. Phải kiểm tra schema công bố thực tế và bổ sung cơ chế định nghĩa/validation khi cần.

Luồng tích hợp:

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant Host as Spring AI ChatClient
    participant SDK as MCP Java Client
    participant Server as MCP Server
    participant Repo as OrderRepository
    User->>Host: Liệt kê hai đơn đang vận chuyển
    Host->>SDK: ToolCallback list_orders
    SDK->>Server: tools/call(status, pageSize=2)
    Server->>Server: Validate schema + auth + quota
    Server->>Repo: Query tenant, limit=3
    Repo-->>Server: Bản ghi đã lọc
    Server-->>SDK: CallToolResult (items, nextCursor)
    SDK-->>Host: Kết quả tool
    Host-->>User: Tóm tắt từ dữ liệu trả về
    opt Cần trang tiếp theo
        Host->>SDK: tools/call với nextCursor
        SDK->>Server: Gọi trang kế tiếp trong ngân sách
        Server-->>SDK: Trang kế tiếp hoặc lỗi có mã
    end
```

**Resources và prompts** trong MCP không tự động trở thành callback tool của `ChatClient`. Nếu ứng dụng muốn đưa một resource lớn vào ngữ cảnh, nó cũng cần giới hạn byte và phạm vi quyền, phân đoạn dữ liệu hoặc truy xuất từng phần theo API tương ứng.

### Hành vi khi tool trả lỗi

Một số MCP Java SDK phiên bản có thể cung cấp đối tượng `CallToolResult` chứa `isError` và `content`; các lớp Spring AI adapter khác nhau có thể biến tool error thành nội dung gửi model hoặc ngoại lệ theo cơ chế cấu hình. Cần kiểm tra hợp đồng triển khai đang dùng để bảo đảm:

- Host biết lỗi thuộc **transport**, **JSON-RPC**, hay **tool result**.
- Mã lỗi nghiệp vụ còn nguyên để chính sách retry quyết định đúng.
- Thông báo gửi model không chứa dữ liệu nội bộ, token, stack trace.
- Model không tự quyết định phân trang vô hạn hoặc thử lại thao tác ghi.

Nếu cần chuẩn hóa lỗi giữa nhiều MCP Server, có thể đặt lớp dịch kết quả trong host để giữ một dạng `DomainToolOutcome` riêng của ứng dụng. Đây là abstraction của **ứng dụng**, không phải class mặc định trong MCP SDK.

## 16. Tương thích ngược khi thay đổi giới hạn và schema

Một thay đổi hợp đồng có thể ảnh hưởng Client cũ ngay cả khi transport và `initialize` vẫn thành công.

| Thay đổi | Rủi ro tương thích | Cách triển khai thận trọng |
| --- | --- | --- |
| Giảm `maximum` của `pageSize` từ 100 xuống 50 | Client cũ tiếp tục yêu cầu 100 và bị từ chối | Công bố rõ, theo dõi usage, có giai đoạn chuyển đổi |
| Đổi tên `cursor` thành `continuationToken` | Client cũ gửi field không được nhận | Giữ alias tạm thời hoặc tạo tool version mới |
| Thay ordering | Cursor cũ trả trang sai hoặc lặp | Version cursor; vô hiệu hóa cũ có thông báo và cách restart |
| Bổ sung field output tùy chọn | Client strict có thể không hiểu field mới | Thử schema compatibility; cân nhắc `additionalProperties` ở Client |
| Biến `items` từ array thành text | Phá parser Client | Không thay hình dạng tùy tiện; nâng version tool |
| Đổi `NOT_FOUND` từ result thường sang `isError=true` | Thay đổi retry và cách model trình bày | Mô tả hành vi mới và test cả Client |
| Đổi TTL cursor ngắn hơn | Tăng lỗi `CURSOR_EXPIRED` | Công bố TTL và theo dõi tác động đến UX |
| Tăng `maxPageSize` | Có thể tăng latency/byte/token | Kiểm thử tải, quota, schema và ngân sách LLM |

Không tự sửa nội dung `tools/list` theo một phiên bản mới mà quên kiểm tra Client đã cache metadata. Nếu các capability hoặc tool schema thay đổi trong phiên, khả năng thông báo `listChanged` cũng phụ thuộc Server, Client và giao thức/version đang dùng.

Một lựa chọn phổ biến cho thay đổi phá vỡ hợp đồng là công bố tool có tên mới như `list_orders_v2` hoặc duy trì đồng thời contract cũ trong một thời gian. Quyết định nên dựa trên danh sách Client đang sử dụng, mức thay đổi schema và chính sách vận hành.

## 17. Ma trận kiểm thử giới hạn, phân trang và lỗi

Nên chạy trực tiếp qua MCP Client trước khi kiểm tra `ChatClient`. Một câu trả lời từ LLM nghe đúng không đủ để chứng minh schema, giới hạn và phân quyền đều đạt.

| Test ID | Input hoặc điều kiện | Kết quả PASS |
| --- | --- | --- |
| `SC-01` | `tools/list` sau initialize | `list_orders` có schema đúng tên, kiểu, giới hạn |
| `SC-02` | Bỏ `pageSize` | Server áp dụng mặc định 20 |
| `SC-03` | `pageSize=1` | Trả tối đa một item, cursor hợp lệ |
| `SC-04` | `pageSize=50` | Trả tối đa 50 item theo thứ tự quy định |
| `SC-05` | `pageSize=0` | Từ chối, không truy vấn không giới hạn |
| `SC-06` | `pageSize=51` | Trả lỗi ổn định `INVALID_PAGE_SIZE` hoặc protocol error theo contract |
| `SC-07` | `pageSize=2.5` hoặc string | Bị từ chối vì sai kiểu |
| `SC-08` | `status` không thuộc enum | Bị từ chối có kiểm soát |
| `SC-09` | Thêm `tenantId` vào arguments | Schema/Server từ chối field ngoài hợp đồng |
| `SC-10` | Cursor dài hơn 512 code points | Bị từ chối trước truy vấn |
| `SC-11` | Danh sách rỗng | `items=[]`, `hasMore=false`, `nextCursor=null` |
| `PG-01` | Duyệt hết dữ liệu có fixture cố định | Không lặp, không mất item, thứ tự đúng |
| `PG-02` | Có nhiều item cùng `updatedAt` | `orderId` phá hòa; cursor tiến đúng |
| `PG-03` | Cursor bị sửa một byte | Bị từ chối; không truy vấn bằng payload không tin cậy |
| `PG-04` | Cursor hết TTL | `CURSOR_EXPIRED`; hướng dẫn restart |
| `PG-05` | Cursor từ tenant `alpha` dùng với `beta` | Bị từ chối, không lộ dữ liệu alpha |
| `PG-06` | Dùng cursor với filter khác | Bị từ chối hoặc khởi tạo lại theo hợp đồng |
| `PG-07` | Dữ liệu thay đổi giữa các trang | Hành vi nhất quán với cam kết snapshot/keyset đã công bố |
| `SZ-01` | Response ngay dưới giới hạn 16 KiB | Trả JSON hợp lệ, không cắt item |
| `SZ-02` | Response dự kiến vượt 16 KiB | Thu nhỏ trang/summary có `nextCursor` đúng hoặc lỗi có mã |
| `SZ-03` | Một item vượt giới hạn sau projection | `OUTPUT_TOO_LARGE`, không vòng lặp cursor vô hạn |
| `SZ-04` | Text Unicode/emoji và JSON escapes | Đếm byte UTF-8 sau serialize đúng |
| `SZ-05` | Client yêu cầu nhiều trang liên tục | Host dừng theo ngân sách trang/tokens/request |
| `ER-01` | Request JSON-RPC sai method/params | Phân loại protocol error khi Server trả `error` |
| `ER-02` | Backend giả lập unavailable | Tool error result có mã `UPSTREAM_UNAVAILABLE` khi handler chọn cách này |
| `ER-03` | Transport EOF/HTTP timeout | Phân loại transport, không giả định tool chưa chạy |
| `ER-04` | Principal không có quyền | `FORBIDDEN` hoặc chính sách ẩn sự tồn tại, không lộ dữ liệu |
| `ER-05` | Lỗi chứa thông tin nhạy cảm ở backend | Nội dung công khai được lọc; log có correlation ID |
| `ER-06` | Gọi tool ghi dữ liệu rồi mất response | Không retry mù; idempotency và trạng thái được xác minh |
| `AI-01` | ChatClient hỏi danh sách có filter | Có trace cho lời gọi MCP thật, trả đúng fixture |
| `AI-02` | ChatClient muốn đọc quá nhiều trang | Giới hạn call ngân sách có hiệu lực |
| `COMP-01` | Client dùng bản SDK hoặc schema cũ | Có kết quả tương thích hoặc lỗi có thể chẩn đoán |

Mỗi test cần ghi phiên bản SDK/Starter, transport (STDIO hoặc HTTP), danh tính thử nghiệm, request/response đã loại dữ liệu nhạy cảm và trạng thái PASS/FAIL. Với case cố ý gửi đầu vào sai, **PASS nghĩa là hệ thống từ chối đúng và không gây tác động phụ**.

### Test bất biến phân trang

Có thể định nghĩa những bất biến không phụ thuộc vào từng fixture cụ thể:

```text
0 <= items.length <= appliedPageSize <= 50
hasMore == false  =>  nextCursor == null
hasMore == true   =>  nextCursor != null
Mọi item thuộc tenant được xác thực
Mọi item thỏa filter của request
Thứ tự: updatedAt DESC, orderId DESC
nextCursor không được làm Client lặp vô hạn
serializedBusinessResultUtf8Bytes <= MAX_BUSINESS_RESULT_BYTES
```

Dòng bất biến về kích thước áp dụng cho **result nghiệp vụ thành công**; thông điệp lỗi cũng cần có ngân sách riêng tương ứng. Với pagination khi data thay đổi, việc bảo đảm không trùng/mất record phụ thuộc mức nhất quán đã công bố và phải được test đúng điều kiện đó.

## 18. Definition of Done và bài tập vận dụng

Một hợp đồng tool nên được coi là **hoàn thành** khi có đầy đủ bằng chứng:

| Hạng mục | Tiêu chí nghiệm thu |
| --- | --- |
| Input contract | `tools/list` công bố schema đúng, Server từ chối dữ liệu sai và giới hạn hợp lệ |
| Bounds | Tất cả giới hạn ký tự, số bản ghi, byte và ngân sách gọi được enforce ở tầng phù hợp |
| Pagination | Thứ tự ổn định, cursor opaque, có TTL và ràng buộc tenant/filter |
| Output | Result JSON có cấu trúc nhất quán, kích thước trong ngân sách, không cắt JSON |
| Business errors | Mã lỗi ổn định, thông điệp an toàn, retry policy rõ |
| MCP error model | Phân biệt JSON-RPC `error`, `result.isError` và transport failure |
| Security | Không đọc được dữ liệu tenant khác; token cursor không thay thế xác thực |
| Spring AI integration | `ChatClient` dùng tool MCP thật, không tự đọc vô hạn và không tự retry tool ghi |
| Compatibility | Đã test Client/Server theo version, transport và schema đang triển khai |
| Observability | Có correlation ID, số item, số byte, latency, lỗi và trạng thái nextCursor, không log secret |

### Tình huống 1: model yêu cầu 10.000 đơn hàng

Mô hình tạo arguments:

```json
{"pageSize": 10000, "status": "IN_TRANSIT"}
```

Server phải từ chối vì vi phạm `maximum=50`. Không nên âm thầm truy vấn 10.000 bản ghi rồi cắt nội dung sau đó. Host có thể hướng mô hình sang yêu cầu cụ thể hơn hoặc phân trang theo ngân sách cho phép, nhưng **không tự cấp quyền rộng hơn**.

### Tình huống 2: Client nhận cursor từ tenant khác

Một Client kết nối dưới `bob` thuộc tenant `beta` gửi cursor đã cấp cho `alice` thuộc `alpha`. Dù token chưa hết hạn và chữ ký hợp lệ, Server vẫn phải đối chiếu tenant và scope hiện tại, rồi từ chối. Chỉ giải mã token để lấy `tenant=alpha` và dùng nó làm điều kiện truy vấn là **lỗi phân quyền nghiêm trọng**.

### Tình huống 3: danh sách vừa đủ 50 item nhưng vượt 16 KiB

Server đã lấy 50 item hợp lệ nhưng sau JSON serialization response dài hơn ngân sách. Server nên giảm số item, tính lại `hasMore` và cấp cursor trỏ đến **item cuối đã thực sự trả**, hoặc trả lỗi theo hợp đồng. Cắt JSON thành đúng 16.384 byte sẽ khiến Client nhận payload hỏng và khó xác định item nào đã được đọc.

### Tình huống 4: JSON-RPC thành công nhưng kết quả tool là lỗi

Client nhận `tools/call` với `result.isError=true` và mã `CURSOR_EXPIRED`. Đây là lỗi nghiệp vụ đã được Server trả về qua MCP, không phải bằng chứng kết nối HTTP/STDIO bị hỏng. Host có thể đề nghị bắt đầu lại trang đầu, ghi log correlation ID và không gọi lại cùng cursor vô hạn.

### Câu hỏi tự kiểm tra

1. Vì sao `maxLength` không thay thế được giới hạn byte UTF-8?
2. `default: 20` trong JSON Schema có chắc khiến Server tự điền 20 khi Client bỏ `pageSize` không?
3. Nếu nhiều đơn có cùng `updatedAt`, vì sao cần thêm `orderId` vào thứ tự?
4. Cursor đã ký có cho phép bỏ kiểm tra tenant không?
5. Khi trang vượt giới hạn byte, vì sao cursor phải dựa trên item cuối đã trả?
6. `isError=true` khác JSON-RPC `error` ở điểm nào?
7. “Không có đơn hàng phù hợp” nên biểu diễn là kết quả rỗng hay lỗi? Bạn sẽ chọn thế nào cho một API tìm kiếm?
8. Thêm `maxPageSize=100` ảnh hưởng điều gì ở backend, token budget và Client cũ?
9. Vì sao response `HTTP 200` không chứng minh một tool đã hoàn thành nhiệm vụ nghiệp vụ?
10. Những phép thử nào chứng minh việc `ChatClient` gọi đúng MCP Server, thay vì LLM tự tạo câu trả lời?

**Ghi nhớ:** JSON Schema mô tả **hợp đồng đầu vào**, nhưng Server phải **thực thi giới hạn và phân quyền**. Một công cụ MCP phù hợp cho Spring AI cần phân trang ổn định, cursor bảo vệ scope, dữ liệu đầu ra có ngân sách byte/token và lỗi nghiệp vụ có mã rõ ràng. Chỉ khi phân biệt được **protocol error**, **transport failure** và **tool error result**, Host mới có thể gọi công cụ, retry, dừng phân trang và trình bày kết quả cho người dùng một cách an toàn, nhất quán.

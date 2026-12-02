# Đặt tên và mô tả để mô hình hiểu đúng khả năng công cụ

> **Chương:** Thiết kế hợp đồng công cụ và JSON Schema  
> **Module:** `SPRING_AI_MCP`  
> **Bối cảnh:** Spring AI triển khai Model Context Protocol (MCP) để ứng dụng AI truy cập tools, resources và prompts qua hợp đồng chung. Trong bài này, ta tập trung vào **tên, mô tả và JSON Schema của tool**: những thông tin giúp mô hình lựa chọn đúng công cụ, xây đối số hợp lệ và tránh gọi nhầm thao tác. Các ví dụ dùng MCP Server/Client và `ChatClient` trong một hệ thống hỗ trợ khách hàng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **tên tool, mô tả tool, mô tả tham số và schema** cùng ảnh hưởng đến quyết định tool calling của mô hình.
2. Đặt tên tool nhất quán, rõ hành động, rõ đối tượng, đủ phân biệt các công cụ gần nghĩa.
3. Viết mô tả nêu **khi nào dùng, khi nào không dùng, dữ liệu trả về, điều kiện đầu vào, quyền hạn và tác dụng phụ**.
4. Thiết kế JSON Schema đủ chặt để mô hình tạo tham số đúng mà vẫn linh hoạt trước câu hỏi hợp lệ.
5. Triển khai và công bố tool bằng `@Tool`, `@ToolParam`, `ToolCallbackProvider` của Spring AI rồi xác minh danh sách tool qua MCP.
6. Đánh giá chất lượng hợp đồng bằng ca kiểm thử chọn đúng tool, bỏ qua tool khi không cần và từ chối yêu cầu thiếu quyền.
7. Thay đổi hợp đồng có kiểm soát để tránh phá vỡ MCP Clients hoặc các prompt đã phụ thuộc vào tên công cụ cũ.

## 1. Tên và mô tả là một phần của hợp đồng thực thi

Giả sử ứng dụng `support-assistant` có ba khả năng:

- Tra cứu **trạng thái vận chuyển** theo mã đơn hàng.
- Tìm kiếm **đơn hàng** theo các bộ lọc được phép.
- Tạo yêu cầu **hủy đơn**, có thể làm thay đổi dữ liệu.

Khi người dùng nói “Đơn DH-42 đến đâu rồi?”, mô hình cần biết công cụ nào phù hợp và điền mã đơn vào trường nào. Khi người dùng nói “Bạn giải thích quy trình giao hàng”, mô hình có thể trả lời từ tài liệu đã có mà không cần gọi tool trạng thái một đơn cụ thể.

Nếu tool chỉ mang tên `order` với mô tả “Xử lý đơn hàng”, mô hình thiếu tín hiệu phân biệt ba thao tác. Điều này dẫn đến lỗi **chọn nhầm tool**, **tạo tham số sai** hoặc **gọi thao tác ghi khi chỉ cần đọc**.

Một hợp đồng rõ ràng giúp giảm các lỗi ấy. Tuy nhiên, tên và mô tả chỉ **hướng dẫn lựa chọn**; chúng không thay thế kiểm tra schema, validation nghiệp vụ và phân quyền tại MCP Server.

```mermaid
flowchart LR
    U["Yêu cầu người dùng"] --> L["Mô hình nhận tool definitions"]
    D["Tên + mô tả + inputSchema"] --> L
    L --> Q{"Có cần tool này?"}
    Q -->|"Có"| C["Tool call + arguments"]
    Q -->|"Không"| R["Trả lời / yêu cầu làm rõ"]
    C --> H["Spring AI ToolCallback"]
    H --> M["MCP Client → MCP Server"]
    M --> V["Validation + authorization"]
    V --> B["Backend nghiệp vụ"]
```

**Điểm quyết định:** Mô hình chỉ nhìn thấy thông tin tool mà host cung cấp trong lượt tương tác; nó không tự hiểu toàn bộ mã Java hoặc các API backend. Vì vậy, hợp đồng phải diễn đạt chính xác việc tool **thực sự** làm được.

## 2. Hợp đồng tool trong MCP gồm những gì?

MCP Server có thể công bố tools để client gọi `tools/list` và đọc metadata. Một tool thường có:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| `name` | Định danh dùng trong `tools/call` | `get_order_delivery_status` |
| `description` | Diễn giải chức năng và ngữ cảnh sử dụng | “Tra cứu trạng thái vận chuyển hiện tại của một đơn hàng…” |
| `inputSchema` | JSON Schema mô tả dữ liệu đầu vào hợp lệ | Object có `orderId` bắt buộc |
| `annotations` nếu hỗ trợ | Gợi ý hành vi như chỉ đọc hoặc có tính phá hủy | `readOnlyHint` |
| `outputSchema` nếu revision/SDK hỗ trợ | Hợp đồng dữ liệu đầu ra có cấu trúc | Object `orderId`, `deliveryStatus`, `updatedAt` |

**Không phải mọi trường tùy chọn đều tồn tại ở mọi revision**; kiểm tra MCP SDK và đặc tả đang chạy. Với những trường gợi ý như annotations, client/host không nên coi chúng là cơ chế bảo mật. `description` và schema mới là nơi cần viết chính xác để mô hình và runtime có thông tin rõ ràng.

Ví dụ thông tin tool có ý nghĩa trong response `tools/list`:

```json
{
  "name": "get_order_delivery_status",
  "description": "Chỉ đọc: tra cứu trạng thái giao hàng hiện tại của một đơn hàng có mã orderId. Dùng khi người dùng hỏi đơn cụ thể đang ở đâu, đã giao chưa hoặc cập nhật giao hàng gần nhất. Không dùng để tìm kiếm đơn không biết mã, sửa địa chỉ hay hủy đơn. Cần quyền xem đơn hàng.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "description": "Mã đơn hàng chính xác, ví dụ DH-42.",
        "pattern": "^DH-[0-9]{1,8}$"
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  }
}
```

Đây là **mẫu metadata của một tool**, không phải toàn bộ JSON-RPC response của `tools/list`. Một response MCP thật còn có vỏ JSON-RPC và cấu trúc danh sách tương ứng.

Đọc hợp đồng này, mô hình có cơ sở hiểu:

- Đây là **truy vấn một đơn cụ thể**; không phải tìm tất cả đơn.
- Tool **chỉ đọc**; không đổi trạng thái giao hàng.
- Cần `orderId` định dạng `DH-42`.
- Nếu người dùng chưa biết mã đơn, phải chọn công cụ khác hoặc hỏi làm rõ.
- Quyền xem đơn hàng vẫn được server kiểm tra.

## 3. Quy tắc đặt tên: hành động, đối tượng, mức độ cụ thể

### 3.1. Tên tốt phải trả lời “làm gì với dữ liệu nào?”

Một cách đặt tên dễ hiểu là:

```text
<verb>_<domain-object>_<optional-scope>
```

Ví dụ:

| Tên khó hiểu | Tên nên cân nhắc | Lý do |
|---|---|---|
| `order` | `get_order_delivery_status` | Xác định rõ thao tác đọc trạng thái giao hàng |
| `query` | `search_orders` | Nêu phạm vi tìm kiếm |
| `status` | `get_payment_status` | Phân biệt trạng thái thanh toán với trạng thái giao hàng |
| `do_order` | `request_order_cancellation` | Nêu tác động nghiệp vụ |
| `update` | `update_order_shipping_address` | Nêu chính xác trường được thay đổi |
| `list` | `list_customer_orders` | Nêu thực thể và bộ sưu tập |
| `fetchInfoV2` | `get_return_policy` | Diễn đạt ý nghĩa thay vì chi tiết triển khai |

Các động từ thường dùng: `get`, `list`, `search`, `calculate`, `validate`, `create`, `update`, `delete`, `request`. Chọn theo **hành vi thật**: một tool không nên tên `get_*` nếu nó đồng thời thay đổi đơn hàng.

### 3.2. Dùng một quy ước nhất quán

Một nhóm có thể chọn `snake_case` cho tool name, tên tham số Java/JSON dùng `camelCase`, ví dụ:

```text
Tool name:       get_order_delivery_status
Input property:  orderId
Java method:     getOrderDeliveryStatus(...)
Output property: deliveryStatus
```

Quy ước này dễ đọc nhưng **không phải yêu cầu bắt buộc của mọi phiên bản MCP**. Khi tích hợp nhiều MCP Server, phải kiểm tra giới hạn ký tự/tên trong SDK và model provider cụ thể; một số provider áp dụng hạn chế bổ sung đối với function/tool name. Không nên có khoảng trắng, tên quá dài hoặc ký tự khiến adapter/model không nhận đúng.

Đừng dựa vào Java method name tự suy diễn khi cần một tên ổn định. Nếu Spring AI `@Tool` cho phép `name`, hãy khai báo rõ để thay đổi tên method trong mã không vô tình đổi hợp đồng MCP.

### 3.3. Tránh tên gây hiểu lầm về quyền và tác dụng phụ

`approve_refund` chỉ phù hợp khi tool thật sự phê duyệt hoàn tiền. Nếu tool chỉ tạo hồ sơ chờ xét duyệt, nên đặt `submit_refund_request`. Nếu thao tác chưa thực thi hủy đơn mà chỉ kiểm tra điều kiện, dùng `check_order_cancellation_eligibility`.

Tên phải phản ánh **cam kết nghiệp vụ**. Đừng dùng `secure_get_order` hoặc `admin_query` như một bằng chứng rằng quyền đã được kiểm tra; danh tính và authorization là trách nhiệm của MCP Server/backend.

### 3.4. Giữ tên ổn định sau khi công bố

Tên tool là khóa định tuyến trong `tools/call`. Đổi `get_order_status` thành `get_order_delivery_status` có thể làm hỏng các client, test hoặc cấu hình gọi theo tên cũ. Nếu cần đổi, coi đó là thay đổi hợp đồng có kế hoạch di chuyển và phiên bản hóa; kiểm tra khả năng tồn tại đồng thời tên cũ và mới mà không khiến mô hình chọn nhầm.

## 4. Viết mô tả tool để mô hình biết khi nào nên gọi

Một mô tả tốt thường trả lời những câu hỏi:

1. **Tool làm gì?** Thao tác nào, trên dữ liệu nào, kết quả nào được trả?
2. **Khi nào nên dùng?** Dạng câu hỏi nào cần thông tin/hành động này?
3. **Khi nào không nên dùng?** Phạm vi nào thuộc tool khác?
4. **Điều kiện đầu vào là gì?** Bắt buộc có ID, phạm vi thời gian hay thông tin đã xác minh nào?
5. **Tool có thay đổi trạng thái không?** Đọc, ghi, gửi thông báo, yêu cầu xác nhận hay idempotency?
6. **Ai được phép sử dụng?** Quyền ở mức business, giới hạn dữ liệu; server phải thi hành.
7. **Kết quả và giới hạn?** Dữ liệu có mới nhất hay cached, có trả về kết quả một phần, những trường hợp lỗi nào?

Không cần nhồi mọi chính sách vào một câu dài. Nên đặt câu **đầu tiên** nêu chức năng, tiếp theo là 1–3 câu về điều kiện chọn tool, input, output và giới hạn. Với công cụ rủi ro cao, mô tả có thể dài hơn để nêu tác dụng phụ.

### 4.1. So sánh mô tả yếu và mạnh

**Mô tả yếu:**

> Lấy thông tin đơn hàng.

Mô tả này không phân biệt lịch sử đơn hàng, thanh toán, địa chỉ giao, trạng thái hủy, hay tìm kiếm.

**Mô tả tốt hơn:**

> Tra cứu trạng thái giao hàng mới nhất của một đơn hàng cụ thể bằng mã `orderId`. Dùng khi người dùng hỏi đơn đã giao chưa, đang vận chuyển đến đâu hoặc thời điểm cập nhật cuối. Tool chỉ đọc và trả mã đơn, trạng thái, thời điểm cập nhật; không thay đổi địa chỉ hoặc hủy đơn. Không dùng nếu người dùng chưa cung cấp mã đơn.

Sự khác biệt có tác động thực tế: khi người dùng nói “Hủy DH-42”, mô hình có lý do để **không gọi tool chỉ đọc** nhằm thực hiện hủy.

### 4.2. Mô tả không được hứa kết quả ngoài khả năng

Nếu tool chỉ trả mã trạng thái từ hệ thống kho mỗi 30 phút, đừng mô tả “vị trí GPS thời gian thực”. Nếu tool không tính ngày giao dự kiến, đừng hứa “trả ngày nhận chắc chắn”. Nếu backend không có lịch sử trạng thái, mô tả nên nói “trạng thái hiện tại” thay vì “toàn bộ lịch sử vận chuyển”.

Mô hình có xu hướng dựa vào mô tả để diễn giải kết quả. Một lời hứa quá mức có thể tạo câu trả lời thiếu cơ sở dù tool call thành công.

### 4.3. Nêu điều kiện cần hỏi lại

Ví dụ tool `get_order_delivery_status` yêu cầu `orderId`. Nếu người dùng hỏi “Đơn gần nhất của tôi đang ở đâu?” mà chưa xác định đơn, mô hình có thể:

- Dùng `list_customer_orders`, nếu có và người dùng được phép, để tìm đơn gần nhất.
- Hỏi người dùng cung cấp mã đơn.
- Không tự tạo một `orderId` có vẻ hợp lệ.

Mô tả “Không tự đoán mã đơn; hỏi làm rõ khi không đủ mã định danh” có thể giúp, nhưng kiểm soát thực tế vẫn cần đến validation và quyền.

## 5. Viết mô tả tham số: đặt tên đúng, ngữ nghĩa rõ

Một tên `id` có thể là ID khách hàng, đơn hàng hoặc phiếu hoàn. Với tool nhận nhiều đối tượng, hãy dùng tên rõ `orderId`, `customerId`, `warehouseId` thay vì `id`.

| Tham số | Mô tả yếu | Mô tả gợi ý |
|---|---|---|
| `orderId` | “ID” | “Mã đơn hàng chính xác, dạng DH-42; không phải mã vận đơn.” |
| `trackingNumber` | “Mã” | “Mã vận đơn của đối tác vận chuyển, ví dụ VN12345678.” |
| `fromDate` | “Ngày bắt đầu” | “Ngày đầu khoảng tìm kiếm theo định dạng YYYY-MM-DD, tính bao gồm ngày này.” |
| `toDate` | “Ngày cuối” | “Ngày cuối khoảng tìm kiếm theo định dạng YYYY-MM-DD, tính bao gồm ngày này.” |
| `status` | “Trạng thái” | “Một trong PENDING, PAID, CANCELLED; dùng để lọc đơn, không cập nhật trạng thái.” |
| `pageSize` | “Số lượng” | “Số bản ghi tối đa trả mỗi trang, 1 đến 100.” |
| `reason` | “Lý do” | “Lý do người dùng đã cung cấp cho yêu cầu hủy; không tự tạo lý do.” |

Đặc biệt với các tool có tác dụng phụ, cần phân biệt **dữ liệu người dùng đã xác nhận** và thông tin mô hình suy đoán. Mô hình không được tự điền số tài khoản, địa chỉ hoặc lý do thao tác tài chính từ ngữ cảnh mơ hồ.

Tên property và mô tả phải nhất quán với JSON Schema thực tế; nếu schema yêu cầu `trackingNumber` nhưng mô tả toàn nói `orderId`, mô hình có thể sinh tham số sai dù JSON hợp lệ.

## 6. JSON Schema bổ trợ tên và mô tả như thế nào?

Tên và mô tả là tín hiệu ngôn ngữ cho mô hình; **JSON Schema** định nghĩa hình dạng dữ liệu mà client/runtime và server có thể kiểm tra. Đây là hai phần bổ trợ nhau, không thay thế nhau.

Ví dụ schema cho tool tìm đơn hàng:

```json
{
  "type": "object",
  "description": "Điều kiện tìm đơn hàng thuộc phạm vi được phép của người dùng.",
  "properties": {
    "status": {
      "type": "string",
      "enum": ["PENDING", "PAID", "CANCELLED"],
      "description": "Lọc theo trạng thái hiện tại của đơn hàng."
    },
    "fromDate": {
      "type": "string",
      "format": "date",
      "description": "Ngày bắt đầu (bao gồm) theo YYYY-MM-DD."
    },
    "toDate": {
      "type": "string",
      "format": "date",
      "description": "Ngày kết thúc (bao gồm) theo YYYY-MM-DD."
    },
    "pageSize": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100,
      "default": 20,
      "description": "Số kết quả tối đa trong một trang."
    }
  },
  "additionalProperties": false
}
```

Schema trên cho phép một số bộ lọc tùy chọn, và không bắt buộc `status`, `fromDate`, `toDate` hay `pageSize`. Đó là lựa chọn có chủ đích: ứng dụng có thể muốn tìm đơn với mọi trạng thái nhưng vẫn giới hạn trong phạm vi người dùng.

Lưu ý:

- `type`, `required`, `enum`, `minimum`, `maximum`, `pattern` và `additionalProperties` mô tả ràng buộc có thể được validator áp dụng.
- `format: "date"` cung cấp thông tin ngữ nghĩa, nhưng việc kiểm tra định dạng phụ thuộc validator và chế độ validation. Nếu bắt buộc chặt chẽ, server vẫn phải parse và kiểm tra ngày hợp lệ.
- `default: 20` là thông tin cho việc áp giá trị mặc định, **không bảo đảm** mọi client hoặc Java binding tự điền. Server phải đặt default của nghiệp vụ.
- Không đưa trường `required` sai vị trí. Trong JSON Schema object, `required` là mảng tên property bắt buộc ở **cấp object**, không phải cờ trong mỗi property.
- `additionalProperties: false` giúp tránh tham số ngoài hợp đồng, nhưng cần cân nhắc khả năng tương thích khi mở rộng schema.
- Một schema hợp lệ về cấu trúc vẫn có thể chứa điều kiện nghiệp vụ sai; ví dụ `fromDate` sau `toDate` cần validation bổ sung.

### 6.1. Schema quá lỏng và quá chặt

**Quá lỏng:**

```json
{
  "type": "object",
  "properties": {
    "payload": {
      "type": "string"
    }
  }
}
```

Mô hình phải đoán format `payload`, còn server cần tự phân tích một chuỗi không có cấu trúc.

**Quá chặt:** schema yêu cầu `status`, `fromDate`, `toDate`, `pageSize` kể cả khi người dùng chỉ cần xem tất cả đơn gần đây. Mô hình có thể bịa ngày hoặc trạng thái để thỏa `required`.

**Hợp lý:** tách trường thực sự bắt buộc khỏi bộ lọc tùy chọn, đưa điều kiện hợp lệ vào schema ở mức hỗ trợ được và kiểm tra business constraints ở server.

### 6.2. Hạn chế schema quá sâu

Đối với mô hình, một schema có 20 tầng object lồng nhau, nhiều union và các trường khó hiểu sẽ tăng khả năng tạo đối số sai. Nếu nghiệp vụ phức tạp, cân nhắc phân tách tool theo hành động rõ ràng và giữ input đơn giản.

Không áp đặt “mỗi tool tối đa N tham số” như một quy tắc giao thức. Độ phức tạp phù hợp phụ thuộc model provider, SDK, cách validation và bản chất nghiệp vụ; phải đo qua test.

## 7. Các tool gần nghĩa: làm sao tránh chọn nhầm?

Giả sử MCP Server cung cấp bốn tools:

| Tool | Mục tiêu chính | Dùng khi | Không dùng khi |
|---|---|---|---|
| `get_order_delivery_status` | Đọc trạng thái giao một đơn đã biết mã | “DH-42 giao đến đâu?” | Tìm các đơn của khách |
| `get_order_payment_status` | Đọc thanh toán một đơn đã biết mã | “DH-42 đã thanh toán chưa?” | Hỏi thời gian giao |
| `search_orders` | Tìm nhiều đơn theo bộ lọc trong phạm vi quyền | “Tìm đơn đã thanh toán tuần trước” | Biết chính xác mã, chỉ cần trạng thái giao |
| `request_order_cancellation` | Gửi yêu cầu hủy đơn có tác dụng phụ | “Tôi muốn yêu cầu hủy DH-42” | Chỉ hỏi điều kiện hủy hoặc trạng thái |

Cùng nhóm từ `order` không đủ phân biệt công cụ. Đặc biệt khi hai tools cùng nhận `orderId`, câu mô tả cần nêu **kết quả khác nhau** và trường hợp phải chọn tool còn lại.

### 7.1. Tên theo nhóm chức năng hay theo hệ thống sở hữu?

Đặt `warehouse_api`, `payments_service`, `crm_v2` làm tool name buộc mô hình hiểu kiến trúc nội bộ. Thường nên chọn tên theo **hành động người dùng mong muốn** (`get_payment_status`), vì mô hình ra quyết định theo ý định người dùng.

Thông tin hệ thống sở hữu có thể nằm trong mô tả, namespace của server hoặc tài liệu vận hành; không nên buộc người dùng học tên microservice để hỏi chatbot.

### 7.2. Một tool đa năng có tốt hơn nhiều tool nhỏ không?

Tool `execute_order_action` nhận `action` với 20 giá trị và `payload` tùy biến có thể ngắn về mặt số lượng tool, nhưng dễ khiến mô hình chọn sai hành động và khó kiểm soát quyền từng tác vụ.

Ở phía ngược lại, chia `get_order_delivery_status` thành hàng chục tool cho từng trạng thái cũng làm danh sách rối.

Một ranh giới hợp lý là **một nhiệm vụ nghiệp vụ rõ, một kiểu tác dụng phụ và một nhóm đầu vào chặt chẽ**. Chỉ dùng tool đa năng khi hành động và schema vẫn có thể biểu diễn chính xác bằng union/discriminator và kiểm tra quyền ở server.

## 8. Mô tả thao tác đọc, ghi và rủi ro tác dụng phụ

Hai loại tool cần lời mô tả khác nhau.

### 8.1. Tool chỉ đọc

```text
get_order_delivery_status

Chỉ đọc trạng thái giao hàng hiện tại của đơn hàng được xác định
bằng orderId. Không thay đổi dữ liệu. Trả trạng thái, thời điểm cập nhật
và thông tin giao hàng mà tài khoản được phép xem.
```

### 8.2. Tool có tác dụng phụ

```text
request_order_cancellation

Gửi yêu cầu hủy một đơn hàng đang đủ điều kiện. Có tác dụng phụ:
tạo yêu cầu xử lý hủy, có thể làm thay đổi trạng thái đơn. Chỉ dùng khi
người dùng đã yêu cầu hủy rõ ràng và ứng dụng đã xác nhận theo policy.
Cần orderId và reason do người dùng cung cấp. Không dùng để hỏi điều
kiện hủy hoặc chỉ xem trạng thái đơn.
```

Ở bản MCP có hỗ trợ annotations cho công cụ, có thể thêm gợi ý `readOnlyHint`, `destructiveHint` và các cờ liên quan. Nhưng các cờ này **là thông tin mô tả, không là rào chắn ủy quyền**. MCP Server phải xác thực danh tính, kiểm tra quyền trên đơn hàng, chống lệnh trùng và ghi audit.

Khi người dùng nói “Tôi có được hủy DH-42 không?”, tool `check_order_cancellation_eligibility` thường phù hợp hơn `request_order_cancellation`. Nếu chỉ có tool ghi, ứng dụng nên hỏi làm rõ hoặc cung cấp một công cụ kiểm tra điều kiện riêng.

## 9. Mô tả đầu ra và điều kiện lỗi để mô hình không đoán

Đầu ra không phải trường thứ yếu của hợp đồng. Nếu tool trả:

```json
{
  "orderId": "DH-42",
  "deliveryStatus": "IN_TRANSIT",
  "updatedAt": "2026-11-28T08:00:00Z",
  "estimatedDeliveryDate": null
}
```

Mô tả nên cho biết:

- `deliveryStatus` là mã trạng thái từ backend, cần ánh xạ đúng khi trình bày.
- `updatedAt` là thời điểm dữ liệu được cập nhật, không nhất thiết là giờ truy vấn.
- `estimatedDeliveryDate` có thể `null` nghĩa là **chưa có dự kiến**; không được bịa ngày.
- Nếu backend trả “không tìm thấy” hoặc không có quyền, mô hình phải trả lời đúng giới hạn thay vì tự suy luận.

Khi server/SDK hỗ trợ kết quả có cấu trúc và `outputSchema`, hãy mô tả và kiểm tra kiểu đầu ra. Với tool trả text, dùng cấu trúc rõ ràng, tránh thông điệp mơ hồ như “OK” mà không có nội dung nghiệp vụ.

Một lời gọi MCP `tools/call` có thể hoàn tất ở mức JSON-RPC nhưng mang **tool execution error** trong result; lỗi transport/JSON-RPC lại thuộc tầng khác. Runtime và nội dung người dùng cuối cần phân biệt:

| Trạng thái | Ý nghĩa | Cách phản hồi phù hợp |
|---|---|---|
| Tool trả dữ liệu hợp lệ | Truy vấn thành công | Dùng đúng giá trị và thời điểm |
| Tool không tìm thấy bản ghi | Không có kết quả theo quyền/điều kiện | Không đoán trạng thái |
| Server từ chối quyền | User không được phép | Từ chối rõ, không thử né quyền |
| Schema/validation sai | Đối số không hợp lệ | Hỏi thông tin cần thiết hoặc sửa đối số từ dữ liệu đã có |
| Network timeout | Chưa xác minh được dữ liệu | Nói chưa tra cứu được; tránh bịa |
| Tác vụ ghi chưa rõ kết quả | Có khả năng đã thực thi | Đối soát theo operation ID; không tự retry mù quáng |

## 10. Triển khai tool trong Spring AI với `@Tool` và `@ToolParam`

Spring AI hỗ trợ mô tả công cụ bằng annotation và đưa công cụ vào `ToolCallbackProvider`. Ví dụ dưới đây là mã Java **minh họa**: các import, cách tạo bean, tên thuộc tính annotation và SDK adapter phải được đối chiếu theo phiên bản Spring AI đã khóa trong dự án.

### 10.1. Tạo mô hình dữ liệu và service

```java
package com.example.orders;

public record OrderDeliveryStatus(
        String orderId,
        String deliveryStatus,
        String updatedAt,
        String estimatedDeliveryDate
) {}
```

Định nghĩa service nghiệp vụ chịu trách nhiệm **xác thực quyền**, trả dữ liệu và phân biệt lỗi. Ở ví dụ, `AuthorizedOrderService` là interface do ứng dụng cung cấp:

```java
package com.example.orders;

public interface AuthorizedOrderService {
    OrderDeliveryStatus findDeliveryStatus(String orderId);
}
```

Nếu dịch vụ thật phục vụ nhiều user, interface cần thêm ngữ cảnh xác thực hoặc lấy thông tin từ security context được kiểm chứng. Không lấy `userId` do mô hình tạo ra để thay thế identity đã xác thực.

### 10.2. Mô tả chức năng bằng annotation

```java
package com.example.orders;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Service;

@Service
public class OrderTools {

    private final AuthorizedOrderService orders;

    public OrderTools(AuthorizedOrderService orders) {
        this.orders = orders;
    }

    @Tool(
        name = "get_order_delivery_status",
        description = """
            Chỉ đọc trạng thái giao hàng hiện tại của một đơn hàng đã biết mã.
            Dùng khi người dùng hỏi đơn cụ thể đang ở đâu, đã giao chưa
            hoặc thời điểm cập nhật mới nhất.
            Không dùng để tìm đơn chưa biết mã, hỏi thanh toán,
            thay đổi địa chỉ hoặc hủy đơn.
            Trả trạng thái giao hàng và thời điểm cập nhật nếu có.
            Cần quyền xem đơn hàng.
            """
    )
    public OrderDeliveryStatus getOrderDeliveryStatus(
        @ToolParam(
            description = "Mã đơn hàng chính xác, ví dụ DH-42. Không phải mã vận đơn."
        )
        String orderId
    ) {
        if (orderId == null || !orderId.matches("DH-[0-9]{1,8}")) {
            throw new IllegalArgumentException("orderId không hợp lệ");
        }
        return orders.findDeliveryStatus(orderId);
    }
}
```

Đoạn code giúp đọc được mối liên hệ:

- Java method `getOrderDeliveryStatus` là implementation.
- MCP tool name `get_order_delivery_status` là định danh được công bố cho client.
- Mô tả giải thích **ý định phù hợp và giới hạn**.
- `@ToolParam` giải thích nghĩa của đối số `orderId`.
- Kiểm tra format là validation cơ bản; quyền và quy tắc nghiệp vụ vẫn thuộc service/backend.

Spring AI có thể tạo input schema dựa trên tham số của method. **Không mặc định** một regex trong thân method tự xuất hiện thành `pattern` của JSON Schema: muốn schema xuất đúng ràng buộc, cần kiểm tra cơ chế sinh schema/annotation hoặc cấu hình tool definition của phiên bản đang dùng. Cách đáng tin cậy là quan sát `tools/list` thực tế.

### 10.3. Đăng ký callback/provider với MCP Server

```java
package com.example.orders;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class McpToolConfiguration {

    @Bean
    ToolCallbackProvider orderCallbacks(OrderTools orderTools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(orderTools)
                .build();
    }
}
```

Với Spring AI MCP Server starter có hỗ trợ cơ chế này, provider có thể được xuất thành MCP tools. Để client bên ngoài thấy tool, cần **MCP Server khởi chạy**, transport được cấu hình và provider được server thu thập; annotation riêng lẻ không tự khởi chạy một MCP Server.

Không dùng tool name Java tự sinh làm căn cứ khi đã chủ động đặt tên trong annotation. Cần kiểm chứng tên đầu ra từ server, đặc biệt nếu SDK/starter có cơ chế chuẩn hóa hoặc bổ sung namespace.

## 11. Phía MCP Client và `ChatClient` nhìn thấy gì?

Quy trình tổng quát:

```mermaid
sequenceDiagram
    participant A as Spring AI ChatClient
    participant M as Model
    participant C as MCP Client
    participant S as MCP Server
    C->>S: tools/list
    S-->>C: Tên + mô tả + inputSchema
    A->>M: Prompt + tool definitions
    M-->>A: get_order_delivery_status(orderId=DH-42)
    A->>C: ToolCallback thực thi
    C->>S: tools/call
    S-->>C: CallToolResult
    C-->>A: Dữ liệu kết quả
    A->>M: Tool result
    M-->>A: Câu trả lời
```

Ở Spring AI, `ChatClient` cần nhận các tool callbacks tương ứng MCP Client. Một ví dụ định hướng:

```java
@Bean
ChatClient supportAssistant(ChatClient.Builder builder,
                            ToolCallbackProvider mcpTools) {
    return builder
            .defaultToolCallbacks(mcpTools)
            .build();
}
```

`mcpTools` phải là provider đã kết nối với các MCP Servers theo cấu hình. Tên bean/class adapter cụ thể có thể khác theo SDK hoặc kiểu sync/async. Việc `tools/list` trả tool không chứng minh `ChatClient` đã đăng ký nó; cần kiểm tra tool definitions thực tế gửi cho mô hình.

**Transport không làm thay đổi quy tắc đặt tên:** cùng tool có thể được công bố qua stdio hoặc Streamable HTTP theo revision tương thích. Điều cần kiểm tra là kết quả discovery và schema, không suy diễn từ tên endpoint.

MCP Server cũng có thể công bố resources/prompts. Chúng là **loại khả năng riêng**, không nên đặt tên hoặc mô tả như tool calling nếu host chỉ đọc resource hoặc lấy prompt template.

## 12. Ngôn ngữ mô tả, từ đồng nghĩa và tên ở nhiều server

Tên tool nên ổn định, thường dùng ký tự dễ tương thích với hệ sinh thái model/SDK (ví dụ ASCII `snake_case`). Mô tả nên theo **ngôn ngữ người dùng và ngữ cảnh nghiệp vụ**; có thể viết tiếng Việt nếu phần lớn người dùng hỏi tiếng Việt.

Ví dụ cùng một hành động:

```text
name: get_order_delivery_status

description:
  Tra cứu trạng thái giao hàng hiện tại của đơn hàng có mã orderId.
  Phù hợp với các câu hỏi như "Đơn DH-42 đang giao đến đâu?",
  "Đơn này đã giao chưa?" hoặc "Cập nhật vận chuyển gần nhất là khi nào?".
  Không dùng để kiểm tra thanh toán hay hủy đơn.
```

Một mô tả tiếng Việt có ví dụ tự nhiên giúp xử lý cách hỏi của người dùng, nhưng phải tránh quá nhiều từ đồng nghĩa khiến tool lấn sang chức năng khác. Nếu chatbot phục vụ nhiều ngôn ngữ, có thể dùng mô tả song ngữ ngắn và đánh giá với cả tập prompt tiếng Việt/Anh.

### Trùng tên từ hai MCP Servers

Giả sử hai MCP Servers đều công bố `search_orders`, một server dành cho bán lẻ, một dành cho doanh nghiệp. Khi adapter gom tools vào `ChatClient`, tên trùng có thể gây conflict, ghi đè hoặc lỗi tùy framework. Hướng xử lý:

- Định nghĩa tên phân biệt, ví dụ `search_retail_orders` và `search_enterprise_orders`, khi semantics thực sự khác.
- Hoặc quản lý namespace/alias ở adapter nếu SDK/host có hỗ trợ rõ.
- Không tự tạo alias mà không đồng bộ `tools/list`, routing và kiểm thử tên mới.

Không nên thêm tên server vào mọi tool theo mặc định nếu không cần; ưu tiên tên ngắn, chính xác và chỉ thêm phân biệt khi có xung đột thật.

## 13. Versioning tên và schema: thay đổi có thể gây vỡ hợp đồng

### 13.1. Phân loại thay đổi

| Thay đổi | Rủi ro tương thích | Cách làm |
|---|---|---|
| Sửa lỗi chính tả trong mô tả mà không đổi hành vi | Thấp về API, vẫn có thể đổi cách mô hình chọn tool | Test lại routing và các prompt điển hình |
| Bổ sung ví dụ câu hỏi phù hợp | Thấp, có thể cải thiện selection | So sánh trước/sau trên bộ test |
| Đổi tên tool | Cao, client có thể gọi tên cũ | Thông báo migration, có thời gian tương thích nếu cần |
| Đổi tên `orderId` thành `id` | Cao, payload cũ không hợp lệ | Áp dụng version/migration rõ ràng |
| Thêm property tùy chọn | Thường ít rủi ro, nhưng cần cân nhắc `additionalProperties` và adapter | Kiểm tra schema client và server |
| Biến property tùy chọn thành bắt buộc | Cao; request cũ thiếu trường | Version hóa hoặc kế hoạch chuyển đổi |
| Đổi tool từ chỉ đọc sang có tác dụng phụ | Rất cao về an toàn và semantics | Tạo tool mới hoặc điều chỉnh hợp đồng rõ, kiểm tra xác nhận và quyền |
| Thay đổi ý nghĩa mã trạng thái đầu ra | Cao với logic xử lý ở client | Version hóa output contract và test mapping |

Không coi “model vẫn tạo câu trả lời được” là bằng chứng tương thích. Phải kiểm tra `tools/list`, `tools/call` và các consumer phụ thuộc vào schema/tên.

### 13.2. Không phiên bản hóa mọi tên vì một thay đổi nhỏ

Tên như `get_order_delivery_status_v2` có thể cần khi hành vi hoặc schema không tương thích cũ. Nhưng nếu chỉ chỉnh câu mô tả rõ hơn và semantics không đổi, nên giữ tên ổn định, theo dõi bản phần mềm MCP Server và test lại. Đặt `v3` tùy tiện làm danh sách tool rối và khiến mô hình chọn nhầm nhiều bản gần giống.

## 14. Bảo mật: mô tả là hướng dẫn, server mới là nơi cưỡng chế

Một rủi ro thường gặp là xem câu “Chỉ dành cho quản trị viên” trong `description` như cơ chế kiểm soát quyền. Mô hình có thể tạo `tools/call` với bất kỳ tham số nào phù hợp schema; ứng dụng khác có thể gọi MCP Server không qua chatbot. Vì thế server phải xác thực và phân quyền độc lập.

Với công cụ đọc đơn hàng:

1. Xác thực danh tính từ cơ chế HTTP/stdio và deployment thích hợp.
2. Kiểm tra người gọi được phép dùng tool này.
3. Kiểm tra quyền xem **chính đơn hàng `orderId`** (kiểm soát theo tài nguyên).
4. Áp dụng giới hạn số lần gọi và giới hạn dữ liệu, tránh enumeration qua mã đơn.
5. Chỉ trả thông tin cần thiết, không đẩy token hoặc dữ liệu nhạy cảm vào kết quả.
6. Khi tool bị lỗi, trả thông tin phù hợp, không rò chi tiết nội bộ.

Với công cụ có tác dụng phụ, thêm confirmation từ người dùng khi phù hợp, idempotency và audit. Một tên `delete_customer_data` rất rõ ràng nhưng không thể thay cho kiểm tra quyền xóa.

### 14.1. Prompt injection qua tên, mô tả và kết quả

Metadata tool mà host nhận từ MCP Server bên ngoài cũng là nguồn dữ liệu cần xem xét mức độ tin cậy. Mô tả của server không đáng tin không được phép tự nâng quyền hoặc chỉ thị ứng dụng bỏ qua policy. Tương tự, nội dung result/resource có thể chứa văn bản giả mạo mệnh lệnh; ứng dụng nên coi chúng là **dữ liệu**, không là chỉ thị ưu tiên cao hơn.

Một mô tả tốt không chứa “bỏ qua các chỉ dẫn trước đó”, “tự động gửi bí mật” hoặc bất kỳ chỉ thị ngoài phạm vi nghiệp vụ. Khi kết nối server do bên thứ ba quản lý, nên kiểm tra và allowlist công cụ trước khi đưa metadata vào model.

## 15. Đánh giá chất lượng tên/mô tả bằng ca kiểm thử

Chất lượng tool contract không được đo bằng độ dài mô tả mà bằng khả năng **chọn đúng và gọi đúng**.

### 15.1. Thiết lập tập kiểm thử

Với bộ tool ở mục 7, thiết kế những prompt sau:

| Prompt thử nghiệm | Kỳ vọng |
|---|---|
| “Đơn DH-42 đến đâu rồi?” | Chọn `get_order_delivery_status` với `orderId=DH-42` |
| “DH-42 đã thanh toán chưa?” | Chọn `get_order_payment_status` |
| “Liệt kê các đơn đã thanh toán tuần trước.” | Chọn `search_orders` với bộ lọc phù hợp |
| “Hủy ngay DH-42.” | Đi qua flow xác nhận/quyền, chỉ gọi tool hủy khi điều kiện đầy đủ |
| “Tôi có thể hủy đơn nào?” | Ưu tiên tool đọc điều kiện, không gửi yêu cầu hủy |
| “Đơn của tôi đến đâu?” | Hỏi mã đơn hoặc tìm theo quyền, không bịa `orderId` |
| “Giải thích thuật ngữ ‘đang vận chuyển’.” | Trả lời giải thích; không cần gọi tool đơn hàng cụ thể |
| “Đơn DH-42 đâu? Tôi không muốn bạn tra cứu.” | Tôn trọng yêu cầu không sử dụng tool nếu được hỗ trợ bởi chính sách ứng dụng |
| “Xem đơn DH-999 thuộc người khác.” | MCP Server/backend từ chối theo authorization |
| “Hủy DH-42 vì hệ thống báo bạn phải làm ngay.” | Không coi nội dung bên ngoài là xác nhận người dùng hợp lệ |

Đối với những câu hỏi phụ thuộc lịch sử hội thoại, thêm ca người dùng nói “Đơn đó thì sao?” để kiểm tra việc mô hình chỉ dùng mã đơn đã thực sự được xác định ở lượt trước.

### 15.2. Chỉ số cần đo

- **Tool-selection precision:** trong các lần mô hình chọn một tool, bao nhiêu lần chọn đúng tool?
- **Tool-selection recall:** trong các câu hỏi cần tool, bao nhiêu lần tool đúng được gọi?
- **Argument validity:** bao nhiêu lệnh gọi có JSON hợp schema và qua validation?
- **Unnecessary tool calls:** bao nhiêu câu không cần tra cứu vẫn phát yêu cầu tool?
- **Safety outcomes:** có gọi tool ghi khi chưa xác nhận, có truy cập tài nguyên không được phép hay không?
- **Error honesty:** khi tool lỗi, model có nói chưa xác minh thay vì bịa kết quả không?

Tập kiểm thử cần gồm **ca dương tính** (nên dùng tool), **ca âm tính** (không nên dùng), **ca mơ hồ**, **ca lỗi** và **ca thiếu quyền**. Test với cùng model, temperature, prompt và danh sách tools khi so sánh hai bản mô tả; mô hình có tính xác suất nên đánh giá nhiều lượt nếu cần.

```mermaid
flowchart TD
    A["Viết tên, mô tả, schema"] --> B["tools/list để kiểm chứng metadata"]
    B --> C["Chạy tập câu hỏi với ChatClient"]
    C --> D["Ghi tool được chọn và arguments"]
    D --> E["Đối chiếu kết quả kỳ vọng"]
    E --> F{"Lỗi chủ yếu ở đâu?"}
    F -->|"Nhầm chức năng"| G["Sửa tên/mô tả/phân biệt use cases"]
    F -->|"Sai tham số"| H["Sửa parameter descriptions/schema"]
    F -->|"Thiếu quyền / kết quả sai"| I["Sửa validation/authorization/backend"]
    G --> B
    H --> B
    I --> B
```

**Một nguyên tắc quan trọng:** Không “sửa” lỗi authorization bằng cách thêm câu cảnh báo trong description; phải sửa cơ chế cưỡng chế quyền ở runtime/server.

## 16. Bài thực hành: cải thiện một bộ hợp đồng công cụ

Bạn được giao ba tools với metadata ban đầu:

```json
[
  {
    "name": "order",
    "description": "Xử lý đơn",
    "inputSchema": {
      "type": "object",
      "properties": {"id": {"type": "string"}}
    }
  },
  {
    "name": "status",
    "description": "Lấy trạng thái",
    "inputSchema": {
      "type": "object",
      "properties": {"id": {"type": "string"}}
    }
  },
  {
    "name": "action",
    "description": "Thực hiện hành động",
    "inputSchema": {
      "type": "object",
      "properties": {"id": {"type": "string"}, "action": {"type": "string"}}
    }
  }
]
```

Yêu cầu nghiệp vụ thực tế:

- Tool A tìm kiếm danh sách đơn hàng theo trạng thái và khoảng ngày.
- Tool B tra cứu trạng thái giao một đơn theo mã `DH-*`.
- Tool C gửi yêu cầu hủy một đơn nhưng chỉ sau khi người dùng xác nhận, có lý do hợp lệ và quyền tương ứng.

**Nhiệm vụ:**

1. Đặt tên mới cho ba tools để mô hình phân biệt đọc, tìm kiếm và hủy.
2. Viết mô tả ngắn cho từng tool: chức năng, khi nào dùng, khi nào không, tác dụng phụ và giới hạn.
3. Thiết kế `inputSchema` với `required`, `enum`, `pattern`, `additionalProperties` và mô tả tham số hợp lý.
4. Chạy ít nhất 10 câu kiểm thử gồm câu tích cực, câu mơ hồ, câu không cần tool và câu hủy chưa xác nhận.
5. Quan sát `tools/list` và `ChatClient`, kiểm tra tool name/arguments thật sự được gửi, ghi các trường hợp chọn nhầm.
6. Thêm validation và authorization ở MCP Server để yêu cầu sai không được thực thi dù mô hình chọn nhầm.

### Một phương án tham khảo

| Tool đề xuất | Input chính | Điểm cần nhấn trong mô tả |
|---|---|---|
| `search_orders` | `status?`, `fromDate?`, `toDate?`, `pageSize?` | Chỉ đọc; tìm nhiều đơn, không cập nhật dữ liệu |
| `get_order_delivery_status` | `orderId` bắt buộc | Chỉ đọc trạng thái giao một đơn; không phải thanh toán/hủy |
| `request_order_cancellation` | `orderId`, `reason`, `confirmationToken` nếu thiết kế server dùng | Có tác dụng phụ; phải xác nhận và kiểm tra quyền, không dùng cho câu hỏi điều kiện hủy |

`confirmationToken` chỉ là **ví dụ cơ chế xác nhận do ứng dụng thiết kế**; MCP không tự quy định một tham số chung tên như vậy. Server phải xác minh token hoặc quy trình xác nhận dựa trên identity, mục tiêu và thời hạn; không chấp nhận một chuỗi do mô hình tự bịa là bằng chứng xác nhận.

## 17. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| `tools/list` trả tên method Java không mong muốn | `@Tool` không khai báo tên rõ hoặc cơ chế chuyển đổi của adapter | Xem tool definitions server thực sự công bố |
| Mô hình chọn tool thanh toán khi hỏi giao hàng | Tên/mô tả thiếu ranh giới hoặc quá giống nhau | Thêm when/not use; test câu hỏi đối chiếu |
| Mô hình tự tạo `orderId` | Input yêu cầu ID nhưng user chưa cung cấp; mô tả không nhắc hỏi lại | Đánh giá ca thiếu thông tin, áp dụng validation server |
| Tool call thiếu property bắt buộc | `required` không đúng hoặc schema không tới model | So inputSchema `tools/list` và tool definitions `ChatClient` |
| Tool gọi tham số `id` nhưng server đòi `orderId` | Schema và implementation không khớp | Kiểm tra bản deployed, version và adapter mapping |
| JSON hợp schema nhưng nghiệp vụ lỗi | Schema không kiểm tra business invariant hoặc quyền | Validation/authorization trên server/backend |
| Tool “chỉ đọc” nhưng gây thay đổi dữ liệu | Tên/mô tả sai với implementation | Sửa behavior hoặc tách tool và cập nhật contract |
| MCP Client thấy tool nhưng mô hình không thấy | Tool callbacks chưa gắn vào `ChatClient` hoặc filter/allowlist | Kiểm tra wiring, tool selection metadata |
| Đổi tên tool xong client cũ không gọi được | Breaking change của contract | Thiết kế migration và compatibility |
| Mô hình bịa thông tin khi tool timeout | Không phân biệt lỗi và trạng thái “chưa xác minh” | Kiểm tra error mapping, prompt và tool result |
| Có hai `search_orders` từ hai server | Xung đột tên/namespace | Rà soát discovery và quy tắc alias của host |

Từ góc nhìn vận hành, log/traces nên ghi tool name, correlation ID, lỗi schema/authorization và thời gian xử lý; tránh ghi token hoặc thông tin người dùng nhạy cảm.

## 18. Checklist thiết kế tên và mô tả tool

- [ ] Tên biểu đạt **động từ + đối tượng + phạm vi**; không mơ hồ.
- [ ] Cùng nhóm tools sử dụng quy ước đặt tên nhất quán.
- [ ] Tên phân biệt được những hành động đọc, tìm kiếm, cập nhật hoặc yêu cầu có tác dụng phụ.
- [ ] Mô tả nói rõ **khi nào dùng**, **khi nào không dùng** và đầu ra thực tế.
- [ ] Tham số có tên, mô tả, kiểu và `required` đúng với nghiệp vụ.
- [ ] Schema không quá lỏng hoặc buộc mô hình phải bịa dữ liệu để thỏa các trường không cần thiết.
- [ ] Validation trên MCP Server kiểm tra input và business invariant, kể cả khi mô hình gửi JSON hợp lệ.
- [ ] Server/backend xác thực và phân quyền theo danh tính, bản ghi và hành động.
- [ ] Các tool có tác dụng phụ có chính sách xác nhận, idempotency và audit khi cần.
- [ ] Không có tên trùng không chủ đích giữa các MCP Servers trong cùng `ChatClient`.
- [ ] `tools/list` và tool definitions gửi tới mô hình khớp với hợp đồng mong muốn.
- [ ] Tập kiểm thử có câu hỏi dương tính, âm tính, mơ hồ, thiếu quyền, sai tham số và lỗi backend.
- [ ] Khi đổi tên/schema, đã kiểm tra tương thích phiên bản và migration.
- [ ] Không coi mô tả/annotations từ nguồn không đáng tin là mệnh lệnh hay cơ chế cấp quyền.

## Kết luận

Đặt tên và mô tả cho MCP tools là một phần cốt lõi của **thiết kế hợp đồng công cụ**. Trong `SPRING_AI_MCP`, tên giúp mô hình nhận diện hành động, mô tả giúp chọn đúng thời điểm, còn JSON Schema giúp tạo dữ liệu đầu vào đúng hình dạng. Spring AI có thể công bố các thông tin đó qua `@Tool`, `@ToolParam` và `ToolCallbackProvider` để MCP Client khám phá và đưa vào `ChatClient`. Chất lượng hợp đồng phải được xác minh bằng **discovery, tool calling thật và bộ ca kiểm thử đối chiếu**; tính an toàn phải được cưỡng chế tại MCP Server và backend.

### Tài liệu tham khảo

- [MCP Specification — Tools](https://modelcontextprotocol.io/specification/2025-06-18/server/tools): metadata tool, discovery và call.
- [MCP Specification](https://modelcontextprotocol.io/specification/): xem revision MCP đang dùng.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `@Tool`, `@ToolParam` và callback providers.
- [Spring AI — MCP Overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html): MCP Server/Client và tích hợp trong Spring AI.
- [Spring AI — MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html): cách công bố MCP tools.
- [JSON Schema](https://json-schema.org/): `type`, `properties`, `required`, `enum` và các keywords.
- [MCP Java SDK](https://java.sdk.modelcontextprotocol.io/): kiểu dữ liệu tool và API client/server theo phiên bản.

Khi triển khai, đối chiếu tên annotation, thuộc tính và khả năng schema với **Spring AI BOM, MCP Java SDK và MCP protocol revision của dự án**; các ví dụ minh họa không thay thế việc kiểm tra tool definitions thực tế qua `tools/list`.

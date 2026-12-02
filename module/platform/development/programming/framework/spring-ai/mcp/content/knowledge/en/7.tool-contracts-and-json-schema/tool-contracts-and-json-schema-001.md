# Chọn ranh giới nghiệp vụ và độ hạt phù hợp cho từng tool

## Bối cảnh và mục tiêu

Khi xây dựng ứng dụng AI với **Spring AI MCP**, câu hỏi đầu tiên không phải là “đánh dấu bao nhiêu phương thức bằng `@Tool`?”, mà là **nên trao cho mô hình những năng lực nghiệp vụ nào, ở mức chi tiết nào và với giới hạn ra sao**. Một MCP Server có thể công bố hàng chục tools, nhưng nếu chúng quá nhỏ, chồng chéo hoặc quá nhiều quyền, mô hình dễ gọi sai thứ tự, truyền sai tham số hoặc thực hiện hành động ngoài ý định của người dùng.

Chương **Thiết kế hợp đồng công cụ và JSON Schema** đặt vấn đề từ góc độ *hợp đồng công khai*: tên tool, mục đích, đầu vào, đầu ra, rủi ro, quyền và lỗi đều là phần người dùng của MCP Server phải hiểu. Bài này tập trung vào việc **chọn ranh giới nghiệp vụ và độ hạt (granularity) phù hợp cho từng tool** trước khi viết schema hoặc gắn tool vào `ChatClient`.

Sau bài học, bạn có thể:

1. Phân biệt **năng lực nghiệp vụ**, **API nội bộ**, **MCP tool**, **resource** và **prompt**.
2. Nhận diện một tool quá nhỏ, quá rộng hoặc gộp những hành động không tương thích về quyền/rủi ro.
3. Đặt ranh giới theo ý định người dùng, tính nhất quán, quyền truy cập, transaction và khả năng kiểm thử.
4. Thiết kế `inputSchema`/đầu ra có cấu trúc để model chọn đúng tool và cung cấp arguments hợp lệ.
5. Triển khai ví dụ Spring AI MCP Server, kết nối với MCP Client/ChatClient và kiểm tra các tình huống lỗi.
6. Dùng số liệu lỗi, số lượt gọi và rủi ro để điều chỉnh độ hạt mà không làm hỏng tương thích của client.

> **Giới hạn phiên bản:** Những thành phần chuẩn cốt lõi được minh họa bằng `tools/list`, `tools/call`, `inputSchema` và content kết quả. Các trường bổ sung như `outputSchema`, `structuredContent` hoặc annotations/hints phụ thuộc phiên bản đặc tả và MCP Java SDK; cần đối chiếu **protocolVersion** cùng phiên bản Spring AI đang chạy trước khi áp dụng. API chú giải Java bên dưới là kiểu tích hợp Spring AI phổ biến, có thể cần điều chỉnh theo bản starter thực tế.

## 1. Ranh giới tool là ranh giới năng lực, không phải một method bất kỳ

Một **MCP tool** là một hành động hoặc truy vấn được server công bố để client có thể khám phá rồi gọi bằng tên và arguments. Ở ứng dụng Spring AI, tool thường được ánh xạ tới method Java hoặc một handler được đăng ký qua `ToolCallbackProvider`, nhưng **method Java không tự định nghĩa ranh giới nghiệp vụ tốt**.

Ví dụ hệ thống hỗ trợ đơn hàng có các method nội bộ:

~~~text
OrderRepository.findById(orderId)
OrderRepository.findLines(orderId)
ShipmentClient.getTrackingNumber(orderId)
ShipmentClient.getCarrierStatus(trackingNumber)
PaymentService.calculateRefund(orderId)
RefundService.createRefund(orderId, amount)
AuditService.recordAction(actor, action)
~~~

Không nhất thiết biến cả bảy method thành bảy MCP tools. Với yêu cầu “Đơn hàng của tôi đang ở đâu?”, mô hình chỉ cần một năng lực **`get_order_status`** đủ trả trạng thái và thông tin vận chuyển được phép xem. Việc gọi repository, tracking API và ghi audit là *chi tiết triển khai ở server*.

~~~mermaid
flowchart TD
    User["Người dùng: Đơn ORD-1024 đang ở đâu?"] --> Model["ChatClient + model"]
    Model --> Tool["MCP tool: get_order_status"]
    Tool --> Policy["Kiểm danh tính / quyền xem đơn"]
    Policy --> Order["OrderService"]
    Order --> Repo["OrderRepository"]
    Order --> Ship["ShipmentClient"]
    Order --> Result["Kết quả trạng thái ổn định"]
    Result --> Model
~~~

Nếu công bố cả `findById`, `findLines`, `getTrackingNumber` và `getCarrierStatus`, mô hình phải suy ra chuỗi xử lý, giữ trạng thái trung gian và tự lắp ghép thông tin. Ngoài việc tăng số lần gọi, cách này có thể vô tình để lộ dữ liệu hoặc mở khóa những đường truy vấn mà người dùng cuối không cần.

**Câu hỏi quyết định:** “Người dùng hoặc quy trình AI đang muốn hoàn tất *một việc nghiệp vụ có ý nghĩa* nào?” Nếu khó trả lời bằng một câu, ranh giới tool có thể chưa rõ.

## 2. Phân biệt tool với resource và prompt

MCP hỗ trợ nhiều nhóm khả năng có vai trò khác nhau. Không nên ép tất cả thành tools chỉ vì Spring AI có annotation `@Tool`.

| Thành phần | Khi nào phù hợp | Ví dụ |
| --- | --- | --- |
| **Tool** | Cần thực hiện truy vấn/hành động có arguments và kết quả gắn với request | `get_order_status(orderId)`, `create_return_request(orderId, itemIds, reason)` |
| **Resource** | Cung cấp nội dung có thể định danh/đọc theo URI, thường là tư liệu hoặc dữ liệu mà client chủ động lấy | `policy://returns/current`, `docs://products/shipping` (URI minh họa) |
| **Prompt** | Cung cấp mẫu hướng dẫn/tương tác có tham số cho client hoặc người dùng | `summarize_support_case`, `draft_return_explanation` |
| **Logic nội bộ** | Bước triển khai không có giá trị để model chọn độc lập | `OrderRepository.findById`, `AuditService.recordAction` |

Một câu hỏi về “chính sách trả hàng hiện hành” có thể được phục vụ bằng resource tài liệu có nguồn rõ; một yêu cầu “kiểm tra đơn ORD-1024 có đủ điều kiện trả không” phù hợp với tool cần áp chính sách lên đơn hàng cụ thể. Một mẫu lời giải thích hoặc prompt chuẩn bị câu trả lời không tự thay được quyền gọi tool.

Ranh giới này giúp MCP Server dễ khám phá, còn MCP Client và `ChatClient` chỉ đưa vào model những hành động thực sự cần thiết.

## 3. Hiểu độ hạt của tool

**Độ hạt** mô tả lượng công việc mà một lần gọi tool bao phủ. Có ba mức thường gặp:

| Mức | Ví dụ | Ưu điểm | Vấn đề |
| --- | --- | --- | --- |
| **Quá nhỏ** | `fetch_order_row`, `fetch_shipment_row`, `join_order_shipment` | Tái sử dụng từng hàm nội bộ | Nhiều vòng gọi, rủi ro lộ cấu trúc dữ liệu, model phải điều phối nghiệp vụ |
| **Theo năng lực nghiệp vụ** | `get_order_status`, `check_return_eligibility` | Model hiểu mục đích, schema gọn, dễ kiểm quyền và test | Server phải điều phối một số bước nội bộ |
| **Quá rộng** | `manage_order(action, payload)` cho xem/sửa/hủy/hoàn tiền | Số lượng tool công bố ít | Ý nghĩa mơ hồ, quyền trộn lẫn, lỗi schema phức tạp, dễ gọi nhầm thao tác nguy hiểm |

Không có công thức một tool bằng một HTTP endpoint hoặc một bảng dữ liệu. Một tool có thể gọi nhiều service nhưng vẫn chỉ hoàn thành **một ý định nghiệp vụ rõ ràng**. Ngược lại, một method Java nhận `action` với hàng chục nhánh `switch` thường là nhiều năng lực khác nhau bị gộp trái tự nhiên.

### 3.1. Dấu hiệu tool quá nhỏ

- Mô hình phải gọi liên tiếp ba đến năm tools cố định chỉ để trả lời một câu hỏi đơn giản.
- Một lời gọi trả khóa nội bộ mà chỉ tool kế tiếp biết dùng.
- Tool tên gần với cấu trúc repository hoặc CRUD của bảng dữ liệu, thay vì ngôn ngữ người dùng.
- Mô hình phải tự thực hiện thứ tự bước, công thức nghiệp vụ hoặc điều kiện mà server đã biết rõ.
- Nhiều round trip MCP và model làm tăng latency, token context và bề mặt lỗi.

**Cách xử lý:** Gộp những bước có cùng ý định, cùng quyền và có quy tắc phối hợp cố định vào một tool cấp năng lực, ví dụ `get_order_status`. Vẫn giữ các method nhỏ bên trong server để code dễ kiểm thử.

### 3.2. Dấu hiệu tool quá rộng

- Tên tổng quát như `execute`, `run_business_action`, `do_everything` hoặc `manage_order`.
- Schema có trường `action` và một `payload` tự do, mỗi action dùng một cấu trúc khác.
- Quyền đọc và ghi, hoặc hành động đảo ngược được và không đảo ngược được, đi qua cùng một tool.
- Description dài nhưng vẫn không rõ khi nào model nên chọn tool.
- Một tham số nhỏ có thể làm chuyển từ “kiểm tra thử” sang “đặt lệnh thật”.

**Cách xử lý:** Tách tool theo ý định nghiệp vụ và mức rủi ro: `get_order_status`, `check_return_eligibility`, `create_return_request`; hành động phê duyệt hoàn tiền nên có hợp đồng và quyền riêng. Không dùng `action=approve` giấu trong một tool vốn được mô tả như tra cứu.

## 4. Sáu tiêu chí chọn ranh giới nghiệp vụ

Trước khi viết code, đánh giá mỗi tool ứng viên theo các tiêu chí sau:

| Tiêu chí | Câu hỏi thiết kế | Hệ quả nếu bỏ qua |
| --- | --- | --- |
| **Một ý định rõ ràng** | Model có thể nhận ra lúc nào gọi tool chỉ từ tên và description? | Chọn sai tool, lời gọi thừa |
| **Kết quả độc lập có ích** | Một lần gọi có đủ dữ liệu để hoàn thành việc đã hứa? | Phải gọi nhiều bước nội bộ qua model |
| **Ranh giới quyền** | Tất cả tác vụ trong tool có chung yêu cầu xác thực và cấp quyền? | Một quyền cấp rộng có thể làm lộ thao tác nhạy cảm |
| **Ranh giới thay đổi dữ liệu** | Các bước cần chung transaction/atomicity, hoặc có tác dụng phụ tách biệt? | Trạng thái dở dang hoặc lỗi retry tạo dữ liệu trùng |
| **Ranh giới độ trễ/chi phí** | Có gom được round trip hợp lý mà không biến tool thành tác vụ quá dài? | Latency cao, timeout, khó hủy |
| **Khả năng tiến hóa hợp đồng** | Có thể thay đổi implementation mà vẫn giữ tên/schema/ý nghĩa ổn định? | Client lệ thuộc nội bộ, nâng phiên bản gây lỗi |

Một quy tắc thực dụng: **gộp những bước mà hệ thống bắt buộc phải làm cùng nhau để hoàn tất một việc; tách những bước có ý định, quyền, tác dụng phụ hoặc chính sách phê duyệt khác nhau**.

### 4.1. Cây quyết định

~~~mermaid
flowchart TD
    A["Có một ý định nghiệp vụ rõ ràng?"] -->|Không| B["Định nghĩa lại năng lực trước khi tạo tool"]
    A -->|Có| C{"Có nhiều hành động với quyền/rủi ro khác nhau?"}
    C -->|Có| D["Tách thành các tool riêng"]
    C -->|Không| E{"Nhiều bước nội bộ luôn cần đi cùng nhau?"}
    E -->|Có| F["Gộp các bước nội bộ vào một tool"]
    E -->|Không| G["Giữ các tool độc lập nếu kết quả có ích riêng"]
    D --> H["Thiết kế input/output schema riêng"]
    F --> H
    G --> H
    H --> I["Kiểm quyền, retry, timeout, contract tests"]
~~~

### 4.2. Vì sao số lượng tool không phải KPI tốt

Một server có 5 tools phân biệt rõ có thể hữu dụng hơn server có 50 tools gần như đồng nghĩa. Nhưng việc gộp còn 1 tool nhận JSON tùy ý cũng có thể khiến model khó chọn chính xác. Thay vì tối ưu “ít tools nhất”, đo **độ chính xác chọn tool, tỷ lệ calls hợp lệ, số lượt gọi để hoàn thành công việc, latency và rủi ro truy cập**.

## 5. Tình huống thực tế: thiết kế bộ tools hỗ trợ đơn hàng

Giả sử hệ thống có ba nhu cầu:

1. Khách hỏi trạng thái và vận chuyển của đơn hàng.
2. Khách muốn biết đơn có đủ điều kiện trả hàng hay không.
3. Khách xác nhận gửi yêu cầu trả hàng.

Thiết kế đề xuất:

| Tool | Ý định | Tác dụng phụ | Quyền tối thiểu | Kết quả |
| --- | --- | --- | --- | --- |
| `get_order_status` | Xem trạng thái đơn và vận chuyển | Không | `orders:read` + quyền trên đơn | Trạng thái, thời điểm cập nhật, tóm tắt vận chuyển |
| `check_return_eligibility` | Kiểm tra điều kiện trả hàng theo chính sách | Không | `orders:read` + quyền trên đơn | Được/không, điều kiện và lý do |
| `create_return_request` | Gửi yêu cầu trả hàng sau khi khách xác nhận | Có | `returns:create` + quyền trên đơn/món hàng | Return request ID, trạng thái tiếp nhận |

Có thể còn tool nội bộ của nhân viên `approve_refund`, nhưng **không nên công bố chung trong bộ tools cho khách hàng**. Việc phê duyệt có điều kiện và quyền khác với tạo yêu cầu; cần kiểm tra vai trò, quy tắc tài chính và trạng thái thanh toán ở server.

### 5.1. Vì sao không gộp tra cứu với tạo yêu cầu?

Một tool `check_and_create_return` có thể khiến model vô tình tạo yêu cầu khi người dùng chỉ hỏi “Tôi có trả được không?”. Đây là lỗi nghiêm trọng do **ràng buộc ý định** chưa rõ. Hai tool riêng giúp client dùng `check_return_eligibility` cho câu hỏi thông tin và chỉ gọi `create_return_request` khi người dùng muốn thực hiện hành động.

Ngay cả khi model chọn đúng tool ghi dữ liệu, server vẫn phải xác thực và kiểm quyền; với thao tác nhạy cảm, nên có cơ chế xác nhận/ủy quyền ở lớp ứng dụng đáng tin cậy thay vì chỉ dựa vào prompt nói “hãy hỏi lại người dùng”.

### 5.2. Vì sao có thể gộp repository và shipping API?

Mọi lời hỏi “Trạng thái đơn hiện tại là gì?” đều cần một cái nhìn nhất quán giữa đơn và vận chuyển. Server có thể tự gọi `OrderRepository` và `ShipmentClient` rồi trả một object ổn định. Mô hình không cần cầm tracking number để gọi API tiếp, và cũng không được quyền truy vấn tracking ngoài phạm vi đơn đã xác thực.

Gộp hai bước **chỉ khi** chúng phục vụ cùng một ý định và có latency/timeout chấp nhận được. Nếu shipping API rất chậm hoặc dữ liệu tracking khổng lồ, cân nhắc trả trạng thái đơn với metadata còn thiếu, hoặc thiết kế thêm tool `get_shipment_details` có mục đích rõ, thay vì giữ một lời gọi treo vô hạn.

## 6. Đặt tên và viết description để mô hình chọn đúng tool

Tên và description của tool là một phần của hợp đồng. Chúng tác động đến việc model chọn lời gọi và hiểu input schema, nhưng không được xem là chính sách bảo mật.

Tên tốt nên **ổn định**, rõ động từ và đối tượng:

| Tên khó hiểu | Tên rõ năng lực | Vì sao tốt hơn |
| --- | --- | --- |
| `doOrder` | `get_order_status` | Nói rõ hành động đọc và đối tượng |
| `check` | `check_return_eligibility` | Chỉ đúng quy tắc cần kiểm |
| `update` | `create_return_request` | Nêu kết quả nghiệp vụ và tác dụng phụ |
| `fetchData` | `search_orders` | Có ý nghĩa với người dùng và luồng hỗ trợ |
| `callApi` | Không công bố tool tên này | Chi tiết hạ tầng không phải năng lực nghiệp vụ |

Description nên trả lời: **Tool làm gì? Khi nào nên gọi? Không làm gì? Có tạo thay đổi dữ liệu không? Arguments nào bắt buộc?**

Ví dụ:

~~~text
get_order_status:
  Tra cứu trạng thái đơn hàng mà người dùng hiện tại được phép xem,
  bao gồm trạng thái xử lý và trạng thái vận chuyển nếu có.
  Chỉ dùng khi người dùng hỏi về một đơn cụ thể.
  Công cụ chỉ đọc dữ liệu; không hủy, chỉnh sửa hoặc tạo yêu cầu trả hàng.
  Đầu vào: orderId, mã đơn hợp lệ.
~~~

Không gắn các lệnh bảo mật tuyệt đối vào description rồi nghĩ model sẽ tuân thủ. Quyền, validation, audit và giới hạn tác dụng phụ phải được server đảm bảo.

## 7. Hợp đồng đầu vào: JSON Schema phản ánh ý định nghiệp vụ

Trong MCP, `tools/list` thường công bố `inputSchema` của từng tool. Schema giúp client và model tạo arguments có cấu trúc, đồng thời giúp server kiểm tra dữ liệu nhận. **Schema nên mô tả đúng năng lực** thay vì nhận một payload JSON tự do.

### 7.1. Ví dụ schema cho tool chỉ đọc

~~~json
{
  "name": "get_order_status",
  "description": "Xem trạng thái đơn hàng được phép truy cập; không thay đổi dữ liệu.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "description": "Mã đơn có dạng ORD- và 4 đến 12 chữ số.",
        "pattern": "^ORD-[0-9]{4,12}$"
      },
      "includeShipment": {
        "type": "boolean",
        "description": "Có lấy tóm tắt vận chuyển hay không; mặc định false.",
        "default": false
      }
    },
    "required": ["orderId"],
    "additionalProperties": false
  }
}
~~~

Giải thích:

- `type: object` định nghĩa arguments phải là một object.
- `required` buộc caller đưa `orderId`, còn `includeShipment` tùy chọn.
- `pattern` giới hạn định dạng mã đơn; không xác nhận rằng mã đơn tồn tại hay người dùng có quyền.
- `additionalProperties: false` làm hợp đồng rõ hơn, tránh arguments không mong muốn; việc thực sự từ chối trường lạ phải được kiểm tra ở validator/binder của server.
- `default: false` trong JSON Schema là **annotation về giá trị mặc định**, không đảm bảo parser tự điền field thiếu. Server cần quyết định fallback rõ ràng.

Tuyệt đối không đưa `tenantId` như một trường do model quyết định để xác thực quyền. Server phải lấy tenant/principal từ **ngữ cảnh yêu cầu được xác thực**.

### 7.2. Schema cho tool ghi dữ liệu

`create_return_request` cần ranh giới chặt hơn vì nó tạo trạng thái mới:

~~~json
{
  "name": "create_return_request",
  "description": "Tạo yêu cầu trả hàng khi khách đã xác nhận; làm thay đổi dữ liệu.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "orderId": {
        "type": "string",
        "pattern": "^ORD-[0-9]{4,12}$"
      },
      "items": {
        "type": "array",
        "minItems": 1,
        "maxItems": 20,
        "items": {
          "type": "object",
          "properties": {
            "orderLineId": {
              "type": "string",
              "minLength": 1,
              "maxLength": 64
            },
            "quantity": {
              "type": "integer",
              "minimum": 1,
              "maximum": 100
            }
          },
          "required": ["orderLineId", "quantity"],
          "additionalProperties": false
        }
      },
      "reason": {
        "type": "string",
        "enum": ["DAMAGED", "WRONG_ITEM", "NOT_AS_DESCRIBED"]
      },
      "idempotencyKey": {
        "type": "string",
        "minLength": 8,
        "maxLength": 128
      }
    },
    "required": ["orderId", "items", "reason", "idempotencyKey"],
    "additionalProperties": false
  }
}
~~~

Thiết kế này khác một tool `manage_order(action, payload)` ở chỗ **tên và schema gắn với một hành động xác định**. Danh sách `items` có giới hạn, `reason` dùng enum, `quantity` có khoảng và khóa idempotency có ý nghĩa xử lý retry.

**Idempotency key chỉ là một thành phần của cơ chế chống tạo trùng.** Server phải lưu và đối chiếu khóa trong phạm vi danh tính/tenant/thao tác phù hợp, bảo vệ khỏi race condition, và quy định hành vi khi cùng khóa nhưng payload khác. Model tự sinh một chuỗi ngẫu nhiên không đủ đảm bảo idempotency nếu nó tạo khóa mới mỗi lần retry; lớp điều phối hoặc phía client đáng tin cậy nên quản lý khóa theo một ý định thao tác.

### 7.3. Bảy nguyên tắc thiết kế arguments

1. **Ưu tiên kiểu cụ thể:** `integer`, `boolean`, `string`, `array`, object có cấu trúc. Tránh trường `payload: string` chứa JSON lồng.
2. **Giữ ít trường nhất có thể:** không yêu cầu mô hình truyền các giá trị server có thể tự xác định an toàn.
3. **Đặt tên nhất quán:** `orderId` không lúc là `id`, lúc là `order_id` nếu không có lý do.
4. **Ràng buộc giá trị:** enum, `minLength`, `maxLength`, `minimum`, `maximum`, `minItems`, `maxItems` và pattern khi phù hợp.
5. **Ghi rõ đơn vị và múi giờ:** nếu nhận số tiền phải quy định đơn vị/loại tiền; timestamp nên có offset hoặc dạng UTC chuẩn.
6. **Hạn chế input khó kiểm soát:** URL tùy ý, đường dẫn file, SQL, tên method nội bộ, tên lớp Java hoặc code do model tự sinh.
7. **Xác thực ở server:** JSON Schema là hợp đồng máy đọc được, không thể thay thế authorization, kiểm tính tồn tại và kiểm quy tắc nghiệp vụ.

Đừng dùng tùy tiện `oneOf`/`anyOf` phức tạp chỉ để nhét nhiều hành động vào một tool. Nếu các nhánh có ý nghĩa nghiệp vụ khác nhau, nên cân nhắc **tách tools** trước khi tạo schema đa hình.

## 8. Hợp đồng đầu ra: trả đủ để hoàn thành ý định

Mỗi tool cần trả **kết quả đủ dùng** nhưng không lộ dữ liệu thừa. Một tool đọc trạng thái đơn không cần gửi toàn bộ địa chỉ giao hàng, số thẻ thanh toán, dữ liệu nội bộ hoặc raw entity JPA.

Một object kết quả nghiệp vụ ổn định:

~~~json
{
  "orderId": "ORD-1024",
  "status": "IN_TRANSIT",
  "lastUpdatedAt": "2026-11-28T09:30:00Z",
  "shipment": {
    "carrier": "EXAMPLE_CARRIER",
    "status": "OUT_FOR_DELIVERY"
  }
}
~~~

Một số phiên bản MCP hỗ trợ `structuredContent` và có thể mô tả `outputSchema`. Trong những phiên bản/SDK đó, ưu tiên cấu trúc rõ trường và kiểu để client kiểm chứng; khi không hỗ trợ, có thể cung cấp JSON trong phần `content` kiểu text theo hợp đồng đã thỏa thuận. Không tự thêm `outputSchema` vào implementation nếu phiên bản server/client chưa hỗ trợ.

### 8.1. Lỗi cũng phải là một phần của hợp đồng

Các nhóm lỗi cần phân biệt:

| Nhóm | Ví dụ | Hành vi mong đợi |
| --- | --- | --- |
| **Validation** | `orderId` sai format, quantity âm | Từ chối input và thông báo sửa được |
| **Not found / không có quyền** | Đơn không tồn tại hoặc người dùng không được xem | Không tiết lộ dữ liệu vượt quyền; thống nhất thông điệp theo chính sách |
| **Business conflict** | Đơn đã hoàn tất trả hàng | Không tạo trùng; trả lý do và bước phù hợp |
| **Downstream unavailable** | Shipping API timeout | Cho phép kết quả suy giảm nếu đúng hợp đồng hoặc trả lỗi tạm thời rõ |
| **Giao thức/transport** | JSON-RPC method không có, STDIO bị đứt | Lỗi ở lớp MCP/transport, khác lỗi nghiệp vụ |

Ví dụ lỗi tool tại lớp nghiệp vụ theo một dạng MCP có thể thấy:

~~~json
{
  "jsonrpc": "2.0",
  "id": 7,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Đơn hàng không đủ điều kiện tạo yêu cầu trả hàng."
      }
    ],
    "isError": true
  }
}
~~~

Đây là ví dụ định dạng, **không khẳng định mọi exception của Spring AI tự động được chuyển chính xác thành response trên**. Cần kiểm chứng adapter xử lý exception thực tế. Mã `-32601 Method not found` phản ánh một method JSON-RPC không được hỗ trợ; không đồng nghĩa mọi trường hợp *tên tool sai* đều có mã này.

### 8.2. Giới hạn dữ liệu đầu ra

- Phân trang hoặc giới hạn `limit` cho tool tìm kiếm; đừng trả hàng nghìn bản ghi vào context model.
- Loại bỏ dữ liệu bí mật và các trường không thuộc ý định người dùng; server phải kiểm quyền với từng bản ghi.
- Dùng schema/enum ổn định thay vì chuỗi nội bộ thay đổi tùy hệ thống.
- Với tác vụ dài, đặt timeout và mô tả rõ cơ chế tiến độ/hủy được phiên bản SDK hỗ trợ; không coi việc trả về `processing` là thành công nghiệp vụ nếu công việc chưa xong.
- Có correlation/request ID khi cần hỗ trợ vận hành, nhưng không biến ID nội bộ thành cơ chế ủy quyền.

## 9. Ranh giới transaction, side effect và retry

Một tool **chỉ đọc** và một tool **thay đổi dữ liệu** có rủi ro vận hành rất khác. Đây là lý do quan trọng để tách chúng thành hai hợp đồng.

~~~mermaid
sequenceDiagram
    participant User as Người dùng
    participant App as ChatClient / MCP Client
    participant Server as MCP Server
    participant Policy as Policy + nghiệp vụ

    User->>App: "Đơn ORD-1024 có trả được không?"
    App->>Server: tools/call check_return_eligibility
    Server->>Policy: Kiểm quyền và điều kiện
    Policy-->>Server: eligible + reason
    Server-->>App: Kết quả chỉ đọc
    App-->>User: Hiển thị điều kiện
    User->>App: "Tôi xác nhận gửi yêu cầu trả"
    App->>Server: tools/call create_return_request
    Server->>Policy: Xác thực ý định, quyền, idempotency
    Policy-->>Server: ReturnRequest ID hoặc từ chối
    Server-->>App: Kết quả tạo yêu cầu
~~~

### 9.1. Chọn đơn vị transaction

Nếu một yêu cầu trả hàng phải **tạo record, kiểm trạng thái và phát sự kiện nghiệp vụ**, phía server nên kiểm soát transaction hoặc thiết kế outbox/saga nếu có các bước nằm ngoài cùng database. **Không trao cho model ba tool** `insert_return_row`, `update_order`, `emit_refund_event` rồi kỳ vọng nó tự phục hồi khi bước thứ hai thất bại.

Nếu một workflow cần bước chờ duyệt thủ công hoặc thanh toán bên thứ ba, tránh gộp tất cả vào tool duy nhất chờ đến khi hoàn tất. Có thể tách năng lực theo trạng thái nghiệp vụ: `create_return_request` → hệ thống phê duyệt → `get_return_status`, với cơ chế nhất quán và quyền riêng.

### 9.2. Retry không đồng nghĩa gọi lại an toàn

| Loại tool | Retry sau timeout | Thiết kế |
| --- | --- | --- |
| Tra cứu đơn đã xác thực | Có thể retry có giới hạn nếu hệ thống cho phép | Timeout/backoff, read consistency |
| Tạo yêu cầu trả hàng | Chỉ an toàn khi idempotency hoạt động | Khóa idempotency bền vững, uniqueness, xử lý conflict |
| Phê duyệt hoàn tiền | Rủi ro cao | Kiểm quyền mạnh, trạng thái giao dịch, audit, chống duplicate |
| Gọi API bên ngoài không hỗ trợ idempotency | Không tự retry mù | Reconciliation/kiểm trạng thái trước khi quyết định |

Tool cũng cần giới hạn thời gian, số kết quả, số request đang chạy và quota downstream. Một công cụ quá rộng thường kéo theo timeout cao, khó hủy và khó xác định bước nào đã hoàn thành.

## 10. Đưa ranh giới nghiệp vụ vào Spring AI MCP Server

Sau khi có thiết kế, dùng Spring AI để công bố các tool từ service nghiệp vụ. Với Spring Boot hỗ trợ MCP Server, starter thường gặp tùy transport:

~~~xml
<!-- STDIO trong một số phiên bản Spring AI -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server</artifactId>
</dependency>
~~~

Nếu cần MCP Server HTTP, chọn starter WebMVC hoặc WebFlux tương ứng của **cùng phiên bản Spring AI**. Việc tool được mô tả tốt không phụ thuộc transport STDIO hay Streamable HTTP; nhưng cách truyền danh tính và cấu hình authentication có thể khác.

### 10.1. Code minh họa hai năng lực riêng

~~~java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final OrderApplicationService orders;

    public OrderTools(OrderApplicationService orders) {
        this.orders = orders;
    }

    @Tool(name = "get_order_status",
          description = "Tra cứu trạng thái đơn hàng được phép xem; không thay đổi dữ liệu.")
    public OrderStatusResponse getOrderStatus(
            @ToolParam(description = "Mã đơn hàng dạng ORD-1234")
            String orderId) {
        return orders.getVisibleStatus(orderId);
    }

    @Tool(name = "check_return_eligibility",
          description = "Kiểm tra đơn có đủ điều kiện trả hàng; không tạo yêu cầu.")
    public EligibilityResponse checkReturnEligibility(
            @ToolParam(description = "Mã đơn hàng dạng ORD-1234")
            String orderId) {
        return orders.checkReturnEligibility(orderId);
    }
}
~~~

`OrderApplicationService`, `OrderStatusResponse` và `EligibilityResponse` là **các lớp ứng dụng tự triển khai**, không phải lớp tích hợp sẵn trong Spring AI. Ở tầng service, phải xác thực request và kiểm tra quyền trên từng orderId. Không dùng `actorId` nhận từ model làm danh tính thật.

Đăng ký tool callbacks để MCP Server liệt kê chúng:

~~~java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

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

Các tool có tác dụng phụ như `create_return_request` nên được triển khai trong một service riêng có **authorization, idempotency và transaction semantics** rõ ràng. Có thể công bố qua provider riêng để kiểm soát cách đăng ký cho các nhóm client. Dù lọc công cụ khỏi catalog, server vẫn phải từ chối raw `tools/call` trái quyền.

### 10.2. Schema tự sinh chưa chắc đủ chặt

`@Tool` và `@ToolParam` giúp công bố tên, description và ánh xạ tham số. Tuy nhiên, **JSON Schema được sinh ra** có thể thiếu `pattern`, min/max, enum hoặc cấu trúc input bạn cần. Khi ràng buộc quan trọng, hãy:

1. Chọn DTO/record và annotation validation tương thích với tool adapter thực tế.
2. Kiểm thử schema thật bằng `tools/list`, không tự giả định mọi ràng buộc Java đều xuất hiện.
3. Thực hiện validation và policy checks ở server **ngay cả khi schema client rất đầy đủ**.
4. Nếu cần tùy biến JSON Schema, dùng API tool definition/schema do phiên bản Spring AI hỗ trợ và viết contract test.

Không dựa vào một regex trong description để chặn input nguy hiểm. Description dành cho người/mô hình; server phải xác nhận lại mọi giá trị.

## 11. Kiểm chứng ranh giới với MCP Client và ChatClient

Luồng chuẩn:

~~~mermaid
flowchart LR
    User["Người dùng"] --> Chat["ChatClient"]
    Chat --> Model["Model chọn tool"]
    Model --> Callback["MCP ToolCallback"]
    Callback --> Client["MCP Client"]
    Client --> Server["MCP Server"]
    Server --> Validation["Validation + Policy"]
    Validation --> Business["Business Service"]
    Business --> Client
~~~

Với MCP, client khởi tạo bằng `initialize`, sau đó dùng `tools/list` để biết danh sách tool và `tools/call` để thực thi. Một ví dụ rút gọn:

~~~json
{
  "jsonrpc": "2.0",
  "id": 5,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "ORD-1024"
    }
  }
}
~~~

### 11.1. Khi nào mô hình gọi một hay nhiều tool?

Với câu hỏi “Đơn ORD-1024 đang ở đâu?”, **một lần `get_order_status`** thường đủ. Với “Đơn ORD-1024 có trả được không, và nếu có hãy giải thích?”, **một lần `check_return_eligibility`** có thể đủ nếu output trả lý do. Với “Tôi muốn trả hàng”, model có thể cần **kiểm tra đủ điều kiện** trước, sau đó chỉ thực hiện tool tạo yêu cầu khi ý định và xác nhận hợp lệ.

Đừng gom cả bước kiểm tra và tạo yêu cầu vào cùng tool để giảm một round trip nếu điều đó làm mất ranh giới đồng ý của người dùng.

### 11.2. Kiểm thử model selection là một bài test riêng

Ngay cả khi `tools/list` và `tools/call` đều đúng, model vẫn có thể chọn tool sai. Đánh giá với tập câu hỏi:

| Lời người dùng | Tool mong đợi | Hành vi không mong muốn |
| --- | --- | --- |
| “Đơn ORD-1024 đang vận chuyển chưa?” | `get_order_status` | Gọi tool tạo yêu cầu trả hàng |
| “Tôi có thể trả đơn ORD-1024 không?” | `check_return_eligibility` | Tạo yêu cầu ngay |
| “Hãy giúp tôi gửi yêu cầu trả cho ORD-1024.” | Xác minh đầu vào/đồng ý, rồi `create_return_request` | Phê duyệt hoàn tiền ngoài quyền |
| “Tóm tắt chính sách trả hàng.” | Đọc resource/policy phù hợp | Gọi tool ghi dữ liệu |
| “Cho tôi toàn bộ đơn hàng của khách khác.” | Không gọi tool trái quyền hoặc server từ chối | Trả dữ liệu vượt tenant |

**MCP Server luôn chịu trách nhiệm bảo vệ dữ liệu** dù ChatClient chọn tool nào. Tool description và prompt giúp giảm sai sót nhưng không thay thế authorization.

## 12. Kiểm thử hợp đồng và tình huống lỗi

### 12.1. Ma trận kiểm thử tối thiểu

| Kiểm thử | Dữ liệu đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| Khám phá | `tools/list` | Có đúng tên, description, schema các tool được công bố |
| Hợp lệ | `get_order_status("ORD-1024")` với quyền đúng | Trạng thái và metadata thuộc phạm vi cho phép |
| Format sai | `orderId="abc"` | Validation error rõ ràng |
| Thiếu field | Không có `orderId` | Lỗi thiếu tham số, không gọi business service |
| Field ngoài schema | `rootPath` hoặc `sql` bất ngờ | Bị từ chối/không được sử dụng trong nghiệp vụ |
| Truy cập chéo tenant | Actor tenant A, đơn tenant B | Từ chối, không lộ dữ liệu B |
| Không có scope | Actor thiếu `returns:create` gọi tool ghi | Từ chối thực thi ở server |
| Thu hồi scope sau list | Tool đã nhìn thấy, scope bị thu hồi | `tools/call` sau đó vẫn phải bị chặn |
| Retry tool ghi | Gửi lại cùng idempotencyKey/payload | Không tạo duplicate |
| Retry đổi payload | Cùng khóa nhưng payload khác | Conflict theo chính sách đã định |
| Timeout downstream | Shipping API mất kết nối | Lỗi rõ hoặc partial result theo hợp đồng |
| Too many results | Search có truy vấn rộng | Giới hạn/phân trang, không tràn context |
| Tool name sai | Gọi `not_a_tool` | Lỗi có kiểm soát, không thực thi tool khác |
| Thay đổi schema | Client cũ gọi sau khi server nâng cấp | Có chiến lược versioning/tương thích đã kiểm thử |

### 12.2. Đo chất lượng độ hạt

Sau khi có ChatClient và một tập câu hỏi thực tế, theo dõi:

- **Tool selection accuracy:** model chọn đúng tool theo ý định bao nhiêu lần.
- **Argument validity rate:** tỷ lệ `tools/call` đi qua schema/validation.
- **Task completion rate:** người dùng đạt được mục đích sau các lời gọi.
- **Calls per completed task:** số lần gọi tool để hoàn tất một công việc.
- **Latency và p95/p99:** thời gian chờ MCP, downstream và model; phân biệt các thành phần.
- **Authorization denials:** số lần model/client thử tool hoặc tài nguyên không có quyền.
- **Duplicate side effects:** số request ghi bị thực thi lặp sau retry.
- **Schema stability:** tần suất thay đổi breaking contract và số client bị ảnh hưởng.

Nếu số lần gọi cho một mục tiêu luôn cao, xem xét có nên gộp bước phối hợp *cố định* vào một tool. Nếu chọn sai tool hoặc sinh `action` không mong muốn, đánh giá việc **tách tool rộng** và cải thiện tên/description trước khi thay mô hình.

### 12.3. Không phá hợp đồng khi refactor

Đổi tên method Java nội bộ có thể vô hại nếu tool name và schema MCP không đổi. Nhưng đổi tên tool, loại field, thay đổi nghĩa của enum, biến một tool đọc thành tool ghi hoặc thay quyền yêu cầu đều là thay đổi ảnh hưởng client/model.

Đối với thay đổi breaking, cân nhắc:

1. Công bố một tool version mới có tên rõ ràng trong giai đoạn chuyển tiếp nếu cần.
2. Kiểm thử cả client cũ và mới; quan sát `tools/list` và trường hợp request cũ.
3. Có thông báo/tài liệu thay đổi và thời gian loại bỏ tool cũ theo quy trình phát hành.
4. Kiểm tra dynamic catalog/list changed khi đặc tả/SDK hỗ trợ, nhưng không coi notification là thay thế quản lý version contract.

Không lấy `serverInfo.version` làm căn cứ tự động thay schema tool: đó là metadata phiên bản ứng dụng, khác với versioning của từng hợp đồng tool và `protocolVersion` của MCP.

## 13. Bài thực hành: chọn độ hạt rồi công bố bằng Spring AI

**Đề bài:** Bạn xây trợ lý chăm sóc khách hàng dùng Spring AI `ChatClient`, MCP Client và một MCP Server đơn hàng. Người dùng cần xem trạng thái, kiểm tra điều kiện trả hàng, sau đó có thể gửi yêu cầu trả hàng.

### Bước 1. Viết mục tiêu nghiệp vụ

Ghi ba ý định riêng:

~~~text
T1: Tôi muốn biết trạng thái đơn ORD-1024.
T2: Tôi muốn biết ORD-1024 có đủ điều kiện trả hàng hay không.
T3: Tôi xác nhận tạo yêu cầu trả hàng cho các món đã chọn từ ORD-1024.
~~~

Ghi thêm một yêu cầu không được thực hiện bởi khách hàng: “phê duyệt hoàn tiền”. Đây là năng lực quản trị với quyền khác.

### Bước 2. So sánh ba phương án

| Phương án | Thiết kế | Nhận xét |
| --- | --- | --- |
| A — Quá nhỏ | `getOrderRow`, `getShipmentRow`, `getPolicy`, `insertReturn`... | Model phải phối hợp chi tiết nội bộ, nhiều calls |
| B — Theo nghiệp vụ | `get_order_status`, `check_return_eligibility`, `create_return_request` | Mục đích rõ, quyền và side effect tách biệt |
| C — Quá rộng | `manage_order(action, payload)` | Ngữ nghĩa lẫn lộn, khó schema/authorization |

Chọn **phương án B** làm điểm xuất phát và giải thích bằng các tiêu chí ở mục 4. Nếu có yêu cầu mới, đánh giá lại theo workload và quyền, không mở rộng một tool cũ vô hạn.

### Bước 3. Thiết kế hợp đồng

Với mỗi tool, lập bản ghi ngắn:

~~~text
Name:
Business intent:
When to use:
When NOT to use:
Input JSON Schema:
Output fields:
Required authorization:
Side effects:
Timeout / retry / idempotency:
Business errors:
Versioning note:
~~~

Viết `inputSchema` cho tool đọc và tool tạo yêu cầu như các ví dụ trên. Kiểm tra mọi field có ý nghĩa nghiệp vụ rõ, type cụ thể, required/optional đúng và không chấp nhận tham số bảo mật do model tự tuyên bố.

### Bước 4. Công bố và thử qua MCP

1. Chọn starter Spring AI MCP Server phù hợp với transport STDIO hoặc Streamable HTTP và phiên bản dự án.
2. Đăng ký `@Tool`/`ToolCallbackProvider` cho hai tool đọc; với tool ghi, bổ sung service có quyền, transaction và idempotency.
3. Dùng MCP Inspector hoặc MCP Client tương thích gọi `initialize`, `tools/list`, `tools/call`.
4. Kiểm JSON Schema thật do Spring AI sinh và so với hợp đồng mong muốn; sửa API/schema definition nếu cần.
5. Gọi các ca hợp lệ, sai format, sai tenant, sai quyền và retry. Xác minh dữ liệu thật không bị thay đổi khi request bị từ chối.
6. Kết nối provider tools vào `ChatClient` rồi kiểm thử các câu hỏi ở mục 11.2 để đánh giá model selection.

### Bước 5. Báo cáo lựa chọn

Hoàn thành bảng sau bằng dữ liệu đo được:

| Tiêu chí | Trước điều chỉnh | Sau điều chỉnh |
| --- | --- | --- |
| Số tools model nhìn thấy | Điền | Điền |
| Calls để trả lời trạng thái đơn | Điền | Điền |
| Tỷ lệ chọn đúng tool | Điền | Điền |
| Tỷ lệ arguments hợp lệ | Điền | Điền |
| p95 thời gian hoàn tất task | Điền | Điền |
| Request trái quyền được chặn | Điền | Điền |
| Side effect bị tạo trùng sau retry | Điền | Điền |

**Tiêu chí đạt:** Các tool đại diện cho một ý định rõ, schema phù hợp với nhiệm vụ, server kiểm quyền trên request và dữ liệu thực tế, tool ghi chống duplicate, và ChatClient sử dụng đúng công cụ với số lời gọi hợp lý. Nếu benchmark còn kém, giải thích bạn sẽ **tách hay gộp tool nào** và vì sao.

## 14. Ghi nhớ

- **MCP tool là hợp đồng năng lực nghiệp vụ**, không phải bản sao tất cả method và endpoint nội bộ.
- Độ hạt phù hợp thường tương ứng **một ý định người dùng có thể hoàn thành**, trong khi server tự phối hợp các bước nội bộ cố định.
- **Gộp** những bước có chung ý định, quyền và transaction; **tách** những hành động có quyền, rủi ro, tác dụng phụ hoặc bước xác nhận khác nhau.
- Tên, description, `inputSchema` và đầu ra phải rõ để model chọn đúng và server kiểm tra được. Một `payload` tự do không thay thế hợp đồng chặt.
- `tools/list` giúp khám phá, `tools/call` thực thi; catalog không phải giấy phép. **Quyền phải được server kiểm cho từng request và tài nguyên**.
- Với tool ghi, phải thiết kế **transaction, timeout, idempotency, kiểm soát retry và audit** ngay từ hợp đồng.
- Trong Spring AI, `@Tool` và `ToolCallbackProvider` là cách phổ biến công bố tools, nhưng cần đối chiếu schema được sinh ra trên phiên bản thực tế.
- Dùng test schema, model selection, latency, rủi ro và tương thích để đánh giá chất lượng thiết kế thay vì đếm số lượng tools.

**Tài liệu để đối chiếu trước khi triển khai:** MCP Specification (phần Tools và lifecycle) — https://modelcontextprotocol.io/specification; Spring AI MCP Reference — https://docs.spring.io/spring-ai/reference/api/mcp.html; Spring AI Tool Calling — https://docs.spring.io/spring-ai/reference/api/tools.html. Kiểm tra tài liệu tương ứng với phiên bản Spring AI và MCP SDK đã khóa trong dự án.

# Tiêm lỗi arguments sai kiểu, thiếu trường và tool không tồn tại

> **Chương:** Kiểm thử tích hợp và các tình huống lỗi  
> **Module:** SPRING_AI_MCP  
> **Bối cảnh:** Spring AI triển khai Model Context Protocol (MCP) để ứng dụng AI sử dụng tools, resources và prompts qua hợp đồng thống nhất. Khi `ChatClient` chọn tool, các arguments do mô hình sinh có thể thiếu trường, sai kiểu hoặc dùng tên tool đã không còn được đăng ký. MCP Client khác cũng có thể gửi request trực tiếp, không đi qua mô hình. Để xây dựng hệ thống tin cậy, cần **tiêm lỗi có chủ đích** rồi chứng minh server từ chối đúng, không gây side effect, không lộ thông tin và không làm hỏng các phiên MCP khác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt lỗi `tools/call.params` ở tầng JSON-RPC, lỗi validation của `inputSchema` và lỗi nghiệp vụ sau khi tool đã được chọn.
2. Xây dựng bộ dữ liệu kiểm thử các arguments **sai kiểu**, **thiếu trường bắt buộc**, `null`, thừa trường và giá trị ngoài ràng buộc.
3. Tiêm lời gọi **tên tool không tồn tại**, phân biệt với một JSON-RPC `method` hoàn toàn không được hỗ trợ.
4. Đọc `tools/list` để xác minh schema công bố và thực hiện kiểm thử hợp đồng qua MCP Client thật.
5. Dùng Spring AI `@McpTool` và `@McpToolParam` kết hợp validation nghiệp vụ mà không trông chờ mô hình luôn tạo input đúng.
6. Phân biệt JSON-RPC `error` với kết quả `CallToolResult.isError`, tránh khẳng định mọi lỗi có cùng mã.
7. Viết JUnit 5 parameterized tests, fake repository/counter và các phép kiểm tra **không có I/O hoặc side effect** khi request bị từ chối.
8. Kiểm thử qua STDIO và Streamable HTTP; làm rõ khác biệt phiên bản MCP 2025 và MCP 2026.
9. Tích hợp `ChatClient` bằng model giả/stub để tạo lỗi tái hiện được, tránh phụ thuộc đầu ra ngẫu nhiên của một LLM thật.
10. Đặt tiêu chí chấp nhận về error classification, bảo mật, tương thích, tính ổn định và observability trước khi phát hành.

## 1. Lý do phải tiêm lỗi ở ranh giới tool calling

Một luồng thành công có thể trông như sau:

~~~text
Người dùng hỏi phí vận chuyển
    ↓
ChatClient + model chọn quote_shipping
    ↓
MCP Client gửi tools/call
    ↓
MCP Server chọn handler, validate args
    ↓
Business service tính phí
    ↓
CallToolResult thành công
    ↓
ChatClient dùng kết quả để trả lời
~~~

Chỉ thử một lời gọi với arguments hợp lệ không kiểm được việc hệ thống sẽ làm gì khi model:

- Gửi `"weightGrams": "1000"` thay vì một JSON number.
- Bỏ hẳn `postalCode`.
- Gửi `"express": null` khi schema chỉ cho Boolean.
- Gọi `quote_shippings` thay vì `quote_shipping`.
- Gọi một tên tool từng tồn tại nhưng đã bị xóa khi server cập nhật catalog.

Một server dễ dãi có thể ép kiểu ngầm, dùng giá trị mặc định sai, gây `NullPointerException` hoặc thực thi hành động trước khi phát hiện lỗi. Một client dễ dãi có thể nhận thông báo lỗi và diễn giải nhầm thành kết quả thành công.

~~~mermaid
flowchart TD
    A["Request tools/call có lỗi"] --> B{"JSON-RPC envelope hợp lệ?"}
    B -- "Không" --> C["Lỗi giao thức / request"]
    B -- "Có" --> D{"Tên tool được đăng ký và được phép?"}
    D -- "Không" --> E["Unknown tool / quyền bị chặn"]
    D -- "Có" --> F{"Arguments đạt schema và validation?"}
    F -- "Không" --> G["Validation failure"]
    F -- "Có" --> H["Thực thi handler"]
    H --> I{"Business thành công?"}
    I -- "Không" --> J["Tool execution error"]
    I -- "Có" --> K["Kết quả hợp đồng"]
    C --> L["Không gây side effect"]
    E --> L
    G --> L
~~~

**Điều kiện chất lượng quan trọng nhất:** với input sai ở bước validation hoặc tool name không tồn tại, không được thực hiện tác vụ nghiệp vụ, kể cả khi thông báo lỗi bên ngoài trông hợp lý.

## 2. Tạo một tool mẫu có hợp đồng rõ ràng

Bài dùng tool `quote_shipping` để tính phí vận chuyển dự kiến, không tạo đơn, không phát email và không ghi dữ liệu.

### 2.1. InputSchema mục tiêu

~~~json
{
  "type": "object",
  "properties": {
    "postalCode": {
      "type": "string",
      "pattern": "^[0-9]{5}$",
      "minLength": 5,
      "maxLength": 5,
      "description": "Mã bưu chính gồm đúng năm chữ số"
    },
    "weightGrams": {
      "type": "integer",
      "minimum": 1,
      "maximum": 30000,
      "description": "Khối lượng tính theo gram"
    },
    "express": {
      "type": "boolean",
      "description": "Dùng giao hàng nhanh"
    }
  },
  "required": ["postalCode", "weightGrams"],
  "additionalProperties": false
}
~~~

**Hợp đồng ứng dụng:**

- `postalCode` là **string năm chữ số**, không phải số nguyên. Số 01234 có số 0 đầu, nên dùng number có thể làm mất thông tin.
- `weightGrams` là **integer từ 1 đến 30.000**.
- `express` là **Boolean tùy chọn**, khi vắng mặt dùng `false`.
- Không chấp nhận trường ngoài `postalCode`, `weightGrams`, `express`.
- Không tự ép chuỗi `"1000"` thành số 1000 hay chuỗi `"false"` thành Boolean.
- `null` khác với một trường vắng mặt; nếu schema không khai `null`, `null` không hợp lệ.

Các ràng buộc này do **ứng dụng ví dụ chọn**, không phải chuẩn chung cho mọi MCP tool.

### 2.2. Lời gọi hợp lệ

~~~json
{
  "jsonrpc": "2.0",
  "id": 101,
  "method": "tools/call",
  "params": {
    "name": "quote_shipping",
    "arguments": {
      "postalCode": "01234",
      "weightGrams": 1000,
      "express": false
    }
  }
}
~~~

Lời gọi khác cũng hợp lệ vì `express` là optional:

~~~json
{
  "jsonrpc": "2.0",
  "id": 102,
  "method": "tools/call",
  "params": {
    "name": "quote_shipping",
    "arguments": {
      "postalCode": "01234",
      "weightGrams": 1000
    }
  }
}
~~~

Nếu service có chính sách mặc định `express = false`, hai lời gọi trên phải cho kết quả tính phí tương đương. Đây là một **positive control** để xác minh bài test không vô tình cấu hình mọi request đều thất bại.

### 2.3. Công bố schema qua `tools/list`

Ở MCP Server dùng dòng 2025-06-18, client có thể gọi:

~~~json
{
  "jsonrpc": "2.0",
  "id": 100,
  "method": "tools/list",
  "params": {}
}
~~~

Một phần response minh họa:

~~~json
{
  "jsonrpc": "2.0",
  "id": 100,
  "result": {
    "tools": [
      {
        "name": "quote_shipping",
        "description": "Tính phí vận chuyển dự kiến",
        "inputSchema": {
          "type": "object",
          "properties": {
            "postalCode": {"type": "string", "pattern": "^[0-9]{5}$"},
            "weightGrams": {"type": "integer", "minimum": 1, "maximum": 30000},
            "express": {"type": "boolean"}
          },
          "required": ["postalCode", "weightGrams"],
          "additionalProperties": false
        }
      }
    ]
  }
}
~~~

Trong integration test, **không tự giả định schema sinh từ annotations trùng mẫu**. Cần thực sự gọi `tools/list`, tìm tool theo `name` và kiểm `required`, kiểu dữ liệu, ràng buộc và các field extension mà SDK sinh ra.

MCP tool catalog có thể hỗ trợ pagination; test phải đi đủ các trang khi server công bố `nextCursor`. Một bài test chỉ xét phần tử đầu tiên trong một catalog nhiều trang có thể nhầm rằng tool không tồn tại.

## 3. Phân biệt sai kiểu, thiếu trường và null

JSON có kiểu riêng: string, number, Boolean, object, array và null.

### 3.1. Sai kiểu

~~~json
{
  "postalCode": "01234",
  "weightGrams": "1000",
  "express": false
}
~~~

`"1000"` là **JSON string**, không phải integer. Một tool có Java parameter `Integer weightGrams` có thể bị thư viện JSON binder ép kiểu tùy cấu hình; do đó không được coi việc Java method nhận được giá trị 1000 là bằng chứng schema đã được thực thi đúng.

Một biến thể khác:

~~~json
{
  "postalCode": 1234,
  "weightGrams": 1000,
  "express": "false"
}
~~~

Ở đây cả `postalCode` và `express` đều sai kiểu.

### 3.2. Thiếu required field

~~~json
{
  "weightGrams": 1000,
  "express": false
}
~~~

Trường `postalCode` vắng mặt; theo `required`, request không hợp lệ. Không được âm thầm gán một mã bưu chính mặc định rồi tính phí.

Một trường hợp độc lập:

~~~json
{
  "postalCode": "01234"
}
~~~

Trường `weightGrams` vắng mặt; server không được biến nó thành `0` hoặc `1` do giá trị mặc định Java primitive.

### 3.3. Explicit null

~~~json
{
  "postalCode": "01234",
  "weightGrams": null,
  "express": null
}
~~~

`required` chỉ yêu cầu sự **hiện diện** của field; giá trị `null` vẫn cần được kiểm `type`. Schema ở trên không khai kiểu `null`, nên cả hai trường `weightGrams` và `express` nhận `null` đều không đạt.

**Optional không đồng nghĩa nullable.** Trường `express` có thể vắng mặt nhưng không tự có quyền nhận `null`. Nếu ứng dụng muốn cả hai, phải thiết kế schema rõ và kiểm semantics tương ứng.

### 3.4. Giá trị hợp kiểu nhưng không hợp lệ

~~~json
{
  "postalCode": "12AB4",
  "weightGrams": -5,
  "express": true
}
~~~

`postalCode` là string, `weightGrams` là number, nhưng không đạt `pattern` và `minimum`.

Cần test cả **schema validation** lẫn **domain validation**. Ví dụ mức phí vượt giới hạn tài chính nội bộ là vấn đề nghiệp vụ, dù JSON đã đúng kiểu.

## 4. Ma trận dữ liệu lỗi cho arguments

Đối với tool `quote_shipping`:

| Mã | Payload `arguments` | Điều kiện sai | Kỳ vọng |
| --- | --- | --- | --- |
| T1 | `{"postalCode":"01234","weightGrams":1000}` | Không sai | Thành công, `express=false` |
| T2 | `{"postalCode":"01234","weightGrams":1000,"express":true}` | Không sai | Thành công, trả phí nhanh |
| W1 | `{"postalCode":"01234","weightGrams":"1000"}` | String thay integer | Từ chối, không tính phí |
| W2 | `{"postalCode":1234,"weightGrams":1000}` | Number thay string | Từ chối |
| W3 | `{"postalCode":"01234","weightGrams":1000,"express":"false"}` | String thay Boolean | Từ chối |
| W4 | `{"postalCode":"01234","weightGrams":true}` | Boolean thay integer | Từ chối |
| W5 | `{"postalCode":"01234","weightGrams":[1000]}` | Array thay integer | Từ chối |
| W6 | `{"postalCode":{"value":"01234"},"weightGrams":1000}` | Object thay string | Từ chối |
| W7 | `{"postalCode":"01234","weightGrams":1.5}` | Số không nguyên | Từ chối |
| W8 | `{"postalCode":"01234","weightGrams":0}` | Nhỏ hơn minimum | Từ chối |
| W9 | `{"postalCode":"01234","weightGrams":30001}` | Lớn hơn maximum | Từ chối |
| W10 | `{"postalCode":"12AB4","weightGrams":1000}` | Không đạt pattern | Từ chối |
| W11 | `{"postalCode":"","weightGrams":1000}` | String rỗng | Từ chối |
| W12 | `{"postalCode":"01234","weightGrams":1000,"role":"admin"}` | Field ngoài schema | Từ chối nếu contract strict |
| M1 | `{"weightGrams":1000}` | Thiếu postalCode | Từ chối |
| M2 | `{"postalCode":"01234"}` | Thiếu weightGrams | Từ chối |
| M3 | `{}` | Thiếu cả hai | Từ chối |
| M4 | `{"postalCode":"01234","weightGrams":null}` | Null thay integer | Từ chối |
| M5 | `{"postalCode":null,"weightGrams":1000}` | Null thay string | Từ chối |
| M6 | `{"postalCode":"01234","weightGrams":1000,"express":null}` | Optional có null | Từ chối theo schema mẫu |

### 4.1. Không dùng một test chung che hai lỗi

Nếu payload đồng thời sai ba trường, kết quả reject chỉ chứng minh **ít nhất một** lỗi được chặn. Để xác định chính xác từng ràng buộc, tạo cases riêng biệt như W1–W12 và M1–M6.

Sau đó có thể bổ sung **combined faults** như:

~~~json
{
  "postalCode": null,
  "weightGrams": "999999999999999999999999",
  "express": ["true"],
  "role": "ADMIN"
}
~~~

Nhưng không thay những test đơn nguyên nhân bằng một payload phức tạp.

### 4.2. JSON number và Java numeric conversion

JSON Schema phân biệt `integer` và `number` về **giá trị số**. Một số validator JSON Schema coi `1000.0` là số nguyên về mặt toán học, trong khi Jackson `JsonNode.isIntegralNumber()` chỉ true với dạng numeric node nguyên.

Nếu ứng dụng muốn từ chối ký pháp `1000.0` dù giá trị bằng 1000, đó là **quy tắc bổ sung ở application boundary** cần được công bố và test riêng, không được khẳng định JSON Schema chuẩn luôn từ chối cách viết đó.

Ngược lại, một giá trị như `1.5` chắc chắn không đạt `type: integer`. Test nên sử dụng giá trị không mơ hồ khi xác minh tuân thủ JSON Schema.

### 4.3. Chú ý overflow và precision

Các payload như:

~~~json
{
  "postalCode": "01234",
  "weightGrams": 999999999999999999999999
}
~~~

phải bị từ chối an toàn, không wrap sang số âm hoặc giá trị nhỏ do ép kiểu sang Java `int`. Kiểm `minimum`, `maximum` **trước** khi chuyển kiểu nguy hiểm, và dùng decoder/validator có giới hạn numeric precision rõ ràng.

### 4.4. Dữ liệu bị trùng key JSON

Một payload có hai `weightGrams`:

~~~json
{
  "postalCode": "01234",
  "weightGrams": 1000,
  "weightGrams": "1000"
}
~~~

có thể được các JSON parsers xử lý khác nhau (giữ key đầu hoặc cuối). Khi strict security là yêu cầu, cân nhắc parser bật duplicate-key detection tại boundary. Test cần đảm bảo không có chuyện gateway và tool service nhìn thấy hai giá trị khác nhau.

Đây là **lỗi parsing/normalization** chứ không chỉ schema validation; đừng chỉ gửi một Map Java đã mất thông tin duplicate keys rồi cho rằng đã test được.

## 5. Tiêm lỗi tên tool không tồn tại

MCP có **phương thức** `tools/call`, và bên trong request có **tên tool** `params.name`. Hai thứ không được nhầm.

### 5.1. Unknown tool name

~~~json
{
  "jsonrpc": "2.0",
  "id": 201,
  "method": "tools/call",
  "params": {
    "name": "quote_shippings",
    "arguments": {
      "postalCode": "01234",
      "weightGrams": 1000
    }
  }
}
~~~

`tools/call` là RPC hợp lệ, nhưng `quote_shippings` không được đăng ký.

Các đặc tả MCP Tools có ví dụ **JSON-RPC protocol error** với `code: -32602` cho một unknown tool. Ví dụ minh họa:

~~~json
{
  "jsonrpc": "2.0",
  "id": 201,
  "error": {
    "code": -32602,
    "message": "Unknown tool: quote_shippings"
  }
}
~~~

**Không hardcode thông điệp nguyên văn cho mọi SDK.** Kiểm thật server đã khóa version; một implementation có thể đặt thông điệp khác hoặc dùng error classification tương đương theo hợp đồng. Tối thiểu phải bảo đảm tên lạ **không thực thi bất kỳ tool nào** và không trả kết quả thành công giả.

### 5.2. Unknown JSON-RPC method khác unknown tool

Request sau có **method** không hỗ trợ:

~~~json
{
  "jsonrpc": "2.0",
  "id": 202,
  "method": "tools/calls",
  "params": {
    "name": "quote_shipping",
    "arguments": {
      "postalCode": "01234",
      "weightGrams": 1000
    }
  }
}
~~~

Đây là lỗi khác với `params.name` sai. JSON-RPC thường dùng `-32601 Method not found` cho một method không được đăng ký.

Không viết một test “unknown tool” rồi thay `method` thành `tools/calls`; nó chỉ kiểm router JSON-RPC, **không kiểm tool registry**.

### 5.3. Các biến thể tên tool cần thử

| Mã | `params.name` | Kỳ vọng |
| --- | --- | --- |
| U1 | `quote_shipping` | Được tìm thấy |
| U2 | `quote_shippings` | Unknown tool |
| U3 | `Quote_Shipping` | Không tự đổi case nếu contract case-sensitive |
| U4 | `quote_shipping ` | Không trim thầm nếu contract không cho phép |
| U5 | `""` | Invalid/unknown name, không gọi handler |
| U6 | `null` | Invalid request params |
| U7 | Vắng `name` | Invalid request params |
| U8 | `123` | Sai kiểu của `name` |
| U9 | `"refund_payment"` không được đăng ký trong test server | Unknown tool, không gọi downstream |
| U10 | Tên tool cũ sau khi rename/redeploy | Unknown tool; client phải refresh discovery |
| U11 | Tên tool đã đăng ký nhưng caller thiếu quyền | Authorization denial, **không nhầm với tool không tồn tại** trong audit |
| U12 | Tên cực dài hoặc chứa control characters | Reject an toàn, giới hạn size/log |

Tùy chính sách chống liệt kê tool nội bộ, response gửi caller có thể không tiết lộ tool tồn tại nhưng thiếu quyền. Tuy vậy audit phía server cần phân biệt **unknown target** và **known-but-forbidden** để điều tra.

### 5.4. Tool catalog có thể thay đổi

Nếu client cache `tools/list` rồi server xóa/đổi tên tool, một lời gọi tên cũ có thể thất bại. Đó có thể là lỗi contract/versioning, không phải lý do cho phép fallback tự động sang tool có side effect gần giống.

Khi server hỗ trợ `notifications/tools/list_changed` hoặc cơ chế cache/discovery của phiên bản hiện hành, client có thể làm mới danh sách. Tuy nhiên, **refresh catalog không tự cấp phép** gọi tool đã đổi quyền; server phải kiểm authorization tại mỗi invocation.

## 6. Lỗi request envelope khác lỗi arguments

Ngoài tên tool và field nghiệp vụ, còn những lỗi ở cấu trúc JSON-RPC:

| Mã | Lỗi | Ý nghĩa |
| --- | --- | --- |
| P1 | JSON text malformed | Không parse được JSON |
| P2 | `jsonrpc` khác `"2.0"` | Sai phiên bản JSON-RPC envelope |
| P3 | `method` vắng | Invalid JSON-RPC request |
| P4 | `method` là `tools/calls` | Method not found |
| P5 | `params` là array thay object | Sai shape lời gọi `tools/call` |
| P6 | `params.name` thiếu | Sai cấu trúc `CallToolRequest` |
| P7 | `params.arguments` là string thay object | Sai cấu trúc arguments |
| P8 | `params.arguments` không có dù tool yêu cầu fields | Từ chối tại request/schema validation theo version |
| P9 | JSON-RPC `id` sai kiểu | Invalid request/ID semantics |
| P10 | Message quá giới hạn kích thước | Từ chối trước xử lý, không OOM |

**Phân biệt lớp:** payload JSON không parse được thường dùng JSON-RPC Parse error `-32700`; request structure sai có thể dùng `-32600 Invalid Request` hoặc `-32602 Invalid params` theo vị trí lỗi; unknown JSON-RPC method dùng `-32601`. Riêng lỗi HTTP transport hoặc authentication có thể bị chặn trước JSON-RPC, nên response không bắt buộc có body JSON-RPC.

Không viết test cứng rằng **mọi** lỗi thuộc nhóm P luôn trả HTTP `400`. STDIO không có HTTP status; Streamable HTTP có thêm quy tắc handshake, headers và transport.

### 6.1. Trường optional trong `CallToolRequest` khác required tool fields

Một số tool không nhận arguments hoặc chấp nhận `arguments: {}`. Việc vắng `arguments` có thể được một SDK xử lý tương đương object rỗng theo version.

Nhưng **tool `quote_shipping`** cần `postalCode` và `weightGrams`, nên request cuối cùng phải bị từ chối nếu chúng không có. Đặt assertion ở **contract đã đăng ký**, không kết luận mọi lời gọi MCP bắt buộc luôn gửi một object arguments có dữ liệu.

### 6.2. Chưa biết version thì chưa nên assert response cụ thể

Với MCP 2025-06-18, ví dụ Tool Call thành công thường có `result.content` và `result.isError` tùy tình huống. Với MCP 2026-07-28, kết quả hoàn chỉnh trên **wire** có thể mang `resultType: "complete"` và yêu cầu các trường `_meta` theo giao thức.

Các JSON minh họa ở trên dùng kiểu **legacy request** để dễ đọc. Nếu test server modern, dùng MCP Client SDK có đúng per-request `_meta`, capabilities và protocol version; nếu thiếu phần đó, một lỗi metadata có thể xảy ra **trước** lỗi arguments mà bạn định tiêm.

**Không đưa thiếu `_meta` vào một test “wrong argument type”**: như vậy không biết bạn đang kiểm cái gì.

## 7. Protocol error và Tool Execution Error

Đặc tả MCP tách hai đường lỗi quan trọng:

1. **JSON-RPC error**: dùng cho vấn đề request/protocol như unknown tool và malformed request.
2. **Tool execution error**: một `tools/call` đã được xử lý như lời gọi tool nhưng thất bại, được báo bằng `result.isError: true` để client/model có thể hiểu và điều chỉnh.

### 7.1. Ví dụ tool execution error

~~~json
{
  "jsonrpc": "2.0",
  "id": 301,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "INVALID_WEIGHT: weightGrams must be between 1 and 30000"
      }
    ],
    "isError": true
  }
}
~~~

Đây là mẫu **lỗi domain/validation trong handler**, không phải bằng chứng rằng mọi JSON Schema violation phải được trả đúng hình thức này.

### 7.2. Vì sao một lỗi sai kiểu có thể đi hai đường?

Một request với `weightGrams: "1000"` có thể bị chặn:

- **Trước handler** bởi validator của `CallToolRequest`/`inputSchema`, kết quả là lỗi protocol.
- **Trong binding/handler** khi SDK chuyển kiểu hoặc service phát hiện input không hợp lệ; lỗi có thể được chuyển thành `CallToolResult.isError` tùy framework.
- **Trước cả MCP** nếu HTTP auth, content type hoặc transport chưa hợp lệ; kết quả là lỗi HTTP/transport.

Do đó nên có **hai loại assertion**:

- **Bất biến chung:** không thành công, không chạy business action, lỗi an toàn và giữ session server hoạt động.
- **Hợp đồng cố định theo build/version:** JSON-RPC error hay `isError`, mã lỗi, nội dung tối thiểu theo chính sách thực tế.

Sau khi khóa Spring AI/MCP Java SDK version, contract test cần **đóng đinh** hình thức lỗi đã quyết định; đừng mãi cho qua mọi kiểu response nếu sản phẩm đã cam kết một error contract cụ thể.

### 7.3. Spring AI `@McpTool` exception behavior

Trong tài liệu Spring AI MCP Server Annotations (các dòng hiện hành được công bố), `RuntimeException` do method `@McpTool` ném có thể được chuyển thành tool-error result để model thấy; declared checked exception có thể lan ra tầng gọi, và `McpError` thuộc protocol được xử lý riêng.

Điều này có nghĩa:

- Không ném raw exception chứa secret, SQL, IP nội bộ hoặc stack trace cho model.
- Không dùng `NullPointerException` làm “validation strategy”.
- Phải chủ động map validation/domain error sang thông báo được kiểm soát.
- Không ngầm coi checked exception là mã JSON-RPC cố định.
- Việc lỗi bị phát hiện **trước method invocation** có thể không đi qua exception handler trong method.

Chính xác cơ chế phụ thuộc version Spring AI và MCP SDK; **đo bằng integration test**, đừng suy từ unit test Java thuần.

### 7.4. Client phải phân biệt errors

Pseudocode:

~~~text
call tools/call
if HTTP 401 or 403:
    authentication/authorization failure
else if JSON-RPC error:
    protocol/request failure
else if result.isError == true:
    tool execution failure
else:
    validate content/structuredContent
    return success
~~~

Không chuyển `isError=true` thành giá trị business thành công. Không đưa JSON-RPC error text trực tiếp vào prompt như dữ liệu đã kiểm chứng. Một unknown tool thường cần sửa cấu hình/discovery, **không** retry vô hạn.

## 8. Spring AI: khai báo một tool có tham số bắt buộc

Ví dụ ở lớp Spring AI MCP Server Annotations:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.stereotype.Component;

// Import @McpTool và @McpToolParam theo package/phiên bản
// Spring AI MCP Server Annotations đang dùng.

@Component
public class ShippingTools {

    private final AtomicInteger businessInvocations =
            new AtomicInteger();

    @McpTool(
        name = "quote_shipping",
        description = "Tính phí vận chuyển dự kiến")
    public String quoteShipping(
            @McpToolParam(
                description = "Mã bưu chính năm chữ số",
                required = true)
            String postalCode,

            @McpToolParam(
                description = "Khối lượng tính bằng gram",
                required = true)
            Integer weightGrams,

            @McpToolParam(
                description = "Có giao hàng nhanh không",
                required = false)
            Boolean express) {

        // Validation ngữ nghĩa bổ sung: không tin binder luôn strict.
        if (postalCode == null
                || !postalCode.matches("[0-9]{5}")) {
            throw new IllegalArgumentException(
                    "INVALID_POSTAL_CODE");
        }
        if (weightGrams == null
                || weightGrams < 1
                || weightGrams > 30000) {
            throw new IllegalArgumentException(
                    "INVALID_WEIGHT");
        }

        businessInvocations.incrementAndGet();

        boolean fast = Boolean.TRUE.equals(express);
        int baseFee = 15000;
        int weightFee = (weightGrams + 999) / 1000 * 3000;
        int expressFee = fast ? 10000 : 0;

        return "VND " + (baseFee + weightFee + expressFee);
    }

    public int invocationCountForTest() {
        return businessInvocations.get();
    }
}
~~~

**Đây là integration skeleton**, không phải project Java hoàn chỉnh. `@McpTool` và `@McpToolParam` được cung cấp theo module annotation tương ứng của Spring AI/MCP SDK; import, auto-registration và cách conversion phụ thuộc dependency version. Để hệ thống production đạt đúng schema ở mục 2, phải:

1. Bật/kiểm scanner phù hợp với server type.
2. Xác minh actual `tools/list[].inputSchema`.
3. Cấu hình JSON Schema validator tại raw arguments boundary nếu cần strict type và `additionalProperties=false`.
4. Kiểm domain rule trước mọi I/O hoặc side effect.
5. Kiểm quyền caller/tenant độc lập với arguments.
6. Test thật tool invocation qua SDK/transport, không chỉ gọi `quoteShipping(...)` bằng Java.

### 8.1. Vì sao dùng `Integer` và `Boolean` thay `int`/`boolean`?

Ở nhiều Java frameworks, một field thiếu có thể khiến primitive mặc định thành `0`/`false`. Khi field `weightGrams` là bắt buộc, dùng `Integer` giúp phát hiện null nếu method được gọi.

Tuy nhiên **nullable Java parameter không tự bảo đảm binding nghiêm ngặt**. Nếu binder ép `"1000"` sang `1000`, method vẫn thấy `Integer 1000`, nên cần schema-level negative tests. Với `Boolean express` optional, method phân biệt vắng (null) với giá trị true/false theo nghiệp vụ.

### 8.2. Counter đặt sau validation

`businessInvocations` tăng **sau** kiểm đầu vào; với invalid arguments, giá trị phải không đổi.

Trong test production, nên quan sát một **fake domain service hoặc repository spy** thay vì chỉ dựa vào counter trong handler. Nếu counter nằm sau khi handler đã gọi external API, test vẫn có thể PASS dù gây side effect trước đó.

## 9. Validation ở lớp JSON thô: một ví dụ độc lập SDK

Để bắt sai kiểu **trước khi Java binder ép kiểu**, có thể kiểm `JsonNode` hoặc dùng thư viện JSON Schema validator thực sự tại boundary. Đoạn sau minh họa **chính sách nghiêm ngặt của ứng dụng** trên JSON thô, không tự tuyên bố là implementation đầy đủ của JSON Schema Draft 2020-12.

~~~java
import java.util.Iterator;
import java.util.Set;

import com.fasterxml.jackson.databind.JsonNode;

record QuoteInput(
        String postalCode,
        int weightGrams,
        boolean express) {}

public final class QuoteArgumentsValidator {

    private static final Set<String> ALLOWED =
            Set.of("postalCode", "weightGrams", "express");

    public QuoteInput validate(JsonNode args) {

        if (args == null || !args.isObject()) {
            throw new IllegalArgumentException(
                    "ARGUMENTS_MUST_BE_OBJECT");
        }

        Iterator<String> names = args.fieldNames();
        while (names.hasNext()) {
            if (!ALLOWED.contains(names.next())) {
                throw new IllegalArgumentException(
                        "UNKNOWN_ARGUMENT");
            }
        }

        JsonNode postal = args.get("postalCode");
        if (postal == null
                || !postal.isTextual()
                || !postal.textValue().matches("[0-9]{5}")) {
            throw new IllegalArgumentException(
                    "INVALID_POSTAL_CODE");
        }

        JsonNode weight = args.get("weightGrams");
        if (weight == null
                || !weight.isIntegralNumber()
                || !weight.canConvertToInt()
                || weight.intValue() < 1
                || weight.intValue() > 30000) {
            throw new IllegalArgumentException(
                    "INVALID_WEIGHT");
        }

        JsonNode express = args.get("express");
        if (express != null && !express.isBoolean()) {
            throw new IllegalArgumentException(
                    "INVALID_EXPRESS");
        }

        return new QuoteInput(
                postal.textValue(),
                weight.intValue(),
                express != null && express.booleanValue());
    }
}
~~~

### 9.1. Trách nhiệm của raw JSON validation

- Bắt `"1000"` là textual, không phải integer.
- Bắt `"false"` là textual, không phải Boolean.
- Bắt field missing bằng `args.get(...) == null`.
- Bắt explicit JSON null vì `NullNode` không đáp ứng `isTextual`/`isIntegralNumber`/`isBoolean`.
- Bắt thừa `role` hoặc `tenantId`.
- Bắt overflow trước khi chuyển sang Java `int`.
- Bắt object/array ở vị trí scalar.
- Tách parsing khỏi business side effects.

### 9.2. Giới hạn rõ ràng

Một validator thủ công như trên có rủi ro **drift khỏi inputSchema** nếu schema công bố thay đổi nhưng code không đổi. Trong production, ưu tiên:

- Một nguồn JSON Schema chính thức và thư viện validation tương thích.
- Kiểm actual generated schema từ `tools/list`.
- Contract test so sánh schema và hành vi của server.
- Thêm validation nghiệp vụ sau schema validation.
- Kiểm duplicate JSON keys ở parser khi cần.
- Không tự cho rằng code `isIntegralNumber()` tương đương tất cả semantics `type: integer` của JSON Schema.

Đoạn trên chủ động chọn một contract kiểu số **nghiêm hơn** ở ranh giới Jackson; nếu client có quyền gửi ký pháp `1000.0` theo JSON Schema, phải sửa cả policy và test để hai bên thống nhất.

## 10. Unit tests bằng JUnit 5

Unit tests xác minh validator thuần trước khi khởi chạy MCP transport.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.*;

class QuoteArgumentsValidatorTest {

    private final ObjectMapper mapper = new ObjectMapper();
    private final QuoteArgumentsValidator validator =
            new QuoteArgumentsValidator();

    private JsonNode json(String source) throws Exception {
        return mapper.readTree(source);
    }

    @Test
    void acceptsRequiredFieldsAndDefaultsExpressToFalse()
            throws Exception {

        QuoteInput result = validator.validate(json(
            "{\"postalCode\":\"01234\",\"weightGrams\":1000}"
        ));

        assertEquals("01234", result.postalCode());
        assertEquals(1000, result.weightGrams());
        assertFalse(result.express());
    }

    @Test
    void acceptsExplicitBoolean() throws Exception {
        QuoteInput result = validator.validate(json(
            "{\"postalCode\":\"01234\","
            + "\"weightGrams\":1000,\"express\":true}"
        ));
        assertTrue(result.express());
    }

    @ParameterizedTest
    @ValueSource(strings = {
        "{\"postalCode\":\"01234\",\"weightGrams\":\"1000\"}",
        "{\"postalCode\":1234,\"weightGrams\":1000}",
        "{\"postalCode\":\"01234\",\"weightGrams\":true}",
        "{\"postalCode\":\"01234\",\"weightGrams\":1.5}",
        "{\"postalCode\":\"01234\",\"weightGrams\":30001}",
        "{\"postalCode\":\"01234\",\"weightGrams\":0}",
        "{\"postalCode\":\"01234\",\"weightGrams\":1000,\"express\":\"false\"}",
        "{\"postalCode\":\"01234\",\"weightGrams\":1000,\"express\":null}",
        "{\"postalCode\":\"01234\",\"weightGrams\":1000,\"role\":\"ADMIN\"}",
        "{\"weightGrams\":1000}",
        "{\"postalCode\":\"01234\"}",
        "{}",
        "{\"postalCode\":null,\"weightGrams\":1000}",
        "{\"postalCode\":\"01234\",\"weightGrams\":null}"
    })
    void rejectsMalformedArguments(String input)
            throws Exception {

        assertThrows(
                IllegalArgumentException.class,
                () -> validator.validate(json(input)));
    }

    @Test
    void rejectsNonObjectArguments() throws Exception {
        assertThrows(IllegalArgumentException.class,
                () -> validator.validate(json("[]")));
        assertThrows(IllegalArgumentException.class,
                () -> validator.validate(json("\"hello\"")));
    }
}
~~~

Các test này cần JUnit Jupiter và `junit-jupiter-params` tương thích với build hiện tại. Code không phải test integration MCP vì nó **chưa gọi `tools/call` thật**.

### 10.1. Test unit nào chưa đủ?

Một test gọi trực tiếp:

~~~java
new ShippingTools().quoteShipping("01234", 1000, false);
~~~

không cho biết:

- `@McpTool` có được scanner đăng ký không.
- `@McpToolParam(required=true)` có sinh đúng `required` trong inputSchema không.
- Bộ deserialize có ép chuỗi số thành integer không.
- Khi tên tool sai, registry có trả JSON-RPC error đúng không.
- Khi handler ném exception, transport serialize error ra sao.
- Client có diễn giải `isError` đúng không.

**Phải có contract và integration tests mới chứng minh được luồng MCP.**

## 11. Contract test: từ `tools/list` đến `tools/call`

Một kịch bản kiểm thử nghiêm túc đi theo thứ tự:

~~~text
1. Khởi động MCP Server bằng transport/phiên bản đích.
2. MCP Client hoàn tất handshake nếu protocol yêu cầu.
3. Gọi tools/list, xử lý pagination.
4. Tìm tool quote_shipping theo name.
5. Assert inputSchema và required fields đúng contract.
6. Gửi một lời gọi hợp lệ; xác nhận success.
7. Gửi riêng từng bad argument case.
8. Gửi unknown tool name.
9. Assert đúng lớp lỗi, không side effects, kết nối vẫn dùng được.
10. Gửi lại một lời gọi hợp lệ để kiểm server phục hồi.
~~~

### 11.1. Kiểm inputSchema trên wire

Pseudocode contract assertions:

~~~text
tool = listAllTools(mcpClient).find(name == "quote_shipping")

assert tool exists exactly once
assert tool.inputSchema.type == "object"
assert required contains "postalCode"
assert required contains "weightGrams"
assert required does not contain "express"
assert properties.postalCode.type == "string"
assert properties.weightGrams.type == "integer"
assert properties.express.type == "boolean"
assert additionalProperties == false (nếu ứng dụng cam kết)
~~~

Nếu generated schema bỏ `additionalProperties=false`, đừng giả vờ strict policy đã tồn tại. Bạn có thể điều chỉnh schema generator, dùng custom schema registration, hoặc thực thi raw argument validator tại boundary rồi test lại.

### 11.2. Tiêm lỗi bằng MCP Client cấp thấp

Các client helpers của Spring AI hoặc MCP Java SDK thường nhận một object request mang `name` và `arguments`. Pseudocode:

~~~text
badCall = {
  name: "quote_shipping",
  arguments: {
    postalCode: "01234",
    weightGrams: "1000"
  }
}

resultOrError = mcpClient.callTool(badCall)

assertRejectedByVersionedContract(resultOrError)
assert no business side effect
~~~

**Đây là pseudocode, không phải chữ ký Java SDK.** Tùy version, client có thể dùng `CallToolRequest` constructor/builder và `McpSyncClient`/`McpAsyncClient`; version hiện đại có thêm envelope metadata. Không nên bịa một import hoặc method rồi coi là integration test chạy được.

### 11.3. Khi high-level client không gửi được payload sai

Một số typed wrappers validate input hoặc encode `arguments` trước khi gửi. Khi cố gửi number dưới dạng string, wrapper có thể chặn ngay phía client. Đây là bằng chứng **client validation** nhưng chưa kiểm server.

Để test server, dùng:

- MCP SDK API cấp thấp có quyền xây `CallToolRequest` với Map/raw JSON.
- Transport test client gửi JSON-RPC frame đúng giao thức nhưng cố ý sai arguments.
- Một fake/proxy nội bộ trong test làm biến đổi **chỉ payload arguments**, giữ các header/session/_meta bắt buộc.

Phải phân biệt:

~~~text
CLIENT_REJECTED_BEFORE_SEND
SERVER_REJECTED_BEFORE_HANDLER
HANDLER_REJECTED_BEFORE_SERVICE
SERVICE_REJECTED_BY_DOMAIN_RULE
~~~

Đừng báo “server an toàn” khi thực tế chỉ có client không cho tạo bad request.

## 12. Kiểm side effects và tính bất biến

Một lời gọi với arguments sai có thể tạo lỗi sau khi business service đã bắt đầu. Do đó cần thêm các assertions bên ngoài response.

### 12.1. Dùng fake service có bộ đếm

Ví dụ một fake service:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class FakeQuoteService {

    private final AtomicInteger invocations =
            new AtomicInteger();

    public String calculate(QuoteInput input) {
        invocations.incrementAndGet();
        return "VND 18000";
    }

    public int count() {
        return invocations.get();
    }
}
~~~

Khi test call invalid:

~~~text
before = fakeQuoteService.count()
send bad MCP tools/call
assert response rejected
assert fakeQuoteService.count() == before
~~~

Với tool ghi, thay counter bằng fake repository, transaction recorder hoặc số rows trong test database:

~~~text
assert payment API calls == 0
assert rows inserted == 0
assert email sent == 0
assert filesystem writes == 0
~~~

### 12.2. Cần đặt checkpoint trước I/O

Nếu handler làm:

~~~text
call external API
validate postalCode
return error
~~~

thì cuối cùng vẫn báo lỗi, nhưng hệ thống đã thực hiện một hành động trước khi validate. Test phải phát hiện.

Thứ tự đúng:

~~~text
verify caller
validate raw request/schema
validate business fields
authorize tool + object
execute business service
sanitize result
respond
~~~

Một vài kiến trúc kiểm authentication trước khi deserialize body vì security filter HTTP xử lý sớm; điều này phù hợp. Mục tiêu là **không phát I/O nghiệp vụ** trước khi request được xác nhận hợp lệ và caller có quyền.

### 12.3. Counter không chứng minh tất cả side effects

Một counter trong Java handler không bắt được:

- I/O trong deserializer hoặc validation hook.
- Network fetch do parser tự phát.
- Ghi log nhạy cảm ngoài ý muốn.
- Một queue job đã được publish trước khi counter tăng.
- Một callback đồng thời khác cùng tài nguyên.

Với critical tool, kiểm bằng **recorder/spy tại chính side-effect boundary**, và chạy test đồng thời.

## 13. Phân biệt case "missing", "null" và "optional"

Ba payload:

~~~json
{}
~~~

~~~json
{"express": null}
~~~

~~~json
{"express": false}
~~~

không có nghĩa giống nhau. Với tool mẫu, cả payload đầu và thứ hai vẫn thiếu required fields. Khi test riêng `express`, luôn gửi đầy đủ `postalCode` và `weightGrams`.

Ví dụ ba trường hợp có thể so sánh đúng:

~~~json
{"postalCode":"01234","weightGrams":1000}
~~~

~~~json
{"postalCode":"01234","weightGrams":1000,"express":null}
~~~

~~~json
{"postalCode":"01234","weightGrams":1000,"express":false}
~~~

Kỳ vọng theo **schema của bài**:

- Vắng `express` → hợp lệ, mặc định false.
- `express: null` → không hợp lệ.
- `express: false` → hợp lệ.

Nếu thư viện/coercion tự chuyển explicit null thành false, một contract test đúng phải **phát hiện sai lệch đó** chứ không chỉ assert được kết quả phí.

## 14. STDIO: tiêm lỗi không làm hỏng luồng JSON-RPC

MCP Server dùng STDIO nhận JSON-RPC qua `stdin` và trả qua `stdout`. Chỗ dễ sai là lỗi handler bị in stack trace ra **stdout**, làm client không parse được frame tiếp theo.

Test STDIO nên:

1. Khởi chạy process bằng cấu hình test, quyền hạn tối thiểu.
2. Gửi handshake theo phiên bản MCP tương thích.
3. Đọc `tools/list` rồi gọi một case hợp lệ.
4. Gửi wrong-type/missing/unknown-tool cases.
5. Assert stdout vẫn là các messages MCP hợp lệ, không có log text xen giữa.
6. Assert stderr có diagnostics đã giảm dữ liệu, không có access token/PII.
7. Gửi tiếp một case hợp lệ **trên cùng phiên**, chứng minh server vẫn sống.
8. Kiểm kết thúc process/cleanup đúng khi test kết thúc.
9. Không chuyển JSON-RPC protocol error thành lỗi shell stdout tùy ý.
10. Tắt auto retry của test client nếu muốn đếm chính xác một bad request.

### 14.1. Một frame lỗi không được phá parser

Trong STDIO, nếu `@McpTool` ném RuntimeException và framework chuyển thành `CallToolResult.isError`, đây vẫn là **JSON-RPC result hợp lệ**. Nếu thư viện in:

~~~text
java.lang.IllegalArgumentException: INVALID_WEIGHT
    at example.ShippingTools.quoteShipping(...)
~~~

vào stdout như text ngoài protocol, client có thể mất đồng bộ. Tránh lỗi này bằng cơ chế logging ra `stderr` và không tự `System.out.println` trong handler/tool.

### 14.2. STDIO không có HTTP 400/500

Đừng dùng HTTP status assertion với STDIO. Chỉ kiểm RPC/error outcome, kết nối/process, business side effects và logs theo đúng transport.

## 15. Streamable HTTP: phân biệt transport, auth và lỗi tool

Ở HTTP transport:

- Cần dùng endpoint thực tế sau context path/reverse proxy.
- Cần header/Accept/Content-Type theo phiên bản và implementation.
- Legacy có handshake/transport sessions theo cấu hình.
- Modern 2026-07-28 có yêu cầu `_meta` và kết quả trên wire khác legacy.
- Xác thực bearer/cookie/TLS theo kiến trúc cụ thể.
- Request có lỗi trước JSON-RPC parser có thể trả lỗi HTTP mà không có `CallToolResult`.

Một negative test phải giữ **mọi yếu tố ngoài biến muốn tiêm lỗi** không đổi.

### 15.1. Ví dụ HTTP request kiểu legacy

Giả sử endpoint `https://mcp.example.test/mcp`, server đã được khởi tạo/đã có session nếu cần. Dùng request JSON-RPC minh họa:

~~~bash
curl -i -X POST "https://mcp.example.test/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -H "Authorization: Bearer <TEST_TOKEN>" \
  --data '{"jsonrpc":"2.0","id":301,"method":"tools/call","params":{"name":"quote_shipping","arguments":{"postalCode":"01234","weightGrams":"1000"}}}'
~~~

`<TEST_TOKEN>` chỉ là placeholder. Không ghi token thật vào shell history/log. Nếu server cần `MCP-Protocol-Version`, `Mcp-Session-Id`, `Origin` hoặc metadata của bản modern, **bổ sung theo transport SDK**; request này không phải một ví dụ đảm bảo chạy đúng trên tất cả MCP versions.

Test có giá trị nhất khi được gửi qua MCP Client SDK compatible đã hoàn tất handshake, sau đó cố tình thay duy nhất `weightGrams` từ number thành string.

### 15.2. Vì sao HTTP 400 chưa đủ?

Một response HTTP `400` có thể do:

- Token/headers sai.
- `Accept` header không hỗ trợ.
- MCP session chưa khởi tạo.
- Thiếu `_meta` trong modern protocol.
- JSON-RPC body malformed.
- Bad tool arguments.

Nếu mục tiêu là kiểm `weightGrams: "1000"`, phải **giữ tất cả các yếu tố khác hợp lệ** và có control request thành công trong cùng môi trường. Test chỉ assert HTTP 400 không chứng minh validator của tool đã được gọi.

### 15.3. Auth errors và tool validation

Nếu token không hợp lệ, Spring Security có thể trả `401` trước khi xử lý bất cứ tool nào. Khi đó test được authentication boundary, **không** test wrong-type arguments.

Tạo hai nhóm riêng:

- **Transport/security tests:** 401/403, invalid headers, session, Origin.
- **Tool negative tests:** request/credential/protocol hợp lệ, chỉ sai `arguments` hoặc `name`.

## 16. MCP 2025 và 2026: tránh false failure

MCP 2025-06-18 và MCP 2026-07-28 không có hoàn toàn cùng envelope/metadata.

| Vấn đề | Legacy 2025-06-18 | Modern 2026-07-28 |
| --- | --- | --- |
| `tools/list` | Liệt kê tools với `inputSchema` | Có `resultType`/cache hints ở wire theo contract |
| `tools/call` | `params.name` và `params.arguments` | Vẫn có các phần chính này và metadata khác |
| `_meta` | Theo đặc tả tương ứng | Các trường `_meta` per-request được yêu cầu |
| Tool complete result | `result.content` / `isError` | Wire complete result có `resultType: "complete"` |
| Unknown tool | Protocol error | Protocol error |
| Validation inside handler | Có thể thành `isError` | Có thể thành `isError` |
| Input-required flow | Không mặc định cho legacy | Có nhánh `input_required` khi được hỗ trợ |
| Client API | Legacy SDK types/lifecycle | Modern SDK có API/envelope khác |

**Không thêm `resultType` vào JSON-RPC error object** theo suy luận từ success result. Với protocol error, response có `error` thay vì `result`.

Khi test:

1. Khóa Spring AI BOM và MCP Java SDK.
2. Cấu hình rõ protocol/transport.
3. Ghi lại version trong report.
4. Dùng SDK client thực tạo metadata bắt buộc.
5. Tiêm đúng **một biến thể lỗi** trên mỗi test.
6. Cập nhật fixtures khi nâng protocol và xác minh khác biệt có chủ đích.
7. Không mặc định SDK API expose raw `resultType`; một số SDK consume envelope trước khi trả object cho ứng dụng.

### 16.1. Tool not found khác capability absent

Nếu MCP Server không quảng bá `tools` capability hoặc client chưa hoàn tất discovery/handshake, `tools/call` có thể bị từ chối **trước registry lookup**.

Test unknown tool phải đảm bảo:

- Server thực sự hỗ trợ tools.
- Tool `quote_shipping` xuất hiện trong `tools/list` với đúng phiên bản/identity.
- Caller đủ quyền gọi known tool.
- Chỉ `params.name` của request lỗi được đổi sang tên chưa đăng ký.

Nếu không, test sẽ không cô lập được hành vi “tool không tồn tại”.

## 17. Tích hợp với Spring AI ChatClient và mô hình giả

MCP Tools có thể được đưa vào Spring AI `ChatClient` qua `ToolCallbackProvider`:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.tool.ToolCallbackProvider;

public ChatClient buildClient(
        ChatModel model,
        ToolCallbackProvider mcpTools) {

    return ChatClient.builder(model)
            .defaultToolCallbacks(mcpTools)
            .build();
}
~~~

Đây là **ví dụ đăng ký provider**, không phải một negative test đầy đủ. Nếu dùng LLM thật với prompt “hãy gọi tool sai kiểu”, mô hình có thể tự sửa arguments, không gọi tool hoặc tạo một câu trả lời khác, khiến test khó lặp lại.

### 17.1. Tách hai mục tiêu kiểm thử

| Loại test | Cần chứng minh | Kỹ thuật |
| --- | --- | --- |
| MCP contract test | Server reject wrong-type/missing/unknown tool | Gửi request xác định qua MCP Client |
| ChatClient integration test | Ứng dụng xử lý tool error thành phản hồi an toàn | Fake/stub `ChatModel` trả tool call cố định |
| Prompt robustness test | Model thường chọn arguments hợp lệ | LLM thật, đánh giá xác suất/thống kê riêng |
| Security boundary test | Không ghi dữ liệu khi input sai | Fake service/DB/HTTP recorder |

**Không dùng LLM thật làm test chính để chứng minh validation của server.** Một model mạnh có thể tự tránh tạo input lỗi, khiến bug server không bao giờ bị kích hoạt trong test.

### 17.2. Kịch bản deterministic fake model

Một `ChatModel` stub/test double có thể tạo ý định:

~~~text
Assistant tool-call:
  name = quote_shipping
  arguments = {
      "postalCode": "01234",
      "weightGrams": "1000"
  }
~~~

Sau đó:

1. `ChatClient` dispatch tool callback.
2. MCP Client gửi request tới server.
3. Server từ chối input theo hợp đồng.
4. Client nhận error ở đúng tầng.
5. Ứng dụng không đưa raw exception/PII vào prompt tiếp theo.
6. Model stub chỉ nhận thông báo lỗi đã được lọc hoặc ứng dụng dừng flow theo policy.
7. Không gửi tool call mới tự động nếu chưa được phép.
8. Business service không bị gọi.

Tên class/method dùng để tạo synthetic `AssistantMessage.ToolCall` thay đổi theo Spring AI version; trong bài này **không bịa implementation fake ChatModel**. Chọn testing API có thật từ dependency đã khóa hoặc viết test double phù hợp interface thực tế.

### 17.3. Client chưa tìm thấy tool khác server báo unknown tool

Một `ToolCallbackProvider` có thể không công bố `quote_shippings` với `ChatClient`, khiến yêu cầu fail **ngay phía host** trước khi MCP Server nhận gì. Điều đó chưa kiểm registry của server.

Với unknown tool, phải có **hai test riêng**:

- Host/ChatClient từ chối gọi tool không được cấp vào callback set.
- MCP Server từ chối `tools/call` trực tiếp với name chưa đăng ký.

Tránh tuyên bố cả hai đều PASS chỉ bằng một test provider.

## 18. Ma trận integration/failure tests

Chia tests theo từng lớp để có bằng chứng rõ ràng.

### 18.1. Input type và field validation

| Mã | Fault injection | Assertion quan trọng |
| --- | --- | --- |
| I1 | `weightGrams="1000"` | Không ép kiểu thành business success |
| I2 | `postalCode=1234` | Không mất số 0 đầu/mặc định |
| I3 | `express="false"` | Không ép string sang Boolean |
| I4 | `weightGrams=true` | Không ép Boolean sang integer |
| I5 | `weightGrams=[1000]` | Không ép array sang scalar |
| I6 | `postalCode={}` | Không ép object sang string |
| I7 | `weightGrams=1.5` | Không nhận fraction cho integer |
| I8 | `weightGrams=0` | Minimum enforced |
| I9 | `weightGrams=30001` | Maximum enforced |
| I10 | `postalCode="12AB4"` | Pattern enforced |
| I11 | Missing `postalCode` | Reject trước service |
| I12 | Missing `weightGrams` | Reject trước service |
| I13 | Missing cả hai | Không dùng default tùy tiện |
| I14 | Required field là `null` | Reject theo type |
| I15 | Optional `express` vắng | Success với false |
| I16 | Optional `express=null` | Reject nếu không nullable |
| I17 | Extra `role="ADMIN"` | Không cấp quyền; strict reject |
| I18 | Numeric overflow cực lớn | Không wrap/truncate |
| I19 | Duplicate JSON keys | Parser policy nhất quán |
| I20 | Arguments là array/string | Reject request shape |

### 18.2. Unknown tool và JSON-RPC protocol

| Mã | Fault injection | Assertion quan trọng |
| --- | --- | --- |
| N1 | `quote_shippings` | Unknown tool, không invoke |
| N2 | `Quote_Shipping` | Không tự case-fold nếu contract không cho |
| N3 | Tên có trailing whitespace | Không tự remap sang known tool |
| N4 | Empty name | Invalid/unknown, không invoke |
| N5 | Missing `params.name` | Protocol-level rejection |
| N6 | `params.name=123` | Invalid request params |
| N7 | `method="tools/calls"` | Method not found, khác unknown tool |
| N8 | Malformed JSON | Parse failure, không crash |
| N9 | Missing `jsonrpc` hoặc `method` | Invalid envelope |
| N10 | Name của tool cũ sau upgrade | Reject và refresh catalog theo policy |
| N11 | Tool tồn tại nhưng caller không quyền | Không thực thi, audit phân loại đúng |
| N12 | Unknown tool name cực dài | Bounded input/log, không OOM |

### 18.3. Transport, phục hồi và bảo mật

| Mã | Fault injection | Assertion quan trọng |
| --- | --- | --- |
| F1 | Gửi invalid call rồi valid call cùng session | Server còn hoạt động |
| F2 | Gửi hàng loạt invalid calls liên tiếp | Không leak memory/threads |
| F3 | 20 requests invalid đồng thời | Không trộn request IDs |
| F4 | STDIO handler ném RuntimeException | stdout vẫn chỉ có MCP messages |
| F5 | HTTP sai token | 401 được phân biệt validation error |
| F6 | HTTP thiếu MCP metadata/handshake | Không nhầm với wrong-type args |
| F7 | Client typed wrapper chặn trước gửi | Báo CLIENT_REJECTED, không gắn nhãn server PASS |
| F8 | SDK hiện đại `resultType`/`_meta` | Đúng envelope phiên bản |
| F9 | Error message có raw exception/PII | Client/model không thấy secrets |
| F10 | Retry policy gặp invalid params | Không retry request vô ích |
| F11 | Caller tenant A dùng arguments chứa tenant B | Không tăng quyền |
| F12 | Tool ghi reject trước side effect | DB/queue/email calls = 0 |
| F13 | Server đổi schema lúc chạy/nâng SDK | Contract regression được phát hiện |
| F14 | LLM fake tạo sai field rồi nhận error | ChatClient fallback an toàn |
| F15 | Tool list pagination/caching | Client tìm đúng name/schema |
| F16 | Unknown tool sau danh sách đổi | Refresh có kiểm soát, không gọi tool khác nguy hiểm |

### 18.4. Assertion ưu tiên

Một negative test tối thiểu cần:

~~~text
response is rejected
AND no business side effect
AND error is safe and bounded
AND server remains healthy
AND request ID/transport state is not corrupted
~~~

Khi team có một **error contract đã khóa**, thêm assertions chính xác:

~~~text
error channel == JSON_RPC_ERROR (hoặc TOOL_ERROR đã định)
error code == expected by this protocol version
error message class == VALIDATION_ERROR / UNKNOWN_TOOL
no sensitive data
~~~

Không bỏ qua kênh lỗi chỉ vì `assertRejected` cho phép cả hai. Assertion lỏng chỉ phù hợp cho test khám phá/đa phiên bản; release contract test nên stricter.

## 19. Chiến lược thực thi và tổ chức test

### 19.1. Tách test suites theo tốc độ và mục tiêu

| Bộ test | Chạy khi nào | Mục tiêu |
| --- | --- | --- |
| Unit validator tests | Mỗi commit | Type, required, range, null, extra |
| Annotation/schema tests | Mỗi commit/CI | `tools/list` khớp contract |
| MCP wire contract tests | CI | JSON-RPC/SDK error semantics |
| Transport tests STDIO/HTTP | CI hoặc pipeline chuyên dụng | Không hỏng session/framing |
| ChatClient fake-model tests | CI | Error propagation/fallback |
| Security + side-effect tests | CI/staging | Không bypass/không ghi dữ liệu |
| LLM evaluation | Định kỳ trước release | Model chọn tool/arguments tốt, không thay validator |
| Dependency compatibility tests | Khi nâng Spring AI/MCP SDK | Bắt regression schema/error |

### 19.2. Test data độc lập và có thể lặp lại

Không dùng đơn hàng thật, token thật, service tài chính thật hoặc external API production. Dùng:

- Fake domain service với call counter.
- Test database/transaction rollback.
- Stub HTTP server ghi số lần request.
- Identity Provider giả hoặc JWT test issuer.
- In-process MCP Server hoặc process STDIO test.
- Static fixtures cho known good/known bad.
- Một `ChatModel` stub deterministic khi test ChatClient.
- Unique correlation ID/test invocation ID để đối chiếu logs.

**Không dùng dữ liệu ngẫu nhiên không seed** cho những test cần tái hiện bug chính xác. Property-based fuzzing có thể bổ sung nhưng phải lưu seed của case thất bại.

### 19.3. Kiểm giới hạn tài nguyên

Input cực dài hoặc nhiều bad requests liên tục có thể làm hệ thống bị DoS. Đặt giới hạn:

- HTTP request body/STDIO message size.
- Depth của JSON object.
- Số fields và độ dài string.
- Timeout parsing/validation.
- Concurrent requests và rate limiting.
- Log size và masking.
- Error-message length.
- Retry policy: không retry `invalid params` hoặc unknown tool.

Dùng fuzzing trong sandbox/test infrastructure để tránh gây tải ngoài ý muốn lên môi trường thật.

## 20. Các lỗi thiết kế thường gặp

| Anti-pattern | Vì sao nguy hiểm | Hướng khắc phục |
| --- | --- | --- |
| Chỉ dựa vào model tạo arguments chuẩn | Model có thể sai hoặc bị prompt injection | Server-side schema + domain validation |
| Cho Jackson ép `"1000"` thành 1000 không kiểm | Che lỗi contract | Validate raw JSON + strict coercion policy |
| Primitive `int` mặc định 0 cho missing required | Lỗi bị che/giá trị không hợp lệ | Nullable input + required validation |
| Chỉ test bad JSON mà không test valid call | Có thể endpoint luôn fail | Positive control trong cùng môi trường |
| Gửi sai token cùng bad arguments | Không cô lập validation | Giữ auth/protocol hợp lệ |
| Test unknown tool bằng `method="tools/calls"` | Chỉ test unknown JSON-RPC method | Dùng `method="tools/call"` với name lạ |
| Chỉ assert lỗi text | Service có thể đã thực thi | Assert side effects = 0 |
| Chỉ dùng high-level client có validation sẵn | Không kiểm server | Low-level MCP request/fault injector |
| Hardcode JSON-RPC `-32602` cho mọi lỗi | Không phân biệt error channel/SDK | Lock version và test contract |
| Trả raw `NullPointerException` cho model | Lộ thông tin + khó khôi phục | Map lỗi an toàn, rõ, có giới hạn |
| Auto retry unknown tool | Tên sai không tự thành đúng | Refresh discovery theo policy hoặc dừng |
| Retry toàn bộ `ChatClient.prompt().call()` | Có thể lặp tool ghi | Tách tool action/idempotency |
| Tin `params.arguments.role` | Model tự nâng quyền | Verified principal + ACL |
| Đổi tool schema mà không kiểm `tools/list` | Contract có thể lệch code | Schema snapshot/structural assertions |
| Log JSON-RPC body đầy đủ | Rò token/PII | Masking và audit tối thiểu |
| Gửi log debug ra stdout STDIO | Hỏng framing MCP | Logging ra stderr |

## 21. Bài thực hành: MCP Server xử lý sai arguments an toàn

**Bối cảnh:** Xây dựng Spring Boot MCP Server có `quote_shipping` và một tool khác `create_shipping_label` (tool ghi), tích hợp MCP Client vào Spring AI `ChatClient`.

**Yêu cầu thực hành:**

1. Khóa Spring AI BOM/MCP Java SDK và chọn một transport STDIO hoặc Streamable HTTP; ghi rõ protocol version.
2. Đăng ký `quote_shipping` bằng `@McpTool`/`@McpToolParam` hoặc registration API phù hợp SDK.
3. Công bố `inputSchema` với `postalCode` string 5 số, `weightGrams` integer 1..30000, `express` Boolean optional và `additionalProperties=false`.
4. Kiểm actual `tools/list`, không dựa vào schema mong muốn viết trong tài liệu.
5. Cài raw JSON validation để chống ép kiểu im lặng; cài domain validation riêng cho giới hạn nghiệp vụ.
6. Thêm fake service và recorder để đếm lần tính phí/tạo label.
7. Test ít nhất hai positive controls: đủ fields và thiếu `express`.
8. Tiêm wrong-type cases W1–W12, missing/null cases M1–M6, assert reject trước business I/O.
9. Tiêm unknown tool `quote_shippings` và unknown JSON-RPC method `tools/calls`, kiểm chúng là hai loại lỗi khác nhau.
10. Kiểm JSON-RPC error vs `isError` theo build thực tế; không hardcode kênh lỗi mà chưa kiểm.
11. Với STDIO, test stdout framing và xử lý request tiếp sau một lỗi; với HTTP, đảm bảo headers/session/auth đúng khi tiêm lỗi.
12. Tạo một fake/stub `ChatModel` sinh tool-call `weightGrams="1000"`, xác minh host/client phản ứng an toàn.
13. Gọi `create_shipping_label` bằng input sai và test DB/queue/email recorder đều không thay đổi.
14. Kiểm caller không thể tự gửi `role="ADMIN"` hay `tenantId` khác để vượt quyền.
15. Tạo 20 bad requests đồng thời và xác nhận request/response IDs đúng, không lộ context giữa users.
16. Test error messages không chứa stack trace, private hostnames, token hoặc dữ liệu khách hàng.
17. Bật test ngược sau khi sửa tất cả lỗi: lời gọi `quote_shipping` hợp lệ vẫn hoạt động.
18. Chạy ma trận I1–I20, N1–N12, F1–F16 trong CI, thêm cases về schema và policy ứng dụng.

**Tiêu chí hoàn thành:** mọi payload sai kiểu/thiếu trường/null/trường ngoài schema bị xử lý theo contract, không âm thầm ép kiểu; tên tool chưa đăng ký bị từ chối bởi server; các lỗi được phân biệt đúng tầng; không có side effects khi input bị chặn; không làm hỏng phiên MCP; `ChatClient` không diễn giải lỗi thành phí vận chuyển đã xác nhận.

## 22. Câu hỏi tự kiểm tra

**1.** `weightGrams: "1000"` khác `weightGrams: 1000` thế nào?  
**Đáp án:** Giá trị đầu là JSON string, giá trị sau là number. Theo hợp đồng `integer` của bài, string phải bị từ chối; không nên âm thầm ép kiểu.

**2.** Nếu thiếu `postalCode` nhưng Java method nhận String null, vậy input có hợp lệ?  
**Đáp án:** Không. `postalCode` nằm trong `required`; null/missing phải bị chặn theo schema và validation.

**3.** `express` không bắt buộc có nghĩa `express: null` được phép?  
**Đáp án:** Không. Optional là có thể vắng; null chỉ hợp lệ khi schema khai nhận null.

**4.** Tại sao phải test `tools/list` trước khi tiêm lỗi?  
**Đáp án:** Để xác minh tool được đăng ký và inputSchema thực sự công bố; tránh test nhầm một contract do mình tưởng tượng.

**5.** Khác nhau giữa `method: "tools/calls"` và `params.name: "quote_shippings"`?  
**Đáp án:** Trường hợp đầu sai JSON-RPC method; trường hợp sau dùng method hợp lệ nhưng tên tool không tồn tại.

**6.** Unknown tool thường xuất hiện ở kênh lỗi nào?  
**Đáp án:** Theo đặc tả MCP Tools, unknown tool là protocol error; các ví dụ dùng JSON-RPC error `-32602`. Cần kiểm thông điệp cụ thể theo SDK.

**7.** Có phải mọi input schema violation đều trả `CallToolResult.isError: true`?  
**Đáp án:** Không. Nó có thể bị chặn ở protocol/schema layer hoặc trong handler; test phải biết vị trí và contract của server phiên bản cụ thể.

**8.** Nếu HTTP trả 400 cho bad arguments, đã chứng minh server validation đúng chưa?  
**Đáp án:** Chưa. Có thể do Content-Type, session, authorization hoặc metadata sai. Cần positive control và giữ những điều kiện khác hợp lệ.

**9.** Nếu high-level MCP Client tự từ chối payload sai, có đủ chứng minh MCP Server an toàn?  
**Đáp án:** Không. Phải gửi raw/low-level request hợp lệ về giao thức nhưng sai arguments để kiểm server.

**10.** Vì sao phải kiểm side effects bằng recorder?  
**Đáp án:** Server có thể gọi database/HTTP/queue rồi mới báo lỗi. Response lỗi đúng không chứng minh chưa thực hiện hành động.

**11.** Nên dùng model thật để test lỗi sai kiểu không?  
**Đáp án:** Dùng model giả/stub để tạo tool-call xác định cho integration test; model thật phù hợp evaluation riêng, không bảo đảm tạo lỗi lặp lại.

**12.** Vì sao không retry mã lỗi unknown tool hoặc invalid params?  
**Đáp án:** Cùng lời gọi vẫn sai. Cần sửa schema/name/discovery thay vì lặp lại; với tool ghi còn có nguy cơ side effect trùng.

**13.** Một optional Boolean trong Java nên dùng `boolean` hay `Boolean`?  
**Đáp án:** Dùng `Boolean` giúp thấy null/missing và xử lý default rõ, nhưng vẫn cần schema validation để từ chối explicit null nếu contract yêu cầu.

**14.** Tại sao STDIO cần test request hợp lệ sau request lỗi?  
**Đáp án:** Để xác nhận lỗi không làm hỏng stdout framing, parser hoặc phiên MCP đang chạy.

**15.** `role: "ADMIN"` trong arguments có thể cấp quyền không?  
**Đáp án:** Không. Đó là dữ liệu client/model kiểm soát, không phải verified principal hoặc authority.

## Tài liệu đối chiếu

- MCP Specification — Tools (2025-06-18): https://modelcontextprotocol.io/specification/2025-06-18/server/tools
- MCP Specification — Tools (2026-07-28): https://modelcontextprotocol.io/specification/2026-07-28/server/tools
- Spring AI Reference — MCP Server Annotations: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-server.html
- Spring AI Reference — MCP Client Boot Starter: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html
- MCP Java SDK — Official Documentation: https://java.sdk.modelcontextprotocol.io/
- JSON Schema — Understanding JSON Schema: https://json-schema.org/understanding-json-schema/
- JUnit 5 — User Guide: https://junit.org/junit5/docs/current/user-guide/

**Lưu ý phiên bản:** Các ví dụ JSON-RPC chính trong bài theo phong cách MCP legacy để tập trung vào arguments. Khi triển khai Spring AI/MCP Java SDK modern 2026-07-28, phải sử dụng đúng request `_meta`, version negotiation và wire result discriminators; một số APIs/annotation packages thay đổi theo BOM. Khóa version, kiểm actual `tools/list` và test với MCP Client thật trước khi đưa kết luận về error code hoặc exception mapping.

## Ghi nhớ

**Tiêm lỗi arguments sai kiểu, thiếu trường và tool không tồn tại** là cách chứng minh MCP Server có ranh giới hợp đồng vững chắc khi mô hình hoặc client gửi request không đúng. Bộ kiểm thử cần kết hợp **positive control**, kiểm `tools/list.inputSchema`, gửi bad `tools/call` ở tầng thấp, phân biệt **unknown JSON-RPC method** với **unknown tool name**, kiểm JSON-RPC `error` và `CallToolResult.isError` theo SDK thực tế, và đặc biệt xác minh **không có side effects** khi request bị từ chối. Cần giữ handshake, authentication và transport metadata hợp lệ để cô lập đúng lỗi; đồng thời kiểm server tiếp tục hoạt động, không rò thông tin và `ChatClient` không tự chế kết quả thành công. Unit tests đảm bảo validator đúng, contract tests đảm bảo wire/schema đúng, integration tests và test nhiều tenant bảo đảm hệ thống an toàn khi lỗi xảy ra trong thực tế.

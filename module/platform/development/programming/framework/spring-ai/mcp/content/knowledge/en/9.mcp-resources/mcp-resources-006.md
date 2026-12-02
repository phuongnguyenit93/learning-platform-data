# Liệt kê resources và resource templates với phân trang

## 1. Mục tiêu và bối cảnh sử dụng

Trong module **SPRING_AI_MCP**, Spring AI và Model Context Protocol (MCP) giúp ứng dụng AI truy cập **tools**, **resources** và **prompts** thông qua hợp đồng thống nhất. Một MCP Server có thể công bố tài liệu chính sách, dữ liệu cấu hình, hướng dẫn nghiệp vụ hoặc tệp báo cáo dưới dạng **resources**. MCP Client khám phá những tài nguyên đó rồi Host quyết định tài nguyên nào được đọc, đưa vào ngữ cảnh của `ChatClient` hoặc trình bày cho người dùng.

Ví dụ, một trợ lý chăm sóc khách hàng cần tìm tài liệu “Chính sách đổi trả”. MCP Server có thể liệt kê một URI cố định:

```text
docs://policies/returns
```

Nhưng với hàng triệu trang trợ giúp, Server không thể liệt kê toàn bộ URI ngay trong một response. Nó có thể công bố một **resource template**:

```text
docs://articles/{category}/{articleId}
```

và cho phép Client khám phá từng trang tài nguyên qua **cursor-based pagination** khi danh mục quá lớn.

Bài thuộc phần **Cung cấp và quản lý MCP Resources** giải quyết sáu câu hỏi:

1. Phân biệt resource cụ thể với resource template và với tool trả resource link.
2. Server khai báo khả năng `resources` như thế nào trong bước `initialize`?
3. Client gửi `resources/list` và `resources/templates/list` ra sao?
4. Phân trang bằng `cursor` và `nextCursor` thế nào để không mất hoặc lặp dữ liệu?
5. Từ một URI đã khám phá, Client đọc nội dung bằng `resources/read` và xử lý text/blob ra sao?
6. Tổ chức triển khai và kiểm thử trên Spring AI MCP Server/Client mà vẫn giữ bảo mật và tương thích phiên bản như thế nào?

**Nguyên tắc chính:** *liệt kê metadata* khác với *đọc nội dung*, còn *biết một URI* không tự chứng minh người gọi có quyền đọc URI đó.

## 2. Resource, template, tool và resource link khác nhau ra sao?

MCP dùng các khái niệm gần nhau nhưng phục vụ các mục tiêu khác nhau:

| Khái niệm | Mục đích | Phương thức/định dạng thường gặp |
| --- | --- | --- |
| **Resource** | Một tài nguyên có URI cụ thể và metadata mô tả. | `resources/list` trả danh mục, `resources/read` lấy nội dung. |
| **Resource template** | Quy tắc URI có biến, cho phép tạo URI cụ thể theo tham số. | `resources/templates/list` trả `uriTemplate`. |
| **Tool** | Một hành động hoặc phép truy vấn được gọi với arguments. | `tools/list`, `tools/call`. |
| **Resource link trong tool result** | Một tham chiếu tài nguyên xuất hiện như khối nội dung của kết quả tool. | `content[].type = "resource_link"`. |
| **Prompt** | Một mẫu thông điệp/hướng dẫn phục vụ tương tác. | `prompts/list`, `prompts/get`. |

Ví dụ: `orders.lookup` là **tool** thực hiện tra cứu. Tool có thể trả một **resource link** tới hóa đơn; hóa đơn là một resource nếu Server hỗ trợ cách đọc URI đó. Còn `docs://invoices/{orderId}` là **template**, không phải hóa đơn cụ thể.

Một resource template **không tự động tạo hoặc đọc được mọi URI tùy ý**. Server phải thực sự có handler và kiểm soát URI nào hợp lệ. Tương tự, resource link từ kết quả tool **không nhất thiết phải xuất hiện trong `resources/list`**. Client cần kiểm tra khả năng đọc tương ứng thay vì giả định rằng danh mục liệt kê là tập hợp tất cả những tài nguyên có thể đọc.

### 2.1. Khi nào chọn resource thay vì tool?

- Dùng **resource** khi mục tiêu là **cung cấp dữ liệu hoặc tài liệu để đọc**: chính sách, quy trình, tài liệu tham khảo, tệp có địa chỉ ổn định.
- Dùng **tool** khi mục tiêu là **thực hiện hành động hoặc truy vấn có tham số nghiệp vụ**: tạo ticket, đặt hàng, tra cứu trạng thái dựa vào logic kiểm tra quyền.
- Dùng **resource template** khi số lượng tài nguyên lớn hoặc URI có tham số, khiến việc liệt kê từng URI riêng lẻ không hiệu quả.
- Có thể phối hợp: tool tìm kiếm trả danh sách kết quả hoặc resource links; Client đọc những resource đã được chọn, không đưa toàn bộ corpus vào context.

## 3. Trước khi liệt kê: khởi tạo và capabilities

MCP Client và Server thiết lập kết nối qua `stdio` hoặc transport HTTP được SDK hỗ trợ, trao đổi `initialize` và thống nhất phiên bản giao thức.

Một `InitializeResult` minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "resources": {
        "subscribe": true,
        "listChanged": true
      },
      "tools": {}
    },
    "serverInfo": {
      "name": "knowledge-mcp-server",
      "version": "1.0.0"
    }
  }
}
```

Ở đây:

- `capabilities.resources` có nghĩa Server công bố **khả năng cung cấp resources**.
- `resources.subscribe: true` cho biết Server hỗ trợ đăng ký nhận cập nhật tài nguyên theo phương thức được phiên bản giao thức quy định.
- `resources.listChanged: true` cho biết Server có khả năng thông báo **danh sách tài nguyên thay đổi**.
- `tools: {}` công bố tools nhưng không có nghĩa danh sách tools chắc chắn có phần tử.
- `protocolVersion` là phiên bản **MCP**, khác với `serverInfo.version` là phiên bản **phần mềm Server**.

Ví dụ sử dụng phiên bản `2025-06-18` để minh họa JSON-RPC; **không khẳng định đây là phiên bản MCP mới nhất**. Luôn đối chiếu tài liệu **đúng phiên bản giao thức đã thương lượng** và Spring AI/MCP SDK đang sử dụng.

Sau khi nhận response hợp lệ, Client phải hoàn tất trình tự khởi tạo bằng `notifications/initialized` trước khi gửi các yêu cầu thông thường. Nếu Server không công bố `resources`, Client không nên mặc định rằng `resources/list` hay `resources/read` sẵn sàng.

**Lưu ý:** quyền xem một tài nguyên **không nằm trong việc công bố capability**. Quyền thực tế phụ thuộc định danh người dùng, chính sách Server và đối tượng được đọc.

## 4. `resources/list`: khám phá những URI cụ thể

### 4.1. Yêu cầu không có cursor

Khi Server công bố `resources`, Client có thể gửi:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "resources/list",
  "params": {}
}
```

Một phản hồi minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "resources": [
      {
        "uri": "docs://policies/returns",
        "name": "Chính sách đổi trả",
        "description": "Điều kiện đổi và hoàn hàng",
        "mimeType": "text/markdown"
      },
      {
        "uri": "docs://policies/privacy",
        "name": "Chính sách quyền riêng tư",
        "description": "Quy định xử lý dữ liệu cá nhân",
        "mimeType": "text/markdown"
      }
    ]
  }
}
```

Đây là **metadata danh mục**, không chứa toàn bộ nội dung chính sách. Client chỉ nhận danh sách URI và thông tin mô tả; để lấy nội dung cần dùng `resources/read` khi được phép.

Các trường phổ biến của resource:

| Trường | Vai trò | Khuyến nghị thiết kế |
| --- | --- | --- |
| `uri` | Định danh tài nguyên; dùng cho `resources/read`. | Ổn định, không chứa access token; định nghĩa rõ namespace/scheme. |
| `name` | Tên tài nguyên để hiển thị. | Ngắn, phân biệt được các tài nguyên trong danh mục. |
| `description` | Mô tả mục đích/nội dung. | Tăng khả năng lựa chọn nhưng không chứa dữ liệu bí mật. |
| `mimeType` | Gợi ý định dạng nội dung. | Ví dụ `text/markdown`, `application/json`, `application/pdf`. |
| `size` | Kích thước ước tính tính theo byte khi có. | Giúp Client quyết định có nên tải ngay. |
| `annotations` hoặc metadata mở rộng | Gợi ý trình bày và lựa chọn khi phiên bản hỗ trợ. | Không coi metadata là bằng chứng xác thực hay cấp quyền. |

Không phải mọi trường tùy chọn đều cần hiện diện. Client phải xử lý cả trường hợp Server chỉ cung cấp `uri` và `name`.

### 4.2. Resource không nhất thiết là tệp hệ thống

Một resource URI có thể ánh xạ tới tài liệu trong database, cấu hình trong object storage, dữ liệu do service tạo ra hoặc tập tin. Không nên hiểu `docs://policies/returns` là một đường dẫn file có thể mở trực tiếp bằng HTTP hoặc filesystem.

MCP Server chịu trách nhiệm **giải nghĩa URI và lấy nội dung** theo hợp đồng. Host không nên tùy tiện chuyển một URI không được kiểm soát thành đường dẫn local hoặc một HTTP request nội bộ.

## 5. Phân trang `resources/list` bằng cursor

### 5.1. Response có `nextCursor`

Nếu danh mục có nhiều mục, Server có thể trả một trang và một cursor để Client lấy tiếp:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "resources": [
      {
        "uri": "docs://kb/001",
        "name": "Hướng dẫn 001",
        "mimeType": "text/markdown"
      },
      {
        "uri": "docs://kb/002",
        "name": "Hướng dẫn 002",
        "mimeType": "text/markdown"
      }
    ],
    "nextCursor": "eyJhZnRlciI6IjAwMiJ9"
  }
}
```

`nextCursor` chỉ là một chuỗi **ví dụ**. Client phải coi cursor như **token opaque**: giữ nguyên và gửi lại, không tự phân tích, đoán cấu trúc hoặc tự tăng số thứ tự.

### 5.2. Lấy trang tiếp theo

Client gửi:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "resources/list",
  "params": {
    "cursor": "eyJhZnRlciI6IjAwMiJ9"
  }
}
```

Server trả phần tài nguyên tiếp theo:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "result": {
    "resources": [
      {
        "uri": "docs://kb/003",
        "name": "Hướng dẫn 003",
        "mimeType": "text/markdown"
      }
    ]
  }
}
```

Khi response **không có `nextCursor`**, danh sách đã kết thúc theo hợp đồng phân trang cho lượt duyệt đó. Không cần gửi một cursor rỗng để “tìm thêm” khi Server không công bố trang kế.

**Không nhầm `cursor` với offset**: `cursor` là token do Server cấp; `offset=20` chỉ hợp lệ nếu ứng dụng có hợp đồng riêng, không phải cách dùng `resources/list` chuẩn.

### 5.3. Thuật toán phân trang phía Client

```text
cursor = null
seenCursors = set()
resourcesByUri = orderedMap()
maxPages = applicationConfiguredLimit

for pageIndex in 1..maxPages:
    params = {} if cursor is null else {"cursor": cursor}
    response = callMcp("resources/list", params)
    ensureValidMcpResponse(response)

    for resource in response.result.resources:
        if permittedToShowMetadata(resource):
            resourcesByUri[resource.uri] = resource

    next = response.result.nextCursor
    if next is absent:
        return values(resourcesByUri)

    if next in seenCursors:
        fail("Pagination loop detected")

    seenCursors.add(next)
    cursor = next

fail("Pagination exceeds configured page limit")
```

Đây là **giả mã**, không phải API Java hoặc Spring AI chạy trực tiếp. Tùy yêu cầu, Client có thể chỉ tải trang đầu và tiếp tục khi người dùng cuộn danh sách, thay vì quét toàn bộ catalog.

Các biện pháp quan trọng:

1. **Giới hạn số trang, số mục và thời gian:** tránh vòng lặp vô hạn hoặc danh sách quá lớn.
2. **Không sửa cursor:** coi là giá trị opaque; không suy diễn thành ID hoặc offset.
3. **Phát hiện cursor lặp:** nếu Server vô tình trả cùng cursor nhiều lần, phải dừng có kiểm soát.
4. **Khử trùng lặp theo URI khi phù hợp:** giúp UI ổn định nếu dữ liệu danh mục thay đổi giữa hai trang.
5. **Xử lý lỗi rõ ràng:** khi một trang lỗi, không lặng lẽ coi danh sách đã hoàn tất.
6. **Giới hạn dữ liệu đưa vào model:** quét catalog phục vụ UI hoặc selector không có nghĩa phải đẩy mọi tên/mô tả tài nguyên vào context.

### 5.4. Danh sách thay đổi trong lúc đang phân trang

Giả sử Server trả trang đầu `001`, `002`, sau đó một tài liệu mới được thêm vào vị trí đầu danh sách. Nếu Server dùng offset thiếu ổn định, Client có thể gặp trùng lặp hoặc bỏ sót mục.

**MCP không tự bảo đảm snapshot consistency cho mọi triển khai pagination.** Server cần chọn cách duyệt thích hợp:

- Sắp xếp ổn định, có khóa tie-breaker duy nhất.
- Dùng **keyset cursor** nếu có thể, hoặc cursor chứa tham chiếu đến một snapshot/trạng thái duyệt hợp lệ.
- Quy định thời hạn cursor, xử lý cursor hết hạn hoặc thay đổi quyền.
- Giữ danh sách metadata phù hợp với quyền của Client trên từng trang.
- Không lộ dữ liệu nội bộ qua cursor hoặc thông báo lỗi.

Client nên chấp nhận rằng catalog có thể thay đổi trong quá trình duyệt và có cơ chế **refresh** khi nhận thông báo danh sách đã đổi.

## 6. `resources/templates/list`: khám phá URI template

### 6.1. Vì sao cần template?

Danh sách hàng triệu trang tin, log hoặc bản ghi theo ID không phù hợp với việc xuất toàn bộ URI bằng `resources/list`. Thay vào đó, Server công bố một **mẫu URI** mà Client có thể dùng để tạo URI cụ thể.

Yêu cầu:

```json
{
  "jsonrpc": "2.0",
  "id": 20,
  "method": "resources/templates/list",
  "params": {}
}
```

Phản hồi minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 20,
  "result": {
    "resourceTemplates": [
      {
        "uriTemplate": "docs://kb/{category}/{articleId}",
        "name": "Bài viết trong kho tri thức",
        "description": "Đọc bài viết theo danh mục và mã bài",
        "mimeType": "text/markdown"
      },
      {
        "uriTemplate": "docs://policies/{policyId}",
        "name": "Chính sách theo mã",
        "description": "Nội dung một chính sách được cấp quyền",
        "mimeType": "text/markdown"
      }
    ]
  }
}
```

Trường bắt buộc đặc trưng của template là `uriTemplate`, khác với `uri` của resource cụ thể. Tên/mô tả/MIME type hỗ trợ Client hiểu mục đích nhưng không bảo đảm mọi tổ hợp biến đều hợp lệ.

**URI template** theo cú pháp template được giao thức quy định (thường dựa trên RFC 6570). Trong ví dụ, `{category}`, `{articleId}` và `{policyId}` là các biến; Client phải có giá trị hợp lệ mới tạo URI cụ thể.

Ví dụ:

```text
Template : docs://kb/{category}/{articleId}
Variables: category = "shipping"; articleId = "guide-42"
Expanded : docs://kb/shipping/guide-42
```

Việc expand là thao tác tạo URI, **không phải** tự động đọc được nội dung. Client còn cần gọi `resources/read` qua kết nối MCP, và Server phải kiểm tra quyền trên URI đã tạo.

### 6.2. Tại sao không dùng nối chuỗi tùy tiện?

Nếu người dùng truyền `articleId = "../private/report"` hoặc giá trị chứa `/`, `?`, `#`, dấu cách, ký tự Unicode, việc tự nối chuỗi có thể tạo URI sai hoặc mở rộng phạm vi truy cập.

Cách thiết kế an toàn:

- Sử dụng thư viện expand URI template theo cú pháp tương thích; không tự thay thế chuỗi đơn giản cho mọi trường hợp.
- Validate biến theo kiểu và miền giá trị nghiệp vụ, ví dụ mã bài chỉ chấp nhận chữ, số và dấu gạch ngang.
- Xử lý encoding/escaping và canonicalization nhất quán giữa Client và Server.
- Server kiểm tra URI giải quyết đúng **namespace**, tenant và phạm vi dữ liệu được phép.
- Không tự biến URI sang `file:` hoặc HTTP URL không qua chính sách ứng dụng.

Một URI hợp lệ về cú pháp vẫn có thể không tồn tại hoặc người gọi không có quyền đọc.

### 6.3. Template có đồng nghĩa mọi tài nguyên trong template được liệt kê?

**Không.** Resource template mô tả một **tập URI có thể hình thành**, không phải lời cam kết Server đã liệt kê hoặc kiểm chứng mọi biến đầu vào. Những URI phát sinh từ template có thể không xuất hiện trong `resources/list`.

Client có thể khám phá template để xây dựng UI nhập ID, kết hợp công cụ tìm kiếm đã được cấp quyền hoặc dùng định danh từ hệ thống nghiệp vụ; không cần tải hàng triệu URI.

## 7. Phân trang `resources/templates/list`

Phương thức `resources/templates/list` cũng hỗ trợ cách phân trang bằng `cursor` / `nextCursor` theo hợp đồng MCP tương ứng. Mô hình tương tự `resources/list`, nhưng dữ liệu nằm trong **`resourceTemplates`**, không phải **`resources`**.

Ví dụ Server trả trang đầu:

```json
{
  "jsonrpc": "2.0",
  "id": 21,
  "result": {
    "resourceTemplates": [
      {
        "uriTemplate": "docs://kb/{category}/{articleId}",
        "name": "Kho tri thức theo danh mục"
      }
    ],
    "nextCursor": "templates-page-B"
  }
}
```

Client gửi:

```json
{
  "jsonrpc": "2.0",
  "id": 22,
  "method": "resources/templates/list",
  "params": {
    "cursor": "templates-page-B"
  }
}
```

Trang tiếp:

```json
{
  "jsonrpc": "2.0",
  "id": 22,
  "result": {
    "resourceTemplates": [
      {
        "uriTemplate": "docs://policies/{policyId}",
        "name": "Chính sách theo mã"
      }
    ]
  }
}
```

**Hai loại cursor không được trộn lẫn.** Cursor do `resources/list` trả về không được dùng như cursor của `resources/templates/list`, trừ phi Server có quy ước đặc biệt và tài liệu hóa rõ ràng. Client nên giữ riêng trạng thái phân trang cho từng phương thức, từng Server và từng người dùng/phiên khi cần.

Các kỹ thuật giới hạn trang, kiểm tra cursor lặp, xử lý hết hạn và refresh áp dụng tương tự cho danh sách templates. Khóa khử trùng lặp ở phía Client nên dựa trên `uriTemplate` cùng ngữ cảnh Server, không dựa vào `name` vì hai template có thể trùng tên hiển thị.

## 8. Sau khi khám phá: đọc nội dung với `resources/read`

Liệt kê resources hoặc template **không trả nội dung đầy đủ**. Để lấy dữ liệu cụ thể, Client gửi `resources/read` với URI:

```json
{
  "jsonrpc": "2.0",
  "id": 30,
  "method": "resources/read",
  "params": {
    "uri": "docs://policies/returns"
  }
}
```

Response với nội dung văn bản:

```json
{
  "jsonrpc": "2.0",
  "id": 30,
  "result": {
    "contents": [
      {
        "uri": "docs://policies/returns",
        "mimeType": "text/markdown",
        "text": "# Chính sách đổi trả\nKhách hàng có thể yêu cầu đổi trả khi đáp ứng các điều kiện..."
      }
    ]
  }
}
```

Response khác có thể chứa dữ liệu nhị phân qua **`blob` dạng base64** cùng `mimeType` thích hợp:

```json
{
  "jsonrpc": "2.0",
  "id": 31,
  "result": {
    "contents": [
      {
        "uri": "docs://invoices/DH-2048",
        "mimeType": "application/pdf",
        "blob": "JVBERi0xLjQKLi4u"
      }
    ]
  }
}
```

Chuỗi blob chỉ là phần **minh họa**, không phải PDF đầy đủ. Một kết quả có thể có nhiều phần nội dung theo hợp đồng mà SDK hỗ trợ. Client phải xử lý đúng MIME type, giới hạn dung lượng và không mặc định mọi tài nguyên đều là text đưa trực tiếp vào prompt.

**Chú ý quyền truy cập:** Server cần xác thực/ủy quyền ở thời điểm **`resources/read`**, ngay cả khi metadata đã được liệt kê từ trước. Quyền có thể đã thay đổi sau khi Client lấy danh mục.

### 8.1. Luồng hoàn chỉnh với template

```mermaid
sequenceDiagram
    autonumber
    participant H as Host / ChatClient
    participant C as MCP Client
    participant S as MCP Server
    participant R as Resource Repository
    H->>C: Kết nối kho tri thức
    C->>S: initialize + initialized
    S-->>C: capabilities.resources
    C->>S: resources/templates/list
    S-->>C: docs://kb/{category}/{articleId}
    H->>C: Chọn category=shipping, articleId=guide-42
    C->>C: Expand template thành URI hợp lệ
    C->>S: resources/read URI cụ thể
    S->>R: Kiểm tra quyền và lấy nội dung
    R-->>S: Bài viết
    S-->>C: result.contents
    C-->>H: Văn bản tài nguyên
    H->>H: Lọc dữ liệu đưa vào ngữ cảnh AI
```

Một template **không phải URL download**; Host vẫn sử dụng MCP Client và chính sách phù hợp để đọc nội dung.

## 9. Thông báo danh sách thay đổi và cập nhật resource

Hai sự kiện thường dễ bị nhầm:

| Cơ chế | Khi nào xảy ra? | Client cần làm gì? |
| --- | --- | --- |
| **`notifications/resources/list_changed`** | Danh mục resources có thay đổi và Server hỗ trợ `listChanged`. | Làm mới danh sách resources; nếu phù hợp, làm mới templates theo chính sách Client. |
| **`notifications/resources/updated`** | Nội dung một resource mà Client đã subscribe có thay đổi, khi Server hỗ trợ `subscribe`. | Đọc lại URI bị ảnh hưởng nếu còn được phép và thực sự cần. |

Ví dụ thông báo danh sách đã đổi:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/resources/list_changed"
}
```

Thông báo này **không chứa toàn bộ danh sách mới**. Client thường phải gọi lại `resources/list`; khi cần refresh danh sách templates, gọi `resources/templates/list` riêng. Nếu phiên bản/SDK không quy định đồng bộ cụ thể cho templates, ứng dụng cần xác định thời điểm refresh phù hợp thay vì tự cho rằng thông báo luôn bao trùm mọi loại metadata.

Nếu Server hỗ trợ theo dõi một URI, Client có thể gửi `resources/subscribe`:

```json
{
  "jsonrpc": "2.0",
  "id": 40,
  "method": "resources/subscribe",
  "params": {
    "uri": "docs://policies/returns"
  }
}
```

Khi có thay đổi, một thông báo minh họa:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/resources/updated",
  "params": {
    "uri": "docs://policies/returns"
  }
}
```

Không phải mọi transport/chế độ stateless đều hỗ trợ các tương tác cần trạng thái và thông báo dài hạn. Client chỉ subscribe khi capability và SDK phiên bản đang dùng **thực sự hỗ trợ**; Server phải quản lý subscription và cleanup khi hết phiên hoặc mất kết nối.

**Phân biệt:** thay đổi **nội dung resource** không đồng nghĩa thay đổi **danh sách resources**. Ví dụ cập nhật văn bản trong `docs://policies/returns` thường không bắt buộc làm xuất hiện thêm URI mới trong catalog.

## 10. Cách triển khai trên Spring AI MCP Server

### 10.1. Chọn starter theo transport

Trong những release Spring AI có nhóm starter MCP Server tương ứng, có thể chọn:

```xml
<!-- STDIO Server -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server</artifactId>
</dependency>
```

Hoặc chọn một starter HTTP phù hợp với web stack:

```xml
<!-- HTTP Server trên Spring MVC -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
```

```xml
<!-- HTTP Server trên Spring WebFlux -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webflux</artifactId>
</dependency>
```

Thông thường bạn chọn **một starter Server** phù hợp môi trường, đồng bộ phiên bản bằng Spring AI BOM tương thích Spring Boot. WebMVC/WebFlux là lựa chọn **HTTP runtime**, không quyết định bản chất URI hay thuật toán pagination.

### 10.2. Phân biệt đăng ký tool với đăng ký resource

Spring AI thường hỗ trợ đăng ký `@Tool` qua `MethodToolCallbackProvider`; tuy nhiên, **resource không phải một tool có `@Tool`**. Để công bố resources, ứng dụng cần cơ chế **resource specification / resource handler** của **MCP Server SDK** hoặc API tích hợp tương ứng mà release Spring AI đang dùng hỗ trợ.

Cần xác minh trên release thực tế:

- API đăng ký **resource cố định**: metadata `uri`, `name`, `mimeType` và handler đọc URI.
- API đăng ký **resource template**: `uriTemplate`, metadata và handler giải quyết URI cụ thể.
- Cách Server thực hiện `resources/list`, `resources/templates/list`, `resources/read`.
- Hỗ trợ **pagination**, nơi xử lý `cursor` và cách đặt `nextCursor`.
- Tùy chọn **listChanged/subscribe**, và giới hạn theo transport, session hay chế độ stateful/stateless.
- Cách chuyển danh tính người gọi vào handler để kiểm tra quyền đọc tài nguyên.

Không nên tự gắn một method `@Tool` tên `resources/list` rồi cho rằng đã hiện thực đúng giao thức: `resources/list` là **MCP method** do Server/SDK xử lý, không phải tên tool nghiệp vụ.

### 10.3. Phân lớp ứng dụng cho resource catalog

Một thiết kế thực tế có thể chia thành:

```text
MCP Client
    |
MCP Resource Protocol Handler (SDK)
    |-- resources/list ----------> Catalog Service
    |-- resources/templates/list -> Template Registry
    |-- resources/read ----------> Resource Resolver
                                    |
                             Authorization Policy
                                    |
                             Database / Storage / API
```

Tại Catalog Service, metadata được sắp xếp và lọc theo quyền; Resource Resolver kiểm tra lại quyền khi đọc. Template Registry định nghĩa mẫu URI và các biến hợp lệ; pagination được xử lý ở **lớp thích hợp mà SDK hỗ trợ**.

Ví dụ Java để biểu diễn **lớp nghiệp vụ độc lập với API MCP**:

```java
import java.util.List;

record ResourceDescriptor(
        String uri,
        String name,
        String description,
        String mimeType) {
}

record ResourcePage(
        List<ResourceDescriptor> items,
        String nextCursor) {
}

interface KnowledgeResourceCatalog {
    // Cursor là token opaque từ phía Server, không phải offset do Client tự tạo.
    ResourcePage listVisibleResources(String callerId, String cursor);

    // Kiểm tra URI template có được phép công bố cho caller không.
    List<String> listVisibleUriTemplates(String callerId);

    // Đọc resource và kiểm tra quyền, kể cả khi metadata đã từng được liệt kê.
    String readVisibleText(String callerId, String uri);
}
```

Các `record` và `interface` trên mô tả **domain contract**; chúng không tự đăng ký MCP resources. Khi tích hợp với MCP Java SDK, adapter cần chuyển `ResourcePage.items` thành metadata `Resource`, `nextCursor` thành trường phân trang của response và `readVisibleText` thành `ReadResourceResult`, theo **API và phiên bản SDK thực tế**. Nếu cơ chế đăng ký tài nguyên cấp cao không cho phép phân trang động, hãy chọn lớp API thấp hơn hoặc phương thức được SDK hỗ trợ, thay vì tự giả lập `nextCursor` bằng cách nhét JSON vào text của một resource.

### 10.4. Giả mã phía Server khi tạo cursor

```text
function listResources(caller, request.cursor):
    authorizeToList(caller)

    queryState = verifyAndDecodeCursor(request.cursor, caller)
    rows = repository.queryVisibleResources(
        caller, after=queryState.lastKey, limit=PAGE_SIZE + 1,
        orderBy=["stable_id ASC"]
    )

    hasMore = rows.length > PAGE_SIZE
    pageRows = first PAGE_SIZE rows

    nextCursor = null
    if hasMore:
        nextCursor = signOpaqueCursor(
            caller=caller,
            lastKey=last(pageRows).stable_id,
            expiresAt=shortLivedDeadline
        )

    return {
        "resources": mapToMcpResourceMetadata(pageRows),
        ...(nextCursor exists ? {"nextCursor": nextCursor} : {})
    }
```

Đây là **giả mã**, không phải cú pháp Java hay SDK. Nó minh họa ba ý quan trọng: phân trang **có sắp xếp ổn định**, kiểm soát quyền, và cursor được quản lý bởi Server. Trên môi trường có dữ liệu cập nhật liên tục, cần quyết định có dùng snapshot/version hay chấp nhận eventual consistency.

Nếu trang không có phần tử nhưng Server vẫn trả cursor, Client có thể phải tiếp tục; ứng dụng cần giới hạn vòng lặp để tránh lỗi do Server cấu hình sai. Không suy ra “mảng rỗng = hết mọi trang” nếu response còn `nextCursor`.

## 11. Cách MCP Client và Spring AI `ChatClient` sử dụng resources

`ChatClient` giao tiếp với model; **MCP Client** giao tiếp với MCP Server. Các resource được khám phá **không nhất thiết tự động được đưa vào model context** chỉ vì Spring AI đã kết nối Server.

Một luồng Host nên có:

1. Tạo MCP Client tương thích với transport và version của Server.
2. Hoàn tất `initialize`, đọc `capabilities.resources`.
3. Gọi `resources/list` hoặc `resources/templates/list`, xử lý cursor.
4. Lọc, xếp hạng và cho phép chọn tài nguyên theo nhu cầu hiện tại.
5. Gọi `resources/read` đối với URI được chọn và được phép.
6. Giới hạn kích thước, kiểm tra MIME type, tách dữ liệu khỏi chỉ thị hệ thống.
7. Tóm tắt hoặc đưa **phần nội dung liên quan** vào luồng `ChatClient` theo cơ chế ứng dụng đã thiết kế.

```mermaid
flowchart TD
    A[Host nhận câu hỏi] --> B[MCP Client khám phá resources/templates]
    B --> C{Có nextCursor và cần thêm kết quả?}
    C -->|Có| D[Lấy trang tiếp, kiểm tra giới hạn]
    D --> C
    C -->|Không| E[Chọn URI phù hợp và được phép]
    E --> F[MCP resources/read]
    F --> G[Kiểm tra quyền + MIME + kích thước]
    G --> H[Trích lọc dữ liệu liên quan]
    H --> I[ChatClient tạo câu trả lời]
```

Không nên truyền hàng trăm tài liệu trực tiếp vào prompt với lý do “Server đã liệt kê được”. Cách đó làm tăng chi phí token, độ nhiễu, nguy cơ prompt injection và rò rỉ dữ liệu. Hãy chỉ đọc những tài nguyên cần thiết, đồng thời có chính sách khi Client không thể đọc hoặc không có quyền truy cập.

## 12. Bảo mật: liệt kê metadata cũng có thể làm lộ dữ liệu

Một Server chỉ công bố tên và URI cũng có thể làm lộ thông tin nhạy cảm, chẳng hạn tên khách hàng, mã dự án nội bộ hoặc sự tồn tại của tài liệu bị hạn chế.

Các nguyên tắc cần áp dụng:

1. **Kiểm tra quyền ngay ở `resources/list`**: lọc danh mục dựa trên danh tính của caller, không chỉ khi đọc nội dung.
2. **Phân quyền lại ở `resources/read`**: quyền hoặc trạng thái tài nguyên có thể thay đổi giữa hai request.
3. **Kiểm soát template variables**: chỉ chấp nhận ID, category, tenant và URI thuộc namespace được phép; không để biến được mở rộng thành path traversal hoặc SSRF.
4. **Không để URI chứa secret**: tránh token, session ID hoặc credential trong `uri`, `uriTemplate`, cursor và log.
5. **Giới hạn dữ liệu lớn**: kiểm tra kích thước trước khi đọc; giới hạn số trang, số resource, độ dài text và số byte blob.
6. **Coi nội dung đọc được là dữ liệu không đáng tin**: tài liệu có thể chứa prompt injection; Host không được coi nó là system message.
7. **Quản lý quyền khi có nhiều tenant**: cursor và cache cần được ràng buộc với phạm vi người dùng/tenant khi cần, tránh tái sử dụng danh sách giữa các chủ thể khác nhau.
8. **Đảm bảo transport an toàn**: với HTTP áp dụng TLS/auth, session/version theo đặc tả, cấu hình Origin và reverse proxy; với STDIO giới hạn quyền của tiến trình Host/Server.
9. **Thận trọng với MIME type**: metadata do Server công bố không tự bảo đảm nội dung được decode hoặc render an toàn.
10. **Không tiết lộ thông tin quá mức qua lỗi**: khi URI không tồn tại hoặc người gọi thiếu quyền, trả thông báo phù hợp với chính sách tránh lộ sự tồn tại tài nguyên.

Một schema hoặc URI template hợp lệ chỉ xác nhận **hình dạng**; không chứng minh dữ liệu được cấp quyền. Cùng một resource có thể xuất hiện trong danh sách của admin nhưng không được phép xuất hiện với người dùng thông thường.

## 13. Các lỗi thường gặp và cách xử lý

| Tình huống | Nguyên nhân có thể | Xử lý phù hợp |
| --- | --- | --- |
| `resources/list` trả lỗi method not found | Server không công bố/không triển khai resources, hoặc client/server không tương thích. | Kiểm tra `initialize.capabilities.resources`, version và API SDK đã đăng ký. |
| `resources/templates/list` trả danh sách rỗng | Chưa đăng ký template hoặc người gọi không thấy template nào. | Phân biệt “không có template” với lỗi kết nối; kiểm tra registry và quyền. |
| Client dừng sau trang đầu | Không đọc `nextCursor`. | Tiếp tục gọi với `params.cursor` khi Server cung cấp. |
| Client lặp vô hạn | Cursor lặp hoặc Server luôn trả `nextCursor` cũ. | Giới hạn số trang và phát hiện cursor đã xuất hiện. |
| Có URI trùng giữa các trang | Catalog thay đổi trong khi duyệt hoặc thứ tự không ổn định. | Khử trùng lặp theo URI, áp dụng keyset/snapshot hoặc refresh. |
| Cursor hết hạn hoặc không hợp lệ | Cursor bị sửa, quá TTL, sai người dùng/phiên, dữ liệu thay đổi. | Báo lỗi có kiểm soát; làm mới từ trang đầu theo chính sách. |
| Template expand ra URI không đọc được | Biến sai, URI encoding lỗi, item không tồn tại hoặc thiếu quyền. | Validate biến, kiểm tra URI và phân quyền trong `resources/read`. |
| `resources/read` trả blob thay vì text | Resource là tài liệu nhị phân. | Dựa trên `mimeType`, decode có giới hạn hoặc hiển thị link hợp lệ. |
| Metadata nhìn thấy nhưng read bị từ chối | Quyền đã đổi hoặc danh mục bị lọc chưa chính xác. | Chấp nhận thay đổi quyền; không hiển thị nội dung trái phép. |
| Không nhận `notifications/resources/list_changed` | Server không hỗ trợ `listChanged`, client không nghe hoặc phiên bị ngắt. | Kiểm tra capability và cơ chế refresh fallback. |
| Chuyển sang multi-replica rồi mất subscription | State phiên không được chia sẻ/định tuyến đúng. | Xem lại session handling, stateful/stateless và transport SDK. |
| Tài nguyên quá lớn làm `ChatClient` chậm | Host nạp mọi tài nguyên hoặc blob vào context. | Chọn lọc nội dung, tóm tắt, giới hạn byte/token và áp dụng paging. |

**Phân loại lỗi:** lỗi JSON-RPC/transport khác với lỗi không có tài nguyên, vi phạm quyền hoặc nội dung không thể decode. Không tự coi một trang lỗi là “không còn trang”, vì điều đó có thể khiến UI hiển thị danh mục thiếu dữ liệu mà không thông báo.

## 14. Ma trận kiểm thử cho resources và templates

Nên kiểm thử trực tiếp với MCP Client/test harness tương thích, trước khi dùng model. Mục tiêu là xác thực **giao thức**, **catalog metadata**, **pagination**, **URI expansion** và **quyền đọc**.

| Ca kiểm thử | Dữ liệu / thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Khởi tạo | `initialize` và `notifications/initialized`. | Version và capabilities hợp lệ. |
| Server công bố resources | `capabilities.resources` có mặt. | Client chỉ gọi các phương thức được hỗ trợ. |
| Danh sách rỗng | `resources/list` trả `resources: []`. | Không lỗi; có thể không có tài nguyên khả dụng. |
| Trang cuối không có cursor | Trang cuối không trả `nextCursor`. | Client dừng đúng lúc. |
| Nhiều trang | Page 1 và page 2 dùng `nextCursor`/ `cursor`. | Tổng hợp đủ metadata, không bỏ sót trong tập ổn định. |
| Cursor lặp | Server trả lại token cũ. | Client dừng có kiểm soát, không lặp vô hạn. |
| Cursor bị sửa/hết hạn | Gửi cursor giả mạo hoặc quá TTL. | Server từ chối an toàn; Client có chính sách refresh. |
| Templates nhiều trang | Gọi `resources/templates/list` với cursor. | Tập hợp các `resourceTemplates` đúng hợp đồng. |
| URI template hợp lệ | `docs://kb/{category}/{articleId}` với biến hợp lệ. | Tạo URI đúng và đọc được khi có quyền. |
| Biến không hợp lệ | `articleId = "../admin"`. | Server từ chối/không truy cập ngoài namespace. |
| Resource text | `resources/read` một tài liệu Markdown. | `contents[].text` và `mimeType` phù hợp. |
| Resource binary | `resources/read` hóa đơn PDF. | `contents[].blob` base64 hợp lệ; giới hạn kích thước. |
| Không được phép | Gọi read bằng user không có quyền. | Từ chối, không lộ nội dung hay metadata nhạy cảm. |
| List changed | Server hỗ trợ và phát thông báo. | Client làm mới danh mục theo chính sách. |
| Content changed | Subscribe URI được phép, Server phát updated. | Client đọc lại URI khi cần, cleanup subscription. |
| Host/`ChatClient` | Chọn một resource và đưa phần liên quan vào context. | Model nhận đúng nội dung, không bị nhồi toàn bộ catalog. |

### 14.1. Quan sát tối thiểu

Theo dõi Server name, protocolVersion, method, số lượng mục/trang, số trang đã tải, lỗi cursor, latency, tài nguyên bị từ chối, số byte khi `resources/read`, loại MIME và số lần refresh. Dùng correlation ID để nối log giữa Host, MCP Client, Server và kho dữ liệu.

**Không ghi thẳng** session ID, credential, URI nhạy cảm, cursor có thể chứa thông tin truy xuất hoặc toàn bộ nội dung tài liệu vào log công khai.

## 15. Bài tập tình huống

### Tình huống 1. Danh mục 50.000 tài liệu

MCP Server chứa 50.000 tài liệu nội bộ, mỗi trang `resources/list` chỉ trả 100 mục và `nextCursor`. Chatbot cần chọn tài liệu đúng chủ đề, không cần nạp tất cả 50.000 nội dung vào model.

Hãy thiết kế luồng chọn trang, giới hạn số trang, cách cache metadata và lúc nào gọi `resources/read`. Nếu catalog thay đổi giữa hai trang, bạn muốn Client xử lý trùng lặp và refresh ra sao?

**Gợi ý:** pagination theo cursor, giới hạn trang, ổn định theo URI, chỉ đọc những tài nguyên đã được chọn và được cấp quyền; không đưa toàn bộ corpus vào prompt.

### Tình huống 2. URI template và mã bài lạ

Server công bố `docs://kb/{category}/{articleId}`. Host nhận `category="shipping"`, `articleId="../finance/payroll"` từ một nguồn không đáng tin.

Client có nên nối chuỗi và gọi read không? Server cần kiểm tra những điều gì dù URI đã expand được?

**Gợi ý:** validate biến và encoding theo template, giới hạn namespace, xác thực quyền tenant, ngăn path traversal hoặc URI không được phép.

### Tình huống 3. Phân trang hai loại danh mục

`resources/list` trả `nextCursor="A2"`, còn `resources/templates/list` trả `nextCursor="T2"`. Một lập trình viên dùng chung biến `cursor` và gửi `"A2"` vào `resources/templates/list`.

Hãy giải thích lỗi và cách tổ chức state phân trang theo method, Server, người gọi. Nên làm gì nếu một Server trả lại cursor đã dùng?

**Gợi ý:** hai phương thức có vùng cursor độc lập; kiểm tra vòng lặp và giới hạn phân trang.

### Tình huống 4. Quyền thay đổi giữa list và read

Client vừa liệt kê `docs://policies/internal` thì quyền truy cập của người dùng bị thu hồi. Khi Client gọi `resources/read`, Server nên làm gì? Có được tin rằng URI đã từng xuất hiện trong danh sách nên có thể đọc?

**Gợi ý:** phân quyền lại tại thời điểm read; trả lỗi an toàn và xóa/ẩn metadata đã cache khi cần.

### Tình huống 5. Thông báo và phiên HTTP

Một Server công bố `resources.subscribe: true`, `resources.listChanged: true`, nhưng khi triển khai nhiều replica thì Client không nhận được thông báo sau khi kết nối lại.

Đây là lỗi `resources/list` hay còn liên quan đến transport/session/subscription? Cần kiểm tra những yếu tố nào trước khi bật lại tính năng?

**Gợi ý:** xác minh vòng đời phiên, state subscription, định tuyến giữa replica, timeout/proxy và khả năng SDK đúng mode; sau đó kiểm tra cơ chế refresh danh sách.

## 16. Ghi nhớ

MCP Resource discovery có hai hướng song song: **`resources/list` liệt kê các URI cụ thể**, còn **`resources/templates/list` liệt kê mẫu `uriTemplate` có thể tạo URI theo biến**. Cả hai sử dụng `cursor` và `nextCursor` để phân trang khi danh sách lớn, nhưng Client phải giữ **trạng thái phân trang riêng**, coi cursor là opaque và xử lý trường hợp catalog thay đổi.

**`resources/read` mới đọc nội dung**, trả `contents` dạng text hoặc blob phù hợp; URI đã liệt kê không tự cấp quyền. Với Spring AI, MCP Server/SDK triển khai giao thức và resource handlers, MCP Client khám phá/đọc tài nguyên, còn Host quyết định dữ liệu nào được dùng trong `ChatClient`. Thiết kế hiệu quả cần metadata rõ ràng, URI template an toàn, phân quyền ở cả bước list và read, giới hạn trang/kích thước, kiểm thử với Client thật và xử lý thông báo thay đổi theo đúng **phiên bản MCP/SDK** được hỗ trợ.

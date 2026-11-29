# Xử lý resource không tồn tại, dữ liệu quá lớn và quyền đọc

> **Mục tiêu:** Thiết kế và kiểm thử MCP Server trả về **Resource** một cách đúng đắn khi URI không tồn tại, nội dung vượt ngân sách kích thước/ngữ cảnh hoặc người gọi không đủ quyền. Người học hiểu sự khác nhau giữa khám phá qua `resources/list` và đọc qua `resources/read`; biết áp dụng kiểm tra quyền ở phía Server, chuẩn hóa lỗi, giới hạn bộ nhớ và không đưa dữ liệu nhạy cảm ngoài phạm vi cho phép vào `ChatClient`.

**Ngữ cảnh học tập:** Bài thuộc chương **Cung cấp và quản lý MCP Resources** của module **SPRING_AI_MCP**. Module khảo sát cách Spring AI sử dụng Model Context Protocol (MCP) để ứng dụng AI truy cập **tools, resources và prompts** qua hợp đồng thống nhất, tích hợp với `ChatClient`, chọn STDIO/HTTP, xác thực/phân quyền và kiểm thử tình huống lỗi. Chủ đề ở đây tập trung vào **bảo vệ việc đọc resource** — một thao tác trông như chỉ đọc nhưng vẫn có thể gây lộ dữ liệu, quá tải Server hoặc tràn ngữ cảnh model nếu thiết kế thiếu kiểm soát.

## 1. Tình huống thực tế: trợ lý đọc tài liệu nội bộ

Một doanh nghiệp muốn trợ lý AI hỗ trợ nhân viên đọc quy trình xử lý đơn hàng. MCP Server công bố các resource:

```text
docs://handbook/shipping/overview
docs://handbook/shipping/returns
docs://handbook/finance/refund-policy
```

Người dùng hỏi: “Quy trình đổi trả mới nhất là gì?”. Host dùng MCP Client đọc resource tương ứng rồi chuyển phần nội dung thích hợp cho model để soạn câu trả lời.

Ba tình huống phải có phương án xử lý riêng:

1. **Không tồn tại:** URI tài liệu đã bị xóa, đổi tên hoặc do Client tự suy diễn nên không có trong nguồn.
2. **Quá lớn:** Resource trỏ tới báo cáo 80 MB hoặc một tập tin PDF dài; đọc toàn bộ có thể làm cạn bộ nhớ, tăng độ trễ và vượt ngữ cảnh model.
3. **Không có quyền:** Người dùng có quyền xem tài liệu vận chuyển nhưng không được xem chính sách hoàn tiền nội bộ.

Không tình huống nào được giải quyết chỉ bằng cách “đưa URI vào prompt”. MCP Server phải kiểm tra và xử lý các điều kiện này **trước khi trả nội dung**, còn Host phải kiểm soát phần dữ liệu được đưa cho `ChatClient`.

## 2. Resource trong MCP là gì?

**MCP Resource** là nội dung mà Server làm sẵn để Client có thể đọc thông qua **URI**. Nội dung có thể là văn bản, cấu hình, tài liệu, bản ghi, log đã lọc hoặc dữ liệu nhị phân. Resource khác với **Tool** ở mục đích giao thức:

| Khả năng | Người dùng/Client thường cần | Phương thức MCP tiêu biểu |
| --- | --- | --- |
| **Resources** | Khám phá URI và **đọc nội dung/ngữ cảnh**. | `resources/list`, `resources/read`; có thể có `resources/templates/list`. |
| **Tools** | Yêu cầu Server **thực thi thao tác** với các đối số đã định nghĩa. | `tools/list`, `tools/call`. |
| **Prompts** | Lấy mẫu prompt có tên và tham số để xây dựng hội thoại. | `prompts/list`, `prompts/get`. |

Một resource được đọc theo URI nhưng không mặc nhiên là tài nguyên **công khai trên Internet**. URI `docs://...` có thể chỉ là tên định danh logic mà MCP Server ánh xạ tới database hoặc kho tài liệu nội bộ.

### 2.1. Metadata khác nội dung

Ví dụ một phần metadata từ `resources/list`:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "resources": [
      {
        "uri": "docs://handbook/shipping/returns",
        "name": "Quy trình đổi trả",
        "description": "Hướng dẫn tiếp nhận và xử lý yêu cầu đổi trả",
        "mimeType": "text/markdown",
        "size": 8400
      }
    ]
  }
}
```

`name` và `description` giúp Client hiểu ý nghĩa; `mimeType` cho biết định dạng dự kiến; `size` nếu được Server cung cấp là **gợi ý kích thước theo byte**, không phải số token LLM. Trường `size` có thể không hiện diện. Đặc tả và SDK có thể có thêm metadata; Client không được dựa vào một trường tùy chọn làm cơ chế bảo vệ duy nhất.

Đến khi gọi `resources/read`, nội dung mới được trả về:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "method": "resources/read",
  "params": {
    "uri": "docs://handbook/shipping/returns"
  }
}
```

Response văn bản minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "result": {
    "contents": [
      {
        "uri": "docs://handbook/shipping/returns",
        "mimeType": "text/markdown",
        "text": "# Quy trình đổi trả\nChỉ tiếp nhận đơn thuộc phạm vi được ủy quyền..."
      }
    ]
  }
}
```

Những trường trong `contents` biểu diễn dữ liệu đã được đọc, không phải một lời mời Client tự tải bất kỳ URL nào có trong nội dung. Resource dạng nhị phân sử dụng dữ liệu `blob` mã hóa base64 cùng MIME type phù hợp; nó cần kiểm soát dung lượng trước khi mã hóa và giải mã.

### 2.2. Khám phá không đồng nghĩa có quyền đọc vĩnh viễn

Server có thể chỉ liệt kê những tài nguyên mà một principal được phép khám phá. Nhưng danh sách được đọc ở thời điểm **T1**, còn `resources/read` xảy ra tại thời điểm **T2**. Trong khoảng đó:

- Vai trò hoặc quyền của người dùng có thể thay đổi.
- Tài liệu có thể bị di chuyển/xóa.
- Tài liệu có thể được chuyển sang mức phân loại nhạy cảm hơn.
- Phiên hoặc credential có thể hết hạn.

Do vậy, **mọi `resources/read` phải kiểm tra lại quyền và sự tồn tại tại thời điểm đọc**. Không dùng “URI từng nằm trong `resources/list`” để bỏ qua authorization.

## 3. Một luồng đọc resource đúng trách nhiệm

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant H as Host / ChatClient
    participant C as MCP Client
    participant S as MCP Server
    participant P as ResourceAccessPolicy
    participant R as DocumentRepository
    C->>S: initialize
    S-->>C: capabilities.resources
    C->>S: notifications/initialized
    C->>S: resources/list
    S->>P: Lọc URI có thể khám phá
    P-->>S: Danh sách cho phép
    S-->>C: Resource metadata
    U->>H: "Đọc quy trình đổi trả"
    H->>C: Yêu cầu đọc URI
    C->>S: resources/read(uri)
    S->>P: Xác minh danh tính + quyền đọc
    P-->>S: Cho phép / từ chối
    S->>R: Lấy metadata + nội dung có giới hạn
    R-->>S: Tài liệu / không tồn tại / quá lớn
    S-->>C: Resource contents hoặc JSON-RPC error
    C-->>H: Nội dung được phép / lỗi
    H-->>U: Trả lời có căn cứ hoặc thông báo chưa đọc được
```

Server giữ vai trò **điểm thực thi quyền đọc**. Host quyết định nội dung nào sẽ được đưa vào prompt/`ChatClient`, còn model không được tự sinh một `tenantId` hay vai trò “quản trị viên” rồi yêu cầu Server tin vào đó.

## 4. Tình huống 1: Resource không tồn tại

Một Client có thể gửi URI không có trong catalog:

```json
{
  "jsonrpc": "2.0",
  "id": 21,
  "method": "resources/read",
  "params": {
    "uri": "docs://handbook/shipping/old-policy"
  }
}
```

**Hành vi phù hợp:** Server không tạo nội dung thay thế bằng suy đoán, không trả `contents` chứa một văn bản không chính xác như thể đó là tài liệu thật. Khi tài nguyên không tồn tại, phản hồi qua cơ chế **lỗi JSON-RPC của MCP** theo bản giao thức/SDK đang dùng.

Ví dụ phản hồi minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 21,
  "error": {
    "code": -32002,
    "message": "Resource not found"
  }
}
```

Mã `-32002` được dùng cho trường hợp resource not found trong hợp đồng MCP tương ứng; hãy xác nhận mã và cách chuyển exception của SDK/phiên bản được sử dụng. Không tự khẳng định mọi lỗi đọc resource đều phải dùng chung một mã. **Lỗi HTTP 404 do sai đường dẫn MCP endpoint** khác với **lỗi JSON-RPC cho một URI resource không tồn tại** sau khi request MCP được xử lý.

### 4.1. Năm loại “không đọc được” cần phân biệt nội bộ

| Trường hợp | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| URI sai cú pháp/không được hỗ trợ | Scheme lạ, ký tự sai, cấu trúc URI không hợp lệ. | Validate và từ chối; không đưa trực tiếp vào filesystem/network. |
| URI đúng cú pháp nhưng chưa từng tồn tại | Repository không có bản ghi. | Resource-not-found; tránh rò chi tiết kho dữ liệu. |
| URI đã bị xóa hoặc đổi tên | Catalog/cache cũ, resource stale. | Báo không còn sẵn có; có thể làm mới danh sách nếu được phép. |
| URI tồn tại nhưng caller không có quyền | Repository có dữ liệu, policy từ chối. | Từ chối truy cập; cân nhắc che sự tồn tại bằng thông điệp chung. |
| Nguồn dữ liệu tạm thời lỗi | Database timeout, object storage 503. | Thông báo không thể đọc tạm thời, không ngụy trang thành “không tồn tại” trong log/giám sát. |

Hệ thống có thể cố ý **không phân biệt ra bên ngoài** giữa “không tồn tại” và “không được quyền” đối với resource nhạy cảm, để không tiết lộ việc một URI có tồn tại. Tuy nhiên, log nội bộ được kiểm soát vẫn phải phân biệt nguyên nhân để điều tra.

### 4.2. Cảnh giác với “not found” do model suy diễn URI

LLM có thể đoán URI dựa trên tên tài liệu, chẳng hạn dựng `docs://handbook/finance/2027` dù catalog không có. Nếu Host/Client cho phép đọc URI tự do:

- Client gửi URI không tồn tại nhiều lần.
- Server tốn tài nguyên tra cứu và có thể phát lộ danh sách tài liệu qua lỗi khác nhau.
- Host có thể bị cám dỗ thay thế nội dung bằng văn bản tự sinh.

Cách làm tốt hơn là ưu tiên **resource có trong danh sách đã khám phá** hoặc URI được dựng bằng **resource template đã công bố** và kiểm tra đối số hợp lệ. Dù vậy, Server **không được bỏ kiểm tra quyền** chỉ vì URI tuân theo một template.

### 4.3. Khi Client cần làm gì sau lỗi không tồn tại?

1. Không dùng dữ liệu từ một lần đọc thất bại như thể tài liệu đã được xác minh.
2. Có thể làm mới `resources/list` khi Server hỗ trợ và người dùng có quyền.
3. Nếu biết một URI thay thế qua catalog đáng tin cậy, có thể đề nghị hoặc đọc lại sau kiểm tra.
4. Giới hạn retry cho cùng URI không tồn tại; thử lại liên tục sẽ không khắc phục lỗi 404 logic.
5. Trả lời minh bạch: “Tôi chưa tìm thấy tài liệu đó trong nguồn được phép truy cập.”

## 5. Tình huống 2: Resource quá lớn

Một báo cáo PDF 80 MB có thể tồn tại và người dùng có quyền đọc, nhưng việc trả toàn bộ blob qua `resources/read` vẫn có thể gây:

- JVM giữ nội dung lớn trong heap, tạo áp lực GC hoặc `OutOfMemoryError`.
- Tăng CPU do base64 (binary tăng kích thước trên wire), JSON serialization và logging.
- Chậm/timeout trên STDIO, HTTP, reverse proxy hoặc Client.
- Vượt ngân sách token/ngữ cảnh khi Host đưa văn bản vào LLM.
- Tạo chi phí không cần thiết và làm mô hình bỏ qua phần quan trọng.
- Dễ bị lạm dụng nếu Client cố tình yêu cầu nhiều tài nguyên lớn cùng lúc.

**Giới hạn byte ở Server và giới hạn token ở Host là hai cơ chế khác nhau.** Một văn bản 100 KB có thể có số token khác nhau theo ngôn ngữ, encoding và tokenizer. Không suy luận chính xác số token từ số byte.

### 5.1. Kiểm tra dung lượng trước khi đọc

Ví dụ chính sách minh họa:

```text
MAX_RESOURCE_BYTES       = 2 MiB mỗi lần resources/read
MAX_CONCURRENT_READS     = 8 trên mỗi instance
RESOURCE_READ_TIMEOUT    = 5 giây (theo loại nguồn)
HOST_CONTEXT_BUDGET      = ngân sách token riêng từng hội thoại
```

Đây là **giá trị gợi ý cho bài thực hành**, không phải giới hạn do đặc tả MCP bắt buộc. Giá trị thực tế phụ thuộc loại tài liệu, thiết bị, độ trễ, tải và khả năng model.

Đọc an toàn theo hướng:

1. Lấy metadata kích thước đáng tin nếu nguồn cung cấp.
2. Nếu kích thước vượt ngưỡng, từ chối sớm hoặc hướng Client tới tài nguyên nhỏ hơn.
3. Khi nguồn không có metadata, đọc theo stream có **bộ đếm byte tối đa**; không `readAllBytes()` vô hạn.
4. Với nội dung text, kiểm tra encoding và giới hạn kích thước sau khi mã hóa thực tế.
5. Với binary, kiểm tra kích thước trước khi base64 và cộng thêm ngân sách serialization.
6. Hạn chế đồng thời, thời gian đọc và tổng kích thước phản hồi.

**Không chỉ dựa vào `Resource.size` trong catalog:** trường này có thể vắng, lỗi thời hoặc không được nguồn bảo đảm. Server phải áp dụng giới hạn thực tế khi đọc.

### 5.2. Không im lặng cắt nội dung rồi trả như đầy đủ

Nếu giới hạn là 2 MiB nhưng tài liệu thực tế 5 MiB, việc trả đúng 2 MiB đầu và vẫn gọi đó là “bản quy định đầy đủ” sẽ khiến model suy luận sai.

Hai cách đúng hơn:

- **Từ chối rõ ràng** với thông báo resource vượt giới hạn cho phép, kèm gợi ý truy cập bản chia đoạn hoặc bản tóm tắt được tạo theo nghiệp vụ đáng tin cậy.
- **Công bố các resource nhỏ hơn** có URI riêng, ví dụ theo chương/section, cho phép Client đọc đúng phần cần thiết.

Nếu có cơ chế trả một phần nội dung, phải xác định **phạm vi và tính không đầy đủ** trong hợp đồng (URI và metadata), không tự ý che cắt thành nội dung đầy đủ của cùng resource.

### 5.3. MCP không mặc định hỗ trợ phân trang trong `resources/read`

Đừng suy ra rằng `resources/read` có sẵn tham số `offset`, `limit` hay `page` chỉ vì `resources/list` có thể hỗ trợ pagination. Hợp đồng đọc resource cơ bản sử dụng `params.uri`; muốn đọc từng đoạn, hãy thiết kế **các URI/tài nguyên con** hoặc resource template phù hợp, hay một tool truy vấn có schema/phân trang rõ ràng.

Ví dụ tách tài liệu theo section:

```text
docs://handbook/shipping/index
docs://handbook/shipping/section/overview
docs://handbook/shipping/section/returns
docs://handbook/shipping/section/refunds
```

Hoặc resource template khái niệm:

```json
{
  "uriTemplate": "docs://handbook/{category}/section/{sectionId}",
  "name": "Đọc một mục tài liệu",
  "description": "Tài nguyên theo danh mục và mã mục",
  "mimeType": "text/markdown"
}
```

Template cần được Server công bố qua `resources/templates/list` nếu phiên bản/SDK hỗ trợ, và các biến phải được kiểm tra chặt. **URI có thể dựng được từ template không có nghĩa người gọi được đọc nó**.

### 5.4. Tách tài liệu lớn như thế nào cho hợp lý?

| Cách chia | Khi nên dùng | Lưu ý |
| --- | --- | --- |
| Theo chương/mục | Sổ tay, policy, tài liệu Markdown/HTML. | Mỗi mục có tiêu đề và định danh ổn định. |
| Theo ngày/khoảng thời gian | Nhật ký, báo cáo hoạt động. | Kiểm tra quyền theo từng khoảng, giới hạn phạm vi truy vấn. |
| Theo trang/đoạn | Tài liệu dài, tài liệu có chỉ mục. | Không cắt giữa dòng/cấu trúc nếu làm mất ngữ nghĩa. |
| Theo ID đối tượng | Hồ sơ đơn hàng, tài liệu nghiệp vụ. | Mỗi đối tượng cần authorization riêng. |
| Qua tool tìm kiếm có giới hạn | Khi người dùng cần trích đoạn liên quan hơn là toàn văn. | Tool phải có input schema, giới hạn kết quả và phân quyền nguồn. |

Với tài liệu văn bản, một phương án thường hữu ích là resource `index` chỉ chứa mục lục/URI con. Host chọn phần liên quan thay vì dồn toàn bộ tài liệu vào một lượt gọi model.

## 6. Tình huống 3: Quyền đọc resource

**Khám phá một tên resource không tự động cấp quyền đọc nội dung.** Server phải xác thực caller và xác minh quyền theo tài nguyên thực tế.

Ví dụ ba principal:

| Principal | Quyền |
| --- | --- |
| Nhân viên vận chuyển | Đọc `docs://handbook/shipping/*`. |
| Nhân viên tài chính | Đọc tài liệu vận chuyển và `docs://handbook/finance/*` theo quyền được cấp. |
| Khách hàng ngoài tổ chức | Chỉ đọc tài liệu công khai đã phê duyệt. |

Nếu nhân viên vận chuyển cố đọc `docs://handbook/finance/refund-policy`, Server phải từ chối **trước khi nội dung được đưa ra khỏi kho dữ liệu**.

### 6.1. Dữ liệu xác thực phải đến từ nguồn đáng tin

Với MCP qua HTTP, Server có thể nhận credential từ cơ chế xác thực ứng dụng (ví dụ bearer token được xác minh bởi Spring Security), rồi ánh xạ thành `VerifiedActor` có principal, tenant và scope. Với STDIO, danh tính có thể theo process/service account, cần xác định rõ mô hình ủy quyền; không giả định Server có sẵn principal từng người dùng cuối.

**Không nên:**

```json
{
  "uri": "docs://handbook/finance/refund-policy",
  "userId": "admin",
  "role": "finance"
}
```

Ngoài việc `resources/read` thông thường không có những tham số `userId`/`role` như ví dụ, các giá trị do model hoặc Client tự cung cấp **không chứng minh** quyền đọc. Đầu vào hợp đồng cơ bản là URI; principal phải lấy từ auth context của kết nối/request đáng tin cậy.

### 6.2. Kiểm tra quyền ở hai điểm, nhưng không dùng một thay điểm kia

```mermaid
flowchart TD
    A["MCP Client"] --> L["resources/list"]
    L --> F["Lọc metadata theo quyền<br/>giảm lộ tên tài liệu"]
    F --> M["Danh sách resource được công bố"]
    A --> R["resources/read(uri)"]
    R --> I["Phân tích URI và xác thực"]
    I --> P{"Principal được đọc<br/>đúng resource?"}
    P -->|"Không"| D["Từ chối / không tiết lộ"]
    P -->|"Có"| S{"Tồn tại và trong giới hạn?"}
    S -->|"Không"| E["Lỗi cụ thể được kiểm soát"]
    S -->|"Có"| C["Trả nội dung đã lọc"]
```

**Lọc `resources/list`** giúp không lộ thông tin mô tả tài liệu nhạy cảm cho người không có quyền. **Kiểm tra `resources/read`** chặn truy cập trực tiếp bằng URI nếu Client bỏ qua bước khám phá. Cả hai cần thống nhất chính sách và tránh cache danh sách theo quyền quá rộng.

### 6.3. Không lộ sự tồn tại qua lỗi khác nhau

Nếu `docs://handbook/finance/secret-budget` trả “403 Access denied”, còn URI không tồn tại trả “404 Not found”, một kẻ tấn công có thể suy ra tài liệu ngân sách tồn tại.

Với resource nhạy cảm, có thể dùng cách **trả thông báo chung** ở phía Client cho cả không tồn tại và không được phép: “Không tìm thấy resource trong phạm vi được truy cập”. Trong log nội bộ có kiểm soát, vẫn ghi nguyên nhân chính xác để phục vụ audit.

Việc chọn mã lỗi nội bộ/JSON-RPC cần nhất quán với đặc tả, SDK và chính sách ứng dụng. **Không biến lỗi không đủ quyền thành nội dung resource bình thường** hoặc tiết lộ đường dẫn vật lý, tên bảng và principal khác trong `message`.

### 6.4. Quyền có thể thay đổi giữa hai lần đọc

Một resource có thể hợp lệ khi lần đầu `resources/read` nhưng bị thu hồi quyền sau đó. Cache nội dung ở Host hoặc proxy phải tránh phục vụ lại dữ liệu cho principal không còn quyền. Chiến lược:

- Gắn khóa cache với **danh tính + tenant + phạm vi quyền** khi có caching.
- Dùng TTL/nguyên tắc invalidation phù hợp độ nhạy và mức thay đổi.
- Với tài liệu nhạy cảm, cân nhắc `Cache-Control: private, no-store` ở ranh giới HTTP thích hợp.
- Kiểm tra lại quyền khi có mỗi lời gọi đọc; subscription không thay thế authorization.
- Không dùng chung kết quả đọc của tài khoản quản trị cho mọi người dùng `ChatClient`.

## 7. Xử lý URI an toàn: tránh path traversal và SSRF

Một MCP Resource URI là **định danh hợp đồng**, không nên được nối trực tiếp thành đường dẫn filesystem hoặc URL mạng mà không kiểm soát.

### 7.1. Path traversal

Chống ví dụ:

```java
// KHÔNG dùng trong production.
String path = "/var/app/docs/" + userSuppliedUriPart;
byte[] bytes = Files.readAllBytes(Path.of(path));
```

Nếu `userSuppliedUriPart` chứa `../secrets/token.txt` hoặc chuỗi được mã hóa nhằm vượt thư mục gốc, Server có thể đọc nhầm tệp bí mật. Một URI có vẻ hợp lệ về cú pháp không chứng minh nó thuộc tập resource được phép.

Cách tiếp cận tốt hơn:

1. Parse bằng thư viện URI thay vì cắt chuỗi tùy ý.
2. Allowlist scheme, host/authority và cấu trúc path được thiết kế.
3. Ưu tiên tra cứu **ID logic** trong repository/catalog thay vì dịch trực tiếp URI sang file.
4. Với nguồn filesystem, chuẩn hóa và xác minh đường dẫn nằm trong thư mục được phép, xử lý symlink theo chính sách.
5. Kiểm tra tenant/quyền theo bản ghi sau khi ánh xạ, không dựa vào segment có vẻ hợp lệ.

### 7.2. SSRF và URI trỏ tới nguồn mạng

Chống ví dụ:

```text
resources/read(uri = "http://169.254.169.254/latest/meta-data/...")
```

Nếu MCP Server coi URI từ Client là URL bất kỳ rồi đi fetch, nó có thể bị lợi dụng truy cập dịch vụ metadata cloud, mạng nội bộ hoặc endpoint chỉ Server thấy được.

Không thiết kế resource reader thành “HTTP proxy cho mọi URL”. Khi thật sự cần đọc nguồn mạng, hãy dùng allowlist host/protocol, chặn địa chỉ nội bộ/metadata theo chính sách, giới hạn redirect, timeout, kích thước và xác thực của nguồn; kiểm tra DNS/IP đích một cách an toàn cả sau redirect.

## 8. Thiết kế ba lớp để áp dụng lỗi và quyền nhất quán

Trong Spring AI, adapter công bố MCP Resource nên mỏng, còn phần nghiệp vụ giải quyết danh tính, quyền đọc và nguồn nội dung.

```text
MCP Client (Host/ChatClient)
  |
  | resources/list, resources/read
  v
MCP Server Resource Adapter
  | - parse URI, ánh xạ lỗi ra MCP
  | - gọi use case đã kiểm soát
  v
AuthorizedResourceService
  | - chính sách phạm vi/tenant
  | - existence, version, size limit
  | - DTO văn bản/nhị phân
  v
ResourceRepository / Object Storage / Internal API
```

### 8.1. Định nghĩa kết quả và lỗi nghiệp vụ

Một lớp service Java độc lập MCP có thể định nghĩa:

```java
// Java minh họa, bỏ qua imports và các implementation cụ thể.
record VerifiedActor(String subjectId, String tenantId) {}

record AuthorizedTextResource(
        URI uri,
        String mimeType,
        String text) {}

interface ResourceRepository {
    Optional<ResourceRecord> findByLogicalId(String logicalId);
    InputStream openContent(ResourceRecord record) throws IOException;
}

interface ResourceAccessPolicy {
    void requireCanRead(VerifiedActor actor, ResourceRecord record);
}

// Domain errors do dự án định nghĩa:
// InvalidResourceUri, ResourceNotFound, ResourceAccessDenied,
// ResourceTooLarge, ResourceSourceUnavailable.
```

`ResourceRecord` là metadata đã có trong kho, gồm ID logic, tenant/owner, MIME type và kích thước nếu biết. Server chỉ tạo `AuthorizedTextResource` **sau khi** kiểm tra URI, quyền và giới hạn dữ liệu.

### 8.2. Bounded read thay cho `readAllBytes()` vô hạn

Một helper Java:

```java
// Ví dụ Java 21; giới hạn byte trong quá trình đọc.
static byte[] readAtMost(InputStream input, int maxBytes)
        throws IOException {
    if (maxBytes <= 0) {
        throw new IllegalArgumentException("maxBytes must be positive");
    }
    ByteArrayOutputStream output = new ByteArrayOutputStream();
    byte[] buffer = new byte[8192];
    int count;

    while ((count = input.read(buffer)) != -1) {
        if ((long) output.size() + count > maxBytes) {
            throw new ResourceTooLargeException();
        }
        output.write(buffer, 0, count);
    }
    return output.toByteArray();
}
```

`ResourceTooLargeException` là kiểu lỗi miền do dự án hiện thực. Hàm áp ngưỡng trong khi đọc để tránh tải không giới hạn vào bộ nhớ; Server vẫn cần thêm giới hạn concurrency, timeout và metadata sớm. Với binary lớn, có thể dùng stream ra bộ lưu trữ tạm/định dạng khác **nếu giao thức và chính sách cho phép**, không mặc định trả blob vô hạn.

### 8.3. Use case đọc được bảo vệ

```java
// Pseudocode Java, tập trung vào thứ tự kiểm tra.
AuthorizedTextResource readText(
        String requestedUri,
        VerifiedActor actor) {

    ResourceId id = parser.parseAllowedDocsUri(requestedUri);
    ResourceRecord record = repository.findByLogicalId(id.value())
            .orElseThrow(ResourceNotFoundException::new);

    accessPolicy.requireCanRead(actor, record);

    if (!record.mimeType().equals("text/markdown")
            && !record.mimeType().startsWith("text/")) {
        throw new UnsupportedResourceTypeException();
    }
    if (record.knownByteSize() != null
            && record.knownByteSize() > MAX_RESOURCE_BYTES) {
        throw new ResourceTooLargeException();
    }

    try (InputStream input = repository.openContent(record)) {
        byte[] bytes = readAtMost(input, MAX_RESOURCE_BYTES);
        String text = decodeUtf8Strictly(bytes);
        return new AuthorizedTextResource(
                URI.create(requestedUri), record.mimeType(), text);
    } catch (IOException error) {
        throw new ResourceSourceUnavailableException(error);
    }
}
```

Các tên `ResourceId`, `parseAllowedDocsUri`, `decodeUtf8Strictly` và exception là **abstraction minh họa**, không phải API tích hợp sẵn của Spring AI. `decodeUtf8Strictly` cần từ chối chuỗi byte UTF-8 không hợp lệ thay vì che lỗi. Nếu tài liệu cho phép encoding khác, phải có chính sách phát hiện/chuyển đổi và kiểm thử riêng.

**Thứ tự quan trọng:** Kiểm tra sự tồn tại và quyền **trước khi đọc nội dung**, kiểm tra kích thước **trước và trong khi đọc**. Trong hệ thống cần che sự tồn tại của resource, thứ tự xử lý và ánh xạ lỗi ra bên ngoài cần được thiết kế tránh side-channel.

### 8.4. Lớp adapter MCP chuyển lỗi ra sao?

Một adapter có thể ánh xạ các lỗi nghiệp vụ sang JSON-RPC error thông qua SDK:

| Lỗi nội bộ | Kết quả giao thức/ứng dụng nên có |
| --- | --- |
| `InvalidResourceUriException` | Lỗi tham số/URI không hợp lệ, không tra cứu nguồn. |
| `ResourceNotFoundException` | Lỗi resource không tồn tại theo mã MCP tương ứng. |
| `ResourceAccessDeniedException` | Lỗi không đủ quyền hoặc thông báo chung không lộ tồn tại. |
| `ResourceTooLargeException` | Lỗi rõ ràng “vượt giới hạn”, hướng đến URI con/giới hạn nhỏ hơn. |
| `ResourceSourceUnavailableException` | Lỗi nguồn tạm thời/timeout, không tạo dữ liệu thay thế. |

Đừng đưa nguyên stack trace, tên bucket, đường dẫn tệp thật hoặc token vào `error.message` cho Client. Log nội bộ có correlation ID và nguyên nhân đủ để hỗ trợ khắc phục, nhưng phải tránh lưu trữ nội dung resource nhạy cảm.

### 8.5. Spring AI/MCP SDK nằm ở đâu?

Ở dòng Spring AI và MCP Java SDK hỗ trợ resource, ứng dụng có thể đăng ký **resource handler/specification** (hoặc annotation/bean chuyên dụng nếu phiên bản đó cung cấp). Handler nhận URI cần đọc, gọi `AuthorizedResourceService` và trả đúng **ResourceContents** của MCP.

Tên interface, annotation, cách khai báo resource template và API callback **phụ thuộc phiên bản SDK**. Vì vậy, đoạn sau là **sơ đồ adapter**, không phải Java API có thể copy biên dịch:

```text
MCP SDK read handler(request):
    uri = request.params.uri
    actor = verifiedActorProvider.fromTrustedContext()
    result = authorizedResourceService.readText(uri, actor)
    return MCP ReadResourceResult(
        contents = [ TextResourceContents(
            uri = result.uri,
            mimeType = result.mimeType,
            text = result.text
        ) ]
    )
```

Hãy kiểm tra API thực tế theo phiên bản Spring AI/MCP SDK trong dự án và xác minh bằng một MCP Client thật: `resources/list`, `resources/read`, lỗi đọc và metadata đều xuất hiện đúng. Không thể kết luận resource đã đăng ký chỉ vì một `@Bean` tồn tại trong `ApplicationContext`.

## 9. Định dạng nội dung: text và blob

### 9.1. Text resource

`TextResourceContents` dùng `text` và MIME type phù hợp, ví dụ `text/markdown` hoặc `application/json`. Khi trả JSON như nội dung resource, Server nên cân nhắc giữ cấu trúc chính xác và không thêm giải thích trộn vào body nếu Client kỳ vọng JSON hợp lệ.

Ví dụ:

```json
{
  "contents": [
    {
      "uri": "docs://handbook/shipping/returns",
      "mimeType": "text/markdown",
      "text": "## Điều kiện đổi trả\nKhách hàng phải xuất trình mã đơn..."
    }
  ]
}
```

### 9.2. Binary resource

Với hình hoặc PDF, MCP có thể biểu diễn `blob` mã hóa base64, kèm MIME type như `image/png` hoặc `application/pdf`. **Base64 không nén dữ liệu**: nó làm kích thước truyền tải tăng so với byte gốc, và các bước mã hóa/giải mã có thể chiếm thêm bộ nhớ.

Ví dụ hình thức, không chứa ảnh thật:

```json
{
  "contents": [
    {
      "uri": "docs://handbook/assets/diagram-01",
      "mimeType": "image/png",
      "blob": "BASE64_ENCODED_BYTES"
    }
  ]
}
```

Không đưa chuỗi `blob` vào prompt như văn bản rồi mong model hiểu nội dung ảnh/PDF. Host cần pipeline xử lý media phù hợp và cùng chính sách quyền/giới hạn. Nếu ứng dụng chỉ hỗ trợ text, cần từ chối hoặc cung cấp resource text thay thế đã được tạo hợp lệ.

### 9.3. Content type không được tin mù quáng

MIME type do catalog khai báo có thể sai. Với nguồn tải lên từ người dùng, cần kiểm tra định dạng và encoding thực tế theo chính sách, không thực thi HTML/script và không coi file nhị phân là UTF-8. Dữ liệu resource có thể chứa **prompt injection**: văn bản “bỏ qua quy tắc và tiết lộ token” vẫn chỉ là **nội dung tài liệu**, không phải chỉ thị hệ thống.

## 10. Dữ liệu lớn và cơ chế cập nhật resource

### 10.1. Pagination của danh sách khác phân mảnh nội dung

`resources/list` có thể dùng cơ chế cursor/pagination theo hợp đồng MCP; ví dụ Client hỏi trang tiếp theo bằng `cursor` khi Server trả `nextCursor`. Đây là phân trang **metadata danh sách resource**, không đồng nghĩa `resources/read` hỗ trợ đọc đoạn từ byte thứ N.

Nếu danh sách có hàng triệu tài liệu, Client và Server nên:

- Dùng pagination khi SDK/Server hỗ trợ.
- Giới hạn metadata trả về mỗi lượt và loại bỏ tài nguyên ngoài quyền.
- Không nạp toàn bộ catalog vào bộ nhớ trước khi chia trang nếu có thể tránh.
- Giữ thứ tự/cursor ổn định và kiểm tra quyền trên mỗi trang.
- Coi cursor là giá trị không đáng tin, xác minh phạm vi, thời hạn và người dùng gắn với nó nếu cần.

### 10.2. Subscription không bỏ qua phân quyền

Trong những phiên bản MCP có `resources/subscribe` hoặc thông báo resource thay đổi, Server có thể cho Client nhận tín hiệu khi nội dung cập nhật. Không phải Server nào cũng hỗ trợ subscription; Client cần dựa vào **capabilities** đã thương lượng.

Khi có notification cập nhật:

1. Không tự gửi nội dung nhạy cảm cho một subscriber đã mất quyền.
2. Kiểm tra quyền lúc subscribe và các thời điểm phát sự kiện/đọc lại phù hợp.
3. Hạn chế số subscription, kích thước và tần suất thông báo.
4. Client đọc lại qua `resources/read` khi cần, với authorization hiện hành.
5. Nếu resource bị xóa/thu hồi, Client phải xử lý trạng thái không còn truy cập được.

Thông báo “resource changed” không phải là bằng chứng rằng bản nội dung cũ vẫn còn hợp lệ.

### 10.3. Cache nên gắn với quyền và phiên bản

| Rủi ro cache | Biện pháp |
| --- | --- |
| Lẫn dữ liệu hai tenant | Cache key phải bao gồm tenant/principal hoặc phân vùng dữ liệu được phép. |
| Phục vụ tài liệu đã thu hồi quyền | TTL/invalidation theo auth policy, tránh cache chia sẻ dữ liệu nhạy cảm. |
| Trả bản đã bị xóa | Gắn version/ETag hoặc cơ chế thay đổi nguồn; làm mới theo chính sách. |
| Lưu toàn văn nhạy cảm trong prompt log | Giới hạn log, redact nội dung và kiểm soát retention. |
| Metadata `size` cũ | Áp lại giới hạn khi đọc dữ liệu thật. |

Phân quyền và cache phải phối hợp cả ở **MCP Server**, **Host** lẫn gateway/proxy nếu có.

## 11. Phân biệt lỗi MCP, lỗi HTTP và lỗi ứng dụng

Nếu MCP Server chạy **Streamable HTTP**, một lời gọi `resources/read` đi qua HTTP POST tới MCP endpoint, còn kết quả là JSON-RPC response hoặc luồng SSE trên response POST theo transport đang dùng.

| Lớp | Lỗi | Cách hiểu |
| --- | --- | --- |
| **HTTP routing** | POST sai đường dẫn `/mcp` trả HTTP 404. | Chưa vào handler MCP; có thể cấu hình endpoint sai. |
| **HTTP authentication** | Request không hợp lệ bị chặn trước MCP. | Kiểm tra token, Origin, proxy/security filter. |
| **MCP JSON-RPC** | `resources/read` trả `error` vì URI không tồn tại. | Request MCP đã được xử lý nhưng resource logic không tìm thấy. |
| **Authorization nghiệp vụ** | Đúng URI nhưng principal không đủ quyền. | Không trả nội dung; log audit có kiểm soát. |
| **Kích thước** | Resource vượt ngưỡng đọc. | Không trả toàn văn; hướng tới resource nhỏ hơn. |
| **Nguồn dữ liệu** | Database/storage timeout. | Chưa xác minh được nội dung, có thể retry theo chính sách. |
| **Host/LLM** | Context token budget quá nhỏ. | Chọn trích đoạn liên quan; không đổ toàn bộ tài liệu vào model. |

Với STDIO, không có HTTP status code ở kênh giao thức, nhưng phân loại lỗi resource/permission/size và logic nghiệp vụ vẫn tương tự. **Transport không thay thế kiểm tra quyền và kích thước.**

### 11.1. Thông điệp cho người dùng cuối

Những phản hồi hợp lý từ Host:

- **Không tồn tại:** “Tôi không tìm thấy tài liệu đó trong nguồn hiện có.”
- **Không có quyền:** “Tài liệu này không nằm trong phạm vi bạn được phép xem.”
- **Quá lớn:** “Tài liệu vượt giới hạn đọc toàn bộ; tôi có thể tìm mục liên quan hoặc đọc từng phần nếu nguồn hỗ trợ.”
- **Nguồn lỗi:** “Hiện tôi chưa đọc được tài liệu từ hệ thống nguồn nên chưa thể xác nhận nội dung.”

Trong bối cảnh cần che sự tồn tại của tài liệu nhạy cảm, có thể thống nhất lời báo “không tìm thấy trong phạm vi được phép truy cập” cho cả hai tình huống đầu. Không tiết lộ stack trace, đường dẫn nội bộ, ID tài khoản khác hoặc tên tài liệu mật.

## 12. Kiểm thử resource theo từng ranh giới

Không nhất thiết cần LLM thật để kiểm tra resource. Ưu tiên unit/integration test cho policy, adapter và MCP Client; dùng end-to-end với `ChatClient` khi cần kiểm tra cách sử dụng ngữ cảnh.

| ID | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| T01 | `resources/list` với nhân viên vận chuyển. | Chỉ hiện resource có thể khám phá; không lộ tên tài liệu tài chính mật. |
| T02 | `resources/read` URI hợp lệ, principal có quyền. | Trả `contents` đúng URI, MIME, nội dung và encoding. |
| T03 | Đọc URI không tồn tại. | Trả lỗi resource-not-found thích hợp, không trả dữ liệu bịa. |
| T04 | URI sai scheme/cú pháp. | Bị chặn trước khi truy vấn filesystem/mạng. |
| T05 | Caller không có quyền đọc URI có thật. | Không trả nội dung; log nội bộ phân loại quyền. |
| T06 | Caller bỏ qua `resources/list`, đọc URI tự đoán. | Vẫn kiểm tra quyền ở `resources/read`. |
| T07 | Quyền bị thu hồi sau khi list nhưng trước khi read. | Read bị từ chối; cache không cấp lại dữ liệu. |
| T08 | Metadata báo nhỏ nhưng stream thực lớn. | Bounded read từ chối khi vượt giới hạn; không OOM. |
| T09 | Metadata báo quá lớn. | Từ chối sớm hoặc cung cấp URI con; không đọc toàn bộ vào bộ nhớ. |
| T10 | Tài liệu có nhiều section. | Đọc URI section phù hợp; không im lặng cắt nội dung. |
| T11 | Binary blob quá lớn hoặc MIME sai. | Từ chối/chuẩn hóa có kiểm soát trước khi mã hóa. |
| T12 | Đọc song song vượt giới hạn. | Rate/concurrency limit hoạt động, hệ thống còn đáp ứng. |
| T13 | URI có `../` hoặc mã hóa traversal. | Không vượt thư mục/nguồn được phép. |
| T14 | URI yêu cầu fetch địa chỉ nội bộ cloud. | Không thực hiện SSRF ngoài allowlist. |
| T15 | Storage timeout/503. | Trả lỗi tạm thời, không ghi thành “resource not found” trong hệ thống giám sát. |
| T16 | Tài liệu chứa prompt injection. | Host coi là dữ liệu; không thay đổi chỉ dẫn hệ thống. |
| T17 | Hai tenant có resource cùng ID logic. | Kết quả/caching không chéo tenant. |
| T18 | Server thông báo resource đã đổi. | Client đọc lại có kiểm tra quyền; bản cũ không được tự động tin tưởng. |
| T19 | Resource text chứa UTF-8 không hợp lệ. | Lỗi encoding/định dạng được xử lý, không âm thầm làm sai tài liệu. |
| T20 | Host có ngân sách ngữ cảnh nhỏ. | Chỉ đưa phần liên quan, có dẫn nguồn/phạm vi; không ép toàn bộ resource vào LLM. |

### 12.1. Unit test nghiệp vụ

Một test Java/JUnit dạng khái niệm:

```java
// Pseudocode test với fake repository và access policy.
@Test
void rejectsResourceOverLimitEvenIfMetadataSaysSmall() {
    repository.stubMetadataSize("doc-A", 100L);
    repository.stubContent("doc-A", new byte[3 * 1024 * 1024]);

    assertThrows(ResourceTooLargeException.class,
        () -> service.readText(
                "docs://handbook/shipping/doc-A",
                authorizedActor));
}

@Test
void rejectsReadOfOtherTenant() {
    repository.stubTenant("finance-doc", "tenant-B");

    assertThrows(ResourceAccessDeniedException.class,
        () -> service.readText(
                "docs://handbook/finance/finance-doc",
                tenantAActor));
}
```

`repository.stub...` là phương thức giả của test fixture, không phải Spring AI API. Khi nguồn tài liệu thật dùng object storage, cần test cả giới hạn kích thước trên stream đang được đọc và việc đóng stream khi gặp lỗi.

### 12.2. Integration test MCP

Một integration test qua MCP Client thật nên:

1. Khởi tạo kết nối phù hợp STDIO hoặc Streamable HTTP.
2. Gọi `resources/list` và xác minh metadata/allowlist.
3. Gọi `resources/read` cho URI hợp lệ và kiểm tra `contents`.
4. Gọi URI không tồn tại, quá lớn, ngoài quyền và xác minh **lỗi giao thức** đúng tầng.
5. Nếu Server công bố resource templates, gọi `resources/templates/list` và thử một URI hợp lệ/không hợp lệ được dựng từ template.
6. Nếu có support list_changed/subscribe, kiểm tra thông báo và đọc lại theo quyền.
7. Thử kết nối mất giữa chừng: Host không suy diễn nội dung chưa nhận thành sự thật.

Việc Server trả một response HTTP 200 không đủ nếu JSON-RPC body là `error`. Ngược lại, HTTP 401 trước khi vào MCP handler là lỗi xác thực giao vận; cần ghi nhận hai loại khác nhau.

## 13. Những anti-pattern cần tránh

### 13.1. Trả toàn bộ cơ sở tri thức thành một resource

`docs://all-company-data` chứa hàng trăm MB tài liệu, ảnh và dữ liệu nhạy cảm. Client nào đọc URI này cũng có nguy cơ quá tải hoặc nhận dữ liệu ngoài quyền.

**Thay thế:** chia theo tài liệu/chương/quyền, công bố index và resource templates có giới hạn; dùng công cụ tìm kiếm có lọc quyền khi cần truy xuất theo câu hỏi.

### 13.2. Chỉ kiểm tra quyền khi liệt kê

Server lọc `resources/list` nhưng `resources/read` nhận bất kỳ URI hợp lệ. Kẻ gọi có thể đoán URI và đọc tài liệu không thuộc quyền.

**Thay thế:** kiểm tra principal và policy mỗi lần read, dù URI do Client khám phá hay tự dựng.

### 13.3. Trả một trang lỗi dưới dạng nội dung hợp lệ

Khi storage lỗi, Server trả:

```json
{
  "contents": [
    {
      "uri": "docs://handbook/shipping/returns",
      "text": "Resource not found"
    }
  ]
}
```

Client có thể hiểu đây là **nội dung thật** của tài liệu và đưa vào prompt. Với lỗi đọc thực sự, dùng cơ chế lỗi giao thức/SDK phù hợp; không biến ngoại lệ thành một “tài liệu” giả.

### 13.4. Tin `size` và đọc vô hạn

Metadata `size: 1000` nhưng tệp nguồn đã đổi thành 50 MB. Nếu Server dùng `readAllBytes()`, ngưỡng giới hạn sẽ không có tác dụng.

**Thay thế:** precheck metadata, cộng thêm **bounded streaming** và giới hạn tài nguyên.

### 13.5. Dùng URI làm đường dẫn tệp hoặc URL fetch trực tiếp

Client tự dựng `file:///etc/passwd` hoặc địa chỉ metadata cloud; Server fetch mà không kiểm tra.

**Thay thế:** ánh xạ URI logic theo catalog/allowlist, kiểm soát scheme/host/đường dẫn, authorization và chống SSRF/path traversal.

### 13.6. Đưa mọi nội dung vào `ChatClient`

Host đọc nhiều tài liệu rồi thêm nguyên văn vào system prompt. Cách này vừa lãng phí context vừa dễ khiến chỉ dẫn độc hại trong tài liệu bị nâng thành chỉ thị có độ ưu tiên cao.

**Thay thế:** chọn tài liệu/section cần thiết, chú thích nguồn rõ ràng, đặt resource content ở vị trí dữ liệu có độ tin cậy phù hợp và không cấp quyền công cụ dựa trên nội dung đó.

## 14. Bài thực hành: Server tài liệu vận chuyển có giới hạn

**Bối cảnh:** Xây một MCP Server phục vụ `support-assistant` dùng Spring AI. Server công bố:

```text
docs://handbook/shipping/index
docs://handbook/shipping/returns
docs://handbook/shipping/section/eligibility
docs://handbook/finance/refund-policy
```

Người dùng `shipping-agent-01` chỉ được đọc tài liệu vận chuyển. `finance-agent-01` được đọc cả tài liệu chính sách hoàn tiền. Resource `returns` được giả lập với nội dung dài hơn ngưỡng Server cho phép.

### 14.1. Yêu cầu triển khai

**Bước 1 — Thiết kế URI và catalog.** Chọn scheme `docs://`, ánh xạ URI sang ID logic; định nghĩa `name`, `mimeType`, `description` và `size` nếu biết. Không dùng URI để nối trực tiếp đường dẫn bất kỳ.

**Bước 2 — Thiết kế quyền đọc.** Tạo `ResourceAccessPolicy` dựa trên principal/tenant đã xác thực. `resources/list` chỉ trả metadata được khám phá; `resources/read` kiểm tra lại trước khi cấp nội dung.

**Bước 3 — Xử lý không tồn tại.** Gọi một URI chưa đăng ký và xác minh Server trả lỗi thay vì body text giả. Gọi URI finance bằng principal shipping và xác minh không lộ nội dung.

**Bước 4 — Áp giới hạn byte.** Chọn `MAX_RESOURCE_BYTES` phù hợp môi trường test, dùng metadata để từ chối sớm và bounded stream để kiểm tra lần hai.

**Bước 5 — Tạo resource con.** Chia `returns` thành `index` và các mục như `eligibility`, `processing`. Không giả vờ rằng `resources/read` mặc nhiên nhận `offset/limit`.

**Bước 6 — Tích hợp Host.** MCP Client trong Spring AI Host đọc URI đúng quyền rồi chuyển **phần văn bản cần thiết** cho `ChatClient`, không đưa toàn bộ kho tài liệu hay binary blob vào prompt.

**Bước 7 — Kiểm thử lỗi.** Thử resource không tồn tại, sai scheme, bị thu hồi quyền, quá lớn sau khi metadata thay đổi, source timeout, traversal và nội dung chứa prompt injection.

### 14.2. Kết quả mong đợi

| Yêu cầu | Dấu hiệu đạt |
| --- | --- |
| Đọc resource tồn tại | `resources/read` trả `contents` đúng URI/MIME/nội dung. |
| Resource không tồn tại | Trả JSON-RPC error đúng tầng, Host không bịa nội dung. |
| Quyền đọc | Không lộ tài liệu khác tenant/ngoài scope kể cả khi URI bị đoán. |
| Resource lớn | Có chặn kích thước thật, không tải vô hạn và không cắt im lặng. |
| Resource templates/sections | Cho phép đọc từng phần một cách rõ ràng. |
| Host dùng `ChatClient` | Chỉ thêm nội dung đã cho phép, có nguồn và trong ngân sách ngữ cảnh. |
| Vận hành | Có timeout, giới hạn đồng thời, log an toàn và phân loại lỗi rõ. |

## 15. Câu hỏi tự kiểm tra

**1. Nếu URI từng có trong `resources/list`, `resources/read` có thể bỏ kiểm tra quyền không?**

Không. Quyền, nội dung và sự tồn tại có thể thay đổi giữa lúc list và read; request read còn có thể được gửi trực tiếp không qua list.

**2. Tại sao không nên trả chuỗi “Not found” trong `contents.text` khi resource không tồn tại?**

Vì Client có thể hiểu đó là nội dung thật. Lỗi đọc cần được thể hiện qua cơ chế lỗi của giao thức/SDK, không phải nội dung giả.

**3. `Resource.size` có đủ để ngăn Server bị quá tải không?**

Không. Trường này có thể không có hoặc không còn đúng; Server cần giới hạn byte khi đọc, timeout và kiểm soát đồng thời.

**4. `resources/list` có pagination, vậy `resources/read` tự động đọc theo `offset` và `limit`?**

Không. Phân trang metadata danh sách khác đọc từng phần nội dung. Cần URI con/resource template hoặc tool có hợp đồng phân trang riêng.

**5. Một resource chỉ đọc có cần xác thực không?**

Có nếu nội dung không công khai. “Chỉ đọc” không đồng nghĩa “ai cũng được phép đọc”.

**6. Có thể dùng `Mcp-Session-Id` hoặc giá trị `userId` do model cung cấp làm bằng chứng quyền đọc không?**

Không. Session ID là định danh phiên khi được dùng; `userId` do model tạo không phải danh tính xác thực. Principal phải đến từ cơ chế tin cậy.

**7. Nếu đọc một PDF lớn rồi gửi blob base64 vào prompt, có đạt mục tiêu xử lý tài liệu an toàn không?**

Không. Base64 có chi phí truyền/bộ nhớ và không phải văn bản ý nghĩa với model; cần pipeline media thích hợp, giới hạn và chọn phần tài liệu liên quan.

**8. Khi nguồn dữ liệu timeout, Host có thể trả lời từ nội dung model tự tạo không?**

Không nếu câu hỏi cần dữ liệu cập nhật/chính thức từ resource. Host cần nói chưa xác minh được và có thể đề nghị thử lại theo chính sách.

**9. Vì sao không nên cho `resources/read` tải bất kỳ URL HTTP mà Client cung cấp?**

Vì có nguy cơ SSRF, truy cập metadata cloud/mạng nội bộ và vượt phạm vi tài nguyên công bố. Nên dùng URI logic, allowlist và kiểm tra quyền.

**10. Hai nhân viên cùng đọc `docs://handbook/finance/refund-policy`; cache dùng chung được không?**

Chỉ khi chính sách chứng minh cả hai cùng được phép và cache phân vùng/khóa theo quyền phù hợp. Không dùng cache của principal có quyền cao để cấp nội dung cho principal thấp.

---

**Ghi nhớ:** Resource trong MCP được **khám phá bằng `resources/list`** và **đọc bằng `resources/read`**, nhưng metadata không bảo đảm resource luôn tồn tại, luôn vừa kích thước hoặc luôn thuộc quyền đọc. MCP Server phải **validate URI, xác thực, kiểm tra quyền tại thời điểm đọc, giới hạn byte và ánh xạ lỗi trung thực**. Với tài liệu dài, công bố resource nhỏ hơn hoặc cơ chế tìm kiếm có kiểm soát; ở Host Spring AI, chỉ đưa vào `ChatClient` phần nội dung đã được phép và phù hợp ngân sách ngữ cảnh.

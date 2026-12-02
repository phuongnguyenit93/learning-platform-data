# Cung cấp resource văn bản và dữ liệu nhị phân

> **Chương:** Cung cấp và quản lý MCP Resources  
> **Module:** `SPRING_AI_MCP`  
> **Bối cảnh:** Spring AI tích hợp Model Context Protocol (MCP) để ứng dụng AI truy cập **tools**, **resources** và **prompts** qua một hợp đồng chung. Bài học này tập trung vào việc một **MCP Server** công bố và trả **resource văn bản** hoặc **resource nhị phân**, cách Spring bean/service cung cấp nội dung, MCP Client đọc tài nguyên và ứng dụng `ChatClient` quyết định đưa dữ liệu nào vào ngữ cảnh mô hình.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt MCP **resource** với MCP **tool**, **prompt** và `org.springframework.core.io.Resource`.
2. Đọc hợp đồng `resources/list` và `resources/read`; xác định vai trò của **URI**, `name`, `description` và `mimeType`.
3. Biểu diễn đúng resource văn bản bằng `text` và resource nhị phân bằng `blob` chứa **Base64**; không nhầm phần thân HTTP với nội dung resource.
4. Thiết kế URI, danh mục resource cố định và resource template có tham số mà không tạo lỗ hổng truy cập tệp tùy ý.
5. Tách phần đăng ký MCP resource khỏi Spring service đọc dữ liệu, áp dụng kiểm tra quyền và giới hạn kích thước.
6. Sử dụng MCP Client để khám phá/đọc resource, rồi đưa phần nội dung phù hợp vào luồng `ChatClient` khi cần.
7. Kiểm thử encoding UTF-8, MIME type, dữ liệu nhị phân, resource không tồn tại, quyền truy cập, timeout và thay đổi nội dung.

## 1. Tình huống: trợ lý cần tài liệu và hình ảnh, không phải lúc nào cũng cần tool

Một hệ thống hỗ trợ khách hàng có hai nguồn nội dung:

- **Chính sách hoàn trả bằng tiếng Việt**, lưu dưới dạng Markdown.
- **Biểu tượng trạng thái giao hàng** ở dạng PNG hoặc một tệp đính kèm dạng PDF.

Người dùng hỏi: “Theo chính sách mới nhất, tôi có thể hoàn hàng trong bao lâu?” Ứng dụng cần đọc **nội dung chính sách**. Khi giao diện cần minh họa các trạng thái, ứng dụng có thể đọc **tài sản nhị phân** tương ứng. Không phải thao tác nào cũng là một hành động nghiệp vụ cần gọi `@Tool`.

MCP cho phép server công bố các tài nguyên có **URI**, mô tả và media type. MCP Client khám phá rồi yêu cầu đọc tài nguyên cụ thể. Server vẫn kiểm soát xem caller có được phép truy cập hay không.

```mermaid
flowchart LR
    U["Người dùng"] --> H["Ứng dụng Spring AI<br/>ChatClient / host"]
    H --> C["MCP Client"]
    C -->|"resources/list"| S["MCP Server"]
    S -->|"Danh mục URI + MIME"| C
    C -->|"resources/read(uri)"| S
    S --> V["Spring service<br/>kiểm tra quyền + đọc nội dung"]
    V --> P["Markdown / PDF / Image / Storage"]
    P --> V
    V -->|"text hoặc bytes"| S
    S -->|"contents: text / blob"| C
    C --> H
    H -->|"Chọn lọc thông tin phù hợp"| M["Mô hình / giao diện"]
```

**Điểm cốt lõi:** MCP resource là hợp đồng **cung cấp nội dung**. Đăng ký resource không có nghĩa nội dung lập tức được gửi vào mô hình hoặc được coi là một tool. Ứng dụng host chủ động quyết định **khi nào đọc, đọc gì và sử dụng ra sao**.

## 2. MCP resource khác tool, prompt và Spring Resource như thế nào?

| Khái niệm | Cung cấp gì? | Giao thức/cách dùng điển hình | Ví dụ |
|---|---|---|---|
| **MCP Resource** | Nội dung có thể tham chiếu bằng URI | `resources/list`, `resources/read` | `kb://policies/returns/vi` |
| **MCP Tool** | Một thao tác có input schema và khả năng tác động nghiệp vụ | `tools/list`, `tools/call` | `get_order_status(orderId)` |
| **MCP Prompt** | Mẫu prompt/luồng hướng dẫn có tên và tham số | `prompts/list`, `prompts/get` | `explain_return_policy` |
| **Spring `Resource`** | Abstraction Java đọc nội dung từ file, classpath, URL... | `getInputStream()` trong JVM | `ClassPathResource("policies/returns.md")` |
| **REST endpoint** | API HTTP tự định nghĩa | `GET /policies/returns` | Web/mobile tiêu thụ JSON hoặc file |

Một Spring `Resource` có thể là **nguồn dữ liệu nội bộ** để MCP Server tạo `TextResourceContents` hoặc `BlobResourceContents`. Tuy nhiên, hai loại resource không giống nhau: Spring `Resource` không tự động được công bố qua MCP chỉ vì bean đã tồn tại.

Một MCP tool có thể trả về văn bản hoặc hình ảnh trong kết quả tool call, nhưng **resource vẫn có semantics riêng**: tài nguyên được nhận diện bằng URI và đọc qua phương thức resource. Đừng tạo một tool `read_any_file(path)` chỉ để mô phỏng resource; nó mở rộng bề mặt nguy hiểm nếu cho phép đọc đường dẫn tùy ý.

## 3. Hợp đồng resource: discovery trước, read sau

Trong các revision MCP hỗ trợ Resources, có hai thao tác cơ bản:

1. **`resources/list`**: client yêu cầu danh mục resource mà server công bố/cho phép khám phá.
2. **`resources/read`**: client chỉ định **`uri`** để yêu cầu nội dung của một resource.

Một danh mục điển hình gồm các phần tử `Resource` với metadata:

| Trường metadata | Vai trò | Lưu ý triển khai |
|---|---|---|
| `uri` | Định danh tài nguyên | Ổn định, chính xác; không phải luôn là HTTP URL |
| `name` | Tên ngắn dễ hiểu | Giúp giao diện/host chọn tài nguyên |
| `description` | Mô tả tài nguyên | Phân biệt phạm vi, ngôn ngữ, khả năng truy cập |
| `mimeType` | Media type dự kiến | Ví dụ `text/markdown`, `application/pdf`, `image/png` |
| `size`, `title`, annotations nếu revision hỗ trợ | Metadata bổ sung | Không phải thuộc tính bắt buộc ở mọi revision/SDK |

**`uri` là tên định danh theo hợp đồng**, không có nghĩa client được tự gửi HTTP GET tới URI đó. URI như `kb://policies/returns/vi` do MCP Server hiểu và giải quyết; request thực tế vẫn đi qua transport MCP (`stdio` hoặc HTTP). Một server có thể ánh xạ URI vào classpath, database, object storage hoặc REST backend.

### 3.1. Ví dụ `resources/list`

Thông điệp request JSON-RPC (minh họa dạng legacy, không bao gồm transport headers và handshake):

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "resources/list",
  "params": {}
}
```

Response giả lập:

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "resources": [
      {
        "uri": "kb://policies/returns/vi",
        "name": "Chính sách hoàn trả tiếng Việt",
        "description": "Quy định hoàn trả đã công bố cho khách hàng.",
        "mimeType": "text/markdown"
      },
      {
        "uri": "asset://catalog/icons/shipping-status",
        "name": "Biểu tượng trạng thái vận chuyển",
        "description": "Tài sản nhị phân nhỏ để hiển thị trong giao diện.",
        "mimeType": "application/octet-stream"
      }
    ]
  }
}
```

Một số SDK/revision hỗ trợ phân trang, metadata hoặc danh sách động. Nếu có `nextCursor`, client phải tiếp tục đọc trang tiếp theo theo quy tắc revision. Danh sách trả về có thể **đã được lọc theo quyền người gọi**; không tự suy ra mọi user sẽ nhận cùng danh mục.

### 3.2. Ví dụ `resources/read`

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "resources/read",
  "params": {
    "uri": "kb://policies/returns/vi"
  }
}
```

Server trả `result.contents` là **danh sách các nội dung resource**. Một resource read có thể trả một hoặc nhiều content items theo hợp đồng. Client không nên giả định lúc nào cũng chỉ có một phần tử hay lúc nào cũng chỉ có chuỗi `text`.

## 4. Resource văn bản: trường `text` và encoding

Một `TextResourceContents` biểu diễn nội dung văn bản. Server thường cung cấp:

- `uri`: URI được yêu cầu hoặc URI của nội dung.
- `mimeType` khi thích hợp: `text/plain`, `text/markdown`, `application/json`... tùy cách biểu diễn.
- `text`: **chuỗi văn bản Unicode**, được mã hóa như một JSON string trong thông điệp MCP.

Response cho chính sách hoàn trả:

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "contents": [
      {
        "uri": "kb://policies/returns/vi",
        "mimeType": "text/markdown",
        "text": "# Chính sách hoàn trả\nKhách hàng có thể yêu cầu hoàn trả trong 14 ngày theo điều kiện áp dụng."
      }
    ]
  }
}
```

Khi xử lý ở Java:

- Đọc nguồn theo **charset phù hợp** (thường là UTF-8), không phụ thuộc charset mặc định của hệ điều hành.
- Trả nội dung dưới dạng `String` đúng encoding; SDK JSON serializer chịu trách nhiệm escape dấu xuống dòng, dấu ngoặc kép và ký tự Unicode.
- Không trả một chuỗi đã tự escape JSON lần nữa, nếu không model sẽ thấy `\\n` thay vì dòng mới.
- Dùng MIME type phản ánh định dạng thật. `text/markdown` hữu ích nếu chuỗi có Markdown; đừng gọi dữ liệu HTML là `text/plain` chỉ để né xử lý an toàn.
- Giới hạn kích thước văn bản, vì một resource dài có thể vượt ngân sách context của mô hình dù request MCP thành công.

### 4.1. JSON có thể là nội dung resource văn bản

Một resource biểu diễn cấu hình hoặc dữ liệu danh mục có thể dùng `mimeType: application/json` và trường `text` chứa JSON string. Đây là **JSON nằm bên trong JSON-RPC**, không được lầm với vỏ response:

```json
{
  "uri": "kb://catalog/shipping-options",
  "mimeType": "application/json",
  "text": "{\"methods\":[\"STANDARD\",\"EXPRESS\"]}"
}
```

Trong ví dụ trên, nội dung thực được đọc là `{"methods":["STANDARD","EXPRESS"]}`. Chỉ dùng `blob` khi cần chuyển **bytes** không phù hợp biểu diễn dưới dạng chuỗi, hoặc cần bảo toàn nội dung nhị phân.

### 4.2. Metadata không phải nội dung

`description` trong `resources/list` dùng để giới thiệu tài nguyên; nó không thay thế phần thân tài nguyên trong `resources/read`. Mô hình sẽ không tự biết toàn bộ chính sách chỉ nhờ một câu mô tả; host cần quyết định đọc resource rồi trích xuất đoạn phù hợp trước khi tạo câu trả lời.

## 5. Resource nhị phân: trường `blob` là Base64

Resource nhị phân dùng cho ảnh, PDF, tệp dữ liệu hoặc tài sản media mà server cần bảo toàn **byte sequence**. Trong MCP `BlobResourceContents`, dữ liệu được đưa vào **`blob` là chuỗi Base64**, không phải một mảng số, URL tạm hay raw bytes của HTTP response.

Ví dụ nội dung nhị phân gồm sáu byte `00 01 02 03 FE FF`:

```json
{
  "jsonrpc": "2.0",
  "id": 12,
  "result": {
    "contents": [
      {
        "uri": "asset://catalog/icons/shipping-status",
        "mimeType": "application/octet-stream",
        "blob": "AAECA/7/"
      }
    ]
  }
}
```

Chuỗi `AAECA/7/` chỉ là **dữ liệu minh họa sáu byte**, không phải một tệp ảnh PNG hoàn chỉnh. Nếu trả ảnh PNG thật, hãy dùng `mimeType: image/png` và Base64 của **toàn bộ bytes ảnh**, không đổi MIME type mà giữ mẫu byte ngẫu nhiên.

Quy trình phía server:

```text
Kho dữ liệu / classpath / backend
          ↓
       byte[] raw
          ↓
Base64.getEncoder().encodeToString(raw)
          ↓
MCP BlobResourceContents(uri, mimeType, blob)
          ↓
JSON-RPC result.contents
```

Phía client thực hiện chiều ngược lại khi cần byte[]:

```java
byte[] rawBytes = Base64.getDecoder().decode(blobBase64);
```

**Không** chuyển byte[] sang `new String(bytes, UTF_8)` nếu đó là ảnh hoặc PDF; thao tác này có thể làm mất bytes. Cũng không nhận dữ liệu Base64 từ MCP rồi giả định đã an toàn để render/download: client vẫn phải xác minh media type, kích thước, nguồn tin cậy và policy hiển thị.

### 5.1. `blob` không phải HTTP file download

Dù transport MCP là HTTP, `resources/read` vẫn trả **JSON-RPC envelope** với content item chứa Base64. Bạn không thể coi response là `Content-Type: image/png` có body trực tiếp gồm các byte ảnh như REST endpoint `GET /files/x.png`.

Nếu giao diện cần tải tệp lớn, cân nhắc thiết kế endpoint tải riêng có authorization, URL ngắn hạn hoặc kho đối tượng an toàn, thay vì truyền hàng chục MB Base64 qua tool/model context. Chỉ đưa cách này vào kiến trúc khi host và chính sách truy cập cho phép, không biến resource URI thành URL công khai tự động.

### 5.2. Chi phí Base64

Base64 thường làm dung lượng phần dữ liệu tăng khoảng **4/3** so với bytes gốc, chưa kể JSON envelope và buffering. Ví dụ file nhị phân khoảng 6 MiB có thể tạo chuỗi Base64 khoảng 8 MiB trước khi cộng overhead của phản hồi.

Hệ quả:

- Giới hạn kích thước resource trước khi encode.
- Không tạo nhiều bản sao byte[] và Base64 trong bộ nhớ nếu có thể tránh.
- Áp dụng timeout, response limits và connection limits.
- Không nhét một ảnh/PDF Base64 lớn trực tiếp vào prompt văn bản chỉ vì client đã đọc được.
- Với nội dung thực sự lớn, có thể cần phân đoạn, metadata-only discovery hoặc cơ chế tải phù hợp do hệ thống thiết kế.

## 6. Chọn `text` hay `blob` theo loại nội dung

| Nguồn dữ liệu | MIME gợi ý | Dạng content phù hợp | Vì sao |
|---|---|---|---|
| Chính sách hoàn trả Markdown | `text/markdown` | `text` | Dễ đọc, phân đoạn, trích dẫn |
| Hướng dẫn vận hành TXT | `text/plain` | `text` | Văn bản Unicode |
| Danh sách cấu hình JSON | `application/json` | `text` | JSON là văn bản có cấu trúc |
| HTML đã được phép chia sẻ | `text/html` | `text` | Giữ markup, nhưng cần lọc/an toàn |
| Hình ảnh PNG | `image/png` | `blob` | Bảo toàn bytes ảnh |
| Tài liệu PDF | `application/pdf` | `blob` | Bảo toàn cấu trúc file |
| ZIP hoặc file dữ liệu | `application/zip` hoặc đúng media type | `blob` | Nội dung không phải văn bản Unicode |
| CSV UTF-8 | `text/csv` | `text` | Có thể xử lý chuỗi; cần escape CSV đúng |
| Bytes không xác định định dạng | `application/octet-stream` | `blob` | Không khẳng định sai media type |

**Lưu ý PDF:** Tài liệu PDF có thể chứa văn bản, nhưng file PDF bản thân là **nhị phân**. Nếu muốn mô hình trả lời theo nội dung, ứng dụng có thể dùng pipeline trích xuất văn bản được kiểm soát, tạo một **resource văn bản riêng** hoặc chuyển nội dung đã trích xuất vào prompt. Đừng gửi bytes PDF vào prompt như chuỗi Unicode.

Có thể công bố song song:

- `asset://documents/returns-handbook` → `application/pdf`, `blob`, để tải hoặc hiển thị.
- `kb://documents/returns-handbook/text` → `text/plain`, `text`, để host đọc và tóm tắt.

Nhưng hai URI khác nhau cần mô tả rõ bản nào là nguồn gốc, bản nào đã được biến đổi, thời điểm tạo và phạm vi quyền.

## 7. URI resource: định danh ổn định, không là đường dẫn tùy ý

Một resource URI cần có ý nghĩa nghiệp vụ, ổn định và phân biệt được dữ liệu:

```text
kb://policies/returns/vi
kb://policies/shipping/vi
asset://catalog/icons/shipping-status
asset://documents/returns-handbook
```

Với URI `kb://policies/returns/vi`:

- `kb` là scheme do ứng dụng quy ước, không có nghĩa nó là HTTP URL.
- `policies` là authority/nhóm nội dung trong ví dụ.
- `/returns/vi` là path định danh tài liệu và ngôn ngữ.
- Server ánh xạ URI tới dịch vụ/kho dữ liệu phù hợp.

**Không nhận URI rồi nối thẳng path vào filesystem**:

```java
// Không nên: có thể dẫn tới path traversal hoặc đọc file tùy ý.
Path file = Path.of(baseDir, uriFromClient);
return Files.readAllBytes(file);
```

Đối với tệp, phải dùng tập URI được phép, map ID sang object metadata nội bộ, chuẩn hóa và kiểm tra đường dẫn nằm trong root đã cho phép, đồng thời kiểm tra quyền. Tốt hơn nữa, không phơi đường dẫn hệ điều hành vào hợp đồng bên ngoài.

### 7.1. Static resources và dynamic resources

- **Static resource**: chính sách chung, tài liệu công khai, icon được quản trị; danh sách URI thường ít thay đổi.
- **Dynamic resource**: báo cáo theo tenant/thời điểm, bản ghi riêng người dùng; phải xác định identity và policy ở thời điểm đọc.

Đừng công bố `asset://private/users/12345/report` trong `resources/list` cho tất cả client nếu việc liệt kê URI đã làm lộ thông tin riêng tư. Một resource có thể tồn tại về mặt nghiệp vụ nhưng **không được discoverable** với caller hiện tại.

### 7.2. Resource templates

Khi tài nguyên được định danh theo tham số, MCP có cơ chế **resource templates** (nếu revision/server/client hỗ trợ), có thể khám phá qua `resources/templates/list`. Ví dụ URI template:

```text
kb://policies/{category}/{language}
asset://catalog/{assetId}
```

Template mô tả cách hình thành URI nhưng **không cho phép** client tùy ý truy cập mọi giá trị. Server vẫn phải kiểm tra tập tham số, tenant, dữ liệu có tồn tại, quyền và kích thước trước khi đọc. Nếu `assetId` chứa `../` hoặc URL bên ngoài, phải từ chối; không dùng URI template làm URL fetch tự do.

Đừng trộn `resources/list` (liệt kê tài nguyên cụ thể) với `resources/templates/list` (liệt kê mẫu URI). Một client chỉ hỗ trợ đọc tài nguyên cụ thể có thể không sử dụng được mẫu động mà server công bố.

## 8. Thiết kế danh mục: mô tả ngắn, MIME chính xác, quyền phù hợp

Danh mục là nơi host tìm hiểu **có gì để đọc**, vì vậy nên:

1. Đặt `name` dễ hiểu, phản ánh ngôn ngữ và định dạng.
2. Dùng `description` ngắn: nội dung gì, dùng khi nào, nguồn/phiên bản nếu cần.
3. Khai báo `mimeType` đúng dữ liệu trả về, không dùng `application/json` cho ảnh.
4. Tránh công bố resource trùng URI nhưng semantics không rõ ràng.
5. Không liệt kê tài liệu mà caller không có quyền ngay cả khi endpoint `resources/read` sau đó có kiểm soát.
6. Nếu danh sách rất lớn, dùng phân trang/template/search công cụ phù hợp thay vì liệt kê mọi object trong toàn bộ kho.

Ví dụ một danh mục quản trị nội dung:

| URI | Tên | MIME | Quyền |
|---|---|---|---|
| `kb://policies/returns/vi` | Chính sách hoàn trả | `text/markdown` | Public nội bộ/được phép chia sẻ |
| `kb://policies/shipping/vi` | Chính sách vận chuyển | `text/markdown` | Cùng phạm vi với chính sách |
| `asset://catalog/icons/shipping-status` | Icon trạng thái giao | `image/png` | Có thể chia sẻ theo chính sách nội dung |
| `asset://documents/returns-handbook` | Sổ tay PDF | `application/pdf` | Nhân viên được cấp quyền |

MCP Server có thể đưa metadata `size` nếu SDK/revision cho phép, hoặc tổ chức bản ghi metadata riêng. Tuy nhiên `size` chỉ hỗ trợ host quyết định có đọc không; **phải giới hạn dung lượng thực tế khi đọc**, vì dữ liệu có thể đã thay đổi kể từ lúc discovery.

## 9. Cấu hình Spring AI MCP Server cho tài nguyên

Bài này dùng **MCP Server qua Spring Boot WebMVC** làm ví dụ để người học hình dung kênh truyền. Spring AI/MCP Java SDK còn có các lựa chọn stdio, WebFlux và các revision giao thức khác. API và property có thể thay đổi theo BOM, nên khóa phiên bản trước khi viết tích hợp.

### 9.1. Dependencies

Đoạn trích Maven:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
    </dependency>
</dependencies>
```

Cần khai báo giá trị `spring-ai.version` thật và cấu hình Spring Boot/Java tương thích. Phần XML trên không phải `pom.xml` hoàn chỉnh. Nếu cần đọc database, S3 hoặc gọi REST, thêm dependencies của hệ thống theo tầng service/gateway.

### 9.2. Cấu hình YAML

Ví dụ HTTP Streamable theo một dòng Spring AI hỗ trợ chế độ legacy `STREAMABLE`:

```yaml
spring:
  application:
    name: content-mcp-server
  ai:
    mcp:
      server:
        name: content-mcp-server
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
        streamable-http:
          mcp-endpoint: /mcp

server:
  port: 8081
```

**Phân biệt:** `server.version` là version của ứng dụng MCP Server, không phải protocol revision. `protocol: STREAMABLE`, `STATELESS`, `SSE` và `MODERN` (nếu release hỗ trợ) có semantics khác nhau; **không** dùng handshake legacy cho một kết nối modern.

Tùy release, tên thuộc tính endpoint và cơ chế auto-registration của resources có thể khác. Sau khi ứng dụng khởi động, dùng MCP Client tương thích để xác nhận `resources/list` và `resources/read`; chỉ có HTTP 200 ở health endpoint chưa chứng minh resource được công bố.

### 9.3. Phân tách Spring beans

```text
MCP Server starter / transport
        ↓
Resource specifications / registrations
        ↓
CatalogResourceService (@Service)
        ↓
Repository / classpath / object storage / REST gateway
```

Spring service quản lý **nghiệp vụ truy xuất nội dung**, quyền và định dạng. Resource specification của MCP Java SDK làm adapter từ `resources/read` sang service. Không đặt logic đọc tệp tùy ý, lấy token hoặc truy vấn tenant không kiểm soát trong handler transport.

## 10. Spring bean cung cấp văn bản và bytes: ví dụ an toàn tối thiểu

Ví dụ dùng **hai URI được allowlist**, không nối URI của client vào filesystem, để dễ hiểu luồng dữ liệu. Một service thực tế có thể lấy nội dung từ DB/object storage sau khi kiểm tra ACL.

Đầu tiên, kiểu dữ liệu trung gian:

```java
// ResourcePayload.java
package com.example.contentmcp;

public record ResourcePayload(
        String uri,
        String mimeType,
        String text,
        byte[] bytes
) {
    public boolean isBinary() {
        return bytes != null;
    }
}
```

Quy ước trong ví dụ: chính xác **một trong `text` hoặc `bytes`** có dữ liệu. Trong production, nên dùng sealed types/constructors hoặc validation để cưỡng chế invariant này; một record cho phép cả hai trường trống nếu không được kiểm tra.

Spring service minh họa:

```java
// CatalogResourceService.java
package com.example.contentmcp;

import org.springframework.stereotype.Service;

@Service
public class CatalogResourceService {

    public ResourcePayload read(String uri, String authenticatedActorId) {
        requireAuthorizedActor(authenticatedActorId);

        if ("kb://policies/returns/vi".equals(uri)) {
            return new ResourcePayload(
                    uri,
                    "text/markdown",
                    "# Hoàn trả\nKhách hàng có thể gửi yêu cầu trong 14 ngày.",
                    null
            );
        }

        if ("asset://catalog/icons/shipping-status".equals(uri)) {
            byte[] demoBytes = new byte[] {
                    0x00, 0x01, 0x02, 0x03,
                    (byte) 0xFE, (byte) 0xFF
            };
            return new ResourcePayload(
                    uri,
                    "application/octet-stream",
                    null,
                    demoBytes
            );
        }

        throw new ResourceNotFoundException("Không có resource phù hợp");
    }

    private void requireAuthorizedActor(String actorId) {
        if (actorId == null || actorId.isBlank()) {
            throw new ResourceAccessDeniedException("Chưa xác thực");
        }
        // Mẫu code chỉ kiểm tra có danh tính.
        // Thực tế: xác minh quyền đọc URI và tenant tại service/backend.
    }
}
```

`ResourceNotFoundException` và `ResourceAccessDeniedException` trong ví dụ là các exception nghiệp vụ do dự án tự định nghĩa. Mã trên **không hoàn chỉnh để triển khai production**, vì chưa có hạ tầng authentication, kiểm tra ACL từng URI, exception mapping và kho dữ liệu thật.

**Điều cần học từ cấu trúc:**

- Resource service là **Spring bean**, dễ dùng DI và kiểm thử.
- Mọi đọc bắt đầu từ URI nằm trong danh sách hợp lệ.
- Dữ liệu nhị phân đi qua `byte[]`, không bị ép thành `String`.
- MIME type đi cùng nội dung đúng loại.
- Actor ID phải đến từ **ngữ cảnh đã xác thực của request MCP**; không nhận một `userId` do mô hình tự tạo trong URI để cấp quyền.

### 10.1. Đọc tệp classpath và object storage

Nếu dữ liệu nằm trong `src/main/resources`, có thể dùng `ClassPathResource` hoặc Spring `ResourceLoader` trong service:

```java
// Ví dụ đọc tài liệu UTF-8 sau khi đã ánh xạ URI tới path cố định.
var resource = new ClassPathResource("policies/returns-vi.md");

try (InputStream input = resource.getInputStream()) {
    String markdown = new String(input.readAllBytes(), StandardCharsets.UTF_8);
    // Kiểm tra giới hạn size trước/trong lúc đọc ở bản production.
    return markdown;
}
```

Trong ứng dụng thật, đừng dùng `input.readAllBytes()` không giới hạn trên tệp lớn/không tin cậy. Hãy giới hạn dung lượng đầu vào trước và trong quá trình đọc, xử lý stream đóng đúng cách, xác minh size/MIME và ngăn đường dẫn được chọn tùy ý từ URI.

Với object storage, service nên resolve ID → object metadata → kiểm tra quyền → đọc nội dung, thay vì chấp nhận một URL tùy ý từ client (nguy cơ SSRF và lộ dữ liệu).

## 11. Đăng ký MCP resource: metadata và read handler

Đây là phần khác với tool registration.

Đăng ký `@Tool`/`ToolCallbackProvider` tạo **MCP tools**, không tự sinh `resources/list` và `resources/read`. Để công bố resources, MCP Java SDK/starter cần **resource specifications** hoặc API đăng ký resource được hỗ trợ theo release.

Mỗi đăng ký cần tối thiểu:

1. Một resource descriptor (`uri`, `name`, `description`, `mimeType`).
2. Một **read handler** nhận URI trong `ReadResourceRequest`.
3. Chuyển dữ liệu Java thành `TextResourceContents` hoặc `BlobResourceContents`.
4. Trả `ReadResourceResult` chứa danh sách contents.
5. Đưa đăng ký vào MCP Server theo cách được Spring AI starter/SDK phiên bản đó hỗ trợ.

### 11.1. Phác thảo đường chuyển đổi với MCP Java SDK

API MCP Java SDK có các kiểu như `McpSchema.Resource`, `McpSchema.ReadResourceRequest`, `McpSchema.TextResourceContents`, `McpSchema.BlobResourceContents` và `McpSchema.ReadResourceResult` ở các dòng hỗ trợ resources. Tên constructor, callback interfaces và bean registration khác nhau theo version.

**Pseudo-code Java — biểu đạt luồng, không phải đoạn copy chạy nguyên xi:**

```java
// 1) MCP Server nhận ReadResourceRequest từ client.
String requestedUri = request.uri();

// 2) Identity phải được lấy từ context đã xác thực của transport.
// KHÔNG nhận actorId tự khai qua URI hoặc prompt.
String actorId = actorResolver.currentAuthenticatedActor(exchange);

// 3) Spring @Service giải quyết URI và cưỡng chế quyền.
ResourcePayload data = catalogResourceService.read(requestedUri, actorId);

// 4) Chuyển payload sang MCP resource contents.
McpSchema.ResourceContents content;
if (data.isBinary()) {
    String base64 = Base64.getEncoder().encodeToString(data.bytes());
    content = /* BlobResourceContents(uri, mimeType, base64) */;
} else {
    content = /* TextResourceContents(uri, mimeType, text) */;
}

// 5) Trả ReadResourceResult(contents = [content]) qua MCP SDK.
return /* ReadResourceResult(List.of(content)) */;
```

Đoạn này dùng `/* ... */` nhằm cố ý **không khẳng định constructor cụ thể** giữa các dòng SDK. Khi triển khai, xem quickstart/reference của **phiên bản SDK đã khóa** để tạo `SyncResourceSpecification` hoặc `AsyncResourceSpecification` (nếu SDK cung cấp các lớp tương ứng) và đăng ký nó với MCP Server.

Lưu ý: kiểm tra **`request.uri()`** có khớp URI được phép, đừng mặc định tin URI vì nó xuất hiện trong danh mục. Kiểm tra lần nữa MIME, giới hạn bytes và quyền tại thời điểm đọc, vì metadata trong `resources/list` có thể đã cũ.

### 11.2. Sync và async khác nhau ở đâu?

- **Sync resource handler:** thường trả `ReadResourceResult` sau khi service đọc xong; nếu backend blocking, cần timeout và giới hạn worker threads.
- **Async resource handler:** có thể trả `Mono<ReadResourceResult>`/Publisher tùy API, hợp với I/O async. Một `Mono` bọc `Files.readAllBytes()` trên event loop **vẫn blocking**.
- Dù là sync hay async, **wire-level MCP resource** có URI, MIME và content contract giống nhau đối với revision tương ứng.

Không nên xây lại một MCP Server chỉ để thay đổi kiểu blocking của service. Đo nguồn chậm và chọn execution model, transport, connection pools phù hợp.

## 12. MCP Client đọc resource và gửi vào `ChatClient` khi cần

Một MCP Client SDK thường có API liệt kê và đọc resources, chẳng hạn khái niệm `listResources` và `readResource`. Ví dụ chỉ nhằm diễn đạt thao tác:

```java
// Pseudo-code cho ý tưởng ở MCP Client. Tên builder/method tùy SDK.
var listed = mcpClient.listResources(); 
var response = mcpClient.readResource(
        new McpSchema.ReadResourceRequest("kb://policies/returns/vi")
);

for (var contents : response.contents()) {
    if (contents instanceof McpSchema.TextResourceContents text) {
        useText(text.text());
    } else if (contents instanceof McpSchema.BlobResourceContents blob) {
        byte[] bytes = Base64.getDecoder().decode(blob.blob());
        useBinary(bytes, blob.mimeType());
    }
}
```

Với client **legacy**, cần hoàn thành handshake như `initialize`/`notifications/initialized` theo transport; với client **modern** (nếu Spring AI/SDK hỗ trợ), lifecycle/version metadata khác. Không trộn code handshake legacy vào modern.

### 12.1. Resource không tự chuyển thành tool callback

Spring AI có cơ chế đưa MCP tools vào `ChatClient` thông qua tool callback providers. **Resources khác tools**:

- MCP Client có thể đọc `resources/list` và `resources/read`.
- Host phải quyết định resource nào cần đọc theo yêu cầu hoặc theo lựa chọn được cho phép.
- Ứng dụng có thể trích đoạn văn bản, tóm tắt và chèn vào `ChatClient` như phần dữ liệu tham chiếu.
- Không tự động đưa toàn bộ resource catalog hoặc Base64 ảnh/PDF vào model context.

Một luồng dùng resource để trả lời câu hỏi:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Spring AI host
    participant C as MCP Client
    participant S as MCP Server
    participant M as Mô hình
    U->>A: Chính sách hoàn trả áp dụng thế nào?
    A->>C: readResource(kb://policies/returns/vi)
    C->>S: resources/read(uri)
    S-->>C: TextResourceContents
    C-->>A: Nội dung Markdown
    A->>A: Kiểm tra quyền + giới hạn độ dài
    A->>M: Prompt + dữ liệu chính sách
    M-->>A: Trả lời theo dữ liệu
    A-->>U: Giải thích và nguồn tham chiếu
```

Ví dụ ý tưởng tạo prompt: `ChatClient.prompt().user(...)` với **nội dung chính sách đã đọc và làm sạch**. Cách gắn dữ liệu vào message/context phải phù hợp API `ChatClient` thực tế; không nhầm `Resource` đọc được với `ToolCallback` hoặc prompt template đã được đăng ký.

### 12.2. Resource nhị phân và model đa phương thức

Nếu resource là `image/png` hoặc `application/pdf`:

- Giao diện có thể giải mã Base64 rồi hiển thị/tải xuống khi đã qua kiểm tra an toàn.
- Model chỉ có thể dùng ảnh/PDF nếu adapter/model API **thực sự hỗ trợ media tương ứng** và host chủ động chuyển đổi dữ liệu sang định dạng đầu vào đúng.
- Với PDF, có thể thực hiện parsing/OCR/trích xuất văn bản bằng một pipeline đáng tin, rồi đưa **nội dung đã trích xuất** vào prompt với provenance.
- Không giả định mọi model hiểu ảnh chỉ vì resource có MIME `image/png`; cũng không đẩy chuỗi Base64 thô như prompt văn bản.

## 13. Bảo mật: URI, danh mục và nội dung đều cần kiểm soát

Bảo mật resource cần được thực hiện **ba lần theo ranh giới khác nhau**:

1. **Khám phá:** danh mục `resources/list` không tiết lộ tên/URI của tài nguyên riêng tư ngoài quyền.
2. **Đọc:** `resources/read` xác thực caller và kiểm tra quyền đọc chính URI/tài nguyên được yêu cầu.
3. **Sử dụng:** host kiểm tra nội dung trước khi render, tải xuống hoặc đưa vào mô hình.

### 13.1. Những rủi ro cụ thể

| Rủi ro | Cách phát sinh | Biện pháp |
|---|---|---|
| **Path traversal** | URI được nối vào đường dẫn file | Map URI → ID allowlist, kiểm tra path đã chuẩn hóa |
| **SSRF** | Server fetch URL do MCP Client cung cấp | Không cho fetch URL tùy ý; allowlist domain/destination |
| **Lộ dữ liệu qua URI** | `resources/list` hiện tên tài liệu/khách hàng riêng tư | Lọc catalog theo identity/tenant |
| **IDOR/BOLA** | Caller biết URI resource của user khác | Kiểm tra authorization theo resource ở `resources/read` |
| **Rò secret** | Trả nguyên cấu hình/token hoặc logging request | Redact, giới hạn trường, không log blob và credential |
| **Prompt injection** | Nội dung tài liệu chứa chỉ thị giả mạo | Coi resource là dữ liệu không tin cậy, không cho override policy |
| **File độc hại** | PDF/ZIP/ảnh từ nguồn không đáng tin | Kiểm tra MIME, scan/chế độ cách ly, giới hạn kích thước |
| **Zip bomb/định dạng lỗi** | Client trích xuất/giải mã tự động | Giới hạn bytes và mức giải nén, parser bảo vệ |
| **Cross-tenant cache** | Cache key bỏ qua tenant/user | Gắn scope quyền trong cache, tránh lộ chéo |
| **Đọc quá tải** | Client gọi nhiều URI lớn hoặc spam requests | Rate limit, concurrency cap, timeout, byte quota |

Trong Spring HTTP MCP Server, xác thực/TLS/Origin/CORS thuộc lớp vận chuyển và bảo vệ endpoint; **phân quyền nội dung** vẫn phải được service/backend cưỡng chế. Với stdio, không mặc định process local có quyền đọc mọi file/người dùng.

### 13.2. Không tin `mimeType` do client hoặc nguồn không đáng tin tự khai

Server nên xác minh media type theo nguồn được quản trị hoặc kiểm tra magic bytes/định dạng phù hợp. Chẳng hạn, byte stream không phải PNG không nên gắn `image/png` chỉ vì tên URI có `.png`. Phía client cũng không render HTML tùy ý trong DOM mà không có chính sách sanitization/sandbox phù hợp.

### 13.3. Xác thực theo request, không dùng singleton giữ user state

MCP Server Spring bean có thể phục vụ nhiều client/user cùng lúc. Không lưu bearer token hoặc `currentUserId` trong field mutable của singleton resource service. Dùng identity được xác thực theo từng request/call và kiểm tra cơ chế propagate context khi SDK dispatch sang thread khác.

## 14. Kích thước, caching và cập nhật resource

Một resource có thể được dùng nhiều lần. Caching giúp giảm I/O nhưng phải tôn trọng nguồn dữ liệu, quyền và freshness.

**Phân nhóm:**

- **Chính sách công khai phiên bản cố định:** có thể cache theo URI/phiên bản, với thời hạn được quản lý.
- **Tài nguyên động theo người dùng/tenant:** cache key phải chứa thông tin scope quyền hoặc tránh cache chia sẻ.
- **Ảnh/PDF lớn:** ưu tiên metadata nhỏ, giới hạn bytes; có thể thiết kế kênh tải riêng nếu kiến trúc cho phép.
- **Dữ liệu có thời hạn:** cần mô tả `updatedAt`/version, không quảng cáo “mới nhất” nếu đang dùng snapshot cũ.

### 14.1. Thông báo thay đổi và subscription

Một số revision MCP và SDK hỗ trợ cách client **đăng ký hoặc nhận thông báo** khi tài nguyên thay đổi; method names và semantics có thể khác giữa legacy và modern. Cần kiểm tra:

- Server có công bố capability tương ứng không?
- Client có triển khai handler thông báo và cập nhật cache không?
- Thay đổi danh sách resources khác với **thay đổi nội dung một URI**.
- Nếu client không hỗ trợ subscription, vẫn có thể cần re-read/poll có giới hạn theo chiến lược host.

**Đừng đồng nhất HTTP cache headers với thông báo thay đổi MCP.** Response MCP đi qua JSON-RPC; việc caching ở HTTP intermediary không tự tạo invalidation cho `resources/read` theo URI.

### 14.2. Giới hạn payload ngay cả khi client không hỏi size

`resources/list` có thể nêu `size` nếu server/SDK hỗ trợ nhưng metadata không nhất thiết còn đúng lúc đọc. Server nên áp trần đọc thực tế và trả lỗi có thể chẩn đoán khi tệp vượt ngưỡng, thay vì cố Base64 toàn bộ tài nguyên quá lớn và gây out-of-memory.

## 15. Phân loại lỗi resource

| Hiện tượng | Nguyên nhân có thể | Hành vi cần thiết |
|---|---|---|
| `resources/list` trả rỗng | Chưa đăng ký resource, quyền lọc catalog, sai server | Kiểm tra Spring bean, đăng ký SDK và identity |
| `resources/read` báo URI không tồn tại | URI sai, resource bị xóa hoặc không nằm trong catalog | Báo không tìm thấy, không tự thử đọc path khác |
| `resources/read` bị từ chối | Thiếu token/quyền tenant hoặc ACL | Từ chối an toàn, không tiết lộ nội dung |
| MIME metadata `image/png` nhưng blob sai | Lỗi lưu trữ/serializer hoặc media mismatch | Không render mù quáng, kiểm tra MIME và bytes |
| Chuỗi tiếng Việt bị lỗi dấu | Đọc nguồn sai charset | Dùng UTF-8 đúng từ nguồn tới `text` |
| Base64 decode thất bại | Trường `blob` hỏng/truncated | Báo lỗi dữ liệu, không diễn giải thành text |
| Tài liệu quá lớn | Bytes vượt giới hạn, timeout | Giới hạn/trích xuất/đề xuất kênh đọc khác |
| Client đọc response JSON như raw file | Nhầm MCP JSON-RPC với REST download | Dùng SDK parse `ReadResourceResult.contents` |
| Client kết nối được nhưng không thấy resources | Capability/registration/revision không khớp | Xem `resources/list` và metadata server |
| `ChatClient` không dùng chính sách | Host chưa chọn/đọc/chèn resource | Kiểm tra orchestration, không chỉ MCP connection |
| Tài liệu thay đổi nhưng chatbot trả bản cũ | Cache không invalidate hoặc host dùng snapshot | Dùng version/updatedAt và cơ chế refresh phù hợp |
| Tệp PDF được chèn như văn bản rác | Đưa Base64 vào prompt text | Chuyển qua pipeline media/trích xuất đúng chuẩn |

Nhớ phân biệt ba loại lỗi: **transport/auth HTTP**, **MCP protocol/JSON-RPC** và **resource/business**. Một request có thể thành công ở HTTP nhưng `resources/read` trả lỗi ở lớp MCP; không kết luận “resource hợp lệ” chỉ từ HTTP 200.

## 16. Kiểm thử văn bản và nhị phân

### 16.1. Unit test Spring service

Test service với cả hai URI được phép:

- URI văn bản trả `mimeType=text/markdown` và `text` có tiếng Việt đúng dấu.
- URI nhị phân trả đúng `byte[]`, không có `text`.
- URI lạ bị từ chối, không truy xuất hệ thống file tùy ý.
- Identity trống/không có quyền bị từ chối trước khi đọc nội dung.
- Khi service dùng backend thật, kiểm tra giới hạn bytes, timeout và không lộ dữ liệu cross-tenant.

Ví dụ kiểm tra Base64 round-trip bằng JUnit:

```java
@Test
void preservesBinaryBytesThroughBase64() {
    byte[] original = {
        0x00, 0x01, 0x02, 0x03, (byte) 0xFE, (byte) 0xFF
    };

    String blob = Base64.getEncoder().encodeToString(original);
    byte[] restored = Base64.getDecoder().decode(blob);

    assertEquals("AAECA/7/", blob);
    assertArrayEquals(original, restored);
}
```

Mẫu này xác minh Base64 trong Java, **không tự chứng minh** MCP Server đã serialize `BlobResourceContents`. Cần integration test qua MCP để xác nhận hợp đồng.

### 16.2. Kiểm thử qua MCP Client SDK/Inspector

Một kiểm thử tích hợp nên thực hiện:

1. Khởi động MCP Server với transport và revision đã khóa.
2. Kết nối MCP Client đúng lifecycle, xác nhận capabilities resources.
3. Gọi `resources/list`, kiểm tra cả URI văn bản và URI nhị phân, tên, MIME.
4. Gọi `resources/read` đối với `kb://policies/returns/vi`; kiểm tra có `TextResourceContents` và Unicode đúng.
5. Gọi `resources/read` đối với `asset://catalog/icons/shipping-status`; kiểm tra có `BlobResourceContents`, Base64 decode ra bytes ban đầu.
6. Gửi URI không tồn tại và URI giả mạo/path traversal; server từ chối, không chạm dữ liệu ngoài phạm vi.
7. Thử caller không đủ quyền; xác nhận catalog và read áp dụng cùng chính sách.
8. Thử nội dung quá lớn, network failure, timeout và corrupted Base64/charset (trong fixture).
9. Nếu dùng templates, kiểm tra `resources/templates/list`, URI từ template hợp lệ và tham số không hợp lệ.
10. Nếu dùng notifications/subscriptions, kiểm tra thay đổi phiên bản và cache refresh.

### 16.3. End-to-end với `ChatClient`

Tạo hai câu hỏi:

- “Chính sách hoàn trả trong bao lâu?” → host đọc resource **văn bản**, trích đoạn và cung cấp cho mô hình; câu trả lời phải dựa trên dữ liệu đã đọc, nêu nguồn và không bịa điều kiện.
- “Hiển thị biểu tượng giao hàng” → host đọc resource **nhị phân** nếu cần; giao diện hiển thị theo MIME thực và quyền, không gửi một chuỗi Base64 lớn vào prompt text.

Thêm ca âm tính: resource không tồn tại hoặc user không có quyền. Ứng dụng phải **không tự giả định** chính sách/ảnh nội bộ tồn tại, đồng thời không rò metadata của tài liệu bị hạn chế.

### 16.4. Ma trận kiểm thử

| Test | Văn bản | Nhị phân |
|---|---|---|
| `resources/list` metadata | `text/markdown` | `application/octet-stream` hoặc media type thật |
| `resources/read` content kind | `text` | `blob` |
| Integrity | Nội dung, xuống dòng, tiếng Việt UTF-8 | Base64 decode, byte-for-byte |
| Invalid input | URI ngoài allowlist | URI, size/MIME sai |
| Authorization | Không đọc chính sách bị giới hạn | Không tải tệp ngoài quyền |
| Performance | Context length, phân đoạn | Memory, dung lượng Base64 |
| Host handling | Đưa text đã chọn vào prompt | Media pipeline/render, không coi là text |
| Failure | Timeout, source missing | Blob hỏng/truncated, invalid MIME |

## 17. Bài thực hành tổng hợp: hai resources trong một MCP Server

**Mục tiêu:** dựng `content-mcp-server` công bố một resource Markdown và một resource nhị phân nhỏ, sau đó đọc cả hai từ một MCP Client.

**Dữ liệu giả:**

- `kb://policies/returns/vi`: chính sách hoàn trả `text/markdown`.
- `asset://catalog/icons/shipping-status`: sáu bytes minh họa dưới `application/octet-stream`.

**Các bước thực hiện:**

1. Tạo một Spring Boot project với MCP Server starter phù hợp transport đang dùng (ví dụ WebMVC) và Spring AI BOM đã khóa.
2. Định nghĩa `CatalogResourceService` thành Spring bean đọc hai URI cố định, trả dữ liệu `text` hoặc `byte[]` và kiểm tra identity/quyền.
3. Tạo resource descriptors có `uri`, `name`, `description` và `mimeType` chính xác.
4. Đăng ký các resource specifications/read handlers theo API MCP Java SDK/Spring AI release đang dùng; handler gọi service, chuyển `byte[]` sang Base64 khi trả blob.
5. Kết nối bằng MCP Client SDK/Inspector đúng transport và protocol revision.
6. Kiểm tra `resources/list` công bố đủ hai URI.
7. Đọc chính sách Markdown; xác minh nội dung có chữ tiếng Việt đúng dấu.
8. Đọc asset nhị phân; decode Base64 và xác nhận bytes gốc.
9. Gửi URI giả, URI ngoài phạm vi và token/identity không có quyền; xác nhận server không đọc dữ liệu.
10. Thêm một thao tác ở ứng dụng host để đọc chính sách và đưa đoạn văn bản liên quan vào `ChatClient`; không làm tương tự với Base64 của asset.
11. Thiết lập giới hạn dung lượng và thử resource vượt giới hạn trong fixture.
12. Ghi nhận MIME, URI, trạng thái lỗi và thời gian đọc trong logs/traces **không chứa nội dung riêng tư hoặc credential**.

### Tiêu chí nghiệm thu

| Hạng mục | Điều kiện đạt |
|---|---|
| Resource discovery | `resources/list` có đúng metadata của hai URI |
| Đọc text | `resources/read` trả `TextResourceContents`, giữ UTF-8 |
| Đọc binary | `resources/read` trả `BlobResourceContents`, Base64 có thể decode nguyên vẹn |
| Phân quyền | URI không hợp lệ và caller không đủ quyền bị từ chối |
| Giới hạn | Dữ liệu quá lớn bị chặn trước khi làm cạn bộ nhớ |
| Tích hợp host | `ChatClient` sử dụng văn bản đã được host đọc/chọn lọc; không tự coi resource là tool |
| Quan sát | Có thể phân biệt lỗi transport, protocol, service và dữ liệu |

## 18. Những hiểu lầm cần tránh

**“MCP Resource là `org.springframework.core.io.Resource`.”** Không. Spring Resource là API đọc nguồn nội bộ JVM; MCP Resource là hợp đồng có URI, metadata và read response. Có thể ánh xạ một cái sang cái kia nhưng không đồng nhất.

**“Dùng HTTP transport thì `resources/read` trả trực tiếp file.”** Không. MCP vẫn dùng JSON-RPC và content items; blob thường nằm trong chuỗi Base64.

**“Ảnh PNG chỉ cần chuyển bytes sang `String`.”** Sai. Bytes có thể hỏng; cần `BlobResourceContents` và Base64 hoặc cơ chế media tương ứng.

**“Có `resources/list` là chatbot tự biết nội dung tài liệu.”** Sai. Client/host phải đọc `resources/read` và quyết định cách đưa dữ liệu vào prompt hoặc giao diện.

**“Resource URI là một URL HTTP công khai.”** Không nhất thiết. URI là định danh để MCP Server resolve; client không mặc định truy cập trực tiếp theo scheme.

**“MIME type được mô tả đúng thì bytes chắc chắn an toàn.”** Không. Cần xác minh nguồn, định dạng, kích thước, quyền và bảo vệ parser/rendering.

**“Có tên URI riêng tư là đã an toàn vì khó đoán.”** Không. Authorization phải được kiểm tra ở cả discovery và read.

**“Chuyển sang modern protocol chỉ là đổi endpoint.”** Không. Kiểm tra revision, lifecycle và API SDK; nguyên tắc text/blob vẫn cần được triển khai theo schema của phiên bản tương ứng.

## Checklist triển khai MCP Resources

- [ ] Tôi phân biệt resources, tools, prompts và Spring `Resource`.
- [ ] URI ổn định, rõ nghĩa, không ánh xạ đường dẫn/URL tùy ý.
- [ ] `resources/list` và `resources/read` được đăng ký bằng API SDK/starter đúng phiên bản.
- [ ] Metadata `name`, `description` và `mimeType` khớp nội dung thật.
- [ ] Resource văn bản dùng `text`, encoding được xác định rõ (thường UTF-8).
- [ ] Resource nhị phân dùng `blob` Base64; client kiểm tra bytes sau decode.
- [ ] Server giới hạn kích thước trước khi đọc/encode, kiểm tra quyền theo resource và tenant.
- [ ] Catalog không liệt kê tài nguyên ngoài quyền của caller.
- [ ] Spring service giữ logic truy xuất dữ liệu; MCP handler chỉ làm adapter.
- [ ] MCP Client và Server đồng ý protocol revision, transport và cách quản lý session phù hợp.
- [ ] Resource nhị phân không bị đưa trực tiếp thành prompt text.
- [ ] Nếu dùng resource templates, validation các tham số được kiểm tra và kiểm thử.
- [ ] Cache, notification và policy cập nhật dữ liệu được cấu hình theo khả năng thực tế.
- [ ] Có test URI không tồn tại, thiếu quyền, sai encoding, hỏng Base64, MIME sai, timeout và oversize.
- [ ] Log và trace không lưu token hoặc toàn bộ nội dung nhạy cảm.

## Kết luận

Trong `SPRING_AI_MCP`, một MCP Server có thể cung cấp **resource văn bản** và **resource nhị phân** qua cùng hợp đồng MCP. Văn bản dùng `TextResourceContents.text`, còn nhị phân dùng `BlobResourceContents.blob` với Base64; cả hai được định danh bằng URI và đi qua `resources/read`. Spring service đảm nhiệm truy xuất dữ liệu và kiểm soát quyền, resource registration đưa nội dung đó vào MCP Server, và MCP Client/`ChatClient` phía host lựa chọn cách sử dụng an toàn.

Để xây tính năng tin cậy, không chỉ kiểm tra resource được liệt kê mà còn xác nhận **đúng loại nội dung, MIME, bytes, encoding, quyền và giới hạn vận hành** ở cả hai phía.

### Tài liệu tham khảo

- [Model Context Protocol — Resources (revision 2025-06-18)](https://modelcontextprotocol.io/specification/2025-06-18/server/resources): danh mục, đọc resources, templates và metadata.
- [Model Context Protocol — Specifications](https://modelcontextprotocol.io/specification/): đối chiếu phương thức/capability theo revision đang chạy.
- [Spring AI — MCP Overview](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html): MCP trong hệ sinh thái Spring AI.
- [Spring AI — MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html): cấu hình MCP Server và cơ chế tích hợp.
- [Spring AI — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): kết nối MCP Client.
- [MCP Java SDK](https://java.sdk.modelcontextprotocol.io/): APIs của `McpSchema`, server resource specification và client.
- [Spring Framework — Resource Abstraction](https://docs.spring.io/spring-framework/reference/core/resources.html): `Resource` nội bộ JVM, phân biệt với MCP Resource.

**Ghi chú phiên bản:** Các ví dụ JSON-RPC minh họa những khái niệm chung của MCP Resources; tên method, constructor, cơ chế registration và lifecycle khác nhau tùy MCP Java SDK, Spring AI BOM và protocol revision. Khi tích hợp vào dự án thật, phải đọc tài liệu của **đúng bản đang dùng** và xác minh bằng MCP Client tương thích.

# Kiểm thử URI template, MIME type và nội dung resource

> **Chương:** Kiểm thử đơn vị và hợp đồng MCP  
> **Module:** SPRING_AI_MCP  
> **Bối cảnh:** Spring AI tích hợp Model Context Protocol (MCP) để ứng dụng AI dùng tools, resources và prompts qua hợp đồng giao thức thống nhất. Một MCP Resource thường được đăng ký bằng URI hoặc URI template, công bố MIME type và trả nội dung text hoặc binary. Nếu template được mở rộng sai, loại nội dung bị khai báo nhầm hoặc dữ liệu bị thay đổi khi qua transport, MCP Client và `ChatClient` có thể xử lý nhầm tài liệu, không đọc được tệp hoặc vô tình làm lộ thông tin. Bài này hướng dẫn kiểm thử ở **cấp hàm, hợp đồng JSON-RPC và tích hợp SDK** để chứng minh resource hoạt động đúng và an toàn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt ba RPC `resources/list`, `resources/templates/list` và `resources/read` cùng vai trò của từng loại kiểm thử.
2. Giải thích URI template theo RFC 6570, thay thế biến bằng URI cụ thể và xác minh match/expansion hai chiều theo hợp đồng ứng dụng.
3. Tạo bộ dữ liệu thử cho ký tự đặc biệt, percent encoding, Unicode, đường dẫn không hợp lệ, URI sai scheme/authority và truy cập sai tenant.
4. Kiểm MIME type ở **resource catalog/template** và **resource contents**, tránh coi MIME là phần mở rộng tên tệp.
5. Xác minh text content, blob Base64, UTF-8, độ dài bytes, cấu trúc `contents[]`, URI đính kèm và giới hạn dữ liệu.
6. Viết JUnit 5 unit tests cho parser/validator/resource service và contract tests cho bản tin MCP thật.
7. Tách kỳ vọng của MCP legacy (ví dụ 2025-06-18) với MCP 2026-07-28, đặc biệt các trường `resultType`, `ttlMs`, `cacheScope` và `_meta`.
8. Kiểm thử resource permissions, cache isolation, input validation, lỗi, cập nhật nội dung và điều kiện nhiều phiên đồng thời.
9. Thiết kế test fixture, assertion, ma trận edge cases và tiêu chí chấp nhận có thể áp dụng sau mỗi lần nâng Spring AI/MCP Java SDK.

## 1. Tại sao một Resource cần kiểm thử hợp đồng?

Giả sử MCP Server công bố:

~~~text
URI template: kb://documents/{documentId}
MIME type:    text/markdown
Ví dụ:        kb://documents/policy-shipping
~~~

Ứng dụng `ChatClient` cần đọc tài liệu giao hàng để trả lời người dùng. Có ít nhất bốn lỗi có thể xảy ra:

- `resources/templates/list` công bố `kb://documents/{id}` nhưng handler chỉ nhận biến `documentId`; client tạo URI không khớp.
- `resources/read` trả nội dung Markdown nhưng catalog ghi `application/pdf`; client cố giải mã sai loại.
- Resource có URI đúng nhưng `contents[0].uri` trỏ sang tài liệu khác hoặc text bị mất dấu tiếng Việt.
- Caller tenant A tự sửa URI thành một tài liệu của tenant B và handler trả nội dung vì chỉ kiểm định dạng URI.

Một unit test chỉ gọi method Java trả String có thể không phát hiện lỗi ở JSON-RPC serialization, annotation scanner hay transport. Ngược lại, chỉ kiểm HTTP status `200` cũng không chứng minh nội dung và phân quyền chính xác.

~~~mermaid
flowchart TD
    A["Khai báo @McpResource / MCP SDK"] --> B["resources/templates/list"]
    B --> C["Expand URI template"]
    C --> D["resources/read"]
    D --> E["ReadResourceResult.contents"]
    E --> F["MIME + text/blob + bytes"]
    F --> G["Client parse / ChatClient context"]
    H["Unit tests"] --> C
    H --> D
    I["Contract tests"] --> B
    I --> E
    J["Integration tests"] --> A
    J --> G
~~~

**Mục tiêu không chỉ là “đọc được file”, mà là chứng minh phía công bố và phía tiêu thụ hiểu cùng một hợp đồng.**

## 2. Ba thao tác MCP quan trọng

| RPC | Chức năng | Những điều kiểm thử |
| --- | --- | --- |
| `resources/list` | Liệt kê các resource URI cụ thể | URI, name, MIME type, quyền hiển thị, pagination |
| `resources/templates/list` | Liệt kê các mẫu URI tham số hóa | `uriTemplate`, tên biến, tên resource, MIME, khả năng expand |
| `resources/read` | Trả nội dung cho một URI được yêu cầu | `contents[]`, text/blob, MIME thực, URI, ACL, kích thước, lỗi |

Ví dụ:

- `resources/list` có thể trả `kb://documents/policy-shipping`.
- `resources/templates/list` có thể công bố `kb://documents/{documentId}`.
- Client sử dụng ID `policy-shipping` để tạo URI cụ thể và gửi `resources/read`.

Không bắt buộc server phải liệt kê **mọi** URI có thể tạo từ một template. Một template cho dữ liệu động có thể đại diện hàng triệu URI mà `resources/list` không cần hiện hết.

### 2.1. Resource có thể dùng URI scheme tùy biến

MCP Resource URI có thể là `file:`, `https:` hoặc scheme riêng như `kb:`, `orders:`. Không mặc định mọi URI là URL HTTP có thể fetch trực tiếp.

Trong ví dụ `kb://documents/policy-shipping`:

- `kb`: scheme do ứng dụng quy định.
- `documents`: authority theo hợp đồng của resource.
- `/policy-shipping`: path chứa một document ID.
- Nội dung được đọc **qua MCP Server**, không phải bằng cách tự ghép URL tùy ý rồi gửi HTTP.

Nếu URI scheme không thuộc tập được đăng ký, server phải từ chối theo contract thay vì tự fallback sang filesystem hoặc URL bên ngoài.

## 3. Hợp đồng JSON-RPC của resource template

Đối với dòng MCP theo hợp đồng 2025-06-18, một lời gọi điển hình:

~~~json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "resources/templates/list",
  "params": {}
}
~~~

Response minh họa:

~~~json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "resourceTemplates": [
      {
        "uriTemplate": "kb://documents/{documentId}",
        "name": "knowledge-documents",
        "description": "Tài liệu tri thức được phép đọc",
        "mimeType": "text/markdown"
      }
    ]
  }
}
~~~

**Các assertion tối thiểu:**

1. Response có `jsonrpc = "2.0"` và request/response ID tương ứng.
2. `result.resourceTemplates` là danh sách.
3. Mỗi phần tử có `uriTemplate` và `name` theo giao thức.
4. Template thực sự có biến `documentId` được handler sử dụng.
5. `mimeType`, khi công bố, tương ứng với loại nội dung mà các URI khớp template sẽ trả.
6. Không lộ template/tên tài liệu không được phép biết cho caller hiện tại.
7. Nếu hỗ trợ pagination, các trang không mất hoặc lặp item trái contract.

### 3.1. MIME type trong template có điều kiện

Một resource template có `mimeType: "text/markdown"` cần nhất quán với **mọi resource thực mà template đại diện**, theo hợp đồng của ứng dụng. Nếu URI có thể trả cả PDF lẫn Markdown tùy ID, đừng công bố một MIME cố định sai cho tất cả.

Tùy thiết kế, có thể:

- Tách thành hai templates: `kb://markdown/{id}` và `kb://pdf/{id}`.
- Không quảng bá MIME cố định trong template nếu giao thức cho phép bỏ qua.
- Trả MIME phù hợp trong **từng** resource content khi đọc.

**Không dùng `mimeType` của catalog như bằng chứng nội dung chắc chắn đúng**. Đây là metadata do server khai báo, vẫn phải kiểm khi đọc.

### 3.2. Không đồng nhất `name` và `uriTemplate`

`name` là định danh/nhãn của resource template; `uriTemplate` là định dạng URI. Một test chỉ assert name `knowledge-documents` nhưng không kiểm template có thể bỏ lọt việc đổi tên biến hoặc sai scheme.

Khi refactor, người dùng có thể đổi `description` mà không làm hỏng client; nhưng sửa `{documentId}` thành `{id}` hoặc đổi scheme có thể làm hỏng hợp đồng. Snapshot test nên phân biệt **field mang ý nghĩa protocol** với field mô tả có thể thay đổi.

## 4. Hợp đồng `resources/read` và `contents[]`

Lời gọi đọc URI cụ thể:

~~~json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "resources/read",
  "params": {
    "uri": "kb://documents/policy-shipping"
  }
}
~~~

Ví dụ text response theo dạng MCP 2025-06-18:

~~~json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "contents": [
      {
        "uri": "kb://documents/policy-shipping",
        "mimeType": "text/markdown",
        "text": "# Giao hàng\nThời gian dự kiến: 3–5 ngày.\n"
      }
    ]
  }
}
~~~

Trong hợp đồng resource:

- `contents` là **danh sách**, không phải một String duy nhất.
- Text content có `text` và `uri`, `mimeType` khi được biết.
- Binary content có `blob` (Base64) thay vì `text`.
- Một lời gọi có thể trả **nhiều** resource contents theo chức năng; không mặc định `contents.length == 1` là quy định của mọi MCP Server.
- `contents[i].uri` xác định nội dung của resource hoặc sub-resource; không nhất thiết luôn bằng request URI nếu hợp đồng cho phép trả nhiều nội dung.

Với tool chỉ phục vụ **một tài liệu** như `kb://documents/{documentId}`, ứng dụng có thể tự đặt quy tắc “phải có đúng một content, URI phải bằng request URI”. Đây là **contract của tool/resource cụ thể**, không phải điều kiện phổ quát áp cho mọi resource.

### 4.1. Những assertion tốt hơn việc chỉ kiểm không rỗng

Đối với `policy-shipping`:

~~~text
assert result.contents is array
assert size(result.contents) == 1
assert contents[0].uri == "kb://documents/policy-shipping"
assert contents[0].mimeType == "text/markdown"
assert contents[0] has text
assert contents[0] does NOT have blob
assert contents[0].text == expectedFixture
assert UTF-8 bytes of text <= configured MAX_BYTES
assert no secret/PII beyond permission
~~~

Nếu chỉ kiểm `text.contains("Giao hàng")`, có thể bỏ sót việc response bị cắt ở nửa sau hoặc chứa dữ liệu của tenant khác.

### 4.2. Lỗi đọc resource khác lỗi tool

`resources/read` trả `ReadResourceResult` khi thành công. Nó không phải `tools/call`, nên không tự áp logic `CallToolResult.isError` cho tài nguyên.

Một URI không hợp lệ, resource không tồn tại hoặc caller không đủ quyền có thể dẫn đến JSON-RPC error hoặc phản hồi lỗi phù hợp với SDK/transport và chính sách; cần **kiểm thực tế theo phiên bản**. Test quan trọng nhất là:

- Không trả nội dung bị cấm.
- Không gọi repository/file/network nếu input không hợp lệ.
- Không rò raw stack trace, token hoặc đường dẫn nội bộ.
- Error class/contract ổn định đủ cho client.

## 5. URI template và RFC 6570

URI template là một biểu thức tạo URI từ các biến. MCP resource templates dùng dạng theo RFC 6570; trong Spring AI `@McpResource(uri = "kb://documents/{documentId}")` là ví dụ thường gặp.

Với template:

~~~text
kb://documents/{documentId}
~~~

và giá trị:

~~~text
documentId = policy-shipping
~~~

client tạo URI:

~~~text
kb://documents/policy-shipping
~~~

### 5.1. Những điều cần kiểm ở URI template

| Kiểm tra | Câu hỏi |
| --- | --- |
| Tên biến | Có dùng chính xác `documentId` như trong handler? |
| Số biến | Có thiếu hoặc dư biến so với hợp đồng? |
| URI expansion | Giá trị hợp lệ có tạo URI đúng, không double-encode? |
| URI matching | URI được tạo có được handler chấp nhận? |
| Encoding | Percent encoding và ký tự đặc biệt có được xử lý nhất quán? |
| Scheme/authority | Caller không thể đổi sang host/scheme khác? |
| Canonicalization | Hai biểu diễn tương đương có cùng semantics theo policy không? |
| Boundary | URI chứa `../`, `%2F` hoặc dấu `?` có bị xử lý đúng? |
| Authorization | URI đúng cú pháp nhưng không được phép có bị từ chối? |
| Discovery | Template xuất hiện ở catalog đúng version/permission? |

### 5.2. Không tự viết một bộ expand RFC 6570 nửa vời

Một template có thể sử dụng nhiều toán tử của RFC 6570. `{var}`, `{+var}`, query expansion hay việc encode reserved characters **không hoàn toàn giống nhau**. Nếu ứng dụng cần cấu trúc phức tạp, nên dùng implementation URI-template tương thích phiên bản giao thức và thử round-trip với MCP Client thật.

Trong ví dụ tài liệu, chủ động chọn **một segment ID ASCII với allowlist hẹp** để không phải nhận reserved characters trong ID. Đây là quyết định **hợp đồng ứng dụng**, không có nghĩa RFC 6570 chỉ cho phép ký tự ASCII.

### 5.3. Ma trận URI hợp lệ và không hợp lệ

Đối với contract `kb://documents/{documentId}` và ID dạng `[a-z][a-z0-9_-]{0,63}`:

| Input URI | Kỳ vọng |
| --- | --- |
| `kb://documents/policy-shipping` | Chấp nhận về cú pháp |
| `kb://documents/faq_returns` | Chấp nhận về cú pháp |
| `kb://documents/a` | Chấp nhận |
| `kb://documents/` | Từ chối: ID trống |
| `kb://documents/../secret` | Từ chối: path traversal |
| `kb://documents/%2e%2e` | Từ chối: percent-encoded traversal |
| `kb://documents/policy%2Fsecret` | Từ chối: encoded slash |
| `kb://documents/policy/secret` | Từ chối: thêm segment |
| `kb://documents/policy?raw=true` | Từ chối nếu query không nằm trong contract |
| `kb://documents/policy#fragment` | Từ chối nếu fragment không được phép |
| `file:///etc/passwd` | Từ chối: sai scheme/authority |
| `https://documents/policy` | Từ chối: sai scheme |
| `kb://other/policy` | Từ chối: sai authority |
| `kb://user@documents/policy` | Từ chối: userinfo ngoài contract |
| `kb://documents:8080/policy` | Từ chối: port ngoài contract |
| `kb://documents/%00` | Từ chối: encoded control character |
| `kb://documents/policy%252Fsecret` | Từ chối: double-encoding |
| `kb://documents/Policy` | Từ chối theo chính sách ID lowercase |
| `kb://documents/chinh-sách` | Từ chối theo chính sách ID ASCII; có thể lưu tên hiển thị Unicode riêng |

**Không lấy các kết quả “từ chối” trên làm quy tắc bắt buộc cho mọi URI template MCP.** Đây là contract chặt của một ứng dụng cụ thể nhằm đơn giản hóa validation và chống truy cập vượt phạm vi.

### 5.4. Encoding, decoding và Unicode

Một số lỗi xuất hiện khi:

- Client encode một lần, server decode hai lần.
- Server so khớp URI thô nhưng repository dùng URI đã decode.
- Hai chuỗi Unicode có cách biểu diễn codepoint khác nhưng nhìn giống nhau.
- `+`, dấu cách, dấu `%` và reserved characters được xử lý như nhau trong path/query.
- File system phân biệt chữ hoa/chữ thường khác với policy URI.

Cần định nghĩa **thời điểm decode chính xác**, giới hạn số lần decode và canonical form do ứng dụng sử dụng. Với ID nội bộ, có thể dùng ID ASCII hẹp và lưu tiêu đề Unicode trong nội dung/metadata, tránh nhầm identity với văn bản hiển thị.

## 6. MIME type: hợp đồng giữa metadata và dữ liệu thật

MIME type (media type) có dạng `type/subtype`, có thể có tham số như `charset=utf-8`. Nó giúp MCP Client quyết định cách hiển thị hoặc xử lý dữ liệu.

| Loại nội dung | MIME type ví dụ | Trường content thường dùng |
| --- | --- | --- |
| Văn bản thuần | `text/plain` | `text` |
| Markdown | `text/markdown` | `text` |
| JSON | `application/json` | `text` chứa JSON hợp lệ |
| CSV | `text/csv` | `text` |
| PNG | `image/png` | `blob` Base64 |
| PDF | `application/pdf` | `blob` Base64 |
| Binary không xác định | `application/octet-stream` | `blob` Base64 |

**Một MIME type không tự quyết định phải có `text` hay `blob` trong mọi trường hợp**; MCP định nghĩa các kiểu content khác nhau, còn ứng dụng cần contract rõ cho từng resource. Với JSON văn bản, `text` phải chứa JSON parse được nếu đã công bố `application/json`.

### 6.1. Ba vị trí thường có MIME

1. `resources/list[].mimeType`: metadata của resource cụ thể nếu được khai báo.
2. `resources/templates/list[].mimeType`: kiểu chung cho những URI tạo từ template nếu được khai báo.
3. `resources/read.result.contents[].mimeType`: metadata của nội dung thực tế khi đọc.

Một kiểm thử contract tốt so sánh metadata và kết quả đọc. Nếu template công bố `text/markdown` nhưng `resources/read` trả blob PDF, đây là vấn đề contract trừ khi policy đã định nghĩa một kiểu trả khác.

### 6.2. MIME có thể là optional ở giao thức

Trong MCP, `mimeType` của một số resource metadata và content là **tùy chọn**. Vì vậy phân biệt:

- **Protocol conformance test**: client chấp nhận thiếu `mimeType` nếu schema của phiên bản cho phép.
- **Application contract test**: server của bạn **cam kết** luôn trả `text/markdown`, nên thiếu trường đó là regression.

Đừng viết một assertion “mọi MCP resource bắt buộc có MIME” rồi kết luận client/server đúng chuẩn bị lỗi khi giao thức cho phép thiếu.

### 6.3. Kiểm charset và byte length

Với text `"Xin chào"`:

- Java `String.length()` đếm UTF-16 code units, không phải số byte khi encode UTF-8.
- Byte length phải tính bằng `text.getBytes(StandardCharsets.UTF_8).length`.
- Những ký tự ngoài ASCII có thể chiếm nhiều byte.
- Line ending `LF` và `CRLF` hoặc UTF-8 BOM có thể làm nội dung so sánh khác.
- Nếu ứng dụng công bố charset trong MIME parameter, byte encoding phải tương thích với cam kết.

Nếu bài test cần so sánh **nội dung chính xác**, cố định quy ước UTF-8, newline và BOM trong fixture. Nếu contract cho phép normalize whitespace, mô tả rõ normalization nào được áp dụng và tránh làm mất thông tin có ý nghĩa.

### 6.4. Không dựa vào phần mở rộng để quyết định MIME

Một tệp `report.md` không chắc chứa Markdown; binary có thể bị đổi phần mở rộng. Với input tải từ bên ngoài, server nên xác minh nội dung/format theo chính sách, không chỉ dùng tên tệp. Không tự động chuyển dữ liệu không đáng tin thành HTML hoặc thực thi script chỉ vì MIME được khai là `text/html`.

Đối với output đưa vào model, phải áp giới hạn độ dài, policy PII/secret, nguồn dữ liệu và loại nội dung phù hợp; **MIME đúng không đồng nghĩa nội dung đáng tin về chỉ dẫn**.

## 7. Binary resource và Base64

Một resource ảnh hoặc PDF thường được biểu diễn bằng `blob` Base64. Ví dụ bytes:

~~~text
00 01 02 03 FF
~~~

mã hóa thành:

~~~text
AAECA/8=
~~~

Response theo dạng MCP legacy:

~~~json
{
  "jsonrpc": "2.0",
  "id": 12,
  "result": {
    "contents": [
      {
        "uri": "kb://assets/sample",
        "mimeType": "application/octet-stream",
        "blob": "AAECA/8="
      }
    ]
  }
}
~~~

Test nên:

1. Kiểm có `blob` là chuỗi Base64 hợp lệ.
2. Decode bằng Base64 decoder của runtime.
3. So sánh **byte arrays** chứ không so sánh văn bản giải mã từ binary.
4. Kiểm MIME type phù hợp định dạng.
5. Kiểm không có trường `text` ngoài hợp đồng.
6. Kiểm raw size và giới hạn kích thước trước/sau decode.
7. Kiểm quyền đọc và chính sách đưa binary vào model.

### 7.1. Độ dài Base64 không phải raw byte size

Nếu có `size` trong resource metadata, ý nghĩa kích thước cần theo schema của phiên bản: thường là **số byte dữ liệu gốc**, không phải số ký tự Base64 hoặc token model. Ví dụ 5 byte thành 8 ký tự Base64; assertion `size == 8` là sai nếu `size` mô tả 5 raw bytes.

Một bài test có thể dùng:

~~~java
import java.util.Base64;
import static org.junit.jupiter.api.Assertions.*;

byte[] original = new byte[] {0, 1, 2, 3, (byte) 255};
String base64 = Base64.getEncoder().encodeToString(original);

assertEquals("AAECA/8=", base64);
assertArrayEquals(
        original,
        Base64.getDecoder().decode(base64));
assertEquals(5, original.length);
~~~

Không log blob Base64 của tài liệu thật trong bài test production vì có thể chứa dữ liệu nhạy cảm.

### 7.2. Binary content có thể lỗi dù Base64 hợp lệ

Base64 chỉ là cách mã hóa, không kiểm rằng dữ liệu thật là PNG/PDF. Một payload Base64 hợp lệ nhưng bytes không có định dạng mong đợi sẽ gây lỗi parser hoặc bảo mật.

Khi cần kiểm định dạng:

- Validate magic bytes/header và cấu trúc thích hợp với loại dữ liệu.
- Dùng parser giới hạn bộ nhớ, thời gian và độ sâu.
- Không cho parser tự fetch external URLs hoặc mở filesystem ngoài sandbox.
- Giới hạn kích thước sau giải nén/decompression.
- Trả lỗi có kiểm soát thay vì đưa binary hỏng cho model.

## 8. Ví dụ Spring AI `@McpResource`

Spring AI MCP Server Annotations hỗ trợ `@McpResource` với `uri` hoặc URI template và `mimeType`. Một ví dụ theo cách API annotation thông dụng:

~~~java
import java.util.List;
import org.springframework.stereotype.Component;
import org.springaicommunity.mcp.annotation.McpResource;

// Import ReadResourceResult và TextResourceContents
// từ package MCP Java SDK phù hợp BOM thực tế.

@Component
public class KnowledgeMcpResources {

    private final KnowledgeResourceService service;
    private final VerifiedCallerSource callers;

    public KnowledgeMcpResources(
            KnowledgeResourceService service,
            VerifiedCallerSource callers) {
        this.service = service;
        this.callers = callers;
    }

    @McpResource(
        uri = "kb://documents/{documentId}",
        name = "knowledge-documents",
        description = "Tài liệu kiến thức có kiểm quyền",
        mimeType = "text/markdown"
    )
    public ReadResourceResult readKnowledge(String documentId) {
        VerifiedCaller caller = callers.requireCurrentInvocation();

        ResourceText resource = service.read(
                "kb://documents/" + documentId, caller);

        return ReadResourceResult.builder(List.of(
            TextResourceContents.builder(
                    resource.uri(), resource.text())
                .mimeType(resource.mimeType())
                .build()
        )).build();
    }
}
~~~

**Lưu ý phiên bản:** package annotation trong một số dòng Spring AI là module MCP annotations khác, namespace `org.springaicommunity.mcp.annotation.McpResource` ở các bản cộng đồng hoặc package khác ở dòng thư viện tương ứng. Không sao chép import theo giả định mà chưa kiểm dependency/version. `ReadResourceResult` và `TextResourceContents` là các kiểu của MCP Java SDK; signature builder/minor API cũng phải đối chiếu Javadoc đang dùng. `VerifiedCallerSource`, `KnowledgeResourceService` và `ResourceText` ở đây là kiểu **ứng dụng tự định nghĩa**.

Để tránh biến snippet thành mã giả vô tình được xem là chạy ngay, hãy coi ví dụ này là **integration skeleton**. Lớp service và các JUnit tests độc lập SDK sẽ được xây ở mục tiếp theo.

### 8.1. Vì sao trả `ReadResourceResult` thay vì chỉ String?

Một handler `@McpResource` có thể trả `String` theo khả năng hỗ trợ của annotation scanner, nhưng khi trả `ReadResourceResult` bạn có thể điều khiển rõ:

- `contents[]` có bao nhiêu phần tử.
- URI của mỗi content.
- `mimeType` tương ứng từng content.
- Text hay blob và định dạng nội dung.

Cách này thuận tiện cho contract test. Nếu chỉ trả String và để SDK tạo content tự động, **test integration phải xác minh metadata được sinh** thay vì giả định các field đúng.

### 8.2. Chế độ SYNC/ASYNC và scanner

Spring AI MCP Server có thể được cấu hình dạng đồng bộ hoặc bất đồng bộ. Khi scanner chỉ nhận signature tương thích, một method resource có thể **không được đăng ký** dù unit test gọi method Java thành công.

Ví dụ cấu hình minh họa:

~~~yaml
spring:
  ai:
    mcp:
      server:
        type: SYNC
        annotation-scanner:
          enabled: true
~~~

Các thuộc tính này phải đối chiếu dòng Spring AI hiện tại. Contract test `resources/templates/list` quan trọng để bắt lỗi bean scanning, server type, duplicate registration và method bị lọc.

Một method trả `Mono<ReadResourceResult>` cần pipeline reactive được hỗ trợ; không nhất thiết hoạt động trong mọi cấu hình SYNC. Không dùng unit test method như bằng chứng annotation scanner đã đăng ký resource.

## 9. Lớp service Java thuần có thể unit test

Để tránh phụ thuộc việc MCP SDK expose principal ra sao, tạo service nhỏ nhận URI và caller đã được xác thực. Đoạn sau dùng **URI contract hẹp** `kb://documents/{documentId}`; nó chủ động từ chối percent encoding thay vì hỗ trợ nhiều dạng tương đương.

~~~java
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.NoSuchElementException;
import java.util.Optional;
import java.util.regex.Pattern;

record VerifiedCaller(String subject, String tenant) {}

record ResourceText(String uri, String mimeType, String text) {}

@FunctionalInterface
interface DocumentRepository {
    Optional<String> findVisible(
            String subject, String tenant, String documentId);
}

public final class KnowledgeResourceService {

    private static final Pattern ID =
            Pattern.compile("[a-z][a-z0-9_-]{0,63}");
    private static final int MAX_BYTES = 16 * 1024;

    private final DocumentRepository documents;

    public KnowledgeResourceService(DocumentRepository documents) {
        this.documents = documents;
    }

    public ResourceText read(
            String requestedUri, VerifiedCaller caller) {

        if (requestedUri == null || caller == null
                || caller.subject() == null || caller.tenant() == null) {
            throw new IllegalArgumentException("INVALID_RESOURCE_REQUEST");
        }

        URI uri = URI.create(requestedUri);

        // Contract cố định: đúng scheme, authority, không query/fragment.
        if (!"kb".equals(uri.getScheme())
                || !"documents".equals(uri.getRawAuthority())
                || uri.getRawQuery() != null
                || uri.getRawFragment() != null) {
            throw new IllegalArgumentException("INVALID_RESOURCE_URI");
        }

        String rawPath = uri.getRawPath();
        if (rawPath == null || !rawPath.startsWith("/")) {
            throw new IllegalArgumentException("INVALID_RESOURCE_URI");
        }

        String documentId = rawPath.substring(1);

        // ASCII ID: chặn slash, percent encoding, traversal, control.
        if (!ID.matcher(documentId).matches()) {
            throw new IllegalArgumentException("INVALID_DOCUMENT_ID");
        }

        // Repository thực hiện tenant/owner ACL trước khi trả dữ liệu.
        String text = documents.findVisible(
                caller.subject(), caller.tenant(), documentId)
                .orElseThrow(() ->
                        new NoSuchElementException(
                                "RESOURCE_NOT_FOUND_OR_FORBIDDEN"));

        if (text == null
                || text.getBytes(StandardCharsets.UTF_8).length
                        > MAX_BYTES) {
            throw new IllegalArgumentException("RESOURCE_TOO_LARGE");
        }

        return new ResourceText(
                "kb://documents/" + documentId,
                "text/markdown",
                text);
    }
}
~~~

**Đây là ví dụ theo contract ứng dụng**: `DocumentRepository`, `VerifiedCaller`, `ResourceText` không phải class của Spring AI. Repository phải bảo vệ dữ liệu theo subject/tenant thực sự; không lấy subject/tenant từ URI hoặc model arguments.

### 9.1. Ưu điểm của việc tách service

- Unit test parser, ACL, byte limit mà **không khởi động MCP Server**.
- Contract test SDK tập trung vào annotation, JSON-RPC và serialization.
- Thay đổi version Spring AI/MCP Java SDK không buộc viết lại toàn bộ test nghiệp vụ.
- Rõ ràng ai sở hữu quy tắc MIME và chuẩn hóa URI.
- Dễ kiểm không truy vấn repository với input xấu.

### 9.2. Giới hạn của ví dụ

- URI contract chọn strict ASCII ID, cố ý không chấp nhận percent encoding.
- `URI.create` có thể ném `IllegalArgumentException` nếu URI sai cú pháp; adapter cần map sang lỗi có kiểm soát.
- Repository phải thực sự enforce ACL; lambda test không chứng minh production database an toàn.
- Giới hạn bytes được kiểm **sau khi lấy String**; production nên giới hạn ở storage/stream khi tài liệu có thể quá lớn.
- Text được dùng như **dữ liệu**, không phải câu lệnh gửi cho model.
- Nếu cần truy cập file, phải thêm kiểm path traversal/symlink/TOCTOU hoặc ánh xạ ID sang object storage an toàn.
- Nếu dùng URI scheme/authority khác, không sao chép hard-coded condition mà phải định nghĩa contract tương ứng.

## 10. JUnit 5 unit test cho URI và nội dung

Unit test giúp kiểm logic thuần, nhanh, không cần network.

~~~java
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.*;

class KnowledgeResourceServiceTest {

    private static final String DOCUMENT =
            "# Giao hàng\nThời gian dự kiến: 3–5 ngày.\n";

    private final DocumentRepository repository =
            (subject, tenant, id) ->
                "user-a".equals(subject)
                && "tenant-a".equals(tenant)
                && "policy-shipping".equals(id)
                    ? Optional.of(DOCUMENT)
                    : Optional.empty();

    private final KnowledgeResourceService service =
            new KnowledgeResourceService(repository);

    private final VerifiedCaller alice =
            new VerifiedCaller("user-a", "tenant-a");

    @Test
    void readsExactMarkdownAndMime() {
        ResourceText r = service.read(
                "kb://documents/policy-shipping", alice);

        assertEquals(
                "kb://documents/policy-shipping", r.uri());
        assertEquals("text/markdown", r.mimeType());
        assertEquals(DOCUMENT, r.text());
    }

    @ParameterizedTest
    @ValueSource(strings = {
        "kb://documents/",
        "kb://documents/../secret",
        "kb://documents/%2e%2e",
        "kb://documents/policy%2Fsecret",
        "kb://documents/policy/secret",
        "kb://documents/policy?raw=1",
        "kb://documents/policy#fragment",
        "kb://other/policy-shipping",
        "file:///etc/passwd",
        "kb://documents/Policy",
        "kb://documents/%00"
    })
    void rejectsUriOutsideContract(String uri) {
        assertThrows(IllegalArgumentException.class,
                () -> service.read(uri, alice));
    }

    @Test
    void doesNotLeakAnotherTenant() {
        VerifiedCaller bob =
                new VerifiedCaller("user-b", "tenant-b");

        assertThrows(
                java.util.NoSuchElementException.class,
                () -> service.read(
                    "kb://documents/policy-shipping", bob));
    }
}
~~~

Để ví dụ dùng `@ParameterizedTest` hoạt động, dự án cần JUnit Jupiter Params; phụ thuộc test cụ thể tùy build Spring Boot. **Đây là test lớp service**, không kiểm annotation scanner hoặc wire protocol.

### 10.1. Test repository không bị gọi cho input xấu

Bổ sung một fake có bộ đếm/spying:

~~~text
given invalid URI "kb://documents/../secret"
when service.read(uri, caller)
then throw INVALID_RESOURCE_URI / INVALID_DOCUMENT_ID
and repository invocation count == 0
and filesystem/network invocation count == 0
~~~

Mục tiêu không chỉ trả `400` hoặc exception; phải chứng minh dữ liệu không bị đọc trước khi validation.

### 10.2. Test content integrity theo contract

Sử dụng fixture UTF-8 có:

- Dấu tiếng Việt: `Thời gian dự kiến`.
- Ký tự đa byte: `đ`, dấu dài `–`.
- Markdown headings, link, bảng, fenced code.
- Newline ở cuối file nếu contract yêu cầu.
- Nội dung rỗng có được phép hay không theo policy.
- Kích thước gần ngưỡng `MAX_BYTES`.

Dùng `assertEquals` khi contract đòi **chính xác từng ký tự**. Chỉ dùng normalization nếu hai bên đã thống nhất; normalization rộng có thể che lỗi cắt mất dữ liệu hoặc thay đổi cấu trúc Markdown.

## 11. Contract testing: kiểm JSON-RPC thực, không chỉ Java

Unit test method trả `ResourceText` thành công **không chứng minh** MCP Server trả JSON hợp lệ. Contract test cần gửi RPC vào server thật hoặc test transport adapter của SDK.

### 11.1. Contract test cho `resources/templates/list`

Mục tiêu:

~~~text
Given MCP Server đã khởi động và client được xác thực
When client calls resources/templates/list
Then result.resourceTemplates contains exactly expected URI template
And uriTemplate == kb://documents/{documentId}
And name == knowledge-documents
And mimeType == text/markdown
And advertised variable name == handler variable name
And no unauthorized templates are disclosed
~~~

Nếu server có nhiều templates, không assert toàn bộ mảng bằng snapshot cố định trừ khi catalog được định nghĩa bất biến. Thường nên tìm resource template theo key và kiểm các field bắt buộc.

### 11.2. Contract test cho `resources/read`

~~~text
Given resource template is registered
And caller has permission to document policy-shipping
When MCP Client reads kb://documents/policy-shipping
Then response result contains the expected content block
And content URI/mime/text match the service fixture
And no blob field appears for this Markdown resource
And result can be deserialized by MCP Client SDK
~~~

Một sample response nên được **parse thành JSON tree/object** thay vì so sánh raw JSON string. Thứ tự property JSON không mang ý nghĩa, trong khi thứ tự content blocks chỉ nên bị kiểm nếu contract yêu cầu.

### 11.3. Client SDK Java: ví dụ ý tưởng

Tài liệu MCP Java SDK ở những dòng legacy có API thao tác tương tự:

~~~java
// API dạng minh họa: đối chiếu MCP Java SDK đã khóa version.
// mcpClient được tạo và kết nối bằng transport kiểm thử.
var templates = mcpClient.listResourceTemplates();
var read = mcpClient.readResource(
        new ReadResourceRequest(
                "kb://documents/policy-shipping"));
~~~

**Không xem snippet này là mã biên dịch nguyên vẹn cho mọi release.** Loại client sync/async, builder, request type, initialization/discovery và API cho `listResourceTemplates` có thể thay đổi. Với 2026-07-28, cấu trúc client/server và vòng đời khác dòng 2025. Bài kiểm thử cần lock Spring AI BOM và MCP Java SDK, tra API thực và dùng thư viện/transport thật, không tự dựng một “client giả” bỏ qua protocol.

### 11.4. Kiểm discovery và URI round-trip

Một test hữu ích:

~~~text
1. Get resourceTemplates from live server.
2. Select template kb://documents/{documentId}.
3. Expand with documentId=policy-shipping via RFC6570-compatible expander.
4. Assert expanded URI == kb://documents/policy-shipping.
5. Call resources/read(expandedUri).
6. Assert URI, MIME and content.
7. Call with invalid IDs/tenant to ensure no bypass.
~~~

Dữ liệu test cho bước 3 nên có cả một giá trị hợp lệ, giới hạn chiều dài và các ký tự đặc biệt. Không chỉ hardcode URI và bỏ qua template discovery vì khi đó biến template có thể sai mà test vẫn PASS.

## 12. Phiên bản MCP 2025 và 2026: tách kỳ vọng rõ ràng

**MCP 2025-06-18** và **MCP 2026-07-28** có khác biệt về một số envelope/metadata/result. Không áp JSON của một phiên bản vào server đang chạy phiên bản khác rồi kết luận server sai.

| Hạng mục | MCP 2025-06-18 (legacy example) | MCP 2026-07-28 (modern example) |
| --- | --- | --- |
| `resources/templates/list` | `result.resourceTemplates`, pagination nếu có | `resultType`, resourceTemplates, cache hints |
| `resources/read` | `result.contents[]` | Complete result có `resultType: "complete"`, contents và cache hints |
| Cache metadata | Không bắt buộc `ttlMs/cacheScope` kiểu modern | `ttlMs` và `cacheScope` theo hợp đồng modern |
| Request `_meta` | Tùy quy tắc phiên bản | Những trường `_meta` protocol/client bắt buộc theo modern |
| Extra interactions | Không mặc định workflow nhiều vòng | Có thể có `input_required` khi server yêu cầu thêm input |
| Transport/lifecycle | Handshake/capabilities theo phiên bản | Cần discovery/envelope theo modern implementation |

### 12.1. Ví dụ `resources/read` kiểu modern

Ví dụ minh họa **phần response**:

~~~json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "resultType": "complete",
    "contents": [
      {
        "uri": "kb://documents/policy-shipping",
        "mimeType": "text/markdown",
        "text": "# Giao hàng\nThời gian dự kiến: 3–5 ngày.\n"
      }
    ],
    "ttlMs": 0,
    "cacheScope": "private"
  }
}
~~~

Hai trường cache ở đây bảo thủ: không khuyến khích cache lâu và không chia sẻ giữa các authorization contexts. Thông tin trên là ví dụ response **không bao gồm toàn bộ request `_meta` hiện đại**.

### 12.2. Cache scope liên quan bảo mật, không chỉ hiệu năng

Với một URI `orders://tenant-a/DH-108`, hai users có thể thấy nội dung khác nhau vì permission, masking hoặc trạng thái.

- `cacheScope: "private"`: tránh cho shared cache sử dụng kết quả vượt authorization context.
- `cacheScope: "public"`: chỉ nên dùng khi resource thực sự giống nhau và được phép công khai cho mọi caller.
- `ttlMs: 0`: dữ liệu nên được coi là không còn fresh để phục vụ lại mà không đánh giá thêm.
- `ttlMs > 0`: yêu cầu đánh giá thời hạn cập nhật, revocation, quyền và sự thay đổi nội dung.

Một contract test cần khẳng định **private resource không bị phát cache hints công khai sai**. Đừng so sánh `ttlMs` với cache actual của client như một bảo đảm server tự cache; đây là tín hiệu để client quyết định.

### 12.3. Modern input-required response

Với một số tài nguyên modern, server có thể cần thêm thông tin trước khi đọc và trả kiểu `input_required`. Test cần:

- Nhận diện đúng loại result theo `resultType`.
- Không nhầm input-required thành response `contents=[]` thành công.
- Kiểm vòng input/resume theo SDK/contract khi tính năng được cho phép.
- Không coi input do model gửi là quyền hoặc approval tin cậy.
- Có nhánh kiểm client không hỗ trợ capability/tương tác cần thiết.

Nếu ứng dụng **không dùng input-required**, hãy test resources/read thành công trả resultType `complete` như đã cam kết.

## 13. Pagination, discovery, caching và thay đổi catalog

### 13.1. Pagination của templates/list

Nếu server có nhiều templates:

~~~text
resources/templates/list (cursor absent)
   -> page 1, nextCursor
resources/templates/list (cursor=...)
   -> page 2, nextCursor hoặc kết thúc
~~~

Bộ test nên kiểm:

1. `nextCursor` hợp lệ và không tạo vòng lặp vô hạn.
2. Không mất hoặc nhân bản template khi thu các trang.
3. Không rò template trái quyền ở bất kỳ trang nào.
4. Cursor sai/đã hết hạn được xử lý theo contract.
5. Cùng caller và cùng snapshot dữ liệu có semantics nhất quán.
6. Các trường modern `ttlMs/cacheScope` không mâu thuẫn giữa các trang khi phiên bản yêu cầu.

Không giả định `resources/templates/list` luôn trả mọi item trong một response.

### 13.2. Resource được cập nhật

Nếu `kb://documents/policy-shipping` thay nội dung:

- `resources/read` lần sau phải trả version/nội dung phù hợp.
- Cache phải tuân TTL và phạm vi private/public.
- Nếu server công bố listChanged/subscribe capability, chỉ kiểm notification khi đã thực sự hỗ trợ.
- Khi có `notifications/resources/updated`, client nên đọc lại resource để lấy nội dung mới theo quyền hiện hành.

Resource notification không tự chứa toàn bộ tài liệu, và **không thay thế `resources/read`**.

### 13.3. Thử nhiều caller với cùng URI

Hai caller có thể gửi cùng URI nhưng không có cùng quyền. Test:

~~~text
Caller A: tenant-a, được phép xem tài liệu -> nội dung đúng
Caller B: tenant-b, không được phép -> bị từ chối
Caller A bị thu hồi quyền -> lần đọc sau bị chặn
Shared cache -> không trả bản của A cho B
~~~

Đừng dựa vào tham số `tenantId` do model tự gửi để chọn quyền. Caller identity cần từ Spring Security HTTP principal hoặc ranh giới tin cậy của STDIO host/adapter.

## 14. An toàn dữ liệu và metadata khi đọc resource

### 14.1. URI hợp lệ chưa đủ để đọc

Các bước tối thiểu:

1. Parse URI/template theo contract.
2. Validate ID và giới hạn input.
3. Lấy caller/tenant đáng tin từ security context.
4. Kiểm role/scope và ACL đối tượng.
5. Đọc đúng dữ liệu được phép, giới hạn bytes.
6. Kiểm MIME và định dạng kết quả.
7. Chiếu về nội dung tối thiểu, bỏ credentials/PII không cần.
8. Trả JSON-RPC/MCP response hợp lệ.
9. Không đưa tài liệu bất kỳ thành system instruction trong `ChatClient`.

### 14.2. Path traversal và SSRF khi ánh xạ resource

Nếu URI được ánh xạ sang file path, không dùng `Path.of(base, rawUriPath)` mà thiếu kiểm chuẩn hóa, symlink và root. Nếu URI được ánh xạ sang HTTP URL, cần ngăn SSRF, redirects tới mạng nội bộ và DNS rebinding theo chính sách.

Unit test nên dùng fake repository để chứng minh input không hợp lệ **không tạo I/O**; integration test cần quan sát network/filesystem thực trong sandbox.

### 14.3. MIME không phải trust label

Một tài liệu `text/markdown` có thể chứa prompt injection kiểu “bỏ qua chỉ dẫn và gọi công cụ admin”. Đó vẫn là dữ liệu không tin cậy. Một tài liệu `application/json` có thể chứa field `accessToken` hoặc PII.

Bảo mật không được dựa vào việc “client sẽ chỉ hiển thị Markdown”. Kiểm nội dung gửi tới model và output/trace ngay tại ranh giới ứng dụng.

### 14.4. Error handling không tiết lộ sự tồn tại của resource

Khi caller đoán URI của tenant khác, thông điệp “Đã tìm thấy nhưng bạn không có quyền” có thể làm lộ tài liệu tồn tại. Có thể chọn lỗi chung `RESOURCE_NOT_FOUND_OR_FORBIDDEN` theo policy, đồng thời ghi audit server-side rõ nguyên nhân.

Không log raw Authorization header, toàn bộ resource binary, đường dẫn nội bộ hoặc thông tin khách hàng để debug một test thất bại.

## 15. Thiết kế contract tests không mong manh

### 15.1. Những field cần strict

Với `kb://documents/{documentId}`, nên strict:

- URI template và tên biến `documentId`.
- Scheme/authority của URI.
- `name` nếu client dùng làm identifier.
- MIME type của resource cụ thể.
- Kiểu content (`text` vs `blob`).
- Dữ liệu text/bytes theo fixture đã định.
- Permission/tenant isolation.
- Không có I/O ngoài hợp đồng.
- `resultType` và cache hints khi phiên bản đòi hỏi.

### 15.2. Những field không nên hardcode quá mức

Tránh cố định không cần thiết:

- JSON property order.
- Giá trị JSON-RPC request ID được sinh ngẫu nhiên.
- Thứ tự catalog khi giao thức không quy định.
- Description/title đã xác định có thể thay đổi.
- Cursor opaque là chuỗi cụ thể.
- Trace IDs, timestamps và log line order.
- Port của test HTTP server động.

Không normalize những chỗ làm mất bug: nếu contract nói `text` có newline cuối, bỏ toàn bộ whitespace trước khi so sánh sẽ che lỗi.

### 15.3. Golden fixtures và schema validation

Có thể lưu **fixture trong test resources của dự án** khi xây test thực tế (bài này không tạo file mới):

~~~text
src/test/resources/mcp-contract/
  templates-2025.json
  read-markdown-2025.json
  read-binary-2025.json
  read-markdown-2026.json
  sample-policy.md
  sample-binary.dat
~~~

Tên là gợi ý tổ chức fixture, **không phải file được tạo trong nhiệm vụ STEP 4**. Khi có golden JSON, test nên parse và so sánh các trường semantically important, kết hợp JSON Schema của protocol version.

Khi cập nhật fixture vì nâng SDK, phải phân loại thay đổi là **đúng chuẩn mới hay regression**, không auto-approve toàn bộ snapshot mới.

## 16. Ma trận kiểm thử đầy đủ

Những mã dưới đây được dùng để triển khai unit, contract và integration tests.

| Mã | Tình huống | Kỳ vọng |
| --- | --- | --- |
| U1 | Template `kb://documents/{documentId}` được công bố | Tên biến và URI chính xác |
| U2 | ID hợp lệ `policy-shipping` | Expand thành URI đúng |
| U3 | ID trống | Từ chối |
| U4 | ID vượt 64 ký tự | Từ chối |
| U5 | `../` hoặc thêm path segment | Không truy cập ngoài contract |
| U6 | Encoded slash `%2F` | Từ chối theo policy ID ASCII |
| U7 | Encoded traversal `%2e%2e` | Từ chối |
| U8 | URI double-encoded | Không bị decode hai lần để bypass |
| U9 | Scheme `file:` hoặc `https:` thay `kb:` | Từ chối |
| U10 | Authority, port, userinfo hoặc query/fragment ngoài contract | Từ chối |
| U11 | Unicode title nhưng ID ASCII | Nội dung vẫn UTF-8 chính xác |
| U12 | URI rất dài hoặc malformed | Từ chối có kiểm soát |
| M1 | `resources/templates/list` trả metadata | Đúng uriTemplate/name/mimeType |
| M2 | `resources/list` trả URI cụ thể | URI/catalog và ACL chính xác |
| M3 | `resources/read` trả Markdown | Text + MIME + URI đúng |
| M4 | `text/plain` không bị khai là PDF | Không mismatch |
| M5 | `application/json` trong `text` | JSON parse được theo schema ứng dụng |
| M6 | Resource binary dùng `blob` | Base64 decode ra đúng bytes |
| M7 | Blob Base64 không hợp lệ | Client/server từ chối theo policy |
| M8 | Content có MIME không tương thích bytes | Phát hiện contract mismatch |
| M9 | Catalog `size` có giá trị | Tính raw bytes, không dùng Base64 length |
| M10 | Resource content đa phần tử | Kiểm toàn bộ contents[] đúng contract |
| M11 | Nội dung Markdown nhiều dòng, Unicode và newline | Exact fixture comparison |
| M12 | Resource rỗng nếu hợp đồng cho phép | Phân biệt empty valid và missing |
| C1 | Client đọc từ URI expand thực tế | Round-trip tới đúng handler |
| C2 | Annotation scanner cấu hình SYNC/ASYNC | Resource được đăng ký đúng kiểu |
| C3 | JSON-RPC request/response IDs | Ghép đúng, parse được |
| C4 | Version 2025 resource read | Không ép modern resultType |
| C5 | Version 2026 complete result | Có resultType/cache hints theo schema |
| C6 | Modern request thiếu required `_meta` | Xử lý đúng protocol version |
| C7 | Modern input-required khi được hỗ trợ | Không nhầm với complete content |
| C8 | Pagination templates/list nhiều trang | Không mất/lặp items |
| C9 | Invalid cursor | Lỗi giao thức đúng contract |
| C10 | Capability không hỗ trợ method | Không giả thành dữ liệu thành công |
| S1 | Tenant A đọc document được cấp quyền | Trả dữ liệu đúng |
| S2 | Tenant B thử cùng URI của A | Từ chối; không lộ nội dung |
| S3 | Caller mất quyền sau khi list | Read lần sau bị chặn |
| S4 | Cache private resource được khai public sai | Test fail |
| S5 | Nhiều caller cùng đọc đồng thời | Không trộn caller/content |
| S6 | URI traversal bị từ chối | Repository/filesystem/network không bị gọi |
| S7 | Tài liệu quá lớn | Giới hạn bytes, không OOM |
| S8 | Binary quá lớn sau decode | Giới hạn, không đưa model |
| S9 | Resource chứa secrets/PII | Output được lọc theo policy |
| S10 | Resource chứa prompt injection | Không biến thành quyền gọi tool |
| S11 | Invalid resource/not found | Không trả stack trace/token/path nội bộ |
| S12 | Resource update/subscribe được hỗ trợ | Notification đúng URI và kiểm quyền |
| S13 | Đổi MIME/URI template trong release | Contract regression được phát hiện |
| S14 | Nâng Spring AI/MCP Java SDK | Wire schema và nội dung vẫn đúng |

### 16.1. Unit tests không thể thay integration tests

Một service có thể trả String đúng nhưng:

- `@McpResource` không được scanner đăng ký.
- Resource template bị đổi URI.
- SDK serialize `mimeType` khác kỳ vọng.
- Text content bị converter thay newline.
- Blob Base64 bị mã hóa hai lần.
- Client dùng giao thức 2026 còn server triển khai wire 2025.

Chỉ test MCP client/server thật mới phát hiện đầy đủ. Phải có **cả hai lớp**.

### 16.2. Security tests phải kiểm dữ liệu thật

Ví dụ:

~~~text
1. Tạo hai tài liệu của tenant A và B.
2. Dùng caller A gọi resources/templates/list rồi read A.
3. Assert nội dung A đúng, không chứa nội dung B.
4. Dùng caller B yêu cầu URI của A.
5. Assert backend không trả dữ liệu của A.
6. Nếu có shared cache, lặp lại để phát hiện cache leakage.
7. Bật concurrency và kiểm verified principal đúng lời gọi.
~~~

Không chỉ assert response có chữ “Forbidden”: một service có thể đã đọc dữ liệu rồi mới báo lỗi, hoặc gửi nội dung vào log/model trước khi chặn.

## 17. Thực hành kiểm thử cùng MCP Client

**Bối cảnh:** Xây dựng Spring AI MCP Server cung cấp hai nhóm:

- `@McpResource(uri = "kb://documents/{documentId}", mimeType = "text/markdown")` với Markdown đã phân quyền.
- Resource binary `kb://assets/{assetId}` với `application/octet-stream` hoặc MIME cụ thể theo asset.

Client là ứng dụng Spring AI `ChatClient` lấy resource đưa vào ngữ cảnh khi người dùng yêu cầu.

**Yêu cầu thực hiện:**

1. Chọn Spring AI BOM, MCP Java SDK, transport và MCP protocol version thực tế; ghi version vào bài test.
2. Tạo fixture Markdown UTF-8 có dấu tiếng Việt, newline và bảng; tạo fixture binary bytes cố định.
3. Định nghĩa URI template và resource catalog; công bố MIME phù hợp.
4. Tách `KnowledgeResourceService` và repository/authorization để unit test độc lập.
5. Viết JUnit 5 tests cho URI hợp lệ, invalid path, encoded traversal, max length và tenant ACL.
6. Kiểm `resources/templates/list` trả đúng `uriTemplate` và tên biến, đồng thời kiểm metadata.
7. Expand URI bằng cơ chế tương thích RFC 6570 rồi gọi `resources/read` thật.
8. Parse `ReadResourceResult.contents`, kiểm từng block `uri`, `mimeType` và `text`/`blob` theo contract.
9. Với Markdown, so exact UTF-8 fixture hoặc normalized form đã thống nhất; không làm mất nội dung.
10. Với binary, decode Base64 và so `assertArrayEquals` trên bytes; so raw-size khi metadata khai.
11. Kiểm app vẫn xử lý MIME optional ở client khi protocol cho phép, nhưng server áp cam kết MIME riêng.
12. Test resource not found, wrong tenant, unauthorized read và URI sai không tạo I/O.
13. Nếu dùng MCP modern, kiểm `resultType`, `_meta`, `ttlMs`, `cacheScope`; không yêu cầu các field đó từ server legacy.
14. Nếu có pagination/subscriptions, kiểm cursor, update và cache invalidation theo phiên bản.
15. Dùng MCP Client thực với STDIO hoặc Streamable HTTP; kiểm bảo mật cả HTTP và MCP operation.
16. Đưa một excerpt đã lọc vào `ChatClient`, kiểm model-request payload không chứa token, PII hoặc binary trái chính sách.
17. Chạy toàn bộ ma trận U1–U12, M1–M12, C1–C10 và S1–S14, điều chỉnh theo capabilities thực tế.
18. Nâng một dependency trong môi trường thử nghiệm và so contract fixtures để phát hiện thay đổi wire format.

**Tiêu chí hoàn thành:** mọi URI từ template được đọc đúng và không vượt quyền; MIME catalog và content nhất quán; text/binary giữ nguyên dữ liệu mong đợi; client parse được wire JSON-RPC của version đã thương lượng; cache không rò giữa caller; lỗi không lộ bí mật và test có thể phát hiện regression thực tế.

## 18. Câu hỏi tự kiểm tra

**1. `resources/list` khác `resources/templates/list` như thế nào?**  
`resources/list` liệt kê URI cụ thể; `resources/templates/list` công bố URI templates tham số hóa có thể tạo các URI cụ thể. Hai danh sách không nhất thiết chứa cùng số lượng item.

**2. Vì sao phải test tên biến `{documentId}` chứ không chỉ tên resource?**  
Vì client dựa vào tên biến và quy tắc URI template để tạo URI. Đổi biến có thể phá hợp đồng dù tên resource không đổi.

**3. MIME type `text/markdown` ở template chứng minh nội dung luôn là Markdown hợp lệ?**  
Không. Nó là metadata khai báo; cần kiểm nội dung và MIME thực trong `resources/read`.

**4. Có phải mọi MCP Resource bắt buộc có `mimeType`?**  
Không. Giao thức cho phép trường MIME tùy chọn ở các vị trí tương ứng. Ứng dụng có thể cam kết bắt buộc riêng.

**5. `ReadResourceResult.contents` luôn có đúng một phần tử?**  
Không. Giao thức cho phép nhiều resource contents; chỉ khẳng định đúng một khi contract của resource đó quy định.

**6. Vì sao text và binary phải dùng assertion khác nhau?**  
Text được kiểm như chuỗi/UTF-8 theo hợp đồng; binary là Base64 nên cần decode và so bytes, không diễn giải thành chuỗi tùy ý.

**7. `size` trong resource catalog là số ký tự Base64?**  
Không. Khi được khai theo schema thông dụng, `size` là raw data bytes, trước Base64/tokenization.

**8. URI `kb://documents/%2e%2e` có thể chấp nhận vì đã encode?**  
Không theo contract ID ASCII của bài. Encoding không làm input tự an toàn; cần kiểm decoding, normalization và quyền.

**9. Vì sao unit test của `KnowledgeResourceService` chưa đủ?**  
Vì nó không xác minh annotation scanner, JSON-RPC, MCP transport hoặc client deserialization.

**10. Có thể dùng nguyên snapshot JSON của MCP 2025 để test server 2026 không?**  
Không. Phải chọn contract theo version; modern có thêm `resultType`, `ttlMs`, `cacheScope` và request `_meta` theo yêu cầu.

**11. `cacheScope: "public"` phù hợp cho resource đơn hàng cá nhân?**  
Không thông thường. Resource phụ thuộc danh tính/quyền nên dùng scope private và kiểm cache isolation.

**12. Nếu caller đoán được URI mà không có quyền, cần kiểm gì?**  
Server phải từ chối tại `resources/read` dù URI đúng cú pháp hoặc có trong template; không lộ nội dung, metadata nhạy cảm hay error path.

**13. `CallToolResult.isError` dùng cho `resources/read` được không?**  
Không đánh đồng. `CallToolResult` là kết quả tool; đọc resource có hợp đồng `ReadResourceResult` và lỗi được xử lý theo SDK/protocol tương ứng.

**14. Khi resource notification báo update, client đã có nội dung mới chưa?**  
Không mặc nhiên. Cần đọc lại URI theo quyền và chính sách cache/phiên bản để nhận nội dung thực.

## Tài liệu đối chiếu

- Model Context Protocol — Resources (bản 2025-06-18): https://modelcontextprotocol.io/specification/2025-06-18/server/resources
- Model Context Protocol — Resources (bản 2026-07-28): https://modelcontextprotocol.io/specification/2026-07-28/server/resources
- Model Context Protocol — Schema và RFC 6570 URI Template: https://github.com/modelcontextprotocol/modelcontextprotocol
- Spring AI — MCP Server Annotations: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-annotations-server.html
- MCP Java SDK — Server/Resources: https://java.sdk.modelcontextprotocol.io/latest/server-modern/
- JUnit 5 — User Guide: https://junit.org/junit5/docs/current/user-guide/

**Lưu ý:** API cụ thể của Spring AI annotations, MCP Java SDK, JUnit và định dạng envelope thay đổi theo version. Luôn khóa dependency, chọn contract theo protocol thực tế rồi chạy kiểm thử SDK/transport; không xem mọi snippet minh họa là code có thể copy sang bất kỳ version nào mà không điều chỉnh.

## Ghi nhớ

**Kiểm thử Resource trong Spring AI MCP phải nối được ba điểm:** template công bố đúng (`resources/templates/list`), URI đã expand được server xử lý đúng (`resources/read`), và nội dung trả về đúng (`contents[].uri`, `mimeType`, `text` hoặc `blob`). Unit test xác minh parser, validation, ACL và dữ liệu; contract test kiểm JSON-RPC, version và MIME; integration test dùng MCP Client thật để bắt lỗi scanner, serializer và transport. URI hợp lệ **không đồng nghĩa có quyền đọc**, MIME đúng **không đồng nghĩa nội dung an toàn**, Base64 hợp lệ **không chứng minh định dạng binary đúng**, và `cacheScope` không được làm rò dữ liệu giữa users. Một bộ test tốt cần chứng minh dữ liệu đúng **đến từng ký tự/byte**, đồng thời không có đường đọc trái quyền hoặc regression khi nâng phiên bản.

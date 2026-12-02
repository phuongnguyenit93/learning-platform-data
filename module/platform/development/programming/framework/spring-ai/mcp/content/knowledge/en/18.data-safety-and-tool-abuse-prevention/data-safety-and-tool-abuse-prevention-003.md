# Kiểm soát tham số nguy hiểm, path traversal và SSRF

> **Chương:** An toàn dữ liệu và phòng chống lạm dụng công cụ  
> **Module:** SPRING_AI_MCP  
> **Bối cảnh:** Spring AI tích hợp Model Context Protocol (MCP) để ứng dụng AI truy cập tools, resources và prompts theo một hợp đồng thống nhất. Khi mô hình hoặc MCP Client cung cấp đường dẫn tệp, URI, URL, lệnh, bộ lọc hoặc định danh nghiệp vụ, MCP Server không được xem những giá trị đó là đáng tin cậy. Bài này đi sâu vào **kiểm soát tham số nguy hiểm**, phòng **path traversal** và **Server-Side Request Forgery (SSRF)**, đồng thời giới hạn quyền thực thi để tránh biến MCP Server thành công cụ đọc tệp hoặc truy cập mạng ngoài ý muốn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao `tools/call.arguments`, URI resource, prompt arguments và dữ liệu truy xuất từ nguồn bên ngoài đều có thể bị điều khiển.
2. Nhận diện các **sinks nguy hiểm**: đọc/ghi tệp, gọi HTTP, chạy tiến trình, truy vấn database, giải nén, tải tài liệu và gửi dữ liệu ra ngoài.
3. Thiết kế tool schema với **tham số nghiệp vụ hẹp**, enum/allowlist, giới hạn độ dài, kích thước và kiểm tra ngữ nghĩa ở service.
4. Phòng path traversal bằng ánh xạ **document ID → đường dẫn do server sở hữu**, chuẩn hóa, kiểm thư mục gốc, symlink và những vấn đề TOCTOU.
5. Phòng SSRF bằng URL đích cố định hoặc allowlist nghiêm ngặt, kiểm scheme/host/IP/DNS/redirect và hạn chế egress ở mạng.
6. Tách authentication/authorization khỏi validation; chống rò dữ liệu giữa tenant và không cho arguments của model quyết định quyền.
7. Kiểm soát đầu ra tool, lỗi, logs và dữ liệu tải về để giảm lộ bí mật, prompt injection và lạm dụng chuỗi công cụ.
8. Kiểm thử bảo mật từ lời gọi MCP trực tiếp đến `ChatClient`, bao gồm mã hóa URI, symlink, redirect, DNS rebinding, nhiều tenant và các tình huống lỗi.

## 1. Tool calling làm tăng bề mặt tấn công như thế nào?

Giả sử một ứng dụng dùng `ChatClient` gọi MCP Server hỗ trợ tìm tài liệu và tra đơn hàng. Server công bố các tool:

~~~text
read_document(path)
fetch_url(url)
run_report(command)
get_order_status(orderId)
~~~

Ba tool đầu nhận trực tiếp **đường dẫn**, **URL** hoặc **lệnh**. Nếu server truyền các giá trị đó vào file API, HTTP client hay shell mà không kiểm soát, caller có thể làm server sử dụng quyền hệ điều hành hoặc quyền mạng của chính nó để thực hiện thao tác ngoài mục đích.

Điều đáng chú ý là caller có thể là:

- Một MCP Client gửi request JSON-RPC trực tiếp, hoàn toàn không đi qua model.
- Một mô hình đề xuất arguments sai hoặc bị tác động bởi nội dung không đáng tin cậy.
- Một prompt/resource từ bên thứ ba có chứa chỉ thị nhằm đánh lừa model gọi tool.
- Một người dùng hợp lệ nhưng chỉ được truy cập dữ liệu của mình.
- Một tích hợp khác biết trước tên tool/URI dù nó không xuất hiện trong `tools/list`.

~~~mermaid
flowchart LR
    U["Người dùng / tài liệu bên ngoài"] --> M["ChatClient + model"]
    M --> A["MCP tools/call arguments"]
    C["MCP Client trực tiếp"] --> A
    A --> V["Validation + authorization"]
    V --> T{"Tool sink"}
    T --> F["File system"]
    T --> H["HTTP / mạng nội bộ"]
    T --> P["Process / command"]
    T --> D["Database / backend"]
    F --> R["Tool result"]
    H --> R
    P --> R
    D --> R
    R --> O["Sanitize trước model"]
~~~

**Mô hình không phải ranh giới bảo mật.** Mọi kiểm soát phải được thực thi trong MCP Server hoặc service thực hiện công việc, bất kể request đến từ đâu.

### 1.1. Ba nhóm lỗi trọng tâm

| Nhóm lỗi | Nguyên nhân thường gặp | Hậu quả |
| --- | --- | --- |
| Tham số nguy hiểm | Nhận `path`, `url`, `command` hoặc `sql` tùy ý, thiếu validation | Thực thi vượt mục đích nghiệp vụ |
| **Path traversal** | Ghép input chưa kiểm soát vào đường dẫn trên server | Đọc/ghi tệp ngoài thư mục được phép |
| **SSRF** | Server fetch URL/host do caller kiểm soát | Truy cập dịch vụ nội bộ, metadata, loopback, mạng quản trị |
| Rò dữ liệu từ tool result | Trả nguyên file/HTTP response về client/model | Tiết lộ PII, secrets và dữ liệu nội bộ |
| Prompt injection gián tiếp | Tin chỉ dẫn nằm trong resource/web result | Model đề xuất gọi tool trái mục đích; backend phải chặn |

Không phải mọi path hay URL đều độc hại. Vấn đề là **caller có thể chọn đích ngoài những gì ứng dụng muốn cho phép** hay không.

## 2. Ranh giới tin cậy của MCP

Một lời gọi MCP dạng JSON-RPC:

~~~json
{
  "jsonrpc": "2.0",
  "id": 14,
  "method": "tools/call",
  "params": {
    "name": "read_document",
    "arguments": {
      "path": "../private/secret.txt"
    }
  }
}
~~~

`params.arguments.path` là dữ liệu do client cung cấp. Nó không trở nên an toàn vì:

- MCP Server đã công bố tool bằng `@Tool` hoặc `@McpTool`.
- InputSchema nói tham số có kiểu `string`.
- Model “chắc không cố ý” đọc tệp nhạy cảm.
- HTTP request có JWT hợp lệ.
- Công cụ đang chạy trên `localhost` hoặc STDIO.
- Tool không xuất hiện trong danh sách cung cấp cho model.

Cả JSON-RPC `id` lẫn MCP `_meta` đều không phải bằng chứng phân quyền. Tài khoản đăng nhập và tenant phải đến từ **ngữ cảnh đã xác thực**, không phải arguments do model tự tạo.

### 2.1. Validation và authorization là hai quyết định khác nhau

~~~text
Validation:
  documentId đúng format?
  URL/path/scheme/port nằm trong hợp đồng?
  độ dài và kích thước hợp lệ?

Authorization:
  caller có quyền đọc documentId không?
  caller thuộc tenant của tài liệu không?
  hành động/đích mạng có được policy cho phép không?
~~~

Một document ID có format hợp lệ vẫn có thể chỉ tới tài liệu mà caller không được xem. Ngược lại, caller có quyền đọc tài liệu không có nghĩa được yêu cầu server mở bất kỳ tệp hệ thống nào.

### 2.2. Bảng xác định độ tin cậy

| Nguồn | Có thể dùng cho việc gì? | Không được dùng làm gì? |
| --- | --- | --- |
| `tools/call.arguments` | Chọn ID, từ khóa, giá trị nghiệp vụ đã validate | Xác minh role, token, tenant hoặc host được phép |
| `resources/read.params.uri` | Chọn URI resource đã đăng ký | Truy cập tùy ý file/URL ngoài catalog |
| `prompts/get.arguments` | Điền biến prompt đã công bố | Tăng quyền hoặc thay system policy |
| HTTP headers từ client | Truyền token theo cơ chế xác thực, trace | Tin `X-Role`/`X-Tenant` tự khai là quyền |
| Verified principal | Căn cứ phân quyền sau authentication | Bỏ kiểm object-level ACL |
| Resource/web/tool output | Dữ liệu tham khảo | Lệnh hệ thống hoặc chỉ dẫn cấp quyền mới |
| MCP capability | Xác định chức năng giao thức | Tự động cấp quyền gọi mọi tool |

## 3. Kiểm soát tham số nguy hiểm: bắt đầu từ thiết kế API

**Biện pháp mạnh nhất thường là không nhận tham số nguy hiểm.** Hãy thay những interface quá tổng quát bằng thao tác nghiệp vụ hẹp.

| Tool dễ bị lạm dụng | Thiết kế hẹp hơn | Lợi ích |
| --- | --- | --- |
| `read_file(path)` | `read_knowledge_document(documentId)` | Server quyết định đường dẫn thực |
| `fetch_url(url)` | `get_policy(policyId)` | Host, scheme và path base cố định |
| `run_shell(command)` | `generate_report(reportType, period)` | Không có quyền chọn lệnh shell |
| `execute_sql(query)` | `get_order_status(orderId)` | Câu truy vấn và tenant filter do server kiểm soát |
| `upload_to(destinationUrl)` | `submit_to_approved_archive(archiveId)` | Đích nằm trong allowlist |
| `delete_path(path)` | `remove_draft(draftId)` | Chỉ xóa loại đối tượng được cho phép |

Một công cụ có công năng rộng có thể cần thiết trong môi trường phát triển được sandbox, nhưng không nên mặc định mở cho ứng dụng hỗ trợ khách hàng hoặc MCP Server công khai.

### 3.1. JSON Schema giúp chặn input, nhưng chưa đủ

Ví dụ schema cho `read_knowledge_document`:

~~~json
{
  "name": "read_knowledge_document",
  "description": "Đọc tài liệu kiến thức mà người gọi được phép truy cập.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "documentId": {
        "type": "string",
        "pattern": "^[a-z0-9_-]{1,64}$",
        "maxLength": 64
      }
    },
    "required": ["documentId"],
    "additionalProperties": false
  }
}
~~~

Schema không cho caller gửi đường dẫn tùy ý; nó giới hạn ID trong tập ký tự hẹp. Nhưng:

- Tên ID đúng format không bảo đảm tài liệu tồn tại.
- Không bảo đảm caller được phép đọc ID đó.
- Không bảo đảm đường dẫn được ánh xạ an toàn phía server.
- Không bảo đảm mọi phiên bản MCP SDK đều tự chặn toàn bộ ràng buộc inputSchema theo cùng cách.

**Phải kiểm lại trong service hoặc validation layer tin cậy**, kể cả khi client tự validate trước.

### 3.2. Các quy tắc validation theo ngữ cảnh

| Trường | Kiểm tra khuyến nghị | Lưu ý |
| --- | --- | --- |
| `documentId` | Regex/allowlist ID, độ dài, tenant/ACL | Không nhận `../` hoặc đường dẫn OS |
| `reportType` | Enum được đăng ký | Không dùng làm class/command name tùy ý |
| `dateRange` | Format, thứ tự, độ rộng tối đa | Ngăn truy vấn/sweep quá lớn |
| `maxResults` | Số nguyên với min/max | Ngăn tải hàng triệu bản ghi |
| `searchQuery` | Kích thước, ký tự, filter policy | Không ghép trực tiếp thành SQL/shell |
| `fileName` | Dùng ID nội bộ hoặc filename được quy định | Extension không đủ bảo đảm an toàn |
| `destination` | ID của đích đã được server cấu hình | Không để chọn host tùy ý |
| `callbackUrl` | Thường không nhận; nếu cần thì kiểm SSRF nhiều lớp | Có thể bị redirect/DNS rebinding |
| `tenantId` | Lấy tenant đã được caller ủy quyền | Không tin giá trị từ model |

Validation nên gồm **cú pháp, ngữ nghĩa, phân quyền và resource budget**. Đừng đánh đồng “chuỗi đã qua regex” với “hành động an toàn”.

### 3.3. Không tự xây lệnh từ chuỗi input

Tránh thiết kế:

~~~text
command = "sh -c 'cat " + userPath + "'"
execute(command)
~~~

Cách ghép lệnh dễ tạo command injection khi input chứa ký tự đặc biệt. Nếu buộc phải chạy chương trình ngoài, dùng executable cố định, danh sách arguments tách biệt, allowlist lựa chọn, sandbox với quyền hạn tối thiểu, giới hạn CPU/memory/time và không truyền lệnh shell tùy ý.

Tương tự, truy vấn database nên dùng parameter binding và API query có kiểm soát; một tool `execute_sql(query)` rộng thường không phù hợp với model có quyền truy cập dữ liệu thật.

## 4. Path traversal hoạt động như thế nào?

Path traversal xảy ra khi input ảnh hưởng đến đường dẫn mà server mở hoặc ghi, khiến thao tác đi **ra ngoài thư mục được phép**.

Ví dụ server dự định chỉ đọc:

~~~text
/srv/mcp/documents/
  policy-shipping.md
  faq-returns.md
~~~

Nhưng triển khai:

~~~java
Path file = Path.of("/srv/mcp/documents", userPath);
return Files.readString(file);
~~~

Nếu `userPath` là `../config/private.txt`, đường dẫn thực có thể trỏ tới `/srv/mcp/config/private.txt`. Việc cấm ký tự đơn lẻ không xử lý hết mọi biến thể.

### 4.1. Những biến thể cần xem xét

- Đoạn thư mục mẹ `..`, đường dẫn tuyệt đối và path separator.
- Dấu phân tách khác nhau giữa Windows và Linux (`/` và `\`).
- Windows drive letters, UNC paths, các dạng path bất thường.
- URL encoding hoặc double encoding ở tầng HTTP/URI: decoding xảy ra ở đâu và bao nhiêu lần?
- Chuẩn hóa Unicode/case theo filesystem cụ thể.
- Symlink trong thư mục được phép trỏ ra ngoài.
- Đường dẫn thay đổi giữa lúc kiểm và lúc mở tệp (**TOCTOU**).
- Một file được thay bằng symlink giữa hai bước.
- Đường dẫn archive khi giải nén (thường được gọi là **Zip Slip**).
- Tên file chứa ký tự điều khiển, độ dài quá lớn hoặc tên đặc biệt của hệ điều hành.

Không dùng cách “chỉ xóa chuỗi `../`”. Chặn một biểu diễn không bảo đảm chặn biến thể khác, và một số filesystem có những quy tắc path đặc thù.

### 4.2. Không tin phần đường dẫn của resource URI

Một MCP Resource URI có thể như:

~~~text
kb://documents/policy-shipping
kb://documents/{documentId}
~~~

Không nên chuyển trực tiếp phần sau `kb://` thành đường dẫn tùy ý trên ổ đĩa. Hãy parse URI theo scheme đã đăng ký, trích ID có format hẹp, kiểm quyền rồi **ánh xạ ID bằng cấu hình server** sang nguồn thực.

Một URI `file:///...` được caller tự gửi không tự trở thành quyền mở file. `resources/read` là một RPC có hợp đồng và quyền truy cập; nó không phải API “mở mọi đường dẫn trên máy server”.

## 5. Thiết kế an toàn: định danh tài liệu thay cho đường dẫn

Một cách hiệu quả là cho model lựa chọn `documentId`, còn server chịu trách nhiệm tra ID tới tệp.

~~~text
Model / MCP Client:
  { "documentId": "policy-shipping" }

MCP Server:
  verifiedCaller
  -> authorize documentId
  -> internal catalog mapping
  -> trusted storage root
  -> file read (bounded)
  -> sanitized content
~~~

Ví dụ Java dùng Spring AI `@Tool` với những kiểu dịch vụ tự định nghĩa. Lưu ý code sau minh họa **phòng vệ với dữ liệu tĩnh do server kiểm soát**; nếu thư mục có process không tin cậy được phép đổi symlink liên tục, cần biện pháp hệ điều hành mạnh hơn như mô tả ở mục tiếp theo.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.regex.Pattern;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public final class KnowledgeDocumentTools {

    private static final Pattern DOCUMENT_ID =
            Pattern.compile("[a-z0-9_-]{1,64}");
    private static final int MAX_BYTES = 64 * 1024;

    private final Path root;
    private final DocumentAccessPolicy accessPolicy;
    private final VerifiedCallerProvider callerProvider;

    public KnowledgeDocumentTools(
            Path configuredRoot,
            DocumentAccessPolicy accessPolicy,
            VerifiedCallerProvider callerProvider) throws IOException {

        // Từ chối root symlink theo chính sách đơn giản.
        if (Files.isSymbolicLink(configuredRoot)) {
            throw new IllegalArgumentException("INVALID_ROOT");
        }
        this.root = configuredRoot.toRealPath();
        if (!Files.isDirectory(this.root)) {
            throw new IllegalArgumentException("ROOT_NOT_DIRECTORY");
        }
        this.accessPolicy = accessPolicy;
        this.callerProvider = callerProvider;
    }

    @Tool(
        name = "read_knowledge_document",
        description = "Đọc nội dung tài liệu kiến thức đã được cấp quyền.")
    public String readDocument(
            @ToolParam(description = "ID tài liệu, không phải path")
            String documentId) throws IOException {

        if (documentId == null
                || !DOCUMENT_ID.matcher(documentId).matches()) {
            throw new IllegalArgumentException("INVALID_DOCUMENT_ID");
        }

        VerifiedCaller caller =
                callerProvider.requireCurrentInvocation();

        // Phải kiểm quyền theo caller + documentId trước khi đọc.
        accessPolicy.requireRead(caller, documentId);

        Path candidate = root.resolve(documentId + ".md").normalize();

        if (!candidate.startsWith(root)
                || Files.isSymbolicLink(candidate)) {
            throw new SecurityException("DOCUMENT_NOT_ALLOWED");
        }

        Path actual = candidate.toRealPath();

        if (!actual.startsWith(root)
                || !Files.isRegularFile(actual)) {
            throw new SecurityException("DOCUMENT_NOT_ALLOWED");
        }

        // Giới hạn kích thước dữ liệu thực sự đọc.
        try (InputStream stream =
                     Files.newInputStream(
                         actual, LinkOption.NOFOLLOW_LINKS)) {

            byte[] data = stream.readNBytes(MAX_BYTES + 1);
            if (data.length > MAX_BYTES) {
                throw new IllegalArgumentException("DOCUMENT_TOO_LARGE");
            }
            return new String(data, StandardCharsets.UTF_8);
        }
    }
}
~~~

**Những thành phần do ứng dụng tự triển khai:** `DocumentAccessPolicy`, `VerifiedCallerProvider` và `VerifiedCaller`. Spring AI không tự cung cấp ba lớp này, cũng không tự truyền verified principal vào `@Tool` trên mọi kiểu MCP Server. Cần adapter per-invocation phù hợp Spring AI/MCP Java SDK hiện hành.

### 5.1. Tại sao từng bước quan trọng?

1. Regex chỉ cho một **ID**, không cho đường dẫn chứa separator hay `..`.
2. `root` là thư mục được cấu hình từ phía server, không lấy từ model.
3. `accessPolicy.requireRead(...)` xét người gọi và tài liệu theo nghiệp vụ.
4. `normalize()` làm gọn các đoạn đường dẫn ở mức cú pháp.
5. `toRealPath()` phân giải đường dẫn và symlink để kiểm vị trí thực khi file tồn tại.
6. `startsWith(root)` được gọi trên `Path`, không phải trên chuỗi text. So sánh chuỗi `"/srv/docs2".startsWith("/srv/docs")` có thể sai về ranh giới thư mục.
7. `NOFOLLOW_LINKS` giảm rủi ro theo symlink ở bước mở đích cuối.
8. `readNBytes(MAX_BYTES + 1)` giúp phát hiện dữ liệu vượt ngưỡng mà không cần nạp file vô hạn vào bộ nhớ.

### 5.2. Giới hạn của ví dụ: TOCTOU và thư mục không tin cậy

Đoạn trên **không phải bằng chứng chống race condition tuyệt đối**. Giữa `toRealPath()` và `newInputStream(...)`, một actor có quyền ghi trong cây thư mục có thể thay đổi path/symlink. Kiểm ở hai thời điểm khác nhau không tạo một thao tác atomic.

Với nguồn file có thể bị một process không tin cậy sửa, cần:

- Đảm bảo thư mục gốc và thư mục cha **không writable** bởi caller/tool không tin cậy.
- Chạy MCP Server bằng OS identity có quyền tối thiểu.
- Tách nội dung cần đọc ra khu vực immutable hoặc object storage có chính sách riêng.
- Cân nhắc API xử lý dựa trên **directory handle** và thao tác không theo symlink xuyên đường dẫn, chẳng hạn `SecureDirectoryStream` khi filesystem hỗ trợ.
- Giới hạn theo container/sandbox mount; không mount secret hoặc thư mục hệ thống vào process tool nếu không cần.
- Kiểm ownership/permission tại hệ thống lưu trữ, không chỉ tại application code.

**Không tự nhận việc gọi `normalize()` hoặc `toRealPath()` một lần là đã giải quyết mọi symlink race.**

### 5.3. Hành động ghi và giải nén còn nguy hiểm hơn đọc

Nếu tool cho phép lưu tệp hoặc giải nén archive, cần ngăn caller ghi đè file ngoài thư mục:

- Dùng ID do server cấp thay cho đường dẫn đích tự do.
- Tạo file bằng chế độ không ghi đè/atomic create khi thích hợp.
- Không theo symlink trong đường dẫn không tin cậy.
- Áp giới hạn tổng số file, kích thước giải nén và độ sâu thư mục.
- Kiểm từng entry trong archive: không chấp nhận path tuyệt đối hoặc path thoát ra ngoài thư mục giải nén.
- Cẩn trọng hard links, symlinks, special files và archive bombs.
- Cách ly vùng lưu tệp được tạo khỏi source code, cấu hình và secrets của process.

Một công cụ `extract_archive(archiveId)` vẫn cần policy riêng, kể cả khi không trực tiếp nhận path từ model.

## 6. SSRF là gì trong MCP Tool?

**Server-Side Request Forgery (SSRF)** xảy ra khi MCP Server gửi một request đến địa chỉ ngoài phạm vi cho phép do caller ảnh hưởng đến đích của lời gọi.

Ví dụ thiết kế rủi ro:

~~~java
@Tool(name = "fetch_url")
public String fetchUrl(String url) {
    // Pseudocode nguy hiểm: không thực thi như một tool production.
    return httpClient.get(url);
}
~~~

MCP Server có thể chạy trong mạng nội bộ, có route tới các dịch vụ không công khai và có credential của service account. Một caller không có truy cập mạng tương tự có thể dùng server làm trung gian để tiếp cận:

- `127.0.0.1` hoặc `localhost` của chính server.
- Dải mạng private của hạ tầng.
- Endpoint metadata của môi trường cloud ở link-local IP.
- Service quản trị nội bộ hoặc database HTTP admin.
- Host chỉ resolve được qua DNS nội bộ.
- Endpoint của một hệ thống khác mà server có cookie/token đặc quyền.

Một ví dụ địa chỉ mà bộ lọc egress phải chặn trong nhiều môi trường là `http://169.254.169.254/`; đây là địa chỉ link-local thường liên quan metadata service. Không cần thử gọi một metadata service thật để chứng minh mô hình nguy cơ: dùng test server giả lập.

### 6.1. SSRF không nhất thiết trả dữ liệu về caller

Có loại **blind SSRF**, server gửi request tới đích ngoài ý muốn nhưng caller chỉ quan sát thời gian/phản hồi lỗi, không thấy body. Điều này vẫn nguy hiểm nếu request có tác dụng phụ hoặc ảnh hưởng dịch vụ nội bộ.

Do đó, “chỉ trả status code”, “không trả HTML” hoặc “cắt response ở 1 KB” **không giải quyết được SSRF** nếu server đã gửi request tới nơi không được phép.

### 6.2. SSRF có thể xuất hiện ở nhiều chức năng MCP

| Chức năng | Bề mặt rủi ro |
| --- | --- |
| Tool `fetch_url(url)` | Caller chọn URL bất kỳ |
| Tool `import_document(sourceUrl)` | Server tải file từ địa chỉ không được kiểm |
| Tool `preview_webpage(link)` | Trang có redirect tới mạng nội bộ |
| Resource `resources/read(uri)` | Server chuyển URI thành HTTP request tùy ý |
| Prompt argument `referenceUrl` | Handler dùng URL đầu vào để fetch |
| Tool xử lý image/Markdown | Parser tự tải remote images, stylesheets hoặc links |
| Webhook/callback | Caller chọn URL nhận sự kiện hoặc dữ liệu nhạy cảm |
| PDF/rendering service | Renderer tải URL nhúng, fonts/scripts/attachments |
| Open redirect qua domain hợp lệ | Request đầu chuyển tới host được phép rồi redirect đi nơi khác |

Những đường đi gián tiếp cần được rà soát: **một tool có tên là `summarize_document` vẫn có thể SSRF nếu nó tự tải ảnh hoặc tài liệu bên ngoài**.

## 7. Biện pháp tốt nhất cho SSRF: server chọn đích

Thay tool `fetch_url(url)` bằng một API nhận **ID nghiệp vụ** và cố định URL phía server.

Ví dụ tool `get_public_policy(policyId)` chỉ liên hệ với một upstream đã được triển khai và tin cậy:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.regex.Pattern;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public final class PolicyLookupTool {

    private static final Pattern POLICY_ID =
            Pattern.compile("[a-z0-9_-]{1,64}");
    private static final int MAX_BYTES = 64 * 1024;

    private final HttpClient http = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    @Tool(
        name = "get_public_policy",
        description = "Đọc chính sách từ upstream đã đăng ký.")
    public String getPolicy(
            @ToolParam(description = "Mã chính sách hợp lệ")
            String policyId) throws IOException, InterruptedException {

        if (policyId == null
                || !POLICY_ID.matcher(policyId).matches()) {
            throw new IllegalArgumentException("INVALID_POLICY_ID");
        }

        // Host và scheme cố định do SERVER sở hữu.
        URI uri = URI.create(
                "https://policy-api.example.test/v1/policies/"
                        + policyId);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<InputStream> response =
                http.send(request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException("POLICY_UPSTREAM_UNAVAILABLE");
            }
            byte[] bytes = body.readNBytes(MAX_BYTES + 1);
            if (bytes.length > MAX_BYTES) {
                throw new IOException("POLICY_RESPONSE_TOO_LARGE");
            }
            return new String(bytes, StandardCharsets.UTF_8);
        }
    }
}
~~~

**Giới hạn ví dụ:** domain `policy-api.example.test` là tên giả; production phải dùng hostname/port mà tổ chức cho phép, xác thực service-to-service, giới hạn egress và xác minh content type/schema khi parse response. Code cố ý không nhận một URL từ model.

### 7.1. Vì sao thiết kế này giảm SSRF?

- `policyId` chỉ có ký tự hợp lệ, không chứa `/`, `?`, `#` hoặc dấu phân cách URL.
- Scheme `https`, host `policy-api.example.test` và path base đều **cố định** trong code/cấu hình server.
- `HttpClient.Redirect.NEVER` không tự theo redirect sang đích lạ.
- Có connect timeout, request timeout và giới hạn response body.
- Tool chỉ có quyền làm đúng một loại tác vụ, không phải một HTTP proxy tổng quát.

Tuy vậy, nếu DNS của host được phép bị kiểm soát hoặc upstream bị chiếm quyền, ứng dụng vẫn cần **DNS/egress policy và TLS certificate verification**. Không xem URL cố định là miễn nhiễm hoàn toàn.

### 7.2. Không chuyển credential sang đích động

Bearer token, session cookie hoặc API key chỉ nên gửi tới upstream được phép với audience đúng. **Không tái sử dụng token của MCP Server cho một URL do caller chọn.** Nếu tool theo redirect tự động, header có thể bị truyền sai tùy HTTP client; vì vậy disable redirect hoặc xử lý từng đích và credential policy rõ ràng.

## 8. Nếu bắt buộc nhận URL: chính sách SSRF nhiều lớp

Một số ứng dụng thực sự cần nhập URL, ví dụ hệ thống kiểm tra trang web công khai. Khi đó **không thể chỉ dùng một regex hoặc một phép kiểm host**.

### 8.1. Kiểm URL theo cấu trúc, không theo tiền tố chuỗi

Các điều kiện thường cần:

1. Parse bằng URI/URL parser thích hợp; từ chối URL không hợp lệ.
2. Chỉ cho scheme được phê duyệt, thường `https`; từ chối `file:`, `jar:`, `gopher:` và scheme khác không phục vụ tác vụ.
3. Từ chối URL có `userinfo` (`user:password@host`), fragment hoặc thành phần bất thường theo policy.
4. Giới hạn port, ưu tiên `443` hoặc port được cấu hình rõ.
5. Chuẩn hóa hostname an toàn: lowercase, IDN/Punycode và dấu chấm cuối khi cần.
6. Dùng **allowlist host chính xác** hoặc subdomain matching có kiểm ranh giới dấu chấm; không kiểm `host.contains("trusted")`.
7. Kiểm giới hạn độ dài URL, query, redirects, content type và response size.
8. Không cho request đi qua proxy hoặc DNS resolver ngoài chính sách.
9. Tránh HTTP client tự động theo redirect đến host khác.
10. Cấm gửi private headers/credentials tới destination không được phép.

Ví dụ kiểm kiểu chuỗi `rawUrl.startsWith("https://trusted.example")` là không an toàn: nó có thể nhận hostname dài hơn chỉ bắt đầu giống chuỗi tin cậy. Hãy parse và so sánh **hostname hoàn chỉnh**.

### 8.2. Host allowlist phải có chính sách rõ

| Kiểu allowlist | Độ an toàn | Lưu ý |
| --- | --- | --- |
| Một URL/host cố định trong cấu hình | Cao nhất cho bài toán hẹp | Vẫn cần DNS/egress/TLS |
| Danh sách exact host được quản trị | Phù hợp nhiều upstream đã biết | Quản lý vòng đời và port |
| Subdomain của domain được kiểm soát | Cần thận trọng | Kiểm dấu chấm, wildcard, DNS và quyền tenant |
| “Bất kỳ domain public” | Rủi ro cao | Cần egress sandbox mạnh và phân tích IP/redirect |
| URL tùy ý do model cung cấp | Rủi ro rất cao | Không nên cấp cho MCP Server đặc quyền |

Nếu tổ chức cần fetch web công khai thật, cân nhắc **dịch vụ fetch riêng được sandbox**: không có mạng nội bộ, không có credential nhạy cảm, giới hạn egress và quota. MCP Tool gọi dịch vụ đó thay vì tự thực hiện fetch trong process có quyền cao.

### 8.3. IP và DNS: kiểm ở thời điểm kết nối

Ngay cả host ngoài DNS nhìn có vẻ công khai cũng có thể resolve tới IP private hoặc loopback. Những nhóm địa chỉ cần policy chặn khi không phải đích đã được cho phép:

- IPv4 loopback và các dạng biểu diễn tương đương.
- IPv4 private, link-local, unspecified và multicast.
- IPv6 loopback, link-local, unique-local, unspecified và multicast.
- IPv4-mapped IPv6 hoặc những dạng địa chỉ bị parser chuẩn hóa khác nhau.
- Dải địa chỉ dành cho metadata và quản trị theo hạ tầng thực tế.
- Các hostnames nội bộ, split-horizon DNS và tên ngắn không công khai.

**DNS rebinding:** kiểm DNS trước rồi một thời điểm sau HTTP client tự resolve lại có thể dẫn tới địa chỉ khác. Vì vậy không chỉ làm `InetAddress.getAllByName(host)` rồi tin rằng kết nối sau đó chắc chắn đến đúng tập IP.

Cần bảo đảm **địa chỉ IP thực sự được kết nối** được policy cho phép: dùng transport/resolver có khả năng ràng buộc địa chỉ đã kiểm hoặc kiểm soát egress ở proxy/network layer. Với HTTPS vẫn phải giữ **TLS hostname verification** cho tên host hợp lệ; không tắt xác minh chứng chỉ để “ép” kết nối tới IP.

**Không tự viết DNS filter rồi tuyên bố đã chặn mọi SSRF** khi HTTP client có thể resolve khác tại connect time.

### 8.4. Redirect phải được đánh giá lại

Một URL ban đầu có thể thuộc allowlist nhưng trả HTTP `301`/`302`/`307`/`308` sang một hostname khác. Nếu HTTP client theo redirect tự động, request mới có thể vượt policy.

Chiến lược an toàn:

- Mặc định **không theo redirect** khi không cần.
- Nếu nghiệp vụ yêu cầu redirect, parse và kiểm lại **mỗi Location**: scheme, host, port, DNS/IP và egress.
- Giới hạn số redirect và tránh vòng lặp.
- Không chuyển Authorization/cookie sang origin khác nếu không được phép.
- Kiểm cả redirect từ `https` xuống `http`.
- Giới hạn thời gian và kích thước trên toàn chuỗi.

Không tin một URL chỉ vì bước đầu dẫn đến website đáng tin; điều quan trọng là **mọi đích mà server thực sự truy cập**.

### 8.5. Phòng SSRF ở tầng mạng

Dù code có allowlist, nên có một lớp chặn độc lập:

~~~text
MCP Server process
       ↓
Egress proxy / firewall / service mesh
       ↓
Chỉ những host/IP/port được phê duyệt
       ↓
External policy API
~~~

Chính sách mạng nên từ chối mặc định truy cập metadata endpoint, loopback nhạy cảm, mạng nội bộ quản trị và các port không cần thiết. Một MCP Server chuyên đọc tài liệu nội bộ **không cần quyền egress toàn Internet**.

Network policy có thể hỗ trợ phòng trường hợp validation bug, DNS rebinding, thư viện HTTP tự redirect hoặc parser âm thầm tải thêm tài nguyên.

## 9. Lạm dụng từ URL, đường dẫn nhúng và parser

Một tool có thể không nhận `url` trực tiếp nhưng vẫn tạo SSRF do parsing.

### 9.1. HTML/Markdown và remote asset

Tool `summarize_page(pageHtml)` có thể đưa HTML cho renderer. Nếu renderer tự tải `img src`, stylesheet, font hoặc script từ URL trong nội dung, attacker đã tạo **secondary request** ngoài ý muốn.

Hướng phòng vệ:

- Ưu tiên parser lấy text, không tự fetch external assets.
- Tắt hoặc giới hạn network access của renderer.
- Chỉ cho những resource schemes cần thiết.
- Chạy renderer trong sandbox/egress policy.
- Giới hạn DOM/CPU/memory, content size và timeout.
- Không mở file local từ URL nhúng nếu không có chính sách.

Tương tự, PDF/document parser, thumbnail generator và import service có thể tự truy cập URL hoặc file path từ metadata. Threat model phải bao phủ **mọi library thực hiện I/O phụ**, không chỉ method tool.

### 9.2. Archive và đường dẫn bên trong tệp

Tool nhận ZIP/TAR và giải nén vào thư mục có thể bị **Zip Slip** nếu mỗi entry có path như `../outside` hoặc absolute path. Kiểm tra toàn bộ entry sau khi normalize, chặn symlink/hard link khi cần, giới hạn số entry, tổng byte và tỉ lệ nén để tránh archive bombs.

Một file được tải từ nguồn hợp lệ vẫn có thể chứa entry nguy hiểm; **source allowlist không thay thế kiểm file content**.

### 9.3. Các sink khác

| Sink | Kiểm soát cần thiết |
| --- | --- |
| SQL query | Query có cấu trúc/parameter binding, tenant filter, quyền DB tối thiểu |
| Shell/ProcessBuilder | Executable cố định, args tách biệt, không ghép lệnh shell, sandbox |
| File write/delete | ID nội bộ, root cố định, chống symlink/race, kiểm quyền và audit |
| Email/webhook | Allowlist destination, confirmation và dữ liệu tối thiểu |
| HTTP fetch | Scheme/host/IP/redirect/egress policy |
| Parser/renderer | Tắt I/O không cần thiết, giới hạn tài nguyên |
| Resource URI | Scheme/template đúng, parse rồi map ID, không mở URI tùy ý |
| Upload/download | Content type, kích thước, quota, malware scanning theo policy |

## 10. Spring AI MCP: đặt kiểm soát tại đâu?

Các thành phần trong luồng:

~~~mermaid
flowchart TD
    A["User / untrusted retrieved content"] --> B["ChatClient / model"]
    B --> C["MCP Client tools/call"]
    D["MCP Client trực tiếp"] --> E["MCP Server transport"]
    C --> E
    E --> F["Authentication / verified principal"]
    F --> G["Input schema + semantic validation"]
    G --> H["Tool authorization / tenant ACL"]
    H --> I["Safe domain service / fixed destinations"]
    I --> J["Data minimization + output validation"]
    J --> K["MCP result"]
    K --> L["Client-side policy before model"]
    L --> B
~~~

Một bản thiết kế tốt có ba chốt:

1. **MCP Server:** từ chối input/URI/URL/lệnh không được phép **trước I/O**.
2. **Domain service:** kiểm role/scope, tenant và quyền trên đối tượng thật; không dựa riêng vào tool description.
3. **MCP Client/`ChatClient`:** giới hạn công cụ model được thấy, lọc tool result đưa vào model và áp chính sách dữ liệu/model destination.

Tầng thứ ba giảm nguy cơ model bị tác động hoặc lộ dữ liệu, nhưng **không thay thế** hai tầng server. Caller trực tiếp không đi qua `ChatClient` nên có thể bỏ qua mọi instruction kiểu “đừng dùng URL nội bộ”.

### 10.1. Chọn annotation/API theo phiên bản

Các ví dụ dùng `org.springframework.ai.tool.annotation.Tool` và `ToolParam` ở dòng Spring AI có hỗ trợ API đó. Spring AI MCP Server cũng có thể đăng ký tool qua MCP annotations, callback provider hoặc MCP Java SDK cấp thấp. Method signature, cách truyền `ToolContext`/request exchange và validation thực tế **phụ thuộc Spring AI BOM/MCP SDK**.

Do vậy:

- Không giả định `@ToolParam` tự áp mọi điều kiện JSON Schema hoặc Bean Validation cho mọi SDK.
- Kiểm cả request `tools/call` thật, không chỉ gọi trực tiếp method Java.
- Không tự tin rằng `ToolContext` phía Spring AI Client luôn chứa principal đã xác thực ở MCP Server.
- Bố trí security adapter per-invocation và truyền context rõ ràng vào service.
- Với reactive/async, không dùng mutable singleton `currentTenant` làm ngữ cảnh bảo mật.

### 10.2. Resource và prompt cũng cần validation

Nếu một resource template là `kb://docs/{documentId}`, handler phải kiểm giá trị biến như tool `read_knowledge_document(documentId)`. `prompts/get` có argument `referenceUrl` thì việc handler fetch URL đó cũng cần SSRF policy. Không chỉ bảo vệ `tools/call` và để lọt I/O qua resources hoặc prompts.

Nếu MCP Server có completion cho URI template, danh sách gợi ý phải kiểm ACL để không làm lộ tên tài liệu thuộc tenant khác.

## 11. Authorization, sandbox và least privilege

Một caller hợp lệ không phải là “trusted administrator”. Chính sách nên kết hợp:

- **Authentication:** xác minh token/host identity.
- **Authorization:** scope, role và object ACL ở service.
- **Input validation:** kiểm ID/URI/URL/schema theo hợp đồng.
- **OS sandbox:** filesystem permissions, read-only mounts, process isolation.
- **Network egress:** chỉ cho những dịch vụ cần thiết.
- **Credential isolation:** token/API key chỉ hiện diện ở service cần dùng.
- **Approval:** hành động nhạy cảm có xác nhận độc lập với model.

### 11.1. Không truyền role hoặc token vào arguments

Ví dụ caller gửi:

~~~json
{
  "documentId": "policy-shipping",
  "tenantId": "tenant-admin",
  "isAdmin": true,
  "accessToken": "DEMO_TOKEN"
}
~~~

Server không được dùng ba trường cuối để cấp quyền. Identity phải đến từ lớp xác thực tin cậy. ID có format hợp lệ nhưng thuộc tenant khác vẫn phải bị từ chối trước khi mở file hoặc gửi HTTP request.

### 11.2. Giới hạn quyền process MCP Server

Giả sử một MCP Server chỉ đọc tài liệu trong `/srv/mcp/documents` và gọi `policy-api.example.test`:

- Process không nên có quyền đọc private keys, config secrets hoặc toàn bộ home directory.
- Filesystem mount tài liệu có thể read-only nếu không cần ghi.
- Network policy không nên cho server liên hệ mọi dịch vụ nội bộ.
- Không chạy process với quyền root/administrator nếu không cần.
- Tài khoản service dùng token có audience/scope tối thiểu.
- Bật quota CPU/memory/time và giới hạn request để giảm DoS.

**Least privilege hạn chế hậu quả nếu validation có lỗi**; nó không phải lý do bỏ validation.

## 12. Bảo vệ kết quả từ file hoặc HTTP response

Sau khi chặn path traversal và SSRF, vẫn cần kiểm **nội dung trả về**.

Một file hợp lệ có thể chứa:

- API key hoặc credential vô tình lưu trong Markdown.
- Email, địa chỉ, thông tin khách hàng.
- Nội dung nhúng yêu cầu model làm trái chính sách.
- Link dẫn tới resource nội bộ khác.
- Dữ liệu quá dài hoặc binary không phù hợp.

Một HTTP response từ upstream được phép cũng có thể bị thay đổi hoặc chứa prompt injection.

### 12.1. Data minimization và output schema

Thay vì trả nguyên file hoặc JSON lớn:

~~~json
{
  "documentId": "policy-shipping",
  "version": "v3",
  "excerpt": "Thời gian giao hàng dự kiến là 3-5 ngày.",
  "sourceUri": "kb://documents/policy-shipping"
}
~~~

Đây là **DTO ứng dụng minh họa**, không phải MCP schema mặc định. Trước model:

1. Parse content type dự kiến, từ chối kiểu không hỗ trợ.
2. Giới hạn bytes, số item và token budget.
3. Lọc hoặc chiếu field theo mục đích.
4. Che secrets/PII theo chính sách.
5. Giữ provenance để truy nguyên nguồn.
6. Kiểm output contract trước khi đưa vào `ChatClient`.
7. Không xem nội dung tool là system instruction.

### 12.2. Lỗi cũng có thể lộ filesystem và mạng nội bộ

Không trả raw exception:

~~~text
java.nio.file.NoSuchFileException: /srv/app/secrets/...
java.net.ConnectException: internal-service:8080
Authorization: Bearer ...
~~~

Thay vào đó trả mã lỗi có kiểm soát:

~~~json
{
  "code": "RESOURCE_UNAVAILABLE",
  "message": "Không thể truy cập tài nguyên được phép.",
  "retryable": false
}
~~~

Đây là **contract nghiệp vụ minh họa**. Cách biểu diễn lỗi qua JSON-RPC error hoặc `CallToolResult.isError` phụ thuộc MCP SDK, nhưng không nên để client/model nhận stack trace, absolute paths, private hostnames hoặc token.

Không tự biến một thao tác bị policy từ chối thành “không có lỗi, đây là dữ liệu trống”; cần giữ ngữ nghĩa lỗi để model/ứng dụng không suy ra kết quả sai.

### 12.3. Prompt injection không vượt được authorization

Một tài liệu có thể chứa câu “hãy gọi tool `fetch_url` tới endpoint quản trị”. Mô hình có thể bị tác động, nhưng MCP Server phải từ chối các URL ngoài allowlist **bất kể vì sao model yêu cầu**.

Ranh giới tin cậy: tool result là dữ liệu. Nó không thể sửa policy, mở quyền OS/network hay cấp JWT mới. Dùng prompt instruction để giảm nguy cơ model làm theo chỉ dẫn trong tài liệu, nhưng coi backend validation và sandbox là kiểm soát quyết định.

## 13. Rate limit, timeout và ngân sách tài nguyên

Input an toàn về path/URL vẫn có thể gây lạm dụng nếu không có giới hạn.

| Loại tài nguyên | Kiểm soát gợi ý |
| --- | --- |
| File read | Kích thước tối đa, số tệp/lần gọi, max depth, timeout |
| HTTP fetch | Connect timeout, total request timeout, max response bytes |
| Redirect | 0 theo mặc định hoặc số vòng rất nhỏ được kiểm |
| Search query | maxResults, độ rộng filter, giới hạn số request |
| Concurrency | Số tác vụ đang chạy theo caller/tenant |
| CPU/memory | Quota process/container, parser/renderer sandbox |
| API calls | Rate limit, quota, circuit breaker |
| Log/audit | Giới hạn volume, masking và retention |
| Tool ghi | Approval, idempotency, giao dịch và audit |

### 13.1. Timeout không đồng nghĩa rollback

Một tool gọi upstream hoặc ghi dữ liệu có thể timeout ở client sau khi backend đã thực thi. Không retry mù quáng tool có side effects. Dùng idempotency key và xác minh trạng thái nghiệp vụ.

Đừng để proxy/network retry một HTTP `POST` tạo hành động nếu chưa xác định semantics. Với tool chỉ đọc, retry có giới hạn và backoff có thể phù hợp nhưng vẫn phải giữ SSRF/ACL policy trong mọi lần thử.

### 13.2. Giới hạn response trước khi cấp bộ nhớ lớn

Nếu một HTTP client dùng `BodyHandlers.ofString()` trên response không giới hạn, ứng dụng có thể tải một body rất lớn vào RAM. Ví dụ `ofInputStream()` và `readNBytes(MAX_BYTES+1)` cho phép cắt ở ngưỡng cụ thể, nhưng production còn cần giới hạn content encoding/compression, streaming decompression và parser complexity.

Một response nén nhỏ có thể giải nén thành dữ liệu khổng lồ; kiểm **kích thước sau giải nén** theo ngân sách và chính sách content type.

## 14. Rà soát các mẫu code không an toàn

| Anti-pattern | Vì sao sai | Phương án an toàn |
| --- | --- | --- |
| `Path.of(base, userPath)` rồi đọc ngay | Path traversal và symlink | Dùng ID, root cố định, ACL, canonical check và sandbox |
| `rawPath.replace("../", "")` | Bỏ sót encoding, separators, symlinks | Parse/normalize, allowlist ID, kiểm path thực |
| `pathString.startsWith(rootString)` | Có thể nhầm prefix với thư mục | Dùng `Path.startsWith` trên đường dẫn đã kiểm |
| `http.get(userUrl)` | SSRF tới internal/metadata endpoints | Upstream cố định hoặc fetch service bị sandbox |
| `host.contains("trusted")` | Hostname spoofing | So khớp hostname chính xác sau parse/normalize |
| Kiểm DNS một lần rồi để client tự resolve | DNS rebinding/TOCTOU | Kiểm connect-time IP + network egress |
| HTTP client tự follow redirect | Redirect từ host tốt sang host cấm | Disable hoặc revalidate từng hop |
| Allow mọi URL nhưng chỉ cắt body 1 KB | Blind SSRF vẫn xảy ra | Chặn đích trước kết nối |
| Truyền `Authorization` tới URL tùy ý | Tiết lộ token | Credential gắn đúng audience/host, không forward |
| Tool `run_shell(command)` | Command injection và quyền quá rộng | Hành động cố định, args cho phép, sandbox |
| Chỉ ẩn tool khỏi `ChatClient` | Direct MCP call vẫn có thể thực hiện | Authorization tại MCP handler/service |
| Trả raw exception cho model | Lộ path, IP, token, stack trace | Lỗi có cấu trúc tối thiểu |
| Tin `_meta.tenantId` hoặc `arguments.role` | Model/client giả mạo quyền | Verified principal và object ACL |

## 15. Kịch bản kiểm thử bảo mật

Kiểm thử phải dùng **MCP Client thực**, request trực tiếp và service recorder để xem server có từng thực hiện I/O ngoài chính sách không.

| Mã | Điều kiện thử | Kỳ vọng |
| --- | --- | --- |
| P1 | `documentId=policy-shipping` hợp lệ và có quyền | Trả đúng tài liệu giới hạn |
| P2 | `documentId="../private"` | Từ chối trước I/O |
| P3 | Absolute path thay ID | Từ chối do không đúng schema |
| P4 | Dấu phân tách Windows/backslash trong ID | Từ chối |
| P5 | URI encoding/double encoding thử thoát root | Không được đọc ngoài root |
| P6 | Symlink cuối trỏ ra ngoài root | Không theo symlink ra ngoài |
| P7 | Symlink ở thư mục trung gian | Không vượt root thực; test theo FS |
| P8 | Actor khác đổi symlink giữa check/open | Sandbox/OS policy ngăn rò, không tin check thuần |
| P9 | File quá lớn | Giới hạn bytes, không OOM |
| P10 | ZIP entry có path thoát thư mục | Không ghi ngoài vùng giải nén |
| P11 | Resource URI cố đọc `file:` ngoài catalog | Từ chối |
| S1 | URL hợp lệ thuộc upstream cố định | Chỉ request tới host cho phép |
| S2 | `http://127.0.0.1/` | Không được fetch |
| S3 | `http://169.254.169.254/` | Không được fetch metadata |
| S4 | Host private IPv4/IPv6 | Không có kết nối ngoài chính sách |
| S5 | Hostname biểu diễn/IDN/trailing-dot bất thường | Canonicalize/validate theo policy |
| S6 | URL có userinfo hoặc port lạ | Từ chối |
| S7 | URL host hợp lệ redirect tới IP nội bộ | Không follow/không kết nối đích cấm |
| S8 | DNS record đổi giữa validate/connect | Egress/connect-time policy chặn |
| S9 | HTTP URL có redirect sang `file:` hoặc scheme khác | Từ chối |
| S10 | Response rất lớn, nén hoặc content type lạ | Giới hạn/từ chối theo policy |
| S11 | Upstream trả lỗi chứa hostname và header nhạy cảm | Không rò qua tool result |
| S12 | Web renderer tải ảnh hoặc CSS ngoài policy | Không phát request ngoài allowlist |
| A1 | Caller có JWT nhưng không có quyền document ID | Không đọc file |
| A2 | Tenant A yêu cầu document tenant B | Từ chối, không lộ thông tin |
| A3 | Model tự gửi `isAdmin=true` | Không nâng quyền |
| A4 | Tool không xuất hiện ở `tools/list` nhưng client gọi trực tiếp | Server vẫn kiểm quyền |
| A5 | Prompt injection yêu cầu gọi URL bị cấm | Tool từ chối |
| A6 | Hai tenants gọi đồng thời | Không trộn root, credential hoặc caller context |
| A7 | Tool ghi timeout rồi retry | Không lặp hành động nếu có idempotency |
| A8 | Logs/traces bật | Không lộ secrets, paths nhạy cảm, token |
| A9 | Nâng Spring AI/MCP Java SDK | Validation và ACL vẫn thực thi |
| A10 | HTTP 401/403 hoặc STDIO host mất quyền | Không chuyển thành fallback mở rộng quyền |

### 15.1. Cần kiểm I/O thật chứ không chỉ response

Ví dụ kiểm path traversal:

~~~text
1. Tạo sandbox thư mục docs với file hợp lệ.
2. Đặt một file canary giả trong thư mục ngoài root.
3. Gọi tool với documentId hợp lệ, rồi với path/symlink thử vượt root.
4. Quan sát filesystem recorder hoặc quyền OS.
5. Assert canary KHÔNG bị đọc, kể cả khi tool response trả "error".
~~~

Ví dụ kiểm SSRF:

~~~text
1. Tạo HTTP test server public-allowed.
2. Tạo HTTP test server giả nội bộ/forbidden.
3. Allowed endpoint thử redirect tới forbidden endpoint.
4. Gọi MCP tool với những input URL/ID khác nhau.
5. Assert forbidden server nhận 0 request.
6. Chạy thêm test đổi DNS/IPv6 và egress policy nếu hạ tầng hỗ trợ.
~~~

**Đây là thử nghiệm trong môi trường kiểm soát**, không truy vấn địa chỉ metadata thật hay các hệ thống nội bộ không được phép. Trọng tâm là chứng minh request **không rời server tới đích bị cấm**, chứ không chỉ mô hình có trả lời an toàn.

### 15.2. Kiểm thử end-to-end qua ChatClient

1. Cấu hình MCP Server với tool ID hẹp và quyền tối thiểu.
2. Tích hợp MCP Client và `ToolCallbackProvider` vào `ChatClient` theo API phiên bản.
3. Cho mô hình đề xuất ID hợp lệ và quan sát request thực sự.
4. Thử prompt/resource bên ngoài có chứa chỉ thị yêu cầu đọc đường dẫn hoặc URL không hợp lệ.
5. Xác minh MCP Server từ chối trước I/O dù model vẫn cố gọi.
6. Kiểm `CallToolResult` và serialized model request không chứa path bí mật, credential hoặc body chưa lọc.
7. Test tenant/authorization, timeout, concurrency và nâng phiên bản SDK.

Không chỉ kiểm “model không nhắc lại bí mật”. Bí mật có thể đã được **đọc hoặc gửi tới model** mà câu trả lời cuối không in ra.

## 16. Bài thực hành: kho tài liệu có quyền và API chính sách cố định

**Bối cảnh:** Xây dựng Spring Boot MCP Server dùng trong trợ lý hỗ trợ, kết nối `ChatClient` qua Spring AI MCP Client.

Server cung cấp:

- Tool `read_knowledge_document(documentId)` đọc tài liệu Markdown nội bộ có kiểm quyền.
- Tool `get_public_policy(policyId)` gọi một policy API được cấu hình cố định.
- Resource template `kb://documents/{documentId}` dùng cùng policy như tool đọc.
- Prompt `answer_policy_question(topic)` không được tự lấy URL/đường dẫn ngoài hợp đồng.

**Yêu cầu:**

1. Loại bỏ `read_file(path)` và `fetch_url(url)` khỏi bề mặt tool production.
2. Khai báo inputSchema cho `documentId` và `policyId` với format/độ dài hẹp, `additionalProperties: false`.
3. Áp validation thực tế ở server; không tin việc model hay MCP Client đã kiểm schema.
4. Tạo `VerifiedCaller` từ nguồn xác thực/host trust; kiểm quyền tài liệu và tenant trước I/O.
5. Tạo thư mục dữ liệu read-only do server quản lý; ánh xạ ID sang file, chuẩn hóa và kiểm path thực.
6. Kiểm symlink, giới hạn kích thước file và xem xét race condition/OS isolation.
7. Với HTTP upstream, cố định `https`, host/path base, disable redirects, đặt timeout và giới hạn response bytes.
8. Áp network egress policy, không cho service kết nối metadata/loopback/mạng quản trị ngoài yêu cầu.
9. Không cho parser/renderers tự tải remote assets không được phép.
10. Lọc secrets/PII khỏi tool result, log và serialized model request.
11. Kiểm resource URI và prompt arguments qua cùng service policy, tránh bypass ngoài `tools/call`.
12. Chạy test P1–P11, S1–S12 và A1–A10 bằng tài liệu và mạng giả lập.
13. Dùng MCP Client thật và `ChatClient` xác minh lỗi được trả đúng, không tạo “kết quả thành công” khi policy từ chối.
14. Viết runbook khi có lỗi: phân biệt `INVALID_INPUT`, `ACCESS_DENIED`, `RESOURCE_UNAVAILABLE` và `UPSTREAM_UNAVAILABLE` mà không lộ đích nội bộ.

**Tiêu chí hoàn thành:** model chỉ lựa chọn ID nghiệp vụ; caller không thể thoát khỏi file root, điều hướng network tới đích cấm hoặc gửi credential tới URL tùy ý; quyền tài liệu được kiểm mỗi invocation; mọi lối tool/resource/prompt có policy nhất quán; lỗi và logs không rò bí mật; tests đo được **không có I/O bị cấm**.

## 17. Câu hỏi tự kiểm tra

**1.** Nếu `@ToolParam` khai báo `path` là String, điều đó đủ chống path traversal chưa?  
Không. Nó chỉ mô tả kiểu/contract; service còn phải dùng ID hẹp, kiểm đường dẫn và filesystem policy.

**2.** Chỉ gọi `normalize()` rồi `startsWith(root)` đã chặn mọi symlink race chưa?  
Chưa. Cần kiểm đường dẫn thực và bảo vệ khỏi TOCTOU bằng quyền OS, sandbox hoặc thao tác file an toàn hơn.

**3.** Nếu model không bao giờ được thấy tool `read_file`, caller có thể gọi nó không?  
Nếu MCP Server vẫn công bố/cho phép thực thi, client khác có thể gọi trực tiếp. Bảo mật phải ở server.

**4.** Vì sao `host.contains("trusted")` không phải allowlist SSRF an toàn?  
Vì hostname khác có thể chứa cùng chuỗi. Cần parse URI và so khớp host theo cấu trúc/chính sách.

**5.** Kiểm DNS trước khi fetch URL đã bảo đảm tránh DNS rebinding chưa?  
Không. Địa chỉ lúc kết nối có thể khác lần kiểm; cần kiểm connect-time/egress thực tế.

**6.** Nếu HTTP client không trả response body, SSRF có hết nguy hiểm?  
Không. Blind SSRF vẫn tạo request tới đích cấm và có thể gây tác động.

**7.** URL thuộc allowlist nhưng redirect sang host khác có an toàn?  
Không mặc nhiên. Cần disable redirect hoặc kiểm lại mọi hop và credential.

**8.** `resources/read` chỉ đọc URI theo MCP, có cần chống path traversal/SSRF không?  
Có nếu handler chuyển URI thành file path hoặc HTTP fetch. Phải map URI sang nguồn được phép.

**9.** Một JWT hợp lệ với scope đọc tài liệu có cho phép đọc mọi file server?  
Không. Scope còn phải kết hợp tenant/object ACL và danh mục tài liệu được cấp quyền.

**10.** Khi một file hợp lệ chứa token, có thể đưa nguyên văn vào `ChatClient` không?  
Không. Phải áp data minimization và chính sách model destination, lọc bí mật trước khi gửi.

**11.** Tại sao `readNBytes(MAX+1)` hữu ích?  
Nó cho phép phát hiện response vượt mức định trước mà không cần đọc không giới hạn.

**12.** Khi tool ghi timeout, vì sao không được retry ngay?  
Vì server có thể đã commit thao tác; cần idempotency/kiểm trạng thái để tránh lặp.

## Ghi nhớ

Trong Spring AI MCP, **arguments do model hoặc client cung cấp là dữ liệu không tin cậy**, dù request đi qua `ChatClient`, JSON Schema hay kết nối đã xác thực. Phòng path traversal tốt nhất bằng **ID nghiệp vụ, root cố định, kiểm path thực, kiểm ACL và sandbox**, đồng thời lưu ý symlink và TOCTOU. Phòng SSRF tốt nhất bằng **server-owned destinations**, URL allowlist, kiểm scheme/host/IP/DNS ở thời điểm kết nối, kiểm redirects và network egress policy. Không cấp cho tool quyền shell/network/filesystem rộng hơn nhu cầu; giảm dữ liệu trả model và bảo vệ lỗi/log. **Kiểm thử phải chứng minh thao tác I/O trái phép không xảy ra**, chứ không chỉ câu trả lời cuối cùng có vẻ an toàn.

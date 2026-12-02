# Oversized input fuzzing: Kiểm thử giới hạn kích thước để ngăn parser abuse và injection qua dữ liệu quá lớn

## 1. Oversized input fuzzing là gì?

Một trường nhập có thể hợp lệ về ký tự nhưng **không hợp lệ về kích thước**. Ví dụ, API chỉ cần một mã đơn hàng dài vài chục ký tự nhưng lại nhận một chuỗi hàng chục nghìn ký tự; một document parser nhận cấu trúc lồng nhau quá sâu; hoặc một file nén nhỏ giải nén thành lượng dữ liệu vượt ngân sách bộ nhớ.

**Oversized input fuzzing** là kỹ thuật tạo và kiểm thử có hệ thống các giá trị vượt, tiệm cận hoặc tương tác với **giới hạn về kích thước, độ sâu, số lượng và chi phí xử lý**, để tìm ra các điểm mà ứng dụng, parser hoặc hạ tầng:
- Chấp nhận dữ liệu ngoài hợp đồng.
- Xử lý chậm bất thường, dùng quá nhiều RAM/CPU.
- Trả lỗi không nhất quán hoặc làm lộ chi tiết nội bộ.
- Đứt kết nối, crash, treo worker hoặc cạn connection pool.
- Cắt ngắn dữ liệu ngầm, làm sai identity/authorization.
- Vô tình chuyển dữ liệu qua các parser contexts khác nhau.
- Bỏ qua những bước kiểm tra vì dữ liệu bị phân mảnh, nén, mã hóa hay chuyển qua queue.

Trong bài này, `fuzzing` là **kiểm thử bảo mật được ủy quyền trên mục tiêu và ngân sách đã xác định**, không phải tạo yêu cầu vô hạn để đánh sập hệ thống. Các ví dụ ưu tiên unit tests, test fixtures nhỏ và môi trường cô lập. **Không dùng production hoặc dịch vụ của bên thứ ba làm mục tiêu thử tải nếu chưa có phạm vi và quyền rõ ràng.**

Bài thuộc chương **Fuzzing** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection, cùng tham số hóa, output encoding và các biện pháp phòng vệ theo ngữ cảnh. Oversized input fuzzing giúp kiểm chứng **độ bền của các ranh giới ấy trước dữ liệu rất lớn**, nhưng không thay prepared statements, variable binding, authorization hoặc output encoding.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **bytes, code points, grapheme clusters, số phần tử, độ sâu, số tokens và chi phí tính toán**.
2. Xác định giới hạn kích thước tại **edge/proxy, HTTP parser, application decoder, schema validation, business logic, database và downstream**.
3. Thiết kế các ca ở ngưỡng `N-1`, `N` và `N+1` với kết quả mong đợi rõ.
4. Test dữ liệu bị nén, chia chunks, mã hóa Unicode hoặc có cấu trúc lồng sâu mà không tạo uncontrolled resource exhaustion.
5. Kiểm tra `413`, `400`, `422`, `429` và `5xx` theo error contract; tránh kết luận dựa trên status duy nhất.
6. Dùng property-based testing và mutation có giới hạn để sinh các biến thể input.
7. Viết các test Python/Go/JavaScript minh họa cho limit enforcement.
8. Quan sát latency, peak memory, CPU, request size và log volume theo quy tắc không lưu secrets/raw payload.
9. Phân biệt **injection prevention** và **availability control**, đặc biệt khi dữ liệu rất dài đã được parameterize.
10. Xây corpus hồi quy tối thiểu và runbook xử lý khi một oversized-input test thất bại.

## 2. Threat model: vì sao kích thước dữ liệu liên quan đến injection?

Injection là lỗi **data bị diễn giải thành syntax hoặc instruction**, không phải “một input dài luôn là injection”. Tuy vậy input lớn làm lộ những đường xử lý và giới hạn khác nhau:

- Một hệ thống có thể dùng **sanitizer hay regex quá tốn tài nguyên** trước khi đến prepared query.
- Parser có thể bị buộc xử lý các cấu trúc lồng nhau sâu, nhiều entities/attributes hoặc biểu thức phức tạp.
- Framework có thể **truncate** dữ liệu rồi downstream diễn giải chuỗi khác với chuỗi đã được validate.
- Một lớp chỉ kiểm tra **Content-Length** nhưng bỏ qua decoded/decompressed size.
- Một user-supplied SQL/NoSQL/GraphQL filter lớn có thể tiêu thụ tài nguyên dù không thoát được parameter boundary.
- Dữ liệu đi qua queue/cache/file có thể không còn bị áp giới hạn tại ingress ban đầu.
- Prompt hoặc tài liệu retrieval rất dài có thể lấn át context budget, tăng chi phí và ảnh hưởng chính sách sử dụng tools, dù độ dài một mình không chứng minh prompt injection.

**Mục tiêu fuzzing:** kiểm tra cả **khả năng từ chối có kiểm soát** và **việc không vượt ranh giới syntax/quyền** khi các kích thước khác nhau bị thử sát ngưỡng.

### 2.1. Oversized input khác với payload injection

Một chuỗi gồm 500 ký tự `A` có thể vượt limit của trường 200 ký tự mà **không có ký tự injection nào**. Trái lại, một câu SQL string ngắn được nối không an toàn cũng có thể tạo injection.

Fuzzing kích thước chỉ phát hiện một lớp vấn đề. Test suite phải giữ các kiểm tra riêng cho parameterization, output encoding, tenant authorization và parser policy.

### 2.2. Không đánh đồng lỗi với khai thác thành công

Một `500` khi input vượt giới hạn là **tín hiệu cần điều tra**, nhưng chưa đủ kết luận data exposure hay code execution. Một `413` là tín hiệu boundary có thể hoạt động đúng, nhưng nếu proxy đã đọc toàn bộ 100 MB vào RAM trước khi trả 413 thì availability control chưa tốt.

**Pass/fail cần dựa trên cả semantics, tài nguyên, side effects và ranh giới lớp**, không chỉ HTTP status.

## 3. Kích thước của input có nhiều đơn vị

| Đơn vị | Đo cái gì? | Điểm dễ sai |
| --- | --- | --- |
| Bytes trên wire | Dung lượng dữ liệu truyền qua network | Compression và transfer encoding ảnh hưởng |
| Decoded body bytes | Dung lượng sau content decoding/decompression | Có thể lớn hơn wire bytes nhiều lần |
| Unicode code points | Số ký tự scalar/đơn vị Unicode có ý nghĩa lập trình | Khác UTF-8 bytes |
| UTF-16 code units | Số đơn vị mà một số runtime dùng cho `length` | Emoji ngoài BMP có thể tính là 2 |
| Grapheme clusters | Các ký tự người dùng nhìn thấy | Một ký tự hiển thị có nhiều code points |
| Number of fields | Số field/parameter trong request | 1 field nhỏ không giống 10.000 fields |
| Nesting depth | Độ sâu JSON/XML/AST | Parser recursion/stack risk |
| List/map length | Số phần tử trong array/object | DB `IN` hoặc batch processing cost |
| Identifier length | Độ dài token/path/field/name | Có thể bị truncate/collision |
| Token count | Số tokens của tokenizer/LLM | Không tỷ lệ tuyến tính với ký tự |
| Expanded size | Bytes/items sau giải nén hoặc expand | Decompression/entity/resource amplification |
| Query complexity | Cost/depth của GraphQL/SQL/regex | Request nhỏ vẫn có thể tốn tài nguyên |

**Một giới hạn `maxLength=200` không có ý nghĩa đầy đủ nếu không nói rõ đang giới hạn bytes, code points, grapheme clusters hay business units.**

### 3.1. Unicode: ký tự nhìn thấy không tương đương bytes

Ví dụ:

```python
text = "Aé😀"
print(len(text))                 # 3 Python code points
print(len(text.encode("utf-8"))) # 7 UTF-8 bytes
```

Trong JavaScript, `"😀".length` thường là `2` vì UTF-16 code units, còn `Array.from("😀").length` là `1` code point; số grapheme clusters có thể khác cả hai.

Nếu gateway giới hạn **body bytes** trong khi schema giới hạn **code points**, có thể cần **hai kiểm tra độc lập**, không lấy cái này suy ra cái kia.

### 3.2. Combining marks và normalization

Các ký tự có dấu có thể biểu diễn bằng một code point được ghép sẵn hoặc nhiều code points kết hợp. Nếu domain yêu cầu Unicode normalization:
1. Xác định chuẩn (ví dụ NFC).
2. Áp ở boundary được chỉ định.
3. Kiểm tra lại length/identity theo **canonical representation được sử dụng**.
4. Giữ giới hạn bytes khi serialize.
5. Không normalize sau authorization theo cách thay resource identity mà không kiểm chứng.

**Input length fuzzing cần có các biến thể Unicode hợp lệ**, không chỉ `"A" * N`.

## 4. Các giới hạn nên có từ gateway đến sink

```mermaid
flowchart TD
    A["Client/request bytes"] --> B["Edge: header/body size + deadline"]
    B --> C["Transport decoder: bounded streaming"]
    C --> D["Decompress/parse: ratio, bytes, depth/count"]
    D --> E["Schema: type/range/length/arrays"]
    E --> F["Business: authz + bounded operations"]
    F --> G{"Sink"}
    G -->|"SQL/NoSQL"| H["Bind values + query/time/result limits"]
    G -->|"File/OS process"| I["Safe API + path/options + budgets"]
    G -->|"XML/HTML/template"| J["Writer/binding + output limits"]
    G -->|"AI/tool"| K["Context/token/tool budgets + approvals"]
    L["Metrics/logs: safe metadata, no payload"] --- D
    L --- E
    L --- G
```

### 4.1. Mỗi lớp có đơn vị và trách nhiệm riêng

- **Edge/CDN:** giới hạn body/header size và tổng connection/concurrent requests.
- **Proxy/gateway:** max request body, buffer, timeout, request rate và client abort.
- **Application transport parser:** bound read và content decoding.
- **JSON/XML/form/multipart parser:** limits đối với fields, depth, nesting, entities/parts.
- **Schema/domain:** max length, max arrays, max values/counts, id format.
- **DB/queue/files:** query execution budget, payload bytes, rows, batch size.
- **Output renderer:** HTML/XML/PDF/export size và streaming limits.
- **External tools/LLMs:** context budget, token cost, calls, file sizes và wall-time.

Không một config flag nào ở gateway bảo vệ tất cả các lớp. Một request nhỏ có thể làm downstream **giải nén, expand hoặc truy vấn ra kết quả rất lớn**.

### 4.2. Phòng vệ quan trọng: kiểm tra càng sớm càng tốt

Một ứng dụng nhận 50 MB rồi parse JSON hoàn chỉnh, sau đó mới thấy schema yêu cầu string 200 ký tự: lệnh reject cuối cùng **không khôi phục CPU/RAM đã sử dụng**.

Thứ tự tốt:
1. Giới hạn truyền tải ở edge.
2. Bound streaming read trong application.
3. Bound decompression / decoder.
4. Parse với limits.
5. Schema & semantic validation.
6. Chỉ sau đó thực hiện side effects.

Trong một số framework, body parser đã buffer dữ liệu trước khi route handler chạy; vì vậy **validation ở controller không thay body-size limit ở parser/gateway**.

## 5. Thiết kế fuzzing có phạm vi và ngân sách rõ

Một test plan cần xác định:

| Thành phần | Nội dung cần ghi |
| --- | --- |
| Authorized target | Local unit, ephemeral test container hoặc staging được cho phép |
| Boundary | Route/operation/parser/file format cụ thể |
| Baseline | Kích thước và latency hợp lệ thông thường |
| Limit | N, unit, lớp chịu trách nhiệm |
| Test inputs | `N-1`, `N`, `N+1`, một vài multiples có kiểm soát |
| Expected result | Accepted/rejected, status/code, side effects |
| Resource guard | Max generated bytes, requests, concurrency, timeout |
| Observability | Error codes, response shape, peak memory, CPU, latency |
| Reset | Database fixtures, cleanup, deterministic seeds |
| Stop condition | Crash, timeout, budget reached, unexpected side effects |

### 5.1. Không cần tạo input cỡ gigabytes

Nếu trường business cho tối đa **256 UTF-8 bytes**, các tests 255/256/257 bytes đã kiểm tra boundary. Thêm một ca 1.024 bytes có thể kiểm tra guard rõ, nhưng gửi 1 GB thường không thêm nhiều giá trị cho unit test và có thể gây hại cho runner.

Nếu cần load/performance test riêng, phải có **môi trường cô lập, mức tải được phê duyệt và cách đo resource rõ**. Bài này không yêu cầu tạo denial-of-service traffic.

### 5.2. Tách functional fuzz và performance fuzz

**Functional boundary fuzz:** Input nhỏ sát limit, kiểm tra accepted/rejected và invariants. Phù hợp CI.

**Performance/resource fuzz:** Đo p95/p99 latency, memory, allocations, queue length khi input/structure tăng trong **budget nhỏ**. Phù hợp test environment, thường là lịch kiểm thử riêng.

**Stress/soak testing:** Kiểm thử tải dài hoặc cao. Không coi đây là phần mặc định của injection fuzzing; cần quy trình riêng.

## 6. Boundary-value matrix: `N-1`, `N`, `N+1`

Với trường `display_name` giới hạn 128 **Unicode code points**:

| Input | Số code points | Kỳ vọng |
| --- | --- | --- |
| Empty string | 0 | Theo business contract (reject nếu required) |
| `"A" * 1` | 1 | Accept nếu min length ≤ 1 |
| `"A" * 127` | 127 | Accept |
| `"A" * 128` | 128 | Accept |
| `"A" * 129` | 129 | Reject |
| 128 emoji | 128 | Accept nếu Unicode hợp lệ |
| 129 emoji | 129 | Reject |
| Combining marks | Tùy normalization | Validate theo representation đã chọn |
| Null/array/object | Không phải string | Reject type |
| 128 code points nhưng > byte budget | Tùy UTF-8 | Áp thêm body/field bytes budget |

Nếu **128 là max bytes** thay vì code points, bảng phải được viết lại theo `len(value.encode("utf-8"))` hoặc encoder của runtime. Đừng đổi đơn vị trong code mà không sửa API contract.

### 6.1. Có tính ký tự xuống dòng và control chars không?

Business field có thể cấm CR/LF, NUL, invalid XML chars hoặc Unicode categories cụ thể. Đây là **semantic validation riêng**. Fuzzing length cần kết hợp vài biến thể với tab/newline, nhưng không lẫn “vượt giới hạn kích thước” với “ký tự không được phép”.

### 6.2. Test case vượt giới hạn phải không tạo side effects

Nếu `POST /customers` nhận name quá dài, ngoài HTTP `400/422`, cần xác minh:
- Không tạo customer.
- Không ghi audit action giả là thành công.
- Không phát message/email ngoài mong đợi.
- Không giữ transaction/DB connection.
- Không ghi raw input vào logs.

**Reject có kiểm soát là một hành vi end-to-end**, không chỉ trả status code.

## 7. HTTP: `Content-Length`, chunked transfer và body limits

Có ba lỗi tư duy thường gặp:

1. Chỉ kiểm tra `Content-Length` mà không giới hạn số bytes **thực đọc**.
2. Chỉ giới hạn số bytes trước khi content decoding, không giới hạn decoded output.
3. Chỉ hạn route body, bỏ qua headers, query string hoặc multipart parts.

### 7.1. Không tin `Content-Length` như một size oracle tuyệt đối

`Content-Length` là một header mà client/proxy có thể xử lý khác nhau tùy transport và framing. Request có thể dùng transfer encodings, stream, hoặc kết thúc bất ngờ. Trường hợp framing mâu thuẫn giữa proxy và backend còn có rủi ro request smuggling.

Cần:
- Dựa vào **HTTP stack đã được bảo trì** để parse framing.
- Giới hạn bytes thực đọc.
- Cấu hình proxy/backend nhất quán.
- Reject ambiguous/malformed framing theo policy.
- Không viết raw HTTP parser riêng để “fuzz cho tiện”.
- Theo dõi ingress behavior qua integration tests được phép.

### 7.2. `413 Content Too Large` không phải quy tắc cho mọi oversized input

Nếu raw HTTP body quá giới hạn, `413` thường phù hợp. Nhưng:
- Một string field hợp lệ về body size nhưng vượt schema max length có thể là `400` hoặc `422` theo API contract.
- Một GraphQL query vượt complexity budget có thể dùng GraphQL error code/transport semantics riêng.
- Multipart file quá lớn có thể bị giới hạn ở proxy hoặc parser, không nhất thiết application handler thấy request.
- Header quá lớn có thể tạo `431 Request Header Fields Too Large` theo HTTP context.
- URI quá dài có thể gặp `414 URI Too Long`.

Chọn status theo **ranh giới đang reject** và documented error contract. Không cố ép mọi `N+1` thành 413.

### 7.3. Chỉ trả lỗi sau khi đã tiêu thụ toàn bộ body?

Không nên bắt buộc đọc body vô hạn rồi mới trả lỗi. Hạ tầng có thể chấm dứt việc đọc và đóng connection đúng protocol sau khi phát hiện vượt giới hạn. Cần test:
- Response và connection lifecycle.
- Backend không tiếp tục xử lý request vượt limit.
- Resource cleanup.
- Không vô tình tái sử dụng phần body chưa đọc làm request tiếp theo.

## 8. Headers, URI và query parameter count

Fuzzing chỉ nhắm JSON body sẽ bỏ sót:
- Một header value cực dài.
- Rất nhiều headers nhỏ.
- Nhiều cookies.
- Một query string cực dài.
- Rất nhiều query parameters.
- Một key repeated nhiều lần.
- Deeply bracketed form/query parameter syntax.
- Một route path segment rất dài.
- Trường `filename` trong `Content-Disposition`.

### 8.1. Header limits

Đặt upper bounds theo:
- Tổng header bytes.
- Từng header field bytes (khi stack hỗ trợ).
- Số headers.
- Cookie size và count.

Không dùng regex tự viết để parse HTTP headers. Những giá trị header do người dùng điều khiển phải được xử lý bởi HTTP stack; không phản chiếu raw values trong error responses/logs.

### 8.2. Duplicate query parameters

Ví dụ:

```text
?limit=10&limit=20
```

Các frameworks có thể lấy first, last hoặc array. Fuzzing phải xác minh **semantics đã định** và không để tầng validation thấy `10` nhưng tầng DB query builder lại dùng `20`.

Với sensitive options (tenant, role, redirect URL, path), có thể cần **reject duplicates**. Đây là vấn đề parser differential và policy, không chỉ bytes.

### 8.3. Limits không thay request smuggling defenses

Một proxy đặt body limit không tự ngăn parsing ambiguity giữa frontend/backend. Hãy giữ HTTP/1.1–HTTP/2/3 translation và framing ở stack có chuẩn bảo mật, kiểm thử tích hợp qua proxy chain, không khuyến khích gửi request smuggling traffic tới bên ngoài phạm vi.

## 9. JSON: array length, object members và nesting depth

Một JSON document có thể nhỏ nhưng có:
- Nesting rất sâu.
- Nhiều arrays/objects.
- Nhiều duplicate keys.
- Rất nhiều number literals.
- Dài bất thường ở tên key.
- Repeated structures làm parser và validator tốn CPU.

Ví dụ một schema chỉ cho phép:

```json
{
  "items": [
    {"sku": "SKU-42", "quantity": 2}
  ]
}
```

Nên có giới hạn:
- Max raw JSON bytes.
- Max decoded bytes nếu body compressed.
- Max items (ví dụ 100).
- Max key/value lengths.
- Max nesting depth (nếu parser cho config).
- Max cumulative nodes/members.
- Max total work/processing time.
- Reject unknown fields nếu protocol cần strictness.

### 9.1. Validation sau parse không bảo vệ giai đoạn parse

Giả sử gọi `json.loads` với input nhiều megabytes và depth lớn rồi mới kiểm tra schema. Lúc ấy parser đã làm việc.

**Cần hai lớp:**
1. Bound bytes và parser complexity **trước/trong parsing**.
2. Validate parsed structure/domain **sau parse**.

### 9.2. Duplicate keys

Nhiều JSON parsers chấp nhận duplicate object keys và giữ giá trị sau cùng. Nếu gateway và application xử lý khác nhau, attacker-controlled input có thể được kiểm tra bằng một semantics và thực thi bằng semantics khác.

Test đúng parser library/version; khi identity/security-critical fields xuất hiện nhiều lần, ưu tiên **reject duplicates** nếu contract không có lý do khác. Không coi một size limit sẽ tự sửa duplicate-key ambiguity.

## 10. XML, XPath và expansion budgets

XML oversized fuzzing cần phân biệt:
- Tổng document bytes.
- Độ sâu elements.
- Số lượng attributes.
- Attribute value lengths.
- Số elements/nodes.
- CDATA/text section lengths.
- Entity expansion/DTD policy.
- XInclude/schema resource loading (nếu được phép).
- XPath/XQuery expression hoặc result size.

### 10.1. XXE/entity expansion là parser configuration issue

Nếu không cần DTD, tắt DTD/external entity processing theo thư viện. Đặt giới hạn bytes/depth/expansion cho parser. Việc chặn XML text dài không thay việc disable external resources.

Một XML document vài kilobytes có thể tạo expansion lớn nếu parser cho phép những features không phù hợp. **Không thử external entity payloads chứa file/URL trong môi trường không được cấp quyền**; dùng controlled parser tests và test policy configurations.

### 10.2. XPath variable binding vẫn cần

Một XPath expression dài có thể gây CPU cost, nhưng không thay quy tắc:
- Fixed trusted XPath source.
- User data qua XPath variables.
- Restricted dynamic selectors.
- Bounded nodes/results/time.

Một XML encoder không làm chuỗi user trở thành safe XPath expression, và việc cắt một expression còn N ký tự không biến dynamic XPath concatenation thành an toàn.

## 11. Form, multipart và file uploads

Multipart forms có nhiều bề mặt:
- Số parts.
- Total body bytes.
- Từng file bytes.
- Field-name bytes.
- Filename metadata length.
- Phần text rất dài.
- Multipart boundary length/số fragments.
- File type detection sau upload.
- Zip/office package bên trong file.
- Số lượng files và concurrency.

### 11.1. Limit từng lớp

Ví dụ policy minh họa:

| Phạm vi | Giới hạn minh họa | Mục đích |
| --- | --- | --- |
| Total upload request | 8 MiB | Hạn network/buffer |
| Single file | 6 MiB | Hạn file processing |
| File count | 3 | Hạn object creation |
| Ordinary text field | 2 KiB | Hạn validation cost |
| Parts count | 12 | Hạn multipart parser state |
| Filename length | 255 bytes | Hạn filesystem/storage metadata |
| Extracted archive bytes | 24 MiB | Hạn expansion nếu xử lý archive |
| Archive entries count | 100 | Hạn per-entry processing |

Các số này **chỉ để minh họa**; tổ chức phải lựa chọn theo workload và SLO. MiB = 1.048.576 bytes.

### 11.2. Không tin filename là đường dẫn đã được phê duyệt

Fuzzing filename length không thay path traversal controls:
- Chỉ dùng safe generated storage key.
- Không nối filename raw vào filesystem path.
- Kiểm tra extension/MIME theo policy.
- Reject path separators, traversal semantics nếu filename được dùng trong context cần hạn chế.
- Tránh symlink/file overwrite.
- Giới hạn decompress/extract operations.

### 11.3. Streaming uploads thay vì buffer toàn bộ

Nếu file được truyền qua streaming API, application có thể:
- Đếm bytes theo từng chunk.
- Hủy và cleanup khi vượt limit.
- Ghi vào temporary location có quota.
- Chỉ commit file/DB record sau khi validation pass.
- Không giữ request lớn trong memory.
- Cập nhật progress/metrics an toàn.

**Streaming là chiến lược kiểm soát tài nguyên, không phải kiểm soát authorization tự động**.

## 12. Compression và data amplification

Một request body được nén có thể nhỏ trên wire nhưng rất lớn sau giải nén. Tương tự, archive file nhỏ có thể expand thành nhiều files hoặc nhiều gigabytes khi không giới hạn.

Các khái niệm cần test:
- Compressed input bytes.
- Decompressed output bytes.
- Compression ratio.
- Số entries/parts.
- Tổng giải nén tích lũy.
- Độ sâu nested archives.
- Kích thước từng entry.
- CPU/time budget.
- Disk quota, inode/file-count quota.

### 12.1. Ratio limit không đủ

Một file nhỏ nén rất tốt có thể có ratio cao nhưng output vẫn nhỏ; một archive có ratio vừa phải vẫn có thể lớn quá budget. Vì vậy dùng **absolute expanded-byte limit**, cộng thêm **ratio/cost policy nếu có lý do**, chứ không chỉ ratio.

### 12.2. Đừng giải nén hoàn toàn trước khi kiểm tra

Không an toàn về tài nguyên:

```python
# KHÔNG NÊN trên input untrusted không giới hạn:
# expanded = gzip.decompress(untrusted_compressed_body)
# if len(expanded) > MAX_EXPANDED:
#     reject()
```

Vì `gzip.decompress` có thể đã cấp phát dữ liệu rất lớn trước khi tới lệnh `len`. Với input không tin cậy, chọn **incremental decompression có giới hạn output**, quota và cancellation. Thư viện có thể có API max output size hoặc stream readers; phải kiểm tra semantics/runtime thực tế.

### 12.3. Đầu vào lồng nhiều lớp

Ví dụ JSON chứa base64 compressed field hoặc ZIP chứa XML/CSV khác có thể trải qua nhiều bước expansion. Đặt **budget tích lũy** qua toàn pipeline, không “reset limit” ở mỗi nested layer rồi cho phép tổng tài nguyên tăng theo cấp số nhân.

## 13. Regex, ReDoS và chi phí tính toán siêu tuyến tính

Một regex có những nhóm lặp lồng nhau hoặc backtracking paths bất lợi có thể khiến một input dài vừa phải gây thời gian xử lý rất lớn. Đây là **regular expression denial of service (ReDoS)**, không phải SQL injection, nhưng thường xảy ra ở **input sanitizer/validator** trước khi query được parameterized.

**Oversized input fuzzing cần đo thời gian** khi length tăng, không chỉ kết quả match/non-match.

### 13.1. Test tăng trưởng theo bậc thang có ngưỡng dừng

Ví dụ kế hoạch:
- Test string sizes 16, 32, 64, 128, 256 ở unit/local benchmark.
- Dừng nếu một case vượt deadline hoặc runner resource threshold.
- Ghi duration theo size trong môi trường cô lập.
- Chỉ dùng patterns/strings của ứng dụng mình và đã được review.
- Không tự nhân kích thước cho đến khi process treo.

Nếu latency tăng bất thường, review regex design và engine backtracking characteristics. Ưu tiên:
- Validation bằng parser hoặc simple checks.
- Regex không có catastrophic backtracking.
- Input length caps trước regex.
- Timeout/engine restrictions khi được hỗ trợ.
- Property/performance regression tests.

### 13.2. Input length cap không thay safe regex

Một cap 4.096 ký tự có thể vẫn quá lớn cho regex pathological. **Cần sửa expression hoặc chọn linear-time engine nếu phù hợp**, thay vì chỉ tăng CPU budget hoặc cắt thêm ký tự.

## 14. SQL, ORM và NoSQL: query đã parameterize vẫn có thể đắt

Một giá trị rất dài được đưa qua prepared statements **không thể trở thành SQL syntax ở vị trí value**, nhưng có thể:
- Làm DB phải so sánh/sort chuỗi lớn.
- Tạo search pattern quá rộng.
- Tăng allocations cho query parameters.
- Gây full scans nếu search semantics không được giới hạn.
- Yêu cầu quá nhiều IDs trong `IN`.
- Tạo query result lớn.
- Tiêu tốn DB connections khi concurrency cao.

### 14.1. Bound values và resource budgets là hai lớp

Ví dụ:

```python
def find_orders(conn, customer_name, verified_tenant_id):
    if type(customer_name) is not str:
        raise TypeError("customer_name must be text")
    if len(customer_name) > 120:
        raise ValueError("customer_name too long")

    return conn.execute(
        """
        SELECT id, status
        FROM orders
        WHERE tenant_id = ?
          AND customer_name = ?
        LIMIT 100
        """,
        (verified_tenant_id, customer_name),
    ).fetchall()
```

Cần bổ sung ở production:
- Tenant authorization.
- DB statement timeout.
- Query/index review.
- Connection pool controls.
- Result/page budget.
- Rate/concurrency quota.
- Không log bind values nhạy cảm.

**Length validation không thay parameterization. Parameterization không thay length validation hoặc resource limits.**

### 14.2. `LIKE` và pattern semantics

`LIKE ?` với bound value chứa `%` hoặc `_` vẫn có wildcard behavior theo SQL dialect. Nếu endpoint yêu cầu literal search, cần escape **LIKE pattern metacharacters** và vẫn bind parameter. Fuzzing nên kiểm tra oversized literal patterns, wildcards, escaping và index behavior trong một budget an toàn.

### 14.3. Dynamic SQL structure

Sort field, table name, operator và identifiers thường không bind như SQL values. Khi fuzzing oversized `sortBy`:
- Reject ngoài business allowlist.
- Không đưa raw field name vào SQL source.
- Không dùng “sanitize identifier” để chấp nhận arbitrary names.
- Test không tạo query nếu `sortBy` sai.
- Log stable reason code, không raw sort string.

### 14.4. NoSQL filter structure và array counts

Trong NoSQL:
- Field/operator names phải do code quyết định.
- Dữ liệu JSON từ client không được forward toàn bộ làm query filter.
- Validate types/nesting/array size.
- Giới hạn match/result count và query time.
- Không để một filter object rất lớn biến thành arbitrary operators.

Một input lớn chỉ là một kích thước rủi ro; **operator injection có thể xảy ra với JSON rất nhỏ**.

## 15. OS process, LDAP, XPath, template và AI contexts

| Context | Khi input lớn cần kiểm thử | Biện pháp gốc không được bỏ |
| --- | --- | --- |
| OS command | Argument/environment length, process timeout | Fixed executable, `argv` array, option policy |
| LDAP | Filter length, result count, time limit | Filter/DN escaping hoặc structured API đúng context |
| XPath/XQuery | Expression cost, XML size, node/result count | Fixed expressions, variable binding |
| Template | Template source/content size, render loops | Trusted templates, variables, output encoding |
| HTML/XML | DOM nodes, depth, escaped expansion | DOM/text/XML writer, parser limits |
| CSV/spreadsheet | Field length, rows/columns, formula semantics | Safe CSV serialization, spreadsheet formula policy |
| GraphQL | Query depth/complexity, variables/list sizes | Parser budgets, authorization, resolver limits |
| AI/prompt | Tokens, retrieved docs, tool results/context use | Trust boundaries, tool policy, permissions |

### 15.1. OS argument length không là shell safety

Một argv array giúp tránh shell parsing nhưng hệ điều hành/CLI có giới hạn argument/environment sizes; oversized args có thể gây lỗi runtime. Fuzzing kiểm tra hệ thống:
- Reject input theo domain trước invocation.
- Không tạo shell fallback khi direct argv bị lỗi.
- Không chạy chương trình với option do user chọn.
- Timeout/cleanup process.
- Không gửi raw exception path/args ra public response.

### 15.2. LDAP, XPath và template cost

Ngay cả khi:
- LDAP filter đã escaped đúng.
- XPath variables được bind.
- Template variables không được compile làm template source.

… truy vấn/render vẫn có thể tiêu tốn tài nguyên nếu value hoặc result set quá lớn. Đặt size/count/depth/time budgets tại **processor thực thi**.

### 15.3. LLM/token budgets

Một prompt vài kilobytes có thể thành số tokens khác nhau tùy tokenizer/model. Với AI workflows, cần:
- Max input/document bytes.
- Token budget ở model call.
- Limits cho retrieved context chunks.
- Max tool-call count, tool result size.
- Timeout/cost quota.
- Không để untrusted content thay chính sách tool.
- Clear truncation/error policy để không bỏ mất instruction hệ thống hoặc thay nghĩa user request.

**Cắt token đơn giản không chống prompt injection.** Content ngắn vẫn có thể chứa chỉ dẫn không đáng tin; phải áp instruction hierarchy và tool authorization riêng.

## 16. Bộ sinh input có giới hạn: không cần dữ liệu khổng lồ

Một fuzzer có thể được cấu hình **max generated bytes** và **max test cases**, giúp CI chạy nhanh và dễ tái hiện.

Ví dụ một corpus text nhỏ:

```python
def boundary_strings(max_chars: int):
    if max_chars < 2 or max_chars > 10_000:
        raise ValueError("Unsupported test boundary")

    cases = {
        "empty": "",
        "n_minus_one": "A" * (max_chars - 1),
        "n": "A" * max_chars,
        "n_plus_one": "A" * (max_chars + 1),
        "unicode_n": "😀" * max_chars,
        "unicode_n_plus_one": "😀" * (max_chars + 1),
        "line_breaks": ("A\n" * max_chars)[:max_chars + 1],
        "ampersands": "&" * (max_chars + 1),
    }

    return cases
```

**Đây là generator cho unit tests**, không gửi requests. `unicode_n` có nhiều UTF-8 bytes hơn ASCII ở cùng số code points. Nếu mục tiêu là max bytes, cần tạo dữ liệu và đo bằng `len(value.encode("utf-8"))`.

### 16.1. Cần biến thể theo **structure**, không chỉ lặp ký tự

| Mutation family | Trường hợp |
| --- | --- |
| Boundary length | `N-1`, `N`, `N+1` |
| Character representation | ASCII, UTF-8 multi-byte, combining marks |
| Type mutation | String → number, null, list, object |
| Collection count | 0, 1, max, max+1 items |
| Nesting | depth 1, max, max+1 |
| Field count | Số JSON keys/form fields |
| Encoding | Percent-encoded, escaped Unicode, base64 theo contract |
| Compression | Small bounded compressed fixture, expanded size |
| Chunking | Cùng bytes chia thành chunk sizes khác nhau |
| Duplicate fields | Repeated query/JSON/form keys |
| Whitespace | CR/LF/tab, leading/trailing spaces theo domain |
| Stateful | Request lần 1 fail, lần 2 hợp lệ; kiểm tra rollback |
| Cross-layer | Edge accepted, app rejected; không có side effect |

### 16.2. Mutation theo scale phải có stop condition

Một fuzzer có thể tăng độ dài theo các mốc ngắn: 16, 32, 64, 128, 256, 512. Không tăng vô hạn theo cấp số nhân nếu tester chưa xác định limit và resource budget.

Nếu phát hiện timeout/crash:
- Dừng campaign.
- Ghi seed, phiên bản, input length/shape và trace ID.
- Chuyển sang minimized reproducer.
- Không tiếp tục “đẩy thử lớn hơn” trên một process đã có dấu hiệu quá tải.

## 17. Python: validation cho field text với hai loại giới hạn

Ví dụ một API có:
- Max 120 Unicode code points.
- Max 256 UTF-8 bytes.
- Không chấp nhận chuỗi rỗng.
- Unicode phải mã hóa UTF-8 hợp lệ.

```python
class InputRejected(ValueError):
    def __init__(self, public_code: str):
        super().__init__(public_code)
        self.public_code = public_code

MAX_LABEL_CODEPOINTS = 120
MAX_LABEL_UTF8_BYTES = 256

def validate_label(value: object) -> str:
    if type(value) is not str:
        raise InputRejected("INVALID_TYPE")

    if len(value) < 1:
        raise InputRejected("REQUIRED_FIELD")

    if len(value) > MAX_LABEL_CODEPOINTS:
        raise InputRejected("FIELD_TOO_LONG")

    try:
        utf8_size = len(value.encode("utf-8", "strict"))
    except UnicodeEncodeError as exc:
        raise InputRejected("INVALID_UNICODE") from exc

    if utf8_size > MAX_LABEL_UTF8_BYTES:
        raise InputRejected("FIELD_TOO_LARGE")

    return value
```

### 17.1. Những giới hạn của ví dụ

- `len(str)` trong Python đếm code points, không đếm grapheme clusters.
- Giá trị có thể có NUL/control chars nếu domain không bổ sung validation; **length check không thay character policy**.
- `encode("utf-8")` tạo một byte sequence trung gian; với max 120 code points ở đây tương đối nhỏ, nhưng với giá trị khổng lồ cần **kiểm tra length trước** như code đã làm.
- Text từ request phải trải qua **body-byte limit trước khi deserialize**, nếu không một JSON payload rất lớn có thể bị buffer/parse trước khi `validate_label` được gọi.
- Nếu business cần Unicode NFC, xác định normalization và validate theo representation đã chọn; đừng tự thay ID và bỏ qua authorization.

### 17.2. Không truncate làm fallback

Đừng tự sửa:

```python
# KHÔNG NÊN với identifier/tên cần bảo toàn:
cleaned = value[:MAX_LABEL_CODEPOINTS]
```

Một giá trị bị cắt có thể trùng với giá trị khác, thay tên tài nguyên, phá chữ ký hoặc gây sai query. Theo hợp đồng, **reject với mã lỗi rõ** thường an toàn và dễ dự đoán hơn việc tự cắt ngầm.

## 18. Python: bound streaming read trước parse

Ví dụ hàm đọc một chuỗi chunks giới hạn tổng bytes, dùng trên **nguồn dữ liệu kiểm thử** hoặc một abstraction streaming:

```python
from collections.abc import Iterable

class PayloadTooLarge(ValueError):
    pass

def collect_bounded(
    chunks: Iterable[bytes],
    limit_bytes: int,
) -> bytes:
    if not 0 <= limit_bytes <= 1_048_576:
        raise ValueError("Unsupported configured limit")

    parts: list[bytes] = []
    total = 0

    for chunk in chunks:
        if type(chunk) is not bytes:
            raise TypeError("Expected bytes chunks")

        if len(chunk) > limit_bytes - total:
            raise PayloadTooLarge("Body exceeds configured byte limit")

        parts.append(chunk)
        total += len(chunk)

    return b"".join(parts)
```

Ví dụ:

```python
assert collect_bounded([b"ab", b"cd"], 4) == b"abcd"

try:
    collect_bounded([b"ab", b"cde"], 4)
except PayloadTooLarge:
    pass
else:
    raise AssertionError("Expected rejection")
```

**Giới hạn quan trọng:** một chunk cực lớn có thể đã được cấp phát/đọc bởi source **trước khi hàm nhận nó**; và hàm gom toàn bộ kết quả hợp limit vào memory. Trong production, phải cấu hình HTTP server/proxy/parser max-body, chunk read bounds và có thể **stream trực tiếp tới sink có quota**. Code mẫu không thay một streaming HTTP stack hoàn chỉnh.

### 18.1. Không dùng raw body string để build logs sau rejection

Khi `PayloadTooLarge` xảy ra, chỉ ghi:
- Request ID.
- Operation/route template.
- Public reason `PAYLOAD_TOO_LARGE`.
- Giới hạn và size bucket được phép công bố nội bộ.
- Trusted source context khi cần.

Không log toàn bộ chunks hay payload prefix có thể chứa token, PII hoặc nội dung tấn công.

## 19. Python: parse JSON có ngân sách và kiểm tra structure

Ngay cả khi chỉ cho body 8 KiB, schema vẫn nên giới hạn depth, field count và list count.

```python
import json

MAX_JSON_BYTES = 8192
MAX_JSON_DEPTH = 8
MAX_JSON_NODES = 256
MAX_JSON_OBJECT_KEYS = 32
MAX_JSON_ARRAY_ITEMS = 100

def validate_json_tree(root: object) -> None:
    stack = [(root, 1)]
    seen_nodes = 0

    while stack:
        value, depth = stack.pop()
        seen_nodes += 1

        if seen_nodes > MAX_JSON_NODES:
            raise InputRejected("TOO_MANY_NODES")
        if depth > MAX_JSON_DEPTH:
            raise InputRejected("TOO_DEEP")

        if type(value) is dict:
            if len(value) > MAX_JSON_OBJECT_KEYS:
                raise InputRejected("TOO_MANY_FIELDS")

            for key, item in value.items():
                if type(key) is not str or len(key) > 100:
                    raise InputRejected("INVALID_FIELD")
                stack.append((item, depth + 1))

        elif type(value) is list:
            if len(value) > MAX_JSON_ARRAY_ITEMS:
                raise InputRejected("TOO_MANY_ITEMS")

            for item in value:
                stack.append((item, depth + 1))

def parse_small_json(raw: bytes) -> object:
    if type(raw) is not bytes:
        raise InputRejected("INVALID_TYPE")
    if len(raw) > MAX_JSON_BYTES:
        raise InputRejected("PAYLOAD_TOO_LARGE")

    try:
        source = raw.decode("utf-8", "strict")
        document = json.loads(source)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        raise InputRejected("INVALID_JSON") from None

    validate_json_tree(document)
    return document
```

**Caveats cần nêu rõ:**
- `validate_json_tree` chạy **sau** `json.loads`; nó không ngăn parser đã phải xử lý depth quá lớn. Muốn giới hạn **trước/trong parse**, chọn streaming/iterative JSON parser có cấu hình depth/token limits.
- `MAX_JSON_BYTES` giới hạn raw body bytes mà hàm nhận, nhưng nếu server đã buffer body lớn thì hạn ở gateway/framework vẫn bắt buộc.
- `json.loads` mặc định có thể chấp nhận duplicate object keys và một số non-standard numeric constants theo runtime/settings. Đối với security-sensitive fields, cần strict parser/options hoặc duplicate-key detection theo contract.
- `validate_json_tree` chỉ giới hạn structure, **chưa phải schema validation** cho từng field, enum, number range và authorization.
- `type(value) is dict/list` chủ đích làm việc với JSON-native structures; không nhận arbitrary user-defined objects.
- Một string dài bên trong JSON vẫn cần giới hạn riêng theo field/domain.

### 19.1. Tại sao không dùng một giới hạn duy nhất?

Một body 8 KiB có thể chứa hàng trăm keys hoặc sâu hàng trăm cấp; parser stack và validator có thể bị ảnh hưởng. Ngược lại, một body chứa một string UTF-8 dài 8 KiB có shape đơn giản nhưng field domain chỉ cho 120 code points.

**Bytes, depth, field count và semantic length là các ngân sách độc lập**, phải test riêng.

## 20. Go: `http.MaxBytesReader` ở HTTP handler

Trong Go `net/http`, `http.MaxBytesReader` giúp giới hạn số bytes mà handler đọc từ request body. Ví dụ REST API nhỏ:

```go
package main

import (
    "encoding/json"
    "errors"
    "io"
    "net/http"
    "unicode/utf8"
)

const maxBodyBytes int64 = 4096

type CreateNote struct {
    Title string `json:"title"`
}

func createNote(w http.ResponseWriter, r *http.Request) {
    if r.Method != http.MethodPost {
        w.Header().Set("Allow", http.MethodPost)
        http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
        return
    }

    r.Body = http.MaxBytesReader(w, r.Body, maxBodyBytes)
    defer r.Body.Close()

    dec := json.NewDecoder(r.Body)
    dec.DisallowUnknownFields()

    var request CreateNote
    err := dec.Decode(&request)

    if err == nil {
        // Bắt buộc EOF: không chấp nhận trailing JSON value.
        var extra any
        if secondErr := dec.Decode(&extra); secondErr != io.EOF {
            err = secondErr
            if err == nil {
                err = errors.New("trailing JSON value")
            }
        }
    }

    if err != nil {
        var maxErr *http.MaxBytesError
        if errors.As(err, &maxErr) {
            http.Error(w, "Payload too large", http.StatusRequestEntityTooLarge)
        } else {
            http.Error(w, "Invalid JSON", http.StatusBadRequest)
        }
        return
    }

    if request.Title == "" ||
        utf8.RuneCountInString(request.Title) > 120 {
        http.Error(w, "Invalid title", http.StatusUnprocessableEntity)
        return
    }

    w.Header().Set("Content-Type", "application/json")
    w.WriteHeader(http.StatusCreated)
    _, _ = w.Write([]byte(`{"ok":true}`))
}
```

**Đây là minh họa handler:** chưa có authn/authz, persistence, error envelope thống nhất, timeouts hoặc business workflow.

### 20.1. Những điều cần test trong Go

- `maxBodyBytes-1`, `maxBodyBytes` và `maxBodyBytes+1` theo **actual body bytes**.
- JSON body hợp lệ nhưng `Title` dài hơn 120 Unicode code points.
- Invalid JSON, trailing JSON values và unknown fields.
- UTF-8 validity/normalization phù hợp contract: `encoding/json` có thể thay thế invalid UTF-8 sequences bằng U+FFFD, nên nếu cần reject raw invalid UTF-8 phải có validation trước parse.
- JSON duplicate field semantics không được tự chặn bởi `DisallowUnknownFields`.
- Proxy/HTTP server limits và request cancellation/connection behavior.
- Client aborts và error cleanup.
- Các giới hạn khác khi content encoding/compression được cho phép.

### 20.2. Không gọi `MaxBytesReader` sau khi body parser đã đọc hết

Middleware/handlers cần áp limits **trước khi đọc toàn bộ body**. Nếu một phần của framework tự buffer trước đó, limit ở handler không còn kiểm soát allocations upstream. Kiểm chứng bằng integration tests qua đúng server stack.

## 21. Node.js/Express: body limit và field schema riêng

Ví dụ:

```javascript
import express from "express";

const app = express();

app.use(express.json({
  limit: "8kb",
  strict: true,
}));

app.post("/api/notes", (req, res) => {
  const body = req.body;

  if (
    !body ||
    typeof body !== "object" ||
    Array.isArray(body) ||
    typeof body.title !== "string"
  ) {
    return res.status(400).json({
      code: "VALIDATION_FAILED",
    });
  }

  if (
    body.title.length < 1 ||
    Array.from(body.title).length > 120
  ) {
    return res.status(422).json({
      code: "FIELD_TOO_LONG_OR_MISSING",
    });
  }

  return res.status(201).json({ ok: true });
});

// Error handler cần ở cuối pipeline.
app.use((err, req, res, next) => {
  if (res.headersSent) return next(err);

  if (err?.type === "entity.too.large") {
    return res.status(413).json({ code: "PAYLOAD_TOO_LARGE" });
  }

  if (err?.type === "entity.parse.failed") {
    return res.status(400).json({ code: "INVALID_JSON" });
  }

  // Unknown parser/runtime error: không trả err.message.
  return res.status(500).json({ code: "INTERNAL_ERROR" });
});
```

**Cần xem xét:**
- `limit: "8kb"` là giới hạn **body parser** theo library/version; không tự giới hạn headers, query string, multipart uploads hoặc mọi content encodings.
- `String.length` của JS tính UTF-16 code units; `Array.from` cho số code points, **không phải grapheme clusters**.
- Nếu dữ liệu cần UTF-8 byte limit, dùng `Buffer.byteLength(title, "utf8")` nhưng phải validation representation và encoding policy.
- Mã trên chưa reject unknown fields/duplicate JSON keys và không có authn/authz.
- `strict: true` giới hạn top-level JSON forms theo parser behavior, nhưng vẫn cần schema checks.
- Không dùng `req.body.title.slice(0,120)` để sửa dữ liệu âm thầm.
- Header/proxy/body framing limits cần test end-to-end.
- Với Express 4/5, kiểm tra error propagation và body-parser version được triển khai thực tế.
- Mọi route khác (form, raw, text, upload) cần size policy riêng.

### 21.1. Đừng chỉ nhìn test 413 để kết luận an toàn

Test 413 không chứng minh:
- Server chưa allocate nhiều memory trước khi reject.
- Decompressed body không vượt limit.
- HTTP slow clients không giữ connection vô hạn.
- File upload parser đã có max parts.
- Request vượt giới hạn không tạo side effects.

Cần resource instrumentation và integration tests.

## 22. Property-based fuzzing với Hypothesis: boundaries có thể kiểm chứng

Thay vì tự viết vài chuỗi cố định, dùng **property-based testing** để sinh nhiều giá trị hợp lệ/ngay sát ngưỡng, trong phạm vi chặt.

Ví dụ cho `validate_label` ở mục 17:

```python
import pytest
from hypothesis import given, settings, strategies as st

ASCII_PRINTABLE = st.characters(
    min_codepoint=0x20,
    max_codepoint=0x7E,
)

@settings(max_examples=80, deadline=None)
@given(
    st.text(
        alphabet=ASCII_PRINTABLE,
        min_size=0,
        max_size=140,
    )
)
def test_ascii_label_boundary(value):
    if 1 <= len(value) <= 120:
        assert validate_label(value) == value
    else:
        with pytest.raises(InputRejected):
            validate_label(value)

@pytest.mark.parametrize("count, expected_code", [
    (63, None),
    (64, None),
    (65, "FIELD_TOO_LARGE"),
    (120, "FIELD_TOO_LARGE"),
    (121, "FIELD_TOO_LONG"),
])
def test_unicode_label_codepoint_and_byte_limits(count, expected_code):
    value = "😀" * count

    if expected_code is None:
        assert validate_label(value) == value
    else:
        with pytest.raises(InputRejected) as error:
            validate_label(value)
        assert error.value.public_code == expected_code
```

**Đọc kỹ:** 64 emoji là 64 code points và đúng 256 UTF-8 bytes nên được chấp nhận; 65 emoji vẫn dưới 120 code points nhưng vượt byte limit; 121 emoji vượt code-point limit trước cả khi kiểm tra bytes. Property test và deterministic examples nên ghi rõ hai chiều đo như mục 23.

### 22.1. Property tests không thay examples ở ngưỡng chính xác

Random generators không bảo đảm luôn sinh đúng `N-1`/`N`/`N+1`. Cần có **deterministic boundary tests** riêng và để property testing khám phá các biến thể.

### 22.2. Không tắt deadline khi đang test performance

`deadline=None` trong ví dụ dùng để tránh flakes của logic-validation cực nhỏ trên CI có thời gian máy biến động; **không phù hợp khi đang cố tìm ReDoS/performance regressions**. Với resource fuzzing, đặt deadline/timeout riêng ở runner/process và stop budget.

## 23. Unit tests: code points và UTF-8 bytes là hai giới hạn

Bộ test dưới đây có giá trị rõ ràng hơn:

```python
import pytest

def test_ascii_max_accepted():
    assert validate_label("A" * 120) == "A" * 120

def test_ascii_n_plus_one_rejected():
    with pytest.raises(InputRejected) as error:
        validate_label("A" * 121)
    assert error.value.public_code == "FIELD_TOO_LONG"

def test_non_ascii_can_exceed_byte_budget():
    # 65 emoji = 65 code points nhưng 260 UTF-8 bytes.
    value = "😀" * 65
    assert len(value) == 65
    assert len(value.encode("utf-8")) == 260

    with pytest.raises(InputRejected) as error:
        validate_label(value)
    assert error.value.public_code == "FIELD_TOO_LARGE"

def test_utf8_byte_boundary():
    # 64 emoji = đúng 256 bytes, chỉ 64 code points.
    value = "😀" * 64
    assert validate_label(value) == value

def test_invalid_unicode_surrogate_rejected():
    with pytest.raises(InputRejected) as error:
        validate_label("\ud800")
    assert error.value.public_code == "INVALID_UNICODE"

def test_no_silent_truncation():
    original = "A" * 121
    with pytest.raises(InputRejected):
        validate_label(original)

    assert len(original) == 121

def test_type_mismatch_rejected():
    for bad in [None, 42, [], {}, False]:
        with pytest.raises(InputRejected):
            validate_label(bad)
```

Cách tổ chức này kiểm tra cụ thể:
- 120 ASCII code points accepted.
- 121 code points rejected.
- 256 UTF-8 bytes accepted.
- 260 UTF-8 bytes rejected.
- Invalid surrogate rejected.
- Không làm thay dữ liệu gốc.
- Không tự convert số/object thành string.

### 23.1. Thử các biểu diễn khác nhau của cùng chuỗi

Có thể bổ sung test NFC/NFD, CRLF vs LF, emoji với combining marks và zero-width joiner. **Đừng đổi đơn vị đo giữa các implementations**: Python, JavaScript, Java và SQL column collations có thể có semantics length khác nhau.

## 24. Unit tests: streaming read và JSON budget

Ví dụ:

```python
import json
import pytest

def test_stream_exact_limit():
    assert collect_bounded([b"A" * 3, b"B" * 5], 8) == (
        b"AAA" + b"BBBBB"
    )

def test_stream_over_limit():
    with pytest.raises(PayloadTooLarge):
        collect_bounded([b"A" * 3, b"B" * 6], 8)

def test_stream_empty_allowed():
    assert collect_bounded([], 8) == b""

def test_json_small_object_passes():
    document = parse_small_json(b'{"name":"Lan","items":[1,2]}')
    assert document["name"] == "Lan"

def test_json_raw_bytes_limit():
    with pytest.raises(InputRejected) as error:
        parse_small_json(b" " * (MAX_JSON_BYTES + 1))
    assert error.value.public_code == "PAYLOAD_TOO_LARGE"

def test_json_deeply_nested_structure_rejected():
    source = ("[" * (MAX_JSON_DEPTH + 1)) + "0" + (
        "]" * (MAX_JSON_DEPTH + 1)
    )

    with pytest.raises(InputRejected):
        parse_small_json(source.encode("utf-8"))

def test_json_too_many_array_items_rejected():
    source = json.dumps(
        list(range(MAX_JSON_ARRAY_ITEMS + 1))
    ).encode("utf-8")

    with pytest.raises(InputRejected) as error:
        parse_small_json(source)
    assert error.value.public_code in {
        "TOO_MANY_ITEMS",
        "TOO_MANY_NODES",
    }
```

Các ca có body vài kilobytes hoặc ít hơn, phù hợp với CI. **Không cần tạo payload hàng gigabytes** để xác minh limit function.

### 24.1. Vì sao `TOO_MANY_NODES` có thể đến trước `TOO_MANY_ITEMS`?

Nếu validator kiểm tra theo thứ tự khác hoặc một array tạo nhiều nodes, mã lỗi công khai có thể khác. Nếu client cần ổn định tuyệt đối, document **error precedence** và viết tests tương ứng. Mã ví dụ hiện kiểm tra length của mỗi array khi duyệt node đó; một array 101 elements (với limit 100) được từ chối `TOO_MANY_ITEMS` ngay tại array.

### 24.2. Test parse stage riêng

Unit test parser wrapper chưa chứng minh upstream server không buffer oversized body. Cần HTTP integration test và memory/latency observation để xác nhận end-to-end.

## 25. Metamorphic fuzzing: cùng dữ liệu, cách vận chuyển khác nhau

**Metamorphic testing** kiểm tra một bất biến vẫn giữ khi ta thay một yếu tố không làm đổi ý nghĩa logical input.

Ví dụ cùng một JSON document:
- Gửi trong một chunk.
- Gửi thành nhiều chunks nhỏ (ở test HTTP stack hỗ trợ).
- Có whitespace JSON khác nhau nhưng dữ liệu logic giống nhau.
- Gửi Unicode literal vs JSON `\u` escapes (khi hợp lệ).
- Thay thứ tự JSON keys (nếu contract không quan tâm).
- Gửi compressed body nếu endpoint hỗ trợ và policy cho phép.

Các bất biến cần kiểm tra:
- Logical value giống → business outcome giống, trừ khi **wire-size policy khác**.
- Không có bypass do chunk boundaries.
- Không có phụ thuộc vào `Content-Length` tự khai sai.
- Cùng error classification nếu vượt cùng **decoded-size budget**.
- Không có side effects nếu bị reject.
- Không có double-decoding làm thay identity.

### 25.1. Không đòi kết quả giống nhau khi policy khác nhau

Một compressed body và uncompressed body có số bytes trên wire khác nhau. Nếu edge áp wire limit, chúng có thể có outcomes khác. Điều cần chứng minh là **mọi lớp limit đã công bố và runtime policy tương thích**, không phải “mọi representation đều phải trả cùng HTTP status”.

### 25.2. JSON unicode escapes làm source bytes khác

```json
{"name": "A"}
```

và:

```json
{"name": "\u0041"}
```

có thể parse thành cùng Unicode value `"A"`. Nếu schema max length áp **decoded value**, kết quả phải tương đương; nếu body byte limit áp **raw source bytes**, hai requests có thể khác nhau về ngưỡng. Fuzzer cần ghi rõ **đang đo tầng nào**.

## 26. Stateful fuzzing: rejection không để lại trạng thái dở dang

Một endpoint import nhiều records hoặc upload file có thể đi qua nhiều bước:
1. Parse đầu vào.
2. Ghi temporary file.
3. Tạo DB draft.
4. Gọi service phụ thuộc.
5. Publish event.
6. Trả response.

Nếu request vượt limit tại bước 3, cần biết các side effects nào đã xảy ra và có được rollback/cleanup đúng không.

### 26.1. Một stateful sequence an toàn

Test trong sandbox:
- Gửi request hợp lệ tạo 1 resource.
- Gửi request quá dài, kỳ vọng reject.
- Kiểm tra resource count không đổi.
- Kiểm tra temp files không còn.
- Gửi request hợp lệ lần nữa, kỳ vọng thành công.
- Kiểm tra không còn lock/transaction/session state từ lần trước.
- Xác minh audit event đánh dấu rejection, không đánh dấu “created”.
- Đảm bảo idempotency key/retry behavior được xác định.

### 26.2. Failure after partial processing

Nếu API sử dụng streaming import và commit theo batches, “toàn request atomic” có thể không phải contract. Khi đó phải document rõ **partial success semantics**, checkpoint, failure report và cleanup. Không tự giả định mọi bulk import sẽ rollback toàn bộ khi một field quá lớn.

### 26.3. Multi-tenant isolation

Nếu tenant A gửi input quá lớn, hệ thống không được:
- Làm user B nhìn thấy dữ liệu A.
- Tái sử dụng DB connection/session state sai tenant.
- Hủy job của tenant B ngoài policy.
- Gây quá tải toàn hệ thống khi có tenant quota.
- Log nội dung A vào dashboard của tenant B.

Size limits là một phần availability isolation, nhưng **authorization vẫn phải độc lập**.

## 27. Error contract: oversized phải bị từ chối an toàn và có thể dự đoán

Một error response có thể dùng Problem Details:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
```

```json
{
  "type": "https://api.example.com/problems/payload-too-large",
  "title": "Payload too large",
  "status": 413,
  "code": "PAYLOAD_TOO_LARGE",
  "request_id": "req_example_42"
}
```

**Yêu cầu:**
- Stable public error code.
- HTTP status phù hợp với boundary.
- Không echo raw input.
- Không có stack trace, SQL text, DB constraint name, internal filesystem path.
- Request ID do trusted ingress tạo/validate.
- Không leak max size policy nhạy cảm ngoài mức API contract cần công bố.
- Không log payload khi rejected.

### 27.1. Rejection có thể xảy ra trước route handler

Proxy/CDN có thể tự trả 413, nên response shape khác application nếu edge chưa cấu hình error adapter. Không cố giấu sự khác biệt bằng cách cho mọi oversized request đi qua backend; thay vào đó định nghĩa một **edge error contract** phù hợp, và test thực tế tại layer phát sinh lỗi.

### 27.2. 5xx là một tín hiệu quan trọng

Nếu field 121 ký tự làm API:
- Throw unhandled exception.
- Return 500.
- Crash worker.
- Hang request.
- Fail open rồi ghi DB truncated value.

… đó là failure cần điều tra. **Fuzzer chỉ xác nhận behavior**, không tự suy ra exploitability. Việc truy nguyên phải xem parser, memory, dependencies, validation order và side effects.

## 28. Instrumentation: đo điều quan trọng mà không ghi raw payload

Một oversized-input fuzz campaign nên đo theo từng case:
- Case ID/seed.
- Operation/route template.
- Field/shape category.
- Raw byte count và decoded bytes (nếu biết).
- Max depth/array length.
- Expected vs observed HTTP status/error code.
- Wall-clock latency.
- Peak memory/allocations nếu harness hỗ trợ.
- CPU hoặc request budget nếu cần.
- Side effects count.
- Trace/request ID.
- Parser/library version.
- Sanitized reproduction reference.

### 28.1. Ví dụ event test không chứa raw user text

```json
{
  "test_case": "label_utf8_bytes_n_plus_one",
  "operation": "notes.create",
  "input_shape": "json_object",
  "raw_body_bytes": 294,
  "decoded_label_codepoints": 65,
  "decoded_label_utf8_bytes": 260,
  "expected_code": "FIELD_TOO_LARGE",
  "observed_code": "FIELD_TOO_LARGE",
  "side_effects": 0,
  "duration_ms": 9
}
```

Các số trong object là **minh họa**; nếu dùng trong test thực tế phải đo từ payload/response thật. Không lấy `raw_body_bytes` theo một phép đo đoán mà báo thành số chính xác.

### 28.2. Đo sau lỗi không được làm request nặng thêm

Không serialize toàn bộ untrusted body vào log khi parser failed. Một request quá lớn không nên tạo một log event còn lớn hơn request. Log metadata ngắn, capped, structured và sử dụng safe sink.

### 28.3. Rejection metrics riêng với internal failures

- `input_rejections_total{reason="FIELD_TOO_LONG"}`.
- `http_requests_total` theo status family.
- `unexpected_parser_failures_total`.
- `request_body_bytes` histogram có buckets cố định.
- `request_duration_seconds` histogram.
- `upload_rejection_cleanup_failures_total` nếu có.

Không dùng payload, IP, request ID hay full URL làm Prometheus labels vì cardinality/privacy.

## 29. Distributed services, queues và deferred processing

Một HTTP edge đã giới hạn request body vẫn chưa bảo vệ mọi consumers:

```text
Browser -> HTTP API -> DB/queue -> background worker -> ZIP/XML/PDF
                 |                            |
             8 KiB input                 expanded data
```

Một event có thể:
- Được tạo từ nguồn khác không đi qua HTTP API.
- Được chuyển đổi thành message lớn hơn.
- Bị consumer parse bằng thư viện khác.
- Chứa base64/compressed data và mở rộng downstream.
- Được replay nhiều lần.
- Tạo fan-out sang nhiều jobs hoặc nhiều downstream requests.

### 29.1. Consumer không được mặc định tin vào producer

Mỗi consumer nên có:
- Message size limit.
- Schema and version validation.
- Max nesting/collection counts.
- Operation timeout và concurrency quota.
- Retry budget/dead-letter policy.
- Idempotency/dedup theo business event ID.
- Per-tenant authorization hoặc trusted origin mapping.
- Output file/report size caps.

Một producer có input validation đúng hôm nay vẫn có thể thay đổi version ngày mai. **Không dùng “đã validate ở upstream” để bỏ guard ở consumer**.

### 29.2. Retry storm và oversized messages

Nếu một worker cứ retry một message lớn gây out-of-memory, queue có thể trở thành **poison-message loop**. Giải pháp:
1. Capped retry count và exponential backoff.
2. Phân biệt permanent validation failure với transient dependency outage.
3. Dead-letter hoặc quarantine theo privacy policy.
4. Không log raw message.
5. Alert theo stable category và source identity.
6. Quota/visibility timeout đúng workload.
7. Không âm thầm truncate rồi cho message là hợp lệ.

### 29.3. Khi một valid request tạo oversized output

Một request nhỏ có thể yêu cầu export toàn bộ dữ liệu một tenant. Input không vượt size limit nhưng **output và CPU** có thể vượt ngân sách.

Dùng pagination, asynchronous jobs, export rows/bytes quota, bounded streaming và resource authorization. Oversized fuzzing phải kiểm tra **amplification từ output**, không chỉ input bytes.

## 30. Differential fuzzing giữa edge, application và downstream parser

**Differential fuzzing** kiểm tra những biểu diễn được nhiều thành phần xử lý có ra cùng semantic decision không.

Ví dụ cùng request JSON:
- CDN/WAF đọc HTTP framing.
- Gateway decode content.
- Application JSON parser.
- Schema validator.
- Repository/queue consumer.

Nếu gateway xem một field là string còn backend xem là array, validation và hành vi có thể lệch nhau.

### 30.1. Những bất biến nên giữ

- Không layer nào thực thi dữ liệu ngoài contract đã được layer có trách nhiệm reject.
- Một request bị edge reject không được tạo side effect trong application.
- Một body bị application reject không được gửi message tới worker.
- Tenant identity được xác minh từ authentication context, không lấy từ JSON field có duplicate semantics.
- Proxy/backend thống nhất HTTP framing và request splitting rules.
- Giới hạn decompressed bytes được áp tại lớp thực sự decompress.
- Một library upgrade không làm đổi mặc định parsing nguy hiểm mà không có regression test.

### 30.2. Dùng fixtures hợp lệ/không hợp lệ, không fuzz bừa public endpoint

Tạo các ca nhỏ:
- Different JSON whitespace/layout.
- Duplicate parameters.
- Request body chia thành chunks khác nhau trong test harness.
- Content-Type/charset mismatch.
- Bad Content-Encoding trong sandbox.
- Nested JSON sát độ sâu.
- Header/query size sát cấu hình.
- Body `N+1` bytes trong local integration server.

**Không tự phát tán malformed HTTP request smuggling test tới hệ thống công cộng**. Những bài kiểm thử HTTP framing chuyên sâu chỉ thực hiện trên topology và đích đã được ủy quyền, với ngưỡng an toàn rõ.

## 31. CSV, spreadsheet và log sinks: kích thước không phải safety encoding

Một CSV export có một field dài hàng nghìn ký tự. Fuzzing cần kiểm tra:
- Max field bytes/code points.
- Max rows và columns.
- CSV quoting/escaping.
- UTF-8 output.
- Spreadsheet formula policy.
- Output file size.
- Streaming writes.
- Không tạo log từ raw cell contents.

Một giá trị bắt đầu bằng công thức spreadsheet có thể cần **formula-injection policy** riêng, ngay cả khi field chỉ dài một ký tự.

### 31.1. Length fuzzing không thay CSV formula defense

Không bảo vệ CSV bằng cách nói “cell chỉ dài 32 ký tự”. Kích thước nhỏ vẫn có thể là dữ liệu công thức khi người dùng mở CSV trong spreadsheet application. Sử dụng CSV serialization và chính sách xuất dữ liệu sang spreadsheet phù hợp; hiểu rằng CSV quoting alone không phải một bảo đảm ngăn formula execution trong mọi spreadsheet.

### 31.2. Oversized logs là một sink riêng

Nếu một validation error tạo log:

```python
# KHÔNG NÊN:
logger.error("Invalid input: %s", raw_input)
```

input lớn có thể khiến logs bị flood và chứa secrets/control characters. Thay bằng:

```python
logger.warning(
    "Input rejected",
    extra={
        "reason": "FIELD_TOO_LONG",
        "input_size_bucket": "1-4kb",
        "operation": "customer.create",
    },
)
```

Vẫn phải kiểm tra logging formatter/collector sanitization và access control; metadata fields do code tạo không phải dữ liệu bảo mật tự động nếu keys bị lấy từ user.

## 32. Controlled performance fuzzing: đo giới hạn thay vì gây nghẽn

Một performance campaign nhỏ có thể kiểm tra latency khi input tăng theo bậc thang.

Ví dụ (không tạo load ngoài process):

```python
from time import perf_counter

def measure_local_validator(validator, values):
    outcomes = []

    for label, value in values.items():
        start = perf_counter()

        try:
            validator(value)
            result = "accepted"
        except InputRejected as exc:
            result = exc.public_code

        elapsed_ms = (perf_counter() - start) * 1000

        outcomes.append({
            "case": label,
            "chars": len(value),
            "elapsed_ms": elapsed_ms,
            "outcome": result,
        })

    return outcomes

cases = {
    "small": "A" * 16,
    "near_limit": "A" * 120,
    "over_limit": "A" * 121,
    "moderate_over_limit": "A" * 256,
}
local_results = measure_local_validator(validate_label, cases)
```

**Đây là phép đo minh họa cho một hàm cực nhỏ**, không phải benchmark chính xác; cần đo nhiều lần, warm-up theo runtime, kiểm soát noise và dùng một deadline/budget của harness khi kiểm thử các parser có nguy cơ treo.

### 32.1. Time-based tests dễ bị flaky

Các assertions như “validator phải chạy dưới 1 ms ở mọi CI runner” dễ sai do:
- CPU contention.
- JIT/warm-up.
- Garbage collector.
- Container limits.
- Clock resolution.
- I/O noise.

Với unit tests, ưu tiên **correctness invariants**. Với performance tests, dùng benchmark rig ổn định, percentile/variation tolerances và resource ceilings có cơ sở thực nghiệm.

### 32.2. Fuzzing ReDoS nên cô lập process

Một regex bất thường có thể treo thread/process. Khi test:
- Chạy process riêng có timeout.
- Giới hạn RAM/CPU.
- Dừng campaign nếu một case vượt deadline.
- Ghi minimized input và regex pattern version trong private issue.
- Không thực hiện với unbounded input sizes.
- Sửa regex/algorithm chứ không chỉ đặt request timeout bên ngoài.

**Không lấy HTTP timeout làm bằng chứng backend computation đã bị hủy**; test cancellation thực tế.

## 33. Cấu trúc corpus và tái hiện lỗi

Một corpus tốt nên **nhỏ, có phân loại và có thể tái hiện**.

Ví dụ danh mục ca:

```text
case_id: note_ascii_exact_limit
boundary: application_field
unit: codepoints
limit: 120
generator: ascii_repeat
size: 120
expected: accepted

case_id: note_utf8_over_byte_limit
boundary: application_field
unit: utf8_bytes
limit: 256
generator: emoji_repeat
size: 260
expected: FIELD_TOO_LARGE

case_id: json_depth_limit_plus_one
boundary: json_structure
unit: depth
limit: 8
generator: nested_arrays
size: 9
expected: TOO_DEEP
```

Đây là **minh họa dữ liệu test trong tài liệu**, không phải file metadata phải tạo. Trong suite thật, mỗi case cần có deterministic fixture hoặc generator seed.

### 33.1. Những metadata nên lưu

- Case ID.
- Input generator và seed.
- Module/function/parser version.
- Boundary/limit/unit.
- Actual measured size/depth/count.
- Expected code/status/side effect.
- Observed outcome.
- Reproducer location trong test repository.
- Regression issue ID.
- Test environment/SLO budgets.

Không lưu secret, PII, full auth headers hoặc nguyên payload nếu chỉ cần generator có thể tạo lại.

### 33.2. Minimization (shrinking) quan trọng hơn payload khổng lồ

Giả sử một input 8 KiB làm parser crash. Hãy **shrink** để tìm:
- Cấu trúc nhỏ nhất vẫn tái hiện.
- Rule parser nào thực sự gây lỗi.
- Phần nào của input là không cần.
- Chi phí tài nguyên cần thiết để tái hiện.

Một reproducer vài trăm bytes thường dễ debug và đưa vào CI hơn là một binary 8 GB.

### 33.3. Dữ liệu nhạy cảm trong bug reports

Trước khi đính kèm testcase, kiểm tra nó có:
- Access token/cookie.
- Personal records.
- Internal URLs/hostnames.
- Proprietary partner data.
- Prompt hoặc tài liệu chứa secrets.
- Raw database dump.

Nếu có, tạo **synthetic fixture** giữ nguyên structural property gây lỗi; không sao chép dữ liệu thật vào issue tracker công khai.

## 34. Ma trận kiểm thử oversized input end-to-end

| Test | Đơn vị/ngưỡng | Expected outcome | Security invariant |
| --- | --- | --- | --- |
| ASCII text `N-1` | Code points | Accept | Dữ liệu nguyên vẹn |
| ASCII text `N` | Code points | Accept | Không truncate |
| ASCII text `N+1` | Code points | Reject | Không side effects |
| UTF-8 multi-byte at byte limit | Bytes | Accept | Không sai Unicode |
| UTF-8 over byte limit | Bytes | Reject | Mã lỗi đúng |
| Unicode combining sequence | Representation | Theo contract | Canonicalization nhất quán |
| Invalid UTF-8 | Encoding | Reject nếu policy strict | Không parser ambiguity |
| Lone surrogate trong runtime string | Unicode legality | Reject | Không crash |
| NUL/control chars | Domain policy | Reject nếu cấm | Không log injection |
| Empty field | Business min length | Theo contract | Không tự convert |
| Wrong type | JSON schema | Reject | Không implicit cast |
| Raw JSON `N+1` | Bytes | Reject | Parser/resource bounded |
| JSON depth `D+1` | Nesting | Reject | Không stack overflow |
| JSON array `L+1` | Item count | Reject | Không DB fan-out |
| JSON object many keys | Key count | Reject | Không unbounded validation |
| Duplicate security-critical keys | Parser semantics | Reject theo policy | Không value mismatch |
| Header value oversized | Header limit | Edge reject | Không phản chiếu raw header |
| Too many headers | Count/bytes | Edge reject | Không worker exhaustion |
| Long query string | URI bytes | Appropriate 414/400 | Không query parser DoS |
| Too many query params | Count | Reject | Không quadratic parser behavior |
| Repeated query params | Semantics | Reject hoặc deterministic | Validation/use cùng value |
| Chunked body across boundaries | Actual bytes | Same size policy | Không bypass qua chunking |
| Compressed request | Expanded bytes | Reject vượt limit | Không giải nén vô hạn |
| ZIP extracted bytes | Expanded bytes | Reject | Disk/CPU quotas |
| ZIP entries count | Entry count | Reject | Không inode exhaustion |
| Multipart too many parts | Parts count | Reject | Không temp file leak |
| Multipart single file oversized | File bytes | Reject | Temp cleanup |
| File name over limit | Metadata bytes | Reject | Không path traversal |
| XML deeply nested | Depth | Reject | Secure parser settings |
| XML DTD/entity policy | Parser feature | Reject/disable | Không external resource |
| Regex input near limit | Runtime/complexity | Bounded | Không catastrophic backtracking |
| SQL query bound long value | Query resources | Bounded/reject | Still parameterized |
| SQL `IN` list oversized | Count | Reject | Không raw SQL list concat |
| NoSQL deep filter object | Structure | Reject | Không operator injection |
| GraphQL query deep/expensive | Cost | Reject | Resolver chưa execute trái policy |
| OS CLI long arg | Arg length | Reject | Không shell fallback |
| Prompt/document many tokens | Tokens | Reject/truncate theo policy | Tool permissions giữ nguyên |
| Queue message oversized | Message bytes | Reject/dead-letter | Không poison-message loop |
| Export result oversized | Rows/bytes | Bounded/async | Không cross-tenant leak |
| User A heavy request | Tenant quota | Scoped limit | Tenant B vẫn hoạt động |
| Rejected request then valid request | Stateful | Recovery | Không lock/partial state |
| Oversized input to logger | Log size | Safe metadata | Không log forging/PII |
| Repeated rejected test cases | Event budget | Bounded logs/metrics | Không telemetry DoS |
| Library/parser upgrade | Regression corpus | Same contract | Không default drift |

**Ma trận này là framework lựa chọn ca test**, không phải chỉ thị chạy toàn bộ heavy tests cùng lúc. Chọn tests theo actual sinks và giới hạn đã phê duyệt; ưu tiên deterministic small cases trong CI.

## 35. Case study A: API tạo ghi chú với tên quá dài

Một ứng dụng có endpoint:

```http
POST /api/notes
Content-Type: application/json
```

Request:

```json
{
  "title": "Daily report",
  "body": "A short note"
}
```

Policy:
- Raw JSON body ≤ 8 KiB.
- `title` ≤ 120 code points và ≤ 256 UTF-8 bytes.
- `body` ≤ 4.000 code points.
- Người gửi phải được xác thực.
- Ghi chú thuộc đúng tenant.
- SQL values phải parameterized.
- Không cho client tự đặt owner/admin fields.

### 35.1. Thiết kế yếu

```python
# KHÔNG NÊN:
def create_note(request):
    title = request.json["title"][:120]  # silently truncate
    sql = (
        "INSERT INTO notes(title, tenant_id) VALUES ('"
        + title + "', '"
        + request.json["tenant_id"]
        + "')"
    )
    execute(sql)
```

Rủi ro:
- Cắt chuỗi ngầm làm đổi data.
- SQL concatenation (injection) dù giới hạn length.
- Tenant ID lấy từ client có thể gây cross-tenant write.
- Không có bytes/body budget.
- Quá nhiều request có thể làm logging/DB quá tải.
- Không có transaction rollback/error contract.

### 35.2. Thiết kế mục tiêu

```mermaid
flowchart TD
    A["Authenticated client"] --> B["Gateway body byte limit"]
    B --> C["Bounded JSON parse"]
    C --> D["Schema + UTF-8/codepoint limits"]
    D --> E["Authz: trusted tenant principal"]
    E --> F["Parameterized INSERT + DB timeout"]
    F --> G["Safe response"]
    D --> H["Typed validation reject + no side effects"]
    I["Metrics: code/size bucket only"] --- H
    J["No raw payload in logs"] --- I
```

Các tests:
1. 120 ASCII ký tự được giữ nguyên.
2. 121 ASCII ký tự bị reject.
3. 64 emoji (256 UTF-8 bytes) được chấp nhận nếu title domain cho phép.
4. 65 emoji (260 bytes) bị reject.
5. JSON request 8 KiB được xử lý theo limit, 8 KiB+1 bị reject ở parser/edge.
6. Trường sai type bị reject.
7. Rejected request không tạo DB row, không publish event.
8. Request hợp lệ sau một reject vẫn thành công.
9. Query sử dụng placeholders + bound values.
10. Caller không thể sửa tenant bằng body field.
11. Error response không echo title dài.
12. Logs chỉ có reason và size bucket.

### 35.3. Giới hạn khác nhau không phải bug

Một title 120 ASCII có thể được chấp nhận; một title 120 emoji bị từ chối bởi **UTF-8 byte budget**. Đây là hành vi đúng nếu API contract có cả hai giới hạn.

Cần ghi rõ đơn vị trong API docs, để frontend không nghĩ mọi “120 characters” đều luôn được chấp nhận.

## 36. Case study B: import file nén vào hệ thống báo cáo

Một reporting service cho upload tệp nén nhỏ chứa nhiều CSV files. Nguy cơ:
- Compressed archive nhỏ nhưng expanded bytes lớn.
- Nhiều entries/rows/columns.
- CSV field dài, dữ liệu bẩn.
- Spreadsheet formula semantics trong export.
- Nhiều DB writes.
- Temp disk và worker pool exhaustion.

### 36.1. Các ngân sách nhiều tầng

Ví dụ policy minh họa:

```text
Upload request bytes <= 8 MiB
Single archive compressed <= 6 MiB
Extracted total bytes <= 24 MiB
Archive entry count <= 100
Nested archive depth <= 1
CSV row count <= 50_000
CSV field UTF-8 bytes <= 8 KiB
DB insert batch size <= 500
Importer wall time <= 30 seconds
Tenant concurrent imports <= 2
```

**Chú ý:** Đây là một policy mẫu, không phải giá trị universal. Một tài liệu nhỏ có thể tốn CPU bất thường tùy parser/regex/encoding; time limits và instrumentation vẫn cần.

### 36.2. Pipeline đề xuất

```mermaid
flowchart TD
    A["Authorized upload"] --> B["Edge request size bound"]
    B --> C["Temp file with disk quota"]
    C --> D["Safe archive reader + entry count"]
    D --> E["Incremental extraction, max expanded bytes"]
    E --> F["CSV reader + row/field budgets"]
    F --> G["Schema/tenant authz"]
    G --> H["Bounded batch insert with SQL params"]
    H --> I["Commit/import completion"]
    E --> J["Reject, cleanup, audit"]
    F --> J
    G --> J
    K["No raw CSV payload in logs"] --- J
```

### 36.3. Fuzzing có giới hạn

Không tạo zip bombs thật ở dung lượng khổng lồ. Dùng **synthetic compressed fixtures** với expanded size chỉ vừa vượt test policy (ví dụ giới hạn test 64 KiB, fixture expanded 65 KiB) trong container có filesystem/CPU quota.

Kiểm tra:
- Detector dừng extraction ngay khi vượt.
- Temporary files được xóa/mark failed đúng contract.
- Không commit dữ liệu partial trái policy.
- DB transactions được rollback/segmented an toàn.
- Queue retries không tạo vòng lặp vô hạn.
- Không có cross-tenant access.
- Rejection reason/logging ổn định.
- Subsequent valid import vẫn chạy bình thường.

**Thử đúng nguyên lý giới hạn trên fixture nhỏ**, không cần tạo thiết bị kiểm thử bị quá tải.

## 37. Tích hợp fuzzing vào CI/CD và security regression

Không phải mọi phép fuzzing đều chạy ở cùng stage.

| Stage | Những ca phù hợp | Budget |
| --- | --- | --- |
| Unit tests mỗi commit | `N-1`/`N`/`N+1`, wrong types, Unicode, parser wrappers | Rất nhỏ, deterministic |
| Property tests mỗi PR | Bounded generators, seeds, schema invariants | Giới hạn examples/time |
| Integration tests | Gateway/app parser size limits, error mapping, DB state | Local/ephemeral isolated services |
| Scheduled security tests | Larger corpus, performance trends, parser libraries | Dedicated isolated runner |
| Pre-release soak/stress | Long-running capacity tests với phê duyệt | Test infra, monitored |
| Post-release observation | 413/422/500 rates, latency, queues, memory | Monitoring, không bắn load phá tải |

### 37.1. Bắt đầu bằng test có kết quả rõ, không phải fuzzing vô hạn

Một unit test kiểm tra 256/257 UTF-8 bytes có thể chạy trong mili giây và bảo vệ một regression cụ thể. Đừng thay nó bằng một random fuzzer tạo hàng triệu strings nhưng không chắc chạm đúng boundary.

### 37.2. Random seed và reproducer

Với property-based libraries:
- Ghi seed hoặc lưu test case đã được shrink.
- Ghi package/runtime/parser version.
- Giới hạn max examples.
- Lưu failure dưới dạng synthetic fixture.
- Không lưu sensitive production payload.
- Tạo regression test cố định sau khi sửa bug.
- Test lại các chuẩn đo kích thước đúng unit.

Một test ngẫu nhiên không tái hiện được rất khó sửa, đặc biệt khi bug phụ thuộc Unicode normalization, streaming boundaries hay thread timing.

### 37.3. Timeout không phải giấy phép giữ worker treo

CI runner phải có:
- Per-case deadline.
- Per-process/memory quota khi test parser khó dự đoán.
- Overall job timeout.
- Cleanup/kill behavior.
- Log size caps.
- Không gọi external endpoint ngoài scope.
- Không tạo archive/files unbounded trên disk.

Nếu suite phát hiện một test có nguy cơ treo, cô lập process, giới hạn tài nguyên và làm minimized reproducer.

## 38. Phân loại failure: triage đúng lớp trước khi sửa

Một oversized-input test thất bại theo nhiều hình thức:

| Biểu hiện | Khả năng | Bước điều tra đầu |
| --- | --- | --- |
| `N+1` được accept | Thiếu size/domain validation | Kiểm tra đơn vị và validation order |
| `N` bị reject | Sai contract hoặc unit mismatch | Bytes vs code points, normalization |
| 413 sau khi RAM spike | Body limit áp quá muộn | Proxy/parser buffering |
| 500 với invalid JSON | Unhandled parser exception | Error mapping + parser safeguards |
| Handler treo | Regex/parser/DB cost | Time profiling + bounded isolation |
| Worker crash/OOM | Expansion/unbounded allocation | Parser/decompression budgets |
| Input được truncate | Hidden transformation | Xác định identity/DB schema semantics |
| Duplicate field bypass | Different parsers disagree | Normalize/strict duplicate policy |
| Upload reject còn temp file | Cleanup không hoàn chỉnh | Temp storage/finalizer paths |
| Failed import đã commit vài rows | Partial state | Transaction/import contract |
| Valid request sau reject cũng fail | Leaked state/connection | Connection and transaction cleanup |
| Cross-tenant impact | Shared quotas/authorization | Per-tenant isolation |
| 5xx chỉ sau gzip | Expanded-size budget thiếu | Content decoding pipeline |
| Logs tăng vượt request bytes | Log amplification | Log body suppression/event caps |
| Error tiết lộ stack/SQL | Diagnostic leakage | Safe error catalog |
| HTTP parser khác proxy | Framing/encoding mismatch | Test actual proxy chain |

### 38.1. Phân biệt root cause và symptom

Một 500 sau input dài có thể xảy ra do:
- Null pointer sau truncate.
- DB column size mismatch.
- OOM trong JSON parser.
- Regex backtracking.
- File writer hết quota.
- Service timeout.
- External API limit.

Không vội “fix” bằng cách chặn mọi input có vài ký tự đáng ngờ. Cần xác định **boundary thiếu limit hoặc parser behavior sai** và giữ nguyên dữ liệu hợp lệ theo business contract.

### 38.2. Giảm testcase rồi mới đưa vào regression suite

Nếu bug chỉ xuất hiện khi có 8.001 bytes, giữ một ca nhỏ sát boundary. Nếu nó phụ thuộc nesting 65 cấp, dùng fixture 65 cấp với bytes thấp nhất; không cần đính kèm toàn bộ request gốc có secrets.

### 38.3. Error code và logging sau fix

Sau khi sửa, xác nhận:
- Public errors ổn định.
- Internal alert có thông tin đủ tra cứu.
- Không log raw input.
- Không tạo PII/secret ở crash dump vượt policy.
- Telemetry không bị flood bởi tests.
- Tất cả các related parser paths có regression coverage.

## 39. Những anti-pattern cần tránh

| Anti-pattern | Vì sao không đủ/an toàn? | Thay thế |
| --- | --- | --- |
| Chỉ fuzz một chuỗi `"A"*N` | Bỏ Unicode, structure, compression | Boundary families theo units |
| Dùng 1 GB test cho field max 256 B | Phí tài nguyên/khó CI | `N-1`/`N`/`N+1` và bounded multiples |
| Chạy fuzzer unbounded trên production | Có thể gây DoS/vi phạm scope | Local/ephemeral/staging được phép |
| Chỉ giới hạn `Content-Length` | Chunking/decoding có khác biệt | Bound actual read bytes |
| Giới hạn body ở controller sau parse | Parser đã allocate | Gateway/parser/bounded streaming |
| So `len` mà không nói đơn vị | Python/JS/DB semantics khác | Document bytes/codepoints/graphemes |
| Truncate identifier khi quá dài | Collision/authorization drift | Reject theo contract |
| Đếm 120 emoji như 120 UTF-8 bytes | Emoji multi-byte | Tách byte và code point budgets |
| Chỉ limit compressed bytes | Expanded output có thể lớn | Max decompressed bytes + cost |
| Ratio limit là phòng vệ duy nhất | Output absolute size vẫn quá lớn | Expanded byte cap, count/time |
| Chỉ giới hạn JSON total size | Deep/numerous nodes vẫn tốn | Depth/nodes/field counts |
| Validate JSON sau parse không bound parser | Parse stage có thể quá tải | Streaming/parser limits |
| Dùng regex phức tạp để lọc input dài | ReDoS | Simple parser/linear regex/length cap |
| Regex timeout ở HTTP nhưng compute vẫn chạy | Worker tiếp tục tiêu CPU | Test cancellation/isolated processing |
| Dùng ORM nên bỏ query limits | Query hợp cú pháp vẫn đắt | Timeout/pagination/result caps |
| Parameterize SQL rồi cho phép arbitrary sort names | SQL structure vẫn user-controlled | Allowlist identifiers |
| Gọi cả JSON object là một bound NoSQL value | Query operators có thể bị điều khiển | Typed filter schema |
| Dùng `shell=False` rồi cho arbitrary options | Argument injection | Fixed tool/options/path policy |
| Tin worker vì đã validate ở API | Second-order bypass | Consumer-side limits |
| Bỏ authorization khi quá tải | Security boundary bị suy yếu | Fail-safe security policies |
| Chỉ assert response 413 | Không biết memory/side effects | Resource + state assertions |
| Gộp 400/413/422/500 làm một lỗi | Mất semantics và diagnostic | Stable error mapping |
| Phản chiếu raw oversized input ra error | Disclosure/reflection/log abuse | Safe public code |
| Log toàn bộ request khi parser fail | Log/PII DoS | Size bucket + structured metadata |
| Không giới hạn corpus/seed | CI flaky/unbounded | Max examples/time/bytes |
| Không lưu minimized reproducer | Bug tái phát | Regression fixture |
| Tự đo “input size” bằng raw Content-Length | Không phải actual decoded bytes | Measure tại đúng boundary |
| Fuzz chỉ input nhưng không output | Fan-out/export amplification | Output rows/bytes/time limits |
| Không test cleanup | Temp files/transactions rò rỉ | Stateful tests |
| Quên test false positives | Hủy data hợp lệ | Boundary accept cases |
| Chỉ dựa status, không đo resources | 413 có thể tới quá muộn | Observability/limits |

## 40. Checklist review: oversized input fuzzing

1. **Scope:** mục tiêu có được phép kiểm thử không?
2. **Safety:** có max generated bytes, attempts, concurrency và timeout?
3. **Isolation:** có local/ephemeral test services và synthetic data?
4. **Contract:** giới hạn nào, unit gì, nằm tại layer nào?
5. **Boundary cases:** đã có `N-1`/`N`/`N+1`?
6. **Body bytes:** gateway/server có giới hạn actual read?
7. **Headers:** max headers/bytes và cookie limits?
8. **URI:** path/query length và parameter count?
9. **HTTP framing:** proxy/backend có thống nhất behavior?
10. **Compressed body:** có decoded-byte cap/ratio/cost?
11. **Unicode:** có phân biệt bytes/code points/code units/graphemes?
12. **Normalization:** validation xảy ra trước khi data được dùng theo canonical contract?
13. **Strings:** có min/max length, allowed characters, không truncate ngầm?
14. **JSON:** byte/depth/nodes/fields/arrays limits?
15. **Duplicate keys:** các layers có cùng semantics và policy?
16. **XML:** DTD/external entities/depth/expansion policy?
17. **Multipart:** max parts/files/individual bytes/total bytes?
18. **Archive:** expanded bytes/count/depth/disk quota?
19. **CSV:** max rows/fields/field lengths, formula policy?
20. **Regex:** có test runtime growth, tránh catastrophic backtracking?
21. **SQL:** values đều bind parameters dù rất dài?
22. **Dynamic SQL:** identifiers/operators/ORDER BY qua allowlist?
23. **Query limits:** statement timeout/pagination/result budgets?
24. **NoSQL:** operators/field names do code quyết định?
25. **GraphQL:** depth/complexity và resolver cost?
26. **OS process:** argv/no shell, option/path policy và timeout?
27. **LDAP/XPath:** correct filter escaping/variables và resource budget?
28. **Template/HTML/XML:** safe output APIs và render limits?
29. **LLM:** token/context/tool result budgets và quyền tool?
30. **Queue:** consumer-side checks, retries và poison-message handling?
31. **Output:** export/file/PDF/DB results bounded?
32. **Streaming:** early rejection và cleanup hoạt động?
33. **Authorization:** tenant/owner checks độc lập với input size?
34. **Atomicity:** rejected input có tạo side effects không?
35. **State recovery:** request hợp lệ sau rejection vẫn thành công?
36. **Error codes:** 413/400/422/429/5xx mapping theo boundary?
37. **Info leaks:** public errors không có stack/SQL/secrets/raw payload?
38. **Logs:** không log full body; metric labels hữu hạn?
39. **Resources:** CPU/RAM/disk/connection pool đo đúng stage?
40. **Regression:** seeds, shrink, corpus và parser version được ghi?
41. **CI:** bounded functional fuzz, performance tests tách riêng?
42. **Proxy integration:** test qua topology thực tế khi cần?
43. **Availability:** fuzz campaign không vượt budget của test environment?
44. **False positives:** valid near-limit data không bị reject sai?
45. **Version upgrades:** có regression khi thay framework/parser?
46. **Incident:** có runbook cho crash/OOM/timeout và data exposure?
47. **Ownership:** ai duy trì giới hạn và người phụ trách alerts?
48. **Proof:** đã chứng minh data/syntax và permissions vẫn an toàn sau test?

## 41. Câu hỏi tự đánh giá

1. Oversized input fuzzing khác SQL injection fuzzing ở đâu?
2. Vì sao một chuỗi rất dài không tự chứng minh injection?
3. Khi nào một `413` vẫn chưa chứng minh application resource-safe?
4. Ba đơn vị bytes, code points và grapheme clusters khác nhau thế nào?
5. Vì sao `"😀".length` trong JavaScript khác `len("😀")` trong Python?
6. Nếu max field 128 code points nhưng max UTF-8 bytes 256, cần test gì?
7. Có nên âm thầm truncate string vượt limit không? Vì sao?
8. Những lớp nào cần body bytes limits trước khi schema validate?
9. Tại sao chỉ tin `Content-Length` là sai?
10. Chunk boundaries ảnh hưởng cách đo bytes ra sao?
11. `431` và `414` dùng cho các trường hợp gì?
12. Vì sao many query parameters có thể là risk dù mỗi value nhỏ?
13. JSON depth khác JSON body bytes ở đâu?
14. Vì sao validation sau `json.loads` không bảo vệ toàn giai đoạn parse?
15. Duplicate JSON keys ảnh hưởng semantics giữa gateway/app ra sao?
16. Khi nào XML entity expansion gây amplification?
17. Tại sao XXE không được sửa bằng giới hạn text length?
18. Một compressed body nhỏ có thể tiêu tốn tài nguyên lớn như thế nào?
19. Vì sao chỉ kiểm tra compression ratio không đủ?
20. Multipart upload cần những count/byte limits nào?
21. Một archive reader nên giới hạn extracted bytes ở đâu?
22. File name length validation có thay path traversal defense không?
23. ReDoS là gì và length cap có thể không đủ vì sao?
24. Prepared statement có bảo đảm DB query ít tốn tài nguyên không?
25. Oversized `LIKE`/`IN` lists cần policy gì?
26. NoSQL nested object có thể tạo operator injection ngay khi nhỏ không?
27. GraphQL query complexity khác input bytes thế nào?
28. OS argv array bảo vệ được shell syntax nhưng không bảo vệ những gì?
29. Prompt token budget có thay prompt-injection defenses không?
30. Vì sao queue consumers cần tự validate size dù producer đã làm?
31. Đâu là lợi ích của `N-1`/`N`/`N+1` tests?
32. Property-based fuzzing khác deterministic boundary tests ở đâu?
33. Hypothesis seed/shrinking giúp giải thích failure như thế nào?
34. Vì sao tests nên dùng fixtures nhỏ thay vì file nén cực lớn?
35. Metamorphic fuzzing có thể kiểm tra bất biến gì qua chunked data?
36. Một request bị reject có thể vẫn để lại side effect nào?
37. Tại sao test request hợp lệ sau một rejection quan trọng?
38. Một response 500 sau oversized input nên được phân loại ra sao?
39. Lỗi memory spike khi trả 413 gợi ý thiếu guard ở đâu?
40. Vì sao error response không được echo raw oversized value?
41. Test telemetry cần tránh raw payload và high-cardinality metric labels như thế nào?
42. Một fuzzer có thể gây DoS cho chính runner ra sao?
43. Những loại limits nào cần kiểm tra trên export/report jobs?
44. Vì sao tenant A vượt size quota không nên ảnh hưởng tenant B?
45. Khi nào cần dừng campaign và tạo minimized reproducer?
46. CI nên chạy những ca nào, performance fuzzing nên chạy ở đâu?
47. Khi nâng JSON/XML parser version, cần chạy regression nào?
48. Những biện pháp phòng injection nào vẫn bắt buộc ngay cả khi size limits đã đạt?

## 42. Tổng kết

**Oversized input fuzzing** kiểm tra các điểm mà dữ liệu quá lớn, quá sâu, quá nhiều phần tử hoặc quá đắt để xử lý có thể làm ứng dụng hoạt động sai. Một chương trình tốt không bắt đầu bằng việc tạo những payload khổng lồ, mà bắt đầu từ **hợp đồng giới hạn rõ đơn vị**, các ca `N-1`/`N`/`N+1`, generator có **max examples/bytes/time**, môi trường được phép và những **bất biến về tài nguyên, dữ liệu và quyền**.

Đặt giới hạn ở **nhiều lớp**: HTTP edge/body/header, streaming read, decompression, JSON/XML/multipart parser, schema/domain, database/queue/OS tools, output render và AI/tool workflows. Phân biệt wire bytes, UTF-8 bytes, Unicode code points, nesting depth, parts count, expanded size và query complexity. Một limit được kiểm tra quá muộn có thể trả status đúng nhưng **đã tiêu thụ tài nguyên trước khi reject**.

Trong code, ưu tiên APIs có ranh giới rõ, validators theo domain, bounded streaming/decompression và serializers có kiểm soát. Unit tests kiểm tra giá trị sát ngưỡng; property tests tạo các biến thể có giới hạn; integration tests xác minh gateway/route/DB/queue không chấp nhận trái contract và không để lại side effects. Đo CPU, RAM, latency và event volume; dùng error codes ổn định, không log raw oversized input, và giữ regression reproducer tối thiểu.

**Kích thước không phải cơ chế chống injection.** Một input ngắn vẫn có thể gây SQL/NoSQL/XPath/template/command injection; một input dài đã được bind vẫn có thể gây availability issues. Vì vậy cần duy trì **parameterization, typed query builders, safe argv, XPath variables, output encoding, authorization, least privilege, parser security configurations và resource budgets** cùng nhau.

**Câu hỏi code review cốt lõi:** “Chúng ta đã xác định giới hạn theo đúng đơn vị **trước khi parser cấp phát hoặc mở rộng dữ liệu**, kiểm tra ngưỡng sát biên trong môi trường có ngân sách, và chứng minh request bị từ chối không gây side effects, rò rỉ hay vượt ranh giới quyền — trong khi mọi dữ liệu hợp lệ vẫn được giữ nguyên chưa?”







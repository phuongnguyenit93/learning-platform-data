# Input size limit: giới hạn kích thước đầu vào để giảm DoS và rủi ro injection

## 1. Input size limit là gì?

**Input size limit** là tập hợp các ràng buộc có thể **đo được và được thực thi** lên lượng dữ liệu mà một hệ thống chấp nhận, giải mã, phân tích, lưu giữ hoặc đưa vào các bộ xử lý phía sau. Giới hạn có thể áp dụng cho **HTTP request, header, URL, JSON, form, file upload, archive, ảnh/PDF, batch API, kết quả truy vấn, biểu thức, prompt LLM và nội dung đến từ queue/webhook**.

Trong chương **Performance và DoS** của module **Injection Prevention**, giới hạn đầu vào phục vụ hai mục tiêu liên quan:

1. **Giảm tấn công làm cạn tài nguyên** (Denial of Service – DoS): tránh một request hoặc một nhóm requests tiêu thụ không kiểm soát CPU, RAM, disk, network, connections hoặc thời gian xử lý.
2. **Giảm bề mặt cho injection và parser abuse:** giới hạn dữ liệu/độ phức tạp được đưa vào các interpreter như SQL/NoSQL, regex engine, XML parser, template engine, command-line tools, HTML renderer hoặc LLM context.

Tuy nhiên, **giới hạn kích thước không phải biện pháp ngăn injection độc lập**. Một giá trị rất ngắn vẫn có thể phá vỡ SQL query nếu code nối chuỗi, hoặc trở thành một lời chỉ thị giả trong ngữ cảnh LLM. Vẫn phải dùng **parameterization, validation, contextual encoding, authorization và sandbox theo đúng trust boundary**.

### Ví dụ mở đầu

Một endpoint nhận JSON tìm kiếm:

```json
{
  "searchText": "kỹ thuật bảo mật",
  "filters": ["OPEN", "PAID"],
  "pageSize": 50
}
```

Endpoint có thể được bảo vệ bằng SQL bound parameters, nhưng vẫn chịu DoS nếu chấp nhận:

- JSON body hàng trăm megabyte.
- Mảng `filters` có hàng triệu phần tử.
- Một `searchText` quá dài bị chuyển vào regex/full-text parser tốn CPU.
- `pageSize` cực lớn khiến DB trả lượng dữ liệu khổng lồ.
- Nhiều requests song song mỗi request chiếm một worker trong thời gian dài.

**Một limit `body <= 1 MiB` chưa đủ** nếu dữ liệu nhỏ sau nén bung thành 1 GiB hoặc JSON rất nhỏ có cấu trúc lồng nhau gây xử lý đắt. Bài này xây dựng cách đặt **ngân sách nhiều chiều** và kiểm chứng chúng tại từng bước biến đổi.

## 2. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **kích thước trên đường truyền, kích thước đã giải nén, byte sau giải mã, số ký tự, số phần tử và chi phí tính toán**.
2. Thiết kế limit theo **endpoint, field, tenant, operation và định dạng dữ liệu** thay vì chỉ một con số mặc định toàn hệ thống.
3. Thực thi limit **trước khi buffer toàn bộ input** và trước các thao tác parse/normalize tốn tài nguyên.
4. Hiểu tại sao **Content-Length, chunked transfer, compression, Unicode, JSON nesting, multipart và archives** cần các giới hạn riêng.
5. Giới hạn **batch size, query complexity, pagination, regex, XML/YAML, image/PDF parsing và LLM tokens/tool loops**.
6. Phối hợp limit giữa **CDN/WAF, reverse proxy, API gateway, application framework, worker, storage và database**.
7. Tạo code mẫu và tests cho **413 responses, EOF/streaming, boundary exact limit, malformed input, concurrency và side effects**.
8. Theo dõi false positives, monitoring, alerting và lộ trình tăng/giảm limit mà không gây lỗi ngoài ý muốn cho người dùng hợp lệ.

## 3. Threat model: attacker điều khiển được gì?

Không phải mọi input đều đi từ HTTP body. Hãy nhận diện **đầu vào có thể do bên ngoài hoặc một thành phần ít tin cậy tác động**:

| Nguồn | Ví dụ | Tài nguyên có thể bị tiêu thụ |
| --- | --- | --- |
| HTTP request | Body, headers, cookies, URL, query params | Network, memory, parser CPU, connections |
| File upload | Images, PDFs, Office docs, audio/video | Disk, decompression CPU, parsers, subprocess memory |
| Multipart/form | Fields, filenames, nhiều file parts | Parser state, temp disk, FDs |
| Webhook/queue | JSON/XML events, batch messages | Async workers, retries, memory, DLQ |
| Database-stored text | Reports, comments, user templates | Render/regex/SQL query cost |
| Remote API/tool | Web pages, retrieval chunks, browser results | Context window, tokenizer/LLM cost, secondary parsers |
| GraphQL/search DSL | Nested fields, filters, expressions | DB complexity, joins, recursion |
| Archive/compressed data | gzip, ZIP, TAR, nested formats | Expansion ratio, disk, memory, CPU |
| Protocol metadata | HTTP headers, TLS/session metadata | Header parsers, routing, HPACK/QPACK state |

### Các lớp đối thủ và lỗi không cố ý

- **Attacker chủ động:** thử một input gây cấp phát lớn hoặc xử lý lâu; lặp lại để làm cạn worker pool.
- **Client hợp lệ nhưng sai cấu hình:** upload nhầm file rất lớn hoặc batch quá nhiều objects.
- **Phụ thuộc phía sau bị lỗi:** một service gửi response quá lớn hoặc metadata bị lặp vô hạn.
- **Nguồn nội bộ nhưng không đáng tin tuyệt đối:** queue message/DB content vốn bắt nguồn từ user và được phát lại ở bước khác.

**Một request bị giới hạn đúng không bảo đảm toàn dịch vụ chống DoS.** Attacker có thể tạo **rất nhiều** requests hợp lệ về kích thước; cần rate limits, per-tenant quotas, concurrency budgets và resource isolation.

## 4. Trust boundary và những lần biến đổi kích thước

```mermaid
flowchart TD
    A["Client / webhook / queue / remote tool"] --> B["Edge: header/request/connection limits"]
    B --> C["Streaming ingress: encoded byte limit"]
    C --> D{"Content-Encoding / transfer decoding?"}
    D --> E["Bounded decompression / decoded bytes"]
    E --> F["Parser quotas: depth, tokens, fields, parts"]
    F --> G["Schema & semantic budgets: strings, arrays, queries"]
    G --> H["AuthZ, operation/resource policy"]
    H --> I["Downstream: DB / regex / template / file / LLM"]
    I --> J["Bounded result + output validation"]
    C -.-> M["Structured size/denial telemetry"]
    E -.-> M
    F -.-> M
    G -.-> M
    I -.-> M
```

Ví dụ, một request có `Content-Encoding: gzip`:

```text
HTTP header & transport framing
       ↓
compressed payload bytes
       ↓ bounded decompressor
uncompressed bytes
       ↓ UTF-8 decoding
text/code points
       ↓ JSON parser
object nodes, keys, arrays, nesting depth
       ↓ business processing
database rows, regex operations, response bytes
```

**Giới hạn phải đặt ở các ranh giới thích hợp.** Nếu chỉ kiểm `Content-Length` của dữ liệu nén thì không khống chế được lượng RAM sau giải nén. Nếu chỉ kiểm `len(parsed_json)` ở một object Python thì không tính được bytes, số nested nodes hay chi phí parser trước đó.

## 5. Sáu đại lượng không thể dùng thay nhau

| Đại lượng | Ý nghĩa | Đo ở đâu? |
| --- | --- | --- |
| **Wire/encoded bytes** | Dữ liệu truyền đến tầng ingress, sau framing tùy proxy | Proxy/request stream counter |
| **Decoded/uncompressed bytes** | Kích thước sau decompress/transfer/content decoding | Bounded decompressor |
| **Text bytes** | UTF-8 bytes của một string sau decode | UTF-8 encoder/decoder |
| **Text length** | Code points hoặc UTF-16 code units/grapheme clusters | Validator theo contract |
| **Structural complexity** | JSON nodes, depth, keys, fields, elements, expressions | Streaming parser/AST validator |
| **Execution cost** | CPU, memory, DB rows, regex steps, output bytes, tokens | Worker/runtime/DB/LLM quotas |

Ví dụ chữ `é` có thể là **một Unicode code point** nhưng chiếm nhiều bytes trong UTF-8; phiên bản decomposed `e` + combining mark có số code points khác. Một emoji có thể chiếm **hai UTF-16 code units** trong JavaScript `string.length`. Không chọn ngẫu nhiên `length` làm “bytes limit”.

### Thiết kế “limit vector”

```yaml
# Chính sách minh họa, không phải cấu hình framework chạy trực tiếp.
operation: search-orders
ingress:
  maxEncodedBodyBytes: 65536
  allowCompression: false
schema:
  maxSearchTextCodePoints: 256
  maxFilterItems: 20
  maxJsonDepth: 12
  maxTotalFields: 80
execution:
  maxPageSize: 100
  maxBatchConcurrency: 4
  maxDbDurationMs: 2000
  maxResponseBytes: 1048576
```

Các số này chỉ là **fixtures để diễn giải quan hệ limits**, không phải chuẩn bảo mật toàn ngành. Chọn giới hạn sau khi đo distribution của traffic hợp lệ, semantics endpoint và giới hạn tài nguyên thực.

## 6. Đặt giới hạn theo công thức ngân sách tài nguyên

Một mô hình đơn giản cho lượng bộ nhớ khi nhiều requests được xử lý đồng thời:

\[
M_\text{peak} \approx N_\text{concurrent} \times
(B_\text{buffer} + M_\text{parse} + M_\text{working}) + M_\text{base}.
\]

Trong đó:

- \(N_\text{concurrent}\): số requests/jobs được xử lý cùng lúc.
- \(B_\text{buffer}\): bytes đang buffer ở app/SDK/proxy.
- \(M_\text{parse}\): memory tăng khi tạo AST/object graph.
- \(M_\text{working}\): memory cho business logic, intermediate results.
- \(M_\text{base}\): baseline memory của process/runtime.

Đây là **ước lượng định tính**, không phải upper bound bảo đảm: garbage collection, allocations, fragmentation, native libraries và decompressors có thể làm memory cao hơn.

### Đặt ngân sách phải kết hợp giới hạn đồng thời

Nếu mỗi request được phép tải tối đa `8 MiB` vào bộ nhớ, 200 requests đồng thời có thể riêng phần buffer đã tiêu thụ khoảng `1.6 GiB`, chưa kể parser objects, kết quả truy vấn và overhead. Giảm body limit hoặc dùng streaming có thể giúp nhưng không thay **concurrency/rate limits** và **worker memory quotas**.

### Limits theo vai trò và operation

Một admin import được phê duyệt có thể xử lý batch lớn qua **background job có quota và backpressure**; endpoint tìm kiếm công khai nên nhận payload rất nhỏ. Không tạo “global unlimited mode” chỉ vì một nghiệp vụ hợp lệ cần dữ liệu lớn.

## 7. Định nghĩa ngưỡng bằng bytes và đơn vị rõ ràng

Các từ `KB` và `MB` có thể mơ hồ. Nên ghi rõ:

- **kB** = 1.000 bytes, **MB** = 1.000.000 bytes.
- **KiB** = 1.024 bytes, **MiB** = 1.048.576 bytes.
- Với frameworks nhận chuỗi như `"1mb"`, cần xem **thư viện/phiên bản diễn giải ra bao nhiêu bytes**, không suy từ tên.

### Ví dụ contract thống nhất

```text
Endpoint: POST /api/orders/search
Raw JSON body cap: 64 KiB (65,536 bytes)
JSON depth cap: 12
searchText: max 256 Unicode code points
filters: max 20 items
pageSize: integer 1..100
Combined query cost: bounded by pre-reviewed filters
Response: max 1 MiB or pagination envelope
```

Đối với field text, nên chỉ rõ limit dùng **bytes, code points hay grapheme clusters**. Đối với người dùng nhập tiếng Việt nhiều dấu, emoji hoặc ký tự kết hợp, dùng `len` không thống nhất giữa Python, JavaScript và Java có thể tạo lỗi validation khó tái hiện.

### Luôn kiểm tra cả điều kiện bằng và vượt ngưỡng

Với limit \(L\):

| Số bytes | Expected |
| --- | --- |
| \(L-1\) | Được xem xét tiếp nếu dữ liệu hợp lệ |
| \(L\) | Được xem xét tiếp nếu quy tắc là **≤ L** |
| \(L+1\) | Bị từ chối trước phân tích/side effect tốn kém |
| Không khai kích thước trước | Streaming counter vẫn phải giới hạn |
| Header khai nhỏ nhưng stream lớn | Không tin header; chặn khi vượt |

**Không dùng Content-Length làm nguồn sự thật duy nhất** và không cấp phát buffer lớn theo một số do client tự khai.

## 8. Request line, URL, headers và cookies cũng cần limit

Một ứng dụng có thể giới hạn JSON body nhưng vẫn bị tiêu tốn tài nguyên khi nhận **URI rất dài, số lượng headers lớn hoặc cookies quá nhiều**. Những dữ liệu này thường được proxy/framework parse trước khi handler chạy.

### Các dimensions khác nhau

| Đầu vào | Limit cần xét | Hậu quả nếu thiếu |
| --- | --- | --- |
| URL/request target | Tổng bytes và số segments | Routing/decoding, logging, regex matching |
| Query string | Tổng bytes, số keys, số values/key | Parser allocations, filter explosion |
| Header section | Tổng bytes và số fields | Header compression/parse memory |
| Mỗi header value | Bytes/ký tự phù hợp | Huge cookies, authorization header abuse |
| Cookies | Tổng bytes, số cookie pairs | Parser/lookup overhead |
| Form field names | Name bytes, số distinct names | Hash-map growth, duplicate handling |
| Route/path params | Max length theo schema | Log/DB query/filename handling |

HTTP servers, reverse proxies và protocol versions có cấu hình khác nhau. **Request line, query string, header section, individual field limits** không nên được xem là cùng một knob.

### HTTP status thường gặp

- **413 Content Too Large**: request content/body vượt chính sách. Trong nhiều code bases tên cũ vẫn là `Payload Too Large`.
- **414 URI Too Long**: request target/URI quá dài.
- **431 Request Header Fields Too Large**: các trường header vượt chính sách.
- **400 Bad Request**: framing/syntax không hợp lệ, tùy loại lỗi.
- **422 Unprocessable Content** hoặc **400**: dữ liệu syntactically hợp lệ nhưng vi phạm contract như số phần tử quá lớn; chọn convention nhất quán.
- **429 Too Many Requests**: rate/quota request được thực thi; **không thay** body/complexity limits.

**Không khẳng định mọi proxy trả đúng mã giống nhau**: tùy cấu hình, một lỗi có thể khiến kết nối bị đóng trước khi app nhận request. Quan trọng hơn HTTP code là **không để bypass vào parser/worker**.

### Giá trị quá dài có thể trở thành injection dù không lớn

Ví dụ một header chứa CR/LF hoặc URL chứa encoded separators cần **validation/normalization đúng ngữ cảnh**. Hạn chế 4 KiB/header có thể giảm tác động log/CRLF injection, nhưng không ngăn một chuỗi ngắn tạo response splitting khi framework dùng sai APIs.

## 9. `Content-Length`, chunked transfer và giới hạn trong lúc đọc stream

`Content-Length` là metadata về kích thước theo HTTP framing. Khi nó hợp lệ, server có thể dùng nó để **từ chối sớm** nếu quá ngưỡng; nhưng không thể dùng riêng trường này làm bảo vệ duy nhất.

### Vì sao?

1. Client có thể truyền dữ liệu theo **chunked transfer** trong HTTP/1.1, không cần biết trước tổng body size.
2. HTTP/2 và HTTP/3 có framing/streaming semantics khác, không dựa vào header như HTTP/1.1.
3. Một reverse proxy có thể decompress/transform request trước khi app nhìn thấy.
4. HTTP framing không hợp lệ hoặc mâu thuẫn phải được **protocol parser xử lý thống nhất**, tránh các lớp hiểu khác nhau.
5. Request chậm có thể giữ connection/worker dù tổng bytes nhỏ: cần **read/idle/total deadlines** và tối đa concurrent streams.

### Mẫu đúng

```text
if validated Content-Length > limit:
    reject early

for each incoming chunk:
    if chunk_bytes > remaining_budget:
        reject and terminate/read cleanup according to server semantics
    account bytes
    stream to bounded parser or temporary storage
```

**Quan trọng:** phép trừ `remaining_budget` giúp tránh overflow khi `total + chunk.length` trên integer nhỏ. Trong Go/Java/Python/JS, dùng kiểu số và phép so sánh phù hợp; không chuyển giá trị chưa tin cậy thành số nguyên bị tràn.

### Không tự sửa raw HTTP framing

Việc tự parse headers `Transfer-Encoding` và `Content-Length` trong application thay vì dùng HTTP stack chuẩn có thể gây **desynchronization/request smuggling**. Đảm bảo gateway/server dùng parser đã được cập nhật và các lớp thống nhất semantics; ứng dụng enforce **actual stream bytes** ở abstraction đã được HTTP server cung cấp.

### Stream rejection và cleanup

Khi limit bị vượt, handler nên trả lỗi an toàn và **đóng/drain connection theo hướng dẫn runtime**, tránh để unread bytes phá lần request kế tiếp hoặc giữ worker vô hạn. Nếu đã phát hiện quá ngưỡng, **không tiếp tục đọc toàn bộ payload chỉ để log**, vì chính việc đó có thể bị lợi dụng.

## 10. Streaming, buffering và backpressure

Một cách viết thường gặp nhưng rủi ro là:

```js
// Anti-pattern: gom toàn bộ stream rồi mới kiểm tra.
const chunks = [];
for await (const chunk of request) {
  chunks.push(chunk);
}
const body = Buffer.concat(chunks);
if (body.length > MAX_BYTES) throw new Error("TOO_LARGE");
```

Trong mẫu trên, giới hạn xuất hiện **sau khi bộ nhớ đã được cấp phát**. Payload lớn có thể làm process OOM trước khi `if` chạy.

### Mẫu đúng về thứ tự

```text
read a chunk
  → account chunk size against remaining budget
  → reject if over budget
  → only then keep/parse/write the accepted chunk
  → apply backpressure instead of buffering unbounded queues
```

**Backpressure** có nghĩa consumer chỉ chấp nhận dữ liệu theo tốc độ xử lý/tài nguyên của mình; producer không được đẩy vô hạn vào các buffers trung gian. Với HTTP, Node streams, Go `io.Reader`, Python async streams hoặc Java reactive publishers, cơ chế cụ thể khác nhau; test ở **đúng framework và reverse proxy**.

### Không ghi file tạm trước rồi mới giới hạn disk

Streaming vào file cũng có thể gây **disk exhaustion** nếu không có quota. Cần:

- Counter số bytes thực sự ghi.
- Per-job temp directory, disk quota và cleanup trên failure.
- Giới hạn số file descriptors/file parts.
- Không dùng raw filename/path từ client làm quyền ghi.
- Nếu upload lớn hợp lệ, phân tách **staging storage, multipart upload quota và background validation**.

### Cấp phát buffer vẫn phải bounded

Một stream có thể phát ra một chunk rất lớn; hãy so với remaining budget **trước khi lưu**, và khi cần cắt chunk, không copy phần vượt giới hạn vào buffer. Đừng nhân/chuyển kích thước do client khai thẳng thành kích thước `new byte[...]`.

## 11. Multipart/form-data: giới hạn tổng, từng phần và số lượng parts

Upload form thường chứa **nhiều file và nhiều fields**. Chỉ đặt `maxFileSize` chưa đủ:

```text
Total multipart request ≤ policy total bytes
  ├─ number of parts ≤ maxParts
  ├─ number of files ≤ maxFiles
  ├─ each file bytes ≤ maxFileBytes
  ├─ each field text bytes ≤ maxFieldBytes
  ├─ filename/header bytes ≤ maxMetadataBytes
  └─ aggregate temp/output bytes ≤ disk quota
```

### Tình huống dễ bỏ sót

Một API cho tối đa 5 MiB/file nhưng không giới hạn **số files**. Attacker gửi rất nhiều file nhỏ, khiến parser tạo hàng trăm nghìn temp objects và FDs, dù mỗi file riêng lẻ hợp lệ.

### Giới hạn thực tế

| Kiểm soát | Vì sao |
| --- | --- |
| Tổng request bytes | Chặn body vượt phạm vi |
| Tổng phần/fields | Giảm parser allocations và hash maps |
| Số files | Giảm FD/inode/temp storage overhead |
| Bytes từng file | Chống một file riêng lẻ rất lớn |
| Bytes của field names/filenames | Tránh metadata abuse/log flood |
| Number of headers per part | Multipart có headers riêng cho từng part |
| Time-to-first-byte, read duration | Chống giữ kết nối bằng upload chậm |
| MIME/format policy | Không truyền mọi bytes vào mọi interpreter |
| Temp storage quota và cleanup | Giảm disk exhaustion |

### Không tin `Content-Type` hoặc filename

MIME từ client chỉ là **gợi ý**. Một file đặt tên `photo.png` có thể chứa archive, XML hoặc malformed parser input. Nhận diện format cần giới hạn bytes/time, và xử lý bằng worker sandbox có quota. **Filename** phải là dữ liệu hiển thị, không tự quyết định server path.

### Thông báo lỗi không làm lộ đường dẫn

Response nên trả mã lỗi như `FILE_TOO_LARGE` hoặc `TOO_MANY_PARTS` và limit hợp lệ nếu cần, nhưng không dump temp filesystem path, parser stack trace hay full nội dung file.

## 12. Compression: giới hạn nén và giải nén là hai bài toán

Một payload có **compressed size nhỏ** vẫn có thể bung thành **decoded size rất lớn**; thường được gọi là *decompression bomb*. Không thể dùng mỗi `Content-Length` để suy chi phí ở parser.

### Những đại lượng phải cân nhắc

```text
compressed_bytes ≤ C_max
decompressed_bytes ≤ U_max
expansion_ratio = decompressed_bytes / max(1, compressed_bytes)
decompression_CPU_time ≤ T_max
memory_peak ≤ M_max
nesting_layers ≤ D_max
```

**Không dùng tỉ lệ giải nén làm kiểm soát duy nhất.** Một file 1 byte không thể đại diện cùng nghĩa với file 1 MiB; mẫu số rất nhỏ làm ratio biến động mạnh. Cần **absolute output byte cap**, time/memory caps và optionally ratio policy để tăng độ nhạy.

### Kiểm tra trước và sau giải nén

1. Limit bytes đầu vào trên đường truyền hoặc file.
2. Chỉ chấp nhận compression formats được hỗ trợ.
3. Dùng **streaming/bounded decompressor**; kiểm tra output bytes **ngay khi tạo**.
4. Không giải nén toàn bộ vào RAM rồi mới đếm.
5. Giới hạn số lớp nested compression/decompression và parsing tiếp theo.
6. Nếu một proxy tự giải nén, xác định **proxy có limit decoded bytes hay chưa** và app nhận representation nào.

### Khi không cần compression ở request

Một JSON API nhỏ có thể **từ chối Content-Encoding không được hỗ trợ**, thay vì mở thêm bề mặt decompression chỉ vì HTTP clients có thể gửi gzip. Trả status phù hợp theo framework; ví dụ `415 Unsupported Media Type` khi representation/encoding không hỗ trợ có thể hợp lệ theo API contract.

## 13. JSON parsing: bytes nhỏ vẫn có thể tạo object graph phức tạp

Sau body byte limit, parser có thể phải xử lý:

- **Nesting depth:** objects/arrays lồng nhau sâu.
- **Node count:** tổng số objects, arrays, scalar values.
- **Array lengths:** một list rất nhiều phần tử.
- **Object keys:** số fields, duplicate keys, tên keys dài.
- **String/number tokens:** giá trị quá dài hoặc số có hàng nghìn chữ số.
- **Duplicate member behavior:** parser cuối cùng lấy giá trị đầu, cuối hoặc báo lỗi.
- **Unknown fields:** API chấp nhận trường bất kỳ khiến allocations/mass assignment.

### Chi phí không nhất thiết tỉ lệ với body bytes

Một JSON nhỏ nhưng lồng nhau rất sâu có thể kích hoạt recursion limit, stack exhaustion hoặc CPU-intensive validation trong custom parser. Một object lớn với nhiều repeated keys có thể gây **duplicate interpretation mismatch** giữa gateway, validator và service.

### Contract ví dụ

```json
{
  "q": "input text",
  "filters": ["OPEN", "PAID"],
  "cursor": null,
  "pageSize": 25
}
```

Chấp nhận tối đa 4 known fields, `q` dài tối đa 256 code points, `filters` tối đa 20 unique enum values, `cursor` thuộc type/length được định nghĩa và `pageSize` từ 1 đến 100. **Không chỉ kiểm `len(root) <= 4`**, vì keys có thể được gộp sau khi parser đã đọc JSON lớn hoặc duplicate keys.

### Parser budgets theo tầng

**Trước parser:** bytes limit, encoding validation và thời gian đọc.

**Trong parser nếu hỗ trợ:** max depth, max string/token length, field count và node count.

**Sau parser:** schema strict, unknown fields rejection, enum/range/array lengths và domain validation.

Nếu parser/library chỉ có thể kiểm depth **sau khi đã build full object graph**, coi đó là **defense bổ sung**, không phải biện pháp ngăn parse-time DoS. Chọn streaming parser hoặc parser có built-in quotas cho đường dữ liệu rủi ro cao.

## 14. XML, YAML, CSV và các parser có grammar riêng

Giới hạn request tổng vẫn có thể bị vượt theo **ngữ nghĩa parser** của từng định dạng:

| Định dạng | Nguy cơ | Biện pháp bổ sung |
| --- | --- | --- |
| XML | Entity expansion, DTD/external entity access, deep nesting | Tắt DTD/external entities khi không cần, depth/node/bytes/time caps |
| YAML | Aliases/anchors tạo graph phức tạp, custom tags/deserialization | Safe loader, alias/depth/size limits và schema strict |
| CSV | Dòng/cột quá dài, số records lớn, formula-like cells | Row/column/field caps, streaming parser, CSV injection policy |
| Markdown | Nested constructs, huge code blocks, raw HTML/plugins | Parser limits, sanitized HTML output, no arbitrary includes |
| GraphQL | Query depth, aliases, fields, resolver fan-out | Query complexity budgets, field-level authz, timeouts |
| HTML | Deeply nested DOM, external references, scripts | HTML parser budgets, sanitizer và origin/network policy |
| Archive manifests | Nested metadata và paths phức tạp | Count/size/depth/symlink policy |

### XML: kích thước sau entity expansion

XML nhỏ trên disk có thể expand thành text lớn nếu entity resolution được bật. **Entity expansion không phải vấn đề xử lý chỉ bằng Content-Length.** Ưu tiên disable các tính năng không cần ở parser, hạn chế external resolution, depth/nodes và CPU/time.

### YAML: safe loader chưa tự cho max alias expansion

Một loader hạn chế object constructors giúp giảm unsafe deserialization, nhưng **không tự bảo đảm** số alias expansions, object references hoặc recursion nằm trong giới hạn. Test giới hạn trên **thư viện/phiên bản thực**.

### CSV: input limit khác output injection

Một CSV có mỗi cell ngắn vẫn có thể bị spreadsheet diễn giải như **formula** nếu được mở trong Excel/Sheets. Size limit giảm DoS nhưng không thay policy **treat text as text** hoặc escape theo CSV consumer context.

## 15. Unicode, normalization và giới hạn chuỗi

Khái niệm “100 ký tự” **không có nghĩa thống nhất** giữa mọi runtime:

| Đơn vị | Ví dụ đếm | Điểm cần lưu ý |
| --- | --- | --- |
| UTF-8 bytes | `len(s.encode("utf-8"))` trong Python | Một code point có thể chiếm 1–4 bytes |
| Unicode code points | `len(s)` trong Python với `str` | Combining marks được tính riêng |
| UTF-16 code units | `s.length` trong JavaScript | Emoji ngoài BMP thường chiếm 2 units |
| Grapheme clusters | UI-perceived characters | Cần Unicode text segmentation, library/version |
| Normalized representation | NFC/NFKC tùy contract | Có thể đổi số bytes/code points và ngữ nghĩa |

### Ví dụ Python

```python
import unicodedata

def validate_display_name(raw: str) -> str:
    if not isinstance(raw, str):
        raise TypeError("NAME_MUST_BE_STRING")

    # Chính sách ví dụ: kiểm tra raw bytes trước khi normalize.
    if len(raw.encode("utf-8")) > 512:
        raise ValueError("NAME_RAW_BYTES_TOO_LARGE")

    normalized = unicodedata.normalize("NFC", raw)
    if not 1 <= len(normalized) <= 80:
        raise ValueError("NAME_LENGTH_INVALID")
    if len(normalized.encode("utf-8")) > 320:
        raise ValueError("NAME_UTF8_TOO_LARGE")

    return normalized
```

Đây là **validation theo contract ví dụ**, không phải luật cho mọi tên người. Nó **chưa** xử lý grapheme clusters, control chars, spoofing/confusables, prohibited categories hoặc business rules. Mục tiêu là phân biệt **raw byte budget** với **normalized text budget**.

### Không chuẩn hóa sau authorization

Nếu identifier dùng để xác định quyền được kiểm tra theo raw bytes nhưng database lookup dùng Unicode normalization/case folding khác, có nguy cơ **identity confusion**. Định nghĩa canonical identity ổn định và áp đồng nhất ở validation, authorization, cache keys và DB query.

### Không giới hạn theo số ký tự JS rồi giả định đó là bytes

```js
const s = "🔐";
console.log(s.length);                         // 2 UTF-16 code units
console.log([...s].length);                    // 1 Unicode code point
console.log(Buffer.byteLength(s, "utf8"));      // 4 UTF-8 bytes
```

**Nội dung Unicode hợp lệ không nên bị chặn chỉ vì không phải ASCII.** Với opaque identifiers có grammar hẹp, ASCII-only có thể đúng; với comments/tên tiếng Việt, cần dùng chính sách phù hợp field.

## 16. Canonicalization và double decoding làm lệch giới hạn

Một hệ thống có thể **percent-decode**, HTML entity decode, JSON unescape, Base64 decode hoặc decompress nội dung qua nhiều tầng. Mỗi transformation có thể thay đổi kích thước hoặc ý nghĩa của dữ liệu.

### Tình huống

```text
Client sends encoded input
  → gateway validates raw length
  → app decodes once
  → downstream tool decodes again
  → interpreted string differs from validated string
```

Không chỉ kích thước; logic authorization/allowlist cũng có thể bị lệch khi **kiểm tra representation A nhưng thực thi representation B**.

### Quy tắc

1. Xác định **canonical representation** cho từng field trước khi downstream interpretation.
2. Mỗi decode có **maximum input/output bytes**.
3. Không decode lặp đến “khi không còn ký tự escape”; số lượt decode phải nằm trong contract.
4. Đặt limit **trước khi parse**, **sau khi canonicalize** và trên **cấu trúc semantic** đã được hiểu.
5. Logs/audit phản ánh representation đã được validation, tránh raw control chars gây log spoofing.
6. Với identifiers/paths/URLs, validator và consumer phải dùng **cùng canonical semantics**.

### Base64 không phải compression nhưng vẫn cần budgets

Base64 thường làm chuỗi **dài hơn** so với bytes gốc, nhưng một trường Base64 lớn vẫn có thể gây memory copies và CPU decode. Nếu nhận Base64-encoded binary trong JSON, giới hạn **JSON body**, **encoded string length** và **decoded bytes**. Không tạo buffer decoded trước khi xác minh budget.

## 17. SQL/NoSQL queries: limit kích thước không sửa được injection

Một truy vấn SQL có bound parameters có thể vẫn gây DoS nếu user kiểm soát **số filters, số IDs, phạm vi thời gian hoặc page size**:

```sql
SELECT id, status
FROM orders
WHERE tenant_id = $1
  AND created_at >= $2
ORDER BY created_at DESC
LIMIT $3;
```

Giả sử ứng dụng đã parameterize `tenant_id`, `created_at` và `LIMIT` theo driver/dialect. Nó vẫn cần:

- `LIMIT` hợp lệ, ví dụ 1–100.
- Giới hạn số conditions và `IN` list elements.
- Deadline/statement timeout, index và query plan phù hợp.
- Tenant/owner authorization và minimum privileges.
- Giới hạn result rows/bytes và tránh OFFSET rất sâu.
- Concurrency cap cho queries tốn tài nguyên.

### SQL injection không bị ngăn bằng độ dài field

Một chuỗi rất ngắn vẫn có thể trở thành **SQL syntax** nếu giá trị bị ghép vào statement. Dùng **prepared/bound parameters**, allowlist cho identifiers/operators và tests trên actual ORM/driver.

### Batch `IN` list

```python
def validate_ids(ids: object) -> list[str]:
    if not isinstance(ids, list):
        raise ValueError("IDS_MUST_BE_ARRAY")
    if len(ids) > 100:
        raise ValueError("TOO_MANY_IDS")

    result: list[str] = []
    for item in ids:
        if not isinstance(item, str) or not 1 <= len(item) <= 64:
            raise ValueError("INVALID_ID")
        result.append(item)
    return result
```

Sau validation này, query builder vẫn phải dùng **bind values**, áp tenant filter và xử lý empty list rõ ràng. Không ghép `",".join(ids)` vào SQL source để “tối ưu” list.

### NoSQL và document filters

Một `find()` query nhận JSON object từ client có thể chứa operators hoặc nested conditions ngoài contract. Limit bytes/keys/depth/array items là cần thiết, nhưng phải **không nhận raw operator objects** nếu business chỉ cho phép giá trị đơn giản. Đặt **allowlist schema** để user không tự chọn `$where`/script/expression/query grammar.

## 18. Search, regex và ReDoS: kích thước pattern không bảo đảm chi phí nhỏ

**Regular expression Denial of Service (ReDoS)** thường xảy ra khi regex engine phải thử quá nhiều đường backtracking. Một **pattern ngắn** có cấu trúc không tốt vẫn có thể xử lý input ngắn hoặc vừa phải rất chậm.

### Ba chính sách khác nhau

1. **Input length cap:** tránh cho regex engine nhận dữ liệu quá lớn.
2. **Pattern grammar policy:** không cho user tùy ý tạo regex mạnh nếu chỉ cần literal search; escape như data hoặc dùng API tìm literal.
3. **Runtime budget:** dùng regex engine có guarantees phù hợp khi có thể; đặt timeout/resource limits với workload rủi ro cao.

### Không chỉ đặt `maxPatternLength = 100`

Một pattern có 30 ký tự vẫn có thể backtracking rất nặng trong một số engines. Test **algorithmic complexity** và tránh cấu trúc nested ambiguous quantifiers khi review regex do code viết.

### Literal search

Nếu UI chỉ cần tìm substring, đừng đổi user text thành regex source. Có thể dùng `str.includes`, substring search hoặc escaped literal regex theo API. Nếu business cung cấp regex search, giới hạn **pattern syntax, input length, run time, concurrent jobs và memory**, đồng thời không trao quyền chạy arbitrary code.

### Full-text query language

SQL parameter binding ngăn user input trở thành SQL grammar, nhưng một value được đưa vào full-text parser có thể là **query-language syntax**. Giới hạn số terms, depth, operators hoặc dùng plain-text query builders theo UX contract. Một search request quá phức tạp có thể gây DB CPU cao dù không có SQL injection.

## 19. Pagination, sorting và response-size limits

API có thể xử lý body rất nhỏ nhưng trả response quá lớn:

```json
{"pageSize": 999999999, "includeDetails": true}
```

### Cần giới hạn

- `pageSize` integer trong range cho phép.
- Max number of selected fields/relations theo user permissions.
- Max query result rows và result **bytes**.
- Max nested relational expansion, ví dụ `include`/`populate`.
- Max response serialization time và memory.
- Max offset hoặc dùng keyset pagination cho tập lớn.
- Caching theo tenant/permission; không cache response quá lớn vô hạn.

### Một mẫu validation nhỏ

```python
def parse_page_size(value: object) -> int:
    # Python bool là subclass của int, nên dùng type() khi contract chỉ nhận int.
    if type(value) is not int or not 1 <= value <= 100:
        raise ValueError("PAGE_SIZE_OUT_OF_RANGE")
    return value
```

### Output lớn có thể gây DoS sau DB

DB trả 100 rows, nhưng mỗi row chứa blob/JSON rất lớn; nếu API serialize cả object graph, response có thể vượt quota. Cần **projection** và **output byte budgets** độc lập, không chỉ row count. Đối với streaming responses, kiểm soát bytes và cancel downstream operation khi client disconnect.

### Sorting có hai chiều rủi ro

Sort field tùy ý có thể là **structural query injection** nếu ghép SQL, hoặc **performance abuse** nếu cho sort theo field không có index/expensive expression. Dùng enum→trusted column/expression mapping và measured query budgets.

## 20. File upload: raw bytes chưa đại diện chi phí parse

Một ảnh có kích thước file chỉ 500 KiB nhưng metadata chỉ định kích thước pixel cực lớn; một PDF nhỏ có thể khiến renderer mở nhiều pages/fonts/resources; một audio ngắn định dạng bất thường có thể khiến decoder lỗi hoặc lặp xử lý.

### Media budgets đa chiều

| Workload | Ngoài file bytes cần giới hạn |
| --- | --- |
| Ảnh | Width/height, **pixel count**, frames, metadata, decoded bytes |
| PDF | Page count, render resolution, fonts, embedded objects, CPU/time |
| Video | Duration, frames, resolution, channels, transcoded output bytes |
| Audio | Duration, sample rate, channels, expanded PCM bytes |
| Office docs | Embedded media, ZIP expansion, worksheet cells, macros policy |
| OCR | Pages/tiles, concurrent workers, text output bytes, time |
| Image thumbnail | Number of outputs, output dimensions, temp disk, subprocess lifetime |

### Pixel multiplication

Ước lượng frame RGBA:

\[
\text{raw pixel bytes} \approx \text{width} \times \text{height} \times 4.
\]

Đây chỉ là một **ước lượng**: decoder có buffers, color profiles, mipmaps, frames và overhead khác. Kiểm tra **width × height** bằng arithmetic không tràn số trước khi cấp phát; đặt max pixel count và worker memory budget.

### Đừng dùng image dimensions do client khai

Kích thước phải được đọc bằng parser đã giới hạn bytes/time, không tin metadata HTTP. Trong trường hợp định dạng phức tạp, ngay bước nhận diện cũng cần chạy trong **isolated worker** và không có quyền rộng.

## 21. Archive extraction: compressed bytes, file count và nested budgets

ZIP/TAR/7z và các formats đóng gói có thể chứa **rất nhiều entries**, nested archives, symlinks/hardlinks, sparse files hoặc dữ liệu nén có expansion ratio lớn.

### Một budget vector mẫu

```yaml
archivePolicy:
  maxUploadBytes: 10485760       # 10 MiB
  maxExtractedBytes: 104857600   # 100 MiB
  maxEntries: 1000
  maxSingleEntryBytes: 20971520  # 20 MiB
  maxNestedArchiveDepth: 2
  allowSymlinks: false
  allowHardlinks: false
  maxExtractionSeconds: 10
```

Các numbers là **ví dụ** và cần điều chỉnh theo sản phẩm. Quan trọng là enforcement trong khi extraction; **không tin advertised uncompressed sizes** trong archive metadata vì entries có thể khai sai.

### Tiếp cận an toàn

1. Chỉ extract vào **job-scoped directory**.
2. Mỗi entry, đếm uncompressed bytes **khi write**, không chỉ metadata.
3. Tính **aggregate extracted bytes**, bao gồm nested archives theo chính sách.
4. Giới hạn entry count, path length, nesting, CPU, memory, disk và wall-clock time.
5. Reject hoặc xử lý symlink/hardlink theo policy; phòng path traversal/TOCTOU.
6. Output vẫn là **untrusted artifacts** cho đến khi được kiểm tra và publish.

### Archive traversal và decompression bomb là hai vấn đề

Chặn `../` và symlink escapes là **path confinement**; giới hạn extracted bytes/count là **resource protection**. Cả hai cần thiết, và sandbox mount boundaries giúp giảm hậu quả nếu extractor có bug.

## 22. GraphQL và query languages: body nhỏ, execution tree lớn

Một GraphQL request text có thể ngắn nhưng gây rất nhiều database queries vì **nested relationships, aliases, field fan-out, pagination và recursive resolver calls**. Nếu chỉ giới hạn 64 KiB HTTP body, application vẫn có thể bị **query complexity DoS**.

### Các giới hạn cần thiết

- **Maximum query depth** của selections.
- **Total fields/selections**, aliases và fragments, kể cả fragment expansion.
- **Complexity score** theo cost của resolvers và cardinality dự kiến.
- **Per-connection/per-request resolver concurrency**.
- **Pagination caps** tại tất cả nested collection fields.
- **Batching limits** nếu API nhận nhiều operations trong một request.
- **Execution deadline**, timeout và downstream query budgets.
- **Field-level authorization** để một query ngắn không truy cập tài nguyên ngoài quyền.

### Không đánh đồng depth với cost

Một query độ sâu 2 có thể trả hàng triệu records nếu không có page caps; một query sâu 6 có thể rẻ nếu các fields là scalar đã biết. Complexity model nên phản ánh **business cardinality và chi phí resolver**, đồng thời có hard guards cho depth/nodes.

### Persisted queries

Cho phép client chọn giữa **persisted, reviewed query IDs** giúp giới hạn grammar/cost hơn là nhận mọi query arbitrary. Nhưng biến `variables` vẫn cần **schema, lengths, array sizes và authorization**. Một persisted query có thể bị lạm dụng bằng giá trị `first` quá lớn nếu không được giới hạn.

## 23. LLM và RAG: tokens, retrieval chunks và tool-loop budgets

Trong một agent LLM, **kích thước bytes** không đồng nhất với **số tokens** hoặc chi phí compute. Tokenization phụ thuộc model/version, ngôn ngữ, markup, code và dữ liệu đa phương thức. Một prompt nhỏ về bytes cũng có thể gây **tool loops** hoặc truy hồi nhiều tài liệu.

### Những ngân sách cần theo dõi

| Nguồn chi phí | Giới hạn gợi ý |
| --- | --- |
| User message | Bytes/characters và token count thực tế |
| Retrieved context | Số chunks, tổng tokens, bytes trên mỗi chunk |
| Conversation history | Maximum turns/tokens và truncation policy |
| Tool result | Max bytes/tokens và số tool results đưa lại model |
| Agent calls | Max model steps/iterations per request |
| Tool calls | Max count và loại tool theo authorization |
| Output generation | Max output tokens, wall-clock time, response bytes |
| Cost | Per-user/tenant/job token/currency budget |
| Memory writes | Size, count, TTL và scope của memory records |
| Multimodal | Image/audio/video processing limits theo provider/runtime |

### Token limit không chống prompt injection

Một câu chỉ thị giả có thể chỉ dài vài tokens. Việc cắt hết retrieved context có thể giảm chi phí nhưng không thay **trust labeling, source provenance và tool authorization**. Ngược lại, dữ liệu nguồn hợp lệ dài có thể bị cắt giữa chừng, làm model hiểu sai văn bản hoặc trích nguồn thiếu context.

### Bảo vệ tool broker

Nếu model đề xuất một tool tải 100.000 records, broker phải có **request schema và resource budget độc lập**, không tin lời model “chỉ cần lần này”. Với tool trả response lớn, **giới hạn response bytes trước khi đưa vào model context** và redact secrets theo policy.

### Tokenizer phải là nguồn đếm đúng

Ước lượng token từ `len(text)/4` hoặc count ký tự chỉ phù hợp để dự đoán sơ bộ; **không dùng làm chốt bắt buộc** khi billing/provider input limits cần exact model tokens. Lấy usage từ model/tokenizer tương ứng, đồng thời vẫn có **byte cap tại tool response** và budget cho media.

## 24. Queue, webhook và background jobs: kích thước không mất rủi ro khi bất đồng bộ

Một queue message do service nội bộ gửi có thể chứa dữ liệu bắt nguồn từ user. Nếu worker thấy message trên trusted bus rồi không giới hạn nữa, một input quá lớn có thể gây **DoS ở consumer** dù HTTP ingress đã có limit.

### Tách các tầng

```text
HTTP ingestion (body cap, tenant authorization)
  → producer (validated event schema, serialized byte cap)
  → message broker (native message size limits)
  → consumer (independent byte/decode/schema limits)
  → job worker (memory/time/output quotas)
  → result message (bounded payload or artifact reference)
```

### Các sai lầm thường gặp

- Producer gửi toàn bộ file Base64 trong message thay vì artifact reference.
- Broker giới hạn message bytes nhưng consumer **giải nén/decode** thành dữ liệu lớn.
- Retry một message sai format mãi mãi làm đầy queue.
- DLQ lưu raw message có secrets và không có retention.
- Consumer đọc 10.000 events vào RAM trước khi xử lý từng cái.
- Job output lớn quay lại queue và nhân đôi dữ liệu qua nhiều hops.

### Chính sách khuyến nghị

1. Message schema có version và known fields.
2. Bounded serialized bytes, depth, field counts, array sizes.
3. Consumer re-validates inputs, kể cả từ “internal” producer.
4. Bounded concurrency và processing deadlines.
5. Poison messages được route tới DLQ/quarantine theo retry policy, không chạy vô hạn.
6. Large payloads được lưu **object storage scoped by tenant/job**, queue chỉ chứa ID/capability ngắn hạn.
7. Không tự coi validation success ở service A là authorization của service B; mỗi boundary giữ quyền riêng.

### Queue limits khác product limits

Một broker có thể cho phép message tối đa 1 MiB nhưng nghiệp vụ `search-orders` chỉ cần 8 KiB. **Đừng để platform maximum trở thành application default.** Ngược lại, nếu nghiệp vụ gửi event 2 MiB hợp lệ, thiết kế file/object reference thay vì tăng limit của toàn broker.

## 25. Đồng bộ CDN, reverse proxy, API gateway và application

Trong production, request thường đi qua nhiều lớp:

```text
Client
  → CDN/WAF
  → load balancer/reverse proxy
  → API gateway/ingress
  → application framework
  → multipart/JSON decoder
  → domain handler
  → downstream worker/DB
```

Mỗi lớp có limit riêng: **max body, header bytes, URL length, request timeout, buffer size, streaming strategy, decompression behavior**. Nếu các lớp không thống nhất, user hợp lệ gặp lỗi khó hiểu, hoặc attacker khai thác sự chênh lệch ở chỗ dữ liệu bị decode trước một chốt.

### Nguyên tắc cấu hình

- **Tầng ngoài** có thể reject nhanh dữ liệu rõ ràng quá lớn.
- **Tầng trong** vẫn phải verify **actual bytes đã nhận**, không tin proxy luôn enforce.
- Đặt **limit theo route** nếu framework/proxy hỗ trợ; tránh tăng global limit chỉ vì endpoint upload.
- Ghi rõ mỗi limit áp trên **compressed hay decoded representation**.
- Với HTTP/2/3, xem thêm concurrent streams, header compression state và flow-control budgets.
- Khi proxy buffer request, kiểm tra **disk/temp-file quota** và idle/timeouts.
- Khi proxy decompress, limit decoded output phải nằm ở **tầng thật sự thực hiện giải nén**.

### Ví dụ kiến trúc upload

**API JSON nhỏ:** gateway body limit hẹp, application JSON size/depth/schema limit.

**Upload file lớn:** route chuyên biệt tới upload service/object storage với upload/session quota, multipart limits, streaming và background scan; không nâng global limit trên mọi API.

### Không xem WAF là phòng tuyến duy nhất

WAF có thể từ chối request quá dài hoặc signature đáng ngờ, nhưng **không thể biết mọi semantic budget**, ví dụ một GraphQL resolver fan-out hoặc regex query. Application/worker phải tự bảo vệ **chi phí xử lý**.

## 26. Rate limiting, concurrency và sự khuếch đại tài nguyên

Một attacker có thể gửi **nhiều requests nhỏ** hợp lệ để chiếm worker pool. Do đó limit mỗi request cần kết hợp:

| Quota | Bảo vệ điều gì |
| --- | --- |
| Requests/second theo principal/IP context | Tránh volume spikes |
| Concurrent requests/jobs theo tenant | Giảm áp lực worker pool |
| Active streaming uploads | Ngăn giữ connection lâu |
| Queue depth và job throughput | Giữ backpressure trên async pipeline |
| DB connections/queries | Giữ năng lực của storage |
| Bytes/sec và cumulative transfer quota | Giới hạn network/disk |
| CPU-time/compute budgets | Chặn xử lý đắt dù input nhỏ |
| Output bytes/tokens | Chặn phản hồi/LLM cost lớn |

### Không dùng IP làm identity duy nhất

NAT/proxies có thể khiến nhiều user chia IP; attacker phân tán traffic qua nhiều IP. Kết hợp **authenticated principal/tenant, API key, route, IP reputation và risk context** theo tính chất sản phẩm; kiểm soát false positives và không trừng phạt shared networks một cách mù quáng.

### Phép nhân khuếch đại

Một request 2 KiB có thể tạo 500 database reads và 20 MiB response. Có thể mô tả **amplification ratio**:

\[
A = \frac{\text{downstream bytes hoặc work units}}{\max(1,\text{input bytes})}.
\]

Không dùng ratio duy nhất làm tiêu chuẩn; một request nhỏ hợp lệ có thể trả một báo cáo lớn. Cần **absolute budgets** theo operation và business semantics.

## 27. Deadlines, cancellation và fail-safe cleanup

Một input đúng limit vẫn có thể giữ tài nguyên lâu do parser, network, DB lock, downstream tool hoặc client đọc response quá chậm.

### Các deadline khác nhau

1. **Header read timeout:** client không được gửi headers vô hạn chậm.
2. **Body read/idle timeout:** không để upload chậm chiếm connection mãi.
3. **Total request deadline:** toàn bộ handler có upper bound phù hợp.
4. **Downstream DB/tool timeout:** ngăn work tiếp diễn sau khi client đã timeout.
5. **Job execution deadline:** chặn unbounded CPU/memory của background workers.
6. **Response write deadline:** tránh chờ client không đọc kết quả.

### Propagate cancellation

Khi request bị chặn vì quá lớn hoặc hết hạn:

```text
reject request
  → stop/cleanup body parser and temporary files
  → cancel DB query/remote tool where supported
  → close/release connection according to protocol
  → rollback transaction; no unauthorized partial write
  → mark job FAILED_LIMIT and emit structured event
```

**Timeout không tự rollback mọi side effect.** Một email có thể đã gửi trước khi worker timeout; một DB write có thể đã commit. Cần **transaction boundaries, idempotency, output quarantine và reconciliation** phù hợp với operation.

### Fail closed không có nghĩa gây DoS cho chính mình

Khi phát hiện vượt limit, đừng cố đọc thêm hàng gigabyte để “xác minh” hoặc log toàn bộ payload. Trả lỗi **ngắn gọn**, giải phóng tài nguyên và áp connection handling theo framework. Không cho error handler tiếp tục gọi downstream parse hoặc raw fallback.

## 28. Go `net/http`: `MaxBytesReader` trước JSON decoder

Go cung cấp `http.MaxBytesReader` để **giới hạn bytes có thể đọc từ request body**. Ví dụ sau đặt limit trước khi `json.Decoder` đọc, từ chối request content encoding không được hỗ trợ, kiểm tra JSON chỉ có một value và đặt size limit cho từng field.

```go
package main

import (
    "encoding/json"
    "errors"
    "io"
    "net/http"
    "unicode/utf8"
)

const maxBodyBytes int64 = 64 * 1024

type SearchRequest struct {
    Query    string   `json:"q"`
    Filters  []string `json:"filters"`
    PageSize int      `json:"pageSize"`
}

func searchHandler(w http.ResponseWriter, r *http.Request) {
    if r.Method != http.MethodPost {
        http.Error(w, "method not allowed", http.StatusMethodNotAllowed)
        return
    }
    if r.Header.Get("Content-Encoding") != "" &&
       r.Header.Get("Content-Encoding") != "identity" {
        http.Error(w, "unsupported content encoding", http.StatusUnsupportedMediaType)
        return
    }
    if r.ContentLength > maxBodyBytes {
        http.Error(w, "content too large", http.StatusRequestEntityTooLarge)
        return
    }

    r.Body = http.MaxBytesReader(w, r.Body, maxBodyBytes)
    defer r.Body.Close()

    dec := json.NewDecoder(r.Body)
    dec.DisallowUnknownFields()
    var req SearchRequest
    if err := dec.Decode(&req); err != nil {
        var maxErr *http.MaxBytesError
        if errors.As(err, &maxErr) {
            http.Error(w, "content too large", http.StatusRequestEntityTooLarge)
        } else {
            http.Error(w, "invalid JSON", http.StatusBadRequest)
        }
        return
    }

    // Đảm bảo chỉ có một JSON top-level value.
    var trailing any
    if err := dec.Decode(&trailing); err != io.EOF {
        var maxErr *http.MaxBytesError
        if errors.As(err, &maxErr) {
            http.Error(w, "content too large", http.StatusRequestEntityTooLarge)
        } else {
            http.Error(w, "extra or invalid JSON", http.StatusBadRequest)
        }
        return
    }

    if utf8.RuneCountInString(req.Query) > 256 ||
       len(req.Filters) > 20 ||
       req.PageSize < 1 || req.PageSize > 100 {
        http.Error(w, "input limit exceeded", http.StatusBadRequest)
        return
    }

    // Phần tiếp theo: enum/domain validation, principal authz,
    // parameterized DB query và result-size limit.
    w.WriteHeader(http.StatusNoContent)
}
```

**Cảnh báo về snippet:** Đây là ví dụ **giới hạn body size**, chưa phải endpoint hoàn chỉnh: cần Content-Type validation, kiểm tra UTF-8 invalid sequences theo contract, max length/tập giá trị của mỗi filter và JSON duplicate-key policy. Go `encoding/json` không mặc định reject mọi duplicate keys; cần parser/validation khác nếu contract yêu cầu. `utf8.RuneCountInString` đếm code points, không phải grapheme clusters.

### Vì sao vẫn cần giới hạn tại proxy?

`MaxBytesReader` chỉ có hiệu lực khi handler **được gọi**. Headers/URI và buffering ở ingress có thể được xử lý **trước handler**; cần cấu hình HTTP server và reverse proxy riêng cho header/read/idle/time budgets.

### Response handling

Khi request quá lớn, HTTP stack/runtime có thể đóng kết nối sau lỗi; không giả định connection giữ được để phục vụ request tiếp theo. Kiểm thử với Content-Length và request streaming thực, không chỉ test `bytes.NewReader` với nội dung nhỏ.

## 29. Node.js/Express: JSON body limit và strict semantic schema

Express có body parsing middleware với `limit`. Trong mẫu sau, endpoint **không chấp nhận compressed request body** ở tầng parser, và schema validation diễn ra sau khi body đã được middleware giới hạn.

```js
import express from "express";

export const app = express();

app.post(
  "/api/orders/search",
  express.json({
    limit: "64kb",
    strict: true,
    inflate: false,
    type: "application/json",
  }),
  (req, res) => {
    if (!req.is("application/json")) {
      return res.status(415).json({ code: "JSON_REQUIRED" });
    }

    const body = req.body;
    if (!body || typeof body !== "object" || Array.isArray(body)) {
      return res.status(400).json({ code: "INVALID_BODY" });
    }
    const keys = Object.keys(body);
    if (keys.some((k) => !["q", "filters", "pageSize"].includes(k))) {
      return res.status(400).json({ code: "UNKNOWN_FIELD" });
    }
    if (typeof body.q !== "string" ||
        [...body.q].length > 256 ||
        !Array.isArray(body.filters) ||
        body.filters.length > 20 ||
        !Number.isInteger(body.pageSize) ||
        body.pageSize < 1 || body.pageSize > 100) {
      return res.status(400).json({ code: "INVALID_LIMIT" });
    }
    if (!body.filters.every(
      (v) => typeof v === "string" && ["OPEN", "PAID"].includes(v)
    )) {
      return res.status(400).json({ code: "INVALID_FILTER" });
    }

    // Không chạy query trước khi validate + authz.
    // Repo layer phải dùng bind parameters, tenant scope và query timeout.
    return res.status(200).json({ items: [], nextCursor: null });
  },
);

app.use((err, req, res, next) => {
  if (err?.type === "entity.too.large") {
    return res.status(413).json({ code: "BODY_TOO_LARGE" });
  }
  if (err?.type === "encoding.unsupported") {
    return res.status(415).json({ code: "UNSUPPORTED_ENCODING" });
  }
  if (err instanceof SyntaxError && err?.status === 400) {
    return res.status(400).json({ code: "INVALID_JSON" });
  }
  return next(err);
});
```

### Điều gì được bảo vệ?

Middleware giới hạn JSON body trước khi tạo `req.body`; semantic schema giới hạn string/array/pageSize và **unknown fields**. Nhưng:

- `"64kb"` cần xác minh semantics bytes theo **body-parser/Express version**.
- `[...body.q].length` đếm Unicode code points, không phải UTF-8 bytes; body limit xử lý một budget khác.
- Express JSON decoder mặc định không chắc reject duplicate keys: nếu business yêu cầu, dùng validation/parser phù hợp.
- `limit` của route không thay header/URL/connection budgets ở Node HTTP server/proxy.
- `inflate: false` chỉ giới hạn content encoding **theo middleware**; proxy bên ngoài có thể đã decompressed.
- Thêm authentication, authorization, retry/timeout, rate limits và response quotas cho service thật.

### Vì sao không dùng global `express.json({limit:"100mb"})`?

Một endpoint import lớn không nên nới body cap của **mọi endpoint login/search/webhook**. Đặt route-specific policy và dùng **streaming upload service** nếu cần file lớn hợp lệ.

## 30. Python: streaming helper với ngân sách bytes

Ví dụ sau tách **logic đếm bytes** khỏi web framework để dễ kiểm thử. Hàm nhận `AsyncIterable[bytes]` và chỉ yield chunk sau khi xác minh budget.

```python
from collections.abc import AsyncIterable, AsyncIterator

class InputTooLarge(Exception):
    pass

async def bounded_chunks(
    source: AsyncIterable[bytes],
    *,
    max_bytes: int,
) -> AsyncIterator[bytes]:
    if max_bytes < 0:
        raise ValueError("NEGATIVE_LIMIT")

    total = 0
    async for chunk in source:
        if not isinstance(chunk, bytes):
            raise TypeError("EXPECTED_BYTES")

        # So sánh trước khi giữ chunk/cộng tổng.
        if len(chunk) > max_bytes - total:
            raise InputTooLarge("BODY_TOO_LARGE")

        total += len(chunk)
        yield chunk

async def collect_bounded(
    source: AsyncIterable[bytes], max_bytes: int
) -> bytes:
    chunks = [
        chunk async for chunk in bounded_chunks(
            source, max_bytes=max_bytes
        )
    ]
    return b"".join(chunks)
```

### Hạn chế và tích hợp thật

`collect_bounded` vẫn **buffer toàn bộ dữ liệu được phép**, nên chỉ dùng với limits nhỏ; đối với uploads, stream vào file/storage có quota và dừng khi vượt. Upstream streaming API có thể cung cấp một chunk rất lớn; helper không ngăn cấp phát upstream trước khi yield. Cần **server-level max body, chunk/flow control, request deadlines và max concurrency**.

Nếu framework đã tự parse JSON/form trước khi handler nhận `stream`, việc gọi helper **sau bước đó đã quá muộn**. Đặt limit ở **HTTP adapter/middleware phù hợp** với thứ tự receive/body parsing thực tế.

### Bounded JSON parse sau ingress

```python
import json

def parse_small_search_json(body: bytes) -> dict:
    if len(body) > 64 * 1024:
        raise InputTooLarge("BODY_TOO_LARGE")

    try:
        value = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):
        raise ValueError("INVALID_JSON") from None

    if not isinstance(value, dict) or set(value) - {
        "q", "filters", "pageSize"
    }:
        raise ValueError("INVALID_SCHEMA")
    if not isinstance(value.get("q"), str) or len(value["q"]) > 256:
        raise ValueError("INVALID_QUERY")
    filters = value.get("filters")
    if not isinstance(filters, list) or len(filters) > 20:
        raise ValueError("INVALID_FILTERS")
    if any(v not in ("OPEN", "PAID") for v in filters):
        raise ValueError("INVALID_FILTERS")
    size = value.get("pageSize")
    if type(size) is not int or not 1 <= size <= 100:
        raise ValueError("INVALID_PAGE_SIZE")
    return value
```

**Lưu ý quan trọng:** `json.loads` đã tạo object graph trước khi kiểm semantic limits; input bytes cap giúp chặn bodies quá lớn nhưng **không thay parse-time depth/token limits** cho parser chịu tấn công. Python JSON default có thể chấp nhận duplicate keys, và `NaN`/`Infinity` theo cấu hình mặc định; production contract có thể cần custom hooks để reject. Ví dụ này dành cho request nhỏ, không tự động an toàn cho arbitrary nested JSON.

## 31. Java/Spring: multipart, JSON và validation ở những tầng khác nhau

Trong Spring Boot MVC, những properties như `spring.servlet.multipart.max-file-size` và `spring.servlet.multipart.max-request-size` dùng cho **multipart uploads trong Servlet stack**, không đồng nghĩa mọi JSON request đều được giới hạn cùng mức.

### Application configuration

```yaml
# Spring Boot Servlet MVC — ví dụ, xác minh trên phiên bản triển khai.
spring:
  servlet:
    multipart:
      max-file-size: 5MB
      max-request-size: 8MB
```

Nếu dùng **Spring WebFlux**, `spring.codec.max-in-memory-size` có thể giúp hạn chế dữ liệu **được buffer bởi codecs**, nhưng **không phải một total HTTP request body limit universal**. Nếu dùng embedded Tomcat/Jetty/Undertow hoặc chạy sau proxy, cần cấu hình **connector/server/proxy limits** theo thực tế.

### Jakarta Bean Validation cho semantic budgets

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.List;

public record SearchRequest(
    @NotNull @Size(max = 256) String q,
    @NotNull @Size(max = 20)
    List<@Pattern(regexp = "OPEN|PAID") String> filters,
    @NotNull @Min(1) @Max(100) Integer pageSize
) {}

@RestController
class SearchController {
    @PostMapping("/api/orders/search")
    public ResponseEntity<?> search(@Valid @RequestBody SearchRequest request) {
        // Kiểm tra principal/tenant, bind SQL và DB timeout ở service/repository.
        return ResponseEntity.ok(java.util.Map.of("items", java.util.List.of()));
    }
}
```

**Chú ý:** Snippet bỏ imports annotation của Spring để tập trung vào contract; cần thêm `org.springframework.web.bind.annotation.*`, `ResponseEntity` và framework validation starter trong project. Jakarta `@Size` trên Java `String` đếm độ dài theo Java/UTF-16 units, **không tương đương UTF-8 bytes hoặc grapheme clusters**. Nếu business contract cần code points/bytes, viết validator tương ứng.

### Tránh limit ở service sau `@RequestBody`

Khi method nhận DTO, framework đã parse body **trước khi method chạy**. Việc check `request.q().length()` trong controller không giảm hoàn toàn **parser-time resource cost**; cần request body size enforcement ở server/filter đúng thứ tự và decoder limits.

### Error handling

Map lỗi multipart quá lớn, JSON validation và server limits thành response có **status/code rõ nhưng không lộ stack trace hoặc raw body**. Test behavior trên actual proxy/container, vì cùng một request có thể bị reject ở tầng khác trước Spring.

## 32. ASP.NET Core/Kestrel: request body và multipart limits

Với ASP.NET Core, **Kestrel** có `MaxRequestBodySize`; form parsing còn có `FormOptions` với limits riêng.

### Ví dụ minimal app

```csharp
using Microsoft.AspNetCore.Http.Features;

var builder = WebApplication.CreateBuilder(args);

builder.WebHost.ConfigureKestrel(options =>
{
    // 64 KiB — áp toàn bộ request bodies do Kestrel quản lý.
    options.Limits.MaxRequestBodySize = 64 * 1024;
});

builder.Services.Configure<FormOptions>(options =>
{
    options.ValueCountLimit = 32;
    options.KeyLengthLimit = 128;
    options.ValueLengthLimit = 1024;
    options.MultipartBodyLengthLimit = 64 * 1024;
});

var app = builder.Build();

app.MapPost("/api/orders/search", (SearchRequest request) =>
{
    if (request.Q is null || request.Q.Length > 256 ||
        request.Filters is null || request.Filters.Length > 20 ||
        request.PageSize is < 1 or > 100)
    {
        return Results.BadRequest(new { code = "INVALID_LIMIT" });
    }
    // Dùng ORM binding, tenant authz, DB budget.
    return Results.Ok(new { items = Array.Empty<object>() });
});

app.Run();

public record SearchRequest(string? Q, string[]? Filters, int PageSize);
```

### Limit này chưa giải quyết tất cả

- Body cap `64 KiB` của Kestrel trong ví dụ là **cấp server**; endpoint upload riêng cần cấu hình riêng thay vì nới global mà không kiểm soát.
- `FormOptions` chỉ liên quan **form/multipart parsing**; không phải JSON structural-depth budget.
- `Request.Q.Length` đếm **UTF-16 code units**; nếu contract yêu cầu Unicode scalar values phải chọn API đếm khác.
- Khi chạy sau IIS, nginx, YARP, ingress hoặc hosting environment khác, **lớp trước có limit riêng** và có thể xử lý/buffer data trước Kestrel.
- Một request HTTP/2/3 cũng cần connection/stream/header budgets, timeouts và max concurrency.
- Authentication, authorization và query semantics chưa được trình bày trong snippet.

### File upload lớn hợp lệ

Đừng giữ `64 KiB` rồi tăng lên 1 GiB cho mọi API. Thiết kế route upload riêng với **request streaming, file/part quotas, temp storage, content scanning, object authorization và job processing**.

## 33. Streaming upload có quota: thiết kế trước khi chọn library

Một thiết kế tốt cho file lớn là **gán upload session** cho authenticated user/tenant, chặn input vượt quota ngay khi stream và chỉ publish sau validation.

```mermaid
flowchart LR
    A["User creates upload session"] --> B["AuthZ + expected content policy"]
    B --> C["Preallocated size/disk/byte quota"]
    C --> D["Streaming receiver counts actual bytes"]
    D -->|"within budget"| E["Quarantined job-scoped artifact"]
    D -->|"exceeds budget"| X["Reject + cleanup temp data"]
    E --> F["Bounded format parser / scanner"]
    F --> G["Ownership + output validation"]
    G --> H["Publish authorized artifact ID"]
```

### Server-assigned IDs và paths

Client có thể gửi `filename` để hiển thị, nhưng **không được tự chọn host absolute path hoặc storage key của tenant khác**. Server tạo opaque upload session ID và quarantine key. Bảo đảm upload ownership, expiry, idempotency và authorization ở bước finalization.

### Resume/multipart uploads

Nếu hỗ trợ resumable upload:

1. Mỗi chunk có size limit và offset/range validation.
2. **Cumulative received bytes** không được vượt session quota.
3. Overlaps, duplicate chunks và out-of-order behavior có policy.
4. Completion xác minh aggregate length/checksum/parts.
5. Dữ liệu chưa hoàn tất có retention và garbage collection.
6. Temporary storage quota áp theo tenant và toàn cluster.

### Không tin file size do client công bố

`Content-Length` hoặc `expectedSize` có thể giúp reserve quota/từ chối sớm, nhưng **actual received bytes** phải được đếm và kiểm tra. Một user có thể không gửi đủ bytes hoặc gửi quá nhiều; cả hai là trạng thái cần xử lý.

### Concurrency trên upload

Một file 20 MiB có thể hợp lệ; 1.000 uploads song song vẫn làm cạn network/disk/inodes. Giới hạn **active sessions per principal/tenant**, byte throughput và storage reservation, không chỉ max file bytes.

## 34. Logging, error response và privacy khi từ chối quá lớn

Một ứng dụng chống DoS thất bại nếu mỗi lần reject request lại **log toàn bộ body bị từ chối** hoặc tạo một exception stack dài kèm hàng megabyte user input.

### Event schema đề xuất

```json
{
  "event": "input.limit.rejected",
  "service": "search-api",
  "operation": "orders.search",
  "limitType": "JSON_BODY_BYTES",
  "configuredLimitBytes": 65536,
  "observedBytesAtRejection": 65537,
  "decision": "REJECTED",
  "httpStatus": 413,
  "tenantRef": "pseudonymous-tenant",
  "traceId": "trace-fixture-041",
  "policyVersion": "input-limits-v3"
}
```

Đây là **fixture**, không phải log thật. `observedBytesAtRejection` có thể chỉ là **lower bound** khi dừng đọc ở byte đầu vượt limit; không diễn giải nó thành full body length nếu không có evidence.

### Không log

- Raw request body, uploaded files hoặc unbounded first/last N bytes.
- Authorization headers/cookies, tokens, client secrets.
- Full query strings nếu chứa PII hoặc credentials.
- Stack traces/public errors chứa server paths, parser internals, connection strings.
- Metric labels có user-supplied paths/IDs hoặc raw payload fragments.

### Public response có ích

```json
{
  "code": "BODY_TOO_LARGE",
  "message": "Nội dung yêu cầu vượt giới hạn cho thao tác này.",
  "maxBytes": 65536
}
```

Nếu public limits có thể công khai, có thể trả `maxBytes` giúp client tự điều chỉnh; không trả thông tin server internals. Với một số endpoint nhạy cảm, chỉ cần code lỗi nhất quán.

### Tránh tạo response quá lớn

Đừng liệt kê hàng nghìn validation errors cho một JSON có nhiều trường. Giới hạn **số errors**, error text length và response bytes. Sau một lỗi nghiêm trọng, ngừng business execution và cleanup storage/transaction.

## 35. Chọn giới hạn từ dữ liệu hợp lệ và rollout an toàn

Đặt limit quá nhỏ có thể làm hỏng uploads/tìm kiếm của người dùng thật; đặt quá lớn tạo nguy cơ DoS. Phương pháp triển khai:

1. Phân nhóm endpoint và client/workflow.
2. Đo distribution của **encoded bytes, decoded bytes, field counts, depth, arrays, processing time, response bytes** với telemetry đã redact.
3. Xác định use cases hợp lệ có payload lớn, cung cấp **stream/batch jobs** thay vì tăng mọi limit.
4. Đề xuất ngưỡng và tài liệu hóa **đơn vị, tầng enforce và expected status**.
5. Chạy **shadow monitoring** hoặc canary trên traffic sample nếu có thể, không ghi raw payload.
6. Kiểm tra false positives: mobile/network retries, file workflows, multilingual text, legacy clients.
7. Rollout theo route/tenant cohort, theo dõi 413/4xx và task completion/latency.
8. Có rollback **có kiểm soát**, không tự vô hiệu hóa limit khi có spike.
9. Tạo support guidance: tối đa file, pagination, split batch, compress đúng policy.
10. Định kỳ xem lại theo dependency/framework upgrades và attack patterns.

### Một giới hạn không phải số bất biến vĩnh viễn

Với hệ thống cập nhật parser hoặc thêm tính năng mới, max depth/array count có thể cần thay đổi. Mọi thay đổi nên có **owner, policy version, evidence, regression tests và tác động tới resource budget**.

### Hai tác động cần đo song song

**Security effect:** memory/CPU/timeout incidents giảm, fewer oversized requests reaching parsers, bounded cost.

**Product effect:** tỷ lệ request hợp lệ bị reject, upload success rate, task completion, latency và support tickets. Chỉ khi xem cả hai mới biết limit có phù hợp.

## 36. Ma trận kiểm thử Input size limit theo từng ranh giới

Một test tốt có **preconditions rõ, input hợp lệ ở ngưỡng, input vượt ngưỡng, expected error và no unauthorized side effects**. Không chỉ assert request trả 413 rồi bỏ qua trạng thái downstream.

| Boundary | Test scenario | Expected oracle |
| --- | --- | --- |
| Request bytes | \(L-1\) bytes | Được xử lý nếu schema hợp lệ |
| Request bytes | Đúng \(L\) bytes | Theo policy ≤ L, không bị sai off-by-one |
| Request bytes | \(L+1\) bytes | Reject trước business execution |
| Request bytes | `Content-Length` > L | Reject sớm nếu metadata hợp lệ |
| Request bytes | `Content-Length` không có | Stream counter vẫn enforce |
| Request bytes | HTTP/1.1 chunked, tổng > L | Reject đúng theo actual received bytes |
| Request bytes | Body stream bị ngắt | Cleanup, không publish partial artifacts |
| Request bytes | Client gửi chậm | Read/idle deadline được áp |
| HTTP headers | Tổng header bytes quá lớn | HTTP layer reject |
| HTTP headers | Quá nhiều header fields/cookies | Header count/size limits |
| HTTP request target | URL rất dài | URI cap/appropriate error |
| Query params | Nhiều key/value hoặc repeated keys | Parser/endpoint policy không bỏ sót |
| Compression | Encoded bytes hợp lệ, decoded > cap | Bounded decompressor reject |
| Compression | Nested compression không được phép | Reject theo policy |
| Compression | Ratio cao, output nhỏ | Không false block nếu contract cho phép |
| Compression | Decompressor timeout | Cleanup không giữ worker |
| Encoding | Malformed UTF-8 | Reject/handle theo contract |
| Unicode | Vietnamese combining marks | Đếm đúng unit và normalize nhất quán |
| Unicode | Emoji UTF-16 surrogate pair | Không nhầm JS length là bytes |
| Canonicalization | Encoded input dài ra sau decode | Post-decode cap |
| Canonicalization | Double-encoded field | Không decode lặp ngoài contract |
| JSON | Deep nested array/object | Parse-time depth budget/reject |
| JSON | Một array > maxItems | Reject trước expensive business logic |
| JSON | Rất nhiều fields | Field count/unknown field policy |
| JSON | Duplicate keys | Policy nhất quán giữa parser và validator |
| JSON | String token quá dài | String length cap/parse quota |
| JSON | NaN/Infinity/huge numeric literal | Number grammar và parser resource policy |
| Multipart | Một file > maxFileBytes | Reject, delete partial temp data |
| Multipart | Nhiều file nhỏ > maxFiles | Part/file count cap |
| Multipart | Rất nhiều fields | Field count/metadata budget |
| Multipart | Filename/header quá dài | Metadata cap, no unsafe file path |
| Multipart | Tổng bytes > cap nhưng từng part dưới cap | Aggregate budget reject |
| Multipart | MIME name khác actual content | Format validator rejects/chooses parser safely |
| Upload | Resume nhiều chunks vượt session quota | Cumulative byte cap |
| Upload | Duplicate overlapping chunks | Offset/idempotency policy |
| Upload | Two tenants, mixed artifact IDs | Cross-tenant authorization deny |
| Archive | Uncompressed bytes vượt cap | Extractor reject during write |
| Archive | Số entries vượt cap | Bounded extraction |
| Archive | Nested archive quá sâu | Depth cap |
| Archive | Symlink/traversal-like entry | File isolation and path validation |
| Archive | Advertised size nhỏ nhưng output lớn | Count actual written bytes |
| Media | Image width × height quá lớn | Preallocation pixel budget |
| Media | Nhiều animation frames | Frame count/duration cap |
| PDF | Nhiều pages hoặc complex resources | Page, time, memory budget |
| Video/audio | Duration/output vượt cap | Decoder job bounded |
| Regex | Input dài với pattern phức tạp | Budget timeout, no worker exhaustion |
| Regex | Short but expensive pattern | Complexity controls beyond bytes |
| SQL | `IN` list vượt maxIDs | Reject trước query |
| SQL | Page size lớn | Range cap, DB row/response limits |
| SQL | Field value chứa SQL-like text | Still bound data, not SQL source |
| SQL | Query quá chậm dù input nhỏ | DB statement timeout |
| NoSQL | Nested operator objects | Strict schema and depth/field limits |
| GraphQL | Query depth vượt cap | Reject before execution |
| GraphQL | Alias/fan-out vượt complexity budget | Cost limiter |
| GraphQL | Persisted query với variables quá lớn | Variables schema + budget |
| LLM | Huge retrieved document | Chunk/token/tool-response caps |
| LLM | Short prompt dẫn đến many tool calls | Agent iteration/quota policy |
| LLM | Token count lệch bytes | Model-specific tokenizer usage |
| Queue | Message nhỏ, decoded object lớn | Consumer decode budget |
| Queue | Poison message retry loop | Bounded retries/DLQ |
| Queue | Batch quá nhiều messages | Consumer concurrency/backpressure |
| Gateway | Proxy rejects before app | No app-side effects |
| Gateway | Proxy/handler limit disagreement | Documented behavior; no bypass |
| Response | Small query returns large rows/blobs | Row/byte cap on output |
| Concurrency | N parallel requests individually valid | Per-tenant/job/concurrency quota |
| Deadline | Client disconnect during DB work | Cancellation or bounded completion |
| Timeout | Side effect occurs before timeout | Transaction/idempotency reconciliation |
| Observability | Oversize content includes fake secret | Logs do not include raw payload |
| Observability | Error burst | Bounded event emission and metric labels |
| Policy rollout | Legacy legitimate upload | Correct route-specific workflow |
| Policy failure | Limit config unavailable | Defined fail policy, no unlimited fallback |

### Chuẩn bị fixture đúng

Để test `L+1` bytes, nên **tạo dữ liệu có độ dài bytes chính xác** ở lớp được kiểm thử. Đừng dùng string đa ngôn ngữ rồi giả định `length === byte length`. Với JSON, whitespace/escaping và UTF-8 encoding cũng làm thay body bytes.

### Hai test oracle không thể bỏ

1. **Positive baseline:** input hợp lệ dưới limit chạy đúng và trả expected data.
2. **No side effects:** input bị reject không tạo DB mutation, file upload published, email gửi hoặc background job ngoài ý muốn.

Một test chỉ kiểm 413 có thể pass ngay cả khi API tạo job **trước khi** parser nhận ra payload quá lớn.

## 37. Python/pytest: unit tests cho streaming byte budget

Sử dụng helper `bounded_chunks` ở mục 30. Tests dùng **async generators in-memory**, không cần mạng/DB thật.

```python
import pytest

async def make_chunks(parts):
    for part in parts:
        yield part

@pytest.mark.asyncio
async def test_exact_limit_passes():
    result = await collect_bounded(
        make_chunks([b"1234", b"5678"]),
        max_bytes=8,
    )
    assert result == b"12345678"

@pytest.mark.asyncio
async def test_one_byte_over_limit_rejected():
    with pytest.raises(InputTooLarge, match="BODY_TOO_LARGE"):
        await collect_bounded(
            make_chunks([b"1234", b"56789"]),
            max_bytes=8,
        )

@pytest.mark.asyncio
async def test_no_content_is_allowed_with_zero_limit():
    assert await collect_bounded(
        make_chunks([]),
        max_bytes=0,
    ) == b""

@pytest.mark.asyncio
async def test_single_chunk_over_budget_is_rejected():
    with pytest.raises(InputTooLarge):
        await collect_bounded(
            make_chunks([b"x" * 9]),
            max_bytes=8,
        )

@pytest.mark.asyncio
async def test_multibyte_utf8_is_counted_as_bytes():
    text = "🔐".encode("utf-8")
    assert len(text) == 4
    assert await collect_bounded(make_chunks([text]), 4) == text
    with pytest.raises(InputTooLarge):
        await collect_bounded(make_chunks([text]), 3)
```

### Test thiếu chức năng gì?

Helper này chỉ kiểm **bytes đã được nhận**. Nó không kiểm HTTP framing, proxy, decompression, parser depth, temporary files hoặc cancellation. Khi tích hợp framework, tạo **E2E test đi qua HTTP server thật** với `Content-Length`, chunked/streaming và missing-length cases.

### Unit test semantic schema

```python
import json

def test_search_json_within_budget():
    body = json.dumps({
        "q": "Nguyễn",
        "filters": ["OPEN"],
        "pageSize": 25,
    }, ensure_ascii=False).encode("utf-8")
    assert parse_small_search_json(body)["q"] == "Nguyễn"

def test_array_over_limit_is_rejected():
    body = json.dumps({
        "q": "ok",
        "filters": ["OPEN"] * 21,
        "pageSize": 25,
    }).encode("utf-8")
    with pytest.raises(ValueError, match="INVALID_FILTERS"):
        parse_small_search_json(body)

def test_page_size_bool_must_not_be_accepted():
    body = b'{"q":"ok","filters":[],"pageSize":true}'
    with pytest.raises(ValueError, match="INVALID_PAGE_SIZE"):
        parse_small_search_json(body)

def test_unknown_fields_are_rejected():
    body = b'{"q":"ok","filters":[],"pageSize":2,"unsafe":true}'
    with pytest.raises(ValueError, match="INVALID_SCHEMA"):
        parse_small_search_json(body)
```

Với các tests trên, **không lặp lại logic validator trong test**; import production function. Đừng chỉ assert HTTP code: integration phải quan sát parser, DB/queue và output state.

## 38. Go `httptest`: test body limit trước business handler

Sử dụng `searchHandler` ở mục 28, test bằng `net/http/httptest`:

```go
package main

import (
    "net/http"
    "net/http/httptest"
    "strings"
    "testing"
)

func TestOversizedRequestIsRejected(t *testing.T) {
    payload := `{"q":"` + strings.Repeat("x", 70*1024) +
        `","filters":[],"pageSize":25}`

    req := httptest.NewRequest(
        http.MethodPost, "/api/orders/search", strings.NewReader(payload),
    )
    recorder := httptest.NewRecorder()
    searchHandler(recorder, req)

    if recorder.Code != http.StatusRequestEntityTooLarge {
        t.Fatalf("expected 413, got %d", recorder.Code)
    }
}

func TestSmallRequestSucceeds(t *testing.T) {
    body := `{"q":"ok","filters":["OPEN"],"pageSize":25}`
    req := httptest.NewRequest(
        http.MethodPost, "/api/orders/search", strings.NewReader(body),
    )
    recorder := httptest.NewRecorder()
    searchHandler(recorder, req)

    if recorder.Code != http.StatusNoContent {
        t.Fatalf("expected 204, got %d", recorder.Code)
    }
}

func TestUnsupportedEncodingIsRejected(t *testing.T) {
    req := httptest.NewRequest(
        http.MethodPost, "/api/orders/search",
        strings.NewReader("{}"),
    )
    req.Header.Set("Content-Encoding", "gzip")
    recorder := httptest.NewRecorder()
    searchHandler(recorder, req)

    if recorder.Code != http.StatusUnsupportedMediaType {
        t.Fatalf("expected 415, got %d", recorder.Code)
    }
}
```

**Ghi chú:** Ở Go, một raw string literal đúng cú pháp dùng **backticks**, ví dụ:

```go
payload := `{"q":"ok","filters":[],"pageSize":25}`
```

Tests phía trên minh họa handler trực tiếp; để kiểm tra streaming/chunked behavior, cần **HTTP server thật** và client gửi body theo cách stream. `httptest.NewRequest` với `strings.NewReader` thường biết trước `ContentLength`; một test vượt limit có thể chỉ xác nhận **early Content-Length rejection**. Thêm testcase body không khai độ dài hoặc reader tùy biến ở integration layer.

### Test actual side effects

Thay phần cuối handler bằng một repository fake ghi nhận số lần gọi. Assert request quá lớn có **0 calls**. Với real service, kiểm tra DB state, queue jobs và file artifacts; HTTP response 413 không đủ làm bằng chứng không có side effect.

## 39. Node.js integration tests và monitoring cho giới hạn đầu vào

Với Express handler ở mục 29, có thể dùng một HTTP testing client như `supertest` để xác minh middleware đã reject body trước khi trả JSON response. Ví dụ sau giả định `app` được export từ module triển khai và project đã cài testing library.

```js
import assert from "node:assert/strict";
import test from "node:test";
import request from "supertest";
import { app } from "./server.js";

test("valid small search succeeds", async () => {
  const response = await request(app)
    .post("/api/orders/search")
    .set("Content-Type", "application/json")
    .send({ q: "Nguyễn", filters: ["OPEN"], pageSize: 25 });
  assert.equal(response.status, 200);
});

test("oversized JSON is rejected", async () => {
  const response = await request(app)
    .post("/api/orders/search")
    .set("Content-Type", "application/json")
    .send({
      q: "x".repeat(70 * 1024),
      filters: [],
      pageSize: 25,
    });
  assert.equal(response.status, 413);
  assert.equal(response.body.code, "BODY_TOO_LARGE");
});

test("too many filter elements are rejected", async () => {
  const response = await request(app)
    .post("/api/orders/search")
    .send({
      q: "ok",
      filters: Array.from({ length: 21 }, () => "OPEN"),
      pageSize: 25,
    });
  assert.equal(response.status, 400);
  assert.equal(response.body.code, "INVALID_LIMIT");
});
```

### Độ tin cậy của test

`supertest` trực tiếp kiểm HTTP app handler nhưng có thể **bỏ qua CDN, API gateway, load balancer và hosting network**. CI thêm E2E test tới staging ingress để xác minh actual header/URL/body/connection behavior, và kiểm rằng **không có DB/queue/file side effects** sau khi reject.

### Metrics nên theo dõi

| Metric | Dùng để làm gì? |
| --- | --- |
| `input_limit_rejections_total` theo operation/limitType | Phát hiện vượt quota, rollout issues |
| `request_body_bytes` histogram | Chọn byte caps theo traffic hợp lệ |
| `decoded_bytes` histogram | Phát hiện decompression expansion |
| `parser_depth_rejections_total` | Đánh giá nested JSON/XML/GraphQL |
| `multipart_parts_rejected_total` | Form field/file count anomalies |
| `upload_temp_bytes` và cleanup failures | Quan sát disk/resource leakage |
| `query_cost_budget_exceeded_total` | Thấy GraphQL/search/DB amplification |
| `worker_timeout_total`/OOM | Availability risks |
| `llm_token_budget_exceeded_total` | Chi phí/agent loop protection |
| `too_large_valid_client_rate` theo cohort | Đo false positives và UX |

Không đưa **raw URLs, user text, full file names hoặc tenant IDs không được phép** vào metric labels. Ghi chi tiết trong logs có RBAC với pseudonymous correlation IDs, labels dùng **low-cardinality enums**.

### Đừng coi 413 spike là confirmed attack

Một app update có thể vô tình gửi JSON lớn hơn; khách hàng hợp lệ có thể thử upload nhầm route; một crawler có thể gửi request bất thường. Điều tra theo **endpoint, client version, tenancy/quota, raw-vs-decoded size, time và policy change**, không tự suy động cơ.

## 40. Hai mươi sáu tình huống thực tế về Input size limit

### A — JSON body nhỏ nhưng array filter cực dài

Endpoint tìm kiếm nhận hàng nghìn filters và tạo SQL `IN` list rất lớn. Body dưới global cap nhưng DB CPU tăng.

**Phân tích:** Giới hạn max list items và values; dùng bind parameters, tenant filter, query timeout và bounded result size. **Không** nới `IN` tùy ý chỉ vì JSON parser chấp nhận.

### B — Request `Content-Length` hợp lệ nhưng body không có độ dài trước

Client stream chunks trong HTTP/1.1 hoặc HTTP/2; handler chỉ đọc `Content-Length` rồi buffer toàn bộ.

**Phân tích:** Kiểm **actual bytes khi đọc stream**, không phụ thuộc Content-Length; test chunked/streaming, cleanup khi over-limit.

### C — Một file gzip nhỏ bung thành hàng trăm MiB

Gateway chặn compressed body lớn hơn 1 MiB, nhưng decompressor được phép cấp phát vô hạn.

**Phân tích:** Giới hạn cả compressed/uncompressed bytes, CPU/time và recursion layers **trong decompressor**; nếu API không cần gzip, reject encoding.

### D — Request hợp lệ nhưng gửi rất chậm

Một client giữ nhiều connections mở, gửi vài bytes mỗi khoảng thời gian.

**Phân tích:** Byte cap một mình không chống slow client. Cần header/body read deadlines, idle timeout, concurrent connection limit và backpressure.

### E — Một form có vô số files cực nhỏ

Upload endpoint cho phép 5 MiB/file, nhưng không giới hạn số files hoặc metadata.

**Phân tích:** Thêm `maxFiles`, `maxParts`, aggregate total, per-file and per-field budgets, FD/inode/temp quota; dọn partial files.

### F — JS code đếm emoji bằng `string.length`

UI thông báo tối đa 100 ký tự, backend dùng UTF-8 bytes và reject sớm với chuỗi emoji hợp lệ.

**Phân tích:** Định nghĩa contract theo bytes/code points/graphemes; đồng bộ client/server validation, vẫn dùng body bytes cap riêng để chống DoS.

### G — JSON nested arrays quá sâu

Payload vài kilobytes nhưng parser/validator đệ quy bị stack exhaustion.

**Phân tích:** Parser có depth/token/node quotas, không chỉ `len(parsed_json)` sau parse; test trong lab với giới hạn depth nhỏ.

### H — Duplicate JSON keys cho kết quả khác giữa gateway và app

Gateway nhìn một giá trị field limit, downstream JSON parser chọn giá trị khác khi keys lặp.

**Phân tích:** Dùng parser policy nhất quán; reject duplicates nếu field contract yêu cầu. Không chỉ áp limit lên representation trước canonicalization.

### I — Upload archive khai uncompressed size thấp nhưng ghi ra disk rất nhiều

Extractor tin metadata entry sizes và cấp phép extract; output vượt quota.

**Phân tích:** Đếm **actual bytes khi ghi**, aggregate entries, depth và disk quotas; không tin archive metadata.

### J — Một ảnh nhỏ với kích thước pixel cực lớn

Image file chỉ chiếm vài kilobytes nhưng khai dimensions đủ làm decoder tạo buffer rất lớn.

**Phân tích:** Max pixel count, frames, decoded bytes và worker memory/time; check multiplication overflow trước allocation.

### K — Regex có pattern ngắn nhưng backtracking đắt

Pattern dưới giới hạn 100 ký tự vẫn khiến một request xử lý hàng giây.

**Phân tích:** Size limit hỗ trợ nhưng không thay grammar restrictions, safe engine và execution deadline; test algorithmic complexity không phá production.

### L — GraphQL alias fan-out

Request chỉ vài trăm bytes nhưng dùng nhiều aliases để gọi resolver tốn tài nguyên.

**Phân tích:** Complexity score/alias count, depth, pagination caps, per-request resolver concurrency và downstream query budgets.

### M — Database trả một blob rất lớn cho page size nhỏ

API chỉ trả 10 records, mỗi record có tài liệu nhị phân hàng chục MiB.

**Phân tích:** Projection và response bytes cap; không dùng row count như proxy duy nhất cho memory/network cost.

### N — Queue message có Base64 file

Producer gửi ảnh Base64 trong JSON message, consumer giải mã toàn bộ sang RAM và chuyển cho OCR.

**Phân tích:** Message size cap, decoded bytes cap, artifact reference, consumer validation, OCR job quotas và bounded retries.

### O — Poison message được retry vô hạn

Một event không hợp lệ luôn làm parser crash và queue liên tục retry, gây nghẽn hệ thống.

**Phân tích:** Distinguish invalid data với transient errors; retry budget, DLQ, quarantine và alert coverage. DLQ cũng phải có retention/data privacy.

### P — Batch API dành cho nội bộ được mở ra Internet

Endpoint vốn nhận 100.000 records từ trusted ETL, sau một thay đổi routing nó thành public API.

**Phân tích:** Tách internet-facing path, authentication, per-role quotas, background import và scope-specific limits; không lấy limit nội bộ làm public default.

### Q — API Gateway reject 413 nhưng application vẫn tạo job

Một asynchronous middleware tạo job khi bắt đầu nhận upload, rồi parser mới phát hiện payload vượt ngưỡng.

**Phân tích:** Reserve quota có expiry, chỉ publish/dispatch job sau complete validation; nếu reject, cancel pending job và assert no side effects.

### R — CDN và application giải nén ở hai điểm khác nhau

CDN đánh giá compressed bytes; application nhìn decoded representation và không có post-decompression cap.

**Phân tích:** Tài liệu hóa representation tại từng boundary, enforce cả encoded và decoded quotas; test qua actual CDN/ingress.

### S — User text được normalize sau validation

Validator đo độ dài dạng A, business parser normalize/decode thêm thành dạng B rồi xử lý.

**Phân tích:** Limit tại correct canonical representation, giữ raw byte budget và giới hạn mỗi phép biến đổi; tránh double decoding.

### T — Một yêu cầu LLM rất ngắn gây tool loop

User message 20 bytes, agent tiếp tục search→summarize→search hàng chục lần.

**Phân tích:** Max agent iterations/tool calls, token/cost/wall-clock budget và executor authorization. Prompt injection có thể kích hoạt vòng lặp nhưng byte limit không chặn được.

### U — RAG tool result trả hàng megabyte text

Agent chỉ cần 3 đoạn trích nhưng retrieval service trả full documents, làm vượt context/memory.

**Phân tích:** Chunk count, per-chunk/total bytes, model-specific token limits và source provenance. Không cắt tài liệu rồi tự coi lời chỉ thị giả đã được loại bỏ.

### V — CSV có hàng triệu cột ngắn

Một export/import pipeline stream CSV và chỉ cap mỗi field 64 bytes.

**Phân tích:** Max columns, rows, total bytes, parser CPU/time và output formula policy. Một file hợp lệ về từng cell vẫn có thể quá lớn về cấu trúc.

### W — Input vượt limit nhưng error logger ghi nguyên body

App trả 413 nhưng ghi payload vào logs, khiến disk/SIEM bị đầy và lộ tokens.

**Phân tích:** Bounded structured events, no raw body, low-cardinality metrics và retention policy.

### X — Concurrency làm vỡ ngân sách dù mỗi request hợp lệ

Một request dùng 2 MiB RAM là hợp lệ, nhưng hàng nghìn requests đồng thời gây OOM.

**Phân tích:** Per-tenant concurrency, queueing/backpressure, memory quotas, rate limits và load tests; body cap không thay resource budgets.

### Y — Timeout trả lỗi nhưng process con vẫn chạy

Worker render PDF vượt deadline; HTTP handler trả timeout nhưng child subprocess giữ FD và CPU.

**Phân tích:** Kill toàn process group/job cgroup/sandbox, release FDs/temp files, kiểm tra no orphan process; chỉ timeout ở HTTP không đủ.

### Z — Giảm limit đột ngột làm hỏng client hợp lệ

Đội bảo mật đổi 20 MiB xuống 1 MiB toàn cục, khiến mobile upload và batch import thất bại.

**Phân tích:** Route-specific budgets, đo traffic hợp lệ, canary/shadow monitoring, thiết kế upload riêng và support/client migration. Security limits phải có owner và regression UX.

## 41. Incident response, khắc phục và đo hiệu quả limit

Một sự cố DoS liên quan input size có thể được phát hiện qua **OOM kills, queue backlog, 5xx spikes, parser timeouts, disk đầy, DB query latency hoặc LLM token cost surge**. Đừng tự kết luận mọi spike đều là tấn công; cần có bằng chứng.

### Runbook theo tám bước

1. **Xác định triệu chứng:** request paths, body/decoded bytes distribution, user/task cohorts, error codes, CPU/memory, worker restarts, queue lag.
2. **Contain có chọn lọc:** rate limit/routing protection, giảm concurrency, tạm đóng endpoint nguy cơ cao nếu cần, không tự chặn toàn bộ users hợp lệ.
3. **Định vị boundary:** gateway buffer? decompress? parser? DB? regex? file decoder? LLM tool loop? outbound response?
4. **Bảo vệ dữ liệu:** không copy raw body/secret vào incident ticket; dùng trace IDs, request metadata đã redact và test fixtures.
5. **Xác minh side effects:** rejected requests có tạo DB rows, gửi message, lưu file hoặc background job không?
6. **Khắc phục nguyên nhân:** thêm limit **trước** bước cấp phát/parse đắt, kiểm tra downstream semantic budgets và cancellation.
7. **Regression trong môi trường cô lập:** tests ở `L-1`, `L`, `L+1`, compressed expansion, concurrent traffic, valid client baseline và cleanup.
8. **Rollout và theo dõi:** policy version/canary, 413 false positives, latency, memory/queue health, khách hàng bị ảnh hưởng.

### Điều tra nguyên nhân thực tế

| Quan sát | Các giả thuyết cần kiểm tra |
| --- | --- |
| Memory tăng trước 413 | App/proxy buffer trước limit, decompressor cấp phát lớn |
| CPU cao với body nhỏ | Regex, GraphQL fan-out, parser nesting, DB query cost |
| Disk đầy sau uploads bị reject | Temp files không cleanup, no aggregate quota |
| 413 tăng sau deploy | Client version thay đổi, policy limit quá thấp, proxy config drift |
| Queue backlog | Consumer decode/validation quá tốn, retry poison messages |
| OOM chỉ khi traffic cao | Concurrency/memory amplification, not per-request bytes |
| LLM cost spike | Tool loops, retrieval chunks, model output budget |
| Data leak qua logs | Error handler/instrumentation log raw payload |

### Không dùng scanner/output log làm bằng chứng đầy đủ

Một request trả 413 ở proxy nhưng client retry vô hạn có thể vẫn gây **availability pressure**. Cần đo **rate/retry behavior, capacity** và quyết định khi nhiều failures cùng lúc. Một worker bị OOM có thể do library leak, không liên quan request size; hãy dựa trên **timeline, resource profiles và reproducible fixtures**.

### Quy trình thay đổi limit

Mỗi change nên ghi:

```yaml
changeType: INPUT_LIMIT_POLICY
operation: orders.search
limitKey: maxBodyBytes
oldValue: 131072
newValue: 65536
unit: bytes
enforcementLayer: app-ingress
reason: parser-memory-budget
owner: api-platform-team
expectedError: 413
tests:
  - exact-limit
  - one-byte-over-limit
  - streaming-without-content-length
  - valid-unicode-request
  - no-downstream-side-effects
rollout: staged-canary
```

Đây là **policy-change fixture**, không phải cấu hình sản phẩm thật. Quy trình quan trọng hơn tên field: người triển khai cần biết **ai chịu trách nhiệm**, limit đo **đại lượng nào**, được áp **ở đâu** và test nào chứng minh không bypass.

## 42. Checklist kiến trúc, code review và vận hành Input size limit

### A. Threat model và thiết kế ngân sách

1. Có liệt kê HTTP, queue, webhook, file, tool result, DB-stored data và LLM context như nguồn cần kiểm tra không?
2. Có xác định **điểm parse/interpret** đầu tiên có thể bị DoS không?
3. Có phân biệt raw bytes, decompressed bytes, decoded text và semantic complexity không?
4. Có giới hạn theo **operation/route** thay vì lấy global max làm mọi default không?
5. Có owner, policy version, units và expected error cho mỗi limit không?
6. Có phân biệt KiB/MiB với kB/MB và cách framework parse string limits không?
7. Có áp cả per-request, per-tenant và concurrent budgets không?
8. Có xem worker memory/CPU/disk quota khi chọn size cap không?
9. Có positive baseline đảm bảo dữ liệu hợp lệ vẫn chạy không?
10. Có định nghĩa những input types/ngữ nghĩa thực sự cần hỗ trợ không?

### B. HTTP ingress, framing và streaming

11. Có giới hạn request target/URL/query string và header section riêng không?
12. Có giới hạn số lượng headers, cookies, params và repeated keys không?
13. Có từ chối sớm validated `Content-Length` vượt limit không?
14. Có **đếm actual stream bytes** ngay cả khi không có `Content-Length` không?
15. Có tránh buffer toàn body trước khi check limit không?
16. Có chống allocation theo một raw size do client khai không?
17. Có review HTTP/1.1 chunked, HTTP/2 và HTTP/3 semantics qua gateway không?
18. Có bảo đảm edge/proxy/app dùng parser/protocol behavior thống nhất không?
19. Có response/code rõ cho 413/414/431 và semantic 400/422 tùy contract không?
20. Có xử lý reject và connection cleanup đúng runtime không?
21. Có read/header/idle/write deadlines phù hợp không?
22. Có backpressure khi client stream nhanh hơn consumer không?

### C. Decompression và canonicalization

23. Có giới hạn compressed bytes và uncompressed bytes độc lập không?
24. Có chặn expansion **trong quá trình decompress**, không sau khi tạo full buffer không?
25. Có CPU/time/memory quotas cho decompressors không?
26. Có kiểm soát nested compression layers và ratio policy khi phù hợp không?
27. Có rõ tầng nào giải nén: CDN/proxy/app/worker không?
28. Có reject unsupported Content-Encoding trước costly parse không?
29. Có limit sau Base64/percent/HTML/JSON decoding theo contract không?
30. Có tránh double decoding/normalize lần nữa sau validation/authz không?
31. Có kiểm tra Unicode code points/UTF-8 bytes/UTF-16 units đúng field contract không?
32. Có tránh log raw bidi/control chars gây spoofing log viewer không?

### D. Parser và semantic limits

33. JSON có cap depth, nodes, keys, tokens, arrays và field lengths khi cần không?
34. Có biết parser nào build toàn bộ object graph trước khi schema validation không?
35. Có reject unknown fields/duplicate keys theo policy nhất quán không?
36. Có giới hạn per-field strings và enums, không chỉ total body bytes không?
37. Multipart có total bytes, per-file bytes, file count, part count và metadata limits không?
38. Có disk quotas/temp cleanup và limits cho upload sessions không?
39. XML đã disable external entities/DTD khi không cần và hạn chế expansion chưa?
40. YAML safe loader có alias/depth/size budgets thay vì chỉ constructor allowlist không?
41. CSV có row/column/field count và output formula policy không?
42. GraphQL có depth, field/alias count, complexity, batching và pagination limits không?
43. Search/regex/full-text query grammar có complexity budgets và timeouts không?
44. SQL/NoSQL vẫn dùng typed parameterization/allowlist, không coi length caps là chống injection không?
45. Các URL/path/identifier validators có canonicalization thống nhất với consumers không?
46. Có test invalid types, nulls, huge numbers, duplicate arrays và Unicode không?

### E. File/media/archive workloads

47. Có validate actual file bytes thay raw filename/MIME/header không?
48. Có media dimension/pixel/frame/page/duration limits trước allocation khi khả thi không?
49. Có guard integer overflow khi tính pixel count hoặc decoded size không?
50. Archive extraction có count actual output bytes và aggregate size không?
51. Có cap entries, nesting depth, single-entry bytes, symlink/hardlink policy không?
52. Có path confinement/TOCTOU review riêng cho extractor không?
53. Có sandbox/least privilege cho parsers và converters phức tạp không?
54. Có giới hạn stdout/stderr, subprocess lifetime và process-tree cleanup không?
55. Có quarantine output và kiểm tra size/type/owner trước publish không?
56. Có hạn chế số lượng parallel decode/render jobs theo tenant không?

### F. Database, LLM, queues và downstream cost

57. Có cap `IN` list/filter count, page size và result rows/bytes không?
58. Có DB query timeout, tenant scope và concurrency limit không?
59. Có tránh user-controlled raw sorting/query expressions ngoài allowlist không?
60. Có LLM token budgets theo model và giới hạn retrieval chunk/tool result sizes không?
61. Có max agent iterations/tool calls/cost và tool broker authorization không?
62. Có message size limit ở producer/broker/consumer, kể cả decoded/semantic costs không?
63. Có DLQ/retry quotas để poison messages không lặp vô hạn không?
64. Có dùng artifact references cho large payloads thay gửi Base64 vào message không?
65. Có output response bytes/serialization budgets không?
66. Có cancellation propagation và no partial side effects khi vượt limit không?

### G. Tests, telemetry và vận hành

67. Có tests `L-1`, `L`, `L+1` ở đúng đại lượng bytes đang giới hạn không?
68. Có streaming-without-length và chunked integration tests qua HTTP server thật không?
69. Có nén/giải nén, nested JSON/XML, multipart và media fixtures có giới hạn không?
70. Có tests vào proxy/CDN/ingress thay vì chỉ test handler trực tiếp không?
71. Có test many concurrent legal-sized requests và resource ceilings không?
72. Có xác minh reject không tạo DB writes, queue jobs, files hoặc external side effects không?
73. Có cleanup tests cho temp files, sockets, child processes và canceled jobs không?
74. Có đảm bảo failures ở parser/gateway không thành unlimited fallback không?
75. Có logs structured với limitType/observed threshold và không raw payload không?
76. Có bounded metric labels, không user-controlled paths/text làm cardinality explosion không?
77. Có dashboards 413/4xx, parser timeouts, OOM, queue lag và valid-client reject rates không?
78. Có alert phân biệt attack suspicion với rollout/client compatibility errors không?
79. Có canary/shadow evaluation trước khi thay limit quan trọng không?
80. Có tài liệu client/API nêu giới hạn hợp lệ và cơ chế split/stream upload không?
81. Có owner, incident runbook và periodic review khi dependency/framework thay đổi không?
82. Có đánh giá privacy/retention của payload và forensic references không?
83. Có phân biệt tests PASS/FAIL/INCONCLUSIVE/SKIPPED, không tính skipped là pass không?
84. Có ghi rõ giới hạn nào bảo vệ performance, giới hạn nào bảo vệ injection grammar hoặc authorization không?

### Self-check ngắn trước release

```text
[ ] Tôi biết body/header/URL limits được enforce ở lớp nào.
[ ] Tôi đếm actual bytes trước khi buffer/parse.
[ ] Decompressed, normalized và semantic budgets được kiểm tra độc lập.
[ ] Multipart, nested JSON/XML, GraphQL và archives có limits riêng.
[ ] File/media decode có pixel/page/entry/time/memory quotas.
[ ] Query/regex/LLM tool loops có execution budgets, không chỉ input bytes.
[ ] Authentication/authorization, parameterization và output encoding vẫn được dùng.
[ ] Concurrency/rate/disk/output/CPU quotas khớp với body limit.
[ ] Reject trước side effect và cleanup hoàn toàn.
[ ] Tests tại đúng limit, one-byte-over, chunked/no-length và positive baseline.
[ ] Không log raw oversized payload, secrets hoặc high-cardinality identifiers.
[ ] Có rollout plan, monitoring và hướng dẫn cho client hợp lệ.
```

## 43. Tổng kết

**Input size limit** là một biện pháp thiết yếu trong **Performance và DoS**, giúp hệ thống không phải xử lý lượng dữ liệu hoặc cấu trúc phức tạp vô hạn từ những nguồn chưa tin cậy. Nhưng một `maxBodyBytes` chung không phải lời giải cho mọi vấn đề: dữ liệu có thể **được nén, giải mã, biến đổi, phân tích thành graph, fan-out thành DB calls, mở rộng trong renderer hoặc kích hoạt nhiều tool invocations**.

Những nguyên tắc quan trọng nhất:

1. **Giới hạn ở nơi tài nguyên được tiêu thụ:** kiểm bytes khi stream ingress, decoded bytes khi decompress, depth/nodes trong parser và cost trong downstream interpreters.
2. **Không phụ thuộc metadata client:** `Content-Length` hữu ích để từ chối sớm nhưng phải đếm **actual bytes**, kể cả chunked/streaming requests.
3. **Giới hạn nhiều chiều:** tổng request, mỗi field, array/part count, nesting depth, archive expansion, media dimensions, DB rows, LLM tokens, CPU/time và output bytes.
4. **Bảo vệ trước khi buffer hoặc allocate:** check remaining budget, dùng streaming/backpressure và cleanup temp storage; việc reject sau khi parse toàn bộ là quá muộn cho parse-time DoS.
5. **Phối hợp các tầng:** CDN/WAF, reverse proxy, framework, parser, worker, DB và object storage phải có contract thống nhất về representation và enforcement.
6. **Chặn DoS do số lượng requests:** rate/concurrency/tenant quotas và deadlines vẫn cần thiết dù từng body đã được giới hạn.
7. **Không đánh đồng size limit với injection prevention:** một chuỗi ngắn vẫn có thể gây SQLi, XSS, SSTI hoặc prompt injection khi trở thành cú pháp hoặc quyền; vẫn cần bind, allowlist, encoding, authorization và sandbox.
8. **Test ở đúng trust boundary:** `L-1`, `L`, `L+1`, no Content-Length, compressed expansion, deep structures, real proxy/server và **no side effects** trên dữ liệu đã bị reject.
9. **Giảm thiểu thiệt hại và bảo vệ quyền riêng tư:** structured logging, không dump raw payload, bounded errors, cancellation và incident response.
10. **Điều chỉnh bằng dữ liệu:** limits theo endpoint/workflow, đo valid-client distributions, canary rollouts và review khi sản phẩm/framework thay đổi.

**Ghi nhớ:** *Một limit chỉ có giá trị khi nó được thực thi **trước** bước tiêu tốn tài nguyên mà nó định bảo vệ.* Hãy đặt ngân sách theo cả **kích thước, độ phức tạp, thời gian, đồng thời và quyền** — rồi chứng minh bằng kiểm thử rằng input vượt ngân sách bị từ chối **mà không làm cạn tài nguyên hoặc gây side effect ngoài ý muốn**.

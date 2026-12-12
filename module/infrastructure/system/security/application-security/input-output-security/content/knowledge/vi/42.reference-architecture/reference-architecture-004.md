# Parser, sanitizer và serializer được cô lập

## Mục tiêu và phạm vi

Ứng dụng thường nhận HTML, Markdown, XML, hình ảnh, tài liệu Office, archive hoặc JSON do người dùng kiểm soát. Để hiển thị, preview, chuyển đổi hoặc export, hệ thống phải parse dữ liệu, áp dụng policy và serialize thành định dạng đầu ra. Mỗi bước xử lý một ngôn ngữ phức tạp và có thể chứa lỗi parser, lỗi logic hoặc hành vi tiêu thụ tài nguyên bất thường. Nếu cả ba bước chạy chung trong tiến trình ứng dụng có credential database, quyền đọc file và kết nối mạng, một lỗi trong parser hoặc sanitizer có thể mở rộng thành compromise toàn hệ thống.

Cô lập parser, sanitizer và serializer là kiến trúc đặt các bước xử lý nội dung không tin cậy vào những ranh giới thực thi có quyền tối thiểu, giao tiếp bằng hợp đồng dữ liệu có kiểu và giới hạn tài nguyên. Parser chuyển bytes thành cấu trúc dữ liệu có giới hạn; sanitizer áp dụng policy allowlist lên cấu trúc đã parse; serializer tạo output cho đúng định dạng và context. Mỗi bước chỉ nhận dữ liệu cần thiết, không tự quyết định quyền truy cập tài nguyên hoặc gọi network tùy ý.

Bài học thuộc chương **Kiến trúc tham chiếu** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này hướng dẫn thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hay JSON. Kiến trúc cô lập giúp giới hạn tác động khi một parser hoặc transformer gặp dữ liệu độc hại; nó bổ sung cho validation, sanitization, contextual encoding và authorization.

Nguyên tắc cốt lõi:

- Xử lý file và markup không tin cậy trong worker/process riêng, không chạy cùng quyền và credential với web application.
- Tách rõ parse, policy sanitization và serialization; mỗi bước có input/output schema và giới hạn riêng.
- Dùng allowlist cho cấu trúc rich content; không coi parse thành công là nội dung an toàn.
- Tắt network egress, hạn chế filesystem, secrets, syscall và quyền hệ điều hành trong worker.
- Giới hạn bytes, CPU, memory, wall-clock, nesting depth, node count, page/pixel count và concurrency.
- Chỉ truyền dữ liệu có kiểu qua IPC; không truyền object runtime tùy ý hoặc đường dẫn file tùy ý.
- Fail closed khi parser, sanitizer, serializer hoặc kiểm tra artifact thất bại; không fallback sang raw content.
- Gắn revision, policy version và renderer version vào artifact để có thể thu hồi hoặc tạo lại khi policy thay đổi.

## 1. Threat model và ranh giới tin cậy

Parser và renderer thường xử lý dữ liệu có cấu trúc phức tạp. Một file có thể khai thác lỗi memory safety hoặc parser bug; một archive có thể bung ra kích thước rất lớn; một tài liệu có thể chứa external relationship; HTML có thể kích hoạt tải tài nguyên; sanitizer có thể bỏ sót một cấu trúc; serializer có thể encode sai context.

### 1.1. Tài sản cần bảo vệ

- Credential, secret, session và token của ứng dụng.
- Database, object storage, filesystem và dữ liệu tenant khác.
- Metadata service, loopback service, mạng nội bộ và dịch vụ cloud.
- Queue, worker pool và tài nguyên CPU/memory dùng chung.
- Raw source, sanitized derivative, preview và export artifact.
- Tính toàn vẹn của nội dung đã publish và audit trail.

### 1.2. Kẻ tấn công và tình huống

- Người dùng gửi HTML/XML/JSON malformed hoặc document crafted.
- Người dùng upload archive có số lượng entry lớn hoặc tỷ lệ giải nén bất thường.
- Tài liệu chứa URL ngoài, external entity, embedded object, macro hoặc reference tới file.
- Một tenant cố truy cập artifact, temp file hoặc job của tenant khác.
- Một dependency parser có lỗ hổng và bị kích hoạt bởi input hợp lệ về mặt container nhưng độc hại về mặt nội dung.
- Worker bị treo, crash, tiêu thụ hết memory hoặc tạo output lớn.

### 1.3. Isolation giới hạn tác động, không chứng minh nội dung an toàn

Cô lập không thay thế việc kiểm tra nội dung. Parser trong container vẫn có thể tạo AST nguy hiểm; sanitizer trong process riêng vẫn có thể có bug; serializer riêng vẫn có thể tạo HTML/URL sai context. Mục tiêu của isolation là giới hạn quyền và tài nguyên để lỗi của một bước không tự động trở thành quyền kiểm soát ứng dụng chính.

Không cấp cho worker quyền đọc mọi file, truy cập database hoặc gọi metadata endpoint chỉ vì nó chạy trong container. Không dùng một cờ chung `trusted=true` sau khi nội dung đi qua một bước.

## 2. Kiến trúc pipeline tham chiếu

```mermaid
flowchart TD
  A[Upload/API boundary] --> B[AuthZ + request limits]
  B --> C[Quarantine storage]
  C --> D[Job broker]
  D --> E[Parser sandbox]
  E --> F[Typed canonical document model]
  F --> G[Sanitizer sandbox]
  G --> H[Policy-bound sanitized model]
  H --> I[Serializer sandbox per target]
  I --> J[Artifact validation]
  J --> K[Private artifact storage]
  K --> L[Authorized preview or download]
```

Luồng này tách các trust boundary:

1. **Application boundary** xác thực người dùng, kiểm tra quyền, giới hạn upload và tạo job.
2. **Quarantine storage** giữ file chưa được xử lý, không phục vụ inline và không cho worker chọn path tùy ý.
3. **Parser sandbox** đọc bytes trong môi trường không có credential/network, tạo document model theo schema giới hạn.
4. **Sanitizer sandbox** áp dụng allowlist/policy đã version hóa lên cấu trúc parse.
5. **Serializer sandbox** chuyển model đã được policy chấp nhận thành một output target cụ thể như HTML preview, PDF hoặc JSON.
6. **Artifact validation** kiểm tra định dạng, kích thước, metadata, policy version và trạng thái job trước khi publish.
7. **Delivery boundary** kiểm tra authorization lần nữa khi preview/download; artifact ID không thay thế quyền truy cập.

Với HTML, parser và sanitizer có thể dùng chung một thư viện parser hoặc cùng một worker để tránh parse lại bằng grammar khác. Về mặt kiến trúc vẫn phải phân biệt trách nhiệm và policy. Nếu triển khai thành process riêng, chỉ chuyển canonical typed tree có schema rõ; không chuyển raw object hoặc HTML string rồi tin rằng nó đã an toàn.

## 3. Trách nhiệm của từng thành phần

| Thành phần | Nhận | Thực hiện | Không được làm |
| --- | --- | --- |
| Intake/API | Request, metadata, file bytes | AuthZ, media type, size/quota, tạo job ID | Không parse tài liệu phức tạp trong web process. |
| Parser | Read-only input stream hoặc object handle có scope | Parse grammar, phát hiện cấu trúc, tạo typed model | Không network fetch, không chạy macro/script, không đọc filesystem tùy ý. |
| Sanitizer | Typed model + policy version | Allowlist node/attribute/protocol, bỏ cấu trúc ngoài policy | Không tự mở URL, file hoặc plugin; không tin cờ từ client. |
| Serializer | Sanitized typed model + target config | Serialize đúng target/context, áp dụng encoding | Không lấy raw HTML hoặc source không kiểm tra để ghép vào template. |
| Artifact validator | Output bytes + job metadata | Kiểm tra định dạng, size, metadata và provenance | Không publish artifact chỉ vì process exit code 0. |
| Broker/publisher | Job state và artifact reference | Điều phối, ownership, retry, publish/cleanup | Không cho worker chọn tenant, storage path hoặc quyền. |

### 3.1. Parser

Parser chỉ chuyển bytes thành cấu trúc theo một grammar được hỗ trợ. Parser không quyết định nội dung có được phép hiển thị hay không. Một file có thể parse thành công nhưng chứa event attribute, URL không được phép, embedded object hoặc nội dung vượt policy.

Parser cần:

- Chỉ hỗ trợ các format sản phẩm thực sự cần.
- Kiểm tra signature/container và parse theo format; không tin extension hoặc MIME do client gửi.
- Có byte, nesting, token, node, entry, page, image-pixel và time limits.
- Tắt DTD/external entity trong XML nếu tính năng không cần; không cho parser fetch external resource.
- Không chạy macro, script, embedded object hoặc plugin.
- Tạo output theo schema versioned, không trả object graph tùy ý.
- Dừng khi gặp malformed input hoặc vượt budget; không cố đoán rồi tiếp tục bằng raw source.

### 3.2. Sanitizer

Sanitizer thực thi policy sản phẩm. Với rich HTML, policy có thể cho phép một tập element, attribute, CSS property và URL scheme cụ thể. Với document model, policy có thể bỏ embedded content, external relationship, unsupported node và metadata nhạy cảm.

Sanitizer cần:

- Dùng parser-aware structure, không dùng regex để xóa tag hoặc attribute.
- Dựa trên allowlist theo tính năng; mặc định loại bỏ cấu trúc không biết.
- Kiểm tra URL scheme/host theo ngữ cảnh và policy; không tự fetch URL.
- Loại event handler, scriptable/embedded content và thuộc tính không được hỗ trợ.
- Giới hạn node count, depth, text bytes, link count, image count và style complexity.
- Gắn policy ID/version và ghi nhận quyết định allow/remove/transform.
- Không cho client gửi `isSanitized`, `trustedHtml` hoặc policy version để bỏ qua bước này.

Sanitized HTML chỉ phù hợp với HTML sink và policy đã xác định. Nó không tự an toàn khi đưa vào JavaScript, CSS, URL, SQL, shell hoặc log. Serializer vẫn phải encode/serialize theo target.

### 3.3. Serializer

Serializer chuyển typed model thành một định dạng cụ thể. Mỗi target có grammar và nguy cơ riêng: HTML, JSON, XML, PDF, email hoặc document package. Không có một serializer chung tạo ra output an toàn cho mọi context.

Serializer cần:

- Chỉ nhận model đã qua policy gate phù hợp với target.
- Dùng thư viện serializer/template chuẩn; không tự nối string cho JSON/XML/HTML.
- Encode đúng context và media type; HTML text, attribute, URL, JSON và XML cần semantics riêng.
- Không tự tải external resource hoặc truy cập filesystem tùy ý.
- Có output byte/page/object limits và timeout.
- Ghi target format, renderer version và policy provenance vào job metadata.
- Không thêm script, event handler, external relationship hoặc metadata ngoài policy.

## 4. Cô lập ở cấp process và hệ điều hành

Ranh giới bảo mật đáng tin cậy thường cần process hoặc container riêng với identity/quyền hệ điều hành riêng. Chỉ tạo thread, class loader hoặc module trong cùng process không đủ để giới hạn một lỗi memory corruption hay native library compromise.

### 4.1. Quyền tối thiểu

Mỗi worker nên chạy dưới identity riêng, không dùng identity của web application hoặc database service:

- UID/GID không đặc quyền trên Linux hoặc AppContainer/low-privilege identity trên Windows.
- Root filesystem read-only; chỉ mount thư mục input/output tạm có scope của job.
- Không mount host root, Docker socket, Kubernetes service account token hoặc thư mục secrets.
- Không có database credential, cloud credential hoặc application session.
- Không có quyền tạo process con nếu không cần; nếu cần, chỉ cho phép executable cố định.
- Không có quyền truy cập device, kernel interface hoặc capability không cần.
- Giới hạn số file descriptor, process count, thread count và handle.

### 4.2. Network isolation

Parser, sanitizer và serializer thường không cần Internet hoặc mạng nội bộ. Mặc định:

- Không có outbound network route hoặc egress bị deny.
- Không resolve/fetch URL trong tài liệu.
- Không cho phép loopback, private, link-local hoặc metadata address.
- Không dùng proxy credentials trong worker.
- Nếu tính năng cần lấy external image/resource, chuyển sang một fetch service riêng có SSRF policy, allowlist, DNS/IP validation, redirect limits, byte/time limits và audit.

Không mở egress toàn bộ chỉ để một PDF renderer tải font hoặc ảnh. Self-host tài nguyên được phép hoặc cung cấp một tập asset đã được tải và kiểm tra qua broker.

### 4.3. Filesystem isolation

- Input được mount read-only hoặc truyền bằng stream/object handle giới hạn.
- Output ghi vào một thư mục riêng cho job, không dùng path do client cung cấp.
- Temp directory nằm trong sandbox, có quota và được xóa khi job kết thúc.
- Không cho worker truy cập home directory, SSH key, application config hoặc file system host.
- Chặn path traversal và symlink escape; resolve path dưới root được cấp và không follow link ngoài policy.
- Giới hạn file count, expanded bytes và disk usage.
- Không phục vụ trực tiếp file trong quarantine hoặc thư mục tạm.

### 4.4. OS-level controls

Tùy nền tảng, có thể kết hợp:

- Linux namespaces, cgroups, seccomp, AppArmor hoặc SELinux.
- Container không privileged, read-only rootfs và capability drop.
- Windows Job Objects, AppContainer, restricted token và filesystem ACL riêng.
- CPU/memory/process/file limits ở orchestrator.
- Network policy/egress firewall ở cấp workload.

Container không phải ranh giới tuyệt đối nếu cấu hình privileged, mount host hoặc dùng kernel chung với quyền rộng. Chọn mức isolation theo độ phức tạp parser, mức nhạy cảm dữ liệu và threat model; workload xử lý file không tin cậy có thể cần microVM hoặc sandbox mạnh hơn container thông thường.

## 5. Giới hạn tài nguyên và chống DoS

Parser và serializer có thể bị khai thác để tiêu thụ CPU, memory, disk hoặc queue. Giới hạn phải áp dụng trước và trong khi xử lý, không chỉ kiểm tra output cuối.

| Budget | Ví dụ giới hạn | Lý do |
| --- | --- | --- |
| Input bytes | Maximum upload/body bytes | Chặn payload quá lớn trước parse. |
| Expanded bytes | Maximum archive expansion | Chống archive/decompression bomb. |
| Entry/file count | Maximum archive entries và embedded files | Chặn hàng triệu file nhỏ. |
| Nesting depth | Maximum XML/JSON/HTML/document depth | Chặn recursion và parser stack exhaustion. |
| Node/token count | Maximum AST nodes/tokens | Giới hạn cấu trúc phức tạp. |
| Image pixels/frames | Maximum dimensions, total pixels, frames | Chống image bomb và decode memory spike. |
| Page count | Maximum PDF/document pages | Giới hạn render cost. |
| CPU/wall-clock | Per-stage deadline | Kết thúc parser/renderer bị treo hoặc quá chậm. |
| Memory | Per-process/container cap | Không để worker chiếm memory của application. |
| Output bytes | Maximum serialized artifact size | Chặn output amplification. |
| Concurrency/queue | Per-tenant and global active jobs | Tránh một tenant chiếm worker pool. |

Con số cụ thể phải dựa trên workload và capacity test. Dùng cả global cap và per-tenant quota; giới hạn queue wait, retry count và số job đồng thời. Không để request HTTP chờ đồng bộ cho một PDF render kéo dài.

### 5.1. Deadline và kill worker

Mỗi stage cần deadline riêng và deadline tổng:

- Parser deadline ngắn phù hợp format/input size.
- Sanitizer deadline giới hạn theo node count và policy complexity.
- Serializer deadline phụ thuộc target/page count.
- Job tổng có maximum wall-clock và retry budget.

Khi vượt deadline, broker phải terminate process/container, thu hồi tài nguyên, đánh dấu job failed/timeout và dọn temp file. Không chỉ cancel Future hoặc ngừng chờ trong parent nếu child process vẫn tiếp tục chạy.

### 5.2. Backpressure và fairness

- Giới hạn queue theo số job và tổng input bytes.
- Giới hạn job đồng thời theo user/tenant và theo loại renderer.
- Dùng admission control trước khi nhận thêm upload nặng.
- Ưu tiên hoặc tách queue cho audit/security-critical jobs.
- Không retry vô hạn input lỗi xác định.
- Dùng exponential backoff cho lỗi dependency có thể phục hồi và idempotent.
- Ghi metric queue wait, worker saturation, timeout, kill và output size.

## 6. Hợp đồng IPC giữa các stage

Process isolation chỉ hữu ích nếu giao tiếp giữa các stage cũng được kiểm soát. Không truyền Java object serialization, pickle, arbitrary class name hoặc raw pointer qua IPC. Dùng schema data-only như JSON/CBOR/Protocol Buffers đã định nghĩa, có version và giới hạn.

### 6.1. Job envelope

Ví dụ envelope khái niệm:

```json
{
  "schemaVersion": 1,
  "jobId": "job_01J...",
  "tenantRef": "tenant_opaque_42",
  "inputRef": "quarantine-object-opaque-id",
  "inputFormat": "html",
  "targetFormat": "sanitized-html",
  "policyId": "rich-content-v4",
  "deadlineMs": 8000
}
```

Broker tạo `jobId`, `tenantRef`, `inputRef`, policy và deadline sau khi xác minh quyền. Worker không được tự chọn tenant, object key, filesystem path, network URL hoặc policy ID. Ví dụ chỉ minh họa envelope; không gửi bearer token hoặc credential trong message.

### 6.2. Typed output

Parser có thể trả document model:

```json
{
  "schemaVersion": 1,
  "documentType": "rich-document",
  "nodes": [
    { "type": "paragraph", "children": [
      { "type": "text", "value": "Example text" }
    ] }
  ],
  "parserVersion": "parser-build-id"
}
```

Schema cần quy định node types, field types, max lengths, max depth và unknown-field behavior. Không cho model chứa function, class name, executable expression, arbitrary URI fetch instruction hoặc object reference tùy ý.

Sanitizer output nên mang metadata rõ:

```json
{
  "schemaVersion": 1,
  "policyId": "rich-content-v4",
  "policyVersion": 4,
  "sourceRevision": "rev_17",
  "nodes": [
    { "type": "paragraph", "children": [
      { "type": "text", "value": "Example text" }
    ] }
  ]
}
```

Metadata provenance giúp publisher xác minh artifact được tạo từ đúng revision và policy. Nó không phải bằng chứng duy nhất về an toàn; broker vẫn cần xác minh job state và output.

### 6.3. Xác thực message và ownership

- IPC channel chỉ cho phép identity worker được chỉ định truy cập.
- Job ID gắn với tenant, actor, source revision và target format phía broker.
- Worker chỉ đọc object được cấp cho job hiện tại.
- Output reference được broker tạo hoặc cấp namespace riêng.
- Reject message sai schema, version, tenant, job state hoặc vượt size limit.
- Không cho worker tự gửi callback URL; dùng queue/topic nội bộ được cấu hình sẵn.
- Không cho worker truy cập artifact của job khác bằng cách đoán ID.

## 7. Parser isolation theo loại nội dung

Mỗi format có rủi ro parser riêng. Chỉ bật parser cần thiết và tắt tính năng mở rộng không được sản phẩm sử dụng.

### 7.1. HTML và Markdown

- Dùng parser HTML chuẩn và sanitizer parser-aware.
- Không tải image, iframe, stylesheet hoặc script từ URL trong nội dung khi parse.
- Không thực thi script hoặc event handler.
- Giới hạn node count, nesting depth, attribute count, text bytes và CSS complexity.
- Xử lý SVG/MathML/custom elements theo allowlist riêng; mặc định bỏ nếu không cần.
- Kiểm thử DOM sau khi browser parse output để phát hiện parser differential.

Markdown parser có thể hỗ trợ raw HTML, link, image, extension hoặc embedded directive. Tắt raw HTML/extensions không cần thiết; output HTML vẫn phải qua sanitizer trước khi preview.

### 7.2. XML

- Tắt DTD và external general/parameter entities nếu không cần.
- Tắt external schema/stylesheet resolution và XInclude khi không sử dụng.
- Không để parser đọc file local hoặc fetch URL qua entity/reference.
- Giới hạn entity expansion, depth, element count và document bytes.
- Schema validation dùng schema tin cậy, local và versioned.
- Không tin `schemaLocation` hoặc URL do document cung cấp.

### 7.3. PDF và Office documents

- Dùng parser/renderer được cập nhật; chạy trong sandbox không có network/filesystem rộng.
- Không thực thi JavaScript trong PDF, macro hoặc embedded object.
- Tắt external relationship/resource loading trừ khi được kiểm soát.
- Giới hạn page count, object count, image pixels, font complexity và expanded archive bytes.
- Strip hoặc kiểm soát metadata, attachments, links và embedded files theo policy.
- Cô lập từng conversion job; xóa profile và temp files sau khi hoàn tất.

### 7.4. Images và media

- Kiểm tra magic bytes và decode thật; không tin extension/MIME client.
- Giới hạn width, height, total pixels, frame count, duration và decoded memory.
- Re-encode sang format chuẩn nếu sản phẩm cần ảnh đã chuẩn hóa.
- Không phục vụ SVG như trusted HTML nếu chưa có policy/sanitization chuyên biệt.
- Không tải URL ảnh ngoài trong parser; URL import cần fetch service có SSRF protection.

### 7.5. Archive và compressed formats

- Giới hạn số entry, expanded bytes, compression ratio và nesting archive depth.
- Reject absolute path, `..`, drive prefix, symlink/hardlink escape và duplicate path nguy hiểm.
- Giải nén vào thư mục job riêng với quota.
- Không follow link ra ngoài sandbox root.
- Không giải nén recursive không giới hạn.
- Xác minh file type sau khi giải nén; không tin tên entry.

## 8. Sanitizer policy và provenance

Sanitizer policy phải được version hóa, review và kiểm thử. Policy nên mô tả rõ cấu trúc nào được giữ, loại bỏ, chuyển đổi hoặc từ chối.

### 8.1. Allowlist theo tính năng

Ví dụ rich text policy có thể cho phép:

- Paragraph, heading, emphasis, list, blockquote và code block.
- Link với scheme được phép và attribute tối thiểu.
- Image reference đã được broker kiểm tra hoặc media derivative do hệ thống tạo.
- Table nếu editor và renderer hỗ trợ an toàn.

Policy thường loại bỏ hoặc từ chối:

- Script, event handler và javascript URL.
- Object/embed/applet và form ngoài nhu cầu.
- Iframe nếu không có allowlist origin và sandbox riêng.
- SVG/MathML hoặc custom element chưa được đánh giá.
- CSS property có thể gây external resource load hoặc UI behavior không mong muốn.
- Attribute không có trong schema.

Allowlist thực tế phụ thuộc sản phẩm; ví dụ trên không phải danh sách chuẩn dùng cho mọi editor.

### 8.2. Policy theo target

Không dùng một cờ `safe` chung cho mọi output. Cần phân biệt:

- `SanitizedHtml` theo policy rich-content version cụ thể.
- `PlainText` đã parse và giới hạn.
- `SafeLink` có URL scheme/origin đã kiểm tra.
- `ExportDocumentModel` đã loại embedded object theo policy export.
- `JsonDto` được serialize bởi JSON serializer.

HTML đã sanitize không tự an toàn khi đưa vào JavaScript string hoặc URL. Một model phù hợp cho PDF có thể cần policy khác với preview HTML. Serializer phải biết target và policy tương ứng.

### 8.3. Version và stale artifact

Ghi lại:

- Source content ID/revision.
- Parser name/version.
- Sanitizer policy ID/version.
- Sanitizer library/build version.
- Serializer/renderer name/version và config hash.
- Target format, timestamp và output digest.

Khi parser/sanitizer có lỗ hổng hoặc policy thay đổi, đánh dấu derivative/artifact cũ stale, thu hồi khỏi delivery và reprocess từ source còn được phép giữ. Không tiếp tục phục vụ output cũ chỉ vì file đã được tạo thành công.

## 9. Serializer isolation và output validation

Serializer tạo bytes cuối cùng và có thể có bug riêng. Nó cần quyền thấp, không có network và chỉ đọc model được cấp.

### 9.1. Serializer theo target

| Target | Serializer phù hợp | Kiểm soát |
| --- | --- | --- |
| HTML preview | HTML template/DOM serializer | Contextual encoding, CSP, origin isolation và không raw interpolation. |
| JSON API | JSON library | Typed DTO, content type, size/depth limits; client vẫn phải dùng DOM sink an toàn. |
| XML | XML serializer | Escaping đúng XML, external entity resolution tắt và schema đã tin cậy. |
| URL | URL builder/component encoder | Parse, scheme/origin allowlist và encode từng component. |
| PDF | Renderer trong sandbox | Không script/network/file access rộng; page/CPU/memory/output limits. |
| Office/document | Package serializer | Relationship allowlist, archive limits, không macro/embedded object ngoài policy. |

Không dùng HTML escape để tạo JSON, URL encode để tạo HTML attribute hoặc JSON.stringify để nhúng tùy tiện vào script element. Mỗi target cần serializer đúng grammar.

### 9.2. Artifact validation

Sau khi serializer hoàn tất, một bước kiểm tra độc lập nên xác minh:

- Process exit status và job ID khớp.
- Output tồn tại trong namespace của job và là file/stream dự kiến.
- Output bytes nằm trong giới hạn.
- Magic bytes/media type/format signature phù hợp target.
- Không có unexpected embedded object, macro, script hoặc external relationship.
- Metadata không chứa path, user secret hoặc thông tin nội bộ không cần thiết.
- Digest và provenance được ghi nhận.
- Artifact chưa được publish trước khi validation thành công.

Không tin filename hoặc extension do serializer trả về. Publisher tạo object key và metadata theo schema server-side.

## 10. Quản lý job, state machine và cleanup

Pipeline bất đồng bộ cần state machine rõ để tránh publish output dở dang hoặc output của revision cũ.

```text
RECEIVED
   │ validate/authz
   ▼
QUARANTINED
   │ parser
   ▼
PARSED
   │ sanitizer
   ▼
SANITIZED
   │ serializer
   ▼
SERIALIZED
   │ artifact validation
   ▼
READY_TO_PUBLISH
   │ authorization + revision check
   ▼
PUBLISHED

Any stage failure -> FAILED / REJECTED / TIMED_OUT
Cleanup temp data after terminal state and retention policy.
```

Chỉ transition hợp lệ mới được thực hiện. Ví dụ serializer không thể tự đặt job thành `PUBLISHED`; broker/publisher mới có quyền đó sau khi kiểm tra artifact.

### 10.1. Retry và idempotency

- Job ID duy nhất và gắn source revision/target/policy.
- Retry parser/sanitizer/serializer không tạo nhiều artifact được publish.
- Không retry lỗi deterministic như malformed input hoặc policy rejection.
- Retry lỗi transient có budget và backoff.
- Output temp path tách theo attempt; attempt cũ không thể ghi đè attempt mới.
- Publisher dùng compare-and-swap/state check để tránh publish revision stale.

### 10.2. Cleanup

- Xóa temp files khi success, failure, timeout hoặc cancellation.
- Có sweeper dọn orphan job/artifact sau crash.
- Xóa profile/browser cache của renderer.
- Áp dụng retention riêng cho raw quarantine, sanitized derivative và export.
- Không giữ raw file lâu hơn mục đích nghiệp vụ.
- Cleanup chạy với quyền giới hạn và kiểm tra path dưới root được phép.

## 11. Cô lập preview và delivery

Preview HTML là một sink đặc biệt vì browser sẽ parse và có thể thực hiện hành vi của tài liệu. Dù parser/sanitizer/serializer chạy trong sandbox server, preview vẫn cần bảo vệ ở browser.

- Phục vụ preview trên origin riêng không chia sẻ cookie/storage của ứng dụng chính.
- Dùng iframe sandbox với capability tối thiểu nếu preview được nhúng.
- Không cấp `allow-scripts` hoặc `allow-same-origin` theo mặc định.
- Áp dụng CSP nghiêm ngặt cho preview; chặn script, object và network ngoài theo policy.
- Không cho preview truy cập parent DOM hoặc application API.
- Không tải external images/fonts/iframes tùy ý; dùng asset proxy có SSRF policy nếu tính năng cần.
- Dùng `postMessage` có origin/source validation và schema rõ nếu cần giao tiếp.
- Cache draft theo user/tenant/revision và dùng `private`/`no-store` phù hợp.
- Kiểm tra authorization tại thời điểm lấy preview/download, không chỉ lúc tạo job.

Sandbox của parser không thay browser isolation. Browser sandbox và CSP cũng không thay server-side sanitizer.

## 12. Ví dụ orchestration và contract

Ví dụ pseudocode cho broker:

```ts
async function processContent(job: ContentJob) {
  assertJobSchema(job);
  assertJobAuthorized(job);
  assertWithinInputBudget(job);

  const parsed = await parserPool.run({
    inputRef: job.inputRef,
    format: job.inputFormat,
    limits: PARSER_LIMITS,
    deadlineMs: job.parserDeadlineMs
  });

  validateDocumentModel(parsed, DOCUMENT_SCHEMA);

  const sanitized = await sanitizerPool.run({
    document: parsed.document,
    policyId: job.policyId,
    policyVersion: job.policyVersion
  });

  validateSanitizedModel(sanitized, job.policyVersion);

  const artifact = await serializerPool.forTarget(job.targetFormat).run({
    document: sanitized.document,
    target: job.targetFormat,
    limits: SERIALIZER_LIMITS
  });

  validateArtifact(artifact, job);
  await publisher.publishIfCurrentRevision(job, artifact);
}
```

Đây là pseudocode kiến trúc, không phải API của một thư viện cụ thể. `run()` phải thực thi ở process/container tách biệt với timeout/kill thật; không chỉ gọi function trong cùng web process. Các hàm `validate...` kiểm tra schema, provenance, limits và authorization ở broker; worker không tự cấp quyền publish.

### 12.1. Không truyền raw path hoặc URL

Thay vì gửi `C:\uploads\...` hoặc `/tmp/...` từ client, broker tạo opaque object reference có scope. Worker nhận một read-only handle hoặc file descriptor đã mở trong namespace của job. Worker không thể thay đổi path để đọc file khác.

Không gửi URL để worker tự tải. Nếu cần fetch resource, broker gọi fetch service riêng với policy SSRF; parser chỉ nhận bytes đã được cấp.

## 13. Kiểm thử kiến trúc isolation

Test cần chứng minh ranh giới thực thi tồn tại, không chỉ chứng minh code path trả kết quả đúng.

### 13.1. Boundary tests

- Parser worker không thể đọc application config, environment secret hoặc credential mount.
- Worker không thể truy cập database, metadata endpoint, loopback hoặc mạng nội bộ.
- Worker không thể ghi ngoài job output directory.
- Worker không thể tạo process hoặc syscall ngoài allowlist.
- Worker không thể đọc artifact của job/tenant khác.
- Kill worker giải phóng CPU/memory/process và job chuyển terminal state.
- IPC reject schema/version/size/tenant mismatch.

Thử nghiệm network/filesystem nên chạy trong staging/sandbox riêng, với canary file và endpoint giả. Không dùng credential hoặc dữ liệu production.

### 13.2. Parser tests

- Malformed HTML/XML/JSON/PDF/Office file.
- DTD/external entity, external relationship và reference tới local file.
- Deep nesting, node explosion, huge string và duplicate key.
- Archive có nhiều entry, nested archive, path traversal hoặc expansion bất thường.
- Image dimensions/pixel count/frame count vượt limit.
- Parser timeout, crash, memory limit và output schema invalid.

Assert worker bị terminate hoặc trả lỗi có kiểm soát; raw content không được chuyển tiếp sang preview.

### 13.3. Sanitizer tests

- Element/attribute nằm trong allowlist được giữ đúng.
- Event handler, scriptable element, dangerous URL scheme và embedded content bị loại theo policy.
- Unknown node/attribute bị reject hoặc remove theo quy tắc rõ.
- CSS và URL được xử lý bằng parser/policy phù hợp, không regex tổng quát.
- Policy version sai hoặc thiếu bị từ chối.
- Sanitizer failure không trả raw HTML.
- Parse/serialize round-trip không tạo node ngoài allowlist.

### 13.4. Serializer tests

- HTML text/attribute được encode đúng context.
- JSON được tạo bởi serializer và có content type chính xác.
- XML serializer không tạo DTD/external entity ngoài policy.
- URL component được encode đúng và scheme/origin được validate.
- PDF/document output không chứa macro/script/relationship ngoài policy.
- Output byte/page/object limit được áp dụng.
- Artifact metadata không lộ temp path, secret hoặc host detail.

### 13.5. Cross-stage tests

- Model parser → sanitizer → serializer giữ đúng content semantics.
- Mỗi stage từ chối schema version không hỗ trợ.
- Artifact mang đúng source revision, policy version và renderer version.
- Worker stage không thể tự thay tenant, target hoặc policy.
- Policy/library upgrade đánh dấu artifact cũ stale.
- Crash giữa các stage không publish partial artifact.
- Retry không tạo duplicate publish hoặc vượt quota.

### 13.6. Fuzzing và regression

Fuzz parser/sanitizer/serializer trong worker cô lập, giới hạn thời gian và memory. Lưu corpus đã loại bỏ dữ liệu nhạy cảm để regression. Khi có crash:

1. Thu thập job ID, parser/version, input digest và stage.
2. Không ghi raw file hoặc secret vào log thông thường.
3. Cách ly fixture, tái hiện trong sandbox không có network.
4. Cập nhật dependency/policy và regression test.
5. Reprocess hoặc thu hồi derivative/artifact bị ảnh hưởng.

## 14. Logging, observability và vận hành

Log cần đủ để vận hành worker pool nhưng không ghi nội dung tài liệu thô.

Field hữu ích:

- Job ID, tenant reference đã opaque, source revision và target.
- Stage, worker image/build version và policy version.
- Input/output bytes, node/page count, duration và resource usage.
- Outcome code: parsed, rejected, sanitized, timed out, crashed hoặc published.
- Retry attempt, queue wait, cleanup result và artifact digest.

Không log raw HTML, document body, token, cookie, full filesystem path hoặc upstream response. Giới hạn độ dài field, redact secret và xử lý control characters bằng structured logger. Metric label phải có cardinality hữu hạn; không dùng filename, URL hoặc user input làm label.

Alert nên theo dõi:

- Worker crash/timeout rate tăng.
- Queue depth hoặc queue wait vượt ngưỡng.
- Parser/sanitizer rejection bất thường theo format.
- Egress deny hoặc filesystem access attempt.
- Output amplification và resource limit hit.
- Orphan temp files hoặc cleanup failure.
- Artifact bị stale nhưng vẫn được yêu cầu.

## 15. Lỗi kiến trúc thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| Parse file trong web process | Parser exploit có thể tiếp cận credential và request context. | Chuyển sang worker/process riêng với quyền thấp. |
| Dùng thread hoặc class loader làm sandbox | Không tạo ranh giới OS đáng tin cậy. | Process/container/microVM phù hợp threat model. |
| Container privileged hoặc mount host | Worker compromise có thể vượt sandbox. | Non-privileged, read-only rootfs, capability drop và mount tối thiểu. |
| Worker có network egress | Tài liệu có thể kích hoạt SSRF hoặc exfiltration. | Deny egress; fetch qua service chuyên biệt. |
| Worker dùng application credentials | Parser bug có thể truy cập DB/cloud secrets. | Identity riêng, không mount credential. |
| Sanitizer dùng regex | Bỏ sót parser behavior và malformed markup. | Parser-aware sanitizer với allowlist. |
| Parse thành công được coi là safe | Nội dung vẫn có thể chứa active content hoặc URL nguy hiểm. | Sanitizer policy gate và output validation. |
| Một `trusted=true` cho mọi output | HTML-safe bị dùng nhầm cho JS/URL/SQL. | Type/policy theo target và serializer riêng. |
| Truyền object serialization tùy ý qua IPC | Deserialization có thể kích hoạt gadget/code hoặc schema confusion. | Data-only schema, version và size limits. |
| Không giới hạn depth/bytes/time | Parser/renderer có thể gây DoS. | Budget theo từng stage và kill worker thật. |
| Fallback sang raw khi sanitizer lỗi | Nội dung chưa kiểm soát được render. | Fail closed, quarantine/reject. |
| Publish ngay sau serializer exit 0 | Artifact có thể sai format, stale hoặc mang metadata nguy hiểm. | Artifact validation và revision/policy check. |
| Không version hóa policy/renderer | Artifact cũ tiếp tục được phục vụ sau khi policy đổi. | Provenance, stale detection và reprocess. |

## 16. Checklist review

- [ ] Parser, sanitizer và serializer có ranh giới trách nhiệm và input/output schema riêng.
- [ ] Nội dung không tin cậy được xử lý trong process/container có identity và quyền thấp.
- [ ] Worker không có database/cloud/application credentials.
- [ ] Network egress bị chặn; external fetch đi qua service có SSRF policy riêng.
- [ ] Filesystem read-only ngoài job scope; temp/output directory có quota và cleanup.
- [ ] Không có privileged container, host mount, Docker socket hoặc service account token không cần.
- [ ] CPU, memory, wall-clock, process, file descriptor, bytes, depth, node/page/pixel và output limits được đặt.
- [ ] Queue/concurrency/rate limits có global và per-tenant fairness.
- [ ] IPC dùng data-only schema có version, size limit, job/tenant ownership validation.
- [ ] Parser không chạy script/macro, không resolve external entity/resource và không đoán format từ extension.
- [ ] Sanitizer dùng parser-aware allowlist, policy version và fail-closed behavior.
- [ ] Sanitized output có target semantics; không dùng một trusted flag chung.
- [ ] Serializer dùng thư viện đúng target và encode đúng context.
- [ ] Artifact được kiểm tra bytes, format, metadata, digest, revision và policy trước publish.
- [ ] Preview được cô lập origin/browser; authorization được kiểm tra lúc delivery.
- [ ] Retry, state machine, stale detection và cleanup xử lý crash/timeout.
- [ ] Logs có structured schema, redaction, field limits và không chứa raw content/secret.
- [ ] Có boundary, parser, sanitizer, serializer, cross-stage, fuzz và regression tests.

## Kết luận

Cô lập parser, sanitizer và serializer giúp giới hạn tác động khi xử lý HTML, XML, ảnh, archive hoặc tài liệu không tin cậy. Parser chỉ tạo cấu trúc có kiểu và giới hạn; sanitizer áp dụng policy allowlist đã version hóa; serializer tạo output cho một target/context cụ thể. Mỗi stage cần process/container có quyền tối thiểu, không có credential hoặc network không cần thiết, filesystem/job scope riêng, IPC có schema và resource budgets, cùng timeout/kill/cleanup thật. Chỉ publish artifact sau khi kiểm tra định dạng, kích thước, provenance, revision và policy. Isolation là defense in depth: validation, sanitizer đúng parser, output encoding, authorization và browser preview isolation vẫn phải được thực hiện ở các ranh giới tương ứng.
# Parser, sanitizer và serializer được cô lập

Parser, sanitizer và serializer thường xử lý dữ liệu có thể bị người dùng hoặc hệ thống bên ngoài kiểm soát. Chúng phải hiểu những định dạng phức tạp như HTML, XML, JSON, ảnh, tài liệu, archive hoặc message schema. Một lỗi trong parser có thể làm lộ bộ nhớ, tiêu thụ cạn CPU, ghi tệp ngoài vùng cho phép hoặc kích hoạt hành vi không mong muốn. Một sanitizer cấu hình sai có thể để lọt nội dung nguy hiểm; một serializer dùng sai ngữ cảnh có thể biến dữ liệu bình thường thành injection hoặc làm lộ trường nội bộ.

Kiến trúc an toàn tách rõ trách nhiệm và quyền hạn của ba thành phần. Parser chỉ chuyển representation thành cấu trúc dữ liệu theo grammar; sanitizer áp dụng policy để giữ lại phần nội dung được phép; serializer chuyển dữ liệu đã được kiểm soát thành output theo một định dạng và ngữ cảnh cụ thể. Các thành phần không nên dùng chung quyền truy cập rộng, không tự quyết định nghiệp vụ và không được tin rằng kết quả từ thành phần trước luôn an toàn cho mọi mục đích.

## 1. Vì sao cần cô lập ba trách nhiệm

Parser, sanitizer và serializer có bề mặt tấn công khác nhau:

| Thành phần | Nhiệm vụ | Rủi ro khi thiết kế sai |
|---|---|---|
| Parser | Đọc byte hoặc chuỗi, kiểm tra grammar và tạo cấu trúc có kiểu. | Parser bug, memory exhaustion, recursion sâu, entity expansion, archive bomb hoặc xử lý tệp lỗi. |
| Sanitizer | Áp dụng allowlist lên cấu trúc cần giữ lại, thường là HTML/rich text hoặc metadata. | Allowlist thiếu, hiểu sai cấu trúc, bỏ sót thuộc tính/scheme nguy hiểm hoặc serialize lại theo cách không an toàn. |
| Serializer | Biến dữ liệu nội bộ thành JSON, HTML, XML, CSV, message hoặc định dạng lưu trữ. | Injection do sai context, rò rỉ field nội bộ, output sai schema hoặc tạo payload không nhất quán. |

“Cô lập” có hai ý nghĩa bổ sung. Thứ nhất là cô lập trách nhiệm qua interface, kiểu dữ liệu và hợp đồng rõ ràng để một bước không tự ý làm công việc của bước khác. Thứ hai là cô lập thực thi và quyền hệ điều hành đối với thành phần xử lý input phức tạp hoặc không tin cậy. Không phải mọi serializer đơn giản đều cần một container riêng; mức cô lập phải phù hợp với độ phức tạp, mức độ phơi bày và hậu quả nếu thành phần bị khai thác.

Ví dụ, một endpoint nhận file tài liệu có thể dùng kiến trúc:

```mermaid
flowchart LR
    U[Client hoặc đối tác] --> I[Ingress: auth, size limit]
    I --> S[Kho tạm cách ly]
    S --> P[Parser worker sandbox]
    P --> A[Cấu trúc dữ liệu trung gian]
    A --> C[Sanitizer theo policy]
    C --> D[DTO hoặc model đã duyệt]
    D --> Z[Serializer theo output context]
    Z --> O[API, browser hoặc storage]
```

Ingress xác thực request và giới hạn tài nguyên ban đầu. Parser worker xử lý file trong môi trường hạn chế. Sanitizer quyết định nội dung nào được phép giữ lại. Ứng dụng áp dụng authorization và quy tắc nghiệp vụ trước khi công bố dữ liệu. Serializer tạo output bằng thư viện phù hợp với đích nhận.

## 2. Ranh giới tin cậy và hợp đồng giữa các bước

Trước khi triển khai, xác định rõ dữ liệu nào đi qua từng ranh giới và ai chịu trách nhiệm xác nhận dữ liệu đó. Một kết quả parse thành công chỉ có nghĩa là dữ liệu có thể được diễn giải theo grammar được chọn; nó không chứng minh nội dung hợp lệ về nghiệp vụ, an toàn để render hoặc được phép lưu trữ.

Hợp đồng giữa các bước nên mô tả:

- **Đầu vào:** định dạng được hỗ trợ, version, encoding, giới hạn byte, kích thước sau giải nén và loại tệp được chấp nhận.
- **Đầu ra:** kiểu dữ liệu, schema version, giới hạn số node/trường, quy tắc null và cách biểu diễn lỗi.
- **Nguồn gốc:** mã job, tenant, người gửi đã xác thực và tham chiếu tới object gốc; không dựa vào field do payload tự khai báo để cấp quyền.
- **Policy:** sanitizer version, allowlist và quy tắc xử lý URL, tag, attribute hoặc metadata.
- **Quyền:** thành phần nào được đọc object, ghi object, gọi network, truy cập secret hoặc phát hành dữ liệu ra ngoài.
- **Vòng đời:** timeout, retry, hủy job, xóa tệp tạm, retention và cách xử lý kết quả lỗi một phần.

Nên dùng một representation trung gian có kiểu và schema version thay vì truyền chuỗi không rõ nghĩa giữa các thành phần. Ví dụ, parser HTML có thể trả về cây node có giới hạn; sanitizer nhận cây đó và trả về kiểu `SanitizedRichText`; serializer HTML chỉ nhận kiểu đã được phê duyệt. Kiểu dữ liệu giúp làm rõ hợp đồng, nhưng vẫn cần kiểm tra runtime vì dữ liệu từ process hoặc queue có thể bị giả mạo hoặc lỗi version.

Không để parser quyết định quyền truy cập, tenant hoặc hành động nghiệp vụ. Không để sanitizer quyết định người dùng có được xem resource. Không để serializer tự lấy dữ liệu tùy ý từ database hoặc thêm field nhạy cảm vào response.

## 3. Cô lập parser khi xử lý input phức tạp

Parser phải coi byte, file và message nhận từ bên ngoài là không tin cậy. Với định dạng phức tạp hoặc thư viện có bề mặt tấn công lớn, nên chạy parser trong worker riêng hoặc sandbox có giới hạn rõ ràng. Tách parser khỏi web process giúp một lỗi trong thư viện phân tích không tự động có quyền truy cập session, database connection, application secret hoặc toàn bộ filesystem của ứng dụng.

### 3.1. Giới hạn quyền của parser worker

Một parser worker nên có các đặc tính sau, tùy nền tảng triển khai:

- Chạy bằng user/service identity riêng, không chạy với quyền root hoặc quyền quản trị host.
- Chỉ đọc object đầu vào cụ thể và chỉ ghi kết quả vào thư mục hoặc object prefix tạm được cấp cho job đó.
- Filesystem tối thiểu, tốt nhất là root filesystem read-only; vùng tạm có dung lượng giới hạn và được xóa sau job.
- Không có network egress theo mặc định. Nếu cần tải tài nguyên, phải qua dịch vụ fetch riêng có allowlist và kiểm soát SSRF.
- Không mount Docker socket, host filesystem, secret store hoặc credential của ứng dụng vào worker.
- Áp dụng CPU, memory, process count, file descriptor, disk quota và wall-clock timeout.
- Dùng syscall/container sandbox phù hợp như seccomp, AppArmor, SELinux hoặc cơ chế cô lập tương đương khi môi trường hỗ trợ.
- Mỗi job có định danh và phạm vi tài nguyên riêng; không chia sẻ thư mục writable giữa tenant.

Container là một lớp cô lập hữu ích nhưng không tự động tạo ra sandbox hoàn hảo. Cần cập nhật runtime và image, giới hạn capability, tránh privileged mode, bảo vệ kernel/host và đánh giá các lỗ hổng của nền tảng container. Với định dạng có rủi ro cao hoặc yêu cầu cách ly mạnh, cân nhắc VM hoặc dịch vụ xử lý tách biệt.

### 3.2. Giới hạn độ phức tạp của input

Giới hạn request body ở ingress là chưa đủ. Một file nhỏ có thể tạo ra cấu trúc lớn hoặc tốn nhiều CPU khi parse. Cần đặt giới hạn theo từng định dạng:

| Định dạng | Giới hạn nên xem xét |
|---|---|
| JSON/XML | Tổng byte, độ sâu lồng nhau, số node, số thuộc tính, độ dài string và thời gian parse. |
| HTML/rich text | Số node, độ sâu DOM, số attribute, độ dài URL và thời gian sanitize. |
| ZIP/archive | Số entry, tổng kích thước giải nén, tỷ lệ nén, độ sâu thư mục, tên entry và symlink. |
| Ảnh | Kích thước pixel, số frame, số trang, metadata, bộ nhớ giải mã và thời gian xử lý. |
| PDF/tài liệu | Số trang, object, embedded file, font, ảnh, kích thước giải mã và thời gian render. |
| Message | Byte size, số field, độ sâu, schema version và kích thước sau giải nén. |

Kiểm tra giới hạn trong lúc đọc/giải nén, không chờ đến khi đã cấp phát toàn bộ tài nguyên. Với archive, không chỉ kiểm tra tên tệp mà còn phải ngăn path traversal trong entry, symlink escape và ghi đè tệp đã tồn tại. Tệp đầu ra phải nằm trong vùng tạm được cấp riêng cho job.

### 3.3. Không tự động tải tài nguyên từ input

Một số parser có thể tải external entity, stylesheet, font, ảnh hoặc URL tham chiếu trong tài liệu. Điều này có thể biến parser thành SSRF client hoặc làm lộ thông tin mạng nội bộ. Tắt external entity và external resource loading khi không cần. Nếu nghiệp vụ bắt buộc lấy tài nguyên từ xa, chuyển việc fetch sang một thành phần riêng có allowlist host, DNS/IP validation, redirect policy, timeout và giới hạn byte.

Không để parser truy cập metadata service, localhost, loopback, private network hoặc endpoint quản trị chỉ vì file chứa một URL. Việc parse file nên hoạt động với dữ liệu đã được cung cấp, không tự tạo kết nối mạng ngoài dự kiến.

### 3.4. Xử lý kết quả và lỗi parser

Parser worker chỉ nên trả cấu trúc đã giới hạn, mã trạng thái ổn định và mã tham chiếu. Không trả stack trace, đường dẫn host, environment variable hoặc nội dung file vào API client. Nếu worker crash, timeout hoặc vượt quota, đánh dấu job thất bại, dọn tài nguyên và ghi nhận mã lỗi có thể giám sát.

Không tự động retry vô hạn một input làm worker crash. Đặt retry budget, phân loại lỗi có thể thử lại và lỗi vĩnh viễn, đồng thời cách ly message lỗi lặp lại. Nếu parser tạo kết quả một phần, chỉ công bố khi bước xác thực toàn bộ hoàn tất; nếu không, xóa hoặc giữ kết quả tạm theo quy trình điều tra đã được kiểm soát.

## 4. Cô lập sanitizer và quản lý policy

Sanitizer có nhiệm vụ tạo ra một biểu diễn được phép theo policy cụ thể. Với HTML, sanitizer tốt thường parse thành cây cấu trúc rồi áp dụng allowlist cho element, attribute và URL scheme. Không dùng regex để xóa chuỗi `script` hoặc các mẫu ký tự đơn giản; HTML parser có quy tắc lồng, entity, namespace và phục hồi lỗi phức tạp.

### 4.1. Dùng allowlist theo nhu cầu

Định nghĩa tập nội dung tối thiểu cần cho nghiệp vụ. Ví dụ, trình soạn thảo ghi chú có thể cho phép `p`, `br`, `strong`, `em`, `ul`, `ol`, `li` và `a`. Không cho phép mặc định `script`, `style`, `iframe`, `object`, `embed`, event handler (`on*`), thuộc tính điều khiển style tùy ý hoặc namespace không cần thiết.

Với link, chỉ giữ scheme được phép như `https` và có thể `mailto` nếu nghiệp vụ cần. Kiểm tra URL sau khi parse và canonicalize; không chỉ so sánh prefix chuỗi. Cân nhắc loại bỏ userinfo, kiểm soát host nếu chỉ cho liên kết nội bộ, và quy định `target`/`rel` theo policy của sản phẩm.

Nếu cho phép ảnh hoặc media, cần policy riêng cho `src`, host, data URL, kích thước và việc tải tài nguyên. Cho phép một tag không có nghĩa là mọi attribute của tag đó đều an toàn.

### 4.2. Sanitizer phải chạy trên cấu trúc đã parse

Luồng xử lý rich text nên là:

1. Parse bằng parser HTML phù hợp, cấu hình không tải external resource.
2. Duyệt cây node và áp dụng allowlist tag, attribute, namespace và URL scheme.
3. Loại bỏ node nguy hiểm hoặc thay bằng text theo policy; loại bỏ attribute không được phép.
4. Kiểm tra các invariant của cây sau khi lọc.
5. Serialize kết quả bằng serializer HTML tương ứng; không nối chuỗi thủ công.
6. Gắn metadata policy/version cho kết quả để biết sanitizer nào đã tạo ra nó.

Nếu parser và sanitizer dùng chung thư viện, chúng vẫn cần interface và policy tách biệt. Với input đặc biệt rủi ro, có thể đặt cả parse và sanitize trong worker sandbox, sau đó ứng dụng chỉ nhận output đã giới hạn. Nếu sanitizer chạy trong cùng process ứng dụng, chỉ cấp cho nó dữ liệu và quyền cần thiết; không truyền database handle hoặc secret.

### 4.3. Kết quả sanitizer không an toàn ở mọi context

HTML đã sanitize chỉ có thể được dùng ở ngữ cảnh HTML mà policy đã xác định. Không lấy chuỗi đó chèn vào JavaScript, CSS, URL, attribute bất kỳ hoặc shell. Nếu output được hiển thị trong một context khác, phải serialize/encode lại theo context đó hoặc từ chối chuyển đổi.

Nên dùng kiểu riêng như `SanitizedHtml` thay cho string chung, để API render yêu cầu đúng loại dữ liệu. Kiểu này giảm nhầm lẫn ở compile time nhưng không phải bằng chứng mật mã; dữ liệu đọc từ database, queue hoặc process khác vẫn cần xác minh nguồn gốc và version. Khi policy sanitizer thay đổi, cân nhắc sanitize lại nội dung đã lưu thay vì giả định kết quả cũ vẫn đáp ứng policy mới.

### 4.4. Cập nhật sanitizer an toàn

Sanitizer và parser có thể phát sinh CVE hoặc thay đổi cách xử lý markup. Theo dõi phiên bản, cập nhật định kỳ, chạy regression test với bộ fixture đại diện và đánh giá lại allowlist khi nâng cấp. Không tự mở rộng allowlist chỉ để sửa một nội dung hiển thị bị mất; cần xác định element/attribute thực sự cần thiết và tác động bảo mật trước khi thay đổi.

## 5. Cô lập serializer và kiểm soát output context

Serializer chuyển dữ liệu có cấu trúc thành representation mà client hoặc hệ thống khác tiêu thụ. Nó nên nhận DTO có schema rõ ràng, không nhận trực tiếp request object, entity ORM hoặc object tùy ý. Serializer không nên tự quyết định quyền truy cập; bước application/use-case phải tạo DTO chỉ chứa các field mà actor được phép nhận.

### 5.1. Dùng serializer chuẩn, không tự nối chuỗi

JSON phải được tạo bằng JSON serializer. XML phải dùng thư viện serializer XML với cấu hình phù hợp. CSV phải dùng writer hiểu quy tắc quoting của CSV. Message broker phải dùng serializer theo schema đã đăng ký hoặc hợp đồng versioned. Tránh tạo output bằng nối chuỗi vì dấu nháy, delimiter, newline và encoding dễ làm thay đổi cấu trúc.

Ví dụ JSON:

```python
import json


def serialize_public_profile(profile):
    dto = {
        "id": profile.public_id,
        "displayName": profile.display_name,
        "bio": profile.bio,
    }
    return json.dumps(dto, ensure_ascii=False)
```

DTO được tạo bằng allowlist field tường minh. Không serialize toàn bộ object `profile.__dict__` hoặc entity ORM vì có thể vô tình đưa password hash, internal flag, token, tenant metadata hoặc relationship nội bộ vào response. JSON serializer bảo vệ cú pháp JSON; nếu client đưa giá trị vào DOM, client vẫn phải dùng API DOM an toàn và không chuyển JSON string thành HTML.

### 5.2. Encoding theo context ở lớp render

Serializer JSON, HTML template và URL builder có trách nhiệm khác nhau. Một chuỗi được JSON encode không mặc nhiên an toàn khi nhúng vào HTML. Một giá trị HTML text đã encode không được tái sử dụng trong JavaScript hoặc URL. Ưu tiên template engine auto-escape, DOM API đặt text và URL builder chuẩn. Với JSON nhúng trong HTML, dùng cơ chế serialize dành riêng cho HTML script context để xử lý trường hợp `</script>` và các ký tự có ý nghĩa với HTML parser.

Không để serializer tổng quát nhận tham số `raw=true` hoặc tắt escaping tùy tiện từ caller. Nếu một luồng cần output HTML đã sanitize, dùng kiểu và API chuyên biệt, giới hạn nơi có thể gọi và review các thay đổi policy.

### 5.3. Kiểm soát dữ liệu trước khi serialize

Trước khi serialize, xác nhận:

- Actor có quyền nhận từng field; dữ liệu theo tenant đã được lọc ở use case.
- Field nội bộ và secret đã bị loại bỏ khỏi DTO.
- Schema version, null semantics, number precision, timezone và encoding được xác định.
- Kích thước output và số phần tử có giới hạn.
- Nội dung lỗi đã được chuẩn hóa; không serialize exception hoặc object runtime trực tiếp.
- Log và audit dùng representation riêng, có redaction và không sao chép toàn bộ response nhạy cảm.

## 6. Giữ interface nhỏ và quyền tối thiểu

Các thành phần nên giao tiếp qua interface nhỏ, versioned và có kiểu. Ví dụ:

```text
ParserInput  = { jobId, objectRef, declaredFormat, limits }
ParserOutput = { schemaVersion, documentTreeRef, parseStatus, metrics }

SanitizerInput  = { documentTreeRef, policyId, policyVersion }
SanitizerOutput = { sanitizedContentRef, policyVersion, findings }

SerializerInput  = { approvedDto, outputFormat, schemaVersion }
SerializerOutput = { contentRef, contentType, byteLength }
```

Đây là hợp đồng minh họa. `objectRef` và các reference khác phải là ID nội bộ được cấp sau khi xác thực, không phải URL tùy ý do payload cung cấp. Worker phải kiểm tra quyền trên từng reference, tenant và job; không cho phép đổi `objectRef` để đọc object của job khác. Nếu kết quả đi qua queue, xác thực producer, schema version và message integrity ở consumer.

Tránh truyền file path tuyệt đối, raw credential hoặc database connection qua message. Dùng object reference có thời hạn, quyền tối thiểu và audit. Giới hạn kích thước output, số finding và độ sâu cấu trúc để một worker lỗi không thể làm consumer cấp phát bộ nhớ vô hạn.

## 7. Quản lý job, retry và dữ liệu tạm

Parser và sanitizer worker thường xử lý tác vụ bất đồng bộ. Cần thiết kế vòng đời job rõ ràng:

1. Ingress xác thực caller, kiểm tra quyền upload và tạo job ID không đoán được.
2. File được lưu trong vùng quarantine với key do server tạo; không public và không executable.
3. Queue chỉ mang job ID và object reference cần thiết, không chứa payload lớn hoặc secret.
4. Worker lấy job, kiểm tra quyền và giới hạn, xử lý trong sandbox, ghi output vào vùng tạm của job.
5. Kết quả được kiểm tra schema và policy trước khi đánh dấu hoàn tất.
6. Ứng dụng công bố reference kết quả sau khi authorization và nghiệp vụ cho phép.
7. Tệp tạm, object trung gian và message được xóa theo retention; job lỗi được đưa vào trạng thái cách ly để điều tra.

Retry phải có giới hạn và idempotency. Không tạo nhiều bản sao output mỗi lần retry nếu job đã hoàn tất. Hủy job cần dừng process, thu hồi quyền object tạm và dọn tài nguyên. Nếu worker crash, supervisor phải thu hồi process/container và kiểm tra rằng không còn tiến trình con hoặc tệp mở tồn tại.

## 8. Logging, monitoring và phản ứng sự cố

Theo dõi hành vi của từng thành phần mà không ghi nguyên input. Các metric hữu ích gồm số job, thời gian parse/sanitize/serialize, tỷ lệ lỗi theo mã, timeout, quota exceeded, kích thước input/output, số lần retry và worker crash. Không dùng filename, URL đầy đủ, payload, email hoặc token làm metric label.

Log nên chứa job ID, component, phiên bản parser/sanitizer/serializer, policy version, mã lỗi và kết quả. Không ghi file body, raw HTML, credential, stack trace đầy đủ hoặc đường dẫn host. Nếu cần mẫu input để tái hiện lỗi, dùng fixture tổng hợp hoặc bản đã được redaction và lưu ở kho có quyền hạn, retention riêng.

Đặt cảnh báo khi:

- Tỷ lệ worker crash, timeout hoặc quota exceeded tăng bất thường.
- Một loại file hoặc schema tạo output lớn bất thường.
- Có nhiều job cùng một nguồn làm parser thất bại hoặc retry liên tục.
- Worker cố truy cập network, filesystem hoặc object ngoài quyền đã cấp.
- Sanitizer phát hiện nhiều nội dung bị loại bỏ bất thường sau thay đổi upstream.
- Output serializer tạo content type hoặc schema version không khớp hợp đồng.

Khi phát hiện khai thác hoặc hành vi vượt quyền, cô lập worker pool liên quan, thu hồi credential/object reference, giữ audit cần thiết và xác định các job/object bị ảnh hưởng. Cập nhật thư viện, policy hoặc image sau khi xác định nguyên nhân; không mở lại xử lý hàng loạt trước khi có test xác nhận.

## 9. Kiểm thử kiến trúc cô lập

Kiểm thử cần chứng minh cả kết quả chức năng lẫn ranh giới quyền. Không chỉ test một file hợp lệ được parse thành công.

| Lớp kiểm thử | Trường hợp cần xác minh |
|---|---|
| Parser unit/integration | File sai grammar, encoding lỗi, cấu trúc sâu, entity expansion, archive traversal, kích thước sau giải nén và parser timeout. |
| Sandbox | Worker không đọc secret, host filesystem hoặc object job khác; không có network egress; CPU/memory/disk/time quota có hiệu lực. |
| Sanitizer | Tag/attribute/scheme ngoài allowlist bị loại; markup hợp lệ giữ đúng cấu trúc; policy version được gắn với kết quả. |
| Serializer | DTO không chứa field nội bộ; JSON/XML/CSV hợp lệ; output encoding đúng context; dữ liệu không thể thoát khỏi cấu trúc. |
| Boundary/queue | Message sai schema, reference giả, tenant mismatch, retry trùng và kết quả cũ không được công bố. |
| Lifecycle | Timeout, crash, cancel và validation failure đều dọn tệp tạm và thu hồi quyền. |
| Observability | Log không chứa payload/secret; metric không có label chứa dữ liệu cá nhân; audit đủ truy vết job. |

Với HTML, kiểm tra DOM cuối cùng trong browser thật cho các trường hợp rich text và URL. Với file, dùng fixture tổng hợp và mẫu kiểm thử vô hại; không đưa malware thật vào CI. Kiểm thử sandbox trong môi trường cô lập, không thử các payload làm cạn tài nguyên trên production.

## 10. Anti-pattern cần tránh

| Anti-pattern | Hậu quả | Cách thiết kế lại |
|---|---|---|
| Parse file trong web process có quyền rộng | Lỗi parser có thể ảnh hưởng session, secret và filesystem ứng dụng. | Worker riêng, identity tối thiểu, sandbox và quota. |
| Parser tự tải URL trong tài liệu | SSRF, truy cập mạng nội bộ hoặc tải dữ liệu ngoài dự kiến. | Tắt external fetch hoặc dùng fetch service có policy riêng. |
| Dùng regex để sanitize HTML | Bỏ sót cấu trúc, entity, namespace hoặc parser recovery. | Parse thành cây và áp dụng allowlist bằng thư viện phù hợp. |
| Tin mọi kết quả parse là an toàn | Dữ liệu hợp grammar vẫn có thể vi phạm policy hoặc nghiệp vụ. | Validation, authorization và sanitization theo trách nhiệm riêng. |
| Dùng HTML đã sanitize trong mọi output context | Injection khi chuyển sang JavaScript, URL, CSS hoặc shell. | Kiểu dữ liệu theo context và encoding tại sink. |
| Serialize toàn bộ entity hoặc object runtime | Lộ secret, field nội bộ và relationship ngoài ý muốn. | DTO allowlist, serializer chuẩn và schema version. |
| Worker dùng chung filesystem hoặc credential | Cross-tenant access và khó xác định phạm vi sự cố. | Vùng tạm/job reference riêng và service identity riêng. |
| Retry vô hạn khi parser crash | Cạn worker, CPU, queue và storage. | Retry budget, timeout, dead-letter handling và alert. |

## 11. Checklist triển khai

- [ ] Parser, sanitizer và serializer có interface, schema và trách nhiệm tách biệt.
- [ ] Input phức tạp được xử lý bằng worker có identity tối thiểu và sandbox phù hợp.
- [ ] Worker không có secret, host filesystem hoặc network egress ngoài nhu cầu đã duyệt.
- [ ] CPU, memory, disk, process, file size, expansion ratio, depth và timeout có giới hạn.
- [ ] Parser tắt external entity/resource loading khi không cần.
- [ ] Sanitizer dùng parser cấu trúc và allowlist tag, attribute, namespace, URL scheme.
- [ ] Kết quả sanitizer được gắn policy/version và chỉ dùng trong output context đã định nghĩa.
- [ ] Serializer dùng thư viện chuẩn, DTO allowlist và schema version; không nối chuỗi thủ công.
- [ ] Object reference, queue message và kết quả worker được kiểm tra quyền, tenant và schema.
- [ ] Retry, cancel, crash, cleanup, retention và xóa dữ liệu có quy trình rõ.
- [ ] Log, metric, trace và error response không làm lộ payload, secret hoặc đường dẫn nội bộ.
- [ ] Có test cho parser abuse, sandbox boundary, sanitizer bypass, serializer context và lifecycle.

Parser, sanitizer và serializer là ba thành phần có nhiệm vụ khác nhau và phải được kiểm soát theo rủi ro riêng. Cô lập parser xử lý input phức tạp khỏi quyền của ứng dụng; cô lập sanitizer bằng policy và kiểu dữ liệu rõ ràng; cô lập serializer bằng DTO allowlist và output context cụ thể. Khi các ranh giới này được thực thi bằng quyền tối thiểu, giới hạn tài nguyên, hợp đồng versioned và test phù hợp, một lỗi trong một bước khó lan thành truy cập trái phép hoặc rò rỉ dữ liệu trên toàn ứng dụng.

# Data entry point

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích data entry point và phân biệt điểm vào dữ liệu với điểm truy cập ứng dụng hoặc điểm thoát dữ liệu.
- Kiểm kê nguồn dữ liệu, giao thức, interface, parser, adapter và thành phần tiếp nhận dữ liệu.
- Xác định trust boundary, nguồn gốc dữ liệu, danh tính producer và mức độ tin cậy của từng input.
- Mô hình hóa luồng dữ liệu từ điểm vào qua validation, xử lý, lưu trữ và downstream consumer.
- Thiết kế validation theo schema, type, range, business rule và context.
- Phân biệt validation, canonicalization, encoding, sanitization và output encoding.
- Kiểm soát injection, parser abuse, deserialization, SSRF, path traversal và resource exhaustion tại các điểm vào phù hợp.
- Áp dụng authentication, authorization, tenant isolation và provenance cho API, file, message, event, stream và import.
- Giới hạn kích thước, tốc độ, độ sâu, thời gian xử lý và tài nguyên của input.
- Kiểm thử data entry point theo trust boundary và theo dõi thay đổi của nguồn dữ liệu.

## 1. Data entry point là gì?

**Data entry point** là vị trí hoặc giao diện nơi dữ liệu từ một nguồn bên ngoài một trust boundary đi vào hệ thống hoặc một thành phần xử lý. Điểm vào có thể là HTTP API, form, file upload, message queue, event stream, webhook, database import, command-line interface, socket, RPC, device gateway hoặc luồng dữ liệu từ đối tác.

Một điểm vào không nhất thiết nằm ở Internet. Dữ liệu từ một service nội bộ, batch job, admin console hoặc hệ thống vendor vẫn có thể không đáng tin đối với consumer nhận nó. Một hệ thống có thể xác thực producer nhưng payload vẫn sai schema, lỗi logic, chứa dữ liệu độc hại hoặc vượt quá giới hạn tài nguyên.

Data entry point là phần mở đầu của data flow. Để đánh giá an toàn, cần biết dữ liệu đến từ đâu, ai kiểm soát nó, đi qua parser nào, được xác thực và kiểm tra ở đâu, sau đó được chuyển tới thành phần nào và với quyền gì.

### 1.1. Entry point khác với endpoint

Endpoint thường mô tả một địa chỉ hoặc giao diện có thể được gọi. Data entry point nhấn mạnh nơi dữ liệu đi vào và ranh giới tin cậy mà dữ liệu vượt qua. Một endpoint có thể nhận nhiều loại input qua body, header, query, cookie, multipart upload và metadata. Một file import có thể đi qua object storage và worker mà không có HTTP endpoint xử lý nội dung trực tiếp.

### 1.2. Vì sao điểm vào cần được inventory?

Nếu không có inventory, tổ chức dễ bỏ sót input từ webhook, queue, file import, integration partner, scheduled job hoặc đường quản trị. Các điểm vào ít được dùng hoặc không public vẫn có thể xử lý dữ liệu quan trọng. Inventory giúp xác định nơi cần validation, authentication, authorization, resource limit, logging và kiểm thử.

### 1.3. Data entry point trong attack surface

Mọi dữ liệu vượt qua trust boundary đều có thể mang theo giả định sai, nội dung bất thường hoặc ý đồ độc hại. Điểm vào tạo cơ hội cho attacker tác động parser, business logic, storage, downstream service hoặc resource consumption. Vì vậy cần xem entry point cùng data flow và trust boundary thay vì chỉ xem danh sách URL.

## 2. Phân loại data entry point

Các nhóm điểm vào có đặc tính và rủi ro khác nhau.

| Nhóm | Ví dụ | Rủi ro thường gặp |
|---|---|---|
| Web/API | HTTP body, query, header, cookie | Injection, auth bypass, resource exhaustion |
| Browser form | Form, rich text, search, filter | CSRF, validation bypass, stored XSS |
| File ingress | Upload, import, archive, document | Parser exploit, path traversal, archive bomb |
| Messaging | Queue, topic, dead-letter redrive | Spoofed producer, poison message, replay |
| Event/webhook | Partner callback, cloud event | Signature bypass, replay, forged event |
| Stream | Kafka, telemetry, log stream | Schema drift, unbounded payload, offset abuse |
| RPC/service | gRPC, internal API, socket | Confused deputy, trust assumption |
| Data import | ETL, CSV, database dump | Tenant mix-up, unsafe transformation |
| Device/edge | Sensor, gateway, firmware interface | Fake device, malformed telemetry |
| CLI/admin | Command, job parameter, operator input | Privilege misuse, command injection |
| Third-party feed | Vendor data, threat feed, external API | Source compromise, stale or malformed data |

### 2.1. Public, partner, internal và privileged input

- Public input đến từ người dùng hoặc hệ thống bất kỳ qua giao diện công khai.
- Partner input đến từ tổ chức khác, thường có hợp đồng hoặc credential nhưng vẫn cần xác minh payload.
- Internal input đến từ workload trong cùng tổ chức; mức tin cậy phụ thuộc identity, isolation và compromise risk.
- Privileged input đến từ operator hoặc control plane; dữ liệu có thể tác động trực tiếp tới quyền, cấu hình và hệ thống.

Không gán mức tin cậy chỉ dựa trên vị trí mạng. Một workload nội bộ bị compromise có thể gửi payload độc hại như một nguồn bên ngoài.

### 2.2. Đồng bộ và bất đồng bộ

Input đồng bộ thường được xử lý trong request-response cycle. Input bất đồng bộ được lưu vào queue, stream hoặc job store rồi xử lý sau. Với luồng bất đồng bộ, cần giữ lại provenance, schema version, tenant context và correlation ID để worker có thể xác minh khi thực thi.

## 3. Inventory và mô tả điểm vào

Inventory phải bao phủ cả interface và đường dữ liệu phía sau.

### 3.1. Trường thông tin tối thiểu

Với mỗi entry point, ghi:

- Tên, owner và mục đích nghiệp vụ.
- Protocol, endpoint, method hoặc event type.
- Producer/source system và danh tính liên quan.
- Public, partner, internal hay privileged exposure.
- Data classification và tenant scope.
- Format, schema, content type và version.
- Parser, decoder, deserializer hoặc adapter.
- Authentication, signature và authorization.
- Validation, canonicalization và resource limit.
- Downstream consumer, storage và external destination.
- Logging, monitoring, retention và incident owner.
- Ngày kiểm tra gần nhất và thay đổi liên quan.

### 3.2. Tìm điểm vào không hiển nhiên

Ngoài route được khai báo trong API spec, kiểm kê:

- Framework route và resolver tự sinh.
- Webhook và callback URL.
- Queue consumer và subscription.
- Object storage notification.
- Scheduled import và batch trigger.
- Admin/debug endpoint.
- File watcher và shared folder.
- Database staging table và replication feed.
- Plugin, extension và custom protocol.
- Agent, sidecar và device gateway.

### 3.3. Runtime discovery

Đối chiếu source inventory với cấu hình runtime, API gateway, broker subscription, load balancer và deployment manifest. Endpoint có thể được bật bởi feature flag hoặc cấu hình môi trường. Không coi việc không tìm thấy trong source search là bằng chứng route không tồn tại.

### 3.4. Owner và lifecycle

Mỗi điểm vào cần owner có trách nhiệm cập nhật khi thêm producer, đổi schema, mở network access hoặc thay consumer. Điểm vào đã ngừng sử dụng cần được disable và xác minh không còn subscription, credential hoặc route thay thế.

## 4. Trust boundary và nguồn gốc dữ liệu

Trust boundary là ranh giới nơi giả định về danh tính, quyền kiểm soát hoặc tính toàn vẹn của dữ liệu thay đổi.

### 4.1. Xác định nguồn và producer

Với mỗi input, xác định:

- Ai tạo dữ liệu?
- Ai có thể sửa hoặc phát lại?
- Producer được xác thực bằng cách nào?
- Có chữ ký, MAC hoặc mTLS không?
- Metadata nào do broker/gateway tạo, metadata nào do producer tự khai?
- Dữ liệu đi qua proxy, transform hoặc integration nào?
- Có thể bị thay đổi giữa nguồn và consumer không?

### 4.2. Provenance

Provenance là thông tin giúp truy vết nguồn gốc và quá trình biến đổi dữ liệu. Tùy luồng, có thể ghi producer identity, source resource, event ID, timestamp, signature reference, schema version, transformation version và correlation ID.

Không coi field source hoặc tenant do payload tự khai là provenance đáng tin. Cần liên kết với identity hoặc context do thành phần tin cậy tạo ra.

### 4.3. Trust không tự động truyền theo luồng

Dữ liệu đã được xác thực ở gateway không có nghĩa mọi field trong payload đều đúng. Dữ liệu được đọc từ database nội bộ cũng có thể có nguồn gốc không tin cậy vì ban đầu do user nhập. Khi dữ liệu được lưu, chuyển tiếp hoặc xử lý lại, cần giữ thông tin nguồn và không bỏ qua validation chỉ vì nó đã đi qua một service.

### 4.4. Trust boundary map

~~~text
External producer
      |
      v
Gateway / Broker / Upload service
      |
      v
Ingress validation + identity check
      |
      v
Internal processing service
      |
      v
Database / Object storage
      |
      v
Downstream consumer / Partner
~~~

Mỗi mũi tên cần xác định protocol, principal, data classification, integrity control và điểm kiểm tra.

## 5. Data flow và taint tracking

Data flow mô tả dữ liệu đi từ source qua các bước xử lý tới sink. Taint tracking là cách theo dõi dữ liệu có nguồn không tin cậy để bảo đảm nó được kiểm tra hoặc xử lý an toàn trước khi tới thao tác nhạy cảm.

### 5.1. Source, transform và sink

- **Source:** API request, file, message, event, device hoặc vendor feed.
- **Transform:** decode, parse, normalize, validate, map, enrich, filter hoặc serialize.
- **Sink:** database query, file path, shell, template, network request, log, message publish hoặc response.

### 5.2. Ví dụ data flow

~~~text
HTTP request
    |
    v
JSON parser
    |
    v
Schema validation
    |
    v
Business authorization
    |
    v
Domain service
    |
    +----> Parameterized database query
    |
    +----> Outbound message
    |
    +----> Audit event
~~~

Nếu input được kiểm tra schema nhưng sau đó được nối vào SQL, shell hoặc URL không an toàn, luồng vẫn có thể có lỗ hổng. Kiểm tra cần theo dữ liệu tới sink, không chỉ dừng ở ingress.

### 5.3. Taint propagation

Khi dữ liệu được ghép, decode, map hoặc lưu vào field khác, nguồn không tin cậy có thể vẫn còn liên quan. Không đánh dấu dữ liệu là trusted chỉ vì đã qua một hàm sanitize chung. Mỗi sink cần loại kiểm soát phù hợp với ngữ cảnh.

### 5.4. Data lineage

Với luồng quan trọng, ghi nhận nguồn, transformation, thời điểm, consumer và destination. Lineage hỗ trợ điều tra dữ liệu sai, phát hiện nguồn bị compromise và xác định bản sao bị ảnh hưởng.

## 6. Authentication, integrity và authorization tại điểm vào

Validation dữ liệu không thay thế việc xác minh ai gửi dữ liệu và họ có quyền gửi dữ liệu đó hay không.

### 6.1. Authentication producer

- User-facing API xác thực user hoặc client.
- Webhook xác minh signature hoặc secret theo giao thức.
- Service-to-service dùng workload identity hoặc mTLS.
- Message broker xác thực producer principal và ACL.
- Device ingress xác minh device identity, certificate hoặc credential.
- File import xác minh người tải lên và quyền với import job.

### 6.2. Integrity và replay protection

Với webhook hoặc event có chữ ký, xác minh signature trên nội dung canonical theo protocol. Dùng timestamp, nonce hoặc event ID để giới hạn replay khi hệ thống hỗ trợ. Bảo vệ secret ký và rotation. Không tự tạo scheme ký ad hoc nếu có chuẩn hoặc cơ chế của nền tảng.

### 6.3. Authorization

Kiểm tra caller có quyền gửi loại dữ liệu, thao tác trên resource và tenant tương ứng không. Một client được phép gọi API không nhất thiết được phép import dữ liệu cho mọi tenant hoặc tạo event quản trị.

### 6.4. Validate lại ở consumer

Gateway hoặc producer có thể làm bước kiểm tra đầu tiên, nhưng consumer vẫn cần xác minh contract và context phù hợp. Message có thể được publish bởi service khác, redrive hoặc sửa đổi trong pipeline. Không dựa vào một lớp duy nhất.

## 7. Schema validation và contract

Schema xác định cấu trúc dữ liệu được chấp nhận. Contract rõ giúp producer và consumer thống nhất type, field, version và semantics.

### 7.1. Validate cấu trúc

- Required/optional field.
- Data type và format.
- Enum và allowed value.
- String length và numeric range.
- Array/object size và nesting depth.
- Date/time, timezone và precision.
- Encoding và character set.
- Unknown field policy.

### 7.2. Strict hay tolerant parsing?

Strict validation giảm khả năng field không mong muốn được xử lý âm thầm. Tuy nhiên, hệ thống tích hợp có thể cần tolerant parsing cho field mở rộng. Cần quy định rõ field nào được phép mở rộng, field nào phải reject và cách xử lý version không hỗ trợ.

### 7.3. Schema registry

Với event/message, schema registry giúp quản lý version và compatibility. Kiểm tra compatibility theo hướng backward/forward/full tùy mô hình deployment. Không chỉ xác minh payload parse được; cần xác minh ý nghĩa nghiệp vụ không đổi ngoài dự kiến.

### 7.4. Contract test

Producer và consumer nên có contract test cho field, version, required semantics và error behavior. Khi schema thay đổi, xác định tất cả consumer bị ảnh hưởng trước khi rollout.

## 8. Canonicalization, encoding và validation order

Nhiều lỗi phát sinh khi các thành phần diễn giải cùng một input theo cách khác nhau.

### 8.1. Phân biệt khái niệm

- **Validation:** xác định dữ liệu có đáp ứng yêu cầu về cấu trúc và nghiệp vụ không.
- **Canonicalization:** chuyển dữ liệu về biểu diễn chuẩn để so sánh hoặc xử lý nhất quán.
- **Encoding:** biểu diễn dữ liệu an toàn trong một context hoặc protocol cụ thể.
- **Sanitization:** loại bỏ hoặc biến đổi nội dung theo policy cụ thể; không phải giải pháp chung cho mọi sink.
- **Output encoding:** mã hóa dữ liệu khi xuất vào HTML, JavaScript, URL, SQL hoặc context khác theo đúng quy tắc.

### 8.2. Thứ tự xử lý

Một flow thường gồm nhận bytes, giới hạn kích thước, xác minh transport/authentication, decode theo một charset đã xác định, parse theo format, canonicalize, validate schema/business rule, authorize resource và xử lý. Thứ tự thực tế phụ thuộc protocol; không canonicalize bằng cách làm mất thông tin cần cho chữ ký trước khi xác minh signature.

### 8.3. Double decoding

Tránh decode cùng dữ liệu nhiều lần ở gateway, framework và handler. Double decoding có thể khiến filter nhìn thấy một giá trị nhưng downstream diễn giải thành giá trị khác. Thống nhất nơi decode và dùng biểu diễn canonical.

### 8.4. Unicode và normalization

Với identifier, username, filename và key, quy định normalization, case sensitivity và ký tự được chấp nhận. Tránh hai chuỗi nhìn giống nhau nhưng được hệ thống coi là khác hoặc ngược lại. Không áp dụng normalization mù quáng cho dữ liệu nhị phân hoặc nội dung mà byte sequence có ý nghĩa.

## 9. Input validation theo ngữ cảnh nghiệp vụ

Schema hợp lệ chưa đủ để dữ liệu có ý nghĩa và được phép trong nghiệp vụ.

### 9.1. Syntactic validation

Kiểm tra format, type, range, encoding, length và cấu trúc. Ví dụ email đúng format, timestamp parse được hoặc số lượng nằm trong giới hạn.

### 9.2. Semantic validation

Kiểm tra quan hệ và ý nghĩa: ngày kết thúc không trước ngày bắt đầu, currency được hỗ trợ, trạng thái transition hợp lệ, account đang hoạt động hoặc resource thuộc đúng tenant.

### 9.3. Server-side validation

Không dựa vào validation của browser hoặc client vì request có thể được tạo trực tiếp. Server phải áp dụng rule trước khi thay đổi trạng thái hoặc gọi downstream.

### 9.4. Allowlist và denylist

Ưu tiên allowlist cho enum, file type, operation, field và identifier khi miền giá trị có thể xác định. Denylist có thể hữu ích như lớp bổ sung nhưng khó bao phủ mọi biến thể encoding hoặc payload.

### 9.5. Validation theo sink

Dữ liệu dùng cho SQL cần parameterized query; dữ liệu hiển thị HTML cần output encoding; dữ liệu dùng làm file path cần path containment; dữ liệu dùng làm URL cần kiểm soát scheme/host và network destination. Một chuỗi hợp lệ ở domain không tự động an toàn trong mọi context.

## 10. Giới hạn kích thước và tiêu thụ tài nguyên

Một input hợp lệ về cú pháp vẫn có thể làm cạn CPU, memory, disk, connection hoặc worker.

### 10.1. Giới hạn đầu vào

- Request body và header size.
- File size, số file và tổng dung lượng upload.
- Array length, object depth và field count.
- Message size và batch size.
- Parse time và execution timeout.
- Số request, event hoặc record mỗi đơn vị thời gian.
- Số connection và concurrent job.
- Tổng dung lượng decompressed và temporary storage.

### 10.2. Compression và archive

Giới hạn cả compressed size và decompressed size. Kiểm tra số entry, nested archive, compression ratio, path và tổng kích thước sau giải nén. Không tin metadata size do client khai báo.

### 10.3. Pagination và streaming

Với API trả hoặc nhận tập dữ liệu lớn, dùng pagination, streaming và backpressure. Giới hạn page size và cursor lifetime. Streaming không có nghĩa là không cần limit; cần kiểm soát tổng thời gian, bytes và số record.

### 10.4. Resource budget theo principal

Rate limit và quota nên xét principal, tenant, endpoint và operation. Một client hợp lệ vẫn có thể vô tình hoặc cố ý tạo workload vượt capacity.

## 11. API và browser data entry point

API thường nhận dữ liệu qua nhiều thành phần của request.

### 11.1. Nguồn input trong HTTP

- Path parameter.
- Query parameter.
- Header.
- Cookie.
- Request body.
- Multipart field và uploaded file.
- Content type, transfer metadata và protocol framing.

Mỗi thành phần cần contract và giới hạn riêng. Không giả định chỉ body là input.

### 11.2. Parser và content type

Chỉ chấp nhận content type được hỗ trợ. Không để parser tự đoán format tùy tiện khi request có thể được diễn giải theo nhiều cách. Kiểm tra content type thực tế, encoding và body size trước parse.

### 11.3. Duplicate parameter và ambiguity

Một request có thể chứa parameter trùng hoặc cùng giá trị xuất hiện ở query, header và body. Xác định precedence rõ hoặc từ chối trường hợp mơ hồ. Gateway và backend phải diễn giải giống nhau.

### 11.4. Browser input

Form, rich text, search và filter đều là nguồn không tin cậy. CSRF bảo vệ request dựa trên session cookie; authorization vẫn cần kiểm tra server-side. Khi hiển thị lại nội dung, dùng output encoding phù hợp với HTML context.

## 12. File upload và document ingress

File upload đưa một chuỗi byte do nguồn ngoài kiểm soát vào parser, storage hoặc worker.

### 12.1. Kiểm tra file

- Giới hạn size và số lượng.
- Kiểm tra signature/magic bytes kết hợp MIME và extension.
- Không tin filename hoặc content type do client gửi.
- Giới hạn số entry và kích thước sau giải nén.
- Kiểm tra path trong archive.
- Quét malware khi phù hợp.
- Parse trong worker cô lập.
- Không thực thi macro, script hoặc active content ngoài policy.

### 12.2. Filename và storage path

Tạo storage key phía server. Loại bỏ path separator, control character và ký tự không được phép theo policy. Đảm bảo resolved path nằm trong thư mục đích. Không nối trực tiếp filename từ client vào filesystem path.

### 12.3. Quarantine và promotion

File mới upload có thể được lưu ở vùng quarantine/private. Chỉ chuyển sang vùng được consumer tin cậy sau khi validation, scanning và authorization hoàn tất. Ghi file ID, hash, uploader và trạng thái kiểm tra.

### 12.4. Parser isolation

Document, image, archive và media parser có thể có lỗ hổng. Chạy parser với quyền tối thiểu, filesystem tạm, network egress hạn chế, memory/CPU limit và timeout. Không để parser truy cập secret hoặc control plane không cần thiết.

## 13. Message, event và webhook ingress

Message broker và webhook thường tạo cảm giác tin cậy vì producer có thể là hệ thống nội bộ hoặc đối tác đã tích hợp.

### 13.1. Message contract

Xác minh event type, schema version, producer identity, tenant context và message ID. Giới hạn payload size, nesting và số lần delivery. Không deserialize type tùy ý.

### 13.2. Webhook verification

Xác minh chữ ký theo hướng dẫn của provider, dùng raw body hoặc canonical representation đúng với giao thức. So sánh signature theo cách constant-time nếu áp dụng shared secret. Kiểm tra timestamp/event ID để hạn chế replay và lưu trạng thái xử lý idempotent.

### 13.3. Replay và duplicate

Message có thể được giao lại do retry, timeout hoặc redrive. Dùng event ID/idempotency key và trạng thái xử lý bền vững. Không giả định delivery exactly-once bao phủ side effect ở database hoặc external API.

### 13.4. Consumer validation

Consumer xác minh lại schema và quyền với resource. Không tin metadata tenant, role hoặc source chỉ vì nó nằm trong message. Nếu message được phát lại sau thời gian dài, kiểm tra event còn hợp lệ theo trạng thái hiện tại không.

## 14. Import, ETL và data migration ingress

Data import thường có lượng dữ liệu lớn và nhiều bước biến đổi.

### 14.1. Import boundary

Xác định người yêu cầu, nguồn file/database, target, tenant, mapping và transformation. Approval cần gắn với dataset, target và thời hạn cụ thể.

### 14.2. Staging

Dùng staging area tách biệt để parse, validate, deduplicate và đối soát trước khi ghi dữ liệu chính. Hạn chế quyền đọc staging vì nó có thể chứa dữ liệu đầy đủ chưa được lọc.

### 14.3. Transformation

Kiểm tra type conversion, timezone, encoding, precision, null handling, default và mapping. Không dùng expression hoặc script do người gửi file cung cấp nếu không có sandbox và policy.

### 14.4. Atomicity và partial failure

Xác định transaction boundary, checkpoint và cách resume. Với import lớn, lưu kết quả từng record/batch và dùng idempotency. Không báo thành công toàn bộ nếu chỉ một phần được ghi.

### 14.5. Data reconciliation

So sánh count, key, aggregate và business invariant trước/sau import. Không log toàn bộ row nhạy cảm để làm bằng chứng; dùng checksum, count và sample đã được kiểm soát.

## 15. Injection và parser attack tại điểm vào

Nhiều lỗ hổng bắt đầu khi input được đưa vào parser hoặc interpreter theo ngữ cảnh không an toàn.

### 15.1. SQL và NoSQL injection

Dùng parameterized query cho value. Identifier động như table, column hoặc sort key cần allowlist. Với NoSQL, kiểm tra operator và cấu trúc query; không để user gửi object có thể trở thành query operator ngoài contract.

### 15.2. Command injection

Không nối input vào shell command. Ưu tiên API hoặc executable cố định với argument array và allowlist. Nếu một operation yêu cầu command execution, dùng template phía server, identity riêng và sandbox.

### 15.3. Path traversal

Canonicalize path, giới hạn trong root directory và dùng storage key do server tạo. Kiểm tra symlink và race condition nếu filesystem có thể bị thay đổi đồng thời.

### 15.4. SSRF

Nếu input chứa URL hoặc host cần fetch, kiểm soát scheme, hostname, port, redirect và DNS resolution. Chặn loopback, link-local, metadata endpoint và private range không được phép theo kiến trúc. Áp dụng egress policy ở network layer; chỉ regex URL không đủ.

### 15.5. Unsafe deserialization

Tránh deserialize object/type tùy ý từ input không tin cậy. Ưu tiên format dữ liệu đơn giản, schema rõ và type allowlist. Cập nhật parser/library và giới hạn object graph, depth, reference count cùng thời gian xử lý.

### 15.6. Parser differential

Hai thành phần có thể parse cùng input khác nhau. Ví dụ gateway, WAF và backend xử lý duplicate header, content length, transfer encoding hoặc URL normalization không giống nhau. Chuẩn hóa protocol ở một điểm tin cậy và kiểm thử behavior xuyên suốt proxy tới application.

## 16. Data classification và minimization

Điểm vào cần biết dữ liệu nào được phép nhận và dữ liệu đó nhạy cảm tới đâu.

### 16.1. Phân loại

Xác định input có chứa public, internal, confidential, regulated, personal data, credential hoặc security telemetry. Phân loại ảnh hưởng encryption, retention, masking, access control và logging.

### 16.2. Data minimization

Chỉ nhận field cần thiết cho mục đích nghiệp vụ. Tránh thu thập credential, full identity document hoặc dữ liệu cá nhân không cần. Không yêu cầu client gửi lại dữ liệu đã có thể lấy từ nguồn đáng tin và được authorize.

### 16.3. Secret và token

Không nhận secret qua URL/query string. Tránh ghi token hoặc password vào log, trace và error. Dùng secret manager và cơ chế rotation. Nếu endpoint cần nhận credential, giới hạn scope, thời gian và người có quyền đọc.

### 16.4. Retention

Đặt retention cho raw upload, staging record, failed message, rejected input và parser output. Dữ liệu bị từ chối vẫn có thể chứa PII hoặc payload độc hại; không lưu vô thời hạn chỉ để debug.

## 17. Error handling và rejected input

Hệ thống cần từ chối input không hợp lệ một cách an toàn và có thể vận hành.

### 17.1. Error response

- Trả mã lỗi ổn định và thông điệp đủ rõ cho client hợp lệ.
- Không trả stack trace, file path nội bộ, secret hoặc raw parser detail.
- Không tiết lộ resource mà caller không được phép biết.
- Cung cấp correlation ID để support tra cứu.
- Giới hạn kích thước error response.

### 17.2. Rejected input handling

Phân loại lỗi schema, authentication, authorization, policy, parser, quota và dependency. Với message, có thể dùng retry hoặc DLQ theo loại lỗi. Không retry vô hạn lỗi permanent hoặc payload độc hại.

### 17.3. Evidence và quarantine

Giữ hash, source, event ID, thời điểm và failure category. Nếu cần giữ payload để điều tra, lưu ở vùng quarantine có quyền hạn chế, encryption và retention. Không render payload không tin cậy trong dashboard mà không escape.

### 17.4. Fail closed và availability

Nếu validation policy hoặc authorization dependency không khả dụng, không tự động chấp nhận dữ liệu nhạy cảm. Có thể queue vào trạng thái pending/quarantine nếu nghiệp vụ cho phép, nhưng phải giới hạn tài nguyên và tránh thực thi trước khi kiểm tra hoàn tất.

## 18. Monitoring, audit và data lineage

### 18.1. Sự kiện cần ghi

- Entry point ID, protocol và source system.
- Producer principal đã xác minh.
- Event/request/file ID và correlation ID.
- Schema/version và validation outcome.
- Data classification và tenant context đã xác minh.
- Parser/transform version.
- Số bytes, record count và processing duration.
- Rejection category, retry và quarantine status.
- Downstream destination và job/consumer identity.

Không ghi raw payload, credential hoặc dữ liệu cá nhân đầy đủ nếu không cần.

### 18.2. Dấu hiệu cần cảnh báo

- Input size hoặc request rate tăng đột biến.
- Nhiều payload sai schema từ một producer.
- Signature failure hoặc replay event.
- Parser timeout, crash hoặc memory spike.
- Nhiều file archive có tỷ lệ giải nén bất thường.
- Input tới tenant/resource ngoài scope.
- Unknown event type hoặc schema version mới.
- Webhook hoặc producer identity thay đổi bất thường.
- Queue backlog và rejected message tăng.
- Data flow tới destination chưa được inventory.

### 18.3. Correlation và lineage

Liên kết request/event/file ID với validation, job, storage write và downstream action. Điều này cho phép điều tra từ source tới sink mà không cần lưu toàn bộ nội dung nhạy cảm.

### 18.4. Audit access tới raw input

Việc operator xem hoặc export raw payload cũng là một hành động nhạy cảm. Ghi actor, purpose, scope, time và destination; redaction theo data classification.

## 19. Kiểm thử data entry point có phạm vi

Kiểm thử cần xác định interface, source, protocol, consumer, environment, tenant và giới hạn tải. Dùng payload thử nghiệm; không gửi dữ liệu thật của người khác, không tạo tải phá hoại và không khai thác hệ thống ngoài phạm vi được phê duyệt.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Inventory | Route, webhook hoặc queue consumer mới | Có owner, schema và trust classification |
| Authentication | Request không có identity hợp lệ | Bị từ chối |
| Integrity | Webhook signature sai hoặc timestamp cũ | Bị từ chối/quarantine |
| Replay | Event ID đã xử lý được gửi lại | Không lặp side effect |
| Schema | Thiếu field, sai type hoặc version | Reject theo contract |
| Canonicalization | Duplicate parameter/encoding khác nhau | Không có parser differential |
| Size | Body/file/message vượt limit | Bị giới hạn trước khi tốn tài nguyên lớn |
| Depth | JSON/XML/archive nesting quá sâu | Parser dừng an toàn |
| File | MIME/extension không khớp magic bytes | Bị quarantine hoặc từ chối |
| Archive | Path traversal hoặc decompression ratio cao | Không ghi ra ngoài vùng cho phép |
| Injection | Input đi tới SQL/NoSQL/shell/template | Sink dùng cơ chế an toàn theo context |
| SSRF | URL trỏ tới destination không được phép | Egress policy chặn |
| Deserialization | Type hoặc object graph không được hỗ trợ | Bị từ chối |
| Tenant | Tenant ID trong payload khác identity scope | Không truy cập chéo tenant |
| Message | Producer không có ACL publish | Broker từ chối |
| Consumer | Payload cũ được redrive | Schema và business state được kiểm tra lại |
| Import | Partial failure hoặc retry | Có checkpoint và reconciliation |
| Logging | Payload chứa token/PII giả | Log redacted |
| Availability | Request/event burst trong giới hạn thử nghiệm | Rate limit/backpressure hoạt động |
| Lineage | Theo dõi source tới sink | Có correlation và provenance đủ dùng |
| Error | Parser/validator lỗi | Không lộ stack trace hoặc secret |

### 19.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm API, webhook, queue, file import hoặc device interface.
- Thêm producer, partner hoặc consumer.
- Thay protocol, gateway, proxy hoặc parser.
- Thay schema, encoding, serialization hoặc canonicalization.
- Thay validation rule, authorization hoặc tenant model.
- Thay file storage, staging, ETL hoặc transformation.
- Thay size/rate/time/resource limit.
- Thay retry, DLQ, replay hoặc idempotency.
- Thay data classification, retention hoặc logging.
- Thay downstream destination hoặc network egress policy.

Mỗi finding cần gắn entry point, source principal, data type, trust boundary, consumer/sink, policy, evidence và kết quả retest.

## 20. Ví dụ: file import từ đối tác

Một đối tác gửi file CSV chứa thông tin đơn hàng qua một upload endpoint. File được lưu vào object storage, sau đó worker đọc và cập nhật dữ liệu vào hệ thống đơn hàng.

### 20.1. Thiết kế có rủi ro

- Endpoint chỉ kiểm tra người dùng đã đăng nhập.
- Tenant ID lấy trực tiếp từ CSV.
- Filename của đối tác được nối vào storage path.
- File được parse ngay trong web process.
- Không giới hạn row count hoặc file size.
- Worker tin metadata do file khai báo.
- CSV field được nối vào câu SQL động.
- Log lưu toàn bộ row khi có lỗi.
- Retry có thể tạo đơn hàng trùng.

Các vấn đề này có thể dẫn tới cross-tenant import, path traversal, parser exhaustion, injection, lộ dữ liệu và duplicate side effect.

### 20.2. Thiết kế an toàn hơn

1. Xác thực partner identity bằng credential hoặc workload identity phù hợp.
2. Xác minh partner được phép import cho tenant nào.
3. Kiểm tra request size, file size và content contract.
4. Tạo server-side file ID và storage key; không dùng filename làm path.
5. Lưu file ở vùng private/quarantine.
6. Worker cô lập kiểm tra encoding, CSV schema, row count và field range.
7. Xác định tenant từ partner mapping đã xác minh; không tin tenant trong file.
8. Dùng parameterized query và business validation.
9. Ghi trạng thái từng row và idempotency key.
10. Đối soát count, lỗi và kết quả trước khi đánh dấu hoàn tất.
11. Log source, file hash, partner, tenant, job ID và outcome; không log raw row.
12. Xóa file tạm theo retention và lưu evidence cần thiết.

### 20.3. Data flow tham khảo

~~~text
Partner system
      |
      v
Authenticated upload endpoint
      |
      v
Partner-to-tenant authorization
      |
      v
Size + format checks
      |
      v
Private quarantine storage
      |
      v
Isolated parser / schema validation
      |
      v
Business validation + tenant mapping
      |
      v
Parameterized data write
      |
      v
Reconciliation + audit + report
~~~

### 20.4. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Source | Partner identity, signature và ownership |
| Ingress | TLS, authentication, authorization và size limit |
| Storage | Private quarantine, server-generated key, encryption |
| Parser | Isolation, timeout, depth và file validation |
| Business | Tenant mapping, schema và state validation |
| Sink | Parameterized query, idempotency và transaction |
| Operations | Audit, lineage, reconciliation và retention |

## 21. Sai lầm thường gặp

- **Chỉ inventory public HTTP route:** bỏ sót queue, webhook, import, scheduler và device ingress.
- **Tin dữ liệu nội bộ:** internal producer vẫn có thể bị compromise hoặc gửi payload sai.
- **Coi authentication là validation:** xác minh người gửi không chứng minh nội dung đúng.
- **Coi schema hợp lệ là dữ liệu hợp lệ:** cần kiểm tra business rule và resource ownership.
- **Validate ở gateway rồi bỏ qua consumer:** message có thể được replay hoặc đi qua đường khác.
- **Decode nhiều lần:** tạo khác biệt giữa filter và parser.
- **Dùng một sanitizer cho mọi sink:** SQL, HTML, shell, path và URL cần kiểm soát riêng.
- **Tin filename/MIME từ client:** metadata không chứng minh file type hoặc path an toàn.
- **Chỉ giới hạn compressed size:** file giải nén có thể tiêu tốn tài nguyên rất lớn.
- **Deserialize type tùy ý:** mở đường tới parser abuse hoặc unsafe deserialization.
- **Tin tenant ID trong payload:** có thể dẫn tới cross-tenant access.
- **Không giữ provenance:** khó xác định nguồn và phạm vi khi dữ liệu sai.
- **Log raw input:** có thể tạo bản sao PII, credential hoặc payload độc hại.
- **Retry mọi lỗi:** lỗi permanent có thể gây retry storm.
- **Không kiểm tra sink:** input đã validate vẫn có thể gây injection khi sử dụng sai context.
- **Không theo dõi runtime route:** endpoint được bật bởi cấu hình có thể bị bỏ sót trong source inventory.

## 22. Checklist rà soát Data entry point

- [ ] Tất cả API, form, file, message, event, webhook, stream, RPC, CLI, device và import ingress được inventory.
- [ ] Mỗi điểm vào có owner, purpose, protocol, source và consumer.
- [ ] Trust boundary và data classification được ghi rõ.
- [ ] Producer identity và provenance được xác minh; metadata tự khai không được coi là trust anchor.
- [ ] Authentication, signature, ACL và replay protection phù hợp với loại ingress.
- [ ] Authorization kiểm tra action, resource, tenant và environment.
- [ ] Schema/type/range/format và business rule được validate phía server.
- [ ] Canonicalization và decoding có thứ tự rõ; không double decode.
- [ ] Parser chỉ chấp nhận format được hỗ trợ và có version policy.
- [ ] Body, header, file, message, nesting, record count và processing time có giới hạn.
- [ ] Compression/archive có limit cho decompressed size, entry count và path.
- [ ] File upload dùng server-generated storage key, quarantine và parser isolation.
- [ ] Message/event có event ID, schema version, idempotency và consumer validation.
- [ ] Input không được ghép trực tiếp vào SQL, NoSQL, shell, template, path hoặc URL.
- [ ] SSRF và network egress được kiểm soát khi hệ thống fetch URL.
- [ ] Deserialization dùng type/schema allowlist và giới hạn object graph.
- [ ] Tenant context lấy từ nguồn server-side đáng tin.
- [ ] Raw input và rejected payload có retention, encryption và access policy.
- [ ] Log/trace redacts secret và dữ liệu nhạy cảm.
- [ ] Data flow có correlation, lineage và destination inventory.
- [ ] Có alert cho size/rate spike, signature failure, parser error và unknown producer.
- [ ] Consumer xử lý lại input với validation và authorization phù hợp.
- [ ] Có runbook quarantine, revoke producer credential, preserve evidence và replay an toàn.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Data entry point là nơi dữ liệu vượt qua một trust boundary và bắt đầu ảnh hưởng tới xử lý bên trong hệ thống. Bảo vệ điểm vào cần inventory đầy đủ nguồn và giao thức, xác minh producer, giữ provenance, validate schema và business rule, chuẩn hóa dữ liệu nhất quán và giới hạn tài nguyên. Kiểm soát phải theo dữ liệu tới sink: query, file path, shell, template, network request, storage hoặc downstream message đều cần biện pháp đúng ngữ cảnh. File, message, webhook và import bất đồng bộ còn cần quarantine, replay protection, idempotency và kiểm tra lại tại consumer. Khi mỗi input được liên kết với nguồn, tenant, parser, consumer và kết quả kiểm tra, tổ chức có thể phát hiện đường dữ liệu không được kiểm soát và giảm nguy cơ dữ liệu độc hại lan sâu vào hệ thống.


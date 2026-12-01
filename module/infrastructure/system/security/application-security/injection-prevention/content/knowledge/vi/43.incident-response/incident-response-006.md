# Determine data access: Xác định dữ liệu đã bị truy cập và mức độ phơi lộ sau sự cố injection

## 1. Vấn đề cần giải quyết: dữ liệu nào thực sự bị ảnh hưởng?

Sau khi phát hiện một lỗ hổng **injection** hoặc dấu hiệu khai thác, câu hỏi khó nhất không chỉ là “lỗi đã được vá chưa?” mà là:

> **Trong khoảng thời gian sự cố, actor có thể truy cập những tập dữ liệu nào, đã thực hiện những thao tác nào, dữ liệu nào đã được trả về hoặc chuyển ra ngoài, và những điều nào hiện chưa thể xác minh?**

**Determine data access** là hoạt động điều tra, tái dựng và đánh giá **quyền truy cập dữ liệu thực tế** trong một sự cố. Kết quả phục vụ containment, remediation, xử lý tài khoản/credential, thông báo cho các bên có liên quan, đánh giá pháp lý/quy định và cải thiện hệ thống. Đây không phải phép kiểm kê “mọi bảng mà database user có quyền SELECT”; cũng không phải kết luận “không có bằng chứng exfiltration tức là không có rò rỉ”.

Trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, sự cố có thể bắt đầu khi dữ liệu không tin cậy bị diễn giải như SQL/NoSQL, OS command, LDAP/XPath, template, HTML/JavaScript, XML, prompt instruction hoặc một ngôn ngữ truy vấn khác. Tùy parser và quyền của process, dữ liệu có thể:

- Bị **đọc ở phía server** mà không trả về client.
- Bị **trả về trong API response** hoặc export.
- Bị **ghi vào log, cache, queue, object storage** do hành vi phụ.
- Bị **thay đổi/xóa**, ảnh hưởng integrity nhưng không nhất thiết có exfiltration.
- Bị **gửi ra bên ngoài** qua webhook, network callback, email hoặc tool integration.
- Bị **lộ cho một tenant/user không được phép** qua browser/GraphQL/search API.
- Chỉ **có khả năng bị truy cập**, vì bằng chứng không đủ để xác định kết quả.

Mục đích của điều tra là phân biệt chính xác những trạng thái này, không thổi phồng cũng không giảm nhẹ kết luận.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt **reachable data**, **authorized capability**, **attempted query**, **executed access**, **returned data**, **observed disclosure**, **confirmed exfiltration** và **unknown**.
2. Bắt đầu evidence preservation và containment mà không phá mất logs, session state hay các dấu vết quan trọng.
3. Thiết lập timeline sự cố có timezone, clock skew, trace IDs và độ tin cậy của timestamps.
4. Truy vết source→parser→sink→data store→output cho SQL/NoSQL/XSS/XXE/SSTI/command/prompt injection.
5. Dùng quyền của DB/service identity, tenant scoping, query semantics và data classification để ước lượng **maximum plausible exposure**.
6. Phối hợp application logs, DB audit, query/transaction telemetry, network flows, cloud audit, API gateway, CDN, object storage và queue workers.
7. Phân biệt evidence trực tiếp, evidence suy luận và giả định/thiếu dữ liệu.
8. Đánh giá số record, đối tượng dữ liệu, các lớp dữ liệu nhạy cảm và identity/tenant bị ảnh hưởng mà không tái tạo dữ liệu thật ở nơi thiếu bảo mật.
9. Ghi confidence, phạm vi dữ liệu “known”, “possible”, “unknown” và giới hạn do retention/log gaps.
10. Viết báo cáo có thể được security, privacy, legal, incident commander và service owner sử dụng; không tự đưa ra kết luận pháp lý khi chưa đánh giá quy định áp dụng.

## 2. Bảy mức độ khác nhau của “data access”

Từ “truy cập” dễ bị dùng thiếu chính xác. Một mô hình hữu ích:

| Mức | Khái niệm | Ví dụ | Có thể kết luận gì? |
| --- | --- | --- | --- |
| 0 | **In scope / reachable** | Bảng tồn tại trong schema của DB | Dữ liệu có thể liên quan về kiến trúc |
| 1 | **Permission/capability** | DB role có `SELECT` trên bảng | Actor có thể sử dụng capability nếu chiếm được context phù hợp |
| 2 | **Attempted access** | Request/probe chứa input bị nghi ngờ | Có ý định hoặc thử tiếp cận, chưa biết query tới DB chưa |
| 3 | **Executed access** | DB audit ghi statement thực thi thành công | Engine đã thực hiện operation; phải xem predicate/rows |
| 4 | **Data materialized** | Rows được trả tới app/worker memory | Dữ liệu đã rời engine, chưa chắc rời hệ thống |
| 5 | **Unauthorized disclosure observed** | API trả records tenant B cho actor A | Dữ liệu đã đi tới một principal không có quyền |
| 6 | **External exfiltration observed** | Controlled outbound trace có payload được xác minh | Có chứng cứ dữ liệu được gửi khỏi trust boundary xác định |

**Các mức không nhất thiết thành một chuỗi tuyến tính.** Một XSS có thể làm dữ liệu hiển thị trong browser của user không có quyền mà không có DB query ở thời điểm đó; một compromised worker có thể đọc object storage qua cloud SDK thay vì SQL; một SQL `UPDATE` tác động integrity mà không đọc rows vào app.

### 2.1. “Quyền có thể dùng” chưa phải “đã dùng”

Một DB role có quyền đọc `customers`, `invoices` và `sessions`. Nếu chỉ có chứng cứ role bị lộ, đó là **potential access scope**, không tự chứng minh tất cả các bảng đã được truy vấn. Phải xem:
- Session nào thật sự được dùng.
- Source host/workload nào.
- Statement/action nào được thực thi.
- Rows/data classes nào liên quan.
- Network/output nào ghi nhận.
- Bằng chứng bị thiếu trong khoảng nào.

### 2.2. “Query thành công” chưa bằng “actor đọc từng record”

Một query thành công có thể trả 0 rows; trả nhiều rows vào server nhưng ứng dụng chỉ serialize 10; hoặc trả data qua một export được tải nhiều lần. Nếu chỉ thấy SQL success, đừng viết “actor đã tải toàn bộ bảng”. Cần phân biệt **rows scanned**, **rows matched**, **rows returned to app**, **rows sent to client**, **bytes transferred**.

### 2.3. “Không thấy mạng outbound” chưa chứng minh không lộ dữ liệu

Dữ liệu có thể đi ra **trong HTTP response trên kết nối ingress có sẵn**, qua CDN logs, WebSocket, GraphQL subscription, email provider đã allow, object storage hoặc tool adapter. Một firewall chặn arbitrary outbound không tự chứng minh dữ liệu chưa bị trả cho một user trái quyền.

### 2.4. “Đã nhìn thấy” phải có subject cụ thể

Có nhiều đối tượng nhận:
- HTTP client phát request.
- Một test account, tenant hoặc service principal.
- Browser của nạn nhân.
- Internal worker.
- External partner API.
- Public log/object storage bucket.
- Unknown downstream consumer.

Ghi rõ **ai nhận và qua boundary nào**; cụm “data was accessed” thiếu chủ thể thường gây hiểu nhầm.

## 3. Đặt định nghĩa và ranh giới tin cậy ngay đầu điều tra

### 3.1. Các thuật ngữ vận hành

- **Affected asset:** service, worker, data store, browser flow hoặc third-party integration có thể liên quan.
- **Principal:** user, tenant, service account, DB login, cloud role, client certificate hoặc API token thực hiện access.
- **Entry point:** endpoint, file import, queue message, saved filter, RAG document, email hoặc tool result.
- **Interpreter/sink:** điểm dữ liệu có thể trở thành SQL/NoSQL, shell, template, XPath, XML/HTML hay tool instruction.
- **Data source:** bảng, view, API, object bucket, cache, search index, log store hoặc file.
- **Data recipient:** nơi dữ liệu được materialize hoặc hiển thị.
- **Exfiltration boundary:** ranh giới mà tổ chức định nghĩa dữ liệu không được vượt qua nếu thiếu authorization.
- **Evidence source:** một hệ thống ghi sự kiện với metadata, retention và độ tin cậy riêng.

### 3.2. Ranh giới có thể là quyền dữ liệu, không chỉ network

Tenant A và tenant B có thể cùng dùng một DB server, cùng CIDR hoặc cùng API endpoint. Nếu request của A trả record B thì **cross-tenant disclosure** xảy ra dù không có một outbound Internet connection mới. Trong incident response, nên vẽ cả:
- Network boundaries.
- Principal/resource authorization.
- Tenant/data classification boundaries.
- Secrets/process execution privileges.
- Third-party processors và contractual data flow.

### 3.3. Đừng đánh đồng vulnerability với incident đã có exploit

- **Vulnerability confirmed:** Lỗi injection tồn tại hoặc có thể tái hiện trong môi trường kiểm thử.
- **Exposure confirmed:** Build/config/route bị ảnh hưởng đã chạy trong production với một attack surface cụ thể.
- **Attempt observed:** Có request/action thử kích hoạt lỗi.
- **Exploitation confirmed:** Có bằng chứng thao tác đã đi qua boundary gây hiệu ứng trái policy.
- **Data impact confirmed:** Có bằng chứng dữ liệu cụ thể bị truy cập/sửa/tiết lộ theo định nghĩa.
- **Unknown:** Bằng chứng chưa đủ để xác nhận hoặc loại trừ.

Một lỗi tìm thấy qua SAST/DAST hôm nay có thể đã tồn tại lâu mà chưa có dấu hiệu khai thác; ngược lại, thiếu logs không chứng minh trong quá khứ không có khai thác.

## 4. An toàn và ưu tiên: bảo vệ người dùng, chứng cứ và hệ thống

Trước khi truy dữ liệu hoặc chạy các query điều tra, nhóm nên phối hợp **incident commander, security/IR, service owner, SRE, data owner, privacy/legal** theo chính sách tổ chức.

**Mục tiêu song song:**
1. Hạn hoặc ngừng đường tấn công đang mở.
2. Giữ lại chứng cứ dễ mất.
3. Không làm hệ thống hoặc dữ liệu bị ảnh hưởng thêm.
4. Xác định phạm vi dữ liệu/identity bằng phương pháp có thể kiểm chứng.
5. Đưa ra quyết định vận hành và thông báo dựa vào mức chắc chắn thực tế.

### 4.1. Một hành động containment cũng có thể phá evidence

Ví dụ:
- Restart pod làm mất memory/session state và một phần ephemeral logs.
- Rotate credential làm token cũ không còn truy vết dễ nếu chưa lưu metadata.
- Reset database connection pool làm mất session/transaction IDs.
- Tắt WAF/gateway hoặc thay log sampling làm mất traffic history.
- Delete suspicious files làm mất timestamps, hashes, provenance.
- Chạy bulk export “để xem có lộ không” tạo thêm bản sao dữ liệu nhạy cảm.

**Containment có thể phải ưu tiên an toàn ngay cả khi làm mất bằng chứng**, nhất là khi rò rỉ đang diễn ra. Ghi quyết định, thời điểm, người duyệt và artifact có thể giữ lại trước/sau containment nếu việc đó an toàn và khả thi; không trì hoãn chặn tấn công cấp bách chỉ để forensic hoàn hảo.

### 4.2. Không tự thực hiện khai thác lại production

Điều tra data access không đòi:
- Gửi payload SQL/OS có thể đọc, xóa hoặc sửa dữ liệu thật.
- Truy cập cloud metadata credentials thật để thử SSRF.
- Gửi private data tới domain/collector bên ngoài.
- Tạo stored XSS để chờ một nhân viên thật mở.
- Chạy mã trong compromised host chỉ để tái hiện.

Dùng **isolated forensic copy**, query plans/permission analysis, synthetic records, instrumentation hoặc môi trường tương đồng với approval. Các hành động intrusive forensic cần quy trình IR chuyên trách.

## 5. Khởi tạo incident record và câu hỏi điều tra

Một incident record có thể chứa:

```yaml
# Minh họa record nội bộ, không phải file cần tạo.
incident_id: INC-EXAMPLE-2026-42
status: investigating
suspected_vector: sql_injection
first_observed_at_utc: "2026-11-30T03:10:00Z"
last_observed_at_utc: null
affected_service: orders-api
artifact_version: build-example-42
assigned_roles:
  incident_commander: ir-lead
  application_owner: orders-team
  data_owner: data-platform
  privacy_legal: privacy-review
data_access_assessment: unknown
evidence_location: restricted-case-store
next_review: "2026-11-30T06:00:00Z"
```

**Mọi ID/time trong ví dụ là giả lập, không mô tả một sự cố thực tế.** Các hệ thống production nên dùng incident management platform và retention/access controls đã được phê duyệt.

### 5.1. Những câu hỏi khởi đầu

1. Lỗ hổng hay dấu hiệu gì được phát hiện? Nguồn chứng cứ?
2. Build/version nào chứa lỗi và đã deploy ở đâu?
3. Những routes/roles/tenants nào có thể tới sink?
4. Khoảng thời gian earliest possible vs first observed attack?
5. Data stores và credentials nào nằm trong execution context?
6. Có dấu hiệu suspicious requests, DB operations, exports, callbacks không?
7. Những audit logs nào hiện còn và sampling/retention ra sao?
8. Có pending workers/queues/caches còn xử lý dữ liệu từ thời gian đó không?
9. Có chứng cứ dữ liệu thực sự vượt ranh giới quyền không?
10. Những quyết định containment/notification nào đang bị giới hạn bởi unknowns?

### 5.2. Hypothesis log

Không gộp tất cả giả thuyết vào một kết luận. Ghi:
- `H1`: Input ảnh hưởng SQL query structure.
- `H2`: Truy vấn đọc rows ngoài tenant được cho phép.
- `H3`: Những rows ấy được serialize vào HTTP response.
- `H4`: Response rời trust boundary và được client nhận.
- `H5`: Có export/replication tới một external processor.

Mỗi giả thuyết cần **evidence for**, **evidence against**, **open questions** và người phụ trách. H2 có thể được xác nhận mà H3/H4 vẫn chưa rõ.

## 6. Timeline: thời gian sự cố không chỉ là thời gian một request

Một investigation nên tách các mốc:

| Mốc | Ý nghĩa | Cách xác minh |
| --- | --- | --- |
| Vulnerable code introduced | Bắt đầu khoảng có thể phơi lộ | Commit/build history |
| First affected deployment | Endpoint thực sự chạy vulnerable build | Deployment manifests/artefact |
| First suspicious attempt | Thử tấn công đầu tiên thấy trong log | Gateway/WAF/API events |
| First confirmed exploitation | Evidence đi qua sink | Query/DOM/tool/worker traces |
| First data disclosure | Dữ liệu được trả sai quyền | Response/object/export evidence |
| Last observed malicious action | Hoạt động cuối thấy được | Logs/correlation |
| Containment effective | Đường exploit thực tế bị chặn | Runtime verification |
| Vulnerability fixed | Artifact/config corrected | Patch, regression tests |
| Full rollout confirmed | Không còn affected version liên quan | Deployment/inventory |
| Monitoring complete | Tăng giám sát sau containment | Alert coverage |
| Assessment closed | Data access scope documented | IR approval/report |

### 6.1. Ba kiểu “start time”

- **Earliest possible exposure:** Vulnerable build đã chạy công khai từ lúc nào?
- **First observed suspicious event:** Logging còn lưu dấu đầu tiên là khi nào?
- **First confirmed impact:** Event đầu tiên có dữ liệu truy cập/tiết lộ được xác nhận?

Không dùng first observed event để khẳng định không có access trước đó nếu logs chỉ lưu 7 ngày hoặc sampling không đầy đủ.

### 6.2. Đồng bộ UTC, offset và clock skew

Những nguồn khác nhau có thể:
- Dùng local timezone hoặc UTC.
- Ghi seconds vs milliseconds.
- Lưu thời gian tạo event hoặc ingestion.
- Có clock skew.
- Ghi timestamp lúc request bắt đầu hay lúc response hoàn thành.
- Bị trễ do queue, buffering hoặc log pipeline.

Khi liên kết sự kiện, ưu tiên UTC chuẩn hóa và **time window có uncertainty**, không ghép bằng exact timestamp nếu hệ thống clocks chưa được đồng bộ.

### 6.3. Ví dụ timeline giả lập

```text
03:10:00Z   HTTP request accepted at gateway
03:10:01Z   Application trace enters report resolver
03:10:01Z   Database statement completes
03:10:02Z   Response started, partial bytes recorded
03:10:03Z   Worker queue event emitted
03:12:14Z   Background export completed
03:12:15Z   Object storage GET event from another principal
03:20:00Z   Feature disabled; route returns safe error
```

Đây không nhất thiết là một chuỗi khai thác có thật; investigator phải chứng minh các events thực sự thuộc **cùng request/job/actor**, không chỉ nằm gần nhau về thời gian.

## 7. Thu thập và bảo toàn bằng chứng: chain of custody

Một quy trình evidence preservation nên:
1. Xác định source systems và log retention.
2. Snapshot hoặc export theo cơ chế approved của nền tảng.
3. Giữ **bản gốc bất biến** trong restricted evidence store.
4. Tính integrity digest và ghi nguồn/thời điểm thu thập.
5. Phân biệt bản gốc với working copy đã redact.
6. Giới hạn người có quyền xem/tải.
7. Ghi mọi bước xử lý, transformation và query vào investigation log.
8. Tránh chỉnh trực tiếp source log hoặc DB production.
9. Quản lý retention/deletion/legal hold theo policy.
10. Bảo vệ secrets/PII và không phát tán evidence qua chat/ticket công khai.

### 7.1. Evidence manifest mẫu

| Trường | Giá trị ví dụ | Vì sao |
| --- | --- | --- |
| Evidence ID | `EV-014` | Liên kết report/hypothesis |
| Source | `api-gateway-prod-1` | Nguồn thu |
| Collection time | UTC timestamp | Chain of custody |
| Event time span | UTC start/end | Khoảng dữ liệu |
| Original format | JSONL, native audit export | Không mất schema |
| Integrity | SHA-256 digest | Phát hiện thay đổi bản sao |
| Storage | Restricted evidence case store | Access control |
| Collector | Authorized role | Accountability |
| Transform | None / documented redaction | Phân biệt evidence/raw |
| Known gaps | Sampling, missing shard | Không suy đầy đủ |
| Retention/hold | Policy reference | Compliance/legal process |

**SHA-256 kiểm tra tính nhất quán của bytes, không tự chứng minh log đã được sinh trung thực hoặc không bị sửa trước khi thu thập.** Cần xem hệ thống bảo vệ log, signing/immutability và quyền của actor có khả năng thay đổi evidence.

### 7.2. Lưu request/response ở mức tối thiểu cần thiết

Nếu raw HTTP dumps chứa token, cookie, PII hoặc dữ liệu khách hàng, chỉ copy khi thực sự cần và được phép. Có thể lưu:
- Route template, method, request ID.
- Authentication principal ID đã pseudonymize.
- Response status, bytes sent, selected schema fields.
- DB operation ID/statement fingerprint.
- Object/export IDs.
- Secret-free indicator của payload class.

Khi phải thu bản gốc, dùng controlled evidence store; báo cáo chia sẻ rộng nên chỉ có normalized/redacted metadata.

### 7.3. Memory, disk, volatile traces

Với nghi ngờ process compromise/RCE, volatile evidence có thể quan trọng nhưng thu memory/host image là hoạt động forensics có tác động và quyền riêng. Không tự dump process memory vào tickets vì có thể chứa credentials/customer records. Giao cho IR team theo runbook và phạm vi quyền.

## 8. Tạo bản đồ evidence theo nguồn và khả năng chứng minh

| Evidence source | Có thể hỗ trợ | Giới hạn điển hình |
| --- | --- | --- |
| CDN/WAF | Request route/IP, rule, block/allow | Payload có thể truncate, không thấy DB results |
| API gateway | Auth result, request ID, route, response bytes | Không biết rows/field names thực |
| Application logs | Principal, operation, error, resource IDs | Có thể thiếu body/response; log levels không nhất quán |
| Distributed tracing | Span correlation, downstream calls | Sampling, span attributes hạn chế |
| Database audit | Login, statement, object access | Không luôn ghi returned rows/payload |
| Database query stats | Statement fingerprint, counts/time | Aggregate không map per user/request |
| DB transaction/replication log | Changes và transaction IDs | Chủ yếu write, không chứng minh reads |
| Object storage access logs | GET/PUT/copy, object identity, principal | Chưa chắc chứng minh client xem nội dung |
| Search/query engine audit | Query/filter, indices, principal | Index/DSL có thể khác DB source |
| Service mesh/proxy/network flow | Destination, bytes, protocol | Không biết ý nghĩa dữ liệu nếu encrypted |
| Identity provider | Login/token issuance/session changes | Token issue không bằng data read |
| Queue/job logs | Async consumer và artifact IDs | Ordering/retention/retries |
| Browser telemetry | DOM sinks, client errors, runtime | Không phủ mọi client, privacy constraints |
| Email/webhook provider | Delivery event và recipients | Delivery status không luôn xác minh đọc |
| Cloud control-plane audit | Role/API actions | Data-plane logging có thể phải bật riêng |
| Backups/snapshots | Historical state | Không phải access history |

**Chứng cứ bổ trợ nhau**. Một API gateway ghi `200` và 50 KB response không cho biết 50 KB đó chứa record tenant B; một DB audit ghi `SELECT` không chứng minh client đã nhận result.

### 8.1. Logging gaps và negative evidence

Trước khi viết “không thấy”, hỏi:
- Logging đã bật ở thời điểm đó chưa?
- Có sampling hoặc retention nào?
- Có exception/rollover/drop không?
- Actor có quyền xóa/sửa log không?
- Chỉ một region/replica hay đủ tất cả?
- Có traffic bypass qua alternate ingress/proxy?
- Có background consumer không phát trace?
- Có CDN cache làm app/DB không được gọi?
- Có client-side/browser data flow ngoài server logs?

Nếu không có visibility thích hợp, kết luận nên là **“không có bằng chứng trong các nguồn đã kiểm tra”** kèm giới hạn, không phải “không có access”.

## 9. Correlation: nối request, principal, query, result và output

Điều tra tốt phải tạo quan hệ:

```mermaid
flowchart LR
    A["Inbound request: request_id"] --> B["Auth principal / tenant"]
    B --> C["Application operation + trace_id"]
    C --> D["DB session / query execution ID"]
    D --> E["Rows / object IDs / response creation"]
    E --> F["HTTP response / object export / job"]
    F --> G["Recipient / destination / delivery"]
    H["Evidence confidence and gaps"] --- D
    H --- G
```

Một tình huống phức tạp:
- Nhiều requests dùng chung DB connection pool.
- Một HTTP request tạo nhiều SQL statements.
- Một async worker xử lý event sau vài phút.
- Response cache trả dữ liệu mà không truy DB.
- DB session được reuse giữa nhiều tenant users.
- Retries tạo duplicate events.
- Batch export gộp nhiều requests vào một file.

Do đó **thời gian + IP giống nhau** thường không đủ nối nguyên nhân. Dùng **request/trace/span IDs, authenticated identity, resource ID, job/event ID, DB application_name/session metadata và artifact ID** khi có.

### 9.1. IP address không phải người dùng duy nhất

Client IP có thể là NAT/CDN/proxy hoặc hệ thống doanh nghiệp. Header `X-Forwarded-For` do client tự gửi không đáng tin nếu không được reverse proxy kiểm soát. Identity correlation phải dựa vào verified auth/session và trusted ingress logs; tránh suy “cùng IP = cùng actor”.

### 9.2. Session ID không tự là hành động của một người

Một stolen token hoặc service credential có thể được dùng bởi actor khác. Ghi **credential identity và anomalous usage**, nhưng không tự kết luận chủ tài khoản hợp pháp đã thực hiện hoạt động.

### 9.3. Sampling làm mất mối nối

Nếu tracing chỉ lấy mẫu 1% request, có thể thấy DB audit mà không thấy app span. Không được dùng trace missing làm bằng chứng request không tồn tại. Xác định policy sampling tại thời điểm xảy ra sự cố, và các hệ thống log không phụ thuộc sampling.

## 10. Xác định code/version và quyền tại thời điểm sự cố

Một hotfix hiện tại không đại diện cho behavior của phiên bản cũ. Cần xác định:

1. Vulnerable source commit và deployed binary/container digest.
2. Feature flags/config vào thời điểm event.
3. Framework/driver/parser versions ảnh hưởng syntax/binding.
4. Authorization middleware/tenant rules tại thời điểm đó.
5. DB schema, views, grants, row-level security.
6. Secrets/roles gắn với affected workload.
7. Network egress/ingress policy.
8. Sidecar/proxy/gateway behavior.
9. Worker jobs/cron scripts có dùng cùng helper.
10. Server replicas/regions/blue-green deployments đang chạy đồng thời.

### 10.1. DB role effective permissions khác “chỉ nhìn GRANT hiện tại”

Phạm vi truy cập có thể bị ảnh hưởng bởi:
- Role inheritance/membership.
- Default privileges và schema grants.
- Views và stored routines.
- `SECURITY DEFINER`/owner rights.
- Row-level security policies.
- Triggers/extensions/functions.
- Temporary tables hoặc federation.
- Session settings và search path.
- DB version và configuration.
- Cloud IAM delegation cho DB integrations.

Phải xác định **effective capabilities tại thời điểm incident**, không suy từ grants đã được sửa sau containment.

### 10.2. Ứng dụng có thể tự giới hạn thêm

DB role có thể `SELECT` mọi customer, nhưng app chỉ serialize `id` và `display_name`, hoặc 100 rows/page. Đó là yếu tố giảm phạm vi **nếu được chứng minh** trên vulnerable code path; không dùng assumptions của logic hợp lệ để kết luận khi injection có thể bypass filter/projection.

### 10.3. Một service có nhiều identities

API worker, export scheduler, batch importer và read replica có thể dùng các DB users/cloud roles khác nhau. Khi actor kích hoạt một background job, quyền của **worker** có thể quan trọng hơn quyền của inbound API. Vẽ toàn bộ delegated data access path.

## 11. Data inventory và classification: “dữ liệu nào” phải có danh mục

Khi một SQLi chạm tới `accounts`, chưa đủ biết tên bảng. Cần phân loại:
- Public data.
- Tenant-private business data.
- Personal data/PII.
- Credentials/session secrets.
- Financial/payment-related data.
- Health/sensitive data nếu có.
- Authentication/authorization metadata.
- Internal business/confidential data.
- Regulatory/contractually restricted data.
- Derived analytics hoặc search index có chứa bản sao.

### 11.1. Hình thức dữ liệu

| Hình thức | Ví dụ | Điều cần xác minh |
| --- | --- | --- |
| Primary rows | `customers`, `orders` | Record IDs, tenant, columns |
| Views | `customer_summary` | Join/source tables, masking |
| Materialized views | BI snapshots | Snapshot age, hidden fields |
| Search index | Index documents | Index permissions/projection |
| Object storage | Exports, attachments | Object keys, read logs, share links |
| Cache | Session/query cache | Key isolation, TTL, persisted state |
| Logs | Raw requests/errors | Secrets/PII đã được ghi không? |
| Queue messages | Jobs chứa payload | Producers, consumers, retention |
| Backups | Historical snapshots | Actor có capability read/download? |
| Third-party processors | Email/analytics/payment | External data flow and contracts |

### 11.2. Đừng đếm cùng một record nhiều lần

Một customer có thể xuất hiện trong bảng, search index và CSV export. Khi tính “số cá nhân/khách hàng bị ảnh hưởng”, phải **deduplicate theo identity được định nghĩa** và ghi rõ phương pháp; khi không thể deduplicate mà không xem thêm PII, báo phạm vi counts/range và giả định.

### 11.3. Cột nhạy cảm khác record nhạy cảm

Một query trả `id` và `status` không tương đương trả `password_hash` hoặc `api_token`. Khi có evidence query projection, phân biệt **fields accessed/returned**. Nếu projection không xác định, hãy ghi rõ uncertainty, không giả định rằng mọi columns đều đã bị trả ra.

## 12. Phân tích SQL injection: query thực thi và dữ liệu materialized

Một request nghi vấn:

```text
GET /api/orders?status=<untrusted>
  -> route
  -> repository
  -> SQL driver
  -> database
  -> serializer
  -> HTTP response
```

Xác định:
- Dòng code tạo query.
- Có dùng bound values hay concatenate query text?
- Statement thực thi trên DB session nào?
- Credentials/grants nào?
- Query text/AST/predicate/projection/join thực tế là gì?
- DB object nào liên quan?
- Có trả rows không và số lượng bao nhiêu?
- App lọc/serialize fields nào?
- Response bytes/status đến client ra sao?
- Có alternate data flow (export/worker/log) không?

### 12.1. Một minh họa để phân biệt query structure

Sai:

```python
# KHÔNG NÊN: untrusted value ghép vào SQL source.
sql = "SELECT id, email FROM users WHERE email = '" + email + "'"
rows = conn.execute(sql).fetchall()
```

An toàn hơn, minh họa SQLite:

```python
rows = conn.execute(
    "SELECT id, email FROM users WHERE email = ?",
    (email,),
).fetchall()
```

Sự cố injection thuộc **vulnerable build**; để xác định historical data access, đọc evidence/query behavior tại thời điểm đó. Chạy bản đã sửa và thấy bind đúng **không chứng minh** các requests cũ đã an toàn.

### 12.2. Những trường hợp không thể suy từ query log

- DB audit chỉ ghi normalized SQL fingerprint, không chứa bound values.
- DB ghi statement thành công nhưng không ghi result rows.
- Query chạm view và data đến từ nhiều underlying tables.
- Query scan nhiều rows để aggregate nhưng trả một số tổng.
- Query có LIMIT nhưng app retry/paginate nhiều lần.
- Stored procedure chứa dynamic SQL và có quyền cao.
- App cache result từ lần trước, không tạo DB query mới.
- Streaming response bị ngắt giữa chừng.
- Driver fetch một phần result rồi client disconnect.

Ghi **kết luận hẹp phù hợp với khả năng chứng minh**, không suy full dump từ một database event.

### 12.3. Rows scanned khác rows returned

Một query `COUNT(*)` có thể scan hàng triệu rows nhưng chỉ trả một integer. Điều đó có thể tiết lộ thông tin tổng hợp, nhưng không tương đương actor nhận danh sách rows. Ngược lại, một query `SELECT` trả 5.000 rows có thể bị pagination/proxy giới hạn bytes; phải biết **có bao nhiêu rows materialized và serialized**.

### 12.4. Read replicas và pooled connections

Một API có thể đọc từ replica hoặc BI database. Query logs trên primary không đủ. Pooling làm DB session ID được dùng bởi nhiều app requests; cần application-side correlation để tránh gán nhầm user/tenant.

## 13. NoSQL, search DSL và GraphQL: data access không chỉ là SQL logs

### 13.1. NoSQL filters/aggregation

Một document query có thể dùng:
- `$or`, `$regex` hoặc các operators do user kiểm soát.
- Projections chọn sensitive fields.
- Aggregation pipelines đọc nhiều collections.
- Lookup/join liên quan tenant khác.
- Pagination/skip và cursor streaming.
- Raw JSON passed through search/API client.

Nếu untrusted JSON trở thành query structure, cần xem **actual filter/pipeline** và effective DB identity, không chỉ HTTP parameter names. Driver/query audit có thể ghi shape nhưng không toàn bộ returned documents.

### 13.2. GraphQL: một endpoint, nhiều resolvers

`POST /graphql` không cho biết operations nào chạy. Cần:
- Operation name và variables schema.
- Resolver field paths.
- Principal/tenant.
- Per-field/resource authorization.
- Downstream DB/search queries.
- DataLoader/cache keys.
- Response fields và error handling.
- Subscription/WebSocket events.

GraphQL query variables bảo vệ **GraphQL document source** khi dùng đúng nhưng không tự bảo vệ SQL/NoSQL expressions ở resolver. Một field-level authorization bug có thể tiết lộ data dù không có injection.

### 13.3. Search index có thể khác nguồn gốc

Search index có thể lưu toàn bộ document text hoặc private metadata không còn trong primary DB. Một injected search DSL có thể trả index fields ngoài ý định. Inventory phải gồm index mappings, query operation, result projection, access control và caching.

### 13.4. Query được đánh giá nhưng trả error vẫn có side effects

Một DB/search function hoặc stored routine có thể thực hiện side effects trước khi trả error. Không kết luận “thất bại nên không access” chỉ từ HTTP `500`. Xem transaction/audit evidence và khả năng rollback riêng.

## 14. OS command, SSTI, XXE và deserialization: truy cập dữ liệu qua process

**SQL injection không phải con đường duy nhất lấy dữ liệu**. Một interpreter khác có thể:
- Đọc local files hoặc environment secrets.
- Liệt kê object storage bằng credential của workload.
- Gọi internal APIs.
- Gửi HTTP request từ server.
- Tạo export file.
- Đọc template context có object chứa dữ liệu nhạy cảm.
- Chạy privileged tool qua deserialization/callback.

### 14.1. Process permissions là upper bound, chưa là observed access

Nếu một worker có quyền đọc `/run/secrets/...` hoặc truy cập vault, điều đó tạo **capability**. Để khẳng định secret đã bị đọc hoặc gửi:
- Xem filesystem/cloud/vault audit khi có.
- Xem process events và authorized commands.
- Xem network/data-plane output.
- Kiểm tra secret usage anomalies.
- Ghi absence/limitations of visibility.

Không tự đọc secret trong production để chứng minh nó tồn tại và có thể truy cập.

### 14.2. XXE và SSRF evidence

Một XML parser có thể cố tải external entity. Nếu proxy ghi request tới một test URL, evidence là **server-side request**. Nó chưa tự chứng minh local file contents đã bị đọc hoặc exfiltrate. Nếu logs ghi body hash/byte count mà không nội dung, cần đánh giá liệu có thể xác định data class mà không tái tiết lộ.

### 14.3. SSTI và template contexts

Một template renderer có thể được cấp objects chứa session, user profile hoặc configs. Nếu user text bị compile như template source:
- Xác định execution capabilities của engine/version.
- Xem objects/context thực được truyền cho renderer.
- Xem secrets có trong context không.
- Xem output/render logs và data recipients.
- Xem egress/file permissions của process.

Không suy rằng mọi SSTI tương đương RCE. Khả năng phụ thuộc engine, sandbox, available objects và privileges.

### 14.4. Deserialization và type metadata

Một JSON/YAML/XML deserializer có thể tự tạo object types hoặc gọi constructors/hooks nếu được cấu hình. Đánh giá specific vulnerable API/type policies và những callbacks đã thực thi; không gộp mọi lỗi parse thành arbitrary code execution.


## 15. XSS và client-side injection: data access tại browser

Một sự cố stored/reflected/DOM XSS có thể làm lộ dữ liệu trong **browser context của nạn nhân**. Tại đó, browser có thể:
- Hiển thị dữ liệu mà user đã có quyền xem.
- Giữ in-memory app state.
- Có session cookie (cookie `HttpOnly` không được đọc trực tiếp bởi JavaScript, nhưng không chặn mọi hành vi authenticated requests).
- Có access token lưu ở nơi JavaScript có thể đọc, tùy app design.
- Gọi API theo quyền session và làm actions.
- Có dữ liệu trong DOM, LocalStorage/SessionStorage, IndexedDB hoặc cache tùy implementation.

### 15.1. Đừng gộp mọi người dùng truy cập trang thành “đã bị lộ”

Cần biết:
- Payload đã được lưu/phát hành ở đâu?
- Những pages/routes nào thực sự chứa unsafe DOM sink?
- Người dùng nào tải trang **trong cửa sổ có payload**?
- CSP/Trusted Types/sanitizer đã chặn execution chưa?
- Browser/client versions và feature flags nào?
- Có chứng cứ script chạy, API calls bất thường, navigation hoặc network requests không?
- Cơ sở nào để phân biệt script execution với hiển thị text vô hại?

Một “page view” chỉ chứng minh trang được tải, không tự chứng minh script đã thực thi hoặc data bị chuyển đi. Ngược lại, **browser telemetry thường không bao phủ mọi client**, nên không có event cũng không xác nhận mọi clients đều an toàn.

### 15.2. Điều tra theo data flow, không chỉ cookies

Ngay cả khi `HttpOnly` cookie không đọc được bằng JS, script chạy trong origin có thể:
- Gọi authenticated APIs mà browser gửi cookie.
- Đọc responses từ same-origin APIs nếu policy cho phép.
- Chuyển dữ liệu từ DOM/app state tới một endpoint được phép gọi.

Phạm vi dữ liệu phụ thuộc **quyền user session, API responses, browser-origin policy và network egress của client**. Không nên viết “cookie HttpOnly nên không lộ dữ liệu” hoặc “XSS tự động đánh cắp mọi cookie”.

### 15.3. Browser cache và client-side storage

Những nguồn cần cân nhắc:
- Access logs của affected page.
- Frontend release/config history.
- CSP violation reports (có thể sampling hoặc false positives).
- Client error/telemetry events.
- API access theo affected sessions.
- Token issue/revoke events.
- Browser upload/download hoặc exfil indicators nếu được phép thu thập.

Không tự thu browser storage trên thiết bị cá nhân nếu không có quyền và privacy review. Chỉ yêu cầu thông tin tối thiểu từ endpoint/browser forensic team.

## 16. Prompt injection/agent và dữ liệu truy cập qua công cụ

Trong agent workflow, untrusted document/email/web page có thể tạo chỉ dẫn nhằm lạm dụng tool quyền cao. Để xác định data access, điều tra **tool execution** thay vì chỉ đọc câu trả lời của model.

### 16.1. Năm điểm của tool-call chain

```mermaid
flowchart TD
    A["Untrusted content"] --> B["Model proposes action"]
    B --> C["Policy and schema authorization"]
    C --> D{"Tool executed?"}
    D -->|"No"| E["Attempt / denied action"]
    D -->|"Yes"| F["Tool identity + args + resource access"]
    F --> G["Tool result / data materialized"]
    G --> H["Model context / response / external API"]
    I["Audit evidence at each transition"] --- B
    I --- F
    I --- H
```

**Một model message “Tôi sẽ gửi báo cáo” không bằng một outbound action.** Để xác nhận access:
- Tool call ID và arguments đã qua validation.
- Principal, tenant, tool permission state.
- Resource IDs thực được đọc.
- Tool result size/classification.
- Model context có nhận dữ liệu nhạy cảm không.
- Tool nào gửi notification/webhook/export ra ngoài.
- Bằng chứng server/tool provider chấp nhận hoặc hoàn tất hành động.

### 16.2. “Approved destination” chưa là “approved disclosure”

Nếu tool gửi data tới approved SaaS host nhưng sai account, project, receiver hoặc body, network allowlist vẫn cho phép. Điều tra cần kiểm:
- Tenant/account identifier.
- Authorized operation và recipient.
- Payload schema/classification.
- Secret minimization.
- Downstream retention và provider delivery records.
- Rights của service credential.

### 16.3. Model outputs không là forensic ground truth

LLM có thể mô tả hành động đã làm nhưng:
- Tool chưa chạy.
- Tool bị policy reject.
- Tool returned partial response.
- Action được retry nhiều lần.
- Tool report lỗi nhưng side effect đã thực hiện.

Đối chiếu **independent tool/service audit**, không dùng văn bản model tự thuật để khẳng định data exfiltration.

## 17. Exports, object storage, download và các đường dữ liệu gián tiếp

Một injection vào query builder có thể không trả dữ liệu ngay trong HTTP body. Nó có thể tạo:
- CSV/PDF report xuất ra object storage.
- Signed URL dùng để download về sau.
- Email attachment.
- Batch queue job.
- Search index snapshot.
- Third-party analytics export.
- Generated document được chia sẻ.
- CDN cache object.

### 17.1. Vẽ chuỗi output

```text
Suspicious input
  -> query/job execution
  -> export object created
  -> object ACL / presigned link issued
  -> GET / download / email delivery
  -> actual recipient
```

**Object được tạo** ≠ **link được phát** ≠ **object được tải** ≠ **người nhận đọc nội dung**. Mỗi trạng thái có evidence khác nhau.

### 17.2. Signed URL và object access

Xác minh:
- Ai tạo signed URL, vào thời điểm nào?
- URL scope: object, operation, expiry.
- Object đã tồn tại và chứa data class gì?
- Có object storage data-plane `GetObject`/equivalent event không?
- CDN cache có phục vụ object không?
- Download bytes/status/time, range requests.
- Token URL có bị ghi vào logs/tickets hoặc sharing không?

Một HTTP `206 Partial Content` có thể chỉ gửi một phần file. Khi tính data transferred, không chỉ cộng mọi `Content-Length` nếu retries/range overlaps. Tương tự, network byte count có thể gồm TLS framing/compression.

### 17.3. Cloud control plane khác data plane

Một cloud audit log cho `CreateBucket` hoặc IAM changes có thể rất chi tiết nhưng **data-plane object reads** cần log type riêng hoặc cấu hình bổ sung. Không nói “không có GetObject events” nếu feature đó không bật thời điểm incident.

### 17.4. Email/webhook delivery và recipient

Một provider báo “accepted” có thể chưa đồng nghĩa delivered; delivered chưa đồng nghĩa opened. Nhưng từ góc nhìn disclosure, việc **gửi dữ liệu tới recipient ngoài quyền** có thể đã là data disclosure dù người nhận chưa mở. Phân loại theo privacy/legal policy, không tự đòi bằng chứng “đã đọc email” để xác nhận disclosure.

## 18. Caches, queues và second-order injection

Một request tạo record không gây lỗi, nhưng một worker đọc record sau đó ghép thành SQL/filter/template source. Vì vậy data access investigation phải **theo thời gian và các consumer**.

### 18.1. Second-order timeline

```mermaid
flowchart LR
    A["Actor stores data through API"] --> B["Parameterized INSERT"]
    B --> C["DB saved configuration"]
    C --> D["Async worker / scheduled report"]
    D --> E["Dynamic SQL / template / export"]
    E --> F["Sensitive result"]
    F --> G["Storage / response / recipient"]
    H["Track original event and later job"] --- D
```

Chỉ tìm dấu tấn công trong cùng request ban đầu sẽ bỏ qua access thật của scheduled job.

### 18.2. Cần các IDs nào?

- Source record ID và creator principal.
- Original input event/request ID.
- Queue message ID/partition/offset.
- Job ID/retry attempt.
- Worker deployment version/service identity.
- Query execution ID.
- Export artifact ID và storage object version.
- Delivery/recipient ID.

Đừng gán một export cho một request chỉ vì cùng tên file hoặc gần timestamp. Với retry, cần deduplicate theo **idempotency key/job outcome**.

### 18.3. CDN và cache có thể tạo disclosure không qua DB

Nếu cache key bỏ tenant/user context, actor B có thể nhận response cached của A. Điều này có thể là access-control/cache isolation issue, **không nhất thiết injection**. Một injection có thể làm poisoned cache content, nhưng cần chứng cứ riêng về cache key, origin response, cache-hit và recipient.

## 19. Credential exposure: tách token bị lộ, token bị dùng và data bị đọc

Trong nhiều sự cố, người điều tra phát hiện password, API key, session token hoặc DB credential **có thể bị truy cập**. Không tự gộp ba trạng thái:

| Trạng thái | Bằng chứng ví dụ | Hành động phù hợp |
| --- | --- | --- |
| Secret nằm trong compromised context | Process had env variable/token | Triage potential exposure, rotate theo risk |
| Secret contents bị materialize | Sensitive field được trả trong query/file output | Đánh giá confirmed disclosure |
| Credential bị sử dụng bất thường | Cloud/IdP logs thấy API actions | Điều tra actions/resources cụ thể |
| Credential được chuyển ra ngoài | Approved forensic evidence payload/network | Incident impact + containment |
| Credential đã bị revoke | Revocation record | Không xóa historical activity |

### 19.1. Rotate credentials không trả lời “đã đọc data nào”

Rotation giảm rủi ro tiếp diễn, nhưng điều tra vẫn cần:
- Token creation/last-use timeline.
- Service/role permissions tại thời điểm được dùng.
- Resources/actions được truy cập.
- Source IP/device/identity context.
- Suspicious delegated calls.
- Long-lived generated links/tokens khác.

### 19.2. Chú ý refresh tokens và service identity

Nếu session token bị revoke nhưng refresh token còn hoạt động, actor có thể phát hành session mới. Nếu API key bị thay nhưng principal có quyền tạo key mới, cần xem IAM/control-plane logs. Cần phối hợp IAM owner và audit theo **đường cấp quyền**, không chỉ một chuỗi secret.

### 19.3. Password hashes và plaintext khác nhau

Nếu một query có khả năng trả password hashes, tác động khác việc có bằng chứng plaintext password hoặc active session tokens đã bị gửi. Phân loại chính xác; vẫn đánh giá nguy cơ credential compromise theo security policy.

## 20. Xác định “who/what/when/how much” bằng một evidence matrix

Một bảng trung tâm cho incident:

| Câu hỏi | Evidence mạnh hơn | Evidence yếu hơn |
| --- | --- | --- |
| Ai khởi tạo request? | Verified principal + session/gateway trace | IP riêng lẻ |
| Request đến được sink? | Instrumented trace / DB audit correlation | Chỉ gateway 200 |
| Query executed? | DB audit statement + success/transaction | SQL error message suy đoán |
| Dữ liệu nào query chạm? | Query AST/projection + schema/view graph | Chỉ tên endpoint |
| Có returned rows? | Driver/app instrumentation hoặc result artifact | Rows scanned trong query plan |
| Có sent response? | Trusted server/CDN byte counts + serializer path | DB query success |
| Có external transfer? | Object GET/webhook delivery/proxy payload evidence | Outbound connection metadata |
| Có cross-tenant? | Verified principal + actual record tenant IDs | ID trên request chưa xác minh |
| Có integrity impact? | Transaction/change log/diff | Mã HTTP 500 |
| Không thấy data access? | Complete coverage of relevant audit + controls | Không có alert |

### 20.1. “Maximum plausible” và “minimum confirmed”

Thay vì một con số không có cơ sở, dùng hai lớp:

- **Minimum confirmed exposure:** Những data entities/fields/recipients có bằng chứng trực tiếp đủ mạnh.
- **Maximum plausible exposure:** Phạm vi hợp lý có thể tiếp cận dựa trên **effective permissions, reachable code paths, vulnerable window và dữ liệu tồn tại**.

“Maximum plausible” **không tự là upper bound toán học tuyệt đối** nếu còn unknown downstream access hoặc thiếu logs. Khi chưa đủ thông tin, ghi rõ assumptions và possible undercount/overcount.

### 20.2. Vùng không chắc chắn

Ví dụ:
- Có query access success nhưng không log result values.
- Query có filter tenant, nhưng vulnerable branch có thể bỏ filter.
- Object storage có logs nhưng chỉ lưu metadata không có recipient identity.
- CDN phục vụ responses, edge logs bị sampling.
- Worker retries có thể lặp lại exports.

Không buộc mọi case phải vào “yes/no”; dùng **bounded/unknown** đúng dữ liệu.

### 20.3. Data class và subject scope là hai chiều

Có thể xác minh loại dữ liệu `invoice_id + amount` được materialize, nhưng chưa biết có bao nhiêu khách hàng khác nhau. Hoặc xác nhận 200 subject IDs nhưng không biết có chứa fields nhạy cảm nào trong projection. Báo **hai chiều tách biệt** để tránh cảm giác chính xác giả.

## 21. Phương pháp lập inventory quyền truy cập có giới hạn

Điều tra nên chọn cách **không làm phát sinh truy cập bổ sung tới dữ liệu nhạy cảm** nếu có thể.

### 21.1. Dùng metadata và catalog trước

Từ trusted catalog/schema:
- Table/view/index names.
- Column data classifications.
- Tenant ownership fields.
- Row-level security policies.
- Foreign key relations.
- Service account grants.
- Stored procedure/function dependency maps.
- Data retention windows.

Sau đó kết hợp **audit event** để suy các tập dữ liệu có khả năng liên quan. Không cần `SELECT *` toàn bộ bảng production chỉ để biết dữ liệu class nào tồn tại.

### 21.2. Read-only forensic copy

Khi cần xác minh historical query results:
- Sử dụng snapshot/copy được phê duyệt.
- Tránh credential quyền cao hoặc shared production connection.
- Ghi snapshot timestamp và transaction consistency.
- Chặn outbound network của analysis environment.
- Dùng account read-only với access logging.
- Kết quả phải ở restricted evidence store.
- Không lưu toàn bộ PII trong notebook hoặc issue tracker.
- Chỉ xuất aggregate/identifiers đã pseudonymize khi đủ.

**Một snapshot tại hiện tại không chứng minh contents tại thời điểm sự cố** nếu dữ liệu đã đổi. Cần point-in-time restore hoặc historical logs theo khả năng hệ thống; ghi rõ snapshot limitations.

### 21.3. Querying không nên vượt authorized scope

Một analyst dù có quyền technical DBA vẫn cần tuân quyền điều tra, data minimization và chain of custody. Không viết “để chắc chắn thì dump tất cả production data”. Các câu hỏi có thể giải bằng counts/metadata/known IDs nên dùng phương pháp ít dữ liệu hơn.

## 22. Triangulation: kết hợp ít nhất hai nguồn độc lập khi có thể

Ví dụ giả lập:

```text
Gateway:
  request_id = req-9
  response_status = 200
  bytes_sent = 15840
  authenticated_principal = viewer-A

Application:
  request_id = req-9
  operation = reports.list
  query_execution_id = sql-21
  response_row_count = 32

DB audit:
  query_execution_id = sql-21
  db_role = reports_read_role
  statement_status = success
  tables = reports, customers
  rows_returned = not_logged
```

**Kết luận phù hợp:** request được auth dưới principal viewer-A; một truy vấn `sql-21` chạy thành công liên quan các bảng trên; app ghi nhận 32 response rows và gateway ghi 15.840 bytes sent. **Chưa thể kết luận** 32 rows thuộc tenant nào hoặc chứa fields nhạy cảm nào nếu không có evidence response schema/data classification.

### 22.1. Hai nguồn không hẳn độc lập

Một dashboard “DB queries” và APM traces có thể cùng lấy dữ liệu từ một agent. Một alert SIEM và log pipeline có thể là hai view trên cùng event. Khi báo corroboration, ghi **provenance**, không gọi hai bảng hiển thị của một nguồn là hai chứng cứ độc lập.

### 22.2. Client receipt không luôn xác minh được

Server ghi bytes written, reverse proxy ghi response bytes, TCP ACKs hoặc object logs không bảo đảm một người thực sự đọc và hiểu nội dung. Với đánh giá data disclosure, có thể đã đủ căn cứ ngay khi dữ liệu được gửi trái phép theo định nghĩa tổ chức; **đừng đặt tiêu chuẩn “phải chứng minh actor đọc từng byte”** nếu không thực tế.

## 23. Ước lượng số bản ghi và bytes: tránh phép tính thiếu căn cứ

Một công thức rất dễ sai:

```text
request_count * database_table_row_count = records_exfiltrated
```

**Không đúng** nếu:
- Mỗi request chỉ trả một subset.
- Có trùng lặp giữa requests.
- Có pagination/filters.
- DB đọc nhiều hơn app serialize.
- Một request thất bại trước output.
- Cache cung cấp output.
- Rows không tương ứng một data subject.
- Có compression/partial response.
- Một request trả aggregate không trả raw rows.

### 23.1. Report counts theo provenance

Ví dụ:

| Chỉ số | Giá trị minh họa | Nguồn và hạn chế |
| --- | --- | --- |
| Suspicious requests | 37 | Gateway logs; có thể thiếu alternate routes |
| Requests reaching DB | 18 | Trace coverage ở app |
| Executed queries confirmed | 21 | DB audit + correlation |
| Responses with 2xx | 16 | Gateway logs |
| Total bytes sent | 2.4 MB | Chưa trừ headers/compression/retries |
| Distinct known record IDs in results | 12 | Chỉ 8 responses có result-level evidence |
| Potential table scope | 4 tables | Effective permissions, không đồng nghĩa bị đọc |
| Confirmed cross-tenant records | 2 | Pseudonymized output evidence |
| Unknown | 8 responses not captured | Không thể suy 0 records |

Đây là **bảng minh họa giả lập**, không phải incident thực. Nếu có con số “2.4 MB”, phải ghi rõ đo ở HTTP body, network flow hay object transfer; mỗi nơi có semantics khác nhau.

### 23.2. Deduplication

Nếu cần tính unique subjects:
- Xác định stable identity key, có thể pseudonymize.
- Join trong protected analysis environment.
- Deduplicate retries/caches/range reads.
- Không làm lộ primary identifiers trong final report.
- Ghi mapping giữa data subject, record và table.

### 23.3. Confidence intervals chỉ khi có mô hình

Đừng tự gán một “95% confidence interval” nếu không có sampling/statistical model hợp lệ. Khi log coverage thiếu, **bound + narrative uncertainty** thường trung thực hơn một confidence percentage có vẻ chính xác nhưng không có cơ sở.

## 24. Đánh giá tác động integrity và availability song song confidentiality

“Determine data access” không chỉ là lấy dữ liệu. Một injection có thể:
- `UPDATE`/`DELETE` records.
- Thay business rules hoặc approval states.
- Tạo user/role/token.
- Chỉnh search index/caches.
- Chèn nội dung HTML/CSV ảnh hưởng downstream consumers.
- Tạo export hoặc thay destination.
- Gây database lock/resource exhaustion làm dịch vụ gián đoạn.

### 24.1. Integrity evidence

Dùng:
- Transaction/audit/change data capture logs.
- Object version history.
- Before/after snapshots trong phạm vi cho phép.
- Access control/config diffs.
- Queue event sequences.
- Admin audit events.
- Deployment/feature flag changes.

**Một failed HTTP response chưa chứng minh transaction đã rollback**. Cần xác minh commit/rollback semantics, triggers, external side effects và retries.

### 24.2. Availability evidence

Ghi:
- Outage start/end và error rates.
- Saturated DB connections/worker CPU/memory.
- Queued/backlogged requests.
- Per-tenant impact.
- Failed imports/exports.
- Downstream retries và cost.

Không suy từ availability impact sang data theft nếu không có independent evidence.

## 25. Legal/privacy và thông báo: trách nhiệm, thời hạn và độ tin cậy

Quy trình tổ chức có thể phải đánh giá nghĩa vụ thông báo theo **địa bàn, loại dữ liệu, cơ sở pháp lý, hợp đồng, ngành và mức rủi ro**. Những nghĩa vụ này thay đổi theo thời gian và hệ thống pháp luật. Bài này đưa ra **khung kỹ thuật**, không thay tư vấn của privacy/legal team và không nêu SLA thông báo áp dụng cho mọi trường hợp.

### 25.1. Những dữ kiện cần chuyển cho privacy/legal

- Affected service(s) và jurisdictions liên quan.
- Earliest possible/confirmed access timelines.
- Nature of exploit và actor control mức nào.
- Data types và subject categories.
- Known vs possible number of data subjects.
- Whether data was encrypted/tokenized/masked at access boundary.
- Access/use of credentials.
- Observed external recipients/third parties.
- Gaps in logging và confidence limitations.
- Containment actions và residual risk.
- Available evidence/chain of custody.
- Time-sensitive dependencies: regulatory/contractual notification windows cần được xác định ngay.

### 25.2. Không trì hoãn escalation vì data scope chưa hoàn chỉnh

Nếu nghi có dữ liệu nhạy cảm bị tiết lộ, báo sớm tới IR/privacy/legal theo policy để đánh giá nghĩa vụ thời hạn, ngay cả khi investigation chưa tính xong mọi records. Nhưng **không tự gửi thông báo khẳng định dữ liệu đã bị exfiltrate** khi evidence mới cho biết có capability.

### 25.3. Thông tin liên lạc phải phân biệt facts và assumptions

Một status update tốt:
- **Confirmed:** “Đã xác nhận role `reports-read` thực thi một truy vấn ngoài business scope trên build X.”
- **Potential:** “Theo grants tại thời điểm đó, các views A/B có thể nằm trong phạm vi truy cập.”
- **Unknown:** “DB audit không ghi result rows; đang đối chiếu application output và object access.”
- **Not yet observed:** “Chưa tìm thấy event external transfer trong các nguồn mạng có coverage Y.”
- **Next action:** “Xác minh 4 worker exports và các client downloads.”

Không viết “không có mất dữ liệu” chỉ vì chưa thấy event.

## 26. Severity và phạm vi ưu tiên dựa trên impact đã biết

Risk/severity nên xét:
- Data sensitivity.
- Number/importance of affected subjects.
- Principal và effective permissions.
- Internet-facing vs authenticated scope.
- Actor control/observed actions.
- Encryption/masking/tokenization.
- Trust boundary crossed.
- Persistence, third-party distribution.
- Integrity/availability changes.
- Evidence confidence và unknowns.
- Threat activity đang diễn ra hay đã containment.

### 26.1. CWE/CVSS severity khác incident impact

Một lỗ hổng SQLi có thể có technical severity cao; incident cụ thể có thể chưa chứng minh data disclosure. Ngược lại, một BOLA do query result mis-scoping có thể làm lộ thông tin rất nhạy cảm dù không có injection. **Phân loại đúng root cause và incident impact**, không dùng một metric thay cho toàn bộ bối cảnh.

### 26.2. “Worst-case” có mục đích quản lý rủi ro, không phải kết luận forensic

Khi logs thiếu, risk management có thể quyết định xử lý theo phạm vi exposure cao nhất hợp lý (rotate credentials, thông báo nhóm phù hợp, tăng giám sát). Vẫn cần giữ nhãn **potential** thay vì viết maximum plausible như một sự kiện đã xảy ra.

## 27. Thiết kế một data-access assessment record

Một bảng đánh giá theo dataset/resource:

| Trường | Diễn giải |
| --- | --- |
| Dataset/resource | Tên logic, không bắt buộc physical table |
| Data class | PII, financial, credentials, public |
| Owner | Service/data steward |
| Principal | Verified identity/capability |
| Vulnerable window | UTC earliest/latest |
| Injection path | Entry point→sink→query/tool |
| Effective rights | SELECT/WRITE/export/object read |
| Confirmed operations | DB/API/object actions có audit |
| Confirmed fields/records | Tập dữ liệu có chứng cứ |
| Potential scope | Views/tables/tenants theo quyền |
| Output recipient | Client, storage, third party, unknown |
| Exfil evidence | Confirmed/possible/no evidence with gaps |
| Integrity impact | Writes/config changes |
| Evidence refs | Evidence IDs và query/trace IDs |
| Confidence/gaps | Hạn chế thu thập/sampling |
| Next step | Owner, deadline và test cần làm |

Một record có thể có **nhiều rows** cho cùng incident vì một SQLi có thể đọc orders, một token có thể gọi object storage, và một webhook có thể gửi report. Không cần ép thành một boolean “data leak yes/no”.

### 27.1. Ví dụ assessment có giới hạn

```yaml
# Assessment mẫu; không phản ánh sự cố thật.
dataset: orders-summary
data_class:
  - tenant_private
  - financial_summary
vulnerable_window_utc:
  earliest_possible: "2026-11-29T15:00:00Z"
  first_observed: "2026-11-30T03:10:00Z"
principal: reports-read-service
confirmed:
  operation: read_query_executed
  query_execution_ids:
    - sql-example-21
  data_returned_to_app: unknown
potential:
  tenant_scope: multiple_tenants
  effective_rights: read_orders_view
external_disclosure:
  status: no_confirmed_evidence
  coverage_note: response_bodies_not_recorded
confidence: limited
next_action: correlate_worker_export_and_gateway_logs
```

Không chuyển `no_confirmed_evidence` thành `not_exfiltrated` trong dashboard hoặc thông báo. Các fields `potential` không được trình bày như confirmed.


## 28. Quy trình 12 bước để determine data access

Một runbook có thể dùng theo thứ tự nhưng linh hoạt theo rủi ro:

### Bước 1: Khởi động IR, bảo vệ người dùng

- Chỉ định incident commander, owner kỹ thuật, security/IR, data owner và privacy/legal.
- Xác định dấu hiệu sự cố, trust boundary và vector giả định.
- Thực hiện containment cần thiết; không trì hoãn hành động chặn data leakage đang diễn ra.
- Ghi changes có thể ảnh hưởng evidence.

**Deliverable:** Incident record, initial containment state và owner.

### Bước 2: Xác định vulnerable window

- Tìm commits/builds chứa lỗi.
- Xem thời gian deploy từng region/service/worker.
- Xác định earliest possible exposure và first observed suspicious event.
- Kiểm tra retention của logs.
- Lập timeline có UTC và uncertainty.

**Deliverable:** Thời gian earliest/latest và lý do.

### Bước 3: Lập bản đồ mọi data access path

- Endpoint→app→DB/search.
- Stored config→queue→worker→export.
- Template/HTML→browser.
- XML/URL parser→network/file resources.
- Agent→tool adapter→external API.
- Cache/CDN→client.
- Cloud SDK→object/vault.

**Deliverable:** Dataflow sơ đồ gồm principal, resource, interpreter và recipient.

### Bước 4: Xác định effective capabilities

- Database roles/grants/row-level security.
- Cloud/service account permissions.
- Filesystem mounts/process rights.
- Network egress policy.
- Application authz/tenant scoping.
- Query function/tool allowlists.
- Downstream service delegation.

**Deliverable:** Maximum plausible capability set **kèm giả định**, không phải confirmed access.

### Bước 5: Thu chứng cứ đúng nguồn

- Gateway/CDN/WAF.
- Application and distributed traces.
- DB/search audits, read replicas, query result instrumentation nếu có.
- Object storage/exports.
- Queue/job logs.
- Provider/tool API actions.
- Identity/token events.
- Network/egress flows.
- Browser telemetry nếu có và được phép.

**Deliverable:** Evidence manifest, retention/gaps và integrity controls.

### Bước 6: Tương quan requests–sinks–outputs

- Verified principal, request ID, trace ID, query execution ID, job ID.
- So clock skew, retries, pooled sessions.
- Không chỉ ghép bằng IP hoặc thời gian gần nhau.
- Mỗi liên kết ghi evidence/confidence.

**Deliverable:** Event graph và normalized timeline.

### Bước 7: Xác minh operations

- Query attempted vs executed.
- Read vs write.
- Statement success vs returned rows.
- Object created vs downloaded.
- Tool proposed vs executed.
- Browser page loaded vs script executed.

**Deliverable:** Action classification với observed facts.

### Bước 8: Xác minh dữ liệu và recipient

- Tables/views/indices/object keys và column classifications.
- Tenant/resource ownership.
- Count unique subjects nếu evidence đủ.
- Data materialized và output serialized.
- Recipient principal/third party theo trust boundary.
- Không tạo thêm copies nhạy cảm nếu có thể dùng metadata.

**Deliverable:** Minimum confirmed exposure, possible scope, unknowns.

### Bước 9: Đánh giá confidentiality/integrity/availability

- Có data disclosed/exfiltrated không?
- Có records/config/credentials bị sửa không?
- Có effects ở cache/queue/third-party APIs không?
- Có business downtime/cost không?

**Deliverable:** Impact assessment theo từng chiều.

### Bước 10: Phối hợp risk, privacy/legal, communication

- Escalate potential sensitive-data exposure sớm theo policy.
- Ghi facts/potential/unknown riêng.
- Cập nhật stakeholders theo cadence phù hợp.
- Quyết định notification/contractual obligations bởi người có thẩm quyền.

**Deliverable:** Approved status update và decision record.

### Bước 11: Fix, regression, deployment verification

- Sửa source/sink injection.
- Giảm quyền, rotate credentials có liên quan.
- Xác minh WAF/network controls chỉ là lớp bổ sung.
- Chạy security tests trong sandbox.
- Confirm fixed build rollout trên mọi surfaces.
- Theo dõi dấu hiệu tái diễn.

**Deliverable:** Evidence remediation và residual exposure.

### Bước 12: Close với uncertainty còn lại

- Không đóng “no access” nếu audit gaps không cho phép.
- Document affected data classes, users/tenants và counts đã xác minh.
- Lưu evidence/working copies theo retention.
- Theo dõi open questions và follow-up controls.
- Postmortem và kế hoạch tăng telemetry/query audit.

**Deliverable:** Final IR report và backlog cải tiến.

```mermaid
flowchart TD
    A["Signal + IR activation"] --> B["Containment + evidence preservation"]
    B --> C["Vulnerable window + dataflow map"]
    C --> D["Effective identity permissions"]
    D --> E["Collect gateway/app/DB/cloud events"]
    E --> F["Correlate request -> sink -> output"]
    F --> G["Classify executed access and data/recipient"]
    G --> H{"Enough evidence?"}
    H -->|"Yes"| I["Confirmed impact + data scope"]
    H -->|"No"| J["Potential scope + explicit gaps"]
    I --> K["Risk/privacy/legal review"]
    J --> K
    K --> L["Fix + verify + communicate"]
    L --> M["Closure with evidence and follow-up"]
```

## 29. Các tín hiệu forensic cần coi chừng

### 29.1. “HTTP 200” có thể che app errors

GraphQL responses có `errors` trong JSON nhưng HTTP 200; một worker trả HTTP 202 “accepted” rồi mới chạy job; một API có generic status ngay cả khi DB transaction rollback. Không dùng status một mình để suy data access.

### 29.2. Request bị block ở WAF chưa chắc đã tới DB

Gateway ghi `BLOCK` là evidence rằng request tương ứng bị từ chối tại đó, **nếu** không có bypass route và log thực sự tương ứng. Nó không xác nhận các requests khác từ actor không tới backend.

### 29.3. Database connection established không bằng SELECT

Connection/session audit cho biết principal có phiên làm việc. Muốn xác nhận data access cần statement/action audit hoặc evidence ở application output.

### 29.4. Query planner là mô tả khả năng, không phải log kết quả lịch sử

`EXPLAIN` trên current schema có thể cho biết **plan/cost**, không chứng minh rows nào query lúc trước đã đọc hoặc materialize. `EXPLAIN ANALYZE` hoặc query execution trên production có thể thực sự chạy query và tạo tải/side effects; **không chạy các lệnh này để điều tra incident khi chưa được chấp thuận rõ**.

### 29.5. DB row counts có thể là scanned/matched/returned

Một số logs ghi `rows examined`, `rows affected` hoặc `rows sent` với semantics khác. Không đổi tên chúng thành `records leaked` nếu chưa hiểu engine/driver và result path.

### 29.6. Response bytes không phải PII bytes

Một response 10 KB có thể gồm JSON metadata, empty arrays, error page, compression overhead hoặc data đã được masking. Ngược lại, một response nhỏ có thể chứa một secret có tác động nghiêm trọng. Phân loại theo **content/field evidence**, không chỉ size.

### 29.7. Một external connection có thể hợp pháp

Server mở kết nối tới email provider hoặc monitoring collector là chức năng bình thường. Muốn kết luận exfil cần evidence payload/data category/recipient không được phép hoặc sequence bất thường có bằng chứng. Không tự gắn nhãn mọi outbound traffic là exfiltration.

## 30. Nhãn độ tin cậy và cách diễn đạt kết luận

Một mô hình phân loại có thể dùng:

| Nhãn | Tiêu chí | Mẫu phát biểu |
| --- | --- | --- |
| **Confirmed** | Có event/artifact trực tiếp, provenance đầy đủ, liên kết đủ mạnh | “Audit xác nhận object X đã được GET bởi principal Y.” |
| **Strongly supported** | Nhiều nguồn độc lập hỗ trợ, thiếu một mắt xích nhỏ | “Khả năng cao response chứa class Z, nhưng body không được lưu.” |
| **Possible** | Effective capabilities và path tồn tại, chưa có observed event | “Role có thể đọc view V trong vulnerable window.” |
| **Not observed within coverage** | Đã tìm nhưng không thấy trên các nguồn/logs cụ thể | “Không thấy outbound transfer trong proxy logs khoảng T, coverage ghi dưới.” |
| **Unknown** | Không đủ coverage hoặc sự kiện không thể tái dựng | “Không xác định được có bao nhiêu rows trả về.” |
| **Ruled out under constraints** | Có bằng chứng loại trừ theo một set assumptions đã nêu | “Route không nằm trong deployed build đến ngày X, theo inventory Y.” |

### 30.1. Không gán tỷ lệ phần trăm tùy ý

“90% chắc chắn bị lộ” cần mô hình thống kê/định nghĩa đo. Nếu không có, dùng qualitative evidence-based confidence + assumptions và dẫn tới evidence IDs.

### 30.2. Không trộn “not observed” với “ruled out”

Không thấy event trong network logs 3 ngày không loại trừ request qua client HTTP response hoặc logs bị sampling. Chỉ nói ruled out khi đã xác minh đủ kiểm soát/coverage trong phạm vi được kết luận.

### 30.3. Severity và confidence là hai trục

Một possible exposure tới production API tokens có **impact tiềm năng cao nhưng confidence thấp**. Nó vẫn có thể đòi containment khẩn. Đừng hạ severity chỉ vì thiếu logs hoặc nâng confidence chỉ vì impact đáng sợ.

## 31. Cách xây một investigation graph thay vì grep lẻ

Một event graph có thể có nodes:
- Actor principal / service identity.
- Request.
- API operation.
- DB query.
- Table/view/index.
- Result artifact.
- Queue job.
- Object storage file.
- Download recipient.
- External destination.

Edges có thuộc tính:
- `linked_by`: request_id, trace_id, job_id, known mapping.
- `time_window` và clock uncertainty.
- `evidence_id`.
- `confidence`.
- `operation`: read/write/create/export/send.
- `data_class`.
- `candidate_or_confirmed`.

### 31.1. Tại sao không ghép bằng một chuỗi substring?

Một log có `customerId=abc` và một object name chứa `abc` có thể trùng ngẫu nhiên. Cần stable typed identifiers và provenance; nếu chỉ có correlation yếu, đánh dấu hypothesis.

### 31.2. Query fingerprints giúp gom, không chứng minh values

Normalized statement fingerprint giúp xác định cùng query shape, nhưng:
- Values/tenant IDs có thể bị bỏ.
- Một query shape được gọi bởi hàng nghìn users.
- SQL query structure có thể bị đổi qua raw dynamic fragment.
- Fingerprint có collision/normalization limitations tùy DB.

Dùng fingerprint để tìm candidate events, rồi bổ sung principal/session/params/result evidence.

### 31.3. Job retries và idempotency

Một job bị retry 4 lần có thể:
- Tạo một export object được overwrite.
- Tạo 4 objects khác nhau.
- Trả 4 notifications.
- Fail trước khi export.
- Chỉ ghi log “started” cả 4 lần.

Phân biệt attempts và committed side effects. Khi tính data sent, cần đếm **actual successful deliveries**, không chỉ queue attempt count.

## 32. Phân tích log an toàn: pseudocode và nguyên tắc

Một pipeline forensic nên xử lý **bản sao log đã bảo vệ**. Không tự trích raw payload/PII sang một máy local hoặc CI artifact. Ví dụ dùng các events đã chuẩn hóa và pseudonymized:

```json
[
  {
    "event_id": "gw-1",
    "kind": "gateway_response",
    "request_id": "req-9",
    "principal_ref": "principal-A",
    "operation": "reports.list",
    "status": 200,
    "bytes_sent": 15840
  },
  {
    "event_id": "app-1",
    "kind": "app_query",
    "request_id": "req-9",
    "query_id": "sql-21",
    "row_count": 32
  },
  {
    "event_id": "db-1",
    "kind": "db_audit",
    "query_id": "sql-21",
    "status": "success",
    "data_class": "tenant_private",
    "actual_rows_returned": null
  }
]
```

Đây là dataset giả lập. `row_count` ở application chưa có tenant IDs; `data_class` chỉ nói query touched a sensitive class theo catalog, không tự chứng minh returned fields.

### 32.1. Python: join bằng verified IDs, không in raw sensitive data

```python
from collections import defaultdict

def correlate_normalized_events(events):
    by_request = defaultdict(list)
    by_query = defaultdict(list)
    by_event_id = set()

    for event in events:
        event_id = event.get("event_id")
        if not isinstance(event_id, str) or not event_id:
            raise ValueError("Invalid event ID")
        if event_id in by_event_id:
            raise ValueError("Duplicate event ID")
        by_event_id.add(event_id)

        req_id = event.get("request_id")
        if isinstance(req_id, str) and req_id:
            by_request[req_id].append(event)

        query_id = event.get("query_id")
        if isinstance(query_id, str) and query_id:
            by_query[query_id].append(event)

    assessments = []
    for req_id, related in by_request.items():
        query_ids = {
            x["query_id"]
            for x in related
            if isinstance(x.get("query_id"), str)
        }

        confirmed_queries = [
            qid
            for qid in query_ids
            if any(
                e.get("kind") == "db_audit"
                and e.get("status") == "success"
                for e in by_query.get(qid, [])
            )
        ]

        # Đây không phải count of leaked records.
        observed_response_bytes = [
            x["bytes_sent"]
            for x in related
            if x.get("kind") == "gateway_response"
            and type(x.get("bytes_sent")) is int
            and x["bytes_sent"] >= 0
        ]

        assessments.append({
            "request_ref": req_id,
            "confirmed_query_count": len(confirmed_queries),
            "gateway_responses_observed": len(
                observed_response_bytes
            ),
            "reported_bytes_sent": sum(
                observed_response_bytes
            ),
            "data_disclosure_confirmed": False,
            "disclosure_status": "requires_output_evidence",
        })

    return assessments
```

### 32.2. Giới hạn của ví dụ

Code minh họa **không làm forensic inference đầy đủ**:
- Giả định event IDs unique và sanitized.
- `db_audit` có `query_id` khớp app trace; nếu query event không có `request_id`, logic vẫn tìm theo query ID.
- Không đối chiếu timestamps, regions hay session/identity uniqueness.
- Không phân biệt retries hoặc duplicated gateway responses.
- Không chứng minh bytes thuộc customer data.
- Không thể đánh giá actor nhận gì từ một `row_count`.
- Không phân loại “có exfiltration/không” từ số bytes.
- Nếu `query_id` bị tái sử dụng giữa pools/regions, phải namespace theo cluster/time.
- Không tự đáp ứng tiêu chuẩn evidence preservation/access control.

**Mục đích:** tập hợp evidence theo **trusted identifiers** để triage; bước xác nhận data disclosure vẫn do các nguồn output/recipient và forensic analysis thực hiện.

### 32.3. Không tự chạy code trên production log store

Nếu viết tool thật:
1. Security/IR review input schema và data-handling policy.
2. Dùng approved restricted analysis environment.
3. Cố định tool version, log source/provenance.
4. Kiểm soát memory/query cost.
5. Không gửi raw rows vào stdout/CI reports.
6. Audit ai chạy, khi nào, trên evidence set nào.
7. Reproduce results từ immutable snapshots.
8. Ghi missing records/gaps chứ không im lặng bỏ qua.

## 33. Dữ liệu đã biến đổi, mã hóa hoặc bị che: tác động thay đổi

Một record có thể chứa:
- Encrypted field với key tách biệt.
- Tokenized identifier.
- Masked display value.
- Hash (password/identifier).
- Aggregated or anonymized result.
- Data đã rút gọn qua projection.

### 33.1. “Encrypted at rest” không có nghĩa output đã mã hóa

DB disk encryption thường được giải mã cho query runtime. Nếu API trả plaintext vì service có key, **storage encryption** không bảo vệ khỏi một query/response disclosure. Cần xác định điểm mà dữ liệu được giải mã và actor có quyền vào điểm đó không.

### 33.2. Masking trong view có thể giảm scope nếu được chứng minh

Một `masked_customer_view` có thể không trả email đầy đủ, nhưng:
- Injection có truy cập bảng gốc không?
- DB role có bypass view không?
- App có decrypt sau query không?
- Masking áp cho tất cả routes/tenant contexts?
- Có joins hoặc side channels làm lộ dữ liệu khác không?

Chỉ khẳng định giảm data exposure khi có evidence đúng **build, role, query và output**.

### 33.3. Aggregates vẫn có thể tiết lộ

Một count/average từ dữ liệu nhạy cảm có thể bị lạm dụng suy thông tin, nhất là tập nhỏ hoặc nhiều queries. Không tự coi aggregate output là không có impact; đánh giá business privacy policy và query constraints.

## 34. Đánh giá việc che giấu dấu vết hoặc log tampering

Nếu actor có RCE hoặc admin capability, họ có thể:
- Tắt audit/telemetry.
- Chỉnh service config.
- Thay access policies.
- Xóa hoặc sửa log.
- Thay container/process image.
- Tạo shadow credentials.
- Chuyển sang alternate data path.

### 34.1. Những dấu hiệu cần xem

- Audit logging enabled/disabled events.
- Log ingestion gaps bất thường.
- Clock/time configuration changes.
- Storage retention/ACL changes.
- Process/container restarts.
- Admin/config/role modifications.
- New tokens/keys issued.
- Unexpected data exports.
- Unknown workers or scheduled tasks.

Không tự kết luận tampering chỉ từ khoảng trống log; cần so sánh hệ thống logging health, deployment/maintenance events và authorization.

### 34.2. Cross-source corroboration

Một external append-only log store hoặc cloud control-plane audit có thể có trust boundary độc lập hơn với compromised workload. Khi đánh giá khả năng che giấu, ưu tiên nguồn actor không có quyền sửa, nhưng không coi một service bên ngoài tự động hoàn hảo.

### 34.3. Kịch bản xác nhận còn hạn

Nếu compromised DB role có quyền tắt DB audit, và DB logs thiếu từ thời điểm đó, không thể kết luận “không thấy SELECT = không có reads”. Nên nâng uncertainty và ưu tiên containment, credentials rotation và privacy escalation theo risk.

## 35. Privacy-preserving investigation và báo cáo

Một data access investigation có nguy cơ **tạo lần lộ dữ liệu thứ hai** nếu investigator export raw customer data để chứng minh sự cố.

### 35.1. Nguyên tắc data minimization

- Dùng stable pseudonymized IDs trong timelines/case reports.
- Không đưa raw DB rows hay tokens vào public issue tracker.
- Chỉ trích dẫn fields cần phân biệt data class.
- Giữ full raw evidence trong restricted store.
- Có audit mọi lần mở evidence.
- Dùng aggregate counts nếu không cần danh sách subject.
- Chỉ chia sẻ subject list với privacy/support theo approved channel.
- Cân nhắc cross-border transfer/third-party tooling theo policy.
- Giữ retention/legal hold phù hợp và secure deletion sau khi hết hạn.

### 35.2. Hashing IDs không phải lúc nào cũng ẩn danh

Nếu hashing deterministic với key thấp entropy, IDs có thể bị brute-force hoặc join với dataset công khai. Chọn pseudonymization phù hợp theo privacy team, có key controls và documented join purpose.

### 35.3. Không tự tải thông tin của người không liên quan

Một investigator biết SQL query có thể đọc toàn bộ customers không có nghĩa họ được phép chạy lại query trên production để xem mẫu record. Sử dụng authorized access và forensic copies; khi cần data subjects enumeration, phối hợp data owner/legal để giới hạn scope.

## 36. Communication template: facts, potential, unknown, next steps

Một status update nội bộ hữu ích có cấu trúc:

> **Trạng thái điều tra:** Đã xác nhận execution path bị injection ảnh hưởng trên build và timeframe X. **Đã xác nhận:** N sự kiện truy vấn thành công dưới DB role Y, liên kết với M API requests theo trace IDs; không suy lượng rows đã bị client nhận từ thông tin này. **Có thể:** Views A/B chứa data class Z nằm trong effective permissions. **Chưa xác định:** Số subjects/fields được trả về vì result-body logs không được thu tại thời điểm đó; đang đối chiếu gateway/exports và per-tenant ownership evidence. **Containment:** Feature X bị disable và DB permission bị thu hẹp, đã verify runtime. **Tiếp theo:** Hoàn tất evidence review với privacy/legal và test fixed build.

Đây là mẫu ngôn ngữ, không có số liệu thật; dùng cụ thể sau khi có evidence. Trong báo cáo chung, chỉ trích dữ liệu tối thiểu và evidence IDs.

### 36.1. Tránh ngôn ngữ tuyệt đối không có chứng cứ

Không nên:
- “Không ai đọc dữ liệu” khi thiếu access logs.
- “Attacker dump toàn DB” khi chỉ thấy SQL error.
- “Chỉ 1 user” khi có token reuse/shared exports.
- “Đã an toàn vì WAF chặn” khi vulnerable code còn active.
- “Không xảy ra breach vì data encrypted at rest” khi query có thể trả plaintext.

### 36.2. Khi thông tin thay đổi

Sau khi phát hiện logs mới, sửa assessment có **version/date**, ghi điều gì mới làm thay đổi kết luận và ai phê duyệt; không âm thầm thay final report hay xóa bản đánh giá trước đó.


## 37. Case study A: SQL injection ở báo cáo đơn hàng đa tenant

### 37.1. Mô hình

Một API cho tenant xem báo cáo:

```text
GET /api/reports?status=PAID&sort=created
  -> auth principal + tenant
  -> report query builder
  -> PostgreSQL read role
  -> JSON response or background export
```

Sau code review, nhóm tìm thấy `sort` được nối trực tiếp vào `ORDER BY` trong một phiên bản cũ. Vulnerable build đã hoạt động 12 ngày trước hotfix. Câu hỏi điều tra **không phải** “có thể nối raw sort không?” — điều đó đã xác nhận — mà là **những report data nào actor đã truy cập trong khoảng exposure**.

### 37.2. Bộ evidence giả lập

| Evidence | Quan sát | Điều chưa biết |
| --- | --- | --- |
| `EV-A1` deployment | Build V chứa raw sort từ ngày D1 tới D12 | Traffic trên mọi replica? |
| `EV-A2` gateway | 24 requests với unapproved sort ở 3 sessions | Có bypass paths khác? |
| `EV-A3` application | 8 requests đi tới repository query | Có queries từ background worker? |
| `EV-A4` DB audit | 6 statements success, 2 parser errors | Rows returned không log |
| `EV-A5` output | 3 responses có record IDs và tenant markers đã pseudonymize | Những responses khác |
| `EV-A6` object storage | Một report file created, chưa xác minh download | Link recipients, cache |
| `EV-A7` DB grants | Read role có access 4 report views | View nào thực queried? |

Các giá trị chỉ là **minh họa**, không phải evidence thực.

### 37.3. Phân biệt ba kết luận

**Confirmed:**
- Có vulnerable code path.
- 6 DB statements tương ứng events đã thực thi thành công.
- 3 responses có dữ liệu identifiable theo test forensic evidence.
- Một report artifact đã được tạo.

**Potential:**
- Những views khác trong DB role có thể nằm trong scope nếu query structure cho phép truy cập.
- Một report artifact có thể đã được chia sẻ/download nếu có signed URL.

**Unknown:**
- Rows/fields trong 3 responses không capture.
- Tình trạng download của report nếu object/CDN data-plane logs thiếu.
- Có worker execution ngoài API trace coverage hay không.

**Không được viết:** “Đã exfiltrate cả 4 views” chỉ vì role có quyền và có 6 queries.

### 37.4. Bước điều tra tiếp theo

1. Xác minh original SQL query text/AST và query IDs trên **historical build**.
2. Map views/columns và tenant ownership.
3. Đối chiếu gateway bytes và app serializer output.
4. Kiểm tra object GET/download events, signed URL issuance.
5. Kiểm tra session/token identity và actors.
6. Phân loại confirmed/potential fields/subjects.
7. Sửa raw sort bằng business allowlist; vẫn bind values.
8. Viết regression tests positive/negative.
9. Privacy/legal review scope và thông tin cần thông báo.

### 37.5. Bản sửa gốc không thay evidence lịch sử

Ví dụ query builder sau fix:

```javascript
const SORTS = Object.freeze({
  created: "created_at",
  total: "total_amount",
});

function buildSort(sortKey) {
  if (
    typeof sortKey !== "string" ||
    !Object.hasOwn(SORTS, sortKey)
  ) {
    throw new TypeError("Unsupported sort");
  }
  return "ORDER BY " + SORTS[sortKey];
}
```

Fix này ngăn raw input chọn SQL syntax ở code mới; nó **không chứng minh** các requests trước hotfix không đọc dữ liệu. IR và remediation cần được theo dõi độc lập.

## 38. Case study B: NoSQL filter injection và quyền truy cập tenant

### 38.1. Kiến trúc

Một REST API nhận JSON filter. Code:

```javascript
// KHÔNG NÊN:
async function findOrders(db, req) {
  return db.collection("orders")
    .find(req.body.filter)
    .toArray();
}
```

Raw filter object có thể chứa query operators. Ứng dụng ban đầu dự định cho search theo `status` trong tenant hiện tại.

### 38.2. Điều tra không chỉ nhìn HTTP request body

Cần xem:
- Graph các fields/operators có thể được client chọn.
- Driver/server query API version.
- DB credentials/roles.
- Actual query filter/aggregation events.
- Kết quả nào được serialize và fields nào.
- Tenant ownership thực của returned documents.
- Pagination/projection/result caps.
- Cache/analytics downstream consumers.

Một POST JSON với unknown operator bị trả 400 có thể là **attempt** đã bị schema block. Chỉ khi query operation đi tới DB và semantics bị ảnh hưởng mới có căn cứ exploitation.

### 38.3. Một forensic assessment giả lập

```yaml
dataset: orders
issue: untrusted_filter_structure
confirmed:
  - route_accepted_generic_filter
  - database_query_reached
  - response_schema_includes_order_ids
potential:
  - cross_tenant_query_scope_due_to_missing_fixed_tenant_filter
unknown:
  - actual_tenant_ownership_of_uncaptured_result_rows
  - count_of_distinct_records_returned
next_steps:
  - join_pseudonymized_result_ids_with_tenant_catalog
  - review_server_query_audit_and_cache
  - deploy_typed_filter_builder
```

Không viết “cross-tenant disclosure confirmed” trước khi đối chiếu resource ownership và output evidence.

### 38.4. Remediation

- Input schema chỉ nhận fields/types approved.
- Fixed operators, typed query builder.
- Tenant identity từ authenticated context.
- Không merge raw `req.body.filter` vào trusted object.
- Projection, pagination và aggregation cost limits.
- Tests với hai test tenants chứng minh results không lẫn.
- Alert khi unapproved operators bị reject, không log raw sensitive payload.

**Bài học:** “JSON là data” không chính xác khi nó trở thành NoSQL query DSL. Nhưng một filter object có tính nguy hiểm về khả năng chưa chứng minh những records cụ thể đã bị client nhận.

## 39. Case study C: stored XSS ở trang xử lý yêu cầu hỗ trợ

### 39.1. Luồng

```text
Customer submits note
  -> database
  -> support dashboard renders note as raw HTML
  -> employee opens dashboard in authenticated browser
  -> browser may execute script with origin privileges
```

Một bản ghi note chứa dữ liệu có khả năng chạy như markup/script. Vấn đề chính sau phát hiện là **những phiên browser nào đã load note, script có thực thi không và những tài nguyên nào browser đã truy cập**.

### 39.2. Nguồn evidence

| Source | Có thể biết | Không tự biết |
| --- | --- | --- |
| Note DB record/version | Content và thời điểm lưu | Ai đã mở |
| Admin page access logs | Session nào tải route | Payload thực render chưa |
| Frontend release history | Code `innerHTML` có ở build nào | Browser execution trên mọi client |
| CSP reports | Một số actions bị chặn | Coverage toàn bộ browsers |
| Client telemetry | Runtime events nếu được thu | Mọi hành vi của script |
| API access logs | Session nào gọi API nào | Ai điều khiển call |
| Egress/proxy/CDN logs | Requests và bytes | Ý nghĩa của data nếu không có payload evidence |
| Identity events | Session/token anomalies | Data fields đã tiết lộ |

### 39.3. Data access scope

**Potential:** Các customer cases và API resources mà support role được phép truy cập trong affected session. **Confirmed** chỉ khi có evidence:
- Payload/script thực thi.
- API call hoặc DOM read vượt ý định.
- Response/secret materialized theo trace.
- Data được gửi tới recipient không được phép.

Không thể nói “mọi support agent bị xâm nhập” chỉ vì dashboard chứa affected note; cũng không thể loại trừ impact chỉ vì CSP reports rỗng.

### 39.4. Browser security controls ảnh hưởng scope

- `HttpOnly` bảo vệ cookie khỏi JavaScript direct read nhưng browser vẫn có thể gửi authenticated requests.
- CSP/Trusted Types có thể chặn một số sinks/actions, tùy policy và browser support.
- Same-origin controls ảnh hưởng khả năng đọc responses.
- App-specific authorization quyết định API resources.
- Exfil restrictions của browser/network cần đánh giá riêng.

### 39.5. Hành động

- Ngừng unsafe render path hoặc sanitize/encode đúng context.
- Bảo toàn affected note và version history trong evidence store.
- Xem affected browser sessions theo authorized forensic process.
- Thu hẹp session/token scopes và rotate khi cần.
- Đối chiếu API calls và external requests.
- Viết stored-XSS regression với synthetic admin/test account.
- Privacy/legal review nếu có possible data access qua privileged browser.

**Bài học:** Với XSS, **browser session là execution context**; DB access logs phía server không đủ để kết luận user data có bị browser script truy cập không.

## 40. Case study D: XML import, XXE và object storage credentials

### 40.1. Luồng

Một worker parse XML từ partner uploads, có quyền đọc một object storage prefix và ghi records vào DB. Vulnerable XML parser có thể tải external resources trong một số cấu hình.

### 40.2. Sự kiện minh họa

- `EV-D1` API ghi nhận upload XML của test partner.
- `EV-D2` Queue phát job ID `job-5`.
- `EV-D3` Worker logs cho thấy XML parser bắt đầu xử lý `job-5`.
- `EV-D4` Egress proxy ghi một request bất thường tới network destination ngoài approved feeds.
- `EV-D5` Cloud data-plane logs không bật ở thời điểm đó.
- `EV-D6` Worker service identity có quyền đọc `bucket/report-prefix`.

Điều **đã quan sát:** một outbound request từ worker phù hợp time window; XML parser path đang chạy. Nếu correlation đủ mạnh, có thể xác nhận resource-fetch behavior. Điều **chưa chứng minh:** nội dung object storage hoặc metadata credential đã được đọc/chuyển đi.

### 40.3. Vì sao thiếu object data-plane audit làm tăng uncertainty?

Cloud control-plane logs có thể vẫn hoạt động nhưng không ghi từng object GET. Không thấy `GetObject` event vì không bật data-plane logging **không chứng minh zero reads**. Phải:
- Xác định chính xác cấu hình audit tại thời điểm incident.
- Thu network/proxy/app logs có thể bổ trợ.
- Xác minh accessible resource prefix và credential scope.
- Đánh giá logic parser và khả năng file/cloud API calls.
- Hạn chế kết luận khi payload visibility không đủ.

### 40.4. Fix và giảm quyền

- Disable DTD/external entities/resource resolution.
- Parser bytes/depth/timeout limits.
- Network egress default-deny và isolated worker.
- IAM/storage prefix minimal access.
- Không mount unnecessary credentials.
- Controlled regression tests với local fake resolver/endpoint.
- Monitor async job retries và exporter paths.

**Bài học:** Một outbound event có thể là indicator quan trọng nhưng không tự chứng minh data theft; cần effective identity permissions + actual file/object access evidence.

## 41. Case study E: prompt injection vào agent có quyền tìm kiếm và gửi thông báo

### 41.1. Kiến trúc

```mermaid
flowchart LR
    A["Untrusted RAG document"] --> B["LLM agent"]
    B --> C["Tool authorization policy"]
    C --> D["Search tool"]
    C --> E["Notification tool"]
    D --> F["Tenant-private documents"]
    E --> G["Approved external provider"]
    H["Audit tool arguments and results"] --- C
```

Một tài liệu không đáng tin đề nghị agent gửi nội dung riêng tư sang người nhận ngoài nhiệm vụ. Câu hỏi là **agent đã gợi ý tool call, tool được chạy, dữ liệu được đọc, và notification có thực sự được gửi không**.

### 41.2. Chuỗi evidence ví dụ

| Event | Diễn giải |
| --- | --- |
| Model output chứa đề nghị gửi | Attempt/instruction influence; chưa là action |
| Tool policy từ chối | Action blocked, nếu không có route khác |
| Search tool chạy dưới tenant A | Data access trong scope tool; cần xem resource IDs |
| Tool returned private document | Data materialized trong agent context |
| Notification tool args có private marker | Possible unauthorized disclosure intent |
| Provider accepted send | Outbound delivery event; cần validate recipient/payload |
| Provider delivery confirmed | Tăng confidence về external disclosure |

Một text response “Đã gửi xong” từ model **không đáng tin như provider audit**.

### 41.3. Token/context retention

Điều tra xem:
- Retrieved data có được giữ trong prompt/context logs không?
- Model provider/processors có nhận dữ liệu theo contract nào?
- Tracing/training/retention settings nào áp dụng thời điểm sự cố?
- Tool adapters có log full arguments/results không?
- Cross-tenant caching/context reuse có xảy ra không?

Không tự khẳng định model đã “ghi nhớ vĩnh viễn” dữ liệu hay provider đã “huấn luyện” trên nó chỉ vì text xuất hiện trong context. Cần dựa vào platform configuration/contracts và evidence thật.

### 41.4. Remediation

- Data classification và tenant authz tại retrieval.
- Tool schema/operation allowlist.
- Human approval cho sensitive outbound actions.
- Không cấp generic HTTP capability.
- Minimal secrets in context.
- Prevent untrusted content from changing trusted tool policy.
- Test synthetic prompt-injection attempts với tool audit.
- Network egress/proxy là backstop.
- Logging/retention minimization.

**Bài học:** Cần tách **model proposed action** khỏi **tool execution** và **recipient disclosure**, giống như tách SQL query attempted khỏi result actually returned.

## 42. Case study F: CSV export tạo thành object công khai ngoài ý định

### 42.1. Bối cảnh

Một endpoint báo cáo cho user chọn filters. Query đã parameterized nhưng authorization thiếu tenant scope. Kết quả được xuất thành CSV và lưu ở object storage; signed URL được gửi cho caller.

Vấn đề có thể là **BOLA/IDOR**, không phải SQL injection, dù phát hiện xuất hiện trong chiến dịch kiểm tra injection.

### 42.2. Phân loại đường dữ liệu

1. Filter input hợp cú pháp.
2. Query thực thi và trả 500 rows.
3. Worker tạo CSV object.
4. Object ACL hoặc signed link được tạo.
5. User nhận URL.
6. Người dùng gửi GET; provider logs ghi download.
7. File có fields/subjects nào?

Để xác định confirmed cross-tenant disclosure, cần nối:
- Authenticated user/tenant.
- Query result records và ownership.
- Export object version/contents hoặc validated metadata.
- Access event từ user/recipient.
- Data class classification.

### 42.3. Một kết luận có chứng cứ

> “Một file export được tạo bởi job J chứa 12 record IDs thuộc tenant B, trong khi principal tạo job thuộc tenant A. Storage audit xác nhận signed URL được truy cập thành công từ session tương ứng. Phạm vi field đã xác minh gồm `id`, `status` và `amount`. Chưa có evidence về các exports khác trong cửa sổ điều tra, nhưng logs của một worker replica thiếu 20 phút.”

Đây là **mẫu giả lập** để minh họa cách phát biểu, không phải sự kiện thật.

### 42.4. Ngoài data access còn có CSV formula injection

Nếu CSV chứa user-controlled cells và mở bằng spreadsheet, các giá trị có thể được diễn giải như formula tùy ứng dụng bảng tính. Đây là một **downstream injection sink khác**, cần policy xuất CSV an toàn. Nhưng khi đánh giá data access của sự cố hiện tại, không tự gộp “file CSV tồn tại” với “CSV formula đã thực thi trên máy người nhận”.

## 43. Anti-patterns: những kết luận forensic dễ sai

| Anti-pattern | Lỗi suy luận | Cách làm đúng |
| --- | --- | --- |
| DB role có SELECT nên tất cả bảng đã bị đọc | Capability ≠ use | Statement/result evidence |
| Một SQL parser error = data exfil | Syntax error chỉ là signal | Query execution + output trace |
| Gateway 200 = actor nhận dữ liệu nhạy cảm | Response content unknown | Serializer/output evidence |
| DB scan 1 triệu rows = lộ 1 triệu rows | Scanned ≠ returned | Row/materialization/response semantics |
| HTTP bytes = PII bytes | Body có metadata/compression | Data class/projection evidence |
| Query success = client received results | App có thể drop/filter | Correlate downstream |
| Không outbound Internet = không exfil | HTTP response, approved SaaS, cache | Map mọi output channels |
| Không có log = không có event | Retention/sampling/tampering | Evidence coverage assessment |
| First observed attack = first ever attack | Logs có giới hạn thời gian | Earliest possible exposure |
| Current DB grants = historical grants | Permissions đã thay | Historical config/audit |
| Hotfix tests = production không bị truy cập trước đó | Không phản ánh quá khứ | Historical artifact analysis |
| SQLi và BOLA là một | Khác trust boundary | Root cause classification |
| Một GET object = user đọc file toàn bộ | Partial/retries/client consumption | Data-plane event interpretation |
| Object created = downloaded | Không có download evidence | Separate output stages |
| Provider accepted = receiver opened | Delivery states khác | State appropriately |
| Model nói “đã gửi” = tool đã gửi | Model không là system-of-record | Tool/provider audit |
| One OOB callback = RCE | Chỉ xác nhận outbound request/resolution | Bound conclusion |
| Token issued = token used to read data | Issuance ≠ action | IAM/data-plane access logs |
| Token revoked = data access đã xác định | Containment ≠ forensic assessment | Continue timeline review |
| Browser page load = XSS executed | CSP/sink/browser behavior khác | Runtime/API evidence |
| HttpOnly cookie = XSS không có impact | Same-origin requests vẫn có thể chạy | Browser capability analysis |
| Encrypted disk = SQL result encrypted | Query có thể trả plaintext | Data-in-use analysis |
| View mask luôn bảo vệ | Role có thể bypass | Historical effective rights |
| Anonymized aggregate luôn vô hại | Có thể suy sensitive stats | Privacy impact review |
| Hash IDs là anonymous | Re-identification risk | Approved pseudonymization |
| “Not observed” = “ruled out” | Coverage gaps | Explicit confidence categories |
| Mọi session cùng IP là một actor | NAT/CDN | Verified principal/session |
| Gộp retries thành unique records | Overcount | Dedup by stable IDs |
| Chạy lại exploit trên production | Tạo impact/evidence pollution | Isolated verified test |
| Dump bảng để đếm người ảnh hưởng | Tạo secondary privacy risk | Metadata/pseudonymized queries |
| Chỉ xem primary DB logs | Replica/cache/worker khác | Asset-wide collection |
| Alert từ 2 dashboards = 2 independent sources | Same pipeline | Track provenance |
| Một `500` = không có commit | Side effects trước error | Transaction/queue evidence |
| Kết luận RCE khi có SSTI | Engine/capabilities khác | Confirm actual execution |
| Xem logs raw trong public ticket | Rò PII/tokens | Restricted evidence store |
| Dùng exact timestamp để nối events | Clock skew/queue delay | Windows + trustworthy IDs |
| Lấy worst-case thành confirmed | Giải thích sai impact | Potential vs confirmed |
| Chờ đủ 100% records mới báo legal | Có thể trễ nghĩa vụ | Early escalation with unknowns |
| Dùng regulatory deadline theo cảm tính | Jurisdictional variation | Legal/privacy determination |


## 44. Checklist Incident response: Determine data access

### A. Kích hoạt sự cố, phạm vi và bảo toàn chứng cứ

1. Đã có incident ID, commander, service/data owner và IR/security contact?
2. Privacy/legal được thông báo sớm nếu có khả năng dữ liệu nhạy cảm bị ảnh hưởng?
3. Injection vector giả định có evidence và parser/sink xác định?
4. Có phân biệt vulnerability, observed exploitation và confirmed data impact?
5. Containment active exploit đang diễn ra đã có owner và verification?
6. Các containment actions có timestamps và change records?
7. Đã xác định earliest possible vulnerable deployment window?
8. First observed attempt có được ghi riêng với first confirmed impact?
9. UTC/timezone/clock skew và log ingestion delays đã được kiểm tra?
10. Những services, workers, regions, blue-green versions liên quan đã được liệt kê?
11. Còn ephemeral logs/memory/process events có nguy cơ mất ngay?
12. Evidence được bảo toàn nguyên bản, có integrity digest/source/collector?
13. Có kiểm soát truy cập evidence store và chain of custody?
14. Retention/legal hold được áp theo policy?
15. Không tự tái hiện exploit trên production hay đọc secrets ngoài scope?
16. Không xuất raw customer data vào issue tracker/CI artifact?

### B. Luồng truy cập dữ liệu và quyền thực tế

17. Đã vẽ entry point→parser→sink→data source→output?
18. Có inventory HTTP, batch jobs, queues, stored filters và exports?
19. Có tìm các alternative ingress/egress/worker paths?
20. Build/driver/ORM/parser version **tại thời điểm sự cố** đã biết?
21. Feature flags/config/middlewares lúc đó được ghi?
22. Authenticated principal, tenant và credential identity đã được xác minh?
23. Không dùng client IP hoặc spoofable headers làm duy nhất actor identity?
24. DB/service account effective grants/roles inheritance đã được đánh giá?
25. Views, stored procedures, security-definer functions, row-level security được xét?
26. Read replicas, search indices, caches và object storage đã được inventory?
27. Network egress và cloud IAM role của từng workload có scope thực tế?
28. Có phân biệt service principal và human user principal?
29. Có đánh giá delegation từ API tới worker/provider/tool?
30. Có xác minh application field/resource/tenant authorization riêng với injection?
31. Data classification catalog có đúng historical schema?
32. Có phân biệt public, tenant-private, sensitive, credential classes?
33. Các affected datasets và owners đã được ghi?
34. Data encryption/masking/tokenization được đánh giá tại điểm data-in-use?
35. Có xem browser-origin/session capabilities với XSS?

### C. Thực thi truy vấn và kết quả

36. Có bằng chứng request thực đi tới interpreter?
37. Query attempted vs executed được phân biệt?
38. DB query logs/audit coverage đã được kiểm tra theo version/replica?
39. Có đối chiếu SQL query text/AST, parameters, views và predicates?
40. Có xem NoSQL filter/pipeline hoặc search DSL thực được gửi?
41. Có kiểm stored routine/dynamic query behavior?
42. Rows scanned/affected/matched/returned được dùng đúng semantics?
43. Có xác minh app/driver materialized bao nhiêu rows nếu có evidence?
44. HTTP status/response bytes không được dùng như proof của PII returned?
45. GraphQL operation/resolver/field-level output được xem xét?
46. Có tách cache hit với DB query mới?
47. Query/result side effects có thể có dù HTTP trả 500?
48. Có kiểm transaction commit/rollback và queued external actions?
49. Có kiểm filesystem, object/API access khi vector là command/SSTI/XXE?
50. Prompt injection có actual tool calls/denials thay vì model self-report?
51. Stored/async second-order consumers có được nối tới initial event?
52. Browser XSS evidence phân biệt page load, script execution, API access?
53. Có kiểm session tokens/credential use bất thường?
54. Có theo dõi writes/deletes/role changes song song reads?

### D. Output và xác định người nhận

55. Có map API response, export, object storage, CDN và third-party channels?
56. Gateway/CDN bytes được hiểu theo layer/compression/partial responses?
57. Object created, link issued, GET event và download được tách?
58. Recipient principal/tenant và resource ownership được xác minh?
59. Email/webhook accepted/delivered/opened được phân loại đúng?
60. Network flow không tự bị coi là dữ liệu đã exfiltrate?
61. Approved SaaS destination nhưng sai account/bucket/recipient có được xét?
62. Có kiểm HTTP response trên ingress như một data exit channel?
63. Output schema/field projection và actual sensitive classes đã được xác minh?
64. Có xác minh cached data hoặc report artifact có thể tải qua public link không?
65. Không đếm cùng một record/customer nhiều lần vì retries/exports?
66. Unique subject counts có phương pháp dedup/pseudonymization?
67. Có phân biệt số records/subjects/fields/bytes?
68. Có báo uncertainty nếu output bodies hoặc object read logs không có?

### E. Evidence quality, uncertainty và triage

69. Mỗi kết luận có evidence ID/nguồn/time span?
70. Có ghi sampling/retention/ingestion gaps?
71. Actor có thể sửa/xóa evidence source không?
72. Có phân biệt independent corroboration với dashboards cùng nguồn?
73. Correlation có dùng trusted request/query/job IDs thay vì chỉ timestamp?
74. Session/query ID reuse và namespace/region đã được xử lý?
75. Earliest possible exposure có được phân biệt first observed event?
76. Minimum confirmed exposure có evidence trực tiếp?
77. Maximum plausible scope có assumptions và quyền làm cơ sở?
78. “Not observed” không bị trình bày là “ruled out”?
79. Confidence và impact severity được giữ là hai trục riêng?
80. Có giả thuyết/data gap không thể loại trừ được nêu rõ?
81. Không bịa statistical confidence percentages?
82. Có đánh giá log tampering, missing replica, cloud data-plane logging?
83. Những record counts có provenance và counting semantics?
84. Những unknowns có owner và next action?
85. Case report có history/version sau evidence updates?

### F. Remediation, thông báo và đóng sự cố

86. Root cause injection được sửa ở đúng parser/sink?
87. SQL parameterization/typed builders/allowlists được regression test?
88. OS argv, XML parser, HTML encoding, tool policies được kiểm đúng vector?
89. DB/cloud/service credentials và permissions được thu hẹp khi cần?
90. WAF/network egress được coi defense in depth, không thay fix?
91. Fixed artifact đã rollout ở cả API/worker/replica/region?
92. Historical investigation không bị “đóng” chỉ vì patch deploy?
93. Data access scope được trình bày confirmed/potential/unknown?
94. Privacy/legal review nghĩa vụ thông báo theo jurisdiction/contract được thực hiện?
95. Có trao đổi kịp thời dù còn uncertainty khi chính sách yêu cầu?
96. Incident severity dựa impact/exposure, không chỉ CVSS/finding type?
97. Evidence không bị lan truyền qua public reports hay issue tracker?
98. Có hậu kiểm access logs, monitoring và alerting sau containment?
99. Có đề xuất cải thiện audit/result correlation cho lần sau?
100. Closure có approved assessment, residual risk và follow-up owners?

**Checklist không phải máy tạo kết luận.** Một dòng được đánh dấu “đã xem DB logs” không có nghĩa DB logs chứng minh rows returned. Với mỗi kết luận quan trọng, gắn **evidence, semantics, timezone, coverage và giới hạn**.

## 45. Câu hỏi tự đánh giá

1. Vì sao “Determine data access” không thể giải quyết bằng một danh sách DB tables?
2. Phân biệt reachable, permitted, attempted, executed, materialized, disclosed và exfiltrated.
3. Database account có quyền `SELECT` toàn bộ schema chứng minh điều gì?
4. Tại sao “đã query thành công” chưa đủ nói client nhận dữ liệu?
5. Rows scanned và rows returned khác nhau thế nào?
6. `COUNT(*)` có thể tạo privacy impact dù chỉ trả một số không?
7. Tại sao HTTP 200/500 không phải access oracle đáng tin tuyệt đối?
8. Tại sao không có outbound Internet traffic không chứng minh không lộ dữ liệu?
9. CORS và egress firewall có thay authorization được không?
10. Những hành động containment nào có thể phá volatile evidence?
11. Khi nào cần ưu tiên containment trước forensic preservation?
12. Một incident evidence manifest cần những fields nào?
13. SHA-256 digest chứng minh được gì và không chứng minh gì?
14. Tại sao việc copy raw logs vào public ticket có thể tạo secondary incident?
15. Earliest possible exposure khác first observed attack thế nào?
16. Những clock/timezone/sampling issues nào làm sai timeline?
17. Vì sao không dùng client IP như verified actor ID?
18. Request IDs, trace IDs, DB query IDs và job IDs liên kết ra sao?
19. Pooling/retries làm correlation trở nên khó vì sao?
20. DB audit có thể ghi statement nhưng không ghi result rows vì sao?
21. Query fingerprint có thể giúp gì và có giới hạn gì?
22. Read replica có thể làm primary DB audit thiếu chứng cứ ra sao?
23. Stored procedure với quyền cao làm thay data access scope như thế nào?
24. Historical DB grants khác current grants ở đâu?
25. Row-level security và application tenant predicate là hai lớp nào?
26. Vì sao một GraphQL endpoint có thể chứa nhiều data access paths?
27. Một raw MongoDB filter có thể làm query scope thay đổi ra sao?
28. Một search index có thể chứa dữ liệu khác primary DB không?
29. OS command injection có thể đọc dữ liệu không qua SQL thế nào?
30. SSTI có luôn tương đương RCE và full data access không?
31. Một XXE outbound callback chứng minh điều gì và không chứng minh gì?
32. Vì sao không đọc credentials thật để “test SSRF” trên production?
33. Browser stored XSS có thể lấy data dù cookies là `HttpOnly` thế nào?
34. Page view của một support user có đủ khẳng định script XSS đã thực thi không?
35. CSP reports rỗng có loại trừ XSS trên mọi browser được không?
36. Một model nói “đã gửi thông báo” có đủ evidence tool execution không?
37. Agent tool proposed vs allowed vs executed vs delivered khác nhau thế nào?
38. Khi tool gọi approved SaaS endpoint, những kiểu unauthorized disclosure nào vẫn có thể xảy ra?
39. Vì sao object created khác object downloaded?
40. Signed URL issued có đủ kết luận file được tải không?
41. HTTP `206 Partial Content` ảnh hưởng cách tính bytes ra sao?
42. Provider email accepted khác delivered/opened thế nào?
43. Object storage control-plane logs có thể bỏ sót data-plane reads vì sao?
44. Second-order injection cần theo từ source record tới worker như thế nào?
45. Làm sao tránh đếm trùng retries hoặc record xuất nhiều lần?
46. Một 2.4 MB HTTP response có tự là 2.4 MB PII bị lộ không?
47. Data classification giúp phân biệt fields/subjects thế nào?
48. Maximum plausible exposure khác minimum confirmed exposure ra sao?
49. Vì sao “not observed” không đồng nghĩa “ruled out”?
50. Khi không đủ evidence, có nên tự đặt confidence percentage không?
51. Tại sao encrypted-at-rest không đảm bảo query result vẫn encrypted?
52. Một masked view có thể bị bypass dưới DB role khác thế nào?
53. Khi nào một aggregate có privacy implications?
54. Nếu có thể bị rò dữ liệu nhạy cảm, vì sao privacy/legal cần tham gia trước khi đếm xong mọi rows?
55. Một thông báo status nên trình bày confirmed/potential/unknown ra sao?
56. Một vulnerability technical severity cao có tự chứng minh exploitation production không?
57. Vì sao data access forensic nên dùng read-only snapshot có timestamp?
58. Điểm yếu nào của snapshot hiện tại khi điều tra query ở tuần trước?
59. Làm gì nếu attacker có thể sửa log hoặc tắt auditing?
60. Sự khác biệt giữa compromised token capability và actual token use?
61. Khi nào nên rotate credentials trước khi biết hết data impact?
62. Hành động `UPDATE` thành công có thể gây integrity impact dù không đọc data ra ngoài thế nào?
63. Làm gì khi crawler/WAF blocks khiến không có backend trace?
64. Vì sao hotfix đã deploy không tự đóng phần điều tra historical data access?
65. Tại sao một report 100 users cần ghi cách deduplicate subject IDs?
66. Trong case SQLi đa tenant, cần những evidence nào để nói “cross-tenant data disclosed”?
67. Trong case stored XSS, cần những evidence nào để xác định sessions và APIs bị ảnh hưởng?
68. Trong case XML/XXE worker, network flow event và object storage GET khác nhau ra sao?
69. Trong case prompt injection, đâu là trusted system-of-record?
70. Một runbook 12 bước nên đóng lại với những artifacts và open questions nào?

## 46. Tổng kết

**Determine data access** trong incident response là một phương pháp **tái dựng dựa trên chứng cứ**, không phải phỏng đoán theo mức nghiêm trọng của tên lỗ hổng. Trong sự cố injection, dữ liệu không tin cậy có thể đi vào SQL/NoSQL, OS command, LDAP/XPath, template, HTML/browser, XML hoặc tool workflow; nhưng **khả năng truy cập**, **thao tác đã thực thi**, **dữ liệu được materialize**, **dữ liệu gửi tới principal ngoài quyền** và **external exfiltration** là những khái niệm khác nhau.

Điều tra đáng tin cần xác định **historical vulnerable window**, **effective permissions tại thời điểm xảy ra**, **data inventory và classification**, **request/identity/query/job correlations** và **output recipients** trên toàn bộ HTTP/API, DB/replica, cache, search index, object storage, queue worker, email/webhook, browser và cloud tools. Giữ evidence nguyên bản, UTC timeline, chain of custody, privacy minimization và **dữ liệu thiếu/sampling** rõ ràng. Không sử dụng HTTP 200, một query thành công, một outbound connection hay một model response như bằng chứng tự đủ để kết luận đã exfiltrate.

Kết luận nên có ít nhất hai lớp: **minimum confirmed exposure** với evidence cụ thể và **maximum plausible scope** dựa trên rights/path/data có giả định. Những điều chưa biết phải được trình bày thành **unknowns hoặc not observed within specified coverage**, không ép thành “không xảy ra”. Khi có nguy cơ dữ liệu nhạy cảm, phối hợp **IR, privacy, legal, service/data owners** sớm để đánh giá nghĩa vụ và containment mà không chờ forensic hoàn hảo; không tự áp một notification deadline chung cho mọi pháp vực.

Song song với điều tra, sửa gốc injection tại đúng parser boundary: **prepared statements, typed NoSQL filters, safe argv, XPath variable binding, context-aware output encoding, XML parser controls, tool authorization**, cùng tenant/resource authorization, least privilege, network isolation và monitoring. Hotfix làm giảm rủi ro hiện tại, **không thay việc xác định historical data impact**. Mỗi confirmed finding nên được chuyển thành security regression test và mỗi evidence gap quan trọng nên tạo kế hoạch cải thiện audit/correlation/retention.

**Câu hỏi cuối cùng:** “Với từng lớp dữ liệu và từng principal có liên quan, chúng ta biết **actor có thể làm gì, đã thật sự làm gì, những dữ liệu nào đã đi qua những ranh giới nào, người nhận là ai, và phần nào vẫn chưa đủ chứng cứ để kết luận** — tất cả có thể truy về evidence và assumptions được kiểm tra hay không?”

